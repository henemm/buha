---
spec_file: docs/specs/fast/beleg-ablegen.md
spec_sha256: 4274050bcf884065ce37b00f189ac0951e9a8b01b5ee79317c65639cf246825a
spec_frozen_sha256: 488d891cf94dcb606e3314661b1cf2eb3e54eed1e80eb79214094d836fd18f1d
---

# PO-Briefing: beleg-ablegen

- **Spec:** docs/specs/fast/beleg-ablegen.md
- **Issue:** #253
- **Erstellt:** 2026-12-27

## Was gebaut wird

Eine bestätigte, geprüfte Datei wird archiviert und der Zahlung zugeordnet oder als offener Anhang gemerkt.

## Definition of Done

Eine erfundene Datei lässt sich im laufenden Dienst ablegen, ansehen und archivieren, und alle elf Abnahmekriterien sind durch Tests belegt.

## Wie geprüft wird

Automatische Tests mit erfundenen Dateien decken jedes Kriterium ab; die Bedienoberfläche (Schritt 3, #254) wird nicht geprüft.

## Kritische Anmerkungen

- Zusatz: Ein offener Anhang aus Upload liegt als Kopie im Ordner; bleibt liegen, wenn dieselbe Datei später per Mail archiviert wird (harmlos).
- Das Urteil beim Ablegen berücksichtigt auch Archivbelege ohne gespeicherte Angaben; das ist strenger als beim Prüfen (Befund aus #252).

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
