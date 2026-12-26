# Mini-Spec: Belegquelle je Gegenpartei sichtbar und änderbar (#158)

Issue: #158 (Teil von Epic #152, Schritt 3b). Workflow: `belegquelle-je-gegenpartei`. Regeln statt Modell: Die Quelle ist
eine Absenderadresse aus dem Herkunftsnachweis bestätigter Paare oder eine Eingabe des Betreibers; nichts wird gedeutet,
ein Modell ist nicht nötig.

## Problem und Ziel

Seit #159 leitet `nachsuche.quellen` beim täglichen Lauf aus den gespeicherten Paaren (Zahlung → Beleg aus Gmail →
Absender) ab, bei welchen Adressen die Belege einer Gegenpartei liegen, und sucht dort nach Belegen offener Zahlungen.
Der Betreiber sieht diese Quelle nirgends und kann sie weder ergänzen (Lieferant ohne bisheriges Paar, neue
Rechnungsadresse) noch eine falsche Adresse ausschließen. Danach zeigt die Web-App bei jeder offenen Zahlung die
Belegquelle ihrer Gegenpartei, lässt Adressen hinzufügen und entfernen, und die Nachsuche verwendet genau diese Quelle.

## Festlegungen

- **Gelernt wird weiter beim Lesen, gespeichert werden nur Änderungen des Betreibers** (ADR-0027, ergänzt ADR-0026):
  neue Tabelle `belegquelle` in `bewegungen.sqlite` mit `schluessel` (`erkennung.normiert(gegenpartei)`), `adresse`,
  `art` (`hinzu` | `aus`), `name` (Gegenpartei wie angezeigt), `zeitpunkt` (UTC, ISO), `programm`; Primärschlüssel
  (`schluessel`, `adresse`), eine neue Änderung derselben Adresse ersetzt die alte. Angelegt wird die Tabelle beim ersten
  Schreiben; fehlt sie, gibt es keine Änderungen.
- **Wirksame Quelle** je Gegenpartei = abgeleitete Adressen (`nachsuche.quellen`, unverändert) ∪ `hinzu` − `aus`. Eine
  entfernte gelernte Adresse bleibt entfernt, auch wenn später weitere Paare sie bestätigen; erneutes Hinzufügen hebt das auf.
  Die Regel „Adresse bei mehr als einer Gegenpartei zählt nicht“ gilt nur für die Ableitung, nicht für Eingaben des Betreibers.
- **Nachsuche:** `belege nachsuchen` verwendet die wirksame Quelle statt der reinen Ableitung. Eine neu hinzugefügte
  Adresse gilt im Zustand `nachsuche` als neue Adresse und wird beim nächsten Lauf auch für Zahlungen außerhalb des
  8-Tage-Fensters durchsucht (bestehende Logik von `plane`). Lesen bleibt nur lesend (`mode=ro`).
- **API:** `GET /api/aufgaben` liefert je offener Zahlung zusätzlich `quellen: [{adresse, art}]` mit `art` `gelernt`
  oder `eigen`, sortiert nach Adresse; bei leerer Gegenpartei oder Zahlungsdienst (`zuordnung.ZAHLUNGSDIENSTE`) fehlt das
  Feld. Neu `POST /api/zahlungen/{finom_id}/quelle` mit `{adresse, aktion: "hinzu" | "entfernen"}`: Schlüssel und Name
  bestimmt der Server aus der offenen Zahlung, nie aus dem Körper. Antwort 200 `{quellen: […]}` (neuer Stand).
  Fehler: Adresse ungültig 400 `adresse`, Aktion unbekannt 400 `aktion`, Gegenpartei leer oder Zahlungsdienst 400
  `ohne-namen`, mehr als 10 eigene Adressen je Gegenpartei 400 `zu-viele`, Zahlung nicht offen 404, Abnahme-Instanz 403
  `nur-lesen`, Datenbank vom Lauf belegt 409 `lauf`, sonstiger Datenbankfehler 503 `datenbank`; in jedem Fehlerfall wird
  nichts gespeichert. Schreibweg über `_zahlung_kennung` und `_zahlung_schreiben` wie „Kein Beleg nötig“.
- **Adresse streng geprüft:** getrimmt, klein geschrieben, höchstens 254 Zeichen, Muster `lokal@domain.tld` ohne
  Leerzeichen, Klammern, Anführungszeichen, Komma oder Doppelpunkt, damit sie nie die Gmail-Suche `from:(…)` verändert.
  Nur ganze Adressen, keine Domains oder Platzhalter.
- **Oberfläche (Entwurf A, Tech-Lead-Entscheidung, Bilder im Issue):** im Zahlungskasten zwischen „Beleg nachreichen“ und
  „Kein Beleg nötig?“ ein Kasten „Woher kommt der Beleg?“. Wortlaut:
  - Überschrift „Woher kommt der Beleg?“
  - Satz mit Adressen: „Hier sucht das Programm jeden Tag nach Belegen von {Gegenpartei}.“; ohne Adresse: „Noch ist keine
    Absenderadresse für {Gegenpartei} bekannt.“
  - je Adresse eine Zeile mit der Adresse, Marke „gelernt“ oder „von dir“ und Knopf „Entfernen“
  - Eingabefeld mit Platzhalter „Weitere Absenderadresse, z. B. rechnung@firma.de“, Knopf „Hinzufügen“ (auch mit Eingabetaste)
  - Hinweis „Gilt für alle Zahlungen an {Gegenpartei}. Eine neue Adresse wird beim nächsten täglichen Lauf durchsucht.“
  - Fehler am Feld bei ungültiger Adresse: „Das ist keine vollständige E-Mail-Adresse.“; bei zu vielen: „Mehr als zehn
    Adressen gehen nicht.“; Lauf belegt und Datenbankfehler mit den vorhandenen Fehlertexten des Zahlungskastens.
  Der Kasten fehlt, wenn die Zahlung kein Feld `quellen` hat. Nach jeder Änderung zeigt er den neuen Stand aus der
  Antwort, ohne die Liste neu zu laden; die Auswahl der Zahlung bleibt. Alle Texte in `texte_de.py`.
- **Verworfen:** Alternative B (eigene Gruppe „Belegquellen“ am Ende der Aufgabenliste): verlängert die Liste dauerhaft,
  obwohl die Quelle nur bei offenen Zahlungen eine Rolle spielt.

## Acceptance Criteria

- **AC-1:** Given erfundene Paare, nach denen `rechnung@muster-hosting.example` die Quelle von „Muster Hosting GmbH“ ist, und keine Änderung des Betreibers / When die wirksame Quelle gelesen wird / Then enthält sie genau diese Adresse mit Art `gelernt`.
- **AC-2:** Given der Betreiber hat für „Muster Hosting GmbH“ `buchhaltung@muster-hosting.example` hinzugefügt und die gelernte Adresse entfernt / When die wirksame Quelle gelesen wird, auch nachdem ein weiteres Paar die gelernte Adresse bestätigt / Then enthält sie nur `buchhaltung@muster-hosting.example` mit Art `eigen`.
- **AC-3:** Given eine offene Zahlung an „Muster Hosting GmbH“ und ein Lieferant ohne bisheriges Paar / When `GET /api/aufgaben` abgerufen wird / Then trägt jede dieser Zahlungen `quellen` (beim Lieferanten ohne Paar leer), Zahlungen mit leerer Gegenpartei oder an einen Zahlungsdienst tragen kein Feld `quellen`.
- **AC-4:** Given eine offene Zahlung / When `POST …/quelle` mit `{"adresse": " Rechnung@Beispiel-Telefon.example ", "aktion": "hinzu"}` gesendet wird / Then antwortet der Dienst 200 mit `rechnung@beispiel-telefon.example` als `eigen` und die Tabelle `belegquelle` enthält den Schlüssel der Gegenpartei aus der Zahlung, nicht aus dem Körper.
- **AC-5:** Given Adressen wie `rechnung`, `@firma.example`, `a b@firma.example`, `x@firma.example) OR (y@z.example`, eine Adresse über 254 Zeichen oder eine unbekannte Aktion / When `POST …/quelle` gesendet wird / Then antwortet der Dienst 400 mit dem passenden Fehler und speichert nichts.
- **AC-6:** Given eine nicht offene Zahlung, die Abnahme-Instanz, eine vom Lauf gesperrte Datenbank oder schon zehn eigene Adressen / When `POST …/quelle` gesendet wird / Then antwortet der Dienst 404, 403 `nur-lesen`, 409 `lauf` beziehungsweise 400 `zu-viele` und speichert nichts.
- **AC-7:** Given der Betreiber hat für eine Gegenpartei eine Adresse hinzugefügt und eine gelernte entfernt / When `belege nachsuchen` für eine offene Zahlung dieser Gegenpartei außerhalb des 8-Tage-Fensters läuft / Then fragt das Fake-Postfach genau mit der neuen Adresse und nie mit der entfernten.
- **AC-8:** Given die Web-App mit einer erfundenen offenen Zahlung an „Muster Hosting GmbH“ mit gelernter Adresse / When der Betreiber die Zahlung wählt, eine Adresse hinzufügt und die gelernte entfernt / Then zeigt der Kasten „Woher kommt der Beleg?“ den Wortlaut der Spec, danach nur noch die neue Adresse mit Marke „von dir“, die Zahlung bleibt ausgewählt, und nach Neuladen ist der Stand derselbe.
- **AC-9:** Given eine ungültige Eingabe im Feld / When der Betreiber „Hinzufügen“ drückt / Then erscheint „Das ist keine vollständige E-Mail-Adresse.“ am Feld und die Liste bleibt unverändert.
- **AC-10:** Given eine offene Zahlung an einen Zahlungsdienst oder mit leerer Gegenpartei / When der Betreiber sie wählt / Then gibt es keinen Kasten „Woher kommt der Beleg?“.
- **AC-11 (nachgelagert):** Given der ausgelieferte Stand auf dem Server / When der tägliche Lauf einmal durchläuft und die Web-App eine offene Zahlung zeigt / Then endet der Lauf mit Erfolgsstempel und der Kasten erscheint; das Ergebnis steht ohne Namen und Zahlen als Kommentar an #158.

## Was darf sich nicht ändern

- Archiv wird nie geändert oder gelöscht, Gmail nur gelesen; `nachsuche.quellen` (Ableitung) und Suchfenster bleiben.
- Bestehende Tabellen in `bewegungen.sqlite`, „Kein Beleg nötig“, Beleg zuordnen per Klick (#167) und die Regel aus #155
  verhalten sich wie vorher; das Protokoll der Nachsuche bleibt nur Zahlen.

## Nicht dabei

Eigene Übersicht aller Gegenparteien mit Quellen (Alternative B), Domains oder Platzhalter als Quelle, Quellen außerhalb
des Postfachs (Portale, Links, #154 Schritt B), Recherche durch Claude (#173).

## Reihenfolge

Umgesetzt wird erst nach dem Merge von #155 auf dem dann aktuellen Hauptstand (gleiche Dateien `dienst.py`, `app.js`,
`texte_de.py`); Festlegungen und Wortlaut gelten unverändert.

## Scope

App-Code rund 170 Zeilen in 5 Dateien: `src/belege/eingang/nachsuche.py` (Tabelle, Änderungen lesen und schreiben,
wirksame Quelle), `src/belege/cli.py` (Nachsuche nutzt die wirksame Quelle), `src/belege/dienst.py` (Feld `quellen`,
neuer Endpunkt), `src/belege/web/app.js` (Kasten, vorhandene Stilklassen), `src/belege/texte_de.py` (Wortlaut).
Dazu ADR-0027, README (ein Satz). Keine neue Abhängigkeit, keine neue Berechtigung, kein neuer Konfigurationsschlüssel;
neue Tabelle `belegquelle`.

## Test Plan

`tests/test_nachsuche.py`: AC-1, AC-2, AC-7 (Fake-Gmail-Dienst aus `tests/test_gmail.py`). `tests/test_dienst.py`:
AC-3 bis AC-6. `tests/test_oberflaeche.py` (Playwright, erfundene Daten): AC-8 bis AC-10. Zuerst rot, dann grün; danach
Lauf von test_nachsuche, test_dienst, test_oberflaeche, test_cli, test_zuordnung.

## Definition of Done

Alle AC belegt, betroffene Tests grün, Ablauf im lokalen Dienst mit erfundenen Daten als Nutzer durchgespielt (Adresse
hinzufügen und entfernen, Neuladen), ausgeliefert, auf dem Server eingeschaltet, Lauf einmal erfolgreich, Kommentar an #158.

## Changelog

- 2026-12-26: Die ADR dieser Spec heißt nach dem Merge von #155 **ADR-0028** (Nummer 0027 hat „Kein Beleg nötig als Regel je Gegenpartei“); Inhalt unverändert.
