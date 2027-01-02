"""Belege aus Gmail holen.

Liest nur (Scope gmail.readonly): Mails werden weder verändert noch gelabelt.
Welche Mails Belege enthalten, bestimmt die Gmail-Suche in config.toml. Doppelte
Läufe sind unschädlich, weil das Archiv jedes Dokument über den Hash nur einmal
aufnimmt.
"""

from __future__ import annotations

import base64
import email
import email.policy
import re
from collections.abc import Collection, Iterator
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from .. import erkennung
from ..archiv import Archiv, meta_schluessel
from ..formate import mime_typ
from .kern import nimm_auf, sha256, soll_aufnehmen

SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]

# Gmail begrenzt die Abfragen pro Minute. Die Google-Bibliothek wartet zwischen den
# Versuchen immer länger; acht Versuche überbrücken das Minutenfenster.
VERSUCHE = 8
MAIL_TEIL = "mail"  # #154: Teil-Kennung der Mail selbst (Rechnung im Mailtext, Original als .eml)
LINK_TEIL = "link"  # #235: Teil-Kennung der Datei hinter dem Rechnungslink


def verbinde(credentials: Path, token: Path, browser: bool = True):
    """Meldet sich bei Gmail an. Beim ersten Mal öffnet sich die Google-Anmeldung."""
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build

    creds = None
    if token.exists():
        creds = Credentials.from_authorized_user_file(str(token), SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not credentials.exists():
                raise FileNotFoundError(
                    f"{credentials} fehlt – OAuth-Client anlegen, siehe docs/einrichtung.md"
                )
            flow = InstalledAppFlow.from_client_secrets_file(str(credentials), SCOPES)
            creds = flow.run_local_server(port=0, open_browser=browser)
        token.write_text(creds.to_json(), encoding="utf-8")
        token.chmod(0o600)
    return build("gmail", "v1", credentials=creds, cache_discovery=False)


@dataclass
class Anhang:
    teil_id: str
    dateiname: str
    mime: str
    attachment_id: str | None
    daten_b64: str | None


@dataclass
class Fund:
    """Ein Anhang mit Inhalt, bevor über ihn entschieden ist."""

    mail_id: str
    teil_id: str
    dateiname: str
    daten: bytes
    empfangen: str
    info: dict
    massenmail: bool
    text: str = ""
    quelle: str = "gmail"  # #255: "imap" für das Firmenpostfach


@dataclass
class Bericht:
    mails: int = 0
    neu: list = field(default_factory=list)  # Eintrag
    doppelt: list = field(default_factory=list)  # Eintrag, im Probelauf Fund
    uebersprungen: list = field(default_factory=list)  # (Betreff, Dateiname, Grund)
    vorgesehen: list = field(default_factory=list)  # nur Probelauf: Fund
    unklar: list = field(default_factory=list)  # (Fund, Grund): nicht archiviert, bitte ansehen
    ohne_anhang: list = field(default_factory=list)  # (Datum, Von, Betreff)
    kein_beleg: set = field(default_factory=set)  # Prüfsummen, nach den Regeln ausgelassen
    fehlende_ordner: list = field(default_factory=list)  # #514: eingestellte Ordner, die das Firmenpostfach nicht hergab
    relevanz: dict = field(default_factory=dict)  # #163: Prüfsumme -> relevanz.Urteil zu einem unklaren Fund


def _anhaenge(teil: dict) -> Iterator[Anhang]:
    """Geht rekursiv durch alle MIME-Teile, auch weitergeleitete Mails."""
    dateiname = teil.get("filename") or ""
    body = teil.get("body", {})
    if dateiname and (body.get("attachmentId") or body.get("data")):
        yield Anhang(
            teil_id=teil.get("partId", ""),
            dateiname=dateiname,
            mime=teil.get("mimeType", ""),
            attachment_id=body.get("attachmentId"),
            daten_b64=body.get("data"),
        )
    for unterteil in teil.get("parts", []) or []:
        yield from _anhaenge(unterteil)


def _kopf(nachricht: dict, name: str) -> str | None:
    for h in nachricht.get("payload", {}).get("headers", []):
        if h.get("name", "").lower() == name.lower():
            return h.get("value")
    return None


def _b64(daten: str) -> bytes:
    return base64.urlsafe_b64decode(daten + "=" * (-len(daten) % 4))


def _nachrichten_ids(service, suche: str) -> Iterator[str]:
    seite = None
    while True:
        anfrage = service.users().messages().list(userId="me", q=suche, pageToken=seite)
        antwort = anfrage.execute(num_retries=VERSUCHE)
        for m in antwort.get("messages", []) or []:
            yield m["id"]
        seite = antwort.get("nextPageToken")
        if not seite:
            return


def kennungen(service, suchen: list[str], seit: date | None) -> list[str]:
    """#504: die Kennungen aller Mails im Suchfenster, ohne sie zu laden."""
    return sorted({m for s in suchen for m in _nachrichten_ids(service, suche_mit_zeitraum(s, seit))})


def suche_mit_zeitraum(suche: str, seit: date | None) -> str:
    return f"{suche} after:{seit:%Y/%m/%d}" if seit else suche


def _lade(service, mid: str, anhang: Anhang) -> bytes:
    if anhang.daten_b64 is not None:
        return _b64(anhang.daten_b64)
    anfrage = service.users().messages().attachments().get(userId="me", messageId=mid, id=anhang.attachment_id)
    return _b64(anfrage.execute(num_retries=VERSUCHE)["data"])


def _funde(service, mid: str) -> tuple[str, dict, list[Fund]]:
    """Alle Anhänge einer Mail samt Eingangszeit und Kopfdaten."""
    nachricht = service.users().messages().get(userId="me", id=mid, format="full").execute(num_retries=VERSUCHE)
    eingang_ms = int(nachricht.get("internalDate", "0"))
    empfangen = datetime.fromtimestamp(eingang_ms / 1000, tz=timezone.utc).isoformat(timespec="seconds")
    info = {
        "von": _kopf(nachricht, "From"),
        "betreff": _kopf(nachricht, "Subject"),
        "datum": _kopf(nachricht, "Date"),
        "message_id": _kopf(nachricht, "Message-ID"),
    }
    massenmail = _kopf(nachricht, "List-Unsubscribe") is not None
    return empfangen, info, [
        Fund(mid, a.teil_id, a.dateiname, _lade(service, mid, a), empfangen, info, massenmail)
        for a in _anhaenge(nachricht.get("payload", {}))
    ]


def _kurzform(betreff: str) -> str:
    return re.sub(r"\W+", "_", betreff).strip("_")[:40] or "ohne_Betreff"


def _mail_fund(service, mid: str) -> Fund | None:
    """#154: Die ganze Mail in Rohform als Fund (.eml), mit ihrem lesbaren Text; None ohne Rohform."""
    antwort = service.users().messages().get(userId="me", id=mid, format="raw").execute(num_retries=VERSUCHE)
    if not antwort.get("raw"):
        return None
    daten = _b64(antwort["raw"])
    mail = email.message_from_bytes(daten, policy=email.policy.default)
    eingang_ms = int(antwort.get("internalDate", "0"))
    empfangen = datetime.fromtimestamp(eingang_ms / 1000, tz=timezone.utc).isoformat(timespec="seconds")
    kopf = {k: (str(mail[n]) if mail[n] is not None else None)
            for k, n in (("von", "From"), ("betreff", "Subject"), ("datum", "Date"), ("message_id", "Message-ID"))}
    name = f"Mail_{empfangen[:10]}_{_kurzform(kopf['betreff'] or '')}.eml"
    return Fund(mid, MAIL_TEIL, name, daten, empfangen, kopf, mail["List-Unsubscribe"] is not None,
                erkennung.mail_text(daten))


def hole(service, mail_id: str, pruefsumme: str) -> Fund | None:
    """Lädt einen vorgemerkten Anhang erneut, sonst die Mail selbst (#154), wenn ihr Hash passt; None, wenn es ihn im
    Postfach nicht mehr gibt."""
    from googleapiclient.errors import HttpError

    try:
        treffer = next((f for f in _funde(service, mail_id)[2] if sha256(f.daten) == pruefsumme), None)
        if treffer is None:
            mail = _mail_fund(service, mail_id)
            treffer = mail if mail is not None and sha256(mail.daten) == pruefsumme else None
    except HttpError as ex:
        if ex.status_code == 404:
            return None
        raise
    return treffer


def suche_funde(service, suchen: list[str], hoechstens: int = 20) -> list[Fund]:
    """#173: Funde zu den Treffern der Suchen, jede Mail einmal, höchstens `hoechstens` Mails: ihre Anhänge, ohne Anhang die
    Mail selbst (teil_id MAIL_TEIL, wenn es ihre Rohform gibt). Nur lesend, nimmt nichts auf."""
    ids: dict[str, None] = {}
    for suche in suchen:
        for mid in _nachrichten_ids(service, suche):
            if len(ids) >= hoechstens:
                break
            ids[mid] = None
    funde = []
    for mid in ids:
        anhaenge = _funde(service, mid)[2]
        funde += anhaenge or [f for f in [_mail_fund(service, mid)] if f is not None]
    return funde


def importiere(
    service,
    archiv: Archiv,
    *,
    suche: str,
    seit: date | None,
    endungen: list[str],
    min_bildgroesse_kb: int,
    index_pfad: Path | None,
    trocken: bool = False,
    regeln: erkennung.Regeln | None = None,
    bestand: erkennung.Bekannt | None = None,
    weglassen: Collection[str] = (),
    suche_mail: str = "",
    relevanz=None,
    geprueft: Collection[str] = (),
    linkabruf=None,
    bestaetigung=None,
    schutz=None,
) -> Bericht:
    """Ohne `regeln` kommt jeder Anhang mit passender Endung ins Archiv, außer seine
    Prüfsumme steht in `weglassen`. Mit `suche_mail` holt ein zweiter Suchlauf Mails ohne Anhang und
    nimmt die Mail selbst auf, wenn die Regeln sie als Beleg erkennen (#154). Mit `relevanz` (#163) beurteilt diese Stufe
    jeden unklaren Fund, dessen Prüfsumme nicht in `geprueft` steht; das Urteil steht in `Bericht.relevanz`. Mit `linkabruf`
    (#235, etwa `linkabruf.lade`) lädt die zweite Stufe die Datei hinter einem Rechnungslink; ohne ihn wird nichts geladen.
    #350: `bestaetigung` (Fund → bool, nur aus der Nachsuche) reicht bis `beurteile_ohne_anhang`. `schutz`: siehe `abschliesse`."""
    bericht = Bericht()
    kandidaten: list[Fund] = []
    for mid in _nachrichten_ids(service, suche_mit_zeitraum(suche, seit)):
        empfangen, info, funde = _funde(service, mid)
        bericht.mails += 1
        kandidaten += vorpruefe(funde, empfangen, info, endungen, min_bildgroesse_kb, bericht)

    bekannt = bestand or erkennung.Bekannt()
    if regeln is not None:
        kandidaten = _belege(kandidaten, archiv, regeln, bekannt, bericht, weglassen)
    if suche_mail:
        kandidaten += _mails_ohne_anhang(service, suche_mit_zeitraum(suche_mail, seit), archiv,
                                         regeln or erkennung.Regeln(), bekannt, bericht, weglassen, linkabruf,
                                         bestaetigung)
    abschliesse(archiv, kandidaten, bericht, index_pfad, trocken, weglassen, relevanz, geprueft, schutz)
    return bericht


def vorpruefe(funde: list[Fund], empfangen: str, info: dict, endungen: list[str], min_bildgroesse_kb: int,
              bericht: Bericht) -> list[Fund]:
    """Endungs- und Größenprüfung der Anhänge einer Mail; ohne passenden Anhang steht die Mail in `ohne_anhang`."""
    gut = []
    for fund in funde:
        ok, grund = soll_aufnehmen(fund.dateiname, fund.daten, endungen, min_bildgroesse_kb)
        if ok:
            gut.append(fund)
        else:
            bericht.uebersprungen.append((info["betreff"], fund.dateiname, grund))
    if not gut:
        bericht.ohne_anhang.append((empfangen[:10], info["von"], info["betreff"]))
    return gut


def abschliesse(archiv: Archiv, kandidaten: list[Fund], bericht: Bericht, index_pfad: Path | None, trocken: bool,
                weglassen: Collection[str], relevanz, geprueft: Collection[str], schutz=None) -> None:
    """Nimmt die Kandidaten auf (außer Weggelassenem) und legt unklare Funde der Relevanzstufe vor (#163). #503: `schutz()`
    (`kern.archivierschutz`) hält die Schreibsperre um jedes neue Ablegen und nennt, was BuHa inzwischen weggelassen hat.
    Die Datei hinter einem Rechnungslink folgt ihrer Mail: Ist die inzwischen weggelassen oder archiviert, hat BuHa entschieden."""
    for gruppe in _mit_mail(kandidaten):
        gruppe = [(sha256(f.daten), f) for f in gruppe]
        mail = gruppe[-1][0]
        if mail in weglassen:
            continue
        gruppe = [(h, f) for h, f in gruppe if h not in weglassen]
        if schutz is None or trocken or all(archiv.existiert(meta_schluessel(h)) for h, _ in gruppe):  # nichts zu schreiben
            for _, fund in gruppe:
                nimm_fund(archiv, fund, bericht, index_pfad, trocken)
            continue
        with schutz() as jetzt_weg:
            if len(gruppe) > 1 and (mail in jetzt_weg or archiv.existiert(meta_schluessel(mail))):
                gruppe = gruppe[1:]
            for h, fund in gruppe:
                if h not in jetzt_weg:
                    nimm_fund(archiv, fund, bericht, index_pfad)
    for fund, grund in bericht.unklar if relevanz is not None else ():
        h = sha256(fund.daten)
        if h not in geprueft and h not in bericht.relevanz:
            bericht.relevanz[h] = relevanz.beurteile(fund, grund)


def _mit_mail(kandidaten: list[Fund]) -> Iterator[list[Fund]]:
    """Je Kandidat eine Gruppe; die Datei hinter dem Link zusammen mit ihrer Mail, die `beurteile_ohne_anhang` gleich danach nennt."""
    link = []
    for fund in kandidaten:
        if fund.teil_id == LINK_TEIL:
            link = [fund]
        else:
            yield [*link, fund]
            link = []
    if link:
        yield link


def _belege(funde: list[Fund], archiv: Archiv, regeln, bekannt, bericht: Bericht, weglassen) -> list[Fund]:
    """Wendet die Erkennungsregeln an. Erst alle Texte lesen: Zahlungsbestätigungen und
    Fahrscheine lassen sich nur beurteilen, wenn die zugehörige Rechnung bekannt ist."""
    for fund in funde:
        if mime_typ(fund.daten, fund.dateiname) == "application/pdf":
            fund.text = erkennung.pdf_text(fund.daten)
            erkennung.merke(bekannt, fund.text, regeln)
    aufnehmen, vorgelegt = [], set()
    for fund in funde:
        h = sha256(fund.daten)
        if h in weglassen:
            continue
        if archiv.existiert(meta_schluessel(h)):
            aufnehmen.append(fund)  # zählt als „schon vorhanden“
            continue
        urteil = erkennung.beurteile(fund.dateiname, fund.daten, fund.text, regeln, bekannt, massenmail=fund.massenmail)
        if urteil.art == erkennung.BELEG:
            aufnehmen.append(fund)
        elif urteil.art == erkennung.KEIN_BELEG:
            bericht.kein_beleg.add(h)
            bericht.uebersprungen.append((fund.info["betreff"], fund.dateiname, urteil.grund))
        elif h not in vorgelegt:
            vorgelegt.add(h)
            bericht.unklar.append((fund, urteil.grund))
    return aufnehmen


def _mails_ohne_anhang(service, suche: str, archiv: Archiv, regeln, bekannt, bericht: Bericht,
                       weglassen, linkabruf=None, bestaetigung=None) -> list[Fund]:
    """#154: Beurteilt Mails ohne Anhang nach Betreff, Text und Kopfzeilen; nach den Anhängen, damit schon als PDF
    bekannte Rechnungsnummern zählen."""
    aufnehmen = []
    for mid in _nachrichten_ids(service, suche):
        fund = _mail_fund(service, mid)
        if fund is None:
            continue
        bericht.mails += 1
        aufnehmen += beurteile_ohne_anhang(fund, archiv, regeln, bekannt, bericht, weglassen, linkabruf, bestaetigung)
    return aufnehmen


def beurteile_ohne_anhang(fund: Fund, archiv: Archiv, regeln, bekannt, bericht: Bericht, weglassen,
                          linkabruf=None, bestaetigung=None) -> list[Fund]:
    """Beurteilt eine ganze Mail (.eml) nach Betreff und Text; gibt zurück, was aufgenommen wird (auch „schon
    vorhanden“). Mit `linkabruf` (#235) erst die Datei hinter dem Rechnungslink, dann die Mail. #350: Ist sie aus einem
    lockerbaren Grund kein Beleg und gilt `bestaetigung(fund)`, wird sie als Bestätigung einer genannten Quelle
    aufgenommen."""
    h = sha256(fund.daten)
    if h in weglassen:
        return []
    if archiv.existiert(meta_schluessel(h)):
        return [fund]  # zählt als „schon vorhanden“
    betreff = fund.info["betreff"] or ""
    urteil = erkennung.beurteile_mail(betreff, fund.text, regeln, bekannt, massenmail=fund.massenmail)
    lockerbar = urteil.grund in erkennung.LOCKERBAR
    if urteil.grund == erkennung.PER_LINK and linkabruf is not None:
        geliefert = []  # #350: PER_LINK ist nur lockerbar, wenn kein Link eine Datei geliefert hat

        def abruf(url):
            ergebnis = linkabruf(url)
            geliefert.append(ergebnis.daten is not None)
            return ergebnis

        link, grund = mit_link(fund, abruf, regeln, bekannt)
        if link is not None:
            return [link, fund]  # erst die Datei: fehlt sie nach einem Abbruch, lädt der nächste Lauf sie neu
        urteil, lockerbar = erkennung.Urteil(erkennung.UNKLAR, grund), not any(geliefert)
    if lockerbar and urteil.art != erkennung.BELEG and bestaetigung is not None and bestaetigung(fund):
        urteil = erkennung.Urteil(erkennung.BELEG, erkennung.BESTAETIGUNG)
    if urteil.art == erkennung.KEIN_BELEG:
        bericht.kein_beleg.add(h)
        bericht.uebersprungen.append((betreff, fund.dateiname, urteil.grund))
    elif urteil.art != erkennung.BELEG:
        bericht.unklar.append((fund, urteil.grund))
    return [fund] if urteil.art == erkennung.BELEG else []


def mit_link(fund: Fund, linkabruf, regeln, bekannt) -> tuple[Fund | None, str]:
    """#235: Lädt die Rechnungslinks der Mail der Reihe nach; die erste Datei, die die Erkennung als Beleg einstuft, als
    Fund. Sonst None und der Grund zum ersten Link. #249: auch beim Archivieren und Zuordnen (`vorlage.mit_rechnung`)."""
    gruende = []
    for url in erkennung.rechnungslinks(fund.text):
        ergebnis = linkabruf(url)
        if ergebnis.daten is None:
            gruende.append(ergebnis.grund)
            continue
        name = f"Link_{fund.empfangen[:10]}_{_kurzform(fund.info['betreff'] or '')}{ergebnis.endung}"
        text = erkennung.pdf_text(ergebnis.daten) if ergebnis.endung == ".pdf" else ""
        link = Fund(fund.mail_id, LINK_TEIL, name, ergebnis.daten, fund.empfangen, fund.info, False, text, fund.quelle)
        # neutraler Name: der aus dem Betreff gebildete trüge das Belegwort der Mail und zählte schon als Merkmal
        urteil = erkennung.beurteile(f"link{ergebnis.endung}", link.daten, text, regeln, bekannt)
        if urteil.art == erkennung.BELEG:
            return link, ""
        gruende.append(f"Link-Datei: {urteil.grund}")
    return None, (gruende or [erkennung.PER_LINK])[0]


def nimm_fund(
    archiv: Archiv, fund: Fund, bericht: Bericht, index_pfad: Path | None, trocken: bool = False
) -> None:
    if trocken:
        if archiv.existiert(meta_schluessel(sha256(fund.daten))):
            bericht.doppelt.append(fund)
            return
        bericht.vorgesehen.append(fund)
        return
    erg = nimm_auf(
        archiv,
        fund.daten,
        dateiname=fund.dateiname,
        quelle=fund.quelle,
        quell_id=f"{fund.mail_id}/{fund.teil_id}",
        quell_info=fund.info,
        empfangen_am=fund.empfangen,
        index_pfad=index_pfad,
    )
    (bericht.neu if erg.neu else bericht.doppelt).append(erg.eintrag)


def startdatum(zustand: dict, ueberlappung_tage: int = 3, schluessel: str = "gmail_letzter_lauf") -> date | None:
    """Ab wann gesucht wird: letzter Lauf minus Überlappung. Erster Lauf: alles. `schluessel`: Stempel im Zustand."""
    letzter = zustand.get(schluessel)
    if not letzter:
        return None
    return date.fromisoformat(letzter[:10]) - timedelta(days=ueberlappung_tage)


def schliesst_an(zustand: dict, seit: date | None, schluessel: str = "gmail_letzter_lauf") -> bool:
    """Ob ein Lauf ab `seit` lückenlos an den letzten anschließt und als neuer Stand gelten darf.
    Beim allerersten Lauf bestimmt `seit` bewusst den Anfang."""
    bisher = startdatum(zustand, schluessel=schluessel)
    return seit is None or bisher is None or seit <= bisher
