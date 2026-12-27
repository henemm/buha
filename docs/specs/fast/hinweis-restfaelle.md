# Mini-Spec: Restfälle beim Hinweis, Verlauf stimmt mit dem Ergebnis überein (#216)

Folge der unabhängigen Prüfung von #207; betrifft Hinweise zu Zahlungen (#205) und zu offenen Anhängen (#207).

## Ziel

Der Verlauf eines Hinweises stimmt mit dem überein, was wirklich passiert ist. Unbrauchbare Zeichen im Text werden sauber abgelehnt statt mit Serverfehler.

## Scope

App-Code geschätzt 45 Zeilen in 2 Dateien: `src/belege/dienst.py`, `src/belege/zahlungshinweis.py`. Tests: `tests/test_dienst.py`, `tests/test_zahlungshinweis.py`. Nicht dabei: Oberfläche; gesperrte Bankdatenbank bei `zuordnen`, `kein-beleg`, `quelle` (diese Aktionen schreiben selbst in die Bankdatenbank und scheitern dann schon bei der Ausführung; die Sperre müsste genau zwischen Ausführen und Speichern neu entstehen).

## Festlegungen

- **Eine Entscheidung zur Zeit:** Ein `asyncio.Lock` je Dienst umfasst in `_vorschlag_entscheiden` das Prüfen (jüngster Eintrag), Ausführen und Speichern, und in `_hinweis_speichern` das Speichern. So kann weder die Gegenentscheidung noch ein neuer Hinweis zwischen Ausführen und Speichern geraten. Ein Lock für alle Schlüssel genügt (ein Betreiber, seltene Klicks).
- **Text:** Text, der sich nicht als UTF-8 speichern lässt (einzelne Ersatzzeichen wie `\ud800`), ist ungültig: `_hinweistext` ergibt 400 `text`, `_grund` beim freien Grund („anderer“) ergibt 400 `grund` (heute dort irreführend `ohne-namen`).
- **Gesperrte Bankdatenbank bei `archivieren` und `weglassen`:** Diese Aktionen schreiben nicht in die Bankdatenbank. Die Schreibsperre (`BEGIN IMMEDIATE`) wird deshalb vor der Aktion genommen, der jüngste Eintrag in ihr geprüft und die Entscheidung in derselben Transaktion gespeichert (Kontextmanager in `zahlungshinweis.py`, `entscheide` nutzt ihn). Scheitert die Aktion, wird nichts gespeichert. Die anderen Aktionen halten diese Sperre nicht, weil sie selbst schreiben.
- Keine echten Belegdaten; nur erfundene.

## Acceptance Criteria

- **AC-1:** Given ein offener Vorschlag und ein laufendes Übernehmen / When gleichzeitig Verwerfen desselben Vorschlags kommt / Then Übernehmen 200, Verwerfen 409 `nicht-offen` (oder 404, wenn die Zahlung dann nicht mehr offen ist), im Verlauf steht genau eine Entscheidung `uebernommen`; gilt für Zahlungen und offene Anhänge.
- **AC-2:** Given ein laufendes Übernehmen / When gleichzeitig ein neuer Hinweis zum selben Schlüssel kommt / Then endet das Übernehmen mit 200, und der neue Hinweis steht im Verlauf nach der Entscheidung.
- **AC-3:** Given der Text `"Foto \ud800"` / When er als Hinweis zu einer Zahlung oder einem Anhang gesendet wird / Then 400 `text`, nichts gespeichert; als freier Grund bei „Kein Beleg nötig“ / Then 400 `grund`, nichts gespeichert.
- **AC-4:** Given ein offener Vorschlag `archivieren` oder `weglassen` und eine länger als die Wartezeit gesperrte Bankdatenbank / When Übernehmen / Then 409 `lauf`, nichts ausgeführt, der Vorschlag bleibt offen; nach Ende der Sperre führt ein neues Übernehmen aus und speichert.
- **AC-5:** Given ein Übernehmen von `archivieren` oder `weglassen`, dessen Aktion scheitert / When der Fehler gemeldet wird / Then wie heute, keine Entscheidung im Verlauf, die Sperre ist wieder frei.

## Was darf sich nicht ändern

- Antworten und Verhalten der Wege ohne gleichzeitige Zugriffe, die Knöpfe, das Archiv. Nichts wird ohne Bestätigung ausgeführt.

## Test Plan

`tests/test_dienst.py` AC-1 bis AC-5 (Ausführen künstlich aufhalten, roher Körper mit `\ud800`, zweite Verbindung sperrt die Datenbank). Zuerst rot, dann grün; danach Lauf von test_dienst und test_zahlungshinweis.

## Definition of Done

Alle AC belegt, betroffene Tests grün, gleichzeitiger Ablauf im lokal gestarteten Dienst mit erfundenen Daten durchgespielt; ausgeliefert und auf dem Server aktiv.

## Klarstellungen

- Während `archivieren` oder `weglassen` läuft, ist die Bankdatenbank für andere Schreiber gesperrt. Dauert die Aktion länger als die Wartezeit (5 s), bekommt ein gleichzeitiger anderer Schreibzugriff 409 `lauf` und kann wiederholt werden. Das ist hingenommen: ein Betreiber, seltene Klicks, nichts geht verloren.
