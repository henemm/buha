# Mini-Spec: Offener Anhang „Gehört zu einer Zahlung?“ (#171, Schritt 3)

Teil von Epic #152, Schritt 3 von 3 aus #167 (Suche ist #170, läuft parallel). Gestaltung: Entwurf A, Bild „Umgekehrt“ in #167, vom PO am 26.12.2026 gewählt. Baut auf #167 (Vorschlagsregeln, Zuordnen-Weg, Angaben offener Anhänge) und ADR-0024.

## Ziel

Wer einen offenen Anhang (oder eine offene Mail ohne Anhang) ansieht, bekommt bis zu drei passende Zahlungen ohne Beleg angeboten und ordnet mit einem Klick zu. Die Regeln sind dieselben wie in #167, nur in die andere Richtung gelesen. Der bisherige Knopf „Archivieren“ heißt, solange der Kasten Vorschläge zeigt, „Ohne Zahlung archivieren“.

## Festlegungen

- **Regel (`zuordnung.zahlungsvorschlaege(kandidat, zahlungen, gelernt)`, rein, kein Modell):** gleiche Merkmale und Punkte wie `zuordnung.vorschlaege` (Nummer 4, Betrag 2, Name 1; Name nur im Zeitfenster `VOR_WEIT`/`NACH`); `vorschlaege` und die Umkehrung teilen sich eine Bewertungsfunktion, es gibt keine zweite Regel. Reihenfolge: Punkte absteigend, Abstand in Tagen aufsteigend, `finom_id`. Höchstens 3. Rückgabe je Zahlung `{finom_id, gegenpartei, zweck, betrag, datum, gruende, tage}`; `tage` = Zahltag − Belegdatum.
- **`/api/aufgaben`:** jeder Eintrag in `stapel` trägt `zahlungen` (die Vorschläge). Kandidat ist der Anhang mit denselben Angaben wie in #167 (`angaben`, sonst Eingangsdatum und Absender). Offene Zahlungen sind dieselben wie in `zahlungen`. Weggelassene Anhänge tauchen nicht auf; Mail-Kennungen und Pfade bleiben draußen.
- **Zuordnen:** der bestehende Weg `POST /api/zahlungen/{finom_id}/zuordnen` aus #167, unverändert (Archiv nur ergänzen, Regel `manuell`, 409 `vergeben` usw.). Kein neuer Weg, keine Änderung an Archiv oder `zuordnung`.
- **Oberfläche:** Offene Anhänge und offene Mails ohne Anhang teilen sich eine Ansicht und damit denselben Kasten. In der Ansicht steht über den Knöpfen ein Kasten „Gehört zu einer Zahlung?“ mit Untertitel „Zahlungen ohne Beleg, die zu diesem Anhang passen.“ Je Zeile: Name der Gegenpartei, Marke „Zahlung“, Zweck, Marken (wie #167, einschließlich Tage), Betrag, Datum, „Ansehen“ (wählt die Zahlung in der Liste) und „Zuordnen“. Darunter: „Beim Zuordnen kommt der Anhang unverändert ins Archiv und gehört dann zur Zahlung.“ Ohne Vorschläge fehlt der Kasten, und der Knopf heißt weiter „Archivieren“. Mit Kasten heißt er „Ohne Zahlung archivieren“; „Weglassen“ bleibt. Erfolg wie in #167 (Zahlung und Anhang verschwinden, Leiste „Beleg zugeordnet: {name}“); Fehler als Satz im Kasten, der Anhang bleibt gewählt. Während einer Anfrage sind alle „Zuordnen“-Knöpfe gesperrt.
- **Texte (wörtlich, `texte_de.py`):** „Gehört zu einer Zahlung?“, „Zahlungen ohne Beleg, die zu diesem Anhang passen.“, „Zahlung“, „Beim Zuordnen kommt der Anhang unverändert ins Archiv und gehört dann zur Zahlung.“, „Ohne Zahlung archivieren“. Alles Übrige (Marken, „Ansehen“, „Zuordnen“, Fehler) aus #167 wiederverwendet.
- **Linie #165:** Stile der vorhandenen Vorschlagszeilen (`.vorschlaege`) wiederverwendet; keine neue Gestaltung.
- Keine echten Belegdaten in Code, Tests, Doku oder Issues; nur erfundene Daten.

## Scope

App-Code rund 90 Zeilen: `src/belege/zuordnung.py` (gemeinsame Bewertung, `zahlungsvorschlaege`), `src/belege/dienst.py` (Feld `zahlungen` am Stapel), `src/belege/web/app.js`, `src/belege/web/index.html`, `src/belege/web/app.css`, `src/belege/texte_de.py`. Tests zählen nicht zum Umfang. Nicht dabei: Suche (#170), neue Archiv- oder Speicherwege, Änderung der Vorschlagsregeln aus #167.

## Acceptance Criteria

- **AC-1:** Given ein offener Anhang und Zahlungen ohne Beleg mit gleichem Betrag, mit Nummer im Zweck, mit passendem Namen und unpassende / When `zuordnung.zahlungsvorschlaege` bewertet / Then liefert sie höchstens drei Zahlungen in der Reihenfolge Nummer vor Betrag vor Name mit `gruende` und `tage`, und genau die Zahlungen, die `vorschlaege` für diesen Anhang ebenfalls vorschlagen würde.
- **AC-2:** Given `/api/aufgaben` mit einem offenen Anhang, einer offenen Mail und Zahlungen ohne Beleg / When gelesen wird / Then trägt jeder Eintrag in `stapel` `zahlungen` mit den passenden Zahlungen; zugeordnete, „Kein Beleg nötig“ und DATEV-gedeckte Zahlungen fehlen, und die Einträge enthalten keine Pfade oder Mail-Kennungen.
- **AC-3:** Given die Web-App (Desktop) mit einem offenen Anhang und einer offenen Mail, je mit passenden Zahlungen / When der Anhang bzw. die Mail gewählt ist / Then steht der Kasten „Gehört zu einer Zahlung?“ mit je Zeile Gegenpartei, Marken, Betrag, Datum, „Ansehen“ und „Zuordnen“, und der Knopf heißt „Ohne Zahlung archivieren“; ohne passende Zahlung fehlt der Kasten und der Knopf heißt „Archivieren“.
- **AC-4:** Given der Kasten bei einem Anhang oder einer Mail / When „Zuordnen“ geklickt wird / Then liegt die Datei bzw. Mail unverändert im Archiv, Anhang und Zahlung verschwinden aus den Listen, die Leiste zeigt „Beleg zugeordnet: {name}“; bei Abweisung steht der Satz im Kasten, der Anhang bleibt gewählt, nichts wird geschrieben.
- **AC-5:** Given der Kasten / When „Ansehen“ bei einer Zahlung geklickt wird / Then ist diese Zahlung in der Liste gewählt und ihre Ansicht zeigt sie; „Ohne Zahlung archivieren“ archiviert wie bisher „Archivieren“ (mit Rückfrage, ADR-0008).

## Was darf sich nicht ändern

- Originale werden nie geändert oder gelöscht; bestehende Zeilen in `zuordnung` bleiben unverändert (GoBD). Die Vorschläge in der Ansicht einer Zahlung (#167) bleiben, wie sie sind.

## Test Plan

- Unit (`tests/test_zuordnung.py`): `zahlungsvorschlaege` zu AC-1 (Reihenfolge, Obergrenze drei, Gleichheit mit `vorschlaege`).
- Dienst (`tests/test_dienst.py`): `/api/aufgaben` zu AC-2, Zuordnen über den bestehenden Weg zu AC-4.
- Oberfläche (Playwright, Desktop, `tests/test_ui_*.py`): AC-3 bis AC-5 mit erfundenen Daten, zuerst rot.

## Definition of Done

- Alle Acceptance Criteria durch Tests belegt, Tests zuerst rot, dann grün; komplette Testsuite grün.
- Durchlauf in der laufenden Web-App (lokal, erfundene Daten) als Nutzer belegt.
- Keine echten Belegdaten in Code, Tests, Doku, Issues.
