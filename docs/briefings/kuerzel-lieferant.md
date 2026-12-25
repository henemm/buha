---
spec_file: docs/specs/fast/kuerzel-lieferant.md
spec_sha256: ab0fc241701311e6190b25a413306c828e8e293cd04404e76fe68456a07c3b36
spec_frozen_sha256: ec770e65dfd5e8696e2330bb467baee1f1ffb203b787fbc305a9658a2316b549
---

# PO-Briefing: kuerzel-lieferant

- **Spec:** docs/specs/fast/kuerzel-lieferant.md
- **Issue:** #78
- **Erstellt:** 2026-12-25

## Was gebaut wird

Der Buchungsvorschlag erkennt Lieferanten auch, wenn der Beleg nur das Kürzel nennt und das Kontoblatt den Namen ausschreibt.

## Sichtbare Änderung

- **Heute:** Beleg „MW Service AG“, Kontoblatt „Muster Werke GmbH“: Der Vorschlag lautet „Lieferant unbekannt“.
- **Danach:** Derselbe Beleg bekommt das Konto von „Muster Werke GmbH“, Stufe höchstens „wahrscheinlich“, nie „sicher“.
- **Was wegfällt oder schlechter wird:** Nichts. Bei zwei Konten mit gleichem Kürzel steht weiter „Lieferant mehrdeutig“.

## Definition of Done

Der Beispielbeleg bekommt das richtige Konto als „wahrscheinlich“, und die Messung auf dem Server zeigt die Ursache nicht mehr.

## Wie geprüft wird

Neue automatische Tests decken Treffer, Fehltreffer und Mehrdeutigkeit ab; die Serverwirkung zeigt nur die Messung vor und nach der Auslieferung.

## Kritische Anmerkungen

- Keine — Spec deckt die Anfrage ab, jede Anforderung hat einen Test.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
