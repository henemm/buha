"""#358: Quittungsmail eines Zahlungsdienstleisters mit Nummer „#…“ und Download-Link ist selbst der Beleg (ADR-0022)
und gehört zur zeitlich passenden Zahlung des Monatsabos. Alle Mails, Namen, Nummern und Beträge erfunden."""

from email.message import EmailMessage

from belege import auslesen
from belege import erkennung as e
from belege.eingang import gmail
from belege.zuordnung import ordne_zu

REGELN = e.Regeln(empfaenger=["Muster GmbH"], private_karten=["1234"])
LINK = "https://dashboard.zahlung.example/receipts/payment/Xy12AbCd34EfGh56"


def _html(nummer: str, tag: str, betrag: str = "$5.00", kopfnummer: bool = True) -> str:
    """So setzt der Zahlungsdienstleister die Quittung: Kopf in einer Zeile, Beträge in Absätzen, Link zum Ansehen."""
    kopf = f" <span>Receipt #{nummer}</span>" if kopfnummer else ""
    return ("<html><body>"
            f"<p>Receipt from Notizwerk{kopf}</p>"
            f"<p>Amount paid</p><p>{betrag}</p>"
            f"<p>Date paid</p><p>{tag} at 9:44:41 AM EDT</p>"
            "<p>Payment method</p><p>- 5678</p>"
            "<p>Summary</p><ul><li>Notizwerk Sync monthly subscription : " + betrag + "</li>"
            "<li>Amount paid : " + betrag + "</li></ul>"
            "<p>If you have any questions, visit https://hilfe.notizwerk.example or contact us.</p>"
            f'<p>Something wrong with the email? <a href="{LINK}">View in browser</a></p>'
            "<p>You're receiving this email because you made a purchase at Notizwerk, which uses Zahlung Example "
            "to provide invoicing and payment processing.</p></body></html>")


def _eml(betreff: str, html: str, datum: str = "Mon, 19 Oct 2026 13:44:41 +0000") -> bytes:
    m = EmailMessage()
    m["From"] = "Notizwerk <receipts+acct_Beispiel@zahlung.example>"
    m["To"] = "buchhaltung@muster.example"
    m["Subject"], m["Date"], m["Message-ID"] = betreff, datum, "<358-1@zahlung.example>"
    m.set_content(html, subtype="html")
    return m.as_bytes()


def _urteil(betreff: str, html: str, bekannt: e.Bekannt | None = None):
    u = e.beurteile_mail(betreff, e.mail_text(_eml(betreff, html)), REGELN, bekannt or e.Bekannt())
    return u.art, u.grund


OKTOBER = ("Your Notizwerk receipt [#4821-3907]", _html("4821-3907", "October 19, 2026"))
NOVEMBER = ("Your Notizwerk receipt [#5932-1046]", _html("5932-1046", "November 18, 2026"))


def test_358_quittung_mit_raute_nummer_und_link_ist_beleg_im_mailtext():
    assert _urteil(*OKTOBER) == (e.BELEG, e.IM_MAILTEXT)


def test_358_nummer_nur_im_betreff_genuegt():
    betreff, _ = OKTOBER
    assert _urteil(betreff, _html("4821-3907", "October 19, 2026", kopfnummer=False)) == (e.BELEG, e.IM_MAILTEXT)


def test_358_ohne_betrag_bleibt_rechnung_per_link():
    betreff, _ = OKTOBER
    html = _html("4821-3907", "October 19, 2026").replace("$5.00", "fünf Dollar")
    assert _urteil(betreff, html) == (e.UNKLAR, e.PER_LINK)


def test_358_ohne_belegwort_im_betreff_bleibt_es_wie_bisher():
    """Keine Verschiebung: ohne Belegwort im Betreff zählt die „#“-Nummer nicht, die Mail bleibt kein Beleg."""
    assert _urteil("Your Notizwerk payment", OKTOBER[1]) == (e.KEIN_BELEG, e.OHNE_RECHNUNG)


def test_358_raute_nummer_schon_als_pdf_bekannt():
    bekannt = e.Bekannt()
    bekannt.rechnungen.add(e.normiert("4821-3907"))
    assert _urteil(*OKTOBER, bekannt=bekannt) == (e.KEIN_BELEG, e.SCHON_PDF)


def test_358_beurteile_ohne_anhang_nimmt_die_mail_ohne_linkabruf_auf(tmp_path):
    from belege.archiv import LokalesArchiv

    betreff, html = OKTOBER
    daten = _eml(betreff, html)
    fund = gmail.Fund("m1", gmail.MAIL_TEIL, "Mail_2026-10-19_Your_Notizwerk_receipt.eml", daten,
                      "2026-10-19T13:44:41+00:00", {"von": "receipts@zahlung.example", "betreff": betreff}, False,
                      e.mail_text(daten))
    abgerufen = []
    bericht = gmail.Bericht()
    aufnehmen = gmail.beurteile_ohne_anhang(fund, LokalesArchiv(tmp_path / "archiv"), REGELN, e.Bekannt(), bericht,
                                            set(), linkabruf=lambda url: abgerufen.append(url))
    assert aufnehmen == [fund] and bericht.unklar == [] and abgerufen == []


def test_358_angaben_aus_der_quittung():
    betreff, html = OKTOBER
    a = auslesen.lies(_eml(betreff, html), "Mail_2026-10-19_Your_Notizwerk_receipt.eml", REGELN)
    assert (a.art, a.aussteller, a.rechnungsnummer, a.datum, str(a.brutto), a.waehrung) == (
        "rechnung", "Notizwerk", "4821-3907", "2026-10-19", "5.00", "USD")


def _zahlung(fid: str, tag: str, cent: int) -> dict:
    return {"finom_id": fid, "datum": f"{tag}T09:00:00+00:00", "betrag": cent, "waehrung": "EUR",
            "status": "Completed", "gegenpartei": "NOTIZWERK", "zweck": ""}


def test_358_monatsabo_jede_quittung_zur_zeitlich_passenden_zahlung():
    """Zwei Monatsquittungen über je USD 5.00 und drei Kartenbuchungen desselben Anbieters (eine Kartenprüfung über 0 €):
    jede Quittung gehört zur Zahlung einen Tag später, nicht zu der des Vor- oder Folgemonats."""
    belege = [(sha, auslesen.lies(_eml(betreff, html, datum), "Mail.eml", REGELN))
              for sha, (betreff, html), datum in (("B-OKT", OKTOBER, "Mon, 19 Oct 2026 13:44:41 +0000"),
                                                  ("B-NOV", NOVEMBER, "Wed, 18 Nov 2026 22:47:00 +0000"))]
    zahlungen = [_zahlung("Z-PRUEF", "2026-10-19", 0), _zahlung("Z-OKT", "2026-10-20", -446),
                 _zahlung("Z-NOV", "2026-11-19", -456)]
    assert ordne_zu(zahlungen, belege, set()) == [("Z-NOV", "B-NOV", 456, "name"), ("Z-OKT", "B-OKT", 446, "name")]
