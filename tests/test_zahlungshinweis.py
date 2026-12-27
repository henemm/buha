"""Hinweis zu einer Zahlung (#205): Regel `deute`, Stand und Verlauf. AC-1 bis AC-4 der Spec
docs/specs/fast/hinweis-zahlung.md. Alle Sätze, Namen und Adressen erfunden."""

import sqlite3

import pytest

from belege import texte_de, zahlungshinweis
from belege.eingang.nachsuche import EIGENE_MAX
from belege.zahlungshinweis import deute, stand

NAME = "Beispiel Lieferant GmbH"
JETZT = "2026-12-20T08:00:00+00:00"


# ==== AC-1: Adresse ================================================================================================

def test_205_ac1_adresse_ergibt_quelle_klein_mit_begruendung():
    v = deute("Die Rechnung kommt immer per Mail von Buchhaltung@Lieferant.example", NAME)
    assert v["aktion"] == {"aktion": "quelle", "adressen": ["buchhaltung@lieferant.example"]}  # #247: als Liste
    assert v["begruendung"] == ("Im Hinweis steht die Adresse buchhaltung@lieferant.example. Vorschlag: Belege von "
                                f"dieser Adresse künftig {NAME} zuordnen.")


@pytest.mark.parametrize("name", ["", None, "PayPal Europe"])
def test_205_ac1_adresse_ohne_namen_kein_vorschlag(name):
    assert deute("Rechnung kommt von buchhaltung@lieferant.example", name) is None


# ==== #247 AC-4: mehrere Adressen werden ein Vorschlag (docs/specs/fast/hinweis-selbst-suchen.md) ===================

def test_247_ac4_zwei_adressen_ein_vorschlag_mit_beiden():
    v = deute("Rechnungen kommen von A@beispiel.test und b@beispiel.test", NAME)
    assert v["aktion"] == {"aktion": "quelle", "adressen": ["a@beispiel.test", "b@beispiel.test"]}
    vorlage = texte_de.TEXTE["zahlung.hinweis.adressen"]
    assert v["begruendung"].startswith(vorlage.split("{")[0])
    assert "a@beispiel.test" in v["begruendung"] and "b@beispiel.test" in v["begruendung"] and NAME in v["begruendung"]
    assert v["begruendung"] != texte_de.TEXTE["zahlung.hinweis.adresse"].format(adresse="a@beispiel.test", name=NAME)


def test_247_ac4_von_a_oder_b_ist_ein_vorschlag():
    v = deute("Von a@lieferant.example oder b@lieferant.example", NAME)
    assert v["aktion"] == {"aktion": "quelle", "adressen": ["a@lieferant.example", "b@lieferant.example"]}


def test_247_ac4_doppelte_adresse_zaehlt_einmal_wie_eine_adresse():
    v = deute("Von a@beispiel.test, also A@Beispiel.test", NAME)
    assert v["aktion"] == {"aktion": "quelle", "adressen": ["a@beispiel.test"]}
    assert v["begruendung"] == texte_de.TEXTE["zahlung.hinweis.adresse"].format(adresse="a@beispiel.test", name=NAME)


def test_247_ac4_hoechstens_eigene_max_adressen():
    viele = [f"r{i}@beispiel.test" for i in range(EIGENE_MAX + 2)]
    v = deute("Rechnungen kommen von " + " ".join(viele), NAME)
    assert v is not None and len(v["aktion"]["adressen"]) == EIGENE_MAX
    assert set(v["aktion"]["adressen"]) <= set(viele) and len(set(v["aktion"]["adressen"])) == EIGENE_MAX


@pytest.mark.parametrize("text", [
    "Nicht von a@beispiel.test, sondern von b@beispiel.test", "a@beispiel.test und b@beispiel.test, Steuer"])
def test_247_ac4_adressen_mit_nicht_oder_festem_grund_wartet(text):
    assert deute(text, NAME) is None, text


@pytest.mark.parametrize("name", ["", None, "PayPal Europe"])
def test_247_ac4_zwei_adressen_ohne_namen_kein_vorschlag(name):
    assert deute("Von a@beispiel.test und b@beispiel.test", name) is None


# ==== AC-2: feste Gründe ===========================================================================================

def test_205_ac2_steuervorauszahlung_ist_finanzamt_ohne_immer():
    v = deute("Steuervorauszahlung, braucht keinen Beleg", NAME)
    assert v["aktion"] == {"aktion": "kein-beleg", "grund": "finanzamt", "immer": False}
    assert v["begruendung"] == "Im Hinweis steht „Steuervorauszahlung“. Vorschlag: Kein Beleg nötig – Zahlung ans Finanzamt."


@pytest.mark.parametrize("text,grund", [
    ("Privat bezahlt", "privat"), ("Kontoführungsgebühr der Bank", "bankgebuehr"),
    ("Übertrag aufs eigene Tagesgeldkonto", "umbuchung"), ("Umbuchung", "umbuchung"),
    ("Geld aufs eigene Konto", "umbuchung"), ("Kartengebühr", "bankgebuehr"), ("Finanzkasse", "finanzamt"),
    ("Gewerbesteuer", "finanzamt"), ("Umsatzsteuern Q3", "finanzamt"), ("Steuererstattung", "finanzamt"),
    ("Privatentnahme", "privat")])
def test_205_ac2_woerter_der_festen_gruende(text, grund):
    v = deute(text, NAME)
    assert v["aktion"] == {"aktion": "kein-beleg", "grund": grund, "immer": False}, text


# ==== AC-3: immer ==================================================================================================

def test_205_ac3_immer_mit_namen():
    v = deute("Das ist jeden Monat die Steuer, alle Zahlungen an die merken", NAME)
    assert v["aktion"] == {"aktion": "kein-beleg", "grund": "finanzamt", "immer": True}
    assert v["begruendung"] == ("Im Hinweis steht „Steuer“. Vorschlag: Kein Beleg nötig – Zahlung ans Finanzamt. "
                                f"Gilt für alle Zahlungen an {NAME}.")


def test_205_ac3_immer_ohne_namen_falsch():
    v = deute("Das ist jeden Monat die Steuer, alle Zahlungen an die merken", "")
    assert v["aktion"] == {"aktion": "kein-beleg", "grund": "finanzamt", "immer": False}
    assert "Gilt für alle" not in v["begruendung"]


# ==== AC-4: kein Vorschlag =========================================================================================

@pytest.mark.parametrize("text", [
    "Rechnung vom Steuerberater kommt noch", "nicht privat", "privat, Bankgebühr",
    "buchhaltung@lieferant.example wegen Steuer",  # #247: zwei Adressen ohne Grund sind jetzt ein Vorschlag (AC-4)
    "Gehört zur Rechnung vom 3.12.", "Steuerbüro schickt das", "Das ist keine Steuer, nicht vergessen"])
def test_205_ac4_kein_vorschlag(text):
    assert deute(text, NAME) is None, text


# ==== Stand und Verlauf ============================================================================================

@pytest.mark.parametrize("arten,erwartet", [
    ([], None), ([("hinweis", "x")], "wartet"), ([("hinweis", "x"), ("vorschlag", "y")], "vorschlag"),
    ([("hinweis", "x"), ("vorschlag", "y"), ("entscheidung", "uebernommen")], "erledigt"),
    ([("hinweis", "x"), ("vorschlag", "y"), ("entscheidung", "verworfen")], "verworfen"),
    ([("hinweis", "x"), ("vorschlag", "y"), ("entscheidung", "verworfen"), ("hinweis", "z")], "wartet")])
def test_205_stand_aus_dem_juengsten_eintrag(arten, erwartet):
    assert stand([{"art": a, "text": t} for a, t in arten]) == erwartet


def _db(tmp_path):
    pfad = tmp_path / "bewegungen.sqlite"
    sqlite3.connect(pfad).close()
    return pfad


def test_205_verlauf_speichern_entscheiden_und_lesen(tmp_path):
    pfad = _db(tmp_path)
    zahlungshinweis.speichere(pfad, "Z1", "Privat bezahlt", deute("Privat bezahlt", NAME), JETZT)
    zahlungshinweis.speichere(pfad, "Z2", "Kommt noch", None, JETZT)
    alle = zahlungshinweis.lies(pfad)
    z1 = alle["Z1"]
    assert [(e["art"], e["text"]) for e in z1] == [("hinweis", "Privat bezahlt"), ("vorschlag", z1[1]["text"])]
    assert z1[1]["aktion"] == {"aktion": "kein-beleg", "grund": "privat", "immer": False}
    assert z1[1]["bezug"] == z1[0]["nr"] and all(e["zeitpunkt"] == JETZT for e in z1)
    assert stand(alle["Z2"]) == "wartet"
    nr = z1[1]["nr"]
    assert zahlungshinweis.vorschlag(pfad, "Z1", nr) == (z1[1]["aktion"], True)
    assert zahlungshinweis.vorschlag(pfad, "Z1", z1[0]["nr"]) is None  # ein Hinweis ist kein Vorschlag
    assert zahlungshinweis.vorschlag(pfad, "Z2", nr) is None  # fremde Zahlung
    assert zahlungshinweis.entscheide(pfad, "Z1", nr, "uebernommen", JETZT) is True
    assert zahlungshinweis.entscheide(pfad, "Z1", nr, "verworfen", JETZT) is False
    assert zahlungshinweis.vorschlag(pfad, "Z1", nr) == (z1[1]["aktion"], False)
    z1 = zahlungshinweis.lies(pfad)["Z1"]
    assert (z1[-1]["art"], z1[-1]["text"], z1[-1]["bezug"]) == ("entscheidung", "uebernommen", nr)
    assert stand(z1) == "erledigt"
    db = sqlite3.connect(pfad)
    assert {z[0] for z in db.execute("SELECT programm FROM zahlung_hinweis")} == {zahlungshinweis.PROGRAMM}
    db.close()


def test_205_lesen_ohne_tabelle_legt_nichts_an(tmp_path):
    pfad = _db(tmp_path)
    assert zahlungshinweis.lies(pfad) == {} and zahlungshinweis.lies(tmp_path / "fehlt.sqlite") == {}
    assert zahlungshinweis.vorschlag(pfad, "Z1", 1) is None
    db = sqlite3.connect(pfad)
    assert db.execute("SELECT name FROM sqlite_master").fetchall() == []
    db.close()
    assert not (tmp_path / "fehlt.sqlite").exists()


# ==== #206: Rückfrage, Antwort, Fehler, ungedeutet (docs/specs/fast/hinweis-claude.md) =============================
# Schnittstelle: `stand(eintraege, versuche=3)`; `speichere` legt nach einer Rückfrage den Text als `antwort` ab
# (bezug = nr der Rückfrage); `speichere_ergebnis(pfad, finom_id, nr, ergebnis, jetzt) -> bool` speichert
# {"art": "vorschlag"|"rueckfrage"|"fehler", "text", "aktion"?} mit bezug = nr, nur wenn nr noch der jüngste Eintrag
# ohne `fehler` ist; `wartende(pfad, versuche=3) -> [(finom_id, nr)]`, älteste zuerst.

def _e(nr, art, bezug=None, text="x"):
    return {"nr": nr, "art": art, "text": text, "bezug": bezug}


@pytest.mark.parametrize("eintraege,erwartet", [
    ([_e(1, "hinweis"), _e(2, "rueckfrage", 1)], "rueckfrage"),
    ([_e(1, "hinweis"), _e(2, "rueckfrage", 1), _e(3, "antwort", 2)], "wartet"),
    ([_e(1, "hinweis"), _e(2, "fehler", 1)], "wartet"),
    ([_e(1, "hinweis"), _e(2, "fehler", 1), _e(3, "fehler", 1)], "wartet"),
    ([_e(1, "hinweis"), _e(2, "fehler", 1), _e(3, "fehler", 1), _e(4, "fehler", 1)], "ungedeutet"),
    ([_e(1, "hinweis"), _e(2, "fehler", 1), _e(3, "fehler", 1), _e(4, "fehler", 1), _e(5, "hinweis")], "wartet"),
    ([_e(1, "hinweis"), _e(2, "fehler", 1), _e(3, "fehler", 1), _e(4, "rueckfrage", 1), _e(5, "antwort", 4),
      _e(6, "fehler", 5)], "wartet"),  # Fehler zählen nur auf den jüngsten Eintrag
    ([_e(1, "hinweis"), _e(2, "rueckfrage", 1), _e(3, "antwort", 2), _e(4, "fehler", 3), _e(5, "fehler", 3),
      _e(6, "fehler", 3)], "ungedeutet"),
    ([_e(1, "hinweis"), _e(2, "fehler", 1), _e(3, "vorschlag", 1)], "vorschlag"),
])
def test_206_stand_mit_rueckfrage_antwort_fehler(eintraege, erwartet):
    assert stand(eintraege) == erwartet


def test_206_stand_versuche_einstellbar():
    eintraege = [_e(1, "hinweis"), _e(2, "fehler", 1), _e(3, "fehler", 1)]
    assert stand(eintraege, versuche=2) == "ungedeutet" and stand(eintraege, versuche=3) == "wartet"


def test_206_ergebnis_rueckfrage_dann_antwort_mit_bezug(tmp_path):
    pfad = _db(tmp_path)
    zahlungshinweis.speichere(pfad, "Z1", "Das ist so ein Ding von neulich", None, JETZT)
    nr = zahlungshinweis.lies(pfad)["Z1"][0]["nr"]
    assert zahlungshinweis.speichere_ergebnis(pfad, "Z1", nr, {"art": "rueckfrage", "text": "Welches Ding?"}, JETZT) is True
    zahlungshinweis.speichere(pfad, "Z1", "Die Rechnung vom 3.12.", None, JETZT)
    z1 = zahlungshinweis.lies(pfad)["Z1"]
    assert [(e["art"], e["text"]) for e in z1] == [("hinweis", "Das ist so ein Ding von neulich"),
                                                   ("rueckfrage", "Welches Ding?"), ("antwort", "Die Rechnung vom 3.12.")]
    assert z1[1]["bezug"] == nr and z1[2]["bezug"] == z1[1]["nr"] and z1[1]["aktion"] is None
    assert stand(z1) == "wartet"


def test_206_antwort_geht_durch_die_regel(tmp_path):
    pfad = _db(tmp_path)
    zahlungshinweis.speichere(pfad, "Z1", "Kommt noch", None, JETZT)
    nr = zahlungshinweis.lies(pfad)["Z1"][0]["nr"]
    zahlungshinweis.speichere_ergebnis(pfad, "Z1", nr, {"art": "rueckfrage", "text": "Was ist es?"}, JETZT)
    zahlungshinweis.speichere(pfad, "Z1", "Privat bezahlt", deute("Privat bezahlt", NAME), JETZT)
    z1 = zahlungshinweis.lies(pfad)["Z1"]
    assert [e["art"] for e in z1] == ["hinweis", "rueckfrage", "antwort", "vorschlag"]
    assert z1[3]["bezug"] == z1[2]["nr"] and stand(z1) == "vorschlag"


def test_206_ergebnis_vorschlag_und_fehler_mit_bezug(tmp_path):
    pfad = _db(tmp_path)
    zahlungshinweis.speichere(pfad, "Z1", "Gehört zur Rechnung vom 3.12.", None, JETZT)
    nr = zahlungshinweis.lies(pfad)["Z1"][0]["nr"]
    assert zahlungshinweis.speichere_ergebnis(pfad, "Z1", nr, {"art": "fehler", "text": "exit-code"}, JETZT) is True
    assert stand(zahlungshinweis.lies(pfad)["Z1"]) == "wartet"
    aktion = {"aktion": "zuordnen", "sha256": "a" * 64, "quelle": "anhang", "dateiname": "r.pdf", "von": "claude",
              "modell": "sonnet"}
    assert zahlungshinweis.speichere_ergebnis(pfad, "Z1", nr, {"art": "vorschlag", "text": "Passt", "aktion": aktion},
                                              JETZT) is True
    z1 = zahlungshinweis.lies(pfad)["Z1"]
    assert [(e["art"], e["text"], e["bezug"]) for e in z1[1:]] == [("fehler", "exit-code", nr), ("vorschlag", "Passt", nr)]
    assert z1[2]["aktion"] == aktion and stand(z1) == "vorschlag"
    assert zahlungshinweis.vorschlag(pfad, "Z1", z1[2]["nr"]) == (aktion, True)
    db = sqlite3.connect(pfad)
    assert {z[0] for z in db.execute("SELECT programm FROM zahlung_hinweis")} == {zahlungshinweis.PROGRAMM}
    db.close()


def test_206_ergebnis_verworfen_wenn_neuer_eintrag(tmp_path):
    pfad = _db(tmp_path)
    zahlungshinweis.speichere(pfad, "Z1", "Erster Hinweis", None, JETZT)
    alt = zahlungshinweis.lies(pfad)["Z1"][0]["nr"]
    zahlungshinweis.speichere(pfad, "Z1", "Zweiter Hinweis", None, JETZT)
    vorher = zahlungshinweis.lies(pfad)
    for art in ("vorschlag", "rueckfrage", "fehler"):
        ergebnis = {"art": art, "text": "x", "aktion": {"aktion": "kein-beleg", "grund": "privat", "immer": False}
                    if art == "vorschlag" else None}
        assert zahlungshinweis.speichere_ergebnis(pfad, "Z1", alt, ergebnis, JETZT) is False, art
    assert zahlungshinweis.lies(pfad) == vorher


def test_206_ungedeutet_nach_versuchen_neuer_hinweis_startet_neu(tmp_path):
    pfad = _db(tmp_path)
    zahlungshinweis.speichere(pfad, "Z1", "Gehört zur Rechnung vom 3.12.", None, JETZT)
    nr = zahlungshinweis.lies(pfad)["Z1"][0]["nr"]
    for i in range(3):
        assert zahlungshinweis.wartende(pfad) == [("Z1", nr)], i
        zahlungshinweis.speichere_ergebnis(pfad, "Z1", nr, {"art": "fehler", "text": "zeitgrenze"}, JETZT)
    assert stand(zahlungshinweis.lies(pfad)["Z1"]) == "ungedeutet" and zahlungshinweis.wartende(pfad) == []
    zahlungshinweis.speichere(pfad, "Z1", "Doch: Rechnung vom 3.12.", None, JETZT)
    neu = zahlungshinweis.lies(pfad)["Z1"][-1]["nr"]
    assert stand(zahlungshinweis.lies(pfad)["Z1"]) == "wartet" and zahlungshinweis.wartende(pfad) == [("Z1", neu)]


def test_206_wartende_aelteste_zuerst_nur_wartet(tmp_path):
    pfad = _db(tmp_path)
    for fid, text, deutung in (("Z3", "Kommt noch", None), ("Z1", "Privat bezahlt", deute("Privat bezahlt", NAME)),
                               ("Z2", "Gehört zu Dezember", None), ("Z4", "Unklar", None)):
        zahlungshinweis.speichere(pfad, fid, text, deutung, JETZT)
    alle = zahlungshinweis.lies(pfad)
    zahlungshinweis.speichere_ergebnis(pfad, "Z4", alle["Z4"][0]["nr"], {"art": "rueckfrage", "text": "Was?"}, JETZT)
    assert zahlungshinweis.wartende(pfad) == [("Z3", alle["Z3"][0]["nr"]), ("Z2", alle["Z2"][0]["nr"])]
    zahlungshinweis.speichere(pfad, "Z3", "Doch anders", None, JETZT)  # Z3 rückt mit dem neuen Eintrag nach hinten
    assert [f for f, _ in zahlungshinweis.wartende(pfad)] == ["Z2", "Z3"]


def test_206_wartende_ohne_datei_oder_tabelle(tmp_path):
    pfad = _db(tmp_path)
    assert zahlungshinweis.wartende(pfad) == [] and zahlungshinweis.wartende(tmp_path / "fehlt.sqlite") == []
    assert not (tmp_path / "fehlt.sqlite").exists()
