# Mini-Spec: Rechnung lautet nicht auf die Firma, keine Vorsteuer ohne Prüfung (#65)

## Problem
Der Buchungsvorschlag nimmt den ausgewiesenen Steuersatz auch dann, wenn die Rechnung an eine Person statt an die
Firma gerichtet ist. Vorsteuerabzug setzt nach § 15 Abs. 1, § 14 Abs. 4 Nr. 1 UStG eine Rechnung an den
Leistungsempfänger voraus. Ausnahme: Kleinbetragsrechnung bis 250 € brutto (§ 33 UStDV), sie braucht keinen Empfänger.

## Lösung
`kontierung.schlage_vor` bekommt den Firmennamen (`[datev] mandantenname`). Über 250 € brutto, mit lesbarem Text und
vorgeschlagenem Vorsteuerschlüssel, ohne Nennung der Firma: Schlüssel „ohne Steuer“, Grund „nicht auf die Firma
ausgestellt“, Stufe unsicher. Die Firma gilt als genannt, wenn ihr Name im Text steht (E-Mail- und Web-Adressen zählen
nicht) oder der Beleg die USt-IdNr. des Kunden nennt. Entscheidung als ADR-0019.

Nicht dabei: andere Ursachen aus #51, keine Änderung an der Belegerkennung und am Auslesen.

## Scope
`src/belege/kontierung.py`, `src/belege/texte_de.py`, `src/belege/cli.py`, `werkzeuge/gesamt_schritte.py`,
`docs/adr/`, `tests/test_kontierung.py`.

## Acceptance Criteria
- **AC-1:** Rechnung über 595 € inkl. 19 % an eine Person ohne Nennung der Firma: unsicher, Grund „nicht auf die Firma ausgestellt“, kein Vorsteuerschlüssel.
- **AC-2:** Steht der Firmenname nur in einer E-Mail-Adresse, gilt die Rechnung als nicht auf die Firma ausgestellt.
- **AC-3:** Nennt der Beleg die Firma oder die USt-IdNr. des Kunden, bleibt der Vorschlag unverändert.
- **AC-4:** Bis 250 € brutto (Kleinbetragsrechnung) bleibt der Vorschlag unverändert, auch ohne Firmennamen.
- **AC-5:** Auch eine gelernte Regel oder ein bekannter Aussteller macht einen solchen Beleg nicht sicher.
- **AC-6:** Ohne Firmenname in der Konfiguration oder ohne lesbaren Text ändert sich nichts am Vorschlag.

## Test Plan
Neue Tests in `tests/test_kontierung.py` mit erfundenen Daten, zuerst rot, je Acceptance Criterion einer; danach die
Tests zu Kontierung, Gesamtmessung und CLI.

## Definition of Done
Tests grün, ausgeliefert, im Betriebsordner wirksam, Gesamtdurchlauf auf dem Server wiederholt.
