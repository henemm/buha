"""#400: Hinweis an Claude, BuHa sucht mit den Angaben des Betreibers (docs/specs/fast/hinweis-angaben-suchen.md).

Nummern (ab 6 Ziffern, auch mit Leerzeichen) und Namen aus dem Text des Betreibers, in BuHa gegebene Belege der letzten
Tage und die Summe von Einzelbeträgen (#399: `angaben["positionen"]`, Cent). Nur Attrappen; alle Namen, Nummern,
Beträge erfunden.
"""

import hashlib
from datetime import date

from belege import hinweis_claude, hinweis_suche
from conftest import text_pdf
from test_hinweis_suche import _Stand, _e, _je_sha, _zahlung

HEUTE = date(2026, 12, 20)


def _gegeben(s, tmp_path, name="fahrkarten.pdf", *, datum="2026-12-18", text="Ihre Fahrkarten", positionen=None,
             belegdatum="2027-05-15"):
    """Ein in BuHa gegebener offener Eintrag (Datei im Ordner), wie `vorlage.merke_hochgeladen` ihn anlegt."""
    daten = text_pdf([text])
    sha = hashlib.sha256(daten).hexdigest()
    (tmp_path / sha).write_bytes(daten)
    angaben = {"betrag": None, "datum": belegdatum, "aussteller": None, "nummer": None}
    if positionen:
        angaben["positionen"] = positionen
    s.zustand["anhaenge"][sha] = {"stand": "offen", "grund": "beleg", "dateiname": name, "datum": datum, "von": "BuHa",
                                  "betreff": "in BuHa gegeben", "mail_id": "hochgeladen:" + sha, "teil_id": "hochgeladen",
                                  "angaben": angaben}
    s.liste.append({"sha256": sha, "quelle": "anhang", "betreff": "in BuHa gegeben", "dateiname": name,
                    "datum": belegdatum, "betrag": None, "nummer": None, "aussteller": None, "absender": "BuHa",
                    "von": "BuHa"})  # wie `dienst._kandidaten` jeden offenen Eintrag liefert
    return sha


def _suche(s, tmp_path, text, zahlung=None):
    return hinweis_suche.kandidaten(zahlung or _zahlung(betrag=-15000), [_e(1, "hinweis", text)], s.liste, {}, s.zustand,
                                    postfach=s.postfach, ordner=tmp_path, heute=HEUTE)


def test_400_nummern_ab_sechs_ziffern_auch_mit_leerzeichen_ohne_betraege_und_daten():
    text = "Buchungsnummer 9876 5432, Kunde 123456, Betrag 150,00 EUR am 02.10.2026, PLZ 12345, nochmal 98765432"
    assert hinweis_suche.nummern([_e(1, "hinweis", text)]) == ["98765432", "123456"]


def test_400_gegebener_beleg_der_letzten_tage_immer_kandidat_mit_einzelbetraegen_und_summe(tmp_path):
    s = _Stand()
    sha = _gegeben(s, tmp_path, positionen=[10000, 5000])  # Reisetag als Datum, ohne Betrag: sonst nie Kandidat
    kandidaten, gesucht = _suche(s, tmp_path, "Habe ich gerade hochgeladen, die Summe aus beiden Fahrkarten stimmt.")
    k = _je_sha(kandidaten)[sha]
    assert k["quelle"] == "anhang" and k["positionen"] == [10000, 5000]
    assert k["passend"] == ["in BuHa gegeben", "Summe von Einzelbeträgen gleich Zahlungsbetrag"]
    e = hinweis_claude.eingabe(_zahlung(betrag=-15000), [_e(1, "hinweis", "x")], kandidaten, gesucht=gesucht)
    zeile = next(z for z in e.splitlines() if "fahrkarten.pdf" in z)
    assert '"positionen": ["100,00 EUR", "50,00 EUR"]' in zeile and "Summe von Einzelbeträgen" in zeile
    assert "in BuHa gegebene Belege der letzten 14 Tage" in next(z for z in e.splitlines() if z.startswith("Gesucht"))


def test_400_alter_gegebener_beleg_nur_mit_nummer_aus_dem_hinweis_im_text_der_datei(tmp_path):
    s = _Stand()
    sha = _gegeben(s, tmp_path, datum="2026-10-01", text="Fahrkarte Buchungsnummer 9876 5432")
    assert _suche(s, tmp_path, "Das war eine Dienstreise.")[0] == []
    kandidaten, gesucht = _suche(s, tmp_path, "Die Buchungsnummer ist 98765432.")
    assert _je_sha(kandidaten)[sha]["passend"] == ["Nummer aus dem Hinweis"] and gesucht["nummern"] == ["98765432"]
    assert "Nummern aus dem Hinweis: 98765432" in hinweis_claude._gesucht(gesucht)


def test_400_nummer_aus_dem_hinweis_in_dateiname_oder_betreff_auch_ausserhalb_des_zeitfensters(tmp_path):
    s = _Stand()
    sha = s.beleg("buchung-98765432.pdf", datum="2026-01-05", betrag=999)
    s.beleg("andere-11112222.pdf", datum="2026-01-05", betrag=999)
    kandidaten, _ = _suche(s, tmp_path, "Buchungsnummer 9876 5432")
    assert list(_je_sha(kandidaten)) == [sha]


def test_400_nummer_geht_als_eigene_suche_ins_postfach(tmp_path):
    s = _Stand()
    _suche(s, tmp_path, "Buchungsnummer 9876 5432")
    assert s.service.suchen[0] == '"98765432"'


def test_400_name_aus_dem_hinweis_beim_aussteller_im_zeitfenster(tmp_path):
    s = _Stand()
    sha = s.beleg("ticket.pdf", datum="2026-12-08", betrag=10000)
    s.liste[-1]["aussteller"] = "Bahnbeispiel Reisen AG"
    s.beleg("fern.pdf", datum="2026-01-05", betrag=10000)
    s.liste[-1]["aussteller"] = "Bahnbeispiel Reisen AG"
    zahlung = _zahlung(betrag=-15000, gegenpartei="KARTENZAHLUNG 4711")
    assert _suche(s, tmp_path, "Das war eine Dienstreise.", zahlung)[0] == []
    kandidaten, _ = _suche(s, tmp_path, "Die Fahrkarten sind von Bahnbeispiel.", zahlung)
    assert list(_je_sha(kandidaten)) == [sha] and kandidaten[0]["passend"] == ["Name aus dem Hinweis"]


def test_400_teile_einer_adresse_und_buha_sind_keine_namen(tmp_path):
    s = _Stand()
    s.merke("brief.pdf", von="Muster Verein <news@verein-muster.test>", datum="2026-12-08")
    _gegeben(s, tmp_path, datum="2026-10-01")
    kandidaten, _ = _suche(s, tmp_path, "Ich habe ihn in BuHa gegeben, kam von info@muster.test")
    assert kandidaten == []


def test_400_einzelbetraege_ohne_passende_summe_kein_hinweis(tmp_path):
    s = _Stand()
    sha = _gegeben(s, tmp_path, positionen=[10000, 4000])
    kandidaten, _ = _suche(s, tmp_path, "gerade hochgeladen")
    assert _je_sha(kandidaten)[sha]["passend"] == ["in BuHa gegeben"]


def test_400_claude_waehlt_den_gegebenen_beleg_vorschlag_zuordnen(tmp_path):
    import json

    s = _Stand()
    sha = _gegeben(s, tmp_path, positionen=[10000, 5000])
    eintraege = [_e(1, "hinweis", "Gerade hochgeladen, Summe beider Fahrkarten.")]
    kandidaten, _ = _suche(s, tmp_path, eintraege[0]["text"])
    v = hinweis_claude.pruefe(json.dumps({"type": "result", "is_error": False, "result": json.dumps(
        {"aktion": "zuordnen", "kandidat": 1, "begruendung": "Summe der Fahrkarten passt."})}),
        _zahlung(betrag=-15000), eintraege, kandidaten, "sonnet")
    assert v["art"] == "vorschlag" and v["aktion"]["sha256"] == sha and v["aktion"]["quelle"] == "anhang"
