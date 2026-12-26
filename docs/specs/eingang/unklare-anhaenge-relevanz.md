# Spec: Unklare Anhänge von Claude auf Relevanz für die Buchhaltung prüfen lassen

Issue: #163. Workflow: `unklare-anhaenge-relevanz`. ADR: neu ADR-0023 (ergänzt ADR-0016, ADR-0020, ADR-0022).

Regel-Nulllinie (Regeln vor Modell): Die Erkennungsregeln (`erkennung.beurteile`, `beurteile_mail`) bleiben die erste Stufe und entscheiden BELEG und KEIN_BELEG unverändert. Ohne Modell geht es für den Rest nicht, weil ein privates Foto oder eine Grußmail keinen Text mit Belegwörtern hat: Die Regeln können nur „Bild, Text nicht lesbar“ sagen, also UNKLAR. Die Nulllinie ist daher: 100 % der UNKLAR-Fälle bleiben offen. Das Modell darf diese Nulllinie nur verbessern, wenn es auf dem Server gemessen nie einen relevanten Anhang weglässt (AC-13).

## Problem und Ziel

Was die Regeln als UNKLAR einstufen, landet in der Liste „Offene Anhänge“ (Merkliste) und muss von Hand weggelassen werden, auch wenn es offensichtlich kein Beleg ist (private Mail mit Foto). Künftig beurteilt ein Sprachmodell über `claude -p` (Abo, nie Messages API mit eigenem Schlüssel) jeden UNKLAR-Fall auf Relevanz für die Buchhaltung. Nur bei „sicher keine Relevanz“ wird der Anhang automatisch weggelassen, mit Begründung des Modells; im Zweifel und bei jedem Fehler bleibt er offen wie heute. Nichts wird gelöscht, nichts archiviert; Weggelassenes ist wie bisher zurückholbar.

## Scope

App-Code: `src/belege/relevanz.py` (neu: Modellaufruf und Antwort prüfen, rund 110 Zeilen), `src/belege/eingang/gmail.py` (UNKLAR-Funde nach den Regeln dem Modell vorlegen, Parameter `relevanz`), `src/belege/vorlage.py` (Eintrag automatisch weglassen, Marke „Relevanz geprüft“, `aktualisiere` übernimmt automatisch Weggelassene), `src/belege/cli.py` (Aufruf im Lauf, neuer Befehl `belege relevanz` mit `--messen`), `src/belege/config.py` (neuer Abschnitt `[relevanz]`), Anzeige der Begründung bei „Weggelassene“ (`src/belege/web/app.js` bzw. Wortlaut in `src/belege/texte_de.py`, dieselbe Zeile im Konnektor `weggelassene_anhaenge`), `scripts/taeglicher-lauf.sh` (ein Aufruf). Dazu ADR-0023. Keine neue Python-Abhängigkeit; das Programm `claude` muss auf dem Server angemeldet laufen (Abo, `claude -p`). Keine neue Berechtigung; neue Konfiguration `[relevanz]` (`aktiv`, `modell`, `zeitgrenze`, `max_je_lauf`); neuer Schlüssel im Merkzustand je Anhang (`modell_grund`, `relevanz_geprueft`, `automatisch`).

Geschätzt rund 250 Zeilen App-Code. Überschreitet die Umsetzung die Grenze, teilt der Tech Lead nach Schritten: (1) AC-1 bis AC-12 (Kern), (2) AC-13 (`--messen`).

Nicht dabei: Löschen oder Archivieren durch das Modell, Auslesen von Beträgen durch das Modell (ADR-0020 bleibt), Änderung der Regeln, Beurteilung von BELEG oder KEIN_BELEG der Regeln.

## Festlegungen

- **Aufruf:** `claude -p --output-format json --model <modell> --no-session-persistence`, Vorgabe-Modell `sonnet`; nur das Werkzeug `Read`, nur auf dem Arbeitsordner (`--allowedTools Read`, `--add-dir` auf einen frisch angelegten, leeren Wegwerf-Ordner, der nach dem Aufruf gelöscht wird). Keine Shell, keine anderen Werkzeuge. Zeitgrenze je Aufruf (Vorgabe 120 s).
- **Eingabe:** Absender, Betreff, Mailtext (soweit vorhanden, gekürzt auf 4000 Zeichen), Dateiname, Dateiart, Grund der Regeln; bei Text-PDFs der gelesene Text (gekürzt), bei Bildern und Scans legt der Aufruf die Datei in den Wegwerf-Ordner und das Modell liest sie mit `Read`. Mails ohne Anhang (`.eml`): Betreff und Text.
- **Antwort:** genau ein JSON-Objekt `{"urteil": "sicher_irrelevant" | "moeglich", "begruendung": "<ein Satz, deutsch>"}`. Das Modell bekommt die Anweisung, nur bei eindeutig fehlendem Bezug zur Buchhaltung („sicher_irrelevant“: Grüße, private Fotos, Newsletter, Privates) so zu antworten und im Zweifel „moeglich“. Alles andere (kein JSON, fehlendes Feld, anderer Wert, Begründung leer, Zeitüberschreitung, Exit-Code ungleich 0, Programm fehlt, nicht angemeldet) zählt als „moeglich“ mit Begründung „Modell nicht erreichbar“ bzw. „Antwort nicht lesbar“. Fehler brechen nie den Lauf ab.
- **Folge „sicher_irrelevant“:** Eintrag in der Merkliste mit `stand=weglassen`, `automatisch=true`, `modell_grund=<Begründung>`, `entschieden_am`, `relevanz_geprueft`. Der Anhang kommt nicht ins Archiv, nichts wird gelöscht. Er steht unter „Weggelassene“ mit der Begründung (`Automatisch weggelassen: <Begründung>`) und lässt sich mit „Zurückholen“ wie bisher wieder öffnen.
- **Folge „moeglich“:** bleibt `offen` wie heute. Erst ein sicherer Fehlerfall (Modell nicht erreichbar) setzt keine Marke, damit der nächste Lauf es erneut versucht; ein gelesenes „moeglich“ setzt `relevanz_geprueft`, damit nicht täglich neu gefragt wird.
- **Zurückgeholte bleiben offen:** Was der Mensch aus „Weggelassene“ zurückholt oder was `relevanz_geprueft` trägt, wird nie wieder vom Modell beurteilt.
- **Nachbeurteilung der bisher offenen:** `belege relevanz` geht alle offenen Einträge ohne Marke durch (höchstens `max_je_lauf`, Vorgabe 40; Rest beim nächsten Lauf), lädt den Anhang über `hole` aus Gmail und wendet dieselbe Stufe an; `belege gmail` ruft dieselbe Stufe für neue UNKLAR-Funde auf. `taeglicher-lauf.sh` ruft `belege relevanz` nach `gmail` auf. Ist der Anhang im Postfach nicht mehr zu finden, bleibt er offen.
- **Schalter:** `[relevanz] aktiv = false` schaltet die Stufe ab; dann verhält sich alles wie vor #163. Ohne Abschnitt: aktiv.
- **Datenschutz:** Der Inhalt des Anhangs geht zur Beurteilung an Claude (Abo). Das ist die ausdrückliche Anforderung des Betreibers (26.12.2026), anders als bei ADR-0020 (dort ging es um das Auslesen von Zahlen). In Protokoll, Fehlertext und Bericht erscheinen nie Inhalte, Absender oder Dateinamen aus dem Anhang, nur die Art des Fehlers und Zählungen.
- **Archiv unverändert:** Das Archiv und `daten/archiv` werden nie berührt; keine Probeläufe gegen das echte Archiv in Tests.
- **Messung (nur Server):** `belege relevanz --messen` ändert nichts. Es legt dem Modell (a) bereits archivierte Belege aus dem Postfach (bekannt relevant, Stichprobe bis `max_je_lauf`) und (b) vom Menschen weggelassene Anhänge (bekannt irrelevant) vor und gibt nur Zählungen aus: Regel-Spalte (alle bleiben offen), Modell weglassen/offen je Gruppe. Zielwert: Gruppe (a) „weggelassen“ = 0. Ist er größer 0, bleibt `aktiv = false`, und das Ergebnis geht als Zählung (keine Namen) ins Issue.

## Acceptance Criteria

- **AC-1:** Given ein erfundener UNKLAR-Fund (Foto „IMG_1.jpg“, Mail „Weihnachtsgrüße“) und ein gemocktes `claude -p`, das `sicher_irrelevant` mit Begründung liefert / When `importiere` mit `relevanz` läuft / Then steht der Anhang in der Merkliste mit `stand=weglassen`, `automatisch=true` und der Begründung, und nichts liegt im Archiv.
- **AC-2:** Given derselbe Fund, das Modell liefert `moeglich` / When `importiere` läuft / Then bleibt der Eintrag `offen` und `relevanz_geprueft` ist gesetzt.
- **AC-3:** Given das Modell liefert kein JSON, ein JSON ohne Begründung, einen unbekannten Wert, überschreitet die Zeitgrenze, endet mit Exit-Code 1 oder das Programm `claude` fehlt / When die Stufe läuft / Then bleibt der Eintrag `offen`, der Lauf bricht nicht ab, und `relevanz_geprueft` ist nicht gesetzt (nächster Lauf versucht es erneut).
- **AC-4:** Given ein Fund, den die Regeln als BELEG oder KEIN_BELEG einstufen / When `importiere` läuft / Then wird das Modell nicht aufgerufen und das Ergebnis ist unverändert.
- **AC-5:** Given `[relevanz] aktiv = false` oder kein `relevanz` übergeben / When `importiere` läuft / Then wird das Modell nicht aufgerufen und der UNKLAR-Fund bleibt offen wie vor #163.
- **AC-6:** Given ein Eintrag, den der Mensch aus „Weggelassene“ zurückgeholt hat (`relevanz_geprueft` gesetzt) / When `belege relevanz` und `belege gmail` laufen / Then fragt keine von beiden das Modell erneut und der Eintrag bleibt offen.
- **AC-7:** Given zwei offene Einträge ohne Marke, ein Fake-Gmail und ein gemocktes Modell (einer „sicher_irrelevant“, einer „moeglich“) / When `belege relevanz` läuft / Then ist der erste weggelassen, der zweite offen mit Marke, und das Archiv ist unverändert.
- **AC-8:** Given mehr offene Einträge ohne Marke als `max_je_lauf` / When `belege relevanz` läuft / Then werden höchstens `max_je_lauf` beurteilt und die übrigen bleiben ohne Marke.
- **AC-9:** Given ein offener Eintrag, dessen Mail im Postfach nicht mehr existiert / When `belege relevanz` läuft / Then bleibt er offen ohne Marke und ohne Fehlerabbruch.
- **AC-10:** Given der Aufruf des Modells / When er gebaut wird / Then enthält er `-p`, `--output-format json`, `--allowedTools Read`, kein Shell-Werkzeug und keinen API-Schlüssel, und der Wegwerf-Ordner ist danach gelöscht.
- **AC-11:** Given ein automatisch weggelassener Anhang / When die Web-App „Weggelassene“ zeigt und der Konnektor `weggelassene_anhaenge` liefert / Then steht die Begründung des Modells (`Automatisch weggelassen: …`) in der Zeile, und „Zurückholen“ macht den Anhang wieder offen (stand `offen`, Marke bleibt).
- **AC-12:** Given ein Fehlerfall mit privaten Angaben im Anhang (erfundener Absender, Dateiname) / When der Lauf Fehler meldet / Then enthalten Ausgabe und Protokoll weder Absender noch Dateiname noch Inhalt, nur Art und Zahl.
- **AC-13:** Given ein erfundener Messsatz (Gruppe a: 5 erfundene Beleg-Mails, Gruppe b: 5 erfundene Privatmails) und ein gemocktes Modell / When `belege relevanz --messen` läuft / Then gibt es nur Zählungen je Gruppe und Spalte (Regel: alle offen; Modell: weggelassen/offen) aus und ändert weder Merkliste noch Archiv. Auf dem Server gemessen: Gruppe (a) „weggelassen“ ist 0, sonst bleibt `aktiv = false`.
- **AC-14:** Given ein Durchlauf in der Web-App mit erfundenen Daten und gemocktem Modell / When die Aufgabenliste geöffnet wird / Then fehlt die private Grußmail unter „Offene Anhänge“, die Rechnungsvorschlag-Mail bleibt offen, und die Grußmail steht unter „Weggelassene“ mit Begründung.

## Was darf sich nicht ändern

Erkennungsregeln und ihre Urteile, Archivformat, Hash-Doppelschutz, Merkliste für Entscheidungen des Menschen (archivieren, weglassen, zurück), Zeitraum-Logik (#153), Mailtext-Belege (#154, ADR-0022), Erfolgsstempel des täglichen Laufs (ein Modellfehler lässt den Lauf nicht scheitern).

## Test Plan

`tests/test_relevanz.py` (neu): AC-1 bis AC-3, AC-10, AC-12 mit gemocktem Aufrufer (kein echter `claude`); `tests/test_gmail.py` (Fake-Gmail): AC-1, AC-4, AC-5, AC-9; `tests/test_vorlage.py`: AC-6, AC-11 (Zustand); `tests/test_cli.py`: AC-7, AC-8, AC-13; `tests/test_dienst.py` bzw. `tests/test_konnektor.py`: AC-11; `tests/test_oberflaeche.py` (Playwright): AC-14. Nur erfundene Mails, zuerst rot, dann grün; danach Lauf von test_erkennung, test_gmail, test_vorlage, test_cli, test_dienst, test_konnektor, test_oberflaeche.

## Definition of Done

Alle AC belegt, betroffene Tests grün, Durchlauf AC-14 in der Web-App belegt, ADR-0023 geschrieben (README-Tabelle ergänzt), Server: `claude -p` läuft angemeldet (geprüft), Messung nach AC-13 auf dem Server gelaufen und im Issue als reine Zählung festgehalten, danach `[relevanz] aktiv` auf dem Server gesetzt und die heute offenen Anhänge einmal nachbeurteilt, `taeglicher-lauf.sh` ruft die Stufe auf.
