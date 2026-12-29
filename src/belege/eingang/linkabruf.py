"""Rechnung hinter einem Link laden (#235, ADR-0034).

Nur lesend: ein GET ohne Anmeldung, Cookies oder Formular. Nur `https`, auch bei jeder Weiterleitung, und nur zu
öffentlichen Adressen. Der Name wird einmal aufgelöst und geprüft; die Verbindung geht genau an die geprüfte Adresse
(Zertifikat und Host-Kopfzeile weiter auf den Namen), damit zwischen Prüfung und Verbindung nichts umgelenkt wird.
"""

from __future__ import annotations

import http.client
import ipaddress
import re
import socket
import ssl
import threading
import time
from dataclasses import dataclass
from urllib.parse import urljoin, urlsplit

from ..formate import erkenne

ZEITLIMIT = 20  # Sekunden, für den ganzen Abruf
HOECHSTENS = 20 * 1024 * 1024  # Bytes; größer: abgebrochen
WEITERLEITUNGEN = 5
PORTAL, KEINE_RECHNUNG = "Rechnung nur im Kundenportal", "Link führt zu keiner Rechnung"
NICHT_ERREICHBAR = "Rechnung per Link nicht erreichbar"
ABGELAUFEN = "Rechnungslink abgelaufen, beim Anbieter neu anfordern"  # #425: 410, etwa Quittungslinks nach 30 Tagen
_HTML = re.compile(rb"<!doctype html|<html", re.I)
_ANMELDUNG = re.compile(rb"type\s*=\s*[\"']?password|\b(?:anmelden|anmeldung|einloggen|login|log in|sign in)\b", re.I)


@dataclass
class Ergebnis:
    daten: bytes | None  # PDF oder E-Rechnung, sonst None
    endung: str  # ".pdf", ".xml" oder ""
    grund: str


class _ZuGross(Exception):
    pass


def _oeffentlich(ip) -> bool:
    ip = getattr(ip, "ipv4_mapped", None) or ip
    gesperrt = ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast
    return ip.is_global and not (gesperrt or ip.is_unspecified)


def _aufloesen(host: str) -> list[str]:
    return [info[4][0] for info in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)]


def _sichere_adresse(url: str, aufloesen) -> str | None:
    """Geprüfte IP-Adresse zum Ziel; None, wenn es nicht `https` ist oder eine Adresse nicht öffentlich ist."""
    teile = urlsplit(url)
    if teile.scheme != "https" or not teile.hostname:
        return None
    try:
        adressen = [ipaddress.ip_address(teile.hostname)]  # IP-Schreibweise
    except ValueError:
        adressen = [ipaddress.ip_address(a.split("%")[0]) for a in aufloesen(teile.hostname)]
    if not adressen or not all(_oeffentlich(a) for a in adressen):
        return None
    return str(adressen[0])


class _Verbindung(http.client.HTTPSConnection):
    """Verbindet zur geprüften IP; Zertifikat und SNI gelten dem Namen."""

    def __init__(self, host: str, ip: str, port: int, zeit: float):
        self._kontext = ssl.create_default_context()
        super().__init__(host, port, timeout=zeit, context=self._kontext)
        self._ip, self.roh = ip, None
        self.abgelaufen = threading.Event()
        self._waechter = threading.Timer(zeit, self._schliesse)  # harte Frist für Verbinden, Anfrage, Kopf und Körper
        self._waechter.daemon = True
        self._waechter.start()

    def connect(self):
        self.roh = socket.create_connection((self._ip, self.port), self.timeout)
        self.sock = self._kontext.wrap_socket(self.roh, server_hostname=self.host)
        if self.abgelaufen.is_set():
            self._schliesse()

    def _schliesse(self):
        """Frist abgelaufen: Socket schließen; ein wartendes Lesen kehrt mit Fehler oder ohne Daten zurück."""
        self.abgelaufen.set()
        for sock in (self.sock, self.roh):
            if sock is not None:
                try:
                    socket.socket.shutdown(sock, socket.SHUT_RDWR)
                    sock.close()
                except OSError:
                    pass

    def beende(self):
        self._waechter.cancel()
        self.close()


def _oeffnen(host: str, ip: str, port: int, pfad: str, zeit: float):
    """Verbinden, Anfrage und Kopf der Antwort innerhalb von `zeit` Sekunden (Wächter). An der Antwort: `frist` setzt die
    Restzeit vor jedem Lesen, `abgelaufen` meldet die abgelaufene Frist, `beende` hält den Wächter an."""
    verbindung = _Verbindung(host, ip, port, zeit)
    try:
        verbindung.request("GET", pfad, headers={"Accept": "application/pdf, application/xml, text/xml, */*",
                                                 "User-Agent": "BuHa-Belegabruf", "Connection": "close"})
        sock = verbindung.sock
        antwort = verbindung.getresponse()
    except BaseException:
        verbindung.beende()
        raise
    antwort.frist = lambda rest: antwort.isclosed() or sock.settimeout(rest)  # ganz gelesen: Socket schon zu
    antwort.abgelaufen, antwort.beende = verbindung.abgelaufen.is_set, verbindung.beende
    return antwort


def _rest(ende: float) -> float:
    rest = ende - time.monotonic()
    if rest <= 0:
        raise TimeoutError
    return rest


def _lies(antwort, ende: float) -> bytes:
    if int(antwort.getheader("Content-Length") or 0) > HOECHSTENS:
        raise _ZuGross
    daten, frist = bytearray(), getattr(antwort, "frist", None)
    lies, abgelaufen = getattr(antwort, "read1", antwort.read), getattr(antwort, "abgelaufen", lambda: False)
    while True:
        rest = _rest(ende)
        if frist is not None:
            frist(rest)
        if not (teil := lies(8 * 1024)):  # kleine Stücke: kehrt zurück, sobald etwas da ist
            if abgelaufen():  # vom Wächter geschlossen, nicht vom Server: unvollständig
                raise TimeoutError
            return bytes(daten)
        daten += teil
        if len(daten) > HOECHSTENS:
            raise _ZuGross


def _deute(status: int, daten: bytes) -> Ergebnis:
    if status in (401, 403):
        return Ergebnis(None, "", PORTAL)
    if status == 410:
        return Ergebnis(None, "", ABGELAUFEN)
    if not 200 <= status < 300:
        return Ergebnis(None, "", NICHT_ERREICHBAR)
    if daten.startswith(b"%PDF"):
        return Ergebnis(daten, ".pdf", "PDF")
    if erkenne(daten).format == "e-rechnung-xml":
        return Ergebnis(daten, ".xml", "E-Rechnung")
    if _HTML.search(daten[:4096]) and _ANMELDUNG.search(daten):
        return Ergebnis(None, "", PORTAL)
    return Ergebnis(None, "", KEINE_RECHNUNG)


def lade(url: str, *, aufloesen=_aufloesen, oeffnen=_oeffnen) -> Ergebnis:
    """Ruft `url` einmal ab und folgt höchstens WEITERLEITUNGEN Weiterleitungen; jedes Ziel wird vorher geprüft. Für
    den ganzen Abruf gilt ZEITLIMIT: jede Verbindung und jedes Lesen bekommt nur die Restzeit (die Namensauflösung hat
    keine eigene Grenze, die Standardbibliothek bietet keine)."""
    ende = time.monotonic() + ZEITLIMIT
    try:
        for _ in range(WEITERLEITUNGEN + 1):
            ip = _sichere_adresse(url, aufloesen)
            if ip is None:
                return Ergebnis(None, "", NICHT_ERREICHBAR)
            teile = urlsplit(url)
            pfad = (teile.path or "/") + (f"?{teile.query}" if teile.query else "")
            antwort = oeffnen(teile.hostname, ip, teile.port or 443, pfad, _rest(ende))
            try:
                ziel = antwort.getheader("Location")
                if antwort.status in (301, 302, 303, 307, 308) and ziel:
                    url = urljoin(url, ziel)
                    continue
                return _deute(antwort.status, _lies(antwort, ende))
            finally:
                antwort.close()
                getattr(antwort, "beende", lambda: None)()
    except (OSError, ValueError, http.client.HTTPException, _ZuGross):
        pass
    return Ergebnis(None, "", NICHT_ERREICHBAR)
