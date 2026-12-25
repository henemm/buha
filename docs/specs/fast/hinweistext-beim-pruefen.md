# Hinweistext beim Prüfen, Auslieferung 1: Regel, Speicher, Dienst (#15)

Teil von Ticket #15, Entscheidung: [ADR-0016](../../adr/0016-hinweistext-beim-pruefen.md). Zwei Auslieferungen (Tech Lead): **1. Regel, Speicher, Dienst (diese Spec)**; 2. Feld in der Prüfansicht (eigene Spec nach Entwurf und Wahl des Betreibers). Nach dieser Auslieferung deutet der Dienst einen Hinweis, die Prüfansicht zeigt ihn noch nicht.

## Ziel

Der Dienst deutet einen kurzen Hinweis („Software“) nach festen Regeln zu einem Konto und Steuerschlüssel und speichert den Hinweis mit der Entscheidung. Regel vor Modell: Wörterbuch aus den Kontobezeichnungen und den früheren Hinweisen des Betreibers, kein Sprachmodell.

## Scope

App-Code geschätzt 130 Zeilen in 3 Dateien: neu `src/belege/hinweis.py`, `src/belege/buchungen.py`, `src/belege/dienst.py`. Dazu `werkzeuge/hinweis_messen.py` (Messung, nur Zahlen). Tests: `tests/test_hinweis.py`, `tests/test_buchungen.py`, `tests/test_dienst.py`, `tests/test_hinweis_messen.py`. Nicht dabei: Oberfläche und Texte (Auslieferung 2), Sprachmodell, Claude-Anbindung.

## Festlegungen

- **Regel (`hinweis.deute(text, konten, fruehere, schluessel_je_konto)`)**, liest nur. Der Text wird kleingeschrieben, ä/ö/ü/ß zu ae/oe/ue/ss gefaltet, in Wörter ab 3 Buchstaben zerlegt, Füllwörter (`ALLERWELTSWOERTER`, dazu „kosten“, „konto“) entfallen. Ohne Wort: keine Deutung.
  1. **Früherer Hinweis:** haben frühere Hinweise dieselben Wörter, gilt deren Gegenkonto (Quelle „frueher“); führten sie zu verschiedenen Konten, gibt es keine Deutung und `mehrdeutig` ist wahr (#85, nicht raten).
  2. **Kontobezeichnung:** je Konto zählt, wie viele Wörter des Hinweises zu einem Wort der Bezeichnung passen (gleich, oder beide ab 5 Buchstaben und eines beginnt mit dem anderen). Gewinnt ein Konto allein, gilt es (Quelle „kontoname“); bei Gleichstand keine Deutung, `mehrdeutig` = wahr. Nie raten.
  3. **Schlüssel:** der häufigste frühere Schlüssel dieses Gegenkontos aus den Entscheidungen, bei Gleichstand der jüngste; sonst keiner (der Schlüssel des Belegs bleibt).
- **Speicher:** neue Spalte `entscheidung.hinweis` (`TEXT`, leer erlaubt), nachgerüstet wie `teile`. `entscheide(..., hinweis=None)`: getrimmt, höchstens 80 Zeichen, sonst ValueError, nichts gespeichert; leer gilt als keiner. `Speicher.deute(sha256, text)` liest Gegenkonten, frühere Hinweise und Schlüssel aus dem Speicher und liefert die Deutung; unbekannter Beleg: KeyError.
- **Derselbe Aussteller:** der Hinweis wirkt über die Entscheidung (früher Nr. 2, `bekannte_aussteller`): der nächste Beleg dieses Ausstellers wird mit dem gewählten Konto vorgeschlagen, ohne neuen Hinweis.
- **Dienst:** `POST /api/buchungen/{sha256}/hinweis` mit `{text}` antwortet 200 `{konto: {nummer, name}|null, steuer: {schluessel, text}|null, quelle, mehrdeutig}`; speichert nichts; 404 unbekannter Beleg, 400 `werte` bei Text, der kein String ist, leer oder über 80 Zeichen. `POST …/entscheiden` nimmt optional `hinweis` (ungültig: 400 `werte`).
- **Messung (`werkzeuge/hinweis_messen.py <kontoblatt>`):** nimmt als Hinweis den Buchungstext je Rechnungszeile (Näherung für eine Eingabe des Betreibers), deutet ihn nach der Regel gegen die Gegenkonten desselben Kontoblatts ohne diese Zeile und gibt nur Zahlen aus: richtig, falsch, keine Deutung, Quote. Die Messung gegen ein Sprachmodell (`--modell`, `claude -p`) läuft nur auf dem Server; ins Ticket kommt nur die Quote.
- Keine echten Belegdaten in Code, Tests, Doku oder Issues.

## Acceptance Criteria

- **AC-1:** Given die Konten „Software und Lizenzen“ und „Reisekosten“ / When der Hinweis „Software“ gedeutet wird / Then ist das Konto „Software und Lizenzen“ die Deutung mit Quelle „kontoname“; „Lizenz“ trifft dasselbe Konto, „Büromaterial“ trifft keines.
- **AC-2:** Given ein früherer Hinweis „Cloud“ mit Gegenkonto X / When „cloud“ oder „Cloud!“ gedeutet wird / Then gilt Gegenkonto X mit Quelle „frueher“, auch wenn ein Kontoname besser passt; bei zwei früheren gleichen Hinweisen auf verschiedene Konten keine Deutung, `mehrdeutig` wahr (#85).
- **AC-3:** Given zwei Konten mit gleich guter Übereinstimmung, ein Hinweis ohne Treffer oder nur Füllwörter / When gedeutet wird / Then gibt es kein Konto; bei Gleichstand ist `mehrdeutig` wahr, sonst falsch.
- **AC-4:** Given frühere Entscheidungen auf Gegenkonto X mit zweimal Schlüssel 401 und einmal 402 / When ein Hinweis auf X deutet / Then ist der Schlüssel 401; ohne frühere Entscheidung kein Schlüssel.
- **AC-5:** Given ein offener Beleg / When `entscheide` mit Hinweis „ Software “ läuft / Then ist „Software“ gespeichert; ein Hinweis mit 81 Zeichen, eine Zahl als Hinweis führt zu ValueError und nichts wird gespeichert; ohne Hinweis wie bisher; eine Datenbank ohne die Spalte läuft fehlerfrei.
- **AC-6:** Given eine Entscheidung mit Hinweis „Software“ auf Beleg A eines Ausstellers / When ein neuer Beleg desselben Ausstellers vorgeschlagen wird / Then kommt er mit dem gewählten Konto und ohne neuen Hinweis als sicher.
- **AC-7:** Given der Dienst / When `POST …/hinweis` mit „Software“ kommt / Then 200 mit Konto, Schlüssel (falls bekannt), Quelle, und die Datenbank ist unverändert; unbekannter Beleg 404; leerer, zu langer oder nicht-String-Text 400; `entscheiden` mit `hinweis` speichert ihn, mit ungültigem 400.
- **AC-8:** Given ein erfundenes Kontoblatt / When `hinweis_messen.py` läuft / Then stehen nur Zahlen und Quote in der Ausgabe, keine Namen, Konten oder Beträge, und die Regel ohne Modell liefert reproduzierbar dieselben Zahlen.

## Was darf sich nicht ändern

- Entscheiden ohne Hinweis wie heute; `entscheidung` und `regel` werden nur ergänzt; Prüfansicht, Claude-Anbindung und Quartalspaket unverändert.

## Test Plan

- `tests/test_hinweis.py`: AC-1 bis AC-4. `tests/test_buchungen.py`: AC-5, AC-6. `tests/test_dienst.py`: AC-7. `tests/test_hinweis_messen.py`: AC-8. Alle zuerst rot, dann grün; danach Lauf von test_buchungen, test_dienst, test_kontierung, test_konnektor.

## Definition of Done

- Alle AC durch Tests belegt, Ablauf lokal mit erfundenem Beleg über den Dienst durchgespielt (Hinweis deuten, entscheiden, nächster Beleg), Quote der Regel gemessen und im ADR ergänzt. Ticket #15 bleibt offen für Auslieferung 2 (Oberfläche).
