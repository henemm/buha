# Beleg auf mehrere Gegenkonten aufteilen, Auslieferung 1: Speicher, Dienst, Paket (#8)

Teil von Ticket #8 (Epic #13), baut auf #3 auf (Teile je Steuersatz sind im Hauptstand). Zwei Auslieferungen (Tech Lead, wie bei #3): **1. Speicher, Dienst, Paket (diese Spec)**; 2. Oberfläche auf derselben Oberfläche wie #3, erst nach deren Auslieferung und nach Wahl des Betreibers aus einem Entwurf. Nach dieser Auslieferung ist das Aufteilen über den Dienst möglich, die Prüfansicht zeigt es noch nicht.

## Ziel

Der Dienst nimmt beim Entscheiden eines Belegs mit **einem** Steuersatz Teile mit je eigenem Gegenkonto und Betrag an, prüft sie, speichert sie unveränderlich mit der Entscheidung; der Beleg kommt mit einer Buchungszeile je Teil (gleiches Belegfeld) ins Quartalspaket.

## Scope

App-Code geschätzt 80 Zeilen in 4 Dateien: `src/belege/buchungen.py`, `src/belege/dienst.py`, `src/belege/datev/paket.py`, `src/belege/uebergaben.py`. Tests: `tests/test_buchungen.py`, `tests/test_dienst.py`, `tests/test_datev.py`, `tests/test_uebergaben.py`. Nicht dabei: Oberfläche und Texte (Auslieferung 2), Gegenkonto-Teile bei „mehrere Steuersätzen“ (Steuer- und Konto-Aufteilung zugleich), automatisches Aufteilen, Claude-Anbindung, Reverse Charge.

## Festlegungen

- **Teil:** `{gegenkonto, betrag}` (Cent, ganzzahlig). Der Steuerschlüssel (BU) aller Teile ist der des Belegs (Entscheidung, sonst Vorschlag); die Steuer rechnet DATEV selbst. Ein Teil trägt kein `steuer`.
- **Speicher (`buchungen.py`):** `entscheide(…, teile=…)` erkennt Gegenkonto-Teile daran, dass die Einträge `gegenkonto` enthalten (Steuer-Teile aus #3 wie bisher). Prüfung (sonst `ValueError`, nichts gespeichert): Beleg nicht „mehrere“ und Betrag bekannt; mindestens zwei Teile; jedes Gegenkonto steht in `auswahl()` (Art „gegenkonto“) und höchstens einmal; Betrag ganzzahlig und > 0; Summe genau `vorschlag.betrag`; keine Einträge mit `schluessel`/`steuer` gemischt. Gespeichert in `entscheidung.teile` als `[schluessel, betrag, steuer, gegenkonto]` (Steuer `null`); ältere Einträge mit drei Werten bleiben lesbar.
- **`gebuchte`:** hat die Entscheidung Gegenkonto-Teile, liefert die Zeile `teile` = `[{schluessel, betrag, steuer: None, gegenkonto}]`; Fremdwährung (#145) verteilt anteilig wie bisher, `gegenkonto` bleibt erhalten.
- **Dienst (`POST /api/buchungen/{sha256}/entscheiden`):** `teile` darf Einträge `{gegenkonto, betrag}` enthalten (Form: beide ganzzahlig); `steuer` (Einzelsatz) bleibt Pflicht. Falsche Form oder ValueError → 400 `werte`, nichts gespeichert.
- **Paket:** je Teil ein Posten mit `konto` = Gegenkonto des Teils, eigenem Betrag, BU des Belegs, gleichem Belegfeld; Summe der Posten = Belegbrutto.
- **Übergaben (#123):** die Momentaufnahme hält bei Gegenkonto-Teilen auch das Gegenkonto fest; ändern sich Teile oder deren Konten nach der Übergabe, gilt der Beleg als geändert; Beleg, der ohne Teile übergeben wurde und nun Gegenkonto-Teile hat, ebenfalls.
- Keine echten Belegdaten in Code, Tests, Doku oder Issues.

## Acceptance Criteria

- **AC-1:** Given ein offener Beleg mit einem Steuersatz (erfunden, 119,00 €, 19 %) / When `entscheide` mit zwei gültigen Gegenkonto-Teilen (z. B. 80,00 € auf 6815, 39,00 € auf 6805) aufgerufen wird / Then ist die Entscheidung mit diesen Teilen gespeichert und `gebuchte` liefert den Beleg mit genau diesen Teilen samt Gegenkonto und dem Schlüssel des Belegs.
- **AC-2:** Given derselbe Beleg / When Teile mit falscher Summe, doppeltem Gegenkonto, unbekanntem Gegenkonto, Betrag ≤ 0, nicht ganzzahligem Betrag, nur einem Teil, leerer Liste oder gemischt mit Steuer-Teilen übergeben werden / Then wirft `entscheide` ValueError und `entscheidung` bleibt leer.
- **AC-3:** Given ein Beleg „mehrere Steuersätze“ oder ohne bekannten Betrag / When Gegenkonto-Teile übergeben werden / Then wird abgelehnt (ValueError); Given Steuer-Teile aus #3 / Then wirken sie unverändert.
- **AC-4:** Given der Dienst / When der Entscheiden-Aufruf Gegenkonto-Teile enthält / Then antwortet er bei gültigen Teilen 200 und speichert sie, bei ungültigen Teilen oder falscher Form (Betrag als Text, Gegenkonto fehlt) 400 `werte` und speichert nichts.
- **AC-5:** Given ein so entschiedener Beleg / When das Quartalspaket entsteht / Then enthält der DATEV-Stapel je Teil eine Buchungszeile mit eigenem Betrag, dem Gegenkonto des Teils, gleichem BU und gleichem Belegfeld; die Summe ist das Belegbrutto.
- **AC-6:** Given eine Datenbank mit Entscheidungen im alten Format (drei Werte je Teil) / When `gebuchte` sie liest / Then läuft alles ohne Fehler, die Teile sind ohne Gegenkonto wie bisher.
- **AC-7:** Given ein Beleg in Fremdwährung mit Gegenkonto-Teilen / When `gebuchte` ihn umrechnet / Then bleibt je Teil das Gegenkonto, die Summe ist der Euro-Betrag.
- **AC-8:** Given eine übergebene Momentaufnahme / When sich die Gegenkonten der Teile unterscheiden oder ein ohne Teile übergebener Beleg Gegenkonto-Teile bekommt / Then meldet der Vergleich den Beleg als geändert; bei gleichen Teilen nicht.

## Was darf sich nicht ändern

- Belege ohne Teile und Steuer-Teile aus #3 (Speicher, Dienst, Paket, Textliste); `entscheidung` und `regel` werden nur ergänzt; Claude-Anbindung; alte Übergaben ohne Gegenkonto.

## Test Plan

- `tests/test_buchungen.py`: AC-1 bis AC-3, AC-6, AC-7; `tests/test_dienst.py`: AC-4; `tests/test_datev.py`: AC-5; `tests/test_uebergaben.py`: AC-8.
- Alle zuerst rot, dann grün; danach Lauf von test_buchungen, test_dienst, test_datev, test_konnektor, test_uebergaben.

## Definition of Done

- Alle AC durch Tests belegt, betroffene Tests grün, Ablauf lokal mit erfundenem Beleg über den Dienst durchgespielt (Entscheiden mit Gegenkonto-Teilen, danach Paket).
- Ausgeliefert und auf dem Server aktiv; Ticket #8 bleibt offen für Auslieferung 2.
