"""Quartalsgrenzen für das Quartalspaket (#23): „2026-4“ oder „2026-Q4“."""

from __future__ import annotations

import re
from datetime import date, timedelta

MELDUNG = "Quartal muss JJJJ-1 bis JJJJ-4 heißen, zum Beispiel 2026-4"


def grenzen(text: str) -> tuple[date, date]:
    """(erster Tag, letzter Tag) des Quartals; ValueError mit dem richtigen Format bei ungültiger Eingabe."""
    m = re.fullmatch(r"([0-9]{4})-Q?([1-4])", text or "")
    if not m:
        raise ValueError(f"{MELDUNG} (nicht „{text}“)")
    jahr, q = int(m[1]), int(m[2])
    folge = date(jahr + 1, 1, 1) if q == 4 else date(jahr, 3 * q + 1, 1)
    return date(jahr, 3 * q - 2, 1), folge - timedelta(days=1)
