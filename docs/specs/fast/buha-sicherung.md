# Mini-Spec: BuHa, Sicherung und Ausfallwarnung

Issue: #50 (Epic #35). Workflow: `buha-sicherung-50`, Fast Track.

## Problem und Ziel

Anmeldungen, Einstellungen und Zugänge von BuHa liegen nur auf dem Server, und ein Ausfall des Dienstes fällt niemandem auf. Künftig wird jede Nacht geprüft gesichert, auch außerhalb des Servers, und bei einem Ausfall kommt eine Warnung.

## Scope

| Datei | Inhalt |
|---|---|
| Server-Sicherung (außerhalb des Repos) | Block „BuHa“, Archiv geht in den bestehenden Off-Site-Lauf |
| Server-Monitoring (außerhalb des Repos) | `check_buha` auf `https://buha.example.com/api/gesundheit`, Präfix `buha-` in `NON_CRITICAL_PREFIXES` |
| Tests zu Sicherung und Monitoring (außerhalb des Repos) `test_backup_buha.py`, `test_monitor_buha.py` | Tests |
| `docs/betrieb.md` | Abschnitte Sicherung, Wiederherstellung, Ausfallwarnung |

Nicht dabei: das Belegarchiv (liegt im Bucket), `manifest.jsonl` (neu aufbaubar), ein eigener Heartbeat oder Uptime-Monitor.

## Festlegungen

- Gesichert werden: `daten/anmeldung/anmeldung.sqlite` (Kopie über `sqlite3 .backup`, nie die laufende Datei), `daten/zustand.json`, `~/.config/buha/buha.env`, `config.toml`, `token.json`, `credentials.json`, `belege-job.key.json`.
- Archiv `buha-data_<datum>.tar.gz` unter `~/backups`, Rechte 600, lokal 30 Tage; die unverpackte Zwischenkopie wird gelöscht.
- Ein Fehler bei BuHa bricht die Sicherung der anderen Projekte nicht ab, verhindert aber den gemeinsamen Heartbeat.
- Als eingerichtet gilt BuHa, sobald `~/.config/buha/buha.env` oder `anmeldung.sqlite` vorhanden ist; dann ist jede fehlende Datei ein Fehler. Nur wenn beide fehlen, tut der Block nichts.
- Die Warnung kommt erst beim zweiten Fehlschlag in Folge, damit ein Neustart des Dienstes keinen Alarm auslöst.

## Acceptance Criteria

- **AC-1:** Ein Sicherungslauf erzeugt ein Archiv, das alle sieben genannten Dateien enthält; die Datenbank-Kopie besteht `integrity_check` mit `ok`.
- **AC-2:** Fehlt eine der Dateien oder scheitert Kopie oder Prüfung, meldet der Lauf den Fehler und pingt den Heartbeat nicht; die übrigen Sicherungen laufen weiter.
- **AC-3:** Das Archiv ist Teil des verschlüsselten Off-Site-Laufs, hat lokal die Rechte 600 und wird nach 30 Tagen gelöscht.
- **AC-4:** Aus dem Archiv lassen sich die Dateien in einen Wegwerf-Ordner zurückholen; die Datenbank ist dort lesbar und enthält die erwarteten Tabellen.
- **AC-5:** Antwortet `/api/gesundheit` zweimal in Folge nicht mit 200 und `"ok": true`, warnt der Monitor einmal und meldet später die Erholung.
- **AC-6:** Die Ausfallwarnung zählt als nicht kritisch: der gemeinsame Heartbeat des Server-Monitors bleibt davon unberührt.

## Nachweis

Tests führen den BuHa-Block und `check_buha` mit Wegwerf-Ordnern aus. Danach am Server einmal echt: Block laufen lassen, in einen Wegwerf-Ordner zurückholen, und die Warnung einmal gegen eine nicht erreichbare Adresse auslösen, ohne BuHa anzuhalten.

## Test Plan

- `tests/test_backup_buha.py` (außerhalb des Repos): vollständiges Archiv und bestandene Prüfung (AC-1), fehlende Datei (auch verschwundene Datenbank bei vorhandener Umgebungsdatei) oder kaputte Datenbank ohne Heartbeat, nicht eingerichtet ohne Wirkung (AC-2), Off-Site, Rechte und Aufräumen (AC-3), Zurückholen in einen Wegwerf-Ordner (AC-4).
- `tests/test_monitor_buha.py` (außerhalb des Repos): erster Fehlschlag still, zweiter warnt, Erholung (AC-5), nicht kritisch (AC-6).
- Beide Testdateien zuerst rot, dann grün; danach der echte Durchlauf aus „Nachweis“.

## Definition of Done

- Tests grün, Änderung in beiden Repos übernommen und am Server aktiv.
- Ein echter Sicherungslauf und eine Wiederherstellung in einen Wegwerf-Ordner sind belegt, der Ordner ist danach gelöscht.
- Die Warnung wurde einmal ausgelöst, `docs/betrieb.md` ist ergänzt, Ergebnis steht in #50.
