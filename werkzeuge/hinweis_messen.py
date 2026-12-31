"""Misst den Regelweg für Hinweise (#15) an einem DATEV-Kontoblatt; gibt nur Zahlen aus.

Aufruf: .venv/bin/python werkzeuge/hinweis_messen.py KONTOBLATT.csv [--modell]
Je Rechnungszeile gilt ihr Buchungstext als Hinweis (Näherung für eine Eingabe des Betreibers); gedeutet wird nach
`belege.hinweis.deute` gegen die Gegenkonten, Buchungstexte und Schlüssel der übrigen Zeilen (ohne Selbsttreffer).
--modell fragt zusätzlich `claude -p` (nur auf dem Server; ins Ticket kommt nur die Quote).
"""
import argparse
import csv
import io
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

from belege.hinweis import deute
from belege.kontierung import KOPF, vereinheitlicht


def rechnungszeilen(pfad: Path) -> list[tuple[str, int, str, str, str]]:
    """(Datum, Gegenkonto, Bezeichnung, Schlüssel, Buchungstext) je Rechnungszeile wie `lies_kontoblatt`, nach Datum."""
    zeilen = list(csv.reader(io.StringIO(Path(pfad).read_text(encoding="utf-8-sig")), delimiter=";"))
    start = next((i for i, z in enumerate(zeilen) if z[:len(KOPF)] == KOPF), None)
    if start is None:
        raise ValueError("Kontoblatt ohne Kopfzeile")
    ergebnis = []
    for nr, z in enumerate(zeilen[start + 1:], start + 2):
        b = dict(zip(KOPF, z + [""] * len(KOPF)))
        try:
            konto, gegen = int(b["Konto"] or 0), int(b["Gegenkonto"] or 0)
            if not (70000 <= konto <= 79999 or 10000 <= konto <= 19999) or not b["Belegfeld 1"].strip() or \
                    1800 <= gegen <= 1899:
                continue
            d, m, j = b["Datum"].split(".")
        except ValueError:
            raise ValueError(f"Kontoblatt Zeile {nr} unlesbar") from None  # nur die Nummer, nie den Zellwert
        ergebnis.append((f"{j}-{m}-{d}", gegen, b["Beschriftung Gegenkonto"].strip(), vereinheitlicht(b["BU"]),
                         b["Buchungstext"]))
    return sorted(ergebnis, key=lambda x: x[0])


def _modell(text: str, konten: dict[int, str]) -> int | None:
    liste = "\n".join(f"{n} {name}" for n, name in sorted(konten.items()))
    frage = (f"Welches Konto passt zum Hinweis? Antworte nur mit der Kontonummer oder mit 'keins'.\n"
             f"Konten:\n{liste}\nHinweis: {text}")
    antwort = subprocess.run(["claude", "-p", "--settings", '{"outputStyle":"default"}', frage], capture_output=True, text=True, timeout=120).stdout
    treffer = re.search(r"\d+", antwort)
    return int(treffer.group()) if treffer and int(treffer.group()) in konten else None


def messe(zeilen, modell: bool) -> dict[str, Counter]:
    zaehler = {"Regel": Counter(), **({"Modell": Counter()} if modell else {})}
    for i, (_, gegen, _, _, text) in enumerate(zeilen):
        andere = zeilen[:i] + zeilen[i + 1:]
        konten = {g: name for _, g, name, _, _ in andere if name}
        schluessel = {}
        for _, g, _, s, _ in andere:
            schluessel.setdefault(g, []).append(s)
        d = deute(text, konten, [(t, g) for _, g, _, _, t in andere], schluessel)
        zaehler["Regel"]["mehrdeutig"] += d.mehrdeutig
        vorschlaege = {"Regel": d.konto, **({"Modell": _modell(text, konten)} if modell else {})}
        for weg, konto in vorschlaege.items():
            zaehler[weg]["keine Deutung" if konto is None else "richtig" if konto == gegen else "falsch"] += 1
    return zaehler


def _prozent(teil: int, ganz: int) -> str:
    return f"{100 * teil / ganz:.1f}".replace(".", ",") + " %" if ganz else "–"


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("kontoblatt", type=Path)
    p.add_argument("--modell", action="store_true", help="zusätzlich claude -p fragen (nur auf dem Server)")
    args = p.parse_args(argv)
    try:
        zeilen = rechnungszeilen(args.kontoblatt)
    except ValueError as ex:
        print(f"Fehler: {ex}", file=sys.stderr)
        return 1
    print(f"{len(zeilen)} Rechnungszeilen, Hinweis = Buchungstext, ohne Selbsttreffer")
    for weg, c in messe(zeilen, args.modell).items():
        print(f"{weg}: richtig {c['richtig']}, falsch {c['falsch']}, keine Deutung {c['keine Deutung']}"
              + (f" (davon mehrdeutig {c['mehrdeutig']})" if weg == "Regel" else ""))
        print(f"  Quote {_prozent(c['richtig'], len(zeilen))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
