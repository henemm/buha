"""Buchungsvorschläge speichern, lesen und entscheiden (#96, AC-6 bis AC-10). Alle Daten erfunden."""

import json
import sqlite3
from datetime import date

import pytest

from belege.cli import main
from conftest import text_pdf

KOPF = ("Konto;Beschriftung Konto;Datum;BU;Gegenkonto;Beschriftung Gegenkonto;Buchungstext;Belegfeld 1;"
        "Umsatz Soll;Umsatz Haben")
CONFIG = ('[archiv]\ntyp = "lokal"\npfad = "archiv"\n[index]\npfad = "manifest.jsonl"\nzustand = "zustand.json"\n'
          '[zuordnung]\nab = "2026-04-01"\n[kontierung]\nkontoblatt = "kontoblatt.csv"\n')
JETZT = "2026-04-20T08:00:00+00:00"

# Alpha: 3 gleiche Buchungen (wahrscheinlich); Bravo: 1 Buchung (unsicher); Charlie: bisher nur 511, Beleg 19 % (unsicher);
# Delta: 2 gleiche Buchungen (wahrscheinlich).
KONTOBLATT = [
    "70001;Alpha Software GmbH;05.01.2026;401;6300;Software;Alpha;ERF-A1;;119,00",
    "70001;Alpha Software GmbH;05.02.2026;401;6300;Software;Alpha;ERF-A2;;119,00",
    "70001;Alpha Software GmbH;05.03.2026;401;6300;Software;Alpha;ERF-A3;;119,00",
    "70002;Bravo Druck GmbH;06.03.2026;401;6400;Druckkosten;Bravo;ERF-B1;;42,00",
    "70003;Charlie Reinigung KG;07.02.2026;511;6500;Reinigung;Charlie;ERF-C1;;59,50",
    "70003;Charlie Reinigung KG;07.03.2026;511;6500;Reinigung;Charlie;ERF-C2;;59,50",
    "70004;Delta Bürobedarf GmbH;08.02.2026;401;6600;Büromaterial;Delta;ERF-D1;;11,90",
    "70004;Delta Bürobedarf GmbH;08.03.2026;401;6600;Büromaterial;Delta;ERF-D2;;11,90",
]


def _beleg(name: str, tag: str, betrag: str, nummer: str) -> bytes:
    return text_pdf([name, "Erfundene Straße 1, 12345 Musterstadt", f"Rechnungsnummer: {nummer}",
                     f"Rechnungsdatum: {tag}.04.2026", f"1 Leistung {betrag} €", "MwSt 19 %", f"Gesamtbetrag {betrag} €"])


BELEGE = {  # Datei → (Aussteller, Tag im April, Betrag, Rechnungsnummer)
    "a1.pdf": ("Alpha Software GmbH", "03", "119,00", "ERF-101"),
    "a2.pdf": ("Alpha Software GmbH", "10", "238,00", "ERF-102"),
    "b.pdf": ("Bravo Druck GmbH", "05", "42,00", "ERF-201"),
    "c.pdf": ("Charlie Reinigung KG", "12", "59,50", "ERF-301"),
    "d.pdf": ("Delta Bürobedarf GmbH", "15", "11,90", "ERF-401"),
}


def kontoblatt(tmp_path, zeilen):
    (tmp_path / "kontoblatt.csv").write_bytes(("\n".join(["Kontoblatt erfunden;;;;;;;;;", KOPF, *zeilen]) + "\n")
                                              .encode("utf-8-sig"))


def bestand(tmp_path, dateien=tuple(BELEGE)) -> list[str]:
    (tmp_path / "config.toml").write_text(CONFIG, encoding="utf-8")
    kontoblatt(tmp_path, KONTOBLATT)
    eingang = tmp_path / "eingang"
    eingang.mkdir()
    for d in dateien:
        (eingang / d).write_bytes(_beleg(*BELEGE[d]))
    cfg = ["--config", str(tmp_path / "config.toml")]
    assert main(cfg + ["ordner", str(eingang)]) == 0
    return cfg


def kontieren(cfg) -> None:
    assert main(cfg + ["kontieren"]) == 0


def speicher(tmp_path):
    from belege import buchungen

    return buchungen.Speicher(tmp_path / "buchungen.sqlite")


def zeilen(tmp_path, sql: str, *werte) -> list[tuple]:
    db = sqlite3.connect(tmp_path / "buchungen.sqlite")
    try:
        return db.execute(sql, werte).fetchall()
    finally:
        db.close()


def sha_von(tmp_path, nummer: str) -> str:
    return zeilen(tmp_path, "SELECT sha256 FROM vorschlag WHERE rechnungsnummer = ?", nummer)[0][0]


def vorschlag(tmp_path, sha: str) -> tuple:
    return zeilen(tmp_path, "SELECT konto, gegenkonto, schluessel, stufe, gruende, zeitpunkt FROM vorschlag "
                            "WHERE sha256 = ?", sha)[0]


def entscheide_wie_vorgeschlagen(s, tmp_path, sha: str) -> bool:
    konto, gegenkonto, schluessel = vorschlag(tmp_path, sha)[:3]
    return s.entscheide(sha, konto, gegenkonto, schluessel, JETZT)


def anzahl(tmp_path, tabelle: str) -> int:
    return zeilen(tmp_path, f"SELECT count(*) FROM {tabelle}")[0][0]


def test_ac6_offen_neu_berechnet_entschieden_unveraendert_archiv_nicht_gelesen(tmp_path, monkeypatch, capsys):
    cfg = bestand(tmp_path, ("a1.pdf", "a2.pdf", "b.pdf"))
    assert main(cfg + ["zuordnen"]) == 0  # Angaben als Zwischenstand in bewegungen.sqlite
    kontieren(cfg)
    s = speicher(tmp_path)
    # #2: entschieden wird ein anderer Lieferant; eine Entscheidung für Alpha gälte auch für den zweiten Alpha-Beleg
    erster, zweiter = sha_von(tmp_path, "ERF-201"), sha_von(tmp_path, "ERF-102")
    assert vorschlag(tmp_path, zweiter)[1] == 6300
    assert entscheide_wie_vorgeschlagen(s, tmp_path, erster) is False
    entschieden_vorher = vorschlag(tmp_path, erster)

    # Das Kontoblatt ändert sich: Alpha geht jetzt öfter auf 6310.
    kontoblatt(tmp_path, KONTOBLATT + [f"70001;Alpha Software GmbH;0{m}.03.2026;401;6310;Cloud;Alpha;ERF-A{m}0;;119,00"
                                       for m in (6, 7, 8, 9)])

    def kein_archiv(*_a, **_k):
        raise AssertionError("Archiv für schon bekannte Belege gelesen")

    import belege.archiv

    monkeypatch.setattr(belege.archiv, "oeffne", kein_archiv)
    capsys.readouterr()
    kontieren(cfg)
    assert vorschlag(tmp_path, zweiter)[1] == 6310
    assert vorschlag(tmp_path, erster) == entschieden_vorher
    assert anzahl(tmp_path, "vorschlag") == 3


def test_ac7_bestaetigt_ohne_regel_zweiter_aufruf_valueerror(tmp_path):
    cfg = bestand(tmp_path, ("a1.pdf",))
    kontieren(cfg)
    s = speicher(tmp_path)
    sha = sha_von(tmp_path, "ERF-101")
    assert entscheide_wie_vorgeschlagen(s, tmp_path, sha) is False
    assert zeilen(tmp_path, "SELECT sha256, art, konto, gegenkonto, schluessel, zeitpunkt FROM entscheidung") == [
        (sha, "bestaetigt", 70001, 6300, "401", JETZT)]
    assert anzahl(tmp_path, "regel") == 0
    with pytest.raises(ValueError):
        s.entscheide(sha, 70001, 6400, "401", "2026-04-21T08:00:00+00:00")
    assert anzahl(tmp_path, "entscheidung") == 1 and anzahl(tmp_path, "regel") == 0


def test_ac8_geaendert_mit_regel_gilt_fuer_naechsten_beleg(tmp_path):
    cfg = bestand(tmp_path, ("a1.pdf", "a2.pdf"))
    kontieren(cfg)
    s = speicher(tmp_path)
    erster, zweiter = sha_von(tmp_path, "ERF-101"), sha_von(tmp_path, "ERF-102")
    assert vorschlag(tmp_path, zweiter)[3] in ("unsicher", "wahrscheinlich")
    assert s.entscheide(erster, 70001, 6400, "401", JETZT) is True
    assert zeilen(tmp_path, "SELECT sha256, art, konto, gegenkonto, schluessel FROM entscheidung") == [
        (erster, "geaendert", 70001, 6400, "401")]
    assert zeilen(tmp_path, "SELECT konto, gegenkonto, schluessel, zeitpunkt, sha256 FROM regel") == [
        (70001, 6400, "401", JETZT, erster)]
    kontieren(cfg)
    konto, gegenkonto, schluessel, stufe = vorschlag(tmp_path, zweiter)[:4]
    assert (konto, gegenkonto, schluessel, stufe) == (70001, 6400, "401", "sicher")
    assert zweiter not in [e["sha256"] for e in s.offene()]
    sicher = s.offene("sicher")
    assert [e["sha256"] for e in sicher] == [zweiter]
    assert sicher[0]["stufe"] == "sicher" and sicher[0]["stufe_grund"] == "Deine Regel für diesen Lieferanten"
    assert sicher[0]["konto"] == {"nummer": 6400, "name": "Druckkosten"}


def test_ac9_unbekannte_kennung_und_wert_ausserhalb_auswahl(tmp_path):
    cfg = bestand(tmp_path, ("a1.pdf",))
    kontieren(cfg)
    s = speicher(tmp_path)
    sha = sha_von(tmp_path, "ERF-101")
    with pytest.raises(KeyError):
        s.entscheide("0" * 64, 70001, 6300, "401", JETZT)
    with pytest.raises(ValueError):
        s.entscheide(sha, 70001, 9999, "401", JETZT)  # Konto gibt es nicht
    with pytest.raises(ValueError):
        s.entscheide(sha, 79999, 6300, "401", JETZT)  # Lieferant gibt es nicht
    with pytest.raises(ValueError):
        s.entscheide(sha, 70001, 6300, "999", JETZT)  # Steuer gibt es nicht
    assert anzahl(tmp_path, "entscheidung") == 0 and anzahl(tmp_path, "regel") == 0
    assert entscheide_wie_vorgeschlagen(s, tmp_path, sha) is False  # der Vorschlag ist weiter offen


def test_ac10_offene_nur_unsichere_neueste_zuerst_mit_namen(tmp_path):
    cfg = bestand(tmp_path)
    kontieren(cfg)
    s = speicher(tmp_path)
    assert s.entscheide(sha_von(tmp_path, "ERF-101"), 70001, 6400, "401", JETZT) is True
    kontieren(cfg)  # a2 wird sicher, d bleibt wahrscheinlich, b und c unsicher

    offen = s.offene()
    assert [e["rechnungsnummer"] for e in offen] == ["ERF-301", "ERF-201"]  # 12.04. vor 05.04.
    assert all(e["stufe"] == "unsicher" for e in offen)
    c, b = offen
    assert c["lieferant"] == {"nummer": 70003, "name": "Charlie Reinigung KG"}
    assert c["konto"] == {"nummer": 6500, "name": "Reinigung"}
    assert c["steuer"] == {"schluessel": "401", "text": "19 % Vorsteuer"}
    assert c["stufe_grund"] == "Steuer laut Beleg, bei diesem Lieferanten neu"
    assert c["gruende"] == ["Steuer laut Beleg, bei diesem Lieferanten neu"]
    assert (c["betrag"], c["datum"], c["dateiname"], c["format"]) == (5950, "2026-04-12", "c.pdf", "pdf")
    assert b["stufe_grund"] == "Bisher nur 1 Beleg von diesem Lieferanten"
    assert b["konto"] == {"nummer": 6400, "name": "Druckkosten"}
    assert str(tmp_path) not in json.dumps(offen) and "/" not in json.dumps([e["dateiname"] for e in offen])

    wahrscheinlich = s.offene("wahrscheinlich")
    assert [e["rechnungsnummer"] for e in wahrscheinlich] == ["ERF-401"]
    assert wahrscheinlich[0]["stufe_grund"] == "Bisher 2 Belege, immer dieses Konto"
    assert [e["rechnungsnummer"] for e in s.offene("sicher")] == ["ERF-102"]

    a = s.auswahl()
    assert {"nummer": 70003, "name": "Charlie Reinigung KG"} in a["lieferanten"]
    assert {"nummer": 6600, "name": "Büromaterial"} in a["konten"]
    assert {(x["nummer"]) for x in a["lieferanten"]} == {70001, 70002, 70003, 70004}
    assert {(x["nummer"]) for x in a["konten"]} == {6300, 6400, 6500, 6600}
    steuer = {x["schluessel"]: x["text"] for x in a["steuer"]}
    assert steuer["401"] == "19 % Vorsteuer" and steuer["402"] == "7 % Vorsteuer"
    assert steuer["511"] == "Ausland (Steuer schuldet der Empfänger)" and steuer[""] == "ohne Steuer"


def test_ac10_steuer_in_worten():
    from decimal import Decimal

    from belege.texte_de import steuer_text

    assert steuer_text("401") == "19 % Vorsteuer" and steuer_text("402") == "7 % Vorsteuer"
    assert steuer_text("511") == "Ausland (Steuer schuldet der Empfänger)" and steuer_text("") == "ohne Steuer"
    assert steuer_text("mehrere", [Decimal(7), Decimal(19)]) == "7 % und 19 % Vorsteuer"
    assert steuer_text("94") == "Schlüssel 94"


def test_96_f001_kontoblatt_nur_kopfzeile_ausgang_1_nichts_gespeichert(tmp_path, capsys):
    cfg = bestand(tmp_path)
    kontieren(cfg)
    vorher = (zeilen(tmp_path, "SELECT * FROM vorschlag ORDER BY sha256"),
              zeilen(tmp_path, "SELECT * FROM konto_name ORDER BY nummer, art"))
    assert vorher[1]
    kontoblatt(tmp_path, [])  # nur Kopfzeile, keine Buchungen
    capsys.readouterr()
    assert main(cfg + ["kontieren"]) == 1
    assert "keine Buchungen" in capsys.readouterr().err
    assert (zeilen(tmp_path, "SELECT * FROM vorschlag ORDER BY sha256"),
            zeilen(tmp_path, "SELECT * FROM konto_name ORDER BY nummer, art")) == vorher


@pytest.mark.parametrize("inhalt", [b"", "Kontoblatt erfunden;;;\n70001;Alpha;05.01.2026;401;6300\n".encode("utf-8-sig")])
def test_96_f002_kontoblatt_leer_oder_ohne_kopfzeile_ausgang_1(tmp_path, capsys, inhalt):
    cfg = bestand(tmp_path)
    kontieren(cfg)
    vorher = zeilen(tmp_path, "SELECT * FROM konto_name ORDER BY nummer, art")
    (tmp_path / "kontoblatt.csv").write_bytes(inhalt)
    capsys.readouterr()
    assert main(cfg + ["kontieren"]) == 1
    assert "Kopfzeile" in capsys.readouterr().err
    assert zeilen(tmp_path, "SELECT * FROM konto_name ORDER BY nummer, art") == vorher



# --- #23 gebuchte(von, bis, arten): was ins Quartalspaket gehört und was offen bleibt -------------------------------

def _sha(n: int) -> str:
    return f"{n:064x}"


def _v(n: int, **kw) -> dict:
    """Ein erfundener Vorschlag im Quartal 4/2026; Personenkonto 70001, Gegenkonto 6805, Schlüssel 401, 119,00 €."""
    werte = dict(sha256=_sha(n), konto=70001, gegenkonto=6805, schluessel="401", stufe="sicher", betrag=11900,
                 datum="2026-11-04", rechnungsnummer=f"ERF-{n}", dateiname=f"beleg{n}.pdf")
    werte.update(kw)
    return werte


NAMEN = [(70001, "Beispielfirma GmbH", "lieferant"), (70002, "Musterstrom AG", "lieferant"),
         (10011, "Musterkunde AG", "lieferant"), (6805, "Telefon", "gegenkonto"), (6815, "Hosting", "gegenkonto"),
         (4400, "Erlöse 19 %", "gegenkonto")]


def _gebuchte(tmp_path, vorschlaege, entscheidungen=(), arten=None, von=date(2026, 10, 1), bis=date(2026, 12, 31)):
    from conftest import buchungsdaten

    s = buchungsdaten(tmp_path / "buchungen.sqlite", vorschlaege, entscheidungen, NAMEN)
    arten = {v["sha256"]: "rechnung" for v in vorschlaege} if arten is None else arten
    gebucht, offen = s.gebuchte(von, bis, arten)
    return {z["sha256"]: z for z in gebucht}, {z["sha256"]: z for z in offen}


def test_gebuchte_mit_entscheidung_gilt_die_entscheidung(tmp_path):
    """AC-4: Ein unsicherer Vorschlag mit Entscheidung „geändert“ ist gebucht, mit den Werten der Entscheidung."""
    gebucht, offen = _gebuchte(tmp_path, [_v(1, stufe="unsicher")],
                               [(_sha(1), "geaendert", 70002, 6815, "402")])
    z = gebucht[_sha(1)]
    assert (z["personenkonto"], z["gegenkonto"], z["schluessel"]) == (70002, 6815, "402")
    assert z["name"] == "Musterstrom AG" and z["betrag"] == 11900 and z["datum"] == "2026-11-04"
    assert z["rechnungsnummer"] == "ERF-1" and z["dateiname"] == "beleg1.pdf"
    assert not offen


def test_gebuchte_ohne_pruefung_sicher_und_wahrscheinlich(tmp_path):
    """AC-4: Sichere und wahrscheinliche Vorschläge ohne Entscheidung gelten als gebucht, mit den Werten des Vorschlags."""
    gebucht, offen = _gebuchte(tmp_path, [_v(1), _v(2, stufe="wahrscheinlich", konto=10011, gegenkonto=4400,
                                                    schluessel="")])
    assert set(gebucht) == {_sha(1), _sha(2)} and not offen
    assert (gebucht[_sha(1)]["personenkonto"], gebucht[_sha(1)]["name"]) == (70001, "Beispielfirma GmbH")
    assert (gebucht[_sha(2)]["personenkonto"], gebucht[_sha(2)]["gegenkonto"], gebucht[_sha(2)]["schluessel"]) == \
        (10011, 4400, "")


def test_gebuchte_offen_mit_grund(tmp_path):
    """AC-4: unsicher ohne Entscheidung, Schlüssel „mehrere“ (auch entschieden), ohne Datum, ohne Betrag, ohne Konto."""
    vorschlaege = [_v(1, stufe="unsicher"), _v(2, schluessel="mehrere", saetze=["19", "7"]),
                   _v(3, schluessel="mehrere", saetze=["19", "7"]), _v(4, datum=None), _v(5, betrag=None),
                   _v(6, gegenkonto=None), _v(7, konto=None)]
    gebucht, offen = _gebuchte(tmp_path, vorschlaege, [(_sha(3), "bestaetigt", 70001, 6805, None)])
    assert not gebucht
    assert {s: z["grund"] for s, z in offen.items()} == {
        _sha(1): "unsicher", _sha(2): "mehrere Steuersätze", _sha(3): "mehrere Steuersätze", _sha(4): "ohne Datum",
        _sha(5): "ohne Betrag", _sha(6): "ohne Konto", _sha(7): "ohne Konto"}


def test_gebuchte_gutschrift_auf_kreditor_ist_gebucht(tmp_path):
    """#4 AC-2/AC-3: Eine Gutschrift auf einen Kreditor ist gebucht und gekennzeichnet; Beleg ohne Art bleibt offen;
    Gutschrift auf einen Debitor, unsicher oder ohne Datum bleibt offen mit Grund."""
    vorschlaege = [_v(1), _v(2), _v(3), _v(4, konto=10011, gegenkonto=4400, schluessel=""), _v(5, stufe="unsicher"),
                   _v(6, datum=None)]
    arten = {_sha(1): "rechnung", _sha(2): "gutschrift", _sha(4): "gutschrift", _sha(5): "gutschrift",
             _sha(6): "gutschrift"}
    gebucht, offen = _gebuchte(tmp_path, vorschlaege, arten=arten)
    assert set(gebucht) == {_sha(1), _sha(2)}
    assert (gebucht[_sha(1)]["gutschrift"], gebucht[_sha(2)]["gutschrift"]) == (False, True)
    assert {s: z["grund"] for s, z in offen.items()} == {
        _sha(3): "Art unbekannt", _sha(4): "Gutschrift an Kunden", _sha(5): "unsicher", _sha(6): "ohne Datum"}


def test_gebuchte_personenkonto_ausserhalb_der_bereiche_offen(tmp_path):
    """Personenkonto 50000 ist weder Kreditor (7xxxx) noch Debitor (1xxxx) und gehört nicht ins Paket."""
    gebucht, offen = _gebuchte(tmp_path, [_v(1, konto=50000), _v(2)])
    assert set(gebucht) == {_sha(2)} and _sha(1) in offen and offen[_sha(1)]["grund"]


def test_gebuchte_zeitraum_nach_belegdatum(tmp_path):
    """AC-5: Maßgeblich ist das Belegdatum; die Grenztage gehören dazu, Tage davor und danach nicht (auch nicht offen)."""
    vorschlaege = [_v(1, datum="2026-09-30"), _v(2, datum="2026-10-01"), _v(3, datum="2026-12-31"),
                   _v(4, datum="2027-01-01"), _v(5, datum="2026-09-30", stufe="unsicher")]
    gebucht, offen = _gebuchte(tmp_path, vorschlaege)
    assert set(gebucht) == {_sha(2), _sha(3)}
    assert not offen


def test_gebuchte_aendert_die_datenbank_nicht(tmp_path):
    """Lesen für das Paket schreibt nichts in buchungen.sqlite."""
    from conftest import buchungsdaten

    pfad = tmp_path / "buchungen.sqlite"
    s = buchungsdaten(pfad, [_v(1), _v(2, stufe="unsicher")], (), NAMEN)
    vorher = pfad.read_bytes()
    s.gebuchte(date(2026, 10, 1), date(2026, 12, 31), {_sha(1): "rechnung", _sha(2): "rechnung"})
    assert pfad.read_bytes() == vorher


def test_gebuchte_betrag_null_bleibt_offen(tmp_path):
    """Adversary F001: Betrag 0 gehört nicht ins Paket (der Stapel verlangt einen positiven Umsatz)."""
    gebucht, offen = _gebuchte(tmp_path, [_v(1, betrag=0), _v(2)])
    assert set(gebucht) == {_sha(2)} and offen[_sha(1)]["grund"] == "ohne Betrag"


# --- #101 offene(*stufen): sichere und wahrscheinliche Vorschläge für die Gruppe „Ohne Prüfung gebucht“ ---------------

def test_101_ac1_offene_mehrere_stufen_neueste_zuerst_entschiedene_fehlen(tmp_path):
    """AC-1: GIVEN sichere, wahrscheinliche und unsichere Vorschläge, zwei davon entschieden;
    WHEN offene("sicher", "wahrscheinlich"); THEN genau die nicht entschiedenen sicheren und wahrscheinlichen,
    Datum absteigend, bei gleichem Datum nach sha256; offene() liefert weiter nur die unsicheren."""
    from conftest import buchungsdaten

    vorschlaege = [_v(1, datum="2026-11-04"), _v(2, stufe="wahrscheinlich", datum="2026-12-01"),
                   _v(3, datum="2026-12-01"), _v(4, stufe="unsicher", datum="2026-12-10"),
                   _v(5, stufe="wahrscheinlich", datum="2026-10-15"), _v(6, datum="2026-12-20"),
                   _v(7, stufe="wahrscheinlich", datum="2026-12-21"), _v(8, stufe="unsicher", datum="2026-11-11")]
    s = buchungsdaten(tmp_path / "buchungen.sqlite", vorschlaege,
                      [(_sha(6), "bestaetigt", 70001, 6805, "401"), (_sha(7), "geaendert", 70002, 6815, "401")], NAMEN)

    gebucht = s.offene("sicher", "wahrscheinlich")

    assert [e["sha256"] for e in gebucht] == [_sha(2), _sha(3), _sha(1), _sha(5)]
    assert [e["stufe"] for e in gebucht] == ["wahrscheinlich", "sicher", "sicher", "wahrscheinlich"]
    assert gebucht[0]["lieferant"] == {"nummer": 70001, "name": "Beispielfirma GmbH"}
    assert gebucht[0]["konto"] == {"nummer": 6805, "name": "Telefon"}
    assert set(gebucht[0]) == set(s.offene()[0])
    assert [e["sha256"] for e in s.offene()] == [_sha(4), _sha(8)]


# --- #98: Belege mit Teilen je Steuersatz (AC-4, AC-6) ----------------------------------------------------------------

TEILE = [["402", 10700], ["401", 23800]]


def test_98_ac4_gebuchte_mit_teilen(tmp_path):
    """Mit Teilen ist ein „mehrere“-Beleg gebucht: eine Zeile je Beleg, Teile mit Schlüssel und Bruttoteil in Cent."""
    gebucht, offen = _gebuchte(tmp_path, [_v(1, schluessel="mehrere", saetze=["7", "19"], teile=TEILE, betrag=34500),
                                          _v(2, schluessel="mehrere", saetze=["7", "19"], teile=TEILE, betrag=34500,
                                             stufe="unsicher"),
                                          _v(3, schluessel="mehrere", saetze=["7", "19"])],
                               [(_sha(2), "bestaetigt", 70001, 6805, None)])
    assert set(gebucht) == {_sha(1), _sha(2)} and set(offen) == {_sha(3)}
    for n in (1, 2):
        z = gebucht[_sha(n)]
        assert z["teile"] == [{"schluessel": "402", "betrag": 10700}, {"schluessel": "401", "betrag": 23800}]
        assert (z["personenkonto"], z["gegenkonto"], z["betrag"]) == (70001, 6805, 34500)
    assert gebucht[_sha(2)]["geprueft"] and not gebucht[_sha(1)]["geprueft"]
    assert offen[_sha(3)]["grund"] == "mehrere Steuersätze" and "teile" not in offen[_sha(3)]


def test_98_ac4_teile_aus_dem_lauf_gespeichert(tmp_path):
    """`zeile` schreibt die Teile des Vorschlags; nach einer Entscheidung in BuHa bleiben sie erhalten."""
    from decimal import Decimal
    from types import SimpleNamespace

    from belege import buchungen
    from belege.auslesen import Angaben
    from belege.kontierung import Vorschlag

    e = SimpleNamespace(sha256=_sha(7), dateiname="beleg7.pdf", format="pdf")
    a = Angaben(brutto=Decimal("345.00"), datum="2026-11-04", rechnungsnummer="ERF-7")
    v = Vorschlag(konto=70001, gegenkonto=6805, schluessel="mehrere", saetze=[Decimal(7), Decimal(19)],
                  teile=[("402", 10700), ("401", 23800)])
    s = buchungen.Speicher(tmp_path / "buchungen.sqlite")
    s.speichere([buchungen.zeile(e, a, v, "unsicher", "Neuer Lieferant", "2026-12-20T05:17:00+00:00")], {}, NAMEN)
    assert s.entscheide(_sha(7), 70001, 6805, None, "2026-12-21T08:00:00+00:00") is False
    gebucht, offen = buchungen.Speicher.lesend(tmp_path / "buchungen.sqlite").gebuchte(
        date(2026, 10, 1), date(2026, 12, 31), {_sha(7): "rechnung"})
    assert not offen and [g["teile"] for g in gebucht] == [[{"schluessel": "402", "betrag": 10700},
                                                            {"schluessel": "401", "betrag": 23800}]]


ALTES_SCHEMA = (
    "CREATE TABLE vorschlag (sha256 TEXT PRIMARY KEY, konto INTEGER, gegenkonto INTEGER, schluessel TEXT, "
    "saetze TEXT NOT NULL, stufe TEXT NOT NULL, stufe_grund TEXT NOT NULL, gruende TEXT NOT NULL, betrag INTEGER, datum TEXT, "
    "rechnungsnummer TEXT, dateiname TEXT NOT NULL, format TEXT NOT NULL, zeitpunkt TEXT NOT NULL, programm TEXT NOT NULL)")


def test_98_ac6_alte_datenbank_ohne_spalte_teile(tmp_path):
    """Eine Datenbank ohne Spalte `teile` wird weiterbenutzt; ihre Vorschläge gelten als ohne Teile."""
    from belege import buchungen

    pfad = tmp_path / "buchungen.sqlite"
    db = sqlite3.connect(pfad)
    for tabelle in (ALTES_SCHEMA, *buchungen.TABELLEN[1:]):  # übrige Tabellen wie im alten Stand
        db.execute(tabelle)
    db.executemany("INSERT INTO vorschlag VALUES (?, 70001, 6805, ?, '[\"7\", \"19\"]', 'sicher', '', '[]', 34500, "
                   "'2026-11-04', ?, 'beleg.pdf', 'pdf', '2026-12-20T05:17:00+00:00', 'alt')",
                   [(_sha(1), "mehrere", "ERF-1"), (_sha(2), "401", "ERF-2")])
    db.commit()
    db.close()
    arten = {_sha(1): "rechnung", _sha(2): "rechnung"}
    gebucht, offen = buchungen.Speicher.lesend(pfad).gebuchte(date(2026, 10, 1), date(2026, 12, 31), arten)
    assert [g["sha256"] for g in gebucht] == [_sha(2)] and "teile" not in gebucht[0]
    assert [(o["sha256"], o["grund"]) for o in offen] == [(_sha(1), "mehrere Steuersätze")]
    s = buchungen.Speicher(pfad)
    assert s.offene("sicher") and s.lese()[2] == {}  # nachgerüstet, ohne Fehler
    gebucht, offen = buchungen.Speicher.lesend(pfad).gebuchte(date(2026, 10, 1), date(2026, 12, 31), arten)
    assert [g["sha256"] for g in gebucht] == [_sha(2)] and [o["grund"] for o in offen] == ["mehrere Steuersätze"]


def test_98_f003_nachruesten_bei_gleichzeitigem_start_ohne_fehler(tmp_path):
    """Hat ein anderer Prozess die Spalte schon nachgerüstet, endet das Nachrüsten ohne Fehler."""
    from belege import buchungen

    pfad = tmp_path / "buchungen.sqlite"
    buchungen.Speicher(pfad).lese()  # Spalte vorhanden
    db = sqlite3.connect(pfad)

    class VorDemAnderen:  # sieht die Spalte noch nicht, wie kurz bevor der andere Prozess sie anlegt
        def execute(self, sql, *werte):
            return [] if sql.startswith("PRAGMA") else db.execute(sql, *werte)

    try:
        buchungen._spalte_teile(VorDemAnderen())  # ALTER TABLE trifft auf „duplicate column“
        assert [z[1] for z in db.execute("PRAGMA table_info(vorschlag)")].count("teile") == 1
    finally:
        db.close()


# ==== #145: Sonderfall Fremdwährung (Spec docs/specs/fast/sonderfall-fremdwaehrung.md), alle Daten erfunden ==========

def _gebuchte_euro(tmp_path, vorschlaege, euro, gezahlt=None, arten=None):
    """`euro`: EZB-Betrag in Cent je Fremdwährungsbeleg (#140); `gezahlt`: Summe der zugeordneten Zahlung, ohne Angabe
    gleich `euro` (keine Kursdifferenz)."""
    from conftest import buchungsdaten

    s = buchungsdaten(tmp_path / "buchungen.sqlite", vorschlaege, (), NAMEN)
    gezahlt = {k: v for k, v in (euro or {}).items() if v is not None} if gezahlt is None else gezahlt
    arten = arten or {v["sha256"]: "rechnung" for v in vorschlaege}
    gebucht, offen = s.gebuchte(date(2026, 10, 1), date(2026, 12, 31), arten, euro, gezahlt)
    return {z["sha256"]: z for z in gebucht}, {z["sha256"]: z for z in offen}


def test_145_ac3_gebuchte_mit_euro_betrag_und_schluessel_511(tmp_path):
    """AC-3: USD 20.00, wahrscheinlich, Euro-Betrag 1855: gebucht mit 1855 und Schlüssel 511, nie mit 2000."""
    gebucht, offen = _gebuchte_euro(tmp_path, [_v(1, schluessel="511", betrag=2000, stufe="wahrscheinlich"), _v(2)],
                                    {_sha(1): 1855})
    assert not offen
    assert (gebucht[_sha(1)]["betrag"], gebucht[_sha(1)]["schluessel"]) == (1855, "511")
    assert gebucht[_sha(2)]["betrag"] == 11900  # EUR-Beleg: Betrag vom Beleg


def test_145_ac4_ohne_euro_betrag_offen_mit_eigenem_grund(tmp_path):
    """AC-4: USD-Beleg ohne zugeordnete Zahlung: offen mit Grund „Fremdwährung ohne Euro-Betrag“ (#140: mit Kurs)."""
    gebucht, offen = _gebuchte_euro(tmp_path, [_v(1, schluessel="511", betrag=2000)], {_sha(1): 1852}, {})
    assert not gebucht
    assert offen[_sha(1)]["grund"] == "Fremdwährung ohne Euro-Betrag"


def test_145_ac5_teile_anteilig_in_ganzen_cent_summe_gleich_euro_betrag(tmp_path):
    """AC-5: Teile 15.00 und 5.00 USD, Euro-Betrag 18,55 €: anteilig in ganzen Cent, Rest auf den letzten Teil."""
    gebucht, _ = _gebuchte_euro(tmp_path, [
        _v(1, schluessel="mehrere", saetze=["0", "19"], teile=[["511", 1500], ["401", 500]], betrag=2000),
        _v(2, schluessel="mehrere", saetze=["0", "7", "19"], teile=[["511", 1000], ["402", 1000], ["401", 1000]],
           betrag=3000)], {_sha(1): 1855, _sha(2): 1000})
    assert gebucht[_sha(1)]["teile"] == [{"schluessel": "511", "betrag": 1391}, {"schluessel": "401", "betrag": 464}]
    assert gebucht[_sha(1)]["betrag"] == 1855
    assert [t["betrag"] for t in gebucht[_sha(2)]["teile"]] == [333, 333, 334]


def test_145_ac6_ohne_euro_angabe_wie_vorher(tmp_path):
    """AC-6: ohne `euro` oder für Belege, die darin fehlen (EUR, ohne Währung): Betrag und Teile vom Beleg."""
    vorschlaege = [_v(1), _v(2, schluessel="mehrere", saetze=["7", "19"], teile=TEILE, betrag=34500)]
    for i, euro in enumerate((None, {}, {_sha(9): None})):
        gebucht, offen = _gebuchte_euro(tmp_path / f"fall{i}", vorschlaege, euro)
        assert not offen and gebucht[_sha(1)]["betrag"] == 11900
        assert gebucht[_sha(2)]["teile"] == [{"schluessel": "402", "betrag": 10700}, {"schluessel": "401", "betrag": 23800}]


# ---- #2: lese liefert Entscheidungen mit Werten und Zeitpunkt (AC-4, AC-5) ---------------------------------------

def test_2_lese_entscheidungen_mit_werten_und_zeitpunkt_und_regelzeiten(tmp_path):
    cfg = bestand(tmp_path, ("a1.pdf", "b.pdf"))
    kontieren(cfg)
    s = speicher(tmp_path)
    alpha, bravo = sha_von(tmp_path, "ERF-101"), sha_von(tmp_path, "ERF-201")
    spaeter = "2026-04-21T08:00:00+00:00"
    schema = zeilen(tmp_path, "SELECT name, sql FROM sqlite_master ORDER BY name")
    assert entscheide_wie_vorgeschlagen(s, tmp_path, alpha) is False  # „Stimmt so“: keine Regel
    assert s.entscheide(bravo, 70003, 6500, "511", spaeter) is True  # geändert: Regel
    texte, vorgaben, entscheidungen, regelzeiten = s.lese()
    assert entscheidungen == {alpha: (70001, 6300, "401", JETZT), bravo: (70003, 6500, "511", spaeter)}
    assert vorgaben == {70003: (6500, "511")} and regelzeiten == {70003: spaeter}
    assert set(texte) == {alpha, bravo}
    assert zeilen(tmp_path, "SELECT name, sql FROM sqlite_master ORDER BY name") == schema  # Schema unverändert


def test_2_f2_lese_entscheidungen_nach_zeitpunkt_und_einfuegung(tmp_path):
    cfg = bestand(tmp_path, ("a1.pdf", "a2.pdf", "b.pdf"))
    kontieren(cfg)
    s = speicher(tmp_path)
    a1, a2, bravo = sha_von(tmp_path, "ERF-101"), sha_von(tmp_path, "ERF-102"), sha_von(tmp_path, "ERF-201")
    for sha, zeit in ((a1, "2026-04-21T08:00:00+00:00"), (bravo, JETZT), (a2, JETZT)):
        konto, gegenkonto, schluessel = vorschlag(tmp_path, sha)[:3]
        s.entscheide(sha, konto, gegenkonto, schluessel, zeit)
    assert list(s.lese()[2]) == [bravo, a2, a1]  # nach Zeitpunkt, bei Gleichstand in Reihenfolge des Einfügens


# --- #3 Auslieferung 1: Steuer von Hand aufteilen, Speicher (AC-1 bis AC-4, AC-7, AC-8) ----------------------------------

ZEIT_3 = "2026-12-21T08:00:00+00:00"
GUTE_TEILE = [{"schluessel": "402", "betrag": 2140, "steuer": 140}, {"schluessel": "401", "betrag": 1785, "steuer": 285}]


def _mehrere_3(tmp_path, **kw):
    """Ein offener Beleg „mehrere“ (7 % und 19 %, 39,25 €); der Speicher dazu."""
    from conftest import buchungsdaten

    werte = dict(schluessel="mehrere", saetze=["7", "19"], betrag=3925, teile=[], stufe="unsicher")
    werte.update(kw)
    return buchungsdaten(tmp_path / "buchungen.sqlite", [_v(1, **werte)], (), NAMEN)


def _entscheidung_3(tmp_path):
    db = sqlite3.connect(tmp_path / "buchungen.sqlite")
    try:
        return db.execute("SELECT sha256, art, konto, gegenkonto, schluessel FROM entscheidung").fetchall(), \
            db.execute("SELECT COUNT(*) FROM regel").fetchone()[0]
    finally:
        db.close()


def _gebucht_3(s):
    gebucht, offen = s.gebuchte(date(2026, 10, 1), date(2026, 12, 31), {_sha(1): "rechnung"})
    return {z["sha256"]: z for z in gebucht}, {z["sha256"]: z for z in offen}


def test_3_ac1_entscheide_mit_teilen_speichert_und_gebuchte_liefert_sie(tmp_path):
    s = _mehrere_3(tmp_path)
    assert s.entscheide(_sha(1), 70001, 6805, None, ZEIT_3, teile=GUTE_TEILE) is False
    gebucht, offen = _gebucht_3(s)
    assert not offen and set(gebucht) == {_sha(1)}
    assert gebucht[_sha(1)]["teile"] == GUTE_TEILE
    assert gebucht[_sha(1)]["betrag"] == 3925
    assert _entscheidung_3(tmp_path) == ([(_sha(1), "bestaetigt", 70001, 6805, None)], 0)


def test_3_ac1_teile_stehen_in_der_spalte_als_json_listen(tmp_path):
    s = _mehrere_3(tmp_path)
    s.entscheide(_sha(1), 70001, 6805, None, ZEIT_3, teile=GUTE_TEILE)
    db = sqlite3.connect(tmp_path / "buchungen.sqlite")
    try:
        assert json.loads(db.execute("SELECT teile FROM entscheidung").fetchone()[0]) == \
            [["402", 2140, 140], ["401", 1785, 285]]
    finally:
        db.close()


def test_3_ac1_geaenderte_werte_mit_teilen_legen_regel_an(tmp_path):
    s = _mehrere_3(tmp_path)
    assert s.entscheide(_sha(1), 70001, 6815, None, ZEIT_3, teile=GUTE_TEILE) is True
    assert _entscheidung_3(tmp_path) == ([(_sha(1), "geaendert", 70001, 6815, None)], 1)
    assert _gebucht_3(s)[0][_sha(1)]["gegenkonto"] == 6815


def test_3_ac1_teil_ohne_steuer_leerer_schluessel_nur_mit_steuer_null(tmp_path):
    """Ein Teil ohne Steuer (leerer Schlüssel, 0 %) ist erlaubt, wenn seine Steuer 0 ist."""
    s = _mehrere_3(tmp_path, saetze=["0", "19"])
    teile = [{"schluessel": "", "betrag": 2140, "steuer": 0}, {"schluessel": "401", "betrag": 1785, "steuer": 285}]
    s.entscheide(_sha(1), 70001, 6805, None, ZEIT_3, teile=teile)
    assert _gebucht_3(s)[0][_sha(1)]["teile"] == teile


def _ungueltig(**ersatz):
    """GUTE_TEILE, beim ersten Teil Felder ersetzt."""
    return [{**GUTE_TEILE[0], **ersatz}, GUTE_TEILE[1]]


UNGUELTIGE_TEILE = {
    "summe_zu_klein": [GUTE_TEILE[0], {**GUTE_TEILE[1], "betrag": 1784}],
    "summe_zu_gross": [GUTE_TEILE[0], {**GUTE_TEILE[1], "betrag": 1786}],
    "nur_ein_teil_zu_wenig": [GUTE_TEILE[0]],
    "doppelter_schluessel": [GUTE_TEILE[0], {**GUTE_TEILE[0], "betrag": 1785}],
    "unbekannter_schluessel": _ungueltig(schluessel="999"),
    "betrag_null": [{**GUTE_TEILE[0], "betrag": 0}, {**GUTE_TEILE[1], "betrag": 3925}],
    "betrag_negativ": [{**GUTE_TEILE[0], "betrag": -100}, {**GUTE_TEILE[1], "betrag": 4025}],
    "betrag_nicht_ganzzahlig": [{**GUTE_TEILE[0], "betrag": 2140.5}, {**GUTE_TEILE[1], "betrag": 1784.5}],
    "leere_liste": [],
    "steuer_11_cent_zu_hoch": _ungueltig(steuer=151),
    "steuer_11_cent_zu_niedrig": [GUTE_TEILE[0], {**GUTE_TEILE[1], "steuer": 274}],
    "steuer_negativ": _ungueltig(steuer=-1),
    "steuer_nicht_ganzzahlig": _ungueltig(steuer=140.0),
    "steuer_bei_leerem_schluessel": [{"schluessel": "", "betrag": 2140, "steuer": 1}, GUTE_TEILE[1]],
}


@pytest.mark.parametrize("teile", UNGUELTIGE_TEILE.values(), ids=UNGUELTIGE_TEILE.keys())
def test_3_ac2_ungueltige_teile_werfen_valueerror_und_speichern_nichts(tmp_path, teile):
    s = _mehrere_3(tmp_path)
    with pytest.raises(ValueError):
        s.entscheide(_sha(1), 70001, 6805, None, ZEIT_3, teile=teile)
    assert _entscheidung_3(tmp_path) == ([], 0)
    assert _sha(1) in _gebucht_3(s)[1]  # bleibt offen „mehrere Steuersätze“


def test_3_ac2_ungueltige_teile_auch_wenn_lieferant_unbekannt_nichts_gespeichert(tmp_path):
    s = _mehrere_3(tmp_path)
    with pytest.raises(ValueError):
        s.entscheide(_sha(1), 99999, 6805, None, ZEIT_3, teile=GUTE_TEILE)
    assert _entscheidung_3(tmp_path) == ([], 0)


def test_3_ac3_ein_cent_abstand_wird_angenommen_und_unveraendert_gespeichert(tmp_path):
    s = _mehrere_3(tmp_path)
    teile = _ungueltig(steuer=141)  # berechnet 1,40 €
    s.entscheide(_sha(1), 70001, 6805, None, ZEIT_3, teile=teile)
    assert _gebucht_3(s)[0][_sha(1)]["teile"][0]["steuer"] == 141


@pytest.mark.parametrize("steuer", [130, 150])
def test_3_ac3_zehn_cent_abstand_ist_noch_erlaubt(tmp_path, steuer):
    s = _mehrere_3(tmp_path)
    s.entscheide(_sha(1), 70001, 6805, None, ZEIT_3, teile=_ungueltig(steuer=steuer))
    assert _gebucht_3(s)[0][_sha(1)]["teile"][0]["steuer"] == steuer


@pytest.mark.parametrize("steuer", [129, 151])
def test_3_ac3_elf_cent_abstand_wird_abgelehnt(tmp_path, steuer):
    s = _mehrere_3(tmp_path)
    with pytest.raises(ValueError):
        s.entscheide(_sha(1), 70001, 6805, None, ZEIT_3, teile=_ungueltig(steuer=steuer))
    assert _entscheidung_3(tmp_path) == ([], 0)


def test_3_ac4_beleg_mit_einem_steuersatz_lehnt_teile_ab(tmp_path):
    s = _mehrere_3(tmp_path, schluessel="401", saetze=["19"])
    with pytest.raises(ValueError):
        s.entscheide(_sha(1), 70001, 6805, "401", ZEIT_3, teile=GUTE_TEILE)
    assert _entscheidung_3(tmp_path) == ([], 0)


def test_3_ac4_beleg_ohne_bekannten_betrag_lehnt_teile_ab(tmp_path):
    s = _mehrere_3(tmp_path, betrag=None)
    with pytest.raises(ValueError):
        s.entscheide(_sha(1), 70001, 6805, None, ZEIT_3, teile=GUTE_TEILE)
    assert _entscheidung_3(tmp_path) == ([], 0)


def test_3_ac4_mehrere_ohne_teile_wie_bisher(tmp_path):
    s = _mehrere_3(tmp_path)
    assert s.entscheide(_sha(1), 70001, 6805, None, ZEIT_3) is False
    gebucht, offen = _gebucht_3(s)
    assert not gebucht and offen[_sha(1)]["grund"] == "mehrere Steuersätze"
    db = sqlite3.connect(tmp_path / "buchungen.sqlite")
    try:
        assert db.execute("SELECT teile FROM entscheidung").fetchone() == ("[]",)
    finally:
        db.close()


def test_3_ac4_einzelsatz_ohne_teile_unveraendert(tmp_path):
    from conftest import buchungsdaten

    s = buchungsdaten(tmp_path / "buchungen.sqlite", [_v(1, stufe="unsicher")], (), NAMEN)
    s.entscheide(_sha(1), 70001, 6805, "401", ZEIT_3)
    gebucht, _ = _gebucht_3(s)
    assert "teile" not in gebucht[_sha(1)] and gebucht[_sha(1)]["schluessel"] == "401"


ENTSCHEIDUNG_ALT = ("CREATE TABLE entscheidung (sha256 TEXT PRIMARY KEY, art TEXT NOT NULL, konto INTEGER NOT NULL, "
                    "gegenkonto INTEGER NOT NULL, schluessel TEXT, zeitpunkt TEXT NOT NULL)")


def _alte_datenbank_3(pfad):
    """Stand ohne `entscheidung.teile`: ein „mehrere“-Beleg (39,25 €) mit alter Entscheidung, einer ohne."""
    from belege import buchungen

    db = sqlite3.connect(pfad)
    for tabelle in (buchungen.TABELLEN[0], ENTSCHEIDUNG_ALT, *buchungen.TABELLEN[2:]):
        db.execute(tabelle)
    db.executemany("INSERT INTO vorschlag VALUES (?, 70001, 6805, 'mehrere', '[\"7\", \"19\"]', 'unsicher', '', '[]', "
                   "3925, '2026-11-04', ?, 'beleg.pdf', 'pdf', '2026-12-20T05:17:00+00:00', 'alt', '[]')",
                   [(_sha(1), "ERF-1"), (_sha(2), "ERF-2")])
    db.execute("INSERT INTO entscheidung VALUES (?, 'bestaetigt', 70001, 6805, NULL, '2026-12-21T08:00:00+00:00')",
               (_sha(2),))
    db.executemany("INSERT INTO konto_name VALUES (?, ?, ?)", NAMEN)
    db.commit()
    db.close()


def _spalten_3(pfad):
    db = sqlite3.connect(pfad)
    try:
        return [z[1] for z in db.execute("PRAGMA table_info(entscheidung)")]
    finally:
        db.close()


def test_3_ac7_alte_datenbank_lesend_ohne_fehler_und_unveraendert(tmp_path):
    from belege import buchungen

    pfad = tmp_path / "buchungen.sqlite"
    _alte_datenbank_3(pfad)
    vorher = pfad.read_bytes()
    arten = {_sha(1): "rechnung", _sha(2): "rechnung"}
    gebucht, offen = buchungen.Speicher.lesend(pfad).gebuchte(date(2026, 10, 1), date(2026, 12, 31), arten)
    assert [g["sha256"] for g in gebucht] == [] and sorted(o["sha256"] for o in offen) == [_sha(1), _sha(2)]
    assert pfad.read_bytes() == vorher and "teile" not in _spalten_3(pfad)  # nur lesend: nichts nachgerüstet


def test_3_ac7_alte_datenbank_wird_beim_schreibenden_oeffnen_nachgeruestet(tmp_path):
    from belege import buchungen

    pfad = tmp_path / "buchungen.sqlite"
    _alte_datenbank_3(pfad)
    s = buchungen.Speicher(pfad)
    s.lese()
    assert "teile" in _spalten_3(pfad)
    # alte Entscheidung gilt als ohne Teile
    gebucht, offen = buchungen.Speicher.lesend(pfad).gebuchte(date(2026, 10, 1), date(2026, 12, 31),
                                                              {_sha(1): "rechnung", _sha(2): "rechnung"})
    assert [o["sha256"] for o in offen] == [_sha(1), _sha(2)] and gebucht == []


def test_3_ac7_entscheide_mit_und_ohne_teile_auf_alter_datenbank(tmp_path):
    from belege import buchungen

    pfad = tmp_path / "buchungen.sqlite"
    _alte_datenbank_3(pfad)
    s = buchungen.Speicher(pfad)
    s.entscheide(_sha(1), 70001, 6805, None, ZEIT_3, teile=GUTE_TEILE)
    assert "teile" in _spalten_3(pfad)
    gebucht, _ = buchungen.Speicher.lesend(pfad).gebuchte(date(2026, 10, 1), date(2026, 12, 31),
                                                          {_sha(1): "rechnung", _sha(2): "rechnung"})
    assert {g["sha256"]: g["teile"] for g in gebucht} == {_sha(1): GUTE_TEILE}


def test_3_ac7_zweites_nachruesten_bei_gleichzeitigem_start_ohne_fehler(tmp_path):
    from belege import buchungen

    pfad = tmp_path / "buchungen.sqlite"
    _alte_datenbank_3(pfad)
    buchungen.Speicher(pfad).lese()
    buchungen.Speicher(pfad).lese()  # Spalte schon da: kein „duplicate column“
    assert _spalten_3(pfad).count("teile") == 1


def test_3_ac8_offene_mehrere_hat_saetze_und_teile_des_vorschlags(tmp_path):
    from conftest import buchungsdaten

    vorschlaege = [_v(1, schluessel="mehrere", saetze=["7", "19"], betrag=3925, stufe="unsicher",
                      teile=[["402", 2140], ["401", 1785]]),
                   _v(2, stufe="unsicher", datum="2026-11-03")]
    s = buchungsdaten(tmp_path / "buchungen.sqlite", vorschlaege, (), NAMEN)
    offen = {e["sha256"]: e for e in s.offene()}
    assert offen[_sha(1)]["saetze"] == ["7", "19"]
    assert offen[_sha(1)]["teile"] == [{"schluessel": "402", "betrag": 2140}, {"schluessel": "401", "betrag": 1785}]
    assert "saetze" not in offen[_sha(2)] and "teile" not in offen[_sha(2)]


def test_3_ac8_offene_mehrere_ohne_vorschlag_teile_hat_leere_liste(tmp_path):
    s = _mehrere_3(tmp_path)
    [e] = s.offene()
    assert e["saetze"] == ["7", "19"] and e["teile"] == []


def test_3_f001_euro_umrechnung_entfernt_steuer_der_teile(tmp_path):
    """Bei Umrechnung in Euro passt die Steuer laut Beleg nicht mehr zu den Beträgen: sie entfällt."""
    s = _mehrere_3(tmp_path)
    teile = _ungueltig(steuer=141)
    s.entscheide(_sha(1), 70001, 6805, None, ZEIT_3, teile=teile)
    gebucht, offen = s.gebuchte(date(2026, 10, 1), date(2026, 12, 31), {_sha(1): "rechnung"}, {_sha(1): 3500},
                                {_sha(1): 3500})
    z = {g["sha256"]: g for g in gebucht}[_sha(1)]
    assert not offen and sum(t["betrag"] for t in z["teile"]) == 3500 and z["betrag"] == 3500
    assert all("steuer" not in t for t in z["teile"])


def test_3_f002_schluessel_kein_text_wirft_valueerror(tmp_path):
    s = _mehrere_3(tmp_path)
    for falsch in (["402"], {"a": 1}, 402, None):
        with pytest.raises(ValueError):
            s.entscheide(_sha(1), 70001, 6805, None, ZEIT_3, teile=_ungueltig(schluessel=falsch))
    assert _entscheidung_3(tmp_path) == ([], 0)


# --- #15 Auslieferung 1: Hinweistext beim Prüfen, Speicher (AC-5, AC-6) ---------------------------------------------
# Spec: docs/specs/fast/hinweistext-beim-pruefen.md. `entscheide(..., hinweis=None)` speichert den Hinweis in der neuen
# Spalte `entscheidung.hinweis`; `Speicher.deute(sha256, text)` liefert die Deutung von `belege.hinweis.deute`
# (Attribute konto, schluessel, quelle, mehrdeutig; siehe tests/test_hinweis.py).

ZEIT_15 = "2026-12-24T08:00:00+00:00"
ENTSCHEIDUNG_OHNE_HINWEIS = (
    "CREATE TABLE entscheidung (sha256 TEXT PRIMARY KEY, art TEXT NOT NULL, konto INTEGER NOT NULL, "
    "gegenkonto INTEGER NOT NULL, schluessel TEXT, zeitpunkt TEXT NOT NULL, teile TEXT NOT NULL DEFAULT '[]')")


def _offen_15(tmp_path, n: int = 1):
    """n offene, unsichere Vorschläge (70001, Gegenkonto 6805 „Telefon“, 401); der Speicher dazu."""
    from conftest import buchungsdaten

    return buchungsdaten(tmp_path / "buchungen.sqlite", [_v(i, stufe="unsicher") for i in range(1, n + 1)], (), NAMEN)


def _hinweise_15(tmp_path) -> list[tuple]:
    return zeilen(tmp_path, "SELECT sha256, hinweis FROM entscheidung ORDER BY rowid")


def test_15_ac5_hinweis_wird_getrimmt_gespeichert(tmp_path):
    s = _offen_15(tmp_path)
    assert s.entscheide(_sha(1), 70001, 6805, "401", ZEIT_15, hinweis=" Software ") is False
    assert _hinweise_15(tmp_path) == [(_sha(1), "Software")]
    assert zeilen(tmp_path, "SELECT sha256, art, konto, gegenkonto, schluessel FROM entscheidung") == [
        (_sha(1), "bestaetigt", 70001, 6805, "401")]


def test_15_ac5_genau_80_zeichen_nach_dem_trimmen_gehen(tmp_path):
    s = _offen_15(tmp_path)
    s.entscheide(_sha(1), 70001, 6805, "401", ZEIT_15, hinweis="  " + "a" * 80 + "  ")
    assert _hinweise_15(tmp_path) == [(_sha(1), "a" * 80)]


@pytest.mark.parametrize("hinweis", ["a" * 81, " " + "b" * 81 + " ", 42, 3.5, ["Software"]],
                         ids=["81_zeichen", "81_zeichen_getrimmt", "zahl", "kommazahl", "liste"])
@pytest.mark.parametrize("konto", [6805, 6815], ids=["wie_vorgeschlagen", "geaendert"])
def test_15_ac5_ungueltiger_hinweis_valueerror_nichts_gespeichert(tmp_path, hinweis, konto):
    s = _offen_15(tmp_path)
    with pytest.raises(ValueError):
        s.entscheide(_sha(1), 70001, konto, "401", ZEIT_15, hinweis=hinweis)
    assert anzahl(tmp_path, "entscheidung") == 0 and anzahl(tmp_path, "regel") == 0
    assert s.entscheide(_sha(1), 70001, konto, "401", ZEIT_15) is (konto != 6805)  # weiter offen


def test_15_ac5_ohne_oder_mit_leerem_hinweis_wie_bisher(tmp_path):
    s = _offen_15(tmp_path, 3)
    assert s.entscheide(_sha(1), 70001, 6805, "401", ZEIT_15) is False
    assert s.entscheide(_sha(2), 70001, 6805, "401", ZEIT_15, hinweis="") is False
    assert s.entscheide(_sha(3), 70001, 6815, "401", ZEIT_15, hinweis="   ") is True
    assert _hinweise_15(tmp_path) == [(_sha(1), None), (_sha(2), None), (_sha(3), None)]  # leer gilt als keiner
    assert zeilen(tmp_path, "SELECT sha256, art, konto, gegenkonto, schluessel, zeitpunkt FROM entscheidung "
                            "ORDER BY rowid") == [(_sha(1), "bestaetigt", 70001, 6805, "401", ZEIT_15),
                                                  (_sha(2), "bestaetigt", 70001, 6805, "401", ZEIT_15),
                                                  (_sha(3), "geaendert", 70001, 6815, "401", ZEIT_15)]
    assert zeilen(tmp_path, "SELECT konto, gegenkonto, schluessel, sha256 FROM regel") == [(70001, 6815, "401", _sha(3))]


def _datenbank_ohne_hinweis_15(pfad):
    """Stand vor #15: `entscheidung` mit `teile`, ohne `hinweis`; Beleg 1 offen, Beleg 2 entschieden."""
    from belege import buchungen

    db = sqlite3.connect(pfad)
    for tabelle in (buchungen.TABELLEN[0], ENTSCHEIDUNG_OHNE_HINWEIS, *buchungen.TABELLEN[2:]):
        db.execute(tabelle)
    db.executemany("INSERT INTO vorschlag VALUES (?, 70001, 6805, '401', '[\"19\"]', 'unsicher', '', '[]', "
                   "11900, '2026-11-04', ?, 'beleg.pdf', 'pdf', '2026-12-20T05:17:00+00:00', 'alt', '[]')",
                   [(_sha(1), "ERF-1"), (_sha(2), "ERF-2")])
    db.execute("INSERT INTO entscheidung VALUES (?, 'bestaetigt', 70001, 6805, '401', '2026-12-21T08:00:00+00:00', '[]')",
               (_sha(2),))
    db.executemany("INSERT INTO konto_name VALUES (?, ?, ?)", NAMEN)
    db.commit()
    db.close()


def test_15_ac5_alte_datenbank_lesend_unveraendert_schreibend_nachgeruestet(tmp_path):
    from belege import buchungen

    pfad = tmp_path / "buchungen.sqlite"
    _datenbank_ohne_hinweis_15(pfad)
    vorher = pfad.read_bytes()
    gebucht, _ = buchungen.Speicher.lesend(pfad).gebuchte(date(2026, 10, 1), date(2026, 12, 31),
                                                          {_sha(1): "rechnung", _sha(2): "rechnung"})
    assert [g["sha256"] for g in gebucht] == [_sha(2)]
    assert pfad.read_bytes() == vorher and "hinweis" not in _spalten_3(pfad)  # nur lesend: nichts nachgerüstet
    # danach schreibend geöffnet: nachgerüstet, Entscheiden mit Hinweis geht
    s = buchungen.Speicher(pfad)
    assert s.lese()[2] == {_sha(2): (70001, 6805, "401", "2026-12-21T08:00:00+00:00")}
    assert "hinweis" in _spalten_3(pfad)
    s.entscheide(_sha(1), 70001, 6815, "401", ZEIT_15, hinweis="Software")
    assert _hinweise_15(tmp_path) == [(_sha(2), None), (_sha(1), "Software")]  # alte Entscheidung ohne Hinweis
    assert _spalten_3(pfad).count("hinweis") == 1
    buchungen.Speicher(pfad).lese()  # zweites Öffnen: Spalte schon da, kein „duplicate column“
    assert _spalten_3(pfad).count("hinweis") == 1


def test_15_ac5_datenbank_ohne_teile_und_ohne_hinweis_wird_ganz_nachgeruestet(tmp_path):
    from belege import buchungen

    pfad = tmp_path / "buchungen.sqlite"
    _alte_datenbank_3(pfad)
    buchungen.Speicher(pfad).entscheide(_sha(1), 70001, 6805, None, ZEIT_3, teile=GUTE_TEILE, hinweis="Feinkost")
    assert {"teile", "hinweis"} <= set(_spalten_3(pfad))
    assert _hinweise_15(tmp_path) == [(_sha(2), None), (_sha(1), "Feinkost")]


def test_15_speicher_deute_liest_konten_fruehere_hinweise_und_schluessel(tmp_path):
    """Festlegung `Speicher.deute(sha256, text)`: Gegenkonten, frühere Hinweise und Schlüssel aus dem Speicher."""
    s = _offen_15(tmp_path, 3)
    s.entscheide(_sha(1), 70001, 6815, "402", ZEIT_15, hinweis="Webspace")
    vorher = [zeilen(tmp_path, f"SELECT * FROM {t} ORDER BY rowid") for t in ("vorschlag", "entscheidung", "regel")]
    d = s.deute(_sha(2), "webspace!")
    assert (d.konto, d.schluessel, d.quelle, d.mehrdeutig) == (6815, "402", "frueher", False)
    d = s.deute(_sha(2), "Telefon")
    assert (d.konto, d.schluessel, d.quelle, d.mehrdeutig) == (6805, None, "kontoname", False)  # 6805 nie entschieden
    d = s.deute(_sha(2), "Zahnpasta")
    assert (d.konto, d.schluessel, d.quelle, d.mehrdeutig) == (None, None, None, False)
    d = s.deute(_sha(2), "Beispielfirma")  # Lieferantennamen sind keine Gegenkonten
    assert d.konto is None
    assert [zeilen(tmp_path, f"SELECT * FROM {t} ORDER BY rowid") for t in ("vorschlag", "entscheidung", "regel")] == vorher


def test_15_speicher_deute_unbekannter_beleg_keyerror(tmp_path):
    s = _offen_15(tmp_path)
    with pytest.raises(KeyError):
        s.deute("0" * 64, "Telefon")


def test_15_ac6_hinweis_wirkt_ueber_die_entscheidung_fuer_denselben_aussteller(tmp_path):
    """Hinweis „Software“ auf dem ersten Alpha-Beleg: der zweite kommt beim nächsten Lauf mit dem gewählten Konto,
    ohne eigenen Hinweis, als sicher (früher Nr. 2, `bekannte_aussteller`)."""
    cfg = bestand(tmp_path, ("a1.pdf", "a2.pdf"))
    assert main(cfg + ["zuordnen"]) == 0  # Angaben (Aussteller) als Zwischenstand in bewegungen.sqlite
    kontieren(cfg)
    s = speicher(tmp_path)
    erster, zweiter = sha_von(tmp_path, "ERF-101"), sha_von(tmp_path, "ERF-102")
    assert vorschlag(tmp_path, zweiter)[3] != "sicher"
    d = s.deute(erster, "Software")
    assert (d.konto, d.quelle) == (6300, "kontoname")
    s.entscheide(erster, 70001, d.konto, "401", JETZT, hinweis="Software")
    kontieren(cfg)
    assert vorschlag(tmp_path, zweiter)[:4] == (70001, 6300, "401", "sicher")
    sicher = {e["sha256"]: e for e in s.offene("sicher")}
    assert sicher[zweiter]["konto"] == {"nummer": 6300, "name": "Software"}
    assert _hinweise_15(tmp_path) == [(erster, "Software")]  # kein neuer Hinweis für den zweiten Beleg


# --- #8 Auslieferung 1: Beleg auf mehrere Gegenkonten aufteilen, Speicher (AC-1 bis AC-3, AC-6, AC-7) -------------------
# Spec docs/specs/fast/beleg-gegenkonten-aufteilen.md; alle Daten erfunden.

ZEIT_8 = "2026-12-24T08:00:00+00:00"
KONTO_TEILE_8 = [{"gegenkonto": 6815, "betrag": 8000}, {"gegenkonto": 6805, "betrag": 3900}]  # 80,00 € + 39,00 €


def _einzelsatz_8(tmp_path, **kw):
    """Ein offener Beleg mit einem Steuersatz (19 %, 119,00 €, Vorschlag 70001/6805/401); der Speicher dazu."""
    from conftest import buchungsdaten

    werte = dict(stufe="unsicher")
    werte.update(kw)
    return buchungsdaten(tmp_path / "buchungen.sqlite", [_v(1, **werte)], (), NAMEN)


def _gespeicherte_teile_8(tmp_path):
    db = sqlite3.connect(tmp_path / "buchungen.sqlite")
    try:
        return [json.loads(t) for (t,) in db.execute("SELECT teile FROM entscheidung")]
    finally:
        db.close()


def test_8_ac1_gegenkonto_teile_gespeichert_und_gebuchte_liefert_sie(tmp_path):
    """AC-1: zwei gültige Gegenkonto-Teile werden mit der Entscheidung gespeichert; gebuchte liefert sie samt Gegenkonto
    und dem Schlüssel des Belegs."""
    s = _einzelsatz_8(tmp_path)
    assert s.entscheide(_sha(1), 70001, 6805, "401", ZEIT_8, teile=KONTO_TEILE_8) is False
    assert _entscheidung_3(tmp_path) == ([(_sha(1), "bestaetigt", 70001, 6805, "401")], 0)
    assert _gespeicherte_teile_8(tmp_path) == [[["401", 8000, None, 6815], ["401", 3900, None, 6805]]]
    gebucht, offen = _gebucht_3(s)
    assert not offen and set(gebucht) == {_sha(1)}
    z = gebucht[_sha(1)]
    assert z["teile"] == [{"schluessel": "401", "betrag": 8000, "steuer": None, "gegenkonto": 6815},
                          {"schluessel": "401", "betrag": 3900, "steuer": None, "gegenkonto": 6805}]
    assert z["schluessel"] == "401" and z["betrag"] == 11900 and z["personenkonto"] == 70001


def test_8_ac1_schluessel_der_teile_ist_der_entschiedene(tmp_path):
    """Der Steuerschlüssel aller Teile ist der des Belegs laut Entscheidung (hier 402 statt vorgeschlagen 401)."""
    s = _einzelsatz_8(tmp_path)
    assert s.entscheide(_sha(1), 70001, 6805, "402", ZEIT_8, teile=KONTO_TEILE_8) is True
    z = _gebucht_3(s)[0][_sha(1)]
    assert z["schluessel"] == "402" and [t["schluessel"] for t in z["teile"]] == ["402", "402"]
    assert [t["gegenkonto"] for t in z["teile"]] == [6815, 6805]


UNGUELTIGE_KONTO_TEILE_8 = {
    "summe_zu_klein": [KONTO_TEILE_8[0], {**KONTO_TEILE_8[1], "betrag": 3899}],
    "summe_zu_gross": [KONTO_TEILE_8[0], {**KONTO_TEILE_8[1], "betrag": 3901}],
    "doppeltes_gegenkonto": [KONTO_TEILE_8[0], {**KONTO_TEILE_8[1], "gegenkonto": 6815}],
    "unbekanntes_gegenkonto": [KONTO_TEILE_8[0], {**KONTO_TEILE_8[1], "gegenkonto": 6999}],
    "gegenkonto_ist_lieferant": [KONTO_TEILE_8[0], {**KONTO_TEILE_8[1], "gegenkonto": 70002}],
    "gegenkonto_als_text": [KONTO_TEILE_8[0], {**KONTO_TEILE_8[1], "gegenkonto": "6805"}],
    "betrag_null": [{**KONTO_TEILE_8[0], "betrag": 0}, {**KONTO_TEILE_8[1], "betrag": 11900}],
    "betrag_negativ": [{**KONTO_TEILE_8[0], "betrag": -100}, {**KONTO_TEILE_8[1], "betrag": 12000}],
    "betrag_nicht_ganzzahlig": [{**KONTO_TEILE_8[0], "betrag": 8000.5}, {**KONTO_TEILE_8[1], "betrag": 3899.5}],
    "nur_ein_teil": [{"gegenkonto": 6815, "betrag": 11900}],
    "leere_liste": [],
    "gemischt_mit_steuer_teil": [KONTO_TEILE_8[0], {"schluessel": "401", "betrag": 3900, "steuer": 623}],
    "teil_mit_steuer": [{**KONTO_TEILE_8[0], "steuer": 0}, KONTO_TEILE_8[1]],
    "teil_mit_schluessel": [{**KONTO_TEILE_8[0], "schluessel": "401"}, KONTO_TEILE_8[1]],
}


@pytest.mark.parametrize("teile", UNGUELTIGE_KONTO_TEILE_8.values(), ids=UNGUELTIGE_KONTO_TEILE_8.keys())
def test_8_ac2_ungueltige_gegenkonto_teile_valueerror_nichts_gespeichert(tmp_path, teile):
    """AC-2: ungültige Gegenkonto-Teile: ValueError, keine Entscheidung; danach gelingt dasselbe mit gültigen Teilen
    (die Ablehnung kommt vom Fehler in den Teilen, nicht davon, dass der Beleg nur einen Steuersatz hat)."""
    s = _einzelsatz_8(tmp_path)
    with pytest.raises(ValueError):
        s.entscheide(_sha(1), 70001, 6805, "401", ZEIT_8, teile=teile)
    assert _entscheidung_3(tmp_path) == ([], 0)
    assert _sha(1) in _gebucht_3(s)[1]  # unsicher, ohne Entscheidung: bleibt offen
    s.entscheide(_sha(1), 70001, 6805, "401", ZEIT_8, teile=KONTO_TEILE_8)
    assert _gespeicherte_teile_8(tmp_path) == [[["401", 8000, None, 6815], ["401", 3900, None, 6805]]]


def test_8_ac3_gegenkonto_teile_bei_mehrere_abgelehnt(tmp_path):
    """AC-3: Beleg „mehrere Steuersätze“ (39,25 €) mit Gegenkonto-Teilen: ValueError, nichts gespeichert."""
    s = _mehrere_3(tmp_path)
    with pytest.raises(ValueError):
        s.entscheide(_sha(1), 70001, 6805, None, ZEIT_8,
                     teile=[{"gegenkonto": 6815, "betrag": 2140}, {"gegenkonto": 6805, "betrag": 1785}])
    assert _entscheidung_3(tmp_path) == ([], 0)


def test_8_ac3_gegenkonto_teile_ohne_bekannten_betrag_abgelehnt(tmp_path):
    """AC-3: Beleg mit einem Steuersatz, aber ohne bekannten Betrag: ValueError, nichts gespeichert."""
    s = _einzelsatz_8(tmp_path, betrag=None)
    with pytest.raises(ValueError):
        s.entscheide(_sha(1), 70001, 6805, "401", ZEIT_8, teile=KONTO_TEILE_8)
    assert _entscheidung_3(tmp_path) == ([], 0)


def test_8_ac3_steuer_teile_aus_3_unveraendert(tmp_path):
    """AC-3: Steuer-Teile aus #3 wirken wie bisher (gespeichert mit drei Werten, gebuchte ohne Gegenkonto)."""
    s = _mehrere_3(tmp_path)
    s.entscheide(_sha(1), 70001, 6805, None, ZEIT_8, teile=GUTE_TEILE)
    assert _gespeicherte_teile_8(tmp_path) == [[["402", 2140, 140], ["401", 1785, 285]]]
    assert _gebucht_3(s)[0][_sha(1)]["teile"] == GUTE_TEILE


def test_8_ac6_alte_entscheidungen_mit_drei_werten_lesbar(tmp_path):
    """AC-6: Entscheidungen im alten Format (drei Werte je Teil) liest gebuchte ohne Fehler, ohne Gegenkonto."""
    s = _mehrere_3(tmp_path)
    db = sqlite3.connect(tmp_path / "buchungen.sqlite")
    db.execute("INSERT INTO entscheidung (sha256, art, konto, gegenkonto, schluessel, zeitpunkt, teile) "
               "VALUES (?, 'bestaetigt', 70001, 6805, NULL, ?, ?)",
               (_sha(1), ZEIT_8, json.dumps([["402", 2140, 140], ["401", 1785, 285]])))
    db.commit()
    db.close()
    gebucht, offen = _gebucht_3(s)
    assert not offen and gebucht[_sha(1)]["teile"] == GUTE_TEILE
    assert all("gegenkonto" not in t for t in gebucht[_sha(1)]["teile"])


def test_8_ac6_alte_und_neue_entscheidungen_nebeneinander(tmp_path):
    """AC-6: in derselben Datenbank ein Beleg mit Steuer-Teilen (drei Werte) und einer mit Gegenkonto-Teilen (vier Werte):
    beide lesbar, nur die neuen Teile tragen ein Gegenkonto."""
    from conftest import buchungsdaten

    s = buchungsdaten(tmp_path / "buchungen.sqlite", [
        _v(1, schluessel="mehrere", saetze=["7", "19"], betrag=3925, stufe="unsicher"),
        _v(2, stufe="unsicher")], (), NAMEN)
    s.entscheide(_sha(1), 70001, 6805, None, ZEIT_8, teile=GUTE_TEILE)
    s.entscheide(_sha(2), 70001, 6805, "401", ZEIT_8, teile=KONTO_TEILE_8)
    gebucht, offen = s.gebuchte(date(2026, 10, 1), date(2026, 12, 31), {_sha(1): "rechnung", _sha(2): "rechnung"})
    gebucht = {z["sha256"]: z for z in gebucht}
    assert not offen
    assert gebucht[_sha(1)]["teile"] == GUTE_TEILE
    assert [t["gegenkonto"] for t in gebucht[_sha(2)]["teile"]] == [6815, 6805]


def test_8_ac7_fremdwaehrung_gegenkonto_bleibt_summe_ist_euro_betrag(tmp_path):
    """AC-7: USD 20.00 (Schlüssel 511), Teile 15.00 auf 6815 und 5.00 auf 6805, Euro-Betrag 18,55 €: anteilig in
    ganzen Cent, je Teil bleibt das Gegenkonto, Summe 18,55 €."""
    s = _einzelsatz_8(tmp_path, schluessel="511", betrag=2000)
    s.entscheide(_sha(1), 70001, 6805, "511", ZEIT_8,
                 teile=[{"gegenkonto": 6815, "betrag": 1500}, {"gegenkonto": 6805, "betrag": 500}])
    gebucht, offen = s.gebuchte(date(2026, 10, 1), date(2026, 12, 31), {_sha(1): "rechnung"}, {_sha(1): 1855},
                                {_sha(1): 1855})
    z = {g["sha256"]: g for g in gebucht}[_sha(1)]
    assert not offen and z["betrag"] == 1855
    assert [(t["schluessel"], t["betrag"], t["gegenkonto"]) for t in z["teile"]] == [("511", 1391, 6815),
                                                                                    ("511", 464, 6805)]
    assert sum(t["betrag"] for t in z["teile"]) == 1855


# ==== #140: Fremdwährung zum EZB-Kurs, Kursdifferenz (Spec docs/specs/fast/kursdifferenz-fremdwaehrung.md) ===========
# Alle Daten erfunden: Beleg USD 20,00 (Schlüssel 511), EZB-Betrag 18,52 € (Kurs 1,0800), Zahlung 18,55 €.

def test_140_ac3_gebucht_mit_ezb_betrag_und_kursdifferenz(tmp_path):
    """AC-3: Paketbetrag ist der EZB-Betrag 18,52 €, nicht die Zahlung; kursdifferenz = Zahlung − EZB-Betrag in Cent."""
    vorschlaege = [_v(1, schluessel="511", betrag=2000, stufe="wahrscheinlich")]
    gebucht, offen = _gebuchte_euro(tmp_path, vorschlaege, {_sha(1): 1852}, {_sha(1): 1855})
    assert not offen
    z = gebucht[_sha(1)]
    assert (z["betrag"], z["schluessel"], z["kursdifferenz"]) == (1852, "511", 3)


@pytest.mark.parametrize("zahlung, differenz", [(1852, 0), (1850, -2), (1900, 48)])
def test_140_ac3_kursdifferenz_mit_vorzeichen(tmp_path, zahlung, differenz):
    """AC-3: Zahlung genau 18,52 €: Differenz 0; niedriger: negativ; höher: positiv."""
    gebucht, _ = _gebuchte_euro(tmp_path, [_v(1, schluessel="511", betrag=2000)], {_sha(1): 1852}, {_sha(1): zahlung})
    assert (gebucht[_sha(1)]["betrag"], gebucht[_sha(1)]["kursdifferenz"]) == (1852, differenz)


def test_140_ac4_teile_anteilig_summe_genau_ezb_betrag(tmp_path):
    """AC-4: Teile 15.00 und 5.00 USD, EZB-Betrag 18,52 €: anteilig 13,89 € und 4,63 € (Rest auf den letzten Teil)."""
    gebucht, _ = _gebuchte_euro(tmp_path, [
        _v(1, schluessel="mehrere", saetze=["0", "19"], teile=[["511", 1500], ["401", 500]], betrag=2000),
        _v(2, schluessel="mehrere", saetze=["0", "7", "19"], teile=[["511", 1000], ["402", 1000], ["401", 1000]],
           betrag=3000)], {_sha(1): 1852, _sha(2): 2777}, {_sha(1): 1855, _sha(2): 2777})
    assert gebucht[_sha(1)]["teile"] == [{"schluessel": "511", "betrag": 1389}, {"schluessel": "401", "betrag": 463}]
    assert gebucht[_sha(1)]["betrag"] == 1852 and gebucht[_sha(1)]["kursdifferenz"] == 3
    assert [t["betrag"] for t in gebucht[_sha(2)]["teile"]] == [926, 926, 925]
    assert sum(t["betrag"] for t in gebucht[_sha(2)]["teile"]) == 2777


def test_140_ac5_ohne_kurs_offen_mit_eigenem_grund(tmp_path):
    """AC-5: Fremdwährungsbeleg mit Zahlung, aber ohne Kurs: offen mit „Fremdwährung ohne Kurs“."""
    gebucht, offen = _gebuchte_euro(tmp_path, [_v(1, schluessel="511", betrag=2000), _v(2)], {_sha(1): None},
                                    {_sha(1): 1855})
    assert list(gebucht) == [_sha(2)]
    assert offen[_sha(1)]["grund"] == "Fremdwährung ohne Kurs"


def test_140_ac5_ohne_zahlung_offen_ohne_euro_betrag(tmp_path):
    """AC-5: Fremdwährungsbeleg mit Kurs, aber ohne zugeordnete Zahlung: offen mit „Fremdwährung ohne Euro-Betrag“."""
    gebucht, offen = _gebuchte_euro(tmp_path, [_v(1, schluessel="511", betrag=2000)], {_sha(1): 1852}, {_sha(2): 11900})
    assert not gebucht
    assert offen[_sha(1)]["grund"] == "Fremdwährung ohne Euro-Betrag"


def test_140_ac8_eur_beleg_betrag_vom_beleg_ohne_kursdifferenz(tmp_path):
    """AC-8: EUR-Belege und Belege ohne Währung (nicht in `euro`): Betrag vom Beleg, keine Kursdifferenz, auch wenn
    ihnen eine Zahlung mit anderem Betrag zugeordnet ist."""
    vorschlaege = [_v(1), _v(2, schluessel="mehrere", saetze=["7", "19"], teile=TEILE, betrag=34500)]
    gebucht, offen = _gebuchte_euro(tmp_path, vorschlaege, {}, {_sha(1): 11000, _sha(2): 34000})
    assert not offen
    assert gebucht[_sha(1)]["betrag"] == 11900 and gebucht[_sha(1)].get("kursdifferenz", 0) == 0
    assert gebucht[_sha(2)]["teile"] == [{"schluessel": "402", "betrag": 10700}, {"schluessel": "401", "betrag": 23800}]
    assert gebucht[_sha(2)].get("kursdifferenz", 0) == 0


def test_372_lieferanten_alphabetisch_konten_nach_nummer(tmp_path):
    """#372: Lieferanten nach Namen (Groß-/Kleinschreibung egal, Umlaut wie Grundbuchstabe, Ziffern zuerst); Konten nach
    Nummer. Erfundene Namen, absichtlich in anderer Nummernfolge angelegt."""
    from conftest import buchungsdaten

    namen = [(70001, "zeta GmbH", "lieferant"), (70002, "Äpfel AG", "lieferant"), (70003, "1Beispiel", "lieferant"),
             (70004, "alpha", "lieferant"), (70005, "Bäcker Muster", "lieferant"), (70006, "Bach KG", "lieferant"),
             (6815, "Ablage", "gegenkonto"), (4400, "Zubehör", "gegenkonto")]
    s = buchungsdaten(tmp_path / "buchungen.sqlite", [], (), namen)
    a = s.auswahl()
    assert [x["name"] for x in a["lieferanten"]] == ["1Beispiel", "alpha", "Äpfel AG", "Bach KG", "Bäcker Muster",
                                                      "zeta GmbH"]
    assert [x["nummer"] for x in a["konten"]] == [4400, 6815]


# ==== #376 Neue Kreditoren im Paket (Spec docs/specs/datev/neue-kreditoren-im-paket.md), erfundene Daten ==============

def _angelegt(pfad, *lieferanten):
    """Erfundene in BuHa angelegte Lieferanten (#374) direkt in `lieferant_neu`."""
    db = sqlite3.connect(pfad)
    db.executemany("INSERT INTO lieferant_neu (nummer, name, zeitpunkt, sha256) VALUES (?, ?, '2027-01-02T08:00:00+00:00', "
                   "?)", [(n, name, f"{n:064d}") for n, name in lieferanten])
    db.commit()
    db.close()


def test_376_ac3_unbekannte_lieferanten_ohne_die_im_kontoblatt(tmp_path):
    """AC-3: Nummern, die im Kontoblatt als Lieferant stehen, gelten als bekannt; eine gleiche Nummer als Gegenkonto
    nicht. Nur lesend."""
    from conftest import buchungsdaten

    from belege import buchungen

    pfad = tmp_path / "buchungen.sqlite"
    buchungsdaten(pfad, [], (), [(70013, "Beispiel Software AG", "lieferant"), (70012, "Ablage", "gegenkonto")])
    _angelegt(pfad, (70013, "Beispiel Software AG"), (70012, "Muster Druck GmbH"))
    vorher = pfad.read_bytes()
    assert buchungen.Speicher.lesend(pfad).unbekannte_lieferanten() == {70012: "Muster Druck GmbH"}
    assert pfad.read_bytes() == vorher


def test_376_ac7_unbekannte_lieferanten_ohne_tabelle_leer(tmp_path):
    """AC-7: buchungen.sqlite aus altem Stand ohne `lieferant_neu`: leer, kein Fehler, nichts angelegt."""
    from conftest import buchungsdaten

    from belege import buchungen

    pfad = tmp_path / "buchungen.sqlite"
    buchungsdaten(pfad, [], (), [(70013, "Beispiel Software AG", "lieferant")])
    db = sqlite3.connect(pfad)
    db.execute("DROP TABLE lieferant_neu")
    db.commit()
    db.close()
    assert buchungen.Speicher.lesend(pfad).unbekannte_lieferanten() == {}
    db = sqlite3.connect(f"{pfad.resolve().as_uri()}?mode=ro", uri=True)
    assert not db.execute("SELECT 1 FROM sqlite_master WHERE name = 'lieferant_neu'").fetchone()
    db.close()
