"""Sichere Funde der Belegrecherche selbst ablegen und zuordnen (#180, ADR-0046).

Nur die neueste Zeile je offener Ausgabe, Stufe „sicher“ nach der aktuellen Schwelle, mit Betragstreffer und ohne
nahen zweiten Kandidaten. Ein Postfach- oder Merklisten-Fund kommt unverändert ins Archiv und wird mit der Regel
`recherche` zugeordnet (in derselben Schreib-Transaktion); ein DATEV-Fund wird nur gedeckt, nie archiviert. Nicht
angefasst wird, was Henning anders entschieden hat (abgelehnt, „Stimmt nicht“, weggelassen, „Kein Beleg nötig“), ein
Fund im Mailtext (Link-Fall) und eine Zahlung mit Eigenbeleg. Fehler je Fund brechen nichts ab; Bericht nur Zahlen.
Nur unter der Laufsperre aufrufen (`belege recherche`).
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from . import archiv, recherche, vorlage, zuordnung
from .eingang import gmail, imap, kern

log = logging.getLogger(__name__)

REGEL = "recherche"  # Regel der Zuordnung bzw. Deckung; zählt nicht als bestätigtes Paar (Messung, Namensbrücke)


@dataclass
class Ablage:
    abgelegt: int = 0  # ins Archiv und zugeordnet
    gedeckt: int = 0  # DATEV-Fund, nur gedeckt
    fehler: int = 0


def ablegbar(z: dict, schwelle: int | None) -> bool:
    """Feste Bedingungen an die Zeile, unabhängig von der gespeicherten Stufe."""
    if schwelle is None or z["ausgang"] != "fund" or not z["sha256"] or z["sicherheit"] is None:
        return False
    if recherche.stufe(z["sicherheit"], schwelle, None) != "sicher" or z["sicherheit"] < recherche.BODEN_SICHER:
        return False
    try:
        p = json.loads(z["pruefungen"] or "{}")
    except ValueError:
        return False
    if not (p.get("betrag_exakt") or p.get("betrag_umgerechnet")) or p.get("zweiter_nahe", True):
        return False
    if z["quelle"] == "datev":
        return True
    return z["quelle"] in ("postfach", "merkliste") and bool(z["mail_id"]) and z["teil_id"] not in (None, gmail.MAIL_TEIL)


def _auswahl(k, pfad: Path, speicher: zuordnung.Speicher, zustand: dict, heute: date) -> list[tuple[dict, dict]]:
    """(Zahlung, Fund) aller Funde, die selbst abgelegt werden dürfen."""
    offen = {z["finom_id"]: z for z in zuordnung.lies_offene_zahlungen(pfad, k.zuordnung_ab, heute.isoformat())
             if z["betrag"] < 0} if k.zuordnung_ab else {}
    if not offen:
        return []
    nein = recherche.lies_ablehnungen(pfad)
    gesperrt, eigen = speicher.gesperrt(), speicher.nur_eigenbeleg()
    weg = set(vorlage.mit_stand(zustand, vorlage.WEGLASSEN)) | set(zuordnung.lies_kein_beleg(pfad))
    return [(offen[f], z) for f, z in recherche.lies_funde(pfad).items()
            if f in offen and f not in eigen and ablegbar(z, k.recherche_schwelle_sicher)
            and (f, z["sha256"], z["kandidaten_hash"]) not in nein and (f, z["sha256"]) not in gesperrt
            and z["sha256"] not in weg]


def _datev(k, speicher: zuordnung.Speicher, zahlung: dict, z: dict, jetzt: str) -> bool:
    if recherche.bestand_datei(k, z["sha256"]) is None:
        raise FileNotFoundError("Bestandsdatei fehlt")
    return speicher.decke_einzeln(zahlung["finom_id"], z["sha256"], abs(zahlung["betrag"]), jetzt, regel=REGEL)


def _archiv(k, speicher, service, postfach, zustand: dict, zahlung: dict, z: dict, jetzt: str) -> bool:
    """Postfach: Datei holen (Prüfsumme muss stimmen), ablegen und zuordnen; Merkliste: wie Archivieren aus der Merkliste."""
    h = z["sha256"]
    if h in speicher.datev_vergeben():  # deckt schon eine Zahlung per DATEV (auch aus diesem Lauf): nie ins Archiv
        return False
    ziel = archiv.oeffne(k)
    if merkliste := h in vorlage.mit_stand(zustand, vorlage.OFFEN):
        def ablegen():
            if vorlage.archiviere(zustand, h, service, ziel, k.index_pfad, postfach, None, k.regeln) is None:
                raise LookupError("Anhang nicht mehr im Postfach")
    else:
        fund = imap.hole_vorgemerkt(service, postfach, z["mail_id"], h)
        if fund is None or kern.sha256(fund.daten) != h:
            raise LookupError("Datei nicht mehr im Postfach")

        def ablegen():
            vorlage.lege_ab(ziel, [fund], k.index_pfad)
    eintrag, neu = vorlage.liste(zustand).get(h), False
    try:
        neu = speicher.nachreichen(zahlung["finom_id"], h, abs(zahlung["betrag"]), jetzt, ablegen=ablegen, regel=REGEL)
    finally:
        if not neu and eintrag is not None:  # ohne Commit bleibt der Eintrag in der Merkliste
            vorlage.liste(zustand)[h] = eintrag
    if not neu:
        return False
    if merkliste:  # erst nach dem Commit: der Eintrag ist aus der Merkliste gestrichen
        kern.speichere_zustand(k.zustand_pfad, zustand)
    return True


def lege_selbst_ab(k, service, *, heute: date) -> Ablage:
    """Nur bei `[recherche] aktiv` und `selbst_ablegen` mit gesetzter Schwelle „sicher“."""
    b = Ablage()
    if not (k.recherche_aktiv and k.recherche_selbst_ablegen and k.recherche_schwelle_sicher is not None):
        return b
    pfad = k.zustand_pfad.parent / "bewegungen.sqlite"
    speicher, zustand, postfach = zuordnung.Speicher(pfad), kern.lade_zustand(k.zustand_pfad), imap.Bedarf(k.imap)
    try:
        for zahlung, z in _auswahl(k, pfad, speicher, zustand, heute):
            try:
                if z["quelle"] == "datev":
                    b.gedeckt += _datev(k, speicher, zahlung, z, kern.jetzt_utc())
                else:
                    b.abgelegt += _archiv(k, speicher, service, postfach, zustand, zahlung, z, kern.jetzt_utc())
            except Exception as ex:  # nur die Art, nie Namen, Beträge oder Kennungen; die Zahlung bleibt offen
                b.fehler += 1
                log.warning("Selbst-Ablegen: Fund übersprungen (%s)", type(ex).__name__)
    finally:
        postfach.schliesse()
    return b
