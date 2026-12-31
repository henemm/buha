"""Übergaben an das Steuerbüro (#108): Speicher `daten/uebergaben.sqlite`, Pakete in `daten/uebergaben/<JJJJ>-Q<n>_<lauf>`.

Jede echte Übergabe wird unveränderbar festgehalten (Trigger gegen UPDATE und DELETE): wann, welche Belege mit welchen
Konten, welche Zahlungen ohne Beleg. Weitere Übergaben eines Quartals sind Nachlieferungen mit nur dem, was noch nie
übergeben wurde; ein Beleg geht höchstens einmal ans Steuerbüro. Archiv, buchungen.sqlite und bewegungen.sqlite werden
nur gelesen.
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import shutil
import sqlite3
import zipfile
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

from . import archiv as archiv_mod
from . import buchungen, kurse, manifest, ohne_buchung, zuordnung
from .datev import paket
from .datev import quartal as quartal_mod
from .zuordnung import PROGRAMM, WARTEN

SPERRE = "BEGIN SELECT RAISE(ABORT, 'Übergaben sind unveränderbar'); END"
TABELLEN = (
    "CREATE TABLE IF NOT EXISTS uebergabe (nr INTEGER PRIMARY KEY, quartal TEXT NOT NULL, lauf INTEGER NOT NULL, "
    "art TEXT NOT NULL CHECK (art IN ('erst', 'nachlieferung')), zeitpunkt TEXT NOT NULL, ordner TEXT NOT NULL, "
    "pruefsumme TEXT NOT NULL, programm TEXT NOT NULL, UNIQUE (quartal, lauf))",
    "CREATE TABLE IF NOT EXISTS uebergabe_beleg (sha256 TEXT PRIMARY KEY, uebergabe INTEGER NOT NULL REFERENCES "
    "uebergabe(nr), personenkonto INTEGER, gegenkonto INTEGER, schluessel TEXT, betrag INTEGER, datum TEXT, "
    "rechnungsnummer TEXT, teile TEXT NOT NULL DEFAULT '[]', privat INTEGER NOT NULL DEFAULT 0)",
    "CREATE TABLE IF NOT EXISTS uebergabe_zahlung (finom_id TEXT PRIMARY KEY, uebergabe INTEGER NOT NULL REFERENCES "
    "uebergabe(nr), datum TEXT, betrag INTEGER, gegenpartei TEXT, zweck TEXT, grund TEXT)",
    "CREATE TABLE IF NOT EXISTS uebergabe_lieferant (nummer INTEGER PRIMARY KEY, uebergabe INTEGER NOT NULL REFERENCES "
    "uebergabe(nr), name TEXT NOT NULL)",  # #376: in der Anleitung genannte neue Kreditoren
) + tuple(f"CREATE TRIGGER IF NOT EXISTS {t}_kein_{w.lower()} BEFORE {w} ON {t} FOR EACH ROW {SPERRE}"
          for t in ("uebergabe", "uebergabe_beleg", "uebergabe_zahlung", "uebergabe_lieferant") for w in ("UPDATE", "DELETE")) + tuple(
    f"CREATE TRIGGER IF NOT EXISTS {t}_kein_ersetzen BEFORE INSERT ON {t} FOR EACH ROW WHEN EXISTS (SELECT 1 FROM {t} "
    f"WHERE {bedingung}) {SPERRE}" for t, bedingung in (  # INSERT OR REPLACE löst den DELETE-Trigger nicht aus
        ("uebergabe", "nr = NEW.nr OR (quartal = NEW.quartal AND lauf = NEW.lauf)"),
        ("uebergabe_beleg", "sha256 = NEW.sha256"), ("uebergabe_zahlung", "finom_id = NEW.finom_id"),
        ("uebergabe_lieferant", "nummer = NEW.nummer")))
BELEG = ("personenkonto", "gegenkonto", "schluessel", "betrag", "datum", "rechnungsnummer", "privat")
ZAHLUNG = ("datum", "betrag", "gegenpartei", "zweck", "grund")
UNKLAR_DATEV = "liegt bei DATEV, gehört nicht sicher zu einer Zahlung"  # #499: nie noch einmal ins Paket
TEILS_DATEV = "teils bei DATEV gedeckt"  # #450: Beleg mehrerer Zahlungen, nur ein Teil liegt schon bei DATEV


@dataclass
class Uebergabe:
    quartal: str  # JJJJ-Qn
    lauf: int
    art: str  # erst | nachlieferung
    ordner: Path
    anzahl_buchungen: int = 0
    anzahl_belege: int = 0
    anzahl_zahlungen: int = 0
    offen: list[dict] = field(default_factory=list)
    platzhalter: list[str] = field(default_factory=list)


def bestand(k, von, bis) -> tuple[list[dict], list[dict], list[dict]]:
    """(gebucht, offen, Zahlungen ohne Beleg) des Zeitraums, nur lesend."""
    daten = k.zustand_pfad.parent
    angaben = buchungen.lies_angaben(daten / "bewegungen.sqlite")
    arten = {s: a.art for s, a in angaben.items()}
    gezahlt = zuordnung.lies_euro(daten / "bewegungen.sqlite")  # #145: Summe der zugeordneten Zahlung
    euro = kurse.euro_je_beleg(daten / kurse.DATEI, angaben)  # #140: EZB-Betrag der Belege in fremder Währung
    gebucht, offen = buchungen.Speicher.lesend(daten / "buchungen.sqlite").gebuchte(von, bis, arten, euro, gezahlt)
    markiert = zuordnung.lies_kein_beleg(daten / "bewegungen.sqlite")  # #375: nie im Paket, nie offen
    gebucht, offen = ([b for b in liste if b["sha256"] not in markiert] for liste in (gebucht, offen))
    ganz, teils = zuordnung.lies_datev_doppel(daten / "bewegungen.sqlite")  # #450: Zahlung liegt schon bei DATEV
    unklar = zuordnung.lies_bei_datev(daten / "bewegungen.sqlite")[1] - ganz
    offen = [o for o in offen if o["sha256"] not in ganz] + [
        {**b, "grund": UNKLAR_DATEV if b["sha256"] in unklar else TEILS_DATEV} for b in gebucht if b["sha256"] in teils | unklar]
    gebucht = [b for b in gebucht if b["sha256"] not in ganz | teils | unklar]
    offen += _ohne_buchung(k, von, bis, {b["sha256"] for b in gebucht + offen})  # #492
    return gebucht, offen, zuordnung.lies_ohne_beleg(daten / "bewegungen.sqlite", von, bis)


def folgt_noch(offen: list[dict]) -> int:
    """#499: So viele offene Belege kündigt die Anleitung als Nachlieferung an; was schon bei DATEV liegt, folgt nie."""
    return sum(o["grund"] != UNKLAR_DATEV for o in offen)


def _ohne_buchung(k, von: date, bis: date, schon: set[str]) -> list[dict]:
    """#492: belegte Zahlungen ohne Buchung als offene Belege (jeder einmal), mit Zahltag und Betrag der Zahlung; `finom_id`
    nur, wo du etwas tun kannst (nicht bei „Buchung folgt“, das erledigt der nächste Lauf)."""
    zeilen = []
    for z in ohne_buchung.lies(k, von, bis):
        for b in z["belege"]:
            if b["sha256"] not in schon:
                schon.add(b["sha256"])
                zeilen.append({"sha256": b["sha256"], "datum": z["datum"], "betrag": abs(z["betrag"]), "grund": b["grund"],
                               **({} if b["grund"] == ohne_buchung.FOLGT else {"finom_id": z["finom_id"]})})
    namen = {e.sha256: e.dateiname for e in manifest.lese_index(k.index_pfad)} if zeilen else {}
    return [{**z, "dateiname": namen.get(z["sha256"], "")} for z in zeilen]


def _verbinde(pfad: Path | None) -> sqlite3.Connection:
    """Schreibend (Rechte 600, WAL); ohne Pfad ein leerer Speicher im Arbeitsspeicher (Probe ohne frühere Übergabe)."""
    if pfad is not None:
        pfad.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        pfad.touch(mode=0o600, exist_ok=True)
        os.chmod(pfad, 0o600)
    db = sqlite3.connect(pfad or ":memory:", isolation_level=None, timeout=WARTEN)
    db.row_factory = sqlite3.Row
    if pfad is not None:
        db.execute("PRAGMA journal_mode=WAL")
    for tabelle in TABELLEN:
        db.execute(tabelle)
    _spalte_nachruesten(db, "teile", "TEXT NOT NULL DEFAULT '[]'")
    _spalte_nachruesten(db, "privat", "INTEGER NOT NULL DEFAULT 0")  # #7
    return db


def _spalte_nachruesten(db: sqlite3.Connection, name: str, art: str) -> None:
    """#123, #7: Spalte `teile` bzw. `privat` in einem Speicher aus altem Stand nachrüsten (alte Zeilen: Vorgabewert); hat
    ein gleichzeitiger Start sie schon angelegt, ist nichts zu tun."""
    if name in {z[1] for z in db.execute("PRAGMA table_info(uebergabe_beleg)")}:
        return
    try:
        db.execute(f"ALTER TABLE uebergabe_beleg ADD COLUMN {name} {art}")
    except sqlite3.OperationalError as fehler:
        if "duplicate column" not in str(fehler):
            raise


def _paare(b: dict) -> list[tuple]:
    """#123: Teile eines Belegs als sortierte (Schlüssel, Bruttoteil in Cent, #8: Gegenkonto oder 0)."""
    return sorted((t["schluessel"], t["betrag"], t.get("gegenkonto") or 0) for t in b.get("teile") or [])


def _konto_teile(b: dict) -> bool:
    return any("gegenkonto" in t for t in b.get("teile") or [])


def _lesend(pfad: Path) -> sqlite3.Connection:
    if not pfad.is_file():
        return _verbinde(None)
    db = sqlite3.connect(f"{pfad.resolve().as_uri()}?mode=ro", uri=True, timeout=WARTEN)
    db.row_factory = sqlite3.Row
    return db


def _geaendert(db, quartal: str, gebucht: list[dict], offen: list[dict], markiert=frozenset(),
               gedeckt=frozenset()) -> list[tuple[dict, dict | str]]:
    """Übergebene Belege dieses Quartals, deren heutige Buchung von der Momentaufnahme abweicht oder fehlt (#375: auch,
    weil er inzwischen als „kein Beleg“ markiert ist; #450: oder seine Zahlung bei DATEV gedeckt ist)."""
    heute, offen = {g["sha256"]: g for g in gebucht}, {o["sha256"]: o for o in offen}
    aus = []
    for z in db.execute("SELECT b.* FROM uebergabe_beleg b JOIN uebergabe u ON u.nr = b.uebergabe WHERE u.quartal = ? "
                        "ORDER BY b.datum, b.sha256", (quartal,)):
        f, h = dict(z), heute.get(z["sha256"])
        f["teile"] = [{"schluessel": t[0], "betrag": t[1], **({"gegenkonto": t[2]} if len(t) > 2 else {})}
                      for t in json.loads(f.get("teile") or "[]")]  # alt: keine; #8: mit Gegenkonto
        if h is None:
            aus.append((f, f"offen ({offen[f['sha256']]['grund']})" if f["sha256"] in offen
                        else "kein Beleg" if f["sha256"] in markiert
                        else "bei DATEV gedeckt" if f["sha256"] in gedeckt else "nicht mehr in diesem Quartal"))
        elif any(h[s] != f[s] for s in BELEG[:5]) or bool(h["privat"]) != bool(f.get("privat")) or \
                ((f["teile"] or _konto_teile(h)) and _paare(f) != _paare(h)):  # #7: alter Speicher ohne Spalte privat: gilt als 0
            aus.append((f, h))
    return aus


def _neu(db, quartal: str, gebucht: list[dict], zahlungen: list[dict]) -> tuple[list, list, list]:
    """(neue Belege, neue Zahlungen, frühere Übergaben des Quartals als (Lauf, Zeitpunkt, Buchungen, Zahlungen))."""
    schon_b = {z[0] for z in db.execute("SELECT sha256 FROM uebergabe_beleg")}
    schon_z = {z[0] for z in db.execute("SELECT finom_id FROM uebergabe_zahlung")}
    frueher = [tuple(z) for z in db.execute(
        "SELECT lauf, zeitpunkt, (SELECT count(*) FROM uebergabe_beleg b WHERE b.uebergabe = u.nr), (SELECT count(*) "
        "FROM uebergabe_zahlung z WHERE z.uebergabe = u.nr) FROM uebergabe u WHERE quartal = ? ORDER BY lauf", (quartal,))]
    return ([g for g in gebucht if g["sha256"] not in schon_b], [z for z in zahlungen if z["finom_id"] not in schon_z],
            frueher)


def _neue_kreditoren(db, daten: Path) -> list[tuple[int, str]]:
    """#376: (Nummer, Name) der in BuHa angelegten Lieferanten, die nicht im Kontoblatt stehen und noch in keiner
    Übergabe genannt wurden, nach Nummer; alter Speicher ohne uebergabe_lieferant: noch nichts genannt."""
    schon = set()
    if db.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'uebergabe_lieferant'").fetchone():
        schon = {z[0] for z in db.execute("SELECT nummer FROM uebergabe_lieferant")}
    unbekannt = buchungen.Speicher.lesend(daten / "buchungen.sqlite").unbekannte_lieferanten()
    return sorted((n, name) for n, name in unbekannt.items() if n not in schon)


def _halte_fest(db, erg: Uebergabe, daten: Path, jetzt: datetime, belege: list[dict], zahlungen: list[dict],
                lieferanten: list[tuple[int, str]] = ()) -> None:
    summe = hashlib.sha256((erg.ordner / "Pruefsummen.txt").read_bytes()).hexdigest()
    nr = db.execute("INSERT INTO uebergabe (quartal, lauf, art, zeitpunkt, ordner, pruefsumme, programm) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)", (erg.quartal, erg.lauf, erg.art, jetzt.isoformat(timespec="seconds"),
                                                     erg.ordner.relative_to(daten).as_posix(), summe, PROGRAMM)).lastrowid
    db.executemany("INSERT INTO uebergabe_lieferant (nummer, uebergabe, name) VALUES (?, ?, ?)",
                   [(n, nr, name) for n, name in lieferanten])  # #376
    db.executemany(f"INSERT INTO uebergabe_beleg (sha256, uebergabe, {', '.join(BELEG)}, teile) "
                   f"VALUES (?, ?{', ?' * len(BELEG)}, ?)", [(b["sha256"], nr, *(b.get(s, 0) if s == "privat" else b[s] for s in BELEG),
                     json.dumps([[t["schluessel"], t["betrag"], *([t["gegenkonto"]] if "gegenkonto" in t else [])]
                                 for t in b.get("teile") or []])) for b in belege])
    db.executemany(f"INSERT INTO uebergabe_zahlung (finom_id, uebergabe, {', '.join(ZAHLUNG)}) "
                   f"VALUES (?, ?{', ?' * len(ZAHLUNG)})", [(z["finom_id"], nr, *(z[s] for s in ZAHLUNG)) for z in zahlungen])


def uebergib(k, quartal: str, jetzt: datetime, probe: Path | None = None) -> Uebergabe | None:
    """Übergabe des Quartals (`2026-4`): nur, was noch nie übergeben wurde; None, wenn nichts Neues da ist. Mit `probe`
    landet das Paket im angegebenen neuen Ordner, und nichts wird festgehalten. Scheitert etwas nach dem Anlegen des Ordners,
    wird genau dieser Ordner entfernt und nichts eingetragen."""
    von, bis = quartal_mod.grenzen(quartal)
    gebucht, offen, zahlungen = bestand(k, von, bis)
    daten, name = k.zustand_pfad.parent, f"{von.year}-Q{(von.month + 2) // 3}"
    db = _lesend(daten / "uebergaben.sqlite") if probe else _verbinde(daten / "uebergaben.sqlite")
    try:
        if not probe:
            db.execute("BEGIN IMMEDIATE")
        neu_b, neu_z, frueher = _neu(db, name, gebucht, zahlungen)
        if not neu_b and not neu_z:
            return None
        lauf = len(frueher) + 1
        ordner = Path(probe) if probe else daten / "uebergaben" / f"{name}_{lauf}"
        if ordner.exists():
            raise FileExistsError(f"Ordner {ordner} gibt es schon; nichts überschrieben, nichts festgehalten")
        begleit = paket.Begleit(lauf=lauf, frueher=frueher, offen=folgt_noch(offen), probe=bool(probe),
                                geaendert=_geaendert(db, name, gebucht, offen,
                                                     zuordnung.lies_kein_beleg(daten / "bewegungen.sqlite"),
                                                     zuordnung.lies_datev_doppel(daten / "bewegungen.sqlite")[0]),
                                lieferanten=_neue_kreditoren(db, daten))
        posten = paket.posten_aus_buchungen(neu_b, archiv_mod.oeffne(k),
                                           k.datev.verrechnungskonto or paket.PLATZHALTER_VERRECHNUNG,
                                           kursdifferenz=k.datev.kursdifferenzkonto)
        if not probe:
            ordner.parent.mkdir(mode=0o700, exist_ok=True)
        ordner.mkdir(mode=0o700, parents=True)  # FileExistsError, wenn ihn inzwischen jemand anders angelegt hat
        try:  # ab hier ist der Ordner von diesem Lauf und wird bei einem Fehler wieder entfernt
            erg = paket.erzeuge_aus_posten(posten, von, bis, f"Quartal {(von.month + 2) // 3}/{von.year}", ordner,
                                           k.datev, jetzt, zahlungen=neu_z, begleit=begleit)
            ueb = Uebergabe(name, lauf, "erst" if lauf == 1 else "nachlieferung", ordner, erg.anzahl_buchungen,
                            erg.anzahl_belege, len(neu_z), offen, erg.platzhalter)
            if not probe:
                _halte_fest(db, ueb, daten, jetzt, neu_b, neu_z, begleit.lieferanten)
                db.execute("COMMIT")
        except BaseException:
            shutil.rmtree(ordner, ignore_errors=True)
            raise
        return ueb
    finally:
        if db.in_transaction:
            db.execute("ROLLBACK")
        db.close()


def quartale(ab: str | None, heute: date) -> tuple[list[str], str]:
    """#109: Quartale „JJJJ-n“ vom Quartal des Startdatums `ab` (ohne: nur das laufende) bis zum laufenden, älteste zuerst,
    und das vorgewählte: das Vorquartal, wenn es in der Liste steht, sonst das laufende."""
    def nr(d: date) -> int:
        return d.year * 4 + (d.month - 1) // 3
    bis = nr(heute)
    von = min(nr(date.fromisoformat(ab)), bis) if ab else bis
    liste = [f"{i // 4}-{i % 4 + 1}" for i in range(von, bis + 1)]
    return liste, liste[-2] if len(liste) > 1 else liste[-1]


def uebersicht(k, quartal: str, bis_zahlungen: str) -> dict:
    """#109: was das nächste Paket des Quartals enthielte (`kommt`, wie `uebergib` nur nie Übergebenes) und was noch offen
    ist; Beträge in Cent. Offene Zahlungen wie die Aufgabenliste: ab `[zuordnung] ab`, bis `bis_zahlungen` (JJJJ-MM-TT).
    Nur lesend, legt nichts an; fehlt buchungen.sqlite, sind die Buchungszahlen 0."""
    von, bis = quartal_mod.grenzen(quartal)
    daten = k.zustand_pfad.parent
    try:
        gebucht, offen, zahlungen = bestand(k, von, bis)
    except FileNotFoundError:
        gebucht, offen, zahlungen = [], [], zuordnung.lies_ohne_beleg(daten / "bewegungen.sqlite", von, bis)
    db = _lesend(daten / "uebergaben.sqlite")
    try:
        neu_b, neu_z, _ = _neu(db, f"{von.year}-Q{(von.month + 2) // 3}", gebucht, zahlungen)
    finally:
        db.close()
    offene_z = zuordnung.lies_offene_zahlungen(daten / "bewegungen.sqlite", max(von.isoformat(), k.zuordnung_ab),
                                               min(bis.isoformat(), bis_zahlungen)) if k.zuordnung_ab else []
    gruende = [o["grund"] for o in offen]
    return {"kommt": {"buchungen": len(neu_b), "geprueft": sum(b["geprueft"] for b in neu_b), "zahlungen": len(neu_z),
                      "ausgaben": sum(-b["betrag"] if b.get("gutschrift") else b["betrag"] for b in neu_b
                                      if b["personenkonto"] in buchungen.KREDITOREN),  # #4: Gutschrift mindert
                      "einnahmen": sum(b["betrag"] for b in neu_b if b["personenkonto"] in buchungen.DEBITOREN)},
            "offen": {"pruefen": gruende.count("unsicher"), "zahlungen": len(offene_z),
                      "mehrere": gruende.count("mehrere Steuersätze"),
                      "andere": len(gruende) - gruende.count("unsicher") - gruende.count("mehrere Steuersätze")}}


class Abweichung(Exception):
    """#110: Der Ordner einer Übergabe passt nicht mehr zu ihren Prüfsummen (oder fehlt); es wird nichts gesendet."""


def liste(k) -> list[dict]:
    """#110: alle festgehaltenen Übergaben aller Quartale, neueste zuerst; nur lesend, ohne uebergaben.sqlite leer."""
    db = _lesend(k.zustand_pfad.parent / "uebergaben.sqlite")
    try:
        zeilen = db.execute(
            "SELECT nr, quartal, art, zeitpunkt, (SELECT count(*) FROM uebergabe_beleg b WHERE b.uebergabe = u.nr), "
            "(SELECT count(*) FROM uebergabe_zahlung z WHERE z.uebergabe = u.nr) FROM uebergabe u ORDER BY nr DESC").fetchall()
    finally:
        db.close()
    return [{"nr": nr, "quartal": f"{q[:4]}-{q[6:]}", "jahr": int(q[:4]), "quartal_nr": int(q[6:]), "art": art,
             "zeitpunkt": zeit, "buchungen": b, "zahlungen": z} for nr, q, art, zeit, b, z in zeilen]


def nummer(k, ueb: Uebergabe) -> int:
    """#110: Nummer der eben festgehaltenen Übergabe `ueb` (Quartal und Lauf sind eindeutig)."""
    db = _lesend(k.zustand_pfad.parent / "uebergaben.sqlite")
    try:
        return db.execute("SELECT nr FROM uebergabe WHERE quartal = ? AND lauf = ?", (ueb.quartal, ueb.lauf)).fetchone()[0]
    finally:
        db.close()


def _gepruefte_dateien(ordner: Path, pruefsumme: str) -> list[tuple[str, bytes]]:
    """(Name, Inhalt) in der Reihenfolge von Pruefsummen.txt, dann Pruefsummen.txt selbst; Abweichung, wenn deren SHA-256
    nicht der gespeicherte ist, eine genannte Datei fehlt oder abweicht oder eine weitere Datei im Ordner liegt."""
    try:
        summen = (ordner / "Pruefsummen.txt").read_bytes()
        if hashlib.sha256(summen).hexdigest() != pruefsumme:
            raise Abweichung("Pruefsummen.txt")
        dateien = []
        for zeile in summen.decode("utf-8").splitlines():
            sha, name = zeile.split("  ", 1)
            inhalt = (ordner / name).read_bytes()
            if hashlib.sha256(inhalt).hexdigest() != sha:
                raise Abweichung(name)
            dateien.append((name, inhalt))
        dateien.append(("Pruefsummen.txt", summen))
        vorhanden = {p.relative_to(ordner).as_posix() for p in ordner.rglob("*") if not p.is_dir()}
    except (OSError, ValueError) as ex:
        raise Abweichung(str(ex)) from ex
    if vorhanden != {name for name, _ in dateien}:
        raise Abweichung("weitere oder fehlende Dateien")
    return dateien


def paket_zip(k, nr: int) -> tuple[str, bytes]:
    """#110: (Dateiname, ZIP) der Übergabe `nr`: Ordner als oberste Ebene, Dateien unverändert (ZIP_STORED), feste
    Zeitstempel aus dem Zeitpunkt der Übergabe, also jedes Mal Byte für Byte gleich. Nur lesend; KeyError bei unbekannter
    Nummer, Abweichung, wenn der Ordner nicht unter daten/uebergaben/ liegt oder nicht zu den Prüfsummen passt."""
    daten = k.zustand_pfad.parent
    db = _lesend(daten / "uebergaben.sqlite")
    try:
        z = db.execute("SELECT ordner, pruefsumme, zeitpunkt FROM uebergabe WHERE nr = ?", (nr,)).fetchone()
    finally:
        db.close()
    if z is None:
        raise KeyError(nr)
    ordner = (daten / z["ordner"]).resolve()
    if ordner.parent != (daten / "uebergaben").resolve() or not ordner.is_dir():
        raise Abweichung("Ordner")
    zeit = datetime.fromisoformat(z["zeitpunkt"]).timetuple()[:6]
    puffer = io.BytesIO()
    with zipfile.ZipFile(puffer, "w", zipfile.ZIP_STORED) as zf:
        for name, inhalt in _gepruefte_dateien(ordner, z["pruefsumme"]):
            info = zipfile.ZipInfo(f"{ordner.name}/{name}", zeit)
            info.external_attr = 0o600 << 16
            zf.writestr(info, inhalt)
    return f"Uebergabe_{ordner.name}.zip", puffer.getvalue()
