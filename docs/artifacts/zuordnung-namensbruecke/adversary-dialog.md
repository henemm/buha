# Adversary Dialog — zuordnung-namensbruecke
Spec: docs/specs/fast/zuordnung-namensbruecke.md
Datum: 2026-12-26 16:46

## Checkliste
- [x] **AC-1:** Given eine offene Zahlung „Bahn Vertrieb GmbH“ und genau ein freier Beleg „Bahn Fernverkehr AG“ mit gleichem Betrag in EUR, Belegdatum einen Tag vor dem Zahltag, sonst kein Beleg dieses Betrags / When `ordne_zu` läuft / Then entsteht das Paar mit Regel `eindeutig`. — Beleg: Runde
- [x] **AC-2:** Given wie AC-1, aber ein zweiter freier Beleg gleichen Betrags liegt im weiten Fenster (auch 300 Tage früher oder 30 Tage nach dem Zahltag) / When `ordne_zu` läuft / Then bleibt die Zahlung offen. — Beleg: Runde
- [x] **AC-3:** Given wie AC-1, aber eine zweite offene Zahlung gleichen Betrags passt im weiten Fenster zum Beleg / When `ordne_zu` läuft / Then bleiben beide offen. — Beleg: Runde
- [x] **AC-4:** Given wie AC-1, aber das Belegdatum liegt 5 Tage vor oder 1 Tag nach dem Zahltag, oder Beleg bzw. Zahlung ist nicht in EUR, oder die Art passt nicht (Gutschrift zu einer Ausgabe) / When `ordne_zu` läuft / Then entsteht kein Paar `eindeutig`. — Beleg: Runde
- [x] **AC-5:** Given zwei Dateien derselben Rechnung (gleiche Nummer, Aussteller, Empfänger, Betrag, Datum, Art) und eine passende Zahlung wie AC-1 / When `ordne_zu` läuft / Then entsteht genau ein Paar `eindeutig` mit der kleinsten Kennung. — Beleg: Runde
- [x] **AC-6:** Given eine Zahlung hat schon nach den bisherigen Regeln (Nummer, Name, Zahlungsdienst, früh, gleichwertig) einen Beleg / When `ordne_zu` läuft / Then ist das Ergebnis dieser Zahlung unverändert; alle bisherigen Tests bleiben grün. — Beleg: Runde
- [x] **AC-7:** Given ein gespeichertes Paar mit Regel `eindeutig` zwischen Bankname „Abo App“ und Aussteller „Beispiel Software GmbH“ / When ein späterer Lauf eine Zahlung „Abo App“ mit einem Beleg „Beispiel Software GmbH“ gleichen Betrags im Fenster sieht, auch wenn ein zweiter Beleg gleichen Betrags eines anderen Ausstellers im weiten Fenster liegt / Then ordnet `ordne_zu` sie per Namensbrücke (Regel `name`) zu, weil `bestaetigte()` das Paar liefert. — Beleg: Runde
- [x] **AC-8:** Given eine offene Zahlung ohne Archiv-Beleg und genau eine passende Bestandsdatei wie AC-1 / When `belege zuordnen` mit Bestand läuft / Then steht die Zahlung in `datev_deckung`; konkurriert ein Archiv-Beleg gleichen Betrags im weiten Fenster, bleibt sie offen. — Beleg: Runde
- [x] **AC-9:** Given Kontoblatt, Finom-CSV und Beleg-ZIP mit zwei Dateien derselben Rechnung, und die Zuordnung wählt die andere Datei als die Wahrheit / When `zuordnung_messen.py` misst / Then zählt das Paar als richtig, nicht als falsch; zwei verschiedene Rechnungen ohne Rechnungsnummer bleiben falsch. — Beleg: Runde
- [ ] **AC-10 (nachgelagert):** Given der ausgelieferte Stand auf dem Server / When `zuordnung_messen.py` am Bestand misst / Then Genauigkeit mindestens 98 % und weniger offene Zahlungen als die Nulllinie (Zahlen nur im Server-Prüfordner, Beleg per `workflow.py nachweis` qualitativ). — NACHGELAGERT

## Dialog

### Runde 1
**Adversary:** (a) Wird die Währung der Zahlung geprüft? (b) Fenstergrenzen und Vorzeichen? (c) Dubletten/kleinste Kennung/Dublette als Konkurrent? (e) Fremdwährung/Sammel unverändert?
**Implementierer:** (a) zahlungen() filtert Completed+EUR (zuordnung.py:47-49), _eindeutig nutzt zahlungen(); Beleg-EUR in Zeile 144. Test test_168_ac4 (Zahlung USD) rot->grün. (b) tage = Zahltag - Belegdatum; Probe: Beleg 60 Tage nach Zahltag stört (offen), 61 nicht; 365 vor stört, 366 nicht; enger 0..3, 4/-1 ohne Paar. (c) _einzeln entfernt Dubletten vor weit-Zählung: Probe zwei Dateien gleicher Nummer -> B1a; mit dritter anderer Rechnung -> offen; ist eine Dublette vergeben, gilt Rechnung vergeben -> []. Volle Suite: 2252 passed, 1 skipped, 3 failed (test_ocr, PIL fehlt im fremden venv, unabhängig).
Code reference: src/belege/zuordnung.py:130

### Runde 2
**Adversary:** (d) ordne_datev_zu mit Archiv-Konkurrenz; (f) Messwerkzeug gleich(); Brücke AC-7; Randfall: Fremdwährungsbeleg gleichen Zahlenwerts als Konkurrent; bereits vergebener Beleg als Konkurrent.
**Implementierer:** (d) ordne_datev_zu ruft ordne_zu mit [*belege,*bestand] (zuordnung.py:147-153); test_168_ac8 beide Fälle grün. (f) gleich() nutzt _einzeln auf zwei Belegen; ohne Rechnungsnummer wird nicht zusammengefasst -> falsch (zuordnung_messen.py:160, Test AC-9). AC-7: bestaetigte() SQL enthält 'eindeutig' (zuordnung.py:465). Randfälle: USD-Beleg gleichen Zahlenwerts im weiten Fenster blockiert (konservativ, kein Fehlgriff); bereits vergebener Beleg zählt nicht als Konkurrent (Spec: nur freie Belege) -> LOW, Spec-Klarstellung nötig, kein Bruch.
Code reference: werkzeuge/zuordnung_messen.py:160

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**VERIFIED**

AC-1..9 belegt durch Tests und Proben; AC-10 nachgelagert (Server). Befund LOW: Spec-Klarstellung (USD-Beleg als Konkurrent; vergebener Beleg kein Konkurrent). qa_gate --run scheitert im Worktree (Exit 127, kein .venv); Suite stattdessen direkt: 2252 passed, 3 failed (PIL fehlt), 1 skipped.

## Geprüfte Dateien

- sha256:9cbda19284b356925903ad3b5ce4343139a14b69f8a3fd8ce900f5461f8975e9  src/belege/zuordnung.py
- sha256:d8d7bf9141ab739f034b8f263475a69df9dddf246f1a7e2d85ef93a8023b7367  werkzeuge/zuordnung_messen.py

## Prüfbasis

- base: e526e4cc69e9f20fe9049c6caec40b9032928a9f
- blob:7fc744bbb4181dbd64ed7c272b1e44e7c0015221  src/belege/zuordnung.py
- blob:c17287f9e692123b87f44cddf53a3eb634526b5e  werkzeuge/zuordnung_messen.py
- fp:f05e741c269c6e1a5ca5058c9b440d224ba36d7c6a7661d4a7a182bd6142bcc0  src/belege/zuordnung.py
- fp:99810ad55c01209ef4412e1a0f131e2dd004e08d2b661de9e5c3d63f9224551c  werkzeuge/zuordnung_messen.py
