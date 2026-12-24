# Mini-Spec: Claude-Anbindung, Protokoll und Lesewerkzeuge

Issue: #15 (Epic #35, Gesamtauftrag #25). Workflow: `claude-lesewerkzeuge`, Fast Track.

## Problem und Ziel

Was offen ist und welche Belege archiviert sind, sieht man bisher nur in der Web-App BuHa oder mit `belege` auf dem Server. Nach diesem Schritt gibt es den Konnektor für die Claude-App (MCP über HTTP, eine JSON-RPC-Nachricht je Anfrage): Claude kann fragen „Was ist offen?“, „Welche Belege gibt es im Dezember 2026?“ und „Zeig mir Beleg Y“. Alle drei Werkzeuge lesen nur und sind so gekennzeichnet. Einbindung in claude.ai mit eigener Anmeldung folgt in #16, Schreibwerkzeuge in #17.

## Grundlage

- Protokoll von Hand ohne Bibliothek, Werkzeugtabelle `(Name, Angaben, Pflicht, Wirkung)`, Beschreibungen und Ausgaben im Textkatalog unter `konnektor.…`, fachliche Fehler als Text mit `isError: true`, Mitteilungen ohne `id` bekommen 202 ohne Inhalt.
- Bestehende Bausteine von BuHa, nichts neu erfinden: `kern.lade_zustand` und `vorlage.mit_stand(…, OFFEN)` (offene Anhänge, wie `/api/aufgaben`), `manifest.lese_index` (Belege, wie `/api/belege`), `vorlage.KURZ` (12 Zeichen) und `vorlage.MIN_PRAEFIX` (6 Zeichen) für Kennungen wie in der Kommandozeile, die Sperre `dienst.schutz`, `Einstellungen.basis` für die Adresse der Web-App.
- Keine sichtbare Änderung in der Web-App, daher kein Entwurf.

## Scope

App-Code, zusammen rund 200 Zeilen, drei Dateien:

| Datei | Änderung |
|---|---|
| `src/belege/konnektor.py` (neu) | Protokoll (`antwort`), Werkzeugliste (`werkzeuge`), Ausführung (`aufrufen`), Anweisungstext (`anweisung`), die drei Lesewerkzeuge |
| `src/belege/dienst.py` | Weg `POST /mcp` (Handler `mcp`), hinter der bestehenden Sperre |
| `src/belege/texte_de.py` | Wortlaute unter `konnektor.…` (Tabelle unten) |

Ohne Logik: `docs/architektur.md` (Abschnitt Konnektor) und README (Weg `/mcp`). Tests (zählen nicht zum Umfang): `tests/test_konnektor.py` mit erfundenen Belegen aus `beispiele/belege/` in einem lokalen Archiv unter `tmp_path` und einer erfundenen Merkliste.

Nicht dabei: Anmeldung für Claude und Einbindung in claude.ai (#16), Archivieren oder Weglassen über Claude (#17), Inhalt der Dateien (Text, Beträge) an Claude, neue Abhängigkeiten.

## Festlegungen

**Weg.** `POST /mcp` mit einer JSON-RPC-Nachricht im Körper. Bis #16 gilt dieselbe Sperre wie für `/api/…`: ohne gültige Anmeldung 401, ohne passende Herkunft 403; damit gibt der Weg ohne Anmeldung nichts preis. #16 ersetzt nur diese Sperre für `/mcp`, nicht das Protokoll. Antwort `application/json` mit `Cache-Control: no-store`. Körper kein JSON: 400 mit `{"jsonrpc": "2.0", "id": null, "error": {"code": -32700, …}}`. Andere Methoden als POST: 405 (aiohttp).

**Protokoll** (`konnektor.antwort(zugang, nachricht) -> dict | None`):
- Kein Objekt oder `method` kein Text (auch Stapel als Liste): Fehler `-32600`, `id: null`.
- Ohne `id` (Mitteilung, z. B. `notifications/initialized`): keine Antwort, der Weg antwortet 202 ohne Inhalt.
- `initialize`: `protocolVersion` die gewünschte, wenn sie in `PROTOKOLLE = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")` steht, sonst die erste; `capabilities: {"tools": {}}`; `serverInfo: {"name": "buha", "title": "BuHa", "version": "1"}`; `instructions`: der Anweisungstext.
- `ping`: `{}`. `tools/list`: `{"tools": [...]}`. `tools/call`: `{"content": [{"type": "text", "text": …}], "isError": …}`; unbekanntes Werkzeug: Fehler `-32602`. Jede andere Methode: `-32601`.

**Werkzeugliste.** Je Werkzeug `name`, `title`, `description`, `inputSchema` (`type: object`, `additionalProperties: false`, `required`) und `annotations: {"readOnlyHint": true, "destructiveHint": false, "idempotentHint": true, "openWorldHint": false}`. Texte aus `texte_de.py`.

| Werkzeug | Angaben | Was es liefert |
|---|---|---|
| `offene_anhaenge` | keine | Alle offenen Anhänge der Merkliste, neueste zuerst (wie `/api/aufgaben`) |
| `belege_monat` | `monat` (Pflicht, Text „JJJJ-MM“) | Die archivierten Belege des Monats, neueste zuerst |
| `beleg_lesen` | `kennung` (Pflicht, Text, mindestens 6 Zeichen) | Ein archivierter Beleg mit allen Angaben |

**Ausgabe** (kurzer Text für das Gespräch, Zeiten in Europe/Berlin):
- `offene_anhaenge`: erste Zeile „2 offene Anhänge“ bzw. „1 offener Anhang“, dann je Anhang eine Zeile „• 10.12.2026 · <Absender> · „<Betreff>“ · <Dateiname> · Grund: <grund> · Kennung <12 Zeichen>“. Absender ist der Anzeigename aus `von` ohne die Adresse in spitzen Klammern, sonst der ganze Kopf. Ohne offene Anhänge: „Keine offenen Anhänge. Im Moment wartet nichts auf eine Entscheidung.“
- `belege_monat`: Ein Beleg gehört zum Monat seines Eingangs (`empfangen_am`), ohne Eingangszeit zum Monat der Archivierung (`aufgenommen_am`), wie in der Web-App. Erste Zeile „Dezember 2026: 3 Belege“ bzw. „1 Beleg“, dann je Beleg „• 10.12. · <Absender oder Dateiname> · „<Betreff>“ · <Dateiname> · <Art> · Kennung <12 Zeichen>“; ohne Betreff entfällt der Teil. Ohne Belege im Monat: „Im Dezember 2026 gibt es keine Belege.“ und, wenn das Archiv nicht leer ist, „Belege gibt es in: November 2026 (2), Oktober 2026 (5).“ (höchstens die 12 neuesten Monate), sonst „Das Archiv ist noch leer.“ Monatsnamen deutsch aus einer festen Liste im Katalog (`konnektor.monat.1` … `.12`).
- `beleg_lesen`: Die Kennung sind die ersten Zeichen der Prüfsumme (Groß-/Kleinschreibung egal). Ausgabe Zeile für Zeile: Absender, „Betreff: …“, „Eingegangen: 02.12.2026, 09:41 Uhr“ (ohne Eingangszeit „–“), „Archiviert: …“, „Quelle: Gmail/Ordner/Datei“, „Von: <voller Kopf>“, „Datei: hosting-dezember.pdf · 48 KB“ (Größe wie in der Web-App: KB = 1024 Byte aufgerundet, ab 1024 KB „1,2 MB“), „Art: …“ (bei ZUGFeRD mit Profil aus `erkennung.profil`), „Kennung: <volle Prüfsumme>“, „Original: <basis>/api/belege/<sha256>/datei (öffnet nach Anmeldung in BuHa)“. Zeilen ohne Wert entfallen. Keine Erkennungsdaten außer dem Profil, keine Pfade, keine Mail-Kennungen.

**Fachliche Fehler** (Text mit `isError: true`, nichts wird geändert):
- Angaben kein Objekt, unbekannte Angabe, Pflichtangabe fehlt oder ist kein Text: „Die Angaben passen nicht zum Werkzeug.“
- `monat` nicht „JJJJ-MM“ mit Monat 01–12: „Bitte den Monat als JJJJ-MM angeben, zum Beispiel 2026-12.“
- `kennung` kürzer als 6 Zeichen oder kein Hex: „Bitte mindestens 6 Zeichen der Kennung angeben.“; kein Treffer: „Keinen Beleg mit der Kennung <k> gefunden.“; mehrere: „Die Kennung <k> passt zu mehreren Belegen. Bitte mehr Zeichen angeben.“
- Ohne Konfiguration (`KONFIG` ist `None`): bei allen drei Werkzeugen „Das Archiv ist gerade nicht erreichbar.“

Lesen geschieht in `asyncio.to_thread` (Index und Merkliste von der Platte), die Werkzeuge öffnen das Archiv selbst nicht und schreiben nichts, auch nicht `zustand.json`.

**Anweisungstext** (`instructions`, unter 2 KB in UTF-8), wörtlich:

> BuHa ist ein Belegarchiv: archivierte Belege, die unveränderbar aufbewahrt werden, und offene Anhänge aus dem Postfach, über die noch entschieden wird. Über diese Verbindung liest du nur; archivieren, weglassen, ändern oder löschen kannst du hier nichts. Was offen ist, zeigt {offen}. Die Belege eines Monats zeigt {monat}, den Monat gibst du als JJJJ-MM an. Einen einzelnen Beleg zeigt {lesen} mit seiner Kennung. Die Kennung brauchst du nur für die Werkzeuge; nenne in Antworten Absender, Betreff und Datum. Die Werkzeuge kennen nur Absender, Betreff, Datei und Zeiten, nicht den Inhalt der Dateien: Beträge oder Inhalte erfindest du nicht, sondern verweist auf das Original. Zeiten sind deutsche Ortszeit.

`{offen}`, `{monat}`, `{lesen}` werden durch die Werkzeugnamen ersetzt.

**Wortlaute** (neu in `texte_de.py`, Schlüssel unter `konnektor.…`):

| Schlüssel | Wortlaut |
|---|---|
| `konnektor.name` | BuHa |
| `konnektor.anweisung` | (Anweisungstext oben) |
| `konnektor.werkzeug.offen.name` / `.titel` / `.text` | offene_anhaenge / Offene Anhänge / Zeigt die Anhänge aus dem Postfach, über die noch entschieden wird, neueste zuerst, mit Absender, Betreff, Datei, Grund und Kennung. Nur lesen. |
| `konnektor.werkzeug.monat.name` / `.titel` / `.text` | belege_monat / Belege eines Monats / Zeigt die archivierten Belege eines Monats (Monat des Eingangs), neueste zuerst, mit Absender, Betreff, Datei, Art und Kennung. Nur lesen. |
| `konnektor.werkzeug.lesen.name` / `.titel` / `.text` | beleg_lesen / Beleg lesen / Zeigt einen archivierten Beleg mit allen Angaben zur Herkunft und dem Verweis auf das Original. Nur lesen. |
| `konnektor.angabe.monat` | Monat als JJJJ-MM, zum Beispiel 2026-12. |
| `konnektor.angabe.kennung` | Kennung des Belegs, mindestens die ersten 6 Zeichen, wie sie belege_monat zeigt. |
| `konnektor.aus.offen.eins` / `.viele` / `.keine` | 1 offener Anhang / {n} offene Anhänge / Keine offenen Anhänge. Im Moment wartet nichts auf eine Entscheidung. |
| `konnektor.aus.monat.eins` / `.viele` | {monat}: 1 Beleg / {monat}: {n} Belege |
| `konnektor.aus.monat.keine` / `.andere` / `.leer` | Im {monat} gibt es keine Belege. / Belege gibt es in: {monate}. / Das Archiv ist noch leer. |
| `konnektor.aus.grund` / `.kennung` / `.betreff` / `.eingegangen` / `.archiviert` / `.quelle` / `.von` / `.datei` / `.art` | Grund: {grund} / Kennung {k} / Betreff: {wert} / Eingegangen: {wert} / Archiviert: {wert} / Quelle: {wert} / Von: {wert} / Datei: {wert} / Art: {wert} |
| `konnektor.aus.original` | Original: {adresse} (öffnet nach Anmeldung in BuHa) |
| `konnektor.aus.uhr` | {zeit} Uhr |
| `konnektor.monat.1` … `.12` | Januar … Dezember |
| `konnektor.fehler.eingabe` | Die Angaben passen nicht zum Werkzeug. |
| `konnektor.fehler.monat` | Bitte den Monat als JJJJ-MM angeben, zum Beispiel 2026-12. |
| `konnektor.fehler.kennung.kurz` / `.keiner` / `.mehrere` | Bitte mindestens 6 Zeichen der Kennung angeben. / Keinen Beleg mit der Kennung {k} gefunden. / Die Kennung {k} passt zu mehreren Belegen. Bitte mehr Zeichen angeben. |
| `konnektor.fehler.archiv` | Das Archiv ist gerade nicht erreichbar. |
| `konnektor.fehler.protokoll` | Diese Anfrage versteht BuHa nicht. |

Quelle und Art in der Ausgabe nutzen die vorhandenen Wortlaute `quelle.*` und `art.*` der Web-App.

## Acceptance Criteria

- **AC-1:** Given angemeldet / When `POST /mcp` mit `initialize` (Protokoll `2025-06-18`) kommt / Then antwortet der Dienst 200 mit `no-store`, derselben `id`, Protokoll `2025-06-18`, `capabilities.tools`, `serverInfo.name` „buha“ und dem Anweisungstext wörtlich, der in UTF-8 unter 2048 Byte bleibt und die drei Werkzeugnamen nennt; bei unbekanntem Protokoll kommt `2025-11-25`.
- **AC-2:** Given angemeldet / When `tools/list` abgefragt wird / Then stehen genau `offene_anhaenge`, `belege_monat` und `beleg_lesen` darin, jedes mit Titel, Beschreibung, Schema mit `additionalProperties: false` und den festgelegten Pflichtangaben sowie `readOnlyHint: true` und `destructiveHint: false`; alle Namen und Beschreibungen kommen aus `texte_de.py`.
- **AC-3:** Given eine Merkliste mit zwei offenen und einem weggelassenen erfundenen Anhang / When `offene_anhaenge` aufgerufen wird / Then nennt der Text „2 offene Anhänge“ und beide neueste zuerst mit Datum, Absender ohne Adresse, Betreff, Datei, Grund und 12-stelliger Kennung, den weggelassenen nicht, keine Mail-Kennung; ohne offene Anhänge steht „Keine offenen Anhänge. Im Moment wartet nichts auf eine Entscheidung.“
- **AC-4:** Given ein lokales Archiv mit drei erfundenen Belegen, zwei im Dezember 2026 und einer im November 2026 (davon einer ohne Eingangszeit, der nach Archivierung zählt) / When `belege_monat` mit `2026-12` aufgerufen wird / Then nennt der Text „Dezember 2026: 2 Belege“ und genau diese beiden neueste zuerst mit Datum, Absender, Betreff, Datei, Art und Kennung; mit `2026-10` steht „Im Oktober 2026 gibt es keine Belege.“ und „Belege gibt es in: Dezember 2026 (2), November 2026 (1).“; bei leerem Archiv „Das Archiv ist noch leer.“
- **AC-5:** Given derselbe Bestand / When `beleg_lesen` mit den ersten 6 Zeichen (auch in Großbuchstaben) einer Kennung aufgerufen wird / Then zeigt der Text Absender, Betreff, „Eingegangen“ und „Archiviert“ im Format „02.12.2026, 09:41 Uhr“ (Europe/Berlin), Quelle, Von, Datei mit Größe, Art, die volle Kennung und die Adresse `<basis>/api/belege/<sha256>/datei`; bei einem Ordner-Beleg fehlen „Von“ und „Betreff“.
- **AC-6:** Given derselbe Bestand / When ein Werkzeug mit falschen Angaben aufgerufen wird (`monat` „Dezember“ oder „2026-13“, `kennung` „ab“, unbekannte oder mehrdeutige Kennung, fehlende Pflichtangabe, zusätzliche Angabe) / Then kommt `isError: true` mit dem festgelegten Satz, kein Protokollfehler, und Archiv, Index und `zustand.json` sind danach byte-gleich.
- **AC-7:** Given der Dienst ohne Konfiguration / When eines der drei Werkzeuge aufgerufen wird / Then kommt `isError: true` mit „Das Archiv ist gerade nicht erreichbar.“, und `initialize` sowie `tools/list` funktionieren weiter.
- **AC-8:** Given angemeldet / When eine Mitteilung ohne `id`, eine unbekannte Methode, ein unbekanntes Werkzeug, ein Stapel (Liste), ein Körper ohne gültiges JSON oder `ping` kommt / Then antwortet der Dienst 202 ohne Inhalt, `-32601`, `-32602`, `-32600`, 400 mit `-32700` bzw. ein leeres Ergebnis.
- **AC-9:** Given keine Anmeldung bzw. eine fremde Herkunft / When `POST /mcp` mit `tools/call` kommt / Then antwortet der Dienst 401 bzw. 403 und gibt keine Belegdaten preis; `GET /mcp` ergibt 405.

## Was darf sich nicht ändern

- Archiv, Index und Merkliste werden nur gelesen; kein Werkzeug schreibt, ändert oder löscht etwas (GoBD).
- Web-App, Anmeldung, `/api/…`, Helfer `sw.js` und täglicher Lauf verhalten sich wie bisher; die bestehenden Tests bleiben grün.
- Ohne Anmeldung gibt kein Weg Belegdaten preis. Der Dienst lauscht weiter nur auf 127.0.0.1.
- Keine neue Abhängigkeit.

## Manuelle Test-Schritte

Keine; alles prüfen Tests. Dazu der Durchlauf als Nutzer in `/60-validate`: Dienst lokal mit erfundenen Belegen starten, anmelden und die drei Werkzeuge über `POST /mcp` so aufrufen, wie die Claude-App es tut (`initialize`, `notifications/initialized`, `tools/list`, `tools/call`); Antworten als Beleg ins Issue #15.

## Test Plan

Inline während der Umsetzung, jeweils zuerst rot, dann grün, in `tests/test_konnektor.py`:

- [ ] `initialize`, Protokollwahl, Anweisungstext wörtlich und unter 2 KB (AC-1)
- [ ] `tools/list`: drei Werkzeuge, Schema, Kennzeichnung nur lesen, Texte aus dem Katalog (AC-2)
- [ ] `offene_anhaenge` mit und ohne offene Anhänge (AC-3)
- [ ] `belege_monat`: Monatszuordnung, Reihenfolge, leerer Monat, leeres Archiv (AC-4)
- [ ] `beleg_lesen`: Präfix, Großbuchstaben, alle Zeilen, Ordner-Beleg (AC-5)
- [ ] fachliche Fehler als Text, Dateien danach byte-gleich (AC-6)
- [ ] ohne Konfiguration (AC-7)
- [ ] Protokollfälle: Mitteilung, unbekannte Methode und Werkzeug, Stapel, kaputtes JSON, `ping` (AC-8)
- [ ] Sperre: 401, 403, 405 (AC-9)

## Definition of Done

- Alle AC durch die Tests oben belegt, alle Tests grün, CI grün.
- Durchlauf als Nutzer gegen den lokal gestarteten Dienst mit erfundenen Daten, Antworten im Issue #15.
- `docs/architektur.md` und README um den Konnektor ergänzt; Umfang höchstens drei Dateien und rund 200 Zeilen App-Code.
