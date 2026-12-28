# Adversary Dialog — auf-neueres-bei-offenem-text
Spec: docs/specs/fast/auf-neueres-bei-offenem-text.md
Datum: 2026-12-28 08:38

## Checkliste
- [x] **AC-1:** Given eine neue Fassung wartet und ein sichtbares Textfeld enthält ungespeicherten Text („Entwurf“) / When der Nutzer im Konto-Menü auf „Auf Neueres prüfen“ tippt / Then steht in der Statuszeile „Neue Version verfügbar – erst speichern, dann aktualisieren“ und nie „Aktuell: Es gibt keine neuere Version.“ — Beleg: 120 passed, 0 failed
- [x] **AC-2:** Given dieselbe Lage (Fassung wartet, Text offen) / When das Konto-Menü geöffnet wird / Then zeigt der Menüpunkt „Aktualisieren“ mit Hervorhebung, ist aber gesperrt (aria-disabled="true"); ein Tipp darauf lädt die Seite nicht neu und der Text „Entwurf“ bleibt erhalten. — Beleg: 120 passed, 0 failed
- [x] **AC-3:** Given die Fassung wartet und das Textfeld wurde geleert (oder gespeichert) / When das Konto-Menü erneut geöffnet wird / Then steht dort „Neue Version verfügbar: ‹Wort›“ und „Aktualisieren“ ist frei und lädt die neue Fassung wie bisher. — Beleg: 120 passed, 0 failed
- [x] **AC-4:** Given eine Fassung wartet und Text ist offen / When der Nutzer weitertippt / Then erscheint die Karte „Neue Version verfügbar“ unten weiterhin nicht (Verhalten aus #241 unverändert). — Beleg: 120 passed, 0 failed
- [x] **AC-5:** Given der neue Text und die Änderungsnotiz / When die Text-Prüfungen laufen / Then stehen beide im Katalog `texte_de.py` und nicht in `app.js`, und die Notiz ist in `tests/notizen_stand.json` eingetragen. — Beleg: 120 passed, 0 failed

## Dialog

### Runde 1
**Adversary:** Beweis je AC nach Rebase auf origin/main (6c99171, enthaelt #331). Gezielter Lauf test_oberflaeche -k "test_326 or test_237 or test_241 or test_254", test_notizen, test_dienst -k katalog: 120 passed, 0 failed.
**Implementierer:** AC-1/AC-2: app.js bereit() ohne eingabeOffen, versionBlock setzt erst_speichern und aria-disabled bei offenem Text; test_326_ac1_ac2 gruen. AC-3: test_326_ac3 gruen (Wort, Knopf frei, Neuladen). AC-4: wartet() = eingabeOffen() ? null : bereit(), test_241_karte_nicht_ueber_ungespeicherten_eingaben gruen. AC-5: Schluessel version.erst_speichern und notiz.7.satz im Katalog, nicht in app.js (test_326_ac5, test_237_ac12 gruen); notizen_stand.json hat 6 (#331) und 7 (#326), test_notizen gruen; test_dienst Katalogliste enthaelt beide neuen Schluessel.
Regression #331: notiz.6.satz/punkt vorhanden (texte_de.py:65), test_254_* im Lauf gruen. Diff gegen Basis zeigt nur additive Zeilen fuer #326, kein #331-Verlust.
Code reference: src/belege/web/app.js:1994
Code reference: src/belege/texte_de.py:68

### Runde 2
**Adversary:** Grenzfaelle. (a) Text wird getippt, waehrend das Menue offen ist: versionBlock rendert nur bei Oeffnen/statechange (app.js:2436, 2238), der Knopf kann also stale frei sein. Gefahr: Neuladen mit offenem Text? (b) Suchfeld mit Text bei wartender Fassung. (c) Tipp auf freies Aktualisieren, danach gesperrt bis Neuladen.
**Implementierer:** (a) Klick-Handler app.js:2224-2225 ruft uebernehmen() nur bei wartet(), das bei offenem Text null liefert; dann laeuft nur versionPruefen(), kein Neuladen, Text bleibt. uebernehmen() selbst ruft location.reload() nur bei !wartet() und wird nur nach wartet()-Pruefung erreicht. (b) eingabeOffen (app.js:1990-1991) schliesst type search aus, offen=false, normaler Zustand (Wort, Knopf frei); test_241_karte_nicht_ueber_ungespeicherten_eingaben gruen. (c) gewollt=true (app.js:2166) haelt aria-disabled in versionBlock (app.js:2193) auch nach Neuoeffnen; test_237_ac10_aktualisieren_bleibt_gesperrt_bis_zum_neuladen gruen. Leeren bei offenem Menue: Zustand wird beim naechsten Oeffnen neu berechnet, test_326_ac3 gruen. Alle im Lauf (120 passed, 0 failed).
Code reference: src/belege/web/app.js:2225
Code reference: src/belege/texte_de.py:24

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**VERIFIED**

120 gezielte Tests gruen, #331 und #326 vollstaendig erhalten, AC-1 bis AC-5 belegt.

## Geprüfte Dateien

- sha256:b98f4317a43911e6c2377d8eed22ddbfd98f87dfd023a47acf35a9f1f9468b63  src/belege/texte_de.py
- sha256:35029e8cc693d3ef289be36b8e0d49b511b808091d4b0023abb9e92f4a0aacdd  src/belege/web/app.js

## Prüfbasis

- base: 6c991710f070a79ae29379b76093d88e2e84a091
- blob:d3c4e2e1e8656b9bae8122a1611a4e07767aa3ba  src/belege/texte_de.py
- blob:d32f65ec9e2ebe495feb4c3345a7e9ecf59b5ad3  src/belege/web/app.js
- fp:7caed956693944df3d24e56cd73e394f76aaa4698e56fc30ff10254de09062f3  src/belege/texte_de.py
- fp:98b445f871cd24646a1f4d8a3c8b1f0e52cb8bf7a7c58029b52c5b82325b5eb2  src/belege/web/app.js

## Verdict
**VERIFIED**

Runde 2: Grenzfaelle (Tippen/Leeren bei offenem Menue, Suchfeld, Sperre nach Tipp) halten, kein Datenverlust, Tests gruen.

## Geprüfte Dateien

- sha256:b98f4317a43911e6c2377d8eed22ddbfd98f87dfd023a47acf35a9f1f9468b63  src/belege/texte_de.py
- sha256:35029e8cc693d3ef289be36b8e0d49b511b808091d4b0023abb9e92f4a0aacdd  src/belege/web/app.js

## Prüfbasis

- base: 6c991710f070a79ae29379b76093d88e2e84a091
- blob:d3c4e2e1e8656b9bae8122a1611a4e07767aa3ba  src/belege/texte_de.py
- blob:d32f65ec9e2ebe495feb4c3345a7e9ecf59b5ad3  src/belege/web/app.js
- fp:7caed956693944df3d24e56cd73e394f76aaa4698e56fc30ff10254de09062f3  src/belege/texte_de.py
- fp:98b445f871cd24646a1f4d8a3c8b1f0e52cb8bf7a7c58029b52c5b82325b5eb2  src/belege/web/app.js
