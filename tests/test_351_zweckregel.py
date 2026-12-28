"""#351: „Kein Beleg nötig“ nach Konto und Stichwort im Verwendungszweck (ADR-0027, Nachtrag)."""
import sqlite3

from conftest import zahlung, zahlungen_anlegen

from belege import zahlungshinweis, zuordnung

KONTO = "DE00123456789012345678"
JETZT = "2026-12-28T08:00:00+00:00"
PRIVAT = "Privat (Gesellschafter)"
NAME = "Erika Muster"


def _db(tmp_path):
    pfad = tmp_path / "daten" / "bewegungen.sqlite"
    zahlungen_anlegen(pfad, [
        zahlung("D-1", "2026-11-30", 50000, NAME, "Gesellschafter Darlehen", iban=KONTO),
        zahlung("D-2", "2026-11-20", -30000, "E. Muster", "GESELLSCHAFTERDARLEHEN Rate", iban="DE00 1234 5678 9012 3456 78"),
        zahlung("R-1", "2026-11-25", -1000, NAME, "Rechnung 4711", iban=KONTO),
        zahlung("R-2", "2026-11-26", -2000, NAME, "", iban=KONTO),
        zahlung("A-1", "2026-11-27", -3000, NAME, "Darlehen", iban="DE00987654321098765432")])
    return pfad


def _offen(s):
    return sorted(z["finom_id"] for z in s.offene_zahlungen("2026-01-01", "2026-12-31"))


def test_351_regel_nach_konto_und_stichwort_nimmt_nur_darlehen_zahlungen_heraus(tmp_path):
    s = zuordnung.Speicher(_db(tmp_path))
    assert s.kein_beleg("D-1", PRIVAT, JETZT, immer=True, zweck="Darlehen") is True
    assert _offen(s) == ["A-1", "R-1", "R-2"]  # beide Richtungen, bisherige Zahlungen, nicht die Rechnungen, nicht das andere Konto
    (regel,) = s.regeln()
    assert regel["schluessel"] == f"iban:{KONTO}~zweck~DARLEHEN" and "Darlehen" in regel["name"]


def test_351_spaeter_eingelesene_darlehen_zahlung_ist_nicht_offen(tmp_path):
    pfad = _db(tmp_path)
    s = zuordnung.Speicher(pfad)
    s.kein_beleg("D-1", PRIVAT, JETZT, immer=True, zweck="Darlehen")
    db = sqlite3.connect(pfad)
    db.execute("INSERT INTO transaktion (finom_id, datum, betrag, waehrung, richtung, status, gegenpartei, iban, zweck, roh, "
               "erstmals, zuletzt) VALUES ('N-1', '2026-12-05', 1000, 'EUR', 'Incoming', 'Completed', ?, ?, 'Darlehen Dez', '{}', 'x', 'x')",
               (NAME, KONTO))
    db.commit()
    db.close()
    assert "N-1" not in _offen(s)


def test_351_aufheben_macht_die_zahlungen_wieder_offen(tmp_path):
    s = zuordnung.Speicher(_db(tmp_path))
    s.kein_beleg("D-1", PRIVAT, JETZT, immer=True, zweck="Darlehen")
    assert s.regel_aufheben(f"iban:{KONTO}~zweck~DARLEHEN") is True
    assert "D-2" in _offen(s)  # nur die Einzelzahlung D-1 bleibt erledigt


def test_351_unbrauchbares_stichwort_schreibt_nichts(tmp_path):
    import pytest

    s = zuordnung.Speicher(_db(tmp_path))
    with pytest.raises(ValueError, match="zweck"):
        s.kein_beleg("D-1", PRIVAT, JETZT, immer=True, zweck="ab")
    assert "D-1" in _offen(s) and s.regeln() == []


def test_351_deutung_erkennt_stichwort_im_zweck_und_text_und_aktion_stimmen_ueberein():
    v = zahlungshinweis.deute("Privat, wenn „Gesellschafter Darlehen“ im Zweck steht", NAME)
    assert v["aktion"] == {"aktion": "kein-beleg", "grund": "privat", "immer": True, "zweck": "Darlehen"}
    assert "in deren Verwendungszweck „Darlehen“ steht" in v["begruendung"]
    assert "andere Zahlungen dorthin brauchen weiter einen Beleg" in v["begruendung"]


def test_351_deutung_ohne_gruendewort_nur_mit_gesellschafterdarlehen():
    v = zahlungshinweis.deute('Gesellschafterdarlehen: wenn "Darlehen" im Verwendungszweck steht', NAME)
    assert v["aktion"]["zweck"] == "Darlehen" and v["aktion"]["grund"] == "privat"
    assert zahlungshinweis.deute('Darlehen, wenn "Darlehen" im Zweck steht', NAME) is None  # kein Gesellschafter: bleibt offen


def test_351_deutung_ohne_namen_ohne_stichwortregel():
    v = zahlungshinweis.deute("Privat, wenn „Gesellschafter Darlehen“ im Zweck steht", "")
    assert v["aktion"] == {"aktion": "kein-beleg", "grund": "privat", "immer": False}


def test_351_uebergabe_fuehrt_die_darlehen_zahlungen_als_ohne_beleg(tmp_path):
    pfad = _db(tmp_path)
    zuordnung.Speicher(pfad).kein_beleg("D-1", PRIVAT, JETZT, immer=True, zweck="Darlehen")
    ids = sorted(z["finom_id"] for z in zuordnung.lies_ohne_beleg(pfad, "2026-01-01", "2026-12-31"))
    assert ids == ["D-1", "D-2"]
