"""#255: Firmenpostfach per IMAP im täglichen Lauf lesen (docs/specs/fast/imap-firmenpostfach.md, AC-1 bis AC-10).

Schnittstelle, die diese Tests festlegen:
- Befehl `belege imap [--seit JJJJ-MM-TT] [--trocken]` (schreibend wie `belege gmail`); `cli.main` gibt den Exit-Code
  zurück, auch bei Verbindungs-, Anmelde- und Passwortdatei-Fehlern (keine Ausnahme nach außen).
- Konfiguration `[imap]`: `config.Konfiguration.imap` ist None ohne Abschnitt, sonst `config.ImapKonfig` mit `host`,
  `port` (993), `benutzer`, `passwort_datei` (Path, relativ zur config.toml), `ordner` (["INBOX"]), `stichwoerter`
  (Vorgabe Rechnung, Invoice, Beleg, Quittung, Receipt, Gutschrift).
- Modul `belege.eingang.imap`: verbindet über `imaplib.IMAP4_SSL(host, port, ssl_context=<Kontext mit
  Zertifikatsprüfung>)`, zur Laufzeit über das Modul `imaplib` nachgeschlagen (die Tests ersetzen `imaplib.IMAP4_SSL`
  durch die Attrappe `FakeImap`), danach `login(benutzer, passwort)`; das Passwort ist der Inhalt der Passwortdatei ohne
  abschließenden Zeilenumbruch. Ordner öffnet es mit `select(ordner, readonly=True)` (= EXAMINE), liest UIDVALIDITY
  (`response("UIDVALIDITY")`, `untagged_responses` oder `status`), sucht mit `uid("SEARCH", …)` (`SINCE TT-Mon-JJJJ`
  oder alle) und holt mit `uid("FETCH", …, "(BODY.PEEK[] …)")`.
- `imap.hole_vorgemerkt(...)`: Weiche für `belege relevanz`; `cli` ruft sie über das Modul auf
  (`imap.hole_vorgemerkt`), für jeden offenen Eintrag, Gmail wie Firmenpostfach; das Firmenpostfach wird erst beim
  ersten `imap:`-Eintrag verbunden. Rückgabe `gmail.Fund` oder None („nicht mehr im Postfach“).
- Kennung einer Mail `imap:<ordner>:<uidvalidity>:<uid>` (`Fund.mail_id`, Merkliste `mail_id`); `teil_id` ist die
  IMAP-Teilnummer des Anhangs (in multipart/mixed [Text, PDF] also "2") bzw. "mail" für die ganze Mail (.eml);
  im Archiv `quelle = "imap"`, `quell_id = "<kennung>/<teil>"`.
- `gmail.Fund.quelle` (Vorgabe "gmail"), `gmail.nimm_fund` schreibt `fund.quelle`.
- Zeitstempel im Zustand: `imap_letzter_lauf` (wie `gmail_letzter_lauf`, Überlappung drei Tage).
Nur erfundene Daten (belege@example.com, mail.example.com); kein Netz, kein Browser, `claude` nur als Attrappe.
"""

from __future__ import annotations

import email.policy
import hashlib
import imaplib
import json
import os
import re
import socket
import ssl
from datetime import date, datetime, timedelta, timezone
from email.message import EmailMessage
from email.utils import format_datetime

import pytest

from belege import cli, config, manifest, relevanz
from belege.archiv import LokalesArchiv, dokument_schluessel
from belege.eingang import gmail, kern
from conftest import (GRUSS_JPG, MOEGLICH_BEGRUENDUNG, FakeClaude, claude_antwort, gmail_nachricht, text_pdf,
                      vorschlag_anhang)
from test_gmail import FakeGmail
from test_taeglicher_lauf import lauf  # noqa: F401  (Fixture des täglichen Laufs)

HOST, BENUTZER, PASSWORT = "mail.example.com", "belege@example.com", "Erfunden-Geheim-4711"
UV, UV_RECHNUNGEN, UV_PRIVAT, UV_ARCHIV = 1700000001, 1700000002, 1700000003, 1700000004
VON_DRUCK = "Beispiel Druck GmbH <rechnung@druck.example>"
VON_STUDIO = "Beispiel Fotostudio <fotos@studio.example>"
VON_SHOP = "Beispiel Shop <service@shop.example>"
EINGANG = datetime(2026, 12, 22, 10, 30, tzinfo=timezone(timedelta(hours=1)))
ALT = "2026-12-20T05:17:00+00:00"  # ein früherer Stempel `imap_letzter_lauf`

RECHNUNG_PDF = text_pdf(["Beispiel Druck GmbH", "Erfundene Strasse 4, 12345 Musterstadt", "Rechnung an: Muster GmbH",
                         "Rechnungsnummer: ERF-255", "Rechnungsdatum: 21.12.2026", "1 Visitenkarten 42,00 EUR",
                         "MwSt 19 %", "Gesamtbetrag 42,00 EUR"])
RECHNUNG2_PDF = text_pdf(["Beispiel Druck GmbH", "Rechnung an: Muster GmbH", "Rechnungsnummer: ERF-256",
                          "Rechnungsdatum: 21.12.2026", "1 Flyer 17,00 EUR", "MwSt 19 %", "Gesamtbetrag 17,00 EUR"])
PRIVAT_PDF = text_pdf(["Beispiel Druck GmbH", "Rechnung an: Muster GmbH", "Rechnungsnummer: ERF-999",
                       "Rechnungsdatum: 21.12.2026", "1 Poster 9,00 EUR", "MwSt 19 %", "Gesamtbetrag 9,00 EUR"])
BELEG_TEXT = ("Guten Tag,\nvielen Dank für Ihren Einkauf bei der Beispiel Shop AG.\nRechnungsnummer 12345\n"
              "Rechnungsdatum 21.12.2026\nGesamtbetrag 19,99 €\nMuster GmbH\n")


def sha(daten: bytes) -> str:
    return kern.sha256(daten)


def mail(betreff: str, text: str = "Guten Tag,\nanbei die Unterlagen.\nViele Grüße\n", *, von: str = VON_DRUCK,
         anhaenge=(), datum: datetime = EINGANG) -> bytes:
    """Eine erfundene Mail in Rohform (CRLF), wie ein IMAP-Server sie mit BODY[] liefert. Mit Anhängen ist sie
    multipart/mixed: Teil 1 der Text, Teil 2, 3 … die Anhänge."""
    m = EmailMessage()
    m["From"] = von
    m["To"] = BENUTZER
    m["Subject"] = betreff
    m["Date"] = format_datetime(datum)
    m["Message-ID"] = f"<{hashlib.sha1((betreff + text).encode()).hexdigest()[:12]}@example.com>"
    m.set_content(text)
    for name, daten, mime in anhaenge:
        haupt, unter = mime.split("/")
        m.add_attachment(daten, maintype=haupt, subtype=unter, filename=name)
    return m.as_bytes(policy=email.policy.SMTP)


def rechnung_mail(betreff="Ihre Rechnung ERF-255", daten=RECHNUNG_PDF, name="ERF-255.pdf") -> bytes:
    return mail(betreff, anhaenge=[(name, daten, "application/pdf")])


def foto_mail(betreff="Fotos vom Termin", daten=GRUSS_JPG, name="IMG_1.jpg") -> bytes:
    return mail(betreff, "Hallo,\nanbei das Foto.\n", von=VON_STUDIO, anhaenge=[(name, daten, "image/jpeg")])


# ---- Attrappe des IMAP-Servers -----------------------------------------------------------------------------------

MONATE = {m: i for i, m in enumerate(["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov",
                                      "Dec"], 1)}
VERBOTEN = {"STORE", "COPY", "MOVE", "EXPUNGE", "DELETE", "SELECT", "APPEND", "CREATE", "RENAME"}


def _text(x) -> str:
    return x.decode() if isinstance(x, bytes) else str(x)


def _ordnername(x) -> str:
    return _text(x).strip().strip('"')


class Firmenpostfach:
    """Server-Attrappe: Ordner → (UIDVALIDITY, {UID: (Rohform, Eingang)}). Zeichnet jeden Befehl aller Verbindungen in
    `befehle` auf (ohne Passwort), jede Verbindung in `verbindungen`, jede Suche als (Ordner, SINCE-Datum oder None) in
    `suchen`. Mails, die ohne PEEK geholt wurden (setzt „gelesen“), stehen in `gesehen`."""

    def __init__(self):
        self.ordner: dict[str, list] = {"INBOX": [UV, {}]}
        self.befehle: list[str] = []
        self.verbindungen: list[dict] = []
        self.suchen: list[tuple] = []
        self.gesehen: set = set()
        self.fehler_verbindung: BaseException | None = None
        self.fehler_login: BaseException | None = None
        self.fehler_fetch: BaseException | None = None

    def lege_ab(self, ordner: str, roh: bytes, eingang: datetime = EINGANG, uid: int | None = None) -> int:
        uv = {"INBOX": UV, "Rechnungen": UV_RECHNUNGEN, "Privat": UV_PRIVAT,
              "Archive": UV_ARCHIV}.get(ordner, 1700000099)
        uidvalidity, mails = self.ordner.setdefault(ordner, [uv, {}])
        uid = uid if uid is not None else max(mails, default=0) + 1
        mails[uid] = (roh, eingang)
        return uid

    def verschiebe(self, uid: int, nach: str = "Archive", von: str = "INBOX") -> int:
        """#514: wie das Archivieren im Mailprogramm: neue UID im Zielordner, Inhalt und Eingang bleiben."""
        return self.lege_ab(nach, *self.ordner[von][1].pop(uid))

    def fabrik(self, host="", port=993, *rest, ssl_context=None, timeout=None, **weitere):
        self.verbindungen.append({"host": host, "port": port, "ssl_context": ssl_context, "rest": rest, **weitere})
        if self.fehler_verbindung is not None:
            raise self.fehler_verbindung
        return FakeImap(self)

    def geoeffnet(self) -> set[str]:
        return {b.split(" ", 1)[1] for b in self.befehle if b.split(" ")[0] in ("EXAMINE", "SELECT")}


class FakeImap:
    """Bildet die Aufrufe von `imaplib.IMAP4_SSL` nach, die ein lesender Abruf braucht; alles andere wird nur
    aufgezeichnet (Großbuchstaben) und mit OK beantwortet."""

    def __init__(self, server: Firmenpostfach):
        self.server = server
        self.state = "NONAUTH"
        self.offen: str | None = None
        self.untagged_responses: dict = {}

    def _merke(self, *teile) -> None:
        self.server.befehle.append(" ".join(_text(t) for t in teile if t is not None))

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.logout()

    def __getattr__(self, name):
        if name.startswith("_"):
            raise AttributeError(name)

        def befehl(*args, **kw):
            self._merke(name.upper(), *args)
            return "OK", [None]
        return befehl

    def login(self, benutzer, passwort):
        self._merke("LOGIN", benutzer)
        if self.server.fehler_login is not None:
            raise self.server.fehler_login
        if benutzer != BENUTZER or passwort != PASSWORT:
            raise imaplib.IMAP4.error("[AUTHENTICATIONFAILED] Authentication failed.")
        self.state = "AUTH"
        return "OK", [b"Logged in"]

    def logout(self):
        self._merke("LOGOUT")
        self.state = "LOGOUT"
        return "BYE", [b"Logging out"]

    def select(self, mailbox="INBOX", readonly=False):
        name = _ordnername(mailbox)
        name.encode("ascii")  # wie imaplib: Ordnernamen nur in ASCII (modifiziertes UTF-7, RFC 3501 5.1.3)
        self._merke("EXAMINE" if readonly else "SELECT", name)
        if self.state not in ("AUTH", "SELECTED"):
            raise imaplib.IMAP4.error("command SELECT illegal in state " + self.state)
        if name not in self.server.ordner:
            return "NO", [b"Mailbox doesn't exist: " + name.encode()]
        uidvalidity, mails = self.server.ordner[name]
        self.offen, self.state = name, "SELECTED"
        self.untagged_responses = {"EXISTS": [str(len(mails)).encode()], "UIDVALIDITY": [str(uidvalidity).encode()],
                                   "READ-ONLY": [b""] if readonly else [], "UIDNEXT": [str(max(mails, default=0) + 1).encode()]}
        return "OK", [str(len(mails)).encode()]

    def response(self, code):
        return code, self.untagged_responses.get(code.upper(), [None])

    def status(self, mailbox, names):
        name = _ordnername(mailbox)
        self._merke("STATUS", name, names)
        if name not in self.server.ordner:
            return "NO", [b"Mailbox doesn't exist"]
        uidvalidity, mails = self.server.ordner[name]
        return "OK", [f'"{name}" (MESSAGES {len(mails)} UIDVALIDITY {uidvalidity} UIDNEXT {max(mails, default=0) + 1})'
                      .encode()]

    def list(self, directory='""', pattern="*"):
        self._merke("LIST", directory, pattern)
        return "OK", [f'(\\HasNoChildren) "/" "{n}"'.encode() for n in self.server.ordner]

    def uid(self, command, *args):
        befehl = _text(command).upper()
        self._merke("UID", befehl, *args)
        if befehl == "SEARCH":
            return self._suche(args, uid=True)
        if befehl == "FETCH":
            return self._hole(args[0], args[1], uid=True)
        return "OK", [None]

    def search(self, charset, *criteria):
        self._merke("SEARCH", charset, *criteria)
        return self._suche(criteria, uid=False)

    def fetch(self, message_set, message_parts):
        self._merke("FETCH", message_set, message_parts)
        return self._hole(message_set, message_parts, uid=False)

    # -- intern --

    def _mails(self) -> list[tuple[int, int, bytes, datetime]]:
        if self.state != "SELECTED" or self.offen is None:
            raise imaplib.IMAP4.error("command illegal in state " + self.state)
        _, mails = self.server.ordner[self.offen]
        return [(seq, uid, *mails[uid]) for seq, uid in enumerate(sorted(mails), 1)]

    def _suche(self, args, uid: bool):
        kriterien = " ".join(_text(a) for a in args if a is not None)
        seit = None
        if m := re.search(r'SINCE\s+"?(\d{1,2})-([A-Za-z]{3})-(\d{4})"?', kriterien, re.I):
            seit = date(int(m[3]), MONATE[m[2].capitalize()], int(m[1]))
        vor = None
        if m := re.search(r'BEFORE\s+"?(\d{1,2})-([A-Za-z]{3})-(\d{4})"?', kriterien, re.I):
            vor = date(int(m[3]), MONATE[m[2].capitalize()], int(m[1]))
        rest = re.sub(r'(?:SINCE|BEFORE)\s+"?\d{1,2}-[A-Za-z]{3}-\d{4}"?|\bALL\b|[()]', "", kriterien, flags=re.I).strip()
        assert rest in ("", "CHARSET UTF-8", "UTF-8"), f"unerwartete Suchbedingung: {kriterien}"
        self.server.suchen.append((self.offen, seit))
        treffer = [(s, u) for s, u, _, eingang in self._mails()
                   if (seit is None or eingang.date() >= seit) and (vor is None or eingang.date() < vor)]
        return "OK", [" ".join(str(u if uid else s) for s, u in treffer).encode()]

    def _menge(self, menge, hoechste: int) -> set[int]:
        nummern = set()
        for teil in _text(menge).split(","):
            if ":" in teil:
                a, b = (hoechste if x == "*" else int(x) for x in teil.split(":"))
                nummern |= set(range(min(a, b), max(a, b) + 1))
            else:
                nummern.add(hoechste if teil == "*" else int(teil))
        return nummern

    def _hole(self, menge, teile, uid: bool):
        if self.server.fehler_fetch is not None:
            raise self.server.fehler_fetch
        teile = _text(teile).upper()
        mails = self._mails()
        hoechste = max((u if uid else s for s, u, _, _ in mails), default=0)
        gewuenscht = self._menge(menge, hoechste)
        antwort = []
        for seq, u, roh, eingang in mails:
            if (u if uid else seq) not in gewuenscht:
                continue
            kopf, _, rumpf = roh.partition(b"\r\n\r\n")
            felder = [f"UID {u}"] if uid or "UID" in teile else []
            if "INTERNALDATE" in teile:
                felder.append("INTERNALDATE " + imaplib.Time2Internaldate(eingang))
            if "FLAGS" in teile:
                felder.append("FLAGS ()")
            if "RFC822.SIZE" in teile:
                felder.append(f"RFC822.SIZE {len(roh)}")
            literale = []
            for abschnitt in re.finditer(r"BODY(\.PEEK)?\[([^\]]*)\]|RFC822(?![.](?:SIZE|HEADER))", teile):
                sektion = abschnitt[2] if abschnitt[0].startswith("BODY") else ""
                if not abschnitt[1]:  # ohne PEEK setzt der Server „gelesen“
                    self.server.gesehen.add((self.offen, u))
                if sektion == "":
                    literale.append(("BODY[]", roh))
                elif sektion.startswith("HEADER"):
                    literale.append((f"BODY[{sektion}]", kopf + b"\r\n\r\n"))
                elif sektion == "TEXT":
                    literale.append(("BODY[TEXT]", rumpf))
                else:
                    raise AssertionError(f"die Attrappe liefert nur ganze Mails, Kopf oder Text, nicht {sektion}")
            anfang = f"{seq} (" + " ".join(felder)
            if not literale:
                antwort.append((anfang + ")").encode())
                continue
            for i, (name, daten) in enumerate(literale):
                prefix = (anfang + (" " if felder else "") if i == 0 else " ") + f"{name} {{{len(daten)}}}"
                antwort.append((prefix.encode(), daten))
            antwort.append(b")")
        return "OK", antwort or [None]


def pruefe_nur_lesend(server: Firmenpostfach) -> None:
    """AC-5: nur EXAMINE, nur BODY.PEEK[…], nie STORE, COPY, MOVE, EXPUNGE, DELETE oder SELECT (auch nicht als UID …)."""
    verben = [b.split()[1] if b.startswith("UID ") else b.split()[0] for b in server.befehle]
    assert not VERBOTEN & set(verben), server.befehle
    assert "EXAMINE" in verben, server.befehle
    holen = [b for b in server.befehle if b.split()[0] == "FETCH" or b.startswith("UID FETCH")]
    assert holen, server.befehle
    for b in holen:
        assert not re.search(r"BODY\[|RFC822(?![.](?:SIZE|HEADER))", b.upper()), b
    assert any("BODY.PEEK[]" in b.upper() for b in holen), holen
    assert server.gesehen == set()


# ---- Umgebung: config.toml, Passwortdatei, Zustand und Archiv unter tmp_path -------------------------------------

class Firma:
    def __init__(self, tmp_path, monkeypatch, capsys):
        self.ordner, self.capsys = tmp_path, capsys
        (tmp_path / "daten").mkdir()
        self.config_pfad = tmp_path / "config.toml"
        self.passwort_datei = tmp_path / "imap-passwort"
        self.passwort_datei.write_text(PASSWORT + "\n", encoding="utf-8")
        self.passwort_datei.chmod(0o600)
        self.konfig()
        self.server = Firmenpostfach()
        monkeypatch.setattr(imaplib, "IMAP4_SSL", self.server.fabrik)

        def kein_netz(*a, **k):
            raise AssertionError("kein Netz in Tests")
        monkeypatch.setattr(socket, "create_connection", kein_netz)
        self.claude = FakeClaude(claude_antwort("moeglich", MOEGLICH_BEGRUENDUNG))
        monkeypatch.setattr(relevanz, "rufe", self.claude)

    def konfig(self, *, imap=True, ordner=None, stichwoerter=None, relevanz_aktiv=True, bestand=None) -> None:
        z = ['[archiv]', 'typ = "lokal"', 'pfad = "archiv"', '[index]', 'pfad = "manifest.jsonl"',
             'zustand = "daten/zustand.json"', '[erkennung]', 'empfaenger = ["Muster GmbH"]', 'private_karten = ["1234"]']
        if bestand:
            z.append(f'bestand = "{bestand}"')
        if not relevanz_aktiv:
            z += ['[relevanz]', 'aktiv = false']
        if imap:
            z += ['[imap]', f'host = "{HOST}"', f'benutzer = "{BENUTZER}"', 'passwort_datei = "imap-passwort"']
            if ordner is not None:
                z.append("ordner = " + json.dumps(ordner))
            if stichwoerter is not None:
                z.append("stichwoerter = " + json.dumps(stichwoerter))
        self.config_pfad.write_text("\n".join(z) + "\n", encoding="utf-8")

    def belege(self, *argumente) -> tuple[int, str, str]:
        self.capsys.readouterr()
        rc = cli.main(["--config", str(self.config_pfad), *argumente])
        aus = self.capsys.readouterr()
        return rc, aus.out, aus.err

    @property
    def k(self) -> config.Konfiguration:
        return config.lade(self.config_pfad)

    def zustand(self) -> dict:
        return kern.lade_zustand(self.k.zustand_pfad)

    def setze_zustand(self, zustand: dict) -> None:
        kern.speichere_zustand(self.k.zustand_pfad, zustand)

    def zustand_roh(self) -> bytes | None:
        p = self.k.zustand_pfad
        return p.read_bytes() if p.exists() else None

    def index(self) -> list:
        return manifest.lese_index(self.k.index_pfad)

    def archiv_dateien(self) -> list[str]:
        wurzel = str(self.k.archiv_pfad)
        return sorted(os.path.relpath(os.path.join(d, n), wurzel) for d, _, namen in os.walk(wurzel) for n in namen)

    def archiviert(self, h: str) -> bytes:
        return LokalesArchiv(self.k.archiv_pfad).lese(dokument_schluessel(h))


@pytest.fixture
def firma(tmp_path, monkeypatch, capsys) -> Firma:
    return Firma(tmp_path, monkeypatch, capsys)


def _imap():
    from belege.eingang import imap  # im Test, damit ein fehlendes Modul den Test rot macht, nicht die Sammlung

    return imap


# ---- AC-1: PDF-Rechnung ins Archiv mit quelle = "imap" -----------------------------------------------------------

def test_ac1_pdf_rechnung_kommt_mit_quelle_imap_und_kennung_ins_archiv(firma):
    uid = firma.server.lege_ab("INBOX", rechnung_mail())
    rc, out, err = firma.belege("imap")
    assert rc == 0, err
    assert "1 neu archiviert" in out
    (e,) = firma.index()
    assert e.quelle == "imap" and e.quell_id == f"imap:INBOX:{UV}:{uid}/2"
    assert e.sha256 == sha(RECHNUNG_PDF) and e.dateiname == "ERF-255.pdf"
    assert e.quell_info["betreff"] == "Ihre Rechnung ERF-255" and e.quell_info["von"] == VON_DRUCK
    assert (e.empfangen_am or "").startswith("2026-12-22")
    assert firma.archiviert(e.sha256) == RECHNUNG_PDF


def test_ac1_verbindung_tls_mit_zertifikatspruefung_an_host_port_und_benutzer(firma):
    firma.server.lege_ab("INBOX", rechnung_mail())
    rc, _, err = firma.belege("imap")
    assert rc == 0, err
    (v,) = firma.server.verbindungen
    assert (v["host"], v["port"]) == (HOST, 993)  # Port-Vorgabe 993
    ctx = v["ssl_context"]
    assert isinstance(ctx, ssl.SSLContext) and ctx.verify_mode == ssl.CERT_REQUIRED and ctx.check_hostname
    assert f"LOGIN {BENUTZER}" in firma.server.befehle


def test_ac1_nimm_fund_schreibt_die_quelle_des_funds(tmp_path):
    archiv = LokalesArchiv(tmp_path / "archiv")
    fund = gmail.Fund(mail_id=f"imap:INBOX:{UV}:7", teil_id="2", dateiname="ERF-255.pdf", daten=RECHNUNG_PDF,
                      empfangen="2026-12-22T09:30:00+00:00", info={"von": VON_DRUCK, "betreff": "Ihre Rechnung ERF-255",
                                                                 "datum": None, "message_id": None},
                      massenmail=False, quelle="imap")
    bericht = gmail.Bericht()
    gmail.nimm_fund(archiv, fund, bericht, tmp_path / "m.jsonl")
    (e,) = bericht.neu
    assert e.quelle == "imap" and e.quell_id == f"imap:INBOX:{UV}:7/2"
    ohne = gmail.Fund(mail_id="m1", teil_id="1", dateiname="a.pdf", daten=b"x", empfangen="", info={},
                      massenmail=False)
    assert ohne.quelle == "gmail"  # AC-11: Vorgabe bleibt Gmail


# ---- AC-2: nichts doppelt, DATEV-Bestand und Weggelassenes bleiben draußen ---------------------------------------

def test_ac2_zweiter_lauf_archiviert_nichts_doppelt(firma):
    firma.server.lege_ab("INBOX", rechnung_mail())
    assert firma.belege("imap")[0] == 0
    dateien = firma.archiv_dateien()
    rc, out, err = firma.belege("imap", "--seit", "2026-12-01")  # unabhängig vom heutigen Datum wieder ab Dezember
    assert rc == 0, err
    assert "0 neu archiviert" in out and "1 schon vorhanden" in out
    assert len(firma.index()) == 1 and firma.archiv_dateien() == dateien


def test_ac2_datev_bestand_wird_ausgelassen(firma):
    (firma.ordner / "datev").mkdir()
    (firma.ordner / "datev" / "ERF-255.pdf").write_bytes(RECHNUNG_PDF)
    firma.konfig(bestand="datev")
    firma.server.lege_ab("INBOX", rechnung_mail())
    rc, out, err = firma.belege("imap")
    assert rc == 0, err
    assert "0 neu archiviert" in out
    assert firma.index() == [] and firma.archiv_dateien() == []
    assert sha(RECHNUNG_PDF) not in firma.zustand().get("anhaenge", {})  # auch nicht in der Merkliste


def test_ac2_weggelassenes_bleibt_weg(firma):
    h = sha(RECHNUNG_PDF)
    eintrag = {"stand": "weglassen", "grund": "Belegmerkmal ohne Betrag", "dateiname": "ERF-255.pdf",
               "datum": "2026-12-22", "von": VON_DRUCK, "betreff": "Ihre Rechnung ERF-255",
               "mail_id": f"imap:INBOX:{UV}:1", "teil_id": "2", "entschieden_am": "2026-12-23T10:00:00+00:00"}
    firma.setze_zustand({"anhaenge": {h: dict(eintrag)}})
    firma.server.lege_ab("INBOX", rechnung_mail())
    rc, out, err = firma.belege("imap")
    assert rc == 0, err
    assert firma.index() == [] and firma.archiv_dateien() == []
    assert firma.zustand()["anhaenge"][h] == eintrag


# ---- AC-3: Unklares in die Merkliste, mit Relevanzurteil --------------------------------------------------------

def test_ac3_unklarer_anhang_steht_offen_in_der_merkliste_mit_relevanzurteil(firma):
    uid = firma.server.lege_ab("INBOX", foto_mail())
    rc, _, err = firma.belege("imap")
    assert rc == 0, err
    e = firma.zustand()["anhaenge"][sha(GRUSS_JPG)]
    assert e["stand"] == "offen" and e["grund"] == "Bild, Text nicht lesbar"
    assert (e["mail_id"], e["teil_id"]) == (f"imap:INBOX:{UV}:{uid}", "2")
    assert (e["von"], e["betreff"], e["datum"], e["dateiname"]) == (VON_STUDIO, "Fotos vom Termin", "2026-12-22",
                                                                    "IMG_1.jpg")
    assert e["relevanz_geprueft"]  # Relevanzstufe an (Vorgabe): Claude (Attrappe) hat beurteilt, „möglich“ bleibt offen
    assert len(firma.claude.aufrufe) == 1 and list(firma.claude.aufrufe[0].dateien.values()) == [GRUSS_JPG]
    assert firma.index() == [] and firma.archiv_dateien() == []


def test_ac3_ohne_relevanzstufe_offen_ohne_marke(firma):
    firma.konfig(relevanz_aktiv=False)
    firma.server.lege_ab("INBOX", foto_mail())
    rc, _, err = firma.belege("imap")
    assert rc == 0, err
    e = firma.zustand()["anhaenge"][sha(GRUSS_JPG)]
    assert e["stand"] == "offen" and "relevanz_geprueft" not in e
    assert firma.claude.aufrufe == [] and firma.archiv_dateien() == []


# ---- AC-4: Mails ohne Anhang nur mit Stichwort als ganzes Wort --------------------------------------------------

def test_ac4_nur_mails_mit_stichwort_werden_als_ganze_mail_beurteilt(firma, monkeypatch):
    from belege import erkennung

    beurteilt = []
    echt = erkennung.beurteile_mail

    def spion(*a, **kw):
        beurteilt.append(a[0] if a else kw.get("betreff"))
        return echt(*a, **kw)
    monkeypatch.setattr(erkennung, "beurteile_mail", spion)

    beleg = mail("Ihre Rechnung Nr. 12345", BELEG_TEXT, von=VON_SHOP)
    uid_beleg = firma.server.lege_ab("INBOX", beleg)
    firma.server.lege_ab("INBOX", mail("Kurze Rückfrage", "Hallo,\nbitte nennen Sie uns die Rechnungsnummer 4711 "
                                                          "und die Belegnummer.\nGesamtbetrag 19,99 €\n", von=VON_SHOP))
    firma.server.lege_ab("INBOX", mail("Ihre Bestellung 77", "Guten Tag,\nanbei die INVOICE als Text.\n", von=VON_SHOP))
    firma.server.lege_ab("INBOX", rechnung_mail())  # mit Anhang: der Anhang zählt, nicht der Betreff
    rc, _, err = firma.belege("imap")
    assert rc == 0, err
    assert sorted(beurteilt) == ["Ihre Bestellung 77", "Ihre Rechnung Nr. 12345"]  # Groß/Klein egal, auch im Text
    eml = next(e for e in firma.index() if e.sha256 == sha(beleg))
    assert eml.quelle == "imap" and eml.quell_id == f"imap:INBOX:{UV}:{uid_beleg}/mail"
    assert eml.dateiname.startswith("Mail_") and eml.dateiname.endswith(".eml")
    assert firma.archiviert(eml.sha256) == beleg  # die ganze Mail als Original
    assert {e.dateiname for e in firma.index()} == {eml.dateiname, "ERF-255.pdf"}


def test_ac4_eigene_stichwoerter_aus_der_konfiguration(firma, monkeypatch):
    from belege import erkennung

    beurteilt = []
    echt = erkennung.beurteile_mail
    monkeypatch.setattr(erkennung, "beurteile_mail",
                        lambda *a, **kw: (beurteilt.append(a[0] if a else kw.get("betreff")), echt(*a, **kw))[1])
    firma.konfig(stichwoerter=["Faktura"])
    firma.server.lege_ab("INBOX", mail("Ihre Faktura 12", BELEG_TEXT, von=VON_SHOP))
    firma.server.lege_ab("INBOX", mail("Ihre Rechnung 13", BELEG_TEXT + "Nr. 13\n", von=VON_SHOP))
    rc, _, err = firma.belege("imap")
    assert rc == 0, err
    assert beurteilt == ["Ihre Faktura 12"]


# ---- AC-5: nur lesend, nur die eingestellten Ordner --------------------------------------------------------------

def test_ac5_nur_examine_und_body_peek_nur_eingestellte_ordner(firma):
    firma.konfig(ordner=["INBOX", "Rechnungen"])
    firma.server.lege_ab("INBOX", rechnung_mail())
    firma.server.lege_ab("INBOX", foto_mail())
    firma.server.lege_ab("INBOX", mail("Ihre Rechnung Nr. 12345", BELEG_TEXT, von=VON_SHOP))
    uid2 = firma.server.lege_ab("Rechnungen", rechnung_mail("Ihre Rechnung ERF-256", RECHNUNG2_PDF, "ERF-256.pdf"))
    firma.server.lege_ab("Privat", rechnung_mail("Ihre Rechnung ERF-999", PRIVAT_PDF, "ERF-999.pdf"))
    rc, _, err = firma.belege("imap")
    assert rc == 0, err
    pruefe_nur_lesend(firma.server)
    assert firma.server.geoeffnet() == {"INBOX", "Rechnungen"}  # „Privat“ ist nicht eingestellt
    quell_ids = {e.sha256: e.quell_id for e in firma.index()}
    assert quell_ids[sha(RECHNUNG2_PDF)] == f"imap:Rechnungen:{UV_RECHNUNGEN}:{uid2}/2"
    assert sha(PRIVAT_PDF) not in quell_ids


def test_ac5_vorgabe_liest_nur_inbox(firma):
    firma.server.lege_ab("INBOX", rechnung_mail())
    firma.server.lege_ab("Privat", rechnung_mail("Ihre Rechnung ERF-999", PRIVAT_PDF, "ERF-999.pdf"))
    rc, _, err = firma.belege("imap")
    assert rc == 0, err
    pruefe_nur_lesend(firma.server)
    assert firma.server.geoeffnet() == {"INBOX"}
    assert [e.sha256 for e in firma.index()] == [sha(RECHNUNG_PDF)]


# ---- AC-6: Zeitraum, Stempel, Probelauf -------------------------------------------------------------------------

def test_ac6_erster_lauf_alles_naechster_ab_letztem_lauf_minus_drei_tage(firma):
    firma.setze_zustand({"gmail_letzter_lauf": "2027-01-10T05:17:00+00:00"})  # der Gmail-Stempel zählt hier nicht
    firma.server.lege_ab("INBOX", rechnung_mail())
    rc, _, err = firma.belege("imap")
    assert rc == 0, err
    assert firma.server.suchen == [("INBOX", None)]  # erster Lauf ohne --seit: alle Mails des Ordners
    zustand = firma.zustand()
    x = date.fromisoformat(zustand["imap_letzter_lauf"][:10])
    assert zustand["gmail_letzter_lauf"] == "2027-01-10T05:17:00+00:00"
    firma.server.suchen.clear()
    assert firma.belege("imap")[0] == 0
    assert firma.server.suchen == [("INBOX", x - timedelta(days=3))]


def test_ac6_stempel_bestimmt_since(firma):
    firma.setze_zustand({"imap_letzter_lauf": "2027-01-10T05:17:00+00:00"})
    rc, _, err = firma.belege("imap")
    assert rc == 0, err
    assert firma.server.suchen == [("INBOX", date(2027, 1, 7))]


def test_ac6_seit_bestimmt_since(firma):
    firma.setze_zustand({"imap_letzter_lauf": "2027-01-10T05:17:00+00:00"})
    rc, _, err = firma.belege("imap", "--seit", "2026-12-01")
    assert rc == 0, err
    assert firma.server.suchen == [("INBOX", date(2026, 12, 1))]
    assert firma.zustand()["imap_letzter_lauf"] != "2027-01-10T05:17:00+00:00"  # lückenlos: neuer Stand


def test_ac6_seit_mit_luecke_setzt_keinen_neuen_stempel(firma):
    firma.setze_zustand({"imap_letzter_lauf": "2027-01-10T05:17:00+00:00"})
    rc, _, err = firma.belege("imap", "--seit", "2027-01-09")  # später als 7.1.: Lücke zum letzten Lauf
    assert rc == 0, err
    assert firma.zustand()["imap_letzter_lauf"] == "2027-01-10T05:17:00+00:00"


def test_ac6_trocken_aendert_weder_archiv_noch_merkliste_noch_zustand(firma):
    firma.setze_zustand({"gmail_letzter_lauf": "2026-12-26T05:17:00+00:00", "anhaenge": {}})
    vorher = firma.zustand_roh()
    firma.server.lege_ab("INBOX", rechnung_mail())
    firma.server.lege_ab("INBOX", foto_mail())
    firma.server.lege_ab("INBOX", mail("Ihre Rechnung Nr. 12345", BELEG_TEXT, von=VON_SHOP))
    rc, _, err = firma.belege("imap", "--trocken")
    assert rc == 0, err
    assert firma.server.suchen  # er hat gelesen
    assert firma.zustand_roh() == vorher  # kein Stempel, keine Merkliste
    assert firma.index() == [] and firma.archiv_dateien() == []
    assert firma.claude.aufrufe == []
    pruefe_nur_lesend(firma.server)


# ---- AC-7: ohne [imap] aus ---------------------------------------------------------------------------------------

def test_ac7_ohne_abschnitt_meldet_nicht_eingerichtet_verbindet_nicht_exit_0(firma):
    firma.konfig(imap=False)
    firma.server.lege_ab("INBOX", rechnung_mail())
    rc, out, err = firma.belege("imap")
    assert rc == 0
    assert "Firmenpostfach nicht eingerichtet" in out + err
    assert firma.server.verbindungen == [] and firma.server.befehle == []
    assert firma.archiv_dateien() == []


def test_ac7_konfiguration_imap_abschnitt_mit_vorgaben(firma):
    firma.konfig(imap=False)
    assert firma.k.imap is None
    firma.konfig()
    i = firma.k.imap
    assert isinstance(i, config.ImapKonfig)
    assert (i.host, i.port, i.benutzer) == (HOST, 993, BENUTZER)
    assert i.passwort_datei == firma.ordner / "imap-passwort"  # relativ zur config.toml
    assert i.ordner == ["INBOX"]
    assert i.stichwoerter == ["Rechnung", "Invoice", "Beleg", "Quittung", "Receipt", "Gutschrift"]
    assert PASSWORT not in firma.config_pfad.read_text(encoding="utf-8")
    firma.konfig(ordner=["INBOX", "Rechnungen"], stichwoerter=["Faktura"])
    assert (firma.k.imap.ordner, firma.k.imap.stichwoerter) == (["INBOX", "Rechnungen"], ["Faktura"])


# ---- AC-8: nicht erreichbar oder Anmeldung gescheitert -----------------------------------------------------------

VERBINDUNGSFEHLER = {
    "verweigert": ConnectionRefusedError(61, "Connection refused"),
    "name-unbekannt": socket.gaierror(8, "nodename nor servname provided, or not known"),
    "zeitgrenze": TimeoutError("timed out"),
    "zertifikat": ssl.SSLCertVerificationError(1, "[SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed"),
}


def _fehlerlauf(firma) -> tuple[int, str]:
    firma.setze_zustand({"imap_letzter_lauf": ALT})
    firma.server.lege_ab("INBOX", rechnung_mail())
    rc, out, err = firma.belege("imap")
    return rc, out + err


@pytest.mark.parametrize("fehler", VERBINDUNGSFEHLER.values(), ids=VERBINDUNGSFEHLER.keys())
def test_ac8_postfach_nicht_erreichbar_exit_ungleich_0_ohne_stempel(firma, fehler):
    firma.server.fehler_verbindung = fehler
    rc, ausgabe = _fehlerlauf(firma)
    assert rc != 0
    assert firma.server.verbindungen  # er hat es versucht
    assert ausgabe.strip() and PASSWORT not in ausgabe and "Traceback" not in ausgabe
    assert firma.zustand()["imap_letzter_lauf"] == ALT
    assert firma.archiv_dateien() == []


def test_ac8_anmeldung_scheitert_exit_ungleich_0_ohne_passwort_ohne_stempel(firma):
    firma.passwort_datei.write_text("falsch-erfunden\n", encoding="utf-8")
    rc, ausgabe = _fehlerlauf(firma)
    assert rc != 0
    assert f"LOGIN {BENUTZER}" in firma.server.befehle
    assert ausgabe.strip() and "falsch-erfunden" not in ausgabe and "Traceback" not in ausgabe
    assert firma.zustand()["imap_letzter_lauf"] == ALT
    assert not any(b.startswith(("EXAMINE", "SELECT")) for b in firma.server.befehle)


def test_ac8_abbruch_waehrend_des_abrufs_setzt_keinen_stempel(firma):
    firma.server.fehler_fetch = imaplib.IMAP4.abort("socket error: EOF")
    rc, ausgabe = _fehlerlauf(firma)
    assert rc != 0
    assert any(b.startswith("EXAMINE") for b in firma.server.befehle)
    assert PASSWORT not in ausgabe and "Traceback" not in ausgabe
    assert firma.zustand()["imap_letzter_lauf"] == ALT


def test_ac8_taeglicher_lauf_ruft_imap_direkt_nach_gmail(lauf):  # noqa: F811
    rc, log, stempel = lauf()
    assert rc == 0 and stempel  # AC-7: ohne [imap] endet `belege imap` mit 0, der Lauf geht weiter
    aufrufe = [z for z in log.splitlines() if z.startswith("belege ")]
    assert aufrufe[:2] == ["belege gmail", "belege imap"]
    assert re.search(r"^timeout \S+ belege imap\b", log, re.M)


def test_ac8_taeglicher_lauf_imap_fehler_setzt_keinen_erfolgsstempel(lauf):  # noqa: F811
    rc, log, stempel = lauf(SCHEITERT="imap")
    assert "belege imap" in log
    assert rc != 0 and not stempel


# ---- AC-9: Passwortdatei fehlt oder ist zu offen -----------------------------------------------------------------

@pytest.mark.parametrize("modus", [0o644, 0o640, 0o604, 0o660, None], ids=["644", "640", "604", "660", "fehlt"])
def test_ac9_passwortdatei_offen_oder_fehlt_bricht_vor_der_anmeldung_ab(firma, modus):
    if modus is None:
        firma.passwort_datei.unlink()
    else:
        firma.passwort_datei.chmod(modus)
    firma.setze_zustand({"imap_letzter_lauf": ALT, "anhaenge": {}})
    vorher = firma.zustand_roh()
    firma.server.lege_ab("INBOX", rechnung_mail())
    rc, out, err = firma.belege("imap")
    assert rc != 0
    assert not any(b.startswith("LOGIN") for b in firma.server.befehle)
    assert (out + err).strip() and PASSWORT not in out + err and "Traceback" not in err
    assert firma.zustand_roh() == vorher and firma.archiv_dateien() == []


# ---- AC-10: Relevanz nachbeurteilen über die Weiche --------------------------------------------------------------

def _offen(name, daten, kennung, teil="2", grund="Bild, Text nicht lesbar", von=VON_STUDIO, betreff="Fotos vom Termin"):
    return sha(daten), {"stand": "offen", "grund": grund, "dateiname": name, "datum": "2026-12-22", "von": von,
                        "betreff": betreff, "mail_id": kennung, "teil_id": teil}


def test_ac10_relevanz_holt_firmenpostfach_ueber_die_weiche(firma, monkeypatch):
    imap = _imap()
    aufrufe = []
    echt = imap.hole_vorgemerkt

    def spion(*a, **kw):
        aufrufe.append([*a, *kw.values()])
        return echt(*a, **kw)
    monkeypatch.setattr(imap, "hole_vorgemerkt", spion)

    s = firma.server
    foto_da = GRUSS_JPG
    foto_uv, foto_weg, foto_anders = GRUSS_JPG + b"uv", GRUSS_JPG + b"weg", GRUSS_JPG + b"anders"
    eml = mail("Ihre Rechnung per Mail", "Guten Tag,\nIhre Rechnung steht im Portal.\n", von=VON_SHOP)
    uid_da = s.lege_ab("INBOX", foto_mail(daten=foto_da))
    uid_uv = s.lege_ab("INBOX", foto_mail("Fotos 2", daten=foto_uv, name="IMG_2.jpg"))
    uid_anders = s.lege_ab("INBOX", foto_mail("Fotos 3", daten=GRUSS_JPG + b"neu", name="IMG_3.jpg"))
    uid_eml = s.lege_ab("INBOX", eml)
    gmail_a = vorschlag_anhang(mail_id="m-gmail")
    eintraege = dict([
        _offen("IMG_1.jpg", foto_da, f"imap:INBOX:{UV}:{uid_da}"),
        _offen("IMG_2.jpg", foto_uv, f"imap:INBOX:1600000000:{uid_uv}"),  # UIDVALIDITY hat sich geändert
        _offen("IMG_4.jpg", foto_weg, f"imap:INBOX:{UV}:99"),  # Mail gibt es nicht mehr
        _offen("IMG_3.jpg", foto_anders, f"imap:INBOX:{UV}:{uid_anders}"),  # Prüfsumme passt nicht mehr
        _offen("Mail_2026-12-22_Ihre_Rechnung_per_Mail.eml", eml, f"imap:INBOX:{UV}:{uid_eml}", teil="mail",
               grund="Rechnung per Link, nicht geladen", von=VON_SHOP, betreff="Ihre Rechnung per Mail"),
        _offen(gmail_a["dateiname"], gmail_a["daten"], "m-gmail", teil="1", grund=gmail_a["grund"],
               von=gmail_a["von"], betreff=gmail_a["betreff"]),
    ])
    firma.setze_zustand({"anhaenge": eintraege})
    monkeypatch.setattr(cli.gmail, "verbinde", lambda *a, **k: FakeGmail({"m-gmail": gmail_nachricht(gmail_a)}, {}))

    rc, out, err = firma.belege("relevanz", "--ohne-browser")
    assert rc == 0, err  # kein Abbruch
    assert "Traceback" not in err
    anhaenge = firma.zustand()["anhaenge"]
    # Firmenpostfach (Anhang und ganze Mail) und Gmail beurteilt; #514: auch nach geänderter UIDVALIDITY wiedergefunden
    for daten in (foto_da, foto_uv, eml, gmail_a["daten"]):
        assert anhaenge[sha(daten)]["relevanz_geprueft"], anhaenge[sha(daten)]["dateiname"]
    for daten in (foto_weg, foto_anders):  # nicht mehr im Postfach: offen ohne Marke
        assert anhaenge[sha(daten)]["stand"] == "offen" and "relevanz_geprueft" not in anhaenge[sha(daten)]
    assert "2 im Postfach nicht mehr gefunden" in out
    assert len(firma.claude.aufrufe) == 4
    assert any(f"imap:INBOX:{UV}:{uid_da}" in map(str, a) for a in aufrufe)  # über die Weiche
    assert any("m-gmail" in map(str, a) for a in aufrufe)
    assert len(s.verbindungen) == 1  # einmal verbunden, beim ersten Bedarf
    pruefe_nur_lesend(s)


def test_ac10_nur_gmail_eintraege_verbinden_das_firmenpostfach_nicht(firma, monkeypatch):
    gmail_a = vorschlag_anhang(mail_id="m-gmail")
    firma.setze_zustand({"anhaenge": dict([_offen(gmail_a["dateiname"], gmail_a["daten"], "m-gmail", teil="1",
                                                  grund=gmail_a["grund"], von=gmail_a["von"],
                                                  betreff=gmail_a["betreff"])])})
    monkeypatch.setattr(cli.gmail, "verbinde", lambda *a, **k: FakeGmail({"m-gmail": gmail_nachricht(gmail_a)}, {}))
    _imap()  # die Weiche gibt es
    rc, out, err = firma.belege("relevanz", "--ohne-browser")
    assert rc == 0, err
    assert firma.zustand()["anhaenge"][sha(gmail_a["daten"])]["relevanz_geprueft"]
    assert firma.server.verbindungen == []  # Firmenpostfach erst bei Bedarf
    assert "0 im Postfach nicht mehr gefunden" in out


# ---- Befunde der Prüfung --------------------------------------------------------------------------------------------

@pytest.mark.parametrize("fehler", [ConnectionResetError(54, "Connection reset by peer"), socket.timeout("timed out"),
                                    ssl.SSLError(1, "[SSL] record layer failure")], ids=["reset", "timeout", "ssl"])
def test_ac8_relevanz_netzabbruch_im_firmenpostfach_exit_1_ohne_traceback(firma, monkeypatch, fehler):
    """F001: bricht das Netz beim Holen eines `imap:`-Eintrags ab, endet `belege relevanz` mit 1 und nennt nur die
    Fehlerart; der schon beurteilte Gmail-Eintrag bleibt gespeichert."""
    gmail_a = vorschlag_anhang(mail_id="m-gmail")
    uid = firma.server.lege_ab("INBOX", foto_mail())
    firma.setze_zustand({"anhaenge": dict([
        _offen(gmail_a["dateiname"], gmail_a["daten"], "m-gmail", teil="1", grund=gmail_a["grund"], von=gmail_a["von"],
               betreff=gmail_a["betreff"]),
        _offen("IMG_1.jpg", GRUSS_JPG, f"imap:INBOX:{UV}:{uid}")])})
    monkeypatch.setattr(cli.gmail, "verbinde", lambda *a, **k: FakeGmail({"m-gmail": gmail_nachricht(gmail_a)}, {}))
    firma.server.fehler_fetch = fehler
    rc, out, err = firma.belege("relevanz", "--ohne-browser")
    assert rc == 1
    assert err.strip() and "Traceback" not in err and PASSWORT not in out + err
    anhaenge = firma.zustand()["anhaenge"]
    assert anhaenge[sha(gmail_a["daten"])]["relevanz_geprueft"]  # Gmail beurteilt und gespeichert
    assert "relevanz_geprueft" not in anhaenge[sha(GRUSS_JPG)]


def test_ac5_ordnername_mit_umlaut_in_modifiziertem_utf7(firma):
    """F002: „Rechnungen Ü“ geht als modifiziertes UTF-7 an den Server, die Kennung behält den lesbaren Namen."""
    firma.konfig(ordner=["Rechnungen Ü"])
    uid = firma.server.lege_ab("Rechnungen &ANw-", rechnung_mail())
    rc, out, err = firma.belege("imap")
    assert rc == 0, err
    assert "EXAMINE Rechnungen &ANw-" in firma.server.befehle
    (e,) = firma.index()
    assert e.quell_id == f"imap:Rechnungen Ü:1700000099:{uid}/2"


def test_ac5_modifiziertes_utf7():
    imap = _imap()
    assert imap.utf7("INBOX") == "INBOX"
    assert imap.utf7("Rechnungen Ü") == "Rechnungen &ANw-"
    assert imap.utf7("A&B") == "A&-B"
    assert imap.utf7("Entwürfe/Ältere") == "Entw&APw-rfe/&AMQ-ltere"
    assert imap.utf7("日本語") == "&ZeVnLIqe-"


# ---- #260: Firmenpostfach-Anhänge entscheiden und messen (docs/specs/fast/firmenpostfach-aufgaben.md) -------------

def _offen_rechnung(firma, ordner="INBOX"):
    uid = firma.server.lege_ab(ordner, rechnung_mail())
    uv = firma.server.ordner[ordner][0]
    h, eintrag = _offen("ERF-255.pdf", RECHNUNG_PDF, f"imap:{ordner}:{uv}:{uid}", grund="Belegmerkmal ohne Betrag",
                        von=VON_DRUCK, betreff="Ihre Rechnung ERF-255")
    firma.setze_zustand({"anhaenge": {h: eintrag}})
    return h


def test_260_ac7_entscheiden_nimm_archiviert_imap_anhang(firma, monkeypatch):
    h = _offen_rechnung(firma)
    monkeypatch.setattr(cli.gmail, "verbinde", lambda *a, **k: FakeGmail({}, {}))
    rc, out, err = firma.belege("entscheiden", "--nimm", h[:12])
    assert rc == 0, err
    assert firma.archiviert(h) == RECHNUNG_PDF
    (e,) = firma.index()
    assert e.quelle == "imap"
    assert firma.zustand()["anhaenge"] == {}
    assert firma.server.befehle[-1] == "LOGOUT"  # am Ende geschlossen
    pruefe_nur_lesend(firma.server)


@pytest.mark.parametrize("fehler", [ConnectionRefusedError(61, "Connection refused"), None], ids=["weg", "anmeldung"])
def test_260_ac7_entscheiden_nimm_firmenpostfach_nicht_erreichbar_exit_1(firma, monkeypatch, fehler):
    h = _offen_rechnung(firma)
    monkeypatch.setattr(cli.gmail, "verbinde", lambda *a, **k: FakeGmail({}, {}))
    if fehler is None:
        firma.passwort_datei.write_text("falsch-erfunden\n", encoding="utf-8")
    else:
        firma.server.fehler_verbindung = fehler
    rc, out, err = firma.belege("entscheiden", "--nimm", h[:12])
    assert rc == 1
    assert "Fehler beim Lesen des Firmenpostfachs:" in err and "Traceback" not in err
    assert PASSWORT not in out + err and "falsch-erfunden" not in out + err
    assert firma.zustand()["anhaenge"][h]["stand"] == "offen" and firma.archiv_dateien() == []


def test_260_ac8_relevanz_messen_holt_imap_belege_mit_schraegstrich_im_ordner(firma, monkeypatch):
    firma.konfig(ordner=["Rechnungen/2026"])
    firma.server.lege_ab("Rechnungen/2026", rechnung_mail())
    assert firma.belege("imap")[0] == 0
    (e,) = firma.index()
    assert e.quelle == "imap" and e.quell_id.startswith("imap:Rechnungen/2026:")
    firma.server.befehle.clear()
    monkeypatch.setattr(cli.gmail, "verbinde", lambda *a, **k: FakeGmail({}, {}))
    vorher = len(firma.claude.aufrufe)
    rc, out, err = firma.belege("relevanz", "--messen", "--ohne-browser")
    assert rc == 0, err
    assert "Gruppe a (archivierte Belege, bekannt relevant): 1 vorgelegt" in out
    assert "· 0 im Postfach nicht mehr gefunden" in out.splitlines()[0]
    assert len(firma.claude.aufrufe) == vorher + 1
    pruefe_nur_lesend(firma.server)


# ---- #277: Rechnung hinter einem Link auch im Firmenpostfach laden (wie #235 im Gmail-Weg) -----------------------
# Erfundener Lieferant und Link; der Abruf ist `linkabruf.lade` über das erfundene Netz aus test_linkabruf (ohne Netz).

LINK_277 = "https://api.lieferant.example/receipts/abc/download"
LINK_MAIL_277 = f"Guten Tag,\nIhre Quittung steht zum Herunterladen bereit:\n{LINK_277}\nIhre Lieferant AG\n"
LINK_PDF_277 = text_pdf(["Lieferant AG", "Muster GmbH, Musterweg 1, 12345 Musterstadt", "Rechnungsnummer: 4711",
                         "Rechnungsdatum 21.12.2026", "Summe 119,00 EUR"])


def _netz_277(firma, monkeypatch, antwort):
    """Ersetzt `linkabruf.lade` durch denselben Abruf über ein erfundenes Netz; zählt die abgerufenen Adressen."""
    from test_linkabruf import OEFFENTLICH, Netz

    from belege.eingang import linkabruf

    netz = Netz({"api.lieferant.example": [OEFFENTLICH]}, {("api.lieferant.example", "/receipts/abc/download"): antwort})
    echt, abgerufen = linkabruf.lade, []

    def lade(url, **_):
        abgerufen.append(url)
        return echt(url, aufloesen=netz.aufloesen, oeffnen=netz.oeffnen)
    monkeypatch.setattr(linkabruf, "lade", lade)
    return abgerufen


def test_277_link_rechnung_im_firmenpostfach_wird_mit_der_mail_archiviert(firma, monkeypatch):
    from test_linkabruf import Antwort

    abgerufen = _netz_277(firma, monkeypatch, Antwort(daten=LINK_PDF_277))
    roh = mail("Ihre Quittung", LINK_MAIL_277, von=VON_SHOP)
    uid = firma.server.lege_ab("INBOX", roh)
    rc, out, err = firma.belege("imap")
    assert rc == 0, err
    assert abgerufen == [LINK_277]
    kennung = f"imap:INBOX:{UV}:{uid}"
    eintraege = {e.quell_id: e for e in firma.index()}
    assert set(eintraege) == {f"{kennung}/link", f"{kennung}/mail"}
    assert {e.quelle for e in eintraege.values()} == {"imap"}
    link = eintraege[f"{kennung}/link"]
    assert link.dateiname == "Link_2026-12-22_Ihre_Quittung.pdf" and firma.archiviert(link.sha256) == LINK_PDF_277
    assert firma.archiviert(eintraege[f"{kennung}/mail"].sha256) == roh
    assert vorlage_offen(firma) == {}  # nichts liegt zur Prüfung offen
    pruefe_nur_lesend(firma.server)


def test_277_link_ohne_rechnung_bleibt_zur_pruefung_offen(firma, monkeypatch):
    from test_linkabruf import ANMELDESEITE, Antwort

    _netz_277(firma, monkeypatch, Antwort(daten=ANMELDESEITE))
    roh = mail("Ihre Quittung", LINK_MAIL_277, von=VON_SHOP)
    firma.server.lege_ab("INBOX", roh)
    rc, _, err = firma.belege("imap")
    assert rc == 0, err
    assert firma.index() == []  # weder Mail noch Link-Datei im Archiv
    assert list(vorlage_offen(firma)) == [sha(roh)]


def test_277_vorgemerkte_link_mail_kommt_mit_quelle_imap_ins_archiv(firma, monkeypatch):
    from test_linkabruf import Antwort

    _netz_277(firma, monkeypatch, Antwort(daten=LINK_PDF_277))
    roh = mail("Ihre Quittung", LINK_MAIL_277, von=VON_SHOP)
    uid = firma.server.lege_ab("INBOX", roh)
    h, eintrag = _offen("Mail.eml", roh, f"imap:INBOX:{UV}:{uid}", teil="mail", grund="Rechnung per Link, nicht geladen",
                        von=VON_SHOP, betreff="Ihre Quittung")
    firma.setze_zustand({"anhaenge": {h: eintrag}})
    monkeypatch.setattr(cli.gmail, "verbinde", lambda *a, **k: FakeGmail({}, {}))
    rc, _, err = firma.belege("entscheiden", "--nimm", h[:12])
    assert rc == 0, err
    eintraege = {e.quell_id: e for e in firma.index()}
    assert set(eintraege) == {f"imap:INBOX:{UV}:{uid}/link", f"imap:INBOX:{UV}:{uid}/mail"}
    assert {e.quelle for e in eintraege.values()} == {"imap"}


def vorlage_offen(firma) -> dict:
    from belege import vorlage

    return vorlage.mit_stand(firma.zustand(), vorlage.OFFEN)
