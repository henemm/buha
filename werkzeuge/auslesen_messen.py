"""Misst die Ausleseregeln (#20) gegen ein DATEV-Kontoblatt und ein Beleg-ZIP; gibt nur Zahlen aus.

Aufruf: .venv/bin/python werkzeuge/auslesen_messen.py KONTOBLATT.csv BELEGE.zip [--details] [--config PFAD]
--details listet Abweichungen mit Dateinamen und Werten, nur fürs Terminal (nie ins Repo oder Issue).
"""
import argparse
import csv
import io
import re
import sys
import zipfile
from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal
from pathlib import Path

from belege import config, formate, pflichtangaben
from belege.auslesen import lies
from belege.erkennung import Regeln, normiert, pdf_text

KOPF = ["Konto", "Beschriftung Konto", "Datum", "BU", "Gegenkonto", "Beschriftung Gegenkonto", "Buchungstext",
        "Belegfeld 1", "Umsatz Soll", "Umsatz Haben"]
ANGABEN = ("brutto", "datum", "rechnungsnummer", "aussteller", "umsatzsteuer")
SCHLUESSEL = {"401": "19", "9": "19", "3": "19", "402": "7", "511": "13b", "506": "13b", "19": "13b", "": "ohne"}


def _betrag(s: str) -> Decimal | None:
    s = s.strip().replace(".", "").replace(",", ".")
    return abs(Decimal(s)) if s else None


def buchungen(pfad: Path) -> list[dict]:
    zeilen = list(csv.reader(io.StringIO(pfad.read_text(encoding="utf-8-sig")), delimiter=";"))
    start = next(i for i, z in enumerate(zeilen) if z[:len(KOPF)] == KOPF) + 1
    ergebnis = []
    for z in zeilen[start:]:
        b = dict(zip(KOPF, z + [""] * len(KOPF)))
        konto, gegen = int(b["Konto"] or 0), int(b["Gegenkonto"] or 0)
        if not (70000 <= konto <= 79999 or 10000 <= konto <= 19999) or not b["Belegfeld 1"].strip():
            continue
        if 1800 <= gegen <= 1899:  # Zahlung über die Bank, keine Rechnung
            continue
        d, m, j = b["Datum"].split(".")
        ergebnis.append({"nummer": normiert(b["Belegfeld 1"]), "name": b["Beschriftung Konto"], "bu": b["BU"].strip(),
                         "datum": f"{j}-{m}-{d}", "brutto": _betrag(b["Umsatz Soll"]) or _betrag(b["Umsatz Haben"])})
    return ergebnis


def _wort_passt(name: str, aussteller: str | None) -> bool:
    return bool(aussteller) and any(w.lower() in aussteller.lower() for w in re.findall(r"[^\W\d_]{4,}", name))


def _suchtext(daten: bytes, dateiname: str) -> str:
    """Normierter Text des Belegs samt eingebettetem XML und Dateiname, unabhängig vom Ausleseergebnis."""
    teile = [Path(dateiname).name]
    try:
        if formate.mime_typ(daten, dateiname) == "application/pdf":
            teile += [pdf_text(daten)] + [x.decode("utf-8", "ignore") for _, x in formate._eingebettete_xml(daten)]
        else:
            teile.append(daten.decode("utf-8", "ignore"))
    except Exception:  # kaputte Dateien: nur der Dateiname
        pass
    return normiert(" ".join(teile))


def _ueber_nummer(belege: list, liste: list[dict]) -> list[dict | None]:
    """Belegfeld 1 (normiert, mindestens 5 Zeichen) im Belegtext; längste Nummer zuerst, jede Buchung einmal."""
    kandidaten = sorted(((-len(b["nummer"]), i, j) for i, (_, _, text) in enumerate(belege)
                         for j, b in enumerate(liste) if len(b["nummer"]) >= 5 and b["nummer"] in text))
    paare, vergeben = [None] * len(belege), set()
    for _, i, j in kandidaten:
        if paare[i] is None and j not in vergeben:
            paare[i] = liste[j]
            vergeben.add(j)
    return paare


def _abstand(a, b: dict) -> int:
    return abs((date.fromisoformat(a.datum) - date.fromisoformat(b["datum"])).days)


def zuordnen(belege: list, liste: list[dict]) -> list[dict | None]:
    """Erst alle über die Nummer aus Belegfeld 1 im Belegtext; dann Ersatz über Betrag, Namenswort und höchstens 31 Tage Abstand,
    nur auf noch freie Buchungen, jede höchstens einmal; die Paare mit dem kleinsten Abstand zuerst."""
    paare = _ueber_nummer(belege, liste)
    frei = [j for j, b in enumerate(liste) if not any(b is p for p in paare)]
    kandidaten = sorted((_abstand(a, liste[j]), i, j) for i, (_, a, _) in enumerate(belege) for j in frei
                        if paare[i] is None and a.brutto is not None and a.datum
                        and liste[j]["brutto"] == abs(a.brutto) and _wort_passt(liste[j]["name"], a.aussteller)
                        and _abstand(a, liste[j]) <= 31)
    vergeben = set()
    for _, i, j in kandidaten:
        if paare[i] is None and j not in vergeben:
            paare[i] = liste[j]
            vergeben.add(j)
    return paare


def vergleiche(a, b: dict) -> dict:
    """Je Angabe 'richtig', 'falsch' oder 'leer' (None: nicht vergleichbar, auch der Betrag in Fremdwährung)."""
    def urteil(wert, gleich):
        return "leer" if wert is None else "richtig" if gleich else "falsch"

    saetze = {str(s) for s in a.steuersaetze}
    soll = SCHLUESSEL.get(b["bu"])
    if soll == "ohne":
        steuer = "richtig" if saetze <= {"0"} else "falsch"
    elif soll == "13b":
        steuer = urteil(a.hinweis or (saetze or None), a.hinweis == "13b" or "0" in saetze)
    else:
        steuer = None if soll is None else urteil(saetze or None, soll in saetze)
    nr = normiert(a.rechnungsnummer or "")
    # Fremdwährung: die Buchung steht in Euro, der Betrag ist nicht vergleichbar (kein Urteil, #86)
    brutto = None if (a.waehrung or "EUR") != "EUR" else urteil(a.brutto, a.brutto is not None and abs(a.brutto) == b["brutto"])
    return {"brutto": brutto,
            "datum": urteil(a.datum, a.datum == b["datum"]),
            "rechnungsnummer": urteil(a.rechnungsnummer, bool(nr) and nr.startswith(b["nummer"])),
            "aussteller": urteil(a.aussteller, _wort_passt(b["name"], a.aussteller)),
            "umsatzsteuer": steuer}


def _belege(archiv: Path, regeln: Regeln) -> list:
    with zipfile.ZipFile(archiv) as z:
        namen = [i.filename for i in z.infolist() if not (i.is_dir() or Path(i.filename).name.startswith(".")
                                                         or i.filename.startswith("__MACOSX"))]
        return [(n, lies(z.read(n), Path(n).name, regeln), _suchtext(z.read(n), n)) for n in namen]


def messe(blatt: Path, archiv: Path, regeln: Regeln, details: bool):
    belege = _belege(archiv, regeln)
    gesamt, zugeordnet, luecken = Counter(), Counter(), Counter()
    zaehler = defaultdict(Counter)
    for (name, a, _), b in zip(belege, zuordnen(belege, buchungen(blatt))):
        gesamt[a.quelle] += 1
        if b is None:
            continue
        zugeordnet[a.quelle] += 1
        luecken[a.quelle] += bool(pflichtangaben.pruefe(a).fehlt)
        for angabe, u in vergleiche(a, b).items():
            if u:
                zaehler[(a.quelle, angabe)][u] += 1
            if details and u in ("falsch", "leer"):
                print(f"  {name}: {angabe} {u} (gelesen {_wert(a, angabe)}, gebucht {_gebucht(b, angabe)})")
    return gesamt, zugeordnet, luecken, zaehler


def _wert(a, angabe: str):
    return (a.hinweis, a.steuersaetze) if angabe == "umsatzsteuer" else getattr(a, angabe)


def _gebucht(b: dict, angabe: str):
    return {"brutto": b["brutto"], "datum": b["datum"], "rechnungsnummer": b["nummer"], "aussteller": b["name"],
            "umsatzsteuer": "BU " + b["bu"]}[angabe]


def ausgabe(gesamt, zugeordnet, luecken, zaehler) -> None:
    for quelle in ("xml", "text", "keine"):
        print(f"Quelle {quelle}: {gesamt[quelle]} Belege, {zugeordnet[quelle]} einer Buchung zugeordnet, "
              f"{luecken[quelle]} mit fehlenden Pflichtangaben")
        for angabe in ANGABEN:
            c = zaehler[(quelle, angabe)]
            n = sum(c.values())
            quote = f"{100 * c['richtig'] / n:.1f}".replace(".", ",") + " %" if n else "–"
            print(f"  {angabe:<16} richtig {c['richtig']}, falsch {c['falsch']}, leer {c['leer']}, Quote {quote}")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("kontoblatt", type=Path)
    p.add_argument("belege", type=Path)
    p.add_argument("--details", action="store_true", help="Abweichungen mit Dateinamen und Werten (nur Terminal)")
    p.add_argument("--config", type=Path, default=Path("config.toml"), help="für die eigenen Namen (Regeln)")
    args = p.parse_args(argv)
    regeln = config.lade(args.config).regeln if args.config.is_file() else Regeln()
    ausgabe(*messe(args.kontoblatt, args.belege, regeln, args.details))
    return 0


if __name__ == "__main__":
    sys.exit(main())
