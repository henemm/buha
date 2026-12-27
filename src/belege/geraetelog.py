"""Fehler und Hänger vom Gerät (#286, PWA-25): Zeilen der Spur (web/spur.js) in anmeldung.sqlite, 60 Tage aufbewahrt.
Die Zeilen tragen keine Belegdaten; nachgelesen wird auf dem Server direkt in der Datenbank."""
from __future__ import annotations

import json
import re

ARTEN = frozenset({"start", "sichtbar", "verborgen", "online", "offline", "anfrage", "haengt", "stau", "fehler", "ablehnung"})
ZEILEN_HOECHSTENS, FELDER_HOECHSTENS, TEXT_HOECHSTENS, DATEN_HOECHSTENS = 500, 8, 200, 2000
AUFBEWAHREN = 60 * 86400
GANZ_HOECHSTENS = 2 ** 63 - 1  # größte ganze Zahl in SQLite; darüber 400 statt OverflowError (500)
_GERAET = re.compile(r"[A-Za-z0-9-]{8,64}")
_FELD = re.compile(r"[a-z]{1,16}")
TABELLE = """CREATE TABLE IF NOT EXISTS geraetelog(geraet TEXT, nr INTEGER, zeit INTEGER, art TEXT, daten TEXT, empfangen REAL,
                                               PRIMARY KEY(geraet, nr));"""


def anlegen(db) -> None:
    db.executescript(TABELLE)


def _ganz(wert, mindestens: int) -> bool:
    return isinstance(wert, int) and not isinstance(wert, bool) and mindestens <= wert <= GANZ_HOECHSTENS


def _text(wert) -> bool:
    """Text, den SQLite ablegen kann: als UTF-8 schreibbar (kein allein stehendes Surrogat)."""
    if not isinstance(wert, str):
        return False
    try:
        wert.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def _wert_gut(wert) -> bool:
    if isinstance(wert, str):
        return _text(wert) and len(wert) <= TEXT_HOECHSTENS
    return wert is None or isinstance(wert, bool) or _ganz(wert, -GANZ_HOECHSTENS - 1)


def _zeile_gut(z) -> bool:
    if not isinstance(z, dict) or set(z) != {"s", "t", "k", "d"} or not (_ganz(z["s"], 1) and _ganz(z["t"], 0)):
        return False
    d = z["d"]
    if not isinstance(z["k"], str) or z["k"] not in ARTEN or not isinstance(d, dict) or len(d) > FELDER_HOECHSTENS:
        return False
    if not all(_text(n) and _FELD.fullmatch(n) and _wert_gut(w) for n, w in d.items()):
        return False
    return len(_daten(d)) <= DATEN_HOECHSTENS


def _daten(d: dict) -> str:
    return json.dumps(d, ensure_ascii=False, separators=(",", ":"))


def pruefen(koerper) -> bool:
    """Feste Grenzen: Gerät 8–64 Zeichen [A-Za-z0-9-], 1–500 Zeilen {s, t, k, d}, d flach mit höchstens 8 Feldern;
    ganze Zahlen höchstens 2^63−1."""
    if not isinstance(koerper, dict) or not _text(g := koerper.get("geraet")) or not _GERAET.fullmatch(g):
        return False
    zeilen = koerper.get("zeilen")
    return isinstance(zeilen, list) and 1 <= len(zeilen) <= ZEILEN_HOECHSTENS and all(_zeile_gut(z) for z in zeilen)


def speichern(db, geraet: str, zeilen: list[dict], jetzt: float) -> None:
    """Geprüfte Zeilen einmal je Gerät und Nummer; danach alles, was vor mehr als 60 Tagen kam, weg. In einem Zug."""
    db.execute("BEGIN")
    try:
        db.executemany("INSERT OR IGNORE INTO geraetelog VALUES (?, ?, ?, ?, ?, ?)",
                       [(geraet, z["s"], z["t"], z["k"], _daten(z["d"]), jetzt) for z in zeilen])
        db.execute("DELETE FROM geraetelog WHERE empfangen < ?", (jetzt - AUFBEWAHREN,))
    except BaseException:
        db.execute("ROLLBACK")
        raise
    db.execute("COMMIT")
