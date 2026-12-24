from belege.formate import erkenne


def test_zugferd_en16931(zugferd_pdf):
    e = erkenne(zugferd_pdf, "rechnung.pdf")
    assert e.format == "zugferd"
    assert e.syntax == "CII"
    assert e.profil == "EN 16931"
    assert e.gilt_als_e_rechnung
    assert e.rechnungsnummer == "RE-2027-001"
    assert e.datum == "20270105"
    assert e.verkaeufer == "Beispiel Lieferant GmbH"
    assert (e.brutto, e.waehrung) == ("119.00", "EUR")


def test_basic_wl_ist_keine_e_rechnung(basicwl_pdf):
    e = erkenne(basicwl_pdf, "rechnung.pdf")
    assert e.format == "zugferd"
    assert e.profil == "BASIC WL"
    assert not e.gilt_als_e_rechnung


def test_xrechnung_ubl(ubl_xml):
    e = erkenne(ubl_xml, "rechnung.xml")
    assert e.format == "e-rechnung-xml"
    assert e.syntax == "UBL"
    assert e.profil == "XRechnung"
    assert e.gilt_als_e_rechnung
    assert e.verkaeufer == "Hosting AG"
    assert e.brutto == "23.80"


def test_reines_pdf(einfaches_pdf):
    e = erkenne(einfaches_pdf, "beleg.pdf")
    assert e.format == "pdf"
    assert not e.gilt_als_e_rechnung


def test_bilder(scan_jpg, logo_png):
    assert erkenne(scan_jpg, "scan.jpg").format == "bild"
    assert erkenne(logo_png, "logo.png").mime == "image/png"


def test_boeswilliges_xml_wird_abgewiesen():
    xxe = b"""<?xml version="1.0"?>
<!DOCTYPE r [<!ENTITY x SYSTEM "file:///etc/passwd">]><r>&x;</r>"""
    e = erkenne(xxe, "x.xml")
    assert e.format == "xml"
    assert e.fehler


def test_kaputtes_pdf():
    e = erkenne(b"%PDF-1.7 kaputt", "x.pdf")
    assert e.format == "pdf"
    assert e.fehler
