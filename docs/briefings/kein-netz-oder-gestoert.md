---
spec_file: docs/specs/fast/kein-netz-oder-gestoert.md
spec_sha256: a27eb5217a0b2389d3b42af3296628a1cbb8d667635e061932c59c739cf69918
spec_frozen_sha256: 2dc20acecaad477b67c153b5f7a18e663cb07030fc1837155d3c5e626fc6559f
---

# PO-Briefing: kein-netz-oder-gestoert

- **Spec:** docs/specs/fast/kein-netz-oder-gestoert.md
- **Issue:** #281
- **Erstellt:** 2026-12-27

## Was gebaut wird

BuHa sagt beim Laden getrennt, ob dein Netz fehlt oder BuHa gestört ist, und fragt selbst nach.

## Sichtbare Änderung

- **Heute:** Bei jeder Störung steht „Keine Verbindung.“ Die Zeile verschwindet schon, wenn das Netz zurückkommt.
- **Danach:** Ohne Netz steht „Kein Netz. BuHa versucht es von selbst wieder.“ Bei Störung steht „BuHa ist gerade gestört, an deinem Netz liegt es nicht. …“ Nach 30 Sekunden fragt BuHa nach; die Zeile geht erst nach echter Antwort.
- **Was wegfällt oder schlechter wird:** Bei Belegen mit Datenbankstörung steht nicht mehr „Das Archiv ist gerade nicht erreichbar.“, sondern der Störungssatz. Kurze Meldungen nach einem Tipp bleiben.

## Definition of Done

Ohne Netz und bei gestörtem Dienst erscheinen eigene Sätze, auch beim Start, und die Zeile verschwindet erst nach echter Antwort.

## Wie geprüft wird

Browser-Tests in Chromium und WebKit belegen beide Fälle, die Nachfrage nach 30 Sekunden und das späte Verschwinden; der echte Betrieb nicht.

## Kritische Anmerkungen

- Zeitüberschreitung bei vorhandenem Netz zeigt „Kein Netz“, weil Netz und Dienst ohne Fremdabfrage nicht trennbar sind (Spec begründet es).

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
