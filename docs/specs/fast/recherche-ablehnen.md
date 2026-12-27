# Mini-Spec: Belegrecherche: Vorschlag ablehnen und Zählung für die Probezeit

Issue: #179 (Teil von #152, folgt auf #177). Workflow: `recherche-ablehnen-probezeit`, Fast Track. Rahmen: `docs/specs/eingang/beleg-recherche.md` (Folgeschritt 5), ADR-0029.

## Problem und Ziel

Funde der Belegrecherche stehen im Kasten „Passt einer dieser Belege?“, lassen sich aber nur zuordnen oder ignorieren. Danach lässt sich jeder Fund der Stufen „sicher“ und „mittel“ ablehnen; ein abgelehnter Fund kommt nicht wieder, solange sich die Kandidaten der Zahlung nicht ändern. Abgelehnte Funde werden mit ihrer Stufe gezählt, damit Claude am Ende der Probezeit (zwei Wochen ab Einschalten, Beginn vermerkt Claude in Memory) belegen kann, ob „sicher“ hält. Die Probezeit selbst ist kein Code: Funde der Stufe „sicher“ sind schon jetzt nur gekennzeichnete Vorschläge, Selbst-Ablegen ist erst #180.

## Festlegungen (Entscheidung Tech Lead, technisch)

1. **Speicher:** neue Tabelle `ablehnung` in `daten/bewegungen.sqlite`, nur einfügen, nie ändern (`CREATE TABLE IF NOT EXISTS` in `recherche.py`). Felder: `finom_id`, `sha256`, `kandidaten_hash`, `stufe`, `sicherheit`, `zeitpunkt`. Die Tabelle `recherche` bleibt unberührt (ADR-0029); `zuordnung` bleibt die einzige Wahrheit über Paare.
2. **Ablehnen:** `POST /api/zahlungen/{finom_id}/fund/{sha256}/ablehnen` für den sicheren oder mittleren Fund der neuesten Zeile einer offenen Zahlung (`_fund_von`); sonst 404. Stufe, Sicherheit und `kandidaten_hash` stammen aus dieser Zeile, nie aus dem Körper. Zweimal ablehnen ergibt keine zweite Zeile. Abnahme-Instanz (nur lesen): 403, nichts geschrieben. Läuft der tägliche Lauf (Sperre), 409 wie bei den anderen Schreibwegen.
3. **Nicht erneut vorgeschlagen:** `_funde` lässt einen Fund aus, wenn es für dieselbe Zahlung, denselben Beleg und denselben `kandidaten_hash` eine Ablehnung gibt. Fragt die Recherche mit geänderten Kandidaten neu (neue Zeile mit anderem Hash), erscheint der Fund wieder. Der Beleg bleibt Regel-Vorschlag, falls die festen Regeln ihn vorschlagen; es entfällt nur die Kennzeichnung der Recherche (und bei Postfach-Funden die Zeile). Ein abgelehnter schwacher oder „nicht gefunden“-Hinweis entfällt nicht (er ist kein Vorschlag).
4. **Oberfläche:** in jeder Zeile mit Recherche-Fund ein zweiter Knopf „Ablehnen“ neben „Zuordnen“; nach Erfolg verschwindet der Fund (Zeile bzw. Kennzeichnung), sonst steht der Fehlersatz im Kasten. Neue Texte in `texte_de.py`. Kein neues Berechtigungs- oder Konfigurationsfeld.
5. **Zählung:** `belege recherche --ablehnungen [--seit JJJJ-MM-TT]` (nur lesend, unabhängig vom Schalter `aktiv`) gibt je Stufe die Zahl der abgelehnten Funde und die Zahl der Paare (Zahlung, Beleg) aus, die die Recherche in dieser Stufe vorgeschlagen hat; `--seit` filtert nach Zeitpunkt der Recherche-Zeile bzw. der Ablehnung. Die Ausgabe enthält nur Zahlen, keine Namen oder Beträge. Mit leeren Schwellen (alles „schwach“) gibt es keine Stufe „sicher“ oder „mittel“; die Zählung ergibt dann überall 0, ohne Fehler.

## Scope

`src/belege/recherche.py` (Tabelle, `lehne_ab`, `zaehle`, rund 40 Zeilen), `src/belege/dienst.py` (`_funde`, Handler, Route, rund 35 Zeilen), `src/belege/cli.py` (Schalter, rund 15 Zeilen), `src/belege/web/app.js` (Knopf, rund 20 Zeilen), `src/belege/texte_de.py` (2 bis 3 Texte). Tests: `tests/test_recherche.py`, `tests/test_dienst.py`, `tests/test_oberflaeche.py`, `tests/test_cli.py`, alle mit erfundenen Daten. Keine neuen Abhängigkeiten, Berechtigungen oder Einstellungen. Teilüberschneidung mit #176 (`recherche.py`): vor dem Anfassen Hauptstand holen, nur Zusätze am Dateiende.

## Acceptance Criteria

- **AC-1:** Given eine erfundene offene Zahlung („Musterhandel GmbH“, 119,00 EUR) mit einem „sicheren“ Fund (Schwellen in der Testkonfiguration gesetzt) / When die Web-App `…/fund/{sha256}/ablehnen` aufruft / Then antwortet sie 200, in `ablehnung` steht genau eine Zeile mit Zahlung, Beleg, Stufe „sicher“, Sicherheit und dem Hash der Recherche-Zeile, und `recherche` ist unverändert.
- **AC-2:** Given ein abgelehnter Fund / When die Zahlungen geladen werden / Then fehlt die Kennzeichnung der Recherche (bei einem Postfach-Fund die ganze Zeile); fragt die Recherche danach mit anderen Kandidaten (neuer Hash) neu und findet denselben Beleg, erscheint er wieder.
- **AC-3:** Given ein „mittlerer“ Fund / When er abgelehnt wird / Then gilt dasselbe wie in AC-1 und AC-2 mit Stufe „mittel“; ein zweites Ablehnen desselben Funds schreibt keine zweite Zeile (Antwort 200).
- **AC-4:** Given ein schwacher Fund, „nicht gefunden“, ein fremder Beleg, eine nicht offene Zahlung oder die Abnahme-Instanz / When abgelehnt wird / Then 404 bzw. 403 und nichts geschrieben; belegt der tägliche Lauf die Sperre, 409.
- **AC-5:** Given Desktop-Breite und erfundene Funde / When die Zeile eines Funds betrachtet wird / Then steht neben „Zuordnen“ der Knopf „Ablehnen“; ein Klick lässt den Fund verschwinden, die Zahlung und ihre Regel-Vorschläge bleiben, und beim Neuladen kommt er nicht zurück.
- **AC-6:** Given zwei abgelehnte „sichere“ und ein abgelehnter „mittlerer“ Fund sowie fünf „sichere“ Vorschläge insgesamt / When `belege recherche --ablehnungen` läuft / Then nennt die Ausgabe „sicher: 2 von 5 abgelehnt“ und „mittel: 1 von …“; mit `--seit` zählt nur ab dem Datum; ohne Datenbank, Tabelle oder Funde steht überall 0 und der Befehl endet mit Erfolg.
- **AC-7:** Given leere Schwellen / When Funde abgelehnt oder gezählt werden / Then entsteht keine Ablehnung (kein Fund hat Stufe „sicher“ oder „mittel“) und die Zählung zeigt 0, ohne Fehler.
- **AC-8 (nachgelagert):** Nach Einschalten und Beginn der Probezeit zählt Claude zwei Wochen später mit `--ablehnungen --seit <Beginn>` auf dem Server und bewertet das Ergebnis; der Beginn steht in Memory.

## Test Plan

Zuerst rot (TDD), alle Daten erfunden, `claude -p` ist die Attrappe: Unit-Tests für Tabelle, `lehne_ab`, `zaehle` (AC-1, AC-3, AC-6, AC-7) in `tests/test_recherche.py`; Dienst-Tests für Route und `_funde` (AC-1 bis AC-4) in `tests/test_dienst.py`; ein Playwright-Test (Chromium und WebKit) für den Knopf (AC-5) in `tests/test_oberflaeche.py`; CLI-Test in `tests/test_cli.py`. Danach die App im Simulator-Ersatz, also im echten Browser mit erfundenen Daten, als Nutzer durchspielen.

## Definition of Done

Build und Tests grün, Ablehnen im Browser belegt, Doku (`docs/specs/eingang/beleg-recherche.md` Folgeschritt 5, README Befehle) nachgezogen, Hauptstand eingespielt, Dienste auf dem Server neu gestartet; Probezeit-Beginn wird erst beim Einschalten (nach #197) in Memory vermerkt, #179 bleibt bis AC-8 offen oder AC-8 wandert in ein eigenes Issue.
