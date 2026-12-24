"""Buchungsstapel im DATEV-Format (EXTF, Versionsnummer 700, Formatversion 13).

Eine Kopfzeile (31 Felder), eine Zeile mit Spaltenköpfen (125 Spalten), dann eine Zeile je
Buchung. Trennzeichen Semikolon, Zeichensatz Windows-1252, Zeilenende CRLF, Dezimalkomma.
Texte stehen in Anführungszeichen; Zahlen und Datumsangaben nicht.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal

from .spalten import BUCHUNGSSTAPEL

SPALTE = {name: i for i, name in enumerate(BUCHUNGSSTAPEL)}
BELEGFELD = re.compile(r"^[a-zA-Z0-9$&%*+\-/]*$")
GUID = re.compile(r"^[0-9A-F]{8}-[0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{12}$")


class ExportFehler(ValueError):
    pass


@dataclass
class Kopf:
    beraternummer: int
    mandantennummer: int
    wj_beginn: date
    datum_von: date
    datum_bis: date
    sachkontenlaenge: int = 4
    bezeichnung: str = "Buchungen"
    exportiert_von: str = ""
    diktatkuerzel: str = ""
    festschreibung: bool = False  # Steuerberater soll noch korrigieren können
    waehrung: str = "EUR"
    herkunft: str = "HE"
    anwendungsinfo: str = "belege"
    erzeugt_am: datetime = field(default_factory=datetime.now)

    def pruefe(self) -> None:
        if not 1001 <= self.beraternummer <= 9999999:
            raise ExportFehler("Beraternummer muss zwischen 1001 und 9999999 liegen")
        if not 1 <= self.mandantennummer <= 99999:
            raise ExportFehler("Mandantennummer muss zwischen 1 und 99999 liegen")
        if not 4 <= self.sachkontenlaenge <= 8:
            raise ExportFehler("Sachkontenlänge muss zwischen 4 und 8 liegen")
        if self.datum_von > self.datum_bis:
            raise ExportFehler("Datum von liegt nach Datum bis")
        wj_ende = date(self.wj_beginn.year + 1, self.wj_beginn.month, self.wj_beginn.day)
        if not (self.wj_beginn <= self.datum_von and self.datum_bis < wj_ende):
            raise ExportFehler(
                "Ein Buchungsstapel darf nur ein Wirtschaftsjahr umfassen "
                f"({self.wj_beginn:%d.%m.%Y} bis {wj_ende:%d.%m.%Y} exklusiv)"
            )


@dataclass
class Buchung:
    umsatz: Decimal  # immer positiv
    soll_haben: str  # S oder H, bezogen auf `konto`
    konto: int
    gegenkonto: int
    belegdatum: date
    bu: str = ""  # Steuer-/Berichtigungsschlüssel
    belegfeld1: str = ""  # Rechnungsnummer
    belegfeld2: str = ""
    buchungstext: str = ""
    beleg_guid: str | None = None  # → Beleglink BEDI "GUID"
    leistungsdatum: date | None = None
    zusatz: list[tuple[str, str]] = field(default_factory=list)  # Zusatzinformation Art/Inhalt


def _text(wert: str) -> str:
    if not wert:
        return ""
    return '"' + wert.replace('"', '""') + '"'


def _betrag(wert: Decimal) -> str:
    return f"{wert:.2f}".replace(".", ",")


def _konto(nummer: int, laenge: int) -> str:
    s = str(nummer)
    if len(s) > laenge + 1:
        raise ExportFehler(
            f"Konto {nummer} ist länger als Sachkontenlänge + 1 ({laenge + 1} Stellen)"
        )
    return s.rjust(laenge, "0") if len(s) <= laenge else s


def bereinige_belegfeld(wert: str) -> str:
    """Belegfeld 1 erlaubt nur a-z, A-Z, 0-9 und $ & % * + - /, höchstens 36 Zeichen."""
    return re.sub(r"[^a-zA-Z0-9$&%*+\-/]", "", wert)[:36]


def beleglink(guid: str) -> str:
    return f'BEDI "{guid}"'


def _zeile_buchung(b: Buchung, kopf: Kopf) -> list[str]:
    if b.umsatz <= 0:
        raise ExportFehler(f"Umsatz muss positiv sein ({b.belegfeld1 or b.buchungstext})")
    if b.umsatz != b.umsatz.quantize(Decimal("0.01")):
        raise ExportFehler(f"Umsatz {b.umsatz} hat mehr als zwei Nachkommastellen")
    if b.soll_haben not in ("S", "H"):
        raise ExportFehler("Soll/Haben-Kennzeichen muss S oder H sein")
    if not kopf.datum_von <= b.belegdatum <= kopf.datum_bis:
        raise ExportFehler(
            f"Belegdatum {b.belegdatum:%d.%m.%Y} liegt außerhalb des Stapelzeitraums"
        )
    if not BELEGFELD.match(b.belegfeld1) or len(b.belegfeld1) > 36:
        raise ExportFehler(f"Belegfeld 1 {b.belegfeld1!r}: nur a-z A-Z 0-9 $&%*+-/, max. 36 Zeichen")
    if len(b.buchungstext) > 60:
        raise ExportFehler(f"Buchungstext länger als 60 Zeichen: {b.buchungstext!r}")
    if b.beleg_guid and not GUID.match(b.beleg_guid):
        raise ExportFehler(f"Ungültige Beleg-GUID {b.beleg_guid!r}")
    if len(b.zusatz) > 20:
        raise ExportFehler("Höchstens 20 Zusatzinformationen je Buchung")

    z = [""] * len(BUCHUNGSSTAPEL)
    z[SPALTE["Umsatz (ohne Soll/Haben-Kz)"]] = _betrag(b.umsatz)
    z[SPALTE["Soll/Haben-Kennzeichen"]] = _text(b.soll_haben)
    z[SPALTE["Konto"]] = _konto(b.konto, kopf.sachkontenlaenge)
    z[SPALTE["Gegenkonto (ohne BU-Schlüssel)"]] = _konto(b.gegenkonto, kopf.sachkontenlaenge)
    z[SPALTE["BU-Schlüssel"]] = _text(b.bu)
    z[SPALTE["Belegdatum"]] = f"{b.belegdatum:%d%m}"
    z[SPALTE["Belegfeld 1"]] = _text(b.belegfeld1)
    z[SPALTE["Belegfeld 2"]] = _text(b.belegfeld2)
    z[SPALTE["Buchungstext"]] = _text(b.buchungstext)
    if b.beleg_guid:
        z[SPALTE["Beleglink"]] = _text(beleglink(b.beleg_guid))
    for i, (art, inhalt) in enumerate(b.zusatz, start=1):
        z[SPALTE[f"Zusatzinformation – Art {i}"]] = _text(art[:20])
        z[SPALTE[f"Zusatzinformation – Inhalt {i}"]] = _text(inhalt[:210])
    if b.leistungsdatum:
        z[SPALTE["Leistungsdatum"]] = f"{b.leistungsdatum:%d%m%Y}"
    return z


def _zeile_kopf(k: Kopf) -> list[str]:
    return [
        _text("EXTF"),
        "700",
        "21",
        _text("Buchungsstapel"),
        "13",
        k.erzeugt_am.strftime("%Y%m%d%H%M%S") + f"{k.erzeugt_am.microsecond // 1000:03d}",
        "",
        _text(k.herkunft[:2]),
        _text(k.exportiert_von[:25]),
        "",
        str(k.beraternummer),
        str(k.mandantennummer),
        f"{k.wj_beginn:%Y%m%d}",
        str(k.sachkontenlaenge),
        f"{k.datum_von:%Y%m%d}",
        f"{k.datum_bis:%Y%m%d}",
        _text(k.bezeichnung[:30]),
        _text(k.diktatkuerzel[:2]),
        "1",  # Buchungstyp: Finanzbuchführung
        "",  # Rechnungslegungszweck
        "1" if k.festschreibung else "0",
        _text(k.waehrung),
        "", "", "", "", "", "", "", "",
        _text(k.anwendungsinfo[:16]),
    ]


# Buchstaben, die Unicode nicht in Grundbuchstabe + Akzent zerlegt
_ERSATZ = {"Ł": "L", "ł": "l", "Đ": "D", "đ": "d", "ı": "i", "Ħ": "H", "ħ": "h"}


def _cp1252(text: str) -> bytes:
    """Kodiert nach Windows-1252; Zeichen ohne Entsprechung (z. B. ő, č) werden auf den
    Grundbuchstaben zurückgeführt, alles andere wird zu '?'."""
    teile = []
    for c in text:
        try:
            teile.append(c.encode("cp1252"))
        except UnicodeEncodeError:
            basis = _ERSATZ.get(c) or "".join(
                z for z in unicodedata.normalize("NFKD", c) if not unicodedata.combining(z)
            )
            teile.append(basis.encode("cp1252", errors="replace") or b"?")
    return b"".join(teile)


def buchungsstapel(kopf: Kopf, buchungen: list[Buchung]) -> bytes:
    kopf.pruefe()
    zeilen = [_zeile_kopf(kopf), [n for n in BUCHUNGSSTAPEL]]
    zeilen += [_zeile_buchung(b, kopf) for b in buchungen]
    text = "".join(";".join(z) + "\r\n" for z in zeilen)
    return _cp1252(text)


def dateiname(kopf: Kopf, zusatz: str = "") -> str:
    return f"EXTF_Buchungsstapel_{kopf.datum_von:%Y%m%d}_{kopf.datum_bis:%Y%m%d}{zusatz}.csv"
