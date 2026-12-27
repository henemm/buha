# Spec: Beleg an BuHa geben, Schritt 1: Datei prüfen, nichts schreiben (#252)

Issue: #252. Workflow: `beleg-an-buha-geben`. ADR: keine neue (siehe unten); baut auf ADR-0008, ADR-0014, ADR-0025 und ADR-0033 auf.

Teil 1 von 3 (Aufteilung aus der Analyse, `docs/context/beleg-an-buha-geben.md`): (1) Prüfen, (2) Ablegen inklusive offener Anhang ohne Mail (#253), (3) Oberfläche (#254). Dieser Schritt ist allein auslieferbar und prüfbar, weil er nichts verändert.

## Problem und Ziel

Heute kennt BuHa nur Wege, bei denen der Betreiber vorher eine Zahlung oder einen offenen Anhang wählt. Der neue Weg „Beleg an BuHa geben“ soll eine Datei ohne Vorwahl entgegennehmen und nach den Regeln des täglichen Laufs sagen, was sie wäre: schon da, kein Beleg, Beleg zu genau einer offenen Zahlung oder Beleg ohne Zahlung. Weil das Archiv unveränderbar ist (ADR-0008) und ADR-0014 eine Bestätigung vor dem Ablegen verlangt, kommt zuerst nur das Urteil. Dieser Schritt liefert das Urteil als Server-Weg und als reine Funktion, die Ablegen (#253) später unverändert wiederverwendet (der Server urteilt dort neu, ohne dem Client zu glauben).

## Scope

App-Code (4 Dateien, geschätzt rund 140 Zeilen, keine Funktion über 50 Zeilen):

| Datei | Änderung | Inhalt |
|---|---|---|
| `src/belege/belegpruefung.py` | neu | reine Funktion `urteile(...)` für das Urteil in fester Reihenfolge, dazu ein nur lesender Leser für Zahlungen, vergebene Paare und Angaben archivierter Belege (`mode=ro`, legt nichts an) |
| `src/belege/erkennung.py` | ändern | `bestand_zwischengespeichert(ordner, regeln)`: liest den DATEV-Bestand einmal und lädt ihn nur neu, wenn sich der Ordner geändert hat |
| `src/belege/dienst.py` | ändern | Weg `POST /api/beleg/pruefen`, Handler `beleg_pruefen`, Routenzeile; verwendet `NACHREICHEN_MAX`, `_nachreichen_dateiname`, `_nachreichen_passt` |
| `src/belege/texte_de.py` | ändern | Sätze zu den Urteilen und Gründen (Schlüssel `pruefen.*`) |

Tests (mit erfundenen Daten): `tests/test_belegpruefung.py` (neu), `tests/test_dienst.py` (Abschnitt „#252“ neben „#85“), `tests/test_erkennung.py` (Zwischenspeicher).

Keine neue Abhängigkeit, keine neue Berechtigung, keine neue Tabelle, keine neue Konfiguration. Geschätzt: 7 Dateien insgesamt (4 App, 3 Tests), +140 Zeilen App-Code.

Nicht dabei:

- Ablegen und Archivieren, Zuordnen, offener Anhang ohne Mail (Bytes lokal, Merklisteneintrag), Ergänzung von ADR-0014 um „Upload ohne Zahlung mit Bestätigung“: #253.
- Oberfläche: Ziehen überall, Knopf „Beleg geben“ in der Kopfleiste, Ergebnisblatt (Entwurf A, am 27.12.2026 freigegeben): #254. Handy-Ansicht und mehrere Dateien auf einmal.
- Abgleich mit der Merkliste offener Anhänge (eine Datei, die schon als offener Anhang wartet, gilt hier nicht als „schon da“; das entscheidet #253 beim Ablegen).
- Abgleich „gleicher Beleg“ gegen Dateien des DATEV-Bestands über Angaben (nur Prüfsumme und Text, siehe Festlegungen).
- Änderung der Regeln des Laufs (`erkennung.beurteile`, `zuordnung._eindeutig`, `_gleiches_dokument`).

## Festlegungen

- **Weg:** `POST /api/beleg/pruefen`. Körper = die Datei roh, Dateiname im Kopf `X-Dateiname` (URL-kodiert, ohne Pfadanteile, höchstens 200 Zeichen), wie beim Nachreichen (#85). Herkunftsprüfung und Anmeldung wie bei den übrigen POST-Wegen (Middleware `schutz`).
- **Schreibt nichts:** kein Archiv, kein Index, kein `zustand.json`, keine Merkliste, keine Zeile in `bewegungen.sqlite` (auch keine Tabelle: nur Verbindung `mode=ro`, anders als `Speicher.lese`, das Tabellen anlegt), keine Datei im Datenordner (OCR und Auslesen nur im Speicher oder in einem Wegwerf-Ordner, der danach weg ist). Das Zwischengespeicherte aus dem DATEV-Bestand (`Bekannt`) wird nie verändert: der Lauf ruft `erkennung.merke` auf demselben Objekt auf, der Prüfweg darf das nicht.
- **Keine Sperre:** Weil nichts geschrieben wird, braucht der Weg die Lauf-Sperre nicht und antwortet nie 409 `lauf`. Ein parallel laufender Tageslauf stört das Lesen nicht (SQLite im Lesemodus, Index und Archiv unverändert lesbar).
- **Abnahme-Instanz (`nur_lesen`) darf prüfen.** Begründung: `nur_lesen` (#62) sperrt jeden ändernden Weg; das Prüfen ändert nichts und ist die Voraussetzung, um den Ablauf in der Abnahme-Instanz zu zeigen und zu prüfen (Entwurf A, #254). Das Ablegen (#253) bekommt dort 403 `nur-lesen`. Es gibt also hier kein 403.
- **Größe und Art wie beim Nachreichen:** höchstens `NACHREICHEN_MAX` (20 MB, `client_max_size` nur für diesen Weg), sonst 413 `{"fehler": "gross"}`. Leer, Name ungültig, Art nicht `pdf`, `zugferd`, `e-rechnung-xml` oder `bild` (Art aus dem Inhalt via `formate.erkenne`) oder Endung nicht in `[eingang] endungen`: 400 `{"fehler": "format"}`. Das Ergebnis `kein_beleg` ist davon unabhängig: Eine erlaubte Art, die die Regeln als KEIN_BELEG sehen, ist ein gültiges Urteil, kein Fehler.
- **Ohne Konfiguration oder bei unlesbarem Index:** 503 `{"fehler": "archiv"}`. Ist `[erkennung] bestand` gesetzt, der Ordner aber nicht lesbar: 503 `{"fehler": "bestand"}` (ohne den Bestand wäre „schon da“ unsicher). Ist kein Bestand gesetzt, entfällt Stufe (c).
- **Prüfreihenfolge, die erste zutreffende Stufe gewinnt:**
  1. `schon_da`, Grund `archiv`: dieselbe SHA-256 steht im lokalen Index des Archivs (`manifest.lese_index`).
  2. `schon_da`, Grund `archiv_gleich`: `auslesen.lies(daten, name, k.regeln)` liefert Angaben, und `zuordnung._gleiches_dokument` (gleiche Rechnungsnummer ab `MIN_NUMMER` Zeichen, oder gleicher Betrag in EUR und gleiches Datum) trifft auf die Angaben eines archivierten Belegs aus `beleg_angaben` zu. Gleicher Betrag und Name allein genügen nicht (Monatsrechnung), wie in #219.
  3. `schon_da`, Grund `datev` („liegt schon beim Steuerbüro“): Prüfsumme im Bestand (`Bekannt.hashes`) oder normierter Text gleich (`Bekannt.texte`, nur PDF). Das ist dieselbe Bedingung wie die erste Zeile von `erkennung.beurteile`; sie wird hier vorgezogen, damit der Grund ein eigener ist („liegt schon beim Steuerbüro“ statt „kein Beleg“). Rechnungsnummern aus dem Bestand wirken wie im Lauf nur über `beurteile` (Zahlungsbestätigung mit bekannter Rechnung, dann `kein_beleg`); eine eigene Nummern-Stufe wäre ein Sonderweg.
  4. `kein_beleg`: `erkennung.beurteile(name, daten, text, k.regeln, bekannt)` liefert KEIN_BELEG. `text` wie im Lauf (`gmail._belege`): Text eines PDFs aus `erkennung.pdf_text`, sonst leer; `massenmail` ist falsch. Der Grund ist der Wortlaut der Regel (feste Sätze der Regeln, nie Inhalte der Datei).
  5. `zahlung`: `auslesen.lies` und die Lauf-Regel `zuordnung._eindeutig` ergeben genau ein Paar (Zahlung, diese Datei). Dazu zählen die noch nicht archivierten freien Belege des Archivs als Mitbewerber, wie im Lauf (`ordne_datev_zu` macht es genauso); gewertet wird nur ein Paar, das diese Datei enthält. Die Zahlung muss in der Liste „Zahlungen ohne Beleg“ stehen (`zuordnung.lies_offene_zahlungen`, filtert schon auf `status = 'Completed'` und `waehrung = 'EUR'`, `bis` = heute, ohne Wartefrist von 7 Tagen; „Kein Beleg nötig“ ausgenommen), damit das spätere Ablegen sie annimmt. Die Antwort enthält `finom_id` und Kurzangaben der Zahlung (Datum, Betrag in Cent, Gegenpartei, Zweck). UNKLAR der Regeln mit eindeutiger Zahlung gilt als `zahlung` (mit `"unklar": true`), denn der Lauf merkt UNKLAR auch vor, und eine eindeutige Zahlung ist Beleg genug.
  6. `ohne_zahlung`: alles andere. Der Grund ist `beleg` (Regeln sagen BELEG, aber keine eindeutige offene Zahlung: mehrere, keine oder Betrag, Währung, Tage passen nicht) oder `unklar` (Regeln sagen UNKLAR, mit dem Grund der Regel), jeweils mit `"unklar": true|false`.
- **Antwort (200, JSON):** `{"urteil": "schon_da" | "kein_beleg" | "zahlung" | "ohne_zahlung", "sha256", "dateiname", "grund", "text"}`; bei `zahlung` zusätzlich `finom_id`, `zahlung` und `unklar`; bei `ohne_zahlung` zusätzlich `unklar`. `text` ist der fertige deutsche Satz aus `texte_de.py`. Das Urteil enthält nie Inhalte der Datei.
- **Regeln wie der Lauf, kein Sonderweg:** Die Entscheidung fällt allein durch Aufrufe der bestehenden Funktionen (`beurteile`, `lies`, `_eindeutig`, `_gleiches_dokument`); `belegpruefung` baut keine eigenen Schwellen. Fenster und Schwellen (`EINDEUTIG_NACH`, `WEIT_VOR`, `WEIT_NACH`) kommen unverändert aus `zuordnung`.
- **Reine Funktion:** `belegpruefung.urteile(daten, name, regeln, bekannt, archiv_hashes, archiv_angaben, zahlungen, offene, freie_belege, vergeben)` liest nichts selbst und schreibt nichts; der Handler liefert die Eingaben (lesend) und ruft sie in `asyncio.to_thread` auf, weil Auslesen und OCR langsam sind. #253 ruft dieselbe Funktion in der Sperre erneut auf. Die Funktion bleibt unter 50 Zeilen, indem jede Stufe eine kleine Hilfsfunktion ist.
- **DATEV-Bestand zwischenspeichern:** `erkennung.bestand_zwischengespeichert(ordner, regeln)` hält `Bekannt` im Prozess, mit Schlüssel aus Ordner und einem Fingerabdruck der Dateiliste (relativer Pfad, Größe, Änderungszeit in Nanosekunden; nur `stat`, kein Lesen der Inhalte). Ändert sich der Fingerabdruck, wird neu gelesen; sonst wird nichts gelesen. Zugriff in einer Sperre des Prozesses (Fäden). Der Lauf (`cli`) behält `lies_bestand`; `lies_bestand` selbst ändert sich nicht.
- **Datenschutz und Protokoll:** In Protokoll und Fehlertext erscheinen nie Dateiname, Absender, Betrag oder Inhalt, nur die Art eines Fehlers.
- **Texte (`texte_de.py`):** Der Satz je Urteil und Grund steht im Katalog (z. B. „Diese Datei liegt schon im Archiv.“, „Dieser Beleg liegt schon im Archiv (gleiche Rechnung).“, „Dieser Beleg liegt schon beim Steuerbüro.“, „Das ist kein Beleg: {grund}“, „Passt zu einer Zahlung.“, „Beleg ohne passende Zahlung.“); der genaue Wortlaut wird bei der Umsetzung festgelegt, die Schlüssel beginnen mit `pruefen.`. Stil wie die übrigen Sätze im Katalog (Du-Form, keine Fachwörter).
- **ADR:** Keine neue ADR. Der Schritt ändert keine Entscheidung: Er schreibt nichts (ADR-0008 bleibt unberührt), und die Bestätigung vor dem Ablegen (ADR-0014) folgt in #253, wo auch ADR-0014 ergänzt wird. Die Web-App-Linie (ADR-0033) betrifft erst #254.

## Acceptance Criteria

- **AC-1:** Given ein erfundenes PDF, dessen SHA-256 schon im lokalen Archiv-Index steht / When `POST /api/beleg/pruefen` mit der Datei kommt / Then antwortet der Dienst 200 mit `urteil: "schon_da"`, Grund `archiv` und dem Satz aus `texte_de`; Index, Archiv, `bewegungen.sqlite` und `zustand.json` sind danach Byte für Byte unverändert. Testansatz: `tests/test_dienst.py`, lokales Archiv in `tmp_path`, Hashes der Dateien vor und nach dem Aufruf vergleichen.
- **AC-2:** Given ein anderes erfundenes PDF mit gleicher Rechnungsnummer (oder gleichem Betrag und Datum) wie die Angaben eines archivierten Belegs in `beleg_angaben`, aber anderen Bytes / When geprüft wird / Then kommt `schon_da` mit Grund `archiv_gleich`; bei gleichem Betrag ohne gleiches Datum und ohne gleiche Nummer dagegen nicht (Monatsrechnung). Testansatz: `tests/test_belegpruefung.py` mit Angaben als Eingabe der reinen Funktion, dazu ein Weg-Test in `tests/test_dienst.py`.
- **AC-3:** Given ein DATEV-Bestandsordner mit einem erfundenen PDF / When dieselbe Datei (oder ein PDF mit gleichem Text) geprüft wird / Then kommt `schon_da` mit Grund `datev` und dem Satz „liegt schon beim Steuerbüro“, nicht `kein_beleg`; liegt die Rechnung nur mit einer anderen Rechnungsnummer im Bestand, bleibt es bei den Stufen danach. Testansatz: `tests/test_belegpruefung.py` und `tests/test_dienst.py` mit Bestandsordner in `tmp_path`.
- **AC-4:** Given eine Datei, die `erkennung.beurteile` mit KEIN_BELEG beurteilt (z. B. PDF ohne Belegmerkmal, Kontoauszug-Titel) / When geprüft wird / Then kommt `kein_beleg` mit dem Grund der Regel im Antwortfeld `grund` und im Satz; weder Archiv noch Merkliste noch Datenbank ändern sich. Testansatz: `tests/test_belegpruefung.py` parametrisiert über erfundene Texte, ein Weg-Test in `tests/test_dienst.py`.
- **AC-5:** Given ein erfundener Beleg (PDF mit Rechnungsmerkmal und Betrag) und genau eine offene Zahlung gleichen Betrags, 0 bis 3 Tage nach dem Belegdatum, in der Liste „Zahlungen ohne Beleg“ / When geprüft wird / Then kommt `zahlung` mit der `finom_id` dieser Zahlung und den Kurzangaben (Datum, Betrag in Cent, Gegenpartei, Zweck). Testansatz: `tests/test_dienst.py` mit erfundener `bewegungen.sqlite` in `tmp_path` und PDF mit erfundenem Text; dieselbe Konstellation in `tests/test_belegpruefung.py` gegen `zuordnung._eindeutig` zur Gleichheit mit dem Lauf.
- **AC-6:** Given zwei offene Zahlungen mit gleichem Betrag im Fenster, oder keine passende Zahlung, oder ein anderer freier Beleg im Archiv, der um dieselbe Zahlung konkurriert / When ein Beleg geprüft wird / Then kommt `ohne_zahlung` mit Grund `beleg`; nie `zahlung` und nie ein Vorschlag mehrerer Zahlungen. Testansatz: `tests/test_belegpruefung.py`, drei Fälle.
- **AC-7:** Given eine Datei, die die Regeln als UNKLAR beurteilen (Bild ohne lesbaren Text) / When sie geprüft wird / Then kommt `zahlung` mit `unklar: true`, wenn es genau eine eindeutige offene Zahlung gibt, sonst `ohne_zahlung` mit Grund `unklar` und dem Grund der Regel. Testansatz: `tests/test_belegpruefung.py` mit erfundenem Bild und erfundenen Angaben (der Auslesestand wird als Eingabe gesetzt, ohne OCR).
- **AC-8:** Given Zahlungen, die „Kein Beleg nötig“ sind, schon zugeordnet sind oder nur durch die 7-Tage-Wartefrist der Liste nicht gelten / When ein passender Beleg geprüft wird / Then zählen „Kein Beleg nötig“ und zugeordnete nicht als `zahlung`, eine Zahlung unter 7 Tagen Alter aber schon (Lauf kennt keine Wartefrist). Testansatz: `tests/test_dienst.py` mit erfundener Datenbank (Zeilen in `zuordnung` und der Regel-Tabelle).
- **AC-9:** Given jede der vier Antworten / When der Aufruf endet / Then wurde nichts geschrieben: kein neuer Eintrag in Archiv und Index, `zustand.json` und `bewegungen.sqlite` (auch ohne vorhandene Datei: dann wird sie nicht angelegt) bleiben unverändert, im Datenordner liegt keine neue Datei, und das aus dem Bestand Zwischengespeicherte `Bekannt` hat nach dem Aufruf denselben Inhalt wie davor. Testansatz: `tests/test_dienst.py`, Verzeichnisbaum und Dateihashes vor und nach dem Aufruf; `tests/test_belegpruefung.py` vergleicht `Bekannt` per Kopie.
- **AC-10:** Given dieselbe Datei und dieselben Daten / When zweimal hintereinander geprüft wird, auch während der Sperre des Laufs gehalten wird / Then ist das Urteil beide Male gleich und der Dienst antwortet nie 409 `lauf`. Testansatz: `tests/test_dienst.py`, Sperre über `_sperre` von außen halten.
- **AC-11:** Given die Reihenfolge der Stufen / When eine Datei mehrere Stufen erfüllt (im Archiv und im Bestand, kein Beleg und im Bestand, UNKLAR und Zahlung) / Then gewinnt die erste Stufe laut Festlegung (Archiv vor gleichem Beleg vor Steuerbüro vor kein Beleg vor Zahlung vor ohne Zahlung). Testansatz: `tests/test_belegpruefung.py`, je Paar von Stufen ein Fall.
- **AC-12:** Given eine Datei über 20 MB, eine leere Datei, ein Text oder ZIP statt Beleg, ein Name ohne erlaubte Endung oder ohne `X-Dateiname` / When geprüft wird / Then antwortet der Dienst 413 `gross` (nur der erste Fall) beziehungsweise 400 `format`, und nichts wird geschrieben. Testansatz: `tests/test_dienst.py`, wie die Fälle in „#85“.
- **AC-13:** Given die Abnahme-Instanz (`nur_lesen`) / When geprüft wird / Then antwortet der Dienst wie sonst mit dem Urteil (kein 403) und schreibt nichts. Testansatz: `tests/test_dienst.py` mit `nur_lesen=True` in der Anmeldung.
- **AC-14:** Given ein POST von fremder Herkunft (falscher `Origin`) oder ohne Anmeldung / When der Weg aufgerufen wird / Then wird er wie bei den anderen POST-Wegen abgewiesen und liest die Datei nicht. Testansatz: `tests/test_dienst.py`, wie die Herkunfts- und Anmeldefälle in „#85“.
- **AC-15:** Given ein DATEV-Bestandsordner mit zwei erfundenen PDFs / When zweimal geprüft wird, ohne dass sich der Ordner ändert / Then wird der Bestand nur einmal gelesen (zweiter Aufruf liest keine Inhalte); legt man danach eine dritte Datei in den Ordner, wird er beim nächsten Aufruf neu gelesen und erkennt sie. Testansatz: `tests/test_erkennung.py`, Zähler über `monkeypatch` auf `Path.read_bytes` oder auf `lies_bestand`.
- **AC-16:** Given ein Bestandsordner, der gesetzt, aber nicht lesbar ist, oder fehlende Konfiguration / When geprüft wird / Then antwortet der Dienst 503 `bestand` beziehungsweise 503 `archiv`, ohne ein Urteil; Protokoll und Antwort nennen weder Pfad noch Dateiname. Testansatz: `tests/test_dienst.py`.
- **AC-17:** Given die Datei `src/belege/belegpruefung.py` / When ihre Funktionen gezählt werden / Then ruft sie nur bestehende Regel-Funktionen auf (kein eigener Schwellenwert, keine eigene Kopie von `_eindeutig` oder `_gleiches_dokument`), und keine Funktion hat über 50 Zeilen. Testansatz: Vergleichstest in `tests/test_belegpruefung.py`, der dieselbe Eingabe durch `belegpruefung.urteile` und durch `zuordnung.ordne_zu`/`_eindeutig` schickt und gleiche Paare erwartet; Zeilenzahl beim Review.

## Test Plan

Alle Tests mit erfundenen Daten (öffentliches Repo): erfundene Dateinamen, Beträge, Firmen und Rechnungsnummern, PDFs aus kleinen selbst gebauten Bytes oder Textvorlagen, Archiv, Index und Datenbank in `tmp_path`. Keine echten Namen, Beträge oder Pfade, keine Probeläufe gegen das echte Archiv.

### Automated Tests (TDD RED)

- [ ] Test 1: GIVEN ein Archiv-Index mit einer Prüfsumme WHEN dieselbe Datei geprüft wird THEN `schon_da` Grund `archiv`, nichts geändert (AC-1, AC-9).
- [ ] Test 2: GIVEN Angaben eines archivierten Belegs und eine Datei mit gleicher Rechnungsnummer WHEN geprüft wird THEN `schon_da` Grund `archiv_gleich`; gleicher Betrag allein: nein (AC-2).
- [ ] Test 3: GIVEN ein Bestandsordner mit einem PDF WHEN dasselbe PDF geprüft wird THEN `schon_da` Grund `datev` (AC-3).
- [ ] Test 4: GIVEN eine Datei ohne Belegmerkmal WHEN geprüft wird THEN `kein_beleg` mit Grund (AC-4).
- [ ] Test 5: GIVEN ein Beleg und genau eine eindeutige offene Zahlung WHEN geprüft wird THEN `zahlung` mit `finom_id` und Kurzangaben (AC-5).
- [ ] Test 6: GIVEN zwei gleich passende Zahlungen oder ein konkurrierender freier Beleg WHEN geprüft wird THEN `ohne_zahlung` (AC-6).
- [ ] Test 7: GIVEN ein UNKLAR-Bild WHEN mit und ohne eindeutige Zahlung geprüft wird THEN `zahlung` mit `unklar` beziehungsweise `ohne_zahlung` Grund `unklar` (AC-7).
- [ ] Test 8: GIVEN „Kein Beleg nötig“, zugeordnete und junge Zahlungen WHEN geprüft wird THEN nur die junge zählt (AC-8).
- [ ] Test 9: GIVEN jedes der vier Urteile WHEN der Weg aufgerufen wird THEN Verzeichnisbaum, Dateihashes und `Bekannt` sind unverändert (AC-9).
- [ ] Test 10: GIVEN die Sperre des Laufs wird gehalten WHEN geprüft wird THEN dasselbe Urteil, kein 409 (AC-10).
- [ ] Test 11: GIVEN Dateien, die mehrere Stufen erfüllen WHEN geprüft wird THEN gewinnt die erste Stufe (AC-11).
- [ ] Test 12: GIVEN zu große, leere oder falsche Dateien WHEN geprüft wird THEN 413 oder 400, nichts geschrieben (AC-12).
- [ ] Test 13: GIVEN `nur_lesen` WHEN geprüft wird THEN Urteil statt 403 (AC-13).
- [ ] Test 14: GIVEN fremder `Origin` oder keine Anmeldung WHEN aufgerufen THEN abgewiesen (AC-14).
- [ ] Test 15: GIVEN ein unveränderter Bestand WHEN zweimal geprüft wird THEN nur ein Lesevorgang, nach Änderung neu (AC-15).
- [ ] Test 16: GIVEN ein nicht lesbarer Bestand oder keine Konfiguration WHEN geprüft wird THEN 503 ohne Urteil (AC-16).
- [ ] Test 17: GIVEN dieselbe Eingabe WHEN `belegpruefung.urteile` und der Lauf rechnen THEN gleiche Paare (AC-17).

Rot zuerst: die Tests schreiben und scheitern sehen, dann umsetzen bis grün, danach `.venv/bin/pytest` komplett.

## Was darf sich nicht ändern

- Archiv, Index, Merkliste, `bewegungen.sqlite`, `zustand.json`: nie vom Prüfweg verändert; der Tageslauf, das Nachreichen (#85), das Zuordnen per Klick (#167) und die Zahlungsliste arbeiten wie bisher.
- `erkennung.beurteile`, `zuordnung._eindeutig`, `_gleiches_dokument`, `auslesen.lies` und `erkennung.lies_bestand`: unverändert.
- Alle bestehenden Tests bleiben grün.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Der Schritt schreibt nichts und ändert weder das Archiv (ADR-0008) noch die Bestätigung vor dem Ablegen (ADR-0014). Die Ergänzung von ADR-0014 (Upload ohne Zahlung mit Bestätigung) gehört zu #253, wo sie erst wirkt; die Gestaltung (ADR-0024, ADR-0033) betrifft #254.

## Definition of Done

Alle AC erfüllt, alle Tests grün (`.venv/bin/pytest`), Stand und Ergebnis im Issue #252; die Aufteilung (Ablegen #253, Oberfläche #254) bleibt als eigene Tickets bestehen. Der Weg ist ohne Oberfläche nur über die Schnittstelle erreichbar; README und Verfahrensdokumentation werden erst mit dem Ablegen (#253) um den neuen Eingangsweg ergänzt.

## Changelog

- 2026-12-27: Erste Fassung (Schritt 1 der Aufteilung aus der Analyse).
