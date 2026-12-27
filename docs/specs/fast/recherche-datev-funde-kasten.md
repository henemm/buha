# Mini-Spec: DATEV-Funde der Belegrecherche im Kasten zeigen und als „liegt bei DATEV“ bestätigen (#198)

Teil von Epic #152. Baut auf #176 (DATEV-Funde in `recherche`, `quelle = datev`, ohne `mail_id`; ADR-0030) und #177 (Kasten mit Postfach-Funden, `docs/specs/fast/recherche-funde-kasten.md`). #179 (Vorschlag ablehnen) berührt denselben Kasten; vor dem Einbau den neuesten Hauptstand holen.

## Ziel

Ein DATEV-Fund der Stufe `sicher` oder `mittel` erscheint im Kasten „Passt einer dieser Belege?“ wie ein Postfach-Fund (Marke „Sicher“, „Sicherheit {n} von 100“, Begründung), mit dem Fundort „Beleg liegt bei DATEV“. „Zuordnen“ ist hier ein Bestätigen: Die Zahlung gilt danach als durch DATEV gedeckt (Eintrag in `datev_deckung` wie bei #156, Regel `manuell`). „Ansehen“ zeigt die Bestandsdatei unverändert. Schwache DATEV-Funde bleiben ein Hinweis wie bisher. Nichts wird von selbst bestätigt.

## Festlegungen

- **Erkennung:** Ein Fund ist ein DATEV-Fund, wenn seine Zeile `quelle = datev` trägt. Er wird nie als Postfach-Fund behandelt: kein Zugriff auf Gmail, `gmail.hole` wird nie mit leerer `mail_id` aufgerufen (auch ein Postfach-Fund ohne `mail_id` führt zu 404, nicht zu Gmail).
- **Anzeige (`_mit_fund`):** Wie beim Postfach-Fund (sicher ganz oben, mittel nach den Regel-Vorschlägen), aber Zeile mit Quelle `datev`; es gibt keine Angaben aus Archiv oder Merkliste, nur Begründung und Fundort. Stufe `schwach` bleibt `hinweis` (mit nächstem Schritt „Beleg liegt bei DATEV“).
- **Veraltet:** Ein DATEV-Fund fehlt im Kasten, sobald seine Datei in `datev_deckung` oder `zuordnung` steht (zusätzlich zu den Regeln aus #177); die Zahlung selbst ist dann nicht mehr offen.
- **Ansehen:** `GET …/fund/{sha256}/datei` liefert für einen DATEV-Fund der neuesten Zeile dieser offenen Zahlung (sicher oder mittel) die Datei aus dem Bestandsordner `[erkennung] bestand` unverändert, nur lesend; Datei nicht mehr im Bestand: 410 `bestand`. Der Pfad kommt nie aus der Anfrage, die Datei wird über die Prüfsumme im Bestand gefunden.
- **Bestätigen:** `POST …/zuordnen` mit der Prüfsumme eines solchen Funds legt in einem Schritt (eigene Schreib-Transaktion, nur Einfügen) einen Eintrag in `datev_deckung` an (Zahlung, Prüfsumme, Betrag, Regel `manuell`). Nichts kommt ins Archiv, in `zuordnung`, `ohne_beleg` oder die Merkliste; der Bestandsordner bleibt unverändert. Ist die Zahlung oder die Datei schon vergeben: 409 `vergeben`; Datei nicht mehr im Bestand: 410 `bestand`; Antwort enthält `datev: true`.
- **Oberfläche:** Fundort „Beleg liegt bei DATEV“ als Titel der Zeile; Bestätigen zeigt die Leiste „Zahlung bei DATEV gedeckt“; Hinweis im Kasten: „Der Beleg bleibt bei DATEV, ins Archiv kommt nichts.“ Fehler `bestand`: „Den Beleg gibt es im DATEV-Bestand nicht mehr.“
- **Keine neue Gestaltung:** dieselbe Zeile wie bei Postfach-Funden (#177); darum keine Vorschau-Variante.
- Keine echten Belegdaten in Code, Tests, Doku oder Issues.

## Acceptance Criteria

- **AC-1:** Given ein sicherer und ein mittlerer DATEV-Fund (`recherche.quelle = datev`, ohne `mail_id`) auf zwei offene Zahlungen / When `GET /api/aufgaben` / Then tragen die Zahlungen eine Zeile mit Quelle `datev`, Stufe, Sicherheit und Begründung (sicher ganz oben, mittel nach den Regel-Vorschlägen), und es wird keine Gmail-Abfrage gestellt.
- **AC-2:** Given ein schwacher DATEV-Fund / When `GET /api/aufgaben` / Then entsteht nur ein `hinweis`, keine Zeile; ein DATEV-Fund, dessen Datei schon in `datev_deckung` oder `zuordnung` steht, fehlt ganz.
- **AC-3:** Given ein DATEV-Fund und ein Bestandsordner mit der Datei / When `GET …/fund/{sha256}/datei` / Then kommt die Datei unverändert; für eine fremde Prüfsumme, einen schwachen Fund oder eine nicht offene Zahlung: 404; fehlt die Datei im Bestand: 410 `bestand`; Gmail wird nie gefragt.
- **AC-4:** Given derselbe Fund / When `POST …/zuordnen` mit seiner Prüfsumme / Then steht genau eine neue Zeile in `datev_deckung` (Regel `manuell`, Betrag der Zahlung), `zuordnung`, Archiv, Index, Merkliste und Bestandsordner sind unverändert, die Zahlung ist nicht mehr offen, die Antwort trägt `datev: true`.
- **AC-5:** Given ein Zuordnen mit fremder Prüfsumme, für einen schwachen Fund, für eine schon gedeckte Datei, für eine Datei, die nicht mehr im Bestand liegt / When `POST …/zuordnen` / Then 404, 404, 409 `vergeben` bzw. 410 `bestand`, und nichts ändert sich.
- **AC-6:** Given ein Postfach-Fund, dessen Zeile keine `mail_id` trägt (und nicht `datev` ist) / When Ansehen oder Zuordnen / Then 404 und `gmail.hole` wird nicht aufgerufen.
- **AC-7:** Given die Web-App (Desktop) mit erfundenen Daten und je einem sicheren, mittleren und schwachen DATEV-Fund / When die Zahlungen gewählt werden / Then zeigt der Kasten „Beleg liegt bei DATEV“ mit Marke, Sicherheit und Begründung bzw. beim schwachen Fund nur den Hinweis ohne „Zuordnen“; „Zuordnen“ beim sicheren Fund lässt die Zahlung verschwinden und die Leiste zeigt „Zahlung bei DATEV gedeckt“.
- **AC-8:** Given die neuen Texte / When der Katalog `texte_de.TEXTE` geprüft wird / Then stehen alle darin, und kein Text enthält ein Git-, Test- oder Werkzeugwort.

## Was darf sich nicht ändern

- DATEV-Bestand ist nur Lernmaterial (ADR-0002): nie ins Archiv, nie in `zuordnung`, der Ordner wird nur gelesen.
- Postfach-Funde, Regel-Vorschläge, Suche, „Beleg nachreichen“, „Kein Beleg nötig“ und `belege recherche` bleiben wie bisher; `[recherche] aktiv = false` bleibt (Einschalten ist #178).
- Die Stufe kommt nur aus der Tabelle; nichts wird vorgewählt, abgelehnt oder von selbst bestätigt.

## Test Plan

Tests mit erfundenen Daten in `tests/test_dienst.py` (AC-1 bis AC-6), `tests/test_texte.py`/Katalogtest (AC-8) und `tests/test_oberflaeche.py` (AC-7), zuerst rot; Durchlauf per lokalem Dienst (CLAUDE.md „Dienst lokal starten“).

## Scope

App-Code: `src/belege/dienst.py` (`_mit_fund`, `_zugeordnete`, `_fund_von`-Aufrufer, Ansehen, Bestätigen, `_hole`-Absicherung), `src/belege/zuordnung.py` (Methode `decke_einzeln`), `src/belege/recherche.py` (Bestandsdatei über Prüfsumme finden), `src/belege/texte_de.py`, `src/belege/web/app.js`. Geschätzt rund 100 Zeilen, fünf Dateien. Keine neuen Abhängigkeiten, Berechtigungen, Tabellen oder Konfigurationsschlüssel.

## Alternative

DATEV-Fund gleich in `zuordnung` bestätigen (ein Weg für alles): verworfen, weil der DATEV-Bestand nie in `zuordnung` gehört (ADR-0002, ADR-0030). Kippen würde das, wenn DATEV-Belege künftig doch archiviert werden sollen.

## Definition of Done

Alle AC erfüllt, alle Tests grün (zuerst rot), Durchlauf in der lokal gestarteten Web-App mit hellen Bildschirmfotos (erfundene Daten, Stand zum Commit), ADR-0030 und README ergänzt, Stand im Issue.
