# Mini-Spec: Claude im gehärteten Dienst lauffähig (#222)

Teil von #204, Folge von #206/#207/#208 (ADR-0032). Der Dienst `buha` läuft mit `ProtectHome=tmpfs`: das Home ist leer,
`claude` ist nicht im Pfad, eine Anmeldung fehlt, die Speichergrenze (300 M) ist für das Programm zu klein.
Entscheidung des Leitstands (27.12.2026): Möglichkeit 1 aus dem Ticket, eine eigene schmale Anmeldung nur für BuHa.

## Ziel

`claude -p` läuft im Schutzraum des Dienstes mit einer eigenen, schmalen Anmeldung. Danach kann `[hinweis] claude = true`
gesetzt werden, und Hinweise ohne Regeltreffer bekommen einen Vorschlag oder eine Rückfrage statt „Nicht gedeutet“.

## Scope

Keine Programmänderung. Betroffen: `betrieb/buha.service`, `tests/test_dienst.py` (Dienstdatei-Test),
`scripts/claude-anmeldung.sh` (neu), `scripts/claude-pruefen.sh` (neu), `docs/betrieb.md`, `docs/adr/0032-…md` (Status),
`config.example.toml` (Kommentar). Geschätzt 80 Zeilen Skript, 15 Zeilen Dienstdatei, Doku, Testanpassung.

## Festlegungen

- **Programm nur lesend:** `BindReadOnlyPaths=-/home/buha/.local/bin/claude` bindet genau die eine Datei (das Programm, nicht
  den Ordner `~/.local/bin` und nicht `~/.claude`) in das leere Home; `PATH` enthält `/home/buha/.local/bin`. Das `-` lässt
  den Dienst auch ohne Claude starten (der Schalter `[hinweis] claude` ist ohnehin aus).
- **Eigene Anmeldung:** `Environment=CLAUDE_CONFIG_DIR=/home/buha/henemm-buchfuhrung/daten/claude` (liegt im schon
  schreibbaren `daten/`, nie im Klon-Stand). Das langlebige Token aus `claude setup-token` steht als
  `CLAUDE_CODE_OAUTH_TOKEN` nur in der Umgebungsdatei des Dienstes (Rechte 600), nie in der Dienstdatei. Der Dienst sieht
  weiter nicht die volle `~/.claude`.
- **Speichergrenze:** `MemoryMax=1G` (vorher 300M); Claude läuft nur kurz und einzeln im Hintergrund, der Server hat Reserve.
- **Anmeldeschritt für den Betreiber:** `scripts/claude-anmeldung.sh` nimmt das Token ohne Anzeige entgegen, prüft die Form,
  schreibt es mit Rechten 600 in die Umgebungsdatei (ersetzt eine alte Zeile) und ruft die Prüfung auf.
- **Nachweis:** `scripts/claude-pruefen.sh` startet `claude -p` mit denselben Schutzeinstellungen wie der Dienst
  (`systemd-run` mit den Werten aus `systemctl show buha`, Umgebungsdatei, `CLAUDE_CONFIG_DIR`, kein `ANTHROPIC_API_KEY`) und
  meldet nur „ok“ oder die Art des Fehlers (kein Programm, keine Anmeldung, Zeit, Speicher), nie Inhalte oder das Token.
- **Einschalten erst nach dem Nachweis:** `[hinweis] claude = true` in der `config.toml` auf dem Server, Dienst neu starten,
  ein erfundener Hinweis ohne Regeltreffer bekommt Vorschlag oder Rückfrage. Der Server-Klon ändert sich nur über die
  Auslieferung; die Dienstdatei wird wie in `docs/betrieb.md` beschrieben per `sudo cp` und `daemon-reload` übernommen.
- **Verworfen:** volle `~/.claude` und `~/.local` einbinden (Dienst sähe alle Anmeldungen und Verläufe aller Projekte);
  Deutung aus dem Dienst lösen (kippt ADR-0032).

## Acceptance Criteria

- **AC-1:** Given die Dienstdatei `betrieb/buha.service` / When sie geprüft wird / Then bindet sie nur die eine Datei `claude` lesend ein (nicht `~/.claude`, nicht `~/.local`), setzt `CLAUDE_CONFIG_DIR` auf einen Ordner unter `daten/` und `MemoryMax` auf mindestens 1G, und die bisherigen Härtungswerte bleiben.
- **AC-2:** Given die Dienstdatei / When sie geprüft wird / Then steht darin kein Token und keine Zugangsdaten (`CLAUDE_CODE_OAUTH_TOKEN` kommt nur aus der Umgebungsdatei).
- **AC-3:** Given ein Token von `claude setup-token` / When `scripts/claude-anmeldung.sh` es entgegennimmt / Then landet es mit Rechten 600 genau einmal als `CLAUDE_CODE_OAUTH_TOKEN` in der Umgebungsdatei, eine falsch geformte Eingabe wird abgelehnt, und das Token erscheint nie in der Ausgabe.
- **AC-4:** Given der Dienst auf dem Server mit der neuen Dienstdatei (nachgelagert) / When `scripts/claude-pruefen.sh` läuft / Then antwortet `claude -p` im Schutzraum des Dienstes und das Skript meldet „ok“.
- **AC-5:** Given `[hinweis] claude = true` auf dem Server (nachgelagert) / When ein erfundener Hinweis ohne Regeltreffer geschrieben wird / Then bekommt er einen Vorschlag oder eine Rückfrage statt „Nicht gedeutet“.
- **AC-6:** Given `docs/betrieb.md` und ADR-0032 / When sie gelesen werden / Then beschreiben sie die schmale Anmeldung, den einen Anmeldeschritt, die Prüfung und den Rückbau (Token aus der Umgebungsdatei entfernen, `claude = false`).

## Test Plan

- **AC-1, AC-2:** Test in `tests/test_dienst.py` liest `betrieb/buha.service` (Bind-Pfade, `CLAUDE_CONFIG_DIR`, `MemoryMax`, kein Token).
- **AC-3:** Test ruft `scripts/claude-anmeldung.sh` mit Wegwerf-Umgebungsdatei und erfundenem Token auf (Rechte, einmalige Zeile, Ablehnung, keine Ausgabe des Tokens).
- **AC-4, AC-5, AC-6:** Nachweis auf dem Server mit erfundenem Hinweis; Doku per Lesen.

## Definition of Done

- Build und Tests grün, Dienstdatei und Skripte geprüft, Doku und ADR angepasst, Nachweis AC-4/AC-5 im Issue belegt, Issue erst nach dem Nachweis geschlossen.
