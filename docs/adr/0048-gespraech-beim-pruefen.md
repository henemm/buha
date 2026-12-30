# ADR-0048: Gespräch mit Claude beim Prüfen einer Buchung, Buchen nur über den gespeicherten Vorschlag

- **Status:** gilt
- **Datum:** 2026-12-29
- **Quelle:** Issue #459 (Epic #367), Oberfläche #460; Entwurf A Runde 2, Entscheidung Leitstand und PO 29.12.2026
- **Entscheidung von:** PO (Buchen auf „ja“), Tech Lead (Speicherung, Prüfung)

## Kontext

In der Prüfansicht einer unsicheren Buchung soll der Betreiber mit Claude über Lieferant, Konto und Steuer sprechen können und
auf ein „ja“ hin buchen lassen. Eine Buchung ist Geld: Werte aus freiem Text oder aus einer ungeprüften Antwort des Modells
dürfen nie ins Buchungsprotokoll.

## Entscheidung

- **Buchen nur über den gespeicherten Vorschlag:** Gebucht wird ausschließlich der zuletzt gespeicherte Vorschlag von Claude,
  über `Speicher.entscheide` wie bei „Stimmt so“ (Regel entsteht, wenn er vom Vorschlag des Laufs abweicht). Claude liefert
  Nummern und Schlüssel; der Dienst prüft sie gegen `auswahl()`, ein Wert außerhalb wird nicht gespeichert.
- **Regel vor Modell:** Ein kurzes, eindeutiges Ja als ganze Nachricht (feste Liste: „ja“, „ja bitte“, „so buchen“, „passt,
  buchen“ …) und der Knopf „So buchen“ buchen ohne Claude. Alles andere geht an Claude, das mit einer Antwort (höchstens ein
  Vorschlag) oder mit der Absicht „buchen“ antwortet; ein Ja mit Änderung ist kein Buchen. Ohne Vorschlag wird nie gebucht.
- **Einwand schlägt Claude (Gegenprüfung):** Die Absicht „buchen“ von Claude bucht nur, wenn die Nachricht des Betreibers keinen
  Einwand enthält (Fragezeichen, Zahl oder Wort wie „nein“, „nicht“, „aber“, „statt“, feste Liste `_EINWAND`); sonst steht ein
  Eintrag `fehler` „einwand“ im Verlauf. Ein Vorschlag gilt nicht mehr, sobald der Betreiber danach etwas anderes als ein
  kurzes Ja geschrieben hat, auch wenn Claude darauf nicht antworten konnte.
- **Verlauf gespeichert, nur einfügen:** Tabelle `gespraech` in `buchungen.sqlite` (sha256, rolle, text, vorschlag, zeitpunkt,
  modell). Nach dem Buchen ein Eintrag `gebucht` mit den gebuchten Werten und dem Satz „Gebucht: …“. Fehler von Claude stehen
  nur als Art im Verlauf. Der Verlauf ist Arbeitsprotokoll, kein Beleg; er geht nicht ins Quartalspaket.
- **Mehrere Steuersätze (geändert 30.12.2026, #479; vorher: kein Vorschlag):** Claude schlägt Teile je Steuersatz mit Betrag
  vor, auch wenn das Programm nur einen Satz erkannt hat. Es gelten die Regeln der Steuer-Aufteilung von Hand (jeder Satz
  höchstens einmal, Summe gleich Belegbetrag), die Steuer rechnet BuHa. Gebucht wird über denselben Speicherweg wie von Hand;
  aus einer solchen Aufteilung eines Belegs mit einem erkannten Satz entsteht keine Regel (#480).
- **Offene Steuer-Aufteilung (#483):** Die Aufteilung von Hand gibt es nur in der Ansicht. Jeder Schritt im Gespräch sagt
  deshalb, ob sie offen ist (`aufteilung`); dann bucht der Dienst nur einen Vorschlag mit mindestens zwei Teilen. Ohne die
  Angabe (alte, noch offene Seite) bucht er nichts und nennt den Grund. Ein Vorschlag mit einem Satz hebt eine Aufteilung von
  Hand nicht auf. Verworfen: die offene Aufteilung im Dienst speichern (zweiter Zustand, der veralten kann).
- **Von Hand Geändertes (#485):** Das Gespräch bucht nur, wenn „Stimmt so“ genau dasselbe buchen würde. Jeder Schritt schickt
  deshalb mit, was „Stimmt so“ buchen würde (`ansicht`); weicht es vom gespeicherten Vorschlag ab (anderes Feld, geänderte
  Teile, offene Konto-Aufteilung, eigener Hinweis), bucht weder „So buchen“ noch ein Ja, und die Karte nennt den Grund. Gebucht
  wird weiter der gespeicherte Vorschlag, nie `ansicht`. Solange Claude antwortet, sind die Felder dieses Belegs gesperrt, weil
  der Dienst nur den Stand beim Absenden kennt. Eine ausgefüllte Konto-Aufteilung und von Hand geänderte Teile überstehen auch
  einen neuen Vorschlag mit einem Satz, ein eigener Hinweis einen mit Teilen, und was vor dem Laden des Verlaufs eingegeben
  wurde, bleibt stehen; sonst trägt ein neuer Vorschlag wie bisher seine Werte sichtbar in die Felder ein.
  Verworfen: nur ein Merker „geändert“ aus der Seite (der Dienst könnte ihn nicht prüfen) und die geänderten Werte auf ein Ja
  buchen (ein Ja gilt dem Vorschlag von Claude, nicht der Ansicht).
- **Je Beleg (#486):** Eine laufende Frage gehört zu ihrem Beleg. Weiterblättern bleibt möglich, auch eine Frage zum nächsten
  Beleg; Wartehinweis, Antwort und Fehler erscheinen nur beim gefragten. Wird er währenddessen gebucht, verlässt er die Liste,
  und die übliche Meldung „Gebucht: …“ nennt ihn; die Felder des gezeigten Belegs bleiben unberührt.
- **Nur Namen (#479):** Antworten nennen Lieferant, Konto und Steuer so, wie sie in der Ansicht stehen. Nennt Claude trotzdem
  eine Nummer aus der Auswahl oder einen Steuer-Schlüssel, ersetzt BuHa sie nach fester Regel durch den Namen.
- **Aufruf:** synchron im Thread über `hinweis_claude.frage` (`claude -p` ohne Werkzeug, Schalter `[hinweis] claude`); ist er
  aus, antwortet der Dienst 503 und speichert nichts, außer ein kurzes Ja auf einen schon gespeicherten Vorschlag.

## Alternativen

- **Claude bucht selbst über den Konnektor** (wie `buchung` in `konnektor.py`): verworfen, das Gespräch findet in BuHa statt,
  und ein zweiter Weg zum Buchen wäre schwerer zu prüfen. Kippt, wenn das Gespräch künftig in claude.ai statt in BuHa läuft.
- **Nur Vorschläge, Buchen immer mit „Stimmt so“:** sicherer, aber der PO hat sich am 29.12.2026 für „ja“ im Gespräch
  entschieden.
