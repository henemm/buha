"""Liest Betrag, Datum, Aussteller, Rechnungsnummer und Umsatzsteuer aus einem Beleg (#20).

Reihenfolge fest: E-Rechnung (XML-Datei oder im PDF eingebettet) → Text des PDFs → nichts.
Liest nur, schreibt nichts; die Angaben kommen nicht in die unveränderbaren Metadaten.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from defusedxml import ElementTree as ET

from . import erkennung, formate, texte_de
from .erkennung import Regeln

# #446 (ADR-0047): Stand der Lesart. Bei jeder Änderung, die für einen schon gelesenen Beleg andere Angaben ergeben kann
# (Regeln für Beträge, Datum, Nummer, Aussteller, Steuer), um eins erhöhen: der nächste Lauf liest dann den gespeicherten
# Zwischenstand `beleg_angaben` aller Belege neu. 2: Rechnungsbetrag statt zu zahlender Betrag (#439).
STAND = 2
HINWEIS_KATEGORIE = {"AE": "13b", "E": "steuerfrei", "Z": "steuerfrei", "K": "steuerfrei", "G": "steuerfrei",
                     "O": "steuerfrei"}


@dataclass
class Teil:  # #98: ein Steuersatz eines Belegs mit mehreren Sätzen
    satz: Decimal
    netto: Decimal
    steuer: Decimal


@dataclass
class Angaben:
    quelle: str = "keine"  # xml | text | keine
    art: str | None = None  # rechnung | gutschrift
    rechnungsnummer: str | None = None
    datum: str | None = None
    leistungsdatum: str | None = None
    aussteller: str | None = None
    aussteller_anschrift: bool | None = None
    aussteller_steuernr: str | None = None
    empfaenger: str | None = None
    empfaenger_anschrift: bool | None = None
    leistung: bool | None = None
    netto: Decimal | None = None
    steuer: Decimal | None = None
    brutto: Decimal | None = None
    waehrung: str | None = None
    steuersaetze: list[Decimal] = field(default_factory=list)
    hinweis: str | None = None  # 13b | steuerfrei | eigenbeleg (#361)
    hinweis_vermutet: bool | None = None  # #62: `hinweis` „13b“ nur vermutet (Ausland, keine Steuer, kein Hinweistext)
    steuer_fremd: bool | None = None  # #64: ausgewiesene Steuer ist die eines anderen Landes (kein deutscher Vorsteuersatz)
    teile: list[Teil] = field(default_factory=list)  # je Steuersatz Netto und Steuer, Summe genau das Brutto
    positionen: list[Decimal] = field(default_factory=list)  # #399: Einzelpreise, deren Summe das Brutto ist

    def als_dict(self) -> dict:
        return {k: v for k, v in asdict(self).items() if v is not None and v != []}


def _fremde_steuer(a: Angaben) -> Angaben:
    """#64: Steuer ausgewiesen, aber nicht die deutsche: kein Satz 19 oder 7 (0 zählt nicht), oder ein Satz neben einer
    ausländischen USt-IdNr. (EU: One-Stop-Shop, der Aussteller weist deutsche Steuer aus; Ziffer vorn: Steuernummer)."""
    positiv = [s for s in a.steuersaetze if s]
    nummer = a.aussteller_steuernr or ""
    ausland = bool(nummer) and not nummer.startswith(("DE", "EU")) and not nummer[0].isdigit()
    if not a.hinweis and positiv and (ausland or all(s not in (Decimal(19), Decimal(7)) for s in positiv)):
        a.steuer_fremd = True
    return a


def lies(daten: bytes, dateiname: str = "", regeln: Regeln | None = None) -> Angaben:
    return _fremde_steuer(_lies(daten, dateiname, regeln))


def _lies(daten: bytes, dateiname: str = "", regeln: Regeln | None = None) -> Angaben:
    try:
        xml = _e_rechnung(daten, dateiname)
        if xml is not None:
            return _aus_xml(xml)
        mime = formate.mime_typ(daten, dateiname)
        text = erkennung.pdf_text(daten) if mime == "application/pdf" else ""
        if (eigen := _eigenbeleg(text)) is not None:
            return eigen
        if mime == "message/rfc822":  # #154: Rechnung im Mailtext
            text = erkennung.mail_text(daten)
        if len(text.strip()) < erkennung.MIN_TEXT:  # Scan oder Foto: Texterkennung (#68)
            text = erkennung.ocr_text(daten, mime)
        if len(text.strip()) >= erkennung.MIN_TEXT:
            return _aus_text(text, regeln or Regeln())
    except Exception:  # kaputte oder unerwartete Dateien: nichts auslesen, nie abbrechen
        pass
    return Angaben()


_E = texte_de.EIGENBELEG
# #361: der Kopf eines Eigenbelegs, wie `eigenbeleg.dokument` ihn setzt. Nur ab dem Anfang der Datei: weiter unten steht der
# Text des Betreibers, der dieselben Namen enthalten kann.
_EIGENBELEG = re.compile(rf"\s*{_E['titel']}\s+{_E['angabe.vermerk']}:\s+{re.escape(_E['vermerk'])}\s+"
                         rf"{_E['angabe.datum']}:\s+(\d\d)\.(\d\d)\.(\d{{4}})\s+{_E['angabe.betrag']}:\s+([\d.]+,\d\d) EUR\s+"
                         rf"{_E['angabe.empfaenger']}:\s+(.+?)\s+{re.escape(_E['angabe.gegenstand'])}:", re.S)


def _eigenbeleg(text: str) -> Angaben | None:
    """#361: Die Angaben eines Eigenbelegs aus BuHa, ohne Steuer (ADR-0019, ADR-0040); None bei jedem anderen Beleg."""
    if (m := _EIGENBELEG.match(text)) is None:
        return None
    tag, monat, jahr, betrag, name = m.groups()
    brutto = Decimal(betrag.replace(".", "").replace(",", "."))
    return Angaben(quelle="text", art="rechnung", datum=f"{jahr}-{monat}-{tag}", aussteller=" ".join(name.split()), leistung=True,
                   netto=brutto, brutto=brutto, waehrung="EUR", hinweis="eigenbeleg")


def _e_rechnung(daten: bytes, dateiname: str):
    e = formate.erkenne(daten, dateiname)
    if e.format == "e-rechnung-xml":
        return ET.fromstring(daten)
    if e.format == "zugferd":
        return ET.fromstring(dict(formate._eingebettete_xml(daten))[e.xml_name])
    return None


# ---- E-Rechnung (CII und UBL); Elemente über den lokalen Namen, damit Invoice und CreditNote gleich gehen ----

def _t(el, pfad: str) -> str | None:
    if el is None:
        return None
    x = el.find("/".join(f"{{*}}{teil}" for teil in pfad.split("/")))
    return x.text.strip() if x is not None and x.text and x.text.strip() else None


def _iso(wert: str | None) -> str | None:
    if wert and re.fullmatch(r"\d{8}", wert):
        return f"{wert[:4]}-{wert[4:6]}-{wert[6:]}"
    return wert[:10] if wert else None


def _dez(wert: str | None) -> Decimal | None:
    return Decimal(wert) if wert else None


def _partei(a: Angaben, wer: str, partei, steuer_pfad: str) -> None:
    name = _t(partei, "Name") or _t(partei, "PartyLegalEntity/RegistrationName") or _t(partei, "PartyName/Name")
    ort = _t(partei, "PostalTradeAddress/CityName") or _t(partei, "PostalAddress/CityName")
    setattr(a, wer, name)
    setattr(a, wer + "_anschrift", bool(ort) if name else None)
    if wer == "aussteller":
        a.aussteller_steuernr = _t(partei, steuer_pfad)


def _aus_xml(w) -> Angaben:
    a = Angaben(quelle="xml", art="rechnung")
    if w.tag == formate.CII_ROOT:
        _aus_cii(a, w)
    else:
        _aus_ubl(a, w)
    a.waehrung = a.waehrung or "EUR"
    return a


def _aus_cii(a: Angaben, w) -> None:
    doc, tx = w.find("{*}ExchangedDocument"), w.find("{*}SupplyChainTradeTransaction")
    a.art = "gutschrift" if _t(doc, "TypeCode") == "381" else "rechnung"
    a.rechnungsnummer = _t(doc, "ID")
    a.datum = _iso(_t(doc, "IssueDateTime/DateTimeString"))
    vereinb, abr = tx.find("{*}ApplicableHeaderTradeAgreement"), tx.find("{*}ApplicableHeaderTradeSettlement")
    _partei(a, "aussteller", vereinb.find("{*}SellerTradeParty"), "SpecifiedTaxRegistration/ID")
    _partei(a, "empfaenger", vereinb.find("{*}BuyerTradeParty"), "")
    a.leistungsdatum = _iso(
        _t(tx, "ApplicableHeaderTradeDelivery/ActualDeliverySupplyChainEvent/OccurrenceDateTime/DateTimeString")
        or _t(abr, "BillingSpecifiedPeriod/StartDateTime/DateTimeString"))
    a.leistung = tx.find("{*}IncludedSupplyChainTradeLineItem") is not None
    summe = abr.find("{*}SpecifiedTradeSettlementHeaderMonetarySummation")
    a.netto, a.steuer = _dez(_t(summe, "TaxBasisTotalAmount")), _dez(_t(summe, "TaxTotalAmount"))
    a.brutto, a.waehrung = _dez(_t(summe, "GrandTotalAmount")), _t(abr, "InvoiceCurrencyCode")
    _steuergruppen(a, abr.findall("{*}ApplicableTradeTax"), "CategoryCode", "RateApplicablePercent", "BasisAmount",
                   "CalculatedAmount")


def _aus_ubl(a: Angaben, w) -> None:
    a.art = "gutschrift" if w.tag.endswith("}CreditNote") else "rechnung"
    a.rechnungsnummer, a.datum = _t(w, "ID"), _iso(_t(w, "IssueDate"))
    a.leistungsdatum = _iso(_t(w, "Delivery/ActualDeliveryDate") or _t(w, "InvoicePeriod/StartDate"))
    _partei(a, "aussteller", w.find("{*}AccountingSupplierParty/{*}Party"), "PartyTaxScheme/CompanyID")
    _partei(a, "empfaenger", w.find("{*}AccountingCustomerParty/{*}Party"), "")
    a.leistung = w.find("{*}InvoiceLine") is not None or w.find("{*}CreditNoteLine") is not None
    a.netto = _dez(_t(w, "LegalMonetaryTotal/TaxExclusiveAmount"))
    a.steuer = _dez(_t(w, "TaxTotal/TaxAmount"))
    a.brutto = _dez(_t(w, "LegalMonetaryTotal/TaxInclusiveAmount"))
    a.waehrung = _t(w, "DocumentCurrencyCode")
    _steuergruppen(a, w.findall("{*}TaxTotal/{*}TaxSubtotal"), "TaxCategory/ID", "TaxCategory/Percent", "TaxableAmount",
                   "TaxAmount")


def _steuergruppen(a: Angaben, gruppen, kategorie: str, satz: str, netto: str, steuer: str) -> None:
    teile = []
    for g in gruppen:
        wert = _dez(_t(g, satz))
        if wert is not None and wert.normalize() not in a.steuersaetze:
            a.steuersaetze.append(wert.normalize())
        a.hinweis = a.hinweis or HINWEIS_KATEGORIE.get(_t(g, kategorie) or "")
        teile.append((wert, _dez(_t(g, netto)), _dez(_t(g, steuer))))
    a.teile = _passende_teile(teile, a.brutto)


def _passende_teile(teile: list[tuple], brutto: Decimal | None) -> list[Teil]:
    """#98: Teile nur, wenn jeder vollständig ist und alle zusammen genau das Brutto ergeben; sonst keine."""
    if not teile or brutto is None or any(None in t for t in teile) or sum(n + s for _, n, s in teile) != brutto:
        return []
    return [Teil(satz.normalize(), netto, steuer) for satz, netto, steuer in teile]


# ---- Text-PDF: feste Regeln, deutsch und englisch ----

ZAHL = re.compile(r"(?<![\d.,])\d{1,3}(?:[.,\xa0\N{NARROW NO-BREAK SPACE}]?\d{3})*[.,]\d{2}(?![.,]?\d)")
SUMME = re.compile(r"\b(?:Gesamtbetrag|Rechnungsbetrag|Endbetrag|Summe brutto|Gesamtsumme(?!\s+Steuer)"
                   r"|Summe(?!\s+Steuer)(?:\s*\(brutto\))?|Gesamt|Total(?!\s+(?:excl|VAT|tax|HT\b|TVA))"
                   r"|Amount due|Amount paid|Zahlbetrag|Zu zahlender Betrag|Auszahlungsbetrag"
                   # #53: ohne Netto; „Gesamtpreis“ als Spaltenkopf (ohne Betrag in der Zeile) zählt nicht
                   r"|(?:Gesamtpreis|Insgesamt)(?![\s(:]*netto)(?=[^\n]*\d[.,]\d\d)"
                   # #57: französisch; „Montant TTC“ als Spaltenkopf (ohne Betrag in der Zeile) zählt nicht
                   r"|Montant(?:\s+total)?(?:\s+(?:à payer|payé|dû))?\s+TTC(?=[^\n]*\d[.,]\d\d)|Net à payer)(?!\w)", re.I)
# #52: Zeilen wie „USt. Gesamt 100,00 19,00“ oder „Gesamt USt 19,00“ nennen die Steuer, nicht den Rechnungsbetrag.
_MIT_SATZ = r"(?:\(?\d{1,2}(?:[.,]\d{1,2})?\s?%\)?[\s:]*)?"
STEUERSUMME = re.compile(
    r"(?<!inkl\. )(?<!inkl )(?<!incl\. )(?<!incl )\b(?:MwSt|USt|Umsatzsteuer|VAT|Tax)\b\.?[\s:-]*" + _MIT_SATZ
    + r"(?:Gesamt|Summe|Total)\b(?=.*\d[.,]\d\d)"
    + r"|\b(?:Gesamt\w*|Summe|Total)\s+(?:MwSt|USt|Umsatzsteuer|VAT)\b\.?[\s:]*" + _MIT_SATZ + r"(?:€|EUR)?\s*(?=\d)",
    re.I)
NETTO = re.compile(r"\b(?:Netto|Zwischensumme|Teilsumme|Subtotal)", re.I)
# #54: Rechnungsbetrag nur als Spaltenkopf einer Summentabelle („USt-Satz Nettobetrag USt-Betrag Bruttorechnungsbetrag“)
SUMME_KOPF = re.compile(r"(?:Brutto-?)?Rechnungsbetrag", re.I)
STEUER = re.compile(r"\b(?:MwSt|USt|Mehrwertsteuer|Umsatzsteuer|Steuern|VAT|Tax|TVA|IVA|BTW)\b", re.I)
SATZ = re.compile(r"(?<![\d.,])(\d{1,2}(?:[.,]\d{1,2})?)\s?%")
SPALTENWERT = re.compile(SATZ.pattern + "|" + ZAHL.pattern)  # #54: ein Wert je Spalte
SATZ_BEKANNT = re.compile(r"(?<![\d.,])(19|7|0)(?:[.,]0+)?\s?%")
RABATT = re.compile(r"Rabatt|Skonto|discount|\boff\b|Ersparnis", re.I)
WAEHRUNGEN = ((re.compile(r"\$|USD"), "USD"), (re.compile(r"£|GBP"), "GBP"), (re.compile(r"CHF"), "CHF"))
MONATE = {"jan": 1, "feb": 2, "mär": 3, "mae": 3, "mar": 3, "apr": 4, "mai": 5, "may": 5, "jun": 6, "jul": 7,
          "aug": 8, "sep": 9, "okt": 10, "oct": 10, "nov": 11, "dez": 12, "dec": 12}
# #169: nur echte Monatsnamen (ausgeschrieben oder abgekürzt), kein Wort, das bloß so anfängt
MONATSNAME = re.compile(r"jan(?:uar|uary)?|feb(?:ruar|ruary)?|mär(?:z)?|mae(?:rz)?|mar(?:ch|s)?|apr(?:il)?|mai|may"
                        r"|jun[ie]?|jul[iy]?|aug(?:ust)?|sept?(?:ember)?|okt(?:ober)?|oct(?:ober)?|nov(?:ember)?"
                        r"|dez(?:ember)?|dec(?:ember)?", re.I)
DATUM = re.compile(r"(?<!\d)(?:(\d{1,2})\.(\d{1,2})\.(\d{4}|\d{2})(?!\d)|(\d{4})-(\d{2})-(\d{2})"
                   r"|(\d{1,2})(?:st|nd|rd|th)?(?:\.\s*|[ \t]+)([A-Za-zÄä]{3,9})\.?\s+(\d{4})"  # #347: „30th November 2026“
                   r"|([A-Za-z]{3,9})\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})"
                   r"|(\d{4})/(\d{2})/(\d{2})|(\d{1,2})/(\d{1,2})/(\d{4})(?![\d/]))")
DATUM_WORT = re.compile(r"\b(?:Rechnungsdatum|Invoice date|Date of issue|Date d[’']émission|Date de (?:la )?facture"
                        r"|Datum|Date(?!\s+d[’']échéance))\b", re.I)  # #57: Fälligkeit ist kein Rechnungsdatum
LEISTUNG_WORT = re.compile(r"Leistungsdatum|Lieferdatum|Leistungszeitraum|Service period|Billing period", re.I)
NUMMER = re.compile(r"(?:Rechnung Nr\.?|Rechnungs-?Nr\.?|Rechnungs-?Nummer|Beleg-?Nr\.?|Beleg-?nummer"
                    r"|Invoice (?:number|no\.?|N[°º])|Invoice #|Receipt number|Receipt #"
                    r"|Numéro de (?:facture|reçu)|N[°º] de facture|Facture n[°º]"
                    r"|Dokument-?(?:Nr\.?|nummer)|Dokument(?=[ \t]*:))[ \t]*:?[ \t]*", re.I)  # #57: französisch; #134: „Dokument:“
# #135: Flugbelege tragen nur einen Buchungscode; er gilt nur, wenn keine andere Nummer gefunden wird
NUMMER_BUCHUNG = re.compile(r"(?:Buchungs-?code|Buchungs-?referenz|Booking (?:reference|code))(?:[ \t]+(?:für den Check-in|for check-in))?[ \t]*:?[ \t]*", re.I)
NUMMER_WERT = re.compile(r"in_(?=[A-Z0-9]*\d)[A-Z0-9]{6,}|(?=[A-Z0-9/-]*\d)[A-Z0-9]+(?:[-/][A-Z0-9]+)*(?:[ \xa0]\d{3,}(?![.,]?\d))?", re.I)
NUMMER_VORRANG = re.compile(r"Invoice number|Rechnungsnummer|Numéro de facture", re.I)
BESCHRIFTUNG = re.compile(r"[^\d:]{2,60}:")  # #57: Zeile nur aus einer Beschriftung, Wert steht woanders
KENN_WORT = re.compile(r"USt-?IdNr|USt-?ID|VAT|Steuernummer|St\.-Nr\.", re.I)
KENNUNG = re.compile(r"\b(?:(?:AT|BE|BG|CY|CZ|DE|DK|EE|EL|ES|EU|FI|FR|HR|HU|IE|IT|LT|LU|LV|MT|NL|PL|PT|RO|SE|SI|SK|XI)"
                     r"[0-9A-Z]{8,12}|\d{2,3}/\d{3,4}/\d{4,5})\b")
HINWEIS_13B = re.compile(r"Steuerschuldnerschaft des Leistungsempfängers|Reverse Charge|§\s?13b", re.I)
HINWEIS_FREI = re.compile(r"steuerfrei|§\s?4 Nr\.|nicht steuerbar|Kleinunternehmer|§\s?19 UStG", re.I)
RECHTSFORM = re.compile(r"\b(?:GmbH|GMBH|AG|UG|GbR|e\.K\.|KG|Inc\.|INC\.|Ltd\.?|LTD\.?|LIMITED|Limited|LLC|B\.V\.|S\.A\.|SASU|SAS"
                        r"|PBC|Co\.|Pte\.|PTE\.|DAC|S\.à r\.l\.|S\.a\.r\.l\.)(?!\w)")
RECHTSFORM_FOLGE = re.compile(r"[\s&,]*" + RECHTSFORM.pattern)  # #169: „GmbH & Co. KG“, „PTE. LTD.“
KEIN_NAME = re.compile(r"\?|http|www\.|@|^[^:]{2,40}:\s*\S*\d", re.I)  # #169: Frage, Web, Mail, Beschriftung+Kennung
UEBERSCHRIFT = re.compile(r"^(?:page\s+\d+(?:\s+(?:of|/)\s+\d+)?|seite\s+\d+(?:\s*(?:von|/)\s*\d+)?|rechnung(?:s\w*)?|invoice|receipt"
                          r"|quittung|beleg|gutschrift|bill to|rechnungsempf[aä]nger|empf[aä]nger|kunde|customer)\W*$", re.I)
AUSLAND_FORM = re.compile(r"\b(?:Inc\.?|Ltd\.?|LLC|Limited|B\.V\.|S\.A\.|S\.à\s?r\.l\.|PBC|Corp\.?|Pty|Oy|AB|ApS)(?!\w)")
AUSLAND_LAND = re.compile(r"\b(?:USA|United States|United Kingdom|UK|Ireland|Irland|Netherlands|Niederlande|Canada|Kanada"
                          r"|Singapore|Australia)\b|,\s?[A-Z]{2}\s\d{5}\b")
PLZ_ORT = re.compile(r"\b(?:[A-Z]{1,2}-)?\d{4,5}\s+[A-ZÄÖÜ][\w\-]+|\b[A-Z]{2}\s\d{5}\b")


def _betrag(s: str) -> Decimal:
    s = re.sub(r"\s", "", s)
    return Decimal(re.sub(r"[.,]", "", s[:-3]) + "." + s[-2:])


def _unter_beschriftungen(zeilen: list[str], i: int) -> list[str]:
    """#443: Beschriftungen („Zwischensumme (Netto)“, „Mehrwertsteuer (19%)“, „Gesamtbetrag (Brutto)“) stehen untereinander,
    die Beträge erst danach, je einer pro Zeile. Der Betrag der Zeile i ist dann der an derselben Stelle des Betragsblocks;
    reicht der Block nicht für alle Beschriftungen, bleibt es beim bisherigen Verhalten (leere Liste)."""
    def beschriftung(z: str) -> bool:
        return not ZAHL.search(z) and bool(SUMME.search(z) or NETTO.search(z) or STEUER.search(z))
    von = i
    while von > 0 and beschriftung(zeilen[von - 1]):
        von -= 1
    bis = i + 1
    while bis < len(zeilen) and beschriftung(zeilen[bis]):
        bis += 1
    if bis - von < 2:
        return []
    werte = zeilen[bis:bis + (bis - von)]
    if len(werte) < bis - von or not all(ZAHL.search(z) and OHNE_WORT.fullmatch(z) for z in werte):
        return []
    return ZAHL.findall(werte[i - von])


def _hinter(zeilen: list[str], wort: re.Pattern, letzte: bool = False, letzter_betrag: bool = False,
            ohne_null: bool = False):
    """Betrag hinter dem Schlüsselwort (gleiche oder nächste Zeile); (Betrag, Zeilennummer) oder (None, None).
    ohne_null: Schlüsselwörter mit dem Betrag 0,00 überspringen (#55)."""
    folge = range(len(zeilen) - 1, -1, -1) if letzte else range(len(zeilen))
    for i in folge:
        for m in wort.finditer(zeilen[i]):
            rest = (ZAHL.findall(zeilen[i][m.end():]) or _unter_beschriftungen(zeilen, i)
                    or ZAHL.findall(zeilen[i + 1] if i + 1 < len(zeilen) else ""))
            wert = _betrag(rest[-1] if letzter_betrag else rest[0]) if rest else None
            if wert is not None and not (ohne_null and wert == 0):
                return wert, i
    return None, None


def _betrag_in_zeile(zeile: str) -> bool:
    """Steht hinter einem Summenwort der Zeile schon ein Betrag (dann ist die Folgezeile nicht die Betragszeile)?"""
    return any(ZAHL.search(zeile[m.end():]) for m in SUMME.finditer(zeile))


def _aus_spalte(zeilen: list[str], kopf: re.Pattern):
    """#54: Betrag in der Spalte unter einem Kopfwort, wenn der Kopf selbst keine Beträge hat. Nur wenn die Zeile darunter
    genau so viele Werte (Beträge und Sätze) hat wie der Kopf Spalten, sonst lieber leer als falsch.
    (Betrag, Zeilennummer des Kopfs) oder (None, None)."""
    for i, (z, unten) in enumerate(zip(zeilen, zeilen[1:])):
        spalten = z.split()
        nr = [j for j, s in enumerate(spalten) if kopf.fullmatch(s)]
        werte = [m[0] for m in SPALTENWERT.finditer(unten)]
        if len(nr) == 1 and not ZAHL.search(z) and len(werte) == len(spalten) and ZAHL.fullmatch(werte[nr[0]]):
            return _betrag(werte[nr[0]]), i
    return None, None


# #56: Zeile ohne Wort, nur Beträge und Zahlen (z. B. „59,28 32,60 €“ unter den Spalten kWh und €)
OHNE_WORT = re.compile(r"[^A-Za-zÄÖÜäöüß]*(?:EUR[^A-Za-zÄÖÜäöüß]*)?")


def _summe_ohne_wort(zeilen: list[str]):
    """#56: Unter einer Tabelle steht eine Zeile ohne Wort; ihr letzter Betrag ist das Brutto, wenn er die Summe der
    letzten Beträge von mindestens zwei Zeilen direkt darüber ist. Rundet jede Zeile einzeln, darf die Summe um weniger
    als einen halben Cent je Zeile abweichen; sonst lieber leer als falsch. (Betrag, Zeilennummer) oder (None, None)."""
    for i in range(len(zeilen) - 1, 1, -1):
        werte = ZAHL.findall(zeilen[i])
        if not werte or not OHNE_WORT.fullmatch(zeilen[i]):
            continue
        ziel, summe, k = _betrag(werte[-1]), Decimal(0), 0
        for z in reversed(zeilen[:i]):
            spalte = ZAHL.findall(z)
            if not spalte:
                break
            summe, k = summe + _betrag(spalte[-1]), k + 1
            if k >= 2 and 2 * abs(summe - ziel) * 100 < k:
                return ziel, i
    return None, None


def _summen(zeilen: list[str]) -> list[Decimal]:
    """Je Summenwort der letzte Betrag dahinter in derselben Zeile."""
    return [_betrag(ZAHL.findall(z[m.end():])[-1]) for z in zeilen for m in SUMME.finditer(z)
            if ZAHL.search(z[m.end():])]


# #399: je Fahrkarte „Preis: 100,00 Euro“ in einer Zeile; mehrere Karten auf einem Beleg ohne Gesamtbetrag
PREIS = re.compile(r"\b(?:Fahr|Ticket)?preis\s*:\s*(?:EUR|€)?\s*", re.I)


def _preise(zeilen: list[str]) -> list[Decimal]:
    """#399: Beträge direkt hinter „Preis:“ (je Position einmal), nur wenn sonst kein Gesamtbetrag dasteht."""
    return [_betrag(z) for zeile in zeilen for m in PREIS.finditer(zeile) if (z := _zahl_ab(zeile, m.end()))]


def _zahl_ab(zeile: str, i: int) -> str | None:
    m = ZAHL.match(zeile, i)
    return m[0] if m else None


# #439: offener Betrag aus dem Vormonat; der „zu zahlende Betrag“ enthält ihn, die Rechnung selbst nicht
VORMONAT = re.compile(r"Forderung(?:en)?\s+aus\s+Vormonat|Saldovortrag|Übertrag\s+Vormonat|offene[rn]?\s+Betrag\s+Vormonat", re.I)


def _ohne_vormonat(zeilen: list[str], brutto: Decimal) -> Decimal | None:
    """#439: Ein Rechnungsbetrag r, der mit dem Vormonatsbetrag f genau den Gesamtbetrag ergibt (r + f = brutto), ist das Brutto."""
    offen = [_betrag(ZAHL.findall(z[m.end():])[-1]) for z in zeilen if (m := VORMONAT.search(z)) and ZAHL.search(z[m.end():])]
    for f in offen:
        if f > 0 and (brutto - f) in _summen(zeilen):
            return brutto - f
    return None


def _groesste_summe(zeilen: list[str]) -> Decimal | None:
    """Brutto ist der größte Betrag hinter einem Summenwort (Netto, Steuer, Zwischenstände sind kleiner)."""
    werte = _summen(zeilen)
    return max(werte) if werte else None


# #369: Zusatz zwischen Summenwort und Betrag (oder davor), der die Zeile zu Netto, Steuer, Rabatt oder Posten macht
KEIN_RECHNUNGSBETRAG = re.compile(r"netto|\bnet\b|exkl|excl|ohne|before|pre-tax|Position|Posten|Stück|Artikel|Zwischen"
                                  r"|\bSteuer\b|\d|%", re.I)
# unschädlich trotz Ziffern: „inkl. 19 % MwSt“, Datum („vom 12.03.2026“, „bis 01.02.“)
INKL_SATZ = re.compile(r"\b(?:inkl|incl)\.?\s*\d{1,2}(?:[.,]\d+)?\s?%", re.I)
DATUM_KURZ = re.compile(r"\b\d{1,2}\.\d{1,2}\.(?:\d{2,4})?")


def _rechnungsbetrag(vor: str, zwischen: str) -> bool:
    zwischen = INKL_SATZ.sub(" inkl ", DATUM_KURZ.sub(" ", ZAHL.sub(" ", zwischen)))
    return not (NETTO.search(vor) or RABATT.search(vor + zwischen) or KEIN_RECHNUNGSBETRAG.search(zwischen)
                or (STEUER.search(zwischen) and not re.search(r"\b(?:inkl|incl)", zwischen, re.I)))


def summenbetraege(text: str) -> set[Decimal]:
    """#369: alle Beträge hinter einem Summenwort (ohne Steuersummen, Netto, Rabatt, Posten), z. B. Rechnungsbetrag
    neben dem höheren zu zahlenden Betrag mit offenem Rest; die Recherche prüft die Zahlung gegen jeden davon."""
    werte = set()
    for z in (STEUERSUMME.sub("", z) for z in text.splitlines()):
        for m in SUMME.finditer(z):
            zahlen = list(ZAHL.finditer(z, m.end()))
            if zahlen and _rechnungsbetrag(z[:m.start()], z[m.end():zahlen[-1].start()]):
                werte.add(_betrag(zahlen[-1].group()))
    return werte


def _schraeg_reihenfolge(text: str) -> str | None:
    """#59: Reihenfolge der Schrägstrich-Daten aus den eindeutigen im Text; widersprüchlich: "?" (ignoriert)."""
    arten = {"TM" if int(g[15]) > 12 else "MT" for m in DATUM.finditer(text)
             if (g := m.groups())[15] and (int(g[15]) > 12 or int(g[16]) > 12)}
    return arten.pop() if len(arten) == 1 else "?" if arten else None


def _datum(text: str, reihenfolge: str | None = None) -> str | None:
    for m in DATUM.finditer(text):
        g = m.groups()
        try:
            if g[15]:
                a, b = int(g[15]), int(g[16])
                art = reihenfolge if reihenfolge == "?" else "TM" if a > 12 else "MT" if b > 12 else reihenfolge
                if art and art != "?":
                    tag, monat = (a, b) if art == "TM" else (b, a)
                    return date(int(g[17]), monat, tag).isoformat()
                continue
            if g[0]:
                j = int(g[2]) + (2000 if len(g[2]) == 2 else 0)
                return date(j, int(g[1]), int(g[0])).isoformat()
            if g[3]:
                return date(int(g[3]), int(g[4]), int(g[5])).isoformat()
            if g[12]:
                return date(int(g[12]), int(g[13]), int(g[14])).isoformat()
            tag, monat, jahr = (g[6], g[7], g[8]) if g[6] else (g[10], g[9], g[11])
            nr = MONATE.get(monat[:3].lower())
            if nr and MONATSNAME.fullmatch(monat):
                return date(int(jahr), nr, int(tag)).isoformat()
        except ValueError:
            continue
    return None


# #399: Fahrschein mit Kaufstempel „TTMMJJ HH:MM“ (ohne Trennzeichen); die Daten im Text sind Reisetage
FAHRSCHEIN = re.compile(r"\bFahr(?:schein|karte)", re.I)
STEMPEL = re.compile(r"(?<!\d)(\d{2})(\d{2})(\d{2})[ \t]+\d{1,2}:\d{2}(?!\d)")


def _kaufdatum(text: str, reisetag: str | None) -> str | None:
    """#399: der erste gültige Kaufstempel eines Fahrscheins, nie nach dem ersten Reisetag; sonst None."""
    if not FAHRSCHEIN.search(text):
        return None
    for m in STEMPEL.finditer(text):
        try:
            kauf = date(2000 + int(m[3]), int(m[2]), int(m[1])).isoformat()
        except ValueError:
            continue
        return kauf if reisetag is None or kauf <= reisetag else None
    return None


def _datum_hinter(text: str, wort: re.Pattern, reihenfolge: str | None = None) -> str | None:
    for m in wort.finditer(text):
        d = _datum(text[m.end():].split("\n", 1)[0], reihenfolge)
        if d:
            return d
    for m in wort.finditer(text):  # #58: Beschriftung allein in der Zeile, der Wert steht in der Folgezeile
        zeilen = text[m.end():].split("\n")
        if zeilen[0].strip(" :\t"):
            continue  # weiter Text in der Zeile: Spaltenkopf einer Tabelle, die Folgezeile ist eine Datenzeile
        folge = next((z for z in zeilen[1:] if z.strip()), "")
        d = _datum(folge, reihenfolge)
        if d:
            return d
    return None


def _anschrift(zeilen: list[str], i: int) -> bool:
    return any(PLZ_ORT.search(z) for z in zeilen[max(0, i - 2):i + 3])


SATZWOERTER = {"der", "die", "das", "und", "für", "wir", "sie", "ihr", "ihre", "ist", "sind", "wird", "mit", "von", "bei",
               "the", "and", "for", "we", "you", "your", "is", "are", "this", "that", "with", "thank", "please", "bitte",
               "in", "on", "as", "of", "to"}


def _fliesstext(zeile: str) -> bool:
    """#66: ein Satz (mindestens drei Füllwörter) mit zufälliger Rechtsform ist kein Ausstellername."""
    return sum(w in SATZWOERTER for w in re.findall(r"[a-zäöüß]+", zeile.lower())) >= 3


def _name_bis_rechtsform(zeile: str) -> str:
    """#169: Fußzeilen-Anhang hinter der Rechtsform abschneiden, direkt folgende Rechtsformen bleiben dran."""
    m = RECHTSFORM.search(zeile)
    if not m:
        return zeile.strip()
    ende = m.end()
    while f := RECHTSFORM_FOLGE.match(zeile, ende):
        ende = f.end()
    return zeile[:ende].strip()


# #358: Kopfzeile der Quittungen von Zahlungsdienstleistern; der Name steht zwischen „from“ und der Nummer
QUITTUNG_KOPF = re.compile(r"(?:Your )?(?:Receipt|Invoice) from (.+?)(?:\s+(?:Receipt|Invoice) #\s*\S+)?", re.I)


def _beteiligte(a: Angaben, zeilen: list[str], regeln: Regeln) -> None:
    eigen = [e.lower() for e in regeln.empfaenger]
    # #66: Fließtext ist kein Name; ohne Rechtsform gilt die erste Zeile, es sei denn, sie ist
    # eine Überschrift oder Seitenzahl oder hat keine Buchstaben, dann bleibt das Feld leer
    kandidaten = [i for i, z in enumerate(zeilen) if RECHTSFORM.search(z) and not _fliesstext(z)
                  and not any(e in z.lower() for e in eigen)]
    erste = [i for i, z in enumerate(zeilen) if z.strip()][:1]
    kandidaten = kandidaten or [i for i in erste if re.search(r"[^\W\d_]", zeilen[i]) and not UEBERSCHRIFT.match(zeilen[i].strip())
                                and not KEIN_NAME.search(zeilen[i].strip()) and not _fliesstext(zeilen[i])]
    if kandidaten:
        a.aussteller = _name_bis_rechtsform(zeilen[kandidaten[0]])[:120]
        if kopf := QUITTUNG_KOPF.fullmatch(a.aussteller):
            a.aussteller = kopf[1]
        a.aussteller_anschrift = _anschrift(zeilen, kandidaten[0])
    for i, z in enumerate(zeilen):
        name = next((e for e in regeln.empfaenger if e.lower() in z.lower()), None)
        if name and not KENNUNG.fullmatch(erkennung.normiert(name)):
            a.empfaenger, a.empfaenger_anschrift = name, _anschrift(zeilen, i)
            break
    eigene = {erkennung.normiert(e) for e in regeln.empfaenger}
    text = "\n".join(zeilen)
    for m in KENN_WORT.finditer(text):
        k = KENNUNG.search(text[m.end():m.end() + 40])
        if k and erkennung.normiert(k[0]) not in eigene:
            a.aussteller_steuernr = k[0]
            break


STEUER_WORT = re.compile(r"VAT|MwSt|Umsatzsteuer|\bUSt\b|TVA|BTW|\bIVA\b|\btax|Steuer", re.I)
OHNE_STEUER = re.compile(r"excl|ohne|exkl|before|pre-tax|incl|inkl|netto|\bnet\b|\bnone\b|0[.,]00\s?%", re.I)
PROZENT = re.compile(r"(\d{1,2}(?:[.,]\d+)?)\s?%")


def _ausland_ohne_steuer(a: Angaben, zeilen: list[str]) -> bool:
    """#62: kein Hinweistext, keine Steuer (auch kein 0-%-Satz) und der Aussteller sitzt erkennbar im Ausland: USt-IdNr.
    nicht „DE“ (eine deutsche kann die des Kunden sein), oder Rechtsform bzw. Land im Kopf. Nur eine Vermutung."""
    if a.hinweis or a.brutto is None or a.steuer or a.steuersaetze:
        return False
    if any(STEUER_WORT.search(z) and not OHNE_STEUER.search(z) and (any(Decimal(p.replace(",", ".")) for p in PROZENT.findall(z))
                                                                   or any(_betrag(x) for x in ZAHL.findall(z))) for z in zeilen):
        return False
    nummer = a.aussteller_steuernr or ""
    if nummer.startswith("EU"):  # One-Stop-Shop: der Aussteller weist die Steuer des Kundenlandes selbst aus
        return False
    return bool(nummer and not nummer.startswith("DE") and not nummer[0].isdigit()
                or AUSLAND_FORM.search(a.aussteller or "") or AUSLAND_LAND.search("\n".join(zeilen[:12])))


def _betraege(a: Angaben, zeilen: list[str]) -> int | None:
    ohne_steuersumme = [STEUERSUMME.sub("", z) for z in zeilen]
    a.brutto, i_brutto = _hinter(ohne_steuersumme, SUMME, letzte=True, letzter_betrag=True, ohne_null=True)
    if a.brutto is None:  # #55: ein offener Rest 0,00 gilt nur, wenn kein anderer Summenbetrag dasteht
        a.brutto, i_brutto = _hinter(ohne_steuersumme, SUMME, letzte=True, letzter_betrag=True)
    groesster = _groesste_summe(ohne_steuersumme)
    if groesster is not None and (a.brutto is None or groesster > a.brutto):
        a.brutto = groesster
    if a.brutto is not None and (ohne := _ohne_vormonat(ohne_steuersumme, a.brutto)) is not None:
        a.brutto = ohne
    if a.brutto is None:
        a.brutto, i_brutto = _aus_spalte(zeilen, SUMME_KOPF)
    if a.brutto is None:
        a.brutto, i_brutto = _summe_ohne_wort(zeilen)
    if a.brutto is None and (preise := _preise(zeilen)):
        a.positionen, a.brutto = preise, sum(preise)
    a.netto, _ = _hinter(zeilen, NETTO)
    a.steuer, _ = _hinter(zeilen, STEUER, letzter_betrag=True)
    if a.brutto is not None and a.netto is not None and a.netto + (a.steuer or 0) != a.brutto:
        a.netto = a.steuer = None
    if a.brutto is not None and a.steuer is not None and abs(a.steuer) >= abs(a.brutto):  # #399: „inkl. USt.: <Preis>“
        a.steuer = None
    zeile = zeilen[i_brutto] if i_brutto is not None else "\n".join(zeilen)
    if i_brutto is not None and i_brutto + 1 < len(zeilen) and not _betrag_in_zeile(zeilen[i_brutto]):
        zeile += "\n" + zeilen[i_brutto + 1]  # #63: Beschriftung und Betrag in zwei Zeilen, die Währung steht beim Betrag
    a.waehrung = next((w for muster, w in WAEHRUNGEN if muster.search(zeile)), "EUR")
    for z in zeilen:
        if STEUER.search(z):
            for s in SATZ.findall(z):
                wert = Decimal(s.replace(",", ".")).normalize()
                if wert not in a.steuersaetze:
                    a.steuersaetze.append(wert)
    if not a.steuersaetze:  # Satz steht in der Tabellenzeile, nicht neben dem Schlüsselwort
        for z in zeilen:
            if not RABATT.search(z):
                for m in SATZ_BEKANNT.finditer(z):
                    wert = Decimal(m[1].replace(",", ".")).normalize()
                    if wert not in a.steuersaetze:
                        a.steuersaetze.append(wert)
    if not a.steuersaetze:
        a.steuersaetze = _satz_aus_spalte(a, zeilen)
    a.teile = _teile_aus_text(a, zeilen)
    return i_brutto


ZAHL_KURZ = re.compile(r"\d{1,2}(?:[.,]\d{1,2})?")


def _satz_aus_spalte(a: Angaben, zeilen: list[str]) -> list[Decimal]:
    """#61: Steht „%“ nur im Spaltenkopf („Steuern (%)“) und die Zeile darunter nur die Zahl, gilt die Zahl dieser Spalte
    als Satz, wenn die Zeile genau so viele Werte hat wie der Kopf Spalten (eine Menge daneben zählt nicht) und der Satz
    zu den Beträgen passt: Netto und Steuer, sonst Steuer und Brutto. Fehlen beide, nur 19, 7 oder 0.
    Passen die Spaltenzahlen nicht (Einheiten, Beschreibungen), gilt eine Zahl der Zeile nur, wenn zwei Beträge des Belegs sie belegen."""
    steuer = a.steuer if a.steuer is not None and (a.brutto is None or a.steuer < a.brutto) else None  # Kopf-Treffer
    for z, unten in zip(zeilen, zeilen[1:]):
        spalten: list[str] = []
        for t in z.split():
            if re.fullmatch(r"\(?%\)?", t) and spalten:
                spalten[-1] += " " + t
            else:
                spalten.append(t)
        nr = [j for j, s in enumerate(spalten) if STEUER.search(s) and "%" in s]
        if len(nr) != 1:
            continue
        werte = unten.split()
        if len(werte) == len(spalten) and ZAHL_KURZ.fullmatch(werte[nr[0]]):
            satz = Decimal(werte[nr[0]].replace(",", ".")).normalize()
            if a.netto is not None and steuer is not None:
                passt = _cent(a.netto * satz / 100) == steuer
            elif steuer is not None and a.brutto is not None:
                passt = _cent(a.brutto * satz / (100 + satz)) == steuer
            else:
                passt = satz in (0, 7, 19)
            if passt:
                return [satz]
            continue
        betraege = {_betrag(x) for x in ZAHL.findall("\n".join(zeilen))} | {w for w in (a.netto, steuer, a.brutto) if w is not None}
        for m in re.finditer(r"(?<![\d.,/])(\d{1,2}(?:[.,]\d{1,2})?)(?![\d.,/]|\s+[A-Za-z])", unten):
            satz = Decimal(m[1].replace(",", ".")).normalize()
            if satz >= 1 and any(_cent(x * satz / 100) == s or _cent(x * satz / (100 + satz)) == s
                                 for x in betraege for s in betraege if s < x):
                return [satz]
    return []


def _cent(wert: Decimal) -> Decimal:
    return wert.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _paare(zeilen: list[str], satz: Decimal) -> list[tuple]:
    """#98: Betragspaare (Netto, Steuer) hinter „<Satz> %“: x · Satz / 100 = s (x netto) oder x · Satz / (100 + Satz) = s
    (x ist der Bruttoteil), jeweils genau auf den Cent."""
    paare = []
    for z in zeilen:
        for m in SATZ.finditer(z):
            if Decimal(m[1].replace(",", ".")) != satz:
                continue
            betraege = [_betrag(x) for x in ZAHL.findall(z[m.end():])]
            for x, s in zip(betraege, betraege[1:]):
                if _cent(x * satz / 100) == s:
                    paare.append((satz, x, s))
                elif _cent(x * satz / (100 + satz)) == s:
                    paare.append((satz, x - s, s))
    return paare


def _teile_aus_text(a: Angaben, zeilen: list[str]) -> list[Teil]:
    if len(a.steuersaetze) < 2:
        return []
    teile = []
    for satz in a.steuersaetze:
        paare = _paare(zeilen, satz)
        if len(paare) != 1:
            return []
        teile += paare
    return _passende_teile(teile, a.brutto)


def _wert_unter(zeilen: list[str], i: int) -> str:
    """#57: Wert zur Beschriftung in Zeile i aus der Zeile darunter. Folgen weitere Beschriftungen ohne Wert, stehen die
    Werte in derselben Reihenfolge unter dem Block; nur bei genau so vielen Wertzeilen, sonst lieber leer als falsch."""
    ist = lambda z: bool(BESCHRIFTUNG.fullmatch(z.strip()))
    titel = re.compile(r"(?:Rechnung|Invoice|Facture|Gutschrift|Beleg|Quittung|Receipt)", re.I)
    mit_doppelpunkt = ist(zeilen[i])  # #144: Block in der Schreibweise von Zeile i (mit oder ohne Doppelpunkt), Titelzeilen gehören nicht dazu
    ist_block = lambda z: not titel.fullmatch(z.strip()) and (ist(z) if mit_doppelpunkt else (
        not re.search(r"\d", z) and not ist(z) and bool(re.fullmatch(r"[A-Za-zÄÖÜäöüß .#°/-]{3,60}", z.strip()))))
    a = b = i  # Beschriftungsblock um Zeile i; die Werte folgen in derselben Reihenfolge, Zeile i steht nicht unbedingt vorn
    while a > 0 and ist_block(zeilen[a - 1]):
        a -= 1
    while b + 1 < len(zeilen) and ist_block(zeilen[b + 1]):
        b += 1
    if a < i and ist_block(zeilen[i]):
        blockwerte = zeilen[b + 1:b + 1 + (b - a + 1)]
        if len(blockwerte) == b - a + 1 and not any(ist_block(z) for z in blockwerte):
            return blockwerte[i - a]
    k = 1
    while i + k < len(zeilen) and ist(zeilen[i + k]):
        k += 1
    werte = zeilen[i + k:i + 2 * k]
    return werte[0] if len(werte) == k and not any(ist(z) for z in werte) else ""


def _nummer_aus_kopf(davor: list[str], rest: str, unten: str):
    """#60: Tabellenkopf mit der Beschriftung vorn, mittendrin oder am Ende, die Zeile darunter hat die Werte. Spaltennamen
    dürfen aus mehreren Wörtern bestehen. Vorn gilt der erste Wert, am Ende der letzte (die Zeile hat nie mehr Teile als der
    Kopf Wörter); mittendrin nur bei gleich vielen Teilen. Sonst lieber leer als falsch."""
    teile, nachher = unten.split(), rest.split()
    n = len(davor) + 1 + len(nachher)
    if not davor and not nachher:
        return None
    if any(re.search(r"\d", w) for w in davor + nachher) or not 2 <= len(teile) <= n:
        return None
    if not davor:
        i = 0
    elif not nachher:
        i = -1 if len(teile) < n else len(davor)
    else:
        i = len(davor) if len(teile) == n else None
    return NUMMER_WERT.fullmatch(teile[i]) if i is not None else None


def _wert_ueber(zeilen: list[str], i: int) -> str:
    """#136: Beschriftungen ohne Ziffer stehen als Block, die Werte in derselben Reihenfolge direkt darüber. Nur bei genau so
    vielen Wertzeilen (je mit Ziffer) wie Beschriftungen, sonst lieber leer als falsch."""
    ist = lambda z: not re.search(r"\d", z) and bool(re.fullmatch(r"[A-Za-zÄÖÜäöüß .#°/-]{3,60}", z.strip()))
    if not ist(zeilen[i]):
        return ""
    a = i
    while a > 0 and ist(zeilen[a - 1]):
        a -= 1
    b = i
    while b + 1 < len(zeilen) and ist(zeilen[b + 1]):
        b += 1
    darunter = b + 1 < len(zeilen) and bool(re.search(r"\d", zeilen[b + 1]))
    for ende in range(b, (i if darunter else b) - 1, -1):  # letzte Beschriftungen können ihren Wert darunter haben („PAYMENT“)
        k = ende - a + 1
        werte = zeilen[a - k:a] if k >= 2 and a >= k else []
        if len(werte) == k and all(re.search(r"\d", z) and not ist(z) for z in werte):
            return werte[i - a]
    return ""


def _nummer(text: str) -> str | None:
    return _nummer_mit(text, NUMMER) or _nummer_mit(text, NUMMER_BUCHUNG)


def _nummer_mit(text: str, schluessel: re.Pattern) -> str | None:
    """Rechnungsnummer hinter dem Schlüsselwort (gleiche oder nächste Zeile), „Invoice number“ und
    „Rechnungsnummer“ zuerst. Steht das Wort am Ende eines Tabellenkopfs, gilt die Spalte darunter (#111)."""
    zeilen = [z for z in re.sub(r"(?<=[A-Za-z0-9])\x00(?=[A-Za-z0-9])", "-", text).splitlines() if z.strip()]
    treffer = []
    for i, z in enumerate(zeilen):
        unten = zeilen[i + 1] if i + 1 < len(zeilen) else ""
        for m in schluessel.finditer(z):
            davor, rest = z[:m.start()].split(), z[m.end():].strip()
            wert = None
            if rest or not davor:
                wert = NUMMER_WERT.match(rest or _wert_unter(zeilen, i).strip())
            if wert is None:
                wert = _nummer_aus_kopf(davor, rest, unten)
            if not wert and not rest:
                wert = NUMMER_WERT.match(_wert_ueber(zeilen, i).strip())
            if wert and re.search(r"\d", wert[0]):
                treffer.append((not NUMMER_VORRANG.match(z, m.start()), wert[0].strip()))
    return min(treffer, key=lambda t: t[0])[1] if treffer else None


# #4: „Gutschrift“ gilt überall im Text; Erstattung, Refund und Storno nur im Kopf (Fußzeilen und Bedingungen nennen sie auch).
GUTSCHRIFT_WORT = re.compile(r"\bGutschrift\b|\bCredit (?:note|memo)\b", re.I)
GUTSCHRIFT_KOPF = re.compile(r"\b(?:Rück)?erstattung\b|\brefund\b|\bstorno\w*", re.I)
KEIN_STORNO = re.compile(r"\bkein(?:e|en)?\s+(?:Umtausch\s*/\s*)?Storno\w*", re.I)  # #399: Tarifbedingung
KOPF_LAENGE = 600


def _aus_text(text: str, regeln: Regeln) -> Angaben:
    zeilen = text.splitlines()
    gutschrift = GUTSCHRIFT_WORT.search(text) or GUTSCHRIFT_KOPF.search(KEIN_STORNO.sub("", text[:KOPF_LAENGE]))
    a = Angaben(quelle="text", art="gutschrift" if gutschrift else "rechnung")
    i_brutto = _betraege(a, zeilen)
    folge = _schraeg_reihenfolge(text) or ("MT" if re.search(r"\$|USD", text) else "TM")  # #169: Euro Tag/Monat
    a.datum = _datum_hinter(text, DATUM_WORT, folge) or _kaufdatum(text, _datum(text, folge)) or _datum(text, folge)
    a.leistungsdatum = _datum_hinter(text, LEISTUNG_WORT, folge)
    a.rechnungsnummer = _nummer(text)
    a.hinweis = "13b" if HINWEIS_13B.search(text) else "steuerfrei" if HINWEIS_FREI.search(text) else None
    _beteiligte(a, zeilen, regeln)
    if _ausland_ohne_steuer(a, zeilen):
        a.hinweis, a.hinweis_vermutet = "13b", True
    vor_summe = zeilen[:i_brutto] if i_brutto is not None else zeilen
    a.leistung = any(ZAHL.search(z) and re.search(r"[A-Za-zÄÖÜäöü]{3}", z)
                     and not (SUMME.search(z) or NETTO.search(z) or STEUER.search(z)) for z in vor_summe)
    return a
