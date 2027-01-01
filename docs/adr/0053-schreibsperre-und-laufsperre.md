# ADR-0053: Ein Lauf sperrt BuHa nur noch, solange er schreibt

- **Status:** gilt
- **Datum:** 2027-01-01
- **Quelle:** Issues #501 und #503; ergänzt [ADR-0041](0041-stimmt-nicht-nur-ergaenzend.md) (dort „Laufsperre“: gemeint ist jetzt die Schreibsperre)
- **Entscheidung von:** Tech Lead nach dem Ziel des Betreibers (Postfächer und Bank öfter abrufen, ohne BuHa zu sperren)

## Kontext

Eine einzige Sperre (`daten/lauf.lock`) hielt der tägliche Lauf von Anfang bis Ende. In dieser Zeit lehnte BuHa jede Änderung
ab. Für einen häufigen Abruf ist das untragbar: Der Lauf verbringt fast die ganze Zeit mit Lesen (Postfach, Archiv,
DATEV-Bestand, Claude), nicht mit Schreiben.

## Entscheidung

- **Zwei Sperren.** `daten/lauf.lock`: nie zwei Läufe zugleich, BuHa beachtet sie nicht mehr (Ausnahme: Verbinden mit Finom,
  weil der Lauf denselben Zugang erneuert). `daten/schreiben.lock`: um jedes Schreiben, von BuHa und Lauf. Reihenfolge immer
  `lauf.lock`, `schreiben.lock`, Datenbank-Transaktion; im selben Thread verschachtelbar.
- **Warten statt ablehnen.** BuHa wartet bis zu 15 Sekunden auf die Schreibsperre und meldet erst dann „Gerade arbeitet ein
  anderer Vorgang“. Der Lauf wartet bis zu 5 Minuten.
- **Merkliste:** Der Lauf rechnet auf einem Schnappschuss und führt seine Änderungen je Eintrag in den frischen Stand
  zusammen. Haben beide denselben Eintrag geändert, gilt BuHa, denn dort hat ein Mensch entschieden.
- **Archiv:** Unmittelbar vor jedem Ablegen prüft der Lauf in der Schreibsperre, ob BuHa den Anhang inzwischen weggelassen hat.
  Das Archiv ist unveränderbar, ein Ablegen ließe sich nicht zurücknehmen. Die Datei hinter einem Rechnungslink und
  ihre Mail legt er in derselben Sperre ab; hat BuHa über die Mail inzwischen entschieden, bleibt auch die Datei weg.
- **Datenbank:** Auch jedes kurze Schreiben des Laufs in die Datenbanken steht in der Schreibsperre; sonst bräche er ab, wenn
  BuHa länger in einer Transaktion ist.
- **Zuordnung:** Archiv und DATEV-Bestand liest der Lauf ohne Sperre; Paare, Ablehnungen und Marken liest er in der
  Schreibsperre frisch, rechnet und speichert dort. Selbst-Ablegen holt die Datei ohne
  Sperre und prüft den Fund in der Schreibsperre neu.

## Verworfen

- **Merkliste in eine Datenbank umziehen:** größerer Umbau ohne zusätzlichen Nutzen; Archiv und Zuordnung brauchten die
  gemeinsame Sperre trotzdem.
- **Nur warten, eine Sperre:** Der Lauf dauert weit länger, als jemand vor einem Knopf wartet.
- **Bei gleichzeitiger Änderung gilt der Lauf:** Eine Entscheidung des Menschen ginge still verloren.
