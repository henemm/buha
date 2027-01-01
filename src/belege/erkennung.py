"""Entscheidet nach festen Regeln, ob ein Anhang ein Beleg ist.

Drei Ausgänge: BELEG (aufnehmen), KEIN_BELEG (auslassen, mit Grund) und UNKLAR
(nicht aufnehmen, aber zur Durchsicht vorlegen). Im Zweifel UNKLAR: Ein übersehener
Beleg fehlt der Buchhaltung, ein zu viel archivierter lässt sich nicht mehr löschen.
"""

from __future__ import annotations

import email
import email.policy
import hashlib
import io
import os
import re
import shutil
import subprocess
import tempfile
import threading
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

from .formate import mime_typ

BELEG, KEIN_BELEG, UNKLAR = "beleg", "kein beleg", "unklar"

# Ab so vielen Zeichen gilt ein PDF als lesbar bzw. ein Text als eindeutig genug zum Vergleich.
MIN_TEXT = 50
MIN_VERGLEICH = 80
MAX_SEITEN = 5

_WAEHRUNG = r"(?:€|EUR|Euro|\$|USD|CHF|£|GBP|DKK|SEK|kr)"
_ZAHL = r"\d{1,3}(?:[.,  ]?\d{3})*[.,]\d{2}"
BETRAG = re.compile(rf"{_WAEHRUNG}\s?-?{_ZAHL}(?!\d)|(?<![\d.,]){_ZAHL}\s?{_WAEHRUNG}(?!\w)", re.I)
# Tabellen nennen die Währung oft nur im Spaltenkopf: „TOTAL (EUR) … 12.34“
SPALTENKOPF = re.compile(rf"\({_WAEHRUNG}\).*?(?<![\d.,]){_ZAHL}(?![\d.,])", re.I | re.S)

# Wörter, die einen Beleg benennen; deutsch, englisch, französisch.
BELEGWORT = re.compile(
    r"\b(?:\w*rechnung(?:s?-?(?:nummer|nr|datum))?|re\.?-?nr|gutschrift|quittung|\w*beleg(?:-?(?:nummer|nr|datum))?"
    r"|geldzuwendungen|invoice|receipt|credit note|facture|reçu|lade-id)\b",
    re.I,
)
# Schriftstücke, die Rechnungen nur erwähnen. Entscheidend ist der Anfang des Textes.
KEIN_BELEG_TITEL = re.compile(
    r"geschäftsbedingungen|nutzungsbedingungen|terms (?:of use|and conditions)|leitfaden|fehlende belege", re.I
)
# Keine Belege, aber womöglich aufzubewahren: entscheidet der Mensch.
UNTERLAGE_TITEL = re.compile(
    r"kontoauszug|balance statement|credit agreement|jahresabschluss|vollständigkeitserklärung"
    r"|gesellschafterbeschluss",
    re.I,
)
TITEL_LAENGE = 600
NUMMER_WORT = re.compile(r"Rechnungsnummer|Invoice (?:number|no)\b", re.I)
STORNO = re.compile(r"\bstorn\w+", re.I)

# So benennen Outlook (image001.png) und Rundmail-Programme (32 Hexziffern) eingebettete Bilder.
SIGNATURBILD = re.compile(r"^(?:image\d{3}(?:\[\d+\])?|[0-9a-f]{32})\.(?:png|jpe?g|gif)$", re.I)

FAHRSCHEIN_NAME = re.compile(r"^Ticket_(\d{6,})", re.I)
ZAHLUNGSBESTAETIGUNG = re.compile(
    r"Receipt number\b.*\bDate paid\b|\bZahlungsbeleg\b.*\bBezahlt am\b", re.I | re.S
)
RECHNUNGSNUMMER = re.compile(
    r"(?:Invoice number|Rechnungsnummer):?[ \t]*\n?[ \t]*([A-Z0-9]+(?:[- \xa0]\d{3,})?)", re.I
)
EMPFAENGER = re.compile(r"(?:Bill to|Invoice to|Rechnungsempfänger|Rechnung an)\s*:?\s*(.{3,120})", re.I | re.S)


@dataclass
class Urteil:
    art: str
    grund: str


@dataclass
class Regeln:
    empfaenger: list[str] = field(default_factory=list)
    private_karten: list[str] = field(default_factory=list)
    karten_ausnahmen: list[str] = field(default_factory=list)  # Firmenbeleg trotz privater Karte
    anschrift: list[str] = field(default_factory=list)  # #2: eigene Anschrift, nur für die Kontierung


@dataclass
class Bekannt:
    """Was schon anderswo liegt (DATEV) oder im selben Lauf gefunden wurde."""

    hashes: set[str] = field(default_factory=set)
    texte: set[str] = field(default_factory=set)
    rechnungen: set[str] = field(default_factory=set)
    kaufbelege: dict[str, bool] = field(default_factory=dict)  # Auftragsnummer → privat bezahlt


def normiert(text: str) -> str:
    return re.sub(r"[\W_]", "", text).upper()


# #203: Zahlungen an und Erstattungen von Finanzbehörden (Wortliste, kein Modell); Texte vorher durch _klein()
_BEHOERDE = re.compile(r"\b(?:finanzamt|finanzkasse|steuerverwaltung|steuerkasse|bundeszentralamt\s+fuer\s+steuern)")
_KEINE_BEHOERDE = re.compile(r"steuerberat|steuerkanzlei|lohnsteuerhilfe|steuerbuero")
_STEUERNUMMER = re.compile(r"\b(?:steuernummer|steuernr|st\.?-?nr|stnr)[\s.:]*[\d/]{8,}")
_STEUERART = re.compile(r"\b(?:umsatzsteuer|lohnsteuer|koerperschaftsteuer|einkommensteuer|solidaritaetszuschlag|"
                        r"kapitalertragsteuer|(?:ust|kst)\b)")


def _klein(text: str) -> str:
    return text.lower().replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss")


def finanzbehoerde(gegenpartei: str, zweck: str) -> bool:
    """#203: True für eine Finanzbehörde nach Name oder nach Steuernummer und Steuerart im Zweck; Steuerberater nie."""
    name, zweck = _klein(gegenpartei or ""), _klein(zweck or "")
    if _KEINE_BEHOERDE.search(name):
        return False
    return bool(_BEHOERDE.search(name) or (_STEUERNUMMER.search(zweck) and _STEUERART.search(zweck)))


def pdf_text(daten: bytes) -> str:
    """Text der ersten Seiten; leer, wenn das PDF ein Scan oder nicht lesbar ist."""
    from pypdf import PdfReader

    try:
        seiten = PdfReader(io.BytesIO(daten)).pages[:MAX_SEITEN]
        return "\n".join(s.extract_text() or "" for s in seiten)
    except Exception:  # pypdf wirft bei beschädigten Dateien sehr verschiedene Fehler
        return ""


# ---- Texterkennung für Scans und Fotos (#68, ADR-0020): Tesseract und pdftoppm auf dem Server, nichts geht nach außen ----
OCR_DPI = 200
OCR_MIN_KONFIDENZ = 60  # schlechter erkannte Wörter bleiben weg: lieber leer als falsch
OCR_ZEIT = 120  # Sekunden je Aufruf
_OCR_UMGEBUNG = {**os.environ, "OMP_THREAD_LIMIT": "1"}  # sonst bremsen sich Threads auf ausgelasteten Rechnern aus


def _tesseract(bild: bytes | Path) -> str:
    """Erkannte Zeilen eines Bildes; nur Wörter mit ausreichender Sicherheit."""
    eingabe = bild if isinstance(bild, bytes) else None
    ziel = "stdin" if eingabe is not None else str(bild)
    r = subprocess.run(["tesseract", ziel, "stdout", "-l", "deu+eng", "--psm", "6", "tsv"],
                       input=eingabe, capture_output=True, timeout=OCR_ZEIT, check=True, env=_OCR_UMGEBUNG)
    zeilen: dict[tuple, list[str]] = {}
    for z in r.stdout.decode("utf-8", "replace").splitlines()[1:]:
        f = z.split("\t")
        if len(f) == 12 and f[0] == "5" and f[11].strip():
            try:
                konf = float(f[10])
            except ValueError:
                continue
            if konf >= OCR_MIN_KONFIDENZ:
                zeilen.setdefault((f[2], f[3], f[4]), []).append(f[11].strip())
    return "\n".join(" ".join(w) for w in zeilen.values())


def ocr_text(daten: bytes, mime: str) -> str:
    """Text eines gescannten PDFs (erste Seiten) oder Bildes; leer, wenn Tesseract fehlt oder nichts zu lesen ist."""
    if not shutil.which("tesseract"):
        return ""
    try:
        if mime == "application/pdf":
            if not shutil.which("pdftoppm"):
                return ""
            with tempfile.TemporaryDirectory() as d:
                (Path(d) / "q.pdf").write_bytes(daten)
                subprocess.run(["pdftoppm", "-r", str(OCR_DPI), "-gray", "-png", "-l", str(MAX_SEITEN),
                                str(Path(d) / "q.pdf"), str(Path(d) / "s")], check=True, timeout=OCR_ZEIT * 2,
                               capture_output=True)
                return "\n".join(_tesseract(b) for b in sorted(Path(d).glob("s*.png")))
        if mime in ("image/png", "image/jpeg", "image/tiff"):
            return _tesseract(daten)
    except Exception:  # Zeitüberschreitung, kaputtes Bild, Programmfehler: wie „nichts lesbar“
        pass
    return ""


def privat_bezahlt(text: str, regeln: Regeln) -> bool:
    """Kartennummern stehen verkürzt im Beleg: XXXXXXXXXXXX1234, **** 1234, - 1234."""
    if any(normiert(a) in normiert(text) for a in regeln.karten_ausnahmen):
        return False
    return any(re.search(rf"(?:[X*•.]\s?|\s-\s){re.escape(k)}(?!\d)", text, re.I) for k in regeln.private_karten)


BAR_WORT = re.compile(r"\bbar\s+(?:bezahlt|erhalten|beglichen)\b|\bbezahlt\s+(?:in|per)\s+bar\b", re.I)
BAR_FELD = re.compile(r"\bZahl(?:ung(?:sart|sweise|smethode|sform)?|art)\s*:\s*Bar(?:zahlung)?[ \t]*(?:[.,;]|$)",
                      re.I | re.M)
BAR_ZEILE = re.compile(r"^[ \t]*Barzahlung[ \t]*$", re.I | re.M)
# #37: Kassenbon-Prüfcode „Kassenbeleg-V1;Beleg^…^2.50:Bar_1.00:Unbar;…“; ein Bar-Anteil genügt, „:Unbar“ nicht.
KASSENBON_BAR = re.compile(r"Kassenbeleg-V\d+[^\n]*?\d[.,]\d{2}:Bar(?![A-Za-z])", re.I)
_VERNEINT_VOR = re.compile(r"\bnicht\s+(?:in\s+)?$", re.I)
_NACH_BAR = re.compile(r"[ \t]+(?:nicht|werden)\b", re.I)  # „… nicht möglich“, „kann bar bezahlt werden“ (Angebot)
_AUSWAHL_VOR = re.compile(r"(?:\boder|/|,|(?:arten|weisen)\s*:)\s*$", re.I)  # Barzahlung als eine von mehreren Arten


def bar_bezahlt(text: str) -> bool:
    """#9: Zahlungsart „bar“ steht im Beleg (Regel, nur deutsche Muster); Wortteile, Verneinungen, Angebote und
    Auswahllisten zählen nicht."""
    text = re.sub(r"\r\n?", "\n", text)  # CRLF und CR wie LF, sonst greifen die Zeilenanker nicht
    if KASSENBON_BAR.search(text):
        return True
    if any(not _VERNEINT_VOR.search(text, 0, m.start()) and not _NACH_BAR.match(text, m.end())
           for m in BAR_WORT.finditer(text)):
        return True
    return bool(BAR_FELD.search(text)) or any(not _AUSWAHL_VOR.search(text, 0, m.start()) for m in BAR_ZEILE.finditer(text))


def rechnungsnummer(text: str) -> str | None:
    m = RECHNUNGSNUMMER.search(text)
    return normiert(m[1]) if m else None


def _kaufbeleg_auftrag(text: str) -> str | None:
    m = re.search(r"Auftragsnummer:?\s*(\d{6,})", text)
    return m[1] if m and re.search(r"Rechnungsnummer", text) else None


def merke(bekannt: Bekannt, text: str, regeln: Regeln) -> None:
    """Nimmt Rechnungen und Bahn-Kaufbelege auf, auf die sich andere Anhänge beziehen."""
    nummer = rechnungsnummer(text)
    if nummer and not ZAHLUNGSBESTAETIGUNG.search(text):
        bekannt.rechnungen.add(nummer)
    auftrag = _kaufbeleg_auftrag(text)
    if auftrag:
        bekannt.kaufbelege[auftrag] = privat_bezahlt(text, regeln)


def lies_bestand(ordner: Path, regeln: Regeln, text_aus=None) -> Bekannt:
    """Belege, die schon bei DATEV liegen (heruntergeladener Bestand). `text_aus` statt `pdf_text`: gemerkter Text (#502)."""
    if not ordner.is_dir():
        raise FileNotFoundError(f"Bestand {ordner} fehlt (config.toml, [erkennung] bestand)")
    bekannt = Bekannt()
    for pfad in sorted(p for p in ordner.rglob("*") if p.is_file() and not p.name.startswith(".")):
        daten = pfad.read_bytes()
        bekannt.hashes.add(hashlib.sha256(daten).hexdigest())
        if mime_typ(daten, pfad.name) == "application/pdf":
            text = (text_aus or pdf_text)(daten)
            if len(normiert(text)) > MIN_VERGLEICH:
                bekannt.texte.add(normiert(text))
            merke(bekannt, text, regeln)
    return bekannt


_BESTAND_SPERRE = threading.Lock()
_BESTAND: dict[str, tuple[tuple, str, Bekannt]] = {}  # #252: Ordner -> (Fingerabdruck, Regeln, Bekannt)


def _fingerabdruck(ordner: Path) -> tuple:
    """Relativer Pfad, Größe und Änderungszeit (ns) jeder Datei wie in `lies_bestand`; nur `stat`, keine Inhalte."""
    return tuple((str(p.relative_to(ordner)), (st := p.stat()).st_size, st.st_mtime_ns)
                 for p in sorted(p for p in ordner.rglob("*") if p.is_file() and not p.name.startswith(".")))


def bestand_zwischengespeichert(ordner: Path, regeln: Regeln) -> Bekannt:
    """#252: `lies_bestand`, aber im Prozess gehalten; neu gelesen nur, wenn sich die Dateiliste geändert hat. Das
    Ergebnis wird geteilt und darf nicht verändert werden (kein `merke`)."""
    with _BESTAND_SPERRE:
        if not ordner.is_dir():
            return lies_bestand(ordner, regeln)
        abdruck, schluessel = _fingerabdruck(ordner), str(ordner.resolve())
        alt = _BESTAND.get(schluessel)
        if alt is None or alt[:2] != (abdruck, repr(regeln)):
            alt = _BESTAND[schluessel] = (abdruck, repr(regeln), lies_bestand(ordner, regeln))
        return alt[2]


def _fremder_empfaenger(text: str, eigene: list[str]) -> bool:
    if not eigene or any(e.lower() in text.lower() for e in eigene):
        return False
    return bool(EMPFAENGER.search(text))


def beurteile(
    dateiname: str, daten: bytes, text: str, regeln: Regeln, bekannt: Bekannt, *, massenmail: bool = False
) -> Urteil:
    if hashlib.sha256(daten).hexdigest() in bekannt.hashes or normiert(text) in bekannt.texte:
        return Urteil(KEIN_BELEG, "liegt schon in DATEV")
    mime = mime_typ(daten, dateiname)
    if mime.endswith("/xml"):
        return Urteil(BELEG, "XML")
    if mime != "application/pdf":
        if SIGNATURBILD.match(dateiname):
            return Urteil(KEIN_BELEG, "Bild aus Mail-Signatur oder Rundmail")
        if massenmail:
            return Urteil(KEIN_BELEG, "Bild aus Rundmail")
        return Urteil(UNKLAR, "Bild, Text nicht lesbar")
    if len(text.strip()) < MIN_TEXT:
        return Urteil(UNKLAR, "Scan ohne lesbaren Text")
    if privat_bezahlt(text, regeln):
        return Urteil(KEIN_BELEG, "mit privater Karte bezahlt")
    fahrschein = FAHRSCHEIN_NAME.match(dateiname)
    if fahrschein:
        privat = bekannt.kaufbelege.get(fahrschein[1])
        if privat is None:
            return Urteil(UNKLAR, "Fahrschein ohne Kaufbeleg")
        return Urteil(KEIN_BELEG, "Fahrschein, privat bezahlt" if privat else "Fahrschein, Kaufbeleg vorhanden")
    if ZAHLUNGSBESTAETIGUNG.search(text) and rechnungsnummer(text) in bekannt.rechnungen:
        return Urteil(KEIN_BELEG, "Zahlungsbestätigung, Rechnung vorhanden")
    return _nach_inhalt(dateiname, text, regeln)


def _nach_inhalt(dateiname: str, text: str, regeln: Regeln) -> Urteil:
    if not NUMMER_WORT.search(text):
        if UNTERLAGE_TITEL.search(text[:TITEL_LAENGE]):
            return Urteil(UNKLAR, "Abschluss, Vertrag oder Kontoauszug")
        if KEIN_BELEG_TITEL.search(text[:TITEL_LAENGE]):
            return Urteil(KEIN_BELEG, "kein Rechnungsdokument")
    name = re.sub(r"[_\-.]", " ", dateiname)
    if not BELEGWORT.search(text) and not BELEGWORT.search(name):
        if STORNO.search(text):
            return Urteil(UNKLAR, "Stornierung")
        return Urteil(KEIN_BELEG, "kein Belegmerkmal")
    if not BETRAG.search(text) and not SPALTENKOPF.search(text):
        return Urteil(UNKLAR, "Belegmerkmal ohne Betrag")
    if _fremder_empfaenger(text, regeln.empfaenger):
        return Urteil(UNKLAR, "anderer Rechnungsempfänger")
    return Urteil(BELEG, "Belegmerkmal und Betrag")



# ---- Rechnung im Mailtext (#154, ADR-0022): Mails ohne Anhang nach Betreff, Text und Kopfzeilen ----
WERBEWORT = re.compile(r"\b(?:Rabatt|Angebot|Aktion|Newsletter)\w*", re.I)
LINK = re.compile(r"https?://\S+", re.I)
PER_LINK = "Rechnung per Link, nicht geladen"
# Gründe der Urteile über Mails ohne Anhang; #350: nur LOCKERBAR darf die Nachsuche zur Bestätigung umwerten
PRIVAT = "mit privater Karte bezahlt"
SCHON_PDF = "Rechnung schon als PDF vorhanden"
OHNE_BELEGWORT = "Rechnungsangaben ohne Belegwort im Betreff"
OHNE_RECHNUNG = "keine Rechnung im Mailtext"
MASSENMAIL = "Massenmail mit Belegwort"
WERBUNG = "Werbung mit Belegwort"
FREMDER_EMPFAENGER = "anderer Rechnungsempfänger"
OHNE_ANGABEN = "Belegwort ohne Betrag oder Nummer"
IM_MAILTEXT = "Rechnung im Mailtext"
LOCKERBAR = frozenset({OHNE_RECHNUNG, OHNE_BELEGWORT, OHNE_ANGABEN, PER_LINK})
BESTAETIGUNG = "Bestätigung einer genannten Belegquelle"
# #350: Bestell- oder Transaktionsnummer; der Wert steht in derselben oder der nächsten nicht leeren Zeile. Leerraum
# außer dem Zeilenumbruch umfasst auch CR (Zeilenende CRLF) und das geschützte Leerzeichen echter Mails (AC-7).
BESTELLNUMMER = re.compile(
    r"\b(?:Order (?:Number|No\.?|ID)|Transaction (?:ID|Number|No\.?)|Bestell-?(?:nummer|Nr\.?)"
    r"|Auftrags-?(?:nummer|Nr\.?)|Transaktionsnummer)(?![A-Za-zÄÖÜäöüß])"
    r"[^\S\n]*:?[^\S\n]*(?:\n\s*)?([A-Z0-9/-]*\d[A-Z0-9/-]*)",
    re.I,
)
# #235: Rechnungslink = https, Rechnungswort in Pfad oder Abfrage, kein Nie-öffnen-Merkmal (Abbestellen, Tracking …)
RECHNUNGSLINK_WORT = re.compile(r"rechnung|invoice|receipt|beleg|quittung|download|pdf", re.I)
NIE_OEFFNEN = re.compile(r"unsubscribe|abbestell|abmeld|opt-?out|newsletter|notification|preferences|einstellungen"
                         r"|/lnk/|/wf/click|/ls/click", re.I)
NIE_OEFFNEN_PFADTEIL = re.compile(r"(?:^|/)(?:click|track|tracking)(?:/|$)", re.I)
MAX_LINKS = 3
MAIL_NUMMER = re.compile(
    r"(?:Rechnungs-?(?:nummer|nr\.?)|Rechnung Nr\.?|Beleg-?(?:nummer|nr\.?)|Invoice (?:number|no\.?)"
    r"|Receipt (?:number|no\.?))[ \t]*:?[ \t]*([A-Z0-9/-]*\d[A-Z0-9/-]*)",
    re.I,
)
# #358: Quittungen der Zahlungsdienstleister nennen die Nummer nur als „Receipt #1234-5678“, im Betreff „receipt [#…]“.
# Sie zählt nur mit Belegwort im Betreff, sonst verschöbe sie Mails ohne Rechnung zu den unklaren.
RAUTE_NUMMER = re.compile(r"\b(?:Rechnung|Quittung|Beleg|Invoice|Receipt)[ \t]*\[?#[ \t]*([A-Z0-9/-]*\d[A-Z0-9/-]*)", re.I)
_BLOCK = {"p", "br", "div", "tr", "li", "h1", "h2", "h3", "h4", "h5", "h6", "table"}


class _HtmlText(HTMLParser):
    """Text einer HTML-Mail; Links bleiben als Adresse stehen, damit „Rechnung per Link“ erkennbar ist."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.teile: list[str] = []
        self._still = 0  # in <script> oder <style>

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self._still += 1
        elif tag in _BLOCK:
            self.teile.append("\n")
        elif tag == "a" and dict(attrs).get("href", "").startswith("http"):
            self.teile.append(f" {dict(attrs)['href']} ")

    def handle_endtag(self, tag):
        if tag in ("script", "style") and self._still:
            self._still -= 1
        elif tag in _BLOCK:
            self.teile.append("\n")

    def handle_data(self, data):
        if not self._still:
            self.teile.append(data)


def mail_text(daten: bytes) -> str:
    """Lesbarer Text einer Mail (.eml): der Textteil, sonst der HTML-Teil als Text; leer, wenn nichts lesbar ist."""
    try:
        mail = email.message_from_bytes(daten, policy=email.policy.default)
        teil = mail.get_body(preferencelist=("plain", "html"))
        if teil is None:
            return ""
        inhalt = teil.get_content()
        if teil.get_content_subtype() != "html":
            return inhalt
        leser = _HtmlText()
        leser.feed(inhalt)
        return re.sub(r"[ \t\xa0]*\n\s*", "\n", "".join(leser.teile)).strip()
    except Exception:  # kaputte Mail: wie „nichts lesbar“
        return ""


def rechnungslinks(text: str) -> list[str]:
    """#235: Links im Text, die nach Rechnung aussehen; höchstens MAX_LINKS, in Reihenfolge des Textes, ohne Doppel."""
    links: list[str] = []
    for roh in LINK.findall(text):
        url = roh.rstrip(".,;:!?)]>\"'")
        if url not in links and _rechnungslink(url):
            links.append(url)
    return links[:MAX_LINKS]


def _rechnungslink(url: str) -> bool:
    try:
        teile = urlsplit(url)
    except ValueError:  # kaputte Adresse
        return False
    return (teile.scheme.lower() == "https" and bool(RECHNUNGSLINK_WORT.search(f"{teile.path}?{teile.query}"))
            and not NIE_OEFFNEN.search(url) and not NIE_OEFFNEN_PFADTEIL.search(teile.path))


def nennt_betrag_und_nummer(betreff: str, text: str) -> bool:
    """#425: Die Mail nennt selbst Betrag und Nummer, auch als „Receipt #…“ mit Belegwort im Betreff (#358)."""
    raute = BELEGWORT.search(betreff or "") and (RAUTE_NUMMER.search(text) or RAUTE_NUMMER.search(betreff))
    return bool(BETRAG.search(text) and (MAIL_NUMMER.search(text) or raute))


def beurteile_mail(betreff: str, text: str, regeln: Regeln, bekannt: Bekannt, *, massenmail: bool = False) -> Urteil:
    """BELEG nur, wenn alles zusammen passt: Belegwort im Betreff, Betrag und Nummer im Text (#358: auch „#…“, dann auch
    im Betreff), keine Massenmail, keine Werbung, kein fremder Empfänger. Im Zweifel UNKLAR; ohne Belegwort im Betreff und ohne Angaben KEIN_BELEG."""
    betrag = bool(BETRAG.search(text))
    nummer = MAIL_NUMMER.search(text)
    if privat_bezahlt(text, regeln):
        return Urteil(KEIN_BELEG, PRIVAT)
    if nummer and normiert(nummer[1]) in bekannt.rechnungen:
        return Urteil(KEIN_BELEG, SCHON_PDF)
    if not BELEGWORT.search(betreff or ""):
        if betrag and nummer:
            return Urteil(UNKLAR, OHNE_BELEGWORT)
        return Urteil(KEIN_BELEG, OHNE_RECHNUNG)
    nummer = nummer or RAUTE_NUMMER.search(text) or RAUTE_NUMMER.search(betreff)  # #358: erst mit Belegwort im Betreff
    if nummer and normiert(nummer[1]) in bekannt.rechnungen:
        return Urteil(KEIN_BELEG, SCHON_PDF)
    if massenmail:
        return Urteil(UNKLAR, MASSENMAIL)
    if WERBEWORT.search(f"{betreff}\n{text}"):
        return Urteil(UNKLAR, WERBUNG)
    if _fremder_empfaenger(text, regeln.empfaenger):
        return Urteil(UNKLAR, FREMDER_EMPFAENGER)
    if not (betrag and nummer):
        if rechnungslinks(text):
            return Urteil(UNKLAR, PER_LINK)
        return Urteil(UNKLAR, OHNE_ANGABEN)
    return Urteil(BELEG, IM_MAILTEXT)
