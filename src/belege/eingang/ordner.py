"""Belege aus einem Ordner aufnehmen (Scans, Downloads aus Portalen, Finom-Exporte)."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from ..archiv import Archiv
from .kern import Ergebnis, nimm_auf, soll_aufnehmen


def importiere_dateien(
    archiv: Archiv,
    dateien: list[Path],
    *,
    endungen: list[str],
    min_bildgroesse_kb: int,
    index_pfad: Path | None,
    quelle: str = "datei",
    trocken: bool = False,
) -> tuple[list[Ergebnis], list[tuple[str, str]]]:
    ergebnisse: list[Ergebnis] = []
    uebersprungen: list[tuple[str, str]] = []
    for datei in dateien:
        daten = datei.read_bytes()
        ok, grund = soll_aufnehmen(datei.name, daten, endungen, min_bildgroesse_kb)
        if not ok:
            uebersprungen.append((str(datei), grund))
            continue
        if trocken:
            continue
        geaendert = datetime.fromtimestamp(datei.stat().st_mtime, tz=timezone.utc)
        ergebnisse.append(
            nimm_auf(
                archiv,
                daten,
                dateiname=datei.name,
                quelle=quelle,
                quell_id=str(datei.resolve()),
                quell_info={"geaendert_am": geaendert.isoformat(timespec="seconds")},
                empfangen_am=None,
                index_pfad=index_pfad,
            )
        )
    return ergebnisse, uebersprungen


def dateien_im_ordner(ordner: Path) -> list[Path]:
    return sorted(p for p in ordner.rglob("*") if p.is_file() and not p.name.startswith("."))
