# Mini-Spec: Rechnungsnummer in Text-PDFs genauer erkennen (#111)

Teil von Epic #36, folgt auf #69/#107. Ändert nur die Regeln für die Rechnungsnummer bei `quelle = "text"` in `src/belege/auslesen.py` und deren Tests; E-Rechnung, `erkennung.py`, Archiv, Dienst und Zuordnung bleiben unberührt. Keine Modelle, nur Regeln.

## Ausgangslage (Messung 23.12.2026, Stand nach #107)

Auswertung der falschen Treffer bei Text-PDFs (nur lesend, Muster beschrieben, keine Belegdaten):

| Ursache | Beispiel (erfunden) |
|---|---|
| Der Bindestrich einer Nummer kommt aus dem PDF als Steuerzeichen `\x00`; gelesen wird nur der Teil davor | `Invoice number ABCD1234\x000021` → gelesen `ABCD1234` |
| Nummer mit Schrägstrich-Gruppen; gelesen wird nur der Teil vor dem ersten `/` | `Rechnungsnummer: 00123456789/26/08` → gelesen `00123456789` |
| Nummer mit Buchstaben-Zusatz nach `/` | `Invoice number: 123456-2026/IE` → gelesen `123456-2026` |
| Tabellenkopf: das Schlüsselwort steht als zweite Spalte, gelesen wird der Wert der ersten Spalte | `Abrechnungszeitraum Rechnungsnummer` / `02-2026 ABC-26002` → gelesen `02-2026` |
| Gelesene Nummer stimmt, die Buchung trägt eine andere Nummer (kein Regelfehler, bleibt) | – |

Dazu werden auch einige leere Fälle mit behoben (dieselbe `\x00`-Ursache, Schlüsselwort `Invoice N°`).

## Festlegungen

- **Steuerzeichen als Bindestrich:** `\x00` zwischen zwei Buchstaben oder Ziffern einer Nummer zählt als `-`; die Nummer wird mit `-` ausgegeben.
- **Gruppen:** Eine Nummer darf weitere Gruppen haben, die mit `/` oder `-` anschließen, auch reine Buchstaben-Gruppen (`/IE`). Satzzeichen am Ende (`.`, `,`, `/`) gehören nicht dazu.
- **Tabellenkopf:** Steht das Schlüsselwort am Ende einer Zeile mit weiteren Wörtern (Spaltenköpfe) und der Wert in der Zeile darunter, gilt der Wert an derselben Spaltenposition, wenn beide Zeilen gleich viele durch Leerraum getrennte Teile haben. Haben sie unterschiedlich viele, bleibt die Nummer leer (lieber leer als falsch). Steht das Schlüsselwort allein in seiner Zeile, gilt wie bisher der erste Wert der nächsten Zeile.
- **Schlüsselwort:** `Invoice N°` und `Invoice Nº` zählen als Schlüsselwort.
- Bestehende Regeln bleiben: Treffer braucht eine Ziffer, reine Wörter sind keine Nummer.
- Keine echten Belegdaten in Code, Tests, Doku oder Issues; Tests nutzen erfundene Belegtexte.

## Acceptance Criteria

- **AC-1:** Given ein erfundener Text-Beleg mit `Invoice number ABCD1234\x000021` / When er ausgelesen wird / Then ist die Rechnungsnummer `ABCD1234-0021`; ebenso `Rechnungsnummer 2026S\x000004` → `2026S-0004`.
- **AC-2:** Given ein erfundener Text-Beleg mit `Invoice number WXYZABCD\x000002` (keine Ziffer vor dem Steuerzeichen) / When er ausgelesen wird / Then ist die Rechnungsnummer `WXYZABCD-0002` statt leer.
- **AC-3:** Given erfundene Belege mit `Rechnungsnummer: 00123456789/26/08` bzw. `Invoice number: 123456-2026/IE` / When sie ausgelesen werden / Then sind die Rechnungsnummern `00123456789/26/08` bzw. `123456-2026/IE`.
- **AC-4:** Given ein erfundener Beleg mit Kopfzeile `Abrechnungszeitraum Rechnungsnummer` und darunter `02-2026 ABC-26002` / When er ausgelesen wird / Then ist die Rechnungsnummer `ABC-26002`.
- **AC-5:** Given ein erfundener Beleg mit Kopfzeile `Zeitraum Rechnungsnummer` und darunter drei Teile `02-2026 Monat ABC-26002` / When er ausgelesen wird / Then bleibt die Rechnungsnummer leer statt eines falschen Werts.
- **AC-6:** Given ein erfundener Beleg mit `Invoice N° 2026-00012345` / When er ausgelesen wird / Then ist die Rechnungsnummer `2026-00012345`.
- **AC-7:** Given die bisherigen Tests in `tests/test_auslesen.py` (u. a. `Rechnung Nr. Bezahlmethode Karte` → leer) / When die Tests laufen / Then bleiben alle grün.
- **AC-8:** Given ein eigener Belegbestand (nur lesend, Wegwerf-Auszug, danach gelöscht) / When nach der Änderung mit `werkzeuge/auslesen_messen.py` neu gemessen wird / Then hat die Rechnungsnummer bei Text-PDFs deutlich weniger falsche und mehr richtige Treffer als vorher, Brutto, Datum, Umsatzsteuer und Aussteller liegen nicht unter dem Stand nach #107, E-Rechnungen unverändert; die Zahlen stehen mit Vergleich als Kommentar in Issue #111.

## Was darf sich nicht ändern

- E-Rechnungen (`quelle = "xml"`): alle Angaben wie bisher.
- `erkennung.py` (Dubletten-/Kaufbeleg-Erkennung) bleibt unverändert.
- Brutto, Datum, Umsatzsteuer, Aussteller aus Text-PDFs: keine Verschlechterung in der Messung.
- Originale im Archiv werden nicht berührt; die Messung läuft nur lesend auf einer Wegwerf-Kopie.

## Scope

Eine Code-Datei (`src/belege/auslesen.py`), Tests in `tests/test_auslesen.py`, rund 25–40 Zeilen App-Code. Keine neuen Abhängigkeiten, Berechtigungen oder Speicherschlüssel.

Nebenwirkung: Vollständigere Nummern verbessern auch den Abgleich Zahlung ↔ Beleg (Regel `nummer` in der Zuordnung), weil die ganze Nummer im Verwendungszweck gesucht wird.

## Definition of Done

Alle Acceptance Criteria erfüllt, alle Tests grün, Neumessung als Zahlen in Issue #111, Stand der Auslesequoten in der Doku aktualisiert.

## Manuelle Test-Schritte

Keine (Projektregel: keine manuellen Tests). Nachweis über Unit-Tests und die Neumessung (AC-8).

## Test Plan

Inline-Tests während der Umsetzung (Fast Track), keine UI-Änderung, daher kein UI-Test:

- [ ] Tests AC-1 bis AC-6 zuerst rot mit erfundenen Texten (für das Steuerzeichen `\x00` direkt über die Text-Auswertung, da ein Test-PDF es nicht erzeugt), dann grün
- [ ] `.venv/bin/pytest` komplett (AC-7)
- [ ] Messlauf am eigenen Bestand, Zahlen ins Issue (AC-8)

## Known Limitations

- **Leerzeichen-Gruppe (Tech Lead, 23.12.2026, Befund F004 der Gegenprüfung):** Eine Nummer darf wie bisher (frühere Regel für `Invoice number`/`Rechnungsnummer`) eine durch Leerzeichen abgesetzte Gruppe aus mindestens drei Ziffern haben (`AB12 0001`), aber nur, wenn der erste Teil eine Ziffer enthält und kein Betrag oder Dezimalteil folgt.
- **Datum direkt hinter der Nummer (F003, LOW):** Folgt ein Datum mit `-` auf dieselbe Zeile (`4711 2026-03-12`), kann dessen Anfang angehängt werden. In der Praxis ist das selten, daher keine Änderung.
