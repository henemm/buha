# Mini-Spec: Claude-Anbindung, Zustimmungsseite und Einbindung in claude.ai

Issue: #66 (Epic #35, entstanden aus #16). Workflow: `claude-zustimmungsseite`, Fast Track.

## Problem und Ziel

Seit #16 gibt BuHa Zugangsschlüssel aus (`/token`, `/register`, `/mcp` nur mit Bearer), aber der Anfang des Ablaufs fehlt: claude.ai schickt den Betreiber auf `GET /authorize`, und dort antwortet BuHa heute nur mit 401 `{"fehler":"anmeldung"}`. Nach diesem Schritt meldet der Betreiber sich wie in der Web-App an, sieht eine Zustimmungsseite „Claude mit BuHa verbinden“, erlaubt oder bricht ab und landet wieder in claude.ai. Danach ist der Konnektor in das Claude-Konto des Betreibers eingebunden und ein Lesewerkzeug liefert echte Daten.

## Grundlage

- Serverseitige Zustimmungsseite ohne Skript, Formular mit verborgenen Feldern, eigene CSP mit `form-action` auf den Rücksprung.
- Bestehende Bausteine, nichts neu erfinden: `oauth.Oauth.code_ausstellen` (Client-, Rücksprung- und PKCE-Prüfung, DCR oder CIMD), `oauth.RUECKSPRUNG`, `anmeldung` (`a.sitzung`, Cookie), Sperre `dienst.schutz` (Herkunftsprüfung für POST bleibt), `Einstellungen.basis`, Anmeldung der Web-App (`app.js`, `/api/anmeldung/pruefen`), `app.css`.
- Entwurf (Pflicht, sichtbare Änderung, Desktop-Breite nach ADR 0004): Vorschau mit „Heute“, „Entwurf A“ (Empfehlung) und „Alternative B“; Vorschau im Issue #66.

## Scope

App-Code, zusammen rund 135–160 Zeilen, fünf Dateien:

| Datei | Änderung |
|---|---|
| `src/belege/dienst.py` | Wege `GET /authorize` und `POST /authorize` (frei markiert, prüfen die Sitzung selbst), Seite als HTML aus Textbausteinen, eigene Köpfe |
| `src/belege/oauth.py` | `client_pruefen(client_id, redirect_uri, challenge)` als eigener Schritt, von `code_ausstellen` weiter genutzt (Verhalten von `/token` unverändert) |
| `src/belege/texte_de.py` | Wortlaute unter `zustimmung.…` (Tabelle unten) |
| `src/belege/web/app.js` | Rücksprung nach der Anmeldung (sessionStorage) |
| `src/belege/web/app.css` | wenige Regeln für Zustimmungsseite (Karte, Liste, zwei Knöpfe) |

Ohne Logik: `docs/architektur.md` (Abschnitt Anmeldung für Claude), README (Weg `/authorize`). Tests (zählen nicht zum Umfang): `tests/test_zustimmung.py` (aiohttp-Testclient, erfundene Clients) und ein Playwright-Test für den Rücksprung in der Web-App.

Nicht dabei: schreibende Werkzeuge (#17), Auswahl einzelner Rechte (`scope` wird ignoriert, Claude darf nur lesen), Widerruf in BuHa selbst (beendet wird in claude.ai), neue Abhängigkeiten.

## Festlegungen

**Entscheidung Entwurf.** Weg A: Anmeldung bleibt in der Web-App wie bisher, danach führt BuHa zur Zustimmungsseite zurück. Weg B (Adresse und Code direkt auf der Zustimmungsseite) verworfen: doppelte Anmeldung, rund 400 Zeilen.

**`GET /authorize`.** Parameter: `response_type` = `code`, `client_id`, `redirect_uri` (nur genau `oauth.RUECKSPRUNG`), `code_challenge` (43 Zeichen, Base64url), `code_challenge_method` = `S256`, `state` (Pflicht, wird unverändert durchgereicht, höchstens 512 Zeichen), `resource` (fehlt oder genau `<basis>/mcp`); `scope` wird ignoriert, jeder Parameter höchstens einmal. Reihenfolge:
1. Ungültige oder fehlende Parameter oder unbekannter Client (`client_pruefen`): 400 mit der Fehlerseite „Diese Anfrage kann BuHa nicht annehmen.“, nie eine Umleitung, schon gar nicht an eine fremde Adresse.
2. Gültig, aber keine Sitzung: 302 auf `/?rueckweg=<urlencodiert /authorize?…>` (dieselben Parameter).
3. Gültig mit Sitzung: 200 mit der Zustimmungsseite. Wer fragt, steht immer als „claude.ai“ da (aus dem festen Rücksprung), nie aus Angaben des Clients wie `client_name`.

**Zustimmungsseite.** HTML vom Server, alle Werte aus `texte_de` bzw. verborgene Felder HTML-escaped, nur `<link rel="stylesheet" href="/app/app.css">`, kein Skript. Ein Formular `POST /authorize` mit den geprüften Parametern als verborgene Felder und zwei Knöpfen `name="wahl"` mit `value="erlauben"` bzw. `"abbrechen"`. Köpfe: `Content-Security-Policy: default-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'self' https://claude.ai`, `Referrer-Policy: same-origin`, `Cache-Control: no-store`, `X-Content-Type-Options: nosniff`. Die Seite der Web-App behält ihre CSP (`form-action 'none'`).

**`POST /authorize`.** Formular; Herkunft muss `basis` sein (bestehende Prüfung in `schutz`, sonst 403), Sitzung Pflicht (sonst 401, keine Umleitung). Parameter werden wie bei GET erneut geprüft (sonst 400 Fehlerseite).
- `wahl=erlauben`: `code_ausstellen` → 302 auf `https://claude.ai/api/mcp/auth_callback?code=<code>&state=<state>&iss=<basis>`.
- `wahl=abbrechen`: 302 auf denselben Rücksprung mit `error=access_denied&state=<state>&iss=<basis>`, kein Code.
- Andere `wahl`: 400 Fehlerseite.

**Rücksprung in der Web-App (`app.js`).** Beim Laden liest die App `rueckweg` aus der Adresse und entfernt ihn sofort per `history.replaceState`. Gespeichert (`sessionStorage`, Schlüssel `buha.rueckweg`) wird er nur, wenn er mit `/authorize?` beginnt, kein `//`, keinen Backslash und keine Steuerzeichen enthält und höchstens 2048 Zeichen lang ist; sonst wird er verworfen. Nach erfolgreicher Anmeldung (`/api/anmeldung/pruefen` 200) oder wenn die App schon angemeldet startet: Eintrag löschen, dann `location.assign(rueckweg)`. Ohne Eintrag verhält sich die App wie bisher.

**Nebenwirkung.** Die Ergänzung in `app.css` ändert `STAND_DER_APP`; die Karte „Neue Version“ erscheint in der Web-App einmal.

**Einbindung in claude.ai** (in `/70-deploy`, nach dem Ausliefern auf den Server): Claude trägt den Konnektor `<basis>/mcp` selbst im Browser im Claude-Konto des Betreibers ein (ADR 0006), meldet sich mit dem Anmeldecode an und erlaubt auf der Zustimmungsseite; danach ein Lesewerkzeug mit echten Daten aufrufen.

**Wortlaute** (neu in `texte_de.py`, Schlüssel unter `zustimmung.…`):

| Schlüssel | Wortlaut |
|---|---|
| `zustimmung.titel` | Claude mit BuHa verbinden |
| `zustimmung.wer` | claude.ai möchte auf BuHa zugreifen. |
| `zustimmung.darf` | Claude darf: |
| `zustimmung.lesen` | Belege und offene Aufgaben lesen |
| `zustimmung.nicht` | Nichts ändern, nichts löschen |
| `zustimmung.hinweis` | Nach dem Erlauben geht es zurück zu claude.ai. |
| `zustimmung.erlauben` / `.abbrechen` | Erlauben / Abbrechen |
| `zustimmung.fuss` | Den Zugang beendest du in claude.ai unter Einstellungen → Konnektoren. |
| `zustimmung.fehler` | Diese Anfrage kann BuHa nicht annehmen. |

## Acceptance Criteria

- **AC-1:** Given angemeldet und ein registrierter erfundener Client / When `GET /authorize` mit gültigen Parametern kommt / Then antwortet der Dienst 200 mit HTML, das Titel, „claude.ai möchte auf BuHa zugreifen.“, die beiden Rechte, Hinweis, beide Knöpfe und den Fuß wörtlich zeigt, kein `<script>` enthält und die festgelegte CSP mit `form-action 'self' https://claude.ai`, `Referrer-Policy: same-origin` und `no-store` trägt.
- **AC-2:** Given keine Sitzung / When `GET /authorize` mit gültigen Parametern kommt / Then antwortet der Dienst 302 auf `/?rueckweg=` mit dem urlencodierten Pfad samt aller Parameter und zeigt keine Zustimmungsseite.
- **AC-3:** Given angemeldet / When `GET /authorize` mit fremdem `redirect_uri`, unbekanntem Client, falscher oder fehlender Challenge, `code_challenge_method` ≠ `S256`, `response_type` ≠ `code`, fehlendem `state`, doppeltem Parameter oder fremdem `resource` kommt / Then antwortet der Dienst 400 mit „Diese Anfrage kann BuHa nicht annehmen.“ und ohne `Location`-Kopf, auch ohne Sitzung.
- **AC-4:** Given angemeldet / When das Formular mit `wahl=erlauben` und Herkunft `basis` abgeschickt wird / Then antwortet der Dienst 302 auf `https://claude.ai/api/mcp/auth_callback` mit `code`, unverändertem `state` und `iss=<basis>`, und dieser Code lässt sich mit dem passenden `code_verifier` über `/token` genau einmal gegen einen Zugangsschlüssel tauschen, mit dem `POST /mcp` `tools/list` liefert.
- **AC-5:** Given angemeldet / When das Formular mit `wahl=abbrechen` abgeschickt wird / Then antwortet der Dienst 302 auf den Rücksprung mit `error=access_denied`, `state` und `iss`, ohne `code`, und in der Datenbank entsteht kein Code.
- **AC-6:** Given ein Formular `POST /authorize` ohne Sitzung, mit fremder oder fehlender Herkunft oder mit unbekannter `wahl` / When es abgeschickt wird / Then antwortet der Dienst 401, 403 bzw. 400 ohne Umleitung und stellt keinen Code aus.
- **AC-7:** Given die Web-App wird mit `/?rueckweg=%2Fauthorize%3F…` geöffnet und der Betreiber meldet sich mit Adresse und Code an / When die Anmeldung gelingt / Then landet der Browser auf der Zustimmungsseite, `rueckweg` steht danach nicht mehr in der Adresse und nicht mehr im `sessionStorage`; ist die Web-App schon angemeldet, geht es sofort weiter.
- **AC-8:** Given die Web-App wird mit `rueckweg` `https://fremd.example/`, `//fremd.example`, `/\\fremd`, `/authorize%0a…`, `/api/belege` oder über 2048 Zeichen geöffnet / When die Anmeldung gelingt / Then bleibt die App auf ihrer Startseite und der Wert wird nicht gespeichert.
- **AC-9:** Given der Dienst nach dem Ausliefern / When Claude den Konnektor im Claude-Konto des Betreibers verbindet und ein Lesewerkzeug aufruft / Then gelingt „Verbinden“ und das Werkzeug liefert echte Daten (Beleg als Bericht im Issue #66, ohne echte Belegdaten).

## Was darf sich nicht ändern

- `/token`, `/register`, `/mcp`, die Metadaten und `code_ausstellen` verhalten sich nach außen wie bisher; alle bestehenden Tests bleiben grün.
- Die Web-App, ihre Anmeldung und ihre CSP bleiben, wie sie sind, außer dem Rücksprung.
- Ohne Sitzung entsteht nie ein Code; BuHa leitet nie an eine andere Adresse als den festen Rücksprung von claude.ai weiter.
- Archiv, Index und Merkliste werden nicht berührt. Keine neue Abhängigkeit.

## Manuelle Test-Schritte

Keine; alles prüfen Tests. Dazu in `/60-validate` der Durchlauf als Nutzer gegen den lokal gestarteten Dienst mit erfundenen Daten im Browser (Rücksprung, Zustimmungsseite, Erlauben und Abbrechen), Bildschirmfoto hell ins Issue #66; die echte Einbindung (AC-9) in `/70-deploy`.

## Test Plan

Inline während der Umsetzung, jeweils zuerst rot, dann grün:

- [ ] `tests/test_zustimmung.py`: Zustimmungsseite, Wortlaute, Köpfe, kein Skript (AC-1)
- [ ] ohne Sitzung 302 auf `/?rueckweg=` (AC-2)
- [ ] alle ungültigen Parameter → 400 ohne `Location` (AC-3)
- [ ] Erlauben → Code → `/token` → `/mcp` `tools/list` (AC-4)
- [ ] Abbrechen ohne Code (AC-5)
- [ ] POST ohne Sitzung, fremde Herkunft, falsche Wahl (AC-6)
- [ ] Playwright: Rücksprung nach der Anmeldung und bei schon angemeldeter App (AC-7)
- [ ] Playwright: fremde und unsaubere Rückwege werden verworfen (AC-8)
- [ ] `/70-deploy`: Verbinden in claude.ai, Lesewerkzeug mit echten Daten (AC-9)

## Definition of Done

- AC-1 bis AC-8 durch Tests belegt, alle Tests grün, CI grün; AC-9 nach dem Ausliefern belegt.
- Durchlauf als Nutzer im Browser mit erfundenen Daten, Bildschirmfoto hell im Issue #66.
- `docs/architektur.md` und README ergänzt; Umfang höchstens fünf Dateien und rund 160 Zeilen App-Code.

## Changelog

- **2026-12-23, Betreiber-Entscheidung nach Auslieferung von #17:** Claude kann offene Anhänge nach Ja des Betreibers archivieren, weglassen und zurückholen (ADR-0010). Die Zustimmungsseite nennt deshalb unter „Claude darf:“ drei Punkte, die die Zeilen `zustimmung.lesen`/`zustimmung.nicht` der Wortlaut-Tabelle ersetzen: `zustimmung.lesen` „Belege und offene Aufgaben lesen“, neu `zustimmung.aendern` „Offene Anhänge nach deinem Ja archivieren, weglassen oder zurückholen“, `zustimmung.nicht` „Nichts löschen“. „Die beiden Rechte“ in AC-1 meint diese drei Punkte. Gewählt „Ausführlich“, verworfen „Nach deinem Ja offene Anhänge erledigen“. „Claude darf nur lesen“ unter „Nicht dabei“ gilt damit nicht mehr; `scope` wird weiter ignoriert.
- **2026-12-23, Entscheidung Tech Lead:** AC-9 (Verbinden in claude.ai mit echten Daten) ist nach der Auslieferung prüfbar und deshalb wörtlich in das Folge-Issue #89 verschoben (verlinkt mit #66 und #51). #66 belegt AC-1 bis AC-8; AC-9 gilt hier nicht mehr als Abnahmekriterium, die Einbindung in claude.ai geschieht und wird belegt in #89.
