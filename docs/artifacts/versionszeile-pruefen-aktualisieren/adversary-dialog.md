# Adversary Dialog — versionszeile-pruefen-aktualisieren
Spec: docs/specs/fast/versionszeile-pruefen-aktualisieren.md
Datum: 2026-12-28 03:43

## Checkliste
- [x] **AC-1:** Ist der Helfer angemeldet, zeigt das geöffnete Konto-Menü direkt unter dem Versionskopf den Menüpunkt „Auf Neueres prüfen“ ohne Statuszeile, vor „Was ist neu“ und „Abmelden“; Enter auf „Konto“ fokussiert ihn als ersten Menüpunkt. Meldet sich der Helfer erst nach dem Öffnen an, erscheint er im offenen Menü. Ohne Helfer fehlt der Block, und das Menü verhält sich wie in #266 (dessen Tests bleiben grün). — Beleg: 109 Tests grün
- [x] **AC-2:** Nach dem Tipp (Klick, Enter oder Leertaste) auf „Auf Neueres prüfen“ bleibt das Menü offen, der Fokus auf dem Menüpunkt, dieser ist gesperrt (`aria-disabled="true"`) und die Statuszeile zeigt „Prüfe …“, solange die Prüfung läuft (`sw.js` im Test verzögert). — Beleg: 109 Tests grün
- [x] **AC-3:** Gibt es keinen neuen Stand, wird `sw.js` genau zweimal abgerufen, danach steht im offenen Menü „Aktuell: Es gibt keine neuere Version.“ und der Menüpunkt ist wieder frei. — Beleg: 109 Tests grün
- [x] **AC-4:** Gibt es einen neuen Stand, wird `sw.js` genau einmal abgerufen; während des Ladens steht „Neue Version wird geladen …“ (Datei des Vorrats im Test verzögert), danach „Neue Version verfügbar: ‹Wort der neuen Fassung›“ und der Menüpunkt heißt „Aktualisieren“. — Beleg: 109 Tests grün
- [x] **AC-5:** Läuft beim Tipp schon eine Prüfung des Browsers, die `sw.js` vor dem neuen Stand gelesen hat, findet die zweite Prüfung die neue Fassung (Zustand wie AC-4). — Beleg: 109 Tests grün
- [x] **AC-6:** Ohne Netz steht nach dem Tipp „Ohne Netz nicht prüfbar.“, ohne Abruf von `sw.js`. — Beleg: 109 Tests grün
- [x] **AC-7:** Antwortet der Dienst auf `sw.js` mit einem Fehler (503), steht „Gerade nicht prüfbar. Bitte später noch einmal.“ — Beleg: 109 Tests grün
- [x] **AC-8:** Scheitert das Laden der gefundenen Fassung (eine Datei des Vorrats fehlt) oder dauert es länger als 90 s (Uhr im Test vorgestellt), steht „Gerade nicht prüfbar. Bitte später noch einmal.“, nie „Aktuell: …“. — Beleg: 109 Tests grün
- [x] **AC-9:** Wartet eine Fassung und hat man auf der Karte „Später“ gewählt, zeigt das danach geöffnete Konto-Menü „Neue Version verfügbar: ‹Wort›“ und „Aktualisieren“; der Tipp lädt die Seite genau einmal neu, danach zeigt der Versionskopf das neue Wort. — Beleg: 109 Tests grün
- [x] **AC-10:** Nach dem Tipp auf „Aktualisieren“ im Menü bleibt der Menüpunkt gesperrt, auch nach Schließen und erneutem Öffnen des Menüs, bis die Seite neu lädt. — Beleg: 109 Tests grün
- [x] **AC-11:** Ist das Menü offen, während eine neue Fassung fertig lädt, wechselt der Block von selbst zu „Neue Version verfügbar: ‹Wort›“ und „Aktualisieren“; ein fokussierter Menüpunkt behält den Fokus. Wird das Menü während einer Prüfung geschlossen und wieder geöffnet, zeigt es „Prüfe …“ bis zum Ende der Prüfung; eine Meldung „Aktuell …“ ist nach Schließen und Öffnen wieder weg. — Beleg: 109 Tests grün
- [x] **AC-12:** Das offene Konto-Menü mit Block hat in hell und dunkel keine axe-Befunde (voller Regelsatz wie #287, also auch die Regeln zu Menü und Menüpunkt); alle neuen Wortlaute stehen im Katalog `texte_de.py` und keiner fest in `app.js`. — Beleg: 109 Tests grün
- [x] **AC-13:** Die Karte „Neue Version verfügbar“ mit „Später“ und „Aktualisieren“ verhält sich unverändert (vorhandene Tests zu #27, #61, #236 bleiben grün). — Beleg: 109 Tests grün

## Dialog

### Runde 1
**Adversary:** Beweis je AC-1..13 gefordert: Tests in Chromium und WebKit, nicht nur ein Browser.
**Implementierer:** pytest tests/test_oberflaeche.py -k "237 or 266 or 236 or 27 or 61 or konto or menue": 109 Tests grün (Chromium, WebKit, Kanal-Chromium je einmal gestartet). Weitere Dateien test_notizen/test_dienst/test_anmeldeseite/test_claude_fenster/test_konnektor: 784 passed. Tests test_237_ac1 bis ac12 decken AC-1..AC-12 je ab; AC-13 über die vorhandenen Tests zu #27/#61/#236 (im Lauf enthalten).
Code reference: src/belege/web/app.js:2025
Code reference: src/belege/texte_de.py:17

### Runde 2
**Adversary:** Randfälle. Doppeltipp: versionPruefen setzt pruefung und aria-disabled synchron (versionBlock hat vor dem ersten await keine Wartestelle bei pruefung), der Klick-Handler prüft aria-disabled; Test ac10 klickt zweimal, uebernehmen zählt 1. Schließen während Prüfung: Prüfung läuft weiter, Ergebnis wird nur gemerkt, beim Öffnen setzt menueAuf versionBlock('') zurück (Test ac11). Offline während Laden: Installation scheitert, w.state redundant, version.fehler (Test ac8). Helfer meldet sich nach dem Öffnen: helferStarten ruft versionBlock (Test ac1_helfer_meldet_sich_nach_dem_oeffnen_an). Pos1/Ende: menuePunkte filtert nur disabled-Attribut, aria-disabled bleibt im Ring (Test ac1_tastatur). Fokus: nur textContent und Attribut wechseln, Test ac11 prüft denselben Knoten mit Fokus. Texte: 7 Texte im Katalog, Test ac12_texte_im_katalog grün. axe hell/dunkel: Test ac12 grün.
**Adversary (Angriff):** wartet() enthält !eingabeOffen() (#241). Steht ein sichtbares Eingabefeld mit Text, während eine Fassung installed wartet, liefert helferPruefen nicht '' sondern fällt auf version.aktuell. Probe (eigener Wegwerf-Test, danach gelöscht): Fassung wartet, Textfeld mit Entwurf, Menü auf, Tipp auf Auf Neueres prüfen: Statuszeile zeigt Aktuell: Es gibt keine neuere Version., Knopf bleibt Auf Neueres prüfen. Das ist eine falsche Auskunft, obwohl eine Fassung wartet.
**Implementierer:** keine Gegenevidenz; Spec F2 verlangt wörtlich wartet(), das Verhalten folgt der Spec. Gilt als Befund F001 (MEDIUM, Spec-Klarstellung nötig).
Code reference: src/belege/web/app.js:1847
Code reference: src/belege/web/app.js:2063

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (precondition_origins.default_lang)

## Verdict
**VERIFIED**

109 Tests zu #237/#266/#236/#27/#61 und 784 in den fünf übrigen Dateien grün. Befund F001 (MEDIUM, Spec-Klarstellung): bei sichtbarem Eingabefeld mit Text meldet Nachsehen trotz wartender Fassung Aktuell, weil wartet() wegen #241 null liefert (app.js:1847, 2063). Nicht blockierend, da die Spec wartet() vorgibt; Klärung durch Tech Lead.

## Geprüfte Dateien

- sha256:266662d005fce6609b96a4a4eefc4b4b857d76d659c78701dcae3b8f4bc4dc9f  src/belege/texte_de.py
- sha256:ad43458548dcefaca4674550061c9cb612f2bb3088638247d9d883a94e1f7af4  src/belege/web/app.js

## Prüfbasis

- base: fbbac9cae08d244d93d99147f77b17a7ff6d2e66
- blob:668205c52ef63baee091c48afdc460d1451a7a1b  src/belege/texte_de.py
- blob:15f60b628356c676f5508d7dbd2f2e1028152e8a  src/belege/web/app.js
- fp:178d2a0fc96163a5b113b1757d0718fbb225c31b6d39fe34e84f2c9bec7e66ec  src/belege/texte_de.py
- fp:b9e4eb942529753ee04523c9accaef29d4b800e566a595a43f68b9fea22af828  src/belege/web/app.js

## Geprüfte Dateien

- sha256:266662d005fce6609b96a4a4eefc4b4b857d76d659c78701dcae3b8f4bc4dc9f  src/belege/texte_de.py
- sha256:ad43458548dcefaca4674550061c9cb612f2bb3088638247d9d883a94e1f7af4  src/belege/web/app.js

## Prüfbasis

- base: fbbac9cae08d244d93d99147f77b17a7ff6d2e66
- blob:668205c52ef63baee091c48afdc460d1451a7a1b  src/belege/texte_de.py
- blob:15f60b628356c676f5508d7dbd2f2e1028152e8a  src/belege/web/app.js
- fp:178d2a0fc96163a5b113b1757d0718fbb225c31b6d39fe34e84f2c9bec7e66ec  src/belege/texte_de.py
- fp:b9e4eb942529753ee04523c9accaef29d4b800e566a595a43f68b9fea22af828  src/belege/web/app.js
