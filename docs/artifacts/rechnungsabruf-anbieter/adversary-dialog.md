# Adversary Dialog — rechnungsabruf-anbieter
Spec: docs/specs/fast/rechnungsabruf-anbieter.md
Datum: 2026-12-27 20:57

## Checkliste
- [x] **AC-1:** Given eine erfundene Mail „[GitHub] Payment Receipt for beispiel“ mit PDF-Quittung (Total in USD, Rechnungsangabe der Firma, Aussteller „GitHub, Inc.“) im Belegpostfach / When `gmail.importiere` mit den Regeln läuft / Then liegt das PDF im Archiv (Quelle gmail), nicht in der Merkliste. — Beleg: 381 passed
- [x] **AC-2:** Given dieselbe erfundene Quittung / When `auslesen.lies` mit den Regeln läuft / Then sind Aussteller „GitHub, Inc.“, Belegdatum, Betrag und Währung USD gesetzt, die eigene Firma ist nicht Aussteller. — Beleg: 381 passed
- [x] **AC-3:** Given die erfundene Quittung im Archiv und eine EUR-Abbuchung „GITHUB, INC.“ einen Tag später mit einem Betrag im Kursband / When `ordne_zu` läuft / Then entsteht das Paar Quittung–Zahlung. — Beleg: 381 passed
- [x] **AC-4:** Given `docs/abrufwege.md` / When man sie liest / Then nennt sie die vier Wege in Rangfolge, die gemeinsame Aufnahme und die Anbieterliste mit GitHub (Weg 1, Absender, Einrichtung); README und Architektur verweisen darauf. — Beleg: Link ../abrufwege.md und adr/0035-... loesen auf
- [ ] **AC-5 (nachgelagert):** Given GitHub ist eingestellt / When GitHub die nächste Quittung schickt / Then kommt sie im Belegpostfach an und der tägliche Lauf archiviert sie (Beleg per `workflow.py nachweis`; GitHub schickt monatlich am Monatsanfang). — NACHGELAGERT
- [ ] **AC-6 (nachgelagert):** Given die drei nachgeholten Quittungen im Archiv / When der tägliche Lauf zuordnet / Then haben die drei GitHub-Zahlungen Okt. bis Dez. 2026 ihren Beleg (Beleg auf dem Server, nur in Worten im Issue). — NACHGELAGERT

## Dialog

### Runde 1
**Adversary:** Zeigt, dass keine eigene Stelle mehr auf ADR-0033 zeigt, keine Konfliktmarker bleiben und vom Hauptstand nichts verloren ging.
**Implementierer:** grep ueber README, abrufwege.md, ADR-0035, Spec, Briefing: keine 0033. Treffer in docs/adr/README.md:41 und architektur.md:86/93 sind die PWA-ADR des Hauptstands (korrekt). Spec Z.28 nennt ADR-0035. Keine Konfliktmarker. `git diff origin/main` zeigt in allen Dateien ausser README keine entfernten Zeilen; in README ist die Verfahrensdoku-Zeile nur um den Link zu abrufwege.md erweitert. Link ../abrufwege.md und adr/0035-... loesen auf.
Code reference: docs/adr/README.md:43
Code reference: docs/architektur.md:644
Code reference: docs/abrufwege.md:4
Code reference: docs/adr/0035-abrufweg-je-anbieter.md:1

### Runde 2
**Adversary:** Datenschutz, F001 und Tests.
**Implementierer:** Keine Mailadresse ausser noreply@github.com in abrufwege, ADR, Spec, Briefing. Spec Z.23 und Z.40 verweisen auf "## Klarstellungen" (Z.60). pytest gezielt gmail/auslesen/zuordnung: 381 passed. AC-5/AC-6 sind nachgelagert, Nachweisweg beschrieben, nicht BROKEN.
Code reference: docs/specs/fast/rechnungsabruf-anbieter.md:60
Code reference: docs/briefings/rechnungsabruf-anbieter.md:1
Code reference: README.md:20
Code reference: tests/conftest.py:1
Code reference: tests/test_gmail.py:1
Code reference: tests/test_auslesen.py:1
Code reference: tests/test_zuordnung.py:1

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**VERIFIED**

ADR-Umbenennung konsistent, Merge verlustfrei, F001 behoben, 381 Tests gruen.

## Geprüfte Dateien

- sha256:9711c2e79d242372695ff42df6337a101e1b8c617a2f0a6a64dff73161862d30  README.md
- sha256:f6adb5a8416d39b22329ba7dfeafeb3a899045eadc3b2003ed1aa67a38aad685  docs/abrufwege.md
- sha256:9c1d8215f94fc0040ec63f6212009fac27444f1e3308d448a4fdf02f634ec8ab  docs/adr/0035-abrufweg-je-anbieter.md
- sha256:2f32c20dd8f233b7c79ed069e6072d065123be81c59f60685fbde20a5826144e  docs/adr/README.md
- sha256:6a7014c9add41f4742cdcac7649ed6890b6ce29e4211a2ab6186d460dccfa770  docs/architektur.md
- sha256:1ba6f48870879f65eab1cea42cfda0ab9ad46bd3e6da56404391271ce2e9ecf6  docs/briefings/rechnungsabruf-anbieter.md
- sha256:27adf7dd14537068d45b1e897da5b7ebb8e1eae308ae6b4333160e721efa96c3  docs/specs/fast/rechnungsabruf-anbieter.md
- sha256:032ad1a0c6a3a222a8039b7e77de952621092d9ca7b96c23633e719573ceac5c  tests/conftest.py
- sha256:0adb5e88a93f93ad297f73fdfef6298a08b031f2ec26104409ae0bd0489d6f7e  tests/test_auslesen.py
- sha256:f80251cc51e70f23fccb5db2d6150b1ac49056d071de4a6078c547ac44bc61d6  tests/test_gmail.py
- sha256:7b191a650c00b131fe884b7868fa6ef3408a04f666596f2ee0013cd61989ae7a  tests/test_zuordnung.py

## Prüfbasis

- base: 2373386cb351322e4df5a52839940d5241e59a1e
- blob:ade0a347928fc8e3bfeac21cf0444de1dce563b3  README.md
- blob:525e14d63524fd01c8781b937f343b6b9a7caa44  docs/abrufwege.md
- blob:4d3c7ec8f51ef822c3ebffb6d01ddd84c6e28463  docs/adr/0035-abrufweg-je-anbieter.md
- blob:9e3d3c501fa9c3c0294393f0a005e436dfc2dd49  docs/adr/README.md
- blob:bee9d76bb47516b9fb9ed9e029e4ce49217f63bd  docs/architektur.md
- blob:848fe43805953748b1789f75bc8b84eae589484d  docs/briefings/rechnungsabruf-anbieter.md
- blob:0fcc5d2dfcd7a62cb27b8f187f691f4259da3051  docs/specs/fast/rechnungsabruf-anbieter.md
- blob:7f62311317d421590400aad428e9c9e00149ef62  tests/conftest.py
- blob:927c914347092c595f0eabade362cb851ddd4db5  tests/test_auslesen.py
- blob:0c512b7cb6cb7e2c85bea38767c03fb4abe14fd5  tests/test_gmail.py
- blob:a3753cc6c0f24bb62a34a8775432f690e7ee1185  tests/test_zuordnung.py
- fp:0f6a846a836eebc668b0d71a23d7153f85dcad1e73d83f6b4ac373ade93993c8  README.md
- fp:e6c51ab269dca2155e2621d3ebe8ebae9d76e649f405c2acf6e18e0f8c36339d  docs/abrufwege.md
- fp:d66cfd83e544fca3158d74741881e9128eb37120f685f75b98a65647e0a611c2  docs/adr/0035-abrufweg-je-anbieter.md
- fp:62773eef55fa846da172b9de69e11425ceabe77d3981abb4d3df1917f81bb622  docs/adr/README.md
- fp:189906c8410f8fa01bbc1ce5b57f583ee690ffffa54befdbe90d2e1857351f26  docs/architektur.md
- fp:b23fb3832e85e400c0c40e49d859514c21d783c74c8d8c424c13ee0173309871  docs/briefings/rechnungsabruf-anbieter.md
- fp:6303948c167f82e05a3fec181b729d8fe637529053a05ff650acb8f69d0f8223  docs/specs/fast/rechnungsabruf-anbieter.md
- fp:b6f4b1468185642b161d054f7b3beb18d80f32e44ade24e5eedf07a110a2d8fa  tests/conftest.py
- fp:14bedbbef06868bb3bc9f684543f28115f5223355b51f4f82ecd6c38903c8160  tests/test_auslesen.py
- fp:ec41c71cc85520accef406a7074ea3895ee8ffdf3ad6dad4e9840f2b032d34f2  tests/test_gmail.py
- fp:0b0e0e1c3501f1f91a10609401ebf0e1887959245f7ea4c7f57519491c8def2a  tests/test_zuordnung.py
