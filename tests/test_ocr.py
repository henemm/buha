"""#68: gescannte Belege ohne Textebene werden per Texterkennung gelesen (nur Vorschlag). Alle Belege erfunden."""

import shutil
from decimal import Decimal

import pytest
from conftest import pdf, scan_pdf, scan_png, text_pdf
from test_auslesen import DEUTSCH, EIGENE

from belege import erkennung
from belege.auslesen import lies

braucht_ocr = pytest.mark.skipif(not shutil.which("tesseract"), reason="tesseract fehlt")


@braucht_ocr
def test_gescanntes_pdf_liefert_angaben():
    a = lies(scan_pdf(DEUTSCH), "scan.pdf", EIGENE)
    assert a.quelle == "text" and a.art == "rechnung"
    assert a.brutto == Decimal("119.00")
    assert a.datum == "2026-04-03"
    assert a.rechnungsnummer == "R-2026-042"


@braucht_ocr
def test_foto_als_bild_liefert_angaben():
    a = lies(scan_png(DEUTSCH), "foto.png", EIGENE)
    assert a.brutto == Decimal("119.00") and a.datum == "2026-04-03"


def test_ohne_tesseract_bleibt_es_leer(monkeypatch):
    scan = scan_pdf(DEUTSCH)
    monkeypatch.setattr(erkennung.shutil, "which", lambda _n: None)
    a = lies(scan, "scan.pdf", EIGENE)
    assert a.quelle == "keine" and a.brutto is None


def test_text_pdf_braucht_keine_texterkennung(monkeypatch):
    def nie(*_a, **_k):
        raise AssertionError("Texterkennung bei Text-PDF")

    monkeypatch.setattr(erkennung, "ocr_text", nie)
    assert lies(text_pdf(DEUTSCH), "re.pdf", EIGENE).brutto == Decimal("119.00")


def test_leeres_pdf_und_unlesbares_bild_bleiben_leer():
    assert lies(pdf(), "leer.pdf").quelle == "keine"
    assert lies(b"\x89PNG\r\n\x1a\nkaputt", "x.png").quelle == "keine"


def test_unlesbarer_text_bleibt_leer(monkeypatch):
    monkeypatch.setattr(erkennung, "ocr_text", lambda *_a, **_k: "x1 ;; %")
    assert lies(pdf(), "leer.pdf").quelle == "keine"
