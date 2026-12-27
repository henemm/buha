# Adversary Dialog — hinweis-zahlung-oberflaeche
Spec: docs/specs/fast/hinweis-zahlung-oberflaeche.md
Datum: 2026-12-27 11:03

## Checkliste
- [x] **AC-1:** Given eine offene Zahlung ohne Hinweis und Schreibrecht / When sie im Reiter „Zahlungen“ gewählt wird / Then steht direkt unter den Angaben der Kasten „Hinweis an Claude“ ohne Marke, mit Feld „Hinweis an Claude …“, gesperrtem Knopf „Senden“ und dem Satz „Claude deutet deinen Hinweis im Hintergrund. Ausgeführt wird nichts, bevor du „Übernehmen“ klickst.“ — Beleg: AC-1..AC-9 durch Tests grün
- [x] **AC-2:** Given der Betreiber schreibt „Steuervorauszahlung, braucht keinen Beleg“ (erfunden) und klickt „Senden“ / Then zeigt der Verlauf „Du · {zeit}“ mit dem Text und darunter die hervorgehobene Karte „Vorschlag · {zeit}“ mit der Begründung der Regel und den Knöpfen „Übernehmen“ und „Verwerfen“; Kopf und Listenzeile tragen die Marke „Vorschlag“; das Feld ist leer mit „Anderer Hinweis …“. — Beleg: AC-1..AC-9 durch Tests grün
- [x] **AC-3:** Given ein offener Vorschlag `kein-beleg` / When „Übernehmen“ / Then verschwindet die Zahlung aus der Liste wie nach „Kein Beleg nötig“, die nächste ist gewählt; When stattdessen „Verwerfen“ / Then bleibt die Zahlung, der Verlauf endet mit „Verworfen · {zeit}“, keine Marke, keine Knöpfe mehr, Feld „Hinweis an Claude …“. — Beleg: AC-1..AC-9 durch Tests grün
- [x] **AC-4:** Given ein Hinweis ohne Regeltreffer („Gehört zur Rechnung vom 3.12. im Postfach“) / When gesendet / Then zeigt der Kasten die gestrichelte Zeile „Claude liest den Hinweis. Du kannst weiterarbeiten, der Vorschlag erscheint hier.“, Marke „Claude liest …“ in Kopf und Liste, Feld „Weiterer Hinweis …“; When der Dienst inzwischen einen Vorschlag von Claude `zuordnen` gespeichert hat / Then erscheint er ohne Neuladen der Seite innerhalb des nächsten Nachsehens als Karte „Claude · {zeit} · Vorschlag“ mit Dateiname und „Ansehen“, und ein halb geschriebener Text im Feld bleibt stehen. — Beleg: AC-1..AC-9 durch Tests grün
- [x] **AC-5:** Given der jüngste Eintrag ist eine Rückfrage von Claude (erfunden) / Then ist sie als „Claude · {zeit} · Rückfrage“ orange hervorgehoben, Marke „Rückfrage“, Feld „Deine Antwort an Claude …“ mit Knopf „Antworten“; When der Betreiber antwortet / Then steht seine Zeile „Du · {zeit} · Antwort“ im Verlauf und der Stand ist „Claude liest …“. — Beleg: AC-1..AC-9 durch Tests grün
- [x] **AC-6:** Given ein Vorschlag `zuordnen` von Claude / When „Übernehmen“ / Then ist der Beleg zugeordnet und die Zahlung verschwindet wie nach dem Knopf „Zuordnen“; „Ansehen“ öffnet die Datei des Kandidaten über denselben Weg wie die Vorschlagsliste. — Beleg: AC-1..AC-9 durch Tests grün
- [x] **AC-7:** Given Stand `ungedeutet` / Then Marke „Nicht gedeutet“ und Zeile „Claude konnte den Hinweis nicht deuten. Schreib ihn anders oder entscheide unten selbst.“; ein neuer Hinweis ist möglich. — Beleg: AC-1..AC-9 durch Tests grün
- [x] **AC-8:** Given ein Hinweistext mit `<b>` oder `<script>` (erfunden) / Then erscheint er im Verlauf wörtlich als Text. Given Senden scheitert (Lauf belegt die Datenbank) / Then steht die Meldung „Der tägliche Lauf arbeitet gerade. …“ im Kasten und der Text bleibt im Feld; Given `…/uebernehmen` antwortet 409 `nicht-offen` / Then wird die Liste neu geladen und zeigt den aktuellen Stand. — Beleg: AC-1..AC-9 durch Tests grün
- [x] **AC-9:** Given die Abnahme-Instanz (nur lesen) / When „Senden“ / Then steht die Meldung für „nur lesen“ im Kasten und nichts ist gespeichert. Given eine Zahlung ohne Hinweis / Then ändern sich Anhänge, Vorschlagsliste, Belegquelle, Nachreichen und „Kein Beleg nötig?“ nicht. — Beleg: AC-1..AC-9 durch Tests grün

## Dialog

### Runde 1
**Adversary:** Beweise AC-1 bis AC-9 und die Festlegungen (Übernehmen bei quelle, Nachsehen ruht, Fehlerzuordnung). Ich lese Diff und Code, lasse die komplette Suite laufen und probiere selbst.
**Implementierer:** Gesamtlauf `pytest tests` ohne einen Fehler (nur die bekannten Skips); die 13 test_208-Tests decken AC-1 bis AC-9 in Chromium und WebKit ab (tests/test_oberflaeche.py:6135-6469). Kasten in index.html nach #zahlungAngaben, Zeichnen in app.js hinweisZeigen, Senden hinweisSenden, Entscheiden hinweisEntscheiden, Nachsehen hinweiseNachsehen.
Code reference: src/belege/web/app.js:857
Code reference: src/belege/web/index.html:136
Code reference: src/belege/texte_de.py:169
Befund Runde 1: AC-1..AC-9 durch Tests grün; Texte nur im Katalog (texte_de.py:169-193, tests/test_dienst.py pinnt den Wortlaut); Text wird per el()/textContent gesetzt (app.js:880-890), kein HTML. Marke/Platzhalter/Knopf je Stand (app.js:905-917) entsprechen der Spec. Lücke: kein Test für „Übernehmen bei quelle“, „Nachsehen ruht“, Fehler 0/410/400/503; das prüfe ich in Runde 2 selbst.

### Runde 2
**Adversary:** Eigene Proben (temporärer Playwright-Test, danach gelöscht), weil die Tests diese Punkte nicht abdecken.
**Implementierer:** Proben-Ergebnis (Chromium): (a) gespeicherter Vorschlag `quelle` (Adresse), „Übernehmen“: Zahlung bleibt in der Liste und gewählt, Verlauf zeigt „Übernommen · …“, Kasten „Belegquelle“ nennt die Adresse „von dir“ (app.js:962-964 hinweisEntscheiden, quelle-Zweig mit aufgabenLaden). (b) Nachsehen ruht: bei verdeckter Seite (visibilityState=hidden) 35 s Uhr vor, kein neuer /api/aufgaben-Abruf; wieder sichtbar nach 10 s Abruf; Stand `vorschlag` ohne `wartet` über 35 s kein Abruf (app.js:972-974). (c) Fehler per gestellter Antwort: Abbruch(0) „Keine Verbindung.“, 503 datenbank „Die Bankumsätze sind gerade nicht erreichbar…“, 410 weg „Den Anhang gibt es im Postfach nicht mehr.“, 400 ohne-namen „Das hat nicht geklappt…“, 403 „Diese BuHa ist die Abnahme-Instanz…“, 409 lauf „Der tägliche Lauf arbeitet gerade…“; in allen Fällen blieb der Text „abc“ im Feld (app.js:928-934). 404 und 409 nicht-offen laden die Liste neu (app.js:926-927, Test 6432).
Code reference: src/belege/web/app.js:928
Befund Runde 2: Alles belegt. Zu den gelockerten Tests: ohne_claude_208 (tests/test_oberflaeche.py:5610) entfernt nur das Wort „Claude“ und nur bei Schlüsseln mit Präfix zhinweis.; alle anderen Werkzeugwörter bleiben verboten, der Katalogtest in test_dienst.py pinnt die neuen Texte exakt. Eng genug. Nebenbefund (LOW, F001): hinweiseNachsehen prüft hinweisLaeuft nur vor und nach dem Abruf (app.js:972-981); beginnt und endet ein Senden während eines laufenden Nachsehens, kann die ältere Listenantwort den neueren Verlauf überschreiben; heilt sich beim Übernehmen über 409 nicht-offen und Listenneuladen. Außerdem: keine Tests für quelle-Übernahme und Ruhen (Lücke, kein Bruch).
Code reference: src/belege/web/app.js:972

### Runde 3
**Adversary:** Gesamtlauf über qa_gate --run (mit .venv-Verweis auf das Haupt-venv): 2880 passed, 3 skipped, 0 failed (test-run-output.txt). Dateien laut required-files einzeln gesichtet.
**Implementierer:** Beleg: docs/artifacts/hinweis-zahlung-oberflaeche/test-run-output.txt letzte Zeile.
Code reference: src/belege/texte_de.py:169
Code reference: src/belege/web/app.js:885

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**VERIFIED**

Alle AC-1 bis AC-9 durch grüne Tests und eigene Proben belegt; nur LOW-Befund F001 (Rennen Nachsehen gegen Senden, selbstheilend) und Testlücke für quelle/Ruhen.

## Geprüfte Dateien

- sha256:30fcba5e16733ee13b48fb91f6dcafc54db5b744f43f1090161929bd3cf1adbf  src/belege/texte_de.py
- sha256:ffcc537eb6ee6b98693c39ec7b575c513299bf1db188306e3cb5de9cf1cbb2cb  src/belege/web/app.js
- sha256:466e9dabdcf5b74769cd4138e02e80a37f5136be1c332abe0b974843468c60ce  src/belege/web/index.html

## Prüfbasis

- base: c6712407256deb1f385645986becd2d4a98aa951
- blob:88910332150e0211f4cd2b6db245ba3a8d85ef36  src/belege/texte_de.py
- blob:f88ee69153ca97cca82c37bff0780cabbe24a971  src/belege/web/app.js
- blob:f024b53e74a421d8e4ecf68f7db8bceabf0826bf  src/belege/web/index.html
- fp:4820dbb4b9ef01e6bac7e0845cbb90e3d4b03937e4129182d86a7745304f8deb  src/belege/texte_de.py
- fp:c82809299df81bd56c2c5fb95a4cccb96f4b78bd0074615cc59d4c23ac29028b  src/belege/web/app.js
- fp:f4dad2191b2c83d156b4ff79c52bd33a3bbf1063223aaba3e6dd901034a345d5  src/belege/web/index.html
