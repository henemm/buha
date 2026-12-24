# Mini-Spec: Web-App „BuHa“, Dienst und Gerüst mit leerer Aufgabenliste

Issue: #10 (Epic #25). Workflow: `webapp-geruest`, Fast Track.

## Problem und Ziel

Die Buchführung lässt sich bisher nur über Befehle im Terminal bedienen. Nach diesem Schritt gibt es einen Dienst, der die Web-App „BuHa“ ausliefert. Ihre Startseite ist die Aufgabenliste, noch ohne Inhalte: „Alles erledigt“.

## Grundlage

- Entwurf und Betreiber-Entscheidung vom 21.12.2026: Issue #10 (Kommentare „Entwurf der Startseite“ und „Entscheidung des Betreibers“). Gewählt: Variante A (ein Stapel je Art), Name „BuHa“.

## Scope

Neue Dateien (App-Code, zusammen rund 250 Zeilen):

| Datei | Inhalt |
|---|---|
| `src/belege/dienst.py` | aiohttp-Dienst: `/` (Seite), `/app/{pfad}` (Dateien der App), `/api/gesundheit`, `/api/texte/de`, `/api/aufgaben`; `app_bauen()` und `starten(port)` |
| `src/belege/texte_de.py` | Textkatalog (alle sichtbaren Wortlaute) |
| `src/belege/web/index.html` | Gerüst ohne sichtbare Texte |
| `src/belege/web/app.js` | Texte laden, Aufgaben laden, leeren Zustand oder Fehlerzeile zeigen |
| `src/belege/web/app.css` | Tokens hell und dunkel, Kopfzeile, leerer Zustand |

Dazu ohne Logik: `src/belege/web/symbol.svg`, `src/belege/web/schriften/` (die vier woff2-Dateien und zwei Lizenztexte), in `src/belege/cli.py` der Befehl `belege dienst [--port N]`, in `pyproject.toml` die Gruppe `web` und die Web-Dateien als Paketdaten, in `.github/workflows/tests.yml` die Browser für die Oberflächentests.

Tests (zählen nicht zum Umfang): `tests/test_dienst.py`, `tests/test_oberflaeche.py`.

## Festlegungen

- Der Dienst lauscht nur auf `127.0.0.1`, Vorgabe-Port 8437. Eine Adresse im Netz gibt es erst mit #14, nach der Anmeldung (#11).
- `/api/aufgaben` liefert `{"stapel": []}`. Die späteren Schritte füllen die Liste; die Seite zeigt den leeren Zustand, weil die Liste leer ist, nicht fest verdrahtet.
- Köpfe der Seite: `Content-Security-Policy: default-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'none'`, `Referrer-Policy: same-origin` (wegen der späteren Anmeldung), `X-Content-Type-Options: nosniff`, `Cache-Control: no-cache`.
- `/app/{pfad}` liefert nur Dateien unterhalb von `src/belege/web/` mit den Endungen `.js .css .svg .woff2 .txt .png`; alles andere 404.
- Farben hell wie im Entwurf: `--bg #F2F3F5`, `--surface #FFFFFF`, `--col #E7E9ED`, `--ink #1A2030`, `--muted #4B5362`, `--line #D3D7DE`, `--accent #27508C`, `--on-accent #FFFFFF`, `--warn #C2412D`. Dunkel: `--bg #111318`, `--surface #1C2028`, `--col #161A21`, `--ink #E9ECF2`, `--muted #98A1B0`, `--line #2A303B`, `--accent #8FB4F5`, `--on-accent #0F131A`, `--warn #F2735F`. Dunkel folgt dem Gerät (`prefers-color-scheme`), zusätzlich über `data-theme` setzbar.
- Schriften, Größen und Rundungen wie im Entwurf (Bricolage Grotesque für Überschriften, Figtree für Text, Angaben in rem).
- Symbol: abgerundetes Quadrat in der Akzentfarbe, darin ein weißer Beleg mit Zackenrand unten und Haken (Pfade im Entwurf).

Sichtbare Texte, wörtlich (alle aus `texte_de.py`):

| Schlüssel | Wortlaut |
|---|---|
| `app.name` | BuHa |
| `aufgaben.titel` | Aufgaben |
| `aufgaben.leer.titel` | Alles erledigt |
| `aufgaben.leer.satz` | Im Moment wartet nichts auf dich. |
| `fehler.verbindung` | Keine Verbindung. |
| `fehler.nochmal` | Erneut versuchen |

Der Fenstertitel ist „BuHa“.

## Acceptance Criteria

- **AC-1:** `belege dienst` startet den Dienst auf `127.0.0.1` (Port über `--port`, Vorgabe 8437); `GET /api/gesundheit` antwortet mit Status 200 und `{"ok": true}`.
- **AC-2:** `GET /` zeigt im Browser die Kopfzeile mit Symbol und der Überschrift „Aufgaben“ und darunter den leeren Zustand: Haken im Kreis, „Alles erledigt“, „Im Moment wartet nichts auf dich.“; der Fenstertitel ist „BuHa“.
- **AC-3:** Alle sichtbaren Wortlaute stehen nur in `texte_de.py`; ein Test stellt sicher, dass `index.html` keinen sichtbaren Text enthält und `app.js` keinen der Wortlaute des Katalogs.
- **AC-4:** Der leere Zustand erscheint, weil `GET /api/aufgaben` eine leere Liste liefert. Scheitert dieser Abruf, zeigt die Seite stattdessen „Keine Verbindung.“ mit dem Knopf „Erneut versuchen“ (mindestens 44 px hoch); ein Tipp darauf lädt erneut und zeigt bei Erfolg den leeren Zustand.
- **AC-5:** Hell und dunkel folgen dem Gerät mit den festgelegten Farbwerten; ein Test rechnet nach, dass Schrift, Nebentext und Akzent auf Seitengrund und Fläche in beiden Schemata mindestens 4,5:1 Kontrast haben.
- **AC-6:** Die Seite lädt nichts von fremden Servern (Schriften, Skript und Gestaltung kommen vom Dienst), trägt die festgelegten Köpfe und enthält weder `style=`-Attribute noch Skripte im HTML; ein Test zählt null Anfragen an andere Adressen.
- **AC-7:** `GET /app/…` liefert nur Dateien aus dem Web-Ordner mit erlaubter Endung; ein Pfad, der aus dem Ordner herausführt (`/app/../cli.py`, auch kodiert), und unbekannte Endungen ergeben 404.
- **AC-8:** Bei 390 px Breite (iPhone) und bei 1280 px (Rechner) rollt die Seite nicht seitwärts; am Rechner ist der Inhalt mittig und höchstens 720 px breit.
- **AC-9:** Die Oberflächentests laufen in Chromium und WebKit und sind Teil des Testlaufs auf GitHub; die bisherigen Tests bleiben grün.

## Nicht in diesem Schritt

- Installierbar, Service-Worker, „Neue Version verfügbar“: #27.
- Anmeldung (#11), Leiste unten und Personen-Kreis (ab #11 und #12), Inhalte der Aufgabenliste (#13, #19, #22, #23), Adresse im Netz (#14).

## Nebenwirkungen

- Neue Abhängigkeiten: `aiohttp` (Laufzeit, Gruppe `web`), `playwright` (nur Tests, Gruppe `dev`).
- Keine Änderung an bestehenden Befehlen, am Archiv oder am täglichen Lauf.

## Test Plan

- `tests/test_dienst.py` (ohne Browser): AC-1, AC-3, AC-5 (Kontrast gerechnet aus den Tokens in `app.css`), AC-6 (Köpfe, kein `style=`), AC-7.
- `tests/test_oberflaeche.py` (Playwright, Chromium und WebKit, Dienst auf freiem Port): AC-2, AC-4 (Abruf im Test abgefangen und zum Scheitern gebracht), AC-5 (Seitengrund hell und dunkel), AC-6 (Anfragen an andere Adressen gezählt), AC-8.
- AC-9: Lauf auf GitHub grün.
- Dazu den Dienst lokal starten, die Seite im Browser hell bei 390 px und 1280 px öffnen und als Bild ins Issue legen (dunkel prüft Claude selbst).

## Definition of Done

- Alle AC durch Tests belegt, Testlauf lokal und auf GitHub grün (Chromium und WebKit).
- Dienst lokal gestartet, Seite als Nutzer geöffnet, helle Bilder bei 390 px und 1280 px im Issue #10.
- `README.md` und `docs/architektur.md` nennen den Dienst und den Befehl `belege dienst`.
- Zusammengeführt, Issue #10 geschlossen, Epic #25 abgehakt.
