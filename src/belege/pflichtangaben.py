"""Prüft die Pflichtangaben einer Rechnung nach § 14 Abs. 4 UStG und § 33 UStDV (#20)."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

from .auslesen import Angaben

KLEINBETRAG = Decimal("250.00")  # § 33 UStDV, einschließlich

AUSSTELLER = "Name und Anschrift des Ausstellers"
DATUM = "Ausstellungsdatum"
LEISTUNG = "Menge und Art der Leistung"
BRUTTO = "Rechnungsbetrag (brutto)"
STEUERSATZ_KLEIN = "Steuersatz oder Hinweis auf Steuerbefreiung"
STEUERKENNUNG = "Steuernummer oder USt-IdNr. des Ausstellers"
EMPFAENGER = "Name und Anschrift des Empfängers"
RECHNUNGSNUMMER = "Rechnungsnummer"
LEISTUNGSDATUM = "Leistungsdatum"
NETTO = "Entgelt (netto)"
STEUER = "Steuersatz und Steuerbetrag oder Hinweis auf Steuerbefreiung bzw. § 13b"


@dataclass
class Pruefung:
    pruefbar: bool
    kleinbetrag: bool = False
    fehlt: list[str] = field(default_factory=list)


def pruefe(a: Angaben) -> Pruefung:
    if a.quelle == "keine":
        return Pruefung(pruefbar=False)
    if a.hinweis == "eigenbeleg":  # #361: keine Rechnung; seine eigenen Angaben setzt `eigenbeleg.dokument` immer vollständig
        return Pruefung(pruefbar=True)
    klein = a.brutto is not None and abs(a.brutto) <= KLEINBETRAG
    satz_oder_hinweis = bool(a.steuersaetze) or a.hinweis is not None
    pflicht = [
        (AUSSTELLER, bool(a.aussteller and a.aussteller_anschrift)),
        (DATUM, bool(a.datum)),
        (LEISTUNG, bool(a.leistung)),
    ]
    if klein:
        pflicht += [(BRUTTO, a.brutto is not None), (STEUERSATZ_KLEIN, satz_oder_hinweis)]
    else:
        pflicht += [
            (STEUERKENNUNG, bool(a.aussteller_steuernr)),
            (EMPFAENGER, bool(a.empfaenger and a.empfaenger_anschrift)),
            (RECHNUNGSNUMMER, bool(a.rechnungsnummer)),
            (LEISTUNGSDATUM, bool(a.leistungsdatum)),
            (NETTO, a.netto is not None),
            (STEUER, a.hinweis is not None or (bool(a.steuersaetze) and a.steuer is not None)),
        ]
    return Pruefung(pruefbar=True, kleinbetrag=klein, fehlt=[name for name, da in pflicht if not da])
