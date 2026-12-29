"""#235: Rechnung hinter einem Link laden (docs/specs/fast/rechnung-per-link-laden.md), ohne Netz.

Auflösung und Öffner sind erfunden: `Netz` kennt Namen und Antworten und merkt sich jede Auflösung und Verbindung.
Alle Adressen sind erfunden (`.example`); die öffentlichen IP-Adressen gehören der IANA und werden nie angesprochen.
"""

import socket
import time

import pytest

from belege.eingang import linkabruf

OEFFENTLICH, OEFFENTLICH_2 = "93.184.216.34", "2606:2800:220:1:248:1893:25c9:1946"
PDF = b"%PDF-1.4\n% erfundene Rechnung\n"
ANMELDESEITE = (b"<!DOCTYPE html><html><body><form action=\"/login\" method=\"post\">"
                b"<input name=\"user\"><input type=\"password\" name=\"pw\"></form></body></html>")


class Antwort:
    """Antwort eines erfundenen Servers; `fehler` kommt beim Lesen (etwa eine Zeitüberschreitung)."""

    def __init__(self, status=200, daten=b"", kopf=None, fehler=None):
        self.status, self._rest, self.kopf, self.fehler = status, daten, kopf or {}, fehler
        self.geschlossen, self.fristen = False, []

    def frist(self, rest):  # wie socket.settimeout: Restzeit vor jedem Lesen
        self.fristen.append(rest)

    def getheader(self, name, default=None):
        return self.kopf.get(name, default)

    def read(self, n=-1):
        if self.fehler is not None:
            raise self.fehler
        n = len(self._rest) if n is None or n < 0 else n
        teil, self._rest = self._rest[:n], self._rest[n:]
        return teil

    def close(self):
        self.geschlossen = True


class Netz:
    """namen: Host → Adressen; antworten: (Host, Pfad) → Antwort oder Ausnahme."""

    def __init__(self, namen=None, antworten=None):
        self.namen, self.antworten = namen or {}, antworten or {}
        self.aufgeloest, self.verbindungen, self.zeiten = [], [], []
        self.je_verbindung = 0.0  # so viele Sekunden vergehen bei jeder Verbindung (mit `uhr`)
        self.uhr = None

    def aufloesen(self, host):
        self.aufgeloest.append(host)
        if host not in self.namen:
            raise socket.gaierror("Name unbekannt")
        return self.namen[host]

    def oeffnen(self, host, ip, port, pfad, zeit):
        self.verbindungen.append((host, ip, port, pfad))
        self.zeiten.append(zeit)
        if self.uhr is not None:
            self.uhr["t"] += self.je_verbindung
        antwort = self.antworten[(host, pfad)]
        if isinstance(antwort, Exception):
            raise antwort
        return antwort

    def lade(self, url):
        return linkabruf.lade(url, aufloesen=self.aufloesen, oeffnen=self.oeffnen)


def netz_mit(antwort, host="api.lieferant.example", pfad="/receipts/abc/download") -> Netz:
    return Netz({host: [OEFFENTLICH]}, {(host, pfad): antwort})


LINK = "https://api.lieferant.example/receipts/abc/download"


# ---- Antworttypen ----

def test_pdf_wird_geliefert_und_die_verbindung_geht_an_die_gepruefte_adresse():
    netz = netz_mit(Antwort(daten=PDF, kopf={"Content-Type": "application/pdf"}))
    e = netz.lade(LINK)
    assert (e.daten, e.endung) == (PDF, ".pdf")
    assert netz.aufgeloest == ["api.lieferant.example"]  # einmal aufgelöst, nicht noch einmal beim Verbinden
    assert netz.verbindungen == [("api.lieferant.example", OEFFENTLICH, 443, "/receipts/abc/download")]


def test_e_rechnung_als_xml(ubl_xml):
    e = netz_mit(Antwort(daten=ubl_xml)).lade(LINK)
    assert (e.daten, e.endung) == (ubl_xml, ".xml")


@pytest.mark.parametrize("antwort", [
    Antwort(401), Antwort(403), Antwort(daten=ANMELDESEITE),
    Antwort(daten=b"<html><body><h1>Bitte melden Sie sich an</h1><a href=\"/login\">Anmelden</a></body></html>"),
], ids=["401", "403", "passwortfeld", "anmeldewort"])
def test_kundenportal(antwort):
    e = netz_mit(antwort).lade(LINK)
    assert (e.daten, e.grund) == (None, "Rechnung nur im Kundenportal")


@pytest.mark.parametrize("daten", [
    b"<!DOCTYPE html><html><body><h1>Ihre Bestellung</h1><p>Danke!</p></body></html>",
    b"PK\x03\x04 erfundenes Zip",
    b"<?xml version=\"1.0\"?><bestellung><nr>1</nr></bestellung>",
], ids=["webseite", "andere-datei", "xml-ohne-e-rechnung"])
def test_keine_rechnung(daten):
    e = netz_mit(Antwort(daten=daten)).lade(LINK)
    assert (e.daten, e.grund) == (None, "Link führt zu keiner Rechnung")


def test_weiterleitung_auf_oeffentliche_https_adresse_wird_gefolgt():
    netz = Netz({"api.lieferant.example": [OEFFENTLICH], "dateien.lieferant.example": [OEFFENTLICH_2]}, {
        ("api.lieferant.example", "/receipts/abc/download"): Antwort(302, kopf={"Location": "https://dateien.lieferant.example/r/abc.pdf?t=1"}),
        ("dateien.lieferant.example", "/r/abc.pdf?t=1"): Antwort(daten=PDF),
    })
    assert netz.lade(LINK).daten == PDF
    assert [v[1] for v in netz.verbindungen] == [OEFFENTLICH, OEFFENTLICH_2]


def test_relative_weiterleitung():
    netz = Netz({"api.lieferant.example": [OEFFENTLICH]}, {
        ("api.lieferant.example", "/receipts/abc/download"): Antwort(301, kopf={"Location": "/receipts/abc.pdf"}),
        ("api.lieferant.example", "/receipts/abc.pdf"): Antwort(daten=PDF),
    })
    assert netz.lade(LINK).daten == PDF


# ---- AC-5: unsichere Ziele, auch nach Weiterleitung ----

NICHT_ERREICHBAR = "Rechnung per Link nicht erreichbar"


@pytest.mark.parametrize("url,namen", [
    ("https://127.0.0.1/rechnung.pdf", {}),
    ("https://[::1]/rechnung.pdf", {}),
    ("https://10.0.0.5/rechnung.pdf", {}),
    ("https://169.254.169.254/latest/rechnung", {}),
    ("https://0.0.0.0/rechnung.pdf", {}),
    ("https://224.0.0.1/rechnung.pdf", {}),
    ("https://240.0.0.1/rechnung.pdf", {}),
    ("http://api.lieferant.example/receipts/abc/download", {"api.lieferant.example": [OEFFENTLICH]}),
    ("https://intern.lieferant.example/rechnung.pdf", {"intern.lieferant.example": ["192.168.1.10"]}),
    ("https://lokal.lieferant.example/rechnung.pdf", {"lokal.lieferant.example": ["127.0.0.1"]}),
    ("https://v6.lieferant.example/rechnung.pdf", {"v6.lieferant.example": ["::ffff:127.0.0.1"]}),
    ("https://v6.lieferant.example/rechnung.pdf", {"v6.lieferant.example": ["fe80::1"]}),
    ("https://gemischt.lieferant.example/rechnung.pdf", {"gemischt.lieferant.example": [OEFFENTLICH, "10.1.2.3"]}),
    ("https://2130706433/rechnung.pdf", {"2130706433": ["127.0.0.1"]}),  # Zahl als Adresse, so löst das System sie auf
    ("https://unbekannt.lieferant.example/rechnung.pdf", {}),
    ("ftp://api.lieferant.example/rechnung.pdf", {"api.lieferant.example": [OEFFENTLICH]}),
], ids=["loopback", "loopback-v6", "privat", "link-local", "unspecified", "multicast", "reserviert", "http",
        "name-privat", "name-loopback", "v4-in-v6", "name-link-local", "eine-von-zwei-privat", "zahl", "unbekannt",
        "ftp"])
def test_ac5_unsicheres_ziel_ohne_verbindung(url, namen):
    netz = Netz(namen)
    e = netz.lade(url)
    assert (e.daten, e.grund) == (None, NICHT_ERREICHBAR)
    assert netz.verbindungen == []


@pytest.mark.parametrize("ziel,namen", [
    ("http://dateien.lieferant.example/r.pdf", {"dateien.lieferant.example": [OEFFENTLICH]}),
    ("https://127.0.0.1/r.pdf", {}),
    ("https://intern.lieferant.example/r.pdf", {"intern.lieferant.example": ["172.16.0.9"]}),
    ("https://169.254.169.254/latest/meta-data/", {}),
], ids=["http", "loopback", "name-privat", "metadaten"])
def test_ac5_weiterleitung_auf_unsicheres_ziel(ziel, namen):
    netz = Netz({"api.lieferant.example": [OEFFENTLICH], **namen}, {
        ("api.lieferant.example", "/receipts/abc/download"): Antwort(302, kopf={"Location": ziel}),
    })
    e = netz.lade(LINK)
    assert (e.daten, e.grund) == (None, NICHT_ERREICHBAR)
    assert [v[0] for v in netz.verbindungen] == ["api.lieferant.example"]  # nur der erste, sichere Abruf


def test_zu_viele_weiterleitungen():
    netz = Netz({"api.lieferant.example": [OEFFENTLICH]},
                {("api.lieferant.example", "/receipts/abc/download"): Antwort(302, kopf={"Location": LINK})})
    e = netz.lade(LINK)
    assert (e.daten, e.grund) == (None, NICHT_ERREICHBAR)
    assert len(netz.verbindungen) <= 10


def test_ac5_der_echte_oeffner_verbindet_zur_geprueften_adresse(monkeypatch):
    """Der eingebaute Öffner baut die Verbindung zur geprüften IP auf, ohne den Namen erneut aufzulösen."""
    gesehen = []

    def verbinde(adresse, *a, **k):
        gesehen.append(adresse)
        raise OSError("kein Netz im Test")

    monkeypatch.setattr(linkabruf.socket, "create_connection", verbinde)
    monkeypatch.setattr(linkabruf.socket, "getaddrinfo", lambda *a, **k: pytest.fail("erneut aufgelöst"))
    e = linkabruf.lade(LINK, aufloesen=lambda host: [OEFFENTLICH])
    assert (e.daten, e.grund) == (None, NICHT_ERREICHBAR)
    assert gesehen == [(OEFFENTLICH, 443)]


def test_ac5_eingebaute_aufloesung_prueft_die_adressen(monkeypatch):
    monkeypatch.setattr(linkabruf.socket, "getaddrinfo",
                        lambda *a, **k: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("10.0.0.7", 443))])
    monkeypatch.setattr(linkabruf.socket, "create_connection", lambda *a, **k: pytest.fail("Verbindung aufgebaut"))
    e = linkabruf.lade(LINK)
    assert (e.daten, e.grund) == (None, NICHT_ERREICHBAR)


# ---- AC-6: zu groß, zu langsam, Fehler ----

def test_ac6_zu_gross_laut_kopf():
    antwort = Antwort(daten=PDF, kopf={"Content-Length": str(20 * 1024 * 1024 + 1)})
    e = netz_mit(antwort).lade(LINK)
    assert (e.daten, e.grund) == (None, NICHT_ERREICHBAR)


def test_ac6_zu_gross_beim_lesen(monkeypatch):
    monkeypatch.setattr(linkabruf, "HOECHSTENS", 1000)
    e = netz_mit(Antwort(daten=PDF + b"x" * 1000)).lade(LINK)
    assert (e.daten, e.grund) == (None, NICHT_ERREICHBAR)
    assert netz_mit(Antwort(daten=PDF + b"x" * 900)).lade(LINK).daten is not None  # unter der Grenze: geliefert


def test_ac6_grenze_ist_20_mb_und_zeitlimit_20_sekunden():
    assert linkabruf.HOECHSTENS == 20 * 1024 * 1024 and linkabruf.ZEITLIMIT == 20


@pytest.mark.parametrize("antwort", [
    Antwort(daten=PDF, fehler=TimeoutError("zu langsam")),
    TimeoutError("keine Verbindung"),
    ConnectionResetError("abgebrochen"),
    Antwort(404), Antwort(500),
], ids=["lesen-zu-langsam", "verbinden-zu-langsam", "abgebrochen", "404", "500"])
def test_ac6_zeitueberschreitung_und_fehler(antwort):
    e = netz_mit(antwort).lade(LINK)
    assert (e.daten, e.grund) == (None, NICHT_ERREICHBAR)


def test_ac6_gesamtzeit_begrenzt(monkeypatch):
    zeiten = [0.0]  # Beginn, danach sind 25 Sekunden vergangen
    monkeypatch.setattr(linkabruf.time, "monotonic", lambda: zeiten.pop(0) if zeiten else 25.0)
    e = netz_mit(Antwort(daten=PDF)).lade(LINK)
    assert (e.daten, e.grund) == (None, NICHT_ERREICHBAR)


@pytest.fixture
def uhr(monkeypatch):
    stand = {"t": 1000.0}
    monkeypatch.setattr(linkabruf.time, "monotonic", lambda: stand["t"])
    return stand


def test_ac6_weiterleitungskette_ueber_die_frist_baut_keine_weitere_verbindung_auf(uhr):
    # GIVEN eine endlose Weiterleitungskette, jede Verbindung dauert 8 Sekunden
    netz = Netz({"api.lieferant.example": [OEFFENTLICH]},
                {("api.lieferant.example", "/receipts/abc/download"): Antwort(302, kopf={"Location": LINK})})
    netz.uhr, netz.je_verbindung = uhr, 8.0
    # WHEN abgerufen wird
    e = netz.lade(LINK)
    # THEN ist nach 20 Sekunden Schluss: keine vierte Verbindung, jede bekam nur die Restzeit
    assert (e.daten, e.grund) == (None, NICHT_ERREICHBAR)
    assert netz.zeiten == [20.0, 12.0, 4.0]


def test_ac6_restzeit_gilt_fuer_jedes_lesen(uhr):
    antwort = Antwort(daten=PDF)
    netz = netz_mit(antwort)
    netz.uhr, netz.je_verbindung = uhr, 5.0
    assert netz.lade(LINK).daten == PDF
    assert antwort.fristen and antwort.fristen[0] == 15.0 and all(r <= 15.0 for r in antwort.fristen)


def test_ac6_echter_oeffner_setzt_die_restzeit_und_liest_bis_zum_ende(monkeypatch):
    """Der eingebaute Öffner gegen einen erfundenen Server auf dem eigenen Rechner (TLS übersprungen): die Antwort wird
    ganz gelesen, auch wenn der Server die Verbindung danach schließt."""
    import http.server
    import ssl
    import threading

    class Server(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Length", str(len(PDF)))
            self.end_headers()
            self.wfile.write(PDF)

        def log_message(self, *a):
            pass

    srv = http.server.HTTPServer(("127.0.0.1", 0), Server)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    echt, gesehen = socket.create_connection, []
    monkeypatch.setattr(linkabruf.socket, "create_connection",
                        lambda adresse, zeit: gesehen.append((adresse, zeit)) or echt(srv.server_address, zeit))
    monkeypatch.setattr(ssl.SSLContext, "wrap_socket", lambda self, s, server_hostname=None: s)
    try:
        e = linkabruf.lade(LINK, aufloesen=lambda host: [OEFFENTLICH])
    finally:
        srv.shutdown()
        srv.server_close()
    assert (e.daten, e.endung) == (PDF, ".pdf")
    assert gesehen[0][0] == (OEFFENTLICH, 443) and 0 < gesehen[0][1] <= 20


def _tropfender_server(vorab: bytes, tropfen: bytes):
    """Erfundener Server auf dem eigenen Rechner: schickt `vorab`, dann alle 0,1 s ein Byte aus `tropfen` (endlos)."""
    import threading

    lauscher = socket.socket()
    lauscher.bind(("127.0.0.1", 0))
    lauscher.listen(1)

    def bediene():
        verbindung, _ = lauscher.accept()
        try:
            verbindung.sendall(vorab)
            for i in range(200):
                time.sleep(0.1)
                verbindung.sendall(tropfen[i % len(tropfen):][:1])
        except OSError:
            pass
        finally:
            verbindung.close()

    threading.Thread(target=bediene, daemon=True).start()
    return lauscher



@pytest.mark.parametrize("vorab,tropfen", [
    (b"HTTP/1.1 200 OK\r\nContent-Type: application/pdf\r\nContent-Length: 100000\r\n\r\n%PDF", b"x"),
    (b"HTTP/1.1 200 OK\r\nContent-Type: application/pdf\r\n\r\n%PDF", b"x"),  # ohne Länge: Ende erst beim Schließen
    (b"", b"HTTP/1.1 200 OK\r\nX-Kopf: " + b"y" * 500),  # der Kopf tropft
], ids=["koerper", "koerper-ohne-laenge", "kopf"])
def test_ac6_tropfender_server_endet_mit_der_frist(monkeypatch, vorab, tropfen):
    import ssl

    lauscher = _tropfender_server(vorab, tropfen)
    echt = socket.create_connection
    monkeypatch.setattr(linkabruf, "ZEITLIMIT", 1.0)
    monkeypatch.setattr(linkabruf.socket, "create_connection",
                        lambda adresse, zeit: echt(lauscher.getsockname(), zeit))
    monkeypatch.setattr(ssl.SSLContext, "wrap_socket", lambda self, s, server_hostname=None: s)
    beginn = time.monotonic()
    try:
        e = linkabruf.lade(LINK, aufloesen=lambda host: [OEFFENTLICH])
    finally:
        lauscher.close()
    dauer = time.monotonic() - beginn
    assert (e.daten, e.grund) == (None, NICHT_ERREICHBAR)
    assert dauer <= 1.5, dauer


# ---- #425: abgelaufener Quittungslink eines Zahlungsdienstes (erfundenes Muster) ----

def test_425_abgelaufener_link_sagt_das_ehrlich():
    abgelaufen = Antwort(410, daten=b"<!DOCTYPE html><html><body><h1>Receipt URL Expired</h1></body></html>")
    e = netz_mit(abgelaufen, host="dashboard.zahlungsdienst.example", pfad="/receipts/payment/AbC123").lade(
        "https://dashboard.zahlungsdienst.example/receipts/payment/AbC123")
    assert (e.daten, e.grund) == (None, "Rechnungslink abgelaufen, beim Anbieter neu anfordern")
