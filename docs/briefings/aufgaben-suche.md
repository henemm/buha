---
spec_file: docs/specs/fast/aufgaben-suche.md
spec_sha256: c5044b2364e5d399296ef29eebe16c0f052f43615db71ad120f8f0600a4a1c61
spec_frozen_sha256: 3d87ca32924587f19e114fd0e8bedd99bd78fd17db88fd9217f2640ad60e0651
---

# PO-Briefing: aufgaben-suche

- **Spec:** docs/specs/fast/aufgaben-suche.md
- **Issue:** #251
- **Erstellt:** 2026-12-27

## Was gebaut wird

Unter „Aufgaben“ gibt es ein Suchfeld, das offene Anhänge, Zahlungen und Buchungen nach Name, Betreff, Zweck und Betrag filtert.

## Sichtbare Änderung

- **Heute:** Die Aufgabenliste lässt sich nicht durchsuchen; man scrollt durch alle Zeilen.
- **Danach:** Oben steht ein Suchfeld (Taste `/`). Wer „Müller 119“ tippt, sieht nur passende Zeilen. Gibt es nichts Offenes, steht dort „Nichts Offenes zu ‚Müller‘.“
- **Was wegfällt oder schlechter wird:** Nichts. Nur der Text des Kürzels `/` in der Tastenübersicht heißt jetzt „In die Suche (Belege, Aufgaben)“.

## Definition of Done

Das Suchfeld filtert Aufgaben wie beschrieben, alle Oberflächentests sind grün, und die Funktion ist auf dem Server ausgeliefert.

## Wie geprüft wird

Für jedes der neun Kriterien gibt es einen Browsertest mit erfundenen Daten, auch am schmalen Bildschirm; echte Daten werden nicht geprüft.

## Kritische Anmerkungen

- Zusatz: Die Suche zeigt auch weggelassene und gebuchte Treffer unter dem „Nichts Offenes“-Satz; das hat das Ticket nicht verlangt.
- Beim Verwendungszweck von Buchungen gilt „soweit die Zeile ihn zeigt“; welche Buchungen so durchsuchbar sind, bleibt unscharf.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
