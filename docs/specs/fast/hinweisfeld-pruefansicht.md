# Mini-Spec: Hinweisfeld in der Prüfansicht (Teil von #15, Auslieferung 2)

Entwurf (PO-Entscheidung 24.12.2026, Variante A): docs/artifacts/hinweistext-beim-pruefen/entwurf.html. Das Backend (Deutung, Speichern des Hinweises) steht schon; es fehlt nur die Oberfläche.

## Acceptance Criteria

- **AC-1:** Given die Prüfansicht zeigt eine Buchung im Normalfall / When der Betreiber im Feld „Hinweis“ ein Stichwort wie „Software“ tippt und kurz pausiert / Then trägt BuHa das passende Konto oben ein und zeigt darunter einen Haken mit dem Ergebnis; es gibt keinen Übernehmen-Knopf.
- **AC-2:** Given der Hinweis liefert Konto und Steuerschlüssel / When das Ergebnis eintrifft / Then werden beide Auswahlfelder oben gesetzt; liefert er nur ein Konto, bleibt die Steuer, wie sie war, und der Haken sagt das.
- **AC-3:** Given ein Hinweis ohne Treffer / When das Ergebnis eintrifft / Then bleiben Konto und Steuer unverändert und der Text lautet „Dazu finde ich kein Konto – bitte oben wählen.“
- **AC-4:** Given ein Hinweis mit mehreren möglichen Konten / When das Ergebnis eintrifft / Then bleibt alles unverändert und der Text lautet „Das passt zu mehreren Konten – bitte oben wählen.“
- **AC-5:** Given ein Ergebnis steht da / When der Betreiber das Feld leert / Then verschwindet die Ergebniszeile und die Auswahllisten bleiben, wie sie sind.
- **AC-6:** Given ein nicht leerer Hinweis / When der Betreiber „Stimmt so“ wählt / Then wird der Hinweis (ohne Randleerzeichen) mit der Entscheidung gespeichert; ohne Hinweis wird keiner mitgeschickt.
- **AC-7:** Given die Prüfansicht im Normalfall / When sie geöffnet ist / Then ist der Link „Auf mehrere Konten aufteilen“ weiter sichtbar, das Feld steht unter der Steuer, und beim Aufteilen oder bei mehreren Steuersätzen ist das Feld ausgeblendet.
- **AC-8:** Given ein getippter Hinweis / When der Betreiber zur nächsten Buchung blättert / Then ist das Feld leer; Tasten wie j und k im Feld blättern nicht.

## Was darf sich nicht ändern
- Konto, Steuer, Aufteilen (#8) und die bisherige Entscheidung verhalten sich ohne Hinweis wie bisher.
- Die Oberfläche ändert nie etwas bei mehreren oder keinem Treffer.
- Es werden keine Belegdaten aus dem echten Bestand in Code, Tests oder Doku aufgenommen.

## Manuelle Test-Schritte
1. Lokalen Dienst mit erfundenen Daten starten, Prüfansicht öffnen, „Software“ tippen: Konto und Haken erscheinen.
2. „Xyzzy“ tippen: nichts ändert sich, Hinweis „bitte oben wählen“.
3. Link „Auf mehrere Konten aufteilen“ im Durchlauf sichtbar.

## Inline-Test
- [x] tests/test_oberflaeche.py, test_15b_ac1 bis ac11 (rot bestätigt)

## Scope
Nur die Oberfläche der Prüfansicht: texte_de.py, index.html, app.css, app.js (vier Dateien). Kein Backend, keine neuen Abhängigkeiten, keine neuen Berechtigungen.

## Definition of Done
Tests test_15b_ac1 bis ac11 grün, übrige Tests grün, Durchlauf im Browser mit erfundenen Daten belegt, ausgeliefert und auf dem Server lesend geprüft.

## Test Plan
Playwright-Tests in tests/test_oberflaeche.py (Abschnitt „#15 Auslieferung 2“), vorher rot, nachher grün; dazu der Browser-Durchlauf als Nutzer.
