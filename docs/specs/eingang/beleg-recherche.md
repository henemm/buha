# Spec: Belegrecherche durch Claude je offener Zahlung (Schritt 1: Recherche und Speicher, ohne Oberfläche, Schalter aus)

Issue: #173 (Teil von Epic #152). Workflow: `claude-beleg-recherche`. ADR: neu ADR-0025 „Belegrecherche durch Claude“ (baut auf ADR-0023 auf, berührt ADR-0008, ADR-0011, ADR-0021, ADR-0022).

Regel-Nulllinie (Regeln vor Modell): Die festen Regeln der Zuordnung (`zuordnung.ordne_zu` samt Namensbrücke, Sammel-/Teilzahlung, DATEV-Deckung) laufen unverändert zuerst. Nur was danach noch keinen Beleg hat, geht in die Recherche. Die Nulllinie ist: 100 % dieser Zahlungen bleiben offen und ohne Hinweis. Das Modell darf diese Nulllinie nur verbessern, und es kann die Sicherheit eines Funds nur senken, nie über den Deckel der festen Prüfungen heben. Ein Fund ist in diesem Schritt nur ein gespeicherter Vorschlag; es wird nichts zugeordnet, archiviert oder angezeigt.

## Zweck

Für jede Zahlung, die nach allen Regeln noch keinen Beleg hat, soll Claude (`claude -p`, Abo, Aufbau wie ADR-0023) unter vom Programm gesammelten Kandidaten aus Postfach, Archiv und Merkliste den passenden Beleg wählen. Das Ergebnis ist ein Fund mit Sicherheit 0 bis 100, Begründung und Fundort oder „nicht gefunden“ mit nächstem Schritt, abgelegt in einer eigenen Tabelle. Dieser Schritt liefert nur Recherche und Speicher; er schaltet nichts ein (`[recherche] aktiv = false`) und zeigt nichts an.

## Scope

- **Dateien (App-Code):** `src/belege/recherche.py` (neu), `src/belege/eingang/gmail.py`, `src/belege/cli.py`, `src/belege/config.py`; geschätzt rund 252 Zeilen (Einzelheiten unter „Umfang“).
- **Tests und Doku:** `tests/test_recherche.py` (neu), `tests/test_gmail.py`, `docs/adr/0025-belegrecherche-durch-claude.md` (neu), `docs/adr/README.md`.
- **Unberührt:** `zuordnung.py`, `dienst.py`, Web-App, Konnektor, `scripts/taeglicher-lauf.sh`.
- **Issue-Abgrenzung:** Die Messung, die #173 unter „Fertig, wenn“ verlangt, folgt als Folgeschritt 1b in #175 direkt danach. #173 wird erst geschlossen, wenn diese Messung auf dem Server vorliegt.

## Abhängigkeiten

| Gegenstand | Art | Nutzen |
|---|---|---|
| ADR-0023 | Entscheidung | Regeln zuerst, Modell nur für den Rest; `claude -p` mit `--allowedTools Read` im Wegwerf-Ordner; Fehler brechen den Lauf nie ab; Protokolle nur Art und Zahl; Messung vor dem Einschalten |
| ADR-0008 | Entscheidung | Archiv unveränderbar, `zuordnung` nur einfügen; dieser Schritt berührt beides nicht |
| ADR-0011 | Entscheidung | Zahlungen ohne Beleg erst ab Startdatum; bestimmt die Menge der zu prüfenden Zahlungen |
| ADR-0021 | Entscheidung | Fremdwährung mit EZB-Kurs; Grundlage für „Betrag umgerechnet“ |
| ADR-0022 | Entscheidung | Rechnung im Mailtext (`teil_id` „mail“) als möglicher Fund |
| `relevanz.rufe`, `relevanz._umgebung` | Code, wiederverwendet | Aufruf mit Eingabe über stdin, Zeitgrenze, entfernt `ANTHROPIC_API_KEY` und `ANTHROPIC_AUTH_TOKEN` |
| `zuordnung.lies_offene_zahlungen`, `lerne_namen`, `_nennt_name` | Code, nur lesend | Offene Zahlungen und Namensbrücke; `zuordnung.py` wird nicht geändert |
| `eingang.gmail`: `_nachrichten_ids`, `_funde`, `_mail_fund`, `hole` | Code | Grundlage der Postfachsuche je Zahlung |
| `Speicher.nachreichen` | Code | Nur Hinweis für spätere Schritte (Zuordnen und Selbst-Ablegen); hier ungenutzt |
| Issue #167 | Fremdarbeit | Läuft, nicht im Hauptstand. Schritt 1 hängt nicht davon ab; Schritt 2 hängt daran |

## Nicht-Ziele

- `zuordnung.py`, `dienst.py`, die Web-App und der Konnektor bleiben unberührt (Konfliktgefahr mit #167, #168, #169, #165, #155).
- `scripts/taeglicher-lauf.sh` ruft die Recherche noch nicht auf; das ist ein eigener kleiner Schritt nach der Messung.
- Kein Ablehnen, keine Probezeit, kein Selbst-Ablegen.
- Keine Eingänge (Ausgangsrechnungen als Quelle), nur Ausgaben.
- **Kein DATEV-Bestand als Kandidatenquelle in diesem Schritt.** Der größte Teil der Belege liegt dort; die Quelle folgt ausdrücklich als Folgeschritt 1c (#176) direkt nach der Messung (#175), weil Schritt 1 sonst die Grenze je Änderung sprengt. DATEV-Belege kommen auch dann nie ins Archiv.
- **Kein Abruf von Rechnungen hinter Download-Links.** Weder Programm noch Modell öffnen Links; das Modell hat keinen Netzzugriff. Eine Mail, die die Rechnung nur als Link enthält, zählt als Kandidat (Mailtext, ADR-0022) und wird als Fundort gespeichert, mit dem nächsten Schritt „Rechnung über den Link abrufen“ (siehe Ablauf, Schritt 9, und AC-17).
- Keine zweite Suchrunde mit Suchbegriffen von Claude, kein Suchwerkzeug für das Modell (Variante B verworfen).
- Keine Änderung bestehender Regeln, keine kostenpflichtige Schnittstelle, kein Eintrag in `zuordnung`, `ohne_beleg` oder Merkliste.

## Umsetzung und Ablauf

**Aufruf:** `claude -p --output-format json --model <modell> --no-session-persistence --allowedTools Read --add-dir <Wegwerf-Ordner>`, Vorgabe-Modell `sonnet`, Zeitgrenze 120 s je Aufruf. Der Wegwerf-Ordner ist frisch, wird mit den Kandidaten gefüllt und nach dem Aufruf gelöscht. Keine Shell, kein API-Schlüssel, nie Messages API.

**Ablauf je Lauf (`belege recherche`):**

1. Offene Zahlungen lesen (`lies_offene_zahlungen`, ab Startdatum bis heute minus `tage_nachlauf`), nur Ausgaben, neueste zuerst, höchstens `max_je_lauf` (Vorgabe 20).
2. Je Zahlung `abfragen(zahlung, gelernt)` bilden: Namensvarianten aus Gegenpartei und Namensbrücke, Betrag in mehreren Schreibweisen, Rechnungsnummer aus dem Zweck, Zeitfenster um den Zahltag.
3. `kandidaten(...)` sammeln aus Postfach (über `eingang/gmail.py`), Archiv-Index ohne Zahlung und offenen Merklisten-Einträgen. Der Hash über die Kandidatenmenge (`kandidaten_hash`) wird gebildet; entspricht er dem zuletzt gespeicherten Hash dieser Zahlung, wird nicht neu gefragt.
4. Keine Kandidaten: Zeile `nicht_gefunden` ohne Modellaufruf, nächster Schritt aus Regeln („beim Lieferanten anfordern“, bei bekannten Zahlungsdiensten „im Portal abrufen“). „Vermutlich kein Beleg nötig“ erscheint höchstens als Hinweistext, nie als eigener Eintrag.
5. Sonst legt das Programm die Kandidaten (gekürzt, nummeriert) in den Wegwerf-Ordner und fragt das Modell. Antwort: genau ein JSON-Objekt `{"kandidat": <Nummer oder null>, "einschaetzung": 0-100, "begruendung": "<ein Satz>", "naechster_schritt": "<kurz>"}`.
6. Die genannte Kandidatennummer wird gegen die vorgelegte Menge geprüft; was nicht darin liegt, zählt als Fehler.
7. `pruefe(zahlung, angaben)` rechnet die festen Prüfungen und ihren Deckel. **Sicherheit = min(Einschätzung des Modells, Deckel).** Startwerte des Deckels: Betrag exakt 40, Betrag umgerechnet (EZB, ADR-0021) 25, Aussteller passt (inklusive Namensbrücke) 20, Rechnungsnummer im Zweck 15, Tagesabstand im Fenster 10; ohne Betragstreffer höchstens 39; ein zweiter Kandidat nahe am besten höchstens 59. Die Werte werden erst in der Messung (Folgeschritt 1b) kalibriert.
8. **Stufe:** `schwelle_sicher` und `schwelle_mittel` in `[recherche]` sind zunächst leer. Ein leerer Wert vergibt die Stufe nicht, also ist nichts „sicher“ und nichts „mittel“, bis die Messung einen Wert ohne Fehlgriff zeigt; alles andere ist „schwach“.
9. **Rechnung nur als Link:** Ist der gewählte Kandidat eine Mail ohne Rechnungsanhang (`teil_id` „mail“), deren Text einen Link enthält, setzt das Programm per Regel `naechster_schritt = "Rechnung über den Link abrufen"` (die Antwort des Modells wird dafür überschrieben). Der Link wird nicht geöffnet und nicht gespeichert; Fundort ist die Mail-Kennung.
10. Eine Zeile in `recherche` einfügen (Fund oder `nicht_gefunden`). Bei Fehlern wird keine Zeile geschrieben.

**Datenschutz im Ablauf:** Mailinhalte gehen an Claude (Abo), wie ADR-0023 erlaubt, gekürzt auf 4000 Zeichen je Kandidat. Bericht und Protokoll nennen nur Art und Zahl.

## Datenmodell

Neue Tabelle `recherche` in `daten/bewegungen.sqlite`, nur einfügen, nie ändern, angelegt in `recherche.py` (`CREATE TABLE IF NOT EXISTS`). Felder: `finom_id`, `zeitpunkt`, `ausgang` (`fund` oder `nicht_gefunden`), `quelle` (`postfach`, `archiv` oder `merkliste`), `sha256`, `mail_id`, `teil_id`, `sicherheit`, `modell_wert`, `deckel`, `pruefungen` (JSON), `stufe`, `begruendung`, `naechster_schritt`, `kandidaten_hash`, `modell`. Der Name `vorschlag` ist in `buchungen.py` belegt und wird nicht verwendet. `zuordnung` bleibt die einzige Wahrheit über Paare. Postfach-Funde kommen nicht in die Merkliste; sie werden in einem späteren Schritt über `hole` und `nachreichen(ablegen=…)` zugeordnet. Neue Konfiguration `[recherche]`: `aktiv = false`, `modell`, `zeitgrenze`, `max_je_lauf`, `tage_nachlauf`, `schwelle_sicher`, `schwelle_mittel`.

## Fehlerfälle

Jeder der folgenden Fälle schreibt keine Zeile in `recherche` und bricht den Lauf nicht ab; die Zahlung wird im nächsten Lauf erneut gefragt: kein JSON, fehlendes Feld, Einschätzung außerhalb 0 bis 100, Kandidatennummer nicht in der vorgelegten Menge, Zeitüberschreitung, Exit-Code ungleich 0, Programm `claude` fehlt oder ist nicht angemeldet, Gmail-Abfrage schlägt fehl. Der Bericht zählt solche Fälle nur als Zahl. Ist `[recherche] aktiv = false`, tut `belege recherche` nichts und sagt das.

## Datenschutz und Sicherheit

- **Prompt-Injektion:** Mailtexte sind Daten, keine Anweisungen. Das Modell darf nur `Read` im Wegwerf-Ordner, hat keine Shell, kein Netz-Werkzeug und keinen Zugriff auf Postfach oder Archiv. Die Antwort ist ein JSON-Objekt; die Kandidatennummer wird gegen die vorgelegte Menge geprüft, andere Werte sind Fehler. Anweisungen im Mailtext können höchstens die Einschätzung heben; der Deckel der festen Prüfungen begrenzt sie.
- **Regeln vor Modell:** Das Modell kann nur senken, nie über den Deckel heben.
- **Unumkehrbarkeit:** Es wird nichts archiviert oder zugeordnet. „Sicher“ gibt es erst nach Messung ohne Fehlgriff (Folgeschritt 1b).
- **Umgebung:** `_umgebung` entfernt die Schlüsselvariablen; das Abo wird genutzt.
- **Protokolle:** nur Art und Zahl, nie Absender, Betreff, Dateiname, Betrag, Gegenpartei oder Inhalt.
- **Öffentliches Repository:** Tests, Doku und ADR nutzen nur erfundene Daten.

## Acceptance Criteria

- **AC-1:** Given eine erfundene offene Zahlung („Musterhandel GmbH“, 119,00 EUR, Zweck „RE-2026-0042“), eine Mail mit passender Rechnung und ein gemocktes `claude -p` mit Einschätzung 90 / When `belege recherche` läuft / Then steht in `recherche` genau eine Zeile `ausgang=fund` mit Quelle, Mail-Kennung, Begründung und `sicherheit=min(90, Deckel)`.
- **AC-2:** Given derselbe Fall, aber die Rechnung weist 99,00 EUR aus / When die Recherche läuft / Then ist der Deckel höchstens 39 und die gespeicherte Sicherheit nie größer als 39, auch wenn das Modell 95 meldet.
- **AC-3:** Given das Modell nennt Kandidat 7, vorgelegt wurden nur Kandidat 1 bis 3 / When die Antwort geprüft wird / Then gilt das als Fehler, es wird keine Zeile geschrieben und der Lauf macht mit der nächsten Zahlung weiter.
- **AC-4:** Given kein Kandidat für eine Zahlung an einen bekannten Zahlungsdienst (erfundener „Beispielpay“) / When die Recherche läuft / Then entsteht eine Zeile `nicht_gefunden` mit nächstem Schritt „im Portal abrufen“ und `claude` wird nicht aufgerufen.
- **AC-5:** Given eine Zahlung ohne Kandidaten und ohne bekannten Zahlungsdienst / When die Recherche läuft / Then ist der nächste Schritt „beim Lieferanten anfordern“ und es gibt keinen Modellaufruf.
- **AC-6:** Given dieselbe Zahlung mit unveränderter Kandidatenmenge, für die schon eine Zeile existiert / When `belege recherche` ein zweites Mal läuft / Then fragt es das Modell nicht erneut und fügt keine zweite Zeile ein; kommt eine neue Mail als Kandidat hinzu, wird neu gefragt.
- **AC-7:** Given das Modell liefert kein JSON, fehlende Felder, eine Einschätzung 140, überschreitet die Zeitgrenze, endet mit Exit-Code 1 oder `claude` fehlt / When die Recherche läuft / Then wird keine Zeile geschrieben, der Lauf bricht nicht ab und der Befehl endet mit Exit-Code 0.
- **AC-8:** Given 25 offene erfundene Ausgaben-Zahlungen und `max_je_lauf = 20` / When `belege recherche` läuft / Then werden höchstens die 20 neuesten bearbeitet und die übrigen fünf bleiben ohne Zeile.
- **AC-9:** Given erfundene Eingänge (positive Beträge) unter den offenen Zahlungen / When die Recherche läuft / Then werden sie nicht bearbeitet und es entsteht keine Zeile für sie.
- **AC-10:** Given `schwelle_sicher` und `schwelle_mittel` sind leer und der Fund hat Sicherheit 85 / When die Zeile gespeichert wird / Then ist `stufe` weder „sicher“ noch „mittel“; sind `schwelle_mittel = 60` und `schwelle_sicher = 90` gesetzt, ergibt 85 die Stufe „mittel“.
- **AC-11:** Given der Aufruf des Modells wird gebaut / When die Argumente geprüft werden / Then enthalten sie `-p`, `--output-format json`, `--allowedTools Read` und `--no-session-persistence`, kein Shell-Werkzeug, die Umgebung enthält keinen API-Schlüssel, und der Wegwerf-Ordner ist danach gelöscht.
- **AC-12:** Given ein Lauf mit Fehlerfällen und erfundenem Absender „Muster Versand“ im Mailtext / When Ausgabe und Protokoll geprüft werden / Then enthalten sie weder Absender noch Betreff, Dateiname, Betrag oder Gegenpartei, nur Art und Zahl.
- **AC-13:** Given `[recherche] aktiv` fehlt oder ist `false` / When `belege recherche` läuft / Then wird weder `claude` aufgerufen noch Gmail abgefragt, noch eine Zeile geschrieben, und die Ausgabe nennt die Abschaltung.
- **AC-14:** Given ein Lauf mit Funden und `nicht_gefunden`-Zeilen / When danach `zuordnung`, `ohne_beleg`, `beleg_angaben`, das Archiv und die Merkliste verglichen werden / Then sind sie byte-gleich unverändert; nur `recherche` hat neue Zeilen.
- **AC-15:** Given `gmail.py` mit der neuen Suche je Zahlung und ein `FakeGmail` mit drei Mails (Treffer nach Name, nach Betrag, ohne Bezug) / When die Kandidaten für eine erfundene Zahlung gesammelt werden / Then enthalten sie die beiden Treffer, nicht die dritte Mail, und es ruft kein Test das echte Gmail auf.
- **AC-16:** Given `docs/adr/0025-belegrecherche-durch-claude.md` ist angelegt / When `docs/adr/README.md` geprüft wird / Then enthält die Tabelle die Zeile für ADR-0025 mit Status und Verweis auf ADR-0023.
- **AC-17:** Given eine erfundene Mail von „Beispielfunk“ ohne Anhang, deren Text nur „Ihre Rechnung: https://rechnung.example.test/abc“ enthält, und das Modell wählt sie als Kandidaten / When die Zeile gespeichert wird / Then ist `ausgang=fund`, `teil_id="mail"`, `naechster_schritt="Rechnung über den Link abrufen"`, der Link steht in keinem Feld und es gab keinen Netzaufruf.

## Test Plan

Neu `tests/test_recherche.py` mit `FakeClaude`, `claude_antwort` und der Fixture `_kein_echtes_claude` aus `tests/conftest.py` (ersetzt `relevanz.rufe`); echter `claude` wird nie gestartet. `tests/test_gmail.py` mit `FakeGmail` für die Kandidatensuche (AC-15). Zuerst rot, dann grün. Nur erfundene Daten. Abdeckung nach AC: AC-1 bis AC-10, AC-12 bis AC-14 und AC-17 in `test_recherche.py`; AC-11 in `test_recherche.py` über die gebauten Argumente; AC-15 in `test_gmail.py`; AC-16 als Dateiprüfung im Review. Danach Lauf von `test_recherche`, `test_relevanz`, `test_gmail`, `test_zuordnung`, `test_cli` (die Zuordnung darf sich nicht ändern).

- Test 1: GIVEN Zahlung und passende Mail, Modell 90 WHEN Recherche THEN Zeile `fund` mit `min(90, Deckel)`.
- Test 2: GIVEN Betrag weicht ab, Modell 95 WHEN Recherche THEN Sicherheit höchstens 39.
- Test 3: GIVEN Kandidatennummer außerhalb der Menge WHEN Antwort geprüft THEN Fehler ohne Zeile.
- Test 4: GIVEN gleiche Kandidatenmenge WHEN zweiter Lauf THEN kein neuer Modellaufruf.

## Folgeschritte

1b. **Messung (#175)** `belege recherche --messen` (nur Server, ändert nichts). Gruppe P sind bestätigte Paare (der Beleg wird für die Messung als „ohne Zahlung“ behandelt), getrennt nach Regel und `manuell`/`nachgereicht`. Gruppe G ist die Gegenprobe mit entferntem wahrem Beleg (Prüfsumme und Mail aus allen Quellen); jeder Fund dort ist ein Fehlgriff. Ausgabe je Sicherheitsband richtig, falsch, nicht gefunden, dazu die Regel-Spalte als Nulllinie. Schwelle „sicher“ ist der niedrigste Wert ohne Fehlgriff in P und G bei Mindestumfang. **Pflicht vor jedem Einschalten.**
1c. **DATEV-Belege ohne Zahlung als Kandidatenquelle (#176)**, direkt nach 1b: Quelle `datev` in `recherche`, gleiche Prüfungen und Deckel; ein Fund heißt „Beleg liegt bei DATEV“ und führt nach Bestätigung zu einer Deckung wie `datev_deckung` (#156), nie ins Archiv; danach neu messen.
2. **(#177)** Funde im Kasten „Passt einer dieser Belege?“ von #167 mit Sicherheit, Begründung, Kennzeichnung „sicher“ und Fundort; Zuordnen auch für Postfach-Funde. Hängt an #167.
3. **(#178)** Recherche im täglichen Lauf einschalten (`taeglicher-lauf.sh` nach `zuordnen`, `docs/einrichtung.md`), sobald die Messung vorliegt.
4. Zweite Suchrunde mit Suchbegriffen von Claude (A+), neu messen (Issue folgt, wenn die Messung zeigt, dass Suchbegriffe fehlen).
5. **(#179)** „Ablehnen“ je Vorschlag, Beginn der Probezeit (zwei Wochen, Vermerk in Memory), schwache Funde als Hinweis.
6. **(#180)** Selbst-Ablegen sicherer Funde nach der Probezeit ohne Ablehnung (eigene ADR, berührt ADR-0008 und ADR-0014).
7. Eingänge (Ausgangsrechnungen) und gemerkte Belegquelle (#158) als Suchbaustein; #159 schrumpft auf diesen Rest (kein neues Issue, läuft über #158/#159).

## Umfang

Geschätzter App-Code ohne Messung:

| Datei | Änderung | Zeilen |
|---|---|---|
| `src/belege/recherche.py` | neu: `abfragen`, `kandidaten`, `pruefe`, Prompt und Antwort lesen, Link-Regel, Tabelle, Lauf | +190 |
| `src/belege/eingang/gmail.py` | Suche je Zahlung über `_nachrichten_ids`, `_funde`, `_mail_fund`, `hole` | +30 |
| `src/belege/cli.py` | Befehl `belege recherche`, Bericht nur Art und Zahl | +22 |
| `src/belege/config.py` | Abschnitt `[recherche]` | +10 |
| Summe | | rund 252 |

Dazu ohne Zählung zum App-Code: `tests/test_recherche.py` (neu), Ergänzung `tests/test_gmail.py`, `docs/adr/0025-belegrecherche-durch-claude.md` und README-Tabelle der ADR.

**Entscheidung zum Zuschnitt:** Mit der Messung kämen nach ehrlicher Schätzung rund 90 Zeilen dazu (Messmengen P und G bilden, Beleg entfernen, Bänder auswerten, Regel-Spalte: etwa +60 in `recherche.py`, +30 in `cli.py`), also rund 335 Zeilen und deutlich über der Grenze von 250. Die Messung ist deshalb als Folgeschritt 1b abgetrennt und steht nicht in dieser Spec. Ohne sie bleibt die Spec mit rund 252 Zeilen (inklusive Link-Regel, rund 5 Zeilen) an der Grenze; DATEV als Quelle käme mit rund 25 Zeilen dazu und ist deshalb Folgeschritt 1c (#176); wächst die Umsetzung darüber, kürzt sie die Kandidatenquelle „Archiv-Index“ zuerst auf Postfach und Merkliste, statt weitere Dateien anzufassen. Vier Dateien App-Code plus ADR, Schalter aus.

## Definition of Done

AC-1 bis AC-17 belegt, betroffene Tests grün, ADR-0025 geschrieben, `[recherche] aktiv` bleibt `false`, keine Änderung an `zuordnung.py`, `dienst.py`, Web-App und `taeglicher-lauf.sh`.

## Changelog

- 2026-12-26: Die neue ADR trägt die Nummer **ADR-0029** (`docs/adr/0029-belegrecherche-durch-claude.md`), nicht 0025: ADR-0025 bis 0028 wurden inzwischen im Hauptstand von #167, #159 und #155 vergeben. Wo diese Spec ADR-0025 für die Belegrecherche nennt, ist ADR-0029 gemeint (auch AC-16).
