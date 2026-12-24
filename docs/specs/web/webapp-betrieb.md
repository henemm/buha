---
entity_id: webapp-betrieb
type: feature
created: 2026-12-22
updated: 2026-12-22
status: draft
version: "1.0"
workflow: betrieb-webapp
tags: [web, betrieb, sicherheit, nginx, systemd]
---

# Web-App BuHa: Betrieb unter eigener Adresse (Härtung, Dienst, nginx mit Zertifikat)

Issue: #14 (Epic #35, Gesamtauftrag #25). Workflow: `betrieb-webapp`. Dies ist Schritt 1 von 4 des Zuschnitts.

## Approval

- [ ] Approved

## Purpose

BuHa soll zum ersten Mal aus dem Internet erreichbar sein, und zwar unter `https://buha.example.com`: als Systemdienst auf dem Server, hinter nginx mit Zertifikat. Dieser Schritt macht den Dienst dafür sicher (richtige Adresse des Anfragenden hinter dem Proxy, strenge Prüfung der Einstellungen), richtet Dienst und nginx-Seite ein und weist im Browser nach, dass Anmelden und Belege ansehen funktionieren. Sicherung, Ausfallwarnung und automatische Auslieferung folgen in eigenen Issues.

## Source

- **File:** `src/belege/dienst.py`, `src/belege/anmeldung.py`, `betrieb/buha.service` (neu), `docs/betrieb.md` (neu), `README.md`; außerhalb des Repos: die nginx-Seite (Server-Konfiguration)
- **Identifier:** `dienst.anfragender` (Ermittlung der Adresse des Anfragenden, neue kleine Funktion), `anmeldung.einstellungen_aus_umgebung`, `anmeldung.EinstellungsFehler`

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| #11, #32 (`webapp-anmeldung`, `webapp-anmeldeseite`) | spec | Anmeldung, Cookie `__Host-buha`, Herkunftsprüfung gegen `BUHA_BASIS`; bleiben unverändert nutzbar |
| #12 | issue | Belege ansehen (Ziel der Abnahme im Browser, nur lesend) |
| nginx, certbot (`--nginx`), systemd | service | Proxy mit TLS, Zertifikat, Systemdienst auf dem Server |
| Resend (SMTP `smtp.resend.com:587`) | service | Mailversand des Codes; die Absenderdomain muss dort bestätigt sein |
| DNS | extern | A-Eintrag `buha.example.com` auf die Adresse des Servers |
| #50, #51, #52 | issue | Nachfolger/Nebenbefund: Sicherung und Ausfallwarnung, Auslieferung, Sperre in CLI-Befehlen |

## Voraussetzungen außerhalb des Codes

Ohne diese Schritte ist die Abnahme nicht möglich. Sie sind kein Teil des automatischen Tests.

1. **DNS-A-Eintrag `buha.example.com`** beim DNS-Anbieter auf die Adresse des Servers. certbot läuft erst, wenn der Name auflöst.
2. **Absenderadresse** beim Mailanbieter bestätigen.
3. **Umgebungsdatei** für den Dienst auf dem Server anlegen (Rechte 600, Besitzer Dienstbenutzer) mit den `BUHA_*`-Werten; die Zugangsdaten (API-Schlüssel für den Mailversand) kommen aus den Secrets des Servers und stehen weder im Repo noch in dieser Spec.

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `src/belege/dienst.py` | MODIFY | ca. 25 Zeilen: `X-Real-IP` nur auswerten, wenn die Verbindung von 127.0.0.1 oder ::1 kommt; Funktion `anfragender(anfrage)` ersetzt `anfrage.remote` für die Grenze je Adresse |
| `src/belege/anmeldung.py` | MODIFY | ca. 35 Zeilen: `BUHA_SMTP_PORT` ungültig ergibt `EinstellungsFehler`; `BUHA_BASIS` streng geprüft und normalisiert |
| `tests/test_dienst.py` | MODIFY | Tests zur Adresse des Anfragenden (zuerst rot) |
| `tests/test_anmeldung.py` | MODIFY | Tests zu `BUHA_SMTP_PORT` und `BUHA_BASIS` (zuerst rot) |
| `betrieb/buha.service` | CREATE | Systemdienst (ca. 30 Zeilen), kein Python |
| `docs/betrieb.md` | CREATE | Betriebsanleitung: Dienst, Umgebungsdatei, nginx, Zertifikat, Abnahme, Rückbau |
| `README.md` | MODIFY | Tabelle der `BUHA_*`-Variablen: Hinweise zu `BUHA_BASIS`, `BUHA_SMTP_PORT`, `BUHA_DATEN` im Betrieb |
| nginx-Seite (Server-Konfiguration, außerhalb des Repos) | CREATE | nginx-Seite; Verweis auf dieses Issue im Commit |

### Estimated Changes

- Dateien im Repo: 7 (App-Code: 2). Dazu eine Datei in der Server-Konfiguration.
- App-Code: ca. +60 Zeilen in `src/belege/dienst.py` und `src/belege/anmeldung.py` (Grenze je Änderung: ±250 Zeilen, Funktionen höchstens 50 Zeilen).
- Tests: ca. +120 Zeilen (zählen nicht zum Umfang).

## Implementation Details

Entscheidungen vom Tech Lead (Kontext-Datei, Abschnitt „Varianten und Entscheidungen“).

**1. Adresse des Anfragenden.** Hinter nginx ist `anfrage.remote` immer 127.0.0.1; die Grenze je Adresse (#11) wäre eine Gesamtgrenze. Neue Funktion `anfragender(anfrage)`: Kommt die Verbindung von 127.0.0.1 oder ::1 und trägt die Anfrage genau einen Kopf `X-Real-IP` mit einer gültigen IP-Adresse (Prüfung mit `ipaddress`), gilt dieser Wert; in jedem anderen Fall (anderer Absender der Verbindung, fehlender, mehrfacher oder ungültiger Kopf) gilt `anfrage.remote`. Ein von außen mitgeschickter `X-Real-IP` wirkt nie, weil der Dienst nur auf 127.0.0.1 lauscht und nginx den Kopf mit `$remote_addr` überschreibt.

**2. `BUHA_SMTP_PORT`.** Kein `int()` ohne Prüfung mehr: ein Wert, der keine ganze Zahl von 1 bis 65535 ist, ergibt `EinstellungsFehler` mit einem Satz, der Variable und Grund nennt. `belege dienst` schreibt ihn auf stderr und endet mit 2 (bestehender Weg in `cli.py`, kein Traceback).

**3. `BUHA_BASIS`.** Beim Start wird zerlegt und geprüft: Schema und Host werden kleingeschrieben (die Herkunftsprüfung `Origin == BUHA_BASIS` vergleicht buchstäblich, Browser senden kleingeschrieben); der Host ist Pflicht; ein Port muss eine Zahl von 1 bis 65535 sein; Pfad, Abfrage und Anker bleiben verboten (wie bisher); von einem Schrägstrich am Ende wird genau einer entfernt, ein zweiter ergibt `EinstellungsFehler`. Die Regeln für `https` und `http` (nur `127.0.0.1`/`localhost`) gelten unverändert. Im Betrieb: `BUHA_BASIS=https://buha.example.com`.

**4. Systemdienst `betrieb/buha.service`.** Läuft als Benutzer `buha` (der Dienst braucht dieselben Dateien wie der tägliche Lauf; ein eigener Benutzer würde den Lauf berühren). Härtung: `NoNewPrivileges=yes`, `ProtectSystem=strict`, `ProtectHome=tmpfs` mit `BindReadOnlyPaths=` auf den Klon `/home/buha/henemm-buchfuhrung` und `BindPaths=` nur auf `daten/` und `token.json` (der Dienst sieht weder SSH-Schlüssel noch andere Projekte; `token.json` wird bei Erneuerung neu geschrieben), `Restart=on-failure`, `MemoryMax`, `EnvironmentFile=` (Rechte 600). Der Dienst lauscht nur auf `127.0.0.1:8437` (festes `HOST, PORT` im Code, kein Netz nach außen). `BUHA_DATEN=~/henemm-buchfuhrung/daten/anmeldung`: unter dem Ordner `daten/` (700), der dadurch der einzige schreibbare Pfad ist und später der einzige Sicherungspfad (#50).

**5. nginx-Seite `buha.example.com`** (Server-Konfiguration): `proxy_pass` auf `127.0.0.1:8437`; `proxy_set_header X-Real-IP $remote_addr` (überschreibend); HSTS; `X-Robots-Tag: noindex`; `limit_req` für die Anmelde-Routen und allgemein; kleines `client_max_body_size`; `default_server` antwortet 444 (kein Zugriff über die Server-IP oder fremde Namen); Zertifikat per `certbot --nginx`.

**6. Abnahme im Browser (nur lesend).** Nach Dienststart und nginx: `https://buha.example.com` öffnen, Code anfordern, aus der Mail anmelden, Belege ansehen; im Browser prüfen, dass das Cookie `__Host-buha` mit `Secure` und `HttpOnly` gesetzt ist. Es wird nie „Archivieren“ gegen das echte Archiv ausgelöst (GoBD: keine Probeläufe gegen das echte Archiv); der Dienst liest das Archiv nur. Es werden keine echten Belegdaten in Berichte, Tests oder Spec übernommen; Beispiele in Tests sind erfunden.

**7. Doku.** `docs/betrieb.md`: Aufbau, Dateien, Umgebungsdatei (Namen der Variablen, keine Werte), Start/Stopp/Protokoll, nginx und Zertifikat, Abnahme, Rückbau. README: Tabelle der `BUHA_*`-Variablen ergänzen.

## Test Plan

### Automated Tests (TDD RED)

Unit-Tests zuerst, sie müssen vor der Änderung rot sein. Aufruf: `.venv/bin/python -m pytest tests/test_dienst.py tests/test_anmeldung.py -q`.

- [ ] Test 1: GIVEN Verbindung von 127.0.0.1 mit `X-Real-IP: 203.0.113.7` WHEN die Adresse des Anfragenden ermittelt wird THEN ist sie `203.0.113.7`; dasselbe von ::1.
- [ ] Test 2: GIVEN Verbindung von einer anderen Adresse (z. B. `198.51.100.9`) mit `X-Real-IP: 203.0.113.7` WHEN ermittelt wird THEN gilt `198.51.100.9`.
- [ ] Test 3: GIVEN Verbindung von 127.0.0.1 ohne Kopf, mit ungültigem Kopf (`kein-ip`) oder mit zwei Köpfen WHEN ermittelt wird THEN gilt `127.0.0.1`.
- [ ] Test 4: GIVEN der Dienst mit Grenze 10 je Anfragendem in einer Stunde WHEN Anfragen mit verschiedenen `X-Real-IP` von 127.0.0.1 kommen THEN zählt jede Adresse für sich; die 11. derselben Adresse antwortet 429, eine andere Adresse nicht.
- [ ] Test 5: GIVEN `BUHA_SMTP_PORT` ist `abc`, `0`, `65536` oder leer-mit-Leerzeichen WHEN die Einstellungen gelesen werden THEN `EinstellungsFehler` mit Variablenname; `587` und `2525` gehen.
- [ ] Test 6: GIVEN `BUHA_SMTP_PORT=abc` WHEN `belege dienst` startet THEN Exit 2, ein Satz auf stderr, kein Traceback.
- [ ] Test 7: GIVEN `BUHA_BASIS=HTTPS://Buha.Example/` WHEN gelesen THEN ist sie `https://buha.example`; `https://buha.example//` ergibt `EinstellungsFehler`.
- [ ] Test 8: GIVEN `BUHA_BASIS` ohne Host (`https://`), mit Port `0` oder `70000`, mit nichtnumerischem Port WHEN gelesen THEN `EinstellungsFehler`; `https://buha.example:8443` geht.
- [ ] Test 9: GIVEN die Dienstdatei WHEN sie gelesen wird THEN enthält sie die festgelegten Härtungszeilen und keinen Listen-Port außer 127.0.0.1:8437 (einfacher Textprüfer, eigener Test in `tests/test_dienst.py`).
- [ ] Test 10: GIVEN die gesamte bestehende Testsuite WHEN sie läuft THEN bleibt sie grün (Regression).

Prüfung außerhalb der Tests (Abnahme, Beleg im Issue): `nginx -t`, `systemctl status buha`, `systemd-analyze security buha`, Browser-Durchlauf nach Abschnitt 6, `curl -sI https://buha.example.com` für die Köpfe, Zugriff über die Server-IP ohne Namen ergibt keine Antwort.

## Expected Behavior

- **Input:** Anfragen aus dem Internet an `https://buha.example.com`; Umgebungsvariablen `BUHA_*` aus der Umgebungsdatei.
- **Output:** Wie bisher (#11, #12, #32). Neu: ungültige Einstellungen verhindern den Start mit Exit 2 und einem Satz; die Grenze je Adresse zählt die echte Adresse des Anfragenden.
- **Side effects:** Neuer Systemdienst `buha`, neue nginx-Seite und Zertifikat, `anmeldung.sqlite` unter `daten/anmeldung`. Keine Änderung am Archiv, am Manifest oder am täglichen Lauf.

## Known Limitations

- Sicherung der Anmeldedatenbank und Ausfallwarnung gibt es erst mit #50; bis dahin bleibt ein Ausfall unbemerkt, ein Datenverlust kostet nur die Anmeldungen (neu anmelden).
- Neuer Programmstand kommt bis #51 von Hand (`git pull`, `pip install`, `systemctl restart buha`).
- CLI-Befehle `belege gmail` und `belege entscheiden` nehmen `lauf.lock` nicht (#52).
- Die Sitzungsverlängerung greift nur bei gesperrten Routen (bekannter Hinweis aus #11, kein Teil dieser Änderung).
- Rechte eines schon vorhandenen `BUHA_DATEN`-Ordners prüft der Dienst nicht; im Betrieb liegt er unter dem 700-Ordner `daten/`.

## Risiken

- **Erste Erreichbarkeit aus dem Internet:** Fehler in Herkunftsprüfung, Cookie oder Grenzen wären sofort angreifbar. Gegenmaßnahmen: Härtung im Dienst, nginx-Grenzen, Dienst nur auf 127.0.0.1, Browser-Abnahme der Cookie-Form.
- **Falsch vertrautes `X-Real-IP`** hebelt die Grenze je Adresse aus: nur von 127.0.0.1/::1 und nur mit gültiger IP; nginx überschreibt den Kopf.
- **GoBD:** der Dienst darf das Archiv nur ergänzen, nie ändern; keine Probeläufe gegen das echte Archiv, Abnahme nur lesend.
- **Dienstdatei mit `ProtectHome=tmpfs`:** ein falscher Bind-Pfad lässt den Dienst ohne Archivzugang oder ohne `token.json` starten; die Abnahme „Belege ansehen“ deckt das auf. Rückbau: `systemctl disable --now buha`, nginx-Seite entfernen.
- **Domain und Mail:** ohne Eintrag in der Absenderliste und ohne Umgebungsdatei kommt kein Code an; ohne DNS gibt es kein Zertifikat.
- **Ein Klon für Cron und Dienst:** ein von Hand aktualisierter Stand trifft beide; vor dem `git pull` den Dienst anhalten, wenn der tägliche Lauf (05:17 UTC) nahe ist.

## Nicht-Ziele

- Sicherung der Daten und Ausfallwarnung (#50).
- Auslieferung nach grünen Tests (#51).
- Sperre `lauf.lock` in CLI-Befehlen (#52).
- Claude-Anbindung (#16) und neue Funktionen.
- Eigener Benutzer `buha`, eigener Uptime-Monitor (Kontingent voll).

## Acceptance Criteria

- **AC-1:** Given eine Verbindung von 127.0.0.1 oder ::1 mit genau einem gültigen `X-Real-IP` / When die Adresse des Anfragenden ermittelt wird / Then gilt der Wert des Kopfes; bei einer Verbindung von anderer Adresse, fehlendem, mehrfachem oder ungültigem Kopf gilt die Adresse der Verbindung.
  - Test: tests/test_dienst.py::test_ac1_x_real_ip_nur_von_localhost
  - Test: tests/test_dienst.py::test_ac1_fremde_verbindung_ignoriert_kopf
  - Test: tests/test_dienst.py::test_ac1_ungueltiger_oder_mehrfacher_kopf
- **AC-2:** Given der Dienst hinter dem Proxy (Verbindung von 127.0.0.1) / When Anforderungen mit verschiedenen `X-Real-IP` kommen / Then zählt die Grenze von 10 je Anfragendem in einer Stunde für jede Adresse einzeln, die 11. derselben Adresse antwortet 429.
  - Test: tests/test_dienst.py::test_ac2_grenze_je_echter_adresse
- **AC-3:** Given `BUHA_SMTP_PORT` mit `abc`, `0` oder `65536` / When die Einstellungen gelesen werden / Then `EinstellungsFehler` mit Variablenname und Grund, und `belege dienst` endet mit 2 ohne Traceback; `587` und `2525` werden angenommen.
  - Test: tests/test_anmeldung.py::test_ac3_smtp_port_ungueltig
  - Test: tests/test_anmeldung.py::test_ac3_smtp_port_gueltig
  - Test: tests/test_anmeldung.py::test_ac3_belege_dienst_smtp_port_exit_2
- **AC-4:** Given `BUHA_BASIS` mit Großbuchstaben und einem Schrägstrich am Ende / When sie gelesen wird / Then ist das Ergebnis kleingeschrieben und ohne den Schrägstrich (`https://buha.example`); zwei Schrägstriche am Ende ergeben `EinstellungsFehler`.
  - Test: tests/test_anmeldung.py::test_ac4_basis_kleingeschrieben_und_ohne_schraegstrich
  - Test: tests/test_anmeldung.py::test_ac4_basis_zwei_schraegstriche
- **AC-5:** Given `BUHA_BASIS` ohne Host, mit Port 0, über 65535 oder nichtnumerisch / When sie gelesen wird / Then `EinstellungsFehler` mit Variablenname; `https://buha.example:8443` wird angenommen.
  - Test: tests/test_anmeldung.py::test_ac5_basis_ohne_host
  - Test: tests/test_anmeldung.py::test_ac5_basis_port_ausserhalb
  - Test: tests/test_anmeldung.py::test_ac5_basis_mit_gueltigem_port
- **AC-6:** Given die Datei `betrieb/buha.service` / When sie geprüft wird / Then enthält sie Benutzer `buha`, `ProtectSystem=strict`, `ProtectHome=tmpfs` mit `BindReadOnlyPaths` für den Klon und `BindPaths` nur für `daten/` und `token.json`, `NoNewPrivileges=yes`, `Restart=on-failure`, `MemoryMax` und `EnvironmentFile`; sie nennt keine andere Lauschadresse als 127.0.0.1:8437 und keine Zugangsdaten.
  - Test: tests/test_dienst.py::test_ac6_dienstdatei_gehaertet
- **AC-7 (nachgelagert):** Given der Dienst läuft auf dem Server mit Umgebungsdatei (600) und `BUHA_DATEN` unter `daten/anmeldung` / When `systemctl status buha` und `ss -ltn` geprüft werden / Then läuft er als buha, lauscht nur auf 127.0.0.1:8437 und schreibt nur unter `daten/` und in `token.json`. Nachweis durch Claude per SSH, Beleg im Issue.
- **AC-8 (nachgelagert):** Given die nginx-Seite und das Zertifikat / When `curl -sI https://buha.example.com` läuft und `nginx -t` geprüft wird / Then enthalten die Köpfe HSTS und `X-Robots-Tag`, der Zugriff über die Server-IP ohne Namen bekommt keine Antwort (444), `nginx -t` ist ok. Nachweis durch Claude per SSH und `curl`, Beleg im Issue.
- **AC-9 (nachgelagert):** Given `https://buha.example.com` im Browser / When der Code angefordert, aus der Mail eingegeben und danach die Belege angesehen werden / Then ist man angemeldet, das Cookie `__Host-buha` trägt `Secure` und `HttpOnly`, Belege und Bilder werden angezeigt; es wird nichts archiviert. Nachweis durch Claude im Browser, nur lesend, Beleg im Issue.
- **AC-10:** Given die bestehende Testsuite / When sie nach der Änderung läuft / Then ist sie grün (Regressionslauf, einschließlich Chromium und WebKit).
  - Test: tests/test_dienst.py, tests/test_anmeldung.py, tests/test_oberflaeche.py (ganzer Lauf)
- **AC-11:** Given `docs/betrieb.md` und die README-Tabelle / When sie gelesen werden / Then beschreiben sie Dienst, Umgebungsdatei (Namen ohne Werte), nginx, Zertifikat, Abnahme und Rückbau, und nennen `BUHA_BASIS`, `BUHA_SMTP_PORT` und `BUHA_DATEN` mit den neuen Regeln.
  - Test: tests/test_dienst.py::test_ac11_doku_nennt_betrieb_und_variablen

## Definition of Done

- Alle neuen Tests waren zuerst rot und sind grün; ganzer Testlauf grün (einschließlich Chromium und WebKit), CI grün.
- App-Code innerhalb der Grenzen (2 Dateien, ca. +60 Zeilen, Funktionen ≤ 50 Zeilen).
- Dienst `buha` läuft auf dem Server, nginx-Seite und Zertifikat sind aktiv; AC-7 bis AC-9 von Claude selbst per SSH, `curl` und Browser nachgewiesen (nur lesend), Belege (Ausgaben, Bilder, keine echten Belegdaten) als Kommentar im Issue.
- `docs/betrieb.md`, README und Issue #14 sind aktualisiert; nginx-Seite eingerichtet.
- Kein Zugriff, der das echte Archiv ändert; keine Zugangsdaten im Repo oder Issue.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Gleicher Klon, ein Dienstbenutzer mit `ProtectHome=tmpfs`, `BUHA_DATEN` unter `daten/`. Verworfen: eigener zweiter Benutzer (Umzug berührt den täglichen Lauf), `ProtectHome=read-only` (Dienst sähe SSH-Schlüssel und andere Projekte).

## Changelog

- 2026-12-22: Initial spec created
