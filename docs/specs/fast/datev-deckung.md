# Mini-Spec: Zahlungen mit Beleg im DATEV-Bestand als gedeckt zählen (#156)

## Ausgangslage
Belege, die schon im DATEV-Bestand liegen, werden bewusst nicht archiviert (DATEV-Bestand ist nur Lernmaterial). Die zugehörige
Zahlung steht trotzdem als „ohne Beleg“ in der Aufgabenliste und in der Übergabe-Zählung.

## Lösung
`belege zuordnen` liest zusätzlich die Dateien im Bestandsordner (`[erkennung] bestand`) mit demselben Auslesen wie Archiv-Belege
und ordnet sie nach denselben Regeln 1:1 den danach noch offenen Zahlungen zu. Treffer stehen in einer eigenen Tabelle
`datev_deckung` (nicht in `zuordnung`, die für Beträge, Teilzahlungen und Buchungen gilt). Offene Zahlungen schließen diese
Tabelle aus. Die Aufgabenliste zeigt die Deckung als eigene Zeile „n weitere liegen bei DATEV“. Nichts kommt ins Archiv.

## Acceptance Criteria
- **AC-1:** Given eine Zahlung ohne Archiv-Beleg und eine Bestandsdatei mit passendem Betrag, Datum und Gegenpartei / When `belege zuordnen` läuft / Then steht die Zahlung in `datev_deckung` und nicht mehr unter den offenen Zahlungen.
- **AC-2:** Given eine Zahlung hat einen Archiv-Beleg oder die Bestandsdatei passt nicht eindeutig / When `belege zuordnen` läuft / Then bleibt die Archiv-Zuordnung unverändert bzw. die Zahlung offen; es gibt keine Mehrfachzuordnung einer Bestandsdatei.
- **AC-3:** Given Zahlungen sind durch den Bestand gedeckt / When die Aufgabenliste (`/api/aufgaben`) und die Web-App geladen werden / Then zeigt sie die Zeile „n weitere liegen bei DATEV“ statt Zahlungen „ohne Beleg“; ohne Deckung erscheint die Zeile nicht und die Antwort bleibt wie bisher.
- **AC-4:** Given gedeckte Zahlungen / When die Übergabe ans Steuerbüro die offenen Zahlungen zählt / Then zählen gedeckte Zahlungen nicht als offen.
- **AC-5:** Given der Bestandsordner ist nicht gesetzt / When `belege zuordnen` läuft / Then verhält sich alles wie bisher, ohne Fehler.
- **AC-6:** Given ein Lauf mit Bestand / When er endet / Then ist im Archiv, im Index und im Bestandsordner nichts geändert, und ein zweiter Lauf erzeugt keine doppelten Einträge.
- **AC-7:** Given der Durchlauf mit erfundenen Daten in der lokal gestarteten Web-App / When die Aufgabenliste geöffnet wird / Then ist die DATEV-Zeile sichtbar (Beleg per Bildschirmfoto mit erfundenen Daten).

## Klarstellungen
- Ist `[erkennung] bestand` gesetzt, der Ordner aber nicht lesbar oder fehlend, endet `belege zuordnen` mit Exit 1 und speichert nichts (wie `belege lesen`); die Meldung nennt nur die Fehlerart, keinen Pfad (Entscheidung Tech Lead, Adversary F001).

## Was darf sich nicht ändern
- Archiv, Index und Bestandsordner werden nur gelesen; keine echten Daten in Code, Tests oder Issues.
- `zuordnung`-Tabelle und deren Auswertungen (Beträge, Teilzahlungen, Buchungen) bleiben unverändert.

## Nicht dabei
- Sammel- und Teilzahlungen gegen den Bestand; Buchungsvorschläge aus Bestandsdateien.

## Test Plan
Tests mit erfundenen Daten in `tests/test_zuordnung.py`, `tests/test_cli.py`, `tests/test_dienst.py`, `tests/test_uebergaben.py`
je AC-1 bis AC-6, zuerst rot; AC-7 per lokalem Dienst (CLAUDE.md „Dienst lokal starten“).

## Scope
`src/belege/zuordnung.py`, `cli.py`, `dienst.py`, `uebergaben.py`, `web/app.js`, `texte_de.py`, Tests, ein Absatz in `README.md`.

## Definition of Done
Tests zuerst rot, dann grün; Durchlauf in der Web-App belegt; ausgeliefert; Kommentar an #156 und Meldung an den Leitstand.
