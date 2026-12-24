# Mini-Spec: Übergabe festhalten und Nachlieferung

Issue: #108 (Epic #37, Schritt 2 von 4, Gesamtauftrag #25). Workflow: `quartal-nachlieferung`, Fast Track. Baut auf #23 auf (`belege datev-uebergabe`, Spec `docs/specs/datev/quartalspaket.md`). Folgeschritte: #109 (Übersicht je Quartal in BuHa), #110 (Knopf und Download). Entscheidungen: ADR-0013 (Paket auch bei Offenem, Offenes per Nachlieferung), ADR-0008 (Archiv nur lesen), ADR-0007 (Download statt Versand).

## Problem und Ziel

Seit #23 erzeugt `belege datev-uebergabe` bei jedem Aufruf ein Paket mit allem Gebuchten des Quartals. Niemand merkt sich, was schon beim Steuerbüro liegt. DATEV prüft beim Import eines Buchungsstapels keine Dubletten; ein zweites Paket für dasselbe Quartal würde jede Rechnung doppelt buchen. Außerdem verspricht BuHa bei „Kein Beleg nötig“, der Grund gehe „mit dem Quartal an das Steuerbüro“, das Paket enthält diese Zahlungen aber nicht.

Nach diesem Schritt hält BuHa jede echte Übergabe unveränderbar fest (wann, welche Belege mit welchen Konten, welche Zahlungen ohne Beleg) und legt das Paket in einem eigenen, nie überschriebenen Ordner ab. Jede weitere Übergabe desselben Quartals ist eine Nachlieferung und enthält nur, was noch nie übergeben wurde; ohne Neues entsteht keine Übergabe. Zahlungen ohne Beleg mit Grund liegen als eigene Liste im Paket, und die Anleitung ist für echte Übergaben geschrieben. Sichtbar wird das erst mit #110 (Knopf in BuHa); hier entsteht der Kern, den der Dienst dann aufruft.

## Scope

App-Code rund 200 Zeilen in 4 Dateien:

| Datei | Änderung | Zeilen |
|---|---|---|
| `src/belege/uebergaben.py` | NEU: Speicher `daten/uebergaben.sqlite`, Delta, `uebergib(...)` | ~110 |
| `src/belege/datev/paket.py` | `Zahlungen_ohne_Beleg.csv`, Paket ohne neue Buchungen, Anleitung für echte Übergaben und Probe | ~55 |
| `src/belege/cli.py` | `datev-uebergabe`: ohne `--ausgabe` echte Übergabe, mit `--ausgabe` Probe | ~20 |
| `src/belege/zuordnung.py` | `lies_ohne_beleg(pfad, von, bis)`, nur lesend | ~15 |

Tests (zählen nicht): `tests/test_uebergaben.py` (neu), `tests/test_cli.py`, `tests/test_datev.py`, `tests/test_zuordnung.py`; nur erfundene Daten. Doku: README (Befehl), `docs/architektur.md` (Speicher), `docs/betrieb.md` (Ablage der Übergaben, Sicherung).

Nicht dabei: Übersicht je Quartal (#109); Knopf, Download und Liste der Übergaben in BuHa, Sperre bei Platzhaltern (#110); Storno- oder Korrekturbuchungen für nachträglich geänderte Belege; Gutschriften und Belege mit mehreren Steuersätzen (bleiben offen wie in #23); Aufnahme der neuen Dateien in die Server-Sicherung (außerhalb dieses Repos). Keine Änderung an `extf.py`, `belegzip.py`, `archiv.py`, `buchungen.py`, Dienst und Oberfläche.

## Festlegungen

**Speicher `daten/uebergaben.sqlite`** (neben `buchungen.sqlite`, Rechte 600, WAL). Drei Tabellen, nur ergänzend; je Tabelle Trigger `BEFORE UPDATE` und `BEFORE DELETE` mit `RAISE(ABORT, 'Übergaben sind unveränderbar')`:

- `uebergabe (nr INTEGER PRIMARY KEY, quartal TEXT NOT NULL, lauf INTEGER NOT NULL, art TEXT NOT NULL CHECK (art IN ('erst','nachlieferung')), zeitpunkt TEXT NOT NULL, ordner TEXT NOT NULL, pruefsumme TEXT NOT NULL, programm TEXT NOT NULL, UNIQUE (quartal, lauf))` – `quartal` als `JJJJ-Qn`, `lauf` je Quartal ab 1, `pruefsumme` = SHA-256 der Datei `Pruefsummen.txt` des Pakets, `programm` = Programmversion.
- `uebergabe_beleg (sha256 TEXT PRIMARY KEY, uebergabe INTEGER NOT NULL REFERENCES uebergabe(nr), personenkonto, gegenkonto, schluessel, betrag, datum, rechnungsnummer)` – Momentaufnahme der Buchung, wie sie übergeben wurde. `sha256` ist über alle Quartale eindeutig: ein Beleg geht höchstens einmal ans Steuerbüro.
- `uebergabe_zahlung (finom_id TEXT PRIMARY KEY, uebergabe INTEGER NOT NULL REFERENCES uebergabe(nr), datum, betrag, gegenpartei, zweck, grund)` – Momentaufnahme der Zahlung ohne Beleg.

**Kern `uebergaben.uebergib(k, quartal, jetzt, probe=None)`** (für die Kommandozeile jetzt und den Dienst in #110):

1. Quartal prüfen (`quartal.grenzen`), gebuchte und offene Belege wie in #23 lesen (`buchungen.Speicher.lesend(...).gebuchte(von, bis, arten)`), Zahlungen ohne Beleg des Quartals lesen (`zuordnung.lies_ohne_beleg`, Quartal nach Zahlungsdatum).
2. In `BEGIN IMMEDIATE` auf `uebergaben.sqlite`: neu sind gebuchte Belege, deren `sha256` nicht in `uebergabe_beleg` steht, und Zahlungen, deren `finom_id` nicht in `uebergabe_zahlung` steht.
3. Nichts Neues (keine neuen Belege und keine neuen Zahlungen): keine Übergabe, kein Ordner, kein Eintrag; Rückgabe `None`.
4. Sonst: `lauf` = Zahl der Übergaben des Quartals + 1, `art` = `erst` bei Lauf 1, sonst `nachlieferung`. Paket mit `erzeuge_aus_posten(neu=True)` nach `daten/uebergaben/<JJJJ>-Q<n>_<lauf>` (Ordner neu, Rechte 700; vorhanden → Fehler, nichts überschrieben). Danach die drei Tabellen füllen und festschreiben.
5. Scheitert etwas nach dem Anlegen des Ordners, wird genau dieser neue Ordner entfernt und nichts eingetragen (Rollback). Scheitert die Archivprüfung (#23), entsteht der Ordner gar nicht.
6. Mit `probe=<ordner>`: dieselbe Auswahl (nur Neues), das Paket landet im angegebenen neuen Ordner, `uebergaben.sqlite` wird nicht angelegt und nicht beschrieben, die Anleitung trägt oben „PROBE – nicht an das Steuerbüro geben“.

Archiv, `buchungen.sqlite` und `bewegungen.sqlite` werden nur gelesen.

**Befehl `belege datev-uebergabe --quartal 2026-4`.** Ohne `--ausgabe` = echte Übergabe; Ausgabe „Übergabe 2026-Q4 Nr. 1 (erstes Paket) festgehalten: 3 Buchungen, 3 Belege, 2 Zahlungen ohne Beleg → <ordner>“ bzw. „… Nr. 2 (Nachlieferung) …“, dazu wie in #23 die offenen Belege je Grund und die Platzhalter-Warnung. Mit `-o/--ausgabe <ordner>` = Probe wie bisher, mit der Zeile „Probe, nicht festgehalten“. Nichts Neues: Ausgang 1, Meldung „Nichts Neues für 2026-4: im Quartal ist nichts gebucht, was noch nicht übergeben wurde, und keine neue Zahlung ohne Beleg (<n> Belege offen)“. Fehler wie in #23: Ausgang 1.

**`zuordnung.lies_ohne_beleg(pfad, von, bis)`.** Nur lesend (`mode=ro`): Zeilen aus `ohne_beleg` verknüpft mit `transaktion`, Zahlungsdatum (erste 10 Zeichen) von `von` bis `bis`; je Zeile `finom_id`, `datum`, `betrag` (Cent mit Vorzeichen), `gegenpartei`, `zweck`, `grund`, `zeitpunkt`; nach Datum, dann `finom_id`. Fehlt die Datei oder eine der Tabellen: leere Liste, nichts angelegt.

**`Zahlungen_ohne_Beleg.csv`** (nur wenn es neue Zahlungen ohne Beleg gibt): UTF-8 mit BOM (öffnet in Excel mit Umlauten), Semikolon, Kopfzeile `Datum;Betrag;Gegenpartei;Verwendungszweck;Grund;Festgehalten am`, Datum `TT.MM.JJJJ`, Betrag deutsch mit Vorzeichen (`-4,90`, `1.250,00`), Felder mit Semikolon oder Anführungszeichen nach CSV-Regeln in Anführungszeichen. Steht in `Pruefsummen.txt`.

**Paket ohne neue Buchungen.** Gibt es nur neue Zahlungen ohne Beleg, enthält das Paket nur `ANLEITUNG_Steuerberater.txt`, `Zahlungen_ohne_Beleg.csv` und `Pruefsummen.txt` (kein Stapel, kein ZIP, kein `ohne_Beleglink/`).

**Anleitung für echte Übergaben** (`ANLEITUNG_Steuerberater.txt`, ersetzt die #23-Fassung):

- Titel „Erstes Paket zum 4. Quartal 2026“ bzw. „Nachlieferung Nr. 1 zum 4. Quartal 2026“ (Nr. = Lauf − 1), Mandant, Zeitraum, „Erstellt am …“.
- Bei einer Nachlieferung der Satz „Dieses Paket enthält nur, was in früheren Paketen dieses Quartals noch nicht enthalten war. Bitte zusätzlich importieren und nichts ersetzen.“ und die Liste der früheren Übergaben des Quartals (Nr., Datum, Zahl der Buchungen und Zahlungen).
- Unverändert aus #23: Buchungsrichtung, „ohne Prüfung gebucht“, Stapel nicht festgeschrieben, der Satz zu Zahlungen aus dem Bankabruf, Inhalt, Kopfdaten mit PLATZHALTER, Weg A und B, Prüfsummen (Abschnitte zu Stapel und ZIPs nur, wenn es neue Buchungen gibt).
- Abschnitt „Zahlungen ohne Beleg“ (nur wenn vorhanden): je Zahlung Datum, Betrag, Gegenpartei und Grund, Hinweis auf `Zahlungen_ohne_Beleg.csv`.
- Zeile „Noch offen und nicht im Paket: <n> Belege; sie folgen mit einer Nachlieferung.“ (bei 0 entfällt sie).
- Abschnitt „Nach früherer Übergabe geändert“ (nur wenn vorhanden): Belege dieses Quartals aus `uebergabe_beleg`, deren heutige Buchung von der Momentaufnahme abweicht (Personenkonto, Gegenkonto, Schlüssel, Betrag oder Datum) oder die heute offen oder nicht mehr in diesem Quartal sind; je Beleg Datum, Rechnungsnummer, früher und heute, mit „Bitte prüfen und bei Bedarf von Hand korrigieren.“ Diese Belege gehen nicht noch einmal in den Stapel.

**Sicherung.** Die Server-Sicherung liegt außerhalb dieses Repos; `docs/betrieb.md` nennt die zu sichernden Dateien.

## Acceptance Criteria

- **AC-1:** Given eine erfundene `buchungen.sqlite` mit drei gebuchten und einem offenen Beleg in 2026-4, zwei Zahlungen ohne Beleg im Quartal und ein lokales Archiv / When `belege datev-uebergabe --quartal 2026-4` ohne `--ausgabe` läuft / Then Ausgang 0, es gibt `daten/uebergaben/2026-Q4_1/` mit Stapel (drei Zeilen), ZIPs, `Zahlungen_ohne_Beleg.csv` (zwei Zeilen), Anleitung und Prüfsummen, und `uebergaben.sqlite` hat eine Übergabe (Lauf 1, Art `erst`, Prüfsumme = SHA-256 von `Pruefsummen.txt`), drei Belege und zwei Zahlungen.
- **AC-2:** Given eine festgehaltene erste Übergabe / When derselbe Befehl ohne neue Buchungen und Zahlungen noch einmal läuft / Then Ausgang 1 mit einer Meldung, die „nichts gebucht“ und „noch nicht übergeben“ enthält, kein neuer Ordner und kein neuer Eintrag in `uebergaben.sqlite`.
- **AC-3:** Given eine erste Übergabe mit drei Belegen, danach ein weiterer gebuchter Beleg im Quartal (zum Beispiel ein früher unsicherer, jetzt geprüfter) / When der Befehl erneut läuft / Then entsteht `2026-Q4_2/` mit genau einer Buchungszeile und einem Beleg, die Übergabe hat Lauf 2 und Art `nachlieferung`, und die Anleitung trägt den Titel „Nachlieferung Nr. 1 zum 4. Quartal 2026“, den Satz „zusätzlich importieren und nichts ersetzen“ und die erste Übergabe in der Liste früherer Übergaben.
- **AC-4:** Given eine erste Übergabe, danach nur eine neue Zahlung mit „Kein Beleg nötig“ im Quartal / When der Befehl erneut läuft / Then enthält die Nachlieferung nur `ANLEITUNG_Steuerberater.txt`, `Zahlungen_ohne_Beleg.csv` mit dieser einen Zahlung und `Pruefsummen.txt`, keinen Stapel und kein ZIP.
- **AC-5:** Given `uebergaben.sqlite` mit einer Übergabe / When jemand per SQL eine Zeile in `uebergabe`, `uebergabe_beleg` oder `uebergabe_zahlung` ändern oder löschen will / Then bricht SQLite mit „Übergaben sind unveränderbar“ ab und die Zeilen sind unverändert.
- **AC-6:** Given der Ordner `daten/uebergaben/2026-Q4_1/` existiert schon, `uebergaben.sqlite` aber nicht (zum Beispiel nach einem Absturz) / When der Befehl läuft / Then Ausgang 1, keine Datei im vorhandenen Ordner verändert und kein Eintrag in `uebergaben.sqlite`.
- **AC-7:** Given das Schreiben in `uebergaben.sqlite` scheitert nach dem Erzeugen des Pakets (im Test erzwungen) / When `uebergib` läuft / Then gibt es den neuen Ordner danach nicht mehr, `uebergaben.sqlite` hat keine neue Übergabe, und der Fehler wird gemeldet (Ausgang 1).
- **AC-8:** Given eine erste Übergabe / When `belege datev-uebergabe --quartal 2026-4 -o <neuer Ordner>` läuft / Then entsteht das Paket mit nur den neuen Belegen im angegebenen Ordner, die Anleitung beginnt mit „PROBE – nicht an das Steuerbüro geben“, die Ausgabe sagt „Probe, nicht festgehalten“, und `uebergaben.sqlite` ist unverändert (ohne vorherige Übergabe wird sie gar nicht angelegt).
- **AC-9:** Given `bewegungen.sqlite` mit Zahlungen ohne Beleg am 30.09., 01.10. und 31.12.2026, einer Zahlung mit Zuordnung und einer ohne Eintrag / When `lies_ohne_beleg(pfad, 2026-10-01, 2026-12-31)` läuft / Then kommen genau die vom 01.10. und 31.12. mit Betrag, Gegenpartei, Zweck, Grund und Zeitpunkt zurück; fehlt die Datei, ist die Liste leer und keine Datei entsteht.
- **AC-10:** Given Zahlungen ohne Beleg mit den Beträgen −4,90 € und 1.250,00 € und einem Verwendungszweck mit Semikolon und Umlaut / When `Zahlungen_ohne_Beleg.csv` entsteht / Then beginnt die Datei mit dem UTF-8-BOM und der Kopfzeile `Datum;Betrag;Gegenpartei;Verwendungszweck;Grund;Festgehalten am`, die Beträge stehen als `-4,90` und `1.250,00`, das Datum als `TT.MM.JJJJ`, und das Feld mit Semikolon steht in Anführungszeichen und liest sich mit `csv` (Trennzeichen Semikolon) unverändert zurück.
- **AC-11:** Given eine erste Übergabe eines Belegs mit Gegenkonto 6805, danach eine Entscheidung auf Gegenkonto 6815 für denselben Beleg und ein neuer gebuchter Beleg / When die Nachlieferung entsteht / Then steht der geänderte Beleg nicht im Stapel, aber im Abschnitt „Nach früherer Übergabe geändert“ der Anleitung mit 6805 als früher und 6815 als heute.
- **AC-12:** Given ein Quartal mit zwei offenen Belegen neben den gebuchten / When die erste Übergabe entsteht / Then enthält die Anleitung „Noch offen und nicht im Paket: 2 Belege“, den Satz zu Zahlungen aus dem Bankabruf und bei fehlenden Nummern „PLATZHALTER“.
- **AC-13:** Given Archiv, `buchungen.sqlite` und `bewegungen.sqlite` vor dem Lauf / When eine echte Übergabe erfolgreich läuft / Then sind alle drei danach unverändert; neu sind nur `uebergaben.sqlite` (Rechte 600) und der Übergabe-Ordner (Rechte 700).
- **AC-14:** Given eine erste Übergabe für 2026-4 mit einem Beleg / When dieser Beleg später ein Datum in 2026-3 bekommt und für 2026-3 übergeben wird / Then ist er nicht im Paket für 2026-3 (ein Beleg geht nur einmal ans Steuerbüro).

## Was darf sich nicht ändern

- `belege datev-export` (TOML) und seine Dateien (Golden-Test aus #23).
- Die #23-Tests mit `--ausgabe` bleiben gültig (Probe ohne frühere Übergabe = alles Gebuchte).
- Archiv und alle vorhandenen Datenbanken werden nur gelesen; `extf.py`, `belegzip.py`, `buchungen.py`, Dienst und Oberfläche bleiben unverändert.

## Test Plan

- `tests/test_uebergaben.py` (neu): AC-1 bis AC-7, AC-11 bis AC-14 über `uebergib` und den Befehl, mit erfundener Datenbank und lokalem Archiv aus `tests/test_cli.py` (`_quartal_bestand`).
- `tests/test_cli.py`: AC-8 (Probe) und Nachweis, dass die #23-Tests unverändert grün sind.
- `tests/test_zuordnung.py`: AC-9. `tests/test_datev.py`: AC-10 (CSV) und Paket ohne Buchungen (AC-4).
- Alle zuerst rot, dann grün; danach die betroffenen Testdateien komplett.

## Manuelle Test-Schritte

Keine (Projektregel: keine manuellen Tests). Abnahme durch Claude in /60-validate: Probelauf in einen Wegwerf-Ordner (`-o`, nichts festgehalten), Anleitung und CSV lesen, Ordner danach löschen, nur Zahlen ins Issue. Eine echte Übergabe auf dem Server löst erst #110 aus.

## Definition of Done

- Alle AC-Tests grün, betroffene Testdateien und CI grün; Funktionen höchstens 50 Zeilen, App-Code höchstens 250 Zeilen in höchstens 5 Dateien.
- README, `docs/architektur.md`, `docs/betrieb.md` ergänzt.
- Kein echter Beleg und keine echte Zahlung in Tests, Spec oder Issue.

## Changelog

- 2026-12-23: Mini-Spec erstellt
