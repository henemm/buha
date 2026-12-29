"""Auslesen der Angaben aus Belegen (#20): E-Rechnung (CII, UBL) und Text-PDF. Alle Belege erfunden."""

from decimal import Decimal

import pytest
from conftest import pdf, text_pdf

from belege.auslesen import _aus_text, lies
from belege.erkennung import Regeln

CII_VOLL = """<?xml version="1.0" encoding="UTF-8"?>
<rsm:CrossIndustryInvoice
  xmlns:rsm="urn:un:unece:uncefact:data:standard:CrossIndustryInvoice:100"
  xmlns:ram="urn:un:unece:uncefact:data:standard:ReusableAggregateBusinessInformationEntity:100"
  xmlns:udt="urn:un:unece:uncefact:data:standard:UnqualifiedDataType:100">
  <rsm:ExchangedDocumentContext>
    <ram:GuidelineSpecifiedDocumentContextParameter><ram:ID>urn:cen.eu:en16931:2017</ram:ID></ram:GuidelineSpecifiedDocumentContextParameter>
  </rsm:ExchangedDocumentContext>
  <rsm:ExchangedDocument>
    <ram:ID>RE-2026-0815</ram:ID>
    <ram:TypeCode>380</ram:TypeCode>
    <ram:IssueDateTime><udt:DateTimeString format="102">20260412</udt:DateTimeString></ram:IssueDateTime>
  </rsm:ExchangedDocument>
  <rsm:SupplyChainTradeTransaction>
    <ram:IncludedSupplyChainTradeLineItem>
      <ram:SpecifiedTradeProduct><ram:Name>Beratung Netzwerk</ram:Name></ram:SpecifiedTradeProduct>
      <ram:SpecifiedLineTradeDelivery><ram:BilledQuantity unitCode="HUR">5</ram:BilledQuantity></ram:SpecifiedLineTradeDelivery>
    </ram:IncludedSupplyChainTradeLineItem>
    <ram:ApplicableHeaderTradeAgreement>
      <ram:SellerTradeParty>
        <ram:Name>Beispiel Lieferant GmbH</ram:Name>
        <ram:PostalTradeAddress><ram:PostcodeCode>12345</ram:PostcodeCode><ram:LineOne>Musterweg 1</ram:LineOne>
          <ram:CityName>Musterstadt</ram:CityName><ram:CountryID>DE</ram:CountryID></ram:PostalTradeAddress>
        <ram:SpecifiedTaxRegistration><ram:ID schemeID="VA">DE123456789</ram:ID></ram:SpecifiedTaxRegistration>
      </ram:SellerTradeParty>
      <ram:BuyerTradeParty>
        <ram:Name>Erfunden Kunde GmbH</ram:Name>
        <ram:PostalTradeAddress><ram:PostcodeCode>54321</ram:PostcodeCode><ram:LineOne>Testgasse 2</ram:LineOne>
          <ram:CityName>Beispielort</ram:CityName><ram:CountryID>DE</ram:CountryID></ram:PostalTradeAddress>
      </ram:BuyerTradeParty>
    </ram:ApplicableHeaderTradeAgreement>
    <ram:ApplicableHeaderTradeDelivery>
      <ram:ActualDeliverySupplyChainEvent><ram:OccurrenceDateTime>
        <udt:DateTimeString format="102">20260410</udt:DateTimeString>
      </ram:OccurrenceDateTime></ram:ActualDeliverySupplyChainEvent>
    </ram:ApplicableHeaderTradeDelivery>
    <ram:ApplicableHeaderTradeSettlement>
      <ram:InvoiceCurrencyCode>EUR</ram:InvoiceCurrencyCode>
      <ram:ApplicableTradeTax>
        <ram:CalculatedAmount>95.00</ram:CalculatedAmount><ram:TypeCode>VAT</ram:TypeCode>
        <ram:BasisAmount>500.00</ram:BasisAmount><ram:CategoryCode>S</ram:CategoryCode>
        <ram:RateApplicablePercent>19.00</ram:RateApplicablePercent>
      </ram:ApplicableTradeTax>
      <ram:SpecifiedTradeSettlementHeaderMonetarySummation>
        <ram:LineTotalAmount>500.00</ram:LineTotalAmount>
        <ram:TaxBasisTotalAmount>500.00</ram:TaxBasisTotalAmount>
        <ram:TaxTotalAmount currencyID="EUR">95.00</ram:TaxTotalAmount>
        <ram:GrandTotalAmount>595.00</ram:GrandTotalAmount>
        <ram:DuePayableAmount>595.00</ram:DuePayableAmount>
      </ram:SpecifiedTradeSettlementHeaderMonetarySummation>
    </ram:ApplicableHeaderTradeSettlement>
  </rsm:SupplyChainTradeTransaction>
</rsm:CrossIndustryInvoice>
"""

UBL_AE = """<?xml version="1.0" encoding="UTF-8"?>
<{wurzel} xmlns="urn:oasis:names:specification:ubl:schema:xsd:{wurzel}-2"
  xmlns:cbc="urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2"
  xmlns:cac="urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2">
  <cbc:CustomizationID>urn:cen.eu:en16931:2017#compliant#urn:xeinkauf.de:kosit:xrechnung_3.0</cbc:CustomizationID>
  <cbc:ID>XR-77</cbc:ID>
  <cbc:IssueDate>2026-05-02</cbc:IssueDate>
  <cbc:DocumentCurrencyCode>EUR</cbc:DocumentCurrencyCode>
  <cac:InvoicePeriod><cbc:StartDate>2026-04-01</cbc:StartDate><cbc:EndDate>2026-04-30</cbc:EndDate></cac:InvoicePeriod>
  <cac:AccountingSupplierParty><cac:Party>
    <cac:PostalAddress><cbc:StreetName>Erfundene Allee 9</cbc:StreetName><cbc:CityName>Exempelburg</cbc:CityName>
      <cbc:PostalZone>1010</cbc:PostalZone><cac:Country><cbc:IdentificationCode>AT</cbc:IdentificationCode></cac:Country></cac:PostalAddress>
    <cac:PartyTaxScheme><cbc:CompanyID>ATU12345678</cbc:CompanyID><cac:TaxScheme><cbc:ID>VAT</cbc:ID></cac:TaxScheme></cac:PartyTaxScheme>
    <cac:PartyLegalEntity><cbc:RegistrationName>Hosting Beispiel AG</cbc:RegistrationName></cac:PartyLegalEntity>
  </cac:Party></cac:AccountingSupplierParty>
  <cac:AccountingCustomerParty><cac:Party>
    <cac:PostalAddress><cbc:CityName>Beispielort</cbc:CityName><cbc:PostalZone>54321</cbc:PostalZone></cac:PostalAddress>
    <cac:PartyLegalEntity><cbc:RegistrationName>Erfunden Kunde GmbH</cbc:RegistrationName></cac:PartyLegalEntity>
  </cac:Party></cac:AccountingCustomerParty>
  <cac:TaxTotal>
    <cbc:TaxAmount currencyID="EUR">0.00</cbc:TaxAmount>
    <cac:TaxSubtotal><cbc:TaxableAmount currencyID="EUR">80.00</cbc:TaxableAmount><cbc:TaxAmount currencyID="EUR">0.00</cbc:TaxAmount>
      <cac:TaxCategory><cbc:ID>AE</cbc:ID><cbc:Percent>0</cbc:Percent><cac:TaxScheme><cbc:ID>VAT</cbc:ID></cac:TaxScheme></cac:TaxCategory>
    </cac:TaxSubtotal>
  </cac:TaxTotal>
  <cac:LegalMonetaryTotal>
    <cbc:LineExtensionAmount currencyID="EUR">80.00</cbc:LineExtensionAmount>
    <cbc:TaxExclusiveAmount currencyID="EUR">80.00</cbc:TaxExclusiveAmount>
    <cbc:TaxInclusiveAmount currencyID="EUR">80.00</cbc:TaxInclusiveAmount>
    <cbc:PayableAmount currencyID="EUR">80.00</cbc:PayableAmount>
  </cac:LegalMonetaryTotal>
  <cac:{wurzel}Line><cbc:ID>1</cbc:ID><cbc:{menge}Quantity unitCode="C62">1</cbc:{menge}Quantity>
    <cac:Item><cbc:Name>Server-Miete April</cbc:Name></cac:Item></cac:{wurzel}Line>
</{wurzel}>
"""

EIGENE = Regeln(empfaenger=["Erfunden Kunde GmbH", "DE999999999"])

DEUTSCH = [
    "Muster Werkstatt GmbH",
    "Hauptstraße 1",
    "12345 Musterstadt",
    "USt-IdNr.: DE123456789",
    "",
    "Erfunden Kunde GmbH",
    "Testgasse 2, 54321 Beispielort",
    "USt-IdNr. des Kunden: DE999999999",
    "Rechnung Nr. R-2026-042",
    "Rechnungsdatum: 03.04.2026",
    "Leistungsdatum: 01.04.2026",
    "1 Stunde Reparatur Fahrrad 100,00 €",
    "Netto 100,00 €",
    "MwSt 19 % 19,00 €",
    "Gesamtbetrag 119,00 €",
]


def test_ac1_zugferd_cii():
    a = lies(pdf(("factur-x.xml", CII_VOLL.encode())), "re.pdf")
    assert a.quelle == "xml" and a.art == "rechnung"
    assert a.rechnungsnummer == "RE-2026-0815"
    assert (a.datum, a.leistungsdatum) == ("2026-04-12", "2026-04-10")
    assert a.aussteller == "Beispiel Lieferant GmbH" and a.aussteller_anschrift
    assert a.aussteller_steuernr == "DE123456789"
    assert a.empfaenger == "Erfunden Kunde GmbH" and a.empfaenger_anschrift
    assert a.leistung
    assert (a.netto, a.steuer, a.brutto) == (Decimal("500.00"), Decimal("95.00"), Decimal("595.00"))
    assert a.waehrung == "EUR" and a.steuersaetze == [Decimal("19")]
    assert a.hinweis is None


def test_ac1_cii_als_xml_datei():
    a = lies(CII_VOLL.encode(), "re.xml")
    assert a.quelle == "xml" and a.brutto == Decimal("595.00")


def test_ac2_ubl_reverse_charge():
    a = lies(UBL_AE.format(wurzel="Invoice", menge="Invoiced").encode(), "x.xml")
    assert a.quelle == "xml" and a.art == "rechnung"
    assert a.hinweis == "13b"
    assert a.brutto == a.netto == Decimal("80.00")
    assert a.datum == "2026-05-02" and a.leistungsdatum == "2026-04-01"
    assert a.aussteller == "Hosting Beispiel AG" and a.aussteller_anschrift
    assert a.aussteller_steuernr == "ATU12345678"
    assert a.empfaenger == "Erfunden Kunde GmbH" and a.empfaenger_anschrift
    assert a.leistung and a.rechnungsnummer == "XR-77"


def test_ac2_ubl_gutschrift():
    a = lies(UBL_AE.format(wurzel="CreditNote", menge="Credited").encode(), "gs.xml")
    assert a.quelle == "xml" and a.art == "gutschrift" and a.hinweis == "13b"
    assert a.leistung


def test_ac3_deutsches_text_pdf():
    a = lies(text_pdf(DEUTSCH), "werkstatt.pdf", EIGENE)
    assert a.quelle == "text" and a.art == "rechnung"
    assert a.datum == "2026-04-03" and a.leistungsdatum == "2026-04-01"
    assert (a.netto, a.steuer, a.brutto) == (Decimal("100.00"), Decimal("19.00"), Decimal("119.00"))
    assert a.steuersaetze == [Decimal("19")] and a.waehrung == "EUR"
    assert a.aussteller == "Muster Werkstatt GmbH" and a.aussteller_anschrift
    assert a.aussteller_steuernr == "DE123456789"
    assert a.empfaenger == "Erfunden Kunde GmbH" and a.empfaenger_anschrift
    assert a.rechnungsnummer == "R-2026-042"
    assert a.leistung and a.hinweis is None


def test_ac3_eigene_ustid_zaehlt_nicht():
    zeilen = [z for z in DEUTSCH if not z.startswith("USt-IdNr.: DE123")]
    a = lies(text_pdf(zeilen), "werkstatt.pdf", EIGENE)
    assert a.aussteller_steuernr is None


def test_ac4_englisches_text_pdf():
    a = lies(text_pdf([
        "Example Software Inc.",
        "100 Market Street, San Francisco, CA 94105",
        "Receipt number 2026-1234",
        "Date of issue December 1, 2026",
        "Pro plan, 1 seat $20.00",
        "Subtotal $20.00",
        "Total $20.00",
        "Amount paid $20.00",
        "Reverse charge: VAT to be accounted for by the recipient",
    ]), "receipt.pdf")
    assert a.quelle == "text"
    assert a.datum == "2026-12-01"
    assert a.brutto == Decimal("20.00") and a.waehrung == "USD"
    assert a.hinweis == "13b"
    assert a.aussteller == "Example Software Inc." and a.aussteller_anschrift
    assert a.rechnungsnummer == "2026-1234"


@pytest.mark.parametrize("zeile,iso", [
    ("Datum: 3.4.26", "2026-04-03"),
    ("Invoice date 2026-07-15", "2026-07-15"),
    ("Datum 5. März 2026", "2026-03-05"),
    ("Date: Jan 9, 2026", "2026-01-09"),
])
def test_datumsformate(zeile, iso):
    a = lies(text_pdf(["Beispiel Laden UG", "99999 Irgendwo", zeile, "Summe brutto 1.234,56 EUR"]), "b.pdf")
    assert a.datum == iso and a.brutto == Decimal("1234.56")


@pytest.mark.parametrize("zeile,iso", [
    ("30th November 2026 - €12.34", "2026-11-30"),  # #347: englische Ordnungszahl vor dem Monat
    ("Date: 1st Dec 2026", "2026-12-01"),
    ("Date: 2nd March 2026", "2026-03-02"),
    ("Date: 23rd Oct 2026", "2026-10-23"),
    ("Date: November 30th, 2026", "2026-11-30"),  # #347: Ordnungszahl hinter dem Monat
])
def test_347_datum_mit_englischer_ordnungszahl(zeile, iso):
    a = lies(text_pdf(["Beispiel Laden UG", "99999 Irgendwo", zeile, "Summe brutto 1.234,56 EUR"]), "b.pdf")
    assert a.datum == iso


def test_347_ordnungszahl_ohne_monat_ist_kein_datum():
    a = lies(text_pdf(["Beispiel Laden UG", "99999 Irgendwo", "Your 4th order 2026", "Summe brutto 1.234,56 EUR"]), "b.pdf")
    assert a.datum is None


def _schraeg(*zeilen):
    return lies(text_pdf(["Beispiel Laden UG", "99999 Irgendwo", *zeilen, "Summe brutto 10,00 EUR"]), "b.pdf")


@pytest.mark.parametrize("zeile,iso", [
    ("Date 17/11/2025", "2025-11-17"),      # Tag zuerst, eindeutig
    ("Rechnungsdatum: 5/12/2025", "2025-12-05"),  # #169: zweideutig, Euro-Beleg: Tag/Monat
    ("Date 03/04/2026", "2026-04-03"),
    ("Date 11/17/2025", "2025-11-17"),      # Monat zuerst, eindeutig
])
def test_59_datum_schraeg(zeile, iso):
    assert _schraeg(zeile).datum == iso


def test_59_zweideutig_mit_weiterem_anhalt():
    a = _schraeg("Date 03/04/2026", "Due 25/04/2026")
    assert a.datum == "2026-04-03"
    a = _schraeg("Date 03/04/2026", "Due 04/25/2026")
    assert a.datum == "2026-03-04"
    assert _schraeg("Date 03/04/2026", "Due 25/04/2026", "x 04/25/2026").datum is None


def test_englische_tausender_und_steuerfrei():
    a = lies(text_pdf(["Beispiel Verein", "Kleinunternehmer nach § 19 UStG", "Date 2026-02-02",
                       "Mitgliedsbeitrag 2026 1,234.50 EUR", "Gesamt 1,234.50 EUR"]), "v.pdf")
    assert a.brutto == Decimal("1234.50") and a.hinweis == "steuerfrei"
    assert a.aussteller == "Beispiel Verein"


def test_ac5_summen_passen_nicht():
    zeilen = [z.replace("Netto 100,00", "Netto 90,00") for z in DEUTSCH]
    a = lies(text_pdf(zeilen), "werkstatt.pdf", EIGENE)
    assert a.brutto == Decimal("119.00")
    assert a.netto is None and a.steuer is None


def test_ac6_ohne_text(scan_jpg):
    for daten, name in [(pdf(), "scan.pdf"), (scan_jpg, "foto.jpg"), (b"%PDF-1.4 kaputt", "kaputt.pdf"),
                        (b"<?xml kaputt", "k.xml"), (b"", "leer.bin")]:
        a = lies(daten, name)
        assert a.quelle == "keine"
        assert a.als_dict() == {"quelle": "keine", "waehrung": "EUR"} or a.als_dict() == {"quelle": "keine"}


# ---- #69: Regeln für Text-PDFs nachschärfen (alle Belege erfunden) ----

KOPF69 = ["Beispiel Werkstatt GmbH", "99999 Irgendwo", "Rechnung Nr. RE-2026-777", "Rechnungsdatum 12.03.2026"]


def _text69(zeilen):
    return lies(text_pdf(KOPF69 + zeilen), "b.pdf", EIGENE)


def test_69_ac1_summe_brutto_mehrere_betraege():
    a = _text69(["Beratung 10,00 20,00", "Summe (brutto) 100,00 19,00 119,00"])
    assert a.brutto == Decimal("119.00")


def test_69_ac2_teilsumme_steuern_summe():
    a = _text69(["Teilsumme 100,00", "Gesamtsumme Steuern 19,00 (19 %)", "Summe 119,00"])
    assert (a.netto, a.steuer, a.brutto) == (Decimal("100.00"), Decimal("19.00"), Decimal("119.00"))


def test_69_ac2_steuern_zeile():
    a = _text69(["Teilsumme 200,00", "Steuern 38,00", "Summe 238,00"])
    assert (a.netto, a.steuer, a.brutto) == (Decimal("200.00"), Decimal("38.00"), Decimal("238.00"))


def test_69_ac3_spaltenkopf_gesamt_vor_steuertabelle():
    a = _text69(["Gesamt 100,00", "Steuersatz Netto Steuer", "19 % 100,00 19,00", "Summe 119,00"])
    assert a.brutto == Decimal("119.00")


def test_69_ac3_gesamt_zeile_netto_dann_brutto():
    a = _text69(["Gesamt 500,00", "MwSt 19 % 95,00", "Gesamt 595,00"])
    assert a.brutto == Decimal("595.00")


def test_69_ac4_datum_jjjj_schraeg():
    a = lies(text_pdf(["Beispiel Laden UG", "99999 Irgendwo", "Rechnungsdatum 2026/03/15", "Summe 10,00"]), "b.pdf")
    assert a.datum == "2026-03-15"


def test_69_ac4_ungueltiges_datum():
    a = lies(text_pdf(["Beispiel Laden UG", "99999 Irgendwo", "Datum 2026/13/45", "Summe 10,00"]), "b.pdf")
    assert a.datum is None


@pytest.mark.parametrize("zeile,nr", [("Rechnungs-Nummer: 2026-0042", "2026-0042"), ("Belegnummer 77/2026", "77/2026"),
                                      ("Invoice no. INV-12345", "INV-12345"), ("Rechnungsnummer: A1234", "A1234")])
def test_69_ac5_schluesselwoerter(zeile, nr):
    a = lies(text_pdf(["Beispiel Laden UG", "99999 Irgendwo", zeile, "Summe 10,00"]), "b.pdf")
    assert a.rechnungsnummer == nr


def test_69_ac5_kein_treffer_auf_woerter():
    a = lies(text_pdf(["Beispiel Laden UG", "99999 Irgendwo", "Rechnung Nr. Bezahlmethode Karte", "Summe 10,00"]),
             "b.pdf")
    assert a.rechnungsnummer is None


def test_69_ac8_steuersatz_in_tabellenzeile():
    a = _text69(["Beschreibung Menge Steuern (%) Gesamt", "Beratung 1 19 % 119,00", "Summe 119,00"])
    assert a.steuersaetze == [Decimal("19")]


def test_61_satz_ohne_prozentzeichen_in_der_tabelle():
    a = _text69(["Beschreibung Menge Steuern (%) Betrag", "Beratung 1 19 119,00", "Summe 119,00"])
    assert a.steuersaetze == [Decimal("19")]
    a = _text69(["Menge Steuern (%) Betrag", "19 7 107,00", "Summe 107,00"])
    assert a.steuersaetze == [Decimal("7")]  # die Menge 19 zählt nicht
    a = _text69(["Menge Steuern (%) Betrag", "1 16 116,00", "Summe 116,00"])
    assert a.steuersaetze == []  # unbekannter Satz ohne Gegenrechnung


def test_61_satz_in_tabelle_mit_einheiten_nur_mit_gegenrechnung():
    kopf = "Beschreibung Preis/Einheit (EUR) Anzahl Steuern (%) Gesamt (EUR)"
    a = _text69([kopf, "Strom 0,10 / kWh 1000 kWh 19 100,00", "Netto 100,00", "Steuerbetrag 19,00", "Summe 119,00"])
    assert a.steuersaetze == [Decimal("19")]
    a = _text69([kopf, "Strom 0,10 / kWh 1000 kWh 17 100,00", "Netto 100,00", "Steuerbetrag 19,00", "Summe 119,00"])
    assert a.steuersaetze == []  # die 17 lässt sich an keinen Beträgen belegen


def test_69_ac8_rabatt_zeile_zaehlt_nicht():
    a = _text69(["Beratung 100,00", "Aktion: 19 % Rabatt auf Folgeauftrag", "Summe 100,00"])
    assert a.steuersaetze == []


# ---- #98: Belege mit mehreren Steuersätzen in Teile zerlegen (alle Belege erfunden) ----

CII_STEUER_19 = """<ram:ApplicableTradeTax>
        <ram:CalculatedAmount>95.00</ram:CalculatedAmount><ram:TypeCode>VAT</ram:TypeCode>
        <ram:BasisAmount>500.00</ram:BasisAmount><ram:CategoryCode>S</ram:CategoryCode>
        <ram:RateApplicablePercent>19.00</ram:RateApplicablePercent>
      </ram:ApplicableTradeTax>"""


def _cii_zwei_saetze(brutto="345.00", basis_7="<ram:BasisAmount>100.00</ram:BasisAmount>"):
    gruppen = ("<ram:ApplicableTradeTax><ram:CalculatedAmount>7.00</ram:CalculatedAmount><ram:TypeCode>VAT</ram:TypeCode>"
               f"{basis_7}<ram:CategoryCode>S</ram:CategoryCode>"
               "<ram:RateApplicablePercent>7.00</ram:RateApplicablePercent></ram:ApplicableTradeTax>"
               "<ram:ApplicableTradeTax><ram:CalculatedAmount>38.00</ram:CalculatedAmount><ram:TypeCode>VAT</ram:TypeCode>"
               "<ram:BasisAmount>200.00</ram:BasisAmount><ram:CategoryCode>S</ram:CategoryCode>"
               "<ram:RateApplicablePercent>19.00</ram:RateApplicablePercent></ram:ApplicableTradeTax>")
    xml = CII_VOLL.replace(CII_STEUER_19, gruppen).replace("<ram:GrandTotalAmount>595.00", f"<ram:GrandTotalAmount>{brutto}")
    assert gruppen in xml
    return xml.encode()


def _ubl_zwei_saetze(brutto="345.00"):
    alt = UBL_AE[UBL_AE.index("  <cac:TaxTotal>"):UBL_AE.index("  <cac:{wurzel}Line>")]
    neu = f"""  <cac:TaxTotal>
    <cbc:TaxAmount currencyID="EUR">45.00</cbc:TaxAmount>
    <cac:TaxSubtotal><cbc:TaxableAmount currencyID="EUR">100.00</cbc:TaxableAmount><cbc:TaxAmount currencyID="EUR">7.00</cbc:TaxAmount>
      <cac:TaxCategory><cbc:ID>S</cbc:ID><cbc:Percent>7</cbc:Percent></cac:TaxCategory></cac:TaxSubtotal>
    <cac:TaxSubtotal><cbc:TaxableAmount currencyID="EUR">200.00</cbc:TaxableAmount><cbc:TaxAmount currencyID="EUR">38.00</cbc:TaxAmount>
      <cac:TaxCategory><cbc:ID>S</cbc:ID><cbc:Percent>19</cbc:Percent></cac:TaxCategory></cac:TaxSubtotal>
  </cac:TaxTotal>
  <cac:LegalMonetaryTotal>
    <cbc:TaxExclusiveAmount currencyID="EUR">300.00</cbc:TaxExclusiveAmount>
    <cbc:TaxInclusiveAmount currencyID="EUR">{brutto}</cbc:TaxInclusiveAmount>
  </cac:LegalMonetaryTotal>
"""
    return UBL_AE.replace(alt, neu).format(wurzel="Invoice", menge="Invoiced").encode()


def _teile(a):
    return [(t.satz, t.netto, t.steuer) for t in a.teile]


ZWEI_TEILE = [(Decimal(7), Decimal("100.00"), Decimal("7.00")), (Decimal(19), Decimal("200.00"), Decimal("38.00"))]


def test_98_ac1_cii_zwei_steuersaetze():
    a = lies(_cii_zwei_saetze(), "re.xml")
    assert a.steuersaetze == [Decimal(7), Decimal(19)] and a.brutto == Decimal("345.00")
    assert _teile(a) == ZWEI_TEILE


def test_98_ac1_ubl_zwei_steuersaetze():
    a = lies(_ubl_zwei_saetze(), "x.xml")
    assert a.steuersaetze == [Decimal(7), Decimal(19)] and a.hinweis is None
    assert _teile(a) == ZWEI_TEILE


def test_98_ac1_summe_passt_nicht_oder_netto_fehlt_keine_teile():
    assert lies(_cii_zwei_saetze(brutto="346.00"), "re.xml").teile == []
    assert lies(_ubl_zwei_saetze(brutto="344.99"), "x.xml").teile == []
    assert lies(_cii_zwei_saetze(basis_7=""), "re.xml").teile == []


def test_98_ac1_teile_ueberstehen_den_zwischenstand():
    from belege.zuordnung import _als_json, _aus_json

    a = lies(_cii_zwei_saetze(), "re.xml")
    assert _teile(_aus_json(_als_json(a))) == ZWEI_TEILE


def test_98_ac2_text_netto_und_steuer():
    a = _text69(["Beratung 100,00", "Bücher 200,00", "Netto 300,00",
                 "MwSt 7 % 100,00 7,00", "MwSt 19 % 200,00 38,00", "Gesamtbetrag 345,00"])
    assert a.brutto == Decimal("345.00") and a.steuersaetze == [Decimal(7), Decimal(19)]
    assert _teile(a) == ZWEI_TEILE


def test_98_ac2_text_bruttoteil_und_steuer():
    a = _text69(["Beratung 107,00", "Bücher 238,00", "enthaltene MwSt 7 % 107,00 7,00",
                 "enthaltene MwSt 19 % 238,00 38,00", "Gesamtbetrag 345,00"])
    assert _teile(a) == ZWEI_TEILE


def test_98_ac2_text_paar_fehlt_oder_summe_falsch_keine_teile():
    assert _text69(["Beratung 300,00", "MwSt 7 % 100,00 7,00", "MwSt 19 % 38,00", "Gesamtbetrag 345,00"]).teile == []
    a = _text69(["Beratung 300,00", "MwSt 7 % 100,00 7,00", "MwSt 19 % 200,00 38,00", "Gesamtbetrag 350,00"])
    assert a.steuersaetze == [Decimal(7), Decimal(19)] and a.teile == []
    assert _text69(["Beratung 300,00", "MwSt 7 % 100,00 7,00", "MwSt 7 % 100,00 7,00", "MwSt 19 % 200,00 38,00",
                    "Gesamtbetrag 345,00"]).teile == []  # zwei Paare für 7 %: nicht eindeutig


def test_98_ac2_ein_steuersatz_keine_teile_aus_text():
    assert _text69(["Beratung 100,00", "MwSt 19 % 100,00 19,00", "Gesamtbetrag 119,00"]).teile == []


# ---- #111: Rechnungsnummer in Text-PDFs (alle Belege erfunden) ----

KOPF111 = ["Beispiel Dienst Ltd", "99999 Irgendwo"]


def _text111(zeilen):
    return lies(text_pdf(KOPF111 + zeilen + ["Summe 10,00"]), "b.pdf")


@pytest.mark.parametrize("zeile,nr", [("Invoice number ABCD1234\x000021", "ABCD1234-0021"),
                                      ("Rechnungsnummer 2026S\x000004", "2026S-0004")])
def test_111_ac1_steuerzeichen_als_bindestrich(zeile, nr):
    assert _aus_text("\n".join(KOPF111 + [zeile, "Summe 10,00"]), EIGENE).rechnungsnummer == nr


def test_111_ac2_steuerzeichen_ohne_ziffer_davor():
    text = "\n".join(KOPF111 + ["Invoice number WXYZABCD\x000002", "Summe 10,00"])
    assert _aus_text(text, EIGENE).rechnungsnummer == "WXYZABCD-0002"


@pytest.mark.parametrize("zeile,nr", [("Rechnungsnummer: 00123456789/26/08", "00123456789/26/08"),
                                      ("Invoice number: 123456-2026/IE", "123456-2026/IE"),
                                      ("Rechnungsnummer: 2026-0042.", "2026-0042")])
def test_111_ac3_gruppen_mit_schraegstrich(zeile, nr):
    assert _text111([zeile]).rechnungsnummer == nr


def test_111_ac4_tabellenkopf_gleiche_spalte():
    a = _text111(["Abrechnungszeitraum Rechnungsnummer", "02-2026 ABC-26002"])
    assert a.rechnungsnummer == "ABC-26002"


def test_111_ac5_tabellenkopf_ungleiche_teile_bleibt_leer():
    a = _text111(["Zeitraum Rechnungsnummer", "02-2026 Monat ABC-26002"])
    assert a.rechnungsnummer is None


@pytest.mark.parametrize("zeile", ["Invoice N° 2026-00012345", "Invoice Nº 2026-00012345"])
def test_111_ac6_invoice_n_grad(zeile):
    assert _text111([zeile]).rechnungsnummer == "2026-00012345"


@pytest.mark.parametrize("zeilen,nr", [(["Rechnung Nr. Bezahlmethode 2026"], None), (["Rechnung Nr.", "Kunde 4711"], None),
                                       (["Rechnung Nr. 4711 100,00"], "4711"), (["Invoice number AB12 0001"], "AB12 0001")])
def test_111_leerzeichen_gruppe(zeilen, nr):
    assert _text111(zeilen).rechnungsnummer == nr


# --- #4: Erstattung, Refund, Storno im Kopf des Belegs sind eine Gutschrift (alle Texte erfunden) ---
def _text(kopf: str, fuss: str = "") -> str:
    return "\n".join([kopf, "Muster Werkstatt GmbH", "Hauptstraße 1", "12345 Musterstadt", "Nr. R-77",
                      "Datum: 03.04.2026", "1 Stunde Reparatur 100,00 €", "Netto 100,00 €", "MwSt 19 % 19,00 €",
                      "Gesamt 119,00 €", *([" " * 5] * 0), fuss])


@pytest.mark.parametrize("kopf", ["Erstattung", "Rückerstattung zu Rechnung R-1", "Refund", "Storno R-1",
                                  "Stornorechnung", "Credit note", "Credit memo", "Gutschrift"])
def test_gutschrift_wort_im_kopf(kopf):
    assert _aus_text(_text(kopf), EIGENE).art == "gutschrift"


@pytest.mark.parametrize("fuss", ["Erstattung bei Rücktritt nach unseren Bedingungen", "Refund policy: siehe Webseite",
                                  "Stornobedingungen: 30 Tage vorher"])
def test_erstattung_nur_weit_hinten_bleibt_rechnung(fuss):
    assert _aus_text(_text("Rechnung", "x" * 700 + "\n" + fuss), EIGENE).art == "rechnung"


def test_kostenerstattung_im_wort_ist_keine_gutschrift():
    assert _aus_text(_text("Rechnung Reisekostenerstattung"), EIGENE).art == "rechnung"


@pytest.mark.parametrize("steuerzeile", ["USt. Gesamt 100,00 € 19,00 €", "MwSt 19 % Gesamt 19,00",
                                         "Gesamt USt 19,00", "Total VAT: 19.00"])
def test_52_steuerzeile_mit_gesamt_ist_keine_summe(steuerzeile):
    a = _text69(["Beratung 100,00", steuerzeile, "Zahlbetrag 119,00 €"])
    assert a.brutto == Decimal("119.00")


@pytest.mark.parametrize("summenzeile", ["Gesamtbetrag inkl. MwSt 119,00", "inkl. USt Gesamt 119,00",
                                         "Gesamt (inkl. 19 % USt) 119,00"])
def test_52_summe_mit_steuerhinweis_zaehlt(summenzeile):
    assert _text69(["Beratung 100,00", summenzeile]).brutto == Decimal("119.00")


def test_52_spaltenkopf_mit_ust_bleibt_summe():
    assert _text69(["Netto USt Gesamt", "100,00 19,00 119,00"]).brutto == Decimal("119.00")


# --- #53: weitere deutsche Wörter für den Rechnungsbetrag (alle Texte erfunden) ---
@pytest.mark.parametrize("summenzeile", ["Gesamtpreis (inkl. MwSt.) EUR 47,60", "Gesamtpreis brutto 47,60 €",
                                         "Insgesamt 47,60 €", "Zu zahlender Betrag: 47,60 €",
                                         "Auszahlungsbetrag 47,60 EUR", "Zahlbetrag 47,60 €"])
def test_53_weitere_summenwoerter(summenzeile):
    assert _text69(["Ware 40,00", summenzeile]).brutto == Decimal("47.60")


@pytest.mark.parametrize("zeile", ["Einzelpreis 47,60 €", "Gesamtpreis netto 47,60 €", "Gesamtpreis (netto) 47,60 €",
                                   "Insgesamt netto 47,60 €"])
def test_53_einzelpreis_und_netto_sind_kein_rechnungsbetrag(zeile):
    assert _text69(["Ware 40,00", zeile]).brutto is None


def test_53_spaltenkopf_gesamtpreis_nimmt_keinen_positionsbetrag():
    assert _text69(["Menge Einzelpreis Gesamtpreis", "2 Ware 20,00 40,00"]).brutto is None


# --- #54: Rechnungsbetrag nur als Spaltenkopf einer Summentabelle, der Wert in der Zeile darunter (Texte erfunden) ---
@pytest.mark.parametrize("kopf, werte, brutto", [
    ("USt-Satz Nettobetrag USt-Betrag Bruttorechnungsbetrag", "19 % 100,00 19,00 119,00", "119.00"),
    ("USt.-Satz Nettorechnungsbetrag USt.-Betrag Bruttorechnungsbetrag", "19 %   100,00 EUR   19,00 EUR   119,00 EUR",
     "119.00"),
    ("Bruttorechnungsbetrag Nettobetrag USt-Betrag", "119,00 100,00 19,00", "119.00"),  # die Spalte zählt, nicht die letzte
])
def test_54_spaltenkopf_bruttorechnungsbetrag(kopf, werte, brutto):
    assert _text69(["Beratung 1 Std.", kopf, werte]).brutto == Decimal(brutto)


@pytest.mark.parametrize("kopf, werte", [
    ("USt Satz Nettobetrag USt-Betrag Bruttorechnungsbetrag", "19 % 100,00 19,00 119,00"),  # 5 Köpfe, 4 Werte
    ("Nettobetrag USt-Betrag Bruttorechnungsbetrag", "100,00 19,00"),  # Wert fehlt
    ("Nettobetrag Bruttorechnungsbetrag", "100,00 19 %"),  # in der Spalte steht kein Betrag
])
def test_54_spalten_passen_nicht_betrag_bleibt_leer(kopf, werte):
    assert _text69(["Beratung 1 Std.", kopf, werte]).brutto is None


# --- #55: ein offener Rest 0,00 („Amount due 0.00“) überschreibt nie einen Gesamtbetrag (Texte erfunden) ---
@pytest.mark.parametrize("zeilen, brutto", [
    (["Total", "48.00", "Amount due 0.00"], "48.00"),  # „Total“ allein über seinem Wert
    (["Total 48.00", "Amount paid 48.00", "Amount due 0.00"], "48.00"),
    (["Gesamtbetrag", "48,00", "Zu zahlender Betrag 0,00"], "48.00"),
])
def test_55_offener_rest_null_ueberschreibt_keinen_gesamtbetrag(zeilen, brutto):
    assert _text69(["Beratung 1 Std."] + zeilen).brutto == Decimal(brutto)


def test_55_nur_null_als_summe_bleibt_null():
    assert _text69(["Gutschein eingelöst", "Total 0.00", "Amount due 0.00"]).brutto == Decimal("0.00")


# --- #56: Summe ohne Wort unter einer Spalte von Beträgen; nur wenn sie zur Spalte passt (Texte erfunden) ---
STROM = ["Datum Startzeit kWh 0,40 € €/kWh", "03.04.2026 08:00:00 10,25 4,10 €", "05.04.2026 18:30:10 7,33 2,93 €",
         "09.04.2026 07:15:00 12,81 5,12 €"]  # Kopf mit Preis, jede Zeile einzeln gerundet


@pytest.mark.parametrize("zeilen, brutto", [
    (["Leistung Betrag", "Beratung 10,00 €", "Hosting 15,50 €", "25,50 €"], "25.50"),
    (["Pos. Menge Einzelpreis Betrag", "1 Ware 2 20,00 40,00", "2 Teil 1 10,00 10,00", "50,00 EUR"], "50.00"),
    (["Leistung Betrag", "Beratung 10,00 €", "Hosting 15,50 €", "25,50 €", "Zahlbar ohne Abzug"], "25.50"),
    (STROM + ["30,39 12,15 €"], "12.15"),  # Spaltensumme, zwei Werte in der Summenzeile
    (STROM + ["30,39 12,16 €"], "12.16"),  # 30,39 kWh · 0,40 = 12,156: Zeilen einzeln gerundet ergeben 12,15
])
def test_56_summe_ohne_wort_unter_der_spalte(zeilen, brutto):
    a = _text69(zeilen)
    assert a.brutto == Decimal(brutto)
    assert a.leistung


@pytest.mark.parametrize("zeilen", [
    ["Leistung Betrag", "Beratung 10,00 €", "Hosting 15,50 €", "25,49 €"],  # ein Cent daneben bei zwei Zeilen
    ["Leistung Betrag", "Beratung 10,00 €", "10,00 €"],  # nur eine Zeile darüber, keine Summe einer Spalte
    ["Leistung Betrag", "Beratung 10,00 €", "Hosting 15,50 €", "Hinweis", "25,50 €"],  # Spalte unterbrochen
    STROM + ["30,39 12,17 €"],  # zwei Cent bei drei Zeilen: mehr als die Rundung erklärt
    ["Leistung Betrag", "Beratung 10,00 €", "Hosting 15,50 €", "Seite 25,50 €"],  # Zeile mit Wort
])
def test_56_summe_passt_nicht_betrag_bleibt_leer(zeilen):
    assert _text69(zeilen).brutto is None


# #62: Aussteller im Ausland, keine Steuer, kein Hinweistext: § 13b wird vermutet (Hinweis „13b“, aber vermutet)
def _ohne_hinweis62(kopf: list[str], summe: str = "Total $20.00") -> list[str]:
    return kopf + ["Receipt number 2026-77", "Date of issue December 1, 2026", "Pro plan, 1 seat $20.00",
                   "Subtotal $20.00", summe]


@pytest.mark.parametrize("kopf", [
    ["Beispiel Software Inc.", "100 Market Street, New York, NY 10001"],
    ["Beispiel Cloud Ltd", "1 Example Road, London", "VAT GB123456789"],
    ["Beispiel Hosting", "Rue Exemple 1, Paris", "USt-IdNr. FR12345678901"],
])
def test_62_ausland_ohne_steuer_ohne_hinweis_wird_vermutet(kopf):
    a = lies(text_pdf(_ohne_hinweis62(kopf)), "r.pdf")
    assert a.hinweis == "13b" and a.hinweis_vermutet is True


@pytest.mark.parametrize("kopf,summe", [
    (["Beispiel Software GmbH", "Musterstraße 1, 10115 Berlin", "USt-IdNr. DE123456789"], "Total $20.00"),
    (["Beispiel Software Inc.", "100 Market Street, New York, NY 10001"], "Umsatzsteuer 19 % $3.80"),
])
def test_62_inland_oder_mit_steuer_wird_nicht_vermutet(kopf, summe):
    a = lies(text_pdf(_ohne_hinweis62(kopf, summe)), "r.pdf")
    assert not a.hinweis_vermutet and a.hinweis is None


def test_63_waehrung_kommt_aus_der_zeile_des_betrags():
    """#63: Beschriftung und Betrag in zwei Zeilen: das „$“ der Folgezeile entscheidet, nicht die Zeile des Wortes."""
    a = lies(text_pdf([
        "Example Software Inc.",
        "Receipt number 2026-1234",
        "Date of issue December 1, 2026",
        "Total",
        "$30.00",
    ]), "receipt.pdf")
    assert a.brutto == Decimal("30.00") and a.waehrung == "USD"

# #64: Steuer eines anderen Landes (Satz außer 19/7/0 oder ausländische USt-IdNr. mit Steuer) wird gekennzeichnet
def _fremd64(kopf: list[str], steuer: str) -> list[str]:
    return kopf + ["Rechnung 2026-64", "Datum 01.12.2026", "Zimmer, 2 Nächte 200,00", steuer, "Gesamt 220,00"]


@pytest.mark.parametrize("kopf,steuer", [
    (["Beispiel Hotel GmbH", "Musterweg 1, Wien"], "MwSt 10 % 20,00"),
    (["Beispiel Hotel", "Rue Exemple 1, Paris", "USt-IdNr. FR12345678901"], "TVA 10 % 20,00"),
    (["Beispiel Hotel", "Via Esempio 1, Roma", "USt-IdNr. IT12345678901"], "IVA 22 % 20,00"),
])
def test_64_fremde_steuer_wird_erkannt(kopf, steuer):
    assert lies(text_pdf(_fremd64(kopf, steuer)), "r.pdf").steuer_fremd is True


@pytest.mark.parametrize("kopf,steuer", [
    (["Beispiel Software GmbH", "Musterstraße 1, 10115 Berlin", "USt-IdNr. DE123456789"], "MwSt 19 % 20,00"),
    (["Beispiel Software GmbH", "Musterstraße 1, 10115 Berlin", "USt-IdNr. DE123456789"], "MwSt 7 % 20,00"),
    (["Beispiel Software GmbH", "Musterstraße 1, 10115 Berlin"], "MwSt 0 % 0,00"),
])
def test_64_deutsche_steuer_ist_nicht_fremd(kopf, steuer):
    assert not lies(text_pdf(_fremd64(kopf, steuer)), "r.pdf").steuer_fremd


def test_66_ueberschrift_und_seitenzahl_sind_nie_aussteller():
    for kopf in ("Page 1 of 1", "Rechnung", "Rechnungsempfänger", "Seite 1/2", "Invoice", "RECHNUNG"):
        a = lies(text_pdf([kopf, "Beispielweg 1", "Date 2026-02-02", "Gesamt 10,00 EUR"]), "v.pdf")
        assert a.aussteller is None, kopf


def test_66_rechtsform_co_und_pte_unter_der_seitenzahl():
    for name in ("Beispiel Design Co.", "Muster Trading Pte. Ltd.", "Beispiel Design Co. Ltd"):
        a = lies(text_pdf(["Page 1 of 1", name, "Musterweg 1", "12345 Musterstadt", "Date 2026-02-02",
                           "Gesamt 10,00 EUR"]), "v.pdf")
        assert a.aussteller == name and a.aussteller_anschrift


def test_66_fliesstext_mit_rechtsform_ist_kein_aussteller():
    a = lies(text_pdf(["Beispiel Verein", "Wir danken der Beispiel Partner GmbH für die freundliche Unterstützung dieses Auftrags",
                       "Date 2026-02-02", "Gesamt 10,00 EUR"]), "v.pdf")
    assert a.aussteller == "Beispiel Verein"


# --- #57: französische Belege, Betrag, Datum und Nummer (Texte erfunden) ---
def _fr(zeilen):
    return lies(text_pdf(["Exemple Parking SAS", "99999 Irgendville"] + zeilen), "b.pdf", EIGENE)


def test_57_beispiel_aus_dem_issue_eine_zeile():
    a = _fr(["Facture", "Numéro de facture F-1001 · Date d’émission 03.02.2026 · Montant TTC 12,00 €"])
    assert (a.brutto, a.datum, a.rechnungsnummer) == (Decimal("12.00"), "2026-02-03", "F-1001")


def test_57_recu_mit_montant_a_payer_ttc():
    a = _fr(["Reçu", "Numéro de reçu : R-1001", "Date d’émission du reçu : 03.02.2026",
             "Produits et services Montant HT TVA Montant TTC", "Stationnement 10,00 € 20% 12,00 €",
             "Montant HT : 10,00 €", "Montant TVA : 2,00 €", "Montant à payer TTC : 12,00 €"])
    assert (a.brutto, a.datum, a.rechnungsnummer) == (Decimal("12.00"), "2026-02-03", "R-1001")


@pytest.mark.parametrize("zeile", ["Net à payer 12,00 €", "Total TTC 12,00 €", "Montant total payé TTC : 12,00 €"])
def test_57_weitere_summenwoerter(zeile):
    assert _fr(["Facture", "Total HT 10,00 €", zeile]).brutto == Decimal("12.00")


def test_57_beschriftungsblock_werte_darunter_in_gleicher_reihenfolge():
    a = _fr(["Facture", "Numéro de facture :", "Date d’émission de la facture :", "Échéance de paiement :",
             "FA-2026-0042", "03.02.2026", "05.03.2026", "Montant à payer TTC : 12,00 €"])
    assert a.rechnungsnummer == "FA-2026-0042"


def test_57_faelligkeit_vor_ausstellung_ausstellung_gilt():
    a = _fr(["Facture", "Date d’échéance 10.03.2026", "Date d’émission 03.02.2026", "Total TTC 12,00 €"])
    assert a.datum == "2026-02-03"


@pytest.mark.parametrize("zeilen", [
    ["Facture", "Numéro de facture :", "Date d’émission de la facture :", "FA-2026-0042"],  # zu wenig Werte
    ["Facture", "Numéro de carte : 4970XXXXXX1234", "Numéro d’autorisation : 123456"],
])
def test_57_nummer_bleibt_leer_wenn_unklar(zeilen):
    assert _fr(zeilen).rechnungsnummer is None


def test_57_total_ht_allein_ist_kein_rechnungsbetrag():
    assert _fr(["Facture", "Total HT 10,00 €"]).brutto is None


def test_58_datum_in_folgezeile_hat_vorrang():
    a = lies(text_pdf(["Beispiel Laden UG", "99999 Irgendwo", "Zahlbar bis 20.03.2026", "Rechnungsdatum", "06.03.2026", "Summe 10,00"]), "b.pdf")
    assert a.datum == "2026-03-06"


def test_58_spaltenkopf_mit_datum_wort_liest_keine_datenzeile():
    a = lies(text_pdf(["Beispiel Laden UG", "99999 Irgendwo", "Zahlbar bis 20.03.2026", "Datum Uhrzeit Menge", "03.01.2026 09:30 5", "Summe 10,00"]), "b.pdf")
    assert a.datum == "2026-03-20"


# ---- #60: Rechnungsnummer im Tabellenkopf mit mehrwortigen Spalten und gestapelten Beschriftungen (alles erfunden) ----


def test_60_mehrwortige_spalten_beschriftung_am_ende():
    a = _text111(["Kunde USt.-ID Empfänger Rechnungsnummer", "4711 DE000000000 R-2026-17"])
    assert a.rechnungsnummer == "R-2026-17"


def test_60_beschriftung_vorn_mit_mehrwortigen_spalten():
    a = _text111(["Rechnungsnummer Bezahlmethode Kundennummer USt.-ID Empfänger Rechnungsdatum",
                  "R-2026-18 Kreditkarte 4000111122 DE000000000 04.09.26"])
    assert a.rechnungsnummer == "R-2026-18"


def test_60_beschriftung_mittendrin_nur_bei_gleich_vielen_teilen():
    assert _text111(["Kunde Rechnungsnummer Datum", "4711 R-2026-19 04.09.26"]).rechnungsnummer == "R-2026-19"
    assert _text111(["Kunde Rechnungsnummer Datum", "4711 Max Muster R-2026-19 04.09.26"]).rechnungsnummer is None


def test_60_zeile_darunter_ohne_nummer_bleibt_leer():
    assert _text111(["Rechnungsnummer Bezahlmethode Datum", "Kreditkarte Visa 04.09.26"]).rechnungsnummer is None
    assert _text111(["Rechnungsnummer Bezahlmethode Datum", "R-2026-20 Kreditkarte Visa 04.09.26 extra"]).rechnungsnummer is None


def test_60_gestapelte_beschriftungen_und_werte():
    a = _text111(["Rechnung", "Rechnungsnummer:", "Rechnungsdatum:", "Fälligkeit:", "R-2026-21", "02.08.2026", "02.09.2026"])
    assert a.rechnungsnummer == "R-2026-21"


# ---- #135: Buchungscode als Rechnungsnummer, nur wenn keine andere Nummer da ist ----

def _flug(zeilen):
    return _aus_text("\n".join(zeilen), Regeln())


@pytest.mark.parametrize("zeilen", [
    ["Dein Buchungscode für den Check-in: AB12CD", "Gesamt 120,00 EUR"],
    ["Flugbestätigung", "Buchungscode AB12CD", "Gesamt 120,00 EUR"],
    ["Booking reference: XY98ZT", "Total 120,00 EUR"],
    ["Buchungscode:", "AB12CD"],
])
def test_135_buchungscode_ist_rechnungsnummer(zeilen):
    assert _flug(zeilen).rechnungsnummer in {"AB12CD", "XY98ZT"}


def test_135_echte_rechnungsnummer_hat_vorrang():
    a = _flug(["Rechnungsnummer: RE-2026-0042", "Buchungscode: AB12CD", "Gesamt 120,00 EUR"])
    assert a.rechnungsnummer == "RE-2026-0042"


@pytest.mark.parametrize("zeilen", [
    ["Buchungscode: Ihr Code wird separat zugestellt", "Gesamt 120,00 EUR"],
    ["Buchungscode für den Check-in folgt", "Gesamt 120,00 EUR"],
    ["Buchungscode: ABCDEF", "Gesamt 120,00 EUR"],  # ohne Ziffer lieber leer
])
def test_135_buchungscode_unklar_bleibt_leer(zeilen):
    assert _flug(zeilen).rechnungsnummer is None

# #134: „Dokument:“ ist eine Beschriftung der Rechnungsnummer; „Rechnungsnummer“ geht vor, Fließtext zählt nicht.
@pytest.mark.parametrize("zeilen,erwartet", [
    (["Bestellnummer:ABCD1234 · Dokument:900011112222"], "900011112222"),
    (["Dokument: 900011112222"], "900011112222"),
    (["Dokument-Nr. 4711-2026"], "4711-2026"),
    (["Dokument: 900011112222", "Rechnungsnummer: RE-5"], "RE-5"),
    (["Dokument: Rechnung", "Das Dokument 123456 liegt bei"], None),
])
def test_134_dokument_als_rechnungsnummer(zeilen, erwartet):
    assert _aus_text("\n".join(zeilen), Regeln()).rechnungsnummer == erwartet



def _nr136(zeilen):
    return _aus_text("\n".join(["Rechnung"] + zeilen + ["Summe 10,00"]), EIGENE).rechnungsnummer


@pytest.mark.parametrize("zeilen,nr", [
    (["May 5, 2026", "in_1AbCdEf", "7F1A-0002", "INVOICE DATE", "INVOICE NUMBER", "SEQUENTIAL INVOICE NUMBER"], "in_1AbCdEf"),
    (["May 5, 2026", "7F1A-0002", "INVOICE DATE", "INVOICE NUMBER"], "7F1A-0002"),
    (["May 5, 2026", "7F1A-0002", "INVOICE DATE", "SEQUENTIAL INVOICE NUMBER"], "7F1A-0002"),
    (["Paid", "May 5, 2026", "in_1AbCdEf", "7F1A-0002", "INVOICE DATE", "INVOICE NUMBER", "SEQUENTIAL INVOICE NUMBER", "PAYMENT", "$12.34"],
     "in_1AbCdEf"),  # letzte Beschriftung hat ihren Wert darunter
])
def test_136_werte_ueber_dem_beschriftungsblock(zeilen, nr):
    assert _nr136(zeilen) == nr


@pytest.mark.parametrize("zeilen", [
    ["May 5, 2026", "INVOICE DATE", "INVOICE NUMBER"],  # zu wenig Werte
    ["Kunde", "May 5, 2026", "INVOICE DATE", "INVOICE NUMBER"],  # Werte nicht passend
    ["May 5, 2026", "Paid", "INVOICE DATE", "INVOICE NUMBER"],  # Wert ist keine Nummer
])
def test_136_unklare_zuordnung_bleibt_leer(zeilen):
    assert _nr136(zeilen) is None


@pytest.mark.parametrize("zeilen,nr", [
    (["Datum", "Rechnungsnummer", "Kundennummer", "01.03.2026", "RE-4711", "K-0815"], "RE-4711"),
    (["Datum:", "Rechnungsnummer:", "Kundennummer:", "01.03.2026", "RE-4711", "K-0815"], "RE-4711"),
    (["Kundennummer:", "Rechnungsnummer:", "K-0815", "RE-4711"], "RE-4711"),
    (["Rechnungsnummer:", "Datum:", "RE-4711", "01.03.2026"], "RE-4711"),
])
def test_144_rechnungsnummer_nicht_an_erster_stelle_des_blocks(zeilen, nr):
    assert _nr136(zeilen) == nr


def test_136_wert_darunter_hat_vorrang_vor_wert_darueber():
    assert _nr136(["Datum 05.05.2026", "Invoice number", "AB-123"]) == "AB-123"



# ==== #154 AC-10: Rechnung im Mailtext (.eml) für die Zahlungszuordnung lesen. Mail erfunden. ======================

MAILTEXT_154 = ("Guten Tag,\nvielen Dank für Ihren Einkauf bei der Lieferant AG.\n"
                "Rechnungsnummer 12345\nRechnungsdatum 15.01.2027\nGesamtbetrag 19,99 €\nMuster GmbH\n")


@pytest.mark.parametrize("html", [False, True])
def test_154_ac10_betrag_und_datum_aus_dem_mailtext(html):
    from test_gmail import eml

    daten = eml("Ihre Rechnung Nr. 12345", MAILTEXT_154, html=html, datum="Sat, 16 Jan 2027 10:00:00 +0100")
    a = lies(daten, "Mail_2027-01-16_Ihre_Rechnung_Nr_12345.eml")
    assert a.brutto == Decimal("19.99")
    assert a.datum == "2027-01-15"  # aus dem Mailtext, nicht aus dem Mailkopf


# ==== #169: Belegdatum und Aussteller (Texte erfunden) =============================================================

def _beleg169(*zeilen):
    return _aus_text("\n".join(zeilen), Regeln())


def test_169_ac1_zweideutiges_schraeg_datum_euro_tag_monat():
    assert _beleg169("Muster GmbH", "Date 03/04/2026", "Summe brutto 10,00 EUR").datum == "2026-04-03"
    assert _beleg169("Muster GmbH", "Rechnungsdatum", "03/04/2026", "Gesamt 10,00 €").datum == "2026-04-03"


@pytest.mark.parametrize("summe", ["Total $10.00", "Total 10.00 USD"])
def test_169_ac1_zweideutiges_schraeg_datum_dollar_monat_tag(summe):
    assert _beleg169("Beispiel Inc.", "Date 03/04/2026", summe).datum == "2026-03-04"
    assert _beleg169("Beispiel Inc.", "Invoice date", "03/04/2026", summe).datum == "2026-03-04"


def test_169_ac1_eindeutiges_datum_bestimmt_die_reihenfolge():
    a = _beleg169("Muster GmbH", "Date 03/04/2026", "Due 04/25/2026", "Gesamt 10,00 €")
    assert a.datum == "2026-03-04"
    a = _beleg169("Beispiel Inc.", "Date 03/04/2026", "Due 25/04/2026", "Total $10.00")
    assert a.datum == "2026-04-03"


@pytest.mark.parametrize("zeile,iso", [("05 März 2026", "2026-03-05"), ("5 Mai 2026", "2026-05-05"),
                                       ("12 Jan 2026", "2026-01-12"), ("05 Stück 2026", None),
                                       ("05 Marken 2026", None)])
def test_169_ac2_monatsname_ohne_punkt(zeile, iso):
    assert _beleg169("Muster GmbH", "Rechnungsdatum", zeile, "Gesamt 10,00 €").datum == iso


@pytest.mark.parametrize("zeile,name", [
    ("Muster GmbH  Geschäftsführer: Erika Muster T: +49 000 000", "Muster GmbH"),
    ("Muster AG - Hauptstr. 1 - 12345 Ort", "Muster AG"),
    ("Muster GmbH & Co. KG - Musterweg 1", "Muster GmbH & Co. KG"),
    ("Beispiel, PBC 1 Example Street", "Beispiel, PBC"),
])
def test_169_ac3_aussteller_nach_der_rechtsform_gekuerzt(zeile, name):
    assert _beleg169(zeile, "Date 2026-02-02", "Gesamt 10,00 €").aussteller == name


@pytest.mark.parametrize("zeile,name", [
    ("BEISPIEL AI PTE. LTD.", "BEISPIEL AI PTE. LTD."),
    ("Beispiel DAC", "Beispiel DAC"),
    ("Beispiel Neo, SASU au capital de 1 000 €", "Beispiel Neo, SASU"),
    ("Beispiel EU S.à r.l. - 1 avenue Exemple, L-0000 Exempleville", "Beispiel EU S.à r.l."),
    ("Beispiel Holdings LIMITED", "Beispiel Holdings LIMITED"),
])
def test_169_ac4_weitere_rechtsformen(zeile, name):
    a = _beleg169("Une question ? Consultez notre FAQ : https://beispiel.example/faq", zeile,
                  "Date 2026-02-02", "Total 10,00 €")
    assert a.aussteller == name


@pytest.mark.parametrize("erste", [
    "Une question ? Consultez notre FAQ",
    "Mehr unter https://beispiel.example",
    "www.beispiel.example",
    "Kontakt: hilfe@beispiel.example",
    "Ladepunkt-ID: 1234567",
    "Invoice for transport as outlined in Article 1 on the system",
])
def test_169_ac5_erste_zeile_ist_kein_aussteller(erste):
    assert _beleg169(erste, "Beispielweg 1", "Date 2026-02-02", "Gesamt 10,00 €").aussteller is None


def test_169_ac5_erste_zeile_ohne_rechtsform_bleibt_aussteller():
    assert _beleg169("Beispiel Laden", "Beispielweg 1", "Date 2026-02-02", "Gesamt 10,00 €").aussteller == "Beispiel Laden"


# --- #246: Rechtsform „Limited“ in gewöhnlicher Schreibung (Quittung eines Zahlungsdienstes, Texte erfunden) ---
_QUITTUNG_246 = ["ABCD1234 0001 · €10.00 due March 2, 2026 Page 1 of 1", "Invoice", "Invoice number ABCD1234 0001",
                 "Date of issue March 2, 2026", "Beispiel Europe, Limited", "1 Example Street", "Exampletown",
                 "Bill to", "Muster GmbH", "Musterweg 1", "12345 Musterstadt", "Description Qty Unit price Amount",
                 "Beispiel Abo 1 €10.00 €10.00", "Total €10.00"]


def test_246_limited_ist_rechtsform_und_kopfzeile_kein_aussteller():
    a = lies(text_pdf(_QUITTUNG_246), "Invoice-ABCD1234-0001.pdf", Regeln(empfaenger=["Muster"]))
    assert a.aussteller == "Beispiel Europe, Limited"


def test_246_limited_im_fliesstext_bleibt_kein_aussteller():
    a = lies(text_pdf(["Beispiel Verein", "This offer is limited to the members of the club and for this year only",
                       "Date 2026-02-02", "Gesamt 10,00 EUR"]), "v.pdf")
    assert a.aussteller == "Beispiel Verein"


def test_243_ac2_github_quittung_wird_ausgelesen():
    """#243 AC-2: erfundene GitHub-Quittung: Aussteller GitHub, Datum, Betrag und Währung USD; die Firma ist Empfänger."""
    from conftest import GITHUB_QUITTUNG

    a = lies(text_pdf(GITHUB_QUITTUNG), "github-beispiel-receipt-2026-11-01.pdf", EIGENE)
    assert a.aussteller == "GitHub, Inc." and a.art == "rechnung"
    assert (a.datum, a.brutto, a.waehrung) == ("2026-11-01", Decimal("12.34"), "USD")
    assert a.empfaenger == "Erfunden Kunde GmbH"


# --- #399: mehrere Fahrkarten auf einem PDF, kein Gesamtbetrag (alle Angaben erfunden) ---
def _fahrkarte(abfahrt: str, ankunft: str, preis: str, code: str) -> list[str]:
    return ["DATUM ZEIT VON -> NACH DATUM ZEIT KLASSE", "FAHRSCHEIN + RESERVIERUNG", "Musterbahn", "01 ERWACHSENER",
            abfahrt[:5], "*", "20:10", "*", "MUSTERSTADT HBF", "->", "BEISPIELDORF", ankunft[:5], "*", "06:45",
            "01 Sparpreis Kein Umtausch/Storno BEFÖRDERER:", "4711 PREIS", "INKL. UST.:", f"EUR {preis}",
            "021026           10:19", f"DE:7% EUR 1,00", f"Ticketcode {code} zur Buchung 1111 2222 3333 4444",
            f"FAHRSCHEIN . Gültig für eine Fahrt von Sa, {abfahrt} bis So, {ankunft} . Abfahrt am {abfahrt} um 20:10 Uhr"
            f" . Von MUSTERSTADT HBF . Nach BEISPIELDORF . Preis: {preis} Euro. . Inklusive Mehrwertsteuer: DE:7% 1,00 Euro."]


ZWEI_FAHRKARTEN = text_pdf(_fahrkarte("30.01.2027", "31.01.2027", "100,00", "9999 0000 1111 2222")
                           + _fahrkarte("05.02.2027", "06.02.2027", "50,00", "9999 0000 3333 4444"))


def test_399_zwei_fahrkarten_summe_einzelbetraege_kaufdatum_keine_gutschrift():
    a = lies(ZWEI_FAHRKARTEN, "fahrkarten.pdf", EIGENE)
    assert a.brutto == Decimal("150.00")
    assert a.positionen == [Decimal("100.00"), Decimal("50.00")]
    assert a.datum == "2026-10-02"  # Kauf, nicht der Reisetag
    assert a.art == "rechnung"


def test_399_eine_fahrkarte_preis_und_kaufdatum():
    a = lies(text_pdf(_fahrkarte("30.01.2027", "31.01.2027", "100,00", "9999 0000 1111 2222")), "f.pdf", EIGENE)
    assert a.brutto == Decimal("100.00") and a.positionen == [Decimal("100.00")] and a.datum == "2026-10-02"


def test_399_gesamtbetrag_geht_vor_preisen():
    a = _aus_text("\n".join(["Musterbahn", "Preis: 100,00 Euro", "Preis: 50,00 Euro", "Gesamtbetrag 150,00 €"]), EIGENE)
    assert a.brutto == Decimal("150.00") and a.positionen == []


def test_399_stempel_ohne_fahrschein_ist_kein_datum():
    a = _aus_text("\n".join(["Muster Werkstatt GmbH", "Auftrag 021026 10:19", "Datum: 03.04.2026", "Gesamt 119,00 €"]),
                  EIGENE)
    assert a.datum == "2026-04-03"


def test_399_stempel_nach_dem_reisetag_zaehlt_nicht():
    zeilen = _fahrkarte("30.09.2026", "01.10.2026", "100,00", "9999 0000 1111 2222")
    assert _aus_text("\n".join(zeilen), EIGENE).datum == "2026-09-30"


@pytest.mark.parametrize("kopf", ["Kein Umtausch/Storno", "kein Storno möglich", "Keine Stornierung"])
def test_399_ausgeschlossenes_storno_ist_keine_gutschrift(kopf):
    assert _aus_text(_text("Fahrschein " + kopf), EIGENE).art == "rechnung"


# #439: offener Vormonatsbetrag – der Rechnungsbetrag ist das Brutto, nicht der „zu zahlende Betrag“
VORMONAT = ["Musterfunk GmbH", "Rechnungsnummer 00999", "Zwischensumme Nettobetrag 33,61", "Umsatzsteuer 19 % 6,39",
            "Rechnungsbetrag 40,00", "Forderung aus Vormonat(en) bis 05.11. 35,00", "Zu zahlender Betrag 75,00",
            "Der Rechnungsbetrag in Höhe von 40,00 € wird am 19.11. abgebucht."]


def test_439_rechnungsbetrag_statt_zu_zahlendem_betrag():
    a = _aus_text("\n".join(VORMONAT), EIGENE)
    assert a.brutto == Decimal("40.00") and a.netto == Decimal("33.61") and a.steuer == Decimal("6.39")


def test_439_ohne_vormonat_bleibt_der_gesamtbetrag():
    text = "\n".join(["Musterfunk GmbH", "Rechnungsbetrag 40,00", "Zu zahlender Betrag 75,00"])
    assert _aus_text(text, EIGENE).brutto == Decimal("75.00")


# #443: Beschriftungen untereinander, die Beträge erst danach – Gesamtbetrag (Brutto) statt Zwischensumme
LADESAEULE = ["Musterstrom GmbH", "Quittung", "Ladekosten: 10,00 €", "Zwischensumme (Netto)", "Mehrwertsteuer (19%)",
              "Gesamtbetrag (Brutto)", "10,00 €", "1,90 €", "11,90 €"]


def test_443_beschriftungen_ueber_den_betraegen():
    a = _aus_text("\n".join(LADESAEULE), EIGENE)
    assert (a.brutto, a.netto, a.steuer) == (Decimal("11.90"), Decimal("10.00"), Decimal("1.90"))


def test_443_gleicher_aufbau_ohne_netto_zeile_bleibt_unveraendert():
    a = _aus_text("\n".join(["Musterstrom GmbH", "Quittung", "Gesamtbetrag (Brutto)", "11,90 €"]), EIGENE)
    assert a.brutto == Decimal("11.90")
