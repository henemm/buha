# Adversary Dialog — datev-kandidaten
Spec: docs/specs/eingang/beleg-recherche-datev.md
Datum: 2026-12-27 01:06

## Checkliste
- [x] **AC-1:** Given eine erfundene offene Zahlung („Musterhandel GmbH“, 119,00 EUR, Zweck „RE-2026-0042“), eine erfundene DATEV-Datei im Bestandsordner mit passender Rechnung, kein Postfach-Treffer und ein gemocktes `claude -p` mit Einschätzung 90 / When `belege recherche` läuft / Then steht in `recherche` genau eine Zeile `ausgang=fund`, `quelle=datev`, die Prüfsumme der Datei, `mail_id` und `teil_id` leer, `naechster_schritt` „Beleg liegt bei DATEV“ und `sicherheit=min(90, Deckel)`. — Beleg: Code reference: src/belege/recherche.py
- [x] **AC-2:** Given dieselbe Zahlung und eine DATEV-Datei, deren Rechnung 99,00 EUR ausweist, aber mit passender Rechnungsnummer / When die Recherche läuft / Then ist die Datei Kandidat, der Deckel höchstens 39 und die gespeicherte Sicherheit nie größer als 39, auch bei Modellwert 95. — Beleg: Code reference: src/belege/recherche.py
- [x] **AC-3:** Given DATEV-Dateien, deren Prüfsumme in `zuordnung` steht, in `datev_deckung` steht oder im Archiv-Index liegt / When die Kandidaten gesammelt werden / Then ist keine davon Kandidat, auch wenn Betrag und Name passen, und für sie wird `lies` nicht aufgerufen. — Beleg: Code reference: src/belege/recherche.py
- [x] **AC-4:** Given eine DATEV-Datei mit passendem Betrag und dieselbe Datei (gleiche Prüfsumme) als Mailanhang im Postfach / When die Kandidaten gesammelt werden / Then erscheint sie genau einmal, mit Quelle `postfach`. — Beleg: Code reference: src/belege/recherche.py
- [x] **AC-5:** Given sechs erfundene DATEV-Dateien, alle mit passendem Betrag, aber unterschiedlichem Deckel / When die Kandidaten gesammelt werden / Then sind höchstens vier davon Kandidaten, die mit dem höchsten Deckel, und sie stehen hinter allen Postfach-Kandidaten. — Beleg: Code reference: src/belege/recherche.py
- [x] **AC-6:** Given eine DATEV-Datei, bei der nur der Tagesabstand passt (kein Betrag, keine Nummer, kein Aussteller), und eine Datei, deren Angaben nicht lesbar sind / When die Kandidaten gesammelt werden / Then ist keine von beiden Kandidat. — Beleg: Code reference: src/belege/recherche.py
- [x] **AC-7:** Given eine Zahlung ohne Postfach-Kandidaten, aber mit einem DATEV-Kandidaten / When die Recherche läuft / Then wird das Modell gefragt (nicht „nicht gefunden“ ohne Aufruf); ohne DATEV-Kandidaten bleibt es bei „nicht gefunden“ mit dem bisherigen nächsten Schritt und ohne Aufruf. — Beleg: Code reference: src/belege/recherche.py
- [x] **AC-8:** Given eine Zahlung mit schon gespeicherter Zeile und unveränderter Kandidatenmenge inklusive DATEV / When die Recherche ein zweites Mal läuft / Then wird das Modell nicht erneut gefragt und keine zweite Zeile eingefügt; kommt eine neue DATEV-Datei als Kandidat hinzu, wird neu gefragt. — Beleg: Code reference: src/belege/recherche.py
- [x] **AC-9:** Given `[erkennung] bestand` ist nicht gesetzt oder der Ordner fehlt / When die Recherche läuft / Then entstehen dieselben Zeilen wie vor diesem Schritt, der Befehl endet mit Exit-Code 0 und das Protokoll nennt bei fehlendem Ordner nur die Art des Fehlers, nie den Pfad. — Beleg: Code reference: src/belege/recherche.py
- [x] **AC-10:** Given ein Lauf mit DATEV-Funden und `nicht_gefunden`-Zeilen / When danach Archiv, Merkliste, `zuordnung`, `datev_deckung`, `ohne_beleg`, `beleg_angaben` und der Bestandsordner (Dateien samt Prüfsummen) verglichen werden / Then sind alle byte-gleich unverändert; nur `recherche` hat neue Zeilen. — Beleg: Code reference: src/belege/recherche.py
- [x] **AC-11:** Given ein Lauf mit erfundenem Dateinamen „muster-rechnung-0042.pdf“ im Bestand und einem Fehlerfall / When Ausgabe und Protokoll geprüft werden / Then enthalten sie weder Dateiname noch Pfad, Betrag oder Gegenpartei, nur Art und Zahl. — Beleg: Code reference: src/belege/recherche.py
- [x] **AC-12:** Given zwei erfundene Zahlungen in `datev_deckung` mit ihren Dateien im Bestand und ein gemocktes Modell / When `belege recherche --messen` läuft / Then zählt die Ausgabe eine Gruppe „DATEV“ mit richtig, falsch, nicht gefunden, Fehler und „wahrer Beleg unter Kandidaten“; die Datei der geprüften Zahlung ist dabei Kandidat, obwohl ihre Deckung besteht, die Deckungen anderer Zahlungen schließen ihre Dateien weiter aus. — Beleg: Code reference: src/belege/recherche.py
- [x] **AC-13:** Given dieselbe Messung / When die Gegenprobe läuft / Then ist die wahre Datei unter den Kandidaten nicht enthalten, jeder Fund zählt als Fehlgriff, und ohne verbleibenden Kandidaten gibt es keinen Modellaufruf. — Beleg: Code reference: src/belege/recherche.py
- [x] **AC-14:** Given die Messung mit DATEV-Paaren / When Bänder, Regel-Spalte und Schwellen berechnet werden / Then fließen die DATEV-Funde in dieselben Bänder und dieselbe Schwellenregel wie die übrigen Gruppen, die Ausgabe enthält nur Zahlen und endet mit „Nichts geändert.“, und die Messung schreibt weder `recherche` noch eine andere Tabelle noch den Bestandsordner. — Beleg: Code reference: src/belege/recherche.py
- [x] **AC-15:** Given `docs/adr/0030-datev-bestand-als-kandidatenquelle.md` ist angelegt / When `docs/adr/README.md` geprüft wird / Then enthält die Tabelle die Zeile für ADR-0030 mit Verweis auf ADR-0029; die Dateien `zuordnung.py`, `cli.py`, `config.py` und `taeglicher-lauf.sh` sind unverändert. — Beleg: Code reference: src/belege/recherche.py

## Dialog

### Runde 1
**Adversary:** Beweis fuer AC-1..AC-11 (Lauf). Suite lief: test_recherche/zuordnung/gmail/relevanz/cli = 330 passed, 0 failed (PYTHONPATH=src, Haupt-.venv). Ich pruefe den Code selbst.
**Implementierer:** AC-1/2: _frage setzt quelle=datev, mail_id/teil_id per `or None` leer, naechster_schritt=DATEV per Regel, sicherheit=min(modell,deckel); Kandidat nur bei Treffer in DATEV_TREFFER (Tagesabstand allein nicht, AC-6; unlesbar -> Angaben() -> kein Treffer).
Code reference: src/belege/recherche.py:292
**Adversary:** AC-3: wird lies vorher uebersprungen? Ja: datev_bestand prueft `sha in gesehen` (zuordnung, datev_deckung, Archiv-Index, Duplikate) vor `lies`; Test ac3 mit monkeypatch. AC-4/5: _datev_kandidaten bekommt `ohne` = sha der Postfach/Merkliste-Kandidaten, sortiert nach Deckel, [:MAX_DATEV=4], angehaengt hinter ks[:12]. AC-7/8: Kandidatenliste nicht leer -> Modell; kandidaten_hash unveraendert `quelle:sha`, ohne DATEV gleich; Test ac8_..._hash_wie_vorher. AC-9: _datev_oder_fehler faengt OSError, loggt nur type(ex).__name__, lauf zaehlt b.fehler+1 und macht mit datev=[] weiter; leeres k.bestand -> []. AC-10: DB nur mit mode=ro, Bestand nur read_bytes; nur INSERT in recherche. AC-11: Protokoll nur Art; Dateiname nur im Modellaufruf wie bei Mailanhaengen.
Code reference: src/belege/recherche.py:152
Code reference: src/belege/recherche.py:176
Code reference: src/belege/recherche.py:312

### Runde 2
**Adversary:** Gezielte Angriffe auf AC-12/13/14. (a) Bleibt die Deckung der geprueften Zahlung wirklich nur fuer sie frei? messen: datev_bestand(k, frei={alle gedeckten sha}) liest alle, danach `frei = [d for d in datev if d.sha256 == sha or d.sha256 not in gedeckt]`: eigene Datei bleibt, Dateien anderer Deckungen fallen weg; zuordnung bleibt in _vergeben immer ausgeschlossen. (b) Gegenprobe: `rest = [x for x in ks if x.sha256 != sha and not (mail gleich)]` filtert nach Pruefsumme ueber ALLE Kandidaten, also auch den Postfach-Treffer mit gleicher Datei (AC-13); leeres rest -> _miss ohne Aufruf (Test ac13_..._kein_aufruf_ohne_rest, ..._schliesst_gleiche_datei_aus_dem_postfach_aus). (c) Gruppe: GRUPPEN['datev']='DATEV', bericht listet Gruppe, Funde laufen ueber _miss in dieselben Baender/Schwellen; messen schreibt nichts (nur ro-Verbindungen, Test ac14_cli).
**Implementierer:** Belege siehe Tests ac12/ac13/ac14 (alle gruen) und Code.
Code reference: src/belege/recherche.py:449
**Adversary:** Auslegung Regel-Paare/von Hand bekommen DATEV-Kandidaten: Spec-Umsetzung laesst `kandidaten(...)` generell um DATEV erweitern ('Kandidaten je Zahlung') und verlangt gleiche Baender fuer 'Gesamtmenge P und G'; Messung soll den Betrieb abbilden, im Betrieb sehen alle Zahlungen DATEV. Widerspruch zur Spec: nein; nur nicht ausdruecklich -> LOW Spec-Klarstellung. Ausserdem Befund: tests/__pycache__/*.pyc (3 Binaerdateien, ca. 440 KB) sind in Commit 9620e5d eingecheckt, nicht per .gitignore ignoriert; nicht spec-relevant. Stilfehler `db =sqlite3.connect` (recherche.py, lauf). AC-15: ADR-0030 + README-Zeile mit Verweis ADR-0029 vorhanden; git diff b01ca52..HEAD zeigt aus src/scripts nur recherche.py geaendert, zuordnung/cli/config/gmail/taeglicher-lauf.sh unveraendert.
**Implementierer:** keine weiteren Belege noetig.
Code reference: docs/adr/README.md:1
Code reference: src/belege/recherche.py:333

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**VERIFIED**

330 Tests gruen, AC-1..AC-15 belegt; nur LOW-Befunde (pycache eingecheckt, Stil, Spec-Klarstellung Messgruppen).

## Geprüfte Dateien

- sha256:29d4824e518f1aef05cb82b1d902e330b6e4afd15eb476e6bcbccf4599e4fb10  docs/adr/README.md
- sha256:44341f717a0b39ae8519db7a6b4bf3a1c0b6aa655935a3d4fd1b8bba18db13c0  src/belege/recherche.py

## Prüfbasis

- base: b01ca5235643721427541f0489c72e98cb7543a5
- blob:f40c36000c119983b786ab85fa302a80c1bc32eb  docs/adr/README.md
- blob:4315b9ac814a8322a061bc14d435e49ba87a461d  src/belege/recherche.py
- fp:3d3ec42068d13921017218adc6582319c2beeabeadcf97c6879275c612f67799  docs/adr/README.md
- fp:5dfa90a913fe1c3aa1bf0239334ee1ae6419e74fe27a1537a6c39c5836e7450a  src/belege/recherche.py
