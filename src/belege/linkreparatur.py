"""#278: Schon archivierte Mails mit Rechnungslink nachladen und an dieselben Zahlungen wie die Mail hängen.

Nur ergänzen: erst das Archiv, dann die Datenbank; nichts wird ersetzt oder gelöscht. Mit `trocken` nur lesen.
"""

from __future__ import annotations

import contextlib
from pathlib import Path

from . import erkennung, manifest
from .archiv import Archiv, dokument_schluessel
from .eingang.gmail import LINK_TEIL, MAIL_TEIL, Bericht, Fund, mit_link, nimm_fund
from .eingang.kern import sha256

QUELLEN = ("gmail", "imap")


def _mail_fund(archiv: Archiv, e: manifest.Eintrag) -> Fund | None:
    """Die archivierte Mail als Fund, wenn ihr Text einen Rechnungslink trägt (wie `vorlage.mit_rechnung`); sonst None."""
    text = erkennung.mail_text(archiv.lese(dokument_schluessel(e.sha256)))
    if not erkennung.rechnungslinks(text):
        return None
    mail_id = e.quell_id.rsplit("/", 1)[0]
    info = {"betreff": "", **e.quell_info}
    return Fund(mail_id, MAIL_TEIL, e.dateiname, b"", e.empfangen_am or "", info, False, text, e.quelle)


def _zuordnen(speicher, paare: list, mail_sha: str, datei_sha: str, jetzt: str, trocken: bool) -> int | None:
    """Zahl der neuen Zeilen für die Datei; None, wenn sie schon einer anderen Zahlung gehört."""
    eigene = {f for f, s in paare if s == mail_sha}
    datei = {f for f, s in paare if s == datei_sha}
    if datei - eigene:
        return None
    fehlend = eigene - datei
    n = len(fehlend)
    if fehlend and not trocken:
        n = speicher.ergaenze_wie(mail_sha, datei_sha, jetzt)
    paare.extend((f, datei_sha) for f in fehlend)  # im Trockenlauf nur im Speicher
    return n


def _eine(archiv, index_pfad, speicher, paare, abruf, regeln, jetzt, trocken, e, links, shas, schutz) -> str | None:
    """Ergebnis zu einem Index-Eintrag; None, wenn er kein Kandidat ist. `links` (Schlüssel -> Prüfsumme) und `shas`
    (alle Prüfsummen im Index) werden nach dem Ablegen fortgeschrieben, auch im Trockenlauf nur im Speicher."""
    fund = _mail_fund(archiv, e)
    if fund is None:
        return None
    schluessel = (e.quelle, f"{fund.mail_id}/{LINK_TEIL}")
    datei_sha, neu = links.get(schluessel), False
    if datei_sha is None:
        link, grund = mit_link(fund, abruf, regeln or erkennung.Regeln(), erkennung.Bekannt())
        if link is None:
            return f"nicht ladbar: {grund}"
        link.quelle, datei_sha = e.quelle, sha256(link.daten)
    with contextlib.nullcontext() if trocken else schutz() as weg:  # #503: erst nach dem Laden
        if datei_sha in (weg or ()):  # auch eben erst, während des Ladens
            return "in BuHa weggelassen"
        if datei_sha not in shas:  # liegt die Datei schon unter anderer quell_id im Archiv: nur zuordnen (F001)
            if not trocken:
                nimm_fund(archiv, link, Bericht(), index_pfad)
            links[schluessel], neu = datei_sha, True
            shas.add(datei_sha)
        n = _zuordnen(speicher, paare, e.sha256, datei_sha, jetzt, trocken)
    if n is None:
        return "Datei gehört schon zu einer anderen Zahlung"
    if neu:
        return f"nachgeladen, an {n} Zahlung(en)" if n else "nachgeladen, ohne Zahlung"
    return "nur Zuordnung ergänzt" if n else "schon vollständig"


def nachladen(archiv: Archiv, index_pfad: Path, speicher, abruf, regeln, jetzt: str,
              trocken: bool = False, schutz=contextlib.nullcontext) -> list[tuple[str, str]]:
    """Je Kandidat (Mail aus Gmail oder dem Firmenpostfach mit Rechnungslink) Dateiname der Mail und Ergebnis."""
    eintraege = manifest.lese_index(index_pfad)
    links = {(e.quelle, e.quell_id): e.sha256 for e in eintraege if e.quell_id}
    shas = {e.sha256 for e in eintraege}
    paare = speicher.lese()[1]
    ergebnisse = []
    for e in eintraege:
        if e.quelle not in QUELLEN or not (e.quell_id or "").endswith(f"/{MAIL_TEIL}"):
            continue
        ergebnis = _eine(archiv, index_pfad, speicher, paare, abruf, regeln, jetzt, trocken, e, links,
                         shas, schutz)
        if ergebnis is not None:
            vorgesehen = trocken and ergebnis.startswith(("nachgeladen", "nur Zuordnung"))
            ergebnisse.append((e.dateiname, f"{ergebnis} (vorgesehen)" if vorgesehen else ergebnis))
    return ergebnisse
