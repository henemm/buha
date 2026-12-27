# ADR-0032: Claude deutet Hinweise zu Zahlungen im Hintergrund, nur als Vorschlag oder Rückfrage

- **Status:** gilt (`[hinweis] claude = false` bis `claude` auf dem Server angemeldet ist)
- **Datum:** 2026-12-27
- **Quelle:** Issue #206 (Epic #204), Spec `docs/specs/fast/hinweis-claude.md`; baut auf #205 und ADR-0023/ADR-0029 auf
- **Entscheidung von:** Betreiber (Anforderung „Hinweis zu einer Zahlung, Claude hilft“), Umsetzung Tech Lead

## Kontext

Der Betreiber schreibt zu einer Zahlung ohne Beleg einen freien Hinweis („Gehört zur Rechnung vom 3.12. im Postfach“).
Die feste Regel aus #205 deutet nur Adressen und feste Gründe; alles andere bleibt auf „wartet“ (Nulllinie ohne Modell).

## Entscheidung

- **Regel vor Modell:** Jeder Hinweis und jede Antwort geht zuerst durch `zahlungshinweis.deute`. Nur was danach auf
  „wartet“ steht, geht an Claude.
- **Warteschlange ist der Stand in der Datenbank** (Tabelle `zahlung_hinweis`, nur einfügen; neue Arten `rueckfrage`,
  `antwort`, `fehler`). Eine Hintergrundaufgabe des Dienstes läuft, solange `[hinweis] claude = true`: beim Start, sofort
  nach jedem Hinweis, sonst alle `abstand` Sekunden; eine Zahlung nach der anderen, älteste zuerst. Ein Ergebnis wird nur
  gespeichert, wenn der bearbeitete Eintrag im selben Schreibvorgang noch der jüngste ist. Belegt der tägliche Lauf die
  Datenbank, bleibt alles stehen, ohne Fehler zu zählen.
- **Aufruf wie ADR-0023/0029, aber ohne Werkzeug:** `claude -p --output-format json --model <modell>
  --no-session-persistence --tools "" --strict-mcp-config` über das Abo, ohne `ANTHROPIC_API_KEY` und
  `ANTHROPIC_AUTH_TOKEN`, im leeren Wegwerf-Ordner, Zeitgrenze `zeitgrenze`; der Aufruf läuft im Thread.
- **Eingabe nur Daten:** Zahlung, Verlauf ab dem jüngsten Hinweis (mit Rolle), Kandidaten nummeriert ab 1 (Vorschläge der
  Zahlung samt Recherche-Fund, ohne Doppel), je Feld 200 Zeichen, als JSON-Text. Keine Prüfsummen, keine Mailtexte.
- **Antwort gegen eine feste Liste:** genau ein JSON-Objekt `kein-beleg` (fester Grund, `immer` nur mit Namen), `quelle`
  (Adresse muss im Text des Betreibers oder als Absender eines Kandidaten stehen, nur mit Namen), `zuordnen` (Nummer aus
  der vorgelegten Menge) oder `rueckfrage`. Alles andere ist ein `fehler` (nur die Art, nie Inhalte); nach `versuche`
  Fehlern ist der Stand „ungedeutet“, bis ein neuer Hinweis kommt.
- **Nichts ohne Klick:** Ein Vorschlag wird wie in #205 übernommen oder verworfen; `zuordnen` geht über denselben Weg wie
  der Knopf „Zuordnen“. Eine Rückfrage beantwortet der Betreiber über denselben Weg wie den Hinweis.
- **Schalter** `[hinweis]`: `claude` (ohne Abschnitt: aus), `modell` („sonnet“), `zeitgrenze` (120), `abstand` (60),
  `versuche` (3).

## Folgen

- Fremde Anweisungen in Betreff, Dateiname oder Absender können höchstens eine Aktion aus der festen Liste auslösen, und
  auch die nur als Vorschlag.
- Die sichtbare Bedienung (Antwortfeld zur Rückfrage) folgt mit #208.
