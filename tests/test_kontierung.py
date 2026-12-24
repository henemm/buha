"""Buchungsvorschläge nach festen Regeln aus dem Kontoblatt (#21, AC-1 bis AC-7). Alle Daten erfunden."""

from decimal import Decimal

from belege.auslesen import Angaben
from belege.kontierung import (GEGENKONTO_WECHSELT, LIEFERANT_MEHRDEUTIG, LIEFERANT_NUR_TEXT, LIEFERANT_UNBEKANNT,
                               SCHLUESSEL_WECHSELT, ZU_WENIGE, Buchung, lerne, lies_kontoblatt, schlage_vor)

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
