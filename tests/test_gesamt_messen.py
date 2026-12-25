"""Gesamtprüfung am DATEV-Bestand (#51, AC-1 bis AC-9, AC-11, AC-12). Kontoblatt, Belege, Namen und Beträge erfunden.

Spec: docs/specs/datev/gesamtpruefung.md. AC-10 ist der echte Lauf auf dem Server und hat hier keinen Test.

Schnittstelle von werkzeuge/gesamt_messen.py, auf die sich die Tests stützen:
  main(argv=None) -> int                       Ausgang 0 oder 1, Fehlermeldung auf stderr
  messe(belege, blatt, finom, k) -> Ergebnis   Ordner oder ZIP, Kontoblatt, Liste der Finom-CSV, config.Konfiguration
  ausgabe(ergebnis, pfad) -> None              Bildschirm: nur Urteile und der Pfad des Berichts
Ergebnis (Datenklasse, vergleichbar mit ==); Belege heißen wie ihr Pfad im Ordner bzw. ZIP:
  belege        Zahl der verschiedenen Belege
  schritte      {Schritt: .ziel, .zaehler (Counter richtig/falsch/offen), .quote und .abdeckung (0 bis 1, None ohne
                Grundmenge), .urteil}; beim Auslesen zählt die schlechteste der vier Angaben mit Ziel
  angaben       {Angabe wie in auslesen_messen: Counter richtig/falsch/leer}
  gruppen       {„Buchungsvorschlag“ und „Quartalspaket“: {Gruppe: .faelle {Beleg: richtig/falsch/offen}, .urteil}}
  abweichungen  Liste aus .schritt, .ursache, .datei, .werte; je abweichender Angabe eine
  offen         {„Buchungsvorschlag“ und „Quartalspaket“: {Beleg: Grund}}
  ohne_buchung  Counter Grund → Belege; ohne_beleg: Zahl der Rechnungen im Kontoblatt ohne Beleg
  nicht_vergleichbar  Counter Angabe → Belege, deren Buchung keinen vergleichbaren Wert hat
  luecken       Counter „JJJJ-MM“ → Bankzeilen ohne passende Zeile im Export; unlesbar: Liste der Belege
"""
import csv
import hashlib
import importlib
import io
import os
import re
import signal
import stat
import subprocess
import sys
import tempfile
import warnings
import zipfile
from collections import Counter
from functools import cached_property
from pathlib import Path

import pytest

from belege import buchungen, config
from conftest import text_pdf
from test_auslesen_messen import KOPF

WURZEL = Path(__file__).parent.parent
WERKZEUG = WURZEL / "werkzeuge" / "gesamt_messen.py"
SCHRITTE = ("Auslesen", "Zuordnen", "Buchungsvorschlag", "Hinweistext", "Quartalspaket")
VORSCHLAG, PAKET = "Buchungsvorschlag", "Quartalspaket"
GRUPPEN = ("Barbeleg", "privat bezahlt", "Gutschrift", "Fremdwährung", "§ 13b", "mehrere Steuersätze")
WENIG = "erreicht, aber nur für einen kleinen Teil der Belege"
KONTEN = {1840: "Bank", 4120: "Erlöse", 4930: "Schreibwaren", 5200: "Wareneingang", 6600: "Werbung", 6640: "Bewirtung",
          6815: "Bürobedarf", 6837: "Software", 6845: "Kleingeräte", 6850: "Pflanzen", 6855: "Dünger", 6880: "Aufwendungen aus Kursdifferenzen",
          4840: "Erträge aus Kursdifferenzen"}


def werkzeug():
    """Das Werkzeug als Modul; erst im Test geladen, damit jeder Test für sich scheitert, solange es fehlt."""
    if str(WERKZEUG.parent) not in sys.path:
        sys.path.insert(0, str(WERKZEUG.parent))
    return importlib.import_module("gesamt_messen")


@pytest.fixture(scope="module", autouse=True)
def heim(tmp_path_factory):
    """Eigenes Heimatverzeichnis: Die Vorgaben des Werkzeugs zeigen auf ~/messungen, dort liegen echte Daten."""
    ordner = tmp_path_factory.mktemp("heim")
    with pytest.MonkeyPatch.context() as m:
        m.setenv("HOME", str(ordner))
        yield ordner


def deutsch(cent: int) -> str:
    return ("-" if cent < 0 else "") + f"{abs(cent) // 100:,}".replace(",", ".") + f",{abs(cent) % 100:02d}"


def beleg(firma: str, nummer: str, datum: str, cent: int, *, titel: str = "Rechnung", waehrung: str = "€",
          steuer=("MwSt 19 %",), zusatz=()) -> bytes:
    summe = f"{deutsch(cent)} {waehrung}"
    return text_pdf([f"{firma} GmbH", "Lindenallee 3, 12345 Musterstadt", "USt-IdNr.: DE123456789",
                     "An: Musterfirma GmbH, Erfundener Weg 7, 12345 Musterstadt", titel, f"Rechnungsnummer: {nummer}",
                     f"Rechnungsdatum: {datum}", f"1 Lieferung laut Angebot {summe}", *steuer, f"Gesamtbetrag {summe}",
                     *zusatz])


ZWEI_SAETZE = ("MwSt 19 % auf 100,00 19,00", "MwSt 7 % auf 50,00 3,50")  # Brutto 172,50 = 119,00 + 53,50
NUR_13B = ("Steuerschuldnerschaft des Leistungsempfängers",)


KURSE = "Date,USD,\n2026-04-10,1.1050,\n2026-01-02,1.1000,\n"  # #140 erfunden: 154,70 USD am 12.04. sind 140,00 €


class Bestand:
    """Eingaben unter `eingabe/`, Berichte unter `berichte/` (entsteht erst im Lauf), Wegwerfordner unter `weg/`."""

    def __init__(self, wurzel: Path, verrechnungskonto: int | None = 3640, kursdifferenzkonto: int | None = 6880,
                 kurse: str | None = KURSE):
        self.wurzel, self.eingabe, self.berichte, self.weg = wurzel, wurzel / "eingabe", wurzel / "berichte", wurzel / "weg"
        self.belege, self.blatt, self.config = (self.eingabe / n for n in ("belege", "kontoblatt.csv", "config.toml"))
        self.finom: list[Path] = []
        self.belege.mkdir(parents=True)
        self.weg.mkdir()
        self.config.write_text(
            '[archiv]\ntyp = "lokal"\n[erkennung]\nempfaenger = ["Musterfirma"]\n'
            'anschrift = ["Musterstadt", "Erfundener Weg"]\nprivate_karten = ["4321"]\n[datev]\nkontenrahmen = "SKR04"\n'
            + (f"verrechnungskonto = {verrechnungskonto}\n" if verrechnungskonto else "")
            + (f"kursdifferenzkonto = {kursdifferenzkonto}\n" if kursdifferenzkonto else ""), encoding="utf-8")
        if kurse is not None:  # #140: Kursdatei im Daten-Ordner der Messung
            (self.eingabe / "daten").mkdir()
            (self.eingabe / "daten" / "ezb-kurse.csv").write_text(kurse, encoding="utf-8")
        self.blatt.write_bytes(("Kontoblatt erfunden;;;;;;;;;\n" + KOPF + "\n").encode("utf-8-sig"))

    def buche(self, konto, name, nummer, datum, cent, gegen, bu="401", soll=False, text=None):
        """Eine Kontoblattzeile; der Buchungstext ist ohne Angabe die Bezeichnung des Gegenkontos."""
        spalten = (deutsch(cent), "") if soll else ("", deutsch(cent))
        with self.blatt.open("a", encoding="utf-8") as f:
            f.write(";".join([str(konto), name, datum, bu, str(gegen), KONTEN[gegen], text or KONTEN[gegen], nummer,
                              *spalten]) + "\n")

    def lege(self, datei: str, daten: bytes):
        pfad = self.belege / datei
        pfad.parent.mkdir(parents=True, exist_ok=True)
        pfad.write_bytes(daten)

    def rechnung(self, datei, konto, name, nummer, datum, cent, gegen, bu="401", soll=False, zeilen=None, **druck):
        """Beleg und Buchung; `zeilen`: (Cent, Gegenkonto, BU[, Soll]) je Kontoblattzeile statt der einen."""
        self.lege(datei, beleg(name, nummer, datum, cent, **druck))
        for betrag, gk, schluessel, *seite in zeilen or [(cent, gegen, bu, soll)]:
            self.buche(konto, name, nummer, datum, betrag, gk, schluessel, *seite)

    def reihe(self, name, konto, gegen, *centbetraege, bu="401", **druck):
        """Je Betrag eine Rechnung im Monatsabstand ab Januar: ahorn-1.pdf, AHO-101, 05.01.2026 …"""
        wort = name.split()[0]
        for i, cent in enumerate(centbetraege, 1):
            self.rechnung(f"{wort.lower()}-{i}.pdf", konto, name, f"{wort[:3].upper()}-{konto % 100}0{i}",
                          f"05.0{i}.2026", cent, gegen, bu, **druck)

    def zahle(self, konto, name, nummer, datum, cent, eingang=False):
        self.buche(konto, name, nummer, datum, cent, 1840, "", soll=not eingang, text="Zahlung")

    def finom_csv(self, name, *zeilen) -> Path:
        pfad = self.eingabe / name
        with pfad.open("w", encoding="utf-8", newline="") as f:
            csv.writer(f).writerows([["Buchungsdatum", "Auftraggeber/Empfänger", "Verwendungszweck", "Betrag"], *zeilen])
        return pfad

    @property
    def konfig(self) -> config.Konfiguration:
        return config.lade(self.config)

    def messe(self, **anders):
        w = {"belege": self.belege, "blatt": self.blatt, "finom": self.finom, "k": self.konfig, **anders}
        return werkzeug().messe(w["belege"], w["blatt"], w["finom"], w["k"])

    @cached_property
    def ergebnis(self):
        return self.messe()

    def argumente(self, **anders) -> list[str]:
        w = {"belege": self.belege, "kontoblatt": self.blatt, "bericht": self.berichte, "config": self.config, **anders}
        return [x for name, wert in w.items() for x in (f"--{name}", str(wert))]

    @cached_property
    def lauf(self) -> subprocess.CompletedProcess:
        """Der echte Aufruf, einmal je Bestand; `vorher` hält den Stand der Eingaben davor fest."""
        werkzeug()
        self.vorher = stand(self.eingabe)
        return subprocess.run([sys.executable, str(WERKZEUG), *self.argumente()], capture_output=True, text=True,
                              env={**os.environ, "TMPDIR": str(self.weg)})

    @property
    def bericht(self) -> Path:
        assert self.lauf.returncode == 0, self.lauf.stderr
        dateien = list(self.berichte.iterdir())
        assert len(dateien) == 1, dateien
        return dateien[0]


def stand(ordner: Path) -> dict:
    """Jede Datei mit Prüfsumme und Änderungszeit, jeder Ordner mit Änderungszeit."""
    return {str(p.relative_to(ordner)): (p.stat().st_mtime_ns,
                                         hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else "")
            for p in ordner.rglob("*")}


def ursachen(ergebnis, schritt: str, datei: str) -> set[str]:
    return {a.ursache for a in ergebnis.abweichungen if (a.schritt, a.datei) == (schritt, datei)}


def zahlen(ergebnis, schritt: str) -> Counter:
    return Counter(ergebnis.schritte[schritt].zaehler)


# ---- Bestände, je Modul einmal erzeugt ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def grund(tmp_path_factory) -> Bestand:
    """Ahorn: vier gleich gebuchte Rechnungen, drei bezahlt. Birke: drei auf Werbung, die vierte auf Bewirtung; für die
    vierte ist die Historie einheitlich (Vorschlag Werbung, falsch), für die anderen wechselt sie (offen)."""
    b = Bestand(tmp_path_factory.mktemp("grund"))
    b.reihe("Ahorn Papier", 70101, 6815, 11900, 23800, 35700, 4760)
    b.reihe("Birke Druck", 70102, 6600, 5950, 7140, 8330)
    b.rechnung("birke-4.pdf", 70102, "Birke Druck", "BIR-204", "05.04.2026", 9520, 6640)
    for i, cent in enumerate((11900, 23800, 35700), 1):
        b.zahle(70101, "Ahorn Papier", f"AHO-10{i}", f"20.0{i}.2026", cent)
    b.lege("zettel-geheim.pdf", b"%PDF-1.4\nGEHEIMKOPF kein lesbarer Beleg")
    return b


@pytest.fixture(scope="module")
def felder(tmp_path_factory) -> Bestand:
    """Kiefer: einheitliche Historie, dazu je Datei genau eine Angabe, die das Steuerbüro anders gebucht (oder nur anders
    geschrieben) hat. Tanne: zwei Steuersätze, zuletzt andere Teilbeträge. Lorbeer: zuletzt auf zwei Konten geteilt."""
    b = Bestand(tmp_path_factory.mktemp("felder"))
    k = (70106, "Kiefer Möbel")
    b.reihe("Kiefer Möbel", 70106, 6845, 11900, 23800, 35700)
    b.rechnung("kiefer-schluessel-neun.pdf", *k, "KIE-6101", "06.04.2026", 1190, 6845, "9")
    b.lege("kiefer-nummer-gekuerzt.pdf", beleg(k[1], "KIE-6102-ANHANG", "07.04.2026", 2380))
    b.buche(*k, "KIE-6102", "07.04.2026", 2380, 6845)
    b.lege("kiefer-datum.pdf", beleg(k[1], "KIE-6103", "08.04.2026", 3570))
    b.buche(*k, "KIE-6103", "11.04.2026", 3570, 6845)
    b.rechnung("kiefer-richtung.pdf", *k, "KIE-6104", "09.04.2026", 4760, 6845, soll=True)
    b.rechnung("kiefer-betrag.pdf", *k, "KIE-6105", "10.04.2026", 9520, 6845, zeilen=[(11900, 6845, "401")])
    b.rechnung("kiefer-steuer.pdf", *k, "KIE-6106", "12.04.2026", 7140, 6845, "402")
    for i, teile in enumerate(((11900, 5350), (11900, 5350), (11000, 6250)), 1):
        b.rechnung(f"tanne-{i}.pdf", 70107, "Tanne Laden", f"TAN-700{i}", f"13.0{i}.2026", 17250, 6815, steuer=ZWEI_SAETZE,
                   zeilen=[(teile[0], 6815, "401"), (teile[1], 6815, "402")])
    b.reihe("Lorbeer Garten", 70108, 6850, 5950, 7140)
    b.rechnung("lorbeer-3.pdf", 70108, "Lorbeer Garten", "LOR-803", "05.03.2026", 11900, 6850,
               zeilen=[(6000, 6850, "401"), (5900, 6855, "401")])
    return b


@pytest.fixture(scope="module")
def gleich(tmp_path_factory) -> Bestand:
    """Alles wie vom Steuerbüro gebucht: Eiche mit zwei Steuersätzen, Fichte mit einer Gutschrift, Olive ist Kunde."""
    b = Bestand(tmp_path_factory.mktemp("gleich"))
    for i in (1, 2, 3):
        b.rechnung(f"eiche-{i}.pdf", 70104, "Eiche Büro", f"EIC-400{i}", f"04.0{i}.2026", 17250, 6815, steuer=ZWEI_SAETZE,
                   zeilen=[(11900, 6815, "401"), (5350, 6815, "402")])
        b.rechnung(f"olive-{i}.pdf", 10001, "Olive Kundin", f"OLI-900{i}", f"14.0{i}.2026", 50000 * i, 4120, "", soll=True,
                   steuer=("steuerfrei",))
    b.reihe("Fichte Handel", 70105, 5200, 11900, 23800, 35700)
    b.rechnung("fichte-gutschrift.pdf", 70105, "Fichte Handel", "FIC-5104", "20.03.2026", 5950, 5200, soll=True,
               titel="Gutschrift")
    return b


def sonderfaelle(ordner: Path, **konfig) -> Bestand:
    """Je Lieferant drei gewöhnliche Rechnungen und der Sonderfall; alle beim Lieferanten gebucht. Rose bucht nur § 13b."""
    b = Bestand(ordner, **konfig)
    b.reihe("Kirsche Bistro", 70111, 6640, 2380, 3570, 4760)
    b.rechnung("kirsche-bar.pdf", 70111, "Kirsche Bistro", "KIR-1104", "10.04.2026", 5950, 6640,
               zusatz=("Zahlungsart: Bar",))
    b.reihe("Pflaume Shop", 70112, 6815, 1190, 7140, 8330)
    b.rechnung("pflaume-karte.pdf", 70112, "Pflaume Shop", "PFL-1204", "11.04.2026", 9520, 6815,
               zusatz=("Bezahlt mit Karte **** 4321",))
    b.reihe("Quitte Cloud", 70113, 6837, 10710, 13090, 14280)
    b.rechnung("quitte-dollar.pdf", 70113, "Quitte Cloud", "QUI-1304", "12.04.2026", 15470, 6837, waehrung="USD",
               zeilen=[(14000, 6837, "401")])
    b.reihe("Rose Hosting", 70114, 6837, 1500, 2500, 3500, bu="511", steuer=NUR_13B)
    return b


@pytest.fixture(scope="module")
def sonder(tmp_path_factory) -> Bestand:
    return sonderfaelle(tmp_path_factory.mktemp("sonder"))


@pytest.fixture(scope="module")
def zahlungen(tmp_path_factory) -> Bestand:
    """Ahorn und Birke bezahlt, Fichte erstattet eine Gutschrift (Eingang). „KLM“ ist der Kurzname von Kastanie: Der Beleg
    nennt ihn nicht, zuordenbar wäre die Zahlung nur über die Rechnungsnummer."""
    b = Bestand(tmp_path_factory.mktemp("zahlungen"))
    b.rechnung("ahorn.pdf", 70101, "Ahorn Papier", "AHO-1001", "05.03.2026", 11900, 6815)
    b.zahle(70101, "Ahorn Papier", "AHO-1001", "20.03.2026", 11900)
    b.rechnung("birke.pdf", 70102, "Birke Druck", "BIR-2001", "06.03.2026", 23800, 6600)
    b.zahle(70102, "Birke Druck", "BIR-2001", "24.03.2026", 23800)
    b.rechnung("fichte.pdf", 70105, "Fichte Handel", "FIC-5001", "07.03.2026", 5950, 5200, soll=True, titel="Gutschrift")
    b.zahle(70105, "Fichte Handel", "FIC-5001", "26.03.2026", 5950, eingang=True)
    b.lege("kastanie.pdf", beleg("Kastanie Labor", "KAS-6001", "08.03.2026", 8330))
    b.buche(70109, "KLM", "KAS-6001", "08.03.2026", 8330, 6845)
    b.zahle(70109, "KLM", "KAS-6001", "02.04.2026", 8330)
    b.export = [["20.03.2026 10:15:00", "Ahorn Papier GmbH", "Rechnung", "-119.00"],
                ["25.03.2026 08:00:00", "Birke Druck GmbH", "Rechnung", "-238.00"],
                ["26.03.2026 09:30:00", "Fichte Handel GmbH", "Erstattung", "59.50"],
                ["28.03.2026 12:00:00", "Nirgends Laden", "Einkauf ohne Beleg", "-12.00"]]
    b.finom_datei = b.finom_csv("finom.csv", *b.export)
    return b


@pytest.fixture(scope="module")
def verwechselt(tmp_path_factory) -> Bestand:
    """Bezahlt wird Buches alte Rechnung (87 Tage her, kein Kandidat); BuHa nimmt die neue mit gleichem Betrag."""
    b = Bestand(tmp_path_factory.mktemp("verwechselt"))
    b.rechnung("buche-alt.pdf", 70110, "Buche Technik", "BUC-1001", "02.01.2026", 4760, 6845)
    b.rechnung("buche-neu.pdf", 70110, "Buche Technik", "BUC-1002", "20.03.2026", 4760, 6845)
    b.zahle(70110, "Buche Technik", "BUC-1001", "30.03.2026", 4760)
    b.finom_datei = b.finom_csv("finom.csv", ["30.03.2026 08:00:00", "Buche Technik GmbH", "Rechnung", "-47.60"])
    return b


# ---- AC-1: ein Lauf, fünf Schritte -------------------------------------------------------------------------------

def tabelle(bericht: str) -> dict[str, list[str]]:
    """Schritt → [Ziel, Quote, Abdeckung, Urteil] aus der Übersicht des Berichts (Markdown-Tabelle mit fünf Spalten)."""
    zeilen = [[z.strip() for z in zeile.strip().strip("|").split("|")] for zeile in bericht.splitlines()
              if zeile.startswith("|")]
    return {z[0]: z[1:] for z in zeilen if len(z) == 5 and z[0] in SCHRITTE}


def test_ac1_ein_lauf_alle_schritte_mit_ziel_quote_abdeckung_urteil(grund):
    """AC-1: Ausgang 0 trotz verfehlter Ziele; der Bericht nennt je Schritt Ziel, Quote, Abdeckung und Urteil."""
    assert grund.lauf.returncode == 0, grund.lauf.stderr
    schritte = tabelle(grund.bericht.read_text(encoding="utf-8"))
    assert tuple(schritte) == SCHRITTE
    assert {s: z[1:] for s, z in schritte.items()} == {
        "Auslesen": ["100,0 %", "100,0 %", "erreicht"],
        "Zuordnen": ["100,0 %", "100,0 %", "nicht belegbar (Näherung: erreicht)"],
        VORSCHLAG: ["80,0 %", "62,5 %", "nicht erreicht"],
        "Hinweistext": ["100,0 %", "87,5 %", "erreicht"],
        PAKET: ["80,0 %", "62,5 %", "nicht erreicht"]}
    for schritt, (ziel, *_) in schritte.items():
        assert ("98" if schritt == "Zuordnen" else "95") in ziel, schritt


def test_ac1_bericht_nennt_programmstand_handarbeit_und_abweichungen_mit_werten(grund):
    """AC-1: Commit, der Hinweis „ohne Handarbeit“ und je Abweichung Ursache, Dateiname und beide Werte."""
    assert re.fullmatch(r"gesamtpruefung-\S+\.md", grund.bericht.name)
    text = grund.bericht.read_text(encoding="utf-8")
    commit = subprocess.run(["git", "-C", str(WURZEL), "rev-parse", "--short=7", "HEAD"], capture_output=True, text=True,
                            check=True).stdout.strip()
    assert commit in text and "ohne Handarbeit" in text
    zeilen = [z for z in text.splitlines() if "birke-4.pdf" in z and "6600" in z and "6640" in z]
    assert zeilen and "Gegenkonto" in text
    assert any("birke-1.pdf" in z for z in text.splitlines())  # offen, mit Grund


def test_ac1_vorgaben_ohne_argumente(zahlungen, tmp_path):
    """AC-1: ohne Argumente gelten daten/, config.toml, ~/messungen und alle CSV in ~/messungen/finom."""
    werkzeug()
    arbeit, heim = tmp_path / "arbeit", tmp_path / "heim"
    (arbeit / "daten" / "datev-2026" / "belege").mkdir(parents=True)
    for p in zahlungen.belege.iterdir():
        (arbeit / "daten" / "datev-2026" / "belege" / p.name).write_bytes(p.read_bytes())
    (arbeit / "daten" / "kontoblatt.csv").write_bytes(zahlungen.blatt.read_bytes())
    (arbeit / "config.toml").write_bytes(zahlungen.config.read_bytes())
    (heim / "messungen" / "finom").mkdir(parents=True)
    (heim / "messungen" / "finom" / "auszug.csv").write_bytes(zahlungen.finom_datei.read_bytes())
    erg = subprocess.run([sys.executable, str(WERKZEUG)], cwd=arbeit, capture_output=True, text=True,
                         env={**os.environ, "HOME": str(heim)})
    assert erg.returncode == 0, erg.stderr
    berichte = list((heim / "messungen").glob("gesamtpruefung-*.md"))
    assert len(berichte) == 1
    text = berichte[0].read_text(encoding="utf-8")
    assert tabelle(text)["Zuordnen"][3] == "erreicht"
    assert "Lücke" in text and any("2026-04" in z and "1" in z.replace("2026-04", "") for z in text.splitlines())


# ---- AC-2: Ordner und ZIP ----------------------------------------------------------------------------------------

def test_ac2_ordner_und_zip_gleich_doppelte_datei_einmal(tmp_path):
    """AC-2: gleiche Ergebnisse; Doppeltes zählt einmal, Verstecktes nie, gleiche Namen in Unterordnern je für sich."""
    b = Bestand(tmp_path / "b")
    b.reihe("Ahorn Papier", 70101, 6815, 11900, 23800)
    b.rechnung("unter/ahorn-1.pdf", 70101, "Ahorn Papier", "AHO-1003", "05.03.2026", 35700, 6815)
    b.lege("unter/zz-kopie.pdf", (b.belege / "ahorn-1.pdf").read_bytes())
    b.lege(".versteckt.pdf", beleg("Ulme Kram", "ULM-1", "05.03.2026", 500))
    archiv = tmp_path / "belege.zip"
    with zipfile.ZipFile(archiv, "w") as z:
        for p in sorted((p for p in b.belege.rglob("*") if p.is_file()), reverse=True):  # Reihenfolge darf nichts ändern
            z.write(p, p.relative_to(b.belege).as_posix())
        z.writestr("__MACOSX/ahorn-1.pdf", b"Beiwerk")
    aus_ordner, aus_zip = b.ergebnis, b.messe(belege=archiv)
    assert aus_ordner.belege == 3
    assert zahlen(aus_ordner, PAKET) == Counter(richtig=3)
    assert sum(aus_ordner.ohne_buchung.values()) == 0
    assert aus_zip == aus_ordner


def test_ac2_zip_mit_gleichem_namen_und_verschiedenem_inhalt(tmp_path):
    """AC-2: Ein ZIP darf denselben Namen zweimal enthalten; bei verschiedenem Inhalt zählen beide, eindeutig benannt."""
    b = Bestand(tmp_path / "b")
    b.reihe("Ahorn Papier", 70101, 6815, 11900, 23800, 35700)
    archiv = tmp_path / "belege.zip"
    with zipfile.ZipFile(archiv, "w") as z, warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)  # zipfile warnt vor dem doppelten Namen
        for name in ("ahorn-1.pdf", "ahorn-2.pdf", "ahorn-3.pdf", "ahorn-1.pdf"):
            z.writestr("unter/beleg.pdf", (b.belege / name).read_bytes())
    e = b.messe(belege=archiv)
    assert e.belege == 3 and zahlen(e, PAKET) == Counter(richtig=3)
    assert sorted(werkzeug().lies_dateien(archiv)) == ["unter/beleg (2).pdf", "unter/beleg (3).pdf", "unter/beleg.pdf"]


# ---- AC-3 und „Wie im Betrieb“: der Vorschlag --------------------------------------------------------------------

def test_ac3_lieferant_mit_geteilter_einziger_rechnung_ist_unbekannt(tmp_path):
    """AC-3: Keine der beiden eigenen Zeilen wird mitgelernt. Der eigene Ort in jedem Beleg macht auch die „Stadtwerke
    Musterstadt“ nicht zum Lieferanten (eigene Anschrift wie in `cmd_kontieren`)."""
    b = Bestand(tmp_path)
    b.reihe("Ahorn Papier", 70101, 6815, 11900, 23800, 35700)
    b.reihe("Stadtwerke Musterstadt", 70199, 6850, 4760, 5950)
    b.rechnung("zeder.pdf", 70103, "Zeder Kabel", "ZED-3001", "09.03.2026", 17850, 6845,
               zeilen=[(11900, 6845, "401"), (5950, 6815, "401")])
    assert "Lieferant unbekannt" in b.ergebnis.offen[VORSCHLAG]["zeder.pdf"]
    assert zahlen(b.ergebnis, VORSCHLAG)["falsch"] == 0


def test_vorschlag_nutzt_aufwandskonten_des_kontenrahmens(tmp_path):
    """Wie im Betrieb: 4930 ist nur im SKR03 ein Aufwandskonto; dort sind über 800 € netto ein mögliches Anlagegut."""
    b = Bestand(tmp_path)
    b.reihe("Ahorn Papier", 70101, 4930, 119000, steuer=("Nettobetrag 1.000,00", "MwSt 19 % 190,00"))
    b.rechnung("ahorn-2.pdf", 70101, "Ahorn Papier", "AHO-1002", "05.02.2026", 238000, 4930,
               steuer=("Nettobetrag 2.000,00", "MwSt 19 % 380,00"))
    b.rechnung("ahorn-3.pdf", 70101, "Ahorn Papier", "AHO-1003", "05.03.2026", 357000, 4930,
               steuer=("Nettobetrag 3.000,00", "MwSt 19 % 570,00"))
    assert zahlen(b.ergebnis, VORSCHLAG) == Counter(richtig=3)
    skr03 = b.konfig
    skr03.datev.kontenrahmen = "SKR03"
    e = b.messe(k=skr03)
    assert zahlen(e, VORSCHLAG) == Counter(offen=3)
    assert all("Anlagegut" in grund for grund in e.offen[VORSCHLAG].values())


def test_65_vorschlag_kennt_den_firmennamen(tmp_path):
    """Die Belege lauten auf „Musterfirma GmbH“ (ADR-0019); ohne Eintrag in der Konfiguration ändert sich nichts (AC-6)."""
    b = Bestand(tmp_path)
    b.reihe("Ahorn Papier", 70101, 6815, 59500, 59500, 59500)
    assert zahlen(b.ergebnis, VORSCHLAG) == Counter(richtig=3)
    vorher = b.config.read_text(encoding="utf-8")  # endet im Abschnitt [datev]
    b.config.write_text(vorher + 'mandantenname = "Musterfirma GmbH"\n', encoding="utf-8")
    assert zahlen(b.messe(), VORSCHLAG) == Counter(richtig=3)
    b.config.write_text(vorher + 'mandantenname = "Andere Handel GmbH"\n', encoding="utf-8")
    e = b.messe()
    assert zahlen(e, VORSCHLAG) == Counter(offen=3)
    assert set(e.offen[VORSCHLAG].values()) == {"nicht auf die Firma ausgestellt"}


def test_vorschlag_abweichungen_tragen_eine_ursache(felder):
    """Verglichen werden Konto, Gegenkonto und Schlüssel; eine nicht erkannte Aufteilung ist eine eigene Ursache."""
    e = felder.ergebnis
    assert zahlen(e, VORSCHLAG) == Counter(richtig=11, falsch=2, offen=2)
    assert ursachen(e, VORSCHLAG, "kiefer-steuer.pdf") == {"Schlüssel"}
    assert ["Aufteilung" in u for u in ursachen(e, VORSCHLAG, "lorbeer-3.pdf")] == [True]
    assert set(e.offen[VORSCHLAG]) == {"lorbeer-1.pdf", "lorbeer-2.pdf"}


# ---- AC-4: Paketvergleich ----------------------------------------------------------------------------------------

def test_ac4_paket_richtig_falsch_mit_ursache_gegenkonto_und_offen(grund):
    """AC-4: wie vorgeschlagen gebucht zählt richtig, anderes Gegenkonto falsch, unsicher offen statt falsch."""
    e = grund.ergebnis
    assert zahlen(e, PAKET) == Counter(richtig=4, falsch=1, offen=3)
    assert e.schritte[PAKET].quote == pytest.approx(4 / 5) and e.schritte[PAKET].abdeckung == pytest.approx(5 / 8)
    assert [(a.datei, a.ursache) for a in e.abweichungen if a.schritt == PAKET] == [("birke-4.pdf", "Gegenkonto")]
    assert e.offen[PAKET] == {f"birke-{i}.pdf": "unsicher" for i in (1, 2, 3)}


@pytest.mark.parametrize("datei, erwartet", [
    ("kiefer-1.pdf", set()), ("kiefer-schluessel-neun.pdf", set()), ("kiefer-nummer-gekuerzt.pdf", set()),
    ("kiefer-datum.pdf", {"Datum"}), ("kiefer-richtung.pdf", {"Soll/Haben"}), ("kiefer-betrag.pdf", {"Betrag"}),
    ("kiefer-steuer.pdf", {"Schlüssel"}), ("tanne-1.pdf", set()), ("tanne-3.pdf", {"Betrag"})])
def test_ac4_je_abweichender_angabe_genau_eine_ursache(felder, datei, erwartet):
    """AC-4: 9 und 401 sind derselbe Schlüssel, ein gekürztes Belegfeld 1 zählt als gleich; alles andere fällt auf."""
    assert ursachen(felder.ergebnis, PAKET, datei) == erwartet
    assert datei not in felder.ergebnis.offen[PAKET]


def test_ac4_aufteilung_auf_zwei_konten_ist_eigene_ursache(felder):
    """AC-4: Das Steuerbüro teilt auf zwei Gegenkonten, BuHa nicht: eine Ursache statt je Spalte eine."""
    e = felder.ergebnis
    assert ["Aufteilung" in u for u in ursachen(e, PAKET, "lorbeer-3.pdf")] == [True]
    assert zahlen(e, PAKET) == Counter(richtig=7, falsch=6, offen=2)


def test_ac4_anderes_belegfeld_ist_eine_abweichung(tmp_path):
    """AC-4: Die Rechnung passt über Betrag, Name und Datum, das Steuerbüro hat aber eine andere Nummer gebucht."""
    b = Bestand(tmp_path)
    b.reihe("Ahorn Papier", 70101, 6815, 11900, 23800, 35700)
    b.lege("ahorn-4.pdf", beleg("Ahorn Papier", "AHO-1004", "05.04.2026", 4760))
    b.buche(70101, "Ahorn Papier", "SAMMEL-77", "05.04.2026", 4760, 6815)
    assert ursachen(b.ergebnis, PAKET, "ahorn-4.pdf") == {"Belegfeld 1"}
    assert zahlen(b.ergebnis, PAKET) == Counter(richtig=3, falsch=1)


# ---- AC-5: Gutschrift und zwei Steuersätze -----------------------------------------------------------------------

def test_ac5_gutschrift_zwei_steuersaetze_und_kunde_stimmen_ueberein(gleich):
    """AC-5: Soll/Haben-Richtung und alle Teilzeilen stimmen; beide stehen in ihrer Gruppe."""
    e = gleich.ergebnis
    assert zahlen(e, PAKET) == Counter(richtig=10), (e.offen[PAKET], [(a.datei, a.ursache) for a in e.abweichungen])
    assert e.schritte[PAKET].urteil == "erreicht"
    for schritt in (VORSCHLAG, PAKET):
        gruppen = e.gruppen[schritt]
        assert gruppen["Gutschrift"].faelle == {"fichte-gutschrift.pdf": "richtig"}
        assert gruppen["mehrere Steuersätze"].faelle == {f"eiche-{i}.pdf": "richtig" for i in (1, 2, 3)}
        assert gruppen["Gutschrift"].urteil == gruppen["mehrere Steuersätze"].urteil == "ohne Abweichung"
        assert gruppen["Barbeleg"].faelle == {} and gruppen["Barbeleg"].urteil == "nicht belegbar"


def test_ac5_gruppen_folgen_auch_dem_kontoblatt(felder):
    """AC-5: Was nur das Steuerbüro als Gutschrift bucht, steht trotzdem in der Gruppe, mit seiner Abweichung."""
    gruppe = felder.ergebnis.gruppen[PAKET]["Gutschrift"]
    assert gruppe.faelle == {"kiefer-richtung.pdf": "falsch"} and gruppe.urteil == "mit Abweichung"


# ---- AC-6: Zuordnen mit und ohne Finom-CSV -----------------------------------------------------------------------

def test_ac6_ohne_csv_naeherung_ohne_belegfeld(zahlungen, verwechselt):
    """AC-6: Bankzeilen als Zahlungen, Eingang und Ausgang richtig herum. Die Zahlung an „KLM“ bleibt offen: Nur über
    Belegfeld 1 wäre sie zuordenbar, und das ist die Wahrheit."""
    e = zahlungen.ergebnis
    assert zahlen(e, "Zuordnen") == Counter(richtig=3, offen=1)
    assert e.schritte["Zuordnen"].abdeckung == pytest.approx(3 / 4)
    assert e.schritte["Zuordnen"].urteil == "nicht belegbar (Näherung: erreicht)"
    assert not e.luecken
    assert zahlen(verwechselt.ergebnis, "Zuordnen") == Counter(falsch=1)
    assert verwechselt.ergebnis.schritte["Zuordnen"].urteil == "nicht belegbar (Näherung: nicht erreicht)"


def test_ac6_mit_csv_urteil_und_luecken_je_monat(zahlungen, verwechselt):
    """AC-6: mit Export „erreicht“ oder „nicht erreicht“; die Bankzeile vom April fehlt im Export und ist eine Lücke.
    Zahlungen ohne bekannte Rechnung zählen nicht mit."""
    e = zahlungen.messe(finom=[zahlungen.finom_datei])
    assert zahlen(e, "Zuordnen") == Counter(richtig=3) and e.schritte["Zuordnen"].urteil == "erreicht"
    assert e.luecken == Counter({"2026-04": 1})
    e = verwechselt.messe(finom=[verwechselt.finom_datei])
    assert e.schritte["Zuordnen"].urteil == "nicht erreicht" and not e.luecken
    assert any(a.schritt == "Zuordnen" and a.ursache for a in e.abweichungen)


def eiche(ordner: Path, *rechnungen: tuple, ohne_beleg=()) -> Bestand:
    """Rechnungen von Eiche als (Nummer, Datum, Cent), Belege heißen wie die Nummer; `ohne_beleg`: nur gebucht."""
    b = Bestand(ordner)
    for nummer, datum, cent in rechnungen:
        b.rechnung(f"{nummer}.pdf", 70104, "Eiche Büro", nummer, datum, cent, 6815)
    for nummer, datum, cent in ohne_beleg:
        b.buche(70104, "Eiche Büro", nummer, datum, cent, 6815)
    return b


A, B, ALT, NEU = (("EIC-4001", "02.03.2026", 3000), ("EIC-4002", "04.03.2026", 2000), ("EIC-4003", "02.01.2026", 5000),
                  ("EIC-4004", "06.03.2026", 5000))


@pytest.mark.parametrize("rechnungen, bezahlt, erwartet, zugeordnet", [
    ((A, B), "EIC-4001", Counter(richtig=1), None),  # beide Rechnungen, und BuHa nimmt beide
    ((A, B, ALT), "EIC-4003", Counter(falsch=1), "EIC-4001.pdf, EIC-4002.pdf"),  # bezahlt ist die alte allein
    ((A, B, NEU), "EIC-4001", Counter(falsch=1), "EIC-4004.pdf")])  # bezahlt sind beide, BuHa nimmt die einzelne
@pytest.mark.parametrize("mit_csv", [False, True])
def test_ac6_sammelzahlung_zaehlt_genau_einmal(rechnungen, bezahlt, erwartet, zugeordnet, mit_csv, tmp_path):
    """AC-6: Eine Zahlung über 50,00 zählt einmal, richtig nur mit genau den bezahlten Belegen."""
    b = eiche(tmp_path, *rechnungen)
    b.zahle(70104, "Eiche Büro", bezahlt, "24.03.2026", 5000)
    if mit_csv:
        b.finom = [b.finom_csv("finom.csv", ["24.03.2026 08:00:00", "Eiche Büro GmbH", "Zahlung", "-50.00"])]
    e = b.ergebnis
    assert zahlen(e, "Zuordnen") == erwartet and e.schritte["Zuordnen"].abdeckung == 1
    abweichungen = [a for a in e.abweichungen if a.schritt == "Zuordnen"]
    assert len(abweichungen) == erwartet["falsch"]
    assert all(zugeordnet in a.werte and bezahlt in a.datei for a in abweichungen)


def test_ac6_teilzahlungen_zaehlen_je_zahlung(tmp_path):
    """AC-6: Zwei Raten einer Rechnung, der Zweck nennt ihre Nummer: beide richtig."""
    b = eiche(tmp_path, ("EIC-4001", "02.03.2026", 10000))
    b.zahle(70104, "Eiche Büro", "EIC-4001", "10.03.2026", 4000)
    b.zahle(70104, "Eiche Büro", "EIC-4001", "24.03.2026", 6000)
    b.finom = [b.finom_csv("finom.csv", ["10.03.2026 08:00:00", "Eiche Büro GmbH", "Rate EIC-4001", "-40.00"],
                           ["24.03.2026 08:00:00", "Eiche Büro GmbH", "Rate EIC-4001", "-60.00"])]
    assert zahlen(b.ergebnis, "Zuordnen") == Counter(richtig=2)


def test_ac6_zahlung_hoeher_als_die_genannte_rechnung_hat_keine_wahrheit(tmp_path):
    """AC-6: 50,00 zur Nummer einer Rechnung über 30,00: Welche Belege noch bezahlt sind, ist unbekannt."""
    b = eiche(tmp_path, A, ohne_beleg=[B])
    b.zahle(70104, "Eiche Büro", "EIC-4001", "24.03.2026", 5000)
    assert zahlen(b.ergebnis, "Zuordnen") == Counter()
    assert b.ergebnis.schritte["Zuordnen"].urteil == "nicht belegbar"


def _zuordnen_offen(e) -> dict[str, str]:
    return e.offen["Zuordnen"]


def test_88_zahlung_hoeher_als_genannte_rechnung_steht_im_bericht(tmp_path):
    """#88 (1): Ohne Wahrheit, aber nicht still verworfen: die Zahlung steht mit Grund unter „offen“; Zähler bleiben."""
    b = eiche(tmp_path, A, ohne_beleg=[B])
    b.zahle(70104, "Eiche Büro", "EIC-4001", "24.03.2026", 5000)
    e = b.ergebnis
    assert zahlen(e, "Zuordnen") == Counter()
    assert [g for g in _zuordnen_offen(e).values()] == ["Zahlung höher als die genannte Rechnung, keine eindeutige Sammelzahlung"]
    assert "Offen Zuordnen: Zahlung höher als die genannte Rechnung" in werkzeug()._bericht(e)


def test_88_sammelzahlung_ohne_die_genannte_rechnung_ersetzt_sie_nicht(tmp_path):
    """#88 (2): Genannt ist die Rechnung über 60,00, die Summe 50,00 passt auf zwei andere: keine Wahrheit, aber sichtbar."""
    b = eiche(tmp_path, A, B, ("EIC-4005", "06.03.2026", 6000))
    b.zahle(70104, "Eiche Büro", "EIC-4005", "24.03.2026", 5000)
    e = b.ergebnis
    assert zahlen(e, "Zuordnen") == Counter()
    assert list(_zuordnen_offen(e).values()) == ["Sammelzahlung enthält die genannte Rechnung nicht"]


def test_88_ueberlappende_exporte_zaehlen_gleiche_zeilen_einmal(tmp_path):
    """#88 (3): Dieselbe Zeile in zwei Exporten ist eine Zahlung, die Wahrheit bleibt; zwei gleiche in einer Datei sind zwei."""
    b = eiche(tmp_path, A, B)
    b.zahle(70104, "Eiche Büro", "EIC-4001", "24.03.2026", 3000)
    zeile = ["24.03.2026 08:00:00", "Eiche Büro GmbH", "Zahlung", "-30.00"]
    b.finom = [b.finom_csv("eins.csv", zeile), b.finom_csv("zwei.csv", zeile)]
    e = b.ergebnis
    assert zahlen(e, "Zuordnen") == Counter(richtig=1) and not _zuordnen_offen(e)
    b2 = eiche(tmp_path / "zwei", A, B)
    b2.finom = [b2.finom_csv("drei.csv", zeile, zeile)]
    assert len(importlib.import_module("zuordnung_messen").finom_zeilen(b2.finom)) == 2


# ---- AC-7 und fehlende Eingaben: Ausgang 1 -----------------------------------------------------------------------

def _nicht_messen(monkeypatch):
    def gerufen(*_, **__):
        pytest.fail("trotz gesperrtem Berichtsordner gemessen")  # kein Exception-Kind: main fängt es nicht ab
    monkeypatch.setattr(werkzeug(), "messe", gerufen)


@pytest.mark.parametrize("art", ["repo", "worktree", "daten", "verweis", "daten-ist-verweis"])
def test_ac7_berichtsordner_im_repo_oder_unter_daten(grund, art, tmp_path, monkeypatch, capsys):
    """AC-7: Ausgang 1 mit Meldung, ohne zu messen und ohne eine Datei; auch hinter einem Verweis und im Worktree (dort
    ist .git eine Datei)."""
    _nicht_messen(monkeypatch)
    ziel = tmp_path / ("daten" if art == "daten" else "repo")
    ziel.mkdir()
    if art == "worktree":
        (ziel / ".git").write_text("gitdir: anderswo\n")
    elif art in ("repo", "verweis"):
        (ziel / ".git").mkdir()
    if art == "verweis":
        (ziel / "tief").mkdir()  # .git liegt über dem Ziel und ist durch den Verweis hindurch nicht zu sehen
        (tmp_path / "harmlos").symlink_to(ziel / "tief")
    ordner = tmp_path / "harmlos" if art == "verweis" else ziel
    if art == "daten-ist-verweis":  # der Name verschwindet beim Auflösen, die Sperre gilt trotzdem
        (tmp_path / "anderswo").mkdir()
        ordner = tmp_path / "projekt" / "daten"
        ordner.parent.mkdir()
        ordner.symlink_to(tmp_path / "anderswo")
    vorher = stand(tmp_path)
    bericht = ordner / "unter" / "berichte"
    assert werkzeug().main(grund.argumente(bericht=bericht)) == 1
    aus = capsys.readouterr()
    assert aus.err.strip() and "Traceback" not in aus.err and not aus.out.strip()
    assert stand(tmp_path) == vorher


@pytest.mark.parametrize("fehlt", ["belege", "kontoblatt", "config"])
def test_fehlende_eingabe_ausgang_1_ohne_bericht(grund, fehlt, tmp_path, capsys):
    argumente = grund.argumente(**{fehlt: tmp_path / "gibt-es-nicht", "bericht": tmp_path / "berichte"})
    assert werkzeug().main(argumente) == 1
    aus = capsys.readouterr()
    assert aus.err.strip() and "Traceback" not in aus.err
    assert not list(tmp_path.rglob("*.md"))


def test_unlesbares_kontoblatt_meldet_keine_zellwerte(grund, tmp_path, capsys):
    blatt = tmp_path / "blatt.csv"
    zeile = "7010X;Ahorn Papier;05.01.2026;401;6815;Bürobedarf;Papier;AHO-1;;1,00"
    blatt.write_bytes(f"{KOPF}\n{zeile}\n".encode("utf-8-sig"))
    assert werkzeug().main(grund.argumente(kontoblatt=blatt, bericht=tmp_path / "berichte")) == 1
    aus = capsys.readouterr()
    assert aus.err.strip() and "Traceback" not in aus.err
    for geheim in ("7010X", "Ahorn", "AHO-1"):
        assert geheim not in aus.err + aus.out


# ---- AC-8: Bildschirm und Rechte ---------------------------------------------------------------------------------

@pytest.mark.parametrize("name", ["grund", "sonder"])
def test_ac8_bildschirm_nur_urteile_und_pfad(name, request):
    """AC-8: keine Zahlen, Dateinamen, Lieferanten oder Beträge, auch nicht auf stderr (dort warnt der PDF-Leser)."""
    b = request.getfixturevalue(name)
    bericht = str(b.bericht)
    assert bericht in b.lauf.stdout
    rest = b.lauf.stdout.replace(bericht, "")
    for schritt in SCHRITTE:
        assert any(schritt in z and re.search("erreicht|nicht belegbar", z) for z in rest.splitlines()), schritt
    for gruppe in GRUPPEN:
        assert any(gruppe in z and re.search("ohne Abweichung|mit Abweichung|nicht belegbar", z) for z in rest.splitlines())
    alles = rest + b.lauf.stderr
    assert not re.search(r"\d", alles.replace("§ 13b", "")), alles
    woerter = {w for p in b.belege.iterdir() for w in (p.name, p.stem)} | {"GEHEIMKOPF", "Musterfirma", "Musterstadt"}
    for z in csv.reader(io.StringIO(b.blatt.read_text(encoding="utf-8-sig")), delimiter=";"):
        if z[0].isdigit():
            woerter |= {z[1], *z[1].split(), z[5], z[7]}
    for geheim in woerter:
        assert geheim.lower() not in alles.lower(), geheim


def test_ac8_bericht_600_neuer_ordner_700(grund):
    """AC-8: Nur der Besitzer liest den Bericht."""
    assert stat.S_IMODE(grund.bericht.stat().st_mode) == 0o600
    assert stat.S_IMODE(grund.berichte.stat().st_mode) == 0o700


# ---- AC-9: Eingaben unverändert, kein Wegwerfordner ---------------------------------------------------------------

def test_ac9_eingaben_unveraendert_und_nichts_bleibt_liegen(grund):
    """AC-9: nach einem Lauf dieselben Dateien, Prüfsummen und Zeiten; neu ist genau der eine Bericht."""
    assert grund.bericht.is_file()
    assert stand(grund.eingabe) == grund.vorher
    assert list(grund.weg.iterdir()) == []


@pytest.mark.parametrize("abbruch", ["fehler", "SIGTERM", "SIGHUP"])
def test_ac9_abbruch_raeumt_den_wegwerfordner_weg(grund, abbruch, tmp_path, monkeypatch, capsys):
    """AC-9: Bricht das Paket ab (Fehler oder Beenden von außen), bleiben weder Ordner noch Bericht; die Meldung nennt
    nichts aus dem Bestand."""
    haupt = werkzeug().main
    weg = tmp_path / "weg"
    weg.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(weg))
    vorher, gesehen = stand(grund.eingabe), []

    def bricht_ab(speicher, *_, **__):
        gesehen.append(weg in speicher.pfad.parents and speicher.pfad.is_file())
        if abbruch != "fehler":
            os.kill(os.getpid(), getattr(signal, abbruch))
        raise RuntimeError("Ahorn Papier 119,00")

    def ohne_behandlung(*_):
        pytest.fail(f"{abbruch} nicht abgefangen: im Betrieb bliebe der Wegwerfordner liegen")

    monkeypatch.setattr(buchungen.Speicher, "gebuchte", bricht_ab)
    alt = {s: signal.signal(s, ohne_behandlung) for s in (signal.SIGTERM, signal.SIGHUP)}
    try:
        ausgang = haupt(grund.argumente(bericht=tmp_path / "berichte"))
    except SystemExit as ende:
        ausgang = ende.code
    finally:
        danach = {s: signal.signal(s, vorgabe) for s, vorgabe in alt.items()}
    assert set(danach.values()) == {ohne_behandlung}  # main stellt die alte Behandlung wieder her
    assert gesehen == [True] and ausgang not in (0, None)
    assert list(weg.iterdir()) == [] and not list(tmp_path.rglob("*.md"))
    assert stand(grund.eingabe) == vorher
    aus = capsys.readouterr()
    assert "Ahorn" not in aus.err + aus.out and "Traceback" not in aus.err


def test_unter_nohup_bleibt_sighup_ignoriert(grund, tmp_path, monkeypatch):
    """Ein mit nohup gestarteter Lauf darf beim Abmelden nicht abbrechen."""
    gesehen, haupt = [], werkzeug().main
    monkeypatch.setattr(werkzeug(), "messe", lambda *_: gesehen.append(signal.getsignal(signal.SIGHUP)))
    alt = signal.signal(signal.SIGHUP, signal.SIG_IGN)
    try:
        haupt(grund.argumente(bericht=tmp_path / "berichte"))
    finally:
        signal.signal(signal.SIGHUP, alt)
    assert gesehen == [signal.SIG_IGN]


# ---- AC-11: Sonderfälle ------------------------------------------------------------------------------------------

PRIVAT = "privat bezahlt: Verrechnungskonto statt Lieferant"


def test_ac11_sonderfaelle_im_paket(sonder):
    """AC-11: Barbeleg gegen das Verrechnungskonto (Abweichung), private Karte und Fremdwährung offen, § 13b richtig."""
    e = sonder.ergebnis
    assert [(a.datei, a.ursache) for a in e.abweichungen if a.schritt == PAKET] == [("kirsche-bar.pdf", PRIVAT)]
    assert e.offen[PAKET] == {"pflaume-karte.pdf": "mit privater Karte bezahlt",
                              "quitte-dollar.pdf": "Fremdwährung ohne Euro-Betrag"}
    assert zahlen(e, PAKET) == Counter(richtig=12, falsch=1, offen=2)
    gruppen = e.gruppen[PAKET]
    assert {g: (gruppen[g].faelle, gruppen[g].urteil) for g in GRUPPEN} == {
        "Barbeleg": ({"kirsche-bar.pdf": "falsch"}, "mit Abweichung"),
        "privat bezahlt": ({"kirsche-bar.pdf": "falsch", "pflaume-karte.pdf": "offen"}, "mit Abweichung"),
        "Gutschrift": ({}, "nicht belegbar"),
        "Fremdwährung": ({"quitte-dollar.pdf": "offen"}, "ohne Abweichung (alle offen)"),
        "§ 13b": ({f"rose-{i}.pdf": "richtig" for i in (1, 2, 3)}, "ohne Abweichung"),
        "mehrere Steuersätze": ({}, "nicht belegbar")}


def test_ac11_vorschlag_fuer_barbeleg_stimmt(sonder):
    """AC-11: Im Buchungsvorschlag ist der Barbeleg keine Abweichung, erst das Paket bucht ihn um."""
    gruppe = sonder.ergebnis.gruppen[VORSCHLAG]["Barbeleg"]
    assert gruppe.faelle == {"kirsche-bar.pdf": "richtig"} and gruppe.urteil == "ohne Abweichung"


def test_ac11_bericht_nennt_sonderfaelle_mit_grund(sonder):
    """AC-11: Ursache, Gründe und die Urteile der Gruppen stehen im Bericht."""
    text = sonder.bericht.read_text(encoding="utf-8")
    for teil in (PRIVAT, "mit privater Karte bezahlt", "Fremdwährung ohne Euro-Betrag", "kirsche-bar.pdf",
                 "pflaume-karte.pdf", "quitte-dollar.pdf", "ohne Abweichung (alle offen)", *GRUPPEN):
        assert teil in text, teil


def test_ac11_ohne_verrechnungskonto_ist_der_barbeleg_offen(tmp_path):
    """AC-11: Ohne Verrechnungskonto erzeugt der Betrieb kein Paket; der Beleg zählt als offen mit diesem Grund."""
    e = sonderfaelle(tmp_path, verrechnungskonto=None).ergebnis
    assert "Verrechnungskonto" in e.offen[PAKET]["kirsche-bar.pdf"]
    assert zahlen(e, PAKET) == Counter(richtig=12, offen=3)
    assert e.gruppen[PAKET]["Barbeleg"].urteil == "ohne Abweichung (alle offen)"


@pytest.mark.parametrize("zahltag, cent, offen, ursache", [
    ("14.04.2026", 14000, {}, set()), ("14.04.2026", 14100, {}, set()),  # #140: EZB-Betrag, 1,00 € Kursdifferenz
    ("30.04.2026", 14000, {"quitte-dollar.pdf": "Fremdwährung ohne Euro-Betrag"}, set())])
@pytest.mark.parametrize("mit_csv", [False, True])
def test_ac11_fremdwaehrung_mit_zahlung_bekommt_deren_eurobetrag(zahltag, cent, offen, ursache, mit_csv, tmp_path):
    """AC-11: Wie im Betrieb zählt die Zahlung, die BuHa selbst zuordnet: gebucht sind 140,00, bezahlt 140,00 oder 141,00.
    #140: Im Paket steht der EZB-Betrag (140,00); die Kursdifferenz zählt nicht mit. Zahlungen mehr als zehn Tage nach
    dem Beleg ordnet BuHa nicht zu, dann bleibt er offen."""
    b = Bestand(tmp_path)
    b.reihe("Quitte Cloud", 70113, 6837, 10710, 13090, 14280)
    b.rechnung("quitte-dollar.pdf", 70113, "Quitte Cloud", "QUI-1304", "12.04.2026", 15470, 6837, waehrung="USD",
               zeilen=[(14000, 6837, "401")])
    b.zahle(70113, "Quitte Cloud", "QUI-1304", zahltag, cent)
    if mit_csv:
        b.finom = [b.finom_csv("finom.csv", [f"{zahltag} 08:00:00", "Quitte Cloud GmbH", "Karte", f"-{cent / 100:.2f}"])]
    e = b.ergebnis
    assert e.offen[PAKET] == offen and ursachen(e, PAKET, "quitte-dollar.pdf") == ursache
    urteil = "offen" if offen else "falsch" if ursache else "richtig"
    assert e.gruppen[PAKET]["Fremdwährung"].faelle == {"quitte-dollar.pdf": urteil}


@pytest.mark.parametrize("anders, offen, ursache", [
    (dict(kurse=None), {"quitte-dollar.pdf": "Fremdwährung ohne Kurs"}, set()),
    (dict(kurse="Date,USD,\n2026-04-10,1.1000,\n"), {}, {"Betrag"}),  # 140,64 € statt 140,00 €
    (dict(kursdifferenzkonto=None), {"quitte-dollar.pdf": "Kursdifferenz, aber kein Kursdifferenzkonto eingerichtet"},
     set())])
def test_140_fremdwaehrung_zum_ezb_kurs_aus_der_kursdatei(anders, offen, ursache, tmp_path):
    """#140: Die Messung liest die Kurse nur aus der Kursdatei im Daten-Ordner; ohne Datei offen ohne Kurs, ein anderer
    Kurs ist eine Betragsabweichung, ohne Kursdifferenzkonto ist ein Beleg mit Differenz offen (wie im Betrieb)."""
    b = Bestand(tmp_path, **anders)
    b.reihe("Quitte Cloud", 70113, 6837, 10710, 13090, 14280)
    b.rechnung("quitte-dollar.pdf", 70113, "Quitte Cloud", "QUI-1304", "12.04.2026", 15470, 6837, waehrung="USD",
               zeilen=[(14000, 6837, "401")])
    b.zahle(70113, "Quitte Cloud", "QUI-1304", "14.04.2026", 14100)
    e = b.ergebnis
    assert e.offen[PAKET] == offen and ursachen(e, PAKET, "quitte-dollar.pdf") == ursache


# ---- #87: Kursdifferenzen sind nie das Gegenstück eines Belegs -----------------------------

@pytest.mark.parametrize("konto, cent", [(6880, 5), (4840, 5), (6880, 2800)])
def test_kursdifferenz_ist_nie_gegenstueck_eines_belegs(konto, cent, tmp_path):
    """Die Kursdifferenz steht vor der Rechnung im Kontoblatt und trägt dieselbe Nummer: der Beleg über 30,00 $ wird mit
    der Rechnung (28,00 €) gepaart, die Kursdifferenz zählt nicht als Rechnung ohne Beleg."""
    b = Bestand(tmp_path)
    b.buche(70114, "Quitte Cloud", "QUI-1404", "20.04.2026", cent, konto)
    b.rechnung("quitte-dollar.pdf", 70114, "Quitte Cloud", "QUI-1404", "12.04.2026", 3000, 6837, waehrung="USD",
               zeilen=[(2800, 6837, "401")])
    e = b.ergebnis
    assert e.ohne_beleg == 0 and not [a for a in e.abweichungen if a.datei == "quitte-dollar.pdf" and a.schritt == "Auslesen"]


# ---- AC-12: geringe Abdeckung ------------------------------------------------------------------------------------

@pytest.mark.parametrize("einzelne, urteil", [(3, "erreicht"), (4, WENIG)])
def test_ac12_wenig_abdeckung_steht_im_urteil(einzelne, urteil, tmp_path):
    """AC-12: drei sichere, richtige Vorschläge; bei drei unsicheren ist es genau die Hälfte, bei vier weniger."""
    b = Bestand(tmp_path)
    b.reihe("Ahorn Papier", 70101, 6815, 11900, 23800, 35700)
    for i, name in enumerate(("Buche Technik", "Zeder Kabel", "Rose Hosting", "Ulme Bau")[:einzelne]):
        b.rechnung(f"einzeln-{i}.pdf", 70120 + i, name, f"EIN-120{i}", "09.03.2026", 1190 + 100 * i, 6845)
    for schritt in (VORSCHLAG, PAKET):
        s = b.ergebnis.schritte[schritt]
        assert zahlen(b.ergebnis, schritt) == Counter(richtig=3, offen=einzelne)
        assert s.quote == 1 and s.abdeckung == pytest.approx(3 / (3 + einzelne)) and s.urteil == urteil


@pytest.mark.parametrize("schritt, hundertstel", [("Auslesen", 95), ("Zuordnen", 98), (VORSCHLAG, 95), ("Hinweistext", 95),
                                                  (PAKET, 95)])
def test_ziel_gilt_genau_ab_seiner_grenze(schritt, hundertstel):
    """Das Ziel ist „mindestens“: genau getroffen ist erreicht, ein Hundertstel darunter nicht."""
    werkzeug()
    e = importlib.import_module("gesamt_daten").Ergebnis(belege=100, unlesbar=[])
    for richtig, urteil in ((hundertstel, "erreicht"), (hundertstel - 1, "nicht erreicht")):
        e.schliesse(schritt, Counter(richtig=richtig, falsch=100 - richtig))
        assert e.schritte[schritt].urteil == urteil, richtig


# ---- Auslesen, Wahrheit, Hinweistext, Belege ohne Buchung --------------------------------------------------------

def test_auslesen_je_angabe_gezaehlt_ziel_nur_mit_allen_vier(felder, gleich):
    """Je Angabe eine falsche von 15 (93,3 %): Ziel verfehlt, obwohl die Rechnungsnummer immer stimmt."""
    e = felder.ergebnis
    for angabe, falsch in (("brutto", 1), ("datum", 1), ("rechnungsnummer", 0), ("umsatzsteuer", 1)):
        assert Counter(e.angaben[angabe]) == Counter(richtig=15 - falsch, falsch=falsch), angabe
    assert e.schritte["Auslesen"].urteil == "nicht erreicht"
    assert e.schritte["Auslesen"].quote == pytest.approx(14 / 15)
    assert ursachen(e, "Auslesen", "kiefer-betrag.pdf") == {"brutto falsch"}
    assert gleich.ergebnis.schritte["Auslesen"].urteil == "erreicht"


@pytest.mark.parametrize("schluessel, urteil", [(("999", "999"), "nicht belegbar"), (("999", "401"), "erreicht")])
def test_auslesen_ohne_vergleichbare_angabe_ist_nicht_belegbar(schluessel, urteil, tmp_path):
    """Den Schlüssel 999 kennt der Vergleich nicht. Hat kein Beleg eine vergleichbare Umsatzsteuer, ist das Ziel nicht
    belegbar, obwohl alles andere stimmt; der Bericht nennt die Zahl der nicht vergleichbaren Belege."""
    b = Bestand(tmp_path)
    for i, bu in enumerate(schluessel, 1):
        b.rechnung(f"ahorn-{i}.pdf", 70101, "Ahorn Papier", f"AHO-100{i}", f"05.0{i}.2026", 11900 * i, 6815, bu)
    e, unbekannt = b.ergebnis, schluessel.count("999")
    assert e.schritte["Auslesen"].urteil == urteil
    assert e.nicht_vergleichbar == Counter(umsatzsteuer=unbekannt)
    assert Counter(e.angaben["umsatzsteuer"]) == Counter(richtig=2 - unbekannt)
    zeile = next(z for z in b.bericht.read_text(encoding="utf-8").splitlines() if z.startswith("- umsatzsteuer"))
    assert f"nicht vergleichbar {unbekannt}" in zeile


def test_wahrheit_aus_mehreren_kontoblattzeilen(tmp_path):
    """Gleiches Konto, Belegfeld 1 und Datum: eine Rechnung, Brutto ist die Summe mit Vorzeichen (Fichte: Haben 119,00,
    Soll 23,80). Eine spätere Buchung zur selben Nummer gehört nicht dazu und hat keinen Beleg."""
    b = Bestand(tmp_path)
    b.rechnung("zeder.pdf", 70103, "Zeder Kabel", "ZED-3001", "09.03.2026", 17850, 6845,
               zeilen=[(11900, 6845, "401"), (5950, 6815, "401")])
    b.rechnung("fichte.pdf", 70105, "Fichte Handel", "FIC-5001", "10.03.2026", 9520, 5200,
               zeilen=[(11900, 5200, "401"), (2380, 5200, "401", True)])
    b.rechnung("ahorn.pdf", 70101, "Ahorn Papier", "AHO-1001", "11.03.2026", 35700, 6815)
    b.buche(70101, "Ahorn Papier", "AHO-1001", "25.03.2026", 1900, 6815, soll=True)
    e = b.ergebnis
    assert Counter(e.angaben["brutto"]) == Counter(richtig=3) == Counter(e.angaben["datum"])
    assert e.ohne_beleg == 1 and sum(e.ohne_buchung.values()) == 0


def test_negativer_betrag_zaehlt_auf_der_gegenseite(tmp_path):
    """Generalumkehr: Das Steuerbüro bucht die Gutschrift mit Minus im Haben statt im Soll. Das ist dieselbe Buchung;
    als Teilzeile einer Rechnung mindert sie das Brutto."""
    b = Bestand(tmp_path)
    b.reihe("Fichte Handel", 70105, 5200, 11900, 23800, 35700)
    b.lege("fichte-gutschrift.pdf", beleg("Fichte Handel", "FIC-5104", "20.03.2026", 5950, titel="Gutschrift"))
    b.buche(70105, "Fichte Handel", "FIC-5104", "20.03.2026", -5950, 5200)
    b.rechnung("zeder.pdf", 70103, "Zeder Kabel", "ZED-3001", "09.03.2026", 9520, 6845,
               zeilen=[(11900, 6845, "401"), (-2380, 6845, "401")])
    e = b.ergebnis
    assert Counter(e.angaben["brutto"]) == Counter(richtig=5)
    assert zahlen(e, PAKET) == Counter(richtig=4, offen=1) and ursachen(e, PAKET, "fichte-gutschrift.pdf") == set()
    assert e.gruppen[PAKET]["Gutschrift"].faelle == {"fichte-gutschrift.pdf": "richtig"}


def test_rechnungszeile_mit_null_bricht_nicht_ab(tmp_path):
    """Rechnungen über 0,00: gelesen wie gebucht, im Paket wie im Betrieb offen, die übrigen zählen weiter. Steht die
    0,00 im Soll, nennt `lies_kontoblatt` gar keinen Betrag."""
    b = Bestand(tmp_path)
    b.reihe("Ahorn Papier", 70101, 6815, 11900, 23800, 0)
    b.rechnung("ahorn-4.pdf", 70101, "Ahorn Papier", "AHO-1004", "05.04.2026", 0, 6815, soll=True)
    e = b.ergebnis
    assert Counter(e.angaben["brutto"]) == Counter(richtig=4)
    assert zahlen(e, PAKET) == Counter(richtig=2, offen=2)
    assert e.offen[PAKET] == {"ahorn-3.pdf": "ohne Betrag", "ahorn-4.pdf": "ohne Betrag"}


def test_hinweistext_richtig_falsch_und_ohne_deutung(tmp_path):
    """Bestand wie in test_hinweis_messen: zwei richtig, „Software“ auf Bürobedarf falsch, „Hotel“ ohne Deutung."""
    b = Bestand(tmp_path)
    b.lege("ahorn.pdf", beleg("Ahorn Papier", "AHO-1001", "05.01.2026", 11900))
    b.buche(70101, "Ahorn Papier", "AHO-1001", "05.01.2026", 11900, 6837, text="Software Abo")
    b.buche(70102, "Birke Druck", "BIR-2001", "06.01.2026", 23800, 6837, text="Software")
    b.buche(70103, "Zeder Kabel", "ZED-3001", "07.01.2026", 9900, 6640, text="Hotel")
    b.buche(70104, "Eiche Büro", "EIC-4001", "08.01.2026", 1190, 6815, text="Software Lizenz")
    e = b.ergebnis
    assert zahlen(e, "Hinweistext") == Counter(richtig=2, falsch=1, offen=1)
    s = e.schritte["Hinweistext"]
    assert (s.quote, s.abdeckung, s.urteil) == (pytest.approx(2 / 3), pytest.approx(3 / 4), "nicht erreicht")
    abweichung, = [a for a in e.abweichungen if a.schritt == "Hinweistext"]
    assert abweichung.ursache and "6837" in str(abweichung.werte) and "6815" in str(abweichung.werte)


def test_belege_ohne_buchung_und_unlesbare_belege(tmp_path):
    """Ohne Buchung: nach Grund gezählt, in keiner Quote. Unlesbar mit Buchung (Nummer im Dateinamen): zählt als leer.
    Beides steht im Bericht."""
    b = Bestand(tmp_path)
    b.reihe("Ahorn Papier", 70101, 6815, 11900, 23800, 35700)
    kaputt = b"%PDF-1.4\nkein lesbarer Beleg "
    b.lege("VER-7001.pdf", kaputt + b"eins")
    b.buche(70107, "Tanne Laden", "VER-7001", "06.02.2026", 5000, 6845)
    b.lege("brief.pdf", kaputt + b"zwei")
    b.lege("spaet.pdf", beleg("Ulme Bau", "ULM-8001", "05.09.2026", 6000))
    b.lege("uebrig.pdf", beleg("Ulme Bau", "ULM-8002", "07.02.2026", 7000))
    b.buche(70102, "Birke Druck", "BIR-2001", "08.02.2026", 8000, 6600)
    e = b.ergebnis
    assert e.belege == 7 and e.ohne_beleg == 1
    assert e.ohne_buchung == Counter({"nicht als Rechnung erkannt": 1, "außerhalb des gebuchten Zeitraums": 1, "übrige": 1})
    for angabe in ("brutto", "datum", "rechnungsnummer", "umsatzsteuer"):
        assert Counter(e.angaben[angabe]) == Counter(richtig=3, leer=1), angabe
    assert sorted(e.unlesbar) == ["VER-7001.pdf", "brief.pdf"]
    assert "VER-7001.pdf" in e.offen[PAKET] and zahlen(e, PAKET) == Counter(richtig=3, offen=1)
    text = b.bericht.read_text(encoding="utf-8")
    for teil in ("nicht als Rechnung erkannt", "außerhalb des gebuchten Zeitraums", "VER-7001.pdf", "brief.pdf"):
        assert teil in text, teil


def test_leere_grundmenge_ist_nicht_belegbar(tmp_path):
    """Kein Beleg passt zu einer Buchung, keine Bankzeile: weder erreicht noch verfehlt."""
    b = Bestand(tmp_path)
    b.lege("ulme.pdf", beleg("Ulme Bau", "ULM-8001", "05.02.2026", 6000))
    b.buche(70101, "Ahorn Papier", "AHO-1001", "05.02.2026", 11900, 6815)
    for schritt in ("Auslesen", "Zuordnen", VORSCHLAG, PAKET):
        s = b.ergebnis.schritte[schritt]
        assert s.quote is None and s.urteil.startswith("nicht belegbar"), schritt


# ---- #82: Steuerbüro bucht auf ein Sammelkonto -------------------------------------------------------------------

SAMMEL = (70000, "Diverse Lieferanten/Kreditoren")


@pytest.fixture(scope="module")
def sammel(tmp_path_factory) -> Bestand:
    """Ahorn hat ein eigenes Personenkonto; zwei seiner Rechnungen bucht das Steuerbüro auf das Sammelkonto, eine davon
    mit anderem Gegenkonto als vorgeschlagen."""
    b = Bestand(tmp_path_factory.mktemp("sammel"))
    b.reihe("Ahorn Papier", 70101, 6815, 11900, 23800, 35700)
    b.lege("ahorn-sammel.pdf", beleg("Ahorn Papier", "AHO-1104", "05.04.2026", 4760))
    b.buche(*SAMMEL, "AHO-1104", "05.04.2026", 4760, 6815)
    b.lege("ahorn-sammel-gegen.pdf", beleg("Ahorn Papier", "AHO-1105", "05.05.2026", 5950))
    b.buche(*SAMMEL, "AHO-1105", "05.05.2026", 5950, 6845)
    return b


@pytest.mark.parametrize("schritt", [VORSCHLAG, PAKET])
def test_82_ac1_sammelkonto_statt_eigenem_konto_ist_uneinheitlich(sammel, schritt):
    """AC-1: gleiches Gegenkonto und gleicher Schlüssel, nur das Sammelkonto statt des eigenen: kein Fehler von BuHa."""
    e = sammel.ergebnis
    assert ursachen(e, schritt, "ahorn-sammel.pdf") == set()
    assert "ahorn-sammel.pdf" in e.uneinheitlich[schritt]
    assert e.gruppen[schritt] and "ahorn-sammel.pdf" not in e.offen[schritt]
    assert zahlen(e, schritt) == Counter(richtig=3, falsch=1, uneinheitlich=1)


@pytest.mark.parametrize("schritt", [VORSCHLAG, PAKET])
def test_82_ac2_sammelkonto_mit_anderem_gegenkonto_bleibt_falsch(sammel, schritt):
    """AC-2: Das Gegenkonto wird weiter verglichen; nur die Ursache „Personenkonto“ entfällt."""
    e = sammel.ergebnis
    assert ursachen(e, schritt, "ahorn-sammel-gegen.pdf") == {"Gegenkonto"}
    assert "ahorn-sammel-gegen.pdf" not in e.uneinheitlich[schritt]


@pytest.mark.parametrize("name", ["Ahorn Papier Zweitkonto", "Kreditoren allgemein"])
def test_82_ac3_anderes_personenkonto_ohne_divers_bleibt_abweichung(name, tmp_path):
    """AC-3: Nur eine Beschriftung, die mit „Divers…“ beginnt, ist ein Sammelkonto."""
    b = Bestand(tmp_path)
    b.reihe("Ahorn Papier", 70101, 6815, 11900, 23800, 35700)
    b.lege("ahorn-anders.pdf", beleg("Ahorn Papier", "AHO-1104", "05.04.2026", 4760))
    b.buche(70109, name, "AHO-1104", "05.04.2026", 4760, 6815)
    e = b.ergebnis
    for schritt in (VORSCHLAG, PAKET):
        assert ursachen(e, schritt, "ahorn-anders.pdf") == {"Personenkonto"}
        assert e.uneinheitlich[schritt] == {}


def test_82_barbeleg_auf_sammelkonto_bleibt_privat(tmp_path):
    """Bar bezahlt: BuHa bucht im Paket auf das Verrechnungskonto, kein Personenkonto; das ist kein Sammelkonto-Fall."""
    b = Bestand(tmp_path)
    b.reihe("Ahorn Papier", 70101, 6815, 11900, 23800, 35700)
    b.lege("ahorn-bar.pdf", beleg("Ahorn Papier", "AHO-1104", "05.04.2026", 4760, zusatz=("Zahlungsart: Bar",)))
    b.buche(*SAMMEL, "AHO-1104", "05.04.2026", 4760, 6815)
    e = b.ergebnis
    assert "ahorn-bar.pdf" not in e.offen[PAKET]
    assert "ahorn-bar.pdf" not in e.uneinheitlich[PAKET]
    assert ursachen(e, PAKET, "ahorn-bar.pdf") == {PRIVAT}


@pytest.mark.parametrize("schritt", [VORSCHLAG, PAKET])
def test_82_ac4_bericht_nennt_uneinheitliche_faelle_quote_ohne_sie(sammel, schritt):
    """AC-4: eigener Abschnitt mit Datei und Werten; die Quote zählt nur richtig und falsch, die Abdeckung alle."""
    text = sammel.bericht.read_text(encoding="utf-8")
    titel = f"## Steuerbüro uneinheitlich {schritt}: Sammelkonto statt Personenkonto des Lieferanten"
    assert titel in text
    abschnitt = text.split(titel, 1)[1].split("\n## ", 1)[0]
    assert "- ahorn-sammel.pdf: " in abschnitt and "ahorn-sammel-gegen.pdf" not in abschnitt
    s = sammel.ergebnis.schritte[schritt]
    assert s.quote == pytest.approx(3 / 4) and s.abdeckung == pytest.approx(4 / 5)


@pytest.mark.parametrize("name, sammelkonto", [
    ("Diverse Lieferanten/Kreditoren", True), ("diverse Debitoren", True), ("- Diverse -", True),
    ("Ahorn Diverses", False), ("Kreditoren", False), ("", False)])
def test_82_sammelkonto_an_der_beschriftung(name, sammelkonto):
    werkzeug()
    import gesamt_schritte
    assert gesamt_schritte.ist_sammelkonto(name) is sammelkonto
