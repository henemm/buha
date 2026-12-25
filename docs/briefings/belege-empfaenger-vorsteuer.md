---
spec_file: docs/specs/fast/belege-empfaenger-vorsteuer.md
spec_sha256: c9707f9615373179d90117399df04012b0f6ecc64178a552887a95425ec1bf08
spec_frozen_sha256: ef57c0e2a5667267d5013eb8921f22f7a1e7104210c124668c6fff0ab7af5162
---

# PO-Briefing: belege-empfaenger-vorsteuer

- **Spec:** docs/specs/fast/belege-empfaenger-vorsteuer.md
- **Issue:** #65
- **Erstellt:** 2026-12-25

## Was gebaut wird

Rechnungen über 250 € ohne Nennung der Firma werden unsicher und ohne Vorsteuer vorgeschlagen.

## Sichtbare Änderung

- **Heute:** Der Vorschlag übernimmt den ausgewiesenen Steuersatz, auch wenn die Rechnung an eine Person geht.
- **Danach:** Eine Rechnung über 595 € an eine Person, ohne Nennung der Firma, erscheint als unsicher, „ohne Steuer“, mit Grund „nicht auf die Firma ausgestellt“.
- **Was wegfällt oder schlechter wird:** Bei solchen Rechnungen entfällt der vorgeschlagene Vorsteuerschlüssel. Erkennt das Programm den Firmennamen nicht, trifft das auch richtig ausgestellte Rechnungen; dann musst du prüfen.

## Definition of Done

Im laufenden Programm erscheint eine solche Rechnung als unsicher, mit dem Grund „nicht auf die Firma ausgestellt“.

## Wie geprüft wird

Erfundene Beispiele prüfen alle sechs Regeln; sie zeigen nicht, ob die echten Fälle aus der Gesamtprüfung verschwinden.

## Kritische Anmerkungen

- Das Ticket-Beispiel (238 €) behält die Vorsteuer: Bis 250 € braucht eine Rechnung keinen Empfänger.
- Steht die Firma irgendwo im Text, gilt sie als Empfänger, auch bei Anschrift an eine Person.
- Ohne lesbaren Text oder hinterlegten Firmennamen bleibt der Vorsteuer-Vorschlag, ohne neue Warnung.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
