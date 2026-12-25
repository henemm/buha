"""Messung der Ausleseregeln gegen ein Kontoblatt (#20, AC-11). Kontoblatt, Belege und Namen erfunden."""

import subprocess
import sys
import zipfile
from pathlib import Path

from conftest import text_pdf

WERKZEUG = Path(__file__).parent.parent / "werkzeuge" / "auslesen_messen.py"

KOPF = "Konto;Beschriftung Konto;Datum;BU;Gegenkonto;Beschriftung Gegenkonto;Buchungstext;Belegfeld 1;Umsatz Soll;Umsatz Haben"


def beleg(firma: str, nummer: str, datum: str, brutto: str) -> bytes:
    return text_pdf([f"{firma} GmbH", "Erfundene Straße 3, 12345 Musterstadt", "USt-IdNr.: DE123456789",
                     f"Rechnungsnummer: {nummer}", f"Rechnungsdatum: {datum}", "Leistungsdatum: 01.03.2026",
                     f"1 Wartung Anlage {brutto} €", f"MwSt 19 %", f"Gesamtbetrag {brutto} €"])


def bestand(tmp_path) -> tuple[Path, Path]:
    blatt = tmp_path / "kontoblatt.csv"
    zeilen = [
        "Kontoblatt erfunden;;;;;;;;;",
        "Zeitraum 01.01.2026 - 31.12.2026;;;;;;;;;",
        KOPF,
        "70001;Alpha Wartung;05.03.2026;401;6495;Wartung;Alpha;ERF-1001;;119,00",
        "70001;Alpha Wartung;20.03.2026;;1840;Bank;Zahlung;ERF-1001;119,00;",
        "70002;Bravo Technik;06.03.2026;401;6495;Wartung;Bravo;ERF-2002;;1.190,00",
        "70003;Charlie Service;07.03.2026;401;6495;Wartung;Charlie;ERF-3003;;59,50",
        "6495;Wartung;07.03.2026;;1840;Bank;Sonstiges;X;10,00;",
    ]
    blatt.write_bytes(("\n".join(zeilen) + "\n").encode("utf-8-sig"))
    archiv = tmp_path / "belege.zip"
    with zipfile.ZipFile(archiv, "w") as z:
        z.writestr("alpha-geheim.pdf", beleg("Alpha Wartung", "ERF-1001", "05.03.2026", "119,00"))
        z.writestr("bravo-geheim.pdf", beleg("Bravo Technik", "ERF-2002", "06.03.2026", "1.190,00"))
        z.writestr("charlie-geheim.pdf", beleg("Charlie Service", "ERF-3003", "07.03.2026", "95,20"))
    return blatt, archiv


def messe(*argumente) -> str:
    erg = subprocess.run([sys.executable, str(WERKZEUG), *map(str, argumente)], capture_output=True, text=True)
    assert erg.returncode == 0, erg.stderr
    return erg.stdout


def test_ac11_zahlen_je_quelle_und_angabe(tmp_path):
    aus = messe(*bestand(tmp_path))
    text = aus.split("Quelle text")[1].split("Quelle keine")[0].splitlines()
    assert text[0].startswith(": 3 Belege, 3 einer Buchung zugeordnet")
    brutto = next(z for z in text if "brutto" in z.lower())
    assert "richtig 2" in brutto and "falsch 1" in brutto and "leer 0" in brutto and "66,7 %" in brutto
    datum = next(z for z in text if z.strip().startswith("datum"))
    assert "richtig 3" in datum and "100,0 %" in datum
    for name in ("text", "xml", "keine"):
        assert name in aus
    for angabe in ("rechnungsnummer", "aussteller", "umsatzsteuer"):
        assert angabe in aus.lower()
    for geheim in ("geheim", "ERF-", "Alpha", "Bravo", "Charlie", "119,00", "95,20", "1.190"):
        assert geheim not in aus


def test_ac11_details_nur_auf_wunsch(tmp_path):
    aus = messe(*bestand(tmp_path), "--details")
    assert "charlie-geheim.pdf" in aus


def test_ersatzzuordnung_je_buchung_hoechstens_einmal(tmp_path):
    """Gleiche Monatssumme, nur eine Buchung: nur der zeitlich passende Beleg wird ihr zugeordnet."""
    blatt = tmp_path / "kontoblatt.csv"
    zeilen = [KOPF, "70004;Delta Hosting;03.02.2026;401;6495;Hosting;Delta;ANDERE-NR-9;;19,00"]
    blatt.write_bytes(("\n".join(zeilen) + "\n").encode("utf-8-sig"))
    archiv = tmp_path / "belege.zip"
    with zipfile.ZipFile(archiv, "w") as z:
        z.writestr("januar.pdf", beleg("Delta Hosting", "DH-01", "03.01.2026", "19,00"))
        z.writestr("februar.pdf", beleg("Delta Hosting", "DH-02", "03.02.2026", "19,00"))
        z.writestr("april.pdf", beleg("Delta Hosting", "DH-04", "06.04.2026", "19,00"))
    text = messe(blatt, archiv).split("Quelle text")[1].split("Quelle keine")[0].splitlines()
    assert text[0].startswith(": 3 Belege, 1 einer Buchung zugeordnet")
    datum = next(z for z in text if z.strip().startswith("datum"))
    assert "richtig 1, falsch 0" in datum


def test_zuordnung_ueber_nummer_im_text_unabhaengig_vom_auslesen(tmp_path):
    """Die Nummer steht im Text ohne Schlüsselwort bzw. im Dateinamen (Belegfeld 1 gekürzt): zugeordnet, obwohl die
    Ersatzzuordnung wegen des Abstands nicht greift; Rechnungsnummer zählt als leer."""
    blatt = tmp_path / "kontoblatt.csv"
    zeilen = [KOPF, "70005;Echo Daten;30.05.2026;401;6495;Daten;Echo;ERF-5005;;119,00",
              "70006;Foxtrot Netz;30.05.2026;401;6495;Netz;Foxtrot;ERF-6006-ABCDEFGHIJKLMNOPQRSTUVWXYZ0;;50,00"]
    blatt.write_bytes(("\n".join(zeilen) + "\n").encode("utf-8-sig"))
    archiv = tmp_path / "belege.zip"
    with zipfile.ZipFile(archiv, "w") as z:
        z.writestr("echo.pdf", text_pdf(["Echo Daten GmbH", "Erfundene Straße 3, 12345 Musterstadt",
                                         "Vorgang ERF-5005", "Rechnungsdatum: 10.03.2026",
                                         "1 Datenpflege 119,00 €", "Gesamtbetrag 119,00 €"]))
        z.writestr("ERF-6006-ABCDEFGHIJKLMNOPQRSTUVWXYZ0123.pdf", text_pdf([
            "Foxtrot Netz GmbH", "Erfundene Straße 4, 12345 Musterstadt", "Rechnungsdatum: 11.03.2026",
            "1 Anschluss 50,00 €", "Gesamtbetrag 50,00 €"]))
    text = messe(blatt, archiv).split("Quelle text")[1].split("Quelle keine")[0].splitlines()
    assert text[0].startswith(": 2 Belege, 2 einer Buchung zugeordnet")
    nummer = next(z for z in text if z.strip().startswith("rechnungsnummer"))
    assert "richtig 0, falsch 0, leer 2" in nummer


def _vergleiche(waehrung, brutto, gebucht):
    from decimal import Decimal
    from types import SimpleNamespace

    sys.path.insert(0, str(WERKZEUG.parent))
    import auslesen_messen as am

    a = SimpleNamespace(brutto=Decimal(brutto), waehrung=waehrung, datum="2026-03-10", rechnungsnummer="ERF-1",
                        aussteller="Erfunden GmbH", steuersaetze=[], hinweis=None)
    b = {"brutto": Decimal(gebucht), "datum": "2026-03-10", "nummer": "ERF-1", "name": "Erfunden GmbH", "bu": ""}
    return am.vergleiche(a, b)["brutto"]


def test_86_fremdwaehrung_betrag_zaehlt_nicht_als_falsch():
    """30,00 $ gegen 27,10 € gebucht: nicht vergleichbar (kein Urteil), nicht 'falsch'; Euro bleibt wie bisher."""
    assert _vergleiche("USD", "30.00", "27.10") is None
    assert _vergleiche("EUR", "30.00", "27.10") == "falsch"
    assert _vergleiche("EUR", "27.10", "27.10") == "richtig"
    assert _vergleiche(None, "27.10", "27.10") == "richtig"
