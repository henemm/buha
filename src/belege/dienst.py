"""Dienst der Web-App BuHa (aiohttp): liefert die Seite und ihre Dateien aus und beantwortet die Schnittstelle."""
from __future__ import annotations

import asyncio
import contextlib
import fcntl
import hashlib
import ipaddress
import json
import logging
import os
import re
import sqlite3
import threading
import time
import unicodedata
from datetime import datetime, timedelta
from decimal import Decimal
from email.utils import parseaddr
from html import escape
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import quote, unquote_to_bytes, urlencode
from zoneinfo import ZoneInfo

from aiohttp import web
from aiohttp.web_log import AccessLogger
from aiohttp.http_exceptions import PayloadEncodingError
from aiohttp.web_protocol import RequestPayloadError

from . import abgleich, abrufweg_ticket, anhanghinweis, anmeldung, archiv, auslesen, belegpruefung, buchung_gespraech, buchungen, config, eigenbeleg, erkennung, geraetelog, hinweis, hinweis_claude, hinweis_suche, konnektor, kontierung, kurse, mailfassung, manifest, oauth, ohne_buchung, pdf, recherche, steuerbuero, texte_de, uebergaben, versionswort, vorlage, zahlungshinweis, zahlungsstand, zuordnung
from .eingang import gmail, imap, kern, linkabruf, nachsuche
from .eingang import finom
from .datev import quartal as quartal_mod
from .formate import erkenne

HOST, PORT = "127.0.0.1", 8437  # nur auf diesem Rechner; eine Adresse im Netz gibt es erst später
WEB = Path(__file__).parent / "web"
# Die Arten der Dateien stehen fest (nicht jedes System kennt alle Endungen); anderes liefert der Dienst nicht aus.
_DATEI_ARTEN = {".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml", ".woff2": "font/woff2",
                ".txt": "text/plain", ".png": "image/png"}
_SEITE_KOEPFE = {
    "Content-Security-Policy": "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
    "Referrer-Policy": "same-origin",
    "X-Content-Type-Options": "nosniff",
    "Cache-Control": "no-cache",
}
_KEIN_CACHE = {"Cache-Control": "no-cache"}
_ZUSTIMMUNG_KOEPFE = {
    "Content-Security-Policy": "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; "
                               "form-action 'self' https://claude.ai",
    "Referrer-Policy": "same-origin", "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff",
}
_NO_STORE = {"Cache-Control": "no-store"}
log = logging.getLogger(__name__)
_WORT = re.compile(r"[A-Za-z0-9_.-]{1,40}")  # Fehlerwort und Feldnamen ins Protokoll nur so, sonst „?“ (#103)
ANMELDUNG = web.AppKey("anmeldung", anmeldung.Anmeldung)
VERSAND = web.AppKey("versand", set)
KONFIG = web.AppKey("konfig", object)  # config.Konfiguration oder None (ohne config.toml: Belege antworten 503)
OAUTH = web.AppKey("oauth", oauth.Oauth)
HINWEIS = web.AppKey("hinweis", dict)  # #206: {"sperre": threading.Lock, "wecken": asyncio.Event oder None}; #216: "entscheiden": asyncio.Lock
POSTFACH = web.AppKey("postfach", dict)  # {"bauen": Funktion ohne Argument, "dienst": Gmail-Dienst erst beim ersten Bedarf}
FIRMENPOSTFACH = web.AppKey("firmenpostfach", object)  # #260: Funktion ohne Argument, liefert je Anfrage ein imap.Bedarf
LINKABRUF = web.AppKey("linkabruf", object)  # #249: lädt die Rechnung hinter einem Link (linkabruf.lade)
_KENNUNG = re.compile(r"[0-9a-f]{64}")
_CSP_DATEI = "default-src 'none'; frame-ancestors 'none'"
_CSP_EINBETTEN = "default-src 'none'; frame-ancestors 'self'"  # #22: Belegdatei in der Prüfansicht von BuHa selbst
# Symbole der installierten App (erzeugt aus symbol.svg mit werkzeuge/symbole.py).
_SYMBOLE = (("symbol-192.png", "192x192", "any"), ("symbol-512.png", "512x512", "any"), ("symbol-maske-512.png", "512x512", "maskable"))


def _stand_der_app() -> str:
    """Prüfsumme über die App-Dateien und den Textkatalog: Nur eine Änderung an der App ergibt einen neuen Helfer (sw.js)."""
    summe = hashlib.sha256()
    for datei in sorted(WEB.rglob("*")):
        if datei.is_file():
            summe.update(datei.relative_to(WEB).as_posix().encode() + b"\0" + datei.read_bytes())
    summe.update(json.dumps(texte_de.TEXTE, sort_keys=True).encode())
    return summe.hexdigest()[:16]


STAND_DER_APP = _stand_der_app()


def frei(handler):
    """Markiert einen Handler als frei (ohne Anmeldung erreichbar); alles andere ist gesperrt."""
    handler.frei = True
    return handler


def _json(daten, status: int = 200) -> web.Response:
    return web.json_response(daten, status=status, headers=_NO_STORE)


def _mit_stand(anfrage: web.Request, daten: dict) -> web.Response:
    """#280 (PWA-05): `stand` ist ein Prüfwert über den Inhalt (erste 16 Hex von SHA-256 über das sortierte JSON); nennt
    `?seit=` denselben Stand, antwortet der Dienst 304 ohne Inhalt, sonst 200 mit allen Feldern und `stand`."""
    roh = json.dumps(daten, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()
    stand = hashlib.sha256(roh).hexdigest()[:16]
    if anfrage.query.get("seit") == stand:
        return web.Response(status=304, headers=_NO_STORE)
    return _json({**daten, "stand": stand})


def _cookie(antwort: web.StreamResponse, e: anmeldung.Einstellungen, token: str, max_age=anmeldung.SITZUNG_GILT) -> None:
    """Form des Cookies allein aus BUHA_BASIS, nie aus der Anfrage (nginx verdeckt das Schema)."""
    sicher = e.cookie.startswith("__Host-")
    antwort.set_cookie(e.cookie, token, max_age=max_age, path="/", httponly=True, secure=sicher, samesite="Lax")


@web.middleware
async def ohne_packung(anfrage: web.Request, handler):
    """Körper kommen ungepackt (auto_decompress aus): sonst scheitert aiohttp schon im Parser mit Klartext und Traceback (#76).
    Jede andere Content-Encoding als leer oder identity: 400, an /token und /register als RFC-Code."""
    if anfrage.headers.get("Content-Encoding", "identity").strip().lower() not in ("", "identity"):
        if anfrage.path in ("/token", "/register"):
            return _oauth_fehler(oauth.OauthFehler("invalid_request"))
        return _json({"fehler": "kodierung"}, 400)
    return await handler(anfrage)


@web.middleware
async def schutz(anfrage: web.Request, handler):
    """Erst Herkunft (jede Methode außer GET, HEAD, OPTIONS), dann Sperre (offen nur mit @frei markierte Handler)."""
    a, origin = anfrage.app[ANMELDUNG], anfrage.headers.get("Origin")
    ausnahme = anfrage.path in ("/token", "/register") or (anfrage.path == "/mcp" and origin is None)  # Server, kein Cookie
    if anfrage.method not in ("GET", "HEAD", "OPTIONS") and origin != a.e.basis and not ausnahme:
        return _json({"fehler": "herkunft"}, 403)
    if anfrage.path == "/mcp":
        return await _mit_bearer(anfrage, handler)
    if getattr(anfrage.match_info.handler, "frei", False):
        return await handler(anfrage)
    gueltig, verlaengert = a.sitzung(token := anfrage.cookies.get(a.e.cookie))
    if not gueltig:
        return _json({"fehler": "anmeldung"}, 401)
    try:
        antwort = await handler(anfrage)
    except web.HTTPException as ex:  # auch 404 mit Sitzung: no-store
        ex.headers.update(_NO_STORE)
        raise
    antwort.headers.update(_NO_STORE)
    if verlaengert:
        _cookie(antwort, a.e, token)
    return antwort


async def _mit_bearer(anfrage: web.Request, handler):
    """/mcp nur mit gültigem Access-Token (das Cookie der Web-App öffnet /mcp nicht); sonst 401 mit Zeiger auf die Metadaten."""
    art, _, token = anfrage.headers.get("Authorization", "").partition(" ")
    if art.lower() != "bearer" or not anfrage.app[OAUTH].access_gueltig(token):  # Schema ohne Groß/Klein (RFC 7235)
        zeiger = f'Bearer resource_metadata="{anfrage.app[ANMELDUNG].e.basis}/.well-known/oauth-protected-resource/mcp"'
        return web.json_response({"fehler": "anmeldung"}, status=401, headers={**_NO_STORE, "WWW-Authenticate": zeiger})
    return await handler(anfrage)


def _oauth_fehler(ex: oauth.OauthFehler) -> web.Response:
    return _json({"error": ex.code}, ex.status)


# Körper nicht lesbar: kaputtes JSON oder UTF-8, unbekannter Zeichensatz, kaputt gepackt (gzip, deflate, …); 413 bleibt 413.
_KAPUTT = web.RequestKey("koerper_kaputt", bool)
_KOERPER_FEHLER = (ValueError, LookupError, RequestPayloadError, PayloadEncodingError)


async def _lesen(anfrage: web.Request, art: str):
    """Körper als JSON (art "json") oder Formular ("form"); None, wenn er sich nicht lesen oder dekodieren lässt."""
    try:
        if art == "json":
            return await anfrage.json()
        return {k: v for k, v in (await anfrage.post()).items() if isinstance(v, str)}
    except _KOERPER_FEHLER as ex:
        if isinstance(ex, (RequestPayloadError, PayloadEncodingError)):  # aiohttp läse sonst den Rest nach (Traceback)
            anfrage.content.feed_eof()
            anfrage[_KAPUTT] = True  # die Antwort schließt die Verbindung (Connection: close)
        return None


def _abweisen(anfrage: web.Request, antwort: web.Response) -> web.Response:
    if anfrage.get(_KAPUTT):
        antwort.force_close()
    return antwort


@frei
async def register(anfrage: web.Request) -> web.Response:
    """DCR (RFC 7591) für claude.ai."""
    daten = await _lesen(anfrage, "json")
    try:
        return _json(anfrage.app[OAUTH].registrieren(daten), 201)
    except oauth.OauthFehler as ex:
        return _abweisen(anfrage, _oauth_fehler(ex))


@frei
async def token(anfrage: web.Request) -> web.Response:
    """POST /token nur als Formular; Fehler nur als RFC-Code, nie im Protokoll."""
    if anfrage.content_type != "application/x-www-form-urlencoded":
        return _oauth_fehler(oauth.OauthFehler("invalid_request"))
    if (felder := await _lesen(anfrage, "form")) is None:
        return _abweisen(anfrage, _oauth_fehler(oauth.OauthFehler("invalid_request")))
    if not all(k.isascii() and v.isascii() for k, v in felder.items()):  # gültige Werte sind ASCII; %ff wird sonst zu U+FFFD
        return _oauth_fehler(oauth.OauthFehler("invalid_request"))
    try:
        return _json(anfrage.app[OAUTH].token(felder))
    except oauth.OauthFehler as ex:
        return _oauth_fehler(ex)


# ---- Zustimmungsseite für Claude (#66): GET zeigt sie, POST erlaubt oder bricht ab; nie eine Umleitung an fremde Adressen ----
_AUFTRAG = ("response_type", "client_id", "redirect_uri", "code_challenge", "code_challenge_method", "state")


async def _auftrag(anfrage: web.Request, felder) -> dict | None:
    """Geprüfte Parameter von /authorize oder None: jeder höchstens einmal, scope wird ignoriert, Client über client_pruefen."""
    if any(len(felder.getall(n, [])) > 1 for n in (*_AUFTRAG, "resource", "scope")):
        return None
    p, resource = {n: felder.get(n) for n in _AUFTRAG}, felder.get("resource")
    if not all(isinstance(w, str) and w for w in p.values()) or p["response_type"] != "code" \
            or p["code_challenge_method"] != "S256" or len(p["state"]) > 512 \
            or resource not in (None, anfrage.app[ANMELDUNG].e.basis + "/mcp"):
        return None
    try:
        await anfrage.app[OAUTH].client_pruefen(p["client_id"], p["redirect_uri"], p["code_challenge"])
    except oauth.OauthFehler:
        return None
    return p if resource is None else {**p, "resource": resource}


def _zustimmung_html(inhalt: str, status: int = 200) -> web.Response:
    """Seite vom Server ohne Skript, nur mit app.css; inhalt ist schon escaped."""
    name = escape(texte_de.TEXTE["app.name"])
    text = (f'<!doctype html><html lang="de"><head><meta charset="utf-8"><meta name="viewport" '
            f'content="width=device-width, initial-scale=1"><title>{name}</title><link rel="stylesheet" '
            f'href="/app/app.css"></head><body><div class="page"><header class="top"><h1>{name}</h1></header>'
            f'<main>{inhalt}</main></div></body></html>')
    return web.Response(text=text, status=status, content_type="text/html", headers=_ZUSTIMMUNG_KOEPFE)


def _zustimmung_fehler() -> web.Response:
    return _zustimmung_html(f'<p class="z-karte">{escape(texte_de.ZUSTIMMUNG["zustimmung.fehler"])}</p>', 400)


def _zustimmung_seite(p: dict) -> web.Response:
    t = {k.removeprefix("zustimmung."): escape(v) for k, v in texte_de.ZUSTIMMUNG.items()}
    verborgen = "".join(f'<input type="hidden" name="{escape(k)}" value="{escape(v)}">' for k, v in p.items())
    return _zustimmung_html(
        f'<form class="z-karte" method="post" action="/authorize">{verborgen}<h2>{t["titel"]}</h2>'
        f'<p class="z-wer">{t["wer"]}</p><p>{t["darf"]}</p><ul class="z-liste"><li class="ja">{t["lesen"]}</li>'
        f'<li class="ja">{t["aendern"]}</li><li class="nein">{t["nicht"]}</li></ul><p class="z-wer">{t["hinweis"]}</p><div class="z-knoepfe">'
        f'<button class="btn" name="wahl" value="erlauben">{t["erlauben"]}</button>'
        f'<button class="btn quiet" name="wahl" value="abbrechen">{t["abbrechen"]}</button></div></form>'
        f'<p class="z-fuss">{t["fuss"]}</p>')


def _angemeldet(anfrage: web.Request) -> bool:
    a = anfrage.app[ANMELDUNG]
    return a.sitzung(anfrage.cookies.get(a.e.cookie))[0]


@frei
async def authorize(anfrage: web.Request) -> web.Response:
    """GET /authorize: ungültig 400 (nie eine Umleitung), ohne Sitzung zur Anmeldung der Web-App, sonst die Zustimmungsseite."""
    if (p := await _auftrag(anfrage, anfrage.query)) is None:
        return _zustimmung_fehler()
    if not _angemeldet(anfrage):
        raise web.HTTPFound("/?rueckweg=" + quote(anfrage.path_qs, safe=""), headers=_NO_STORE)
    return _zustimmung_seite(p)


@frei
async def authorize_wahl(anfrage: web.Request) -> web.Response:
    """POST /authorize (Herkunft prüft schutz): Sitzung Pflicht, Parameter erneut geprüft, dann Code oder access_denied."""
    if not _angemeldet(anfrage):
        return _json({"fehler": "anmeldung"}, 401)
    try:
        felder = await anfrage.post()
    except _KOERPER_FEHLER:
        return _zustimmung_fehler()
    wahl = felder.getall("wahl", [])
    if (p := await _auftrag(anfrage, felder)) is None or wahl not in (["erlauben"], ["abbrechen"]):
        return _zustimmung_fehler()
    antwort = {"error": "access_denied"}
    if wahl == ["erlauben"]:
        try:
            antwort = {"code": await anfrage.app[OAUTH].code_ausstellen(p["client_id"], p["redirect_uri"],
                                                                        p["code_challenge"])}
        except oauth.OauthFehler:
            return _zustimmung_fehler()
    ziel = {**antwort, "state": p["state"], "iss": anfrage.app[ANMELDUNG].e.basis}
    raise web.HTTPFound(oauth.RUECKSPRUNG + "?" + urlencode(ziel), headers=_NO_STORE)


@frei
async def metadaten_ressource(anfrage: web.Request) -> web.Response:
    basis = anfrage.app[ANMELDUNG].e.basis  # nie aus Host oder X-Forwarded-*
    return _json({"resource": basis + "/mcp", "authorization_servers": [basis], "bearer_methods_supported": ["header"],
                  "scopes_supported": ["buha", "offline_access"]})


@frei
async def metadaten_server(anfrage: web.Request) -> web.Response:
    basis = anfrage.app[ANMELDUNG].e.basis
    return _json({
        "issuer": basis, "authorization_endpoint": basis + "/authorize", "token_endpoint": basis + "/token",
        "registration_endpoint": basis + "/register", "response_types_supported": ["code"],
        "grant_types_supported": ["authorization_code", "refresh_token"], "code_challenge_methods_supported": ["S256"],
        "token_endpoint_auth_methods_supported": ["none"], "scopes_supported": ["buha", "offline_access"],
        "client_id_metadata_document_supported": True, "authorization_response_iss_parameter_supported": True})


async def claude(anfrage: web.Request) -> web.Response:
    """#284: laufende Verbindungen und die Adresse für den Konnektor (aus der Einstellung, nie aus Host oder X-Forwarded-*)."""
    return _json({"verbindungen": anfrage.app[OAUTH].verbindungen(),
                  "adresse": anfrage.app[ANMELDUNG].e.basis + "/mcp"})


async def claude_trennen(anfrage: web.Request) -> web.Response:
    """#284: eine Verbindung trennen; unbekannt oder schon getrennt: 404."""
    if not anfrage.app[OAUTH].trennen(anfrage.match_info["kennung"]):
        return _json({"fehler": "unbekannt"}, 404)
    return _json({"ok": True})


async def _koerper(anfrage: web.Request, *felder: str) -> dict | None:
    """JSON-Objekt mit Text in allen Feldern und einer Adresse bis 254 Zeichen, sonst None."""
    try:
        daten = await anfrage.json()
    except ValueError:
        return None
    gut = isinstance(daten, dict) and all(isinstance(daten.get(f), str) for f in felder) and len(daten["adresse"]) <= 254
    return daten if gut else None


def anfragender(anfrage: web.Request) -> str:
    """Adresse des Anfragenden: hinter nginx (Verbindung von 127.0.0.1/::1) genau ein gültiger X-Real-IP, sonst remote."""
    remote = anfrage.remote or ""
    koepfe = anfrage.headers.getall("X-Real-IP", [])
    if remote not in ("127.0.0.1", "::1") or len(koepfe) != 1 or "%" in koepfe[0]:  # keine Zonenkennung
        return remote
    try:
        return str(ipaddress.ip_address(koepfe[0].strip()))
    except ValueError:
        return remote


@frei
async def code_anfordern(anfrage: web.Request) -> web.Response:
    a, daten = anfrage.app[ANMELDUNG], await _koerper(anfrage, "adresse")
    if daten is None:
        return _json({"fehler": "anfrage"}, 400)
    erlaubt, code = a.anfordern(daten["adresse"], anfragender(anfrage))
    if code:  # nur für die hinterlegte Adresse; die Antwort wartet nicht auf den Versand
        anfrage.app[VERSAND].add(aufgabe := asyncio.create_task(asyncio.to_thread(anmeldung.versenden, a.e, code)))
        aufgabe.add_done_callback(anfrage.app[VERSAND].discard)
    return _json({"ok": True}) if erlaubt else _json({"fehler": texte_de.TEXTE["anmeldung.fehler.zuviele"]}, 429)


@frei
async def code_pruefen(anfrage: web.Request) -> web.Response:
    a, daten = anfrage.app[ANMELDUNG], await _koerper(anfrage, "adresse", "code")
    if daten is None:
        return _json({"fehler": "anfrage"}, 400)
    if not (token := a.pruefen(daten["adresse"], daten["code"])):
        return _json({"fehler": texte_de.TEXTE["anmeldung.fehler.code"]}, 401)
    _cookie(antwort := _json({"ok": True}), a.e, token)
    return antwort


@frei
async def abmelden(anfrage: web.Request) -> web.Response:
    a = anfrage.app[ANMELDUNG]
    a.abmelden(anfrage.cookies.get(a.e.cookie))
    _cookie(antwort := _json({"ok": True}), a.e, "", max_age=0)  # nur dieses Gerät; andere bleiben angemeldet
    return antwort


@frei
async def seite(anfrage: web.Request) -> web.StreamResponse:
    return web.FileResponse(WEB / "index.html", headers=_SEITE_KOEPFE)


@frei
async def gesundheit(anfrage: web.Request) -> web.Response:
    return web.json_response({"ok": True}, headers=_KEIN_CACHE)


@frei
async def app_texte(anfrage: web.Request) -> web.Response:
    return web.json_response(texte_de.TEXTE, headers=_KEIN_CACHE)


_STAPEL_FELDER = ("grund", "dateiname", "datum", "von", "betreff")
_BERLIN = ZoneInfo("Europe/Berlin")
_ZAHLUNG_KENNUNG = re.compile(r"[A-Za-z0-9_-]{1,100}")
SUCHE_LAENGE = 100  # #170: längere Fragen an …/suche: 400
_GRUENDE = {"bankgebuehr": "zahlung.grund.bankgebuehr", "umbuchung": "zahlung.grund.umbuchung",
            "finanzamt": "zahlung.grund.finanzamt", "privat": "zahlung.grund.privat"}  # Schlüssel -> Wortlaut im Katalog; „anderer“ nimmt den freien Text


def _bewegungen(k):
    return k.zustand_pfad.parent / "bewegungen.sqlite"


def _offene_zahlungen(anfrage: web.Request, regeln: bool = True) -> list[dict]:
    """Zahlungen ohne Beleg (#84): erst ab `[zuordnung] ab`, nur Zahlungen, die mindestens 7 Tage alt sind (Europe/Berlin).
    Nur lesend; eine unlesbare Datenbank ergibt eine leere Liste (die Anhänge bleiben davon unberührt)."""
    k = anfrage.app[KONFIG]
    if k is None or not k.zuordnung_ab:
        return []
    try:
        return zuordnung.lies_offene_zahlungen(_bewegungen(k), k.zuordnung_ab, _bis_zahlungen(anfrage), regeln)
    except (sqlite3.Error, OSError):
        return []


def _belegte_zahlungen(k) -> list[dict]:
    """#472: zugeordnete Zahlungen ab `[zuordnung] ab` mit genau einer geltenden Zuordnung (`zuordnung.lies_belegte_zahlungen`,
    also nur mit gelesenen Angaben des Belegs), je mit `beleg`: Prüfsumme, Dateiname und Format aus dem Index. Nur lesend;
    Fehler beim Lesen ergeben keine."""
    if k is None or not k.zuordnung_ab or not _bewegungen(k).exists():
        return []
    try:
        zeilen = zuordnung.lies_belegte_zahlungen(_bewegungen(k), k.zuordnung_ab, "9999-12-31")
        index = {e.sha256: e for e in manifest.lese_index(k.index_pfad)} if zeilen else {}
        db = zuordnung.lesend(_bewegungen(k))  # gezählt über alle geltenden Zuordnungen, auch ohne gelesene Angaben
        try:
            je_zahlung = [z[0] for z in db.execute("SELECT finom_id FROM zuordnung")] if zeilen else []
        finally:
            db.close()
    except (sqlite3.Error, OSError, ValueError):
        return []
    return [{**{n: z[n] for n in ("finom_id", "datum", "betrag", "gegenpartei", "zweck")},
             "beleg": {"sha256": z["sha256"], "dateiname": e.dateiname, "format": e.format}}
            for z in zeilen if je_zahlung.count(z["finom_id"]) == 1 and (e := index.get(z["sha256"])) is not None]


def _eigenbeleg_zahlungen(k, bis: str) -> list[dict]:
    """#383: Zahlungen nur mit Eigenbeleg im Zeitraum der offenen Zahlungen (`zuordnung.lies_eigenbeleg_zahlungen`); eine
    unlesbare Datenbank ergibt keine."""
    if k is None or not k.zuordnung_ab:
        return []
    try:
        return zuordnung.lies_eigenbeleg_zahlungen(_bewegungen(k), k.zuordnung_ab, bis)
    except (sqlite3.Error, OSError):
        return []


_OHNE_BUCHUNG = {ohne_buchung.VOR_START: "start", ohne_buchung.OHNE_DATUM: "datum", ohne_buchung.UNBEKANNT: "art"}


def _lies_ohne_buchung(anfrage: web.Request) -> list[dict]:
    """#492: Zahlungen bis heute mit einem Beleg, den kein Lauf bucht (`ohne_buchung.lies` ohne „Buchung folgt“), in den Feldern
    von `_offene_zahlungen`, dazu `beleg`: der Beleg mit Datum und Betrag, warum nicht gebucht wird (`grund`, `ab`), ob er zu
    einer Sammelzahlung gehört und welche Datei nach „Ersetzen zurücknehmen“ wieder gilt (`ersetzt`). Nur lesend; Fehler beim Lesen kommen als Ausnahme."""
    if (k := anfrage.app[KONFIG]) is None:
        return []
    heute = datetime.fromtimestamp(anfrage.app[ANMELDUNG].jetzt(), _BERLIN).date()
    zeilen = [(z, b) for z in ohne_buchung.lies(k, k.zuordnung_ab or "", heute)
              if (b := next((x for x in z["belege"] if x["grund"] in _OHNE_BUCHUNG), None))]
    if not zeilen:
        return []
    namen = {e.sha256: e.dateiname for e in manifest.lese_index(k.index_pfad)}
    angaben = buchungen.lies_angaben(_bewegungen(k))
    vorige = zuordnung.lies_vorige(_bewegungen(k), [z["finom_id"] for z, _ in zeilen])
    return [{**{n: z[n] for n in ("finom_id", "datum", "betrag", "gegenpartei", "zweck")}, "vorschlaege": [], "beleg": {
        "sha256": b["sha256"], "dateiname": namen[b["sha256"]], "datum": a.datum or a.leistungsdatum,
        "betrag": int(abs(a.brutto) * 100) if a.brutto is not None else None, "waehrung": a.waehrung or "EUR",
        "grund": _OHNE_BUCHUNG[b["grund"]], "ab": k.zuordnung_ab, "sammel": z["sammel"], "ersetzt": namen.get(vorige.get(z["finom_id"], [None])[0])}}
        for z, b in reversed(zeilen) if b["sha256"] in namen and (a := angaben[b["sha256"]])]


def _ohne_buchung(anfrage: web.Request) -> list[dict]:
    """`_lies_ohne_buchung` für die Web-App: Fehler beim Lesen ergeben keine."""
    try:
        return _lies_ohne_buchung(anfrage)
    except (sqlite3.Error, OSError, ValueError):
        return []


def _regeln(k) -> list[dict]:
    """#155: Regeln „Kein Beleg nötig“ je Gegenpartei, Zeitpunkt als Datum; eine unlesbare Datenbank ergibt keine."""
    try:
        return [{**r, "zeitpunkt": r["zeitpunkt"][:10]} for r in zuordnung.lies_regeln(_bewegungen(k))]
    except (sqlite3.Error, OSError):
        return []


def _bis_zahlungen(anfrage: web.Request) -> str:
    return (datetime.fromtimestamp(anfrage.app[ANMELDUNG].jetzt(), _BERLIN).date() - timedelta(days=7)).isoformat()


def _datev_gedeckt(anfrage: web.Request) -> int:
    """#156: Zahlungen im selben Zeitraum wie `_offene_zahlungen`, deren Beleg im DATEV-Bestand liegt; Fehler ergeben 0."""
    k = anfrage.app[KONFIG]
    if k is None or not k.zuordnung_ab:
        return 0
    try:
        return zuordnung.zaehle_datev(_bewegungen(k), k.zuordnung_ab, _bis_zahlungen(anfrage))
    except (sqlite3.Error, OSError):
        return 0


def _automatik(k) -> list[dict]:
    """#203: Stand der Erkennung der Finanzbehörden und Zahl der Zahlungen ab `[zuordnung] ab`, die sie träfe (weder
    zugeordnet noch gedeckt noch einzeln erledigt, auch bei ausgeschalteter Regel); leer, wenn die Zahl 0 und die Regel an
    ist. Eine unlesbare Datenbank ergibt nichts."""
    if k is None or not k.zuordnung_ab:
        return []
    try:
        an = "finanzamt" not in zuordnung.lies_automatik_aus(_bewegungen(k))
        anzahl = sum(erkennung.finanzbehoerde(z["gegenpartei"], z["zweck"]) for z in
                     zuordnung.lies_offene_zahlungen(_bewegungen(k), k.zuordnung_ab, "9999-12-31", regeln=False))
    except (sqlite3.Error, OSError):
        return []
    return [{"art": "finanzamt", "an": an, "anzahl": anzahl}] if anzahl or not an else []


async def aufgaben(anfrage: web.Request) -> web.Response:
    """Die offenen Anhänge der Merkliste, neueste zuerst; nur die festgelegten Felder (keine Mail-Kennungen, keine Pfade).
    Dazu `zahlungen` (#84): Zahlungen ohne Beleg, unabhängig von der Merkliste; `datev` (#156): Zahl der Zahlungen mit
    Beleg im DATEV-Bestand, nur wenn es welche gibt."""
    if (k := anfrage.app[KONFIG]) is None:
        return _mit_stand(anfrage, {"stapel": [], "zahlungen": []})
    try:
        zustand = await asyncio.to_thread(_merkliste, k)
    except _Abbruch as ab:
        return _json({"fehler": ab.fehler}, ab.status)
    stapel = [{"sha256": h, **{f: a.get(f) for f in _STAPEL_FELDER}, "grund": texte_de.grund_satz(a.get("grund")),  # #458: Satz; die Listenzeile nimmt `grund_kurz`
               "grund_kurz": texte_de.grund_kurz(a.get("grund")),
               **({"kurz": kurz} if (kurz := vorlage.kurzfassung(a))
                                                                        else {}),
               **({"mail": True} if a.get("teil_id") == "mail" else {})}  # #359; #457: Mail ohne angehängte Datei
              for h, a in vorlage.mit_stand(zustand, vorlage.OFFEN).items()]
    stapel.sort(key=lambda s: (s["datum"] or "", s["sha256"]), reverse=True)
    weggelassen = sorted(({"sha256": h, **{f: a.get(f) for f in _STAPEL_FELDER}, "modell_grund": a.get("modell_grund"),
                           **({"weglass_grund": a["weglass_grund"]} if a.get("weglass_grund") else {})}  # #207: aus dem Hinweis
                          for h, a in vorlage.mit_stand(zustand, vorlage.WEGLASSEN).items()),
                         key=lambda s: (s["datum"] or "", s["sha256"]), reverse=True)  # #163: mit Begründung des Modells
    offen, auswahl, gebucht = await asyncio.to_thread(_offene_buchungen, k)
    datev = await asyncio.to_thread(_datev_gedeckt, anfrage)
    zahlungen = await asyncio.to_thread(_offene_zahlungen, anfrage)
    await asyncio.to_thread(_vorschlaege, k, zahlungen, zustand, stapel, _bis_zahlungen(anfrage))
    await asyncio.to_thread(_quellen, k, zahlungen)
    await asyncio.to_thread(_hinweise, k, zahlungen, stapel)
    if mit_beleg := await asyncio.to_thread(_ohne_buchung, anfrage):  # #492: keine Ziele für den Stapel
        await asyncio.to_thread(_vorschlaege, k, [z for z in mit_beleg if not z["beleg"]["sammel"]], zustand, [])
        zahlungen = sorted(zahlungen + mit_beleg, key=lambda z: z["datum"], reverse=True)
    automatik = await asyncio.to_thread(_automatik, k)
    return _mit_stand(anfrage, {"stapel": stapel, "weggelassen": weggelassen, "zahlungen": zahlungen, "buchungen": offen,
                                "auswahl": auswahl, "gebucht": gebucht, "regeln": await asyncio.to_thread(_regeln, k),
                                **({"datev": datev} if datev else {}), **({"automatik": automatik} if automatik else {})})


def _kandidaten(k, zustand: dict) -> tuple[list[dict], dict]:
    """#167: offene Anhänge und Mails der Merkliste und archivierte Belege ohne Zahlung, mit ihren Angaben; dazu die
    gelernten Namen. Nur lesend; Fehler beim Lesen von Index oder Datenbank ergeben keine archivierten Kandidaten."""
    liste = []
    for h, a in vorlage.mit_stand(zustand, vorlage.OFFEN).items():
        g = a.get("angaben") if isinstance(a.get("angaben"), dict) else {}
        name, adresse = parseaddr(a.get("von") or "")
        liste.append({"sha256": h, "quelle": "mail" if a.get("teil_id") == "mail" else "anhang", "betreff": a.get("betreff"),
                      "dateiname": a.get("dateiname"), "datum": g.get("datum") or a.get("datum"), "betrag": g.get("betrag"),
                      "nummer": g.get("nummer"), "aussteller": g.get("aussteller"), "absender": name or adresse or None,
                      "von": adresse or None})
    try:
        frei, gelernt = zuordnung.lies_freie_belege(_bewegungen(k))
        index = manifest.lese_index(k.index_pfad) if frei else []
    except (sqlite3.Error, OSError, ValueError):
        return liste, {}
    for e in index:
        if (b := frei.pop(e.sha256, None)) is not None:
            liste.append({"sha256": e.sha256, "quelle": "beleg", "betreff": e.quell_info.get("betreff"),
                          "dateiname": e.dateiname, "datum": (b.datum or b.leistungsdatum or e.empfangen_am or "")[:10],
                          "betrag": int(abs(b.brutto) * 100) if b.brutto is not None and b.waehrung == "EUR" else None,
                          "nummer": b.rechnungsnummer, "aussteller": b.aussteller, "absender": None, "von": None})
    return liste, gelernt


def _vorschlaege(k, zahlungen: list[dict], zustand: dict, stapel: list[dict], bis: str | None = None) -> None:
    """#167: jede Zahlung trägt `vorschlaege` (höchstens drei, siehe `zuordnung.vorschlaege`); #171: jeder Eintrag im
    Stapel trägt `zahlungen` (die Umkehrung, `zuordnung.zahlungsvorschlaege`); #219: mit `bis` dazu `konto`."""
    mit_konto = bool(bis and k.zuordnung_ab and stapel)
    kandidaten, gelernt = _kandidaten(k, zustand) if zahlungen or mit_konto else ([], {})
    funde = _funde(k, zustand) if any("beleg" not in z for z in zahlungen) else {}  # #492
    for z in zahlungen:
        z["vorschlaege"] = zuordnung.vorschlaege(z, kandidaten, gelernt)
        if (f := funde.get(z["finom_id"])) is not None:
            _mit_fund(z, f, kandidaten)

    offen = {c["sha256"]: c for c in kandidaten if c["quelle"] != "beleg"}
    eigen = _mit_eigenbeleg(k, bis) if mit_konto else {}
    for s in stapel:
        s["zahlungen"] = zuordnung.zahlungsvorschlaege(offen[s["sha256"]], zahlungen, gelernt) if s["sha256"] in offen else []
        s["zahlungen"] += [{**v, "eigenbeleg": eigen[v["finom_id"]][1]} for v in zuordnung.zahlungsvorschlaege(
            offen[s["sha256"]], [z for z, _ in eigen.values()], gelernt)] if s["sha256"] in offen and eigen else []  # #383
    if mit_konto:
        _konto(k, offen, gelernt, stapel, bis)


def _mit_eigenbeleg(k, bis: str) -> dict[str, tuple[dict, str]]:
    """#383: je Zahlung nur mit Eigenbeleg (Zeitraum wie die offenen) die Zahlung und der Dateiname des Eigenbelegs aus dem
    Index; ohne Eintrag im Index fehlt sie. Fehler beim Lesen ergeben keine."""
    if not (zahlungen := _eigenbeleg_zahlungen(k, bis)):
        return {}
    try:
        namen = {e.sha256: e.dateiname for e in manifest.lese_index(k.index_pfad)}
    except (OSError, ValueError):
        return {}
    return {z["finom_id"]: (z, namen[z["sha256"]]) for z in zahlungen if z["sha256"] in namen}


def _konto(k, offen: dict, gelernt: dict, stapel: list[dict], bis: str) -> None:
    """#219: jeder Eintrag im Stapel trägt `konto`, die Lage ohne offene Treffer: {"bis"} (Datum nach `bis`), {"belegt":
    Dateiname aus dem Index} (`zuordnung.belegt_mit`), sonst {}. Nur lesend; eine fehlende Datenbank (keine Kontodaten)
    und Fehler beim Lesen ergeben kein `konto`."""
    if not _bewegungen(k).exists():
        return
    try:
        belegte = zuordnung.lies_belegte_zahlungen(_bewegungen(k), k.zuordnung_ab, bis)
        namen = {e.sha256: e.dateiname for e in manifest.lese_index(k.index_pfad)} if belegte else {}
    except (sqlite3.Error, OSError, ValueError):
        return
    belegte = [b for b in belegte if b["sha256"] in namen]
    for s in stapel:
        if (c := offen.get(s["sha256"])) is None:
            continue
        if (c.get("datum") or "")[:10] > bis:
            s["konto"] = {"bis": bis}
        elif (b := zuordnung.belegt_mit(c, belegte, gelernt)) is not None:
            s["konto"] = {"belegt": namen[b["sha256"]]}
        elif e := next((v["eigenbeleg"] for v in s.get("zahlungen", []) if "eigenbeleg" in v), None):
            s["konto"] = {"eigenbeleg": e}  # #383: die Rechnung ersetzt den Eigenbeleg
        else:
            s["konto"] = {}


_ZUORDENBAR = ("sicher", "mittel")  # #177: nur diese Stufen bekommen „Zuordnen“; die Stufe kommt allein aus der Tabelle


def _zugeordnete(k, deckung: bool = False) -> set[str]:
    """#177: Prüfsummen, die schon einer Zahlung gehören (#198: mit `deckung` auch die in `datev_deckung`) oder kein Beleg sind (#375); nur lesend,
    Fehler ergeben keine."""
    try:
        db = zuordnung.lesend(_bewegungen(k))
        try:
            gedeckt = {z[0] for z in db.execute("SELECT sha256 FROM datev_deckung")} if deckung else set()
            return {z[0] for z in db.execute("SELECT sha256 FROM zuordnung")} | gedeckt | set(zuordnung.lies_kein_beleg(_bewegungen(k)))
        finally:
            db.close()
    except sqlite3.Error:
        return set()


def _funde(k, zustand: dict, abgelehnt: bool = True) -> dict[str, dict]:
    """#177: je Zahlung die neueste Zeile der Recherche, nur bei `[recherche] aktiv`; ohne veraltete Funde (Datei schon
    zugeordnet oder in der Merkliste weggelassen). #179: `abgelehnt` lässt zuordenbare Funde aus, die abgelehnt sind (gleiche
    Zahlung, gleicher Beleg, gleicher kandidaten_hash). Nur lesend."""
    funde = recherche.lies_funde(_bewegungen(k)) if k.recherche_aktiv else {}
    veraltet = set(vorlage.mit_stand(zustand, vorlage.WEGLASSEN)) | _zugeordnete(k) if funde else set()
    gedeckt = _zugeordnete(k, True) if any(z["quelle"] == "datev" for z in funde.values()) else set()  # #198
    nein = recherche.lies_ablehnungen(_bewegungen(k)) if funde and abgelehnt else set()
    return {f: z for f, z in funde.items()
            if (z["sha256"] is None or z["sha256"] not in (veraltet | gedeckt if z["quelle"] == "datev" else veraltet))
            and not (z["stufe"] in _ZUORDENBAR and (f, z["sha256"], z["kandidaten_hash"]) in nein)}


def _mit_fund(z: dict, f: dict, kandidaten: list[dict]) -> None:
    """#177: ein sicherer Fund steht ganz oben, ein mittlerer nach den Regel-Vorschlägen; ist der Beleg schon Vorschlag
    oder Kandidat, trägt dessen Zeile die Angaben (kein Doppel). Schwach oder nicht gefunden: nur `hinweis`."""
    if f["ausgang"] != "fund" or f["stufe"] not in _ZUORDENBAR:
        z["hinweis"] = {"stufe": f["stufe"] if f["ausgang"] == "fund" else "nicht_gefunden", "sicherheit": f["sicherheit"],
                        "begruendung": f["begruendung"], "naechster_schritt": f["naechster_schritt"]}
        return
    v, datev = z["vorschlaege"], f["quelle"] == "datev"  # #198: ein DATEV-Fund hat immer eine eigene Zeile
    zeile = None if datev else next((x for x in v if x["sha256"] == f["sha256"]), None)
    if zeile is None:
        k = None if datev else next((x for x in kandidaten if x["sha256"] == f["sha256"]), None)
        zeile = zuordnung._vorschlag(k, [], zuordnung._abstand(z, k)) if k is not None else {
            "sha256": f["sha256"], "quelle": "datev" if datev else "postfach", "titel": None, "betreff": None, "dateiname": None, "datum": None,
            "betrag": None, "gruende": [], "tage": None}  # reiner Postfach-Fund: BuHa kennt nur die Begründung
        v.append(zeile)
    if f["stufe"] == "sicher":
        v.remove(zeile)
        v.insert(0, zeile)
    zeile["recherche"] = {"stufe": f["stufe"], "sicherheit": f["sicherheit"], "begruendung": f["begruendung"]}


def _fund_von(k, zustand: dict, f: str, h: str, abgelehnt: bool = True) -> dict | None:
    """#177: der Fund (sicher oder mittel) mit dieser Prüfsumme in der neuesten Zeile der Zahlung, sonst None."""
    z = _funde(k, zustand, abgelehnt).get(f)
    if z is None or z["ausgang"] != "fund" or z["stufe"] not in _ZUORDENBAR or z["sha256"] != h:
        return None
    return z if z["quelle"] == "datev" or z["mail_id"] else None  # #198: ein Postfach-Fund ohne mail_id führt nie zu Gmail


async def fund_datei(anfrage: web.Request) -> web.Response:
    """GET …/fund/{sha256}/datei (#177): die Datei eines Funds der neuesten Zeile dieser offenen Zahlung unverändert aus
    Gmail; archiviert nichts, sonst 404."""
    k, h = _kennung(anfrage)
    f = anfrage.match_info["finom_id"]
    if not _ZAHLUNG_KENNUNG.fullmatch(f) or all(z["finom_id"] != f for z in await asyncio.to_thread(_offene_zahlungen, anfrage)):
        raise web.HTTPNotFound()
    try:
        fund = await asyncio.to_thread(_fund_von, k, await asyncio.to_thread(_merkliste, k), f, h)
        if fund is None:
            raise web.HTTPNotFound()
        if fund["quelle"] == "datev":  # #198: aus dem Bestandsordner, nie aus Gmail
            pfad = await asyncio.to_thread(recherche.bestand_datei, k, h)
            if pfad is None:
                raise _Abbruch(410, "bestand")
            daten = await asyncio.to_thread(pfad.read_bytes)
            art = erkenne(daten, pfad.name)
            return web.Response(body=daten, headers=_datei_koepfe(art.format, art.mime, pfad.name))
        datei = await asyncio.to_thread(_hole, anfrage.app, fund, h)
    except _Abbruch as ab:
        return _json({"fehler": ab.fehler}, ab.status)
    art = erkenne(datei.daten, datei.dateiname)
    return web.Response(body=datei.daten, headers=_datei_koepfe(art.format, art.mime, datei.dateiname))


async def fund_ablehnen(anfrage: web.Request) -> web.Response:
    """POST …/fund/{sha256}/ablehnen (#179): lehnt den sicheren oder mittleren Fund der neuesten Zeile dieser offenen Zahlung
    ab; Stufe, Sicherheit und Hash kommen aus der Zeile, nie aus dem Körper. Schon abgelehnt: 200, keine zweite Zeile."""
    f, h, k = await _zahlung_kennung(anfrage), anfrage.match_info["sha256"], anfrage.app[KONFIG]
    if not _KENNUNG.fullmatch(h) or all(z["finom_id"] != f for z in await asyncio.to_thread(_offene_zahlungen, anfrage)):
        raise web.HTTPNotFound()

    def schreiben() -> bool:
        with _sperre(k):
            zeile = _fund_von(k, _merkliste(k), f, h, abgelehnt=False)
            if zeile is None:
                return False
            try:
                recherche.lehne_ab(_bewegungen(k), zeile)
            except sqlite3.OperationalError as ex:
                belegt = "locked" in str(ex) or "busy" in str(ex)
                raise _Abbruch(409 if belegt else 503, "lauf" if belegt else "datenbank") from ex
            except (sqlite3.Error, OSError) as ex:
                raise _Abbruch(503, "datenbank") from ex
            return True
    try:
        if not await asyncio.to_thread(schreiben):
            raise web.HTTPNotFound()
    except _Abbruch as ab:
        return _json({"fehler": ab.fehler}, ab.status)
    return _json({"ok": True})


def _fund_ablegen(k, *funde: gmail.Fund) -> None:
    """#177: ein Postfach-Fund unverändert ins Archiv, wie beim Archivieren aus der Merkliste (nur ergänzen); #249: bei
    einem Link-Fall erst die Datei, dann die Mail."""
    try:
        vorlage.lege_ab(archiv.oeffne(k), list(funde), k.index_pfad)
    except Exception as ex:
        raise _Abbruch(503, "archiv") from ex


def _mit_rechnung(app: web.Application, k, datei: gmail.Fund) -> list[gmail.Fund]:
    """#249, vor der Schreib-Transaktion: bei einem Link-Fall [Datei aus dem Link, Mail], sonst [datei]; lässt sich
    keine Rechnung laden, 422 „link“ mit dem Grund."""
    try:
        return vorlage.mit_rechnung(datei, app[LINKABRUF], k.regeln)
    except vorlage.LinkFehler as ex:
        raise _Abbruch(422, "link", grund=ex.grund) from ex


def _pruefe_abweichung(anfrage: web.Request, z: dict, h: str, lies) -> None:
    """#492 (ADR-0052), vor jedem Zuordnen von Hand: Weichen Datum oder Betrag des Belegs klar von der Zahlung ab, 409 „abweichung“
    mit beiden Wertepaaren und `bestaetigung`, die die zweite Anfrage in `X-Abweichung` nennt. Sie steht für den verlangten Beleg `h`,
    die Zahlung und die Werte, nicht für die Bytes: Manche Portale bauen die Rechnung hinter einem Link bei jedem Abruf neu.
    `lies` gibt die Angaben des Belegs; was sich nicht auslesen lässt, wird nicht gemeldet."""
    k = anfrage.app[KONFIG]
    try:
        a = lies()
        mehr = a and abgleich.abweichung(z, a, kurse.lies(k.zustand_pfad.parent / kurse.DATEI))
    except _Abbruch:
        raise
    except Exception as ex:  # die Prüfung verhindert kein Zuordnen
        log.warning("Datum und Betrag nicht geprüft (%s)", type(ex).__name__)  # nur die Art, nie Inhalte
        return
    if not mehr:
        return
    bestaetigung = hashlib.sha256(json.dumps([h, z["finom_id"], mehr], sort_keys=True).encode()).hexdigest()
    if anfrage.headers.get("X-Abweichung") != bestaetigung:
        raise _Abbruch(409, "abweichung", abweichung={**mehr, "bestaetigung": bestaetigung})


def _archiv_angaben(k, h: str, name: str) -> auslesen.Angaben:
    """Die gespeicherten Angaben eines archivierten Belegs; hat der Lauf ihn noch nicht gelesen, aus dem Archiv."""
    return buchungen.lies_angaben(_bewegungen(k)).get(h) or auslesen.lies(
        archiv.oeffne(k).lese(archiv.dokument_schluessel(h)), name, k.regeln)


def _merk_angaben(app: web.Application, k, eintrag: dict, h: str) -> auslesen.Angaben:
    """Betrag und Datum aus der Merkliste (`vorlage._angaben`, nur Euro); fehlt eins davon, aus der Datei gelesen."""
    g = eintrag.get("angaben") if isinstance(eintrag.get("angaben"), dict) else {}
    if g.get("betrag") and g.get("datum"):
        return auslesen.Angaben(datum=g["datum"], brutto=Decimal(g["betrag"]) / 100, waehrung="EUR",
                                positionen=[Decimal(p) / 100 for p in g.get("positionen", [])])
    return auslesen.lies(_hole_eintrag(app, k, eintrag, h).daten, eintrag["dateiname"], k.regeln)


def _aus_der_merkliste(app: web.Application, k, zustand: dict, eintrag: dict, h: str):
    """(Prüfsumme, Name, ablegen, Angaben lesen) zu einem Eintrag der Merkliste. #249: eine Mail wird vor der Schreib-Transaktion
    geholt; ein Link-Fall bringt die Rechnung aus dem Link mit, ihre Prüfsumme wird zugeordnet."""
    if eintrag.get("teil_id") != gmail.MAIL_TEIL:
        return h, eintrag["dateiname"], lambda: _archivieren(app, k, zustand, h), lambda: _merk_angaben(app, k, eintrag, h)
    funde = _mit_rechnung(app, k, _hole(app, eintrag, h))
    name = funde[0].dateiname if len(funde) > 1 else eintrag["dateiname"]
    return kern.sha256(funde[0].daten), name, lambda: (_fund_ablegen(k, *funde), vorlage.liste(zustand).pop(h)), \
        lambda: auslesen.lies(funde[0].daten, funde[0].dateiname, k.regeln)


async def zahlung_suche(anfrage: web.Request) -> web.Response:
    """GET …/suche?q= (#170): Kandidaten wie bei den Vorschlägen zur Frage, ohne die Vorschläge; nur lesend, daher auch in
    der Abnahme-Instanz. Nur für Zahlungen, die gerade offen sind (sonst 404); `q` fehlt oder zu lang: 400 „suche“."""
    f, k = anfrage.match_info["finom_id"], anfrage.app[KONFIG]
    if k is None or not _ZAHLUNG_KENNUNG.fullmatch(f):
        raise web.HTTPNotFound()
    q = anfrage.query.get("q")
    if q is None or len(q) > SUCHE_LAENGE:
        return _json({"fehler": "suche"}, 400)
    zahlung = next((z for z in await asyncio.to_thread(lambda: _offene_zahlungen(anfrage) + _ohne_buchung(anfrage))
                    if z["finom_id"] == f), None)  # #492
    if zahlung is None:
        raise web.HTTPNotFound()
    try:
        zustand = await asyncio.to_thread(_merkliste, k)
    except _Abbruch as ab:
        return _json({"fehler": ab.fehler}, ab.status)
    return _json({"treffer": await asyncio.to_thread(_suche, k, zahlung, zustand, q)})


def _suche(k, zahlung: dict, zustand: dict, q: str) -> list[dict]:
    kandidaten, gelernt = _kandidaten(k, zustand)
    ausser = {v["sha256"] for v in zuordnung.vorschlaege(zahlung, kandidaten, gelernt)}
    return zuordnung.suche(zahlung, kandidaten, q, ausser)


def _wirksam(k) -> dict:
    """#158: wirksame Belegquellen je Gegenpartei; nur lesend, Fehler beim Lesen ergeben keine."""
    try:
        return nachsuche.wirksame_quellen(_bewegungen(k), manifest.lese_index(k.index_pfad))
    except (sqlite3.Error, OSError, ValueError):
        return {}


def _quellen(k, zahlungen: list[dict]) -> None:
    """#158: jede Zahlung mit Gegenpartei (kein Zahlungsdienst) trägt `quellen`, ihre wirksame Belegquelle."""
    mit = [z for z in zahlungen if nachsuche.mit_namen(z.get("gegenpartei") or "")]
    wirksam = _wirksam(k) if mit else {}
    for z in mit:
        z["quellen"] = nachsuche.als_liste(wirksam, z["gegenpartei"])


_VERLAUF_FELDER = ("nr", "art", "text", "aktion", "zeitpunkt")


def _verlauf(eintraege: list[dict]) -> list[dict]:
    return [{f: e[f] for f in _VERLAUF_FELDER} for e in eintraege if e["art"] != "fehler"]  # #206: Fehler nicht


def _hinweise(k, zahlungen: list[dict], stapel: list[dict]) -> None:
    """#205: Zahlungen (#207: und offene Anhänge) mit Einträgen tragen `hinweis_stand` und `hinweise`; Fehler beim Lesen ergeben keine."""
    try:
        alle = zahlungshinweis.lies(_bewegungen(k))
    except (sqlite3.Error, OSError, ValueError):
        return
    for z, f in [(z, z["finom_id"]) for z in zahlungen] + [(s, anhanghinweis.schluessel(s["sha256"])) for s in stapel]:
        if eintraege := alle.get(f):
            z["hinweis_stand"], z["hinweise"] = zahlungshinweis.stand(eintraege, k.hinweis_versuche), _verlauf(eintraege)


_OFFEN_GRUND = {"ohne Datum": "ohne-datum", "mehrere Steuersätze": "mehrere", buchungen.FREMD_OHNE_KURS: "ohne-kurs",
                buchungen.FREMD_OHNE_EURO: "ohne-euro", "ohne Betrag": "ohne-betrag", "ohne Konto": "ohne-konto",
                "weder Kreditor noch Debitor": "kein-partner", "Gutschrift an Kunden": "gutschrift",
                ohne_buchung.UNBEKANNT: "art", uebergaben.TEILS_DATEV: "datev-teils", uebergaben.UNKLAR_DATEV: "datev-unklar",
                ohne_buchung.VOR_START: "vor-start", ohne_buchung.FOLGT: "folgt"}
_PRUEFEN_HILFT = {"mehrere", "ohne-konto", "kein-partner", "gutschrift"}  # #491: dort wählbar in der Prüfansicht


def _offene_belege(k, quartal: str) -> list[dict]:
    """#491: die Belege hinter „mehrere Steuersätze“ und „Andere offene Belege“ der Übersicht (ohne „unsicher“), mit Grund;
    `pruefbar`: ohne Entscheidung, und die Prüfansicht kann den Grund beheben."""
    try:
        offen = uebergaben.bestand(k, *quartal_mod.grenzen(quartal))[1]
    except FileNotFoundError:
        return []
    offen = [o for o in offen if o["grund"] != "unsicher"]
    if not offen:
        return []
    angaben = buchungen.lies_angaben(_bewegungen(k))
    unentschieden = {b["sha256"] for b in buchungen.Speicher(_buchungen_db(k)).offene("unsicher", "wahrscheinlich", "sicher")}
    liste = []
    for o in sorted(offen, key=lambda o: (o.get("datum") or "9999", o["sha256"])):
        a, grund = angaben.get(o["sha256"]), _OFFEN_GRUND.get(o["grund"], o["grund"])  # #492: unbekannte wörtlich
        betrag, waehrung = o.get("betrag"), (a.waehrung if a else None) or "EUR"
        if o.get("finom_id"):  # #492: der Betrag der Zahlung, in Euro
            waehrung = "EUR"
        elif waehrung != "EUR":
            betrag = None if a.brutto is None else int(abs(a.brutto) * 100)
        liste.append({"sha256": o["sha256"], "dateiname": o.get("dateiname"), "datum": o.get("datum"), "betrag": betrag,
                      "waehrung": waehrung, "grund": grund,
                      "name": o.get("name") or (a.aussteller if a else None) or o.get("dateiname"),
                      **({"finom_id": o["finom_id"]} if o.get("finom_id") else {}),
                      "pruefbar": grund in _PRUEFEN_HILFT and o["sha256"] in unentschieden})
    return liste


def _uebergabe_daten(anfrage: web.Request) -> dict:
    k = anfrage.app[KONFIG]
    heute = datetime.fromtimestamp(anfrage.app[ANMELDUNG].jetzt(), _BERLIN).date()
    liste, gewaehlt = uebergaben.quartale(k.zuordnung_ab, heute)
    bis = (heute - timedelta(days=7)).isoformat()
    return {"quartale": [{"quartal": q, "jahr": int(q[:4]), "nr": int(q[5:]), **uebergaben.uebersicht(k, q, bis),
                          "belege": _offene_belege(k, q),
                          "datev": zuordnung.lies_datev_quartal(_bewegungen(k), *quartal_mod.grenzen(q))}
                         for q in liste], "gewaehlt": gewaehlt, "gesperrt": _gesperrt(k), "uebergaben": uebergaben.liste(k)}


def _gesperrt(k) -> bool:
    """#110: ohne Berater- oder Mandantennummer entsteht kein Paket; ein fehlendes Bankkonto sperrt nicht."""
    return bool({"Beraternummer", "Mandantennummer"} & set(k.datev.platzhalter))


async def uebergabe(anfrage: web.Request) -> web.Response:
    """#109: je Quartal, was ins nächste Paket käme und was noch offen ist; nur lesend. Ohne Konfiguration 503 „archiv“,
    unlesbare Datenbank 503 „datenbank“."""
    if anfrage.app[KONFIG] is None:
        return _json({"fehler": "archiv"}, 503)
    try:
        return _mit_stand(anfrage, await asyncio.to_thread(_uebergabe_daten, anfrage))
    except (sqlite3.Error, OSError):
        return _json({"fehler": "datenbank"}, 503)


def _erzeuge(k, quartal: str, jetzt: datetime) -> dict | None:
    erg = uebergaben.uebergib(k, quartal, jetzt)
    return None if erg is None else {"nr": uebergaben.nummer(k, erg), "art": erg.art, "buchungen": erg.anzahl_buchungen,
                                     "zahlungen": erg.anzahl_zahlungen}


async def uebergabe_erzeugen(anfrage: web.Request) -> web.Response:
    """#110: POST /api/uebergaben mit {"quartal": "2026-4"} hält über `uebergaben.uebergib` eine Übergabe fest; 201
    {nr, art, buchungen, zahlungen}. Quartal nicht in der Reiter-Liste 400, Nummern fehlen 409 „nummern“, nichts Neues
    409 „nichts-neu“, Archiv 503 „archiv“, Datenbank oder Dateien 503 „datenbank“ (dann kein Ordner, kein Eintrag)."""
    if (k := anfrage.app[KONFIG]) is None:
        return _json({"fehler": "archiv"}, 503)
    if anfrage.app[ANMELDUNG].e.nur_lesen:
        return _json({"fehler": "nur-lesen"}, 403)
    daten = await _lesen(anfrage, "json")
    quartal = daten.get("quartal") if isinstance(daten, dict) else None
    jetzt = datetime.fromtimestamp(anfrage.app[ANMELDUNG].jetzt(), _BERLIN)
    if not isinstance(quartal, str) or quartal not in uebergaben.quartale(k.zuordnung_ab, jetzt.date())[0]:
        return _abweisen(anfrage, _json({"fehler": "quartal"}, 400))
    if _gesperrt(k):
        return _json({"fehler": "nummern"}, 409)
    try:
        erg = await asyncio.to_thread(_erzeuge, k, quartal, jetzt)
    except (sqlite3.Error, OSError) as ex:
        log.warning("Übergabe gescheitert: %s", type(ex).__name__)
        return _json({"fehler": "datenbank"}, 503)
    except Exception as ex:  # Beleg fehlt oder beschädigt (ListenFehler), oder das Archiv (GCS) antwortet nicht
        log.warning("Übergabe gescheitert: %s", type(ex).__name__)
        return _json({"fehler": "archiv"}, 503)
    return _json({"fehler": "nichts-neu"}, 409) if erg is None else _json(erg, 201)


async def uebergabe_paket(anfrage: web.Request) -> web.Response:
    """#110: GET /api/uebergaben/{nr}/paket: das Paket der Übergabe als ZIP, jedes Mal Byte für Byte gleich; nur lesend.
    Unbekannt 404 „unbekannt“, Ordner passt nicht zu den Prüfsummen 503 „pruefsumme“ (dann keine ZIP)."""
    if (k := anfrage.app[KONFIG]) is None:
        return _json({"fehler": "archiv"}, 503)
    try:
        name, daten = await asyncio.to_thread(uebergaben.paket_zip, k, int(anfrage.match_info["nr"]))
    except KeyError:
        return _json({"fehler": "unbekannt"}, 404)
    except uebergaben.Abweichung:
        return _json({"fehler": "pruefsumme"}, 503)
    except sqlite3.Error:
        return _json({"fehler": "datenbank"}, 503)
    return web.Response(body=daten, headers={"Content-Type": "application/zip", "X-Content-Type-Options": "nosniff",
                                             "Content-Disposition": f'attachment; filename="{name}"', **_NO_STORE})


def _buchungen_db(k) -> Path:
    return k.zustand_pfad.parent / "buchungen.sqlite"


def _ohne_markierte(k, liste: list[dict]) -> list[dict]:
    """#375: ohne Belege, die als „kein Beleg“ markiert sind. #377: Eigenbelege tragen `eigenbeleg` (dort gibt es kein
    „Falsche Zahlung“: ein Eigenbeleg gehört nur zu seiner Zahlung)."""
    markiert = zuordnung.lies_kein_beleg(_bewegungen(k))
    eigene = {e.sha256 for e in manifest.lese_index(k.index_pfad) if e.quelle == "eigenbeleg"} if liste else set()
    return [{**b, "eigenbeleg": True} if b["sha256"] in eigene else b for b in liste if b["sha256"] not in markiert]


def _mit_aussteller(k, liste: list[dict]) -> list[dict]:
    """#374: dazu je Buchung `aussteller`, der Name vom Beleg als Vorbelegung für einen neuen Lieferanten; None, wenn er
    fehlt, nicht lesbar ist oder die eigene Firma nennt."""
    try:
        angaben = buchungen.lies_angaben(_bewegungen(k)) if liste else {}
    except (sqlite3.Error, OSError):
        angaben = {}
    firma = kontierung.namensschluessel(k.datev.firma)
    for b in liste:
        name = " ".join((angaben[b["sha256"]].aussteller or "").split()) if b["sha256"] in angaben else ""
        eigen = firma and kontierung.namensschluessel(name) == firma
        b["aussteller"] = None if eigen else name[:buchungen.NAME_LAENGE].strip() or None
    return liste


def _mit_zahlung(k, liste: list[dict]) -> list[dict]:
    """#469: dazu je Buchung `waehrung` (laut Beleg, ohne Angabe EUR) und `zahlungen`, die zugeordneten Zahlungen in Euro
    [{datum, betrag}]; ist bewegungen.sqlite nicht lesbar: EUR und keine Zahlung."""
    try:
        angaben = buchungen.lies_angaben(_bewegungen(k)) if liste else {}
        zahlungen = zuordnung.lies_zahlungen(_bewegungen(k)) if liste else {}
    except (sqlite3.Error, OSError):
        angaben, zahlungen = {}, {}
    for b in liste:
        b["waehrung"] = (angaben[b["sha256"]].waehrung if b["sha256"] in angaben else None) or "EUR"
        b["zahlungen"] = zahlungen.get(b["sha256"], [])
    return liste


def _lies_buchungen(k) -> tuple[list[dict], dict]:
    """#22: offene unsichere Vorschläge und die Auswahl, nur über buchungen.py (#96). Fehlt die Datenbank, wird sie nicht
    angelegt; Fehler der Datenbank gehen an den Aufrufer."""
    if not _buchungen_db(k).exists():
        return [], {"lieferanten": [], "konten": [], "steuer": []}
    s = buchungen.Speicher(_buchungen_db(k))
    return _ohne_markierte(k, s.offene()), s.auswahl()


def _offene_buchungen(k) -> tuple[list[dict], dict, list[dict]]:
    """#22: offene unsichere Vorschläge und die Auswahl, nur über buchungen.py (#96); #101 dazu die ohne Prüfung
    gebuchten (sicher/wahrscheinlich). Fehlt die Datenbank, wird sie nicht angelegt; ist sie unlesbar, bleiben die
    Listen leer (Anhänge und Zahlungen bleiben davon unberührt)."""
    leer = {"lieferanten": [], "konten": [], "steuer": []}
    if not _buchungen_db(k).exists():
        return [], leer, []
    try:
        s = buchungen.Speicher(_buchungen_db(k))
        offen, gebucht = (_ohne_markierte(k, s.offene(*stufen)) for stufen in ((), ("sicher", "wahrscheinlich")))
        _mit_zahlung(k, _mit_aussteller(k, offen + gebucht))
        return offen, s.auswahl(), gebucht
    except (sqlite3.Error, OSError):
        return [], leer, []


@contextlib.contextmanager
def _buchungsfehler(wort: str = "buchungen"):
    """#97: Fehler der Datenbank -> konnektor.Fehler: Lauf belegt „lauf“, sonst `wort` (nicht lesbar)."""
    try:
        yield
    except sqlite3.OperationalError as ex:
        belegt = "locked" in str(ex) or "busy" in str(ex)
        raise konnektor.Fehler("lauf" if belegt else wort) from None
    except (sqlite3.Error, OSError, ValueError):
        raise konnektor.Fehler(wort) from None


def _buchungen_fuer_claude(app: web.Application, k):
    """#97: Lesen wie /api/aufgaben und Entscheiden wie POST /api/buchungen/{sha256}/entscheiden, für den Konnektor."""
    def lesen() -> tuple[list[dict], dict]:
        with _buchungsfehler():
            offen, wahl = _lies_buchungen(k)
        # ohne buchungen.sqlite trotzdem alle Steuer-Möglichkeiten (dieselbe feste Liste wie auswahl()), nichts angelegt
        steuer = wahl["steuer"] or [{"schluessel": s, "text": t} for s, t in buchungen.STEUER.items()]
        return offen, {**wahl, "steuer": steuer}

    def entscheiden(sha: str, lieferant: int, konto: int, steuer: str | None) -> bool:
        jetzt = datetime.fromtimestamp(app[ANMELDUNG].jetzt(), ZoneInfo("UTC")).isoformat(timespec="seconds")
        with _buchungsfehler():
            if sha in zuordnung.lies_kein_beleg(_bewegungen(k)):  # #378: die Liste war schon geholt, der Beleg ist inzwischen markiert
                raise konnektor.Fehler("buchung.markiert")
            try:
                return buchungen.Speicher(_buchungen_db(k)).entscheide(sha, lieferant, konto, steuer, jetzt)
            except KeyError:  # der Lauf hat den Vorschlag gerade ersetzt
                raise konnektor.Fehler("buchung.stand") from None
            except ValueError as ex:  # zwischen Finden und Speichern anderswo entschieden, oder Wert außerhalb der Auswahl
                raise konnektor.Fehler("buchung.stand" if "entschieden" in str(ex) else "buchung.auswahl") from None
    return lesen, entscheiden


def _zahlungen_fuer_claude(app: web.Application, k):
    """#511: alle Kontobewegungen mit dem Stand der Web-App (`zahlungsstand.lies`), für den Konnektor; nur lesend."""
    def lesen() -> list[dict]:
        anfrage = SimpleNamespace(app=app)
        with _buchungsfehler("zahlungen"):
            ohne = {z["finom_id"]: (z["beleg"]["sha256"], z["beleg"]["grund"]) for z in _lies_ohne_buchung(anfrage)}
            return zahlungsstand.lies(_bewegungen(k), k.zuordnung_ab, _bis_zahlungen(anfrage), ohne)
    return lesen


def _stimmt_nicht_fuer_claude(app: web.Application, k):
    """#378: „Stimmt nicht“ und Rückgängig für den Konnektor, derselbe Weg wie POST /api/buchungen/{sha256}/stimmt-nicht[/zurueck]:
    Beleg im Archiv, Schreiben in der Laufsperre (ADR-0041). Grund None nimmt die jüngste Entscheidung zurück."""
    def stimmt_nicht(sha: str, grund: str | None) -> list[str] | None:
        jetzt = datetime.fromtimestamp(app[ANMELDUNG].jetzt(), ZoneInfo("UTC")).isoformat(timespec="seconds")
        if not _bewegungen(k).exists():
            raise konnektor.Fehler("buchungen")
        if not any(e.sha256 == sha for e in manifest.lese_index(k.index_pfad)):
            raise konnektor.Fehler("buchung.stand")
        try:
            with _sperre(k):
                with _buchungsfehler():
                    s = zuordnung.Speicher(_bewegungen(k))
                    return s.stimmt_nicht_zurueck(sha, jetzt) if grund is None else s.stimmt_nicht(sha, _STIMMT_NICHT[grund], jetzt)
        except _Abbruch as ab:
            raise konnektor.Fehler(ab.fehler) from ab
    return stimmt_nicht


def _ganz(wert) -> bool:
    return isinstance(wert, int) and not isinstance(wert, bool)


def _teile_form(teile) -> bool:
    """#3: Form der Teile im Körper: Liste von {schluessel: Text, betrag: ganz, steuer: ganz}, #8: oder {gegenkonto: ganz,
    betrag: ganz}; Inhalt prüft der Speicher."""
    return isinstance(teile, list) and all(
        isinstance(x, dict) and _ganz(x.get("betrag")) and (_ganz(x.get("gegenkonto")) if "gegenkonto" in x else
                                                             isinstance(x.get("schluessel"), str) and _ganz(x.get("steuer")))
        for x in teile)


async def buchung_entscheiden(anfrage: web.Request) -> web.Response:
    """POST /api/buchungen/{sha256}/entscheiden mit {lieferant, konto, steuer}: speichert über `buchungen.entscheide`
    (#96); 200 {"regel": …}. Unbekannt 404, schon entschieden 409, Werte außerhalb der Auswahl 400; dann nichts gespeichert.
    #374: `neuer_lieferant` (Name) statt `lieferant` legt ihn an, die Antwort nennt ihn als `lieferant` {nummer, name}; gibt es
    ihn schon: 409 „lieferant“ mit dem bestehenden."""
    k, sha = anfrage.app[KONFIG], anfrage.match_info["sha256"]
    if k is None or not _KENNUNG.fullmatch(sha) or not _buchungen_db(k).exists():
        raise web.HTTPNotFound()
    if anfrage.app[ANMELDUNG].e.nur_lesen:
        return _json({"fehler": "nur-lesen"}, 403)
    try:
        d = await anfrage.json()
    except ValueError:
        d = None
    if sha in await asyncio.to_thread(zuordnung.lies_kein_beleg, _bewegungen(k)):  # #377: veralteter Tab, Beleg inzwischen markiert
        return _json({"fehler": "kein-beleg"}, 409)
    teile = d.get("teile") if isinstance(d, dict) else None
    neu = d.get("neuer_lieferant") if isinstance(d, dict) else None
    if not isinstance(d, dict) or not (isinstance(neu, str) if "lieferant" not in d else _ganz(d["lieferant"]) and
                                       "neuer_lieferant" not in d) or not _ganz(d.get("konto")) or \
            ("teile" in d and not _teile_form(teile)) or (("teile" not in d or buchungen._konto_teile(teile)) and
                                                         not isinstance(d.get("steuer"), str)):
        return _json({"fehler": "werte"}, 400)
    jetzt = datetime.fromtimestamp(anfrage.app[ANMELDUNG].jetzt(), ZoneInfo("UTC")).isoformat(timespec="seconds")

    def speichern() -> dict:
        s = buchungen.Speicher(_buchungen_db(k))
        regel = s.entscheide(sha, d.get("lieferant"), d["konto"], d.get("steuer"), jetzt, teile, d.get("hinweis"), neu)
        return {"regel": regel, **({"lieferant": s.angelegt(sha)} if neu is not None else {})}
    try:
        return _json(await asyncio.to_thread(speichern))
    except KeyError:
        raise web.HTTPNotFound()
    except buchungen.LieferantVorhanden as ex:
        return _json({"fehler": "lieferant", "lieferant": {"nummer": ex.nummer, "name": ex.name}}, 409)
    except ValueError as ex:
        return _json({"fehler": "entschieden"}, 409) if "entschieden" in str(ex) else _json({"fehler": "werte"}, 400)
    except sqlite3.OperationalError as ex:
        belegt = "locked" in str(ex) or "busy" in str(ex)
        return _json({"fehler": "lauf" if belegt else "datenbank"}, 409 if belegt else 503)
    except (sqlite3.Error, OSError):
        return _json({"fehler": "datenbank"}, 503)


GESPRAECH_MAX = 500  # #459: Zeichen einer Nachricht des Betreibers


def _gespraech_buchen(s: buchungen.Speicher, sha: str, vorschlag: dict, jetzt: str) -> bool:
    """#459: bucht den gespeicherten Vorschlag über `entscheide` (Werte prüft der Speicher gegen die Auswahl) und hängt die
    Tatsache an; True, wenn eine Regel entstand. #479: mit Teilen wie die Steuer-Aufteilung von Hand (#3)."""
    w = buchung_gespraech.werte(vorschlag)
    regel = s.entscheide(sha, w["lieferant"], w["konto"], w["steuer"], jetzt, teile=w.get("teile"))
    try:
        s.sage(sha, "gebucht", buchung_gespraech.gebucht_text(vorschlag, regel), jetzt, vorschlag=vorschlag)
    except sqlite3.OperationalError:  # gebucht ist gebucht; nur die Tatsache fehlt im Verlauf
        log.warning("Gespräch: Eintrag „gebucht“ nicht gespeichert")
    return regel


def _ohne_teile(verlauf: list[dict]) -> list[dict]:
    """#483: Verlauf für eine alte, noch offene Seite: Einen Vorschlag mit Teilen (#479) kann sie nicht zeichnen."""
    return [{**e, "vorschlag": None} if (e["vorschlag"] or {}).get("teile") else e for e in verlauf]


def _gespraech_schritt(app: web.Application, sha: str, text: str | None, aufteilung: bool | None,
                       ansicht: dict | None) -> dict:
    """#459: ein Schritt im Gespräch, synchron (im Thread): `text` None ist der Knopf „So buchen“. Ein kurzes Ja auf einen
    Vorschlag bucht ohne Claude; sonst fragt Claude. _Abbruch bei unbekanntem, entschiedenem oder markiertem Beleg, ohne
    Vorschlag zum Buchen und wenn Claude abgeschaltet ist; dann ist nichts gespeichert. #483: `aufteilung` sagt, ob in der
    Ansicht die Steuer-Aufteilung offen ist; dann bucht nur ein Vorschlag mit mindestens zwei Teilen. #485: `ansicht` ist,
    was „Stimmt so“ buchen würde; weicht es vom Vorschlag ab, bucht das Gespräch nichts. Fehlt eine der Angaben, ist es eine
    alte, noch offene Seite: Sie bucht nie."""
    k = app[KONFIG]
    zeit = lambda: datetime.fromtimestamp(app[ANMELDUNG].jetzt(), ZoneInfo("UTC")).isoformat(timespec="seconds")  # noqa: E731
    s = buchungen.Speicher(_buchungen_db(k))

    def veraltet(verlauf: list[dict]) -> dict:
        # Nicht gespeichert; Rolle „gebucht“, weil eine alte Seite deren Text wörtlich als Zeile zeigt.
        return {"verlauf": [*_ohne_teile(verlauf), {"rolle": "gebucht", "text": texte_de.GESPRAECH["veraltet"], "vorschlag": None,
                                       "zeitpunkt": zeit()}], "gebucht": False}
    try:
        kontext = s.kontext(sha)
    except KeyError:
        raise _Abbruch(404, "unbekannt") from None
    _mit_zahlung(k, [kontext["buchung"]])
    if kontext["entschieden"]:
        raise _Abbruch(409, "entschieden")
    if sha in zuordnung.lies_kein_beleg(_bewegungen(k)):  # #377: veralteter Tab, Beleg inzwischen markiert
        raise _Abbruch(409, "kein-beleg")
    verlauf = s.gespraech(sha)
    vorschlag = buchung_gespraech.letzter_vorschlag(verlauf)
    if vorschlag and kontext["mehrere"] and "teile" not in vorschlag:  # #479: bei mehreren Sätzen nur mit Teilen
        vorschlag = None
    kurz = text is None or buchung_gespraech.ist_ja(text)
    if text is None and vorschlag is None:
        raise _Abbruch(409, "kein-vorschlag")
    alt = aufteilung is None or ansicht is None
    if kurz and vorschlag and alt:
        return veraltet(verlauf)
    gesperrt = None  # sonst der Grund, warum nur „Stimmt so“ bucht
    if vorschlag and (aufteilung or kontext["mehrere"]) and len(vorschlag.get("teile") or []) < 2:
        gesperrt = "mehrere"
    elif vorschlag and not alt and not buchung_gespraech.gleich(vorschlag, ansicht):
        gesperrt = "geaendert"
    if text is None and gesperrt:
        raise _Abbruch(409, gesperrt)
    if not (kurz and vorschlag) and not k.hinweis_claude:
        raise _Abbruch(503, "aus")
    if text is not None:
        s.sage(sha, "betreiber", text, zeit())
    if kurz and gesperrt:
        s.sage(sha, "fehler", gesperrt, zeit())
        return {"verlauf": s.gespraech(sha), "gebucht": False}
    if not (kurz and vorschlag):
        verlauf = s.gespraech(sha)
        lieferant = (kontext["buchung"]["lieferant"] or {}).get("nummer")  # #471: Buchungen des Steuerbüros als Kontext
        stb = steuerbuero.kontext(steuerbuero.lade(k.kontoblatt), lieferant,
                                  [e["text"] for e in verlauf if e["rolle"] == "betreiber"])
        erg = buchung_gespraech.frage(kontext, s.auswahl(), verlauf, stb, modell=k.hinweis_modell,
                                      zeitgrenze=k.hinweis_zeitgrenze)
        if erg["art"] == "buchen" and (vorschlag is None or buchung_gespraech.mit_einwand(text)):
            erg = {"art": "fehler", "text": "kein-vorschlag" if vorschlag is None else "einwand"}
        if erg["art"] == "buchen" and alt:
            return veraltet(s.gespraech(sha))
        if erg["art"] == "buchen" and gesperrt:
            erg = {"art": "fehler", "text": gesperrt}
        if erg["art"] != "buchen":
            s.sage(sha, "claude" if erg["art"] == "antwort" else "fehler", erg["text"], zeit(), vorschlag=erg.get("vorschlag"),
                   modell=erg.get("modell"))
            if aufteilung is None and (erg.get("vorschlag") or {}).get("teile"):
                return veraltet(s.gespraech(sha))
            verlauf = s.gespraech(sha)
            return {"verlauf": _ohne_teile(verlauf) if aufteilung is None else verlauf, "gebucht": False}
    try:
        regel = _gespraech_buchen(s, sha, vorschlag, zeit())
    except KeyError:
        raise _Abbruch(404, "unbekannt") from None
    except ValueError as ex:
        raise _Abbruch(409, "entschieden" if "entschieden" in str(ex) else "werte") from None
    return {"verlauf": s.gespraech(sha), "gebucht": True, "regel": regel}


async def buchung_gespraech_lesen(anfrage: web.Request) -> web.Response:
    """GET /api/buchungen/{sha256}/claude (#459): 200 {"verlauf": [{rolle, text, vorschlag, zeitpunkt}]}; unbekannt 404.
    Vorschläge mit Teilen nur mit `?teile=1` (#483: alte Seiten schicken das nicht)."""
    k, sha = anfrage.app[KONFIG], anfrage.match_info["sha256"]
    if k is None or not _KENNUNG.fullmatch(sha) or not _buchungen_db(k).exists():
        raise web.HTTPNotFound()

    def lesen() -> list[dict] | None:
        s = buchungen.Speicher(_buchungen_db(k))
        try:
            s.kontext(sha)
        except KeyError:
            return None
        verlauf = s.gespraech(sha)
        return verlauf if anfrage.query.get("teile") == "1" else _ohne_teile(verlauf)
    try:
        verlauf = await asyncio.to_thread(lesen)
    except (sqlite3.Error, OSError):
        return _json({"fehler": "datenbank"}, 503)
    if verlauf is None:
        raise web.HTTPNotFound()
    return _json({"verlauf": verlauf})


async def buchung_gespraech_schicken(anfrage: web.Request) -> web.Response:
    """POST /api/buchungen/{sha256}/claude (#459, ADR-0048) mit {text} (1 bis 500 Zeichen) oder {buchen: true} (Knopf
    „So buchen“), dazu {aufteilung: true|false} (#483: Steuer-Aufteilung offen) und {ansicht: {…}} (#485: was „Stimmt so“
    buchen würde, Form wie …/entscheiden); ohne beide Angaben bucht nichts, bei Abweichung vom Vorschlag 409 „geaendert“:
    200 {verlauf, gebucht[, regel]}. Unbekannt 404, entschieden/markiert/ohne Vorschlag 409, Claude aus 503,
    Abnahme-Instanz 403, je Beleg nur ein Schritt zugleich (409 „laeuft“)."""
    k, sha = anfrage.app[KONFIG], anfrage.match_info["sha256"]
    if k is None or not _KENNUNG.fullmatch(sha) or not _buchungen_db(k).exists():
        raise web.HTTPNotFound()
    if anfrage.app[ANMELDUNG].e.nur_lesen:
        return _json({"fehler": "nur-lesen"}, 403)
    try:
        d = await anfrage.json()
    except ValueError:
        d = None
    aufteilung, ansicht = (d.pop(n, None) if isinstance(d, dict) else None for n in ("aufteilung", "ansicht"))
    text = d.get("text") if isinstance(d, dict) else None
    if aufteilung is not None and not isinstance(aufteilung, bool) or ansicht is not None and not isinstance(ansicht, dict):
        return _json({"fehler": "werte"}, 400)
    if isinstance(d, dict) and set(d) == {"buchen"} and d["buchen"] is True:
        text = None
    elif not (isinstance(d, dict) and set(d) == {"text"} and isinstance(text, str) and _speicherbar(text)
              and 1 <= len(text := text.strip()) <= GESPRAECH_MAX):
        return _json({"fehler": "werte"}, 400)
    laufend = anfrage.app[HINWEIS].setdefault("gespraech", set())
    if sha in laufend:
        return _json({"fehler": "laeuft"}, 409)
    laufend.add(sha)
    try:
        return _json(await asyncio.to_thread(_gespraech_schritt, anfrage.app, sha, text, aufteilung, ansicht))
    except _Abbruch as ab:
        if ab.status == 404:
            raise web.HTTPNotFound() from None
        return _json({"fehler": ab.fehler}, ab.status)
    except sqlite3.OperationalError as ex:
        belegt = "locked" in str(ex) or "busy" in str(ex)
        return _json({"fehler": "lauf" if belegt else "datenbank"}, 409 if belegt else 503)
    except (sqlite3.Error, OSError):
        return _json({"fehler": "datenbank"}, 503)
    finally:
        laufend.discard(sha)


_STIMMT_NICHT = {"kein-beleg": zuordnung.KEIN_BELEG, "falsche-zahlung": zuordnung.FALSCHE_ZAHLUNG}


async def _stimmt_nicht_ausfuehren(anfrage: web.Request, aktion) -> web.Response:
    """#377: gemeinsamer Weg für „Stimmt nicht“ und Rückgängig: Beleg muss im Archiv sein, Schreiben in der Laufsperre
    (ADR-0041). Der Speicher gibt die betroffenen Zahlungen zurück; None heißt „nichts zu tun“: 409 „nichts“."""
    k, sha = anfrage.app[KONFIG], anfrage.match_info["sha256"]
    if k is None or not _KENNUNG.fullmatch(sha) or not _bewegungen(k).exists():
        raise web.HTTPNotFound()
    if anfrage.app[ANMELDUNG].e.nur_lesen:
        return _json({"fehler": "nur-lesen"}, 403)
    if not any(e.sha256 == sha for e in manifest.lese_index(k.index_pfad)):
        raise web.HTTPNotFound()
    jetzt = datetime.fromtimestamp(anfrage.app[ANMELDUNG].jetzt(), ZoneInfo("UTC")).isoformat(timespec="seconds")

    def schreiben():
        with _sperre(k):
            return aktion(zuordnung.Speicher(_bewegungen(k)), jetzt)
    try:
        offen = await asyncio.to_thread(schreiben)
    except _Abbruch as ab:
        return _json({"fehler": ab.fehler}, ab.status)
    except sqlite3.OperationalError as ex:
        belegt = "locked" in str(ex) or "busy" in str(ex)
        return _json({"fehler": "lauf" if belegt else "datenbank"}, 409 if belegt else 503)
    except (sqlite3.Error, OSError):
        return _json({"fehler": "datenbank"}, 503)
    return _json({"fehler": "nichts"}, 409) if offen is None else _json({"zahlungen": offen})


async def buchung_stimmt_nicht(anfrage: web.Request) -> web.Response:
    """#377: POST /api/buchungen/{sha256}/stimmt-nicht mit {"grund": "kein-beleg"|"falsche-zahlung"} (ADR-0041); 200
    {"zahlungen": […]} mit den dadurch wieder offenen Zahlungen (leer: nur die Marke), 409 „nichts“, wenn nichts zu tun ist."""
    try:
        d = await anfrage.json()
    except ValueError:
        d = None
    grund = _STIMMT_NICHT.get(d.get("grund")) if isinstance(d, dict) and isinstance(d.get("grund"), str) else None
    if grund is None:
        return _json({"fehler": "grund"}, 400)
    return await _stimmt_nicht_ausfuehren(anfrage, lambda s, jetzt: s.stimmt_nicht(anfrage.match_info["sha256"], grund, jetzt))


async def buchung_stimmt_nicht_zurueck(anfrage: web.Request) -> web.Response:
    """#377: POST /api/buchungen/{sha256}/stimmt-nicht/zurueck nimmt die jüngste Entscheidung zurück; 200 {"zahlungen": […]}
    mit den wieder geltenden Zahlungen (leer: nur die Marke fällt weg), 409 „nichts“, wenn es nichts zurückzunehmen gibt."""
    return await _stimmt_nicht_ausfuehren(anfrage, lambda s, jetzt: s.stimmt_nicht_zurueck(anfrage.match_info["sha256"], jetzt))


async def ersetzen_zurueck(anfrage: web.Request) -> web.Response:
    """#492: POST /api/buchungen/{sha256}/ersetzen-zurueck mit {"zahlung": finom_id}: An der Zahlung gilt wieder, was dieser Beleg
    ersetzt hatte (ADR-0051); mit "wieder": true nimmt es das Zurücknehmen zurück. 200 {"zahlungen": [Prüfsummen, die jetzt
    gelten]}, 409 „nichts“, wenn das nicht geht."""
    try:
        d = await anfrage.json()
    except ValueError:
        d = None
    if not isinstance(d, dict) or not isinstance(f := d.get("zahlung"), str) or not isinstance(wieder := d.get("wieder", False), bool):
        return _json({"fehler": "zahlung"}, 400)
    return await _stimmt_nicht_ausfuehren(
        anfrage, lambda s, jetzt: s.ersetzen_zurueck(f, anfrage.match_info["sha256"], jetzt, wieder))


async def buchung_privat(anfrage: web.Request) -> web.Response:
    """#7: POST /api/buchungen/{sha256}/privat mit {"privat": true|false}: Beleg als „privat bezahlt“ markieren oder
    zurücknehmen (`buchungen.setze_privat`); 200 {"privat": …, "geaendert": …}. Unbekannt 404, kein Wahrheitswert 400,
    Beleg nicht von einem Lieferanten 409."""
    k, sha = anfrage.app[KONFIG], anfrage.match_info["sha256"]
    if k is None or not _KENNUNG.fullmatch(sha) or not _buchungen_db(k).exists():
        raise web.HTTPNotFound()
    if anfrage.app[ANMELDUNG].e.nur_lesen:
        return _json({"fehler": "nur-lesen"}, 403)
    try:
        d = await anfrage.json()
    except ValueError:
        d = None
    if not isinstance(d, dict) or not isinstance(d.get("privat"), bool):
        return _json({"fehler": "werte"}, 400)
    jetzt = datetime.fromtimestamp(anfrage.app[ANMELDUNG].jetzt(), ZoneInfo("UTC")).isoformat(timespec="seconds")
    try:
        geaendert = await asyncio.to_thread(buchungen.Speicher(_buchungen_db(k)).setze_privat, sha, d["privat"], jetzt)
    except KeyError:
        raise web.HTTPNotFound()
    except ValueError:
        return _json({"fehler": "kein-lieferant"}, 409)
    except sqlite3.OperationalError as ex:
        belegt = "locked" in str(ex) or "busy" in str(ex)
        return _json({"fehler": "lauf" if belegt else "datenbank"}, 409 if belegt else 503)
    except (sqlite3.Error, OSError):
        return _json({"fehler": "datenbank"}, 503)
    return _json({"privat": d["privat"], "geaendert": geaendert})


def _deutung(s: buchungen.Speicher, sha: str, text: str) -> dict:
    """#15: Deutung des Hinweises mit Kontoname und Steuer in Worten."""
    d = s.deute(sha, text)
    namen = {x["nummer"]: x["name"] for x in s.auswahl()["konten"]}
    return {"konto": None if d.konto is None else {"nummer": d.konto, "name": namen.get(d.konto, "")},
            "steuer": None if d.schluessel is None else {"schluessel": d.schluessel,
                                                         "text": texte_de.STEUER.get(d.schluessel, d.schluessel)},
            "quelle": d.quelle, "mehrdeutig": d.mehrdeutig}


async def buchung_hinweis(anfrage: web.Request) -> web.Response:
    """POST /api/buchungen/{sha256}/hinweis mit {text} (#15): deutet den Hinweis nach `belege.hinweis`, speichert nichts;
    200 {konto, steuer, quelle, mehrdeutig}. Unbekannt 404; Text kein String, leer oder über 80 Zeichen 400."""
    k, sha = anfrage.app[KONFIG], anfrage.match_info["sha256"]
    if k is None or not _KENNUNG.fullmatch(sha) or not _buchungen_db(k).exists():
        raise web.HTTPNotFound()
    try:
        d = await anfrage.json()
    except ValueError:
        d = None
    text = d.get("text") if isinstance(d, dict) else None
    if not isinstance(text, str) or not text.strip() or len(text.strip()) > hinweis.MAX_LAENGE:
        return _json({"fehler": "werte"}, 400)
    try:
        return _json(await asyncio.to_thread(_deutung, buchungen.Speicher(_buchungen_db(k)), sha, text))
    except KeyError:
        raise web.HTTPNotFound()
    except sqlite3.OperationalError as ex:
        belegt = "locked" in str(ex) or "busy" in str(ex)
        return _json({"fehler": "lauf" if belegt else "datenbank"}, 409 if belegt else 503)
    except (sqlite3.Error, OSError):
        return _json({"fehler": "datenbank"}, 503)


async def _zahlung_kennung(anfrage: web.Request) -> str:
    """Kennung aus dem Pfad (Buchstaben, Ziffern, - und _, 1 bis 100 Zeichen); Abnahme-Instanz: 403, nichts geschrieben."""
    f = anfrage.match_info["finom_id"]
    if anfrage.app[KONFIG] is None or not _ZAHLUNG_KENNUNG.fullmatch(f):
        raise web.HTTPNotFound()
    if anfrage.app[ANMELDUNG].e.nur_lesen:
        raise web.HTTPForbidden(text=json.dumps({"fehler": "nur-lesen"}), content_type="application/json")
    return f


def _speicherbar(text: str) -> bool:
    """#216: False bei einzelnen Ersatzzeichen (`\\ud800`), die sich nicht als UTF-8 speichern lassen."""
    try:
        text.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def _grund(daten) -> str | None:
    """Der sichtbare Wortlaut des Grundes aus dem Körper, sonst None (400)."""
    if not isinstance(daten, dict):
        return None
    if daten.get("grund") == "anderer":
        text = daten.get("text")
        text = text.strip() if isinstance(text, str) else ""
        return text if 1 <= len(text) <= 200 and _speicherbar(text) else None
    schluessel = _GRUENDE.get(daten.get("grund")) if isinstance(daten.get("grund"), str) else None
    return texte_de.TEXTE[schluessel] if schluessel else None


def _zahlung_schreiben(anfrage: web.Request, aktion) -> bool:
    """Schreibt in bewegungen.sqlite, in der Schreibsperre (#503); ist sie oder die Datenbank belegt: 409 „lauf“, anderer Datenbankfehler: 503.
    Fehlt die Datenbank, wird sie nicht angelegt: False."""
    pfad = _bewegungen(anfrage.app[KONFIG])
    if not pfad.exists():
        return False
    try:
        with _sperre(anfrage.app[KONFIG]):
            return aktion(zuordnung.Speicher(pfad))
    except zuordnung.ZuvielZugeordnet as ex:  # #422: die Rechnung ist schon zum Teil bezahlt
        raise _Abbruch(409, "teilbezahlt") from ex
    except sqlite3.OperationalError as ex:
        belegt = "locked" in str(ex) or "busy" in str(ex)
        raise _Abbruch(409 if belegt else 503, "lauf" if belegt else "datenbank") from ex
    except (sqlite3.Error, OSError) as ex:
        raise _Abbruch(503, "datenbank") from ex


async def _immer(anfrage: web.Request) -> bool:
    """#155: `"immer": true` im Körper (ohne Körper oder bei anderem Inhalt: False)."""
    try:
        daten = json.loads(await anfrage.read() or "{}")  # read() hält den Körper vor, auch nach `json()`
    except ValueError:
        return False
    return isinstance(daten, dict) and daten.get("immer") is True


async def zahlung_kein_beleg(anfrage: web.Request) -> web.Response:
    """POST …/kein-beleg: Grund wählen, nur für Zahlungen, die gerade offen sind."""
    f = await _zahlung_kennung(anfrage)
    try:
        grund = _grund(await anfrage.json())
    except ValueError:
        grund = None
    if grund is None:
        return _json({"fehler": "grund"}, 400)
    immer = await _immer(anfrage)
    if f not in {z["finom_id"] for z in await asyncio.to_thread(_offene_zahlungen, anfrage, False)}:
        raise web.HTTPNotFound()  # Regeln zählen hier nicht: auch eine von der Regel verborgene Zahlung bekommt ihren Eintrag
    jetzt = datetime.fromtimestamp(anfrage.app[ANMELDUNG].jetzt(), ZoneInfo("UTC")).isoformat(timespec="seconds")
    try:
        neu = await asyncio.to_thread(_zahlung_schreiben, anfrage, lambda s: s.kein_beleg(f, grund, jetzt, immer))
    except _Abbruch as ab:
        return _json({"fehler": ab.fehler}, ab.status)
    except ValueError as fehler:
        return _json({"fehler": str(fehler) if str(fehler) == "name-zu-lang" else "ohne-namen"}, 400)
    if not neu:
        raise web.HTTPNotFound()
    return _json({"ok": True})


async def zahlung_zurueck(anfrage: web.Request) -> web.Response:
    """POST …/zurueck: „Kein Beleg nötig“ zurücknehmen; gibt es keinen Eintrag: 404."""
    f = await _zahlung_kennung(anfrage)
    immer = await _immer(anfrage)
    try:
        weg = await asyncio.to_thread(_zahlung_schreiben, anfrage, lambda s: s.zurueck(f, immer))
    except _Abbruch as ab:
        return _json({"fehler": ab.fehler}, ab.status)
    if not weg:
        raise web.HTTPNotFound()
    return _json({"ok": True})


async def automatik_schalten(anfrage: web.Request) -> web.Response:
    """#203 POST /api/automatik/{art}/aus bzw. …/an: schaltet die Erkennung; wiederholt ebenfalls 200, unbekannt: 404."""
    art, stand = anfrage.match_info["art"], anfrage.match_info["stand"]
    if anfrage.app[KONFIG] is None or art not in zuordnung.AUTOMATIK or stand not in ("an", "aus"):
        raise web.HTTPNotFound()
    if anfrage.app[ANMELDUNG].e.nur_lesen:
        raise web.HTTPForbidden(text=json.dumps({"fehler": "nur-lesen"}), content_type="application/json")
    jetzt = datetime.fromtimestamp(anfrage.app[ANMELDUNG].jetzt(), ZoneInfo("UTC")).isoformat(timespec="seconds")
    try:
        ok = await asyncio.to_thread(_zahlung_schreiben, anfrage, lambda s: s.automatik(art, stand == "an", jetzt))
    except _Abbruch as ab:
        return _json({"fehler": ab.fehler}, ab.status)
    if not ok:
        raise web.HTTPNotFound()
    return _json({"ok": True})


_REGEL_SCHLUESSEL = re.compile(r"[^\s/\x00-\x1f]{1,%d}" % (zuordnung.REGEL_SCHLUESSEL_MAX + len(zuordnung.ZWECK) + zuordnung.ZWECK_MAX))  # Schlüssel kommt aus normiert(); ob es ihn gibt, zeigt das Löschen


async def regel_aufheben(anfrage: web.Request) -> web.Response:
    """#155 POST /api/regeln/{schluessel}/aufheben: löscht die Regel, Einzeleinträge bleiben; unbekannt: 404."""
    schluessel = anfrage.match_info["schluessel"]
    if anfrage.app[KONFIG] is None or not _REGEL_SCHLUESSEL.fullmatch(schluessel):
        raise web.HTTPNotFound()
    if anfrage.app[ANMELDUNG].e.nur_lesen:
        raise web.HTTPForbidden(text=json.dumps({"fehler": "nur-lesen"}), content_type="application/json")
    try:
        weg = await asyncio.to_thread(_zahlung_schreiben, anfrage, lambda s: s.regel_aufheben(schluessel))
    except _Abbruch as ab:
        return _json({"fehler": ab.fehler}, ab.status)
    if not weg:
        raise web.HTTPNotFound()
    return _json({"ok": True})


# #158: nur ganze Adressen, nichts, was die Gmail-Suche `from:(…)` verändern könnte (Leerzeichen, Klammern, Komma …)
_ADRESSE = zahlungshinweis.ADRESSE  # #205: dasselbe Muster liest die Regel aus dem Hinweis
ADRESSE_MAX = zahlungshinweis.ADRESSE_MAX
_QUELLE_AKTIONEN = {"hinzu": "hinzu", "entfernen": "aus"}


def _quellangabe(daten) -> tuple[str, str]:
    """(adresse, art) aus dem Körper, Adresse getrimmt und klein; ungültig: _Abbruch(400, „adresse“ | „aktion“)."""
    daten = daten if isinstance(daten, dict) else {}
    adresse = daten.get("adresse").strip().lower() if isinstance(daten.get("adresse"), str) else ""
    if len(adresse) > ADRESSE_MAX or not _ADRESSE.fullmatch(adresse):
        raise _Abbruch(400, "adresse")
    aktion = daten.get("aktion")
    if not isinstance(aktion, str) or aktion not in _QUELLE_AKTIONEN:
        raise _Abbruch(400, "aktion")
    return adresse, _QUELLE_AKTIONEN[aktion]


async def zahlung_quelle(anfrage: web.Request) -> web.Response:
    """#158 POST …/quelle: Adresse zur Belegquelle der Gegenpartei hinzufügen oder entfernen; Schlüssel und Name kommen
    aus der offenen Zahlung, nie aus dem Körper. Antwort: der neue Stand `{quellen: […]}`."""
    f = await _zahlung_kennung(anfrage)
    try:
        daten = await anfrage.json()
    except ValueError:
        daten = None
    try:
        adresse, art = _quellangabe(daten)
        z = next((z for z in await asyncio.to_thread(_offene_zahlungen, anfrage) if z["finom_id"] == f), None)
        if z is None:
            raise web.HTTPNotFound()
        if not nachsuche.mit_namen(name := z.get("gegenpartei") or ""):
            raise _Abbruch(400, "ohne-namen")
        jetzt = datetime.fromtimestamp(anfrage.app[ANMELDUNG].jetzt(), ZoneInfo("UTC")).isoformat(timespec="seconds")

        def aendern(s: zuordnung.Speicher) -> bool:
            nachsuche.quelle_aendern(s.pfad, name=name, adresse=adresse, art=art, jetzt=jetzt)
            return True
        if not await asyncio.to_thread(_zahlung_schreiben, anfrage, aendern):
            raise web.HTTPNotFound()
    except _Abbruch as ab:
        return _json({"fehler": ab.fehler}, ab.status)
    except ValueError:
        return _json({"fehler": "zu-viele"}, 400)
    wirksam = await asyncio.to_thread(_wirksam, anfrage.app[KONFIG])
    return _json({"quellen": nachsuche.als_liste(wirksam, name)})


def _hinweis_stand(k, f: str) -> dict:
    eintraege = zahlungshinweis.lies(_bewegungen(k)).get(f, [])
    return {"stand": zahlungshinweis.stand(eintraege, k.hinweis_versuche), "verlauf": _verlauf(eintraege)}


async def _offene_zahlung(anfrage: web.Request, f: str) -> dict:
    z = next((z for z in await asyncio.to_thread(_offene_zahlungen, anfrage) if z["finom_id"] == f), None)
    if z is None:
        raise web.HTTPNotFound()
    return z


async def _hinweistext(anfrage: web.Request) -> str | None:
    """Der getrimmte Text aus dem Körper, sonst None (400 „text“)."""
    try:
        daten = await anfrage.json()
    except ValueError:
        daten = None
    text = daten.get("text") if isinstance(daten, dict) else None
    text = text.strip() if isinstance(text, str) else ""
    return text if 1 <= len(text) <= zahlungshinweis.TEXT_MAX and _speicherbar(text) else None


async def zahlung_hinweis(anfrage: web.Request) -> web.Response:
    """#205 POST …/hinweis {"text": …}: speichert den Hinweis und, wenn die Regel trifft, den Vorschlag; führt nichts aus.
    #361: Einzige Ausnahme ist der ausdrücklich geforderte Eigenbeleg, er wird sofort erstellt (ADR-0040)."""
    f = await _zahlung_kennung(anfrage)
    if (text := await _hinweistext(anfrage)) is None:
        return _json({"fehler": "text"}, 400)
    z = await _offene_zahlung(anfrage, f)
    deutung = await asyncio.to_thread(_zahlung_deuten, anfrage.app[KONFIG], z, text)
    if isinstance(deutung, eigenbeleg.Auftrag):
        return await _hinweis_speichern(anfrage, f, text, None, lambda jetzt: _eigenbeleg_ablegen(anfrage, z, deutung, jetzt))
    return await _hinweis_speichern(anfrage, f, text, deutung)


async def zahlung_eigenbeleg(anfrage: web.Request) -> web.Response:
    """#365 POST …/eigenbeleg {"anlass": …, "empfaenger": …}: der Knopf „Eigenbeleg erstellen“ an einer Ausgabe ohne Beleg.
    Derselbe Ablauf wie der geforderte Eigenbeleg aus dem Hinweis (#361, ADR-0040): Der Anlass wird als Hinweis gespeichert
    und der Beleg sofort abgelegt; das Fenster mit der Bestätigung liegt in der App. Fehlt der Empfänger, nennt ihn die App."""
    f = await _zahlung_kennung(anfrage)
    try:
        daten = await anfrage.json()
    except ValueError:
        daten = None
    wert = lambda n: " ".join(daten[n].split()) if isinstance(daten, dict) and isinstance(daten.get(n), str) else ""  # noqa: E731
    anlass, genannt = wert("anlass"), wert("empfaenger")
    if not 1 <= len(anlass) <= zahlungshinweis.TEXT_MAX or not _speicherbar(anlass):
        return _json({"fehler": "text"}, 400)
    z = await _offene_zahlung(anfrage, f)
    if z["betrag"] >= 0:  # nur Ausgaben (ADR-0040)
        return _json({"fehler": "ausgabe"}, 400)
    empfaenger = pdf.lesbar(genannt or z.get("gegenpartei") or "")
    if empfaenger is None or (genannt and len(genannt) > 200):
        return _json({"fehler": "schrift"}, 400)
    if not empfaenger:
        return _json({"fehler": "empfaenger"}, 400)
    if (gegenstand := pdf.lesbar(anlass)) is None:
        return _json({"fehler": "schrift"}, 400)
    if not gegenstand:
        return _json({"fehler": "text"}, 400)
    auftrag = eigenbeleg.Auftrag(empfaenger, gegenstand, anlass, True)
    return await _hinweis_speichern(anfrage, f, anlass, None, lambda jetzt: _eigenbeleg_ablegen(anfrage, z, auftrag, jetzt))


def _zahlung_deuten(k, z: dict, text: str) -> eigenbeleg.Auftrag | dict | None:
    """#361: Bei Ausgaben zuerst der Eigenbeleg: gefordert der Auftrag, es fehlt eine Angabe die Rückfrage, sonst der
    Vorschlag. Danach die Regel aus #205."""
    if z["betrag"] < 0:
        auftrag = eigenbeleg.deute(text, z.get("gegenpartei"), zahlungshinweis.lies(_bewegungen(k)).get(z["finom_id"], []))
        if isinstance(auftrag, str):
            return {"art": "rueckfrage", "begruendung": auftrag, "aktion": None}
        if auftrag is not None:
            return auftrag if auftrag.verlangt else {
                "aktion": {"aktion": "eigenbeleg", "empfaenger": auftrag.empfaenger, "gegenstand": auftrag.gegenstand},
                "begruendung": eigenbeleg.T["vorschlag"].format(empfaenger=auftrag.empfaenger, gegenstand=auftrag.gegenstand)}
    return zahlungshinweis.deute(text, z.get("gegenpartei"))


def _eigenbeleg_vorhanden(k, f: str) -> tuple[bytes, str] | None:
    """#361: (Bytes, Dateiname) des Eigenbelegs, der für die Zahlung `f` schon im Archiv liegt, aber an keiner hängt: Beim
    letzten Versuch scheiterte nach der Ablage das Speichern. Als falsch gelöste (#375) zählen nicht."""
    da = [e for e in manifest.lese_index(k.index_pfad) if e.quelle == "eigenbeleg" and e.quell_info.get("finom_id") == f]
    if not da:
        return None
    s = zuordnung.Speicher(_bewegungen(k))
    geloest = set(zuordnung.lies_kein_beleg(s.pfad)) | {sha for _, sha in s.gesperrt()}
    frei = next((e for e in reversed(da) if e.sha256 not in geloest and not s.vergeben(e.sha256)), None)
    return frei and (archiv.oeffne(k).lese(archiv.dokument_schluessel(frei.sha256)), frei.dateiname)


def _eigenbeleg_ablegen(anfrage: web.Request, z: dict, auftrag: eigenbeleg.Auftrag, jetzt: str) -> None:
    """#361: PDF bauen, ins Archiv legen und der Zahlung zuordnen, wie beim Nachreichen in der Sperre des Laufs.
    Liegt vom letzten Versuch schon einer da, gilt dieser, damit nie zwei zur selben Zahlung im Archiv liegen."""
    k = anfrage.app[KONFIG]
    ersteller = ", ".join(t for t in (k.datev.firma, anfrage.app[ANMELDUNG].e.adresse) if t)
    heute = datetime.fromisoformat(jetzt).astimezone(_BERLIN).date().isoformat()
    daten = eigenbeleg.dokument(auftrag, z, heute, ersteller)
    try:
        with _sperre(k):
            try:
                da = _eigenbeleg_vorhanden(k, z["finom_id"])
            except Exception as ex:  # nie blind einen zweiten ablegen
                raise _Abbruch(503, "archiv") from ex
            daten, name = da or (daten, eigenbeleg.dateiname(z, auftrag.empfaenger))
            _zuordnen_und_ablegen(anfrage, z["finom_id"], abs(z["betrag"]), daten, name, jetzt, "eigenbeleg", regel="eigenbeleg")
    except _Abbruch as ab:  # „vergeben“ heißt hier immer: die Zahlung ist inzwischen erledigt; die App lädt dann neu
        raise _Abbruch(409, "zahlung") if ab.fehler == "vergeben" else ab


async def _hinweis_speichern(anfrage: web.Request, f: str, text: str, deutung: dict | None, vorher=None) -> web.Response:
    """Hinweis und Vorschlag unter dem Schlüssel `f` (Zahlung oder #207: Anhang); Antwort {stand, verlauf}.
    #216: nie zwischen Ausführen und Speichern einer Entscheidung. #361: `vorher(jetzt)` legt den Eigenbeleg ab; scheitert
    das, wird auch der Hinweis nicht gespeichert, sonst trägt die Antwort `eigenbeleg`, auch wenn danach nur der Hinweis scheitert."""
    try:
        async with anfrage.app[HINWEIS]["entscheiden"]:
            jetzt = datetime.fromtimestamp(anfrage.app[ANMELDUNG].jetzt(), ZoneInfo("UTC")).isoformat(timespec="seconds")
            if vorher is not None:
                await asyncio.to_thread(vorher, jetzt)
            try:
                if not await asyncio.to_thread(_zahlung_schreiben, anfrage,
                                               lambda s: zahlungshinweis.speichere(s.pfad, f, text, deutung, jetzt) or True):
                    raise _Abbruch(503, "datenbank")  # es gibt noch keine Bankdatenbank, und hier wird keine angelegt
            except _Abbruch as ab:
                if vorher is None:
                    raise
                log.error("Hinweis zum Eigenbeleg nicht gespeichert (%s), der Beleg liegt im Archiv", ab.fehler)
    except _Abbruch as ab:
        return _json({"fehler": ab.fehler}, ab.status)
    # #319: den Stand lesen, bevor die Hintergrundarbeit geweckt wird, sonst zeigt die Antwort schon ihren Vorschlag
    stand = await asyncio.to_thread(_hinweis_stand, anfrage.app[KONFIG], f)
    if (wecken := anfrage.app[HINWEIS]["wecken"]) is not None:
        wecken.set()  # #206: die Hintergrundarbeit sieht sofort nach
    return _json({**stand, "eigenbeleg": True} if vorher is not None else stand)


def _ausfuehren(anfrage: web.Request, z: dict, aktion: dict, jetzt: str) -> None:
    """#205: die Aktion eines Vorschlags über dieselben Wege wie die Knöpfe „Kein Beleg nötig“ und „Belegquelle“;
    #206: „zuordnen“ wie der Knopf „Zuordnen“."""
    f, name = z["finom_id"], z.get("gegenpartei") or ""
    if aktion["aktion"] == "zuordnen":
        _zuordnen(anfrage, z, aktion["sha256"], jetzt, aktion)
        return
    if aktion["aktion"] == "kein-beleg":
        grund = _grund({"grund": aktion["grund"]})
        if not _zahlung_schreiben(anfrage, lambda s: s.kein_beleg(f, grund, jetzt, aktion["immer"], aktion.get("zweck"))):
            raise web.HTTPNotFound()
        return
    if aktion["aktion"] == "eigenbeleg":  # #361: der Wortlaut des Betreibers kommt aus dem Verlauf
        wortlaut = eigenbeleg.wortlaut(zahlungshinweis.lies(_bewegungen(anfrage.app[KONFIG])).get(f, []))
        _eigenbeleg_ablegen(anfrage, z, eigenbeleg.Auftrag(aktion["empfaenger"], aktion["gegenstand"], wortlaut, False), jetzt)
        return
    if not nachsuche.mit_namen(name):
        raise _Abbruch(400, "ohne-namen")
    adressen = aktion.get("adressen") or [aktion["adresse"]]  # #247: mehrere Adressen; ein alter Vorschlag hat `adresse`
    _zahlung_schreiben(anfrage, lambda s: nachsuche.quelle_aendern(s.pfad, name=name, adressen=adressen, art="hinzu",
                                                                     jetzt=jetzt) or True)  # alle in einer Transaktion


async def zahlung_hinweis_entscheiden(anfrage: web.Request) -> web.Response:
    """#205 POST …/hinweis/{nr}/uebernehmen | verwerfen zu einer offenen Zahlung."""
    f = await _zahlung_kennung(anfrage)
    z = await _offene_zahlung(anfrage, f)
    return await _vorschlag_entscheiden(anfrage, f, lambda aktion, jetzt: _ausfuehren(anfrage, z, aktion, jetzt))


_OHNE_BANKDATENBANK = ("archivieren", "weglassen")  # #216: diese Aktionen schreiben nicht in bewegungen.sqlite


def _entscheidung_ausfuehren(anfrage: web.Request, f: str, nr: int, weg: str, aktion: dict, jetzt: str, ausfuehren) -> None:
    """Im Thread: beim Übernehmen erst ausführen, dann die Entscheidung speichern; nicht mehr offen: 409. #216: Schreibt
    die Aktion nicht in die Bankdatenbank, läuft sie in deren Schreibsperre; ist die belegt, wird nichts ausgeführt."""
    def in_der_sperre(s: zuordnung.Speicher) -> bool:
        with zahlungshinweis.entscheidung(s.pfad, f, nr, "uebernommen", jetzt) as offen:
            if offen:
                ausfuehren(aktion, jetzt)
        return offen

    if weg == "uebernehmen" and aktion["aktion"] in _OHNE_BANKDATENBANK:
        gespeichert = _zahlung_schreiben(anfrage, in_der_sperre)
    else:
        if weg == "uebernehmen":
            ausfuehren(aktion, jetzt)
        text = "uebernommen" if weg == "uebernehmen" else "verworfen"
        abgelegt = weg == "uebernehmen" and aktion["aktion"] == "eigenbeleg"
        try:
            gespeichert = _zahlung_schreiben(anfrage, lambda s: zahlungshinweis.entscheide(s.pfad, f, nr, text, jetzt))
        except _Abbruch:
            if not abgelegt:
                raise
            gespeichert = False
        if abgelegt and not gespeichert:  # #361: der Beleg liegt unveränderbar im Archiv, die Zahlung ist erledigt
            log.error("Entscheidung zum Eigenbeleg nicht gespeichert, der Beleg liegt im Archiv")
            return
    if not gespeichert:
        raise _Abbruch(409, "nicht-offen")


async def _vorschlag_entscheiden(anfrage: web.Request, f: str, ausfuehren) -> web.Response:
    """Nur der offene Vorschlag (jüngster Eintrag) unter dem Schlüssel `f`, sonst 409 „nicht-offen“; unbekannte nr 404.
    Übernehmen führt erst aus (`ausfuehren(aktion, jetzt)`, im Thread), dann wird die Entscheidung gespeichert.
    #216: Prüfen, Ausführen und Speichern laufen je Dienst nur für eine Entscheidung zur Zeit."""
    nr, weg, k = int(anfrage.match_info["nr"]), anfrage.match_info["weg"], anfrage.app[KONFIG]
    try:
        async with anfrage.app[HINWEIS]["entscheiden"]:
            jetzt = datetime.fromtimestamp(anfrage.app[ANMELDUNG].jetzt(), ZoneInfo("UTC")).isoformat(timespec="seconds")
            if (gefunden := await asyncio.to_thread(zahlungshinweis.vorschlag, _bewegungen(k), f, nr)) is None:
                raise web.HTTPNotFound()
            if not gefunden[1]:
                raise _Abbruch(409, "nicht-offen")
            await asyncio.to_thread(_entscheidung_ausfuehren, anfrage, f, nr, weg, gefunden[0], jetzt, ausfuehren)
    except _Abbruch as ab:
        return _json({"fehler": ab.fehler, **ab.mehr}, ab.status)
    except ValueError as fehler:
        return _json({"fehler": str(fehler) if str(fehler) in ("name-zu-lang", "zu-viele") else "ohne-namen"}, 400)
    except (sqlite3.Error, OSError):
        return _json({"fehler": "datenbank"}, 503)
    return _json(await asyncio.to_thread(_hinweis_stand, k, f))


async def _offener_anhang(anfrage: web.Request) -> str:
    """#207: Prüfsumme eines offenen Anhangs aus dem Pfad, sonst 404; Merkliste unlesbar: _Abbruch."""
    k, h = _kennung(anfrage)
    if h not in vorlage.mit_stand(await asyncio.to_thread(_merkliste, k), vorlage.OFFEN):
        raise web.HTTPNotFound()
    return h


async def aufgabe_hinweis(anfrage: web.Request) -> web.Response:
    """#207 POST /api/aufgaben/{sha256}/hinweis {"text": …}: wie `zahlung_hinweis`, zu einem offenen Anhang."""
    _kennung(anfrage)
    if anfrage.app[ANMELDUNG].e.nur_lesen:
        return _json({"fehler": "nur-lesen"}, 403)
    if (text := await _hinweistext(anfrage)) is None:
        return _json({"fehler": "text"}, 400)
    try:
        h = await _offener_anhang(anfrage)
    except _Abbruch as ab:
        return _json({"fehler": ab.fehler}, ab.status)
    deutung = anhanghinweis.regel(text, await asyncio.to_thread(_offene_zahlungen, anfrage))
    return await _hinweis_speichern(anfrage, anhanghinweis.schluessel(h), text, deutung)


def _anhang_ausfuehren(anfrage: web.Request, h: str, aktion: dict, jetzt: str) -> None:
    """#207: die Aktion eines Vorschlags über dieselben Wege wie die Knöpfe; die Zahlung zu „zuordnen“ und „quelle“ muss
    gerade offen sein, sonst 409 „zahlung“; #472: zu „zuordnen“ mit `ersetzt` muss sie noch genau diesen Beleg tragen."""
    if aktion["aktion"] in ("archivieren", "weglassen"):
        mehr = {"grund": aktion["grund"]} if aktion["aktion"] == "weglassen" else {}
        _aendern(anfrage.app, anfrage.app[KONFIG], h, aktion["aktion"], **mehr)
        return
    if aktion.get("ersetzt"):
        zahlungen = [z for z in _belegte_zahlungen(anfrage.app[KONFIG]) if z["beleg"]["sha256"] == aktion["ersetzt"]]
    else:
        zahlungen = _offene_zahlungen(anfrage)
    z = next((z for z in zahlungen if z["finom_id"] == aktion["finom_id"]), None)
    if z is None:
        raise _Abbruch(409, "zahlung")
    _ausfuehren(anfrage, z, {**aktion, "sha256": h}, jetzt)


async def aufgabe_hinweis_entscheiden(anfrage: web.Request) -> web.Response:
    """#207 POST /api/aufgaben/{sha256}/hinweis/{nr}/uebernehmen | verwerfen zu einem offenen Anhang."""
    _kennung(anfrage)
    if anfrage.app[ANMELDUNG].e.nur_lesen:
        return _json({"fehler": "nur-lesen"}, 403)
    try:
        h = await _offener_anhang(anfrage)
    except _Abbruch as ab:
        return _json({"fehler": ab.fehler}, ab.status)
    return await _vorschlag_entscheiden(anfrage, anhanghinweis.schluessel(h),
                                        lambda aktion, jetzt: _anhang_ausfuehren(anfrage, h, aktion, jetzt))


NACHREICHEN_MAX = 20 * 1024 * 1024  # #85: höchstens 20 MB je nachgereichter Datei
_NACHREICHEN_ARTEN = ("pdf", "zugferd", "e-rechnung-xml", "bild")


def _nachreichen_dateiname(anfrage: web.Request) -> str | None:
    """Dateiname aus `X-Dateiname` (URL-kodiert, streng UTF-8), ohne Pfadanteile, höchstens 200 Zeichen, ohne Steuerzeichen
    (Unicode Cc und Cf, #113); sonst None."""
    try:
        name = unquote_to_bytes(anfrage.headers.get("X-Dateiname", "")).decode("utf-8")
    except UnicodeDecodeError:
        return None
    name = name.replace("\\", "/").rsplit("/", 1)[-1].strip()
    return name if 1 <= len(name) <= 200 and not any(unicodedata.category(z) in ("Cc", "Cf") for z in name) else None


def _nachreichen_passt(k, daten: bytes, name: str) -> bool:
    """Nur PDF, ZUGFeRD, E-Rechnung (XML) und Bilder, deren Endung in `[eingang] endungen` steht; kein Mindestmaß."""
    if not daten or erkenne(daten).format not in _NACHREICHEN_ARTEN:  # Art nur aus dem Inhalt, nicht aus dem Namen
        return False
    endung = Path(name).suffix.lower().lstrip(".")
    return endung in k.endungen


def _zuordnen_und_ablegen(anfrage: web.Request, f: str, betrag: int, daten: bytes, name: str, jetzt: str,
                         quelle: str, regel: str = "nachgereicht") -> None:
    """Zuordnen (Regel `nachgereicht`, #361 `eigenbeleg`) und in derselben Schreib-Transaktion ins Archiv (#113 F001; nur ergänzen, schon
    da gilt als Erfolg). Scheitert das Archiv, bleibt die Zahlung offen; ist die Zuordnung abgewiesen, wird nichts abgelegt.
    Nur in der Sperre des Laufs aufrufen."""
    k, h = anfrage.app[KONFIG], hashlib.sha256(daten).hexdigest()

    def ablegen():
        try:
            kern.nimm_auf(archiv.oeffne(k), daten, dateiname=name, quelle=quelle, quell_info={"finom_id": f},
                          index_pfad=k.index_pfad)
        except Exception as ex:
            raise _Abbruch(503, "archiv") from ex

    if not _zahlung_schreiben(anfrage, lambda s: s.nachreichen(f, h, betrag, jetzt, ablegen=ablegen, regel=regel)):
        raise _Abbruch(409, "vergeben")


def _nachreichen_ablegen(anfrage: web.Request, f: str, betrag: int, daten: bytes, name: str, jetzt: str) -> None:
    """In der Sperre des Laufs: zuordnen und ablegen (Quelle `nachgereicht`)."""
    with _sperre(anfrage.app[KONFIG]):
        _zuordnen_und_ablegen(anfrage, f, betrag, daten, name, jetzt, "nachgereicht")


async def zahlung_beleg(anfrage: web.Request) -> web.Response:
    """POST …/beleg (#85): Körper = die Datei roh, Name in `X-Dateiname`; nur für Zahlungen, die gerade offen sind."""
    f = await _zahlung_kennung(anfrage)
    zahlung = next((z for z in await asyncio.to_thread(_offene_zahlungen, anfrage) if z["finom_id"] == f), None)
    if zahlung is None:  # #113 F006: zuerst die Zahlung, dann Größe, Name und Art
        raise web.HTTPNotFound()
    try:
        daten = await anfrage.clone(client_max_size=NACHREICHEN_MAX + 64 * 1024).read()  # #113 F003: nur dieser Weg
    except web.HTTPRequestEntityTooLarge:
        return _json({"fehler": "gross"}, 413)
    if len(daten) > NACHREICHEN_MAX:
        return _json({"fehler": "gross"}, 413)
    name = _nachreichen_dateiname(anfrage)
    if name is None or not await asyncio.to_thread(_nachreichen_passt, anfrage.app[KONFIG], daten, name):
        return _json({"fehler": "format"}, 400)
    h = hashlib.sha256(daten).hexdigest()
    jetzt = datetime.fromtimestamp(anfrage.app[ANMELDUNG].jetzt(), ZoneInfo("UTC")).isoformat(timespec="seconds")
    try:
        if await asyncio.to_thread(_zahlung_schreiben, anfrage, lambda s: s.vergeben(h)):
            return _json({"fehler": "vergeben"}, 409)
        await asyncio.to_thread(_pruefe_abweichung, anfrage, zahlung, h, lambda: auslesen.lies(daten, name, anfrage.app[KONFIG].regeln))
        await asyncio.to_thread(_nachreichen_ablegen, anfrage, f, abs(zahlung["betrag"]), daten, name, jetzt)
    except _Abbruch as ab:
        return _json({"fehler": ab.fehler, **ab.mehr}, ab.status)
    return _json({"ok": True, "sha256": h, "dateiname": name})


def _mitbewerber(k, index: list[manifest.Eintrag], angaben: dict) -> dict:
    """#253 (F003 aus #252): Archivbelege ohne gespeicherte `beleg_angaben` aus dem Archiv lesen und auslesen wie der Lauf
    in `cmd_zuordnen`; nur lesend. Das Archiv liefert ein Dokument nicht: 503 „archiv“."""
    neu, ziel = {}, None
    try:
        for e in index:
            if e.sha256 not in angaben and e.sha256 not in neu:
                ziel = ziel or archiv.oeffne(k)
                neu[e.sha256] = auslesen.lies(ziel.lese(archiv.dokument_schluessel(e.sha256)), e.dateiname, k.regeln)
    except Exception as ex:
        raise _Abbruch(503, "archiv") from ex
    return {**angaben, **neu}


def _pruefen_urteil(k, daten: bytes, name: str, heute: str, vollstaendig: bool = False) -> dict:
    """#252: Eingaben nur lesend sammeln (Index, DATEV-Bestand, Schnappschuss der Datenbank) und urteilen; schreibt nichts.
    #253: `vollstaendig` nimmt auch Archivbelege ohne gespeicherte Angaben als Mitbewerber (`_mitbewerber`)."""
    try:
        index = manifest.lese_index(k.index_pfad)
        with belegpruefung.schnappschuss(_bewegungen(k)) as db:
            zahlungen, vergeben, angaben = belegpruefung.lies_bewegungen(db)
            offene = zuordnung.lies_offene_zahlungen(db, k.zuordnung_ab, heute) if k.zuordnung_ab else []
    except (sqlite3.Error, OSError, ValueError) as ex:
        raise _Abbruch(503, "archiv") from ex
    if vollstaendig:
        angaben = _mitbewerber(k, index, angaben)
    try:
        bekannt = erkennung.bestand_zwischengespeichert(k.bestand, k.regeln) if k.bestand else erkennung.Bekannt()
    except OSError as ex:
        raise _Abbruch(503, "bestand") from ex
    hashes = {e.sha256 for e in index}
    freie = [(s, angaben[s]) for s in dict.fromkeys(e.sha256 for e in index) if s in angaben]
    return belegpruefung.urteile(daten, name, k.regeln, bekannt, hashes, angaben, zahlungen, offene, freie, vergeben)


async def _gegebene_datei(anfrage: web.Request, k) -> tuple[bytes, str]:
    """#252/#253: Körper = die Datei roh, Name in `X-Dateiname`; Größe, Name und Art wie beim Nachreichen."""
    try:
        daten = await anfrage.clone(client_max_size=NACHREICHEN_MAX + 64 * 1024).read()  # nur diese Wege
    except web.HTTPRequestEntityTooLarge:
        raise _Abbruch(413, "gross") from None
    if len(daten) > NACHREICHEN_MAX:
        raise _Abbruch(413, "gross")
    name = _nachreichen_dateiname(anfrage)
    if name is None or not await asyncio.to_thread(_nachreichen_passt, k, daten, name):
        raise _Abbruch(400, "format")
    return daten, name


async def beleg_pruefen(anfrage: web.Request) -> web.Response:
    """POST /api/beleg/pruefen (#252): Körper = die Datei roh, Name in `X-Dateiname`; nur das Urteil, nichts wird
    geschrieben. Ohne Lauf-Sperre und auch in der Abnahme-Instanz (`nur_lesen`) erlaubt."""
    k = anfrage.app[KONFIG]
    if k is None:
        return _json({"fehler": "archiv"}, 503)
    try:
        daten, name = await _gegebene_datei(anfrage, k)
    except _Abbruch as ab:
        return _json({"fehler": ab.fehler}, ab.status)
    heute = datetime.fromtimestamp(anfrage.app[ANMELDUNG].jetzt(), _BERLIN).date().isoformat()
    try:
        urteil = await asyncio.to_thread(_pruefen_urteil, k, daten, name, heute)
    except _Abbruch as ab:
        return _json({"fehler": ab.fehler}, ab.status)
    return _json({**urteil, "dateiname": name})


def _ablegen(anfrage: web.Request, daten: bytes, name: str, soll: tuple[str, str | None], heute: str,
             jetzt: str) -> tuple[dict, bool]:
    """#253, in der Sperre des Laufs: neu urteilen (vollständige Mitbewerber); weicht das Urteil von der Bestätigung `soll`
    (Urteil, Zahlung) ab, wird nichts geschrieben: (Urteil, False). Sonst `zahlung` zuordnen und ablegen (Quelle
    `hochgeladen`) bzw. `ohne_zahlung` als offenen Anhang merken: (Urteil, True)."""
    k = anfrage.app[KONFIG]
    with _sperre(k):
        urteil = _pruefen_urteil(k, daten, name, heute, vollstaendig=True)
        if (urteil["urteil"], urteil.get("finom_id")) != soll:
            return urteil, False
        zustand, h = _merkliste(k), urteil["sha256"]
        if soll[0] == "zahlung":
            _zuordnen_und_ablegen(anfrage, soll[1], abs(urteil["zahlung"]["betrag"]), daten, name, jetzt, "hochgeladen")
            if vorlage.liste(zustand).get(h, {}).get("teil_id") == vorlage.HOCHGELADEN:  # F001: nach Erfolg wie archiviert
                del vorlage.liste(zustand)[h]
                kern.speichere_zustand(k.zustand_pfad, zustand)
                with contextlib.suppress(OSError):  # nur die Kopie außerhalb des Archivs
                    (vorlage.hochgeladen_ordner(k.zustand_pfad) / h).unlink(missing_ok=True)
            return urteil, True
        try:
            vorlage.merke_hochgeladen(zustand, vorlage.hochgeladen_ordner(k.zustand_pfad), daten, name, urteil["grund"],
                                      heute, k.regeln)
            kern.speichere_zustand(k.zustand_pfad, zustand)
        except OSError as ex:
            raise _Abbruch(503, "merkliste") from ex
    return urteil, True


def _bestaetigung(anfrage: web.Request) -> tuple[str, str | None] | None:
    """#253: (`X-Urteil`, bei `zahlung` die `X-Zahlung`); fehlt etwas oder ist das Urteil keins zum Ablegen: None."""
    urteil, zahlung = anfrage.headers.get("X-Urteil", ""), anfrage.headers.get("X-Zahlung", "")
    if urteil == "ohne_zahlung":
        return urteil, None
    return (urteil, zahlung) if urteil == "zahlung" and 1 <= len(zahlung) <= 200 else None


async def beleg_ablegen(anfrage: web.Request) -> web.Response:
    """POST /api/beleg/ablegen (#253): dieselbe Datei wie bei `pruefen`, dazu die Bestätigung `X-Urteil` (`zahlung` mit
    `X-Zahlung` oder `ohne_zahlung`). Der Server urteilt in der Sperre neu und schreibt nur, wenn es dasselbe Urteil ist."""
    k = anfrage.app[KONFIG]
    if anfrage.app[ANMELDUNG].e.nur_lesen:  # Abnahme-Instanz (#62)
        return _json({"fehler": "nur-lesen"}, 403)
    if k is None:
        return _json({"fehler": "archiv"}, 503)
    jetzt = anfrage.app[ANMELDUNG].jetzt()
    heute = datetime.fromtimestamp(jetzt, _BERLIN).date().isoformat()
    try:
        daten, name = await _gegebene_datei(anfrage, k)
        if (soll := _bestaetigung(anfrage)) is None:
            raise _Abbruch(400, "urteil")
        utc = datetime.fromtimestamp(jetzt, ZoneInfo("UTC")).isoformat(timespec="seconds")
        urteil, ok = await asyncio.to_thread(_ablegen, anfrage, daten, name, soll, heute, utc)
    except _Abbruch as ab:
        return _json({"fehler": ab.fehler}, ab.status)
    if not ok:
        return _json({"fehler": "geaendert", "urteil": {**urteil, "dateiname": name}}, 409)
    return _json({"ok": True, "urteil": urteil["urteil"], "sha256": urteil["sha256"], "dateiname": name,
                  **({"finom_id": urteil["finom_id"]} if soll[0] == "zahlung" else {})})


def _zuordnen(anfrage: web.Request, z: dict, h: str, jetzt: str, hinweis: dict | None = None) -> tuple[str, bool, str]:
    """#167, in der Sperre des Laufs: ein offener Anhang (oder eine Mail) kommt beim Zuordnen unverändert ins Archiv
    (in derselben Schreib-Transaktion, Merkliste erst nach dem Commit gespeichert); ein archivierter Beleg ohne Zahlung
    bekommt nur die Zeile; #198: ein DATEV-Fund wird nur in `datev_deckung` bestätigt. Gibt (Dateiname, DATEV) zurück.
    #247: Mit der Aktion `hinweis` eines Hinweis-Vorschlags auch ein weggelassener Anhang (wie ein offener) und eine
    Mail aus dem Postfach (`mail_id`, die Prüfsumme muss stimmen). #249: Gibt dazu die zugeordnete Prüfsumme zurück; bei
    einem Link-Fall die der Rechnung aus dem Link (Abruf vor der Schreib-Transaktion). #492: vorher `_pruefe_abweichung`."""
    app, k, f, betrag = anfrage.app, anfrage.app[KONFIG], z["finom_id"], abs(z["betrag"])
    hinweis, ziel = hinweis or {}, h
    with _sperre(k):
        zustand = _merkliste(k)
        eintrag = vorlage.mit_stand(zustand, vorlage.OFFEN).get(h)
        if eintrag is None and hinweis.get("quelle") == "weggelassen":
            eintrag = vorlage.mit_stand(zustand, vorlage.WEGLASSEN).get(h)
        if eintrag is not None:
            ziel, name, ablegen, lies = _aus_der_merkliste(app, k, zustand, eintrag, h)
        elif (fund := _fund_von(k, zustand, f, h)) is not None and fund["quelle"] == "datev":
            if (pfad := recherche.bestand_datei(k, h)) is None:
                raise _Abbruch(410, "bestand")
            _pruefe_abweichung(anfrage, z, h, lambda: auslesen.lies(pfad.read_bytes(), pfad.name, k.regeln))
            if not _zahlung_schreiben(anfrage, lambda s: s.decke_einzeln(f, h, betrag, jetzt)):
                raise _Abbruch(409, "vergeben")
            return pfad.name, True, h
        else:
            try:
                name = next((e.dateiname for e in manifest.lese_index(k.index_pfad) if e.sha256 == h), None)
            except (OSError, ValueError) as ex:
                raise _Abbruch(503, "archiv") from ex
            if fund is None and hinweis.get("quelle") == "postfach" and hinweis.get("mail_id"):
                fund = {"mail_id": hinweis["mail_id"]}  # #247: aus der Suche vor dem Aufruf, vom Programm gespeichert
            if name is None and fund is not None:
                funde = _mit_rechnung(app, k, _hole(app, fund, h))  # #177: ein Postfach-Fund kommt aus Gmail ins Archiv
                ziel, name, ablegen = kern.sha256(funde[0].daten), funde[0].dateiname, lambda: _fund_ablegen(k, *funde)
                lies = lambda: auslesen.lies(funde[0].daten, name, k.regeln)  # noqa: E731
            elif name is None or _zahlung_schreiben(anfrage, lambda s: h in {x[1] for x in s.gedeckte()}):
                raise web.HTTPNotFound()  # #167: ein durch DATEV gedeckter Beleg ist kein Kandidat
            else:
                ablegen, lies = None, lambda: _archiv_angaben(k, h, name)
        _pruefe_abweichung(anfrage, z, h, lies)
        if not _zahlung_schreiben(anfrage, lambda s: s.nachreichen(f, ziel, betrag, jetzt, ablegen=ablegen, regel="manuell",
                                                                    ersetzt=hinweis.get("ersetzt"))):  # #472
            raise _Abbruch(409, "vergeben")
        if eintrag is not None:
            kern.speichere_zustand(k.zustand_pfad, zustand)
    return name, False, ziel


async def zahlung_zuordnen(anfrage: web.Request) -> web.Response:
    """POST …/zuordnen (#167): Körper {"sha256": …}; nur für Zahlungen, die gerade offen sind oder nur einen Eigenbeleg
    tragen (#383). #492: Trägt sie einen nicht gebuchten Beleg, nennt `ersetzt` ihn, sonst 404: Eine veraltete Seite ersetzt
    nichts, was sie nicht zeigt."""
    f = await _zahlung_kennung(anfrage)
    try:
        daten = await anfrage.json()
    except ValueError:
        daten = None
    h = daten.get("sha256") if isinstance(daten, dict) else None
    if not isinstance(h, str) or not _KENNUNG.fullmatch(h):
        return _json({"fehler": "kennung"}, 400)
    zahlung = next((z for z in await asyncio.to_thread(_offene_zahlungen, anfrage) if z["finom_id"] == f), None) or next(
        (z for z in await asyncio.to_thread(_eigenbeleg_zahlungen, anfrage.app[KONFIG], _bis_zahlungen(anfrage))
         if z["finom_id"] == f), None) or next(  # #383: die Rechnung ersetzt den Eigenbeleg
        (z for z in await asyncio.to_thread(_ohne_buchung, anfrage) if z["finom_id"] == f), None)  # #492: den nicht gebuchten
    if zahlung is None or ("beleg" in zahlung and daten.get("ersetzt") != zahlung["beleg"]["sha256"]):
        raise web.HTTPNotFound()
    jetzt = datetime.fromtimestamp(anfrage.app[ANMELDUNG].jetzt(), ZoneInfo("UTC")).isoformat(timespec="seconds")
    try:
        name, datev, h = await asyncio.to_thread(_zuordnen, anfrage, zahlung, h, jetzt,
                                                 {"ersetzt": zahlung["beleg"]["sha256"]} if "beleg" in zahlung else None)
    except _Abbruch as ab:
        return _json({"fehler": ab.fehler, **ab.mehr}, ab.status)
    return _json({"ok": True, "sha256": h, "dateiname": name, **({"datev": True} if datev else {})})


def _hinweis_suche(app: web.Application, z: dict, eintraege: list[dict], zustand: dict, kandidaten, wirksam: dict):
    """#247: (Kandidaten, gesucht) für Claude aus Vorschlägen, Merkliste, Archiv und Postfach (`hinweis_suche`)."""
    name = z.get("gegenpartei") or ""
    quellen = [q["adresse"] for q in nachsuche.als_liste(wirksam, name)] if nachsuche.mit_namen(name) else []
    return hinweis_suche.kandidaten(z, eintraege, *kandidaten, zustand, quellen=quellen, postfach=lambda: _postfach(app),
                                    regeln=app[KONFIG].regeln, ordner=vorlage.hochgeladen_ordner(app[KONFIG].zustand_pfad),
                                    heute=datetime.fromtimestamp(app[ANMELDUNG].jetzt(), _BERLIN).date())


def _anhang_deuten(app: web.Application, h: str, eintraege: list[dict]) -> dict | None:
    """#207: das Ergebnis von Claude zu einem Anhang; Merkliste und Zahlungen frisch gelesen, nicht mehr offen: None."""
    k = app[KONFIG]
    zustand = _merkliste(k)
    if (anhang := vorlage.mit_stand(zustand, vorlage.OFFEN).get(h)) is None:
        return None
    offene = _offene_zahlungen(SimpleNamespace(app=app))
    kandidaten, gelernt = _kandidaten(k, zustand)
    kandidat = next(c for c in kandidaten if c["sha256"] == h)
    return anhanghinweis.deute(anhang, eintraege, zuordnung.zahlungsvorschlaege(kandidat, offene, gelernt), offene,
                               belegte=_belegte_zahlungen(k), modell=k.hinweis_modell, zeitgrenze=k.hinweis_zeitgrenze)


def _ticket_melden(k, ergebnis: dict) -> dict:
    """#244: Das Ticket zum Abrufweg anlegen oder ergänzen; das Ergebnis ist der Eintrag `ticket` mit der Nummer, bei einem
    Fehler (nur die Art) `fehler`."""
    anbieter = ergebnis["aktion"]["anbieter"]
    try:
        nummer, neu = abrufweg_ticket.melde(k.hinweis_ticket_repo, os.environ.get(hinweis_claude.TICKET_TOKEN, ""), anbieter)
    except (OSError, ValueError) as ex:
        log.warning("Ticket zum Abrufweg gescheitert (%s)", type(ex).__name__)  # nur die Art, nie Inhalte
        return {"art": "fehler", "text": "ticket"}
    text = texte_de.TEXTE["zahlung.hinweis.ticket" if neu else "zahlung.hinweis.ticket.vorhanden"]
    return {"art": "ticket", "text": text.format(anbieter=anbieter, nr=nummer), "aktion": {**ergebnis["aktion"], "nummer": nummer}}


def hinweis_durchgang(app: web.Application) -> None:
    """#206, im Thread: jede offene Zahlung und (#207) jeder offene Anhang auf „wartet“ einmal an Claude, älteste zuerst; das
    Ergebnis nur, wenn der Eintrag noch der jüngste ist. Belegt der Lauf die Datenbank, bleibt alles stehen (kein Fehler gezählt)."""
    k = app[KONFIG]
    if k is None or not k.hinweis_claude:
        return
    with app[HINWEIS]["sperre"]:
        try:
            pfad = _bewegungen(k)
            wartend = zahlungshinweis.wartende(pfad, k.hinweis_versuche)
            offen = {z["finom_id"]: z for z in _offene_zahlungen(SimpleNamespace(app=app))} if wartend else {}
            wartend = [(f, nr) for f, nr in wartend if f in offen or f.startswith(anhanghinweis.PRAEFIX)]
            if not wartend:
                return
            zustand = _merkliste(k)
            _vorschlaege(k, [offen[f] for f, _ in wartend if f in offen], zustand, [])
            mit_zahlung = any(f in offen for f, _ in wartend)
            kandidaten, wirksam = (_kandidaten(k, zustand), _wirksam(k)) if mit_zahlung else (None, {})
            for f, nr in wartend:
                eintraege = zahlungshinweis.lies(pfad).get(f, [])
                if f in offen:
                    ticket = bool(k.hinweis_ticket_repo and os.environ.get(hinweis_claude.TICKET_TOKEN))
                    liste, gesucht = _hinweis_suche(app, offen[f], eintraege, zustand, kandidaten, wirksam)
                    ergebnis = hinweis_claude.deute(offen[f], eintraege, liste, modell=k.hinweis_modell,
                                                    zeitgrenze=k.hinweis_zeitgrenze, ticket=ticket, gesucht=gesucht,
                                                    fruehere=zahlungshinweis.fruehere(pfad, f))  # #248
                    if ergebnis["art"] == "ticket":
                        ergebnis = _ticket_melden(k, ergebnis)
                elif (ergebnis := _anhang_deuten(app, f.removeprefix(anhanghinweis.PRAEFIX), eintraege)) is None:
                    continue
                jetzt = datetime.fromtimestamp(app[ANMELDUNG].jetzt(), ZoneInfo("UTC")).isoformat(timespec="seconds")
                zahlungshinweis.speichere_ergebnis(pfad, f, nr, ergebnis, jetzt)
        except (sqlite3.Error, OSError, ValueError, _Abbruch) as ex:
            log.warning("Hinweis-Durchgang angehalten (%s)", type(ex).__name__)  # nur die Art, nie Inhalte


async def _hinweis_arbeit(app: web.Application):
    """#206: Hintergrundaufgabe, solange `[hinweis] claude`: ein Durchgang beim Start, nach jedem Hinweis sofort,
    sonst alle `abstand` Sekunden. #363: nie in der Abnahme-Instanz (`nur_lesen`), sie schreibt nicht."""
    k = app[KONFIG]
    if k is None or not k.hinweis_claude or app[ANMELDUNG].e.nur_lesen:
        yield
        return
    wecken = app[HINWEIS]["wecken"] = asyncio.Event()

    async def schleife():
        while True:
            wecken.clear()
            try:
                await asyncio.to_thread(hinweis_durchgang, app)
            except Exception as ex:  # die Aufgabe läuft weiter; nur die Art ins Protokoll
                log.warning("Hinweis-Durchgang gescheitert (%s)", type(ex).__name__)
            with contextlib.suppress(asyncio.TimeoutError):
                await asyncio.wait_for(wecken.wait(), k.hinweis_abstand)

    aufgabe = asyncio.create_task(schleife())
    yield
    aufgabe.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await aufgabe


class _Abbruch(Exception):
    """Ein Weg der Aufgaben endet mit Status und Fehlerwort ({"fehler": …}); #249: `mehr` steht mit in der Antwort."""

    def __init__(self, status: int, fehler: str, **mehr):
        super().__init__(fehler)
        self.status, self.fehler, self.mehr = status, fehler, mehr


def _merkliste(k) -> dict:
    """zustand.json lesen; unlesbar oder falsch geformt: 503 „merkliste“ (#46 F003), die Datei bleibt, wie sie ist."""
    try:
        zustand = kern.lade_zustand(k.zustand_pfad)
    except (OSError, ValueError) as ex:
        raise _Abbruch(503, "merkliste") from ex
    if not isinstance(zustand, dict) or not isinstance(zustand.get("anhaenge", {}), dict):
        raise _Abbruch(503, "merkliste")
    return zustand


def _kennung(anfrage: web.Request):
    """Konfiguration und Prüfsumme aus dem Pfad; ohne Konfiguration oder bei falscher Form 404."""
    k, h = anfrage.app[KONFIG], anfrage.match_info["sha256"]
    if k is None or not _KENNUNG.fullmatch(h):
        raise web.HTTPNotFound()
    return k, h


def _postfach(app: web.Application):
    """Der Gmail-Dienst, aufgebaut beim ersten Bedarf; scheitert der Aufbau, beim nächsten Mal erneut."""
    p = app[POSTFACH]
    if p.get("dienst") is None:
        try:
            p["dienst"] = p["bauen"]()
        except Exception as ex:
            raise _Abbruch(503, "postfach") from ex
    return p["dienst"]


def _gmail_fuer(app: web.Application, mail_id: str):
    """#260: Der Gmail-Dienst nur für Gmail-Kennungen; ein gestörtes Gmail stört das Firmenpostfach nicht."""
    return None if mail_id.startswith(imap.PRAEFIX) else _postfach(app)


@contextlib.contextmanager
def _firmenpostfach(app: web.Application):
    """#260: Eigene IMAP-Verbindung je Anfrage (erst beim ersten Bedarf), am Ende der Anfrage geschlossen."""
    postfach = app[FIRMENPOSTFACH]()
    try:
        yield postfach
    finally:
        postfach.schliesse()


def _hole(app: web.Application, eintrag: dict, h: str) -> gmail.Fund:
    service = _gmail_fuer(app, eintrag["mail_id"])
    try:
        with _firmenpostfach(app) as postfach:
            fund = imap.hole_vorgemerkt(service, postfach, eintrag["mail_id"], h, eintrag.get("datum"))
    except Exception as ex:  # Postfach antwortet mit einem Fehler (außer „nicht gefunden“) oder ist nicht erreichbar
        raise _Abbruch(503, "postfach") from ex
    if fund is None:
        raise _Abbruch(410, "weg")
    return fund


def _hole_eintrag(app: web.Application, k, eintrag: dict, h: str) -> gmail.Fund:
    """#253: ein hochgeladener Eintrag aus dem Ordner (`vorlage.hole_datei`, ohne Gmail), sonst aus dem Postfach."""
    if eintrag.get("teil_id") != vorlage.HOCHGELADEN:
        return _hole(app, eintrag, h)
    fund = vorlage.hole_datei(eintrag, h, None, vorlage.hochgeladen_ordner(k.zustand_pfad))
    if fund is None:
        raise _Abbruch(410, "weg")
    return fund


async def aufgabe_datei(anfrage: web.Request) -> web.Response:
    """Der offene Anhang unverändert aus dem Postfach (#253: ein hochgeladener aus dem Ordner); archiviert nichts, ändert
    die Merkliste nicht."""
    k, h = _kennung(anfrage)
    try:
        eintrag = vorlage.mit_stand(await asyncio.to_thread(_merkliste, k), vorlage.OFFEN).get(h)
        if eintrag is None:
            raise web.HTTPNotFound()
        fund = await asyncio.to_thread(_hole_eintrag, anfrage.app, k, eintrag, h)
    except _Abbruch as ab:
        return _json({"fehler": ab.fehler}, ab.status)
    art = erkenne(fund.daten, eintrag["dateiname"])
    return web.Response(body=fund.daten, headers=_datei_koepfe(art.format, art.mime, eintrag["dateiname"]))


@contextlib.contextmanager
def _sperre(k):
    """#503: die Schreibsperre (`kern.schreibsperre`), nur im Thread. Der Lauf hält sie nur um jedes Schreiben, darum wartet
    BuHa kurz; bleibt sie belegt: 409."""
    try:
        with kern.schreibsperre(k.zustand_pfad):
            yield
    except kern.SperreBelegt:
        raise _Abbruch(409, "lauf") from None


FINOM_WARTEN = 20.0  # Sekunden, die das Verbinden mit Finom auf den Lauf wartet


@contextlib.asynccontextmanager
async def _laufsperre(k):
    """Für finom.json: kein Lauf daneben (er erneuert den Zugang). Wartet im Event-Loop, ohne ihn anzuhalten; belegt: 409."""
    pfad = k.zustand_pfad.parent / "lauf.lock"
    pfad.parent.mkdir(parents=True, exist_ok=True)
    ende = time.monotonic() + FINOM_WARTEN
    with open(pfad, "a") as f:
        while True:
            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() >= ende:
                    raise _Abbruch(409, "lauf") from None
                await asyncio.sleep(0.2)
        yield  # die Sperre endet mit dem Schließen der Datei


def _archivieren(app: web.Application, k, zustand: dict, h: str) -> None:
    """Wie `belege entscheiden --nimm`: aus Gmail oder dem Firmenpostfach (#260) holen (#253: einen hochgeladenen Eintrag
    aus dem Ordner, ohne Postfach), ins Archiv (nur ergänzen), aus der Merkliste streichen."""
    eintrag = vorlage.liste(zustand)[h]
    service = None if eintrag.get("teil_id") == vorlage.HOCHGELADEN else _gmail_fuer(app, eintrag["mail_id"])
    try:
        ziel = archiv.oeffne(k)
    except Exception as ex:
        raise _Abbruch(503, "archiv") from ex
    try:
        with _firmenpostfach(app) as postfach:
            bericht = vorlage.archiviere(zustand, h, service, ziel, k.index_pfad, postfach, app[LINKABRUF], k.regeln,
                                         vorlage.hochgeladen_ordner(k.zustand_pfad))
    except vorlage.LinkFehler as ex:  # #249: keine Rechnung hinter dem Link, nichts archiviert
        raise _Abbruch(422, "link", grund=ex.grund) from ex
    except vorlage.ArchivFehler as ex:
        raise _Abbruch(503, "archiv") from ex
    except Exception as ex:
        raise _Abbruch(503, "postfach") from ex
    if bericht is None:
        raise _Abbruch(410, "weg")


# Weg -> (nötiger Stand, Änderung an der Merkliste)
_WEGE = {
    "archivieren": (vorlage.OFFEN, _archivieren),
    "weglassen": (vorlage.OFFEN, lambda app, k, zustand, h, grund=None: vorlage.lasse_weg(zustand, h, grund)),
    "zurueck": (vorlage.WEGLASSEN, lambda app, k, zustand, h: vorlage.zurueck(zustand, h)),
}


def _aendern(app: web.Application, k, h: str, weg: str, **mehr) -> None:
    """In der Sperre: zustand.json frisch lesen, prüfen, ändern (#207: `grund` beim Weglassen), speichern."""
    stand, aenderung = _WEGE[weg]
    with _sperre(k):
        zustand = _merkliste(k)
        if vorlage.liste(zustand).get(h, {}).get("stand") != stand:
            raise web.HTTPNotFound()
        aenderung(app, k, zustand, h, **mehr)
        kern.speichere_zustand(k.zustand_pfad, zustand)


def _entscheiden_fuer_claude(app: web.Application, k):
    """Der Weg der Knöpfe für die Schreibwerkzeuge des Konnektors (#17); Fehlerwort wie in der Web-App -> konnektor.Fehler."""
    def entscheiden(h: str, weg: str) -> None:
        try:
            _aendern(app, k, h, weg)
        except _Abbruch as ab:
            raise konnektor.Fehler(ab.fehler, **ab.mehr) from ab
        except web.HTTPNotFound:  # zwischen Finden und Sperre entschieden (Web-App oder anderes Gespräch)
            raise konnektor.Fehler("stand") from None
    return entscheiden


async def aufgabe_entscheiden(anfrage: web.Request) -> web.Response:
    """POST …/archivieren, …/weglassen, …/zurueck."""
    k, h = _kennung(anfrage)
    if anfrage.app[ANMELDUNG].e.nur_lesen:  # Abnahme-Instanz (#62): keine Sperre, kein Postfach, kein Archiv
        return _json({"fehler": "nur-lesen"}, 403)
    try:
        await asyncio.to_thread(_aendern, anfrage.app, k, h, anfrage.match_info["weg"])
    except _Abbruch as ab:
        return _json({"fehler": ab.fehler, **ab.mehr}, ab.status)
    return _json({"ok": True})


async def _finom(anfrage: web.Request, schritt, art: str, gescheitert):
    """Verbinden und Rücksprung: in der Sperre; ohne Konfiguration 503, Finom gescheitert: Warnzeile und `gescheitert()`."""
    if (k := anfrage.app[KONFIG]) is None:
        return None, _json({"fehler": "archiv"}, 503)
    zurueck = anfrage.app[ANMELDUNG].e.basis + RUECKRUF_PFAD
    try:
        async with _laufsperre(k):
            return await schritt(k.zustand_pfad.parent / "finom.json", zurueck, anfrage.app[ANMELDUNG].jetzt()), None
    except _Abbruch as ab:
        return None, _json({"fehler": ab.fehler}, ab.status)
    except Exception as ex:  # Netz oder unerwartete Antwort; Text ohne Schlüssel (finom.py), keine Einzelheiten nach außen
        log.warning("%s abgelehnt: art=%s %s: %s", anfrage.path.replace("/api/finom/", "finom-"), art, type(ex).__name__, ex)
        return None, gescheitert()


async def finom_verbinden(anfrage: web.Request) -> web.Response:
    """Einmalig: BuHa bei Finom registrieren und zur Anmeldung bei Finom weiterleiten."""
    ort, fehler = await _finom(anfrage, finom.verbinden_url, "verbinden", lambda: _json({"fehler": "finom"}, 503))
    return fehler or web.Response(status=302, headers={"Location": ort, **_NO_STORE})


def _finom_seite(schluessel: str, status: int) -> web.Response:
    return _zustimmung_html(f'<p class="z-karte">{escape(texte_de.FINOM[schluessel])}</p>', status)


async def finom_rueckruf(anfrage: web.Request) -> web.Response:
    """Rücksprung von Finom: Code gegen Schlüssel tauschen (state geprüft); Ablehnung mit Grund ohne Werte ins Protokoll."""
    q = anfrage.query

    async def schritt(pfad, zurueck, jetzt):
        return "finom-fehler" if "error" in q else await finom.rueckruf(pfad, zurueck, q.get("code", ""), q.get("state", ""), jetzt)

    grund, fehler = await _finom(anfrage, schritt, "tausch", lambda: _finom_seite("finom.fehler", 503))
    if fehler or grund is None:
        return fehler or _finom_seite("finom.verbunden", 200)
    wort = q.get("error")
    felder = ",".join(sorted({n if _WORT.fullmatch(n) else "?" for n in q}))
    log.warning("finom-rueckruf abgelehnt: art=%s%s felder=%s", grund,
                "" if wort is None else " fehler=" + (wort if _WORT.fullmatch(wort) else "?"), felder)
    return _finom_seite("finom.abgelehnt" if wort == "access_denied" else "finom.fehler", 400)


def _index(anfrage: web.Request) -> list[manifest.Eintrag] | None:
    k = anfrage.app[KONFIG]
    return None if k is None else manifest.lese_index(k.index_pfad)


def _beleg(e: manifest.Eintrag) -> dict:
    return {"sha256": e.sha256, "eingegangen": e.empfangen_am, "archiviert": e.aufgenommen_am, "quelle": e.quelle,
            "von": e.quell_info.get("von"), "betreff": e.quell_info.get("betreff"), "dateiname": e.dateiname,
            "groesse": e.groesse, "format": e.format}


async def belege(anfrage: web.Request) -> web.Response:
    """Alle archivierten Belege aus dem lokalen Index, neueste zuerst; nur die festgelegten Felder."""
    if (eintraege := _index(anfrage)) is None:
        return _json({"fehler": "archiv"}, 503)
    eintraege.sort(key=lambda e: (e.empfangen_am or e.aufgenommen_am, e.sha256), reverse=True)
    try:  # #5: teilweise bezahlte Belege; bei jedem Abruf neu gelesen, eine unlesbare Datenbank lässt das Feld weg
        teile = zuordnung.lies_teilzahlungen(_bewegungen(anfrage.app[KONFIG]))
    except (sqlite3.Error, OSError):
        teile = {}
    try:  # #377: als „kein Beleg“ markierte Belege tragen den Zeitpunkt; #383: ersetzte Eigenbelege `ersetzt` statt dessen
        markiert = zuordnung.lies_kein_beleg(_bewegungen(anfrage.app[KONFIG]))
        ersetzt = zuordnung.lies_ersetzt(_bewegungen(anfrage.app[KONFIG]))
    except (sqlite3.Error, OSError):
        markiert, ersetzt = {}, {}
    liste, namen = [_beleg(e) for e in eintraege], {e.sha256: e.dateiname for e in eintraege}
    for b in liste:
        if (r := ersetzt.get(b["sha256"])) is not None:
            b["ersetzt"] = {"zeit": r["zeit"], "datei": namen.get(r["durch"])}
        elif (m := markiert.get(b["sha256"])) is not None:
            b["kein_beleg"] = m
        if (t := teile.get(b["sha256"])) is not None:
            b["teilzahlung"] = {**t, "offen": t["rechnungsbetrag"] - sum(z["betrag"] for z in t["zahlungen"])}
    return _mit_stand(anfrage, {"belege": liste})


def _datei_koepfe(format: str, mime: str, dateiname: str, einbetten: bool = False) -> dict:
    """Art und Köpfe je Format: PDF und JPEG/PNG zeigt der Browser (mit `einbetten` auch eingebettet in BuHa selbst),
    XML nur als Text, alles andere lädt er herunter."""
    weise, csp = "inline", _CSP_EINBETTEN if einbetten else _CSP_DATEI
    if format in ("pdf", "zugferd"):
        art = "application/pdf"
    elif format == "bild" and mime in ("image/jpeg", "image/png"):
        art = mime
    elif format in ("e-rechnung-xml", "xml"):
        art, csp = "text/plain; charset=utf-8", "sandbox"
    else:
        art, weise, csp = "application/octet-stream", "attachment", None
    kopf = {"Content-Type": art, "X-Content-Type-Options": "nosniff",
            "Content-Disposition": f"{weise}; filename*=UTF-8''{quote(dateiname, safe='')}"}
    if csp:
        kopf["Content-Security-Policy"] = csp
    return kopf


async def beleg_datei(anfrage: web.Request) -> web.Response:
    """Die archivierte Datei unverändert; nur Kennungen aus dem Index. Das Archiv wird erst hier geöffnet, nur gelesen."""
    if (eintraege := _index(anfrage)) is None:
        return _json({"fehler": "archiv"}, 503)
    sha = anfrage.match_info["sha256"]
    eintrag = next((e for e in eintraege if e.sha256 == sha), None) if _KENNUNG.fullmatch(sha) else None
    if eintrag is None:
        raise web.HTTPNotFound()
    mail = eintrag.mime == mailfassung.MAIL  # #357: eine Mail zeigt BuHa als ihre PDF-Fassung
    lesen = lambda a: mailfassung.lese(a, sha) if mail else a.lese(archiv.dokument_schluessel(sha))  # noqa: E731
    try:
        daten = await asyncio.to_thread(lambda: lesen(archiv.oeffne(anfrage.app[KONFIG])))
    except Exception:  # Datei fehlt oder das Archiv (GCS) antwortet nicht
        return _json({"fehler": "archiv"}, 503)
    art = ("pdf", "application/pdf", Path(eintrag.dateiname).stem + ".pdf") if mail else \
        (eintrag.format, eintrag.mime, eintrag.dateiname)
    return web.Response(body=daten, headers=_datei_koepfe(*art, einbetten=True))


async def mcp(anfrage: web.Request) -> web.Response:
    """Der Konnektor für die Claude-App (konnektor.py): eine JSON-RPC-Nachricht hinein, eine Antwort heraus.

    Nur mit Bearer (`_mit_bearer`, #16); gelesen wird im Hintergrund (Index und Merkliste von der Platte).
    """
    try:
        nachricht = await anfrage.json()
    except ValueError:  # auch UnicodeDecodeError
        return _json({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": konnektor.t("fehler.protokoll")}}, 400)
    k, e = anfrage.app[KONFIG], anfrage.app[ANMELDUNG].e
    lesen, entscheiden = _buchungen_fuer_claude(anfrage.app, k)
    zugang = konnektor.Zugang(k, e.basis, entscheiden=_entscheiden_fuer_claude(anfrage.app, k), nur_lesen=e.nur_lesen,
                              buchungen=lesen, buchung=entscheiden, stimmt_nicht=_stimmt_nicht_fuer_claude(anfrage.app, k),
                              zahlungen=_zahlungen_fuer_claude(anfrage.app, k))
    antwort = await asyncio.to_thread(konnektor.antwort, zugang, nachricht)
    if antwort is None:
        return web.Response(status=202)  # Mitteilung ohne id: angenommen, nichts zu sagen
    return _json(antwort)


async def geraetelog_annehmen(anfrage: web.Request) -> web.Response:
    """#286 POST /api/geraetelog: Zeilen der Spur eines Geräts; außerhalb der Grenzen 400 und nichts gespeichert."""
    daten = await _lesen(anfrage, "json")
    if not geraetelog.pruefen(daten):
        return _abweisen(anfrage, _json({"fehler": "geraetelog"}, 400))
    a = anfrage.app[ANMELDUNG]
    geraetelog.speichern(a.db, daten["geraet"], daten["zeilen"], a.jetzt())
    return _json({"ok": True})


@frei
async def manifest_datei(anfrage: web.Request) -> web.Response:
    """Beschreibung der installierbaren App."""
    name = texte_de.TEXTE["app.name"]
    inhalt = {
        "id": "/", "scope": "/", "start_url": "/", "display": "standalone", "lang": "de", "name": name, "short_name": name,
        "background_color": "#F2F4F0", "theme_color": "#F2F4F0",
        "icons": [{"src": "/app/" + datei, "sizes": groesse, "type": "image/png", "purpose": zweck} for datei, groesse, zweck in _SYMBOLE],
    }
    return web.json_response(inhalt, content_type="application/manifest+json", headers=_KEIN_CACHE)


@frei
async def app_helfer(anfrage: web.Request) -> web.Response:
    """Der Service Worker der App; er liegt ganz oben, damit er für die ganze Seite gilt."""
    kopf = {"Content-Type": "text/javascript; charset=utf-8", "Cache-Control": "no-cache", "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'self'"}
    return web.Response(text=helfer_quelltext(), headers=kopf)


def helfer_quelltext() -> str:
    """sw.js mit Stand und Versionswort der App (#236); liest Datei und Stand bei jedem Abruf, damit Tests eine neue Fassung
    vorspielen können. Das Wort folgt nur aus dem Stand, gleicher Stand ergibt also byteweise gleichen Text."""
    return ((WEB / "sw.js").read_text(encoding="utf-8").replace("'__KENNUNG__'", json.dumps(STAND_DER_APP))
            .replace("'__WORT__'", json.dumps(versionswort.name(STAND_DER_APP))))


@frei
async def version(anfrage: web.Request) -> web.Response:
    """#236: Versionswort der Fassung, die der Dienst ausliefert; frei als Rückfall, wenn der Helfer nicht antwortet."""
    return _json({"wort": versionswort.name(STAND_DER_APP)})


@frei
async def app_datei(anfrage: web.Request) -> web.StreamResponse:
    """Skript, Gestaltung, Symbol und Schriften der App; nur unterhalb von WEB und nur erlaubte Endungen."""
    wurzel = WEB.resolve()
    try:
        pfad = (wurzel / anfrage.match_info["pfad"]).resolve()
        gefunden = wurzel in pfad.parents and pfad.suffix in _DATEI_ARTEN and pfad.is_file()
    except (ValueError, OSError):  # NUL-Byte oder zu langer Name im Pfad: keine Datei
        gefunden = False
    if not gefunden:
        raise web.HTTPNotFound()
    art = _DATEI_ARTEN[pfad.suffix]
    kopf = {"Content-Type": art + "; charset=utf-8" if art.startswith("text/") else art,
            "Cache-Control": "no-cache", "X-Content-Type-Options": "nosniff"}
    return web.FileResponse(pfad, headers=kopf)


def app_bauen(einstellungen: anmeldung.Einstellungen, jetzt=time.time, konfig=None, postfach=None,
              firmenpostfach=None) -> web.Application:
    """`einstellungen` ist Pflicht (Tests fassen nie die echte Datenbank an); `jetzt` ist die Uhr; `konfig` das Archiv;
    `postfach` liefert den Gmail-Dienst (Vorgabe gmail.verbinde ohne Browser, Tests geben eine Attrappe);
    `firmenpostfach` liefert je Anfrage ein `imap.Bedarf` (Vorgabe aus `[imap]`, #260)."""
    app = web.Application(middlewares=[ohne_packung, schutz], handler_args={"auto_decompress": False})  # 1 MB je Anfrage
    app[ANMELDUNG], app[VERSAND], app[KONFIG] = anmeldung.Anmeldung(einstellungen, jetzt), set(), konfig
    app[OAUTH] = oauth.Oauth(app[ANMELDUNG].db, jetzt)
    geraetelog.anlegen(app[ANMELDUNG].db)
    app[HINWEIS] = {"sperre": threading.Lock(), "wecken": None, "entscheiden": asyncio.Lock()}
    app.cleanup_ctx.append(_hinweis_arbeit)
    app[POSTFACH] = {"bauen": postfach or (lambda: gmail.verbinde(konfig.gmail_credentials, konfig.gmail_token, browser=False))}
    app[FIRMENPOSTFACH] = firmenpostfach or (lambda: imap.Bedarf(getattr(konfig, "imap", None)))
    app[LINKABRUF] = linkabruf.lade

    async def aufraeumen(app: web.Application) -> None:
        await asyncio.gather(*app[VERSAND])  # laufenden Mailversand abwarten
        app[ANMELDUNG].db.close()

    app.on_cleanup.append(aufraeumen)
    app.router.add_get("/", seite)
    app.router.add_get("/app/{pfad:.+}", app_datei)
    app.router.add_get("/api/gesundheit", gesundheit)
    app.router.add_get("/api/version", version)
    app.router.add_get("/api/texte/de", app_texte)
    app.router.add_get("/api/aufgaben", aufgaben)
    app.router.add_get("/api/uebergabe", uebergabe)
    app.router.add_post("/api/uebergaben", uebergabe_erzeugen)
    app.router.add_get("/api/uebergaben/{nr:[0-9]{1,9}}/paket", uebergabe_paket)
    app.router.add_get("/api/aufgaben/{sha256}/datei", aufgabe_datei)
    app.router.add_post("/api/aufgaben/{sha256}/{weg:archivieren|weglassen|zurueck}", aufgabe_entscheiden)
    app.router.add_post("/api/aufgaben/{sha256}/hinweis", aufgabe_hinweis)
    app.router.add_post("/api/aufgaben/{sha256}/hinweis/{nr:[0-9]{1,18}}/{weg:uebernehmen|verwerfen}",
                        aufgabe_hinweis_entscheiden)
    app.router.add_post("/api/zahlungen/{finom_id}/kein-beleg", zahlung_kein_beleg)
    app.router.add_post("/api/zahlungen/{finom_id}/zurueck", zahlung_zurueck)
    app.router.add_post("/api/regeln/{schluessel}/aufheben", regel_aufheben)
    app.router.add_post("/api/automatik/{art}/{stand}", automatik_schalten)
    app.router.add_post("/api/zahlungen/{finom_id}/beleg", zahlung_beleg)
    app.router.add_post("/api/beleg/pruefen", beleg_pruefen)
    app.router.add_post("/api/beleg/ablegen", beleg_ablegen)
    app.router.add_post("/api/zahlungen/{finom_id}/zuordnen", zahlung_zuordnen)
    app.router.add_get("/api/zahlungen/{finom_id}/suche", zahlung_suche)
    app.router.add_get("/api/zahlungen/{finom_id}/fund/{sha256}/datei", fund_datei)
    app.router.add_post("/api/zahlungen/{finom_id}/fund/{sha256}/ablehnen", fund_ablehnen)
    app.router.add_post("/api/zahlungen/{finom_id}/quelle", zahlung_quelle)
    app.router.add_post("/api/zahlungen/{finom_id}/hinweis", zahlung_hinweis)
    app.router.add_post("/api/zahlungen/{finom_id}/eigenbeleg", zahlung_eigenbeleg)
    app.router.add_post("/api/zahlungen/{finom_id}/hinweis/{nr:[0-9]{1,18}}/{weg:uebernehmen|verwerfen}",
                        zahlung_hinweis_entscheiden)
    app.router.add_post("/api/buchungen/{sha256}/entscheiden", buchung_entscheiden)
    app.router.add_post("/api/buchungen/{sha256}/privat", buchung_privat)
    app.router.add_post("/api/buchungen/{sha256}/stimmt-nicht", buchung_stimmt_nicht)
    app.router.add_post("/api/buchungen/{sha256}/stimmt-nicht/zurueck", buchung_stimmt_nicht_zurueck)
    app.router.add_post("/api/buchungen/{sha256}/ersetzen-zurueck", ersetzen_zurueck)
    app.router.add_post("/api/buchungen/{sha256}/hinweis", buchung_hinweis)
    app.router.add_get("/api/buchungen/{sha256}/claude", buchung_gespraech_lesen)
    app.router.add_post("/api/buchungen/{sha256}/claude", buchung_gespraech_schicken)
    app.router.add_get("/sw.js", app_helfer)
    app.router.add_get("/api/belege", belege)
    app.router.add_post("/api/geraetelog", geraetelog_annehmen)
    app.router.add_get("/api/belege/{sha256}/datei", beleg_datei)
    app.router.add_get("/manifest.webmanifest", manifest_datei)
    app.router.add_post("/mcp", mcp)
    app.router.add_get("/api/finom/verbinden", finom_verbinden)
    app.router.add_get("/api/claude", claude)
    app.router.add_post("/api/claude/{kennung:[0-9a-f]{32}}/trennen", claude_trennen)
    app.router.add_get(RUECKRUF_PFAD, finom_rueckruf)
    app.router.add_post("/token", token)
    app.router.add_post("/register", register)
    app.router.add_get("/authorize", authorize)
    app.router.add_post("/authorize", authorize_wahl)
    app.router.add_get("/.well-known/oauth-protected-resource/mcp", metadaten_ressource)
    app.router.add_get("/.well-known/oauth-authorization-server", metadaten_server)
    app.router.add_post("/api/anmeldung/code", code_anfordern)
    app.router.add_post("/api/anmeldung/pruefen", code_pruefen)
    app.router.add_post("/api/anmeldung/abmelden", abmelden)
    return app


RUECKRUF_PFAD = "/api/finom/rueckruf"


class Zugriffsprotokoll(AccessLogger):
    """Zugriffsprotokoll ohne Abfrage beim Rücksprung von Finom: `code` und `state` gehören in kein Protokoll (#72)."""

    def _format_line(self, request, response, time):
        zeilen = super()._format_line(request, response, time)
        if request is None or request.path != RUECKRUF_PFAD:
            return zeilen
        return [(k, f"{request.method} {request.path} HTTP/{request.version.major}.{request.version.minor}"
                 if k == "first_request_line" else v) for k, v in zeilen]


def starten(port: int = PORT) -> None:
    """Liest die Umgebung (BUHA_*; Fehler: anmeldung.EinstellungsFehler) und lauscht nur auf 127.0.0.1.
    Ohne die Datei BUHA_KONFIG (Vorgabe config.toml) läuft der Dienst ohne Archiv; eine fehlerhafte bricht ab."""
    pfad = Path(os.environ.get("BUHA_KONFIG") or "config.toml")
    try:
        konfig = config.lade(pfad) if pfad.exists() else None
    except ValueError as ex:
        raise anmeldung.EinstellungsFehler(f"BUHA_KONFIG {pfad}: {ex}") from ex
    web.run_app(app_bauen(anmeldung.einstellungen_aus_umgebung(port), konfig=konfig), host=HOST, port=port,
                access_log_class=Zugriffsprotokoll)
