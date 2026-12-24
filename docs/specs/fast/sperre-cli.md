# Mini-Spec: Gemeinsame Sperre für schreibende CLI-Befehle (#52)

## Acceptance Criteria
- **AC-1:** Given daten/lauf.lock wird von einem anderen Prozess gehalten / When ein schreibender Befehl (gmail, entscheiden, ordner, datei, index) startet / Then bricht er mit Rückgabewert 3 und der Meldung „Es läuft schon ein Lauf …“ ab, ohne zustand.json oder manifest.jsonl anzulegen oder zu ändern.
- **AC-2:** Given die Sperre ist frei / When ein schreibender Befehl läuft / Then läuft er normal und gibt die Sperre am Ende wieder frei (der nächste Aufruf klappt).
- **AC-3:** Given die Sperre ist belegt / When ein lesender Befehl (liste, pruefen, format, datev-export) läuft / Then ist er davon unberührt.
- **AC-4:** Given scripts/taeglicher-lauf.sh hält die Sperre selbst / When es belege gmail aufruft / Then nimmt der Befehl sie nicht ein zweites Mal (Umgebungsvariable BELEGE_SPERRE_GEHALTEN=1), sonst würde der tägliche Lauf an sich selbst scheitern.

## Was darf sich nicht ändern
- dienst.py und anmeldung.py bleiben unangetastet (Sitzung zu #14); der Dienst nutzt weiter seine eigene Sperre auf derselben Datei.
- Ergebnis und Ausgaben der Befehle bei freier Sperre.

## Manuelle Test-Schritte
1. Sperre in einem Test von außen halten, Befehl aufrufen, Abbruch prüfen.
2. Gesamte Testsuite laufen lassen.

## Inline-Test (wird während Implementierung geschrieben)
- [x] tests/test_sperre.py

## Scope
- src/belege/cli.py, src/belege/eingang/kern.py, scripts/taeglicher-lauf.sh, tests/test_sperre.py, Hinweis in docs/architektur.md. Nicht: dienst.py, anmeldung.py.

## Definition of Done
- Alle Tests grün, gezielter Test beweist Abbruch bei belegter Sperre, PR gemergt, Issue #52 geschlossen.

## Test Plan
- tests/test_sperre.py (AC-1 bis AC-4) plus vollständiger Lauf von tests/ (u. a. test_cli.py, test_taeglicher_lauf.py).
