"""Eigenbeleg (#361): Wunsch aus dem Hinweis, Rückfrage nur nach der fehlenden Angabe, PDF mit allen Pflichtangaben.
Alle Zahlungen, Namen und Kennzeichen sind erfunden."""
import io

import pytest
from pypdf import PdfReader

from belege import eigenbeleg, pdf

ZAHLUNG = {"finom_id": "tx-0001", "datum": "2026-12-05", "betrag": -2345, "gegenpartei": "Muster Ladestrom GmbH", "zweck": "Karte 0000"}
NAME = ZAHLUNG["gegenpartei"]


def text_von(daten):
    return "\n".join(s.extract_text() for s in PdfReader(io.BytesIO(daten)).pages)


@pytest.mark.parametrize("hinweis, gegenstand", [
    ("Ladung Firmenwagen XX-YY 123 an der Säule Musterplatz. Es gibt keine Rechnung.", "Ladung Firmenwagen XX-YY 123 an der Säule Musterplatz"),
    ("Bitte Eigenbeleg erstellen: Ladung Firmenwagen XX-YY 123 am 05.12.", "Ladung Firmenwagen XX-YY 123 am 05.12"),
    ("Erstelle einen Eigenbeleg für die Ladung des Firmenwagens XX-YY 123", "die Ladung des Firmenwagens XX-YY 123"),
    ("Ladung Firmenwagen XX-YY 123, bitte Eigenbeleg erstellen", "Ladung Firmenwagen XX-YY 123"),
    ("Parkschein Musterstadt, Quittung gab es nicht", "Parkschein Musterstadt"),
])
def test_klarer_hinweis_ergibt_auftrag_ohne_rueckfrage(hinweis, gegenstand):
    a = eigenbeleg.deute(hinweis, NAME)
    assert isinstance(a, eigenbeleg.Auftrag)
    assert (a.gegenstand, a.empfaenger, a.hinweis, a.verlangt) == (gegenstand, NAME, hinweis, "igenbeleg" in hinweis)


@pytest.mark.parametrize("hinweis", [
    "Noch keine Rechnung da, kommt per Mail", "Kein Beleg nötig", "Brauche ich hier einen Eigenbeleg?", "Bitte keinen Eigenbeleg",
    "Ladung Firmenwagen", "Rechnung liegt im Postfach", "Es gibt keine Rechnung, das ist eine Bankgebühr",
    "Ich finde keine Rechnung im Postfach"])
def test_unklares_loest_nichts_aus(hinweis):
    assert eigenbeleg.deute(hinweis, NAME) is None


def test_fehlt_der_gegenstand_genau_eine_rueckfrage_danach():
    hinweis = {"art": "hinweis", "text": "Bitte einen Eigenbeleg für diese Zahlung"}
    frage = eigenbeleg.deute(hinweis["text"], NAME)
    assert frage == eigenbeleg.FRAGEN["gegenstand"]
    a = eigenbeleg.deute("Parken in Musterstadt", NAME, [hinweis, {"art": "rueckfrage", "text": frage}])
    assert (a.gegenstand, a.empfaenger) == ("Parken in Musterstadt", NAME)


def test_fehlt_der_empfaenger_wird_nur_nach_ihm_gefragt():
    hinweis = {"art": "hinweis", "text": "Eigenbeleg bitte. Parken in Musterstadt"}
    frage = eigenbeleg.deute(hinweis["text"], None)
    assert frage == eigenbeleg.FRAGEN["empfaenger"]
    a = eigenbeleg.deute("Parkhaus Muster", None, [hinweis, {"art": "rueckfrage", "text": frage}])
    assert (a.gegenstand, a.empfaenger) == ("Parken in Musterstadt", "Parkhaus Muster")


def test_antwort_auf_rueckfrage_von_claude_nimmt_den_hinweis_davor():
    verlauf = [{"art": "hinweis", "text": "Ladung Firmenwagen XX-YY 123"}, {"art": "rueckfrage", "text": "Hast du ein Kundenkonto?"}]
    a = eigenbeleg.deute("Es gibt keine Rechnung", NAME, verlauf)
    assert (a.gegenstand, a.verlangt) == ("Ladung Firmenwagen XX-YY 123", False)


def test_keine_rechnung_ohne_forderung_fragt_nicht_nach_dem_gegenstand():
    assert eigenbeleg.deute("Es gibt keine Rechnung", NAME) is None


def test_immer_gilt_nur_fuer_diese_zahlung():
    # Entscheidung des Betreibers (28.12.2026): kein automatischer Eigenbeleg, nur auf Anforderung je Zahlung
    a = eigenbeleg.deute("Eigenbeleg erstellen. Ladung Firmenwagen. Bitte immer.", NAME)
    assert a.gegenstand == "Ladung Firmenwagen"


def test_pdf_hat_alle_pflichtangaben_und_gleiche_bytes():
    a = eigenbeleg.deute("Ladung Firmenwagen XX-YY 123. Es gibt keine Rechnung.", NAME)
    daten = eigenbeleg.dokument(a, ZAHLUNG, "2026-12-28", "Beispiel GmbH")
    text = text_von(daten)
    for teil in ("Eigenbeleg, kein Vorsteuerabzug", "05.12.2026", "23,45 EUR", NAME, "Ladung Firmenwagen XX-YY 123",
                 "keine Rechnung", "28.12.2026", "Beispiel GmbH", "tx-0001"):
        assert teil in text
    assert daten == eigenbeleg.dokument(a, ZAHLUNG, "2026-12-28", "Beispiel GmbH")
    assert eigenbeleg.dateiname(ZAHLUNG, NAME) == "Eigenbeleg_2026-12-05_Muster-Ladestrom-GmbH.pdf"


def test_pdf_umbruch_seiten_und_sonderzeichen():
    daten = pdf.erzeuge("Größe (1) \\ ß", [("Name", "Wort " * 60)], ["Zeile €\n" * 120, "x" * 400, "Łódź 🚗"])
    seiten = PdfReader(io.BytesIO(daten)).pages
    text = text_von(daten)
    assert len(seiten) >= 3 and "Größe (1) \\ ß" in text and text.count("Zeile €") == 120 and "ód" in text
    for zeile in pdf.umbrechen("Wort " * 60 + "x" * 400, 200, 10):
        assert pdf._weite(zeile, 10) <= 200
