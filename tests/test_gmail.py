import base64
import email
import email.policy
import re
from datetime import date
from email.message import EmailMessage

from belege.archiv import LokalesArchiv, dokument_schluessel
from belege.eingang import gmail
from belege.erkennung import Regeln


def b64(daten: bytes) -> str:
    return base64.urlsafe_b64encode(daten).decode().rstrip("=")


class Ausfuehrbar:
    def __init__(self, wert):
        self.wert = wert

    def execute(self, num_retries=0):
        assert num_retries >= 6, "ohne Wiederholung bricht der Lauf am Abfragelimit ab"
        return self.wert


class FakeGmail:
    """Bildet die paar Aufrufe der Gmail-API nach, die das Programm nutzt."""

    def __init__(self, nachrichten: dict, anhaenge: dict, seitengroesse: int = 1, rohmails: dict | None = None):
        self.nachrichten = nachrichten
        self.anhaenge_daten = anhaenge
        self.seitengroesse = seitengroesse
        self.rohmails = rohmails or {}  # #154: Mail-Kennung → ganze Mail (format="raw")
        self.suchen = []

    def users(self):
        return self

    def messages(self):
        return self

    def attachments(self):
        return self

    def list(self, userId, q, pageToken=None):
        self.suchen.append(q)
        ids = self._treffer(q)
        # #154: wie Gmail nur die Mails mit bzw. ohne Anhang, wenn die Suche danach fragt
        if "-has:attachment" in q:
            ids = [i for i in ids if not _hat_anhang(self.nachrichten[i].get("payload", {}))]
        elif "has:attachment" in q:
            ids = [i for i in ids if _hat_anhang(self.nachrichten[i].get("payload", {}))]
        start = int(pageToken or 0)
        teil = ids[start : start + self.seitengroesse]
        antwort = {"messages": [{"id": i} for i in teil]}
        if start + self.seitengroesse < len(ids):
            antwort["nextPageToken"] = str(start + self.seitengroesse)
        return Ausfuehrbar(antwort)

    def get(self, userId, id, format=None, messageId=None):
        if messageId is not None:  # attachments().get
            return Ausfuehrbar({"data": b64(self.anhaenge_daten[(messageId, id)])})
        if id not in self.nachrichten:  # gelöschte Mail: Gmail antwortet mit 404
            import httplib2
            from googleapiclient.errors import HttpError

            raise HttpError(httplib2.Response({"status": 404}), b"Mail nicht gefunden")
        if format == "raw":  # ohne hinterlegte Rohform: Antwort ohne "raw"
            antwort = {"id": id, "internalDate": self.nachrichten[id]["internalDate"]}
            if id in self.rohmails:
                antwort["raw"] = b64(self.rohmails[id])
            return Ausfuehrbar(antwort)
        return Ausfuehrbar(self.nachrichten[id])


    def _treffer(self, q) -> list:
        return sorted(self.nachrichten)


class SuchGmail(FakeGmail):
    """#173: wie Gmail nur die Mails, auf die die Suche passt. Gesucht wird in Absender, Betreff, Anhängen (als Text) und
    der Rohform; Begriffe in Anführungszeichen müssen alle vorkommen (ohne Groß- und Kleinschreibung), `OR` trennt
    Alternativen. Zeitangaben (after:, before:) prüft die Attrappe nicht. Eine Suche ohne Begriff in Anführungszeichen
    trifft nichts."""

    def _treffer(self, q) -> list:
        alternativen = [re.findall(r'"([^"]+)"', teil) for teil in re.split(r"\s+OR\s+|[{}]", q)]
        alternativen = [a for a in alternativen if a]
        return [i for i in sorted(self.nachrichten)
                if any(all(b.lower() in self._text(i) for b in a) for a in alternativen)]

    def _text(self, mid) -> str:
        n = self.nachrichten[mid]
        teile = [h.get("value") or "" for h in n.get("payload", {}).get("headers", [])]

        def daten(teil):
            if teil.get("body", {}).get("data"):
                teile.append(gmail._b64(teil["body"]["data"]).decode("latin-1"))
            for t in teil.get("parts", []) or []:
                daten(t)
        daten(n.get("payload", {}))
        if mid in self.rohmails:
            mail = email.message_from_bytes(self.rohmails[mid], policy=email.policy.default)
            teile.append((mail.get_body(("plain", "html")) or mail).get_content())
        return "\n".join(teile).lower()


def _hat_anhang(teil: dict) -> bool:
    if teil.get("filename"):
        return True
    return any(_hat_anhang(t) for t in teil.get("parts", []) or [])


def nachricht(betreff, teile, ms="1798761600000"):
    return {
        "internalDate": ms,
        "payload": {
            "mimeType": "multipart/mixed",
            "headers": [
                {"name": "From", "value": "rechnung@lieferant.example"},
                {"name": "Subject", "value": betreff},
                {"name": "Date", "value": "Fri, 1 Jan 2027 10:00:00 +0100"},
            ],
            "parts": teile,
        },
    }


def test_import(tmp_path, zugferd_pdf, logo_png, einfaches_pdf):
    weitergeleitet = {
        "partId": "2",
        "mimeType": "message/rfc822",
        "filename": "",
        "body": {},
        "parts": [
            {"partId": "2.1", "mimeType": "application/pdf", "filename": "alt.pdf",
             "body": {"data": b64(einfaches_pdf)}},
        ],
    }
    service = FakeGmail(
        {
            "m1": nachricht("Ihre Rechnung", [
                {"partId": "0", "mimeType": "text/plain", "filename": "", "body": {"data": b64(b"Hallo")}},
                {"partId": "1", "mimeType": "application/pdf", "filename": "RE-001.pdf",
                 "body": {"attachmentId": "a1"}},
                {"partId": "3", "mimeType": "image/png", "filename": "logo.png",
                 "body": {"data": b64(logo_png)}},
                weitergeleitet,
            ]),
            "m2": nachricht("Rechnung im Kundenportal", [
                {"partId": "0", "mimeType": "text/html", "filename": "", "body": {"data": b64(b"<p>Link</p>")}},
            ]),
            "m3": nachricht("Nochmal dieselbe", [
                {"partId": "1", "mimeType": "application/pdf", "filename": "RE-001 (1).pdf",
                 "body": {"attachmentId": "a3"}},
            ]),
        },
        {("m1", "a1"): zugferd_pdf, ("m3", "a3"): zugferd_pdf},
    )
    archiv = LokalesArchiv(tmp_path / "archiv")
    b = gmail.importiere(
        service, archiv, suche="label:Belege", seit=date(2026, 12, 29),
        endungen=["pdf", "png"], min_bildgroesse_kb=30, index_pfad=tmp_path / "m.jsonl",
    )
    assert service.suchen[0] == "label:Belege after:2026/12/29"
    assert b.mails == 3
    assert sorted(e.dateiname for e in b.neu) == ["RE-001.pdf", "alt.pdf"]
    assert [e.dateiname for e in b.doppelt] == ["RE-001.pdf"]
    assert b.uebersprungen[0][1] == "logo.png"
    assert [x[2] for x in b.ohne_anhang] == ["Rechnung im Kundenportal"]
    re001 = next(e for e in b.neu if e.dateiname == "RE-001.pdf")
    assert re001.quelle == "gmail" and re001.quell_id == "m1/1"
    assert re001.quell_info["betreff"] == "Ihre Rechnung"
    assert re001.empfangen_am == "2027-01-01T00:00:00+00:00"
    assert re001.format == "zugferd"


def test_trockenlauf_archiviert_nichts(tmp_path, einfaches_pdf):
    service = FakeGmail({"m1": nachricht("R", [
        {"partId": "1", "mimeType": "application/pdf", "filename": "r.pdf", "body": {"data": b64(einfaches_pdf)}},
    ])}, {})
    archiv = LokalesArchiv(tmp_path / "archiv")
    b = gmail.importiere(service, archiv, suche="x", seit=None, endungen=["pdf"],
                         min_bildgroesse_kb=30, index_pfad=None, trocken=True)
    assert b.mails == 1 and not b.neu and not b.ohne_anhang
    assert [(f.empfangen[:10], f.info["von"], f.info["betreff"], f.dateiname) for f in b.vorgesehen] == [
        ("2027-01-01", "rechnung@lieferant.example", "R", "r.pdf")]
    assert list(archiv.liste("")) == []


def test_trockenlauf_zaehlt_archiviertes_nicht_als_neu(tmp_path, einfaches_pdf):
    service = FakeGmail({"m1": nachricht("R", [
        {"partId": "1", "mimeType": "application/pdf", "filename": "r.pdf", "body": {"data": b64(einfaches_pdf)}},
    ])}, {})
    archiv = LokalesArchiv(tmp_path / "archiv")
    lauf = dict(suche="x", seit=None, endungen=["pdf"], min_bildgroesse_kb=30, index_pfad=None)
    gmail.importiere(service, archiv, **lauf)
    b = gmail.importiere(service, archiv, **lauf, trocken=True)
    assert not b.vorgesehen and len(b.doppelt) == 1


def test_startdatum():
    assert gmail.startdatum({}) is None
    assert gmail.startdatum({"gmail_letzter_lauf": "2027-01-10T06:00:00+00:00"}) == date(2027, 1, 7)


def test_abfragelimit_wird_abgewartet(monkeypatch):
    """Echte Google-Bibliothek: 403 rateLimitExceeded wird wiederholt, nicht gemeldet."""
    import json

    from googleapiclient import http
    from googleapiclient.discovery import build_from_document

    limit = json.dumps({"error": {"code": 403, "message": "Quota exceeded", "errors": [
        {"reason": "rateLimitExceeded", "domain": "usageLimits"}]}})
    antworten = http.HttpMockSequence([
        ({"status": "403", "content-type": "application/json"}, limit),
        ({"status": "200", "content-type": "application/json"}, '{"messages": [{"id": "m1"}]}'),
    ])
    pausen = []
    monkeypatch.setattr(http.time, "sleep", pausen.append)
    methode = {"id": "gmail.users.messages.list", "path": "m", "httpMethod": "GET",
               "response": {"$ref": "Liste"}, "parameters": {
        "userId": {"type": "string", "location": "query"}, "q": {"type": "string", "location": "query"},
        "pageToken": {"type": "string", "location": "query"}}}
    service = build_from_document({
        "name": "gmail", "version": "v1", "rootUrl": "https://example.invalid/", "servicePath": "",
        "schemas": {"Liste": {"id": "Liste", "type": "object"}},
        "resources": {"users": {"resources": {"messages": {"methods": {"list": methode}}}}},
    }, http=antworten)
    assert list(gmail._nachrichten_ids(service, "x")) == ["m1"]
    assert len(pausen) == 1


def test_schliesst_an():
    stand = {"gmail_letzter_lauf": "2027-01-10T06:00:00+00:00"}
    assert gmail.schliesst_an(stand, None)
    assert gmail.schliesst_an(stand, date(2027, 1, 7))
    assert not gmail.schliesst_an(stand, date(2027, 1, 8))
    assert gmail.schliesst_an({}, date(2026, 1, 1))


# ==== #154: Rechnung im Mailtext (docs/specs/fast/mailtext-belege.md) ============================================
# Alle Mails erfunden.

REGELN_154 = Regeln(empfaenger=["Muster GmbH"], private_karten=["1234"])
SUCHE_MAIL = "-has:attachment (Rechnung OR Invoice)"
BELEG_BETREFF = "Ihre Rechnung Nr. 12345"
BELEG_TEXT = ("Guten Tag,\nvielen Dank für Ihren Einkauf bei der Lieferant AG.\n"
              "Rechnungsnummer 12345\nRechnungsdatum 15.01.2027\nGesamtbetrag 19,99 €\nMuster GmbH\n")
LINK_BETREFF = "Ihre Rechnung steht bereit"
LINK_TEXT = ("Guten Tag,\nIhre Rechnung für Januar steht in Ihrem Kundenkonto bereit:\n"
             "https://portal.lieferant.example/rechnungen/abc123\nViele Grüße\nIhre Lieferant AG\n")


def eml(betreff: str, text: str, *, html: bool = False, kopf: dict | None = None,
        datum: str = "Fri, 1 Jan 2027 10:00:00 +0100") -> bytes:
    """Eine erfundene Mail ohne Anhang in Rohform (.eml), wie Gmail sie mit format="raw" liefert."""
    m = EmailMessage()
    m["From"] = "rechnung@lieferant.example"
    m["To"] = "buchhaltung@muster.example"
    m["Subject"] = betreff
    m["Date"] = datum
    m["Message-ID"] = "<154-1@lieferant.example>"
    for name, wert in (kopf or {}).items():
        m[name] = wert
    if html:
        absaetze = "".join(f"<p>{z}</p>" for z in text.splitlines())
        m.set_content(f"<html><body>{absaetze}</body></html>", subtype="html")
    else:
        m.set_content(text)
    return m.as_bytes()


def mail_ohne_anhang(betreff: str, text: str, kopf: dict | None = None, ms: str = "1798761600000") -> dict:
    """Dieselbe Mail im Format "full" der Gmail-API: nur ein Textteil, kein Anhang."""
    kopfzeilen = [
        {"name": "From", "value": "rechnung@lieferant.example"},
        {"name": "To", "value": "buchhaltung@muster.example"},
        {"name": "Subject", "value": betreff},
        {"name": "Date", "value": "Fri, 1 Jan 2027 10:00:00 +0100"},
    ] + [{"name": k, "value": v} for k, v in (kopf or {}).items()]
    return {
        "internalDate": ms,
        "payload": {"partId": "", "mimeType": "text/plain", "filename": "", "headers": kopfzeilen,
                    "body": {"data": b64(text.encode())}},
    }


def postfach_154(**mails) -> FakeGmail:
    """mails: Kennung → (Betreff, Text[, Kopfzeilen])."""
    nachrichten, roh = {}, {}
    for mid, (betreff, text, *kopf) in mails.items():
        k = kopf[0] if kopf else None
        nachrichten[mid] = mail_ohne_anhang(betreff, text, k)
        roh[mid] = eml(betreff, text, kopf=k)
    return FakeGmail(nachrichten, {}, rohmails=roh)


def _lauf_154(service, archiv, tmp_path, **kw):
    lauf = dict(suche="label:Belege has:attachment", seit=date(2026, 12, 29), endungen=["pdf"],
                min_bildgroesse_kb=30, index_pfad=tmp_path / "m.jsonl", regeln=REGELN_154)
    lauf.update(kw)
    return gmail.importiere(service, archiv, **lauf)


def test_154_ac6_beleg_mail_wird_als_eml_archiviert(tmp_path):
    service = postfach_154(m1=(BELEG_BETREFF, BELEG_TEXT))
    archiv = LokalesArchiv(tmp_path / "archiv")
    b = _lauf_154(service, archiv, tmp_path, suche_mail=SUCHE_MAIL)
    assert f"{SUCHE_MAIL} after:2026/12/29" in service.suchen  # Zeitraum wie bei `suche` (#153)
    assert len(b.neu) == 1
    e = b.neu[0]
    assert e.quelle == "gmail" and e.quell_id == "m1/mail"
    assert e.dateiname.startswith("Mail_") and e.dateiname.endswith(".eml")
    assert archiv.lese(dokument_schluessel(e.sha256)) == service.rohmails["m1"]  # die ganze Mail als Original


def test_154_ac7_zweiter_lauf_legt_keinen_zweiten_beleg_an(tmp_path):
    service = postfach_154(m1=(BELEG_BETREFF, BELEG_TEXT))
    archiv = LokalesArchiv(tmp_path / "archiv")
    _lauf_154(service, archiv, tmp_path, suche_mail=SUCHE_MAIL)
    vorher = sorted(archiv.liste(""))
    b = _lauf_154(service, archiv, tmp_path, suche_mail=SUCHE_MAIL)
    assert not b.neu
    assert [e.quell_id for e in b.doppelt] == ["m1/mail"]
    assert sorted(archiv.liste("")) == vorher


def test_154_ac8_ohne_suche_mail_bleibt_alles_wie_bisher(tmp_path, einfaches_pdf):
    def postfach():
        service = postfach_154(m2=(BELEG_BETREFF, BELEG_TEXT))
        service.nachrichten["m1"] = nachricht("Rechnung als PDF", [
            {"partId": "1", "mimeType": "application/pdf", "filename": "r.pdf", "body": {"data": b64(einfaches_pdf)}},
        ])
        return service

    ergebnisse = []
    for kw in ({}, {"suche_mail": ""}):
        service = postfach()
        archiv = LokalesArchiv(tmp_path / f"archiv{len(ergebnisse)}")
        b = _lauf_154(service, archiv, tmp_path, regeln=None, index_pfad=None, **kw)
        assert service.suchen == ["label:Belege has:attachment after:2026/12/29"]  # kein zweiter Suchlauf
        assert [e.dateiname for e in b.neu] == ["r.pdf"]
        assert not archiv.existiert(dokument_schluessel(gmail.sha256(service.rohmails["m2"])))
        ergebnisse.append((b.mails, [e.quell_id for e in b.neu], b.ohne_anhang, b.unklar))
    assert ergebnisse[0] == ergebnisse[1]


def test_154_ac9_vorgemerkte_mail_erneut_holen(tmp_path):
    service = postfach_154(m1=(LINK_BETREFF, LINK_TEXT))
    archiv = LokalesArchiv(tmp_path / "archiv")
    b = _lauf_154(service, archiv, tmp_path, suche_mail=SUCHE_MAIL)
    assert not b.neu and list(archiv.liste("")) == []  # unklar: nicht archiviert, nur vorgemerkt
    assert [(f.mail_id, f.teil_id, g) for f, g in b.unklar] == [("m1", "mail", "Rechnung per Link, nicht geladen")]
    fund = b.unklar[0][0]
    assert fund.daten == service.rohmails["m1"] and fund.dateiname.endswith(".eml")

    h = gmail.sha256(fund.daten)
    wieder = gmail.hole(service, "m1", h)  # kein Anhang zum Hash, also die Mail selbst
    assert wieder is not None
    assert wieder.daten == service.rohmails["m1"] and wieder.teil_id == "mail"
    assert gmail.hole(service, "m1", "0" * 64) is None  # anderer Hash: nichts
    del service.nachrichten["m1"]  # im Postfach gelöscht
    assert gmail.hole(service, "m1", h) is None


def test_154_config_suche_mail(tmp_path):
    from belege import config

    pfad = tmp_path / "config.toml"
    pfad.write_text('[archiv]\ntyp = "lokal"\n', encoding="utf-8")
    assert config.lade(pfad).gmail_suche_mail == (
        "-has:attachment -in:sent -in:drafts -in:spam -in:trash"
        " (Rechnung OR Invoice OR Beleg OR Quittung OR Receipt OR Gutschrift)")
    pfad.write_text('[gmail]\nsuche_mail = ""\n', encoding="utf-8")
    assert config.lade(pfad).gmail_suche_mail == ""  # leer = aus
    pfad.write_text('[gmail]\nsuche_mail = "-has:attachment Beleg"\n', encoding="utf-8")
    assert config.lade(pfad).gmail_suche_mail == "-has:attachment Beleg"



# ==== #163: Unklare Anhänge von Claude auf Relevanz prüfen lassen (docs/specs/eingang/unklare-anhaenge-relevanz.md) ===
# Erfundene Mails; `claude -p` ist immer eine Attrappe (conftest.FakeClaude). Schnittstelle: siehe tests/test_relevanz.py.

def _gruss_163(betreff="Weihnachtsgrüße", dateiname="IMG_1.jpg", daten=None, von="Tante Erna <erna@familie.example>"):
    from conftest import GRUSS_JPG

    m = nachricht(betreff, [{"partId": "1", "mimeType": "image/jpeg", "filename": dateiname,
                             "body": {"data": b64(GRUSS_JPG if daten is None else daten)}}])
    m["payload"]["headers"][0]["value"] = von
    return m


def _lauf_163(service, archiv, tmp_path, **kw):
    lauf = dict(suche="label:Belege", seit=date(2026, 12, 20), endungen=["pdf", "jpg", "png"], min_bildgroesse_kb=30,
                index_pfad=tmp_path / "m.jsonl", regeln=Regeln())
    lauf.update(kw)
    return gmail.importiere(service, archiv, **lauf)


def test_relevanz_ac1_grussfoto_wird_automatisch_weggelassen(tmp_path):
    from conftest import GRUSS_BEGRUENDUNG, GRUSS_JPG, FakeClaude, claude_antwort

    from belege import relevanz, vorlage

    claude = FakeClaude(claude_antwort("sicher_irrelevant", GRUSS_BEGRUENDUNG))
    service, archiv = FakeGmail({"m1": _gruss_163()}, {}), LokalesArchiv(tmp_path / "archiv")
    b = _lauf_163(service, archiv, tmp_path, relevanz=relevanz.Stufe(aufruf=claude))
    h = gmail.sha256(GRUSS_JPG)
    assert [(f.dateiname, g) for f, g in b.unklar] == [("IMG_1.jpg", "Bild, Text nicht lesbar")]
    assert b.relevanz[h].urteil == relevanz.SICHER_IRRELEVANT and b.relevanz[h].begruendung == GRUSS_BEGRUENDUNG
    assert len(claude.aufrufe) == 1 and list(claude.aufrufe[0].dateien.values()) == [GRUSS_JPG]  # das Foto liest Claude
    zustand = {}
    vorlage.aktualisiere(zustand, b, archiv)
    e = zustand["anhaenge"][h]
    assert (e["stand"], e["automatisch"], e["modell_grund"]) == (vorlage.WEGLASSEN, True, GRUSS_BEGRUENDUNG)
    assert e["entschieden_am"] and e["relevanz_geprueft"]
    assert not b.neu and list(archiv.liste("")) == [] and not (tmp_path / "m.jsonl").exists()  # nichts im Archiv


def test_relevanz_ac4_beleg_und_kein_beleg_fragen_das_modell_nicht(tmp_path):
    from conftest import FakeClaude, claude_antwort, text_pdf

    from belege import relevanz

    rechnung = text_pdf(["Muster Druck GmbH", "Erfundene Straße 4, 12345 Musterstadt", "Rechnungsnummer: ERF-163",
                         "Rechnungsdatum: 02.01.2027", "1 Leistung 42,00 €", "MwSt 19 %", "Gesamtbetrag 42,00 €"])
    signatur = b"\x89PNG\r\n\x1a\n" + b"\x00" * (40 * 1024)

    def postfach():
        return FakeGmail({
            "m1": nachricht("Ihre Rechnung ERF-163", [{"partId": "1", "mimeType": "application/pdf", "filename": "ERF-163.pdf",
                                                      "body": {"data": b64(rechnung)}}]),
            "m2": nachricht("Kurze Rückfrage", [{"partId": "1", "mimeType": "image/png", "filename": "image001.png",
                                                 "body": {"data": b64(signatur)}}]),
        }, {})

    ohne = _lauf_163(postfach(), LokalesArchiv(tmp_path / "a1"), tmp_path, index_pfad=None)
    claude = FakeClaude(claude_antwort("sicher_irrelevant", "Darf nie gefragt werden."))
    mit = _lauf_163(postfach(), LokalesArchiv(tmp_path / "a2"), tmp_path, index_pfad=None,
                    relevanz=relevanz.Stufe(aufruf=claude))
    assert claude.aufrufe == [] and mit.relevanz == {}
    assert [e.dateiname for e in mit.neu] == [e.dateiname for e in ohne.neu] == ["ERF-163.pdf"]  # BELEG
    assert mit.kein_beleg == ohne.kein_beleg == {gmail.sha256(signatur)}  # KEIN_BELEG
    assert mit.uebersprungen == ohne.uebersprungen and mit.unklar == ohne.unklar == []


def test_relevanz_ac5_ohne_relevanz_bleibt_der_unklare_fund_offen(tmp_path):
    from conftest import GRUSS_JPG

    from belege import vorlage

    archiv = LokalesArchiv(tmp_path / "archiv")
    b = _lauf_163(FakeGmail({"m1": _gruss_163()}, {}), archiv, tmp_path)  # kein `relevanz`: wie vor #163
    assert b.relevanz == {}
    zustand = {}
    vorlage.aktualisiere(zustand, b, archiv)
    assert zustand["anhaenge"][gmail.sha256(GRUSS_JPG)] == {
        "stand": "offen", "grund": "Bild, Text nicht lesbar", "dateiname": "IMG_1.jpg", "datum": "2027-01-01",
        "von": "Tante Erna <erna@familie.example>", "betreff": "Weihnachtsgrüße", "mail_id": "m1", "teil_id": "1"}


def test_relevanz_ac9_mail_nicht_mehr_im_postfach_bleibt_offen_ohne_marke(tmp_path, monkeypatch, capsys):
    from conftest import GRUSS_JPG, FakeClaude, Merkliste, anhang, gruss_anhang, vorschlag_anhang

    from belege import cli, relevanz

    m = Merkliste(tmp_path / "m", [
        gruss_anhang(mail_id="m-weg"),
        anhang("IMG_2.jpg", von="Tante Erna <erna@familie.example>", betreff="Noch mehr Grüße", datum="2026-12-25",
               grund="Bild, Text nicht lesbar", daten=GRUSS_JPG + b"2", mail_id="m-anders"),
        vorschlag_anhang()])
    weg, anders = m.sha("IMG_1.jpg"), m.sha("IMG_2.jpg")
    del m.service.nachrichten["m-weg"]  # im Postfach gelöscht (Gmail: 404)
    m.verschwinden("IMG_2.jpg")  # Mail noch da, der Anhang nicht mehr
    claude = FakeClaude()
    monkeypatch.setattr(relevanz, "rufe", claude)
    monkeypatch.setattr(cli.gmail, "verbinde", lambda *a, **k: m.service)
    assert cli.main(["--config", m.config_pfad, "relevanz"]) == 0  # kein Fehlerabbruch
    anhaenge = m.zustand()["anhaenge"]
    for h in (weg, anders):
        assert anhaenge[h]["stand"] == "offen" and "relevanz_geprueft" not in anhaenge[h]
    assert anhaenge[m.sha("rechnungsvorschlag.pdf")]["relevanz_geprueft"]  # der Rest wird beurteilt
    assert len(claude.aufrufe) == 1
    assert "Traceback" not in capsys.readouterr().err


def test_relevanz_config_vorgaben_und_schalter(tmp_path):
    from belege import config

    pfad = tmp_path / "config.toml"
    pfad.write_text('[archiv]\ntyp = "lokal"\n', encoding="utf-8")
    k = config.lade(pfad)  # ohne Abschnitt: aktiv, mit den Vorgaben der Spec
    assert (k.relevanz_aktiv, k.relevanz_modell, k.relevanz_zeitgrenze, k.relevanz_max_je_lauf) == (True, "sonnet", 120, 40)
    pfad.write_text('[relevanz]\naktiv = false\nmodell = "haiku"\nzeitgrenze = 30\nmax_je_lauf = 5\n', encoding="utf-8")
    k = config.lade(pfad)
    assert (k.relevanz_aktiv, k.relevanz_modell, k.relevanz_zeitgrenze, k.relevanz_max_je_lauf) == (False, "haiku", 30, 5)


# ==== #173: Suche je Zahlung für die Belegrecherche (docs/specs/eingang/beleg-recherche.md, AC-15) ===================
# `gmail.suche_funde(service, suchen, hoechstens=20) -> list[Fund]`: je Treffer der Suchen die Anhänge und die Mail
# selbst (teil_id "mail", wenn es ihre Rohform gibt), jede Mail nur einmal; nimmt nichts ins Archiv auf.


def _mail_173(von: str, betreff: str, zeilen: list[str], dateiname: str = "beleg.pdf") -> dict:
    from conftest import text_pdf

    m = nachricht(betreff, [{"partId": "1", "mimeType": "application/pdf", "filename": dateiname,
                             "body": {"data": b64(text_pdf(zeilen))}}])
    m["payload"]["headers"][0]["value"] = von
    return m


def test_173_ac15_suche_je_zahlung_findet_name_und_betrag_nicht_die_dritte(tmp_path):
    from belege import recherche
    from conftest import zahlung

    service = SuchGmail({
        "m-name": _mail_173("Musterhandel GmbH <rechnung@musterhandel.example>", "Ihre Bestellung",
                            ["Musterhandel GmbH", "Danke für Ihre Bestellung"]),
        "m-betrag": _mail_173("Versand Beispiel <info@versand.example>", "Beleg Dezember",
                              ["Versand Beispiel", "Gesamtbetrag 119,00 EUR"]),
        "m-fremd": _mail_173("Newsletter Beispiel <news@news.example>", "Neuigkeiten", ["Neues aus dem Shop"]),
    }, {})
    z = zahlung("Z-A", "2026-12-15", -11900, "Musterhandel GmbH", "RE-2026-0042")
    suchen = recherche.abfragen({**z, "datum": "2026-12-15"}, {})
    funde = gmail.suche_funde(service, suchen)
    assert {f.mail_id for f in funde} == {"m-name", "m-betrag"}
    assert all(f.teil_id == "1" for f in funde)  # ohne Rohform nur die Anhänge, jede Mail einmal
    assert len(funde) == 2
    assert service.suchen and all("after:" in q and "before:" in q for q in service.suchen)
    assert not (tmp_path / "archiv").exists()  # nichts aufgenommen


def test_173_ac15_mail_ohne_anhang_als_fund_mit_teil_mail():
    nachrichten = {"m1": mail_ohne_anhang("Ihre Rechnung", "Musterhandel GmbH\nRechnung RE-2026-0042")}
    service = SuchGmail(nachrichten, {}, rohmails={"m1": eml("Ihre Rechnung", "Musterhandel GmbH\nRechnung RE-2026-0042")})
    (f,) = gmail.suche_funde(service, ['"RE-2026-0042"', '"Musterhandel GmbH"'])  # zwei Suchen, ein Fund
    assert (f.mail_id, f.teil_id) == ("m1", gmail.MAIL_TEIL) and "RE-2026-0042" in f.text


def test_173_ac15_hoechstens_begrenzt_die_mails():
    nachrichten = {f"m{i}": _mail_173("Musterhandel GmbH <r@musterhandel.example>", f"Beleg {i}", [f"Beleg {i}"])
                   for i in range(5)}
    funde = gmail.suche_funde(SuchGmail(nachrichten, {}), ['"Musterhandel GmbH"'], hoechstens=3)
    assert len({f.mail_id for f in funde}) == 3


# ==== #235: Rechnung hinter einem Link laden (docs/specs/fast/rechnung-per-link-laden.md) ========================
# Alle Mails, Adressen und Rechnungen erfunden. Der Abruf ist `linkabruf.lade` über ein erfundenes Netz (ohne Netz).

QUITTUNG_BETREFF = "Ihre Quittung"
QUITTUNG_LINK = "https://api.lieferant.example/receipts/abc/download"
QUITTUNG_TEXT = f"Guten Tag,\nIhre Quittung steht zum Herunterladen bereit:\n{QUITTUNG_LINK}\nIhre Lieferant AG\n"
RECHNUNG_ZEILEN_235 = ["Lieferant AG", "Muster GmbH, Musterweg 1, 12345 Musterstadt", "Rechnungsnummer: 4711",
                       "Rechnungsdatum 15.01.2027", "Summe 119,00 EUR"]


def _netz_235(antwort):
    from test_linkabruf import OEFFENTLICH, Netz

    return Netz({"api.lieferant.example": [OEFFENTLICH]}, {("api.lieferant.example", "/receipts/abc/download"): antwort})


def _abruf_235(netz):
    from belege.eingang import linkabruf

    def abruf(url):
        return linkabruf.lade(url, aufloesen=netz.aufloesen, oeffnen=netz.oeffnen)
    return abruf


def _lauf_235(service, archiv, tmp_path, netz, **kw):
    return _lauf_154(service, archiv, tmp_path, suche_mail=SUCHE_MAIL, linkabruf=_abruf_235(netz), **kw)


def test_235_ac1_quittung_per_link_wird_mit_der_mail_archiviert(tmp_path):
    from conftest import text_pdf
    from test_linkabruf import Antwort

    from belege import vorlage

    rechnung = text_pdf(RECHNUNG_ZEILEN_235)
    service = postfach_154(m1=(QUITTUNG_BETREFF, QUITTUNG_TEXT))
    archiv, netz = LokalesArchiv(tmp_path / "archiv"), _netz_235(Antwort(daten=rechnung))
    zustand = {"anhaenge": {gmail.sha256(service.rohmails["m1"]): {
        "stand": "offen", "grund": "Rechnung per Link, nicht geladen", "dateiname": "Mail.eml", "datum": "2027-01-01",
        "von": "x", "betreff": QUITTUNG_BETREFF, "mail_id": "m1", "teil_id": "mail"}}}
    b = _lauf_235(service, archiv, tmp_path, netz)
    assert sorted(e.quell_id for e in b.neu) == ["m1/link", "m1/mail"]
    link = next(e for e in b.neu if e.quell_id == "m1/link")
    assert link.dateiname == "Link_2027-01-01_Ihre_Quittung.pdf"
    assert archiv.lese(dokument_schluessel(link.sha256)) == rechnung
    mail = next(e for e in b.neu if e.quell_id == "m1/mail")
    assert mail.dateiname.endswith(".eml") and archiv.lese(dokument_schluessel(mail.sha256)) == service.rohmails["m1"]
    assert b.unklar == []
    vorlage.aktualisiere(zustand, b, archiv)
    assert vorlage.mit_stand(zustand, vorlage.OFFEN) == {}  # die Mail ist nicht mehr offen


def test_235_ac2_kundenportal_bleibt_offen(tmp_path):
    from test_linkabruf import ANMELDESEITE, Antwort

    for antwort in (Antwort(daten=ANMELDESEITE), Antwort(401), Antwort(403)):
        service = postfach_154(m1=(QUITTUNG_BETREFF, QUITTUNG_TEXT))
        archiv = LokalesArchiv(tmp_path / f"archiv{antwort.status}{len(antwort._rest)}")
        b = _lauf_235(service, archiv, tmp_path, _netz_235(antwort))
        assert not b.neu and list(archiv.liste("")) == []
        assert [(f.mail_id, f.teil_id, g) for f, g in b.unklar] == [("m1", "mail", "Rechnung nur im Kundenportal")]


def test_235_ac3_nur_abbestell_einstellungs_und_trackinglinks_werden_nicht_abgerufen(tmp_path):
    text = ("Ihre Rechnung steht bereit.\nAbbestellen: https://api.lieferant.example/rechnung/unsubscribe\n"
            "Einstellungen: https://api.lieferant.example/einstellungen?beleg=1\n"
            "https://api.lieferant.example/ls/click?upn=rechnung-pdf\n")
    service = postfach_154(m1=("Ihre Rechnung", text))
    netz = _netz_235(None)
    b = _lauf_235(service, LokalesArchiv(tmp_path / "archiv"), tmp_path, netz)
    assert netz.aufgeloest == [] and netz.verbindungen == []
    assert [g for _, g in b.unklar] == ["Belegwort ohne Betrag oder Nummer"]


def test_235_ac7_geladene_datei_ohne_beleg_bleibt_offen(tmp_path):
    from conftest import text_pdf
    from test_linkabruf import Antwort

    werbung = text_pdf(["Lieferant AG", "Willkommen bei der Lieferant AG, schön dass Sie da sind.",
                        "Hier finden Sie unser ganzes Sortiment für Ihr Büro."])
    service = postfach_154(m1=(QUITTUNG_BETREFF, QUITTUNG_TEXT))
    archiv = LokalesArchiv(tmp_path / "archiv")
    b = _lauf_235(service, archiv, tmp_path, _netz_235(Antwort(daten=werbung)))
    assert not b.neu and list(archiv.liste("")) == []
    assert [(f.teil_id, g) for f, g in b.unklar] == [("mail", "Link-Datei: kein Belegmerkmal")]


def test_235_ac8_wiederholter_lauf_legt_keinen_zweiten_beleg_an(tmp_path):
    from conftest import text_pdf
    from test_linkabruf import Antwort

    rechnung = text_pdf(RECHNUNG_ZEILEN_235)
    service = postfach_154(m1=(QUITTUNG_BETREFF, QUITTUNG_TEXT))
    archiv = LokalesArchiv(tmp_path / "archiv")
    _lauf_235(service, archiv, tmp_path, _netz_235(Antwort(daten=rechnung)))
    vorher = sorted(archiv.liste(""))
    b = _lauf_235(service, archiv, tmp_path, _netz_235(Antwort(daten=rechnung)))
    assert not b.neu and sorted(archiv.liste("")) == vorher
    assert "m1/mail" in [e.quell_id for e in b.doppelt]

    # die Datei liegt schon im Archiv, die Mail noch nicht: nur die Mail kommt dazu (Hash-Doppelschutz)
    archiv2 = LokalesArchiv(tmp_path / "archiv2")
    gmail.nimm_fund(archiv2, gmail.Fund("m0", "1", "r.pdf", rechnung, "2027-01-01T00:00:00+00:00",
                                        {"betreff": "x"}, False), gmail.Bericht(), None)
    b = _lauf_235(service, archiv2, tmp_path, _netz_235(Antwort(daten=rechnung)))
    assert [e.quell_id for e in b.neu] == ["m1/mail"] and len(b.doppelt) == 1


def test_235_ac10_e_rechnung_per_link_wird_als_xml_archiviert(tmp_path, ubl_xml):
    from test_linkabruf import Antwort

    service = postfach_154(m1=(QUITTUNG_BETREFF, QUITTUNG_TEXT))
    archiv = LokalesArchiv(tmp_path / "archiv")
    b = _lauf_235(service, archiv, tmp_path, _netz_235(Antwort(daten=ubl_xml)))
    link = next(e for e in b.neu if e.quell_id == "m1/link")
    assert link.dateiname == "Link_2027-01-01_Ihre_Quittung.xml"
    assert archiv.lese(dokument_schluessel(link.sha256)) == ubl_xml
    assert "m1/mail" in [e.quell_id for e in b.neu]


def test_235_ohne_linkabruf_kein_abruf(tmp_path):
    service = postfach_154(m1=(QUITTUNG_BETREFF, QUITTUNG_TEXT))
    b = _lauf_154(service, LokalesArchiv(tmp_path / "archiv"), tmp_path, suche_mail=SUCHE_MAIL)
    assert [g for _, g in b.unklar] == ["Rechnung per Link, nicht geladen"]


# ==== #243: Abrufweg je Anbieter, GitHub = Weg 1 Mail (docs/specs/fast/rechnungsabruf-anbieter.md), alle Daten erfunden
# Aufbau wie die echte Quittung (Zeilenfolge, Total in USD, Rechnungsangabe der Firma), Werte erfunden.

def test_243_ac1_github_quittungsmail_kommt_ins_archiv(tmp_path):
    from conftest import GITHUB_QUITTUNG, text_pdf

    m = nachricht("[GitHub] Payment Receipt for beispiel", [
        {"partId": "0", "mimeType": "text/plain", "filename": "", "body": {"data": b64(b"Thanks for your purchase!")}},
        {"partId": "1", "mimeType": "application/pdf", "filename": "github-beispiel-receipt-2026-11-01.pdf",
         "body": {"data": b64(text_pdf(GITHUB_QUITTUNG))}}])
    m["payload"]["headers"][0]["value"] = "GitHub <noreply@github.com>"
    archiv = LokalesArchiv(tmp_path / "archiv")
    b = gmail.importiere(FakeGmail({"m1": m}, {}), archiv, suche="has:attachment", seit=date(2026, 10, 1),
                         endungen=["pdf"], min_bildgroesse_kb=30, index_pfad=tmp_path / "m.jsonl",
                         regeln=Regeln(empfaenger=["Erfunden Kunde GmbH", "DE999999999"]))
    (e,) = b.neu
    assert (e.dateiname, e.quelle, e.quell_id) == ("github-beispiel-receipt-2026-11-01.pdf", "gmail", "m1/1")
    assert b.unklar == [] and not b.kein_beleg  # nicht in der Merkliste, nicht weggelassen
