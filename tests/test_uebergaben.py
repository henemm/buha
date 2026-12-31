"""Übergabe festhalten und Nachlieferung (#108): Speicher uebergaben.sqlite, Delta je Quartal, Befehl datev-uebergabe
ohne --ausgabe. AC-1 bis AC-7 und AC-11 bis AC-14 der Spec docs/specs/fast/quartal-nachlieferung.md. Alle Daten erfunden."""

import csv
import hashlib
import io
import json
import re
import sqlite3
import stat
from datetime import date, datetime

import pytest

from belege import buchungen, config, zuordnung
from belege.cli import main
from test_cli import _csv, _quartal_bestand

JETZT = datetime(2027, 1, 5, 10, 30)
SPAETER = datetime(2027, 1, 20, 9, 0)
STAPEL_Q4 = "EXTF_Buchungsstapel_20261001_20261231.csv"
STAPEL_Q3 = "EXTF_Buchungsstapel_20260701_20260930.csv"
NUR_ZAHLUNGEN = ["ANLEITUNG_Steuerberater.txt", "Pruefsummen.txt", "Zahlungen_ohne_Beleg.csv"]


def _bestand(tmp_path, faelle=None):
    """_quartal_bestand aus test_cli (drei gebuchte, ein unsicherer Beleg in 4/2026) und erfundene Zahlungen:
    zwei mit „Kein Beleg nötig“ im Quartal, eine davor, eine im Quartal noch offen (Z-OFFEN)."""
    from conftest import zahlung, zahlungen_anlegen

    cfg, shas = _quartal_bestand(tmp_path, faelle)
    pfad = tmp_path / "bewegungen.sqlite"
    zahlungen_anlegen(pfad, [
        zahlung("Z-VORQUARTAL", "2026-09-30", -1000, "Beispielbank AG", "Kontoführung September"),
        zahlung("Z-OKTOBER", "2026-10-15", -490, "Beispielbank AG", "Kontoführung Oktober"),
        zahlung("Z-DEZEMBER", "2026-12-30", -1500, "Beispiel Versicherung AG", "Beitrag 4/2026"),
        zahlung("Z-OFFEN", "2026-11-20", -2000, "Beispielverein e. V.", "Mitgliedsbeitrag"),
    ])
    s = zuordnung.Speicher(pfad)
    for fid, grund in (("Z-VORQUARTAL", "Bankgebühr"), ("Z-OKTOBER", "Bankgebühr"),
                       ("Z-DEZEMBER", "Versicherung ohne Rechnung")):
        assert s.kein_beleg(fid, grund, "2026-12-22T08:00:00+00:00")
    return cfg, shas, config.lade(tmp_path / "config.toml")


def _uebergib(k, quartal, jetzt, probe=None):
    from belege import uebergaben

    return uebergaben.uebergib(k, quartal, jetzt, probe=probe)


def _echt(cfg, quartal="2026-4"):
    """Echte Übergabe: der Befehl ohne --ausgabe."""
    return main(cfg + ["datev-uebergabe", "--quartal", quartal])


def _entscheide(tmp_path, sha, konto, gegenkonto, steuer="401"):
    buchungen.Speicher(tmp_path / "buchungen.sqlite").entscheide(sha, konto, gegenkonto, steuer,
                                                                 "2027-01-10T08:00:00+00:00")


def _abfrage(tmp_path, sql, *werte):
    """Nur lesend; ohne uebergaben.sqlite: leere Liste (es wird nichts angelegt)."""
    pfad = tmp_path / "uebergaben.sqlite"
    if not pfad.exists():
        return []
    db = sqlite3.connect(f"{pfad.resolve().as_uri()}?mode=ro", uri=True)
    try:
        return db.execute(sql, werte).fetchall()
    finally:
        db.close()


def _uebergaben(tmp_path):
    return _abfrage(tmp_path, "SELECT nr, quartal, lauf, art, ordner, pruefsumme, programm FROM uebergabe ORDER BY nr")


def _stapel(ordner, name=STAPEL_Q4):
    return _csv(ordner / name)[2:]


def _zahlungsliste(ordner):
    roh = (ordner / "Zahlungen_ohne_Beleg.csv").read_bytes().decode("utf-8-sig")
    return list(csv.reader(io.StringIO(roh, newline=""), delimiter=";"))[1:]


def _dateien(ordner):
    return sorted(p.relative_to(ordner).as_posix() for p in ordner.rglob("*") if p.is_file())


def _anleitung(ordner):
    """Anleitung mit zusammengefassten Leerzeichen und Zeilenumbrüchen (für Sätze über Zeilen hinweg)."""
    return " ".join((ordner / "ANLEITUNG_Steuerberater.txt").read_text(encoding="utf-8").split())


# ==== AC-1: erste echte Übergabe ====================================================================================

def test_108_ac1_erste_uebergabe_haelt_paket_und_inhalt_fest(tmp_path, capsys):
    cfg, shas, _ = _bestand(tmp_path)
    assert _echt(cfg) == 0
    out = capsys.readouterr().out
    ordner = tmp_path / "uebergaben" / "2026-Q4_1"
    assert ordner.is_dir()
    assert "Übergabe 2026-Q4 Nr. 1 (erstes Paket) festgehalten: 3 Buchungen, 3 Belege, 2 Zahlungen ohne Beleg" in out
    assert str(ordner) in out

    namen = _dateien(ordner)
    for name in (STAPEL_Q4, "Belege_Eingang_20261001_20261231.zip", "Belege_Ausgang_20261001_20261231.zip",
                 "Zahlungen_ohne_Beleg.csv", "ANLEITUNG_Steuerberater.txt", "Pruefsummen.txt"):
        assert name in namen
    assert sorted((z[0], z[1], z[6], z[7], z[8]) for z in _stapel(ordner)) == sorted([
        ("119,00", "S", "6805", "70001", "401"), ("23,80", "S", "6805", "70002", "401"),
        ("107,00", "S", "10011", "4400", "")])
    assert [(z[0], z[1], z[2], z[4]) for z in _zahlungsliste(ordner)] == [
        ("15.10.2026", "-4,90", "Beispielbank AG", "Bankgebühr"),
        ("30.12.2026", "-15,00", "Beispiel Versicherung AG", "Versicherung ohne Rechnung")]
    assert "Erstes Paket zum 4. Quartal 2026" in _anleitung(ordner)

    [(nr, quartal, lauf, art, gespeichert, pruefsumme, programm)] = _uebergaben(tmp_path)
    assert (quartal, lauf, art) == ("2026-Q4", 1, "erst")
    assert gespeichert.endswith("2026-Q4_1")
    assert pruefsumme == hashlib.sha256((ordner / "Pruefsummen.txt").read_bytes()).hexdigest()
    assert programm == zuordnung.PROGRAMM
    belege = _abfrage(tmp_path, "SELECT sha256, uebergabe, personenkonto, gegenkonto, schluessel, betrag, datum, "
                                "rechnungsnummer FROM uebergabe_beleg ORDER BY datum")
    assert belege == [(shas[0], nr, 70001, 6805, "401", 11900, "2026-10-01", "ERF-0"),
                      (shas[1], nr, 70002, 6805, "401", 2380, "2026-11-15", "ERF-1"),
                      (shas[2], nr, 10011, 4400, "", 10700, "2026-12-31", "ERF-2")]
    zahlungen = _abfrage(tmp_path, "SELECT finom_id, uebergabe, datum, betrag, gegenpartei, zweck, grund "
                                   "FROM uebergabe_zahlung ORDER BY datum")
    assert zahlungen == [
        ("Z-OKTOBER", nr, "2026-10-15", -490, "Beispielbank AG", "Kontoführung Oktober", "Bankgebühr"),
        ("Z-DEZEMBER", nr, "2026-12-30", -1500, "Beispiel Versicherung AG", "Beitrag 4/2026",
         "Versicherung ohne Rechnung")]


# ==== AC-2: nichts Neues ============================================================================================

def test_108_ac2_ohne_neues_keine_zweite_uebergabe(tmp_path, capsys):
    cfg, _, k = _bestand(tmp_path)
    assert _echt(cfg) == 0
    capsys.readouterr()
    vorher = (_uebergaben(tmp_path), _abfrage(tmp_path, "SELECT * FROM uebergabe_beleg ORDER BY sha256"),
              _abfrage(tmp_path, "SELECT * FROM uebergabe_zahlung ORDER BY finom_id"))

    assert _echt(cfg) == 1
    fehler = capsys.readouterr()
    meldung = (fehler.err + fehler.out).lower()
    assert "nichts gebucht" in meldung and "noch nicht übergeben" in meldung
    assert [p.name for p in (tmp_path / "uebergaben").iterdir()] == ["2026-Q4_1"]
    assert _uebergib(k, "2026-4", SPAETER) is None
    assert [p.name for p in (tmp_path / "uebergaben").iterdir()] == ["2026-Q4_1"]
    assert (_uebergaben(tmp_path), _abfrage(tmp_path, "SELECT * FROM uebergabe_beleg ORDER BY sha256"),
            _abfrage(tmp_path, "SELECT * FROM uebergabe_zahlung ORDER BY finom_id")) == vorher


# ==== AC-3: Nachlieferung mit neuem gebuchten Beleg =================================================================

def test_108_ac3_nachlieferung_nur_der_neue_beleg(tmp_path, capsys):
    cfg, shas, k = _bestand(tmp_path)
    erste = _uebergib(k, "2026-4", JETZT)
    assert (erste.lauf, erste.art) == (1, "erst")
    _entscheide(tmp_path, shas[3], 70001, 6815)  # der frühere unsichere Beleg ist jetzt geprüft
    capsys.readouterr()

    assert _echt(cfg) == 0
    assert "Übergabe 2026-Q4 Nr. 2 (Nachlieferung) festgehalten" in capsys.readouterr().out
    ordner = tmp_path / "uebergaben" / "2026-Q4_2"
    assert [(z[0], z[6], z[7], z[8]) for z in _stapel(ordner)] == [("42,00", "6815", "70001", "401")]
    assert len([n for n in _dateien(ordner) if n.startswith("ohne_Beleglink/Belege/")]) == 1
    assert "Zahlungen_ohne_Beleg.csv" not in _dateien(ordner), "keine neue Zahlung ohne Beleg"

    [_, (nr2, _, lauf, art, _, _, _)] = _uebergaben(tmp_path)
    assert (lauf, art) == (2, "nachlieferung")
    assert _abfrage(tmp_path, "SELECT sha256 FROM uebergabe_beleg WHERE uebergabe = ?", nr2) == [(shas[3],)]

    anleitung = _anleitung(ordner)
    assert "Nachlieferung Nr. 1 zum 4. Quartal 2026" in anleitung
    assert "zusätzlich importieren und nichts ersetzen" in anleitung
    frueher = [z for z in (ordner / "ANLEITUNG_Steuerberater.txt").read_text(encoding="utf-8").splitlines()
               if "05.01.2027" in z]
    assert frueher, "die erste Übergabe steht in der Liste früherer Übergaben"
    assert any(re.search(r"\b3\b[^\n]*Buchung", z) and re.search(r"\b2\b[^\n]*Zahlung", z) for z in frueher), frueher
    assert "Nach früherer Übergabe geändert" not in anleitung


# ==== AC-4: Nachlieferung nur mit einer Zahlung ohne Beleg ==========================================================

def test_108_ac4_nachlieferung_nur_zahlung_ohne_beleg(tmp_path):
    _, _, k = _bestand(tmp_path)
    _uebergib(k, "2026-4", JETZT)
    zuordnung.Speicher(tmp_path / "bewegungen.sqlite").kein_beleg("Z-OFFEN", "Mitgliedsbeitrag ohne Rechnung",
                                                                  "2027-01-12T08:00:00+00:00")
    erg = _uebergib(k, "2026-4", SPAETER)
    assert (erg.lauf, erg.art) == (2, "nachlieferung")
    ordner = tmp_path / "uebergaben" / "2026-Q4_2"
    assert erg.ordner == ordner
    assert _dateien(ordner) == NUR_ZAHLUNGEN
    assert [z[:5] for z in _zahlungsliste(ordner)] == [
        ["20.11.2026", "-20,00", "Beispielverein e. V.", "Mitgliedsbeitrag", "Mitgliedsbeitrag ohne Rechnung"]]
    anleitung = _anleitung(ordner)
    assert "Zahlungen_ohne_Beleg.csv" in anleitung and "Beispielverein e. V." in anleitung
    nr2 = _uebergaben(tmp_path)[1][0]
    assert _abfrage(tmp_path, "SELECT finom_id FROM uebergabe_zahlung WHERE uebergabe = ?", nr2) == [("Z-OFFEN",)]
    assert _abfrage(tmp_path, "SELECT count(*) FROM uebergabe_beleg") == [(3,)]


# ==== AC-5: Übergaben sind unveränderbar ============================================================================

@pytest.mark.parametrize("sql", [
    "UPDATE uebergabe SET ordner = 'anders'", "DELETE FROM uebergabe",
    "UPDATE uebergabe_beleg SET gegenkonto = 9999", "DELETE FROM uebergabe_beleg",
    "UPDATE uebergabe_zahlung SET grund = 'anders'", "DELETE FROM uebergabe_zahlung",
])
def test_108_ac5_aendern_und_loeschen_bricht_ab(tmp_path, sql):
    _, _, k = _bestand(tmp_path)
    _uebergib(k, "2026-4", JETZT)
    abfragen = ["SELECT * FROM uebergabe", "SELECT * FROM uebergabe_beleg ORDER BY sha256",
                "SELECT * FROM uebergabe_zahlung ORDER BY finom_id"]
    vorher = [_abfrage(tmp_path, q) for q in abfragen]
    assert all(vorher)
    db = sqlite3.connect(tmp_path / "uebergaben.sqlite")
    try:
        with pytest.raises(sqlite3.DatabaseError, match="Übergaben sind unveränderbar"):
            db.execute(sql)
        db.commit()
    finally:
        db.close()
    assert [_abfrage(tmp_path, q) for q in abfragen] == vorher


# ==== AC-6: vorhandener Ordner ohne Eintrag =========================================================================

def test_108_ac6_vorhandener_ordner_wird_nicht_ueberschrieben(tmp_path, capsys):
    cfg, _, _ = _bestand(tmp_path)
    ordner = tmp_path / "uebergaben" / "2026-Q4_1"
    ordner.mkdir(parents=True)
    (ordner / "Pruefsummen.txt").write_text("alt", encoding="utf-8")
    assert _echt(cfg) == 1
    assert [p.name for p in ordner.iterdir()] == ["Pruefsummen.txt"]
    assert (ordner / "Pruefsummen.txt").read_text(encoding="utf-8") == "alt"
    assert _uebergaben(tmp_path) == []


# ==== AC-7: Schreiben scheitert nach dem Paket ======================================================================

def test_108_ac7_fehler_beim_festhalten_entfernt_den_neuen_ordner(tmp_path, capsys):
    cfg, shas, k = _bestand(tmp_path)
    _uebergib(k, "2026-4", JETZT)
    erster = tmp_path / "uebergaben" / "2026-Q4_1"
    summen = (erster / "Pruefsummen.txt").read_bytes()
    db = sqlite3.connect(tmp_path / "uebergaben.sqlite")  # erzwungen: das Eintragen der Belege scheitert
    db.execute("CREATE TRIGGER test_erzwungen BEFORE INSERT ON uebergabe_beleg "
               "BEGIN SELECT RAISE(ABORT, 'Schreiben erzwungen gescheitert'); END")
    db.commit()
    db.close()
    _entscheide(tmp_path, shas[3], 70001, 6815)
    capsys.readouterr()

    assert _echt(cfg) == 1
    assert "erzwungen gescheitert" in capsys.readouterr().err
    assert not (tmp_path / "uebergaben" / "2026-Q4_2").exists()
    assert [p.name for p in (tmp_path / "uebergaben").iterdir()] == ["2026-Q4_1"]
    assert (erster / "Pruefsummen.txt").read_bytes() == summen
    assert [u[2] for u in _uebergaben(tmp_path)] == [1]
    assert _abfrage(tmp_path, "SELECT count(*) FROM uebergabe_beleg") == [(3,)]
    assert _abfrage(tmp_path, "SELECT count(*) FROM uebergabe_zahlung") == [(2,)]


def test_108_ac7_uebergib_meldet_den_fehler(tmp_path):
    _, shas, k = _bestand(tmp_path)
    _uebergib(k, "2026-4", JETZT)
    db = sqlite3.connect(tmp_path / "uebergaben.sqlite")
    db.execute("CREATE TRIGGER test_erzwungen BEFORE INSERT ON uebergabe_beleg "
               "BEGIN SELECT RAISE(ABORT, 'Schreiben erzwungen gescheitert'); END")
    db.commit()
    db.close()
    _entscheide(tmp_path, shas[3], 70001, 6815)
    with pytest.raises(sqlite3.Error, match="erzwungen gescheitert"):
        _uebergib(k, "2026-4", SPAETER)
    assert not (tmp_path / "uebergaben" / "2026-Q4_2").exists()
    assert len(_uebergaben(tmp_path)) == 1


# ==== AC-11: nach der Übergabe geänderte Buchung ====================================================================

def test_108_ac11_geaenderter_beleg_nur_in_der_anleitung(tmp_path):
    _, shas, k = _bestand(tmp_path)
    _uebergib(k, "2026-4", JETZT)
    _entscheide(tmp_path, shas[0], 70001, 6815)  # übergeben mit 6805, jetzt 6815
    _entscheide(tmp_path, shas[3], 70001, 6815)  # neu gebucht
    erg = _uebergib(k, "2026-4", SPAETER)
    assert erg.lauf == 2
    ordner = erg.ordner
    assert [(z[0], z[6], z[7]) for z in _stapel(ordner)] == [("42,00", "6815", "70001")], "geänderter nicht im Stapel"

    anleitung = _anleitung(ordner)
    assert "Nach früherer Übergabe geändert" in anleitung
    abschnitt = anleitung.split("Nach früherer Übergabe geändert", 1)[1]
    assert "ERF-0" in abschnitt and "01.10.2026" in abschnitt
    assert re.search(r"früher.*6805.*heute.*6815", abschnitt), abschnitt
    assert "Bitte prüfen und bei Bedarf von Hand korrigieren." in abschnitt
    assert _abfrage(tmp_path, "SELECT uebergabe, gegenkonto FROM uebergabe_beleg WHERE sha256 = ?", shas[0]) == [
        (_uebergaben(tmp_path)[0][0], 6805)], "Momentaufnahme bleibt"


# ==== AC-12: offene Belege, Bankabruf, Platzhalter ==================================================================

def test_108_ac12_anleitung_nennt_offene_bankabruf_und_platzhalter(tmp_path):
    faelle = [(70001, 6805, "401", 11900, "2026-10-01", "sicher"),
              (70002, 6805, "401", 2380, "2026-11-15", "wahrscheinlich"),
              (10011, 4400, "", 10700, "2026-12-31", "sicher"),
              (70001, 6815, "401", 4200, "2026-12-10", "unsicher"),
              (70002, 6815, "401", 5900, "2026-11-02", "unsicher")]
    _, _, k = _bestand(tmp_path, faelle)
    erg = _uebergib(k, "2026-4", JETZT)
    anleitung = _anleitung(erg.ordner)
    assert "Noch offen und nicht im Paket: 2 Belege" in anleitung
    assert re.search(r"Zahlungen[^.]*Bankabruf", anleitung)
    zeilen = (erg.ordner / "ANLEITUNG_Steuerberater.txt").read_text(encoding="utf-8").splitlines()
    for nummer in ("Beraternummer", "Mandantennummer"):
        assert any(nummer in z and "PLATZHALTER" in z for z in zeilen), nummer


# ==== AC-13: nur lesen, neu nur Speicher und Ordner =================================================================

def _stand(tmp_path):
    return {p.relative_to(tmp_path).as_posix(): (hashlib.sha256(p.read_bytes()).hexdigest(), stat.S_IMODE(p.stat().st_mode))
            for p in tmp_path.rglob("*") if p.is_file() and not p.name.endswith(("-wal", "-shm"))}


def test_108_ac13_archiv_und_datenbanken_bleiben_unveraendert(tmp_path):
    _, _, k = _bestand(tmp_path)
    vorher = _stand(tmp_path)
    erg = _uebergib(k, "2026-4", JETZT)
    nachher = _stand(tmp_path)
    assert {p: nachher.get(p) for p in vorher} == vorher, "Archiv, buchungen.sqlite, bewegungen.sqlite nur gelesen"
    neu = set(nachher) - set(vorher)
    assert neu - {"uebergaben.sqlite"} == {"uebergaben/2026-Q4_1/" + n for n in _dateien(erg.ordner)}
    assert "uebergaben.sqlite" in neu
    assert stat.S_IMODE((tmp_path / "uebergaben.sqlite").stat().st_mode) == 0o600
    assert stat.S_IMODE(erg.ordner.stat().st_mode) == 0o700
    assert _abfrage(tmp_path, "PRAGMA journal_mode") == [("wal",)]


# ==== AC-14: ein Beleg geht nur einmal ans Steuerbüro ===============================================================

def test_108_ac14_beleg_mit_neuem_datum_nicht_noch_einmal(tmp_path):
    faelle = [(70001, 6805, "401", 11900, "2026-11-04", "sicher"),
              (70002, 6805, "401", 2380, "2026-09-10", "sicher")]
    _, shas, k = _bestand(tmp_path, faelle)
    erste = _uebergib(k, "2026-4", JETZT)
    assert [z[0] for z in _stapel(erste.ordner)] == ["119,00"]
    db = sqlite3.connect(tmp_path / "buchungen.sqlite")  # der Beleg bekommt später ein Datum im 3. Quartal
    db.execute("UPDATE vorschlag SET datum = '2026-09-20' WHERE sha256 = ?", (shas[0],))
    db.commit()
    db.close()

    erg = _uebergib(k, "2026-3", SPAETER)
    assert erg.ordner == tmp_path / "uebergaben" / "2026-Q3_1"
    assert [(z[0], z[7]) for z in _stapel(erg.ordner, STAPEL_Q3)] == [("23,80", "70002")]
    nr_q4, nr_q3 = (u[0] for u in _uebergaben(tmp_path))
    assert _abfrage(tmp_path, "SELECT sha256 FROM uebergabe_beleg WHERE uebergabe = ?", nr_q3) == [(shas[1],)]
    assert _abfrage(tmp_path, "SELECT uebergabe FROM uebergabe_beleg WHERE sha256 = ?", shas[0]) == [(nr_q4,)]


# ==== Adversary F003: INSERT OR REPLACE ersetzt keine Übergabe ======================================================

@pytest.mark.parametrize("sql", [
    "INSERT OR REPLACE INTO uebergabe SELECT nr, quartal, lauf, art, zeitpunkt, 'anders', pruefsumme, programm "
    "FROM uebergabe",
    "INSERT OR REPLACE INTO uebergabe (quartal, lauf, art, zeitpunkt, ordner, pruefsumme, programm) "
    "SELECT quartal, lauf, art, zeitpunkt, 'anders', pruefsumme, programm FROM uebergabe",
    "INSERT OR REPLACE INTO uebergabe_beleg SELECT sha256, uebergabe, personenkonto, 9999, schluessel, betrag, datum, "
    "rechnungsnummer, teile, privat FROM uebergabe_beleg",
    "INSERT OR REPLACE INTO uebergabe_zahlung SELECT finom_id, uebergabe, datum, betrag, gegenpartei, zweck, 'anders' "
    "FROM uebergabe_zahlung",
], ids=["uebergabe-nr", "uebergabe-quartal-lauf", "uebergabe_beleg", "uebergabe_zahlung"])
def test_108_f003_ersetzen_bricht_ab(tmp_path, sql):
    _, _, k = _bestand(tmp_path)
    _uebergib(k, "2026-4", JETZT)
    abfragen = ["SELECT * FROM uebergabe", "SELECT * FROM uebergabe_beleg ORDER BY sha256",
                "SELECT * FROM uebergabe_zahlung ORDER BY finom_id"]
    vorher = [_abfrage(tmp_path, q) for q in abfragen]
    db = sqlite3.connect(tmp_path / "uebergaben.sqlite")
    try:
        with pytest.raises(sqlite3.DatabaseError, match="Übergaben sind unveränderbar"):
            db.execute(sql)
        db.commit()
    finally:
        db.close()
    assert [_abfrage(tmp_path, q) for q in abfragen] == vorher


# ==== Adversary F001: ein fremder Ordner am Ziel wird nie gelöscht ==================================================

@pytest.mark.parametrize("art", ["echt", "probe"])
def test_108_f001_fremder_ordner_nach_der_pruefung_bleibt_erhalten(tmp_path, monkeypatch, art):
    from belege import archiv as archiv_mod

    _, _, k = _bestand(tmp_path)
    ziel = tmp_path / "uebergaben" / "2026-Q4_1" if art == "echt" else tmp_path / "probe"
    echt = archiv_mod.oeffne

    def oeffne(konfig):  # jemand anders legt den Ordner nach der Existenzprüfung an
        ziel.mkdir(parents=True)
        (ziel / "fremd.txt").write_text("fremd", encoding="utf-8")
        return echt(konfig)

    monkeypatch.setattr(archiv_mod, "oeffne", oeffne)
    with pytest.raises(FileExistsError):
        _uebergib(k, "2026-4", JETZT, probe=ziel if art == "probe" else None)
    assert _dateien(ziel) == ["fremd.txt"]
    assert (ziel / "fremd.txt").read_text(encoding="utf-8") == "fremd"
    assert _uebergaben(tmp_path) == []


# ==== #109 Übersicht je Quartal (Spec docs/specs/fast/quartal-uebersicht.md), AC-1 bis AC-5 =============================
# Vereinbarte Signaturen (die Implementierung übernimmt sie):
#   uebergaben.quartale(ab: str | None, heute: date) -> tuple[list[str], str]
#       (Quartale "JJJJ-n" älteste zuerst, vorgewähltes Quartal); `ab` ist `[zuordnung] ab` (JJJJ-MM-TT) oder None.
#   uebergaben.uebersicht(k, quartal: str, bis_zahlungen: str) -> dict
#       {"kommt": {"buchungen", "geprueft", "zahlungen", "ausgaben", "einnahmen"},
#        "offen": {"pruefen", "zahlungen", "mehrere", "andere"}}, Beträge in Cent; `bis_zahlungen` (JJJJ-MM-TT) ist der
#       jüngste Tag offener Zahlungen (heute minus 7 Tage); offene Zahlungen zählen ab max(Quartalsanfang, k.zuordnung_ab).
BIS_23_12 = "2026-12-16"  # am 23.12.2026: heute minus 7 Tage
KOMMT_AC1 = {"buchungen": 3, "geprueft": 1, "zahlungen": 2, "ausgaben": 12050, "einnahmen": 100000}
OFFEN_AC1 = {"pruefen": 2, "zahlungen": 1, "mehrere": 1, "andere": 1}


def _uebersicht(k, quartal="2026-4", bis=BIS_23_12):
    from belege import uebergaben

    return uebergaben.uebersicht(k, quartal, bis)


def test_109_ac1_zahlen_kommt_und_offen(tmp_path):
    """AC-1: GIVEN drei gebuchte Belege (einer geprüft), zwei unsichere, ein Beleg mit mehreren Steuersätzen, eine
    Gutschrift, zwei Zahlungen mit Grund, eine 8 Tage alte offene Zahlung WHEN die Übersicht für 2026-4 kommt
    THEN kommt = 3/1/2/12050/100000 und offen = 2 prüfen, 1 Zahlung, 1 mehrere, 1 andere."""
    from conftest import uebersicht_bestand

    k, _ = uebersicht_bestand(tmp_path)
    assert _uebersicht(k) == {"kommt": KOMMT_AC1, "offen": OFFEN_AC1}


def test_4_gutschrift_mindert_die_ausgaben(tmp_path):
    """#4: Eine Lieferanten-Gutschrift (10,00 €) im Quartal ist gebucht und zieht von den Ausgaben ab."""
    from conftest import belegarten, uebersicht_bestand

    k, shas = uebersicht_bestand(tmp_path, zusatz=[(70001, 6805, "401", 1000, "2026-11-26", "sicher")])
    belegarten(tmp_path / "bewegungen.sqlite", {shas[-1]: "gutschrift"})
    kommt = _uebersicht(k)["kommt"]
    assert (kommt["buchungen"], kommt["ausgaben"]) == (4, KOMMT_AC1["ausgaben"] - 1000)


def test_109_ac2_nur_noch_nie_uebergebenes(tmp_path):
    """AC-2: GIVEN eine erste Übergabe mit zwei der drei Belege und einer der zwei Zahlungen WHEN die Übersicht kommt
    THEN zählt kommt nur noch 1 Buchung und 1 Zahlung, die Summen enthalten nur diese Buchung (den Debitor)."""
    from conftest import uebersicht_bestand
    from belege import uebergaben

    k, shas = uebersicht_bestand(tmp_path)
    db = uebergaben._verbinde(tmp_path / "uebergaben.sqlite")
    try:
        db.execute("INSERT INTO uebergabe (nr, quartal, lauf, art, zeitpunkt, ordner, pruefsumme, programm) VALUES "
                   "(1, '2026-Q4', 1, 'erst', '2026-12-22T09:00:00', 'uebergaben/2026-Q4_1', 'x', 'test')")
        for sha in shas[:2]:
            db.execute("INSERT INTO uebergabe_beleg (sha256, uebergabe) VALUES (?, 1)", (sha,))
        db.execute("INSERT INTO uebergabe_zahlung (finom_id, uebergabe) VALUES ('Z-OKTOBER', 1)")
    finally:
        db.close()
    assert _uebersicht(k)["kommt"] == {"buchungen": 1, "geprueft": 0, "zahlungen": 1, "ausgaben": 0, "einnahmen": 100000}
    assert _uebersicht(k)["offen"] == OFFEN_AC1


@pytest.mark.parametrize("ab,heute,erwartet", [
    ("2026-10-01", date(2027, 1, 5), (["2026-4", "2027-1"], "2026-4")),
    ("2026-10-01", date(2026, 12, 23), (["2026-4"], "2026-4")),
    (None, date(2026, 12, 23), (["2026-4"], "2026-4")),
    ("2026-10-01", date(2027, 4, 10), (["2026-4", "2027-1", "2027-2"], "2027-1")),  # Vorquartal vorgewählt
    (None, date(2027, 1, 5), (["2027-1"], "2027-1")),  # Vorquartal nicht in der Liste: das laufende
])
def test_109_ac3_quartale_und_vorauswahl(ab, heute, erwartet):
    """AC-3: GIVEN Startdatum 2026-10-01 oder keines WHEN die Quartale für heute gebildet werden THEN stehen sie vom
    Quartal des Startdatums bis zum laufenden, älteste zuerst; vorgewählt ist das Vorquartal, wenn es in der Liste steht."""
    from belege import uebergaben

    assert uebergaben.quartale(ab, heute) == erwartet


def test_109_ac4_junge_zahlung_zaehlt_nicht(tmp_path):
    """AC-4: GIVEN eine offene Zahlung im Quartal, die erst 3 Tage alt ist (20.12.) WHEN die Übersicht kommt
    THEN zählt sie nicht unter offen.zahlungen (nur die 8 Tage alte)."""
    from conftest import uebersicht_bestand, zahlung, zahlungen_anlegen

    k, _ = uebersicht_bestand(tmp_path)
    zahlungen_anlegen(tmp_path / "bewegungen.sqlite", [zahlung("Z-JUNG", "2026-12-20", -700, "Beispielbank AG", "Gebühr")])
    assert _uebersicht(k)["offen"]["zahlungen"] == 1
    assert _uebersicht(k, bis="2026-12-31")["offen"]["zahlungen"] == 2  # Gegenprobe: ohne die 7-Tage-Regel zählt sie


def test_109_ac4_zahlung_vor_dem_startdatum_zaehlt_nicht(tmp_path):
    """AC-4 (ADR-0011): eine offene Zahlung vor dem Startdatum zählt nicht, auch wenn sie im Quartal liegt."""
    from conftest import uebersicht_bestand, zahlung, zahlungen_anlegen

    k, _ = uebersicht_bestand(tmp_path, ab="2026-11-01")
    zahlungen_anlegen(tmp_path / "bewegungen.sqlite", [zahlung("Z-ALT", "2026-10-20", -700, "Beispielbank AG", "Gebühr")])
    assert _uebersicht(k)["offen"]["zahlungen"] == 1


def test_109_ac5_nur_lesen_und_keine_uebergaben_datei(tmp_path):
    """AC-5: GIVEN buchungen.sqlite, bewegungen.sqlite und Archiv vorhanden, uebergaben.sqlite fehlt WHEN die Übersicht
    kommt THEN sind alle vorhandenen Dateien Byte für Byte unverändert und uebergaben.sqlite gibt es danach nicht."""
    from conftest import uebersicht_bestand

    k, _ = uebersicht_bestand(tmp_path)
    vorher = _stand(tmp_path)
    assert not (tmp_path / "uebergaben.sqlite").exists()
    assert _uebersicht(k)["kommt"] == KOMMT_AC1
    assert {p: _stand(tmp_path).get(p) for p in vorher} == vorher
    assert set(_stand(tmp_path)) == set(vorher), "nichts angelegt"
    assert not (tmp_path / "uebergaben.sqlite").exists()


def test_109_ac5_ohne_buchungen_datenbank_null_und_nichts_angelegt(tmp_path):
    """AC-5: GIVEN buchungen.sqlite fehlt WHEN die Übersicht kommt THEN sind die Buchungszahlen 0 und die Datei entsteht nicht."""
    from conftest import uebersicht_bestand

    k, _ = uebersicht_bestand(tmp_path)
    for name in ("buchungen.sqlite", "buchungen.sqlite-wal", "buchungen.sqlite-shm"):
        (tmp_path / name).unlink(missing_ok=True)
    erg = _uebersicht(k)
    assert erg["kommt"]["buchungen"] == erg["kommt"]["geprueft"] == erg["kommt"]["ausgaben"] == erg["kommt"]["einnahmen"] == 0
    assert erg["offen"]["pruefen"] == erg["offen"]["mehrere"] == erg["offen"]["andere"] == 0
    assert not (tmp_path / "buchungen.sqlite").exists()
    assert not (tmp_path / "uebergaben.sqlite").exists()


# ==== #110 Knopf und Download: liste und paket_zip (Spec docs/specs/fast/quartal-download.md, AC-7, AC-8) ==============
# Erfundene Daten: drei gebuchte Belege und ein unsicherer in 2026-4 (_quartal_bestand), eine Zahlung ohne Beleg mit
# Grund; Berater- und Mandantennummer gesetzt, Startdatum 2026-10-01. Auch von test_dienst und test_oberflaeche genutzt.

from test_cli import UEBERGABE_CONFIG  # noqa: E402

PAKET_CONFIG = UEBERGABE_CONFIG + "beraternummer = 1234567\nmandantennummer = 12345\n"  # [datev] steht zuletzt
OHNE_MANDANT = UEBERGABE_CONFIG + "beraternummer = 1234567\n"
OHNE_BERATER = UEBERGABE_CONFIG + "mandantennummer = 12345\n"
OHNE_BANKKONTO = PAKET_CONFIG.replace("bankkonto = 1840\n", "")


def paket_bestand(ordner, datev=PAKET_CONFIG):
    """#110 AC-1: Datenordner mit Archiv, buchungen.sqlite und bewegungen.sqlite; `datev` ist der Anfang von config.toml
    bis einschließlich [datev]. -> (Konfiguration, [sha256 der vier Belege])"""
    from conftest import zahlung, zahlungen_anlegen

    _, shas = _quartal_bestand(ordner, config=datev + '[zuordnung]\nab = "2026-10-01"\n')
    zahlungen_anlegen(ordner / "bewegungen.sqlite", [
        zahlung("Z-OKTOBER", "2026-10-15", -490, "Beispielbank AG", "Kontoführung Oktober")])
    assert zuordnung.Speicher(ordner / "bewegungen.sqlite").kein_beleg("Z-OKTOBER", "Bankgebühr",
                                                                        "2026-12-22T08:00:00+00:00")
    return config.lade(ordner / "config.toml"), shas


def _summen(ordner):
    """[(Name, SHA-256)] aus Pruefsummen.txt in ihrer Reihenfolge."""
    zeilen = (ordner / "Pruefsummen.txt").read_text(encoding="utf-8").splitlines()
    return [(z.split("  ", 1)[1], z.split("  ", 1)[0]) for z in zeilen]


def test_110_liste_ohne_datei_leer_und_nichts_angelegt(tmp_path):
    from belege import uebergaben

    k, _ = paket_bestand(tmp_path)
    assert uebergaben.liste(k) == []
    assert not (tmp_path / "uebergaben.sqlite").exists()


def test_110_liste_alle_uebergaben_neueste_zuerst(tmp_path):
    from zoneinfo import ZoneInfo

    from belege import uebergaben

    k, shas = paket_bestand(tmp_path)
    berlin = ZoneInfo("Europe/Berlin")
    assert uebergaben.uebergib(k, "2026-4", datetime(2026, 12, 20, 10, 0, tzinfo=berlin))
    _entscheide(tmp_path, shas[3], 70001, 6815)
    assert uebergaben.uebergib(k, "2026-4", datetime(2027, 1, 3, 9, 15, tzinfo=berlin))
    assert uebergaben.liste(k) == [
        {"nr": 2, "quartal": "2026-4", "jahr": 2026, "quartal_nr": 4, "art": "nachlieferung",
         "zeitpunkt": "2027-01-03T09:15:00+01:00", "buchungen": 1, "zahlungen": 0},
        {"nr": 1, "quartal": "2026-4", "jahr": 2026, "quartal_nr": 4, "art": "erst",
         "zeitpunkt": "2026-12-20T10:00:00+01:00", "buchungen": 3, "zahlungen": 1}]


def test_110_ac7_paket_zip_gleich_und_unveraendert(tmp_path):
    """AC-7: ZIP mit dem Ordner als oberster Ebene, Dateien unverändert und ungepackt in der Reihenfolge der
    Prüfsummen, dann Pruefsummen.txt; zweimal Byte für Byte gleich."""
    import zipfile

    from belege import uebergaben

    k, _ = paket_bestand(tmp_path)
    assert uebergaben.uebergib(k, "2026-4", JETZT)
    ordner = tmp_path / "uebergaben" / "2026-Q4_1"
    name, daten = uebergaben.paket_zip(k, 1)
    assert name == "Uebergabe_2026-Q4_1.zip"
    assert uebergaben.paket_zip(k, 1) == (name, daten)
    summen = _summen(ordner)
    with zipfile.ZipFile(io.BytesIO(daten)) as zf:
        assert zf.namelist() == [f"2026-Q4_1/{n}" for n, _ in summen] + ["2026-Q4_1/Pruefsummen.txt"]
        assert {i.compress_type for i in zf.infolist()} == {zipfile.ZIP_STORED}
        assert {i.date_time for i in zf.infolist()} == {(2027, 1, 5, 10, 30, 0)}
        for n, sha in summen:
            assert hashlib.sha256(zf.read(f"2026-Q4_1/{n}")).hexdigest() == sha
        assert zf.read("2026-Q4_1/Pruefsummen.txt") == (ordner / "Pruefsummen.txt").read_bytes()
    assert sorted(f"2026-Q4_1/{n}" for n in _dateien(ordner)) == sorted(zipfile.ZipFile(io.BytesIO(daten)).namelist())


def test_110_ac7_paket_zip_unbekannte_nummer(tmp_path):
    from belege import uebergaben

    k, _ = paket_bestand(tmp_path)
    with pytest.raises(KeyError):
        uebergaben.paket_zip(k, 1)
    assert not (tmp_path / "uebergaben.sqlite").exists()
    assert uebergaben.uebergib(k, "2026-4", JETZT)
    with pytest.raises(KeyError):
        uebergaben.paket_zip(k, 99)


def _veraendere(ordner, art):
    """AC-8: eine Datei verändert, gelöscht oder hinzugefügt, Pruefsummen.txt geändert oder der Ordner fehlt."""
    name = next(n for n, _ in _summen(ordner) if n.startswith("Belege_Eingang"))
    if art == "veraendert":
        (ordner / name).write_bytes((ordner / name).read_bytes() + b"x")
    elif art == "geloescht":
        (ordner / name).unlink()
    elif art == "hinzugefuegt":
        (ordner / "ohne_Beleglink" / "extra.txt").write_text("erfunden", encoding="utf-8")
    elif art == "pruefsummen":
        (ordner / "Pruefsummen.txt").write_bytes((ordner / "Pruefsummen.txt").read_bytes() + b"\n")
    elif art == "pruefsummen_passend":  # Datei und Prüfsummen zusammen geändert: die gespeicherte Prüfsumme passt nicht
        (ordner / name).write_bytes(b"anders")
        text = (ordner / "Pruefsummen.txt").read_text(encoding="utf-8")
        alt = next(s for n, s in _summen(ordner) if n == name)
        (ordner / "Pruefsummen.txt").write_text(text.replace(alt, hashlib.sha256(b"anders").hexdigest()), encoding="utf-8")
    elif art == "ordner_weg":
        ordner.rename(ordner.with_name("anderswo"))


ABWEICHUNGEN = ["veraendert", "geloescht", "hinzugefuegt", "pruefsummen", "pruefsummen_passend", "ordner_weg"]


@pytest.mark.parametrize("art", ABWEICHUNGEN)
def test_110_ac8_abweichung_keine_zip(tmp_path, art):
    from belege import uebergaben

    k, _ = paket_bestand(tmp_path)
    assert uebergaben.uebergib(k, "2026-4", JETZT)
    _veraendere(tmp_path / "uebergaben" / "2026-Q4_1", art)
    with pytest.raises(uebergaben.Abweichung):
        uebergaben.paket_zip(k, 1)


def test_110_ac8_ordner_ausserhalb_von_uebergaben(tmp_path):
    """Der Ordner kommt allein aus uebergabe.ordner und muss unter daten/uebergaben/ liegen."""
    import shutil

    from belege import uebergaben

    k, _ = paket_bestand(tmp_path)
    assert uebergaben.uebergib(k, "2026-4", JETZT)
    shutil.copytree(tmp_path / "uebergaben" / "2026-Q4_1", tmp_path / "2026-Q4_1")
    db = sqlite3.connect(tmp_path / "uebergaben.sqlite")  # erzwungen: Sperre aufheben und den Ordner umlenken
    db.execute("DROP TRIGGER uebergabe_kein_update")
    db.execute("UPDATE uebergabe SET ordner = '2026-Q4_1'")
    db.commit()
    db.close()
    with pytest.raises(uebergaben.Abweichung):
        uebergaben.paket_zip(k, 1)


# ==== #123: Steuer-Teile eines übergebenen Belegs (Spec docs/specs/fast/uebergaben-steuer-teile.md) =================

TEILE_VORHER = [["401", 11900], ["402", 10700]]
TEILE_HEUTE = [["401", 12900], ["402", 9700]]
FAELLE_TEILE = [(70001, 6805, "mehrere", 22600, "2026-10-01", "sicher"),
                (70002, 6805, "401", 2380, "2026-11-15", "wahrscheinlich"),
                (10011, 4400, "", 10700, "2026-12-31", "sicher"),
                (70001, 6815, "401", 4200, "2026-12-10", "unsicher")]
# Schema von uebergabe_beleg vor #123 (ohne Spalte teile), Trigger wie heute
ALTE_TABELLEN = (
    "CREATE TABLE uebergabe (nr INTEGER PRIMARY KEY, quartal TEXT NOT NULL, lauf INTEGER NOT NULL, "
    "art TEXT NOT NULL CHECK (art IN ('erst', 'nachlieferung')), zeitpunkt TEXT NOT NULL, ordner TEXT NOT NULL, "
    "pruefsumme TEXT NOT NULL, programm TEXT NOT NULL, UNIQUE (quartal, lauf))",
    "CREATE TABLE uebergabe_beleg (sha256 TEXT PRIMARY KEY, uebergabe INTEGER NOT NULL REFERENCES "
    "uebergabe(nr), personenkonto INTEGER, gegenkonto INTEGER, schluessel TEXT, betrag INTEGER, datum TEXT, "
    "rechnungsnummer TEXT)",
    "CREATE TABLE uebergabe_zahlung (finom_id TEXT PRIMARY KEY, uebergabe INTEGER NOT NULL REFERENCES "
    "uebergabe(nr), datum TEXT, betrag INTEGER, gegenpartei TEXT, zweck TEXT, grund TEXT)",
) + tuple(f"CREATE TRIGGER {t}_kein_{w.lower()} BEFORE {w} ON {t} FOR EACH ROW "
          "BEGIN SELECT RAISE(ABORT, 'Übergaben sind unveränderbar'); END"
          for t in ("uebergabe", "uebergabe_beleg", "uebergabe_zahlung") for w in ("UPDATE", "DELETE")) + tuple(
    f"CREATE TRIGGER {t}_kein_ersetzen BEFORE INSERT ON {t} FOR EACH ROW WHEN EXISTS (SELECT 1 FROM {t} "
    f"WHERE {bedingung}) BEGIN SELECT RAISE(ABORT, 'Übergaben sind unveränderbar'); END" for t, bedingung in (
        ("uebergabe", "nr = NEW.nr OR (quartal = NEW.quartal AND lauf = NEW.lauf)"),
        ("uebergabe_beleg", "sha256 = NEW.sha256"), ("uebergabe_zahlung", "finom_id = NEW.finom_id")))


def _setze_teile(tmp_path, sha, teile):
    """Erfundene Steuer-Teile (Schlüssel, Bruttoteil in Cent) eines Vorschlags in buchungen.sqlite setzen."""
    db = sqlite3.connect(tmp_path / "buchungen.sqlite")
    db.execute("UPDATE vorschlag SET teile = ?, saetze = ? WHERE sha256 = ?", (json.dumps(teile), '["7", "19"]', sha))
    db.commit()
    db.close()


def _bestand_teile(tmp_path):
    """_bestand mit erstem Beleg „mehrere“ (226,00 €: BU 401 119,00 €, BU 402 107,00 €), Rest wie _bestand."""
    cfg, shas, k = _bestand(tmp_path, FAELLE_TEILE)
    _setze_teile(tmp_path, shas[0], TEILE_VORHER)
    return cfg, shas, k


def _alter_speicher(tmp_path, shas):
    """uebergaben.sqlite im Schema vor #123 mit einer festgehaltenen Übergabe: Beleg 0 wie heute gebucht, Beleg 1 damals
    mit Gegenkonto 6800 (heute 6805)."""
    db = sqlite3.connect(tmp_path / "uebergaben.sqlite")
    for tabelle in ALTE_TABELLEN:
        db.execute(tabelle)
    db.execute("INSERT INTO uebergabe (nr, quartal, lauf, art, zeitpunkt, ordner, pruefsumme, programm) VALUES "
               "(1, '2026-Q4', 1, 'erst', '2027-01-02T09:00:00', 'uebergaben/2026-Q4_1', ?, 'belege 0.0')", ("0" * 64,))
    db.executemany("INSERT INTO uebergabe_beleg VALUES (?, 1, ?, ?, ?, ?, ?, ?)", [
        (shas[0], 70001, 6805, "mehrere", 22600, "2026-10-01", "ERF-0"),
        (shas[1], 70002, 6800, "401", 2380, "2026-11-15", "ERF-1")])
    db.commit()
    db.close()


def _spalten(tmp_path):
    return [z[1] for z in _abfrage(tmp_path, "PRAGMA table_info(uebergabe_beleg)")]


def test_123_ac1_uebergabe_haelt_teile_fest(tmp_path):
    """GIVEN ein Beleg mit den Teilen 401 (119,00 €) und 402 (107,00 €) und Belege mit einem Satz
    WHEN er übergeben wird
    THEN steht in uebergabe_beleg.teile genau diese Liste als JSON; ein Beleg mit einem Satz hat '[]'."""
    _, shas, k = _bestand_teile(tmp_path)
    erg = _uebergib(k, "2026-4", JETZT)
    assert erg.lauf == 1
    teile = dict(_abfrage(tmp_path, "SELECT sha256, teile FROM uebergabe_beleg"))
    assert json.loads(teile[shas[0]]) == TEILE_VORHER
    assert teile[shas[1]] == "[]" and teile[shas[2]] == "[]"


def test_123_ac2_geaenderte_teile_in_der_anleitung(tmp_path):
    """GIVEN der Beleg mit Teilen ist übergeben, danach ändern sich nur seine Teile (401 129,00 €, 402 97,00 €; Schlüssel
    und Gesamtbetrag gleich) und ein anderer Beleg ist neu gebucht
    WHEN die Nachlieferung erzeugt wird
    THEN steht er unter „Nach früherer Übergabe geändert“ mit früheren und heutigen Teilen und nicht noch einmal im
    Stapel."""
    _, shas, k = _bestand_teile(tmp_path)
    _uebergib(k, "2026-4", JETZT)
    _setze_teile(tmp_path, shas[0], TEILE_HEUTE)
    _entscheide(tmp_path, shas[3], 70001, 6815)  # neu gebucht
    erg = _uebergib(k, "2026-4", SPAETER)
    assert erg.lauf == 2
    assert [(z[0], z[6], z[7]) for z in _stapel(erg.ordner)] == [("42,00", "6815", "70001")], "geänderter nicht im Stapel"

    anleitung = _anleitung(erg.ordner)
    assert "Nach früherer Übergabe geändert" in anleitung
    abschnitt = anleitung.split("Nach früherer Übergabe geändert", 1)[1]
    assert "ERF-0" in abschnitt and "01.10.2026" in abschnitt
    assert re.search("früher.*" + re.escape("(Teile: BU 401 119,00 €, BU 402 107,00 €)") + ".*heute.*"
                     + re.escape("(Teile: BU 401 129,00 €, BU 402 97,00 €)"), abschnitt), abschnitt
    assert [json.loads(t) for (t,) in _abfrage(tmp_path, "SELECT teile FROM uebergabe_beleg WHERE sha256 = ?",
                                                 shas[0])] == [TEILE_VORHER], "Momentaufnahme bleibt"


def test_123_ac3_andere_reihenfolge_gleicher_teile_nicht_geaendert(tmp_path):
    """GIVEN ein übergebener Beleg mit Teilen, deren Reihenfolge sich heute unterscheidet, die Werte aber gleich sind
    WHEN die Nachlieferung erzeugt wird
    THEN steht er nicht unter „geändert“."""
    _, shas, k = _bestand_teile(tmp_path)
    _uebergib(k, "2026-4", JETZT)
    _setze_teile(tmp_path, shas[0], list(reversed(TEILE_VORHER)))
    _entscheide(tmp_path, shas[3], 70001, 6815)  # neu gebucht, damit eine Nachlieferung entsteht
    erg = _uebergib(k, "2026-4", SPAETER)
    assert erg.lauf == 2
    assert "Nach früherer Übergabe geändert" not in _anleitung(erg.ordner)


def test_123_ac4_alter_speicher_nachlieferung_ruestet_spalte_nach(tmp_path):
    """GIVEN ein Übergaben-Speicher aus altem Stand ohne Spalte teile mit einer festgehaltenen Übergabe (Beleg 0 mit
    heutigen Teilen, damals ohne festgehaltene Teile; Beleg 1 damals mit anderem Gegenkonto)
    WHEN eine Nachlieferung erzeugt wird
    THEN läuft sie ohne Fehler, die Spalte ist danach da, die alten Zeilen haben '[]', und nur Beleg 1 (Abweichung im
    Konto) gilt als geändert."""
    _, shas, k = _bestand_teile(tmp_path)
    _alter_speicher(tmp_path, shas)
    assert "teile" not in _spalten(tmp_path)
    erg = _uebergib(k, "2026-4", SPAETER)
    assert (erg.lauf, erg.art) == (2, "nachlieferung")
    assert "teile" in _spalten(tmp_path), "Spalte teile nachgerüstet"
    teile = dict(_abfrage(tmp_path, "SELECT sha256, teile FROM uebergabe_beleg"))
    assert (teile[shas[0]], teile[shas[1]]) == ("[]", "[]"), "alte Zeilen behalten '[]'"
    assert teile[shas[2]] == "[]", "neu übergebener Beleg mit einem Satz"
    abschnitt = _anleitung(erg.ordner).split("Nach früherer Übergabe geändert", 1)[1]
    assert "ERF-1" in abschnitt and "ERF-0" not in abschnitt, abschnitt


def test_123_ac5_alter_speicher_probe_aendert_nichts(tmp_path):
    """GIVEN derselbe alte Speicher ohne Spalte teile
    WHEN eine Probe (nur lesend) läuft
    THEN läuft sie ohne Fehler und ändert den Speicher nicht (keine neue Spalte)."""
    _, shas, k = _bestand_teile(tmp_path)
    _alter_speicher(tmp_path, shas)
    pfad = tmp_path / "uebergaben.sqlite"
    vorher = hashlib.sha256(pfad.read_bytes()).hexdigest()
    erg = _uebergib(k, "2026-4", SPAETER, probe=tmp_path / "probe")
    assert erg.ordner == tmp_path / "probe" and erg.lauf == 2
    assert "teile" not in _spalten(tmp_path), "Probe rüstet nichts nach"
    assert hashlib.sha256(pfad.read_bytes()).hexdigest() == vorher
    assert _abfrage(tmp_path, "SELECT count(*) FROM uebergabe") == [(1,)]


def test_123_ac6_teile_aendern_bricht_ab(tmp_path):
    """GIVEN eine festgehaltene Übergabe mit Teilen
    WHEN jemand teile einer Zeile per UPDATE ändern will
    THEN bricht SQLite mit „Übergaben sind unveränderbar“ ab, und die Zeile bleibt."""
    _, shas, k = _bestand_teile(tmp_path)
    _uebergib(k, "2026-4", JETZT)
    vorher = _abfrage(tmp_path, "SELECT * FROM uebergabe_beleg ORDER BY sha256")
    db = sqlite3.connect(tmp_path / "uebergaben.sqlite")
    try:
        with pytest.raises(sqlite3.DatabaseError, match="Übergaben sind unveränderbar"):
            db.execute("UPDATE uebergabe_beleg SET teile = '[[\"401\", 1]]' WHERE sha256 = ?", (shas[0],))
        db.commit()
    finally:
        db.close()
    assert _abfrage(tmp_path, "SELECT * FROM uebergabe_beleg ORDER BY sha256") == vorher


# ==== #145: Sonderfall Fremdwährung (Spec docs/specs/fast/sonderfall-fremdwaehrung.md), alle Daten erfunden ==========

FAELLE_USD = [(70001, 6805, "401", 11900, "2026-10-01", "sicher"),
              (70002, 6805, "511", 2000, "2026-11-15", "wahrscheinlich"),  # USD 20.00, Reverse Charge
              (10011, 4400, "", 10700, "2026-12-31", "sicher"),
              (70001, 6815, "401", 4200, "2026-12-10", "unsicher")]


# #140: erfundene EZB-Kurse; der Belegtag 15.11.2026 (Sonntag) fehlt, es gilt Freitag 13.11.: 20,00 USD / 1,08 = 18,52 €
KURSE_140 = "Date,USD,JPY,\n2026-11-16,1.1000,160.0000,\n2026-11-13,1.0800,159.0000,\n"
OHNE_USD_140 = KURSE_140.replace("1.1000", "N/A").replace("1.0800", "N/A")


@pytest.fixture
def ezb(monkeypatch):
    """#140: Der Download der EZB-Kurse ist ersetzt; jeder Versuch zählt und scheitert wie ohne Netz."""
    from belege import kurse

    versuche = []

    def kein_netz():
        versuche.append(1)
        raise OSError("erfunden: kein Netz im Test")

    monkeypatch.setattr(kurse, "herunterladen", kein_netz)
    return versuche


def _bestand_usd(tmp_path, euro=None, faelle=FAELLE_USD, teile=None, kurse=KURSE_140):
    """_bestand mit Beleg 1 in USD (20.00, Schlüssel 511); `euro`: Cent der zugeordneten Zahlung oder None (keine);
    `kurse` (#140): Inhalt von daten/ezb-kurse.csv oder None (keine Datei)."""
    from decimal import Decimal

    from belege.auslesen import Angaben

    cfg, shas, k = _bestand(tmp_path, faelle)
    if teile:
        _setze_teile(tmp_path, shas[1], teile)
    s = zuordnung.Speicher(tmp_path / "bewegungen.sqlite")
    paare = [("Z-USD", shas[1], euro, "name")] if euro is not None else []
    s.speichere({shas[1]: Angaben(art="rechnung", waehrung="USD", brutto=Decimal("20.00"), datum="2026-11-15")}, paare,
                "2026-12-22T08:00:00+00:00")
    if kurse is not None:
        (tmp_path / "ezb-kurse.csv").write_text(kurse, encoding="utf-8")
    return cfg, shas, k


def test_145_ac3_paket_mit_euro_betrag_und_schluessel_511(tmp_path, ezb):
    """AC-3: GIVEN der USD-Beleg ist der Zahlung −18,52 € zugeordnet und wahrscheinlich WHEN das Paket gebaut wird
    THEN steht er mit 18,52 € (#140: EZB-Betrag, hier gleich der Zahlung) und Schlüssel 511 im Stapel und in
    uebergabe_beleg, nie mit 20,00."""
    _, shas, k = _bestand_usd(tmp_path, euro=1852)
    erg = _uebergib(k, "2026-4", JETZT)
    stapel = _stapel(erg.ordner)
    assert ("18,52", "S", "6805", "70002", "511") in [(z[0], z[1], z[6], z[7], z[8]) for z in stapel]
    assert "20,00" not in [z[0] for z in stapel]
    assert _abfrage(tmp_path, "SELECT betrag, schluessel FROM uebergabe_beleg WHERE sha256 = ?", shas[1]) == \
        [(1852, "511")]


def test_145_ac4_ohne_zahlung_nicht_im_paket_und_offen_mit_grund(tmp_path, ezb):
    """AC-4: GIVEN ein USD-Beleg ohne zugeordnete Zahlung WHEN das Paket gebaut wird THEN fehlt er im Paket und steht
    unter „Noch offen“ mit dem Grund „Fremdwährung ohne Euro-Betrag“; die Übersicht zählt ihn unter den übrigen."""
    from belege import uebergaben

    _, shas, k = _bestand_usd(tmp_path)
    offen = {o["sha256"]: o["grund"] for o in uebergaben.bestand(k, date(2026, 10, 1), date(2026, 12, 31))[1]}
    assert offen[shas[1]] == "Fremdwährung ohne Euro-Betrag"
    erg = _uebergib(k, "2026-4", JETZT)
    assert sorted(z[0] for z in _stapel(erg.ordner)) == ["107,00", "119,00"]
    assert "Noch offen und nicht im Paket: 2 Belege" in _anleitung(erg.ordner)
    assert _uebersicht(k)["offen"] == {"pruefen": 1, "zahlungen": 0, "mehrere": 0, "andere": 1}


def test_145_ac5_teile_im_paket_anteilig_summe_euro_betrag(tmp_path, ezb):
    """AC-5 (#140 AC-4): GIVEN ein USD-Beleg mit Teilen 15.00 (511) und 5.00 USD (401) und EZB-Betrag 18,52 € WHEN das
    Paket gebaut wird THEN stehen 13,89 € und 4,63 € im Stapel, zusammen genau 18,52 €."""
    faelle = [*FAELLE_USD[:1], (70002, 6805, "mehrere", 2000, "2026-11-15", "wahrscheinlich"), *FAELLE_USD[2:]]
    _, shas, k = _bestand_usd(tmp_path, euro=1852, faelle=faelle, teile=[["511", 1500], ["401", 500]])
    erg = _uebergib(k, "2026-4", JETZT)
    usd = sorted((z[0], z[8]) for z in _stapel(erg.ordner) if z[7] == "70002")
    assert usd == [("13,89", "511"), ("4,63", "401")]
    teile = json.loads(_abfrage(tmp_path, "SELECT teile FROM uebergabe_beleg WHERE sha256 = ?", shas[1])[0][0])
    assert teile == [["511", 1389], ["401", 463]] and sum(b for _, b in teile) == 1852


def test_145_ac6_eur_beleg_betrag_vom_beleg_trotz_zuordnung(tmp_path):
    """AC-6: GIVEN ein EUR-Beleg und ein Beleg ohne Währungsangabe, beide einer Zahlung zugeordnet WHEN das Paket gebaut
    wird THEN steht der Betrag vom Beleg im Paket (nicht der Betrag der Zahlung)."""
    from belege.auslesen import Angaben

    _, shas, k = _bestand(tmp_path)
    zuordnung.Speicher(tmp_path / "bewegungen.sqlite").speichere(
        {shas[0]: Angaben(art="rechnung", waehrung="EUR")},
        [("Z-EUR", shas[0], 11000, "name"), ("Z-OHNE", shas[1], 2000, "name")], "2026-12-22T08:00:00+00:00")
    erg = _uebergib(k, "2026-4", JETZT)
    assert sorted(z[0] for z in _stapel(erg.ordner)) == ["107,00", "119,00", "23,80"]


def test_7_ac6_private_zahlung_nur_einmal_im_stapel(tmp_path):
    from belege import texte_de

    _, _, k = _bestand(tmp_path)
    zuordnung.Speicher(tmp_path / "bewegungen.sqlite").kein_beleg("Z-OFFEN", texte_de.GRUND_PRIVAT,
                                                                  "2027-01-12T08:00:00+00:00")
    k.datev.verrechnungskonto = 1350
    _uebergib(k, "2026-4", JETZT)
    stapel = [z for z in _stapel(tmp_path / "uebergaben" / "2026-Q4_1") if z[7] == "1350"]
    assert len(stapel) == 1 and stapel[0][0] == "20,00"
    assert _uebergib(k, "2026-4", SPAETER) is None


# ==== #7 Auslieferung 2: Beleg „privat bezahlt“ (docs/specs/fast/privat-bezahlter-beleg.md) ==========================

def _privat(tmp_path, sha, privat=True, jetzt="2027-01-12T08:00:00+00:00"):
    return buchungen.Speicher(tmp_path / "buchungen.sqlite").setze_privat(sha, privat, jetzt)


def _gebucht_q4(k):
    from datetime import date

    from belege import uebergaben

    return {g["sha256"]: g for g in uebergaben.bestand(k, date(2026, 10, 1), date(2026, 12, 31))[0]}


def test_7_ac1_setze_privat_nur_ergaenzend_und_gleicher_stand_schreibt_nichts(tmp_path):
    _, shas, k = _bestand(tmp_path)
    assert _gebucht_q4(k)[shas[0]]["privat"] == 0
    assert _privat(tmp_path, shas[0]) is True
    assert _gebucht_q4(k)[shas[0]]["privat"] == 1
    assert _privat(tmp_path, shas[0]) is False, "gleicher Stand"
    assert _privat(tmp_path, shas[0], False) is True
    assert _gebucht_q4(k)[shas[0]]["privat"] == 0
    db = sqlite3.connect(tmp_path / "buchungen.sqlite")
    assert [z[0] for z in db.execute("SELECT privat FROM bezahlung ORDER BY rowid")] == [1, 0], "Zeilen bleiben"
    db.close()
    with pytest.raises(KeyError):
        _privat(tmp_path, "0" * 64)


def test_7_ac2_privat_bezahlter_beleg_bucht_gegen_verrechnungskonto(tmp_path):
    _, shas, k = _bestand(tmp_path)
    k.datev.verrechnungskonto = 1350
    _privat(tmp_path, shas[0])
    erg = _uebergib(k, "2026-4", JETZT)
    stapel = {z[0]: z for z in _stapel(erg.ordner)}
    z = stapel["119,00"]
    assert (z[1], z[6], z[7], z[8]) == ("S", "6805", "1350", "401"), z
    assert (stapel["23,80"][6], stapel["23,80"][7]) == ("6805", "70002"), "ohne Markierung wie bisher"
    assert z[9] and "Beleg" in " ".join(z), "Belegfeld bleibt"
    assert any(n.startswith("Belege_Eingang") for n in (p.name for p in erg.ordner.iterdir()))
    assert erg.platzhalter.count("Verrechnungskonto") == 0


def test_7_ac3_privat_bezahlter_beleg_mit_teilen_bucht_jeden_teil_gegen_verrechnungskonto(tmp_path):
    _, shas, k = _bestand_teile(tmp_path)
    k.datev.verrechnungskonto = 1350
    _privat(tmp_path, shas[0])
    erg = _uebergib(k, "2026-4", JETZT)
    assert sorted((z[0], z[8], z[7]) for z in _stapel(erg.ordner) if z[7] == "1350") == [
        ("107,00", "402", "1350"), ("119,00", "401", "1350")]


def test_7_ac4_platzhalter_ohne_verrechnungskonto_nur_wenn_privat(tmp_path):
    _, shas, k = _bestand(tmp_path)
    assert "Verrechnungskonto" not in _uebergib(k, "2026-4", JETZT, probe=tmp_path / "probe1").platzhalter
    _privat(tmp_path, shas[0])
    from belege.datev import paket
    with pytest.raises(paket.ListenFehler, match=r"\[datev\] verrechnungskonto fehlt"):  # #49
        _uebergib(k, "2026-4", JETZT, probe=tmp_path / "probe2")
    assert not (tmp_path / "probe2").exists(), "kein Paket, kein Rest"


@pytest.mark.parametrize("hin", [True, False])
def test_7_ac5_wechsel_nach_uebergabe_steht_unter_geaendert(tmp_path, hin):
    _, shas, k = _bestand(tmp_path)
    k.datev.verrechnungskonto = 1350
    if not hin:
        _privat(tmp_path, shas[0])
    _uebergib(k, "2026-4", JETZT)
    assert _privat(tmp_path, shas[0], hin)
    _entscheide(tmp_path, shas[3], 70001, 6815)  # neu gebucht, damit eine Nachlieferung entsteht
    erg = _uebergib(k, "2026-4", SPAETER)
    assert [(z[0], z[7]) for z in _stapel(erg.ordner)] == [("42,00", "70001")], "geänderter nicht im Stapel"
    abschnitt = _anleitung(erg.ordner).split("Nach früherer Übergabe geändert", 1)[1]
    assert "ERF-0" in abschnitt
    erwartet = ("früher.*70001.*heute.*privat bezahlt" if hin else "früher.*privat bezahlt.*heute.*70001")
    assert re.search(erwartet, abschnitt), abschnitt


def test_7_ac6_unveraenderter_privater_beleg_nicht_geaendert(tmp_path):
    _, shas, k = _bestand(tmp_path)
    k.datev.verrechnungskonto = 1350
    _privat(tmp_path, shas[0])
    _uebergib(k, "2026-4", JETZT)
    assert _abfrage(tmp_path, "SELECT privat FROM uebergabe_beleg WHERE sha256 = ?", shas[0]) == [(1,)]
    _entscheide(tmp_path, shas[3], 70001, 6815)
    assert "Nach früherer Übergabe geändert" not in _anleitung(_uebergib(k, "2026-4", SPAETER).ordner)


def test_7_ac7_alter_speicher_ruestet_spalte_nach_probe_nicht_und_gebuchte_ohne_tabelle(tmp_path):
    _, shas, k = _bestand_teile(tmp_path)
    _alter_speicher(tmp_path, shas)
    pfad = tmp_path / "uebergaben.sqlite"
    vorher = hashlib.sha256(pfad.read_bytes()).hexdigest()
    db = sqlite3.connect(tmp_path / "buchungen.sqlite")
    db.execute("DROP TABLE IF EXISTS bezahlung")
    db.commit()
    db.close()
    assert all(g["privat"] == 0 for g in _gebucht_q4(k).values()), "ohne Tabelle bezahlung"
    _uebergib(k, "2026-4", SPAETER, probe=tmp_path / "probe")
    assert "privat" not in _spalten(tmp_path) and hashlib.sha256(pfad.read_bytes()).hexdigest() == vorher
    erg = _uebergib(k, "2026-4", SPAETER)
    assert erg.lauf == 2 and "privat" in _spalten(tmp_path)
    assert {p for (p,) in _abfrage(tmp_path, "SELECT privat FROM uebergabe_beleg")} == {0}


def test_7_ac8_debitor_beleg_nicht_markierbar_und_ignoriert(tmp_path):
    _, shas, k = _bestand(tmp_path)
    with pytest.raises(ValueError):
        _privat(tmp_path, shas[2])  # Debitor 10011
    db = sqlite3.connect(tmp_path / "buchungen.sqlite")
    db.execute("CREATE TABLE IF NOT EXISTS bezahlung (sha256 TEXT NOT NULL, privat INTEGER NOT NULL, zeitpunkt TEXT NOT NULL)")
    db.execute("INSERT INTO bezahlung VALUES (?, 1, '2027-01-12T08:00:00+00:00')", (shas[2],))
    db.commit()
    db.close()
    assert _gebucht_q4(k)[shas[2]]["privat"] == 0
    erg = _uebergib(k, "2026-4", JETZT)
    assert ("107,00", "10011") in [(z[0], z[7]) for z in _stapel(erg.ordner)] or \
        ("107,00", "4400") in [(z[0], z[7]) for z in _stapel(erg.ordner)]


# ==== #8: Gegenkonto-Teile eines übergebenen Belegs (Spec docs/specs/fast/beleg-gegenkonten-aufteilen.md, AC-8) =======

KONTO_TEILE_8 = [{"gegenkonto": 6805, "betrag": 8000}, {"gegenkonto": 6815, "betrag": 3900}]  # Beleg 0: 119,00 €


def _entscheide_teile_8(tmp_path, sha, teile=KONTO_TEILE_8):
    """Beleg 0 (70001, 6805, 401) wie vorgeschlagen entscheiden, aufgeteilt auf zwei Gegenkonten (erfunden)."""
    buchungen.Speicher(tmp_path / "buchungen.sqlite").entscheide(sha, 70001, 6805, "401", "2027-01-10T08:00:00+00:00",
                                                                 teile=teile)


def _setze_entscheidung_teile_8(tmp_path, sha, teile):
    """Teile einer Entscheidung von Hand ersetzen (nur im Test; Format [Schlüssel, Betrag, Steuer, Gegenkonto])."""
    db = sqlite3.connect(tmp_path / "buchungen.sqlite")
    db.execute("UPDATE entscheidung SET teile = ? WHERE sha256 = ?", (json.dumps(teile), sha))
    db.commit()
    db.close()


def _geaendert_8(ordner):
    anleitung = _anleitung(ordner)
    if "Nach früherer Übergabe geändert" not in anleitung:
        return ""
    return anleitung.split("Nach früherer Übergabe geändert", 1)[1]


def test_8_ac8_andere_gegenkonten_der_teile_gilt_als_geaendert(tmp_path):
    """GIVEN Beleg 0 mit Gegenkonto-Teilen (80,00 € auf 6805, 39,00 € auf 6815) ist übergeben; die Momentaufnahme hält
    die Gegenkonten fest
    WHEN danach nur die Gegenkonten der Teile getauscht sind (Beträge und Schlüssel gleich) und ein anderer Beleg neu ist
    THEN steht Beleg 0 in der Nachlieferung unter „geändert“ und nicht noch einmal im Stapel."""
    _, shas, k = _bestand(tmp_path)
    _entscheide_teile_8(tmp_path, shas[0])
    assert _uebergib(k, "2026-4", JETZT).lauf == 1
    [(momentaufnahme,)] = _abfrage(tmp_path, "SELECT teile FROM uebergabe_beleg WHERE sha256 = ?", shas[0])
    eintraege = json.loads(momentaufnahme)
    assert len(eintraege) == 2 and [6805 in e for e in eintraege] == [True, False] and \
        [6815 in e for e in eintraege] == [False, True], momentaufnahme
    _setze_entscheidung_teile_8(tmp_path, shas[0], [["401", 8000, None, 6815], ["401", 3900, None, 6805]])
    _entscheide(tmp_path, shas[3], 70001, 6815)  # neu gebucht
    erg = _uebergib(k, "2026-4", SPAETER)
    assert erg.lauf == 2
    assert [(z[0], z[6], z[7]) for z in _stapel(erg.ordner)] == [("42,00", "6815", "70001")], "geänderter nicht im Stapel"
    assert "ERF-0" in _geaendert_8(erg.ordner), _anleitung(erg.ordner)


def test_8_ac8_ohne_teile_uebergeben_jetzt_gegenkonto_teile_gilt_als_geaendert(tmp_path):
    """GIVEN Beleg 0 ist ohne Teile übergeben
    WHEN er danach mit gleichem Lieferanten, Konto und Schlüssel, aber aufgeteilt auf zwei Gegenkonten entschieden wird
    THEN meldet die Nachlieferung ihn als geändert."""
    _, shas, k = _bestand(tmp_path)
    assert _uebergib(k, "2026-4", JETZT).lauf == 1
    _entscheide_teile_8(tmp_path, shas[0])
    _entscheide(tmp_path, shas[3], 70001, 6815)  # neu gebucht
    erg = _uebergib(k, "2026-4", SPAETER)
    assert erg.lauf == 2
    assert "ERF-0" in _geaendert_8(erg.ordner), _anleitung(erg.ordner)


def test_8_ac8_gleiche_gegenkonto_teile_nicht_geaendert(tmp_path):
    """GIVEN Beleg 0 mit Gegenkonto-Teilen ist übergeben
    WHEN seine Teile heute gleich sind (nur in anderer Reihenfolge) und ein anderer Beleg neu ist
    THEN steht er nicht unter „geändert“."""
    _, shas, k = _bestand(tmp_path)
    _entscheide_teile_8(tmp_path, shas[0])
    assert _uebergib(k, "2026-4", JETZT).lauf == 1
    _setze_entscheidung_teile_8(tmp_path, shas[0], [["401", 3900, None, 6815], ["401", 8000, None, 6805]])
    _entscheide(tmp_path, shas[3], 70001, 6815)  # neu gebucht, damit eine Nachlieferung entsteht
    erg = _uebergib(k, "2026-4", SPAETER)
    assert erg.lauf == 2
    assert "Nach früherer Übergabe geändert" not in _anleitung(erg.ordner)



# ==== #9: erkannter Barbeleg im Quartalspaket (docs/specs/fast/barbeleg-erkennen.md, AC-7) ============================

def test_bar_9_ac7_erkannter_barbeleg_bucht_gegen_verrechnungskonto(tmp_path):
    """AC-7: GIVEN ein erkannter Barbeleg (Aufwand 6805, 3,50 €) und `verrechnungskonto = 1350` WHEN das Quartalspaket
    entsteht THEN steht im Stapel Soll 6805 an 1350 statt an den Kreditor (Buchung wie bei „privat bezahlt“)."""
    from conftest import belegarten
    from test_cli import KAFFEEHAUS_9, _bestand_9, _vorschlag_2

    cfg = _bestand_9(tmp_path, {"bar.pdf": (KAFFEEHAUS_9, "07", "ERF-901", True)}, config=UEBERGABE_CONFIG)
    assert main(cfg + ["kontieren"]) == 0  # erkennt den Barbeleg
    sha = _vorschlag_2(tmp_path, "ERF-901")[0]
    _entscheide(tmp_path, sha, 70050, 6805, "402")  # damit er sicher ins Paket kommt
    belegarten(tmp_path / "bewegungen.sqlite", {sha: "rechnung"})
    k = config.lade(tmp_path / "config.toml")
    k.datev.verrechnungskonto = 1350
    erg = _uebergib(k, "2026-2", JETZT)
    stapel = _stapel(erg.ordner, "EXTF_Buchungsstapel_20260401_20260630.csv")
    assert [(z[0], z[1], z[6], z[7], z[8]) for z in stapel] == [("3,50", "S", "6805", "1350", "402")]


# ==== #140: Fremdwährung zum EZB-Kurs, Kursdifferenz (Spec docs/specs/fast/kursdifferenz-fremdwaehrung.md) ===========
# Alle Daten erfunden: Beleg USD 20,00 vom 15.11.2026, Kurs 1,0800 (13.11.), EZB-Betrag 18,52 €, Zahlung 18,55 €.

def test_140_ac3_bestand_liefert_ezb_betrag_und_kursdifferenz(tmp_path, ezb):
    """AC-3: `bestand` rechnet den USD-Beleg zum EZB-Kurs des letzten Tages vor dem Belegtag; Differenz zur Zahlung."""
    from belege import uebergaben

    _, shas, k = _bestand_usd(tmp_path, euro=1855)
    gebucht, offen, _ = uebergaben.bestand(k, date(2026, 10, 1), date(2026, 12, 31))
    z = {g["sha256"]: g for g in gebucht}[shas[1]]
    assert (z["betrag"], z["kursdifferenz"]) == (1852, 3)
    assert shas[1] not in {o["sha256"] for o in offen}
    assert not ezb, "Datei deckt den Belegtag ab: kein Download"


def test_140_ac6_paket_mit_belegposten_und_kursdifferenzposten(tmp_path, ezb):
    """AC-6: Im Stapel der Beleg mit 18,52 € und ein Posten 0,03 € auf dem Kursdifferenzkonto (Verlust im Soll),
    Gegenkonto Kreditor, gleiche Belegnummer; uebergabe_beleg hält den EZB-Betrag fest."""
    _, shas, k = _bestand_usd(tmp_path, euro=1855)
    k.datev.kursdifferenzkonto = 6889  # erfunden
    erg = _uebergib(k, "2026-4", JETZT)
    usd = [z for z in _stapel(erg.ordner) if z[7] == "70002"]
    assert sorted((z[0], z[1], z[6], z[8]) for z in usd) == [("0,03", "S", "6889", ""), ("18,52", "S", "6805", "511")]
    assert usd[0][10] == usd[1][10] and "Kursdifferenz Musterstrom AG" in [z[13] for z in usd]
    assert _abfrage(tmp_path, "SELECT betrag FROM uebergabe_beleg WHERE sha256 = ?", shas[1]) == [(1852,)]


def test_140_ac6_differenz_null_kein_zusatzposten_im_paket(tmp_path, ezb):
    _, _, k = _bestand_usd(tmp_path, euro=1852)
    k.datev.kursdifferenzkonto = 6889
    erg = _uebergib(k, "2026-4", JETZT)
    assert [z[0] for z in _stapel(erg.ordner) if z[7] == "70002"] == ["18,52"]


def test_140_ac7_differenz_ohne_kursdifferenzkonto_kein_paket(tmp_path, ezb):
    """AC-7: Differenz ≠ 0 und kein `[datev] kursdifferenzkonto`: Abbruch mit Meldung, kein Ordner, nichts festgehalten."""
    from belege.datev import paket

    _, _, k = _bestand_usd(tmp_path, euro=1855)
    with pytest.raises(paket.ListenFehler, match=r"\[datev\] kursdifferenzkonto"):
        _uebergib(k, "2026-4", JETZT)
    assert not (tmp_path / "uebergaben" / "2026-Q4_1").exists()
    assert _abfrage(tmp_path, "SELECT nr FROM uebergabe") == []


def test_140_ac5_ohne_kurs_offen_und_nicht_im_paket(tmp_path, ezb):
    """AC-5: Die Kursdatei hat für USD nur „N/A“: der Beleg bleibt offen mit „Fremdwährung ohne Kurs“."""
    from belege import uebergaben

    _, shas, k = _bestand_usd(tmp_path, euro=1855, kurse=OHNE_USD_140)
    offen = {o["sha256"]: o["grund"] for o in uebergaben.bestand(k, date(2026, 10, 1), date(2026, 12, 31))[1]}
    assert offen[shas[1]] == "Fremdwährung ohne Kurs"
    erg = _uebergib(k, "2026-4", JETZT)
    assert sorted(z[0] for z in _stapel(erg.ordner)) == ["107,00", "119,00"]


def test_140_ac9_netzfehler_beleg_offen_ohne_kurs_uebergabe_laeuft(tmp_path, ezb):
    """AC-9: Keine Kursdatei und der Download scheitert: Beleg offen mit „Fremdwährung ohne Kurs“, nichts bricht ab."""
    from belege import uebergaben

    _, shas, k = _bestand_usd(tmp_path, euro=1855, kurse=None)
    offen = {o["sha256"]: o["grund"] for o in uebergaben.bestand(k, date(2026, 10, 1), date(2026, 12, 31))[1]}
    assert offen[shas[1]] == "Fremdwährung ohne Kurs" and ezb
    erg = _uebergib(k, "2026-4", JETZT)
    assert sorted(z[0] for z in _stapel(erg.ordner)) == ["107,00", "119,00"]
    assert not (tmp_path / "ezb-kurse.csv").exists()


def test_140_ac8_nur_euro_belege_kein_kursabruf_paket_unveraendert(tmp_path, ezb):
    """AC-8: Ohne Beleg in fremder Währung wird kein Kurs geladen, und das Paket ist wie bisher."""
    _, _, k = _bestand(tmp_path)
    erg = _uebergib(k, "2026-4", JETZT)
    assert sorted(z[0] for z in _stapel(erg.ordner)) == ["107,00", "119,00", "23,80"]
    assert not ezb and not (tmp_path / "ezb-kurse.csv").exists()


def test_140_kursdifferenzkonto_aus_der_config(tmp_path):
    """`[datev] kursdifferenzkonto` wird gelesen (ohne Eintrag None); die Vorlage nennt den Eintrag."""
    from pathlib import Path

    (tmp_path / "mit.toml").write_text('[archiv]\ntyp = "lokal"\n[datev]\nkursdifferenzkonto = 6889\n', encoding="utf-8")
    (tmp_path / "ohne.toml").write_text('[archiv]\ntyp = "lokal"\n[datev]\n', encoding="utf-8")
    assert config.lade(tmp_path / "mit.toml").datev.kursdifferenzkonto == 6889
    assert config.lade(tmp_path / "ohne.toml").datev.kursdifferenzkonto is None
    vorlage = (Path(__file__).parent.parent / "config.example.toml").read_text(encoding="utf-8")
    assert "kursdifferenzkonto" in vorlage



def test_156_ac4_gedeckte_zahlung_zaehlt_nicht_als_offen(tmp_path):
    """#156 AC-4: GIVEN die offene Zahlung Z-OFFEN liegt mit Beleg im DATEV-Bestand WHEN die Übersicht zählt
    THEN zählt sie nicht unter offen.zahlungen."""
    from conftest import uebersicht_bestand

    k, _ = uebersicht_bestand(tmp_path)
    assert _uebersicht(k)["offen"]["zahlungen"] == 1
    zuordnung.Speicher(tmp_path / "bewegungen.sqlite").decke([("Z-OFFEN", "D-OFFEN", 2000, "name")],
                                                            "2026-12-22T08:00:00+00:00")
    assert _uebersicht(k)["offen"]["zahlungen"] == 0


# ==== #205: Hinweistext in der Zahlungsliste ========================================================================

def _kopf_zahlungsliste(ordner):
    roh = (ordner / "Zahlungen_ohne_Beleg.csv").read_bytes().decode("utf-8-sig")
    return next(csv.reader(io.StringIO(roh, newline=""), delimiter=";"))


def _tabellen(pfad):
    db = sqlite3.connect(f"{pfad.resolve().as_uri()}?mode=ro", uri=True)
    try:
        return {z[0] for z in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    finally:
        db.close()


def test_205_ac9_uebernommener_hinweis_in_der_spalte_hinweis(tmp_path):
    from belege import zahlungshinweis

    _, _, k = _bestand(tmp_path)
    pfad = tmp_path / "bewegungen.sqlite"
    jetzt = "2026-12-20T08:00:00+00:00"
    for text in ("Erst verworfen, Bankgebühr", "Kontoführungsgebühr der Bank"):  # mehrere: der jüngste übernommene
        zahlungshinweis.speichere(pfad, "Z-OFFEN", text, zahlungshinweis.deute(text, "Beispielverein e. V."), jetzt)
    verlauf = zahlungshinweis.lies(pfad)["Z-OFFEN"]
    assert zahlungshinweis.entscheide(pfad, "Z-OFFEN", verlauf[1]["nr"], "verworfen", jetzt) is False  # nicht mehr offen
    assert zahlungshinweis.entscheide(pfad, "Z-OFFEN", verlauf[3]["nr"], "uebernommen", jetzt)
    zahlungshinweis.speichere(pfad, "Z-DEZEMBER", "Kommt noch", None, jetzt)  # ohne Übernahme: leer
    assert zuordnung.Speicher(pfad).kein_beleg("Z-OFFEN", "Bankgebühr", jetzt)
    _uebergib(k, "2026-4", JETZT)
    ordner = tmp_path / "uebergaben" / "2026-Q4_1"
    assert _kopf_zahlungsliste(ordner) == ["Datum", "Betrag", "Gegenpartei", "Verwendungszweck", "Grund", "Hinweis",
                                           "Festgehalten am"]
    assert [(z[0], z[4], z[5]) for z in _zahlungsliste(ordner)] == [
        ("15.10.2026", "Bankgebühr", ""), ("20.11.2026", "Bankgebühr", "Kontoführungsgebühr der Bank"),
        ("30.12.2026", "Versicherung ohne Rechnung", "")]
    assert all(len(z) == 7 and z[6] for z in _zahlungsliste(ordner))


def test_205_ac9_ohne_tabelle_kein_fehler_und_nichts_angelegt(tmp_path):
    _, _, k = _bestand(tmp_path)
    pfad = tmp_path / "bewegungen.sqlite"
    assert "zahlung_hinweis" not in _tabellen(pfad)
    vorher = [z["finom_id"] for z in zuordnung.lies_ohne_beleg(pfad, date(2026, 10, 1), date(2026, 12, 31))]
    assert vorher == ["Z-OKTOBER", "Z-DEZEMBER"]
    assert all(z["hinweis"] == "" for z in zuordnung.lies_ohne_beleg(pfad, date(2026, 10, 1), date(2026, 12, 31)))
    _uebergib(k, "2026-4", JETZT)
    assert [z[5] for z in _zahlungsliste(tmp_path / "uebergaben" / "2026-Q4_1")] == ["", ""]
    assert "zahlung_hinweis" not in _tabellen(pfad)


# ==== #375: „kein Beleg“ kommt nie ins Paket ========================================================================
def test_375_kein_beleg_nie_im_paket_und_nie_offen(tmp_path):
    cfg, shas, k = _bestand(tmp_path)
    from belege import uebergaben

    grenzen = date(2026, 10, 1), date(2026, 12, 31)
    gebucht, offen, _ = uebergaben.bestand(k, *grenzen)
    s = zuordnung.Speicher(tmp_path / "bewegungen.sqlite")
    archiv = {p: p.read_bytes() for p in (tmp_path / "archiv").rglob("*") if p.is_file()}
    assert archiv
    for sha in (gebucht[0]["sha256"], offen[0]["sha256"]):
        assert s.stimmt_nicht(sha, "kein_beleg", "2026-12-30T08:00:00+00:00") == []
    neu, neu_offen, _ = uebergaben.bestand(k, *grenzen)
    assert (len(neu), len(neu_offen)) == (len(gebucht) - 1, len(offen) - 1)
    assert _echt(cfg) == 0
    im_paket = {z[0] for z in _abfrage(tmp_path, "SELECT sha256 FROM uebergabe_beleg")}
    assert im_paket == {g["sha256"] for g in gebucht[1:]}
    assert {p: p.read_bytes() for p in archiv} == archiv  # Original unverändert
    assert s.stimmt_nicht_zurueck(gebucht[0]["sha256"], "2026-12-31T08:00:00+00:00") == []
    assert len(uebergaben.bestand(k, *grenzen)[0]) == len(gebucht)


def test_375_schon_uebergeben_und_dann_kein_beleg_steht_in_der_anleitung(tmp_path):
    cfg, shas, k = _bestand(tmp_path)
    assert _echt(cfg) == 0
    sha = _abfrage(tmp_path, "SELECT sha256 FROM uebergabe_beleg ORDER BY datum")[0][0]
    zuordnung.Speicher(tmp_path / "bewegungen.sqlite").stimmt_nicht(sha, "kein_beleg", "2027-01-11T08:00:00+00:00")
    erg = _uebergib(k, "2026-4", datetime(2027, 1, 12, 9), probe=tmp_path / "probe")
    if erg is None:  # ohne Neues keine Nachlieferung: eine weitere Zahlung ohne Beleg löst sie aus
        assert zuordnung.Speicher(tmp_path / "bewegungen.sqlite").kein_beleg("Z-OFFEN", "Beitrag", "2027-01-11T09:00:00+00:00")
        _uebergib(k, "2026-4", datetime(2027, 1, 12, 9), probe=tmp_path / "probe")
    assert "; heute kein Beleg" in _anleitung(tmp_path / "probe")


# ==== #383: ersetzter Eigenbeleg kommt nicht ins Paket, die Rechnung schon ===========================================
def test_383_ac2_ersetzter_eigenbeleg_nie_im_paket_die_rechnung_schon(tmp_path):
    cfg, shas, k = _bestand(tmp_path)
    from belege import uebergaben

    grenzen = date(2026, 10, 1), date(2026, 12, 31)
    gebucht = uebergaben.bestand(k, *grenzen)[0]
    eigen, rechnung = gebucht[0]["sha256"], gebucht[1]["sha256"]
    s = zuordnung.Speicher(tmp_path / "bewegungen.sqlite")
    assert s.nachreichen("Z-OFFEN", eigen, 2000, "2026-12-29T08:00:00+00:00", regel="eigenbeleg")
    archiv = {p: p.read_bytes() for p in (tmp_path / "archiv").rglob("*") if p.is_file()}
    assert s.nachreichen("Z-OFFEN", rechnung, 2000, "2026-12-30T08:00:00+00:00", regel="manuell")
    neu = {g["sha256"] for g in uebergaben.bestand(k, *grenzen)[0]}
    assert eigen not in neu and rechnung in neu and len(neu) == len(gebucht) - 1
    assert _echt(cfg) == 0
    im_paket = {z[0] for z in _abfrage(tmp_path, "SELECT sha256 FROM uebergabe_beleg")}
    assert eigen not in im_paket and rechnung in im_paket
    assert {p: p.read_bytes() for p in archiv} == archiv  # Original unverändert


# ==== #376 Neue Kreditoren im Paket (Spec docs/specs/datev/neue-kreditoren-im-paket.md), AC-1 bis AC-8 ==================

MUSTER = (70012, "Muster Druck GmbH")
BEISPIEL = (70013, "Beispiel Software AG")


def _lieferant(tmp_path, nummer, name):
    """Erfundener in BuHa angelegter Lieferant (#374) direkt in `lieferant_neu`."""
    db = sqlite3.connect(tmp_path / "buchungen.sqlite")
    db.execute("INSERT INTO lieferant_neu (nummer, name, zeitpunkt, sha256) VALUES (?, ?, '2027-01-02T08:00:00+00:00', ?)",
               (nummer, name, f"{nummer:064d}"))
    db.commit()
    db.close()


def _genannt(tmp_path):
    return _abfrage(tmp_path, "SELECT nummer, uebergabe, name FROM uebergabe_lieferant ORDER BY nummer")


def _roh(ordner):
    return (ordner / "ANLEITUNG_Steuerberater.txt").read_text(encoding="utf-8")


def test_376_ac1_echte_uebergabe_nennt_und_haelt_fest(tmp_path):
    """AC-1: Abschnitt „NEUE KREDITOREN“ mit Nummer und Namen vor dem Stapel; uebergabe_lieferant hält 70012 mit der
    Nummer dieser Übergabe fest."""
    _, _, k = _bestand(tmp_path)
    _lieferant(tmp_path, *MUSTER)
    erg = _uebergib(k, "2026-4", JETZT)
    text = _roh(erg.ordner)
    assert "NEUE KREDITOREN" in text and "  70012  Muster Druck GmbH\n" in text
    assert text.index("NEUE KREDITOREN") < text.index("1. INHALT")
    [(nr, *_)] = _uebergaben(tmp_path)
    assert _genannt(tmp_path) == [(70012, nr, "Muster Druck GmbH")]


def test_376_ac2_frueher_genannt_nicht_mehr(tmp_path):
    """AC-2: einmal genannt (hier Q4), nennt weder eine Übergabe eines anderen Quartals (Q3) noch eine Nachlieferung ihn
    noch einmal; ohne weitere neue fehlt der Abschnitt, ein weiterer neuer erscheint allein."""
    _, shas, k = _bestand(tmp_path)
    _lieferant(tmp_path, *MUSTER)
    _uebergib(k, "2026-4", JETZT)
    q3 = _uebergib(k, "2026-3", SPAETER)  # Z-VORQUARTAL ist neu
    assert q3 is not None and "NEUE KREDITOREN" not in _roh(q3.ordner)
    _lieferant(tmp_path, *BEISPIEL)
    _entscheide(tmp_path, shas[3], 70001, 6815)
    nach = _uebergib(k, "2026-4", SPAETER)
    text = _roh(nach.ordner)
    assert "  70013  Beispiel Software AG\n" in text and "70012" not in text
    assert [(n, name) for n, _, name in _genannt(tmp_path)] == [MUSTER, BEISPIEL]


def test_376_ac3_im_kontoblatt_nicht_genannt(tmp_path):
    """AC-3: steht die Nummer inzwischen im Kontoblatt als Lieferant, wird sie weder genannt noch festgehalten."""
    _, _, k = _bestand(tmp_path)
    _lieferant(tmp_path, *MUSTER)
    _lieferant(tmp_path, *BEISPIEL)
    db = sqlite3.connect(tmp_path / "buchungen.sqlite")
    db.execute("INSERT INTO konto_name (nummer, name, art) VALUES (70012, 'Muster Druck GmbH', 'lieferant')")
    db.commit()
    db.close()
    erg = _uebergib(k, "2026-4", JETZT)
    text = _roh(erg.ordner)
    assert "  70013  Beispiel Software AG\n" in text and "Muster Druck" not in text
    assert [(n, name) for n, _, name in _genannt(tmp_path)] == [BEISPIEL]


def test_376_ac4_probe_nennt_haelt_nichts_fest(tmp_path):
    """AC-4: die Probe nennt den Lieferanten, uebergabe_lieferant bleibt leer, die nächste echte Übergabe nennt ihn."""
    _, shas, k = _bestand(tmp_path)
    _uebergib(k, "2026-4", JETZT)
    _lieferant(tmp_path, *MUSTER)
    _entscheide(tmp_path, shas[3], 70001, 6815)
    probe = _uebergib(k, "2026-4", SPAETER, probe=tmp_path / "probe")
    assert "  70012  Muster Druck GmbH\n" in _roh(probe.ordner)
    assert _genannt(tmp_path) == []
    erg = _uebergib(k, "2026-4", SPAETER)
    assert "  70012  Muster Druck GmbH\n" in _roh(erg.ordner)
    assert [n for n, _, _ in _genannt(tmp_path)] == [70012]


def test_376_ac5_ohne_neues_kein_paket_lieferant_wartet(tmp_path):
    """AC-5: ohne neue Belege und Zahlungen kein Paket; der Lieferant bleibt ungenannt und kommt mit dem nächsten."""
    _, shas, k = _bestand(tmp_path)
    _uebergib(k, "2026-4", JETZT)
    _lieferant(tmp_path, *MUSTER)
    assert _uebergib(k, "2026-4", SPAETER) is None
    assert [p.name for p in (tmp_path / "uebergaben").iterdir()] == ["2026-Q4_1"]
    assert _genannt(tmp_path) == []
    _entscheide(tmp_path, shas[3], 70001, 6815)
    erg = _uebergib(k, "2026-4", SPAETER)
    assert "  70012  Muster Druck GmbH\n" in _roh(erg.ordner)


@pytest.mark.parametrize("sql", [
    "UPDATE uebergabe_lieferant SET name = 'anders'", "DELETE FROM uebergabe_lieferant",
    "INSERT OR REPLACE INTO uebergabe_lieferant SELECT nummer, uebergabe, 'anders' FROM uebergabe_lieferant",
], ids=["update", "delete", "ersetzen"])
def test_376_ac6_uebergabe_lieferant_unveraenderbar(tmp_path, sql):
    """AC-6: Ändern, Löschen und Ersetzen einer festgehaltenen Zeile lehnt die Datenbank ab."""
    _, _, k = _bestand(tmp_path)
    _lieferant(tmp_path, *MUSTER)
    _uebergib(k, "2026-4", JETZT)
    vorher = _genannt(tmp_path)
    assert vorher
    db = sqlite3.connect(tmp_path / "uebergaben.sqlite")
    try:
        with pytest.raises(sqlite3.DatabaseError, match="Übergaben sind unveränderbar"):
            db.execute(sql)
        db.commit()
    finally:
        db.close()
    assert _genannt(tmp_path) == vorher


def _ohne_lieferant_neu(tmp_path):
    db = sqlite3.connect(tmp_path / "buchungen.sqlite")
    db.execute("DROP TABLE lieferant_neu")
    db.commit()
    db.close()


def test_376_ac7_alter_stand_ohne_tabellen_kein_fehler(tmp_path):
    """AC-7: uebergaben.sqlite ohne uebergabe_lieferant und buchungen.sqlite ohne lieferant_neu: Probe und Übergabe
    laufen, ohne angelegte Lieferanten fehlt der Abschnitt; die Probe ändert den alten Speicher nicht."""
    _, shas, k = _bestand_teile(tmp_path)
    _alter_speicher(tmp_path, shas)
    _ohne_lieferant_neu(tmp_path)
    pfad = tmp_path / "uebergaben.sqlite"
    vorher = hashlib.sha256(pfad.read_bytes()).hexdigest()
    probe = _uebergib(k, "2026-4", SPAETER, probe=tmp_path / "probe")
    assert "NEUE KREDITOREN" not in _roh(probe.ordner)
    assert hashlib.sha256(pfad.read_bytes()).hexdigest() == vorher
    erg = _uebergib(k, "2026-4", SPAETER)
    assert "NEUE KREDITOREN" not in _roh(erg.ordner)
    assert _genannt(tmp_path) == []


def test_376_ac7_alter_uebergaben_speicher_probe_nennt(tmp_path):
    """AC-7 (Implementation Details): Probe auf altem uebergaben.sqlite ohne uebergabe_lieferant behandelt das als
    „noch nichts genannt“."""
    _, shas, k = _bestand_teile(tmp_path)
    _alter_speicher(tmp_path, shas)
    _lieferant(tmp_path, *MUSTER)
    probe = _uebergib(k, "2026-4", SPAETER, probe=tmp_path / "probe")
    assert "  70012  Muster Druck GmbH\n" in _roh(probe.ordner)
    assert "uebergabe_lieferant" not in {z[0] for z in _abfrage(tmp_path, "SELECT name FROM sqlite_master")}


@pytest.mark.parametrize("art", ["paketbau", "festhalten"])
def test_376_ac8_abbruch_haelt_keinen_lieferanten_fest(tmp_path, monkeypatch, art):
    """AC-8: scheitert der Paketbau (oder das Festhalten) nach dem Anlegen des Ordners, ist kein Lieferant als genannt
    festgehalten, und die nächste Übergabe nennt ihn."""
    from belege.datev import paket

    _, shas, k = _bestand(tmp_path)
    _uebergib(k, "2026-4", JETZT)
    _lieferant(tmp_path, *MUSTER)
    _entscheide(tmp_path, shas[3], 70001, 6815)
    if art == "paketbau":
        def scheitert(*a, **kw):
            raise RuntimeError("Paketbau erzwungen gescheitert")
        monkeypatch.setattr(paket, "erzeuge_aus_posten", scheitert)
    else:
        db = sqlite3.connect(tmp_path / "uebergaben.sqlite")
        db.execute("CREATE TRIGGER test_erzwungen BEFORE INSERT ON uebergabe_beleg "
                   "BEGIN SELECT RAISE(ABORT, 'Schreiben erzwungen gescheitert'); END")
        db.commit()
        db.close()
    with pytest.raises(Exception, match="erzwungen gescheitert"):
        _uebergib(k, "2026-4", SPAETER)
    assert not (tmp_path / "uebergaben" / "2026-Q4_2").exists()
    assert _genannt(tmp_path) == []

    monkeypatch.undo()
    db = sqlite3.connect(tmp_path / "uebergaben.sqlite")
    db.execute("DROP TRIGGER IF EXISTS test_erzwungen")
    db.commit()
    db.close()
    erg = _uebergib(k, "2026-4", SPAETER)
    assert "  70012  Muster Druck GmbH\n" in _roh(erg.ordner)
    assert [n for n, _, _ in _genannt(tmp_path)] == [70012]


# ==== #450: bei DATEV gedeckte Zahlung kommt nicht noch einmal ins Paket =============================================
DECKT = "2026-12-22T08:00:00+00:00"


def _paar_und_deckung(tmp_path, paare, gedeckt):
    """Erfunden: Archivbelege per Regel „name“ Zahlungen zugeordnet; `gedeckt` dieser Zahlungen liegen schon bei DATEV."""
    s = zuordnung.Speicher(tmp_path / "bewegungen.sqlite")
    s.speichere({}, [(f, sha, betrag, "name") for f, sha, betrag in paare], DECKT)
    s.decke([(f, f"D-{f}", betrag, "betrag") for f, _, betrag in paare if f in gedeckt], DECKT)
    return s


def test_450_gedeckte_zahlung_nicht_im_paket_beleg_und_zuordnung_bleiben(tmp_path):
    """GIVEN die Zahlung Z-MUSTER ist durch eine DATEV-Datei gedeckt, später wird ein Archivbeleg derselben Zahlung
    zugeordnet WHEN das Quartalspaket entsteht THEN fehlt dieser Beleg im Stapel und ist nicht offen; Archiv und
    Zuordnung bleiben unverändert."""
    from belege import uebergaben

    cfg, shas, k = _bestand(tmp_path)
    grenzen = date(2026, 10, 1), date(2026, 12, 31)
    gebucht, offen, _ = uebergaben.bestand(k, *grenzen)
    doppel = gebucht[0]["sha256"]
    archiv = {p: p.read_bytes() for p in (tmp_path / "archiv").rglob("*") if p.is_file()}
    s = _paar_und_deckung(tmp_path, [("Z-MUSTER", doppel, 3000)], {"Z-MUSTER"})
    neu, neu_offen, _ = uebergaben.bestand(k, *grenzen)
    assert doppel not in {b["sha256"] for b in neu + neu_offen}
    assert len(neu) == len(gebucht) - 1 and len(neu_offen) == len(offen)
    assert _uebersicht(k)["kommt"]["buchungen"] == len(gebucht) - 1
    assert _echt(cfg) == 0
    assert doppel not in {z[0] for z in _abfrage(tmp_path, "SELECT sha256 FROM uebergabe_beleg")}
    assert {p: p.read_bytes() for p in archiv} == archiv
    assert ("Z-MUSTER", doppel) in s.lese()[1]


def test_450_ohne_deckung_bleibt_der_beleg_im_paket(tmp_path):
    """GIVEN ein Archivbeleg ist einer Zahlung zugeordnet, die nicht bei DATEV gedeckt ist WHEN gebaut wird
    THEN bleibt er im Paket (Gegenprobe)."""
    from belege import uebergaben

    _, _, k = _bestand(tmp_path)
    grenzen = date(2026, 10, 1), date(2026, 12, 31)
    gebucht, _, _ = uebergaben.bestand(k, *grenzen)
    _paar_und_deckung(tmp_path, [("Z-MUSTER", gebucht[0]["sha256"], 3000)], set())
    zuordnung.Speicher(tmp_path / "bewegungen.sqlite").decke([("Z-ANDERE", "D-ANDERE", 3000, "betrag")], DECKT)
    assert [b["sha256"] for b in uebergaben.bestand(k, *grenzen)[0]] == [b["sha256"] for b in gebucht]


def test_450_teils_gedeckt_bleibt_offen_mit_grund(tmp_path):
    """GIVEN ein Beleg ist zwei Zahlungen zugeordnet, nur eine davon bei DATEV gedeckt WHEN gebaut wird THEN kommt er
    nicht ins Paket, sondern steht offen mit Grund „teils bei DATEV gedeckt“."""
    from belege import uebergaben

    _, _, k = _bestand(tmp_path)
    grenzen = date(2026, 10, 1), date(2026, 12, 31)
    gebucht, _, _ = uebergaben.bestand(k, *grenzen)
    sha = gebucht[0]["sha256"]
    _paar_und_deckung(tmp_path, [("Z-TEIL-1", sha, 1500), ("Z-TEIL-2", sha, 1500)], {"Z-TEIL-1"})
    neu, neu_offen, _ = uebergaben.bestand(k, *grenzen)
    assert sha not in {b["sha256"] for b in neu}
    assert [o["grund"] for o in neu_offen if o["sha256"] == sha] == ["teils bei DATEV gedeckt"]


def test_450_schon_uebergeben_und_dann_gedeckt_steht_in_der_anleitung(tmp_path):
    """GIVEN ein Beleg ist schon übergeben, später zeigt sich seine Zahlung als bei DATEV gedeckt WHEN die
    Nachlieferung entsteht THEN nennt die Anleitung ihn als „bei DATEV gedeckt“ statt „nicht mehr in diesem Quartal“."""
    cfg, _, k = _bestand(tmp_path)
    assert _echt(cfg) == 0
    sha = _abfrage(tmp_path, "SELECT sha256 FROM uebergabe_beleg ORDER BY datum")[0][0]
    _paar_und_deckung(tmp_path, [("Z-MUSTER", sha, 3000)], {"Z-MUSTER"})
    assert zuordnung.Speicher(tmp_path / "bewegungen.sqlite").kein_beleg("Z-OFFEN", "Beitrag", "2027-01-11T09:00:00+00:00")
    _uebergib(k, "2026-4", datetime(2027, 1, 12, 9), probe=tmp_path / "probe")
    text = _anleitung(tmp_path / "probe")
    assert "; heute bei DATEV gedeckt" in text and "nicht mehr in diesem Quartal" not in text


def test_450_alter_speicher_ohne_deckungstabelle(tmp_path):
    """Ohne Tabelle `datev_deckung` (alter Stand) ändert sich nichts, und nichts wird angelegt."""
    _, _, _ = _bestand(tmp_path)
    assert zuordnung.lies_datev_doppel(tmp_path / "bewegungen.sqlite") == (set(), set())
    assert "datev_deckung" not in _tabellen(tmp_path / "bewegungen.sqlite")
    assert zuordnung.lies_datev_doppel(tmp_path / "fehlt.sqlite") == (set(), set())


# ==== #491: die Belege hinter den Zahlen und was schon bei DATEV liegt =================================================

def test_491_offene_belege_mit_grund_und_pruefbar(tmp_path):
    """GIVEN ein Beleg mit mehreren Steuersätzen und eine Kundengutschrift, beide ohne Entscheidung WHEN die Belege der
    Übergabe kommen THEN stehen genau sie da, mit Grund, prüfbar; die zwei unsicheren nicht (sie haben schon einen Weg)."""
    from belege import dienst
    from conftest import uebersicht_bestand

    k, shas = uebersicht_bestand(tmp_path)
    belege = dienst._offene_belege(k, "2026-4")
    assert [(b["sha256"], b["grund"], b["pruefbar"], b["betrag"]) for b in belege] == [
        (shas[5], "mehrere", True, 5000), (shas[6], "gutschrift", True, 1000)]


def test_491_entschiedener_beleg_ist_nicht_pruefbar(tmp_path):
    """GIVEN der Beleg mit mehreren Steuersätzen ist ohne Teile entschieden THEN steht er weiter da, aber ohne „Prüfen“."""
    from belege import buchungen, dienst
    from conftest import uebersicht_bestand

    k, shas = uebersicht_bestand(tmp_path)
    buchungen.Speicher(tmp_path / "buchungen.sqlite").entscheide(shas[5], 70001, 6805, None, "2026-12-22T08:00:00+00:00")
    assert [(b["grund"], b["pruefbar"]) for b in dienst._offene_belege(k, "2026-4") if b["sha256"] == shas[5]] == [
        ("mehrere", False)]


def test_491_datev_im_quartal(tmp_path):
    """GIVEN je eine gedeckte Ausgabe und Einnahme im Quartal und eine davor THEN zählen nur die im Quartal."""
    from belege import zuordnung
    from conftest import zahlung, zahlungen_anlegen

    pfad = tmp_path / "bewegungen.sqlite"
    assert zuordnung.lies_datev_quartal(pfad, "2026-10-01", "2026-12-31") == {"anzahl": 0, "einnahmen": 0, "ausgaben": 0}
    zahlungen_anlegen(pfad, [zahlung("D-1", "2026-10-02", -5000, "Beispiel GmbH", "R1"),
                             zahlung("D-2", "2026-12-31", 100000, "Beispiel AG", "R2"),
                             zahlung("D-3", "2026-09-30", -700, "Beispiel GmbH", "R3")])
    s = zuordnung.Speicher(pfad)
    for fid, betrag in (("D-1", 5000), ("D-2", 100000), ("D-3", 700)):
        assert s.decke_einzeln(fid, fid.ljust(64, "0"), betrag, "2026-12-22T08:00:00+00:00")
    assert zuordnung.lies_datev_quartal(pfad, "2026-10-01", "2026-12-31") == {
        "anzahl": 2, "einnahmen": 100000, "ausgaben": 5000}


def test_491_fremde_gruende_und_fehlende_felder(tmp_path, monkeypatch):
    """#492 hängt Zahlungs-Einträge an `offen`: unbekannter Grund wörtlich, `finom_id` geht mit, Fehlendes bricht nichts."""
    from belege import dienst, uebergaben
    from conftest import uebersicht_bestand

    k, shas = uebersicht_bestand(tmp_path)
    monkeypatch.setattr(uebergaben, "bestand", lambda *_: ([], [
        {"sha256": "a" * 64, "grund": "Etwas Neues"}, {"sha256": "c" * 64, "grund": "Buchung folgt"},
        {"sha256": "b" * 64, "grund": "Art unbekannt", "finom_id": "Z-1", "betrag": 1500, "datum": "2026-11-02",
         "dateiname": "x.pdf"}], []))
    belege = dienst._offene_belege(k, "2026-4")
    assert [(b["grund"], b.get("finom_id"), b["betrag"], b["pruefbar"]) for b in belege] == [
        ("art", "Z-1", 1500, False), ("Etwas Neues", None, None, False), ("folgt", None, None, False)]
