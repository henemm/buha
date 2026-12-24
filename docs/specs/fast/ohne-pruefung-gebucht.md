# Mini-Spec: Gruppe „Ohne Prüfung gebucht“ mit Sicherheitsstufe

Issue: #101 (Epic #37). Workflow: `ohne-pruefung-gebucht`, Fast Track.

## Problem und Ziel

BuHa zeigt seit #22 nur die unsicheren Buchungsvorschläge („Buchungen zum Prüfen“). Die sicheren und wahrscheinlichen Vorschläge, die der tägliche Lauf ohne Prüfung bucht, sieht der Betreiber nirgends, also auch ihre Sicherheitsstufe nicht. Nach diesem Schritt stehen sie in der Aufgabenliste als eigene Gruppe „Ohne Prüfung gebucht“, jede Zeile mit Stufe und Grund; ein Klick öffnet dieselbe Prüfansicht, in der sich auch eine sichere Buchung ändern lässt (Änderung wird zur Regel).

## Grundlage

- Betreiber-Wahl 23.12.2026, ADR-0012 (Ergänzung Sicherheitsanzeige): Variante 1 „Stufe in Worten mit drei Punkten“, Ampel verworfen.
- Bausteine aus #22 und #96, nichts neu erfinden: `buchungen.Speicher.offene`, `/api/aufgaben`, `stufeBauen`, `buchungZeile`, Prüfansicht mit „Stimmt so“, `POST /api/buchungen/{sha256}/entscheiden`.

## Scope

App-Code rund 60 Zeilen:

| Datei | Änderung |
|---|---|
| `src/belege/buchungen.py` | `Speicher.offene(*stufen)` nimmt mehrere Stufen (Standard weiter nur „unsicher“) |
| `src/belege/dienst.py` | `/api/aufgaben` liefert zusätzlich `gebucht` |
| `src/belege/web/index.html` | Gruppe `#gebuchtGruppe` unter `#buchungGruppe` mit Knopf „Alle {n} ansehen“ |
| `src/belege/web/app.js` | Gruppe zeigen, aufklappen, Prüfansicht über die gezeigte Gruppe |
| `src/belege/texte_de.py` | zwei neue Wortlaute |
| `src/belege/web/app.css` | Knopf „Alle … ansehen“ (wenige Zeilen) |

Tests (zählen nicht): `tests/test_buchungen.py`, `tests/test_dienst.py`, `tests/test_oberflaeche.py`; nur erfundene Lieferanten und Belege.

Nicht dabei: der Erklärkasten „So liest du die Anzeige“ aus dem Entwurf (rechts ist in BuHa die Detailfläche des gewählten Anhangs belegt); Aufteilen mehrerer Steuersätze (#98); Ampel-Variante (verworfen).

## Festlegungen

**Welche Buchungen.** Alle Vorschläge mit Stufe `sicher` oder `wahrscheinlich`, zu denen es keine Entscheidung gibt, neueste Belege zuerst (Datum absteigend, dann `sha256`), gleiche Felder wie die offenen unsicheren Vorschläge. Mit Entscheidung (bestätigt oder geändert) erscheint ein Beleg in keiner der beiden Gruppen mehr.

**`GET /api/aufgaben`.** Wie bisher, dazu `gebucht` (Liste wie `buchungen`). Fehlt die Buchungsdatenbank oder ist sie unlesbar: `gebucht: []`, alles andere wie bisher. Ohne Konfiguration fehlt das Feld (die Oberfläche nimmt `[]`).

**Zahl an „Aufgaben“.** Unverändert: offene Anhänge + Zahlungen ohne Beleg + Buchungen zum Prüfen. „Ohne Prüfung gebucht“ zählt nicht mit (keine Aufgabe).

**Gruppe.** Unter „Buchungen zum Prüfen“: Kopf „Ohne Prüfung gebucht“ mit „1 Buchung“ bzw. „{n} Buchungen“; Zeilen wie bei „Buchungen zum Prüfen“ (Lieferant, „Vorschlag: <Konto>“, Stufe mit drei Punkten und Wort, Grund, Datum, Betrag). Gezeigt werden die ersten 5; bei mehr als 5 darunter der Knopf „Alle {n} ansehen“, der die ganze Gruppe zeigt und dann verschwindet. Nach einem Neuladen der Liste ist die Gruppe wieder zugeklappt. Ohne solche Buchungen ist die Gruppe nicht da.

**Leere Aufgabenliste.** Gibt es keine offene Aufgabe, aber Buchungen ohne Prüfung, steht die Liste mit nur dieser Gruppe da und die Zahl an „Aufgaben“ ist 0; „Alles erledigt“ erscheint nur, wenn auch diese Gruppe leer ist.

**Prüfansicht.** Ein Klick auf eine Zeile dieser Gruppe öffnet die Prüfansicht aus #22 über die Buchungen dieser Gruppe („1 von {n}“, vor und zurück innerhalb dieser Gruppe, auch über die ersten 5 hinaus). Stufe und Grund stehen oben wie bei unsicheren Buchungen. „Stimmt so“ speichert wie bisher (Werte gleich: bestätigt; geändert: Regel und Meldung „Gemerkt: …“); danach verschwindet die Buchung aus der Gruppe, die nächste erscheint, nach der letzten geht es zur Liste mit „Alle Buchungen geprüft.“. Die Gruppe „Buchungen zum Prüfen“ und ihre Prüfansicht verhalten sich unverändert.

Sichtbare Texte, wörtlich (neu in `texte_de.py`; die übrigen gibt es schon):

| Schlüssel | Wortlaut |
|---|---|
| `gebucht.titel` | Ohne Prüfung gebucht |
| `gebucht.alle` | Alle {n} ansehen |

## Acceptance Criteria

- **AC-1:** `Speicher.offene("sicher", "wahrscheinlich")` liefert genau die sicheren und wahrscheinlichen Vorschläge ohne Entscheidung, neueste zuerst; `Speicher.offene()` liefert weiter nur die unsicheren.
- **AC-2:** `GET /api/aufgaben` enthält `gebucht` mit diesen Vorschlägen; ohne Buchungsdatenbank ist `gebucht` leer und Anhänge, Zahlungen und `buchungen` kommen wie bisher.
- **AC-3:** In der Aufgabenliste steht unter „Buchungen zum Prüfen“ die Gruppe „Ohne Prüfung gebucht“ mit Anzahl, je Zeile Stufe in Worten mit drei Punkten (●●● Sicher, ●●○ Wahrscheinlich) und Grund; die Zahl an „Aufgaben“ zählt sie nicht mit.
- **AC-4:** Bei mehr als 5 Buchungen zeigt die Gruppe die neuesten 5 und den Knopf „Alle {n} ansehen“; ein Klick darauf zeigt alle und blendet den Knopf aus.
- **AC-5:** Ein Klick auf eine Zeile öffnet die Prüfansicht mit Beleg, Stufe und „1 von {n}“ über diese Gruppe; eine geänderte sichere Buchung wird gespeichert (Regel entsteht) und verschwindet danach aus der Gruppe.
- **AC-6:** Gibt es keine offene Aufgabe, aber Buchungen ohne Prüfung, zeigt die Liste nur diese Gruppe statt „Alles erledigt“; die Zahl an „Aufgaben“ bleibt 0.

## Test Plan

- `tests/test_buchungen.py`: `offene` mit mehreren Stufen, Reihenfolge, entschiedene fehlen (AC-1).
- `tests/test_dienst.py`: `/api/aufgaben` mit und ohne Buchungsdatenbank, Feld `gebucht` (AC-2).
- `tests/test_oberflaeche.py` (Playwright, erfundene Daten): Gruppe mit Stufe und Grund, Zahl an „Aufgaben“ (AC-3); sieben Buchungen, Knopf „Alle 7 ansehen“ (AC-4); Klick öffnet Prüfansicht „1 von 7“, Konto ändern, „Stimmt so“, Regel gespeichert, Zeile weg (AC-5); nur gebuchte, keine Aufgabe (AC-6).
- Durchlauf im lokalen Dienst mit erfundenen Belegen, Bildschirmfoto hell und dunkel.

## Definition of Done

- Alle AC durch Tests belegt, zuerst rot, dann grün; gesamte Testreihe grün.
- Durchlauf im lokalen Dienst als Nutzer durchgespielt.
- Ausgeliefert nach `docs/betrieb.md` wie bei #99, Stand ins Issue, Issue geschlossen.
