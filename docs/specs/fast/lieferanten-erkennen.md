# Mini-Spec: Bekannte Lieferanten sicher erkennen, „Stimmt so“ wirkt beim nächsten Beleg

Issue: #2. Workflow: `lieferanten-erkennen`, Fast Track. Nur Regeln, kein Modell (Namen, Wortlisten, Vergleich der Schreibweise).

## Problem und Ziel

Belege bekannter Lieferanten landen als „Lieferant mehrdeutig“ in der Prüfung, und nach „Stimmt so“ kommt dieselbe Frage beim nächsten Beleg wieder. Drei Ursachen im Code (Befund im Intake-Kommentar):

1. `namenswoerter` zählt nur Wörter ab vier Buchstaben; ein Kurzname wie „MuP“ ist nie ein Treffer.
2. `_ohne` blendet nur die eigenen Namen (`[erkennung] empfaenger`) aus, nicht die eigene Anschrift. Der eigene Ort steht auf jedem Beleg als Empfängeranschrift und passt auf einen Lieferanten, der den Ort im Namen trägt (Gleichstand). `haeufige_woerter` fängt das erst ab 20 Belegtexten.
3. `Speicher.entscheide` legt bei „Stimmt so“ keine Regel an, und Regeln gelten je Personenkonto. Ist das Konto beim nächsten Beleg wieder mehrdeutig, greift nichts.

Danach: Die eigene Anschrift zählt nie als Treffer, Kurznamen mit drei Buchstaben zählen als ganzes Wort, und jede Entscheidung (bestätigt oder geändert) gilt für jeden weiteren Beleg mit derselben Aussteller-Schreibweise.

## Lösung

- **Eigene Anschrift:** neuer Schlüssel `[erkennung] anschrift` (Liste, z. B. `["Musterstadt", "Erfundener Weg"]`), Feld `Regeln.anschrift`. Ihre Namenswörter werden in `schlage_vor` genauso ausgeblendet wie die eigenen Namen. Die Belegerkennung (`erkennung.py`, Empfängerprüfung) nutzt das Feld nicht.
- **Kurznamen:** `namenswoerter` nimmt Wörter ab drei Buchstaben. Ein Wort mit genau drei Buchstaben trifft nur als ganzes Wort (Wortgrenzen), beim Zählen in `_erkenne` wie beim Ausblenden in `_ohne`; Wörter ab vier Buchstaben treffen wie bisher auch als Teil eines Worts. Häufige kurze Füllwörter (und, der, die, das, den, dem, des, für, von, mit, bei, zum, zur, the, and, for, ltd, inc, llc, ohg, plc) kommen zu `ALLERWELTSWOERTER`.
- **Bekannte Aussteller:** kein neues Speicherfeld. `belege kontieren` leitet bei jedem Lauf aus den gespeicherten Entscheidungen (Tabelle `entscheidung`) und den Angaben der entschiedenen Belege eine Zuordnung *Aussteller-Schreibweise → (Konto, Gegenkonto, Schlüssel)* ab; je Schreibweise gilt die jüngste Entscheidung. Hat das Konto eine Regel, die jünger ist als diese Entscheidung, gelten Gegenkonto und Schlüssel der Regel. Schreibweise = Aussteller vereinheitlicht (klein, nur Buchstaben und Ziffern, einfache Leerzeichen); Belege ohne Aussteller tragen nichts bei.
- `schlage_vor` bekommt diese Zuordnung (`bekannt`). Steht die Schreibweise des Belegs darin, gilt das Konto als erkannt ohne Namensvergleich, mit den Werten wie bei einer Regel (`regel=True`, Schlüssel aus dem Beleg hat wie bisher Vorrang) → Stufe „sicher“. Sonst wie bisher.
- `Speicher.lese` liefert dafür zusätzlich die Entscheidungen mit Werten und Zeitpunkt und die Zeitpunkte der Regeln; Schema, `entscheide` und dessen Rückgabe („Regel entstand“) bleiben unverändert.

## Scope

| Datei | Änderung |
|---|---|
| `src/belege/kontierung.py` | `namenswoerter` ab drei Buchstaben, Wortgrenzen für Dreibuchstaben-Wörter in `_erkenne`/`_ohne`, Füllwörter, Parameter `bekannt` in `schlage_vor`, Hilfsfunktion für die Zuordnung |
| `src/belege/buchungen.py` | `Speicher.lese` liefert Entscheidungen mit Werten und Regel-Zeitpunkte |
| `src/belege/cli.py` | `cmd_kontieren`: Zuordnung bauen, eigene Namen plus Anschrift und `bekannt` an `schlage_vor` |
| `src/belege/erkennung.py`, `src/belege/config.py` | Feld `anschrift` lesen |

Rund 50 Zeilen App-Code. Dazu `config.example.toml`, `docs/einrichtung.md`, `docs/architektur.md` (Abschnitt Kontierung). Tests: `tests/test_kontierung.py`, `tests/test_buchungen.py`, `tests/test_cli.py`, nur erfundene Namen und Orte. Nicht dabei: Hinweistext beim Prüfen (#15), Tastenkürzel (#16).

## Acceptance Criteria

- **AC-1:** Given Lieferant „MuP Service“ und Lieferant „Musterstadt Druck“ im Kontoblatt, `anschrift = ["Musterstadt"]` / When ein Beleg von „MuP Service“ mit Empfängeranschrift in Musterstadt vorgeschlagen wird / Then ist das Konto von „MuP Service“ gewählt und der Grund nicht „Lieferant mehrdeutig“.
- **AC-2:** Given dieselben Lieferanten und `anschrift = ["Musterstadt"]` / When in einem Beleg nur „Musterstadt“ trifft / Then gibt es keinen Lieferanten-Vorschlag (Grund „Lieferant unbekannt“); ohne `anschrift` wäre „Musterstadt Druck“ gewählt (Gegenprobe).
- **AC-3:** Given ein Lieferant „MuP Service“ / When der Text „MuPa“ oder „Kmup“ enthält, aber nicht „MuP“ als eigenes Wort / Then zählt das nicht als Treffer für „MuP“; Füllwörter wie „und“ oder „für“ zählen nie.
- **AC-4:** Given ein Beleg der Schreibweise „Erfunden Druck GmbH“ wurde mit „Stimmt so“ auf Konto 70020 / Gegenkonto 6600 / Schlüssel 401 entschieden und das Konto ist sonst mehrdeutig / When ein zweiter Beleg derselben Schreibweise (auch in anderer Groß- und Kleinschreibung oder Zeichensetzung) kontiert wird / Then lautet der Vorschlag 70020 / 6600 / 401 mit Stufe „sicher“.
- **AC-5:** Given für dieselbe Schreibweise gibt es zwei Entscheidungen / When kontiert wird / Then gilt die jüngere; ist für deren Konto eine Regel jünger als die Entscheidung, gelten Gegenkonto und Schlüssel dieser Regel.
- **AC-6:** Given ein Beleg ohne Aussteller oder mit einer noch nie entschiedenen Schreibweise / When kontiert wird / Then läuft die Erkennung wie bisher über die Namenswörter; alle bisherigen Tests in `tests/test_kontierung.py` bleiben grün.
- **AC-7:** Given `config.toml` ohne `anschrift` / When `belege kontieren` läuft / Then funktioniert es wie bisher (leere Liste), und die Belegerkennung ändert ihr Ergebnis durch `anschrift` nie.

## Was darf sich nicht ändern

- Tabellen in `buchungen.sqlite`: kein neues Feld, keine Änderung, keine Löschung; `entscheidung` und `regel` bleiben nur ergänzend.
- `Speicher.entscheide`: Verhalten und Rückgabewert unverändert.
- Empfängerprüfung der Belegerkennung (`erkennung.py`).
- Archiv und Originale (GoBD).

## Test Plan

- `tests/test_kontierung.py`: AC-1 bis AC-3 mit erfundenen Lieferanten; AC-4 bis AC-6 mit einer Zuordnung `bekannt` (Vorschlag, Stufe, Vorrang Regel nach Zeitpunkt, ohne Aussteller wie bisher).
- `tests/test_buchungen.py`: `lese` liefert Entscheidungen mit Werten und Zeitpunkt, auch für „bestätigt“.
- `tests/test_cli.py`: Durchlauf `kontieren` mit erfundenem Kontoblatt: erster Beleg entschieden („Stimmt so“ über `entscheide`), zweiter Beleg derselben Schreibweise danach „sicher“ (AC-4 Ende zu Ende); `config.toml` ohne `anschrift` läuft (AC-7).
- Zuerst rot, dann grün; danach die drei Testdateien vollständig.

## Definition of Done

- Alle AC durch Tests belegt, betroffene Testdateien grün.
- Ausgeliefert auf den Server (docs/betrieb.md), dort `[erkennung] anschrift` mit der eigenen Anschrift in `config.toml` gesetzt, `belege kontieren` gelaufen und die offenen Vorschläge auf dem Server geprüft; Ergebnis und Zahlen bleiben dort, ins Issue nur „geprüft, Befund ja/nein“.
- In BuHa im Browser die Prüfansicht selbst angesehen (ADR-0005), nur mit erfundenen Daten in Bildern.
