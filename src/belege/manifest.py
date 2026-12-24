"""Herkunftsnachweis je Dokument (meta/<sha256>.json) und lokaler Index.

Die Metadaten liegen als eigenes, ebenfalls unveränderbares Objekt im Archiv.
Maßgeblich ist das Archiv; manifest.jsonl ist nur eine lokale Kopie für schnelle
Abfragen und lässt sich jederzeit mit `belege index` neu aufbauen.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

from . import __version__
from .archiv import Archiv

SCHEMA = 1


@dataclass
class Eintrag:
    sha256: str
    groesse: int
    mime: str
    format: str
    dateiname: str
    quelle: str  # gmail | ordner | datei
    quell_id: str | None
    empfangen_am: str | None  # Zeitpunkt laut Quelle (z. B. Mail-Eingang), ISO 8601
    aufgenommen_am: str  # Zeitpunkt der Archivierung, ISO 8601 UTC
    quell_info: dict = field(default_factory=dict)
    erkennung: dict = field(default_factory=dict)
    programm: str = f"belege {__version__}"
    schema: int = SCHEMA

    def als_json(self) -> bytes:
        return json.dumps(asdict(self), ensure_ascii=False, sort_keys=True, indent=2).encode("utf-8")

    @classmethod
    def aus_dict(cls, d: dict) -> "Eintrag":
        bekannte = cls.__dataclass_fields__.keys()
        return cls(**{k: v for k, v in d.items() if k in bekannte})


def anhaengen(index_pfad: Path, eintrag: Eintrag) -> None:
    index_pfad.parent.mkdir(parents=True, exist_ok=True)
    with index_pfad.open("a", encoding="utf-8") as f:
        f.write(json.dumps(asdict(eintrag), ensure_ascii=False, sort_keys=True) + "\n")


def lese_index(index_pfad: Path) -> list[Eintrag]:
    if not index_pfad.exists():
        return []
    eintraege = []
    with index_pfad.open(encoding="utf-8") as f:
        for zeile in f:
            if zeile.strip():
                eintraege.append(Eintrag.aus_dict(json.loads(zeile)))
    return eintraege


def baue_index(archiv: Archiv, index_pfad: Path) -> int:
    eintraege = [
        Eintrag.aus_dict(json.loads(archiv.lese(schluessel)))
        for schluessel in archiv.liste("meta/")
        if schluessel.endswith(".json")
    ]
    eintraege.sort(key=lambda e: (e.aufgenommen_am, e.sha256))
    index_pfad.parent.mkdir(parents=True, exist_ok=True)
    tmp = index_pfad.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        for e in eintraege:
            f.write(json.dumps(asdict(e), ensure_ascii=False, sort_keys=True) + "\n")
    tmp.replace(index_pfad)
    return len(eintraege)
