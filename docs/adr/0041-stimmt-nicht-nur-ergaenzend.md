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
- **Falsche Zahlung:** Der tägliche Lauf bildet dieses Paar nicht wieder. Von Hand bleibt es möglich. Die Sperre gilt für jede Datei derselben Rechnung (gleiche Nummer, Aussteller, Betrag, Datum), auch im DATEV-Bestand, und bleibt, wenn die Datei danach zusätzlich als „Kein Beleg“ markiert wird. „Kein Beleg“ gilt nur für die markierte Datei: Ein Doppel derselben Rechnung darf an die Zahlung.
- **Mehrere Belege an einer Zahlung:** Eine Sammelzahlung stimmt nur als Ganzes, darum löst ein Einspruch sie ganz; die übrigen Belege sind danach frei. Hängen Mail und Datei derselben Rechnung an der Zahlung, löst „Kein Beleg“ nur den markierten Teil, „Falsche Zahlung“ beide.
- **Rücknahme:** stellt den vorherigen Stand her, je Zahlung ganz oder gar nicht. Ist über die Zahlung oder eine ihrer Rechnungen (jedes Exemplar mit gleicher Nummer, Aussteller, Betrag, Datum) inzwischen anders entschieden, bleibt sie, wie sie ist; nur die Marke am Beleg fällt weg. Trägt ein anderer Beleg derselben Zahlung noch „Kein Beleg“ oder ist die Datei zur Mail inzwischen als „Falsche Zahlung“ gelöst, gilt die alte Zuordnung wieder, sobald auch das zurückgenommen ist, gleich in welcher Reihenfolge. Mehrere Entscheidungen zum selben Beleg gehen einzeln zurück, die jüngste zuerst, jede nur einmal. Was jünger ist, entscheidet die laufende Nummer, nie die Uhrzeit.
- **Grenze der Rücknahme:** Exemplare einer Rechnung erkennt sie nur unter den archivierten Belegen, nicht unter Dateien, die allein im DATEV-Bestand liegen. Mail und Datei ohne lesbare Rechnungsnummer gelten nach dem Lösen als zwei Belege. Lag ein Doppel schon beim Lösen an einer anderen Zahlung, hindert auch sein späteres Umhängen die Rücknahme nicht.
- **Teilzahlungen (#384, Betreiber 28.12.2026: „nach Best Practise“):** Bekam eine Rechnung nach „Falsche Zahlung“ schon die nächste Teilzahlung, stellt die Rücknahme die gelöste Teilzahlung trotzdem wieder her, wenn alle geltenden Zuordnungen der Rechnung (jedes Exemplar) Teilzahlungen sind und ihre Summe zusammen mit allen Teilzahlungen, die dieselbe Entscheidung gelöst hat, in den Rechnungsbetrag passt. Diese Summe prüft sie auch, wenn ein anderes Exemplar schon beim Lösen an einer anderen Zahlung lag. Sonst, auch neben einer ganzen Zuordnung oder einer Deckung durch DATEV, bleibt sie sichtbar offen wie bisher. Alternative: die gelöste Teilzahlung immer offen lassen (sicherer, aber sie war dann auch von Hand nicht mehr zuzuordnen).
- **Deckung durch DATEV:** Eine als „Kein Beleg“ markierte Datei deckt keine Zahlung neu. Eine Deckung, die schon besteht, löst „Stimmt nicht“ nicht: Der Beleg liegt beim Steuerbüro, die Zahlung bleibt erledigt.
- **Laufsperre:** Wer „Stimmt nicht“ oder die Rücknahme aufruft (#377, #378), hält dabei die Laufsperre des Dienstes, damit kein gleichzeitiger Lauf nach dem alten Stand zuordnet.
- **Jüngere Entscheidung gilt:** Wird ein markierter Beleg von Hand zugeordnet, ist die Marke aufgehoben.

## Alternative

Die Zeile aus `zuordnung` entfernen und in ein Protokoll verschieben: weniger Änderungen an den Lesern, aber es löscht einen Eintrag, statt ihn zu ergänzen. Es kippt, wenn die Sicht über die geltenden Zeilen messbar zu langsam wird.

## Folgen

Ergänzt [ADR-0025](0025-beleg-zuordnen-per-klick.md) um das Lösen einer Zuordnung. Den Knopf in der Prüfansicht liefert #377, das Claude-Werkzeug (`buchung_stimmt_nicht`, `buchung_stimmt_nicht_zurueck`) kam mit #378.
