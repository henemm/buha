"""#374 (ADR-0043): Beim Prüfen einer Buchung einen neuen Lieferanten anlegen. Alle Namen und Daten erfunden."""
import json
import sqlite3
from decimal import Decimal

import pytest
from playwright.async_api import expect

import test_buchungen as tb
from belege import buchungen, dienst, kontierung, zuordnung
from belege.auslesen import Angaben
from conftest import NAMEN_22, buchung, buchungsdaten
from test_dienst import _aufgaben, _claude_ruf_97, _entscheidungen, _regeln, buchungen_client, zahlungen_client  # noqa: F401
from test_oberflaeche import (HANDY, buchung_zeilen, entscheidungen, oeffne_pruefen,  # noqa: F401
                              posts, pruef_seite, stimmt)

SHA, SHA2 = "a" * 64, "b" * 64
JETZT = "2026-12-28T09:00:00+00:00"
NAME = "Beispiel Software Ltd."
KONTEN = [(4964, "Software und Lizenzen", "gegenkonto"), (4930, "Bürobedarf", "gegenkonto")]


def _speicher(tmp_path, namen=(), entscheidungen=(), belege=(SHA, SHA2)):
    offen = [{"sha256": s, "stufe": "unsicher", "betrag": 11900, "datum": "2026-12-12", "schluessel": "401"} for s in belege]
    return buchungsdaten(tmp_path / "buchungen.sqlite", offen, entscheidungen, [*KONTEN, *namen])


def _lege_an(s, name=NAME, sha=SHA, **kw):
    return s.entscheide(sha, None, 4964, "401", JETZT, neuer_lieferant=name, **kw)


def _zeilen(tmp_path, sql):
    db = sqlite3.connect(tmp_path / "buchungen.sqlite")
    try:
        return db.execute(sql).fetchall()
    finally:
        db.close()


# ---- Speicher: Nummer, Entscheidung, Regel -------------------------------------------------------------------------

def test_374_anlegen_speichert_lieferant_entscheidung_und_regel(tmp_path):
    s = _speicher(tmp_path, [(70001, "Alpha GmbH", "lieferant"), (70007, "Bravo KG", "lieferant")])
    assert _lege_an(s, "  Beispiel   Software Ltd. ") is True
    assert s.angelegt(SHA) == {"nummer": 70008, "name": NAME} and s.angelegt(SHA2) is None
    assert _zeilen(tmp_path, "SELECT nummer, name, zeitpunkt, sha256 FROM lieferant_neu") == [(70008, NAME, JETZT, SHA)]
    assert _zeilen(tmp_path, "SELECT sha256, art, konto, gegenkonto, schluessel FROM entscheidung") == [
        (SHA, "geaendert", 70008, 4964, "401")]
    assert _zeilen(tmp_path, "SELECT konto, gegenkonto, schluessel, sha256 FROM regel") == [(70008, 4964, "401", SHA)]
    assert {"nummer": 70008, "name": NAME} in s.auswahl()["lieferanten"]


def test_374_angelegter_lieferant_bleibt_nach_dem_naechsten_lauf_und_ist_waehlbar(tmp_path):
    s = _speicher(tmp_path)
    _lege_an(s)
    offen = (SHA2, None, None, "401", "[]", "unsicher", "", "[]", 11900, "2026-12-12", None, "b.pdf", "pdf", JETZT, "x", "[]")
    s.speichere([offen], {}, KONTEN)  # der Lauf erneuert `vorschlag` und `konto_name`
    assert s.auswahl()["lieferanten"] == [{"nummer": 70000, "name": NAME}]
    assert s.entscheide(SHA2, 70000, 4964, "401", JETZT) is True


@pytest.mark.parametrize("namen, entscheidungen, erwartet", [
    ([], (), 70000),
    ([(10005, "Kunde GmbH", "lieferant"), (70001, "Alpha", "lieferant")], (), 70002),  # Debitoren zählen nicht
    ([(70001, "Alpha", "lieferant"), (79999, "Diverse", "lieferant")], (), 70000),  # Überlauf: kleinste Lücke
    ([(70000, "Null", "lieferant"), (70001, "Alpha", "lieferant"), (79999, "Diverse", "lieferant")], (), 70002),
    ([(70001, "Alpha", "lieferant")], [(SHA2, "geaendert", 70044, 4964, "401")], 70045),  # nur noch in einer Entscheidung
    ([(70001, "Alpha", "lieferant"), (81000, "Fremder Kreis", "lieferant")], (), 70002),
])
def test_374_naechste_freie_nummer(tmp_path, namen, entscheidungen, erwartet):
    s = _speicher(tmp_path, namen, entscheidungen)
    _lege_an(s)
    assert s.angelegt(SHA)["nummer"] == erwartet


def test_374_nummer_auch_nicht_aus_regel_oder_vorschlag(tmp_path):
    s = buchungsdaten(tmp_path / "buchungen.sqlite", [{"sha256": SHA, "stufe": "unsicher", "betrag": 100},
                                                      {"sha256": SHA2, "konto": 70020, "stufe": "sicher"}], (), KONTEN)
    db = sqlite3.connect(tmp_path / "buchungen.sqlite")
    db.execute("INSERT INTO regel VALUES (70030, 4964, '401', 'x', 'y')")
    db.commit()
    db.close()
    _lege_an(s)
    assert s.angelegt(SHA)["nummer"] == 70031


def test_374_zwei_nacheinander_bekommen_zwei_nummern(tmp_path):
    s = _speicher(tmp_path)
    _lege_an(s)
    _lege_an(s, "Muster Druck", SHA2)
    assert [s.angelegt(x)["nummer"] for x in (SHA, SHA2)] == [70000, 70001]


# ---- Speicher: keine Doppelten, ungültige Werte: nichts gespeichert ---------------------------------------------------

@pytest.mark.parametrize("neu", ["beispiel software gmbh", "Beispiel Software", "BEISPIEL-SOFTWARE L.T.D.",
                                 "Beispiel Software GmbH & Co. KG", "Beispiel Software UG (haftungsbeschränkt)",
                                 "Beispiel Software e. K."])
def test_374_gleicher_name_ohne_rechtsform_ist_kein_neuer(tmp_path, neu):
    s = _speicher(tmp_path, [(70009, NAME, "lieferant")])
    with pytest.raises(buchungen.LieferantVorhanden) as ex:
        _lege_an(s, neu)
    assert (ex.value.nummer, ex.value.name) == (70009, NAME)
    for tabelle in ("lieferant_neu", "entscheidung", "regel"):
        assert _zeilen(tmp_path, f"SELECT * FROM {tabelle}") == []


def test_374_auch_ein_selbst_angelegter_wird_als_doppelt_erkannt(tmp_path):
    s = _speicher(tmp_path)
    _lege_an(s, "Müller Büro")
    with pytest.raises(buchungen.LieferantVorhanden):
        _lege_an(s, "Mueller Buero AG", SHA2)


@pytest.mark.parametrize("a, b", [("Beispiel Software", "Beispiel Hardware"), ("AG", "KG"), ("Muster Nord", "Muster Süd"),
                                  ("Kiosk Co", "Kiosk Mitte")])
def test_374_verschiedene_namen_bleiben_verschieden(a, b):
    assert kontierung.namensschluessel(a) != kontierung.namensschluessel(b)


def test_374_kunde_mit_gleichem_namen_ist_kein_doppelter(tmp_path):
    s = _speicher(tmp_path, [(10001, NAME, "lieferant")])
    assert _lege_an(s) is True and s.angelegt(SHA)["nummer"] == 70000


@pytest.mark.parametrize("name", ["", "   ", "...", "x" * 51, 42, ["x"]])
def test_374_ungueltiger_name_nichts_gespeichert(tmp_path, name):
    s = _speicher(tmp_path)
    with pytest.raises(ValueError):
        _lege_an(s, name)
    assert _zeilen(tmp_path, "SELECT * FROM lieferant_neu") == _zeilen(tmp_path, "SELECT * FROM entscheidung") == []


@pytest.mark.parametrize("konto, steuer", [(9999, "401"), (4964, "999")])
def test_374_anderer_wert_falsch_auch_kein_lieferant_angelegt(tmp_path, konto, steuer):
    s = _speicher(tmp_path)
    with pytest.raises(ValueError):
        s.entscheide(SHA, None, konto, steuer, JETZT, neuer_lieferant=NAME)
    assert _zeilen(tmp_path, "SELECT * FROM lieferant_neu") == []


def test_374_nummer_und_name_zugleich_abgelehnt(tmp_path):
    s = _speicher(tmp_path, [(70001, "Alpha", "lieferant")])
    with pytest.raises(ValueError):
        s.entscheide(SHA, 70001, 4964, "401", JETZT, neuer_lieferant=NAME)


def test_374_schon_entschieden_kein_zweiter_lieferant(tmp_path):
    s = _speicher(tmp_path)
    _lege_an(s)
    with pytest.raises(ValueError, match="entschieden"):
        _lege_an(s, "Muster Druck")
    assert len(_zeilen(tmp_path, "SELECT * FROM lieferant_neu")) == 1


def test_374_alte_datenbank_ohne_tabelle_gebuchte_liest_weiter(tmp_path):
    from datetime import date

    s = _speicher(tmp_path, [(70001, "Alpha", "lieferant")], [(SHA, "geaendert", 70001, 4964, "401")])
    db = sqlite3.connect(tmp_path / "buchungen.sqlite")
    db.execute("DROP TABLE lieferant_neu")
    db.commit()
    db.close()
    lesend = buchungen.Speicher.lesend(tmp_path / "buchungen.sqlite")
    gebucht, _ = lesend.gebuchte(date(2026, 10, 1), date(2026, 12, 31), {SHA: "rechnung"})
    assert [b["name"] for b in gebucht] == ["Alpha"]


def test_374_gebuchte_nennt_den_angelegten_lieferanten(tmp_path):
    from datetime import date

    s = _speicher(tmp_path)
    _lege_an(s)
    gebucht, _ = s.gebuchte(date(2026, 10, 1), date(2026, 12, 31), {SHA: "rechnung"})
    assert [(b["personenkonto"], b["name"], b["geprueft"]) for b in gebucht] == [(70000, NAME, True)]


# ---- Täglicher Lauf: Kreditoren ohne Rechnungszeile, Lernen ------------------------------------------------------------

def test_374_kreditoren_des_kontoblatts_auch_ohne_rechnungszeile(tmp_path):
    tb.kontoblatt(tmp_path, [*tb.KONTOBLATT, "70050;Echo Versand GmbH;09.03.2026;;1800;Bank;Zahlung;;10,00;",
                             "6300;Software;09.03.2026;;70060;Foxtrott Handel;Umbuchung;U-1;10,00;",
                             "10001;Kunde Muster;09.03.2026;;1800;Bank;Zahlung;;10,00;"])
    assert kontierung.lies_kreditoren(tmp_path / "kontoblatt.csv") == {
        70001: "Alpha Software GmbH", 70002: "Bravo Druck GmbH", 70003: "Charlie Reinigung KG",
        70004: "Delta Bürobedarf GmbH", 70050: "Echo Versand GmbH", 70060: "Foxtrott Handel"}


def test_374_lauf_kennt_vergebene_nummern_und_lernt_den_neuen_lieferanten(tmp_path):
    """Ganzer Weg: Beleg eines neuen Lieferanten, anlegen, nächster Lauf schlägt ihn mit Konto „sicher“ vor."""
    cfg = tb.bestand(tmp_path, ("a1.pdf",))
    tb.kontoblatt(tmp_path, [*tb.KONTOBLATT, "70050;Echo Versand GmbH;09.03.2026;;1800;Bank;Zahlung;;10,00;"])
    eingang = tmp_path / "eingang"
    (eingang / "n1.pdf").write_bytes(tb._beleg("Zulunova Werkzeuge Ltd.", "16", "23,80", "ERF-901"))
    assert tb.main(cfg + ["ordner", str(eingang)]) == 0
    tb.kontieren(cfg)
    s, sha = tb.speicher(tmp_path), tb.sha_von(tmp_path, "ERF-901")
    assert tb.vorschlag(tmp_path, sha)[0] is None  # Lieferant unbekannt
    assert {"nummer": 70050, "name": "Echo Versand GmbH"} in s.auswahl()["lieferanten"]
    s.entscheide(sha, None, 6300, "401", tb.JETZT, neuer_lieferant="Zulunova Werkzeuge")
    assert s.angelegt(sha)["nummer"] == 70051

    # anderer Wortlaut des Ausstellers: greift nur über das gelernte Namenswort, nicht über die gleiche Schreibweise
    (eingang / "n2.pdf").write_bytes(tb._beleg("Zulunova Trading Limited", "18", "47,60", "ERF-902"))
    assert tb.main(cfg + ["ordner", str(eingang)]) == 0
    tb.kontieren(cfg)
    assert tb.vorschlag(tmp_path, tb.sha_von(tmp_path, "ERF-902"))[:4] == (70051, 6300, "401", "sicher")
    assert {"nummer": 70051, "name": "Zulunova Werkzeuge"} in s.auswahl()["lieferanten"]


# ---- Dienst -----------------------------------------------------------------------------------------------------------

def neuer_beleg(name="neuer-lieferant.pdf", **kw):
    werte = {"lieferant": None, "konto": None, "gruende": ("Lieferant unbekannt",), "datum": "2026-12-19", **kw}
    return buchung(name, **werte)


def mit_aussteller(m, **aussteller):
    """Angaben der Belege wie von `zuordnen`: Dateiname (ohne .pdf, „_“ für „-“) → Aussteller."""
    zuordnung.Speicher(m.konfig.zustand_pfad.parent / "bewegungen.sqlite").speichere(
        {m.buchung_sha[n.replace("_", "-") + ".pdf"]: Angaben(aussteller=a) for n, a in aussteller.items()}, [], JETZT)


async def test_374_dienst_legt_an_und_nennt_nummer_und_name(buchungen_client):
    c = await buchungen_client([neuer_beleg()])
    mit_aussteller(c.m, neuer_lieferant=NAME)
    sha = c.sha["neuer-lieferant.pdf"]
    assert (await _aufgaben(c))["buchungen"][0]["aussteller"] == NAME
    antwort = await c.entscheiden(sha, neuer_lieferant=NAME, konto=4964, steuer="401")
    assert antwort.status == 200
    assert await antwort.json() == {"regel": True, "lieferant": {"nummer": 70105, "name": NAME}}
    assert _entscheidungen(c) == [(sha, "geaendert", 70105, 4964, "401")]
    daten = await _aufgaben(c)
    assert daten["buchungen"] == [] and {"nummer": 70105, "name": NAME} in daten["auswahl"]["lieferanten"]


async def test_374_dienst_doppelter_409_nennt_den_bestehenden(buchungen_client):
    c = await buchungen_client([neuer_beleg()])
    antwort = await c.entscheiden(c.sha["neuer-lieferant.pdf"], neuer_lieferant="beispiel hosting", konto=4964, steuer="401")
    assert antwort.status == 409
    assert await antwort.json() == {"fehler": "lieferant", "lieferant": {"nummer": 70101, "name": "Beispiel Hosting GmbH"}}
    assert _entscheidungen(c) == [] and _regeln(c) == []


@pytest.mark.parametrize("werte", [{"neuer_lieferant": ""}, {"neuer_lieferant": 7}, {"neuer_lieferant": None}, {},
                                   {"neuer_lieferant": NAME, "lieferant": 70101}])
async def test_374_dienst_ungueltig_400(buchungen_client, werte):
    c = await buchungen_client([neuer_beleg()])
    antwort = await c.entscheiden(c.sha["neuer-lieferant.pdf"], konto=4964, steuer="401", **werte)
    assert antwort.status == 400 and _entscheidungen(c) == []


async def test_374_eigene_firma_wird_nicht_als_name_angeboten(buchungen_client):
    from dataclasses import replace

    c = await buchungen_client([neuer_beleg()])
    c.m.konfig.datev = replace(c.m.konfig.datev, firma="Musterfirma GmbH")
    mit_aussteller(c.m, neuer_lieferant="MUSTERFIRMA GMBH")
    assert (await _aufgaben(c))["buchungen"][0]["aussteller"] is None


async def test_374_claude_werkzeug_verweist_auf_die_web_app(buchungen_client):
    c = await buchungen_client([neuer_beleg()])
    text = await _claude_ruf_97(c, "buchungsauswahl", {"suche": "gibt es nicht"})
    assert "Einen neuen Lieferanten legst du in BuHa an" in text
    fehler = await _claude_ruf_97(c, "buchung_entscheiden", {"kennung": c.sha["neuer-lieferant.pdf"][:8], "konto": 4964},
                                  fehler=True)
    assert "in BuHa" in fehler and _entscheidungen(c) == []


# ---- Web-App ----------------------------------------------------------------------------------------------------------

async def _seite(pruef_seite, aussteller=NAME, belege=None, **kw):
    seite = await pruef_seite(belege or [neuer_beleg()], **kw)
    if aussteller:
        mit_aussteller(seite.m, neuer_lieferant=aussteller)
        await seite.reload()
    await oeffne_pruefen(seite)
    return seite


async def test_374_neuen_lieferanten_anlegen_und_buchung_pruefen(pruef_seite, tmp_path):
    seite = await _seite(pruef_seite)
    feld = seite.locator("#lieferantName")
    await expect(feld).to_be_hidden()
    await expect(stimmt(seite)).to_be_disabled()
    await seite.locator("#wahlLieferant").select_option(label="Neuer Lieferant …")
    await expect(feld).to_be_visible()
    await expect(feld).to_have_value(NAME)
    await expect(stimmt(seite)).to_be_disabled()
    await seite.locator("#wahlKonto").select_option(label="Software und Lizenzen")
    await expect(stimmt(seite)).to_be_enabled()
    await expect(seite.locator("#pruefHinweis")).to_have_text(
        f"„Stimmt so“ legt den Lieferanten {NAME} an. Die Angaben gelten ab jetzt für alle seine Belege.")
    await seite.screenshot(path=str(tmp_path / "anlegen.png"))
    await stimmt(seite).click()
    await expect(seite.locator("#leiste")).to_contain_text(f"Lieferant {NAME} angelegt (Nummer 70105).")
    await expect(buchung_zeilen(seite)).to_have_count(0)
    assert entscheidungen(seite) == [(seite.sha["neuer-lieferant.pdf"], "geaendert", 70105, 4964, "401")]


async def test_374_naechster_beleg_kennt_den_neuen_lieferanten_sofort(pruef_seite):
    seite = await _seite(pruef_seite, belege=[neuer_beleg(), neuer_beleg("zweiter.pdf", datum="2026-12-01", rechnungsnummer="Z-2")])
    await seite.locator("#wahlLieferant").select_option("neu")
    await seite.locator("#wahlKonto").select_option(label="Software und Lizenzen")
    await stimmt(seite).click()
    await expect(seite.locator("#pruefStand")).to_have_text("1 von 1")
    await expect(seite.locator("#lieferantName")).to_be_hidden()
    await expect(seite.locator("#wahlLieferant")).to_have_value("")
    assert await seite.locator("#wahlLieferant option").all_text_contents() == [
        "Bitte wählen …", "Neuer Lieferant …", "Beispiel Baumarkt KG", "Beispiel Feinkost GmbH", "Beispiel Hosting GmbH",
        "Beispiel Mobilfunk AG", NAME]
    await seite.locator("#wahlLieferant").select_option("neu")
    await expect(seite.locator("#lieferantName")).to_have_value("")  # ohne erkannten Aussteller leer


async def test_374_doppelter_name_waehlt_den_bestehenden_aus(pruef_seite):
    seite = await _seite(pruef_seite, aussteller="Beispiel Hosting")
    await seite.locator("#wahlLieferant").select_option("neu")
    await seite.locator("#wahlKonto").select_option(label="Software und Lizenzen")
    await stimmt(seite).click()
    await expect(seite.locator("#lieferantMeldung")).to_have_text(
        "Beispiel Hosting GmbH gibt es schon und ist jetzt ausgewählt. Neu angelegt wurde nichts.")
    await expect(seite.locator("#wahlLieferant")).to_have_value("70101")
    await expect(seite.locator("#lieferantName")).to_be_hidden()
    await expect(seite.locator("#wahlKonto")).to_have_value("4964")
    assert entscheidungen(seite) == []
    await stimmt(seite).click()
    await expect(buchung_zeilen(seite)).to_have_count(0)
    assert entscheidungen(seite) == [(seite.sha["neuer-lieferant.pdf"], "geaendert", 70101, 4964, "401")]
    assert len(posts(seite)) == 2


async def test_374_ohne_namen_kein_stimmt_so_und_blaettern_setzt_zurueck(pruef_seite):
    seite = await _seite(pruef_seite, belege=[neuer_beleg(), neuer_beleg("zweiter.pdf", datum="2026-12-01", rechnungsnummer="Z-2")])
    await seite.locator("#wahlLieferant").select_option("neu")
    await seite.locator("#wahlKonto").select_option(label="Software und Lizenzen")
    for leer in ("", "   ", "..."):
        await seite.locator("#lieferantName").fill(leer)
        await expect(stimmt(seite)).to_be_disabled()
    await seite.locator("#lieferantName").fill("Anderer Name")
    await expect(stimmt(seite)).to_be_enabled()
    await seite.locator("#pruefNach").click()
    await expect(seite.locator("#lieferantName")).to_be_hidden()
    await seite.locator("#pruefVor").click()
    await seite.locator("#wahlLieferant").select_option("neu")
    await expect(seite.locator("#lieferantName")).to_have_value(NAME)
    await seite.locator("#wahlLieferant").select_option("70101")
    await expect(seite.locator("#lieferantName")).to_be_hidden()


async def test_374_namensfeld_auf_dem_handy_nicht_breiter_als_der_bildschirm(pruef_seite):
    seite = await _seite(pruef_seite, groesse=HANDY)
    await seite.locator("#wahlLieferant").select_option("neu")
    await expect(seite.locator("#lieferantName")).to_be_visible()
    assert await seite.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert await seite.locator("#lieferantName").evaluate("e => parseFloat(getComputedStyle(e).fontSize)") >= 16


# ---- #424: vorhandener Kreditor ohne Buchung und ohne Regel ----------------------------------------------------------

def test_424_kreditor_ohne_buchung_und_regel_ist_erkannt_nicht_neu(tmp_path):
    """Der Kreditor steht im Kontoblatt nur als Zahlung: er wird als Lieferant erkannt (Konto offen), nicht „Neuer Lieferant“."""
    tb.kontoblatt(tmp_path, [*tb.KONTOBLATT, "70050;Ladestrom Beispiel GmbH;09.03.2026;;1800;Bank;Zahlung;;10,00;"])
    pfad = tmp_path / "kontoblatt.csv"
    regelwerk = kontierung.lerne(kontierung.lies_kontoblatt(pfad))
    kontierung.ergaenze_lieferanten(regelwerk, kontierung.lies_kreditoren(pfad), {})
    v = kontierung.schlage_vor(Angaben(aussteller="Ladestrom Beispiel GmbH", brutto=Decimal("23.80")), regelwerk,
                               "Quittung Ladestrom Beispiel GmbH", (), {})
    assert v.konto == 70050
    assert kontierung.LIEFERANT_UNBEKANNT not in v.gruende
    assert not v.sicher  # Konto und Steuer wählt der Betreiber


def test_424_lauf_erkennt_den_kreditor_ohne_buchung(tmp_path):
    """Ganzer Weg über `kontieren`: Beleg des Kreditors, der im Kontoblatt nur gezahlt wurde, bekommt ihn als Lieferanten."""
    cfg = tb.bestand(tmp_path, ("a1.pdf",))
    tb.kontoblatt(tmp_path, [*tb.KONTOBLATT, "70050;Zulunova Werkzeuge Ltd.;09.03.2026;;1800;Bank;Zahlung;;10,00;"])
    eingang = tmp_path / "eingang"
    (eingang / "n1.pdf").write_bytes(tb._beleg("Zulunova Werkzeuge Ltd.", "16", "23,80", "ERF-901"))
    assert tb.main(cfg + ["ordner", str(eingang)]) == 0
    tb.kontieren(cfg)
    assert tb.vorschlag(tmp_path, tb.sha_von(tmp_path, "ERF-901"))[0] == 70050


# ---- #435: Kreditor nur in der Kontenübersicht über der Kopfzeile ------------------------------------------------------

UEBERSICHT = ["Konto:;Beschriftung Konto:;Wirtschaftsjahr:;Zeitraum:;Währung:;EB-Wert:;S/H:;;;Umsatz Soll:;S:;Umsatz Haben:;H:;"
              "Saldo 2026:;S/H:;Sortierung:",
              '70055;"Zulunova Laden GmbH";01.01.2026;2026;EUR;0,00;S;;;0,00;S;0,00;H;0,00;S;Standard',
              '6300;"Software";01.01.2026;2026;EUR;0,00;S;;;0,00;S;0,00;H;0,00;S;Standard']


def _kontoblatt_mit_uebersicht(tmp_path):
    (tmp_path / "kontoblatt.csv").write_bytes(
        ("\n".join(["Firma erfunden;1;2;21.12.2026 19:40 Uhr", "", *UEBERSICHT, "", tb.KOPF, *tb.KONTOBLATT]) + "\n")
        .encode("utf-8-sig"))
    return tmp_path / "kontoblatt.csv"


def test_435_kreditor_nur_in_der_kontenuebersicht_ist_bekannt(tmp_path):
    """Das DATEV-Kontoblatt listet über der Kopfzeile alle Konten, auch Kreditoren ganz ohne Buchung: sie sind vergeben."""
    kreditoren = kontierung.lies_kreditoren(_kontoblatt_mit_uebersicht(tmp_path))
    assert kreditoren[70055] == "Zulunova Laden GmbH"
    assert 6300 not in kreditoren
    assert kreditoren[70001] == "Alpha Software GmbH"


def test_435_lauf_erkennt_den_kreditor_der_kontenuebersicht(tmp_path):
    """Ganzer Weg über `kontieren`: der Beleg bekommt den Kreditor, kein „Neuer Lieferant“, der Name steht zur Auswahl."""
    cfg = tb.bestand(tmp_path, ("a1.pdf",))
    _kontoblatt_mit_uebersicht(tmp_path)
    eingang = tmp_path / "eingang"
    (eingang / "n1.pdf").write_bytes(tb._beleg("Zulunova Laden GmbH", "16", "23,80", "ERF-902"))
    assert tb.main(cfg + ["ordner", str(eingang)]) == 0
    tb.kontieren(cfg)
    assert tb.vorschlag(tmp_path, tb.sha_von(tmp_path, "ERF-902"))[0] == 70055
    assert {"nummer": 70055, "name": "Zulunova Laden GmbH"} in tb.speicher(tmp_path).auswahl()["lieferanten"]


def test_435_gleicher_name_entscheidet_bei_gemeinsamem_namenswort(tmp_path):
    """Zwei Kreditoren teilen ein Namenswort; heißt der Aussteller genau wie einer, ist es dieser, nicht „mehrdeutig“."""
    tb.kontoblatt(tmp_path, [*tb.KONTOBLATT, "70050;Zulu Mobility GmbH;09.03.2026;;1800;Bank;Zahlung;;10,00;",
                             "70051;B7Mobility GmbH;09.03.2026;;1800;Bank;Zahlung;;10,00;"])
    pfad = tmp_path / "kontoblatt.csv"
    regelwerk = kontierung.lerne(kontierung.lies_kontoblatt(pfad))
    kontierung.ergaenze_lieferanten(regelwerk, kontierung.lies_kreditoren(pfad), {})
    v = kontierung.schlage_vor(Angaben(aussteller="B7Mobility GmbH", brutto=Decimal("23.80")), regelwerk,
                               "Ladesäulenbetreiber: Beispiel Energie SE\nB7Mobility GmbH\nBeispielstraße 1", (), {})
    assert v.konto == 70051
    assert kontierung.LIEFERANT_MEHRDEUTIG not in v.gruende
    assert not v.sicher


def test_435_gleicher_name_mit_regel_wird_nie_sicher(tmp_path):
    """Auch mit Regel des Kreditors: über den gleichen Namen gefunden heißt „ansehen“, nie ungesehen ins Paket."""
    regelwerk = kontierung.lerne([])
    kontierung.ergaenze_lieferanten(regelwerk, {70050: "Zulu Mobility GmbH", 70051: "B7Mobility GmbH"}, {})
    v = kontierung.schlage_vor(Angaben(aussteller="B7Mobility GmbH", brutto=Decimal("23.80"), steuersaetze=["19"]),
                               regelwerk, "", (), {70051: (6300, "401")})
    assert v.konto == 70051 and v.regel
    assert kontierung.stufe(v, regelwerk)[0] != "sicher"


# ---- #435: Prüfansicht sagt, was für „Stimmt so“ fehlt -----------------------------------------------------------------

async def test_435_unsichere_buchung_mit_neuem_lieferanten_sagt_was_fehlt_und_laesst_sich_bestaetigen(pruef_seite, tmp_path):
    seite = await _seite(pruef_seite)
    fehlt, lieferant, konto = seite.locator("#stimmtFehlt"), seite.locator("#wahlLieferant"), seite.locator("#wahlKonto")
    await expect(stimmt(seite)).to_be_disabled()
    await expect(fehlt).to_have_text("Es fehlt noch: Lieferant und Konto.")
    await expect(konto.locator("option").first).to_have_text("Bitte wählen …")
    await expect(lieferant.locator("option").first).to_have_text("Bitte wählen …")
    knopf = seite.locator("#lieferantNeuKnopf")  # Handgriff statt Anleitung (#457)
    await expect(knopf).to_have_text(f"{NAME} als neuen Lieferanten anlegen")
    await expect(lieferant).to_have_value("")  # nichts vorausgewählt (ADR-0043)
    await expect(stimmt(seite)).to_have_attribute("aria-describedby", "stimmtFehlt")
    await expect(lieferant).to_have_attribute("aria-invalid", "true")
    await expect(konto).to_have_attribute("aria-invalid", "true")
    assert await fehlt.evaluate("e => e.nextElementSibling.id") == "stimmt"  # direkt am Knopf (BED-05)
    await seite.screenshot(path=str(tmp_path / "fehlt.png"))
    await knopf.click()
    await expect(lieferant).to_have_value("neu")
    await expect(seite.locator("#lieferantName")).to_have_value(NAME)
    await expect(knopf).to_be_hidden()
    await expect(fehlt).to_have_text("Es fehlt noch: Konto.")
    await expect(lieferant).not_to_have_attribute("aria-invalid", "true")
    await seite.locator("#lieferantName").fill(" ")
    await expect(fehlt).to_have_text("Es fehlt noch: Name des neuen Lieferanten und Konto.")
    await expect(seite.locator("#lieferantName")).to_have_attribute("aria-invalid", "true")
    await seite.locator("#lieferantName").fill(NAME)
    await konto.select_option(label="Software und Lizenzen")
    await expect(fehlt).to_be_hidden()
    await expect(konto).not_to_have_attribute("aria-invalid", "true")
    await expect(stimmt(seite)).to_be_enabled()
    await stimmt(seite).click()
    await expect(buchung_zeilen(seite)).to_have_count(0)
    assert entscheidungen(seite) == [(seite.sha["neuer-lieferant.pdf"], "geaendert", 70105, 4964, "401")]


async def test_435_vollstaendiger_vorschlag_zeigt_keine_luecke(pruef_seite):
    seite = await pruef_seite()
    await oeffne_pruefen(seite)
    await expect(stimmt(seite)).to_be_enabled()
    await expect(seite.locator("#stimmtFehlt")).to_be_hidden()
    await expect(seite.locator("#wahlKonto")).not_to_have_attribute("aria-invalid", "true")
