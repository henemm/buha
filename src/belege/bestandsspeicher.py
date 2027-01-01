"""#502: Was aus dem DATEV-Bestand schon gelesen wurde (Text, Angaben), je Prüfsumme gemerkt in `daten/bestand.sqlite`.

Reiner Zwischenstand außerhalb des Archivs, jederzeit löschbar: fehlt oder klemmt die Datei, wird wie bisher gelesen. Ein
Eintrag gilt nur für den Stand der Lesart (`zuordnung.ANGABEN`, ADR-0047), die Angaben dazu nur für dieselben Regeln und
Dateinamen. Nichts Lesbares gilt nur einen Tag: dann kann die Texterkennung gefehlt oder zu lange gebraucht haben.
"""
from __future__ import annotations

import contextlib
import hashlib
import json
import os
import sqlite3
import time
from pathlib import Path

from . import erkennung, zuordnung
from .auslesen import Angaben, lies

DATEI = "bestand.sqlite"
NICHTS_GILT = 20 * 3600  # Sekunden: der nächste tägliche Lauf versucht es erneut
TABELLE = ("CREATE TABLE IF NOT EXISTS gelesen (schluessel TEXT PRIMARY KEY, inhalt TEXT NOT NULL, zeit REAL NOT NULL, "
           "programm TEXT NOT NULL)")


class Bestandsspeicher:
    def __init__(self, zustand_pfad: Path, regeln: erkennung.Regeln):
        self.pfad, self.regeln = zustand_pfad.parent / DATEI, regeln
        self._da: dict[str, str] = {}
        with contextlib.suppress(sqlite3.Error, OSError), self._verbinde() as db:
            self._da = {s: i for s, i, z in db.execute("SELECT schluessel, inhalt, zeit FROM gelesen WHERE programm = ?",
                                                       (zuordnung.ANGABEN,)) if i or z > time.time() - NICHTS_GILT}

    @contextlib.contextmanager
    def _verbinde(self):
        self.pfad.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.pfad.touch(mode=0o600, exist_ok=True)
        os.chmod(self.pfad, 0o600)
        db = sqlite3.connect(self.pfad, isolation_level=None, timeout=zuordnung.WARTEN)
        try:
            db.execute(TABELLE)
            yield db
        finally:
            db.close()

    def _merke(self, schluessel: str, inhalt: str) -> None:
        self._da[schluessel] = inhalt
        with contextlib.suppress(sqlite3.Error, OSError), self._verbinde() as db:
            db.execute("INSERT OR REPLACE INTO gelesen VALUES (?, ?, ?, ?)", (schluessel, inhalt, time.time(), zuordnung.ANGABEN))

    def text(self, daten: bytes) -> str:
        """Wie `erkennung.pdf_text`."""
        s = f"text {hashlib.sha256(daten).hexdigest()}"
        if s not in self._da:
            # einzelne Ersatzzeichen aus kaputten PDFs kann SQLite nicht speichern
            self._merke(s, erkennung.pdf_text(daten).encode("utf-8", "replace").decode("utf-8"))
        return self._da[s]

    def angaben(self, daten: bytes, name: str, regeln: erkennung.Regeln | None = None) -> Angaben:
        """Wie `auslesen.lies`; leer gemerkt heißt: nichts lesbar."""
        umfeld = hashlib.sha256(f"{name}\n{regeln or self.regeln!r}".encode("utf-8", "replace")).hexdigest()
        s = f"angaben {hashlib.sha256(daten).hexdigest()} {umfeld}"
        with contextlib.suppress(ValueError, TypeError, KeyError, ArithmeticError):  # beschädigter Eintrag: neu lesen
            if s in self._da:
                return zuordnung._aus_json(self._da[s]) if self._da[s] else Angaben()
        a = lies(daten, name, regeln or self.regeln)
        self._merke(s, "" if a.quelle == "keine" else zuordnung._als_json(a))
        return a
