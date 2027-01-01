"""Aufnahme eines Dokuments ins Archiv – für alle Eingangswege gleich."""

from __future__ import annotations

import contextlib
import copy
import fcntl
import hashlib
import json
import os
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from ..archiv import Archiv, dokument_schluessel, meta_schluessel
from ..formate import erkenne, mime_typ
from ..manifest import Eintrag, anhaengen, lese_index

BILD_MIMES = ("image/",)
SCHREIB_WARTEN = 15.0  # Sekunden, die BuHa auf ein laufendes Schreiben wartet
LAUF_WARTEN = 300.0  # der Lauf hat Zeit: BuHa holt beim Archivieren in der Schreibsperre auch aus dem Postfach
_JE_EINTRAG = ("anhaenge", "nachsuche")  # Teile von zustand.json, die je Eintrag zusammengeführt werden
_gehalten = threading.local()  # Schreibsperren, die dieser Thread schon hält


@dataclass
class Ergebnis:
    neu: bool
    eintrag: Eintrag


def sha256(daten: bytes) -> str:
    return hashlib.sha256(daten).hexdigest()


def jetzt_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def soll_aufnehmen(dateiname: str, daten: bytes, endungen: list[str], min_bildgroesse_kb: int) -> tuple[bool, str]:
    """Filtert offensichtlich Unpassendes (Signatur-Logos, Kalendereinladungen …)."""
    if not daten:
        return False, "leer"
    endung = Path(dateiname).suffix.lower().lstrip(".")
    mime = mime_typ(daten, dateiname)
    if not endung:
        endung = {"application/pdf": "pdf", "application/xml": "xml"}.get(mime, "")
    if endung not in endungen:
        return False, f"Endung .{endung or '?'} nicht vorgesehen"
    if mime.startswith(BILD_MIMES) and len(daten) < min_bildgroesse_kb * 1024:
        return False, f"Bild kleiner als {min_bildgroesse_kb} KB (vermutlich Logo)"
    return True, ""


def nimm_auf(
    archiv: Archiv,
    daten: bytes,
    *,
    dateiname: str,
    quelle: str,
    quell_id: str | None = None,
    quell_info: dict | None = None,
    empfangen_am: str | None = None,
    index_pfad: Path | None = None,
) -> Ergebnis:
    """Legt das Dokument ab, falls es noch nicht im Archiv ist (Prüfung über den Hash)."""
    h = sha256(daten)
    mschl = meta_schluessel(h)
    if archiv.existiert(mschl):
        return Ergebnis(False, Eintrag.aus_dict(json.loads(archiv.lese(mschl))))

    erkennung = erkenne(daten, dateiname)
    eintrag = Eintrag(
        sha256=h,
        groesse=len(daten),
        mime=erkennung.mime,
        format=erkennung.format,
        dateiname=dateiname,
        quelle=quelle,
        quell_id=quell_id,
        empfangen_am=empfangen_am,
        aufgenommen_am=jetzt_utc(),
        quell_info=quell_info or {},
        erkennung={
            k: v
            for k, v in erkennung.als_dict().items()
            if k in ("syntax", "profil", "profil_id", "gilt_als_e_rechnung", "xml_name", "fehler")
        },
    )
    # Erst das Dokument, dann die Metadaten: Metadaten ohne Dokument kann es so nicht geben.
    archiv.schreibe_neu(dokument_schluessel(h), daten, erkennung.mime)
    if not archiv.schreibe_neu(mschl, eintrag.als_json(), "application/json"):
        # Gleichzeitig von anderer Stelle aufgenommen
        return Ergebnis(False, Eintrag.aus_dict(json.loads(archiv.lese(mschl))))
    if index_pfad is not None:
        anhaengen(index_pfad, eintrag)
    return Ergebnis(True, eintrag)


def lade_zustand(pfad: Path) -> dict:
    return json.loads(pfad.read_text(encoding="utf-8")) if pfad.exists() else {}


def speichere_zustand(pfad: Path, zustand: dict) -> None:
    pfad.parent.mkdir(parents=True, exist_ok=True)
    tmp = pfad.with_suffix(".tmp")
    tmp.write_text(json.dumps(zustand, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(pfad)


def lade_stand(pfad: Path) -> tuple[dict, dict]:
    """#503: (Arbeitsstand, unveränderter Ausgangsstand) für einen Lauf, der am Ende `fuehre_zusammen` ruft."""
    zustand = lade_zustand(pfad)
    return zustand, copy.deepcopy(zustand)


_FEHLT = object()


def _mische(vorher: dict, nachher: dict, frisch: dict, je_eintrag: tuple = ()) -> dict:
    """Nur was der Lauf geändert hat, kommt in den frischen Stand; hat BuHa dasselbe inzwischen geändert, gilt BuHa."""
    ergebnis = dict(frisch)
    for s in vorher.keys() | nachher.keys():
        alt, neu, jetzt = vorher.get(s, _FEHLT), nachher.get(s, _FEHLT), frisch.get(s, _FEHLT)
        if s in je_eintrag:
            ergebnis[s] = _mische(*({} if x is _FEHLT else x for x in (alt, neu, jetzt)))
        elif neu != alt and jetzt == alt:
            if neu is _FEHLT:
                del ergebnis[s]
            else:
                ergebnis[s] = neu
    return ergebnis


def fuehre_zusammen(pfad: Path, vorher: dict, nachher: dict, index_pfad: Path | None = None) -> None:
    """#503: Speichert die Änderungen eines Laufs in zustand.json, ohne zu verlieren, was BuHa seit dem Laden geschrieben hat.
    Was inzwischen archiviert ist, kommt nicht als neuer offener Anhang dazu."""
    with schreibsperre(pfad, LAUF_WARTEN):
        frisch = lade_zustand(pfad)
        ergebnis = _mische(vorher, nachher, frisch, _JE_EINTRAG)
        neu = ergebnis.get("anhaenge", {}).keys() - frisch.get("anhaenge", {}).keys()
        if neu and index_pfad is not None:
            for h in neu & {e.sha256 for e in lese_index(index_pfad)}:
                del ergebnis["anhaenge"][h]
        speichere_zustand(pfad, ergebnis)


class SperreBelegt(Exception):
    """Ein anderer schreibender Weg (Lauf, Dienst, Befehl) hält die Sperre; der Text nennt die Datei."""


@contextlib.contextmanager
def schreibsperre(zustand_pfad: Path, warten: float | None = None):
    """#503 (ADR-0053): kurze Sperre um jedes Schreiben in Merkliste, Archiv und Zuordnung (flock auf daten/schreiben.lock).
    Wartet bis zu `warten` Sekunden (Vorgabe SCHREIB_WARTEN), dann SperreBelegt. Im selben Thread verschachtelbar; nie im
    Event-Loop nehmen. Reihenfolge immer: lauf.lock, schreiben.lock, Datenbank-Transaktion."""
    pfad = zustand_pfad.parent / "schreiben.lock"
    halter = _gehalten.__dict__.setdefault("pfade", set())
    if str(pfad) in halter:
        yield
        return
    pfad.parent.mkdir(parents=True, exist_ok=True)
    ende = time.monotonic() + (SCHREIB_WARTEN if warten is None else warten)
    with open(pfad, "a") as f:
        while True:
            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() >= ende:
                    raise SperreBelegt("daten/schreiben.lock") from None
                time.sleep(0.05)
        halter.add(str(pfad))
        try:
            yield  # die Sperre endet mit dem Schließen der Datei
        finally:
            halter.discard(str(pfad))


@contextlib.contextmanager
def archivierschutz(zustand_pfad: Path):
    """#503: Schreibsperre des Laufs um ein Ablegen; gibt die gerade weggelassenen Prüfsummen, auch von eben erst."""
    with schreibsperre(zustand_pfad, LAUF_WARTEN):
        yield {h for h, a in lade_zustand(zustand_pfad).get("anhaenge", {}).items() if a["stand"] == "weglassen"}


@contextlib.contextmanager
def sperre(zustand_pfad: Path):
    """Ein Lauf oder schreibender Befehl zugleich (flock auf daten/lauf.lock, wie das Skript); belegt: SperreBelegt. BuHa
    wartet darauf nicht, das Schreiben selbst schützt `schreibsperre` (#503).

    scripts/taeglicher-lauf.sh hält die Sperre selbst und setzt BELEGE_SPERRE_GEHALTEN=1 für seine Kindprozesse.
    """
    if os.environ.get("BELEGE_SPERRE_GEHALTEN") == "1":
        yield
        return
    pfad = zustand_pfad.parent / "lauf.lock"
    pfad.parent.mkdir(parents=True, exist_ok=True)
    with open(pfad, "a") as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SperreBelegt("daten/lauf.lock") from None
        yield  # die Sperre endet mit dem Schließen der Datei
