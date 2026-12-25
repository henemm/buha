# Adversary Dialog — zuordnen-gleichwertig
Spec: docs/specs/fast/zuordnen-gleichwertig.md
Datum: 2026-12-25 15:34

## Checkliste
- [x] **AC-1:** Zwei USD-Rechnungen (gleicher Betrag, gleiches Datum), 30 Tage nach zwei Kartenzahlungen ausgestellt, werden paarweise zugeordnet (Regel `frueh`).
- [x] **AC-2:** Bei ungleicher Anzahl (2 Zahlungen und 1 Rechnung, oder 1 Zahlung und 2 Rechnungen) oder mit einem dritten Kandidaten wird nichts zugeordnet.
- [x] **AC-3:** Rechnungen mit verschiedenen Beträgen oder Ausstellern bilden keine gleichwertige Gruppe; nichts wird zugeordnet.
- [x] **AC-4:** Alle bestehenden Zuordnungstests bleiben grün; ein Einzelpaar in EUR verhält sich wie bisher.
- [ ] **AC-5 (nachgelagert):** Gesamtdurchlauf auf dem Server vorher/nachher: der Fall aus #51 ist zugeordnet, die Genauigkeit sinkt nicht. — NACHGELAGERT

## Dialog

### Runde 1
**Adversary:** Versucht, die Umsetzung mit eigenen Probeläufen (erfundene Daten) zu brechen: n=2, n=3, Gleichstand, gemischte Währungen, Kursband- und Fenstergrenzen, Aussteller-Normierung, gewohnter plus früher Kandidat, bereits vergebener Beleg.
**Implementierer:** Alle Fälle verhalten sich nach Spec. Beleg: `tests/test_zuordnung.py` 84 bestanden, Gesamtsuite 1962 bestanden, 0 fehlgeschlagen.

### Runde 2
**Adversary:** Befunde F001 (Testumgebung: Haupt-venv zeigt auf den Hauptstand, Lauf nur mit `PYTHONPATH=src` aussagekräftig, LOW) und F002 (EUR-Zahlung mit EUR- und USD-Rechnung gleichen Betrags im frühen Fenster bleibt offen, LOW).
**Implementierer:** F001 betrifft nur den Testaufruf. F002 ist eine bewusste Verschärfung: zwei gleich passende Rechnungen sind mehrdeutig, offen lassen ist der sichere Weg (nichts wird falsch zugeordnet).

Code reference: src/belege/zuordnung.py:82 (frühes Fenster auch für Fremdwährungen)
Code reference: src/belege/zuordnung.py:143 (Einzelpaare in Fremdwährung ausgeschlossen)
Code reference: src/belege/zuordnung.py:155 (`_gleichwertig`: Gruppe, Aussteller/Betrag/Währung, paarweise Reihenfolge)
Code reference: tests/test_zuordnung.py:895 (AC-1)
Code reference: tests/test_zuordnung.py:912 (AC-2)
Code reference: tests/test_zuordnung.py:930 (AC-3)
Code reference: tests/test_zuordnung.py:945 (AC-4)

## Herkunft der Vorbedingungen

Kein Sprachprofil konfiguriert; keine Tabelle angehängt.

## Verdict

VERDICT: VERIFIED

## Geprüfte Dateien

- sha256:17b398c0f777636456394f203d419a4a6af97bcc6a4fe73f81f07acbf9a431f9  src/belege/zuordnung.py
- sha256:3c0a68da67a6b6b71cc7a3e241f4801702700d89ae2334b1c5b25e33f1d8b042  tests/test_zuordnung.py

## Prüfbasis

- base: 94bfb48ba74550f75e7da1520852368b5305bfea
- blob:a29689e520420ac945a2eb449bf49066bd820aef  src/belege/zuordnung.py
- blob:520f221d2a1017f357184e2a99cdeaf6cc3fb839  tests/test_zuordnung.py
- fp:684fa2a905a7dae8198e54e4e925d7ba32d34b4ef3f6d487eb6a1939babbd0a4  src/belege/zuordnung.py
- fp:2a78f0c57864f91975b58873f64f8435178b789044333f936c93cc9adffbd208  tests/test_zuordnung.py
