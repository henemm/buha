"""Hinweis zu einer Zahlung ohne Beleg (#205): Regel zum Vorschlag, Stand und Verlauf in `bewegungen.sqlite`.

Regel vor Modell, nie raten: was keine Regel eindeutig trifft, bleibt auf „wartet“ (#206). Die Tabelle wird nur
ergänzt, nie geändert. Regeln: docs/specs/fast/hinweis-zahlung.md.
"""
from __future__ import annotations

import json
import re
import sqlite3
import unicodedata
from pathlib import Path

from . import texte_de, zuordnung
from .eingang import nachsuche
from .hinweis import _FALTEN
from .zuordnung import PROGRAMM

TEXT_MAX = 500  # Zeichen eines Hinweises nach dem Trimmen
TABELLE = ("CREATE TABLE IF NOT EXISTS zahlung_hinweis (nr INTEGER PRIMARY KEY AUTOINCREMENT, finom_id TEXT NOT NULL, "
           "art TEXT NOT NULL, text TEXT NOT NULL, aktion TEXT, bezug INTEGER, zeitpunkt TEXT NOT NULL, "
           "programm TEXT NOT NULL)")
ADRESSE = re.compile(r"[a-z0-9._%+-]+@(?:[a-z0-9-]+\.)+[a-z]{2,63}")  # #158: dasselbe Muster wie der Belegquelle-Knopf
_ADRESSE_GROSS = re.compile(ADRESSE.pattern, re.IGNORECASE)
ADRESSE_MAX = 254
_IMMER = {"immer", "alle", "jede", "jeden", "jedes", "stets", "monatlich", "regelmaessig"}
_STAND = {"hinweis": "wartet", "vorschlag": "vorschlag", "uebernommen": "erledigt", "verworfen": "verworfen"}


def _finanzamt(w: str) -> bool:
    return (w in ("finanzamt", "finanzkasse", "steuerkasse") or w.endswith(("steuer", "steuern"))
            or w.startswith(("steuerzahlung", "steuervorauszahlung", "steuernachzahlung", "steuererstattung")))


_GRUENDE = {"finanzamt": _finanzamt, "privat": lambda w: w.startswith("privat"),
            "bankgebuehr": lambda w: w.startswith(("bankgebuehr", "kontogebuehr", "kartengebuehr", "kontofuehrung")),
            "umbuchung": lambda w: w.startswith(("umbuchung", "uebertrag"))}


def _treffer(woerter: list[str]) -> dict[str, str]:
    """Grund -> erstes Wort (wie im Text), das ihn trifft; „eigene Konto“ als Wortpaar für die Umbuchung."""
    gefaltet = [w.lower().translate(_FALTEN) for w in woerter]
    treffer = {}
    for i, w in enumerate(gefaltet):
        for grund, passt in _GRUENDE.items():
            if passt(w):
                treffer.setdefault(grund, woerter[i])
        if w in ("eigene", "eigenes", "eigenen") and i + 1 < len(gefaltet) and gefaltet[i + 1].endswith(("konto", "konten")):
            treffer.setdefault("umbuchung", f"{woerter[i]} {woerter[i + 1]}")
    return treffer


def deute(text: str, name: str | None) -> dict | None:
    """Vorschlag {aktion, begruendung} zu einem Hinweis, sonst None (Stand „wartet“)."""
    text = unicodedata.normalize("NFC", text)
    name = name or ""
    mit_namen = nachsuche.mit_namen(name)
    adressen = [a for a in ADRESSE.findall(text.lower()) if len(a) <= ADRESSE_MAX]
    woerter = re.findall(r"[^\W\d_]+", _ADRESSE_GROSS.sub(" ", text))  # Wörter ohne die Adressen
    gefaltet = {w.lower().translate(_FALTEN) for w in woerter}
    treffer = _treffer(woerter)
    if "nicht" in gefaltet or len(adressen) + len(treffer) != 1:
        return None
    t = texte_de.TEXTE
    if adressen:
        if not mit_namen:
            return None
        return {"aktion": {"aktion": "quelle", "adresse": adressen[0]},
                "begruendung": t["zahlung.hinweis.adresse"].format(adresse=adressen[0], name=name)}
    (grund, wort), = treffer.items()
    immer = mit_namen and bool(gefaltet & _IMMER)
    begruendung = t["zahlung.hinweis.grund"].format(wort=wort, grund=t[f"zahlung.grund.{grund}"])
    return {"aktion": {"aktion": "kein-beleg", "grund": grund, "immer": immer},
            "begruendung": begruendung + (t["zahlung.hinweis.immer"].format(name=name) if immer else "")}


def stand(eintraege: list[dict]) -> str | None:
    """Stand aus dem jüngsten Eintrag; ohne Einträge None."""
    if not eintraege:
        return None
    e = eintraege[-1]
    return _STAND.get(e["text"] if e["art"] == "entscheidung" else e["art"])


def lies(pfad: Path) -> dict[str, list[dict]]:
    """Nur lesend: finom_id -> Einträge {nr, art, text, aktion, bezug, zeitpunkt}, älteste zuerst. Fehlt die Datei oder
    die Tabelle, ist das Ergebnis leer, und nichts wird angelegt."""
    if not pfad.exists():
        return {}
    db = sqlite3.connect(f"{pfad.resolve().as_uri()}?mode=ro", uri=True, timeout=zuordnung.WARTEN)
    try:
        if db.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'zahlung_hinweis'").fetchone() is None:
            return {}
        zeilen = db.execute("SELECT finom_id, nr, art, text, aktion, bezug, zeitpunkt FROM zahlung_hinweis ORDER BY nr").fetchall()
    finally:
        db.close()
    alle: dict[str, list[dict]] = {}
    for f, nr, art, text, aktion, bezug, zeit in zeilen:
        alle.setdefault(f, []).append({"nr": nr, "art": art, "text": text, "aktion": json.loads(aktion) if aktion else None,
                                       "bezug": bezug, "zeitpunkt": zeit})
    return alle


def vorschlag(pfad: Path, finom_id: str, nr: int) -> tuple[dict, bool] | None:
    """(Aktion, offen) des Vorschlags nr dieser Zahlung; offen, wenn er der jüngste Eintrag ist. Sonst None."""
    eintraege = lies(pfad).get(finom_id, [])
    e = next((e for e in eintraege if e["nr"] == nr and e["art"] == "vorschlag"), None)
    return None if e is None else (e["aktion"], eintraege[-1]["nr"] == nr)


def _schreiben(pfad: Path):
    db = sqlite3.connect(pfad, isolation_level=None, timeout=zuordnung.WARTEN)
    db.execute("BEGIN IMMEDIATE")
    db.execute(TABELLE)
    return db


def _einfuegen(db, finom_id: str, art: str, text: str, aktion, bezug, jetzt: str) -> int:
    return db.execute("INSERT INTO zahlung_hinweis (finom_id, art, text, aktion, bezug, zeitpunkt, programm) "
                      "VALUES (?, ?, ?, ?, ?, ?, ?)", (finom_id, art, text, aktion and json.dumps(aktion), bezug, jetzt,
                                                       PROGRAMM)).lastrowid


def speichere(pfad: Path, finom_id: str, text: str, deutung: dict | None, jetzt: str) -> None:
    """Hinweis und, wenn die Regel trifft, den Vorschlag dazu in einem Schreibvorgang."""
    db = _schreiben(pfad)
    try:
        nr = _einfuegen(db, finom_id, "hinweis", text, None, None, jetzt)
        if deutung is not None:
            _einfuegen(db, finom_id, "vorschlag", deutung["begruendung"], deutung["aktion"], nr, jetzt)
        db.execute("COMMIT")
    finally:
        db.close()


def entscheide(pfad: Path, finom_id: str, nr: int, entscheidung: str, jetzt: str) -> bool:
    """Speichert „uebernommen“ oder „verworfen“ zum Vorschlag nr; False, wenn er nicht mehr der jüngste Eintrag ist
    (im selben Schreibvorgang geprüft)."""
    db = _schreiben(pfad)
    try:
        juengster = db.execute("SELECT nr, art FROM zahlung_hinweis WHERE finom_id = ? ORDER BY nr DESC LIMIT 1",
                               (finom_id,)).fetchone()
        if juengster != (nr, "vorschlag"):
            return False
        _einfuegen(db, finom_id, "entscheidung", entscheidung, None, nr, jetzt)
        db.execute("COMMIT")
    finally:
        db.close()
    return True
