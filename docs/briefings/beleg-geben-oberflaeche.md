---
spec_file: docs/specs/fast/beleg-geben-oberflaeche.md
spec_sha256: 74c8dd9d588aa2a686dda42ebc83353b770dc6698bce6b2b09916a1ca6d267a6
spec_frozen_sha256: f4687d495259d453b112d10b848c4b751cfab00e5a9df1719186085d1755874a
---

# PO-Briefing: beleg-geben-oberflaeche

- **Spec:** docs/specs/fast/beleg-geben-oberflaeche.md
- **Issue:** #254
- **Erstellt:** 2026-12-28

## Was gebaut wird

Man zieht eine Datei irgendwo in die Web-App oder wählt sie per „Beleg geben“; BuHa zeigt das Prüfergebnis und legt erst nach Bestätigung ab.

## Sichtbare Änderung

- **Heute:** Eine Datei lässt sich nur im Detail einer einzelnen Zahlung ablegen.
- **Danach:** Auf jeder Seite erscheint beim Ziehen ein Schleier; nach dem Loslassen zeigt ein Fenster in der Mitte eines der vier Ergebnisse, zum Beispiel „Passt zu einer Zahlung ohne Beleg“ mit „Ablegen und zuordnen“. Zusätzlich gibt es oben den Knopf „Beleg geben“.
- **Was wegfällt oder schlechter wird:** Nichts. Das Ablagefeld in der Zahlung arbeitet wie bisher.

## Definition of Done

Alle vier Ergebnisse sind per Knopf und Ziehen, hell und dunkel, mit erfundenen Dateien durchgespielt, und nichts wird ohne Bestätigung abgelegt.

## Wie geprüft wird

Automatische Browser-Tests decken alle zwölf Kriterien ab; die Lesbarkeit ist nur über Kontrastfarben und Bildschirmfotos belegt.

## Kritische Anmerkungen

- Neue Texte ohne PO-Freigabe: „Gemerkt bei den offenen Anhängen“, „Bitte nur eine Datei auf einmal“, „Seit dem Prüfen hat sich etwas geändert“.
- Die Antwort der Prüfung wird um gelesene Angaben erweitert; das hat das Ticket nicht verlangt, der Entwurf zeigt sie.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
