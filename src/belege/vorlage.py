"""Merkliste: Anhänge, über die der Mensch entscheidet, und seine Entscheidungen.

Liegt in zustand.json unter „anhaenge“, Schlüssel ist die Prüfsumme. Offene Anhänge
erscheinen bei jedem Lauf wieder, bis sie entschieden sind; Weggelassene nie mehr.
"""

from __future__ import annotations

import contextlib
from pathlib import Path
from types import SimpleNamespace

from . import auslesen, erkennung, relevanz
from .archiv import Archiv, meta_schluessel
from .eingang import imap
from .eingang.gmail import MAIL_TEIL, Bericht, Fund, mit_link, nimm_fund
from .eingang.kern import jetzt_utc, sha256

OFFEN, WEGLASSEN = "offen", "weglassen"
HOCHGELADEN = "hochgeladen"  # #253: `teil_id` einer in BuHa gegebenen Datei; sie liegt unter daten/hochgeladen/<sha256>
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
        # #514: verschobene Mail, neuer Ort; Hochgeladenes und Gmail behalten ihren
        if all(m.startswith(imap.PRAEFIX) for m in (fund.mail_id, eintrag["mail_id"])) and fund.empfangen[:10] == eintrag["datum"]:
            eintrag.update(mail_id=fund.mail_id, teil_id=fund.teil_id)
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
    angaben = {"betrag": betrag, "datum": a.datum or a.leistungsdatum, "aussteller": a.aussteller, "nummer": a.rechnungsnummer}
    if betrag is not None and a.positionen:  # #399: Einzelpreise in Cent, Summe = `betrag`
        angaben["positionen"] = [int(abs(p) * 100) for p in a.positionen]
    return angaben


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
    schon eine Marke trägt (auch Zurückgeholtes) oder nicht offen ist, bleibt, wie es ist; ein Fehler setzt keine Marke.
    #359: Ein offener Eintrag ohne `kurzfassung_am` speichert die Kurzfassung einmal (#457: kein Satz des Modells mehr), auch mit vorhandener Marke."""
    if not urteil.gelesen or eintrag["stand"] != OFFEN:
        return
    jetzt = jetzt_utc()
    if not eintrag.get("kurzfassung_am"):
        eintrag.update(kurzfassung_am=jetzt, **({"kurzfassung": dict(urteil.kurzfassung)} if urteil.kurzfassung else {}))
    if eintrag.get("relevanz_geprueft"):
        return
    eintrag["relevanz_geprueft"] = jetzt
    if urteil.urteil == relevanz.SICHER_IRRELEVANT:
        eintrag.update(stand=WEGLASSEN, automatisch=True, modell_grund=urteil.begruendung, entschieden_am=jetzt)


def _euro(cent: int) -> str:
    return f"{cent // 100:,}".replace(",", ".") + f",{cent % 100:02d} €"


def kurzfassung(eintrag: dict) -> dict | None:
    """#359: Kurzfassung zur Anzeige: Betrag (Cent), Datum und Nummer der Regeln (`angaben`) gehen vor, Claude füllt nur
    Lücken; „an“ von Claude, sonst der gelesene Aussteller. None, solange Claude keine Kurzfassung geliefert hat. Ein
    früher gespeicherter Satz des Modells (`vorschlag`, #457) wird nie angezeigt."""
    kurz, angaben = eintrag.get("kurzfassung") or {}, eintrag.get("angaben") or {}
    if not kurz:
        return None
    betrag = _euro(angaben["betrag"]) if isinstance(angaben.get("betrag"), int) else None
    werte = {"an": kurz.get("an") or angaben.get("aussteller"), "wofuer": kurz.get("wofuer"),
             "betrag": betrag or kurz.get("betrag"), "datum": angaben.get("datum") or kurz.get("datum"),
             "nummer": angaben.get("nummer") or kurz.get("nummer")}
    return {k: v for k, v in werte.items() if v}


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


def hochgeladen_ordner(zustand_pfad: Path) -> Path:
    """#253: Ordner der in BuHa gegebenen Dateien neben zustand.json (nur Kopien außerhalb des Archivs)."""
    return zustand_pfad.parent / HOCHGELADEN


def _speichere_datei(ordner: Path, h: str, daten: bytes) -> None:
    ordner.mkdir(parents=True, exist_ok=True)
    tmp = ordner / f".{h}.tmp"
    tmp.write_bytes(daten)
    tmp.replace(ordner / h)


def merke_hochgeladen(zustand: dict, ordner: Path, daten: bytes, dateiname: str, grund: str, heute: str,
                      regeln=None) -> str:
    """#253: Eine in BuHa gegebene Datei ohne Zahlung als offenen Anhang merken: erst die Datei unter `ordner/<sha256>`
    (Zwischendatei, dann umbenannt), dann der Eintrag. Schon offen: nichts geändert; weggelassen: wieder offen.
    `relevanz_geprueft` ist gesetzt: das Modell lässt eine bewusst gegebene Datei nie automatisch weg."""
    h = sha256(daten)
    eintrag = liste(zustand).get(h)
    if eintrag is None or eintrag.get("teil_id") == HOCHGELADEN:
        _speichere_datei(ordner, h, daten)
    if eintrag is None:
        eintrag = liste(zustand)[h] = {
            "stand": OFFEN, "grund": grund, "dateiname": dateiname, "datum": heute, "von": "BuHa",
            "betreff": "in BuHa gegeben", "mail_id": f"{HOCHGELADEN}:{h}", "teil_id": HOCHGELADEN,
            "relevanz_geprueft": jetzt_utc()}
        if regeln is not None and (a := _angaben(SimpleNamespace(daten=daten, dateiname=dateiname), regeln)):
            eintrag["angaben"] = a
    elif eintrag["stand"] == WEGLASSEN:
        zurueck(zustand, h)
    return h


def lies_hochgeladene_neu(zustand: dict, ordner: Path, regeln) -> bool:
    """#399: Angaben der offenen, in BuHa gegebenen Dateien mit dem heutigen Auslesen neu setzen (die Datei liegt im
    `ordner`, kein Postfach nötig). Fehlt die Datei oder ist nichts lesbar, bleibt der Eintrag. True, wenn sich etwas änderte."""
    geaendert = False
    for h, eintrag in mit_stand(zustand, OFFEN).items():
        if eintrag.get("teil_id") != HOCHGELADEN or (fund := hole_datei(eintrag, h, None, ordner)) is None:
            continue
        if (a := _angaben(fund, regeln)) and a != eintrag.get("angaben"):
            eintrag["angaben"], geaendert = a, True
    return geaendert


def hole_datei(eintrag: dict, h: str, service, ordner: Path | None, postfach=None) -> Fund | None:
    """#253: Weiche: ein hochgeladener Eintrag kommt aus `ordner` (die Prüfsumme muss stimmen, sonst None wie „nicht mehr
    im Postfach“), alles andere über `imap.hole_vorgemerkt` (#260: Firmenpostfach oder Gmail)."""
    if eintrag.get("teil_id") != HOCHGELADEN:
        return imap.hole_vorgemerkt(service, postfach or imap.Bedarf(None), eintrag["mail_id"], h, eintrag.get("datum"))
    try:
        daten = (ordner / h).read_bytes() if ordner is not None else None
    except OSError:
        return None
    if daten is None or sha256(daten) != h:
        return None
    return Fund(mail_id=eintrag["mail_id"], teil_id=HOCHGELADEN, dateiname=eintrag["dateiname"], daten=daten,
                empfangen=eintrag["datum"], info={"von": eintrag["von"], "betreff": eintrag["betreff"]},
                massenmail=False, quelle=HOCHGELADEN)


class ArchivFehler(Exception):
    """Das Archiv hat beim Ablegen versagt (im Unterschied zu einem Fehler des Postfachs)."""


class LinkFehler(Exception):
    """#249: Die Rechnung hinter dem Link ließ sich nicht laden; `grund` wie im täglichen Lauf (#235)."""

    def __init__(self, grund: str):
        super().__init__(grund)
        self.grund = grund


def mit_rechnung(fund: Fund, linkabruf=None, regeln=None) -> list[Fund]:
    """#249: Was ins Archiv kommt: bei einer Mail mit Rechnungslink erst die Datei aus dem Link, dann die Mail; sonst
    der Fund allein. Lässt sich keine Rechnung laden: LinkFehler, außer die Mail trägt selbst Betrag und Nummer (#425:
    auch „Receipt #…“; dann allein). Ohne `linkabruf` wird nichts geladen."""
    if linkabruf is None or fund.teil_id != MAIL_TEIL or not erkennung.rechnungslinks(fund.text):
        return [fund]
    link, grund = mit_link(fund, linkabruf, regeln or erkennung.Regeln(), erkennung.Bekannt())
    if link is not None:
        return [link, fund]
    if erkennung.nennt_betrag_und_nummer(fund.info.get("betreff") or "", fund.text):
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
               regeln=None, ordner: Path | None = None) -> Bericht | None:
    """Lädt den vorgemerkten Anhang über die Weiche `hole_datei` (#260: `imap:`-Kennung aus dem Firmenpostfach,
    `postfach()` liefert die Verbindung; #253: einen hochgeladenen aus `ordner`, dessen Kopie danach gelöscht wird; sonst
    Gmail), legt ihn ins Archiv (schon vorhanden gilt als Erfolg) und streicht ihn aus der Merkliste. None, wenn es ihn
    im Postfach (im Ordner) nicht mehr gibt; dann bleibt er offen. Ohne `postfach` meldet eine
    `imap:`-Kennung `imap.Fehler` („nicht eingerichtet“). #249: Mit `linkabruf` kommt ein Link-Fall nur mit der
    Rechnung aus dem Link ins Archiv (`mit_rechnung`, sonst LinkFehler)."""
    fund = hole_datei(liste(zustand)[h], h, service, ordner, postfach)
    if fund is None:
        return None
    bericht = lege_ab(archiv, mit_rechnung(fund, linkabruf, regeln), index_pfad)
    del liste(zustand)[h]
    if fund.teil_id == HOCHGELADEN and ordner is not None:
        with contextlib.suppress(OSError):  # nur die Kopie außerhalb des Archivs
            (ordner / h).unlink(missing_ok=True)
    return bericht


def zeile(h: str, a: dict) -> str:
    return f"{h[:KURZ]}  {a['datum']}  {a['dateiname']}  [{a['grund']}]  von: {a['von']}"
