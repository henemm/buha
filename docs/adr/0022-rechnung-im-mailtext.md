# ADR-0022: Rechnung im Mailtext wird nach Regeln als Mail archiviert

- **Status:** gilt
- **Datum:** 2026-12-26
- **Quelle:** Issue #154 (Schritt A von Epic #152), Spec `docs/specs/fast/mailtext-belege.md`
- **Entscheidung von:** Tech Lead

## Kontext

Manche Lieferanten schicken die Rechnung als Mailtext ohne Anhang. Die Suche `has:attachment` holt solche Mails nie, der Beleg fehlt der Buchhaltung. Es gibt keine andere Quelle: Die Rechnung steht nur in der Mail.

## Entscheidung

Ein zweiter Suchlauf (`[gmail] suche_mail`, Vorgabe `-has:attachment -in:sent -in:drafts -in:spam -in:trash (Rechnung OR Invoice OR Beleg OR Quittung OR Receipt OR Gutschrift)`, leer = aus) holt Mails ohne Anhang im selben Zeitraum wie die Anhang-Suche. Feste Regeln beurteilen Betreff, Text und Kopfzeilen (`erkennung.beurteile_mail`), kein Modell:

- **Beleg** nur, wenn alles zusammen zutrifft: Belegwort im Betreff, Betrag und Rechnungs- oder Belegnummer im Text, keine Massenmail (`List-Unsubscribe`), keine Werbewörter (Rabatt, Angebot, Aktion, Newsletter), kein fremder Rechnungsempfänger.
- **Unklar** (offen in der Merkliste, mit Grund): Massenmail oder Werbung mit Belegwort, Rechnung nur per Link („Rechnung per Link, nicht geladen“), fremder Empfänger, Belegwort ohne Betrag oder Nummer.
- **Kein Beleg:** kein Belegwort im Betreff und keine Rechnungsangaben, privat bezahlt, Rechnungsnummer schon als PDF bekannt.

Original ist die ganze Mail in der Rohform von Gmail als `.eml` (`Mail_<Datum>_<Betreff-Kurzform>.eml`, `quell_id` `<mail_id>/mail`); der Doppelschutz läuft wie bei jedem Beleg über den Hash. Für die Zahlungszuordnung liest das Auslesen den Text der Mail (Textteil, sonst HTML als Text). Nur Standardbibliothek (`email`, `html.parser`), keine neue Abhängigkeit, keine neue Berechtigung.

## Alternative

Ein Sprachmodell entscheidet über die Mail: nicht nötig, solange die Regel den erfundenen Messsatz fehlerfrei trifft, und schwerer nachzuvollziehen. Rechnungen hinter Links herunterladen: eigener Schritt B unter #152.

## Folgen

Mails mit Rechnung im Text landen ohne Handgriff im Archiv; unsichere Fälle liegen in der Merkliste und werden dort entschieden. Der Viewer bietet die Mail zunächst nur zum Herunterladen an. Mails aus dem Gesendet-Ordner bleiben außen vor.

## Nachtrag #350 (2026-12-28)

In der Nachsuche je offener Zahlung (ADR-0026) zählt eine Bestätigungsmail ohne Anhang und ohne Belegwort im Betreff als Beleg, wenn alles zusammen passt: Absender vom Betreiber als Belegquelle der Gegenpartei genannt (ADR-0028, nicht nur gelernt), Bestell- oder Transaktionsnummer im Text (nicht schon als Rechnung bekannt), Endbetrag genau gleich der Zahlung (Fremdwährung über den EZB-Kurs im Spielraum der Recherche), nicht privat bezahlt, kein fremder Rechnungsempfänger. Umgewertet werden nur die Gründe „keine Rechnung im Mailtext“, „Rechnungsangaben ohne Belegwort im Betreff“, „Belegwort ohne Betrag oder Nummer“ und „Rechnung per Link, nicht geladen“; Grund dann „Bestätigung einer genannten Belegquelle“, Original wie oben die `.eml`. Ändert sich der Erkennungsstand (`nachsuche.ERKENNUNG`), durchsucht die Nachsuche offene Zahlungen einmal neu. Sonst unverändert: der normale Lauf `belege gmail`, nicht genannte Absender, Mails mit Anhang.

Nachtrag 28.12.2026 (Abnahme am Server): Die Bestell- oder Transaktionsnummer wird auch erkannt, wenn die Zeilen mit CRLF enden oder ein geschütztes Leerzeichen folgt, wie in echten Mails. Dafür steht `nachsuche.ERKENNUNG` auf 2, damit offene Zahlungen einmal neu durchsucht werden.

## Nachtrag #357 (2026-12-28)

Zu jedem Mail-Beleg legt BuHa von selbst eine PDF-Fassung ab: Betreff als Titel, darunter Von, An und Datum, darunter der Text der Mail (Textteil, sonst HTML als Text). Original bleibt die `.eml` unter `dokumente/<sha256>`; die Fassung liegt zusätzlich unter `fassungen/<sha256>.pdf`, wird genau einmal geschrieben und nie geändert (im Betrieb wie alles im Bucket unter der Aufbewahrungsfrist). Der Schlüssel verknüpft sie mit dem Original. Erzeugt wird sie mit `pdf.py` ohne Browser und ohne neue Abhängigkeit (ADR-0040): gleiche Mail, gleiche Bytes. Der tägliche Lauf trägt mit `belege mailfassungen` jede fehlende Fassung nach, auch für schon archivierte Mails, nur ergänzend.

BuHa zeigt eine Mail in der Belegansicht und in „Buchungen zum Prüfen“ als diese PDF (fehlt sie noch, frisch erzeugt, dieselbe Datei); das Übergabepaket ans Steuerbüro enthält die PDF statt der `.eml`, mit der GUID des Originals. Für die Buchungsvorschläge liest `kontieren` den Text der Mail statt ihrer Rohform mit allen Kopfzeilen; früher roh gespeicherte Texte werden einmal neu gelesen.

**Alternative:** Chromium über Playwright rendert das HTML der Mail originalgetreu, gibt es aber im Dienst auf dem Server nicht (ADR-0040) und liefert nicht bei jedem Lauf dieselben Bytes. Bilder und Gestaltung der Mail fehlen in der Fassung; der Inhalt steht vollständig darin, das Original bleibt abrufbar. Kippt ADR-0040, kann die Fassung mit Chromium entstehen, als neue Fassung neben der alten.
