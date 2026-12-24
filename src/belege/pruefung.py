"""Prüft das Archiv: Ist jedes Dokument vorhanden und unverändert?"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field

from .archiv import Archiv, dokument_schluessel


@dataclass
class Pruefbericht:
    geprueft: int = 0
    fehler: list[str] = field(default_factory=list)
    warnungen: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.fehler


def pruefe(archiv: Archiv) -> Pruefbericht:
    b = Pruefbericht()
    mit_meta = set()
    for schluessel in archiv.liste("meta/"):
        if not schluessel.endswith(".json"):
            continue
        h = schluessel.removeprefix("meta/").removesuffix(".json")
        mit_meta.add(h)
        try:
            meta = json.loads(archiv.lese(schluessel))
        except Exception as ex:
            b.fehler.append(f"{schluessel}: Metadaten nicht lesbar ({ex})")
            continue
        if meta.get("sha256") != h:
            b.fehler.append(f"{schluessel}: Hash in den Metadaten passt nicht zum Namen")
        dschl = dokument_schluessel(h)
        if not archiv.existiert(dschl):
            b.fehler.append(f"{dschl}: Dokument fehlt")
            continue
        daten = archiv.lese(dschl)
        if hashlib.sha256(daten).hexdigest() != h:
            b.fehler.append(f"{dschl}: Inhalt verändert (Hash stimmt nicht)")
        elif len(daten) != meta.get("groesse"):
            b.fehler.append(f"{dschl}: Größe stimmt nicht mit den Metadaten überein")
        b.geprueft += 1
    for schluessel in archiv.liste("dokumente/"):
        h = schluessel.removeprefix("dokumente/")
        if h not in mit_meta:
            b.warnungen.append(f"{schluessel}: Dokument ohne Metadaten (abgebrochene Aufnahme?)")
    return b
