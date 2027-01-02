# Architektur

```
 EINGANG                 ARCHIV (unveränderbar)          VERARBEITUNG                     AUSGANG
┌──────────────┐        ┌─────────────────────┐        ┌───────────────────────┐        ┌────────────────────┐
│ Gmail        │──┐     │ GCS-Bucket mit      │        │ 1. Auslesen           │        │ EXTF_Buchungs-     │
│ (Label/Alias)│  │     │ Aufbewahrungssperre │        │    XML → direkt       │        │ stapel_2027Q1.csv  │
├──────────────┤  │     │ dokumente/<sha256>  │        │    PDF → KI           │        ├────────────────────┤
│ Finom        │  ├────▶│ meta/<sha256>.json  │───────▶│ 2. Prüfen (§14 UStG)  │───────▶│ Belege_2027Q1.zip  │
│ Rechnungen,  │  │     │ Frankfurt, 10 Jahre │        │ 3. Abgleich mit Bank  │        │ (XML-Schnittstelle)│
│ Kontoauszüge │  │     └─────────────────────┘        │ 4. Kontierung (Regeln)│        ├────────────────────┤
├──────────────┤  │                                    │ 5. Quartalsabschluss  │        │ USt-Übersicht      │
│ Upload/Scan  │──┘                                    └──────────┬────────────┘        └─────────┬──────────┘
└──────────────┘                                                  │                               ▼
 Finom-MCP (Transaktionen) ──────────────────────────────────────▶│                          Steuerberater
                                                       ┌──────────▼────────────┐            (Kanzlei-Rewe)
                                                       │ SQLite: Arbeitsstand  │
                                                       │ regeln.yaml (Git)     │
                                                       │ Beleg-MCP für Claude  │
                                                       └───────────────────────┘
```

## Web-App „BuHa“

`belege dienst [--port N]` startet einen kleinen aiohttp-Dienst (`src/belege/dienst.py`), der nur auf `127.0.0.1`
lauscht (Vorgabe-Port 8437). Er liefert die Web-App aus `src/belege/web/` (Seite, Skript, Gestaltung, Schriften,
ohne Bauschritt) und eine kleine Schnittstelle (`/api/gesundheit`, `/api/texte/de`, `/api/version`, `/api/aufgaben`). Alle sichtbaren
Wortlaute stehen in `src/belege/texte_de.py`. Die Abhängigkeit `aiohttp` gehört zur Gruppe `web`.

BuHa ist installierbar: `/manifest.webmanifest` beschreibt die App (Name, Farben, Symbole),
`/sw.js` ist der Helfer im Hintergrund (Service Worker). Der Dienst setzt darin den Stand der App ein, eine Prüfsumme
über `src/belege/web/` und den Textkatalog (`dienst.STAND_DER_APP`). Jeder Stand hat einen eigenen Vorrat `buha-<Stand>`
mit Gerüst, Skript, Gestaltung, Symbol, Schriften und Texten; so startet das Gerüst ohne Netz. `/api/aufgaben` geht nie
über den Vorrat. Eine neue Fassung wartet, bis man in der Karte „Neue Version verfügbar“ auf „Aktualisieren“ tippt; ein
unvollständig geladenes Update wird verworfen. Die Symbole `symbol-*.png` erzeugt `werkzeuge/symbole.py` aus `symbol.svg`.
Auf dem Handy zeigt `installieren.js` einmal je Gerät eine Karte, wie die App auf den Startbildschirm kommt; die Karte
„Neue Version“ hat Vorrang (#285, [ADR-0038](adr/0038-hilfe-zum-installieren.md)).

**Änderungsnotizen (#238):** Die Karte „Neue Version verfügbar“ nennt, was neu ist; nach dem Aktualisieren zeigt die App
einmal die Karte „Aktualisiert“ mit den Notizen seit dem zuletzt gesehenen Stand (Merker im Browser, erst nach der
Anmeldung). Die Notizen stehen im Textkatalog `src/belege/texte_de.py`: `notiz.<n>.satz` (ein Satz in einfacher Sprache)
und optional `notiz.<n>.punkt.<k>` (Stichpunkte), fortlaufend nummeriert. Bei jeder Änderung an `src/belege/web/` oder an den
App-Texten legt man die nächste Nummer an und hält sie in `tests/notizen_stand.json` fest; `tests/test_notizen.py` sagt,
was fehlt. Notizen enthalten nie echte Belegdaten. Das Versionswort kommt aus #236 (`/api/version`).

**Spur vom Gerät (#286, PWA-25):** `src/belege/web/spur.js` schreibt auf dem Gerät eine Spur in `localStorage`
(höchstens 3000 Zeilen und 7 Tage): Fehler, nicht abgefangene Promise-Fehler, Hänger offener Anfragen (nach 5, 30 und
120 s), blockierte Seite (Wachhund), Start, sichtbar/verborgen, online/offline und Anfragen (Pfad ohne Kennungen, Dauer,
Ergebnis). Keine Belegdaten in den Zeilen. Nach einem gelungenen Abruf sendet die App neue Zeilen, höchstens einmal je
Minute, an `POST /api/geraetelog` `{"geraet", "zeilen": [{"s", "t", "k", "d"}]}` (nur mit Anmeldung und Herkunftsprüfung;
Körper außerhalb fester Grenzen: 400 `{"fehler": "geraetelog"}`, nichts gespeichert; Grenzen in `src/belege/geraetelog.py`).
Der Dienst legt die Zeilen in `anmeldung.sqlite`, Tabelle `geraetelog` (je Gerät und Nummer einmal), und löscht, was älter
als 60 Tage ist. Nachlesen auf dem Server direkt per `sqlite3` ([docs/betrieb.md](betrieb.md)). Spec:
[docs/specs/fast/geraete-fehler-melden.md](specs/fast/geraete-fehler-melden.md).

**Tastaturbedienung (#57):** Am Desktop lassen sich Belege und offene Anhänge ohne Maus bedienen (Steuerung in `app.js`,
Dialog und Tastenzeichen in `index.html` und `app.css`, Wortlaute im Textkatalog). Pfeil runter/hoch oder J/K wählen den
nächsten/vorherigen Eintrag, Pos1/Ende den ersten/letzten, Enter oder O öffnen Original bzw. Anhang, `/` springt ins
Suchfeld (Esc zurück zur Liste), W lässt einen Anhang weg, Z macht das rückgängig, A fragt erst „Wirklich archivieren?“ und
archiviert erst nach Enter oder Klick (Archiv bleibt unveränderbar, ADR-0008). `?` oder „Tastenkürzel“ im Konto-Menü (ADR-0055)
öffnet die Übersicht mit dem Schalter „Buchstaben-Kürzel ausschalten“ (im Browser gespeichert; Pfeile, Pos1/Ende, Enter,
Esc und `?` wirken weiter). In Eingabefeldern, mit Strg/Cmd/Alt und bei offenem Dialog lösen Kürzel nichts aus. Tastenzeichen
an den Knöpfen und der Listenhinweis erscheinen nur ab 900 px Breite. Spec: [docs/specs/fast/tastaturbedienung.md](specs/fast/tastaturbedienung.md).

### Anmeldung per Code (#11)

Ohne Anmeldung gibt der Dienst keine Daten heraus (`src/belege/anmeldung.py`). Eine
Middleware in `dienst.py` prüft jede Anfrage: zuerst die Herkunft (jede Methode außer `GET`, `HEAD`, `OPTIONS` braucht
`Origin` genau gleich `BUHA_BASIS`, sonst 403 `{"fehler": "herkunft"}`), dann die Sperre. Frei sind nur Handler mit
der Markierung `@frei`: `/`, `/app/…`, `/sw.js`, `/manifest.webmanifest`, `/api/gesundheit`, `/api/texte/de`, `/api/version` und
`/api/anmeldung/code|pruefen|abmelden`. (`POST /api/geraetelog` ist nicht frei.) Alles andere (auch jede neue Route ohne Markierung und jeder unbekannte Pfad)
antwortet ohne gültige Sitzung mit 401 `{"fehler": "anmeldung"}`; diese Antworten und die der Anmelde-Routen tragen
`Cache-Control: no-store`.

- `POST /api/anmeldung/code` `{"adresse"}`: Nur die hinterlegte Adresse (`BUHA_ADRESSE`, Vergleich ohne Groß- und
  Kleinschreibung) bekommt einen sechsstelligen Code per Mail (im Hintergrund, 10 Minuten gültig). Die
  Antwort ist für jede Adresse gleich 200 `{"ok": true}`. Grenzen: je Adresse 3 in 15 Minuten und 10 in 24 Stunden, je
  Anfragendem 10 in einer Stunde, sonst 429. „Anfragender“ ist die Adresse der Verbindung; kommt sie von 127.0.0.1 oder
  ::1 (nginx) und trägt genau einen gültigen `X-Real-IP` ohne Zonenkennung, gilt dieser (`dienst.anfragender`, Betrieb:
  [docs/betrieb.md](betrieb.md)).
- `POST /api/anmeldung/pruefen` `{"adresse", "code"}`: höchstens 5 Fehlversuche; Erfolg legt eine Sitzung an und setzt
  das Cookie, danach 60 Sekunden Nachfrist für doppeltes Absenden. Jeder Fehlschlag antwortet gleich mit 401.
- `POST /api/anmeldung/abmelden`: löscht die Sitzung dieses Geräts und das Cookie.

Sitzungen gelten 365 Tage und verlängern sich bei Nutzung (höchstens einmal in 24 Stunden). Das Cookie heißt bei
`https://` `__Host-buha` (mit `Secure`), bei `http://127.0.0.1` oder `http://localhost` `buha`; immer `HttpOnly`,
`SameSite=Lax`, `Path=/`. Die Form folgt allein aus `BUHA_BASIS`.

Datenbank: `<BUHA_DATEN>/anmeldung.sqlite` (SQLite mit WAL, Ordner 700, Datei 600) mit den Tabellen `code` (je Adresse
höchstens ein Code), `versand` (Zähler für die Grenzen; Adressen nur als SHA-256) und `sitzung`. Code und Token stehen
nur als SHA-256 darin und nie im Protokoll. Die Einstellungen kommen aus der Umgebung (`BUHA_*`, siehe README);
`dienst.app_bauen(einstellungen, jetzt)` liest die Umgebung nie selbst, `dienst.starten(port)` schon.

**Mail mit dem Code (#32):** `multipart/alternative` mit zwei Fassungen, zuerst `text/plain` (Wortlaut wie in #11),
dann `text/html` aus `anmeldung.mail_html(code)` (Code groß im Kasten, nur `style`-Attribute, kein Link, kein Bild,
kein Skript; Texte aus dem Katalog mit `html.escape`). Mit `BUHA_MAIL_DATEI` trägt die JSON-Zeile zusätzlich `html`.

**Anmeldeseite in der Web-App (#32):** `index.html` enthält neben der Liste die Ansicht „Anmeldung“ mit zwei Formularen
(Schritt 1 Adresse, Schritt 2 Code) und einer Meldungszeile; `app.js` schaltet mit `hidden` um. `holen()` wirft bei 401
`NichtAngemeldet` (dann zeigt die App die Anmeldung), bei jedem anderen Fehler und ohne Netz einen gewöhnlichen Fehler
(Fehlerzeile beim Laden der Ansichten seit #281 „Kein Netz …“ bzw. „BuHa ist gerade gestört …“, auch beim Start aus dem Vorrat). `senden(pfad, körper)` schickt die drei Anmelde-Aufrufe
als `POST` mit JSON und gibt den Status zurück (200 weiter, 401 Fehler „Code“, 429 „zu viele“, sonst und bei Netzfehler
„Keine Verbindung.“). Abmelden steht seit #266 im Konto-Menü (Knopf „Konto“ oben rechts, siehe unten).

**Konto-Menü (#266):** Der Knopf „Konto“ in der Kopfzeile öffnet ein Menü (`aria-haspopup="menu"`, Pfeiltasten, Esc) mit dem
Versionswort (#236, fehlt, wenn keins bekannt ist), „Claude“, „Als App installieren“ (seit #316), „Was ist neu“ (Dialog mit allen Notizen, neueste zuerst, die höchste
trägt „Diese Version“) und „Abmelden“ (dieselbe Abmeldung wie zuvor). „Als App installieren“ ist in der installierten App
verborgen; der Tipp zeigt die Installier-Karte (`installieren.js`) unten, auch wenn sie schon weggetippt wurde und auch am
Rechner (dort mit einem zum Browser passenden Satz). Die einmalige automatische Karte (#285, ADR-0038) bleibt unverändert.
Das Versionswort steht nicht mehr im
Tastenkürzel-Blatt. Markup in `index.html`, Steuerung in `app.js`, Wortlaute im Textkatalog.

**Auf Neueres prüfen (#237, Kopie von Paula #25, ADR-0033):** Ist der Helfer angemeldet, steht im Konto-Menü direkt unter
dem Versionskopf der Block `#versionBlock` mit Statuszeile und dem ersten Menüpunkt „Auf Neueres prüfen“. Der Tipp schließt
das Menü nicht; `helferPruefen()` ruft `reg.update()` und, wenn danach nichts lädt oder wartet, genau ein zweites Mal
(der Browser kann den Tipp mit einer laufenden Prüfung zusammenlegen). Lädt eine Fassung, wartet die App bis 90 s darauf.
Rückmeldungen: „Prüfe …“, „Neue Version wird geladen …“, „Aktuell: Es gibt keine neuere Version.“, „Ohne Netz nicht prüfbar.“,
„Gerade nicht prüfbar. Bitte später noch einmal.“ (bei Fehler, verworfenem oder zu langsamem Laden, nie „Aktuell“). Wartet
eine Fassung, auch nach „Später“ auf der Karte, heißt der Menüpunkt „Aktualisieren“ und wechselt über `uebernehmen()`
sofort. `versionBlock()` leitet den Zustand ab und schreibt den Text auch in die versteckte Ansage `#versionAnsage`
außerhalb des Menüs (axe erlaubt im Menü keine Live-Region). Ist dabei ungespeicherter Text offen
(#241), meldet die Prüfung trotzdem die wartende Fassung (#326): Statuszeile „Neue Version verfügbar – erst speichern,
dann aktualisieren“, „Aktualisieren“ hervorgehoben, aber gesperrt (`aria-disabled`); die Karte unten und das Neuladen
warten weiter. Nach Speichern oder Leeren ist der Menüpunkt wie bisher frei.

**Zeitgrenze für Anfragen (#239, Muster von Kotoba #72, ADR-0033):** Jeder Abruf der Web-App läuft über `anfrage()` in `app.js`
mit `AbortController`; die Grenze gilt auch für das Lesen des Antworttexts (eine Antwort, die beginnt und stockt, hängt sonst
ohne Ende). Ein Abbruch zählt als Netzfehler („Keine Verbindung.“ mit „Erneut versuchen“ bzw. „Nochmal“). Kurz, 10 s: Listen,
Entscheidungen, Suche, Prüfen, Anmeldung. Lang, 120 s: Beleg hochladen (bis 20 MB über Mobilfunk) und Übergabe erzeugen (der
Dienst packt das Quartal erst). Downloads sind Links, kein Abruf der App. Der Service Worker (`sw.js`) hat keine Grenze: sein
Netzabruf betrifft nur Gerüst und Texte, die erst nach dem Vorrat kommen.

**Verbindung kommt von selbst zurück (#240, Muster von Kotoba `outbox.js`, ADR-0033):** Scheitert das Laden einer Liste
(Aufgaben, Belege, Übergabe), fragt die Seite nach 30 s noch einmal, solange sie sichtbar
ist, und sofort bei `online` oder beim Zurückkehren in die App (`visibilitychange`; unter iOS oft das einzige Zeichen). Gelingt
es, verschwindet die Fehlerzeile und die Liste steht da, ohne Neuladen. Seit #281 trennt die Fehlerzeile die Fälle (`ladeSatz()`
in `app.js`): ohne Antwort des Dienstes (kein Status: Abbruch, Zeitgrenze, kein Netz) steht „Kein Netz. BuHa versucht es von selbst
wieder.“ (`fehler.netz`), bei einer Antwort mit Fehler ohne bekanntes Fehlerwort (etwa 502 mit HTML, 503 ohne Wort, 503 `datenbank`)
„BuHa ist gerade gestört, an deinem Netz liegt es nicht. …“ (`fehler.dienst`); beide fragen von selbst wieder nach. Ein bekanntes
Fehlerwort (503 `archiv`, `merkliste`) zeigt seinen eigenen Satz und wird nicht wiederholt, es bleibt bei „Erneut versuchen“. Die
Zeile verschwindet erst mit einer echten Antwort. Steht die Fehlerzeile nicht mehr, weil inzwischen etwas geladen ist, lädt nichts neu.

**Frische Daten bei Rückkehr (#280, PWA-05):** Beim Zurückkehren in die App (`visibilitychange` sichtbar, `focus`, `online`)
fragt die Seite still nach, ob sich die gezeigte Ansicht geändert hat, und zeichnet nur dann neu. `/api/aufgaben`, `/api/belege`
und `/api/uebergabe` liefern dazu das Feld `stand` (erste 16 Hex-Zeichen von SHA-256 über das sortierte JSON ohne `stand`);
auf `?seit=<stand>` mit gleichem Stand antwortet der Dienst mit 304 ohne Inhalt und `Cache-Control: no-store`. Auswahl,
offene Detailansicht, gewähltes Quartal und Suchtext bleiben. Die Seite fragt nicht, solange die Anmeldung oder die Fehlerzeile
zu sehen ist, ein Feld den Fokus hat (auch die Suche), Text im Hinweisfeld steht, eine Anfrage läuft oder die Prüfansicht offen
ist; sie holt es bei der nächsten Rückkehr nach. Der Zähler `ladung` verwirft Antworten, nach denen schon neu geladen wurde.

Zwischenspeicher: `localStorage`-Schlüssel `buha-anmeldung` mit genau `{adresse, bis}` (`bis` = Anfordern + 10 Minuten,
Gerätuhr), nie Code oder Token. Steht beim Start oder beim Wechsel in die Anmeldung ein gültiger Eintrag da, zeigt die App
Schritt 2 (übersteht Neuladen und das Beenden der App im Hintergrund am iPhone); abgelaufen oder unlesbar wird er
gelöscht. Beim Anfordern schreibt die App den Eintrag vor dem Aufruf und stellt bei einer anderen Antwort als 200 den
vorigen Stand wieder her (so steht er, bevor die Mail ankommt, und wird bei 429 oder Netzfehler nicht verlängert).
Gelöscht wird er nach der Anmeldung, beim Laden der Liste, bei „Andere Adresse“ und beim Abmelden. Ohne nutzbares
`localStorage` läuft die App ohne Zwischenspeicher.

### Offene Anhänge entscheiden (#13)

Die Ansicht „Aufgaben“ zeigt die offenen und die weggelassenen Anhänge aus der Merkliste (`vorlage.py`, `daten/zustand.json`)
und entscheidet sie mit denselben Funktionen wie der Notweg `belege entscheiden`. Am Desktop zeigt die Seite die
Bereiche als Reiter statt als eine lange Seite, und jeder Bereich hat eine eigene Rollfläche, damit auch die letzte
Zeile erreichbar ist (#202; nur Oberfläche in `src/belege/web/`, keine Änderung an der Schnittstelle):

- `GET /api/aufgaben/<sha256>/datei`: der offene Anhang unverändert aus dem Postfach (Gmail oder Firmenpostfach, nur lesend), ohne etwas zu
  archivieren oder zu ändern. Antworten: 404 unbekannt, 410 Mail nicht mehr im Postfach, 503 Postfach nicht erreichbar
  (auch: Firmenpostfach nicht eingerichtet). Anhänge aus dem Firmenpostfach tragen in der Merkliste eine `imap:`-Kennung
  als `mail_id`; `vorlage.py` wählt danach die Quelle (#260).
- `POST /api/aufgaben/<sha256>/archivieren`: Anhang aus dem Postfach (Gmail oder Firmenpostfach) holen und ins Archiv legen (nur ergänzen), danach aus der
  Merkliste streichen. `…/weglassen`: nie archivieren, nie wieder vorlegen. `…/zurueck`: macht ein Weglassen rückgängig
  (nur bei Stand „weggelassen“, solange die Mail noch im Postfach liegt). Nach einem Archivieren gibt es kein Rückgängig.
- **Zwei Sperren (#503, [ADR-0053](adr/0053-schreibsperre-und-laufsperre.md)):** `daten/lauf.lock` heißt „ein Lauf zugleich“:
  Die Skripte des täglichen Laufs und des häufigen Abrufs (#504) halten sie durchgehend und geben das mit `BELEGE_SPERRE_GEHALTEN=1` an `belege` weiter (#52);
  sonst nehmen sie die schreibenden Befehle selbst (belegt: Abbruch mit Rückgabewert 3). `daten/schreiben.lock`
  (`kern.schreibsperre`) schützt das Schreiben selbst: BuHa hält sie um jede Änderung, der Lauf nur um jedes Ablegen, das
  Zusammenführen von `zustand.json` und das Zuordnen; `entscheiden`, `ordner`, `datei` und `index` halten beide ganz.
  Reihenfolge immer `lauf.lock`, `schreiben.lock`, Datenbank-Transaktion.
- BuHa liest `zustand.json` in der Schreibsperre frisch, prüft und speichert. Schreibt gerade der Lauf, wartet der Dienst bis
  zu 15 Sekunden, erst dann antwortet er mit 409 `{"fehler": "lauf"}` und ändert nichts; die App meldet das und lässt die
  Ansicht stehen. Archiv-Fehler: 503 `archiv`.
- Der Lauf rechnet auf einem Schnappschuss von `zustand.json` und führt am Ende zusammen (`kern.fuehre_zusammen`): Nur was er
  selbst geändert hat, kommt in den frischen Stand, Merkliste und Nachsuche je Eintrag; hat BuHa denselben Eintrag inzwischen
  geändert, gilt BuHa. Vor jedem Ablegen prüft er frisch, ob der Anhang inzwischen weggelassen ist.
- Mit `BUHA_NUR_LESEN=1` (Abnahme-Instanz, #62) antworten diese drei POSTs sofort mit 403 `{"fehler": "nur-lesen"}`, noch
  vor Sperre, Postfach und Archiv; alles Lesende bleibt. Siehe [betrieb.md](betrieb.md#abnahme-instanz).
- Alle Routen setzen die Anmeldung voraus (kein `@frei`); POSTs prüfen zusätzlich die Herkunft (siehe oben). Die Wortlaute
  stehen in `texte_de.py`, die Ansicht in `index.html`, `app.js` und `app.css`.
- **Zeile „Zahlung im Konto“ (#219):** In den Angaben eines offenen Anhangs steht direkt unter „Warum offen“, ob das Konto
  eine passende Zahlung kennt. `GET /api/aufgaben` trägt dafür je Eintrag in `stapel` das Feld `konto`, wenn
  `[zuordnung] ab` gesetzt und `bewegungen.sqlite` lesbar ist: `{"bis": "JJJJ-MM-TT"}` (Anhang jünger als die Zahlungen,
  „Noch nicht prüfbar“), `{"belegt": "<Dateiname>"}` (eine schon zugeordnete Zahlung passt und ihr Beleg ist dasselbe
  Dokument, „Schon belegt“, `zuordnung.lies_belegte_zahlungen`, nur lesend) oder `{}` („Keine passende“). Passt eine offene
  Zahlung, entscheidet die Oberfläche das aus `zahlungen`, wie beim Kasten „Gehört zu einer Zahlung?“ (#171); der Kasten
  bleibt unverändert, keine Knöpfe ändern sich. Wortlaute `anhang.konto…` in `texte_de.py`. Spec:
  [docs/specs/fast/zahlung-braucht-beleg.md](specs/fast/zahlung-braucht-beleg.md).

**Relevanzprüfung unklarer Anhänge (#163, ADR-0023).** Die Erkennungsregeln bleiben die erste Stufe; nur ihre
UNKLAR-Fälle legt `relevanz.py` Claude vor (`claude -p --output-format json --allowedTools Read`, Abo, Wegwerf-Ordner,
Zeitgrenze). Antwort: `sicher_irrelevant` oder `moeglich` mit Begründung; alles andere, auch jeder Fehler, zählt als
`moeglich`. `sicher_irrelevant` setzt in der Merkliste `stand=weglassen`, `automatisch`, `modell_grund`,
`relevanz_geprueft`; die Ansicht zeigt „Automatisch weggelassen: …“, Zurückholen macht den Eintrag wieder offen (Marke
bleibt, kein zweites Mal Modell). Aufruf aus `belege gmail` (neue Funde) und `belege relevanz` (Nachbeurteilung
offener Einträge; `--messen` nur Zählungen). Schalter `[relevanz] aktiv`. Protokoll und Ausgabe nennen nie Absender,
Dateinamen oder Inhalte.

**Belegrecherche durch Claude (#173, ADR-0029).** `recherche.py` sucht für offene Ausgaben ohne Beleg Kandidaten-Mails
in Gmail (nur lesend; Zeitfenster um den Zahltag, Zahlungen jünger als `tage_nachlauf` Tage noch nicht) und legt sie
Claude vor (`claude -p`, Abo, nur `Read`, Wegwerf-Ordner, Zeitgrenze). Sicherheit = Minimum aus Einschätzung des
Modells und Deckel der festen Prüfungen (Betrag, Aussteller, Rechnungsnummer, Tagesabstand); das Modell kann nur senken.
Ohne Kandidaten kein Modellaufruf, Zeile „nicht gefunden“ mit nächstem Schritt. Funde und „nicht gefunden“ stehen nur
in der Tabelle `recherche` (Vorschläge); Zuordnung und Archiv bleiben unverändert, jeder Fehler ergibt keine Zeile
und der nächste Lauf fragt erneut. Stufen erst mit `schwelle_sicher`/`schwelle_mittel` nach der Messung (#175).
Aufruf: `belege recherche [--ohne-browser]`; Schalter `[recherche] aktiv`, standardmäßig aus. Protokoll und Ausgabe
nennen nie Absender, Betreff oder Inhalte.

Auch der Rest des DATEV-Bestands (`[erkennung] bestand`, nur lesend; Dateien, die schon zugeordnet, gedeckt oder im Archiv sind,
fallen weg) liefert Kandidaten (höchstens 4 je Zahlung, nur bei Treffer in Betrag, Rechnungsnummer oder Aussteller). Ein
Fund ist nur ein Vorschlag „Beleg liegt bei DATEV“ (Quelle `datev`); nichts kommt ins Archiv (#176, ADR-0030).

### Buchungen prüfen (#22)

Unter „Aufgaben“ steht die Gruppe der unsicheren Buchungsvorschläge aus `daten/buchungen.sqlite` (#96, nur über
`buchungen.py` gelesen). Ein Klick öffnet die Prüfansicht: links der Beleg (PDF eingebettet, Bild als Bild, E-Rechnung
ohne PDF als Tabelle; Zoom mit Minus, Plus und „Ganze Breite“; „In neuem Fenster öffnen“), vom Archiv über
`GET /api/belege/<sha256>/datei`, liefert es nicht, steht ein Satz statt der Vorschau. Rechts stehen Betrag, Lieferant,
Datum, Sicherheitsstufe mit Grund, der Vorschlag (Lieferant, Konto, Steuer) und der Knopf „Stimmt so“; Vor- und
Zurück-Pfeile wechseln den Beleg. Bei Steuer `mehrere` bestätigt „Stimmt so“ nur Lieferant und Konto; der Beleg wird
automatisch aufgeteilt (#98), wenn die Teile sicher erkannt sind, sonst bleibt er offen.

- `GET /api/aufgaben` liefert zusätzlich `buchungen` (offene unsichere Vorschläge) und `auswahl`
  (`lieferanten`, `konten`, `steuer`) nur bei geladener Konfiguration; fehlt `buchungen.sqlite`, wird sie nicht
  angelegt, ist sie unlesbar, bleibt die Liste leer (Anhänge und Zahlungen bleiben davon unberührt).
- `GET /api/aufgaben` liefert außerdem `gebucht` (#101): sichere und wahrscheinliche Vorschläge, die der tägliche Lauf
  ohne Prüfung bucht (`Speicher.offene(*stufen)` nimmt mehrere Stufen). Die Aufgabenliste zeigt sie als Gruppe „Ohne
  Prüfung gebucht“ unter „Buchungen zum Prüfen“, je Zeile mit Stufe in Worten, drei Punkten und Grund, dazu „Alle {n}
  ansehen“; ein Klick öffnet dieselbe Prüfansicht, eine Änderung wird zur Regel. Die Gruppe zählt nicht an „Aufgaben“.
  Ohne `buchungen.sqlite` ist `gebucht` leer. Spec: [docs/specs/fast/ohne-pruefung-gebucht.md](specs/fast/ohne-pruefung-gebucht.md).
- `POST /api/buchungen/<sha256>/entscheiden` `{"lieferant", "konto", "steuer"}`: speichert über
  `buchungen.entscheide` (Lieferant und Konto als ganze Zahlen, Steuer als Text) und antwortet 200 `{"regel": …}`. Weicht
  die Entscheidung vom Vorschlag ab, entsteht eine Regel für den Lieferanten, die für alle seine Belege gilt (nach dem
  nächsten `belege kontieren`). Antworten: 400 `werte` (fehlerhaft oder außerhalb der Auswahl), 404 unbekannt, 409
  `entschieden` (schon entschieden) oder `lauf` (Datenbank belegt), 503 `datenbank`; bei jedem Fehler wird nichts
  gespeichert. Mit `BUHA_NUR_LESEN=1` sofort 403 `nur-lesen`. Anmeldung und Herkunftsprüfung wie bei den anderen Routen.
- Neuer Lieferant (#374, [ADR-0043](adr/0043-neuer-lieferant-beim-pruefen.md)): `{"neuer_lieferant": Name, "konto", "steuer"}` statt
  `lieferant` legt ihn mit der Entscheidung an (Tabelle `lieferant_neu`, nächste freie Nummer 70000–79999); die Antwort nennt
  ihn als `lieferant` `{nummer, name}`. Gibt es den Namen schon (`kontierung.namensschluessel`): 409 `lieferant` mit dem
  bestehenden, nichts gespeichert. `buchungen` und `gebucht` tragen dafür `aussteller` vom Beleg als Vorbelegung.
- Wortlaute unter `pruefen.…` und `zoom.…` in `texte_de.py`, Ansicht in `index.html`, `app.js` und `app.css`.
  Spec: [docs/specs/fast/buchungen-pruefen.md](specs/fast/buchungen-pruefen.md).
- Aufteilen auf mehrere Gegenkonten (#8): Bei einem Beleg mit genau einem Steuersatz, bekanntem Betrag und Vorschlagskonto steht unter dem
  Konto der Link „Auf mehrere Konten aufteilen“. Er öffnet den Kasten „Konto aufteilen“ (mindestens zwei Zeilen mit Konto und Betrag, live
  Zusammen und Restbetrag); „Stimmt so“ wird erst bei Restbetrag 0,00 €, je Zeile Konto und Betrag und ohne doppeltes Konto aktiv und
  sendet `teile` (`{gegenkonto, betrag}` in Cent) an `…/entscheiden`; es entsteht keine Regel. Nur Oberfläche, der Dienst blieb unverändert.
  Spec: [docs/specs/fast/gegenkonto-aufteilen-oberflaeche.md](specs/fast/gegenkonto-aufteilen-oberflaeche.md).

### Hinweistext beim Prüfen (#15, Auslieferung 1)

Ein kurzer Hinweis des Betreibers („Software“) wird nach festen Regeln zu Konto und Steuerschlüssel gedeutet, ohne Sprachmodell
([ADR-0016](adr/0016-hinweistext-beim-pruefen.md)). `src/belege/hinweis.py` liest nur: Wörter ab 3 Buchstaben (klein, Umlaute
gefaltet, Füllwörter entfallen); zuerst gilt das jüngste Gegenkonto eines früheren Hinweises mit denselben Wörtern, sonst das Konto,
dessen Bezeichnung allein die meisten Wörter trifft (bei Gleichstand keine Deutung, `mehrdeutig`); der Schlüssel ist der häufigste
frühere dieses Kontos. `buchungen.py` speichert den Hinweis (höchstens 80 Zeichen) in der Spalte `entscheidung.hinweis` (nachgerüstet
wie `teile`); `Speicher.deute(sha256, text)` deutet gegen die Daten des Speichers.

- `POST /api/buchungen/<sha256>/hinweis` `{"text"}` deutet und speichert nichts: 200 `{konto, steuer, quelle, mehrdeutig}`, 404
  unbekannter Beleg, 400 `werte` bei leerem, zu langem oder nicht-String-Text. `…/entscheiden` nimmt optional `hinweis` (ungültig: 400 `werte`).
- Der Hinweis wirkt über die Entscheidung: der nächste Beleg desselben Ausstellers kommt mit dem gewählten Konto (`bekannte_aussteller`).
- Die Prüfansicht zeigt noch kein Feld (Auslieferung 2). Messung: `werkzeuge/hinweis_messen.py KONTOBLATT.csv` (nur Zahlen).
  Spec: [docs/specs/fast/hinweistext-beim-pruefen.md](specs/fast/hinweistext-beim-pruefen.md).

**Gespräch mit Claude beim Prüfen (#459, [ADR-0048](adr/0048-gespraech-beim-pruefen.md)):** `src/belege/buchung_gespraech.py`
erkennt das kurze Ja (feste Liste, ganze Nachricht), baut die Eingabe (Buchung, Belegtext, frühere Entscheidungen desselben
Lieferanten, Auswahl, Verlauf) und prüft die Antwort (`{antwort, vorschlag|null}` oder `{aktion: "buchen"}`, Vorschlag nur aus
`auswahl()`). Aufruf wie bei den Hinweisen über `hinweis_claude.frage` (ohne Werkzeug, Schalter `[hinweis] claude`).
Dazu (#471, [ADR-0050](adr/0050-buchungen-des-steuerbueros-im-gespraech.md)) die Buchungen des Steuerbüros aus
`[kontierung] kontoblatt` über `src/belege/steuerbuero.py`: alle desselben Lieferanten und eine Übersicht je Konto (Name,
Schlüssel mit Zahl, Beispiele), zum Hinweis des Betreibers passende Konten vorn, begrenzt auf 3000 + 9000 Zeichen.

- `GET /api/buchungen/<sha256>/claude`: 200 `{verlauf: [{rolle, text, vorschlag, zeitpunkt}]}`, 404 unbekannt.
- `POST …/claude` `{"text"}` (1 bis 500 Zeichen) oder `{"buchen": true}` (Knopf „So buchen“): 200 `{verlauf, gebucht[, regel]}`.
  Kurzes Ja oder Knopf auf einen gespeicherten Vorschlag bucht ohne Claude über `Speicher.entscheide`; sonst fragt Claude, die
  Absicht „buchen“ bucht ebenso den gespeicherten Vorschlag. 409 `entschieden`, `kein-beleg`, `kein-vorschlag`, `laeuft`; 503
  `aus` (Claude abgeschaltet, nichts gespeichert); 403 Abnahme-Instanz; 400 `werte`. Fehler von Claude stehen als Eintrag
  `fehler` (nur die Art) im Verlauf. Mehrere Steuersätze (#479): Der Vorschlag
  trägt statt `steuer` die Teile (`teile: [{schluessel, betrag, steuer, text}]`, `waehrung`) und bucht wie die
  Steuer-Aufteilung von Hand, auch bei nur einem erkannten Satz (#480). Jeder Schritt trägt
  `aufteilung` (#483): Ist sie offen, bucht nur ein Vorschlag mit mindestens zwei Teilen (sonst 409 bzw. Eintrag `mehrere`);
  dazu `ansicht` (#485): was „Stimmt so“ buchen würde; weicht es vom Vorschlag ab, 409 bzw. Eintrag `geaendert`;
  fehlt die Angabe, bucht nichts, und eine nicht gespeicherte Zeile nennt den Grund. Vorschläge mit Teilen
  liefert GET nur mit `?teile=1` (alte Seiten können sie nicht zeichnen).

### Konnektor für die Claude-App (#15)

`POST /mcp` ist der Konnektor für die Claude-App (MCP über HTTP, `src/belege/konnektor.py`):
je Anfrage eine JSON-RPC-Nachricht, das Protokoll von Hand ohne Bibliothek. `initialize` (Protokollversionen 2025-11-25,
2025-06-18, 2025-03-26, 2024-11-05; sonst die erste) liefert den Anweisungstext für Claude, dazu `ping`, `tools/list` und
`tools/call`. Mitteilungen ohne `id` bekommen 202 ohne Inhalt; kein JSON ergibt 400 mit `-32700`, eine Nachricht, die
kein Objekt ist (auch ein Stapel), `-32600`, eine unbekannte Methode `-32601`, ein unbekanntes Werkzeug `-32602`.

Drei Werkzeuge, alle nur lesend (`readOnlyHint`), Wortlaute unter `konnektor.…` in `texte_de.KONNEKTOR` (nicht Teil von
`/api/texte/de`): `offene_anhaenge` (Merkliste wie `/api/aufgaben`), `belege_monat` (`monat` als JJJJ-MM; Monat des
Eingangs, sonst der Archivierung, wie in der Web-App) und `beleg_lesen` (`kennung`, mindestens 6 Zeichen der Prüfsumme,
mit Verweis `<BUHA_BASIS>/api/belege/<sha256>/datei`). Sie lesen nur den lokalen Index und `zustand.json` (in
`asyncio.to_thread`), öffnen das Archiv nicht und schreiben nichts; Zeiten in Europe/Berlin, keine Inhalte der Dateien.
Fachliche Fehler (falsche Angaben, ohne `config.toml`) kommen als Text mit `isError: true`.

Dazu das Lesewerkzeug `weggelassene_anhaenge` (wie `offene_anhaenge`, nur Stand „weglassen“, ohne Grund) und drei
Schreibwerkzeuge (#17, ADR-0010; `readOnlyHint`/`idempotentHint` false, `destructiveHint` false): `anhang_archivieren`,
`anhang_weglassen` (`kennung`, mindestens 6 Zeichen der Prüfsumme eines offenen Anhangs der Merkliste, eindeutig) und
`anhang_zurueckholen` (Kennung eines weggelassenen Anhangs, eindeutig). Sie gehen
denselben Weg wie `POST /api/aufgaben/{sha}/archivieren|weglassen|zurueck` (`dienst._aendern`: Sperre, Merkliste frisch lesen,
Stand prüfen, ändern, speichern) und melden dessen Fehler mit denselben Sätzen wie die Web-App. In der Abnahme-Instanz
(`BUHA_NUR_LESEN=1`) lehnen sie ab, bevor sie Merkliste, Sperre, Postfach oder Archiv berühren. Ein Löschwerkzeug gibt es
nicht.

Buchungen prüfen im Gespräch (#97): `offene_buchungen` (lesend, Stand wie die Prüfansicht, `Zugang.buchungen`),
`buchungsauswahl` (lesend, Lieferanten, Konten und Steuerschlüssel zur Auswahl, optional `suche`) und
`buchung_entscheiden` (schreibend, `kennung` einer offenen Buchung, eindeutig, dazu die Werte wie bei „Ändern“; ohne
Änderung wie „Stimmt so“). Es geht über `Zugang.buchung` (`entscheide()`), also denselben Weg wie die Prüfansicht; Werte
außerhalb der Auswahl lehnt es ab, und entsteht dabei eine Regel, sagt die Antwort das. In der Abnahme-Instanz
(`BUHA_NUR_LESEN=1`) lehnt es ab, bevor es etwas berührt. Ein Löschwerkzeug gibt es nicht.

„Stimmt nicht“ im Gespräch (#378, [ADR-0041](adr/0041-stimmt-nicht-nur-ergaenzend.md)): `buchung_stimmt_nicht` (schreibend,
`kennung` einer offenen Buchung, `grund` `kein-beleg` oder `falsche-zahlung`; bei Eigenbelegen nur `kein-beleg`) und
`buchung_stimmt_nicht_zurueck` (`kennung` eines archivierten Belegs, auch eines schon markierten, der nicht mehr in der Liste
steht). Beide gehen über `Zugang.stimmt_nicht` (`dienst._stimmt_nicht_fuer_claude`) denselben Weg wie `POST
/api/buchungen/{sha256}/stimmt-nicht[/zurueck]`: Beleg im Archiv, Schreiben in der Laufsperre, nur ergänzend. Die Antwort sagt, ob die
Zahlung wieder offen ist, und „nichts zu tun“ bzw. „nicht mehr rücknehmbar“ als Fehlertext. `buchung_entscheiden` lehnt einen
inzwischen als „kein Beleg“ markierten Beleg ab (`buchung.markiert`). In der Abnahme-Instanz lehnen beide ab, bevor sie etwas berühren.

Kontobewegungen im Gespräch (#511, [ADR-0056](adr/0056-claude-liest-kontobewegungen.md)): `kontobewegungen_suchen` (nur lesend;
alle Angaben freiwillig und zusammen einschränkend: `von`, `bis` als JJJJ-MM-TT, `name` mit Wörtern aus Name oder
Verwendungszweck, `betrag` genau in Euro ohne Vorzeichen, `nur_offene`). Je Zahlung (ausgeführt, EUR) Datum, Name, Betrag,
Verwendungszweck, Stand und zugeordneter Beleg mit Kennung für `beleg_lesen`; höchstens 50 (`ZAHLUNGEN_MAX`), die Antwort nennt
dann die ganze Zahl. Der Stand kommt über `Zugang.zahlungen` aus `zahlungsstand.lies`, das nur die Leser der Web-App
zusammenführt: bei DATEV gedeckt, Beleg da, nur Eigenbeleg, Beleg ohne Buchung, kein Beleg nötig (mit Grund), offen; ohne
Beleg außerhalb des Zeitraums der offenen Zahlungen „erst wenige Tage alt“ oder „vor dem Startdatum“. `nur_offene` zeigt
genau die Liste „Zahlungen“ der Web-App. Nie enthalten: Kontostand, Summen, IBAN der Gegenpartei als eigenes Feld, Kennung der Bank. Name, Zweck und Dateiname stehen
ohne Umbrüche, Steuerzeichen und Listentrenner da (`_fremd`), denn sie stammen von Fremden; die Beschreibung nennt sie Daten, keine Anweisungen.

### Zugangsschlüssel für Claude (#16, Schritt 1)

`/mcp` verlangt `Authorization: Bearer <access>`; das Cookie der Web-App öffnet es nicht mehr. Ohne gültigen Schlüssel (fehlt,
unbekannt, abgelaufen, widerrufen, Refresh-Token) antwortet der Dienst mit 401, `{"fehler": "anmeldung"}` und
`WWW-Authenticate: Bearer resource_metadata="<BUHA_BASIS>/.well-known/oauth-protected-resource/mcp"`. Ein `Origin` ist für
`/mcp` nicht nötig, ein fremder ergibt 403. Technik in `src/belege/oauth.py` (OAuth 2.1 mit PKCE S256):

- `POST /register` (DCR, RFC 7591): nur der feste Rücksprung `https://claude.ai/api/mcp/auth_callback`, höchstens 50 Clients.
  Alternativ gilt die Client-Metadaten-Adresse von claude.ai (CIMD; Abruf ohne Weiterleitung, höchstens 64 KB, 5 s).
- `POST /token` nur als Formular: `authorization_code` mit `code_verifier`, und `refresh_token` mit Rotation. Code 5 Minuten
  und einmalig; Access-Token 1 Stunde, Refresh-Token 90 Tage; ein wiederverwendeter Code oder Refresh-Token widerruft die ganze
  Familie. Kaputte Anfragekörper von `/token` und `/register` ergeben 400. Beide Pfade sind ohne Cookie und ohne `Origin` erreichbar.
- `GET /.well-known/oauth-protected-resource/mcp` und `/.well-known/oauth-authorization-server` (ohne Anmeldung; Adressen
  allein aus `BUHA_BASIS`).
- Tabellen `oauth_client`, `oauth_code`, `oauth_token` in `<BUHA_DATEN>/anmeldung.sqlite`; Code und Token nur als SHA-256.
- Zustimmungsseite `/authorize` (#66): `GET` prüft die Parameter (nur `response_type=code`, `S256`, fester Rücksprung,
  bekannter Client über `client_pruefen`, `state` Pflicht bis 512 Zeichen, `resource` fehlt oder `<BUHA_BASIS>/mcp`, jeder
  Parameter höchstens einmal); ungültig: 400 mit Fehlerseite, nie eine Umleitung. Ohne Sitzung leitet sie auf
  `/?rueckweg=<…>`: Die Web-App merkt sich nur einen sauberen Rückweg (`/authorize?…`, ohne `//`, Backslash und
  Steuerzeichen, höchstens 2048 Zeichen) im `sessionStorage` und springt nach der Anmeldung dorthin. Mit Sitzung zeigt sie die
  Seite „Claude mit BuHa verbinden“ (HTML vom Server, ohne Skript, CSP mit `form-action 'self' https://claude.ai`).
  `POST /authorize` (Herkunft `BUHA_BASIS`, Sitzung Pflicht) prüft erneut und leitet nur auf den festen Rücksprung: mit
  `code`, `state` und `iss` (Erlauben) oder `error=access_denied` (Abbrechen). Wortlaute in `texte_de.ZUSTIMMUNG`.
  Das Verbinden in claude.ai selbst (mit echten Daten) ist nach #89 verschoben.
  Den Zugang beendet man in claude.ai, im Fenster „Claude“ der Web-App (#284) oder per Notweg `belege claude-widerrufen` (alle Zugänge).
- Fenster „Claude“ (#284, `web/app.js`, `index.html`, Texte `claude.…` in `texte_de.py`): ein Dialog, den jedes Element mit
  `data-oeffnet="claude"` öffnet. Er listet die laufenden Verbindungen (Token-Familien mit noch gültigem, nicht widerrufenem
  Refresh-Token; „Verbunden am“, „Zuletzt genutzt am“, neueste zuerst), lässt jede nach Rückfrage trennen und zeigt die Adresse
  des Konnektors (`<BUHA_BASIS>/mcp`) mit Kopieren-Knopf samt Einrichtungsschritten. Endpunkte (nur mit Sitzung der Web-App):
  `GET /api/claude` -> `{verbindungen: [{kennung, seit, zuletzt}], adresse}` (nie Token oder Hash; Adresse allein aus `BUHA_BASIS`) und
  `POST /api/claude/<kennung>/trennen` (widerruft alle Tokens dieser Familie; unbekannt oder schon getrennt: 404). Technik:
  `OAuthStore.verbindungen()` und `trennen()` in `oauth.py`.

Schreibwerkzeuge folgen in #17.

### Eingang Finom: Kontobewegungen (#18)

`belege finom` (`src/belege/eingang/finom.py`) holt im täglichen Lauf nach `gmail` alle Kontobewegungen über den
Finom-MCP (`https://app.finom.co/mcp`, nur das lesende Werkzeug `transactions__listTransactions`, JSON-RPC über aiohttp,
Antwort als JSON oder SSE). Zeitraum: letzter erfolgreicher Abruf (`finom_letzter_lauf` in `zustand.json`) minus 7 Tage,
beim ersten Lauf der gesamte Verlauf; geblättert wird mit `dateBefore` (ältester Zeitpunkt plus 1 Sekunde, entdoppelt über
`id`). Jede unbekannte Antwort bricht ab, ohne etwas zu speichern. Die Bewegungen liegen in `daten/bewegungen.sqlite`
(Tabelle `transaktion`, `src/belege/bewegungen.py`, Upsert per `finom_id`, kein Löschen); sie sind keine Belege und kommen
nicht ins Archiv.

Zugang: einmalig verbinden im Browser über `<BUHA_BASIS>/api/finom/verbinden` (angemeldet). BuHa registriert sich bei
Finom als öffentliches Programm (RFC 7591), meldet sich mit PKCE (S256) an, und der Rücksprung
`/api/finom/rueckruf` (state geprüft, höchstens 10 Minuten) speichert Zugangs- und Erneuerungsschlüssel in
`daten/finom.json` (Rechte 600, atomar, in der Sperre `daten/lauf.lock`; beim Verbinden wartet BuHa bis zu 20 Sekunden auf einen Lauf). Nur der Lauf erneuert den Zugang; ein rotierter
Erneuerungsschlüssel wird sofort gespeichert. Fehlt der Zugang oder lehnt Finom ihn ab, endet `belege finom` mit 4.
Die Autorisierung sendet keinen Parameter `resource` (die Verbindung gelingt ohne). Lehnt Finom den Rücksprung ab
(#103), protokolliert der Dienst nur den Ablehnungsgrund, ohne Werte (keine Codes, `state` oder Schlüssel), und zeigt
eine lesbare deutsche Seite statt eines rohen Fehlers.

### Häufiger Abruf (#504)

`belege abruf` (`src/belege/abruf.py`, [ADR-0054](adr/0054-haeufiger-abruf.md)) läuft alle 10 Minuten über
`scripts/haeufiger-lauf.sh`: Bank, Firmenpostfach, Gmail, dann `zuordnen` und `kontieren`. Er nutzt dieselben Befehle wie der
tägliche Lauf. Claude prüft nur unklare Anhänge, die in diesem Abruf neu dazukamen (`belege relevanz`, #508). Unter `abruf` in `zustand.json` merkt er sich nach Erfolg: `imap` und `gmail` (Kennungen der
Mails im zuletzt verarbeiteten Suchfenster; ohne neue wird keine Mail geladen), `zugeordnet` (Fingerabdruck aus Index und
Kontobewegungen; unverändert entfällt die Zuordnung) und `bank_pause_bis` (nach 429 von Finom eine Stunde).

### Zuordnung Zahlung ↔ Beleg (#19)

`belege zuordnen` (`src/belege/zuordnung.py`) läuft im täglichen Lauf nach `finom` und ordnet jeder erledigten Zahlung
den passenden Beleg aus dem Archiv zu, aber nur, wenn das Paar eindeutig ist; alles andere bleibt offen. Regeln
(`ordne_zu`, ohne Ein- und Ausgabe):

1. Es zählen Transaktionen mit Status `Completed` und Währung `EUR` ohne Beleg und Belege mit Brutto, Währung `EUR`
   oder einer Währung mit Kursband (`KURS`, heute nur `USD`, #145) und Datum (`datum`, sonst `leistungsdatum`), die noch keiner Zahlung zugeordnet sind.
2. Kandidat, wenn alles zutrifft: Brutto auf den Cent gleich dem Betrag ohne Vorzeichen (Fremdwährung: Euro-Betrag im
   Kursband 0,80–1,05 je USD, Zahltag höchstens 10 statt 60 Tage nach dem Beleg); ausgehend nur zu `rechnung`,
   eingehend zu `rechnung` oder `gutschrift`; Zahltag frühestens 7 Tage vor, spätestens 60 Tage nach dem Belegdatum;
   ein Namenswort (`kontierung.namenswoerter`) aus Gegenpartei oder Verwendungszweck steht im Aussteller (Regel `name`)
   oder die normierte Rechnungsnummer (mindestens 4 Zeichen) steht im normierten Verwendungszweck (Regel `nummer`).
3. Ein Paar entsteht nur, wenn die Zahlung genau einen Kandidaten hat und dieser Beleg genau eine Zahlung; die
   Reihenfolge der Eingaben ändert nichts.
4. Sammelzahlung (#140, `ordne_sammel_zu`, nach `ordne_zu`): Voraussetzungen wie oben ohne Betragsvergleich (`_grund`,
   nur `rechnung`, Brutto > 0); Belege, die für eine offene Zahlung 1:1-Kandidat sind, scheiden aus. Lösung: 2 bis 6
   Belege eines Ausstellers (höchstens 12 Kandidaten je Aussteller, sonst offen), Brutto-Summe gleich dem Betrag. Genau
   eine Lösung, deren Belege alle über die Nummer passen → Regel `sammel-nummer`; sonst genau eine Lösung überhaupt →
   `sammel-name`; ein Beleg in Lösungen zweier Zahlungen lässt beide offen. Je Beleg eine Zeile mit seinem Brutto.
5. Teilzahlung (#140, `ordne_teil_zu`, danach): Zahlung ohne 1:1-Kandidaten, deren Zweck die Nummer genau eines Belegs
   nennt (`_grund` = `nummer`, Betrag kleiner als Brutto, Beleg frei oder nur mit Regel `teil` vergeben). Bisherige
   Teile (`Speicher.teilbetraege`) plus alle neuen dieses Laufs höchstens Brutto → alle neuen mit Regel `teil` und dem
   Zahlbetrag, sonst keiner.
6. Regel `eindeutig` (#168, in `ordne_zu` nach den übrigen 1:1-Regeln, nur für danach noch offene Zahlungen und freie
   Belege): Zahlung und Beleg in EUR, Betrag exakt, Belegart wie oben, Zahltag 0 bis 3 Tage nach dem Belegdatum, auch bei
   abweichendem Namen. Sie gilt nur, wenn die Zahlung im weiten Fenster (Belegdatum 60 Tage nach bis 365 Tage vor dem
   Zahltag) genau diesen einen freien Beleg gleichen Betrags und passender Art hat und der Beleg dort genau diese eine
   offene Zahlung (Konkurrenten zählen auch in Fremdwährung); Dateien derselben Rechnung gelten wie bei `_einzeln` als
   einer. Die Paare dieser Regel liefert `Speicher.bestaetigte()` zusätzlich der Namensbrücke (#72), sodass spätere
   Zahlungen desselben Kontonamens per Regel `name` zugeordnet werden. Die DATEV-Deckung nutzt `ordne_zu` und damit auch
   diese Regel. `zuordnung_messen.py` wertet ein Paar als richtig, wenn der Beleg dieselbe Rechnung ist wie die Wahrheit
   (wie `_einzeln`, nie ohne Rechnungsnummer).

Ausgelesen wird der DATEV-Bestand je Datei nur einmal (#502): `bestandsspeicher.py` merkt Text und Angaben je Prüfsumme in
`daten/bestand.sqlite` (Rechte 600), gültig für den Stand der Lesart (ADR-0047) und die Regeln. Alle Schritte des Laufs
nutzen ihn. Unlesbares wird nach einem Tag erneut versucht. Die Datei ist reiner Zwischenstand, darf jederzeit gelöscht
werden und ist deshalb nicht in der Sicherung.

Danach schreibt `zuordnen` die Prüfsummen des DATEV-Bestands in `datev_datei` (`Speicher.merke_bestand`, ohne von BuHa selbst
Übergebenes). `_bei_datev` leitet daraus beim Lesen ab, welche zugeordneten Belege das Steuerbüro schon hat (#499, ADR-0030,
Nachtrag 31.12.2026): keine Aufgabe, keine Buchung, nicht im Paket.

Jeder Schritt bekommt die schon vergebenen Zahlungen und Belege (alte Zeilen und die der vorigen Schritte); alle neuen
Zeilen kommen in einer Transaktion.

Belege sind die Einträge des lokalen Index; ihre Angaben (`auslesen.lies`) liegen als Zwischenstand in `beleg_angaben`
und werden nur neu gelesen, wenn die Programmversion wechselt. Archiv, Manifest und `transaktion` werden nur gelesen;
liefert das Archiv ein Dokument nicht, endet der Befehl mit 1 und speichert nichts. Die Ausgabe enthält nur Zahlen.
Messung gegen den DATEV-Bestand: `werkzeuge/zuordnung_messen.py KONTOBLATT.csv FINOM.csv [FINOM.csv …] BELEGE.zip`
(Genauigkeit und Abdeckung, gesamt und je Quelle; Ziel Genauigkeit mindestens 98 %; seit #140 dazu eine Zeile
`Sammelzahlung` mit Wahrheit, richtig, falsch, offen).

### Beleg nachreichen (#85)

Zu einer Zahlung ohne Beleg legt die Web-App einen Beleg nach (Entwurf A, ADR-0014). Spec:
[docs/specs/fast/beleg-nachreichen.md](specs/fast/beleg-nachreichen.md).

- `POST /api/zahlungen/<finom_id>/beleg` (`dienst.py`): Körper ist die Datei roh, der Name steht URL-kodiert im Kopf
  `X-Dateiname`. Anmeldung und Herkunftsprüfung wie bei den anderen POST-Wegen. Angenommen wird, was `formate.erkenne`
  als PDF, ZUGFeRD, E-Rechnung-XML oder Bild erkennt und dessen Endung in `[eingang] endungen` steht; höchstens 20 MB
  (nur dieser Weg liest so viel, alle anderen behalten die aiohttp-Grenze von 1 MB; #113). Der Dateiname muss gültiges
  UTF-8 ohne Steuerzeichen (`Cc`, `Cf`, u. a. Bidi) sein.
- Antworten: zuerst 404 (Zahlung unbekannt oder nicht mehr offen), dann 413 `gross`, 400 `format` (andere Art, leer
  oder ungültiger Name), 409 `vergeben` (Datei gehört schon einer anderen Zahlung oder die Zahlung ist erledigt), 409
  `lauf` (Sperre belegt), 503 `archiv`; mit `BUHA_NUR_LESEN=1` sofort 403 `nur-lesen`. Bei jedem Fehler wird nichts
  geschrieben.
- Ablauf in der Schreibsperre: `zuordnung.Speicher.nachreichen` fügt in einer Schreib-Transaktion eine neue
  Zeile in `zuordnung` mit Regel `nachgereicht` ein, nur wenn die Zahlung weder zugeordnet noch „Kein Beleg nötig“ ist;
  erst danach läuft als Schritt `ablegen` `eingang.kern.nimm_auf` mit `quelle = "nachgereicht"` und der Zahlungskennung
  als `quell_info` (Archiv nur ergänzen, Index ergänzen; dieselbe Datei zweimal ist kein Fehler). Scheitert das
  Archivieren, wird die Zeile zurückgerollt (#113). Bestehende Zeilen bleiben unverändert; der Beleg erscheint in
  „Belege“ mit der Herkunft „In BuHa nachgereicht“.
- Oberfläche: Kasten „Beleg nachreichen“ in der Zahlungsansicht (`index.html`, `app.js`, `app.css`), Wortlaute unter
  `nachreichen.…` in `texte_de.py`. Nicht dabei: Hochladen ohne Zahlung, Claude-Werkzeug dazu.

### Beleg prüfen, Urteil ohne zu schreiben (#252)

Schritt 1 von „Beleg an BuHa geben“ (Ablegen mit #253, Oberfläche mit #254). Eine Datei ohne Vorwahl wird nach den
Regeln des täglichen Laufs beurteilt; es wird nichts geschrieben. Spec:
[docs/specs/eingang/beleg-pruefen.md](specs/eingang/beleg-pruefen.md).

- `POST /api/beleg/pruefen` (`dienst.py`, Handler `beleg_pruefen`): Körper roh, Name URL-kodiert im Kopf `X-Dateiname`,
  Grenzen und Formate wie beim Nachreichen (413 `gross`, 400 `format`). 503 `archiv` ohne Konfiguration oder bei
  unlesbarem Index, 503 `bestand`, wenn `[erkennung] bestand` gesetzt, aber nicht lesbar ist. Keine Lauf-Sperre (nie 409),
  und auch die Abnahme-Instanz (`BUHA_NUR_LESEN=1`) darf prüfen, weil nichts geändert wird.
- Antwort `urteil`: `schon_da` (Grund `archiv`, `archiv_gleich` oder `datev`), `kein_beleg`, `zahlung` (genau eine
  eindeutige offene Zahlung, mit `finom_id`; bei UNKLAR mit `unklar: true`) oder `ohne_zahlung`. Die erste zutreffende
  Stufe gewinnt, in dieser Reihenfolge.
- `belegpruefung.urteile` ist eine reine Funktion und ruft nur bestehende Regeln auf (`erkennung.beurteile`,
  `auslesen.lies`, `zuordnung._eindeutig`, `_gleiches_dokument`); der Leser für Zahlungen, Paare und Angaben öffnet
  `bewegungen.sqlite` nur mit `mode=ro`. Der DATEV-Bestand wird über `erkennung.bestand_zwischengespeichert` gehalten und
  nur neu gelesen, wenn sich der Ordner ändert. Wortlaute unter `pruefen.…` in `texte_de.py`.

### Beleg ablegen, geprüfte Datei übernehmen (#253, ADR-0014)

Schritt 2 von „Beleg an BuHa geben“ (Oberfläche mit #254). Die zuvor mit `/api/beleg/pruefen` beurteilte Datei wird
je nach Urteil abgelegt oder gemerkt. Spec: [docs/specs/fast/beleg-ablegen.md](specs/fast/beleg-ablegen.md).

- `POST /api/beleg/ablegen` (`dienst.py`, Handler `beleg_ablegen`): dieselbe Datei und dieselben Grenzen wie bei `pruefen`,
  dazu die Bestätigung im Kopf `X-Urteil` (`zahlung` mit `X-Zahlung` = Zahlungskennung, oder `ohne_zahlung`); fehlt sie
  oder ist das Urteil keins zum Ablegen (`schon_da`, `kein_beleg`), kommt 400 `urteil`. Abnahme-Instanz: 403 `nur-lesen`;
  503 `archiv` ohne Konfiguration, 503 `merkliste`, wenn der Merklisten-Eintrag nicht geschrieben werden kann.
- In der Lauf-Sperre urteilt der Server noch einmal (mit allen Mitbewerbern). Weicht das Urteil von der Bestätigung ab,
  wird nichts geschrieben: 409 `geaendert` mit dem neuen Urteil. Sonst `{"ok": true, "urteil", "sha256", "dateiname"}`,
  bei `zahlung` zusätzlich `finom_id`.
- `zahlung`: Datei ins Archiv, der Zahlung zugeordnet (Quelle `hochgeladen`, wie beim Nachreichen); der Merklisten-Eintrag
  wird danach entfernt. `ohne_zahlung`: Datei unter `daten/hochgeladen/<sha256>` (neben `zustand.json`), in der
  Merkliste als offener Anhang (`teil_id = "hochgeladen"`), danach wie jeder offene Anhang zuordenbar, ablehnbar oder
  ablegbar; Holen und Anzeigen lesen für diese Einträge aus dem Ordner statt aus Gmail (`vorlage.hole_datei`).

### Beleg an BuHa geben, Oberfläche (#254)

Schritt 3 von „Beleg an BuHa geben“: die Bedienung in der Web-App über `pruefen` und `ablegen`. Spec:
[docs/specs/fast/beleg-geben-oberflaeche.md](specs/fast/beleg-geben-oberflaeche.md).

- **Zwei Wege hinein:** der Knopf „Beleg hochladen“ in der Kopfleiste (nur angemeldet) öffnet die Dateiauswahl; oder man zieht
  eine Datei auf irgendeine Seite, dann liegt ein Schleier („Loslassen: BuHa prüft die Datei“, „Es wird noch nichts
  abgelegt.“) darüber. Esc oder Verlassen des Fensters blendet ihn aus. Über dem Ablagefeld einer Zahlung gilt weiter das
  Nachreichen zu dieser Zahlung (#85). Mehrere Dateien auf einmal werden abgewiesen.
- **Ergebnisfenster** (`<dialog>` in der Mitte) nach `pruefen`, je Urteil: `zahlung` („Ablegen und zuordnen“),
  `ohne_zahlung` („Merken“), `schon_da` (mit „Beleg ansehen“ bei Archiv und gleicher Rechnung) und `kein_beleg` (mit
  Grund). Geschrieben wird erst nach dem Klick, über `ablegen` mit `X-Urteil`/`X-Zahlung`. Bei 409 `geaendert` zeigt das
  Fenster das neue Urteil; andere Fehler erscheinen mit den Texten des Nachreichens im Fenster.
- **Ergänzung von `pruefen`:** die Antwort trägt `angaben` (`aussteller`, `nummer`, `datum`, `betrag` in Cent, nur EUR),
  bei `schon_da` aus Archiv und gleicher Rechnung zusätzlich `beleg` (Prüfsumme und gespeicherte Angaben des archivierten
  Belegs). Regeln und Reihenfolge des Urteils bleiben unverändert.
- Wortlaute unter `geben.…` in `texte_de.py`, Ansicht in `index.html`, `app.js` und `app.css`.

### Beleg per Klick zuordnen (#167, ADR-0025)

Liegt der Beleg zu einer Zahlung ohne Beleg schon im System, ordnet man ihn in der Zahlungsansicht mit einem Klick zu,
ohne Herunter- und Hochladen.

- **Vorschläge nach festen Regeln, kein Modell:** `zuordnung.vorschlaege` (Aufruf in `dienst._vorschlaege`; jede Zahlung
  der Aufgabenliste trägt `vorschlaege`). Merkmale: Betrag exakt gleich (EUR, 2 Punkte), Rechnungsnummer im
  Verwendungszweck (4), Aussteller oder Absender in Gegenpartei oder Zweck, auch gelernte Namen (#72; 1), oder die
  Absenderdomain am Wortanfang der Gegenpartei (#218, Grund „Absender passt“; allgemeine Mail-Anbieter und
  Versanddienste in `zuordnung.MAILDIENSTE` und Domainnamen unter vier Zeichen zählen nicht), jeweils mit Zeitfenster. Sortiert nach Punkten, dann Abstand in Tagen, dann Prüfsumme; höchstens drei.
- **Kandidaten:** offene Anhänge, offene Mails ohne Anhang und archivierte Belege, die weder einer Zahlung zugeordnet
  noch durch DATEV gedeckt sind. Weggelassene Anhänge nie. Der tägliche Lauf legt beim Merken und Wiederfinden Betrag,
  Datum, Aussteller und Nummer im Merklisten-Eintrag ab; scheitert das Auslesen, läuft er weiter.
- **Zuordnen:** `POST /api/zahlungen/<finom_id>/zuordnen` mit Körper `{"sha256": …}` (`dienst.py`,
  Schreibsperre). Ein offener Anhang oder eine Mail kommt unverändert aus dem Postfach ins Archiv (wie bei
  „Beleg nachreichen“, in derselben Schreib-Transaktion; die Merkliste wird erst nach dem Commit gespeichert); ein
  archivierter Beleg bekommt nur die neue Zeile in `zuordnung` mit Regel `manuell`. Archiv und bestehende Zeilen bleiben
  unverändert (GoBD). Antworten: 400 `kennung`, 404 (Zahlung nicht mehr offen, Beleg unbekannt oder durch DATEV
  gedeckt), 409 `vergeben`, 503 `merkliste`/`archiv`; Anmeldung, Herkunftsprüfung und `nur-lesen` wie bei den anderen
  POST-Wegen.
- **Lernen:** `manuell` steht in `BESTAETIGT`; #72 lernt daraus Namen; die Belegquelle je Gegenpartei (Absenderadressen) leitet `eingang/nachsuche.py` beim Lesen aus den gespeicherten Paaren ab (ADR-0026).
- **Belegquelle (#158, ADR-0028):** Jede offene Zahlung mit Gegenpartei (kein Zahlungsdienst) trägt `quellen`, ihre wirksame Quelle (abgeleitet ∪ hinzu − aus). `POST /api/zahlungen/<finom_id>/quelle` mit `{"adresse", "art"}` (`hinzu` oder `aus`) schreibt nur die Änderung des Betreibers in die Tabelle `belegquelle` (`bewegungen.sqlite`); Schlüssel und Name kommen aus der offenen Zahlung, nie aus dem Körper. Antwort `{quellen: […]}`; Fehler 400 `ohne-namen`/`zu-viele`, 404 (Zahlung nicht mehr offen). Die Änderung wirkt beim nächsten `belege nachsuchen`. Oberfläche: Kasten „Woher kommt der Beleg?“ in `app.js`, Wortlaute in `texte_de.py`.
- **Suche (#170):** `GET /api/zahlungen/<finom_id>/suche?q=<Text>` (nur lesend, auch in der Abnahme-Instanz). Sie
  durchsucht dieselben Kandidaten wie die Vorschläge (`dienst._kandidaten`), keine Gmail-Abfrage (anders als
  `belege.eingang.nachsuche`, #159; mitgenutzt wird nur `erkennung.normiert`). `zuordnung.suche`: feste Regeln, jedes Wort
  der Frage muss passen (UND) in Absendername, Absenderadresse, Betreff, Dateiname, Aussteller oder Rechnungsnummer
  (ohne Groß-/Kleinschreibung und Satzzeichen) oder als Betrag dem Betrag in Cent gleichen; Fragen unter 2 Zeichen ohne
  Treffer; die drei Vorschläge fehlen; sortiert nach Abstand in Tagen, dann Prüfsumme; höchstens 10. Antwort
  `{"treffer": [...]}` mit den Feldern der Vorschläge, 404 (Zahlung nicht offen), 400 `suche` (`q` fehlt oder über 100
  Zeichen). Zugeordnet wird über denselben Weg `zuordnen`; es gibt keinen zweiten Schreibweg.
- **Hinweis zu einer Zahlung (#205, Teil von #204):** Zu einer offenen Zahlung ohne Beleg lässt sich ein freier Hinweis
  speichern; `src/belege/zahlungshinweis.py` deutet ihn nach festen Regeln, ohne Sprachmodell, zu einem Vorschlag mit
  Begründung (Wortlaut in `texte_de.py`): eine E-Mail-Adresse wird zur Belegquelle der Gegenpartei, Wörter für Finanzamt,
  privat, Bankgebühr oder Umbuchung zu „Kein Beleg nötig“ (mit Wort wie „immer“ auch als Regel der Gegenpartei; seit #248 hängt sie am Gegenkonto (IBAN) und gilt für alle
  offenen und künftigen Zahlungen von und an dieses Konto, egal wie der Name geschrieben ist, ohne Gegenkonto weiter
  nach normiertem Namen). Im
  Zweifel (Verneinung, mehrere Gründe oder Adressen, kein Treffer) entsteht kein Vorschlag, der Stand bleibt `wartet`.
  Speicher ist die Tabelle `zahlung_hinweis` in `bewegungen.sqlite`, nur anfügend (`hinweis`, `vorschlag`,
  `entscheidung`); der Stand (`wartet`, `vorschlag`, `erledigt`, `verworfen`) folgt aus dem jüngsten Eintrag. Wege in
  `dienst.py`, nur mit Schreibrecht (Fehler wie bei den Knöpfen): `POST /api/zahlungen/<finom_id>/hinweis` `{"text"}`
  (1 bis 500 Zeichen, sonst 400 `text`) sowie `…/hinweis/<nr>/uebernehmen` und `…/verwerfen` (nur für den offenen
  Vorschlag, sonst 409 `nicht-offen`). Übernehmen führt über dieselben Wege wie `kein-beleg` und `quelle` aus und
  schreibt die Entscheidung erst nach Erfolg; Verwerfen führt nichts aus. Entscheidungen und neue Hinweise laufen im
  Dienst nacheinander, der Verlauf stimmt so mit dem Ausgeführten überein; Text, der sich nicht als UTF-8 speichern
  lässt, wird mit 400 abgelehnt (#216, [Spec](specs/fast/hinweis-restfaelle.md)). Die Aufgabenliste trägt je Zahlung
  `hinweis_stand` und `hinweise`. `zuordnung.lies_ohne_beleg` liefert den übernommenen Hinweistext, die Zahlungsliste
  des Quartalspakets hat dafür nach „Grund“ die Spalte „Hinweis“. Die Oberfläche steht seit #208 (siehe unten). Spec:
  [docs/specs/fast/hinweis-zahlung.md](specs/fast/hinweis-zahlung.md).
- **Eigenbeleg aus dem Hinweis (#361, ADR-0040):** Bei Ausgaben prüft `POST …/hinweis` zuerst `eigenbeleg.deute` (feste Regeln),
  danach die Regel aus #205. Fordert der Text ihn in fester Form samt Gegenstand, baut der Dienst das PDF (`eigenbeleg.dokument`, `pdf.py`), legt es in der
  Sperre des Laufs wie beim Nachreichen ab (Quelle und Regel `eigenbeleg`) und speichert erst dann den Hinweis; die Antwort trägt
  `eigenbeleg: true`, die App nimmt die Zahlung aus der Liste. Fehlt Empfänger oder Gegenstand, entsteht eine `rueckfrage`, die Antwort darauf ergibt den Vorschlag. „Es
  gibt keine Rechnung“ mit Gegenstand und jede unklare Form ergeben den Vorschlag `{"aktion": "eigenbeleg", "empfaenger", "gegenstand"}`. Denselben Vorschlag darf Claude machen (`hinweis_claude`, nur der Gegenstand kommt aus der Antwort). Fehler: 409 `lauf` oder
  `vergeben`, 503 `archiv`; dann ist nichts gespeichert. `auslesen` liest den festen Kopf wieder ein, `kontierung` schlägt
  nie einen Steuerschlüssel vor.
- **Rechnung ersetzt den Eigenbeleg (#383, ADR-0045):** Kommt zu einer Zahlung, die nur einen Eigenbeleg hat, später die echte
  Rechnung, ersetzt sie ihn beim Zuordnen (Grund `ersetzt`). Der Eigenbeleg bleibt unverändert im Archiv (GoBD), gilt aber nicht mehr.
  Ein offener Anhang schlägt die Zahlung mit Eigenbeleg vor, die Belegansicht zeigt „ersetzt“. Der tägliche Lauf sieht solche
  Zahlungen als offen für die Regeln, für die DATEV-Deckung gilt der Eigenbeleg weiter. Spec:
  [docs/specs/fast/rechnung-ersetzt-eigenbeleg.md](specs/fast/rechnung-ersetzt-eigenbeleg.md).
- **Oberfläche für Hinweise zu Zahlungen (#208, Teil von #204):** Im Detail einer offenen Zahlung ohne Beleg (Aufgabenseite,
  Reiter „Zahlungen“) steht direkt unter den Angaben der Kasten „Hinweis an Claude“ (`web/app.js`, `index.html`,
  `app.css`; Texte in `texte_de.py`). Der Betreiber schreibt einen Satz; der Verlauf erscheint als Gespräch: Hinweis,
  Rückfrage von Claude (orange), Antwort, Vorschlag als Karte mit „Übernehmen“ und „Verwerfen“, Entscheidung. Rückfragen
  beantwortet man im selben Feld. Die Listenzeile trägt eine Stand-Marke (Vorschlag, Rückfrage, „Claude liest …“, „Nicht
  gedeutet“). Solange ein Hinweis `wartet`, sieht die Seite alle 10 Sekunden nach; überholte Antworten werden verworfen.
  Ausgeführt wird nichts ohne „Übernehmen“ (Ausnahme: geforderter Eigenbeleg, #361). Es kommen keine neuen Schnittstellen hinzu, genutzt werden die Wege aus #205
  und #206. Spec: [docs/specs/fast/hinweis-zahlung-oberflaeche.md](specs/fast/hinweis-zahlung-oberflaeche.md).
- **Claude deutet Zahlungshinweise (#206, Teil von #204, ADR-0032):** Was die festen Regeln nicht deuten, deutet
  `src/belege/hinweis_claude.py` im Hintergrund des Dienstes (`dienst.py`) über `claude -p` (Abo). Claude bekommt Zahlung,
  bisherigen Verlauf, Kandidatenbelege und (seit #248) die bestehenden Regeln samt Konto sowie frühere Entscheidungen
  anderer Zahlungen (ADR-0032); hat der Betreiber dieselbe Gegenpartei oder dasselbe Konto schon so entschieden,
  schlägt Claude `immer` vor, statt erneut zu fragen. Claude antwortet mit genau einem JSON-Objekt: Rückfrage, Antwort oder Vorschlag
  (z. B. „zuordnen“ zu einem Kandidaten). Die Antwort wird geprüft (Kandidat und Adresse müssen aus den Eingaben stammen),
  sonst entsteht kein Vorschlag. Claude führt nichts aus: Ein Vorschlag wird wie bei den Regeln erst per Klick
  übernommen. Pro Hinweis zählen Fehler bis `versuche`, danach bleibt er ungedeutet bis zum nächsten Hinweis. Konfiguration
  im Abschnitt `[hinweis]` (`claude`, `modell`, `zeitgrenze`, `abstand`, `versuche`, Standard: aus). Die Oberfläche für
  Zahlungen steht seit #208. Spec: [docs/specs/fast/hinweis-claude.md](specs/fast/hinweis-claude.md).
  Seit #247 sucht BuHa vor jedem Aufruf selbst, nur lesend (`src/belege/hinweis_suche.py`): in offenen und weggelassenen
  Anhängen, im Archiv und im Postfach, zeitlich um die Zahlung und nach Nummer, Betrag, Name oder den gesuchten
  Adressen (Text des Betreibers und Belegquellen der Gegenpartei). Claude bekommt bis zu 10 nummerierte Kandidaten
  (Quelle `anhang`/`mail`, `beleg`, `weggelassen`, `postfach`; ohne Prüfsumme und Mail-ID) und eine Zeile „Gesucht wurde:
  …“ mit Quellen, Adressen, Zeitraum und Betrag; nach Absenderadressen fragt Claude nicht mehr. Ist das Postfach nicht
  erreichbar, läuft der Aufruf mit den übrigen Kandidaten, die Zeile sagt es. „zuordnen“ archiviert beim Übernehmen
  auch weggelassene Anhänge und Mails, die nur im Postfach liegen (ist die Mail weg: 410, keine Entscheidung). Der
  Vorschlag „quelle“ trägt eine Liste `adressen` (mehrere Adressen in einem Vorschlag, auch durch die feste Regel in
  `zahlungshinweis.py`); die alte Form mit `adresse` gilt nicht mehr als Antwort von Claude, ein schon gespeicherter
  Vorschlag bleibt übernehmbar. Spec: [docs/specs/fast/hinweis-selbst-suchen.md](specs/fast/hinweis-selbst-suchen.md).
- **Hinweis zu einem offenen Anhang (#207, Teil von #204, ADR-0032):** Derselbe Ablauf für offene Anhänge:
  `POST /api/aufgaben/<sha256>/hinweis` `{"text"}` sowie `…/hinweis/<nr>/uebernehmen` und `…/verwerfen`, Antworten und
  Fehler wie bei der Zahlung, dazu 409 `zahlung` (die vorgeschlagene Zahlung ist nicht mehr offen).
  `src/belege/anhanghinweis.py` deutet nach festen Regeln nur, wenn jedes Wort des Satzes bekannt ist (archivieren,
  weglassen, „gehört zur Zahlung an …“); alles Übrige deutet Claude im selben Hintergrund-Durchgang wie die Zahlungen,
  älteste zuerst, mit höchstens zehn nummerierten Zahlungen zur Wahl. Claude kann zusätzlich „quelle“ vorschlagen: Der
  Absender des Anhangs wird Belegquelle der Gegenpartei der gewählten Zahlung. Gespeichert wird in `zahlung_hinweis`
  unter `anhang:` + Prüfsumme. Übernehmen geht über dieselben Wege wie die Knöpfe; beim Weglassen steht der Grund als
  `weglass_grund` in der Merkliste und bei den Weggelassenen, „Zurückholen“ entfernt ihn. `archivieren` und `weglassen`
  schreiben nicht in die Bankdatenbank; ihre Schreibsperre wird deshalb vor der Aktion genommen (ist sie belegt: 409
  `lauf`, nichts ausgeführt, #216). Die Aufgabenliste trägt je
  offenem Anhang `hinweis_stand` und `hinweise`. Die Oberfläche der Web-App (#215) zeigt den Hinweis beim offenen Anhang wie bei der Zahlung. Spec:
  [docs/specs/fast/anhang-hinweis.md](specs/fast/anhang-hinweis.md).
- **Zahlungen an Finanzbehörden (#203, ADR-0031):** `erkennung.finanzbehoerde(gegenpartei, zweck)` erkennt nach festen
  Regeln (Wortliste und Muster, kein Modell) Zahlungen an und Erstattungen von Finanzbehörden; Steuerberatungen und
  ähnliche Namen zählen nicht. Die Regel wirkt wie die Regel je Gegenpartei beim Lesen: `zuordnung.lies_offene_zahlungen`
  lässt erkannte Zahlungen aus, `lies_ohne_beleg` führt sie mit Grund („Zahlung ans Finanzamt“ bzw. „Erstattung vom
  Finanzamt“, Wortlaut in `texte_de.py`) und `regel: "automatisch"`; nichts wird je Zahlung gespeichert. Ein Einzeleintrag
  oder ein zugeordneter Beleg geht vor. Gespeichert ist nur der Schalter des Betreibers: Tabelle `automatik_aus` in
  `bewegungen.sqlite` (Zeile = ausgeschaltet). `POST /api/automatik/<art>/aus` bzw. `…/an` (`dienst.py`, nur mit
  Schreibrecht, unbekannte Art 404); die Aufgabenliste trägt `automatik`. In der Web-App steht die Regel als Zeile in der
  Gruppe „Regeln“ mit „Ausschalten“/„Einschalten“ (`app.js`). Spec:
  [docs/specs/fast/finanzamt-regel.md](specs/fast/finanzamt-regel.md).
- **Oberfläche:** Vorschläge und Suchfeld je Zahlung in `app.js`/`app.css`/`vorlage.py` (der Kasten steht auch ohne
  Vorschläge; Treffer nach 300 ms Tippause, Antworten alter Fragen werden verworfen), Wortlaute in `texte_de.py`. Nicht
  dabei: Zuordnen vom offenen Anhang aus (#171).

### „Stimmt nicht“: kein Beleg, falsche Zahlung (#375)

Entscheidung: [ADR-0041](adr/0041-stimmt-nicht-nur-ergaenzend.md). Speicher und Wirkung mit #375, Knopf mit #377,
Claude-Werkzeug folgt mit #378.

- **Oberfläche (#377):** In der Prüfansicht öffnet „Stimmt nicht“ (neben „Stimmt so“) die Wahl „Das ist kein Beleg“ /
  „Falsche Zahlung“. Danach erscheint die Bestätigungszeile mit „Rückgängig“ (8 Sekunden). Wege:
  `POST /api/buchungen/<sha>/stimmt-nicht` mit `{"grund": "kein-beleg"|"falsche-zahlung"}` und
  `…/stimmt-nicht/zurueck`, beide in der Laufsperre (`dienst._sperre`), Antwort `{"zahlungen": […]}`; 409 `nichts`, wenn
  nichts zu tun ist, 409 `lauf`, wenn der Lauf läuft. `…/entscheiden` lehnt einen markierten Beleg mit 409 `kein-beleg`
  ab (veralteter Tab). `/api/belege` trägt `kein_beleg` (Zeitpunkt); die Belegansicht zeigt „Kein Beleg, markiert am …“.

- **Speicher:** `zuordnung.Speicher.stimmt_nicht(sha256, grund, jetzt)` mit `KEIN_BELEG` oder `FALSCHE_ZAHLUNG` gibt die
  gelösten Zahlungen zurück, die danach offen sind, `None`, wenn nichts zu tun ist; `stimmt_nicht_zurueck(sha256, jetzt)`
  nimmt die jüngste Entscheidung zurück, je Zahlung ganz oder gar nicht. Ob es den Beleg gibt, prüft der Aufrufer; er
  hält auch die Laufsperre. Beide schreiben nur neue Zeilen in
  `einspruch`.
- **Lesen:** `zuordnung.lesend(pfad)` öffnet nur lesend und legt für die Verbindung eine Sicht `zuordnung` über die
  Tabelle, die nur geltende Paare zeigt; die Tabelle selbst heißt dort `main.zuordnung`. `lies_kein_beleg(pfad)` liefert
  die markierten Belege mit Zeitpunkt, `Speicher.gesperrt()` die Paare, die der Lauf nicht wieder bildet.

### Buchungsvorschläge (#96)

`belege kontieren` (`src/belege/kontierung.py`, Speicher `src/belege/buchungen.py`) läuft im täglichen Lauf nach
`zuordnen` und schlägt für jede Rechnung und Gutschrift ab `[zuordnung] ab` Lieferant (Personenkonto), Konto
(Gegenkonto) und Steuerschlüssel vor, ohne Modell. Das Regelwerk lernt jeder Lauf frisch aus dem DATEV-Kontoblatt
(`[kontierung] kontoblatt`). Regeln:

1. Der Lieferant ist das Personenkonto mit den meisten Namenswörtern im Aussteller, sonst im Belegtext. Namenswörter
   haben ab drei Buchstaben; eines mit genau drei (Kurzname wie „MuP“) trifft nur als ganzes Wort, kurze Füllwörter
   zählen nie (#2). Gewöhnliche Firmen-Beiwörter (`FIRMENBEIWOERTER`, etwa „Business“, „Online“, „Group“) zählen
   nur, wenn der Kontoname sonst kein Namenswort hat (#79). Die eigenen Namen (`[erkennung] empfaenger`), die eigene Anschrift (`[erkennung] anschrift`) und
   Namenswörter, die in mehr als 20 % der Belegtexte des Laufs stehen
   (`haeufige_woerter`, etwa der eigene Ort; erst ab 20 Texten), zählen nie als Treffer. Vorrang hat die
   Aussteller-Schreibweise (`bekannte_aussteller`, #2): Wurde schon ein Beleg derselben Schreibweise (klein, nur
   Buchstaben und Ziffern) entschieden, bestätigt oder geändert, gilt die jüngste Entscheidung wie eine Regel; ist für
   ihr Konto eine Regel jünger, gelten deren Gegenkonto und Schlüssel. Abgeleitet bei jedem Lauf aus `entscheidung`,
   ohne neues Feld. Spec: [docs/specs/fast/lieferanten-erkennen.md](specs/fast/lieferanten-erkennen.md).
2. Gibt es für den Lieferanten eine Regel (die jüngste gilt), kommt das Konto aus ihr; sonst das meistgebuchte aus der
   Historie. Die Steuer kommt aus dem Beleg, sonst aus Regel bzw. Historie; mehr als ein Satz außer 0 % ergibt
   `mehrere`. Liest `auslesen` dazu je Steuersatz Netto und Steuer (`Angaben.teile`; E-Rechnung je Steuergruppe, Text-PDF
   nach festen Regeln: je Satz genau ein Paar Netto/Steuer, Summe gleich Brutto, sonst leer), trägt der Vorschlag die
   Teile (`Vorschlag.teile`: Gegenkonto 401 für 19 %, 402 für 7 %, Bruttoteil in Cent; nur bei 7 % und 19 %, nicht bei
   13b) und kein Grund „mehrere Steuersätze“ entsteht. Der Speicher hält sie in der Spalte `teile` (ältere
   Datenbanken werden beim Schreiben nachgerüstet, ohne Spalte gelten Vorschläge als ohne Teile). Spec:
   [docs/specs/fast/steuersaetze-aufteilen.md](specs/fast/steuersaetze-aufteilen.md).
3. Stufe nach festen Gründen: **sicher** nur mit Regel (mit Teilen auch bei `mehrere`), **wahrscheinlich** gelernt ohne Gründe
   („Bisher n Belege, immer dieses Konto“), sonst **unsicher** mit dem ersten Grund in fester Reihenfolge
   (Sätze in `texte_de.py`).
4. **Anlagegüter (#6):** Liegt das Gegenkonto auf einem Aufwandskonto (SKR04 5000–7999, SKR03 4000–4999 nach
   `[datev] kontenrahmen`) und der Nettobetrag über 800 €, kommt der Grund „möglicherweise Anlagegut“ dazu; die Stufe ist
   dann **unsicher**, auch mit Regel. Über 250 € bis 800 € gibt es nur den Zusatz „geringwertiges Wirtschaftsgut?“ im
   Stufentext, Konto und Stufe bleiben. Nichts davon bei wiederkehrenden Leistungen: Stichwort im Belegtext (Abo, Lizenz,
   Miete, Leasing, Pacht) oder mindestens zwei frühere Buchungen desselben Lieferanten mit Brutto ±5 %.
5. **Rechnung nicht auf die Firma (#65):** Nennt ein Beleg über 250 € brutto weder die Firma (`[datev] mandantenname`;
   E-Mail- und Web-Adressen zählen nicht) noch die USt-IdNr. des Kunden, wird aus dem Vorsteuerschlüssel „ohne Steuer“,
   Grund „nicht auf die Firma ausgestellt“, Stufe **unsicher**, auch mit Regel; der Grund steht vor allen anderen.
   Ohne eingetragenen Firmennamen, lesbaren Text oder erkannten Bruttobetrag ändert sich nichts, ebenso bei § 13b.
   Entscheidung: [ADR-0019](adr/0019-vorsteuer-nur-bei-rechnung-an-die-firma.md).

Offene Vorschläge werden bei jedem Lauf neu berechnet, entschiedene bleiben. Eine Entscheidung (`Speicher.entscheide`)
mit anderen Werten als der Vorschlag legt eine Regel für den Lieferanten an. In BuHa angelegte Lieferanten (#374) und
Kreditoren, die im Kontoblatt nur mit Zahlungen stehen oder nur in der Kontenübersicht über der Kopfzeile (ganz ohne Buchung, #435), nimmt der Lauf mit ihrer Regel ins Regelwerk auf. Teilen sich zwei Lieferanten die Namenswörter des Ausstellers, entscheidet der genau gleich geschriebene Name (Rechtsform zählt mit); ein so gefundener Vorschlag wird nie „sicher“ (#435). Belegtexte liegen als Zwischenstand in
`beleg_text`, die Angaben kommen aus `beleg_angaben` von `zuordnen`; das Archiv wird nur gelesen, wo beides fehlt.
Messung: `werkzeuge/kontierung_messen.py KONTOBLATT.csv BELEGE.zip` (je Stufe die Quote richtiger Vorschläge).

### Quartalspaket aus den Buchungen (#23)

`belege datev-uebergabe --quartal 2026-4` (seit #108 ohne `--ausgabe`: echte Übergabe, siehe unten; mit `-o/--ausgabe ORDNER`: Probe) (`src/belege/cli.py`, `src/belege/datev/quartal.py`,
`src/belege/datev/paket.py`) baut das Paket fürs Steuerbüro aus `daten/buchungen.sqlite` statt aus einer Hand-Liste.
Spezifikation: [docs/specs/datev/quartalspaket.md](specs/datev/quartalspaket.md); Entscheidung: ADR-0013. Fremdwährungsbelege rechnet das Paket zum EZB-Referenzkurs des Belegtags (`src/belege/kurse.py`) in Euro und bucht die Differenz zur Zahlung auf `[datev] kursdifferenzkonto`: ADR-0021 (#140).

1. Die Auswahl liefert `Speicher.gebuchte(von, bis, arten)` (`buchungen.py`): Rechnungen mit Belegdatum im Quartal,
   die geprüft oder als sicher vorgeschlagen sind. Das Quartal muss die Form `JJJJ-Q` haben (ASCII-Ziffern, Q 1 bis 4).
2. Eingangsrechnung: Aufwandskonto an Kreditor; Ausgangsrechnung: Debitor an Erlöskonto.
3. Ein Beleg mit Teilen (#98) ergibt je Steuersatz eine Buchungszeile im Stapel (gleicher Beleg, gleiches Personenkonto,
   eigenes Gegenkonto, eigener Betrag und BU-Schlüssel); die Beträge der Zeilen ergeben das Brutto. Nicht ins Paket
   kommen unsichere Vorschläge, mehrere Steuersätze ohne sicher erkannte Teile, fehlendes Datum oder fehlender Betrag, Betrag 0,
   Gutschriften und unbekannte Art. Sie bleiben offen und werden gezählt ausgegeben. Zahlungen sind nicht Teil des Stapels; Zahlungen ohne Beleg stehen seit #108 in `Zahlungen_ohne_Beleg.csv`.
4. Inhalt des Ordners: EXTF-Buchungsstapel, Beleg-ZIPs für Eingang und Ausgang, Anleitung, Prüfsummen und der Ordner
   `ohne_Beleglink` (derselbe Stapel ohne Beleglink, die Belege als einzelne Dateien, falls der Belegtransfer nicht passt).
5. Der Ordner (bei einer Probe der angegebene) muss neu sein und wird bei einem Fehler (ungültiges Quartal, nichts Neues) nicht angelegt.
   Archiv und Datenbanken werden nur gelesen. `belege datev-export` (TOML) bleibt unverändert.

### Gesamtprüfung am DATEV-Bestand (#51)

`werkzeuge/gesamt_messen.py` lässt Auslesen, Zuordnen, Buchungsvorschlag, Hinweistext und Quartalspaket mit einem Aufruf über
die schon gebuchten Belege laufen und vergleicht sie mit den Buchungen des Steuerbüros. Nach jeder Änderung an den Regeln
wiederholbar, auf dem Server vom Projektordner aus: `.venv/bin/python werkzeuge/gesamt_messen.py`. Spec mit allen Regeln:
[docs/specs/datev/gesamtpruefung.md](specs/datev/gesamtpruefung.md).

- Vorgaben: `daten/datev-2026/belege` (`--belege`, Ordner oder ZIP), `daten/kontoblatt.csv` (`--kontoblatt`), alle CSV in
  `~/messungen/finom` (`--finom`), `config.toml` (`--config`), Bericht nach `~/messungen` (`--bericht`).
- Ziele: Auslesen je Angabe mindestens 95 % richtig, Zuordnen mindestens 98 % Genauigkeit, die übrigen Schritte mindestens
  95 %. Unter der Hälfte Abdeckung steht das im Urteil; ohne Grundmenge oder ohne Kontoauszug heißt es „nicht belegbar“.
- Sammelkonto (#82): Bucht das Steuerbüro auf ein Sammelkonto („Diverse …“), zählt das als „Steuerbüro uneinheitlich“ (eigener
  Abschnitt im Bericht, nicht in der Quote, aber in der Grundmenge) statt als Abweichung; ein bar bezahlter Beleg auf
  Sammelkonto bleibt „privat bezahlt“.
- Der Bildschirm zeigt nur Urteile, sie dürfen ins Ticket. Zahlen, Namen und Werte stehen nur im Bericht; ein Berichtsordner
  in einem Git-Repo oder unter `daten/` wird abgelehnt (Ausgang 1).
- Liest nur: kein Zugriff auf Archiv, `buchungen.sqlite` oder `bewegungen.sqlite`.

### Übergabe festhalten und Nachlieferung (#108)

`src/belege/uebergaben.py` (`uebergib(k, quartal, jetzt, probe=None)`, aufgerufen von `belege datev-uebergabe` und
vom Dienst über `POST /api/uebergaben`, #110). Spezifikation: [docs/specs/fast/quartal-nachlieferung.md](specs/fast/quartal-nachlieferung.md).

- **Speicher `daten/uebergaben.sqlite`** (Rechte 600, WAL), nur ergänzend; Trigger brechen jedes UPDATE und DELETE mit
  „Übergaben sind unveränderbar“ ab. `uebergabe`: Quartal (`JJJJ-Qn`), Lauf je Quartal ab 1, Art `erst` oder
  `nachlieferung`, Zeitpunkt, Ordner, SHA-256 von `Pruefsummen.txt`, Programmversion. `uebergabe_beleg`: Momentaufnahme
  jeder übergebenen Buchung (Personenkonto, Gegenkonto, Schlüssel, Betrag, Datum, Rechnungsnummer, seit #123 auch die Steuer-Teile in der
  Spalte `teile`, JSON, Vorgabe `'[]'`; ältere Datenbanken werden beim schreibenden Öffnen per `ALTER TABLE` nachgerüstet);
  `sha256` ist über alle Quartale eindeutig, ein Beleg geht höchstens einmal ans Steuerbüro. `uebergabe_zahlung`: Zahlungen ohne Beleg mit Grund. `uebergabe_lieferant` (seit #376, ebenfalls unveränderbar): die in dieser Übergabe als neu genannten Kreditoren (Nummer, Name); ältere Datenbanken bekommen die Tabelle beim schreibenden Öffnen.
- **Ordner `daten/uebergaben/<JJJJ>-Q<n>_<lauf>/`** (Rechte 700), nie überschrieben: gibt es ihn schon, bricht die
  Übergabe ab. Scheitert das Festhalten nach dem Paket, wird genau dieser Ordner wieder entfernt.
- **Delta:** neu sind gebuchte Belege, deren `sha256`, und Zahlungen ohne Beleg (`zuordnung.lies_ohne_beleg`, nach
  Zahlungsdatum), deren `finom_id` noch nicht festgehalten ist; geprüft in `BEGIN IMMEDIATE`. Ohne Neues keine Übergabe.
- **Anleitung:** „Erstes Paket“ bzw. „Nachlieferung Nr. n“ mit der Liste früherer Pakete; Abschnitte zu offenen Belegen,
  Zahlungen ohne Beleg und zu Belegen, deren Buchung nach der Übergabe geändert wurde (nur Hinweis, nicht noch einmal im
  Stapel). Seit #123 gilt auch eine Änderung nur der Steuer-Teile als Änderung, sofern für den Beleg Teile festgehalten
  sind (ohne festgehaltene Teile wird nicht verglichen); die Anleitung nennt dann früher und heute je
  „(Teile: BU 401 119,00 €, BU 402 107,00 €)“. Spec: [docs/specs/fast/uebergaben-steuer-teile.md](specs/fast/uebergaben-steuer-teile.md). Gibt es nur neue Zahlungen ohne Beleg, enthält das Paket nur Anleitung, `Zahlungen_ohne_Beleg.csv` und Prüfsummen.
- **Neue Kreditoren (#376):** Die Anleitung nennt vor dem Stapel die Lieferanten aus `lieferant_neu`, die noch in keiner
  Übergabe genannt sind und deren Nummer nicht schon im Kontoblatt steht; nur ein Hinweis, kein Stammdatensatz
  ([ADR-0044](adr/0044-neue-kreditoren-nur-in-der-anleitung.md), Einzelheiten: [docs/datev-export.md](datev-export.md)).
- **Probe** (`-o ORDNER`): dieselbe Auswahl in den angegebenen neuen Ordner; `uebergaben.sqlite` wird nur gelesen und
  ohne frühere Übergabe gar nicht angelegt. Neue Kreditoren nennt auch die Probe, hält sie aber nicht fest.

### Übersicht je Quartal in BuHa (#109)

Seite „Übergabe“ (`/#uebergabe`, ADR-0013, Entwurf A): Reiter je Quartal, Kästen „Kommt ins Paket“ und „Noch offen“.
Spezifikation: [docs/specs/fast/quartal-uebersicht.md](specs/fast/quartal-uebersicht.md). Knopf und Liste der
Übergaben: siehe #110 unten.

- `uebergaben.quartale(ab, heute)`: vom Quartal von `[zuordnung] ab` (ohne: nur das laufende) bis zum laufenden
  (Europe/Berlin), älteste zuerst; vorgewählt das Vorquartal, wenn es in der Liste steht, sonst das laufende.
- `uebergaben.uebersicht(k, quartal, bis_zahlungen)`: `kommt` ist die Auswahl, die `uebergib` jetzt träfe (nur noch nie
  Übergebenes): Buchungen, davon geprüft (mit Entscheidung, `gebuchte` liefert dazu `geprueft`), Zahlungen ohne Beleg mit
  Grund, Summen der Beträge mit Kreditor (`ausgaben`) bzw. Debitor (`einnahmen`). `offen`: Grund „unsicher“
  (`pruefen`), offene Zahlungen wie in der Aufgabenliste (ab `[zuordnung] ab`, mindestens 7 Tage alt), „mehrere
  Steuersätze“ (`mehrere`, nur ohne sicher erkannte Teile, #98) und alle übrigen Gründe (`andere`, auf der Seite nur bei mehr als 0).
- `GET /api/uebergabe` (angemeldet) antwortet, Beträge in Cent, erfundenes Beispiel:
  `{"quartale": [{"quartal": "2026-4", "jahr": 2026, "nr": 4, "kommt": {"buchungen": 3, "geprueft": 1, "zahlungen": 2,
  "ausgaben": 12050, "einnahmen": 100000}, "offen": {"pruefen": 2, "zahlungen": 1, "mehrere": 1, "andere": 0}}],
  "gewaehlt": "2026-4"}`. Fehlt `buchungen.sqlite`, sind die Buchungszahlen 0; ohne Konfiguration 503 `archiv`,
  unlesbare Datenbank 503 `datenbank` (die Seite zeigt die Fehlerzeile mit „Erneut versuchen“). Nichts wird angelegt:
  `uebergaben.sqlite`, `buchungen.sqlite` und `bewegungen.sqlite` werden nur lesend geöffnet, eine fehlende
  `uebergaben.sqlite` gilt als leer.

### Knopf und Download in BuHa (#110)

Unter den Kästen der Seite „Übergabe“ der Knopf „Paket erzeugen und herunterladen“ für den gewählten Reiter, darunter
„Bisherige Übergaben“ (alle Quartale, neueste zuerst, je Zeile „Herunterladen“). Spezifikation:
[docs/specs/fast/quartal-download.md](specs/fast/quartal-download.md); ADR-0013, ADR-0007 (Download statt Versand).

- `GET /api/uebergabe` liefert zusätzlich `gesperrt` (`true`, solange in `[datev]` Berater- oder Mandantennummer
  fehlen; das Bankkonto sperrt nicht) und `uebergaben` (`uebergaben.liste`: je `nr`, `quartal`, `jahr`, `quartal_nr`,
  `art`, `zeitpunkt`, `buchungen`, `zahlungen`; ohne `uebergaben.sqlite` leer, nichts angelegt).
- `POST /api/uebergaben` `{"quartal": "2026-4"}` (angemeldet): `uebergaben.uebergib` im Hintergrund-Thread mit der Zeit
  des Dienstes (Europe/Berlin); 201 `{"nr", "art", "buchungen", "zahlungen"}`. Quartal nicht in der Reiter-Liste 400
  `quartal`, Nummern fehlen 409 `nummern`, nichts Neues 409 `nichts-neu`, Archiv 503 `archiv`, Datenbank oder Dateien
  503 `datenbank` (dann kein Ordner, kein Eintrag), Abnahme-Instanz 403 `nur-lesen`.
- `GET /api/uebergaben/<nr>/paket` (angemeldet, nur lesend): `uebergaben.paket_zip` prüft zuerst `Pruefsummen.txt` gegen
  die gespeicherte Prüfsumme, jede genannte Datei und dass keine weitere im Ordner liegt (sonst 503 `pruefsumme`); der
  Ordner kommt nur aus `uebergabe.ordner` und muss unter `daten/uebergaben/` liegen. ZIP `Uebergabe_2026-Q4_1.zip` mit dem
  Ordner als oberster Ebene, Dateien ungepackt (`ZIP_STORED`), Zeitstempel aus dem Zeitpunkt der Übergabe: jeder Download
  ist Byte für Byte gleich. Unbekannte Nummer 404 `unbekannt`. Der Service Worker leitet `/api/…` unverändert ins Netz.

## Entscheidungen

Entscheidungen des Betreibers stehen in [adr/](adr/README.md); hier die technischen zum Aufbau.

- **Herkunftsnachweis im Bucket statt in Git.** Ursprünglich war ein Manifest in Git geplant.
  Die Metadaten liegen jetzt je Dokument als eigenes Objekt im gesperrten Bucket – damit sind sie
  genauso unveränderbar wie die Originale, und der tägliche Lauf braucht keine Schreibrechte auf
  das Repository. `daten/manifest.jsonl` ist nur ein lokaler, neu aufbaubarer Index.
- **Nur lesender Gmail-Zugriff.** Kein Labeln, kein Verschieben; doppelte Läufe sind wegen der
  Hash-Prüfung unschädlich. Jeder Lauf sucht ab dem letzten Lauf minus drei Tage.
  Dasselbe gilt für das Firmenpostfach (`belege imap`, `src/belege/eingang/imap.py`, ADR-0035, #255): IMAP über TLS,
  nur EXAMINE und BODY.PEEK[], nichts wird markiert, verschoben oder gelöscht; je Mail dieselben Regeln wie bei Gmail,
  Belege tragen `quelle = "imap"`. Ohne Abschnitt `[imap]` ist der Schritt aus. Unklare Anhänge landen wie bei Gmail
  unter „Aufgaben“ (ansehen, archivieren, weglassen; `belege entscheiden` ebenso), #260.
  Gelesen werden die Ordner aus `[imap] ordner` der Reihe nach, üblich Posteingang und Archivordner (#514). Eine
  verschobene Mail bekommt eine neue Kennung, ihre Prüfsumme bleibt: daran hängen Archiv, Merkliste, Weglass-Liste und
  Urteil, also entsteht nichts doppelt. `imap.hole` findet sie über Eingangstag und Prüfsumme wieder, der nächste Lauf
  trägt den neuen Ort in den offenen Eintrag ein.
- **Format wird bei der Aufnahme erkannt** (ZUGFeRD/Factur-X, XRechnung CII/UBL, Profil). Die
  Kopfdaten der Rechnung werden erst in Phase 2 ausgelesen und *nicht* in die unveränderbaren
  Metadaten geschrieben, damit ein späterer Fehler im Auslesen nicht festgeschrieben ist.
- **Auslesen nach festen Regeln (#20).** `auslesen.py` liefert je Beleg Betrag, Datum, Aussteller,
  Rechnungsnummer und Umsatzsteuer mit Herkunft (`xml` aus der E-Rechnung, `text` aus dem PDF-Text,
  `keine` bei Scans); `pflichtangaben.py` nennt fehlende Angaben nach § 14 Abs. 4 UStG bzw. § 33 UStDV.
  Beides liest nur und schreibt nichts; `werkzeuge/auslesen_messen.py` misst die Regeln gegen ein DATEV-Kontoblatt.
  Die Rechnungsnummer aus Text-PDFs liest auch Nummern mit `/`- oder `-`-Gruppen, ein als Steuerzeichen
  gespeicherter Bindestrich zählt als `-`, und unter einem Tabellenkopf gilt die Spalte darunter (#111).
  Datum und Aussteller aus Text-PDFs (#169): Ein zweideutiges Schrägstrich-Datum (`03/04/2026`) gilt auf Euro-Belegen
  als Tag/Monat, bei `$`/USD als Monat/Tag; ein eindeutiges Schrägstrich-Datum im Text entscheidet (das löst für
  Euro-Belege die Regel „bleibt leer“ aus #59 ab). Ein Monatsname ohne Punkt hinter dem Tag (`05 März 2026`) wird erkannt.
  Der Aussteller wird hinter der Rechtsform gekürzt (zusammengesetzte wie `GmbH & Co. KG` bleiben ganz), weitere
  Rechtsformen sind bekannt (Großschrift, `DAC`, `SASU`, `S.à r.l.`); Frage-, Web-, Mail-, Kennungs- und englische
  Hinweiszeilen gelten nicht als Aussteller.
  Messungen der Trefferquoten in #69 und #111.
- **Buchungsvorschläge nach festen Regeln (#21).** `kontierung.py` lernt zur Laufzeit aus einem DATEV-Kontoblatt
  je Personenkonto Gegenkonten und Steuerschlüssel (nur im Speicher, keine Lieferantennamen im Code) und schlägt
  je Beleg Personenkonto, Gegenkonto und Schlüssel vor, mit „sicher“ oder den Gründen dagegen. Den Schlüssel liest
  es zuerst aus dem Beleg (13b, 19 %, 7 %), sonst aus der Historie. `werkzeuge/kontierung_messen.py` misst die
  Trefferquote ohne Selbsttreffer.
- **Finom über den MCP statt PSD2 (#18, ADR-0007).** Der Server meldet sich selbst beim Finom-MCP an; JSON-RPC von
  Hand über aiohttp statt MCP-SDK, Zugang unter `daten/`, Erneuerung nur im Lauf.
- **Auslieferung von selbst (#51, ADR-0009).** `scripts/auslieferung.sh` läuft alle 5 Minuten auf dem Server, holt `main`,
  liefert nur nach grünen Tests aus (nur fast-forward) und nimmt einen gescheiterten Stand zurück; Ablauf, Pause und
  Stand-Dateien in [betrieb.md](betrieb.md#auslieferung).
- **Rechnung hinter einem Link (#235, ADR-0034).** `eingang/linkabruf.py` lädt einen Rechnungslink (Regel
  `erkennung.rechnungslinks`) mit `http.client` selbst: Weiterleitungen werden selbst verfolgt und jedes Ziel vorher
  aufgelöst und geprüft (nur `https`, nur öffentliche Adressen); die Verbindung geht an die geprüfte IP, Zertifikat und
  SNI gelten dem Namen. `belege gmail` und `belege nachsuchen` übergeben den Abruf an `gmail.importiere`.
  Nur lesender GET ohne Anmeldung, mit Größen- und Zeitgrenze; Abbestell-, Tracking-, Signatur- und Social-Media-Links
  zählen nicht als Rechnungslinks. Erkennt die Belegerkennung die geladene Datei (PDF oder E-Rechnung XML), wird sie
  zusammen mit der Mail archiviert (`<mail_id>/link` und `<mail_id>/mail`). Sonst bleibt die Mail offen mit genauem
  Grund („Rechnung nur im Kundenportal“ bei Anmeldeseite oder 401/403, „Rechnungslink abgelaufen, beim Anbieter
  neu anfordern“ bei 410 (#425, etwa Quittungslinks von Zahlungsdiensten nach 30 Tagen), „Rechnung per Link nicht
  erreichbar“, „Link-Datei: <Grund der Erkennung>“); offene Einträge mit altem Grund bekommen den neuen, weggelassene bleiben
  unverändert. Der Probelauf (`--trocken`) ruft Links lesend ab.
- **Abrufweg je Anbieter (#243, ADR-0036).** Rechnungen, die nicht von selbst ins Belegpostfach kommen, holt der erste
  tragfähige Weg aus der Rangfolge Mail, Link in der Mail, Schnittstelle, Kundenbereich; alle Wege enden in
  `eingang.kern.nimm_auf`. Rangfolge und Anbieterliste: [abrufwege.md](abrufwege.md).
- **Link-Fall beim Archivieren und Zuordnen (#249, ADR-0037).** Archivieren (Knopf, `belege entscheiden --nimm`,
  Konnektor) und Zuordnen (Knopf, Hinweis-Vorschläge, Postfach-Fund) einer Mail mit Rechnungslink laden die Rechnung mit
  derselben Hilfe wie der tägliche Lauf (`gmail.mit_link`, über `vorlage.mit_rechnung`) und legen Datei und Mail ab; der
  Zahlung gehört die Prüfsumme der Datei. Der Abruf läuft in der Sperre des Laufs, vor der Schreib-Transaktion. Lässt
  sich keine Rechnung laden, antwortet der Dienst 422 `{"fehler": "link", "grund": …}` und nichts wird archiviert;
  trägt die Mail selbst Betrag und Nummer, kommt sie wie bisher allein ins Archiv.
- **Link-Rechnungen nachladen (#278).** `belege link-nachladen` (`linkreparatur.py`) holt einmalig die Rechnung zu
  Mails nach, die vor #249 nur als Mail (`quell_id <mail_id>/mail`) archiviert wurden: gleiche Regeln wie der tägliche
  Lauf (`gmail.mit_link`, `gmail.nimm_fund`), Ablage als `<mail_id>/link`, in der Sperre des Laufs. Die Zahlung der Mail
  bekommt über `Speicher.ergaenze_wie` eine zusätzliche Zeile mit der Prüfsumme der Datei (gleicher Betrag, gleiche
  Regel); die Zeile der Mail bleibt, es wird nur eingefügt. Gehört die Datei schon einer anderen Zahlung, wird nichts
  zugeordnet. Ein zweiter Lauf ändert nichts. Seit #438 Teil des täglichen Laufs (nach `imap`, vor `finom`/`zuordnen`, mit `--still`: abgelaufene Links werden nicht täglich neu gemeldet); ein Fehler hält den Lauf nicht an, nimmt aber den Erfolgsstempel.
- **Bewusst nicht automatisch:** Kontierung und Export bestätigt immer ein Mensch.

## Datenmodell (ab Phase 2)

| Tabelle | Wichtige Felder |
|---|---|
| `dokument` | sha256, quelle, quell_id, empfangen_am, mime (= Archiv-Metadaten) |
| `beleg` | id, dokument_sha, art, partner, rechnungsnr, datum, leistungszeitraum, Beträge je Steuersatz, währung, extraktion (xml/ki/manuell), geprüft |
| `transaktion` | finom_id, datum (UTC), betrag (Cent, ausgehend negativ), waehrung, richtung, status, gegenpartei, iban, zweck, kategorie, roh (JSON), erstmals, zuletzt; seit #18 in `daten/bewegungen.sqlite` |
| `zuordnung` | finom_id, sha256, betrag (Cent), regel (`name`/`nummer`, seit #168 auch `eindeutig`, seit #85 auch `nachgereicht`, seit #361 auch `eigenbeleg`, seit #167 `manuell`, seit #140 `sammel-nummer`/`sammel-name`/`teil`, dann mehrere Zeilen je Zahlung bzw. Beleg; Euro je Beleg = `SUM(betrag)`), zeitpunkt, programm; Schlüssel finom_id + sha256, nur Einfügen; seit #19 in `daten/bewegungen.sqlite` |
| `einspruch` | nr, vorgang (hält eine Entscheidung oder neue Zuordnung zusammen), ausloeser (sha256), finom_id (leer: Marke am Beleg), sha256, gilt (0/1), grund, betrag (Cent), regel, z_erledigt (0/1: Zahlung schon beim Lösen anders erledigt), b_vergeben (da auch anderswo vergeben: 1 ein anderes Exemplar der Rechnung, 2 der Beleg selbst), bezug (der Vorgang, den diese Zeile zurücknimmt), zeitpunkt, programm; nur Einfügen (Trigger), je Beleg und Paar gilt die größte nr; seit #375 in `daten/bewegungen.sqlite` |
| `beleg_angaben` | sha256, angaben (JSON aus `auslesen.lies`), programm; Zwischenstand, jederzeit neu erzeugbar, kein Beleg; seit #19 in `daten/bewegungen.sqlite` |
| `vorschlag` | sha256, konto, gegenkonto, schluessel, saetze, stufe, stufe_grund, gruende (JSON, technisch), betrag (Cent), datum, rechnungsnummer, dateiname, format, zeitpunkt, programm; offene werden je Lauf ersetzt; seit #96 in `daten/buchungen.sqlite` |
| `entscheidung` | sha256, art (`bestaetigt`/`geaendert`), konto, gegenkonto, schluessel, zeitpunkt; nur Einfügen; seit #96 in `daten/buchungen.sqlite` |
| `regel` | konto, gegenkonto, schluessel, zeitpunkt, sha256 des auslösenden Belegs; nur Einfügen, die jüngste je Konto gilt; seit #96 in `daten/buchungen.sqlite` |
| `gespraech` | sha256, rolle (`betreiber`/`claude`/`gebucht`/`fehler`), text, vorschlag (JSON mit Nummern und Namen), zeitpunkt, modell; nur Einfügen; seit #459 in `daten/buchungen.sqlite` |
| `konto_name`, `beleg_text` | Kontonamen aus dem Kontoblatt (je Lauf erneuert) bzw. Belegtext je sha256; Zwischenstände; seit #96 in `daten/buchungen.sqlite` |
| `buchung` | quartal, umsatz, soll/haben, konto, gegenkonto, bu, belegdatum, belegfeld1, text, beleg_guid, status, export_id |
| `export` | quartal, sha256_csv, sha256_zip, erstellt_am |
