# Betrieb der Web-App BuHa

BuHa läuft auf dem Server als Systemdienst `buha` und ist unter `https://buha.example.com` erreichbar (Issue #14).
Spec: [docs/specs/web/webapp-betrieb.md](specs/web/webapp-betrieb.md).

## Aufbau

```
Browser --HTTPS--> nginx (buha.example.com, Zertifikat von certbot) --HTTP--> 127.0.0.1:8437 (belege dienst)
```

- Der Dienst lauscht fest nur auf `127.0.0.1:8437`; von außen erreicht ihn nur nginx.
- nginx setzt `X-Real-IP` überschreibend auf `$remote_addr`. Der Dienst wertet `X-Real-IP` nur aus, wenn die
  Verbindung von 127.0.0.1 oder ::1 kommt und genau ein gültiger Kopf da ist; sonst gilt die Adresse der Verbindung.
  So zählt die Grenze je Anfragendem (10 Code-Anforderungen je Stunde) die echte Adresse.
- Dienst und täglicher Lauf nutzen denselben Klon `~/henemm-buchfuhrung` und denselben Benutzer `buha`.

## Dateien

| Datei | Zweck |
|---|---|
| `betrieb/buha.service` | Systemdienst (Vorlage, wird nach `/etc/systemd/system/buha.service` kopiert) |
| `~/.config/buha/buha.env` | Umgebungsdatei (`EnvironmentFile`), Rechte 600, Besitzer buha, nicht im Repo |
| `~/henemm-buchfuhrung/daten/anmeldung/anmeldung.sqlite` | Anmeldungen (Codes und Sitzungen nur als SHA-256) und Geräte-Spur `geraetelog` (60 Tage, #286) |
| `~/henemm-buchfuhrung/daten/uebergaben.sqlite` | Übergaben ans Steuerbüro (#108): wann, welche Belege mit welchen Konten, welche Zahlungen ohne Beleg; unveränderbar, Rechte 600 |
| `~/henemm-buchfuhrung/daten/uebergaben/<JJJJ>-Q<n>_<lauf>/` | Paket jeder Übergabe (erstes Paket `_1`, Nachlieferungen `_2` …), nie überschrieben, Rechte 700. Übergaben entstehen über den Knopf „Paket erzeugen und herunterladen“ in BuHa (#110), jede lässt sich dort unter „Bisherige Übergaben“ erneut herunterladen; der Befehl `belege datev-uebergabe` bleibt der Weg ohne BuHa |
| nginx-Seite `buha.example.com.conf` | Server-Konfiguration (nicht in diesem Repo); Zugriffsprotokoll `/var/log/nginx/buha.access.log` ohne Abfrage beim Finom-Rücksprung (`code`, `state`, #72), im Dienst ebenso (`Zugriffsprotokoll` in `dienst.py`) |

Härtung der Dienstdatei: `ProtectSystem=strict`, `ProtectHome=tmpfs` (das Home ist leer), `BindReadOnlyPaths` auf den
Klon, `BindPaths` nur auf `daten/` und `token.json`, `GOOGLE_APPLICATION_CREDENTIALS` auf den Schlüssel `belege-job.key.json` im Klon (derselbe wie im täglichen Lauf; ohne ihn liefert jedes Belegbild `{"fehler": "archiv"}`), `NoNewPrivileges=yes`, `Restart=on-failure`, `MemoryMax`.
Der Dienst sieht weder SSH-Schlüssel noch andere Projekte. Prüfen: `systemd-analyze security buha`.

## Umgebungsdatei

Die Umgebungsdatei `~/.config/buha/buha.env` (Rechte 600, Besitzer buha) gehört allein dem Dienst `buha`
(dienst-eigene Secrets in der eigenen Datei des Dienstes). Der Code geht per SMTP über einen eigenen Mailserver oder Mailanbieter
mit einem Dienstkonto an die Adresse des Betreibers; dessen Kennwort kommt als `BUHA_SMTP_PASS` in diese Datei.
Hier stehen nur die Namen, keine Werte; kein Wert steht je im Repo, im Issue oder im Protokoll.

| Variable | Im Betrieb |
|---|---|
| `BUHA_ADRESSE` | die eine Mail-Adresse, die einen Code bekommt (z. B. `du@example.com`; BuHa hat genau einen Nutzer) |
| `BUHA_BASIS` | `https://buha.example.com`; wird streng geprüft: Schema und Host kleingeschrieben, ein Schrägstrich am Ende wird entfernt (zwei sind ein Fehler), Port nur 1 bis 65535, kein Pfad |
| `BUHA_DATEN` | `/home/buha/henemm-buchfuhrung/daten/anmeldung` (unter dem Ordner `daten/` mit Rechten 700, einziger schreibbarer Pfad) |
| `BUHA_SMTP_HOST`, `BUHA_SMTP_PORT`, `BUHA_SMTP_USER`, `BUHA_SMTP_PASS` | `mail.example.com`, `587`, `buha`, Kennwort des Dienstkontos; `BUHA_SMTP_PORT` muss eine ganze Zahl von 1 bis 65535 sein |
| `BUHA_ABSENDER` | `BuHa <buha@example.com>` |
| `BUHA_KONFIG` | `/home/buha/henemm-buchfuhrung/config.toml` |

`BUHA_MAIL_DATEI` wird im Betrieb nie gesetzt. Eine ungültige Einstellung verhindert den Start: `belege dienst`
schreibt einen Satz auf stderr und endet mit 2 (sichtbar in `journalctl -u buha`).

## Einrichten, Start, Stopp, Protokoll

Voraussetzung vor dem ersten Start: der Ordner `~/henemm-buchfuhrung/daten/` (Rechte 700) und die Datei
`~/henemm-buchfuhrung/token.json` müssen existieren. Die Dienstdatei bindet beide ohne „-“ ein: fehlt einer, scheitert
der Start sichtbar (`systemctl status buha`), und nach 5 Versuchen in 10 Minuten (`StartLimitBurst`,
`StartLimitIntervalSec`) bleibt der Dienst aus, bis man ihn nach der Behebung mit `sudo systemctl reset-failed buha`
und `sudo systemctl start buha` neu startet.

```
install -d -m 700 ~/.config/buha ~/henemm-buchfuhrung/daten/anmeldung
install -m 600 /dev/null ~/.config/buha/buha.env      # danach die Werte eintragen
sudo cp ~/henemm-buchfuhrung/betrieb/buha.service /etc/systemd/system/buha.service
sudo systemctl daemon-reload
sudo systemctl enable --now buha
systemctl status buha                                  # läuft als buha
ss -ltn | grep 8437                                    # nur 127.0.0.1:8437
journalctl -u buha -n 50                               # Protokoll
sudo systemctl restart buha                            # nach git pull / pip install
sudo systemctl stop buha
```

Neuer Programmstand kommt automatisch, siehe [Auslieferung](#auslieferung). Von Hand nur bei Pause: Dienst anhalten
(nicht kurz vor dem täglichen Lauf um 05:17 UTC), `git pull --ff-only`, `.venv/bin/pip install -e '.[google,web]'`,
`sudo systemctl restart buha buha-abnahme`.

## Auslieferung

`scripts/auslieferung.sh` läuft alle 5 Minuten per Cron (Einrichtung: [einrichtung.md](einrichtung.md), Abschnitt 6)
im selben Klon `~/henemm-buchfuhrung`. Ist der GitHub-Workflow „Tests“ für den neuesten Commit auf `main` grün, spielt
es ihn per fast-forward ein, installiert (`pip install -e '.[google,web]'`), prüft `belege --help`, startet `buha` und
`buha-abnahme` neu (nie, während BuHa gerade schreibt: `daten/schreiben.lock`, höchstens eine Minute Warten) und wartet je Dienst bis zu 30 s auf `/api/gesundheit` (8437, 8438). Protokoll:
`~/backups/buha-auslieferung.log`.

- **Maßstab** ist der zuletzt ausgelieferte Stand (`daten/auslieferung/ausgeliefert`): Ist der Ordner schon
  vorgezogen, werden die Dienste trotzdem neu gestartet. Laufen die Tests des neuesten Commits noch, setzt das Skript
  den vorgezogenen Ordner auf den neuesten grünen Vorgänger zurück und startet damit neu (#386). Liegen im Ordner
  Commits, die nicht auf `origin/main` stehen, fasst es nichts an und stempelt nicht.
- **Nichts eingespielt** wird zwischen 05:00 und 07:00 UTC (täglicher Lauf), solange `daten/lauf.lock` belegt ist,
  solange die Tests laufen oder fehlen (läuft der neueste Stand noch und ist ein neuerer Vorgänger als der ausgelieferte
  schon grün, spielt das Skript stattdessen den neuesten grünen Vorgänger ein; geprüft werden höchstens die letzten 10
  Commits, gescheiterte werden übersprungen), und nie bei lokalen Änderungen oder einem anderen Zweig als `main`. Enden die
  Tests ohne Aussage (`cancelled`, `skipped`, `neutral`, `stale`), wird nichts eingespielt und nicht gestempelt.
- **Sitzungen ziehen den Ordner nicht vor** (#388, [ADR-0042](adr/0042-auslieferungsordner-bewegt-nur-die-auslieferung.md)):
  Jeder Lauf, auch in Pause und Fenster, setzt in der örtlichen Schalterdatei der Sitzungswerkzeuge
  `main_folder.auto_sync` und `session_banner.behind_check` auf `false` (die erste gültige von
  `.claude/settings.local.json`, `settings.local.json`, `.claude/.settings.local.json`, `.settings.local.json`; fehlen
  alle, entsteht `.claude/.settings.local.json`). Andere Einträge bleiben, geschrieben wird nur bei Änderung, ein Fehler
  steht im Protokoll und hält die Auslieferung nicht an. Gilt nur auf dem Server; von Hand getipptes Nachziehen
  (`git pull`, `sync-main`) bleibt möglich und wird wie bisher abgefangen.
- **Pause:** `touch ~/henemm-buchfuhrung/daten/auslieferung.aus`; das Skript tut dann nichts außer dem Stempel, der
  Monitor zeigt „pausiert“. Weiter mit `rm ~/henemm-buchfuhrung/daten/auslieferung.aus`.
- **Programmumgebung:** Lässt sich pip in `.venv` nicht starten, legt das Skript die Umgebung vor dem Einspielen neu an
  (#46). `.venv` gehört nie ins Repo, ein Test wacht darüber.
- **Stand-Dateien** unter `daten/auslieferung/`: `ausgeliefert` nennt den Commit, der läuft; `gescheitert` die Commits
  (eine Zeile je Commit, die letzten 10, #390), deren Einspielen gescheitert ist (samt fast-forward) und die nicht noch
  einmal versucht werden; `rot` den Commit mit
  roten Tests (`failure`, `timed_out`, `startup_failure`, `action_required`), für den schon gewarnt wurde. Rot sperrt
  nicht: wird der Lauf desselben Commits wiederholt und grün, spielt der nächste Lauf ihn ein. Ohne `ausgeliefert`
  übernimmt der erste Lauf den jetzigen `HEAD`. Einen gescheiterten Commit erneut versuchen: seine Zeile in `gescheitert` löschen.
- **Rücknahme:** Scheitert pip, Rauchtest, Neustart oder Gesundheit, setzt das Skript den Klon auf den alten Commit
  zurück, installiert ihn, startet beide Dienste neu und prüft sie. Je gescheitertem Commit kommt genau eine Warnung
  per Telegram (Topic „actions“) mit Commit, Grund und ob der alte Stand wieder antwortet; bei Erfolg keine Meldung.
- **Überwachung:** Den Stempel `~/backups/buha-auslieferung.success` erneuert das Skript, wenn der laufende Stand
  `main` entspricht, `main` auf seine Tests wartet, in Pause und im Fenster. Das Server-Monitoring (außerhalb dieses Repos)
  warnt, wenn er älter als 45 Minuten ist (im Fenster 2 h 15 min), nicht kritisch.

## nginx und Zertifikat

Die nginx-Seite gehört zur Server-Konfiguration (nicht in diesem Repo): `proxy_pass` auf
`127.0.0.1:8437`, `proxy_set_header X-Real-IP $remote_addr`, HSTS, `X-Robots-Tag: noindex`, `limit_req` für die
Anmelde-Routen und allgemein, kleines `client_max_body_size`; ein `default_server` antwortet 444 (kein Zugriff über die
Server-IP oder fremde Namen). Voraussetzung ist der DNS-A-Eintrag `buha.example.com`.

```
sudo nginx -t && sudo systemctl reload nginx
sudo certbot --nginx -d buha.example.com
curl -sI https://buha.example.com                       # HSTS und X-Robots-Tag in den Köpfen
```

## Zugang für Claude (OAuth)

Claude (claude.ai) meldet sich über `/register` an und holt über `/token` einen Zugangsschlüssel (OAuth 2.1 mit
PKCE); `/mcp` antwortet nur mit diesem Schlüssel im Kopf `Authorization: Bearer …`, das Cookie der Web-App reicht
nicht. Das Access-Token gilt 1 Stunde, das Refresh-Token 90 Tage (bei jeder Erneuerung ein neues, das alte ist
danach wertlos). In der Datenbank `anmeldung.sqlite` stehen nur SHA-256-Werte.

**Notweg:** Alle Claude-Zugänge sofort beenden (Tokens widerrufen, offene Codes löschen), die Web-App bleibt angemeldet:

```
(set -a; . ~/.config/buha/buha.env; set +a; cd ~/henemm-buchfuhrung && .venv/bin/belege claude-widerrufen)
```

Der Befehl liest `BUHA_DATEN` wie der Dienst und nennt die Zahl der beendeten Tokens. Danach muss Claude neu verbunden
werden.

**nginx und fail2ban:** `/token` und `/register` reicht nginx ohne Änderung durch. Die Drossel `buha_api` (je Adresse)
und fail2ban dürfen die gemeinsamen Adressen von claude.ai (`160.79.104.0/21`) nicht sperren; der Eintrag gehört beim
Ausliefern in die Server-Konfiguration.

## Abnahme

Nur lesend, nie „Archivieren“ gegen das echte Archiv (GoBD), keine echten Belegdaten in Berichten:

1. `https://buha.example.com` öffnen, Code anfordern, Code aus der Mail eingeben.
2. Im Browser prüfen: Cookie `__Host-buha` mit `Secure` und `HttpOnly`.
3. „Belege“ öffnen: Liste und Bilder werden angezeigt.
4. Zugriff über die Server-IP ohne Namen bekommt keine Antwort (444).

## Sicherung

Die Sicherung richtet der Betreiber außerhalb dieses Repos ein (z. B. täglich per Cron, verschlüsselt auf einen zweiten
Rechner). Die folgende Beschreibung geht von Archiven `~/backups/buha-data_<datum>.tar.gz` (Rechte 600) aus.

- **Enthalten:** `daten/anmeldung/anmeldung.sqlite`, `daten/buchungen.sqlite`, `daten/bewegungen.sqlite`, sobald es eine
  Übergabe gab `daten/uebergaben.sqlite` und der Ordner `daten/uebergaben/` mit den Paketen, dazu `daten/zustand.json`, `config.toml`, `token.json`,
  `credentials.json`, `belege-job.key.json` und `buha.env` (liegt im Archiv ganz oben). Das Archiv enthält also Zugangsdaten.
- **Nicht enthalten:** das Belegarchiv (liegt im Bucket), `manifest.jsonl` und `bestand.sqlite` (neu aufbaubar) und `daten/finom.json` (nach
  einer Wiederherstellung neu verbinden, siehe „Finom verbinden“).
- **Datenbanken:** Kopie über `sqlite3 .backup`, danach `integrity_check` und Prüfung auf die erwarteten Tabellen; die
  laufenden Dateien werden nie direkt kopiert. Die Pakete werden nach dem Übergabeprotokoll kopiert.
- **Fehler:** Fehlt eine Datei oder scheitert Kopie, Prüfung oder Packen, soll kein Archiv entstehen und eine Warnung
  kommen; ältere Archive bleiben liegen.
- Nur wenn Umgebungsdatei und Datenbank beide fehlen, gilt BuHa als nicht eingerichtet und wird übergangen.

## Wiederherstellung

**1. In einen Wegwerf-Ordner holen und prüfen.** Das berührt den Betrieb nicht und dient auch als Probe:

```
ZIEL=$(mktemp -d /var/tmp/buha-zurueck.XXXXXX)         # Rechte 700
ARCHIV=$(ls -t ~/backups/buha-data_*.tar.gz | head -1)
tar xzpf "$ARCHIV" -C "$ZIEL"
find "$ZIEL" -type f | wc -l                           # 9, mit Übergaben entsprechend mehr
find "$ZIEL/daten" -name '*.sqlite' -print -exec sqlite3 {} 'PRAGMA integrity_check;' .tables \;   # je Datei ok und Tabellen
```

Fehlt das lokale Archiv, zuerst aus der Zweitsicherung holen und `ARCHIV` auf die geholte Datei setzen.

**2. Nur im Ernstfall einspielen** (nicht kurz vor dem täglichen Lauf um 05:17 UTC). Auf einem neuen Server zuerst den
Klon und die Ordner wie unter „Einrichten“ anlegen. Alte `-wal`- und `-shm`-Dateien müssen weg, sonst passen sie nicht zur Datenbank:

```
sudo systemctl stop buha
cd ~/henemm-buchfuhrung
rm -f daten/anmeldung/anmeldung.sqlite-{wal,shm} daten/{buchungen,bewegungen,uebergaben}.sqlite-{wal,shm}
install -m 600 "$ZIEL/daten/anmeldung/anmeldung.sqlite" daten/anmeldung/
install -m 600 "$ZIEL"/daten/{buchungen,bewegungen}.sqlite "$ZIEL/daten/zustand.json" daten/
[ -f "$ZIEL/daten/uebergaben.sqlite" ] && install -m 600 "$ZIEL/daten/uebergaben.sqlite" daten/
[ -d "$ZIEL/daten/uebergaben" ] && cp -rp "$ZIEL/daten/uebergaben" daten/
install -m 600 "$ZIEL"/{config.toml,token.json,credentials.json,belege-job.key.json} .
install -m 600 "$ZIEL/buha.env" ~/.config/buha/
sudo systemctl start buha
curl -s https://buha.example.com/api/gesundheit         # {"ok": true}
```

Ist nur eine Datei verloren, nur diese einspielen: `zustand.json` ist sonst auf dem Stand der letzten Nacht, neuere
Entscheidungen fehlen dann. Fehlt `manifest.jsonl`, wird es aus dem Archiv neu aufgebaut.

**3. Aufräumen:** `rm -rf "$ZIEL"` (er enthält Zugangsdaten).

## Finom verbinden

Der tägliche Lauf holt nach `gmail` die Kontobewegungen mit `belege finom` (#18). Dafür einmalig, angemeldet in BuHa,
`https://buha.example.com/api/finom/verbinden` im Browser öffnen und bei Finom zustimmen; danach zeigt BuHa „Finom ist
verbunden“. Der Zugang liegt in `~/henemm-buchfuhrung/daten/finom.json` (Rechte 600, nicht im Repo).

Exit-Codes von `belege finom`: 0 erfolgreich, 1 Fehler bei Finom (Netz, 5xx, unbekannte Antwort), 3 Sperre belegt,
4 Zugang fehlt oder abgelaufen, 5 zu viele Anfragen (429). Bei 1, 4 und 5 setzt der Lauf keinen Erfolgsstempel, und `check_belege` warnt nach 26
Stunden; im Protokoll `~/backups/belege-lauf.log` steht „Finom-Zugang fehlt oder ist abgelaufen“, dann neu verbinden wie
oben. Läuft gerade der tägliche Lauf, antwortet das Verbinden mit 409; später erneut versuchen.

## Claude im Dienst (Hinweise deuten, #222)

Der Dienst deutet freie Hinweise ohne Regeltreffer mit `claude -p` (ADR-0032), sobald `[hinweis] claude = true` steht.
Dafür hat er eine **eigene, schmale Anmeldung**, getrennt von der Anmeldung der Entwickler-Sitzungen:

- **Benutzer und Pfade der Dienstdatei:** `betrieb/buha.service` ist eine Vorlage mit Benutzer `buha`. Auf dem Server läuft der
  Dienst als Benutzer `hem`, alle Pfade stehen dort unter `/home/hem` (nicht `/home/buha`); die installierte
  `/etc/systemd/system/buha.service` weicht darin von der Vorlage ab. Wer sie neu aus der Vorlage kopiert, ersetzt zuerst
  `buha` durch `hem` in `User=`, `Group=` und allen Pfaden. Mit `/home/buha` fällt der Dienst aus (so am 27.12.2026,
  12:55 bis 12:58 UTC).
- Die Dienstdatei bindet nur die eine Datei `/home/hem/.local/bin/claude` lesend ein (nicht `~/.local`, nicht `~/.claude`),
  setzt `CLAUDE_CONFIG_DIR` auf `daten/claude` und `MemoryMax=1G`. Der Dienst sieht keine anderen Anmeldungen oder Verläufe.
- Das Token (`claude setup-token`, läuft lange, nur für BuHa) steht nur in der Umgebungsdatei als `CLAUDE_CODE_OAUTH_TOKEN`.
- **Einmal anmelden** (als Benutzer des Dienstes, auf dem Server `hem`; die Eingabe bleibt unsichtbar): `scripts/claude-anmeldung.sh`. Es prüft die Form,
  schreibt das Token mit Rechten 600 genau einmal in die Umgebungsdatei und ruft die Prüfung auf.
- **Ablauf überwachen (#230):** Das Token gilt ein Jahr. `scripts/claude-anmeldung.sh` schreibt bei jeder Anmeldung das
  Ablaufdatum (Datum in einem Jahr, nie das Token) nach `daten/claude-token-ablauf`. Das Server-Monitoring
  (`henemm-infra/scripts/monitor.sh`, Teil-Check) warnt 30 Tage vorher, einmal je Störung, und meldet das Ende der Störung,
  sobald das Datum wieder weiter als 30 Tage entfernt ist.
- **Erneuern (ein Schritt des Betreibers):** Auf dem Server `claude setup-token` starten (Link wird angezeigt), den Link im
  Browser öffnen, „Zulassen“, den angezeigten Code an den Leitstand geben, der ihn ins Fenster einträgt. Die Eingabe
  am Server **offen halten, bis der Code eingetragen ist**: beim ersten Versuch am 27.12.2026 wurde sie zu früh beendet.
  Das neue Token danach mit `scripts/claude-anmeldung.sh` eintragen (schreibt auch das neue Ablaufdatum) und den Dienst neu
  starten (`sudo systemctl restart buha`).
- **Prüfen:** `scripts/claude-pruefen.sh` startet `claude -p` mit den Schutzeinstellungen des Dienstes und meldet „ok“
  oder die Art des Fehlers (kein Programm, keine Anmeldung, Zeit, Speicher), nie Inhalte oder das Token.
- **Einschalten erst nach „ok“:** neue Dienstdatei übernehmen (`sudo cp betrieb/buha.service /etc/systemd/system/` und
  `sudo systemctl daemon-reload`), `[hinweis] claude = true` in `config.toml`, `sudo systemctl restart buha`.
- **Ticket bei fehlendem Abrufweg (#244):** Mit `[hinweis] ticket_repo = "henemm/buha"` und der Umgebungsvariable `BUHA_TICKET_TOKEN`
  (GitHub-Token nur mit dem Recht „Issues: lesen und schreiben“ auf dieses eine Repo, nur in der Umgebungsdatei) legt der
  Dienst selbst ein Ticket „Abrufweg für Rechnungen von <Firma>“ an oder ergänzt das offene. Fehlt eines von beiden, kennt
  Claude die Aktion nicht und fragt wie bisher zurück. `claude -p` bekommt das Token nie.
- **Rückbau:** die Zeile `CLAUDE_CODE_OAUTH_TOKEN= aus der Umgebungsdatei entfernen, `[hinweis] claude = false`, Dienst neu starten.

## Ausfallwarnung

Das Server-Monitoring (alle 5 Minuten) ruft `https://buha.example.com/api/gesundheit` ab und
erwartet Status 200 mit `"ok": true`. Erst beim zweiten Fehlschlag in Folge kommt eine Warnung per Telegram, damit ein
Neustart keinen Alarm auslöst; danach folgt genau eine Meldung, wenn BuHa wieder antwortet. Der Ausfall gilt als nicht
kritisch: Der Heartbeat des Server-Monitors läuft weiter, und kein Incident-Agent startet.

Nach einer Warnung: `systemctl status buha`, `journalctl -u buha -n 50`, dann `sudo systemctl restart buha`. Läuft der
Dienst, liegt es an nginx, Zertifikat oder DNS. 

## Fehler und Hänger vom Gerät nachlesen (#286)

Die App meldet Fehler, Hänger und Anfragen ohne Belegdaten an den Dienst (Tabelle `geraetelog` in `anmeldung.sqlite`,
60 Tage). Nachlesen auf dem Server direkt in der Datenbank, zum Beispiel die letzten Fehler und Hänger:

```
sqlite3 ~/henemm-buchfuhrung/daten/anmeldung/anmeldung.sqlite \
  "SELECT geraet, datetime(zeit/1000,'unixepoch'), art, daten FROM geraetelog WHERE art IN ('fehler','haengt','stau') ORDER BY zeit DESC LIMIT 20"
```

Zeit ist die Geräteuhr in Millisekunden; Gerät ist eine zufällige Kennung je Browser. Aufbau: [docs/architektur.md](architektur.md).

## Rückbau

```
sudo systemctl disable --now buha
sudo rm /etc/systemd/system/buha.service && sudo systemctl daemon-reload
```

Danach die nginx-Seite entfernen, `sudo nginx -t && sudo systemctl reload nginx`, das Zertifikat mit
`sudo certbot delete --cert-name buha.example.com` löschen. Der tägliche Lauf ist davon nicht berührt.

## Abnahme-Instanz

Zweck: Claude prüft BuHa selbst im Browser, mit den echten Belegen, aber nur lesend (Issue #62). Echte Belege lesen ist
ohne Rückfrage erlaubt ([ADR-0001](adr/0001-echte-belege-lesen.md)); das Archiv bleibt unveränderbar, kein Schreibweg
und kein Probelauf gegen das echte Archiv ([ADR-0008](adr/0008-archiv-unveraenderbar.md)). Dafür läuft neben `buha` ein
zweiter Dienst `buha-abnahme` aus demselben Klon (`betrieb/buha-abnahme.service`):

- lauscht nur auf `127.0.0.1:8438`, ohne nginx; erreichbar nur per SSH-Tunnel.
- `BUHA_NUR_LESEN=1`: Archivieren, Weglassen und Zurückholen antworten mit 403 `{"fehler": "nur-lesen"}`, ohne die
  Sperre `daten/lauf.lock`, ohne Postfach und Archiv, `zustand.json` bleibt unverändert. Ein anderer Wert als `1` oder
  leer verhindert den Start (Satz in `journalctl -u buha-abnahme`).
- Keine Umgebungsdatei, kein SMTP-Kennwort: die Adresse ist erfunden (`abnahme@example.com`), der Anmeldecode steht in
  der Mail-Datei `/home/buha/.local/share/buha-abnahme/mail.jsonl`.
- Der ganze Klon ist nur lesbar (auch `daten/` und `token.json`); schreibbar ist allein
  `/home/buha/.local/share/buha-abnahme` (Anmeldungen `anmeldung.sqlite` und Mail-Datei).
- „Anhang ansehen“ kann mit 503 `{"fehler": "postfach"}` enden, wenn der Gmail-Zugang gerade erneuert werden müsste:
  dafür würde `token.json` neu geschrieben, das hier nur lesbar ist. Das ist gewollt; nach dem nächsten täglichen Lauf
  oder einem Aufruf in `buha` ist der Zugang wieder frisch. Liste, Belegbilder und offene Liste sind nicht betroffen.
- Der Dienst `buha`, seine Umgebungsdatei, seine Anmeldung und seine Adresse bleiben unberührt.

Einrichten (einmal, auf dem Server):

```
mkdir -p -m 700 ~/.local/share/buha-abnahme              # muss vor dem Start existieren (BindPaths ohne "-")
sudo cp ~/henemm-buchfuhrung/betrieb/buha-abnahme.service /etc/systemd/system/
sudo systemd-analyze verify /etc/systemd/system/buha-abnahme.service
sudo systemctl daemon-reload
sudo systemctl enable --now buha-abnahme
systemctl status buha-abnahme && ss -ltn | grep 8438     # nur 127.0.0.1:8438
```

Zugang: `ssh -L 8438:127.0.0.1:8438 server`, dann im Browser `http://127.0.0.1:8438` öffnen, Code für
`abnahme@example.com` anfordern und aus der Mail-Datei lesen (`tail -n 1 ~/.local/share/buha-abnahme/mail.jsonl`).
Keine Bildschirmfotos echter Belege in Issues, Doku oder Berichten.

Rückbau:

```
sudo systemctl disable --now buha-abnahme
sudo rm /etc/systemd/system/buha-abnahme.service && sudo systemctl daemon-reload
rm -r ~/.local/share/buha-abnahme
```
