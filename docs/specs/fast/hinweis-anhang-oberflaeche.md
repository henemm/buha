# Mini-Spec: Hinweis zu einem offenen Anhang, Kasten in der Web-App (#215)

Teil von #204, Oberfläche zu #207. Baut auf #208 (Kasten „Hinweis an Claude“ bei der Zahlung, Entwurf A „Gespräch oben“, vom PO gewählt) und #207 (Schnittstelle zum Anhang) auf. **Diese Spec: nur die sichtbare Bedienung beim offenen Anhang.** Der Kasten wird unverändert übernommen, es gibt keinen neuen Entwurf.

## Ziel

Im Detail eines offenen Anhangs steht derselbe Kasten „Hinweis an Claude“ wie bei der Zahlung: Verlauf als Gespräch, Feld, Rückfrage beantworten, Vorschlag mit „Übernehmen“ / „Verwerfen“. Die Listenzeile des Anhangs trägt die Stand-Marke. Archiviert oder weggelassen wird nur nach Klick.

## Scope

App-Code geschätzt 90 Zeilen in 3 Dateien: `src/belege/web/app.js` (der vorhandene Kasten wird für Zahlung **und** Anhang genutzt), `src/belege/web/index.html` (kein neuer Kasten, der vorhandene wandert je nach Auswahl; nur Platz nach `#anhangAngaben`), `src/belege/texte_de.py` (kein neuer Text erwartet). Tests: `tests/test_oberflaeche.py`. Keine neue Abhängigkeit, kein neuer Schalter, keine Dienständerung. Nicht dabei: Regeln und Deutung (#207), Zahlungs-Teil (#208).

## Festlegungen

- **Ein Kasten, zwei Orte:** Es gibt weiter genau einen `#hinweisKasten` (gleiche Kennungen). Ist ein Anhang gewählt, steht er direkt nach `#anhangAngaben`, ist eine Zahlung gewählt, direkt nach `#zahlungAngaben`. Beim Wechsel der Auswahl wird das Feld geleert (je Gegenstand eigener Text), die Meldung gelöscht.
- **Daten, Verlauf, Feld, Knopf, Marken, Nachsehen, Fehler:** wie in `hinweis-zahlung-oberflaeche.md`, mit dem Anhang als Gegenstand (Schlüssel `sha256`; Wege `POST /api/aufgaben/{sha256}/hinweis` und `…/hinweis/{nr}/uebernehmen|verwerfen`). Nachsehen läuft auch, solange ein **Anhang** auf `wartet` steht.
- **Stand-Marke** in der Anhangszeile neben dem Datum, gleiche Marke wie bei der Zahlung (`vorschlag`, `rueckfrage`, `wartet`, `ungedeutet`; sonst keine).
- **Vorschlagskarte beim Anhang:** `zuordnen` zeigt unter der Begründung eine Zeile mit Gegenpartei, Betrag und Datum der vorgeschlagenen Zahlung (kein Verweis „Ansehen“: die Datei ist der Anhang selbst, oben „Ansehen“). `archivieren`, `weglassen`, `quelle`: nur die Begründung.
- **Übernehmen beim Anhang:**
  - `archivieren` / `weglassen`: wie nach dem Knopf (Zeile fällt weg, nächster Anhang gewählt, Rückmeldeleiste „archiviert“ bzw. „weggelassen“ mit „Rückgängig“ beim Weglassen).
  - `zuordnen`: Anhang und Zahlung fallen weg (wie „Zuordnen“ vom Anhang aus, Leiste „Beleg zugeordnet“).
  - `quelle`: Anhang bleibt offen, Liste wird neu geladen.
  - Verwerfen: Verlauf endet mit „Verworfen“, Anhang bleibt.
  - Währenddessen sind beide Knöpfe gesperrt (#216).
- Fehler (400, 403, 404, 409 `nicht-offen`/`lauf`/`zahlung`, 410, 503) wie bei der Zahlung; 409 `zahlung` (vorgeschlagene Zahlung nicht mehr offen) lädt die Liste neu.
- Nichts wird ohne „Übernehmen“ ausgeführt; Texte aus Hinweis, Antwort, Rückfrage, Begründung nur als Text. Desktop zuerst. Nur erfundene Beispiele.

## Acceptance Criteria

- **AC-1:** Given ein offener Anhang ohne Hinweis / When er gewählt ist / Then steht der Kasten „Hinweis an Claude“ direkt nach den Angaben, ohne Marke, mit Feld, gesperrtem Knopf „Senden“ und dem Erklärsatz; bei einer Zahlung steht er weiter nach deren Angaben, und es gibt immer nur einen Kasten.
- **AC-2:** Given der Betreiber schreibt „Privates Foto“ und klickt „Senden“ / Then zeigt der Verlauf „Du · {zeit}“ und die Karte „Vorschlag · {zeit}“ mit Begründung und Knöpfen; Kopf und Anhangszeile tragen die Marke „Vorschlag“; das Feld ist leer; der Anhang ist weiter offen, nichts archiviert oder weggelassen.
- **AC-3:** Given ein offener Vorschlag `weglassen` / When „Übernehmen“ / Then verhält sich die Seite wie nach „Weglassen“ (Zeile weg, nächster gewählt, Leiste); `archivieren` ebenso wie „Archivieren“; When „Verwerfen“ / Then bleibt der Anhang, der Verlauf endet mit „Verworfen · {zeit}“, keine Marke, keine Knöpfe.
- **AC-4:** Given ein Vorschlag `zuordnen` zu einer Zahlung / Then zeigt die Karte Gegenpartei, Betrag und Datum; When „Übernehmen“ / Then fallen Anhang und Zahlung weg.
- **AC-5:** Given eine Rückfrage von Claude (erfunden) / Then ist sie orange hervorgehoben, Marke „Rückfrage“, Feld „Deine Antwort an Claude …“, Knopf „Antworten“; When der Betreiber antwortet / Then steht „Du · {zeit} · Antwort“ im Verlauf und der Stand ist „Claude liest …“.
- **AC-6:** Given ein wartender Anhang / When der Dienst inzwischen einen Vorschlag gespeichert hat / Then erscheint er ohne Neuladen beim nächsten Nachsehen, ein halb geschriebener Text bleibt.
- **AC-7:** Given Stand `ungedeutet` / Then Marke „Nicht gedeutet“ und der Hinweissatz; Given `quelle` übernommen / Then bleibt der Anhang offen.
- **AC-8:** Given ein Hinweistext mit `<b>` oder `<script>` (erfunden) / Then wörtlich als Text. Given Senden scheitert (Lauf belegt) / Then steht die Meldung im Kasten, der Text bleibt im Feld. Given die Abnahme-Instanz (nur lesen) / Then Meldung „nur lesen“, nichts gespeichert.
- **AC-9:** Given Anhang A hat Text im Feld / When Anhang B oder eine Zahlung gewählt wird / Then ist das Feld leer und zeigt B bzw. der Zahlung eigenen Verlauf.

## Was darf sich nicht ändern

- Der Kasten bei der Zahlung (#208) samt Tests; die Knöpfe Archivieren, Weglassen, Zurückholen; Schnittstellen aus #207; Aufbau der Aufgabenseite (#202).

## Test Plan

`tests/test_oberflaeche.py` (Playwright wie #208; Einträge in `zahlung_hinweis` unter `anhang:`+Prüfsumme direkt angelegt, nie das echte `claude`): AC-1 bis AC-9. Zuerst rot, dann grün; danach `test_oberflaeche -k "208 or 215"` und die betroffenen Tests aus `test_dienst`.

## Definition of Done

Alle AC belegt, betroffene Tests grün; lokal gestartete Web-App mit erfundenem Anhang im Browser durchgespielt (Hinweis → Vorschlag → Übernehmen; Hinweis → Rückfrage → Antwort), helle Bildschirmfotos im Issue; ausgeliefert, auf dem Server aktiv.
