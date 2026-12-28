# „Auf Neueres prüfen“ und „Aktualisieren“ bei der Versionszeile (#237)

Teil von #234, Regel ADR-0033 (Muster der erprobten PWAs als eigene Kopie). Vorbild ist Paula #25 (event-planer PR #32), dort selbst eine Kopie von Friedas `swPruefen()` (Frieda #705) und Kotobas „wartet auch nach Später“. Baut auf #236 und #266 auf: #266 verlegt die Versionszeile aus dem Tastenkürzel-Blatt in das Konto-Menü oben rechts (`role="menu"`, Kopf ohne Menüpunkt-Rolle mit „Version“, Wort und `version.zeile`, darunter die Menüpunkte „Was ist neu ›“ und „Abmelden“). Die Karte „Neue Version verfügbar“ (`#neu`, #27) bleibt unverändert.

**Abhängigkeit:** Umsetzung erst, wenn #266 im Hauptstand ist; diese Spec baut auf dessen Markup und Menü-Steuerung. Ort nach Bedienkonzept henemm-infra#1035 (seltene Funktionen wie die Version im Konto-Menü), deshalb keine Vorlage an den PO. Alle Daten in Tests und Bildern sind erfunden.

## Ziel

Im Konto-Menü kann man direkt unter dem Versionskopf selbst nach einer neueren Fassung suchen lassen und bekommt eine kurze, ehrliche Rückmeldung. Wartet schon eine neue Fassung, auch nachdem man auf der Karte „Später“ gewählt hat, steht dort „Aktualisieren“ und wechselt sofort.

## Gestaltung

Entwurf A (wie Paula #25, Variante A): ein Block direkt unter dem Versionskopf des Konto-Menüs mit Statuszeile und einem Menüpunkt, vor „Was ist neu ›“ und „Abmelden“, durch die vorhandene Trennung des Menüs abgesetzt. Verworfen: B (Verweis „Aktualisieren“ in derselben Zeile wie das Wort), weil Paula und Frieda den Knopf unter der Zeile führen (ADR-0033) und ein eigener Knopf mit 44 px Höhe besser zu treffen ist. Bilder: `docs/artifacts/versionszeile-pruefen-aktualisieren/` (erste Fassung noch im Tastenkürzel-Blatt; die Bilder im Konto-Menü entstehen, sobald #266 im Hauptstand ist, und kommen ins Issue).

- **In Ruhe:** Menüpunkt „Auf Neueres prüfen“ (ruhige Darstellung wie die übrigen Menüpunkte), keine Statuszeile.
- **Während der Prüfung:** Menüpunkt gesperrt, Menü bleibt offen, Statuszeile „Prüfe …“; wird eine Fassung gefunden und geladen: „Neue Version wird geladen …“.
- **Nichts Neues:** „Aktuell: Es gibt keine neuere Version.“, Menüpunkt wieder frei.
- **Ohne Netz:** „Ohne Netz nicht prüfbar.“ **Störung:** „Gerade nicht prüfbar. Bitte später noch einmal.“
- **Fassung wartet** (nach der Prüfung, beim Öffnen des Menüs oder während es offen ist, auch nach „Später“): Statuszeile „Neue Version verfügbar: ‹Wort›“ (ohne bekanntes Wort „Neue Version verfügbar“), Menüpunkt „Aktualisieren“ in Akzentfarbe (hervorgehoben wie das Versionswort).

## Festlegungen

- **F1 Markup:** Im Konto-Menü von #266 direkt nach dem Versionskopf: `<div class="version-block" id="versionBlock" hidden><div id="versionStatus" aria-live="polite"></div><button type="button" role="menuitem" id="versionKnopf"></button></div>`. Kein `role="status"`, weil ein Menü nur Menüpunkte und Gruppen enthalten darf; `aria-live` am Element ohne Rolle sagt die Meldung trotzdem an. Sichtbar nur, wenn der Helfer (Service Worker) angemeldet ist, unabhängig vom Kopf (ohne Wort ist der Block der Anfang des Menüs); ohne Helfer bleibt das Menü wie in #266.
- **F1a Menü-Verhalten:** Der Versionsknopf ist ein normaler Menüpunkt in der Pfeil-, Pos1- und Ende-Steuerung von #266 und ist dort der erste Menüpunkt; ist der Block verborgen, überspringt die Steuerung ihn. Auslösen mit Klick, Enter oder Leertaste schließt das Menü **nicht**: Fokus und Menü bleiben, damit die Rückmeldung sichtbar ist. Gesperrt heißt `aria-disabled="true"` (nicht `disabled`), damit der Menüpunkt fokussierbar bleibt; ein Auslösen im gesperrten Zustand tut nichts. Tab, Esc und Klick außerhalb schließen wie in #266; eine laufende Prüfung läuft dann weiter.
- **F2 Prüfen (Kopie von Paulas `helferPruefen`):** ohne `navigator.onLine` sofort `version.offline`. Sonst `reg.update()`; liegt danach weder `installing` noch `waiting` vor, genau eine zweite `update()` (der Browser kann den Tipp mit einer schon laufenden Prüfung zusammenlegen, die `sw.js` vor dem neuen Stand gelesen hat). Installiert ein Helfer: `version.laedt` zeigen und bis 90 s auf das Ende des Ladens warten. Wartet danach eine Fassung (`wartet()`): Zustand „wartet“. Scheiterte `update()`, lädt der Helfer nach 90 s noch oder wurde er verworfen (`redundant`): `version.fehler`, nie `version.aktuell`. Sonst `version.aktuell`.
- **F3 Zustand aus einer Funktion** (`versionBlock(meldung)`, bekommt nur den Block, kennt den Ort nicht): setzt nur Texte, Klasse und `aria-disabled`, damit Fokus und Menüpunkt stehen bleiben. Ohne Meldung leitet sie den Zustand ab: Prüfung läuft → „Prüfe …“ und gesperrt; Fassung wartet → „Aktualisieren“; sonst Ruhe. Aufgerufen beim Öffnen des Menüs, nach der Anmeldung des Helfers, wenn ein neuer Helfer `installed` meldet, und am Ende einer Prüfung. Eine Meldung (Aktuell, ohne Netz, Störung) gilt bis zum Schließen des Menüs; beim nächsten Öffnen beginnt der Block wieder in Ruhe.
- **F4 Aktualisieren:** der Menüpunkt ruft das vorhandene `uebernehmen()` (wie `#neuLaden`). Danach bleibt er gesperrt bis zum Neuladen, auch nach Schließen und erneutem Öffnen des Menüs (`gewollt`).
- **F5 Wort der wartenden Fassung:** über das vorhandene `helferWort(w)` (#236).
- **F6 Texte** nur im Katalog `texte_de.py`, nichts fest in `app.js`: `version.pruefen` „Auf Neueres prüfen“, `version.pruefe` „Prüfe …“, `version.laedt` „Neue Version wird geladen …“, `version.aktuell` „Aktuell: Es gibt keine neuere Version.“, `version.offline` „Ohne Netz nicht prüfbar.“, `version.fehler` „Gerade nicht prüfbar. Bitte später noch einmal.“, `version.da` „Neue Version verfügbar: {wort}“. Ohne Wort: vorhandenes `neu.titel`; Menüpunkt beim Warten: vorhandenes `neu.laden` „Aktualisieren“.
- **F7 Unverändert:** Karte `#neu`, „Später“, das Nachsehen beim Zurückkehren und alle 30 Minuten, `sw.js`, der Dienst; aus #266 Kopf, „Was ist neu“, „Abmelden“ und das Schließen bei Tab, Esc und Klick außerhalb. Einzige Änderung an #266: der Block nach dem Kopf und das Überspringen verborgener Menüpunkte, falls dessen Steuerung das noch nicht tut.

## Acceptance Criteria

- **AC-1:** Ist der Helfer angemeldet, zeigt das geöffnete Konto-Menü direkt unter dem Versionskopf den Menüpunkt „Auf Neueres prüfen“ ohne Statuszeile, vor „Was ist neu“ und „Abmelden“; Enter auf „Konto“ fokussiert ihn als ersten Menüpunkt. Meldet sich der Helfer erst nach dem Öffnen an, erscheint er im offenen Menü. Ohne Helfer fehlt der Block, und das Menü verhält sich wie in #266 (dessen Tests bleiben grün).
- **AC-2:** Nach dem Tipp (Klick, Enter oder Leertaste) auf „Auf Neueres prüfen“ bleibt das Menü offen, der Fokus auf dem Menüpunkt, dieser ist gesperrt (`aria-disabled="true"`) und die Statuszeile zeigt „Prüfe …“, solange die Prüfung läuft (`sw.js` im Test verzögert).
- **AC-3:** Gibt es keinen neuen Stand, wird `sw.js` genau zweimal abgerufen, danach steht im offenen Menü „Aktuell: Es gibt keine neuere Version.“ und der Menüpunkt ist wieder frei.
- **AC-4:** Gibt es einen neuen Stand, wird `sw.js` genau einmal abgerufen; während des Ladens steht „Neue Version wird geladen …“ (Datei des Vorrats im Test verzögert), danach „Neue Version verfügbar: ‹Wort der neuen Fassung›“ und der Menüpunkt heißt „Aktualisieren“.
- **AC-5:** Läuft beim Tipp schon eine Prüfung des Browsers, die `sw.js` vor dem neuen Stand gelesen hat, findet die zweite Prüfung die neue Fassung (Zustand wie AC-4).
- **AC-6:** Ohne Netz steht nach dem Tipp „Ohne Netz nicht prüfbar.“, ohne Abruf von `sw.js`.
- **AC-7:** Antwortet der Dienst auf `sw.js` mit einem Fehler (503), steht „Gerade nicht prüfbar. Bitte später noch einmal.“
- **AC-8:** Scheitert das Laden der gefundenen Fassung (eine Datei des Vorrats fehlt) oder dauert es länger als 90 s (Uhr im Test vorgestellt), steht „Gerade nicht prüfbar. Bitte später noch einmal.“, nie „Aktuell: …“.
- **AC-9:** Wartet eine Fassung und hat man auf der Karte „Später“ gewählt, zeigt das danach geöffnete Konto-Menü „Neue Version verfügbar: ‹Wort›“ und „Aktualisieren“; der Tipp lädt die Seite genau einmal neu, danach zeigt der Versionskopf das neue Wort.
- **AC-10:** Nach dem Tipp auf „Aktualisieren“ im Menü bleibt der Menüpunkt gesperrt, auch nach Schließen und erneutem Öffnen des Menüs, bis die Seite neu lädt.
- **AC-11:** Ist das Menü offen, während eine neue Fassung fertig lädt, wechselt der Block von selbst zu „Neue Version verfügbar: ‹Wort›“ und „Aktualisieren“; ein fokussierter Menüpunkt behält den Fokus. Wird das Menü während einer Prüfung geschlossen und wieder geöffnet, zeigt es „Prüfe …“ bis zum Ende der Prüfung; eine Meldung „Aktuell …“ ist nach Schließen und Öffnen wieder weg.
- **AC-12:** Das offene Konto-Menü mit Block hat in hell und dunkel keine axe-Befunde (voller Regelsatz wie #287, also auch die Regeln zu Menü und Menüpunkt); alle neuen Wortlaute stehen im Katalog `texte_de.py` und keiner fest in `app.js`.
- **AC-13:** Die Karte „Neue Version verfügbar“ mit „Später“ und „Aktualisieren“ verhält sich unverändert (vorhandene Tests zu #27, #61, #236 bleiben grün).

## Scope

App-Code: `src/belege/web/app.js` (Prüfen, Block, Aufrufe, Menüpunkt ohne Schließen; etwa 55 Zeilen), `src/belege/web/index.html` (Block im Konto-Menü, 1 Zeile), `src/belege/web/app.css` (Block, etwa 4 Zeilen), `src/belege/texte_de.py` (7 Texte). Vier Dateien, etwa 65 Zeilen. Keine neuen Abhängigkeiten, Berechtigungen, Speicherschlüssel oder Dienst-Änderungen. Doku: Abschnitt in `README.md` bzw. der Web-App-Doku, wo #236 beschrieben ist. Nicht dabei: „Was ist neu“ (#238, #266), das Konto-Menü selbst (#266), Änderungen an der Karte `#neu`. Alle Tests öffnen das Menü über den Knopf „Konto“; ein Prüfen beginnt erst nach Merge von #266.

## Test Plan

Rot zuerst in `tests/test_oberflaeche.py`, Chromium und WebKit: Friedas vier Fälle als Kopie (verzögertes `sw.js` → AC-2/AC-5, kein neuer Stand mit genau zwei Anfragen → AC-3, ohne Netz → AC-6, Fund bei der ersten Prüfung → AC-4), dazu Störung (AC-7), gescheitertes und zu langes Laden (AC-8), „wartet nach Später“ (AC-9), gesperrt nach Tipp (AC-10), Nachziehen im offenen Menü, Schließen und Öffnen während der Prüfung und Anmeldung nach dem Öffnen (AC-11, AC-1), Tastatur im Menü mit Block (AC-1, AC-2), axe hell/dunkel am offenen Menü (AC-12). Die vorhandenen Tests zu #266 laufen mit. Die Stellschrauben (`sw.js` verzögern oder 503, Vorratsdatei verzögern oder 404, Anfragen zählen) sitzen als Test-Middleware wie Paulas `helfer_dienst`, nicht im Dienst. `tests/test_dienst.py`: Katalog um die neuen Texte ergänzen (AC-12). Danach die betroffenen Testdateien komplett.

## Definition of Done

Alle AC erfüllt, betroffene Tests grün in Chromium und WebKit, Ablauf im Browser selbst durchgespielt (Desktop 1440 × 900), ausgeliefert nach `docs/betrieb.md`, Stand und Bilder im Issue.

## Klarstellungen

- **K1 Änderungsnotiz (Pflicht aus #238, Prüfung `tests/test_notizen.py`):** Der neue App-Stand bekommt die nächste freie Notiz (beim Umsetzen 5; 3 = #294, 4 = #266) und ihren Eintrag in `tests/notizen_stand.json`. Wortlaut: `notiz.5.satz` „Im Konto-Menü kannst du jetzt selbst nach einer neuen Version suchen.“, `notiz.5.punkt.1` „„Auf Neueres prüfen“ steht unter dem Namen deiner Version.“, `notiz.5.punkt.2` „Wartet eine neue Version, steht dort „Aktualisieren“, auch wenn du auf der Karte „Später“ gewählt hast.“ Zählt nicht zum App-Code-Umfang (Textkatalog).
- **K2 Reihenfolge im Menü:** Seit #284 hat das Menü drei Menüpunkte („Was ist neu“, „Claude“, „Abmelden“); der Versionsknopf steht vor allen dreien.
- **K3 Gruppe statt loser Live-Region (Befund GREEN, axe 4.14 `aria-required-children`):** axe wertet im Menü jedes Element mit globalem ARIA-Attribut (auch `aria-live`) als unerlaubtes Kind; die Annahme in F1 trägt nicht. Der Block `#versionBlock` bekommt deshalb `role="group"`; eine Gruppe ist im Menü erlaubt und darf die Statuszeile (`aria-live="polite"`, ohne Rolle) enthalten, der Versionsknopf bleibt `role="menuitem"` (in einer Gruppe des Menüs zulässig). Trägt auch das nicht, steht die Live-Region als sichtbar versteckte Ansage außerhalb von `#kontoMenue` und die sichtbare Statuszeile im Block trägt `aria-hidden="true"`.
- **K4 Tests aus #266 mit Helfer:** Die Testumgebung von #266 meldet einen Helfer an; dort ist nach F1a der Versionsknopf der erste Menüpunkt. Die Tests von #266, die genau „Was ist neu, Claude, Abmelden“ oder den ersten Fokus auf „Was ist neu“ erwarten, werden auf die neue Reihenfolge (Versionsknopf zuerst, sonst unverändert) umgestellt; „Ohne Helfer wie in #266“ (AC-1) bleibt durch einen eigenen Test belegt.
- **K5 Notiz 4 nicht mehr die höchste:** `test_266_ac10_…` in `tests/test_notizen.py` verlangte, dass Notiz 4 die höchste ist und `notizen_stand.json` mit 4 endet; mit K1 gilt: Notiz 4 und ihr Eintrag sind vorhanden, Notiz 5 ist die höchste.
- **K6 Wort der wartenden Fassung:** `helferWort(w)` aus F5 gibt es nicht; das vorhandene `helferFrage(w, 'wort')` (#236) liefert das Wort.
- **K7 Ergebnis zu K3 (GREEN):** Die Gruppe allein reichte nicht, axe prüft auch in Gruppen des Menüs. Es gilt der Rückfall aus K3: `#versionBlock` mit `role="group"`, sichtbare Statuszeile `#versionStatus` mit `aria-hidden="true"`, Ansage `#versionAnsage` (`aria-live="polite"`, sichtbar versteckt) außerhalb von `#kontoMenue`; `versionBlock()` schreibt denselben Text in beide. Das Markup in F1 gilt insoweit als ersetzt.

## Known Limitations

- **Ungespeicherter Text und wartende Fassung (Befund F001 der unabhängigen Prüfung):** `wartet()` liefert seit #241 nichts, solange ein sichtbares Eingabefeld ungespeicherten Text hat (damit die Karte nicht beim Tippen stört). Tippt man in diesem Zustand im Konto-Menü auf „Auf Neueres prüfen“, meldet der Block „Aktuell: Es gibt keine neuere Version.“, obwohl eine Fassung wartet. Selten (Text eingetippt, nicht gespeichert, Menü geöffnet, Prüfung ausgelöst); nach dem Speichern oder Leeren stimmt die Anzeige wieder. Behebung als eigenes Issue, weil sie einen neuen sichtbaren Hinweis braucht.
