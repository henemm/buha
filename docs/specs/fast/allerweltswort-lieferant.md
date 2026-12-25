# Spec: Allerweltswort im Namen eines anderen Lieferanten (#79)

Teil von #14, gefunden mit #51. Alle Beispiele erfunden.

## Problem
Ein Lieferant mit einem gewöhnlichen Firmen-Beiwort im Namen wird über dieses Wort im Beleg getroffen. Konten „Musterstrom Business Center“ und „Notizblock“, Aussteller „Muster Inc. doing business as Notizblock“: beide Konten haben einen Treffer („business“ bzw. „notizblock“), Gleichstand, Ergebnis „Lieferant mehrdeutig“. `ALLERWELTSWOERTER` kennt nur Rechtsformen, Länder und kurze Füllwörter.

## Lösung
Regel, kein Modell. In `kontierung.py` eine neue Menge `FIRMENBEIWOERTER` (business, online, center, centre, solutions, group, company, systems, holding; bewusst kurz, nur gewöhnliche Beiwörter ohne Eigennamen-Charakter). Neue Funktion `lieferantenwoerter(name)`: die Namenswörter ohne Firmen-Beiwörter; bleibt dabei nichts übrig, gelten die Namenswörter unverändert (Sicherung, damit ein Name wie „Online Business Group GmbH“ erkennbar bleibt). `_erkenne` (genaue und Tippfehler-Runde) und `haeufige_woerter` zählen mit `lieferantenwoerter`. Unverändert bleiben: `namenswoerter` (auch für Zuordnen und eigene Wörter), Kürzel-Bildung (#78), Hinweistext (`hinweis.FUELLWOERTER`).

Verworfene Alternative: Gleichstand über den Anteil getroffener Namenswörter entscheiden; wirkt breiter (auch auf Fälle von #76) und ist schwerer abzusichern.

## Acceptance Criteria
- **AC-1:** Konten „Musterstrom Business Center“ und „Notizblock“, Aussteller „Muster Inc. doing business as Notizblock“ liefert das Konto von „Notizblock“, nicht „Lieferant mehrdeutig“.
- **AC-2:** Belegtext mit „Ihr Business-Konto“ und Aussteller ohne Treffer führt nicht über „business“ zu „Musterstrom Business Center“; nennt der Text „Notizblock“, gilt dessen Konto.
- **AC-3:** Besteht ein Name nur aus Firmen-Beiwörtern („Online Business Group GmbH“), trifft der Aussteller „Online Business Group GmbH“ weiterhin dieses Konto.
- **AC-4:** „Musterstrom Business Center“ wird über „Musterstrom“ weiter erkannt; Kürzel von „Musterstrom Business Center“ bleibt „MBC“ (#78 unverändert).
- **AC-5:** Gesamtdurchlauf auf dem Server (werkzeuge/gesamt_messen.py im Betriebsordner) vorher/nachher: Ursache kommt nicht mehr vor, kein anderer Schritt schlechter, keine zusätzlichen falschen Konten; Zahlen bleiben auf dem Server. Ein Beleg, den die Messung einer fremden Buchung zuordnet, wird gesondert betrachtet. (nachgelagert)

## Betroffene Dateien
`src/belege/kontierung.py`, `tests/test_kontierung.py`.

## Scope
Erkennung des Lieferanten in `kontierung.py`; keine Änderung an Zuordnen, Daten, Archiv oder Oberfläche.

## Test Plan
Neue Tests `test_79_*` in `tests/test_kontierung.py` zuerst rot, dann grün; danach ganzer Lauf von `tests/test_kontierung.py`, `tests/test_hinweis.py`, `tests/test_zuordnung.py` und Gesamtdurchlauf auf dem Server.

## Definition of Done
Tests grün, Gesamtdurchlauf auf dem Server zeigt die Ursache nicht mehr, ausgeliefert und im Betriebsordner wirksam.
