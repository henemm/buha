---
spec_file: docs/specs/fast/privat-gesellschafter-zahlung.md
spec_sha256: d8ad67dacdb77087155ba488924a96faefe10ba309cb41ef304de6690cab7444
spec_frozen_sha256: a92ff6719125e96973d33032d307b5c432741a7e685943ac5afbb72577d61fe2
---

# PO-Briefing: privat-gesellschafter-zahlung

- **Spec:** docs/specs/fast/privat-gesellschafter-zahlung.md
- **Issue:** #7
- **Erstellt:** 2026-12-24

## Was gebaut wird

Ein privater Kauf mit der Geschäftskarte lässt sich mit dem Grund „Privat (Gesellschafter)“ festhalten. Das Quartalspaket bucht ihn dann gegen das Verrechnungskonto des Gesellschafters; eine spätere Rückbuchung hebt ihn wieder auf.

## Sichtbare Änderung

- **Heute:** Der Kauf steht nur als Zeile mit Freitext in der Liste „Zahlungen ohne Beleg“ im Paket.
- **Danach:** Er steht als eigene Buchung im Paket (erfundenes Beispiel: −40,00 € „Taxi Beispielstadt“ gegen das Verrechnungskonto), die Rückbuchung als Gegenbuchung. Der Knopf in der Aufgabenliste folgt in einer späteren Auslieferung mit Entwurfsbildern.
- **Was wegfällt oder schlechter wird:** Nichts.

## Definition of Done

Eine erfundene private Zahlung samt Rückbuchung erscheint über den Dienst gewählt als zwei gegenläufige Buchungen im Quartalspaket.

## Wie geprüft wird

Automatische Tests prüfen Dienst, Paketinhalt und Nachlieferung; die Oberfläche ist nicht Teil dieser Auslieferung.

## Kritische Anmerkungen

- Die Kontonummer des Verrechnungskontos kennt nur das Steuerbüro. Steht sie nicht in der Einrichtung, entsteht kein Paket, sondern eine Meldung, die den fehlenden Eintrag nennt (seit #49; ein Platzhalter würde auf ein echtes Konto buchen).
- Der Grund wird am Wortlaut erkannt; ein Freitext „Privat“ löst keine Buchung aus.
- Auslieferung 1 deckt nur die Zahlungsseite ab: Der Beleg „privat bezahlt“ und der Knopf in der Aufgabenliste folgen, das Ticket ist danach noch nicht fertig.

## Ampel

Ampel: grün
