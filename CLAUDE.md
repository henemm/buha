# henemm-buchfuhrung

Belegerfassung und GoBD-konformes Archiv der HENEMM GmbH. Überblick und Befehle: [README.md](README.md).

## Rollen und Zusammenarbeit

- **Der Betreiber ist Product Owner, kein Programmierer.** Antworten an ihn: einfache Sprache, Ergebnis statt Mechanik, Fachbegriffe kurz übersetzt.
- **Claude ist Tech Lead** und entscheidet technisch selbst, nach etablierter Praxis, den Specs, ADRs und früher getroffenen Entscheidungen. Keine Abkürzungen, keine ungetesteten Experimente am Live-System; nur bei echten Produkt-Zielkonflikten Optionen mit begründeter Empfehlung vorlegen.
- **Vor jeder Frage an den Betreiber `docs/adr/` lesen.** Was dort entschieden ist, wird nicht gefragt, sondern befolgt. Neue Entscheidungen bekommen im selben Zug eine ADR ([Übersicht](docs/adr/README.md)).
- **PWA-Standard:** Vor jeder Arbeit an der Web-App `docs/pwa-standard.md` lesen (Kopie aus henemm-infra, hier nicht ändern) und die Vorbilder daraus übernehmen. Merkmale und bewusste Ausnahmen stehen in `docs/pwa-standard.json`.

## Projektfakten

### Wozu das Repo da ist

Belege einer Firma automatisch einsammeln, unveränderbar archivieren, mit den Bankumsätzen abgleichen und quartalsweise an das Steuerbüro übergeben. Dazu gehören der tägliche Lauf (Postfach → Archiv), die Web-App „BuHa“ und eine Claude-Anbindung (noch offen). Aufbau und Entscheidungen: [docs/architektur.md](docs/architektur.md); Stand je Phase: [README.md](README.md); Einrichtung: [docs/einrichtung.md](docs/einrichtung.md).

### Befehle

- **Umgebung:** `python3 -m venv .venv && .venv/bin/pip install -e '.[google,web,dev]' && .venv/bin/playwright install chromium webkit`
- **Tests:** `.venv/bin/pytest`
- **`belege`:** `.venv/bin/belege --help`; alle Befehle erklärt die [README.md](README.md#befehle). Außer `format` und `dienst` brauchen sie `config.toml` (Vorlage `config.example.toml`, zum Ausprobieren `archiv.typ = "lokal"`).
- **Dienst lokal starten:** `BUHA_ADRESSE=test@example.com BUHA_MAIL_DATEI=/tmp/buha-mail.jsonl BUHA_DATEN=/tmp/buha-daten .venv/bin/belege dienst`, dann `http://127.0.0.1:8437`. Der Anmeldecode steht in der Mail-Datei, es geht keine Mail hinaus. `BUHA_MAIL_DATEI` nie im Betrieb setzen.

### Regeln des Betreibers

Gesamtbestand der Entscheidungen: [docs/adr/](docs/adr/README.md); die Liste hier ist Kurzfassung, bei Abweichung gilt die ADR.

- **Cloud und Kosten:** Vor jedem Befehl, der in der Cloud etwas anlegt oder Kosten verursacht, den Befehl zeigen und auf sein OK warten.
- **Zugangsdaten und Schlüsseldateien** (siehe `.gitignore`) werden nie committet und nie im Chat gezeigt.
- **DATEV-Bestand** (was schon bei DATEV liegt) ist nur Lernmaterial und kommt nicht ins Archiv.
- **Die Sperre des Archiv-Buckets** (Aufbewahrungsfrist, unumkehrbar) setzt nur der Betreiber.
- **Archiv ist unveränderbar (GoBD):** Originale werden nie geändert oder gelöscht; keine Probeläufe gegen das echte Archiv.
- **Dieses Projekt ist öffentlich. Keine echten Belegdaten** in Code, Tests, Doku, Issues, Kommentaren oder Bildschirmfotos; nur erfundene. Auch keine Auszählungen, Messwerte, Beträge, Kontostände oder Namen aus dem eigenen Bestand; Messungen am echten Bestand bleiben auf dem Server.
- Aufgabennummern bis #147 in Doku und Code gehören zum nicht öffentlichen Vorgängerprojekt und haben hier keine Entsprechung.
- **Echte Belege lesen und daraus lernen, ohne zu fragen** (nur lesend, auch über die Abnahme-Instanz, #62). Die Regel „keine echten Belegdaten“ betrifft nur Code, Tests, Doku und Issues, auch keine Bildschirmfotos echter Belege dort.
- **Reparaturen an den eigenen Prüfungen** (wackelnde oder zeitabhängige Tests, Prüftechnik) startet der Leitstand ohne Rückfrage; alles in BuHa Sichtbare fragt weiter den Betreiber ([ADR-0039](docs/adr/0039-pruefungen-reparieren-ohne-rueckfrage.md)).

### Täglicher Lauf

- **Wo:** auf dem Server unter `~/henemm-buchfuhrung`, per Cron um 05:17 UTC: `scripts/taeglicher-lauf.sh` (Einzelheiten: [docs/einrichtung.md](docs/einrichtung.md), Abschnitt 6).
- **Erfolg:** Nur ein vollständig gelungener Lauf erneuert `~/backups/belege-lauf.success`. Ist der Stempel älter als 26 Stunden, sollte das Server-Monitoring warnen. Protokoll: `~/backups/belege-lauf.log`.
