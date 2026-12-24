# Mini-Spec: Zahlungen ohne Beleg, Feinschliff nach Gegenprüfung

Issue: #99 (Folge aus #84, Epic #36). Workflow: `zahlung-feinschliff`, Fast Track.

## Problem und Ziel

Die Gegenprüfung zu #84 fand drei kleine Schwächen (alle niedrig):

- **F001:** Während „Kein Beleg nötig“ (oder Archivieren/Weglassen eines Anhangs) gesendet wird, lassen sich andere Zeilen wählen. Die Fehlermeldung landet dann bei der falschen Zahlung, nach Erfolg wird die neue Wahl überschrieben.
- **F002:** Jeder Fehler beim Senden von „Kein Beleg nötig“ außer 409 zeigt „Keine Verbindung.“, auch wenn die Verbindung steht.
- **F003:** `zahlung_kein_beleg` prüft „noch offen“ in einer anderen Verbindung als es schreibt; ordnet der Lauf genau dazwischen einen Beleg zu, entsteht ein überflüssiger `ohne_beleg`-Eintrag.

Danach: Während eine Anfrage läuft, bleibt die Auswahl stehen; jede Meldung nennt den wirklichen Grund; der Eintrag entsteht nur, wenn die Zahlung im Moment des Schreibens noch keinen Beleg hat.

## Grundlage

Betreiber-Entscheidung 23.12.2026 im Issue #99 (Kommentar „Betreiber-Entscheidung 23.12.2026 (F002, Wortlaut)“): Variante „Drei Sätze“, verworfen „Ein Satz für alles“.

## Scope

| Datei | Änderung |
|---|---|
| `src/belege/web/app.js` | Auswahl gesperrt, solange eine Anfrage läuft (Klick und Pfeiltasten); Fehlerwort → Satz bei „Kein Beleg nötig“ und dessen „Rückgängig“ |
| `src/belege/texte_de.py` | drei neue Wortlaute |
| `src/belege/zuordnung.py` | `Speicher.kein_beleg` schreibt nur, wenn in derselben `BEGIN IMMEDIATE`-Transaktion keine `zuordnung` für die Zahlung steht |

Rund 25 Zeilen App-Code. Tests: `tests/test_zuordnung.py`, `tests/test_oberflaeche.py`; nur erfundene Zahlungen. Nicht dabei: #85, Fehlerwörter der Anhänge über F001 hinaus.

## Neue Wortlaute

| Schlüssel | Wortlaut | Wann |
|---|---|---|
| `zahlung.fehler.datenbank` | Die Bankumsätze sind gerade nicht erreichbar. Versuche es später noch einmal. | 503 `datenbank` |
| `fehler.nur_lesen` | Diese BuHa ist die Abnahme-Instanz: Hier wird nur gelesen. | 403 `nur-lesen` |
| `fehler.unerwartet` | Das hat nicht geklappt. Lade die Seite neu und versuche es noch einmal. | jeder andere Status außer 0, 200, 401, 404, 409 |

„Keine Verbindung.“ (mit „Erneut versuchen“) bleibt nur bei Netzfehler (Status 0). 409 bleibt „Der tägliche Lauf arbeitet gerade …“.

## Acceptance Criteria

- **AC-1:** Solange „Kein Beleg nötig“ gesendet wird, ändert ein Klick auf eine andere Zeile (Zahlung oder Anhang) und ein Pfeiltastendruck die Auswahl nicht; nach der Antwort steht die Meldung bei der Zahlung, für die gesendet wurde.
- **AC-2:** Solange Archivieren oder Weglassen eines Anhangs gesendet wird, ändert ein Klick auf eine andere Zeile die Auswahl ebenfalls nicht.
- **AC-3:** Antwortet der Dienst auf „Kein Beleg nötig“ mit 503 `datenbank`, zeigt die Zahlung „Die Bankumsätze sind gerade nicht erreichbar. Versuche es später noch einmal.“ und nicht „Keine Verbindung.“.
- **AC-4:** Antwortet der Dienst mit 403 `nur-lesen`, zeigt die Zahlung „Diese BuHa ist die Abnahme-Instanz: Hier wird nur gelesen.“; bei einem anderen unerwarteten Status (z. B. 400) „Das hat nicht geklappt. Lade die Seite neu und versuche es noch einmal.“.
- **AC-5:** Bei Netzfehler bleibt „Keine Verbindung.“ mit „Erneut versuchen“; dieselbe Zuordnung Status → Satz gilt für „Rückgängig“ nach „Kein Beleg nötig“.
- **AC-6:** Steht für eine Zahlung beim Schreiben schon eine `zuordnung` (der Lauf hat zwischen Prüfung und Schreiben zugeordnet), legt `Speicher.kein_beleg` keinen `ohne_beleg`-Eintrag an und gibt False zurück (der Dienst antwortet 404, die Liste lädt neu).

## Test Plan

- `tests/test_zuordnung.py`: `kein_beleg` mit vorhandener `zuordnung` → False, keine Zeile in `ohne_beleg` (AC-6); ohne Zuordnung wie bisher True.
- `tests/test_oberflaeche.py` (Playwright, Dienst-Antworten per Route abgefangen): Antwort auf `kein-beleg` verzögert, währenddessen Klick auf andere Zeile und Pfeiltaste → Auswahl unverändert, Meldung bei der ursprünglichen Zahlung (AC-1); gleiches für Archivieren (AC-2); 503 `datenbank`, 403 `nur-lesen`, 400 und Netzfehler zeigen die jeweiligen Sätze (AC-3 bis AC-5), auch bei „Rückgängig“.
- Zuerst rot, dann grün; danach die betroffenen Testdateien vollständig.

## Definition of Done

- Alle AC durch Tests belegt, betroffene Testdateien grün.
- Ablauf in BuHa im Browser selbst durchgespielt (ADR-0005), Belegbild nur mit erfundenen Daten.
- Zusammengeführt und auf dem Server ausgeliefert (docs/betrieb.md), Dienst antwortet.
