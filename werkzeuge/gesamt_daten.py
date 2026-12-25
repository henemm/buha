"""Gesamtprüfung am DATEV-Bestand (#51), Eingaben und Datenklassen; Aufruf über gesamt_messen.py.

Liest Belege (Ordner oder ZIP) und die Rechnungen des Kontoblatts; die Vergleiche stehen in gesamt_schritte.py.
"""
import csv
import hashlib
import io
import logging
import os
import zipfile
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from typing import NamedTuple

import auslesen_messen as am
from belege import kontierung
from belege.auslesen import Angaben, lies
from belege.buchungen import DEBITOREN
from belege.cli import _belegtext
from belege.erkennung import Regeln

AUSLESEN, ZUORDNEN, VORSCHLAG, HINWEIS, PAKET = ("Auslesen", "Zuordnen", "Buchungsvorschlag", "Hinweistext", "Quartalspaket")
ZIELE = {AUSLESEN: (0.95, "je Angabe mindestens 95 % richtig"), ZUORDNEN: (0.98, "Genauigkeit mindestens 98 %"),
         VORSCHLAG: (0.95, "mindestens 95 % der sicheren und wahrscheinlichen richtig"),
         HINWEIS: (0.95, "mindestens 95 % der gedeuteten richtig"),
         PAKET: (0.95, "mindestens 95 % gebucht wie vom Steuerbüro")}
GRUPPEN = ("Barbeleg", "privat bezahlt", "Gutschrift", "Fremdwährung", "§ 13b", "mehrere Steuersätze")
logging.getLogger("pypdf").setLevel(logging.CRITICAL)  # Warnungen zu kaputten PDFs gehören nicht auf den Bildschirm


class Beleg(NamedTuple):
    dateiname: str  # Pfad im Ordner bzw. ZIP
    sha256: str
    angaben: Angaben
    text: str
    suchtext: str
    format: str = ""  # nur für `buchungen.zeile`


class Zeile(NamedTuple):
    buchung: kontierung.Buchung
    bu: str  # Schlüssel wie im Kontoblatt
    soll: bool

    @property
    def betrag(self) -> Decimal:
        return self.buchung.brutto or Decimal(0)  # `lies_kontoblatt` nennt bei 0,00 keinen


@dataclass
class Rechnung:
    """Alle Kontoblattzeilen mit gleichem Personenkonto, Belegfeld 1 und Datum; `summe`: Haben minus Soll."""
    konto: int
    nummer: str
    datum: str
    zeilen: list[Zeile]

    def __post_init__(self):
        self.summe = sum(-z.betrag if z.soll else z.betrag for z in self.zeilen)
        self.brutto = abs(self.summe)

    def als_dict(self, bu: str = "") -> dict:
        return {"nummer": self.nummer, "name": self.zeilen[0].buchung.name, "datum": self.datum, "brutto": self.brutto,
                "bu": bu, "rechnung": self}


@dataclass
class Fall:
    """Ein Beleg mit Buchung und dem Vorschlag dazu."""
    beleg: Beleg
    rechnung: Rechnung
    vorschlag: kontierung.Vorschlag
    stufe: tuple[str, str]
    bar: bool
    karte: bool

    @property
    def fremd(self) -> bool:
        return (self.beleg.angaben.waehrung or "EUR") != "EUR"

    def gruppen(self) -> list[str]:
        """Sonderfälle nach Lesung oder Kontoblatt, damit auch übersehene in ihrer Gruppe stehen."""
        a, r = self.beleg.angaben, self.rechnung
        steuer = {am.SCHLUESSEL.get(z.bu) for z in r.zeilen} - {None}
        gegen = r.summe > 0 if r.konto in DEBITOREN else r.summe < 0
        trifft = (self.bar, self.bar or self.karte, a.art == "gutschrift" or gegen, self.fremd,
                  a.hinweis == "13b" or "13b" in steuer, len(a.steuersaetze) > 1 or len(steuer) > 1)
        return [gruppe for gruppe, ja in zip(GRUPPEN, trifft) if ja]


@dataclass
class Schritt:
    ziel: str
    zaehler: Counter
    quote: float | None
    abdeckung: float | None
    urteil: str


@dataclass
class Gruppe:
    faelle: dict[str, str] = field(default_factory=dict)

    @property
    def urteil(self) -> str:
        werte = set(self.faelle.values())
        return ("nicht belegbar" if not werte else "mit Abweichung" if "falsch" in werte
                else "ohne Abweichung (alle offen)" if werte == {"offen"} else "ohne Abweichung")


class Abweichung(NamedTuple):
    schritt: str
    ursache: str
    datei: str
    werte: str


@dataclass
class Ergebnis:
    belege: int
    unlesbar: list[str]
    schritte: dict[str, Schritt] = field(default_factory=dict)
    angaben: dict[str, Counter] = field(default_factory=lambda: {n: Counter() for n in am.ANGABEN})
    nicht_vergleichbar: Counter = field(default_factory=Counter)
    gruppen: dict[str, dict[str, Gruppe]] = field(
        default_factory=lambda: {s: {g: Gruppe() for g in GRUPPEN} for s in (VORSCHLAG, PAKET)})
    abweichungen: list[Abweichung] = field(default_factory=list)
    offen: dict[str, dict[str, str]] = field(default_factory=lambda: {ZUORDNEN: {}, VORSCHLAG: {}, PAKET: {}})
    uneinheitlich: dict[str, dict[str, str]] = field(default_factory=lambda: {VORSCHLAG: {}, PAKET: {}})
    ohne_buchung: Counter = field(default_factory=Counter)
    ohne_beleg: int = 0
    luecken: Counter = field(default_factory=Counter)

    def schliesse(self, schritt: str, zaehler: Counter, anteile=None, naeherung: bool = False) -> None:
        """Quote, Abdeckung und Urteil eines Schritts; `anteile`: (Quote, Abdeckung), wenn sie anders gerechnet sind."""
        gemessen = zaehler["richtig"] + zaehler["falsch"]
        quote, abdeckung = anteile or (anteil(zaehler["richtig"], gemessen), anteil(gemessen, zaehler.total()))
        grenze, ziel = ZIELE[schritt]
        urteil = "nicht belegbar"
        if quote is not None:
            urteil = ("nicht erreicht" if quote < grenze else "erreicht" if abdeckung >= 0.5
                      else "erreicht, aber nur für einen kleinen Teil der Belege")
            urteil = f"nicht belegbar (Näherung: {urteil})" if naeherung else urteil
        self.schritte[schritt] = Schritt(ziel, zaehler, quote, abdeckung, urteil)

    def zaehle(self, schritt: str, fall: Fall, urteil: str) -> None:
        for gruppe in fall.gruppen():
            self.gruppen[schritt][gruppe].faelle[fall.beleg.dateiname] = urteil


def anteil(teil: int, ganz: int) -> float | None:
    return teil / ganz if ganz else None


# ---- Eingaben ----------------------------------------------------------------------------------------------------

def lies_dateien(quelle: Path) -> dict[str, bytes]:
    """Name → Inhalt, nach Namen sortiert; ohne versteckte Dateien, gleicher Inhalt nur einmal. Ein Name, der im ZIP
    mehrfach vorkommt, bekommt ab dem zweiten Inhalt eine Nummer: „beleg (2).pdf“."""
    if quelle.is_dir():
        alle = [(p.relative_to(quelle).as_posix(), p.read_bytes()) for p in quelle.rglob("*") if p.is_file()]
    else:
        with zipfile.ZipFile(quelle) as z:
            alle = [(i.filename, z.read(i)) for i in z.infolist() if not i.is_dir()]
    ergebnis, gesehen = {}, set()
    for name, daten in sorted(alle, key=lambda x: x[0]):
        sha = hashlib.sha256(daten).hexdigest()
        if sha in gesehen or any(teil.startswith((".", "__MACOSX")) for teil in name.split("/")):
            continue
        gesehen.add(sha)
        (stamm, endung), nr = os.path.splitext(name), 2
        while name in ergebnis:
            name, nr = f"{stamm} ({nr}){endung}", nr + 1
        ergebnis[name] = daten
    return ergebnis


def lies_beleg(name: str, daten: bytes, regeln: Regeln) -> Beleg:
    kurz = Path(name).name
    return Beleg(name, hashlib.sha256(daten).hexdigest(), lies(daten, kurz, regeln), _belegtext(daten, kurz),
                 am._suchtext(daten, name))


def kontozeilen(blatt: Path, bank: bool) -> list[dict]:
    """Kontoblattzeilen mit Seite, gefiltert wie `lies_kontoblatt` bzw. (bank) `bankzahlungen`; beide nennen sie nicht.
    Ein negativer Betrag (Generalumkehr) steht auf der anderen Seite."""
    zeilen = list(csv.reader(io.StringIO(blatt.read_text(encoding="utf-8-sig")), delimiter=";"))
    start = next(i for i, z in enumerate(zeilen) if z[:len(am.KOPF)] == am.KOPF) + 1
    ergebnis = []
    for z in zeilen[start:]:
        b = dict(zip(am.KOPF, z + [""] * len(am.KOPF)))
        konto, gegen = int(b["Konto"] or 0), int(b["Gegenkonto"] or 0)
        person = 70000 <= konto <= 79999 or 10000 <= konto <= 19999
        if person and b["Belegfeld 1"].strip() and (1800 <= gegen <= 1899) == bank:
            seite = "Umsatz Soll" if am._betrag(b["Umsatz Soll"]) else "Umsatz Haben"
            ergebnis.append({**b, "soll": (seite == "Umsatz Soll") != b[seite].strip().startswith("-")})
    return ergebnis


def lies_rechnungen(blatt: Path) -> list[Rechnung]:
    """Kursdifferenzen sind keine Rechnung und nie das Gegenstück eines Belegs (#87)."""
    gruppen = defaultdict(list)
    for b, roh in zip(kontierung.lies_kontoblatt(blatt), kontozeilen(blatt, bank=False), strict=True):
        if not _kursdifferenz(roh):
            gruppen[(b.konto, b.nummer, b.datum)].append(Zeile(b, roh["BU"].strip(), roh["soll"]))
    return [Rechnung(*schluessel, zeilen) for schluessel, zeilen in gruppen.items()]


KURSDIFFERENZ_KONTEN = {2150, 2660, 4840, 6880}  # SKR03: Aufwand, Ertrag; SKR04: Ertrag, Aufwand


def _kursdifferenz(zeile: dict) -> bool:
    return int(zeile["Gegenkonto"] or 0) in KURSDIFFERENZ_KONTEN or "kursdifferenz" in zeile["Beschriftung Gegenkonto"].lower()
