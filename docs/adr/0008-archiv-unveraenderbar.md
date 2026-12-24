# ADR-0008: Archiv ist unveränderbar; Sperre des Buckets setzt nur der Betreiber

- **Status:** gilt
- **Datum:** 2026-11-08
- **Entscheidung von:** Betreiber. Nur der Betreiber hebt diese ADR auf.

## Kontext

GoBD verlangt unveränderbare Aufbewahrung der Belege.

## Entscheidung

Originale im Archiv werden nie geändert oder gelöscht. Keine Probeläufe gegen das echte Archiv. Die Sperre des Archiv-Buckets (Aufbewahrungsfrist, unumkehrbar) setzt nur der Betreiber. Zugangsdaten und Schlüsseldateien werden nie committet oder im Chat gezeigt.

## Wortlaut des Betreibers

Betreiber-Vorgabe, übernommen aus „Regeln des Betreibers“ in CLAUDE.md.

## Folgen

Lesen ja (ADR-0001), Schreiben nur über den regulären Lauf.
