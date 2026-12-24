# Mini-Spec: Zahlungen ohne Beleg in der Aufgabenliste

Issue: #84 (Epic #36). Workflow: `zahlung-ohne-beleg`, Fast Track.

## Problem und Ziel

Der tägliche Lauf ordnet seit #19 Zahlungen eindeutig passenden Belegen zu (`zuordnung` in `daten/bewegungen.sqlite`). Zahlungen, zu denen kein Beleg gefunden wurde, fallen heute nirgends auf. Nach diesem Schritt stehen sie in BuHa unter „Aufgaben“ als Gruppe „Zahlungen ohne Beleg“. Der Betreiber schickt entweder den fehlenden Beleg ans Belegpostfach (die Zahlung verschwindet nach der nächsten Zuordnung von selbst) oder wählt „Kein Beleg nötig“ mit Grund; der Grund wird mit Zeitpunkt gespeichert.

## Grundlage

- Betreiber-Entscheidung 23.12.2026 (Issue #84, Kommentar „Entscheidung des Betreibers (23.12.2026)“, ADR-0011): **Entwurf A** „eine Liste, zwei Gruppen“, Gründe zum Antippen. Verworfen: Alternative B (Reiter). Zeitraum: **ab festem Startdatum** (erster Tag des ersten Quartals, das noch nicht beim Steuerbüro liegt).
- Bausteine, nichts neu erfinden: `zuordnung.Speicher` und `zuordnung.zahlungen` (#19), `/api/aufgaben` und die Liste-plus-Detail-Ansicht der offenen Anhänge (#13), Leiste mit „Rückgängig“ (#13), Pfeiltasten über Listenzeilen (#81), `dienst.schutz` (Anmeldung, Herkunft, `no-store`), `nur_lesen` der Abnahme-Instanz (#62).

## Scope

App-Code rund 250 Zeilen:

| Datei | Änderung |
|---|---|
| `src/belege/zuordnung.py` | Tabelle `ohne_beleg`; `Speicher.offene_zahlungen(ab, bis)`, `Speicher.kein_beleg(finom_id, grund, jetzt)`, `Speicher.zurueck(finom_id)` |
| `src/belege/config.py` | `[zuordnung] ab = "JJJJ-MM-TT"` → `Konfiguration.zuordnung_ab: str \| None` |
| `src/belege/dienst.py` | `/api/aufgaben` liefert zusätzlich `zahlungen`; `POST /api/zahlungen/{finom_id}/kein-beleg` und `…/zurueck` |
| `src/belege/web/index.html` | Gruppe „Zahlungen ohne Beleg“ in `#anhaenge`, Detail `#zahlung` mit Gründen |
| `src/belege/web/app.js` | Gruppe zeigen, Zahlung wählen, Grund wählen, senden, Rückgängig, Zahl an „Aufgaben“, Pfeiltasten über beide Gruppen |
| `src/belege/texte_de.py` | neue Wortlaute (Tabelle unten) |

Dazu `src/belege/web/app.css` (Betrag, Gründe als Auswahlknöpfe, Geld-Symbol; wenige Zeilen) und `config.example.toml` (Abschnitt `[zuordnung]`). Doku: README (Aufgaben), `docs/einrichtung.md` (Startdatum setzen). Tests (zählen nicht): `tests/test_zuordnung.py`, `tests/test_dienst.py`, `tests/test_oberflaeche.py`; nur erfundene Zahlungen.

Nicht dabei: einen Beleg von Hand einer Zahlung zuordnen; Finom auf dem Server verbinden (#18); Übergabe ans Steuerbüro; Werkzeuge für Claude (Konnektor) zu Zahlungen.

## Festlegungen

**Startdatum.** `config.toml` → `[zuordnung] ab = "2026-10-01"` (Beispielwert). Fehlt der Eintrag, ist die Liste der Zahlungen leer (nie „alle“). Den Wert setzt der Betreiber: erster Tag des Quartals, das noch nicht beim Steuerbüro liegt.

**Welche Zahlungen offen sind.** Aus `transaktion` alle Zeilen, die `zuordnung.zahlungen` zählt (Status `Completed`, Währung EUR), mit Betrag ≠ 0, Datum (erste 10 Zeichen) ≥ `ab` und ≤ heute − 7 Tage (Europe/Berlin), deren `finom_id` weder in `zuordnung` noch in `ohne_beleg` steht. Ein- und Ausgänge gleichermaßen. Sortiert nach Datum absteigend, bei Gleichstand `finom_id`. Fehlt `bewegungen.sqlite` oder die Tabelle `transaktion`: leere Liste.

**Speicher `ohne_beleg`.** In `daten/bewegungen.sqlite`: `ohne_beleg (finom_id TEXT PRIMARY KEY, grund TEXT NOT NULL, zeitpunkt TEXT NOT NULL, programm TEXT NOT NULL)`. „Kein Beleg nötig“ fügt eine Zeile ein; „Rückgängig“ löscht sie. Die Tabellen `transaktion` und `zuordnung`, Archiv und Manifest bleiben unberührt. Schreiben in `BEGIN IMMEDIATE`; keine Lauf-Sperre nötig (eigene Tabelle, SQLite wartet bis 5 s auf den Lauf), ist die Datenbank länger belegt: 409 `{"fehler": "lauf"}`.

**`GET /api/aufgaben`.** Wie bisher `stapel`, dazu `zahlungen`: je offener Zahlung `finom_id`, `datum` (JJJJ-MM-TT), `betrag` (Cent, mit Vorzeichen, Ausgang negativ), `gegenpartei`, `zweck`. Keine IBAN, kein `roh`. Ohne Konfiguration `{"stapel": [], "zahlungen": []}`. Die Merkliste und die Zahlungen sind unabhängig: ist die Datenbank unlesbar, kommt `zahlungen: []` und die Anhänge erscheinen trotzdem.

**`POST /api/zahlungen/{finom_id}/kein-beleg`.** Körper `{"grund": "<Schlüssel>", "text": "<freier Text>"}`. Schlüssel `bankgebuehr`, `umbuchung`, `finanzamt`, `anderer`; bei `anderer` ist `text` Pflicht (1–200 Zeichen nach Trimmen), sonst wird `text` ignoriert. Gespeichert wird der sichtbare Wortlaut („Bankgebühr“, „Umbuchung zwischen eigenen Konten“, „Zahlung ans Finanzamt“, bei `anderer` der Text selbst). Nur für Zahlungen, die gerade offen sind (Regel oben), sonst 404. Falscher Körper: 400 `{"fehler": "grund"}`. Erfolg 200 `{"ok": true}`. Abnahme-Instanz (`nur_lesen`): 403 `{"fehler": "nur-lesen"}`, nichts geschrieben.

**`POST /api/zahlungen/{finom_id}/zurueck`.** Löscht die Zeile in `ohne_beleg`; gibt es keine: 404. Erfolg 200 `{"ok": true}`. Die Oberfläche bietet es nur direkt danach in der Leiste an. `nur_lesen`: 403.

`{finom_id}` muss aus Buchstaben, Ziffern, `-` und `_` bestehen (1–100 Zeichen), sonst 404. Beide POST-Wege laufen durch `schutz` (Anmeldung, fremde `Origin` → 403).

**Aufgaben, Desktop (Entwurf A).** Die Zahl an „Aufgaben“ ist die Summe aus offenen Anhängen und offenen Zahlungen. In der Liste unter der Gruppe „Offene Anhänge“ (Einleitungssatz und Gruppe nur, wenn es offene Anhänge gibt) die Gruppe „Zahlungen ohne Beleg“ mit „1 Zahlung“ bzw. „{n} Zahlungen“; je Zeile Geld-Symbol, Gegenpartei (leer: „Ohne Namen“), darunter Zweck, rechts Datum „30.11.“ und Betrag „−4,90 €“ (deutsches Format, Minuszeichen bei Ausgängen, „+“ bei Eingängen). Gibt es keine offenen Anhänge, ist beim Öffnen die oberste Zahlung gewählt. Rechts „Zahlung ohne Beleg“: Betrag als Titel, darunter „<Gegenpartei> · 30.11.2026“; Angaben „Empfänger“ (Eingang: „Auftraggeber“), „Verwendungszweck“, „Bezahlt am“ („30.11.2026“); Hinweis „Fehlt der Beleg, schicke ihn an das Belegpostfach. Sobald das Programm ihn zuordnet, verschwindet die Zahlung von selbst aus der Liste.“; Kasten „Kein Beleg nötig?“ mit vier Auswahlknöpfen (ein Radio-Feld, je mindestens 44 px hoch; vorgewählt ist keiner), bei „Anderer Grund“ zusätzlich ein Textfeld mit Platzhalter „Grund in ein paar Worten“; Knopf „Kein Beleg nötig“, gesperrt, bis ein Grund gewählt (und bei „Anderer Grund“ Text eingegeben) ist; darunter „Der Grund wird mit Datum gespeichert und geht mit dem Quartal an das Steuerbüro.“

**Nach „Kein Beleg nötig“.** Knopf während der Anfrage gesperrt. Bei Erfolg verschwindet die Zahlung, die Zahl sinkt, die nächste Zahlung ist gewählt, die Leiste zeigt „Kein Beleg nötig: <Gegenpartei> · Rückgängig“. „Rückgängig“ ruft `zurueck` und lädt die Liste neu, die Zahlung steht wieder darin. Ist nichts mehr offen: „Alles erledigt“ (wie bisher).

**Fehler** (Meldung im Detailbereich, Zahlung bleibt gewählt): 409 „Der tägliche Lauf arbeitet gerade. Versuche es in ein paar Minuten noch einmal.“ (vorhanden); 404: Liste neu laden; Netz: „Keine Verbindung.“ mit „Erneut versuchen“ (vorhanden); 401: Anmeldung wie bisher.

**Tastatur.** Pfeil hoch/runter und j/k wandern über alle Zeilen beider Gruppen; die Tasten a und w wirken nur bei einem gewählten Anhang. Für „Kein Beleg nötig“ gibt es keine Taste (nur Klick oder Tab plus Leertaste).

**Schmale Bildschirme (unter 900 px).** Wie bei den Anhängen: erst die Liste, ein Tipp zeigt die Zahlung allein mit „Zurück zur Liste“; kein waagerechtes Rollen bei 390 px.

Sichtbare Texte, wörtlich (neu in `texte_de.py`; „Alles erledigt“, „Keine Verbindung.“, „Erneut versuchen“, „Rückgängig“, „Zurück zur Liste“ und der Lauf-Fehler gibt es schon):

| Schlüssel | Wortlaut |
|---|---|
| `zahlungen.titel` | Zahlungen ohne Beleg |
| `zahlungen.anzahl.eins` | 1 Zahlung |
| `zahlungen.anzahl.viele` | {n} Zahlungen |
| `zahlung.titel` | Zahlung ohne Beleg |
| `zahlung.ohne.namen` | Ohne Namen |
| `zahlung.empfaenger` | Empfänger |
| `zahlung.auftraggeber` | Auftraggeber |
| `zahlung.zweck` | Verwendungszweck |
| `zahlung.datum` | Bezahlt am |
| `zahlung.hinweis` | Fehlt der Beleg, schicke ihn an das Belegpostfach. Sobald das Programm ihn zuordnet, verschwindet die Zahlung von selbst aus der Liste. |
| `zahlung.frage` | Kein Beleg nötig? |
| `zahlung.grund.bankgebuehr` | Bankgebühr |
| `zahlung.grund.umbuchung` | Umbuchung zwischen eigenen Konten |
| `zahlung.grund.finanzamt` | Zahlung ans Finanzamt |
| `zahlung.grund.anderer` | Anderer Grund |
| `zahlung.grund.platzhalter` | Grund in ein paar Worten |
| `zahlung.kein.beleg` | Kein Beleg nötig |
| `zahlung.kein.beleg.hinweis` | Der Grund wird mit Datum gespeichert und geht mit dem Quartal an das Steuerbüro. |
| `zahlung.erledigt` | Kein Beleg nötig: {name} |

## Acceptance Criteria

- **AC-1:** Given `bewegungen.sqlite` mit erfundenen Zahlungen (eine zugeordnet, eine vor `ab`, eine jünger als 7 Tage, eine `Pending`, eine in USD, eine mit Betrag 0, zwei offene) / When `Speicher.offene_zahlungen(ab, bis)` läuft / Then liefert es genau die zwei offenen, neueste zuerst, mit `finom_id`, `datum`, `betrag`, `gegenpartei`, `zweck` und ohne IBAN.
- **AC-2:** Given eine offene Zahlung / When `kein_beleg(finom_id, "Bankgebühr", jetzt)` und danach `offene_zahlungen` läuft / Then fehlt die Zahlung in der Liste, `ohne_beleg` hat eine Zeile mit Grund, Zeitpunkt und Programmversion, und `transaktion` und `zuordnung` sind unverändert; nach `zurueck(finom_id)` ist sie wieder offen.
- **AC-3:** Given eine Konfiguration ohne `[zuordnung] ab` und Zahlungen in der Datenbank / When `GET /api/aufgaben` / Then ist `zahlungen` leer; mit `ab` enthält es die offenen Zahlungen mit den festgelegten Feldern und `stapel` ist unverändert wie bisher.
- **AC-4:** Given eine offene Zahlung / When `POST /api/zahlungen/<id>/kein-beleg` mit `{"grund": "anderer", "text": "  Rückzahlung Kaution  "}` / Then 200, gespeichert ist „Rückzahlung Kaution“; mit `anderer` ohne Text, mit unbekanntem Schlüssel oder ohne Körper 400 `grund`; für eine schon zugeordnete oder unbekannte Zahlung 404; mit fremder `Origin` 403.
- **AC-5:** Given die Abnahme-Instanz (`nur_lesen`) / When `POST …/kein-beleg` oder `…/zurueck` / Then 403 `nur-lesen` und `ohne_beleg` bleibt leer.
- **AC-6:** Given eine unlesbare `bewegungen.sqlite` und ein offener Anhang / When `GET /api/aufgaben` / Then 200 mit dem Anhang in `stapel` und `zahlungen: []`.
- **AC-7:** Given BuHa im Browser (1440 px) mit einem offenen Anhang und zwei offenen Zahlungen / When die Aufgaben öffnen / Then steht an „Aufgaben“ die Zahl 3, unter „Offene Anhänge“ folgt die Gruppe „Zahlungen ohne Beleg“ mit „2 Zahlungen“, jede Zeile zeigt Gegenpartei, Zweck, Datum und Betrag im Format „−4,90 €“.
- **AC-8:** Given BuHa mit einer gewählten Zahlung / When noch kein Grund gewählt ist / Then ist „Kein Beleg nötig“ gesperrt; nach „Anderer Grund“ bleibt er gesperrt, bis Text im Feld steht; nach „Bankgebühr“ ist er frei.
- **AC-9:** Given BuHa mit zwei offenen Zahlungen / When der Betreiber „Bankgebühr“ und „Kein Beleg nötig“ wählt / Then verschwindet die Zahlung, die Zahl an „Aufgaben“ sinkt um eins, die andere Zahlung ist gewählt und die Leiste zeigt „Kein Beleg nötig: <Gegenpartei>“ mit „Rückgängig“; nach „Rückgängig“ steht die Zahlung wieder in der Liste.
- **AC-10:** Given BuHa ohne offene Anhänge und mit einer offenen Zahlung / When die Aufgaben öffnen / Then fehlen Einleitungssatz und Gruppe „Offene Anhänge“, die Zahlung ist gewählt; nach „Kein Beleg nötig“ erscheint „Alles erledigt“.
- **AC-11:** Given BuHa mit einem offenen Anhang und einer Zahlung / When der Betreiber mit Pfeil runter von der Anhang-Zeile weitergeht / Then ist die Zahlung gewählt und rechts steht „Zahlung ohne Beleg“; die Taste w lässt dabei nichts weg.
- **AC-12:** Given BuHa mit 390 px Breite und einer offenen Zahlung / When der Betreiber die Zeile antippt / Then steht die Zahlung allein mit „Zurück zur Liste“, ohne waagerechtes Rollen, alle Auswahlknöpfe mindestens 44 px hoch.
- **AC-13:** Given der Dienst antwortet auf „Kein Beleg nötig“ mit 409 / When der Betreiber den Knopf drückt / Then steht „Der tägliche Lauf arbeitet gerade. Versuche es in ein paar Minuten noch einmal.“ im Detailbereich und die Zahlung bleibt in der Liste und gewählt.

## Test Plan

- Unit (`tests/test_zuordnung.py`): AC-1, AC-2 mit erfundener `bewegungen.sqlite` im Testordner.
- Dienst (`tests/test_dienst.py`): AC-3 bis AC-6 über den aiohttp-Testclient, erfundene Zahlungen.
- Oberfläche (`tests/test_oberflaeche.py`, Playwright Chromium und WebKit): AC-7 bis AC-13, Desktop 1440 px und 390 px, hell und dunkel.
- Alle zuerst rot, dann grün; danach betroffene Testdateien komplett.

## Definition of Done

- Alle AC-Tests grün, betroffene Testdateien grün, CI grün.
- Durchlauf in BuHa lokal mit erfundenen Zahlungen als Bildbeleg.
- Auf dem Server ausgeliefert, `[zuordnung] ab` gesetzt, BuHa zeigt die Gruppe (oder leer, solange Finom dort nicht verbunden ist, #18).
- README und `docs/einrichtung.md` ergänzt; Issue #84 mit Ergebnis kommentiert und geschlossen.
