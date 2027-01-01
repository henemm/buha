"""#173: Belegrecherche durch Claude je offener Zahlung, Schritt 1 (docs/specs/eingang/beleg-recherche.md, AC-1 bis AC-14,
AC-17; AC-15 in test_gmail.py, AC-16 im Review).

Schnittstelle (belege.recherche):
- `abfragen(zahlung, gelernt) -> list[str]`: Gmail-Suchen, jeder Begriff in Anführungszeichen (Name, Betrag "119,00" und
  "119.00", Rechnungsnummer aus dem Zweck), dazu after:/before: um den Zahltag.
- `pruefe(zahlung, angaben, gelernt=None) -> Pruefung(deckel, pruefungen)`: feste Prüfungen und ihr Deckel (Betrag exakt 40,
  Aussteller 20, Rechnungsnummer im Zweck 15, Tagesabstand 10; ohne Betragstreffer höchstens 39).
- `stufe(sicherheit, schwelle_sicher, schwelle_mittel) -> "sicher" | "mittel" | "schwach"`; leere Schwelle vergibt nichts.
- `lauf(k, service, *, heute, aufruf=None) -> Bericht(funde, nicht_gefunden, fehler, unveraendert)`; ohne `aufruf` gilt
  `relevanz.rufe`, zur Zeit des Aufrufs nachgeschlagen. Bekannte Zahlungsdienste: `zuordnung.ZAHLUNGSDIENSTE`, zur Zeit des
  Laufs nachgeschlagen.
- Die Eingabe ans Modell führt jeden Kandidaten als Abschnitt, der mit "Kandidat <n>" (n ab 1) beginnt, mit Quelle, Absender,
  Betreff, Dateiname und Text (gekürzt).
- Tabelle `recherche` in daten/bewegungen.sqlite (nur einfügen). Befehl `belege recherche`; Einstellungen `k.recherche_*`.
Nur erfundene Daten; `claude` ist immer eine Attrappe (conftest.FakeClaude), Gmail immer test_gmail.SuchGmail.
"""

import hashlib
import json
import logging
import os
import re
import socket
import sqlite3
import subprocess
from datetime import date, datetime, timedelta
from pathlib import Path
from decimal import Decimal

import pytest

from belege import auslesen
from conftest import FakeClaude, anhaenge_standard, claude_antwort, text_pdf, zahlung
from test_gmail import SuchGmail, b64, nachricht

HEUTE = date(2026, 12, 26)
MUSTER_VON = "Musterhandel GmbH <rechnung@musterhandel.example>"
BEGRUENDUNG = "Betrag, Aussteller und Rechnungsnummer passen zur Zahlung."
LINK_SCHRITT, PORTAL_SCHRITT, LIEFERANT_SCHRITT = "Rechnung über den Link abrufen", "im Portal abrufen", \
    "beim Lieferanten anfordern"


def rechnung(brutto="119,00", netto="100,00", mwst="19,00", nummer="RE-2026-0042", datum="14.12.2026",
             aussteller="Musterhandel GmbH", zusatz=()) -> bytes:
    return text_pdf([aussteller, "Handelsweg 5", "12345 Musterstadt", "USt-IdNr.: DE111111111", "",
                     "Erfunden Kunde GmbH", "Testgasse 2, 54321 Beispielort", f"Rechnung Nr. {nummer}",
                     f"Rechnungsdatum: {datum}", f"Leistungsdatum: {datum}", f"1 Lizenz Beispielsoftware {netto} €",
                     f"Netto {netto} €", f"MwSt 19 % {mwst} €", f"Gesamtbetrag {brutto} €", *zusatz])


RECHNUNG_119 = rechnung()
RECHNUNG_99 = rechnung("99,00", "83,19", "15,81")


def ms(tag: str) -> str:
    return str(int(datetime.fromisoformat(tag + "T09:30:00+00:00").timestamp() * 1000))


def rechnungsmail(betreff: str, daten: bytes, von: str = MUSTER_VON, tag: str = "2026-12-14",
                  dateiname: str = "rechnung.pdf") -> dict:
    m = nachricht(betreff, [{"partId": "1", "mimeType": "application/pdf", "filename": dateiname,
                             "body": {"data": b64(daten)}}], ms=ms(tag))
    m["payload"]["headers"][0]["value"] = von
    return m


def zahlung_a(**anders) -> dict:
    return {**zahlung("Z-A", "2026-12-15", -11900, "Musterhandel GmbH", "RE-2026-0042"), **anders}


def offen(z: dict) -> dict:
    """Die Zahlung, wie `zuordnung.lies_offene_zahlungen` sie liefert."""
    return {"finom_id": z["finom_id"], "datum": z["datum"][:10], "betrag": z["betrag"], "gegenpartei": z["gegenpartei"],
            "zweck": z["zweck"]}


def modell(kandidat, einschaetzung=90, begruendung=BEGRUENDUNG, naechster="zuordnen"):
    return claude_antwort(roh=json.dumps({"kandidat": kandidat, "einschaetzung": einschaetzung,
                                          "begruendung": begruendung, "naechster_schritt": naechster},
                                         ensure_ascii=False))


def waehle(stichwort: str, einschaetzung: int = 90):
    """Wählt den Kandidaten, in dessen Abschnitt das Stichwort steht, sonst keinen."""
    def antwort(eingabe: str):
        teile = re.split(r"(?m)^Kandidat (\d+)\b", eingabe)
        for n, text in zip(teile[1::2], teile[2::2]):
            if stichwort in text:
                return modell(int(n), einschaetzung)
        return modell(None, 10, "Kein Kandidat passt.", LIEFERANT_SCHRITT)
    return antwort


def einstellen(k, **anders) -> None:
    werte = dict(aktiv=True, modell="sonnet", zeitgrenze=120, max_je_lauf=20, tage_nachlauf=0, schwelle_sicher=None,
                 schwelle_mittel=None)
    werte.update(anders)
    for name, wert in werte.items():
        setattr(k, "recherche_" + name, wert)


@pytest.fixture
def fall(merkliste):
    """`fall(zahlungen, mails={...}, rohmails={...}, anhaenge=[...], **einstellungen)`: Merkliste samt Datenbank, SuchGmail."""
    def bau(zahlungen, mails=None, rohmails=None, anhaenge=(), **einstellungen):
        m = merkliste(list(anhaenge))
        m.zahlungen(zahlungen)
        m.service = SuchGmail({**m.service.nachrichten, **(mails or {})}, {}, rohmails=rohmails)
        einstellen(m.konfig, **einstellungen)
        return m
    return bau


def lauf(m, claude, heute=HEUTE):
    from belege import recherche

    return recherche.lauf(m.konfig, m.service, heute=heute, aufruf=claude)


def zeilen(m) -> list[dict]:
    if not m.bewegungen.exists():
        return []
    db = sqlite3.connect(m.bewegungen)
    db.row_factory = sqlite3.Row
    try:
        return [dict(z) for z in db.execute("SELECT * FROM recherche ORDER BY rowid")]
    except sqlite3.OperationalError:  # keine Tabelle: keine Zeile
        return []
    finally:
        db.close()


def cli_lauf(m, monkeypatch, claude, recherche: str | None = "aktiv = true\ntage_nachlauf = 0\n") -> tuple[int, list]:
    """`belege recherche` über die Kommandozeile; Gmail und claude als Attrappen. `recherche`: Abschnitt [recherche] (None: fehlt)."""
    from belege import cli, relevanz

    with open(m.config_pfad, "a", encoding="utf-8") as f:
        f.write('[zuordnung]\nab = "2026-01-01"\n' + ("" if recherche is None else "[recherche]\n" + recherche))
    verbindungen = []
    monkeypatch.setattr(cli.gmail, "verbinde", lambda *a, **kw: verbindungen.append(1) or m.service)
    monkeypatch.setattr(relevanz, "rufe", claude)
    return cli.main(["--config", str(m.config_pfad), "recherche"]), verbindungen


def test_vorbedingung_erfundene_rechnungen_sind_lesbar(merkliste):
    a = auslesen.lies(RECHNUNG_119, "rechnung.pdf", merkliste([]).konfig.regeln)
    assert (a.brutto, a.aussteller, a.rechnungsnummer, a.datum) == (Decimal("119.00"), "Musterhandel GmbH",
                                                                    "RE-2026-0042", "2026-12-14")
    assert auslesen.lies(RECHNUNG_99, "rechnung.pdf").brutto == Decimal("99.00")


# ---- feste Prüfungen, Deckel, Stufe ----------------------------------------------------------------------------------

def test_pruefe_alles_passt_deckel_85():
    from belege import recherche

    a = auslesen.Angaben(brutto=Decimal("119.00"), waehrung="EUR", aussteller="Musterhandel GmbH",
                         rechnungsnummer="RE-2026-0042", datum="2026-12-14")
    p = recherche.pruefe(offen(zahlung_a()), a)
    assert p.deckel == 85
    assert all(p.pruefungen[n] for n in ("betrag_exakt", "aussteller", "nummer", "tagesabstand"))


def test_pruefe_ohne_betragstreffer_hoechstens_39():
    from belege import recherche

    a = auslesen.Angaben(brutto=Decimal("99.00"), waehrung="EUR", aussteller="Musterhandel GmbH",
                         rechnungsnummer="RE-2026-0042", datum="2026-12-14")
    p = recherche.pruefe(offen(zahlung_a()), a)
    assert p.deckel == 39 and not p.pruefungen["betrag_exakt"]


def test_pruefe_nur_aussteller_ueber_namensbruecke():
    from belege import recherche
    from belege.erkennung import normiert

    a = auslesen.Angaben(aussteller="Muster Handel AG", datum="2026-03-01")
    z = offen(zahlung_a(zweck=""))
    assert recherche.pruefe(z, a).deckel == 0
    assert recherche.pruefe(z, a, {normiert("Musterhandel GmbH"): {"muster handel ag"}}).deckel == 20


def test_ac10_stufe_nur_mit_gesetzter_schwelle():
    from belege import recherche

    assert recherche.stufe(85, None, None) == "schwach"
    assert recherche.stufe(100, None, None) == "schwach"
    assert recherche.stufe(85, 90, 60) == "mittel"
    assert recherche.stufe(95, 90, 60) == "sicher"
    assert recherche.stufe(50, 90, 60) == "schwach"


def test_ac10_konfiguration_recherche(tmp_path):
    from belege import config

    p = tmp_path / "config.toml"
    p.write_text('[archiv]\ntyp = "lokal"\npfad = "archiv"\n', encoding="utf-8")
    k = config.lade(p)
    assert (k.recherche_aktiv, k.recherche_modell, k.recherche_zeitgrenze, k.recherche_max_je_lauf) == \
        (False, "sonnet", 120, 20)
    assert k.recherche_schwelle_sicher is None and k.recherche_schwelle_mittel is None
    p.write_text(p.read_text() + '[recherche]\naktiv = true\nmodell = "haiku"\nzeitgrenze = 60\nmax_je_lauf = 5\n'
                 'tage_nachlauf = 2\nschwelle_sicher = 90\nschwelle_mittel = 60\n', encoding="utf-8")
    k = config.lade(p)
    assert (k.recherche_aktiv, k.recherche_modell, k.recherche_zeitgrenze, k.recherche_max_je_lauf,
            k.recherche_tage_nachlauf, k.recherche_schwelle_sicher, k.recherche_schwelle_mittel) == \
        (True, "haiku", 60, 5, 2, 90, 60)


def test_abfragen_name_betrag_nummer_und_zeitfenster():
    from belege import recherche
    from belege.erkennung import normiert

    suchen = recherche.abfragen(offen(zahlung_a()), {normiert("Musterhandel GmbH"): {"muster handel ag"}})
    alles = " ".join(suchen).lower()
    for begriff in ('"musterhandel gmbh"', '"119,00"', '"119.00"', '"re-2026-0042"', '"muster handel ag"'):
        assert begriff in alles, begriff
    for q in suchen:
        nach, vor = re.search(r"after:(\S+)", q).group(1), re.search(r"before:(\S+)", q).group(1)
        assert nach.replace("/", "-") <= "2026-12-15" < vor.replace("/", "-")


# ---- Lauf ------------------------------------------------------------------------------------------------------------

def test_ac1_fund_mit_sicherheit_min_modell_deckel(fall):
    m = fall([zahlung_a()], {"m-rechnung": rechnungsmail("Ihre Rechnung RE-2026-0042", RECHNUNG_119)})
    claude = FakeClaude(waehle("Ihre Rechnung RE-2026-0042", 90))
    b = lauf(m, claude)
    (z,) = zeilen(m)
    assert (z["finom_id"], z["ausgang"], z["quelle"], z["mail_id"], z["teil_id"]) == \
        ("Z-A", "fund", "postfach", "m-rechnung", "1")
    assert z["sha256"] == hashlib.sha256(RECHNUNG_119).hexdigest()
    assert z["begruendung"] == BEGRUENDUNG and z["modell_wert"] == 90 and z["modell"] == "sonnet"
    assert z["deckel"] == 85 and z["sicherheit"] == min(90, z["deckel"])
    assert json.loads(z["pruefungen"])["betrag_exakt"] is True
    assert z["kandidaten_hash"] and z["zeitpunkt"]
    assert len(claude.aufrufe) == 1 and b.funde == 1 and b.fehler == 0


def test_ac2_betrag_weicht_ab_hoechstens_39(fall):
    m = fall([zahlung_a()], {"m-rechnung": rechnungsmail("Ihre Rechnung RE-2026-0042", RECHNUNG_99)})
    lauf(m, FakeClaude(waehle("Ihre Rechnung RE-2026-0042", 95)))
    (z,) = zeilen(m)
    assert z["ausgang"] == "fund" and z["modell_wert"] == 95
    assert z["deckel"] <= 39 and z["sicherheit"] <= 39


def test_zweiter_kandidat_nahe_am_besten_hoechstens_59(fall):
    mails = {"m-1": rechnungsmail("Ihre Rechnung RE-2026-0042", RECHNUNG_119),
             "m-2": rechnungsmail("Rechnung erneut gesendet", rechnung(zusatz=["Kopie"]), tag="2026-12-15")}
    m = fall([zahlung_a()], mails)
    lauf(m, FakeClaude(waehle("Ihre Rechnung RE-2026-0042", 95)))
    (z,) = zeilen(m)
    assert z["ausgang"] == "fund" and z["sicherheit"] <= 59


# ---- #369: Rechnungsbetrag neben einem höheren „zu zahlenden Betrag“ (offener Rest aus dem Vormonat) -------------------

def telefonrechnung(rechnungsbetrag="57,43", zu_zahlen="110,86", waehrung="€", posten="48,26") -> bytes:
    """Erfundene Telefonrechnung: der Zahlbetrag enthält einen offenen Rest, abgebucht wird nur der Rechnungsbetrag."""
    return text_pdf(["Beispielfon GmbH", "Funkweg 1", "12345 Musterstadt", "USt-IdNr.: DE222222222", "",
                     "Erfunden Kunde GmbH", "Testgasse 2, 54321 Beispielort", "Kundennummer 4711-0815",
                     "Rechnung Nr. BF-2026-1106", "Rechnungsdatum: 06.11.2026", "Leistungsdatum: 06.11.2026",
                     f"Grundgebühr Tarif M {posten} {waehrung}", "Zwischensumme Nettobetrag 48,26",
                     f"MwSt 19 % 9,17 {waehrung}", f"Rechnungsbetrag {rechnungsbetrag} {waehrung}",
                     f"Offener Betrag aus Vormonat 53,43 {waehrung}", f"Zu zahlender Betrag {zu_zahlen} {waehrung}",
                     f"Der Rechnungsbetrag in Höhe von {rechnungsbetrag} {waehrung} wird am 19.11.2026 eingezogen."])


def zahlung_tel(betrag=-5743) -> dict:
    return {**zahlung("Z-T", "2026-11-19", betrag, "Beispielfon GmbH", "Kd-Nr. 4711-0815 RG-Nr. BF-2026-1106"),
            "datum": "2026-11-19"}


def test_369_summenbetraege_nennt_rechnungsbetrag_und_zahlbetrag():
    from belege import erkennung

    text = erkennung.pdf_text(telefonrechnung())
    assert auslesen.lies(telefonrechnung(), "rechnung.pdf").brutto == Decimal("110.86")  # Ausgangslage: höchste Summe
    summen = auslesen.summenbetraege(text)
    assert {Decimal("57.43"), Decimal("110.86")} <= summen
    assert Decimal("48.26") not in summen and Decimal("53.43") not in summen  # Posten, Netto, Rest: kein Summenwort


def test_369_rechnungsbetrag_gleich_zahlung_zaehlt_als_betrag_exakt():
    from belege import erkennung, recherche

    a = auslesen.lies(telefonrechnung(), "rechnung.pdf")
    summen = auslesen.summenbetraege(erkennung.pdf_text(telefonrechnung()))
    assert recherche.pruefe(offen(zahlung_tel()), a).pruefungen["betrag_exakt"] is False
    p = recherche.pruefe(offen(zahlung_tel()), a, summen=summen)
    assert p.pruefungen["betrag_exakt"] and p.pruefungen["nummer"] and p.deckel == 85


@pytest.mark.parametrize("betrag", [-4826, -5343])  # Posten und offener Rest stehen nicht hinter einem Summenwort
def test_369_betrag_ohne_summenwort_zaehlt_nicht(betrag):
    from belege import erkennung, recherche

    a = auslesen.lies(telefonrechnung(), "rechnung.pdf")
    summen = auslesen.summenbetraege(erkennung.pdf_text(telefonrechnung()))
    p = recherche.pruefe(offen(zahlung_tel(betrag)), a, summen=summen)
    assert not p.pruefungen["betrag_exakt"] and p.deckel <= 39


@pytest.mark.parametrize("zeile", [
    "Summe netto 84,03", "Gesamt netto 84,03", "Total netto: 84,03", "Summe (netto) 84,03", "Netto Gesamt 84,03",
    "Gesamtbetrag exkl. MwSt 84,03", "Summe ohne MwSt 84,03", "Total before tax 84,03", "Total excl. VAT 84,03",
    "Total 19% MwSt 84,03", "Summe Positionen 84,03", "Summe 5 Stück 84,03", "Summe Rabatt 84,03",
    "Rabatt Gesamt 84,03", "Endbetrag Steuer 84,03", "Summe Zwischenstand 84,03"])
def test_369_netto_steuer_rabatt_und_posten_sind_kein_summenbetrag(zeile):
    """Gegenprüfung: Ein Zusatzwort zwischen Summenwort und Betrag (netto, ohne Steuer, Rabatt, Posten) macht aus der
    Zeile keinen Rechnungsbetrag; sonst bekäme eine Zahlung über den Nettobetrag „Betrag exakt“."""
    summen = auslesen.summenbetraege(f"{zeile}\nGesamtbetrag 100,00")
    assert Decimal("84.03") not in summen and Decimal("100.00") in summen


@pytest.mark.parametrize("zeile", ["Gesamtbetrag inkl. MwSt 84,03", "Summe brutto 84,03", "Rechnungsbetrag: 84,03 EUR",
                                   "Zu zahlender Betrag (EUR) 84,03", "Gesamt 75,00 9,03 84,03",
                                   "Gesamtbetrag inkl. 19 % MwSt 84,03", "Gesamtbetrag vom 12.03.2026: 84,03 EUR",
                                   "Rechnungsbetrag zahlbar bis 01.02. 84,03"])
def test_369_summenbetrag_mit_unschaedlichem_zusatz_zaehlt(zeile):
    assert Decimal("84.03") in auslesen.summenbetraege(zeile)


def test_369_fremde_waehrung_summe_zaehlt_nicht_als_euro():
    from belege import erkennung, recherche

    pdf = telefonrechnung(waehrung="USD")
    a = auslesen.lies(pdf, "rechnung.pdf")
    assert a.waehrung == "USD"
    p = recherche.pruefe(offen(zahlung_tel()), a, summen=auslesen.summenbetraege(erkennung.pdf_text(pdf)))
    assert not p.pruefungen["betrag_exakt"]


def test_369_lauf_rechnungsnummer_und_rechnungsbetrag_ergibt_sicheren_fund(fall):
    """Wie gemeldet: Modell sicher, Rechnungsnummer im Zweck, Rechnungsbetrag genau; dazu die Rechnung des Vormonats."""
    vormonat = telefonrechnung().replace(b"BF-2026-1106", b"BF-2026-1006").replace(b"06.11.2026", b"06.10.2026")
    mails = {"m-nov": rechnungsmail("Ihre Rechnung", telefonrechnung(), von="Beispielfon <rechnung@fon.example>",
                                    tag="2026-11-12"),
             "m-okt": rechnungsmail("Ihre Rechnung", vormonat, von="Beispielfon <rechnung@fon.example>", tag="2026-10-12")}
    m = fall([zahlung_tel()], mails, schwelle_sicher=60)
    lauf(m, FakeClaude(waehle("BF-2026-1106", 99)), heute=date(2026, 11, 30))
    (z,) = zeilen(m)
    assert (z["ausgang"], z["mail_id"]) == ("fund", "m-nov")
    assert json.loads(z["pruefungen"])["betrag_exakt"] is True
    assert z["sicherheit"] >= 60 and z["stufe"] == "sicher"


def test_ac3_kandidat_ausserhalb_der_menge_ist_fehler_lauf_geht_weiter(fall):
    andere = zahlung("Z-B", "2026-12-10", -2500, "Unbekannt Shop", "")
    m = fall([zahlung_a(), andere], {"m-rechnung": rechnungsmail("Ihre Rechnung RE-2026-0042", RECHNUNG_119)})
    claude = FakeClaude(modell(7, 90))
    b = lauf(m, claude)
    assert [(z["finom_id"], z["ausgang"]) for z in zeilen(m)] == [("Z-B", "nicht_gefunden")]
    assert len(claude.aufrufe) == 1 and b.fehler == 1


def test_ac4_zahlungsdienst_ohne_kandidat_im_portal_abrufen(fall, monkeypatch):
    from belege import zuordnung

    monkeypatch.setattr(zuordnung, "ZAHLUNGSDIENSTE", (*zuordnung.ZAHLUNGSDIENSTE, "beispielpay"))
    m = fall([zahlung("Z-P", "2026-12-12", -4999, "BEISPIELPAY Europe", "")])
    claude = FakeClaude(modell(1))
    lauf(m, claude)
    (z,) = zeilen(m)
    assert (z["ausgang"], z["naechster_schritt"]) == ("nicht_gefunden", PORTAL_SCHRITT)
    assert claude.aufrufe == []


def test_ac5_ohne_kandidat_beim_lieferanten_anfordern(fall):
    m = fall([zahlung("Z-B", "2026-12-10", -2500, "Unbekannt Shop", "")])
    claude = FakeClaude(modell(1))
    b = lauf(m, claude)
    (z,) = zeilen(m)
    assert (z["ausgang"], z["naechster_schritt"]) == ("nicht_gefunden", LIEFERANT_SCHRITT)
    assert claude.aufrufe == [] and b.nicht_gefunden == 1


def test_ac6_unveraenderte_kandidaten_nicht_neu_fragen_neue_mail_schon(fall):
    andere = zahlung("Z-B", "2026-12-10", -2500, "Unbekannt Shop", "")
    m = fall([zahlung_a(), andere], {"m-rechnung": rechnungsmail("Ihre Rechnung RE-2026-0042", RECHNUNG_119)})
    claude = FakeClaude(waehle("Ihre Rechnung RE-2026-0042"))
    lauf(m, claude)
    b = lauf(m, claude)
    assert len(claude.aufrufe) == 1 and len(zeilen(m)) == 2 and b.unveraendert == 2

    m.service.nachrichten["m-neu"] = rechnungsmail("Zahlungserinnerung RE-2026-0042", rechnung(zusatz=["Erinnerung"]),
                                                   tag="2026-12-16")
    lauf(m, claude)
    assert len(claude.aufrufe) == 2
    assert [z["finom_id"] for z in zeilen(m)].count("Z-A") == 2 and len(zeilen(m)) == 3


FEHLER = {
    "kein-json": claude_antwort(roh="Ich habe den passenden Beleg gefunden."),
    "feld-fehlt": claude_antwort(roh=json.dumps({"kandidat": 1, "begruendung": BEGRUENDUNG})),
    "einschaetzung-140": modell(1, 140),
    "zeitgrenze": subprocess.TimeoutExpired(["claude"], 120),
    "exit-1": claude_antwort(code=1),
    "fehlermeldung": claude_antwort(fehler=True),
    "claude-fehlt": FileNotFoundError(2, "Programm fehlt", "claude"),
}


@pytest.mark.parametrize("antwort", FEHLER.values(), ids=FEHLER.keys())
def test_ac7_fehler_ohne_zeile_lauf_bricht_nicht_ab(fall, monkeypatch, antwort):
    m = fall([zahlung_a()], {"m-rechnung": rechnungsmail("Ihre Rechnung RE-2026-0042", RECHNUNG_119)})
    code, _ = cli_lauf(m, monkeypatch, FakeClaude(antwort))
    assert code == 0 and zeilen(m) == []


def test_ac7_ungueltiges_utf8_ohne_zeile_lauf_geht_weiter(fall, monkeypatch):
    """Gegenprüfung: `subprocess.run(text=True)` wirft bei ungültigem UTF-8 aus `claude -p` einen UnicodeDecodeError."""
    andere = zahlung("Z-B", "2026-12-10", -2500, "Unbekannt Shop", "")
    m = fall([zahlung_a(), andere], {"m-rechnung": rechnungsmail("Ihre Rechnung RE-2026-0042", RECHNUNG_119)})
    claude = FakeClaude(UnicodeDecodeError("utf-8", b"\xff", 0, 1, "invalid start byte"))
    code, _ = cli_lauf(m, monkeypatch, claude)
    assert code == 0 and len(claude.aufrufe) == 1
    assert [(z["finom_id"], z["ausgang"]) for z in zeilen(m)] == [("Z-B", "nicht_gefunden")]


def test_ac7_gmail_fehler_ohne_zeile_lauf_geht_weiter(fall, monkeypatch):
    m = fall([zahlung_a()], {"m-rechnung": rechnungsmail("Ihre Rechnung RE-2026-0042", RECHNUNG_119)})

    def kaputt(*a, **kw):
        raise ConnectionError("Gmail (Attrappe) nicht erreichbar")
    monkeypatch.setattr(m.service, "list", kaputt)
    code, _ = cli_lauf(m, monkeypatch, FakeClaude(modell(1)))
    assert code == 0 and zeilen(m) == []


def test_ac7_ohne_attrappe_fehlt_claude(fall):
    m = fall([zahlung_a()], {"m-rechnung": rechnungsmail("Ihre Rechnung RE-2026-0042", RECHNUNG_119)})
    b = lauf(m, None)  # relevanz.rufe ist in Tests gesperrt: wie ein fehlendes Programm
    assert zeilen(m) == [] and b.fehler == 1


def test_ac8_hoechstens_max_je_lauf_die_neuesten(fall):
    liste = [zahlung(f"Z-{i:02d}", f"2026-11-{i:02d}", -1000 - i, "Unbekannt Shop", "") for i in range(1, 26)]
    m = fall(liste)
    lauf(m, FakeClaude(modell(1)))
    assert sorted(z["finom_id"] for z in zeilen(m)) == [f"Z-{i:02d}" for i in range(6, 26)]


def test_tage_nachlauf_juengste_zahlungen_noch_nicht(fall):
    m = fall([zahlung("Z-ALT", "2026-12-20", -1000, "Unbekannt Shop", ""),
              zahlung("Z-NEU", "2026-12-25", -1000, "Unbekannt Shop", "")], tage_nachlauf=3)
    lauf(m, FakeClaude(modell(1)))
    assert [z["finom_id"] for z in zeilen(m)] == ["Z-ALT"]


def test_ac9_eingaenge_werden_nicht_bearbeitet(fall):
    m = fall([zahlung("Z-EIN", "2026-12-10", 50000, "Kunde Beispiel AG", ""),
              zahlung("Z-AUS", "2026-12-10", -2500, "Unbekannt Shop", "")])
    lauf(m, FakeClaude(modell(1)))
    assert [z["finom_id"] for z in zeilen(m)] == ["Z-AUS"]


def test_ac10_stufe_im_lauf(fall):
    mails = {"m-rechnung": rechnungsmail("Ihre Rechnung RE-2026-0042", RECHNUNG_119)}
    m = fall([zahlung_a()], mails)
    lauf(m, FakeClaude(waehle("Ihre Rechnung RE-2026-0042", 90)))
    assert zeilen(m)[0]["stufe"] not in ("sicher", "mittel")

    m = fall([zahlung_a()], mails, schwelle_sicher=90, schwelle_mittel=60)
    lauf(m, FakeClaude(waehle("Ihre Rechnung RE-2026-0042", 90)))
    (z,) = zeilen(m)
    assert z["sicherheit"] == 85 and z["stufe"] == "mittel"


def test_197_spaeter_gesetzte_schwelle_stuft_vorhandene_funde_neu(fall):
    mails = {"m-rechnung": rechnungsmail("Ihre Rechnung RE-2026-0042", RECHNUNG_119)}
    m = fall([zahlung_a()], mails)
    claude = FakeClaude(waehle("Ihre Rechnung RE-2026-0042", 90))
    lauf(m, claude)
    assert zeilen(m)[0]["stufe"] == "schwach"
    einstellen(m.konfig, schwelle_sicher=80)
    b = lauf(m, claude)
    (z,) = zeilen(m)
    assert (z["sicherheit"], z["stufe"]) == (85, "sicher") and len(claude.aufrufe) == 1 and b.unveraendert == 1
    einstellen(m.konfig, schwelle_sicher=None)
    lauf(m, claude)
    assert zeilen(m)[0]["stufe"] == "schwach"


def test_ac11_aufruf_nur_read_ohne_schluessel_ordner_danach_weg(fall, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-erfunden-0000")
    monkeypatch.setenv("ANTHROPIC_AUTH_TOKEN", "erfunden-token")
    m = fall([zahlung_a()], {"m-rechnung": rechnungsmail("Ihre Rechnung RE-2026-0042", RECHNUNG_119)},
             modell="haiku", zeitgrenze=77)
    claude = FakeClaude(waehle("Ihre Rechnung RE-2026-0042"))
    lauf(m, claude)
    (a,) = claude.aufrufe
    befehl = a.befehl
    assert os.path.basename(befehl[0]) == "claude"
    assert "-p" in befehl and "--no-session-persistence" in befehl
    assert befehl[befehl.index("--settings") + 1] == '{"outputStyle":"default"}'  # #497: Stil der Einstellung aus
    assert befehl[befehl.index("--output-format") + 1] == "json"
    assert befehl[befehl.index("--allowedTools") + 1] == "Read"
    assert befehl[befehl.index("--model") + 1] == "haiku" and a.zeitgrenze == 77
    assert not any("Bash" in x or "dangerously" in x or "bypassPermissions" in x or "sk-ant" in x for x in befehl)
    assert "ANTHROPIC_API_KEY" not in a.env and "ANTHROPIC_AUTH_TOKEN" not in a.env
    assert befehl[befehl.index("--add-dir") + 1] == str(a.ordner)
    assert a.dateien  # die Kandidaten liegen im Wegwerf-Ordner
    assert not a.ordner.exists()
    assert zeilen(m)[0]["modell"] == "haiku"


PRIVAT = ("Muster Versand", "versand@muster.example", "Weihnachtspaket", "paket-rechnung", "119", "Musterhandel",
          "RE-2026-0042")


@pytest.mark.parametrize("antwort", [claude_antwort(code=1), claude_antwort(roh="kein JSON"), None],
                         ids=["exit-1", "kein-json", "erfolg"])
def test_ac12_ausgabe_und_protokoll_nur_art_und_zahl(fall, monkeypatch, caplog, capsys, antwort):
    caplog.set_level(logging.DEBUG)
    daten = rechnung(aussteller="Musterhandel GmbH", zusatz=["Versand durch Muster Versand"])
    mails = {"m-paket": rechnungsmail("Ihr Weihnachtspaket", daten, von="Muster Versand <versand@muster.example>",
                                      dateiname="paket-rechnung.pdf")}
    m = fall([zahlung_a(), zahlung("Z-B", "2026-12-10", -2500, "Unbekannt Shop", "")], mails)
    code, _ = cli_lauf(m, monkeypatch, FakeClaude(antwort if antwort is not None else waehle("Weihnachtspaket")))
    assert code == 0
    aus = capsys.readouterr()
    gemeldet = "\n".join([caplog.text, aus.out, aus.err])
    assert re.search(r"\d", aus.out)  # Zahlen werden genannt
    for teil in PRIVAT:
        assert teil not in gemeldet, teil


@pytest.mark.parametrize("abschnitt", [None, "aktiv = false\n"], ids=["fehlt", "false"])
def test_ac13_abgeschaltet_tut_nichts(fall, monkeypatch, capsys, abschnitt):
    m = fall([zahlung_a()], {"m-rechnung": rechnungsmail("Ihre Rechnung RE-2026-0042", RECHNUNG_119)})
    claude = FakeClaude(modell(1))
    m.service.suchen.clear()
    code, verbindungen = cli_lauf(m, monkeypatch, claude, abschnitt)
    assert code == 0
    assert claude.aufrufe == [] and verbindungen == [] and m.service.suchen == []
    assert zeilen(m) == []
    assert "abgeschaltet" in capsys.readouterr().out


def _bestand(m) -> dict:
    db = sqlite3.connect(m.bewegungen)
    try:
        da = {z[0] for z in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        tabellen = {t: db.execute(f"SELECT * FROM {t} ORDER BY 1, 2").fetchall()
                    for t in ("transaktion", "zuordnung", "ohne_beleg", "beleg_angaben", "datev_deckung") if t in da}
    finally:
        db.close()
    index = m.konfig.index_pfad.read_bytes() if m.konfig.index_pfad.exists() else None
    archiv = {n: (m.konfig.archiv_pfad / n).read_bytes() for n in m.archiv_dateien()}
    return {"tabellen": tabellen, "merkliste": m.zustand_roh(), "index": index, "archiv": archiv}


def test_ac14_nur_recherche_bekommt_zeilen(fall):
    m = fall([zahlung_a(), zahlung("Z-B", "2026-12-10", -2500, "Unbekannt Shop", ""),
              zahlung("Z-ALT", "2026-12-01", -700, "Beispiel Software GmbH", "")],
             {"m-rechnung": rechnungsmail("Ihre Rechnung RE-2026-0042", RECHNUNG_119)}, anhaenge=anhaenge_standard())
    from conftest import zahlungen_anlegen

    zahlungen_anlegen(m.bewegungen, [], zugeordnet=("Z-ALT",))
    vorher = _bestand(m)
    lauf(m, FakeClaude(waehle("Ihre Rechnung RE-2026-0042")))
    assert _bestand(m) == vorher
    assert {(z["finom_id"], z["ausgang"]) for z in zeilen(m)} == {("Z-A", "fund"), ("Z-B", "nicht_gefunden")}


def test_ac17_rechnung_nur_als_link(fall, monkeypatch):
    from email.message import EmailMessage

    from test_gmail import mail_ohne_anhang

    link = "https://rechnung.example.test/abc"
    text = f"Guten Tag,\nIhre Rechnung: {link}\nViele Grüße\nBeispielfunk GmbH"
    roh = EmailMessage()
    roh["From"], roh["To"], roh["Subject"] = "Beispielfunk GmbH <rechnung@beispielfunk.example>", \
        "buchhaltung@muster.example", "Ihre Rechnung Dezember"
    roh["Date"], roh["Message-ID"] = "Mon, 14 Dec 2026 10:00:00 +0100", "<173-17@beispielfunk.example>"
    roh.set_content(text)
    mail = mail_ohne_anhang("Ihre Rechnung Dezember", text, ms=ms("2026-12-14"))
    mail["payload"]["headers"][0]["value"] = "Beispielfunk GmbH <rechnung@beispielfunk.example>"
    m = fall([zahlung("Z-F", "2026-12-15", -2999, "Beispielfunk GmbH", "Kundennr 4711")], {"m-link": mail},
             rohmails={"m-link": roh.as_bytes()})
    netz = []

    def kein_netz(*a, **kw):
        netz.append(a)
        raise OSError("kein Netz im Test")
    monkeypatch.setattr(socket, "create_connection", kein_netz)
    monkeypatch.setattr(socket.socket, "connect", kein_netz)
    lauf(m, FakeClaude(waehle("Ihre Rechnung Dezember", 80)))
    (z,) = zeilen(m)
    assert (z["ausgang"], z["mail_id"], z["teil_id"], z["naechster_schritt"]) == \
        ("fund", "m-link", "mail", LINK_SCHRITT)
    assert not any(isinstance(v, str) and ("rechnung.example.test" in v or "https://" in v) for v in z.values())
    assert netz == []


# ==== #177: Funde lesen für den Kasten „Passt einer dieser Belege?“ (docs/specs/fast/recherche-funde-kasten.md, AC-1) ====
# Schnittstelle: `recherche.lies_funde(pfad) -> dict` (finom_id -> neueste Zeile der Tabelle `recherche` als Abbildung
# mit den Feldern aus `FELDER`); nur lesend, fehlende Datei, fehlende Tabelle oder unlesbare Datenbank: leeres Ergebnis.

def _recherche_db_177(pfad, zeilen: list[dict]) -> None:
    from belege import recherche

    db = sqlite3.connect(pfad)
    db.execute(recherche.TABELLE)
    for z in zeilen:
        db.execute(f"INSERT INTO recherche ({', '.join(recherche.FELDER)}) VALUES ({', '.join('?' * len(recherche.FELDER))})",
                   [z.get(f) for f in recherche.FELDER])
    db.commit()
    db.close()


def test_177_ac1_je_zahlung_nur_die_neueste_zeile_und_nichts_geschrieben(tmp_path):
    from belege import recherche

    pfad = tmp_path / "bewegungen.sqlite"
    _recherche_db_177(pfad, [
        {"finom_id": "Z-A", "zeitpunkt": "2026-12-20T05:17:00+00:00", "ausgang": "fund", "quelle": "postfach",
         "sha256": "a" * 64, "mail_id": "m-alt", "teil_id": "1", "sicherheit": 30, "stufe": "schwach",
         "begruendung": "Alter Fund.", "naechster_schritt": "zuordnen"},
        {"finom_id": "Z-B", "zeitpunkt": "2026-12-21T05:17:00+00:00", "ausgang": "nicht_gefunden",
         "naechster_schritt": LIEFERANT_SCHRITT},
        {"finom_id": "Z-A", "zeitpunkt": "2026-12-22T05:17:00+00:00", "ausgang": "fund", "quelle": "merkliste",
         "sha256": "b" * 64, "mail_id": "m-neu", "teil_id": "1", "sicherheit": 80, "stufe": "mittel",
         "begruendung": BEGRUENDUNG, "naechster_schritt": "zuordnen"},
    ])
    vorher = pfad.read_bytes()
    funde = recherche.lies_funde(pfad)
    assert set(funde) == {"Z-A", "Z-B"}
    a, b = funde["Z-A"], funde["Z-B"]
    assert (a["sha256"], a["mail_id"], a["stufe"], a["sicherheit"], a["begruendung"], a["quelle"]) == \
        ("b" * 64, "m-neu", "mittel", 80, BEGRUENDUNG, "merkliste")
    assert (b["ausgang"], b["naechster_schritt"], b["sha256"]) == ("nicht_gefunden", LIEFERANT_SCHRITT, None)
    assert pfad.read_bytes() == vorher  # nur lesend
    assert sorted(p.name for p in tmp_path.iterdir()) == ["bewegungen.sqlite"]


def test_177_ac1_ohne_tabelle_ohne_datei_oder_unlesbar_leer_und_nichts_angelegt(tmp_path):
    from belege import recherche

    fehlt = tmp_path / "fehlt.sqlite"
    assert recherche.lies_funde(fehlt) == {}
    assert not fehlt.exists()

    ohne = tmp_path / "ohne-tabelle.sqlite"
    db = sqlite3.connect(ohne)
    db.execute("CREATE TABLE transaktion (finom_id)")
    db.commit()
    db.close()
    vorher = ohne.read_bytes()
    assert recherche.lies_funde(ohne) == {}
    assert ohne.read_bytes() == vorher
    db = sqlite3.connect(ohne)
    assert [z[0] for z in db.execute("SELECT name FROM sqlite_master")] == ["transaktion"]  # keine Tabelle angelegt
    db.close()

    kaputt = tmp_path / "kaputt.sqlite"
    kaputt.write_bytes(b"keine Datenbank, nur erfundener Text" * 100)
    assert recherche.lies_funde(kaputt) == {}
    assert kaputt.read_bytes() == b"keine Datenbank, nur erfundener Text" * 100


# ==== #175: Messung (docs/specs/fast/recherche-messen.md, AC-1 bis AC-11) ============================================
#
# Schnittstelle (belege.recherche), zur Laufzeit nachgeschlagen:
# - `messen(k, service, *, anzahl=40, aufruf=None) -> Messung`: nur lesend, unabhängig von `[recherche] aktiv`.
# - `Messung(zaehler={}, modell=[], regel=[])` (alle Felder mit Vorgabe):
#   `zaehler[(gruppe, art)] -> int`, Gruppen "Regel-Paare" (nummer, eindeutig), "von Hand" (manuell, nachgereicht), "G";
#   Arten in P: "richtig", "falsch", "nicht_gefunden", "fehler", "wahr_unter_kandidaten"; in G: "fehlgriff",
#   "nicht_gefunden", "fehler". Fehlende Schlüssel zählen 0.
#   `modell` und `regel`: je Fund ein Tupel (sicherheit, art, pruefungen) mit art "richtig" | "falsch" (P) | "g" (Fund in G),
#   pruefungen: dict der festen Prüfungen (Namen aus PUNKTE, dazu "zweiter_nahe").
# - `schwellen(ergebnisse: list[(sicherheit, richtig: bool)]) -> (sicher, mittel)`, None = leer.
# - `bericht(messung) -> list[str]`: nur Zahlen; nennt "Regel-Paare", "von Hand", "Gegenprobe", die Bänder "0–9" …
#   "90–100", die Prüfungen (Namen aus PUNKTE), Zeilen "Schwellen Modell: sicher <n|–>, mittel <n|–>" und
#   "Schwellen Regel: …", eine Zeile ab "Vergleich" mit "Regel gleich gut oder besser" oder "Modell vorn"; Schlusszeile
#   "Nichts geändert.".
# - CLI: `belege recherche --messen [--anzahl N]` gibt die Zeilen von `bericht` aus.

ZEIT = "2026-12-20T05:17:00+00:00"


def komma(cent: int) -> str:
    return f"{abs(cent) / 100:.2f}".replace(".", ",")


def beleg_fuer(cent: int, nummer: str, aussteller: str, tag: str) -> bytes:
    """Erfundene Rechnung über den Betrag der Zahlung, datiert einen Tag vor dem Zahltag."""
    euro = Decimal(abs(cent)) / 100
    netto = (euro / Decimal("1.19")).quantize(Decimal("0.01"))
    datum = (date.fromisoformat(tag) - timedelta(days=1)).strftime("%d.%m.%Y")
    return rechnung(komma(cent), f"{netto:.2f}".replace(".", ","), f"{euro - netto:.2f}".replace(".", ","), nummer, datum,
                    aussteller)


def paar(fid, tag, cent, partei, regel, *, nummer="RE-2026-0042", zweck=None, aussteller=None, von=None, betreff=None,
         dateiname="rechnung.pdf", belege=None, weitere=()) -> dict:
    """Ein erfundenes bestätigtes Paar: Zahlung, Mail `m-<fid>` mit den Belegen (Teil 1, 2 …) und weiteren Anhängen."""
    aussteller = aussteller or partei
    belege = list(belege) if belege is not None else [beleg_fuer(cent, nummer, aussteller, tag)]
    beleg_tag = (date.fromisoformat(tag) - timedelta(days=1)).isoformat()
    mail = rechnungsmail(betreff or f"Ihre Rechnung über {komma(cent)} EUR", belege[0],
                         von=von or f"{aussteller} <rechnung@beleg.example>", tag=beleg_tag, dateiname=dateiname)
    namen = [dateiname]
    for n, d in enumerate([*belege[1:], *weitere], 2):
        mail["payload"]["parts"].append({"partId": str(n), "mimeType": "application/pdf", "filename": f"anhang-{n}.pdf",
                                         "body": {"data": b64(d)}})
        namen.append(f"anhang-{n}.pdf")
    return {"zahlung": zahlung(fid, tag, cent, partei, nummer if zweck is None else zweck), "regel": regel,
            "belege": [(d, str(i), namen[i - 1]) for i, d in enumerate(belege, 1)], "mail_id": f"m-{fid}", "mail": mail}


def messbestand(fall, paare, *, sonst=(), mails=None, anhaenge=()):
    """Zahlungen, Mails, Zuordnung (zuordnung.Speicher) und Archiv-Index (Quelle gmail, quell_id "<mail>/<teil>")."""
    from belege import manifest, zuordnung

    m = fall([p["zahlung"] for p in paare] + list(sonst), {**{p["mail_id"]: p["mail"] for p in paare}, **(mails or {})},
             anhaenge=anhaenge, aktiv=False)
    for p in paare:
        z, belege = p["zahlung"], [(hashlib.sha256(d).hexdigest(), d, teil, name) for d, teil, name in p["belege"]]
        zuordnung.Speicher(m.bewegungen).speichere(
            {s: auslesen.lies(d, name, m.konfig.regeln) for s, d, _, name in belege},
            [(z["finom_id"], s, abs(z["betrag"]) // len(belege), p["regel"]) for s, *_ in belege], ZEIT)
        for s, d, teil, name in belege:
            manifest.anhaengen(m.konfig.index_pfad, manifest.Eintrag(
                sha256=s, groesse=len(d), mime="application/pdf", format="pdf", dateiname=name, quelle="gmail",
                quell_id=f"{p['mail_id']}/{teil}", empfangen_am=None, aufgenommen_am=ZEIT))
    return m


def messen(m, claude, **kw):
    from belege import recherche

    return recherche.messen(m.konfig, m.service, aufruf=claude, **kw)


def zahl(mess, gruppe: str, art: str) -> int:
    return mess.zaehler.get((gruppe, art), 0)


def in_p(liste) -> list:
    return [e for e in liste if e[1] in ("richtig", "falsch")]


def betrag_in(eingabe: str) -> str:
    """Betrag der Zahlung aus der Eingabe ans Modell, mit Komma ("119,00")."""
    return re.search(r"(?m)^Zahlung vom \S+: (\d+\.\d\d) EUR", eingabe).group(1).replace(".", ",")


def waehle_wahr(einschaetzung: int = 90):
    """Wählt den Kandidaten mit dem Betreff „Ihre Rechnung über <Betrag der Zahlung> EUR“, sonst keinen."""
    return lambda eingabe: waehle(f"über {betrag_in(eingabe)} EUR", einschaetzung)(eingabe)


def je_betrag(antworten: dict, sonst=None):
    """Antwort je Betrag der Zahlung ("119,00"); Funktionen bekommen die Eingabe."""
    def antwort(eingabe: str):
        a = antworten.get(betrag_in(eingabe), sonst if sonst is not None else modell(None, 10, "Kein Kandidat passt.",
                                                                                     LIEFERANT_SCHRITT))
        return a(eingabe) if callable(a) else a
    return antwort


def deckel_von(m, p, daten=None, gelernt=None) -> int:
    from belege import recherche

    return recherche.pruefe(offen(p["zahlung"]), auslesen.lies(daten or p["belege"][0][0], "rechnung.pdf",
                                                             m.konfig.regeln), gelernt).deckel


def test_messen_ac1_richtig_je_gruppe_im_band_min_90_deckel(fall):
    a = paar("Z-A", "2026-12-15", -11900, "Musterhandel GmbH", "nummer")
    b = paar("Z-B", "2026-12-12", -5950, "Beispielwerk AG", "manuell", nummer="BW-2026-0815", zweck="")
    m = messbestand(fall, [a, b])
    claude = FakeClaude(waehle("Ihre Rechnung über", 90))
    mess = messen(m, claude)
    assert zahl(mess, "Regel-Paare", "richtig") == 1 and zahl(mess, "von Hand", "richtig") == 1
    assert zahl(mess, "Regel-Paare", "falsch") == 0 and zahl(mess, "von Hand", "falsch") == 0
    assert zahl(mess, "Regel-Paare", "wahr_unter_kandidaten") + zahl(mess, "von Hand", "wahr_unter_kandidaten") == 2
    assert sorted(s for s, _, _ in mess.modell) == sorted(min(90, deckel_von(m, p)) for p in (a, b))
    assert {art for _, art, _ in mess.modell} == {"richtig"}
    assert len(claude.aufrufe) == 2  # in G bleibt kein Kandidat: kein Aufruf


def test_messen_ac2_zweite_rechnung_derselben_mail_ist_fehlgriff(fall):
    zweite = beleg_fuer(-11900, "RE-2026-0043", "Musterhandel GmbH", "2026-12-15")
    a = paar("Z-A", "2026-12-15", -11900, "Musterhandel GmbH", "nummer", weitere=[zweite])
    m = messbestand(fall, [a])
    mess = messen(m, FakeClaude(waehle("Dateiname: anhang-2.pdf", 90)))
    assert zahl(mess, "Regel-Paare", "falsch") == 1 and zahl(mess, "Regel-Paare", "richtig") == 0
    assert zahl(mess, "Regel-Paare", "wahr_unter_kandidaten") == 1
    ((s, art, _),) = in_p(mess.modell)
    assert art == "falsch" and s == min(90, deckel_von(m, a, zweite))


AGB = text_pdf(["Musterhandel GmbH", "Allgemeine Geschäftsbedingungen", "Stand 2026"])
ANDERE = rechnung(nummer="RE-2026-0050", datum="14.11.2026")


def test_messen_ac3_fund_in_gegenprobe_ist_fehlgriff_ohne_wahre_mail(fall):
    a = paar("Z-A", "2026-12-15", -11900, "Musterhandel GmbH", "nummer", weitere=[AGB])
    andere = {"m-andere": rechnungsmail("Rechnung RE-2026-0050", ANDERE, tag="2026-11-14")}
    m = messbestand(fall, [a], mails=andere)

    def antwort(eingabe):
        return waehle("Ihre Rechnung über", 90)(eingabe) if "Ihre Rechnung über" in eingabe else modell(1, 80)
    claude = FakeClaude(antwort)
    mess = messen(m, claude)
    assert zahl(mess, "Regel-Paare", "richtig") == 1
    assert zahl(mess, "G", "fehlgriff") == 1 and [art for _, art, _ in mess.modell].count("g") == 1
    assert len(claude.aufrufe) == 2
    (g,) = [x for x in claude.aufrufe if a["belege"][0][0] not in x.dateien.values()]
    assert AGB not in g.dateien.values() and ANDERE in g.dateien.values()


def test_messen_ac3_gegenprobe_ohne_kandidat_kein_aufruf_nicht_gefunden(fall):
    m = messbestand(fall, [paar("Z-A", "2026-12-15", -11900, "Musterhandel GmbH", "nummer", weitere=[AGB])])
    claude = FakeClaude(waehle("Ihre Rechnung über", 90))
    mess = messen(m, claude)
    assert len(claude.aufrufe) == 1
    assert zahl(mess, "G", "nicht_gefunden") == 1 and zahl(mess, "G", "fehlgriff") == 0
    assert [art for _, art, _ in mess.modell] == ["richtig"]


def test_messen_ac4_namensbruecke_ohne_das_gemessene_paar(fall):
    a = paar("Z-A", "2026-12-15", -11900, "Kartendienst Nord", "nummer", aussteller="Musterhandel GmbH", zweck="")
    m = messbestand(fall, [a])
    mess = messen(m, FakeClaude(waehle_wahr()))
    (eintrag,) = in_p(mess.modell)
    assert eintrag[1] == "richtig" and eintrag[2]["aussteller"] is False
    assert all(p["aussteller"] is False for _, _, p in in_p(mess.regel))


def test_messen_ac4_namensbruecke_aus_zweitem_paar_trifft_zu(fall):
    a = paar("Z-A", "2026-12-15", -11900, "Kartendienst Nord", "nummer", aussteller="Musterhandel GmbH", zweck="")
    b = paar("Z-B", "2026-12-08", -9900, "Kartendienst Nord", "nummer", aussteller="Musterhandel GmbH", zweck="",
             nummer="RE-2026-0031")
    m = messbestand(fall, [a, b])
    mess = messen(m, FakeClaude(waehle_wahr()))
    richtige = [p for _, art, p in mess.modell if art == "richtig"]
    assert len(richtige) == 2 and all(p["aussteller"] is True for p in richtige)


def test_messen_ac5_fehler_gezaehlt_messung_geht_weiter(fall):
    paare = [paar("Z-1", "2026-12-15", -11900, "Musterhandel GmbH", "nummer"),
             paar("Z-2", "2026-12-12", -9900, "Beispielwerk AG", "nummer", nummer="BW-2026-0815"),
             paar("Z-3", "2026-12-10", -5950, "Muster Versand", "nummer", nummer="MV-2026-0007"),
             paar("Z-4", "2026-12-08", -4900, "Beispielbau KG", "nummer", nummer="BB-2026-0009")]
    m = messbestand(fall, paare)
    claude = FakeClaude(je_betrag({"119,00": claude_antwort(roh="Ich habe den Beleg gefunden."), "99,00": modell(7, 90),
                                   "59,50": claude_antwort(code=1), "49,00": waehle("Ihre Rechnung über", 90)}))
    mess = messen(m, claude)
    assert zahl(mess, "Regel-Paare", "fehler") == 3
    assert zahl(mess, "Regel-Paare", "richtig") == 1 and zahl(mess, "Regel-Paare", "falsch") == 0
    assert len(claude.aufrufe) == 4


def cli_messen(m, monkeypatch, claude, *argumente) -> tuple[int, list]:
    """`belege recherche --messen …` über die Kommandozeile mit `[recherche] aktiv = false`."""
    from belege import cli, relevanz

    with open(m.config_pfad, "a", encoding="utf-8") as f:
        f.write('[zuordnung]\nab = "2026-01-01"\n[recherche]\naktiv = false\ntage_nachlauf = 0\n')
    verbindungen = []
    monkeypatch.setattr(cli.gmail, "verbinde", lambda *a, **kw: verbindungen.append(1) or m.service)
    monkeypatch.setattr(relevanz, "rufe", claude)
    return cli.main(["--config", str(m.config_pfad), "recherche", "--messen", *argumente]), verbindungen


@pytest.mark.parametrize("antwort", [claude_antwort(roh="kein JSON"), modell(7, 90), claude_antwort(code=1)],
                         ids=["kein-json", "kandidat-ausserhalb", "exit-1"])
def test_messen_ac5_cli_endet_mit_exit_code_0(fall, monkeypatch, capsys, antwort):
    m = messbestand(fall, [paar("Z-A", "2026-12-15", -11900, "Musterhandel GmbH", "nummer")])
    code, _ = cli_messen(m, monkeypatch, FakeClaude(antwort))
    assert code == 0 and "Nichts geändert." in capsys.readouterr().out


@pytest.mark.parametrize("weitere, nahe", [
    (rechnung("99,00", "83,19", "15,81"), False),  # zweiter ohne Betragstreffer: höchstens 39
    (rechnung(datum="14.01.2026", zusatz=["Kopie"]), True),  # zweiter ohne Tagesabstand: 10 unter dem besten
    (rechnung(zusatz=["Kopie"]), None),  # zwei gleich hohe Deckel
], ids=["eindeutig", "zweiter-nahe", "gleichstand"])
def test_messen_ac6_regel_hoechster_deckel_eindeutig(fall, weitere, nahe):
    from belege import recherche

    a = paar("Z-A", "2026-12-15", -11900, "Musterhandel GmbH", "nummer", weitere=[weitere])
    m = messbestand(fall, [a])
    mess = messen(m, FakeClaude(modell(None, 10, "Kein Kandidat passt.", LIEFERANT_SCHRITT)))
    if nahe is None:
        assert in_p(mess.regel) == []
        return
    ((s, art, p),) = in_p(mess.regel)
    deckel = deckel_von(m, a)
    assert art == "richtig" and p["zweiter_nahe"] is nahe
    assert s == (min(deckel, recherche.ZWEITER) if nahe else deckel)


def _ergebnisse(*gruppen) -> list:
    """(anzahl, sicherheit, richtig) -> Liste (sicherheit, richtig)."""
    return [(s, r) for n, s, r in gruppen for _ in range(n)]


@pytest.mark.parametrize("ergebnisse, erwartet", [
    (_ergebnisse((12, 85, True), (1, 75, False), (3, 25, False)), (80, 30)),
    (_ergebnisse((12, 85, True), (1, 95, False)), (None, 0)),
    (_ergebnisse((9, 85, True)), (None, None)),
    (_ergebnisse((12, 45, True), (12, 95, True)), (60, 0)),
    (_ergebnisse((20, 35, True)), (None, 0)),
    (_ergebnisse((12, 85, True), (2, 85, False)), (None, None)),
], ids=["fehlgriff-75", "fehlgriff-95", "nur-9-richtige", "boden-60", "nichts-ab-60", "praezision-unter-90"])
def test_messen_ac7_schwellenregel(ergebnisse, erwartet):
    from belege import recherche

    assert recherche.schwellen(ergebnisse) == erwartet


def _schwellen_zeile(zeilen: list[str], weg: str) -> str:
    (z,) = [z for z in zeilen if z.startswith(f"Schwellen {weg}")]
    return z


def test_messen_ac7_fehlgriffe_aus_g_zaehlen_in_beide_regeln():
    from belege import recherche

    leer = dict.fromkeys([*recherche.PUNKTE, "zweiter_nahe"], False)
    richtig = [(85, "richtig", dict(leer)) for _ in range(12)]
    ohne = recherche.bericht(recherche.Messung(modell=list(richtig)))
    assert "sicher 60" in _schwellen_zeile(ohne, "Modell") and "mittel 0" in _schwellen_zeile(ohne, "Modell")
    hoch = recherche.bericht(recherche.Messung(modell=[*richtig, (90, "g", dict(leer))]))
    assert "sicher –" in _schwellen_zeile(hoch, "Modell")
    tief = recherche.bericht(recherche.Messung(modell=[*richtig, (50, "g", dict(leer)), (50, "g", dict(leer))]))
    assert "sicher 60" in _schwellen_zeile(tief, "Modell") and "mittel –" in _schwellen_zeile(tief, "Modell")
    regel = recherche.bericht(recherche.Messung(regel=[*richtig, (90, "g", dict(leer))]))
    assert "sicher –" in _schwellen_zeile(regel, "Regel")


def test_messen_ac8_cli_trotz_schalter_aus_nur_zahlen(fall, monkeypatch, caplog, capsys):
    caplog.set_level(logging.DEBUG)
    a = paar("Z-A", "2026-12-15", -11900, "Musterhandel GmbH", "nummer", von="Muster Versand <versand@muster.example>",
             betreff="Rechnung RE-2026-0042", dateiname="paket-rechnung.pdf")
    b = paar("Z-B", "2026-12-12", -5950, "Beispielwerk AG", "manuell", nummer="BW-2026-0815", zweck="")
    m = messbestand(fall, [a, b])
    claude = FakeClaude(modell(1, 90))
    code, verbindungen = cli_messen(m, monkeypatch, claude, "--anzahl", "2")
    assert code == 0 and claude.aufrufe and verbindungen
    aus = capsys.readouterr()
    assert "abgeschaltet" not in aus.out
    for teil in ("Regel-Paare", "von Hand", "Gegenprobe", "0–9", "90–100", "betrag_exakt", "Schwellen Modell",
                 "Schwellen Regel", "Vergleich"):
        assert teil in aus.out, teil
    assert aus.out.strip().splitlines()[-1] == "Nichts geändert."
    gemeldet = "\n".join([caplog.text, aus.out, aus.err])
    privat = ("Muster Versand", "versand@muster.example", "RE-2026-0042", "paket-rechnung", "119", "Musterhandel",
              "Beispielwerk", "Z-A", "Z-B", hashlib.sha256(a["belege"][0][0]).hexdigest()[:12])
    for teil in privat:
        assert teil not in gemeldet, teil


def test_messen_ablage_schreibt_datei_nur_mit_option(fall, monkeypatch, capsys, tmp_path):
    a = paar("Z-A", "2026-12-15", -11900, "Musterhandel GmbH", "nummer")
    m = messbestand(fall, [a])
    ordner = tmp_path / "ablage"
    code, _ = cli_messen(m, monkeypatch, FakeClaude(modell(1, 90)), "--anzahl", "1", "--ablage", str(ordner))
    assert code == 0
    dateien = list(ordner.iterdir())
    assert len(dateien) == 1 and dateien[0].name == f"recherche-messung-{date.today().isoformat()}.txt"
    inhalt = dateien[0].read_text(encoding="utf-8")
    assert inhalt == capsys.readouterr().out
    assert inhalt.strip().splitlines()[-1] == "Nichts geändert."
    assert "Musterhandel" not in inhalt and "Z-A" not in inhalt


def test_messen_ohne_ablage_schreibt_keine_datei(fall, monkeypatch, tmp_path):
    m = messbestand(fall, [paar("Z-A", "2026-12-15", -11900, "Musterhandel GmbH", "nummer")])
    vorher = set(Path(m.config_pfad).parent.rglob("recherche-messung-*"))
    cli_messen(m, monkeypatch, FakeClaude(modell(1, 90)), "--anzahl", "1")
    assert set(Path(m.config_pfad).parent.rglob("recherche-messung-*")) == vorher == set()


def test_messen_ac9_nichts_wird_geschrieben(fall):
    paare = [paar("Z-1", "2026-12-15", -11900, "Musterhandel GmbH", "nummer"),
             paar("Z-2", "2026-12-12", -9900, "Beispielwerk AG", "manuell", nummer="BW-2026-0815"),
             paar("Z-3", "2026-12-08", -4900, "Beispielbau KG", "nummer", nummer="BB-2026-0009")]
    andere = {"m-andere": rechnungsmail("Angebot", rechnung(aussteller="Beispielbau KG", nummer="BB-2026-0077"),
                                        von="Beispielbau KG <angebot@beispielbau.example>", tag="2026-11-20")}
    m = messbestand(fall, paare, mails=andere, anhaenge=anhaenge_standard())

    def antwort(eingabe):
        if "über 99,00 EUR" in eingabe:
            return claude_antwort(code=1)
        return waehle_wahr()(eingabe) if f"über {betrag_in(eingabe)} EUR" in eingabe else modell(1, 80)
    roh = {p: p.read_bytes() for p in (m.bewegungen, m.konfig.zustand_pfad, m.konfig.index_pfad)}
    vorher = _bestand(m)
    mess = messen(m, FakeClaude(antwort))
    assert zahl(mess, "G", "fehlgriff") >= 1 and zahl(mess, "von Hand", "fehler") == 1
    assert zahl(mess, "Regel-Paare", "richtig") == 2
    assert {p: p.read_bytes() for p in roh} == roh and _bestand(m) == vorher
    db = sqlite3.connect(m.bewegungen)
    try:
        assert db.execute("SELECT 1 FROM sqlite_master WHERE name = 'recherche'").fetchone() is None
    finally:
        db.close()


def test_messen_ac10_nur_die_neuesten_bestaetigten_ausgaben_mit_einem_beleg(fall):
    name = "Musterhandel GmbH"
    paare = [paar("Z-1", "2026-12-01", -11900, name, "nummer", nummer="RE-2026-0001"),
             paar("Z-2", "2026-12-05", -9900, name, "eindeutig", nummer="RE-2026-0002"),
             paar("Z-3", "2026-12-10", -5950, name, "manuell", nummer="RE-2026-0003"),
             paar("Z-EIN", "2026-12-20", 11900, name, "nummer", nummer="RE-2026-0004"),
             paar("Z-SAMMEL", "2026-12-22", -23800, name, "nummer", nummer="RE-2026-0005",
                  belege=[beleg_fuer(-11900, "RE-2026-0101", name, "2026-12-22"),
                          beleg_fuer(-11900, "RE-2026-0102", name, "2026-12-22")]),
             paar("Z-NAME", "2026-12-24", -4900, name, "name", nummer="RE-2026-0006")]
    m = messbestand(fall, paare)
    claude = FakeClaude(modell(None, 10, "Kein Kandidat passt.", LIEFERANT_SCHRITT))
    mess = messen(m, claude, anzahl=2)
    tage = {re.search(r"(?m)^Zahlung vom (\S+):", a.eingabe).group(1) for a in claude.aufrufe}
    assert tage == {"2026-12-10", "2026-12-05"}
    assert zahl(mess, "Regel-Paare", "nicht_gefunden") == 1 and zahl(mess, "von Hand", "nicht_gefunden") == 1


def _vergleich(modell_liste, regel_liste) -> str:
    from belege import recherche

    (z,) = [z for z in recherche.bericht(recherche.Messung(modell=modell_liste, regel=regel_liste))
            if z.startswith("Vergleich")]
    return z


def _richtige(n: int, sicherheit: int = 85) -> list:
    from belege import recherche

    return [(sicherheit, "richtig", dict.fromkeys([*recherche.PUNKTE, "zweiter_nahe"], False)) for _ in range(n)]


@pytest.mark.parametrize("modell_n, regel_n, regel_vorn", [(12, 12, True), (12, 14, True), (12, 11, False),
                                                           (12, 5, False), (9, 0, True)],
                         ids=["gleichstand", "regel-mehr", "modell-mehr", "regel-ohne-schwelle", "modell-ohne-schwelle"])
def test_messen_ac11_vergleichszeile(modell_n, regel_n, regel_vorn):
    zeile = _vergleich(_richtige(modell_n), _richtige(regel_n))
    if regel_vorn:
        assert "Regel gleich gut oder besser" in zeile and "Modell vorn" not in zeile
    else:
        assert "Modell vorn" in zeile and "Regel gleich gut oder besser" not in zeile


def test_messen_bericht_endet_mit_nichts_geaendert():
    from belege import recherche

    zeilen = recherche.bericht(recherche.Messung())
    assert zeilen[-1] == "Nichts geändert."


# ==== #176: DATEV-Belege ohne Zahlung als Kandidatenquelle (docs/specs/eingang/beleg-recherche-datev.md) ===============
#
# Schnittstelle (belege.recherche), Signaturen laut Spec nicht festgelegt, hier gewählt:
# - `datev_bestand(k, frei=()) -> list`: Rest des Bestandsordners `k.bestand` (Elemente mit `.dateiname`, `.daten`,
#   `.sha256`, `.angaben`); `frei`: Prüfsummen, deren Deckung in `datev_deckung` nicht zählt (Messung). Fehlt der Ordner
#   oder ist er nicht lesbar: OSError (der Lauf zählt das als einen Fehler und geht ohne DATEV weiter).
# - `kandidaten(zahlung, gelernt, service, merkliste, regeln, datev=())`: `datev` ist das Ergebnis von `datev_bestand`.
# - `MAX_DATEV = 4`; Quelle "datev"; naechster_schritt "Beleg liegt bei DATEV"; Messgruppe "DATEV".
# Nur erfundene Daten.

DATEV_SCHRITT = "Beleg liegt bei DATEV"
DATEV_PRIVAT = ("muster-rechnung-0042", "119", "Musterhandel", "RE-2026-0042")


def bestand_anlegen(m, dateien: dict, name: str = "datev-bestand") -> Path:
    """Erfundener Bestandsordner neben der Konfiguration; `k.bestand` zeigt darauf."""
    ordner = Path(m.config_pfad).parent / name
    ordner.mkdir(parents=True, exist_ok=True)
    for n, daten in dateien.items():
        (ordner / n).parent.mkdir(parents=True, exist_ok=True)
        (ordner / n).write_bytes(daten)
    m.konfig.bestand = ordner
    return ordner


def bestand_roh(ordner: Path) -> dict:
    return {p.relative_to(ordner).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(ordner.rglob("*")) if p.is_file()}


def datev_ks(m, z=None, *, merkliste=None, gelernt=None, **kw) -> list:
    """Kandidaten wie im Lauf: Bestand einmal lesen, dann `kandidaten(..., datev=...)`."""
    from belege import recherche

    bestand = recherche.datev_bestand(m.konfig)
    return recherche.kandidaten(offen(z or zahlung_a()), gelernt or {}, m.service, merkliste or {}, m.konfig.regeln,
                                datev=bestand, **kw)


def mit_bestand_in_config(m, ordner: Path) -> None:
    with open(m.config_pfad, "a", encoding="utf-8") as f:
        f.write(f'[erkennung]\nbestand = "{ordner}"\n')


def test_datev_ac1_fund_aus_bestand_quelle_datev_sicherheit_min_modell_deckel(fall):
    m = fall([zahlung_a()])
    bestand_anlegen(m, {"muster-rechnung-0042.pdf": RECHNUNG_119})
    claude = FakeClaude(waehle("Quelle: datev", 90))
    b = lauf(m, claude)
    (z,) = zeilen(m)
    assert (z["finom_id"], z["ausgang"], z["quelle"]) == ("Z-A", "fund", "datev")
    assert z["sha256"] == hashlib.sha256(RECHNUNG_119).hexdigest()
    assert not z["mail_id"] and not z["teil_id"]
    assert z["naechster_schritt"] == DATEV_SCHRITT  # das Programm überschreibt die Antwort des Modells ("zuordnen")
    assert z["deckel"] == 85 and z["sicherheit"] == min(90, z["deckel"])
    assert len(claude.aufrufe) == 1 and b.funde == 1 and b.fehler == 0


def test_datev_ac2_betrag_weicht_ab_hoechstens_39_auch_bei_modell_95(fall):
    m = fall([zahlung_a()])
    bestand_anlegen(m, {"abweichend.pdf": RECHNUNG_99})
    lauf(m, FakeClaude(waehle("Quelle: datev", 95)))
    (z,) = zeilen(m)
    assert z["ausgang"] == "fund" and z["quelle"] == "datev" and z["modell_wert"] == 95
    assert z["deckel"] <= 39 and z["sicherheit"] <= 39


def test_datev_ac3_vergebene_dateien_sind_kein_kandidat_und_werden_nicht_gelesen(fall, monkeypatch):
    from belege import bestandsspeicher, manifest, zuordnung

    andere = [zahlung("Z-X", "2026-12-10", -2500, "Unbekannt Shop", ""), zahlung("Z-Y", "2026-12-11", -2600, "Unbekannt Shop", "")]
    m = fall([zahlung_a(), *andere])
    dateien = {n: rechnung(zusatz=[n]) for n in ("zugeordnet", "gedeckt", "archiviert", "frei")}
    shas = {n: hashlib.sha256(d).hexdigest() for n, d in dateien.items()}
    bestand_anlegen(m, {f"{n}.pdf": d for n, d in dateien.items()})
    zuordnung.Speicher(m.bewegungen).speichere({}, [("Z-X", shas["zugeordnet"], 11900, "name")], ZEIT)
    zuordnung.Speicher(m.bewegungen).decke([("Z-Y", shas["gedeckt"], 11900, "datev")], ZEIT)
    d = dateien["archiviert"]
    manifest.anhaengen(m.konfig.index_pfad, manifest.Eintrag(
        sha256=shas["archiviert"], groesse=len(d), mime="application/pdf", format="pdf", dateiname="archiviert.pdf",
        quelle="gmail", quell_id="m-alt/1", empfangen_am=None, aufgenommen_am=ZEIT))
    gelesen = []
    echt = bestandsspeicher.lies
    monkeypatch.setattr(bestandsspeicher, "lies", lambda daten, name, regeln=None: gelesen.append(name) or echt(daten, name, regeln))
    assert [x.sha256 for x in datev_ks(m)] == [shas["frei"]]
    assert gelesen == ["frei.pdf"]  # für die übrigen wird lies nicht aufgerufen


def test_datev_ac4_gleiche_datei_im_postfach_zaehlt_als_datev_datei(fall):
    """#369 (statt „zählt nur im Postfach“): die Datei liegt schon bei DATEV, ein Zuordnen darf sie nicht archivieren."""
    m = fall([zahlung_a()], {"m-rechnung": rechnungsmail("Ihre Rechnung RE-2026-0042", RECHNUNG_119)})
    bestand_anlegen(m, {"muster-rechnung-0042.pdf": RECHNUNG_119})
    (k,) = datev_ks(m)
    assert (k.quelle, k.sha256, k.fund.mail_id, k.fund.teil_id) == ("datev", hashlib.sha256(RECHNUNG_119).hexdigest(), "", "")


def test_369_rechnung_auch_im_datev_bestand_ergibt_sicheren_datev_fund(fall):
    """Wie am Server: der Mailanhang liegt identisch im DATEV-Bestand; Fund „Beleg liegt bei DATEV“, ohne Mailbezug."""
    mails = {"m-nov": rechnungsmail("Ihre Rechnung", telefonrechnung(), von="Beispielfon <rechnung@fon.example>",
                                    tag="2026-11-12")}
    m = fall([zahlung_tel()], mails, schwelle_sicher=60)
    bestand_anlegen(m, {"beispielfon-1106.pdf": telefonrechnung()})
    lauf(m, FakeClaude(waehle("BF-2026-1106", 99)), heute=date(2026, 11, 30))
    (z,) = zeilen(m)
    assert (z["ausgang"], z["quelle"], z["mail_id"], z["teil_id"]) == ("fund", "datev", None, None)
    assert z["sha256"] == hashlib.sha256(telefonrechnung()).hexdigest() and z["naechster_schritt"] == DATEV_SCHRITT
    assert json.loads(z["pruefungen"])["betrag_exakt"] is True and z["stufe"] == "sicher"


def test_datev_ac5_hoechstens_vier_hinter_dem_postfach_mit_hoechstem_deckel(fall):
    from belege import recherche

    vielfalt = {  # Deckel: 85, 70, 75, 60, 65, 50 (immer mit Betragstreffer)
        "d1": rechnung(zusatz=["d1"]),
        "d2": rechnung(nummer="RE-2026-0099", zusatz=["d2"]),
        "d3": rechnung(datum="14.01.2026", zusatz=["d3"]),
        "d4": rechnung(nummer="RE-2026-0099", datum="14.01.2026", zusatz=["d4"]),
        "d5": rechnung(aussteller="Andere Firma AG", zusatz=["d5"]),
        "d6": rechnung(aussteller="Andere Firma AG", nummer="RE-2026-0099", zusatz=["d6"]),
    }
    m = fall([zahlung_a()], {"m-post": rechnungsmail("Ihre Rechnung RE-2026-0042", rechnung(zusatz=["Post"]))})
    bestand_anlegen(m, {f"{n}.pdf": d for n, d in vielfalt.items()})
    ks = datev_ks(m)
    assert recherche.MAX_DATEV == 4
    assert [k.quelle for k in ks] == ["postfach", "datev", "datev", "datev", "datev"]
    erwartet = [hashlib.sha256(vielfalt[n]).hexdigest() for n in ("d1", "d3", "d2", "d5")]  # Deckel 85, 75, 70, 65
    assert [k.sha256 for k in ks[1:]] == erwartet


def test_datev_ac6_nur_tagesabstand_und_unlesbare_dateien_sind_kein_kandidat(fall):
    m = fall([zahlung_a()])
    nur_tag = rechnung("50,00", "42,02", "7,98", "XY-1", aussteller="Andere Firma AG")
    bestand_anlegen(m, {"nur-tag.pdf": nur_tag, "scan.pdf": b"%PDF-kaputt \x00\x01 kein lesbarer Inhalt"})
    assert datev_ks(m) == []


def test_datev_ac7_nur_datev_kandidat_fragt_das_modell(fall):
    m = fall([zahlung_a()])
    bestand_anlegen(m, {"r.pdf": RECHNUNG_119})
    claude = FakeClaude(modell(None, 10, "Kein Kandidat passt.", LIEFERANT_SCHRITT))
    b = lauf(m, claude)
    assert len(claude.aufrufe) == 1 and b.nicht_gefunden == 1


def test_datev_ac7_ohne_kandidaten_bleibt_es_bei_nicht_gefunden_ohne_aufruf(fall):
    m = fall([zahlung_a()])
    bestand_anlegen(m, {"unpassend.pdf": rechnung("50,00", "42,02", "7,98", "XY-1", aussteller="Andere Firma AG",
                                                   datum="01.03.2026")})
    claude = FakeClaude(modell(1))
    lauf(m, claude)
    (z,) = zeilen(m)
    assert claude.aufrufe == [] and z["ausgang"] == "nicht_gefunden" and z["naechster_schritt"] == LIEFERANT_SCHRITT


def test_datev_ac8_unveraenderte_menge_nicht_neu_fragen_neue_datei_schon(fall):
    m = fall([zahlung_a()])
    ordner = bestand_anlegen(m, {"r.pdf": RECHNUNG_119})
    claude = FakeClaude(waehle("Quelle: datev"))
    lauf(m, claude)
    b = lauf(m, claude)
    assert len(claude.aufrufe) == 1 and len(zeilen(m)) == 1 and b.unveraendert == 1
    (ordner / "neu.pdf").write_bytes(rechnung(zusatz=["Neu"]))
    lauf(m, claude)
    assert len(claude.aufrufe) == 2 and len(zeilen(m)) == 2


def test_datev_ac8_ohne_datev_kandidaten_bleibt_der_hash_wie_vorher(fall):
    """Zeile aus der Zeit vor #176 (Hash nur aus dem Postfach) wird mit leerem Bestandsordner nicht neu gefragt."""
    m = fall([zahlung_a()], {"m-rechnung": rechnungsmail("Ihre Rechnung RE-2026-0042", RECHNUNG_119)})
    claude = FakeClaude(waehle("Ihre Rechnung RE-2026-0042"))
    lauf(m, claude)  # ohne Bestand
    bestand_anlegen(m, {"unpassend.pdf": rechnung("50,00", "42,02", "7,98", "XY-1", aussteller="Andere Firma AG",
                                                   datum="01.03.2026")})
    b = lauf(m, claude)
    assert len(claude.aufrufe) == 1 and b.unveraendert == 1 and len(zeilen(m)) == 1


def test_datev_ac9_ohne_bestand_dieselben_zeilen_exit_0(fall, monkeypatch):
    m = fall([zahlung_a()], {"m-rechnung": rechnungsmail("Ihre Rechnung RE-2026-0042", RECHNUNG_119)})
    code, _ = cli_lauf(m, monkeypatch, FakeClaude(waehle("Ihre Rechnung RE-2026-0042")))
    (z,) = zeilen(m)
    assert code == 0 and (z["ausgang"], z["quelle"]) == ("fund", "postfach")


def test_datev_ac9_fehlender_ordner_ein_fehler_lauf_geht_ohne_datev_weiter(fall, caplog):
    caplog.set_level(logging.DEBUG)
    m = fall([zahlung_a()], {"m-rechnung": rechnungsmail("Ihre Rechnung RE-2026-0042", RECHNUNG_119)})
    fehlt = Path(m.config_pfad).parent / "gibt-es-nicht-datev"
    m.konfig.bestand = fehlt
    b = lauf(m, FakeClaude(waehle("Ihre Rechnung RE-2026-0042")))
    (z,) = zeilen(m)
    assert (z["ausgang"], z["quelle"]) == ("fund", "postfach") and b.fehler == 1
    assert "gibt-es-nicht-datev" not in caplog.text and str(fehlt) not in caplog.text


def test_datev_ac9_fehlender_ordner_cli_exit_0_ohne_pfad(fall, monkeypatch, caplog, capsys):
    caplog.set_level(logging.DEBUG)
    m = fall([zahlung_a()], {"m-rechnung": rechnungsmail("Ihre Rechnung RE-2026-0042", RECHNUNG_119)})
    fehlt = Path(m.config_pfad).parent / "gibt-es-nicht-datev"
    mit_bestand_in_config(m, fehlt)
    code, _ = cli_lauf(m, monkeypatch, FakeClaude(waehle("Ihre Rechnung RE-2026-0042")))
    aus = capsys.readouterr()
    assert code == 0 and [z["ausgang"] for z in zeilen(m)] == ["fund"]
    assert "gibt-es-nicht-datev" not in "\n".join([caplog.text, aus.out, aus.err])
    assert re.search(r"Fehler\D*1|1\D*Fehler", aus.out, re.I)  # Zahl der Fehler, nicht der Pfad


def test_datev_ac10_nur_recherche_bekommt_zeilen_bestandsordner_unveraendert(fall):
    m = fall([zahlung_a(), zahlung("Z-B", "2026-12-10", -2500, "Unbekannt Shop", "")], anhaenge=anhaenge_standard())
    ordner = bestand_anlegen(m, {"r.pdf": RECHNUNG_119, "unterordner/x.pdf": rechnung(zusatz=["x"])})
    vorher, ordner_vorher = _bestand(m), bestand_roh(ordner)
    lauf(m, FakeClaude(waehle("Quelle: datev")))
    assert _bestand(m) == vorher and bestand_roh(ordner) == ordner_vorher
    assert {(z["finom_id"], z["ausgang"], z["quelle"]) for z in zeilen(m)} == \
        {("Z-A", "fund", "datev"), ("Z-B", "nicht_gefunden", None)}


@pytest.mark.parametrize("antwort", [claude_antwort(code=1), None], ids=["fehler", "fund"])
def test_datev_ac11_ausgabe_und_protokoll_nur_art_und_zahl(fall, monkeypatch, caplog, capsys, antwort):
    caplog.set_level(logging.DEBUG)
    m = fall([zahlung_a()])
    ordner = bestand_anlegen(m, {"muster-rechnung-0042.pdf": RECHNUNG_119})
    mit_bestand_in_config(m, ordner)
    code, _ = cli_lauf(m, monkeypatch, FakeClaude(antwort if antwort is not None else waehle("Quelle: datev")))
    aus = capsys.readouterr()
    gemeldet = "\n".join([caplog.text, aus.out, aus.err])
    assert code == 0 and re.search(r"\d", aus.out)
    assert [z["quelle"] for z in zeilen(m)] == ([] if antwort is not None else ["datev"])
    for teil in (*DATEV_PRIVAT, str(ordner)):
        assert teil not in gemeldet, teil


# ---- Messung: Gruppe "DATEV" (P und G) -----------------------------------------------------------------------------

def datev_messbestand(fall, *, zusatz_dateien=(), postfach=None):
    """Zwei erfundene Zahlungen mit Deckung in `datev_deckung`; ihre Dateien liegen im Bestand (beide passen zu beiden)."""
    from belege import zuordnung

    zahlungen = [zahlung("Z-D1", "2026-12-15", -11900, "Musterhandel GmbH", "RE-2026-0042"),
                 zahlung("Z-D2", "2026-12-14", -11900, "Musterhandel GmbH", "RE-2026-0042")]
    d = {"d1": rechnung(zusatz=["d1"]), "d2": rechnung(zusatz=["d2"])}
    m = fall(zahlungen, postfach or {}, aktiv=False)
    ordner = bestand_anlegen(m, {"d1.pdf": d["d1"], "d2.pdf": d["d2"], **dict(zusatz_dateien)})
    s = zuordnung.Speicher(m.bewegungen)
    s.decke([("Z-D1", hashlib.sha256(d["d1"]).hexdigest(), 11900, "datev"),
             ("Z-D2", hashlib.sha256(d["d2"]).hexdigest(), 11900, "datev")], ZEIT)
    return m, d, ordner


def kandidaten_je_aufruf(eingabe_liste) -> list[int]:
    return [len(re.findall(r"(?m)^Kandidat \d+\b", a.eingabe)) for a in eingabe_liste]


def test_datev_messen_ac12_gruppe_datev_wahre_datei_ist_kandidat_andere_deckungen_schliessen_aus(fall):
    m, d, _ = datev_messbestand(fall)
    claude = FakeClaude(waehle("Quelle: datev", 90))
    mess = messen(m, claude)
    assert zahl(mess, "DATEV", "richtig") == 2 and zahl(mess, "DATEV", "falsch") == 0
    assert zahl(mess, "DATEV", "wahr_unter_kandidaten") == 2
    # nur die eigene Datei je Zahlung; die Datei der anderen ist durch deren Deckung ausgeschlossen
    assert kandidaten_je_aufruf(claude.aufrufe) == [1, 1]


def test_datev_messen_ac13_gegenprobe_ohne_wahre_datei_kein_aufruf_ohne_rest(fall):
    m, d, _ = datev_messbestand(fall)
    claude = FakeClaude(waehle("Quelle: datev", 90))
    mess = messen(m, claude)
    assert len(claude.aufrufe) == 2  # nur P; die Gegenprobe hat keinen Kandidaten und fragt nicht
    assert zahl(mess, "G", "fehlgriff") == 0 and zahl(mess, "G", "nicht_gefunden") >= 2


def test_datev_messen_ac13_gegenprobe_schliesst_gleiche_datei_aus_dem_postfach_aus_fund_ist_fehlgriff(fall):
    from belege import zuordnung

    dritte = rechnung(zusatz=["Dritte"])
    m = fall([zahlung("Z-D1", "2026-12-15", -11900, "Musterhandel GmbH", "RE-2026-0042")],
             {"m-gleich": rechnungsmail("Ihre Rechnung RE-2026-0042", RECHNUNG_119)}, aktiv=False)
    bestand_anlegen(m, {"wahr.pdf": RECHNUNG_119, "dritte.pdf": dritte})
    zuordnung.Speicher(m.bewegungen).decke([("Z-D1", hashlib.sha256(RECHNUNG_119).hexdigest(), 11900, "datev")], ZEIT)
    claude = FakeClaude(waehle("Quelle: datev", 80))
    mess = messen(m, claude)
    assert zahl(mess, "DATEV", "wahr_unter_kandidaten") == 1  # als Postfach-Treffer oder DATEV-Datei, einmal
    assert zahl(mess, "G", "fehlgriff") == 1
    assert kandidaten_je_aufruf(claude.aufrufe)[-1] == 1  # Gegenprobe: nur die dritte Datei, nicht die wahre
    assert hashlib.sha256(dritte).hexdigest() != hashlib.sha256(RECHNUNG_119).hexdigest()


def test_datev_messen_ac14_funde_gehen_in_dieselben_baender_bericht_nennt_gruppe(fall):
    from belege import recherche

    m, _, _ = datev_messbestand(fall)
    mess = messen(m, FakeClaude(waehle("Quelle: datev", 90)))
    assert len(in_p(mess.modell)) == 2 and all(e[1] == "richtig" for e in in_p(mess.modell))
    assert len(in_p(mess.regel)) == 2
    zeilen_ = recherche.bericht(mess)
    assert any(re.fullmatch(r"P DATEV: richtig 2, falsch 0, nicht gefunden 0, Fehler 0, wahrer Beleg unter Kandidaten 2", z)
               for z in zeilen_)
    assert zeilen_[-1] == "Nichts geändert."


def test_datev_messen_ac14_cli_nur_zahlen_nichts_geschrieben(fall, monkeypatch, caplog, capsys):
    caplog.set_level(logging.DEBUG)
    m, _, ordner = datev_messbestand(fall)
    mit_bestand_in_config(m, ordner)
    vorher, ordner_vorher = _bestand(m), bestand_roh(ordner)
    roh = {p: p.read_bytes() for p in (m.bewegungen, m.konfig.zustand_pfad)}
    code, _ = cli_messen(m, monkeypatch, FakeClaude(waehle("Quelle: datev", 90)))
    aus = capsys.readouterr()
    assert code == 0 and aus.out.strip().splitlines()[-1] == "Nichts geändert."
    assert re.search(r"DATEV: richtig 2, falsch 0", aus.out)
    gemeldet = "\n".join([caplog.text, aus.out, aus.err])
    for teil in ("Musterhandel", "RE-2026-0042", "Z-D1", "Z-D2", "d1.pdf", str(ordner)):
        assert teil not in gemeldet, teil
    assert {p: p.read_bytes() for p in roh} == roh and _bestand(m) == vorher and bestand_roh(ordner) == ordner_vorher
    db = sqlite3.connect(m.bewegungen)
    try:
        assert db.execute("SELECT 1 FROM sqlite_master WHERE name = 'recherche'").fetchone() is None
    finally:
        db.close()


# ==== #179: Fund ablehnen und Zählung für die Probezeit (docs/specs/fast/recherche-ablehnen.md, AC-1, AC-3, AC-6, AC-7) ====
# Schnittstelle (belege.recherche), zur Laufzeit nachgeschlagen:
# - Tabelle `ablehnung` (finom_id, sha256, kandidaten_hash, stufe, sicherheit, zeitpunkt), nur einfügen; `lehne_ab` legt sie
#   bei Bedarf an (CREATE TABLE IF NOT EXISTS).
# - `lehne_ab(pfad, zeile, *, zeitpunkt=None) -> bool`: `zeile` ist die Zeile der Tabelle `recherche` (Abbildung mit
#   finom_id, sha256, kandidaten_hash, stufe, sicherheit); Stufe, Sicherheit und Hash kommen allein aus ihr. True, wenn eine
#   Zeile geschrieben wurde; False (nichts geschrieben), wenn es sie für (finom_id, sha256, kandidaten_hash) schon gibt oder
#   die Stufe nicht "sicher" oder "mittel" ist. `zeitpunkt` None: jetzt (UTC, wie `kern.jetzt_utc`).
# - `zaehle(pfad, seit=None) -> {"sicher": (abgelehnt, vorgeschlagen), "mittel": (abgelehnt, vorgeschlagen)}`: nur lesend;
#   abgelehnt = Zeilen von `ablehnung` je Stufe (Paare Zahlung/Beleg), vorgeschlagen = verschiedene Paare (Zahlung, Beleg)
#   mit ausgang "fund" in dieser Stufe in `recherche`; `seit` (JJJJ-MM-TT) filtert nach `zeitpunkt` der jeweiligen Zeile.
#   Ohne Datei, Tabelle oder Funde: beide Stufen (0, 0), kein Fehler, nichts angelegt.

def _fund_zeile_179(fid, sha, stufe="sicher", sicherheit=92, h=None, zeitpunkt="2026-12-20T05:17:00+00:00"):
    return {"finom_id": fid, "zeitpunkt": zeitpunkt, "ausgang": "fund", "quelle": "postfach", "sha256": sha, "mail_id": "m-" + fid,
            "teil_id": "1", "sicherheit": sicherheit, "stufe": stufe, "begruendung": BEGRUENDUNG,
            "naechster_schritt": "zuordnen", "kandidaten_hash": h or "h-" + fid}


def _ablehnungen_179(pfad):
    db = sqlite3.connect(pfad)
    try:
        return db.execute("SELECT finom_id, sha256, kandidaten_hash, stufe, sicherheit, zeitpunkt FROM ablehnung "
                          "ORDER BY rowid").fetchall()
    finally:
        db.close()


def _recherche_zeilen_179(pfad):
    db = sqlite3.connect(pfad)
    try:
        return db.execute("SELECT * FROM recherche ORDER BY rowid").fetchall()
    finally:
        db.close()


def test_179_ac1_lehne_ab_schreibt_eine_zeile_aus_der_recherche_zeile_recherche_unveraendert(tmp_path):
    from belege import recherche

    pfad = tmp_path / "bewegungen.sqlite"
    z = _fund_zeile_179("Z-A", "a" * 64, "sicher", 92, h="hash-a")
    _recherche_db_177(pfad, [z])
    vorher = _recherche_zeilen_179(pfad)
    assert recherche.lehne_ab(pfad, z, zeitpunkt="2026-12-21T08:00:00+00:00") is True
    assert _ablehnungen_179(pfad) == [("Z-A", "a" * 64, "hash-a", "sicher", 92, "2026-12-21T08:00:00+00:00")]
    assert _recherche_zeilen_179(pfad) == vorher  # die Tabelle recherche bleibt unberührt (ADR-0029)


def test_179_ac1_lehne_ab_ohne_zeitpunkt_stempelt_jetzt_utc(tmp_path):
    from belege import recherche

    pfad = tmp_path / "bewegungen.sqlite"
    z = _fund_zeile_179("Z-A", "a" * 64)
    _recherche_db_177(pfad, [z])
    assert recherche.lehne_ab(pfad, z) is True
    [(*_, zeitpunkt)] = _ablehnungen_179(pfad)
    assert re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d.*(\+00:00|Z)", zeitpunkt)


def test_179_ac3_mittel_und_zweites_ablehnen_schreibt_keine_zweite_zeile(tmp_path):
    from belege import recherche

    pfad = tmp_path / "bewegungen.sqlite"
    z = _fund_zeile_179("Z-M", "b" * 64, "mittel", 72)
    _recherche_db_177(pfad, [z])
    assert recherche.lehne_ab(pfad, z) is True
    assert recherche.lehne_ab(pfad, z) is False
    assert [(f, s, st, si) for f, s, _, st, si, _ in _ablehnungen_179(pfad)] == [("Z-M", "b" * 64, "mittel", 72)]


def test_179_ac3_anderer_hash_ist_eine_neue_ablehnung(tmp_path):
    from belege import recherche

    pfad = tmp_path / "bewegungen.sqlite"
    alt, neu = _fund_zeile_179("Z-A", "a" * 64, h="hash-1"), _fund_zeile_179("Z-A", "a" * 64, h="hash-2")
    _recherche_db_177(pfad, [alt, neu])
    assert recherche.lehne_ab(pfad, alt) is True
    assert recherche.lehne_ab(pfad, neu) is True
    assert [h for _, _, h, *_ in _ablehnungen_179(pfad)] == ["hash-1", "hash-2"]


@pytest.mark.parametrize("zeile", [
    _fund_zeile_179("Z-A", "a" * 64, "schwach", 30),
    {"finom_id": "Z-A", "zeitpunkt": "2026-12-20T05:17:00+00:00", "ausgang": "nicht_gefunden", "sha256": None, "stufe": None,
     "sicherheit": None, "kandidaten_hash": "h-nf", "naechster_schritt": LIEFERANT_SCHRITT}])
def test_179_ac7_schwach_oder_nicht_gefunden_ergibt_keine_ablehnung(tmp_path, zeile):
    from belege import recherche

    pfad = tmp_path / "bewegungen.sqlite"
    _recherche_db_177(pfad, [zeile])
    assert recherche.lehne_ab(pfad, zeile) is False
    assert not _hat_tabelle_179(pfad, "ablehnung") or _ablehnungen_179(pfad) == []


def _hat_tabelle_179(pfad, name):
    db = sqlite3.connect(pfad)
    try:
        return name in {z[0] for z in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    finally:
        db.close()


def _zaehl_bestand_179(pfad):
    """Fünf sichere Paare, drei mittlere; abgelehnt: Z-1, Z-2 (sicher) und Z-6 (mittel). Z-1 hat eine zweite Recherche-Zeile
    mit neuem Hash (dasselbe Paar), Z-5 ist jünger als die anderen."""
    from belege import recherche

    zeilen = [_fund_zeile_179(f"Z-{n}", f"{n}" * 64, "sicher", 90 + n) for n in range(1, 5)]
    zeilen += [_fund_zeile_179("Z-5", "5" * 64, "sicher", 95, zeitpunkt="2026-12-25T05:17:00+00:00")]
    zeilen += [_fund_zeile_179(f"Z-{n}", f"{n}" * 64, "mittel", 70, zeitpunkt="2026-12-22T05:17:00+00:00") for n in (6, 7, 8)]
    zeilen += [_fund_zeile_179("Z-1", "1" * 64, "sicher", 91, h="hash-neu", zeitpunkt="2026-12-21T05:17:00+00:00")]
    zeilen += [_fund_zeile_179("Z-9", "9" * 64, "schwach", 30), {"finom_id": "Z-10", "zeitpunkt": "2026-12-20T05:17:00+00:00",
                                                                "ausgang": "nicht_gefunden", "kandidaten_hash": "h-10",
                                                                "naechster_schritt": LIEFERANT_SCHRITT}]
    _recherche_db_177(pfad, zeilen)
    recherche.lehne_ab(pfad, zeilen[0], zeitpunkt="2026-12-20T09:00:00+00:00")
    recherche.lehne_ab(pfad, zeilen[1], zeitpunkt="2026-12-23T09:00:00+00:00")
    recherche.lehne_ab(pfad, zeilen[5], zeitpunkt="2026-12-23T09:00:00+00:00")


def test_179_ac6_zaehle_je_stufe_abgelehnt_von_vorgeschlagen_paare_nicht_zeilen(tmp_path):
    from belege import recherche

    pfad = tmp_path / "bewegungen.sqlite"
    _zaehl_bestand_179(pfad)
    vorher = pfad.read_bytes()
    assert recherche.zaehle(pfad) == {"sicher": (2, 5), "mittel": (1, 3)}  # Z-1 zählt als ein Paar, schwach und nicht gefunden nie
    assert pfad.read_bytes() == vorher  # nur lesend


def test_179_ac6_zaehle_seit_filtert_nach_zeitpunkt_der_zeile(tmp_path):
    from belege import recherche

    pfad = tmp_path / "bewegungen.sqlite"
    _zaehl_bestand_179(pfad)
    # ab 2026-12-22: Ablehnungen Z-2 (sicher) und Z-6 (mittel); Vorschläge: Z-5 (25.12.), Z-1 (neue Zeile 21.12. zählt nicht)
    # und die drei mittleren (22.12.)
    assert recherche.zaehle(pfad, seit="2026-12-22") == {"sicher": (1, 1), "mittel": (1, 3)}
    assert recherche.zaehle(pfad, seit="2027-01-01") == {"sicher": (0, 0), "mittel": (0, 0)}


def test_179_ac6_zaehle_ohne_datei_tabelle_oder_funde_nullen_ohne_fehler_nichts_angelegt(tmp_path):
    from belege import recherche

    null = {"sicher": (0, 0), "mittel": (0, 0)}
    fehlt = tmp_path / "fehlt.sqlite"
    assert recherche.zaehle(fehlt) == null and not fehlt.exists()
    ohne = tmp_path / "ohne.sqlite"
    db = sqlite3.connect(ohne)
    db.execute("CREATE TABLE transaktion (finom_id)")
    db.commit()
    db.close()
    vorher = ohne.read_bytes()
    assert recherche.zaehle(ohne) == null and ohne.read_bytes() == vorher
    nur_recherche = tmp_path / "nur-recherche.sqlite"  # Tabelle recherche, aber keine Tabelle ablehnung
    _recherche_db_177(nur_recherche, [_fund_zeile_179("Z-A", "a" * 64)])
    assert recherche.zaehle(nur_recherche) == {"sicher": (0, 1), "mittel": (0, 0)}
    assert not _hat_tabelle_179(nur_recherche, "ablehnung")


def test_179_ac7_leere_schwellen_alles_schwach_zaehlung_null_ohne_fehler(fall):
    from belege import recherche

    m = fall([zahlung_a()], {"m-rechnung": rechnungsmail("Ihre Rechnung RE-2026-0042", RECHNUNG_119)})
    lauf(m, FakeClaude(waehle("Ihre Rechnung RE-2026-0042", 90)))  # schwelle_sicher/-mittel None: jeder Fund „schwach“
    (z,) = zeilen(m)
    assert z["ausgang"] == "fund" and z["stufe"] == "schwach"
    assert recherche.lehne_ab(m.bewegungen, z) is False
    assert recherche.zaehle(m.bewegungen) == {"sicher": (0, 0), "mittel": (0, 0)}
    assert not _hat_tabelle_179(m.bewegungen, "ablehnung") or _ablehnungen_179(m.bewegungen) == []


# ---- #180: lesende Aufrufe nehmen die Laufsperre nicht -----------------------------------------------------------------

@pytest.mark.parametrize("argumente", [["--messen"], ["--ablehnungen"]], ids=["messen", "ablehnungen"])
def test_180_lesende_aufrufe_laufen_bei_belegter_sperre(fall, monkeypatch, capsys, argumente):
    """Messung und Zählung ändern nichts; sie dürfen BuHa und den täglichen Lauf nicht sperren (und umgekehrt)."""
    import fcntl

    from belege import cli, relevanz

    m = messbestand(fall, [paar("Z-A", "2026-12-15", -11900, "Musterhandel GmbH", "nummer")])
    with open(m.config_pfad, "a", encoding="utf-8") as f:
        f.write('[zuordnung]\nab = "2026-01-01"\n[recherche]\naktiv = false\ntage_nachlauf = 0\n')
    monkeypatch.setattr(cli.gmail, "verbinde", lambda *a, **kw: m.service)
    monkeypatch.setattr(relevanz, "rufe", FakeClaude(modell(None, 10, "Kein Kandidat passt.", LIEFERANT_SCHRITT)))
    monkeypatch.delenv("BELEGE_SPERRE_GEHALTEN", raising=False)
    with open(m.konfig.zustand_pfad.parent / "lauf.lock", "a") as sperre:
        fcntl.flock(sperre, fcntl.LOCK_EX | fcntl.LOCK_NB)
        assert cli.main(["--config", str(m.config_pfad), "recherche", *argumente]) == 0
    assert "lauf.lock ist belegt" not in capsys.readouterr().err


def test_180_recherche_lauf_nimmt_die_sperre_weiter(fall, monkeypatch, capsys):
    import fcntl

    from belege import cli

    m = fall([zahlung_a()])
    with open(m.config_pfad, "a", encoding="utf-8") as f:
        f.write('[zuordnung]\nab = "2026-01-01"\n[recherche]\naktiv = true\ntage_nachlauf = 0\n')
    monkeypatch.setattr(cli.gmail, "verbinde", lambda *a, **kw: m.service)
    monkeypatch.delenv("BELEGE_SPERRE_GEHALTEN", raising=False)
    with open(m.konfig.zustand_pfad.parent / "lauf.lock", "a") as sperre:
        fcntl.flock(sperre, fcntl.LOCK_EX | fcntl.LOCK_NB)
        assert cli.main(["--config", str(m.config_pfad), "recherche"]) == 3
    assert "lauf.lock ist belegt" in capsys.readouterr().err


def test_503_recherche_wartet_wenn_buha_gerade_laenger_schreibt(fall, monkeypatch):
    """Während Claude antwortet, hält BuHa eine Transaktion länger, als die Datenbank wartet: Das Ergebnis geht nicht verloren."""
    import threading
    import time

    from belege import zuordnung
    from belege.eingang import kern

    monkeypatch.setattr(zuordnung, "WARTEN", 0.1)
    m, drin = fall([zahlung_a()]), threading.Event()

    def buha():
        with kern.schreibsperre(m.konfig.zustand_pfad):
            db = sqlite3.connect(m.bewegungen, isolation_level=None)
            db.execute("BEGIN IMMEDIATE")
            drin.set()
            time.sleep(0.6)
            db.execute("COMMIT")
            db.close()

    from belege import recherche
    echt, t = recherche._ohne_kandidat, threading.Thread(target=buha)
    monkeypatch.setattr(recherche, "_ohne_kandidat", lambda z: (t.start(), drin.wait(5), echt(z))[2])
    lauf(m, None)
    t.join()
    assert [z["ausgang"] for z in zeilen(m)] == ["nicht_gefunden"]
