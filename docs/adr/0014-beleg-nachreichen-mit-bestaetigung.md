# ADR-0014: Fehlenden Beleg in BuHa nachreichen, erst nach Bestätigung ablegen

- **Status:** gilt
- **Datum:** 2026-12-23
- **Quelle:** Issue #85
- **Entscheidung von:** Betreiber. Nur der Betreiber hebt diese ADR auf.

## Kontext

Zu einer Zahlung ohne Beleg ließ sich der Beleg nur über das Belegpostfach nachreichen. Für das direkte Hochladen in BuHa gab es zwei Entwürfe: ein Feld mit Bestätigung oder ein Knopf, der die Datei sofort ablegt.

## Entscheidung

Bei einer Zahlung ohne Beleg gibt es den Kasten „Beleg nachreichen“ (Entwurf A): Datei hineinziehen oder auswählen, die gewählte Datei wird mit Name und Größe gezeigt, erst „Beleg ablegen“ legt sie unverändert ins Archiv und ordnet sie der Zahlung zu.

## Wortlaut des Betreibers

Auswahl am 23.12.2026: „Entwurf A (Recommended)“.

## Folgen

Eine falsch gewählte Datei lässt sich vor dem Ablegen noch tauschen; danach bleibt sie im Archiv (ADR-0008). Verworfen: Alternative B, ein Knopf, der sofort ablegt.

## Ergänzung: Beleg ohne Zahlung an BuHa geben (#252, #253, 27.12.2026)

Dieselbe Regel „erst die Bestätigung schreibt“ gilt auch, wenn eine Datei ohne gewählte Zahlung an BuHa gegeben wird:

- BuHa prüft die Datei zuerst (`POST /api/beleg/pruefen`, #252) und schreibt dabei nichts: schon da, kein Beleg, passt eindeutig zu einer offenen Zahlung oder ohne Zahlung.
- Erst die Bestätigung im Blatt (`POST /api/beleg/ablegen`, #253) schreibt. Der Server urteilt dabei in der Sperre des Laufs neu, mit allen Archivbelegen als Mitbewerbern. Weicht das neue Urteil von der Bestätigung ab, wird nichts geschrieben und das neue Urteil zurückgegeben.
- Bestätigt „zahlung“: unverändert ins Archiv (Quelle `hochgeladen`) und der Zahlung zugeordnet, wie beim Nachreichen.
- Bestätigt „ohne Zahlung“: kein Archiv, sondern ein offener Anhang der Merkliste; die Datei liegt bis zur Entscheidung als Kopie im Datenordner und wird nach dem Archivieren dort gelöscht. Das Modell lässt eine bewusst gegebene Datei nie automatisch weg.
