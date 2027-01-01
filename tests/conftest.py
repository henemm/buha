import asyncio
import io
import json
import os
import re
import time

import pytest
import pytest_asyncio
from pypdf import PdfWriter

from browser_vorrat import BrowserVorrat, kontexte_schliessen, playwright_starten

CII = """<?xml version="1.0" encoding="UTF-8"?>
<rsm:CrossIndustryInvoice
  xmlns:rsm="urn:un:unece:uncefact:data:standard:CrossIndustryInvoice:100"
  xmlns:ram="urn:un:unece:uncefact:data:standard:ReusableAggregateBusinessInformationEntity:100"
  xmlns:udt="urn:un:unece:uncefact:data:standard:UnqualifiedDataType:100">
  <rsm:ExchangedDocumentContext>
    <ram:GuidelineSpecifiedDocumentContextParameter><ram:ID>{profil}</ram:ID></ram:GuidelineSpecifiedDocumentContextParameter>
  </rsm:ExchangedDocumentContext>
  <rsm:ExchangedDocument>
    <ram:ID>RE-2027-001</ram:ID>
    <ram:TypeCode>380</ram:TypeCode>
    <ram:IssueDateTime><udt:DateTimeString format="102">20270105</udt:DateTimeString></ram:IssueDateTime>
  </rsm:ExchangedDocument>
  <rsm:SupplyChainTradeTransaction>
    <ram:ApplicableHeaderTradeAgreement>
      <ram:SellerTradeParty><ram:Name>Beispiel Lieferant GmbH</ram:Name></ram:SellerTradeParty>
    </ram:ApplicableHeaderTradeAgreement>
    <ram:ApplicableHeaderTradeSettlement>
      <ram:InvoiceCurrencyCode>EUR</ram:InvoiceCurrencyCode>
      <ram:SpecifiedTradeSettlementHeaderMonetarySummation>
        <ram:GrandTotalAmount>119.00</ram:GrandTotalAmount>
      </ram:SpecifiedTradeSettlementHeaderMonetarySummation>
    </ram:ApplicableHeaderTradeSettlement>
  </rsm:SupplyChainTradeTransaction>
</rsm:CrossIndustryInvoice>
"""

UBL = """<?xml version="1.0" encoding="UTF-8"?>
<Invoice xmlns="urn:oasis:names:specification:ubl:schema:xsd:Invoice-2"
  xmlns:cbc="urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2"
  xmlns:cac="urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2">
  <cbc:CustomizationID>urn:cen.eu:en16931:2017#compliant#urn:xeinkauf.de:kosit:xrechnung_3.0</cbc:CustomizationID>
  <cbc:ID>4711</cbc:ID>
  <cbc:IssueDate>2027-01-07</cbc:IssueDate>
  <cbc:DocumentCurrencyCode>EUR</cbc:DocumentCurrencyCode>
  <cac:AccountingSupplierParty><cac:Party>
    <cac:PartyLegalEntity><cbc:RegistrationName>Hosting AG</cbc:RegistrationName></cac:PartyLegalEntity>
  </cac:Party></cac:AccountingSupplierParty>
  <cac:LegalMonetaryTotal><cbc:TaxInclusiveAmount currencyID="EUR">23.80</cbc:TaxInclusiveAmount></cac:LegalMonetaryTotal>
</Invoice>
"""

EN16931 = "urn:cen.eu:en16931:2017"
BASICWL = "urn:factur-x.eu:1p0:basicwl"


def pdf(anhang: tuple[str, bytes] | None = None, text: str = "") -> bytes:
    w = PdfWriter()
    w.add_blank_page(width=595, height=842)
    if text:
        w.add_metadata({"/Title": text})
    if anhang:
        w.add_attachment(*anhang)
    buf = io.BytesIO()
    w.write(buf)
    return buf.getvalue()


def text_pdf(zeilen: list[str]) -> bytes:
    """PDF mit einer Seite, auf der genau diese Zeilen als lesbarer Text stehen (Helvetica, WinAnsi)."""

    def esc(s: str) -> str:
        return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    strom = ("BT /F1 10 Tf 14 TL 40 800 Td " + " ".join(f"({esc(z)}) Tj T*" for z in zeilen) + " ET").encode("cp1252")
    objekte = [b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
               b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 4 0 R >> >>"
               b" /Contents 5 0 R >>",
               b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
               b"<< /Length %d >>\nstream\n" % len(strom) + strom + b"\nendstream"]
    buf = bytearray(b"%PDF-1.4\n")
    lagen = []
    for i, o in enumerate(objekte, 1):
        lagen.append(len(buf))
        buf += b"%d 0 obj\n" % i + o + b"\nendobj\n"
    xref = len(buf)
    buf += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objekte) + 1)
    buf += b"".join(b"%010d 00000 n \n" % lage for lage in lagen)
    buf += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objekte) + 1, xref)
    return bytes(buf)


# #243: erfundene GitHub-Quittung im Aufbau der echten (Zeilenfolge, Total in USD, Rechnungsangabe der Firma)
GITHUB_QUITTUNG = [
    "Thanks for your purchase!", "Questions? Visit https://support.github.com/contact.",
    "Date 2026-11-01 11:59PM PST", "Account billed beispiel (inhaber@beispiel.example)", "VAT/GST Identification",
    "Number", "DE999999999", "Transaction ID ch_ERFUNDEN0000000000000001", "Charged to Visa (4*** **** **** 0000)",
    "Extra billing information", "(Added by beispiel)", "Erfunden Kunde GmbH", "Description Amount",
    "GitHub Actions Usage $12.34 USD Oct 1, 2026 - Oct 31, 2026", "Total $12.34 USD*", "GitHub, Inc.",
    "88 Colin P. Kelly Jr. Street", "San Francisco, CA 94107", "United States", "https://support.github.com/contact",
    "* VAT/GST paid directly by GitHub, where applicable",
]


@pytest.fixture
def zugferd_pdf() -> bytes:
    return pdf(("factur-x.xml", CII.format(profil=EN16931).encode()))


@pytest.fixture
def basicwl_pdf() -> bytes:
    return pdf(("factur-x.xml", CII.format(profil=BASICWL).encode()))


@pytest.fixture
def einfaches_pdf() -> bytes:
    return pdf(text="Rechnung als reines PDF")


@pytest.fixture
def ubl_xml() -> bytes:
    return UBL.encode()


@pytest.fixture
def logo_png() -> bytes:
    return b"\x89PNG\r\n\x1a\n" + b"\x00" * 2000


@pytest.fixture
def scan_jpg() -> bytes:
    return b"\xff\xd8\xff\xe0" + b"\x01" * (80 * 1024)


# ==== Web-App BuHa, Anmeldung per Code (#11): gemeinsame Helfer für test_anmeldung, test_dienst, test_oberflaeche ====
# Einstellungen entstehen nur über die Umgebung (BUHA_*) und `anmeldung.einstellungen_aus_umgebung`; die Umgebung des
# Rechners schlägt nie durch. Alle Adressen sind erfunden.

ADRESSE = "chefin@beispiel.example"
_BETREFF = re.compile(r"(\d{6}) ist dein BuHa-Code")


class Uhr:
    """Einstellbare Uhr für den Dienst (Sekunden seit der Epoche); nur der Test stellt sie vor."""

    def __init__(self, t: float = 1_900_000_000.0):
        self.t = t

    def __call__(self) -> float:
        return self.t

    def vor(self, sekunden: float) -> None:
        self.t += sekunden


def code_aus(mail: dict) -> str:
    """Der sechsstellige Code aus dem Betreff einer Mail."""
    treffer = _BETREFF.fullmatch(mail["betreff"])
    assert treffer, mail["betreff"]
    return treffer.group(1)


class Buha:
    """Umgebung, Mail-Datei und Anmeldung über den echten Weg (Code anfordern, aus der Mail lesen, prüfen)."""

    adresse = ADRESSE

    def __init__(self, monkeypatch, tmp_path):
        self._mp = monkeypatch
        self.daten = tmp_path / "buha-daten"
        self.mail_datei = tmp_path / "buha-mails.jsonl"
        self.uhr = Uhr()

    def umgebung(self, port: int, **werte) -> None:
        """Setzt die BUHA_*-Variablen für den Test; `None` löscht eine Variable."""
        for name in [n for n in os.environ if n.startswith("BUHA_")]:
            self._mp.delenv(name)
        feste = {"BUHA_DATEN": str(self.daten), "BUHA_MAIL_DATEI": str(self.mail_datei), "BUHA_ADRESSE": ADRESSE,
                 "BUHA_BASIS": f"http://127.0.0.1:{port}"}
        for name, wert in {**feste, **werte}.items():
            if wert is None:
                self._mp.delenv(name, raising=False)
            else:
                self._mp.setenv(name, str(wert))

    def einstellungen(self, port: int, **werte):
        from belege import anmeldung  # erst hier: fehlt das Modul, scheitert nur der Test, der es braucht

        self.umgebung(port, **werte)
        return anmeldung.einstellungen_aus_umgebung(port)

    def mails_jetzt(self) -> list[dict]:
        """Die vollständig geschriebenen Mails der Mail-Datei (eine angefangene letzte Zeile zählt nicht)."""
        if not self.mail_datei.exists():
            return []
        mails = []
        for zeile in self.mail_datei.read_text(encoding="utf-8").splitlines():
            if zeile.strip():
                try:
                    mails.append(json.loads(zeile))
                except json.JSONDecodeError:
                    break
        return mails

    async def mails(self, anzahl: int, sekunden: float = 5.0) -> list[dict]:
        """Wartet (kurz abfragend, höchstens `sekunden`), bis mindestens `anzahl` Mails da sind; gibt alle zurück."""
        ende = time.monotonic() + sekunden
        while True:
            mails = self.mails_jetzt()
            if len(mails) >= anzahl or time.monotonic() > ende:
                return mails
            await asyncio.sleep(0.02)

    async def code_holen(self, client, basis: str, adresse: str = ADRESSE) -> str:
        """Fordert über den Test-Client (aiohttp) einen Code an und liest ihn aus der neuen Mail."""
        vorher = len(self.mails_jetzt())
        antwort = await client.post("/api/anmeldung/code", json={"adresse": adresse}, headers={"Origin": basis})
        assert antwort.status == 200, await antwort.text()
        mails = await self.mails(vorher + 1)
        assert len(mails) == vorher + 1, "keine Mail mit Code"
        return code_aus(mails[-1])

    async def anmelden(self, client, basis: str, name: str = "buha") -> str:
        """Meldet ein Gerät an und gibt das Token aus dem Cookie `name` zurück."""
        code = await self.code_holen(client, basis)
        antwort = await client.post("/api/anmeldung/pruefen", json={"adresse": ADRESSE, "code": code},
                                    headers={"Origin": basis})
        assert antwort.status == 200, await antwort.text()
        assert name in antwort.cookies, antwort.headers.getall("Set-Cookie", [])
        return antwort.cookies[name].value

    async def anmelden_im_browser(self, kontext, basis: str) -> None:
        """Anmeldung über `kontext.request` des Browser-Kontexts: Das Cookie liegt danach im Kontext."""
        vorher = len(self.mails_jetzt())
        antwort = await kontext.request.post(basis + "/api/anmeldung/code", data={"adresse": ADRESSE},
                                             headers={"Origin": basis})
        assert antwort.status == 200, await antwort.text()
        mails = await self.mails(vorher + 1)
        assert len(mails) == vorher + 1, "keine Mail mit Code"
        antwort = await kontext.request.post(basis + "/api/anmeldung/pruefen",
                                             data={"adresse": ADRESSE, "code": code_aus(mails[-1])},
                                             headers={"Origin": basis})
        assert antwort.status == 200, await antwort.text()


@pytest.fixture
def buha(monkeypatch, tmp_path) -> Buha:
    return Buha(monkeypatch, tmp_path)


@pytest.fixture
def aiohttp_unused_port(unused_tcp_port_factory):
    """Freier Port (die Spec nennt den Namen aus aiohttp; pytest-aiohttp 1.x bringt ihn nicht mehr, pytest-asyncio schon)."""
    return unused_tcp_port_factory


# ==== Ein Browser je Lauf und Browserart (#263): Vorrat für alle Browser-Tests ======================================

_VORRAT = pytest.StashKey[BrowserVorrat]()


@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def _browser_vorrat(request):
    """Ein Playwright für den ganzen Lauf; die Browser darin startet der Vorrat beim ersten Bedarf."""
    pytest.importorskip("playwright")
    async with playwright_starten() as playwright:
        vorrat = BrowserVorrat(playwright)
        request.config.stash[_VORRAT] = vorrat
        yield vorrat
        await vorrat.schliessen()


@pytest.fixture(params=["chromium", "webkit"])
async def browser(request, _browser_vorrat):
    b = await _browser_vorrat.holen(request.param)
    yield b
    await kontexte_schliessen(b)


@pytest.fixture(params=["chromium", "webkit"])
async def browser_22(request, _browser_vorrat):
    """Wie `browser`, Chromium aber im neuen Kopflos-Modus (channel „chromium“): nur der zeigt PDFs eingebettet an.
    WebKit von Playwright hat keinen PDF-Betrachter (lädt sie herunter); dort belegt ein Bildbeleg die Darstellung."""
    b = await _browser_vorrat.holen("chromium-kanal" if request.param == "chromium" else "webkit")
    yield b
    await kontexte_schliessen(b)


def pytest_terminal_summary(terminalreporter, exitstatus, config):
    vorrat = config.stash.get(_VORRAT, None)
    if vorrat is not None and any(vorrat.starts.values()):
        terminalreporter.write_line("Browserstarts: " + ", ".join(f"{art}={n}" for art, n in vorrat.starts.items()))


# ==== Belege ansehen (#12): lokales Archiv unter tmp_path mit erfundenen Belegen ====================================

BEISPIELE = os.path.join(os.path.dirname(__file__), "..", "beispiele", "belege")


def _beispiel(name: str) -> bytes:
    with open(os.path.join(BEISPIELE, name), "rb") as f:
        return f.read()


def belege_standard() -> list[dict]:
    """Drei erfundene Belege: Gmail-PDF, Gmail-E-Rechnung, Ordner-Bild (Zeiten in UTC)."""
    return [
        {"dateiname": "hosting-dezember.pdf", "daten": _beispiel("hosting-dezember.pdf"), "format": "pdf",
         "mime": "application/pdf", "quelle": "gmail", "empfangen_am": "2026-12-02T08:41:00+00:00",
         "aufgenommen_am": "2026-12-02T09:02:00+00:00",
         "quell_info": {"von": "Beispiel Hosting GmbH <rechnung@hosting.beispiel>",
                        "betreff": "Rechnung R-4711 · Server-Hosting"}},
        {"dateiname": "mobilfunk-dezember.pdf", "daten": _beispiel("mobilfunk-dezember.pdf"), "format": "zugferd",
         "mime": "application/pdf", "quelle": "gmail", "empfangen_am": "2026-12-10T07:15:00+00:00",
         "aufgenommen_am": "2026-12-10T07:30:00+00:00",
         "quell_info": {"von": "Beispiel Mobilfunk AG <rechnung@mobilfunk.beispiel>",
                        "betreff": "Ihre Rechnung Dezember 2026"}},
        {"dateiname": "quittung-baumarkt.jpg", "daten": b"\xff\xd8\xff\xe0" + bytes(range(256)) * 200, "format": "bild",
         "mime": "image/jpeg", "quelle": "ordner", "empfangen_am": None, "aufgenommen_am": "2026-11-28T15:20:00+00:00",
         "quell_info": {"geaendert_am": "2026-11-28T16:10:00+01:00"}},
    ]


class Bestand:
    """Lokales Archiv (archiv.typ = "lokal") mit Index; `konfig` aus einer config.toml unter tmp_path."""

    def __init__(self, ordner, belege: list[dict]):
        import hashlib

        from belege import archiv, config, manifest

        os.makedirs(ordner, exist_ok=True)
        pfad = os.path.join(ordner, "config.toml")
        with open(pfad, "w", encoding="utf-8") as f:
            f.write('[archiv]\ntyp = "lokal"\npfad = "archiv"\n[index]\npfad = "manifest.jsonl"\n')
        self.konfig = config.lade(pfad)
        a = archiv.LokalesArchiv(self.konfig.archiv_pfad)
        self.belege = {}
        for b in belege:
            sha = hashlib.sha256(b["daten"]).hexdigest()
            a.schreibe_neu(archiv.dokument_schluessel(sha), b["daten"], b["mime"])
            manifest.anhaengen(self.konfig.index_pfad, manifest.Eintrag(
                sha256=sha, groesse=len(b["daten"]), mime=b["mime"], format=b["format"], dateiname=b["dateiname"],
                quelle=b["quelle"], quell_id="beispiel-" + sha[:8], empfangen_am=b["empfangen_am"],
                aufgenommen_am=b["aufgenommen_am"], quell_info=b["quell_info"], erkennung={"profil": "erfunden"}))
            self.belege[b["dateiname"]] = {**b, "sha256": sha}


@pytest.fixture
def bestand(tmp_path):
    """`bestand()` legt die drei Standard-Belege an, `bestand([...])` eigene, `bestand([])` ein leeres Archiv."""
    zaehler = iter(range(100))
    return lambda belege=None: Bestand(tmp_path / f"bestand-{next(zaehler)}", belege_standard() if belege is None else belege)


# ==== Offene Anhänge entscheiden (#13): Merkliste, lokales Archiv und Gmail-Attrappe unter tmp_path ================
# Nie das echte Postfach, nie das echte Archiv: der Dienst bekommt die Attrappe über `app_bauen(..., postfach=...)`.

def anhang(name: str, *, von, betreff: str, datum: str, grund: str, stand: str = "offen", daten: bytes | None = None,
           mail_id: str | None = None) -> dict:
    """Ein erfundener Anhang der Merkliste samt Inhalt (nur der Test kennt `daten`; `zustand.json` hält die Prüfsumme)."""
    return {"dateiname": name, "von": von, "betreff": betreff, "datum": datum, "grund": grund, "stand": stand,
            "daten": daten if daten is not None else pdf(text="Erfundener Anhang " + name), "mail_id": mail_id or "m-" + name}


def anhaenge_standard() -> list[dict]:
    """Drei offene (neueste zuerst: Werkstatt, Bahn, Software) und ein weggelassener erfundener Anhang."""
    return [
        anhang("scan-auftrag-118.pdf", von="Beispiel Werkstatt GmbH <auftrag@werkstatt.beispiel>",
               betreff="Ihr Auftrag 2026-118", datum="2026-12-18", grund="Scan ohne lesbaren Text"),
        anhang("reiseunterlagen.pdf", von="Beispiel Bahn <service@bahn.beispiel>", betreff="Ihre Reiseunterlagen",
               datum="2026-12-15", grund="Fahrschein ohne Kaufbeleg"),
        anhang("vertrag-2027.pdf", von="Beispiel Software Ltd. <vertrag@software.beispiel>",
               betreff="Vertrag und Konditionen 2027", datum="2026-12-09", grund="Abschluss, Vertrag oder Kontoauszug"),
        anhang("newsletter-dezember.pdf", von="Beispiel Verein <news@verein.beispiel>", betreff="Neues im Dezember",
               datum="2026-12-20", grund="Belegmerkmal ohne Betrag", stand="weglassen"),
    ]


def gmail_nachricht(a: dict) -> dict:
    """Mail der Attrappe mit genau diesem Anhang (Teil 1), Eingang am `datum` 09:30 UTC."""
    from datetime import datetime, timezone

    from test_gmail import b64

    ms = int(datetime.fromisoformat(a["datum"] + "T09:30:00").replace(tzinfo=timezone.utc).timestamp() * 1000)
    kopf = [{"name": "Subject", "value": a["betreff"]}, {"name": "Date", "value": "Fri, 18 Dec 2026 10:30:00 +0100"}]
    if a["von"] is not None:
        kopf.append({"name": "From", "value": a["von"]})
    return {"internalDate": str(ms), "payload": {"mimeType": "multipart/mixed", "headers": kopf, "parts": [
        {"partId": "1", "mimeType": "application/octet-stream", "filename": a["dateiname"],
         "body": {"data": b64(a["daten"])}}]}}


class Merkliste:
    """config.toml (archiv.typ = "lokal", Index, zustand.json unter daten/) mit Merkliste und Gmail-Attrappe.
    `postfach` ist die Funktion für `app_bauen`; `kaputt = True` lässt die Verbindung scheitern."""

    def __init__(self, ordner, anhaenge: list[dict]):
        import hashlib

        from belege import config
        from test_gmail import FakeGmail

        os.makedirs(os.path.join(ordner, "daten"), exist_ok=True)
        pfad = os.path.join(ordner, "config.toml")
        with open(pfad, "w", encoding="utf-8") as f:
            f.write('[archiv]\ntyp = "lokal"\npfad = "archiv"\n[index]\npfad = "manifest.jsonl"\nzustand = "daten/zustand.json"\n')
        self.config_pfad = pfad
        self.konfig = config.lade(pfad)
        self.anhaenge, eintraege = {}, {}
        for a in anhaenge:
            sha = hashlib.sha256(a["daten"]).hexdigest()
            self.anhaenge[a["dateiname"]] = {**a, "sha256": sha}
            e = {"stand": a["stand"], "grund": a["grund"], "dateiname": a["dateiname"], "datum": a["datum"],
                 "von": a["von"], "betreff": a["betreff"], "mail_id": a["mail_id"], "teil_id": "1"}
            if a["stand"] == "weglassen":
                e["entschieden_am"] = "2026-12-20T10:00:00+00:00"
            eintraege[sha] = e
        with open(self.konfig.zustand_pfad, "w", encoding="utf-8") as f:
            json.dump({"anhaenge": eintraege}, f, indent=2, ensure_ascii=False)
        self.service = FakeGmail({a["mail_id"]: gmail_nachricht(a) for a in anhaenge}, {})
        self.verbindungen, self.kaputt = 0, False

    def postfach(self):
        self.verbindungen += 1
        if self.kaputt:
            raise ConnectionError("Gmail (Attrappe) nicht erreichbar")
        return self.service

    def sha(self, name: str) -> str:
        return self.anhaenge[name]["sha256"]

    def verschwinden(self, name: str) -> None:
        """Die Mail ist noch da, der Anhang nicht mehr (wie im CLI-Test: anderer Inhalt)."""
        a = self.anhaenge[name]
        self.service.nachrichten[a["mail_id"]] = gmail_nachricht({**a, "daten": b"%PDF-1.4 anderer Inhalt"})

    def zustand(self) -> dict:
        with open(self.konfig.zustand_pfad, encoding="utf-8") as f:
            return json.load(f)

    def zustand_roh(self) -> bytes:
        with open(self.konfig.zustand_pfad, "rb") as f:
            return f.read()

    def archiv_dateien(self) -> list[str]:
        """Alle Dateien im Archiv-Ordner (relativ), leer, wenn es ihn noch nicht gibt."""
        wurzel = str(self.konfig.archiv_pfad)
        return sorted(os.path.relpath(os.path.join(d, n), wurzel) for d, _, namen in os.walk(wurzel) for n in namen)

    def index(self) -> list:
        from belege import manifest

        return manifest.lese_index(self.konfig.index_pfad)

    @property
    def bewegungen(self):
        """Die Datenbank der Kontobewegungen neben zustand.json (wie im Betrieb)."""
        return self.konfig.zustand_pfad.parent / "bewegungen.sqlite"

    def zahlungen(self, liste: list[dict], ab: str | None = "2026-01-01", zugeordnet: tuple = ()) -> None:
        """Legt erfundene Zahlungen in die Datenbank und setzt `[zuordnung] ab` (None: ohne Eintrag)."""
        zahlungen_anlegen(self.bewegungen, liste, zugeordnet)
        self.konfig.zuordnung_ab = ab

    def buchungen(self, liste: list[dict], entschieden: tuple = ()) -> None:
        """#22: erfundene Vorschläge in daten/buchungen.sqlite, ihre Belege im Archiv; `buchung_sha`: Dateiname -> sha256."""
        self.buchung_sha = buchungen_anlegen(self.konfig, liste, entschieden)

    @property
    def buchungen_db(self):
        return self.konfig.zustand_pfad.parent / "buchungen.sqlite"

    @property
    def sperre(self) -> str:
        """Die Schreibsperre, die der Lauf um jedes Schreiben hält (#503)."""
        return os.path.join(os.path.dirname(str(self.konfig.zustand_pfad)), "schreiben.lock")


def zahlung(finom_id: str, datum: str, betrag: int, gegenpartei: str | None = "Beispiel Software GmbH", zweck: str = "",
            status: str = "Completed", waehrung: str = "EUR", iban: str | None = None) -> dict:
    """Eine erfundene Zahlung (Betrag in Cent, Ausgang negativ; `datum` JJJJ-MM-TT). #248: ohne `iban` keine IBAN der
    Gegenpartei (Regeln dann nach Namen); erfundene IBANs nur der Form DE00…"""
    return {"finom_id": finom_id, "datum": datum + "T09:00:00+00:00", "betrag": betrag, "waehrung": waehrung,
            "status": status, "gegenpartei": gegenpartei, "zweck": zweck, "iban": iban}


def zahlungen_anlegen(pfad, liste: list[dict], zugeordnet: tuple = ()) -> None:
    """Datenbank `bewegungen.sqlite` mit Zahlungen; `zugeordnet`: finom_ids mit einer Zeile in `zuordnung`."""
    import sqlite3

    from belege import bewegungen, zuordnung

    b = bewegungen.Speicher(pfad)
    db = sqlite3.connect(pfad)
    db.execute(bewegungen.TABELLE)
    for z in liste:
        db.execute("INSERT INTO transaktion (finom_id, datum, betrag, waehrung, richtung, status, gegenpartei, iban, zweck, "
                   "roh, erstmals, zuletzt) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, '{}', 'x', 'x')",
                   (z["finom_id"], z["datum"], z["betrag"], z["waehrung"], "Incoming" if z["betrag"] > 0 else "Outgoing",
                    z["status"], z["gegenpartei"], z["iban"], z["zweck"]))
    db.commit()
    db.close()
    if zugeordnet:
        zuordnung.Speicher(b.pfad).speichere({}, [(f, "S-" + f, 100, "name") for f in zugeordnet], "2026-01-02T05:17:00+00:00")


@pytest.fixture
def merkliste(tmp_path):
    """`merkliste()` mit den Standard-Anhängen, `merkliste([...])` mit eigenen."""
    zaehler = iter(range(100))
    return lambda anhaenge=None: Merkliste(tmp_path / f"merkliste-{next(zaehler)}",
                                           anhaenge_standard() if anhaenge is None else anhaenge)


# ==== #249: Link-Fall (Mail ohne Anhang mit Rechnungslink), erfundener Abruf statt Netz ============================

LINK_249 = "https://shop.example/receipts/abc/download"
TEXT_249 = f"Guten Tag,\nIhre Quittung steht zum Herunterladen bereit:\n{LINK_249}\nIhr Beispiel Shop\n"
RECHNUNG_249 = ["Beispiel Shop GmbH", "Musterweg 1, 12345 Musterstadt", "Rechnungsnummer: RE-249",
                "Rechnungsdatum 01.12.2026", "Summe 119,00 EUR"]
KUNDENPORTAL_249 = "Rechnung nur im Kundenportal"


def link_fall(m: "Merkliste", mail_id: str = "m-link-249", text: str = TEXT_249, merken: bool = True,
              betreff: str = "Ihre Quittung") -> str:
    """Eine erfundene Mail ohne Anhang mit Rechnungslink in der Gmail-Attrappe; mit `merken` offen in der Merkliste
    (teil_id "mail"). Gibt die Prüfsumme der Mail zurück."""
    import hashlib

    from test_gmail import eml, mail_ohne_anhang

    roh = eml(betreff, text)
    m.service.nachrichten[mail_id], m.service.rohmails[mail_id] = mail_ohne_anhang(betreff, text), roh
    sha = hashlib.sha256(roh).hexdigest()
    if merken:
        zustand = m.zustand()
        zustand.setdefault("anhaenge", {})[sha] = {
            "stand": "offen", "grund": "Rechnung per Link, nicht geladen", "dateiname": "Mail_2027-01-01_Ihre_Quittung.eml",
            "datum": "2027-01-01", "von": "rechnung@lieferant.example", "betreff": betreff, "mail_id": mail_id,
            "teil_id": "mail"}
        with open(m.konfig.zustand_pfad, "w", encoding="utf-8") as f:
            json.dump(zustand, f, indent=2, ensure_ascii=False)
    return sha


def abruf_249(daten: bytes | None = None, grund: str = KUNDENPORTAL_249):
    """Erfundener Linkabruf: liefert `daten` als PDF, ohne `daten` den Grund; `abruf.aufrufe` hält die Adressen."""
    from belege.eingang import linkabruf

    def abruf(url, **_):
        abruf.aufrufe.append(url)
        return linkabruf.Ergebnis(daten, ".pdf", "") if daten is not None else linkabruf.Ergebnis(None, "", grund)
    abruf.aufrufe = []
    return abruf


# ==== Buchungen prüfen (#22): erfundene Vorschläge über buchungen.Speicher (#96), Belege im lokalen Archiv ===========

NAMEN_22 = [(70101, "Beispiel Hosting GmbH", "lieferant"), (70102, "Beispiel Mobilfunk AG", "lieferant"),
            (70103, "Beispiel Baumarkt KG", "lieferant"), (70104, "Beispiel Feinkost GmbH", "lieferant"),
            (4920, "Telefon und Internet", "gegenkonto"), (4964, "Software und Lizenzen", "gegenkonto"),
            (4930, "Bürobedarf", "gegenkonto"), (4650, "Bewirtung", "gegenkonto")]


def buchung(dateiname: str, *, lieferant=70101, konto=4920, schluessel="401", saetze=("19",),
            gruende=("Lieferant mehrdeutig",), datum="2026-12-12", betrag=11900, rechnungsnummer="R-4471",
            daten: bytes | None = None, format="pdf", mime="application/pdf", stufe="unsicher",
            stufe_grund: str | None = None, quelle: str = "ordner") -> dict:
    """Ein erfundener Vorschlag samt Beleg (ohne `daten`: ein lesbares PDF mit diesen Angaben); Standard unsicher,
    `stufe_grund` ohne Angabe wie im Lauf aus dem ersten Grund (#101: auch sicher/wahrscheinlich)."""
    if daten is None:
        daten = text_pdf(["MUSTER - kein echter Beleg", dateiname, f"Rechnung {rechnungsnummer} vom {datum}",
                          f"Gesamt {betrag / 100:.2f} EUR"])
    return {"dateiname": dateiname, "lieferant": lieferant, "konto": konto, "schluessel": schluessel, "saetze": saetze,
            "gruende": gruende, "datum": datum, "betrag": betrag, "rechnungsnummer": rechnungsnummer, "daten": daten,
            "format": format, "mime": mime, "stufe": stufe, "stufe_grund": stufe_grund, "quelle": quelle}


def buchungen_anlegen(konfig, liste: list[dict], entschieden: tuple = ()) -> dict[str, str]:
    """Belege ins lokale Archiv und den Index, Vorschläge (Standard unsicher) über `buchungen.Speicher` (#96) neben zustand.json;
    `entschieden`: Dateinamen, die schon wie vorgeschlagen bestätigt sind. -> {Dateiname: sha256}"""
    import hashlib

    from belege import archiv, buchungen, manifest, texte_de
    from belege.zuordnung import PROGRAMM

    a, shas, zeilen = archiv.LokalesArchiv(konfig.archiv_pfad), {}, []
    for b in liste:
        sha = shas[b["dateiname"]] = hashlib.sha256(b["daten"]).hexdigest()
        a.schreibe_neu(archiv.dokument_schluessel(sha), b["daten"], b["mime"])
        manifest.anhaengen(konfig.index_pfad, manifest.Eintrag(
            sha256=sha, groesse=len(b["daten"]), mime=b["mime"], format=b["format"], dateiname=b["dateiname"],
            quelle=b.get("quelle", "ordner"), quell_id="beispiel-" + sha[:8], empfangen_am=None, aufgenommen_am="2026-12-20T09:00:00+00:00",
            quell_info={}, erkennung={"profil": "erfunden"}))
        zeilen.append((sha, b["lieferant"], b["konto"], b["schluessel"], json.dumps(list(b["saetze"])),
                       b.get("stufe", "unsicher"), b.get("stufe_grund") or texte_de.GRUENDE[b["gruende"][0]], json.dumps(list(b["gruende"]), ensure_ascii=False), b["betrag"],
                       b["datum"], b["rechnungsnummer"], b["dateiname"], b["format"], "2026-12-20T05:17:00+00:00", PROGRAMM,
                       json.dumps(b.get("teile", []))))
    s = buchungen.Speicher(konfig.zustand_pfad.parent / "buchungen.sqlite")
    s.speichere(zeilen, {}, NAMEN_22)
    for name in entschieden:
        b = next(x for x in liste if x["dateiname"] == name)
        s.entscheide(shas[name], b["lieferant"], b["konto"], b["schluessel"], "2026-12-21T08:00:00+00:00")
    return shas


# ==== Claude-Anmeldung (#16): Zugang für Claude über OAuth (Client, Code direkt ausgestellt, Tokens) ===============

CLAUDE_RUECKSPRUNG = "https://claude.ai/api/mcp/auth_callback"
CLAUDE_CIMD = "https://claude.ai/oauth/mcp-oauth-client-metadata"


def pkce() -> tuple[str, str]:
    """(verifier, challenge) nach RFC 7636, S256."""
    import base64
    import hashlib
    import secrets

    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    return verifier, challenge


async def claude_client(client) -> str:
    """Meldet einen Client an wie claude.ai (POST /register ohne Origin) und gibt seine client_id zurück."""
    antwort = await client.post("/register", json={"redirect_uris": [CLAUDE_RUECKSPRUNG], "client_name": "Claude",
                                                   "token_endpoint_auth_method": "none"})
    assert antwort.status == 201, await antwort.text()
    return (await antwort.json())["client_id"]


async def claude_code(client, client_id: str) -> tuple[str, str]:
    """Stellt über die Funktion des Dienstes (die /authorize in #66 aufruft) einen Code aus; gibt (code, verifier)."""
    from belege import dienst

    verifier, challenge = pkce()
    code = await client.app[dienst.OAUTH].code_ausstellen(client_id, CLAUDE_RUECKSPRUNG, challenge)
    return code, verifier


async def token_anfrage(client, **felder):
    """POST /token als Formular wie claude.ai (ohne Origin)."""
    return await client.post("/token", data=felder)


async def claude_tokens(client, client_id: str | None = None) -> dict:
    """Ganzer Weg bis zum Token-Paar: Client, Code, /token. Gibt die JSON-Antwort samt client_id."""
    client_id = client_id or await claude_client(client)
    code, verifier = await claude_code(client, client_id)
    antwort = await token_anfrage(client, grant_type="authorization_code", code=code, code_verifier=verifier,
                                  client_id=client_id, redirect_uri=CLAUDE_RUECKSPRUNG)
    assert antwort.status == 200, await antwort.text()
    return {**await antwort.json(), "client_id": client_id}


def buchungsdaten(pfad, vorschlaege, entscheidungen=(), namen=()):
    """Legt `buchungen.sqlite` mit erfundenen Vorschlägen an (#23). `vorschlaege`: dicts mit sha256 und den Spalten von
    `vorschlag`, fehlende Werte wie im Lauf; `entscheidungen`: (sha256, art, konto, gegenkonto, schluessel);
    `namen`: (nummer, name, art) für `konto_name`."""
    import sqlite3

    from belege import buchungen
    from belege.zuordnung import PROGRAMM

    zeilen = [(v["sha256"], v.get("konto"), v.get("gegenkonto"), v.get("schluessel"),
               json.dumps(v.get("saetze", ["19"])), v.get("stufe", "sicher"), "", "[]", v.get("betrag"), v.get("datum"),
               v.get("rechnungsnummer"), v.get("dateiname", "beleg.pdf"), "pdf", "2026-12-20T08:00:00+00:00", PROGRAMM,
               json.dumps(v.get("teile", [])))
              for v in vorschlaege]
    s = buchungen.Speicher(pfad)
    s.speichere(zeilen, {}, list(namen))
    db = sqlite3.connect(pfad)
    try:
        db.executemany("INSERT INTO entscheidung (sha256, art, konto, gegenkonto, schluessel, zeitpunkt) "
                       "VALUES (?, ?, ?, ?, ?, '2026-12-21T08:00:00+00:00')", list(entscheidungen))
        db.commit()
    finally:
        db.close()
    return s


def belegarten(pfad, arten: dict[str, str]):
    """Legt den Zwischenstand `beleg_angaben` in `bewegungen.sqlite` an: Art („rechnung“/„gutschrift“) je SHA-256."""
    from belege import zuordnung
    from belege.auslesen import Angaben

    zuordnung.Speicher(pfad).speichere({s: Angaben(art=a) for s, a in arten.items()}, [], "2026-12-20T08:00:00+00:00")


# ==== Übersicht je Quartal (#109): erfundene Daten für 2026-4 (AC-1 der Spec quartal-uebersicht) ========================

JETZT_23_12_2026 = 1798023600  # 23.12.2026, 12:00 Europe/Berlin (Uhr des Dienstes)
JETZT_05_01_2027 = 1799146800  # 05.01.2027, 12:00 Europe/Berlin
UEBERSICHT_FAELLE = [  # (Personenkonto, Gegenkonto, Schlüssel, Betrag in Cent, Belegdatum, Stufe)
    (70001, 6805, "401", 10000, "2026-10-05", "unsicher"),    # 0 gebucht, von dir geprüft (Entscheidung)
    (70002, 6805, "401", 2050, "2026-11-15", "wahrscheinlich"),  # 1 gebucht
    (10011, 4400, "", 100000, "2026-12-31", "sicher"),        # 2 gebucht (Debitor)
    (70001, 6815, "401", 4200, "2026-12-10", "unsicher"),     # 3 offen: prüfen
    (70002, 6815, "401", 3100, "2026-12-11", "unsicher"),     # 4 offen: prüfen
    (70001, 6805, "mehrere", 5000, "2026-11-20", "sicher"),   # 5 offen: mehrere Steuersätze
    (10011, 4400, "", 1000, "2026-11-25", "sicher"),         # 6 offen: Gutschrift an Kunden (andere)
]


def uebersicht_bestand(ordner, ab: str | None = "2026-10-01", zusatz=()):
    """#109 AC-1: Datenordner `ordner` mit config.toml (`[zuordnung] ab`), Archiv, buchungen.sqlite und bewegungen.sqlite:
    drei gebuchte (eine mit Entscheidung; Kreditoren 100,00 € und 20,50 €, Debitor 1.000,00 €), zwei unsichere, einer mit
    mehreren Steuersätzen, eine Gutschrift in 2026-4; zwei Zahlungen ohne Beleg mit Grund (Z-OKTOBER, Z-DEZEMBER) und die
    offene Z-OFFEN vom 15.12.2026 (am 23.12.2026 acht Tage alt). `zusatz`: weitere Fälle wie `UEBERSICHT_FAELLE`.
    -> (Konfiguration, [sha256 der Fälle in Reihenfolge])"""
    from belege import buchungen, config, zuordnung
    from test_cli import UEBERGABE_CONFIG, _quartal_bestand

    faelle = UEBERSICHT_FAELLE + list(zusatz)
    kopf = UEBERGABE_CONFIG + (f'[zuordnung]\nab = "{ab}"\n' if ab else "")
    _, shas = _quartal_bestand(ordner, [(k, g, "mehrere" if s == "mehrere" else s, b, d, st) for k, g, s, b, d, st in faelle],
                               config=kopf)
    belegarten(ordner / "bewegungen.sqlite", {s: "gutschrift" if i == 6 else "rechnung" for i, s in enumerate(shas)})
    buchungen.Speicher(ordner / "buchungen.sqlite").entscheide(shas[0], 70001, 6805, "401", "2026-12-21T08:00:00+00:00")
    zahlungen_anlegen(ordner / "bewegungen.sqlite", [
        zahlung("Z-OKTOBER", "2026-10-15", -490, "Beispielbank AG", "Kontoführung Oktober"),
        zahlung("Z-DEZEMBER", "2026-12-01", -1500, "Beispiel Versicherung AG", "Beitrag 4/2026"),
        zahlung("Z-OFFEN", "2026-12-15", -2000, "Beispielverein e. V.", "Mitgliedsbeitrag")])
    s = zuordnung.Speicher(ordner / "bewegungen.sqlite")
    for fid, grund in (("Z-OKTOBER", "Bankgebühr"), ("Z-DEZEMBER", "Versicherung ohne Rechnung")):
        assert s.kein_beleg(fid, grund, "2026-12-22T08:00:00+00:00")
    return config.lade(ordner / "config.toml"), shas


# ==== #5: teilweise bezahlt mit Restbetrag: erfundene Rechnung R-1001 (480,00 €) und Raten mit Regel teil ==========

def r1001() -> dict:
    """Die erfundene Rechnung R-1001 als Beleg im lokalen Archiv (für `bestand([...])`)."""
    return {"dateiname": "R-1001.pdf", "daten": b"%PDF-1.4 erfunden: Rechnung R-1001", "format": "pdf",
            "mime": "application/pdf", "quelle": "gmail", "empfangen_am": "2026-12-03T08:14:00+00:00",
            "aufgenommen_am": "2026-12-03T08:15:00+00:00",
            "quell_info": {"von": "Muster Büroservice GmbH <rechnung@buero.beispiel>", "betreff": "Rechnung R-1001"}}


def teilzahlungen_anlegen(pfad, sha: str, raten: list[tuple[str, str, int]], brutto: str = "480.00") -> None:
    """Raten (finom_id, JJJJ-MM-TT, Cent) als Zahlungen in `transaktion`, je eine Zeile mit Regel teil in `zuordnung`,
    dazu das Brutto des Belegs in `beleg_angaben`; mehrfach aufrufbar (weitere Raten)."""
    from decimal import Decimal

    from belege import zuordnung
    from belege.auslesen import Angaben

    zahlungen_anlegen(pfad, [zahlung(f, d, -c, "Muster Büroservice GmbH", "Rate R-1001") for f, d, c in raten])
    angaben = Angaben(quelle="text", art="rechnung", rechnungsnummer="R-1001", datum="2026-11-10",
                      aussteller="Muster Büroservice GmbH", brutto=Decimal(brutto), waehrung="EUR")
    zuordnung.Speicher(pfad).speichere({sha: angaben}, [(f, sha, c, "teil") for f, _, c in raten], "2026-12-04T05:17:00+00:00")


def scan_pdf(zeilen: list[str], dpi: int = 200) -> bytes:
    """PDF ohne Textebene: dieselben Zeilen als Bild (wie ein Scan). Braucht pdftoppm und Pillow, sonst übersprungen."""
    import shutil
    import subprocess
    import tempfile
    from pathlib import Path

    if not shutil.which("pdftoppm"):
        pytest.skip("pdftoppm fehlt")
    from PIL import Image

    with tempfile.TemporaryDirectory() as d:
        quelle = Path(d) / "q.pdf"
        quelle.write_bytes(text_pdf(zeilen))
        subprocess.run(["pdftoppm", "-r", str(dpi), "-png", "-singlefile", str(quelle), str(Path(d) / "s")], check=True)
        buf = io.BytesIO()
        Image.open(Path(d) / "s.png").convert("L").save(buf, "PDF", resolution=dpi)
        return buf.getvalue()


def scan_png(zeilen: list[str], dpi: int = 200) -> bytes:
    import io as _io

    from PIL import Image

    p = scan_pdf(zeilen, dpi)
    import subprocess
    import tempfile
    from pathlib import Path

    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "s.pdf").write_bytes(p)
        subprocess.run(["pdftoppm", "-r", str(dpi), "-png", "-singlefile", str(Path(d) / "s.pdf"), str(Path(d) / "o")], check=True)
        b = _io.BytesIO()
        Image.open(Path(d) / "o.png").save(b, "PNG")
        return b.getvalue()


# ==== #163: Relevanzprüfung unklarer Anhänge durch Claude (`claude -p`), immer als Attrappe ========================
# Kein Test ruft je das echte Programm `claude` auf: ohne eigene Attrappe gilt es als fehlend. Tests setzen ihre Attrappe
# mit `monkeypatch.setattr(relevanz, "rufe", FakeClaude(...))` oder geben sie der Stufe direkt (`Stufe(aufruf=...)`).

GRUSS_BEGRUENDUNG = "Private Weihnachtsgrüße ohne Bezug zur Buchhaltung."
MOEGLICH_BEGRUENDUNG = "Könnte ein Rechnungsvorschlag sein."
GRUSS_JPG = b"\xff\xd8\xff\xe0" + b"\x02" * (40 * 1024)  # erfundenes Foto, größer als ein Logo (30 KB)


@pytest.fixture(autouse=True)
def _kurz_auf_die_schreibsperre_warten(monkeypatch):
    """#503: BuHa wartet im Betrieb länger auf ein laufendes Schreiben; Tests mit gehaltener Sperre sollen nicht trödeln."""
    from belege.eingang import kern

    monkeypatch.setattr(kern, "SCHREIB_WARTEN", 0.3, raising=False)


@pytest.fixture(autouse=True)
def _kein_echtes_claude(monkeypatch):
    """Sperrt den echten Aufrufer `belege.relevanz.rufe` (Programm fehlt) und gibt ihn für den einen Test zurück, der ihn
    mit einem erfundenen Programm prüft."""
    try:
        from belege import relevanz
    except ImportError:  # vor #163 gibt es die Stufe noch nicht
        return None
    echt = relevanz.rufe

    def fehlt(befehl, **_):
        raise FileNotFoundError(2, "claude ist in Tests gesperrt", "claude")

    monkeypatch.setattr(relevanz, "rufe", fehlt)
    return echt


def claude_antwort(urteil: str = "sicher_irrelevant", begruendung: str | None = GRUSS_BEGRUENDUNG, *, roh: str | None = None,
                   code: int = 0, fehler: bool = False, ausgabe: str | None = None):
    """Was `claude -p --output-format json` ausgibt: ein Ergebnis-Objekt, in `result` die Antwort des Modells.
    `roh` ersetzt die Antwort des Modells, `ausgabe` die ganze Ausgabe des Programms."""
    import subprocess

    if ausgabe is None:
        if roh is None:
            roh = json.dumps({"urteil": urteil, "begruendung": begruendung}, ensure_ascii=False)
        ausgabe = json.dumps({"type": "result", "subtype": "success", "is_error": fehler, "result": roh},
                             ensure_ascii=False)
    return subprocess.CompletedProcess(["claude"], code, stdout=ausgabe, stderr="")


def nach_betreff(antworten: dict, sonst=None):
    """Antwort je Stichwort in der Eingabe (z. B. dem Betreff), sonst `moeglich`."""
    sonst = sonst if sonst is not None else claude_antwort("moeglich", MOEGLICH_BEGRUENDUNG)

    def waehle(eingabe: str):
        return next((a for stichwort, a in antworten.items() if stichwort in eingabe), sonst)
    return waehle


class FakeClaude:
    """Attrappe des Aufrufers von `claude -p`: `aufruf(befehl, *, eingabe, zeitgrenze, env)` wie `relevanz.rufe`.
    Merkt sich je Aufruf Befehl, Eingabe (stdin), Zeitgrenze, Umgebung und die Dateien im Wegwerf-Ordner (`--add-dir`)
    im Moment des Aufrufs. `antwort`: CompletedProcess, Ausnahme (wird geworfen) oder Funktion der Eingabe."""

    def __init__(self, antwort=None):
        self.antwort = antwort if antwort is not None else claude_antwort("moeglich", MOEGLICH_BEGRUENDUNG)
        self.aufrufe = []

    def __call__(self, befehl, *, eingabe, zeitgrenze, env):
        from pathlib import Path
        from types import SimpleNamespace

        befehl = [str(x) for x in befehl]
        ordner = Path(befehl[befehl.index("--add-dir") + 1]) if "--add-dir" in befehl else None
        dateien = ({p.relative_to(ordner).as_posix(): p.read_bytes() for p in ordner.rglob("*") if p.is_file()}
                   if ordner is not None and ordner.is_dir() else None)
        self.aufrufe.append(SimpleNamespace(befehl=befehl, eingabe=eingabe, zeitgrenze=zeitgrenze,
                                            env=None if env is None else dict(env), ordner=ordner, dateien=dateien))
        a = self.antwort(eingabe) if callable(self.antwort) else self.antwort
        if isinstance(a, BaseException):
            raise a
        return a


def gruss_anhang(**anders) -> dict:
    """Erfundene private Grußmail mit Foto: für die Regeln unklar (Bild ohne lesbaren Text)."""
    return anhang("IMG_1.jpg", von="Tante Erna <erna@familie.example>", betreff="Weihnachtsgrüße", datum="2026-12-24",
                  grund="Bild, Text nicht lesbar", **{"daten": GRUSS_JPG, **anders})


def vorschlag_anhang(**anders) -> dict:
    """Erfundene Mail mit Rechnungsvorschlag: unklar, aber für die Buchhaltung möglicherweise relevant."""
    return anhang("rechnungsvorschlag.pdf", von="Beispiel Druckerei GmbH <angebot@druckerei.beispiel>",
                  betreff="Rechnungsvorschlag Dezember", datum="2026-12-22", grund="Belegmerkmal ohne Betrag", **anders)


def automatisch_weggelassen(m: "Merkliste", name: str, begruendung: str = GRUSS_BEGRUENDUNG) -> None:
    """Setzt den Anhang `name` in der Merkliste von `m` so, wie ihn die Stufe weglässt (Spec #163, Folge sicher_irrelevant)."""
    zustand = m.zustand()
    zustand["anhaenge"][m.sha(name)].update(stand="weglassen", automatisch=True, modell_grund=begruendung,
                                            entschieden_am="2026-12-24T05:20:00+00:00",
                                            relevanz_geprueft="2026-12-24T05:20:00+00:00")
    with open(m.konfig.zustand_pfad, "w", encoding="utf-8") as f:
        json.dump(zustand, f, indent=2, ensure_ascii=False)
