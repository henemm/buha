---
spec_file: docs/specs/fast/recherche-funde-kasten.md
spec_sha256: 99fae1039a50a5f8f1f9379526e332521acfb5a8e17fa2b17d2bb288f144c66d
spec_frozen_sha256: 60f817714e3f21a7ef04eebb97c25e62554e08288a9ebb802a1f3f3d2b745049
---

# PO-Briefing: recherche-funde-kasten

- **Spec:** docs/specs/fast/recherche-funde-kasten.md
- **Issue:** #177
- **Erstellt:** 2026-12-26

## Was gebaut wird

Der Kasten „Passt einer dieser Belege?“ zeigt Recherche-Funde mit Sicherheit, Begründung und Fundort und lässt sie per Klick zuordnen.

## Sichtbare Änderung

- **Heute:** Der Kasten zeigt nur Regel-Vorschläge und Suchtreffer; Funde der Recherche sieht man dort nicht.
- **Danach:** Ein sicherer Fund steht ganz oben mit Marke „Sicher“, „Sicherheit 92 von 100“ und Begründung. Mittlere Funde stehen nach den Regel-Vorschlägen. Schwache Funde erscheinen nur als Hinweis „Nächster Schritt: beim Lieferanten anfordern“, ohne Zuordnen-Knopf.
- **Was wegfällt oder schlechter wird:** Nichts. Ohne Funde sieht der Kasten aus wie bisher.

## Definition of Done

Im lokal gestarteten Programm mit erfundenen Daten zeigt der Kasten sichere, mittlere und schwache Funde richtig, und ein Postfach-Fund lässt sich zuordnen.

## Wie geprüft wird

Automatische Tests prüfen Anzeige, Zuordnen und Fehlerfälle samt Oberfläche; ob die Stufen fachlich stimmen, prüfen sie nicht.

## Kritische Anmerkungen

- Solange die Schwellen leer sind (Messung #175), ist jeder Fund „schwach“: Der Zuordnen-Knopf erscheint praktisch noch nicht.
- Zusätzlich zur Anfrage: ein Weg, um die Datei eines Postfach-Funds vor dem Zuordnen anzusehen; archiviert nichts.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
