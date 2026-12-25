"""Gesamtprüfung am DATEV-Bestand (#51): alle Schritte von BuHa gegen die Buchungen des Steuerbüros, ein Bericht.

Aufruf: .venv/bin/python werkzeuge/gesamt_messen.py [--belege ORDNER|ZIP] [--kontoblatt CSV] [--finom CSV …]
        [--bericht ORDNER] [--config PFAD]
Der Bildschirm zeigt nur Urteile; Zahlen, Namen und Werte stehen im Bericht (nie ins Repo oder Issue).
Ziele und Regeln: docs/specs/datev/gesamtpruefung.md.
Eingaben und Datenklassen: gesamt_daten.py, die Vergleiche: gesamt_schritte.py.
"""
import argparse
import os
import signal
import subprocess
import sys
import traceback
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
from itertools import repeat
from pathlib import Path

import auslesen_messen as am
from belege import config
from gesamt_daten import Ergebnis, anteil, lies_beleg, lies_dateien, lies_rechnungen
from gesamt_schritte import UNEINHEITLICH, miss_auslesen, miss_hinweis, miss_paket, miss_vorschlag, miss_zuordnen


def messe(belege: Path, blatt: Path, finom: list[Path], k: config.Konfiguration) -> Ergebnis:
    dateien, rechnungen = lies_dateien(belege), lies_rechnungen(blatt)
    if not dateien or not rechnungen:
        raise ValueError("keine Belege oder keine Rechnungen im Kontoblatt")
    with ProcessPoolExecutor(2) as pool:  # nicht mehr: auf dem Server läuft der Betrieb weiter
        gelesen = list(pool.map(lies_beleg, dateien, dateien.values(), repeat(k.regeln), chunksize=4))
    paare = am.zuordnen([(b.dateiname, b.angaben, b.suchtext) for b in gelesen], [r.als_dict() for r in rechnungen])
    gebucht = [(b, p["rechnung"]) for b, p in zip(gelesen, paare) if p]
    e = Ergebnis(len(gelesen), [b.dateiname for b in gelesen if b.angaben.quelle == "keine"],
                 ohne_beleg=len(rechnungen) - len(gebucht))
    von, bis = min(r.datum for r in rechnungen), max(r.datum for r in rechnungen)
    for b, p in zip(gelesen, paare):
        if p is None:
            tag = b.angaben.datum or b.angaben.leistungsdatum
            e.ohne_buchung["nicht als Rechnung erkannt" if b.angaben.art is None else
                           "außerhalb des gebuchten Zeitraums" if tag and not von <= tag <= bis else "übrige"] += 1
    miss_auslesen(e, gebucht)
    gezahlt = miss_zuordnen(e, gelesen, gebucht, rechnungen, blatt, finom)
    faelle = miss_vorschlag(e, gelesen, gebucht, rechnungen, k)
    miss_hinweis(e, blatt)
    miss_paket(e, faelle, gezahlt, dateien, k)
    return e


def _prozent(anteil: float | None) -> str:
    return "–" if anteil is None else f"{100 * anteil:.1f} %".replace(".", ",")


def _bericht(e: Ergebnis) -> str:
    stand = subprocess.run(["git", "-C", str(Path(__file__).parent), "rev-parse", "--short=7", "HEAD"],
                           capture_output=True, text=True).stdout.strip() or "unbekannt"
    z = ["# Gesamtprüfung am DATEV-Bestand", "", f"Programmstand {stand}, {e.belege} verschiedene Belege. Gemessen ist der "
         "Vorschlag ohne Handarbeit: Entscheidungen und Regeln des Betreibers fließen nicht ein.", "",
         "| Schritt | Ziel | Quote | Abdeckung | Urteil |", "|---|---|---|---|---|"]
    z += [f"| {n} | {s.ziel} | {_prozent(s.quote)} | {_prozent(s.abdeckung)} | {s.urteil} |" for n, s in e.schritte.items()]
    z += ["", "## Auslesen je Angabe (der Aussteller hat kein Ziel)", ""]
    z += [f"- {n}: richtig {c['richtig']}, falsch {c['falsch']}, leer {c['leer']}, "
          f"nicht vergleichbar {e.nicht_vergleichbar[n]}, Quote "
          f"{_prozent(anteil(c['richtig'], c.total()))}" for n, c in e.angaben.items()]
    z += ["", "## Sonderfälle", ""]
    z += [f"- {s}, {n}: {g.urteil} ({len(g.faelle)} Belege)" for s, gruppen in e.gruppen.items() for n, g in gruppen.items()]
    abschnitte = defaultdict(list)
    for a in e.abweichungen:
        abschnitte[f"Abweichung {a.schritt}: {a.ursache}"].append(f"- {a.datei}: {a.werte}")
    for schritt, faelle in e.uneinheitlich.items():
        abschnitte[f"Steuerbüro uneinheitlich {schritt}: {UNEINHEITLICH}"] += [f"- {n}: {w}" for n, w in faelle.items()]
    for schritt, offen in e.offen.items():
        for name, grund in offen.items():
            abschnitte[f"Offen {schritt}: {grund}"].append(f"- {name}")
    abschnitte["Belege ohne Buchung, Buchungen ohne Beleg"] = [f"- {g}: {n}" for g, n in sorted(e.ohne_buchung.items())] + [
        f"- Rechnungen im Kontoblatt ohne Beleg: {e.ohne_beleg}"]
    abschnitte["Unlesbare Belege"] = [f"- {name}" for name in e.unlesbar]
    abschnitte["Lücken: Bankzeilen ohne passende Zeile im Export, je Monat"] = [
        f"- {monat}: {n}" for monat, n in sorted(e.luecken.items())]
    for titel, zeilen in abschnitte.items():
        z += ["", f"## {titel}", "", *(zeilen or ["keine"])]
    return "\n".join(z) + "\n"


def _schreibe(ordner: Path, text: str) -> Path:
    ordner.mkdir(mode=0o700, parents=True, exist_ok=True)
    pfad = ordner / f"gesamtpruefung-{datetime.now():%Y-%m-%d-%H%M%S}.md"
    with os.fdopen(os.open(pfad, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as f:
        f.write(text)
    return pfad


def ausgabe(e: Ergebnis, pfad: Path) -> None:
    for name, s in e.schritte.items():
        print(f"{name}: {s.urteil}")
    for schritt, gruppen in e.gruppen.items():
        for name, g in gruppen.items():
            print(f"{schritt}, {name}: {g.urteil}")
    print(f"Bericht: {pfad}")


def _hindernis(args) -> str | None:
    ziele = Path(os.path.abspath(args.bericht)), args.bericht.resolve()  # auch „daten“ selbst kann ein Verweis sein
    if any("daten" in z.parts or any((p / ".git").exists() for p in (z, *z.parents)) for z in ziele):
        return "Der Bericht darf nicht in einem Git-Repo oder unter daten/ liegen"
    fehlt = [name for name, da in (("Belege", args.belege.exists()), ("Kontoblatt", args.kontoblatt.is_file()), (
        "Kontoauszug", all(p.is_file() for p in args.finom)), ("Konfiguration", args.config.is_file())) if not da]
    return f"Eingabe fehlt: {', '.join(fehlt)}" if fehlt else None


def main(argv=None) -> int:
    messungen = Path.home() / "messungen"
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--belege", type=Path, default=Path("daten/datev-2026/belege"), help="Ordner oder ZIP")
    p.add_argument("--kontoblatt", type=Path, default=Path("daten/kontoblatt.csv"))
    p.add_argument("--finom", type=Path, nargs="+", default=sorted((messungen / "finom").glob("*.csv")),
                   help="Kontoauszüge als CSV; Vorgabe alle in ~/messungen/finom")
    p.add_argument("--bericht", type=Path, default=messungen, help="Ordner außerhalb jedes Git-Repos")
    p.add_argument("--config", type=Path, default=Path("config.toml"))
    args = p.parse_args(argv)
    if grund := _hindernis(args):
        print(f"Fehler: {grund}", file=sys.stderr)
        return 1
    # Beenden von außen räumt den Wegwerfordner auch weg; was schon ignoriert wird (nohup), bleibt ignoriert
    alt = {s: signal.signal(s, lambda nr, _: sys.exit(128 + nr)) for s in (signal.SIGTERM, signal.SIGHUP)
           if signal.getsignal(s) != signal.SIG_IGN}
    try:
        e = messe(args.belege, args.kontoblatt, args.finom, config.lade(args.config))
        pfad = _schreibe(args.bericht, _bericht(e))
    except Exception as fehler:  # nur Art und Stelle, nie der Text: er kann Werte aus dem Bestand nennen
        stelle = traceback.extract_tb(fehler.__traceback__)[-1]
        print(f"Fehler: abgebrochen, kein Bericht ({type(fehler).__name__} in {stelle.name})", file=sys.stderr)
        return 1
    finally:
        for s, vorgabe in alt.items():
            signal.signal(s, vorgabe)
    ausgabe(e, pfad)
    return 0


if __name__ == "__main__":
    sys.exit(main())
