# „Auf Neueres prüfen“ und „Aktualisieren“ bei der Versionszeile (#237)

Teil von #234, Regel ADR-0033 (Muster der erprobten PWAs als eigene Kopie). Vorbild ist Paula #25 (event-planer PR #32), dort selbst eine Kopie von Friedas `swPruefen()` (Frieda #705) und Kotobas „wartet auch nach Später“. Baut auf #236 auf: Die Versionszeile steht unten im Tastenkürzel-Blatt (`#version`), die Karte „Neue Version verfügbar“ (`#neu`, #27) bleibt unverändert. Alle Daten in Tests und Bildern sind erfunden.

## Ziel

Im Tastenkürzel-Blatt kann man unter der Versionszeile selbst nach einer neueren Fassung suchen lassen und bekommt eine kurze, ehrliche Rückmeldung. Wartet schon eine neue Fassung, auch nachdem man auf der Karte „Später“ gewählt hat, steht dort „Aktualisieren“ und wechselt sofort.

## Gestaltung

Entwurf A (wie Paula #25, Variante A): ein Block direkt unter der Versionszeile mit Statuszeile und einem Knopf. Verworfen: B (Verweis „Aktualisieren“ in derselben Zeile wie das Wort), weil Paula und Frieda den Knopf unter der Zeile führen (ADR-0033) und ein eigener Knopf mit 44 px Höhe besser zu treffen ist. Bilder: `docs/artifacts/versionszeile-pruefen-aktualisieren/`.

- **In Ruhe:** Knopf „Auf Neueres prüfen“ (ruhiger Knopf `btn quiet`), keine Statuszeile.
- **Während der Prüfung:** Knopf gesperrt, Statuszeile „Prüfe …“; wird eine Fassung gefunden und geladen: „Neue Version wird geladen …“.
- **Nichts Neues:** „Aktuell: Es gibt keine neuere Version.“, Knopf wieder frei.
- **Ohne Netz:** „Ohne Netz nicht prüfbar.“ **Störung:** „Gerade nicht prüfbar. Bitte später noch einmal.“
- **Fassung wartet** (nach der Prüfung, beim Öffnen des Blatts oder während es offen ist, auch nach „Später“): Statuszeile „Neue Version verfügbar: ‹Wort›“ (ohne bekanntes Wort „Neue Version verfügbar“), Knopf „Aktualisieren“ als Hauptknopf (`btn`).

## Festlegungen

- **F1 Markup:** In `index.html` unter `#version`: `<div class="version-block" id="versionBlock" hidden><p id="versionStatus" role="status"></p><button type="button" class="btn quiet" id="versionKnopf"></button></div>`. Sichtbar nur, wenn der Helfer (Service Worker) angemeldet ist; ohne Helfer bleibt nur die Versionszeile.
- **F2 Prüfen (Kopie von Paulas `helferPruefen`):** ohne `navigator.onLine` sofort `version.offline`. Sonst `reg.update()`; liegt danach weder `installing` noch `waiting` vor, genau eine zweite `update()` (der Browser kann den Tipp mit einer schon laufenden Prüfung zusammenlegen, die `sw.js` vor dem neuen Stand gelesen hat). Installiert ein Helfer: `version.laedt` zeigen und bis 90 s auf das Ende des Ladens warten. Wartet danach eine Fassung (`wartet()`): Zustand „wartet“. Scheiterte `update()`, lädt der Helfer nach 90 s noch oder wurde er verworfen (`redundant`): `version.fehler`, nie `version.aktuell`. Sonst `version.aktuell`.
- **F3 Zustand aus einer Funktion** (`versionBlock(meldung)`): setzt nur Texte, Klasse und `disabled`, damit Fokus und Knopf stehen bleiben. Aufgerufen beim Öffnen des Blatts, nach der Anmeldung des Helfers, wenn ein neuer Helfer `installed` meldet, und am Ende einer Prüfung.
- **F4 Aktualisieren:** der Knopf ruft das vorhandene `uebernehmen()` (wie `#neuLaden`). Danach bleibt er gesperrt bis zum Neuladen, auch nach Schließen und erneutem Öffnen des Blatts (`gewollt`).
- **F5 Wort der wartenden Fassung:** über das vorhandene `helferWort(w)` (#236).
- **F6 Texte** nur im Katalog `texte_de.py`, nichts fest in `app.js`: `version.pruefen` „Auf Neueres prüfen“, `version.pruefe` „Prüfe …“, `version.laedt` „Neue Version wird geladen …“, `version.aktuell` „Aktuell: Es gibt keine neuere Version.“, `version.offline` „Ohne Netz nicht prüfbar.“, `version.fehler` „Gerade nicht prüfbar. Bitte später noch einmal.“, `version.da` „Neue Version verfügbar: {wort}“. Ohne Wort: vorhandenes `neu.titel`; Knopf beim Warten: vorhandenes `neu.laden` „Aktualisieren“.
- **F7 Unverändert:** Karte `#neu`, „Später“, das Nachsehen beim Zurückkehren und alle 30 Minuten, `sw.js`, der Dienst.

## Acceptance Criteria

- **AC-1:** Ist der Helfer angemeldet, zeigt das Tastenkürzel-Blatt unter der Versionszeile den Knopf „Auf Neueres prüfen“ ohne Statuszeile; meldet sich der Helfer erst nach dem Öffnen an, erscheint der Knopf im offenen Blatt.
- **AC-2:** Nach dem Tipp auf „Auf Neueres prüfen“ ist der Knopf gesperrt und die Statuszeile zeigt „Prüfe …“, solange die Prüfung läuft (`sw.js` im Test verzögert).
- **AC-3:** Gibt es keinen neuen Stand, wird `sw.js` genau zweimal abgerufen, danach steht „Aktuell: Es gibt keine neuere Version.“ und der Knopf ist wieder frei.
- **AC-4:** Gibt es einen neuen Stand, wird `sw.js` genau einmal abgerufen; während des Ladens steht „Neue Version wird geladen …“ (Datei des Vorrats im Test verzögert), danach „Neue Version verfügbar: ‹Wort der neuen Fassung›“ und der Knopf heißt „Aktualisieren“.
- **AC-5:** Läuft beim Tipp schon eine Prüfung des Browsers, die `sw.js` vor dem neuen Stand gelesen hat, findet die zweite Prüfung die neue Fassung (Zustand wie AC-4).
- **AC-6:** Ohne Netz steht nach dem Tipp „Ohne Netz nicht prüfbar.“, ohne Abruf von `sw.js`.
- **AC-7:** Antwortet der Dienst auf `sw.js` mit einem Fehler (503), steht „Gerade nicht prüfbar. Bitte später noch einmal.“
- **AC-8:** Scheitert das Laden der gefundenen Fassung (eine Datei des Vorrats fehlt) oder dauert es länger als 90 s (Uhr im Test vorgestellt), steht „Gerade nicht prüfbar. Bitte später noch einmal.“, nie „Aktuell: …“.
- **AC-9:** Wartet eine Fassung und hat man auf der Karte „Später“ gewählt, zeigt das danach geöffnete Blatt „Neue Version verfügbar: ‹Wort›“ und „Aktualisieren“; der Tipp lädt die Seite genau einmal neu, danach zeigt die Versionszeile das neue Wort.
- **AC-10:** Nach dem Tipp auf „Aktualisieren“ im Blatt bleibt der Knopf gesperrt, auch nach Schließen und erneutem Öffnen des Blatts, bis die Seite neu lädt.
- **AC-11:** Ist das Blatt offen, während eine neue Fassung fertig lädt, wechselt der Block von selbst zu „Neue Version verfügbar: ‹Wort›“ und „Aktualisieren“; ein fokussierter Knopf behält den Fokus.
- **AC-12:** Der Block hat in hell und dunkel keine axe-Befunde; alle neuen Wortlaute stehen im Katalog `texte_de.py` und keiner fest in `app.js`.
- **AC-13:** Die Karte „Neue Version verfügbar“ mit „Später“ und „Aktualisieren“ verhält sich unverändert (vorhandene Tests zu #27, #61, #236 bleiben grün).

## Scope

App-Code: `src/belege/web/app.js` (Prüfen, Block, Aufrufe; etwa 50 Zeilen), `src/belege/web/index.html` (Block, 1 Zeile), `src/belege/web/app.css` (Block, etwa 3 Zeilen), `src/belege/texte_de.py` (7 Texte). Vier Dateien, etwa 60 Zeilen. Keine neuen Abhängigkeiten, Berechtigungen, Speicherschlüssel oder Dienst-Änderungen. Doku: Abschnitt in `README.md` bzw. der Web-App-Doku, wo #236 beschrieben ist. Nicht dabei: „Was ist neu“ (#238), Änderungen an der Karte `#neu`.

## Test Plan

Rot zuerst in `tests/test_oberflaeche.py`, Chromium und WebKit: Friedas vier Fälle als Kopie (verzögertes `sw.js` → AC-2/AC-5, kein neuer Stand mit genau zwei Anfragen → AC-3, ohne Netz → AC-6, Fund bei der ersten Prüfung → AC-4), dazu Störung (AC-7), gescheitertes und zu langes Laden (AC-8), „wartet nach Später“ (AC-9), gesperrt nach Tipp (AC-10), Nachziehen im offenen Blatt und Anmeldung nach dem Öffnen (AC-11, AC-1), axe hell/dunkel (AC-12). Die Stellschrauben (`sw.js` verzögern oder 503, Vorratsdatei verzögern oder 404, Anfragen zählen) sitzen als Test-Middleware wie Paulas `helfer_dienst`, nicht im Dienst. `tests/test_dienst.py`: Katalog um die neuen Texte ergänzen (AC-12). Danach die betroffenen Testdateien komplett.

## Definition of Done

Alle AC erfüllt, betroffene Tests grün in Chromium und WebKit, Ablauf im Browser selbst durchgespielt (Desktop 1440 × 900), ausgeliefert nach `docs/betrieb.md`, Stand und Bilder im Issue.
