# ADR-0009: Neue Stände kommen nach grünen Tests von selbst auf den Server

- **Status:** gilt
- **Datum:** 2026-12-22
- **Entscheidung von:** Betreiber. Nur der Betreiber hebt diese ADR auf.

## Kontext

Neue Stände von BuHa kamen bisher von Hand auf den Server (#51). Die nur lesende Abnahme-Instanz (#62) läuft aus demselben Klon.

## Entscheidung

Ein Skript spielt alle 5 Minuten den neuesten Stand von `main` ein, sobald dessen Tests grün sind, nicht zwischen 05:00 und 07:00 UTC (täglicher Lauf). Es startet dabei `buha` und `buha-abnahme` neu, prüft beide auf Gesundheit und holt bei einem Fehlschlag den alten Stand mit einer Warnung zurück. Spec: [docs/specs/fast/buha-auslieferung.md](../specs/fast/buha-auslieferung.md).

## Wortlaut des Betreibers

„approved“ auf die Freigabe von 22.12.2026, die den Neustart beider Dienste ausdrücklich nannte.

## Folgen

Auslieferung von Hand nur noch nach Pause (`daten/auslieferung.aus`).
