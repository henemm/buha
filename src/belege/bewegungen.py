"""Speicher der Finom-Kontobewegungen (#18): `daten/bewegungen.sqlite`, eine Zeile je finom_id, kein Löschen."""
import json
import os
import sqlite3
from decimal import Decimal
from pathlib import Path

FELDER = ("finom_id", "datum", "betrag", "waehrung", "richtung", "status", "gegenpartei", "iban", "zweck", "kategorie",
          "roh", "erstmals", "zuletzt")
TABELLE = ("CREATE TABLE IF NOT EXISTS transaktion (finom_id TEXT PRIMARY KEY, datum TEXT, betrag INTEGER NOT NULL, "
           "waehrung TEXT, richtung TEXT, status TEXT, gegenpartei TEXT, iban TEXT, zweck TEXT, kategorie TEXT, "
           "roh TEXT NOT NULL, erstmals TEXT NOT NULL, zuletzt TEXT NOT NULL)")
UPSERT = (f"INSERT INTO transaktion ({', '.join(FELDER)}) VALUES ({', '.join('?' * len(FELDER))}) "
          "ON CONFLICT(finom_id) DO UPDATE SET " + ", ".join(f"{f}=excluded.{f}" for f in FELDER[1:] if f != "erstmals"))


def _zeile(b: dict, jetzt: str) -> tuple:
    """Betrag in Cent als ganze Zahl, Outgoing negativ; unbekannte Richtung, NaN oder Unendlich: Ausnahme."""
    cent = abs(int((Decimal(str(b["amount"])) * 100).to_integral_value())) * {"Outgoing": -1, "Incoming": 1}[b["direction"]]
    return (b["id"], b.get("executed") or b.get("created"), cent, b.get("currency"), b.get("direction"), b.get("status"),
            b.get("participantName"), b.get("participantIban"), b.get("description"), b.get("category"),
            json.dumps(b, ensure_ascii=False), jetzt, jetzt)


class Speicher:
    def __init__(self, pfad: Path):
        pfad.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        pfad.touch(mode=0o600, exist_ok=True)
        os.chmod(pfad, 0o600)
        self.pfad = pfad

    def speichere(self, liste: list[dict], jetzt: str) -> tuple[int, int]:
        """Alle Bewegungen in einer Transaktion; Rückgabe (neu, aktualisiert)."""
        zeilen = [_zeile(b, jetzt) for b in liste]
        db = sqlite3.connect(self.pfad, isolation_level=None)
        try:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute(TABELLE)
            db.execute("BEGIN IMMEDIATE")
            bekannt = {z[0] for z in db.execute("SELECT finom_id FROM transaktion")}
            db.executemany(UPSERT, zeilen)
            db.execute("COMMIT")
        finally:
            db.close()
        neu = len({z[0] for z in zeilen} - bekannt)
        return neu, len(zeilen) - neu
