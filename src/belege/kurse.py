"""EZB-Referenzkurse (#140, ADR-0021): Fremdwährungsbelege zum Kurs des Belegtags in Euro.

Quelle ist die öffentliche EZB-Datei `eurofxref-hist.csv` (neueste Zeile zuerst, „N/A“ = kein Kurs), abgelegt als
`daten/ezb-kurse.csv`. Es gilt der Kurs des letzten Tages in der Datei, der nicht nach dem Belegtag liegt.
"""
from __future__ import annotations

import csv
import http.client
import io
import os
import time
import urllib.request
import zipfile
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path

DATEI = "ezb-kurse.csv"
QUELLE = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist.zip"
FRISCH = 3600  # Sekunden: eine jüngere Datei wird nicht erneut geladen
FEHLER = (OSError, ValueError, KeyError, zipfile.BadZipFile, http.client.HTTPException)  # Netz, Inhalt: dann kein (neuer) Kurs, kein Abbruch


class Kurse:
    def __init__(self, tage: list[tuple[date, dict[str, Decimal]]]):
        self.tage = sorted(tage, key=lambda t: t[0], reverse=True)

    @classmethod
    def aus_text(cls, text: str) -> Kurse:
        tage = []
        for zeile in csv.DictReader(io.StringIO(text)):
            try:
                tag = date.fromisoformat((zeile.pop("Date", "") or "").strip())
            except ValueError:
                continue
            tage.append((tag, {w.strip(): k for w, v in zeile.items() if w and (k := _kurs(v))}))
        return cls(tage)

    @property
    def bis(self) -> date | None:
        return self.tage[0][0] if self.tage else None

    def kurs(self, waehrung: str, datum: date) -> Decimal | None:
        return next((w[waehrung] for tag, w in self.tage if tag <= datum and waehrung in w), None)


def _kurs(wert) -> Decimal | None:
    try:
        k = Decimal(wert.strip()) if isinstance(wert, str) else None
    except InvalidOperation:  # „N/A“
        return None
    return k if k and k.is_finite() and k > 0 else None


def in_euro(cent: int, kurs: Decimal) -> int:
    """Fremdwährungsbetrag in Cent / Kurs, kaufmännisch auf ganze Cent."""
    return int((Decimal(cent) / kurs).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def belegtag(a) -> date | None:
    try:
        return date.fromisoformat(a.datum or "")
    except ValueError:
        return None


def euro_betrag(tabelle: Kurse, a) -> int | None:
    """EZB-Betrag in Cent für die Angaben eines Belegs (Brutto, Währung, Datum); None ohne Kurs oder Angabe."""
    tag = belegtag(a)
    kurs = tabelle.kurs(a.waehrung, tag) if tag and a.brutto is not None else None
    return in_euro(int(abs(a.brutto) * 100), kurs) if kurs else None


def herunterladen() -> bytes:
    """Die EZB-Datei aus dem Netz (ZIP mit eurofxref-hist.csv)."""
    with urllib.request.urlopen(QUELLE, timeout=15) as antwort:
        daten = antwort.read()
    with zipfile.ZipFile(io.BytesIO(daten)) as zf:
        return zf.read("eurofxref-hist.csv")


def lies(pfad: Path) -> Kurse:
    """Nur lesend; ohne Datei: keine Kurse."""
    return Kurse.aus_text(Path(pfad).read_text(encoding="utf-8-sig")) if Path(pfad).exists() else Kurse([])


def lade(pfad: Path, tag: date, holen=None) -> Kurse:
    """Kurse aus `pfad`; nachgeladen nur, wenn die Datei fehlt oder `tag` nicht abdeckt und älter als FRISCH ist.
    Scheitert der Download, gilt die vorhandene Datei (oder keine), und es bricht nichts ab."""
    pfad = Path(pfad)
    alt = lies(pfad) if pfad.exists() else None
    if alt is not None and ((alt.bis and alt.bis >= tag) or time.time() - pfad.stat().st_mtime < FRISCH):
        return alt
    try:
        roh = (holen or herunterladen)()
        neu = Kurse.aus_text(roh.decode("utf-8-sig"))
        if not neu.tage:
            raise ValueError("keine Kurse in der geladenen Datei")
        zwischen = pfad.with_name(pfad.name + ".neu")
        zwischen.write_bytes(roh)
        os.replace(zwischen, pfad)
    except FEHLER:
        if alt is not None:
            os.utime(pfad)  # nächster Versuch frühestens nach FRISCH
        return alt or Kurse([])
    return neu


def euro_je_beleg(pfad: Path, angaben: dict) -> dict[str, int | None]:
    """SHA-256 → EZB-Betrag in Cent (oder None) für jeden Beleg in fremder Währung; ohne solche Belege kein Kursabruf."""
    fremd = {s: a for s, a in angaben.items() if (a.waehrung or "EUR") != "EUR"}
    if not fremd:
        return {}
    tabelle = lade(pfad, max((t for a in fremd.values() if (t := belegtag(a))), default=date.today()))
    return {s: euro_betrag(tabelle, a) for s, a in fremd.items()}
