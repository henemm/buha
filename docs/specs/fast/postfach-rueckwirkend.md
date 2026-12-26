# Mini-Spec: Postfach rückwirkend lesen (#153)

## Ausgangslage
Zahlungen zählen ab `[zuordnung] ab`, der tägliche Lauf sucht nur seit dem letzten Lauf. `belege gmail --seit` kann
zwar weiter zurück, kennt aber das Startdatum nicht und verliert am Rand Mails: Gmail versteht das Datum bei `after:`
als Mitternacht in US-Pazifikzeit.

## Lösung
`belege gmail --rueckwirkend`: derselbe Weg wie der tägliche Lauf, Suchbeginn ein Tag vor `[zuordnung] ab`.
Kein zweiter Erkennungs- oder Archivweg.

## Acceptance Criteria
- **AC-1:** Given `[zuordnung] ab` ist gesetzt / When `belege gmail --rueckwirkend` läuft / Then sucht Gmail ab dem Vortag dieses Datums, unabhängig vom Stand des letzten Laufs.
- **AC-2:** Given ein Anhang ist archiviert, weggelassen oder offen / When der Nachlauf (auch wiederholt) läuft / Then entsteht kein zweiter Archiv-, Index- oder Merklisten-Eintrag und die Entscheidung bleibt.
- **AC-3:** Given `[zuordnung] ab` fehlt oder `--seit` wird zusätzlich angegeben / When der Nachlauf startet / Then bricht er mit verständlicher Meldung ab, ohne Gmail oder Archiv anzufassen.
- **AC-4:** Given der tägliche Lauf ohne die neue Angabe / When er läuft / Then sucht er wie bisher seit dem letzten Lauf mit Überlappung; der Nachlauf verschiebt den Stand nur vorwärts auf seinen Beginn.
- **AC-6:** Given erfundene Mails mit erkennbarem Beleg und mit unklarem Anhang / When der Nachlauf läuft / Then liegt der Beleg im Archiv und der unklare Anhang unter den offenen Anhängen.
- **AC-5:** (nachgelagert) Given der ausgelieferte Stand auf dem Server / When der Nachlauf einmal ausgeführt wird / Then endet er erfolgreich; Ergebnis steht qualitativ (ohne Zahlen) als Kommentar an #153.

## Was darf sich nicht ändern
- Nichts im Archiv wird geändert oder gelöscht; Gmail wird nur gelesen.
- `scripts/taeglicher-lauf.sh` bleibt unverändert.

## Nicht dabei
- Mails ohne Anhang (#154), ältere Mails als der Vortag des Startdatums. Der Vortag ist nur ein Suchpuffer wegen der Zeitzone; Mails von diesem Tag werden mit übernommen.

## Test Plan
- Tests mit erfundenen Mails in `tests/test_cli.py` :
- AC-1: Suchbeginn ist der Vortag, auch wenn der letzte Lauf jünger ist.
- AC-2: zweimal laufen, mit weggelassenem und offenem Anhang, nichts verdoppelt.
- AC-3: ohne Startdatum und zusammen mit `--seit` Abbruch ohne Zugriff.
- AC-4: Lauf ohne Schalter sucht wie bisher; nach dem Nachlauf steht der Stand auf dessen Beginn, nie früher.
- AC-6: erkannter Beleg im Archiv, unklarer Anhang in der Merkliste.

## Scope
`src/belege/cli.py` (Schalter), Tests, `README.md` und `docs/einrichtung.md` (ein Absatz).

## Definition of Done
Tests zuerst rot, dann grün; ausgeliefert; Nachlauf auf dem Server einmal erfolgreich; Kommentar an #153.
