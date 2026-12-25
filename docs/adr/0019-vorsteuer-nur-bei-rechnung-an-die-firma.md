# ADR-0019: Vorsteuer nur, wenn die Rechnung auf die Firma lautet

- **Status:** gilt
- **Datum:** 2026-12-25
- **Quelle:** Issue #65
- **Entscheidung von:** Tech Lead (nach § 15 Abs. 1, § 14 Abs. 4 Nr. 1 UStG und § 33 UStDV)

## Kontext

Der Buchungsvorschlag übernahm den ausgewiesenen Steuersatz auch dann, wenn die Rechnung an eine Person statt an die Firma gerichtet war. Vorsteuer darf die Firma nur aus Rechnungen abziehen, die sie als Empfänger nennen. Ausnahme: Kleinbetragsrechnungen bis 250 € brutto brauchen keinen Empfänger.

## Entscheidung

Nennt ein Beleg über 250 € brutto die Firma (`[datev] mandantenname`) nicht, schlägt BuHa „ohne Steuer“ vor, Stufe unsicher, Grund „Nicht auf die Firma ausgestellt“. Genannt ist die Firma, wenn ihr Name im Belegtext steht (E-Mail- und Web-Adressen zählen nicht) oder der Beleg die USt-IdNr. des Kunden nennt. Auch eine gelernte Regel oder ein bekannter Aussteller macht einen solchen Beleg nicht sicher.

## Folgen

Solche Belege prüft der Betreiber selbst; die Steuer kann er beim Prüfen ändern. Steht der Firmenname anders geschrieben im Beleg, trifft das auch richtig ausgestellte Rechnungen: lieber einmal zu viel prüfen als Vorsteuer zu Unrecht abziehen. Ohne Firmennamen, lesbaren Text oder erkannten Betrag bleibt der Vorschlag unverändert. Der Schlüssel für Auslandsleistungen (§ 13b UStG) ist kein Vorsteuerschlüssel in diesem Sinn und bleibt.
