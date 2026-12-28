"""#252: Beleg an BuHa geben, Schritt 1: Urteil über eine Datei nach den Regeln des Laufs, ohne etwas zu schreiben.
Spec docs/specs/eingang/beleg-pruefen.md. Alle Daten sind erfunden."""
import ast
import base64
import copy
import hashlib
import inspect
from decimal import Decimal

import pytest

from belege import auslesen, belegpruefung, erkennung, zuordnung
from belege.auslesen import Angaben
from conftest import text_pdf

REGELN = erkennung.Regeln(private_karten=["9876"])
PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==")


def rechnung(nummer="RE-2026-0815", datum="01.12.2026", betrag="49,90", zusatz=()):
    """Erfundene Rechnung als PDF mit lesbarem Text (Belegmerkmal, Betrag, Datum, Nummer)."""
    return text_pdf(["Beispiel Software GmbH", "Musterweg 1, 12345 Musterstadt", "Rechnung",
                     f"Rechnungsnummer: {nummer}", f"Rechnungsdatum: {datum}", "Leistung: Softwarelizenz Dezember",
                     "Nettobetrag 41,93 EUR", "USt 19 % 7,97 EUR", f"Gesamtbetrag {betrag} EUR", *zusatz])


EINLADUNG = text_pdf(["Beispiel Verein e.V.", "Einladung zur Mitgliederversammlung am 12.01.2027 um 19 Uhr",
                      "Tagesordnung: Begruessung, Bericht des Vorstands, Verschiedenes"])


def zahlung(fid="Z1", datum="2026-12-03", betrag=-4990, gegenpartei="Beispiel Software GmbH", zweck="Lizenz Dezember"):
    """Wie in `transaktion` (Speicher.lese) und in `lies_offene_zahlungen`, Betrag in Cent."""
    return {"finom_id": fid, "datum": datum + "T09:00:00+00:00", "betrag": betrag, "waehrung": "EUR",
            "status": "Completed", "gegenpartei": gegenpartei, "zweck": zweck}


def offen(t):
    """Eintrag der Liste „Zahlungen ohne Beleg“ (zuordnung.lies_offene_zahlungen) zu einer Zahlung."""
    return {"finom_id": t["finom_id"], "datum": t["datum"][:10], "betrag": t["betrag"], "gegenpartei": t["gegenpartei"],
            "zweck": t["zweck"]}


def angaben(nummer="RE-ALT-0001", datum="2026-11-01", brutto="49.90"):
    return Angaben(quelle="text", art="rechnung", rechnungsnummer=nummer, datum=datum, brutto=Decimal(brutto),
                   waehrung="EUR", aussteller="Beispiel Software GmbH")


def urteil(daten, name="rechnung.pdf", *, regeln=REGELN, bekannt=None, archiv_hashes=(), archiv_angaben=None,
           zahlungen=(), offene=None, freie_belege=(), vergeben=()):
    zahlungen = list(zahlungen)
    return belegpruefung.urteile(daten, name, regeln, bekannt if bekannt is not None else erkennung.Bekannt(),
                                 set(archiv_hashes), dict(archiv_angaben or {}), zahlungen,
                                 [offen(t) for t in zahlungen] if offene is None else offene,
                                 list(freie_belege), set(vergeben))


def sha(daten):
    return hashlib.sha256(daten).hexdigest()


# ---- AC-1: gleiche Prüfsumme im Archiv ------------------------------------------------------------------------

def test_ac1_gleiche_pruefsumme_im_archiv_schon_da():
    d = rechnung()
    u = urteil(d, archiv_hashes={sha(d)}, zahlungen=[zahlung()])
    assert (u["urteil"], u["grund"]) == ("schon_da", "archiv")


# ---- AC-2: gleicher Beleg im Archiv (Rechnungsnummer oder Betrag und Datum) -----------------------------------

def test_ac2_gleiche_rechnungsnummer_andere_bytes_schon_da():
    u = urteil(rechnung(), archiv_angaben={"a" * 64: angaben(nummer="RE-2026-0815")})
    assert (u["urteil"], u["grund"]) == ("schon_da", "archiv_gleich")


def test_ac2_gleicher_betrag_und_gleiches_datum_schon_da():
    u = urteil(rechnung(), archiv_angaben={"a" * 64: angaben(nummer="RE-ANDERS-9", datum="2026-12-01")})
    assert (u["urteil"], u["grund"]) == ("schon_da", "archiv_gleich")


def test_ac2_gleicher_betrag_anderes_datum_andere_nummer_ist_monatsrechnung():
    u = urteil(rechnung(), archiv_angaben={"a" * 64: angaben(nummer="RE-ANDERS-9", datum="2026-11-01")})
    assert u["urteil"] != "schon_da"
    assert (u["urteil"], u["grund"]) == ("ohne_zahlung", "beleg")


# ---- AC-3: DATEV-Bestand („liegt schon beim Steuerbüro“) ------------------------------------------------------

def test_ac3_pruefsumme_im_bestand_schon_da_datev():
    d = rechnung()
    u = urteil(d, bekannt=erkennung.Bekannt(hashes={sha(d)}))
    assert (u["urteil"], u["grund"]) == ("schon_da", "datev")


def test_ac3_gleicher_text_im_bestand_schon_da_datev(tmp_path):
    (tmp_path / "bestand").mkdir()
    (tmp_path / "bestand" / "re.pdf").write_bytes(rechnung())
    bekannt = erkennung.lies_bestand(tmp_path / "bestand", REGELN)
    anders = rechnung() + b"\n% andere Bytes, gleicher Text\n"
    assert sha(anders) not in bekannt.hashes
    u = urteil(anders, bekannt=bekannt)
    assert (u["urteil"], u["grund"]) == ("schon_da", "datev")


def test_ac3_nur_andere_rechnung_im_bestand_bleibt_bei_den_folgenden_stufen(tmp_path):
    (tmp_path / "bestand").mkdir()
    (tmp_path / "bestand" / "re.pdf").write_bytes(rechnung(nummer="RE-2026-0001", datum="01.10.2026", betrag="12,00"))
    bekannt = erkennung.lies_bestand(tmp_path / "bestand", REGELN)
    u = urteil(rechnung(), bekannt=bekannt)
    assert (u["urteil"], u["grund"]) == ("ohne_zahlung", "beleg")


def test_ac3_gleiche_rechnungsnummer_im_bestand_allein_ist_keine_eigene_stufe():
    u = urteil(rechnung(), bekannt=erkennung.Bekannt(rechnungen={"RE-2026-0815"}))
    assert (u["urteil"], u["grund"]) == ("ohne_zahlung", "beleg")


# ---- AC-4: kein Beleg nach den Regeln -------------------------------------------------------------------------

@pytest.mark.parametrize("daten,regel", [
    (EINLADUNG, "kein Belegmerkmal"),
    (text_pdf(["Allgemeine Geschäftsbedingungen der Beispiel Software GmbH", "Stand Dezember 2026",
               "1. Geltungsbereich: Diese Bedingungen gelten fuer alle Vertraege."]), "kein Rechnungsdokument"),
    (rechnung(zusatz=["Bezahlt mit Karte **** 9876"]), "mit privater Karte bezahlt"),
])
def test_ac4_kein_beleg_mit_dem_grund_der_regel(daten, regel):
    u = urteil(daten, "brief.pdf")  # „rechnung“ im Dateinamen wäre für die Regeln schon ein Belegmerkmal
    assert (u["urteil"], u["grund"]) == ("kein_beleg", regel)


def test_ac4_urteil_enthaelt_keine_inhalte_der_datei():
    u = urteil(EINLADUNG)
    assert "Mitgliederversammlung" not in repr(u) and "Beispiel Verein" not in repr(u)


# ---- AC-5, AC-17: genau eine eindeutige offene Zahlung, gleich wie der Lauf -----------------------------------

def test_ac5_eine_eindeutige_offene_zahlung():
    t = zahlung("Z1", "2026-12-03")
    u = urteil(rechnung(), zahlungen=[t, zahlung("Z9", "2026-12-02", -100)])
    assert u["urteil"] == "zahlung" and u["finom_id"] == "Z1" and u["unklar"] is False
    assert u["zahlung"] == {"datum": "2026-12-03", "betrag": -4990, "gegenpartei": "Beispiel Software GmbH",
                            "zweck": "Lizenz Dezember"}


@pytest.mark.parametrize("tag", ["2026-12-01", "2026-12-04"])
def test_ac5_zahltag_0_bis_3_tage_nach_dem_belegdatum(tag):
    assert urteil(rechnung(), zahlungen=[zahlung("Z1", tag)])["urteil"] == "zahlung"


@pytest.mark.parametrize("tag", ["2026-11-30", "2026-12-05"])
def test_ac5_ausserhalb_von_0_bis_3_tagen_keine_zahlung(tag):
    assert urteil(rechnung(), zahlungen=[zahlung("Z1", tag)])["urteil"] == "ohne_zahlung"


@pytest.mark.parametrize("zahlungen,freie", [
    ([zahlung("Z1", "2026-12-03")], []),
    ([zahlung("Z1", "2026-12-02"), zahlung("Z2", "2026-12-03")], []),
    ([zahlung("Z1", "2026-12-03")], [("b" * 64, angaben(nummer="RE-ANDERS-7", datum="2026-12-02"))]),
    ([zahlung("Z1", "2026-12-03"), zahlung("Z2", "2026-12-20", -12345)], [("b" * 64, angaben(brutto="123.45",
                                                                                           datum="2026-12-19"))]),
])
def test_ac17_gleiche_paare_wie_der_lauf(zahlungen, freie):
    d = rechnung()
    lauf = [p for p in zuordnung._eindeutig(zahlungen, [(sha(d), auslesen.lies(d, "rechnung.pdf", REGELN)), *freie], set())
            if p[1] == sha(d)]
    u = urteil(d, zahlungen=zahlungen, freie_belege=freie)
    assert ([u.get("finom_id")] if u["urteil"] == "zahlung" else []) == [p[0] for p in lauf]


def test_ac17_keine_eigenen_regeln_und_keine_funktion_ueber_50_zeilen():
    quelle = inspect.getsource(belegpruefung)
    baum = ast.parse(quelle)
    funktionen = [n for n in ast.walk(baum) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
    assert funktionen and all(n.end_lineno - n.lineno + 1 <= 50 for n in funktionen)
    namen = {n.name for n in funktionen}
    assert not namen & {"_eindeutig", "_gleiches_dokument", "beurteile", "lies"}
    for regel in ("_eindeutig", "_gleiches_dokument", "beurteile"):
        assert regel in quelle, regel
    assert not {"EINDEUTIG_NACH", "WEIT_VOR", "WEIT_NACH"} & {n.id for n in ast.walk(baum) if isinstance(n, ast.Name)
                                                             and isinstance(n.ctx, ast.Store)}


# ---- AC-6: mehrdeutig oder keine passende Zahlung -------------------------------------------------------------

@pytest.mark.parametrize("zahlungen,freie", [
    ([zahlung("Z1", "2026-12-02"), zahlung("Z2", "2026-12-03")], []),
    ([], []),
    ([zahlung("Z1", "2026-12-03", -4991)], []),
    ([zahlung("Z1", "2026-12-03")], [("b" * 64, angaben(nummer="RE-ANDERS-7", datum="2026-12-02"))]),
])
def test_ac6_ohne_zahlung_nie_mehrere_vorschlaege(zahlungen, freie):
    u = urteil(rechnung(), zahlungen=zahlungen, freie_belege=freie)
    assert (u["urteil"], u["grund"], u["unklar"]) == ("ohne_zahlung", "beleg", False)
    assert "finom_id" not in u and "zahlung" not in u


def test_ac6_eindeutige_zahlung_die_nicht_offen_ist_zaehlt_nicht():
    u = urteil(rechnung(), zahlungen=[zahlung("Z1", "2026-12-03")], offene=[])
    assert (u["urteil"], u["grund"]) == ("ohne_zahlung", "beleg")


def test_ac6_vergebene_zahlung_zaehlt_nicht():
    u = urteil(rechnung(), zahlungen=[zahlung("Z1", "2026-12-03")], vergeben={"Z1"})
    assert u["urteil"] == "ohne_zahlung"


# ---- AC-7: UNKLAR (Bild ohne lesbaren Text), Auslesestand gesetzt ohne OCR ------------------------------------

@pytest.fixture
def ausgelesen(monkeypatch):
    """Das Auslesen liefert erfundene Angaben (kein OCR); `belegpruefung` liest über `auslesen.lies`."""
    monkeypatch.setattr(auslesen, "lies", lambda daten, name="", regeln=None: angaben(nummer="RE-FOTO-0042",
                                                                                      datum="2026-12-01"))


def test_ac7_unklar_mit_eindeutiger_zahlung_ist_zahlung(ausgelesen):
    u = urteil(PNG, "foto.png", zahlungen=[zahlung("Z1", "2026-12-02")])
    assert (u["urteil"], u["finom_id"], u["unklar"]) == ("zahlung", "Z1", True)


def test_ac7_unklar_ohne_zahlung(ausgelesen):
    u = urteil(PNG, "foto.png")
    assert (u["urteil"], u["grund"], u["unklar"]) == ("ohne_zahlung", "unklar", True)
    assert "Bild, Text nicht lesbar" in repr(u)


# ---- AC-9: nichts verändert, auch nicht `Bekannt` -------------------------------------------------------------

@pytest.mark.parametrize("daten", [rechnung(), EINLADUNG, rechnung(zusatz=["Zahlungsbestätigung"])])
def test_ac9_bekannt_bleibt_unveraendert(tmp_path, daten):
    (tmp_path / "b").mkdir()
    (tmp_path / "b" / "alt.pdf").write_bytes(rechnung(nummer="RE-2026-0001", datum="01.10.2026", betrag="12,00"))
    bekannt = erkennung.lies_bestand(tmp_path / "b", REGELN)
    vorher = copy.deepcopy(bekannt)
    zahlungen = [zahlung("Z1", "2026-12-03")]
    eingaben = [zahlungen, [offen(zahlung("Z1", "2026-12-03"))], [("b" * 64, angaben())], {"Z7"}]
    kopien = copy.deepcopy(eingaben)
    belegpruefung.urteile(daten, "rechnung.pdf", REGELN, bekannt, {"c" * 64}, {"d" * 64: angaben()}, *eingaben)
    assert bekannt == vorher and eingaben == kopien


# ---- AC-11: Reihenfolge der Stufen ----------------------------------------------------------------------------

def test_ac11_archiv_vor_steuerbuero():
    d = rechnung()
    u = urteil(d, archiv_hashes={sha(d)}, bekannt=erkennung.Bekannt(hashes={sha(d)}))
    assert (u["urteil"], u["grund"]) == ("schon_da", "archiv")


def test_ac11_archiv_vor_gleichem_beleg():
    d = rechnung()
    u = urteil(d, archiv_hashes={sha(d)}, archiv_angaben={"a" * 64: angaben(nummer="RE-2026-0815")})
    assert u["grund"] == "archiv"


def test_ac11_gleicher_beleg_vor_steuerbuero():
    d = rechnung()
    u = urteil(d, archiv_angaben={"a" * 64: angaben(nummer="RE-2026-0815")}, bekannt=erkennung.Bekannt(hashes={sha(d)}))
    assert (u["urteil"], u["grund"]) == ("schon_da", "archiv_gleich")


def test_ac11_steuerbuero_vor_kein_beleg():
    u = urteil(EINLADUNG, bekannt=erkennung.Bekannt(hashes={sha(EINLADUNG)}))
    assert (u["urteil"], u["grund"]) == ("schon_da", "datev")


def test_ac11_archiv_vor_kein_beleg():
    u = urteil(EINLADUNG, archiv_hashes={sha(EINLADUNG)})
    assert (u["urteil"], u["grund"]) == ("schon_da", "archiv")


def test_ac11_kein_beleg_vor_zahlung():
    d = rechnung(zusatz=["Bezahlt mit Karte **** 9876"])
    u = urteil(d, zahlungen=[zahlung("Z1", "2026-12-03")])
    assert (u["urteil"], u["grund"]) == ("kein_beleg", "mit privater Karte bezahlt")


def test_ac11_zahlung_vor_ohne_zahlung_auch_bei_unklar(ausgelesen):
    assert urteil(PNG, "foto.png", zahlungen=[zahlung("Z1", "2026-12-02")])["urteil"] == "zahlung"


# ---- AC-9: Schnappschuss der Datenbank legt im Datenordner nichts an, auch bei verwaister -wal ohne -shm -------

def test_ac9_verwaiste_wal_ohne_shm_wird_gelesen_und_nichts_angelegt(tmp_path):
    import shutil
    import sqlite3

    quelle, daten = tmp_path / "quelle", tmp_path / "daten"
    quelle.mkdir()
    daten.mkdir()
    db = sqlite3.connect(quelle / "bewegungen.sqlite")
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA wal_autocheckpoint=0")
    db.execute("CREATE TABLE transaktion (finom_id TEXT, betrag INTEGER)")
    db.commit()
    db.execute("INSERT INTO transaktion VALUES ('Z-WAL', -4990)")  # steht nur in der -wal
    db.commit()
    for n in ("bewegungen.sqlite", "bewegungen.sqlite-wal"):
        shutil.copyfile(quelle / n, daten / n)
    db.close()
    vorher = {p.name: sha(p.read_bytes()) for p in daten.iterdir()}
    assert set(vorher) == {"bewegungen.sqlite", "bewegungen.sqlite-wal"}
    with belegpruefung.schnappschuss(daten / "bewegungen.sqlite") as kopie:
        zahlungen, _, _ = belegpruefung.lies_bewegungen(kopie)
    assert [z["finom_id"] for z in zahlungen] == ["Z-WAL"]
    assert {p.name: sha(p.read_bytes()) for p in daten.iterdir()} == vorher


# ---- #254 AC-11: gelesene Angaben in der Antwort, beim gleichen Beleg im Archiv dessen Prüfsumme -----------------

ANGABEN_254 = {"aussteller": "Beispiel Software GmbH", "nummer": "RE-2026-0815", "datum": "2026-12-01", "betrag": 4990}


def test_254_ac11_angaben_aussteller_datum_betrag_urteil_unveraendert():
    d = rechnung()
    u = urteil(d, zahlungen=[zahlung()])
    assert (u["urteil"], u["finom_id"]) == ("zahlung", "Z1")
    assert u["angaben"] == ANGABEN_254
    assert "beleg" not in u
    assert urteil(d)["angaben"] == ANGABEN_254 and urteil(d)["urteil"] == "ohne_zahlung"


def test_254_ac11_gleiche_rechnung_im_archiv_mit_pruefsumme_und_angaben_des_archivierten():
    alt = angaben(nummer="RE-2026-0815", datum="2026-11-20", brutto="49.90")
    u = urteil(rechnung(), archiv_angaben={"b" * 64: alt, "a" * 64: angaben(nummer="RE-ANDERS-1", brutto="1.00")})
    assert (u["urteil"], u["grund"]) == ("schon_da", "archiv_gleich")
    assert u["angaben"] == ANGABEN_254
    assert u["beleg"] == {"sha256": "b" * 64, "angaben": {"aussteller": "Beispiel Software GmbH", "nummer": "RE-2026-0815",
                                                          "datum": "2026-11-20", "betrag": 4990}}


def test_254_ac11_gleiche_pruefsumme_beleg_ist_die_datei_selbst():
    d = rechnung()
    u = urteil(d, archiv_hashes={sha(d)})
    assert (u["urteil"], u["grund"]) == ("schon_da", "archiv")
    assert u["beleg"]["sha256"] == sha(d) and u["angaben"] == ANGABEN_254


def test_254_ac11_kein_beleg_ohne_angaben():
    u = urteil(EINLADUNG, "einladung.pdf")
    assert u["urteil"] == "kein_beleg" and "angaben" not in u and "beleg" not in u
