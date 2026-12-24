import base64
from datetime import date

from belege.archiv import LokalesArchiv
from belege.eingang import gmail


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

    def __init__(self, nachrichten: dict, anhaenge: dict, seitengroesse: int = 1):
        self.nachrichten = nachrichten
        self.anhaenge_daten = anhaenge
        self.seitengroesse = seitengroesse
        self.suchen = []

    def users(self):
        return self

    def messages(self):
        return self

    def attachments(self):
        return self

    def list(self, userId, q, pageToken=None):
        self.suchen.append(q)
        ids = sorted(self.nachrichten)
        start = int(pageToken or 0)
        teil = ids[start : start + self.seitengroesse]
        antwort = {"messages": [{"id": i} for i in teil]}
        if start + self.seitengroesse < len(ids):
            antwort["nextPageToken"] = str(start + self.seitengroesse)
        return Ausfuehrbar(antwort)

    def get(self, userId, id, format=None, messageId=None):
        if messageId is not None:  # attachments().get
            return Ausfuehrbar({"data": b64(self.anhaenge_daten[(messageId, id)])})
        return Ausfuehrbar(self.nachrichten[id])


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
