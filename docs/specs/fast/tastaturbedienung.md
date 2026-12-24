# Mini-Spec: Tastaturbedienung in BuHa (#57)

Ziel: Belege und offene Anhänge am Desktop ohne Maus durchgehen und entscheiden. Grundlage: Recherche im Issue #57 (Gmail, GitHub, Linear/Todoist, WAI-ARIA Listbox, WCAG 2.1.4). Entwurf (A empfohlen: Tastenzeichen an den Knöpfen; B: nur Übersicht).

## Scope

`src/belege/web/app.js` (Tastatur-Steuerung, Rückfrage, Übersicht, Schalter), `index.html` (Dialog, Rückfrage, Tastenzeichen, Seitenleisten-Eintrag), `app.css` (Tastenzeichen, Dialog, Rückfrage), `src/belege/texte_de.py` (neue Wortlaute). Tests in `tests/test_oberflaeche.py`. Geschätzt rund 200 bis 250 Zeilen App-Code.

Nicht dabei: neue Funktionen hinter den Kürzeln, Kürzel zum Wechseln zwischen Aufgaben und Belegen, eigene Belegung der Tasten, Bedienung am Handy.

## Acceptance Criteria
- **AC-1:** Given die Belege- oder Anhang-Liste mit mehreren Einträgen und Fokus nicht in einem Eingabefeld / When Pfeil runter oder J (Pfeil hoch oder K) gedrückt wird / Then wird der nächste (vorherige) Eintrag gewählt, seine Einzelansicht rechts gezeigt, die Zeile scrollt ins Bild und trägt den Tastaturfokus; am Listenende bleibt die Auswahl stehen.
- **AC-2:** Given eine Liste mit mehreren Einträgen / When Pos1 bzw. Ende gedrückt wird / Then wird der erste bzw. letzte Eintrag gewählt und angezeigt.
- **AC-3:** Given ein gewählter Beleg bzw. offener Anhang / When Enter oder O gedrückt wird (Fokus nicht in einem Eingabefeld) / Then öffnet sich das Original bzw. der Anhang in einem neuen Fenster, genau wie beim Klick auf „Original öffnen“ bzw. „Anhang ansehen“.
- **AC-4:** Given die Belege-Ansicht / When / gedrückt wird / Then steht der Fokus im Suchfeld (das Zeichen landet nicht im Feld); When im Suchfeld Esc gedrückt wird / Then verlässt der Fokus das Feld und steht auf der gewählten Zeile der Liste.
- **AC-5:** Given ein gewählter offener Anhang / When W gedrückt wird / Then wird er weggelassen wie beim Klick auf „Weglassen“ (Leiste mit Rückgängig erscheint); When danach Z gedrückt wird, solange die Leiste steht / Then wird das Weglassen rückgängig gemacht wie beim Klick auf „Rückgängig“.
- **AC-6:** Given ein gewählter offener Anhang / When A gedrückt wird / Then wird noch nichts archiviert, sondern die Rückfrage „Wirklich archivieren?“ mit „Ja, archivieren“ (Enter) und „Abbrechen“ (Esc) erscheint an Stelle der beiden Knöpfe; erst Enter oder Klick auf „Ja, archivieren“ archiviert, Esc oder „Abbrechen“ stellt die Knöpfe ohne Änderung wieder her (Archiv unveränderbar, ADR-0008).
- **AC-7:** Given eine beliebige Ansicht nach der Anmeldung / When ? gedrückt oder „Tastenkürzel“ in der Seitenleiste geklickt wird / Then öffnet sich ein Dialog „Tastenkürzel“ mit allen Kürzeln aus AC-1 bis AC-6 und dem Schalter „Buchstaben-Kürzel ausschalten“; Esc oder „Schließen“ schließt ihn und der Fokus kehrt zurück.
- **AC-8:** Given der Schalter „Buchstaben-Kürzel ausschalten“ ist an / When J, K, O, W, A, Z oder / gedrückt wird / Then passiert nichts; Pfeiltasten, Pos1/Ende, Enter, Esc und ? wirken weiter; die Einstellung bleibt nach Neuladen erhalten (localStorage).
- **AC-9:** Given der Fokus steht in einem Eingabefeld (Suche, Anmeldung) oder Strg, Cmd oder Alt ist gedrückt oder der Dialog ist offen / When ein Buchstaben-Kürzel gedrückt wird / Then löst es keine Aktion aus (Tippen und Browser-Kürzel bleiben unberührt).
- **AC-10:** Given Desktop-Breite und Variante A / When die Anhang-Ansicht sichtbar ist / Then zeigen „Anhang ansehen“, „Archivieren“ und „Weglassen“ ein kleines Tastenzeichen (Enter, A, W) und unter der Liste steht „Mit ↑ ↓ durch die Liste, ? zeigt alle Kürzel.“; bei ausgeschalteten Buchstaben-Kürzeln entfallen die Buchstaben-Zeichen. Unter 900 px Breite (Handy) erscheinen keine Tastenzeichen und kein Listenhinweis.

## Was darf sich nicht ändern
- Maus- und Touch-Bedienung, Texte und Ablauf von Archivieren, Weglassen und Rückgängig.
- Archivieren nie ohne zweiten Schritt per Taste; Archiv bleibt unveränderbar.
- Alle sichtbaren Wortlaute kommen aus `texte_de.py` (Textkatalog), keine festen Texte in app.js.
- Bestehende Oberflächentests bleiben grün (Chromium und WebKit).

## Test Plan

- [ ] Je AC ein Playwright-Test in `tests/test_oberflaeche.py` (Chromium und WebKit, Desktop 1440×900), zuerst rot
- [ ] AC-6 prüft zusätzlich: nach A allein bleibt das Archiv unverändert (Merkliste und Archivdateien gleich)
- [ ] AC-10 prüft auch Handy-Breite (keine Tastenzeichen)
- [ ] Gesamter Testlauf grün; Durchlauf im echten Browser mit Bildschirmfotos (hell, Desktop) im Issue

## Definition of Done

- Alle AC belegt, Tests und CI grün, Durchlauf als Nutzer im Browser selbst geprüft (ADR-0005).
- Ausgeliefert und im Dienst auf dem Server aktiv; Issue #57 mit Ergebnis kommentiert und geschlossen.
