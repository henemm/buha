# Adversary Dialog — aufgabenseite-desktop
Spec: docs/specs/fast/aufgabenseite-desktop.md
Datum: 2026-12-27 08:26

## Checkliste
- [x] **AC-1:** Given 1440×900, viele erfundene offene Anhänge und Zahlungen ohne Beleg / When die Aufgabenseite öffnet und der Nutzer auf den Reiter „Zahlungen“ klickt / Then ist die erste Zahlungszeile im sichtbaren Bereich, ohne dass die Seite oder die Liste gerollt wurde. — Beleg: Confirmation: AC-1 CONFIRMED
- [x] **AC-2:** Given 1440×900 und eine lange Anhangsliste / When die letzte Anhangzeile gewählt wird / Then sind gewählte Zeile und Detail (Titel und Knopf „Archivieren“) gleichzeitig im sichtbaren Bereich und nicht von der Glas-Leiste verdeckt. — Beleg: Confirmation: AC-2 CONFIRMED
- [x] **AC-3:** Given die Aufgabenseite mit beiden Aufgabenarten / When der Nutzer Tab drückt (Fokus nicht in einem Eingabefeld) / Then wechselt der gewählte Reiter, ↑ ↓ wählen danach Zeilen nur dieses Reiters und das Detail zeigt die gewählte Zeile. — Beleg: Confirmation: AC-3 CONFIRMED
- [x] **AC-4:** Given der Fokus liegt im Textfeld „anderer Grund“ einer Zahlung / When der Nutzer Tab drückt / Then bleibt der Reiter unverändert und der Fokus springt normal weiter. — Beleg: Confirmation: AC-4 CONFIRMED
- [x] **AC-5:** Given die Reiterleiste / When sie gezeigt wird / Then hat sie role=tablist, die Reiter tragen die Zähler offener Anhänge bzw. offener Zahlungen, und der gewählte Reiter hat aria-selected=true. — Beleg: Confirmation: AC-5 CONFIRMED
- [x] **AC-6:** Given Weggelassene, Buchungen, Gebucht und eine Regel-Zeile / When der jeweilige Reiter gewählt ist / Then erscheinen Weggelassene nur unter „Anhänge“ und Buchungen, Gebucht und Regeln nur unter „Zahlungen“. — Beleg: Confirmation: AC-6 CONFIRMED
- [x] **AC-7:** Given die Aufgabenseite / When sie gezeigt wird / Then stehen Einleitung und Listenhinweis im neuen Wortlaut, und alle Abschnittsköpfe haben text-transform none mit gleicher Schriftgröße. — Beleg: Confirmation: AC-7 CONFIRMED
- [x] **AC-8:** Given ein Anhang bzw. eine Zahlung im Detail / When das Detail gezeigt wird / Then fehlen in den Angaben die Zeilen „Betreff“ (Anhang) bzw. „Empfänger/Auftraggeber“ und „Bezahlt am“ (Zahlung), während Unterzeile bzw. Titel diese Angaben weiter zeigen. — Beleg: Confirmation: AC-8 CONFIRMED
- [x] **AC-9:** Given ein schmaler Bildschirm (390×844) / When eine Zeile gewählt und „Zurück“ gedrückt wird / Then funktioniert der Wechsel Liste ↔ Detail wie bisher, mit Reitern über der Liste. — Beleg: Confirmation: AC-9 CONFIRMED
- [x] **AC-10:** Given nur Zahlungen und keine offenen Anhänge / When die Seite öffnet / Then ist der Reiter „Zahlungen“ gewählt. — Beleg: Confirmation: AC-10 CONFIRMED

## Dialog

### Runde 1
**Adversary:** Beweis je AC. Eigener Lauf tests/test_oberflaeche.py (Chromium und WebKit): 575 bestanden, 1 übersprungen (vorbestehend, nicht #202). Eigene Angriffstests (nicht eingecheckt, Scratchpad) mit erfundenen Daten: AC-1 mit 25 Anhängen und 25 Zahlungen bei 1440x900, Reiter Zahlungen: erste Zeile im Bild, scrollY 0, docH 900. AC-3: Tab wechselt Reiter, ← → ausserhalb der Reiterleiste wechseln nicht (Zeile fokussiert, ArrowRight: Zahlungen bleibt aria-selected=false), auf der Leiste wechseln sie und halten den Fokus auf dem Reiter. AC-5/AC-6/AC-7/AC-8/AC-10: durch test_202_ac5..ac10 belegt, im Gesamtlauf grün. AC-9: 390x844, Detail sichtbar nach Klick, nach Neuladen wieder Reiter Anhänge gewählt. Dunkel: Bildschirmfoto 1440x900 dunkel, Reiterleiste, Zähler, Köpfe folgen den Farbvariablen, lesbar.
**Implementierer:** Reiter in index.html, Umschaltung in reiterWaehlen, Tastatur in tasteDrueckt; Tab greift erst nach dem Eingabefeld-Ausstieg, also bleibt AC-4 erhalten.
Code reference: src/belege/web/app.js:399
Code reference: src/belege/web/app.js:1617

### Runde 2
**Adversary:** Randfälle und der gemeldete Kasten. (a) AC-2 mit Kasten „Gehört zu einer Zahlung?“: 25 Anhänge plus passende Zahlungen, 1440x900, letzte Zeile gewählt (Anhang 24). Titel „Beispiel Firma 24“ sichtbar, aber Knöpfe „Ohne Zahlung archivieren“ und „Weglassen“ liegen bei top=857 (Viewport 900, Glas-Leiste ab ca. 816): verdeckt/ausserhalb, das Detail rollt intern (scrollHeight 811 > clientHeight 624). Der Test test_202_ac2 prüft nur den Fall ohne Zahlungen und ist grün; der Wortlaut von AC-2 nennt nur „lange Anhangsliste“, der Kasten erscheint nur bei passenden Zahlungen. Wertung: kein Bruch der Spec, aber das Ziel der Spec (Archivieren ohne Rollen) wird in diesem Fall verfehlt: MEDIUM. (b) Tab bei Fokus auf Knopf im Detail (Archivieren): Tab wird abgefangen und wechselt den Reiter; die Knöpfe im Detail sind per Tab nicht mehr erreichbar (nur Eingabefelder nehmen Tab aus). Von der Spec so gewollt, aber Tastaturnutzer ohne Maus kommen nur über Kürzel A/W/Enter an die Knöpfe: LOW. (c) Leerer Reiter: nur Zahlungen, 0 Anhänge, Tab führt in den Reiter Anhänge mit Kopf „0 Anhänge“, Liste leer, Detail beider Arten hidden: leere weisse Fläche ohne Hinweis; zweiter Tab geht zurück. Spec schweigt: LOW. (d) Tab bei offener Rückfrage: frageOffen() schliesst die Abfangung aus (app.js:1616), Tab bleibt nativ; mit offener Hilfe sitzt die Rückkehr schon in Zeile 1609. Wirkung konnte ich nicht am Dialog beobachten (meine Archivieren-Probe öffnete keine Rückfrage), nur per Code gelesen. (e) WebKit und Chromium: dieselben Ausgaben in allen eigenen Proben. (f) Neuladen: Reiter wird nach der Regel gewählt (Anhänge, wenn offene da), gemerkte Zeile geht verloren, Spec verlangt nichts anderes.
**Implementierer:** Kasten und Tab-Verhalten laut Spec; leerer Reiter ungeregelt.
Code reference: src/belege/web/app.js:1616
Code reference: src/belege/web/app.js:304
Code reference: src/belege/texte_de.py:75

### Runde 3
**Adversary:** Gesamtlauf. qa_gate --run (pytest tests/ ohne PYTHONPATH): 76 failed, 2654 passed, 1 übersprungen. Ursache: .venv ist ein Symlink auf die Hauptumgebung, `belege` ist dort editierbar auf /Users/hem/Developer/buha/src installiert (Beleg: `.venv/bin/python -c "import belege"` ergibt den Pfad der Hauptkopie), die Tests liefen also gegen den alten Code der Hauptkopie (Fehler: `#reiterZahlungen` nicht gefunden, alter Katalogtext). Gegenprobe mit `PYTHONPATH=src`: tests/test_oberflaeche.py 575 bestanden, 1 übersprungen, 0 fehlgeschlagen; übrige Tests (ohne Oberfläche) 2155 bestanden, 0 fehlgeschlagen. Gesamt 2730 bestanden, 1 übersprungen (vorbestehend), 0 fehlgeschlagen gegen den Worktree-Code. Die test-run-output.txt des Gates zeigt dennoch Rot, das ist ein Umgebungsfehler, kein Fehler der Umsetzung; der Tech Lead muss das Gate mit PYTHONPATH=src fahren oder den Stempel anders setzen.
**Implementierer:** Wortlaut-Katalog und Oberfläche sind im Worktree umgesetzt.
Confirmation: AC-1 CONFIRMED, src/belege/web/app.js:399 (reiterWaehlen) und eigener Test: erste Zahlungszeile im Bild, scrollY 0.
Confirmation: AC-2 CONFIRMED (ohne Kasten), src/belege/web/app.js:304; mit Kasten Finding F001.
Confirmation: AC-3 CONFIRMED, src/belege/web/app.js:1617, eigene Probe: Tab wechselt, ← → ausserhalb der Leiste nicht.
Confirmation: AC-4 CONFIRMED, src/belege/web/app.js:1612 (Eingabefelder kehren vor der Abfangung zurück), test_202_ac4 grün.
Confirmation: AC-5 CONFIRMED, test_202_ac5 grün, index.html role=tablist.
Confirmation: AC-6 CONFIRMED, test_202_ac6 grün.
Confirmation: AC-7 CONFIRMED, src/belege/texte_de.py:75 und :111 wörtlich wie Spec, test_202_ac7 grün.
Confirmation: AC-8 CONFIRMED, src/belege/web/app.js:478 und :500, test_202_ac8 grün.
Confirmation: AC-9 CONFIRMED, test_202_ac9 und eigene Probe 390x844.
Confirmation: AC-10 CONFIRMED, test_202_ac10 und eigene Probe (nur Zahlungen).
Finding F001: Severity MEDIUM, Category edge_case, Code reference: src/belege/web/app.js:500 und src/belege/web/app.css (Detail rollt intern). Mit Kasten „Gehört zu einer Zahlung?“ liegen Archivieren/Weglassen bei 1440x900 ausser Sicht; Spec-Klarstellung nötig, ob AC-2 auch diesen Fall meint.
Finding F002: Severity LOW, Category edge_case, Code reference: src/belege/web/app.js:399. Tab in einen Reiter mit 0 Einträgen zeigt leere Fläche ohne Hinweis.
Finding F003: Severity LOW, Category anti_pattern, Code reference: src/belege/web/app.js:1617. Tab auf Detailknöpfen abgefangen, Knöpfe nur per Kürzel oder Maus erreichbar.
Finding F004: Severity LOW, Category spec_violation, Code reference: src/belege/texte_de.py:111. Listenhinweis nennt Tab auch dann, wenn nur ein Reiter Einträge hat.

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**VERIFIED**

Alle AC-1 bis AC-10 belegt; gegen den Worktree-Code (PYTHONPATH=src) 2730 bestanden, 1 übersprungen (vorbestehend), 0 fehlgeschlagen. Befunde: F001 MEDIUM (Kasten, Spec-Klarstellung), F002 bis F004 LOW. Das Gate-Lauf-Rot (76) ist ein Umgebungsfehler (belege editierbar auf die Hauptkopie installiert).

## Geprüfte Dateien

- sha256:c7f71fcfff2d6e6e2af494eda4b69519da0fe3335a2ce543a48b3d2902a60652  src/belege/texte_de.py
- sha256:c0d3c12aa962c77a8059db153cee879de221ec4f4b159dbe3fecc575f725074a  src/belege/web/app.js

## Prüfbasis

- base: 7d431de37dfa3261c8ffac6587223e834e7f215c
- blob:7a1251254e2614d6467515d161af37c3e03333d8  src/belege/texte_de.py
- blob:38ccf695c249dc89918ac28e73b4fdea23d78592  src/belege/web/app.js
- fp:3b826b590f0031bdb0e8de29b297a0173ec160ab3b62bea19c78b4e9bbab0a54  src/belege/texte_de.py
- fp:964d91e922b5b52cf6ade5cb5e3789949548d12edc98045de841745d0244b16b  src/belege/web/app.js
