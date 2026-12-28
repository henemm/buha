# Adversary Dialog — konto-menue
Spec: docs/specs/fast/konto-menue.md
Datum: 2026-12-28 01:43

## Checkliste
- [x] **AC-1:** Given angemeldet auf der Aufgabenseite / When die Kopfzeile erscheint / Then steht oben rechts der Knopf „Konto“ mit `aria-haspopup="menu"` und `aria-expanded="false"`, und es gibt keinen eigenen Knopf „Abmelden“ mehr in der Kopfzeile. — Beleg: AC-1 index.html:34 Knopf mit aria-haspopup/aria-expanded
- [x] **AC-2:** Given eine laufende Fassung mit erfundenem Versionswort / When man „Konto“ anklickt / Then öffnet sich das Menü mit „Version“, dem Wort, „So heißt die Version, die du gerade benutzt.“, den Menüpunkten „Was ist neu“ und „Abmelden“ in dieser Reihenfolge, und `aria-expanded` ist `"true"`. — Beleg: AC-2 index.html:36-41 Kopf, Was ist neu, Claude, Abmelden
- [x] **AC-3:** Given der Fokus liegt auf „Konto“ / When man Enter drückt, dann Pfeil runter, dann Esc / Then liegt der Fokus erst auf „Was ist neu“, dann auf „Abmelden“, danach ist das Menü zu und der Fokus wieder auf „Konto“; Leertaste öffnet ebenso, Pfeil hoch auf dem Knopf fokussiert „Abmelden“, Pfeil runter auf „Abmelden“ springt zu „Was ist neu“. — Beleg: AC-3 app.js Menue-keydown (Pfeile, Home/End umlaufend)
- [x] **AC-4:** Given das Menü ist offen / When man außerhalb klickt oder Tab drückt / Then schließt es mit `aria-expanded="false"`, und ein Tastenkürzel wie `?` hat bei offenem Menü kein Blatt geöffnet. — Beleg: AC-4 Tab: menueZu(true), Klick aussen
- [x] **AC-5:** Given das Menü ist offen / When man „Abmelden“ wählt (Klick oder Enter) / Then läuft dieselbe Abmeldung wie heute (Aufruf `/api/anmeldung/abmelden`, danach die Anmeldeseite). — Beleg: AC-5 Abmelden live: danach Anmeldeseite
- [x] **AC-6:** Given ein Katalog mit drei erfundenen Notizen (eine davon mit zwei Punkten) / When man im Menü „Was ist neu“ wählt / Then öffnet ein Dialog mit Titel „Was ist neu“, „Neueste Version zuerst.“ und den drei Sätzen in absteigender Nummer, die Punkte unter ihrer Notiz, und nur die höchste trägt „Diese Version“. — Beleg: AC-6/AC-7 live: Dialog mit Titel, Zeile, Notizen neueste zuerst
- [x] **AC-7:** Given der Dialog aus AC-6 ist offen / When man Esc drückt oder „Schließen“ anklickt / Then ist er zu, der Fokus liegt auf „Konto“, und `localStorage['buha-notiz-gesehen']` hat denselben Wert wie vor dem Öffnen. — Beleg: nach Esc und Schließen Fokus auf kontoKnopf, Merker 3 vorher und nachher
- [x] **AC-8:** Given `laufendesWort()` liefert kein Wort / When man das Menü öffnet / Then fehlt der Kopf mit „Version“, und „Was ist neu“ und „Abmelden“ sind da und bedienbar. — Beleg: AC-8 test_266_ac8 grün
- [x] **AC-9:** Given das Tastenkürzel-Blatt wird mit `?` geöffnet / When es erscheint / Then enthält es kein Versionswort und keine Zeile `version.zeile` mehr. — Beleg: AC-9 test_266_ac9 grün
- [x] **AC-10:** Given der Textkatalog nach der Änderung / When die Notiz-Prüfungen aus #238 laufen / Then sind die Notizen lückenlos, die neue Notiz hat Satz und zwei Punkte wie oben, `notiz.1.punkt.3` nennt „Konto“, und `tests/notizen_stand.json` endet mit dem neuen Stand und der neuen Nummer. — Beleg: AC-10 test_266_ac10_neue_notiz grün

## Dialog

### Runde 1
**Adversary:** Beweis je AC. Gezielt: F001 (doppelte ids), F002 (Tab), verborgene Punkte, Claude-Punkt, kein Wortlaut in app.js. Gezielte Tests: 247 passed (test_oberflaeche, test_notizen, test_claude_fenster, test_anmeldeseite, test_dienst, gefiltert), Chromium und WebKit.
**Implementierer:** AC-1 index.html:34 Knopf mit aria-haspopup/aria-expanded, kein Abmelden-Knopf (test_266_ac1). AC-2 index.html:36-41 Kopf, Was ist neu, Claude, Abmelden. AC-3 app.js Menue-keydown (Pfeile, Home/End umlaufend). AC-4 Tab: menueZu(true), Klick aussen, tasteDrueckt gesperrt bei offenem Menü; live: "?" bei offenem Menü öffnet kein Blatt. AC-5 Abmelden live: danach Anmeldeseite. AC-6/AC-7 live: Dialog mit Titel, Zeile, Notizen neueste zuerst, "Diese Version" nur an der höchsten; nach Esc und Schließen Fokus auf kontoKnopf, Merker 3 vorher und nachher (Chromium). AC-8 test_266_ac8 grün. AC-9 test_266_ac9 grün. AC-10 test_266_ac10_neue_notiz grün: notiz.3 Satz + 2 Punkte, notiz.1.punkt.3 nennt Konto, notiz_stand endet mit 3.
Code reference: src/belege/web/app.js:2220

### Runde 2
**Adversary:** Eigene Angriffe am laufenden Dienst (erfundene Daten, Chromium und WebKit): Leertaste öffnet mit Fokus auf "Was ist neu"; zweimal Pfeil runter landet auf Abmelden; Esc bringt Fokus auf Konto; Hash-Wechsel mit offenem Menü schließt es; Konto-Doppelklick schließt (aria-expanded false); Klick außerhalb schließt; gesperrtes Abmelden wird bei Pfeil hoch übersprungen (Claude); doppelte ids im DOM: keine (F001 behoben); Abmelden führt zur Anmeldeseite, Konto danach verborgen. Verborgene Punkte: test_266_klarstellung_verborgene_menuepunkte_werden_uebersprungen grün. Claude: data-oeffnet="claude" ohne id, Fenster öffnet, Menü zu, Esc führt auf Konto (test grün, Klick und Enter). Lösung 8: test_266_texte_im_katalog_und_nicht_in_app_js grün. Karte Neue Version/Installations-Karte (#285, notiz.2) und Prüfansicht: gefilterte Läufe und Gesamt-Testdatei test_oberflaeche mit Stichwörtern grün, notiz.2 unverändert, notiz.3 neu, Stand-Datei lückenlos. Kein Bruch gefunden. Beobachtung: eine Messung direkt nach Esc im Dialog zeigte Fokus kurz noch im Dialog (Zeitpunkt), nach 0,6 s in beiden Wegen (Esc, Schließen) Fokus auf Konto; kein Befund.
**Implementierer:** Keine Änderung nötig.
Code reference: src/belege/web/index.html:34

### Runde 3
**Adversary:** Katalog: Texte und Notiz 3 geprüft.
Confirmation: AC-10 CONFIRMED, Notiz 3 mit Satz und zwei Punkten, notiz.1.punkt.3 nennt Konto.
Code reference: src/belege/texte_de.py:50
Confirmation: AC-1 bis AC-9 CONFIRMED, Menü und Dialog in app.js.
Code reference: src/belege/web/app.js:2222

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**VERIFIED**

Alle AC-1..AC-10 und beide Klarstellungen bewiesen (Tests plus Live-Probe), F001/F002 behoben, keine Regression gefunden.

## Geprüfte Dateien

- sha256:4859ac94b757b49b0255fcc2867e94f2fcc4d8a2105cc1a29087d0f3d8624d22  src/belege/texte_de.py
- sha256:aaab5d824974c14edf77996cff6825ea354a7cc5ec7c62d32bc555daeba28efc  src/belege/web/app.js
- sha256:7b2dd577af8e21b231c1d2eb7ba2df2f3f40bbab6cd9a411648f91678099c866  src/belege/web/index.html

## Prüfbasis

- base: 028a02954546f5ebec54048f0f3d6d62989a7a30
- blob:2c0a8675842e981c5cdce382d2d3259fee2abab5  src/belege/texte_de.py
- blob:3881d2be37ae87af123ad187cb01a32bc269e5ce  src/belege/web/app.js
- blob:e7893e9ba2e4a950429138cbd9a7c33c61e34014  src/belege/web/index.html
- fp:0d344ae7ce78affae9fbbe398dd391845d7f0e6fff98a8d41aea597b6c44d04c  src/belege/texte_de.py
- fp:3ff6c36f8f8aa6763b6a4df519be2e4e337984955fef106d9d0c44316f08d1a5  src/belege/web/app.js
- fp:3b6532579792c46e34ee8f103987bf441c009fe8ee370bc007fac35880ddc050  src/belege/web/index.html
