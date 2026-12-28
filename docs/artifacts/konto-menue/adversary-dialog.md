# Adversary Dialog — konto-menue
Spec: docs/specs/fast/konto-menue.md
Datum: 2026-12-28 02:30

## Checkliste
- [x] **AC-1:** Given angemeldet auf der Aufgabenseite / When die Kopfzeile erscheint / Then steht oben rechts der Knopf „Konto“ mit `aria-haspopup="menu"` und `aria-expanded="false"`, und es gibt keinen eigenen Knopf „Abmelden“ mehr in der Kopfzeile. — Beleg: pytest
- [x] **AC-2:** Given eine laufende Fassung mit erfundenem Versionswort / When man „Konto“ anklickt / Then öffnet sich das Menü mit „Version“, dem Wort, „So heißt die Version, die du gerade benutzt.“, den Menüpunkten „Was ist neu“ und „Abmelden“ in dieser Reihenfolge, und `aria-expanded` ist `"true"`. — Beleg: pytest
- [x] **AC-3:** Given der Fokus liegt auf „Konto“ / When man Enter drückt, dann Pfeil runter, dann Esc / Then liegt der Fokus erst auf „Was ist neu“, dann auf „Abmelden“, danach ist das Menü zu und der Fokus wieder auf „Konto“; Leertaste öffnet ebenso, Pfeil hoch auf dem Knopf fokussiert „Abmelden“, Pfeil runter auf „Abmelden“ springt zu „Was ist neu“. — Beleg: pytest
- [x] **AC-4:** Given das Menü ist offen / When man außerhalb klickt oder Tab drückt / Then schließt es mit `aria-expanded="false"`, und ein Tastenkürzel wie `?` hat bei offenem Menü kein Blatt geöffnet. — Beleg: pytest
- [x] **AC-5:** Given das Menü ist offen / When man „Abmelden“ wählt (Klick oder Enter) / Then läuft dieselbe Abmeldung wie heute (Aufruf `/api/anmeldung/abmelden`, danach die Anmeldeseite). — Beleg: pytest
- [x] **AC-6:** Given ein Katalog mit drei erfundenen Notizen (eine davon mit zwei Punkten) / When man im Menü „Was ist neu“ wählt / Then öffnet ein Dialog mit Titel „Was ist neu“, „Neueste Version zuerst.“ und den drei Sätzen in absteigender Nummer, die Punkte unter ihrer Notiz, und nur die höchste trägt „Diese Version“. — Beleg: pytest
- [x] **AC-7:** Given der Dialog aus AC-6 ist offen / When man Esc drückt oder „Schließen“ anklickt / Then ist er zu, der Fokus liegt auf „Konto“, und `localStorage['buha-notiz-gesehen']` hat denselben Wert wie vor dem Öffnen. — Beleg: pytest
- [x] **AC-8:** Given `laufendesWort()` liefert kein Wort / When man das Menü öffnet / Then fehlt der Kopf mit „Version“, und „Was ist neu“ und „Abmelden“ sind da und bedienbar. — Beleg: pytest
- [x] **AC-9:** Given das Tastenkürzel-Blatt wird mit `?` geöffnet / When es erscheint / Then enthält es kein Versionswort und keine Zeile `version.zeile` mehr. — Beleg: pytest
- [x] **AC-10:** Given der Textkatalog nach der Änderung / When die Notiz-Prüfungen aus #238 laufen / Then sind die Notizen lückenlos, die neue Notiz hat Satz und zwei Punkte wie oben, `notiz.1.punkt.3` nennt „Konto“, und `tests/notizen_stand.json` endet mit dem neuen Stand und der neuen Nummer. — Beleg: pytest

## Dialog

### Runde 1
**Adversary:** AC-10: notiz.3 von #294 unveraendert? notiz.4 vollstaendig? notizen_stand.json korrekt? Beweis verlangt.
**Implementierer:** Diff gegen main zeigt notiz.3.satz nur als Kontextzeile (unveraendert), notiz.4.satz plus punkt.1 und punkt.2 vorhanden, notiz.1.punkt.3 nennt "Konto". notizen_stand.json hat gegenueber main nur die vierte Zeile "a70425122f7dd40f": 4 angehaengt, die Eintraege 1 bis 3 sind unveraendert. pytest tests/test_notizen.py tests/test_dienst.py: 671 passed.
Code reference: src/belege/texte_de.py:51

### Runde 2
**Adversary:** AC-1 bis AC-9 und "Was ist neu" zeigt alle Notizen (1 bis 4) nach dem Zusammenfuehren: Beweis durch Browsertests.
**Implementierer:** pytest tests/test_oberflaeche.py -k "konto or notiz or neu or version or menue": 139 passed (chromium, webkit). Menue, Tastatur, Abmelden, Dialog, Fokus, localStorage unveraendert, Blatt ohne Version sind abgedeckt. Randfall ohne Versionswort ebenfalls.
Code reference: src/belege/web/app.js:1

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**VERIFIED**

Alle Tests gruen, notiz.3 unveraendert, notiz.4 vollstaendig, Stand-Datei korrekt.

## Geprüfte Dateien

- sha256:be83ed720acca7da096d98fb656460c821006e85eaaea2a8d449f4cf28602c33  src/belege/texte_de.py
- sha256:c0a729b48973a0da7c4600c767e69bca4107beab1ada9cfee527171833b40219  src/belege/web/app.js

## Prüfbasis

- base: 09d64c53650dd92266a00dac9f77182b0d4f2dc4
- blob:182b10a1a78ef3579e74d969e2587495a919118c  src/belege/texte_de.py
- blob:a24b43bd354b8c2aab39841881a29a6ab0112f78  src/belege/web/app.js
- fp:ba9b27fb3de4b4060352131c520130a15b9cf857486a9f66a5a3913070f7320d  src/belege/texte_de.py
- fp:3ff6c36f8f8aa6763b6a4df519be2e4e337984955fef106d9d0c44316f08d1a5  src/belege/web/app.js
