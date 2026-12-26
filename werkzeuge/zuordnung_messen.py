"""Misst die Zuordnung Zahlung ↔ Beleg (#19) gegen DATEV-Kontoblatt, Finom-CSV und Beleg-ZIP; gibt nur Zahlen aus.

Aufruf: .venv/bin/python werkzeuge/zuordnung_messen.py KONTOBLATT.csv FINOM.csv [FINOM.csv …] BELEGE.zip [--details]
        [--config PFAD]
Wahrheit: Finom-Zeile → Zahlung im Kontoblatt (Personenkonto an Bank 18xx, Betrag gleich, höchstens 3 Tage, eindeutig)
→ Rechnung desselben Kontos mit gleichem Belegfeld 1 → Beleg wie in auslesen_messen. Gemessen werden nur Zahlungen im
gebuchten Zeitraum (früheste bis späteste Bankzahlung im Kontoblatt). falsch: anderer Beleg als die Wahrheit;
ungeprüft: zugeordnet, aber ohne Wahrheit. Eine andere Datei derselben Rechnung (wie `_einzeln`, #103) zählt als
richtig (#168). Genauigkeit = richtig / (richtig + falsch), streng zusätzlich mit ungeprüft.
Sammelzahlung (#140): zur Bankzeile passt keine einzelne Rechnung desselben Kontos mit gleicher Nummer und gleichem Betrag,
aber genau eine Kombination aus 2 bis 6 Rechnungen desselben Kontos (höchstens 90 Tage vor bis zum Zahltag) mit Belegen
im ZIP, paarweise verschiedenen Rechnungsnummern und nur Belegen in EUR; richtig: zugeordnete Menge gleich dieser Menge.
--details listet Abweichungen mit Werten, nur fürs Terminal (nie ins Repo oder Issue).
"""
import argparse
import csv
import io
import sys
from collections import Counter
from datetime import date
from decimal import Decimal
from pathlib import Path

from auslesen_messen import _belege, zuordnen
from belege import config
from belege.erkennung import Regeln, normiert
from belege.kontierung import KOPF, _betrag, lies_kontoblatt
from belege.zuordnung import MAX_SAMMEL, _einzeln, ordne_sammel_zu, ordne_teil_zu, ordne_zu

TAGE = 3
SAMMEL_TAGE = 90


def bankzahlungen(pfad: Path) -> list[dict]:
    """Zahlungszeilen der Personenkonten an die Bank (Gegenkonto 18xx) mit Belegfeld 1."""
    zeilen = list(csv.reader(io.StringIO(pfad.read_text(encoding="utf-8-sig")), delimiter=";"))
    start = next(i for i, z in enumerate(zeilen) if z[:len(KOPF)] == KOPF) + 1
    ergebnis = []
    for z in zeilen[start:]:
        b = dict(zip(KOPF, z + [""] * len(KOPF)))
        konto, gegen = int(b["Konto"] or 0), int(b["Gegenkonto"] or 0)
        if (70000 <= konto <= 79999 or 10000 <= konto <= 19999) and 1800 <= gegen <= 1899 and b["Belegfeld 1"].strip():
            d, m, j = b["Datum"].split(".")
            ergebnis.append({"konto": konto, "nummer": normiert(b["Belegfeld 1"]), "datum": f"{j}-{m}-{d}",
                             "cent": int((_betrag(b["Umsatz Soll"]) or _betrag(b["Umsatz Haben"])) * 100)})
    return ergebnis


def finom_zeilen(pfade: list[Path]) -> list[dict]:
    """Zeilen der Finom-CSV als Transaktionen (Completed, EUR); Betrag mit Punkt als Dezimaltrenner und Vorzeichen.
    Eine Zeile, die schon ein früherer Export enthält, zählt nicht doppelt; gleiche Zeilen in einer Datei sind mehrere Zahlungen."""
    ergebnis, gesehen = [], Counter()
    for pfad in pfade:
        with pfad.open(encoding="utf-8-sig", newline="") as f:
            in_datei = Counter()
            for z in csv.DictReader(f):
                d, m, j = z["Buchungsdatum"].split()[0].split(".")
                zeile = {"datum": f"{j}-{m}-{d}", "status": "Completed", "waehrung": "EUR",
                         "betrag": int(Decimal(z["Betrag"].strip()) * 100), "gegenpartei": z["Auftraggeber/Empfänger"],
                         "zweck": z["Verwendungszweck"]}
                schluessel = tuple(zeile.values())
                in_datei[schluessel] += 1
                if in_datei[schluessel] > gesehen[schluessel]:  # überlappende Exporte: gleiche Zeile einer früheren Datei zählt nicht neu
                    gesehen[schluessel] += 1
                    ergebnis.append({"finom_id": f"F{len(ergebnis) + 1}", **zeile})
    return ergebnis


def _tage(a: str, b: str) -> int:
    return abs((date.fromisoformat(a) - date.fromisoformat(b)).days)


def _eindeutige_bank(zahlungen: list[dict], bank: list[dict]) -> dict:
    """finom_id → die eine Bankzeile mit gleichem Betrag, höchstens TAGE entfernt, die zu keiner anderen Zahlung passt."""
    passt = {t["finom_id"]: [p for p in bank if p["cent"] == abs(t["betrag"]) and _tage(p["datum"], t["datum"]) <= TAGE]
             for t in zahlungen}
    je_bank = Counter(id(p) for liste in passt.values() for p in liste)
    return {fid: liste[0] for fid, liste in passt.items() if len(liste) == 1 and je_bank[id(liste[0])] == 1}


def wahrheit(zahlungen: list[dict], bank: list[dict], rechnungen: list, beleg_zu: dict) -> dict:
    """finom_id → Belegname über die eindeutige Kette; Zahlungen ohne Kette fehlen."""
    ergebnis = {}
    for fid, p in _eindeutige_bank(zahlungen, bank).items():
        treffer = [r for r in rechnungen if r.konto == p["konto"] and r.nummer == p["nummer"]]
        namen = [beleg_zu[id(treffer[0])]] if len(treffer) == 1 and id(treffer[0]) in beleg_zu else []
        if namen:
            ergebnis[fid] = namen[0]
    return ergebnis


def _kombinationen(werte: list[tuple], ziel: int) -> list[tuple]:
    """Bis zu zwei Kombinationen aus 2 bis MAX_SAMMEL Einträgen (Cent, Rechnung), nach Cent aufsteigend, mit Summe ziel."""
    gefunden = []

    def suche(start: int, rest: int, gewaehlt: tuple) -> None:
        if rest == 0:
            if len(gewaehlt) >= 2:
                gefunden.append(gewaehlt)
            return
        for i in range(start, len(werte) if len(gewaehlt) < MAX_SAMMEL else start):
            if len(gefunden) >= 2 or werte[i][0] > rest:
                return
            suche(i + 1, rest - werte[i][0], gewaehlt + (werte[i][1],))

    suche(0, ziel, ())
    return gefunden


def sammel_wahrheit(zahlungen: list[dict], bank: list[dict], rechnungen: list, beleg_zu: dict, waehrung: dict) -> dict:
    """#140: finom_id → Menge der Belegnamen der einen Kombination von Rechnungen, die die Bankzeile begleicht; nur mit
    paarweise verschiedenen Rechnungsnummern und Belegen in EUR (waehrung: Belegname → Währung)."""
    ergebnis = {}
    for fid, p in _eindeutige_bank(zahlungen, bank).items():
        konto = [(int(abs(r.brutto) * 100), r) for r in rechnungen if r.konto == p["konto"] and r.brutto]
        if any(r.nummer == p["nummer"] and c == p["cent"] for c, r in konto):
            continue
        fenster = sorted(((c, r) for c, r in konto if 0 <= (date.fromisoformat(p["datum"])
                          - date.fromisoformat(r.datum)).days <= SAMMEL_TAGE), key=lambda x: x[0])
        kombis = _kombinationen(fenster, p["cent"])
        if (len(kombis) == 1 and all(id(r) in beleg_zu for r in kombis[0])
                and len({r.nummer for r in kombis[0]}) == len(kombis[0])
                and all(waehrung.get(beleg_zu[id(r)]) == "EUR" for r in kombis[0])):
            ergebnis[fid] = {beleg_zu[id(r)] for r in kombis[0]}
    return ergebnis


def _drei_schritte(zahlungen: list[dict], belege: list[tuple]) -> tuple[list[tuple], dict]:
    """Wie belege zuordnen: 1:1, Sammel-, Teilzahlung; (1:1-Paare, finom_id → Menge aller zugeordneten Belege)."""
    vergeben = set()
    eins = ordne_zu(zahlungen, belege, vergeben)
    vergeben |= {x for p in eins for x in p[:2]}
    sammel = ordne_sammel_zu(zahlungen, belege, vergeben)
    vergeben |= {x for p in sammel for x in p[:2]}
    menge = {}
    for f, s, _, _ in eins + sammel + ordne_teil_zu(zahlungen, belege, vergeben, {}):
        menge.setdefault(f, set()).add(s)
    return eins, menge


def gebuchter_zeitraum(zahlungen: list[dict], bank: list[dict]) -> list[dict]:
    """Zahlungen von der frühesten bis zur spätesten Bankzahlung des Kontoblatts."""
    von, bis = min((p["datum"] for p in bank), default=""), max((p["datum"] for p in bank), default="")
    return [t for t in zahlungen if von <= t["datum"] <= bis]


def messe(blatt: Path, finom: list[Path], archiv: Path, regeln: Regeln, details: bool):
    rechnungen = lies_kontoblatt(blatt)
    belege = _belege(archiv, regeln)
    zeilen = [{"nummer": r.nummer, "name": r.name, "datum": r.datum, "brutto": r.brutto, "rechnung": r} for r in rechnungen]
    beleg_zu = {id(z["rechnung"]): name for (name, _, _), z in zip(belege, zuordnen(belege, zeilen)) if z is not None}
    bank = bankzahlungen(blatt)
    alle = finom_zeilen(finom)
    zahlungen = gebuchter_zeitraum(alle, bank)
    soll = wahrheit(zahlungen, bank, rechnungen, beleg_zu)
    eins, menge = _drei_schritte(zahlungen, [(n, a) for n, a, _ in belege])
    ist = {f: s for f, s, _, _ in eins}
    quelle = {n: a.quelle for n, a, _ in belege}
    angaben = {n: a for n, a, _ in belege}
    gleich = lambda x, y: x == y or len(_einzeln([(x, angaben[x]), (y, angaben[y])], set())) == 1  # #168: dieselbe Rechnung
    zaehler = Counter()
    for t in zahlungen:
        fid, s = t["finom_id"], ist.get(t["finom_id"])
        urteil = (None if s is None and fid not in soll else "offen" if s is None else "ungeprüft" if fid not in soll
                  else "richtig" if gleich(soll[fid], s) else "falsch")
        for q in ("gesamt", quelle.get(s or soll.get(fid))):
            zaehler[(q, "wahrheit")] += fid in soll
            if urteil:
                zaehler[(q, urteil)] += 1
        if details and urteil in ("falsch", "offen", "ungeprüft"):
            print(f"  {urteil}: {t['datum']} {t['betrag'] / 100:.2f} {t['gegenpartei']} → {s} (soll {soll.get(fid)})")
    waehrung = {n: a.waehrung for n, a, _ in belege}
    for fid, namen in sammel_wahrheit(zahlungen, bank, rechnungen, beleg_zu, waehrung).items():
        zaehler[("sammel", "wahrheit")] += 1
        zaehler[("sammel", "offen" if fid not in menge else "richtig" if menge[fid] == namen else "falsch")] += 1
    return len(zahlungen), len(alle) - len(zahlungen), zaehler


def _quote(zaehler: int, nenner: int) -> str:
    return f"{100 * zaehler / nenner:.1f}".replace(".", ",") + " %" if nenner else "–"


def ausgabe(anzahl: int, ausserhalb: int, z: Counter) -> None:
    print(f"{anzahl} Zahlungen, {z[('gesamt', 'wahrheit')]} mit Wahrheit, "
          f"{ausserhalb} Zahlungen außerhalb des gebuchten Zeitraums")
    for q, titel in (("gesamt", "Gesamt"), ("xml", "Quelle xml"), ("text", "Quelle text"), ("keine", "Quelle keine")):
        r, f, u = z[(q, "richtig")], z[(q, "falsch")], z[(q, "ungeprüft")]
        print(f"{titel}: richtig {r}, falsch {f}, ungeprüft {u}, offen {z[(q, 'offen')]}, Genauigkeit {_quote(r, r + f)}, "
              f"Genauigkeit streng {_quote(r, r + f + u)}, Abdeckung {_quote(r, z[(q, 'wahrheit')])}")
    print(f"Sammelzahlung: Wahrheit {z[('sammel', 'wahrheit')]}, richtig {z[('sammel', 'richtig')]}, "
          f"falsch {z[('sammel', 'falsch')]}, offen {z[('sammel', 'offen')]}")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("kontoblatt", type=Path)
    p.add_argument("finom", type=Path, nargs="+", help="eine oder mehrere Finom-CSV")
    p.add_argument("belege", type=Path)
    p.add_argument("--details", action="store_true", help="Abweichungen mit Werten (nur Terminal)")
    p.add_argument("--config", type=Path, default=Path("config.toml"), help="für die eigenen Namen (Regeln)")
    args = p.parse_args(argv)
    regeln = config.lade(args.config).regeln if args.config.is_file() else Regeln()
    ausgabe(*messe(args.kontoblatt, args.finom, args.belege, regeln, args.details))
    return 0


if __name__ == "__main__":
    sys.exit(main())
