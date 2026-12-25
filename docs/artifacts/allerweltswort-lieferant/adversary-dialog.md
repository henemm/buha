# Adversary Dialog — allerweltswort-lieferant
Spec: docs/specs/fast/allerweltswort-lieferant.md
Datum: 2026-12-25 15:57

## Checkliste
- [x] **AC-1:** Konten „Musterstrom Business Center“ und „Notizblock“, Aussteller „Muster Inc. doing business as Notizblock“ liefert das Konto von „Notizblock“, nicht „Lieferant mehrdeutig“.
- [x] **AC-2:** Belegtext mit „Ihr Business-Konto“ und Aussteller ohne Treffer führt nicht über „business“ zu „Musterstrom Business Center“; nennt der Text „Notizblock“, gilt dessen Konto.
- [x] **AC-3:** Besteht ein Name nur aus Firmen-Beiwörtern („Online Business Group GmbH“), trifft der Aussteller „Online Business Group GmbH“ weiterhin dieses Konto.
- [x] **AC-4:** „Musterstrom Business Center“ wird über „Musterstrom“ weiter erkannt; Kürzel von „Musterstrom Business Center“ bleibt „MBC“ (#78 unverändert).
- [x] **AC-5:** Gesamtdurchlauf auf dem Server (werkzeuge/gesamt_messen.py im Betriebsordner) vorher/nachher: Ursache kommt nicht mehr vor, kein anderer Schritt schlechter, keine zusätzlichen falschen Konten; Zahlen bleiben auf dem Server. Ein Beleg, den die Messung einer fremden Buchung zuordnet, wird gesondert betrachtet. (nachgelagert)

## Dialog

### Runde 1
**Adversary:** Lauf `PYTHONPATH=src pytest tests/test_kontierung.py tests/test_hinweis.py tests/test_zuordnung.py`: 218 passed. Diff: nur kontierung.py (FIRMENBEIWOERTER, lieferantenwoerter, _erkenne exakt+unscharf, haeufige_woerter). Eigene Proben mit erfundenen Daten: AC-1 Konto Notizblock ohne mehrdeutig; AC-2 "Ihr Business-Konto" ohne Treffer -> unbekannt, mit "Notizblock" im Text -> dessen Konto; AC-3 Name nur aus Beiwörtern bleibt erkennbar (auch "Business Center" als eigener Name); AC-4 "Musterstrom AG" trifft, kuerzel = MBC, namenswoerter unveraendert.
**Implementierer:** Tests test_79_ac1..ac4 und haeufige_woerter-Test decken die Punkte ab; Fallback `woerter - FIRMENBEIWOERTER or woerter` sichert AC-3.

### Runde 2
**Adversary:** Rückwirkungen: Zuordnen nutzt weiter namenswoerter (zuordnung.py:84,225, unveraendert); eigene Wörter (kontierung.py:324) nutzen namenswoerter. Tippfehler-Runde (#77): "Musterstrmo Business" trifft Musterstrom. Länder-Gleichstand (#76): "Muster Business Germany" entscheidet Landesgesellschaft korrekt. Kürzel "MBC" als Aussteller trifft. Zwei Konten mit gleichem Beiwort ("Alpha/Beta Business Center"), Aussteller "Business Center": jetzt "Lieferant unbekannt" statt "mehrdeutig" (gewollt, kein Treffer über Beiwort). Leere Namen/"GmbH" -> leere Menge, kein Absturz. haeufige_woerter ignoriert Beiwörter. AC-5 nachgelagert, nicht prüfbar im Dialog, kein Grund für BROKEN.
**Implementierer:** Keine Gegenbelege; Verhaltensänderung Mehrdeutig->Unbekannt bei reinem Beiwort-Treffer entspricht der Spec.

Confirmation:
  AC: AC-1
  Code reference: src/belege/kontierung.py:213
  Evidence: exakte Runde zählt lieferantenwoerter; Probe liefert Notizblock
  Status: CONFIRMED

Confirmation:
  AC: AC-2
  Code reference: src/belege/kontierung.py:215
  Evidence: Beleg-Text "Business-Konto" ohne Treffer; mit Notizblock dessen Konto
  Status: CONFIRMED

Confirmation:
  AC: AC-3
  Code reference: src/belege/kontierung.py:177
  Evidence: Fallback auf namenswoerter bei leerem Rest
  Status: CONFIRMED

Confirmation:
  AC: AC-4
  Code reference: src/belege/kontierung.py:174
  Evidence: lieferantenwoerter = {musterstrom}; kuerzel unveraendert (kontierung.py:225) MBC
  Status: CONFIRMED

AC-5: nachgelagert, nicht prüfbar im Dialog.

## Herkunft der Vorbedingungen

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict

VERDICT: VERIFIED

Begründung: AC-1 bis AC-4 bewiesen (218 Tests grün, eigene Proben), keine Befunde; AC-5 nachgelagert.

## Geprüfte Dateien

- sha256:a08a32baa12aa43b8384e31caeac68aaa17381c5fd40d6e83ddc1bae6a2f1931  src/belege/kontierung.py

## Prüfbasis

- base: ce0b163e703d9baf46e8979e6f8bddea4c93309c
- blob:5bf0adb19ddc8e024a3bef65433c8bff91cef64f  src/belege/kontierung.py
- fp:045376306a5cbdc83e115eb8a750de8808a62389ee16646f6c5c8c2347f8e762  src/belege/kontierung.py
