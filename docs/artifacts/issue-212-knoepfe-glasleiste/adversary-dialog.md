# Adversary Dialog — issue-212-knoepfe-glasleiste
Spec: docs/specs/fast/knoepfe-glasleiste.md
Datum: 2026-12-27 11:57

## Checkliste
- [x] **AC-1:** Given Desktop 1440×900, ein offener Anhang mit mehreren Zahlungsvorschlägen, sodass der Inhalt der Detailspalte länger als sichtbar ist / When das Detail angezeigt wird, ohne zu rollen / Then liegen „Ohne Zahlung archivieren“ und „Weglassen“ vollständig im sichtbaren Bereich der Detailspalte und oberhalb der Navigationsleiste, und ein Klick auf „Ohne Zahlung archivieren“ erreicht den Knopf (kein anderes Element liegt darüber). — Beleg: test_212_ac
- [x] **AC-2:** Given dieselbe Lage / When die Detailspalte bis ganz nach unten gerollt wird / Then bleiben beide Knöpfe sichtbar und die letzte Vorschlagszeile samt „Zuordnen“ und der Hinweissatz sind erreichbar (nicht dauerhaft von der Knopfreihe verdeckt). — Beleg: test_212_ac
- [x] **AC-3:** Given ein offener Anhang mit kurzem Inhalt (keine Vorschläge) / Then steht die Knopfreihe direkt unter dem letzten Inhalt wie bisher (kein Sprung an den unteren Rand), Knopf heißt „Archivieren“. — Beleg: test_212_ac
- [x] **AC-4:** Given die Rückfrage „Wirklich archivieren?“ ist offen bei langem Inhalt / Then liegt sie mit „Ja, archivieren“ und „Abbrechen“ ebenso im sichtbaren Bereich der Detailspalte. — Beleg: test_212_ac

## Dialog

### Runde 1
**Adversary:** AC-1 bis AC-4 Beweis verlangt: Knoepfe/Rueckfrage im sichtbaren Bereich, Klick erreicht Knopf, AC-3 kein Sprung nach unten.
**Implementierer:** Gesamtlauf 3022 passed, 1 skipped (pre-existing, Gesamtlauf via venv des Hauptrepos, da qa_gate-Befehl .venv/bin/python im Worktree fehlt). test_212_ac1..ac4 laufen in Chromium und WebKit: 8 passed. Sie pruefen per Begrenzungsrahmen, elementFromPoint, click() ohne force, Rollen bis unten, Abstand der Reihe zu #anhangAngaben 0..40 px.
Code reference: src/belege/web/app.css:157
Code reference: tests/test_oberflaeche.py:6096

### Runde 2
**Adversary:** Eigene Probe (temporaerer Test, entfernt): Dunkelmodus, schmale Ansicht 700 px, niedriges Fenster 1440x600, Rueckfrage wieder verborgen.
**Implementierer:** Ergebnis in Chromium und WebKit: Dunkel Glas-Hintergrund rgba(29,37,35,.58) lesbar, Knoepfe sichtbar; 700 px position static (unveraendert); 1440x600 Knoepfe weiter im Sichtbereich; nach a/Escape ist #frage hidden (Regel setzt kein display, [hidden] mit !important gilt). Keine Aenderung an Markup/JS: Tastenkuerzel unveraendert. Nur Aenderung src app.css (4 Zeilen) plus Tests.
Code reference: src/belege/web/app.css:159
Code reference: tests/test_oberflaeche.py:6149

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

Kein Sprachprofil konfiguriert (precondition_origins.default_lang); reine CSS-Aenderung, keine Feld-Schreibstellen.

## Verdict
**VERIFIED**

Alle vier AC bewiesen, Gesamtsuite gruen, Randfaelle (dunkel, schmal, niedrig, hidden) geprueft.

## Geprüfte Dateien

- sha256:c86834726823fe4dfb7dad83b56019c71bfab66e2da668780e0c2e17ec82518a  src/belege/web/app.css
- sha256:ea0c9bb761237e1dbda0ca18d3298d46f536f6ca98ec3be37837bbe55ea53fa3  tests/test_oberflaeche.py

## Prüfbasis

- base: 8322a71333af8cf575c30e850e6dec7194fa2a39
- blob:813fbe45d119d3ec0b1bc3f9df794b52d4c46ed4  src/belege/web/app.css
- blob:0ac0d53c2d4f3e12a56e65151ab04cafc1b86363  tests/test_oberflaeche.py
- fp:0a8d78a3b419a06c967b231f419b7a71b2a337d346f9b8c947241159d42e10fc  src/belege/web/app.css
- fp:b6f86631c9869df487d428b1bfe7acb8e0e3e56edbc2b166518fbc89c553e615  tests/test_oberflaeche.py
