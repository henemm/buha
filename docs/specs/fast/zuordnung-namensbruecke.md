# Mini-Spec: Zahlungen mit abweichendem Namen eindeutig zuordnen (#168)

## Ausgangslage
Die 1:1-Regel verlangt ein Namenswort der Gegenpartei im Aussteller oder die Rechnungsnummer im Zweck. Steht auf dem Konto ein
Zahlungsdienst, eine Vertriebsgesellschaft oder ein Abo-Name, auf der Rechnung aber der Hersteller oder eine Schwestergesellschaft
(erfunden: Konto „Bahn Vertrieb GmbH“, Rechnung „Bahn Fernverkehr AG“), bleibt die Zahlung offen, obwohl der Beleg vorliegt.
Die Namensbrücke (#72) lernt im Betrieb nur aus Paaren mit Rechnungsnummer und nachgereichten Belegen.

## Messung (26.12.2026, Server-Prüfordner `~/messungen/168`, Zahlen nur dort)
Maßstab `werkzeuge/zuordnung_messen.py` (Kontoblatt, Finom-Export, DATEV-Bestand), Regel-Spalte = heutige Regeln als Nulllinie.
- Nulllinie: die bisher als „falsch“ gezählten Paare sind doppelte Dateien derselben Rechnung; gleichgesetzt wie `_einzeln`
  (#103) liegt sie ohne Fehlgriff, ein Teil der Zahlungen mit Wahrheit bleibt offen.
- Weg C „eindeutig“ (unten): schließt rund die Hälfte der offenen Fälle, ohne Fehlgriff. Gegenprobe (wahrer Beleg entfernt,
  für jede Zahlung mit Wahrheit): keine einzige Zuordnung. Zuordnungen außerhalb des gebuchten Zeitraums von Hand gesichtet:
  alle plausibel (gleicher Anbieter unter anderem Namen). Ergebnis gleich für ein weites Fenster von -7…60 bis -60…365 Tagen
  und ein enges von 0…1 bis 0…7 Tagen.
- Weg B „Brücke“: chronologisch je Monat nur aus Paaren früherer Monate gelernt, Quelle wie im Betrieb (Nummer-Paare plus
  Paare der Regel „eindeutig“): schließt zusätzlich weitere offene Fälle, ohne Fehlgriff, verliert keine bisherigen Paare.
- B und C zusammen: Genauigkeit weiter ohne Fehlgriff (Ziel ≥ 98 % erfüllt). Die noch offenen Fälle mit Wahrheit sind alle
  Auslesefehler: meist fehlt das Belegdatum, sonst steht als Aussteller eine Fußzeile oder Kennung; alle in EUR.
- Fremdwährung: im gemessenen Zeitraum hat keine Zahlung mit Wahrheit einen Beleg in Fremdwährung, offen bleibt deshalb keiner;
  die bestehende Regel (#145) bleibt, eine Änderung wäre nicht messbar.
- Brücke aus dem Kontoblatt (#158): dessen Bankzeilen tragen keinen Banknamen; sie bräuchte historische Finom-Zeilen, die im
  Betrieb nicht vorliegen. Deshalb nicht als Weg gewählt.

## Lösung
1. **Regel „eindeutig“** in `ordne_zu`, nach den bisherigen Regeln, nur für danach noch offene Zahlungen und freie Belege (nach
   `_einzeln`): Zahlung und Beleg in EUR, Betrag exakt, Belegart passt wie in `_regel`, Zahltag 0 bis `EINDEUTIG_NACH` (3) Tage
   nach dem Belegdatum. Nur wenn die Zahlung im weiten Fenster (Belegdatum `WEIT_VOR` 60 Tage nach bis `WEIT_NACH` 365 Tage vor
   dem Zahltag) genau diesen einen Beleg mit gleichem Betrag und passender Art hat und der Beleg im selben Fenster genau diese
   eine offene Zahlung. Regelname `eindeutig`. Weil `ordne_datev_zu` `ordne_zu` nutzt, gilt sie auch für die DATEV-Deckung
   (Archiv-Belege konkurrieren mit).
2. **Brücke lernt aus „eindeutig“**: `Speicher.bestaetigte()` liefert zusätzlich Paare der Regel `eindeutig`.
3. **Messwerkzeug**: `zuordnung_messen.py` wertet ein Paar als richtig, wenn der zugeordnete Beleg dieselbe Rechnung ist wie
   die Wahrheit im Sinne von `_einzeln` (gleiche Rechnungsnummer, Aussteller, Empfänger, Betrag, Datum, Art, Währung; nie ohne
   Rechnungsnummer).

## Acceptance Criteria
- **AC-1:** Given eine offene Zahlung „Bahn Vertrieb GmbH“ und genau ein freier Beleg „Bahn Fernverkehr AG“ mit gleichem Betrag in EUR, Belegdatum einen Tag vor dem Zahltag, sonst kein Beleg dieses Betrags / When `ordne_zu` läuft / Then entsteht das Paar mit Regel `eindeutig`.
- **AC-2:** Given wie AC-1, aber ein zweiter freier Beleg gleichen Betrags liegt im weiten Fenster (auch 300 Tage früher oder 30 Tage nach dem Zahltag) / When `ordne_zu` läuft / Then bleibt die Zahlung offen.
- **AC-3:** Given wie AC-1, aber eine zweite offene Zahlung gleichen Betrags passt im weiten Fenster zum Beleg / When `ordne_zu` läuft / Then bleiben beide offen.
- **AC-4:** Given wie AC-1, aber das Belegdatum liegt 5 Tage vor oder 1 Tag nach dem Zahltag, oder Beleg bzw. Zahlung ist nicht in EUR, oder die Art passt nicht (Gutschrift zu einer Ausgabe) / When `ordne_zu` läuft / Then entsteht kein Paar `eindeutig`.
- **AC-5:** Given zwei Dateien derselben Rechnung (gleiche Nummer, Aussteller, Empfänger, Betrag, Datum, Art) und eine passende Zahlung wie AC-1 / When `ordne_zu` läuft / Then entsteht genau ein Paar `eindeutig` mit der kleinsten Kennung.
- **AC-6:** Given eine Zahlung hat schon nach den bisherigen Regeln (Nummer, Name, Zahlungsdienst, früh, gleichwertig) einen Beleg / When `ordne_zu` läuft / Then ist das Ergebnis dieser Zahlung unverändert; alle bisherigen Tests bleiben grün.
- **AC-7:** Given ein gespeichertes Paar mit Regel `eindeutig` zwischen Bankname „Abo App“ und Aussteller „Beispiel Software GmbH“ / When ein späterer Lauf eine Zahlung „Abo App“ mit einem Beleg „Beispiel Software GmbH“ gleichen Betrags im Fenster sieht, auch wenn ein zweiter Beleg gleichen Betrags eines anderen Ausstellers im weiten Fenster liegt / Then ordnet `ordne_zu` sie per Namensbrücke (Regel `name`) zu, weil `bestaetigte()` das Paar liefert.
- **AC-8:** Given eine offene Zahlung ohne Archiv-Beleg und genau eine passende Bestandsdatei wie AC-1 / When `belege zuordnen` mit Bestand läuft / Then steht die Zahlung in `datev_deckung`; konkurriert ein Archiv-Beleg gleichen Betrags im weiten Fenster, bleibt sie offen.
- **AC-9:** Given Kontoblatt, Finom-CSV und Beleg-ZIP mit zwei Dateien derselben Rechnung, und die Zuordnung wählt die andere Datei als die Wahrheit / When `zuordnung_messen.py` misst / Then zählt das Paar als richtig, nicht als falsch; zwei verschiedene Rechnungen ohne Rechnungsnummer bleiben falsch.
- **AC-10 (nachgelagert):** Given der ausgelieferte Stand auf dem Server / When `zuordnung_messen.py` am Bestand misst / Then Genauigkeit mindestens 98 % und weniger offene Zahlungen als die Nulllinie (Zahlen nur im Server-Prüfordner, Beleg per `workflow.py nachweis` qualitativ).

## Was darf sich nicht ändern
- Archiv, Index, Bestandsordner nur lesend; `zuordnung` wird nur ergänzt, bestehende Zeilen nie geändert.
- Fremdwährung, Sammel- und Teilzahlung unverändert; keine echten Daten in Code, Tests, Doku, Issues.

## Nicht dabei
- Besseres Auslesen von Belegdatum und Aussteller (die übrigen offenen Fälle, siehe Messung): #169.
- Fremdwährung (kein offener Fall in der Messung, Regel #145 bleibt).
- Brücke aus Kontoblatt (kein Bankname, siehe Messung) oder DATEV-Deckung; Gestaltung der Web-App (#165); Belege ohne Pflicht (#155).

## Test Plan
Erfundene Daten in `tests/test_zuordnung.py` (AC-1 bis AC-7), `tests/test_cli.py` (AC-8), `tests/test_zuordnung_messen.py`
(AC-9), zuerst rot. AC-10 nach Auslieferung auf dem Server.

## Scope
`src/belege/zuordnung.py`, `werkzeuge/zuordnung_messen.py`, Tests, ein Satz in `README.md` (Regeln der Zuordnung).

## Definition of Done
Tests zuerst rot, dann grün; ausgeliefert; Messung am Server-Bestand belegt; Kommentar an #168, Meldung an den Leitstand.

## Klarstellungen
- Als Konkurrent im weiten Fenster zählt jeder freie Beleg mit gleichem Betrag und passender Art, auch in Fremdwährung; nur das Paar selbst muss in EUR sein. Lieber offen als falsch.
- Belege und Zahlungen, die schon nach den bisherigen Regeln (auch in diesem Lauf) vergeben sind, zählen nicht als Konkurrenten („freier Beleg“, „offene Zahlung“).
