"""Finom-Kontobewegungen täglich holen (#18): Verbinden im Dienst, Holen mit `belege finom`, Speicher, Sicherheit.

Alles läuft gegen eine Finom-Attrappe (lokaler aiohttp-Testserver, `BELEGE_FINOM_BASIS`); nie gegen das echte Konto.
Alle Bewegungen, Namen, IBAN (DE00…), Schlüssel und die client_id `test-client` sind erfunden.

Festgelegte Schnittstelle (Spec docs/specs/eingang/finom-bewegungen.md):
- `daten/` ist der Ordner von `zustand.json` (`konfig.zustand_pfad.parent`); dort liegen `finom.json`, `bewegungen.sqlite`, `lauf.lock`.
- `finom.json`: `client_id`, `zugang`, `erneuerung`, `ablauf` (Sekunden seit der Epoche), während der Anmeldung `offen`
  mit `state`, `pruefwert` und Zeitpunkt (Uhr des Dienstes, `app_bauen(jetzt=…)`).
- `bewegungen.Speicher(pfad).speichere(liste, jetzt) -> (neu, aktualisiert)`; der Lauf nimmt seine Zeit aus `kern.jetzt_utc()`.
"""
import asyncio
import base64
import fcntl
import hashlib
import json
import os
import re
import sqlite3
import stat
import subprocess
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import aiohttp
import pytest
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer

from belege import cli, config, dienst
from belege.eingang import kern

REPO = Path(__file__).parent.parent
ZUGANG, ERNEUERUNG, CODE = "ZUGANG-GEHEIM-1", "ERNEUERUNG-GEHEIM-1", "CODE-GEHEIM-1"
GEHEIM = re.compile(r"(ZUGANG|ERNEUERUNG|CODE)-GEHEIM-\d+")
SITZUNG = "sitzung-test-1"
WERKZEUG = "transactions__listTransactions"
ZUGANG_TEXT = "Finom-Zugang fehlt oder ist abgelaufen. Neu verbinden:"


def _naiv(wert: str) -> datetime:
    """ISO-Zeitpunkt (mit oder ohne Zone, auch `Z`) als UTC ohne Zone."""
    t = datetime.fromisoformat(wert.replace("Z", "+00:00"))
    return t.astimezone(timezone.utc).replace(tzinfo=None) if t.tzinfo else t


def _b64(daten: bytes) -> str:
    return base64.urlsafe_b64encode(daten).rstrip(b"=").decode()


def bewegung(n: int, zeit: str | None, *, betrag: float = 12.5, richtung: str = "Outgoing", status: str = "Completed",
             erstellt: str | None = None) -> dict:
    """Eine erfundene Bewegung in der Form des Finom-MCP (Zeitpunkte ISO ohne Zone, UTC; Betrag ohne Vorzeichen)."""
    return {"id": f"00000000-0000-4000-8000-{n:012d}", "executed": zeit, "created": erstellt or zeit, "amount": betrag,
            "currency": "EUR", "direction": richtung, "status": status, "paymentType": "Transfer",
            "internalType": "Transfer", "description": f"Erfundene Zahlung {n}", "category": "Software",
            "accountId": "konto-test", "cardId": None, "participantName": f"Beispiel Lieferant {n} GmbH",
            "participantIban": "DE00123456780000000000", "participantBic": "TESTDEFFXXX", "participantId": None,
            "bank": "Testbank", "provider": "test", "authorId": None}


def verlauf(anzahl: int) -> list[dict]:
    """`anzahl` Bewegungen mit verschiedenen Zeitpunkten im November 2026."""
    start = datetime(2026, 11, 1, 9, 0)
    return [bewegung(n, (start + timedelta(hours=7 * n)).isoformat()) for n in range(anzahl)]


class Finom:
    """Attrappe von Finom: OAuth (register, authorize, token) und MCP (Streamable HTTP, JSON oder SSE)."""

    def __init__(self):
        self.bewegungen: list[dict] = []
        self.sse = False
        self.basis = ""
        self.registrierungen: list[dict] = []
        self.token_anfragen: list[dict] = []
        self.anfragen: list[dict] = []  # jede MCP-Nachricht: methode, auth, sitzung, accept, params
        self.codes: dict[str, tuple[str, str]] = {}  # code -> (code_challenge, redirect_uri)
        self.zugaenge = {ZUGANG}
        self.erneuerungen = {ERNEUERUNG}
        self.rotation = 1
        self.token_status: int | None = None  # erzwingt eine Fehlerantwort bei grant_type=refresh_token
        self.mcp_status: int | None = None  # erzwingt eine Fehlerantwort des MCP
        self.verfaelschen = None  # (seite, rpc_antwort) -> rpc_antwort
        self.beim_mcp = None  # wird bei jeder MCP-Anfrage aufgerufen (vor der Prüfung)
        self.seiten = 0
        self.authorize_abfragen: list[dict] = []
        self.ablehnen = False  # #103: leitet wie bei verweigerter Zustimmung mit error statt code zurück

    def app(self) -> web.Application:
        app = web.Application()
        app.router.add_post("/pa/v1/oauth/register", self.register)
        app.router.add_get("/pa/v1/oauth/authorize", self.authorize)
        app.router.add_post("/pa/v1/oauth/token", self.token)
        app.router.add_post("/mcp", self.mcp)
        return app

    @property
    def werkzeuge(self) -> list[str]:
        return [a["params"]["name"] for a in self.anfragen if a["methode"] == "tools/call"]

    @property
    def argumente(self) -> list[dict]:
        return [a["params"].get("arguments") or {} for a in self.anfragen if a["methode"] == "tools/call"]

    async def register(self, r: web.Request) -> web.Response:
        daten = await r.json()
        self.registrierungen.append(daten)
        return web.json_response({"client_id": "test-client", "redirect_uris": daten.get("redirect_uris"),
                                  "token_endpoint_auth_method": "none"}, status=201)

    async def authorize(self, r: web.Request) -> web.Response:
        q = r.query
        self.authorize_abfragen.append(dict(q))
        if self.ablehnen:
            raise web.HTTPFound(f"{q['redirect_uri']}?error=access_denied&error_description=FEHLER-GEHEIM-1&state={q['state']}")
        if q.get("client_id") != "test-client" or q.get("response_type") != "code" or q.get("code_challenge_method") != "S256":
            return web.Response(status=400, text="falsche Anfrage")
        self.codes[CODE] = (q["code_challenge"], q["redirect_uri"])
        raise web.HTTPFound(f"{q['redirect_uri']}?code={CODE}&state={q['state']}")

    async def _formular(self, r: web.Request) -> dict:
        if r.content_type == "application/json":
            return dict(await r.json())
        return dict(await r.post())

    async def token(self, r: web.Request) -> web.Response:
        d = await self._formular(r)
        self.token_anfragen.append(d)
        if d.get("client_id") != "test-client" or "client_secret" in d:
            return web.json_response({"error": "invalid_client"}, status=401)
        if d.get("grant_type") == "authorization_code":
            erwartet = self.codes.pop(d.get("code", ""), None)
            pruef = _b64(hashlib.sha256(d.get("code_verifier", "").encode()).digest())
            if erwartet is None or erwartet != (pruef, d.get("redirect_uri")):
                return web.json_response({"error": "invalid_grant"}, status=400)
            return web.json_response({"access_token": ZUGANG, "refresh_token": ERNEUERUNG, "token_type": "Bearer",
                                      "expires_in": 3600})
        if d.get("grant_type") == "refresh_token":
            alt = d.get("refresh_token", "")
            if self.token_status:
                return web.json_response({"error": "invalid_grant" if self.token_status < 500 else "server_error",
                                          "error_description": f"Schlüssel {alt} abgelehnt"}, status=self.token_status)
            if alt not in self.erneuerungen:
                return web.json_response({"error": "invalid_grant", "error_description": f"{alt} unbekannt"}, status=400)
            self.rotation += 1
            zugang, erneuerung = f"ZUGANG-GEHEIM-{self.rotation}", f"ERNEUERUNG-GEHEIM-{self.rotation}"
            self.zugaenge, self.erneuerungen = {zugang}, {erneuerung}
            return web.json_response({"access_token": zugang, "refresh_token": erneuerung, "token_type": "Bearer",
                                      "expires_in": 3600})
        return web.json_response({"error": "unsupported_grant_type"}, status=400)

    def seite(self, args: dict) -> dict:
        """Nach „feed date“ (executed, sonst created) absteigend, Grenze 10, dateFrom inklusiv, dateBefore exklusiv."""
        feed = lambda b: _naiv(b["executed"] or b["created"])  # noqa: E731
        liste = list(self.bewegungen)
        if args.get("dateFrom"):
            liste = [b for b in liste if feed(b) >= _naiv(args["dateFrom"])]
        if args.get("dateBefore"):
            liste = [b for b in liste if feed(b) < _naiv(args["dateBefore"])]
        liste.sort(key=lambda b: (feed(b), b["id"]), reverse=True)
        grenze = min(int(args.get("limit") or 10), 10)
        return {"transactions": liste[:grenze], "limitReached": len(liste) > grenze, "limit": grenze,
                "hint": "Mit dateBefore weiterblättern"}

    def _antwort(self, rpc: dict, kopf: dict | None = None) -> web.Response:
        if self.sse:
            text = "event: message\ndata: " + json.dumps(rpc) + "\n\n"
            return web.Response(text=text, content_type="text/event-stream", headers=kopf)
        return web.json_response(rpc, headers=kopf)

    async def mcp(self, r: web.Request) -> web.Response:
        n = await r.json()
        auth = r.headers.get("Authorization")
        self.anfragen.append({"methode": n.get("method"), "auth": auth, "sitzung": r.headers.get("Mcp-Session-Id"),
                              "accept": r.headers.get("Accept", ""), "params": n.get("params") or {}})
        if self.beim_mcp:
            self.beim_mcp()
        if auth not in {f"Bearer {z}" for z in self.zugaenge}:
            return web.json_response({"error": "invalid_token"}, status=401)
        if self.mcp_status:
            return web.Response(status=self.mcp_status, text=f"interner Fehler bei {auth}")
        if n.get("method") == "initialize":
            ergebnis = {"protocolVersion": (n.get("params") or {}).get("protocolVersion", "2025-06-18"),
                        "capabilities": {"tools": {}}, "serverInfo": {"name": "finom-attrappe", "version": "1"}}
            return self._antwort({"jsonrpc": "2.0", "id": n["id"], "result": ergebnis}, {"Mcp-Session-Id": SITZUNG})
        if "id" not in n:
            return web.Response(status=202)
        if r.headers.get("Mcp-Session-Id") != SITZUNG:
            return web.Response(status=400, text="ohne Sitzung")
        if n.get("method") != "tools/call" or n["params"].get("name") != WERKZEUG:
            return self._antwort({"jsonrpc": "2.0", "id": n["id"], "error": {"code": -32601, "message": "unbekannt"}})
        self.seiten += 1
        inhalt = self.seite(n["params"].get("arguments") or {})
        rpc = {"jsonrpc": "2.0", "id": n["id"],
               "result": {"content": [{"type": "text", "text": json.dumps(inhalt)}], "isError": False}}
        if self.verfaelschen:
            rpc = self.verfaelschen(self.seiten, rpc)
        return self._antwort(rpc)


@pytest.fixture
async def finom(monkeypatch):
    f = Finom()
    server = TestServer(f.app())
    await server.start_server()
    f.basis = str(server.make_url("")).rstrip("/")
    monkeypatch.setenv("BELEGE_FINOM_BASIS", f.basis)
    yield f
    await server.close()


class Umgebung:
    """config.toml mit lokalem Archiv und daten/ unter tmp_path; `belege()` ruft `belege finom` in einem eigenen Faden."""

    def __init__(self, ordner: Path, capsys):
        (ordner / "daten").mkdir(parents=True)
        self.config_pfad = ordner / "config.toml"
        self.config_pfad.write_text('[archiv]\ntyp = "lokal"\npfad = "archiv"\n'
                                    '[index]\npfad = "manifest.jsonl"\nzustand = "daten/zustand.json"\n', encoding="utf-8")
        self.konfig = config.lade(self.config_pfad)
        self.daten = self.konfig.zustand_pfad.parent
        self.zugang_datei = self.daten / "finom.json"
        self.db = self.daten / "bewegungen.sqlite"
        self._capsys = capsys

    def verbunden(self, ablauf_in: float = 3600, **mehr) -> None:
        inhalt = {"client_id": "test-client", "zugang": ZUGANG, "erneuerung": ERNEUERUNG,
                  "ablauf": time.time() + ablauf_in, **mehr}
        self.schreibe_zugang(inhalt)

    def schreibe_zugang(self, inhalt: dict) -> None:
        self.zugang_datei.write_text(json.dumps(inhalt), encoding="utf-8")
        self.zugang_datei.chmod(0o600)

    def zugang(self) -> dict:
        return json.loads(self.zugang_datei.read_text(encoding="utf-8"))

    def zugang_roh(self) -> bytes | None:
        return self.zugang_datei.read_bytes() if self.zugang_datei.exists() else None

    def zustand(self) -> dict:
        return kern.lade_zustand(self.konfig.zustand_pfad)

    def setze_zustand(self, **werte) -> None:
        kern.speichere_zustand(self.konfig.zustand_pfad, {**self.zustand(), **werte})

    def zeilen(self) -> list[dict]:
        if not self.db.exists():
            return []
        verbindung = sqlite3.connect(self.db)
        verbindung.row_factory = sqlite3.Row
        try:
            return [dict(z) for z in verbindung.execute("SELECT * FROM transaktion ORDER BY finom_id")]
        except sqlite3.OperationalError:  # Tabelle (noch) nicht angelegt
            return []
        finally:
            verbindung.close()

    async def belege(self) -> tuple[int, str, str]:
        self._capsys.readouterr()
        rc = await asyncio.to_thread(cli.main, ["--config", str(self.config_pfad), "finom"])
        erg = self._capsys.readouterr()
        return rc, erg.out, erg.err


@pytest.fixture
def umgebung(tmp_path, capsys, monkeypatch) -> Umgebung:
    monkeypatch.delenv("BELEGE_SPERRE_GEHALTEN", raising=False)
    return Umgebung(tmp_path / "buchhaltung", capsys)


@pytest.fixture
async def dienst_client(aiohttp_client, aiohttp_unused_port, buha, umgebung, finom):
    """Dienst mit Konfiguration und angemeldetem Gerät (echter Weg); `c.kopf` trägt das Cookie."""
    port = aiohttp_unused_port()
    app = dienst.app_bauen(buha.einstellungen(port), jetzt=buha.uhr, konfig=umgebung.konfig)
    c = await aiohttp_client(app, server_kwargs={"port": port})
    c.basis, c.rueckruf = f"http://127.0.0.1:{port}", f"http://127.0.0.1:{port}/api/finom/rueckruf"
    c.kopf = {"Cookie": f"buha={await buha.anmelden(c, c.basis)}"}
    return c


async def _verbinden(c) -> aiohttp.ClientResponse:
    return await c.get("/api/finom/verbinden", headers=c.kopf, allow_redirects=False)


def _abfrage(adresse: str) -> dict:
    return {k: v[0] for k, v in parse_qs(urlsplit(adresse).query).items()}


async def _bei_finom_bestaetigen(ort: str) -> str:
    """Der Browser folgt der Weiterleitung zu Finom; Finom leitet mit code und state zurück (Adresse des Rücksprungs)."""
    async with aiohttp.ClientSession() as s:
        r = await s.get(ort, allow_redirects=False)
        assert r.status == 302, await r.text()
        return r.headers["Location"]


async def _rueckruf(c, adresse: str) -> aiohttp.ClientResponse:
    teil = urlsplit(adresse)
    return await c.get(teil.path + ("?" + teil.query if teil.query else ""), headers=c.kopf, allow_redirects=False)


def _rechte(pfad: Path) -> int:
    return stat.S_IMODE(pfad.stat().st_mode)


# ---- AC-1: Verbinden registriert und leitet weiter -----------------------------------------------------------------

async def test_ac1_verbinden_registriert_und_leitet_weiter(dienst_client, finom, umgebung):
    c = dienst_client
    antwort = await _verbinden(c)
    assert antwort.status == 302, await antwort.text()
    ort = antwort.headers["Location"]
    assert ort.startswith(finom.basis + "/pa/v1/oauth/authorize?")
    q = _abfrage(ort)
    assert q["response_type"] == "code" and q["client_id"] == "test-client" and q["redirect_uri"] == c.rueckruf
    assert q["code_challenge_method"] == "S256" and len(q["state"]) >= 32 and q["code_challenge"]

    assert len(finom.registrierungen) == 1
    reg = finom.registrierungen[0]
    assert reg["token_endpoint_auth_method"] == "none" and reg["redirect_uris"] == [c.rueckruf]
    assert {"authorization_code", "refresh_token"} <= set(reg["grant_types"])

    gespeichert = umgebung.zugang()
    assert gespeichert["client_id"] == "test-client" and _rechte(umgebung.zugang_datei) == 0o600
    assert gespeichert["offen"]["state"] == q["state"]
    assert _b64(hashlib.sha256(gespeichert["offen"]["pruefwert"].encode()).digest()) == q["code_challenge"]
    assert gespeichert["offen"]["pruefwert"] not in ort

    # Ein zweites Verbinden registriert nicht erneut, erzeugt aber einen neuen state.
    zweite = await _verbinden(c)
    assert zweite.status == 302 and len(finom.registrierungen) == 1
    assert _abfrage(zweite.headers["Location"])["state"] != q["state"]


async def test_ac1_verbinden_ohne_sitzung_gesperrt(aiohttp_client, aiohttp_unused_port, buha, umgebung, finom):
    port = aiohttp_unused_port()
    app = dienst.app_bauen(buha.einstellungen(port), jetzt=buha.uhr, konfig=umgebung.konfig)
    c = await aiohttp_client(app, server_kwargs={"port": port})
    for pfad in ("/api/finom/verbinden", f"/api/finom/rueckruf?code={CODE}&state=egal"):
        antwort = await c.get(pfad, allow_redirects=False)
        assert antwort.status == 401 and await antwort.json() == {"fehler": "anmeldung"}
    assert finom.registrierungen == [] and not umgebung.zugang_datei.exists()


async def test_ac1_ohne_konfiguration_503(aiohttp_client, aiohttp_unused_port, buha, finom):
    port = aiohttp_unused_port()
    c = await aiohttp_client(dienst.app_bauen(buha.einstellungen(port), jetzt=buha.uhr), server_kwargs={"port": port})
    kopf = {"Cookie": f"buha={await buha.anmelden(c, f'http://127.0.0.1:{port}')}"}
    antwort = await c.get("/api/finom/verbinden", headers=kopf, allow_redirects=False)
    assert antwort.status == 503 and await antwort.json() == {"fehler": "archiv"}
    assert finom.registrierungen == []


# ---- Zugriffsprotokoll (#72): code und state des Rücksprungs gehören in kein Protokoll ------------------------------

async def test_rueckruf_abfrage_fehlt_im_zugriffsprotokoll(aiohttp_client, aiohttp_unused_port, buha, umgebung, finom, caplog):
    caplog.set_level("INFO", logger="aiohttp.access")
    port = aiohttp_unused_port()
    app = dienst.app_bauen(buha.einstellungen(port), jetzt=buha.uhr, konfig=umgebung.konfig)
    server = TestServer(app, port=port)
    await server.start_server(access_log_class=dienst.Zugriffsprotokoll)
    c = TestClient(server)
    await c.start_server()
    kopf = {"Cookie": f"buha={await buha.anmelden(c, f'http://127.0.0.1:{port}')}"}
    await c.get("/api/finom/rueckruf?code=erfundener-code-4711&state=erfundener-state-0815", headers=kopf, allow_redirects=False)
    await c.get("/api/finom/verbinden?x=sichtbar", headers=kopf, allow_redirects=False)
    zeilen = [r.getMessage() for r in caplog.records if r.name == "aiohttp.access"]
    rueck = [z for z in zeilen if "/api/finom/rueckruf" in z]
    assert rueck and not any(w in z for z in zeilen for w in ("erfundener-code-4711", "erfundener-state-0815", "code="))
    assert '"GET /api/finom/rueckruf HTTP/1.1"' in rueck[0]
    assert any("/api/finom/verbinden?x=sichtbar" in z for z in zeilen)  # andere Pfade bleiben unverändert
    await c.close()


def test_dienst_startet_mit_gekuerztem_zugriffsprotokoll(monkeypatch, tmp_path):
    for name in [n for n in os.environ if n.startswith("BUHA_")]:
        monkeypatch.delenv(name)
    monkeypatch.setenv("BUHA_DATEN", str(tmp_path))
    aufrufe = []
    monkeypatch.setattr(dienst.web, "run_app", lambda app, **kw: aufrufe.append(kw))
    dienst.starten(9103)
    assert aufrufe[0]["access_log_class"] is dienst.Zugriffsprotokoll


# ---- AC-2: Rücksprung ----------------------------------------------------------------------------------------------

async def test_ac2_rueckruf_tauscht_code_und_speichert(dienst_client, finom, umgebung):
    c = dienst_client
    zurueck = await _bei_finom_bestaetigen((await _verbinden(c)).headers["Location"])
    antwort = await _rueckruf(c, zurueck)
    text = await antwort.text()
    assert antwort.status == 200, text
    assert "Finom ist verbunden" in text and not GEHEIM.search(text)
    assert antwort.headers.get("Cache-Control") == "no-store"

    anfrage = finom.token_anfragen[-1]
    assert anfrage["grant_type"] == "authorization_code" and anfrage["code"] == CODE and anfrage["code_verifier"]
    gespeichert = umgebung.zugang()
    assert gespeichert["zugang"] == ZUGANG and gespeichert["erneuerung"] == ERNEUERUNG
    assert gespeichert["client_id"] == "test-client" and "offen" not in gespeichert
    assert gespeichert["ablauf"] > time.time() + 3000  # expires_in 3600
    assert _rechte(umgebung.zugang_datei) == 0o600
    assert [p.name for p in umgebung.daten.iterdir() if p.name.startswith("finom") and p.name != "finom.json"] == []


@pytest.mark.parametrize("fall", ["falscher_state", "ohne_state", "ohne_offen"])
async def test_ac2_rueckruf_falscher_state_400_nichts_gespeichert(dienst_client, finom, umgebung, fall):
    c = dienst_client
    if fall != "ohne_offen":
        await _verbinden(c)
    vorher = umgebung.zugang_roh()
    pfad = {"falscher_state": f"/api/finom/rueckruf?code={CODE}&state=" + "x" * 43,
            "ohne_state": f"/api/finom/rueckruf?code={CODE}",
            "ohne_offen": f"/api/finom/rueckruf?code={CODE}&state=" + "x" * 43}[fall]
    antwort = await c.get(pfad, headers=c.kopf, allow_redirects=False)
    assert antwort.status == 400 and SEITE_FEHLER in await antwort.text()
    assert umgebung.zugang_roh() == vorher and finom.token_anfragen == []


async def test_ac2_rueckruf_state_nach_10_minuten_abgelaufen(dienst_client, finom, umgebung, buha):
    c = dienst_client
    zurueck = await _bei_finom_bestaetigen((await _verbinden(c)).headers["Location"])
    vorher = umgebung.zugang_roh()
    buha.uhr.vor(10 * 60 + 1)
    antwort = await _rueckruf(c, zurueck)
    assert antwort.status == 400 and SEITE_FEHLER in await antwort.text()
    assert umgebung.zugang_roh() == vorher and finom.token_anfragen == []
    # Gegenprobe: innerhalb von 10 Minuten gelingt es.
    zurueck = await _bei_finom_bestaetigen((await _verbinden(c)).headers["Location"])
    buha.uhr.vor(9 * 60)
    assert (await _rueckruf(c, zurueck)).status == 200


# ---- AC-3: erster Lauf holt den gesamten Verlauf, zweiter legt nichts doppelt an -----------------------------------

async def test_ac3_erster_lauf_holt_gesamten_verlauf(umgebung, finom):
    finom.bewegungen = verlauf(25)
    finom.bewegungen[0].update(amount=19.99, direction="Outgoing")
    finom.bewegungen[1].update(amount=1234.5, direction="Incoming")
    umgebung.verbunden()
    rc, out, err = await umgebung.belege()
    assert rc == 0, err
    assert "25 Bewegungen geholt, 25 neu, 0 aktualisiert" in out

    zeilen = {z["finom_id"]: z for z in umgebung.zeilen()}
    assert set(zeilen) == {b["id"] for b in finom.bewegungen}
    erste, zweite = zeilen[finom.bewegungen[0]["id"]], zeilen[finom.bewegungen[1]["id"]]
    assert erste["betrag"] == -1999 and isinstance(erste["betrag"], int) and zweite["betrag"] == 123450
    assert erste["waehrung"] == "EUR" and erste["richtung"] == "Outgoing" and erste["status"] == "Completed"
    assert erste["gegenpartei"] == "Beispiel Lieferant 0 GmbH" and erste["iban"] == "DE00123456780000000000"
    assert erste["zweck"] == "Erfundene Zahlung 0" and erste["kategorie"] == "Software"
    assert _naiv(erste["datum"]) == _naiv(finom.bewegungen[0]["executed"])
    assert json.loads(erste["roh"]) == finom.bewegungen[0]
    assert erste["erstmals"] == erste["zuletzt"]

    assert all("dateFrom" not in a for a in finom.argumente)  # erster Lauf: gesamter Verlauf
    assert "dateBefore" not in finom.argumente[0] and all("dateBefore" in a for a in finom.argumente[1:])
    assert 3 <= finom.seiten <= 4
    assert _naiv(umgebung.zustand()["finom_letzter_lauf"]) <= datetime.now(timezone.utc).replace(tzinfo=None)


async def test_ac3_zweiter_lauf_legt_nichts_doppelt_an(umgebung, finom):
    finom.bewegungen = verlauf(25)
    umgebung.verbunden()
    assert (await umgebung.belege())[0] == 0
    rc, out, err = await umgebung.belege()
    assert rc == 0, err
    assert re.search(r"\d+ Bewegungen geholt, 0 neu, \d+ aktualisiert", out), out
    assert len(umgebung.zeilen()) == 25


# ---- AC-4: Statuswechsel per finom_id, Überlappung 7 Tage ----------------------------------------------------------

async def test_ac4_statuswechsel_aktualisiert_per_finom_id(umgebung, finom, monkeypatch):
    uhr = {"jetzt": "2026-12-20T05:17:00+00:00"}
    monkeypatch.setattr(kern, "jetzt_utc", lambda: uhr["jetzt"])
    offen = bewegung(7, None, status="ToPay", erstellt="2026-12-18T10:00:00")
    finom.bewegungen = [offen]
    umgebung.verbunden()
    rc, out, err = await umgebung.belege()
    assert rc == 0 and "1 Bewegungen geholt, 1 neu, 0 aktualisiert" in out, err

    uhr["jetzt"] = "2026-12-21T05:17:00+00:00"
    finom.bewegungen = [{**offen, "status": "Completed", "executed": "2026-12-19T08:00:00"}]
    rc, out, err = await umgebung.belege()
    assert rc == 0 and "1 Bewegungen geholt, 0 neu, 1 aktualisiert" in out, err

    [zeile] = umgebung.zeilen()
    assert zeile["status"] == "Completed" and _naiv(zeile["datum"]) == datetime(2026, 12, 19, 8, 0)
    assert _naiv(zeile["erstmals"]) == datetime(2026, 12, 20, 5, 17)
    assert _naiv(zeile["zuletzt"]) == datetime(2026, 12, 21, 5, 17)
    assert _naiv(umgebung.zustand()["finom_letzter_lauf"]) == datetime(2026, 12, 21, 5, 17)


async def test_ac4_speicher_upsert_direkt(tmp_path):
    from belege import bewegungen

    s = bewegungen.Speicher(tmp_path / "daten" / "bewegungen.sqlite")
    alt = bewegung(3, None, status="ToPay", erstellt="2026-12-18T10:00:00")
    assert s.speichere([alt], "2026-12-20T05:17:00+00:00") == (1, 0)
    assert s.speichere([{**alt, "status": "Completed", "executed": "2026-12-19T08:00:00"}],
                       "2026-12-21T05:17:00+00:00") == (0, 1)


async def test_ac4_ueberlappung_sieben_tage_im_dateFrom(umgebung, finom):
    finom.bewegungen = [bewegung(1, "2026-12-15T09:00:00")]
    umgebung.verbunden()
    umgebung.setze_zustand(finom_letzter_lauf="2026-12-10T05:17:00+00:00")
    rc, _, err = await umgebung.belege()
    assert rc == 0, err
    assert finom.argumente and all(_naiv(a["dateFrom"]) == datetime(2026, 12, 3, 5, 17) for a in finom.argumente)


# ---- AC-5: Seitengrenze --------------------------------------------------------------------------------------------

async def test_ac5_gleicher_zeitpunkt_an_seitengrenze_nichts_verloren(umgebung, finom):
    neuer = [bewegung(n, f"2026-11-{20 + n:02d}T09:00:00") for n in range(8)]
    gleich = [bewegung(n, "2026-11-10T12:00:00") for n in range(8, 14)]  # Seite 1 endet mitten in dieser Gruppe
    finom.bewegungen = neuer + gleich + [bewegung(14, "2026-11-01T08:00:00")]
    umgebung.verbunden()
    rc, out, err = await umgebung.belege()
    assert rc == 0, err
    assert "15 Bewegungen geholt, 15 neu, 0 aktualisiert" in out
    assert {z["finom_id"] for z in umgebung.zeilen()} == {b["id"] for b in finom.bewegungen}


async def test_ac5_seite_ohne_neue_kennung_bricht_ab(umgebung, finom):
    finom.bewegungen = [bewegung(n, "2026-11-10T12:00:00") for n in range(12)]  # mehr als eine Seite, ein Zeitpunkt
    umgebung.verbunden()
    umgebung.setze_zustand(finom_letzter_lauf="2026-11-01T05:17:00+00:00")
    rc, _, err = await umgebung.belege()
    assert rc == 1 and err.strip()
    assert umgebung.zeilen() == [] and umgebung.zustand()["finom_letzter_lauf"] == "2026-11-01T05:17:00+00:00"
    assert finom.seiten <= 3  # kein Endlosblättern


# ---- AC-6: Erneuerung mit Rotation ---------------------------------------------------------------------------------

@pytest.mark.parametrize("ablauf_in", [-10, 30])
async def test_ac6_erneuerung_speichert_rotierten_schluessel_zuerst(umgebung, finom, ablauf_in):
    finom.bewegungen = verlauf(3)
    finom.zugaenge = set()  # der alte Zugangsschlüssel gilt bei Finom nicht mehr
    umgebung.verbunden(ablauf_in=ablauf_in)
    beim_abruf = []
    finom.beim_mcp = lambda: beim_abruf.append(umgebung.zugang()) if not beim_abruf else None
    rc, _, err = await umgebung.belege()
    assert rc == 0, err
    anfrage = finom.token_anfragen[0]
    assert anfrage["grant_type"] == "refresh_token" and anfrage["refresh_token"] == ERNEUERUNG
    assert anfrage["client_id"] == "test-client"
    assert beim_abruf[0]["erneuerung"] == "ERNEUERUNG-GEHEIM-2" and beim_abruf[0]["zugang"] == "ZUGANG-GEHEIM-2"
    assert umgebung.zugang()["ablauf"] > time.time() + 3000 and _rechte(umgebung.zugang_datei) == 0o600
    assert len(umgebung.zeilen()) == 3


async def test_ac6_gueltiger_zugang_wird_nicht_erneuert(umgebung, finom):
    finom.bewegungen = verlauf(2)
    umgebung.verbunden(ablauf_in=3600)
    rc, _, err = await umgebung.belege()
    assert rc == 0, err
    assert finom.token_anfragen == [] and umgebung.zugang()["erneuerung"] == ERNEUERUNG


async def test_ac6_absturz_nach_erneuerung_schluessel_gesichert(umgebung, finom):
    finom.bewegungen = verlauf(3)
    finom.zugaenge = set()
    finom.mcp_status = 500  # der Lauf scheitert nach der Erneuerung
    umgebung.verbunden(ablauf_in=-10)
    rc, _, _ = await umgebung.belege()
    assert rc == 1
    assert umgebung.zugang()["erneuerung"] == "ERNEUERUNG-GEHEIM-2"  # der alte gilt bei Finom nicht mehr
    finom.mcp_status = None
    rc, _, err = await umgebung.belege()
    assert rc == 0, err
    assert len(umgebung.zeilen()) == 3


# ---- AC-7: Zugang fehlt oder abgelaufen (4), andere Fehler (1) -----------------------------------------------------

@pytest.mark.parametrize("inhalt", [None, {"client_id": "test-client"},
                                    {"client_id": "test-client", "offen": {"state": "s", "pruefwert": "p", "seit": 1}}])
async def test_ac7_nie_verbunden_exit_4(umgebung, finom, inhalt):
    finom.bewegungen = verlauf(2)
    if inhalt is not None:
        umgebung.schreibe_zugang(inhalt)
    rc, _, err = await umgebung.belege()
    assert rc == 4
    assert ZUGANG_TEXT in err and "/api/finom/verbinden" in err
    assert umgebung.zeilen() == [] and finom.anfragen == []


@pytest.mark.parametrize("status", [400, 401])
async def test_ac7_invalid_grant_exit_4_mit_text(umgebung, finom, status):
    finom.bewegungen = verlauf(2)
    finom.token_status = status
    umgebung.verbunden(ablauf_in=-10)
    rc, out, err = await umgebung.belege()
    assert rc == 4
    assert ZUGANG_TEXT in err and "/api/finom/verbinden" in err
    assert not GEHEIM.search(out + err)  # Finoms Fehlertext nennt den Schlüssel; er wird gekürzt
    assert umgebung.zeilen() == [] and finom.anfragen == []


async def test_ac7_mcp_401_exit_4(umgebung, finom):
    finom.bewegungen = verlauf(2)
    finom.zugaenge = set()  # Finom hat den Zugang widerrufen, obwohl er laut Datei noch gilt
    umgebung.verbunden(ablauf_in=3600)
    rc, out, err = await umgebung.belege()
    assert rc == 4 and ZUGANG_TEXT in err and not GEHEIM.search(out + err)
    assert umgebung.zeilen() == []


@pytest.mark.parametrize("fall", ["netz", "token_5xx", "mcp_5xx"])
async def test_ac7_netzfehler_exit_1(umgebung, finom, fall, monkeypatch, unused_tcp_port):
    finom.bewegungen = verlauf(2)
    if fall == "netz":
        monkeypatch.setenv("BELEGE_FINOM_BASIS", f"http://127.0.0.1:{unused_tcp_port}")
        umgebung.verbunden()
    elif fall == "token_5xx":
        finom.token_status = 503
        umgebung.verbunden(ablauf_in=-10)
    else:
        finom.mcp_status = 503
        umgebung.verbunden()
    rc, out, err = await umgebung.belege()
    assert rc == 1 and err.strip()
    assert ZUGANG_TEXT not in err and not GEHEIM.search(out + err) and "Authorization" not in out + err
    assert umgebung.zeilen() == []


# ---- AC-8: unbekannte Antwort ist ein Fehler, nichts wird gespeichert -------------------------------------------

def _inhalt_aendern(aenderung):
    def verfaelschen(rpc):
        inhalt = json.loads(rpc["result"]["content"][0]["text"])
        aenderung(inhalt)
        rpc["result"]["content"][0]["text"] = json.dumps(inhalt)
        return rpc
    return verfaelschen


VERFAELSCHT = {
    "ohne_transactions": _inhalt_aendern(lambda i: i.pop("transactions")),
    "transactions_keine_liste": _inhalt_aendern(lambda i: i.update(transactions={"anzahl": 3})),
    "bewegung_ohne_id": _inhalt_aendern(lambda i: i["transactions"][0].pop("id")),
    "bewegung_ohne_amount": _inhalt_aendern(lambda i: i["transactions"][-1].pop("amount")),
    "jsonrpc_fehler": lambda rpc: {"jsonrpc": "2.0", "id": rpc["id"], "error": {"code": -32000, "message": "kaputt"}},
    "unbekanntes_ergebnis": lambda rpc: {"jsonrpc": "2.0", "id": rpc["id"], "result": {"irgendwas": 1}},
    "werkzeug_fehler": lambda rpc: {"jsonrpc": "2.0", "id": rpc["id"],
                                    "result": {"content": [{"type": "text", "text": "Fehler"}], "isError": True}},
    "kein_json": lambda rpc: {"jsonrpc": "2.0", "id": rpc["id"],
                              "result": {"content": [{"type": "text", "text": "keine Daten"}], "isError": False}},
}


@pytest.mark.parametrize("fall,seite", [(f, 1) for f in VERFAELSCHT] + [("bewegung_ohne_id", 2), ("jsonrpc_fehler", 3)])
async def test_ac8_unbekannte_antwort_ist_fehler_und_speichert_nichts(umgebung, finom, fall, seite):
    finom.bewegungen = verlauf(25)
    finom.verfaelschen = lambda nr, rpc: VERFAELSCHT[fall](rpc) if nr == seite else rpc
    umgebung.verbunden()
    rc, out, err = await umgebung.belege()
    assert rc == 1 and err.strip()
    assert not GEHEIM.search(out + err) and "Authorization" not in out + err
    assert umgebung.zeilen() == []  # auch nicht die Bewegungen der Seiten davor


async def test_ac8_letzter_lauf_bleibt_bei_fehler(umgebung, finom):
    finom.bewegungen = verlauf(25)
    finom.verfaelschen = lambda nr, rpc: VERFAELSCHT["ohne_transactions"](rpc) if nr == 2 else rpc
    umgebung.verbunden()
    umgebung.setze_zustand(finom_letzter_lauf="2026-10-01T05:17:00+00:00", gmail_letzter_lauf="2026-12-21T05:17:00+00:00")
    vorher = umgebung.zustand()
    rc, _, _ = await umgebung.belege()
    assert rc == 1
    assert umgebung.zustand() == vorher


# ---- Nacharbeit Adversary F001/F002: Richtung streng, Betrag umrechenbar, sonst Exit 1 ohne Speichern ----------

@pytest.mark.parametrize("feld,wert", [("direction", "outgoing"), ("direction", None), ("direction", "Foo"),
                                       ("amount", "abc"), ("amount", "NaN"), ("amount", "Infinity"),
                                       ("amount", {"wert": 1})])
async def test_f001_f002_unbekannte_richtung_oder_betrag_exit_1(umgebung, finom, feld, wert):
    finom.bewegungen = verlauf(12)
    finom.bewegungen[11][feld] = wert  # letzte Bewegung der zweiten Seite: die davor wären schon umgerechnet
    umgebung.verbunden()
    umgebung.setze_zustand(finom_letzter_lauf="2026-10-01T05:17:00+00:00")
    rc, out, err = await umgebung.belege()
    assert rc == 1 and "Finom-Abruf gescheitert" in err and "Traceback" not in out + err
    assert not GEHEIM.search(out + err)
    assert umgebung.zeilen() == [] and umgebung.zustand()["finom_letzter_lauf"] == "2026-10-01T05:17:00+00:00"


def test_f001_speicher_rollt_bei_fehler_mitten_in_der_liste_zurueck(tmp_path):
    from belege import bewegungen

    s = bewegungen.Speicher(tmp_path / "daten" / "bewegungen.sqlite")
    alt = bewegung(1, "2026-11-01T09:00:00", status="ToPay")
    assert s.speichere([alt], "2026-12-20T05:17:00+00:00") == (1, 0)
    with pytest.raises(Exception):
        s.speichere([{**alt, "status": "Completed"}, bewegung(2, "2026-11-02T09:00:00", richtung="Foo")],
                    "2026-12-21T05:17:00+00:00")
    verbindung = sqlite3.connect(s.pfad)
    try:
        assert verbindung.execute("SELECT finom_id, status, zuletzt FROM transaktion").fetchall() == [
            (alt["id"], "ToPay", "2026-12-20T05:17:00+00:00")]
    finally:
        verbindung.close()


# ---- AC-9: MCP-Ablauf mit Sitzung und SSE, nur lesend ------------------------------------------------------------

async def test_ac9_mcp_ablauf_mit_sitzung_und_sse(umgebung, finom):
    finom.sse = True
    finom.bewegungen = verlauf(25)
    umgebung.verbunden()
    rc, _, err = await umgebung.belege()
    assert rc == 0, err
    methoden = [a["methode"] for a in finom.anfragen]
    assert methoden[:2] == ["initialize", "notifications/initialized"] and set(methoden[2:]) == {"tools/call"}
    assert all(a["auth"] == f"Bearer {ZUGANG}" for a in finom.anfragen)
    assert finom.anfragen[0]["sitzung"] is None and all(a["sitzung"] == SITZUNG for a in finom.anfragen[1:])
    assert all("application/json" in a["accept"] and "text/event-stream" in a["accept"] for a in finom.anfragen)
    assert finom.anfragen[0]["params"].get("protocolVersion") and finom.anfragen[0]["params"].get("clientInfo")
    assert len(umgebung.zeilen()) == 25


async def test_ac9_nur_lesendes_werkzeug(umgebung, finom):
    finom.bewegungen = verlauf(12)
    umgebung.verbunden()
    rc, _, err = await umgebung.belege()
    assert rc == 0, err
    assert finom.werkzeuge and set(finom.werkzeuge) == {WERKZEUG}
    quelle = (REPO / "src" / "belege" / "eingang" / "finom.py").read_text(encoding="utf-8")
    genannte = set(re.findall(r"\b(?:transactions|wallets|cards|payments|invoices|transfers)__[A-Za-z]+", quelle))
    assert genannte == {WERKZEUG}


# ---- AC-11: keine Geheimnisse in Protokoll, Ausgabe oder Antwort; Rechte -----------------------------------------

async def test_ac11_schluessel_nie_im_protokoll_oder_antwort(dienst_client, finom, umgebung, caplog):
    import logging

    caplog.set_level(logging.DEBUG)
    c, texte = dienst_client, []
    verbinden = await _verbinden(c)
    texte += [await verbinden.text()]
    offen = umgebung.zugang()["offen"]
    geheim = [offen["state"], offen["pruefwert"]]
    assert offen["pruefwert"] not in verbinden.headers["Location"]
    zurueck = await _bei_finom_bestaetigen(verbinden.headers["Location"])
    rueckruf = await _rueckruf(c, zurueck)
    assert rueckruf.status == 200
    texte += [await rueckruf.text(), json.dumps(dict(rueckruf.headers))]

    # Lauf mit Erneuerung, dann jeder Fehlerfall.
    finom.bewegungen = verlauf(12)
    umgebung.schreibe_zugang({**umgebung.zugang(), "ablauf": time.time() - 10})
    for vorbereiten in (lambda: None,
                        lambda: setattr(finom, "mcp_status", 500),
                        lambda: (setattr(finom, "mcp_status", None),
                                 setattr(finom, "verfaelschen", lambda nr, rpc: VERFAELSCHT["jsonrpc_fehler"](rpc))),
                        lambda: (umgebung.schreibe_zugang({**umgebung.zugang(), "ablauf": time.time() - 10}),
                                 setattr(finom, "token_status", 400))):
        vorbereiten()
        rc, out, err = await umgebung.belege()
        texte += [out, err]
    assert rc == 4  # der letzte Fall: Erneuerung abgelehnt

    protokoll = "\n".join(r.getMessage() + (r.exc_text or "") for r in caplog.records if not r.name.startswith("aiohttp.access"))
    alles = "\n".join(texte + [protokoll])
    assert not GEHEIM.search(alles), GEHEIM.search(alles).group(0)
    for wert in geheim:
        assert wert not in alles


async def test_ac11_rechte_600_und_700(tmp_path, umgebung, finom):
    from belege import bewegungen

    pfad = tmp_path / "frisch" / "daten" / "bewegungen.sqlite"
    bewegungen.Speicher(pfad).speichere([bewegung(1, "2026-11-01T09:00:00")], "2026-12-20T05:17:00+00:00")
    assert _rechte(pfad) == 0o600 and _rechte(pfad.parent) == 0o700

    finom.bewegungen = verlauf(2)
    finom.zugaenge = set()
    umgebung.verbunden(ablauf_in=-10)
    umgebung.zugang_datei.chmod(0o600)
    assert (await umgebung.belege())[0] == 0
    assert _rechte(umgebung.db) == 0o600 and _rechte(umgebung.zugang_datei) == 0o600


# ---- AC-12: gemeinsame Sperre ----------------------------------------------------------------------------------

async def test_ac12_dienst_bei_belegter_sperre_409(dienst_client, finom, umgebung, monkeypatch):
    monkeypatch.setattr("belege.dienst.FINOM_WARTEN", 0.3)
    c = dienst_client
    zurueck = await _bei_finom_bestaetigen((await _verbinden(c)).headers["Location"])
    vorher = umgebung.zugang_roh()
    with open(umgebung.daten / "lauf.lock", "w") as sperre:
        fcntl.flock(sperre, fcntl.LOCK_EX | fcntl.LOCK_NB)  # wie scripts/taeglicher-lauf.sh
        for antwort in (await _verbinden(c), await _rueckruf(c, zurueck)):
            assert antwort.status == 409 and await antwort.json() == {"fehler": "lauf"}
        assert umgebung.zugang_roh() == vorher and finom.token_anfragen == []
    assert (await _rueckruf(c, zurueck)).status == 200  # Sperre frei: jetzt geht es


async def test_ac12_befehl_bei_belegter_sperre_exit_3(umgebung, finom):
    finom.bewegungen = verlauf(2)
    umgebung.verbunden()
    with open(umgebung.daten / "lauf.lock", "w") as sperre:
        fcntl.flock(sperre, fcntl.LOCK_EX | fcntl.LOCK_NB)
        rc, _, _ = await umgebung.belege()
    assert rc == 3 and finom.anfragen == [] and umgebung.zeilen() == []


# ---- AC-13: keine echte client_id -------------------------------------------------------------------------------

def _git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=REPO, capture_output=True, text=True)


def test_ac13_keine_echte_client_id_im_repo():
    muster = re.compile(r"""["']?client_id["']?\s*[:=]\s*["']([^"'\s{}]+)["']|client_id=([A-Za-z0-9._~-]+)""")
    werte = set()
    for name in _git("ls-files").stdout.split():
        pfad = REPO / name
        if pfad.suffix in (".pdf", ".png", ".woff2", ".xsd") or not pfad.is_file():
            continue
        for treffer in muster.finditer(pfad.read_text(encoding="utf-8", errors="ignore")):
            if treffer.group(2) and pfad.suffix == ".py":
                continue  # Python-Argument wie client_id=client_id, kein Wert im Text
            if ".example/" not in (treffer.group(1) or ""):  # erfundene Beispiel-Adressen (RFC 2606)
                werte.add(treffer.group(1) or treffer.group(2))
    assert werte <= {"test-client"}, werte
    assert _git("check-ignore", "-q", "daten/finom.json").returncode == 0
    assert _git("check-ignore", "-q", "daten/bewegungen.sqlite").returncode == 0


# ---- #103: Rücksprung reparieren, Ablehnungsgrund protokollieren ------------------------------------------------

SEITE_OK = ("Finom ist verbunden. Die Kontobewegungen kommen ab dem nächsten täglichen Lauf automatisch. "
            "Du kannst dieses Fenster schließen.")
SEITE_FEHLER = ("Die Verbindung mit Finom hat nicht geklappt. Bitte öffne die Verbinden-Adresse noch einmal und stimme "
                "bei Finom zu. Der Grund steht im Protokoll von BuHa.")
SEITE_ABGELEHNT = ("Bei Finom wurde die Zustimmung nicht erteilt. Bitte öffne die Verbinden-Adresse noch einmal und stimme "
                   "bei Finom zu.")


def _warnungen(caplog) -> list[str]:
    return [r.getMessage() for r in caplog.records if r.name == "belege.dienst" and r.levelname == "WARNING"]


def _ist_seite(antwort: aiohttp.ClientResponse) -> None:
    assert antwort.content_type == "text/html" and antwort.charset == "utf-8"
    assert antwort.headers.get("Cache-Control") == "no-store"


def _unerreichbar(monkeypatch, aiohttp_unused_port) -> None:
    monkeypatch.setenv("BELEGE_FINOM_BASIS", f"http://127.0.0.1:{aiohttp_unused_port()}")


async def test_103_ac1_finom_fehler_protokolliert_ohne_werte(dienst_client, finom, umgebung, caplog):
    caplog.set_level("INFO", logger="belege.dienst")
    c = dienst_client
    finom.ablehnen = True
    zurueck = await _bei_finom_bestaetigen((await _verbinden(c)).headers["Location"])
    vorher, state = umgebung.zugang_roh(), umgebung.zugang()["offen"]["state"]
    antwort = await _rueckruf(c, zurueck)
    assert antwort.status == 400
    _ist_seite(antwort)
    assert SEITE_ABGELEHNT in await antwort.text()
    assert _warnungen(caplog) == ["finom-rueckruf abgelehnt: art=finom-fehler fehler=access_denied "
                                  "felder=error,error_description,state"]
    assert umgebung.zugang_roh() == vorher and finom.token_anfragen == []
    assert state not in "\n".join(_warnungen(caplog))


async def test_103_ac1_fehlerwort_unbekannter_zeichen_als_fragezeichen(dienst_client, finom, caplog):
    caplog.set_level("INFO", logger="belege.dienst")
    c = dienst_client
    await _verbinden(c)
    for wort in ("a b", "x" * 41, "<script>"):
        antwort = await c.get("/api/finom/rueckruf", params={"error": wort, "state": "s"}, headers=c.kopf)
        assert antwort.status == 400 and SEITE_FEHLER in await antwort.text()
    assert _warnungen(caplog) == ["finom-rueckruf abgelehnt: art=finom-fehler fehler=? felder=error,state"] * 3


@pytest.mark.parametrize("fall,art,felder", [
    ("ohne_code", "code-fehlt", "state"), ("ohne_state", "state-fehlt", "code"), ("falscher_state", "state-falsch", "code,state"),
    ("ohne_offen", "nicht-offen", "code,state"), ("abgelaufen", "abgelaufen", "code,state")])
async def test_103_ac2_ablehnungsgrund_je_fall(dienst_client, finom, umgebung, buha, caplog, fall, art, felder):
    caplog.set_level("INFO", logger="belege.dienst")
    c = dienst_client
    if fall != "ohne_offen":
        await _verbinden(c)
    state = umgebung.zugang()["offen"]["state"] if fall != "ohne_offen" else "erfundener-state-1"
    if fall == "abgelaufen":
        buha.uhr.vor(10 * 60 + 1)
    params = {"ohne_code": {"state": state}, "ohne_state": {"code": CODE},
              "falscher_state": {"code": CODE, "state": "x" * 43}}.get(fall, {"code": CODE, "state": state})
    vorher = umgebung.zugang_roh()
    antwort = await c.get("/api/finom/rueckruf", params=params, headers=c.kopf, allow_redirects=False)
    assert antwort.status == 400 and SEITE_FEHLER in await antwort.text()
    _ist_seite(antwort)
    assert _warnungen(caplog) == [f"finom-rueckruf abgelehnt: art={art} felder={felder}"]
    assert umgebung.zugang_roh() == vorher and finom.token_anfragen == []


@pytest.mark.parametrize("fall", ["invalid_grant", "netz"])
async def test_103_ac3_tausch_gescheitert(dienst_client, finom, umgebung, caplog, monkeypatch, aiohttp_unused_port, fall):
    caplog.set_level("INFO", logger="belege.dienst")
    c = dienst_client
    zurueck = await _bei_finom_bestaetigen((await _verbinden(c)).headers["Location"])
    if fall == "invalid_grant":
        zurueck = zurueck.replace(CODE, "CODE-GEHEIM-9")
    else:
        _unerreichbar(monkeypatch, aiohttp_unused_port)
    antwort = await _rueckruf(c, zurueck)
    assert antwort.status == 503 and SEITE_FEHLER in await antwort.text()
    _ist_seite(antwort)
    [zeile] = _warnungen(caplog)
    if fall == "invalid_grant":
        assert zeile == "finom-rueckruf abgelehnt: art=tausch AntwortFehler: Finom /pa/v1/oauth/token: 400 invalid_grant"
    else:
        assert zeile.startswith("finom-rueckruf abgelehnt: art=tausch ClientConnectorError: ")
    assert not GEHEIM.search(zeile) and "zugang" not in umgebung.zugang()


async def test_103_ac3_verbinden_gescheitert(dienst_client, umgebung, caplog, monkeypatch, aiohttp_unused_port):
    caplog.set_level("INFO", logger="belege.dienst")
    _unerreichbar(monkeypatch, aiohttp_unused_port)
    antwort = await _verbinden(dienst_client)
    assert antwort.status == 503 and await antwort.json() == {"fehler": "finom"}
    [zeile] = _warnungen(caplog)
    assert zeile.startswith("finom-verbinden abgelehnt: art=verbinden ClientConnectorError: ")


async def test_103_ac4_resource_in_authorize_und_tausch(dienst_client, finom, umgebung):
    """#1: Finoms MCP bindet den Schlüssel an die Ressource (RFC 8707); ohne resource gilt er dort nicht (401)."""
    c = dienst_client
    ort = (await _verbinden(c)).headers["Location"]
    ressource = finom.basis + "/mcp"
    assert _abfrage(ort)["resource"] == ressource
    assert (await _rueckruf(c, await _bei_finom_bestaetigen(ort))).status == 200
    assert finom.authorize_abfragen[-1]["resource"] == ressource
    assert finom.token_anfragen[-1]["grant_type"] == "authorization_code" and finom.token_anfragen[-1]["resource"] == ressource
    finom.bewegungen = verlauf(1)
    umgebung.schreibe_zugang({**umgebung.zugang(), "ablauf": time.time() - 10})
    assert (await umgebung.belege())[0] == 0
    assert finom.token_anfragen[-1]["grant_type"] == "refresh_token" and finom.token_anfragen[-1]["resource"] == ressource


async def test_103_ac5_seite_bei_erfolg(dienst_client, finom):
    c = dienst_client
    antwort = await _rueckruf(c, await _bei_finom_bestaetigen((await _verbinden(c)).headers["Location"]))
    assert antwort.status == 200
    _ist_seite(antwort)
    text = await antwort.text()
    assert SEITE_OK in text and text.lstrip().lower().startswith("<!doctype html>") and not GEHEIM.search(text)


async def test_103_ac7_keine_werte_in_zugriffs_und_dienstprotokoll(aiohttp_unused_port, buha, umgebung, finom, caplog):
    caplog.set_level("DEBUG")
    port = aiohttp_unused_port()
    server = TestServer(dienst.app_bauen(buha.einstellungen(port), jetzt=buha.uhr, konfig=umgebung.konfig), port=port)
    await server.start_server(access_log_class=dienst.Zugriffsprotokoll)
    c = TestClient(server)
    await c.start_server()
    c.kopf = {"Cookie": f"buha={await buha.anmelden(c, f'http://127.0.0.1:{port}')}"}
    werte = []
    for ablehnen, ersetzen in ((True, None), (False, "CODE-GEHEIM-7"), (False, None)):
        finom.ablehnen = ablehnen
        zurueck = await _bei_finom_bestaetigen((await _verbinden(c)).headers["Location"])
        werte += [umgebung.zugang()["offen"]["state"], umgebung.zugang()["offen"]["pruefwert"]]
        await _rueckruf(c, zurueck.replace(CODE, ersetzen) if ersetzen else zurueck)
    await c.get("/api/finom/rueckruf", params={"code": "erfundener-code-4711", "state": "erfundener-state-0815"}, headers=c.kopf)
    await c.close()
    assert len(_warnungen(caplog)) == 3
    protokoll = "\n".join(r.getMessage() + (r.exc_text or "") for r in caplog.records
                          if "/pa/v1/oauth/" not in r.getMessage())  # Zugriffsprotokoll der Finom-Attrappe gehört nicht zu BuHa
    assert "/api/finom/rueckruf" in protokoll and not GEHEIM.search(protokoll), GEHEIM.search(protokoll)
    for wert in werte + ["erfundener-code-4711", "erfundener-state-0815", "FEHLER-GEHEIM-1"]:
        assert wert not in protokoll
