# ADR-0020: Gescannte und fotografierte Belege werden mit Tesseract gelesen

- **Status:** gilt
- **Datum:** 2026-12-25
- **Quelle:** Issue #68
- **Entscheidung von:** Betreiber (Möglichkeit a, über den Leitstand)

## Kontext

PDFs ohne Textebene (Scans) und Fotos lieferten beim Auslesen keine Angaben; alles musste von Hand ergänzt werden.

## Entscheidung

Das Auslesen nutzt für Belege ohne eigenen Text die freie Texterkennung Tesseract (Sprachen deutsch und englisch) und `pdftoppm` (Poppler) zum Umwandeln der PDF-Seiten. Beide laufen als Programme auf dem Server, ohne Cloud und ohne Kosten; kein Beleg verlässt den Server. Es gibt keine neue Python-Abhängigkeit. Ergebnis nur als Vorschlag wie bei Text-PDFs; Wörter mit schwacher Erkennungssicherheit werden weggelassen, schlecht Lesbares bleibt leer. Fehlt ein Programm, verhält sich BuHa wie zuvor (keine Angaben). Das Original im Archiv bleibt unverändert.

Verworfen: Lesen über ein Sprachmodell (Belege gingen nach außen, nicht messbar); nichts einbauen (dauerhaft Handarbeit).

## Folgen

Auf dem Server: `sudo apt install tesseract-ocr tesseract-ocr-deu tesseract-ocr-eng poppler-utils`. Laufzeit einige Sekunden je Seite, höchstens fünf Seiten. Ziffern können falsch erkannt werden; deshalb prüft der Betreiber den Vorschlag wie jeden anderen.
