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
