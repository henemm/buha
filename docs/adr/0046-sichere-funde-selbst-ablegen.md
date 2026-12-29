# ADR-0046: Sichere Funde der Belegrecherche selbst ablegen und zuordnen

- **Status:** gilt
- **Datum:** 2026-12-29
- **Quelle:** Issue #180 (Epic #152); baut auf [ADR-0029](0029-belegrecherche-durch-claude.md) auf, berührt ADR-0008, ADR-0016, ADR-0041, ADR-0045
- **Entscheidung von:** Betreiber (29.12.2026: nicht auf ein Datum warten, Auswertung jetzt, sonst Schwelle aus der Messung am Bestand), Umsetzung Tech Lead

## Kontext

Die Recherche (ADR-0029) speichert je offener Ausgabe nur einen Vorschlag; sichere Funde ordnet der Betreiber in BuHa mit „Zuordnen“ zu (#177). Die Probezeit (#179) brachte zu wenige sichere Vorschläge für ein Urteil, und Paare aus dem Postfach sind im Bestand weiter zu wenige für die eigentlich geplante Nachmessung (ADR-0029, Nachtrag #197). Die Messungen vom 28. und 29.12.2026 am Bestand ergaben übereinstimmend dieselbe Schwelle „sicher“ am unteren Rand (Boden 60) ohne falschen Fund und ohne Fehlgriff der Gegenprobe; alle richtigen Postfach-Funde blieben ohne Fehlgriff. Zahlen bleiben auf dem Server (ADR-0016).

## Entscheidung

- **Schalter:** `[recherche] selbst_ablegen` (Vorgabe `false`), wirkt nur mit `aktiv` und gesetzter `schwelle_sicher`. `belege recherche` legt nach der Recherche selbst ab und meldet „Selbst abgelegt: X abgelegt, Y gedeckt (DATEV), Z Fehler“, nur Zahlen.
- **Was abgelegt wird:** je offener Ausgabe nur die neueste Zeile der Tabelle `recherche`, Stufe „sicher“ nach der aktuellen Schwelle und Sicherheit mindestens `BODEN_SICHER`, mit Betragstreffer (exakt oder umgerechnet) und ohne nahen zweiten Kandidaten.
- **Postfach und Merkliste:** Die Datei wird neu geholt; stimmt ihre Prüfsumme nicht mit dem Fund überein, bleibt alles offen. Ablegen ins Archiv und Zuordnung mit Regel `recherche` laufen in einer Schreib-Transaktion (`Speicher.nachreichen`): scheitert das Ablegen, wird die Zuordnung zurückgerollt. Ein Merklisten-Fund wird wie beim Archivieren aus der Merkliste gestrichen.
- **DATEV-Fund:** wird nur gedeckt (`datev_deckung`, Regel `recherche`), nie archiviert (DATEV-Bestand ist kein Archivgut).
- **Nicht angefasst:** abgelehnte Funde (#179), als falsche Zahlung gelöste Paare und als „kein Beleg“ markierte Dateien (ADR-0041), weggelassene Anhänge, Zahlungen „Kein Beleg nötig“, Zahlungen mit nur Eigenbeleg (ADR-0045, bleibt dem Betreiber), Funde im Mailtext (Link-Fall, ADR-0022).
- **Messung nicht zirkulär:** Regel `recherche` zählt nicht als bestätigtes Paar (`zuordnung.BESTAETIGT`), und die DATEV-Paare der Messung schließen Deckungen mit Regel `recherche` aus.
- **Fehler:** je Fund gezählt und nur mit der Art protokolliert; die Zahlung bleibt offen, der Lauf geht weiter.

## Alternative

Weiter nur Vorschläge mit Knopf „Zuordnen“ (ADR-0029, #177): kein Risiko eines falschen Archiveintrags, aber jeder sichere Fund kostet einen Klick. Warten auf genug Postfach-Paare für eine eigene Nachmessung: verworfen durch die Vorgabe des Betreibers vom 29.12.2026; kippen würde die Entscheidung, wenn ein selbst abgelegter Fund sich als falsch erweist, dann Schalter aus und Nachmessung. Ein falscher Archiveintrag bleibt im Archiv (ADR-0008); die Zuordnung lässt sich mit „Stimmt nicht“ lösen (ADR-0041).

## Folgen

Sichere Funde sind am Morgen nach dem täglichen Lauf zugeordnet und erscheinen in BuHa als erledigte Zahlungen. Die Schwelle „mittel“ aus der Messung vom 29.12.2026 wird nicht gesetzt (eigener Schritt).
