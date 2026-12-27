# Adversary Dialog — tastatur-speichern
Spec: docs/specs/fast/tastatur-speichern.md
Datum: 2026-12-27 21:41

## Checkliste
- [x] **AC-1:** Given die App in Handygröße / When jedes sichtbare oder später eingeblendete Eingabefeld (`.feld`, Anmelde- und Suchfelder) geprüft wird / Then hat es eine berechnete Schrift von mindestens 16 px, in Chromium und WebKit. — Beleg: Runde
- [x] **AC-2:** Given `tastaturHoehe` / When innen 800, sichtbar 500, oben 0 / Then 300; wenn die Differenz unter 80 px liegt (Adressleiste) / Then 0; nie negativ. — Beleg: Runde
- [x] **AC-3:** Given die Prüfansicht eines Belegs und eine vorgetäuschte Tastatur (sichtbarer Teil 300 px niedriger als das Fenster) / When ein Feld fokussiert ist / Then liegt `#stimmt` ganz im sichtbaren Teil, in Chromium und WebKit. — Beleg: Runde
- [x] **AC-4:** Given dieselbe Ansicht ohne Tastatur / When die Seite geladen ist / Then trägt `<html>` keine Klasse `tastatur`, `#stimmt` ist nicht angeheftet (`position` nicht `sticky`). — Beleg: Runde
- [x] **AC-5:** Given ein Browser ohne `visualViewport` / When die App startet / Then läuft sie ohne Fehler an. — Beleg: Runde

## Dialog

### Runde 1
**Adversary:** AC-1/AC-2: Gibt es Felder ohne 16 px, die der Test übersieht, und kippt die Grenze 79/80?
**Implementierer:** Alle input/select/textarea in index.html und app.js tragen `.feld` oder haben eigene 1rem-Regeln (`.anmeldung input`, `.suche input`). Gegenprobe: Ich habe `>=` zu `>` mutiert, `test_282_ac2` wurde rot (chromium und webkit), danach zurückgesetzt. Rechnung `fehlt >= 80 ? fehlt : 0` liefert 720 -> 80, 721 -> 0, 900 -> 0 (nie negativ). `max(1rem,16px)` greift auch bei kleinerer Wurzelschrift.
Code reference: src/belege/web/tastatur.js:13

### Runde 2
**Adversary:** AC-3/AC-4/AC-5 und Vorratsliste: sticky nur bei Klasse, kein Fehler ohne visualViewport, Service Worker?
**Implementierer:** Die sticky-Regel steht nur unter `html.tastatur ...` (app.css), ohne Klasse bleibt `position` unverändert; AC-4 prüft 40 px (Adressleiste) -> keine Klasse, nicht sticky. `tastaturBeobachten` bricht bei fehlendem `visualViewport` sofort ab (`if (!vv) return`), AC-5 prüft pageerror == []. sw.js enthält `/app/tastatur.js` in `DATEIEN`. Schwäche: Kein Test prüft die Vorratsliste (nur Lesebeleg, LOW). Lauf: `-k test_282` 10 passed; Gesamtlauf qa_gate 2710 passed (schließt test_oberflaeche.py aus), test_oberflaeche.py separat gelaufen.
Code reference: src/belege/web/app.js:6
Code reference: src/belege/web/sw.js:16

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**VERIFIED**

Alle AC belegt; test_oberflaeche.py 724 passed, 1 skipped; qa_gate 2710 passed. Befund LOW: Vorratsliste in sw.js ohne eigenen Test.

## Geprüfte Dateien

- sha256:746bebe1e3dabd03298091fe8b6045963ee05bac215899310499695af76c8721  src/belege/web/app.js
- sha256:c0ca62ace136ec8b89b2c87ef11d56120b877d401fb8d2cab1735cdd19b16526  src/belege/web/sw.js
- sha256:570f4dfb48d4436d8a4f96c89922195db033cba701746731c97f0f7ea17d1ff6  src/belege/web/tastatur.js

## Prüfbasis

- base: fb50b47ac11df7bc4e935cc56b183dc03cb63861
- blob:d5aab81f86528dbd07bd31c31dc87116f6dc0725  src/belege/web/app.js
- blob:043cd3f3b9a473245654358d97bc59453c30b622  src/belege/web/sw.js
- blob:62344ed8c717907ebec9d705c9cbf582e40eb2aa  src/belege/web/tastatur.js
- fp:2000dfa1411ad1df8b02a746552fef2bf5afd14f61544c6fd49a4fac35e17fe7  src/belege/web/app.js
- fp:d070bdf68bec7e6304fb5f963a364d6c72edb7cd052d3108e372049367870ccf  src/belege/web/sw.js
- fp:aa1fc7ae1647d12a8e027e4fffb1500812b02fb6a9d3b5ec3a5f72e548c48a01  src/belege/web/tastatur.js
