---
spec_file: docs/specs/fast/versionszeile-pruefen-aktualisieren.md
spec_sha256: 8218f962564a5d4c1cf44250efbf2c263a9953dd2d7e55d19b7551589fca9610
spec_frozen_sha256: 11b50fa042766941d979bc0d6051c53aea135c5bd4c592264240f7de9800c7bb
---

# PO-Briefing: versionszeile-pruefen-aktualisieren

- **Spec:** docs/specs/fast/versionszeile-pruefen-aktualisieren.md
- **Issue:** #237
- **Erstellt:** 2026-12-27

## Was gebaut wird

Im Konto-Menü lässt sich selbst nach einer neueren Fassung suchen; wartet eine, steht dort direkt „Aktualisieren“.

## Sichtbare Änderung

- **Heute:** Im Konto-Menü steht nur die Version mit Wort. Nach „Später“ auf der Karte ist eine wartende neue Fassung nicht mehr erreichbar.
- **Danach:** Unter der Version steht „Auf Neueres prüfen“ mit kurzer Rückmeldung, etwa „Aktuell: Es gibt keine neuere Version.“. Wartet eine Fassung, steht „Neue Version verfügbar: Wort“ und „Aktualisieren“, auch nach „Später“.
- **Was wegfällt oder schlechter wird:** Nichts.

## Definition of Done

Der Menüpunkt prüft ehrlich (aktuell, ohne Netz, gestört) und bietet eine wartende Fassung auch nach „Später“ zum Aktualisieren an.

## Wie geprüft wird

Automatische Browsertests in Chromium und WebKit decken jede Anforderung samt Fehlerfällen ab; der echte Ablauf wird zusätzlich von Hand durchgespielt.

## Kritische Anmerkungen

- Abweichung: Der Knopf steht im Konto-Menü unter der Version, nicht „neben dem Versionswort“; Grund ist die Verlegung durch #266.
- Umsetzung erst nach #266 (Konto-Menü); bis dahin ist nichts baubar.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
