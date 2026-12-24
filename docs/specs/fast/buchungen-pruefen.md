# Mini-Spec: Buchungen prüfen in der Web-App (Prüfansicht mit Beleg)

Issue: #22 (Epic #37, Gesamtauftrag #25). Workflow: `buchungen-pruefen`, Fast Track. Entscheidung des Betreibers: ADR-0012, Entwürfe im Issue-Kommentar vom 23.12.2026; Sicherheitsanzeige: Variante „Stufe in Worten mit drei Punkten“, Ampel verworfen (Betreiber 23.12.2026, Kommentar in #22). Zoom des Belegs: neue AC des Betreibers vom 23.12.2026.

## Problem und Ziel

Das Programm schlägt je Beleg Lieferant (Personenkonto), Konto (Gegenkonto) und Steuer vor; die meisten Vorschläge sind unsicher. Ohne Prüfung kann nichts ans Steuerbüro. Nach diesem Schritt prüft der Betreiber jeden unsicheren Vorschlag in BuHa in einer eigenen Prüfansicht mit dem Beleg daneben, bestätigt ihn mit „Stimmt so“ oder ändert ihn; eine Änderung wird zur Regel für alle Belege dieses Lieferanten.

## Voraussetzungen (Reihenfolge)

- **#84** (Aufgabenliste mit Gruppen „Offene Anhänge“ und „Zahlungen ohne Beleg“) ist im Hauptstand. Die neue Gruppe „Buchungen zum Prüfen“ folgt deren Aufbau.
- **#96** (Vorschläge im täglichen Lauf erzeugen und speichern) ist im Hauptstand und liefert in `daten/buchungen.sqlite` die Tabellen `vorschlag`, `entscheidung`, `regel` samt Lese- und Schreibfunktionen (offene unsichere Vorschläge lesen, Entscheidung samt Regel speichern), Konto-Namen aus „Beschriftung Gegenkonto“, Steuer in Worten (`texte_de.py`) und den Grund „Beleg hat mehrere Steuersätze“. #22 baut nur auf diesen Funktionen auf und schreibt selbst nicht in die Datenbank vorbei an ihnen.
- Die Umsetzung beginnt erst, wenn beides gemerged ist; Abweichungen der Schnittstelle von #96 werden hier als Klarstellung nachgetragen.

## Scope

App-Code, zusammen rund 250 Zeilen in 5 Dateien (Prüfansicht rund 190, Sicherheitsstufe rund 30, Zoom rund 30):

| Datei | Änderung |
|---|---|
| `src/belege/dienst.py` | `/api/aufgaben` liefert zusätzlich `buchungen` und `auswahl`; neu `POST /api/buchungen/{sha256}/entscheiden`; Belegdatei darf in BuHa selbst eingebettet werden (`frame-ancestors 'self'` nur für PDF und Bilder) |
| `src/belege/web/app.js` | Gruppe „Buchungen zum Prüfen“, Prüfansicht, Weiterschalten, Entscheiden, Sicherheitsstufe, Zoom |
| `src/belege/web/index.html` | Gerüst der Prüfansicht |
| `src/belege/web/app.css` | Aufbau Beleg links, Vorschlag rechts (Desktop); schmal untereinander |
| `src/belege/texte_de.py` | neue sichtbare Texte (unten wörtlich) |

Tests (zählen nicht zum Umfang): `tests/test_dienst.py` (Schnittstelle), `tests/test_oberflaeche.py` bzw. Playwright-Oberflächentests (Chromium und WebKit), alle Daten erfunden.

Nicht dabei: die Gruppe „Ohne Prüfung gebucht“ mit den sicheren und wahrscheinlichen Buchungen (#101 im Epic #37, Tech-Lead-Aufteilung wegen der Grenze von 250 Zeilen; sie nutzt dieselbe Prüfansicht und Stufenanzeige), Erzeugen und Speichern der Vorschläge und der Stufe (#96), der Weg über Claude (#97), das Aufteilen von Belegen mit mehreren Steuersätzen (#98), Änderungen an Archiv, Manifest, Kontierungsregeln.

## Festlegungen

**Schnittstelle**
- `GET /api/aufgaben` liefert zusätzlich `buchungen`: offene unsichere Vorschläge ohne Entscheidung, neueste Belege zuerst, je Eintrag nur `sha256`, `lieferant` (Nummer, Name), `konto` (Nummer, Name), `steuer` (Schlüssel, Text; bei mehreren Steuersätzen `mehrere` mit Text), `stufe` (`sicher`, `wahrscheinlich` oder `unsicher`, aus #96), `stufe_grund` (kurzer Satz, aus #96), `gruende` (Sätze in Alltagssprache), `betrag` (Cent), `datum`, `rechnungsnummer`, `format`. Dazu `auswahl`: Lieferanten und Konten mit Nummer und Name, Steuer-Möglichkeiten mit Text. Keine Pfade, keine Mail-Kennungen.
- `POST /api/buchungen/{sha256}/entscheiden` mit `{lieferant, konto, steuer}` (Nummern bzw. Schlüssel). Gleich dem Vorschlag → Entscheidung „bestätigt“; sonst „geändert“ und neue Regel für den Lieferanten (über #96). Antwort 200 mit `{"regel": true|false}`. Unbekannte Kennung oder schon entschieden → 404 bzw. 409, Werte außerhalb von `auswahl` → 400; es wird nichts gespeichert. Bei `steuer = mehrere` wird nur Lieferant und Konto entschieden; der Beleg bleibt für das Aufteilen (#98) vorgemerkt.
- Belegdatei (`/api/belege/{sha256}/datei`) für PDF und Bilder mit `frame-ancestors 'self'` statt `'none'`; alles andere unverändert. Nur Belege aus dem Index, wie heute.

**Oberfläche (Desktop zuerst, ADR-0004)**
- In der Aufgabenliste die dritte Gruppe „Buchungen zum Prüfen“ (Zahl „N Buchungen“ bzw. „1 Buchung“) unter „Zahlungen ohne Beleg“; jede Zeile Lieferant, „Vorschlag: <Konto-Name>“, Datum, Betrag und die Sicherheitsstufe. Die Zahl an „Aufgaben“ in der Leiste zählt die Buchungen mit.
- Klick (oder Enter) auf eine Zeile öffnet die Prüfansicht: oben „‹ Aufgaben“, Titel „Buchungen zum Prüfen“, rechts „<n> von <m>“ mit Pfeilen zurück und vor. Links der Beleg in der Vorschau des Browsers, über der Vorschau der Dateiname, „Seite …“ zeigt der Browser selbst, und „In neuem Fenster öffnen“. Rechts „Buchung zum Prüfen“, Betrag groß, „<Lieferant> · <Datum>“, Zeile „Wie sicher“ mit Stufe und Grund (ersetzt den Kasten „Warum unsicher“; weitere Gründe darunter), Kasten „Vorschlag des Programms“ mit Auswahllisten Lieferant, Konto, Steuer (vorausgefüllt), Knopf „Stimmt so“ und Hinweis.
- „Stimmt so“ schickt die Werte, die in den Auswahllisten stehen (geändert oder nicht). Danach erscheint ohne weiteren Klick die nächste Buchung; nach der letzten zurück zur Aufgabenliste mit der Meldung „Alle Buchungen geprüft.“ Ein Doppelklick oder Mehrfach-Enter schickt nur eine Anfrage (wie #80).
- Hat der Betreiber etwas geändert, zeigt BuHa nach dem Speichern kurz „Gemerkt: gilt ab jetzt für alle Belege von <Lieferant>.“
- **Mehrere Steuersätze:** Statt der Steuer-Auswahl steht ein gestrichelter Kasten „<Sätze> Vorsteuer“ (z. B. „7 % und 19 % Vorsteuer“) mit „Das Aufteilen auf beide Steuersätze kommt in einem späteren Schritt.“; der Hinweis unter dem Knopf lautet „„Stimmt so“ bestätigt Lieferant und Konto. Der Beleg bleibt für das Aufteilen vorgemerkt.“
- **E-Rechnung ohne PDF (XML):** statt der Vorschau eine Tabelle der ausgelesenen Angaben (Aussteller, Rechnungsnummer, Datum, Netto, Steuer, Brutto), Überschrift „E-Rechnung ohne Bild – das sind ihre Angaben“. Liefert das Archiv die Datei nicht: „Der Beleg lässt sich gerade nicht laden.“ und „Stimmt so“ bleibt möglich.
- **Sicherheitsstufe (Betreiber-Wahl Variante 1):** drei Punkte nebeneinander, gefüllt je nach Stufe (Sicher ●●●, Wahrscheinlich ●●○, Unsicher ●○○), daneben die Stufe in Worten und der Grund (z. B. „Neuer Lieferant“, „Bisher 7 Belege, immer dieses Konto“, „Deine Regel für diesen Lieferanten“). Die Stufe ist ohne Farbe lesbar; Farbe nur als Zusatz. Die Punkte tragen für Vorleseprogramme die Stufe als Text. Die Stufe kommt unverändert aus #96; BuHa rechnet sie nicht selbst.
- **Zoom des Belegs (Betreiber-AC 23.12.2026):** über der Vorschau „−“, die Anzeige „<p> %“, „+“ und „Ganze Breite“. Stufen 50, 75, 100, 125, 150, 200, 300 %; Start und „Ganze Breite“ = 100 % (Belegbreite = Breite der Spalte). Zoomen vergrößert bzw. verkleinert die Vorschau innerhalb der linken Spalte, die dann waagrecht und senkrecht scrollt; die Prüfansicht, der Vorschlag rechts und „n von m“ bleiben stehen. Das gilt gleich für PDF (alle Seiten, Blättern im Beleg bleibt möglich) und Bildbelege. Umsetzung ohne neue Abhängigkeit: die eingebettete Vorschau wird in der Spalte auf <p> % Breite gesetzt; der PDF-Betrachter des Browsers stellt dann größer dar, ein Bild ebenso. Beim Wechsel zur nächsten Buchung gilt wieder 100 %. Bei der XML-Tabelle und „Der Beleg lässt sich gerade nicht laden.“ entfällt die Zoomleiste. Die Knöpfe sind per Tastatur erreichbar und tragen „Verkleinern“ bzw. „Vergrößern“ als Beschriftung für Vorleseprogramme.
- Schmal (Handy, nur zur Not): Beleg oben, Vorschlag darunter, gleiche Funktion.
- Fehler beim Speichern: Meldung „Das hat nicht geklappt. Bitte noch einmal versuchen.“, die Buchung bleibt offen und gewählt.

**Sichtbare Texte (wörtlich, neu in `texte_de.py`):** „Buchungen zum Prüfen“, „{n} Buchungen“, „1 Buchung“, „Vorschlag: {konto}“, „‹ Aufgaben“, „{n} von {m}“, „In neuem Fenster öffnen“, „Buchung zum Prüfen“, „Wie sicher“, „Sicher“, „Wahrscheinlich“, „Unsicher“, „Verkleinern“, „Vergrößern“, „{p} %“, „Ganze Breite“, „Vorschlag des Programms“, „Lieferant“, „Konto“, „Steuer“, „Stimmt so“, „Änderst du etwas, merkt sich das Programm das: Es gilt ab jetzt für alle Belege von {lieferant}.“, „Gemerkt: gilt ab jetzt für alle Belege von {lieferant}.“, „Alle Buchungen geprüft.“, „Das Aufteilen auf beide Steuersätze kommt in einem späteren Schritt.“, „„Stimmt so“ bestätigt Lieferant und Konto. Der Beleg bleibt für das Aufteilen vorgemerkt.“, „E-Rechnung ohne Bild – das sind ihre Angaben“, „Der Beleg lässt sich gerade nicht laden.“, „Das hat nicht geklappt. Bitte noch einmal versuchen.“ Die Gründe der Stufe (z. B. „Deine Regel für diesen Lieferanten“, „Bisher {n} Belege, immer dieses Konto“, „Neuer Lieferant“, „Mehrere Steuersätze“, „Zwei Firmennamen im Beleg“), weitere Gründe der Unsicherheit und die Steuer in Worten kommen aus #96.

## Acceptance Criteria

- **AC-1:** Given zwei offene unsichere Vorschläge und ein entschiedener in `buchungen.sqlite` (erfunden) / When `GET /api/aufgaben` / Then enthält `buchungen` genau die zwei offenen, neueste zuerst, nur mit den festgelegten Feldern, und `auswahl` nennt Lieferanten und Konten mit Namen.
- **AC-2:** Given ein offener Vorschlag / When `POST /api/buchungen/<sha>/entscheiden` mit genau den Vorschlagswerten / Then wird „bestätigt“ gespeichert, keine Regel angelegt, Antwort `regel: false`; ein zweiter Aufruf ergibt 409 und ändert nichts.
- **AC-3:** Given ein offener Vorschlag „Telefon und Internet“ / When dieselbe Anfrage mit Konto „Software und Lizenzen“ / Then wird „geändert“ und eine Regel für diesen Lieferanten gespeichert, Antwort `regel: true`; ein weiterer offener Vorschlag desselben Lieferanten zeigt beim nächsten Lauf von #96 das neue Konto.
- **AC-4:** Given eine unbekannte Kennung, ein Konto außerhalb von `auswahl` oder fehlende Anmeldung / When entschieden wird / Then 404, 400 bzw. 401, und in `entscheidung` und `regel` steht nichts Neues.
- **AC-5:** Given ein PDF-Beleg und eine XML-Datei im Index / When ihre Datei abgerufen wird / Then trägt der PDF-Beleg `frame-ancestors 'self'`, die XML-Datei weiter `sandbox`; alle anderen Köpfe sind unverändert.
- **AC-6:** Given drei offene Buchungen / When die Aufgabenliste geladen wird / Then steht die Gruppe „Buchungen zum Prüfen“ mit „3 Buchungen“ unter „Zahlungen ohne Beleg“, jede Zeile mit Lieferant, „Vorschlag: <Konto>“, Datum und Betrag, und die Zahl an „Aufgaben“ zählt sie mit.
- **AC-7:** Given die Aufgabenliste mit drei Buchungen / When der Betreiber auf die erste Zeile klickt / Then öffnet sich die Prüfansicht mit „1 von 3“, links ist der Beleg in der Vorschau sichtbar (eingebettet, ohne weiteren Klick, im Browser tatsächlich dargestellt), rechts Grund, Lieferant, Konto, Steuer vorausgefüllt und „Stimmt so“.
- **AC-8:** Given die Prüfansicht bei „1 von 3“ / When der Betreiber „Stimmt so“ drückt / Then wird genau eine Entscheidung gespeichert und ohne weiteren Klick erscheint die nächste Buchung mit „1 von 2“ und ihrem Beleg; nach der letzten Buchung zeigt BuHa die Aufgabenliste und „Alle Buchungen geprüft.“
- **AC-9:** Given die Prüfansicht / When der Betreiber das Konto ändert und „Stimmt so“ drückt / Then erscheint „Gemerkt: gilt ab jetzt für alle Belege von <Lieferant>.“ und die Entscheidung ist als „geändert“ mit Regel gespeichert.
- **AC-10:** Given ein Beleg mit Grund „Beleg hat mehrere Steuersätze“ / When er in der Prüfansicht erscheint / Then steht der Beleg links, statt der Steuer-Auswahl der Kasten „7 % und 19 % Vorsteuer“ mit dem Satz zum späteren Aufteilen, und „Stimmt so“ speichert nur Lieferant und Konto; der Beleg bleibt für #98 vorgemerkt.
- **AC-11:** Given eine E-Rechnung ohne PDF bzw. ein Archiv, das die Datei nicht liefert / When sie in der Prüfansicht erscheint / Then zeigt BuHa die Tabelle der Angaben bzw. „Der Beleg lässt sich gerade nicht laden.“, und „Stimmt so“ funktioniert weiter.
- **AC-12:** Given die Prüfansicht / When der Betreiber „Stimmt so“ doppelt klickt oder Enter mehrfach drückt / Then geht genau eine Anfrage hinaus; schlägt das Speichern fehl, erscheint „Das hat nicht geklappt. Bitte noch einmal versuchen.“ und die Buchung bleibt gewählt.
- **AC-13:** Given die Prüfansicht / When der Betreiber die Pfeile oder „‹ Aufgaben“ nutzt / Then wechselt die Buchung ohne Entscheidung bzw. die Aufgabenliste erscheint wieder; alles ist mit der Tastatur erreichbar (Tab, Enter), in Chromium und WebKit.
- **AC-14:** Given ein schmales Fenster (390 Pixel) / When die Prüfansicht offen ist / Then steht der Beleg über dem Vorschlag, nichts ragt über den Rand, „Stimmt so“ funktioniert.
- **AC-15:** Given zwei offene unsichere Buchungen mit den Gründen „Neuer Lieferant“ und „Zwei Firmennamen im Beleg“ / When Aufgabenliste und Prüfansicht geladen werden / Then zeigt jede Zeile und die Prüfansicht in „Wie sicher“ die Punkte ●○○, „Unsicher“ und den jeweiligen Grund; Stufe und Grund sind auch ohne Farbe lesbar (Graustufen-Bildschirmfoto) und für Vorleseprogramme als Text vorhanden, und `GET /api/aufgaben` liefert `stufe` und `stufe_grund` unverändert aus #96. Die Darstellung für „Sicher“ (●●●) und „Wahrscheinlich“ (●●○) prüft #101, weil erst dort solche Buchungen erscheinen.
- **AC-16:** Given die Prüfansicht mit einem zweiseitigen PDF-Beleg bzw. einem Bildbeleg / When der Betreiber zweimal „+“ drückt / Then zeigt die Anzeige „150 %“, die Vorschau ist sichtbar größer (Breite 1,5-fach, Bildschirmfoto), die linke Spalte scrollt bis zur zweiten Seite bzw. zum Bildrand, und Vorschlag, „n von m“ und „Stimmt so“ stehen unverändert; „−“ verkleinert stufenweise bis 50 %, „Ganze Breite“ setzt 100 %; nach „Stimmt so“ startet die nächste Buchung bei 100 %. In Chromium und WebKit, per Tastatur bedienbar.

## Was darf sich nicht ändern

- Offene Anhänge und Zahlungen ohne Beleg verhalten sich wie vor dieser Änderung (bestehende Tests grün).
- Archiv, Manifest, Belegdateien bleiben unverändert und werden nur gelesen; Entscheidungen werden nie gelöscht oder überschrieben.
- Keine echten Belegdaten in Code, Tests, Doku oder Issue; keine neue Abhängigkeit.

## Test Plan

- Schnittstelle mit erfundener `buchungen.sqlite` (über die Funktionen aus #96) und lokalem Archiv in `tmp_path` (AC-1 bis AC-5, AC-15 Schnittstellenteil).
- Oberfläche mit Playwright gegen den lokal gestarteten Dienst (Chromium und WebKit, Desktop 1440 × 900 und schmal 390 Pixel), erfundene Belege aus `tests/conftest.py` (AC-6 bis AC-16); dass die Vorschau wirklich dargestellt wird, belegt ein Bildschirmfoto mit sichtbarem Beleginhalt.
- Jeder Test zuerst rot, dann grün; danach Lauf der betroffenen Tests.
- Durchlauf als Nutzer: Dienst lokal starten, mit dem Code aus der Mail-Datei anmelden, drei erfundene Buchungen nacheinander prüfen (eine bestätigt, eine geändert, eine mit mehreren Steuersätzen), dabei Stufe ablesen und einen Beleg auf 200 % zoomen; Bildschirmfotos hell.

## Definition of Done

- AC-1 bis AC-16 erfüllt, alle Tests grün, bestehende Tests unverändert grün, Durchlauf belegt.
- README und `docs/architektur.md` (Prüfansicht, Schnittstelle) aktualisiert; Zusammenfassung im Issue geschärft.
- Ausgeliefert auf dem Server (ADR-0009) und dort mit erfundenen Daten nicht nötig: der Durchlauf erfolgt lokal, der Server zeigt die Gruppe, sobald #96 Vorschläge liefert.
- Höchstens 5 Dateien App-Code, rund 250 Zeilen, Funktionen höchstens 50 Zeilen.

## Manuelle Test-Schritte

Entfallen (keine manuellen Tests); Nachweis sind die Tests und der selbst ausgeführte Durchlauf.

## Inline-Test (wird während Implementierung geschrieben)

- [ ] `tests/test_dienst.py`: AC-1 bis AC-5
- [ ] Oberflächentests (Playwright): AC-6 bis AC-16

## Implementation Details

Klarstellungen des Tech Leads (23.12.2026, nach Abgleich mit der Schnittstelle von #96):

- Jeder Eintrag in `buchungen` trägt zusätzlich `dateiname` (aus #96), weil die Prüfansicht den Dateinamen über der Vorschau zeigt.
- Die Tabelle der E-Rechnung ohne PDF zeigt Aussteller, Rechnungsnummer, Datum, Steuer (in Worten) und Brutto; Netto und Steuerbetrag entfallen, weil #96 sie nicht speichert.
- Zusätzliche sichtbare bzw. vorgelesene Texte: „Vorige Buchung“, „Nächste Buchung“ (Pfeile), Tabellenköpfe „Aussteller“, „Rechnungsnummer“, „Datum“, „Brutto“.
- `buchungen` und `auswahl` erscheinen in `/api/aufgaben` nur bei geladener Konfiguration (ohne Konfiguration bleibt die Antwort wie bisher).
- Die Darstellung der PDF-Vorschau belegt ein Bildschirmfoto in Chromium; in WebKit belegt sie ein Bildbeleg, weil der Testbrowser dort PDFs nicht eingebettet darstellt. AC-16 prüft das Scrollen der linken Spalte in beide Richtungen bis zum Ende. Dass beim Zoom der PDF-Inhalt selbst mitwächst, belegt ebenfalls nur Chromium (Messung der Schrifthöhe); in WebKit gilt die auf p % gesetzte Vorschaubreite samt Neuladen der Vorschau als Beleg.
