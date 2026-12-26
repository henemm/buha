"""Gezielte Postfachsuche je offener Zahlung (#159, ADR-0026).

Die Belegquelle einer Gegenpartei wird aus den gespeicherten Paaren abgeleitet: Zahlung → Beleg → Absender der Mail.
Gesucht wird bei diesen Absendern im Zeitfenster der Zuordnung um den Zahltag; aufgenommen wird wie in `belege gmail`.
"""

from __future__ import annotations

import sqlite3
from datetime import date, timedelta
from email.utils import parseaddr
from pathlib import Path

from ..erkennung import normiert
from ..zuordnung import NACH, VOR, WARTEN, ZAHLUNGSDIENSTE

ZUSTAND = "nachsuche"  # zustand.json: je finom_id die schon durchsuchten Adressen
OHNE = "-in:sent -in:drafts -in:spam -in:trash"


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


def mit_quelle(offene: list[dict], bekannt: dict[str, set[str]]) -> list[tuple[dict, list[str]]]:
    """(Zahlung, Adressen) für offene Zahlungen mit bekannter Quelle; leere Gegenpartei und Zahlungsdienste nie."""
    ergebnis = []
    for t in offene:
        partei = t.get("gegenpartei") or ""
        if not normiert(partei) or any(d in partei.lower() for d in ZAHLUNGSDIENSTE):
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
