# ADR-0020: Fremdwährung zum EZB-Referenzkurs, Differenz als Kursdifferenz-Buchung

- **Status:** gilt
- **Datum:** 2026-12-25
- **Quelle:** Issue #140 (Folge aus #145)
- **Entscheidung von:** Tech Lead (Vorgabe des Leitstands)

## Kontext

Seit #145 steht ein Fremdwährungsbeleg im Quartalspaket mit dem Betrag der zugeordneten Zahlung. Das Steuerbüro rechnet aber den Belegbetrag zum Referenzkurs der EZB am Belegtag um und bucht die Differenz zur Zahlung als Kursdifferenz. Ohne dieselbe Rechnung weicht das Paket von der Buchhaltung des Steuerbüros ab.

## Entscheidung

Das Paket rechnet Fremdwährungsbelege mit dem EZB-Referenzkurs des Belegtags (fehlt der Tag in der Datei, gilt der letzte Tag davor) in Euro, auf ganze Cent kaufmännisch gerundet. Die Differenz zur zugeordneten Zahlung wird als eigener Posten auf `[datev] kursdifferenzkonto` gebucht (Gegenkonto: Personenkonto des Lieferanten, gleiche Belegnummer). Fehlt das Konto bei einer Differenz, bricht das Erzeugen ab (wie ADR-0018). Ohne Kurs oder ohne Zahlung bleibt der Beleg offen mit eigenem Grund. Die Kurse kommen aus der öffentlichen EZB-Datei, per `urllib` geladen und lokal abgelegt, ohne neue Abhängigkeit.

Das hebt die Grenze „Tageskurse von außen“ aus der Spec zu #145 auf; das Kursband für die Zuordnung bleibt.

## Alternative

Weiter den Zahlbetrag als Paketbetrag nehmen (Stand #145): einfacher, aber abweichend vom Steuerbüro und ohne Kursdifferenz in den Büchern.

## Folgen

Die Einrichtung braucht `kursdifferenzkonto` (Server: aus dem Kontoblatt des Steuerbüros). Der Kursabruf braucht Netz; ohne bleibt der Beleg offen. Grenze: Der Snapshot der Gesamtprüfung führt keine eigene Spalte `kursdifferenz`; Sammel- und Teilzahlungen bleiben außen vor.
