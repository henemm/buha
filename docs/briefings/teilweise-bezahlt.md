---
spec_file: docs/specs/fast/teilweise-bezahlt.md
spec_sha256: 5a003f4374037c4c2d4120421824675964a911187f101cd15afd51c1260a3632
spec_frozen_sha256: d83f8c112db6679947e19273ff6f5ac57860d8817788d2d413351f44e4f03139
---

# PO-Briefing: teilweise-bezahlt

- **Spec:** docs/specs/fast/teilweise-bezahlt.md
- **Issue:** #5
- **Erstellt:** 2026-12-24

## Was gebaut wird

Die Belege-Ansicht zeigt bei nur teilweise bezahlten Rechnungen eine rote Marke, die Zahlungen und den noch offenen Betrag.

## Sichtbare Änderung

- **Heute:** Ein Beleg mit Ratenzahlungen sieht aus wie jeder andere; ob und wie viel fehlt, steht nirgends.
- **Danach:** Rechnung R-1001 über 480,00 € mit Zahlungen von 200,00 € und 100,00 € trägt die rote Marke „teilweise bezahlt“. Im Detail stehen Rechnungsbetrag, beide Zahlungen mit Datum und rot „Noch offen 180,00 €“.
- **Was wegfällt oder schlechter wird:** Nichts. Sobald alles bezahlt ist, verschwinden Marke und Angaben wieder.

## Definition of Done

Bei der Testrechnung R-1001 sieht man in Liste und Detail Marke, Zahlungen und 180,00 € offen; nach der Restzahlung ist alles verschwunden.

## Wie geprüft wird

Automatische Tests prüfen Berechnung und Schnittstelle; die Anzeige im Browser (AC-5, AC-6) wird nur am Beispielbeleg getestet.

## Kritische Anmerkungen

- Die Ursprungsanfrage war nur als Titel und PO-Entscheidung (Entwurf A) verfügbar, nicht als vollständiger Issue-Text.
- Die Entscheidung nennt die Marke im Kopf des Belegs; die Festlegungen beschreiben sie nur in Liste und Zahlungsblock.
- Überzahlte Belege (Summe größer als Rechnung) bekommen keine Marke und keinen Hinweis.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
