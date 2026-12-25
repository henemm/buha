"""Misst die Buchungsvorschläge (#21) gegen ein DATEV-Kontoblatt und ein Beleg-ZIP; gibt nur Zahlen aus.

Aufruf: .venv/bin/python werkzeuge/kontierung_messen.py KONTOBLATT.csv BELEGE.zip [--details] [--config PFAD]
Ohne Selbsttreffer: je Beleg wird das Regelwerk aus allen übrigen Buchungen gelernt.
--details listet Abweichungen mit Dateinamen und Werten, nur fürs Terminal (nie ins Repo oder Issue).
"""
import argparse
import sys
from collections import Counter, defaultdict
from pathlib import Path

from auslesen_messen import _belege, zuordnen
from belege import config
from belege.erkennung import Regeln
from belege.kontierung import haeufige_woerter, lerne, lies_kontoblatt, schlage_vor, stufe

STUFEN = ("sicher", "wahrscheinlich", "unsicher")

ANGABEN = ("konto", "gegenkonto", "schluessel")


def _urteile(v, b) -> dict:
    u = {n: "leer" if getattr(v, n) is None else "richtig" if getattr(v, n) == getattr(b, n) else "falsch"
         for n in ANGABEN}
    werte = set(u.values())
    u["vorschlag"] = "richtig" if werte == {"richtig"} else "falsch" if "falsch" in werte else "leer"
    return u


def messe(blatt: Path, archiv: Path, regeln: Regeln, details: bool, firma: str = ""):
    liste = lies_kontoblatt(blatt)
    zeilen = [{"nummer": b.nummer, "name": b.name, "datum": b.datum, "brutto": b.brutto, "buchung": b} for b in liste]
    belege = _belege(archiv, regeln)
    gruppen, zaehler, gruende, vorher = Counter(), defaultdict(Counter), Counter(), Counter()
    haeufig = haeufige_woerter(lerne(liste), [text for _, _, text in belege])  # #96: einmal, mit vollem Regelwerk
    for (name, a, text), z in zip(belege, zuordnen(belege, zeilen)):
        if z is None:
            continue
        b = z["buchung"]
        regelwerk = lerne([x for x in liste if x is not b])
        v = schlage_vor(a, regelwerk, text, regeln.empfaenger, haeufig=haeufig, firma=firma)
        vorher.update(schlage_vor(a, regelwerk, text, firma=firma).gruende)  # #96: ohne ausgeblendete eigene und häufige Wörter
        gruppe = "sicher" if v.sicher else "unsicher"
        gruppen[gruppe] += 1
        gruende.update(v.gruende)
        st = stufe(v, regelwerk)[0]
        gruppen["stufe " + st] += 1
        zaehler[("stufe " + st, "vorschlag")][_urteile(v, b)["vorschlag"]] += 1
        for angabe, u in _urteile(v, b).items():
            zaehler[(gruppe, angabe)][u] += 1
            if details and angabe != "vorschlag" and u != "richtig":
                print(f"  {name} ({gruppe}): {angabe} {u} (vorgeschlagen {getattr(v, angabe)!r}, "
                      f"gebucht {getattr(b, angabe)!r}, {', '.join(v.gruende) or 'ohne Grund'})")
    return gruppen, zaehler, gruende, vorher


def _prozent(teil: int, ganz: int) -> str:
    return f"{100 * teil / ganz:.1f}".replace(".", ",") + " %" if ganz else "–"


def ausgabe(gruppen, zaehler, gruende, vorher) -> None:
    n = gruppen["sicher"] + gruppen["unsicher"]
    print(f"{n} Belege einer Buchung zugeordnet: sicher {gruppen['sicher']} ({_prozent(gruppen['sicher'], n)}), "
          f"unsicher {gruppen['unsicher']} ({_prozent(gruppen['unsicher'], n)})")
    for gruppe in ("sicher", "unsicher"):
        print(f"Gruppe {gruppe}: {gruppen[gruppe]} Belege")
        for angabe in (*ANGABEN, "vorschlag"):
            c = zaehler[(gruppe, angabe)]
            print(f"  {angabe:<11} richtig {c['richtig']}, falsch {c['falsch']}, leer {c['leer']}, "
                  f"Quote {_prozent(c['richtig'], sum(c.values()))}")
    print("Gründe:")
    for grund, zahl in gruende.most_common():
        print(f"  {grund}: {zahl}")
    print("Gründe ohne ausgeblendete eigene und häufige Wörter (vorher):")
    for grund, zahl in vorher.most_common():
        print(f"  {grund}: {zahl}")
    print("Stufen (#96):")
    for st in STUFEN:
        c = zaehler[("stufe " + st, "vorschlag")]
        print(f"  {st:<14} {gruppen['stufe ' + st]} Belege, vorschlag richtig {c['richtig']}, falsch {c['falsch']}, "
              f"leer {c['leer']}, Quote {_prozent(c['richtig'], sum(c.values()))}")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("kontoblatt", type=Path)
    p.add_argument("belege", type=Path)
    p.add_argument("--details", action="store_true", help="Abweichungen mit Dateinamen und Werten (nur Terminal)")
    p.add_argument("--config", type=Path, default=Path("config.toml"), help="für die eigenen Namen (Regeln)")
    args = p.parse_args(argv)
    k = config.lade(args.config) if args.config.is_file() else None
    regeln, firma = (k.regeln, k.datev.firma) if k else (Regeln(), "")
    ausgabe(*messe(args.kontoblatt, args.belege, regeln, args.details, firma))
    return 0


if __name__ == "__main__":
    sys.exit(main())
