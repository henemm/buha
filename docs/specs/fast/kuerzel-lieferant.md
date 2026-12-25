# Spec: Kürzel statt ausgeschriebenem Lieferantennamen (#78)

Teil von #14, gefunden mit #51. Alle Beispiele erfunden.

## Problem
Der Beleg nennt den Lieferanten mit Kürzel, das Kontoblatt schreibt den Namen aus. Kontoblatt „Muster Werke GmbH“, Beleg „MW Service AG“ ergibt „Lieferant unbekannt“, weil das Kürzel mit zwei Buchstaben nie als Namenswort zählt und keine gemeinsamen Wörter da sind.

## Lösung
In `kontierung.schlage_vor` gibt es nach der genauen und der Tippfehler-Runde eine dritte Runde, nur wenn bis dahin nichts gefunden wurde. `kuerzel(name)` bildet aus den Anfangsbuchstaben der Namenswörter (zwei bis vier Wörter, ohne Rechtsformen und Füllwörter) das Kürzel („Muster Werke GmbH“ → „MW“). Steht genau dieses Kürzel groß geschrieben als ganzes Wort im Aussteller, trifft das Konto. Ein solcher Treffer setzt `Vorschlag.unscharf`: nie „sicher“, höchstens „wahrscheinlich“. Rechtsformen („AG“, „KG“ …) zählen nie als Kürzel. Der Belegtext zählt für das Kürzel nicht (zu viele Zufallstreffer). Gelernt aus Bestätigungen wird weiter über die bekannte Schreibweise des Ausstellers (#2), das ist schon vorhanden.

## Acceptance Criteria
- **AC-1:** Kontoblatt „Muster Werke GmbH“, Aussteller „MW Service AG“ liefert das Konto ohne Gründe; Stufe „wahrscheinlich“, auch mit Regel des Lieferanten nie „sicher“.
- **AC-2:** Das Kürzel gilt nur groß geschrieben und als ganzes Wort; „Mw-Service“ (klein) und „MWS Service“ (Teil eines Worts) treffen nicht; „AG“ als Kürzel von „Alpha Gamma“ trifft nie.
- **AC-3:** Haben zwei Konten dasselbe Kürzel, gibt es „Lieferant mehrdeutig“.
- **AC-4:** Ein genauer Namenstreffer (auch im Belegtext) geht dem Kürzel vor.
- **AC-5:** Namen mit nur einem Wort haben kein Kürzel.
- **AC-6:** Gesamtdurchlauf auf dem Server (werkzeuge/gesamt_messen.py im Betriebsordner) vorher/nachher: Ursache kommt nicht mehr vor, kein anderer Schritt schlechter, keine zusätzlichen falschen Konten; Zahlen bleiben auf dem Server.

## Betroffene Dateien
`src/belege/kontierung.py`, `tests/test_kontierung.py`.

## Scope
Erkennung des Lieferanten in `kontierung.py` samt Stufe; keine Änderung an Daten, Archiv oder Oberfläche.

## Test Plan
Neue Tests `test_78_*` in `tests/test_kontierung.py` zuerst rot, dann grün; danach ganzer Lauf von `tests/test_kontierung.py` und Gesamtdurchlauf auf dem Server.

## Definition of Done
Tests grün, Gesamtdurchlauf auf dem Server zeigt die Ursache nicht mehr, ausgeliefert und im Betriebsordner wirksam.
