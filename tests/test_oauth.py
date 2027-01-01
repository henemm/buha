"""Claude-Anmeldung, Schritt 1 (#16): Zugang für Claude per OAuth 2.1 mit PKCE, geprüft über die echten Wege des Dienstes.
Codes stellt der Test direkt über die Funktion aus, die später die Zustimmungsseite (#66) aufruft. Alle Daten sind erfunden;
der CIMD-Abruf geht nie an claude.ai, sondern an einen lokal nachgebildeten Server."""
import asyncio
import logging
import sqlite3
from pathlib import Path
import zlib

import pytest
from aiohttp import web

from belege import dienst

try:
    from belege import oauth
except ImportError:  # bis zur Umsetzung: jeder Test scheitert einzeln statt beim Einsammeln
    oauth = None
from belege.cli import main
from conftest import (CLAUDE_CIMD, CLAUDE_RUECKSPRUNG, claude_client, claude_code, claude_tokens, pkce,
                      token_anfrage)

STUNDE, TAG = 3600, 86400
INIT = {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}}


@pytest.fixture
async def dienst_client(aiohttp_client, aiohttp_unused_port, buha):
    """Dienst ohne Archiv mit der einstellbaren Uhr; c.basis ist BUHA_BASIS."""
    port = aiohttp_unused_port()
    app = dienst.app_bauen(buha.einstellungen(port), jetzt=buha.uhr)
    c = await aiohttp_client(app, server_kwargs={"port": port})
    c.basis = f"http://127.0.0.1:{port}"
    return c


def _zeilen(buha, tabelle: str) -> list[tuple]:
    with sqlite3.connect(buha.daten / "anmeldung.sqlite") as db:
        return db.execute(f"SELECT * FROM {tabelle}").fetchall()


def _zeiger(c) -> str:
    return f'Bearer resource_metadata="{c.basis}/.well-known/oauth-protected-resource/mcp"'


async def _mcp(c, token=None, **kopf):
    koepfe = {**({"Authorization": f"Bearer {token}"} if token else {}), **kopf}
    return await c.post("/mcp", json=INIT, headers=koepfe)


async def _refresh(c, t: dict, refresh: str | None = None):
    return await token_anfrage(c, grant_type="refresh_token", refresh_token=refresh or t["refresh_token"],
                               client_id=t["client_id"])


async def _fehler(antwort, status: int, code: str) -> None:
    assert antwort.status == status, await antwort.text()
    daten = await antwort.json()
    assert daten["error"] == code, daten
    assert "access_token" not in daten and "refresh_token" not in daten


# ---- AC-1, AC-2: Metadaten ---------------------------------------------------------------------------------------

async def test_ac1_metadaten_ressource(dienst_client):
    c = dienst_client
    antwort = await c.get("/.well-known/oauth-protected-resource/mcp")
    assert antwort.status == 200
    daten = await antwort.json()
    assert daten["resource"] == c.basis + "/mcp"
    assert daten["authorization_servers"][0] == c.basis
    assert daten["bearer_methods_supported"] == ["header"]
    assert daten["scopes_supported"] == ["buha", "offline_access"]


async def test_ac2_metadaten_server(dienst_client):
    c = dienst_client
    antwort = await c.get("/.well-known/oauth-authorization-server")
    assert antwort.status == 200
    d = await antwort.json()
    assert d["issuer"] == c.basis
    assert d["authorization_endpoint"] == c.basis + "/authorize"
    assert d["token_endpoint"] == c.basis + "/token"
    assert d["registration_endpoint"] == c.basis + "/register"
    assert d["response_types_supported"] == ["code"]
    assert d["grant_types_supported"] == ["authorization_code", "refresh_token"]
    assert d["code_challenge_methods_supported"] == ["S256"]
    assert d["token_endpoint_auth_methods_supported"] == ["none"]
    assert d["client_id_metadata_document_supported"] is True
    assert d["authorization_response_iss_parameter_supported"] is True


async def test_ac2_metadaten_ignorieren_hostkopf(dienst_client):
    c = dienst_client
    falsch = {"Host": "boese.example", "X-Forwarded-Host": "boese.example", "X-Forwarded-Proto": "https",
              "X-Forwarded-For": "203.0.113.9"}
    for pfad in ("/.well-known/oauth-authorization-server", "/.well-known/oauth-protected-resource/mcp"):
        text = await (await c.get(pfad, headers=falsch)).text()
        assert "boese.example" not in text and c.basis in text, pfad


# ---- AC-3, AC-4: Client-Anmeldung ----------------------------------------------------------------------------------

async def test_ac3_register_nur_claude_ruecksprung(dienst_client, buha):
    c = dienst_client
    antwort = await c.post("/register", json={"redirect_uris": [CLAUDE_RUECKSPRUNG], "client_name": "Claude"})
    assert antwort.status == 201, await antwort.text()
    d = await antwort.json()
    assert d["client_id"] and d["redirect_uris"] == [CLAUDE_RUECKSPRUNG]
    assert d["token_endpoint_auth_method"] == "none"
    assert antwort.headers["Cache-Control"] == "no-store"
    assert await claude_client(c) != d["client_id"]  # jede Anmeldung bekommt eine eigene Kennung
    assert len(_zeilen(buha, "oauth_client")) == 2


async def test_ac3_register_fremde_adressen_abgelehnt(dienst_client, buha):
    c = dienst_client
    for uris in (["https://boese.example/api/mcp/auth_callback"], ["http://127.0.0.1:33418/callback"],
                 ["http://localhost/callback"], [CLAUDE_RUECKSPRUNG, "https://boese.example/cb"],
                 ["http://claude.ai/api/mcp/auth_callback"], ["https://claude.ai/api/mcp/auth_callback/"], [],
                 CLAUDE_RUECKSPRUNG):
        await _fehler(await c.post("/register", json={"redirect_uris": uris}), 400, "invalid_redirect_uri")
    assert (await c.post("/register", json={"client_name": "ohne"})).status == 400
    assert (await c.post("/register", data=b"{kein json", headers={"Content-Type": "application/json"})).status == 400
    assert _zeilen(buha, "oauth_client") == []


async def test_ac4_register_obergrenze_50(dienst_client, buha):
    c = dienst_client
    for _ in range(50):
        await claude_client(c)
    antwort = await c.post("/register", json={"redirect_uris": [CLAUDE_RUECKSPRUNG]})
    assert antwort.status == 429
    assert len(_zeilen(buha, "oauth_client")) == 50


# ---- AC-5: CIMD ----------------------------------------------------------------------------------------------------

@pytest.fixture
async def cimd_server(aiohttp_server):
    """Lokal nachgebildetes Metadaten-Dokument von claude.ai mit Zähler je Pfad und den gesehenen User-Agents."""
    zaehler, agenten = {}, []
    gross = b'{"client_id": "' + CLAUDE_CIMD.encode() + b'", "x": "' + b"a" * (70 * 1024) + b'"}'

    async def antwort(anfrage: web.Request):
        pfad = anfrage.path
        zaehler[pfad] = zaehler.get(pfad, 0) + 1
        agenten.append(anfrage.headers.get("User-Agent", ""))
        if pfad == "/umleitung":
            raise web.HTTPFound("/doc")
        if pfad == "/gross":
            return web.Response(body=gross, content_type="application/json")
        if pfad == "/langsam":
            await asyncio.sleep(2)
        if pfad == "/fremd":
            return web.json_response({"client_id": CLAUDE_CIMD, "redirect_uris": ["https://boese.example/cb"]})
        if pfad == "/andere-id":
            return web.json_response({"client_id": "https://boese.example/doc", "redirect_uris": [CLAUDE_RUECKSPRUNG]})
        return web.json_response({"client_id": CLAUDE_CIMD, "client_name": "Claude", "redirect_uris": [CLAUDE_RUECKSPRUNG]})

    app = web.Application()
    app.router.add_get("/{pfad:.*}", antwort)
    server = await aiohttp_server(app)
    server.zaehler, server.agenten = zaehler, agenten
    return server


async def test_ac5_cimd_gueltig(dienst_client, cimd_server, buha):
    c = dienst_client
    assert oauth.CIMD_ADRESSE == CLAUDE_CIMD
    o = c.app[dienst.OAUTH]
    o.cimd_quelle = str(cimd_server.make_url("/doc"))  # statt https://claude.ai/…: nie ins Netz
    t = await claude_tokens(c, client_id=CLAUDE_CIMD)
    assert t["access_token"] and cimd_server.zaehler == {"/doc": 1}
    assert all(a and "BuHa" in a and not a.startswith("Python-urllib") for a in cimd_server.agenten)
    assert _zeilen(buha, "oauth_client") == []  # CIMD-Clients werden nicht gespeichert


async def test_ac5_cimd_fremde_client_id(dienst_client, cimd_server):
    c = dienst_client
    o = c.app[dienst.OAUTH]
    o.cimd_quelle = str(cimd_server.make_url("/doc"))
    _, challenge = pkce()
    for fremd in ("https://boese.example/oauth/mcp-oauth-client-metadata", "https://claude.ai/anderes-dokument",
                  "http://claude.ai/oauth/mcp-oauth-client-metadata", "unbekannt"):
        with pytest.raises(oauth.OauthFehler):
            await o.code_ausstellen(fremd, CLAUDE_RUECKSPRUNG, challenge)
    assert cimd_server.zaehler == {}  # keine fremde Adresse wird abgerufen


async def test_ac5_cimd_weiterleitung_zu_gross_timeout(dienst_client, cimd_server, monkeypatch):
    c = dienst_client
    o = c.app[dienst.OAUTH]
    assert oauth.CIMD_GROESSE == 64 * 1024 and oauth.CIMD_ZEIT == 5
    monkeypatch.setattr(oauth, "CIMD_ZEIT", 0.3)  # der Test wartet nicht 5 Sekunden
    _, challenge = pkce()
    for pfad in ("/umleitung", "/gross", "/langsam", "/fremd", "/andere-id"):
        o.cimd_quelle = str(cimd_server.make_url(pfad))
        with pytest.raises(oauth.OauthFehler):
            await o.code_ausstellen(CLAUDE_CIMD, CLAUDE_RUECKSPRUNG, challenge)
    assert "/doc" not in cimd_server.zaehler  # der Weiterleitung wird nicht gefolgt
    assert all(cimd_server.zaehler[p] == 1 for p in ("/umleitung", "/gross", "/langsam", "/fremd", "/andere-id"))


# ---- AC-6, AC-7, AC-8: Code gegen Token ----------------------------------------------------------------------------

async def test_ac6_code_gegen_token(dienst_client):
    c = dienst_client
    client_id = await claude_client(c)
    code, verifier = await claude_code(c, client_id)
    antwort = await token_anfrage(c, grant_type="authorization_code", code=code, code_verifier=verifier,
                                  client_id=client_id, redirect_uri=CLAUDE_RUECKSPRUNG)
    assert antwort.status == 200, await antwort.text()
    assert antwort.headers["Cache-Control"] == "no-store"
    d = await antwort.json()
    assert d["token_type"] == "Bearer" and d["expires_in"] == 3600 and d["scope"] == "buha offline_access"
    assert d["access_token"] and d["refresh_token"] and d["access_token"] != d["refresh_token"]
    assert (await _mcp(c, d["access_token"])).status == 200


async def test_ac6_nur_hashes_gespeichert(dienst_client, buha):
    c = dienst_client
    client_id = await claude_client(c)
    offen, _ = await claude_code(c, client_id)
    t = await claude_tokens(c, client_id)
    roh = (buha.daten / "anmeldung.sqlite").read_bytes()
    for wert in (offen, t["access_token"], t["refresh_token"]):
        assert wert.encode() not in roh
    gespeichert = repr(_zeilen(buha, "oauth_code") + _zeilen(buha, "oauth_token"))
    for wert in (offen, t["access_token"], t["refresh_token"]):
        assert wert not in gespeichert


async def test_ac7_pkce_pflicht(dienst_client, buha):
    c = dienst_client
    client_id = await claude_client(c)
    code, verifier = await claude_code(c, client_id)
    basis = {"grant_type": "authorization_code", "code": code, "client_id": client_id, "redirect_uri": CLAUDE_RUECKSPRUNG}
    await _fehler(await token_anfrage(c, **basis), 400, "invalid_request")  # Verifier fehlt
    await _fehler(await token_anfrage(c, **basis, code_verifier=pkce()[0]), 400, "invalid_grant")
    for challenge in ("plain", "a" * 42, "a" * 44, "+" * 43):  # keine S256-Challenge
        with pytest.raises(oauth.OauthFehler):
            await c.app[dienst.OAUTH].code_ausstellen(client_id, CLAUDE_RUECKSPRUNG, challenge)
    for fehlt in ("code", "client_id", "redirect_uri"):
        felder = {**basis, "code_verifier": verifier}
        del felder[fehlt]
        await _fehler(await token_anfrage(c, **felder), 400, "invalid_request")
    await _fehler(await token_anfrage(c, grant_type="password", username="x", password="y"), 400, "unsupported_grant_type")
    assert _zeilen(buha, "oauth_token") == []


async def test_ac7_falscher_client_oder_ruecksprung(dienst_client, buha):
    c = dienst_client
    client_id, anderer = await claude_client(c), await claude_client(c)
    code, verifier = await claude_code(c, client_id)
    basis = {"grant_type": "authorization_code", "code": code, "code_verifier": verifier}
    await _fehler(await token_anfrage(c, **basis, client_id=anderer, redirect_uri=CLAUDE_RUECKSPRUNG), 400, "invalid_grant")
    await _fehler(await token_anfrage(c, **basis, client_id=client_id, redirect_uri="https://boese.example/cb"),
                  400, "invalid_grant")
    await _fehler(await token_anfrage(c, **{**basis, "code": "erfunden"}, client_id=client_id, redirect_uri=CLAUDE_RUECKSPRUNG),
                  400, "invalid_grant")
    with pytest.raises(oauth.OauthFehler):  # Code nur für den festen Rücksprung
        await c.app[dienst.OAUTH].code_ausstellen(client_id, "https://boese.example/cb", pkce()[1])
    assert _zeilen(buha, "oauth_token") == []


async def test_ac7_nur_formular(dienst_client, buha):
    c = dienst_client
    client_id = await claude_client(c)
    code, verifier = await claude_code(c, client_id)
    antwort = await c.post("/token", json={"grant_type": "authorization_code", "code": code, "code_verifier": verifier,
                                           "client_id": client_id, "redirect_uri": CLAUDE_RUECKSPRUNG})
    assert antwort.status == 400
    assert _zeilen(buha, "oauth_token") == []


async def test_ac8_code_laeuft_nach_5_minuten_ab(dienst_client, buha):
    c = dienst_client
    client_id = await claude_client(c)
    code, verifier = await claude_code(c, client_id)
    buha.uhr.vor(5 * 60 + 1)
    await _fehler(await token_anfrage(c, grant_type="authorization_code", code=code, code_verifier=verifier,
                                      client_id=client_id, redirect_uri=CLAUDE_RUECKSPRUNG), 400, "invalid_grant")
    code, verifier = await claude_code(c, client_id)
    buha.uhr.vor(5 * 60 - 1)  # knapp vor Ablauf geht es noch
    antwort = await token_anfrage(c, grant_type="authorization_code", code=code, code_verifier=verifier,
                                  client_id=client_id, redirect_uri=CLAUDE_RUECKSPRUNG)
    assert antwort.status == 200


async def test_ac8_code_nur_einmal_und_familie_widerrufen(dienst_client):
    c = dienst_client
    client_id = await claude_client(c)
    code, verifier = await claude_code(c, client_id)
    felder = {"grant_type": "authorization_code", "code": code, "code_verifier": verifier, "client_id": client_id,
              "redirect_uri": CLAUDE_RUECKSPRUNG}
    erstes = await token_anfrage(c, **felder)
    assert erstes.status == 200
    t = {**await erstes.json(), "client_id": client_id}
    await _fehler(await token_anfrage(c, **felder), 400, "invalid_grant")
    assert (await _mcp(c, t["access_token"])).status == 401
    await _fehler(await _refresh(c, t), 400, "invalid_grant")
    andere = await claude_tokens(c, client_id)  # andere Familie bleibt gültig
    assert (await _mcp(c, andere["access_token"])).status == 200


# ---- AC-9, AC-10: Laufzeiten und Rotation ----------------------------------------------------------------------------

async def test_ac9_access_1_stunde(dienst_client, buha):
    c = dienst_client
    t = await claude_tokens(c)
    buha.uhr.vor(STUNDE - 1)
    assert (await _mcp(c, t["access_token"])).status == 200
    buha.uhr.vor(2)
    assert (await _mcp(c, t["access_token"])).status == 401
    neu = await _refresh(c, t)
    assert neu.status == 200, await neu.text()
    assert (await _mcp(c, (await neu.json())["access_token"])).status == 200


async def test_ac9_refresh_90_tage(dienst_client, buha):
    c = dienst_client
    t = await claude_tokens(c)
    buha.uhr.vor(90 * TAG + 1)
    await _fehler(await _refresh(c, t), 400, "invalid_grant")


async def test_ac10_refresh_rotation(dienst_client):
    c = dienst_client
    t = await claude_tokens(c)
    antwort = await _refresh(c, t)
    assert antwort.status == 200 and antwort.headers["Cache-Control"] == "no-store"
    neu = await antwort.json()
    assert neu["refresh_token"] != t["refresh_token"] and neu["access_token"] != t["access_token"]
    assert neu["token_type"] == "Bearer" and neu["expires_in"] == 3600
    assert (await _mcp(c, neu["access_token"])).status == 200
    weiter = await _refresh(c, {**neu, "client_id": t["client_id"]})  # der neue Refresh geht wieder
    assert weiter.status == 200


async def test_ac10_wiederverwendung_widerruft_familie(dienst_client):
    c = dienst_client
    t = await claude_tokens(c)
    neu = {**await (await _refresh(c, t)).json(), "client_id": t["client_id"]}
    await _fehler(await _refresh(c, t), 400, "invalid_grant")  # der alte, schon rotierte Refresh
    assert (await _mcp(c, neu["access_token"])).status == 401
    await _fehler(await _refresh(c, neu), 400, "invalid_grant")


# ---- AC-11, AC-12, AC-13: /mcp und Herkunft ---------------------------------------------------------------------------

async def test_ac11_mcp_ohne_bearer_401_mit_zeiger(dienst_client, buha):
    c = dienst_client
    t = await claude_tokens(c)
    abgelaufen = await claude_tokens(c, t["client_id"])
    widerrufen = await claude_tokens(c, t["client_id"])
    neu = await _refresh(c, widerrufen)  # widerrufen über die Wiederverwendung
    assert neu.status == 200 and (await _refresh(c, widerrufen)).status == 400
    buha.uhr.vor(STUNDE - 10)
    gueltig = await claude_tokens(c, t["client_id"])
    buha.uhr.vor(20)  # die ersten Access-Tokens sind abgelaufen, das letzte nicht
    for kopf in ({}, {"Authorization": "Bearer"}, {"Authorization": "Bearer erfunden"},
                 {"Authorization": "Basic " + gueltig["access_token"]},
                 {"Authorization": "Bearer " + abgelaufen["access_token"]},
                 {"Authorization": "Bearer " + widerrufen["access_token"]}):
        antwort = await c.post("/mcp", json=INIT, headers=kopf)
        assert antwort.status == 401, kopf
        assert antwort.headers["WWW-Authenticate"] == _zeiger(c)
        assert await antwort.json() == {"fehler": "anmeldung"}
        assert antwort.headers["Cache-Control"] == "no-store"
    assert (await _mcp(c, gueltig["access_token"])).status == 200


async def test_ac11_cookie_oeffnet_mcp_nicht(dienst_client, buha):
    c = dienst_client
    cookie = await buha.anmelden(c, c.basis)
    antwort = await c.post("/mcp", json=INIT, headers={"Cookie": f"buha={cookie}", "Origin": c.basis})
    assert antwort.status == 401
    assert antwort.headers["WWW-Authenticate"] == _zeiger(c)


async def test_ac11_refresh_ist_kein_bearer(dienst_client):
    c = dienst_client
    t = await claude_tokens(c)
    antwort = await _mcp(c, t["refresh_token"])
    assert antwort.status == 401 and antwort.headers["WWW-Authenticate"] == _zeiger(c)


async def test_ac12_mcp_mit_bearer_ohne_origin(dienst_client):
    c = dienst_client
    t = await claude_tokens(c)
    antwort = await _mcp(c, t["access_token"])
    assert antwort.status == 200
    daten = await antwort.json()
    assert daten["result"]["serverInfo"]["name"] == "buha"
    liste = await c.post("/mcp", json={"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
                         headers={"Authorization": "Bearer " + t["access_token"], "Origin": c.basis})
    assert liste.status == 200
    assert [w["name"] for w in (await liste.json())["result"]["tools"]] == [
        "offene_anhaenge", "belege_monat", "beleg_lesen", "weggelassene_anhaenge", "anhang_archivieren", "anhang_weglassen",
        "anhang_zurueckholen", "offene_buchungen", "buchungsauswahl", "buchung_entscheiden", "buchung_stimmt_nicht",
        "buchung_stimmt_nicht_zurueck", "kontobewegungen_suchen"]


async def test_ac12_mcp_fremder_origin_403(dienst_client):
    c = dienst_client
    t = await claude_tokens(c)
    antwort = await _mcp(c, t["access_token"], Origin="https://boese.example")
    assert antwort.status == 403 and await antwort.json() == {"fehler": "herkunft"}


async def test_ac13_herkunft_sonst_unveraendert(dienst_client, buha):
    c = dienst_client
    cookie = {"Cookie": f"buha={await buha.anmelden(c, c.basis)}"}
    sha = "a" * 64
    for pfad, koerper in (("/api/anmeldung/code", {"adresse": buha.adresse}), (f"/api/aufgaben/{sha}/archivieren", None),
                          ("/api/anmeldung/abmelden", None), ("/tokens", None), ("/register/x", None),
                          ("/mcp/x", None), ("/api/token", None)):
        for origin in ({}, {"Origin": "https://boese.example"}):
            antwort = await c.post(pfad, json=koerper, headers={**cookie, **origin})
            assert antwort.status == 403, (pfad, origin)
            assert await antwort.json() == {"fehler": "herkunft"}


# ---- AC-14, AC-15: Widerruf und Doku ---------------------------------------------------------------------------------

async def test_ac14_alle_widerrufen(dienst_client, buha):
    c = dienst_client
    cookie = {"Cookie": f"buha={await buha.anmelden(c, c.basis)}"}
    t = await claude_tokens(c)
    offen, verifier = await claude_code(c, t["client_id"])
    assert c.app[dienst.OAUTH].alle_widerrufen() == 2  # Access und Refresh
    assert (await _mcp(c, t["access_token"])).status == 401
    await _fehler(await _refresh(c, t), 400, "invalid_grant")
    await _fehler(await token_anfrage(c, grant_type="authorization_code", code=offen, code_verifier=verifier,
                                      client_id=t["client_id"], redirect_uri=CLAUDE_RUECKSPRUNG), 400, "invalid_grant")
    assert (await c.get("/api/aufgaben", headers=cookie)).status == 200  # die Web-App bleibt angemeldet
    neu = await claude_tokens(c, t["client_id"])  # neu verbinden geht danach wieder
    assert (await _mcp(c, neu["access_token"])).status == 200


async def test_ac14_cli_widerruft_und_nennt_zahl(dienst_client, buha, capsys):
    c = dienst_client
    erste, zweite = await claude_tokens(c), await claude_tokens(c)
    capsys.readouterr()
    assert main(["claude-widerrufen"]) == 0  # liest BUHA_DATEN wie der Dienst, braucht keine config.toml
    ausgabe = capsys.readouterr().out
    assert "4" in ausgabe, ausgabe
    for t in (erste, zweite):
        assert (await _mcp(c, t["access_token"])).status == 401
        await _fehler(await _refresh(c, t), 400, "invalid_grant")
    assert main(["claude-widerrufen"]) == 0
    assert "0" in capsys.readouterr().out


def test_ac15_doku_nennt_notweg():
    text = (Path(__file__).parent.parent / "docs" / "betrieb.md").read_text(encoding="utf-8")
    for teil in ("belege claude-widerrufen", "1 Stunde", "90 Tage", "fail2ban", "/token", "/register", "160.79.104.0/21"):
        assert teil in text, teil


# ---- Befunde der Prüfung (F001, F003) ------------------------------------------------------------------------------

async def test_f001_kaputtes_utf8_ergibt_400(dienst_client, buha):
    c = dienst_client
    form = {"Content-Type": "application/x-www-form-urlencoded"}
    for koerper in (b"\xff\xfe=%ff", b"grant_type=%ff%fe", b"\xff"):
        antwort = await c.post("/token", data=koerper, headers=form)
        await _fehler(antwort, 400, "invalid_request")
    for koerper in (b"\xff\xfe", b'{"redirect_uris": ["\xff"]}'):
        antwort = await c.post("/register", data=koerper, headers={"Content-Type": "application/json"})
        assert antwort.status == 400, await antwort.text()
    assert _zeilen(buha, "oauth_client") == [] and _zeilen(buha, "oauth_token") == []


async def test_f003_bearer_schema_ohne_gross_klein(dienst_client):
    c = dienst_client
    t = await claude_tokens(c)
    for schema in ("bearer", "BEARER", "Bearer"):
        antwort = await c.post("/mcp", json=INIT, headers={"Authorization": f"{schema} {t['access_token']}"})
        assert antwort.status == 200, schema


async def test_f004_unbekannter_zeichensatz_ergibt_400(dienst_client, buha):
    c = dienst_client
    antwort = await c.post("/token", data=b"a=b", headers={"Content-Type": "application/x-www-form-urlencoded; charset=bogus"})
    await _fehler(antwort, 400, "invalid_request")
    antwort = await c.post("/register", data=b'{"redirect_uris": []}', headers={"Content-Type": "application/json; charset=bogus"})
    assert antwort.status == 400, await antwort.text()
    assert _zeilen(buha, "oauth_client") == []


async def test_f005_kaputt_gepackter_koerper_ergibt_400(dienst_client, buha):
    c = dienst_client
    for packung in ("gzip", "deflate"):
        antwort = await c.post("/token", data=b"not gzip", headers={
            "Content-Type": "application/x-www-form-urlencoded", "Content-Encoding": packung})
        await _fehler(antwort, 400, "invalid_request")
        antwort = await c.post("/register", data=b"not gzip", headers={
            "Content-Type": "application/json", "Content-Encoding": packung})
        assert antwort.status == 400, (packung, await antwort.text())
    assert _zeilen(buha, "oauth_client") == [] and _zeilen(buha, "oauth_token") == []


# #76: ungültig gepackte Körper an /token und /register: JSON-Fehler, kein Traceback
@pytest.mark.parametrize("pfad,typ", [("/token", "application/x-www-form-urlencoded"), ("/register", "application/json")])
@pytest.mark.parametrize("kodierung,koerper", [
    ("deflate", b"\xffMuell\x00bytes"),
    ("gzip", b"kein gzip"),
    ("deflate", zlib.compress(b"grant_type=refresh_token")[:-6]),  # abgeschnitten
    ("br", b"egal"),
])
async def test_gepackter_koerper_json_fehler_ohne_traceback(dienst_client, buha, caplog, pfad, typ, kodierung, koerper):
    c = dienst_client
    with caplog.at_level(logging.DEBUG):
        antwort = await c.post(pfad, data=koerper, headers={"Content-Type": typ, "Content-Encoding": kodierung})
        daten = await antwort.json()
    assert antwort.status == 400
    assert antwort.content_type == "application/json"
    assert daten == {"error": "invalid_request"}
    assert not [r for r in caplog.records if r.exc_info], "Traceback im Protokoll"


async def test_identity_und_ungepackt_bleiben_erlaubt(dienst_client, buha):
    c = dienst_client
    for kopf in ({}, {"Content-Encoding": "identity"}):
        antwort = await c.post("/register", json={"redirect_uris": [CLAUDE_RUECKSPRUNG], "client_name": "Claude"}, headers=kopf)
        assert antwort.status == 201


# ---- #284: Verbindungen sehen und einzeln trennen ---------------------------------------------------------------------

def _familie(buha, access: str) -> str:
    """Familie (Kennung der Verbindung) zu einem Access-Token, gelesen über seinen Hash in der Datenbank."""
    import hashlib

    with sqlite3.connect(buha.daten / "anmeldung.sqlite") as db:
        return db.execute("SELECT familie FROM oauth_token WHERE hash = ?",
                          (hashlib.sha256(access.encode()).hexdigest(),)).fetchone()[0]


def _familie_zeilen(buha, familie: str) -> list[tuple]:
    with sqlite3.connect(buha.daten / "anmeldung.sqlite") as db:
        return db.execute("SELECT art, widerrufen FROM oauth_token WHERE familie = ?", (familie,)).fetchall()


async def test_284_ac1_nur_laufende_verbindungen_mit_seit_und_zuletzt(dienst_client, buha):
    """GIVEN Familie A (einmal rotiert), B (widerrufen durch Wiederverwendung) und C (Refresh abgelaufen), feste Uhr
    WHEN Oauth.verbindungen() THEN nur A, seit = erste Ausstellung, zuletzt = letzte Access-Ausstellung."""
    import re

    c, t0 = dienst_client, buha.uhr.t
    fam_c = await claude_tokens(c)  # C: ausgestellt bei t0, Refresh läuft bei t0 + 90 Tage ab
    buha.uhr.vor(10 * TAG)
    a = await claude_tokens(c)  # A: erste Ausstellung bei t0 + 10 Tage
    seit_a = buha.uhr.t
    buha.uhr.vor(5 * TAG)
    b = await claude_tokens(c)
    assert (await _refresh(c, b)).status == 200
    await _fehler(await _refresh(c, b), 400, "invalid_grant")  # B: alter Refresh wiederverwendet, Familie widerrufen
    buha.uhr.vor(70 * TAG)
    assert (await _refresh(c, a)).status == 200  # A rotiert: letzte Access-Ausstellung bei t0 + 85 Tage
    zuletzt_a = buha.uhr.t
    buha.uhr.vor(6 * TAG)  # t0 + 91 Tage: Refresh von C abgelaufen
    assert buha.uhr.t - t0 > 90 * TAG
    liste = c.app[dienst.OAUTH].verbindungen()
    assert liste == [{"kennung": _familie(buha, a["access_token"]), "seit": seit_a, "zuletzt": zuletzt_a}], liste
    assert re.fullmatch(r"[0-9a-f]{32}", liste[0]["kennung"])
    fremde = {_familie(buha, b["access_token"]), _familie(buha, fam_c["access_token"])}
    assert not fremde & {v["kennung"] for v in liste}


async def test_284_ac1_neueste_zuerst_nach_zuletzt(dienst_client, buha):
    """GIVEN drei laufende Familien, die älteste zuletzt erneuert WHEN verbindungen() THEN absteigend nach zuletzt."""
    c = dienst_client
    erste = await claude_tokens(c)
    buha.uhr.vor(TAG)
    zweite = await claude_tokens(c)
    buha.uhr.vor(TAG)
    dritte = await claude_tokens(c)
    buha.uhr.vor(TAG)
    assert (await _refresh(c, erste)).status == 200  # die erste ist jetzt die zuletzt genutzte
    liste = c.app[dienst.OAUTH].verbindungen()
    assert [v["kennung"] for v in liste] == [_familie(buha, t["access_token"]) for t in (erste, dritte, zweite)]
    assert [v["zuletzt"] for v in liste] == sorted((v["zuletzt"] for v in liste), reverse=True)


async def test_284_ac2_trennen_beendet_genau_eine_familie(dienst_client, buha):
    """GIVEN zwei laufende Verbindungen WHEN Oauth.trennen(kennung der ersten) THEN True, alle Tokens der ersten
    widerrufen, ihr Access öffnet /mcp nicht mehr, ihr Refresh scheitert mit invalid_grant; die zweite bleibt gültig;
    ein zweites trennen liefert False."""
    c = dienst_client
    o = c.app[dienst.OAUTH]
    t, u = await claude_tokens(c), await claude_tokens(c)
    kennung = _familie(buha, t["access_token"])
    assert o.trennen(kennung) is True
    zeilen = _familie_zeilen(buha, kennung)
    assert {art for art, _ in zeilen} == {"access", "refresh"} and all(w == 1 for _, w in zeilen), zeilen
    assert o.access_gueltig(t["access_token"]) is False
    assert (await _mcp(c, t["access_token"])).status == 401
    with pytest.raises(oauth.OauthFehler) as fehler:
        o.refresh_einloesen({"refresh_token": t["refresh_token"], "client_id": t["client_id"]})
    assert fehler.value.code == "invalid_grant"
    assert o.access_gueltig(u["access_token"]) is True  # die andere Verbindung bleibt
    assert (await _mcp(c, u["access_token"])).status == 200
    assert (await _refresh(c, u)).status == 200
    assert [v["kennung"] for v in o.verbindungen()] == [_familie(buha, u["access_token"])]
    assert o.trennen(kennung) is False  # schon getrennt
    assert o.trennen("0" * 32) is False  # unbekannt
