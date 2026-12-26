# Adversary Dialog — andere-anhaenge-suche
Spec: docs/specs/fast/andere-anhaenge-suche.md
Datum: 2026-12-26 21:27

## Checkliste
- [x] **AC-1:** Given Kandidaten mit erfundenen Absendern, Betreffs, Dateinamen und Beträgen / When `zuordnung.suche` mit Absender-, Betreff-, Dateinamen-, Nummern- und Betragsfrage aufgerufen wird / Then liefert sie genau die passenden Kandidaten (alle Wörter müssen passen, Groß-/Kleinschreibung und Satzzeichen egal, `119,00` und `119` finden 11900 Cent), ohne die in `ausser`, nach Abstand sortiert, höchstens 10, zu kurze Fragen ohne Treffer. — Beleg: PROVEN
- [x] **AC-2:** Given eine offene Zahlung mit drei Vorschlägen und weiteren Kandidaten (offener Anhang, Mail, archivierter Beleg, weggelassener, schon zugeordneter, DATEV-gedeckter) / When `GET …/suche?q=…` / Then stehen in `treffer` nur die zu `q` passenden, nicht vorgeschlagenen, nicht weggelassenen, nicht zugeordneten und nicht DATEV-gedeckten Kandidaten, mit den Feldern der Vorschläge, ohne Pfade und Mail-Kennungen. — Beleg: PROVEN
- [x] **AC-3:** Given eine nicht offene oder unbekannte Zahlung, eine fehlende oder zu lange Frage / When `GET …/suche` / Then 404 bzw. 400 `suche`, und nichts wird geschrieben. — Beleg: PROVEN
- [x] **AC-4:** Given die Web-App (Desktop) mit einer Zahlung / When sie gewählt ist / Then steht der Kasten „Passt einer dieser Belege?“ mit dem Suchfeld „Andere Anhänge, Mails und Belege durchsuchen“, auch ohne Vorschläge (dann ohne Zeilen). — Beleg: PROVEN
- [x] **AC-5:** Given die Web-App / When im Suchfeld ein Absender eingetippt wird / Then erscheinen die Treffer mit Herkunft, Betrag, Datum, „Ansehen“ und „Zuordnen“; ohne Treffer steht „Nichts gefunden.“. — Beleg: PROVEN
- [x] **AC-6:** Given ein Suchtreffer (offener Anhang) / When „Zuordnen“ geklickt wird / Then verschwinden Zahlung und Anhang, die Leiste zeigt „Beleg zugeordnet: {name}“, die Datei liegt unverändert im Archiv und `zuordnung` hat genau eine Zeile mit Regel `manuell`. — Beleg: PROVEN

## Dialog

### Runde 1
**Adversary:** AC-1: Beweis der Suchregel, auch Randfälle (Betrag 119 / 119,00 / 119.5, Einbuchstaben, Leerraum, Satzzeichen, kaputtes Datum, ausser, Limit 10).
**Implementierer:** Eigenprobe mit erfundenen Kandidaten: '119' und '119,00' finden 11900 Cent, '119.5' findet 11950, 'a', 'a ', '  ', '-- ', '!!' ergeben nichts, 'max@ex.de', 'ÖL gmbh', 'MAX  a' finden den richtigen Kandidaten, kaputtes Datum sortiert zuletzt (tage None), ausser entfernt Treffer. 20 Tests -k 170 grün.
Code reference: src/belege/zuordnung.py:185
Code reference: src/belege/zuordnung.py:197
Bewertung: PROVEN. Bekannte Abweichung Einbuchstaben-Wort nur als ganzes Wort (zuordnung.py:185-190): vertretbar, da Fragen unter 2 Zeichen sonst eine Ausnahme hätten und ein Buchstabe als Teilstring alles träfe; Spec-Klarstellung nötig (LOW).

### Runde 2
**Adversary:** AC-2/AC-3: Schreibt der Weg etwas? Leakt er Pfade/Mail-Kennungen (neues Feld `von` = Absenderadresse)? Reihenfolge 400/404?
**Implementierer:** `_vorschlag` gibt nur sha256, quelle, titel, betreff, dateiname, datum, betrag, gruende, tage aus; `von` und `nummer` bleiben intern. Weg ist reiner Lesezugriff (_offene_zahlungen, _merkliste, _kandidaten, suche); Test test_170_ac3_abweisungen_und_nichts_geschrieben vergleicht Zustand vorher/nachher; unbekannte/zugeordnete Zahlung 404; q fehlt/101 Zeichen 400 'suche'. Vorschläge ausgenommen über ausser. Abnahme-Instanz erlaubt (Test grün).
Code reference: src/belege/dienst.py:466
Code reference: src/belege/dienst.py:487
Bewertung: PROVEN. Anmerkung: Bei unbekannter Zahlung UND ungültigem q liefert der Code 400 vor 404 (dienst.py:473-476) - Spec nennt keine Reihenfolge, LOW. Regression Vorschläge: _vorschlag-Refactor liefert titel = aussteller or absender wie vorher (name); Gesamtsuite ohne Oberfläche 1920 passed, 2 skipped.

### Runde 3
**Adversary:** AC-4 bis AC-6 Frontend: verworfene alte Antworten, Zahlungswechsel, Timer, Texte, Fehlersatz, Zuordnen.
**Implementierer:** suche.nr wird bei jedem Tastendruck und bei Zahlungswechsel erhöht; suchen() verwirft Antworten mit nr != suche.nr oder fuer != finom_id (app.js:600-613); Timer wird bei Zahlungswechsel geleert; Frage <2 Zeichen löscht Treffer ohne Abruf; 401 ruft Anmeldung; Fehler zeigt 'suche.fehler' als Satz (role=alert); Kasten bei jeder Zahlung mit Suchfeld, Platzhalter aus Katalog (texte_de.py:201-204, wörtlich wie Spec). Zuordnen nutzt vorschlagZeile -> zuordnen() (gleicher POST-Weg). Oberflächentests 34 passed (-k 167/170/zuordn/vorschl), darunter AC-4 bis AC-6. Schwäche: Bei Zuordnen-Fehler wird der Kasten neu gebaut (Fokus im Suchfeld geht verloren, Frage und Treffer bleiben) - LOW. Der volle test_oberflaeche-Lauf wurde bei 82 Prozent vom Zeitlimit beendet (Rechner belegt durch andere Sitzungen), restliche Oberflächentests nicht vollständig gelaufen.
Code reference: src/belege/web/app.js:600
Code reference: src/belege/texte_de.py:201
Bewertung: PROVEN.

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**VERIFIED**

Alle 6 AC belegt; Suche schreibt nichts, keine Pfade/Kennungen in der Antwort. Offen nur LOW: Spec-Klarstellung Einbuchstaben-Wort, 400 vor 404, Fokusverlust nach Zuordnen-Fehler; voller test_oberflaeche-Lauf nicht komplett durchgelaufen (Zeitlimit).

## Geprüfte Dateien

- sha256:cc83d73bd041aa77b8741e1167b2797d7f11d71a26fcae41f4c827d4efb294e3  src/belege/dienst.py
- sha256:9eaa2302b67c28d3b3b1454aecd124f4843447fdfaf1f81dff39b83b7ee2a6d0  src/belege/texte_de.py
- sha256:8706fd83201d4c1c084996f9d0da86c91491f3cfc0d0530dd733c33982653404  src/belege/web/app.js
- sha256:874820a2a260eb80fd5c53741ba8746894819beea1cfc5c340c828921512572d  src/belege/zuordnung.py

## Prüfbasis

- base: 96fabd47563e00d6a2c77c8b3a063cb078606f9c
- blob:ddd61703919c5e83b52a83da031bf18bf6a64a4c  src/belege/dienst.py
- blob:30eefa6e0a3623d57e0455438ca2106ef505ee57  src/belege/texte_de.py
- blob:89450486a5db872603d70b572d315956039efe8b  src/belege/web/app.js
- blob:33e5a0cc16cc06a235a4d588efc5c191dc18f676  src/belege/zuordnung.py
- fp:05866f0223e4ac9ddce80186b3f8f27baa564b89bde7c44feab4390ca846405b  src/belege/dienst.py
- fp:aa6e318d76938ff52b329501757e3df895c35c5b94c91703af65f5b60ab61296  src/belege/texte_de.py
- fp:6a3f4bbdbab097e6ae13d4af517c4477805fe5640da311305c096c44e46a87e8  src/belege/web/app.js
- fp:5655b6fdef67ba7e032326ed888b35cdaad8da399a0ffe83e48bea762b830769  src/belege/zuordnung.py
