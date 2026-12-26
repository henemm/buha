# Adversary Dialog — recherche-funde-kasten
Spec: docs/specs/fast/recherche-funde-kasten.md
Datum: 2026-12-26 23:42

## Checkliste
- [x] **AC-1:** Given eine erfundene `recherche`-Tabelle mit mehreren Zeilen je Zahlung / When `recherche.lies_funde` liest / Then liefert sie je Zahlung nur die neueste Zeile, bei fehlender Tabelle oder unlesbarer Datenbank ein leeres Ergebnis, und schreibt nichts. — Beleg: 2555 passed, 3 skipped
- [x] **AC-2:** Given Zeilen mit `sicher`, `mittel` und `schwach` und `[recherche] aktiv = false` / When `GET /api/aufgaben` / Then tragen die Zahlungen keine Angaben der Recherche; mit `aktiv = true` erscheinen sie. — Beleg: 2555 passed, 3 skipped
- [x] **AC-3:** Given ein sicherer Fund auf einen offenen Anhang der Merkliste und zwei Regel-Vorschläge / When `GET /api/aufgaben` / Then steht der Fund als erster Vorschlag, trägt `recherche` mit Stufe, Sicherheit und Begründung, und der Beleg steht nicht doppelt (ist er auch Regel-Vorschlag, trägt dessen Zeile die Angaben). — Beleg: 2555 passed, 3 skipped
- [x] **AC-4:** Given ein mittlerer reiner Postfach-Fund (Prüfsumme nirgends sonst bekannt) / When `GET /api/aufgaben` / Then gibt es dazu eine Zeile mit Quelle `postfach`, Sicherheit und Begründung, nach den Regel-Vorschlägen. — Beleg: 2555 passed, 3 skipped
- [x] **AC-5:** Given ein schwacher Fund mit nächstem Schritt „Rechnung über den Link abrufen“ und eine zweite Zahlung mit `nicht_gefunden` und „beim Lieferanten anfordern“ / When `GET /api/aufgaben` / Then entsteht für beide kein Vorschlag, sondern ein Hinweis mit Stufe, Sicherheit (beim Fund), Begründung und nächstem Schritt. — Beleg: 2555 passed, 3 skipped
- [x] **AC-6:** Given ein Fund, dessen Datei inzwischen zugeordnet oder in der Merkliste weggelassen ist / When `GET /api/aufgaben` / Then fehlt der Fund (kein Vorschlag, kein Hinweis auf ihn). — Beleg: 2555 passed, 3 skipped
- [x] **AC-7:** Given ein mittlerer Postfach-Fund und ein `FakeGmail` mit der Mail / When `GET …/fund/{sha256}/datei` / Then kommt die Datei unverändert, es wird nichts archiviert; für eine fremde Prüfsumme, einen schwachen Fund oder eine nicht offene Zahlung: 404. — Beleg: 2555 passed, 3 skipped
- [x] **AC-8:** Given derselbe Fund / When `POST …/zuordnen` mit seiner Prüfsumme / Then liegt die Datei unverändert im Archiv, `zuordnung` hat genau eine neue Zeile mit Regel `manuell`, die Merkliste ist unverändert, die Zahlung ist nicht mehr offen. — Beleg: 2555 passed, 3 skipped
- [x] **AC-9:** Given ein Zuordnen für eine Prüfsumme, die kein Fund dieser Zahlung ist, für einen schwachen Fund, für eine Mail, die im Postfach nicht mehr liegt, und bei Gmail-Fehler / When `POST …/zuordnen` / Then 404, 404, 410 `weg` bzw. 503 `postfach`, und weder Archiv noch `zuordnung` ändern sich. — Beleg: 2555 passed, 3 skipped
- [x] **AC-10:** Given die Web-App (Desktop) mit erfundenen Daten und je einem sicheren, mittleren und schwachen Fund auf drei Zahlungen / When die Zahlungen nacheinander gewählt werden / Then zeigt der Kasten beim sicheren Fund die Marke „Sicher“ ganz oben, beim mittleren Sicherheit und Begründung, beim schwachen nur den Hinweis mit „Nächster Schritt: …“ ohne „Zuordnen“; ohne Funde sieht der Kasten aus wie bisher. — Beleg: 2555 passed, 3 skipped
- [x] **AC-11:** Given der sichere Fund eines reinen Postfach-Funds in der Web-App / When „Zuordnen“ geklickt wird / Then verschwindet die Zahlung, die Leiste zeigt „Beleg zugeordnet: {name}“, und das Archiv enthält die Datei. — Beleg: 2555 passed, 3 skipped
- [x] **AC-12:** Given die Texte der Recherche im Kasten / When der Katalog `texte_de.TEXTE` geprüft wird / Then stehen alle neuen Texte darin, und kein Text der Oberfläche enthält ein Git-, Test- oder Werkzeugwort. — Beleg: 2555 passed, 3 skipped

## Dialog

### Runde 1
**Adversary:** Beweis für AC-1..AC-9 und Randfälle: fremde/ältere Prüfsumme, aktiv=false, Doppelklick, Archivfehler, kaputte Tabelle.
**Implementierer:** Gesamtlauf qa_gate: 2555 passed, 3 skipped. Eigene Angriffe (Kopie der Tests im Scratchpad, 5 Proben, alle grün): (a) ältere Zeile mit anderer Prüfsumme: POST zuordnen und GET fund/datei je 404, nichts geschrieben; (b) aktiv=false: POST und GET 404, zuordnung leer; (c) Doppelklick: zweites POST 404 (Zahlung nicht mehr offen), derselbe Fund auf zweiter Zahlung 404 oder 409, genau eine Zeile; (d) vorlage.nimm_fund wirft OSError: 503 archiv, Archiv, Merkliste und zuordnung unverändert; (e) Tabelle `recherche` ohne Spalte stufe: GET /api/aufgaben 200.
Code reference: src/belege/dienst.py:1058
Code reference: src/belege/recherche.py:219
AC-1: lies_funde öffnet mode=ro, fängt sqlite3.Error, ORDER BY rowid, spätere Zeile überschreibt im dict (neueste); Test test_177_ac1_*.
AC-2/AC-6: _funde prüft k.recherche_aktiv und filtert Merkliste-WEGLASSEN und zuordnung.sha256 (dienst.py:480).
AC-3/4/5: _mit_fund (dienst.py:487): sicher an Position 0, mittel angehängt, schwach/nicht_gefunden nur hinweis; Dedupe über sha256 in vorschlaege/kandidaten.
AC-7/8/9: _fund_von verlangt neueste Zeile, ausgang fund, Stufe sicher/mittel, gleiche Prüfsumme; ablegen läuft in nachreichen-Transaktion mit ROLLBACK bei Fehler (zuordnung.py:724).

### Runde 2
**Adversary:** Zweite Runde: Gibt es einen zweiten Schreibweg, wird die Stufe in der Oberfläche neu berechnet, ändert die Anzeige etwas, wird etwas vorgewählt? Und Regression: Zuordnen eines archivierten Belegs ohne Fund?
**Implementierer:** Es gibt nur POST zuordnen (Regel manuell), GET fund/datei archiviert nichts (nur _hole, dienst.py:530). app.js rechnet keine Stufe, nutzt r.stufe aus dem Dienst (app.js:596), Hinweis ohne Knopf (app.js:581). Die Tabelle recherche wird nur über lies_funde lesend (mode=ro) berührt; kein INSERT in src-Diff. Bestehender Pfad (offener Anhang, Archivbeleg) bleibt: _fund_von wird nur bei name is None erreicht (dienst.py:1061), sonst unverändert 404 bei DATEV-gedeckt. UI-Tests AC-10/11/12 im Gesamtlauf grün (Playwright). Restrisiko niedrig: Archiv-Schreiben und COMMIT sind nicht atomar (Datei kann ohne Zeile im Archiv bleiben), identisch zum bestehenden Anhang-Weg und im append-only Archiv unschädlich.
Code reference: src/belege/web/app.js:596
Code reference: src/belege/texte_de.py:217

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

Kein neues Feld mit Produktions-Schreibstelle: `zuordnung` wird nur über bestehendes nachreichen(regel="manuell") geschrieben (Bedingung davor: offene Zahlung, Fund der neuesten Zeile, Stufe sicher/mittel; Test für diesen Weg: test_177_ac8_postfach_fund_zuordnen_unveraendert_ins_archiv_eine_zeile_manuell). Tabelle recherche wird nur gelesen.

## Verdict
**VERIFIED**

Alle 12 ACs und die Unveränderlichkeitsregeln belegt; Gesamtlauf 2555 passed, 3 skipped; fünf eigene Angriffe gehalten. Hinweis (LOW, kein Bruch): kein fester Test für Archivfehler (503 archiv) im Repo, Verhalten von mir per Probe bestätigt.

## Geprüfte Dateien

- sha256:4562d267a6e2e782e7d320edccecacd73b94255aead13042d3938aa07c0a4f8a  src/belege/dienst.py
- sha256:5af4e552f10468e247359c557274a350fc447a8cf5b6391e9c724cd13765baaf  src/belege/recherche.py
- sha256:8aa752e2ade7c7e143f0ee7152100fd7b4bbc7fdd4c4469be764bc1623431f46  src/belege/texte_de.py
- sha256:1e455d0f5afb66b7c6a3485dd1b3456d17f14400f10b747ae983fe0ac18c1dfa  src/belege/web/app.js

## Prüfbasis

- base: fff48ac714e4483647e4fecd0ec0a0d9282748e0
- blob:71d00034aecbdd62819677fb6c2c8a102856a4ed  src/belege/dienst.py
- blob:817ce386ca7ec1f7f56dbbfa46af17614bebb325  src/belege/recherche.py
- blob:31908615864bd2ee24de38b4c20321dedb4b7e31  src/belege/texte_de.py
- blob:93b88b98efaafa1d82657714d2af728b629f3fd9  src/belege/web/app.js
- fp:0f55164670da794c6f542fe8ba316a9a196092c7a03793f553db1f696f8e8988  src/belege/dienst.py
- fp:f70a270b1b34b37fe5b090b3082891904e87264747eae420c9fffec171c9c05f  src/belege/recherche.py
- fp:a505aa5c198883585e1efccfe7a83b0cb8c10a4c896eeada588abb12d7eed5e2  src/belege/texte_de.py
- fp:1c60f2a925a150b096c29630518dd4a70f0eb1d6ef115d40cee8a5a52d834bfd  src/belege/web/app.js
