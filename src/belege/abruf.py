"""#504 (ADR-0054): Der kleine, häufige Abruf: Bank, Firmenpostfach, Gmail; zugeordnet und kontiert nur bei Neuem.
Claude (#508) beurteilt nur, was in diesem Abruf neu unklar dazukam.

Ein Abruf ohne Neues vergleicht nur die Kennungen der Mails im Suchfenster mit den zuletzt vollständig verarbeiteten. Gemerkt
wird erst nach Erfolg, unter `abruf` in zustand.json. Die Quellen sind unabhängig: Scheitert eine, laufen die anderen weiter.
"""
from __future__ import annotations

import contextlib
import hashlib
import sqlite3
import sys
import time
from collections.abc import Callable
from datetime import datetime, timedelta

from . import config, manifest, vorlage
from .eingang import gmail, imap, kern

ZUSTAND = "abruf"
PAUSE = timedelta(hours=1)  # so lange lässt der häufige Takt die Bank in Ruhe, wenn Finom zu viele Anfragen meldet
GRENZE = 9 * 60  # Sekunden, die scripts/haeufiger-lauf.sh dem Abruf lässt
RESERVE = 60  # davon bleiben nach dem letzten Aufruf von Claude zum Speichern
ZU_OFT = 5  # Exit-Code dafür, von `belege finom` und `belege abruf`: kein Fehler, aber auch kein voller Erfolg


class Pause(Exception):
    """Die Bank bleibt aus, weil Finom zu viele Anfragen meldet."""


class Gescheitert(Exception):
    """Ein Schritt ist gescheitert; den Grund hat er selbst gemeldet."""


def _merke(k: config.Konfiguration, **werte) -> None:
    with kern.schreibsperre(k.zustand_pfad, kern.LAUF_WARTEN):
        zustand = kern.lade_zustand(k.zustand_pfad)
        zustand[ZUSTAND] = {**zustand.get(ZUSTAND, {}), **werte}
        kern.speichere_zustand(k.zustand_pfad, zustand)


def _stand(k: config.Konfiguration) -> dict:
    return kern.lade_zustand(k.zustand_pfad).get(ZUSTAND, {})


def _fuehre_aus(*befehle: Callable[[], int]) -> None:
    for befehl in befehle:
        if befehl() != 0:
            raise Gescheitert


def _bei_neuem(k: config.Konfiguration, name: str, kennungen: list[str], hole: Callable[[], int]) -> str:
    """Die Liste ist älter als das Holen: Was dazwischen ankommt, gilt beim nächsten Mal noch als neu."""
    if not set(kennungen) - set(_stand(k).get(name, [])):
        return "nichts Neues"
    _fuehre_aus(hole)
    _merke(k, **{name: kennungen})
    return "verarbeitet"


def _bank(k: config.Konfiguration, befehle: dict) -> str:
    jetzt, pause = datetime.fromisoformat(kern.jetzt_utc()), _stand(k).get("bank_pause_bis")
    if pause and jetzt < datetime.fromisoformat(pause):
        raise Pause("Pause")
    rc = befehle["finom"]()
    if rc == ZU_OFT:  # kein Fehler des Abrufs: abwarten; der tägliche Lauf fragt trotzdem und warnt
        _merke(k, bank_pause_bis=(jetzt + PAUSE).isoformat())
        raise Pause("zu viele Anfragen, eine Stunde Pause")
    if rc != 0:
        raise Gescheitert
    return "abgerufen"


def _firmenpostfach(k: config.Konfiguration, befehle: dict) -> str:
    if k.imap is None:
        return "nicht eingerichtet"
    seit = gmail.startdatum(kern.lade_zustand(k.zustand_pfad), schluessel=imap.STEMPEL)
    conn, fehlend = imap.verbinde(k.imap), []
    try:
        kennungen = imap.kennungen(conn, k.imap.ordner, seit, fehlend)
    finally:
        imap.schliesse(conn)
    if fehlend:  # #514: auch ohne Neues lesen, was da ist; der Befehl meldet den fehlenden Ordner als Fehler
        _fuehre_aus(befehle["imap"])
    return _bei_neuem(k, "imap", kennungen, befehle["imap"])


def _gmail(k: config.Konfiguration, befehle: dict) -> str:
    if not k.gmail_token.exists():  # sonst wartete die Anmeldung bis zur Zeitgrenze auf einen Browser
        raise FileNotFoundError
    seit = gmail.startdatum(kern.lade_zustand(k.zustand_pfad))
    service = gmail.verbinde(k.gmail_credentials, k.gmail_token, browser=False)
    kennungen = gmail.kennungen(service, [s for s in (k.gmail_suche, k.gmail_suche_mail) if s], seit)
    return _bei_neuem(k, "gmail", kennungen, befehle["gmail"])


def _fingerabdruck(k: config.Konfiguration) -> str:
    """Archivierte Belege und Kontobewegungen; ändert sich daran nichts, gäbe es nichts neu zuzuordnen."""
    h = hashlib.sha256("\n".join(sorted({e.sha256 for e in manifest.lese_index(k.index_pfad)})).encode())
    pfad = k.zustand_pfad.parent / "bewegungen.sqlite"
    if pfad.exists():
        with contextlib.closing(sqlite3.connect(pfad)) as db:
            if db.execute("SELECT 1 FROM sqlite_master WHERE name = 'transaktion'").fetchone():
                for zeile in db.execute("SELECT finom_id, roh FROM transaktion ORDER BY finom_id"):
                    h.update(repr(zeile).encode())
    return h.hexdigest()


def _zuordnung(k: config.Konfiguration, befehle: dict) -> str:
    abdruck = _fingerabdruck(k)
    if abdruck == _stand(k).get("zugeordnet"):
        return "nichts Neues"
    _fuehre_aus(befehle["zuordnen"], befehle["kontieren"])
    _merke(k, zugeordnet=abdruck)
    return "erledigt"


# Die Bank zuerst: Träfe die Zeitgrenze des Skripts sie beim Erneuern des Zugangs, ginge der neue Schlüssel verloren.
SCHRITTE = (("Bank", _bank), ("Firmenpostfach", _firmenpostfach), ("Gmail", _gmail), ("Zuordnung", _zuordnung))


def _anhaenge(k: config.Konfiguration) -> dict:
    return vorlage.liste(kern.lade_zustand(k.zustand_pfad))


def _relevanz(k: config.Konfiguration, befehle: dict, vorher: set[str], bis: float) -> None:
    """#508: Nur neu dazugekommene unklare Anhänge; was scheitert oder keine Zeit mehr hat, holt der tägliche Lauf.
    Ein Fehler hier lässt den Abruf nicht scheitern."""
    try:
        neu = {h for h, a in _anhaenge(k).items()
               if h not in vorher and a["stand"] == vorlage.OFFEN and not a.get("relevanz_geprueft")}
        if neu and k.relevanz_aktiv and befehle["relevanz"](neu, bis) != 0:
            raise Gescheitert
    except Exception as ex:  # nur die Art
        print(f"Relevanzprüfung gescheitert ({type(ex).__name__}), der tägliche Lauf holt sie nach", file=sys.stderr)


def lauf(k: config.Konfiguration, befehle: dict[str, Callable[..., int]]) -> int:
    """Alle Schritte nacheinander; 1, wenn einer scheitert, sonst ZU_OFT, wenn die Bank pausiert.
    `befehle`: finom, imap, gmail, zuordnen, kontieren als Aufruf; relevanz mit Prüfsummen und Frist."""
    bis = time.monotonic() + GRENZE - RESERVE - k.relevanz_zeitgrenze  # danach beginnt kein Aufruf von Claude mehr
    ergebnisse, rc, vorher = [], 0, set(_anhaenge(k))
    for name, schritt in SCHRITTE:
        try:
            ergebnisse.append(f"{name}: {schritt(k, befehle)}")
        except Pause as ex:
            ergebnisse.append(f"{name}: {ex}")
            rc = ZU_OFT
        except Exception as ex:  # nur die Art: Fehlertexte enthalten Suchen und Absender
            grund = "" if isinstance(ex, Gescheitert) else f" ({ex if isinstance(ex, imap.Fehler) else type(ex).__name__})"
            print(f"{name}: gescheitert{grund}, nächster Abruf versucht es erneut", file=sys.stderr)
            ergebnisse.append(f"{name}: gescheitert")
            rc = 1
    _relevanz(k, befehle, vorher, bis)
    print("Abruf: " + "; ".join(ergebnisse))
    return rc
