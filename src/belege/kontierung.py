"""Schlägt zu einem Beleg Personenkonto, Gegenkonto und Steuerschlüssel vor (#21).

Die Regeln entstehen zur Laufzeit aus einem DATEV-Kontoblatt (je Personenkonto Gegenkonten und Schlüssel);
ohne Modell und ohne Lieferantennamen im Code. Liest nur, schreibt nichts.
"""

from __future__ import annotations

import csv
import io
import re
from collections import Counter
from dataclasses import asdict, dataclass, field
from decimal import Decimal
from pathlib import Path

from . import texte_de
from .auslesen import Angaben
from .erkennung import normiert

KOPF = ["Konto", "Beschriftung Konto", "Datum", "BU", "Gegenkonto", "Beschriftung Gegenkonto", "Buchungstext",
        "Belegfeld 1", "Umsatz Soll", "Umsatz Haben"]
VEREINHEITLICHT = {"9": "401", "A": ""}  # 9 und 401 sind derselbe Steuerschlüssel; A: Automatikkonto, nichts einzutragen
ALLERWELTSWOERTER = {"gmbh", "deutschland", "germany", "europe", "international", "limited", "services"}
MIN_BUCHUNGEN = 2

LIEFERANT_UNBEKANNT = "Lieferant unbekannt"
LIEFERANT_MEHRDEUTIG = "Lieferant mehrdeutig"
LIEFERANT_NUR_TEXT = "Lieferant nur im Belegtext"
ZU_WENIGE = "zu wenige Buchungen"
GEGENKONTO_WECHSELT = "Gegenkonto wechselt"
SCHLUESSEL_NEU = "Steuerschlüssel neu für diesen Lieferanten"
SCHLUESSEL_WECHSELT = "Steuerschlüssel wechselt"
MEHRERE_SAETZE = "Beleg hat mehrere Steuersätze"
MEHRERE = "mehrere"
SCHLUESSEL_SATZ = {Decimal(19): "401", Decimal(7): "402", Decimal(0): ""}  # #98: Schlüssel je Teil
# Der erste Grund in dieser Reihenfolge ist der Stufengrund (#96)
REIHENFOLGE = (LIEFERANT_MEHRDEUTIG, LIEFERANT_UNBEKANNT, MEHRERE_SAETZE, LIEFERANT_NUR_TEXT, ZU_WENIGE, GEGENKONTO_WECHSELT,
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


@dataclass
class Lieferant:
    name: str
    anzahl: int = 0
    gegenkonten: Counter = field(default_factory=Counter)
    schluessel: Counter = field(default_factory=Counter)
    zuletzt: dict = field(default_factory=dict)  # Gegenkonto bzw. Schlüssel → letztes Buchungsdatum


class Regelwerk(dict[int, Lieferant]):
    """Je Personenkonto ein Lieferant; dazu je Gegenkonto der zuletzt gebuchte Name."""

    def __init__(self):
        super().__init__()
        self.gegenkonto_namen: dict[int, str] = {}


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

    def als_dict(self) -> dict:
        return {k: v for k, v in asdict(self).items() if v is not None and v != []}


def vereinheitlicht(schluessel: str) -> str:
    s = schluessel.strip()
    return VEREINHEITLICHT.get(s, s)


def _betrag(s: str) -> Decimal | None:
    s = s.strip().replace(".", "").replace(",", ".")
    return abs(Decimal(s)) if s else None


def lies_kontoblatt(pfad: Path) -> list[Buchung]:
    """Rechnungszeilen der Personenkonten (Kreditoren 70000–79999, Debitoren 10000–19999); keine Bankzahlungen."""
    zeilen = list(csv.reader(io.StringIO(Path(pfad).read_text(encoding="utf-8-sig")), delimiter=";"))
    start = next((i for i, z in enumerate(zeilen) if z[:len(KOPF)] == KOPF), None)
    if start is None:
        raise ValueError("Kontoblatt ohne Kopfzeile")
    start += 1
    ergebnis = []
    for z in zeilen[start:]:
        b = dict(zip(KOPF, z + [""] * len(KOPF)))
        konto, gegen = int(b["Konto"] or 0), int(b["Gegenkonto"] or 0)
        if not (70000 <= konto <= 79999 or 10000 <= konto <= 19999) or not b["Belegfeld 1"].strip():
            continue
        if 1800 <= gegen <= 1899:  # Zahlung über die Bank, keine Rechnung
            continue
        d, m, j = b["Datum"].split(".")
        ergebnis.append(Buchung(konto, b["Beschriftung Konto"], gegen, vereinheitlicht(b["BU"]), f"{j}-{m}-{d}",
                                _betrag(b["Umsatz Soll"]) or _betrag(b["Umsatz Haben"]), normiert(b["Belegfeld 1"]),
                                b["Beschriftung Gegenkonto"].strip()))
    return ergebnis


def lerne(buchungen: list[Buchung]) -> Regelwerk:
    regeln, namen_datum = Regelwerk(), {}
    for b in buchungen:
        if b.gegenkonto_name and b.datum >= namen_datum.get(b.gegenkonto, ""):
            namen_datum[b.gegenkonto] = b.datum
            regeln.gegenkonto_namen[b.gegenkonto] = b.gegenkonto_name
        l = regeln.setdefault(b.konto, Lieferant(b.name))
        l.anzahl += 1
        l.gegenkonten[b.gegenkonto] += 1
        l.schluessel[b.schluessel] += 1
        for k in (("g", b.gegenkonto), ("s", b.schluessel)):
            l.zuletzt[k] = max(l.zuletzt.get(k, ""), b.datum)
    return regeln


def _haeufigster(zaehler: Counter, l: Lieferant, art: str):
    """Der häufigste Wert; bei Gleichstand der zuletzt gebuchte."""
    return max(zaehler, key=lambda w: (zaehler[w], l.zuletzt[(art, w)]))


def namenswoerter(name: str) -> set[str]:
    return {w.lower() for w in re.findall(r"[^\W\d_]{4,}", name)} - ALLERWELTSWOERTER


def _erkenne(regeln: Regelwerk, text: str) -> tuple[int | None, bool]:
    """(Konto, mehrdeutig): das Konto mit den meisten Namenswörtern im Text, nur wenn es allein vorn liegt."""
    text = text.lower()
    punkte = Counter({k: sum(w in text for w in namenswoerter(l.name)) for k, l in regeln.items()})
    beste = [k for k, p in punkte.items() if p and p == max(punkte.values())]
    return (beste[0], False) if len(beste) == 1 else (None, len(beste) > 1)


def _schluessel_aus_beleg(a: Angaben) -> str | None:
    if a.hinweis == "13b":
        return "511"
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
        text = text.replace(w, " ")
    return text


def haeufige_woerter(regeln: Regelwerk, texte, anteil: float = 0.2, mindestens: int = 20) -> set[str]:
    """Namenswörter, die in mehr als `anteil` der Belegtexte stehen (etwa der eigene Ort); unter `mindestens` Texten keine."""
    texte = [t.lower() for t in texte]
    if len(texte) < mindestens:
        return set()
    woerter = set().union(*(namenswoerter(l.name) for l in regeln.values()))
    return {w for w in woerter if sum(w in t for t in texte) > anteil * len(texte)}


def schlage_vor(angaben: Angaben, regeln: Regelwerk, text: str = "", eigene=(),
                vorgaben: dict[int, tuple[int, str | None]] | None = None, haeufig=()) -> Vorschlag:
    """eigene: Namen aus [erkennung] empfaenger; vorgaben: je Personenkonto die jüngste Regel (Gegenkonto, Schlüssel);
    haeufig: Wörter aus `haeufige_woerter`. Eigene und häufige Wörter zählen nie als Treffer."""
    v = Vorschlag(schluessel=_schluessel_aus_beleg(angaben))
    saetze = _saetze(angaben)
    if len(saetze) > 1 and angaben.hinweis != "13b":
        v.schluessel, v.saetze, v.teile = MEHRERE, saetze, _teile(angaben)
        if not v.teile:
            v.gruende.append(MEHRERE_SAETZE)
    eigen = set(haeufig).union(*map(namenswoerter, eigene))
    konto, mehrdeutig = _erkenne(regeln, _ohne(angaben.aussteller or "", eigen))
    if konto is None and not mehrdeutig and text:
        konto, mehrdeutig = _erkenne(regeln, _ohne(text, eigen))
        if konto is not None:
            v.gruende.append(LIEFERANT_NUR_TEXT)
    if konto is None:
        v.gruende.append(LIEFERANT_MEHRDEUTIG if mehrdeutig else LIEFERANT_UNBEKANNT)
    elif konto in (vorgaben or {}):
        v.konto, (v.gegenkonto, schluessel), v.regel = konto, vorgaben[konto], True
        if v.schluessel is None:
            v.schluessel = schluessel
    else:
        _nach_historie(v, konto, regeln[konto])
    v.sicher = not v.gruende
    return v


def stufe(v: Vorschlag, regeln: Regelwerk) -> tuple[str, str]:
    """(Stufe, Grund in Alltagssprache) nach festen Regeln: sicher nur mit Regel, wahrscheinlich gelernt ohne Gründe."""
    if v.regel and (v.schluessel != MEHRERE or v.teile):
        return "sicher", texte_de.STUFE_REGEL
    if not v.gruende:
        return "wahrscheinlich", texte_de.STUFE_GELERNT.format(n=regeln[v.konto].anzahl)
    return "unsicher", texte_de.GRUENDE[min(v.gruende, key=REIHENFOLGE.index)]


def _nach_historie(v: Vorschlag, konto: int, l: Lieferant) -> None:
    v.konto, v.gegenkonto = konto, _haeufigster(l.gegenkonten, l, "g")
    if l.anzahl < MIN_BUCHUNGEN:
        v.gruende.append(ZU_WENIGE)
    elif len(l.gegenkonten) > 1:
        v.gruende.append(GEGENKONTO_WECHSELT)
    if v.schluessel == MEHRERE:  # keine Ersatzwahl aus der Historie
        return
    if v.schluessel is not None:
        if v.schluessel not in l.schluessel:
            v.gruende.append(SCHLUESSEL_NEU)
        return
    v.schluessel = _haeufigster(l.schluessel, l, "s")
    if len(l.schluessel) > 1:
        v.gruende.append(SCHLUESSEL_WECHSELT)
