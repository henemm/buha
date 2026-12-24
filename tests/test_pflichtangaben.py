"""Pflichtangaben nach § 14 Abs. 4 UStG und § 33 UStDV (#20). Angaben erfunden."""

from dataclasses import replace
from decimal import Decimal

from belege import pflichtangaben as pf
from belege.auslesen import Angaben

VOLL = Angaben(
    quelle="text", art="rechnung", rechnungsnummer="R-1", datum="2026-04-03", leistungsdatum="2026-04-01",
    aussteller="Muster Werkstatt GmbH", aussteller_anschrift=True, aussteller_steuernr="DE123456789",
    empfaenger="Erfunden Kunde GmbH", empfaenger_anschrift=True, leistung=True,
    netto=Decimal("420.17"), steuer=Decimal("79.83"), brutto=Decimal("500.00"), steuersaetze=[Decimal("19")],
)


def test_ac7_vollstaendig():
    p = pf.pruefe(VOLL)
    assert p.pruefbar and not p.kleinbetrag and p.fehlt == []


def test_ac7_leistungsdatum_und_steuerkennung_fehlen():
    p = pf.pruefe(replace(VOLL, leistungsdatum=None, aussteller_steuernr=None))
    assert sorted(p.fehlt) == sorted([pf.LEISTUNGSDATUM, pf.STEUERKENNUNG])


def test_ac8_kleinbetrag():
    klein = replace(VOLL, empfaenger=None, empfaenger_anschrift=None, rechnungsnummer=None, aussteller_steuernr=None,
                    netto=Decimal("35.29"), steuer=Decimal("6.71"), brutto=Decimal("42.00"))
    p = pf.pruefe(klein)
    assert p.pruefbar and p.kleinbetrag and p.fehlt == []
    gross = replace(klein, netto=Decimal("210.09"), steuer=Decimal("39.92"), brutto=Decimal("250.01"))
    p = pf.pruefe(gross)
    assert not p.kleinbetrag
    assert sorted(p.fehlt) == sorted([pf.EMPFAENGER, pf.RECHNUNGSNUMMER, pf.STEUERKENNUNG])


def test_ac8_grenze_250_und_ohne_brutto():
    assert pf.pruefe(replace(VOLL, brutto=Decimal("250.00"))).kleinbetrag
    p = pf.pruefe(replace(VOLL, brutto=None))
    assert not p.kleinbetrag and p.fehlt == []


def test_ac8_kleinbetrag_fehlende_angaben():
    p = pf.pruefe(Angaben(quelle="text", brutto=Decimal("12.00")))
    assert sorted(p.fehlt) == sorted([pf.AUSSTELLER, pf.DATUM, pf.LEISTUNG, pf.STEUERSATZ_KLEIN])


def test_ac9_hinweis_13b():
    p = pf.pruefe(replace(VOLL, steuersaetze=[], steuer=None, hinweis="13b"))
    assert p.fehlt == []
    assert pf.STEUER in pf.pruefe(replace(VOLL, steuersaetze=[], steuer=None)).fehlt


def test_ac9_quelle_keine():
    p = pf.pruefe(Angaben(quelle="keine"))
    assert p.pruefbar is False and p.fehlt == []
