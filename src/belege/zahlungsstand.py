"""#511 (ADR-0055): alle Kontobewegungen mit ihrem Stand, für die Suche der Claude-Anbindung. Nur lesend.

Der Stand wird nicht neu abgeleitet: Jede Frage beantwortet die Funktion, die auch die Web-App und die Übergabe nehmen (offen:
`zuordnung.lies_offene_zahlungen`, kein Beleg nötig: `lies_ohne_beleg`, DATEV und geltende Zuordnungen: `lies_alle_zahlungen`,
Beleg ohne Buchung: `ohne_buchung.lies` über dienst.py). Hier steht nur die Reihenfolge.
"""
from __future__ import annotations

from pathlib import Path

from . import zuordnung

OFFEN, NEU, VOR_START = "offen", "neu", "vor_start"  # ohne Beleg: in BuHa offen; jünger als 7 Tage; vor `[zuordnung] ab`
BELEG, EIGENBELEG, OHNE_BUCHUNG = "beleg", "eigenbeleg", "ohne_buchung"
DATEV, KEIN_BELEG, UNKLAR = "datev", "kein_beleg", "unklar"
IN_BUHA_OFFEN = (OFFEN, OHNE_BUCHUNG)  # die Liste „Zahlungen“ der Web-App
_IMMER = ("0000-00-00", "9999-12-31")


def lies(pfad: Path, ab: str | None, bis: str, ohne_buchung: dict[str, tuple[str, str]]) -> list[dict]:
    """Zahlungen (ausgeführt, EUR, Betrag ≠ 0), neueste zuerst: finom_id, datum, betrag, gegenpartei, zweck, belege
    [Prüfsummen], stand und grund. `ab` bis `bis`: Zeitraum, in dem BuHa fehlende Belege als offen zeigt; `ohne_buchung`:
    Zahlung → (Prüfsumme, Grund) des Belegs, der nicht gebucht wird; wie in der Web-App steht dann nur er da."""
    offen = {z["finom_id"] for z in zuordnung.lies_offene_zahlungen(pfad, *_IMMER)}
    gruende = {z["finom_id"]: z["grund"] for z in zuordnung.lies_ohne_beleg(pfad, *_IMMER)}

    def stand(z: dict) -> tuple[str, str]:
        f = z["finom_id"]
        if z["datev"]:
            return DATEV, ""
        if z["belege"]:
            if f in ohne_buchung:
                return OHNE_BUCHUNG, ohne_buchung[f][1]
            return EIGENBELEG if z["eigenbeleg"] else BELEG, ""
        if f in gruende:
            return KEIN_BELEG, gruende[f]
        if f not in offen:  # ein Lauf oder die Web-App hat zwischen den Abfragen geschrieben
            return UNKLAR, ""
        return VOR_START if not ab or z["datum"] < ab else NEU if z["datum"] > bis else OFFEN, ""

    liste = [{**z, **dict(zip(("stand", "grund"), stand(z)))} for z in zuordnung.lies_alle_zahlungen(pfad)]
    return [{**z, "belege": [ohne_buchung[z["finom_id"]][0]]} if z["stand"] == OHNE_BUCHUNG else z for z in liste]
