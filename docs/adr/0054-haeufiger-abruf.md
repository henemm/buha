# ADR-0054: Bank und Postfächer alle 10 Minuten abrufen; Aufwendiges bleibt täglich

- **Status:** gilt
- **Datum:** 2027-01-01
- **Quelle:** Issues #501, #504 und #508; baut auf [ADR-0053](0053-schreibsperre-und-laufsperre.md) auf
- **Entscheidung von:** Betreiber (Takt, Bank gehört dazu, Belegsuche bleibt täglich); Tech Lead (Umsetzung)

## Kontext

Eine neue Rechnung oder Zahlung stand erst nach dem täglichen Lauf in BuHa. Seit ADR-0053 stört ein Lauf BuHa nicht mehr,
deshalb kann der Abruf öfter kommen. Fast immer ist dabei nichts neu.

## Entscheidung

- **`belege abruf`** holt Bank, Firmenpostfach und Gmail und ordnet zu und kontiert, wenn ein Beleg oder eine Zahlung neu
  ist oder sich geändert hat. `scripts/haeufiger-lauf.sh` ruft ihn alle 10 Minuten auf.
- **Nichts Neues heißt fertig.** Der Abruf listet nur die Kennungen der Mails im Suchfenster und vergleicht sie mit den zuletzt
  vollständig verarbeiteten (`abruf` in `zustand.json`). Ist eine neu, verarbeitet er das ganze Fenster wie der tägliche Lauf,
  denn Bestätigungen werden erst mit ihrer Rechnung beurteilt. Gemerkt wird nur nach Erfolg.
- **Claude nur für neue unklare Anhänge** (#508): Kommt einer dazu, läuft danach `belege relevanz` genau dafür, sonst wird
  Claude nicht gefragt. Ein Fehler lässt den Abruf nicht scheitern und wird nicht im nächsten Takt wiederholt; das holt der
  tägliche Lauf nach. Nach Ablauf der Zeit (9 Minuten abzüglich Reserve und Zeitgrenze je Aufruf) beginnt kein Aufruf mehr.
- **Täglich bleiben** Nachsuche,
  Recherche, Link-Nachladen, PDF-Fassungen und Archivprüfung bleiben täglich.
- **Nie zwei Läufe zugleich.** Ist `daten/lauf.lock` belegt, endet der häufige Abruf still. Der tägliche Lauf wartet bis zu
  10 Minuten; der Abruf darf höchstens 9 dauern.
- **Fehler** einer Quelle halten die anderen nicht auf und lösen keinen Alarm je Takt aus. Ein eigener Stempel
  (`~/backups/belege-abruf.success`) zeigt den letzten ganz gelungenen Abruf; das Server-Monitoring meldet erst nach mehreren
  Stunden. Erfolgsstempel und Überwachung des täglichen Laufs bleiben unverändert.
- **Finom meldet zu viele Anfragen (429):** Der häufige Takt lässt die Bank eine Stunde in Ruhe, das zählt nicht als Fehler,
  erneuert aber auch den Stempel nicht, damit eine dauerhafte Ablehnung auffällt.
  Der tägliche Lauf fragt trotzdem.

## Verworfen

- **Den täglichen Lauf öfter starten:** fragt Claude und durchsucht das Postfach jedes Mal, obwohl nichts neu ist.
- **Nur die neuen Mails verarbeiten:** Eine Bestätigung ließe sich dann nicht mehr an der Rechnung daneben erkennen.
- **Benachrichtigung durch Gmail und IMAP (Push, IDLE):** braucht einen Dauerdienst und einen öffentlichen Empfänger; zehn
  Minuten reichen.
