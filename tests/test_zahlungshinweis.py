"""Hinweis zu einer Zahlung (#205): Regel `deute`, Stand und Verlauf. AC-1 bis AC-4 der Spec
docs/specs/fast/hinweis-zahlung.md. Alle Sätze, Namen und Adressen erfunden."""

import sqlite3

import pytest

from belege import texte_de, zahlungshinweis, zuordnung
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


# ==== #248: frühere Entscheidungen für Claude (docs/specs/fast/hinweis-entscheidungen.md, AC-4, AC-7) ==============
# Schnittstelle: `fruehere(pfad, ohne) -> {"konto", "regeln", "entscheidungen"}`, nur lesend; REGELN_MAX = 30,
# ENTSCHEIDUNGEN_MAX = 20. Alle Namen und IBANs erfunden.

KONTO_248 = "DE00123456789012345678"
VERMIETER_KONTO_248 = "DE00987654321098765432"
LEER_248 = {"konto": None, "regeln": [], "entscheidungen": []}


def _zahlungen_248(tmp_path, zusatz=()):
    from conftest import zahlung, zahlungen_anlegen

    pfad = tmp_path / "bewegungen.sqlite"
    zahlungen_anlegen(pfad, [
        zahlung("Z-A", "2026-11-30", -50000, "Erika Muster", "Gesellschafterdarlehen", iban=KONTO_248),
        zahlung("Z-B", "2026-11-20", -30000, "E. Muster", "Darlehen Rate", iban=KONTO_248),
        zahlung("Z-V", "2026-11-18", -900, "Beispiel Laden", "Einkauf", iban=VERMIETER_KONTO_248),
        zahlung("Z-W", "2026-11-17", -800, "Beispiel Kiosk", "Kaffee"),
        *zusatz])
    return pfad


def _regeln_248(pfad, regeln):
    """Regeln direkt in `ohne_beleg_regel`: (schluessel, name, grund, zeitpunkt)."""
    db = sqlite3.connect(pfad)
    for t in zuordnung.TABELLEN:
        db.execute(t)
    db.executemany("INSERT INTO ohne_beleg_regel (schluessel, name, grund, zeitpunkt, programm) VALUES (?, ?, ?, ?, 'test')",
                   regeln)
    db.commit()
    db.close()


def _uebernommen_248(pfad, fid, text, name, weg="uebernommen"):
    """Hinweis mit Regel-Vorschlag und Entscheidung `weg`; gibt die nr des Vorschlags zurück."""
    zahlungshinweis.speichere(pfad, fid, text, deute(text, name), JETZT)
    nr = zahlungshinweis.lies(pfad)[fid][-1]["nr"]
    assert zahlungshinweis.entscheide(pfad, fid, nr, weg, JETZT) is True
    return nr


def test_ac4_fruehere_konto_regeln_und_uebernommene_entscheidung_248(tmp_path):
    """AC-4: GIVEN eine übernommene Einzelentscheidung `kein-beleg`/`privat` zu Zahlung A (Hinweis „Privat,
    Gesellschafterdarlehen“), eine Kontoregel und eine Namensregel, dazu eine Entscheidung zu B, ein Anhang-Hinweis, ein
    verworfener und ein offener Vorschlag / WHEN `fruehere(pfad, B)` / THEN Konto von B, beide Regeln (Konto bzw. None)
    und genau die Entscheidung zu A mit Gegenpartei, Konto, Zweck, Aktion, Grund, `immer` falsch und Text des Betreibers."""
    pfad = _zahlungen_248(tmp_path)
    _regeln_248(pfad, [("BEISPIELKIOSK", "Beispiel Kiosk", "Bankgebühr", "2026-12-20T08:00:00+00:00"),
                       ("iban:" + VERMIETER_KONTO_248, "Beispiel Vermieter GmbH", "Privat (Gesellschafter)",
                        "2026-12-21T08:00:00+00:00")])
    _uebernommen_248(pfad, "Z-A", "Privat, Gesellschafterdarlehen", "Erika Muster")
    _uebernommen_248(pfad, "Z-B", "Kontoführungsgebühr der Bank", "E. Muster")  # die Zahlung B selbst fehlt
    _uebernommen_248(pfad, "anhang:" + "a" * 64, "Privat bezahlt", "Erika Muster")  # Anhänge fehlen
    _uebernommen_248(pfad, "Z-V", "Privat bezahlt", "Beispiel Laden", weg="verworfen")  # verworfen zählt nicht
    zahlungshinweis.speichere(pfad, "Z-W", "Privat bezahlt", deute("Privat bezahlt", "Beispiel Kiosk"), JETZT)  # offen
    vorher = pfad.read_bytes()
    f = zahlungshinweis.fruehere(pfad, "Z-B")
    assert f["konto"] == KONTO_248
    assert f["regeln"] == [
        {"gegenpartei": "Beispiel Vermieter GmbH", "konto": VERMIETER_KONTO_248, "grund": "Privat (Gesellschafter)"},
        {"gegenpartei": "Beispiel Kiosk", "konto": None, "grund": "Bankgebühr"}]
    assert f["entscheidungen"] == [{"datum": "2026-11-30", "gegenpartei": "Erika Muster", "konto": KONTO_248,
                                    "verwendungszweck": "Gesellschafterdarlehen", "aktion": "kein-beleg", "grund": "privat",
                                    "immer": False, "betreiber": "Privat, Gesellschafterdarlehen"}]
    assert pfad.read_bytes() == vorher  # nur lesend


def test_ac4_betreiber_ist_der_letzte_text_vor_dem_vorschlag_248(tmp_path):
    """AC-4: GIVEN zu Zahlung V ein Hinweis, eine Rückfrage und eine Antwort mit Adresse, deren Vorschlag `quelle`
    übernommen wurde / WHEN `fruehere(pfad, B)` / THEN trägt die Entscheidung die Antwort als Text des Betreibers, die
    Adresse und weder Grund noch `immer`."""
    pfad = _zahlungen_248(tmp_path)
    zahlungshinweis.speichere(pfad, "Z-V", "Kommt noch", None, JETZT)
    nr = zahlungshinweis.lies(pfad)["Z-V"][0]["nr"]
    zahlungshinweis.speichere_ergebnis(pfad, "Z-V", nr, {"art": "rueckfrage", "text": "Von wem kommt der Beleg?"}, JETZT)
    antwort = "Belege kommen von buchhaltung@laden.example"
    zahlungshinweis.speichere(pfad, "Z-V", antwort, deute(antwort, "Beispiel Laden"), JETZT)
    v = zahlungshinweis.lies(pfad)["Z-V"][-1]["nr"]
    assert zahlungshinweis.entscheide(pfad, "Z-V", v, "uebernommen", JETZT) is True
    (e,) = zahlungshinweis.fruehere(pfad, "Z-B")["entscheidungen"]
    assert e["betreiber"] == antwort and e["aktion"] == "quelle" and e["adressen"] == ["buchhaltung@laden.example"]
    assert e["gegenpartei"] == "Beispiel Laden" and e["konto"] == VERMIETER_KONTO_248
    assert "grund" not in e and "immer" not in e


def test_ac4_hoechstens_20_entscheidungen_und_30_regeln_die_neuesten_248(tmp_path):
    """AC-4: GIVEN 25 übernommene Entscheidungen und 35 Regeln / WHEN `fruehere` / THEN nur die 20 neuesten
    Entscheidungen und die 30 neuesten Regeln, neueste zuerst."""
    from conftest import zahlung

    pfad = _zahlungen_248(tmp_path, zusatz=[zahlung(f"Z-{i:02d}", "2026-10-01", -100 - i, f"Beispiel Firma {i:02d}", "x")
                                            for i in range(25)])
    _regeln_248(pfad, [(f"REGEL{i:02d}", f"Regel {i:02d}", "Bankgebühr", f"2026-12-20T08:{i:02d}:00+00:00")
                       for i in range(35)])
    for i in range(25):
        _uebernommen_248(pfad, f"Z-{i:02d}", "Privat bezahlt", f"Beispiel Firma {i:02d}")
    assert (zahlungshinweis.REGELN_MAX, zahlungshinweis.ENTSCHEIDUNGEN_MAX) == (30, 20)
    f = zahlungshinweis.fruehere(pfad, "Z-B")
    assert [e["gegenpartei"] for e in f["entscheidungen"]] == [f"Beispiel Firma {i:02d}" for i in range(24, 4, -1)]
    assert [r["gegenpartei"] for r in f["regeln"]] == [f"Regel {i:02d}" for i in range(34, 4, -1)]


def test_ac7_fruehere_ohne_datei_oder_tabellen_leer_und_legt_nichts_an_248(tmp_path):
    """AC-7: GIVEN keine Datei bzw. eine Datenbank ohne Tabellen / WHEN `fruehere` / THEN leere Werte, keine Datei und
    keine Tabelle angelegt."""
    fehlt = tmp_path / "fehlt.sqlite"
    assert zahlungshinweis.fruehere(fehlt, "Z1") == LEER_248 and not fehlt.exists()
    pfad = _db(tmp_path)
    assert zahlungshinweis.fruehere(pfad, "Z1") == LEER_248
    db = sqlite3.connect(pfad)
    assert db.execute("SELECT name FROM sqlite_master").fetchall() == []
    db.close()


def test_ac7_fruehere_nur_mit_transaktion_ohne_regeln_und_hinweise_248(tmp_path):
    """AC-7: GIVEN nur die Tabelle `transaktion` (keine `zahlung_hinweis`, keine `ohne_beleg_regel`) / WHEN `fruehere` /
    THEN keine Regeln und keine Entscheidungen, das Konto der Zahlung (unbekannte Zahlung: None), nichts angelegt."""
    from conftest import zahlung

    pfad = tmp_path / "bewegungen.sqlite"
    db = sqlite3.connect(pfad)
    from belege import bewegungen

    db.execute(bewegungen.TABELLE)
    z = zahlung("Z-B", "2026-11-20", -30000, "E. Muster", "Darlehen Rate", iban=KONTO_248)
    db.execute("INSERT INTO transaktion (finom_id, datum, betrag, waehrung, richtung, status, gegenpartei, iban, zweck, roh, "
               "erstmals, zuletzt) VALUES (?, ?, ?, 'EUR', 'Outgoing', 'Completed', ?, ?, ?, '{}', 'x', 'x')",
               (z["finom_id"], z["datum"], z["betrag"], z["gegenpartei"], z["iban"], z["zweck"]))
    db.commit()
    db.close()
    assert zahlungshinweis.fruehere(pfad, "Z-B") == {**LEER_248, "konto": KONTO_248}
    assert zahlungshinweis.fruehere(pfad, "Z-FEHLT") == LEER_248
    db = sqlite3.connect(pfad)
    assert [z[0] for z in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")] == ["transaktion"]
    db.close()


# ==== #401: Ausweg statt weiterer Rückfrage: eigener Stand, wartet nicht auf Claude, ein neuer Text ist ein Hinweis ====

def test_401_ausweg_beendet_das_warten_und_der_naechste_text_ist_ein_neuer_hinweis(tmp_path):
    pfad = _db(tmp_path)
    zahlungshinweis.speichere(pfad, "Z1", "Beleg hochgeladen, Summe aus zwei Fahrkarten", None, JETZT)
    nr = zahlungshinweis.lies(pfad)["Z1"][-1]["nr"]
    assert zahlungshinweis.speichere_ergebnis(pfad, "Z1", nr, {"art": "ausweg", "text": "Weg"}, JETZT)
    assert stand(zahlungshinweis.lies(pfad)["Z1"]) == "ausweg" and zahlungshinweis.wartende(pfad) == []
    zahlungshinweis.speichere(pfad, "Z1", "Noch ein Versuch", None, JETZT)
    z1 = zahlungshinweis.lies(pfad)["Z1"]
    assert z1[-1]["art"] == "hinweis" and stand(z1) == "wartet"
