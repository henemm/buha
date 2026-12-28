"""Gezielte Postfachsuche je offener Zahlung (#159, ADR-0026).

Die Belegquelle einer Gegenpartei wird aus den gespeicherten Paaren abgeleitet: Zahlung → Beleg → Absender der Mail.
Gesucht wird bei diesen Absendern im Zeitfenster der Zuordnung um den Zahltag; aufgenommen wird wie in `belege gmail`.
"""

from __future__ import annotations

import sqlite3
from datetime import date, timedelta
from email.utils import parseaddr
from pathlib import Path

from .. import auslesen, erkennung, recherche
from ..erkennung import normiert
from ..zuordnung import NACH, PROGRAMM, VOR, WARTEN, ZAHLUNGSDIENSTE

ZUSTAND = "nachsuche"  # zustand.json: je finom_id die schon durchsuchten Adressen
# #350: Stand der Erkennung; weicht der gespeicherte ab, werden offene Zahlungen einmal neu durchsucht. Künftige
# Lockerungen erhöhen ERKENNUNG. 2: Nummernwert auch nach CRLF und geschütztem Leerzeichen (#350 AC-7).
ERKENNUNG = 2
ZUSTAND_ERKENNUNG = "nachsuche_erkennung"
OHNE = "-in:sent -in:drafts -in:spam -in:trash"
# #158 (ADR-0028): nur Änderungen des Betreibers; die gelernte Quelle bleibt eine Ableitung beim Lesen
BELEGQUELLE = ("CREATE TABLE IF NOT EXISTS belegquelle (schluessel TEXT NOT NULL, adresse TEXT NOT NULL, art TEXT NOT NULL, "
               "name TEXT NOT NULL, zeitpunkt TEXT NOT NULL, programm TEXT NOT NULL, PRIMARY KEY (schluessel, adresse))")
EIGENE_MAX = 10  # eigene Adressen je Gegenpartei


def lies_paare(pfad: Path) -> tuple[list[tuple[str, str]], list[dict]]:
    """(Paare aus Tabelle `zuordnung`, Transaktionen mit Gegenpartei); nur lesend, ohne Datei oder Tabellen leer."""
    if not pfad.exists():
        return [], []
    db = sqlite3.connect(f"{pfad.resolve().as_uri()}?mode=ro", uri=True, timeout=WARTEN)
    try:
        da = {z[0] for z in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        if not {"zuordnung", "transaktion"} <= da:
            return [], []
        paare = [(f, s) for f, s in db.execute("SELECT finom_id, sha256 FROM zuordnung")]
        transaktionen = [{"finom_id": f, "gegenpartei": g} for f, g in db.execute(
            "SELECT finom_id, gegenpartei FROM transaktion WHERE finom_id IN (SELECT finom_id FROM zuordnung)")]
    finally:
        db.close()
    return paare, transaktionen


def quellen(paare, transaktionen: list[dict], index) -> dict[str, set[str]]:
    """Absenderadressen je normierter Gegenpartei aus Paaren, deren Beleg aus Gmail kam; eine Adresse, die zu mehr als
    einer Gegenpartei gehört (Weiterleitung, Zahlungsdienst, eigene Adresse), zählt nicht."""
    bank = {t["finom_id"]: normiert(t.get("gegenpartei") or "") for t in transaktionen}
    von = {e.sha256: parseaddr(e.quell_info.get("von") or "")[1].lower() for e in index if e.quelle == "gmail"}
    parteien: dict[str, set[str]] = {}
    for fid, sha in paare:
        if bank.get(fid) and von.get(sha):
            parteien.setdefault(von[sha], set()).add(bank[fid])
    ergebnis: dict[str, set[str]] = {}
    for adresse, je in parteien.items():
        if len(je) == 1:
            ergebnis.setdefault(next(iter(je)), set()).add(adresse)
    return ergebnis


def lies_aenderungen(pfad: Path) -> list[tuple[str, str, str]]:
    """#158: (schluessel, adresse, art) aus Tabelle `belegquelle`; nur lesend, ohne Datei oder Tabelle leer."""
    if not pfad.exists():
        return []
    db = sqlite3.connect(f"{pfad.resolve().as_uri()}?mode=ro", uri=True, timeout=WARTEN)
    try:
        if "belegquelle" not in {z[0] for z in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}:
            return []
        return db.execute("SELECT schluessel, adresse, art FROM belegquelle").fetchall()
    finally:
        db.close()


def wirksame_quellen(pfad: Path, index) -> dict[str, dict[str, str]]:
    """#158: je normierter Gegenpartei {adresse: "gelernt" | "eigen"} = abgeleitet ∪ hinzu − aus; nur lesend."""
    ergebnis = {s: dict.fromkeys(a, "gelernt") for s, a in quellen(*lies_paare(pfad), index).items()}
    for schluessel, adresse, art in lies_aenderungen(pfad):
        je = ergebnis.setdefault(schluessel, {})
        if art == "hinzu":
            je.setdefault(adresse, "eigen")
        else:
            je.pop(adresse, None)
    return {s: je for s, je in ergebnis.items() if je}


def genannte(pfad: Path) -> dict[str, set[str]]:
    """#350: je normierter Gegenpartei die vom Betreiber genannten Adressen (art „hinzu“), klein geschrieben;
    gelernte Quellen zählen nicht."""
    ergebnis: dict[str, set[str]] = {}
    for schluessel, adresse, art in lies_aenderungen(pfad):
        if art == "hinzu":
            ergebnis.setdefault(schluessel, set()).add(adresse.lower())
    return ergebnis


def bestaetigung(t: dict, adressen: dict[str, set[str]], kurse, regeln, bekannt):
    """#350: Prüfung Fund → bool, ob eine Mail ohne Rechnung als Bestätigung einer genannten Belegquelle zur Zahlung `t`
    zählt: Absender genannt, Bestell- oder Transaktionsnummer (nicht schon als Rechnung bekannt), weder privat bezahlt
    noch an einen fremden Empfänger, Endbetrag wie in `recherche.pruefe` (Euro genau, sonst EZB-Betrag im Spielraum)."""
    genannt = adressen.get(normiert(t.get("gegenpartei") or ""), set())

    def pruefe(fund) -> bool:
        von = parseaddr(fund.info.get("von") or "")[1].lower()
        nummern = [normiert(m[1]) for m in erkennung.BESTELLNUMMER.finditer(fund.text)]
        if von not in genannt or not nummern or any(n in bekannt.rechnungen for n in nummern):
            return False
        if erkennung.privat_bezahlt(fund.text, regeln) or erkennung._fremder_empfaenger(fund.text, regeln.empfaenger):
            return False
        a = auslesen.lies(fund.daten, fund.dateiname, regeln)
        if a.art != "rechnung" or a.brutto is None:
            return False
        p = recherche.pruefe(t, a, kurse=kurse).pruefungen
        return p["betrag_exakt"] or p["betrag_umgerechnet"]

    return pruefe


def quelle_aendern(pfad: Path, *, name: str, adresse: str | None = None, art: str, jetzt: str,
                   adressen: list[str] | None = None) -> None:
    """#158: speichert eine Änderung des Betreibers (art "hinzu" | "aus"); eine neue Änderung derselben Adresse ersetzt
    die alte. Mehr als EIGENE_MAX eigene Adressen: `ValueError("zu-viele")`, nichts geschrieben. Belegt der Lauf die
    Datenbank länger als WARTEN Sekunden, kommt `sqlite3.OperationalError`. #247: `adressen` statt `adresse` schreibt
    mehrere Adressen in einer Transaktion; gezählt werden die eigenen außer ihnen plus ihre Zahl."""
    schluessel = normiert(name)
    liste = list(dict.fromkeys(adressen if adressen is not None else [adresse]))
    if not liste:
        return
    db = sqlite3.connect(pfad, isolation_level=None, timeout=WARTEN)
    try:
        db.execute("BEGIN IMMEDIATE")
        db.execute(BELEGQUELLE)
        eigene = db.execute("SELECT COUNT(*) FROM belegquelle WHERE schluessel = ? AND art = 'hinzu' AND adresse NOT IN "
                            f"({', '.join('?' * len(liste))})", (schluessel, *liste)).fetchone()[0]
        if art == "hinzu" and eigene + len(liste) > EIGENE_MAX:
            raise ValueError("zu-viele")  # die Verbindung schließt, nichts ist geschrieben
        db.executemany("INSERT OR REPLACE INTO belegquelle (schluessel, adresse, art, name, zeitpunkt, programm) "
                       "VALUES (?, ?, ?, ?, ?, ?)", [(schluessel, a, art, name, jetzt, PROGRAMM) for a in liste])
        db.execute("COMMIT")
    finally:
        db.close()


def als_liste(wirksam: dict[str, dict[str, str]], partei: str) -> list[dict]:
    """#158: die wirksame Quelle einer Gegenpartei als [{adresse, art}], nach Adresse sortiert."""
    return [{"adresse": a, "art": art} for a, art in sorted(wirksam.get(normiert(partei), {}).items())]


def mit_namen(partei: str) -> bool:
    """Eine Gegenpartei, die eine Belegquelle haben kann: nicht leer und kein Zahlungsdienst."""
    return bool(normiert(partei)) and not any(d in partei.lower() for d in ZAHLUNGSDIENSTE)


def mit_quelle(offene: list[dict], bekannt: dict) -> list[tuple[dict, list[str]]]:
    """(Zahlung, Adressen) für offene Zahlungen mit bekannter Quelle; leere Gegenpartei und Zahlungsdienste nie."""
    ergebnis = []
    for t in offene:
        partei = t.get("gegenpartei") or ""
        if not mit_namen(partei):
            continue
        if adressen := sorted(bekannt.get(normiert(partei), ())):
            ergebnis.append((t, adressen))
    return ergebnis


def plane(kandidaten: list[tuple[dict, list[str]]], durchsucht: dict, heute: date) -> list[tuple[dict, list[str]]]:
    """Was heute gesucht wird: bis Zahltag + VOR + 1 alle Adressen (es können noch Mails kommen), danach nur neue."""
    plan = []
    for t, adressen in kandidaten:
        if heute > _zahltag(t) + timedelta(days=VOR + 1):
            adressen = [a for a in adressen if a not in durchsucht.get(t["finom_id"], ())]
        if adressen:
            plan.append((t, adressen))
    return plan


def vermerke(durchsucht: dict, offene: list[dict], plan: list[tuple[dict, list[str]]]) -> dict[str, list[str]]:
    """Neuer Zustand: durchsuchte Adressen je noch offener Zahlung; Einträge nicht mehr offener Zahlungen entfallen."""
    neu = {fid: set(a) for fid, a in durchsucht.items() if fid in {t["finom_id"] for t in offene}}
    for t, adressen in plan:
        neu.setdefault(t["finom_id"], set()).update(adressen)
    return {fid: sorted(a) for fid, a in neu.items()}


def suche(adressen: list[str], t: dict) -> str:
    """Absender- und Zeitbedingung ohne Label-Filter; je ein Tag Puffer, weil Gmail in US-Pazifikzeit rechnet (#153)."""
    tag = _zahltag(t)
    return (f"from:({' OR '.join(adressen)}) {OHNE} after:{tag - timedelta(days=NACH + 1):%Y/%m/%d} "
            f"before:{tag + timedelta(days=VOR + 2):%Y/%m/%d}")


def _zahltag(t: dict) -> date:
    return date.fromisoformat(t["datum"][:10])
