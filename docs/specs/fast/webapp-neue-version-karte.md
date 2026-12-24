# Mini-Spec: Kein falscher Hinweis „Neue Version verfügbar“

Issue: #61 (behebt auch #40). Workflow: `fix-61-karte-webkit`, Fast Track.

## Problem und Ziel

Safari (WebKit) zeigt gelegentlich schon beim ersten Öffnen die Karte „Neue Version verfügbar“, obwohl es keine neue Fassung gibt, und blendet sie nicht wieder aus. Deshalb wackeln `test_27_ac11` (#61) und `test_27_ac8_app_sieht_selbst_nach_alle_30_minuten` (#40).

Ursache (nachgestellt, WebKit auf 2 Kernen): Die Meldung `statechange: installed` der ersten Installation kommt erst an, wenn der Helfer schon `activated` ist und die Seite betreut; `registration.waiting` ist dabei noch veraltet gesetzt. `wartet()` in `app.js` prüft nur, ob `waiting` und `controller` da sind.

Ziel: Die Karte steht nur da, solange wirklich eine neue Fassung wartet (#27 AC-7).

## Scope

`src/belege/web/app.js`, wenige Zeilen: `wartet()` verlangt zusätzlich, dass der Helfer im Zustand `installed` ist und nicht der betreuende selbst; jeder Zustandswechsel eines neuen Helfers prüft die Karte neu. Test in `tests/test_oberflaeche.py`.

Nicht dabei: Aussehen und Wortlaut der Karte, `sw.js`, das Nachsehen alle 30 Minuten.

## Acceptance Criteria

- **AC-1:** Given die App ist betreut und der Browser nennt als wartende Fassung noch den schon aktiven Helfer / When die App beim Zurückkehren nach der Karte sieht / Then bleibt die Karte „Neue Version verfügbar“ verborgen (Chromium und WebKit).
- **AC-2:** Given eine wirklich neue, vollständig geladene Fassung / When sie wartet / Then erscheint die Karte wie bisher, „Aktualisieren“ und „Später“ verhalten sich unverändert (bestehende Tests zu #27).
- **AC-3:** Given die beiden bisher wackelnden Prüfungen / When sie in WebKit auf 2 Kernen vielfach wiederholt laufen / Then schlägt keine mehr wegen einer sichtbaren Karte fehl.

## Was darf sich nicht ändern

Ohne Tipp lädt die Seite nie neu; eine unvollständige neue Fassung wird weiter verworfen.

## Test Plan

- [ ] Nachgestellter veralteter Zustand: Karte bleibt verborgen, zuerst rot (AC-1)
- [ ] Alle Tests zu #27 grün (AC-2)
- [ ] Wiederholungslauf von `test_27_ac11` und `test_27_ac8` (alle 30 Minuten), vorher/nachher (AC-3)

## Definition of Done

- Alle AC belegt, Tests und CI grün, Wiederholungslauf vorher/nachher im Issue #61 und #40.
- Ausgeliefert und im Dienst aktiv.
