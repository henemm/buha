---
entity_id: webapp-anmeldung
type: module
created: 2026-12-22
updated: 2026-12-22
status: draft
version: "1.0"
tags: [web, sicherheit, anmeldung]
---

# Web-App BuHa: Anmeldung per Code (Schutz im Dienst)

Issue: #11 (Epic #25). Workflow: `webapp-anmeldung`. Nachfolger: #32.

## Approval

- [ ] Approved

## Purpose

Ohne Anmeldung gibt der Dienst der Web-App BuHa keine Daten heraus. Nur die eine hinterlegte Mail-Adresse bekommt einen sechsstelligen Code; wer ihn eingibt, wird als Gerät angemeldet und bleibt es. Dieser Schritt ist der Schutz im Dienst (Schnittstelle, Datenbank, Mail, Sperre). Die Anmeldeansicht im Browser, der Knopf „Abmelden“ und die gestaltete Mail folgen in #32.

## Source

- **File:** `src/belege/anmeldung.py` (neu), `src/belege/dienst.py`, `src/belege/cli.py`, `src/belege/texte_de.py`
- **Identifier:** `anmeldung.Einstellungen`, `anmeldung.einstellungen_aus_umgebung`, `anmeldung.EinstellungsFehler`, `dienst.app_bauen(einstellungen, jetzt)`, `dienst.starten(port)`, `cli.cmd_dienst`

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `aiohttp` (Gruppe `web`) | library | Dienst, Middleware, Routen, Cookie |
| Standardbibliothek (`sqlite3`, `secrets`, `hashlib`, `smtplib`, `email`, `asyncio`, `logging`) | library | Datenbank, Code und Token, Mailversand im Hintergrund |
| Resend (SMTP `smtp.resend.com:587`) | service | Mailversand im Betrieb; keine neue Abhängigkeit im Code |
| `texte_de` | module | Alle neuen Wortlaute stehen nur im Katalog |
| #10, #27 | issue | Dienst, Gerüst, Helfer, Start ohne Netz (bleiben unverändert nutzbar) |
| #32, #14, #16 | issue | Nachfolger: Anmeldeansicht, Betrieb unter eigener Adresse, Anmeldung für Claude |

## Scope

- **Affected Files:**
  - `src/belege/anmeldung.py` (neu, ca. 150 Zeilen): Einstellungen, Datenbank, Code anfordern und prüfen, Grenzen, Sitzung, Mailversand
  - `src/belege/dienst.py` (ca. 70 Zeilen): Sperre und Herkunftsprüfung (eine Middleware), Markierung `frei`, drei neue Routen, Cookie, `app_bauen(einstellungen, jetzt)`, `starten` liest die Umgebung
  - `src/belege/cli.py` (ca. 8 Zeilen): `cmd_dienst` meldet einen Einstellungsfehler auf stderr und endet mit 2; Hilfetext
  - `src/belege/texte_de.py` (ca. 8 Zeilen): acht neue Wortlaute
  - Tests (zählen nicht zum Umfang): `tests/test_anmeldung.py` (neu), `tests/test_dienst.py`, `tests/test_oberflaeche.py` (angepasst)
  - Doku: `docs/architektur.md`, `README.md` (Befehl `belege dienst` und die neuen Umgebungsvariablen)
- **Estimated Changes:** ca. 235 Zeilen App-Code in 4 Dateien (Grenze je Änderung: 4 bis 5 Dateien, ±250 Zeilen, Funktionen höchstens 50 Zeilen).
- **Nicht dabei:** Anmeldeansicht im Browser, Knopf „Abmelden“, gestaltete Mail (alles #32); Anmeldung für Claude (#16); Betrieb unter eigener Adresse, Adresse des Anfragenden hinter nginx, Absenderadresse bei Resend einrichten (#14). `sw.js`, `app.js`, `index.html`, `app.css` bleiben unverändert.

## Implementation Details

Entscheidungen vom Tech Lead, Betreiber-Entscheidung vom 22.12.2026 (Issue #11): zwei Schritte (Variante D); dieser Schritt ist der Dienst, #32 bringt Ansicht, „Abmelden“ und gestaltete Mail.

**Einstellungen.** Umgebungsvariablen, gelesen in `anmeldung.einstellungen_aus_umgebung(port)`; Ergebnis ist ein unveränderliches Objekt `Einstellungen`.

| Variable | Bedeutung | Vorgabe |
|---|---|---|
| `BUHA_ADRESSE` | die eine hinterlegte Mail-Adresse | keine; ohne sie bekommt niemand einen Code |
| `BUHA_BASIS` | Adresse, unter der die App im Browser läuft (Schema, Host, Port; ohne Pfad, ein Schrägstrich am Ende wird entfernt) | `http://127.0.0.1:<port>` |
| `BUHA_DATEN` | Ordner für die Datenbank `anmeldung.sqlite` | `~/.local/share/buha` |
| `BUHA_SMTP_HOST`, `BUHA_SMTP_PORT`, `BUHA_SMTP_USER`, `BUHA_SMTP_PASS` | Mailversand | `smtp.resend.com`, `587`, `resend`, kein Kennwort |
| `BUHA_ABSENDER` | Absender der Mail | `BuHa <buha@henemm.com>` |
| `BUHA_MAIL_DATEI` | wenn gesetzt: Mails als JSON-Zeilen (`an`, `von`, `betreff`, `text`) in diese Datei statt Versand; nur für Tests und lokales Ausprobieren, im Betrieb nie setzen (der Code steht dort lesbar) | nicht gesetzt |

Prüfung von `BUHA_BASIS` beim Start: `https://…` ist immer erlaubt; `http://…` nur mit Host `127.0.0.1` oder `localhost`; alles andere (anderes Schema, http mit anderem Host, Pfad oder Abfrage in der Adresse) ergibt `anmeldung.EinstellungsFehler` mit einem Satz, der Variable und Grund nennt. Der Dienst startet dann nicht; `belege dienst` schreibt den Satz auf stderr und endet mit 2.

**Aufbau im Code.** `dienst.app_bauen(einstellungen, jetzt=time.time)`: `einstellungen` ist Pflicht (kein Lesen der Umgebung in `app_bauen`, damit Tests nie die echte Datenbank anfassen); `jetzt` ist die Uhr (einstellbar, sonst sind Ablauf, Nachfrist und 365 Tage nicht prüfbar). `dienst.starten(port)` liest die Umgebung und lauscht wie bisher nur auf 127.0.0.1. Die Datenbank wird beim Bauen der App geöffnet und beim Beenden geschlossen (`on_cleanup`). Zugriffe auf SQLite laufen direkt in der Anfrage (eine Person, kleine lokale Datei).

**Datenbank** `<BUHA_DATEN>/anmeldung.sqlite`: SQLite mit WAL; der Ordner wird mit Rechten 700 angelegt, die Datei bekommt 600. Tabellen:
- `code(adresse PRIMARY KEY, hash, ablauf, versuche)`: höchstens ein Code je Adresse; `hash` = SHA-256 über Adresse und Code; `versuche = -1` heißt eingelöst (Nachfrist).
- `versand(schluessel, zeit)`: Zähler für die Grenzen; Schlüssel `adresse:<SHA-256 der Adresse>` und `ip:<Adresse des Anfragenden>`, damit keine fremden Mail-Adressen in der Datei stehen. Einträge älter als 24 Stunden werden bei jeder Anforderung gelöscht.
- `sitzung(hash PRIMARY KEY, angelegt, zuletzt, ablauf)`: `hash` = SHA-256 des Tokens.

Code und Token stehen nie im Klartext in der Datenbank und nie im Protokoll.

**Adresse.** Vergleich ohne Rücksicht auf Groß- und Kleinschreibung und ohne Leerzeichen am Rand (`strip().lower()`), gegen `BUHA_ADRESSE` mit `secrets.compare_digest`. Die Mail geht immer an den Wert aus `BUHA_ADRESSE`, nie an den eingegebenen Text.

**Route `POST /api/anmeldung/code`**, Körper JSON `{"adresse": "<text>"}`:
1. Körper kein JSON-Objekt oder `adresse` kein Text oder länger als 254 Zeichen: 400 `{"fehler": "anfrage"}`.
2. Grenzen prüfen (gleitend, Tabelle `versand`): je Adresse 3 in 15 Minuten und 10 in 24 Stunden, je Adresse des Anfragenden (`anfrage.remote`; fehlt sie, zählt der leere Wert als ein Anfragender) 10 in einer Stunde. Ist eine erreicht: 429 `{"fehler": "<Wortlaut anmeldung.fehler.zuviele>"}`, nichts wird gezählt, kein Code, keine Mail. Das gilt für hinterlegte und fremde Adressen gleich.
3. Sonst je einen Eintrag für Adresse und Anfragenden zählen. Nur wenn die Adresse die hinterlegte ist: neuen Code erzeugen (`secrets.randbelow(10**6)`, sechs Stellen mit führenden Nullen), den bisherigen Code der Adresse ersetzen (Ablauf jetzt + 10 Minuten, Versuche 0) und die Mail im Hintergrund verschicken.
4. Antwort immer 200 `{"ok": true}`, sofort, ohne auf den Versand zu warten, für hinterlegte und fremde Adressen gleich (Status, Körper, Köpfe; kein Cookie).

**Mailversand.** Im Hintergrund (`asyncio.to_thread` in einer Aufgabe, die die App festhält und beim Beenden abwartet). Reiner Text, UTF-8. Mit `BUHA_MAIL_DATEI` eine JSON-Zeile anhängen, sonst SMTP: `smtplib.SMTP(host, port, timeout=20)`, `starttls()`, `login(user, pass)`, `send_message`. Ein Fehler beim Versand (auch fehlendes Kennwort) steht nur im Protokoll (`logging`, ohne Code), nie in der Antwort.
- Absender: `BUHA_ABSENDER` (Vorgabe „BuHa <buha@henemm.com>“); Empfänger: `BUHA_ADRESSE`.
- Betreff: „{code} ist dein BuHa-Code“.
- Text, genau so, Absätze durch eine Leerzeile getrennt, kein Link, keine Adresse der App:

```
Dein Anmeldecode für BuHa

Dein Code: {code}

Gib ihn dort ein, wo du ihn angefordert hast. Er gilt 10 Minuten.

Nicht angefordert?
Dann kannst du diese Mail löschen. Ohne den Code geschieht nichts. Gib ihn an niemanden weiter.
```

**Route `POST /api/anmeldung/pruefen`**, Körper JSON `{"adresse": "<text>", "code": "<text>"}` (Leerraum im Code wird entfernt):
- Körper kein JSON-Objekt, ein Feld kein Text oder `adresse` länger als 254 Zeichen: 400 `{"fehler": "anfrage"}`.
- Ein Code, der nach dem Entfernen des Leerraums nicht aus genau sechs Ziffern besteht, zählt wie ein falscher Code (Fehlversuch).
- Jeder Fehlschlag hat dieselbe Antwort: 401 `{"fehler": "<Wortlaut anmeldung.fehler.code>"}`, kein Cookie. Fehlschläge: kein Code für die Adresse (auch fremde Adresse), abgelaufen, falsch, zu viele Versuche.
- Regeln: Ist der Code abgelaufen oder stehen schon 5 Fehlversuche, wird er gelöscht und die Prüfung scheitert, auch mit dem richtigen Code. Ein falscher Code erhöht die Versuche um 1 (bleibt gespeichert, auch wenn die Anfrage scheitert). Vergleich der Hashes mit `secrets.compare_digest`.
- Erfolg: Der Code wird als eingelöst markiert (`versuche = -1`, Ablauf jetzt + 60 Sekunden Nachfrist), eine Sitzung wird angelegt, Antwort 200 `{"ok": true}` mit Cookie. In der Nachfrist gilt derselbe Code noch einmal (doppeltes Absenden am Handy) und ergibt eine weitere Sitzung; ein falscher Code in der Nachfrist löscht ihn sofort; nach 60 Sekunden gilt er nicht mehr.

**Sitzung und Cookie.** Token `secrets.token_urlsafe(32)`, je Gerät eine Sitzung, mehrere Geräte gleichzeitig erlaubt. Gültig 365 Tage; rollierend: Eine Anfrage mit gültiger Sitzung, deren letzte Verlängerung mehr als 24 Stunden zurückliegt, setzt den Ablauf auf jetzt + 365 Tage und schickt das Cookie neu. Abgelaufene Sitzungen werden beim Antreffen gelöscht. Gelesen wird nur das Cookie mit dem Namen, der zu `BUHA_BASIS` gehört; ein Wert, der kein Text von 20 bis 100 Zeichen ist, zählt wie kein Cookie. Die Form des Cookies folgt allein aus `BUHA_BASIS`, nie aus der Anfrage (nginx verdeckt das Schema):
- `https://…`: `__Host-buha=<token>; HttpOnly; Secure; SameSite=Lax; Path=/; Max-Age=31536000`
- `http://127.0.0.1…` oder `http://localhost…`: `buha=<token>; HttpOnly; SameSite=Lax; Path=/; Max-Age=31536000` (gemessen: WebKit nimmt `__Host-` über http nicht an)

**Route `POST /api/anmeldung/abmelden`**: löscht die Sitzung dieses Cookies in der Datenbank und das Cookie im Browser (`Max-Age=0`, sonst gleiche Angaben), Antwort 200 `{"ok": true}`; ohne oder mit ungültiger Sitzung dieselbe Antwort. Andere Geräte bleiben angemeldet.

**Sperre und Herkunft.** Eine Middleware in `dienst.py`, gilt für jede Anfrage, in dieser Reihenfolge:
1. Herkunft: Jede Methode außer `GET`, `HEAD`, `OPTIONS` braucht den Kopf `Origin` genau gleich `BUHA_BASIS`; fehlt er oder weicht er ab: 403 `{"fehler": "herkunft"}`, nichts wird geändert. Das gilt für alle Pfade, auch unbekannte.
2. Sperre: Vorgabe ist gesperrt. Frei ist nur, was am Handler mit `@frei` markiert ist: `/`, `/app/…`, `/sw.js`, `/manifest.webmanifest`, `/api/gesundheit`, `/api/texte/de` (alle ohne Daten, gebraucht für Installation und Start ohne Netz aus #27) und die drei Routen unter `/api/anmeldung/`. Alles andere, auch `/api/aufgaben`, jede spätere Route ohne Markierung und jeder unbekannte Pfad, antwortet ohne gültige Sitzung mit 401 `{"fehler": "anmeldung"}` und `Cache-Control: no-store`. Mit gültiger Sitzung läuft die Anfrage normal weiter (unbekannter Pfad dann 404).
3. `Cache-Control: no-store` trägt jede Antwort, die die Middleware selbst gibt (401, 403), jede Antwort einer nicht freien Route (für `/api/aufgaben` ersetzt das `no-cache`; auch 404 mit Sitzung) und jede Antwort der drei Anmelde-Routen (200, 400, 401, 429). Die übrigen freien Routen behalten ihre Köpfe unverändert.
4. `HEAD` auf eine freie Route ist frei (derselbe Handler). Für `OPTIONS` gibt es keine Route: ohne Sitzung 401, mit Sitzung die Antwort von aiohttp.

**Neue Wortlaute** in `texte_de.py` (wörtlich vom Betreiber freigegeben am 22.12.2026, Issue #11; sie stehen nur im Katalog, nicht in `anmeldung.py` oder `dienst.py`):

| Schlüssel | Wortlaut |
|---|---|
| `mail.code.betreff` | {code} ist dein BuHa-Code |
| `mail.code.titel` | Dein Anmeldecode für BuHa |
| `mail.code.code` | Dein Code: {code} |
| `mail.code.hinweis` | Gib ihn dort ein, wo du ihn angefordert hast. Er gilt 10 Minuten. |
| `mail.code.nicht.titel` | Nicht angefordert? |
| `mail.code.nicht.satz` | Dann kannst du diese Mail löschen. Ohne den Code geschieht nichts. Gib ihn an niemanden weiter. |
| `anmeldung.fehler.code` | Der Code stimmt nicht oder ist abgelaufen. Bitte einen neuen anfordern. |
| `anmeldung.fehler.zuviele` | Zu viele Codes in kurzer Zeit. Bitte in einer Viertelstunde noch einmal versuchen. |

Der Katalog bleibt öffentlich abrufbar (`/api/texte/de`); die neuen Einträge enthalten keine Daten. Der Stand der App (`STAND_DER_APP`) ändert sich dadurch einmal, die Karte „Neue Version verfügbar“ erscheint einmal: gewollt.

**Tests, Aufbau.**
- Tests bauen die App mit eigenen `Einstellungen` (Datenordner und Mail-Datei unter `tmp_path`, feste Test-Adresse wie `chefin@beispiel.example`, erfundene Daten) und einer einstellbaren Uhr. Weil `BUHA_BASIS` den Port enthält, nimmt die Fixture vorher einen freien Port (`aiohttp_unused_port`) und startet den Server darauf.
- Tests setzen `Origin` selbst.
- Tagesgrenze prüfbar machen: je drei Anforderungen bei 0, 16 und 32 Minuten, eine bei 48 Minuten (zusammen zehn), die elfte bei 64 Minuten. Dann greift nur die Tagesgrenze (in den letzten 15 Minuten liegt eine Anforderung, in der letzten Stunde liegen sieben).
- Browser-Tests (`tests/test_oberflaeche.py`, Chromium und WebKit) melden sich über den echten Weg an: Code anfordern, Code aus der Mail-Datei lesen, prüfen, über `kontext.request` des Browser-Kontexts, damit das Cookie dort liegt. Die Sperre wird in keinem Test umgangen oder abgeschaltet.
- `tests/test_dienst.py`: Fixture `client` baut mit Einstellungen; der Test der Aufgabenliste meldet sich an; `test_ac3_katalog_…` bekommt die acht neuen Einträge; `test_ac1_dienst_lauscht_nur_auf_127_0_0_1` setzt `BUHA_DATEN` auf `tmp_path`.

## Expected Behavior

- **Input:** Anfragen an den Dienst. Neu: `POST /api/anmeldung/code`, `POST /api/anmeldung/pruefen`, `POST /api/anmeldung/abmelden` mit JSON-Körper und `Origin` gleich `BUHA_BASIS`; alle übrigen Anfragen mit oder ohne Cookie `buha` bzw. `__Host-buha`.
- **Output:** Freie Routen wie bisher. Gesperrte Routen ohne Sitzung: 401 `{"fehler": "anmeldung"}` mit `no-store`. Die Anmelde-Routen antworten wie oben festgelegt (200, 400, 401, 403, 429).
- **Side effects:** Datenbank `<BUHA_DATEN>/anmeldung.sqlite` (Code, Zähler, Sitzungen); eine Mail an `BUHA_ADRESSE` oder eine JSON-Zeile in `BUHA_MAIL_DATEI`; Cookie im Browser. Sichtbare Änderung in diesem Schritt: nur die Mail (reiner Text). Im Browser zeigt die App zwischen diesem Schritt und #32 ohne Anmeldung „Keine Verbindung.“ mit „Erneut versuchen“ (die Aufgabenliste antwortet 401); das hat der Betreiber so entschieden, die App läuft bis #14 nirgends öffentlich. Vorschau und Entscheidung: Issue #11, Kommentare vom 22.12.2026.

## Known Limitations

- Bewusstes Restrisiko: Wer die Adresse kennt, kann neue Geräte zeitweise aussperren (Codes verbrauchen); angemeldete Geräte trifft das nicht.
- Die Grenze je Anfragendem wirkt bis #14 wie eine Gesamtgrenze, weil alle Anfragen lokal sind.
- Der Satz „in einer Viertelstunde“ stimmt für die Tagesgrenze nicht genau.
- Die sichere Cookie-Form (`__Host-`, `Secure`) ist bis #14 nur an den Antwortköpfen prüfbar, nicht im Browser.
- Zwischen #11 und #32 ist die App im Browser nicht bedienbar.
- Kein „überall abmelden“.

## Definition of Done

Fertig ist diese Änderung, wenn:

- [ ] Jede Acceptance Criterion unten ist durch einen automatischen Test belegt
- [ ] Ohne Anmeldung gibt der Dienst keine Daten heraus; mit dem Code aus der Mail kommt man hinein und bleibt angemeldet.
- [ ] `docs/architektur.md` und `README.md` nennen Anmeldung, Datenbank und die Variablen `BUHA_*`
- [ ] Keine bestehende Funktion ist dabei kaputtgegangen (Regressionslauf grün)

## Acceptance Criteria

- **AC-1:** Given der Dienst läuft mit hinterlegter Adresse / When `GET /api/aufgaben` ohne Sitzung kommt / Then 401 `{"fehler": "anmeldung"}` mit `Cache-Control: no-store`; ebenso für einen unbekannten Pfad (`/api/gibtsnicht`, `/irgendwas`) und für ein Cookie mit unbekanntem oder zu kurzem Wert; mit Sitzung liefert `/api/aufgaben` 200 `{"stapel": []}` mit `no-store`, der unbekannte Pfad 404.
  - Test: tests/test_anmeldung.py::test_ac1_ohne_sitzung_gesperrt
  - Test: tests/test_anmeldung.py::test_ac1_mit_sitzung_offen
- **AC-2:** Given der Dienst läuft / When `/`, `/app/app.js`, `/sw.js`, `/manifest.webmanifest`, `/api/gesundheit`, `/api/texte/de` ohne Sitzung abgerufen werden / Then antworten alle mit 200 und ihren bisherigen Köpfen; ein Test geht alle Routen der App durch und prüft, dass genau die festgelegten Handler als frei markiert sind (eine neue Route ohne Markierung ist gesperrt).
  - Test: tests/test_anmeldung.py::test_ac2_freie_routen_ohne_sitzung
  - Test: tests/test_anmeldung.py::test_ac2_genau_die_festgelegten_handler_sind_frei
- **AC-3:** Given die Test-Adresse ist hinterlegt / When `POST /api/anmeldung/code` mit dieser Adresse kommt / Then 200 `{"ok": true}`; in der Mail-Datei steht genau eine Mail an die hinterlegte Adresse vom festgelegten Absender, Betreff und Text wörtlich wie festgelegt mit einem sechsstelligen Code, ohne Link (`http` kommt nicht vor); Großschreibung und Leerzeichen am Rand der Eingabe ändern nichts.
  - Test: tests/test_anmeldung.py::test_ac3_mail_an_hinterlegte_adresse
  - Test: tests/test_anmeldung.py::test_ac3_schreibweise_der_adresse_egal
- **AC-4:** Given eine fremde Adresse / When sie einen Code anfordert / Then sind Status, Körper und Köpfe (ohne `Date`) gleich wie für die hinterlegte, es gibt keine Mail und kein Cookie, und `pruefen` scheitert für sie; ohne `BUHA_ADRESSE` bekommt niemand eine Mail.
  - Test: tests/test_anmeldung.py::test_ac4_fremde_adresse_gleiche_antwort
  - Test: tests/test_anmeldung.py::test_ac4_ohne_hinterlegte_adresse_keine_mail
- **AC-5:** Given ein Code aus der Mail / When `POST /api/anmeldung/pruefen` mit ihm kommt (`BUHA_BASIS` ist `http://127.0.0.1:<port>`) / Then 200 `{"ok": true}` und das Cookie `buha` mit `HttpOnly`, `SameSite=Lax`, `Path=/`, `Max-Age=31536000`, ohne `Secure`; danach ist die Aufgabenliste erreichbar.
  - Test: tests/test_anmeldung.py::test_ac5_anmelden_setzt_cookie
  - Test: tests/test_anmeldung.py::test_ac5_danach_aufgabenliste_erreichbar
- **AC-6:** Given `BUHA_BASIS` / When sie `https://buha.example` ist / Then heißt das Cookie `__Host-buha` und trägt `Secure`; `http://` mit anderem Host, anderes Schema oder Pfad ergibt `EinstellungsFehler`; `belege dienst` endet dann mit 2 und nennt Variable und Grund auf stderr.
  - Test: tests/test_anmeldung.py::test_ac6_https_cookie_host_und_secure
  - Test: tests/test_anmeldung.py::test_ac6_ungueltige_basis_ergibt_einstellungsfehler
  - Test: tests/test_anmeldung.py::test_ac6_belege_dienst_endet_mit_2
- **AC-7:** Given ein angeforderter Code / When ein falscher Code, ein abgelaufener Code (Uhr 10 Minuten und 1 Sekunde vorgestellt), der Code einer fremden Adresse oder ein durch eine neue Anforderung ersetzter Code geprüft wird / Then antworten alle mit 401 und dem Wortlaut `anmeldung.fehler.code` und ohne Cookie; nach 5 falschen Versuchen scheitert auch der richtige Code; eine Eingabe, die keine sechs Ziffern hat, zählt als Fehlversuch.
  - Test: tests/test_anmeldung.py::test_ac7_falscher_code
  - Test: tests/test_anmeldung.py::test_ac7_abgelaufener_code
  - Test: tests/test_anmeldung.py::test_ac7_code_fremder_adresse
  - Test: tests/test_anmeldung.py::test_ac7_ersetzter_code
  - Test: tests/test_anmeldung.py::test_ac7_nach_fuenf_versuchen_scheitert_auch_der_richtige
- **AC-8:** Given ein eingelöster Code / When er innerhalb von 60 Sekunden noch einmal geprüft wird / Then gilt er ein zweites Mal (eigene Sitzung), nach 61 Sekunden nicht mehr; ein falscher Code in der Nachfrist beendet sie.
  - Test: tests/test_anmeldung.py::test_ac8_nachfrist_60_sekunden
  - Test: tests/test_anmeldung.py::test_ac8_nach_61_sekunden_vorbei
  - Test: tests/test_anmeldung.py::test_ac8_falscher_code_beendet_nachfrist
- **AC-9:** Given die Grenzen für Anforderungen / When die 4. Anforderung für eine Adresse in 15 Minuten kommt / Then antwortet 429 mit dem Wortlaut `anmeldung.fehler.zuviele` und es wird nichts verschickt, gleich für hinterlegte und fremde Adresse; nach 15 Minuten geht es wieder; die 11. in 24 Stunden antwortet 429; die 11. Anforderung desselben Anfragenden in einer Stunde (über verschiedene Adressen) antwortet 429.
  - Test: tests/test_anmeldung.py::test_ac9_dritte_in_15_minuten_vierte_gesperrt
  - Test: tests/test_anmeldung.py::test_ac9_fremde_adresse_gleich_begrenzt
  - Test: tests/test_anmeldung.py::test_ac9_nach_15_minuten_wieder_moeglich
  - Test: tests/test_anmeldung.py::test_ac9_elfte_in_24_stunden
  - Test: tests/test_anmeldung.py::test_ac9_elfte_je_anfragendem_in_einer_stunde
- **AC-10:** Given angemeldete Sitzungen / When die Datenbank untersucht und die Uhr gestellt wird / Then stehen in der Datei `anmeldung.sqlite` weder Token noch Code im Klartext (Suche in den Bytes der Datei samt WAL), der Ordner hat Rechte 700, die Datei 600; eine Sitzung gilt nach 364 Tagen noch, eine Anfrage nach mehr als 24 Stunden verlängert sie und setzt das Cookie neu (eine Anfrage vorher nicht); 365 Tage und 1 Sekunde nach der letzten Verlängerung antwortet die Aufgabenliste 401.
  - Test: tests/test_anmeldung.py::test_ac10_nichts_im_klartext_rechte_700_600
  - Test: tests/test_anmeldung.py::test_ac10_sitzung_gilt_364_tage
  - Test: tests/test_anmeldung.py::test_ac10_verlaengerung_nach_24_stunden
  - Test: tests/test_anmeldung.py::test_ac10_nach_365_tagen_abgelaufen
- **AC-11:** Given zwei angemeldete Geräte / When `POST /api/anmeldung/abmelden` mit dem Cookie des ersten kommt / Then 200 `{"ok": true}`, das Cookie wird gelöscht (`Max-Age=0`), dasselbe Token ergibt danach 401, das zweite Gerät bleibt angemeldet; ohne Sitzung dieselbe Antwort 200.
  - Test: tests/test_anmeldung.py::test_ac11_abmelden_loescht_sitzung_und_cookie
  - Test: tests/test_anmeldung.py::test_ac11_anderes_geraet_bleibt_angemeldet
  - Test: tests/test_anmeldung.py::test_ac11_ohne_sitzung_gleiche_antwort
- **AC-12:** Given jede der drei Anmelde-Routen und ein unbekannter Pfad / When `POST` ohne `Origin` oder mit fremdem `Origin` kommt / Then 403 `{"fehler": "herkunft"}` mit `no-store`, und es ändert sich nichts (keine Mail, kein Zähler, Sitzung bleibt); ein Körper, der kein JSON-Objekt ist, ein Feld, das kein Text ist, oder eine Adresse mit 255 Zeichen ergibt auf `code` und `pruefen` 400 `{"fehler": "anfrage"}`.
  - Test: tests/test_anmeldung.py::test_ac12_ohne_origin_403_nichts_geaendert
  - Test: tests/test_anmeldung.py::test_ac12_fremder_origin_403_nichts_geaendert
  - Test: tests/test_anmeldung.py::test_ac12_unbekannter_pfad_403
  - Test: tests/test_anmeldung.py::test_ac12_ungueltiger_koerper_400
- **AC-13:** Given der Versand ist im Test angehalten oder schlägt fehl / When ein Code angefordert wird / Then kommt die Antwort, während der Versand noch läuft; scheitert der Versand, bleibt die Antwort 200 `{"ok": true}` und der Fehler steht im Protokoll ohne den Code; ohne `BUHA_MAIL_DATEI` geht die Mail über SMTP mit `starttls`, `login` und den festgelegten Angaben für Absender, Empfänger und Betreff (Test mit ersetztem `smtplib.SMTP`).
  - Test: tests/test_anmeldung.py::test_ac13_antwort_kommt_waehrend_versand_laeuft
  - Test: tests/test_anmeldung.py::test_ac13_fehler_beim_versand_nur_im_protokoll
  - Test: tests/test_anmeldung.py::test_ac13_smtp_mit_starttls_und_login
- **AC-14:** Given der Textkatalog / When er abgerufen und der Code durchsucht wird / Then enthält er die acht neuen Einträge wörtlich, und keiner dieser Wortlaute steht in `anmeldung.py` oder `dienst.py`.
  - Test: tests/test_dienst.py::test_ac3_katalog_enthaelt_die_festgelegten_wortlaute
  - Test: tests/test_anmeldung.py::test_ac14_wortlaute_nur_im_katalog
- **AC-15:** Given die bestehende App / When sie in Chromium und WebKit geöffnet wird / Then zeigt die Startseite nach der Anmeldung über den echten Weg „Alles erledigt“ (die bestehenden Tests über die Fixtures `buehne` und `versionen`); ohne Anmeldung zeigt sie „Keine Verbindung.“ mit „Erneut versuchen“.
  - Test: tests/test_oberflaeche.py::test_11_ac15_ohne_anmeldung_keine_daten
  - Test: tests/test_oberflaeche.py::test_11_ac15_nach_anmeldung_alles_erledigt

## Test Plan

Automatische Tests (jeweils an eine AC oben gebunden):
- `.venv/bin/python -m pytest tests/test_anmeldung.py tests/test_dienst.py tests/test_oberflaeche.py -q`
- `tests/test_anmeldung.py` (neu): AC-1 bis AC-14 an der Schnittstelle, mit eigenen `Einstellungen`, einstellbarer Uhr und freiem Port.
- `tests/test_dienst.py` (angepasst): Fixture `client` baut mit Einstellungen; Aufgabenliste mit Anmeldung; Katalog mit acht neuen Einträgen; `test_ac1_dienst_lauscht_nur_auf_127_0_0_1` mit `BUHA_DATEN` auf `tmp_path`.
- `tests/test_oberflaeche.py` (angepasst): Anmeldung über den echten Weg in Chromium und WebKit; AC-15.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Die Entscheidungen stehen im Issue #11. Verworfene Alternativen: Einstellungen in `config.toml` (der Dienst bliebe nicht unabhängig vom Beleglauf, das Kennwort stünde in einer Datei); ein Schritt statt zwei (über der Grenze je Änderung); Link in der Mail (öffnet am iPhone Safari statt der installierten App).

## Changelog

- 2026-12-22: Initial spec created
