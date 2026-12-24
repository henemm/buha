# Mini-Spec: Web-App „BuHa“, Belege ansehen

Issue: #12 (Epic #34, Gesamtauftrag #25). Workflow: `webapp-belege-ansehen`, Fast Track.

## Problem und Ziel

Die archivierten Belege lassen sich bisher nur auf dem Server mit `belege liste` einsehen. Nach diesem Schritt hat BuHa eine Ansicht „Belege“: alle archivierten Belege nach Monat, mit Suche, und zu jedem Beleg Absender, Betreff, Eingangs- und Archivzeit, Herkunft und den Knopf „Original öffnen“, der die archivierte Datei unverändert in einem neuen Fenster öffnet. Die App hält dabei nichts davon im Gerätespeicher vor.

## Grundlage

- Betreiber-Vorgabe 22.12.2026: Desktop zuerst, Handy „zur Not“; keine Bildvorschau mit Zoom, sondern „Original öffnen“ (Issue #12, Kommentar „Betreiber-Vorgabe 22.12.2026 und neue Desktop-Entwürfe“).
- Betreiber-Entscheidung 22.12.2026: **Entwurf A „Liste und Beleg nebeneinander“** (Issue #12, Kommentar „Entscheidung des Betreibers (22.12.2026): Entwurf A“). Verworfen: Alternative B (Tabelle, Beleg auf eigener Seite), Handy-Entwürfe, Bildvorschau mit Zoom.
- Bestehende Bausteine, nichts neu erfinden: `manifest.lese_index` (lokaler Index `manifest.jsonl`), `archiv.oeffne` und `archiv.dokument_schluessel`, `config.lade`, die Sperre `dienst.schutz` (alles außer `@frei` braucht Anmeldung und bekommt `Cache-Control: no-store`), Gestaltung und Muster aus `app.css`/`app.js` (#10, #11, #27).

## Scope

App-Code, zusammen rund 250 Zeilen, fünf Dateien:

| Datei | Änderung |
|---|---|
| `src/belege/dienst.py` | Archivzugang aus `config.toml`; Wege `GET /api/belege` und `GET /api/belege/{sha256}/datei` (beide hinter der Anmeldung) |
| `src/belege/web/index.html` | Seitenleiste „Aufgaben“, „Belege“, „Abmelden“; Bereich Belege mit Suchfeld, Liste und Beleg |
| `src/belege/web/app.js` | Ansicht wechseln, Liste laden, nach Monat gliedern, suchen, Beleg zeigen, „Original öffnen“ |
| `src/belege/web/app.css` | Seitenleiste, zweispaltige Belege-Ansicht ab Desktop-Breite, schmale Darstellung untereinander |
| `src/belege/texte_de.py` | neue Wortlaute (Tabelle unten) |

Ohne Logik: README (Abschnitt Dienst: `BUHA_KONFIG`). Tests (zählen nicht zum Umfang): `tests/test_dienst.py`, `tests/test_oberflaeche.py`, mit erfundenen Belegen aus `beispiele/belege/` in einem lokalen Archiv unter `tmp_path`.

Nicht dabei: offene Anhänge entscheiden (#13), Belege ändern oder löschen, Bildvorschau, Adresse im Netz (#14).

## Festlegungen

**Archivzugang.** `app_bauen(einstellungen, jetzt, konfig=None)` bekommt die Konfiguration als Argument (Tests reichen eine eigene mit lokalem Archiv). `starten()` liest sie aus `BUHA_KONFIG` (Vorgabe `config.toml` im aktuellen Ordner) mit `config.lade`. Fehlt die Datei, startet der Dienst trotzdem (Anmeldung und Aufgaben gehen weiter), und beide Belege-Wege antworten 503 `{"fehler": "archiv"}`. Eine vorhandene, aber fehlerhafte Datei bricht den Start mit der Meldung von `config.lade` ab, wie bei `EinstellungsFehler`. Das Archiv wird nur gelesen (`lese`), nie geschrieben.

**`GET /api/belege`.** Liest bei jedem Abruf `manifest.lese_index(konfig.index_pfad)` und liefert `{"belege": [...]}`, neueste zuerst (nach `empfangen_am`, sonst `aufgenommen_am`; bei Gleichstand `sha256`). Je Beleg: `sha256`, `eingegangen` (`empfangen_am` oder `null`), `archiviert` (`aufgenommen_am`), `quelle`, `von` und `betreff` (aus `quell_info`, sonst `null`), `dateiname`, `groesse`, `format`. Mehr nicht: keine Erkennungsdaten, keine Pfade.

**`GET /api/belege/{sha256}/datei`.** `sha256` muss 64 Kleinbuchstaben-Hexzeichen sein und im Index stehen, sonst 404. Die Antwort enthält die Bytes aus `archiv.lese(dokument_schluessel(sha256))` unverändert (Lesen in `asyncio.to_thread`, das GCS-Archiv blockiert). Köpfe: `Cache-Control: no-store` (setzt die Sperre ohnehin), `X-Content-Type-Options: nosniff`, `Content-Disposition: inline; filename*=UTF-8''<Dateiname, prozentkodiert>`. Art je Format:
- `pdf`, `zugferd` → `application/pdf`, dazu `Content-Security-Policy: default-src 'none'; frame-ancestors 'none'` (ohne `sandbox`, weil Chrome PDFs in einer Sandbox nicht anzeigt).
- `bild` mit `image/jpeg` oder `image/png` → diese Art, Köpfe wie bei PDF.
- `e-rechnung-xml`, `xml` → `text/plain; charset=utf-8` (der Browser zeigt den Text, führt nichts aus), dazu `Content-Security-Policy: sandbox`.
- alles andere (z. B. HEIC, TIFF) → `application/octet-stream` mit `Content-Disposition: attachment`; der Browser lädt die Datei herunter.

**Kein Vorrat auf dem Gerät.** Beide Wege laufen durch die Sperre und tragen `Cache-Control: no-store`. Der Helfer `sw.js` bleibt unverändert: er bedient nur `/`, `/app/…` und `/api/texte/…` aus dem Vorrat, `/api/belege…` geht unverändert ins Netz. Die App schreibt nichts davon in `localStorage`, `sessionStorage`, `IndexedDB` oder die Cache-API.

**Seitenleiste** (Entwurf A). Ab 900 px Fensterbreite links eine feste Leiste mit Symbol und „BuHa“, darunter „Aufgaben“ und „Belege“ (die gewählte hervorgehoben, `aria-current="page"`), unten „Abmelden“. Unter 900 px dieselben drei Einträge als Zeile oben. Die Wahl steht in der Adresse (`#belege`, ohne Zusatz Aufgaben), damit Neuladen und Zurück funktionieren. Bei der Anmeldung (#11) bleibt die Leiste verborgen.

**Belege, Desktop (ab 900 px).** Mitte die Liste, rechts der gewählte Beleg. Über der Liste das Suchfeld mit dem Platzhalter „Suchen: Absender, Betreff, Datei“. Die Liste ist nach Monat gegliedert (Monat des Eingangs, sonst der Archivierung, in Ortszeit Europe/Berlin): Kopf „Dezember 2026“ mit „3 Belege“ bzw. „1 Beleg“. Jede Zeile: Symbol der Quelle (Mail bzw. Ordner), erste Zeile Absender (Anzeigename aus `von`, ohne die Adresse in spitzen Klammern; ohne `von` der Dateiname), zweite Zeile Betreff (ohne Betreff die Art), rechts das Datum „10.12.“ und bei `zugferd`/`e-rechnung-xml` die Marke „E-Rechnung“. Beim Öffnen ist der neueste Beleg gewählt; ein Klick wählt einen anderen. Die Zeilen sind Knöpfe, per Tastatur erreichbar.

**Beleg** (rechte Spalte). Überschrift „Beleg“, Absender als Titel, Betreff darunter, Knopf „Original öffnen“ (mindestens 44 px hoch) und darunter „Öffnet die archivierte Datei unverändert in einem neuen Fenster.“ Dann „Eingegangen“ und „Archiviert“ als „02.12.2026, 09:41 Uhr“ (Europe/Berlin; ohne Eingangszeit „–“). Abschnitt „Herkunft“: „Quelle“ (Gmail, Ordner, Datei), „Von“ (der volle Kopf `von`), „Betreff“, „Datei“ („hosting-dezember.pdf · 48 KB“, KB = 1024 Byte, aufgerundet, ab 1024 KB „1,2 MB“), „Art“. Zeilen ohne Wert („Von“, „Betreff“ bei Ordner-Belegen) entfallen. „Original öffnen“ ist ein Verweis auf `/api/belege/<sha256>/datei` mit `target="_blank" rel="noopener"`.

**Schmale Bildschirme (unter 900 px, „zur Not“).** Erst die Liste; ein Tipp zeigt den Beleg allein mit dem Verweis „Zurück zur Liste“ oben. Nichts wird abgeschnitten, keine waagerechte Rollleiste bei 390 px Breite.

**Suche.** Auf dem Gerät, ohne neuen Abruf: Groß-/Kleinschreibung egal, jedes Wort der Eingabe muss in Absender (`von`), Betreff oder Dateiname vorkommen. Monate ohne Treffer entfallen, die Zahl im Monatskopf zählt die Treffer. Ohne Treffer: „Keine Belege gefunden.“ Ist der gewählte Beleg nicht mehr unter den Treffern, wird der erste Treffer gewählt.

**Zustände.** Leeres Archiv: „Noch keine Belege“ und „Sobald der tägliche Lauf Belege archiviert, stehen sie hier.“ Abruf scheitert (Netz): „Keine Verbindung.“ mit „Erneut versuchen“ wie bei den Aufgaben. 503 `archiv`: „Das Archiv ist gerade nicht erreichbar.“ mit „Erneut versuchen“. 401: Anmeldung wie bisher.

Sichtbare Texte, wörtlich (neu in `texte_de.py`; „Abmelden“, „Aufgaben“, „Keine Verbindung.“, „Erneut versuchen“ gibt es schon):

| Schlüssel | Wortlaut |
|---|---|
| `nav.belege` | Belege |
| `belege.titel` | Belege |
| `belege.suche` | Suchen: Absender, Betreff, Datei |
| `belege.anzahl.eins` | 1 Beleg |
| `belege.anzahl.viele` | {n} Belege |
| `belege.marke.erechnung` | E-Rechnung |
| `belege.keine.treffer` | Keine Belege gefunden. |
| `belege.leer.titel` | Noch keine Belege |
| `belege.leer.satz` | Sobald der tägliche Lauf Belege archiviert, stehen sie hier. |
| `belege.fehler.archiv` | Das Archiv ist gerade nicht erreichbar. |
| `beleg.titel` | Beleg |
| `beleg.oeffnen` | Original öffnen |
| `beleg.oeffnen.hinweis` | Öffnet die archivierte Datei unverändert in einem neuen Fenster. |
| `beleg.eingegangen` | Eingegangen |
| `beleg.archiviert` | Archiviert |
| `beleg.herkunft` | Herkunft |
| `beleg.quelle` | Quelle |
| `beleg.von` | Von |
| `beleg.betreff` | Betreff |
| `beleg.datei` | Datei |
| `beleg.art` | Art |
| `beleg.zurueck` | Zurück zur Liste |
| `beleg.uhr` | {zeit} Uhr |
| `quelle.gmail` | Gmail |
| `quelle.ordner` | Ordner |
| `quelle.datei` | Datei |
| `art.zugferd` | E-Rechnung (PDF) |
| `art.e-rechnung-xml` | E-Rechnung (XML) |
| `art.pdf` | PDF |
| `art.xml` | XML |
| `art.bild` | Bild |
| `art.sonstig` | Datei |

Monatsnamen kommen aus `Intl.DateTimeFormat('de-DE', {month: 'long', year: 'numeric', timeZone: 'Europe/Berlin'})`, kein eigener Wortlaut.

## Acceptance Criteria

- **AC-1:** Given ein lokales Archiv mit drei erfundenen Belegen (Gmail-PDF, Gmail-E-Rechnung, Ordner-Bild) im Index / When ein angemeldeter Abruf `GET /api/belege` kommt / Then antwortet der Dienst 200 mit allen drei Belegen neueste zuerst und genau den festgelegten Feldern, mit `Cache-Control: no-store`; ohne Anmeldung 401.
- **AC-2:** Given derselbe Bestand / When `GET /api/belege/<sha256>/datei` angemeldet abgerufen wird / Then sind die Bytes identisch mit der archivierten Datei (gleiche SHA-256), PDF kommt als `application/pdf` inline, XML als `text/plain` mit `sandbox`, mit `no-store` und `nosniff`; unbekannte, nicht 64-stellige oder fremde Kennungen sowie Pfadtricks ergeben 404, ohne Anmeldung 401.
- **AC-3:** Given `BUHA_KONFIG` zeigt auf eine fehlende Datei / When der Dienst startet und `/api/belege` abgerufen wird / Then läuft der Dienst, die Anmeldung funktioniert, und die Belege-Ansicht zeigt „Das Archiv ist gerade nicht erreichbar.“ mit „Erneut versuchen“.
- **AC-4:** Given angemeldet bei 1440 px Breite / When man in der Seitenleiste auf „Belege“ klickt / Then steht links die Leiste mit „Aufgaben“, „Belege“ (hervorgehoben) und „Abmelden“, in der Mitte die Liste mit Monatsköpfen wie „Dezember 2026“ und „2 Belege“, Zeilen mit Absender, Betreff, Datum und bei E-Rechnungen der Marke „E-Rechnung“, rechts der neueste Beleg mit allen festgelegten Angaben; die Adresse endet auf `#belege` und Neuladen zeigt wieder die Belege.
- **AC-5:** Given die Belege-Ansicht / When man einen anderen Beleg anklickt / Then zeigt die rechte Spalte dessen Absender, Betreff, „Eingegangen“ und „Archiviert“ im Format „02.12.2026, 09:41 Uhr“ (Europe/Berlin), „Herkunft“ mit Quelle, Von, Betreff, Datei samt Größe und Art; bei einem Ordner-Beleg fehlen die Zeilen „Von“ und „Betreff“.
- **AC-6:** Given ein gewählter Beleg / When man auf „Original öffnen“ klickt / Then öffnet sich ein neues Fenster mit `/api/belege/<sha256>/datei`, dessen Inhalt Byte für Byte der archivierten Datei entspricht.
- **AC-7:** Given die Belege-Ansicht / When man „hosting“ bzw. „rechnung dezember“ ins Suchfeld tippt / Then bleiben nur Belege, bei denen jedes Wort in Absender, Betreff oder Dateiname vorkommt, Monatsköpfe zählen die Treffer, leere Monate entfallen; bei einem Wort ohne Treffer steht „Keine Belege gefunden.“
- **AC-8:** Given ein leeres Archiv / When man „Belege“ öffnet / Then steht „Noch keine Belege“ und „Sobald der tägliche Lauf Belege archiviert, stehen sie hier.“; scheitert der Abruf am Netz, steht „Keine Verbindung.“ mit „Erneut versuchen“, und ein Klick lädt bei Erfolg die Liste.
- **AC-9:** Given ein Fenster von 390 px Breite / When man „Belege“ öffnet und einen Beleg antippt / Then zeigt die Seite zuerst nur die Liste, nach dem Tippen nur den Beleg mit „Zurück zur Liste“, ohne waagerechtes Rollen; „Zurück zur Liste“ führt zur Liste zurück.
- **AC-10:** Given die App hat Belege angezeigt und ein Original geöffnet / When man danach Cache-API, `localStorage`, `sessionStorage` und IndexedDB des Browsers ausliest / Then enthält keiner davon eine Antwort von `/api/belege` oder Belegdaten (Absender, Betreff, Dateiname, Datei).
- **AC-11:** Given der Textkatalog / When die Prüfung der Oberfläche läuft / Then stehen alle neuen Wortlaute nur in `texte_de.py` (nicht in `index.html` oder `app.js`), die Seite lädt nichts von fremden Adressen, und die neuen Flächen halten in hell und dunkel mindestens 4,5:1 Kontrast für Schrift, Nebentext und Akzent.

## Was darf sich nicht ändern

- Das Archiv wird nur gelesen; kein Weg schreibt, ändert oder löscht etwas darin (GoBD).
- Anmeldung, Aufgabenliste, Hinweis „Neue Version verfügbar“ und der Helfer `sw.js` verhalten sich wie bisher; die bestehenden Tests bleiben grün.
- Ohne Anmeldung gibt kein Weg Belegdaten preis.
- Der Dienst lauscht weiter nur auf 127.0.0.1.

## Manuelle Test-Schritte

Keine; alles wird von Tests geprüft (Unit-Tests im Dienst, Oberflächentests mit Playwright in Chromium und WebKit bei 1440 px und 390 px), dazu der Durchlauf als Nutzer im lokal gestarteten Dienst mit erfundenen Belegen (`/60-validate`).

## Test Plan

Inline während der Umsetzung, jeweils zuerst rot, dann grün:

- [ ] `test_dienst.py`: `/api/belege` Felder, Reihenfolge, 401, `no-store` (AC-1)
- [ ] `test_dienst.py`: Datei-Weg Bytes, Arten und Köpfe, 404 für unbekannt, falsches Format, Pfadtricks; 401 (AC-2)
- [ ] `test_dienst.py`: fehlende Konfiguration → 503 `archiv`, Anmeldung geht (AC-3)
- [ ] `test_oberflaeche.py`: Seitenleiste, Liste nach Monat, gewählter Beleg, `#belege` nach Neuladen (AC-4, AC-5)
- [ ] `test_oberflaeche.py`: „Original öffnen“ öffnet neues Fenster mit identischen Bytes (AC-6)
- [ ] `test_oberflaeche.py`: Suche, Trefferzahl, „Keine Belege gefunden.“ (AC-7)
- [ ] `test_oberflaeche.py`: leeres Archiv, Netzfehler, Archiv nicht erreichbar (AC-3, AC-8)
- [ ] `test_oberflaeche.py`: 390 px Liste → Beleg → zurück, kein waagerechtes Rollen (AC-9)
- [ ] `test_oberflaeche.py`: kein Belegdatum in Cache-API und Speichern des Browsers (AC-10)
- [ ] bestehende Katalog-, Fremdadressen- und Kontrasttests um die neuen Wortlaute und Flächen erweitert (AC-11)

## Definition of Done

- Alle AC durch die Tests oben belegt, Unit- und Oberflächentests grün (Chromium und WebKit), CI grün.
- Durchlauf als Nutzer im lokal gestarteten Dienst mit erfundenen Belegen bei 1440 px und 390 px, Bilder hell im Issue #12.
- README (Dienst, `BUHA_KONFIG`) aktualisiert; Umfang höchstens fünf Dateien und rund 250 Zeilen App-Code.
