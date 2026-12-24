# Mini-Spec: Web-App „BuHa“ installierbar, Start ohne Netz, Hinweis „Neue Version verfügbar“

Issue: #27 (Epic #25). Workflow: `webapp-installierbar`, Fast Track.

## Problem und Ziel

BuHa ist bisher nur eine Seite im Browser: Sie hat kein Symbol für den Home-Bildschirm, startet ohne Netz nicht, und nach einer Auslieferung arbeitet man unbemerkt mit dem alten Stand weiter. Nach diesem Schritt lässt sich BuHa auf iPhone und Rechner wie eine App installieren, das Gerüst startet auch ohne Netz, und eine neue Fassung meldet sich mit der Karte „Neue Version verfügbar“.

## Grundlage

- Entwurf und Betreiber-Entscheidung vom 21.12.2026: Issue #27 (Kommentare „Entwurf: Hinweis Neue Version verfügbar“ und „Entscheidung des Betreibers“). Gewählt: Entwurf A „Karte unten“, Satz „BuHa lädt dabei einmal neu.“. Verworfen: Alternative B „Zeile oben“.

## Scope

App-Code, zusammen rund 160 Zeilen:

| Datei | Änderung |
|---|---|
| `src/belege/web/sw.js` (neu) | Helfer: eigener Vorrat je Stand der App, wartet auf „Aktualisieren“, verwirft ein unvollständiges Update |
| `src/belege/dienst.py` | Stand der App (Prüfsumme), Wege `/sw.js` und `/manifest.webmanifest` |
| `src/belege/web/index.html` | Kopfangaben für die installierte App, Verweis auf die Beschreibung, Karte `#neu` |
| `src/belege/web/app.js` | Helfer anmelden, Karte zeigen, „Später“, „Aktualisieren“ |
| `src/belege/web/app.css` | Karte `.neu`, Knöpfe `.btn` und `.btn.quiet` |
| `src/belege/texte_de.py` | vier neue Wortlaute |

Das sind sechs Dateien statt der üblichen fünf; die sechste ist der Textkatalog mit vier Zeilen. Der Schritt bleibt ungeteilt, weil der Helfer ohne die Karte neue Fassungen zurückhielte, ohne sie anzubieten.

Dazu ohne Logik der App: `werkzeuge/symbole.py` (erzeugt die Symbole aus `symbol.svg`) und die vier erzeugten Bilder `src/belege/web/symbol-192.png`, `symbol-512.png`, `symbol-maske-512.png`, `symbol-apple-180.png`.

Tests (zählen nicht zum Umfang): `tests/test_dienst.py`, `tests/test_oberflaeche.py`.

## Festlegungen

**Stand der App.** `dienst._stand_der_app()` bildet eine Prüfsumme (SHA-256, erste 16 Zeichen) über alle Dateien unter `src/belege/web/` (Pfad und Inhalt, sortiert) und den Textkatalog. `dienst.STAND_DER_APP` hält sie. Nur eine Änderung an der App selbst ergibt eine neue Fassung, nicht eine Änderung am Dienst oder an der Doku.

**Weg `/sw.js`.** Liefert `web/sw.js`, darin `'__KENNUNG__'` durch den Stand der App ersetzt (`dienst.helfer_quelltext()`, liest Datei und Stand bei jedem Abruf). Köpfe: `Content-Type: text/javascript; charset=utf-8`, `Cache-Control: no-cache`, `X-Content-Type-Options: nosniff`, `Content-Security-Policy: default-src 'self'`.

**Helfer `sw.js`**, Ablauf:
- Vorrat `buha-<Stand>`. Bevorratet werden: `/` (das Gerüst), `/app/app.js`, `/app/app.css`, `/app/symbol.svg`, `/app/symbol-192.png`, die vier Schriften, `/api/texte/de`. Jede Datei einzeln und am Browser-Cache vorbei geladen.
- Schlägt beim Laden einer neuen Fassung eine Datei fehl und läuft schon eine Fassung, wird der neue Vorrat gelöscht und die Installation scheitert; die laufende Fassung bleibt. Die erste Installation darf unvollständig sein.
- Beim Aktivieren räumt der Helfer fremde Vorräte mit Vorsatz `buha-` nur, wenn der eigene das Gerüst enthält, und übernimmt offene Seiten (`clients.claim`).
- Nachrichten: `{typ: 'uebernehmen'}` → `skipWaiting()`; `{typ: 'kennung'}` → antwortet mit dem Stand. Ohne „uebernehmen“ wartet eine neue Fassung.
- Abrufe: nur `GET` an die eigene Adresse. `/` (ohne Zusatz), `/app/…` und `/api/texte/…` kommen aus dem Vorrat, sonst aus dem Netz (und werden gemerkt). Alles andere, insbesondere `/api/aufgaben`, `/api/gesundheit`, `/sw.js` und `/manifest.webmanifest`, geht unverändert ins Netz.

**Beschreibung der installierbaren App**, Weg `/manifest.webmanifest`: `Content-Type: application/manifest+json`, `Cache-Control: no-cache`. Inhalt: `id "/"`, `scope "/"`, `start_url "/"`, `display "standalone"`, `lang "de"`, `name` und `short_name` aus dem Textkatalog (`app.name`), `background_color` und `theme_color` `#F2F3F5`, `icons`: `/app/symbol-192.png` (192x192, any), `/app/symbol-512.png` (512x512, any), `/app/symbol-maske-512.png` (512x512, maskable), alle `image/png`.

**Symbole.** `symbol-192.png` und `symbol-512.png` zeigen das Symbol aus #10 unverändert (durchsichtige Ecken). `symbol-maske-512.png` und `symbol-apple-180.png` sind randlos: Fläche in der Akzentfarbe `#27508C` bis zum Rand, das Zeichen auf 72 % bzw. 90 % verkleinert.

**Kopfangaben in `index.html`**: `theme-color` `#F2F3F5` (hell) und `#111318` (dunkel), `apple-mobile-web-app-title` mit dem Namen der App, `apple-mobile-web-app-capable` und `mobile-web-app-capable` `yes`, `apple-mobile-web-app-status-bar-style` `default`, `apple-touch-icon` `/app/symbol-apple-180.png`, `link rel="manifest"` auf `/manifest.webmanifest`. Der Name im Kopf ist die einzige zweite Fundstelle von „BuHa“ (iOS liest ihn vor dem Laden der Texte); ein Test hält ihn mit dem Katalog gleich. Der Fenstertitel bleibt wie in #10.

**Karte `#neu`** (Entwurf A): `<div class="neu" id="neu" role="status" hidden>` mit `#neuTitel` (fett), `#neuSatz` (Nebentextfarbe), darunter rechtsbündig `#neuSpaeter` (`.btn.quiet`: Grund `--col`, Schrift `--ink`) und `#neuLaden` (`.btn`: Grund `--accent`, Schrift `--on-accent`). Gestaltung `.neu`: fest am unteren Rand, mittig, Breite nach Inhalt (höchstens 26 rem und Fensterbreite minus 32 px), Fläche `--surface`, Ecken 16 px, Schatten, Abstand zum unteren Rand 20 px plus sicherer Bereich; Knöpfe mindestens 44 px hoch, Ecken 12 px. Die Karte schwebt über dem Inhalt und verschiebt ihn nicht.

**Verhalten in `app.js`**:
- Die App meldet den Helfer nach dem ersten Aufbau der Seite an (`register('/sw.js')`); ohne Unterstützung im Browser passiert nichts.
- Eine Fassung „wartet“, wenn `registration.waiting` gesetzt ist und die Seite schon von einem Helfer bedient wird (`controller`). Dann erscheint die Karte: sofort nach dem Anmelden und sobald eine neue Fassung fertig geladen ist (`updatefound`, Zustand `installed`).
- Nachsehen, ob es Neueres gibt: beim Zurückkehren in die App (`visibilitychange`, `pageshow`) und alle 30 Minuten, höchstens einmal je Minute, nur sichtbar, mit Netz und solange nichts wartet.
- „Aktualisieren“: Nachricht `uebernehmen` an die wartende Fassung; wechselt der Helfer, lädt die Seite genau einmal neu. Bleibt der Wechsel 4 Sekunden aus, lädt sie trotzdem neu. Ohne Tipp lädt die Seite nie von selbst neu, auch nicht beim ersten Besuch.
- „Später“: Die Karte verschwindet; die alte Fassung läuft weiter. Die Karte kommt wieder, sobald die Seite neu geladen wird oder man in die App zurückkehrt (`visibilitychange` auf sichtbar). Das Zurückkehren zählt, weil eine installierte App auf dem iPhone selten neu lädt und der Betreiber „bis die App das nächste Mal geöffnet oder neu geladen wird“ freigegeben hat.

Neue sichtbare Texte, wörtlich (alle aus `texte_de.py`):

| Schlüssel | Wortlaut |
|---|---|
| `neu.titel` | Neue Version verfügbar |
| `neu.satz` | BuHa lädt dabei einmal neu. |
| `neu.spaeter` | Später |
| `neu.laden` | Aktualisieren |

Der Name der installierten App ist „BuHa“ (`app.name`, schon vorhanden).

## Acceptance Criteria

- **AC-1:** `GET /manifest.webmanifest` antwortet mit Status 200, `application/manifest+json` und `no-cache`; der Inhalt nennt `id`, `scope` und `start_url` „/“, `display` „standalone“, `lang` „de“, `name` und `short_name` „BuHa“ aus dem Textkatalog, beide Farben `#F2F3F5` und die drei Symbole mit Größe, Art und Zweck wie festgelegt; `index.html` verweist darauf.
- **AC-2:** Die vier Symbolbilder liegen im Web-Ordner, werden unter `/app/…` ausgeliefert und haben genau 192, 512, 512 und 180 Pixel Kantenlänge; bei `symbol-maske-512.png` und `symbol-apple-180.png` ist der Eckpunkt deckend in der Akzentfarbe `#27508C`, bei den beiden anderen durchsichtig.
- **AC-3:** `index.html` trägt die festgelegten Kopfangaben (beide `theme-color`, die drei App-Angaben, `apple-touch-icon`); der Name in `apple-mobile-web-app-title` ist derselbe wie `app.name` im Katalog.
- **AC-4:** `GET /sw.js` antwortet mit Status 200 und den festgelegten Köpfen; der Text enthält den Stand der App und nicht mehr den Platzhalter. Der Stand ändert sich, wenn sich eine Datei im Web-Ordner oder ein Wortlaut im Katalog ändert, und bleibt sonst gleich.
- **AC-5:** Nach dem ersten Besuch startet die App ohne Netz: Ein erneutes Laden zeigt Kopfzeile mit „Aufgaben“ in der richtigen Schrift und Farbe und darunter „Keine Verbindung.“ mit „Erneut versuchen“; ist das Netz zurück, zeigt ein Tipp darauf „Alles erledigt“.
- **AC-6:** Die Aufgabenliste kommt nie aus dem Vorrat: Der Vorrat des Helfers enthält `/api/aufgaben` nach dem Benutzen der Seite nicht.
- **AC-7:** Beim ersten Besuch erscheint keine Karte, und die Seite lädt nicht von selbst neu.
- **AC-8:** Liegt bei geöffneter Seite eine neue Fassung bereit und sieht die App nach, erscheint die Karte mit „Neue Version verfügbar“, „BuHa lädt dabei einmal neu.“, „Später“ und „Aktualisieren“; bis zum Tipp läuft die alte Fassung weiter (alter Stand im laufenden Helfer, alte Dateien).
- **AC-9:** Ein Tipp auf „Aktualisieren“ lädt die Seite genau einmal neu; danach läuft die neue Fassung (neuer Stand, neue Dateien), und die Karte ist weg.
- **AC-10:** Ein Tipp auf „Später“ blendet die Karte aus, die alte Fassung läuft weiter; nach erneutem Laden der Seite und nach dem Zurückkehren in die App ist die Karte wieder da.
- **AC-11:** Lässt sich eine Datei der neuen Fassung nicht laden, bleibt die laufende Fassung vollständig in Betrieb und es erscheint keine Karte; ist die Datei beim nächsten Nachsehen ladbar, erscheint die Karte.
- **AC-12:** Die Karte sitzt am unteren Rand mittig über dem Inhalt (die Lage des leeren Zustands ändert sich durch sie nicht), hat Ecken von 16 px und die Fläche `--surface`; beide Knöpfe sind mindestens 44 px hoch; bei 390 px und 1280 px Breite rollt die Seite nicht seitwärts; hell und dunkel folgen den Farbwerten aus #10.
- **AC-13:** Die vier neuen Wortlaute stehen nur in `texte_de.py`; `index.html` bleibt ohne sichtbaren Text, und weder `app.js` noch `sw.js` enthält einen Wortlaut des Katalogs.
- **AC-14:** Die neuen Oberflächentests laufen in Chromium und WebKit und sind Teil des Testlaufs auf GitHub; alle bisherigen Tests bleiben grün.

## Was darf sich nicht ändern

- Startseite, Wortlaute, Farben, Köpfe und Wege aus #10 (`/`, `/app/…`, `/api/gesundheit`, `/api/texte/de`, `/api/aufgaben`).
- Die Seite lädt weiter nichts von fremden Servern und trägt keine `style=`-Attribute oder Skripte im HTML.
- Bestehende Befehle, Archiv und täglicher Lauf.

## Nicht in diesem Schritt

- Nicht verlangt: Versionsname im Hinweis, Änderungsnotizen („Mehr erfahren“), Knopf „Auf Neueres prüfen“ in den Einstellungen, Hinweis „Als App ablegen“, Mitteilungen.
- Inhalte ohne Netz (Belege, Aufgaben): Ohne Netz startet nur das Gerüst.
- Installieren von einem anderen Gerät aus: Der Dienst lauscht weiter nur auf `127.0.0.1`; die Adresse im Netz mit HTTPS kommt mit #14, nach der Anmeldung (#11). Auf dem iPhone lässt sich BuHa deshalb erst nach #14 ablegen.

## Nebenwirkungen

- Keine neuen Abhängigkeiten (`werkzeuge/symbole.py` nutzt das vorhandene Playwright der Testgruppe).
- Der Browser hält ab jetzt einen Vorrat der App-Dateien; eine neue Fassung kommt erst nach „Aktualisieren“ an oder wenn keine Seite der App mehr offen ist.

## Test Plan

- `tests/test_dienst.py` (ohne Browser): AC-1, AC-2 (Maße und Eckpunkt aus den PNG-Dateien gelesen), AC-3, AC-4 (Stand mit einer Kopie des Web-Ordners und geändertem Katalog nachgerechnet), AC-13; der Katalog-Test aus #10 wird um die vier Wortlaute erweitert.
- `tests/test_oberflaeche.py` (Playwright, Chromium und WebKit): Fixture `versionen` mit `ausliefern()` (Kopie des Web-Ordners mit Probe-Zeile in `app.css`, `dienst.WEB` und `dienst.STAND_DER_APP` umgesetzt), `helfer_bereit`, Stand des laufenden und des wartenden Helfers über die Nachricht `kennung`. AC-5 und AC-6 (ohne Netz über `context.set_offline`), AC-7 bis AC-10, AC-11 (eine Datei der neuen Fassung antwortet im Dienst mit Fehler), AC-12.
- AC-14: Lauf auf GitHub grün.
- Dazu den Dienst lokal starten und als Nutzer durchspielen: Seite öffnen, eine geänderte Fassung ausliefern, Karte abwarten, „Später“, zurückkehren, „Aktualisieren“; in Chrome prüfen, dass die Seite als installierbar erkannt wird. Helle Bilder bei 390 px (Karte sichtbar) ins Issue; dunkel prüft Claude selbst.

## Definition of Done

- Alle AC durch Tests belegt, Testlauf lokal und auf GitHub grün (Chromium und WebKit).
- Dienst lokal gestartet, Ablauf als Nutzer durchgespielt, helles Bild der Karte im Issue #27.
- `README.md` und `docs/architektur.md` nennen Helfer, Beschreibung der App und `werkzeuge/symbole.py`.
- Zusammengeführt, Issue #27 geschlossen, Epic #25 abgehakt.
