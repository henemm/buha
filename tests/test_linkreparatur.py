"""#278: Schon archivierte Mails mit Rechnungslink nachladen und der Zahlung der Mail zuordnen.

Nur erfundene Mails (`.example`), erfundener Abruf statt Netz (`conftest.abruf_249`), Archiv im Prüfordner.
"""

import hashlib
import sqlite3

from conftest import KUNDENPORTAL_249, LINK_249, RECHNUNG_249, TEXT_249, abruf_249, text_pdf
from test_gmail import eml

from belege import manifest, zuordnung
from belege.archiv import LokalesArchiv
from belege.eingang.kern import nimm_auf

JETZT = "2027-02-01T06:00:00+00:00"
VORHER = "2027-01-02T05:17:00+00:00"
MAIL_NAME = "Mail_2027-01-01_Ihre_Quittung.eml"


def _sha(daten: bytes) -> str:
    return hashlib.sha256(daten).hexdigest()


class Bestand:
    """Erfundenes Archiv mit Index und Zuordnungs-Datenbank im Prüfordner."""

    def __init__(self, tmp_path):
        self.archiv = LokalesArchiv(tmp_path / "archiv")
        self.index = tmp_path / "manifest.jsonl"
        self.speicher = zuordnung.Speicher(tmp_path / "bewegungen.sqlite")
        self.wurzel = tmp_path

    def mail(self, text: str = TEXT_249, mail_id: str = "m1", betreff: str = "Ihre Quittung") -> str:
        roh = eml(betreff, text)
        nimm_auf(self.archiv, roh, dateiname=MAIL_NAME, quelle="gmail", quell_id=f"{mail_id}/mail",
                 quell_info={"betreff": betreff, "von": "rechnung@lieferant.example"},
                 empfangen_am="2027-01-01T10:00:00+01:00", index_pfad=self.index)
        return _sha(roh)

    def datei(self, daten: bytes, quell_id: str, dateiname: str = "re.pdf") -> str:
        nimm_auf(self.archiv, daten, dateiname=dateiname, quelle="gmail", quell_id=quell_id,
                 quell_info={"betreff": "Ihre Quittung"}, empfangen_am="2027-01-01T10:00:00+01:00",
                 index_pfad=self.index)
        return _sha(daten)

    def zuordnen(self, *paare: tuple) -> None:
        self.speicher.speichere({}, list(paare), VORHER)

    def zeilen(self) -> list[tuple]:
        db = sqlite3.connect(self.speicher.pfad)
        try:
            db.execute(zuordnung.TABELLEN[0])
            return sorted(tuple(z) for z in db.execute(
                "SELECT finom_id, sha256, betrag, regel, zeitpunkt, programm FROM zuordnung"))
        finally:
            db.close()

    def quell_ids(self) -> list[str]:
        return [e.quell_id for e in manifest.lese_index(self.index)]

    def archivstand(self) -> dict[str, bytes]:
        ordner = self.wurzel / "archiv"
        return {str(p.relative_to(ordner)): p.read_bytes() for p in sorted(ordner.rglob("*")) if p.is_file()}

    def lauf(self, abruf, trocken: bool = False) -> list[tuple[str, str]]:
        from belege import linkreparatur

        return linkreparatur.nachladen(self.archiv, self.index, self.speicher, abruf, None, JETZT, trocken=trocken)


def test_278_ac1_rechnung_nachgeladen_und_an_die_zahlung_der_mail(tmp_path):
    """GIVEN eine archivierte Mail „Ihre Quittung“ mit Rechnungslink, einer Zahlung zugeordnet (Regel eindeutig)
    WHEN der Befehl läuft THEN liegt das PDF mit `<mail_id>/link` im Archiv, die Zahlung hat zusätzlich eine Zeile
    mit der Prüfsumme des PDFs (gleiche Regel, gleicher Betrag), die Zeile der Mail ist unverändert."""
    b = Bestand(tmp_path)
    mail = b.mail()
    b.zuordnen(("Z1", mail, 11900, "eindeutig"))
    rechnung = text_pdf(RECHNUNG_249)
    abruf = abruf_249(rechnung)

    assert b.lauf(abruf) == [(MAIL_NAME, "nachgeladen, an 1 Zahlung(en)")]

    assert abruf.aufrufe == [LINK_249]
    assert b.quell_ids() == ["m1/mail", "m1/link"]
    assert b.zeilen() == sorted([("Z1", mail, 11900, "eindeutig", VORHER, zuordnung.PROGRAMM),
                                 ("Z1", _sha(rechnung), 11900, "eindeutig", JETZT, zuordnung.PROGRAMM)])


def test_278_ac2_trocken_zeigt_vorhaben_und_schreibt_nichts(tmp_path):
    """GIVEN dieselbe Mail und derselbe Abruf WHEN mit `trocken` THEN „nachgeladen, an 1 Zahlung(en)“ als
    vorgesehen, Archiv, Index und Datenbank unverändert."""
    b = Bestand(tmp_path)
    mail = b.mail()
    b.zuordnen(("Z1", mail, 11900, "eindeutig"))
    archiv, index, zeilen = b.archivstand(), b.index.read_bytes(), b.zeilen()

    ergebnis = b.lauf(abruf_249(text_pdf(RECHNUNG_249)), trocken=True)

    assert len(ergebnis) == 1 and "nachgeladen, an 1 Zahlung(en)" in ergebnis[0][1]
    assert b.archivstand() == archiv and b.index.read_bytes() == index and b.zeilen() == zeilen


def test_278_ac3_nicht_ladbar_nichts_geschrieben_mit_grund(tmp_path):
    """GIVEN ein Link, der nur das Kundenportal liefert, bzw. ein PDF, das kein Beleg ist WHEN der Befehl läuft
    THEN nichts archiviert, nichts zugeordnet, Ausgabe „nicht ladbar:“ mit dem Grund aus #235."""
    b = Bestand(tmp_path)
    mail = b.mail()
    b.zuordnen(("Z1", mail, 11900, "eindeutig"))
    archiv, zeilen = b.archivstand(), b.zeilen()

    assert b.lauf(abruf_249()) == [(MAIL_NAME, f"nicht ladbar: {KUNDENPORTAL_249}")]
    ergebnis = b.lauf(abruf_249(text_pdf(["Hallo,", "schöne Grüße aus dem Beispiel Shop"])))
    assert len(ergebnis) == 1 and ergebnis[0][1].startswith("nicht ladbar: Link-Datei:")

    assert b.archivstand() == archiv and b.zeilen() == zeilen and b.quell_ids() == ["m1/mail"]


def test_278_ac4_link_schon_im_archiv_nur_zuordnung_ergaenzt(tmp_path):
    """GIVEN `<mail_id>/link` liegt schon im Archiv, hängt aber nicht an der Zahlung der Mail WHEN der Befehl läuft
    THEN kein Abruf, die Zahlung bekommt die fehlende Zeile („nur Zuordnung ergänzt“)."""
    b = Bestand(tmp_path)
    mail = b.mail()
    rechnung = text_pdf(RECHNUNG_249)
    datei = b.datei(rechnung, "m1/link", "Link_2027-01-01_Ihre_Quittung.pdf")
    b.zuordnen(("Z1", mail, 11900, "eindeutig"))
    abruf = abruf_249(rechnung)

    assert b.lauf(abruf) == [(MAIL_NAME, "nur Zuordnung ergänzt")]

    assert abruf.aufrufe == []
    assert ("Z1", datei, 11900, "eindeutig", JETZT, zuordnung.PROGRAMM) in b.zeilen()


def test_278_ac5_zweiter_lauf_schon_vollstaendig(tmp_path):
    """GIVEN der Befehl ist einmal vollständig gelaufen WHEN er ein zweites Mal läuft THEN kein Abruf, nichts
    geschrieben, jede Mail „schon vollständig“."""
    b = Bestand(tmp_path)
    mail = b.mail()
    b.mail("Guten Tag,\nIhr Beleg:\nhttps://shop.example/receipts/xyz/download\n", mail_id="m2")
    b.zuordnen(("Z1", mail, 11900, "eindeutig"))
    rechnung = text_pdf(RECHNUNG_249)
    zweite = text_pdf(RECHNUNG_249[:2] + ["Rechnungsnummer: RE-250", "Rechnungsdatum 02.12.2026", "Summe 59,50 EUR"])

    def abruf(url, **_):
        return abruf_249(rechnung if "abc" in url else zweite)(url)

    b.lauf(abruf)
    archiv, index, zeilen = b.archivstand(), b.index.read_bytes(), b.zeilen()
    zweiter = abruf_249(rechnung)

    assert b.lauf(zweiter) == [(MAIL_NAME, "schon vollständig"), (MAIL_NAME, "schon vollständig")]

    assert zweiter.aufrufe == []
    assert b.archivstand() == archiv and b.index.read_bytes() == index and b.zeilen() == zeilen


def test_278_ac6_datei_gehoert_schon_einer_anderen_zahlung(tmp_path):
    """GIVEN die nachgeladene Datei ist schon einer anderen Zahlung zugeordnet WHEN der Befehl läuft THEN keine
    Zeile eingefügt, Ausgabe „Datei gehört schon zu einer anderen Zahlung“."""
    b = Bestand(tmp_path)
    mail = b.mail()
    rechnung = text_pdf(RECHNUNG_249)
    b.zuordnen(("Z1", mail, 11900, "eindeutig"), ("Z9", _sha(rechnung), 11900, "manuell"))
    zeilen = b.zeilen()

    assert b.lauf(abruf_249(rechnung)) == [(MAIL_NAME, "Datei gehört schon zu einer anderen Zahlung")]

    assert b.zeilen() == zeilen


def test_278_ac7_ohne_zuordnung_nur_archiviert(tmp_path):
    """GIVEN eine archivierte Mail mit Rechnungslink ohne Zuordnung WHEN der Befehl läuft THEN das PDF wird
    archiviert, keine Zuordnung („nachgeladen, ohne Zahlung“)."""
    b = Bestand(tmp_path)
    b.mail()

    assert b.lauf(abruf_249(text_pdf(RECHNUNG_249))) == [(MAIL_NAME, "nachgeladen, ohne Zahlung")]

    assert b.quell_ids() == ["m1/mail", "m1/link"] and b.zeilen() == []


def test_278_ac8_teilzahlungen_je_zahlung_eine_zeile_mit_teilbetrag(tmp_path):
    """GIVEN eine Mail, zwei Zahlungen mit Regel `teil` zugeordnet WHEN der Befehl läuft THEN jede Zahlung bekommt
    eine Zeile mit der Prüfsumme des PDFs, ihrem Teilbetrag und Regel `teil`."""
    b = Bestand(tmp_path)
    mail = b.mail()
    b.zuordnen(("Z1", mail, 5000, "teil"), ("Z2", mail, 6900, "teil"))
    rechnung = text_pdf(RECHNUNG_249)

    assert b.lauf(abruf_249(rechnung)) == [(MAIL_NAME, "nachgeladen, an 2 Zahlung(en)")]

    neu = [z[:4] for z in b.zeilen() if z[1] == _sha(rechnung)]
    assert neu == [("Z1", _sha(rechnung), 5000, "teil"), ("Z2", _sha(rechnung), 6900, "teil")]


def test_278_ac9_anhang_und_mail_ohne_link_bleiben_ohne_zusatz(tmp_path):
    """GIVEN ein archivierter PDF-Anhang und eine archivierte Mail ohne Rechnungslink WHEN der Befehl läuft THEN
    kein Abruf, beide ohne Zusatz."""
    b = Bestand(tmp_path)
    b.datei(text_pdf(RECHNUNG_249), "m2/1")
    b.mail("Guten Tag,\nIhre Quittung folgt per Post.\n", mail_id="m3")
    archiv, index = b.archivstand(), b.index.read_bytes()
    abruf = abruf_249(b"%PDF-1.4 nie geladen")

    assert b.lauf(abruf) == []

    assert abruf.aufrufe == [] and b.archivstand() == archiv and b.index.read_bytes() == index


def test_278_link_datei_schon_als_anhang_im_archiv_nur_zuordnung_dann_vollstaendig(tmp_path):
    """GIVEN die Datei hinter dem Link liegt schon als PDF-Anhang (andere quell_id) im Archiv, die Mail hängt an einer
    Zahlung WHEN der Befehl zweimal läuft THEN Lauf 1 ergänzt die Zuordnung mit der Prüfsumme des Anhangs, ohne etwas
    abzulegen; Lauf 2 meldet „schon vollständig“, der Index bleibt unverändert."""
    b = Bestand(tmp_path)
    mail = b.mail()
    rechnung = text_pdf(RECHNUNG_249)
    anhang = b.datei(rechnung, "m7/2")
    b.zuordnen(("Z1", mail, 11900, "eindeutig"))
    index = b.index.read_bytes()

    assert b.lauf(abruf_249(rechnung)) == [(MAIL_NAME, "nur Zuordnung ergänzt")]
    assert ("Z1", anhang, 11900, "eindeutig", JETZT, zuordnung.PROGRAMM) in b.zeilen()
    zeilen = b.zeilen()

    assert b.lauf(abruf_249(rechnung)) == [(MAIL_NAME, "schon vollständig")]
    assert b.index.read_bytes() == index and b.zeilen() == zeilen


def test_278_link_datei_als_anhang_schon_an_der_zahlung_schon_vollstaendig(tmp_path):
    """GIVEN derselbe Anhang hängt schon an der Zahlung der Mail WHEN der Befehl läuft THEN „schon vollständig“,
    nichts geschrieben."""
    b = Bestand(tmp_path)
    mail = b.mail()
    rechnung = text_pdf(RECHNUNG_249)
    anhang = b.datei(rechnung, "m7/2")
    b.zuordnen(("Z1", mail, 11900, "eindeutig"), ("Z1", anhang, 11900, "eindeutig"))
    archiv, index, zeilen = b.archivstand(), b.index.read_bytes(), b.zeilen()

    assert b.lauf(abruf_249(rechnung)) == [(MAIL_NAME, "schon vollständig")]
    assert b.archivstand() == archiv and b.index.read_bytes() == index and b.zeilen() == zeilen


def test_278_doppelte_indexzeile_derselben_mail_nur_ein_abruf(tmp_path):
    """GIVEN dieselbe Mail steht zweimal im Index WHEN der Befehl läuft THEN wird der Link nur einmal abgerufen und
    nur einmal abgelegt."""
    b = Bestand(tmp_path)
    b.mail()
    zeile = b.index.read_text(encoding="utf-8")
    b.index.write_text(zeile + zeile, encoding="utf-8")
    abruf = abruf_249(text_pdf(RECHNUNG_249))

    assert b.lauf(abruf) == [(MAIL_NAME, "nachgeladen, ohne Zahlung"), (MAIL_NAME, "schon vollständig")]
    assert abruf.aufrufe == [LINK_249] and b.quell_ids() == ["m1/mail", "m1/mail", "m1/link"]
