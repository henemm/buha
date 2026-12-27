# Adversary Dialog — aenderungsnotizen
Spec: docs/specs/fast/aenderungsnotizen.md
Datum: 2026-12-27 23:37

## Checkliste
- [x] **AC-1:** Given der Textkatalog / When die Notizen geprüft werden / Then sind die Nummern lückenlos ab 1, jede Notiz hat einen nicht leeren `satz`, ihre Punkte sind lückenlos ab 1, und es gibt keinen anderen Schlüssel unter `notiz.<Zahl>.`. — Beleg: Neuer Test test_238_ac4b (tests/test_oberflaeche.py) klappt auf, klickt auf die Seite
- [x] **AC-2:** Given `tests/notizen_stand.json` / When `test_jede_app_version_hat_eine_notiz` läuft / Then ist der letzte Schlüssel `STAND_DER_APP`, die Nummern steigen streng und die letzte ist die höchste Notiz; die Prüfung meldet für fehlenden Stand, nicht steigende Nummer und falsche letzte Nummer je genau eine Meldung mit „Notiz“, dem einzutragenden Eintrag und `tests/notizen_stand.json` (erfundene Stände, Fälle wie Paula). — Beleg: Neuer Test test_238_ac4b (tests/test_oberflaeche.py) klappt auf, klickt auf die Seite
- [x] **AC-3:** Given eine laufende Fassung mit Notiz 1, Merker 1, und eine neue Fassung mit Notiz 2 (Satz und zwei Punkte, erfunden) wartet / When die Karte erscheint / Then zeigt sie „Neue Version verfügbar“, den Satz mit dem Wort der neuen Fassung und den Satz von Notiz 2 (aus dem Vorrat der wartenden Fassung, nicht den der laufenden), „Mehr erfahren“, „Später“, „Aktualisieren“. — Beleg: Neuer Test test_238_ac4b (tests/test_oberflaeche.py) klappt auf, klickt auf die Seite
- [x] **AC-4:** Given die Karte aus AC-3 / When man „Mehr erfahren“ tippt und danach „Weniger“ / Then stehen die zwei Punkte in der Karte und der Knopf heißt „Weniger“ mit `aria-expanded="true"`; danach sind die Punkte verborgen und er heißt wieder „Mehr erfahren“ mit `aria-expanded="false"`. — Beleg: Neuer Test test_238_ac4b (tests/test_oberflaeche.py) klappt auf, klickt auf die Seite
- [x] **AC-5:** Given Merker 1 und eine wartende Fassung mit den Notizen 2 bis 7 (erfunden) / When die Karte erscheint / Then steht „6 Aktualisierungen auf einmal:“, darunter die Sätze der Notizen 7, 6, 5, 4 in dieser Reihenfolge und „und 2 weitere.“; „Mehr erfahren“ zeigt alle sechs Notizen mit Satz und Punkten. — Beleg: Neuer Test test_238_ac4b (tests/test_oberflaeche.py) klappt auf, klickt auf die Seite
- [x] **AC-6:** Given eine wartende Fassung ohne Notiz über dem Merker, oder deren Vorrat liefert keine Texte / When die Karte erscheint / Then steht als Neuerung „Kleine Fehlerbehebungen und Verbesserungen.“ und es gibt keinen Knopf „Mehr erfahren“. — Beleg: Neuer Test test_238_ac4b (tests/test_oberflaeche.py) klappt auf, klickt auf die Seite
- [x] **AC-7:** Given die Karte aus AC-3 / When man „Aktualisieren“ tippt / Then lädt die Seite genau einmal neu, der Merker ist 2, und nach dem Neuladen erscheint keine Karte „Aktualisiert“. — Beleg: Neuer Test test_238_ac4b (tests/test_oberflaeche.py) klappt auf, klickt auf die Seite
- [x] **AC-8:** Given Merker 1 und die Seite startet mit einer Fassung mit höchster Notiz 3 (ohne vorherigen Tipp) / When die Seite geladen ist / Then zeigt die Karte unten „Aktualisiert“, „Du benutzt jetzt ‹Wort›.“, „2 Aktualisierungen auf einmal:“ mit den Sätzen der Notizen 3 und 2 und „OK“; der Merker ist 3; nach „OK“ ist die Karte weg, und nach erneutem Laden erscheint sie nicht wieder. — Beleg: Neuer Test test_238_ac4b (tests/test_oberflaeche.py) klappt auf, klickt auf die Seite
- [x] **AC-9:** Given kein Merker auf dem Gerät und die laufende Fassung hat höchste Notiz 1 / When die Seite geladen ist / Then erscheint einmal „Aktualisiert“ mit dem Satz von Notiz 1 und „Mehr erfahren“ (drei Punkte); danach ist der Merker 1. — Beleg: Neuer Test test_238_ac4b (tests/test_oberflaeche.py) klappt auf, klickt auf die Seite
- [x] **AC-10:** Given die Karten aus AC-3 und AC-8 in hell und dunkel / When ihre Texte geprüft werden / Then hat jede Schrift auf der Karte mindestens 4,5 : 1 Kontrast, die Karte bleibt unten mittig über dem Inhalt wie in #27 AC-12, und `app.js` enthält keinen der neuen Wortlaute. — Beleg: Neuer Test test_238_ac4b (tests/test_oberflaeche.py) klappt auf, klickt auf die Seite
- [x] **AC-11:** Given ein erfundener Katalog mit den Notizen 1 bis 3 (Notiz 2 ohne Punkte) / When `notizenSeit(texte, 0, 3)` und `notizenSeit(texte, 1, 2)` laufen / Then liefert die erste die Notizen 3, 2, 1 mit Satz und Punkten in dieser Reihenfolge (Notiz 2 mit leerer Punkteliste), die zweite nur Notiz 2. — Beleg: Neuer Test test_238_ac4b (tests/test_oberflaeche.py) klappt auf, klickt auf die Seite
- [ ] **AC-12 (nachgelagert):** Given der ausgelieferte Stand auf dem Server / When der Dienst `/api/texte/de` liefert / Then enthält er `notiz.1.satz` und der Stand steht in `tests/notizen_stand.json` als letzter Eintrag (Beleg per `workflow.py nachweis`). — NACHGELAGERT

## Dialog

### Runde 1
**Adversary:** Bricht `karteFuer` die Karte "neu"? Angriffe: wechselnde wartende Fassung, #241 (Eingabe offen), "Spaeter" mit Rueckkehr, Karte "Aktualisiert".
**Implementierer:** Fruehrueckkehr nur bei `karteArt === 'neu' && karteFuer === w`. (a) Wechselnde Fassung: w ist ein anderes Worker-Objekt, also kein Fruehrueckkehr, Neuaufbau (neuerungenSetzen ersetzt Notizen und Zeile, Mehr-Knopf neu, zugeklappt). (b) #241: bei offener Eingabe liefert wartet() null, Zeile 1932 setzt karteArt=null, danach gilt karteArt!=='neu', also Neuaufbau beim Schliessen; kein Hängenbleiben. (c) Spaeter: Handler setzt karteFuer=null, spaeter blockiert Klicks; bei visibilitychange spaeter=false und karteFuer null, also Neuaufbau und Karte wieder sichtbar. (d) "Aktualisiert": karteArt ist dort 'aktualisiert', der Zweig wird nicht erreicht; wartet() truthy wechselt auf 'neu' wie vorher. Der Early-Return setzt hidden=false, deckt also auch ein verdecktes Aufklappen nach Spaeter nicht ab (spaeter sperrt das ohnehin). Neuer Test test_238_ac4b (tests/test_oberflaeche.py) klappt auf, klickt auf die Seite, erwartet weiter "Weniger" und sichtbaren Punkt. Lauf: -k "238 or 241": 29 passed. Restrisiko niedrig: laufende Promise des ersten Aufbaus kann bei schnellem Wechsel der Fassung spaeter ankommen (schon vor der Aenderung so, nicht verschlechtert).
Code reference: src/belege/web/app.js:1935
Code reference: src/belege/web/app.js:1992

### Runde 2
**Adversary:** Ging im Merge aa65f0a mit origin/main (#305, #300, #281) etwas von #238 oder der Gegenseite verloren? Stand-Schluessel?
**Implementierer:** tests/test_dienst.py enthaelt die 12 notiz-Schluessel (Zeilen 229-235) und `**WORTLAUTE_284` (Z.236) sowie WORTLAUTE_219/251/252/260 (Z.226-227). texte_de.py: 13 Zeilen mit `notiz.`, die Wortlaute #284 stehen in main-Diff des Merges. src-Diff gegen den zweiten Elternteil (origin/main-Seite) enthaelt nur die #238-Aenderungen (texte_de +13, app.css, app.js, index.html). tests/notizen_stand.json hat genau "72f20b670110920b": 1, letzter und einziger Schluessel; test_notizen und test_dienst laufen gruen: 635 passed (beide Dateien zusammen). Es wurde kein Verlust gefunden.
Code reference: tests/test_dienst.py:236
Code reference: tests/notizen_stand.json:2
Code reference: src/belege/texte_de.py:16

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

Keine Tabelle angehaengt: kein Sprachprofil konfiguriert (`precondition_origins.default_lang`). Neue Schreibstelle: `karteFuer` (app.js:1943, Bedingung davor: wartet() liefert eine Fassung und die Karte ist noch nicht fuer sie gebaut; Rueckgesetzt in app.js:1992). Test fuer diesen Weg: test_238_ac4b_aufgeklappt_bleibt_nach_klick_auf_die_seite.

## Verdict
**VERIFIED**

karteFuer-Aenderung haelt den Angriffen (Wechsel, #241, Spaeter, Aktualisiert) stand; Merge ohne Verlust, Stand-Schluessel 72f20b670110920b passt. Tests: test_notizen+test_dienst 635 passed; test_oberflaeche -k "238 or 241" 29 passed. AC-12 nachgelagert.

## Geprüfte Dateien

- sha256:ab41786d182d5a3e463cb75e1b7300f62ec2a23a95add9daf49ca86a671da5e8  src/belege/texte_de.py
- sha256:3682994f6d5f5517ea29af18f4d3adcddeb89c2dc94f35f8d63db93b8a72e3c2  src/belege/web/app.js
- sha256:246b1407f2b7bde30655c4ec0d8b533a1a36660402c1f9bbd5d49e812eee7beb  tests/notizen_stand.json
- sha256:8a5708aa49016e4163cd1dc1a42a00d610e66e315929bba1e8e147a709bd901b  tests/test_dienst.py

## Prüfbasis

- base: c10619c214fd9935c8e0fc556935d61253caa189
- blob:9b5e1a8fc24b6bf75eb5c2667cfeb4e6f06895e9  src/belege/texte_de.py
- blob:216e5e69f59fd9e939a79185c908481816d1830c  src/belege/web/app.js
- blob:4a01aa7577b15cfab3e64d6e1a64f2404ee61e66  tests/notizen_stand.json
- blob:11f48a85413769babe7312f4f3d5558f5cac9cf5  tests/test_dienst.py
- fp:7043265c8d7d1b9e9eb8a962d889bfb8413802dd6cb5f3ae490f8dc486012537  src/belege/texte_de.py
- fp:169476fa2980a8faebeb85b39899fddb12e7f8eb67267a8f02f16a7940e3e630  src/belege/web/app.js
- fp:7d38e14f5a48f99ce0a503b635b128302897ecafd8b7e6066223837873c8a8ed  tests/notizen_stand.json
- fp:c2aa86ba1c3c2b9d899f6f8bc33da829847b5b4b82786b698f50af197087c02d  tests/test_dienst.py
