---
spec_file: docs/specs/fast/sammelkonto-82.md
spec_sha256: a3eb200014833011439deb2be4d512e0fb78565dac124b29717141ddbf3ed8e6
spec_frozen_sha256: 37397027bb778dcc7cb10dd5f57684e3ff6b3add648ef5de7f94a412d0a1e5e8
---

# PO-Briefing: sammelkonto-82

- **Spec:** docs/specs/fast/sammelkonto-82.md
- **Issue:** #82
- **Erstellt:** 2026-12-25

## Was gebaut wird

Die Gesamtprüfung wertet Buchungen des Steuerbüros auf ein Sammelkonto nicht mehr als Fehler, sondern als „Steuerbüro uneinheitlich“.

## Sichtbare Änderung

- **Heute:** Bucht das Steuerbüro eine Rechnung auf „Diverse Lieferanten“, obwohl BuHa das eigene Konto des Lieferanten vorschlägt, zählt die Prüfung eine Abweichung „Personenkonto“.
- **Danach:** Dieser Fall steht in einem eigenen Berichtsabschnitt „Steuerbüro uneinheitlich“ und zählt weder richtig noch falsch in die Quote.
- **Was wegfällt oder schlechter wird:** Nichts. Der Fall verschwindet aus der Liste „Personenkonto“. Stimmt etwas anderes nicht, etwa das Gegenkonto, bleibt es ein Fehler.

## Definition of Done

Im Gesamtdurchlauf auf dem Server steht der Fall unter „Steuerbüro uneinheitlich“ statt „Personenkonto“, und kein Schritt wird schlechter.

## Wie geprüft wird

Automatische Tests mit erfundenen Beispielen decken alle vier Kriterien ab; der Vorher-nachher-Vergleich mit echten Daten auf dem Server ist nur manuell.

## Kritische Anmerkungen

- Sammelkonto wird nur an der Kontobeschriftung („divers…“) erkannt; ein anders benanntes Sammelkonto bleibt eine Abweichung.
- Das Quartalspaket hat kein eigenes Kriterium, nur Mitprüfung in AC-1.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
