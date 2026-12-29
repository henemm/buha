"""Buchungsvorschläge nach festen Regeln aus dem Kontoblatt (#21, AC-1 bis AC-7). Alle Daten erfunden."""

from decimal import Decimal

import pytest

from belege.auslesen import Angaben, Teil
from belege.kontierung import (GEGENKONTO_WECHSELT, LIEFERANT_MEHRDEUTIG, LIEFERANT_NUR_TEXT, LIEFERANT_UNBEKANNT,
                               SCHLUESSEL_WECHSELT, ZU_WENIGE, NICHT_AN_FIRMA, Buchung, lerne, lies_kontoblatt, schlage_vor,
                               stufe)

KOPF = ("Konto;Beschriftung Konto;Datum;BU;Gegenkonto;Beschriftung Gegenkonto;Buchungstext;Belegfeld 1;"
        "Umsatz Soll;Umsatz Haben")


def kontoblatt(pfad, zeilen: list[str]):
    pfad.write_bytes(("\n".join(["Kontoblatt erfunden;;;;;;;;;", KOPF, *zeilen]) + "\n").encode("utf-8-sig"))
    return pfad


def b(konto, name, gegen, schluessel="401", datum="2026-03-01", nummer="ERF-1"):
    return Buchung(konto, name, gegen, schluessel, datum, Decimal("119.00"), nummer)


def angaben(aussteller=None, saetze=(), hinweis=None) -> Angaben:
    return Angaben(quelle="text", aussteller=aussteller, steuersaetze=[Decimal(s) for s in saetze], hinweis=hinweis)


def test_ac1_nur_rechnungszeilen_und_schluessel_vereinheitlicht(tmp_path):
    blatt = kontoblatt(tmp_path / "kb.csv", [
        "70001;Alpha Wartung GmbH;05.01.2026;9;6495;Wartung;Alpha;ERF-1001;;119,00",
        "70001;Alpha Wartung GmbH;20.01.2026;;1840;Bank;Zahlung;ERF-1001;119,00;",
        "10001;Kunde Beispiel AG;31.01.2026;A;4400;Erlöse;Kunde;AR-7;1.190,00;",
        "70002;Bravo Technik;06.03.2026;511;6837;Lizenzen;Bravo;;;50,00",
        "6495;Wartung;07.03.2026;;1840;Bank;Sonstiges;X;10,00;",
    ])
    liste = lies_kontoblatt(blatt)
    assert [(x.konto, x.name, x.gegenkonto, x.schluessel) for x in liste] == [
        (70001, "Alpha Wartung GmbH", 6495, "401"), (10001, "Kunde Beispiel AG", 4400, "")]
    assert liste[0].datum == "2026-01-05" and liste[1].brutto == Decimal("1190.00")


def test_ac2_eindeutiger_lieferant_sicher():
    regeln = lerne([b(70001, "Alpha Wartung GmbH", 6495, datum=f"2026-0{m}-01") for m in (1, 2, 3)])
    v = schlage_vor(angaben("Alpha Wartung GmbH", ["19"]), regeln)
    assert (v.konto, v.gegenkonto, v.schluessel, v.sicher, v.gruende) == (70001, 6495, "401", True, [])
    assert v.als_dict()["sicher"] is True and v.als_dict()["konto"] == 70001


def test_ac3_gegenkonto_wechselt():
    regeln = lerne([b(70003, "Charlie Versand", 6815), b(70003, "Charlie Versand", 6815, datum="2026-02-01"),
                    b(70003, "Charlie Versand", 6850, datum="2026-03-01")])
    v = schlage_vor(angaben("Charlie Versand", ["19"]), regeln)
    assert v.gegenkonto == 6815 and not v.sicher and v.gruende == [GEGENKONTO_WECHSELT]


def test_gegenkonto_gleichstand_zuletzt_gebucht():
    regeln = lerne([b(70003, "Charlie Versand", 6815, datum="2026-01-01"),
                    b(70003, "Charlie Versand", 6850, datum="2026-03-01")])
    assert schlage_vor(angaben("Charlie Versand", ["19"]), regeln).gegenkonto == 6850


def test_ac4_steuerschluessel_aus_beleg_vor_historie():
    regeln = lerne([b(70004, "Delta Lizenz", 6837, "511", "2026-01-01"), b(70004, "Delta Lizenz", 6837, "511", "2026-02-01"),
                    b(70004, "Delta Lizenz", 6837, "401", "2026-03-01")])
    v = schlage_vor(angaben("Delta Lizenz", ["19"]), regeln)
    assert v.schluessel == "401" and v.sicher and v.gruende == []
    v = schlage_vor(angaben("Delta Lizenz", hinweis="13b"), regeln)
    assert v.schluessel == "511" and v.sicher
    v = schlage_vor(angaben("Delta Lizenz", ["0"]), regeln)
    assert v.schluessel == "511" and not v.sicher and v.gruende == [SCHLUESSEL_WECHSELT]


def _13b(name, steuernr):
    a = angaben(name, hinweis="13b")
    a.aussteller_steuernr = steuernr
    return a


def test_84_13b_eu_lieferant_506_drittland_511():
    """#84: § 13b Abs. 1 (Unternehmer aus dem übrigen Gemeinschaftsgebiet) → 506, § 13b Abs. 2 Nr. 1 (Ausland) → 511."""
    regeln = lerne([b(70006, "Beispiel B.V.", 6837, "506", datum=f"2026-0{m}-01") for m in (1, 2, 3)]
                   + [b(70007, "Example Cloud Inc.", 6837, "511", datum=f"2026-0{m}-01") for m in (1, 2, 3)])
    v = schlage_vor(_13b("Beispiel B.V.", "NL123456789B01"), regeln)
    assert v.schluessel == "506" and v.sicher and v.gruende == []
    v = schlage_vor(_13b("Example Cloud Inc.", None), regeln)
    assert v.schluessel == "511" and v.sicher and v.gruende == []


@pytest.mark.parametrize("steuernr", ["IE6388047V", "fr 12345678901", "ATU12345678", "EL123456789", "NL 1234.56.789.B01"])
def test_84_13b_eu_praefixe_506(steuernr):
    assert schlage_vor(_13b("Beispiel B.V.", steuernr), lerne([])).schluessel == "506"


@pytest.mark.parametrize("steuernr", [None, "", "DE123456789", "EU372000000", "GB123456789", "XI123456789", "CHE-123.456.789", "123/456/78901"])
def test_84_13b_ohne_eu_praefix_511(steuernr):
    """DE ist meist die USt-IdNr. des Kunden, EU die des One-Stop-Shops, GB/CH sind Drittland: nie 506."""
    assert schlage_vor(_13b("Beispiel B.V.", steuernr), lerne([])).schluessel == "511"


def test_ac4_schluessel_neu_fuer_lieferanten():
    regeln = lerne([b(70004, "Delta Lizenz", 6837, "511"), b(70004, "Delta Lizenz", 6837, "511", "2026-02-01")])
    v = schlage_vor(angaben("Delta Lizenz", ["7"]), regeln)
    assert v.schluessel == "402" and not v.sicher and len(v.gruende) == 1


def test_ac5_nur_eine_buchung():
    regeln = lerne([b(70005, "Echo Daten", 6495), b(70001, "Alpha Wartung", 6495)])
    v = schlage_vor(angaben("Echo Daten GmbH", ["19"]), regeln)
    assert (v.konto, v.gegenkonto) == (70005, 6495) and not v.sicher and v.gruende == [ZU_WENIGE]


def test_ac6_unbekannt_und_mehrdeutig():
    regeln = lerne([b(70006, "Beispiel Deutschland GmbH", 6530), b(70006, "Beispiel Deutschland GmbH", 6530),
                    b(70007, "Beispiel Frankreich SAS", 6530, ""), b(70007, "Beispiel Frankreich SAS", 6530, "")])
    v = schlage_vor(angaben("Ganz Anders KG", ["19"]), regeln)
    assert v.konto is None and v.gegenkonto is None and not v.sicher and v.gruende == [LIEFERANT_UNBEKANNT]
    assert v.schluessel == "401"
    v = schlage_vor(angaben("Beispiel", ["7"]), regeln)
    assert v.konto is None and not v.sicher and v.gruende == [LIEFERANT_MEHRDEUTIG] and v.schluessel == "402"
    v = schlage_vor(angaben("Ganz Anders KG"), regeln)
    assert v.schluessel is None and "schluessel" not in v.als_dict()


def test_76_laenderwort_entscheidet_bei_gleichstand():
    """Erfundenes Beispiel: gemeinsames Wort „Musterwerk“, das Länderwort trennt die Landesgesellschaften."""
    regeln = lerne([b(70010, "Musterwerk Germany GmbH", 6530), b(70011, "Musterwerk Austria", 6530)])
    v = schlage_vor(angaben("Musterwerk Germany GmbH", ["19"]), regeln)
    assert v.konto == 70010 and LIEFERANT_MEHRDEUTIG not in v.gruende
    assert schlage_vor(angaben("Musterwerk Austria", ["19"]), regeln).konto == 70011
    assert schlage_vor(angaben("Musterwerk", ["19"]), regeln).gruende == [LIEFERANT_MEHRDEUTIG]  # ohne Länderwort bleibt es mehrdeutig
    # Länderwort allein ohne gemeinsames Namenswort trifft nichts
    assert schlage_vor(angaben("Golf Germany GmbH", ["19"]), regeln).gruende == [LIEFERANT_UNBEKANNT]


def test_ac6_allerweltswoerter_zaehlen_nicht():
    regeln = lerne([b(70006, "Beispiel Deutschland GmbH", 6530), b(70008, "Foxtrot Deutschland GmbH", 6805)])
    assert schlage_vor(angaben("Golf Deutschland GmbH", ["19"]), regeln).gruende == [LIEFERANT_UNBEKANNT]


def test_ac7_lieferant_nur_im_belegtext():
    regeln = lerne([b(70001, "Alpha Wartung GmbH", 6495), b(70001, "Alpha Wartung GmbH", 6495)])
    v = schlage_vor(angaben(None, ["19"]), regeln, text="Rechnung der ALPHAWARTUNG GmbH, Erfundene Straße 3")
    assert v.konto == 70001 and v.gegenkonto == 6495 and not v.sicher and v.gruende == [LIEFERANT_NUR_TEXT]


# ---- #96: Buchungsvorschläge speichern (AC-1 bis AC-4) -----------------------------------------------------------

def stufe(v, regeln):
    from belege.kontierung import stufe as bestimme  # im Test importiert: die Tests aus #21 laufen auch ohne

    return bestimme(v, regeln)


def test_96_ac1_gegenkonto_namen_zuletzt_gebucht(tmp_path):
    blatt = kontoblatt(tmp_path / "kb.csv", [
        "70001;Alpha Wartung GmbH;05.01.2026;401;6495;Wartung alt;Alpha;ERF-1001;;119,00",
        "70001;Alpha Wartung GmbH;05.03.2026;401;6495;Wartung neu;Alpha;ERF-1003;;119,00",
        "70002;Bravo Technik;06.02.2026;401;6495;Wartung mittel;Bravo;ERF-2001;;50,00",
        "70002;Bravo Technik;06.02.2026;511;6837;Lizenzen;Bravo;ERF-2002;;50,00",
    ])
    liste = lies_kontoblatt(blatt)
    assert [x.gegenkonto_name for x in liste] == ["Wartung alt", "Wartung neu", "Wartung mittel", "Lizenzen"]
    regeln = lerne(liste)
    assert regeln.gegenkonto_namen == {6495: "Wartung neu", 6837: "Lizenzen"}
    # bestehende Ergebnisse aus #21 bleiben gleich
    assert (regeln[70001].anzahl, regeln[70001].name, dict(regeln[70001].gegenkonten)) == (2, "Alpha Wartung GmbH", {6495: 2})
    v = schlage_vor(angaben("Alpha Wartung GmbH", ["19"]), regeln)
    assert (v.konto, v.gegenkonto, v.schluessel, v.sicher, v.gruende) == (70001, 6495, "401", True, [])


def test_96_ac2_eigene_namen_ausgeblendet():
    regeln = lerne([b(70010, "Beispielfirma Holding", 6300), b(70010, "Beispielfirma Holding", 6300),
                    b(70011, "Musterstrom", 6325), b(70011, "Musterstrom", 6325)])
    text = "Musterstrom, Erfundene Straße 9 · Rechnung an Beispielfirma GmbH, Erfundener Weg 1"
    ohne = schlage_vor(angaben(None, ["19"]), regeln, text=text)
    assert ohne.gruende == [LIEFERANT_MEHRDEUTIG]  # Gegenprobe: ohne eigene Namen mehrdeutig
    v = schlage_vor(angaben(None, ["19"]), regeln, text=text, eigene=["Beispielfirma"])
    assert v.konto == 70011 and v.gegenkonto == 6325 and LIEFERANT_MEHRDEUTIG not in v.gruende
    v = schlage_vor(angaben("Musterstrom Beispielfirma", ["19"]), regeln, eigene=["Beispielfirma"])
    assert (v.konto, v.gruende) == (70011, [])
    v = schlage_vor(angaben("Beispielfirma GmbH", ["19"]), regeln, eigene=["Beispielfirma"])
    assert v.konto is None and v.gruende == [LIEFERANT_UNBEKANNT]  # eigener Name zählt nie als Treffer


def test_96_ac3_mehrere_steuersaetze():
    regeln = lerne([b(70001, "Alpha Wartung GmbH", 6495, datum=f"2026-0{m}-01") for m in (1, 2, 3)])
    v = schlage_vor(angaben("Alpha Wartung GmbH", ["0", "19", "7"]), regeln)
    assert v.schluessel == "mehrere" and v.saetze == [Decimal(0), Decimal(7), Decimal(19)]
    assert v.gruende == ["Beleg hat mehrere Steuersätze"] and not v.sicher
    assert stufe(v, regeln) == ("unsicher", "Mehrere Steuersätze")
    assert schlage_vor(angaben("Alpha Wartung GmbH", ["0", "19"]), regeln).schluessel == "mehrere"  # #133: 0 % zählt mit


def test_96_regel_vor_historie_steuer_aus_beleg_sonst_regel():
    regeln = lerne([b(70001, "Alpha Wartung GmbH", 6495), b(70001, "Alpha Wartung GmbH", 6495, datum="2026-02-01")])
    vorgaben = {70001: (6300, "511")}
    v = schlage_vor(angaben("Alpha Wartung GmbH", ["19"]), regeln, vorgaben=vorgaben)
    assert (v.konto, v.gegenkonto, v.schluessel) == (70001, 6300, "401")
    v = schlage_vor(angaben("Alpha Wartung GmbH"), regeln, vorgaben=vorgaben)
    assert (v.konto, v.gegenkonto, v.schluessel) == (70001, 6300, "511")
    assert stufe(v, regeln) == ("sicher", "Deine Regel für diesen Lieferanten")


def test_96_ac4_stufe_und_grund():
    regeln = lerne([b(70001, "Alpha Wartung GmbH", 6495, datum=f"2026-0{m}-01") for m in (1, 2, 3)]
                   + [b(70004, "Delta Lizenz", 6837, "511"), b(70004, "Delta Lizenz", 6837, "511", "2026-02-01")]
                   + [b(70006, "Beispiel Deutschland GmbH", 6530), b(70007, "Beispiel Frankreich SAS", 6530)]
                   + [b(70008, "Foxtrot Daten", 6815), b(70008, "Foxtrot Daten", 6850, datum="2026-02-01")])
    vorgaben = {70008: (6300, "401")}
    faelle = [
        schlage_vor(angaben("Foxtrot Daten", ["19"]), regeln, vorgaben=vorgaben),
        schlage_vor(angaben("Foxtrot Daten", ["7", "19"]), regeln, vorgaben=vorgaben),
        schlage_vor(angaben("Alpha Wartung GmbH", ["19"]), regeln, vorgaben=vorgaben),
        schlage_vor(angaben("Delta Lizenz", ["7"]), regeln, vorgaben=vorgaben),
        schlage_vor(angaben("Ganz Anders KG", ["19"]), regeln, vorgaben=vorgaben),
        schlage_vor(angaben("Beispiel", ["19"]), regeln, vorgaben=vorgaben),
    ]
    assert [" · ".join(stufe(v, regeln)) for v in faelle] == [
        "sicher · Deine Regel für diesen Lieferanten",
        "unsicher · Mehrere Steuersätze",
        "wahrscheinlich · Bisher 3 Belege, immer dieses Konto",
        "unsicher · Steuer laut Beleg, bei diesem Lieferanten neu",
        "unsicher · Neuer Lieferant",
        "unsicher · Zwei Firmennamen im Beleg",
    ]
    assert faelle[0].gegenkonto == 6300 and faelle[1].gegenkonto == 6300 and faelle[1].schluessel == "mehrere"


def test_96_stufengrund_erster_grund_in_fester_reihenfolge():
    regeln = lerne([b(70005, "Echo Daten", 6495, "401")])
    v = schlage_vor(angaben(None, ["7", "19"]), regeln, text="Echo Daten, Erfundene Straße 5")
    assert LIEFERANT_NUR_TEXT in v.gruende and ZU_WENIGE in v.gruende
    assert stufe(v, regeln) == ("unsicher", "Mehrere Steuersätze")
    v = schlage_vor(angaben(None, ["19"]), regeln, text="Echo Daten, Erfundene Straße 5")
    assert stufe(v, regeln) == ("unsicher", "Lieferant nur im Belegtext gefunden")
    v = schlage_vor(angaben("Echo Daten", ["19"]), regeln)
    assert stufe(v, regeln) == ("unsicher", "Bisher nur 1 Beleg von diesem Lieferanten")


def test_96_haeufige_woerter_nur_ortsname_ab_20_texten():
    from belege.kontierung import haeufige_woerter

    regeln = lerne([b(70011, "Musterstrom", 6325), b(70012, "Stadtwerke Erfundenhausen", 6325),
                    b(70013, "Seltenbau GmbH", 6450)])
    texte = [f"Rechnung {i} an Beispielfirma, Erfundener Weg 1, 12345 Erfundenhausen" for i in range(6)]
    texte += [f"Quittung {i}, Lieferung frei Haus" for i in range(14)]
    texte += ["Angebot Seltenbau GmbH"]
    assert len(texte) == 21
    assert haeufige_woerter(regeln, texte) == {"erfundenhausen"}  # 6 von 21 > 20 %; "seltenbau" 1 von 21
    assert haeufige_woerter(regeln, texte[:19]) == set()  # unter 20 Texten entfällt die Regel


def test_96_haeufige_woerter_zaehlen_nicht_als_treffer():
    regeln = lerne([b(70011, "Musterstrom", 6325), b(70011, "Musterstrom", 6325),
                    b(70012, "Stadtwerke Erfundenhausen", 6330), b(70012, "Stadtwerke Erfundenhausen", 6330)])
    text = "Musterstrom, Erfundene Straße 9 · Rechnung an Beispielfirma, 12345 Erfundenhausen"
    assert schlage_vor(angaben(None, ["19"]), regeln, text=text).gruende == [LIEFERANT_MEHRDEUTIG]
    v = schlage_vor(angaben(None, ["19"]), regeln, text=text, haeufig={"erfundenhausen"})
    assert v.konto == 70011 and LIEFERANT_MEHRDEUTIG not in v.gruende


def test_96_f002_lies_kontoblatt_ohne_kopfzeile_valueerror(tmp_path):
    import pytest

    leer = tmp_path / "leer.csv"
    leer.write_bytes(b"")
    with pytest.raises(ValueError, match="Kopfzeile"):
        lies_kontoblatt(leer)


# ---- #98: Vorschlag mit Teilen je Steuersatz (AC-3) ---------------------------------------------------------------

def _mit_teilen(aussteller, *teile, hinweis=None, brutto=None) -> Angaben:
    from belege.auslesen import Teil

    summe = sum(Decimal(n) + Decimal(st) for _, n, st in teile)
    return Angaben(quelle="xml", aussteller=aussteller, steuersaetze=[Decimal(t[0]) for t in teile], hinweis=hinweis,
                   brutto=summe if brutto is None else Decimal(brutto),
                   teile=[Teil(Decimal(s), Decimal(n), Decimal(st)) for s, n, st in teile])


SIEBEN_NEUNZEHN = (("7", "100.00", "7.00"), ("19", "200.00", "38.00"))


def test_98_ac3_mit_teilen_und_regel_sicher():
    regeln = lerne([b(70008, "Foxtrot Daten", 6815), b(70008, "Foxtrot Daten", 6850, datum="2026-02-01")])
    v = schlage_vor(_mit_teilen("Foxtrot Daten", *SIEBEN_NEUNZEHN), regeln, vorgaben={70008: (6300, "401")})
    assert v.schluessel == "mehrere" and v.teile == [("402", 10700), ("401", 23800)]
    assert "Beleg hat mehrere Steuersätze" not in v.gruende and v.sicher
    assert (v.konto, v.gegenkonto) == (70008, 6300)
    assert stufe(v, regeln) == ("sicher", "Deine Regel für diesen Lieferanten")


def test_98_ac3_mit_teilen_gelernt_wahrscheinlich():
    regeln = lerne([b(70001, "Alpha Wartung GmbH", 6495, datum=f"2026-0{m}-01") for m in (1, 2, 3)])
    v = schlage_vor(_mit_teilen("Alpha Wartung GmbH", ("0", "10.00", "0.00"), *SIEBEN_NEUNZEHN), regeln)
    assert v.schluessel == "mehrere" and v.teile == [("", 1000), ("402", 10700), ("401", 23800)]
    assert v.gruende == [] and stufe(v, regeln) == ("wahrscheinlich", "Bisher 3 Belege, immer dieses Konto")


def test_98_ac3_ohne_teile_wie_bisher():
    regeln = lerne([b(70008, "Foxtrot Daten", 6815), b(70008, "Foxtrot Daten", 6850, datum="2026-02-01")])
    v = schlage_vor(angaben("Foxtrot Daten", ["7", "19"]), regeln, vorgaben={70008: (6300, "401")})
    assert v.teile == [] and v.gruende == ["Beleg hat mehrere Steuersätze"] and not v.sicher
    assert stufe(v, regeln) == ("unsicher", "Mehrere Steuersätze")


def test_98_ac3_anderer_satz_oder_13b_keine_teile():
    regeln = lerne([b(70001, "Alpha Wartung GmbH", 6495, datum=f"2026-0{m}-01") for m in (1, 2, 3)])
    v = schlage_vor(_mit_teilen("Alpha Wartung GmbH", ("5.5", "100.00", "5.50"), ("19", "200.00", "38.00")), regeln)
    assert v.schluessel == "mehrere" and v.teile == [] and "Beleg hat mehrere Steuersätze" in v.gruende
    v = schlage_vor(_mit_teilen("Alpha Wartung GmbH", *SIEBEN_NEUNZEHN, hinweis="13b"), regeln)
    assert v.schluessel == "511" and v.teile == []


def test_98_f001_negativer_teil_oder_summe_ungleich_brutto_keine_teile():
    regeln = lerne([b(70001, "Alpha Wartung GmbH", 6495, datum=f"2026-0{m}-01") for m in (1, 2, 3)])
    v = schlage_vor(_mit_teilen("Alpha Wartung GmbH", ("19", "100.00", "19.00"), ("7", "-20.00", "-1.40")), regeln)
    assert v.teile == [] and "Beleg hat mehrere Steuersätze" in v.gruende
    v = schlage_vor(_mit_teilen("Alpha Wartung GmbH", *SIEBEN_NEUNZEHN, brutto="346.00"), regeln)
    assert v.teile == [] and "Beleg hat mehrere Steuersätze" in v.gruende
    v = schlage_vor(_mit_teilen("Alpha Wartung GmbH", ("7", "0.00", "0.00"), *SIEBEN_NEUNZEHN), regeln)
    assert v.teile == []  # Teil ohne Betrag


def test_98_f002_netto_oder_steuer_nicht_auf_den_cent_keine_teile():
    regeln = lerne([b(70001, "Alpha Wartung GmbH", 6495, datum=f"2026-0{m}-01") for m in (1, 2, 3)])
    v = schlage_vor(_mit_teilen("Alpha Wartung GmbH", ("7", "100.005", "7.00"), ("19", "199.995", "38.00")), regeln)
    assert v.teile == [] and "Beleg hat mehrere Steuersätze" in v.gruende


# ---- #133: 0 % neben einem anderen Satz zählt als eigener Satz -----------------------------------------------------

def test_133_steuerfreier_teil_neben_sieben_wird_aufgeteilt():
    regeln = lerne([b(70001, "Alpha Wartung GmbH", 6495, datum=f"2026-0{m}-01") for m in (1, 2, 3)])
    v = schlage_vor(_mit_teilen("Alpha Wartung GmbH", ("7", "20.00", "1.40"), ("0", "10.00", "0.00")), regeln)
    assert v.schluessel == "mehrere" and v.teile == [("402", 2140), ("", 1000)]
    assert v.saetze == [Decimal(0), Decimal(7)]


def test_133_steuerfreier_teil_ohne_teile_unsicher():
    regeln = lerne([b(70001, "Alpha Wartung GmbH", 6495, datum=f"2026-0{m}-01") for m in (1, 2, 3)])
    v = schlage_vor(angaben("Alpha Wartung GmbH", ["7", "0"]), regeln, vorgaben={70001: (6300, "402")})
    assert v.schluessel == "mehrere" and v.teile == [] and not v.sicher
    assert stufe(v, regeln) == ("unsicher", "Mehrere Steuersätze")


# ---- #2: Bekannte Lieferanten sicher erkennen (AC-1 bis AC-6) -----------------------------------------------------

def _mup_regeln():
    return lerne([b(70030, "MuP Service", 6600), b(70030, "MuP Service", 6600, datum="2026-02-01"),
                  b(70031, "Musterstadt Druck", 6400), b(70031, "Musterstadt Druck", 6400, datum="2026-02-01")])


def test_2_ac1_kurzname_zaehlt_eigene_anschrift_nicht():
    regeln = _mup_regeln()
    text = ("MuP Service, Erfundene Straße 2, 54321 Erfundenhausen · Rechnung an Beispielfirma, Erfundener Weg 1, "
            "12345 Musterstadt · 500 Flyer Druck")
    v = schlage_vor(angaben(None, ["19"]), regeln, text=text, eigene=["Beispielfirma", "Musterstadt"])
    assert v.konto == 70030 and v.gegenkonto == 6600 and LIEFERANT_MEHRDEUTIG not in v.gruende
    # nur das Kurzname-Logo, Empfängeranschrift in Musterstadt
    v = schlage_vor(angaben(None, ["19"]), regeln, text="MuP · Rechnung an Beispielfirma, 12345 Musterstadt",
                    eigene=["Beispielfirma", "Musterstadt"])
    assert v.konto == 70030 and v.gruende == [LIEFERANT_NUR_TEXT]


def test_2_ac2_nur_eigene_anschrift_trifft_kein_vorschlag():
    regeln = _mup_regeln()
    text = "Ganz Anders KG · Rechnung an Beispielfirma, Erfundener Weg 1, 12345 Musterstadt"
    v = schlage_vor(angaben(None, ["19"]), regeln, text=text, eigene=["Beispielfirma", "Musterstadt"])
    assert v.konto is None and v.gruende == [LIEFERANT_UNBEKANNT]
    ohne = schlage_vor(angaben(None, ["19"]), regeln, text=text, eigene=["Beispielfirma"])
    assert ohne.konto == 70031 and ohne.gruende == [LIEFERANT_NUR_TEXT]  # Gegenprobe ohne Anschrift


def test_2_ac3_dreibuchstaben_nur_als_ganzes_wort_fuellwoerter_nie():
    from belege.kontierung import namenswoerter

    regeln = lerne([b(70030, "MuP Service", 6600), b(70030, "MuP Service", 6600, datum="2026-02-01")])
    for text in ("MuPa Leistungen, Erfundene Straße 2", "Kmup Beratung, Erfundene Straße 2", "Rechnung MUPX-17"):
        assert schlage_vor(angaben(None, ["19"]), regeln, text=text).konto is None, text
    v = schlage_vor(angaben(None, ["19"]), regeln, text="Rechnung von MuP, Erfundene Straße 2")
    assert v.konto == 70030 and v.gruende == [LIEFERANT_NUR_TEXT]
    assert schlage_vor(angaben("MuP", ["19"]), regeln).konto == 70030
    assert namenswoerter("MuP und Partner für Bau GmbH") == {"mup", "partner", "bau"}
    for wort in ("und", "für", "der", "die", "das", "von", "mit", "the", "and", "for", "ltd", "inc", "llc", "ohg", "plc"):
        assert namenswoerter(f"Erfunden {wort.capitalize()} Werk") == {"erfunden", "werk"}, wort


def test_2_ac3_eigener_dreibuchstaben_name_blendet_nur_ganzes_wort_aus():
    regeln = lerne([b(70033, "Arkon Labor", 6450), b(70033, "Arkon Labor", 6450, datum="2026-02-01"),
                    b(70034, "Labor Nord", 6460), b(70034, "Labor Nord", 6460, datum="2026-02-01")])
    v = schlage_vor(angaben("Arkon Labor GmbH", ["19"]), regeln, eigene=["Ark"])
    assert v.konto == 70033 and LIEFERANT_MEHRDEUTIG not in v.gruende
    v = schlage_vor(angaben(None, ["19"]), regeln, text="Ark GmbH · Rechnung an Ark, Labor Nord", eigene=["Ark"])
    assert v.konto == 70034


def _druck_regeln():
    """Zwei Lieferanten mit denselben Namenswörtern: „Erfunden Druck GmbH“ ist ohne Zuordnung mehrdeutig."""
    return lerne([b(70020, "Erfunden Druck GmbH", 6600), b(70020, "Erfunden Druck GmbH", 6600, datum="2026-02-01"),
                  b(70021, "Erfunden Druck Service", 6610, "402"),
                  b(70021, "Erfunden Druck Service", 6610, "402", datum="2026-02-01")])


def test_2_ac4_bekannte_schreibweise_sicher():
    regeln = _druck_regeln()
    assert schlage_vor(angaben("Erfunden Druck", ["19"]), regeln).gruende == [LIEFERANT_MEHRDEUTIG]  # Gegenprobe
    v = schlage_vor(angaben("Erfunden Druck GmbH", ["19"]), regeln)  # #435: gleicher Name löst den Gleichstand, nie „sicher“
    assert v.konto == 70020 and stufe(v, regeln)[0] != "sicher"
    bekannt = {"erfunden druck gmbh": (70020, 6600, "401")}
    for aussteller in ("Erfunden Druck GmbH", "ERFUNDEN DRUCK GMBH", "erfunden  druck, GmbH.", " Erfunden Druck GmbH "):
        v = schlage_vor(angaben(aussteller), regeln, bekannt=bekannt)
        assert (v.konto, v.gegenkonto, v.schluessel, v.regel, v.gruende) == (70020, 6600, "401", True, []), aussteller
        assert stufe(v, regeln) == ("sicher", "Deine Regel für diesen Lieferanten")
    v = schlage_vor(angaben("Erfunden Druck GmbH", ["7"]), regeln, bekannt=bekannt)
    assert (v.konto, v.gegenkonto, v.schluessel) == (70020, 6600, "402")  # Schlüssel aus dem Beleg hat Vorrang
    # die Zuordnung gilt auch, wenn der Namensvergleich ein anderes Konto wählen würde
    regeln = lerne([b(70020, "Erfunden Druck GmbH", 6600), b(70020, "Erfunden Druck GmbH", 6600, datum="2026-02-01")])
    v = schlage_vor(angaben("Erfunden Druck GmbH", ["19"]), regeln, bekannt={"erfunden druck gmbh": (70021, 6610, "402")})
    assert (v.konto, v.gegenkonto, v.schluessel, v.sicher) == (70021, 6610, "401", True)


def _beleg_von(aussteller):
    return angaben(aussteller, ["19"])


def test_2_ac5_juengste_entscheidung_und_juengere_regel():
    from belege.kontierung import bekannte_aussteller

    angaben_je_sha = {"s1": _beleg_von("Erfunden Druck GmbH"), "s2": _beleg_von("ERFUNDEN DRUCK GMBH."),
                      "s3": _beleg_von(None), "s4": _beleg_von("Musterstadt Druck")}
    entscheidungen = {  # jüngere zuerst: es gilt der Zeitpunkt, nicht die Reihenfolge
        "s2": (70021, 6610, "402", "2026-04-12T08:00:00+00:00"),
        "s1": (70020, 6600, "401", "2026-04-10T08:00:00+00:00"),
        "s3": (70031, 6400, "401", "2026-04-13T08:00:00+00:00"),
        "s4": (70031, 6400, "401", "2026-04-09T08:00:00+00:00"),
    }
    erwartet_s4 = {"musterstadt druck": (70031, 6400, "401")}
    assert bekannte_aussteller(entscheidungen, angaben_je_sha, {}, {}) == {
        "erfunden druck gmbh": (70021, 6610, "402"), **erwartet_s4}
    # Regel für das Konto der jüngsten Entscheidung, älter als die Entscheidung: die Entscheidung gilt
    vorgaben, zeiten = {70021: (6700, "511")}, {70021: "2026-04-11T08:00:00+00:00"}
    assert bekannte_aussteller(entscheidungen, angaben_je_sha, vorgaben, zeiten)["erfunden druck gmbh"] == (
        70021, 6610, "402")
    # jünger als die Entscheidung: Gegenkonto und Schlüssel der Regel
    zeiten = {70021: "2026-04-15T08:00:00+00:00"}
    assert bekannte_aussteller(entscheidungen, angaben_je_sha, vorgaben, zeiten)["erfunden druck gmbh"] == (
        70021, 6700, "511")
    # eine Regel für ein anderes Konto ändert nichts
    vorgaben, zeiten = {70020: (6800, "511")}, {70020: "2026-04-15T08:00:00+00:00"}
    assert bekannte_aussteller(entscheidungen, angaben_je_sha, vorgaben, zeiten)["erfunden druck gmbh"] == (
        70021, 6610, "402")


def test_2_ac6_ohne_aussteller_oder_unbekannte_schreibweise_wie_bisher():
    from belege.kontierung import bekannte_aussteller

    assert bekannte_aussteller({"s1": (70020, 6600, "401", "2026-04-10T08:00:00+00:00")}, {"s1": _beleg_von(None)},
                               {}, {}) == {}
    regeln, bekannt = _druck_regeln(), {"erfunden druck gmbh": (70020, 6600, "401")}
    v = schlage_vor(angaben("Erfunden Druck", ["19"]), regeln, bekannt=bekannt)
    assert v.konto is None and v.gruende == [LIEFERANT_MEHRDEUTIG]
    regeln = lerne([b(70001, "Alpha Wartung GmbH", 6495), b(70001, "Alpha Wartung GmbH", 6495)])
    text = "Rechnung der ALPHAWARTUNG GmbH, Erfundene Straße 3"
    v = schlage_vor(angaben(None, ["19"]), regeln, text=text, bekannt=bekannt)
    assert (v.konto, v.gegenkonto, v.gruende) == (70001, 6495, [LIEFERANT_NUR_TEXT])
    v = schlage_vor(angaben("Alpha Wartung GmbH", ["19"]), regeln, bekannt=bekannt)
    assert (v.konto, v.gegenkonto, v.sicher, v.regel) == (70001, 6495, True, None)


def test_2_f1_haeufige_woerter_kurzname_nur_als_ganzes_wort():
    from belege.kontierung import haeufige_woerter

    regeln = lerne([b(70030, "MuP Service", 6600), b(70035, "Erfundenhausen Werke", 6450)])
    texte = [f"Rechnung {i} von MuPa Leistungen und Kmup Beratung, 12345 Erfundenhausen" for i in range(6)]
    texte += [f"Quittung {i}, Lieferung frei Haus" for i in range(15)]
    assert len(texte) == 21
    assert haeufige_woerter(regeln, texte) == {"erfundenhausen"}  # "mup" steht nie als eigenes Wort


def test_2_f2_gleicher_zeitpunkt_spaeter_gelesene_entscheidung_gilt():
    from belege.kontierung import bekannte_aussteller

    zeit = "2026-04-10T08:00:00+00:00"
    angaben_je_sha = {"s1": _beleg_von("Erfunden Druck GmbH"), "s2": _beleg_von("Erfunden Druck GmbH")}
    entscheidungen = {"s1": (70020, 6600, "401", zeit), "s2": (70021, 6610, "402", zeit)}
    assert bekannte_aussteller(entscheidungen, angaben_je_sha, {}, {}) == {"erfunden druck gmbh": (70021, 6610, "402")}


# --- #6: Anlagegüter erkennen statt als Aufwand buchen (alle Daten erfunden) ---
from belege.kontierung import ANLAGEGUT, stufe  # noqa: E402
from belege import texte_de  # noqa: E402


def _bestand(betraege=("119.00", "119.00", "119.00")):
    return lerne([Buchung(70010, "Erfunden Bürobedarf GmbH", 6815, "401", f"2026-0{i + 1}-01", Decimal(x), f"E-{i}")
                  for i, x in enumerate(betraege)])


def _beleg(netto, text="", brutto=None) -> tuple:
    n = Decimal(netto)
    return Angaben(quelle="text", aussteller="Erfunden Bürobedarf GmbH", steuersaetze=[Decimal(19)], netto=n,
                   brutto=Decimal(brutto) if brutto else (n * Decimal("1.19")).quantize(Decimal("0.01"))), text


def test_6_ac1_ueber_800_netto_unsicher_mit_grund():
    regeln = _bestand()
    a, text = _beleg("1200.00", "Notebook Pro 14")
    v = schlage_vor(a, regeln, text)
    assert ANLAGEGUT in v.gruende and not v.sicher
    assert stufe(v, regeln) == ("unsicher", "Möglicherweise Anlagegut")


def test_6_ac1_auch_mit_regel_nicht_sicher():
    regeln = _bestand()
    a, text = _beleg("1200.00", "Notebook Pro 14")
    v = schlage_vor(a, regeln, text, vorgaben={70010: (6815, "401")})
    assert v.regel and stufe(v, regeln)[0] == "unsicher"


def test_6_genau_800_ist_kein_anlagegut():
    regeln = _bestand()
    a, text = _beleg("800.00", "Monitor")
    v = schlage_vor(a, regeln, text)
    assert ANLAGEGUT not in v.gruende and v.hinweis == "geringwertiges Wirtschaftsgut?"


def test_6_ac2_gwg_hinweis_gegenkonto_bleibt_stufe_bleibt():
    regeln = _bestand()
    a, text = _beleg("500.00", "Bürostuhl")
    v = schlage_vor(a, regeln, text)
    assert v.gegenkonto == 6815 and ANLAGEGUT not in v.gruende and v.sicher
    stufe_name, grund = stufe(v, regeln)
    assert stufe_name == "wahrscheinlich" and "geringwertiges Wirtschaftsgut?" in grund


def test_6_ac2_untergrenze_250_01():
    regeln = _bestand()
    assert schlage_vor(*_beleg("250.00", "x")[:1], regeln, "x").hinweis is None
    assert schlage_vor(*_beleg("250.01", "x")[:1], regeln, "x").hinweis is not None


def test_6_ac3_wiederkehrender_betrag_loest_nicht_aus():
    regeln = _bestand(("1428.00", "1428.00", "1428.00"))  # drei frühere Buchungen, gleiche Höhe
    a, text = _beleg("1200.00", "Wartung")
    v = schlage_vor(a, regeln, text)
    assert ANLAGEGUT not in v.gruende and v.hinweis is None


def test_6_ac3_stichwort_miete_loest_nicht_aus():
    regeln = _bestand()
    a, text = _beleg("1500.00", "Miete Januar bis Dezember, Lizenz")
    v = schlage_vor(a, regeln, text)
    assert ANLAGEGUT not in v.gruende


def test_6_nur_aufwandskonten_und_ohne_netto_keine_pruefung():
    regeln = lerne([Buchung(70011, "Erfunden Maschinen AG", 410, "401", "2026-01-01", Decimal("1190"), "M-1"),
                    Buchung(70011, "Erfunden Maschinen AG", 410, "401", "2026-02-01", Decimal("1190"), "M-2")])
    a = Angaben(quelle="text", aussteller="Erfunden Maschinen AG", steuersaetze=[Decimal(19)], netto=Decimal("2000"))
    assert ANLAGEGUT not in schlage_vor(a, regeln, "").gruende  # Gegenkonto 410 ist ein Bestandskonto
    a2 = Angaben(quelle="text", aussteller="Erfunden Bürobedarf GmbH", steuersaetze=[Decimal(19)])
    assert ANLAGEGUT not in schlage_vor(a2, _bestand(), "").gruende


def test_6_text_fuer_den_nutzer():
    assert texte_de.GRUENDE[ANLAGEGUT] == "Möglicherweise Anlagegut"


# #65: Vorsteuer nur, wenn die Rechnung auf die Firma lautet (ADR-0019)
FIRMA = "Muster Handel GmbH"
AN_PERSON = "Alpha Wartung GmbH\nRechnung an Erika Beispiel\n"


def rechnung(brutto="595.00", satz="19") -> Angaben:
    a = angaben("Alpha Wartung GmbH", [satz])
    a.brutto = Decimal(brutto)
    return a


def alpha():
    return lerne([b(70001, "Alpha Wartung GmbH", 6495, datum=f"2026-0{m}-01") for m in (1, 2, 3)])


@pytest.mark.parametrize("brutto", ["595.00", "-595.00", "250.01"])
def test_65_ac1_an_person_keine_vorsteuer(brutto):
    v = schlage_vor(rechnung(brutto), alpha(), AN_PERSON, firma=FIRMA)
    assert (v.schluessel, v.saetze, v.teile, v.sicher) == ("", [], [], False)
    assert stufe(v, alpha()) == ("unsicher", "Nicht auf die Firma ausgestellt")


def test_65_ac1_mehrere_saetze_ohne_aufteilung():
    a = rechnung()
    a.steuersaetze = [Decimal(7), Decimal(19)]
    a.teile = [Teil(Decimal(19), Decimal("400.00"), Decimal("76.00")), Teil(Decimal(7), Decimal("111.21"), Decimal("7.79"))]
    v = schlage_vor(a, alpha(), AN_PERSON, firma=FIRMA)
    assert (v.schluessel, v.saetze, v.teile) == ("", [], [])
    assert v.gruende == [NICHT_AN_FIRMA]


@pytest.mark.parametrize("zeile", ["info@musterhandel.example", "rechnung@kunde.musterhandel.example",
                                   "www.musterhandel.example", "https://musterhandel.example/konto"])
def test_65_ac2_nur_adresse_zaehlt_nicht(zeile):
    v = schlage_vor(rechnung(), alpha(), AN_PERSON + zeile, firma="Musterhandel")
    assert v.schluessel == "" and NICHT_AN_FIRMA in v.gruende


@pytest.mark.parametrize("zeile", ["MUSTER  HANDEL\nGmbH", "Ihre USt-IdNr.: DE123456789",
                                   "Kunden-USt-IdNr. DE 123 456 789", "Customer VAT ID: DE123456789"])
def test_65_ac3_firma_oder_kunden_ustid(zeile):
    v = schlage_vor(rechnung(), alpha(), AN_PERSON + zeile, firma=FIRMA)
    assert (v.schluessel, v.sicher, v.gruende) == ("401", True, [])


def test_65_ac3_ustid_des_ausstellers_zaehlt_nicht():
    v = schlage_vor(rechnung(), alpha(), AN_PERSON + "USt-IdNr.: DE123456789", firma=FIRMA)
    assert v.schluessel == ""


@pytest.mark.parametrize("brutto", ["250.00", "119.00", "-250.00"])
def test_65_ac4_kleinbetrag_unveraendert(brutto):
    v = schlage_vor(rechnung(brutto), alpha(), AN_PERSON, firma=FIRMA)
    assert (v.schluessel, v.sicher) == ("401", True)


def test_65_ac5_regel_und_bekannter_aussteller_bleiben_unsicher():
    regeln = alpha()
    for kw in ({"vorgaben": {70001: (6495, "401")}}, {"bekannt": {"alpha wartung gmbh": (70001, 6495, "401")}}):
        v = schlage_vor(rechnung(), regeln, AN_PERSON, firma=FIRMA, **kw)
        assert v.schluessel == "" and not v.sicher
        assert stufe(v, regeln)[0] == "unsicher"


@pytest.mark.parametrize("text, firma", [(AN_PERSON, ""), ("", FIRMA), ("  \n ", FIRMA)])
def test_65_ac6_ohne_name_oder_text_unveraendert(text, firma):
    v = schlage_vor(rechnung(), alpha(), text, firma=firma)
    assert (v.schluessel, v.sicher) == ("401", True)


@pytest.mark.parametrize("firma, zeile", [
    ("Muster GmbH & Co. KG", "Muster GmbH & Co.KG"), ("Muster GmbH & Co.KG", "Muster GmbH & Co. KG"),
    ("Muster GmbH & Co. KG", "MUSTER GMBH & CO.KG, Erfundener Weg 7"),
    ("Beispiel.de GmbH", "Beispiel.de GmbH"), ("Beispiel.de", "An: Beispiel.de"),
    ("Muster & Söhne GmbH", "<ram:Name>Muster &amp; Söhne GmbH</ram:Name>"),
    ("Muster & Söhne GmbH", "<ram:Name>Muster &#38; S&#246;hne GmbH</ram:Name>"),
    ("Muster & Regal GmbH", "MUSTER&REGAL GMBH")])  # „&REG“ ohne Semikolon ist kein Sonderzeichen
def test_65_ac3_firmenname_mit_punkt_oder_und_zeichen(firma, zeile):
    v = schlage_vor(rechnung(), alpha(), AN_PERSON + zeile, firma=firma)
    assert (v.schluessel, v.sicher, v.gruende) == ("401", True, [])


@pytest.mark.parametrize("firma, zeile", [
    ("Beispiel AG", "beispiel.ag"), ("Beispiel AG", "info@beispiel.ag"), ("Muster Handel GmbH", "muster-handel.gmbh/konto"),
    ("Beispiel.de", "shop.beispiel.de"), ("Beispiel.de", "info@beispiel.de"), ("Beispiel.de", "www.beispiel.de"),
    ("Beispiel.de GmbH", "https://beispiel.de")])
def test_65_ac2_adresse_zaehlt_auch_bei_namen_mit_punkt_nicht(firma, zeile):
    v = schlage_vor(rechnung(), alpha(), AN_PERSON + zeile, firma=firma)
    assert v.schluessel == "" and NICHT_AN_FIRMA in v.gruende


def test_65_ueberlanger_zeichencode_bricht_nicht_ab():
    v = schlage_vor(rechnung(), alpha(), AN_PERSON + "&#" + "1" * 5000 + ";", firma=FIRMA)
    assert v.schluessel == "" and NICHT_AN_FIRMA in v.gruende


def _zwei(konto, name, gegen=6530):
    return [b(konto, name, gegen), b(konto, name, gegen)]


def test_77_tippfehler_in_langem_wort_trifft_aber_nur_wahrscheinlich():
    """Erfundenes Beispiel: Kontoblatt „Musterwrek“ (vertauscht), Beleg „Musterwerk Inc.“."""
    regeln = lerne(_zwei(70020, "Musterwrek GmbH"))
    for name in ("Musterwerk Inc.", "Musterwrekk Inc.", "Musterwre Inc."):  # vertauscht, Buchstabe zu viel, einer fehlt
        v = schlage_vor(angaben(name, ["19"]), regeln)
        assert v.konto == 70020 and not v.gruende, name
        assert stufe(v, regeln)[0] == "wahrscheinlich", name
    # auch mit Regel des Lieferanten nie „sicher“
    v = schlage_vor(angaben("Musterwerk Inc.", ["19"]), regeln, vorgaben={70020: (6530, "401")})
    assert v.konto == 70020 and stufe(v, regeln)[0] == "wahrscheinlich"


def test_77_genaue_schreibweise_bleibt_sicher():
    regeln = lerne(_zwei(70020, "Musterwerk GmbH"))
    v = schlage_vor(angaben("Musterwerk Inc.", ["19"]), regeln, vorgaben={70020: (6530, "401")})
    assert stufe(v, regeln)[0] == "sicher"


def test_77_kurze_woerter_bleiben_genau():
    regeln = lerne(_zwei(70021, "Kern Otto"))
    assert schlage_vor(angaben("Kein Ottu"), regeln).gruende == [LIEFERANT_UNBEKANNT]
    regeln = lerne(_zwei(70022, "Bergau"))  # sechs Buchstaben: noch zu kurz für die Toleranz
    assert schlage_vor(angaben("Bergua"), regeln).gruende == [LIEFERANT_UNBEKANNT]


def test_77_zwei_abweichungen_treffen_nicht():
    regeln = lerne(_zwei(70020, "Musterwerk GmbH"))
    assert schlage_vor(angaben("Musterwrok Inc."), regeln).gruende == [LIEFERANT_UNBEKANNT]


def test_77_genauer_treffer_im_text_geht_vor_tippfehler_im_aussteller():
    regeln = lerne(_zwei(70020, "Musterwrek GmbH") + _zwei(70024, "Alpha Wartung GmbH"))
    v = schlage_vor(angaben("Musterwerk Inc."), regeln, "Rechnung von Alpha Wartung")
    assert v.konto == 70024


def test_77_zwei_tippfehler_konten_sind_mehrdeutig():
    regeln = lerne(_zwei(70030, "Musterwerk") + _zwei(70031, "Musterwerf"))
    v = schlage_vor(angaben("Musterwerg Inc.", ["19"]), regeln)
    assert v.konto is None and v.gruende == [LIEFERANT_MEHRDEUTIG]


def test_77_eigene_und_haeufige_woerter_zaehlen_auch_mit_tippfehler_nie():
    regeln = lerne(_zwei(70040, "Beispielstrasse Hausmeister"))
    text = "Rechnung an Kunde Beispielstrassr 5"
    assert schlage_vor(angaben("Anders"), regeln, text, eigene=["Beispielstrasse 5"]).gruende == [LIEFERANT_UNBEKANNT]
    assert schlage_vor(angaben("Anders"), regeln, text, haeufig={"beispielstrasse"}).gruende == [LIEFERANT_UNBEKANNT]


def test_78_kuerzel_aus_den_anfangsbuchstaben_trifft_aber_nur_wahrscheinlich():
    """Erfundenes Beispiel: Kontoblatt „Muster Werke GmbH“, Beleg „MW Service AG“."""
    regeln = lerne(_zwei(70050, "Muster Werke GmbH"))
    v = schlage_vor(angaben("MW Service AG", ["19"]), regeln)
    assert v.konto == 70050 and not v.gruende and stufe(v, regeln)[0] == "wahrscheinlich"
    v = schlage_vor(angaben("MW Service AG", ["19"]), regeln, vorgaben={70050: (6530, "401")})
    assert v.konto == 70050 and stufe(v, regeln)[0] == "wahrscheinlich"  # auch mit Regel nie „sicher“


def test_78_kuerzel_gilt_nur_als_ganzes_grosses_wort_und_nicht_als_rechtsform():
    regeln = lerne(_zwei(70050, "Muster Werke GmbH") + _zwei(70051, "Alpha Gamma"))
    assert schlage_vor(angaben("Mw-Service"), regeln).gruende == [LIEFERANT_UNBEKANNT]  # klein geschrieben
    assert schlage_vor(angaben("MWS Service"), regeln).gruende == [LIEFERANT_UNBEKANNT]  # Teil eines Worts
    assert schlage_vor(angaben("Beispiel Handel AG"), regeln).gruende == [LIEFERANT_UNBEKANNT]  # „AG“ ist Rechtsform


def test_78_gleiches_kuerzel_bei_zwei_konten_ist_mehrdeutig():
    regeln = lerne(_zwei(70050, "Muster Werke") + _zwei(70052, "Mond Wiese"))
    assert schlage_vor(angaben("MW Service"), regeln).gruende == [LIEFERANT_MEHRDEUTIG]


def test_78_genauer_treffer_geht_dem_kuerzel_vor():
    regeln = lerne(_zwei(70050, "Muster Werke") + _zwei(70053, "Beta Service"))
    assert schlage_vor(angaben("MW Beta Service"), regeln).konto == 70053


def test_78_ein_wort_im_namen_hat_kein_kuerzel():
    regeln = lerne(_zwei(70054, "Muster"))
    assert schlage_vor(angaben("M Service"), regeln).gruende == [LIEFERANT_UNBEKANNT]


def test_78_kuerzel_im_aussteller_loest_gleichstand_im_belegtext():
    regeln = lerne(_zwei(70050, "Muster Werke") + _zwei(70055, "Muster Handel") + _zwei(70056, "Werke Nord"))
    v = schlage_vor(angaben("MW Service", ["19"]), regeln, "Rechnung Muster Werke Handel Nord")  # Text: Gleichstand
    assert v.konto == 70050 and stufe(v, regeln)[0] == "wahrscheinlich"


def _79_regeln():
    """Erfundenes Beispiel: ein Lieferant mit Firmen-Beiwörtern im Namen und einer mit Eigennamen."""
    return lerne(_zwei(70060, "Musterstrom Business Center") + _zwei(70061, "Notizblock"))


def test_79_ac1_doing_business_as_trifft_den_eigennamen():
    v = schlage_vor(angaben("Muster Inc. doing business as Notizblock", ["19"]), _79_regeln())
    assert v.konto == 70061 and LIEFERANT_MEHRDEUTIG not in v.gruende


def test_79_ac2_business_konto_im_text_zaehlt_nicht():
    regeln = _79_regeln()
    v = schlage_vor(angaben("Anders"), regeln, "Ihr Business-Konto, Rechnung Nr. 4711")
    assert v.konto is None
    v = schlage_vor(angaben("Anders"), regeln, "Ihr Business-Konto bei Notizblock, Rechnung Nr. 4711")
    assert v.konto == 70061


def test_79_ac3_name_nur_aus_firmenbeiwoertern_bleibt_erkennbar():
    from belege.kontierung import lieferantenwoerter
    assert lieferantenwoerter("Online Business Group GmbH") == {"online", "business", "group"}
    regeln = lerne(_zwei(70062, "Online Business Group GmbH") + _zwei(70061, "Notizblock"))
    assert schlage_vor(angaben("Online Business Group GmbH", ["19"]), regeln).konto == 70062


def test_79_ac4_eigenname_trifft_weiter_und_kuerzel_bleibt():
    from belege.kontierung import kuerzel, lieferantenwoerter, namenswoerter
    assert lieferantenwoerter("Musterstrom Business Center") == {"musterstrom"}
    assert namenswoerter("Musterstrom Business Center") == {"musterstrom", "business", "center"}
    assert schlage_vor(angaben("Musterstrom AG", ["19"]), _79_regeln()).konto == 70060
    assert kuerzel("Musterstrom Business Center") == "MBC"


def test_79_haeufige_woerter_kennen_keine_firmenbeiwoerter():
    from belege.kontierung import haeufige_woerter
    texte = ["Ihr Business-Konto bei Musterstrom"] * 25
    assert haeufige_woerter(_79_regeln(), texte) == {"musterstrom"}


def test_80_eigene_ausgangsrechnung_empfaenger_ist_geschaeftspartner():
    """#80: Ist der Aussteller die eigene Firma, wird der Kunde am Empfänger erkannt, nicht nur im Belegtext."""
    regeln = lerne([b(10001, "Musterkunde GmbH", 4400), b(10001, "Musterkunde GmbH", 4400, datum="2026-02-01")])
    a = angaben("Beispiel GmbH", ["19"])
    a.empfaenger = "Musterkunde GmbH"
    text = "Beispiel GmbH, Erfundene Straße 1 · Rechnung an Musterkunde GmbH, Erfundener Weg 2"
    v = schlage_vor(a, regeln, text=text, eigene=["Beispiel"], firma="Beispiel GmbH")
    assert v.konto == 10001 and v.gegenkonto == 4400 and v.gruende == [] and v.sicher
    # fremder Aussteller: der Empfänger (die eigene Firma) zählt weiterhin nicht
    regeln = lerne([b(70001, "Alpha Wartung GmbH", 6495), b(70001, "Alpha Wartung GmbH", 6495)])
    a = angaben("Alpha Wartung GmbH", ["19"])
    a.empfaenger = "Beispiel GmbH"
    assert schlage_vor(a, regeln, text="Alpha Wartung GmbH · Rechnung an Beispiel GmbH", eigene=["Beispiel"],
                       firma="Beispiel GmbH").konto == 70001
    # eigene Firma ohne bekannten Empfänger bleibt wie bisher
    a = angaben("Beispiel GmbH", ["19"])
    assert schlage_vor(a, lerne([b(10001, "Musterkunde GmbH", 4400)]), text="Beispiel GmbH", eigene=["Beispiel"],
                       firma="Beispiel GmbH").gruende == [LIEFERANT_UNBEKANNT]


def _81_regeln(tmp_path, bu="A"):
    return lerne(lies_kontoblatt(kontoblatt(tmp_path / "kb.csv", [
        f"10001;Musterkunde GmbH;31.01.2026;{bu};4400;Erlöse 19 % USt;Musterkunde;AR-1;1.190,00;",
        f"10001;Musterkunde GmbH;28.02.2026;{bu};4400;Erlöse 19 % USt;Musterkunde;AR-2;595,00;",
    ])))


def test_81_automatikkonto_aus_der_historie_schluessel_leer(tmp_path):
    """#81: Bucht das Steuerbüro ein Gegenkonto als Automatikkonto (BU „A“), bleibt der Schlüssel dort leer,
    auch wenn der Beleg einen Steuersatz nennt; er gilt nicht als neu."""
    regeln = _81_regeln(tmp_path)
    v = schlage_vor(angaben("Musterkunde GmbH", ["19"]), regeln)
    assert (v.konto, v.gegenkonto, v.schluessel, v.gruende) == (10001, 4400, "", [])
    assert stufe(v, regeln)[0] == "wahrscheinlich"
    # über eine Regel des Betreibers ebenso: der Satz des Belegs setzt dort keinen Schlüssel
    v = schlage_vor(angaben("Musterkunde GmbH", ["19"]), regeln, vorgaben={10001: (4400, "")})
    assert (v.gegenkonto, v.schluessel, v.sicher) == (4400, "", True)


def test_81_ohne_automatik_kennzeichen_bleibt_schluessel_neu(tmp_path):
    """#81: Ein leer gebuchter Schlüssel ohne „A“ ist kein Automatikkonto: der Satz des Belegs bleibt neu."""
    from belege.kontierung import SCHLUESSEL_NEU
    v = schlage_vor(angaben("Musterkunde GmbH", ["19"]), _81_regeln(tmp_path, bu=""))
    assert (v.schluessel, v.gruende) == ("401", [SCHLUESSEL_NEU])


def test_62_vermuteter_13b_schluessel_hoechstens_wahrscheinlich():
    regeln = lerne([b(70004, "Delta Lizenz", 6837, "511"), b(70004, "Delta Lizenz", 6837, "511", "2026-02-01"),
                    b(70004, "Delta Lizenz", 6837, "511", "2026-03-01")])
    a = angaben("Delta Lizenz", hinweis="13b")
    a.hinweis_vermutet = True
    v = schlage_vor(a, regeln, vorgaben={70004: (6837, "511")})
    assert v.schluessel == "511" and v.regel and stufe(v, regeln)[0] == "wahrscheinlich"
    v = schlage_vor(angaben("Delta Lizenz", hinweis="13b"), regeln, vorgaben={70004: (6837, "511")})
    assert stufe(v, regeln)[0] == "sicher"
    v = schlage_vor(a, regeln)
    assert v.schluessel == "511" and stufe(v, regeln)[0] == "wahrscheinlich"


def test_64_fremde_steuer_ohne_steuerschluessel_mit_grund():
    from belege.kontierung import FREMDE_STEUER
    regeln = lerne([b(70005, "Echo Hotel", 6640, "401"), b(70005, "Echo Hotel", 6640, "401", "2026-02-01"),
                    b(70005, "Echo Hotel", 6640, "401", "2026-03-01")])
    a = angaben("Echo Hotel", ["10"])
    a.steuer_fremd = True
    v = schlage_vor(a, regeln, vorgaben={70005: (6640, "401")})
    assert v.schluessel == "" and FREMDE_STEUER in v.gruende
    assert stufe(v, regeln) == ("unsicher", "Steuer eines anderen Landes")

def test_83_kursdifferenz_zaehlt_nicht_als_gegenkonto_des_lieferanten():
    """Kleinbetrag auf ein Konto der Währungsumrechnung (Konto oder Beschriftung) wird nicht gelernt."""
    liste = [b(70020, "Zulu Lizenzen Inc", 6837, "401", f"2026-0{m}-01", f"ERF-{m}") for m in (1, 2, 3)]
    liste += [Buchung(70020, "Zulu Lizenzen Inc", 6880, "", "2026-03-02", Decimal("0.12"), "ERF-3"),
              Buchung(70020, "Zulu Lizenzen Inc", 7777, "", "2026-02-02", Decimal("0.10"), "ERF-2", "Währungsumrechnung"),
              Buchung(70020, "Zulu Lizenzen Inc", 7778, "", "2026-01-02", Decimal("0.05"), "ERF-1", "Kursdifferenzen")]
    regeln = lerne(liste)
    assert regeln[70020].anzahl == 3 and set(regeln[70020].gegenkonten) == {6837}
    assert set(regeln[70020].schluessel) == {"401"} and 6880 not in regeln.gegenkonto_namen
    v = schlage_vor(angaben("Zulu Lizenzen Inc"), regeln)
    assert v.gegenkonto == 6837 and GEGENKONTO_WECHSELT not in v.gruende and SCHLUESSEL_WECHSELT not in v.gruende


def test_373_personenkonto_als_gegenkonto_wird_nicht_gelernt():
    """Umbuchung Kreditor gegen Kreditor (oder Debitor): kein Konto-Name, keine Regel mit Personenkonto."""
    liste = [b(70030, "Kilo Druck GmbH", 6400, "401", f"2026-0{m}-01", f"ERF-{m}") for m in (1, 2, 3)]
    liste += [Buchung(70030, "Kilo Druck GmbH", 70031, "", "2026-03-05", Decimal("50"), "UMB-1", "Lima Verlag AG"),
              Buchung(70030, "Kilo Druck GmbH", 70031, "", "2026-03-06", Decimal("50"), "UMB-2", "Lima Verlag AG"),
              Buchung(70030, "Kilo Druck GmbH", 10005, "", "2026-03-07", Decimal("20"), "UMB-3", "Mike Kunde KG"),
              Buchung(70030, "Kilo Druck GmbH", 9999, "", "2026-03-08", Decimal("1"), "UMB-4", "Höchstes Sachkonto")]
    regeln = lerne(liste)
    assert set(regeln.gegenkonto_namen) == {9999}
    assert set(regeln[70030].gegenkonten) == {6400, 9999} and regeln[70030].anzahl == 4
