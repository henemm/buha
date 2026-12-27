# Mini-Spec: Suche in „Aufgaben“ (#251)

Anlass: PO 27.12.2026, Ticket #251. Vorbild ist die Suche in der Belegliste (#12): Suche auf dem Gerät, gleiche Bedienung, gleiches Tastenkürzel `/`. ADR-0004 (Desktop zuerst) und ADR-0017 (jedes Kürzel steht am Knopf bzw. in der Übersicht) gelten. Es gibt keinen neuen Serveraufruf: die Aufgabenliste ist schon im Browser geladen.

## Scope

Betroffen: `src/belege/web/index.html` (Abschnitt `#anhaenge`), `src/belege/web/app.js` (`anhaengeZeigen`, `reiterKennungen`, `weggelassenListe`, `buchungenListe`, `gebuchtListe`, Tastatur), `src/belege/web/app.css`, `src/belege/texte_de.py`. Tests: `tests/test_oberflaeche.py`. Keine neue Abhängigkeit, kein neuer gespeicherter Schlüssel (die Suche wird nirgends gemerkt).

## Festlegungen

- **Ein Suchfeld** steht oben in der Liste, über der Reiterleiste, und gilt für beide Reiter. Gleiche Form wie das Feld der Belegliste (Lupe, `type=search`).
- **Suchregel (feste Regeln, kein Modell):** Die Eingabe wird in Wörter geteilt; jedes Wort muss passen (UND), ohne Groß-/Kleinschreibung. Ein Wort passt, wenn es im Text der Zeile vorkommt, oder wenn es ein Betrag ist (`119`, `119,00`, `119.5`) und dem Betrag der Zeile genau gleich ist (Vorzeichen egal). Durchsucht werden:
  - Anhang (offen oder weggelassen): Absender, Betreff, Dateiname.
  - Zahlung ohne Beleg: Gegenpartei, Verwendungszweck, Betrag.
  - Buchung (zum Prüfen und gebucht): Lieferantenname, Verwendungszweck (soweit die Zeile ihn zeigt), Betrag.
  - Nicht durchsucht werden Regeln und die Zeile „bei DATEV gedeckt“.
- **Wirkung:** Alle Listen der Seite zeigen nur Treffer; Gruppenköpfe zeigen die Zahl der Treffer. Die Zähler der Reiter zeigen während der Suche die Zahl der offenen Treffer des Reiters. In „Gebucht“ zeigt die Suche alle Treffer (nicht nur die neuesten fünf, kein „Alle anzeigen“-Knopf). Ist die gewählte Zeile ausgeblendet, wird die erste sichtbare Zeile des Reiters gewählt. Leert der Nutzer das Feld, ist alles wie vorher.
- **Leeres Ergebnis:** Gibt es im gewählten Reiter keine offene Zeile zum Suchbegriff (offene Anhänge bzw. Zahlungen ohne Beleg und Buchungen zum Prüfen), steht oben in der Liste der Satz „Nichts Offenes zu ‚…‘.“ mit dem Suchbegriff. Treffer unter „Weggelassen“ oder „Gebucht“ stehen darunter weiter, damit sichtbar bleibt, dass es den Vorgang gibt, er aber nicht offen ist. Der Satz fehlt, sobald offene Treffer da sind.
- **Bedienung wie in der Belegliste:** `/` springt in das Suchfeld (auf der Aufgabenseite, nicht im Eingabefeld und nicht bei offener Rückfrage), `Esc` im Feld verlässt es und gibt der gewählten Zeile den Fokus bzw. nimmt den Fokus aus dem Feld. Tab im Suchfeld bleibt normales Weiterspringen (der Reiterwechsel per Tab gilt weiter nur außerhalb von Eingabefeldern). Pfeiltasten wirken nach Verlassen des Feldes in den sichtbaren Zeilen.
- **Das Feld bleibt**, wenn die Liste neu geladen wird (z. B. nach Archivieren); der Suchbegriff gilt weiter. Beim Verlassen der Aufgabenseite wird er geleert.

### Neue sichtbare Texte (wörtlich)
- Platzhalter: „Suchen: Name, Betreff, Zweck, Betrag“
- Leeres Ergebnis: „Nichts Offenes zu ‚{begriff}‘.“
- Übersicht der Kürzel: `hilfe.suche` wird zu „In die Suche (Belege, Aufgaben)“.

## Acceptance Criteria
- **AC-1:** Given die Aufgabenseite am Desktop mit mehreren erfundenen offenen Anhängen, Zahlungen ohne Beleg und Buchungen / When im Suchfeld ein Teil der Gegenpartei bzw. des Absenders eingetippt wird / Then bleiben in beiden Reitern nur die passenden Zeilen, die Gruppenköpfe und Reiterzähler zeigen die Trefferzahl, und mehrere Wörter müssen alle passen.
- **AC-2:** Given Zahlungen mit erfundenem Verwendungszweck und Betrag / When ein Wort aus dem Verwendungszweck bzw. ein Betrag wie `119` oder `119,00` eingegeben wird / Then erscheinen genau die Zahlungen mit diesem Zweck bzw. diesem Betrag (119 findet 119,00 €, nicht 1.119,00 €).
- **AC-3:** Given ein Suchbegriff, zu dem es keine offene Zeile im gewählten Reiter gibt / When die Liste gezeigt wird / Then steht dort „Nichts Offenes zu ‚<Begriff>‘.“, und die Liste enthält keine Zeile dieses Reiters; sobald der Begriff wieder eine offene Zeile trifft oder das Feld leer ist, verschwindet der Satz.
- **AC-4:** Given ein weggelassener Anhang und eine gebuchte Buchung, die zum Begriff passen, aber keine offene Zeile / When gesucht wird / Then steht „Nichts Offenes …“ und darunter weiter der Treffer unter „Weggelassen“ bzw. „Gebucht“ (bei „Gebucht“ auch ein Treffer, der ohne Suche hinter „Alle anzeigen“ läge).
- **AC-5:** Given die gewählte Zeile wird durch die Suche ausgeblendet / When die Liste gefiltert ist / Then ist die erste sichtbare Zeile des Reiters gewählt und das Detail zeigt sie; gibt es keine, zeigt das Detail wie bei leerem Reiter den Leerzustand.
- **AC-6:** Given die Aufgabenseite / When `/` gedrückt wird (Fokus nicht in einem Eingabefeld) / Then liegt der Fokus im Suchfeld; `Esc` im Feld nimmt ihn heraus, und ↑ ↓ wählen danach nur sichtbare Zeilen; Tab im Feld bleibt normales Weiterspringen und wechselt nicht den Reiter.
- **AC-7:** Given ein gesetzter Suchbegriff / When eine Zeile archiviert wird und die Liste neu lädt / Then gilt der Suchbegriff weiter, und nach dem Wechsel zu „Belege“ und zurück ist das Feld leer.
- **AC-8:** Given ein schmaler Bildschirm (390×844) / When gesucht wird / Then funktioniert das Feld ebenso und der Wechsel Liste ↔ Detail mit „Zurück“ bleibt unverändert.
- **AC-9:** Given die Übersicht der Kürzel / When sie geöffnet wird / Then steht „In die Suche (Belege, Aufgaben)“ bei `/`.

## Was darf sich nicht ändern
- Archivieren, Weglassen, Zurückholen, Beleg nachreichen, Grund ohne Beleg, Zuordnen, Regeln: Verhalten und Serveraufrufe unverändert; die Suche schreibt nichts.
- Ohne Suchbegriff sieht die Seite aus wie heute; die Belegsuche und alle bisherigen Kürzel bleiben.
- Keine echten Belegdaten in Code, Tests, Doku oder Issues (nur erfundene).

## Test Plan
- UI-Tests in `tests/test_oberflaeche.py` (Playwright, Chromium, erfundene Daten), zuerst rot: je Acceptance Criterion ein Test, AC-8 mit 390×844, AC-6 mit echten Tastendrücken.
- Betragsregel (AC-2) zusätzlich mit Randfällen: `119`, `119,00`, `119.5`, `1.119,00 €` darf nicht auf `119` treffen.
- Danach der Lauf der betroffenen Testdateien (`test_oberflaeche.py`) und eine Durchsicht der Seite im echten Dienst (lokal gestartet, erfundene Daten) als Nutzer.

## Definition of Done
- Alle ACs per UI-Test belegt, Build/Tests grün, die Seite im lokal gestarteten Dienst mit erfundenen Daten durchgespielt.
- Auf dem Server ausgeliefert (Auslieferung von selbst, ADR-0009) und das Ticket #251 mit Beleg geschlossen.
- Doku (Tastenübersicht, README-Hinweis falls nötig) aktualisiert.
