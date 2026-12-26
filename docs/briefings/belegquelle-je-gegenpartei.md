---
spec_file: docs/specs/fast/belegquelle-je-gegenpartei.md
spec_sha256: 9c494b904fce65278a9abc86ba69ab83b6143222c6a26dba29b4e876354c3854
spec_frozen_sha256: 16ab6500d16f7f03a4cdce69e44bd8a0de716e5727150886cb840443cc15a4bf
---

# PO-Briefing: belegquelle-je-gegenpartei

- **Spec:** docs/specs/fast/belegquelle-je-gegenpartei.md
- **Issue:** #158
- **Erstellt:** 2026-12-26

## Was gebaut wird

Die Web-App zeigt je offener Zahlung, bei welchen Absenderadressen Belege der Gegenpartei gesucht werden, und lässt diese ändern.

## Sichtbare Änderung

- **Heute:** Die Belegquelle einer Gegenpartei ist nirgends sichtbar und nicht änderbar.
- **Danach:** Im Zahlungskasten erscheint „Woher kommt der Beleg?“, etwa mit rechnung@muster-hosting.example, Marke „gelernt“ oder „von dir“, Knopf „Entfernen“ und einem Feld zum Hinzufügen.
- **Was wegfällt oder schlechter wird:** Nichts.

## Definition of Done

Adressen lassen sich in der Web-App hinzufügen und entfernen, bleiben nach Neuladen erhalten, und die Nachsuche nutzt sie.

## Wie geprüft wird

Tests mit erfundenen Daten decken alle Kriterien ab; nur der Serverlauf (AC-11) wird erst nach Auslieferung belegt.

## Kritische Anmerkungen

- Gelernte Quellen werden nicht gespeichert, sondern jedes Mal abgeleitet; nur Änderungen des Betreibers werden gespeichert.
- Entwurf A statt Alternative B wählte der Tech Lead; im Issue steht keine Wahl des PO.
- Entfernen gelernter Adressen und Obergrenze von zehn eigenen Adressen waren nicht verlangt.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
