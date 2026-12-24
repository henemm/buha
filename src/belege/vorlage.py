"""Merkliste: Anhänge, über die der Mensch entscheidet, und seine Entscheidungen.

Liegt in zustand.json unter „anhaenge“, Schlüssel ist die Prüfsumme. Offene Anhänge
erscheinen bei jedem Lauf wieder, bis sie entschieden sind; Weggelassene nie mehr.
"""

from __future__ import annotations

from pathlib import Path

from .archiv import Archiv, meta_schluessel
from .eingang.gmail import Bericht, Fund, hole, nimm_fund
from .eingang.kern import jetzt_utc, sha256

OFFEN, WEGLASSEN = "offen", "weglassen"
KURZ = 12
MIN_PRAEFIX = 6


def liste(zustand: dict) -> dict[str, dict]:
    return zustand.setdefault("anhaenge", {})


def mit_stand(zustand: dict, stand: str) -> dict[str, dict]:
    return {h: a for h, a in liste(zustand).items() if a["stand"] == stand}


def _merke(zustand: dict, fund: Fund, grund: str) -> None:
    liste(zustand).setdefault(sha256(fund.daten), {
        "stand": OFFEN,
        "grund": grund,
        "dateiname": fund.dateiname,
        "datum": fund.empfangen[:10],
        "von": fund.info["von"],
        "betreff": fund.info["betreff"],
        "mail_id": fund.mail_id,
        "teil_id": fund.teil_id,
    })


def aktualisiere(zustand: dict, bericht: Bericht, archiv: Archiv) -> None:
    """Übernimmt das Ergebnis eines Laufs. Entscheidungen bleiben unberührt."""
    for h in mit_stand(zustand, OFFEN):
        if h in bericht.kein_beleg or archiv.existiert(meta_schluessel(h)):
            del liste(zustand)[h]
    for fund, grund in bericht.unklar:
        _merke(zustand, fund, grund)
    for fund in bericht.vorgesehen:
        _merke(zustand, fund, "im Probelauf als Beleg erkannt")


def finde(zustand: dict, praefix: str) -> str:
    """Vollständige Prüfsumme zu den ersten Zeichen, wie sie der Lauf anzeigt."""
    if len(praefix) < MIN_PRAEFIX:
        raise ValueError(f"{praefix}: bitte mindestens {MIN_PRAEFIX} Zeichen angeben")
    treffer = [h for h in liste(zustand) if h.startswith(praefix.lower())]
    if len(treffer) != 1:
        raise ValueError(f"{praefix}: " + ("mehrdeutig" if treffer else "nicht in der Merkliste"))
    return treffer[0]


def lasse_weg(zustand: dict, h: str) -> None:
    liste(zustand)[h].update(stand=WEGLASSEN, entschieden_am=jetzt_utc())


def zurueck(zustand: dict, h: str) -> None:
    """Hebt das Weglassen auf: der Anhang ist wieder offen."""
    eintrag = liste(zustand)[h]
    eintrag["stand"] = OFFEN
    eintrag.pop("entschieden_am", None)


class ArchivFehler(Exception):
    """Das Archiv hat beim Ablegen versagt (im Unterschied zu einem Fehler des Postfachs)."""


def archiviere(zustand: dict, h: str, service, archiv: Archiv, index_pfad: Path | None) -> Bericht | None:
    """Lädt den vorgemerkten Anhang aus Gmail, legt ihn ins Archiv (schon vorhanden gilt als Erfolg) und streicht ihn
    aus der Merkliste. None, wenn es ihn im Postfach nicht mehr gibt; dann bleibt er offen."""
    fund = hole(service, liste(zustand)[h]["mail_id"], h)
    if fund is None:
        return None
    bericht = Bericht()
    try:
        nimm_fund(archiv, fund, bericht, index_pfad)
    except Exception as ex:
        raise ArchivFehler(str(ex)) from ex
    del liste(zustand)[h]
    return bericht


def zeile(h: str, a: dict) -> str:
    return f"{h[:KURZ]}  {a['datum']}  {a['dateiname']}  [{a['grund']}]  von: {a['von']}"
