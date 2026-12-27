---
spec_file: docs/specs/fast/knoepfe-glasleiste.md
spec_sha256: 25ec8d68241dcbd1feac2885567c8145dea957616c62aec0248f88389ec971f3
spec_frozen_sha256: efea6b50cb1fe684adf12ffd6883a1730a2d34e16f212dced2c92171d50dc861
---

# PO-Briefing: issue-212-knoepfe-glasleiste

- **Spec:** docs/specs/fast/knoepfe-glasleiste.md
- **Issue:** #212
- **Erstellt:** 2026-12-27

## Was gebaut wird

Am Desktop bleiben die Knöpfe eines offenen Anhangs immer sichtbar, auch wenn viele Zahlungsvorschläge das Detail verlängern.

## Sichtbare Änderung

- **Heute:** Mit mehreren Zahlungsvorschlägen liegen „Ohne Zahlung archivieren“ und „Weglassen“ unterhalb der unteren Leiste; man muss rollen.
- **Danach:** Die Knopfreihe klebt unten in der Detailspalte auf einer Glas-Fläche wie die Navigationsleiste. Bei kurzem Inhalt steht sie wie bisher direkt unter dem letzten Kasten.
- **Was wegfällt oder schlechter wird:** Nichts. Die Reihe verdeckt beim Rollen zeitweise Inhalt, der Ende unten erreichbar bleibt.

## Definition of Done

Bei 1440×900 sind beide Knöpfe mit vielen Vorschlägen ohne Rollen sichtbar und anklickbar, auch bei der Rückfrage „Wirklich archivieren?“.

## Wie geprüft wird

Automatische Browsertests (Chromium, WebKit) messen Lage und Klickbarkeit; der künftige Kasten „Hinweis an Claude“ und die Handy-Ansicht werden nicht geprüft.

## Kritische Anmerkungen

- Den Kasten „Hinweis an Claude“ gibt es noch nicht; die Auflage wird nur über langen Testinhalt simuliert.
- Handy-Ansicht und Zahlungsdetail bleiben bewusst unverändert.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
