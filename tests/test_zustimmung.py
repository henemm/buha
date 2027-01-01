"""#66: Zustimmungsseite für Claude (GET/POST /authorize), geprüft über die echten Wege des Dienstes (aiohttp-Testclient).
Alle Clients, Adressen und Werte sind erfunden; nichts geht an claude.ai."""
import html
import sqlite3
from html.parser import HTMLParser
from urllib.parse import parse_qs, urlencode, urlsplit

import pytest

from belege import dienst, texte_de
from conftest import CLAUDE_RUECKSPRUNG, claude_client, pkce, token_anfrage

TITEL = "Claude mit BuHa verbinden"
WER = "claude.ai möchte auf BuHa zugreifen."
DARF = "Claude darf:"
LESEN = "Belege, Kontobewegungen und offene Aufgaben lesen"
AENDERN = "Offene Anhänge nach deinem Ja archivieren, weglassen oder zurückholen"
NICHT = "Nichts löschen"
HINWEIS = "Nach dem Erlauben geht es zurück zu claude.ai."
FUSS = ("Trennen kannst du die Verbindung in BuHa unter Konto › Claude oder in claude.ai unter "
        "Einstellungen › Konnektoren.")  # #284: neuer Wortlaut
FEHLER = "Diese Anfrage kann BuHa nicht annehmen."
CSP = ("default-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; "
       "form-action 'self' https://claude.ai")
WORTLAUTE = {
    "zustimmung.titel": TITEL, "zustimmung.wer": WER, "zustimmung.darf": DARF, "zustimmung.lesen": LESEN,
    "zustimmung.aendern": AENDERN, "zustimmung.nicht": NICHT, "zustimmung.hinweis": HINWEIS, "zustimmung.erlauben": "Erlauben",
    "zustimmung.abbrechen": "Abbrechen", "zustimmung.fuss": FUSS, "zustimmung.fehler": FEHLER,
}
# Ein Zustand mit Zeichen, die in HTML und in der Adresse kodiert werden müssen; er kommt unverändert zurück.
ZUSTAND = "erfunden-\"<&'>/+=?ä#x"


@pytest.fixture
async def dienst_client(aiohttp_client, aiohttp_unused_port, buha):
    """Dienst ohne Archiv mit der einstellbaren Uhr; c.basis ist BUHA_BASIS."""
    port = aiohttp_unused_port()
    app = dienst.app_bauen(buha.einstellungen(port), jetzt=buha.uhr)
    c = await aiohttp_client(app, server_kwargs={"port": port})
    c.basis = f"http://127.0.0.1:{port}"
    return c


class _Elemente(HTMLParser):
    """Sammelt alle Start-Tags mit ihren Attributen."""

    def __init__(self):
        super().__init__()
        self.tags: list[tuple[str, dict]] = []

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, {k: v or "" for k, v in attrs}))

    handle_startendtag = handle_starttag


def _elemente(text: str) -> list[tuple[str, dict]]:
    p = _Elemente()
    p.feed(text)
    return p.tags


def _codes(buha) -> list[tuple]:
    with sqlite3.connect(buha.daten / "anmeldung.sqlite") as db:
        return db.execute("SELECT * FROM oauth_code").fetchall()


def _parameter(client_id: str, challenge: str, /, **anders) -> dict:
    """Gültige Parameter wie von claude.ai; ein Wert None in anders lässt den Parameter weg."""
    p = {"response_type": "code", "client_id": client_id, "redirect_uri": CLAUDE_RUECKSPRUNG,
         "code_challenge": challenge, "code_challenge_method": "S256", "state": ZUSTAND}
    p.update(anders)
    return {k: v for k, v in p.items() if v is not None}


def _pfad(paare) -> str:
    return "/authorize?" + urlencode(list(paare.items()) if isinstance(paare, dict) else paare)


async def _sitzung(c, buha) -> dict:
    return {"Cookie": f"buha={await buha.anmelden(c, c.basis)}"}


async def _get(c, paare, koepfe=None):
    return await c.get(_pfad(paare), headers=koepfe or {}, allow_redirects=False)


async def _post(c, felder, koepfe=None):
    paare = list(felder.items()) if isinstance(felder, dict) else felder
    return await c.post("/authorize", data=urlencode(paare), allow_redirects=False,
                        headers={"Content-Type": "application/x-www-form-urlencoded", **(koepfe or {})})


async def _fehlerseite(antwort, status: int = 400) -> None:
    text = await antwort.text()
    assert antwort.status == status, (antwort.status, text[:300])
    assert "Location" not in antwort.headers
    assert FEHLER in html.unescape(text)
    assert TITEL not in html.unescape(text)


def _ruecksprung(antwort) -> dict:
    """Prüft die Umleitung auf den festen Rücksprung von claude.ai und gibt die Parameter (je einer) zurück."""
    assert antwort.status == 302, antwort.status
    ziel = urlsplit(antwort.headers["Location"])
    assert f"{ziel.scheme}://{ziel.netloc}{ziel.path}" == CLAUDE_RUECKSPRUNG
    q = parse_qs(ziel.query, keep_blank_values=True)
    assert all(len(v) == 1 for v in q.values()), q
    return {k: v[0] for k, v in q.items()}


def _verborgen(text: str) -> dict:
    return {a["name"]: a.get("value", "") for t, a in _elemente(text) if t == "input" and a.get("type") == "hidden"}


# ---- AC-1: Zustimmungsseite ----------------------------------------------------------------------------------------

def test_ac1_wortlaute_im_katalog():
    for schluessel, wortlaut in WORTLAUTE.items():
        assert texte_de.ZUSTIMMUNG.get(schluessel) == wortlaut, schluessel  # eigener Katalog wie KONNEKTOR


async def test_ac1_zustimmungsseite_mit_sitzung(dienst_client, buha):
    c = dienst_client
    koepfe = await _sitzung(c, buha)
    antwort_reg = await c.post("/register", json={"redirect_uris": [CLAUDE_RUECKSPRUNG],
                                                  "client_name": "Erfundener <b>Boeser</b> Name"})
    client_id = (await antwort_reg.json())["client_id"]
    _, challenge = pkce()
    p = _parameter(client_id, challenge, resource=c.basis + "/mcp", scope="buha offline_access")
    antwort = await _get(c, p, koepfe)
    text = await antwort.text()
    assert antwort.status == 200, (antwort.status, text[:300])
    assert antwort.content_type == "text/html"
    lesbar = html.unescape(text)
    for wortlaut in (TITEL, WER, DARF, LESEN, AENDERN, NICHT, HINWEIS, "Erlauben", "Abbrechen", FUSS):
        assert wortlaut in lesbar, wortlaut
    assert lesbar.index(LESEN) < lesbar.index(AENDERN) < lesbar.index(NICHT)  # drei Punkte unter „Claude darf:“
    assert len([t for t, _ in _elemente(text) if t == "li"]) == 3
    assert "Boeser" not in lesbar  # wer fragt, steht immer als claude.ai da, nie aus Angaben des Clients
    assert "<script" not in text.lower()
    assert antwort.headers["Content-Security-Policy"] == CSP
    assert antwort.headers["Referrer-Policy"] == "same-origin"
    assert "no-store" in antwort.headers["Cache-Control"]
    assert antwort.headers["X-Content-Type-Options"] == "nosniff"
    elemente = _elemente(text)
    assert not [t for t, _ in elemente if t == "script"]
    links = [a for t, a in elemente if t == "link"]
    assert links == [{"rel": "stylesheet", "href": "/app/app.css"}], links
    formulare = [a for t, a in elemente if t == "form"]
    assert len(formulare) == 1
    assert formulare[0].get("method", "").lower() == "post" and formulare[0].get("action") == "/authorize"
    wahl = sorted(a.get("value") for t, a in elemente if a.get("name") == "wahl")
    assert wahl == ["abbrechen", "erlauben"]
    verborgen = _verborgen(text)
    for name in ("response_type", "client_id", "redirect_uri", "code_challenge", "code_challenge_method", "state"):
        assert verborgen.get(name) == p[name], name  # HTML-escaped und unverändert zurückgelesen
    assert "wahl" not in verborgen
    assert _codes(buha) == []  # die Seite selbst stellt noch keinen Code aus


async def test_ac1_web_app_behaelt_ihre_csp(dienst_client):
    antwort = await dienst_client.get("/")
    assert antwort.status == 200
    assert "form-action 'none'" in antwort.headers["Content-Security-Policy"]


# ---- AC-2: ohne Sitzung zur Anmeldung --------------------------------------------------------------------------------

@pytest.mark.parametrize("cookie", [None, "erfunden-abgelaufen"])
async def test_ac2_ohne_sitzung_302_auf_rueckweg(dienst_client, buha, cookie):
    c = dienst_client
    client_id = await claude_client(c)
    _, challenge = pkce()
    p = _parameter(client_id, challenge, resource=c.basis + "/mcp")
    antwort = await _get(c, p, {"Cookie": f"buha={cookie}"} if cookie else None)
    assert antwort.status == 302, (antwort.status, (await antwort.text())[:300])
    ort = antwort.headers["Location"]
    assert ort.startswith("/?rueckweg="), ort
    q = parse_qs(urlsplit(ort).query)
    assert list(q) == ["rueckweg"] and len(q["rueckweg"]) == 1
    rueckweg = q["rueckweg"][0]
    assert rueckweg.startswith("/authorize?")
    assert parse_qs(urlsplit(rueckweg).query) == {k: [v] for k, v in p.items()}
    assert TITEL not in html.unescape(await antwort.text())
    assert _codes(buha) == []


# ---- AC-3: ungültige Anfragen -> 400 ohne Umleitung -----------------------------------------------------------------

def _fall_paare(fall: str, client_id: str, challenge: str, basis: str):
    gueltig = _parameter(client_id, challenge)
    faelle = {
        "fremder_ruecksprung": _parameter(client_id, challenge, redirect_uri="https://boese.example/api/mcp/auth_callback"),
        "ruecksprung_mit_schraegstrich": _parameter(client_id, challenge, redirect_uri=CLAUDE_RUECKSPRUNG + "/"),
        "ruecksprung_fehlt": _parameter(client_id, challenge, redirect_uri=None),
        "unbekannter_client": _parameter("erfundener-unbekannter-client", challenge),
        "client_fehlt": _parameter(client_id, challenge, client_id=None),
        "challenge_zu_kurz": _parameter(client_id, challenge[:42]),
        "challenge_zu_lang": _parameter(client_id, challenge + "A"),
        "challenge_falsche_zeichen": _parameter(client_id, "+" * 43),
        "challenge_fehlt": _parameter(client_id, challenge, code_challenge=None),
        "methode_plain": _parameter(client_id, challenge, code_challenge_method="plain"),
        "methode_fehlt": _parameter(client_id, challenge, code_challenge_method=None),
        "response_type_token": _parameter(client_id, challenge, response_type="token"),
        "response_type_fehlt": _parameter(client_id, challenge, response_type=None),
        "state_fehlt": _parameter(client_id, challenge, state=None),
        "state_leer": _parameter(client_id, challenge, state=""),
        "state_zu_lang": _parameter(client_id, challenge, state="z" * 513),
        "fremde_resource": _parameter(client_id, challenge, resource="https://boese.example/mcp"),
        "resource_ohne_mcp": _parameter(client_id, challenge, resource=basis),
    }
    if fall in faelle:
        return faelle[fall]
    doppelt = fall.removeprefix("doppelt_")
    return list(gueltig.items()) + [(doppelt, gueltig[doppelt])]


FAELLE = ["fremder_ruecksprung", "ruecksprung_mit_schraegstrich", "ruecksprung_fehlt", "unbekannter_client",
          "client_fehlt", "challenge_zu_kurz", "challenge_zu_lang", "challenge_falsche_zeichen", "challenge_fehlt",
          "methode_plain", "methode_fehlt", "response_type_token", "response_type_fehlt", "state_fehlt", "state_leer",
          "state_zu_lang", "fremde_resource", "resource_ohne_mcp", "doppelt_state", "doppelt_client_id",
          "doppelt_redirect_uri", "doppelt_code_challenge"]


@pytest.mark.parametrize("mit_sitzung", [True, False], ids=["mit_sitzung", "ohne_sitzung"])
@pytest.mark.parametrize("fall", FAELLE)
async def test_ac3_ungueltig_400_ohne_umleitung(dienst_client, buha, fall, mit_sitzung):
    c = dienst_client
    koepfe = await _sitzung(c, buha) if mit_sitzung else None
    client_id = await claude_client(c)
    _, challenge = pkce()
    antwort = await _get(c, _fall_paare(fall, client_id, challenge, c.basis), koepfe)
    await _fehlerseite(antwort)
    assert _codes(buha) == []


# ---- AC-4: Erlauben -> Code -> /token (einmal) -> /mcp tools/list ---------------------------------------------------

@pytest.mark.parametrize("mit_resource", [True, False], ids=["mit_resource", "ohne_resource"])
async def test_ac4_erlauben_ganzer_weg(dienst_client, buha, mit_resource):
    c = dienst_client
    koepfe = await _sitzung(c, buha)
    client_id = await claude_client(c)
    verifier, challenge = pkce()
    p = _parameter(client_id, challenge, **({"resource": c.basis + "/mcp"} if mit_resource else {}))
    seite = await _get(c, p, koepfe)
    assert seite.status == 200, (seite.status, (await seite.text())[:300])
    felder = {**_verborgen(await seite.text()), "wahl": "erlauben"}
    antwort = await _post(c, felder, {**koepfe, "Origin": c.basis})
    q = _ruecksprung(antwort)
    assert set(q) == {"code", "state", "iss"}, q
    assert q["state"] == ZUSTAND and q["iss"] == c.basis and q["code"]
    assert len(_codes(buha)) == 1
    tausch = dict(grant_type="authorization_code", code=q["code"], code_verifier=verifier, client_id=client_id,
                  redirect_uri=CLAUDE_RUECKSPRUNG)
    erst = await token_anfrage(c, **tausch)
    assert erst.status == 200, await erst.text()
    t = await erst.json()
    liste = await c.post("/mcp", json={"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
                         headers={"Authorization": "Bearer " + t["access_token"]})
    assert liste.status == 200, await liste.text()
    assert (await liste.json())["result"]["tools"]
    zweit = await token_anfrage(c, **tausch)  # genau einmal: ein zweites Einlösen scheitert (und widerruft die Familie)
    assert zweit.status == 400 and (await zweit.json())["error"] == "invalid_grant"


async def test_ac4_falscher_verifier_tauscht_nicht(dienst_client, buha):
    c = dienst_client
    koepfe = await _sitzung(c, buha)
    client_id = await claude_client(c)
    _, challenge = pkce()
    anderer, _ = pkce()
    antwort = await _post(c, {**_parameter(client_id, challenge), "wahl": "erlauben"}, {**koepfe, "Origin": c.basis})
    q = _ruecksprung(antwort)
    falsch = await token_anfrage(c, grant_type="authorization_code", code=q["code"], code_verifier=anderer,
                                 client_id=client_id, redirect_uri=CLAUDE_RUECKSPRUNG)
    assert falsch.status == 400 and (await falsch.json())["error"] == "invalid_grant"


# ---- AC-5: Abbrechen ohne Code --------------------------------------------------------------------------------------

async def test_ac5_abbrechen_ohne_code(dienst_client, buha):
    c = dienst_client
    koepfe = await _sitzung(c, buha)
    client_id = await claude_client(c)
    _, challenge = pkce()
    antwort = await _post(c, {**_parameter(client_id, challenge), "wahl": "abbrechen"}, {**koepfe, "Origin": c.basis})
    q = _ruecksprung(antwort)
    assert q == {"error": "access_denied", "state": ZUSTAND, "iss": c.basis}
    assert _codes(buha) == []


# ---- AC-6: POST ohne Sitzung, fremde Herkunft, falsche Wahl -----------------------------------------------------------

@pytest.mark.parametrize("cookie", [None, "erfunden-abgelaufen"])
async def test_ac6_post_ohne_sitzung_401(dienst_client, buha, cookie):
    c = dienst_client
    client_id = await claude_client(c)
    _, challenge = pkce()
    koepfe = {"Origin": c.basis, **({"Cookie": f"buha={cookie}"} if cookie else {})}
    antwort = await _post(c, {**_parameter(client_id, challenge), "wahl": "erlauben"}, koepfe)
    assert antwort.status == 401, (antwort.status, (await antwort.text())[:300])
    assert "Location" not in antwort.headers
    assert _codes(buha) == []


@pytest.mark.parametrize("origin", [None, "https://boese.example", "https://claude.ai", "null"])
async def test_ac6_post_fremde_herkunft_403(dienst_client, buha, origin):
    c = dienst_client
    koepfe = await _sitzung(c, buha)
    client_id = await claude_client(c)
    _, challenge = pkce()
    antwort = await _post(c, {**_parameter(client_id, challenge), "wahl": "erlauben"},
                          {**koepfe, **({"Origin": origin} if origin else {})})
    assert antwort.status == 403, (antwort.status, (await antwort.text())[:300])
    assert "Location" not in antwort.headers
    assert _codes(buha) == []


@pytest.mark.parametrize("wahl", ["ja", "", "Erlauben", None, "doppelt"])
async def test_ac6_post_unbekannte_wahl_400(dienst_client, buha, wahl):
    c = dienst_client
    koepfe = await _sitzung(c, buha)
    client_id = await claude_client(c)
    _, challenge = pkce()
    paare = list(_parameter(client_id, challenge).items())
    if wahl == "doppelt":
        paare += [("wahl", "erlauben"), ("wahl", "abbrechen")]
    elif wahl is not None:
        paare.append(("wahl", wahl))
    await _fehlerseite(await _post(c, paare, {**koepfe, "Origin": c.basis}))
    assert _codes(buha) == []


@pytest.mark.parametrize("fall", ["fremder_ruecksprung", "unbekannter_client", "challenge_falsche_zeichen",
                                  "methode_plain", "state_fehlt", "fremde_resource", "doppelt_state"])
async def test_ac6_post_prueft_parameter_erneut(dienst_client, buha, fall):
    c = dienst_client
    koepfe = await _sitzung(c, buha)
    client_id = await claude_client(c)
    _, challenge = pkce()
    paare = _fall_paare(fall, client_id, challenge, c.basis)
    paare = (list(paare.items()) if isinstance(paare, dict) else paare) + [("wahl", "erlauben")]
    await _fehlerseite(await _post(c, paare, {**koepfe, "Origin": c.basis}))
    assert _codes(buha) == []


# ---- #284 AC-7: der Fuß nennt das Trennen in BuHa ---------------------------------------------------------------------

FUSS_284 = "Trennen kannst du die Verbindung in BuHa unter Konto › Claude oder in claude.ai unter Einstellungen › Konnektoren."


async def test_284_ac7_fuss_nennt_trennen_in_buha(dienst_client, buha):
    """GIVEN die Zustimmungsseite mit Sitzung THEN steht im Fuß wörtlich der neue Satz (Katalog und Seite)."""
    import re

    assert texte_de.ZUSTIMMUNG["zustimmung.fuss"] == FUSS_284
    c = dienst_client
    koepfe = await _sitzung(c, buha)
    client_id = await claude_client(c)
    _, challenge = pkce()
    antwort = await _get(c, _parameter(client_id, challenge), koepfe)
    text = await antwort.text()
    assert antwort.status == 200, (antwort.status, text[:300])
    fuesse = [html.unescape(f) for f in re.findall(r'<p class="z-fuss">(.*?)</p>', text, re.S)]
    assert fuesse == [FUSS_284], fuesse
