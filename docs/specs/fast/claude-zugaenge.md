# Mini-Spec: Claude-Verbindungen in BuHa sehen, trennen und einrichten

Issue: #284 (Teil von #234, Kennung PWA-19). Workflow: `claude-zugaenge`, Fast Track. Entwurf mit Varianten: Issue-Kommentar „Entwurf (Heute / A / B)“, Quelltext `docs/artifacts/claude-zugaenge/`. Nur Regeln, kein Modell.

## Problem und Ziel

1. In BuHa steht nirgends, wie man Claude verbindet; die Adresse für den Konnektor muss man kennen.
2. Eine Verbindung trennen geht nur in claude.ai oder auf dem Server (`Oauth.alle_widerrufen`, beendet alle auf einmal).

Ziel: Ein Fenster „Claude“ zeigt jede bestehende Verbindung mit Datum und dem Knopf „Trennen“ (mit Rückfrage) sowie die fünf Schritte zum Verbinden mit der Adresse zum Kopieren. Dass jedes Werkzeug sagt, ob es nur liest (`readOnlyHint`), ist schon gebaut und durch `tests/test_konnektor.py` abgedeckt; hier ändert sich daran nichts.

## Lösung

- **Daten (`oauth.py`), kein Schemawechsel:** Eine Verbindung ist eine Token-Familie (`oauth_token.familie`) mit mindestens einem Refresh-Token, das nicht widerrufen und nicht abgelaufen ist.
  - `Oauth.verbindungen() -> list[dict]`: je Familie `{"kennung": familie, "seit": t, "zuletzt": t}` (Sekunden seit 1970), neueste zuerst nach `zuletzt`. `seit` = kleinste Ausstellung eines Tokens der Familie (`ablauf − REFRESH_GILT` bei Refresh, `ablauf − ACCESS_GILT` bei Access), `zuletzt` = größte Ausstellung eines Access-Tokens (Claude holt sich bei Benutzung stündlich ein neues; genauer als „am Tag“ wird nichts angezeigt).
  - `Oauth.trennen(kennung) -> bool`: widerruft alle Tokens der Familie (`_familie_widerrufen`); `False`, wenn die Familie keine laufende Verbindung ist. Die Kennung ist die Familie (zufällig, kein Geheimnis, kein Token-Hash).
- **Schnittstelle (`dienst.py`), nur mit Sitzung (Middleware `schutz`, Herkunftsprüfung für POST):**
  - `GET /api/claude` → `{"verbindungen": [...], "adresse": basis + "/mcp"}` (`basis` aus der Einstellung, nie aus Host oder X-Forwarded-*).
  - `POST /api/claude/{kennung:[0-9a-f]{32}}/trennen` → `{"ok": true}`; unbekannt oder schon getrennt → 404 `{"fehler": "unbekannt"}`.
- **Oberfläche (`index.html`, `app.js`, `app.css` nur falls nötig), Variante A (Leitstand 27.12.2026 nach einheitlichem Bedienkonzept, henemm-infra#1035):**
  - Eintrag „Claude“ im Konto-Menü aus #266 zwischen „Was ist neu“ und „Abmelden“. Reihenfolge: Fenster, Logik und Schnittstelle zuerst; den Menüeintrag erst, wenn #266 im Hauptstand ist (vorher neuesten Hauptstand holen).
  - Verworfen: B, eigener Knopf „Claude“ in der Kopfzeile (füllt die Kopfzeile, weicht vom Bedienkonzept ab).
  - Der Eintrag öffnet `<dialog id="claude">` wie `#hilfe` (`showModal`, „Schließen Esc“, Fokus beim Schließen zurück an den Auslöser). Inhalt beim Öffnen frisch per `GET /api/claude`:
    - Unterzeile `claude.unter`.
    - Abschnitt `claude.verbindungen`: je Verbindung eine Karte „Verbunden am {datum}“ / „Zuletzt genutzt am {datum}“ (Datum TT.MM.JJJJ, Europe/Berlin) und Knopf „Trennen“. Leere Liste: `claude.keine`.
    - „Trennen“ ersetzt in der Karte die Zeile durch die Rückfrage (`claude.frage`, Knöpfe „Trennen“ in Warnfarbe und „Abbrechen“, Fokus auf „Abbrechen“). Bestätigt: `POST …/trennen`, danach Liste neu laden; Fehler als Satz `claude.fehler` in der Karte. Abbrechen stellt die Karte wieder her.
    - Abschnitt `claude.verbinden` mit den Schritten `claude.schritt.1`–`5`; in Schritt 2 die Adresse als Text und „Kopieren“ (`navigator.clipboard.writeText`), danach Statuszeile „Kopiert.“ (`aria-live="polite"`), bei Fehler `claude.kopieren.fehler`.
  - Texte über `texte_de.py` (`/api/texte/de`), nie im Code.
- **Zustimmungsseite:** `zustimmung.fuss` nennt das Trennen in BuHa (Wortlaut unten).

### Neue sichtbare Texte (Wortlaut)

| Schlüssel | Text |
|---|---|
| `claude.titel` / Menüeintrag bzw. Knopf | Claude |
| `claude.unter` | Claude kann über diese Verbindungen Belege lesen und offene Anhänge nach deinem Ja ablegen. |
| `claude.verbindungen` | Verbindungen |
| `claude.seit` | Verbunden am {datum} |
| `claude.zuletzt` | Zuletzt genutzt am {datum} |
| `claude.keine` | Noch keine Verbindung. |
| `claude.trennen` | Trennen |
| `claude.frage` | Verbindung vom {datum} trennen? Claude kann über sie danach nichts mehr in BuHa lesen oder ändern. Du kannst Claude später neu verbinden. |
| `claude.abbrechen` | Abbrechen |
| `claude.fehler` | Das hat nicht geklappt. Bitte versuch es noch einmal. |
| `claude.verbinden` | Claude verbinden |
| `claude.schritt.1` | In Claude: Einstellungen › Konnektoren › Eigenen Konnektor hinzufügen. |
| `claude.schritt.2` | Diese Adresse eintragen: |
| `claude.schritt.3` | „Verbinden“ wählen. |
| `claude.schritt.4` | BuHa öffnet sich: anmelden und „Erlauben“ wählen. |
| `claude.schritt.5` | Zurück in Claude: fertig. Die Verbindung steht dann hier. |
| `claude.kopieren` / `claude.kopiert` | Kopieren / Kopiert. |
| `claude.kopieren.fehler` | Kopieren ging nicht. Markiere die Adresse und kopiere sie selbst. |
| `zustimmung.fuss` (neu) | Trennen kannst du die Verbindung in BuHa unter Konto › Claude oder in claude.ai unter Einstellungen › Konnektoren. |

„Schließen“ und „Esc“ wie im Tastenkürzel-Blatt. Gegenüber dem Entwurf entfällt „Noch nicht genutzt“: Beim Verbinden wird schon ein Zugang ausgestellt, „Zuletzt genutzt“ hat also immer ein Datum.

## Scope

| Datei | Änderung |
|---|---|
| `src/belege/oauth.py` | `verbindungen()`, `trennen()` |
| `src/belege/dienst.py` | zwei Routen |
| `src/belege/texte_de.py` | Texte `claude.*`, `zustimmung.fuss` |
| `src/belege/web/index.html` | `<dialog id="claude">`, Menüeintrag „Claude“ im Konto-Menü |
| `src/belege/web/app.js` | Fenster füllen, Trennen mit Rückfrage, Kopieren |

Rund 150 Zeilen App-Code, keine neue Abhängigkeit, keine neue Berechtigung, kein Schemawechsel. `app.css` nur, falls die vorhandenen Klassen von Dialog, Karte und Knöpfen nicht reichen (dann sechste Datei, wenige Zeilen). Nicht dabei: Namen je Verbindung (claude.ai sendet keinen), Trennen aller auf einmal in der App (bleibt Notweg auf dem Server), Änderung an den Werkzeugen und ihrem `readOnlyHint`, Handy-Gestaltung über das hinaus, was der Dialog heute schon kann.

## Acceptance Criteria

- **AC-1:** Given zwei Familien (eine mit rotiertem Refresh-Token, eine widerrufen) und eine dritte mit abgelaufenem Refresh / When `Oauth.verbindungen()` läuft / Then genau die erste erscheint, mit `seit` = erste Ausstellung und `zuletzt` = letzte Access-Ausstellung (feste Uhr im Test).
- **AC-2:** Given eine laufende Verbindung / When `Oauth.trennen(kennung)` / Then `True`, alle Tokens der Familie sind widerrufen, ihr Access-Token öffnet `/mcp` nicht mehr (401), ein Refresh mit ihrem Refresh-Token scheitert mit `invalid_grant`; eine andere Familie bleibt gültig. Ein zweites `trennen` derselben Kennung liefert `False`.
- **AC-3:** Given keine Sitzung / When `GET /api/claude` oder `POST /api/claude/{kennung}/trennen` / Then 401; POST mit fremder Herkunft 403; unbekannte oder schon getrennte Kennung 404; mit Sitzung liefert GET die Liste ohne Token-Hashes und `adresse` = eingestellte Basis + `/mcp`.
- **AC-4:** Given eine angemeldete Web-App mit einer erfundenen Verbindung / When der Nutzer im Konto-Menü „Claude“ wählt / Then öffnet sich das Fenster „Claude“ mit „Verbunden am …“, „Zuletzt genutzt am …“, „Trennen“, den fünf Schritten und der Adresse; Esc schließt es und der Fokus steht wieder auf dem Konto-Knopf bzw. dem Menüeintrag.
- **AC-5:** Given das offene Fenster / When der Nutzer „Trennen“ wählt / Then erscheint die Rückfrage mit dem Wortlaut `claude.frage` und dem Datum, Fokus auf „Abbrechen“; „Abbrechen“ lässt die Verbindung bestehen; „Trennen“ entfernt die Karte, und ohne weitere Verbindung steht „Noch keine Verbindung.“.
- **AC-6:** Given das offene Fenster / When der Nutzer „Kopieren“ wählt / Then steht die Adresse in der Zwischenablage und „Kopiert.“ wird angesagt (`aria-live`).
- **AC-7:** Given die Zustimmungsseite / Then der Fuß lautet wie `zustimmung.fuss` (neu).
- **AC-8:** Given das offene Fenster mit Rückfrage, hell und dunkel / Then sind alle Knöpfe mindestens 44 px hoch, jeder Knopf hat einen zugänglichen Namen, und ist die axe-Prüfung aus #287 im Hauptstand, besteht das Fenster sie.

## Test Plan

- OAuth-Tests (bestehende Testdatei zu `oauth.py`): AC-1, AC-2 mit fester Uhr und erfundenen Familien.
- Dienst-Tests: AC-3 (401, 403, 404, Antwort ohne Hashes, Adresse).
- Playwright-Oberflächentest (Chromium und WebKit, ein Browser je Art und Lauf): AC-4 bis AC-6 und AC-8 mit einer im Test angelegten Verbindung; AC-7 über die Zustimmungsseite.
- Alle Tests zuerst rot, dann grün; danach die betroffenen Testdateien komplett.

## Definition of Done

- Alle AC grün belegt, betroffene Tests grün.
- Durchlauf als Nutzer im lokalen Dienst (Fenster öffnen, trennen, kopieren), hell, Desktop-Breite, Bildschirmfoto mit erfundenen Daten im Issue.
- Menüeintrag erst nach Zusammenführung von #266 angehängt; Fenster und Logik dürfen vorher entstehen.
- Issue #284 kommentiert (Variante A, Texte wörtlich), Zusammenfassung aktualisiert.

## Klarstellungen

- **AC-4 vor #266 (Tech Lead, 27.12.2026):** Solange das Konto-Menü aus #266 nicht im Hauptstand ist, öffnet jedes Element mit `data-oeffnet="claude"` das Fenster; der Test setzt einen solchen Auslöser in die Kopfzeile, Fokus kehrt an ihn zurück. Der Menüeintrag selbst ist ein eigener Schritt nach Zusammenführung von #266 (siehe Lösung und Definition of Done) und kein Befund dieser Prüfung.
- **AC-8 axe:** Ist die axe-Prüfung aus #287 nicht im Hauptstand bzw. das Modul nicht installiert, wird sie übersprungen; Pflicht sind 44 px und zugängliche Namen.
- **AC-3 Kennungsmuster (F001 der Prüfung):** Passt eine Kennung nicht auf `[0-9a-f]{32}`, trifft sie keine Route; dann genügt der allgemeine 404 des Dienstes. `{"fehler": "unbekannt"}` gilt für Kennungen im richtigen Muster, die keine laufende Verbindung sind. Die Oberfläche sendet nur Kennungen aus der Liste.
