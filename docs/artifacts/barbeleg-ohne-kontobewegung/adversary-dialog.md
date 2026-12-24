# Adversary Dialog — barbeleg-ohne-kontobewegung
Spec: docs/specs/fast/barbeleg-erkennen.md
Datum: 2026-12-24 16:59

## Checkliste
- [x] **AC-1:** Given erfundene Belegtexte „Café Erfunden, 3,50 €, 7 %, Bar bezahlt“, „Zahlungsart: Bar“, „Zahlungsweise: Barzahlung“ und „Betrag bar erhalten“ / When `bar_bezahlt` prüft / Then ist jeder ein Barbeleg.
- [x] **AC-2:** Given Texte „Barcode 4006381333931“, „Überweisung oder Barzahlung möglich“, „Barzahlung nicht möglich“, „bargeldlos“ und eine Rechnung ohne Zahlungsart / When `bar_bezahlt` prüft / Then ist keiner ein Barbeleg.
- [x] **AC-3:** Given ein erfundener Barbeleg eines bekannten Lieferanten, noch ohne Entscheidung / When `belege kontieren` läuft / Then steht er in `bezahlung` mit privat 1 und `gebuchte` liefert privat = 1.
- [x] **AC-4:** Given derselbe Beleg, dessen Markierung der Betreiber danach zurücknimmt (`setze_privat` False) / When `belege kontieren` erneut läuft / Then bleibt er unmarkiert (keine neue Zeile).
- [x] **AC-5:** Given ein Barbeleg, der schon eine Entscheidung hat / When `belege kontieren` läuft / Then ändert sich nichts an `bezahlung`.
- [x] **AC-6:** Given ein Beleg ohne Barhinweis / When `belege kontieren` läuft / Then entsteht keine Zeile in `bezahlung` und die Buchung bleibt Aufwand an Kreditor.
- [x] **AC-7:** Given ein erkannter Barbeleg (Aufwand 6805, 3,50 €) und `verrechnungskonto = 1350` / When das Quartalspaket entsteht / Then steht im Stapel Soll 6805 an 1350 statt an den Kreditor (Buchung wie bei „privat bezahlt“).
- [x] **AC-8:** Given ein Debitor-Beleg mit Barhinweis / When `belege kontieren` läuft / Then wird nichts markiert.
- [x] **AC-9:** Given eine `buchungen.sqlite` aus altem Stand ohne Tabelle `bezahlung` / When `belege kontieren` läuft / Then läuft es ohne Fehler und legt die Tabelle an.

## Dialog

### Runde 1
**Adversary:** BROKEN. F001 „Zahlungsart: Barzahlung nicht möglich“ / „Bar oder Überweisung“ / „Bar-Code“ trafen fälschlich 
Code reference: src/belege/erkennung.py:111
. F002 umbrochenes „Überweisung oder\nBarzahlung“ und Optionsliste trafen
Code reference: src/belege/erkennung.py:113
. F003 Verneinungen „nicht\nbar bezahlt“, „nicht in bar bezahlt“, „bezahlt in bar nicht möglich“ trafen
Code reference: src/belege/erkennung.py:110
. F004 „kann bar bezahlt werden“. AC-3 bis AC-9 bewiesen: Einmal-setzen per NOT EXISTS in einer Transaktion 
Code reference: src/belege/buchungen.py:228
, Debitor-Ausschluss 
Code reference: src/belege/cli.py:315
, entschiedene Belege ausgeschlossen
Code reference: src/belege/cli.py:308
, Altdatenbank ohne Tabelle
Code reference: src/belege/buchungen.py:33
, Aufrufer von speichere unverändert
Code reference: src/belege/buchungen.py:214
.
**Implementierer:** Erst 9 neue rote Tests, dann Muster in drei Teile mit eigenen Ausschlüssen
Code reference: src/belege/erkennung.py:110-113
, „werden“ als Angebot ausgeschlossen (Tech-Lead-Entscheidung). 540 Tests grün.

### Runde 2
**Adversary:** BROKEN. F005 Windows-Zeilenenden (CRLF/CR) ließen „Zahlungsart: Bar“ und „Barzahlung“-Zeile nicht treffen
Code reference: src/belege/erkennung.py:111-113
.
**Implementierer:** 5 neue rote Tests (CRLF, CR, „Zahlart: Bar“), Normalisierung `re.sub(r"\r\n?", "\n", text)` in bar_bezahlt
Code reference: src/belege/erkennung.py:122
, „Zahlart“ als Feldname. 547 Tests grün.

### Auto-Nachprüfung
**Adversary:** F001 bis F005 behoben, keine Rückschritte, keine neuen Befunde; Tests 547 grün.

## Herkunft der Vorbedingungen

Alle Belegtexte sind erfundene Testtexte aus den Tests (tests/test_erkennung.py, tests/test_cli.py); keine Vorbedingung stammt aus echten Daten.

Code reference: src/belege/erkennung.py:119
Code reference: src/belege/cli.py:315
Code reference: src/belege/buchungen.py:228

## Verdict

VERDICT: VERIFIED

## Geprüfte Dateien

- sha256:00cac134a3a5d054ae930084309436fc48e846f42dec750b186962a189012cca  src/belege/buchungen.py
- sha256:b966feeb7fbc9905e7af5b6cc23d4bd5d0dee5a796c3d2bd4f0221081045e422  src/belege/cli.py
- sha256:f2529a5fc96bad747002c123eb71f50d39ca02cec406373c59bf4cbbca7270a1  src/belege/erkennung.py

## Prüfbasis

- base: e749058cc856691b8b24e746063f3b276d2854cc
- blob:bd1fc249270eef77e8789c0c7b3b1304b29f1f8d  src/belege/buchungen.py
- blob:f71da730a472010940bfa73e71327f1aafa95232  src/belege/cli.py
- blob:fbe0d98324493d6ac7b8787095ff938ee65ce9b1  src/belege/erkennung.py
- fp:303ef300e35d6363fd17fab0961368b4988c2671be799618ba3e4529274c9c56  src/belege/buchungen.py
- fp:76703f44de604f25c615eea028bc2b3545402914471510db2e924d611e06ffba  src/belege/cli.py
- fp:b71344a208998c7f0eba9e55e9fc8a532629a6919023e86fb1d756be4f8bfd5a  src/belege/erkennung.py

## Geprüfte Dateien

- sha256:00cac134a3a5d054ae930084309436fc48e846f42dec750b186962a189012cca  src/belege/buchungen.py
- sha256:b966feeb7fbc9905e7af5b6cc23d4bd5d0dee5a796c3d2bd4f0221081045e422  src/belege/cli.py
- sha256:f2529a5fc96bad747002c123eb71f50d39ca02cec406373c59bf4cbbca7270a1  src/belege/erkennung.py

## Prüfbasis

- base: e749058cc856691b8b24e746063f3b276d2854cc
- blob:bd1fc249270eef77e8789c0c7b3b1304b29f1f8d  src/belege/buchungen.py
- blob:f71da730a472010940bfa73e71327f1aafa95232  src/belege/cli.py
- blob:fbe0d98324493d6ac7b8787095ff938ee65ce9b1  src/belege/erkennung.py
- fp:303ef300e35d6363fd17fab0961368b4988c2671be799618ba3e4529274c9c56  src/belege/buchungen.py
- fp:76703f44de604f25c615eea028bc2b3545402914471510db2e924d611e06ffba  src/belege/cli.py
- fp:b71344a208998c7f0eba9e55e9fc8a532629a6919023e86fb1d756be4f8bfd5a  src/belege/erkennung.py
