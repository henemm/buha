"""Messung der Buchungsvorschläge gegen ein Kontoblatt (#21, AC-9). Kontoblatt, Belege und Namen erfunden."""

import subprocess
import sys
import zipfile
from pathlib import Path

from test_auslesen_messen import KOPF, beleg

WERKZEUG = Path(__file__).parent.parent / "werkzeuge" / "kontierung_messen.py"


def bestand(tmp_path) -> tuple[Path, Path]:
    blatt = tmp_path / "kontoblatt.csv"
    zeilen = [
        "Kontoblatt erfunden;;;;;;;;;",
        KOPF,
        "70001;Alpha Wartung;05.01.2026;401;6495;Wartung;Alpha;ERF-1001;;119,00",
        "70001;Alpha Wartung;05.02.2026;401;6495;Wartung;Alpha;ERF-1002;;119,00",
        "70001;Alpha Wartung;05.03.2026;401;6495;Wartung;Alpha;ERF-1003;;119,00",
        "70001;Alpha Wartung;20.03.2026;;1840;Bank;Zahlung;ERF-1003;119,00;",
        "70002;Bravo Technik;06.03.2026;401;6495;Wartung;Bravo;ERF-2002;;1.190,00",
    ]
    blatt.write_bytes(("\n".join(zeilen) + "\n").encode("utf-8-sig"))
    archiv = tmp_path / "belege.zip"
    with zipfile.ZipFile(archiv, "w") as z:
        for m in (1, 2, 3):
            z.writestr(f"alpha-geheim-{m}.pdf", beleg("Alpha Wartung", f"ERF-100{m}", f"05.0{m}.2026", "119,00"))
        z.writestr("bravo-geheim.pdf", beleg("Bravo Technik", "ERF-2002", "06.03.2026", "1.190,00"))
        z.writestr("ohne-buchung.pdf", beleg("Kilo Kram", "ERF-9999", "06.03.2026", "5,00"))
    return blatt, archiv


def messe(*argumente) -> str:
    erg = subprocess.run([sys.executable, str(WERKZEUG), *map(str, argumente)], capture_output=True, text=True)
    assert erg.returncode == 0, erg.stderr
    return erg.stdout


def test_ac9_ohne_selbsttreffer_nur_zahlen(tmp_path):
    aus = messe(*bestand(tmp_path))
    assert "4 Belege" in aus and "sicher 3" in aus and "unsicher 1" in aus
    sicher = aus.split("Gruppe sicher")[1].split("Gruppe unsicher")[0]
    for angabe in ("konto", "gegenkonto", "schluessel", "vorschlag"):
        zeile = next(z for z in sicher.splitlines() if z.strip().startswith(angabe + " "))
        assert "richtig 3, falsch 0, leer 0" in zeile and "100,0 %" in zeile
    unsicher = aus.split("Gruppe unsicher")[1].split("Gründe")[0]
    konto = next(z for z in unsicher.splitlines() if z.strip().startswith("konto "))
    # Ohne eigene Buchung kennt das Regelwerk den Lieferanten nicht; das Wort "Wartung" im Belegtext
    # passt aber zu einem anderen Konto: Vorschlag falsch, doch unsicher.
    assert "richtig 0, falsch 1, leer 0" in konto
    assert "Lieferant nur im Belegtext: 1" in aus
    for geheim in ("geheim", "ERF-", "Alpha", "Bravo", "Kilo", "119,00", "1.190", "70001", "6495"):
        assert geheim not in aus


def test_ac9_details_nur_auf_wunsch(tmp_path):
    assert "bravo-geheim.pdf" in messe(*bestand(tmp_path), "--details")


def test_65_firmenname_aus_der_config(tmp_path):
    """Nur Bravo liegt über 250 €; der Beleg nennt die Firma nicht (ADR-0019)."""
    eingaben, cfg = bestand(tmp_path), tmp_path / "config.toml"
    grund = "nicht auf die Firma ausgestellt: 1"
    cfg.write_text('[archiv]\ntyp = "lokal"\n[datev]\nmandantenname = "Muster Handel GmbH"\n', encoding="utf-8")
    assert messe(*eingaben, "--config", cfg).count(grund) == 2  # Gründe und Gründe vorher
    cfg.write_text('[archiv]\ntyp = "lokal"\n', encoding="utf-8")
    assert grund not in messe(*eingaben, "--config", cfg)
