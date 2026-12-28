# Mini-Spec: Schon archivierte Mails mit Rechnungslink nachladen und der Zahlung zuordnen

Issue: #278 (Schritt 2 von #249, Teil von #152, Epic #14). Workflow: `link-nachladen`, Fast Track. Regeln statt Modell: dieselben Regeln wie im täglichen Lauf (#235) und beim Archivieren (#249, ADR-0037); ohne Modell geht es, weil Linkadresse, Antworttyp und Belegerkennung schon dort entscheiden.

## Problem und Ziel

Mails mit Rechnungslink, die vor #249 archiviert oder einer Zahlung zugeordnet wurden, liegen nur als Mail (`quell_id <mail_id>/mail`) im Archiv; die Rechnung hinter dem Link (`<mail_id>/link`) fehlt. Der tägliche Lauf überspringt sie, weil die Mail schon archiviert ist. Ein einmaliger Befehl `belege link-nachladen` holt die Rechnung nach, legt sie zusätzlich ins Archiv und hängt sie an dieselbe Zahlung wie die Mail. Es kommt nur etwas dazu; nichts wird ersetzt oder gelöscht.

## Scope

App-Code rund 110 Zeilen in vier Dateien:

| Datei | Änderung |
|---|---|
| `src/belege/linkreparatur.py` (neu) | Kandidaten aus dem Index finden, Mail aus dem Archiv lesen, `gmail.mit_link`, `gmail.nimm_fund`, Zuordnung ergänzen, Bericht |
| `src/belege/zuordnung.py` | `Speicher.ergaenze_wie(mail_sha, datei_sha, jetzt) -> int` |
| `src/belege/cli.py` | Befehl `link-nachladen [--trocken]` in der Sperre `kern.sperre` |
| `README.md` | Befehl in der Befehlsliste |

Tests (zählen nicht): `tests/test_linkreparatur.py`, `tests/test_zuordnung.py`, `tests/test_cli.py`; Fake-Archiv (`LokalesArchiv` im Prüfordner), erfundener Abruf, erfundene Mails (`.example`) und Zahlungen. Keine neue Abhängigkeit, kein neuer Konfigurationsschlüssel, keine Änderung an Archivformat, Tabellenaufbau oder täglichem Lauf.

Nicht dabei: Mails ohne Rechnungslink, Anmelden in Kundenportalen, Ändern oder Löschen im Archiv, die DATEV-Deckung (`datev_deckung`), doppelte Buchungsvorschläge Mail und Datei (besteht seit #235, eigenes Thema).

## Festlegungen

- **Kandidat:** ein Eintrag im Index (`manifest.lese_index(k.index_pfad)`) mit `quelle` `gmail` oder `imap` und `quell_id` `<mail_id>/mail`, dessen Mail-Text (`erkennung.mail_text` der archivierten `.eml`, nur lesend über `archiv.lese(dokument_schluessel(sha))`) mindestens einen Rechnungslink nach `erkennung.rechnungslinks` enthält. Das ist dieselbe Abgrenzung wie in `vorlage.mit_rechnung` (#249). Alle anderen Einträge werden nicht angefasst.
- **Schon nachgeladen:** gibt es im Index einen Eintrag mit `quell_id <mail_id>/link`, wird nichts geladen; es wird nur die Zuordnung ergänzt (Wiederanlauf nach Abbruch zwischen Archiv und Datenbank), mit der Prüfsumme dieses Eintrags.
- **Laden:** Fund aus den Index-Angaben (`mail_id`, `dateiname`, `empfangen_am`, `quell_info`, `quelle`, Teil `mail`, Mail-Text) und `gmail.mit_link(fund, linkabruf.lade, k.regeln, erkennung.Bekannt())`: dieselben Schutzregeln des Abrufs und dieselbe Belegprüfung wie im täglichen Lauf. Kein ladbarer Beleg → die Mail wird mit dem Grund gemeldet, nichts geschrieben.
- **Ablegen:** `gmail.nimm_fund(archiv, link_fund, bericht, k.index_pfad)` mit `quell_id <mail_id>/link`; nur ergänzen, „schon vorhanden“ (gleiche Prüfsumme) gilt als Erfolg.
- **Zuordnung:** `Speicher.ergaenze_wie(mail_sha, datei_sha, jetzt)` fügt in einer Transaktion (`BEGIN IMMEDIATE`) je Zeile der Mail in `zuordnung` (`finom_id`, `betrag`, `regel`) eine Zeile `(finom_id, datei_sha, betrag, regel, jetzt, PROGRAMM)` ein, nur wenn `datei_sha` noch keiner anderen Zahlung zugeordnet ist; eine schon vorhandene gleiche Zeile bleibt (Einfügen, nie Ändern). Die Zeile der Mail bleibt. Rückgabe: Zahl der neuen Zeilen. Gehört die Datei schon einer anderen Zahlung, wird nichts eingefügt und die Mail mit „Datei gehört schon zu einer anderen Zahlung“ gemeldet. Mail ohne Zuordnung: nur archivieren.
- **Regel der neuen Zeile:** die der Mail (gleiche Bedeutung, auch bei `teil` mit dem Teilbetrag). Herkunft steht in `programm` und im Protokoll. Verworfen: eigene Regel `link-nachgeladen`, weil sie bei Teilzahlungen (#140) und beim Lernen bestätigter Namen (#168) als neue, unbekannte Regel wirken würde.
- **Reihenfolge je Mail:** erst Archiv, dann Datenbank; bricht der Lauf dazwischen ab, ergänzt der nächste Aufruf nur die Zuordnung.
- **`--trocken`:** lädt die Links (nur lesend) und zeigt, was abgelegt und zugeordnet würde; schreibt nichts in Archiv, Index oder Datenbank.
- **Sperre:** der Befehl läuft in `kern.sperre` (wie `gmail`); ist sie belegt, endet er mit Meldung und Exit-Code ≠ 0, ohne etwas zu tun.
- **Ausgabe** (nur in der Konsole auf dem Server): je Kandidat eine Zeile mit Dateiname der Mail und Ergebnis („nachgeladen, an <n> Zahlung(en)“, „nachgeladen, ohne Zahlung“, „nur Zuordnung ergänzt“, „schon vollständig“, „nicht ladbar: <Grund>“, „Datei gehört schon zu einer anderen Zahlung“), am Ende die Summen je Ergebnis. Exit-Code 0, auch wenn einzelne Links nicht ladbar sind; ≠ 0 bei Archiv- oder Datenbankfehler.

## Acceptance Criteria

- **AC-1:** Given eine erfundene archivierte Mail „Ihre Quittung“ mit Link `https://shop.example/receipts/abc/download`, einer Zahlung zugeordnet (Regel `eindeutig`), und ein Abruf, der ein erkennbares Rechnungs-PDF liefert / When `belege link-nachladen` läuft / Then liegt das PDF mit `quell_id <mail_id>/link` im Archiv, die Zahlung hat zusätzlich eine Zeile mit der Prüfsumme des PDFs (gleiche Regel und gleicher Betrag), und die Zeile der Mail ist unverändert.
- **AC-2:** Given dieselbe Mail und derselbe Abruf / When `belege link-nachladen --trocken` läuft / Then zeigt die Ausgabe „nachgeladen, an 1 Zahlung(en)“ als vorgesehen, und Archiv, Index und Datenbank sind byte-gleich wie vorher.
- **AC-3:** Given eine archivierte Mail mit Rechnungslink, deren Link nur eine Anmeldeseite liefert (oder ein PDF, das kein Beleg ist) / When der Befehl läuft / Then wird nichts archiviert und nichts zugeordnet, und die Ausgabe nennt „nicht ladbar:“ mit dem Grund aus #235.
- **AC-4:** Given eine Mail, deren `<mail_id>/link` schon im Archiv liegt, deren Datei aber noch nicht an der Zahlung der Mail hängt / When der Befehl läuft / Then wird kein Link abgerufen, und die Zahlung bekommt die fehlende Zeile („nur Zuordnung ergänzt“).
- **AC-5:** Given der Befehl ist einmal vollständig gelaufen / When er ein zweites Mal läuft / Then wird kein Link abgerufen, nichts geschrieben, und jede Mail steht als „schon vollständig“.
- **AC-6:** Given eine Mail, deren nachgeladene Datei schon einer anderen Zahlung zugeordnet ist / When der Befehl läuft / Then wird keine Zeile eingefügt, und die Ausgabe nennt „Datei gehört schon zu einer anderen Zahlung“.
- **AC-7:** Given eine archivierte Mail mit Rechnungslink ohne Zuordnung / When der Befehl läuft / Then wird das PDF archiviert, keine Zuordnung angelegt („nachgeladen, ohne Zahlung“).
- **AC-8:** Given eine Mail, die zwei Zahlungen mit Regel `teil` zugeordnet ist / When der Befehl läuft / Then bekommt jede der beiden Zahlungen eine Zeile mit der Prüfsumme des PDFs, ihrem Teilbetrag und Regel `teil`.
- **AC-9:** Given ein archivierter PDF-Anhang und eine archivierte Mail ohne Rechnungslink / When der Befehl läuft / Then wird kein Link abgerufen, und beide bleiben ohne Zusatz.
- **AC-10:** Given die Sperre des Laufs ist belegt / When der Befehl startet / Then endet er mit Meldung und Exit-Code ≠ 0, ohne Archiv oder Datenbank anzufassen.

## Klarstellungen

- **Link-Datei liegt schon unter anderer Herkunft im Archiv** (gleiche Prüfsumme, etwa derselbe PDF-Anhang; Befund F001 der Prüfung): Sie wird nicht erneut abgelegt, es entsteht kein `<mail_id>/link`-Eintrag; behandelt wird sie wie „schon nachgeladen“ („nur Zuordnung ergänzt“ bzw. „schon vollständig“). Weil kein Eintrag sie markiert, ruft jeder Lauf diesen Link erneut nur lesend ab; geschrieben wird nichts. AC-5 gilt hier für „nichts geschrieben, schon vollständig“, nicht für „kein Abruf“.

## Was darf sich nicht ändern

Täglicher Lauf samt Nachlauf (#235), Archivieren und Zuordnen mit Link-Fall (#249), bestehende Zeilen in `zuordnung`, `datev_deckung`, `ohne_beleg`, Archiv-Originale und Doppelschutz.

## Test Plan

`tests/test_linkreparatur.py` AC-1 bis AC-9 (Fake-Archiv, erfundener Abruf, Speicher im Prüfordner); `tests/test_zuordnung.py` `ergaenze_wie` (AC-1, AC-6, AC-8, Wiederholung ohne Doppel); `tests/test_cli.py` AC-2 und AC-10 über den Befehl. Nur erfundene Mails und Adressen (`.example`), zuerst rot, dann grün; danach test_gmail, test_vorlage, test_zuordnung, test_cli.

## Definition of Done

AC-1 bis AC-10 belegt, betroffene Tests grün, lokal mit erfundenem Archiv durchgespielt (trocken und echt, zweiter Lauf ohne Änderung), ausgeliefert, auf dem Server erst `--trocken`, dann echt ausgeführt (außerhalb des täglichen Laufs), Ergebnis in Worten ohne Auszählung als Kommentar in #278, Issue geschlossen.
