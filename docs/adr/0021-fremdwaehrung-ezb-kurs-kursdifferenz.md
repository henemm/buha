# ADR-0021: Fremdwährung zum EZB-Referenzkurs, Differenz als Kursdifferenz-Buchung

- **Status:** gilt
- **Datum:** 2026-12-25
- **Quelle:** Issue #140 (Epic #14, entstanden aus #137; baut auf der Fremdwährungs-Zuordnung aus dem Vorgängerprojekt auf, siehe `sonderfall-fremdwaehrung.md`)
- **Entscheidung von:** Tech Lead (Vorgabe des Leitstands)

## Kontext

Seit der Fremdwährungs-Zuordnung aus dem Vorgängerprojekt steht ein Fremdwährungsbeleg im Quartalspaket mit dem Betrag der zugeordneten Zahlung. Das Steuerbüro rechnet aber den Belegbetrag zum Referenzkurs der EZB am Belegtag um und bucht die Differenz zur Zahlung als Kursdifferenz. Ohne dieselbe Rechnung weicht das Paket von der Buchhaltung des Steuerbüros ab.

## Entscheidung

Das Paket rechnet Fremdwährungsbelege mit dem EZB-Referenzkurs des Belegtags (fehlt der Tag in der Datei, gilt der letzte Tag davor) in Euro, auf ganze Cent kaufmännisch gerundet. Die Differenz zur zugeordneten Zahlung wird als eigener Posten auf `[datev] kursdifferenzkonto` gebucht (Gegenkonto: Personenkonto des Lieferanten, gleiche Belegnummer). Fehlt das Konto bei einer Differenz, bricht das Erzeugen ab (wie ADR-0018). Ohne Kurs oder ohne Zahlung bleibt der Beleg offen mit eigenem Grund. Die Kurse kommen aus der öffentlichen EZB-Datei, per `urllib` geladen und lokal abgelegt, ohne neue Abhängigkeit.

Ein einziges Konto genügt: Im DATEV-Bestand führt das Steuerbüro nur „Aufwendungen aus Währungsumrechnungen“ und bucht Kursgewinne im Haben desselben Kontos (geprüft am Bestand, nur lesend, ohne Zahlen im Repo). Soll und Haben folgen der Richtung des Belegpostens: Zahlt man bei einer Lieferantenrechnung mehr als den EZB-Betrag, steht das Kursdifferenzkonto im Soll (Verlust); bei einer Kundenrechnung heißt eine höhere Zahlung Gewinn, das Konto steht im Haben. Eine niedrigere Zahlung und eine Gutschrift kehren die Richtung jeweils um. Bei einem privat bezahlten Beleg bucht auch die Kursdifferenz gegen das Verrechnungskonto, weil die Zahlung über dieses Konto lief. Gemessen wird nur lesend mit der Kursdatei im Daten-Ordner der Messung; dort lädt nichts nach.

Das hebt die Grenze „Tageskurse von außen“ aus der Spec `sonderfall-fremdwaehrung.md` auf; das Kursband für die Zuordnung bleibt.

## Alternative

Weiter den Zahlbetrag als Paketbetrag nehmen (Stand der Zuordnung aus dem Vorgängerprojekt): einfacher, aber abweichend vom Steuerbüro und ohne Kursdifferenz in den Büchern.

## Folgen

Die Einrichtung braucht `kursdifferenzkonto` (Server: aus dem Kontoblatt des Steuerbüros). Der Kursabruf braucht Netz; ohne bleibt der Beleg offen. Grenze: Der Snapshot der Gesamtprüfung führt keine eigene Spalte `kursdifferenz`; Sammel- und Teilzahlungen bleiben außen vor.

Kleine Cent-Abweichungen zum Steuerbüro bleiben (#150, 2026-12-25): Bei den Fremdwährungsbelegen der Gesamtprüfung stimmt der Betrag des Steuerbüros bei einem Teil mit dem EZB-Kurs des Belegtags überein, bei anderen weicht er um wenige Cent in beide Richtungen ab. Geprüft wurden Belegtag, letzter Tag davor, Zahlungstag und Tage in der Nachbarschaft; es gibt keinen Tag-Abstand und keine Rundung, die alle Fälle erklärt, bei einigen liegt der Kurs des Steuerbüros auf keinem EZB-Tageskurs der Umgebung. Das Steuerbüro nimmt den Kurs also nicht durchgängig nach einer Regel; BuHa bleibt beim Belegtag, die Gesamtprüfung weist die Abweichung aus.
