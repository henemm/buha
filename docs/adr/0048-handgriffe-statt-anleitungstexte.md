# ADR-0048: Handgriffe statt Anleitungstexte

- **Status:** gilt
- **Datum:** 2026-12-29
- **Quelle:** Issue #457 (Zeile „Was zu tun ist“ nannte Schritte, die es in BuHa nicht gibt)
- **Entscheidung von:** Betreiber (29.12.2026)

## Kontext

Die Ansicht „Offene Anhänge“ erklärte mit einem frei formulierten Satz, was der Nutzer tun solle. Der Satz erfand Schritte („als bezahlt ablegen“), die es in BuHa nicht gibt, und ließ offen, wie man sie ausführt.

## Entscheidung

BuHa zeigt Tatsachen (was es ist, welcher Zustand vorliegt, ob eine passende Zahlung gefunden ist) und bietet genau die passenden Handgriffe als Knöpfe an. Der richtige Schritt ist der Hauptknopf (BED-15), seine Folge steht sichtbar daneben („wird der Zahlung vom … zugeordnet“). Einen Anleitungstext, der einen Weg beschreibt, statt ihn anzubieten, gibt es nicht; ebenso keinen Satz eines Sprachmodells, der Handgriffe empfiehlt. Das Modell liefert höchstens Angaben (Kurzfassung).

## Wortlaut des Betreibers

„Ich brauche keine Anleitung, sondern du sollst das Programm vernünftig nach den Regeln und Best Practices der Usability gestalten.“ (29.12.2026, Kommentar an #457)

## Alternative

- **Anleitungszeile aus dem Zustand statt vom Modell** (erster Ansatz in #457): verworfen, weil auch ein richtiger Satz den Nutzer erst lesen und dann suchen lässt; Erkennen statt Erinnern, sichtbarer Systemzustand und Rückmeldung nach dem Handgriff sind besser durch Knöpfe mit sichtbarer Folge erfüllt.

## Folgen

- Neue Ansichten erklären keine Wege; fehlt ein Handgriff, wird er gebaut.
- Gestaltung nach dem Bedienkonzept des PWA-Standards (BED-13, BED-15).
