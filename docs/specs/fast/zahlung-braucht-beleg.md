# Mini-Spec: Offener Anhang sagt, ob eine Zahlung im Konto ihn braucht

Issue: #219. Workflow: `zahlung-braucht-beleg`, Fast Track.

## Problem und Ziel

Der Kasten „Gehört zu einer Zahlung?“ (#171) erscheint nur, wenn eine passende Zahlung ohne Beleg gefunden wird. Sonst sagt das Detail eines offenen Anhangs nichts zum Konto, und Archivieren oder Weglassen wird blind entschieden. Nach diesem Schritt steht in den Angaben eines offenen Anhangs eine Zeile „Zahlung im Konto“, die die Frage „Brauche ich diesen Beleg?“ mit Ergebnis und Folge beantwortet.

## Grundlage

- Betreiber-Freigabe 27.12.2026 (Issue #219, Kommentar „Entwurf überarbeitet“ und „Freigabe PO 27.12.2026“: „Passt, umsetzen“). **Gewählt:** eine Zeile „Zahlung im Konto“ direkt unter „Warum offen“, Fälle 1–5 mit dem Wortlaut unten. **Verworfen:** A (Kasten immer da), B (Zeile plus Hinweistext, geprüfter Zeitraum, Liste der Gründe).
- Bausteine, nichts neu erfinden: `zuordnung._bewerte` und `zahlungsvorschlaege` (#167/#171), `dienst._vorschlaege` und `_kandidaten`, `_bis_zahlungen` (heute − 7 Tage, Europe/Berlin), `manifest.lese_index` (Dateiname je Prüfsumme), `angabenSetzen` und `zahlungenZeigen` in `app.js`.
- Bilder des Entwurfs: `docs/artifacts/zahlung-braucht-beleg/` (c-treffer, c-belegt, c-keine, c-spaeter).

## Scope

App-Code rund 90 Zeilen:

| Datei | Änderung |
|---|---|
| `src/belege/zuordnung.py` | `lies_belegte_zahlungen(pfad, ab, bis)`, `belegt_mit(kandidat, belegte, gelernt)` |
| `src/belege/dienst.py` | `_vorschlaege` setzt je Stapel-Eintrag `konto` (Fall 2–4); Kandidaten auch ohne offene Zahlungen |
| `src/belege/web/app.js` | Zeile „Zahlung im Konto“ in `#anhangAngaben` nach „Warum offen“ |
| `src/belege/web/app.css` | `dd.konto` (rechtsbündig, zweizeilig, Farben ok/warn), wenige Zeilen |
| `src/belege/texte_de.py` | neue Wortlaute (Tabelle unten) |

Tests (zählen nicht): `tests/test_zuordnung.py`, `tests/test_dienst.py`, `tests/test_oberflaeche.py`; nur erfundene Daten. Die Hilfsdatei `tests/test_zz_vorschau_219.py` (nur für den Entwurf) wird gelöscht, nicht committet.

Nicht dabei: den Abgleich selbst verbessern (Zahlung ohne Betrag finden, #218); Knöpfe hervorheben; Zahlungen im Detail einer Zahlung; Werkzeuge für Claude (Konnektor).

## Festlegungen

**Welcher Fall gilt** (erster zutreffender gewinnt):

1. **Offene Zahlung passt:** die gefilterte Liste aus `zahlungenZeigen` (`a.zahlungen`, nur Zahlungen, die noch in `zahlungen` stehen) ist nicht leer. Genannt wird die erste (beste) Zahlung. Der Kasten „Gehört zu einer Zahlung?“ bleibt unverändert.
2. **Noch nicht prüfbar:** das Datum des Anhangs (Belegdatum aus den Angaben, sonst Eingang; das Feld `datum` des Kandidaten in `_kandidaten`) liegt nach `bis` (`_bis_zahlungen`, heute − 7 Tage). Steht vor „belegt“, weil eine neue Monatsrechnung sonst mit der belegten Vormonatszahlung verwechselt werden könnte.
3. **Schon belegt:** keine offene Zahlung passt, aber eine schon zugeordnete Zahlung im selben Zeitraum (`ab` bis `bis`) ist nach `_bewerte` passend (Gründe nicht leer) **und** ihr zugeordneter Beleg ist erkennbar dasselbe Dokument: gleiche Rechnungsnummer (normiert, mindestens `MIN_NUMMER` Zeichen) oder gleicher Betrag (Cent, EUR) und gleiches Datum. Die zweite Bedingung ist eine bewusste Schärfung gegenüber „gleiche Bewertung“: Der Fall rät zum Weglassen; eine Monatsrechnung mit gleichem Betrag und Namen darf ihn nicht auslösen. Mehrere Treffer: der beste nach Rang von `_bewerte`, dann `finom_id`.
4. **Keine passende:** sonst.
5. **Keine Zeile:** ohne `[zuordnung] ab`, oder wenn `bewegungen.sqlite` bzw. der Index nicht lesbar ist (der Dienst liefert dann kein `konto`).

**Dienst, `GET /api/aufgaben`.** Jeder Eintrag in `stapel` trägt zusätzlich `konto`, wenn `[zuordnung] ab` gesetzt und die Datenbank lesbar ist:
- `{"bis": "JJJJ-MM-TT"}` bei Fall 2,
- `{"belegt": "<Dateiname>"}` bei Fall 3,
- `{}` bei Fall 4.

`konto` beschreibt die Lage ohne offene Treffer (Fälle 2–4); ob Fall 1 gilt, entscheidet die Oberfläche aus `zahlungen` wie heute der Kasten. Darum stimmt die Zeile auch, nachdem eine Zahlung ohne Neuladen anderweitig zugeordnet wurde. Die übrigen Felder von `stapel`, `zahlungen` und allen anderen Teilen der Antwort bleiben unverändert. Keine Pfade, keine Prüfsumme des belegten Belegs, nur der Dateiname aus dem Index.

**`zuordnung.lies_belegte_zahlungen(pfad, ab, bis)`.** Nur lesend wie `lies_offene_zahlungen`: Zahlungen aus `transaktion` (erledigt, EUR, Betrag ≠ 0, Tag von `ab` bis `bis`), die in `zuordnung` stehen, je Zeile von `zuordnung` mit `sha256` und den Angaben aus `beleg_angaben` (fehlen sie oder sind sie beschädigt: Zeile fällt weg). Fehlt die Datei oder eine Tabelle: leere Liste, nichts wird angelegt. `datev_deckung` zählt nicht (kein Dateiname).

**Kandidaten.** `_vorschlaege` liest die Kandidaten heute nur, wenn es offene Zahlungen gibt; künftig auch, wenn `[zuordnung] ab` gesetzt ist und der Stapel nicht leer ist. Der Aufruf aus `_hinweise` (Stapel leer) bleibt ohne `konto`.

**Oberfläche.** In `#anhangAngaben` direkt nach „Warum offen“ (ist „Warum offen“ leer: als erste Zeile) die Zeile mit `dt` „Zahlung im Konto“ und `dd class="konto …"`:

| Fall | Klasse | Erste Zeile | Zweite Zeile (`small`) |
|---|---|---|---|
| 1 | `konto ok` (Farbe `--accent`, `b`) | „<Name>, <Betrag>, <TT.MM.>, ohne Beleg“ | „→ unten archivieren und zuordnen“ |
| 2 | `konto` (`span`) | „Noch nicht prüfbar“ | „Konto reicht erst bis <TT.MM.>“ |
| 3 | `konto warn` (Farbe `--warn`, `b`) | „Schon belegt mit <Dateiname>“ | „→ wahrscheinlich doppelt, weglassen“ |
| 4 | `konto` (`span`) | „Keine passende“ | keine |

Name wie in der Zahlungsliste (`zahlungName`, leer: „Ohne Namen“), Betrag ohne Vorzeichen im deutschen Format („4,90 €“, `euro(Math.abs(cent))`), Datum „TT.MM.“ (`tag`). `dd.konto` rechtsbündig, beide Zeilen untereinander, die zweite klein in `--muted`. Klasse `.leer` nicht verwenden (global belegt). Hell und dunkel über die vorhandenen Farbvariablen. Keine Knöpfe ändern sich; der Knopf heißt wie heute „Ohne Zahlung archivieren“ bzw. „Archivieren“.

Sichtbare Texte, wörtlich (neu in `texte_de.py`):

| Schlüssel | Wortlaut |
|---|---|
| `anhang.konto` | Zahlung im Konto |
| `anhang.konto.offen` | {name}, {betrag}, {tag}, ohne Beleg |
| `anhang.konto.offen.folge` | → unten archivieren und zuordnen |
| `anhang.konto.spaeter` | Noch nicht prüfbar |
| `anhang.konto.spaeter.folge` | Konto reicht erst bis {tag} |
| `anhang.konto.belegt` | Schon belegt mit {datei} |
| `anhang.konto.belegt.folge` | → wahrscheinlich doppelt, weglassen |
| `anhang.konto.keine` | Keine passende |

## Acceptance Criteria

- **AC-1:** Given eine `bewegungen.sqlite` mit erfundenen Zahlungen (eine zugeordnet im Zeitraum, eine zugeordnet vor `ab`, eine zugeordnet nach `bis`, eine offen, eine zugeordnete ohne Zeile in `beleg_angaben`) / When `lies_belegte_zahlungen(pfad, ab, bis)` läuft / Then liefert es genau die erste mit `finom_id`, `datum`, `betrag`, `gegenpartei`, `zweck`, `sha256` und Angaben; ohne Datei oder ohne Tabelle `zuordnung` eine leere Liste, und es wird nichts angelegt.
- **AC-2:** Given ein offener Anhang mit Rechnungsnummer „RE-2026-118“ und eine zugeordnete Zahlung, deren Beleg dieselbe Nummer trägt / When `belegt_mit` läuft / Then liefert es diese Zahlung mit dem `sha256` ihres Belegs; trägt der Beleg eine andere Nummer und ein anderes Datum bei gleichem Betrag und Namen (Monatsrechnung), liefert es nichts.
- **AC-3:** Given gleicher Betrag und gleiches Datum bei Anhang und zugeordnetem Beleg, aber ohne Nummer / When `belegt_mit` läuft / Then gilt die Zahlung als belegt; mehrere solche Zahlungen: die mit dem besten Rang nach `_bewerte`.
- **AC-4:** Given `[zuordnung] ab` gesetzt, ein offener Anhang, dessen Beleg einer zugeordneten Zahlung gleicht, und keine offene Zahlung / When `GET /api/aufgaben` / Then trägt der Eintrag in `stapel` `konto: {"belegt": "<Dateiname aus dem Index>"}` und `zahlungen: []`; die übrigen Felder sind unverändert.
- **AC-5:** Given ein offener Anhang mit Belegdatum nach heute − 7 Tage / When `GET /api/aufgaben` / Then trägt er `konto: {"bis": "<heute − 7 Tage>"}`, auch wenn eine belegte Zahlung passen würde; ein Anhang ohne jeden Treffer trägt `konto: {}`.
- **AC-6:** Given eine Konfiguration ohne `[zuordnung] ab` oder eine unlesbare `bewegungen.sqlite` / When `GET /api/aufgaben` / Then 200, kein Eintrag in `stapel` trägt `konto`, und die Anhänge erscheinen wie bisher.
- **AC-7:** Given BuHa im Browser (1440 px) mit einem offenen Anhang und einer passenden offenen Zahlung „Beispiel Werkstatt GmbH“, −4,90 € / When der Anhang gewählt ist / Then steht direkt unter „Warum offen“ die Zeile „Zahlung im Konto“ mit „Beispiel Werkstatt GmbH, 4,90 €, <TT.MM.>, ohne Beleg“ in Akzentfarbe und darunter „→ unten archivieren und zuordnen“; der Kasten „Gehört zu einer Zahlung?“ steht wie bisher.
- **AC-8:** Given BuHa mit einem offenen Anhang, dessen Dienst-Antwort `konto: {"belegt": "rechnung-118.pdf"}` trägt / When der Anhang gewählt ist / Then zeigt die Zeile „Schon belegt mit rechnung-118.pdf“ in Warnfarbe und „→ wahrscheinlich doppelt, weglassen“; ein Kasten „Gehört zu einer Zahlung?“ fehlt.
- **AC-9:** Given BuHa mit je einem Anhang mit `konto: {}`, `konto: {"bis": "2026-12-15"}` und ohne `konto` / When der Betreiber die Anhänge nacheinander wählt / Then zeigt die Zeile „Keine passende“ (ohne zweite Zeile), dann „Noch nicht prüfbar“ mit „Konto reicht erst bis 15.12.“, beim dritten fehlt die Zeile „Zahlung im Konto“.
- **AC-10:** Given BuHa mit einem Anhang, dessen einzige passende offene Zahlung einem anderen Anhang zugeordnet wird / When der Betreiber danach den ersten Anhang wählt / Then zeigt die Zeile nicht mehr die Zahlung, sondern den Fall aus `konto`.
- **AC-11:** Given BuHa mit 390 px Breite und ein Anhang mit Fall 1 / When der Anhang angezeigt wird / Then steht die Zeile ohne waagerechtes Rollen und ohne abgeschnittenen Text, hell und dunkel lesbar.

## Was darf sich nicht ändern

- Kasten „Gehört zu einer Zahlung?“, Zuordnen, Knopfbeschriftung, Reihenfolge der übrigen Angaben.
- Alle bestehenden Felder von `GET /api/aufgaben`; Zahlungsliste, Belege, Buchungen.
- Nichts wird geschrieben: Datenbank, Archiv, Manifest und Merkliste bleiben unberührt (alles nur lesend, auch in der Abnahme-Instanz).

## Test Plan

- Unit (`tests/test_zuordnung.py`): AC-1 bis AC-3 mit erfundener `bewegungen.sqlite` im Testordner.
- Dienst (`tests/test_dienst.py`): AC-4 bis AC-6 über den aiohttp-Testclient.
- Oberfläche (`tests/test_oberflaeche.py`, Playwright Chromium und WebKit): AC-7 bis AC-11, 1440 px und 390 px, hell und dunkel.
- Alle zuerst rot, dann grün; danach die drei Testdateien komplett.

## Definition of Done

- Alle AC-Tests grün, betroffene Testdateien grün, CI grün.
- Durchlauf in BuHa lokal mit erfundenen Daten als Bildbeleg (Fälle 1–4).
- Auf dem Server ausgeliefert; Issue #219 mit Ergebnis kommentiert und geschlossen.

## Klarstellungen

Tech Lead, 27.12.2026, während der Umsetzung:

- **Fall 5 umfasst eine fehlende `bewegungen.sqlite`.** Ist `[zuordnung] ab` gesetzt, die Datei aber nicht vorhanden, trägt kein Eintrag `konto` (keine Zeile). Sonst zeigte die Zeile „Keine passende“, obwohl keine Kontodaten vorliegen. `lies_belegte_zahlungen` selbst liefert bei fehlender Datei weiter eine leere Liste (AC-1).
- **Belegter Beleg ohne Eintrag im Index:** Ohne Dateinamen kann Fall 3 nichts nennen; eine solche Zahlung zählt für Fall 3 nicht, der Anhang fällt auf Fall 4 zurück. Ein unlesbarer Index ergibt Fall 5.
- **Grenze von Fall 2:** „nach `bis`“ heißt echt später; ein Anhang genau am Tag `bis` ist prüfbar.
- **Index nur, wenn er gebraucht wird (Prüfbefund F002):** Den Index braucht nur Fall 3 (Dateiname). Gibt es im Zeitraum keine belegte Zahlung, steht Fall 4 ohne Index fest; der Index wird dann nicht gelesen, und ein unlesbarer Index ändert daran nichts. Fall 5 gilt, wenn der Index für Fall 3 gelesen werden muss und nicht lesbar ist.
- **Index in falscher Form (Prüfbefund F001):** Ein Index mit gültigem JSON in falscher Form ist ein beschädigtes Archiv; die bestehenden Lesestellen des Dienstes (`_kandidaten`, `_quellen`) behandeln ihn ebenso ohne eigene Abfangung, dieselbe Anfrage scheitert also schon vor #219. Kein eigener Schutz in diesem Schritt.
