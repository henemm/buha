# ADR-0055: „Tastenkürzel“ steht im Konto-Menü

- **Status:** gilt; ändert in ADR-0024 den Ort von „Tastenkürzel“
- **Datum:** 2027-01-01
- **Quelle:** Issue #510
- **Entscheidung von:** Betreiber, Umsetzung Tech Lead

## Kontext

„Tastenkürzel“ stand als eigener runder Knopf in der Kopfzeile neben „Konto“, obwohl man ihn selten braucht.

## Entscheidung

- „Tastenkürzel“ ist ein Eintrag im Konto-Menü, mit „?“ als Hinweis auf die Taste (ADR-0017). Die Kopfzeile hat dafür keinen Knopf mehr.
- Weiter nur mit Maus oder Trackpad (ab 900 px Breite); die Taste „?“ öffnet das Blatt direkt.
- Nach dem Schließen liegt der Fokus auf „Konto“, wenn das Blatt aus dem Menü kam.

## Alternative

Der Knopf bleibt in der Kopfzeile (Stand ADR-0024).

## Folgen

Die Kopfzeile ist ruhiger. Verborgene Menüeinträge werden beim Blättern mit den Pfeiltasten übersprungen.
