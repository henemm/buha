# ADR-0041: „Stimmt nicht“ zu einer Buchung, gespeichert nur als Ergänzung

- **Status:** gilt
- **Datum:** 2026-12-28
- **Quelle:** Issue #375 (Epic #367); Oberfläche folgt mit #377, Claude-Werkzeug mit #378
- **Entscheidung von:** Betreiber (dass es den Weg gibt, 28.12.2026), Umsetzung Tech Lead

## Kontext

Eine Buchung zum Prüfen ließ sich nur bestätigen. Ist der Beleg gar keiner (Werbung, Doppel, Mail ohne Rechnung) oder hängt er an der falschen Zahlung, blieb er für immer offen. [ADR-0025](0025-beleg-zuordnen-per-klick.md) sah das Lösen einer Zuordnung ausdrücklich nicht vor. Archiv, Manifest und vorhandene Zeilen in `zuordnung` dürfen sich nicht ändern (GoBD).

## Entscheidung

- **Zwei Gründe:** „Kein Beleg“ markiert den Beleg und löst seine Zuordnungen; „Falsche Zahlung“ löst nur die Zuordnungen, der Beleg bleibt prüfbar.
- **Nur ergänzen:** Beides steht als neue Zeile in der Tabelle `einspruch` (`daten/bewegungen.sqlite`), die Rücknahme als Gegenzeile. Je Beleg und je Paar gilt die jüngste Zeile. Trigger verbieten Ändern, Löschen und Ersetzen. `zuordnung`, Archiv und Manifest bleiben, wie sie sind.
- **Wirkung beim Lesen:** Alle Leser öffnen die Datenbank über `zuordnung.lesend` (oder `zuordnung.Speicher`) und sehen unter dem Namen `zuordnung` nur geltende Paare. Wer neu auf die Tabelle zugreift, nimmt denselben Weg.
- **Kein Beleg** fehlt in „Buchungen zum Prüfen“, im Paket ans Steuerbüro, in allen Vorschlägen und im täglichen Zuordnen. War er schon übergeben, nennt die Anleitung des nächsten Pakets ihn als geändert („heute kein Beleg“).
- **Falsche Zahlung:** Der tägliche Lauf bildet dieses Paar nicht wieder. Von Hand bleibt es möglich.
- **Mehrere Belege an einer Zahlung:** Eine Sammelzahlung stimmt nur als Ganzes, darum löst ein Einspruch sie ganz; die übrigen Belege sind danach frei. Hängen Mail und Datei derselben Rechnung an der Zahlung, löst „Kein Beleg“ nur den markierten Teil, „Falsche Zahlung“ beide.
- **Rücknahme:** stellt den vorherigen Stand her. Ist die Zahlung inzwischen anders erledigt, bleibt sie, wie sie ist; nur die Marke am Beleg fällt weg.
- **Jüngere Entscheidung gilt:** Wird ein markierter Beleg von Hand zugeordnet, ist die Marke aufgehoben.

## Alternative

Die Zeile aus `zuordnung` entfernen und in ein Protokoll verschieben: weniger Änderungen an den Lesern, aber es löscht einen Eintrag, statt ihn zu ergänzen. Es kippt, wenn die Sicht über die geltenden Zeilen messbar zu langsam wird.

## Folgen

Ergänzt [ADR-0025](0025-beleg-zuordnen-per-klick.md) um das Lösen einer Zuordnung. Bis #377 gibt es in BuHa noch keinen Knopf dafür.
