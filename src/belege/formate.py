"""Erkennt Dateityp und E-Rechnungsformat (ZUGFeRD/Factur-X, XRechnung CII/UBL).

Nur Erkennung und ein paar Kopfdaten zur Kontrolle; das eigentliche Auslesen der
Rechnung kommt in einer späteren Phase.
"""

from __future__ import annotations

import io
import mimetypes
from dataclasses import asdict, dataclass

from defusedxml import ElementTree as ET

NS = {
    "rsm": "urn:un:unece:uncefact:data:standard:CrossIndustryInvoice:100",
    "ram": "urn:un:unece:uncefact:data:standard:ReusableAggregateBusinessInformationEntity:100",
    "udt": "urn:un:unece:uncefact:data:standard:UnqualifiedDataType:100",
    "inv": "urn:oasis:names:specification:ubl:schema:xsd:Invoice-2",
    "cn": "urn:oasis:names:specification:ubl:schema:xsd:CreditNote-2",
    "cbc": "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2",
    "cac": "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2",
}
CII_ROOT = f"{{{NS['rsm']}}}CrossIndustryInvoice"
UBL_ROOTS = {f"{{{NS['inv']}}}Invoice": "Rechnung", f"{{{NS['cn']}}}CreditNote": "Gutschrift"}

# Dateinamen, unter denen E-Rechnungs-XML in hybriden PDFs eingebettet wird
EINGEBETTETE_NAMEN = {"factur-x.xml", "zugferd-invoice.xml", "zugferd_invoice.xml", "xrechnung.xml"}


@dataclass
class Erkennung:
    mime: str
    format: str  # zugferd | e-rechnung-xml | xml | pdf | bild | sonstig
    syntax: str | None = None  # CII | UBL
    profil: str | None = None  # z. B. "EN 16931", "XRechnung", "BASIC WL"
    profil_id: str | None = None
    gilt_als_e_rechnung: bool = False  # im Sinne von § 14 UStG (EN 16931)
    xml_name: str | None = None
    rechnungsnummer: str | None = None
    datum: str | None = None
    verkaeufer: str | None = None
    brutto: str | None = None
    waehrung: str | None = None
    fehler: str | None = None

    def als_dict(self) -> dict:
        return {k: v for k, v in asdict(self).items() if v is not None}


def mime_typ(daten: bytes, dateiname: str = "") -> str:
    kopf = daten[:16]
    if kopf.startswith(b"%PDF"):
        return "application/pdf"
    if kopf.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if kopf.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if kopf[:4] in (b"II*\x00", b"MM\x00*"):
        return "image/tiff"
    if kopf[4:12] in (b"ftypheic", b"ftypheix", b"ftypmif1", b"ftypmsf1"):
        return "image/heic"
    probe = daten[:512].lstrip(b"\xef\xbb\xbf \t\r\n")
    if probe.startswith(b"<?xml") or probe.startswith(b"<"):
        return "application/xml"
    geraten, _ = mimetypes.guess_type(dateiname)
    return geraten or "application/octet-stream"


def _profil_lesbar(profil_id: str) -> tuple[str, bool]:
    """Ordnet die Profilkennung ein. Zweiter Wert: erfüllt die Anforderungen der EN 16931."""
    p = profil_id.lower()
    if "xrechnung" in p:
        return "XRechnung", True
    if "basicwl" in p:
        return "BASIC WL", False  # keine E-Rechnung im Sinne des UStG
    if "minimum" in p:
        return "MINIMUM", False  # keine E-Rechnung im Sinne des UStG
    if "extended" in p:
        return "EXTENDED", True
    if p.endswith("factur-x.eu:1p0:basic") or "zugferd.de:2p0:basic" in p:
        return "BASIC", True
    if p.startswith("urn:cen.eu:en16931:2017"):
        return "EN 16931", True
    return profil_id, False


def _text(wurzel, pfad: str) -> str | None:
    el = wurzel.find(pfad, NS)
    return el.text.strip() if el is not None and el.text else None


def _lies_xml(daten: bytes, e: Erkennung) -> bool:
    """Füllt e aus einem E-Rechnungs-XML. False, wenn es keins ist."""
    try:
        wurzel = ET.fromstring(daten)
    except Exception as ex:  # defusedxml wirft bei gefährlichem XML eigene Fehler
        e.fehler = f"XML nicht lesbar: {ex}"
        return False
    if wurzel.tag == CII_ROOT:
        e.syntax = "CII"
        e.profil_id = _text(
            wurzel, "rsm:ExchangedDocumentContext/ram:GuidelineSpecifiedDocumentContextParameter/ram:ID"
        )
        e.rechnungsnummer = _text(wurzel, "rsm:ExchangedDocument/ram:ID")
        e.datum = _text(wurzel, "rsm:ExchangedDocument/ram:IssueDateTime/udt:DateTimeString")
        handel = "rsm:SupplyChainTradeTransaction/"
        e.verkaeufer = _text(wurzel, handel + "ram:ApplicableHeaderTradeAgreement/ram:SellerTradeParty/ram:Name")
        abr = handel + "ram:ApplicableHeaderTradeSettlement/"
        e.waehrung = _text(wurzel, abr + "ram:InvoiceCurrencyCode")
        e.brutto = _text(
            wurzel, abr + "ram:SpecifiedTradeSettlementHeaderMonetarySummation/ram:GrandTotalAmount"
        )
    elif wurzel.tag in UBL_ROOTS:
        e.syntax = "UBL"
        e.profil_id = _text(wurzel, "cbc:CustomizationID")
        e.rechnungsnummer = _text(wurzel, "cbc:ID")
        e.datum = _text(wurzel, "cbc:IssueDate")
        e.verkaeufer = _text(
            wurzel, "cac:AccountingSupplierParty/cac:Party/cac:PartyLegalEntity/cbc:RegistrationName"
        ) or _text(wurzel, "cac:AccountingSupplierParty/cac:Party/cac:PartyName/cbc:Name")
        e.waehrung = _text(wurzel, "cbc:DocumentCurrencyCode")
        e.brutto = _text(wurzel, "cac:LegalMonetaryTotal/cbc:TaxInclusiveAmount")
    else:
        return False
    if e.profil_id:
        e.profil, e.gilt_als_e_rechnung = _profil_lesbar(e.profil_id)
    return True


def _eingebettete_xml(daten: bytes) -> list[tuple[str, bytes]]:
    from pypdf import PdfReader

    leser = PdfReader(io.BytesIO(daten))
    gefunden = []
    for name, inhalte in (leser.attachments or {}).items():
        if not name.lower().endswith(".xml"):
            continue
        for inhalt in inhalte:
            gefunden.append((name, inhalt))
    # Bekannte Namen zuerst prüfen
    gefunden.sort(key=lambda t: t[0].lower() not in EINGEBETTETE_NAMEN)
    return gefunden


def erkenne(daten: bytes, dateiname: str = "") -> Erkennung:
    mime = mime_typ(daten, dateiname)
    if mime == "application/pdf":
        e = Erkennung(mime=mime, format="pdf")
        try:
            anhaenge = _eingebettete_xml(daten)
        except Exception as ex:
            e.fehler = f"PDF nicht lesbar: {ex}"
            return e
        for name, inhalt in anhaenge:
            probe = Erkennung(mime=mime, format="zugferd", xml_name=name)
            if _lies_xml(inhalt, probe):
                return probe
        return e
    if mime == "application/xml":
        e = Erkennung(mime=mime, format="e-rechnung-xml")
        if _lies_xml(daten, e):
            return e
        return Erkennung(mime=mime, format="xml", fehler=e.fehler)
    if mime.startswith("image/"):
        return Erkennung(mime=mime, format="bild")
    return Erkennung(mime=mime, format="sonstig")
