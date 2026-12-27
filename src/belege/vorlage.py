"""Merkliste: Anhänge, über die der Mensch entscheidet, und seine Entscheidungen.

Liegt in zustand.json unter „anhaenge“, Schlüssel ist die Prüfsumme. Offene Anhänge
erscheinen bei jedem Lauf wieder, bis sie entschieden sind; Weggelassene nie mehr.
"""

from __future__ import annotations

from pathlib import Path

from . import auslesen, erkennung, relevanz
from .archiv import Archiv, meta_schluessel
from .eingang import imap
from .eingang.gmail import MAIL_TEIL, Bericht, Fund, mit_link, nimm_fund
from .eingang.kern import jetzt_utc, sha256

OFFEN, WEGLASSEN = "offen", "weglassen"
KURZ = 12
MIN_PRAEFIX = 6


def liste(zustand: dict) -> dict[str, dict]:
    return zustand.setdefault("anhaenge", {})


def mit_stand(zustand: dict, stand: str) -> dict[str, dict]:
    return {h: a for h, a in liste(zustand).items() if a["stand"] == stand}


def _merke(zustand: dict, fund: Fund, grund: str, regeln=None) -> None:
    eintrag = liste(zustand).setdefault(sha256(fund.daten), {
        "stand": OFFEN,
        "grund": grund,
        "dateiname": fund.dateiname,
        "datum": fund.empfangen[:10],
        "von": fund.info["von"],
        "betreff": fund.info["betreff"],
        "mail_id": fund.mail_id,
        "teil_id": fund.teil_id,
    })
    if eintrag["stand"] == OFFEN:  # #235: offene Einträge tragen den aktuellen Grund, Entscheidungen bleiben
        eintrag["grund"] = grund
    if regeln is not None and "angaben" not in eintrag and eintrag["stand"] == OFFEN and (a := _angaben(fund, regeln)):
        eintrag["angaben"] = a


def _angaben(fund: Fund, regeln) -> dict | None:
    """#167: Betrag (Cent, Brutto, nur EUR), Datum, Aussteller und Nummer für die Vorschläge; None, wenn nichts lesbar ist."""
    try:
        a = auslesen.lies(fund.daten, fund.dateiname, regeln)
    except Exception:  # Auslesen bricht den Lauf nie ab
        return None
    betrag = int(abs(a.brutto) * 100) if a.brutto is not None and a.waehrung == "EUR" else None
    if a.quelle == "keine" or not (betrag or a.datum or a.leistungsdatum or a.aussteller or a.rechnungsnummer):
        return None
    return {"betrag": betrag, "datum": a.datum or a.leistungsdatum, "aussteller": a.aussteller, "nummer": a.rechnungsnummer}


def aktualisiere(zustand: dict, bericht: Bericht, archiv: Archiv, regeln=None) -> None:
    """Übernimmt das Ergebnis eines Laufs. Entscheidungen bleiben unberührt. Mit `regeln` (#167) tragen offene Einträge
    die ausgelesenen `angaben`."""
    for h in mit_stand(zustand, OFFEN):
        if h in bericht.kein_beleg or archiv.existiert(meta_schluessel(h)):
            del liste(zustand)[h]
    for fund, grund in bericht.unklar:
        _merke(zustand, fund, grund, regeln)
    for fund in bericht.vorgesehen:
        _merke(zustand, fund, "im Probelauf als Beleg erkannt", regeln)
    for h, urteil in bericht.relevanz.items():
        if h in liste(zustand):
            uebernimm(liste(zustand)[h], urteil)


def uebernimm(eintrag: dict, urteil: relevanz.Urteil) -> None:
    """#163: Ein gelesenes Urteil setzt die Marke `relevanz_geprueft`; „sicher_irrelevant“ lässt automatisch weg. Was
    schon eine Marke trägt (auch Zurückgeholtes) oder nicht offen ist, bleibt, wie es ist; ein Fehler setzt keine Marke."""
    if not urteil.gelesen or eintrag.get("relevanz_geprueft") or eintrag["stand"] != OFFEN:
        return
    eintrag["relevanz_geprueft"] = jetzt = jetzt_utc()
    if urteil.urteil == relevanz.SICHER_IRRELEVANT:
        eintrag.update(stand=WEGLASSEN, automatisch=True, modell_grund=urteil.begruendung, entschieden_am=jetzt)


def finde(zustand: dict, praefix: str) -> str:
    """Vollständige Prüfsumme zu den ersten Zeichen, wie sie der Lauf anzeigt."""
    if len(praefix) < MIN_PRAEFIX:
        raise ValueError(f"{praefix}: bitte mindestens {MIN_PRAEFIX} Zeichen angeben")
    treffer = [h for h in liste(zustand) if h.startswith(praefix.lower())]
    if len(treffer) != 1:
        raise ValueError(f"{praefix}: " + ("mehrdeutig" if treffer else "nicht in der Merkliste"))
    return treffer[0]


def lasse_weg(zustand: dict, h: str, grund: str | None = None) -> None:
    """#207: `grund` steht als `weglass_grund` am Eintrag (`modell_grund` gehört dem automatischen Weglassen, #163)."""
    liste(zustand)[h].update(stand=WEGLASSEN, entschieden_am=jetzt_utc(), **({"weglass_grund": grund} if grund else {}))


def zurueck(zustand: dict, h: str) -> None:
    """Hebt das Weglassen auf: der Anhang ist wieder offen. Die Marke `relevanz_geprueft` bleibt oder wird gesetzt (#163):
    Zurückgeholtes beurteilt das Modell nie wieder."""
    eintrag = liste(zustand)[h]
    eintrag["stand"] = OFFEN
    eintrag.setdefault("relevanz_geprueft", jetzt_utc())
    for schluessel in ("entschieden_am", "automatisch", "modell_grund", "weglass_grund"):
        eintrag.pop(schluessel, None)


class ArchivFehler(Exception):
    """Das Archiv hat beim Ablegen versagt (im Unterschied zu einem Fehler des Postfachs)."""


class LinkFehler(Exception):
    """#249: Die Rechnung hinter dem Link ließ sich nicht laden; `grund` wie im täglichen Lauf (#235)."""

    def __init__(self, grund: str):
        super().__init__(grund)
        self.grund = grund


def mit_rechnung(fund: Fund, linkabruf=None, regeln=None) -> list[Fund]:
    """#249: Was ins Archiv kommt: bei einer Mail mit Rechnungslink erst die Datei aus dem Link, dann die Mail; sonst
    der Fund allein. Lässt sich keine Rechnung laden: LinkFehler, außer die Mail trägt selbst Betrag und Nummer (dann
    allein). Ohne `linkabruf` wird nichts geladen."""
    if linkabruf is None or fund.teil_id != MAIL_TEIL or not erkennung.rechnungslinks(fund.text):
        return [fund]
    link, grund = mit_link(fund, linkabruf, regeln or erkennung.Regeln(), erkennung.Bekannt())
    if link is not None:
        return [link, fund]
    if erkennung.BETRAG.search(fund.text) and erkennung.MAIL_NUMMER.search(fund.text):
        return [fund]
    raise LinkFehler(grund)


def lege_ab(archiv: Archiv, funde: list[Fund], index_pfad: Path | None) -> Bericht:
    """Legt die Funde der Reihe nach ins Archiv (nur ergänzen, schon vorhanden gilt als Erfolg)."""
    bericht = Bericht()
    try:
        for fund in funde:
            nimm_fund(archiv, fund, bericht, index_pfad)
    except Exception as ex:
        raise ArchivFehler(str(ex)) from ex
    return bericht


def archiviere(zustand: dict, h: str, service, archiv: Archiv, index_pfad: Path | None, postfach=None, linkabruf=None,
               regeln=None) -> Bericht | None:
    """Lädt den vorgemerkten Anhang über die Weiche (#260: `imap:`-Kennung aus dem Firmenpostfach, `postfach()` liefert
    die Verbindung; sonst Gmail), legt ihn ins Archiv (schon vorhanden gilt als Erfolg) und streicht ihn aus der
    Merkliste. None, wenn es ihn im Postfach nicht mehr gibt; dann bleibt er offen. Ohne `postfach` meldet eine
    `imap:`-Kennung `imap.Fehler` („nicht eingerichtet“). #249: Mit `linkabruf` kommt ein Link-Fall nur mit der
    Rechnung aus dem Link ins Archiv (`mit_rechnung`, sonst LinkFehler)."""
    fund = imap.hole_vorgemerkt(service, postfach or imap.Bedarf(None), liste(zustand)[h]["mail_id"], h)
    if fund is None:
        return None
    bericht = lege_ab(archiv, mit_rechnung(fund, linkabruf, regeln), index_pfad)
    del liste(zustand)[h]
    return bericht


def zeile(h: str, a: dict) -> str:
    return f"{h[:KURZ]}  {a['datum']}  {a['dateiname']}  [{a['grund']}]  von: {a['von']}"
