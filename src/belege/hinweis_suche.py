"""Hinweis an Claude, BuHa sucht selbst (#247, ADR-0032): Kandidaten aus Vorschlägen, Merkliste, Archiv und Postfach.

Nur lesend. Claude bekommt kein Werkzeug: das Programm sucht vor dem Aufruf nach Absender, Zeitraum und Betrag und legt
die Treffer samt der Angabe vor, was gesucht wurde. #400: auch nach Nummern und Namen aus dem Text des Betreibers, und
in BuHa gegebene Belege der letzten Tage stehen immer dabei. Regeln: docs/specs/fast/hinweis-selbst-suchen.md,
docs/specs/fast/hinweis-angaben-suchen.md.
"""
from __future__ import annotations

import logging
import re
from datetime import date, timedelta
from email.utils import parseaddr
from itertools import combinations
from pathlib import Path

from . import erkennung, formate, recherche, vorlage, zuordnung
from .kontierung import namenswoerter
from .eingang import gmail, kern, nachsuche
from .zahlungshinweis import ADRESSE, ADRESSE_MAX

HOECHSTENS = 10  # Kandidaten je Aufruf
_FELDER = ("betreff", "dateiname", "datum", "betrag", "nummer")
GEGEBEN_TAGE = 14  # #400: so lange stehen in BuHa gegebene, offene Belege immer unter den Kandidaten
NUMMER = re.compile(r"(?<!\d)\d(?:[ \u00a0]?\d){5,}(?!\d)")  # #400: ab 6 Ziffern, auch mit Leerzeichen dazwischen
NUMMERN_MAX, POSITIONEN_MAX = 5, 12
# #400: Wörter, die im Text des Betreibers stehen, aber keinen Anbieter nennen
_FUELLWOERTER = {"habe", "hast", "gerade", "eben", "hochgeladen", "stimmt", "summe", "beiden", "beide", "bitte", "danke",
                 "rechnung", "rechnungen", "beleg", "belege", "zahlung", "betrag", "diese", "dieser", "dieses", "eine",
                 "einen", "einer", "nicht", "noch", "schon", "auch", "oder", "dass", "sind", "wird", "wurde", "gibt",
                 "keine", "kein", "dort", "hier", "buha", "mail", "datei", "anhang", "nummer", "buchung", "buchungsnummer"}
PASSEND = {"gegeben": "in BuHa gegeben", "nummer-hinweis": "Nummer aus dem Hinweis", "name-hinweis": "Name aus dem Hinweis",
           "positionen": "Summe von Einzelbeträgen gleich Zahlungsbetrag"}

log = logging.getLogger(__name__)


def _texte(eintraege: list[dict]) -> list[str]:
    """Hinweis und Antworten des Betreibers ab dem jüngsten Hinweis (ohne die Rückfragen von Claude)."""
    start = max((i for i, e in enumerate(eintraege) if e["art"] == "hinweis"), default=0)
    return [e["text"] for e in eintraege[start:] if e["art"] in ("hinweis", "antwort")]


def nummern(eintraege: list[dict]) -> list[str]:
    """#400: Nummern ab 6 Ziffern im Text des Betreibers, ohne Leerzeichen, ohne Doppel, höchstens NUMMERN_MAX."""
    gefunden = [re.sub(r"\D", "", n) for t in _texte(eintraege) for n in NUMMER.findall(t)]
    return list(dict.fromkeys(gefunden))[:NUMMERN_MAX]


def adressen(eintraege: list[dict], quellen) -> list[str]:
    """Adressen im Text des Betreibers (Hinweis und Antworten ab dem jüngsten Hinweis) und die wirksamen Belegquellen,
    klein und ohne Doppel."""
    gefunden = [a for t in _texte(eintraege) for a in ADRESSE.findall(t.lower()) if len(a) <= ADRESSE_MAX]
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
            "von": adresse or None, "anzeige": f.info.get("von"), "mail_id": f.mail_id, "positionen": g.get("positionen")}


def _funde(zahlung: dict, gelernt: dict, gesuchte: list[str], nrn: list[str], postfach, regeln,
           merk: dict) -> list[dict] | None:
    """Kandidaten aus dem Postfach, #400: zuerst je Nummer aus dem Hinweis eine Suche ohne Zeitfenster; None, wenn Aufbau
    oder Suche bei Gmail scheitert (das Protokoll nennt nur die Art)."""
    if postfach is None:
        return None
    try:
        suchen = [f'"{n}"' for n in nrn] + recherche.abfragen(zahlung, gelernt)
        suchen += [nachsuche.suche(gesuchte, zahlung)] if gesuchte else []
        return [_aus_postfach(f, merk, regeln) for f in gmail.suche_funde(postfach(), suchen)]
    except Exception as ex:
        log.warning("Hinweis-Suche: Postfach nicht erreichbar (%s)", type(ex).__name__)  # nur die Art, nie Inhalte
        return None


def _positionen(k: dict, merk: dict) -> list[int]:
    """#399/#400: die ausgelesenen Einzelbeträge (Cent) des Kandidaten bzw. seines Eintrags der Merkliste."""
    g = (merk.get(k["sha256"]) or {}).get("angaben")
    werte = k.get("positionen") or (g.get("positionen") if isinstance(g, dict) else None) or []
    return [w for w in werte if isinstance(w, int) and not isinstance(w, bool)][:POSITIONEN_MAX]


def _summe_passt(positionen: list[int], cent: int) -> bool:
    """#400: Die Summe von mindestens zwei Einzelbeträgen ist der Zahlungsbetrag."""
    return any(sum(t) == cent for n in range(2, len(positionen) + 1) for t in combinations(positionen, n))


def _gegeben(a: dict | None, heute: date) -> bool:
    """#400: ein offener, in BuHa gegebener Eintrag, höchstens GEGEBEN_TAGE alt."""
    if not a or a.get("teil_id") != vorlage.HOCHGELADEN or a.get("stand") != vorlage.OFFEN:
        return False
    try:
        return (heute - date.fromisoformat((a.get("datum") or "")[:10])).days <= GEGEBEN_TAGE
    except ValueError:
        return False


def _dateitext(h: str, a: dict | None, ordner: Path | None) -> str:
    """#400: der Text einer in BuHa gegebenen Datei (PDF oder Mail, ohne Texterkennung); leer, wenn nicht lesbar."""
    if ordner is None or not a or a.get("teil_id") != vorlage.HOCHGELADEN:
        return ""
    try:
        daten = (ordner / h).read_bytes()
    except OSError:
        return ""
    mime = formate.mime_typ(daten, a.get("dateiname") or "")
    return erkennung.pdf_text(daten) if mime == "application/pdf" else erkennung.mail_text(daten) if mime == "message/rfc822" else ""


def _aus_hinweis(zahlung: dict, k: dict, merk: dict, such: dict, im_fenster: bool) -> list[str]:
    """#400: Gründe aus Hinweis und Hochladen: gegeben, nummer-hinweis, name-hinweis (nur im Zeitfenster), positionen."""
    a = merk.get(k["sha256"])
    felder = [str(k.get(f) or "") for f in ("nummer", "dateiname", "betreff", "aussteller", "absender", "anzeige")]
    gruende = ["gegeben"] if _gegeben(a, such["heute"]) else []
    if such["nummern"]:
        text = re.sub(r"\s", "", " ".join(felder[:3]) + _dateitext(k["sha256"], a, such["ordner"]))
        gruende += ["nummer-hinweis"] if any(n in text for n in such["nummern"]) else []
    if im_fenster and such["woerter"] and (any(zuordnung._nennt_name(such["woerter"], f) for f in felder[1:] if f)
                                           or zuordnung._nennt_domain({"gegenpartei": such["text"]}, k.get("von"))):
        gruende.append("name-hinweis")
    return gruende + (["positionen"] if _summe_passt(_positionen(k, merk), abs(zahlung["betrag"])) else [])


def _ausgabe(k: dict, merk: dict, zusatz: list[str] = ()) -> dict:
    """Die Felder für Claude (ohne Mail-ID in der Eingabe, siehe hinweis_claude); `mail_id` nur bei Quelle `postfach`.
    #400: dazu die Einzelbeträge und was aus Hinweis und Hochladen passt."""
    anzeige = k.get("anzeige") or (merk.get(k["sha256"]) or {}).get("von")
    aus = {"sha256": k["sha256"], "quelle": k["quelle"],
           "absender": anzeige or k.get("absender") or k.get("aussteller") or k.get("titel"),
           **{f: k.get(f) for f in _FELDER}, "positionen": _positionen(k, merk), "passend": [PASSEND[g] for g in zusatz]}
    return {**aus, "mail_id": k["mail_id"]} if k["quelle"] == "postfach" and k.get("mail_id") else aus


def _rang(zahlung: dict, k: dict, gelernt: dict, gesuchte: list[str], immer: bool, merk: dict, such: dict):
    """(Rang, passt, zusatz): Rang nach Zahl der Gründe, dann Abstand; passt im Zeitfenster mit Grund oder gesuchtem
    Absender, #400: oder mit einem Grund aus Hinweis und Hochladen (`zusatz`)."""
    gruende, tage, _ = zuordnung._bewerte(zahlung, k, gelernt)
    im_fenster = tage is not None and -zuordnung.VOR_WEIT <= tage <= zuordnung.NACH
    zusatz = _aus_hinweis(zahlung, k, merk, such, im_fenster)
    passt = immer or bool(zusatz) or (im_fenster and (bool(gruende) or (k.get("von") or "").lower() in gesuchte))
    return (1, -len(gruende) - len(zusatz), abs(tage) if tage is not None else 10 ** 6, k["sha256"]), passt, zusatz


def kandidaten(zahlung: dict, eintraege: list[dict], liste: list[dict], gelernt: dict, zustand: dict, *, quellen=(),
               postfach=None, regeln=None, ordner: Path | None = None, heute: date | None = None) -> tuple[list[dict], dict]:
    """(Kandidaten, gesucht): Vorschläge der Zahlung zuerst, dann offene, archivierte und weggelassene Einträge im
    Zeitfenster mit Grund oder gesuchtem Absender, dann Funde im Postfach; ohne Doppel, höchstens HOECHSTENS. #400: dazu
    Einträge mit einer Nummer oder einem Namen aus dem Hinweis und in BuHa gegebene Belege der letzten GEGEBEN_TAGE Tage
    (`ordner`: deren Dateien, für den Text); `heute` für Tests."""
    gesuchte, merk, nrn = adressen(eintraege, quellen), vorlage.liste(zustand), nummern(eintraege)
    text = " ".join(_texte(eintraege))
    ohne_adressen = re.sub(ADRESSE.pattern, " ", text, flags=re.I)  # Adressen sucht `adressen`; ihre Teile sind keine Namen
    such = {"nummern": nrn, "text": ohne_adressen, "woerter": namenswoerter(ohne_adressen, 4) - _FUELLWOERTER, "ordner": ordner,
            "heute": heute or date.today()}
    treffer: dict[str, tuple] = {}
    for i, v in enumerate(zahlung.get("vorschlaege") or []):
        treffer.setdefault(v["sha256"], ((0, i, 0, ""), _ausgabe(v, merk, _rang(zahlung, v, gelernt, gesuchte, True, merk, such)[2])))
    weg = [_aus_merkliste(h, a, "weggelassen") for h, a in vorlage.mit_stand(zustand, vorlage.WEGLASSEN).items()]
    funde = _funde(zahlung, gelernt, gesuchte, nrn, postfach, regeln, merk)
    for k, immer in [*((k, False) for k in [*liste, *weg]), *((k, True) for k in funde or [])]:
        if k["sha256"] not in treffer:
            rang, passt, zusatz = _rang(zahlung, k, gelernt, gesuchte, immer, merk, such)
            if passt:
                treffer[k["sha256"]] = (rang, _ausgabe(k, merk, zusatz))
    tag = date.fromisoformat(zahlung["datum"][:10])
    gesucht = {"adressen": gesuchte, "von": (tag - timedelta(days=zuordnung.NACH)).isoformat(),
               "bis": (tag + timedelta(days=zuordnung.VOR_WEIT)).isoformat(), "betrag": abs(zahlung["betrag"]),
               "postfach": funde is not None, "nummern": nrn, "gegeben_tage": GEGEBEN_TAGE}
    return [k for _, k in sorted(treffer.values(), key=lambda t: t[0])[:HOECHSTENS]], gesucht
