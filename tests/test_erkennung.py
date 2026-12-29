import pytest

from belege import erkennung as e
from belege.archiv import LokalesArchiv
from belege.eingang import gmail
from test_gmail import FakeGmail, b64, nachricht

REGELN = e.Regeln(empfaenger=["Muster GmbH"], private_karten=["1234"])
PDF = b"%PDF-1.7 "
RECHNUNG = "Lieferant AG\nMuster GmbH, Musterweg 1, 12345 Musterstadt\nRechnungsnummer: 4711\nSumme 119,00 €"
STRIPE = "Invoice\nInvoice number AB12 0001\nDate due May 1, 2027\nBill to\nMuster GmbH\n$19.00 due May 1, 2027"
QUITTUNG = "Receipt\nInvoice number AB12-0001\nReceipt number 1-2\nDate paid May 1, 2027\nBill to\nMuster GmbH\n$19.00 paid"
KAUFBELEG = "Muster GmbH\nAuftragsnummer: 123456789012\nRechnungsnummer: 2027123456789012\nBetrag 40,00 €\n"


def urteil(text, name="x.pdf", daten=PDF, bekannt=None, **kw):
    u = e.beurteile(name, daten, text, REGELN, bekannt or e.Bekannt(), **kw)
    return u.art, u.grund


@pytest.mark.parametrize("text", [
    RECHNUNG,
    STRIPE,
    "Reçu\nNuméro de reçu : INV001\nProduits et services\nMontant total 10,00 € payé par carte",
    "Invoice No: 2027-01 for Muster GmbH\nUnit Price (EUR) Amount (EUR)\nService 100.00 100.00",
    "Ladepunkt-ID: 1 Lade-ID: 10000 kWh geladen: 20,0\nGesamtsumme 12,00 € inkl. Steuer",
    "Rechnungsnummer: 9\nJahresabschluss 2026 für Muster GmbH erstellt\nBetrag 1.200,00 EUR netto",
])
def test_beleg(text):
    assert urteil(text)[0] == e.BELEG


def test_dateiname_zaehlt_als_merkmal():
    text = "Thanks for your purchase! Account billed: Muster GmbH\nTotal $20.00 USD, charged to Visa"
    assert urteil(text, "receipt-2027-01.pdf")[0] == e.BELEG
    assert urteil(text, "anhang.pdf")[0] == e.KEIN_BELEG


@pytest.mark.parametrize("text, grund", [
    ("", "Scan ohne lesbaren Text"),
    ("Jahresabschluss zum 31. Dezember 2026 der Muster GmbH, Bilanz und Rechnung", "Abschluss, Vertrag oder Kontoauszug"),
    (STRIPE.replace("Muster GmbH", "Andere GmbH"), "anderer Rechnungsempfänger"),
    ("Hallo, die Stornierung der Bestellung 100000 an Muster GmbH ist bestätigt.", "Stornierung"),
    ("Rechnung an die Muster GmbH folgt in Kürze per Post an die bekannte Anschrift.", "Belegmerkmal ohne Betrag"),
])
def test_unklar(text, grund):
    assert urteil(text) == (e.UNKLAR, grund)


@pytest.mark.parametrize("karte", ["400000XXXXXX1234", "Visa •••• 1234", "Visa **** 1234", "Visa - 1234"])
def test_private_karte(karte):
    assert urteil(f"{RECHNUNG}\nKarte {karte}") == (e.KEIN_BELEG, "mit privater Karte bezahlt")


def test_ausnahme_von_der_kartenregel():
    regeln = e.Regeln(["Muster GmbH"], ["1234"], karten_ausnahmen=["Muster Developer Program"])
    text = RECHNUNG + "\nMuster Developer\nProgram\nVisa •••• 1234"
    assert e.beurteile("x.pdf", PDF, text, regeln, e.Bekannt()).art == e.BELEG
    anderes = text.replace("Developer", "Musik")
    assert e.beurteile("x.pdf", PDF, anderes, regeln, e.Bekannt()).art == e.KEIN_BELEG


def test_vier_ziffern_allein_sind_keine_karte():
    assert urteil(RECHNUNG + "\nKundennummer 1234\nTelefon 030 1234")[0] == e.BELEG


def test_zahlungsbestaetigung_nur_mit_rechnung_auslassen():
    assert urteil(QUITTUNG)[0] == e.BELEG
    bekannt = e.Bekannt()
    e.merke(bekannt, QUITTUNG, REGELN)  # verweist nur, ist selbst keine Rechnung
    assert urteil(QUITTUNG, bekannt=bekannt)[0] == e.BELEG
    e.merke(bekannt, STRIPE, REGELN)
    assert urteil(QUITTUNG, bekannt=bekannt)[0] == e.KEIN_BELEG


def test_fahrschein():
    text = "Online-Ticket, bitte bei der Kontrolle vorzeigen. Gültig am 17.06.2027 in 2. Klasse"
    name = "Ticket_123456789012_17.06.2027.pdf"
    assert urteil(text, name) == (e.UNKLAR, "Fahrschein ohne Kaufbeleg")
    bekannt = e.Bekannt()
    e.merke(bekannt, KAUFBELEG, REGELN)
    assert urteil(text, name, bekannt=bekannt) == (e.KEIN_BELEG, "Fahrschein, Kaufbeleg vorhanden")


def test_bilder(scan_jpg):
    assert urteil("", "beleg.jpg", scan_jpg)[0] == e.UNKLAR
    assert urteil("", "image001.jpg", scan_jpg)[0] == e.KEIN_BELEG
    assert urteil("", "4ab711e71a2081aad87709f80fc13cce.png", scan_jpg)[0] == e.KEIN_BELEG
    assert urteil("", "banner.jpg", scan_jpg, massenmail=True)[0] == e.KEIN_BELEG


def test_bestand(tmp_path, einfaches_pdf):
    (tmp_path / "a.pdf").write_bytes(einfaches_pdf)
    bekannt = e.lies_bestand(tmp_path, REGELN)
    assert urteil("", daten=einfaches_pdf, bekannt=bekannt) == (e.KEIN_BELEG, "liegt schon in DATEV")
    with pytest.raises(FileNotFoundError):
        e.lies_bestand(tmp_path / "fehlt", REGELN)


def test_import_mit_regeln(tmp_path, monkeypatch):
    """Die Quittung kommt vor der Rechnung an und wird trotzdem als Doppel erkannt."""
    texte = {PDF + b"Q": QUITTUNG, PDF + b"R": STRIPE, PDF + b"S": ""}
    monkeypatch.setattr(e, "pdf_text", texte.__getitem__)

    def mail(name, daten):
        return nachricht(name, [{"partId": "1", "mimeType": "application/pdf", "filename": name,
                                 "body": {"data": b64(daten)}}])

    service = FakeGmail({"m1": mail("q.pdf", PDF + b"Q"), "m2": mail("r.pdf", PDF + b"R"),
                         "m3": mail("scan.pdf", PDF + b"S"), "m4": mail("scan.pdf", PDF + b"S")}, {})
    b = gmail.importiere(service, LokalesArchiv(tmp_path), suche="x", seit=None, endungen=["pdf"],
                         min_bildgroesse_kb=30, index_pfad=None, regeln=REGELN)
    assert [x.dateiname for x in b.neu] == ["r.pdf"]
    assert [x[1] for x in b.uebersprungen] == ["q.pdf"]
    assert [(f.dateiname, g) for f, g in b.unklar] == [("scan.pdf", "Scan ohne lesbaren Text")]


# ==== #9: Barbeleg erkennen (docs/specs/fast/barbeleg-erkennen.md) =================================================

@pytest.mark.parametrize("text", [
    "Café Erfunden, 3,50 €, 7 %, Bar bezahlt",  # AC-1
    "Zahlungsart: Bar",
    "Zahlungsweise: Barzahlung",
    "Betrag bar erhalten",
    "Summe 3,50 €\nBezahlt in bar",  # Festlegungen: weitere Muster
    "Summe 3,50 €\nbezahlt per Bar",
    "Summe 3,50 €\nBar beglichen",
    "Zahlungsmethode: Bar",
    "Zahlungsform: Barzahlung",
    "Zahlung: Bar",
    "Summe 3,50 €\nBarzahlung\nVielen Dank für Ihren Besuch",
    "BAR BEZAHLT",
    "Zahlungsart: Bar\r\n",  # Adversary F005: Zeilenenden aus Windows (CRLF) und altem Mac (CR)
    "Zahlungsart: Barzahlung\r\n",
    "Total 5\r\nBarzahlung\r\n",
    "Zahlungsart: Bar\r",
    "Zahlart: Bar",  # Tech-Lead-Entscheidung: „Zahlart“ als weiterer Feldname
    "Kassenbeleg-V1;Beleg^0.00_0.00_0.00_0.00_2.50^2.50:Bar;Kasse1;2026-01-05T10:00:00",  # #37: Prüfcode, Bar
    "Kassenbeleg-V1;Beleg^0.00_0.00_0.00_0.00_7.50^2.50:Bar_5.00:Unbar;Kasse1",  # Mischzahlung: Bar-Anteil
    "Kassenbeleg-V1;Beleg^0.00_0.00_0.00_0.00_7.50^5.00:Unbar_2.50:Bar;Kasse1",
    "Summe 2,50 €\nkassenbeleg-v1;Beleg^0.00_0.00_0.00_0.00_2,50^2,50:Bar;Kasse1",
])
def test_bar_9_ac1_barbeleg(text):
    assert e.bar_bezahlt(text) is True


@pytest.mark.parametrize("text", [
    "Barcode 4006381333931",  # AC-2
    "Überweisung oder Barzahlung möglich",
    "Barzahlung nicht möglich",
    "bargeldlos",
    RECHNUNG,
    "Ansprechpartnerin Barbara Erfunden\nSumme 3,50 €",  # Festlegungen: Wortteile und Verneinung
    "Summe 3,50 €\nZahlung bargeldlos per Karte",
    "Summe 3,50 €\nnicht bar",
    "",
    "Zahlungsart: Barzahlung nicht möglich",  # Adversary F001: hinter dem Feldwert nur Zeilenende oder Satzzeichen
    "Zahlungsart: Bar oder Überweisung",
    "Zahlungsart: Bar-Code",
    "Summe 3,50 €\nÜberweisung oder\nBarzahlung",  # F002: Barzahlung als Auswahl, nicht als Zahlungsart
    "Zahlungsarten:\nBarzahlung\nÜberweisung",
    "Summe 3,50 €\nnicht\nbar bezahlt",  # F003: Verneinung
    "Summe 3,50 €\nnicht in bar bezahlt",
    "Summe 3,50 €\nbezahlt in bar nicht möglich",
    "Der Betrag kann bar bezahlt werden",  # F004: Angebot, keine Zahlung
    "Bar (EUR) 5,00",  # Tech-Lead-Entscheidung: Kassenzeile ohne Feldnamen bleibt bewusst kein Treffer
    "Bar 5,00",
    "Kassenbeleg-V1;Beleg^0.00_0.00_0.00_0.00_2.50^2.50:Unbar;Kasse1;2026-01-05T10:00:00",  # #37: Karte, nicht bar
    "Kassenbeleg-V1;Beleg^0.00_0.00_0.00_0.00_7.50^5.00:Unbar_2.50:Unbar;Kasse1",
    "Kassenbeleg-V1;Beleg^0.00_0.00_0.00_0.00_2.50^2.50:Barzahlung;Kasse1",
    "Beleg^0.00_0.00_0.00_0.00_2.50^2.50:Bar;Kasse1",  # ohne Kassenbeleg-Kennung kein Treffer
])
def test_bar_9_ac2_kein_barbeleg(text):
    assert e.bar_bezahlt(text) is False


# ==== #154: Rechnung im Mailtext (docs/specs/fast/mailtext-belege.md) ============================================
# Alle Mails erfunden. beurteile_mail(betreff, text, regeln, bekannt, *, massenmail=False) -> Urteil

MAIL_RECHNUNG = ("Ihre Rechnung Nr. 12345",
                 "Guten Tag,\nvielen Dank für Ihren Einkauf bei der Lieferant AG.\n"
                 "Rechnungsnummer 12345\nBetrag 19,99 €\nMuster GmbH\n")
MAIL_WERBUNG = ("Rechnung", "Nur diese Woche: 20 % Rabatt auf alles!\nJetzt bestellen ab 9,99 €.\n"
                            "Newsletter abbestellen: https://lieferant.example/abmelden\n")
MAIL_LINK = ("Ihre Rechnung steht bereit",
             "Guten Tag,\nIhre Rechnung für Januar steht in Ihrem Kundenkonto bereit:\n"
             "https://portal.lieferant.example/rechnungen/abc123\nViele Grüße\nIhre Lieferant AG\n")
MAIL_VERSAND = ("Ihre Bestellung ist unterwegs",
                "Guten Tag,\nIhre Bestellung wurde heute versandt.\nDie Rechnung erhalten Sie mit der Lieferung.\n")
PDF_12345 = "Lieferant AG\nMuster GmbH\nRechnungsnummer: 12345\nSumme 19,99 €"


def mail_urteil(betreff, text, bekannt=None, massenmail=False):
    u = e.beurteile_mail(betreff, text, REGELN, bekannt or e.Bekannt(), massenmail=massenmail)
    return u.art, u.grund


def _pdf_bekannt():
    bekannt = e.Bekannt()
    e.merke(bekannt, PDF_12345, REGELN)  # dieselbe Rechnung kam schon als PDF
    return bekannt


def test_154_ac1_rechnung_im_mailtext_ist_beleg():
    assert mail_urteil(*MAIL_RECHNUNG)[0] == e.BELEG


def test_154_ac2_massenmail_mit_belegwort_ist_unklar():
    art, grund = mail_urteil(*MAIL_WERBUNG, massenmail=True)
    assert art == e.UNKLAR and grund


def test_154_ac3_rechnung_nur_per_link():
    assert mail_urteil(*MAIL_LINK) == (e.UNKLAR, "Rechnung per Link, nicht geladen")


def test_154_ac4_belegwort_nur_im_text_ohne_nummer_und_betrag():
    assert mail_urteil(*MAIL_VERSAND)[0] == e.KEIN_BELEG


def test_154_ac5_rechnungsnummer_schon_als_pdf_bekannt():
    assert mail_urteil(*MAIL_RECHNUNG, bekannt=_pdf_bekannt())[0] == e.KEIN_BELEG


def test_154_festlegungen_werbewort_privat_fremder_empfaenger():
    betreff, text = MAIL_RECHNUNG
    assert mail_urteil(betreff, text + "Unser Angebot: 10 % Rabatt auf Ihre nächste Bestellung\n")[0] != e.BELEG
    assert mail_urteil(betreff, text + "Bezahlt mit Visa •••• 1234\n")[0] == e.KEIN_BELEG  # privat bezahlt
    fremd = text.replace("Muster GmbH", "Rechnung an: Andere GmbH")
    assert mail_urteil(betreff, fremd)[0] == e.UNKLAR


def test_154_ac11_messsatz_ohne_fehlentscheidung():
    """Regel-Spalte des erfundenen Messsatzes: jedes Urteil muss stimmen."""
    messsatz = [
        (MAIL_RECHNUNG, {}, e.BELEG),
        (MAIL_WERBUNG, {"massenmail": True}, e.UNKLAR),
        (MAIL_LINK, {}, e.UNKLAR),
        (MAIL_VERSAND, {}, e.KEIN_BELEG),
        (MAIL_RECHNUNG, {"bekannt": _pdf_bekannt()}, e.KEIN_BELEG),
    ]
    falsch = [(mail[0], soll, art) for mail, kw, soll in messsatz
              if (art := mail_urteil(*mail, **kw)[0]) != soll]
    assert falsch == []


# ==== #203: Zahlungen an Finanzbehörden (docs/specs/fast/finanzamt-regel.md) ======================================

ZWECK_203 = "Steuernummer 12/345/67890 Umsatzsteuer 3. Quartal"


@pytest.mark.parametrize("gegenpartei", [
    "Finanzamt Musterstadt", "Finanzkasse Beispielburg", "Bundeszentralamt für Steuern", "Steuerkasse Muster",
    "Steuerverwaltung Beispiel",
    "FINANZAMT MUSTERSTADT", "finanzkasse beispielburg", "Bundeszentralamt fuer Steuern", "Kasse Finanzamt Beispielburg",
])
def test_203_ac1_name_einer_finanzbehoerde(gegenpartei):
    assert e.finanzbehoerde(gegenpartei, "") is True
    assert e.finanzbehoerde(gegenpartei, "Vorauszahlung") is True


@pytest.mark.parametrize("zweck", [ZWECK_203, ZWECK_203.replace("Umsatzsteuer", "Lohnsteuer"),
                                   "STNR 12/345/67890 USt Okt.", "St.-Nr. 123/456/78901 Körperschaftsteuer 2026",
                                   "steuernr 12/345/67890 koerperschaftsteuer"])
def test_203_ac2_zweck_mit_steuernummer_und_steuerart(zweck):
    assert e.finanzbehoerde("Muster Landeskasse", zweck) is True


@pytest.mark.parametrize("zweck", ["Steuernummer 12/345/67890 3. Quartal", "Umsatzsteuer 3. Quartal", "Lohnsteuer November",
                                   "Steuernummer 12/34 Umsatzsteuer", ""])
def test_203_ac2_steuernummer_oder_steuerart_allein_genuegt_nicht(zweck):
    assert e.finanzbehoerde("Muster Landeskasse", zweck) is False


@pytest.mark.parametrize("gegenpartei, zweck", [
    ("Muster Steuerberatung GmbH", ""),
    ("Muster Steuerberatung GmbH", "Steuernummer 12/345/67890 Umsatzsteuer"),
    ("Steuer-Soft GmbH", ""),
    ("Finanzierung Beispiel AG", ""),
    ("Beispiel Lohnsteuerhilfeverein", ""),
    ("Beispiel Lohnsteuerhilfeverein", "Steuernummer 12/345/67890 Lohnsteuer"),
    ("Steuerkanzlei Muster", ZWECK_203),
    ("Steuerbüro Beispielburg", ZWECK_203),
    ("Muster Steuerberater Finanzamt-Service", ""),
])
def test_203_ac3_keine_finanzbehoerde(gegenpartei, zweck):
    assert e.finanzbehoerde(gegenpartei, zweck) is False


# ==== #252: DATEV-Bestand zwischenspeichern (Spec docs/specs/eingang/beleg-pruefen.md, AC-15) ====================

def _bestand_pdf(nummer: str) -> bytes:
    from conftest import text_pdf

    return text_pdf(["Beispiel Hosting GmbH", "Rechnung", f"Rechnungsnummer: {nummer}", "Rechnungsdatum: 01.10.2026",
                     "Leistung: Webhosting Oktober fuer die Muster GmbH", "Gesamtbetrag 12,00 EUR"])


def test_252_ac15_bestand_nur_einmal_gelesen_und_nach_aenderung_neu(tmp_path, monkeypatch):
    # GIVEN ein Bestandsordner mit zwei erfundenen PDFs
    # WHEN zweimal nachgefragt wird, ohne dass sich der Ordner ändert, dann eine dritte Datei dazukommt
    # THEN liest nur der erste und der dritte Aufruf den Bestand, und der dritte kennt die neue Datei
    import hashlib

    ordner = tmp_path / "bestand"
    (ordner / "2026").mkdir(parents=True)
    (ordner / "a.pdf").write_bytes(_bestand_pdf("RE-B-0001"))
    (ordner / "2026" / "b.pdf").write_bytes(_bestand_pdf("RE-B-0002"))
    gelesen = []
    echt = e.lies_bestand
    monkeypatch.setattr(e, "lies_bestand", lambda o, r: gelesen.append(o) or echt(o, r))
    erstes = e.bestand_zwischengespeichert(ordner, REGELN)
    zweites = e.bestand_zwischengespeichert(ordner, REGELN)
    assert len(gelesen) == 1 and zweites == erstes and len(erstes.hashes) == 2
    neu = _bestand_pdf("RE-B-0003")
    (ordner / "2026" / "c.pdf").write_bytes(neu)
    drittes = e.bestand_zwischengespeichert(ordner, REGELN)
    assert len(gelesen) == 2 and hashlib.sha256(neu).hexdigest() in drittes.hashes
    assert e.bestand_zwischengespeichert(ordner, REGELN) == drittes and len(gelesen) == 2


def test_252_ac15_zweiter_aufruf_liest_keine_inhalte(tmp_path, monkeypatch):
    from pathlib import Path

    ordner = tmp_path / "bestand"
    ordner.mkdir()
    (ordner / "a.pdf").write_bytes(_bestand_pdf("RE-B-0011"))
    e.bestand_zwischengespeichert(ordner, REGELN)
    gelesen = []
    echt = Path.read_bytes
    monkeypatch.setattr(Path, "read_bytes", lambda p: gelesen.append(p) or echt(p))
    e.bestand_zwischengespeichert(ordner, REGELN)
    assert gelesen == []


def test_252_ac15_geaenderte_datei_gleicher_groesse_wird_neu_gelesen(tmp_path):
    import hashlib
    import os

    ordner = tmp_path / "bestand"
    ordner.mkdir()
    datei = ordner / "a.pdf"
    datei.write_bytes(_bestand_pdf("RE-B-0021"))
    e.bestand_zwischengespeichert(ordner, REGELN)
    neu = _bestand_pdf("RE-B-0022")
    datei.write_bytes(neu)
    st = datei.stat()
    os.utime(datei, ns=(st.st_atime_ns, st.st_mtime_ns + 1_000_000))
    assert hashlib.sha256(neu).hexdigest() in e.bestand_zwischengespeichert(ordner, REGELN).hashes


def test_252_ac15_fehlender_ordner_wie_lies_bestand(tmp_path):
    with pytest.raises(FileNotFoundError):
        e.bestand_zwischengespeichert(tmp_path / "fehlt", REGELN)


# ==== #235: Rechnung hinter einem Link (docs/specs/fast/rechnung-per-link-laden.md) ================================
# Alle Mails und Adressen erfunden.

def test_235_ac4_gespraechsmail_mit_signaturlinks_ist_nicht_per_link():
    text = ("Hallo Frau Muster,\ndanke für Ihre Rückmeldung zur Rechnung, wir melden uns morgen.\n"
            "Mit freundlichen Grüßen\nMax Beispiel\nLieferant AG\nhttps://www.lieferant.example\n"
            "https://www.lieferant.example/impressum\nhttps://www.linkedin.example/in/max-beispiel\n"
            "https://social.example/@lieferant\n")
    assert mail_urteil("Re: Ihre Rechnung vom Januar", text) == (e.UNKLAR, "Belegwort ohne Betrag oder Nummer")


def test_235_ac3_nur_abbestell_einstellungs_und_trackinglinks():
    text = ("Ihre Rechnung steht bereit.\n"
            "Abbestellen: https://lieferant.example/rechnung/unsubscribe?u=1\n"
            "Einstellungen: https://lieferant.example/einstellungen?beleg=1\n"
            "https://mail.lieferant.example/ls/click?upn=rechnung-pdf\n")
    assert mail_urteil("Ihre Rechnung", text) == (e.UNKLAR, "Belegwort ohne Betrag oder Nummer")


def test_235_rechnungslink_steht_vor_dem_grund_per_link():
    text = "Ihre Quittung: https://api.lieferant.example/receipts/abc/download\n"
    assert mail_urteil("Ihre Quittung", text) == (e.UNKLAR, "Rechnung per Link, nicht geladen")


@pytest.mark.parametrize("url", [
    "https://lieferant.example/rechnung/abbestellen",
    "https://lieferant.example/receipt/abmelden",
    "https://lieferant.example/invoice?optout=1",
    "https://lieferant.example/invoice/opt-out",
    "https://lieferant.example/newsletter/rechnung.pdf",
    "https://lieferant.example/notification/receipt",
    "https://lieferant.example/preferences?invoice=1",
    "https://lieferant.example/einstellungen/beleg",
    "https://lieferant.example/lnk/rechnung",
    "https://mail.lieferant.example/wf/click?upn=invoice",
    "https://mail.lieferant.example/ls/click?upn=invoice",
    "https://lieferant.example/click/rechnung.pdf",
    "https://lieferant.example/track/rechnung.pdf",
    "https://lieferant.example/tracking/receipt",
    "http://lieferant.example/rechnung.pdf",  # nur https
    "https://rechnung.lieferant.example/",  # das Wort nur im Namen, nicht in Pfad oder Abfrage
    "https://lieferant.example/kontakt",
], ids=lambda u: u.split("example", 1)[1] or u)
def test_235_kein_rechnungslink(url):
    assert e.rechnungslinks(f"Text {url} Text") == []


def test_235_rechnungslinks_hoechstens_drei_in_textreihenfolge_ohne_doppel():
    text = ("Ihre Rechnung: https://portal.lieferant.example/rechnungen/abc123.\n"
            "Nochmal: https://portal.lieferant.example/rechnungen/abc123\n"
            "Newsletter: https://lieferant.example/newsletter/invoice\n"
            "Quittung <https://api.lieferant.example/receipts/abc/download>\n"
            "PDF: https://dateien.lieferant.example/x?format=pdf\n"
            "Beleg: https://lieferant.example/beleg/4\n")
    assert e.rechnungslinks(text) == [
        "https://portal.lieferant.example/rechnungen/abc123",
        "https://api.lieferant.example/receipts/abc/download",
        "https://dateien.lieferant.example/x?format=pdf",
    ]


# ==== #350: Bestell- oder Transaktionsnummer (docs/specs/fast/bestaetigungsmail-als-beleg.md) =======================
# Erfundene Bestätigungsmail ohne Belegwort im Betreff; die Werte stehen jeweils auf der Folgezeile.
BESTAETIGUNG_350 = ("Domain Beispiel Ltd\nOrder Summary\nOrder Number:\n\nDB-2026-0310\nTransaction ID\nTX9876543\n"
                    "Date: 10.03.2026\nDomain renewal example.test, 1 year\nTotal: 12,34 EUR\n")


def test_350_ac1_bestellnummer_auf_der_folgezeile_beide_nummern():
    assert [m[1] for m in e.BESTELLNUMMER.finditer(BESTAETIGUNG_350)] == ["DB-2026-0310", "TX9876543"]


@pytest.mark.parametrize("text, nummer", [
    ("Order Number: DB-1", "DB-1"),
    ("Order No. 4711", "4711"),
    ("Order ID A1B2", "A1B2"),
    ("Transaction Number: 2026/77", "2026/77"),
    ("Transaction No 99", "99"),
    ("Bestellnummer: 12345", "12345"),
    ("Bestell-Nr. B-77", "B-77"),
    ("Auftragsnummer 2026-1", "2026-1"),
    ("Auftrags-Nr.: A9", "A9"),
    ("Transaktionsnummer:\n  T-42", "T-42"),
])
def test_350_ac1_bestellnummer_deutsch_und_englisch(text, nummer):
    assert e.BESTELLNUMMER.search(text)[1] == nummer


@pytest.mark.parametrize("text", [
    "Order Number: siehe unten\nDatum folgt",  # Wert ohne Ziffer
    "Bestellung vom 10.03.2026 erhalten",  # kein Nummernwort
    "Transaction ID:\n\n",  # kein Wert
])
def test_350_ac1_ohne_nummer(text):
    assert e.BESTELLNUMMER.search(text) is None


def test_350_ac1_mail_nummer_und_urteil_unveraendert():
    assert e.MAIL_NUMMER.search(BESTAETIGUNG_350) is None
    u = e.beurteile_mail("Order Summary", BESTAETIGUNG_350, REGELN, e.Bekannt())
    assert (u.art, u.grund) == (e.KEIN_BELEG, "keine Rechnung im Mailtext") and u.grund == e.OHNE_RECHNUNG


def test_350_gruende_als_konstanten_im_alten_wortlaut():
    assert (e.OHNE_RECHNUNG, e.OHNE_BELEGWORT, e.OHNE_ANGABEN, e.PER_LINK) == (
        "keine Rechnung im Mailtext", "Rechnungsangaben ohne Belegwort im Betreff", "Belegwort ohne Betrag oder Nummer",
        "Rechnung per Link, nicht geladen")
    assert e.LOCKERBAR == {e.OHNE_RECHNUNG, e.OHNE_BELEGWORT, e.OHNE_ANGABEN, e.PER_LINK}
    assert e.BESTAETIGUNG == "Bestätigung einer genannten Belegquelle"


@pytest.mark.parametrize("text", ["Order Note5", "Order Notes: A1", "Transaction Identifier 77", "Bestellnummern 12"])
def test_350_f002_nach_dem_schluesselwort_kein_buchstabe(text):
    assert e.BESTELLNUMMER.search(text) is None


@pytest.mark.parametrize("text, nummer", [("Order No.: 123", "123"), ("Bestell-Nr. AB-12", "AB-12")])
def test_350_f002_kurzformen_treffen_weiter(text, nummer):
    assert e.BESTELLNUMMER.search(text)[1] == nummer


# #350 AC-7: echte Mails kommen mit Zeilenende CRLF und geschütztem Leerzeichen; der Wert auf der Folgezeile zählt
# trotzdem (am Server nachgestellt, Werte erfunden)
@pytest.mark.parametrize("text, nummern", [
    ("Order Number\r\n123456789\r\nTransaction ID\r\n987654321\r\n", ["123456789", "987654321"]),
    ("Order Number:\r\n\r\nDB-2026-0310\r\n", ["DB-2026-0310"]),
    ("Order Number:\u00a0DB-1\r\n", ["DB-1"]),
    ("Transaction ID\u00a0\r\n  TX-7\r\n", ["TX-7"]),
])
def test_350_ac7_bestellnummer_mit_crlf_und_geschuetztem_leerzeichen(text, nummern):
    assert [m[1] for m in e.BESTELLNUMMER.finditer(text)] == nummern


@pytest.mark.parametrize("text", ["Transaction ID:\r\n\r\n", "Order Number\r\nN/A\r\n", "Order Number\r\n\r\nsiehe unten 5\r\n"])
def test_350_ac7_ohne_nummer_auch_mit_crlf(text):
    assert e.BESTELLNUMMER.search(text) is None


# ==== #425: Link-Muster von Ladesäulen- und Zahlungsdienst-Quittungen (erfunden) =====================================

@pytest.mark.parametrize("url", [
    "https://api.ladesaeule.example/wallet/receipts/0b7c1e2a-1111-4222-8333-444455556666/download",
    "https://dashboard.zahlungsdienst.example/receipts/payment/CAcQARoXChVhY2N0X0FiQzEyMw",
], ids=["ladesaeule", "zahlungsdienst"])
def test_425_quittungslinks_werden_erkannt(url):
    assert e.rechnungslinks(f"Quittung herunterladen:\n{url}\n") == [url]
