# Adversary Dialog — auf-neueres-bei-offenem-text
Spec: docs/specs/fast/auf-neueres-bei-offenem-text.md
Datum: 2026-12-28 09:17

## Checkliste
- [x] **AC-1:** Given eine neue Fassung wartet und ein sichtbares Textfeld enthält ungespeicherten Text („Entwurf“) / When der Nutzer im Konto-Menü auf „Auf Neueres prüfen“ tippt / Then steht in der Statuszeile „Neue Version verfügbar – erst speichern, dann aktualisieren“ und nie „Aktuell: Es gibt keine neuere Version.“ — Beleg: AC-1/AC-2/AC-3 über test_326 (3 Tests)
- [x] **AC-2:** Given dieselbe Lage (Fassung wartet, Text offen) / When das Konto-Menü geöffnet wird / Then zeigt der Menüpunkt „Aktualisieren“ mit Hervorhebung, ist aber gesperrt (aria-disabled="true"); ein Tipp darauf lädt die Seite nicht neu und der Text „Entwurf“ bleibt erhalten. — Beleg: Klickhandler prüft aria-disabled
- [x] **AC-3:** Given die Fassung wartet und das Textfeld wurde geleert (oder gespeichert) / When das Konto-Menü erneut geöffnet wird / Then steht dort „Neue Version verfügbar: ‹Wort›“ und „Aktualisieren“ ist frei und lädt die neue Fassung wie bisher. — Beleg: AC-1/AC-2/AC-3 über test_326 (3 Tests)
- [x] **AC-4:** Given eine Fassung wartet und Text ist offen / When der Nutzer weitertippt / Then erscheint die Karte „Neue Version verfügbar“ unten weiterhin nicht (Verhalten aus #241 unverändert). — Beleg: wartet() = eingabeOffen() ? null : bereit()
- [x] **AC-5:** Given der neue Text und die Änderungsnotiz / When die Text-Prüfungen laufen / Then stehen beide im Katalog `texte_de.py` und nicht in `app.js`, und die Notiz ist in `tests/notizen_stand.json` eingetragen. — Beleg: version.erst_speichern und notiz.8.satz in texte_de.py, nicht in app.js

## Dialog

### Runde 1
**Adversary:** Beweis je AC nach Rebase auf #318/#197: gezielter Lauf test_326/237/241/254/318 sowie test_notizen und test_dienst katalog.
**Implementierer:** 82 passed (Oberfläche, chromium+webkit), 25 passed (Notizen/Katalog), 0 failed. notizen_stand.json enthält 1 bis 8, Eintrag c6887a455bfb2273 = 8 passt zu notiz.8.satz; notiz.7 (#318) und notiz.6 (#254) unverändert im Katalog.
AC-1/AC-2/AC-3 über test_326 (3 Tests); AC-4: wartet() = eingabeOffen() ? null : bereit(), Karte und uebernehmen() nutzen weiter wartet(); AC-5: version.erst_speichern und notiz.8.satz in texte_de.py, nicht in app.js.
Code reference: src/belege/web/app.js:1998
Code reference: src/belege/texte_de.py:24

### Runde 2
**Adversary:** Eigener Angriff auf Grenzfälle. (a) Menü offen, Text danach getippt: Klickhandler prüft aria-disabled, sonst wartet(); bei offenem Text ist wartet() null, also läuft nur versionPruefen, kein Neuladen, danach zeigt versionBlock über bereit() den Satz erst speichern. (b) Text geleert bei offenem Menü: Sperre löst sich erst beim nächsten versionBlock (Menü neu öffnen, wie AC-3 fordert), kein Fehlbefund. (c) Suchfeld: eingabeOffen() schließt type search aus. (d) Sperre nach Tipp bis Neuladen: Bedingung pruefung || gewollt || offen, gewollt bleibt. (e) #318: versionskarteZeigen nutzt weiter wartet(), Rückkehr bei karteArt aktualisiert bleibt; bereit() ändert die Karte nicht; test_318 und test_254 grün. (f) bereit() ohne Helfer, w gleich betreut oder state ungleich installed liefert null wie bisher.
**Implementierer:** Alle Wege im Code gelesen und durch grünen Lauf (82 passed) gestützt; keine Abweichung. git status sauber.
Code reference: src/belege/web/app.js:2194
Code reference: src/belege/web/app.js:2225

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (precondition_origins.default_lang)

## Verdict
**VERIFIED**

AC-1 bis AC-5 belegt, #318 und #254 erhalten, Lauf 82 + 25 grün, notizen_stand 6/7/8 korrekt.

## Geprüfte Dateien

- sha256:2d6fb2e478d03e48b56d03e7d7846cc9065dbdf55b823713c155b49a376f806a  src/belege/texte_de.py
- sha256:0472430797def68f179a2861f1d15ae71349100693830ad8d5f030cd44270591  src/belege/web/app.js

## Prüfbasis

- base: 41774656fcd57fddeaa9a7c025bf705353f3a306
- blob:719038ce84db0e568c1586eedd3b6a3f6018ff70  src/belege/texte_de.py
- blob:6780e973220b44f6394156672035beec7181fb85  src/belege/web/app.js
- fp:5dcadd07f9fec18dfc99491d0dd9cf8920ff747c9578a21f1cd2842daded0394  src/belege/texte_de.py
- fp:98b445f871cd24646a1f4d8a3c8b1f0e52cb8bf7a7c58029b52c5b82325b5eb2  src/belege/web/app.js
