# Kontext: claude-beleg-recherche (#173)

Teil von Epic #152. Stand 26.12.2026.

## Auftrag

Für jede Zahlung, die nach allen Regeln noch keinen Beleg hat, recherchiert Claude (`claude -p`, Abo, Aufbau wie ADR-0023) selbst nach dem Beleg und legt einen Vorschlag mit Sicherheit 0–100, Begründung und Fundort an die Zahlung, oder begründet „nicht gefunden“ mit nächstem Schritt.

PO-Vorgaben (Issue-Kommentare 26.12.2026):
- Sicherheit 0–100 je Fund = Claudes Einschätzung **plus** feste Prüfungen (Betrag exakt/umgerechnet, Abstand Beleg- zu Zahltag, Aussteller ↔ Gegenpartei/Namensbrücke, Rechnungsnummer im Zweck, kein zweiter Kandidat).
- Schwellen werden gemessen (bekannte Paare, Gegenprobe ohne wahren Beleg). „Sicher“ erst ab dem Wert ohne Fehlgriff.
- Wege: **sicher** → zwei Wochen Probezeit als gekennzeichneter Vorschlag oben, danach legt Claude selbst ab (nur wenn in der Probezeit kein sicherer Vorschlag abgelehnt wurde); **mittel** → immer Vorschlag mit einem Klick; **schwach** → Hinweis mit Begründung und nächstem Schritt.
- Probezeit-Beginn in Memory vermerken, Prüfung macht Claude.
- Nicht dabei: Änderung an bestehenden Regeln, kostenpflichtige Schnittstelle.

## Betroffene Bereiche

- `src/belege/relevanz.py`: heutiger `claude -p`-Aufruf. Wiederverwendbar: `rufe` (subprocess, stdin, Zeitgrenze, cwd), `_umgebung` (entfernt `ANTHROPIC_API_KEY`/`ANTHROPIC_AUTH_TOKEN`), Wegwerf-Ordner mkdtemp/rmtree, `_lies` (JSON-Hülle → inneres Objekt), Fehler → Ergebnis statt Ausnahme, `Stufe(aufruf=…)` zum Einspritzen.
- `src/belege/zuordnung.py`: Regeln (`ordne_zu`, `_eindeutig`, `lerne_namen`/`_nennt_name` = Namensbrücke, Sammel/Teil, DATEV). Zahlung = dict `finom_id, datum, betrag (Cent), waehrung, gegenpartei, zweck`. Speicher SQLite `daten/bewegungen.sqlite`: Tabellen `zuordnung` (nur einfügen, nie ändern), `beleg_angaben`, `ohne_beleg`, `datev_deckung`. Kein Feld für Sicherheit oder Begründung.
- **#167 (läuft, Phase Umsetzung, iMac)**, Spec `docs/specs/fast/beleg-zuordnen.md` im Zweig von #167: `zuordnung.vorschlaege(zahlung, kandidaten, gelernt)` (feste Regeln, höchstens 3), `/api/aufgaben` liefert je Zahlung `vorschlaege` (`sha256, quelle, titel, betreff, dateiname, datum, betrag, gruende, tage`), `POST /api/zahlungen/{finom_id}/zuordnen` mit `{"sha256"}` archiviert offene Anhänge unverändert und schreibt Regel `manuell`; Kasten „Passt einer dieser Belege?“ in der Web-App. Kandidaten nur aus Merkliste und Archiv, nicht aus dem ganzen Postfach. #173 hängt hier an: Claude-Funde müssen in denselben Kasten (mit Sicherheit, Begründung, Kennzeichnung „sicher“) und über denselben Weg zuordenbar sein. Folgeschritte von #167: #170 Suche, #171 Umkehrung.
- `src/belege/eingang/gmail.py`: `_nachrichten_ids(service, suche)`, `suche_mit_zeitraum`, `hole`, `importiere`. Eine Suche je Zahlung gibt es noch nicht (offen: #159 gezielte Postfachsuche, #158 Belegquelle je Gegenpartei; Sitzung zu #155/Belegquelle läuft). Mail ohne Anhang als Fund: ADR-0022 (`teil_id` „mail“).
- `src/belege/cli.py` / `config.py`: Muster `[relevanz] aktiv, modell, zeitgrenze, max_je_lauf`, Befehl `belege relevanz [--messen]`. Neuer Befehl und Abschnitt nach gleichem Muster naheliegend.
- `scripts/taeglicher-lauf.sh`: gmail → finom → zuordnen → kontieren → relevanz → (Monatserster) pruefen → Stempel. Die Recherche gehört nach `zuordnen` (erst dann steht fest, was offen ist), mit eigener Zeitgrenze.
- `werkzeuge/zuordnung_messen.py`: misst Zuordnung gegen DATEV-Kontoblatt + Finom-CSV + Beleg-ZIP (richtig/falsch/ungeprüft). Grundlage für die geforderte Messung „Regeln allein vs. Regeln plus Claude“ und die Gegenprobe ohne wahren Beleg; braucht dafür eine Erweiterung (Claude-Stufe einspritzbar, Beleg entfernen).
- Tests: `tests/conftest.py` `FakeClaude`, `claude_antwort`, Fixture `_kein_echtes_claude` (ersetzt `relevanz.rufe`); `tests/test_relevanz.py`, `tests/test_zuordnung.py`, `tests/test_zuordnung_messen.py`, `tests/test_dienst.py` (`zahlungen_client` im Zweig von #167).

## Entscheidungen, die gelten

- ADR-0023: Regeln zuerst, Modell nur für den Rest; `claude -p --output-format json --no-session-persistence --allowedTools Read --add-dir <Wegwerf>`, nie Messages API; Fehler brechen den Lauf nie ab; Protokolle nur Art und Zahl; Messung vor dem Einschalten.
- ADR-0008 / GoBD: Archiv unveränderbar, `zuordnung` nur einfügen. Selbst-Ablegen nach der Probezeit ist unumkehrbar → nur nach Messung ohne Fehlgriff.
- ADR-0011: Zahlungen ohne Beleg erst ab Startdatum.
- ADR-0014: Beleg nachreichen mit Bestätigung; ADR-0022: Rechnung im Mailtext.
- ADR-0021: Fremdwährung mit EZB-Kurs (für „Betrag umgerechnet“).
- Globale Regel: Claude aus Programmen nur über `claude -p`.

## Offene Fragen für die Analyse

1. **Wie sucht Claude im Postfach?** (a) Regeln sammeln Kandidaten breit vor (Namensvarianten, Betrag, Zeitfenster, Nummer; Gmail-Abfrage durch das Programm) und legen sie in den Wegwerf-Ordner, Claude urteilt nur mit Read (nah an ADR-0023, kein neuer Zugriff für das Modell); (b) Claude bekommt ein eigenes Suchwerkzeug (MCP/Skript) und sucht selbst (näher am PO-Wunsch „recherchiert selbst“, aber neuer Zugriff, schwerer zu prüfen). Empfehlung voraussichtlich (a), ggf. mit von Claude vorgeschlagenen Suchbegriffen in einer zweiten Runde.
2. **Wo liegen die Funde?** Neue Tabelle (z. B. `recherche`: finom_id, Fund-Kennung, Quelle, Sicherheit, Stufe, Begründung, nächster Schritt, Zeitpunkt, Modell) statt Zeilen in `zuordnung`; Funde aus dem Postfach, die nicht in der Merkliste stehen, müssen zuordenbar sein (in die Merkliste übernehmen oder beim Zuordnen direkt holen).
3. **Sicherheit berechnen:** Gewichtung Modell-Einschätzung vs. feste Prüfungen; Schwellen „sicher“/„mittel“ aus Messung.
4. **Probezeit:** Beginn, Zählung abgelehnter „sicherer“ Vorschläge (braucht „Ablehnen“ in der Oberfläche – gibt es in #167 noch nicht), Umschaltung.
5. **Menge und Dauer:** Aufrufe je Lauf begrenzen (`max_je_lauf`), nicht jede Zahlung täglich neu fragen (Marke wie `relevanz_geprueft`, neu fragen erst bei neuen Mails).
6. **Zuschnitt:** Umfang übersteigt eine Änderung (Grenze 4–5 Dateien, ±250 Zeilen). Aufteilung in Schritte (z. B. 1 Recherche + Speicher + Messung ohne Oberfläche, 2 Anzeige im Kasten von #167 und Zuordnen, 3 Ablehnen + Probezeit + Selbst-Ablegen) als Epic-Schritte.

## Risiken

- Gleichzeitige Arbeit an `zuordnung.py`, `dienst.py`, Web-App durch #167 (Umsetzung), #168, #169, #165, #155 → Konflikte; #173 sollte auf den Hauptstand nach #167 aufsetzen.
- Falsche „sichere“ Funde würden nach der Probezeit unumkehrbar archiviert und zugeordnet.
- Laufzeit des täglichen Laufs (viele `claude -p`-Aufrufe, je bis 120 s).
- Datenschutz: Mailinhalte gehen an Claude (Abo), wie ADR-0023 erlaubt; Protokolle und Messausgaben nur Zahlen. Keine echten Daten in Tests, Doku, Issues.
- Gmail-Abfragen je Zahlung: Kontingent und Laufzeit.


## Analysis

Stand 26.12.2026, Phase 2. Grundlage: drei Explore-Läufe (Dateien, Specs, Abhängigkeiten) und strategische Bewertung (Plan).

### Problem in zwei Sätzen

Nach allen Regeln bleiben Zahlungen ohne Beleg, deren Beleg zwar im Postfach oder Archiv liegt, aber von keiner festen Regel erkannt wird. Claude soll je solcher Zahlung die Lage verstehen, unter breit gesammelten Kandidaten den passenden Beleg wählen und einen Fund mit Sicherheit, Begründung und Fundort (oder „nicht gefunden“ mit nächstem Schritt) hinterlegen.

### Befunde aus dem Code

- `relevanz.py`: `rufe`, `_umgebung` wiederverwendbar; `_lies`, `_eingabe`, `ANWEISUNG` sind auf das Relevanz-Urteil zugeschnitten und werden nicht geteilt. Aufruf nur mit `--allowedTools Read` im Wegwerf-Ordner → Postfachsuche muss im Programm laufen.
- `zuordnung.lies_offene_zahlungen(pfad, ab, bis)` (Z. 52) liefert die offenen Zahlungen nur lesend (`finom_id, datum, betrag, gegenpartei, zweck`), ohne `zuordnung`, `ohne_beleg`, `datev_deckung`. DATEV-gedeckte Zahlungen sind damit schon draußen; DATEV als Kandidatenquelle entfällt.
- `Speicher.nachreichen(..., ablegen=…)` archiviert und ordnet in einer Transaktion zu und rollt bei Fehler zurück; das ist der Weg für Zuordnen und später Selbst-Ablegen.
- `gmail._nachrichten_ids(service, suche)` (Z. 121), `_funde`, `_mail_fund`, `hole(service, mail_id, sha)` (Z. 182) tragen eine Kandidatensuche je Zahlung; es gibt noch keine.
- Tabellenname `vorschlag` ist in `buchungen.py` belegt. ADR-0024 ist im Zweig von #167 vergeben → neue ADR bekommt die nächste freie Nummer (voraussichtlich 0025).
- Merkliste (`zustand.json`) trägt nach #167 `angaben`; Relevanz-Marke `relevanz_geprueft` liegt im Zustand.
- Tests: `FakeClaude`, `claude_antwort`, autouse `_kein_echtes_claude` (ersetzt `relevanz.rufe`), `FakeGmail` in `tests/test_gmail.py`.
- #167 (iMac, Umsetzung, nicht im Hauptstand) baut Kasten, `vorschlaege` und `POST …/zuordnen`; #170/#171 folgen. #159 (gezielte Postfachsuche je Zahlung) überschneidet sich mit der Kandidatensuche hier.

### Varianten Suchweg

| | A: Programm sammelt, Claude urteilt | A+: wie A, zweite Runde mit Suchbegriffen von Claude | B: Claude mit eigenem Postfach-Werkzeug |
|---|---|---|---|
| Dateien | 4 | 4 | 5+, dazu Werkzeug-Server und Rechte |
| App-Code | ca. 250–275 Z. | ca. 330–350 Z. | ca. 200 Z. plus Konfiguration |
| Aufrufe je Lauf | ≤ max_je_lauf (20) | ≤ 40 | 20 × 5–15 Werkzeugrunden |
| Laufzeit | ca. 10–15 min | ca. 20–30 min | 40–90 min, schwankend |
| Messbarkeit | reproduzierbar | reproduzierbar | schwankt je Lauf |
| Risiko | niedrig | niedrig–mittel | hoch (Postfachzugriff fürs Modell, Prompt-Injektion) |

**Entscheidung (Tech Lead): A jetzt, A+ als eigener späterer Schritt, B verworfen.** Die geforderte Schwellenmessung braucht reproduzierbare Kandidaten, und „sicher“ führt später zu unumkehrbarem Ablegen; ein Modell mit freiem Postfachzugriff passt dazu nicht. Für den PO ist das Ergebnis gleich: Funde mit Begründung, ohne selbst zu suchen. Alternative, die kippen würde: Zeigt die Messung, dass A zu wenig findet, weil die Suchbegriffe fehlen, wird A+ vorgezogen; B erst mit neuer ADR zum Zugriff.

### Festlegungen für Schritt 1

- **Neues Modul `recherche.py`:** `abfragen(zahlung, gelernt)` (Namensvarianten aus Gegenpartei und Namensbrücke, Betrag in mehreren Schreibweisen, Rechnungsnummer aus dem Zweck, Zeitfenster um den Zahltag); `kandidaten(...)` aus Postfach, Archiv-Index ohne Zahlung, offenen Merklisten-Einträgen; `pruefe(zahlung, angaben)` → feste Prüfungen und Deckel; Aufruf über `relevanz.rufe`/`_umgebung`, Antwort-JSON `{kandidat, einschaetzung, begruendung, naechster_schritt}`; die genannte Kandidatennummer wird gegen die vorgelegte Menge geprüft.
- **Sicherheit = min(Modell-Einschätzung, Deckel der festen Prüfungen).** Startwerte: Betrag exakt 40 / umgerechnet (EZB, ADR-0021) 25, Aussteller passt (inkl. Namensbrücke) 20, Nummer im Zweck 15, Tagesabstand im Fenster 10; ohne Betragstreffer Deckel ≤ 39; zweiter Kandidat nahe am besten → Deckel ≤ 59. Werte werden in der Messung kalibriert. Das Modell kann nur senken, nie über die Regeln heben (Regeln vor Modell).
- **Stufen:** `schwelle_sicher`, `schwelle_mittel` in `[recherche]`, zunächst leer = nichts ist „sicher“, bis die Messung einen Wert ohne Fehlgriff zeigt.
- **Speicher:** eigene Tabelle `recherche` in `bewegungen.sqlite`, nur einfügen, angelegt in `recherche.py` (berührt `zuordnung.py` nicht, kein Konflikt mit #167). Felder: `finom_id, zeitpunkt, ausgang (fund|nicht_gefunden), quelle (postfach|archiv|merkliste), sha256, mail_id, teil_id, sicherheit, modell_wert, deckel, pruefungen (JSON), stufe, begruendung, naechster_schritt, kandidaten_hash, modell`. `zuordnung` bleibt einzige Wahrheit über Paare. Postfach-Funde kommen nicht in die Merkliste; zugeordnet werden sie später über `hole` + `nachreichen(ablegen=…)`.
- **Wiederholung:** `kandidaten_hash` je Zahlung; gleicher Hash wie zuletzt → nicht neu fragen. Fehler schreiben keine Zeile (nächster Lauf fragt erneut, wie ADR-0023). Keine Kandidaten → „nicht gefunden“ ohne Modellaufruf, nächster Schritt aus Regeln („beim Lieferanten anfordern“, bekannte Zahlungsdienste „Portal“); „vermutlich kein Beleg nötig“ nur als Hinweis, nie als Eintrag.
- **Menge:** offene Zahlungen ab Startdatum bis heute − `tage_nachlauf`, zunächst nur Ausgaben (Eingänge brauchen eigene Ausgangsrechnungen als Quelle, eigener Schritt), neueste zuerst, höchstens `max_je_lauf` (20), Zeitgrenze 120 s je Aufruf.
- **CLI/Config:** `belege recherche [--messen]`, Abschnitt `[recherche] aktiv=false, modell, zeitgrenze, max_je_lauf, tage_nachlauf, schwelle_sicher, schwelle_mittel`. Berichte und Protokoll nur Art und Zahl.
- **Messung `belege recherche --messen`** (ändert nichts, nur Server): Gruppe P = bestätigte Paare (Beleg wird für die Messung als „ohne Zahlung“ behandelt), getrennt nach Regel und `manuell`/`nachgereicht`; Gruppe G = Gegenprobe mit entferntem wahren Beleg (Prüfsumme und Mail aus allen Quellen), jeder Fund dort ist Fehlgriff. Ausgabe je Sicherheitsband richtig/falsch/nicht gefunden plus Regel-Spalte als Nulllinie. Schwelle „sicher“ = niedrigster Wert ohne Fehlgriff in P und G bei Mindestumfang.
- **Nicht in Schritt 1:** `zuordnung.py`, `dienst.py`, Web-App, `taeglicher-lauf.sh` (erst nach Messung, eigener kleiner Schritt), Ablehnen, Probezeit, Selbst-Ablegen.
- **Umfang:** `recherche.py` (neu, ca. 190 Z.), `eingang/gmail.py` (+30), `cli.py` (+45), `config.py` (+10) ≈ 275 Z. — knapp über der Grenze. Zuschnitt (Tech Lead): Liegt die Spec-Schätzung über 250 Z., wird die Messung als eigener Folgeschritt direkt danach abgetrennt; sie bleibt Pflicht vor jedem Einschalten.

### Epic-Zuschnitt (Folge-Issues, je ein Schritt)

1. (#173) Recherche, Speicher, Messung ohne Oberfläche, Schalter aus.
2. Funde im Kasten „Passt einer dieser Belege?“ (#167) mit Sicherheit, Begründung, Kennzeichnung „sicher“, Fundort; Zuordnen auch für Postfach-Funde. Hängt an #167.
3. Recherche im täglichen Lauf einschalten, sobald die Messung vorliegt (plus `docs/einrichtung.md`).
4. Zweite Suchrunde mit Suchbegriffen von Claude (A+), neu messen.
5. „Ablehnen“ je Vorschlag, Beginn der Probezeit (zwei Wochen, in Memory), schwache Funde als Hinweis.
6. Selbst-Ablegen sicherer Funde nach der Probezeit ohne Ablehnung (eigene ADR, berührt ADR-0008/0014).
7. Eingänge (Ausgangsrechnungen) und gemerkte Belegquelle (#158) als Suchbaustein; #159 schrumpft auf diesen Rest.

### Risiken

- Fehlgriff „sicher“ später unumkehrbar → Deckel statt Mittelwert, Schwelle nur ohne Fehlgriff, Mindestumfang.
- Verzerrte Messung: Regel-Paare sind leichter als der Rest → getrennt ausweisen; `manuell`-Paare sind das ehrliche Maß.
- Datenschutz: Mailtexte an Claude (Abo, wie ADR-0023), gekürzt; Ausgaben nur Zahlen; keine echten Daten in Tests, Doku, Issues.
- Laufzeit/Kontingent: Obergrenze je Lauf, Hash-Marke, Gmail-Abfragen ohne Modell.
- Prompt-Injektion aus Mails: nur Read, Wegwerf-Ordner, JSON-Antwort, Kandidatennummer gegen vorgelegte Menge geprüft.
- Konflikte mit #167/#168/#169/#165/#155: Schritt 1 bleibt außerhalb von `zuordnung.py`, `dienst.py`, Web-App; vor Spec Hauptstand holen.

### Neue ADR

Mit Schritt 1: „Belegrecherche durch Claude: Programm sammelt, Claude urteilt; Sicherheit = Minimum aus Modell und Deckel; Funde nur Vorschläge; Schwellen gemessen, Schalter aus.“ Selbst-Ablegen (Schritt 6) bekommt eine eigene ADR.
