# Mini-Spec: Rechnung im Mailtext als Beleg aufnehmen (Schritt A von #154)

Issue: #154 (Teil von Epic #152). Workflow: `mailtext-belege`. Regeln statt Modell: Textmuster und Kopfzeilen der Mail. Regel-Nulllinie: Es gibt keine andere Quelle, die Rechnung steht nur im Mailtext. Ein Modell wäre erst nötig, wenn die Regel am erfundenen Messsatz unter dem Zielwert bleibt; das ist hier nicht belegt.

## Problem und Ziel

Manche Lieferanten schicken die Rechnung als Mailtext ohne Anhang. Die Suche `has:attachment` holt solche Mails nie. Danach holt ein zweiter Suchlauf Mails ohne Anhang, beurteilt sie nach Regeln und archiviert die Mail selbst als Original (`.eml`). Unsichere Mails (Massenmail, Rechnung nur hinter einem Link) landen als offener Eintrag in der Merkliste, nichts wird geraten.

## Scope

App-Code rund 220 Zeilen in fünf Dateien: `src/belege/eingang/gmail.py` (Suche, Mail laden, `.eml` als Fund, `hole`-Rückfall), `src/belege/erkennung.py` (neu `beurteile_mail`), `src/belege/config.py` (neuer Schlüssel `gmail.suche_mail`), `src/belege/cli.py` (Suche übergeben, Bericht), `src/belege/auslesen.py` (Mailtext für die Zahlungszuordnung lesen). Falls nötig eine Zeile in `formate.py` für den Typ `message/rfc822`. Dazu ADR-0022. Keine neue Abhängigkeit (nur `email` und `html.parser` der Standardbibliothek), keine Änderung am Archivformat, neuer Konfigurationsschlüssel `gmail.suche_mail`, keine neue Berechtigung.

Nicht dabei: Herunterladen von Rechnungen hinter Links (eigenes Folge-Issue unter #152, Schritt B), Anzeige der Mail im Viewer (zunächst nur Download), Mails aus dem Gesendet-Ordner.

## Festlegungen

- **Suche:** `gmail.suche_mail`, Vorgabe `-has:attachment -in:sent -in:drafts -in:spam -in:trash (Rechnung OR Invoice OR Beleg OR Quittung OR Receipt OR Gutschrift)`; leer = aus (bisheriges Verhalten). Zeitraum wie bei `suche` (#153).
- **Original:** die ganze Mail als `.eml` (Rohform von Gmail), Dateiname `Mail_<Datum>_<Betreff-Kurzform>.eml`, `quelle=gmail`, `quell_id=<mail_id>/mail`, Teil `mail`. Doppelschutz über den Hash der `.eml` wie bei jedem Beleg.
- **BELEG** nur, wenn alle Bedingungen zusammen zutreffen: Belegwort im Betreff, Betrag im Mailtext, Rechnungs- oder Belegnummer im Mailtext, keine Massenmail (`List-Unsubscribe`), keine Werbewörter (Rabatt, Angebot, Aktion, Newsletter).
- **UNKLAR** (offener Eintrag mit Grund): Massenmail mit Belegwort, Rechnung nur per Link („Rechnung per Link, nicht geladen“), fremder Empfänger.
- **KEIN_BELEG:** Belegwort nur im Text ohne Nummer und Betrag; privat bezahlt (wie bei PDF); Rechnungsnummer schon als PDF-Beleg bekannt.
- **Vorgemerkte Mail erneut holen:** `hole` liefert zum Hash der `.eml` die Mail selbst, wenn kein Anhang zum Hash passt.
- **Messung:** erfundener Messsatz (Regel-Spalte), echte Mails nur lesend über die Abnahme-Instanz; Zahlen und Namen daraus bleiben auf dem Server.

## Acceptance Criteria

- **AC-1:** Given eine erfundene Mail ohne Anhang, Betreff „Ihre Rechnung Nr. 12345“, Text mit Betrag „19,99 €“ und „Rechnungsnummer 12345“ / When `beurteile_mail` prüft / Then lautet das Urteil BELEG.
- **AC-2:** Given eine erfundene Massenmail mit `List-Unsubscribe`, Betreff „Rechnung“ und Werbewort „Rabatt“ / When `beurteile_mail` prüft / Then ist es kein BELEG (UNKLAR mit Grund).
- **AC-3:** Given eine Mail „Ihre Rechnung steht bereit“ mit nur einem Link und ohne Betrag / When `beurteile_mail` prüft / Then lautet das Urteil UNKLAR mit Grund „Rechnung per Link, nicht geladen“.
- **AC-4:** Given eine Mail mit Belegwort nur im Text, ohne Rechnungsnummer und Betrag / When `beurteile_mail` prüft / Then lautet das Urteil KEIN_BELEG.
- **AC-5:** Given eine Mail, deren Rechnungsnummer schon als PDF bekannt ist / When `beurteile_mail` prüft / Then lautet das Urteil KEIN_BELEG.
- **AC-6:** Given ein Fake-Postfach mit einer BELEG-Mail ohne Anhang und `suche_mail` gesetzt / When `importiere` läuft / Then liegt im Archiv eine `.eml` mit `quelle=gmail` und `quell_id` `<mail_id>/mail`.
- **AC-7:** Given derselbe Lauf wird wiederholt / When `importiere` erneut läuft / Then entsteht kein zweiter Beleg (Hash-Doppelschutz).
- **AC-8:** Given `suche_mail` ist leer / When `importiere` läuft / Then wird keine Mail ohne Anhang geholt und das bisherige Verhalten bleibt unverändert.
- **AC-9:** Given eine UNKLAR-Mail in der Merkliste / When `hole` die Mail über Mail-Kennung und Hash erneut lädt / Then kommt die `.eml` zurück (kein Anhang nötig), bei gelöschter Mail `None`.
- **AC-10:** Given eine archivierte `.eml` mit Betrag und Nummer im Text / When das Auslesen läuft / Then liefert es Betrag und Datum aus dem Mailtext für die Zahlungszuordnung.
- **AC-11:** Given die Fake-Mails aus AC-1 bis AC-5 als Messsatz / When die Regel läuft / Then stimmt jedes Urteil (keine Fehlentscheidung im erfundenen Satz).

## Was darf sich nicht ändern

Anhang-Läufe (`suche`, `has:attachment`), Erkennung von PDFs, Merkliste, Archiv-Hash und Zeitraum-Logik (#153) bleiben unverändert.

## Test Plan

`tests/test_erkennung.py` AC-1 bis AC-5, AC-11; `tests/test_gmail.py` (Fake-Gmail-Dienst) AC-6 bis AC-9; `tests/test_auslesen.py` AC-10. Nur erfundene Mails, zuerst rot, dann grün; danach Lauf von test_erkennung, test_gmail, test_auslesen, test_cli, test_vorlage.

## Definition of Done

Alle AC belegt, betroffene Tests grün, Ablauf lokal mit erfundener Mail durchgespielt (`belege gmail` im Probelauf mit Fake-Dienst, dann in der Web-App als Beleg mit Download der Mail sichtbar), ADR-0022 geschrieben, Folge-Issue für Schritt B unter #152 angelegt.
