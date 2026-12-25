# Spec: Tippfehler im Lieferantennamen (#77)

Teil von #14, gefunden mit #51. Alle Beispiele erfunden.

## Problem
Namenswörter des Kontoblatts müssen buchstabengenau im Beleg stehen. Kontoblatt „Musterwrek“ und Beleg „Musterwerk Inc.“ ergeben „Lieferant unbekannt“.

## Lösung
In `kontierung._erkenne` gibt es eine zweite, tolerante Runde. Sie läuft nur, wenn die genaue Runde (Aussteller, dann Belegtext) nichts findet. Ein Namenswort ab sieben Buchstaben zählt auch mit genau einer Abweichung (ein Buchstabe ersetzt, eingefügt, fehlend oder zwei vertauscht). Ein solcher Treffer setzt `Vorschlag.unscharf`; `stufe` macht daraus nie „sicher“, höchstens „wahrscheinlich“.

## Acceptance Criteria
- **AC-1:** Kontoblatt „Musterwrek GmbH“, Beleg „Musterwerk Inc.“ (auch ein Buchstabe zu viel oder fehlend) liefert das Konto und keine Gründe; die Stufe ist „wahrscheinlich“.
- **AC-2:** Auch mit Regel des Lieferanten (Vorgabe) ist die Stufe bei einem Tippfehler-Treffer nie „sicher“; bei genauer Schreibweise bleibt sie „sicher“.
- **AC-3:** Namenswörter bis sechs Buchstaben und Wörter mit zwei Abweichungen treffen weiter nicht („Lieferant unbekannt“).
- **AC-4:** Ein genauer Treffer im Belegtext geht dem Tippfehler-Treffer im Aussteller vor.
- **AC-5:** Treffen in der toleranten Runde zwei verschiedene Konten (erfunden: „Musterwerk“ und „Musterwerf“ im Kontoblatt), gibt es keinen Vorschlag, sondern „Lieferant mehrdeutig“ wie bei genauen Treffern.
- **AC-6:** Gesamtdurchlauf auf dem Server (werkzeuge/gesamt_messen.py im Betriebsordner) vorher/nachher: Ursache kommt nicht mehr vor, kein anderer Schritt schlechter, insbesondere keine zusätzlichen falschen Konten beim Buchungsvorschlag; Zahlen bleiben auf dem Server.

## Betroffene Dateien
`src/belege/kontierung.py`, `tests/test_kontierung.py`.

## Scope
Eine Funktion in `kontierung.py` (Erkennung des Lieferanten) samt Stufe; keine Änderung an Daten, Archiv oder Oberfläche.

## Test Plan
Neue Tests in `tests/test_kontierung.py` (`test_77_*`) zuerst rot, dann grün; danach der ganze Lauf von `tests/test_kontierung.py` und Gesamtdurchlauf auf dem Server.

## Definition of Done
Tests grün, Gesamtdurchlauf auf dem Server zeigt die Ursache nicht mehr, ausgeliefert und im Betriebsordner wirksam.
