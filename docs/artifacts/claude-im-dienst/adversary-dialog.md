# Adversary Dialog — claude-im-dienst
Spec: docs/specs/fast/claude-im-dienst.md
Datum: 2026-12-27 12:53

## Checkliste
- [x] **AC-1:** Given die Dienstdatei `betrieb/buha.service` / When sie geprüft wird / Then bindet sie nur die eine Datei `claude` lesend ein (nicht `~/.claude`, nicht `~/.local`), setzt `CLAUDE_CONFIG_DIR` auf einen Ordner unter `daten/` und `MemoryMax` auf mindestens 1G, und die bisherigen Härtungswerte bleiben. — Beleg: Code reference
- [x] **AC-2:** Given die Dienstdatei / When sie geprüft wird / Then steht darin kein Token und keine Zugangsdaten (`CLAUDE_CODE_OAUTH_TOKEN` kommt nur aus der Umgebungsdatei). — Beleg: Code reference
- [x] **AC-3:** Given ein Token von `claude setup-token` / When `scripts/claude-anmeldung.sh` es entgegennimmt / Then landet es mit Rechten 600 genau einmal als `CLAUDE_CODE_OAUTH_TOKEN` in der Umgebungsdatei, eine falsch geformte Eingabe wird abgelehnt, und das Token erscheint nie in der Ausgabe. — Beleg: Code reference
- [x] **AC-4:** Given der Dienst auf dem Server mit der neuen Dienstdatei (nachgelagert) / When `scripts/claude-pruefen.sh` läuft / Then antwortet `claude -p` im Schutzraum des Dienstes und das Skript meldet „ok“. — Beleg: Code reference
- [x] **AC-5:** Given `[hinweis] claude = true` auf dem Server (nachgelagert) / When ein erfundener Hinweis ohne Regeltreffer geschrieben wird / Then bekommt er einen Vorschlag oder eine Rückfrage statt „Nicht gedeutet“. — Beleg: Code reference
- [x] **AC-6:** Given `docs/betrieb.md` und ADR-0032 / When sie gelesen werden / Then beschreiben sie die schmale Anmeldung, den einen Anmeldeschritt, die Prüfung und den Rückbau (Token aus der Umgebungsdatei entfernen, `claude = false`). — Beleg: Code reference

## Dialog

### Runde 1
**Adversary:** AC-1/AC-2 Dienstdatei: bindet sie nur die Datei claude, CLAUDE_CONFIG_DIR unter daten/, MemoryMax>=1G, Haertung erhalten, kein Token?
**Implementierer:** git diff betrieb/buha.service: `BindReadOnlyPaths=-/home/buha/.local/bin/claude`, `CLAUDE_CONFIG_DIR=/home/buha/henemm-buchfuhrung/daten/claude`, `MemoryMax=1G`; alle uebrigen Haertungszeilen unveraendert (nur Zeilen hinzugefuegt, MemoryMax ersetzt). Kein Token in der Datei. Tests test_222_ac1_*, test_222_ac2_* gruen (11 passed im Zielaufruf).
Code reference: betrieb/buha.service:36
Code reference: tests/test_dienst.py:5957

**Adversary:** AC-3 Skript brechen: Umgebungsdatei ohne Schlussnewline, alte Token-Zeile, Rechte 644 der Altdatei, falsch geformte Eingaben (Leerzeichen, Semikolon, CR, Praefix davor, leer, zu kurz), Zeilenumbruch im Token, Token in Ausgabe, Reste von Wegwerfdateien.
**Implementierer (selbst gemessen):** Datei `FOO=1\nCLAUDE_CODE_OAUTH_TOKEN=old\nBAR=2` (ohne Schlussnewline) -> `FOO=1\nBAR=2\nCLAUDE_CODE_OAUTH_TOKEN=<tok>\n`, genau eine Zeile, Rechte 600. Altdatei 644 -> 600. Datei ohne Newline am Ende + ohne Token -> `FOO=1\nCLAUDE_CODE_OAUTH_TOKEN=...` (grep -v haengt Newline an). Alle sechs Fehleingaben: rc=1, Datei nicht angelegt, Token nie in Ausgabe. Zweizeilige Eingabe: nur erste Zeile gelesen, keine EVIL=1-Zeile. Token ohne Schlussnewline am stdin: akzeptiert. Nicht beschreibbarer Ordner: rc!=0, kein Token in Ausgabe, keine Reste. Im Ordner keine `.XXXXXX`-Reste.
Code reference: scripts/claude-anmeldung.sh:25
Code reference: tests/test_dienst.py:6006

### Runde 2
**Adversary:** Runde 2, claude-pruefen.sh mit Dummy-claude/systemctl/systemd-run: Fehlerklassen und Token-Leck.
**Implementierer (gemessen):** Dummy `ok` -> "ok" rc0. Ausgabe "Invalid API key ... /login" -> keine Anmeldung. "command not found" -> kein Programm. exit 137 und kill -9 -> Speicher. Ausgabe mit geheimem Text (`sk-ant-leak`), exit 1 -> nur "Fehler: unbekannt (Ende-Code 1)", Inhalt wird nie ausgegeben. Alles rc=1 ausser ok.
Befunde:
F001 LOW edge_case: Exit 0 mit Text "login required, but ok" meldet "ok" (Wortgrenze-grep auf Gesamtausgabe, scripts/claude-pruefen.sh:41). Erfolg ist nicht streng die Antwort "ok"; Folge: seltene Falschmeldung bei Exit 0, praktisch nur wenn claude trotz Fehler 0 liefert.
F002 LOW edge_case: Ist die Umgebungsdatei ein Symlink, ersetzt `mv` den Link durch eine regulaere Datei (scripts/claude-anmeldung.sh:35); das Token landet dann nicht im Linkziel. Auf dem Server ist die Datei regulaer, kein Bruch der Spec.
F003 LOW spec-Klarstellung: Zeitfehler (Status 124) wird in der Pruefung nur ueber das aeussere `timeout` erkannt; `systemd-run --wait` kann den Code auf andere Weise liefern (scripts/claude-pruefen.sh:44). Nur auf dem Server pruefbar, gehoert zu AC-4 (nachgelagert).
AC-4/AC-5: Skript und docs/betrieb.md Abschnitt "Claude im Dienst" ermoeglichen sie (Pruefen, Einschalten erst nach ok, Rueckbau). AC-6: docs/betrieb.md und ADR-0032 beschreiben schmale Anmeldung, Anmeldeschritt, Pruefung, Rueckbau (Token-Zeile entfernen, claude=false).
Code reference: scripts/claude-pruefen.sh:41
Code reference: docs/betrieb.md:213
Code reference: docs/adr/0032-claude-deutet-zahlungshinweise-im-hintergrund.md:51
Code reference: config.example.toml:54

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**VERIFIED**

Alle AC-1..AC-6 belegt (AC-4/5 nachgelagert, ermoeglicht). Gesamtlauf der Suite ohne Fehler (nur Punkte). Nur LOW-Befunde F001-F003.

## Geprüfte Dateien

- sha256:8cfc3ff2d682bccb417b0a231364a62bfe62ffebd363f8c3be350c5df4b2cd51  betrieb/buha.service
- sha256:e0198ff540b12ca8b1e58a4e1a4829dd6d4eb57c60784aff077644ac79438de7  config.example.toml
- sha256:d797ce54e9ffe428c41d4d7fe2ff20f84ef18a59702ad280e80b95db04127cec  docs/adr/0032-claude-deutet-zahlungshinweise-im-hintergrund.md
- sha256:d29862552566c2343ad953901c0a933b87f352c46bf7de8cc856d88e5d17265f  docs/betrieb.md
- sha256:9d0841f5f2af0333213e70c1a5324c81bfc0f0f9b5d3f61db492f99c3ee7083e  scripts/claude-anmeldung.sh
- sha256:9bd33497f4d246d8f0815b9b88ab52a4d3f2fa65ab5352383f54e2385c45559b  scripts/claude-pruefen.sh
- sha256:3a8dac02c8220861c08cdb79129e27fa46cb016818c18c315f066d9cd4fcde33  tests/test_dienst.py

## Prüfbasis

- base: 1a0d37cc391bc1c51a28d0fdf55f5e773d651462
- blob:cb4867be2dc5be3d960637f1d6d076b3cbb41cbb  betrieb/buha.service
- blob:69a5cd750f6d1477d2c4167972b44f09ca434b7c  config.example.toml
- blob:54e4ef45a793ea6c7224662959218fa10e916746  docs/adr/0032-claude-deutet-zahlungshinweise-im-hintergrund.md
- blob:9f9400fab4103b1ebc1f2b7c2d9002588541f0ff  docs/betrieb.md
- blob:0a98e84485d89d6ead12957caff72f34e82cfba5  scripts/claude-anmeldung.sh
- blob:efed8c11b5691f0298811b50ce201ceada343d70  scripts/claude-pruefen.sh
- blob:476907d120f88d30ffe25b003126ca16a6d3c59a  tests/test_dienst.py
- fp:f2ae0b205559e9e5645987ab2d2efa2cffec2f976fbfa0b1b5ca4ba8832fc4dc  betrieb/buha.service
- fp:d547dae894f5784dc45a3ef8b91cc63835cf2efc98c96813357ecfa2e9d1cd55  config.example.toml
- fp:75be0f33424a5da16e66d34ebfb24239a834ab550df9a938bdc2acc2ca385cc3  docs/adr/0032-claude-deutet-zahlungshinweise-im-hintergrund.md
- fp:592aabd3cb923dffc236e1fc24a842c9bedbc37cc5ad5cd6b98d485626e1baa5  docs/betrieb.md
- fp:765e72adb56d1ebfc238b1d8c60b798d2f67167d6a7bb35d2c77326dd600ade2  scripts/claude-anmeldung.sh
- fp:e755f69b9c29cb0ab4e29594051f803771d76be12f1a2e87267ff2067f1b45c0  scripts/claude-pruefen.sh
- fp:203855a43cbaf42458b9a216d14fa4a5fc1e70aab4e51707fa470586cff56563  tests/test_dienst.py
