# Mini-Spec: Hinweis an Claude, BuHa sucht mit den Angaben des Betreibers (#400)

Baut auf #247 (`hinweis-selbst-suchen.md`) auf. Claude bleibt ohne Werkzeug (ADR-0032): BuHa sucht per Regel, Claude
urteilt über die vorgelegten Kandidaten. Einzelbeträge liest #399 aus (`angaben["positionen"]`, Cent, Summe = Betrag);
diese Spec nutzt sie nur.

## Ziel

Heute sucht BuHa nur nach Absender, Zeitraum und Betrag der Zahlung. Nennt der Betreiber im Hinweis eine Buchungsnummer
oder einen Anbieter oder schreibt, dass er den Beleg gerade in BuHa gegeben hat, fließt das nicht in die Suche; ein Beleg
mit Reisetag als Datum und nur Einzelbeträgen bleibt unsichtbar, Claude fragt immer wieder nach.

## Festlegungen (`hinweis_suche.kandidaten`)

- **Nummern:** Ziffernfolgen ab 6 Ziffern im Text des Betreibers (Hinweis und Antworten ab dem jüngsten Hinweis), auch
  mit Leerzeichen dazwischen, ohne Leerzeichen gespeichert, ohne Doppel, höchstens 5. Beträge („150,00“) und Daten
  zählen nicht. Gesucht wird in Nummer, Dateiname und Betreff aller Einträge (offen, archiviert, weggelassen) und im Text
  der in BuHa gegebenen Dateien (PDF-Text oder Mailtext, ohne Texterkennung), ohne Zeitfenster. Im Postfach je Nummer
  eine eigene Suche `"<nummer>"`, vor den übrigen Suchen.
- **Namen:** Wörter ab 4 Buchstaben aus dem Text des Betreibers, ohne Mail-Adressen, ohne Allerweltswörter und ohne
  Füllwörter (z. B. „gerade“, „hochgeladen“, „Rechnung“, „BuHa“). Ein Eintrag passt, wenn ein solches Wort in
  Aussteller, Absender, Dateiname oder Betreff steht oder die Absenderdomain nennt, nur im Zeitfenster der Zahlung.
- **In BuHa gegeben:** Offene, in BuHa gegebene Einträge, höchstens 14 Tage alt (Tag des Hochladens, Uhr des Dienstes),
  stehen immer unter den Kandidaten.
- **Einzelbeträge:** Jeder Kandidat trägt seine Einzelbeträge. Ergibt die Summe von mindestens zwei davon den
  Zahlungsbetrag, steht das beim Kandidaten.
- **Eingabe an Claude:** Kandidaten zusätzlich mit `nummer`, `positionen` (in Euro) und `passend` (was BuHa gefunden hat:
  „in BuHa gegeben“, „Nummer aus dem Hinweis“, „Name aus dem Hinweis“, „Summe von Einzelbeträgen gleich
  Zahlungsbetrag“); leere Listen fallen weg. Die Zeile „Gesucht wurde“ nennt die Nummern aus dem Hinweis und die in BuHa
  gegebenen Belege der letzten 14 Tage. Die Anweisung sagt, nicht nach Angaben zu fragen, die beim Kandidaten stehen.
- Rang: Gründe aus #247 und aus dieser Spec zählen zusammen; höchstens 10 Kandidaten wie bisher. Zugeordnet wird nur per
  Klick (ADR-0014, ADR-0032).

## Nicht dabei

Gesprächsführung (Rückfragen, Abrufweg-Tickets): #401. Auslesen mehrerer Positionen und Kaufdatum: #399. Namen gehen nicht
als eigene Suche ins Postfach (zu unscharf); dort sucht BuHa wie bisher nach Gegenpartei, Betrag und Nummern.

## Nachweis

`tests/test_hinweis_angaben.py` (Regeln) und `tests/test_dienst.py::test_400_*` (Gesprächsablauf aus dem Ticket mit
erfundenen Fahrkarten: nach „gerade hochgeladen“ oder der Buchungsnummer ist der gegebene Beleg Kandidat, Test-Claude
schlägt `zuordnen` vor, Übernehmen ordnet zu); zuerst rot, dann grün.
