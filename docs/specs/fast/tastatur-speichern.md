# Mini-Spec: Speichern bleibt bei offener Tastatur sichtbar (#282, PWA-09)

## Ausgangslage
Auf dem iPhone zoomt Safari in ein Eingabefeld, sobald dessen Schrift unter 16 px liegt. In BuHa tragen die Felder der Klasse
`.feld` (Auswahllisten, Hinweis- und Aufgabenfelder, Teilbeträge, Kontobeträge) die Körperschrift von 15 px und lösen das aus.
Außerdem verdeckt die Tastatur den unteren Rand: der Knopf „Stimmt so“ und die Absende-Knöpfe liegen darunter, der Nutzer
muss die Tastatur erst schließen. Der Anmelde- und der Suchfeld-Stil haben bereits 16 px.

## Lösung
1. **Schrift:** Eingabefelder (`.feld`, also input, select, textarea der App) bekommen `font-size: max(1rem, 16px)`.
2. **Tastaturhöhe messen:** neues Modul `web/tastatur.js` (Vorbild `event-planer:paula/web/app.js#tastaturMessen`, eigene Kopie).
   Reine Rechnung `tastaturHoehe({ innen, hoehe, oben })` = `innen - hoehe - oben`, unter 80 px (Adressleiste) gilt 0.
   `tastaturBeobachten()` hört auf `visualViewport` (`resize`, `scroll`), setzt `--tastatur` und die Klasse `tastatur` auf `<html>`.
   Beim Fokus eines Feldes wird es nach kurzer Wartezeit in die Mitte des sichtbaren Teils gerückt.
3. **Speichern sichtbar:** solange `html.tastatur` gilt, bleiben `#stimmt` und jede Knopfreihe mit einem primären Knopf
   (`.knoepfe` mit `.btn.primaer`) am unteren Rand des sichtbaren Teils (`position: sticky; bottom: var(--tastatur) + Abstand`),
   und die Seite bekommt unten `--tastatur` Luft, damit alles erreichbar bleibt. Ohne Tastatur ändert sich nichts.
4. **Prüfung:** `app.js` startet `tastaturBeobachten()` neben `hoeheBeobachten()`; ältere Browser ohne `visualViewport` bleiben unberührt.

## Nicht dabei
Keine neuen Texte, keine neuen Berechtigungen, keine Speicherschlüssel. Kein Eingriff in `viewport.js`.

## Acceptance Criteria
- **AC-1:** Given die App in Handygröße / When jedes sichtbare oder später eingeblendete Eingabefeld (`.feld`, Anmelde- und Suchfelder) geprüft wird / Then hat es eine berechnete Schrift von mindestens 16 px, in Chromium und WebKit.
- **AC-2:** Given `tastaturHoehe` / When innen 800, sichtbar 500, oben 0 / Then 300; wenn die Differenz unter 80 px liegt (Adressleiste) / Then 0; nie negativ.
- **AC-3:** Given die Prüfansicht eines Belegs und eine vorgetäuschte Tastatur (sichtbarer Teil 300 px niedriger als das Fenster) / When ein Feld fokussiert ist / Then liegt `#stimmt` ganz im sichtbaren Teil, in Chromium und WebKit.
- **AC-4:** Given dieselbe Ansicht ohne Tastatur / When die Seite geladen ist / Then trägt `<html>` keine Klasse `tastatur`, `#stimmt` ist nicht angeheftet (`position` nicht `sticky`).
- **AC-5:** Given ein Browser ohne `visualViewport` / When die App startet / Then läuft sie ohne Fehler an.

## Scope
`src/belege/web/app.css`, `src/belege/web/app.js` (eine Zeile Start), neu `src/belege/web/tastatur.js`, `src/belege/web/sw.js` (Datei in die Vorratsliste), Test in `tests/test_oberflaeche.py`.

## Definition of Done
Unit- und Browser-Tests (Chromium, WebKit) grün, bestehende Oberflächentests unverändert grün, Durchlauf im Browser in Handygröße mit vorgetäuschter Tastatur belegt, Issue #282 mit Beleg kommentiert.

## Test Plan
Browser-Tests in `tests/test_oberflaeche.py`: Schriftgröße aller Felder (AC-1), Rechnung `tastaturHoehe` über importiertes Modul (AC-2), vorgetäuschtes `visualViewport` per `add_init_script` in der Prüfansicht (AC-3, AC-4), Start ohne `visualViewport` (AC-5). Zuerst rot, dann grün.
