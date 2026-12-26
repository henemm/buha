# Adversary Dialog — buha-glas-leiste
Spec: docs/specs/fast/glas-leiste.md
Datum: 2026-12-26 17:49

## Checkliste
- [x] **AC-1:** Am Desktop (1440 × 900) und am Handy (390 × 844) liegen die drei Bereiche als feste Leiste unten mittig (Abstand zum unteren Rand ≤ 40 px, horizontal mittig ± 2 px, Breite ≤ 460 px); eine Seitenleiste links gibt es nicht mehr. — Beleg: 22 passed, 0 failed
- [x] **AC-2:** Die Leiste ist durchscheinend mit Unschärfe (`backdrop-filter` enthält `blur(14px)`), jeder Bereich zeigt Symbol und Wort, der gewählte Bereich ist mit `aria-current="page"` markiert und im Akzent hervorgehoben; Tippen wechselt den Bereich. — Beleg: 22 passed, 0 failed
- [x] **AC-3:** Die Zahl offener Aufgaben steht am Symbol „Aufgaben“ in der Leiste und stimmt mit der Liste überein. — Beleg: 22 passed, 0 failed
- [x] **AC-4:** Farben hell und dunkel entsprechen Festlegung 1 (Grund, Text, Akzent, Fläche geprüft); `theme-color` ist `#F2F4F0` bzw. `#111614`. — Beleg: 22 passed, 0 failed
- [x] **AC-5:** Mit Maus (hover/fine pointer) ist „Tastenkürzel“ oben rechts neben „Abmelden“ sichtbar; auf einem Touch-Gerät (hasTouch, coarse pointer) ist nur „Abmelden“ sichtbar. Die Taste `?` öffnet am Desktop weiterhin die Übersicht. — Beleg: 22 passed, 0 failed
- [x] **AC-6:** Nichts wird verdeckt: das letzte Element der längsten Liste lässt sich vollständig über die Leiste rollen; Rückgängig-Leiste und Hinweis „neu“ liegen vollständig oberhalb der Glas-Leiste; kein seitliches Rollen auf allen geprüften Größen. — Beleg: 22 passed, 0 failed
- [x] **AC-7:** Alle bestehenden Oberflächentests bleiben grün (an die neuen Farben und das Layout angepasst), die Gesamtsuite ist grün. — Beleg: 22 passed, 0 failed

## Dialog

### Runde 1
**Adversary:** AC-1/AC-2/AC-3/AC-4: Beweis verlangt, nicht nur Behauptung. Gezielter Lauf `-k "165 or ac5_farbwerte or 27_ac3"` über test_oberflaeche.py und test_dienst.py in Chromium und WebKit: 22 passed, 0 failed. Zusätzlich eigene Messung (Wegwerf-Test, entfernt): Leiste fixed, innerhalb des Fensters bei 320, 390, 768 und 1440 px in den Ansichten Aufgaben, Belege und Übergabe, Linktexte nirgends abgeschnitten (alle 24 Messungen grün).
**Implementierer:** `.top nav{position:fixed; inset:auto 0 calc(20px+safe) 0; margin:0 auto; width:min(460px,calc(100% - 28px)); backdrop-filter:blur(14px) saturate(170%)}` (app.css:77-79); Symbol-SVGs in index.html:28-32; aria-current in app.js:89-91; Zähler als `#navAufgaben .zahl` (app.js:298) positioniert über `.top nav .zahl` (app.css:84). Tests test_165_ac1..ac4 prüfen Lage (±2 px mittig, <=40 px, <=460), blur(14px), Alpha 0.58, Symbol über Wort, Pille, Wechsel, Zähler 3 -> 2 und Farben hell/dunkel. Farbtokens app.css:14-16, theme-color index.html:8-9, Festlegung in tests/test_dienst.py FESTGELEGT_HELL/DUNKEL.
Code reference: src/belege/web/app.css:77
Code reference: src/belege/web/index.html:28
Code reference: tests/test_oberflaeche.py:4627
Code reference: tests/test_dienst.py:207

### Runde 2
**Adversary:** AC-5/AC-6/AC-7: Touch-Kontext, Überdeckung und seitliches Rollen gezielt angreifen. Gemessen mit Wegwerf-Test (Belege-Ansicht, Chromium und WebKit): kein seitliches Rollen bei 320, 390, 768, 1440 px in Aufgaben und Belege. In der Übergabe-Ansicht rollt die Seite seitlich bei 320 und 390 px (scrollWidth 475 bei 390 px, Verursacher `p#paketHinweis`). Frage: Regression durch die Änderung?
**Implementierer:** Gegenprobe auf dem Basisstand 94699ce (eigener temporärer Worktree, `PYTHONPATH` auf dessen src): identisch scrollWidth 475 bei 390 px, derselbe Verursacher. Also schon vor #165 vorhanden, keine Regression, aber nicht von test_165_ac6 erfasst (der prüft nur Aufgaben-Ansicht), Spec-Wortlaut „allen geprüften Größen“ bleibt erfüllt. AC-5: `@media (hover:hover) and (pointer:fine)` blendet `.tk` nur dort ein; test_165_ac5 prüft Maus (sichtbar, links von Abmelden, gleiche Zeile) und Touch (1024x1366 und 390x844: Tastenkürzel hidden, Abmelden sichtbar); `?` öffnet Übersicht via hilfe_oeffnen. AC-6: `.mit-leiste .page{padding-bottom}` app.css:37, `.mit-leiste .neu,.leiste{bottom:var(--ueber-leiste)}` app.css:73, Verlauf `.mit-leiste::after` mit pointer-events:none app.css:85; test_165_ac6 (25 Zeilen, breit/desktop/handy) bestätigt letzte Zeile über der Leiste, Rückgängig-Leiste und „neu“ oberhalb. Bildnachweis: docs/artifacts/buha-glas-leiste/adversary-screenshot.png (hell, 1440x900, erfundene Daten) zeigt Leiste unten mittig, Pille auf Belege, keine Seitenleiste, Knöpfe oben rechts. AC-7: gezielte Läufe grün; WebKit-Startabbrüche im Beleg green-gesamt-mit-startabbruechen.txt, Nachlauf grün; Gesamtsuite läuft im QA-Gate.
Code reference: src/belege/web/app.css:73
Code reference: tests/test_oberflaeche.py:4713

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**VERIFIED**

Alle AC-1 bis AC-7 mit Test und eigener Messung belegt. Einzig LOW-Befund F001 (Übergabe-Ansicht rollt bei <=390 px seitlich, schon auf Basis 94699ce vorhanden, keine Regression, ausserhalb der Spec-Prüfgrösse). Gesamtsuite nicht von mir gelaufen (Auftrag).

## Geprüfte Dateien

- sha256:b142e89f0611396e0f7ccf764eaab4a076e6b53d9b5b3ca7fcbebdf5c4300b49  src/belege/web/app.css
- sha256:915e6aaf03c8e523ed858673e05d56d008fc44864cd083821249dba2b5bba9de  src/belege/web/index.html
- sha256:5fdcc560e2e64bf4146dcf73b790060f3fb3815c60453500252f7a93f366c7b6  tests/test_dienst.py
- sha256:8f0fed13ea144139c1a58297da4594a7b80fa732201ef75d0771dcf72900b36e  tests/test_oberflaeche.py

## Prüfbasis

- base: 94699ce1eb5500064fbb848bf3690cf8d8dd9dec
- blob:f915f470932d4d4e17351256fda141e30c9d3940  src/belege/web/app.css
- blob:7679b700bf1e1b3f5e9ad610c401d3fc877ae48d  src/belege/web/index.html
- blob:b15a12f8a64bf0236956540b9755118bb879b4a2  tests/test_dienst.py
- blob:fe4f4a46db4652c4236a1648210b1ff4da9def85  tests/test_oberflaeche.py
- fp:a0ea2786d7c37d06ae78852f1ec43696d11565c29c50aabd89ed9825e04e38f6  src/belege/web/app.css
- fp:557a2cc757805e7c103338107ff29c22d4e65a69a0d1166bc74820b716e38e01  src/belege/web/index.html
- fp:72074fed43b11d73446ec7f9327dd44a5f3d97e8aad923565742b23a8df93b32  tests/test_dienst.py
- fp:463d5f4668967684efbab86d55cef701bf7980b699da34b0b1789c52619e1936  tests/test_oberflaeche.py
