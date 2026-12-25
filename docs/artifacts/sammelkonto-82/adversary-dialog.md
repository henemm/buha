# Adversary Dialog — sammelkonto-82
Spec: docs/specs/fast/sammelkonto-82.md
Datum: 2026-12-25 19:56

## Checkliste
- [x] **AC-1:** Given ein erfundener Lieferant mit eigenem Personenkonto und mehreren Rechnungen dort, dazu eine seiner Rechnungen auf dem Sammelkonto „Diverse Lieferanten/Kreditoren“ mit gleichem Gegenkonto und Schlüssel / When die Gesamtprüfung läuft / Then zählt diese Rechnung im Buchungsvorschlag und im Quartalspaket als `uneinheitlich`, steht in `uneinheitlich` beider Schritte und nicht in den Abweichungen.
- [x] **AC-2:** Given dieselbe Rechnung auf dem Sammelkonto, aber mit anderem Gegenkonto als vorgeschlagen / When die Gesamtprüfung läuft / Then zählt sie als falsch mit der Ursache „Gegenkonto“ und ohne die Ursache „Personenkonto“.
- [x] **AC-3:** Given eine Rechnung, die das Steuerbüro auf ein anderes Personenkonto ohne „Diverse“ in der Beschriftung bucht als vorgeschlagen / When die Gesamtprüfung läuft / Then bleibt sie eine Abweichung „Personenkonto“ wie bisher.
- [x] **AC-4:** Given ein Ergebnis mit einem uneinheitlichen Fall / When der Bericht geschrieben wird / Then steht ein Abschnitt „Steuerbüro uneinheitlich“ je Schritt mit Dateiname und Werten, und die Quote des Schritts zählt den Fall nicht mit.

## Dialog

### Runde 1
**Adversary:** Versuche, den Fix zu brechen. Szenario A: Barbeleg auf Sammelkonto, Verrechnungskonto 3640 konfiguriert. Szenario B: dasselbe ohne Verrechnungskonto. Szenario C: Schritt Buchungsvorschlag mit demselben Barbeleg. Szenario D: Debitor-Seite. Dazu 97 Tests in tests/test_gesamt_messen.py und zwei Probe-Tests im Scratchpad (99 passed).
**Implementierer:** A: test_82_barbeleg_auf_sammelkonto_bleibt_privat belegt Ursache nur PRIVAT, nicht uneinheitlich, nicht offen. B: Probe zeigt Paket-offen "privat bezahlt, aber kein Verrechnungskonto eingerichtet", nicht uneinheitlich; richtig. C: Vorschlag bleibt uneinheitlich (BuHa schlägt Personenkonto 70101 vor, Sammelkonto 70000 gebucht); das ist spec-gemäß, weil dort kein Verrechnungskonto im Spiel ist. Kein Widerspruch. D: gesamt_schritte.py:228 prüft KREDITOREN oder DEBITOREN; die Debitor-Seite ist abgedeckt (per Lesen, kein eigener Test, LOW-Hinweis).

### Runde 2
**Adversary:** AC-Regression. AC-1 und AC-2 (beide Schritte parametrisiert) grün: gesamt_schritte.py:126-127 und :227-231. AC-3: Personenkonto ohne "divers" bleibt Abweichung (ist_sammelkonto nur an Beschriftung). AC-4: gesamt_messen.py:71-72 Abschnitt je Schritt; gesamt_daten.py:131 Feld. Randfall: Verrechnungskonto selbst im Personenkontobereich (70000+) würde den Fix umgehen; unüblich, kein Befund.
**Implementierer:** Alle 97 Tests grün, nichts sonst geändert (Fix 1 Zeile in werkzeuge/gesamt_schritte.py). Bestätigt.

## Herkunft der Vorbedingungen

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict

Finding:
  ID: F002
  Severity: LOW
  Category: edge_case
  Code reference: werkzeuge/gesamt_schritte.py:228
  Description: Debitor-Seite des Sammelkonto-Zweigs im Paket hat keinen eigenen Test.
  Spec requirement: AC-1 — Sammelkonto uneinheitlich
  Conflict: Nur per Code-Lesen abgedeckt, kein Fehlverhalten gefunden.
  Remediation: Optional Test mit "diverse Debitoren".

Confirmation:
  AC: AC-1
  Code reference: werkzeuge/gesamt_schritte.py:126
  Evidence: sammel nur bei anderem Konto und Sammel-Beschriftung; Urteil uneinheitlich, Eintrag in e.uneinheitlich; Paket Zeile 227-231; test_82_ac1 grün.
  Status: CONFIRMED

Confirmation:
  AC: AC-2
  Code reference: werkzeuge/gesamt_schritte.py:127
  Evidence: Personenkonto-Ursache entfällt, Gegenkonto/Schlüssel werden weiter verglichen; test_82_ac2 grün.
  Status: CONFIRMED

Confirmation:
  AC: AC-3
  Code reference: werkzeuge/gesamt_schritte.py:229
  Evidence: ohne Sammel-Beschriftung bleibt verglichen = soll, Ursache Personenkonto; test_82_ac3 grün.
  Status: CONFIRMED

Confirmation:
  AC: AC-4
  Code reference: werkzeuge/gesamt_messen.py:71
  Evidence: Abschnitt je Schritt mit Datei und Werten; Feld in werkzeuge/gesamt_daten.py:131; test_82_ac4 grün.
  Status: CONFIRMED

Confirmation:
  AC: AC-4
  Code reference: werkzeuge/gesamt_daten.py:131
  Evidence: Ergebnis.uneinheitlich je Schritt.
  Status: CONFIRMED

## Verdict
VERDICT: VERIFIED
Tests: 97 passed, 0 failed, 0 übersprungen

## Geprüfte Dateien

- sha256:6b6515a71192d544a88a6ed67c77a74cac90d4121dd89381cd02b6b172606fff  werkzeuge/gesamt_daten.py
- sha256:ed3fc46cbd69e0eba3e8b163a67a4f5e2937539c62b45c0a481f4ccc02cd89f8  werkzeuge/gesamt_messen.py
- sha256:0283dd71be57b5302e72b07d1f415075ee1bc75918e4667e9ba2c57012a65378  werkzeuge/gesamt_schritte.py

## Prüfbasis

- base: 4f85907b3f48e3c8a6f4167d41331cb6f317a805
- blob:c78a06648cc77ee133402c81437ae0ca1b50c159  werkzeuge/gesamt_daten.py
- blob:cfd8830a1293bf5c42d2a9793f4f2080bac6976f  werkzeuge/gesamt_messen.py
- blob:0b1564c7b8f130773a70ca56bc87865764ee5605  werkzeuge/gesamt_schritte.py
- fp:2a3044c571cb1cfc8d28480177341b8004d3dc1196b291f7f56c921fe70f6ffc  werkzeuge/gesamt_daten.py
- fp:c03bea9e8963c07fb648743e0d5a83fd3ed19f1467a8b654770d43a1b4841aaf  werkzeuge/gesamt_messen.py
- fp:83c91a33356cfd35083c80983fff8560554f368b7e42fdb15e30c366d2c9c6ed  werkzeuge/gesamt_schritte.py

## Geprüfte Dateien

- sha256:6b6515a71192d544a88a6ed67c77a74cac90d4121dd89381cd02b6b172606fff  werkzeuge/gesamt_daten.py
- sha256:ed3fc46cbd69e0eba3e8b163a67a4f5e2937539c62b45c0a481f4ccc02cd89f8  werkzeuge/gesamt_messen.py
- sha256:0283dd71be57b5302e72b07d1f415075ee1bc75918e4667e9ba2c57012a65378  werkzeuge/gesamt_schritte.py

## Prüfbasis

- base: 4f85907b3f48e3c8a6f4167d41331cb6f317a805
- blob:c78a06648cc77ee133402c81437ae0ca1b50c159  werkzeuge/gesamt_daten.py
- blob:cfd8830a1293bf5c42d2a9793f4f2080bac6976f  werkzeuge/gesamt_messen.py
- blob:0b1564c7b8f130773a70ca56bc87865764ee5605  werkzeuge/gesamt_schritte.py
- fp:2a3044c571cb1cfc8d28480177341b8004d3dc1196b291f7f56c921fe70f6ffc  werkzeuge/gesamt_daten.py
- fp:c03bea9e8963c07fb648743e0d5a83fd3ed19f1467a8b654770d43a1b4841aaf  werkzeuge/gesamt_messen.py
- fp:83c91a33356cfd35083c80983fff8560554f368b7e42fdb15e30c366d2c9c6ed  werkzeuge/gesamt_schritte.py
