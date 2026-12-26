# Mini-Spec: „Kein Beleg nötig“ als Regel je Gegenpartei (#155)

Issue: #155 (Teil von Epic #152, Schritt 3). Workflow: `belegquelle-je-lieferant`, Fast Track.

## Aufteilung von #155 (Tech-Lead-Entscheidung)

#155 verlangt drei Dinge: (a) „Kein Beleg nötig“ als Regel je Gegenpartei, (b) die Belegquelle je Gegenpartei merken, sichtbar und änderbar, (c) für offene Zahlungen gezielt im Postfach nach dieser Quelle suchen. Zusammen sprengt das die Grenze je Änderung (4–5 Dateien, ±250 Zeilen App-Code). Deshalb: **dieses Issue liefert (a)**; (b) und (c) werden eigene Issues im Epic #152 (zuerst (b), dann (c), weil (c) die gemerkte Quelle braucht). (a) steht für sich und räumt sofort die Zahlungen ab, die nie einen Beleg haben (Steuer, Einlagen, Bescheide).

## Problem und Ziel

Heute gilt „Kein Beleg nötig“ (#84) nur für eine einzelne Zahlung. Regelmäßige Zahlungen ohne Belegpflicht (Steuer, Einlagen und Entnahmen, Lastschriften mit Jahresbescheid) müssen jedes Mal einzeln weggeklickt werden. Nach diesem Schritt kann der Betreiber beim Wegklicken wählen: „Für alle Zahlungen an diese Gegenpartei merken“. Zahlungen an diese Gegenpartei, zu denen kein Beleg zugeordnet ist, fallen dann nicht mehr als Aufgabe an, auch künftige. Die Regel ist in der Web-App sichtbar und lässt sich aufheben.

## Grundlage

- ADR-0011 (Zahlungen ohne Beleg ab Startdatum), Spec `zahlung-ohne-beleg` (#84), #108 (Übergabe zeigt „Kein Beleg nötig“-Zahlungen mit Grund), ADR-0008 (Archiv unveränderbar: nichts am Archiv ändert sich).
- Bausteine: `zuordnung.Speicher`, `lies_offene_zahlungen`, `lies_ohne_beleg`, `erkennung.normiert`, `/api/aufgaben`, `_zahlung_schreiben`, die Leiste mit „Rückgängig“.
- Neue ADR: 0022 (Regel je Gegenpartei wirkt beim Lesen, nicht durch Kopieren in Einzeleinträge).

## Festlegungen

**Schlüssel.** Eine Gegenpartei wird über `erkennung.normiert(gegenpartei)` erkannt (Buchstaben und Ziffern, Großschrift). Eine leere Gegenpartei (Schlüssel leer) kann keine Regel bekommen.

**Speicher.** Neue Tabelle `ohne_beleg_regel (schluessel TEXT PRIMARY KEY, name TEXT NOT NULL, grund TEXT NOT NULL, zeitpunkt TEXT NOT NULL, programm TEXT NOT NULL)` in `daten/bewegungen.sqlite` (`name` = Gegenpartei, wie sie auf der auslösenden Zahlung stand; `grund` = sichtbarer Wortlaut wie bei #84). Es wird nichts in `ohne_beleg`, `zuordnung` oder `transaktion` kopiert oder geändert.

**Wirkung beim Lesen.** Eine Regel trifft jede Zahlung (erledigt, EUR, Betrag ≠ 0), deren normierte Gegenpartei dem Schlüssel entspricht und der **kein Beleg zugeordnet** ist (`zuordnung`) – unabhängig vom Datum der Regel, also auch künftige Zahlungen:
- `lies_offene_zahlungen` lässt diese Zahlungen weg (Aufgabenliste, Zähler, Annahme in `kein-beleg`/`beleg`).
- `lies_ohne_beleg` (Quartalsübergabe, #108) liefert sie zusätzlich mit dem Grund der Regel, sofern sie nicht schon einen Einzeleintrag haben (der Einzeleintrag gilt dann). Reihenfolge wie bisher nach Datum und `finom_id`.
- Wird einer Zahlung später (auch nachgereicht) ein Beleg zugeordnet, zählt sie wie jede Zahlung mit Beleg; die Regel greift für sie nicht mehr.
- Fehlt die Tabelle (alte Datenbank, nur lesend), gibt es keine Regeln; nichts wird angelegt.

**`POST /api/zahlungen/{finom_id}/kein-beleg`** nimmt zusätzlich `"immer": true`. Dann schreibt der Server in einem Schritt (eine Transaktion) den Einzeleintrag wie bisher **und** die Regel für die Gegenpartei dieser Zahlung (Name und Schlüssel liest der Server aus der offenen Zahlung, nie aus dem Körper). Hat die Zahlung keinen Namen (Schlüssel leer): 400 `{"fehler": "ohne-namen"}`, nichts geschrieben. Gibt es für den Schlüssel schon eine Regel, bleibt sie unverändert (erste gewinnt). Alles andere wie bei #84 (Grund 400, nicht offen 404, `nur_lesen` 403, Lauf-Sperre 409).

**`POST /api/zahlungen/{finom_id}/zurueck`** nimmt zusätzlich `"immer": true`: löscht den Einzeleintrag **und** die Regel dieser Gegenpartei. Ohne `immer` bleibt es beim Einzeleintrag; eine Regel bleibt bestehen.

**`POST /api/regeln/{schluessel}/aufheben`** löscht die Regel. `{schluessel}` besteht aus Buchstaben und Ziffern (1–100 Zeichen), sonst 404; es gibt keine Regel: 404; `nur_lesen`: 403 `{"fehler": "nur-lesen"}`; Anmeldung und Herkunftsschutz über `schutz`. Erfolg `{"ok": true}`. Bereits angelegte Einzeleinträge bleiben.

**`GET /api/aufgaben`** liefert zusätzlich `regeln`: je Regel `schluessel`, `name`, `grund`, `zeitpunkt` (Datum JJJJ-MM-TT), neueste zuerst; ist die Datenbank unlesbar, `[]`.

**Oberfläche (Desktop zuerst, ADR-0004).**
- Im Kasten „Kein Beleg nötig?“ einer Zahlung unter den Gründen ein Kästchen **„Für alle Zahlungen an {Name} merken“** (nicht vorgewählt; bei Zahlungen ohne Namen verborgen). Darunter bei gesetztem Kästchen der Satz „Gilt auch für künftige Zahlungen, solange kein Beleg zugeordnet ist. Du kannst die Regel unten in der Liste aufheben.“
- Nach dem Absenden zeigt die Leiste wie bisher „Kein Beleg nötig: {Name}“ mit „Rückgängig“; war das Kästchen gesetzt, nimmt „Rückgängig“ Einzeleintrag und Regel zurück. Alle Zahlungen der Regel verschwinden mit dem Neuladen der Liste.
- Am Ende der Aufgabenliste (vor dem Hinweis) die Gruppe **„Regeln: Kein Beleg nötig“** mit Anzahl; nur sichtbar, wenn es Regeln gibt. Je Zeile: Name, darunter Grund und „seit 30.11.2026“, rechts der Knopf „Aufheben“ (mindestens 44 px hoch). Nach „Aufheben“ lädt die Liste neu, die betroffenen Zahlungen stehen wieder darin. Fehler wie bei Zahlungen (Lauf 409, Netz).
- Die Gruppe zählt nicht zur Zahl an „Aufgaben“ und ist keine Pfeiltasten-Zeile.
- Schmale Bildschirme (unter 900 px): wie die übrigen Gruppen, kein waagerechtes Rollen bei 390 px.

Sichtbare Texte, wörtlich (neu in `texte_de.py`):

| Schlüssel | Wortlaut |
|---|---|
| `zahlung.immer` | Für alle Zahlungen an {name} merken |
| `zahlung.immer.hinweis` | Gilt auch für künftige Zahlungen, solange kein Beleg zugeordnet ist. Du kannst die Regel unten in der Liste aufheben. |
| `regeln.titel` | Regeln: Kein Beleg nötig |
| `regeln.anzahl.eins` | 1 Regel |
| `regeln.anzahl.viele` | {n} Regeln |
| `regeln.seit` | {grund} · seit {datum} |
| `regeln.aufheben` | Aufheben |

## Acceptance Criteria

- **AC-1:** Given eine offene Zahlung mit Gegenpartei / When „Kein Beleg nötig“ mit `immer` gewählt wird / Then sind Einzeleintrag und Regel gespeichert und jede andere Zahlung derselben normierten Gegenpartei ohne zugeordneten Beleg fehlt in der Liste und im Zähler.
- **AC-2:** Given eine Regel / When später eine neue Zahlung derselben Gegenpartei ohne Beleg im Bestand steht / Then erscheint sie nicht in der Aufgabenliste; Zahlungen anderer Gegenparteien bleiben unberührt.
- **AC-3:** Given eine Regel und eine Zahlung dieser Gegenpartei mit zugeordnetem Beleg / When die Listen gelesen werden / Then bleibt die Zuordnung maßgeblich: die Zahlung steht nicht unter „Kein Beleg nötig“ der Übergabe.
- **AC-4:** Given eine Regel / When die Quartalsübergabe die Zahlungen ohne Beleg liest (`lies_ohne_beleg`) / Then stehen alle von der Regel getroffenen Zahlungen des Zeitraums mit dem Grund der Regel darin, ohne Doppelung bei vorhandenem Einzeleintrag.
- **AC-5:** Given eine Zahlung ohne Namen / When `immer` gesendet wird / Then antwortet der Server 400 `ohne-namen` und schreibt weder Einzeleintrag noch Regel; die Oberfläche zeigt das Kästchen für solche Zahlungen gar nicht.
- **AC-6:** Given eine Regel / When „Aufheben“ (`/api/regeln/{schluessel}/aufheben`) gewählt wird / Then ist die Regel weg, ihre Zahlungen stehen wieder in der Liste, bestehende Einzeleinträge bleiben; unbekannter Schlüssel 404.
- **AC-7:** Given `immer` bei „Rückgängig“ / When `zurueck` mit `immer` läuft / Then sind Einzeleintrag und Regel gelöscht; ohne `immer` bleibt die Regel.
- **AC-8:** Given die Abnahme-Instanz (`nur_lesen`), fremde Herkunft oder fehlende Anmeldung / When einer der neuen Schreibwege oder `immer` genutzt wird / Then 403 bzw. 401 und nichts geschrieben.
- **AC-9:** Given Regeln vorhanden / When die Aufgabenliste in der Web-App geöffnet wird (Desktop 1280 px und schmal 390 px) / Then steht die Gruppe „Regeln: Kein Beleg nötig“ mit Name, Grund, Datum und „Aufheben“ da, und das Kästchen im Zahlungskasten merkt eine neue Regel in einem Durchlauf mit Aufheben und Neuladen.
- **AC-10:** Given eine alte Datenbank ohne Tabelle `ohne_beleg_regel` / When gelesen wird / Then verhält sich alles wie bisher, ohne dass eine Datei angelegt oder verändert wird.

## Was darf sich nicht ändern

- Archiv, Manifest, `transaktion` und `zuordnung` bleiben unberührt; es gibt keine Probeläufe gegen das echte Archiv.
- Das Verhalten von #84 ohne `immer` (Einzeleintrag, Rückgängig) bleibt unverändert.
- Der tägliche Lauf (`scripts/taeglicher-lauf.sh`, `belege zuordnen`) wird nicht angefasst.

## Nicht dabei

- Belegquelle je Gegenpartei merken, anzeigen, ändern (eigenes Issue); gezielte Postfachsuche (eigenes Issue).
- Den Grund einer bestehenden Regel ändern (Aufheben und neu setzen genügt); Regeln nach Betrag, Zeitraum oder Teilname.
- Regeln für Zahlungen in Fremdwährung (die Aufgabenliste führt sie ohnehin nicht).

## Test Plan

Tests nur mit erfundenen Zahlungen und Namen; zuerst rot.
- `tests/test_zuordnung.py`: Regel trifft offene Zahlungen (AC-1/2), Zuordnung hat Vorrang (AC-3), `lies_ohne_beleg` mit Regel ohne Doppelung (AC-4), alte Datenbank ohne Tabelle, nur lesend (AC-10).
- `tests/test_dienst.py`: `immer` (AC-1, AC-5), `zurueck` mit und ohne `immer` (AC-7), `aufheben` (AC-6), `regeln` in `/api/aufgaben`, Schutz und `nur_lesen` (AC-8).
- `tests/test_oberflaeche.py`: Playwright mit erfundenen Daten: Kästchen setzen, Leiste, Gruppe „Regeln“, Aufheben, Neuladen; Desktop 1280 px und 390 px (AC-9).
- Durchlauf als Nutzer in der Web-App im Simulator-Ersatz (Browser) mit dem ausgelieferten Stand, Bilder nur hell.

- Klarstellung nach dem Adversary-Dialog (zu AC-6): `{schluessel}` ist der gespeicherte Schlüssel (1–200 Zeichen, ohne Leerraum, Schrägstrich und Steuerzeichen, auch Umlaute und Sonderzeichen); Namen mit längerem Schlüssel bekommen beim Anlegen mit `immer` 400 `{"fehler": "name-zu-lang"}`, nichts wird geschrieben.

## Scope

App-Code rund 150 Zeilen in fünf Dateien: `src/belege/zuordnung.py` (Tabelle, Lesen mit Regeln, `Speicher`-Methoden), `src/belege/dienst.py` (`immer`, `aufheben`, `regeln`), `src/belege/web/app.js`, `src/belege/web/index.html`, `src/belege/texte_de.py`. Dazu `docs/adr/0022-…md`, `docs/adr/README.md`, README (Aufgaben, ein Absatz). Keine neuen Abhängigkeiten, keine neuen Berechtigungen, keine neuen Konfigurationsschlüssel.

## Definition of Done

Tests zuerst rot, dann grün; Build und alle Tests grün; Durchlauf als Nutzer in der Web-App belegt (Desktop und schmal, hell); ADR-0022 und README aktualisiert; ausgeliefert und eingeschaltet; Issues für Belegquelle und gezielte Suche angelegt und im Epic #152 vermerkt.
