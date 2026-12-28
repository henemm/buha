"""PDF-Fassung eines Mail-Belegs (#357, Nachtrag zu ADR-0022): Betreff, Kopf wie im Mailprogramm, darunter der Text.

Original bleibt die Mail (.eml) unter dokumente/<sha256>. Die Fassung liegt zusätzlich unter fassungen/<sha256>.pdf, genau
einmal geschrieben und nie geändert; der Schlüssel verknüpft sie mit dem Original. Gleiche Mail ergibt gleiche Bytes (pdf.py),
deshalb ist eine noch nicht abgelegte Fassung, frisch erzeugt, dieselbe Datei.
"""
from __future__ import annotations

import email
import email.policy
import email.utils
import hashlib
import json

from . import erkennung, pdf, texte_de
from .archiv import Archiv, dokument_schluessel, meta_schluessel

MAIL = "message/rfc822"
T = texte_de.MAILFASSUNG


def schluessel(sha256: str) -> str:
    return f"fassungen/{sha256}.pdf"


def _kopf(mail, name: str) -> str:
    try:
        return " ".join(str(mail[name] or "").split())
    except Exception:  # kaputte Kopfzeile: weglassen
        return ""


def _datum(mail) -> str:
    roh = _kopf(mail, "date")
    try:
        d = email.utils.parsedate_to_datetime(roh)
    except (TypeError, ValueError):
        return roh
    zone = d.strftime("%z")
    return d.strftime("%d.%m.%Y, %H:%M Uhr") + (f" (UTC{zone[:3]}:{zone[3:]})" if zone else "")


def erzeuge(daten: bytes) -> bytes:
    """Das PDF zur Mail: Betreff als Titel, Von, An und Datum, darunter der Text (Textteil, sonst HTML als Text)."""
    mail = email.message_from_bytes(daten, policy=email.policy.default)
    angaben = [(T[n] + ":", w) for n, w in (("von", _kopf(mail, "from")), ("an", _kopf(mail, "to")),
                                             ("datum", _datum(mail))) if w]
    return pdf.erzeuge(_kopf(mail, "subject") or T["titel"], angaben, [erkennung.mail_text(daten) or T["leer"]])


def lese(archiv: Archiv, sha256: str, daten: bytes | None = None) -> bytes:
    """Die abgelegte Fassung; fehlt sie noch (vor dem nächsten Lauf), frisch aus der Mail erzeugt. Schreibt nichts."""
    if archiv.existiert(schluessel(sha256)):
        return archiv.lese(schluessel(sha256))
    return erzeuge(daten if daten is not None else archiv.lese(dokument_schluessel(sha256)))


def nachtragen(archiv: Archiv, eintraege) -> tuple[int, int]:
    """Legt zu jedem Mail-Beleg ohne Fassung die PDF ab, nur ergänzend; (neu abgelegt, Mail-Belege). Ein beschädigtes
    Original bekommt keine Fassung und bricht ab."""
    mails = list({e.sha256: e for e in eintraege if e.mime == MAIL})
    neu = 0
    for sha in mails:
        if archiv.existiert(schluessel(sha)):
            continue
        daten = archiv.lese(dokument_schluessel(sha))
        if hashlib.sha256(daten).hexdigest() != sha:
            raise ValueError(f"Dokument {sha[:12]}… im Archiv beschädigt")
        neu += archiv.schreibe_neu(schluessel(sha), erzeuge(daten), "application/pdf")
    return neu, len(mails)


def fuers_steuerbuero(archiv: Archiv | None, sha256: str, daten: bytes, mime: str) -> tuple[bytes, str]:
    """(Daten, Art) für das Übergabepaket: eine Mail als ihre PDF-Fassung, jeder andere Beleg unverändert. Ohne Dateinamen
    erkennt `mime_typ` eine Mail nicht; dann sagt es der Herkunftsnachweis im Archiv."""
    if mime == "application/octet-stream" and archiv is not None and archiv.existiert(meta_schluessel(sha256)):
        mime = json.loads(archiv.lese(meta_schluessel(sha256))).get("mime", mime)
    if mime != MAIL:
        return daten, mime
    return (lese(archiv, sha256, daten) if archiv is not None else erzeuge(daten)), "application/pdf"
