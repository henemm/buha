# Mini-Spec: Zuordnen: gleichwertige späte Rechnungen paarweise zuordnen

Issue: #75 (wieder geöffnet, Epic #14). Workflow: `zuordnen-gleichwertig`, Fast Track.

## Problem und Ziel

Zwei Rechnungen in Fremdwährung (gleicher Betrag, gleiches Datum), erst Wochen nach den zwei Kartenzahlungen ausgestellt, blieben offen: (1) das frühe Fenster (`VOR_WEIT`, 60 Tage) galt nur für EUR; (2) jede Zahlung hatte zwei passende Rechnungen und umgekehrt, die Regel verlangte genau einen Kandidaten. Danach finden solche Paare ihre Zahlung.

## Festlegungen (Entscheidung Tech Lead, technisch)

1. Das frühe Fenster gilt auch für Währungen in `KURS`, mit derselben Betragstoleranz (Kursband) wie bisher.
2. **Gleichwertige Gruppe:** n Zahlungen und n Rechnungen, alle Rechnungen mit gleichem Aussteller, Betrag, Währung; jede Zahlung passt (Regel `frueh`) zu jeder Rechnung, keine hat einen weiteren Kandidaten (gewohnt oder früh). Dann werden sie in zeitlicher Reihenfolge paarweise zugeordnet (Zahltag aufsteigend zu Belegdatum aufsteigend, bei Gleichstand nach Kennung). Das Paar ist vertauschbar, die Regel heißt `frueh`.
3. Bei ungleicher Anzahl oder weiteren Kandidaten bleibt alles offen. Genau ein Kandidat je Seite (n = 1) bleibt wie bisher.

## Klarstellungen (Tech Lead, 2026-12-25)

- Das frühe Fenster für Währungen in `KURS` gilt nur innerhalb einer gleichwertigen Gruppe mit n ≥ 2. Ein Einzelpaar in Fremdwährung bleibt wie bisher (`test_145_ac2` bleibt unverändert); EUR-Einzelpaare behalten das frühe Fenster (#75).

## Scope

`src/belege/zuordnung.py` (`_regel`, `_paare`, rund 20 Zeilen), Tests in `tests/test_zuordnung.py` (erfundene Beispiele). Keine neuen Abhängigkeiten, Berechtigungen oder Einstellungen.

## Acceptance Criteria

- **AC-1:** Zwei USD-Rechnungen (gleicher Betrag, gleiches Datum), 30 Tage nach zwei Kartenzahlungen ausgestellt, werden paarweise zugeordnet (Regel `frueh`).
- **AC-2:** Bei ungleicher Anzahl (2 Zahlungen und 1 Rechnung, oder 1 Zahlung und 2 Rechnungen) oder mit einem dritten Kandidaten wird nichts zugeordnet.
- **AC-3:** Rechnungen mit verschiedenen Beträgen oder Ausstellern bilden keine gleichwertige Gruppe; nichts wird zugeordnet.
- **AC-4:** Alle bestehenden Zuordnungstests bleiben grün; ein Einzelpaar in EUR verhält sich wie bisher.
- **AC-5 (nachgelagert):** Gesamtdurchlauf auf dem Server vorher/nachher: der Fall aus #51 ist zugeordnet, die Genauigkeit sinkt nicht.

## Test Plan

Unit-Tests in `tests/test_zuordnung.py` mit erfundenen Beispielen, zuerst rot: AC-1 (USD-Paar), AC-2 (ungleiche Anzahl, dritter Kandidat), AC-3 (verschiedene Beträge/Aussteller), AC-4 (bestehende `test_75_*` und Gesamtsuite). AC-5 per `werkzeuge/gesamt_messen.py` auf dem Server.

## Definition of Done

Build und Tests grün, Fall aus #51 im Gesamtdurchlauf zugeordnet, Genauigkeit unverändert, PR gemergt, Server aktualisiert, Dienste neu gestartet, Issue geschlossen.
