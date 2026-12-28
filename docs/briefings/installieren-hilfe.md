---
spec_file: docs/specs/fast/installieren-hilfe.md
spec_sha256: 20642a9886a0d2db538c7ae0f1c1cd5092e57cd23cf9c7bb23cd2e8d83bf09cc
spec_frozen_sha256: 9d27d8761dc29e49360c3c740108a75bf22b28a19a5415691e8e47460c38ccbb
---

# PO-Briefing: installieren-hilfe

- **Spec:** docs/specs/fast/installieren-hilfe.md
- **Issue:** #285
- **Erstellt:** 2026-12-27

## Was gebaut wird

Auf dem Handy erklärt ein einmaliger Hinweis, wie BuHa auf den Startbildschirm kommt.

## Sichtbare Änderung

- **Heute:** Niemand erfährt, wie die App auf den Startbildschirm kommt.
- **Danach:** Nach dem Anmelden erscheint unten eine Karte „BuHa auf den Startbildschirm“. Beispiel iPhone in Safari: drei Schritte und „Verstanden“. Android bietet „Später“ und „Installieren“ oder, ohne Angebot des Browsers, zwei Schritte.
- **Was wegfällt oder schlechter wird:** Nichts verschwindet. Die Karte verdeckt unten einen Teil der Liste, bis man einen Knopf tippt.

## Definition of Done

Auf dem Handy erscheint die Karte einmal, nach einem Knopfdruck nie wieder, und in der installierten App gar nicht.

## Wie geprüft wird

Automatische Tests stellen Handys und Installationsangebot nach; das Verhalten auf echten iPhones oder Android-Geräten weisen sie nicht nach.

## Kritische Anmerkungen

- iPhone-Nutzer mit anderem Browser als Safari bekommen keinen Hinweis, obwohl das Ticket allgemein „iPhone“ nennt.
- Auch „Später“ beendet den Hinweis auf diesem Gerät für immer; erneut aufrufen kann man ihn nicht.
- Dass die Rückgängig-Leiste über der Karte liegt, ist festgelegt, aber in keinem Abnahmekriterium geprüft.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
