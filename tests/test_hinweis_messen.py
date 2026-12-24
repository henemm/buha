"""Messung des Hinweis-Regelwegs gegen ein Kontoblatt (#15, AC-8). Kontoblatt, Namen und Beträge erfunden.

Aufruf: werkzeuge/hinweis_messen.py KONTOBLATT.csv. Je Rechnungszeile ist der Buchungstext der Hinweis; gedeutet wird
nach `belege.hinweis.deute` gegen die Gegenkonten desselben Kontoblatts ohne diese Zeile. Ausgabe nur Zahlen:
„richtig N“, „falsch N“, „keine Deutung N“ und die Quote (richtig je Rechnungszeile, Format wie kontierung_messen,
etwa „50,0 %“). Bankzeilen (Gegenkonto 1800–1899) sind keine Rechnungszeilen.
"""

import os
import re
import stat
import subprocess
import sys
from pathlib import Path

from test_auslesen_messen import KOPF

WERKZEUG = Path(__file__).parent.parent / "werkzeuge" / "hinweis_messen.py"

# Alpha und Bravo: der Buchungstext passt zur Bezeichnung „Software und Lizenzen“ der anderen Zeile (richtig);
# Charlie: „Hotel“ passt zu keiner Bezeichnung (keine Deutung); Delta: „Software Lizenz“ auf Bürobedarf gebucht, die
# Regel deutet auf Software und Lizenzen (falsch). Die Bankzeile zählt nicht.
ZEILEN = [
    "70001;Alpha Erfunden;05.01.2026;401;6837;Software und Lizenzen;Lizenz;ERF-1001;;119,00",
    "70002;Bravo Erfunden;06.01.2026;401;6837;Software und Lizenzen;Software;ERF-1002;;238,00",
    "70003;Charlie Erfunden;07.01.2026;401;6650;Reisekosten;Hotel;ERF-1003;;99,00",
    "70004;Delta Erfunden;08.01.2026;401;6600;Bürobedarf;Software Lizenz;ERF-1004;;11,90",
    "70001;Alpha Erfunden;20.01.2026;;1840;Bank;Zahlung;ERF-1001;119,00;",
]


def kontoblatt(tmp_path) -> Path:
    blatt = tmp_path / "kontoblatt.csv"
    blatt.write_bytes(("\n".join(["Kontoblatt erfunden;;;;;;;;;", KOPF, *ZEILEN]) + "\n").encode("utf-8-sig"))
    return blatt


def messe(*argumente, env=None) -> str:
    erg = subprocess.run([sys.executable, str(WERKZEUG), *map(str, argumente)], capture_output=True, text=True, env=env)
    assert erg.returncode == 0, erg.stderr
    return erg.stdout


def zahl(aus: str, angabe: str) -> int:
    treffer = re.findall(rf"{angabe}:?\s*(\d+)", aus)
    assert len(treffer) == 1, (angabe, aus)
    return int(treffer[0])


def test_ac8_zahlen_und_quote_der_regel(tmp_path):
    aus = messe(kontoblatt(tmp_path))
    assert (zahl(aus, "richtig"), zahl(aus, "falsch"), zahl(aus, "keine Deutung")) == (2, 1, 1)
    assert "50,0 %" in aus


def test_ac8_nur_zahlen_keine_namen_konten_oder_betraege(tmp_path):
    aus = messe(kontoblatt(tmp_path))
    for geheim in ("Erfunden", "Alpha", "Bravo", "Charlie", "Delta", "Software", "Lizenz", "Hotel", "Reise", "Büro",
                   "Bank", "Zahlung", "ERF-", "6837", "6650", "6600", "1840", "7000", "119,00", "238", "99,00", "11,90",
                   str(tmp_path)):
        assert geheim not in aus, geheim


def test_ac8_reproduzierbar_und_ohne_modell(tmp_path):
    """Zweimal dieselben Zahlen; ohne --modell wird kein `claude` aufgerufen."""
    attrappe = tmp_path / "bin"
    attrappe.mkdir()
    spur = tmp_path / "claude-gerufen"
    claude = attrappe / "claude"
    claude.write_text(f"#!/bin/sh\ntouch '{spur}'\necho 'Software'\n", encoding="utf-8")
    claude.chmod(claude.stat().st_mode | stat.S_IEXEC)
    env = {**os.environ, "PATH": f"{attrappe}{os.pathsep}{os.environ.get('PATH', '')}"}
    blatt = kontoblatt(tmp_path)
    assert messe(blatt, env=env) == messe(blatt, env=env)
    assert not spur.exists()


def test_ac8_ungueltige_zelle_meldet_nur_die_zeilennummer(tmp_path):
    """Adversary F002: eine unlesbare Zelle (Konto, Gegenkonto, Datum) bricht mit der Zeilennummer ab, nie mit dem Wert."""
    for kaputt in ("7000X1;Alpha Erfunden;05.01.2026;401;6837;Software und Lizenzen;Lizenz;ERF-1001;;119,00",
                   "70001;Alpha Erfunden;05.01.2026;401;68Y37;Software und Lizenzen;Lizenz;ERF-1001;;119,00",
                   "70001;Alpha Erfunden;Q5012026;401;6837;Software und Lizenzen;Lizenz;ERF-1001;;119,00"):
        blatt = tmp_path / "kaputt.csv"
        zeilen = ["Kontoblatt erfunden;;;;;;;;;", KOPF, ZEILEN[1], kaputt]
        blatt.write_bytes(("\n".join(zeilen) + "\n").encode("utf-8-sig"))
        erg = subprocess.run([sys.executable, str(WERKZEUG), str(blatt)], capture_output=True, text=True)
        assert erg.returncode == 1, erg.stderr
        assert "Zeile 4" in erg.stderr and "Traceback" not in erg.stderr
        for geheim in ("7000X1", "68Y37", "Q5012026", "Alpha", "Lizenz", "ERF-", str(tmp_path)):
            assert geheim not in erg.stderr + erg.stdout, geheim
