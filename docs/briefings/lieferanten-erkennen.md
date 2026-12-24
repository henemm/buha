---
spec_file: docs/specs/fast/lieferanten-erkennen.md
spec_sha256: ddff93888e594cb4b13c8c41d4913f53194f8889836c8f772fcae28b869a9fb7
spec_frozen_sha256: 3178345a3bf1d47ebf581e8b2ba0b28c6d5c2452aa0fa1b1279fbdbdbdd05f32
---

# PO-Briefing: lieferanten-erkennen

- **Spec:** docs/specs/fast/lieferanten-erkennen.md
- **Issue:** #2
- **Erstellt:** 2026-12-24

## Was gebaut wird

Bekannte Lieferanten werden ohne Rückfrage erkannt, und „Stimmt so“ gilt beim nächsten Beleg desselben Ausstellers.

## Sichtbare Änderung

- **Heute:** Belege bekannter Lieferanten landen oft als „Lieferant mehrdeutig“ in der Prüfung, und dieselbe Frage kommt nach „Stimmt so“ wieder.
- **Danach:** Der eigene Ort zählt nicht mehr als Treffer, Kurznamen wie „MuP“ werden erkannt, und ein zweiter Beleg desselben Ausstellers wird sicher vorkontiert.
- **Was wegfällt oder schlechter wird:** Nichts. Neu: Die eigene Anschrift muss einmal in der Konfiguration eingetragen werden.

## Definition of Done

Auf dem Server sind die offenen Vorschläge mit eingetragener Anschrift geprüft und in der Prüfansicht erscheinen bekannte Lieferanten nicht mehr als mehrdeutig.

## Wie geprüft wird

Automatische Tests belegen alle sieben Kriterien mit erfundenen Daten; die Wirkung auf echten Belegen zeigt nur die manuelle Prüfung auf dem Server.

## Kritische Anmerkungen

- Der Eintrag der eigenen Anschrift ist Handarbeit; ohne ihn bleibt die Ortsverwechslung bestehen.
- Der Hinweis auf „häufige Wörter erst ab 20 Belegtexten“ wird nicht geändert, nur die Ursache umgangen.
- Zusatz: Eine Liste kurzer Füllwörter wird ausgeschlossen, die niemand ausdrücklich verlangt hat.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
