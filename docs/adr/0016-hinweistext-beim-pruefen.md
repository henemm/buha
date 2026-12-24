# ADR-0016: Hinweistext beim Prüfen

- **Status:** gilt
- **Datum:** 2026-12-24
- **Quelle:** Issue #17
- **Entscheidung von:** Betreiber. Nur der Betreiber hebt diese ADR auf.

## Kontext

Bei einer unsicheren Buchung soll der Betreiber nicht Konto und Steuerschlüssel suchen müssen, sondern kurz sagen können, worum es geht.

## Entscheidung

Die Prüfansicht bekommt ein kurzes Freitextfeld für einen Hinweis (z. B. „Software“). BuHa leitet daraus Konto und Steuerschlüssel ab und merkt sich den Hinweis für denselben Aussteller (siehe ADR-0015). Zuerst der Regelweg (Kontobezeichnungen, frühere Hinweise); ein Sprachmodell nur, wo der Regelweg nachweislich nicht reicht. Umsetzung: #15.

## Wortlaut des Betreibers

„Außerdem fehlt mir in der GUI ein Hinweistext …, z. B. bei [Software-Anbieter] würde ich gerne einfach ‚Software‘ schreiben.“

## Folgen

Klarstellung: Heute überwacht kein Claude im Hintergrund die Eingaben; ob für freie Formulierungen ein Modell (etwa `claude -p`) dazukommt, entscheidet die Messung gegen den Regelweg.

## Messung (2026-12-24)

Gemessen auf dem Server an einem DATEV-Kontoblatt (nur lesend, Buchungstext als Hinweis, ohne Selbsttreffer). Zahlen und Rohdaten bleiben dort (Projektregel: keine Messwerte aus dem Bestand im öffentlichen Repo). Ergebnis: Der Regelweg trifft deutlich öfter als das Sprachmodell (`claude -p`). **Kein Sprachmodell für Hinweise**, bis eine neue Messung das Gegenteil zeigt. Messwerkzeug: `werkzeuge/hinweis_messen.py`.
