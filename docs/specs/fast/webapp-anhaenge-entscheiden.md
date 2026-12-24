# Mini-Spec: Web-App „BuHa“, offene Anhänge entscheiden

Issue: #13 (Epic #34, Gesamtauftrag #25). Workflow: `webapp-anhaenge-entscheiden`, Fast Track.

## Problem und Ziel

Anhänge, die das Programm nicht sicher als Beleg erkennt, landen in der Merkliste (`zustand.json`, „anhaenge“). Heute legt der tägliche Lauf sie in einem Sammel-Issue ab, entschieden wird nur auf dem Server mit `belege entscheiden`. Nach diesem Schritt zeigt BuHa unter „Aufgaben“ jeden offenen Anhang mit Absender, Betreff, Datum und Grund; der Betreiber sieht ihn an und entscheidet „Archivieren“ oder „Weglassen“, mit derselben Wirkung wie `belege entscheiden --nimm` bzw. `--weglassen`. Das Sammel-Issue entfällt.

## Grundlage

- Betreiber-Entscheidung 22.12.2026 (Issue #13, Kommentar „Entscheidung des Betreibers (22.12.2026)“): **Entwurf A** „Liste und Anhang nebeneinander“; Sammel-Issue entfällt **jetzt** mit #13 (bis #14 sind offene Anhänge nur in der lokal gestarteten Web-App sichtbar, bewusst in Kauf genommen); „Rückgängig“ nach Weglassen: **ja**. Verworfen: Alternative B (Karten).
- Bestehende Bausteine, nichts neu erfinden: `vorlage` (Merkliste: `mit_stand`, `lasse_weg`, `OFFEN`/`WEGLASSEN`), `gmail.verbinde`, `gmail.hole`, `gmail.nimm_fund` (wie `cli._nimm_vorgemerkte`), `kern.lade_zustand`/`speichere_zustand`, `formate.erkenne`, `dienst._datei_koepfe`, die Sperre `dienst.schutz` (Anmeldung, Herkunftsprüfung für POST, `no-store`), Seitenleiste und Liste-plus-Detail aus #12.

## Scope

App-Code rund 240 Zeilen in fünf Dateien:

| Datei | Änderung |
|---|---|
| `src/belege/dienst.py` | `/api/aufgaben` füllt den Stapel aus der Merkliste; neue Wege Anhang ansehen, archivieren, weglassen, rückgängig; Sperre gegen den täglichen Lauf |
| `src/belege/vorlage.py` | `zurueck(zustand, h)` (Weglassen aufheben) und `archiviere(zustand, h, service, archiv, index_pfad)` (Kern von `cli._nimm_vorgemerkte`, dort dann aufgerufen; keine Verhaltensänderung der CLI) |
| `src/belege/web/index.html` | Bereich Aufgaben: Einleitung, Liste „Offene Anhänge“, Detail „Offener Anhang“, Leiste „Weggelassen“ |
| `src/belege/web/app.js` | Stapel laden, Zahl an „Aufgaben“, wählen, ansehen, archivieren, weglassen, rückgängig, Fehlermeldungen |
| `src/belege/texte_de.py` | neue Wortlaute (Tabelle unten) |

Dazu: `src/belege/cli.py` (`_nimm_vorgemerkte` ruft `vorlage.archiviere`, rund −8 Zeilen), `src/belege/web/app.css` nur für Grund-Marke und Leiste „Weggelassen“, soweit die Klassen aus #12 nicht reichen. Betrieb: `scripts/taeglicher-lauf.sh` verliert `melde_offene` (nur Löschen). Doku: `docs/einrichtung.md` (Abschnitt 6), `docs/verfahrensdokumentation.md` (Entscheiden in BuHa, `belege entscheiden` bleibt als Notweg), README. Tests (zählen nicht): `tests/test_dienst.py`, `tests/test_oberflaeche.py`, `tests/test_taeglicher_lauf.py`, `tests/test_vorlage.py` bzw. bestehende CLI-Tests; der Gmail-Zugang wird in Tests durch eine Attrappe ersetzt, nie das echte Postfach.

Nicht dabei: Belege ändern oder löschen, Adresse im Netz (#14), Entscheidung über „Mails ohne passenden Anhang“.

## Festlegungen

**Gmail-Zugang im Dienst.** `app_bauen(einstellungen, jetzt, konfig=None, postfach=None)`: `postfach` ist eine Funktion ohne Argument, die den Gmail-Dienst liefert; Vorgabe `gmail.verbinde(konfig.gmail_credentials, konfig.gmail_token, browser=False)`. Aufbau erst beim ersten Bedarf (Ansehen oder Archivieren), nicht beim Start. Alle Gmail- und Archivaufrufe laufen in `asyncio.to_thread`. Scheitert die Verbindung oder antwortet Gmail mit einem Fehler (außer „nicht gefunden“), antwortet der Weg 503 `{"fehler": "postfach"}`.

**Sperre gegen den täglichen Lauf.** Jede Änderung der Merkliste (archivieren, weglassen, rückgängig) nimmt dieselbe Sperre wie `scripts/taeglicher-lauf.sh`: `fcntl.flock(LOCK_EX | LOCK_NB)` auf `<Ordner von zustand_pfad>/lauf.lock` (`daten/lauf.lock`). Ist sie belegt: 409 `{"fehler": "lauf"}`, nichts geändert. Innerhalb der Sperre wird `zustand.json` frisch gelesen, geändert und gespeichert. Ansehen nimmt keine Sperre und ändert nichts.

**`GET /api/aufgaben`.** Ohne Konfiguration wie bisher `{"stapel": []}`. Sonst je offenem Eintrag der Merkliste (`stand == "offen"`): `sha256`, `grund`, `dateiname`, `datum` (JJJJ-MM-TT), `von`, `betreff`; sortiert nach `datum` absteigend, bei Gleichstand `sha256`. Weggelassene erscheinen nicht. Keine `mail_id`/`teil_id`, keine Pfade.

**`GET /api/aufgaben/{sha256}/datei`** („Anhang ansehen“). `sha256` muss 64 Kleinbuchstaben-Hexzeichen und ein offener Eintrag sein, sonst 404. Holt den Anhang mit `gmail.hole(service, mail_id, sha256)`; gibt es ihn im Postfach nicht mehr: 410 `{"fehler": "weg"}`. Antwort: die Bytes unverändert, Köpfe nach denselben Regeln wie `/api/belege/{sha256}/datei` (Format aus `formate.erkenne(daten, dateiname)`), also PDF und JPEG/PNG inline mit `default-src 'none'; frame-ancestors 'none'`, XML als `text/plain` mit `sandbox`, sonst Herunterladen. Archiviert wird nichts, die Merkliste bleibt unverändert.

**`POST /api/aufgaben/{sha256}/archivieren`.** Nur offene Einträge, sonst 404. Wirkt wie `belege entscheiden --nimm`: `gmail.hole` → `gmail.nimm_fund` ins Archiv aus `config.toml` mit `index_pfad` → Eintrag aus der Merkliste entfernen → speichern. Antwort 200 `{"ok": true}`. Anhang im Postfach weg: 410 `{"fehler": "weg"}`, Eintrag bleibt offen (wie die CLI). Archiv nicht erreichbar: 503 `{"fehler": "archiv"}`, Eintrag bleibt offen. Liegt die Datei schon im Archiv, gilt das als Erfolg (wie die CLI). Das Archiv wird nur ergänzt, nie geändert (GoBD; `nimm_auf` schreibt einmalig).

**`POST /api/aufgaben/{sha256}/weglassen`.** Nur offene Einträge, sonst 404. Wirkt wie `--weglassen`: `vorlage.lasse_weg`, speichern. Antwort 200 `{"ok": true}`. Der Lauf legt den Anhang danach nie wieder vor.

**`POST /api/aufgaben/{sha256}/zurueck`** („Rückgängig“). Nur Einträge mit `stand == "weglassen"`, sonst 404. Setzt `stand` auf `offen` und entfernt `entschieden_am`, speichern. Antwort 200 `{"ok": true}`. Der Server begrenzt das zeitlich nicht; die Oberfläche bietet es nur direkt nach dem Weglassen an.

Alle POST-Wege prüfen Anmeldung und Herkunft über `schutz` (fremde `Origin` → 403).

**Aufgaben, Desktop (ab 900 px, Entwurf A).** In der Seitenleiste an „Aufgaben“ die Zahl der offenen Anhänge (ohne offene keine Zahl). Oben der Satz „Diese Anhänge hat das Programm nicht sicher als Beleg erkannt. Entscheide, ob sie ins Archiv kommen.“ Mitte die Liste „Offene Anhänge“ mit „3 Anhänge“ bzw. „1 Anhang“; je Zeile Absender (Anzeigename aus `von` ohne Adresse in spitzen Klammern, ohne `von` der Dateiname), darunter Betreff, rechts Datum „18.12.“ und die Grund-Marke (Text von `grund` bis zum ersten Komma). Beim Öffnen ist der oberste gewählt; Zeilen sind Knöpfe, per Tastatur erreichbar. Rechts „Offener Anhang“: Absender als Titel, Betreff, Knopf „Anhang ansehen“ (Verweis auf `/api/aufgaben/<sha256>/datei`, `target="_blank" rel="noopener"`) mit dem Hinweis „Öffnet den Anhang aus dem Postfach in einem neuen Fenster. Archiviert wird dabei nichts.“, dann „Warum offen“ (voller Grund), „Eingegangen“ („18.12.2026“), „Von“ (voller Kopf), „Betreff“, „Datei“; darunter „Archivieren“ (Hauptknopf) und „Weglassen“, beide mindestens 44 px hoch, und der Hinweis „Archivieren legt die Datei unveränderbar ins Archiv. Weglassen heißt: kein Beleg, der Anhang erscheint nicht wieder.“

**Nach einer Entscheidung.** Während der Anfrage sind beide Knöpfe gesperrt. Bei Erfolg verschwindet der Anhang aus der Liste, die Zahl sinkt, der nächste Anhang ist gewählt. Nach „Weglassen“ erscheint die Leiste „Weggelassen: <dateiname> · Rückgängig“; sie bleibt bis zur nächsten Entscheidung oder bis zum Verlassen der Ansicht. „Rückgängig“ ruft `zurueck` und lädt die Liste neu, der Anhang steht wieder darin. Nach „Archivieren“ erscheint kurz „Archiviert: <dateiname>“ (ohne Rückgängig; das Archiv ist unveränderbar). Ist nichts mehr offen: „Alles erledigt“ / „Im Moment wartet nichts auf dich.“ (wie bisher).

**Fehler** (Meldung im Detailbereich, Anhang bleibt gewählt): 409 „Der tägliche Lauf arbeitet gerade. Versuche es in ein paar Minuten noch einmal.“; 410 „Diesen Anhang gibt es im Postfach nicht mehr.“; 503 `postfach` „Das Postfach ist gerade nicht erreichbar.“; 503 `archiv` „Das Archiv ist gerade nicht erreichbar.“ (vorhanden); Netz: „Keine Verbindung.“ mit „Erneut versuchen“ (vorhanden); 404: Liste neu laden; 401: Anmeldung wie bisher.

**Schmale Bildschirme (unter 900 px).** Wie Belege: erst die Liste, ein Tipp zeigt den Anhang allein mit „Zurück zur Liste“; kein waagerechtes Rollen bei 390 px.

**Täglicher Lauf.** `melde_offene` und jeder `gh`-Aufruf entfallen; der Lauf holt weiter Belege, prüft am Monatsersten und setzt den Stempel nur bei vollem Erfolg. Ein noch offenes Sammel-Issue (derzeit keins) wird bei der Auslieferung von Hand geschlossen.

Sichtbare Texte, wörtlich (neu in `texte_de.py`; „Aufgaben“, „Alles erledigt“, „Im Moment wartet nichts auf dich.“, „Keine Verbindung.“, „Erneut versuchen“, „Das Archiv ist gerade nicht erreichbar.“, „Von“, „Betreff“, „Datei“, „Eingegangen“, „Zurück zur Liste“ gibt es schon):

| Schlüssel | Wortlaut |
|---|---|
| `aufgaben.einleitung` | Diese Anhänge hat das Programm nicht sicher als Beleg erkannt. Entscheide, ob sie ins Archiv kommen. |
| `anhaenge.titel` | Offene Anhänge |
| `anhaenge.anzahl.eins` | 1 Anhang |
| `anhaenge.anzahl.viele` | {n} Anhänge |
| `anhang.titel` | Offener Anhang |
| `anhang.ansehen` | Anhang ansehen |
| `anhang.ansehen.hinweis` | Öffnet den Anhang aus dem Postfach in einem neuen Fenster. Archiviert wird dabei nichts. |
| `anhang.grund` | Warum offen |
| `anhang.archivieren` | Archivieren |
| `anhang.weglassen` | Weglassen |
| `anhang.hinweis` | Archivieren legt die Datei unveränderbar ins Archiv. Weglassen heißt: kein Beleg, der Anhang erscheint nicht wieder. |
| `anhang.weggelassen` | Weggelassen: {datei} |
| `anhang.rueckgaengig` | Rückgängig |
| `anhang.archiviert` | Archiviert: {datei} |
| `anhang.fehler.lauf` | Der tägliche Lauf arbeitet gerade. Versuche es in ein paar Minuten noch einmal. |
| `anhang.fehler.weg` | Diesen Anhang gibt es im Postfach nicht mehr. |
| `anhang.fehler.postfach` | Das Postfach ist gerade nicht erreichbar. |

## Acceptance Criteria

- **AC-1:** Given eine Merkliste mit zwei offenen und einem weggelassenen erfundenen Anhang / When ein angemeldeter Abruf `GET /api/aufgaben` kommt / Then enthält `stapel` genau die zwei offenen, neueste zuerst, mit genau den Feldern `sha256`, `grund`, `dateiname`, `datum`, `von`, `betreff` und `no-store`; ohne Anmeldung 401, ohne Konfiguration `{"stapel": []}`.
- **AC-2:** Given ein offener Anhang, den die Gmail-Attrappe liefert / When `GET /api/aufgaben/<sha256>/datei` angemeldet abgerufen wird / Then sind die Bytes identisch (gleiche SHA-256), PDF kommt inline als `application/pdf` mit `nosniff` und `no-store`, die Merkliste und das Archiv bleiben unverändert; unbekannte, weggelassene oder falsch geformte Kennungen ergeben 404, ein im Postfach verschwundener Anhang 410.
- **AC-3:** Given ein offener Anhang / When angemeldet `POST …/archivieren` mit richtiger Herkunft kommt / Then liegt die Datei mit ihrer Prüfsumme und Gmail-Herkunft im Archiv und im Index, der Eintrag ist aus der Merkliste entfernt und `GET /api/aufgaben` zeigt ihn nicht mehr, genau wie nach `belege entscheiden --nimm`.
- **AC-4:** Given ein offener Anhang / When angemeldet `POST …/weglassen` kommt / Then steht er in `zustand.json` mit `stand` „weglassen“ und `entschieden_am`, ist nicht mehr im Stapel, nichts kommt ins Archiv, und ein folgender `belege gmail`-Lauf mit demselben Anhang legt ihn nicht wieder vor.
- **AC-5:** Given ein gerade weggelassener Anhang / When `POST …/zurueck` kommt / Then ist er wieder offen und im Stapel; für offene oder unbekannte Kennungen antwortet `zurueck` 404.
- **AC-6:** Given die Datei `lauf.lock` ist von einem anderen Vorgang gesperrt / When archivieren, weglassen oder zurueck aufgerufen wird / Then antwortet der Dienst 409 `{"fehler": "lauf"}` und `zustand.json` sowie das Archiv sind unverändert.
- **AC-7:** Given die Gmail-Attrappe meldet den Anhang als verschwunden bzw. die Verbindung scheitert / When archiviert wird / Then antwortet der Dienst 410 `weg` bzw. 503 `postfach`, der Eintrag bleibt offen, das Archiv unverändert; POST ohne Anmeldung ergibt 401, mit fremder Herkunft 403.
- **AC-8:** Given angemeldet bei 1440 px mit drei offenen Anhängen / When man „Aufgaben“ öffnet / Then zeigt die Seitenleiste „Aufgaben“ mit der Zahl 3, darüber die Einleitung, die Liste „Offene Anhänge“ mit „3 Anhänge“ und Zeilen aus Absender, Betreff, Datum und Grund-Marke, rechts der oberste Anhang mit „Anhang ansehen“, „Warum offen“, „Eingegangen“, „Von“, „Betreff“, „Datei“, „Archivieren“, „Weglassen“ und dem Hinweis, alles im festgelegten Wortlaut.
- **AC-9:** Given ein gewählter Anhang / When man „Anhang ansehen“ klickt / Then öffnet sich ein neues Fenster mit `/api/aufgaben/<sha256>/datei`, dessen Inhalt Byte für Byte dem Anhang entspricht, und die Liste ist unverändert.
- **AC-10:** Given drei offene Anhänge / When man beim ersten „Weglassen“ klickt / Then verschwindet er, die Zahl zeigt 2, der nächste ist gewählt, die Leiste „Weggelassen: <dateiname> · Rückgängig“ erscheint; ein Klick auf „Rückgängig“ bringt ihn zurück in die Liste und die Zahl auf 3.
- **AC-11:** Given ein offener Anhang / When man „Archivieren“ klickt / Then verschwindet er aus der Liste, „Archiviert: <dateiname>“ erscheint, und unter „Belege“ steht er als archivierter Beleg; nach dem letzten offenen Anhang steht „Alles erledigt“.
- **AC-12:** Given der Dienst antwortet auf archivieren mit 409, 410 bzw. 503 `postfach` / When man „Archivieren“ klickt / Then erscheint die jeweils festgelegte Meldung im Detailbereich, der Anhang bleibt gewählt und in der Liste, und während der Anfrage sind beide Knöpfe gesperrt.
- **AC-13:** Given ein Fenster von 390 px Breite / When man „Aufgaben“ öffnet und einen Anhang antippt / Then erst nur die Liste, dann nur der Anhang mit „Zurück zur Liste“, ohne waagerechtes Rollen.
- **AC-14:** Given der tägliche Lauf mit offenen Anhängen in der Merkliste / When `scripts/taeglicher-lauf.sh` läuft / Then ruft er kein `gh` mehr auf, archiviert wie bisher und setzt den Erfolgsstempel.
- **AC-15:** Given der Textkatalog / When die Prüfung der Oberfläche läuft / Then stehen alle neuen Wortlaute nur in `texte_de.py`, die Seite lädt nichts von fremden Adressen, die neuen Flächen halten hell und dunkel mindestens 4,5:1 Kontrast, und Cache-API sowie Speicher des Browsers enthalten keine Anhangdaten.

## Was darf sich nicht ändern

- Das Archiv wird nur ergänzt (archivieren), nie geändert oder gelöscht (GoBD); Ansehen schreibt nichts.
- `belege entscheiden` (Auflisten, `--nimm`, `--weglassen`) verhält sich wie bisher; seine Tests bleiben grün.
- Anmeldung, Belege-Ansicht, Hinweis „Neue Version verfügbar“ und `sw.js` verhalten sich wie bisher; `/api/aufgaben…` geht nicht in den Vorrat des Helfers.
- Ohne Anmeldung gibt kein Weg Anhangdaten preis; der Dienst lauscht weiter nur auf 127.0.0.1.
- Der tägliche Lauf setzt den Erfolgsstempel weiter nur bei vollem Erfolg.

## Manuelle Test-Schritte

Keine; alles prüfen Tests (Unit-Tests im Dienst mit Gmail-Attrappe und lokalem Archiv unter `tmp_path`, Oberflächentests mit Playwright in Chromium und WebKit bei 1440 px und 390 px), dazu der Durchlauf als Nutzer im lokal gestarteten Dienst mit erfundenen Anhängen (`/60-validate`).

## Test Plan

Inline während der Umsetzung, jeweils zuerst rot, dann grün:

- [ ] `test_dienst.py`: Stapel, Felder, Reihenfolge, 401, ohne Konfiguration (AC-1)
- [ ] `test_dienst.py`: Anhang ansehen, Bytes, Köpfe, 404/410, nichts geändert (AC-2)
- [ ] `test_dienst.py`: archivieren wie CLI, Archiv und Index (AC-3); weglassen und Folgelauf (AC-4); zurueck (AC-5)
- [ ] `test_dienst.py`: Sperre belegt → 409, nichts geändert (AC-6); 410, 503, 401, 403 (AC-7)
- [ ] `test_oberflaeche.py`: Ansicht, Zahl, Wortlaute (AC-8), Ansehen (AC-9), Weglassen und Rückgängig (AC-10), Archivieren bis „Alles erledigt“ (AC-11), Fehler (AC-12), 390 px (AC-13)
- [ ] `test_taeglicher_lauf.py`: kein `gh`, Stempel (AC-14)
- [ ] Katalog-, Fremdadressen-, Kontrast- und Speichertests um die neuen Teile erweitert (AC-15)
- [ ] bestehende CLI-Tests zu `entscheiden` grün nach dem Umbau auf `vorlage.archiviere`

## Definition of Done

- Alle AC durch die Tests oben belegt, Unit- und Oberflächentests grün (Chromium und WebKit), CI grün.
- Durchlauf als Nutzer im lokal gestarteten Dienst mit erfundenen Anhängen bei 1440 px und 390 px, Bilder hell im Issue #13.
- Täglicher Lauf auf dem Server mit dem neuen Skript ausgeliefert; Doku (Einrichtung, Verfahrensdokumentation, README) aktualisiert.
