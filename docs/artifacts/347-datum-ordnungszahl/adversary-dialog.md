# Adversary Dialog — 347-datum-ordnungszahl
Spec: docs/specs/fast/datum-englische-ordnungszahl.md
Datum: 2026-12-28 14:05

## Checkliste
- [x] **AC-1:** Given ein Beleg mit „30th November 2026“, „November 30th, 2026“, „1st December 2026“, „2nd …“ oder „3rd …“ / When `auslesen` ihn liest / Then ergibt sich das richtige Datum. — Beleg: 30th November 2026 -> 2026-11-30
- [x] **AC-2:** Given bisher gelesene Datumsformate / When `auslesen` sie liest / Then ergibt sich unverändert dasselbe Datum. — Beleg: unveraendert; bestehende Tests gruen
- [x] **AC-3:** Given der Server-Bestand (nur lesend) / When die DATEV-Deckung ohne und mit Korrektur berechnet wird / Then kommt mit Korrektur genau eine Deckung hinzu, sonst keine. — Beleg: ohne Korrektur 0, mit Korrektur genau 1 neue DATEV-Deckung
- [x] **AC-4:** Given die Korrektur ist ausgeliefert / When `belege zuordnen` läuft / Then steht die betroffene Zahlung nicht mehr unter den offenen Zahlungen. — Beleg: steht die Zahlung nicht mehr unter offenen Zahlungen

## Dialog

### Runde 1
**Adversary:** Beweise je Punkt. AC-1: 30th November 2026, November 30th, 2026, 1st/2nd/3rd December 2026 muessen das richtige Datum geben; Randfaelle 11th/12th/13th/21st, 1st quarter, Ordnungszahl ohne Monat, 30TH, Fliesstext-Falschtreffer. AC-2: alte Formate unveraendert. AC-3/AC-4: Servernachweis im Issue-Kommentar.
**Implementierer (selbst geprueft):**
- Tests: `pytest tests/test_auslesen.py tests/test_zuordnung.py` = 364 passed, 0 failed.
- AC-1: `auslesen._datum` liefert 30th November 2026 -> 2026-11-30; November 30th, 2026 -> 2026-11-30; 1st/2nd/3rd December 2026 -> 2026-12-01/02/03; 11th Nov, 21st Nov, Sept 3rd 2026 und 3rd Dec. 2026 korrekt.
- Randfaelle: `1st quarter 2026`, `Item 12th Mayhem 2026`, `Order 1st Marchesa 2026` -> None (Monatsname wird geprueft, kein Falschtreffer); `31st April 2026`, `0th May 2026` -> None (kein Absturz); `30th 2026`, `November 2026`, `the 5th of May 2026`, `30th, November 2026` -> kein Treffer. `30TH NOVEMBER 2026` -> None (Regex ohne re.I; Spec nennt nur Kleinschreibung st/nd/rd/th; LOW, kein Specbruch).
- AC-2: Diff f9ac941 aendert nur die Gruppe `(?:st|nd|rd|th)?` optional in zwei Alternativen, Gruppennummern gleich (g[6..11]); `30. November 2026`, `30 November 2026`, `November 30, 2026`, `30.11.2026`, `2026-11-30` unveraendert; bestehende Tests gruen.
- AC-3/AC-4: Issue-Kommentar 28.12.2026: ohne Korrektur 0, mit Korrektur genau 1 neue DATEV-Deckung; nach Auslieferung (f9ac941) steht die Zahlung nicht mehr unter offenen Zahlungen. Keine echten Daten im Kommentar.
Code reference: src/belege/auslesen.py:222
Code reference: tests/test_auslesen.py:1

### Runde 2
**Adversary:** Zweite Runde: Gibt es eine Regression bei Mehrfachtreffern oder Reihenfolge? Mischtext `12th March 2026 and 13.04.2026` -> `_datum` nimmt den ersten Treffer 2026-03-12 wie zuvor (erster Treffer gewinnt). Gruppenindizes g[15..17] (Format TT/MM/JJJJ) unveraendert, da nur nicht erfassende Gruppen ergaenzt wurden.
**Implementierer:** Bestaetigt durch Code und 364 gruene Tests; kein Befund.
Code reference: src/belege/auslesen.py:329

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**VERIFIED**

Alle 4 Punkte belegt; Tests 364 gruen; Randfaelle ohne Falschtreffer. Hinweis LOW: Grossschreibung 30TH wird nicht gelesen (ausserhalb Spec).

## Geprüfte Dateien

- sha256:b118416dbd8d17e8c21d222a9b4a82a67b92f52aabdc1e69be806e0964864564  src/belege/auslesen.py
- sha256:7c03e0d7766d6664f3543c9344074ce519572a7019ed685ecd90301fb8e9e30b  tests/test_auslesen.py

## Prüfbasis

- base: f9ac941fb92c115269224ba0faf77cc2c9e700bc
- blob:2613fb069975bde0246504e8e7d6cfdaed2176ba  src/belege/auslesen.py
- blob:06f4208e5e3cc616b76f2f1989e98a1c7379e105  tests/test_auslesen.py
- fp:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  src/belege/auslesen.py
- fp:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  tests/test_auslesen.py

## Geprüfte Dateien

- sha256:b118416dbd8d17e8c21d222a9b4a82a67b92f52aabdc1e69be806e0964864564  src/belege/auslesen.py
- sha256:7c03e0d7766d6664f3543c9344074ce519572a7019ed685ecd90301fb8e9e30b  tests/test_auslesen.py

## Prüfbasis

- base: f9ac941fb92c115269224ba0faf77cc2c9e700bc
- blob:2613fb069975bde0246504e8e7d6cfdaed2176ba  src/belege/auslesen.py
- blob:06f4208e5e3cc616b76f2f1989e98a1c7379e105  tests/test_auslesen.py
- fp:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  src/belege/auslesen.py
- fp:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  tests/test_auslesen.py

## Verdict
**VERIFIED**

Zwei Runden, alle Punkte belegt.

## Geprüfte Dateien

- sha256:b118416dbd8d17e8c21d222a9b4a82a67b92f52aabdc1e69be806e0964864564  src/belege/auslesen.py
- sha256:7c03e0d7766d6664f3543c9344074ce519572a7019ed685ecd90301fb8e9e30b  tests/test_auslesen.py

## Prüfbasis

- base: f9ac941fb92c115269224ba0faf77cc2c9e700bc
- blob:2613fb069975bde0246504e8e7d6cfdaed2176ba  src/belege/auslesen.py
- blob:06f4208e5e3cc616b76f2f1989e98a1c7379e105  tests/test_auslesen.py
- fp:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  src/belege/auslesen.py
- fp:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  tests/test_auslesen.py
