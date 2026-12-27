---
spec_file: docs/specs/fast/aufgabenseite-desktop.md
spec_sha256: 3cf3a880c350c9fe1aaf349000d30f5490670c82f14032fae26f98ba833fd09b
spec_frozen_sha256: b7ee26aacbe4a6ee86c8a765ce20a3cb80333471da288715679628fb516640bd
---

# PO-Briefing: aufgabenseite-desktop

- **Spec:** docs/specs/fast/aufgabenseite-desktop.md
- **Issue:** #202
- **Erstellt:** 2026-12-27

## Was gebaut wird

Die Aufgabenseite am Desktop zeigt Anhänge und Zahlungen in getrennten Reitern, Liste und Detail daneben.

## Sichtbare Änderung

- **Heute:** Zahlungen stehen unter einer langen Anhangsliste, das Detail ist nicht neben der Auswahl sichtbar.
- **Danach:** Reiter „Anhänge 12“ und „Zahlungen 3“ über der Liste; Liste und Detail rollen getrennt nebeneinander, Einleitung und Listenhinweis haben neuen Wortlaut.
- **Was wegfällt oder schlechter wird:** Die Zeile „Betreff“ (Anhang) sowie „Empfänger/Auftraggeber“ und „Bezahlt am“ (Zahlung) verschwinden aus den Angaben, bleiben aber in Titel und Unterzeile. Die Tab-Taste wechselt in der Liste den Reiter statt weiterzuspringen. Großbuchstaben in Abschnittsköpfen entfallen.

## Definition of Done

Bei 1440×900 sind erste Zahlungszeile sowie letzte Anhangzeile samt Detail ohne Rollen der Seite sichtbar, und Tab wechselt den Reiter.

## Wie geprüft wird

Automatische Browsertests prüfen alle zehn Kriterien mit erfundenen Daten am Desktop und Handy; Dunkeldarstellung wird nicht getestet.

## Kritische Anmerkungen

- Das Ticket verlangte „Tastaturbedienung unverändert“; Tab wechselt nun den Reiter. Entwurf A, vom PO gewählt, sieht das ausdrücklich vor.
- Das im Ticket genannte Prüfen der dunklen Darstellung hat keinen Test; die Spec verlässt sich auf gemeinsame Farbvariablen.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
