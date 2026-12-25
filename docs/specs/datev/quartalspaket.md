---
entity_id: quartalspaket
type: feature
created: 2026-12-23
updated: 2026-12-23
status: draft
version: "1.0"
workflow: quartalsuebergabe
tags: [datev, uebergabe, paket, cli]
---

# Quartalspaket aus den Buchungen eines Quartals

Issue: #23 (Epic #37, Schritt 1 von 4, Gesamtauftrag #25). Workflow: `quartalsuebergabe`. Folgeschritte: #108 (Übergabe festhalten, Nachlieferung, Zahlungen ohne Beleg als CSV), #109 (Übersicht je Quartal in BuHa), #110 (Knopf und Download). Entscheidungen: ADR-0013 (eigene Seite, Paket auch bei Offenem), ADR-0008 (Archiv nur lesen), ADR-0007 (Download statt Versand).

## Approval

- [ ] Approved

## Purpose

Das Paket fürs Steuerbüro entsteht heute nur aus einer von Hand geschriebenen TOML-Liste und bucht „Bank an Aufwand“. Die geprüften und die sicheren Buchungen stehen aber schon in `daten/buchungen.sqlite` mit Personenkonto, Gegenkonto und Steuerschlüssel. Dieser Schritt erzeugt aus den gebuchten Belegen eines Quartals ein Paket (EXTF-Stapel, Beleg-ZIPs, Anleitung, Prüfsummen) im üblichen DATEV-Format: Aufwand an Kreditor, Ausgangsrechnung Debitor an 4400. Der Schritt ist ein Befehl auf der Kommandozeile; BuHa ändert sich nicht sichtbar.

## Ziel

- `belege datev-uebergabe --quartal 2026-4 --ausgabe <ordner>` schreibt das Paket eines Quartals in einen neuen Ordner.
- Die Auswahl „gebucht“ und „offen“ ist eine eigene, getestete Funktion (`buchungen.gebuchte`), die #109 später für die Übersicht wiederverwendet.
- Der bestehende Befehl `belege datev-export` (TOML) liefert nach dem Umbau genau dieselben Dateien wie vorher (Golden-Test).

## Nicht-Ziele

- Übergabe festhalten, `uebergaben.sqlite`, Nachlieferung nur mit Neuem, Zahlungen ohne Beleg als CSV, Umschreiben der Anleitung für echte Übergaben (alles #108).
- Übersicht je Quartal (#109), Knopf, Download, Liste bisheriger Übergaben (#110), Sperre des Knopfs bei fehlenden Nummern (#110).
- Versand direkt aus BuHa und Übergabe per Claude (nicht im Gesamtauftrag).
- Zahlungen „Kreditor an Bank“: BuHa liefert sie nicht, das Steuerbüro bucht sie aus dem Bankabruf; sonst Doppelbuchung.
- Änderungen an `extf.py`, `belegzip.py`, `archiv.py`, am Dienst und an der Oberfläche.
- Belege mit mehreren Steuersätzen aufteilen (#98), Gutschriften erkennen.

## Source

- **File:** `src/belege/datev/paket.py`, `src/belege/datev/quartal.py` (neu), `src/belege/buchungen.py`, `src/belege/cli.py`
- **Identifier:** `paket.erzeuge_aus_posten`, `paket.lade_liste`, `paket.posten_aus_buchungen`, `quartal.grenzen`, `buchungen.Speicher.gebuchte`, `cmd_datev_uebergabe`

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `datev/extf.py` | module | `Buchung`, `Kopf`, `buchungsstapel`, `dateiname` unverändert nutzen |
| `datev/belegzip.py` | module | `ZipBeleg`, `baue_zip`, Belegkreise unverändert nutzen |
| `archiv.py` | module | Belege nur lesend holen (`oeffne(k).lese(dokument_schluessel(sha))`), danach Hash prüfen (ADR-0008) |
| `buchungen.py` | module | Tabellen `vorschlag`, `entscheidung`, `konto_name` (gespeichert mit #96, geprüft mit #22) |
| `config.py` | module | `DatevKonfig`: Berater-, Mandantennummer, Bankkonto, Sachkontenlänge, `wj_beginn` |
| #101 | issue | Anzeige „Ohne Prüfung gebucht“ (offen); die Regel für „gebucht“ gilt hier schon |
| #98 | issue | Belege mit mehreren Steuersätzen (offen); bleiben bis dahin außerhalb des Pakets |

## Scope

### Affected Files

| File | Change Type | Description | Zeilen (App-Code) |
|------|-------------|-------------|-------------------|
| `src/belege/datev/paket.py` | MODIFY | `lade_liste` von `erzeuge_aus_posten` trennen, `erzeuge` bleibt Hülle; `Posten.personenkonto`; Buchungsrichtung über Personenkonten; `posten_aus_buchungen`; Anleitungsabschnitt für das Quartalspaket; `erzeuge` in Teilfunktionen (je höchstens 50 Zeilen) | +110/-35 |
| `src/belege/datev/quartal.py` | CREATE | `grenzen("2026-4")` liefert Anfang und Ende, klare Fehlermeldung bei ungültiger Eingabe | +20 |
| `src/belege/buchungen.py` | MODIFY | `Speicher.gebuchte(von, bis, arten)` liefert gebuchte und offene Belege des Zeitraums | +45 |
| `src/belege/cli.py` | MODIFY | Befehl `datev-uebergabe` und Parser-Eintrag | +40 |
| `tests/test_datev.py` | MODIFY | Golden-Test TOML-Export, Buchungsrichtung, Posten aus Buchungen, Anleitung | Tests, zählen nicht |
| `tests/test_buchungen.py` | MODIFY | `gebuchte` mit allen Fällen | Tests, zählen nicht |
| `tests/test_cli.py` | MODIFY | `datev-uebergabe` Ende-zu-Ende mit erfundenem Archiv und erfundener Datenbank | Tests, zählen nicht |
| `tests/golden/datev_export/` | CREATE | Referenzdateien des TOML-Exports, erzeugt mit dem Stand vor dem Umbau | Testdaten |
| `config.example.toml` | unverändert | `[datev]` bleibt, nur Prüfung, dass der Kommentar zu den Platzhaltern noch stimmt | 0 |

### Estimated Changes

- Dateien App-Code: 4 (eine neu), Tests und Testdaten zusätzlich.
- LoC App-Code: +220/-35, davon rund 60 Zeilen Umbau ohne neues Verhalten. Das liegt unter der Grenze von 250 Zeilen und 5 Dateien. Wird es bei der Umsetzung knapper, bleibt die Anleitung bis #108 kurz.

## Implementation Details

### Trennen von Laden und Erzeugen (paket.py)

`erzeuge(liste, ausgabe, dk, archiv, jetzt)` ruft künftig `lade_liste(liste, archiv)` und danach `erzeuge_aus_posten(posten, von, bis, bezeichnung, ausgabe, dk, jetzt, neu=False)` auf. Alles ab „Belege einsammeln“ bis zu den Prüfsummen wandert unverändert in `erzeuge_aus_posten` und wird dabei in Teilfunktionen zerlegt (Kopf bauen, Belege sammeln, Buchungszeilen bauen, ZIPs schreiben), jede höchstens 50 Zeilen. Mit `neu=True` wird der Ausgabeordner mit `mkdir(exist_ok=False)` angelegt, ein vorhandener Ordner führt zu einem Fehler (nichts wird überschrieben); mit `neu=False` bleibt das heutige Verhalten des TOML-Exports.

### Posten und Buchungsrichtung

`Posten` bekommt das optionale Feld `personenkonto: int | None = None`. Ohne Personenkonto bleibt alles wie bisher (Bank gegen Gegenkonto). Mit Personenkonto gilt:

| Art des Postens | Soll (EXTF Konto, S) | Haben (EXTF Gegenkonto) | BU-Schlüssel |
|---|---|---|---|
| Eingangsrechnung (Personenkonto 70000 bis 99999) | Aufwandskonto (`Posten.konto`) | Kreditor (`personenkonto`) | Schlüssel des Belegs (401, 402, 506, 511, leer) |
| Ausgangsrechnung (Personenkonto 10000 bis 19999) | Debitor (`personenkonto`) | Erlöskonto, hier 4400 (`Posten.konto`) | leer (Automatikkonto) |

Der Belegkreis folgt aus der Kontonummer des Personenkontos (7xxxx Eingang, 1xxxx Ausgang); ein Personenkonto außerhalb dieser Bereiche gehört nicht ins Paket und wird als offen gemeldet. Der Umsatz ist immer positiv (`vorschlag.betrag` in Cent durch 100). Belegfeld 1 ist die bereinigte Rechnungsnummer, der Buchungstext der Name des Personenkontos aus `konto_name` (höchstens 60 Zeichen; fehlt der Name, die Rechnungsnummer). Das Belegdatum ist `vorschlag.datum`, das Beleg-ZIP enthält das Archivdokument, die Zusatzinformation „Beleg-SHA256“ bleibt wie bisher.

### Posten aus Buchungen

`posten_aus_buchungen(gebucht, archiv)` macht aus den Zeilen von `gebuchte` `Posten`. Jedes Dokument wird mit `archiv.lese(dokument_schluessel(sha))` gelesen (nur lesend) und gegen seinen SHA-256 geprüft. Fehlt ein Dokument oder stimmt der Hash nicht, bricht der Befehl mit Fehler ab, bevor der Ausgabeordner angelegt wird; es entsteht kein halbes Paket.

### gebuchte(von, bis) (buchungen.py)

Quartal und Zeitraum richten sich nach dem Belegdatum (`vorschlag.datum`, Text JJJJ-MM-TT, Europe/Berlin). Die Funktion liefert zwei Listen: gebucht und offen, jede Zeile mit Kennung, Personenkonto, Gegenkonto, Schlüssel, Betrag in Cent, Datum, Rechnungsnummer, Dateiname, Name des Personenkontos und (bei offen) einem Grund.

| Fall | Ergebnis | Maßgebliche Werte |
|---|---|---|
| Entscheidung vorhanden (bestätigt oder geändert) | gebucht | Konto, Gegenkonto, Schlüssel aus der Entscheidung |
| keine Entscheidung, Stufe sicher oder wahrscheinlich | gebucht | Werte aus dem Vorschlag |
| keine Entscheidung, Stufe unsicher | offen, Grund „unsicher“ | – |
| Schlüssel des Vorschlags ist `mehrere` (#98), auch mit Entscheidung | offen, Grund „mehrere Steuersätze“ | – |
| Datum oder Betrag fehlt | offen, Grund „ohne Datum“ bzw. „ohne Betrag“ | Zeilen ohne Datum gehören zu keinem Quartal und werden nur als Zahl gemeldet |
| Konto oder Gegenkonto fehlt | offen, Grund „ohne Konto“ | – |
| Art „gutschrift“, Personenkonto Kreditor (#4) | gebucht als Gegenbuchung (Aufwand im Haben an Kreditor, gleicher Schlüssel) | `gutschrift: True` |
| Art „gutschrift“, Personenkonto Debitor | offen, Grund „Gutschrift an Kunden“ | – |
| kein Eintrag in `beleg_angaben` (Art unbekannt) | offen, Grund „Art unbekannt“ | – |

Gutschriften sind in `vorschlag` nicht unterscheidbar, weil das Vorzeichen in `vorschlag.betrag` verloren geht (`int(abs(...))`). Die Art des Belegs („rechnung“ oder „gutschrift“) steht aber im Zwischenstand `beleg_angaben` in `bewegungen.sqlite`, den `buchungen.lies_angaben(pfad)` schon heute nur lesend liefert. Der Befehl liest ihn und gibt `gebuchte(von, bis, arten)` die Art je SHA-256 mit. Gutschriften und Belege ohne Eintrag bleiben offen, damit nie eine Gutschrift als Rechnung mit positivem Betrag ans Steuerbüro geht (Entscheidung des Tech Leads: „Gutschriften bleiben vorerst offen“). Seit #4 werden Lieferanten-Gutschriften gegengebucht (Spec `gutschrift-ins-paket`).

### Quartalsgrenzen (quartal.py)

`grenzen("2026-4")` gibt `(date(2026, 10, 1), date(2026, 12, 31))` zurück; gültig sind JJJJ-1 bis JJJJ-4, auch mit `Q` davor (`2026-Q4`). Alles andere (`2026-5`, `2026`, Text) wirft `ValueError` mit einer Meldung wie „Quartal muss JJJJ-1 bis JJJJ-4 heißen, zum Beispiel 2026-4“. Liegt das Quartal nicht in einem Wirtschaftsjahr (`wj_beginn` nicht 01-01), meldet der Befehl den Fehler von `Kopf.pruefe()` verständlich.

### Befehl belege datev-uebergabe (cli.py)

Aufruf: `belege datev-uebergabe --quartal 2026-4 --ausgabe <ordner>` (Kurzform `-o`). Ablauf: Quartal prüfen, `buchungen.sqlite` im Datenordner neben `zustand.json` lesen (wie `dienst._buchungen_db`), `gebuchte` aufrufen, Archiv öffnen, `posten_aus_buchungen`, `erzeuge_aus_posten(neu=True)`. Die Ausgabe nennt nur Zahlen und Ordnernamen: Anzahl Buchungen und Belege, Anzahl offener Belege je Grund, bei Platzhaltern den Hinweis auf Berater- und Mandantennummer und das Bankkonto. Ausgang 0 bei Erfolg, 1 bei Fehler (ungültiges Quartal, vorhandener Ordner, Dokument fehlt oder beschädigt, nichts Gebuchtes im Quartal).

### Platzhalter

Fehlen Berater- oder Mandantennummer, setzt das Paket wie bisher 1001 und 1; die Anleitung markiert sie mit „PLATZHALTER“, der Befehl warnt auf der Konsole. Das Bankkonto wird im Quartalspaket nicht gebraucht (keine Zahlungen), die Anleitung nennt es dort nicht als offene Frage.

### Inhalt des Pakets

Ordner mit `EXTF_Buchungsstapel_<von>_<bis>.csv`, `Belege_Eingang_…zip` und `Belege_Ausgang_…zip` (nur wenn Belege dieses Kreises vorhanden), dem Ausweichweg `ohne_Beleglink/`, `ANLEITUNG_Steuerberater.txt` und `Pruefsummen.txt`, also dasselbe wie heute. Der Stapel ist nicht festgeschrieben.

## Expected Behavior

- **Input:** Quartal und neuer Ausgabeordner; `buchungen.sqlite` und Archiv des Servers.
- **Output:** Ordner mit dem Paket; Zusammenfassung auf der Konsole.
- **Side effects:** Nur der neue Ordner wird geschrieben. Datenbank und Archiv werden nur gelesen; es gibt keinen Eintrag „übergeben“ (kommt mit #108).

## Known Limitations

- Mehrfaches Erzeugen für dasselbe Quartal liefert jedes Mal alles Gebuchte (kein Delta, kein Festhalten); erst #108 verhindert eine zweite Übergabe derselben Belege.
- Kundengutschriften kommen nicht ins Paket, sie bleiben offen (siehe oben); ebenso Belege, deren Art im Zwischenstand fehlt.
- Zahlungen und Zahlungen ohne Beleg stehen nicht im Paket.
- Der Name im Buchungstext ist der Name des Personenkontos, nicht der Rechnungsaussteller aus dem Beleg.

## Risiken

| Risiko | Gegenmaßnahme |
|---|---|
| Falsche Buchungen gehen ans Steuerbüro und machen dort Mehrarbeit (mittleres Risiko) | Unsichere ohne Entscheidung, Gutschriften, Belege unbekannter Art und alle mit mehreren Steuersätzen bleiben draußen; Stapel nicht festgeschrieben; die Anleitung nennt, was „ohne Prüfung gebucht“ heißt |
| Umbau von `erzeuge` ändert den TOML-Export unbemerkt | Golden-Test mit festen Daten, Referenz vor dem Umbau erzeugt |
| ZIP-Dateien enthalten einen Zeitstempel und sind sonst nicht byte-gleich | Der Test setzt `time.time` fest (`zipfile` liest die Zeit daraus), sonst vergleicht er die ZIP-Inhalte Datei für Datei |
| Doppelbuchung mit Zahlungen | Das Paket enthält nur Rechnungen; die Anleitung sagt, dass Zahlungen aus dem Bankabruf gebucht werden |
| Doppelbuchung bei erneutem Erzeugen | Bis #108 nur Entwicklungs- und Probeläufe; die Anleitung für echte Übergaben kommt mit #108, der Knopf (#110) erst danach |
| Archiv beschädigt oder Dokument fehlt | Hash-Prüfung, Abbruch vor dem Anlegen des Ordners |
| Berater- oder Mandantennummer fehlen | Platzhalter, sichtbar in Anleitung und Konsole |

## Test Plan

### Automated Tests (TDD RED)

Alle Daten sind erfunden (Beispielfirma, Musterstrom, Konten 70001 und 10011, Beträge 119,00 und 107,00).

- [ ] **Golden-Test TOML-Export** (`tests/test_datev.py`): GIVEN eine feste Beispielliste und feste Zeit (`jetzt` und `time.time`) WHEN `paket.erzeuge` läuft THEN stimmen alle Dateien einschließlich Prüfsummen Byte für Byte mit `tests/golden/datev_export/` überein; die Referenz stammt vom Stand vor dem Umbau.
- [ ] **Richtung Eingangsrechnung:** GIVEN ein Posten mit Personenkonto 70001, Gegenkonto 6805, Schlüssel 401, 119,00 WHEN der Stapel entsteht THEN steht in der Zeile Konto 6805 im Soll an Gegenkonto 70001 mit BU 401 und Umsatz 119,00.
- [ ] **Richtung Ausgangsrechnung:** GIVEN ein Posten mit Personenkonto 10011, Gegenkonto 4400, leerem Schlüssel WHEN der Stapel entsteht THEN steht Konto 10011 im Soll an Gegenkonto 4400, BU leer.
- [ ] **Belegkreis aus Kontonummer:** GIVEN je ein Posten mit 70001 und 10011 und je ein Archivbeleg WHEN die ZIPs entstehen THEN liegt der erste in `Belege_Eingang…zip`, der zweite in `Belege_Ausgang…zip`; Personenkonto 50000 erscheint nicht im Paket.
- [ ] **gebuchte, Entscheidung:** GIVEN ein unsicherer Vorschlag mit Entscheidung „geändert“ auf andere Konten WHEN `gebuchte` läuft THEN ist er gebucht mit den Werten der Entscheidung.
- [ ] **gebuchte, ohne Prüfung:** GIVEN je ein sicherer und ein wahrscheinlicher Vorschlag ohne Entscheidung WHEN `gebuchte` läuft THEN sind beide gebucht mit den Werten des Vorschlags.
- [ ] **gebuchte, offen:** GIVEN ein unsicherer Vorschlag ohne Entscheidung, einer mit Schlüssel `mehrere` (auch mit Entscheidung), einer ohne Datum, einer ohne Betrag WHEN `gebuchte` läuft THEN stehen alle in der Liste „offen“ mit dem jeweiligen Grund und nicht in „gebucht“.
- [ ] **gebuchte, Gutschrift:** GIVEN ein sicherer Vorschlag, dessen Art in `beleg_angaben` „gutschrift“ ist, und einer ohne Eintrag in `beleg_angaben` WHEN `gebuchte` läuft THEN stehen beide in „offen“ mit Grund „Gutschrift“ bzw. „Art unbekannt“.
- [ ] **gebuchte, Zeitraum:** GIVEN Belege am 30.09., 01.10., 31.12. und 01.01. WHEN `gebuchte(2026-10-01, 2026-12-31)` läuft THEN sind nur die vom 01.10. und 31.12. enthalten.
- [ ] **Quartalsgrenzen:** GIVEN `2026-1`, `2026-4`, `2026-Q2` WHEN `grenzen` läuft THEN kommen 01.01.–31.03., 01.10.–31.12., 01.04.–30.06. zurück; GIVEN `2026-5`, `2026`, `abc` THEN `ValueError` mit der Meldung zum Format.
- [ ] **Archiv beschädigt:** GIVEN ein gebuchter Beleg, dessen Archivinhalt nicht zum SHA-256 passt, WHEN `datev-uebergabe` läuft THEN Ausgang 1, Meldung nennt den Fehler, der Ausgabeordner existiert nicht.
- [ ] **Ordner vorhanden:** GIVEN der Ausgabeordner existiert schon WHEN der Befehl läuft THEN Ausgang 1 und die vorhandenen Dateien sind unverändert.
- [ ] **Ende zu Ende:** GIVEN erfundene `buchungen.sqlite` (zwei Eingangs-, eine Ausgangsrechnung, ein offener Fall) und ein lokales Archiv WHEN `belege datev-uebergabe --quartal 2026-4 --ausgabe <neu>` läuft THEN Ausgang 0, der Stapel hat drei Buchungszeilen, zwei ZIPs, Anleitung und Prüfsummen, und die Ausgabe nennt einen offenen Beleg.
- [ ] **Keine Zahlungsbuchung:** GIVEN die Ende-zu-Ende-Daten und Bankkonto 1800 in der Konfiguration WHEN das Paket erzeugt ist THEN enthält keine Zeile des Stapels 1800 als Konto oder Gegenkonto, und `ANLEITUNG_Steuerberater.txt` enthält den Satz, dass Zahlungen aus dem Bankabruf gebucht werden.
- [ ] **Leeres Quartal:** GIVEN eine `buchungen.sqlite` nur mit Belegen aus 2026-3 bzw. nur mit offenen Belegen in 2026-4 WHEN `belege datev-uebergabe --quartal 2026-4` läuft THEN Ausgang 1, die Meldung sagt, dass im Quartal nichts Gebuchtes liegt, und der Ausgabeordner existiert nicht.
- [ ] **Platzhalter:** GIVEN keine Berater- und Mandantennummer in der Konfiguration WHEN der Befehl läuft THEN steht „PLATZHALTER“ in der Anleitung und eine Warnung auf der Konsole.
- [ ] **Archiv und Datenbank nur lesend:** GIVEN Archiv und Datenbank vor dem Lauf WHEN der Befehl gelaufen ist THEN sind beide unverändert (Dateien und Prüfsummen gleich).

### Abnahme auf dem Server (Claude selbst, in /60-validate)

Claude erzeugt das Paket für ein Quartal mit eigenen Buchungen in einen Wegwerf-Ordner (Archiv und Datenbank nur lesend), legt die Stapeldatei neben ein Kontoblatt aus DATEV (Lernmaterial, ADR-0002) und prüft Konten, Richtung und Schlüssel. Nichts davon geht ans Steuerbüro; der Ordner wird nach der Auswertung gelöscht, das Ergebnis (nur Zahlen, keine Belegdaten) kommt ins Issue.

## Acceptance Criteria

- **AC-1:** Given eine feste TOML-Beispielliste und feste Zeit / When `belege datev-export` nach dem Umbau läuft / Then sind alle erzeugten Dateien einschließlich `Pruefsummen.txt` Byte für Byte gleich der Referenz aus dem Stand vor dem Umbau.
- **AC-2:** Given ein Posten mit Personenkonto 70001, Aufwandskonto 6805, Schlüssel 401 und Betrag 119,00 / When der Stapel erzeugt wird / Then enthält er eine Zeile mit Konto 6805 im Soll, Gegenkonto 70001, BU-Schlüssel 401 und Umsatz 119,00.
- **AC-3:** Given ein Posten mit Personenkonto 10011 und Gegenkonto 4400 ohne Schlüssel / When der Stapel erzeugt wird / Then enthält er eine Zeile mit Konto 10011 im Soll, Gegenkonto 4400 und leerem BU-Schlüssel, und der Beleg liegt im ZIP des Belegkreises Ausgang.
- **AC-4:** Given Vorschläge mit Entscheidung, sichere und wahrscheinliche ohne Entscheidung, unsichere ohne Entscheidung, einer mit Schlüssel `mehrere`, einer ohne Datum, einer ohne Betrag, eine Gutschrift, einer ohne Eintrag in `beleg_angaben` / When `gebuchte` für das Quartal läuft / Then sind nur die ersten drei Gruppen gebucht (bei Entscheidung mit deren Werten), die übrigen stehen mit Grund in der Liste „offen“.
- **AC-5:** Given Belege vom 30.09., 01.10., 31.12. und 01.01. / When das Quartal `2026-4` verlangt wird / Then enthält das Paket nur die Belege vom 01.10. und 31.12., und der Stapelzeitraum ist 01.10.2026 bis 31.12.2026.
- **AC-6:** Given die Eingaben `2026-5`, `2026` und `abc` als Quartal / When `belege datev-uebergabe` läuft / Then endet der Befehl mit Ausgang 1 und einer Meldung, die das richtige Format (zum Beispiel `2026-4`) nennt, und es entsteht kein Ordner.
- **AC-7:** Given ein bereits vorhandener Ausgabeordner / When der Befehl läuft / Then endet er mit Ausgang 1 und keine vorhandene Datei im Ordner wird verändert oder überschrieben.
- **AC-8:** Given ein gebuchter Beleg, dessen Archivinhalt nicht zum gespeicherten SHA-256 passt oder fehlt / When der Befehl läuft / Then endet er mit Ausgang 1 und nennt den Fehler, und der Ausgabeordner wird nicht angelegt.
- **AC-9:** Given fehlende Berater- und Mandantennummer / When das Paket erzeugt wird / Then steht in `ANLEITUNG_Steuerberater.txt` der Vermerk „PLATZHALTER“ bei beiden Nummern, und der Befehl warnt auf der Konsole.
- **AC-10:** Given ein Quartal mit gebuchten Belegen / When das Paket erzeugt ist / Then enthält es keine Zahlungsbuchung (keine Zeile mit Konto 1800 oder dem konfigurierten Bankkonto), und die Anleitung sagt, dass Zahlungen aus dem Bankabruf gebucht werden.
- **AC-11:** Given Archiv und `buchungen.sqlite` vor dem Lauf / When der Befehl erfolgreich läuft / Then sind beide danach unverändert; nur der neue Ausgabeordner ist hinzugekommen.
- **AC-12:** Given ein Quartal ohne einen gebuchten Beleg / When der Befehl läuft / Then endet er mit Ausgang 1 und der Meldung, dass im Quartal nichts Gebuchtes liegt, und es entsteht kein Ordner.

## Was darf sich nicht ändern

- Der TOML-Export (`belege datev-export`) und seine Ausgabedateien (AC-1).
- `extf.py` und `belegzip.py` (keine Änderung, auch nicht an den GUIDs).
- BuHa zeigt nichts Neues; `dienst.py`, Oberfläche und Schnittstellen bleiben.

## Definition of Done

- Alle Tests grün (Golden-Test zuerst gegen den alten Stand erzeugt und dort grün), Funktionen höchstens 50 Zeilen, App-Code höchstens 250 Zeilen in höchstens 5 Dateien.
- Spec vom Betreiber freigegeben, Adversary-Dialog ohne offene Befunde.
- Kein Echtdaten-Beleg in Tests oder Spec.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine neue; es gelten ADR-0013, ADR-0008 und ADR-0007.
- **Rationale:** Die Entscheidungen dieses Schritts (Buchungsrichtung über Personenkonten, Zahlungen nicht im Paket, Quartal nach Belegdatum, was als gebucht gilt) folgen der üblichen Kontierung und den Entscheidungen des Tech Leads; sie sind rückholbar, weil nur ein neuer Befehl entsteht. Eine ADR wäre erst nötig, wenn die Zahlungen doch von BuHa geliefert würden.

## Changelog

- 2026-12-23: Initial spec created
- 2026-12-23: Gutschriften und unbekannte Art bleiben offen (Art aus `beleg_angaben`); Tests für AC-10 und AC-12 ergänzt; Abnahme auf dem Server durch Claude statt manueller Prüfung
