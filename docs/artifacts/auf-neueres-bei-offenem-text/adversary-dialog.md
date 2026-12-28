# Adversary Dialog — auf-neueres-bei-offenem-text
Spec: docs/specs/fast/auf-neueres-bei-offenem-text.md
Datum: 2026-12-28 09:58

## Checkliste
- [x] **AC-1:** Given eine neue Fassung wartet und ein sichtbares Textfeld enthält ungespeicherten Text („Entwurf“) / When der Nutzer im Konto-Menü auf „Auf Neueres prüfen“ tippt / Then steht in der Statuszeile „Neue Version verfügbar – erst speichern, dann aktualisieren“ und nie „Aktuell: Es gibt keine neuere Version.“ — Beleg: 125 passed, 0 failed
- [x] **AC-2:** Given dieselbe Lage (Fassung wartet, Text offen) / When das Konto-Menü geöffnet wird / Then zeigt der Menüpunkt „Aktualisieren“ mit Hervorhebung, ist aber gesperrt (aria-disabled="true"); ein Tipp darauf lädt die Seite nicht neu und der Text „Entwurf“ bleibt erhalten. — Beleg: 125 passed, 0 failed
- [x] **AC-3:** Given die Fassung wartet und das Textfeld wurde geleert (oder gespeichert) / When das Konto-Menü erneut geöffnet wird / Then steht dort „Neue Version verfügbar: ‹Wort›“ und „Aktualisieren“ ist frei und lädt die neue Fassung wie bisher. — Beleg: 125 passed, 0 failed
- [x] **AC-4:** Given eine Fassung wartet und Text ist offen / When der Nutzer weitertippt / Then erscheint die Karte „Neue Version verfügbar“ unten weiterhin nicht (Verhalten aus #241 unverändert). — Beleg: 125 passed, 0 failed
- [x] **AC-5:** Given der neue Text und die Änderungsnotiz / When die Text-Prüfungen laufen / Then stehen beide im Katalog `texte_de.py` und nicht in `app.js`, und die Notiz ist in `tests/notizen_stand.json` eingetragen. — Beleg: 125 passed, 0 failed

## Dialog

### Runde 1
**Adversary:** Nach Rebase auf #316/#328: gelten AC-1 bis AC-5 noch, sind test_316/318/254 erhalten, vertragen sich Installierhilfe und Versionsblock im Menue, stimmt notizen_stand (6 bis 9)? Beweis gefordert.
**Implementierer:** Gezielter Lauf test_326/237/241/254/318/316 plus test_notizen: 125 passed, 0 failed. notizen_stand.json hat 9 Eintraege (1 bis 9), notiz.9.satz im Katalog, version.erst_speichern im Katalog (texte_de.py:24). bereit()/wartet() getrennt (app.js:1997-2001), versionBlock sperrt bei offenem Text (app.js:2188-2197), Klick auf gesperrten Punkt tut nichts (app.js:2228), helferPruefen nutzt bereit() (app.js:2221).
Code reference: src/belege/web/app.js:2197
Code reference: src/belege/texte_de.py:24

### Runde 2
**Adversary:** Eigener Angriff. (a) Menue-Klick: Handler app.js:2466 schliesst bei jedem menuitem ausser #versionKnopf; kontoInstallieren (index.html:42) schliesst das Menue und ruft die Installierkarte, Versionskarte behaelt Zustand (vorrangMit, app.js:1994), kein Eingriff in versionBlock: vertraeglich. (b) Gesperrter Punkt bleibt in menuePunkte (app.js:2435) fokussierbar, filtert nur .disabled, nicht aria-disabled: gewollt (Fokus bleibt). (c) Wartende Fassung ohne Controller (erster Besuch) und w===controller: bereit() null: Aktuell, korrekt. (d) Text nur in Suchfeld/Checkbox: eingabeOffen false, Menuepunkt frei (AC-3). (e) Text wird getippt, waehrend das Menue offen ist: Status wird erst beim naechsten versionBlock-Aufruf neu bewertet; Menue modal, kein Befund. (f) notizen_stand: 9 Hashes, Nummern 1 bis 9 lueckenlos, test_notizen gruen.
**Implementierer:** Tests belegen AC-1 bis AC-4 (test_326_*), AC-4 ueber test_241_karte_nicht_ueber_ungespeicherten_eingaben, AC-5 ueber test_237_ac12 und test_notizen; alle im Lauf gruen. Kein Befund.
Code reference: src/belege/web/app.js:2466

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (precondition_origins.default_lang)

## Verdict
**VERIFIED**

125 gezielte Tests gruen, AC-1 bis AC-5 belegt, #316/#318/#331 erhalten, Menue vertraeglich, notizen_stand 1 bis 9.

## Geprüfte Dateien

- sha256:1005ba529b8e901ad3deee4a9b84a09214b608c43100ce1d5ef21ef813cf66d5  src/belege/texte_de.py
- sha256:488e6f4928d950ae4369160f7dfbb6c44ae125b3a9474b81cdeea557dae43159  src/belege/web/app.js

## Prüfbasis

- base: 5c4685a66bc93e439e92ccd74d923a55f4395c69
- blob:0956bf2dd4f25d44ebf0a9ad4b46acd5126ff624  src/belege/texte_de.py
- blob:1a4ccf87c4356e293c06435d2f811e2053ff37b2  src/belege/web/app.js
- fp:94addb132fcee38f25ac151b2f7bc6b032d97d0098d5814b89c842b7ac50f1e1  src/belege/texte_de.py
- fp:98b445f871cd24646a1f4d8a3c8b1f0e52cb8bf7a7c58029b52c5b82325b5eb2  src/belege/web/app.js
