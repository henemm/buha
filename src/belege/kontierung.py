"""Schlägt zu einem Beleg Personenkonto, Gegenkonto und Steuerschlüssel vor (#21).

Die Regeln entstehen zur Laufzeit aus einem DATEV-Kontoblatt (je Personenkonto Gegenkonten und Schlüssel);
ohne Modell und ohne Lieferantennamen im Code. Liest nur, schreibt nichts.
"""

from __future__ import annotations

import csv
import html
import io
import re
import unicodedata
from bisect import bisect_right
from collections import Counter
from dataclasses import asdict, dataclass, field
from decimal import Decimal
from pathlib import Path

from . import texte_de
from .auslesen import Angaben
from .erkennung import normiert
from .pflichtangaben import KLEINBETRAG

KOPF = ["Konto", "Beschriftung Konto", "Datum", "BU", "Gegenkonto", "Beschriftung Gegenkonto", "Buchungstext",
        "Belegfeld 1", "Umsatz Soll", "Umsatz Haben"]
VEREINHEITLICHT = {"9": "401", "A": ""}  # 9 und 401 sind derselbe Steuerschlüssel; A: Automatikkonto, nichts einzutragen
ALLERWELTSWOERTER = {"gmbh", "deutschland", "germany", "europe", "international", "limited", "services",
                     "und", "der", "die", "das", "den", "dem", "des", "für", "von", "mit", "bei", "zum", "zur",
                     "the", "and", "for", "ltd", "inc", "llc", "ohg", "plc"}  # #2: kurze Füllwörter zählen nie
FIRMENBEIWOERTER = {"business", "online", "center", "centre", "solutions", "group", "company", "systems",
                    "holding"}  # #79: gewöhnliche Beiwörter erkennen keinen Lieferanten
LAENDERWOERTER = {"deutschland", "germany"}  # #76: zählen nie allein, trennen aber Landesgesellschaften bei Gleichstand
RECHTSFORMEN = {"ag", "kg", "ug", "se", "ev", "gbr", "kgaa", "mbh", "co", "eg", "gmbh"}  # #78: nie als Kürzel
NAMENSZUSAETZE = RECHTSFORMEN | {"ohg", "ek", "ltd", "limited", "inc", "incorporated", "llc", "llp", "lp", "plc", "corp", "corporation",
                                "bv", "nv", "sa", "sas", "sasu", "sarl", "srl", "spa", "sl", "ab", "as", "aps", "oy", "sro", "doo",
                                "pty", "pte", "und", "haftungsbeschraenkt"}  # #374: am Namensende, zählen beim Vergleich nicht
UNSCHARF_AB = 7  # #77: Namenswörter ab sieben Buchstaben treffen auch mit einem Tippfehler, dann höchstens „wahrscheinlich“
MIN_BUCHUNGEN = 2
ANLAGE_GRENZE, GWG_GRENZE = Decimal(800), Decimal("250")  # #6: Netto über 800 € Anlagegut?, über 250 € GWG?
AUFWAND_SKR04, AUFWAND_SKR03 = range(5000, 8000), range(4000, 5000)  # Aufwandskonten je Kontenrahmen
WIEDERKEHREND = re.compile(r"\b(abo|abonnement|subscription|lizenz\w*|licen[cs]e|miete|mietvertrag|leasing|pacht)\b", re.I)
KURSDIFFERENZ_KONTEN = {2150, 2660, 4840, 6880}  # #83: SKR03 Aufwand, Ertrag; SKR04 Ertrag, Aufwand
SACHKONTEN_BIS = 10000  # #373: SKR03/SKR04 Sachkonten vierstellig, darüber Personenkonten
KURSDIFFERENZ_NAME = re.compile(r"kursdifferenz|währungsumrechnung", re.I)
GLEICHER_BETRAG = Decimal("0.05")  # frühere Buchung des Lieferanten ±5 % im Brutto: wiederkehrende Leistung

LIEFERANT_UNBEKANNT = "Lieferant unbekannt"
LIEFERANT_MEHRDEUTIG = "Lieferant mehrdeutig"
LIEFERANT_NUR_TEXT = "Lieferant nur im Belegtext"
ANLAGEGUT = "möglicherweise Anlagegut"  # #6
NICHT_AN_FIRMA = "nicht auf die Firma ausgestellt"  # #65, ADR-0019
GWG_HINWEIS = "geringwertiges Wirtschaftsgut?"  # #6: nur Hinweis, ändert Konto und Stufe nicht
ZU_WENIGE = "zu wenige Buchungen"
GEGENKONTO_WECHSELT = "Gegenkonto wechselt"
SCHLUESSEL_NEU = "Steuerschlüssel neu für diesen Lieferanten"
SCHLUESSEL_WECHSELT = "Steuerschlüssel wechselt"
MEHRERE_SAETZE = "Beleg hat mehrere Steuersätze"
FREMDE_STEUER = "Steuer eines anderen Landes"  # #64
EIGENBELEG_AUTOMATIK = "Eigenbeleg auf Konto mit automatischer Vorsteuer"  # #361, ADR-0040
MEHRERE = "mehrere"
SCHLUESSEL_SATZ = {Decimal(19): "401", Decimal(7): "402", Decimal(0): ""}  # #98: Schlüssel je Teil
VORSTEUER = {"401", "402", MEHRERE}  # #65: 506/511 (§ 13b) nicht, dort schuldet der Empfänger die Steuer
# #65: E-Mail- und Web-Adressen zählen nicht als Nennung der Firma
ADRESSE = re.compile(r"""(?<![^\s@<>"',;:()])[^\s@<>"',;:()]+@[^\s@<>"',;:()]+|(?i:https?://|www\.)[^\s<>"']+""")
DOMAIN = re.compile(r"""(?<![\w.-])(?:[\w-]+\.)+(?:[a-z]{2,}|[A-Z]{2,})\b(?:/[^\s<>"']*)?""")  # trifft auch „Co.KG“
ZEICHEN = re.compile(r"&#?\w{1,32};")  # „&amp;“ in einer XML-Rechnung
_KENNUNG = r"(?:USt|Umsatzsteuer|VAT)[\s.-]{0,3}(?:Id\w*|Reg\w*)?[\s.-]{0,3}(?:Nr|No|Nummer|Number|ID)?[\s.]{0,3}"
_KUNDE = r"(?:Kunden?|Customer|Leistungsempfängers?)"
KUNDEN_USTID = re.compile(rf"\b(?:(?:Ihre|Your|{_KUNDE})[\s-]{{0,3}}{_KENNUNG}|{_KENNUNG}(?:\(|des |of )?{_KUNDE}\)?)"
                          r"[\s:]{0,5}(?-i:[A-Z]{2})(?: ?\d){8,}", re.I)
# Der erste Grund in dieser Reihenfolge ist der Stufengrund (#96)
REIHENFOLGE = (NICHT_AN_FIRMA, EIGENBELEG_AUTOMATIK, ANLAGEGUT, LIEFERANT_MEHRDEUTIG, LIEFERANT_UNBEKANNT, FREMDE_STEUER, MEHRERE_SAETZE, LIEFERANT_NUR_TEXT, ZU_WENIGE, GEGENKONTO_WECHSELT,
               SCHLUESSEL_NEU, SCHLUESSEL_WECHSELT)


@dataclass(frozen=True)
class Buchung:
    konto: int
    name: str
    gegenkonto: int
    schluessel: str
    datum: str
    brutto: Decimal | None
    nummer: str
    gegenkonto_name: str = ""
    automatik: bool = False  # #81: BU „A“, das Gegenkonto ist ein Automatikkonto
    text: str = ""  # #471: Buchungstext des Steuerbüros, nur als Kontext fürs Gespräch


@dataclass
class Lieferant:
    name: str
    anzahl: int = 0
    gegenkonten: Counter = field(default_factory=Counter)
    schluessel: Counter = field(default_factory=Counter)
    zuletzt: dict = field(default_factory=dict)  # Gegenkonto bzw. Schlüssel → letztes Buchungsdatum
    betraege: list = field(default_factory=list)  # #6: Brutto früherer Buchungen


class Regelwerk(dict[int, Lieferant]):
    """Je Personenkonto ein Lieferant; dazu je Gegenkonto der zuletzt gebuchte Name und (#81) die Automatikkonten."""

    def __init__(self):
        super().__init__()
        self.gegenkonto_namen: dict[int, str] = {}
        self.automatik: set[int] = set()


@dataclass
class Vorschlag:
    konto: int | None = None
    gegenkonto: int | None = None
    schluessel: str | None = None  # leer: ohne Steuer; None: kein Vorschlag
    sicher: bool = False
    gruende: list[str] = field(default_factory=list)
    saetze: list[Decimal] = field(default_factory=list)  # nur bei Schlüssel „mehrere“
    teile: list[tuple[str, int]] = field(default_factory=list)  # #98: bei „mehrere“ (Schlüssel, Bruttoteil in Cent)
    regel: bool | None = None  # True: Konto aus der Regel des Lieferanten
    hinweis: str | None = None  # #6: Hinweis ohne Einfluss auf die Stufe
    vermutet: bool = False  # #62: Schlüssel 511 nur vermutet (Ausland, keine Steuer, kein Hinweistext): nie „sicher“
    unscharf: bool = False  # #77: Lieferant nur über ein Namenswort mit Tippfehler erkannt: nie „sicher“

    def als_dict(self) -> dict:
        return {k: v for k, v in asdict(self).items() if v is not None and v != [] and k not in ("unscharf", "vermutet")}


def vereinheitlicht(schluessel: str) -> str:
    s = schluessel.strip()
    return VEREINHEITLICHT.get(s, s)


def _betrag(s: str) -> Decimal | None:
    s = s.strip().replace(".", "").replace(",", ".")
    return abs(Decimal(s)) if s else None


def _kontoblatt_zeilen(pfad: Path) -> list[dict[str, str]]:
    """Alle Zeilen des Kontoblatts nach der Kopfzeile, je Spalte aus `KOPF` ein Wert; ohne Kopfzeile ValueError."""
    zeilen = list(csv.reader(io.StringIO(Path(pfad).read_text(encoding="utf-8-sig")), delimiter=";"))
    start = next((i for i, z in enumerate(zeilen) if z[:len(KOPF)] == KOPF), None)
    if start is None:
        raise ValueError("Kontoblatt ohne Kopfzeile")
    return [dict(zip(KOPF, z + [""] * len(KOPF))) for z in zeilen[start + 1:]]


def lies_kontoblatt(pfad: Path) -> list[Buchung]:
    """Rechnungszeilen der Personenkonten (Kreditoren 70000–79999, Debitoren 10000–19999); keine Bankzahlungen."""
    ergebnis = []
    for b in _kontoblatt_zeilen(pfad):
        konto, gegen = int(b["Konto"] or 0), int(b["Gegenkonto"] or 0)
        if not (70000 <= konto <= 79999 or 10000 <= konto <= 19999) or not b["Belegfeld 1"].strip():
            continue
        if 1800 <= gegen <= 1899:  # Zahlung über die Bank, keine Rechnung
            continue
        d, m, j = b["Datum"].split(".")
        ergebnis.append(Buchung(konto, b["Beschriftung Konto"], gegen, vereinheitlicht(b["BU"]), f"{j}-{m}-{d}",
                                _betrag(b["Umsatz Soll"]) or _betrag(b["Umsatz Haben"]), normiert(b["Belegfeld 1"]),
                                b["Beschriftung Gegenkonto"].strip(), b["BU"].strip() == "A",
                                b["Buchungstext"].strip()))
    return ergebnis


def _kontenuebersicht(pfad: Path) -> dict[int, str]:
    """#435: Nummer → Name der Kreditoren aus der Kontenübersicht des DATEV-Kontoblatts (über der Kopfzeile, eingeleitet
    von „Konto:“); sie listet jedes Konto, auch ohne eine einzige Buchung. Ohne Übersicht leer."""
    zeilen = list(csv.reader(io.StringIO(Path(pfad).read_text(encoding="utf-8-sig")), delimiter=";"))
    ergebnis, drin = {}, False
    for z in zeilen:
        if z[:len(KOPF)] == KOPF:
            break
        if z[:1] == ["Konto:"]:
            drin = True
        elif drin and len(z) > 1 and z[0].strip().isdigit() and 70000 <= int(z[0]) <= 79999 and z[1].strip():
            ergebnis[int(z[0])] = z[1].strip()
    return ergebnis


def lies_kreditoren(pfad: Path) -> dict[int, str]:
    """#374: Nummer → Name aller Kreditoren im Kontoblatt, auch ohne Rechnungszeile und nur als Gegenkonto: Ihre Nummern
    sind vergeben, ihre Namen keine neuen Lieferanten."""
    kreditoren = _kontenuebersicht(pfad)  # #435: auch Kreditoren ganz ohne Buchung
    for b in _kontoblatt_zeilen(pfad):
        for spalte in ("Gegenkonto", "Konto"):
            nummer, name = int(b[spalte] or 0), b["Beschriftung " + spalte].strip()
            if 70000 <= nummer <= 79999 and (name or nummer not in kreditoren):
                kreditoren[nummer] = name
    return kreditoren


def namensschluessel(name: str) -> str:
    """#374: Name zum Vergleich auf Doppelte: ohne Groß-/Kleinschreibung, Satzzeichen, Akzente (ä wie ae) und
    Rechtsformen am Ende; bleibt sonst nichts übrig, zählt das letzte Wort doch."""
    text = name.casefold().translate(str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "&": " und ", "+": " und ", ".": None}))
    text = "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))
    text = " ".join(re.findall(r"[^\W_]+", text))
    woerter = re.sub(r"\b(\w) (?=\w\b)", r"\1", text).split()  # „e. K.“, „B. V.“
    while len(woerter) > 1 and woerter[-1] in NAMENSZUSAETZE:
        woerter.pop()
    return " ".join(woerter)


def ist_kursdifferenz(gegenkonto: int, name: str) -> bool:
    """#83: Buchung auf ein Konto der Währungsumrechnung; keine Rechnungszeile."""
    return gegenkonto in KURSDIFFERENZ_KONTEN or bool(KURSDIFFERENZ_NAME.search(name))


def ist_personenkonto(konto: int) -> bool:
    """#373: Debitor oder Kreditor (ab 10000); als Gegenkonto eine Umbuchung, kein Sachkonto für die Auswahl „Konto“."""
    return konto >= SACHKONTEN_BIS


def lerne(buchungen: list[Buchung]) -> Regelwerk:
    regeln, namen_datum = Regelwerk(), {}
    for b in buchungen:
        if ist_kursdifferenz(b.gegenkonto, b.gegenkonto_name) or ist_personenkonto(b.gegenkonto):
            continue
        if b.gegenkonto_name and b.datum >= namen_datum.get(b.gegenkonto, ""):
            namen_datum[b.gegenkonto] = b.datum
            regeln.gegenkonto_namen[b.gegenkonto] = b.gegenkonto_name
        if b.automatik:
            regeln.automatik.add(b.gegenkonto)
        l = regeln.setdefault(b.konto, Lieferant(b.name))
        l.anzahl += 1
        l.gegenkonten[b.gegenkonto] += 1
        l.schluessel[b.schluessel] += 1
        if b.brutto is not None:
            l.betraege.append(abs(b.brutto))
        for k in (("g", b.gegenkonto), ("s", b.schluessel)):
            l.zuletzt[k] = max(l.zuletzt.get(k, ""), b.datum)
    return regeln


def ergaenze_lieferanten(regeln: Regelwerk, namen: dict[int, str], vorgaben: dict) -> None:
    """#374/#424: Kreditoren ohne gelernte Buchung (in BuHa angelegt oder im Kontoblatt nur mit Zahlungen) ins Regelwerk
    aufnehmen, damit ihr Name erkannt wird: kein „Neuer Lieferant“ neben einem vorhandenen Kreditor. Konto und Steuer
    liefert die Regel; gibt es keine, bleiben sie zur Auswahl."""
    for konto, name in namen.items():
        if konto not in regeln and name:
            regeln[konto] = Lieferant(name)


def _haeufigster(zaehler: Counter, l: Lieferant, art: str):
    """Der häufigste Wert; bei Gleichstand der zuletzt gebuchte."""
    return max(zaehler, key=lambda w: (zaehler[w], l.zuletzt[(art, w)]))


def namenswoerter(name: str, ab: int = 3) -> set[str]:
    """Wörter ab `ab` Buchstaben (#2: drei, Kurznamen wie „MuP“), ohne Allerweltswörter."""
    return {w.lower() for w in re.findall(rf"[^\W\d_]{{{ab},}}", name)} - ALLERWELTSWOERTER


def lieferantenwoerter(name: str) -> set[str]:
    """#79: Namenswörter ohne Firmen-Beiwörter; bleibt nichts übrig, die Namenswörter unverändert."""
    woerter = namenswoerter(name)
    return woerter - FIRMENBEIWOERTER or woerter


def _wort(w: str) -> re.Pattern:
    """#2: Ein Wort mit drei Buchstaben trifft nur als ganzes Wort, längere auch als Teil eines Worts."""
    return re.compile(rf"\b{re.escape(w)}\b" if len(w) <= 3 else re.escape(w))


def _nahe(a: str, b: str) -> bool:
    """#77: Genau eine Abweichung: ein Buchstabe ersetzt, eingefügt, fehlend oder zwei benachbarte vertauscht."""
    if a == b or abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        falsch = [i for i, (x, y) in enumerate(zip(a, b)) if x != y]
        return len(falsch) == 1 or (len(falsch) == 2 and falsch[1] == falsch[0] + 1 and a[falsch[0]] == b[falsch[1]]
                                    and a[falsch[1]] == b[falsch[0]])
    kurz, lang = sorted((a, b), key=len)
    return any(lang[:i] + lang[i + 1:] == kurz for i in range(len(lang)))


def _tippfehler_treffer(woerter: set[str], text: str) -> int:
    """#77: Wie viele der langen Namenswörter stehen mit genau einer Abweichung im Text."""
    lang = [w for w in woerter if len(w) >= UNSCHARF_AB]
    if not lang:
        return 0
    laenge: dict[int, set[str]] = {}
    for t in set(re.findall(rf"[^\W\d_]{{{UNSCHARF_AB - 1},}}", text)):
        laenge.setdefault(len(t), set()).add(t)
    return sum(any(_nahe(w, t) for n in (len(w) - 1, len(w), len(w) + 1) for t in laenge.get(n, ())) for w in lang)


def _erkenne(regeln: Regelwerk, text: str, unscharf: bool = False, eigen: set[str] = frozenset()) -> tuple[int | None, bool]:
    """(Konto, mehrdeutig): das Konto mit den meisten Namenswörtern im Text, nur wenn es allein vorn liegt.
    unscharf (#77): zählt nur lange Namenswörter mit einem Tippfehler, nie eigene oder häufige Wörter (`eigen`)."""
    text = text.lower()
    if unscharf:
        punkte = Counter({k: _tippfehler_treffer(lieferantenwoerter(l.name) - eigen, text) for k, l in regeln.items()})
    else:
        punkte = Counter({k: sum(bool(_wort(w).search(text)) for w in lieferantenwoerter(l.name)) for k, l in regeln.items()})
    beste = [k for k, p in punkte.items() if p and p == max(punkte.values())]
    if len(beste) > 1:  # #76: Gleichstand: das Länderwort im Namen des Kontos, das der Text ebenfalls nennt, entscheidet
        land = {k: sum(bool(_wort(w).search(text)) for w in set(re.findall(r"[^\W\d_]{3,}", regeln[k].name.lower())) & LAENDERWOERTER)
                for k in beste}
        vorn = [k for k in beste if land[k] and land[k] == max(land.values())]
        beste = vorn if len(vorn) == 1 else beste
    return (beste[0], False) if len(beste) == 1 else (None, len(beste) > 1)


def _gleicher_name(regeln: Regelwerk, name: str) -> int | None:
    """#435: das einzige Konto, dessen Name genau wie der Aussteller geschrieben ist (`schreibweise`, Rechtsform zählt mit);
    löst Gleichstand der Namenswörter."""
    s = schreibweise(name)
    konten = [k for k, l in regeln.items() if s and schreibweise(l.name) == s]
    return konten[0] if len(konten) == 1 else None


def kuerzel(name: str) -> str | None:
    """#78: Anfangsbuchstaben der Namenswörter in ihrer Reihenfolge („Muster Werke GmbH“ → „MW“); nur bei zwei bis vier Wörtern."""
    woerter = [w for w in re.findall(r"[^\W\d_]{3,}", name) if w.lower() not in ALLERWELTSWOERTER]
    return "".join(w[0] for w in woerter).upper() if 2 <= len(woerter) <= 4 else None


def _erkenne_kuerzel(regeln: Regelwerk, text: str) -> tuple[int | None, bool]:
    """#78: (Konto, mehrdeutig): ein groß geschriebenes Kürzel als ganzes Wort im Text, das die Anfangsbuchstaben
    des Namens genau eines Kontos sind. Rechtsformen („AG“) zählen nie."""
    worte = {w for w in re.findall(r"\b[A-ZÄÖÜ]{2,4}\b", text) if w.lower() not in ALLERWELTSWOERTER | RECHTSFORMEN}
    konten = [k for k, l in regeln.items() if kuerzel(l.name) in worte]
    return (konten[0], False) if len(konten) == 1 else (None, len(konten) > 1)


# #84: Länderkennungen der USt-IdNr. im übrigen Gemeinschaftsgebiet (ohne DE: das ist meist die Nummer des Kunden;
# EU = One-Stop-Shop, XI = Nordirland, GB und CH sind Drittland).
EU_KENNUNGEN = frozenset("AT BE BG CY CZ DK EE EL ES FI FR HR HU IE IT LT LU LV MT NL PL PT RO SE SI SK".split())


def _schluessel_13b(a: Angaben) -> str:
    """#84: 506 = sonstige Leistung eines im übrigen Gemeinschaftsgebiet ansässigen Unternehmers (§ 13b Abs. 1 UStG),
    sonst 511 = im Ausland ansässiger Unternehmer (§ 13b Abs. 2 Nr. 1)."""
    kennung = (a.aussteller_steuernr or "").strip().upper()[:2]
    return "506" if kennung in EU_KENNUNGEN else "511"


def _schluessel_aus_beleg(a: Angaben) -> str | None:
    if a.hinweis == "13b":
        return _schluessel_13b(a)
    if a.steuer_fremd or a.hinweis == "eigenbeleg":  # #64: Steuer eines anderen Landes ist keine deutsche Vorsteuer; #361
        return ""
    saetze = _saetze(a)
    return {Decimal(19): "401", Decimal(7): "402"}.get(saetze[0]) if len(saetze) == 1 else None


def _saetze(a: Angaben) -> list[Decimal]:
    """Steuersätze des Belegs; 0 % zählt nur neben einem anderen Satz, dann als eigener steuerfreier Teil (#133)."""
    saetze = sorted(set(a.steuersaetze))
    return saetze if len(saetze) > 1 else [s for s in saetze if s != 0]


def _teile(a: Angaben) -> list[tuple[str, int]]:
    """#98: (Schlüssel, Bruttoteil in Cent) je Teil; keine bei einem Satz ohne festen Schlüssel, 13b, einem Teil ohne
    positiven Betrag, Beträgen nicht auf den Cent oder wenn die Teile nicht genau das Brutto ergeben."""
    schluessel = [SCHLUESSEL_SATZ.get(t.satz) for t in a.teile]
    if a.hinweis == "13b" or len(a.teile) < 2 or None in schluessel or a.brutto is None:
        return []
    werte = [w for t in a.teile for w in (t.netto, t.steuer)]
    if any(w != w.quantize(Decimal("0.01")) for w in werte) or any(t.netto + t.steuer <= 0 for t in a.teile):
        return []
    teile = [(k, int((t.netto + t.steuer) * 100)) for k, t in zip(schluessel, a.teile)]
    return teile if sum(c for _, c in teile) == int(abs(a.brutto) * 100) else []


def _ohne(text: str, eigene: set[str]) -> str:
    """Text ohne die eigenen Namenswörter: sie zählen nie als Treffer (#96)."""
    text = text.lower()
    for w in eigene:
        text = _wort(w).sub(" ", text)
    return text


def schreibweise(aussteller: str | None) -> str:
    """#2: Aussteller vereinheitlicht (klein, nur Buchstaben und Ziffern, einfache Leerzeichen)."""
    return " ".join(re.sub(r"[\W_]+", " ", (aussteller or "").lower()).split())


def bekannte_aussteller(entscheidungen: dict, angaben: dict, vorgaben: dict, regelzeiten: dict) -> dict:
    """#2: Schreibweise → (Konto, Gegenkonto, Schlüssel) aus der jüngsten Entscheidung je Schreibweise; ist für deren
    Konto eine Regel jünger, gelten Gegenkonto und Schlüssel der Regel. Belege ohne Aussteller tragen nichts bei."""
    juengste = {}
    for sha, (konto, gegenkonto, schluessel, zeit) in entscheidungen.items():
        s = schreibweise(angaben[sha].aussteller) if sha in angaben else ""
        if s and zeit >= juengste.get(s, ("",))[0]:  # Gleichstand: die später gelesene (Speicher.lese sortiert)
            juengste[s] = (zeit, konto, gegenkonto, schluessel)
    bekannt = {}
    for s, (zeit, konto, gegenkonto, schluessel) in juengste.items():
        if konto in vorgaben and regelzeiten.get(konto, "") > zeit:
            gegenkonto, schluessel = vorgaben[konto]
        bekannt[s] = (konto, gegenkonto, schluessel)
    return bekannt


def haeufige_woerter(regeln: Regelwerk, texte, anteil: float = 0.2, mindestens: int = 20) -> set[str]:
    """Namenswörter, die in mehr als `anteil` der Belegtexte stehen (etwa der eigene Ort); unter `mindestens` Texten keine."""
    texte = [t.lower() for t in texte]
    if len(texte) < mindestens:
        return set()
    woerter = set().union(*(lieferantenwoerter(l.name) for l in regeln.values()))
    return {w for w in woerter if sum(bool(_wort(w).search(t)) for t in texte) > anteil * len(texte)}


def geschaeftspartner(a: Angaben, eigen: set[str]) -> str:
    """#80: Der Aussteller; besteht sein Name nur aus eigenen Wörtern (eigene Ausgangsrechnung) und nennt der Beleg
    einen Empfänger, der Empfänger."""
    woerter = namenswoerter(a.aussteller or "")
    return a.empfaenger if woerter and woerter <= eigen and a.empfaenger else a.aussteller or ""


def schlage_vor(angaben: Angaben, regeln: Regelwerk, text: str = "", eigene=(),
                vorgaben: dict[int, tuple[int, str | None]] | None = None, haeufig=(),
                bekannt: dict[str, tuple[int, int, str | None]] | None = None, aufwand=AUFWAND_SKR04,
                firma: str = "") -> Vorschlag:
    """eigene: Namen und Anschrift aus [erkennung] empfaenger und anschrift; vorgaben: je Personenkonto die jüngste
    Regel (Gegenkonto, Schlüssel); haeufig: Wörter aus `haeufige_woerter`. Eigene und häufige Wörter zählen nie als
    Treffer. bekannt (#2): aus `bekannte_aussteller`; steht die Schreibweise des Ausstellers darin, gilt sie wie eine Regel.
    firma (#65): eigener Firmenname; nennt ihn der Beleg nicht, keine Vorsteuer (`_empfaenger`)."""
    v = Vorschlag(schluessel=_schluessel_aus_beleg(angaben), vermutet=bool(angaben.hinweis_vermutet))
    saetze = _saetze(angaben)
    if angaben.steuer_fremd and angaben.hinweis != "13b":
        v.gruende.append(FREMDE_STEUER)
    elif len(saetze) > 1 and angaben.hinweis != "13b":
        v.schluessel, v.saetze, v.teile = MEHRERE, saetze, _teile(angaben)
        if not v.teile:
            v.gruende.append(MEHRERE_SAETZE)
    wert = (bekannt or {}).get(schreibweise(angaben.aussteller))
    if wert:
        _wie_regel(v, wert[0], wert[1:], regeln.automatik)
        _anlagegut(v, angaben, regeln, text, aufwand)
        _empfaenger(v, angaben, text, firma)
        _eigenbeleg(v, angaben, regeln.automatik)
        v.sicher = not v.gruende
        return v
    eigen = set(haeufig).union(*map(namenswoerter, eigene))
    partner = geschaeftspartner(angaben, set(namenswoerter(firma)).union(*map(namenswoerter, eigene)))
    aussteller, beleg = _ohne(partner, eigen), _ohne(text, eigen)
    konto, mehrdeutig = _erkenne(regeln, aussteller)
    if mehrdeutig and (gleich := _gleicher_name(regeln, partner)) is not None:  # #435
        konto, mehrdeutig, v.unscharf = gleich, False, True  # nie „sicher“: ein Mensch sieht es einmal an
    if konto is None and not mehrdeutig and text:
        konto, mehrdeutig = _erkenne(regeln, beleg)
        if konto is not None:
            v.gruende.append(LIEFERANT_NUR_TEXT)
    if konto is None and not mehrdeutig:  # #77: erst ohne Treffer die Tippfehler-Toleranz, Aussteller vor Belegtext
        konto, mehrdeutig = _erkenne(regeln, aussteller, True, eigen)
        if konto is None and not mehrdeutig and text:
            konto, mehrdeutig = _erkenne(regeln, beleg, True, eigen)
            if konto is not None:
                v.gruende.append(LIEFERANT_NUR_TEXT)
        v.unscharf = konto is not None or mehrdeutig
    if konto is None:  # #78: zuletzt das Kürzel aus den Anfangsbuchstaben, nur im Aussteller; es löst auch Gleichstand im Text
        k2, md2 = _erkenne_kuerzel(regeln, partner)
        if k2 is not None or not mehrdeutig:
            konto, mehrdeutig = k2, md2
            v.unscharf = v.unscharf or konto is not None or mehrdeutig
    if konto is None:
        v.gruende.append(LIEFERANT_MEHRDEUTIG if mehrdeutig else LIEFERANT_UNBEKANNT)
    elif konto in (vorgaben or {}):
        _wie_regel(v, konto, vorgaben[konto], regeln.automatik)
    else:
        _nach_historie(v, konto, regeln[konto], regeln.automatik)
    _anlagegut(v, angaben, regeln, text, aufwand)
    _empfaenger(v, angaben, text, firma)
    _eigenbeleg(v, angaben, regeln.automatik)
    v.sicher = not v.gruende
    return v


def _nennt_firma(text: str, firma: str) -> bool:
    """#65: Der Name steht als ganze Wörter im Text (Groß/klein, Leer- und Satzzeichen egal), nicht nur in einer
    E-Mail- oder Web-Adresse, oder der Beleg nennt die USt-IdNr. des Kunden. Was wie eine Domain aussieht, aber zum
    Namen gehört („Co.KG“, „Beispiel.de GmbH“), zählt als Name."""
    text = ZEICHEN.sub(lambda m: html.unescape(m[0]), text)
    if KUNDEN_USTID.search(text):
        return True
    text = ADRESSE.sub(" ", text)
    domains = [m.span() for m in DOMAIN.finditer(text) if m[0].lower() not in firma.lower()]
    name = r"[\W_]*".join(map(re.escape, re.findall(r"[^\W_]+", firma)))
    for m in re.finditer(rf"(?<!\w){name}(?!\w)", text, re.I):
        i = bisect_right(domains, m.start(), key=lambda d: d[0])  # nur die letzte Domain davor kann den Treffer enthalten
        if not i or m.end() > domains[i - 1][1]:
            return True
    return False


def _empfaenger(v: Vorschlag, a: Angaben, text: str, firma: str) -> None:
    """#65: Vorsteuer nur bei Rechnung an die Firma (§ 15 Abs. 1, § 14 Abs. 4 Nr. 1 UStG); bis 250 € brutto braucht die
    Rechnung keinen Empfänger (§ 33 UStDV). Ohne Firmennamen, Text oder Brutto keine Aussage."""
    if not firma.strip() or not text.strip() or a.brutto is None or abs(a.brutto) <= KLEINBETRAG:
        return
    if v.schluessel in VORSTEUER and not _nennt_firma(text, firma):
        v.schluessel, v.saetze, v.teile = "", [], []
        v.gruende.append(NICHT_AN_FIRMA)


def _eigenbeleg(v: Vorschlag, a: Angaben, automatik: set[int]) -> None:
    """#361: Ein Eigenbeleg hat nie Vorsteuer, auch wenn der Lieferant sonst welche hat. Auf einem Automatikkonto zieht DATEV
    sie von selbst: das Konto muss der Betreiber prüfen."""
    if a.hinweis != "eigenbeleg":
        return
    v.gruende = [g for g in v.gruende if g != SCHLUESSEL_NEU]
    if v.gegenkonto in automatik:
        v.gruende.append(EIGENBELEG_AUTOMATIK)


def _anlagegut(v: Vorschlag, a: Angaben, regeln: Regelwerk, text: str, aufwand) -> None:
    """#6: Netto über 800 € auf einem Aufwandskonto → Grund „möglicherweise Anlagegut“; über 250 € nur Hinweis auf ein
    geringwertiges Wirtschaftsgut. Wiederkehrendes (Stichwort im Text oder mind. zwei frühere Buchungen des Lieferanten
    in gleicher Höhe) löst nichts aus."""
    if v.gegenkonto not in aufwand or a.netto is None or abs(a.netto) <= GWG_GRENZE or v.konto not in regeln:
        return
    if WIEDERKEHREND.search(text or ""):
        return
    if a.brutto is not None:
        b = abs(a.brutto)
        if sum(abs(x - b) <= b * GLEICHER_BETRAG for x in regeln[v.konto].betraege) >= 2:
            return
    if abs(a.netto) > ANLAGE_GRENZE:
        v.gruende.append(ANLAGEGUT)
    else:
        v.hinweis = GWG_HINWEIS


def _automatisch(v: Vorschlag, automatik: set[int]) -> bool:
    """#81: Auf einem Automatikkonto rechnet DATEV die Steuer selbst: kein Schlüssel, auch bei Satz im Beleg."""
    if v.gegenkonto in automatik and v.schluessel != MEHRERE:
        v.schluessel = ""
        return True
    return False


def _wie_regel(v: Vorschlag, konto: int, werte: tuple[int, str | None], automatik: set[int] = frozenset()) -> None:
    """Konto und Gegenkonto aus Regel bzw. Zuordnung; der Schlüssel aus dem Beleg hat Vorrang, außer auf einem
    Automatikkonto (#81)."""
    v.konto, (v.gegenkonto, schluessel), v.regel = konto, werte, True
    if not _automatisch(v, automatik) and v.schluessel is None:
        v.schluessel = schluessel


def stufe(v: Vorschlag, regeln: Regelwerk) -> tuple[str, str]:
    """(Stufe, Grund in Alltagssprache) nach festen Regeln: sicher nur mit Regel, wahrscheinlich gelernt ohne Gründe."""
    for grund in (NICHT_AN_FIRMA, EIGENBELEG_AUTOMATIK, ANLAGEGUT, FREMDE_STEUER):  # #65, #361, #6, #64: auch eine Regel macht einen solchen Beleg nicht sicher
        if grund in v.gruende:
            return "unsicher", texte_de.GRUENDE[grund]
    zusatz = f" · {v.hinweis}" if v.hinweis else ""
    if v.regel and not v.unscharf and not v.vermutet and (v.schluessel != MEHRERE or v.teile):
        return "sicher", texte_de.STUFE_REGEL + zusatz
    if not v.gruende:
        return "wahrscheinlich", texte_de.STUFE_GELERNT.format(n=regeln[v.konto].anzahl) + zusatz
    return "unsicher", texte_de.GRUENDE[min(v.gruende, key=REIHENFOLGE.index)]


def _nach_historie(v: Vorschlag, konto: int, l: Lieferant, automatik: set[int] = frozenset()) -> None:
    if not l.gegenkonten:  # #424: Kreditor ohne gelernte Buchung und ohne Regel: nur der Lieferant, der Rest bleibt zur Auswahl
        v.konto = konto
        v.gruende.append(ZU_WENIGE)
        return
    v.konto, v.gegenkonto = konto, _haeufigster(l.gegenkonten, l, "g")
    if l.anzahl < MIN_BUCHUNGEN:
        v.gruende.append(ZU_WENIGE)
    elif len(l.gegenkonten) > 1:
        v.gruende.append(GEGENKONTO_WECHSELT)
    if v.schluessel == MEHRERE or _automatisch(v, automatik):  # keine Ersatzwahl aus der Historie
        return
    if v.schluessel is not None:
        if v.schluessel not in l.schluessel:
            v.gruende.append(SCHLUESSEL_NEU)
        return
    v.schluessel = _haeufigster(l.schluessel, l, "s")
    if len(l.schluessel) > 1:
        v.gruende.append(SCHLUESSEL_WECHSELT)
