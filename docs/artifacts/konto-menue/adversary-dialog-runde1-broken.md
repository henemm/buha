# Adversary Dialog — konto-menue
Spec: docs/specs/fast/konto-menue.md
Datum: 2026-12-28 01:13

## Checkliste
- [ ] **AC-1:** Given angemeldet auf der Aufgabenseite / When die Kopfzeile erscheint / Then steht oben rechts der Knopf „Konto“ mit `aria-haspopup="menu"` und `aria-expanded="false"`, und es gibt keinen eigenen Knopf „Abmelden“ mehr in der Kopfzeile.
- [ ] **AC-2:** Given eine laufende Fassung mit erfundenem Versionswort / When man „Konto“ anklickt / Then öffnet sich das Menü mit „Version“, dem Wort, „So heißt die Version, die du gerade benutzt.“, den Menüpunkten „Was ist neu“ und „Abmelden“ in dieser Reihenfolge, und `aria-expanded` ist `"true"`.
- [ ] **AC-3:** Given der Fokus liegt auf „Konto“ / When man Enter drückt, dann Pfeil runter, dann Esc / Then liegt der Fokus erst auf „Was ist neu“, dann auf „Abmelden“, danach ist das Menü zu und der Fokus wieder auf „Konto“; Leertaste öffnet ebenso, Pfeil hoch auf dem Knopf fokussiert „Abmelden“, Pfeil runter auf „Abmelden“ springt zu „Was ist neu“.
- [ ] **AC-4:** Given das Menü ist offen / When man außerhalb klickt oder Tab drückt / Then schließt es mit `aria-expanded="false"`, und ein Tastenkürzel wie `?` hat bei offenem Menü kein Blatt geöffnet.
- [ ] **AC-5:** Given das Menü ist offen / When man „Abmelden“ wählt (Klick oder Enter) / Then läuft dieselbe Abmeldung wie heute (Aufruf `/api/anmeldung/abmelden`, danach die Anmeldeseite).
- [ ] **AC-6:** Given ein Katalog mit drei erfundenen Notizen (eine davon mit zwei Punkten) / When man im Menü „Was ist neu“ wählt / Then öffnet ein Dialog mit Titel „Was ist neu“, „Neueste Version zuerst.“ und den drei Sätzen in absteigender Nummer, die Punkte unter ihrer Notiz, und nur die höchste trägt „Diese Version“.
- [ ] **AC-7:** Given der Dialog aus AC-6 ist offen / When man Esc drückt oder „Schließen“ anklickt / Then ist er zu, der Fokus liegt auf „Konto“, und `localStorage['buha-notiz-gesehen']` hat denselben Wert wie vor dem Öffnen.
- [ ] **AC-8:** Given `laufendesWort()` liefert kein Wort / When man das Menü öffnet / Then fehlt der Kopf mit „Version“, und „Was ist neu“ und „Abmelden“ sind da und bedienbar.
- [ ] **AC-9:** Given das Tastenkürzel-Blatt wird mit `?` geöffnet / When es erscheint / Then enthält es kein Versionswort und keine Zeile `version.zeile` mehr.
- [ ] **AC-10:** Given der Textkatalog nach der Änderung / When die Notiz-Prüfungen aus #238 laufen / Then sind die Notizen lückenlos, die neue Notiz hat Satz und zwei Punkte wie oben, `notiz.1.punkt.3` nennt „Konto“, und `tests/notizen_stand.json` endet mit dem neuen Stand und der neuen Nummer.

## Dialog

### Runde 1
**Adversary:** Beweis fuer AC-1..AC-9 und Klarstellungen im laufenden Dienst (Chromium und WebKit, erfundene Daten, 127.0.0.1:8437).
**Implementierer/Beleg:** AC-1: aria-haspopup=menu, aria-expanded=false, kein sichtbarer Knopf Abmelden in der Kopfzeile. AC-2: Menue-Punkte ['Was ist neu','Claude','Abmelden'], Kopf 'VERSION / Pirol-Wagen / So heisst die Version...', expanded=true. AC-3: Enter, Pfeil runter ergibt kontoNeu, claude, abmelden, umlaufend kontoNeu; Ende/Pos1 ok; Esc ergibt Fokus Konto; Space oeffnet; Pfeil hoch auf Knopf ergibt abmelden. AC-4: Tab und Klick ausserhalb schliessen (expanded=false), ? bei offenem Menue oeffnet kein Blatt. AC-5: Enter auf Abmelden ruft /api/anmeldung/abmelden, danach Anmeldeseite, Konto verborgen. AC-6/7: Dialog mit allen Notizen, hoechste mit 'Diese Version', Esc und Schliessen geben Fokus an Konto, Merker unveraendert. AC-9: Blatt enthaelt kein Versionswort. Claude: Menue schliesst, Fenster offen, nach Esc Fokus Konto (Maus und Tastatur). Verborgener Punkt wird beim Wandern uebersprungen. WebKit gleiche Ergebnisse.
Code reference: src/belege/web/app.js:2210
**Adversary:** Alles gruen auf der Oberflaeche, aber Konsole zeigt 'Cannot read properties of null (reading push)' beim Klick auf 'Was ist neu'. Ursache gesucht.
**Implementierer:** keine Antwort. Befund: index.html:38 vergibt id=kontoNeu an den neuen Menuepunkt, index.html:232 hat bereits id=kontoNeu fuer '+ Weiteres Konto' (Pruefansicht). app.js:1481 $('#kontoNeu') bindet jetzt an den ersten Treffer (Menuepunkt), also hat '+ Weiteres Konto' keinen Handler mehr und der Menuepunkt fuehrt beim Klick die Konten-Logik aus (konten.push auf null). Bestaetigt durch bestehenden Test test_8_ac2_steuer_hinweis_nennt_den_satz_des_belegs_und_weiteres_konto[chromium]: strict mode violation, kontoNeu loest zu 2 Elementen auf.
Code reference: src/belege/web/app.js:1481

### Runde 2
**Adversary:** Weitere Kanten: Tab im Menue, beschaeftigte Seite, Ansichtswechsel bei offenem Menue, Lösung 8, Tastenkuerzel ausserhalb.
**Implementierer/Beleg:** Tab schliesst das Menue, Fokus landet danach auf BODY statt am naechsten Element (LOW, Komfort). Beschaeftigt: abmelden disabled, Pfeil hoch vom Knopf springt auf Claude (gesperrter Punkt uebersprungen), Menue bleibt bedienbar. Hash-Wechsel bei offenem Menue schliesst es (ansicht() ruft menueZu). Kuerzel g/u/3/? ausserhalb des Menues wie vorher (? oeffnet Blatt), bei offenem Menue ohne Wirkung. Lösung 8: app.js enthaelt fuer das Menue keinen Wortlaut, Texte aus texte_de.py (konto.*, neu.liste.*, notiz.2.*; claude.titel wiederverwendet). Abmelden-Ablauf unveraendert (app.js:186 abmelden(), Listener app.js:199). Karte Neue Version: neuListe nutzt GESEHEN nicht, Merker unveraendert. Gesamtlauf: test-run-output.txt zeigt Fehlschlaege (u.a. test_8 Weiteres Konto), Suite nicht gruen; qa_gate --run nicht nutzbar (Exit 127, keine .venv in der Arbeitskopie).
Code reference: src/belege/texte_de.py:17

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**BROKEN**

F001 CRITICAL: doppelte id kontoNeu (index.html:38 und :232) laesst app.js:1481 den Handler fuer '+ Weiteres Konto' an den Menuepunkt binden; die Schaltflaeche in der Pruefansicht ist tot, der Menuepunkt wirft konten.push-Fehler. 6 bestehende Tests rot (test_8 ac2 steuer_hinweis ... und schmal_und_breit, chromium/webkit). F002 LOW: Tab im Menue laesst den Fokus auf BODY. Zudem qa_gate nicht lauffaehig (Exit 127).

## Geprüfte Dateien

- sha256:1b79d8730c739370389f9c8a29f83698c52f348259d2141708870c1b8d4ab6e3  src/belege/texte_de.py
- sha256:914415a0b838ea35c94283a6a864a6861807ff23692811b90ea400288d06c6f1  src/belege/web/app.js

## Prüfbasis

- base: 237352f08a8a16e09ecf18edde5c963656577775
- blob:6314b9b00507d0e515719e8600bf78747f8c81ec  src/belege/texte_de.py
- blob:69a3eebd5ea306348ff51ece06957d53d9ba578f  src/belege/web/app.js
- fp:1ee1b2e36a6955b876806d4253beb814ffdad5f79bacf6e61d32f5526871dc9b  src/belege/texte_de.py
- fp:f6d8d7af9445b329d926c7110d37338a84815348dc70e13695ddfc1d78d1b277  src/belege/web/app.js
