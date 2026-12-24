# Steuer von Hand aufteilen, Auslieferung 1: Speicher, Dienst, Paket (#3)

Teil von Ticket #3. Gestaltung und Regeln vom Betreiber am 24.12.2026 freigegeben (Issue-Kommentar): Branchenstandard, Gesamtbetrag brutto, je Steuersatz ein Teil, Steuer berechnet und je Satz überschreibbar, höchstens 0,10 € Abstand zur Berechnung, Speichern erst bei Restbetrag 0,00. Zwei Auslieferungen (Tech Lead): **1. Speicher, Dienst, Paket (diese Spec)**; 2. Oberfläche und Texte (eigene Spec danach). Nach dieser Auslieferung ist das Aufteilen über den Dienst möglich, die Prüfansicht zeigt es noch nicht.

## Ziel

Der Dienst nimmt beim Entscheiden eines Belegs mit Schlüssel „mehrere“ die vom Betreiber festgelegten Teile je Steuersatz an, prüft sie, speichert sie unveränderlich mit der Entscheidung; der Beleg gilt danach als gebucht und kommt mit einem Posten je Teil ins Quartalspaket.

## Scope

App-Code geschätzt 100 Zeilen in 3 Dateien: `src/belege/buchungen.py`, `src/belege/dienst.py`, `src/belege/datev/paket.py`. Tests: `tests/test_buchungen.py`, `tests/test_dienst.py`, `tests/test_datev.py`. Nicht dabei: Oberfläche und Texte (Auslieferung 2), automatisches Aufteilen, Claude-Anbindung, Reverse Charge, Fremdwährung, Gutschriften.

## Festlegungen

- **Speicher (`buchungen.py`):** neue Spalte `entscheidung.teile` (JSON `[[schluessel, brutto_cent, steuer_cent]]`, `TEXT NOT NULL DEFAULT '[]'`), in `_verbinde` per `ALTER TABLE` nachgerüstet wie `vorschlag.teile` (gleichzeitiger Start ohne Fehler). `entscheide(sha256, lieferant, konto, steuer, jetzt, teile=None)`; `teile` = Liste `{schluessel, betrag, steuer}` (Cent, ganzzahlig).
- **Prüfung der Teile** (sonst `ValueError`, nichts gespeichert): nur bei Schlüssel „mehrere“; Betrag des Vorschlags bekannt; mindestens ein Teil; Schlüssel aus `SCHLUESSEL_SATZ` (`401`, `402`, leer), jeder höchstens einmal; Betrag ganzzahlig und > 0; Summe der Beträge genau `vorschlag.betrag`; Steuer ganzzahlig, bei leerem Schlüssel 0, sonst 0 ≤ Steuer und höchstens 10 Cent Abstand zur berechneten Steuer. Berechnet = Betrag · Satz / (100 + Satz), kaufmännisch auf den Cent (`berechnete_steuer`).
- **Ohne `teile`** bleibt alles wie heute (Claude-Anbindung und bisheriges Verhalten; der Beleg bleibt für das Aufteilen vorgemerkt). Die Pflicht „Teile bei Stimmt so“ setzt die Oberfläche in Auslieferung 2 durch, sonst bräche diese Auslieferung die Claude-Anbindung. Dienst und Speicher akzeptieren deshalb beides.
- **`gebuchte`:** hat die Entscheidung Teile, liefert die Zeile `teile` = `[{schluessel, betrag, steuer}]` (Entscheidung vor Vorschlag), der Beleg gilt nicht mehr als offen „mehrere Steuersätze“. Datenbank aus altem Stand ohne die Spalte wird beim nur lesenden Zugriff ohne Fehler gelesen (keine Teile).
- **`offene`:** bei Schlüssel „mehrere“ zusätzlich `saetze` (Sätze in Prozent als Text) und `teile` des Vorschlags (`{schluessel, betrag}`), sonst unverändert.
- **Dienst (`POST /api/buchungen/{sha256}/entscheiden`):** Körper darf `teile: [{schluessel, betrag, steuer}]` enthalten; dann ist `steuer` (Einzelsatz) nicht nötig. Form ungültig (keine Liste, Felder fehlen oder haben falsche Art) oder `ValueError` aus der Prüfung → 400 `werte`, nichts gespeichert. Alle übrigen Antworten wie bisher.
- **Paket (`posten_aus_buchungen`):** je Teil ein Posten wie heute (Brutto und BU, DATEV rechnet die Steuer selbst). Hat ein Teil `steuer` und weicht sie von der Berechnung ab, steht in der Textliste hinter der Zeile des Postens „Steuer laut Beleg {betrag} € (berechnet {betrag} €)“ (über `Posten.notiz`).
- Keine echten Belegdaten in Code, Tests, Doku oder Issues.

## Acceptance Criteria

- **AC-1:** Given ein offener Beleg „mehrere“ (7 % und 19 %, 39,25 €) / When `entscheide` mit zwei gültigen Teilen (21,40 € bei 7 %, 17,85 € bei 19 %, berechnete Steuer) aufgerufen wird / Then ist die Entscheidung mit diesen Teilen gespeichert und `gebuchte` liefert den Beleg als gebucht mit genau diesen Teilen samt Steuer, nicht als offen „mehrere Steuersätze“.
- **AC-2:** Given derselbe Beleg / When Teile mit falscher Summe, doppeltem Schlüssel, unbekanntem Schlüssel, Betrag ≤ 0, nicht ganzzahligem Betrag, leerer Liste, Steuer mit mehr als 10 Cent Abstand, negativer Steuer oder Steuer ≠ 0 bei leerem Schlüssel übergeben werden / Then wirft `entscheide` ValueError und `entscheidung` bleibt leer.
- **AC-3:** Given eine Steuer mit genau 1 Cent Abstand zur Berechnung (1,41 € statt 1,40 €) / When gespeichert wird / Then wird sie angenommen und unverändert gespeichert; bei 11 Cent Abstand wird sie abgelehnt.
- **AC-4:** Given ein Beleg mit nur einem Steuersatz oder ohne bekannten Betrag / When Teile übergeben werden / Then wird abgelehnt (ValueError); Given „mehrere“ ohne `teile` / Then wirkt `entscheide` wie bisher (keine Teile gespeichert, Beleg bleibt offen „mehrere Steuersätze“).
- **AC-5:** Given der Dienst / When der Entscheiden-Aufruf Teile enthält / Then antwortet er bei gültigen Teilen 200 und speichert sie, bei ungültigen Teilen oder falscher Form (Teile keine Liste, Eintrag ohne Betrag, Betrag als Text) 400 `werte` und speichert nichts; ein Aufruf ohne Teile wie bisher.
- **AC-6:** Given ein so entschiedener Beleg / When das Quartalspaket entsteht / Then enthält der DATEV-Stapel je Teil einen Posten mit eigenem Betrag und BU zum selben Beleg, die Summe ist das Belegbrutto, und eine von der Berechnung abweichende Steuer steht in der Textliste hinter dem Posten; bei berechneter Steuer steht dort kein Zusatz.
- **AC-7:** Given eine Datenbank aus altem Stand ohne Spalte `entscheidung.teile` / When BuHa, der tägliche Lauf (`entscheide`) oder `gebuchte` sie öffnet / Then läuft alles ohne Fehler, alte Entscheidungen gelten als ohne Teile, die Spalte wird beim schreibenden Öffnen nachgerüstet.
- **AC-8:** Given offene Belege / When `offene` aufgerufen wird / Then enthält ein „mehrere“-Beleg `saetze` und die `teile` des Vorschlags, alle anderen Belege unverändert.

## Was darf sich nicht ändern

- Belege mit einem Steuersatz: Entscheiden und Speichern wie heute; `entscheidung` und `regel` werden nur ergänzt, nie geändert; automatische Teile (früher Nr. 98), Übergaben-Vergleich (früher Nr. 123), Claude-Anbindung.

## Test Plan

- `tests/test_buchungen.py`: AC-1 bis AC-4, AC-7, AC-8 (erfundene Daten, `buchungsdaten`).
- `tests/test_dienst.py`: AC-5.
- `tests/test_datev.py`: AC-6.
- Alle zuerst rot, dann grün; danach Lauf von test_buchungen, test_dienst, test_datev, test_konnektor, test_uebergaben.

## Definition of Done

- Alle AC durch Tests belegt, betroffene Tests grün, Ablauf lokal mit erfundenem Beleg über den Dienst durchgespielt (Entscheiden mit Teilen, danach Paket).
- Ausgeliefert und auf dem Server aktiv; Ticket #3 bleibt offen für Auslieferung 2.

## Klarstellungen

- Tech Lead, 24.12.2026 (Gegenprüfung F001/F002): Rechnet `gebuchte` einen Beleg in Fremdwährung in Euro um (früher Nr. 145), entfällt `steuer` aus den Teilen, weil sie für den Originalbetrag galt; die Textliste nennt dann keinen Zusatz, DATEV rechnet selbst. Ein Schlüssel, der kein Text ist, wird mit ValueError abgelehnt (wie jeder ungültige Schlüssel).
