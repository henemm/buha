# Mini-Spec: Claude-Anbindung – Buchungen prüfen per Gespräch (#97)

Issue: #97 (Epic #37, aufgeteilt aus #22). Workflow: `claude-buchungen-pruefen`, Fast Track.

BuHa zeigt seit #22 die offenen unsicheren Buchungsvorschläge in der Prüfansicht; der Betreiber bestätigt sie mit „Stimmt so“
oder ändert Lieferant, Konto oder Steuer, und eine Änderung wird zur Regel für den Lieferanten. Der Konnektor (`/mcp`)
kann das bisher nicht. Neu kommen drei Werkzeuge dazu: offene Buchungen lesen, die Auswahl (Lieferanten, Konten,
Steuer) lesen und eine Buchung nach Ja des Betreibers entscheiden. Lesen und Entscheiden gehen genau den Weg der Web-App:
`dienst._offene_buchungen` (also `buchungen.Speicher.offene()`/`auswahl()`) und `buchungen.Speicher.entscheide()` wie in
`POST /api/buchungen/{sha256}/entscheiden`. Keine neue Prüflogik, kein Löschen, keine Änderung an der Prüfansicht.

## Festlegungen

- **`offene_buchungen`** (lesen, ohne Angaben): die offenen unsicheren Vorschläge ohne Entscheidung, Reihenfolge wie in
  BuHa (neueste Belege zuerst). Je Buchung eine Zeile mit Datum (TT.MM.JJJJ), Lieferant (Name und Nummer), Betrag in Euro
  (deutsch, „1.234,56 €“), Rechnungsnummer, Dateiname, Vorschlag Konto (Name und Nummer), Steuer in Worten (bei mehreren
  Steuersätzen der Text aus #96), Stufe in Worten mit Grund, weitere Gründe und Kennung (volle Prüfsumme). Fehlt ein
  Vorschlagswert (Lieferant, Konto oder Steuer unbekannt), steht dort „kein Vorschlag“. Ohne offene Buchungen ein klarer
  Satz. Fehlt `buchungen.sqlite`, gilt das als „keine offenen Buchungen“; die Datenbank wird dabei nicht angelegt.
- **`buchungsauswahl`** (lesen, Angabe `suche` optional): Lieferanten und Konten mit Nummer und Name sowie die
  Steuer-Möglichkeiten mit Schlüssel und Text, aus `auswahl()`. Mit `suche` nur Lieferanten und Konten, deren Name oder
  Nummer den Text enthält (Groß-/Kleinschreibung egal); die Steuer-Möglichkeiten immer vollständig.
- **`buchung_entscheiden`** (schreiben): Pflichtangabe `kennung` (6 bis 64 Hex-Zeichen, Anfang der Prüfsumme einer
  offenen Buchung), optional `lieferant` (Nummer), `konto` (Nummer), `steuer` (Schlüssel). Fehlt eine Angabe, gilt der
  Vorschlag. Danach `entscheide()` mit dem Zeitpunkt wie in der Web-App. Gleich dem Vorschlag → „bestätigt“, keine Regel;
  sonst „geändert“ und Regel für den Lieferanten. Bei mehreren Steuersätzen wird nur Lieferant und Konto entschieden, der
  Beleg bleibt für das Aufteilen (#98) vorgemerkt; eine mitgegebene Steuer wird dann nicht verwendet, und die Antwort sagt das.
- **Anweisung** (`instructions`): nennt die drei neuen Werkzeuge; entscheiden nur nach ausdrücklichem Ja des Betreibers, vorher
  Lieferant, Datum, Betrag, Vorschlag und die geplante Entscheidung nennen und bestätigen lassen; eine Änderung gilt ab
  jetzt für alle Belege dieses Lieferanten; eine Entscheidung lässt sich nicht zurücknehmen und nichts wird gelöscht.
- **Sichtbare Texte (wörtlich, neu in `texte_de.KONNEKTOR`):**
  - Werkzeugnamen `offene_buchungen`, `buchungsauswahl`, `buchung_entscheiden`; Titel „Buchungen zum Prüfen“,
    „Auswahl für Buchungen“, „Buchung entscheiden“.
  - „Keine Buchungen zum Prüfen.“
  - „Bestätigt: {buchung}.“
  - „Geändert: {buchung}. Gemerkt: gilt ab jetzt für alle Belege von {lieferant}.“
  - „Der Beleg hat mehrere Steuersätze: Lieferant und Konto sind entschieden, die Steuer nicht. Der Beleg bleibt für das
    Aufteilen vorgemerkt.“
  - Fehler: „Keine offene Buchung mit der Kennung {k} gefunden.“, „Die Kennung {k} passt zu mehreren offenen
    Buchungen. Bitte mehr Zeichen angeben.“, „Über diese Buchung wurde gerade anderswo entschieden. Bitte die Liste neu
    abrufen.“, „Lieferant, Konto oder Steuer passt nicht zur Auswahl. Die Auswahl zeigt buchungsauswahl.“, „Zu dieser
    Buchung fehlt ein Vorschlag für {was}. Bitte angeben.“, „Die Buchungen lassen sich gerade nicht lesen. Bitte später
    noch einmal versuchen.“; Lauf belegt: derselbe Satz wie `anhang.fehler.lauf`; Abnahme-Instanz: „Diese BuHa ist die
    Abnahme-Instanz: Hier wird nur gelesen, Buchungen entscheiden geht hier nicht.“ (bzw. der bestehende Satz erweitert).

## Acceptance Criteria

- **AC-1:** Given der Konnektor / When Claude `tools/list` abruft / Then stehen dort zusätzlich `offene_buchungen` und `buchungsauswahl` mit `readOnlyHint: true` und `buchung_entscheiden` mit Pflichtangabe `kennung` (mindestens 6 Zeichen), optional `lieferant`, `konto` (Zahl) und `steuer` (Text), `readOnlyHint: false`, `destructiveHint: false`, `idempotentHint: false`; die bisherigen sieben Werkzeuge bleiben unverändert, und kein Werkzeug heißt oder wirkt wie Löschen.
- **AC-2:** Given zwei offene unsichere Vorschläge und ein entschiedener in einer erfundenen `buchungen.sqlite` / When Claude `offene_buchungen` aufruft / Then nennt die Antwort genau die zwei offenen, neueste zuerst, je mit Datum, Lieferant, Betrag in Euro, Rechnungsnummer, Dateiname, Konto, Steuer in Worten, Stufe mit Grund, weiteren Gründen und Kennung; ohne offene Buchungen bzw. ohne Datenbank „Keine Buchungen zum Prüfen.“, und es entsteht keine Datenbankdatei.
- **AC-3:** Given eine Auswahl mit mehreren Lieferanten und Konten / When Claude `buchungsauswahl` ohne bzw. mit `suche` aufruft / Then nennt die Antwort alle Lieferanten und Konten mit Nummer und Name bzw. nur die zum Suchtext passenden, und immer alle Steuer-Möglichkeiten mit Schlüssel und Text.
- **AC-4:** Given ein offener Vorschlag / When Claude `buchung_entscheiden` nur mit den ersten 6 Zeichen seiner Kennung aufruft / Then ist in `entscheidung` „bestaetigt“ mit den Vorschlagswerten gespeichert, keine Regel angelegt, und die Antwort beginnt mit „Bestätigt:“ und nennt Lieferant, Datum und Betrag; danach fehlt die Buchung in `offene_buchungen` und in `GET /api/aufgaben`.
- **AC-5:** Given ein offener Vorschlag mit Konto „Telefon und Internet“ / When Claude `buchung_entscheiden` mit einem anderen Konto aus der Auswahl aufruft / Then sind „geaendert“ und eine Regel für diesen Lieferanten gespeichert, genau wie nach demselben Schritt in BuHa, und die Antwort enthält „Gemerkt: gilt ab jetzt für alle Belege von <Lieferant>.“
- **AC-6:** Given ein offener Vorschlag mit mehreren Steuersätzen / When Claude ihn entscheidet (mit oder ohne `steuer`) / Then sind nur Lieferant und Konto entschieden (Steuer leer), und die Antwort enthält den Satz zu mehreren Steuersätzen.
- **AC-7:** Given eine Kennung, die zu keiner offenen Buchung passt, zu mehreren passt, zu kurz oder kein Hex ist, eine schon entschiedene Buchung, ein Wert außerhalb der Auswahl oder ein fehlender Vorschlag ohne Angabe / When `buchung_entscheiden` aufgerufen wird / Then antwortet es mit `isError: true` und dem passenden Satz, und in `entscheidung` und `regel` steht nichts Neues.
- **AC-8:** Given der tägliche Lauf hält die Datenbank belegt bzw. die Datenbank ist unlesbar / When Claude liest oder entscheidet / Then kommt mit `isError: true` der Satz zum laufenden Lauf bzw. „Die Buchungen lassen sich gerade nicht lesen. …“; nichts wird gespeichert.
- **AC-9:** Given die Abnahme-Instanz (`BUHA_NUR_LESEN=1`) / When Claude `buchung_entscheiden` aufruft / Then antwortet es mit `isError: true` und dem Satz, dass hier nur gelesen wird, ohne die Datenbank zu öffnen; `offene_buchungen` und `buchungsauswahl` funktionieren dort.
- **AC-10:** Given der Anweisungstext bei `initialize` / When Claude sich verbindet / Then nennt er die drei neuen Werkzeuge und sagt: entscheiden nur nach ausdrücklichem Ja, vorher Lieferant, Datum, Betrag, Vorschlag und die geplante Entscheidung nennen; eine Änderung gilt ab jetzt für alle Belege des Lieferanten; nichts wird gelöscht.

## Was darf sich nicht ändern

- Die sieben bestehenden Werkzeuge, ihre Namen und Ausgaben; Prüfansicht und `/api/buchungen/…` der Web-App.
- Archiv, Manifest, Merkliste unberührt; Entscheidungen werden nie gelöscht oder überschrieben; kein Schreibweg in der Abnahme-Instanz.
- Anmeldung von `/mcp` (nur Bearer, #16). Keine echten Belegdaten in Code, Tests, Doku oder Issues; keine neue Abhängigkeit.

## Scope

- `src/belege/konnektor.py` (drei Werkzeuge, Anweisung, Fehlerabbildung), `src/belege/dienst.py` (Zugang bekommt Lesen und
  Entscheiden der Buchungen über die vorhandenen Wege), `src/belege/texte_de.py` (Texte), README (Werkzeugliste).
  Geschätzt rund 120 Zeilen App-Code in 3 Dateien.

## Manuelle Test-Schritte

Keine; alles über automatische Tests und den Aufruf des lokal gestarteten Dienstes per `/mcp` mit erfundenen Daten.

## Inline-Test (wird während Implementierung geschrieben)

- [ ] `tests/test_konnektor.py` (AC-1 bis AC-10, mit erfundener `buchungen.sqlite` in `tmp_path`) und `tests/test_dienst.py` (AC-4, AC-5, AC-9 über `/mcp` am Dienst samt Vergleich mit `/api/aufgaben`), zuerst rot.

## Test Plan

- Gezielt `tests/test_konnektor.py` und `tests/test_dienst.py`, danach die betroffenen Testdateien.
- Durchlauf: Dienst lokal starten mit erfundener `buchungen.sqlite`, per HTTP `tools/call` lesen, eine Buchung bestätigen, eine ändern, dann in BuHa (`/api/aufgaben`) prüfen, dass beide verschwunden sind und die Regel steht.

## Definition of Done

- AC-1 bis AC-10 erfüllt, alle Tests grün, Durchlauf belegt, README aktualisiert, ausgeliefert auf dem Server, Issue #97 geschlossen.
