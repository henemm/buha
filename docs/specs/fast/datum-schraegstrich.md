# Spec: Datum in der Schreibweise TT/MM/JJJJ (#59)

Teil von #14, gefunden mit #51. Alle Beispiele erfunden.

## Problem
`DATUM` kennt Punkte, ISO, Monatsnamen und JJJJ/MM/TT, aber nicht TT/MM/JJJJ. „Date 17/11/2025“ ergibt kein Belegdatum.

## Lösung
Neue Alternative `TT/MM/JJJJ` (Jahr vierstellig). Ist die erste Zahl größer 12, gilt Tag/Monat; ist die zweite größer 12, gilt Monat/Tag (amerikanisch). Sind beide höchstens 12, wird das Datum nur gelesen, wenn ein anderes Schrägstrich-Datum im selben Text die Reihenfolge eindeutig zeigt (`_schraeg_reihenfolge`); sonst bleibt es leer. Widersprechen sich die eindeutigen Daten, werden alle Schrägstrich-Daten ignoriert.

## Acceptance Criteria
- **AC-1:** „17/11/2025“ wird 17.11.2025, „11/17/2025“ ebenfalls.
- **AC-2:** „03/04/2026“ allein bleibt leer.
- **AC-3:** „03/04/2026“ neben „25/04/2026“ wird 3. April; neben „04/25/2026“ der 4. März; bei widersprüchlichen Daten bleibt es leer.
- **AC-4:** Gesamtdurchlauf auf dem Server (`werkzeuge/gesamt_messen.py`, Wegwerf-Kopie, nur lesend) vorher/nachher: Ursache kommt nicht mehr vor, kein Schritt schlechter; Zahlen bleiben dort.

## Betroffene Dateien
`src/belege/auslesen.py`, `tests/test_auslesen.py`.

## Test Plan
`test_59_*` zuerst rot, dann grün; ganzer Lauf der Auslesen-Tests und Gesamtdurchlauf.
