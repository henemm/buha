"""Buchungsvorschläge (#96): Speicher `daten/buchungen.sqlite`, neben `bewegungen.sqlite`.

`vorschlag`: offene Vorschläge werden bei jedem Lauf neu berechnet und ersetzt, entschiedene bleiben. `entscheidung` und
`regel` werden nur ergänzt, nie geändert oder gelöscht; je Personenkonto gilt die jüngste Regel. `konto_name` wird bei jedem
Lauf aus dem Kontoblatt erneuert; `lieferant_neu` (#374: in BuHa angelegte Lieferanten) wird nur ergänzt. `beleg_text` ist ein jederzeit neu erzeugbarer Zwischenstand. Der Dienst schreibt nur über
`entscheide`; #459: `gespraech` nur über `sage` (nur einfügen).
"""
from __future__ import annotations

import json
import os
import re
import sqlite3
import unicodedata
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from . import hinweis as hinweis_regel
from .kontierung import MEHRERE, SCHLUESSEL_SATZ, namensschluessel
from .texte_de import GRUENDE, STEUER, steuer_text
from .zuordnung import PROGRAMM, WARTEN, _aus_json

TABELLEN = (
    "CREATE TABLE IF NOT EXISTS vorschlag (sha256 TEXT PRIMARY KEY, konto INTEGER, gegenkonto INTEGER, schluessel TEXT, "
    "saetze TEXT NOT NULL, stufe TEXT NOT NULL, stufe_grund TEXT NOT NULL, gruende TEXT NOT NULL, betrag INTEGER, datum TEXT, "
    "rechnungsnummer TEXT, dateiname TEXT NOT NULL, format TEXT NOT NULL, zeitpunkt TEXT NOT NULL, programm TEXT NOT NULL, "
    "teile TEXT NOT NULL DEFAULT '[]')",
    "CREATE TABLE IF NOT EXISTS entscheidung (sha256 TEXT PRIMARY KEY, art TEXT NOT NULL, konto INTEGER NOT NULL, "
    "gegenkonto INTEGER NOT NULL, schluessel TEXT, zeitpunkt TEXT NOT NULL, teile TEXT NOT NULL DEFAULT '[]', hinweis TEXT)",
    "CREATE TABLE IF NOT EXISTS regel (konto INTEGER NOT NULL, gegenkonto INTEGER NOT NULL, schluessel TEXT, "
    "zeitpunkt TEXT NOT NULL, sha256 TEXT NOT NULL)",
    "CREATE TABLE IF NOT EXISTS konto_name (nummer INTEGER NOT NULL, name TEXT NOT NULL, art TEXT NOT NULL, "
    "PRIMARY KEY (nummer, art))",
    "CREATE TABLE IF NOT EXISTS lieferant_neu (nummer INTEGER PRIMARY KEY, name TEXT NOT NULL, zeitpunkt TEXT NOT NULL, "
    "sha256 TEXT NOT NULL)",
    "CREATE TABLE IF NOT EXISTS beleg_text (sha256 TEXT PRIMARY KEY, text TEXT NOT NULL, programm TEXT NOT NULL)",
    "CREATE TABLE IF NOT EXISTS bezahlung (sha256 TEXT NOT NULL, privat INTEGER NOT NULL CHECK (privat IN (0, 1)), "
    "zeitpunkt TEXT NOT NULL)",  # #7: „privat bezahlt“ am Beleg, nur ergänzend, die jüngste Zeile gilt
    "CREATE TABLE IF NOT EXISTS gespraech (sha256 TEXT NOT NULL, rolle TEXT NOT NULL, text TEXT NOT NULL, vorschlag TEXT, "
    "zeitpunkt TEXT NOT NULL, modell TEXT)")  # #459: Gespräch mit Claude je Beleg, nur einfügen (ADR-0048)
ROLLEN = ("betreiber", "claude", "gebucht", "fehler")  # #459: wer im Gespräch spricht
SATZ_JE_SCHLUESSEL = {k: s for s, k in SCHLUESSEL_SATZ.items()}  # #3: "402" -> 7 %
KREDITOREN, DEBITOREN = range(70000, 100000), range(10000, 20000)  # #23: Personenkonten im Quartalspaket
NEUE_KREDITOREN = range(70000, 80000)  # #374: Nummernkreis für in BuHa angelegte Lieferanten
NAME_LAENGE = 50  # #374: so lang ist eine Kontobeschriftung bei DATEV höchstens
FELDER = ("sha256", "konto", "gegenkonto", "schluessel", "saetze", "stufe", "stufe_grund", "gruende", "betrag", "datum",
          "rechnungsnummer", "dateiname", "format", "zeitpunkt", "programm", "teile")


def lies_angaben(pfad: Path) -> dict:
    """Zwischenstand `beleg_angaben` von `zuordnen`, nur lesend; fehlt die Datei oder Tabelle: leer."""
    if not pfad.exists():
        return {}
    db = sqlite3.connect(f"{pfad.resolve().as_uri()}?mode=ro", uri=True, timeout=WARTEN)
    try:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'beleg_angaben'").fetchone():
            return {}
        zeilen = db.execute("SELECT sha256, angaben FROM beleg_angaben").fetchall()  # #446: jüngster Stand, bis der Lauf neu liest
    finally:
        db.close()
    angaben = {}
    for sha, text in zeilen:
        try:
            angaben[sha] = _aus_json(text)
        except Exception:  # beschädigter Zwischenstand: wie fehlend
            pass
    return angaben


FREMD_OHNE_EURO = "Fremdwährung ohne Euro-Betrag"  # #145
FREMD_OHNE_KURS = "Fremdwährung ohne Kurs"  # #140


def _in_euro(w: dict, euro: int) -> None:
    """#145: Paketbetrag = Euro-Betrag, Teile anteilig in ganzen Cent (gerundet), Rest auf den letzten Teil."""
    summe, rest = sum(t["betrag"] for t in w.get("teile", [])), euro
    for t in w.get("teile", [])[:-1]:
        t["betrag"] = (2 * t["betrag"] * euro + summe) // (2 * max(summe, 1))
        rest -= t["betrag"]
    if w.get("teile"):
        w["teile"][-1]["betrag"] = rest
    for t in w.get("teile", []):
        t.pop("steuer", None)  # #3: Steuer laut Beleg gilt für den Originalbetrag; DATEV rechnet selbst
    w["betrag"] = euro


def _in_fremd(w: dict, euro: int | None, gezahlt: int | None) -> str | None:
    """#140: Paketbetrag = EZB-Betrag, kursdifferenz = Zahlung − EZB-Betrag in Cent; sonst der Grund, warum offen."""
    if euro is None or gezahlt is None:
        w["betrag"] = None
        return FREMD_OHNE_KURS if euro is None else FREMD_OHNE_EURO
    _in_euro(w, euro)
    w["kursdifferenz"] = gezahlt - euro
    return None


def _offen_grund(z, w: dict, art: str | None, fremd: str | None = None) -> str | None:
    """#23: Warum ein Vorschlag nicht ins Quartalspaket gehört; None, wenn er als gebucht gilt."""
    if z["datum"] is None:
        return "ohne Datum"
    if z["schluessel"] == MEHRERE and not w.get("teile"):
        return "mehrere Steuersätze"
    if z["e_sha"] is None and z["stufe"] not in ("sicher", "wahrscheinlich"):
        return "unsicher"
    if w["betrag"] is None and z["betrag"] is not None:
        return fremd or FREMD_OHNE_EURO
    if w["betrag"] is None or w["betrag"] <= 0:
        return "ohne Betrag"
    if w["personenkonto"] is None or w["gegenkonto"] is None:
        return "ohne Konto"
    if w["personenkonto"] not in KREDITOREN and w["personenkonto"] not in DEBITOREN:
        return "weder Kreditor noch Debitor"
    if art == "gutschrift":  # #4: Lieferanten-Gutschrift wird gegengebucht, Kundengutschrift bleibt offen
        return None if w["personenkonto"] in KREDITOREN else "Gutschrift an Kunden"
    return None if art == "rechnung" else "Art unbekannt"


def zeile(e, a, v, stufe: str, grund: str, jetzt: str) -> tuple:
    """Eine Zeile für `vorschlag` aus Index-Eintrag, Angaben, Vorschlag und Stufe."""
    betrag = int(abs(a.brutto) * 100) if a.brutto is not None else None
    return (e.sha256, v.konto, v.gegenkonto, v.schluessel, json.dumps([str(s) for s in v.saetze]), stufe, grund,
            json.dumps(v.gruende, ensure_ascii=False), betrag, a.datum or a.leistungsdatum, a.rechnungsnummer,
            e.dateiname, e.format, jetzt, PROGRAMM, json.dumps(v.teile))


def _spalte_teile(db: sqlite3.Connection, tabelle: str = "vorschlag") -> None:
    """#98, #3: Spalte `teile` in einer Datenbank aus altem Stand nachrüsten (`vorschlag`, `entscheidung`); hat ein
    gleichzeitiger Start sie schon angelegt, ist nichts zu tun."""
    if "teile" in {z[1] for z in db.execute(f"PRAGMA table_info({tabelle})")}:
        return
    try:
        db.execute(f"ALTER TABLE {tabelle} ADD COLUMN teile TEXT NOT NULL DEFAULT '[]'")
    except sqlite3.OperationalError as fehler:
        if "duplicate column" not in str(fehler):
            raise


def _privat_stand(db: sqlite3.Connection) -> dict[str, int]:
    """#7: je Beleg die jüngste Markierung „privat bezahlt“; ohne Tabelle (alter Stand) leer."""
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'bezahlung'").fetchone():
        return {}
    return {z[0]: z[1] for z in db.execute("SELECT sha256, privat FROM bezahlung ORDER BY rowid")}


class LieferantVorhanden(ValueError):
    """#374: Den Namen trägt schon ein Lieferant (`nummer`, `name`); angelegt wurde nichts."""

    def __init__(self, nummer: int, name: str):
        super().__init__("Lieferant gibt es schon")
        self.nummer, self.name = nummer, name


def _neue_lieferanten(db: sqlite3.Connection) -> dict[tuple, str]:
    """#374: in BuHa angelegte Lieferanten; ohne Tabelle (alter Stand) leer."""
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'lieferant_neu'").fetchone():
        return {}
    return {(z[0], "lieferant"): z[1] for z in db.execute("SELECT nummer, name FROM lieferant_neu")}


def _gepruefter_name(name) -> str:
    """#374: Leerraum vereinheitlicht, höchstens `NAME_LAENGE` Zeichen, mindestens ein Buchstabe oder eine Ziffer."""
    name = " ".join(name.split()) if isinstance(name, str) else ""
    if len(name) > NAME_LAENGE or not re.search(r"[^\W_]", name):
        raise ValueError("Name des Lieferanten ungültig")
    return name


def _freie_nummer(db: sqlite3.Connection, namen: dict[tuple, str]) -> int:
    """#374: höchste vergebene Kreditornummer plus 1, am Ende des Nummernkreises die kleinste Lücke. Vergeben ist auch, was
    nur noch in Vorschlägen, Entscheidungen oder Regeln steht."""
    vergeben = {n for n, art in namen if art == "lieferant"} | {z[0] for z in db.execute(
        "SELECT konto FROM vorschlag UNION SELECT konto FROM entscheidung UNION SELECT konto FROM regel")}
    vergeben &= set(NEUE_KREDITOREN)
    naechste = max(vergeben, default=NEUE_KREDITOREN.start - 1) + 1
    if naechste not in NEUE_KREDITOREN:
        naechste = next((n for n in NEUE_KREDITOREN if n not in vergeben), None)
    if naechste is None:
        raise ValueError("Keine Kreditornummer frei")
    return naechste


def _lege_lieferant_an(db: sqlite3.Connection, namen: dict[tuple, str], name, sha256: str, jetzt: str) -> int:
    """#374: neuen Lieferanten in der offenen Transaktion eintragen (auch in `namen`) und seine Nummer liefern. Trägt ein
    Kreditor schon den Namen (ohne Groß-/Kleinschreibung und Rechtsform): LieferantVorhanden."""
    name = _gepruefter_name(name)
    gleich = [n for (n, art), x in namen.items()
              if art == "lieferant" and n in KREDITOREN and namensschluessel(x) == namensschluessel(name)]
    if gleich:
        raise LieferantVorhanden(min(gleich), namen[(min(gleich), "lieferant")])
    nummer = _freie_nummer(db, namen)
    db.execute("INSERT INTO lieferant_neu (nummer, name, zeitpunkt, sha256) VALUES (?, ?, ?, ?)", (nummer, name, jetzt, sha256))
    namen[(nummer, "lieferant")] = name
    return nummer


def _spalte_hinweis(db: sqlite3.Connection) -> None:
    """#15: Spalte `entscheidung.hinweis` nachrüsten wie `teile`; schon da (auch durch einen gleichzeitigen Start): nichts."""
    if "hinweis" in {z[1] for z in db.execute("PRAGMA table_info(entscheidung)")}:
        return
    try:
        db.execute("ALTER TABLE entscheidung ADD COLUMN hinweis TEXT")
    except sqlite3.OperationalError as fehler:
        if "duplicate column" not in str(fehler):
            raise


def _gepruefter_hinweis(hinweis) -> str | None:
    """#15: getrimmt, höchstens 80 Zeichen; leer oder None: keiner; kein Text oder zu lang: ValueError."""
    if hinweis is None:
        return None
    if not isinstance(hinweis, str) or len(hinweis.strip()) > hinweis_regel.MAX_LAENGE:
        raise ValueError("Hinweis ungültig")
    return hinweis.strip() or None


ABWEICHUNG_CENT = 10  # #3: so weit darf die Steuer laut Beleg von der berechneten abweichen


def berechnete_steuer(betrag: int, satz: Decimal) -> int:
    """#3: Steuer im Brutto `betrag` (Cent) bei `satz` Prozent, kaufmännisch auf den Cent gerundet."""
    return int((Decimal(betrag) * satz / (100 + satz)).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def _ganz_cent(wert) -> bool:
    return isinstance(wert, int) and not isinstance(wert, bool)


def _konto_teile(teile) -> bool:
    """#8: Teile mit je eigenem Gegenkonto erkennt man daran, dass ein Eintrag `gegenkonto` enthält."""
    return isinstance(teile, list) and any(isinstance(t, dict) and "gegenkonto" in t for t in teile)


def _pruefe_konto_teile(teile: list[dict], mehrere: bool, betrag: int | None, namen: dict) -> None:
    """#8: ValueError, wenn die Gegenkonto-Teile nicht zum Beleg passen (docs/specs/fast/beleg-gegenkonten-aufteilen.md)."""
    if mehrere or betrag is None or len(teile) < 2:
        raise ValueError("Gegenkonto-Teile nur bei einem Steuersatz mit bekanntem Betrag und mindestens zwei Teilen")
    if not all(isinstance(t, dict) and set(t) == {"gegenkonto", "betrag"} for t in teile):
        raise ValueError("Gegenkonto-Teile haben nur Gegenkonto und Betrag")
    konten = [t["gegenkonto"] for t in teile]
    if not all(_ganz_cent(k) and (k, "gegenkonto") in namen for k in konten) or len(set(konten)) != len(konten):
        raise ValueError("Gegenkonto der Teile ungültig oder doppelt")
    if not all(_ganz_cent(t["betrag"]) and t["betrag"] > 0 for t in teile) or sum(t["betrag"] for t in teile) != betrag:
        raise ValueError("Beträge der Teile ungültig oder Summe falsch")


def _pruefe_teile(teile: list[dict], mehrere: bool, betrag: int | None) -> None:
    """#3: ValueError, wenn die Teile nicht zum Beleg passen (Regeln: docs/specs/fast/steuer-aufteilen-speicher.md)."""
    if not mehrere or betrag is None or not isinstance(teile, list) or not teile:
        raise ValueError("Teile nur bei mehreren Steuersätzen mit bekanntem Betrag")
    schluessel = [t.get("schluessel") if isinstance(t, dict) else None for t in teile]
    if not all(isinstance(s, str) for s in schluessel) or len(set(schluessel)) != len(schluessel) or \
            any(s not in SATZ_JE_SCHLUESSEL for s in schluessel):
        raise ValueError("Schlüssel der Teile ungültig oder doppelt")
    if not all(_ganz_cent(t.get("betrag")) and t["betrag"] > 0 and _ganz_cent(t.get("steuer")) for t in teile) or \
            sum(t["betrag"] for t in teile) != betrag:
        raise ValueError("Beträge der Teile ungültig oder Summe falsch")
    for t in teile:
        satz = SATZ_JE_SCHLUESSEL[t["schluessel"]]
        soll = berechnete_steuer(t["betrag"], satz)
        if t["steuer"] < 0 or (satz == 0 and t["steuer"] != 0) or abs(t["steuer"] - soll) > ABWEICHUNG_CENT:
            raise ValueError("Steuer des Teils ungültig")


def _sortiername(name: str) -> str:
    """#372: Schlüssel für die alphabetische Lieferantenliste: ohne Unterschied von Groß-/Kleinschreibung, Umlaute wie
    ihr Grundbuchstabe (ä wie a, ß wie ss), unabhängig von der Spracheinstellung des Rechners; Ziffern vor Buchstaben."""
    zerlegt = unicodedata.normalize("NFKD", name.casefold())
    return "".join(c for c in zerlegt if not unicodedata.combining(c))

class Speicher:
    def __init__(self, pfad: Path):
        pfad.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        pfad.touch(mode=0o600, exist_ok=True)
        os.chmod(pfad, 0o600)
        self.pfad = pfad

    @classmethod
    def lesend(cls, pfad: Path) -> Speicher:
        """#23: nur zum Lesen (`gebuchte`): ändert weder Datei noch Rechte, legt kein Schema an; fehlt sie: FileNotFoundError."""
        if not pfad.is_file():
            raise FileNotFoundError(f"{pfad} fehlt; zuerst `belege kontieren` laufen lassen")
        s = cls.__new__(cls)
        s.pfad = pfad
        return s

    def _verbinde(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.pfad, isolation_level=None, timeout=WARTEN)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA journal_mode=WAL")
        for tabelle in TABELLEN:
            db.execute(tabelle)
        _spalte_teile(db)
        _spalte_teile(db, "entscheidung")
        _spalte_hinweis(db)
        return db

    def lese(self) -> tuple[dict[str, str], dict[int, tuple], dict[str, tuple], dict[int, str]]:
        """(Belegtexte der laufenden Version, jüngste Regel je Personenkonto, Entscheidungen je Beleg (Konto,
        Gegenkonto, Schlüssel, Zeitpunkt), Zeitpunkt der jüngsten Regel je Personenkonto)."""
        db = self._verbinde()
        try:
            texte = {z[0]: z[1] for z in db.execute("SELECT sha256, text FROM beleg_text WHERE programm = ?", (PROGRAMM,))}
            vorgaben = {z[0]: (z[1], z[2]) for z in db.execute(
                "SELECT konto, gegenkonto, schluessel FROM regel ORDER BY zeitpunkt, rowid")}
            entscheidungen = {z[0]: tuple(z[1:]) for z in db.execute(
                "SELECT sha256, konto, gegenkonto, schluessel, zeitpunkt FROM entscheidung ORDER BY zeitpunkt, rowid")}
            regelzeiten = {z[0]: z[1] for z in db.execute("SELECT konto, zeitpunkt FROM regel ORDER BY zeitpunkt, rowid")}
        finally:
            db.close()
        return texte, vorgaben, entscheidungen, regelzeiten

    def speichere(self, zeilen: list[tuple], texte: dict[str, str], namen: list[tuple], bar: list[str] = (),
                  jetzt: str = "") -> None:
        """In einer Transaktion: offene Vorschläge ersetzen, neue Belegtexte, Kontonamen erneuern; #9: erkannte Barbelege
        als „privat bezahlt“ markieren, nur ohne Entscheidung und ohne bisherige Markierung (nie überschreiben)."""
        db = self._verbinde()
        try:
            db.execute("BEGIN IMMEDIATE")
            db.execute("DELETE FROM vorschlag WHERE sha256 NOT IN (SELECT sha256 FROM entscheidung)")
            db.executemany(f"INSERT OR IGNORE INTO vorschlag ({', '.join(FELDER)}) VALUES ({', '.join('?' * len(FELDER))})",
                           zeilen)
            db.executemany("INSERT OR REPLACE INTO beleg_text (sha256, text, programm) VALUES (?, ?, ?)",
                           [(s, t, PROGRAMM) for s, t in texte.items()])
            db.execute("DELETE FROM konto_name")
            db.executemany("INSERT INTO konto_name (nummer, name, art) VALUES (?, ?, ?)", namen)
            db.executemany("INSERT INTO bezahlung (sha256, privat, zeitpunkt) SELECT ?1, 1, ?2 WHERE NOT EXISTS "
                           "(SELECT 1 FROM bezahlung WHERE sha256 = ?1) AND NOT EXISTS "
                           "(SELECT 1 FROM entscheidung WHERE sha256 = ?1)", [(s, jetzt) for s in bar])
            db.execute("COMMIT")
        finally:
            db.close()

    def _namen(self, db) -> dict[tuple, str]:
        """Kontonamen aus dem Kontoblatt, dazu die in BuHa angelegten Lieferanten (#374); das Kontoblatt geht vor."""
        return _neue_lieferanten(db) | {(z["nummer"], z["art"]): z["name"]
                                        for z in db.execute("SELECT nummer, name, art FROM konto_name")}

    def neue_lieferanten(self) -> dict[int, str]:
        """#374: Nummer → Name der in BuHa angelegten Lieferanten."""
        db = self._verbinde()
        try:
            return {n: name for (n, _), name in _neue_lieferanten(db).items()}
        finally:
            db.close()

    def unbekannte_lieferanten(self) -> dict[int, str]:
        """#376: Nummer → Name der in BuHa angelegten Lieferanten, die nicht als Lieferant im Kontoblatt stehen; nur lesend,
        ohne `lieferant_neu` (alter Stand) leer."""
        db = sqlite3.connect(f"{self.pfad.resolve().as_uri()}?mode=ro", uri=True, timeout=WARTEN)
        try:
            neu = _neue_lieferanten(db)
            if not neu:
                return {}
            bekannt = {z[0] for z in db.execute("SELECT nummer FROM konto_name WHERE art = 'lieferant'")}
            return {n: name for (n, _), name in neu.items() if n not in bekannt}
        finally:
            db.close()

    def angelegt(self, sha256: str) -> dict | None:
        """#374: der Lieferant, der mit der Entscheidung zu diesem Beleg angelegt wurde ({nummer, name}), sonst None."""
        db = self._verbinde()
        try:
            z = db.execute("SELECT nummer, name FROM lieferant_neu WHERE sha256 = ?", (sha256,)).fetchone()
        finally:
            db.close()
        return z and dict(z)

    def offene(self, *stufen: str, sha256: str | None = None) -> list[dict]:
        """Offene Vorschläge dieser Stufen (Standard nur „unsicher“, #101 auch mehrere) ohne Entscheidung, neueste
        Belege zuerst; Namen und Steuer in Worten. #459: mit `sha256` nur dieser Vorschlag, gleich welcher Stufe und auch
        entschieden."""
        stufen = stufen or ("unsicher",)
        db = self._verbinde()
        try:
            namen = self._namen(db)
            zeilen = db.execute("SELECT * FROM vorschlag v WHERE sha256 = ?", (sha256,)).fetchall() if sha256 else \
                db.execute(f"SELECT * FROM vorschlag v WHERE stufe IN ({', '.join('?' * len(stufen))}) AND NOT EXISTS "
                           "(SELECT 1 FROM entscheidung e WHERE e.sha256 = v.sha256) ORDER BY datum DESC, sha256",
                           stufen).fetchall()
            privat = _privat_stand(db)
        finally:
            db.close()

        def konto(nummer, art):
            return None if nummer is None else {"nummer": nummer, "name": namen.get((nummer, art), "")}

        def steuer(z):
            saetze = [Decimal(s) for s in json.loads(z["saetze"])]
            return None if z["schluessel"] is None else {"schluessel": z["schluessel"],
                                                         "text": steuer_text(z["schluessel"], saetze)}

        def mehrere(z):  # #3: für das Aufteilen von Hand: Sätze und der Vorschlag der Teile
            if z["schluessel"] != MEHRERE:
                return {}
            return {"saetze": json.loads(z["saetze"]),
                    "teile": [{"schluessel": k, "betrag": b} for k, b in json.loads(z["teile"])]}

        return [{"sha256": z["sha256"], "lieferant": konto(z["konto"], "lieferant"),
                 "konto": konto(z["gegenkonto"], "gegenkonto"), "steuer": steuer(z), "stufe": z["stufe"],
                 "stufe_grund": z["stufe_grund"], "gruende": [GRUENDE.get(g, g) for g in json.loads(z["gruende"])],
                 "betrag": z["betrag"], "datum": z["datum"], "rechnungsnummer": z["rechnungsnummer"], "format": z["format"],
                 "dateiname": z["dateiname"], "privat": privat.get(z["sha256"], 0), **mehrere(z)} for z in zeilen]

    def kontext(self, sha256: str) -> dict:
        """#459: was Claude zum Gespräch über diesen Beleg braucht: die Buchung (Felder wie `offene`), ob entschieden, ob
        mehrere Steuersätze, den Belegtext (leer, wenn keiner gespeichert ist) und die jüngsten Entscheidungen desselben
        Lieferanten (Konto, Steuer, Belegdatum). KeyError: unbekannte Kennung."""
        buchung = (self.offene(sha256=sha256) or [None])[0]
        if buchung is None:
            raise KeyError(sha256)
        db = self._verbinde()
        try:
            namen = self._namen(db)
            entschieden = db.execute("SELECT 1 FROM entscheidung WHERE sha256 = ?", (sha256,)).fetchone() is not None
            text = db.execute("SELECT text FROM beleg_text WHERE sha256 = ?", (sha256,)).fetchone()
            nummer = (buchung["lieferant"] or {}).get("nummer")
            fruehere = db.execute("SELECT e.gegenkonto, e.schluessel, v.datum FROM entscheidung e LEFT JOIN vorschlag v ON "
                                  "v.sha256 = e.sha256 WHERE e.konto = ? AND e.sha256 != ? ORDER BY e.zeitpunkt DESC, "
                                  "e.rowid DESC LIMIT 10", (nummer, sha256)).fetchall()
        finally:
            db.close()
        return {"buchung": buchung, "entschieden": entschieden, "mehrere": buchung["steuer"] is not None and
                buchung["steuer"]["schluessel"] == MEHRERE, "belegtext": text[0] if text else "",
                "fruehere": [{"konto": {"nummer": z[0], "name": namen.get((z[0], "gegenkonto"), "")},
                              "steuer": None if z[1] is None else {"schluessel": z[1], "text": steuer_text(z[1])},
                              "datum": z[2]} for z in fruehere]}

    def sage(self, sha256: str, rolle: str, text: str, jetzt: str, *, vorschlag: dict | None = None,
             modell: str | None = None) -> None:
        """#459: hängt einen Eintrag an das Gespräch zu diesem Beleg an (nie ändern oder löschen); ValueError: unbekannte
        Rolle, dann nichts gespeichert."""
        if rolle not in ROLLEN:
            raise ValueError(f"Rolle {rolle!r}")
        db = self._verbinde()
        try:
            db.execute("INSERT INTO gespraech (sha256, rolle, text, vorschlag, zeitpunkt, modell) VALUES (?, ?, ?, ?, ?, ?)",
                       (sha256, rolle, text, None if vorschlag is None else json.dumps(vorschlag, ensure_ascii=False),
                        jetzt, modell))
        finally:
            db.close()

    def gespraech(self, sha256: str) -> list[dict]:
        """#459: das Gespräch zu diesem Beleg in der Reihenfolge der Einträge: [{rolle, text, vorschlag, zeitpunkt}]."""
        db = self._verbinde()
        try:
            zeilen = db.execute("SELECT rolle, text, vorschlag, zeitpunkt FROM gespraech WHERE sha256 = ? ORDER BY rowid",
                                (sha256,)).fetchall()
        finally:
            db.close()
        return [{"rolle": z[0], "text": z[1], "vorschlag": z[2] and json.loads(z[2]), "zeitpunkt": z[3]} for z in zeilen]

    def gebuchte(self, von: date, bis: date, arten: dict[str, str | None],
                 euro: dict[str, int | None] | None = None,
                 gezahlt: dict[str, int | None] | None = None) -> tuple[list[dict], list[dict]]:
        """#23: (gebucht, offen) nach Belegdatum im Zeitraum, nur lesend; offen mit Grund, ohne Datum immer offen.
        Gebucht: mit Entscheidung (deren Werte) oder sicher/wahrscheinlich; `arten`: Art des Belegs je SHA-256.
        `euro` (#140): für jeden Beleg in fremder Währung der EZB-Betrag in Cent oder None (offen, ohne Kurs); `gezahlt`:
        Summe der zugeordneten Zahlung in Cent, fehlt sie: offen (ohne Euro-Betrag)."""
        euro, gezahlt = euro or {}, gezahlt or {}
        db = sqlite3.connect(f"{self.pfad.resolve().as_uri()}?mode=ro", uri=True, timeout=WARTEN)
        db.row_factory = sqlite3.Row
        try:
            namen = self._namen(db)
            e_teile = "COALESCE(e.teile, '[]')" if "teile" in {s[1] for s in db.execute("PRAGMA table_info(entscheidung)")} else "'[]'"
            zeilen = db.execute(
                f"SELECT v.*, e.sha256 AS e_sha, e.konto AS e_konto, e.gegenkonto AS e_gegenkonto, e.schluessel AS "
                f"e_schluessel, {e_teile} AS e_teile FROM vorschlag v LEFT JOIN entscheidung e ON e.sha256 = v.sha256 WHERE v.datum IS NULL "
                "OR v.datum BETWEEN ? AND ? ORDER BY v.datum, v.sha256", (von.isoformat(), bis.isoformat())).fetchall()
            privat = _privat_stand(db)
        finally:
            db.close()
        gebucht, offen = [], []
        for z in zeilen:
            quelle = "e_" if z["e_sha"] is not None else ""
            w = {"sha256": z["sha256"], "personenkonto": z[quelle + "konto"], "gegenkonto": z[quelle + "gegenkonto"],
                 "schluessel": z[quelle + "schluessel"], "betrag": z["betrag"], "datum": z["datum"],
                 "rechnungsnummer": z["rechnungsnummer"], "dateiname": z["dateiname"]}
            w["name"] = namen.get((w["personenkonto"], "lieferant"), "")
            teile = json.loads(z["teile"]) if "teile" in z.keys() else []  # #98: alte Datenbank ohne Spalte: keine
            von_hand = json.loads(z["e_teile"])  # #3: Teile der Entscheidung gehen vor
            if von_hand:
                if len(von_hand[0]) == 4:  # #8: Gegenkonto-Teile, Schlüssel der Entscheidung
                    w["teile"] = [{"schluessel": k, "betrag": b, "steuer": s, "gegenkonto": g} for k, b, s, g in von_hand]
                else:
                    w["schluessel"] = z["schluessel"]
                    w["teile"] = [{"schluessel": k, "betrag": b, "steuer": s} for k, b, s in von_hand]
            elif teile:
                w["schluessel"], w["teile"] = z["schluessel"], [{"schluessel": k, "betrag": b} for k, b in teile]
            fremd = _in_fremd(w, euro[z["sha256"]], gezahlt.get(z["sha256"])) if z["sha256"] in euro else None
            w["gutschrift"] = arten.get(z["sha256"]) == "gutschrift"
            w["privat"] = int(privat.get(z["sha256"], 0) and w["personenkonto"] in KREDITOREN)  # #7: nur Eingangsbelege
            grund = _offen_grund(z, w, arten.get(z["sha256"]), fremd)
            if grund:
                offen.append({**w, "grund": grund})
            else:
                gebucht.append({**w, "geprueft": z["e_sha"] is not None})  # #109: mit Entscheidung, von dir geprüft
        return gebucht, offen

    def auswahl(self) -> dict:
        """Lieferanten und Konten mit Nummer und Name, Steuer-Möglichkeiten mit Text."""
        db = self._verbinde()
        try:
            namen = self._namen(db)
        finally:
            db.close()
        liste = {art: [{"nummer": n, "name": namen[(n, a)]} for n, a in sorted(namen) if a == art]
                 for art in ("lieferant", "gegenkonto")}
        lieferanten = sorted(liste["lieferant"], key=lambda x: (_sortiername(x["name"] or str(x["nummer"])), x["nummer"]))
        return {"lieferanten": lieferanten, "konten": liste["gegenkonto"],
                "steuer": [{"schluessel": s, "text": t} for s, t in STEUER.items()]}

    def setze_privat(self, sha256: str, privat: bool, jetzt: str) -> bool:
        """#7: Beleg als „privat bezahlt“ markieren oder die Markierung zurücknehmen; ergänzt nur (die jüngste Zeile gilt).
        True, wenn sich der Stand ändert, False bei gleichem Stand (nichts geschrieben). KeyError: unbekannter Beleg;
        ValueError: Beleg nicht von einem Lieferanten (nur Eingangsbelege)."""
        db = self._verbinde()
        try:
            db.execute("BEGIN IMMEDIATE")
            v = db.execute("SELECT v.konto AS konto, e.konto AS e_konto FROM vorschlag v LEFT JOIN entscheidung e "
                           "ON e.sha256 = v.sha256 WHERE v.sha256 = ?", (sha256,)).fetchone()
            if v is None:
                raise KeyError(sha256)
            if (v["e_konto"] if v["e_konto"] is not None else v["konto"]) not in KREDITOREN:
                raise ValueError("Nur Belege von Lieferanten können privat bezahlt sein")
            if _privat_stand(db).get(sha256, 0) == int(privat):
                return False
            db.execute("INSERT INTO bezahlung (sha256, privat, zeitpunkt) VALUES (?, ?, ?)", (sha256, int(privat), jetzt))
            db.execute("COMMIT")
            return True
        finally:
            if db.in_transaction:
                db.execute("ROLLBACK")
            db.close()

    def entscheide(self, sha256: str, lieferant: int | None, konto: int, steuer: str | None, jetzt: str,
                   teile: list[dict] | None = None, hinweis: str | None = None, neuer_lieferant: str | None = None) -> bool:
        """Speichert die Entscheidung; True, wenn eine Regel entstand (Werte anders als der Vorschlag). KeyError: unbekannte
        Kennung; ValueError: schon entschieden oder Wert außerhalb von `auswahl()`; dann wird nichts gespeichert. Bei
        Schlüssel „mehrere“ wird die Steuer nicht entschieden. #3: `teile` ([{schluessel, betrag, steuer}] in Cent) nur bei
        „mehrere“ mit bekanntem Betrag, geprüft von `_pruefe_teile` (ValueError). #8: oder [{gegenkonto, betrag}] bei einem
        Steuersatz, geprüft von `_pruefe_konto_teile`. #15: `hinweis` getrimmt, höchstens 80 Zeichen, sonst ValueError.
        #374: `neuer_lieferant` (Name) statt `lieferant` legt den Lieferanten in derselben Transaktion an; gibt es ihn schon:
        LieferantVorhanden. Belegt der Lauf die Datenbank: `sqlite3.OperationalError`."""
        hinweis = _gepruefter_hinweis(hinweis)
        if (lieferant is None) == (neuer_lieferant is None):
            raise ValueError("Entweder Nummer oder Name des Lieferanten")
        db = self._verbinde()
        try:
            db.execute("BEGIN IMMEDIATE")
            v = db.execute("SELECT konto, gegenkonto, schluessel, betrag FROM vorschlag WHERE sha256 = ?",
                           (sha256,)).fetchone()
            if v is None:
                raise KeyError(sha256)
            if db.execute("SELECT 1 FROM entscheidung WHERE sha256 = ?", (sha256,)).fetchone():
                raise ValueError("Beleg ist schon entschieden")
            mehrere = v["schluessel"] == MEHRERE
            # #480: Steuer-Teile von Hand auch bei einem Steuersatz im Vorschlag („mehrere“ im Körper); einmalig, keine Regel
            von_teilen = not mehrere and steuer == MEHRERE and teile is not None and not _konto_teile(teile)
            mehrere = mehrere or von_teilen
            steuer = None if mehrere else steuer
            namen = self._namen(db)
            if neuer_lieferant is not None:
                lieferant = _lege_lieferant_an(db, namen, neuer_lieferant, sha256, jetzt)
            if (lieferant, "lieferant") not in namen or (konto, "gegenkonto") not in namen or \
                    not (mehrere or steuer in STEUER):
                raise ValueError("Wert außerhalb der Auswahl")
            if _konto_teile(teile):
                _pruefe_konto_teile(teile, mehrere, v["betrag"], namen)
                gespeichert = [[steuer, x["betrag"], None, x["gegenkonto"]] for x in teile]
            else:
                if teile is not None:
                    _pruefe_teile(teile, mehrere, v["betrag"])
                gespeichert = [[x["schluessel"], x["betrag"], x["steuer"]] for x in teile or []]
            gleich = (lieferant, konto, steuer) == (v["konto"], v["gegenkonto"], None if mehrere else v["schluessel"])
            art = "bestaetigt" if gleich and not von_teilen else "geaendert"
            db.execute("INSERT INTO entscheidung (sha256, art, konto, gegenkonto, schluessel, zeitpunkt, teile, hinweis) "
                       "VALUES (?, ?, ?, ?, ?, ?, ?, ?)", (sha256, art, lieferant, konto, steuer, jetzt,
                                                           json.dumps(gespeichert), hinweis))
            if not gleich and not von_teilen:
                db.execute("INSERT INTO regel (konto, gegenkonto, schluessel, zeitpunkt, sha256) VALUES (?, ?, ?, ?, ?)",
                           (lieferant, konto, steuer, jetzt, sha256))
            db.execute("COMMIT")
        finally:
            if db.in_transaction:
                db.execute("ROLLBACK")
            db.close()
        return not gleich and not von_teilen

    def deute(self, sha256: str, text: str) -> hinweis_regel.Deutung:
        """#15: deutet den Hinweis zu diesem Beleg gegen die Gegenkonten, die früheren Hinweise und Schlüssel der
        Entscheidungen; liest nur. KeyError: unbekannte Kennung."""
        db = self._verbinde()
        try:
            if db.execute("SELECT 1 FROM vorschlag WHERE sha256 = ?", (sha256,)).fetchone() is None:
                raise KeyError(sha256)
            konten = {z[0]: z[1] for z in db.execute("SELECT nummer, name FROM konto_name WHERE art = 'gegenkonto'")}
            entscheidungen = db.execute("SELECT gegenkonto, schluessel, hinweis FROM entscheidung "
                                        "ORDER BY zeitpunkt, rowid").fetchall()
        finally:
            db.close()
        fruehere = [(z["hinweis"], z["gegenkonto"]) for z in entscheidungen if z["hinweis"]]
        schluessel = {}
        for z in entscheidungen:
            schluessel.setdefault(z["gegenkonto"], []).append(z["schluessel"])
        return hinweis_regel.deute(text, konten, fruehere, schluessel)
