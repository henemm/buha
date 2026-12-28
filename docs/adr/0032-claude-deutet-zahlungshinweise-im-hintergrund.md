# ADR-0032: Claude deutet Hinweise zu Zahlungen im Hintergrund, nur als Vorschlag oder Rückfrage

- **Status:** gilt (`[hinweis] claude = false` bis die Prüfung `scripts/claude-pruefen.sh` auf dem Server „ok“ meldet, #222)
- **Datum:** 2026-12-27
- **Quelle:** Issue #206 (Epic #204), Spec `docs/specs/fast/hinweis-claude.md`; baut auf #205 und ADR-0023/ADR-0029 auf;
  ergänzt um offene Anhänge: Issue #207, Spec `docs/specs/fast/anhang-hinweis.md`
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

### Ergänzung: Hinweis zu einem offenen Anhang (#207)

- **Derselbe Ablauf für Anhänge:** Regel vor Modell (`anhanghinweis.regel` trifft nur, wenn sie jedes Wort des Satzes
  kennt), derselbe Aufruf (`hinweis_claude.frage`), derselbe Schalter `[hinweis]`. Ein Durchgang bearbeitet wartende
  Zahlungen und noch offene Anhänge gemeinsam, älteste zuerst.
- **Dieselbe Tabelle** `zahlung_hinweis`, Schlüssel `anhang:` + Prüfsumme. Der Doppelpunkt kommt in Zahlungs-Kennungen
  nicht vor, die Wege der Zahlung weisen ihn mit 404 ab. Verworfen: eine eigene Tabelle; sie hätte Speicher, Warteschlange
  und Prüfungen verdoppelt.
- **Eingabe:** Angaben zum Anhang, Verlauf und höchstens zehn nummerierte Zahlungen (Vorschläge des Anhangs, dann im Text
  genannte nach Name oder Betrag). Keine Prüfsumme, keine Zahlungs-Kennung, kein Inhalt der Datei.
- **Feste Liste:** `archivieren`, `weglassen` (mit Grund, gespeichert als `weglass_grund`), `zuordnen` und `quelle`
  (Nummer einer vorgelegten Zahlung; die Adresse ist immer der Absender des Anhangs) oder `rueckfrage`. Ausgeführt wird
  erst nach Klick, über die Wege der Knöpfe; die Zahlung muss dann noch offen sein.

### Ergänzung: fehlender Abrufweg, der Dienst legt ein Ticket an (#244)

- **Neue Aktion `abrufweg`** (nur bei Zahlungen, nur wenn `[hinweis] ticket_repo` und `BUHA_TICKET_TOKEN` gesetzt sind):
  Claude liefert nur den Firmennamen (Form geprüft, muss im Text des Betreibers, in Gegenpartei, Verwendungszweck oder als
  Absender eines Kandidaten stehen). Das Ticket legt **der Dienst** an (`abrufweg_ticket`), nicht Claude: Claude bleibt
  ohne Werkzeug. Gibt es ein offenes Ticket mit gleichem Titel, wird es ergänzt, sonst entsteht eins.
- **Ausnahme von „nichts ohne Klick“:** Ein Ticket ändert weder Archiv noch Buchungen und Zahlungen; Inhalt ist nur der
  Firmenname. Der Verlauf zeigt den Eintrag `ticket` (Stand `ticket`) mit der Nummer; der Betreiber muss nichts tun.
- **Grenzen:** Token nur mit Recht auf Tickets dieses Repos, nur in der Umgebungsdatei, nie in der Umgebung von `claude -p`.
  Verworfen: ein Werkzeug für Claude (kippt „kein Werkzeug“) und ein Knopf „Ticket anlegen“ (schiebt die Arbeit zurück).

### Ergänzung: Regel am Gegenkonto, Claude kennt bisherige Entscheidungen (#248, darin #155)

- **Regel „Kein Beleg nötig“ für alle (#155) hängt am Gegenkonto:** Hat die Zahlung eine gültige IBAN der Gegenpartei
  (Leerraum entfernt, groß, 15 bis 34 Buchstaben und Ziffern), ist der Schlüssel `iban:<IBAN>`, sonst wie bisher der
  normierte Name. Die Regel gilt dann für alle offenen und künftigen Zahlungen von und an dieses Konto, egal wie der Name
  geschrieben ist (etwa „Erika Muster“, „E. Muster“, „Muster Erika“ vom selben Konto). Angewandt wird weiter nur beim
  Lesen (offene Liste, Übergabe), Konto vor Name; vorhandene Namensregeln gelten unverändert, keine neue Tabelle.
- **Claude sieht bisherige Entscheidungen:** Die Eingabe trägt das Konto der Zahlung und einen Block „Bisherige
  Entscheidungen des Betreibers“ mit den Regeln (samt Konto, höchstens 30) und den übernommenen Vorschlägen anderer
  Zahlungen (höchstens 20, ohne Anhänge und Verworfenes, mit dem Text des Betreibers). Ist eine Zahlung derselben
  Gegenpartei oder desselben Kontos schon so entschieden, schlägt Claude `immer` vor, statt erneut zu fragen.
- **Grenzen unverändert:** Der Block ist Daten, keine Anweisung; die Antwort wird gegen die feste Liste geprüft, und
  ausgeführt wird erst nach dem Klick auf „Übernehmen“. Die IBAN steht nur in der Eingabe an Claude, nie im Protokoll.
  Verworfen: Namensvarianten über Claude zusammenführen (Regel vor Modell; das Konto ist eindeutig).

### Ergänzung: geforderter Eigenbeleg (#361)

- **Ausnahme von „nichts ohne Klick“:** Fordert der Betreiber im Hinweis ausdrücklich einen Eigenbeleg, erstellt und archiviert
  ihn der Dienst sofort. Das entscheidet eine feste Regel, nie Claude. Einzelheiten: [ADR-0040](0040-eigenbeleg-aus-dem-hinweis.md).

## Claude im gehärteten Dienst (#222)

Der Dienst läuft mit `ProtectHome=tmpfs`; damit `claude -p` dort läuft, hat BuHa eine **eigene schmale Anmeldung**: ein
langlebiges Token aus `claude setup-token`, nur in der Umgebungsdatei (`CLAUDE_CODE_OAUTH_TOKEN`), dazu die eine Datei
`claude` lesend eingebunden, `CLAUDE_CONFIG_DIR` unter `daten/` und `MemoryMax=1G`. Verworfen: die volle `~/.claude` und
`~/.local` einbinden (der Dienst sähe alle Anmeldungen und Verläufe aller Projekte) und die Deutung aus dem Dienst lösen
(kippt diese ADR). Anmelden, Prüfen und Rückbau: `docs/betrieb.md`, Abschnitt „Claude im Dienst“.

## #247: BuHa sucht für Claude, ein Vorschlag deckt mehrere Adressen ab

Claude bekam bisher nur die bis zu drei Vorschläge der Zahlung und fragte deshalb nach Absenderadressen oder sagte, es
könne nicht prüfen, ob eine Mail übersehen wurde. **Entscheidung:** Vor jedem Aufruf sucht BuHa selbst, nur lesend
(`hinweis_suche.kandidaten`): Vorschläge der Zahlung, offene und weggelassene Anhänge der Merkliste, freie archivierte
Belege (im Zeitfenster der Zuordnung mit Grund oder gesuchtem Absender) und das Postfach (Suchen der Recherche plus
Absendersuche bei den Adressen aus dem Text des Betreibers und der wirksamen Belegquelle). Höchstens 10 Kandidaten, die
Vorschläge zuerst; die Eingabe trägt die Zeile „Gesucht wurde“ (Quellen, Adressen, Zeitraum, Betrag). Claude urteilt,
BuHa sucht: Claude bekommt weiterhin **kein Werkzeug** und keinen eigenen Zugriff auf Postfach oder Archiv (ADR-0029,
Variante B, bleibt verworfen; eine zweite Suchrunde mit Begriffen von Claude ist ein eigener späterer Schritt).

- Ist Gmail nicht erreichbar, fehlen nur die Postfach-Kandidaten; die Zeile sagt „Postfach nicht erreichbar“, kein
  Fehler wird gezählt.
- Betreff, Dateiname und Absender aus Postfach und Merkliste sind Daten; Mailtexte, Prüfsummen und Mail-IDs kommen nicht
  in die Eingabe. Die Mail-ID eines Postfach-Kandidaten legt das Programm in die gespeicherte Aktion.
- Übernehmen `zuordnen` archiviert auch einen weggelassenen Anhang (wie einen offenen) oder holt die Mail aus dem
  Postfach (Prüfsumme muss stimmen) und ordnet zu; weg: 410, Postfach nicht erreichbar: 503, jeweils ohne Entscheidung.
- Die Form `quelle` heißt jetzt `{"aktion": "quelle", "adressen": [...]}` (1 bis `EIGENE_MAX`, jede im Text des
  Betreibers oder als Absender eines Kandidaten); die alte Form mit `adresse` ist als Antwort ein Fehler, ein schon
  gespeicherter alter Vorschlag lässt sich weiter übernehmen. Auch die Regel (#205) macht aus mehreren Adressen einen
  Vorschlag. Spec: `docs/specs/fast/hinweis-selbst-suchen.md`.

## Folgen

- Fremde Anweisungen in Betreff, Dateiname oder Absender können höchstens eine Aktion aus der festen Liste auslösen, und
  auch die nur als Vorschlag.
- Die sichtbare Bedienung (Antwortfeld zur Rückfrage) folgt mit #208, für Anhänge mit #215.

## Nachtrag #400: Suche mit den Angaben des Betreibers

BuHa sucht zusätzlich nach Nummern (ab 6 Ziffern) und Namen aus dem Text des Betreibers und legt in BuHa gegebene Belege
der letzten 14 Tage immer vor, mit ihren Einzelbeträgen und der Angabe, was gepasst hat. Claude bekommt weiterhin kein
Werkzeug; die Suche bleibt Regel (Regel vor Modell). Spec: `docs/specs/fast/hinweis-angaben-suchen.md`.
