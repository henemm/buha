"""#492 (ADR-0051): Zahlungen, die einen Beleg haben, zu denen aber keine Buchung entsteht.

`kontieren` bucht nur Rechnungen und Gutschriften ab `[zuordnung] ab` (`im_zeitraum`). Hängt an einer Zahlung ein anderer
Beleg, gilt sie als belegt und stünde doch in keinem Paket. Nur lesend.
"""
from __future__ import annotations

import sqlite3
from datetime import date

from . import buchungen, zuordnung
from .auslesen import Angaben

FOLGT = "Buchung folgt"  # der nächste Lauf liest oder bucht den Beleg, nichts zu tun
VOR_START, OHNE_DATUM, UNBEKANNT = "Beleg vor dem Startdatum", "ohne Datum", "Art unbekannt"


def _tag(a: Angaben) -> str:
    return (a.datum or a.leistungsdatum or "")[:10]


def im_zeitraum(a: Angaben, ab: str | None) -> bool:
    """Bucht `kontieren` diesen Beleg?"""
    return bool(ab) and a.art in ("rechnung", "gutschrift") and _tag(a) >= ab


def _grund(a: Angaben | None, ab: str) -> str:
    if a is None or im_zeitraum(a, ab):
        return FOLGT
    if a.art not in ("rechnung", "gutschrift"):
        return UNBEKANNT
    return VOR_START if _tag(a) else OHNE_DATUM


def shas(pfad, tabelle: str) -> set[str]:
    if not pfad.is_file():
        return set()
    db = sqlite3.connect(f"{pfad.resolve().as_uri()}?mode=ro", uri=True, timeout=zuordnung.WARTEN)
    try:
        return {z[0] for z in db.execute(f"SELECT sha256 FROM {tabelle}")}
    finally:
        db.close()


def _belegt(pfad, ab: str, bis: str) -> list[tuple]:
    """Je geltender Zuordnung (Zahlung, Tag, Betrag, Gegenpartei, Zweck, Beleg, Regel), ohne durch DATEV gedeckte Zahlungen."""
    if not pfad.exists():
        return []
    db = zuordnung.lesend(pfad)
    try:
        da = {z[0] for z in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        if {"transaktion", "zuordnung"} - da:
            return []
        frei = " AND t.finom_id NOT IN (SELECT finom_id FROM datev_deckung)" if "datev_deckung" in da else ""
        return [tuple(z) for z in db.execute(
            "SELECT t.finom_id, substr(t.datum, 1, 10) AS tag, t.betrag, t.gegenpartei, t.zweck, z.sha256, z.regel "
            "FROM zuordnung z JOIN transaktion t ON t.finom_id = z.finom_id WHERE t.status = 'Completed' AND "
            f"t.waehrung = 'EUR' AND t.betrag != 0 AND tag BETWEEN ? AND ?{frei} ORDER BY tag, t.finom_id, z.sha256", (ab, bis))]
    finally:
        db.close()


def lies(k, von: date | str, bis: date | str) -> list[dict]:
    """Zahlungen von `von` bis `bis` (frühestens ab `[zuordnung] ab`), nach Tag, je mit `belege` [{sha256, grund}], die weder
    gebucht noch übergeben sind, und `sammel`. Eine Sammelzahlung zählt, sobald ein Beleg fehlt, sonst nur, wenn alle fehlen
    (Mail und Datei derselben Rechnung). Ohne buchungen.sqlite leer: dann bucht hier niemand."""
    daten = k.zustand_pfad.parent
    if not k.zuordnung_ab or not (daten / "buchungen.sqlite").is_file():
        return []
    je_zahlung: dict[str, dict] = {}
    for f, tag, betrag, gegen, zweck, sha, regel in _belegt(daten / "bewegungen.sqlite", max(str(von), k.zuordnung_ab), str(bis)):
        z = je_zahlung.setdefault(f, {"finom_id": f, "datum": tag, "betrag": betrag, "gegenpartei": gegen, "zweck": zweck,
                                      "sammel": False, "belege": []})
        z["belege"].append(sha)
        z["sammel"] |= regel.startswith("sammel")
    if not je_zahlung:
        return []
    gebucht = shas(daten / "buchungen.sqlite", "vorschlag") | shas(daten / "uebergaben.sqlite", "uebergabe_beleg")
    gebucht |= zuordnung.lies_bei_datev(daten / "bewegungen.sqlite")[0]  # #499: hat das Steuerbüro schon
    angaben, liste = buchungen.lies_angaben(daten / "bewegungen.sqlite"), []
    for z in je_zahlung.values():
        fehlt = [s for s in z["belege"] if s not in gebucht]
        if fehlt and (z["sammel"] or len(fehlt) == len(z["belege"])):
            liste.append({**z, "belege": [{"sha256": s, "grund": _grund(angaben.get(s), k.zuordnung_ab)} for s in fehlt]})
    return liste
