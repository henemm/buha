"""Deutet einen kurzen Hinweis des Betreibers („Software“) zu Gegenkonto und Steuerschlüssel (#15, ADR-0016).

Regel vor Modell: ein Wörterbuch aus den Kontobezeichnungen und den früheren Hinweisen, kein Sprachmodell. Liest nur.
Regeln: docs/specs/fast/hinweistext-beim-pruefen.md.
"""
from __future__ import annotations

import re
import unicodedata
from collections import Counter
from typing import NamedTuple

from .kontierung import ALLERWELTSWOERTER

FRUEHER, KONTONAME = "frueher", "kontoname"
_FALTEN = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss"})
FUELLWOERTER = {w.translate(_FALTEN) for w in ALLERWELTSWOERTER} | {"kosten", "konto"}
MAX_LAENGE = 80  # Zeichen eines Hinweises nach dem Trimmen
_ANFANG_AB = 5  # ab so vielen Buchstaben trifft ein Wort auch über den Wortanfang


class Deutung(NamedTuple):
    konto: int | None = None
    schluessel: str | None = None
    quelle: str | None = None  # FRUEHER, KONTONAME oder ohne Deutung None
    mehrdeutig: bool = False


def woerter(text: str) -> frozenset[str]:
    """NFC (zerlegte Umlaute wie zusammengesetzte), kleingeschrieben, ä/ö/ü/ß gefaltet, Wörter ab 3 Buchstaben, ohne
    Füllwörter."""
    text = unicodedata.normalize("NFC", text).lower().translate(_FALTEN)
    return frozenset(re.findall(r"[^\W\d_]{3,}", text)) - FUELLWOERTER


def _passt(a: str, b: str) -> bool:
    return a == b or (min(len(a), len(b)) >= _ANFANG_AB and (a.startswith(b) or b.startswith(a)))


def _schluessel(liste: list[str | None]) -> str | None:
    """Der häufigste Schlüssel, bei Gleichstand der jüngste (zuletzt in der Liste); ohne Schlüssel None."""
    liste = [s for s in liste if s is not None]
    if not liste:
        return None
    zahl = Counter(liste)
    return max(zahl, key=lambda s: (zahl[s], max(i for i, x in enumerate(liste) if x == s)))


def deute(text: str, konten: dict[int, str], fruehere: list[tuple[str, int]],
          schluessel_je_konto: dict[int, list[str | None]]) -> Deutung:
    """konten: {Gegenkonto: Bezeichnung}; fruehere: [(Hinweis, Gegenkonto)] und schluessel_je_konto: {Gegenkonto:
    [Schlüssel]}, beide älteste zuerst. Zuerst das Konto früherer Hinweise mit denselben Wörtern (waren es verschiedene Konten: mehrdeutig), sonst das Konto, dessen
    Bezeichnung allein die meisten Wörter trifft; bei Gleichstand keine Deutung (mehrdeutig). Nie raten."""
    eigene = woerter(text)
    if not eigene:
        return Deutung()
    fruehere_konten = {g for h, g in fruehere if woerter(h) == eigene}
    if len(fruehere_konten) > 1:  # #85: derselbe Hinweis führte schon zu verschiedenen Konten, also nicht raten
        return Deutung(mehrdeutig=True)
    konto = next(iter(fruehere_konten), None)
    quelle = FRUEHER
    if konto is None:
        punkte = {k: sum(any(_passt(w, b) for b in woerter(name)) for w in eigene) for k, name in konten.items()}
        beste = max(punkte.values(), default=0)
        sieger = [k for k, p in punkte.items() if p == beste] if beste else []
        if len(sieger) != 1:
            return Deutung(mehrdeutig=len(sieger) > 1)
        konto, quelle = sieger[0], KONTONAME
    return Deutung(konto, _schluessel(schluessel_je_konto.get(konto, [])), quelle)
