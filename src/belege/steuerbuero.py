"""Buchungen des Steuerbüros als Kontext fürs Gespräch mit Claude (#471, ADR-0050).

Aus dem DATEV-Kontoblatt (ADR-0002: nur Lernmaterial) entstehen, ohne Modell und deterministisch, zwei Teile: alle Buchungen
desselben Lieferanten (neueste zuerst) und eine Übersicht je Gegenkonto (Name, Steuerschlüssel mit Zahl, Zahl der Buchungen,
einige Beispiele „Lieferant: Buchungstext“). Konten, deren Beispiele zu Wörtern aus den Nachrichten des Betreibers passen,
stehen vorn. Beide Teile sind in der Länge begrenzt; was fehlt, wird als Zahl genannt. Liest nur.
"""
from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from .kontierung import ALLERWELTSWOERTER, Buchung, lies_kontoblatt

LIEFERANT_MAX = 3000  # Zeichen für die Buchungen desselben Lieferanten
KONTEN_MAX = 9000  # Zeichen für die Übersicht je Konto
BEISPIELE = 3  # Beispiele je Konto
STAMM = 4  # gleiche Anfangsbuchstaben, ab denen ein Wort des Betreibers ein Beispiel trifft („Laden“ ~ „Ladevorgang“)
_FUELLWOERTER = ALLERWELTSWOERTER | {"auch", "hier", "handelt", "sich", "allerdings", "eine", "einer", "eines", "einem",
                                     "einen", "ist", "sind", "war", "wird", "wurde", "nicht", "aber", "noch", "schon",
                                     "bitte", "danke", "diese", "dieser", "dieses", "dass", "wie", "was", "wer", "oder",
                                     "immer", "wieder", "genau", "also", "denn", "doch", "nur", "sehr", "mal", "bisher",
                                     "buchen", "gebucht", "buchung", "konto", "steuer", "rechnung", "beleg"}

_zwischenspeicher: dict[Path, tuple[tuple[int, int], list[Buchung]]] = {}


def lade(pfad: Path | None) -> list[Buchung]:
    """Die Buchungen des Kontoblatts, neu gelesen nur, wenn sich die Datei ändert; fehlt sie oder ist sie unlesbar: []."""
    if pfad is None:
        return []
    try:
        st = Path(pfad).stat()
        stand = (st.st_mtime_ns, st.st_size)
        alt = _zwischenspeicher.get(Path(pfad))
        if alt and alt[0] == stand:
            return alt[1]
        buchungen = lies_kontoblatt(Path(pfad))
    except (OSError, ValueError, ArithmeticError):  # ArithmeticError: unlesbarer Betrag (decimal.InvalidOperation)
        return []
    _zwischenspeicher[Path(pfad)] = (stand, buchungen)
    return buchungen


def _woerter(text: str) -> set[str]:
    return {w for w in re.findall(r"[^\W\d_]+", text.casefold()) if len(w) >= STAMM and w not in _FUELLWOERTER}


def _trifft(hinweis: set[str], text: str) -> int:
    """Zahl der Wörter des Betreibers, die ein Wort im Text mit gleichem Anfang (mindestens `STAMM` Buchstaben) treffen."""
    anfaenge = {w[:STAMM] for w in _woerter(text)}
    return sum(h[:STAMM] in anfaenge for h in hinweis)


def kontext(buchungen: list[Buchung], lieferant: int | None, hinweise: list[str]) -> dict:
    """{"lieferant": Buchungen dieses Personenkontos, neueste zuerst; "konten": Übersicht je Gegenkonto, passende zuerst,
    dann die häufigsten, bei Gleichstand nach Nummer}. Unabhängig von der Reihenfolge der Eingabe."""
    reihe = sorted(buchungen, key=lambda b: (b.datum, b.konto, b.gegenkonto, b.schluessel, b.text, b.nummer), reverse=True)
    eigene = [{"datum": b.datum, "konto": b.gegenkonto, "name": b.gegenkonto_name, "schluessel": b.schluessel,
               "text": b.text, "brutto": None if b.brutto is None else str(b.brutto)}
              for b in reihe if lieferant is not None and b.konto == lieferant]
    hinweis = set().union(*(_woerter(h) for h in hinweise)) if hinweise else set()
    je_konto: dict[int, list[Buchung]] = defaultdict(list)
    for b in reihe:
        je_konto[b.gegenkonto].append(b)
    konten = []
    for nummer, liste in je_konto.items():
        beispiele = list(dict.fromkeys(f"{b.name}: {b.text}" if b.text else b.name for b in liste))
        treffer = {s: _trifft(hinweis, s) for s in beispiele} if hinweis else {}
        beispiele.sort(key=lambda s: -treffer.get(s, 0))  # stabil: sonst neueste zuerst
        name = next((b.gegenkonto_name for b in liste if b.gegenkonto_name), "")
        punkte = max(treffer.values(), default=0) + (_trifft(hinweis, name) if hinweis else 0)
        konten.append((punkte, {"konto": nummer, "name": name, "anzahl": len(liste),
                                "steuer": dict(sorted(Counter(b.schluessel for b in liste).items())),
                                "beispiele": beispiele[:BEISPIELE]}))
    konten.sort(key=lambda p: (-p[0], -p[1]["anzahl"], p[1]["konto"]))
    return {"lieferant": eigene, "konten": [k for _, k in konten]}


def _begrenzt(eintraege: list[dict], grenze: int) -> list[str]:
    """Ganze Zeilen „- {JSON}“ bis zur Grenze; was nicht passt, als „- … weitere N“."""
    zeilen, laenge = [], 0
    for i, e in enumerate(eintraege):
        z = "- " + json.dumps(e, ensure_ascii=False)
        if laenge + len(z) + 1 > grenze:
            return zeilen + [f"- … weitere {len(eintraege) - i}"]
        zeilen.append(z)
        laenge += len(z) + 1
    return zeilen


def zeilen(stb: dict) -> list[str]:
    """Die Zeilen für die Eingabe an Claude, zusammen höchstens `LIEFERANT_MAX` + `KONTEN_MAX` Zeichen und zwei Überschriften."""
    return ["Buchungen des Steuerbüros für diesen Lieferanten (neueste zuerst):" if stb["lieferant"] else
            "Buchungen des Steuerbüros für diesen Lieferanten: keine", *_begrenzt(stb["lieferant"], LIEFERANT_MAX),
            "Buchungen des Steuerbüros je Konto (Steuerschlüssel mit Zahl, Beispiele „Lieferant: Buchungstext“):",
            *_begrenzt(stb["konten"], KONTEN_MAX)]
