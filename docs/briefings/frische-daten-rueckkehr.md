---
spec_file: docs/specs/fast/frische-daten-rueckkehr.md
spec_sha256: 8e3144f4e216aa8874cabc3a71ca99c7d2ae84f4ab9bd80ca7d50cb652640811
spec_frozen_sha256: 3d218c35572b46d9cf132a690298b7664fb5d25069f4d2a97874177a7601a360
---

# PO-Briefing: frische-daten-rueckkehr

- **Spec:** docs/specs/fast/frische-daten-rueckkehr.md
- **Issue:** #280
- **Erstellt:** 2026-12-27

## Was gebaut wird

Wer in die App zurückkehrt, sieht neue Daten von selbst, ohne Neuladen und ohne Störung beim Tippen.

## Sichtbare Änderung

- **Heute:** Wer die App im Hintergrund offen lässt und zurückkehrt, sieht den alten Stand, bis er neu lädt.
- **Danach:** Bei Rückkehr erscheint ein neuer Anhang oder Beleg von selbst. Auswahl, offene Detailansicht, Quartal und Suchtext bleiben.
- **Was wegfällt oder schlechter wird:** Nichts. Beim Tippen, bei ungesendetem Text, laufender Anfrage oder offener Prüfansicht wird erst bei der nächsten Rückkehr aufgefrischt.

## Definition of Done

Nach Rückkehr in die geöffnete App erscheinen geänderte Daten ohne Neuladen, und der Ablauf ist im Browser durchgespielt und ausgeliefert.

## Wie geprüft wird

Browser-Tests in zwei Browserarten und Dienst-Tests belegen jede Anforderung mit erfundenen Daten; das Durchspielen im echten Betrieb bleibt Handarbeit.

## Kritische Anmerkungen

- Keine — Spec deckt die Anfrage ab, jede Anforderung hat einen Test.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
