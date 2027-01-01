"""Finom-Kontobewegungen (#18): Anmeldung (OAuth, PKCE), Zugangsdatei, nur lesender MCP-Abruf; nie Schlüssel in Texten."""
import base64
import hashlib
import itertools
import json
import os
import secrets
import tempfile
import time
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import urlencode

import aiohttp

WERKZEUG = "transactions__listTransactions"  # das einzige Werkzeug, das aufgerufen wird (nur lesend)
_FRIST = aiohttp.ClientTimeout(total=60)
basis = lambda: os.environ.get("BELEGE_FINOM_BASIS") or "https://app.finom.co"  # noqa: E731
lade = lambda pfad: json.loads(pfad.read_text(encoding="utf-8")) if pfad.exists() else {}  # noqa: E731
_zeit = lambda b: datetime.fromisoformat(str(b.get("executed") or b.get("created")).replace("Z", "+00:00"))  # noqa: E731


class ZugangFehler(Exception):
    """Zugang fehlt, ist abgelaufen oder widerrufen: neu verbinden."""


class AntwortFehler(Exception):
    """Finom antwortet anders als erwartet (Text ohne Schlüssel und Kopfzeilen)."""


class ZuOft(AntwortFehler):
    """Finom lehnt wegen zu vieler Anfragen ab (429, #504)."""


def speichere(pfad: Path, inhalt: dict) -> None:
    fd, tmp = tempfile.mkstemp(dir=pfad.parent, prefix=".zugang-")  # atomar; mkstemp legt mit Rechten 600 an
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(inhalt, f)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, pfad)


def startzeit(zustand: dict) -> str | None:  # dateFrom: letzter Abruf minus 7 Tage; erster Lauf: alles
    letzter = zustand.get("finom_letzter_lauf")
    return (datetime.fromisoformat(letzter) - timedelta(days=7)).isoformat() if letzter else None


async def _oauth(pfad: str, **senden) -> dict:
    async with aiohttp.ClientSession(timeout=_FRIST) as s, s.post(basis() + pfad, **senden) as r:
        inhalt = await r.json(content_type=None) if "json" in r.content_type else None
    if r.status in (400, 401) and senden.get("data", {}).get("grant_type") == "refresh_token":
        raise ZugangFehler
    if r.status == 429:
        raise ZuOft(f"Finom {pfad}: 429")
    if r.status >= 300 or not isinstance(inhalt, dict):
        wort = str(inhalt.get("error", ""))[:40] if isinstance(inhalt, dict) else ""  # nie error_description
        raise AntwortFehler(f"Finom {pfad}: {r.status} {wort}".strip())
    return inhalt


async def _tausche(pfad: Path, zugang: dict, **daten) -> None:
    """Code oder Erneuerungsschlüssel gegen Schlüssel tauschen (mit resource, RFC 8707) und sofort atomar speichern (Rotation)."""
    antwort = await _oauth("/pa/v1/oauth/token", data={"client_id": zugang["client_id"], "resource": basis() + "/mcp", **daten})
    zugang.update(zugang=str(antwort["access_token"]), erneuerung=antwort.get("refresh_token") or zugang.get("erneuerung"),
                  ablauf=time.time() + float(antwort.get("expires_in") or 3600))
    zugang.pop("offen", None)
    speichere(pfad, zugang)


async def verbinden_url(pfad: Path, ruecksprung: str, jetzt: float) -> str:
    """Registriert BuHa einmalig, merkt state und PKCE-Prüfwert in `offen` und gibt die Adresse bei Finom zurück."""
    zugang = lade(pfad)
    if not zugang.get("client_id"):
        zugang["client_id"] = str((await _oauth("/pa/v1/oauth/register", json={
            "client_name": "BuHa", "redirect_uris": [ruecksprung], "token_endpoint_auth_method": "none",
            "grant_types": ["authorization_code", "refresh_token"], "response_types": ["code"]}))["client_id"])
    state, pruefwert = secrets.token_urlsafe(32), secrets.token_urlsafe(48)
    zugang["offen"] = {"state": state, "pruefwert": pruefwert, "seit": jetzt}
    speichere(pfad, zugang)
    pruef = base64.urlsafe_b64encode(hashlib.sha256(pruefwert.encode()).digest()).rstrip(b"=").decode()
    return basis() + "/pa/v1/oauth/authorize?" + urlencode({
        "response_type": "code", "client_id": zugang["client_id"], "redirect_uri": ruecksprung, "state": state,
        "code_challenge": pruef, "code_challenge_method": "S256", "resource": basis() + "/mcp"})


async def rueckruf(pfad: Path, ruecksprung: str, code: str, state: str, jetzt: float) -> str | None:
    """Tauscht den Code; sonst (nichts gespeichert) der Grund: code-fehlt, state-fehlt, nicht-offen, abgelaufen, state-falsch."""
    offen = (zugang := lade(pfad)).get("offen") or {}
    grund = ("code-fehlt" if not code else "state-fehlt" if not state else "nicht-offen" if not offen.get("state")
             else "abgelaufen" if jetzt - float(offen.get("seit", 0)) > 600
             else None if secrets.compare_digest(state.encode(), offen["state"].encode()) else "state-falsch")
    if grund:
        return grund
    await _tausche(pfad, zugang, grant_type="authorization_code", code=code, redirect_uri=ruecksprung,
                   code_verifier=offen["pruefwert"])
    return None


async def _rpc(s: aiohttp.ClientSession, kopf: dict, methode: str, params: dict, kennung: int | None = None):
    """Eine JSON-RPC-Nachricht an den MCP; Antwort als JSON oder SSE; ohne Kennung (Benachrichtigung) kein Ergebnis."""
    nachricht = {"jsonrpc": "2.0", "method": methode, "params": params, **({"id": kennung} if kennung else {})}
    async with s.post(basis() + "/mcp", json=nachricht, headers=kopf) as r:
        if r.status == 401:
            raise ZugangFehler
        if r.status == 429:
            raise ZuOft(f"Finom-MCP {methode}: 429")
        if r.status >= 300:
            raise AntwortFehler(f"Finom-MCP {methode}: {r.status}")
        if r.headers.get("Mcp-Session-Id"):
            kopf["Mcp-Session-Id"] = r.headers["Mcp-Session-Id"]
        text = await r.text()
    if kennung is None:
        return None
    sse = r.content_type == "text/event-stream"
    for teil in [z[5:] for z in text.splitlines() if z.startswith("data:")] if sse else [text]:
        antwort = json.loads(teil)
        if isinstance(antwort, dict) and antwort.get("id") == kennung and isinstance(antwort.get("result"), dict):
            return antwort["result"]
    raise AntwortFehler(f"Finom-MCP {methode}: Fehler oder keine Antwort")


async def _alle(s: aiohttp.ClientSession, kopf: dict, seit: str | None) -> list[dict]:
    """Blättert mit dateBefore (ältester Zeitpunkt plus 1 Sekunde), entdoppelt über id; unbekannte Form: AntwortFehler."""
    gesehen, argumente = {}, ({"dateFrom": seit} if seit else {})
    for kennung in itertools.count(2):
        ergebnis = await _rpc(s, kopf, "tools/call", {"name": WERKZEUG, "arguments": argumente}, kennung)
        try:
            inhalt = json.loads(ergebnis["content"][0]["text"])
            liste = inhalt["transactions"]
            if ergebnis.get("isError") or not isinstance(liste, list) or not all(
                    b["id"] and b["amount"] is not None and _zeit(b) for b in liste):
                raise TypeError
        except (KeyError, IndexError, TypeError, ValueError, AttributeError):
            raise AntwortFehler("Finom-MCP: unbekannte Antwort von " + WERKZEUG) from None
        neu = [b for b in liste if b["id"] not in gesehen]
        gesehen.update((b["id"], b) for b in liste)
        if not liste or not inhalt.get("limitReached"):
            return list(gesehen.values())
        if not neu:
            raise AntwortFehler("Finom-MCP: Seite ohne neue Bewegung trotz limitReached")
        argumente = {**argumente, "dateBefore": (min(map(_zeit, liste)) + timedelta(seconds=1)).isoformat()}


async def hole_bewegungen(pfad: Path, seit: str | None) -> list[dict]:
    """Erneuert den Zugang bei Bedarf (rotierter Schlüssel sofort gespeichert) und holt alle Bewegungen ab `seit`."""
    zugang = lade(pfad)
    if not all(isinstance(zugang.get(f), str) and zugang[f] for f in ("client_id", "zugang", "erneuerung")):
        raise ZugangFehler
    if float(zugang.get("ablauf") or 0) < time.time() + 60:
        await _tausche(pfad, zugang, grant_type="refresh_token", refresh_token=zugang["erneuerung"])
    kopf = {"Authorization": f"Bearer {zugang['zugang']}", "Accept": "application/json, text/event-stream"}
    async with aiohttp.ClientSession(timeout=_FRIST) as s:
        await _rpc(s, kopf, "initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                           "clientInfo": {"name": "buha", "version": "1"}}, 1)
        await _rpc(s, kopf, "notifications/initialized", {})
        return await _alle(s, kopf, seit)
