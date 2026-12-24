# Steuer von Hand aufteilen, Auslieferung 2: Oberfläche und Texte (#3)

Teil von Ticket #3, baut auf Auslieferung 1 (PR 26: Speicher, Dienst, Paket) auf. Gestaltung und Regeln vom Betreiber am 24.12.2026 freigegeben (Issue-Kommentar „Vorschau: Heute und Entwurf“, Variante A nach Branchenstandard; Bilder `docs/artifacts/steuersaetze-von-hand/` auf Zweig `artefakt-steuersaetze-3`, Quelltext `entwurf-final.html`, das Stylesheet-Gerüst dort ist Vorlage).

## Ziel

Beim Prüfen eines Belegs mit Schlüssel „mehrere“ und bekanntem Betrag teilt der Betreiber den Betrag in der Prüfansicht selbst auf Steuersätze auf. „Stimmt so“ wird erst bei Restbetrag 0,00 € frei und schickt die Teile an den Dienst (`teile: [{schluessel, betrag, steuer}]`, Beträge in Cent); je Steuersatz entsteht eine Buchungszeile.

## Scope

App-Code geschätzt 130 Zeilen in 4 Dateien: `src/belege/web/app.js`, `src/belege/web/index.html`, `src/belege/web/app.css`, `src/belege/texte_de.py`. Tests: `tests/test_oberflaeche.py` (Playwright, Chromium und WebKit, erfundene Belege). Nicht dabei: Dienst und Speicher (Auslieferung 1), automatisches Aufteilen, Aufteilen über die Claude-Anbindung, Belege ohne bekannten Betrag (bleiben mit dem bisherigen Hinweis „ohne Betrag“ offen), Reverse Charge, Fremdwährung, Gutschriften, Lernen als Regel.

## Festlegungen

- **Wann:** nur wenn `steuer.schluessel === "mehrere"` und `betrag` bekannt (> 0). Dann ersetzt der Kasten „Steuer aufteilen“ den bisherigen Hinweis (`#mehrere`, `pruefen.mehrere.satz` und `pruefen.mehrere.hinweis` entfallen); die Steuer-Auswahl bleibt wie heute ausgeblendet. Ohne Betrag bleibt das Verhalten von heute.
- **Aufbau (Entwurf):** Kopf „Steuer aufteilen“, rechts „Gesamtbetrag {betrag}“. Zeilen: Steuersatz (Auswahl „19 %“ = Schlüssel 401, „7 %“ = 402, „ohne Steuer“ = leer), „Betrag mit Steuer“ (Eingabe, deutsches Format, mit oder ohne „€“), „Steuer“ (berechnet, überschreibbar), „×“ zum Entfernen (mindestens 44 px hoch). Unten „Zusammen“ und „Restbetrag“ (Gesamtbetrag − Zusammen); Restbetrag ≠ 0,00 in Warnfarbe, genau 0,00 € in Grün (dunkel eigene hellere Farbe, Kontrast AA).
- **Vorbelegung:** hat der Vorschlag Teile (`teile`), diese mit Beträgen; sonst je erkanntem Satz (`saetze`) eine Zeile mit leerem Betrag. Ein Satz höchstens einmal; „+ Weiterer Steuersatz“ fügt einen noch nicht gewählten Satz hinzu und verschwindet, wenn alle drei gewählt sind.
- **Steuer:** berechnet = Betrag · Satz / (100 + Satz), kaufmännisch auf den Cent (wie der Dienst); bei „ohne Steuer“ 0,00 € und nicht änderbar. Überschrieben: Feld hervorgehoben (Rand in Akzentfarbe), darunter „berechnet {betrag}, von dir geändert“; Änderung von Betrag oder Satz rechnet neu und hebt das Überschreiben auf. Überschriebene Steuer höchstens 0,10 € von der Berechnung entfernt (und ≥ 0), sonst Meldung „Die Steuer darf höchstens 0,10 € von der Berechnung abweichen.“ und „Stimmt so“ gesperrt.
- **Stimmt so:** gesperrt, solange Lieferant oder Konto fehlt, eine Zeile keinen Betrag > 0 hat, ein Eintrag nicht lesbar ist, die Steuer zu weit abweicht oder der Restbetrag nicht genau 0,00 € ist. Hinweis darunter (statt des alten): „„Stimmt so“ geht, sobald der Restbetrag 0,00 € ist. Je Steuersatz entsteht eine eigene Buchungszeile.“ Beim Absenden: `{lieferant, konto, steuer: "mehrere", teile}`; Beträge ganzzahlig in Cent aus dem eingegebenen Text (nie Gleitkomma-Rechnung für die Summe). Antwort wie bisher; bei 400 `werte` die bisherige Fehlermeldung.
- **Zustand:** der Aufteilungs-Zustand gehört zum angezeigten Beleg; Blättern (zurück/weiter) oder ein anderer Beleg setzt ihn aus dem Vorschlag neu auf (kein Übertrag auf einen anderen Beleg). Alles ohne Neuladen der Seite; Tastatur: Tab-Reihenfolge Satz, Betrag, Steuer, ×; Fehler und Restbetrag per `aria-live="polite"`.
- **Texte (wörtlich, `texte_de.py`):** „Steuer aufteilen“, „Gesamtbetrag {betrag}“, „Steuersatz“, „Betrag mit Steuer“, „Steuer“ (Spaltenkopf), „+ Weiterer Steuersatz“, „Zusammen“, „Restbetrag“, „berechnet {betrag}, von dir geändert“, „Entfernen“ (Beschriftung des ×), „„Stimmt so“ geht, sobald der Restbetrag 0,00 € ist. Je Steuersatz entsteht eine eigene Buchungszeile.“, „Die Steuer darf höchstens 0,10 € von der Berechnung abweichen.“, „Bitte einen Betrag wie 17,85 eintragen.“; die Sätze „19 %“, „7 %“, „ohne Steuer“ kommen aus der vorhandenen Steuer-Auswahl. Entfällt: „Das Aufteilen auf beide Steuersätze kommt in einem späteren Schritt.“ und „„Stimmt so“ bestätigt Lieferant und Konto. Der Beleg bleibt für das Aufteilen vorgemerkt.“
- Helle und dunkle Darstellung vom Entwickler selbst gesichtet (Henning bekommt nur helle Bilder). Keine echten Belegdaten; erfundener Beispielbeleg „Beispiel Baumarkt KG“, 39,25 €.

## Acceptance Criteria

- **AC-1:** Given ein offener Beleg mit „mehrere“ (7 % und 19 %, 39,25 €) / When der Betreiber ihn in BuHa prüft / Then erscheint „Steuer aufteilen“ mit Gesamtbetrag 39,25 €, je Satz einer Zeile und Restbetrag 39,25 €; „Stimmt so“ ist gesperrt und der alte Hinweis ist weg.
- **AC-2:** Given die Prüfansicht / When der Betreiber 17,85 € bei 19 % eingibt / Then zeigt die Zeile Steuer 2,85 €, Zusammen 17,85 € und Restbetrag 21,40 €; erst mit 21,40 € bei 7 % ist der Restbetrag 0,00 € (grün) und „Stimmt so“ frei.
- **AC-3:** Given eine Zeile mit berechneter Steuer 1,40 € / When der Betreiber 1,41 € einträgt / Then bleibt der Wert, die Zeile zeigt „berechnet 1,40 €, von dir geändert“; bei 1,60 € erscheint die Meldung zur Abweichung und „Stimmt so“ ist gesperrt; eine Änderung des Betrags rechnet die Steuer neu und hebt das Überschreiben auf.
- **AC-4:** Given gültige Teile und der Klick auf „Stimmt so“ / When die Anfrage an den Dienst geht / Then enthält sie `teile` mit Schlüssel, Betrag und Steuer in Cent (402/2140/141 und 401/1785/285), der Beleg verschwindet aus der Liste und ist im Dienst als gebucht mit genau diesen Teilen gespeichert (Ende-zu-Ende mit echtem Dienst, erfundene Daten).
- **AC-5:** Given ein Satz kommt doppelt oder ein Betrag ist keine Zahl oder ≤ 0 / When der Betreiber eingibt / Then bleibt „Stimmt so“ gesperrt (ein Satz lässt sich nicht doppelt wählen; „+ Weiterer Steuersatz“ bietet nur freie Sätze; ein Eintrag wie „abc“ zeigt „Bitte einen Betrag wie 17,85 eintragen.“).
- **AC-6:** Given ein Beleg mit einem Steuersatz oder „mehrere“ ohne Betrag / When er geprüft wird / Then verhält sich die Prüfansicht wie heute (kein Kasten „Steuer aufteilen“).
- **AC-7:** Given zwei „mehrere“-Belege / When der Betreiber beim ersten Beträge einträgt und zum zweiten blättert / Then zeigt der zweite seine Vorbelegung ohne Werte des ersten; zurück zum ersten zeigt dessen Vorschlag neu.
- **AC-8:** Given Chromium und WebKit, schmales (390 px) und breites Fenster, hell und dunkel / When die Prüfansicht mit dem Kasten offen ist / Then gibt es kein seitliches Rollen, Knöpfe und Felder sind mindestens 44 px hoch, und der Restbetrag ist in beiden Farbschemata gut lesbar.

## Was darf sich nicht ändern

- Belege mit einem Steuersatz: Prüfansicht und Speichern wie heute. Dienst, Speicher, Paket (Auslieferung 1), Claude-Anbindung.
- Die Versionierung der Oberfläche für die App-Hülle (Service Worker, früher Nr. 27) bleibt konsistent: neue Fassung wird wie bisher angekündigt.

## Test Plan

- `tests/test_oberflaeche.py` (Playwright mit echtem Dienst und erfundenem Beleg „mehrere“): AC-1 bis AC-8, zuerst rot, dann grün; dazu ein Lauf der betroffenen Tests (test_oberflaeche, test_dienst).
- Nach dem Bau Prüfansicht lokal im Browser als Nutzer durchspielen (Dienst lokal wie in CLAUDE.md, erfundene Daten) und hell wie dunkel sichten.

## Definition of Done

- Alle AC durch Tests belegt, betroffene Tests grün, Prüfansicht lokal mit erfundenem Beleg durchgespielt.
- Ausgeliefert und auf dem Server aktiv; Ticket #3 danach schließen.

## Klarstellungen

- Tech Lead, 24.12.2026 (Gegenprüfung F001): Für „mehrere“ ohne bekannten Betrag bleibt die Prüfansicht wie heute, also auch mit dem bisherigen Kasten und Hinweis (`pruefen.mehrere.satz`, `pruefen.mehrere.hinweis` bleiben für genau diesen Fall bestehen; AC-6). Die beiden Texte entfallen nur dort, wo der Kasten „Steuer aufteilen“ erscheint.
- F002: Leerzeichen innerhalb einer Zahl („17 85“) sind ungültig; vorn und hinten werden Leerzeichen (auch geschütztes) und „€“ ignoriert. F003: „von dir geändert“ erscheint nur, wenn der eingetragene Wert von der Berechnung abweicht.
- F004 (bekannt, nicht umgesetzt): Alle ×-Knöpfe heißen für Vorleseprogramme „Entfernen“; die Zeile ist über die Reihenfolge erkennbar. Eigene Beschriftung je Zeile bei Bedarf in einem Folgeticket.
