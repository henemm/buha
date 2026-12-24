# Mini-Spec: Abnahme-Instanz für Claudes Sichtprüfung (#62)

Claude prüft BuHa selbst im Browser (ADR-0005), mit den produktiven Belegen nur lesend (ADR-0008, #62), ohne die Anmeldung im Betrieb anzufassen. Dazu läuft auf dem Server ein zweiter Dienst `buha-abnahme` aus demselben Klon, nur auf 127.0.0.1:8438, erreichbar per SSH-Tunnel.

## Acceptance Criteria
- **AC-1:** Given die Umgebung setzt `BUHA_NUR_LESEN=1` / When ein angemeldeter Aufruf `POST /api/aufgaben/{sha}/archivieren`, `…/weglassen` oder `…/zurueck` kommt / Then antwortet der Dienst mit 403 `{"fehler": "nur-lesen"}`, ohne die Sperre `daten/lauf.lock` zu nehmen, ohne Postfach oder Archiv zu öffnen und ohne `zustand.json` zu ändern.
- **AC-2:** Given `BUHA_NUR_LESEN` ist nicht gesetzt oder leer / When dieselben Aufrufe kommen / Then verhält sich der Dienst unverändert wie heute (Archivieren, Weglassen, Zurückholen funktionieren).
- **AC-3:** Given `BUHA_NUR_LESEN` hat einen anderen Wert als `1` oder leer (etwa `ja`) / When `belege dienst` startet / Then endet der Start mit einem Satz auf stderr und Rückgabewert 2, wie bei jeder anderen ungültigen Einstellung (kein stilles Abschalten der Sperre).
- **AC-4:** Given `BUHA_NUR_LESEN=1` / When Claude die Belegliste, ein Belegbild, die offene Liste oder die Anmeldung aufruft / Then funktionieren diese lesenden Wege und die Anmeldung per Code aus `BUHA_MAIL_DATEI` unverändert.
- **AC-5:** Given die neue Dienstdatei `betrieb/buha-abnahme.service` / When sie auf dem Server läuft / Then lauscht der Dienst nur auf 127.0.0.1:8438, sieht den ganzen Klon nur lesend (auch `daten/` und `token.json`), darf nur in `/home/buha/.local/share/buha-abnahme` schreiben, setzt `BUHA_NUR_LESEN=1`, `BUHA_MAIL_DATEI`, `BUHA_BASIS=http://127.0.0.1:8438`, eine erfundene `BUHA_ADRESSE` und hat weder EnvironmentFile noch SMTP-Kennwort; `systemd-analyze verify` meldet keinen Fehler.
- **AC-6:** Given der Dienst läuft auf dem Server / When Claude per `ssh -L 8438:127.0.0.1:8438` tunnelt, sich mit dem Code aus der Mail-Datei anmeldet und „Belege“ öffnet / Then zeigen Chrome Liste und Belegbilder aus dem Archiv, und ein Klick auf „Archivieren“ oder „Weglassen“ ändert nichts (403); der Dienst `buha` des Betreibers läuft dabei unverändert weiter.

## Was darf sich nicht ändern
- Dienst `buha` (`betrieb/buha.service`, `~/.config/buha/buha.env`), seine Anmeldung und seine Adresse.
- Archiv und Index: kein Schreibweg aus der Abnahme-Instanz (GoBD, keine Probeläufe gegen das echte Archiv).
- Keine echten Belegdaten in Code, Tests, Doku oder Issues, auch keine Bildschirmfotos echter Belege.

## Manuelle Test-Schritte
1. Dienst auf dem Server einrichten und starten, `systemctl status buha-abnahme` und `ss -ltn` (nur 127.0.0.1:8438).
2. Tunnel, Anmeldung mit Code aus der Mail-Datei, Liste und Belegbilder in Chrome sichtbar, Archivieren ergibt 403.

## Inline-Test (wird während Implementierung geschrieben)
- [ ] tests/test_dienst.py (AC-1, AC-2, AC-4) und tests/test_anmeldung.py (AC-3), zuerst rot.

## Scope
- src/belege/anmeldung.py (Einstellung `nur_lesen`), src/belege/dienst.py (403 vor `_aendern`), betrieb/buha-abnahme.service (neu), docs/betrieb.md (Abschnitt Abnahme-Instanz), README.md (Variable `BUHA_NUR_LESEN`). Nicht: Oberfläche, Konnektor, buha.service.

## Definition of Done
- Alle Tests grün, gezielte Tests beweisen 403 und unveränderten zustand.json, Dienst läuft auf dem Server, Sichtprüfung über den Tunnel belegt, PR gemergt, Issue #62 geschlossen.

## Test Plan
- tests/test_dienst.py und tests/test_anmeldung.py (AC-1 bis AC-4) plus vollständiger Lauf von tests/; AC-5 per `systemd-analyze verify` auf dem Server; AC-6 per Chrome über den Tunnel.
