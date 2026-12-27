"""Hinweis an Claude, BuHa sucht selbst (#247, ADR-0032): Kandidaten aus Vorschlägen, Merkliste, Archiv und Postfach.

Nur lesend. Claude bekommt kein Werkzeug: das Programm sucht vor dem Aufruf nach Absender, Zeitraum und Betrag und legt
die Treffer samt der Angabe vor, was gesucht wurde. Regeln: docs/specs/fast/hinweis-selbst-suchen.md.
"""
from __future__ import annotations

import logging
from datetime import date, timedelta
from email.utils import parseaddr

from . import recherche, vorlage, zuordnung
from .eingang import gmail, kern, nachsuche
from .zahlungshinweis import ADRESSE, ADRESSE_MAX

HOECHSTENS = 10  # Kandidaten je Aufruf
_FELDER = ("betreff", "dateiname", "datum", "betrag")

log = logging.getLogger(__name__)


def adressen(eintraege: list[dict], quellen) -> list[str]:
    """Adressen im Text des Betreibers (Hinweis und Antworten ab dem jüngsten Hinweis) und die wirksamen Belegquellen,
    klein und ohne Doppel."""
    start = max((i for i, e in enumerate(eintraege) if e["art"] == "hinweis"), default=0)
    texte = [e["text"] for e in eintraege[start:] if e["art"] in ("hinweis", "antwort")]
    gefunden = [a for t in texte for a in ADRESSE.findall(t.lower()) if len(a) <= ADRESSE_MAX]
    return list(dict.fromkeys([*gefunden, *(q.lower() for q in quellen)]))


def _aus_merkliste(h: str, a: dict, quelle: str) -> dict:
    """Ein Eintrag der Merkliste in der Form von `dienst._kandidaten`, dazu `anzeige` (der volle Absender)."""
    g = a.get("angaben") if isinstance(a.get("angaben"), dict) else {}
    name, adresse = parseaddr(a.get("von") or "")
    return {"sha256": h, "quelle": quelle, "betreff": a.get("betreff"), "dateiname": a.get("dateiname"),
            "datum": g.get("datum") or a.get("datum"), "betrag": g.get("betrag"), "nummer": g.get("nummer"),
            "aussteller": g.get("aussteller"), "absender": name or adresse or None, "von": adresse or None,
            "anzeige": a.get("von")}


def _aus_postfach(f: gmail.Fund, merk: dict, regeln) -> dict:
    """Ein Fund der Postfachsuche; liegt seine Prüfsumme in der Merkliste, zählt er als offener bzw. weggelassener Anhang."""
    h = kern.sha256(f.daten)
    if (a := merk.get(h)) is not None:
        quelle = "weggelassen" if a.get("stand") == vorlage.WEGLASSEN else "mail" if a.get("teil_id") == "mail" else "anhang"
        return _aus_merkliste(h, a, quelle)
    g = vorlage._angaben(f, regeln) or {}
    name, adresse = parseaddr(f.info.get("von") or "")
    return {"sha256": h, "quelle": "postfach", "betreff": f.info.get("betreff"), "dateiname": f.dateiname,
            "datum": (g.get("datum") or f.empfangen or "")[:10] or None, "betrag": g.get("betrag"),
            "nummer": g.get("nummer"), "aussteller": g.get("aussteller"), "absender": name or adresse or None,
            "von": adresse or None, "anzeige": f.info.get("von"), "mail_id": f.mail_id}


def _funde(zahlung: dict, gelernt: dict, gesuchte: list[str], postfach, regeln, merk: dict) -> list[dict] | None:
    """Kandidaten aus dem Postfach; None, wenn Aufbau oder Suche bei Gmail scheitert (das Protokoll nennt nur die Art)."""
    if postfach is None:
        return None
    try:
        suchen = recherche.abfragen(zahlung, gelernt) + ([nachsuche.suche(gesuchte, zahlung)] if gesuchte else [])
        return [_aus_postfach(f, merk, regeln) for f in gmail.suche_funde(postfach(), suchen)]
    except Exception as ex:
        log.warning("Hinweis-Suche: Postfach nicht erreichbar (%s)", type(ex).__name__)  # nur die Art, nie Inhalte
        return None


def _ausgabe(k: dict, merk: dict) -> dict:
    """Die Felder für Claude (ohne Mail-ID in der Eingabe, siehe hinweis_claude); `mail_id` nur bei Quelle `postfach`."""
    anzeige = k.get("anzeige") or (merk.get(k["sha256"]) or {}).get("von")
    aus = {"sha256": k["sha256"], "quelle": k["quelle"],
           "absender": anzeige or k.get("absender") or k.get("aussteller") or k.get("titel"),
           **{f: k.get(f) for f in _FELDER}}
    return {**aus, "mail_id": k["mail_id"]} if k["quelle"] == "postfach" and k.get("mail_id") else aus


def _rang(zahlung: dict, k: dict, gelernt: dict, gesuchte: list[str], immer: bool):
    """(Rang, passt): Rang nach Zahl der Gründe, dann Abstand; passt im Zeitfenster mit Grund oder gesuchtem Absender."""
    gruende, tage, _ = zuordnung._bewerte(zahlung, k, gelernt)
    im_fenster = tage is not None and -zuordnung.VOR_WEIT <= tage <= zuordnung.NACH
    passt = immer or (im_fenster and (bool(gruende) or (k.get("von") or "").lower() in gesuchte))
    return (1, -len(gruende), abs(tage) if tage is not None else 10 ** 6, k["sha256"]), passt


def kandidaten(zahlung: dict, eintraege: list[dict], liste: list[dict], gelernt: dict, zustand: dict, *, quellen=(),
               postfach=None, regeln=None) -> tuple[list[dict], dict]:
    """(Kandidaten, gesucht): Vorschläge der Zahlung zuerst, dann offene, archivierte und weggelassene Einträge im
    Zeitfenster mit Grund oder gesuchtem Absender, dann Funde im Postfach; ohne Doppel, höchstens HOECHSTENS."""
    gesuchte, merk = adressen(eintraege, quellen), vorlage.liste(zustand)
    treffer: dict[str, tuple] = {}
    for i, v in enumerate(zahlung.get("vorschlaege") or []):
        treffer.setdefault(v["sha256"], ((0, i, 0, ""), _ausgabe(v, merk)))
    weg = [_aus_merkliste(h, a, "weggelassen") for h, a in vorlage.mit_stand(zustand, vorlage.WEGLASSEN).items()]
    funde = _funde(zahlung, gelernt, gesuchte, postfach, regeln, merk)
    for k, immer in [*((k, False) for k in [*liste, *weg]), *((k, True) for k in funde or [])]:
        if k["sha256"] not in treffer:
            rang, passt = _rang(zahlung, k, gelernt, gesuchte, immer)
            if passt:
                treffer[k["sha256"]] = (rang, _ausgabe(k, merk))
    tag = date.fromisoformat(zahlung["datum"][:10])
    gesucht = {"adressen": gesuchte, "von": (tag - timedelta(days=zuordnung.NACH)).isoformat(),
               "bis": (tag + timedelta(days=zuordnung.VOR_WEIT)).isoformat(), "betrag": abs(zahlung["betrag"]),
               "postfach": funde is not None}
    return [k for _, k in sorted(treffer.values(), key=lambda t: t[0])[:HOECHSTENS]], gesucht
