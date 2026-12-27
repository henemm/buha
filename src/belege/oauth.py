"""Zugang für Claude per OAuth 2.1 mit PKCE (#16): Clients, Codes, Tokens. Nur SHA-256 von Code und Token in der Datenbank."""
from __future__ import annotations

import base64
import hashlib
import json
import re
import secrets

RUECKSPRUNG = "https://claude.ai/api/mcp/auth_callback"
CIMD_ADRESSE = "https://claude.ai/oauth/mcp-oauth-client-metadata"
CIMD_GROESSE, CIMD_ZEIT = 64 * 1024, 5
CODE_GILT, ACCESS_GILT, REFRESH_GILT = 5 * 60, 3600, 90 * 86400
CLIENTS_HOECHSTENS = 50
SCOPE = "buha offline_access"
_CHALLENGE = re.compile(r"[A-Za-z0-9_-]{43}")
TABELLEN = """
CREATE TABLE IF NOT EXISTS oauth_client(client_id TEXT PRIMARY KEY, redirect_uri TEXT, angelegt REAL);
CREATE TABLE IF NOT EXISTS oauth_code(hash TEXT PRIMARY KEY, client_id TEXT, redirect_uri TEXT, challenge TEXT,
                                      familie TEXT, ablauf REAL, benutzt INTEGER);
CREATE TABLE IF NOT EXISTS oauth_token(hash TEXT PRIMARY KEY, art TEXT, familie TEXT, client_id TEXT, ablauf REAL,
                                       widerrufen INTEGER);
"""


class OauthFehler(Exception):
    """Fehler mit RFC-Code (`error`) und HTTP-Status; nie mit Code oder Token im Text."""

    def __init__(self, code: str, status: int = 400):
        super().__init__(code)
        self.code, self.status = code, status


def _hash(wert: str) -> str:
    return hashlib.sha256(wert.encode()).hexdigest()


def _felder(felder: dict, *namen: str) -> list[str]:
    werte = [felder.get(n) for n in namen]
    if not all(isinstance(w, str) and w for w in werte):
        raise OauthFehler("invalid_request")
    return werte


class Oauth:
    """Tabellen in der Datenbank der Anmeldung (`db`); `jetzt` ist die Uhr. `cimd_quelle` ändern nur Tests."""

    def __init__(self, db, jetzt):
        self.db, self.jetzt, self.cimd_quelle = db, jetzt, CIMD_ADRESSE
        db.executescript(TABELLEN)

    def registrieren(self, daten) -> dict:
        """DCR (RFC 7591): nur der feste Rücksprung von claude.ai, höchstens 50 Clients."""
        if not isinstance(daten, dict) or "redirect_uris" not in daten:
            raise OauthFehler("invalid_client_metadata")
        if daten["redirect_uris"] != [RUECKSPRUNG]:
            raise OauthFehler("invalid_redirect_uri")
        if self.db.execute("SELECT COUNT(*) FROM oauth_client").fetchone()[0] >= CLIENTS_HOECHSTENS:
            raise OauthFehler("too_many_clients", 429)
        client_id = secrets.token_urlsafe(24)
        self.db.execute("INSERT INTO oauth_client VALUES (?, ?, ?)", (client_id, RUECKSPRUNG, self.jetzt()))
        return {"client_id": client_id, "redirect_uris": [RUECKSPRUNG], "token_endpoint_auth_method": "none"}

    async def _cimd(self) -> None:
        """Holt das Metadaten-Dokument von claude.ai: ohne Weiterleitung, höchstens 64 KB, Timeout; sonst OauthFehler."""
        import aiohttp

        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=CIMD_ZEIT),
                                             headers={"User-Agent": "BuHa-OAuth/1"}) as sitzung:
                async with sitzung.get(self.cimd_quelle, allow_redirects=False) as antwort:
                    inhalt = b""
                    async for stueck in antwort.content.iter_chunked(8192):
                        if len(inhalt := inhalt + stueck) > CIMD_GROESSE:
                            raise OauthFehler("invalid_client")
                    status = antwort.status
            dokument = json.loads(inhalt)
        except (aiohttp.ClientError, TimeoutError, ValueError) as ex:
            raise OauthFehler("invalid_client") from ex
        gut = status == 200 and isinstance(dokument, dict) and dokument.get("client_id") == CIMD_ADRESSE \
            and isinstance(uris := dokument.get("redirect_uris"), list) and RUECKSPRUNG in uris
        if not gut:
            raise OauthFehler("invalid_client")

    async def client_pruefen(self, client_id: str, redirect_uri: str, challenge: str) -> None:
        """Prüft Client (DCR oder CIMD), Rücksprung und S256-Challenge; sonst OauthFehler (auch für /authorize, #66)."""
        if redirect_uri != RUECKSPRUNG or not isinstance(challenge, str) or not _CHALLENGE.fullmatch(challenge):
            raise OauthFehler("invalid_request")
        if client_id == CIMD_ADRESSE:
            await self._cimd()
        elif not self.db.execute("SELECT 1 FROM oauth_client WHERE client_id = ?", (client_id,)).fetchone():
            raise OauthFehler("invalid_client")

    async def code_ausstellen(self, client_id: str, redirect_uri: str, challenge: str) -> str:
        """Nach client_pruefen: -> Klartext-Code (5 Minuten, einmalig)."""
        await self.client_pruefen(client_id, redirect_uri, challenge)
        code = secrets.token_urlsafe(32)
        self.db.execute("INSERT INTO oauth_code VALUES (?, ?, ?, ?, ?, ?, 0)", (
            _hash(code), client_id, redirect_uri, challenge, secrets.token_hex(16), self.jetzt() + CODE_GILT))
        return code

    def _paar(self, familie: str, client_id: str) -> dict:
        t, access, refresh = self.jetzt(), secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        self.db.executemany("INSERT INTO oauth_token VALUES (?, ?, ?, ?, ?, 0)", (
            (_hash(access), "access", familie, client_id, t + ACCESS_GILT),
            (_hash(refresh), "refresh", familie, client_id, t + REFRESH_GILT)))
        return {"access_token": access, "refresh_token": refresh, "token_type": "Bearer", "expires_in": ACCESS_GILT,
                "scope": SCOPE}

    def _familie_widerrufen(self, familie: str) -> None:
        self.db.execute("UPDATE oauth_token SET widerrufen = 1 WHERE familie = ?", (familie,))

    def code_einloesen(self, felder: dict) -> dict:
        """grant_type=authorization_code mit PKCE S256; ein zweites Einlösen widerruft die ganze Familie."""
        code, verifier, client_id, redirect_uri = _felder(felder, "code", "code_verifier", "client_id", "redirect_uri")
        zeile = self.db.execute("SELECT client_id, redirect_uri, challenge, familie, ablauf, benutzt FROM oauth_code "
                                "WHERE hash = ?", (_hash(code),)).fetchone()
        if not zeile:
            raise OauthFehler("invalid_grant")
        bei, ruecksprung, challenge, familie, ablauf, benutzt = zeile
        if benutzt:
            self._familie_widerrufen(familie)
            raise OauthFehler("invalid_grant")
        berechnet = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
        if ablauf < self.jetzt() or bei != client_id or ruecksprung != redirect_uri \
                or not secrets.compare_digest(berechnet.encode(), challenge.encode()):
            raise OauthFehler("invalid_grant")
        self.db.execute("UPDATE oauth_code SET benutzt = 1 WHERE hash = ?", (_hash(code),))
        return self._paar(familie, client_id)

    def refresh_einloesen(self, felder: dict) -> dict:
        """grant_type=refresh_token mit Rotation; ein rotierter oder widerrufener Refresh widerruft die ganze Familie."""
        refresh, client_id = _felder(felder, "refresh_token", "client_id")
        zeile = self.db.execute("SELECT familie, client_id, ablauf, widerrufen FROM oauth_token WHERE hash = ? AND "
                                "art = 'refresh'", (_hash(refresh),)).fetchone()
        if not zeile:
            raise OauthFehler("invalid_grant")
        familie, bei, ablauf, widerrufen = zeile
        if widerrufen:
            self._familie_widerrufen(familie)
            raise OauthFehler("invalid_grant")
        if bei != client_id or ablauf < self.jetzt():
            raise OauthFehler("invalid_grant")
        self.db.execute("UPDATE oauth_token SET widerrufen = 1 WHERE hash = ?", (_hash(refresh),))
        return self._paar(familie, client_id)

    def token(self, felder: dict) -> dict:
        """Weg von POST /token nach grant_type."""
        art = felder.get("grant_type")
        if art == "authorization_code":
            return self.code_einloesen(felder)
        if art == "refresh_token":
            return self.refresh_einloesen(felder)
        raise OauthFehler("unsupported_grant_type" if art else "invalid_request")

    def access_gueltig(self, token) -> bool:
        """Nur ein Access-Token, nicht abgelaufen, nicht widerrufen."""
        if not isinstance(token, str) or not token:
            return False
        zeile = self.db.execute("SELECT ablauf FROM oauth_token WHERE hash = ? AND art = 'access' AND widerrufen = 0",
                                (_hash(token),)).fetchone()
        return bool(zeile) and zeile[0] > self.jetzt()

    def _laufende(self) -> list[tuple]:
        """(familie, seit, zuletzt) je Familie mit einem Refresh, der weder widerrufen noch abgelaufen ist (#284)."""
        return self.db.execute(
            "SELECT familie, MIN(ablauf - CASE art WHEN 'refresh' THEN ? ELSE ? END), "
            "MAX(CASE art WHEN 'access' THEN ablauf - ? END) FROM oauth_token GROUP BY familie "
            "HAVING SUM(art = 'refresh' AND widerrufen = 0 AND ablauf >= ?) > 0 ORDER BY 3 DESC",
            (REFRESH_GILT, ACCESS_GILT, ACCESS_GILT, self.jetzt())).fetchall()

    def verbindungen(self) -> list[dict]:
        """Laufende Verbindungen (Token-Familien), neueste zuerst nach `zuletzt`; ohne Token oder Hash."""
        return [{"kennung": f, "seit": seit, "zuletzt": zuletzt} for f, seit, zuletzt in self._laufende()]

    def trennen(self, kennung: str) -> bool:
        """Widerruft alle Tokens einer laufenden Verbindung; False, wenn sie unbekannt oder schon getrennt ist."""
        if kennung not in {f for f, _, _ in self._laufende()}:
            return False
        self._familie_widerrufen(kennung)
        return True

    def alle_widerrufen(self) -> int:
        """Notweg: alle Tokens widerrufen, offene Codes löschen; -> Zahl der beendeten Tokens."""
        anzahl = self.db.execute("UPDATE oauth_token SET widerrufen = 1 WHERE widerrufen = 0").rowcount
        self.db.execute("DELETE FROM oauth_code")
        return anzahl
