# Mini-Spec: Andere Anhänge, Mails und Belege durchsuchen und einer Zahlung zuordnen (#170, Schritt 2)

Teil von Epic #152, Schritt 2 aus #167 (Aufteilung 26.12.2026). Gestaltung: Entwurf A aus #167 (Suchfeld „Andere Anhänge, Mails und Belege durchsuchen“ unter den Vorschlägen), vom PO am 26.12.2026 gewählt; Texte wörtlich aus dem Auswahl-Kommentar in #167. Baut auf dem Zuordnen-Weg und der Regel `manuell` aus #167 (ADR-0025). Zugeordnet wird mit demselben Weg `POST /api/zahlungen/{id}/zuordnen`; es gibt keinen zweiten Schreibweg.

## Ziel

Findet BuHa für eine Zahlung ohne Beleg keinen passenden Vorschlag (oder den falschen), tippt der Betreiber Absender, Betreff, Dateiname oder Betrag ein und bekommt alle übrigen Kandidaten dazu: offene Anhänge, offene Mails ohne Anhang und archivierte Belege ohne Zahlung. Ein Klick auf „Zuordnen“ ordnet zu, wie bei den Vorschlägen.

## Festlegungen

- **Eigene Suche statt Postfachsuche:** `belege.eingang.nachsuche` (#159) fragt für den täglichen Lauf Gmail nach neuen Mails je Zahlung ab. Diese Suche durchsucht dagegen, was BuHa schon hat (dieselben Kandidaten wie die Vorschläge, `dienst._kandidaten`); eine Gmail-Abfrage pro Tastendruck wäre langsam und gäbe Postfachinhalt preis. Von nachsuche wird nur `normiert` (`erkennung`) mitgenutzt, kein Suchcode doppelt.
- **Suchregel (`zuordnung.suche(zahlung, kandidaten, frage, ausser)`, feste Regeln, kein Modell):** Die Frage wird in Wörter geteilt; jedes Wort muss passen (UND). Ein Wort passt, wenn es (ohne Groß-/Kleinschreibung und Satzzeichen, `erkennung.normiert`) in Absendername, Absenderadresse, Betreff, Dateiname, Aussteller oder Rechnungsnummer des Kandidaten vorkommt, oder wenn es ein Betrag ist (`119`, `119,00`, `119.5`) und dem Betrag des Kandidaten in Cent gleich ist. Ein Wort aus nur einem Zeichen passt nur als ganzes Wort (nicht mitten in einem Wort); Wörter ab zwei Zeichen passen als Teilstück. Eine Frage ohne ein Zeichen (nur Leerraum) und eine Frage unter 2 Zeichen ergeben keine Treffer. Kandidaten aus `ausser` (die schon vorgeschlagenen) fehlen. Reihenfolge: Abstand in Tagen zum Zahltag aufsteigend (ohne lesbares Datum zuletzt), dann Prüfsumme. Höchstens 10. Treffer haben dieselben Felder wie Vorschläge (`gruende` ist leer, `tage` wie dort).
- **Weg:** `GET /api/zahlungen/{finom_id}/suche?q=<Text>` (Anmeldung wie die übrigen Wege, auch in der Abnahme-Instanz erlaubt, da nur lesend). Zahlung nicht offen 404. `q` fehlt oder ist länger als 100 Zeichen 400 `suche`. Antwort `{"treffer": [...]}` (die drei Vorschläge der Zahlung sind ausgenommen).
- **Oberfläche:** Der Kasten „Passt einer dieser Belege?“ steht jetzt bei jeder Zahlung, auch ohne Vorschläge (dann ohne Zeilen, nur mit Suchfeld). Unter den Vorschlägen: ein Suchfeld mit Platzhalter „Andere Anhänge, Mails und Belege durchsuchen“. Nach kurzer Pause beim Tippen (300 ms) erscheinen die Treffer in derselben Zeilenform (Titel, Herkunft, Betreff/Dateiname, Betrag, Datum, „Ansehen“, „Zuordnen“) unter dem Feld; keine Treffer: „Nichts gefunden.“. Zuordnen läuft wie bei den Vorschlägen (gleiche Fehlersätze, gleiche Leiste), die Zahlung verschwindet. Wechselt die Zahlung oder ändert sich die Frage, werden Antworten alter Fragen verworfen. Eine Suchfehlermeldung steht als Satz im Kasten.
- **Texte (wörtlich):** Platzhalter „Andere Anhänge, Mails und Belege durchsuchen“, „Nichts gefunden.“, Fehler „Die Suche hat nicht geklappt. Bitte versuche es noch einmal.“
- Keine echten Belegdaten in Code, Tests, Doku oder Issues.

## Acceptance Criteria

- **AC-1:** Given Kandidaten mit erfundenen Absendern, Betreffs, Dateinamen und Beträgen / When `zuordnung.suche` mit Absender-, Betreff-, Dateinamen-, Nummern- und Betragsfrage aufgerufen wird / Then liefert sie genau die passenden Kandidaten (alle Wörter müssen passen, Groß-/Kleinschreibung und Satzzeichen egal, `119,00` und `119` finden 11900 Cent), ohne die in `ausser`, nach Abstand sortiert, höchstens 10, zu kurze Fragen ohne Treffer.
- **AC-2:** Given eine offene Zahlung mit drei Vorschlägen und weiteren Kandidaten (offener Anhang, Mail, archivierter Beleg, weggelassener, schon zugeordneter, DATEV-gedeckter) / When `GET …/suche?q=…` / Then stehen in `treffer` nur die zu `q` passenden, nicht vorgeschlagenen, nicht weggelassenen, nicht zugeordneten und nicht DATEV-gedeckten Kandidaten, mit den Feldern der Vorschläge, ohne Pfade und Mail-Kennungen.
- **AC-3:** Given eine nicht offene oder unbekannte Zahlung, eine fehlende oder zu lange Frage / When `GET …/suche` / Then 404 bzw. 400 `suche`, und nichts wird geschrieben.
- **AC-4:** Given die Web-App (Desktop) mit einer Zahlung / When sie gewählt ist / Then steht der Kasten „Passt einer dieser Belege?“ mit dem Suchfeld „Andere Anhänge, Mails und Belege durchsuchen“, auch ohne Vorschläge (dann ohne Zeilen).
- **AC-5:** Given die Web-App / When im Suchfeld ein Absender eingetippt wird / Then erscheinen die Treffer mit Herkunft, Betrag, Datum, „Ansehen“ und „Zuordnen“; ohne Treffer steht „Nichts gefunden.“.
- **AC-6:** Given ein Suchtreffer (offener Anhang) / When „Zuordnen“ geklickt wird / Then verschwinden Zahlung und Anhang, die Leiste zeigt „Beleg zugeordnet: {name}“, die Datei liegt unverändert im Archiv und `zuordnung` hat genau eine Zeile mit Regel `manuell`.

## Was darf sich nicht ändern

- Originale werden nie geändert oder gelöscht; die Suche schreibt nichts (GoBD). Zuordnen bleibt der Weg aus #167 mit allen Abweisungen.
- Vorschläge, „Beleg nachreichen“ und „Kein Beleg nötig“ funktionieren wie bisher.

## Scope

App-Code: `src/belege/zuordnung.py` (Suchregel), `src/belege/dienst.py` (Weg `suche`, `von` bei Kandidaten), `src/belege/texte_de.py`, `src/belege/web/app.js`, `src/belege/web/app.css`. Geschätzt rund 140 Zeilen, fünf Dateien. Keine neuen Abhängigkeiten, Berechtigungen oder Tabellen. Nicht dabei: Umkehrung beim offenen Anhang (#171), Belegquelle je Lieferant (#158).

## Definition of Done

Alle AC erfüllt, alle Tests grün, Durchlauf in der Web-App mit hellen Bildschirmfotos (erfundene Daten), ADR-0025 um die Suche ergänzt, README aktualisiert, Stand im Issue.

## Test Plan

Rot zuerst: `tests/test_zuordnung.py` (AC-1), `tests/test_dienst.py` mit `zahlungen_client` (AC-2, AC-3), `tests/test_oberflaeche.py` mit Playwright (AC-4 bis AC-6; der #167-Test „ohne Vorschläge fehlt der Kasten“ wird auf „ohne Zeilen, mit Suchfeld“ angepasst). Dann umsetzen bis grün, `.venv/bin/pytest` komplett, Durchlauf mit hellen Bildschirmfotos.
