"""Aufnahme eines Dokuments ins Archiv – für alle Eingangswege gleich."""

from __future__ import annotations

import contextlib
import fcntl
import hashlib
import json
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from ..archiv import Archiv, dokument_schluessel, meta_schluessel
from ..formate import erkenne, mime_typ
from ..manifest import Eintrag, anhaengen

BILD_MIMES = ("image/",)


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


class SperreBelegt(Exception):
    """Ein anderer schreibender Weg (täglicher Lauf, Dienst, Befehl) hält die gemeinsame Sperre."""


@contextlib.contextmanager
def sperre(zustand_pfad: Path):
    """Gemeinsame Sperre aller schreibenden Wege (flock auf daten/lauf.lock, wie Skript und Dienst); belegt: SperreBelegt.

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
            raise SperreBelegt from None
        yield  # die Sperre endet mit dem Schließen der Datei
