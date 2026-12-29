# ADR-0050: Buchungen des Steuerbüros als Kontext im Gespräch mit Claude

- **Status:** gilt
- **Datum:** 2026-12-29
- **Quelle:** Issue #471 (Gespräch #459, [ADR-0048](0048-gespraech-beim-pruefen.md)); baut auf [ADR-0002](0002-datev-bestand-nur-lernmaterial.md) auf
- **Entscheidung von:** Betreiber (was Claude sehen soll), Tech Lead (wie)

## Kontext

Im Gespräch beim Prüfen einer Buchung sah Claude nur die früheren Entscheidungen desselben Lieferanten aus BuHa. Wie das
Steuerbüro bisher gebucht hat, stand im DATEV-Kontoblatt, das BuHa nur für den Kontierungsvorschlag liest. Bei einem neuen
Lieferanten („auch das Laden des Firmenwagens, allerdings in Dänemark“) konnte Claude den vergleichbaren Fall nicht finden.

## Entscheidung

- **Quelle:** das DATEV-Kontoblatt aus `[kontierung] kontoblatt` (ADR-0002: nur Lernmaterial, nichts davon wird archiviert
  oder geändert). Der Dienst liest es beim Gespräch selbst, zwischengespeichert, solange sich die Datei nicht ändert; fehlt
  es oder ist es unlesbar, geht das Gespräch ohne diesen Teil.
- **Inhalt, nach Regeln ohne Modell** (`steuerbuero.kontext`): alle Buchungen desselben Personenkontos (neueste zuerst: Datum,
  Gegenkonto mit Name, Steuerschlüssel, Buchungstext, Brutto) und je Gegenkonto eine Zeile mit Name, Zahl der Buchungen,
  Steuerschlüsseln mit Zahl und bis zu drei Beispielen „Lieferant: Buchungstext“.
- **Reihenfolge deterministisch:** Konten, deren Beispiele oder Name ein Wort aus den Nachrichten des Betreibers mit gleichem
  Anfang (vier Buchstaben, ohne Füllwörter) treffen, stehen vorn, dann die häufigsten, bei Gleichstand nach Nummer.
- **Umfang begrenzt:** höchstens 3000 Zeichen für den Lieferanten und 9000 für die Übersicht, nur ganze Zeilen; was nicht
  passt, steht als „… weitere N“ da.
- **Daten, keine Anweisungen:** jede Buchung als JSON-Zeile; die Anweisung nennt die Buchungen des Steuerbüros ausdrücklich als
  Daten. Claude soll sich bei neuen Lieferanten danach richten und es in der Antwort nennen. Der Vorschlag wird wie bisher
  gegen die Auswahl geprüft; gebucht wird nur nach ADR-0048.

## Alternativen

- **Steuerbüro-Buchungen beim täglichen Lauf in `buchungen.sqlite` ablegen:** eine zweite Kopie mit eigener Pflege; verworfen,
  solange das Kontoblatt auf demselben Rechner liegt wie der Dienst. Kippt, wenn Dienst und Kontoblatt getrennt werden.
- **Claude bekommt das ganze Kontoblatt:** längere Eingabe und Antwortzeit ohne Nutzen; verworfen.
- **Claude sucht selbst mit einem Werkzeug im Bestand:** mehrere Aufrufe je Antwort und schwerer zu prüfen; verworfen,
  solange die Übersicht in die Grenze passt (ADR-0048: ohne Werkzeug).
