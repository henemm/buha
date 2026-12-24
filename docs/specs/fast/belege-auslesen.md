# Mini-Spec: Belege auslesen (Betrag, Datum, Aussteller, Umsatzsteuer, Pflichtangaben)

Issue: #20 (Epic #36, Gesamtauftrag #25). Workflow: `belege-auslesen`, Fast Track.

## Problem und Ziel

Das Programm erkennt bisher nur, *ob* ein Anhang ein Beleg ist und in welchem Format er vorliegt (`formate.erkenne`, ein paar Kopfdaten zur Kontrolle). Für die Zuordnung zu Zahlungen (#19) und die Übergabe ans Steuerbüro fehlen die Angaben selbst. Nach diesem Schritt liefert eine Funktion zu jedem Beleg Betrag, Datum, Aussteller, Rechnungsnummer und Umsatzsteuer, mit fester Angabe, woher sie stammen, und benennt fehlende Pflichtangaben nach § 14 Abs. 4 UStG. Eine Messung gegen die DATEV-Buchungen 2026 zeigt je Angabe, wie oft die Regeln richtig liegen (Regel-Nulllinie für eine spätere Modell-Entscheidung).

## Grundlage

- Messgrundlage: ein eigener Belegbestand (E-Rechnungen, Text-PDFs, Scans ohne Text) und Kontoblätter aus DATEV mit Rechnungen auf Personenkonten (Kreditoren 70xxx, Debitoren 100xx), nur lokal, nie ins Repo.
- Zuordnung Beleg ↔ Buchung überwiegend über die Rechnungsnummer.
- `docs/architektur.md`: Kopfdaten werden *nicht* in die unveränderbaren Metadaten geschrieben.
- Vorhandene Bausteine: `formate.py` (Namensräume, `_eingebettete_xml`, `mime_typ`), `erkennung.py` (`pdf_text`, `BETRAG`, `RECHNUNGSNUMMER`, `normiert`).
- ADR 0001 (echte Belege lesen), ADR 0002 (DATEV-Bestand nur Lernmaterial), ADR 0007 (einfachster Weg).

## Scope

App-Code, zusammen rund 240 Zeilen:

| Datei | Änderung |
|---|---|
| `src/belege/auslesen.py` (neu) | Datenklasse `Angaben`, `lies(daten, dateiname)`, Auslesen aus CII, UBL und Text |
| `src/belege/pflichtangaben.py` (neu) | `pruefe(angaben)` nach § 14 Abs. 4 UStG und § 33 UStDV |
| `src/belege/cli.py` | Befehl `belege auslesen DATEI …`, gibt je Datei die Angaben als JSON aus (ohne `config.toml`, wie `format`) |

Werkzeug ohne App-Logik: `werkzeuge/auslesen_messen.py` (Messung gegen Kontoblätter und Beleg-ZIP).
Tests (zählen nicht zum Umfang): `tests/test_auslesen.py`, `tests/test_pflichtangaben.py`, Ergänzung `tests/test_cli.py`; alle Beispielbelege erfunden und im Test erzeugt.

Nicht dabei: Scans und Fotos ohne Text (`quelle = "keine"`), Zuordnung zu Zahlungen (#19), Anzeige in BuHa, Änderungen an `dienst.py`, `konnektor.py`, `formate.py`, `erkennung.py`, Archiv oder Manifest.

## Festlegungen

**Datenklasse `Angaben`** (alle Felder optional, Beträge als `Decimal`, Datum als ISO-Text `JJJJ-MM-TT`):
`quelle` (`xml` | `text` | `keine`), `art` (`rechnung` | `gutschrift`), `rechnungsnummer`, `datum` (Ausstellungsdatum), `leistungsdatum` (Tag oder Beginn des Zeitraums), `aussteller`, `aussteller_anschrift` (bool), `aussteller_steuernr` (USt-IdNr. oder Steuernummer), `empfaenger`, `empfaenger_anschrift` (bool), `leistung` (bool: Menge und Art erkennbar), `netto`, `steuer`, `brutto`, `waehrung` (Standard `EUR`), `steuersaetze` (Liste der Sätze in Prozent), `hinweis` (`13b` | `steuerfrei` | `None`). `als_dict()` wie `Erkennung`.

**`lies(daten, dateiname)`:** Reihenfolge fest: E-Rechnung (XML-Datei oder eingebettet im PDF, über `formate`) → `quelle = "xml"`; sonst PDF mit mindestens 50 Zeichen Text → `quelle = "text"`; sonst `quelle = "keine"` ohne weitere Angaben. Kein Fehler wirft nach außen; unlesbare Dateien ergeben `quelle = "keine"`. Liest nur, schreibt nichts.

**Aus XML (CII und UBL):** Rechnungsnummer, Ausstellungsdatum, Leistungsdatum (CII `ActualDeliverySupplyChainEvent` oder `BillingSpecifiedPeriod/StartDateTime`, UBL `cac:Delivery/cbc:ActualDeliveryDate` oder `cac:InvoicePeriod/cbc:StartDate`), Verkäufer samt Anschrift und Steuerkennung (`SpecifiedTaxRegistration` bzw. `PartyTaxScheme`), Käufer samt Anschrift, Positionen (`leistung`), Netto (`TaxBasisTotalAmount`), Steuer (`TaxTotalAmount`), Brutto (`GrandTotalAmount` bzw. `TaxInclusiveAmount`), Währung, Steuersätze je Steuergruppe, Hinweis aus der Steuerkategorie (`AE` → `13b`, `E`/`Z`/`K`/`G`/`O` → `steuerfrei`). CII-Datum `JJJJMMTT` wird zu `JJJJ-MM-TT`. Gutschrift: CII-Typcode 381, UBL `CreditNote`.

**Aus Text (feste Regeln, deutsch und englisch):**
- Beträge in deutscher (`1.234,56`) und englischer Schreibweise (`1,234.56`), mit Währungszeichen oder -kürzel davor oder danach.
- Brutto: Betrag hinter dem letzten Summenwort (`Gesamtbetrag`, `Rechnungsbetrag`, `Endbetrag`, `Summe brutto`, `Gesamt`, `Total`, `Amount due`, `Amount paid`); Netto hinter `Netto`, `Zwischensumme`, `Subtotal`; Steuer hinter `MwSt`, `USt`, `Umsatzsteuer`, `VAT`, `Tax`. Passen Netto + Steuer und Brutto auf den Cent nicht zusammen, gilt nur das Brutto, Netto und Steuer bleiben leer.
- Datum: Wert hinter `Rechnungsdatum`, `Datum`, `Invoice date`, `Date of issue`, `Date`; Formate `TT.MM.JJJJ`, `TT.MM.JJ`, `JJJJ-MM-TT`, `TT. Monat JJJJ`, `Month TT, JJJJ` (Monatsnamen deutsch und englisch). Ohne Schlüsselwort das erste vollständige Datum im Text.
- Leistungsdatum hinter `Leistungsdatum`, `Lieferdatum`, `Leistungszeitraum`, `Liefer-/Leistungsdatum`, `Service period`, `Billing period`.
- Rechnungsnummer über `erkennung.RECHNUNGSNUMMER`, ergänzt um `Rechnung Nr.`, `Rechnungs-Nr.`, `Beleg-Nr.`, `Invoice #`, `Receipt number`.
- Steuerkennung: USt-IdNr. (`DE` + 9 Ziffern, EU-Länderkürzel + Muster) oder Steuernummer (`\d{2,3}/\d{3,4}/\d{4,5}`) hinter `USt-IdNr`, `USt-ID`, `VAT`, `Steuernummer`, `St.-Nr.`; die eigene USt-IdNr. aus `Regeln.empfaenger` zählt nicht als Aussteller-Kennung.
- Steuersätze: `19 %`, `7 %`, `0 %` neben MwSt/USt/VAT. Hinweis `13b` bei `Steuerschuldnerschaft des Leistungsempfängers`, `Reverse Charge`, `§ 13b`; `steuerfrei` bei `steuerfrei`, `§ 4 Nr.`, `nicht steuerbar`, `Kleinunternehmer` / `§ 19 UStG`.
- Aussteller: Zeile mit Rechtsform (`GmbH`, `AG`, `UG`, `GbR`, `e.K.`, `KG`, `Inc.`, `Ltd`, `LLC`, `B.V.`, `S.A.`, `SAS`, `PBC`), die nicht zum eigenen Unternehmen gehört; sonst die erste nicht leere Zeile. Anschrift vorhanden, wenn in den 5 Zeilen um den Namen eine Postleitzahl mit Ort steht.
- Empfänger: eigener Name (`Regeln.empfaenger`) im Text; Anschrift wie oben.
- `leistung` wahr, wenn eine Zeile mit Menge oder Beschreibung und Betrag vor der Summe steht (mindestens eine Zeile mit Text und Betrag, die nicht Summen-, Steuer- oder Nettozeile ist).

**Pflichtangaben (`pflichtangaben.pruefe`):** Ergebnis `Pruefung(pruefbar, kleinbetrag, fehlt)`; `fehlt` ist die Liste der fehlenden Angaben mit festen deutschen Namen als Konstanten in `pflichtangaben.py` (etwa „Leistungsdatum“, „Steuernummer oder USt-IdNr. des Ausstellers“); nur Programm-Ausgabe, keine Oberfläche, daher nicht im Textkatalog.
- Bei `quelle = "keine"` liefert `pruefe` `pruefbar = False` und keine Liste.
- Kleinbetragsrechnung (Brutto bis einschließlich 250,00 €, § 33 UStDV): Aussteller mit Anschrift, Ausstellungsdatum, Leistung, Brutto, Steuersatz oder Hinweis.
- Sonst (§ 14 Abs. 4 UStG): zusätzlich Steuerkennung des Ausstellers, Empfänger mit Anschrift, Rechnungsnummer, Leistungsdatum, Netto (Entgelt), Steuersatz und Steuerbetrag oder Hinweis `13b`/`steuerfrei`.
- Bei Hinweis `13b` gelten Steuersatz und Steuerbetrag als erfüllt.
- Ohne Brutto ist die Grenze unbekannt: dann gilt die volle Liste.

**Messung (`werkzeuge/auslesen_messen.py KONTOBLATT.csv BELEGE.zip [--details]`):**
- Liest aus dem Kontoblatt die Rechnungszeilen der Personenkonten 70000–79999 und 10000–19999 (Belegdatum, Bruttobetrag, Belegfeld 1, Beschriftung Konto, Steuerschlüssel BU).
- Ordnet Beleg ↔ Buchung zuerst über die normierte Rechnungsnummer (Belegfeld 1 ist auf 36 Zeichen gekürzt: Vergleich auf den Anfang), sonst Beschriftung Konto und Betrag; ohne Zuordnung zählt der Beleg nicht mit.
- Vergleicht je Beleg Brutto (auf den Cent, Betrag ohne Vorzeichen), Datum (Tag), Rechnungsnummer (normiert, Anfang), Aussteller (mindestens ein Wort mit 4 oder mehr Buchstaben aus der Beschriftung Konto im Aussteller, ohne Groß/Klein), Umsatzsteuer (Schlüssel 401/9/3 ↔ 19 %, 402 ↔ 7 %, 511/506/19 ↔ Hinweis `13b` oder 0 %, leer ↔ kein Satz oder 0 %).
- Ausgabe: je Quelle (`xml`, `text`, `keine`) die Zahl der Belege und je Angabe richtig / falsch / leer mit Quote in Prozent; dazu, wie viele Belege laut Prüfung Pflichtangaben vermissen. Nur Zahlen. `--details` listet Abweichungen mit Dateinamen und Werten nur im Terminal; das geht nie ins Repo oder ins Issue.
- Das Ergebnis (nur Zahlen) kommt als Kommentar ins Issue #20 und ist die Regel-Nulllinie für die Entscheidung über Scans (drei Wege im Issue).

## Acceptance Criteria

- **AC-1:** Given eine erfundene ZUGFeRD-Rechnung (EN 16931, CII, im Test erzeugt) mit 19 % und Leistungsdatum / When `lies` sie liest / Then `quelle` ist `xml` und Rechnungsnummer, Datum, Leistungsdatum, Aussteller, Steuerkennung, Empfänger, Netto, Steuer, Brutto, Währung und Steuersatz 19 entsprechen exakt den Werten im XML.
- **AC-2:** Given eine erfundene XRechnung in UBL mit Steuerkategorie `AE` / When `lies` sie liest / Then `quelle` ist `xml`, Hinweis `13b`, Brutto gleich Netto, und Datum steht als `JJJJ-MM-TT`; dasselbe als `CreditNote` ergibt `art = gutschrift`.
- **AC-3:** Given ein erfundenes deutsches Text-PDF mit `Rechnungsdatum: 03.04.2026`, `Netto 100,00 €`, `MwSt 19 % 19,00 €`, `Gesamtbetrag 119,00 €`, Rechtsform-Zeile und USt-IdNr. / When `lies` es liest / Then `quelle` ist `text`, Datum `2026-04-03`, Netto 100.00, Steuer 19.00, Brutto 119.00, Steuersatz 19, Aussteller und Steuerkennung gesetzt.
- **AC-4:** Given ein erfundenes englisches Text-PDF mit `Date of issue December 1, 2026`, `Subtotal $20.00`, `Total $20.00`, `Reverse charge` / When `lies` es liest / Then Datum `2026-12-01`, Brutto 20.00, Währung `USD`, Hinweis `13b`.
- **AC-5:** Given ein Text-PDF, bei dem Netto + Steuer nicht das Brutto ergeben / When `lies` es liest / Then ist nur das Brutto gesetzt, Netto und Steuer sind leer.
- **AC-6:** Given ein PDF ohne Text (Scan), ein Bild und eine kaputte Datei / When `lies` sie liest / Then `quelle` ist jeweils `keine`, es gibt keine weiteren Angaben und keine Ausnahme.
- **AC-7:** Given eine vollständige Rechnung über 500 € / When `pruefe` läuft / Then fehlt nichts; fehlen Leistungsdatum und Steuerkennung, nennt `fehlt` genau diese beiden.
- **AC-8:** Given eine Kleinbetragsrechnung über 42,00 € ohne Empfänger, Rechnungsnummer und Steuerkennung / When `pruefe` läuft / Then fehlt nichts; derselbe Beleg über 250,01 € (Leistungsdatum und Netto vorhanden) nennt in `fehlt` genau diese drei Angaben: Empfänger mit Anschrift, Rechnungsnummer, Steuerkennung des Ausstellers.
- **AC-9:** Given eine Rechnung mit Hinweis `13b` ohne Steuersatz und Steuerbetrag / When `pruefe` läuft / Then gilt die Steuerangabe als vorhanden; bei `quelle = "keine"` ist `pruefbar` falsch.
- **AC-10:** Given zwei Dateien / When `belege auslesen a.pdf b.xml` läuft (ohne `config.toml`) / Then gibt der Befehl je Datei ein JSON-Objekt mit Dateiname, Angaben und fehlenden Pflichtangaben aus und endet mit 0; eine fehlende Datei ergibt eine Fehlermeldung und Ausgang 1.
- **AC-11:** Given ein erfundenes Kontoblatt (CSV im DATEV-Aufbau) und ein erfundenes Beleg-ZIP mit drei Belegen (zwei richtig, einer mit falschem Betrag) / When `werkzeuge/auslesen_messen.py` läuft / Then gibt es je Quelle und Angabe richtig/falsch/leer und Quote aus, z. B. Brutto 2 richtig, 1 falsch; ohne `--details` stehen keine Dateinamen oder Werte in der Ausgabe.
- **AC-12:** Given ein eigener Belegbestand / When die Messung läuft / Then liegt das Ergebnis (nur Zahlen je Quelle und Angabe) als Kommentar im Issue #20, samt Zahl der Belege ohne Text.

## Was darf sich nicht ändern

- Archiv, Manifest, Metadaten und der tägliche Lauf bleiben unberührt; `lies` schreibt nichts.
- `formate.erkenne` und `erkennung.beurteile` liefern dieselben Ergebnisse wie vorher (bestehende Tests grün).
- `dienst.py` und `konnektor.py` bleiben unverändert.
- Keine echten Belegdaten in Code, Tests, Doku oder Issue; keine neue Abhängigkeit.

## Test Plan

- Unit-Tests mit im Test erzeugten, erfundenen Belegen: CII und UBL als XML-Text, ZUGFeRD-PDF und Text-PDF über die vorhandenen Fixtures in `tests/conftest.py` (erweitert um Text-PDFs mit vorgegebenem Inhalt), Scan als PDF ohne Text.
- Jeder Test zuerst rot, dann grün. Danach Lauf der betroffenen Tests (`test_auslesen`, `test_pflichtangaben`, `test_cli`, `test_formate`, `test_erkennung`, `test_auslesen_messen`).
- Nachweis am echten Bestand: Messung gegen Kontoblatt und Beleg-ZIP (AC-12), `belege auslesen` an drei echten Belegen je Quelle als Stichprobe angesehen (nur im Terminal).

## Definition of Done

- AC-1 bis AC-12 erfüllt, alle Tests grün, bestehende Tests unverändert grün.
- Messergebnis (nur Zahlen) als Kommentar in #20; Zusammenfassung im Issue aktualisiert.
- README (Abschnitt Befehle) nennt `belege auslesen`; `docs/architektur.md` nennt das neue Modul.
- Höchstens 5 Dateien App-Code, rund 240 Zeilen, Funktionen höchstens 50 Zeilen.

## Manuelle Test-Schritte

Entfallen (keine manuellen Tests); der Nachweis sind die Tests oben und die Messung gegen den Bestand 2026 (AC-12), selbst ausgeführt.

## Inline-Test (wird während Implementierung geschrieben)

- [ ] `tests/test_auslesen.py`: AC-1 bis AC-6 mit im Test erzeugten Belegen
- [ ] `tests/test_pflichtangaben.py`: AC-7 bis AC-9
- [ ] `tests/test_cli.py`: AC-10
- [ ] `tests/test_auslesen_messen.py`: AC-11
