"""Belege aus dem Firmenpostfach per IMAP holen (#255, ADR-0035).

Nur lesend: Ordner werden mit EXAMINE geöffnet, Mails mit BODY.PEEK[] geholt (setzt kein „gelesen“); nichts wird
verschoben, markiert oder gelöscht. Je Mail gelten dieselben Regeln wie bei Gmail, mit demselben Code. Kennung einer
Mail: `imap:<ordner>:<uidvalidity>:<uid>`. Das Passwort steht nie in einer Ausgabe oder Fehlermeldung.
"""

from __future__ import annotations

import base64
import contextlib
import email
import email.policy
import imaplib
import logging
import re
import ssl
from collections.abc import Collection
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from .. import erkennung
from ..archiv import Archiv
from . import gmail
from .kern import sha256

PRAEFIX = "imap:"
STEMPEL = "imap_letzter_lauf"
MONATE = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
INTERNALDATE = re.compile(r'INTERNALDATE "\s?(\d{1,2})-(\w{3})-(\d{4}) (\d\d:\d\d:\d\d [+-]\d{4})"')

log = logging.getLogger(__name__)


class Fehler(Exception):
    """Nennt nur die Art des Fehlers, nie das Passwort oder Mailinhalte."""


IMAPFEHLER = (Fehler, imaplib.IMAP4.error)  # abort gehört dazu
LESEFEHLER = (*IMAPFEHLER, OSError)


def passwort(datei: Path) -> str:
    """Inhalt der Passwortdatei ohne Zeilenende; nur, wenn allein der Eigentümer sie lesen kann."""
    try:
        if datei.stat().st_mode & 0o077:
            raise Fehler(f"Passwortdatei {datei} ist für andere lesbar, bitte chmod 600")
        return datei.read_text(encoding="utf-8").rstrip("\r\n")
    except OSError:
        raise Fehler(f"Passwortdatei {datei} fehlt oder ist nicht lesbar") from None


def verbinde(konfig) -> imaplib.IMAP4_SSL:
    """Meldet sich über TLS mit geprüftem Zertifikat an (`konfig`: config.ImapKonfig)."""
    geheim = passwort(konfig.passwort_datei)
    try:
        conn = imaplib.IMAP4_SSL(konfig.host, konfig.port, ssl_context=ssl.create_default_context(), timeout=120)
    except OSError as ex:
        raise Fehler(f"Firmenpostfach {konfig.host} nicht erreichbar ({type(ex).__name__})") from None
    try:
        conn.login(konfig.benutzer, geheim)
    except (imaplib.IMAP4.error, OSError):
        schliesse(conn)
        raise Fehler("Anmeldung am Firmenpostfach gescheitert (Benutzer oder Passwort falsch)") from None
    return conn


def schliesse(conn) -> None:
    with contextlib.suppress(Exception):
        conn.logout()


class Bedarf:
    """Verbindet erst beim ersten Aufruf und dann nur einmal (Weiche für vorgemerkte Anhänge)."""

    def __init__(self, konfig):
        self.konfig, self.conn = konfig, None

    def __call__(self):
        if self.conn is None:
            if self.konfig is None:
                raise Fehler("Firmenpostfach nicht eingerichtet ([imap] fehlt in config.toml)")
            self.conn = verbinde(self.konfig)
        return self.conn

    def schliesse(self) -> None:
        if self.conn is not None:
            schliesse(self.conn)


def utf7(name: str) -> str:
    """Ordnername in modifiziertem UTF-7 (RFC 3501, 5.1.3): druckbares ASCII bleibt, „&“ wird „&-“, der Rest
    Base64 aus UTF-16BE mit „,“ statt „/“ zwischen „&“ und „-“."""
    teile = re.split(r"([^\x20-\x7e]+)", name)
    return "".join(t.replace("&", "&-") if i % 2 == 0 else
                   "&" + base64.b64encode(t.encode("utf-16-be")).decode().rstrip("=").replace("/", ",") + "-"
                   for i, t in enumerate(teile))


def _oeffne(conn, ordner: str) -> str | None:
    """Öffnet den Ordner nur lesend (EXAMINE); seine UIDVALIDITY, None, wenn es ihn nicht gibt."""
    name = '"' + utf7(ordner).replace("\\", "\\\\").replace('"', '\\"') + '"'
    if conn.select(name, readonly=True)[0] != "OK":
        return None
    wert = conn.response("UIDVALIDITY")[1][0]
    return wert.decode() if isinstance(wert, bytes) else str(wert)


def _uids(conn, seit: date | None, vor: date | None = None) -> list[str]:
    kriterien = [x for wort, tag in (("SINCE", seit), ("BEFORE", vor)) if tag
                 for x in (wort, f"{tag.day}-{MONATE[tag.month - 1]}-{tag.year}")] or ["ALL"]
    typ, daten = conn.uid("SEARCH", None, *kriterien)
    if typ != "OK":
        raise Fehler("Suche im Firmenpostfach gescheitert")
    return [u.decode() for u in (daten[0] or b"").split()]


def _eingang(kopf: bytes, mail) -> str:
    """Eingang laut Server (INTERNALDATE), sonst laut Date-Kopf, in UTC wie bei Gmail."""
    m = INTERNALDATE.search(kopf.decode("ascii", "replace"))
    try:
        zeit = (datetime.strptime(f"{m[1]} {MONATE.index(m[2]) + 1} {m[3]} {m[4]}", "%d %m %Y %H:%M:%S %z") if m
                else mail["Date"].datetime)
        return zeit.astimezone(timezone.utc).isoformat(timespec="seconds")
    except (AttributeError, TypeError, ValueError):
        return ""


def _blaetter(teil, nummer: str = ""):
    """(IMAP-Teilnummer, Teil) für jeden Blatt-Teil, auch in weitergeleiteten Mails."""
    if teil.get_content_type() == "message/rfc822" and teil.is_multipart():
        teil = teil.get_payload(0)
        if not teil.is_multipart():
            yield f"{nummer}.1", teil
            return
    if teil.is_multipart():
        for i, unter in enumerate(teil.get_payload(), 1):
            yield from _blaetter(unter, f"{nummer}.{i}" if nummer else str(i))
    else:
        yield nummer or "1", teil


def _lies(conn, kennung: str, uid: str) -> tuple[list[gmail.Fund], gmail.Fund] | None:
    """Die Anhänge einer Mail und die ganze Mail (.eml) als Funde; None, wenn es die Mail nicht mehr gibt."""
    typ, daten = conn.uid("FETCH", uid, "(INTERNALDATE BODY.PEEK[])")
    teile = [d for d in daten or [] if isinstance(d, tuple)]
    if typ != "OK" or not teile:
        return None
    kopf, roh = teile[0]
    mail = email.message_from_bytes(roh, policy=email.policy.default)
    empfangen = _eingang(kopf, mail)
    info = {k: (str(mail[n]) if mail[n] is not None else None)
            for k, n in (("von", "From"), ("betreff", "Subject"), ("datum", "Date"), ("message_id", "Message-ID"))}
    massen = mail["List-Unsubscribe"] is not None
    anhaenge = [gmail.Fund(kennung, nr, t.get_filename(), inhalt, empfangen, info, massen, quelle="imap")
                for nr, t in _blaetter(mail) if t.get_filename() and (inhalt := t.get_payload(decode=True))]
    name = f"Mail_{empfangen[:10]}_{gmail._kurzform(info['betreff'] or '')}.eml"
    ganz = gmail.Fund(kennung, gmail.MAIL_TEIL, name, roh, empfangen, info, massen, erkennung.mail_text(roh), "imap")
    return anhaenge, ganz


def _je_mail(conn, ordner: list[str], seit: date | None, vor: date | None = None, fehlend: list[str] | None = None):
    """(Kennung, UID) je Mail ab `seit` (und vor `vor`), Ordner für Ordner; der Ordner der Mail ist dabei geöffnet. #514: Nur
    der erste Ordner muss da sein; fehlt ein weiterer (Archivordner), warnt das Protokoll, er kommt in `fehlend` und der
    Rest wird gelesen."""
    for i, name in enumerate(ordner):
        uidvalidity = _oeffne(conn, name)
        if uidvalidity is None:
            fehlt = f"Ordner {name} im Firmenpostfach nicht gefunden"
            if i == 0:
                raise Fehler(fehlt)
            log.warning("%s, übrige Ordner gelesen", fehlt)
            if fehlend is not None:
                fehlend.append(name)
            continue
        for uid in _uids(conn, seit, vor):
            yield f"{PRAEFIX}{name}:{uidvalidity}:{uid}", uid


def kennungen(conn, ordner: list[str], seit: date | None, fehlend: list[str] | None = None) -> list[str]:
    """#504: die Kennungen aller Mails im Suchfenster, ohne sie zu laden."""
    return [kennung for kennung, _ in _je_mail(conn, ordner, seit, fehlend=fehlend)]


def _mails(conn, ordner: list[str], seit: date | None, fehlend: list[str]):
    """Jede Mail einmal, auch wenn sie während des Lesens in einen späteren Ordner verschoben wird (#514)."""
    gesehen = set()
    for kennung, uid in _je_mail(conn, ordner, seit, fehlend=fehlend):
        gelesen = _lies(conn, kennung, uid)
        if gelesen is not None and (h := sha256(gelesen[1].daten)) not in gesehen:
            gesehen.add(h)
            yield gelesen


def importiere(conn, archiv: Archiv, *, ordner: list[str], seit: date | None, endungen: list[str],
               min_bildgroesse_kb: int, index_pfad: Path | None, regeln: erkennung.Regeln, stichwoerter: list[str],
               trocken: bool = False, bestand: erkennung.Bekannt | None = None, weglassen: Collection[str] = (),
               relevanz=None, geprueft: Collection[str] = (), linkabruf=None, schutz=None) -> gmail.Bericht:
    """Wie `gmail.importiere`: Anhänge nach Endung, Größe und Regeln; eine Mail ohne Anhang nur, wenn Betreff oder Text
    eines der `stichwoerter` als ganzes Wort enthält (Groß/Klein egal), als ganze Mail (.eml). #277: Mit `linkabruf`
    (etwa `linkabruf.lade`) kommt die Rechnung hinter einem Link mit der Mail ins Archiv, wie im Gmail-Weg (#235)."""
    bericht, kandidaten, ohne = gmail.Bericht(), [], []
    stichwort = re.compile(r"\b(?:" + "|".join(map(re.escape, stichwoerter)) + r")\b", re.I) if stichwoerter else None
    for anhaenge, ganz in _mails(conn, ordner, seit, bericht.fehlende_ordner):
        bericht.mails += 1
        if anhaenge:
            kandidaten += gmail.vorpruefe(anhaenge, ganz.empfangen, ganz.info, endungen, min_bildgroesse_kb, bericht)
        elif stichwort and stichwort.search(f"{ganz.info['betreff'] or ''}\n{ganz.text}"):
            ohne.append(ganz)
    bekannt = bestand or erkennung.Bekannt()
    kandidaten = gmail._belege(kandidaten, archiv, regeln, bekannt, bericht, weglassen)
    for fund in ohne:
        kandidaten += gmail.beurteile_ohne_anhang(fund, archiv, regeln, bekannt, bericht, weglassen, linkabruf)
    gmail.abschliesse(archiv, kandidaten, bericht, index_pfad, trocken, weglassen, relevanz, geprueft, schutz)
    return bericht


def _passend(conn, kennung: str, uid: str, pruefsumme: str) -> gmail.Fund | None:
    """Der Anhang (oder die ganze Mail) mit dieser Prüfsumme aus einer Mail des geöffneten Ordners."""
    gelesen = _lies(conn, kennung, uid)
    funde = [*gelesen[0], gelesen[1]] if gelesen else []
    return next((f for f in funde if sha256(f.daten) == pruefsumme), None)


def hole(conn, kennung: str, pruefsumme: str, ordner: Collection[str] = (), datum: str | None = None) -> gmail.Fund | None:
    """Lädt einen vorgemerkten Anhang (oder die ganze Mail) erneut. #514: Liegt die Mail nicht mehr dort (verschoben oder
    neue UIDVALIDITY), sucht die Prüfsumme sie in den eingestellten `ordner` unter den Mails um den Eingangstag `datum`
    (JJJJ-MM-TT, UTC; je ein Tag Spielraum, weil der Server in seiner Zeitzone sucht). None, wenn es sie nicht mehr gibt."""
    name, uidvalidity, uid = kennung[len(PRAEFIX):].rsplit(":", 2)
    if _oeffne(conn, name) == uidvalidity and (fund := _passend(conn, kennung, uid, pruefsumme)) is not None:
        return fund
    try:
        tag = date.fromisoformat(datum or "")
    except ValueError:
        return None
    mails = _je_mail(conn, list(ordner), tag - timedelta(days=1), tag + timedelta(days=2))
    return next((f for k, u in mails if k != kennung and (f := _passend(conn, k, u, pruefsumme)) is not None), None)


def hole_vorgemerkt(service, postfach, mail_id: str, pruefsumme: str, datum: str | None = None) -> gmail.Fund | None:
    """Weiche: je nach Kennung aus dem Firmenpostfach (`postfach()` verbindet bei Bedarf) oder aus Gmail. `datum`: der
    Eingangstag, um eine verschobene Mail im Firmenpostfach wiederzufinden (#514)."""
    if not mail_id.startswith(PRAEFIX):
        return gmail.hole(service, mail_id, pruefsumme)
    try:
        return hole(postfach(), mail_id, pruefsumme, postfach.konfig.ordner, datum)
    except (imaplib.IMAP4.error, OSError) as ex:  # nur die Art des Fehlers, nie Inhalte; Gmail-Fehler bleiben, wie sie sind
        raise Fehler(f"Verbindung zum Firmenpostfach abgebrochen ({type(ex).__name__})") from None
