---
spec_file: docs/specs/fast/andere-anhaenge-suche.md
spec_sha256: 00efbc34832eb767721f3edeb5fbab8380fc00b8e3b0e390b1102092ecef3356
spec_frozen_sha256: 24991cc5f46f882b7d121693d6982492b60b218d9fc391977a43b60e9cf572c9
---

# PO-Briefing: andere-anhaenge-suche

- **Spec:** docs/specs/fast/andere-anhaenge-suche.md
- **Issue:** #170
- **Erstellt:** 2026-12-26

## Was gebaut wird

Bei einer Zahlung ohne Beleg kann man nach Absender, Betreff, Dateiname oder Betrag suchen und einen Fund zuordnen.

## Sichtbare Änderung

- **Heute:** Der Kasten „Passt einer dieser Belege?“ erscheint nur, wenn BuHa Vorschläge hat.
- **Danach:** Der Kasten steht bei jeder Zahlung, mit Suchfeld „Andere Anhänge, Mails und Belege durchsuchen“. Tippt man „Muster GmbH“, erscheinen bis zu zehn Treffer mit „Ansehen“ und „Zuordnen“; sonst „Nichts gefunden.“.
- **Was wegfällt oder schlechter wird:** Nichts. Nur der Fall „Zahlung ohne Vorschläge zeigt keinen Kasten“ entfällt.

## Definition of Done

Man findet in der Web-App per Suche einen Beleg, ordnet ihn einer Zahlung zu, und beide verschwinden aus den offenen Listen.

## Wie geprüft wird

Automatische Tests prüfen Suchregel, Schnittstelle und Bedienung in der Web-App mit erfundenen Daten; Optik prüft nur der Durchlauf mit Bildschirmfotos.

## Kritische Anmerkungen

- Wartezeit von 300 ms, Verwerfen veralteter Antworten und Fehlersatz haben keine eigene Acceptance Criterion; Tests dafür sind nicht zugesichert.
- Die Suche findet nur, was BuHa schon hat, nicht neue Mails im Postfach (bewusste Festlegung).

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
