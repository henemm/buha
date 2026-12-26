"""Messung der Zuordnung gegen Kontoblatt, Finom-CSV und Beleg-ZIP (#19, AC-11). Alle Daten erfunden."""

import csv
import subprocess
import sys
import zipfile
from pathlib import Path

from conftest import text_pdf

WERKZEUG = Path(__file__).parent.parent / "werkzeuge" / "zuordnung_messen.py"

KOPF = "Konto;Beschriftung Konto;Datum;BU;Gegenkonto;Beschriftung Gegenkonto;Buchungstext;Belegfeld 1;Umsatz Soll;Umsatz Haben"


def beleg(firma: str, nummer: str, datum: str, brutto: str, waehrung: str = "€") -> bytes:
    return text_pdf([f"{firma} GmbH", "Erfundene Straße 3, 12345 Musterstadt", "USt-IdNr.: DE123456789",
                     f"Rechnungsnummer: {nummer}", f"Rechnungsdatum: {datum}", f"1 Wartung Anlage {brutto} {waehrung}",
                     "MwSt 19 %", f"Gesamtbetrag {brutto} {waehrung}"])


def finom_csv(pfad: Path, zeilen: list[list[str]]) -> Path:
    with pfad.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Buchungsdatum", "Auftraggeber/Empfänger", "Verwendungszweck", "Betrag"])
        w.writerows(zeilen)
    return pfad


def bestand(tmp_path) -> tuple[Path, Path, Path, Path]:
    """Alpha: eindeutig zuordenbar; Bravo: zwei gleiche Rechnungen (mehrdeutig); Delta: ohne Wahrheit, ohne Beleg;
    Echo: ohne Wahrheit, aber zugeordnet (ungeprüft); Golf: nach dem gebuchten Zeitraum (20.03. bis 30.03.)."""
    blatt = tmp_path / "kontoblatt.csv"
    zeilen = [
        "Kontoblatt erfunden;;;;;;;;;",
        KOPF,
        "70001;Alpha Wartung;05.03.2026;401;6495;Wartung;Alpha;ERF-1001;;119,00",
        "70001;Alpha Wartung;20.03.2026;;1840;Bank;Zahlung;ERF-1001;119,00;",
        "70002;Bravo Technik;06.03.2026;401;6495;Wartung;Bravo;ERF-2002;;50,00",
        "70002;Bravo Technik;10.03.2026;401;6495;Wartung;Bravo;ERF-2003;;50,00",
        "70002;Bravo Technik;25.03.2026;;1840;Bank;Zahlung;ERF-2002;50,00;",
        "70009;Foxtrot Handel;30.03.2026;;1840;Bank;Zahlung;ERF-9009;77,00;",
    ]
    blatt.write_bytes(("\n".join(zeilen) + "\n").encode("utf-8-sig"))
    alt = finom_csv(tmp_path / "finom-alt.csv", [["21.03.2026 10:15:00", "Alpha Wartung GmbH, Niederlassung", "Rechnung", "-119.00"]])
    neu = finom_csv(tmp_path / "finom-neu.csv", [["25.03.2026 08:00:00", "Bravo Technik GmbH", "Zahlung", "-50"],
                                                  ["26.03.2026 12:30:00", "Delta Laden GmbH", "Einkauf, Filiale", "-30.00"],
                                                  ["22.03.2026 09:00:00", "Echo Daten GmbH", "Abo", "-40.00"],
                                                  ["15.04.2026 09:00:00", "Golf Markt GmbH", "Einkauf", "-12.00"]])
    archiv = tmp_path / "belege.zip"
    with zipfile.ZipFile(archiv, "w") as z:
        z.writestr("alpha-geheim.pdf", beleg("Alpha Wartung", "ERF-1001", "05.03.2026", "119,00"))
        z.writestr("bravo-geheim-1.pdf", beleg("Bravo Technik", "ERF-2002", "06.03.2026", "50,00"))
        z.writestr("bravo-geheim-2.pdf", beleg("Bravo Technik", "ERF-2003", "10.03.2026", "50,00"))
        z.writestr("echo-geheim.pdf", beleg("Echo Daten", "ERF-4004", "10.03.2026", "40,00"))
    return blatt, alt, neu, archiv


def messe(*argumente) -> str:
    erg = subprocess.run([sys.executable, str(WERKZEUG), *map(str, argumente)], capture_output=True, text=True)
    assert erg.returncode == 0, erg.stderr
    return erg.stdout


def test_ac11_genauigkeit_und_abdeckung(tmp_path):
    aus = messe(*bestand(tmp_path))
    gesamt = next(z for z in aus.splitlines() if z.startswith("Gesamt"))
    assert "richtig 1," in gesamt and "falsch 0," in gesamt and "ungeprüft 1," in gesamt
    assert "Genauigkeit 100,0 %" in gesamt and "Genauigkeit streng 50,0 %" in gesamt and "Abdeckung 50,0 %" in gesamt
    assert "4 Zahlungen" in aus and "2 mit Wahrheit" in aus and "1 Zahlungen außerhalb des gebuchten Zeitraums" in aus
    assert any(z.startswith("Quelle text") for z in aus.splitlines())
    assert any(z.startswith("Quelle xml") for z in aus.splitlines())
    for geheim in ("geheim", "ERF-", "Alpha", "Bravo", "Delta", "Echo", "Golf", "119", "-50", "30.00", "40.00", "12.00", ".pdf",
                   ".csv"):
        assert geheim not in aus


def test_ac11_details_nur_auf_wunsch(tmp_path):
    aus = messe(*bestand(tmp_path), "--details")
    assert "Bravo" in aus or "bravo-geheim" in aus
    assert "ungeprüft:" in aus and "Echo" in aus


# ---- #140: Sammelzahlung in der Messung (AC-11) ------------------------------------------------------------------

import re  # noqa: E402

FORM = {
    "kopf": re.compile(r"\d+ Zahlungen, \d+ mit Wahrheit, \d+ Zahlungen außerhalb des gebuchten Zeitraums"),
    "quelle": re.compile(r"(Gesamt|Quelle xml|Quelle text|Quelle keine): richtig \d+, falsch \d+, ungeprüft \d+, "
                         r"offen \d+, Genauigkeit (\d+,\d %|–), Genauigkeit streng (\d+,\d %|–), Abdeckung (\d+,\d %|–)"),
    "sammel": re.compile(r"Sammelzahlung: Wahrheit \d+, richtig \d+, falsch \d+, offen \d+"),
}


def bestand_sammel(tmp_path, nummer2: str = "ERF-3002", waehrung2: str = "€") -> tuple[Path, Path, Path]:
    """Alpha: eindeutig 1:1; Charlie: eine Bankzahlung 50,00 für die Rechnungen ERF-3001 (30,00) und ERF-3002 (20,00);
    nummer2 und waehrung2 ändern die zweite Charlie-Rechnung (Nummer im Kontoblatt und Beleg, Währung im Beleg)."""
    blatt = tmp_path / "kontoblatt.csv"
    zeilen = [
        "Kontoblatt erfunden;;;;;;;;;",
        KOPF,
        "70001;Alpha Wartung;05.03.2026;401;6495;Wartung;Alpha;ERF-1001;;119,00",
        "70001;Alpha Wartung;20.03.2026;;1820;Bank;Zahlung;ERF-1001;119,00;",
        "70003;Charlie Service;02.03.2026;401;6495;Wartung;Charlie;ERF-3001;;30,00",
        f"70003;Charlie Service;04.03.2026;401;6495;Wartung;Charlie;{nummer2};;20,00",
        "70003;Charlie Service;24.03.2026;;1820;Bank;Zahlung;ERF-3001;50,00;",
    ]
    blatt.write_bytes(("\n".join(zeilen) + "\n").encode("utf-8-sig"))
    finom = finom_csv(tmp_path / "finom.csv", [
        ["21.03.2026 10:15:00", "Alpha Wartung GmbH", "Rechnung", "-119.00"],
        ["24.03.2026 08:00:00", "Charlie Service GmbH", "Rechnungen ERF-3001 ERF-3002", "-50.00"]])
    archiv = tmp_path / "belege.zip"
    with zipfile.ZipFile(archiv, "w") as z:
        z.writestr("alpha-geheim.pdf", beleg("Alpha Wartung", "ERF-1001", "05.03.2026", "119,00"))
        z.writestr("charlie-geheim-1.pdf", beleg("Charlie Service", "ERF-3001", "02.03.2026", "30,00"))
        z.writestr("charlie-geheim-2.pdf", beleg("Charlie Service", nummer2, "04.03.2026", "20,00", waehrung2))
    return blatt, finom, archiv


def _form_bleibt(aus: str) -> None:
    zeilen = aus.splitlines()
    assert FORM["kopf"].fullmatch(zeilen[0]), zeilen[0]
    quellen = [z for z in zeilen if FORM["quelle"].fullmatch(z)]
    assert [z.split(":")[0] for z in quellen] == ["Gesamt", "Quelle xml", "Quelle text", "Quelle keine"]
    assert all(any(f.fullmatch(z) for f in FORM.values()) for z in zeilen), zeilen


def test_140_ac11_sammelzahlung_wahrheit_und_richtig(tmp_path):
    # GIVEN der erfundene Messbestand mit einer Sammelzahlung aus zwei Rechnungen
    # WHEN werkzeuge/zuordnung_messen.py läuft
    # THEN zeigt die Zeile „Sammelzahlung:“ Wahrheit 1 und richtig 1, ohne Namen, Nummern oder Beträge; die bisherigen
    #      Zeilen behalten ihre Form
    aus = messe(*bestand_sammel(tmp_path))
    sammel = [z for z in aus.splitlines() if z.startswith("Sammelzahlung:")]
    assert sammel == ["Sammelzahlung: Wahrheit 1, richtig 1, falsch 0, offen 0"], aus
    _form_bleibt(aus)
    for geheim in ("geheim", "ERF-", "3001", "3002", "Alpha", "Charlie", "119", "-50", "50.00", "30.00", "20.00",
                   "50,00", "30,00", "20,00", ".pdf", ".csv"):
        assert geheim not in aus


def test_140_ac11_bisheriger_bestand_ohne_sammelzahlung(tmp_path):
    aus = messe(*bestand(tmp_path))
    assert "Sammelzahlung: Wahrheit 0, richtig 0, falsch 0, offen 0" in aus.splitlines()
    _form_bleibt(aus)


def test_140_ac11_gleiche_rechnungsnummer_ist_keine_sammelzahlung(tmp_path):
    # GIVEN zwei Charlie-Rechnungen mit derselben Nummer ERF-3001 (30,00 und 20,00), Bankzahlung 50,00
    # WHEN werkzeuge/zuordnung_messen.py läuft
    # THEN zählt die Bankzeile nicht zur Sammelzahlungs-Wahrheit (Rechnung plus Quittung desselben Kaufs)
    aus = messe(*bestand_sammel(tmp_path, nummer2="ERF-3001"))
    sammel = [z for z in aus.splitlines() if z.startswith("Sammelzahlung:")]
    assert sammel == ["Sammelzahlung: Wahrheit 0, richtig 0, falsch 0, offen 0"], aus
    _form_bleibt(aus)


def test_140_ac11_beleg_in_fremdwaehrung_ist_keine_sammelzahlung(tmp_path):
    # GIVEN zwei Charlie-Rechnungen mit verschiedenen Nummern, der zweite Beleg im ZIP ist in USD
    # WHEN werkzeuge/zuordnung_messen.py läuft
    # THEN zählt die Bankzeile nicht zur Sammelzahlungs-Wahrheit (Fremdwährungskauf)
    aus = messe(*bestand_sammel(tmp_path, waehrung2="USD"))
    sammel = [z for z in aus.splitlines() if z.startswith("Sammelzahlung:")]
    assert sammel == ["Sammelzahlung: Wahrheit 0, richtig 0, falsch 0, offen 0"], aus
    _form_bleibt(aus)


# ---- #168: doppelte Dateien derselben Rechnung zählen als richtig (AC-9, Spec docs/specs/fast/zuordnung-namensbruecke.md) -


def _gesamt(aus: str) -> str:
    return next(z for z in aus.splitlines() if z.startswith("Gesamt"))


def _blatt_alpha(tmp_path) -> tuple[Path, Path]:
    blatt = tmp_path / "kontoblatt.csv"
    zeilen = ["Kontoblatt erfunden;;;;;;;;;", KOPF,
              "70001;Alpha Wartung;05.03.2026;401;6495;Wartung;Alpha;ERF-1001;;119,00",
              "70001;Alpha Wartung;21.03.2026;;1840;Bank;Zahlung;ERF-1001;119,00;"]
    blatt.write_bytes(("\n".join(zeilen) + "\n").encode("utf-8-sig"))
    finom = finom_csv(tmp_path / "finom.csv", [["21.03.2026 10:15:00", "Alpha Wartung GmbH", "Rechnung", "-119.00"]])
    return blatt, finom


def test_168_ac9_zweite_datei_derselben_rechnung_zaehlt_als_richtig(tmp_path):
    # GIVEN zwei gleiche Dateien der Rechnung ERF-1001; die Wahrheit trifft die zuerst gelesene Datei (…-2), die Zuordnung
    #       wählt die kleinste Kennung (…-1, #103)
    # WHEN werkzeuge/zuordnung_messen.py misst
    # THEN zählt das Paar als richtig, nicht als falsch
    blatt, finom = _blatt_alpha(tmp_path)
    archiv = tmp_path / "belege.zip"
    pdf = beleg("Alpha Wartung", "ERF-1001", "05.03.2026", "119,00")
    with zipfile.ZipFile(archiv, "w") as z:
        z.writestr("alpha-geheim-2.pdf", pdf)
        z.writestr("alpha-geheim-1.pdf", pdf)
    gesamt = _gesamt(messe(blatt, finom, archiv))
    assert "richtig 1," in gesamt and "falsch 0," in gesamt, gesamt


def _ohne_nummer(datum: str) -> bytes:
    return text_pdf(["Alpha Wartung GmbH", "Erfundene Straße 3, 12345 Musterstadt", "USt-IdNr.: DE123456789",
                     f"Rechnungsdatum: {datum}", "1 Wartung Anlage 119,00 €", "MwSt 19 %", "Gesamtbetrag 119,00 €"])


def test_168_ac9_verschiedene_rechnungen_ohne_nummer_bleiben_falsch(tmp_path):
    # GIVEN zwei Rechnungen ohne Rechnungsnummer: die Wahrheit trifft die vom 05.03. (gleiches Datum wie im Kontoblatt),
    #       die Zuordnung wählt die vom 25.03. (näher am Zahltag 21.03.)
    # WHEN werkzeuge/zuordnung_messen.py misst
    # THEN bleibt das Paar falsch
    blatt, finom = _blatt_alpha(tmp_path)
    archiv = tmp_path / "belege.zip"
    with zipfile.ZipFile(archiv, "w") as z:
        z.writestr("alpha-geheim-1.pdf", _ohne_nummer("05.03.2026"))
        z.writestr("alpha-geheim-2.pdf", _ohne_nummer("25.03.2026"))
    gesamt = _gesamt(messe(blatt, finom, archiv))
    assert "richtig 0," in gesamt and "falsch 1," in gesamt, gesamt
