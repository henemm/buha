---
entity_id: webapp-anmeldeseite
type: module
created: 2026-12-22
updated: 2026-12-22
status: draft
version: "1.0"
tags: [web, anmeldung, oberflaeche, mail]
---

# Web-App BuHa: Anmeldeseite, Abmelden und gestaltete Code-Mail

Issue: #32 (Epic #33, Gesamtauftrag #25). Workflow: `webapp-anmeldeseite`. Vorgänger: #11 (`docs/specs/web/webapp-anmeldung.md`).

## Approval

- [ ] Approved

## Purpose

Nach #11 gibt der Dienst ohne Anmeldung keine Daten heraus, aber im Browser gibt es noch keine Seite, auf der man den Code anfordern und eingeben kann. Dieser Schritt bringt sie: Ohne Sitzung zeigt die Web-App BuHa die Anmeldeseite (Entwurf A „wie die App“) statt der Aufgabenliste, Adresse und Code aus der Mail führen in die Aufgabenliste, oben rechts beendet „Abmelden“ die Sitzung, und die Mail mit dem Code kommt neben dem reinen Text auch gestaltet an.

## Source

- **File:** `src/belege/web/index.html`, `src/belege/web/app.js`, `src/belege/web/app.css`, `src/belege/texte_de.py`, `src/belege/anmeldung.py`
- **Identifier:** `holen`, `senden`, `ansicht`, `aufgabenLaden` (app.js); `anmeldung.versenden`, `anmeldung.mail_html`

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| #11 `webapp-anmeldung` | spec | Schnittstelle `POST /api/anmeldung/code`, `pruefen`, `abmelden`, Sperre (401 `{"fehler": "anmeldung"}`), Grenzen (429), Cookie; bleibt unverändert |
| `texte_de` | module | Alle neuen Wortlaute stehen nur im Katalog (`/api/texte/de`, frei abrufbar) |
| `sw.js` (#27) | module | Bleibt unverändert; Gerüst und Katalog kommen weiter aus dem Vorrat, `/api/aufgaben` und `/api/anmeldung/…` nie |
| `email.message.EmailMessage`, `html` (Standardbibliothek) | library | Mail als `multipart/alternative`; Texte für die gestaltete Fassung mit `html.escape` |
| Playwright (Chromium, WebKit), `pytest-asyncio` | test | Browser-Tests gehen den ganzen Weg über die Ansicht (vorhanden, keine neue Abhängigkeit) |
| `tests/conftest.py` (`buha`, `Uhr`, `code_aus`, `aiohttp_unused_port`) | test | Mail-Datei, Code aus der Mail, freier Port, einstellbare Uhr |
| #14, #16 | issue | Nicht dabei: Betrieb unter eigener Adresse, Anmeldung für Claude |

## Scope

- **Affected Files:**
  - `src/belege/web/index.html` (ca. 25 Zeilen): Ansicht „Anmeldung“ mit zwei Formularen (Schritt 1 Adresse, Schritt 2 Code), Meldungszeile, Knopf „Abmelden“ in der Kopfzeile; keine sichtbaren Texte, nur `data-t`
  - `src/belege/web/app.js` (ca. 70 Zeilen): `holen` unterscheidet 401 von „keine Verbindung“, `senden` für die drei Anmelde-Aufrufe, Umschalten der Ansichten, Zwischenspeicher des Schritts „Code eingeben“, Abmelden
  - `src/belege/web/app.css` (ca. 25 Zeilen): Formularfelder, Knöpfe, Meldungszeile, Verweise, Knopf „Abmelden“ (Farben und Schriften aus den vorhandenen Variablen)
  - `src/belege/texte_de.py` (ca. 14 Zeilen): 13 neue Wortlaute
  - `src/belege/anmeldung.py` (ca. 25 Zeilen): `mail_html(code)`, `versenden` baut `multipart/alternative` und hängt `html` an die Zeile der Mail-Datei
  - Tests (zählen nicht zum Umfang): `tests/test_anmeldeseite.py` (neu, Browser, Chromium und WebKit), `tests/test_anmeldung.py` (Mail), `tests/test_dienst.py` (Katalog), `tests/test_oberflaeche.py` (`test_11_ac15_ohne_anmeldung_keine_daten` angepasst)
  - Doku (zählt nicht zum Umfang): `docs/architektur.md`, Abschnitt „Anmeldung per Code (#11)“: Ansicht, Zwischenspeicher, Mail als zwei Fassungen
- **Estimated Changes:** ca. 150 Zeilen App-Code in 5 Dateien (Grenze je Änderung: 4 bis 5 Dateien, ±250 Zeilen, Funktionen höchstens 50 Zeilen).
- **Nicht dabei:** Der Schutz selbst (Code, Grenzen, Sperre der Daten; #11), die Anmeldung für Claude (#16), der Betrieb unter eigener Adresse (#14), „überall abmelden“. Unverändert bleiben `sw.js`, `dienst.py`, `cli.py` und die Schnittstelle.

## Implementation Details

Grundlage: Issue #32 (vom Betreiber am 22.12.2026 freigegeben, alle Wortlaute wörtlich).

**Ansichten.** `app.js` kennt zwei Ansichten, die es mit `hidden` umschaltet: die Aufgabenliste (wie bisher, mit „Abmelden“ oben rechts) und die Anmeldung mit den Schritten 1 und 2 (je ein `<form>`, damit die Eingabetaste und der Knopf dasselbe tun). Die Kopfzeile („Marke“ plus Überschrift) ist für beide Ansichten dieselbe, nur der Text der Überschrift wechselt (Schritt 1 „Anmelden“, Schritt 2 „Code eingeben“, Liste „Aufgaben“). Feld und Knopf stehen oben direkt unter der Kopfzeile, nicht in der Mitte, damit sie am iPhone bei offener Tastatur sichtbar bleiben (Entwurf A; verworfen: B „Karte in der Mitte“). Feld Adresse: `type="email"`, `autocomplete="email"`, `autocapitalize="none"`. Feld Code: `inputmode="numeric"`, `autocomplete="one-time-code"` (das iPhone kann den Code aus der Mail vorschlagen), `maxlength` 12 (Leerraum wird vom Dienst entfernt). Der Knopf ist deaktiviert, solange sein Feld leer ist, und während eines Aufrufs (kein Doppelabsenden).

**401 versus keine Verbindung in `holen()`.** `holen(pfad)` wirft bei Status 401 einen eigenen Fehler `NichtAngemeldet`, bei jedem anderen Status (auch 5xx) und bei einem Netzfehler (`fetch` wirft) einen gewöhnlichen Fehler. `aufgabenLaden` unterscheidet beides: `NichtAngemeldet` zeigt die Anmeldung (Schritt nach Zwischenspeicher, siehe unten), jeder andere Fehler wie bisher die Fehlerzeile „Keine Verbindung.“ mit „Erneut versuchen“. Wer ohne Netz startet (Gerüst aus dem Vorrat, #27), sieht deshalb weiter „Keine Verbindung.“ und nicht die Anmeldeseite; mit Netz und ohne Sitzung kommt die Anmeldeseite. Der Katalog `/api/texte/de` ist frei, die Wortlaute stehen auch vor der Anmeldung bereit. Für die drei Anmelde-Aufrufe gibt es `senden(pfad, körper)` (`POST`, JSON, Browser sendet `Origin` selbst); es gibt den Status zurück und wirft nur bei einem Netzfehler.

**Zwischenspeicher des Schritts „Code eingeben“.** Nach dem Anfordern (Antwort 200) schreibt die App unter dem Schlüssel `buha-anmeldung` im `localStorage` des Geräts das Objekt `{adresse, bis}` mit `bis` = jetzt + 10 Minuten (Millisekunden der Gerätuhr). Sonst nichts: weder der Code noch ein Token noch ein Cookie-Wert. Beim Start und bei jedem Wechsel in die Anmeldung gilt: Steht ein Eintrag da und ist `bis` noch nicht erreicht, zeigt die App Schritt 2 (so übersteht der Schritt ein Neuladen und den Wechsel in die Mail-App am iPhone, auch wenn iOS die App im Hintergrund beendet); fehlt der Eintrag, ist er abgelaufen oder kein lesbares Objekt, wird er gelöscht und Schritt 1 gezeigt. Der Eintrag wird auch gelöscht bei erfolgreicher Anmeldung, bei „Andere Adresse“ und bei „Abmelden“. „Neuen Code schicken“ schreibt ihn mit neuem `bis` neu. Ist `localStorage` nicht nutzbar (wirft), arbeitet die App ohne Zwischenspeicher weiter: Schritt 2 überlebt dann kein Neuladen, sonst ändert sich nichts.

**Ablauf.**
1. Schritt 1: Adresse eingeben, „Code per Mail schicken“: `senden('/api/anmeldung/code', {adresse})`. Den Zwischenspeicher schreibt die App vor dem Aufruf und stellt bei jeder anderen Antwort als 200 (429, Netzfehler, sonstiger Status) den vorigen Stand wieder her; bei 200 zeigt sie Schritt 2 (für hinterlegte und fremde Adresse gleich; die App erfährt den Unterschied nicht). Der Hinweis setzt die eingegebene Adresse (mit `textContent`, nie als HTML) an die Stelle `{adresse}`.
2. Schritt 2: Code eingeben, „Anmelden“: `senden('/api/anmeldung/pruefen', {adresse, code})` mit der Adresse aus dem Zwischenspeicher. Bei 200 Zwischenspeicher löschen, Aufgabenliste laden (Cookie setzt der Dienst; die App liest es nie). Bei 401 die Zeile mit dem Wortlaut `anmeldung.fehler.code`, das Codefeld wird geleert, Schritt 2 bleibt.
3. „Neuen Code schicken“: wie Schritt 1 mit der Adresse aus dem Zwischenspeicher; Bei 200 Codefeld leeren, Fehlerzeile weg, Ablauf neu. „Andere Adresse“: Zwischenspeicher löschen, Schritt 1 mit leerem Feld.
4. Bei 429 auf `code` zeigt die Meldungszeile den Wortlaut `anmeldung.fehler.zuviele` (der Dienst liefert ihn auch im Körper; die App nimmt den Wortlaut aus dem Katalog), die Ansicht bleibt wie sie ist (der Zwischenspeicher wird dann weder geschrieben noch verlängert).
5. Jede Meldung verschwindet bei der nächsten Eingabe oder dem nächsten Aufruf.

**Netz weg und andere Fehler bei den Anmelde-Aufrufen.** Wirft `senden` (Netz weg) oder antwortet der Dienst mit einem anderen Status als 200, 401, 429, zeigt die Meldungszeile den vorhandenen Wortlaut `fehler.verbindung` („Keine Verbindung.“); Eingaben und Schritt bleiben, nichts wird gespeichert, der Knopf ist wieder bedienbar, erneutes Tippen versucht es noch einmal. Es entsteht kein neuer Wortlaut.

**Abmelden.** In der Aufgabenliste (auch in deren Fehlerzeile) steht oben rechts in der Kopfzeile der Knopf „Abmelden“; in der Anmeldung ist er nicht sichtbar. Tippen: `senden('/api/anmeldung/abmelden', {})`. Bei 200 (der Dienst löscht Sitzung und Cookie; andere Geräte bleiben angemeldet) löscht die App den Zwischenspeicher und zeigt Schritt 1 mit leerem Feld; die Aufgabenliste wird nicht mehr abgerufen, ein Neuladen zeigt weiter Schritt 1 (`/api/aufgaben` antwortet 401). Scheitert der Aufruf (Netz weg), bleibt die Sitzung bestehen: die App ruft `aufgabenLaden` auf, was mit Netzfehler die Fehlerzeile „Keine Verbindung.“ zeigt und sonst die Liste unverändert lässt; erneutes Tippen auf „Abmelden“ versucht es noch einmal. Läuft die Sitzung ab oder wird sie auf einem anderen Weg beendet, antwortet `/api/aufgaben` mit 401, und „Erneut versuchen“ führt zur Anmeldeseite.

**Neue Wortlaute** in `texte_de.py` (vom Betreiber freigegeben am 22.12.2026, Issue #32, wörtlich; die Schlüssel sind Vorschläge der Spec; sie stehen nur im Katalog, nicht in `index.html`, `app.js`, `anmeldung.py`):

| Schlüssel | Wortlaut |
|---|---|
| `anmeldung.adresse.titel` | Anmelden |
| `anmeldung.adresse.einleitung` | Mit deiner E-Mail-Adresse. Du bekommst einen Code per Mail, ein Passwort brauchst du nicht. |
| `anmeldung.adresse.label` | E-Mail-Adresse |
| `anmeldung.adresse.platzhalter` | name@beispiel.de |
| `anmeldung.adresse.knopf` | Code per Mail schicken |
| `anmeldung.code.titel` | Code eingeben |
| `anmeldung.code.hinweis` | Gehört {adresse} zu BuHa, kommt gleich eine Mail mit einem sechsstelligen Code. Er gilt 10 Minuten. |
| `anmeldung.code.label` | Code aus der Mail |
| `anmeldung.code.knopf` | Anmelden |
| `anmeldung.code.spam` | Keine Mail da? Schau im Spam-Ordner nach. |
| `anmeldung.code.neu` | Neuen Code schicken |
| `anmeldung.code.andere` | Andere Adresse |
| `aufgaben.abmelden` | Abmelden |

Die zwei Fehler („Der Code stimmt nicht oder ist abgelaufen. Bitte einen neuen anfordern.“, „Zu viele Codes in kurzer Zeit. Bitte in einer Viertelstunde noch einmal versuchen.“) stehen seit #11 im Katalog (`anmeldung.fehler.code`, `anmeldung.fehler.zuviele`) und werden wiederverwendet. Der Stand der App (`STAND_DER_APP`) ändert sich durch die neuen Dateistände einmal; die Karte „Neue Version verfügbar“ erscheint einmal: gewollt. `sw.js` bleibt unverändert (seine Dateiliste nennt `/`, `/app/app.js`, `/app/app.css` und `/api/texte/de` schon; die Anmeldeseite ist Teil von `index.html`, daher gibt es keine neue Datei).

**Mail als `multipart/alternative`.** `versenden` baut die Nachricht mit `set_content(text)` (reiner Text, unverändert wie in #11: Betreff, Absender, Empfänger, Wortlaut Zeile für Zeile) und `add_alternative(html, subtype="html")`; UTF-8. Reihenfolge der Teile: erst `text/plain`, dann `text/html` (die gestaltete Fassung ist die zuletzt genannte und wird von Mailprogrammen mit Gestaltung bevorzugt). Die Mail-Datei (`BUHA_MAIL_DATEI`) bekommt in der JSON-Zeile zusätzlich das Feld `html`; `an`, `von`, `betreff`, `text` bleiben wie bisher (`code_aus` und die Tests aus #11 laufen unverändert weiter). `mail_html(code)` (höchstens 50 Zeilen) setzt die Texte aus dem Katalog ein und verwendet `html.escape`; der Code besteht aus sechs Ziffern. Gestaltung (alles `style`-Attribute, kein `<style>`-Block, keine Bilder, keine Schrift von außen, kein Skript): zentrierte Spalte, Überschrift „Dein Anmeldecode für BuHa“, der Code in einem Kasten (große Ziffern, gesperrt gesetzt, Akzentfarbe der App `#27508C` auf hellem Grund), darunter „Gib ihn dort ein, wo du ihn angefordert hast. Er gilt 10 Minuten.“ und „**Nicht angefordert?** Dann kannst du diese Mail löschen. Ohne den Code geschieht nichts. Gib ihn an niemanden weiter.“ (die Frage fett). **Kein Link** in der Mail, in keiner Fassung (er öffnete Safari statt der installierten App): kein `<a>`, kein `href`, kein `http`. Die Fassung trägt den Wortlaut „Dein Code: {code}“ nicht, der Kasten zeigt nur den Code; der reine Text bleibt wie in #11.

**Tests, Aufbau.**
- Browser-Tests (`tests/test_anmeldeseite.py`, Chromium und WebKit wie `tests/test_oberflaeche.py`): Fixture ohne vorherige Anmeldung (frischer Browser-Kontext, App-Dienst mit eigenen `Einstellungen` über `buha`, freier Port, Mail-Datei unter `tmp_path`, erfundene Adresse). Die Tests bedienen die Ansicht wie der Betreiber (Feld füllen, Knopf tippen, Meldung lesen); den Code lesen sie aus der Mail-Datei (`buha.mails`, `code_aus`). Die bestehenden Tests (Fixtures `buehne`, `versionen`) melden sich weiter über `kontext.request` an und bleiben unverändert.
- Fehlerfälle: falscher Code (echter Dienst), zu viele Codes (vierte Anforderung in 15 Minuten, echter Dienst mit der Uhr aus `buha.uhr`), Netz weg (`page.route` bricht `/api/anmeldung/code` oder `pruefen` mit `abort` ab; `page.unroute` stellt es wieder her).
- Zwischenspeicher: Ablauf wird durch Überschreiben von `bis` mit einem Wert in der Vergangenheit (`page.evaluate`) geprüft; der Test liest außerdem den gesamten `localStorage` und prüft, dass nur der eine Schlüssel mit genau den Feldern `adresse` und `bis` darin liegt.
- Mail: `tests/test_anmeldung.py` prüft die Mail-Datei und eine mit ersetztem `smtplib.SMTP` aufgefangene Nachricht (`get_content_type()`, Teile, Inhalte). Die gestaltete Fassung wird zusätzlich in beiden Browsern gerendert (`page.set_content`) und gemessen (Code sichtbar, Schriftgröße mindestens 28 px, kein Überlauf bei 360 px Breite).

## Expected Behavior

- **Input:** Öffnen der App ohne Sitzung; Eingaben in den Feldern (Adresse, Code); Tippen auf „Code per Mail schicken“, „Anmelden“, „Neuen Code schicken“, „Andere Adresse“, „Abmelden“; Neuladen und Wechsel in die Mail-App.
- **Output:** Anmeldeseite (Schritt 1 oder 2) statt der Aufgabenliste, solange der Dienst 401 antwortet; nach der Anmeldung die Aufgabenliste („Alles erledigt“ bei leerer Liste) mit „Abmelden“ oben rechts; eine Meldungszeile mit den freigegebenen Fehlerwortlauten oder „Keine Verbindung.“. Mail: `multipart/alternative` mit reinem Text und gestalteter Fassung.
- **Side effects:** Ein Eintrag `buha-anmeldung` (`adresse`, `bis`) im `localStorage` des Geräts, höchstens 10 Minuten lang und nur zwischen Anfordern und Anmelden bzw. „Andere Adresse“; Cookie setzen und löschen übernimmt der Dienst (#11). Der Dienst, die Schnittstelle und die Sperre ändern sich nicht.

## Edge Cases

- **Neuladen im Schritt 2:** Eintrag da und nicht abgelaufen: Schritt 2 mit derselben Adresse; abgelaufen oder kaputt: Schritt 1, Eintrag gelöscht.
- **Sitzung vorhanden, Eintrag noch da:** Die Aufgabenliste zeigt sich; der Eintrag wird beim Laden der Liste gelöscht.
- **Fremde Adresse:** Gleiche Ansicht und gleiche Meldungen wie für die hinterlegte (der Dienst antwortet gleich); der Code, den man dann eingibt, ergibt den Fehler „Der Code stimmt nicht oder ist abgelaufen. Bitte einen neuen anfordern.“
- **Fünf falsche Codes:** Auch der richtige scheitert danach (#11); die App zeigt denselben Fehler, „Neuen Code schicken“ löst es.
- **Doppeltes Tippen auf „Anmelden“:** Knopf ist während des Aufrufs deaktiviert; der Dienst nimmt in der Nachfrist denselben Code ohnehin ein zweites Mal an.
- **Leere oder nur aus Leerzeichen bestehende Eingabe:** Der Knopf bleibt deaktiviert; es geht kein Aufruf hinaus.
- **Offline-Start:** Gerüst und Katalog kommen aus dem Vorrat, `/api/aufgaben` scheitert am Netz: „Keine Verbindung.“, nicht die Anmeldeseite.
- **Mehrere Tabs:** Sie teilen den Zwischenspeicher; wer in einem Tab angemeldet ist, sieht im anderen nach „Erneut versuchen“ oder Neuladen die Liste.
- **Mailprogramm ohne Gestaltung:** Zeigt den reinen Text (erster Teil).

## Known Limitations

- Ein Neuladen genau während des Anforderns lässt den Zwischenspeicher mit frischem `bis` stehen, auch wenn der Dienst danach 429 antwortet; die App zeigt dann Schritt 2 ohne Mail, „Andere Adresse“ führt zurück (kleines Zeitfenster, milde Folge; Adversary F002).
- Lehnt der Dienst eine Adresse mit 400 ab (über 254 Zeichen), zeigt die App „Keine Verbindung.“ (jeder andere Status gilt laut Spec als Verbindungsproblem; Adversary F004).
- Der Zwischenspeicher nutzt die Uhr des Geräts; stellt jemand sie um, verschiebt sich der Ablauf (nur Komfort, der Dienst prüft den Code selbst).
- Ohne `localStorage` überlebt Schritt 2 kein Neuladen.
- Scheitert „Abmelden“ am Netz, gibt es keinen eigenen Hinweis, nur das Verhalten oben (Fehlerzeile bei Netzfehler).
- Der Satz „in einer Viertelstunde“ stimmt für die Tagesgrenze nicht genau (aus #11).
- Die sichere Cookie-Form (`__Host-`, `Secure`) ist bis #14 im Browser nicht prüfbar (aus #11).
- Die gestaltete Mail ist nur mit den Tests und einem Rendern in Chromium und WebKit geprüft, nicht in einzelnen Mailprogrammen.

## Definition of Done

Fertig ist diese Änderung, wenn:

- [ ] Jede Acceptance Criterion unten ist durch einen automatischen Test belegt
- [ ] Ohne Sitzung zeigt die App die Anmeldeseite; Adresse und Code führen in die Aufgabenliste; Neuladen und Wechsel in die Mail-App behalten Schritt 2 (höchstens 10 Minuten); „Abmelden“ führt zurück zur Anmeldeseite
- [ ] Die Mail hat neben dem reinen Text die gestaltete Fassung, ohne Link
- [ ] `sw.js`, `dienst.py` und die Schnittstelle sind unverändert (`git diff` zeigt sie nicht)
- [ ] `docs/architektur.md` beschreibt Ansicht, Zwischenspeicher und die zwei Fassungen der Mail
- [ ] Keine bestehende Funktion ist dabei kaputtgegangen (Regressionslauf grün)

## Test Plan

Automatische Tests (jeweils an eine AC gebunden, TDD: zuerst rot):

- `.venv/bin/python -m pytest tests/test_anmeldeseite.py tests/test_anmeldung.py tests/test_dienst.py tests/test_oberflaeche.py -q`
- GIVEN App ohne Sitzung WHEN die Startseite geöffnet wird THEN steht „Anmelden“ in der Kopfzeile, die Aufgabenliste und „Abmelden“ sind nicht sichtbar (AC-1).
- GIVEN die Netzverbindung fehlt (Aufruf an `/api/aufgaben` scheitert) WHEN die App startet THEN „Keine Verbindung.“ und nicht die Anmeldeseite; antwortet der Dienst mit 401, THEN die Anmeldeseite (AC-2).
- GIVEN Schritt 1 WHEN Adresse eingegeben und „Code per Mail schicken“ getippt, der Code aus der Mail-Datei eingegeben und „Anmelden“ getippt wird THEN „Alles erledigt“ und „Abmelden“ oben rechts (AC-3).
- GIVEN Schritt 2 WHEN die Seite neu geladen wird THEN Schritt 2 mit derselben Adresse; nach Ablauf (`bis` in der Vergangenheit) Schritt 1; im `localStorage` liegt nur `buha-anmeldung` mit `adresse` und `bis` (AC-4).
- GIVEN Schritt 2 WHEN „Neuen Code schicken“ getippt wird THEN eine zweite Mail, nur deren Code gilt; „Andere Adresse“ führt zu Schritt 1 (AC-5).
- GIVEN ein falscher Code WHEN „Anmelden“ getippt wird THEN der Fehler „Der Code stimmt nicht oder ist abgelaufen. Bitte einen neuen anfordern.“, Schritt 2 bleibt (AC-6).
- GIVEN drei Anforderungen in 15 Minuten WHEN eine vierte kommt THEN „Zu viele Codes in kurzer Zeit. Bitte in einer Viertelstunde noch einmal versuchen.“, kein Schritt-Wechsel (AC-7).
- GIVEN der Aufruf scheitert am Netz WHEN „Code per Mail schicken“ oder „Anmelden“ getippt wird THEN „Keine Verbindung.“, Eingaben und Schritt bleiben, erneutes Tippen geht (AC-8).
- GIVEN Aufgabenliste WHEN „Abmelden“ getippt wird THEN Schritt 1; nach Neuladen weiter Schritt 1; `/api/aufgaben` antwortet 401 (AC-9).
- GIVEN die Sitzung ist auf dem Dienst beendet WHEN „Erneut versuchen“ getippt wird THEN die Anmeldeseite (AC-10).
- GIVEN ein Code wird angefordert WHEN die Mail ankommt THEN `multipart/alternative` mit `text/plain` (wie in #11) vor `text/html`, Code in beiden, kein Link (AC-11).
- GIVEN die gestaltete Fassung WHEN sie gerendert wird THEN Überschrift, Code groß im Kasten und beide Hinweise wörtlich sichtbar (AC-12).
- GIVEN der Textkatalog WHEN er abgerufen und der Code durchsucht wird THEN stehen die 13 neuen Einträge wörtlich darin und nirgends sonst im Code; `sw.js` ist unverändert (AC-13).
- GIVEN ein iPhone-Fenster (390 mal 500 Pixel, Tastaturhöhe abgezogen) WHEN Schritt 1 und 2 gezeigt werden THEN liegen Feld und Knopf im sichtbaren Bereich ohne Rollen, kein seitliches Rollen (AC-14).
- GIVEN die bestehenden Tests WHEN der Gesamtlauf läuft THEN grün (AC-15).

## Acceptance Criteria

- **AC-1:** Given die App läuft und das Gerät hat keine Sitzung / When die Startseite in Chromium oder WebKit geöffnet wird / Then zeigt die Kopfzeile „Anmelden“ mit dem Einleitungssatz, dem Feld „E-Mail-Adresse“ (Platzhalter „name@beispiel.de“) und dem Knopf „Code per Mail schicken“ direkt darunter; die Aufgabenliste, „Alles erledigt“ und „Abmelden“ sind nicht sichtbar; im Quelltext von `index.html` und `app.js` steht kein dieser Wortlaute.
  - Test: tests/test_anmeldeseite.py::test_ac1_ohne_sitzung_zeigt_anmeldeseite
- **AC-2:** Given `holen()` / When `/api/aufgaben` mit 401 antwortet / Then zeigt die App die Anmeldeseite, wenn aber der Abruf am Netz scheitert (Netzfehler oder Status 5xx) / Then „Keine Verbindung.“ mit „Erneut versuchen“ (wie in #11 und #27, auch bei Start ohne Netz aus dem Vorrat); „Erneut versuchen“ führt nach Wiederkehr des Netzes zur Aufgabenliste oder, ohne Sitzung, zur Anmeldeseite.
  - Test: tests/test_anmeldeseite.py::test_ac2_401_zeigt_anmeldung_netzfehler_zeigt_keine_verbindung
  - Test: tests/test_anmeldeseite.py::test_ac2_start_ohne_netz_zeigt_keine_verbindung
- **AC-3:** Given Schritt 1 und der Dienst mit hinterlegter Adresse / When die Adresse eingegeben und „Code per Mail schicken“ getippt wird / Then zeigt die Kopfzeile „Code eingeben“ mit dem Hinweis „Gehört {adresse} zu BuHa, kommt gleich eine Mail mit einem sechsstelligen Code. Er gilt 10 Minuten.“ (mit der eingegebenen Adresse, als Text), dem Feld „Code aus der Mail“, dem Knopf „Anmelden“, dem Satz „Keine Mail da? Schau im Spam-Ordner nach.“ und den Verweisen „Neuen Code schicken“ und „Andere Adresse“; wird der Code aus der Mail-Datei eingegeben und „Anmelden“ getippt, zeigt die App „Alles erledigt“ und „Abmelden“ oben rechts, und `/api/aufgaben` antwortet mit dem Cookie 200.
  - Test: tests/test_anmeldeseite.py::test_ac3_ganzer_weg_ueber_die_ansicht
  - Test: tests/test_anmeldeseite.py::test_ac3_adresse_im_hinweis_ist_text_kein_html
- **AC-4:** Given Schritt 2 / When die Seite neu geladen wird / Then bleibt Schritt 2 mit derselben Adresse stehen, solange 10 Minuten seit dem Anfordern nicht vorbei sind; ist der Eintrag abgelaufen oder kein lesbares Objekt, zeigt die App Schritt 1 und löscht ihn; im `localStorage` liegt zu keiner Zeit mehr als der Schlüssel `buha-anmeldung` mit genau den Feldern `adresse` und `bis` (kein Code, kein Token); nach der Anmeldung, nach „Andere Adresse“ und nach „Abmelden“ ist er gelöscht.
  - Test: tests/test_anmeldeseite.py::test_ac4_schritt_2_uebersteht_neuladen
  - Test: tests/test_anmeldeseite.py::test_ac4_abgelaufen_oder_kaputt_zeigt_schritt_1
  - Test: tests/test_anmeldeseite.py::test_ac4_im_speicher_nur_adresse_und_ablauf
  - Test: tests/test_anmeldeseite.py::test_ac4_eintrag_wird_bei_anmeldung_und_anderer_adresse_geloescht
- **AC-5:** Given Schritt 2 mit schon einer Mail / When „Neuen Code schicken“ getippt wird / Then kommt eine zweite Mail, der Ablauf im Zwischenspeicher beginnt neu, der Code der ersten Mail ergibt den Fehler „Der Code stimmt nicht oder ist abgelaufen. Bitte einen neuen anfordern.“, der Code der zweiten meldet an; „Andere Adresse“ zeigt Schritt 1 mit leerem Feld.
  - Test: tests/test_anmeldeseite.py::test_ac5_neuer_code_ersetzt_den_alten
  - Test: tests/test_anmeldeseite.py::test_ac5_andere_adresse_fuehrt_zu_schritt_1
- **AC-6:** Given Schritt 2 / When ein falscher Code eingegeben und „Anmelden“ getippt wird / Then zeigt die Meldungszeile „Der Code stimmt nicht oder ist abgelaufen. Bitte einen neuen anfordern.“, das Codefeld ist leer, Schritt 2 bleibt, es gibt kein Cookie; die Meldung verschwindet bei der nächsten Eingabe.
  - Test: tests/test_anmeldeseite.py::test_ac6_falscher_code_zeigt_fehler
- **AC-7:** Given drei Anforderungen derselben Adresse in 15 Minuten / When über „Neuen Code schicken“ oder „Code per Mail schicken“ eine vierte kommt / Then zeigt die Meldungszeile „Zu viele Codes in kurzer Zeit. Bitte in einer Viertelstunde noch einmal versuchen.“, es kommt keine weitere Mail, der Schritt wechselt nicht und der Zwischenspeicher wird nicht verlängert; nach Vorstellen der Uhr um 16 Minuten geht eine Anforderung wieder.
  - Test: tests/test_anmeldeseite.py::test_ac7_vierte_anforderung_zeigt_zu_viele_codes
- **AC-8:** Given der Aufruf an den Dienst scheitert am Netz / When „Code per Mail schicken“, „Neuen Code schicken“ oder „Anmelden“ getippt wird / Then zeigt die Meldungszeile „Keine Verbindung.“, Eingaben und Schritt bleiben, nichts wird gespeichert, und nach Wiederkehr des Netzes führt erneutes Tippen weiter.
  - Test: tests/test_anmeldeseite.py::test_ac8_netz_weg_beim_anfordern
  - Test: tests/test_anmeldeseite.py::test_ac8_netz_weg_beim_pruefen
- **AC-9:** Given die Aufgabenliste mit Sitzung / When oben rechts „Abmelden“ getippt wird / Then zeigt die App Schritt 1 mit leerem Feld; nach Neuladen zeigt sie weiter Schritt 1, `/api/aufgaben` mit dem alten Token antwortet 401, ein zweites angemeldetes Gerät bleibt angemeldet; scheitert der Aufruf am Netz, bleibt die Sitzung bestehen und „Abmelden“ ist erneut bedienbar.
  - Test: tests/test_anmeldeseite.py::test_ac9_abmelden_zeigt_anmeldeseite
  - Test: tests/test_anmeldeseite.py::test_ac9_nach_abmelden_ist_die_sitzung_beendet
  - Test: tests/test_anmeldeseite.py::test_ac9_netz_weg_beim_abmelden_sitzung_bleibt
- **AC-10:** Given eine auf dem Dienst beendete oder abgelaufene Sitzung / When die Aufgabenliste neu geladen oder „Erneut versuchen“ getippt wird / Then zeigt die App die Anmeldeseite statt der Fehlerzeile.
  - Test: tests/test_anmeldeseite.py::test_ac10_beendete_sitzung_fuehrt_zur_anmeldeseite
- **AC-11:** Given ein angeforderter Code / When die Mail erzeugt wird (Mail-Datei und SMTP) / Then ist sie `multipart/alternative` mit zuerst `text/plain` (Betreff, Absender, Empfänger und Text wörtlich wie in #11) und danach `text/html`; die Zeile der Mail-Datei enthält zusätzlich `html`; der Code steht in beiden Fassungen und der Betreff stimmt weiter mit `code_aus` überein.
  - Test: tests/test_anmeldung.py::test_32_ac11_mail_ist_multipart_alternative
  - Test: tests/test_anmeldung.py::test_32_ac11_reiner_text_bleibt_wie_in_11
  - Test: tests/test_anmeldung.py::test_32_ac11_smtp_sendet_beide_fassungen
- **AC-12:** Given die gestaltete Fassung / When sie in Chromium und WebKit gerendert wird / Then sind die Überschrift „Dein Anmeldecode für BuHa“, der Code (mindestens 28 px, gesperrt gesetzt) in einem Kasten, „Gib ihn dort ein, wo du ihn angefordert hast. Er gilt 10 Minuten.“ und „Nicht angefordert?“ mit „Dann kannst du diese Mail löschen. Ohne den Code geschieht nichts. Gib ihn an niemanden weiter.“ wörtlich sichtbar, es gibt keinen Überlauf bei 360 px Breite; im HTML kommen kein `<a`, kein `href`, kein `http`, kein `<script` und kein `<img` vor.
  - Test: tests/test_anmeldung.py::test_32_ac12_html_ohne_link_skript_und_bild
  - Test: tests/test_anmeldeseite.py::test_ac12_gestaltete_mail_rendert_code_im_kasten
- **AC-13:** Given der Textkatalog und der Code / When der Katalog abgerufen und die Dateien durchsucht werden / Then enthält er die 13 neuen Wortlaute wörtlich, kein dieser Wortlaute steht in `index.html`, `app.js`, `app.css`, `anmeldung.py` oder `dienst.py`, und `sw.js` ist gegenüber dem Hauptstand unverändert.
  - Test: tests/test_dienst.py::test_ac3_katalog_enthaelt_die_festgelegten_wortlaute
  - Test: tests/test_anmeldeseite.py::test_ac13_wortlaute_nur_im_katalog
  - Test: tests/test_anmeldeseite.py::test_ac13_sw_js_unveraendert
- **AC-14:** Given ein Fenster von 390 mal 500 Pixeln (iPhone mit offener Tastatur) / When Schritt 1 und Schritt 2 gezeigt werden / Then liegen Feld und Knopf des Schritts im sichtbaren Bereich ohne Rollen, das Codefeld trägt `autocomplete="one-time-code"` und `inputmode="numeric"`, das Adressfeld `type="email"`, und es gibt kein seitliches Rollen.
  - Test: tests/test_anmeldeseite.py::test_ac14_feld_und_knopf_bleiben_sichtbar
  - Test: tests/test_anmeldeseite.py::test_ac14_felder_fuer_vorschlag_des_iphone
- **AC-15:** Given die bestehende App / When der Regressionslauf läuft / Then bleiben die Tests aus #10, #11 und #27 grün; `test_11_ac15_ohne_anmeldung_keine_daten` erwartet jetzt die Anmeldeseite statt „Keine Verbindung.“, `test_11_ac15_nach_anmeldung_alles_erledigt` bleibt unverändert.
  - Test: tests/test_oberflaeche.py::test_11_ac15_ohne_anmeldung_keine_daten
  - Test: tests/test_oberflaeche.py::test_11_ac15_nach_anmeldung_alles_erledigt

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Das Repo führt keine ADR-Dateien; Oberfläche und Mail setzen den Schutz aus #11 um, ohne die Schnittstelle zu ändern. Entscheidungen des Betreibers am 22.12.2026 (Issue #32): Entwurf A statt B, Mail gestaltet mit reinem Text als zweiter Fassung, „Abmelden“ ja. Verworfen: Zwischenspeicher im `sessionStorage` (überlebt das Beenden der App im Hintergrund am iPhone nicht), Link in der Mail (öffnet Safari statt der installierten App), Änderung an `sw.js` (die Anmeldeseite ist Teil von `index.html`).

## Changelog

- 2026-12-22: Initial spec created
