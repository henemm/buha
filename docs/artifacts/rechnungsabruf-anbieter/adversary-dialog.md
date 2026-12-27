# Adversary Dialog — rechnungsabruf-anbieter
Spec: docs/specs/fast/rechnungsabruf-anbieter.md
Datum: 2026-12-27 21:12

## Checkliste
- [x] **AC-1:** Given eine erfundene Mail „[GitHub] Payment Receipt for beispiel“ mit PDF-Quittung (Total in USD, Rechnungsangabe der Firma, Aussteller „GitHub, Inc.“) im Belegpostfach / When `gmail.importiere` mit den Regeln läuft / Then liegt das PDF im Archiv (Quelle gmail), nicht in der Merkliste. — Beleg: AC-1..3 durch Tests in test_gmail/test_auslesen/test_zuordnung
- [x] **AC-2:** Given dieselbe erfundene Quittung / When `auslesen.lies` mit den Regeln läuft / Then sind Aussteller „GitHub, Inc.“, Belegdatum, Betrag und Währung USD gesetzt, die eigene Firma ist nicht Aussteller. — Beleg: AC-1..3 durch Tests in test_gmail/test_auslesen/test_zuordnung
- [x] **AC-3:** Given die erfundene Quittung im Archiv und eine EUR-Abbuchung „GITHUB, INC.“ einen Tag später mit einem Betrag im Kursband / When `ordne_zu` läuft / Then entsteht das Paar Quittung–Zahlung. — Beleg: AC-1..3 durch Tests in test_gmail/test_auslesen/test_zuordnung
- [x] **AC-4:** Given `docs/abrufwege.md` / When man sie liest / Then nennt sie die vier Wege in Rangfolge, die gemeinsame Aufnahme und die Anbieterliste mit GitHub (Weg 1, Absender, Einrichtung); README und Architektur verweisen darauf. — Beleg: AC-4: vier Wege, gemeinsame Aufnahme, Anbieterliste, Verweise aus README/architektur
- [ ] **AC-5 (nachgelagert):** Given GitHub ist eingestellt / When GitHub die nächste Quittung schickt / Then kommt sie im Belegpostfach an und der tägliche Lauf archiviert sie (Beleg per `workflow.py nachweis`; GitHub schickt monatlich am Monatsanfang). — NACHGELAGERT
- [ ] **AC-6 (nachgelagert):** Given die drei nachgeholten Quittungen im Archiv / When der tägliche Lauf zuordnet / Then haben die drei GitHub-Zahlungen Okt. bis Dez. 2026 ihren Beleg (Beleg auf dem Server, nur in Worten im Issue). — NACHGELAGERT

## Dialog

### Runde 1
**Adversary:** Beweise: ADR-Verweise lösen auf, Hauptstand nichts verloren, keine Konfliktmarker, keine privaten Adressen.
**Implementierer:** `git diff origin/main` zeigt in README, abrufwege.md, adr/README.md, architektur.md nur Ergänzungen (README: Verfahrensdoku-Zeile um Link erweitert). Keine Konfliktmarker (git grep leer). ADR-0033/0035 im Hauptstand sind fremde ADRs und unverändert; abrufwege.md, ADR-0036 und Briefing enthalten kein 0033. docs/adr/0036-abrufweg-je-anbieter.md existiert, adr/README.md Zeile 44 verlinkt es. Mailadressen in geänderten Dateien: nur noreply@github.com und die erfundene inhaber@beispiel.example. Tests: 381 passed (gmail, auslesen, zuordnung).
Code reference: docs/adr/0036-abrufweg-je-anbieter.md:1
Code reference: docs/adr/README.md:44
Code reference: docs/architektur.md:647
Code reference: README.md:20
Code reference: docs/abrufwege.md:1

### Runde 2
**Adversary:** Spec samt Klarstellungen widerspruchsfrei zu abrufwege.md/ADR-0036/Briefing? Freigegebener Teil nennt ADR-0033 und Zusatzempfänger.
**Implementierer:** Klarstellungen überschreiben ausdrücklich: Lösung 2 (Filter statt Zusatzempfänger), einzige Ausnahme von „Keine Weiterleitungsregel“, ADR-0033 heißt ADR-0036. abrufwege.md (GitHub-Zeile und Abschnitt) und ADR-0036 (Folgen) beschreiben denselben Filter: nur noreply@github.com mit „Payment Receipt“, eingerichtet 27.12.2026, Rücknahme im Issue. Briefing deckt Zweck, Filter, DoD, Nachweisweg und Ausnahme ab. AC-1..3 durch Tests in test_gmail/test_auslesen/test_zuordnung (erfundene Daten, laufen grün). AC-4: vier Wege, gemeinsame Aufnahme, Anbieterliste, Verweise aus README/architektur. AC-5/6 nachgelagert, Nachweisweg (workflow.py nachweis, Anfang Januar 2027; Server-Beleg) in Spec und Briefing korrekt beschrieben.
Restpunkt (LOW, Spec-Klarstellung): Scope nennt nur drei Testdateien, geändert ist zusätzlich tests/conftest.py (gemeinsame Fixture GITHUB_QUITTUNG); unschädlich.
Code reference: docs/specs/fast/rechnungsabruf-anbieter.md:60
Code reference: docs/briefings/rechnungsabruf-anbieter.md:1
Code reference: tests/test_gmail.py:1
Code reference: tests/test_auslesen.py:1
Code reference: tests/test_zuordnung.py:1
Code reference: tests/conftest.py:1

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

Nur Doku und Tests, kein Produktionscode geändert; kein Sprachprofil konfiguriert (`precondition_origins.default_lang`).

## Verdict
**VERIFIED**

Alle Verweise lösen auf, nichts vom Hauptstand verloren, Spec samt Klarstellungen widerspruchsfrei zu abrufwege.md, ADR-0036 und Briefing; 381 Tests grün. Nur LOW: conftest.py nicht im Scope genannt.

## Geprüfte Dateien

- sha256:2a050445d4dc3aad3589b3ca7696cee9a56657074a096fc22e2ba2c49d64f8e2  README.md
- sha256:3034793aed023bde8af766b0527768a6cb82b854b5325f75f4103e718559d0a3  docs/abrufwege.md
- sha256:d17808007bf7d549b30fed247bb707711aa000ebd644efac0846d8ead56b09a2  docs/adr/0036-abrufweg-je-anbieter.md
- sha256:db5c3617c240e643763ea29c30471f5f0bbeb44ff125432c367084f483175cb3  docs/adr/README.md
- sha256:73c7ede63f552f217d05acbe36ff57477b9a9bfd8bec3231939cccb5613cfd8b  docs/architektur.md
- sha256:a157b2f27b6f12ea1f43310ce81b2264de07acccc9c41681808b28ae8e17ef0b  docs/briefings/rechnungsabruf-anbieter.md
- sha256:75268a1d98dd6137e00611d558c9946bc0c4758105b63f9bcf7774d88cef1bec  docs/specs/fast/rechnungsabruf-anbieter.md
- sha256:032ad1a0c6a3a222a8039b7e77de952621092d9ca7b96c23633e719573ceac5c  tests/conftest.py
- sha256:0adb5e88a93f93ad297f73fdfef6298a08b031f2ec26104409ae0bd0489d6f7e  tests/test_auslesen.py
- sha256:f80251cc51e70f23fccb5db2d6150b1ac49056d071de4a6078c547ac44bc61d6  tests/test_gmail.py
- sha256:7b191a650c00b131fe884b7868fa6ef3408a04f666596f2ee0013cd61989ae7a  tests/test_zuordnung.py

## Prüfbasis

- base: 4f365bdfff701b2f621d2906c0c826cbfeb67085
- blob:16049d9a851060555e8c602a75d7c6480c5bd447  README.md
- blob:0f54ab117caee6cf95c59709c7e5d0bbab681574  docs/abrufwege.md
- blob:2150b6a2b1f94eafc5857169d56cc0a3b31464ff  docs/adr/0036-abrufweg-je-anbieter.md
- blob:b22883bca668b445e5959b23afc28fd81f04249e  docs/adr/README.md
- blob:d2a7069adeda6629ddf915e0e33eb261d70577ce  docs/architektur.md
- blob:502044a64cc2b9769a46a829912d61ce150b6c8e  docs/briefings/rechnungsabruf-anbieter.md
- blob:a4d4a6b65b78e77ee0006bbb03e4aef04b9cf8ec  docs/specs/fast/rechnungsabruf-anbieter.md
- blob:7f62311317d421590400aad428e9c9e00149ef62  tests/conftest.py
- blob:927c914347092c595f0eabade362cb851ddd4db5  tests/test_auslesen.py
- blob:0c512b7cb6cb7e2c85bea38767c03fb4abe14fd5  tests/test_gmail.py
- blob:a3753cc6c0f24bb62a34a8775432f690e7ee1185  tests/test_zuordnung.py
- fp:0f6a846a836eebc668b0d71a23d7153f85dcad1e73d83f6b4ac373ade93993c8  README.md
- fp:829c74f7e0beee9631151dae1d85540838a075c8ebe8879ef3c4daef080fb6c6  docs/abrufwege.md
- fp:0c01d617111b0951e9bb7af38beb26300362111bc2f4027706cadee413c57ab4  docs/adr/0036-abrufweg-je-anbieter.md
- fp:07f778b021aa83316ecdbe57fc3aad315c56697db841c5e209acbba48564bf94  docs/adr/README.md
- fp:3c0008f664aa9048db5586140ca253e20039f6ceb144c072bab006b6da285a8a  docs/architektur.md
- fp:85e8ee57ea86e9238d295257384e1fab3dc166187a8c38d1a3c562341dd8e480  docs/briefings/rechnungsabruf-anbieter.md
- fp:a0a776f3127be7da471f5bf5b22c7cc1b54eb04a8bb9e2d015b864373a32d34c  docs/specs/fast/rechnungsabruf-anbieter.md
- fp:b6f4b1468185642b161d054f7b3beb18d80f32e44ade24e5eedf07a110a2d8fa  tests/conftest.py
- fp:14bedbbef06868bb3bc9f684543f28115f5223355b51f4f82ecd6c38903c8160  tests/test_auslesen.py
- fp:ec41c71cc85520accef406a7074ea3895ee8ffdf3ad6dad4e9840f2b032d34f2  tests/test_gmail.py
- fp:0b0e0e1c3501f1f91a10609401ebf0e1887959245f7ea4c7f57519491c8def2a  tests/test_zuordnung.py
