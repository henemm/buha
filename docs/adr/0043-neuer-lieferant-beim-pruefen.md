# ADR-0043: Neuen Lieferanten beim Prüfen einer Buchung anlegen

- **Status:** gilt
- **Datum:** 2026-12-28
- **Quelle:** Issue #374 (Epic #367); Nennung im Quartalspaket folgt mit #376
- **Entscheidung von:** Betreiber (dass es den Weg gibt), Umsetzung Tech Lead

## Kontext

Die Auswahl „Lieferant“ kannte nur Kreditoren aus dem DATEV-Kontoblatt. Belege neuer Lieferanten ließen sich nie prüfen und kamen nie ins Steuerbüro.

## Wortlaut des Betreibers

„man kann keinen neuen Lieferanten anlegen und ohne Lieferant kann man es nicht abschicken.“

## Entscheidung

- **Ein Schritt:** „Neuer Lieferant …“ öffnet ein Namensfeld, vorbelegt mit dem Aussteller vom Beleg. Erst „Stimmt so“ legt den Lieferanten an, in derselben Transaktion wie die Entscheidung. Ein Abbruch hinterlässt nichts.
- **Nummer:** BuHa vergibt die höchste vergebene Kreditornummer (70000–79999) plus 1, am Ende des Kreises die kleinste Lücke. Vergeben ist alles, was im Kontoblatt (auch ohne Rechnung oder nur als Gegenkonto), in BuHa angelegt oder in Vorschlägen, Entscheidungen und Regeln steht.
- **Keine Doppelten:** Gleicher Name ohne Groß-/Kleinschreibung, Satzzeichen und Rechtsform am Ende: BuHa wählt den bestehenden aus und legt nichts an. Zwei wirklich verschiedene Firmen, die sich nur in der Rechtsform unterscheiden, brauchen einen Zusatz im Namen (etwa den Ort).
- **Speicher:** Tabelle `lieferant_neu` (Nummer, Name, Zeitpunkt, Beleg), nur ergänzt. Trägt das Kontoblatt später dieselbe Nummer, gilt dessen Name.
- **Lernen:** Die Entscheidung legt eine Regel an; der nächste Lauf erkennt den Lieferanten am Namen und schlägt ihn mit dem gemerkten Konto vor.
- **Claude legt nicht an:** Name und Doppelte prüft der Mensch mit dem Beleg daneben. Die Werkzeuge verweisen auf die Web-App; danach ist der Lieferant auch dort wählbar.

## Alternative

Eigener Knopf „Anlegen“ mit sofortiger Nummer: verworfen, weil ein Abbruch verwaiste Nummern ohne Buchung hinterlässt. Es kippt, wenn Lieferanten auch ohne Beleg angelegt werden sollen.

## Folgen

Umbenennen, Zusammenlegen und Löschen gibt es nicht. Kreditoren, die das Steuerbüro angelegt hat und die nie im Kontoblatt standen, kennt BuHa nicht; ihre Nummer kann doppelt vergeben werden. Deshalb nennt das Quartalspaket neue Lieferanten ausdrücklich (#376).
