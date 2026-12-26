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
from datetime import date, datetime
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
