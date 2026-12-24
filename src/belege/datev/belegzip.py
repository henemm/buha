"""Beleg-ZIP für die „DATEV XML-Schnittstelle online“ (document.xml, Version 5.0).

Das ZIP enthält die Belegdateien und eine document.xml, die jedem Beleg eine GUID gibt.
Dieselbe GUID steht im Buchungsstapel im Feld Beleglink (BEDI "GUID"); so verbindet DATEV
nach dem Import Buchung und Belegbild. Je Belegkreis (Rechnungseingang, Rechnungsausgang,
sonstige) ein eigenes ZIP, weil DATEV Belegtransfer je Belegkreis ein eigenes Verzeichnis mit
aktivierter XML-Schnittstelle verwendet.

Die GUID wird aus dem SHA-256 des Belegs abgeleitet: derselbe Beleg bekommt bei jedem Export
dieselbe GUID und wird in DATEV nicht doppelt angelegt.
"""

from __future__ import annotations

import io
import re
import uuid
import zipfile
from dataclasses import dataclass
from datetime import datetime
from xml.etree import ElementTree as ET

DOC_NS = "http://xml.datev.de/bedi/tps/document/v05.0"
XSI_NS = "http://www.w3.org/2001/XMLSchema-instance"
# Fester Namensraum für die GUID-Ableitung – nie ändern, sonst ändern sich alle GUIDs
GUID_NAMENSRAUM = uuid.UUID("6f1c2a0e-6b7d-4c55-9f0e-2b3c8e7a4d11")

EINGANG, AUSGANG, SONSTIGE = 1, 2, None
BELEGKREIS_NAME = {EINGANG: "Eingang", AUSGANG: "Ausgang", SONSTIGE: "Sonstige"}
ENDUNGEN = {"application/pdf": "pdf", "image/jpeg": "jpg", "image/png": "png", "image/tiff": "tif",
            "application/xml": "xml"}


def guid_fuer(sha256: str) -> str:
    return str(uuid.uuid5(GUID_NAMENSRAUM, sha256)).upper()


@dataclass
class ZipBeleg:
    sha256: str
    daten: bytes
    mime: str
    belegkreis: int | None
    beschreibung: str  # z. B. Rechnungsnummer und Partner, max. 40 Zeichen
    stichworte: str = ""

    @property
    def guid(self) -> str:
        return guid_fuer(self.sha256)

    def dateiname(self, nr: int) -> str:
        stamm = re.sub(r"[^A-Za-z0-9_\-]+", "_", self.beschreibung).strip("_")[:60] or "Beleg"
        return f"{nr:03d}_{stamm}_{self.sha256[:8]}.{ENDUNGEN.get(self.mime, 'bin')}"


def document_xml(
    belege: list[ZipBeleg],
    *,
    mandantenname: str,
    beschreibung: str,
    beraternummer: int | None = None,
    mandantennummer: int | None = None,
    erzeugt_am: datetime | None = None,
) -> tuple[bytes, list[str]]:
    if not belege:
        raise ValueError("Ein Beleg-ZIP braucht mindestens einen Beleg")
    if len(belege) > 4999:
        raise ValueError("Höchstens 4999 Belege je ZIP")
    ET.register_namespace("", DOC_NS)
    ET.register_namespace("xsi", XSI_NS)
    q = lambda name: f"{{{DOC_NS}}}{name}"  # noqa: E731
    archiv = ET.Element(
        q("archive"),
        {
            "version": "5.0",
            "generatingSystem": "henemm-belege",
            f"{{{XSI_NS}}}schemaLocation": f"{DOC_NS} Document_v050.xsd",
        },
    )
    kopf = ET.SubElement(archiv, q("header"))
    ET.SubElement(kopf, q("date")).text = (erzeugt_am or datetime.now()).strftime("%Y-%m-%dT%H:%M:%S")
    ET.SubElement(kopf, q("description")).text = beschreibung[:255]
    if beraternummer is not None:
        ET.SubElement(kopf, q("consultantNumber")).text = str(beraternummer)
    if mandantennummer is not None:
        ET.SubElement(kopf, q("clientNumber")).text = str(mandantennummer)
    ET.SubElement(kopf, q("clientName")).text = mandantenname[:30]
    inhalt = ET.SubElement(archiv, q("content"))
    namen = []
    for nr, b in enumerate(belege, start=1):
        attrs = {"guid": b.guid}
        if b.belegkreis is not None:
            attrs["type"] = str(b.belegkreis)
        dok = ET.SubElement(inhalt, q("document"), attrs)
        ET.SubElement(dok, q("description")).text = b.beschreibung[:40]
        if b.stichworte:
            ET.SubElement(dok, q("keywords")).text = b.stichworte[:255]
        name = b.dateiname(nr)
        namen.append(name)
        ET.SubElement(dok, q("extension"), {f"{{{XSI_NS}}}type": "File", "name": name})
    xml = ET.tostring(archiv, encoding="utf-8", xml_declaration=True)
    return xml, namen


def baue_zip(belege: list[ZipBeleg], **kwargs) -> bytes:
    """ZIP mit document.xml und den Belegen (Inhalt Byte für Byte unverändert)."""
    xml, namen = document_xml(belege, **kwargs)
    puffer = io.BytesIO()
    with zipfile.ZipFile(puffer, "w", compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr("document.xml", xml)
        for name, b in zip(namen, belege):
            z.writestr(name, b.daten)
    return puffer.getvalue()
