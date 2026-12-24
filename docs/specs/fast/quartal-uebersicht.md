# Mini-Spec: Übersicht je Quartal in BuHa

Issue: #109 (Epic #37, Schritt 3 von 4, Gesamtauftrag #25). Workflow: `quartal-uebersicht`, Fast Track. Baut auf #108 auf (`uebergaben.py`, Spec `docs/specs/fast/quartal-nachlieferung.md`) und #23 (`buchungen.Speicher.gebuchte`). Folgeschritt: #110 (Knopf „Paket erzeugen und herunterladen“, Tabelle „Bisherige Übergaben“). Entscheidungen: ADR-0013 (eigene Seite „Übergabe“, Entwurf A; Paket auch bei Offenem), ADR-0011 (Zahlungen ohne Beleg erst ab Startdatum), ADR-0012 (Buchungen prüfen in der Aufgabenliste). Gestaltung: Entwurf A, Freigabe und Texte wörtlich in #23 (Kommentar „Freigabe des Betreibers“, 23.12.2026).

## Problem und Ziel

Vor der Übergabe ans Steuerbüro sieht man in BuHa nicht, was von einem Quartal schon ins Paket käme und was noch offen ist. Nach diesem Schritt hat BuHa in der Leiste den Eintrag „Übergabe“. Die Seite zeigt je Quartal (Reiter) zwei Kästen: „Kommt ins Paket“ (was das nächste Paket enthalten würde) und „Noch offen“ (was erst mit einer Nachlieferung kommt), mit Sprung zur Aufgabenliste. Die Seite liest nur; Knopf und Liste der Übergaben kommen mit #110.

## Scope

App-Code rund 210 Zeilen in 7 Dateien. Die vier Oberflächen-Dateien (Seite, Verhalten, Aussehen, Texte) sind eine Einheit und lassen sich nicht sinnvoll trennen; ein Schnitt in „Dienst“ und „Oberfläche“ ergäbe einen Schritt ohne sichtbares Ergebnis (Tech-Lead-Entscheidung, Grenze 5 Dateien bewusst überschritten, Zeilengrenze eingehalten).

| Datei | Änderung | Zeilen |
|---|---|---|
| `src/belege/uebergaben.py` | `quartale(ab, heute)` und `uebersicht(k, quartal, bis_zahlungen)`, nur lesend | ~45 |
| `src/belege/buchungen.py` | `gebuchte`: je gebuchtem Beleg `geprueft` (hat Entscheidung) | ~1 |
| `src/belege/dienst.py` | `GET /api/uebergabe` | ~30 |
| `src/belege/texte_de.py` | Texte der Seite (wörtlich aus der Freigabe) | ~20 |
| `src/belege/web/index.html` | Leisten-Eintrag „Übergabe“, Abschnitt `#uebergabe` | ~20 |
| `src/belege/web/app.js` | Ansicht `#uebergabe`: Laden, Reiter, Kästen, Fehler | ~70 |
| `src/belege/web/app.css` | Reiter, zwei Kästen | ~25 |

Tests (zählen nicht): `tests/test_uebergaben.py`, `tests/test_dienst.py`, `tests/test_oberflaeche.py`; nur erfundene Daten. Doku: README (Phase/BuHa-Seiten), `docs/architektur.md` (Schnittstelle).

Nicht dabei: Knopf „Paket erzeugen und herunterladen“ samt Hinweissatz, Sperre bei fehlenden Nummern, Tabelle „Bisherige Übergaben“, Download (alles #110); Zugriff über Claude; Handy-Feinschliff (Desktop zuerst, ADR); Änderungen an Paket, Anleitung oder `uebergib`.

## Festlegungen

**Quartale (Reiter).** Vom Quartal des Startdatums `[zuordnung] ab` (ADR-0011) bis zum laufenden Quartal (Datum Europe/Berlin), älteste zuerst. Ohne Startdatum nur das laufende Quartal. Vorgewählt ist das Vorquartal, wenn es in der Liste steht (übergeben wird nach Quartalsende), sonst das laufende. Beschriftung „<n>. Quartal <Jahr>“.

**„Kommt ins Paket“** = genau die Auswahl, die `uebergib` (#108) für dieses Quartal jetzt treffen würde, also nur noch nie Übergebenes:
- „Buchungen mit Beleg“: gebuchte Belege des Quartals (`gebuchte`), deren `sha256` nicht in `uebergabe_beleg` steht.
- „davon von dir geprüft“: davon die mit Entscheidung (bestätigt oder geändert).
- „Zahlungen ohne Beleg, mit Grund“: `lies_ohne_beleg` des Quartals, deren `finom_id` nicht in `uebergabe_zahlung` steht.
- „Ausgaben · Einnahmen“: Summe der Beträge dieser Buchungen mit Kreditor (Ausgaben) bzw. Debitor (Einnahmen) als Personenkonto, also das, was der Buchungsstapel bucht. Zahlungen ohne Beleg zählen nicht mit, sie gehen nur als Liste mit und werden nicht gebucht. Format `6.214,37 €`.

**„Noch offen“** (offene Belege aus `gebuchte`, Grund nach #23):
- „Buchungen zum Prüfen“: Grund „unsicher“; das sind die Belege, die die Aufgabenliste unter „Buchungen zum Prüfen“ zeigt. Link „<n> prüfen ›“ zur Aufgabenliste (`/`), nur bei n > 0.
- „Zahlungen ohne Beleg“: offene Zahlungen des Quartals nach derselben Regel wie die Aufgabenliste (#84: ab Startdatum, mindestens 7 Tage alt), damit die Zahl mit der Liste übereinstimmt, zu der der Link führt. Link „<n> ansehen ›“ zur Aufgabenliste, nur bei n > 0.
- „Beleg mit mehreren Steuersätzen“: Grund „mehrere Steuersätze“, ohne Link.
- **Zusatzzeile „Andere offene Belege“** (nicht im freigegebenen Entwurf): alle übrigen offenen Gründe (ohne Datum, ohne Betrag, ohne Konto, weder Kreditor noch Debitor, Gutschrift, Art unbekannt), ohne Link, **nur sichtbar bei n > 0**. Ohne diese Zeile würde die Seite Offenes verschweigen, das nicht ins Paket kommt.

**Schnittstelle `GET /api/uebergabe`** (angemeldet, wie alle `/api`-Wege). Antwort: `{"quartale": [{"quartal": "2026-4", "jahr": 2026, "nr": 4, "kommt": {"buchungen", "geprueft", "zahlungen", "ausgaben", "einnahmen"}, "offen": {"pruefen", "zahlungen", "mehrere", "andere"}}], "gewaehlt": "2026-4"}`; Beträge in Cent. Fehlt `buchungen.sqlite`: Buchungszahlen 0, Antwort 200. Unlesbare Datenbank: 503 mit `fehler`, die Seite zeigt die bekannte Fehlerzeile mit „Nochmal“. Nichts wird angelegt oder geändert (`uebergaben.sqlite` nur lesend, fehlt sie: leer; `buchungen.sqlite`, `bewegungen.sqlite`, Archiv nur lesend).

**Seite** (Texte wörtlich aus der Freigabe): Leiste „Aufgaben“, „Belege“, „Übergabe“ (Adresse `/#uebergabe`, `aria-current` wie bei den anderen); Überschrift „Übergabe ans Steuerbüro“; Einleitung „Einmal im Quartal entsteht hier das Paket fürs Steuerbüro: Buchungen im DATEV-Format und die Belege dazu. Du lädst es herunter und schickst es wie gewohnt weiter.“; Reiter je Quartal; Kasten „Kommt ins Paket“ mit Untertitel „Buchungen fertig vorkontiert, die Belege hängen daran.“; Kasten „Noch offen“ mit Untertitel „Das kommt erst mit einer Nachlieferung, sobald es erledigt ist.“. Kästen nebeneinander (Desktop), unter 720 px untereinander. Reiterwechsel ohne neue Anfrage. Farben und Abstände aus `app.css`.

## Acceptance Criteria

- **AC-1:** Given erfundene Daten für 2026-4 mit drei gebuchten Belegen (einer mit Entscheidung; Kreditoren über 100,00 € und 20,50 €, Debitor über 1.000,00 €), zwei unsicheren, einem mit mehreren Steuersätzen, einer Gutschrift, zwei Zahlungen ohne Beleg mit Grund und einer offenen Zahlung, die 8 Tage alt ist / When angemeldet `GET /api/uebergabe` kommt / Then steht für 2026-4 `kommt` = 3 Buchungen, 1 geprüft, 2 Zahlungen, Ausgaben 12050, Einnahmen 100000 und `offen` = 2 prüfen, 1 Zahlung, 1 mehrere, 1 andere.
- **AC-2:** Given für 2026-4 ist eine erste Übergabe mit zwei der drei Belege und einer der zwei Zahlungen festgehalten / When die Übersicht kommt / Then zählt `kommt` nur noch 1 Buchung und 1 Zahlung, und die Summen enthalten nur diese Buchung.
- **AC-3:** Given Startdatum 2026-10-01 / When die Übersicht am 05.01.2027 kommt / Then sind die Quartale 2026-4 und 2027-1 (in dieser Reihenfolge) und 2026-4 ist vorgewählt; am 23.12.2026 nur 2026-4, vorgewählt; ohne Startdatum am 23.12.2026 nur 2026-4.
- **AC-4:** Given eine offene Zahlung im Quartal, die erst 3 Tage alt ist / When die Übersicht kommt / Then zählt sie nicht unter `offen.zahlungen` (wie in der Aufgabenliste).
- **AC-5:** Given `buchungen.sqlite`, `bewegungen.sqlite` und Archiv vorhanden, `uebergaben.sqlite` fehlt / When die Übersicht kommt / Then sind alle vorhandenen Dateien Byte für Byte unverändert und `uebergaben.sqlite` gibt es danach nicht; fehlt `buchungen.sqlite`, ist die Antwort 200 mit Buchungszahlen 0 und die Datei entsteht nicht.
- **AC-6:** Given keine Anmeldung / When `GET /api/uebergabe` kommt / Then 401 ohne Zahlen.
- **AC-7:** Given angemeldet mit den Daten aus AC-1 (Desktop-Breite) / When „Übergabe“ in der Leiste angeklickt wird / Then steht die Adresse auf `/#uebergabe`, der Eintrag trägt `aria-current="page"`, und die Seite zeigt Überschrift, Einleitung, Reiter „4. Quartal 2026“, die beiden Kästen mit Untertiteln und Zeilen wörtlich wie in der Freigabe, die Zahlen aus AC-1 und „120,50 € · 1.000,00 €“; die beiden Kästen stehen nebeneinander.
- **AC-8:** Given zwei Quartale mit verschiedenen Zahlen / When der andere Reiter angeklickt wird / Then zeigen die Kästen dessen Zahlen, der Reiter ist als gewählt markiert, und es geht keine weitere Anfrage an `/api/uebergabe`.
- **AC-9:** Given 2 Buchungen zum Prüfen und 1 offene Zahlung / When „2 prüfen ›“ bzw. „1 ansehen ›“ angeklickt wird / Then ist die Aufgabenliste zu sehen; bei 0 steht nur „0“ ohne Link; „Andere offene Belege“ erscheint nur bei mindestens einem solchen Beleg.
- **AC-10:** Given die Seite „Übergabe“ / When sie angezeigt wird / Then gibt es keinen Knopf „Paket erzeugen und herunterladen“ und keinen Abschnitt „Bisherige Übergaben“ (kommt mit #110).
- **AC-11:** Given `/api/uebergabe` antwortet mit einem Fehler / When die Seite lädt / Then erscheint die Fehlerzeile mit „Nochmal“, und nach erfolgreichem „Nochmal“ stehen die Kästen da.
- **AC-12:** Given die Seiten „Aufgaben“ und „Belege“ / When zwischen allen drei Einträgen der Leiste gewechselt wird / Then zeigt jede Ansicht nur ihren Inhalt, und die bisherigen Tests von Aufgaben und Belegen bleiben grün.

## Was darf sich nicht ändern

- `uebergib`, Paket, Anleitung und `belege datev-uebergabe` (Tests aus #23 und #108 bleiben grün).
- Aufgabenliste und Belege-Ansicht, Tastaturbedienung, Anmeldung; `/api/aufgaben` unverändert.
- Archiv und alle Datenbanken werden nur gelesen.

## Test Plan

- `tests/test_uebergaben.py`: AC-1 bis AC-5 über `quartale` und `uebersicht` mit der erfundenen Datenbank aus `_quartal_bestand`.
- `tests/test_dienst.py`: AC-1, AC-3, AC-6 über `GET /api/uebergabe` mit festem `jetzt`.
- `tests/test_oberflaeche.py` (Playwright, Chromium und WebKit): AC-7 bis AC-12.
- Alle zuerst rot, dann grün; danach die drei Testdateien komplett.

## Manuelle Test-Schritte

Keine (Projektregel). In /60-validate startet Claude den Dienst lokal mit erfundenen Daten, spielt die Seite in Desktop-Breite durch (hell und dunkel selbst geprüft, dem Betreiber nur hell), und prüft auf der Abnahme-Instanz nur lesend, dass die Zahlen zu `belege datev-uebergabe -o` und zur Aufgabenliste passen; nur Zahlen ins Issue.

## Definition of Done

- Alle AC-Tests grün, betroffene Testdateien und CI grün; Funktionen höchstens 50 Zeilen, App-Code höchstens 250 Zeilen.
- README und `docs/architektur.md` ergänzt; nach Auslieferung auf dem Server eingeschaltet.
- Kein echter Beleg und keine echte Zahlung in Tests, Spec oder Issue.

## Implementation Details

- **Startdatum gilt nur für Reiter und offene Zahlungen** (Adversary F002, Tech Lead 23.12.2026): Die Buchungszahlen zählen alle Belege des Quartals aus `gebuchte`, so wie `uebergib` (#108) sie auswählt; `[zuordnung] ab` begrenzt nur die Reiter und die offenen Zahlungen (#84).

## Known Limitations

- **SQLite-Begleitdateien** (Adversary F001): „Byte für Byte unverändert“ gilt für die Datenbankdateien selbst. Liegt eine Datenbank im WAL-Modus, legt SQLite beim Lesen `-wal`/`-shm` daneben an; so ist es bei allen bisherigen Lesewegen, am Inhalt ändert das nichts.

## Changelog

- 2026-12-23: Mini-Spec erstellt
- 2026-12-23: Implementation Details und Known Limitations aus dem Adversary-Dialog (F001, F002)
