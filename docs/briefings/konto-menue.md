---
spec_file: docs/specs/fast/konto-menue.md
spec_sha256: 1f9f21f5360b821a24f5828f4487e95c7f36f8b6332dedfcef6c03cb1253340b
spec_frozen_sha256: 0c9b4db5f29d969fa4374acde474049a77a5fdd2e8f29884dd6abca137efedf4
---

# PO-Briefing: konto-menue

- **Spec:** docs/specs/fast/konto-menue.md
- **Issue:** #266
- **Erstellt:** 2026-12-27

## Was gebaut wird

Der Knopf „Abmelden“ oben rechts wird zum „Konto“-Menü mit Versionsname, „Was ist neu“ und „Abmelden“.

## Sichtbare Änderung

- **Heute:** Oben rechts stehen „Tastenkürzel“ und „Abmelden“. Der Versionsname steht nur im Tastenkürzel-Blatt, Neuerungen nur einmal in der Karte nach einer Aktualisierung.
- **Danach:** „Konto“ öffnet ein kleines Menü: Versionsname, „Was ist neu“ (eigenes Fenster, alle Neuerungen, neueste zuerst), „Abmelden“.
- **Was wegfällt oder schlechter wird:** Der eigene Knopf „Abmelden“ in der Kopfzeile entfällt; Abmelden braucht einen Klick mehr. Der Versionsname verschwindet aus dem Tastenkürzel-Blatt.

## Definition of Done

Oben rechts öffnet „Konto“ ein Menü mit Version, Neuerungen und Abmelden, per Maus und Tastatur bedienbar, in Chromium und WebKit.

## Wie geprüft wird

Browser-Tests mit erfundenen Daten prüfen jede Anforderung; ob es gut aussieht, zeigt nur die Sichtprüfung.

## Kritische Anmerkungen

- Die Wahl zwischen Variante A (kleines Menü) und B (alles in einem Feld) hat der PO noch nicht ausdrücklich getroffen.
- Umsetzung wartet auf #258 und #272 im Hauptstand; ohne sie fehlt die Grundlage.

## Freigabe-Frage

Soll Variante A gebaut werden: „Konto“-Menü mit Neuerungen im eigenen Fenster, statt Variante B mit allem in einem Feld?

## Ampel

Ampel: rot
