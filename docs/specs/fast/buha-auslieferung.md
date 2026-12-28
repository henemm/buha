# Mini-Spec: BuHa, Auslieferung nach grünen Tests

Issue: #51 (Epic #35, abgeteilt aus #14). Workflow: `buha-auslieferung-51`, Fast Track.

## Problem und Ziel

Ein neuer Stand von BuHa kommt heute nur von Hand auf den Server (`docs/betrieb.md`: `git pull`, `pip install`, Neustart). Das wird vergessen und kann, zur falschen Zeit gemacht, den täglichen Beleglauf (05:17 UTC, derselbe Klon) stören. Künftig spielt ein Skript alle 5 Minuten den neuesten Stand von `main` ein, sobald die Tests für genau diesen Stand grün sind; scheitert etwas, läuft der alte Stand weiter und es kommt eine Warnung.

## Scope

| Datei | Inhalt |
|---|---|
| `scripts/auslieferung.sh` (neu) | Auslieferungsskript |
| `tests/test_auslieferung.py` (neu) | Tests mit nachgebauten `git`, `gh`, `flock`, `sudo`, `curl`, `date`, Muster `tests/test_taeglicher_lauf.py` |
| `docs/betrieb.md`, `docs/einrichtung.md` | Abschnitt „Auslieferung“ (Pause, Stand-Dateien, Rücknahme, Cron), Satz „bis #51 von Hand“ ersetzt |
| Server-Monitoring (außerhalb des Repos) | Teil-Check `check_buha_auslieferung`, nicht kritisch (Präfix `buha-`) |
| Server (kein Repo) | Crontab-Zeile, `/etc/sudoers.d/buha-auslieferung` |

Nicht dabei: neue Funktionen in BuHa, Änderungen am täglichen Lauf selbst. Verworfen (laut Issue): eigener Klon (zwei Codestände auf denselben Daten), GitHub-Action mit SSH (Serverschlüssel bei GitHub).

## Festlegungen

- **Ort:** derselbe Klon `~/henemm-buchfuhrung`, nur `origin/main`, fast-forward (`git merge --ff-only`); ist der Ordner schon weiter vorgezogen als der einzuspielende Commit, zurück auf diesen (`git reset --keep`, #386). Ein Klon mit lokalen Änderungen, eigenen Commits (nicht auf `origin/main`) oder einem anderen Zweig wird nicht angefasst (Fehler, kein Stempel).
- **Stand-Dateien** unter `daten/auslieferung/`: `ausgeliefert` (Commit, der läuft), `gescheitert` (Commit, dessen Einspielen gescheitert ist; wird nicht noch einmal versucht), `rot` (Commit mit roten Tests, für den schon gewarnt wurde; sperrt nicht). Ohne `ausgeliefert` gilt der jetzige `HEAD` als ausgeliefert (erster Lauf übernimmt ihn, statt ihn neu einzuspielen).
- **Tests grün:** `gh run list --workflow Tests --commit <sha> --event push -L 1`. Kein Lauf oder noch laufend: warten (Stempel ja). Rot: `rot` setzen, eine Warnung je Commit, nichts einspielen; wird der Lauf desselben Commits wiederholt und grün, spielt der nächste Lauf ihn ein.
- **Sperre:** nur unter `flock -n daten/lauf.lock` (dieselbe Sperre wie `scripts/taeglicher-lauf.sh`); ist sie belegt, endet der Lauf still und versucht es 5 Minuten später.
- **Fenster:** zwischen 05:00 und 07:00 UTC wird nichts eingespielt (Lauf ab 05:17, höchstens 2×45 min).
- **Pause:** Existiert `daten/auslieferung.aus`, tut das Skript nichts (Stempel ja, Monitor zeigt „pausiert“).
- **Einspielen:** fast-forward, `.venv/bin/pip install -e '.[google,web]'`, Rauchtest `.venv/bin/belege --help`, dann `sudo systemctl restart buha buha-abnahme` und je Dienst bis zu 30 s `/api/gesundheit` (8437, 8438) mit 200 und `"ok": true`.
- **Rücknahme:** Scheitert ein Schritt ab dem fast-forward, `git reset --hard <alter Stand>`, `pip install` erneut, beide Dienste neu starten und prüfen; `gescheitert` setzen; Warnung per das Benachrichtigungsskript (`AUSLIEFERUNG_MELDEN`, Aufruf mit `--topic actions`) mit Commit und Grund (höchstens 3 Zeilen), ob der alte Stand wieder antwortet. Keine Meldung bei Erfolg (Regel: keine „erledigt“-Meldungen); je gescheitertem Commit genau eine Warnung.
- **Erfolgsstempel** `~/backups/buha-auslieferung.success` nur, wenn der laufende Stand dem von `main` entspricht oder `main` nur auf seine Tests wartet, sowie in Pause und Fenster. Nie bei rotem Commit, gescheitertem Einspielen, gesperrtem Klon oder nicht erreichbarem GitHub.
- **Monitor:** Stempel älter als 45 min (Fenster: 2 h 15 min) → eine Warnung, Erholung wird gemeldet; Pause zählt als in Ordnung.
- **Cron:** `*/5 * * * *`, Ausgabe über `log-timestamp.sh` nach `~/backups/buha-auslieferung.log`.
- **sudoers:** `buha ALL=(root) NOPASSWD: /usr/bin/systemctl restart buha buha-abnahme`, geprüft mit `visudo -c`.
- **Warum auch `buha-abnahme`:** Die nur lesende Abnahme-Instanz (#62) entstand nach dem Ticket und läuft aus demselben Klon und derselben `.venv`. Ohne Neustart liefe sie mit dem alten Programm im Speicher gegen den neuen Stand auf der Platte weiter; der Neustart ist also Teil von „Neustart von buha“ (technische Folge, keine neue Befugnis: der Dienstbenutzer darf beide Dienste heute schon neu starten).

## Acceptance Criteria

- **AC-1:** Given ein neuer Commit auf main, dessen Tests grün sind / When das Skript läuft / Then wird er per fast-forward eingespielt, beide Dienste werden neu gestartet, antworten gesund, `ausgeliefert` nennt den Commit und der Stempel wird erneuert.
- **AC-2:** Given ein neuer Commit, dessen Tests rot sind / When das Skript läuft / Then bleibt der alte Stand, `rot` nennt den Commit, es kommt genau eine Warnung und kein Stempel; ein weiterer Lauf warnt nicht erneut; endet ein wiederholter Lauf desselben Commits grün, wird er eingespielt.
- **AC-3:** Given ein neuer Commit, dessen Tests noch laufen oder fehlen / When das Skript läuft / Then wird nichts eingespielt, keine Warnung, aber der Stempel erneuert.
- **AC-4:** Given das Einspielen scheitert (pip, Rauchtest, Neustart oder Gesundheit) / When das Skript läuft / Then steht der Klon wieder auf dem alten Commit, die Dienste laufen mit ihm, `gescheitert` ist gesetzt, eine Warnung nennt Commit und Grund, kein Stempel.
- **AC-5:** Given der tägliche Lauf hält `daten/lauf.lock` oder es ist zwischen 05:00 und 07:00 UTC / When das Skript läuft / Then wird nichts eingespielt und der Klon nicht berührt.
- **AC-6:** Given die Datei `daten/auslieferung.aus` existiert / When das Skript läuft / Then tut es nichts außer dem Stempel, und der Monitor meldet „pausiert“.
- **AC-7:** Given lokale Änderungen im Klon, ein anderer Zweig oder GitHub nicht erreichbar / When das Skript läuft / Then wird nichts verändert und kein Stempel gesetzt.
- **AC-8:** Given der Stempel ist älter als 45 min (außerhalb des Fensters) / When `monitor.sh` läuft / Then warnt `check_buha_auslieferung` einmal als nicht kritisch und meldet die Erholung, sobald wieder gestempelt wird.

## Was darf sich nicht ändern

- Der tägliche Lauf, seine Sperre und sein Stempel; das Archiv (GoBD) wird nie berührt.
- Die Dienstdateien `buha.service`, `buha-abnahme.service` und ihre Härtung.
- Der Weg von Hand aus `docs/betrieb.md` funktioniert weiter (nach Pause).

## Test Plan

- [ ] `tests/test_auslieferung.py`: je AC-1 bis AC-7 ein Fall mit echtem Wegwerf-Git (Ursprung und Klon in `tmp_path`), nachgebautem `gh`/`sudo`/`curl`/`flock`/`date`/Telegram; zuerst rot.
- [ ] Server-Monitoring: Test für `check_buha_auslieferung` (frisch, alt, fehlt, pausiert), AC-8.
- [ ] Am Server einmal echt: nach Merge den ersten Lauf im Log ansehen (übernimmt `HEAD`, stempelt), dann diesen Auslieferungs-Commit selbst durch das Skript einspielen lassen (AC-1 im Betrieb) und `monitor.sh --status` zeigen.

## Definition of Done

- Alle AC belegt, Tests und CI grün (beide Repos), Belege im Issue #51.
- Cron und sudoers auf dem Server eingerichtet, erster echter Durchlauf belegt, Doku aktualisiert.
