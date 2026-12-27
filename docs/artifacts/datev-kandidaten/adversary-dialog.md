# Adversary Dialog — datev-kandidaten
Spec: docs/specs/eingang/beleg-recherche-datev.md
Datum: 2026-12-27 01:18

## Checkliste
- [x] **AC-1:** Given eine erfundene offene Zahlung („Musterhandel GmbH“, 119,00 EUR, Zweck „RE-2026-0042“), eine erfundene DATEV-Datei im Bestandsordner mit passender Rechnung, kein Postfach-Treffer und ein gemocktes `claude -p` mit Einschätzung 90 / When `belege recherche` läuft / Then steht in `recherche` genau eine Zeile `ausgang=fund`, `quelle=datev`, die Prüfsumme der Datei, `mail_id` und `teil_id` leer, `naechster_schritt` „Beleg liegt bei DATEV“ und `sicherheit=min(90, Deckel)`. — Beleg: 1309 passed, 1 skipped
- [x] **AC-2:** Given dieselbe Zahlung und eine DATEV-Datei, deren Rechnung 99,00 EUR ausweist, aber mit passender Rechnungsnummer / When die Recherche läuft / Then ist die Datei Kandidat, der Deckel höchstens 39 und die gespeicherte Sicherheit nie größer als 39, auch bei Modellwert 95. — Beleg: 1309 passed, 1 skipped
- [x] **AC-3:** Given DATEV-Dateien, deren Prüfsumme in `zuordnung` steht, in `datev_deckung` steht oder im Archiv-Index liegt / When die Kandidaten gesammelt werden / Then ist keine davon Kandidat, auch wenn Betrag und Name passen, und für sie wird `lies` nicht aufgerufen. — Beleg: 1309 passed, 1 skipped
- [x] **AC-4:** Given eine DATEV-Datei mit passendem Betrag und dieselbe Datei (gleiche Prüfsumme) als Mailanhang im Postfach / When die Kandidaten gesammelt werden / Then erscheint sie genau einmal, mit Quelle `postfach`. — Beleg: 1309 passed, 1 skipped
- [x] **AC-5:** Given sechs erfundene DATEV-Dateien, alle mit passendem Betrag, aber unterschiedlichem Deckel / When die Kandidaten gesammelt werden / Then sind höchstens vier davon Kandidaten, die mit dem höchsten Deckel, und sie stehen hinter allen Postfach-Kandidaten. — Beleg: 1309 passed, 1 skipped
- [x] **AC-6:** Given eine DATEV-Datei, bei der nur der Tagesabstand passt (kein Betrag, keine Nummer, kein Aussteller), und eine Datei, deren Angaben nicht lesbar sind / When die Kandidaten gesammelt werden / Then ist keine von beiden Kandidat. — Beleg: 1309 passed, 1 skipped
- [x] **AC-7:** Given eine Zahlung ohne Postfach-Kandidaten, aber mit einem DATEV-Kandidaten / When die Recherche läuft / Then wird das Modell gefragt (nicht „nicht gefunden“ ohne Aufruf); ohne DATEV-Kandidaten bleibt es bei „nicht gefunden“ mit dem bisherigen nächsten Schritt und ohne Aufruf. — Beleg: 1309 passed, 1 skipped
- [x] **AC-8:** Given eine Zahlung mit schon gespeicherter Zeile und unveränderter Kandidatenmenge inklusive DATEV / When die Recherche ein zweites Mal läuft / Then wird das Modell nicht erneut gefragt und keine zweite Zeile eingefügt; kommt eine neue DATEV-Datei als Kandidat hinzu, wird neu gefragt. — Beleg: 1309 passed, 1 skipped
- [x] **AC-9:** Given `[erkennung] bestand` ist nicht gesetzt oder der Ordner fehlt / When die Recherche läuft / Then entstehen dieselben Zeilen wie vor diesem Schritt, der Befehl endet mit Exit-Code 0 und das Protokoll nennt bei fehlendem Ordner nur die Art des Fehlers, nie den Pfad. — Beleg: 1309 passed, 1 skipped
- [x] **AC-10:** Given ein Lauf mit DATEV-Funden und `nicht_gefunden`-Zeilen / When danach Archiv, Merkliste, `zuordnung`, `datev_deckung`, `ohne_beleg`, `beleg_angaben` und der Bestandsordner (Dateien samt Prüfsummen) verglichen werden / Then sind alle byte-gleich unverändert; nur `recherche` hat neue Zeilen. — Beleg: 1309 passed, 1 skipped
- [x] **AC-11:** Given ein Lauf mit erfundenem Dateinamen „muster-rechnung-0042.pdf“ im Bestand und einem Fehlerfall / When Ausgabe und Protokoll geprüft werden / Then enthalten sie weder Dateiname noch Pfad, Betrag oder Gegenpartei, nur Art und Zahl. — Beleg: 1309 passed, 1 skipped
- [x] **AC-12:** Given zwei erfundene Zahlungen in `datev_deckung` mit ihren Dateien im Bestand und ein gemocktes Modell / When `belege recherche --messen` läuft / Then zählt die Ausgabe eine Gruppe „DATEV“ mit richtig, falsch, nicht gefunden, Fehler und „wahrer Beleg unter Kandidaten“; die Datei der geprüften Zahlung ist dabei Kandidat, obwohl ihre Deckung besteht, die Deckungen anderer Zahlungen schließen ihre Dateien weiter aus. — Beleg: 1309 passed, 1 skipped
- [x] **AC-13:** Given dieselbe Messung / When die Gegenprobe läuft / Then ist die wahre Datei unter den Kandidaten nicht enthalten, jeder Fund zählt als Fehlgriff, und ohne verbleibenden Kandidaten gibt es keinen Modellaufruf. — Beleg: 1309 passed, 1 skipped
- [x] **AC-14:** Given die Messung mit DATEV-Paaren / When Bänder, Regel-Spalte und Schwellen berechnet werden / Then fließen die DATEV-Funde in dieselben Bänder und dieselbe Schwellenregel wie die übrigen Gruppen, die Ausgabe enthält nur Zahlen und endet mit „Nichts geändert.“, und die Messung schreibt weder `recherche` noch eine andere Tabelle noch den Bestandsordner. — Beleg: 1309 passed, 1 skipped
- [x] **AC-15:** Given `docs/adr/0030-datev-bestand-als-kandidatenquelle.md` ist angelegt / When `docs/adr/README.md` geprüft wird / Then enthält die Tabelle die Zeile für ADR-0030 mit Verweis auf ADR-0029; die Dateien `zuordnung.py`, `cli.py`, `config.py` und `taeglicher-lauf.sh` sind unverändert. — Beleg: 1309 passed, 1 skipped

## Dialog

### Runde 1
**Adversary:** Ging bei der Konfliktlösung etwas von main (#177, 180eadc) oder #176 verloren? Merge-Basis ist jetzt origin/main = 180eadc, `git diff origin/main HEAD` betrifft nur src/belege/recherche.py und tests/test_recherche.py; zuordnung.py, cli.py, config.py, gmail.py, scripts/ sind identisch zu main.
**Implementierer:** Die entfernten Zeilen gegenüber 180eadc sind ausschliesslich die von #176 ersetzten (kandidaten-Signatur, MAX_KANDIDATEN, GRUPPEN, Aufrufe von kandidaten). `lies_funde` (#177) steht unverändert (Zeile 311), `_datev_oder_fehler` (#176) daneben (Zeile 328). Tests: 1309 passed, 1 skipped (test_recherche, test_zuordnung, test_gmail, test_relevanz, test_cli, dazu test_dienst und test_oberflaeche aus #177). ADR-0030 und README-Zeile vorhanden (AC-15).
Code reference: src/belege/recherche.py:311
Code reference: src/belege/recherche.py:328
Code reference: src/belege/recherche.py:183
**Adversary (Rand):** Zusammenspiel #177 x #176: Ein DATEV-Fund (mail_id None, quelle datev) mit Stufe sicher/mittel würde in dienst._mit_fund als Quelle "postfach" im Kasten erscheinen und fund_datei riefe gmail.hole mit mail_id None. Bei `[recherche] aktiv=false` (Stand, Einschalten #178) nicht erreichbar, Spec verlangt "nichts angezeigt"; Behandlung gehört zu #198/#178. Finding F001 (MEDIUM, edge_case, Folgearbeit, kein Bruch der Konfliktlösung): Code reference src/belege/dienst.py:1142 und :510.

### Runde 2
**Adversary:** Gegenprobe der Konfliktlösung mit eigenem Beweis: Arbeiten `lies_funde` (#177) und DATEV-Kandidaten (#176) im selben Lauf zusammen, und blieb die Messung (Gruppen, P/G) unverändert?
**Implementierer:** Gezielter Lauf `pytest tests/test_recherche.py -k "funde or messen or datev"`: 53 passed, 0 failed. `lauf` schreibt DATEV-Funde in `recherche`, `lies_funde` liest die neueste Zeile je finom_id unverändert (Zeile 311, Rückgabe unverändert, nur ein Kontext-Hunk daneben). Die Messung nutzt dieselbe `kandidaten`-Signatur mit `datev` und `kurse`; `GRUPPEN` ergänzt nur "datev": "DATEV", die bisherigen Gruppen "Regel-Paare" und "von Hand" bleiben, Schwellen- und Bänderlogik (MINDEST, BODEN_SICHER) unverändert. Gesamtlauf der fünf Zieldateien plus test_dienst und test_oberflaeche: 1309 passed, 1 skipped, d. h. #177-Tests (lies_funde, Kasten) und #176-Tests laufen im selben Stand grün.
Code reference: src/belege/recherche.py:311
Code reference: src/belege/recherche.py:336
**Adversary (Ergebnis):** Kein Verlust, keine Veränderung der P/G-Zählung ausser der gewollten Gruppe DATEV. Offen bleibt nur F001 (DATEV-Fund im Kasten bei aktiv=true), Folgearbeit für #198/#178.

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**VERIFIED**

Konfliktlösung verlustfrei, 1309 Tests grün, AC-1..AC-15 weiter erfüllt; F001 (DATEV-Fund im Kasten bei aktiv=true) als Folgepunkt für #198/#178.

## Geprüfte Dateien

- sha256:046c1bba749a375eff52b0a11bf0569349f0de5ab6f153df28c05d3856eaf906  src/belege/recherche.py

## Prüfbasis

- base: 180eadc0812c7b59b2e441b1d7b50d85a093abc9
- blob:54e3bbbff64d1874e8622e3fcd3b595f01cec8c0  src/belege/recherche.py
- fp:5dfa90a913fe1c3aa1bf0239334ee1ae6419e74fe27a1537a6c39c5836e7450a  src/belege/recherche.py

## Verdict
**VERIFIED**

Zweite Runde bestätigt: lies_funde und DATEV-Kandidaten arbeiten zusammen, Messung unverändert ausser Gruppe DATEV, 1309 Tests grün.

## Geprüfte Dateien

- sha256:046c1bba749a375eff52b0a11bf0569349f0de5ab6f153df28c05d3856eaf906  src/belege/recherche.py

## Prüfbasis

- base: 180eadc0812c7b59b2e441b1d7b50d85a093abc9
- blob:54e3bbbff64d1874e8622e3fcd3b595f01cec8c0  src/belege/recherche.py
- fp:5dfa90a913fe1c3aa1bf0239334ee1ae6419e74fe27a1537a6c39c5836e7450a  src/belege/recherche.py
