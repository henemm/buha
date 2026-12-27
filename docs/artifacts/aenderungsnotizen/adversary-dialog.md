# Adversary Dialog — aenderungsnotizen
Spec: docs/specs/fast/aenderungsnotizen.md
Datum: 2026-12-27 20:23

## Checkliste
- [x] **AC-1:** Given der Textkatalog / When die Notizen geprüft werden / Then sind die Nummern lückenlos ab 1, jede Notiz hat einen nicht leeren `satz`, ihre Punkte sind lückenlos ab 1, und es gibt keinen anderen Schlüssel unter `notiz.<Zahl>.`. — Beleg: 3335 passed, 4 skipped
- [x] **AC-2:** Given `tests/notizen_stand.json` / When `test_jede_app_version_hat_eine_notiz` läuft / Then ist der letzte Schlüssel `STAND_DER_APP`, die Nummern steigen streng und die letzte ist die höchste Notiz; die Prüfung meldet für fehlenden Stand, nicht steigende Nummer und falsche letzte Nummer je genau eine Meldung mit „Notiz“, dem einzutragenden Eintrag und `tests/notizen_stand.json` (erfundene Stände, Fälle wie Paula). — Beleg: 3335 passed, 4 skipped
- [x] **AC-3:** Given eine laufende Fassung mit Notiz 1, Merker 1, und eine neue Fassung mit Notiz 2 (Satz und zwei Punkte, erfunden) wartet / When die Karte erscheint / Then zeigt sie „Neue Version verfügbar“, den Satz mit dem Wort der neuen Fassung und den Satz von Notiz 2 (aus dem Vorrat der wartenden Fassung, nicht den der laufenden), „Mehr erfahren“, „Später“, „Aktualisieren“. — Beleg: 3335 passed, 4 skipped
- [x] **AC-4:** Given die Karte aus AC-3 / When man „Mehr erfahren“ tippt und danach „Weniger“ / Then stehen die zwei Punkte in der Karte und der Knopf heißt „Weniger“ mit `aria-expanded="true"`; danach sind die Punkte verborgen und er heißt wieder „Mehr erfahren“ mit `aria-expanded="false"`. — Beleg: 3335 passed, 4 skipped
- [x] **AC-5:** Given Merker 1 und eine wartende Fassung mit den Notizen 2 bis 7 (erfunden) / When die Karte erscheint / Then steht „6 Aktualisierungen auf einmal:“, darunter die Sätze der Notizen 7, 6, 5, 4 in dieser Reihenfolge und „und 2 weitere.“; „Mehr erfahren“ zeigt alle sechs Notizen mit Satz und Punkten. — Beleg: 3335 passed, 4 skipped
- [x] **AC-6:** Given eine wartende Fassung ohne Notiz über dem Merker, oder deren Vorrat liefert keine Texte / When die Karte erscheint / Then steht als Neuerung „Kleine Fehlerbehebungen und Verbesserungen.“ und es gibt keinen Knopf „Mehr erfahren“. — Beleg: 3335 passed, 4 skipped
- [x] **AC-7:** Given die Karte aus AC-3 / When man „Aktualisieren“ tippt / Then lädt die Seite genau einmal neu, der Merker ist 2, und nach dem Neuladen erscheint keine Karte „Aktualisiert“. — Beleg: 3335 passed, 4 skipped
- [x] **AC-8:** Given Merker 1 und die Seite startet mit einer Fassung mit höchster Notiz 3 (ohne vorherigen Tipp) / When die Seite geladen ist / Then zeigt die Karte unten „Aktualisiert“, „Du benutzt jetzt ‹Wort›.“, „2 Aktualisierungen auf einmal:“ mit den Sätzen der Notizen 3 und 2 und „OK“; der Merker ist 3; nach „OK“ ist die Karte weg, und nach erneutem Laden erscheint sie nicht wieder. — Beleg: 3335 passed, 4 skipped
- [x] **AC-9:** Given kein Merker auf dem Gerät und die laufende Fassung hat höchste Notiz 1 / When die Seite geladen ist / Then erscheint einmal „Aktualisiert“ mit dem Satz von Notiz 1 und „Mehr erfahren“ (drei Punkte); danach ist der Merker 1. — Beleg: 3335 passed, 4 skipped
- [x] **AC-10:** Given die Karten aus AC-3 und AC-8 in hell und dunkel / When ihre Texte geprüft werden / Then hat jede Schrift auf der Karte mindestens 4,5 : 1 Kontrast, die Karte bleibt unten mittig über dem Inhalt wie in #27 AC-12, und `app.js` enthält keinen der neuen Wortlaute. — Beleg: 3335 passed, 4 skipped
- [x] **AC-11:** Given ein erfundener Katalog mit den Notizen 1 bis 3 (Notiz 2 ohne Punkte) / When `notizenSeit(texte, 0, 3)` und `notizenSeit(texte, 1, 2)` laufen / Then liefert die erste die Notizen 3, 2, 1 mit Satz und Punkten in dieser Reihenfolge (Notiz 2 mit leerer Punkteliste), die zweite nur Notiz 2. — Beleg: 3335 passed, 4 skipped
- [ ] **AC-12 (nachgelagert):** Given der ausgelieferte Stand auf dem Server / When der Dienst `/api/texte/de` liefert / Then enthält er `notiz.1.satz` und der Stand steht in `tests/notizen_stand.json` als letzter Eintrag (Beleg per `workflow.py nachweis`). — NACHGELAGERT

## Dialog

### Runde 1
**Adversary:** F002: anmeldungGesehen(false) blendet #neu aus und setzt karteArt=null nur bei karteArt==='aktualisiert'; Merker bleibt. Erneute Anmeldung: angemeldet false->true, Merker 3 = eigene höchste, keine Wiederholung. Test test_238_karte_aktualisiert_weg_beim_abmelden_merker_bleibt (tests/test_oberflaeche.py:7582) prüft Karte weg und Merker 3. F001: Spec-Klarstellung (Zeile 110-112) deckt das Verhalten. Merge 88e2b2c: #238-Abschnitt vollständig (15 Treffer, uebernehmen mit wartendeHoechste, ohneHelferBeimLaden, helferFertig), Start texteSetzen (app.js:2077) -> seiteLaden (2079) -> helferStarten (2080) intakt; Diff gegen vor dem Merge löscht nur die alten Merkerzeilen (durch angemeldet-Variante ersetzt). notizen_stand.json {"f2f76833826cc134": 1}; test_notizen.py lokal 5 passed; CI 52156670891 auf b4183ca: 3335 passed, 4 skipped.
**Implementierer:** wie oben belegt.
Code reference: src/belege/web/app.js:1811
Code reference: src/belege/texte_de.py:12
Code reference: src/belege/web/sw.js:53
Code reference: src/belege/dienst.py:1
Code reference: src/belege/versionswort.py:1

### Runde 2
**Adversary:** Gegenproben auf b4183ca.
1) 401 mitten in der Sitzung bei offener Karte "Aktualisiert": holen() wirft NichtAngemeldet (app.js:29), die Aufrufer (app.js:144, 300, 1641 und die 19 anmeldungZeigen()-Stellen) laufen über anmeldungZeigen -> schritt1/schritt2 -> ansicht(false) -> anmeldungGesehen(false) (app.js:1811-1816): gleicher Weg wie Abmelden, Karte weg, karteArt=null, Merker bleibt. Ein hängender laufendesWort()-Aufruf prüft danach karteArt !== 'aktualisiert' und kehrt zurück: kein spätes Wiedereinblenden.
2) Karte "Neue Version" beim Wechsel zur Anmeldung: anmeldungGesehen(false) fasst nur karteArt==='aktualisiert' an; 'neu' bleibt unberührt (Verhalten aus #27 unverändert, "Was darf sich nicht ändern").
3) Erneute Anmeldung ohne Neuladen mit steuerndem Helfer (helferFertig true): ansicht(true) -> angemeldet false->true, merkerStarten ist no-op (Merker gesetzt oder ohneHelferBeimLaden false), neueVersionZeigen: wartet() -> karteArt bleibt 'neu', kein Zurücksetzen der Knöpfe, eine Karte; ohne Wartende -> aktualisiertZeigen kehrt zurück, weil eigene <= Merker (Merker wurde beim ersten Zeigen gesetzt). Keine doppelte Karte; die bei Abmelden ausgeblendete Karte "Aktualisiert" kommt nicht wieder (gewollt laut Klarstellung, Merker bleibt). War noch nie angemeldet, Merker fehlt, Helfer steuert: nach Login einmal "Aktualisiert" (AC-9-Weg), nicht doppelt wegen karteArt-Guard.
Restrisiko: kein Browsertest für 401-Weg und Wiederanmeldung mit Helfer; Code-Pfad identisch zu getestetem Abmelden, daher kein Befund.
**Implementierer:** CI 52156670891: 3335 passed, 4 skipped; Test test_238_karte_aktualisiert_weg_beim_abmelden_merker_bleibt.
Code reference: src/belege/web/app.js:1811
Code reference: src/belege/texte_de.py:12
Code reference: src/belege/web/sw.js:53
Code reference: src/belege/dienst.py:1
Code reference: src/belege/versionswort.py:1

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**VERIFIED**

F001 per Spec geklärt, F002 behoben und getestet, Merge ohne Schaden; CI 3335 passed.

## Geprüfte Dateien

- sha256:a6b9005b0f4671a0ce7fa0f02633fc589220352bba624183939ca0055d7246c0  src/belege/dienst.py
- sha256:deb6a981609ec6b31aebc6eb2d06f3568c626b9363e4d2ed0fe64a2ae6c29976  src/belege/texte_de.py
- sha256:d2652ab6dc599c41425890eae19e30749b6adff9c0c011297103e851a75e0f1f  src/belege/versionswort.py
- sha256:5217a829794c5e2968b48b259f591d59cf47cb1ac9ef212de4f3e4e534a4e2d0  src/belege/web/app.js
- sha256:d90fc166753c31f26a1cdc7933b6e0b5302b7e3ad51167e9f039736f0f3c8063  src/belege/web/sw.js

## Prüfbasis

- base: b53d9ebc9959562e678ffe63ed88e2a08e9afadc
- blob:1f36315392a8efceab72bb9775f963dd7cbcd78a  src/belege/dienst.py
- blob:a7ba37951451338d29c73c4ddc1ae4eacfe0311c  src/belege/texte_de.py
- blob:b76bd5f5284d1e7517574a8f53b2744888083f94  src/belege/versionswort.py
- blob:d8278438b4a6d1a6d8e380649e03bcb3d731fe19  src/belege/web/app.js
- blob:abf192f3d8ea5f185b1307ab66a8bea4d73c6f5e  src/belege/web/sw.js
- fp:c3ae0968ccf46492ed2a78819952053f9da915ce95105ec360375d9bd76ddb7b  src/belege/dienst.py
- fp:d5bdeda2ed7c6e569debdf9f2e843ddecbe2c90904d98d824914a17c2bb78dbf  src/belege/texte_de.py
- fp:31c849ee6bb05377f7cfabd1d9a70c63f6097e015ed2c4f4f4c068ee10e3619d  src/belege/versionswort.py
- fp:4fc3d51d7d51388bb764ee2118a82fc0f198c94f262d31139967186ebad2360f  src/belege/web/app.js
- fp:265906438d20118faee9bb2dc12b97403b76ed331ed7c3225f3056dffc5265d4  src/belege/web/sw.js

## Geprüfte Dateien

- sha256:a6b9005b0f4671a0ce7fa0f02633fc589220352bba624183939ca0055d7246c0  src/belege/dienst.py
- sha256:deb6a981609ec6b31aebc6eb2d06f3568c626b9363e4d2ed0fe64a2ae6c29976  src/belege/texte_de.py
- sha256:d2652ab6dc599c41425890eae19e30749b6adff9c0c011297103e851a75e0f1f  src/belege/versionswort.py
- sha256:5217a829794c5e2968b48b259f591d59cf47cb1ac9ef212de4f3e4e534a4e2d0  src/belege/web/app.js
- sha256:d90fc166753c31f26a1cdc7933b6e0b5302b7e3ad51167e9f039736f0f3c8063  src/belege/web/sw.js

## Prüfbasis

- base: b53d9ebc9959562e678ffe63ed88e2a08e9afadc
- blob:1f36315392a8efceab72bb9775f963dd7cbcd78a  src/belege/dienst.py
- blob:a7ba37951451338d29c73c4ddc1ae4eacfe0311c  src/belege/texte_de.py
- blob:b76bd5f5284d1e7517574a8f53b2744888083f94  src/belege/versionswort.py
- blob:d8278438b4a6d1a6d8e380649e03bcb3d731fe19  src/belege/web/app.js
- blob:abf192f3d8ea5f185b1307ab66a8bea4d73c6f5e  src/belege/web/sw.js
- fp:c3ae0968ccf46492ed2a78819952053f9da915ce95105ec360375d9bd76ddb7b  src/belege/dienst.py
- fp:d5bdeda2ed7c6e569debdf9f2e843ddecbe2c90904d98d824914a17c2bb78dbf  src/belege/texte_de.py
- fp:31c849ee6bb05377f7cfabd1d9a70c63f6097e015ed2c4f4f4c068ee10e3619d  src/belege/versionswort.py
- fp:4fc3d51d7d51388bb764ee2118a82fc0f198c94f262d31139967186ebad2360f  src/belege/web/app.js
- fp:265906438d20118faee9bb2dc12b97403b76ed331ed7c3225f3056dffc5265d4  src/belege/web/sw.js

## Verdict
**VERIFIED**

Zwei Runden auf b4183ca; 401-Weg, Neue-Version-Karte und Wiederanmeldung mit Helfer ohne Befund.

## Geprüfte Dateien

- sha256:a6b9005b0f4671a0ce7fa0f02633fc589220352bba624183939ca0055d7246c0  src/belege/dienst.py
- sha256:deb6a981609ec6b31aebc6eb2d06f3568c626b9363e4d2ed0fe64a2ae6c29976  src/belege/texte_de.py
- sha256:d2652ab6dc599c41425890eae19e30749b6adff9c0c011297103e851a75e0f1f  src/belege/versionswort.py
- sha256:5217a829794c5e2968b48b259f591d59cf47cb1ac9ef212de4f3e4e534a4e2d0  src/belege/web/app.js
- sha256:d90fc166753c31f26a1cdc7933b6e0b5302b7e3ad51167e9f039736f0f3c8063  src/belege/web/sw.js

## Prüfbasis

- base: b53d9ebc9959562e678ffe63ed88e2a08e9afadc
- blob:1f36315392a8efceab72bb9775f963dd7cbcd78a  src/belege/dienst.py
- blob:a7ba37951451338d29c73c4ddc1ae4eacfe0311c  src/belege/texte_de.py
- blob:b76bd5f5284d1e7517574a8f53b2744888083f94  src/belege/versionswort.py
- blob:d8278438b4a6d1a6d8e380649e03bcb3d731fe19  src/belege/web/app.js
- blob:abf192f3d8ea5f185b1307ab66a8bea4d73c6f5e  src/belege/web/sw.js
- fp:c3ae0968ccf46492ed2a78819952053f9da915ce95105ec360375d9bd76ddb7b  src/belege/dienst.py
- fp:d5bdeda2ed7c6e569debdf9f2e843ddecbe2c90904d98d824914a17c2bb78dbf  src/belege/texte_de.py
- fp:31c849ee6bb05377f7cfabd1d9a70c63f6097e015ed2c4f4f4c068ee10e3619d  src/belege/versionswort.py
- fp:4fc3d51d7d51388bb764ee2118a82fc0f198c94f262d31139967186ebad2360f  src/belege/web/app.js
- fp:265906438d20118faee9bb2dc12b97403b76ed331ed7c3225f3056dffc5265d4  src/belege/web/sw.js
