# Mini-Spec: Claude-Anbindung – Schreibwerkzeuge für offene Anhänge (#17)

Der Konnektor (`/mcp`, #15/#16) kann offene Anhänge bisher nur zeigen. Neu kommen zwei Werkzeuge dazu, mit denen Claude
nach Ja des Betreibers einen offenen Anhang archiviert oder weglässt. Beide gehen denselben Weg wie die Knöpfe der Web-App
(`POST /api/aufgaben/{sha}/archivieren|weglassen`, `dienst._aendern`: Sperre `daten/lauf.lock`, Merkliste frisch lesen,
Stand prüfen, ändern, speichern; Archivieren holt die Datei aus Gmail und legt sie nur ergänzend ins Archiv). Ein
Löschwerkzeug gibt es nicht. Nachtrag Betreiber 2026-12-23 (ADR-0010): weil die Web-App Weggelassenes nur direkt nach dem
eigenen Klick zurückholt, nennt Claude auch die weggelassenen Anhänge und holt einen davon auf Ja zurück.

## Acceptance Criteria
- **AC-1:** Given der Konnektor / When Claude `tools/list` abruft / Then stehen dort zusätzlich die Schreibwerkzeuge `anhang_archivieren`, `anhang_weglassen` und `anhang_zurueckholen` (AC-9) sowie das Lesewerkzeug `weggelassene_anhaenge` (AC-8); die Schreibwerkzeuge je mit Pflichtangabe `kennung` (mindestens 6 Zeichen), `readOnlyHint: false`, `destructiveHint: false`, `idempotentHint: false`; die drei Lesewerkzeuge bleiben unverändert mit `readOnlyHint: true`, und kein Werkzeug heißt oder wirkt wie Löschen.
- **AC-2:** Given ein offener Anhang in der Merkliste / When Claude `anhang_weglassen` mit den ersten 6 bis 64 Zeichen seiner Kennung aufruft / Then steht er in `zustand.json` auf „weglassen“ mit `entschieden_am`, wie nach dem Knopf in der Web-App, und die Antwort nennt Datum, Absender, Betreff und Datei des Anhangs und dass er in BuHa zurückgeholt werden kann.
- **AC-3:** Given ein offener Anhang, das Postfach liefert die Datei / When Claude `anhang_archivieren` aufruft / Then liegt die Datei im Archiv und im Index, der Eintrag ist aus der Merkliste gestrichen, und die Antwort nennt den Anhang und dass er jetzt archiviert ist.
- **AC-4:** Given eine Kennung, die zu keinem offenen Anhang passt, zu mehreren passt, zu kurz oder kein Hex ist, oder ein schon weggelassener Anhang / When eines der beiden Werkzeuge aufgerufen wird / Then antwortet es mit `isError: true` und einem verständlichen Satz, und `zustand.json` bleibt byte-gleich.
- **AC-5:** Given der tägliche Lauf hält die Sperre, das Postfach oder das Archiv ist nicht erreichbar, die Mail ist aus dem Postfach verschwunden oder die Merkliste ist beschädigt / When Claude archiviert oder weglässt / Then kommt derselbe Satz wie in der Web-App (Lauf arbeitet, Postfach/Archiv nicht erreichbar, Anhang nicht mehr im Postfach, Merkliste beschädigt) mit `isError: true`; der Anhang bleibt offen.
- **AC-6:** Given die Abnahme-Instanz (`BUHA_NUR_LESEN=1`) / When Claude eines der beiden Werkzeuge aufruft / Then antwortet es mit `isError: true` und dem Satz, dass hier nur gelesen wird, ohne Sperre, Postfach, Archiv oder `zustand.json` zu berühren.
- **AC-7:** Given der Anweisungstext (`instructions` bei `initialize`) / When Claude sich verbindet / Then sagt er: archivieren und weglassen nur nach ausdrücklichem Ja, vorher den Anhang mit Absender, Betreff, Datum und dem geplanten Schritt nennen und bestätigen lassen; löschen geht nicht; Weggelassenes holt der Betreiber in BuHa zurück. Der Satz „liest du nur“ entfällt.

- **AC-8:** Given weggelassene Anhänge in der Merkliste / When Claude `weggelassene_anhaenge` abruft / Then nennt es sie wie `offene_anhaenge` (Datum, Absender, Betreff, Datei, Kennung), neueste zuerst, `readOnlyHint: true`; ohne weggelassene einen klaren Satz.
- **AC-9:** Given ein weggelassener Anhang / When Claude `anhang_zurueckholen` mit 6 bis 64 Zeichen seiner Kennung aufruft / Then ist er wieder offen wie nach „Rückgängig“ in der Web-App (Annotations wie AC-1); unpassende Kennung oder ein offener Anhang ergibt `isError: true` mit `zustand.json` byte-gleich; Abnahme-Instanz, Sperre und beschädigte Merkliste wie AC-5/AC-6.
- **Klarstellung AC-2/AC-7:** Statt „in BuHa zurückholen“ sagen Antwort und Anweisung, dass Claude den Anhang auf Ja zurückholen kann; die Anweisung nennt die zwei neuen Werkzeuge.

## Was darf sich nicht ändern
- Die drei Lesewerkzeuge, ihre Namen und Ausgaben; die Wege der Web-App und ihr Verhalten.
- Archiv nur ergänzend (GoBD, ADR-0008); kein Schreibweg in der Abnahme-Instanz.
- Anmeldung von `/mcp` (nur Bearer, #16).
- Keine echten Belegdaten in Code, Tests, Doku oder Issues.

## Manuelle Test-Schritte
Keine; alles über automatische Tests und den Aufruf des laufenden Dienstes per `/mcp` mit erfundenen Daten.

## Inline-Test (wird während Implementierung geschrieben)
- [ ] tests/test_konnektor.py (AC-1, AC-2, AC-4, AC-6, AC-7, AC-8, AC-9) und tests/test_dienst.py (AC-3, AC-5, AC-9 über den Weg `/mcp` mit Test-Postfach und lokalem Archiv), zuerst rot.

## Scope
- src/belege/konnektor.py (zwei Werkzeuge, Anweisung, Fehlerabbildung), src/belege/dienst.py (Zugang bekommt den Entscheidungsweg `_aendern` und `nur_lesen`), src/belege/texte_de.py (Texte), README.md/docs (Werkzeugliste). Nicht: Oberfläche, Anmeldung, Zustimmungsseite (#66).

## Definition of Done
- Alle Tests grün, gezielte Tests beweisen Schreiben und Nicht-Schreiben, Aufruf am lokal gestarteten Dienst über `/mcp` belegt, PR gemergt, auf dem Server ausgeliefert, Issue #17 geschlossen.

## Test Plan
- tests/test_konnektor.py und tests/test_dienst.py gezielt, dann die betroffenen Testdateien; lokaler Dienst mit `archiv.typ = "lokal"` und erfundener Merkliste, Aufruf `tools/call` per HTTP.
