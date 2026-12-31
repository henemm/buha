"""#492 (ADR-0052): Passt ein Beleg, den der Betreiber von Hand zuordnet, nach Datum und Betrag zur Zahlung? Nur Regeln.

Gemeldet wird nur eine klare Abweichung; was der Beleg nicht hergibt, wird nicht gemeldet."""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from .auslesen import Angaben
from .kurse import Kurse, in_euro
from .recherche import KURS_SPIELRAUM
from .zuordnung import KURS

TAGE_ANDERES_JAHR = 60  # Jahreswechsel: eine Rechnung vom Dezember wird oft im Januar oder Februar bezahlt
TAGE = 183
SKONTO = Decimal("0.03")  # so viel darf die Zahlung unter der Rechnung liegen


def _tag(text: str | None) -> date | None:
    try:
        return date.fromisoformat((text or "")[:10])
    except ValueError:
        return None


def _datum_weicht_ab(beleg: date | None, zahltag: date | None) -> bool:
    if beleg is None or zahltag is None:
        return False
    return abs((zahltag - beleg).days) > (TAGE if beleg.year == zahltag.year else TAGE_ANDERES_JAHR)


def _betrag_weicht_ab(a: Angaben, gezahlt: int, zahltag: date | None, kurse: Kurse) -> bool:
    """`gezahlt` in Cent. Euro: gleich, ein Einzelpreis (#399: Teilzahlung) oder bis SKONTO darunter. Fremdwährung: EZB-Kurs
    am Zahltag mit KURS_SPIELRAUM (ADR-0021), ohne Kurs das Band aus `zuordnung.KURS`, sonst nicht prüfbar."""
    if not a.brutto:
        return False
    brutto, waehrung = int(abs(a.brutto) * 100), a.waehrung or "EUR"
    if waehrung == "EUR":
        return not (brutto * (1 - SKONTO) <= gezahlt <= brutto or gezahlt in {int(abs(p) * 100) for p in a.positionen})
    if zahltag and (kurs := kurse.kurs(waehrung, zahltag)):
        return abs((euro := in_euro(brutto, kurs)) - gezahlt) > KURS_SPIELRAUM * euro
    band = KURS.get(waehrung)
    return band is not None and not brutto * band[0] <= gezahlt <= brutto * band[1]


def abweichung(zahlung: dict, a: Angaben, kurse: Kurse) -> dict | None:
    """{"was": "datum" | "betrag" | "beides", "beleg": {datum, betrag, waehrung}, "zahlung": {datum, betrag}}, Beträge in
    Cent; None, wenn nichts klar abweicht."""
    zahltag, belegtag = _tag(zahlung["datum"]), a.datum or a.leistungsdatum
    datum = _datum_weicht_ab(_tag(belegtag), zahltag)
    betrag = _betrag_weicht_ab(a, abs(zahlung["betrag"]), zahltag, kurse)
    if not (datum or betrag):
        return None
    return {"was": "beides" if datum and betrag else "datum" if datum else "betrag",
            "beleg": {"datum": belegtag, "betrag": int(abs(a.brutto) * 100) if a.brutto is not None else None,
                      "waehrung": a.waehrung or "EUR"},
            "zahlung": {"datum": zahlung["datum"], "betrag": zahlung["betrag"]}}
