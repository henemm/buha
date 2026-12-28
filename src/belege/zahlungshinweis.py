"""Hinweis zu einer Zahlung ohne Beleg (#205): Regel zum Vorschlag, Stand und Verlauf in `bewegungen.sqlite`.

Regel vor Modell, nie raten: was keine Regel eindeutig trifft, bleibt auf „wartet“ (#206). Die Tabelle wird nur
ergänzt, nie geändert. Regeln: docs/specs/fast/hinweis-zahlung.md.
"""
from __future__ import annotations

import contextlib
import json
import re
import sqlite3
import unicodedata
from pathlib import Path

from . import texte_de, zuordnung
from .eingang import nachsuche
from .hinweis import _FALTEN
from .zuordnung import PROGRAMM

TEXT_MAX = 500  # Zeichen eines Hinweises nach dem Trimmen
TABELLE = ("CREATE TABLE IF NOT EXISTS zahlung_hinweis (nr INTEGER PRIMARY KEY AUTOINCREMENT, finom_id TEXT NOT NULL, "
           "art TEXT NOT NULL, text TEXT NOT NULL, aktion TEXT, bezug INTEGER, zeitpunkt TEXT NOT NULL, "
           "programm TEXT NOT NULL)")
ADRESSE = re.compile(r"[a-z0-9._%+-]+@(?:[a-z0-9-]+\.)+[a-z]{2,63}")  # #158: dasselbe Muster wie der Belegquelle-Knopf
_ADRESSE_GROSS = re.compile(ADRESSE.pattern, re.IGNORECASE)
ADRESSE_MAX = 254
_IMMER = {"immer", "alle", "jede", "jeden", "jedes", "stets", "monatlich", "regelmaessig"}
_STAND = {"hinweis": "wartet", "vorschlag": "vorschlag", "uebernommen": "erledigt", "verworfen": "verworfen",
          "rueckfrage": "rueckfrage", "antwort": "wartet",
          "ticket": "ticket", "ausweg": "ausweg"}  # #401: direkter Weg statt weiterer Rückfrage  # #244: Ticket zum fehlenden Abrufweg angelegt  # #206: Rückfrage von Claude, Antwort des Betreibers
VERSUCHE = 3  # #206: so viele Fehler auf den jüngsten Eintrag, dann „ungedeutet“
REGELN_MAX, ENTSCHEIDUNGEN_MAX = 30, 20  # #248: so viele Regeln und übernommene Vorschläge sieht Claude, die neuesten
_ANHANG = "anhang:"  # #207: Hinweise zu Anhängen (anhanghinweis.PRAEFIX; Import wäre zirkulär)


def _finanzamt(w: str) -> bool:
    return (w in ("finanzamt", "finanzkasse", "steuerkasse") or w.endswith(("steuer", "steuern"))
            or w.startswith(("steuerzahlung", "steuervorauszahlung", "steuernachzahlung", "steuererstattung")))


# #351: „im Zweck/Betreff/Verwendungszweck steht …“: das Stichwort in Anführungszeichen oder das Wort nach wenn/falls/sobald
_ANF = r"[„“\"‚‘'»«]"
_ZWECK_ORT = r"(?:im|in)\s+(?:dem\s+)?(?:verwendungs)?(?:zweck|betreff|buchungstext)"
_STICHWORT = (re.compile(_ANF + r"([^„“\"‚‘'»«]{3,60}?)[“”\"‘’'«»]\s+(?:steht\s+|vorkommt\s+|enthalten\s+|drin\s+)?" + _ZWECK_ORT, re.IGNORECASE),
              re.compile(r"\b(?:wenn|falls|sobald)\s+(?:das\s+wort\s+|der\s+begriff\s+)?([^\W\d_]{4,40})\s+" + _ZWECK_ORT, re.IGNORECASE))


def _zweck_stichwort(text: str) -> str | None:
    """#351: das Stichwort, das laut Hinweis im Verwendungszweck stehen soll; bei mehreren Wörtern das letzte („Gesellschafter
    Darlehen“ → „Darlehen“, denn der Zweck schreibt es oft zusammen oder anders). Sonst None."""
    for muster in _STICHWORT:
        if (m := muster.search(text)) and (woerter := re.findall(r"[^\W\d_]+", m.group(1))):
            wort = woerter[-1]
            return wort if zuordnung.ZWECK_MIN <= len(wort) <= zuordnung.ZWECK_MAX else None
    return None


_GRUENDE = {"finanzamt": _finanzamt, "privat": lambda w: w.startswith("privat"),
            "bankgebuehr": lambda w: w.startswith(("bankgebuehr", "kontogebuehr", "kartengebuehr", "kontofuehrung")),
            "umbuchung": lambda w: w.startswith(("umbuchung", "uebertrag"))}


def _treffer(woerter: list[str]) -> dict[str, str]:
    """Grund -> erstes Wort (wie im Text), das ihn trifft; „eigene Konto“ als Wortpaar für die Umbuchung."""
    gefaltet = [w.lower().translate(_FALTEN) for w in woerter]
    treffer = {}
    for i, w in enumerate(gefaltet):
        for grund, passt in _GRUENDE.items():
            if passt(w):
                treffer.setdefault(grund, woerter[i])
        if w.endswith("darlehen") and "gesellschafter" in "".join(gefaltet):  # #351: Gesellschafterdarlehen ist privat (Verrechnungskonto)
            treffer.setdefault("privat", woerter[i])
        if w in ("eigene", "eigenes", "eigenen") and i + 1 < len(gefaltet) and gefaltet[i + 1].endswith(("konto", "konten")):
            treffer.setdefault("umbuchung", f"{woerter[i]} {woerter[i + 1]}")
    return treffer


def deute(text: str, name: str | None) -> dict | None:
    """Vorschlag {aktion, begruendung} zu einem Hinweis, sonst None (Stand „wartet“)."""
    text = unicodedata.normalize("NFC", text)
    name = name or ""
    mit_namen = nachsuche.mit_namen(name)
    # #247: mehrere Adressen ohne Doppel werden ein Vorschlag, höchstens EIGENE_MAX
    adressen = list(dict.fromkeys(a for a in ADRESSE.findall(text.lower()) if len(a) <= ADRESSE_MAX))[:nachsuche.EIGENE_MAX]
    woerter = re.findall(r"[^\W\d_]+", _ADRESSE_GROSS.sub(" ", text))  # Wörter ohne die Adressen
    gefaltet = {w.lower().translate(_FALTEN) for w in woerter}
    treffer = _treffer(woerter)
    if "nicht" in gefaltet or (adressen and treffer) or (not adressen and len(treffer) != 1):
        return None
    t = texte_de.TEXTE
    if adressen:
        if not mit_namen:
            return None
        text = (t["zahlung.hinweis.adresse"].format(adresse=adressen[0], name=name) if len(adressen) == 1 else
                t["zahlung.hinweis.adressen"].format(adressen=", ".join(adressen), name=name))
        return {"aktion": {"aktion": "quelle", "adressen": adressen}, "begruendung": text}
    (grund, wort), = treffer.items()
    zweck = _zweck_stichwort(text) if mit_namen else None
    immer = mit_namen and (zweck is not None or bool(gefaltet & _IMMER))
    begruendung = t["zahlung.hinweis.grund"].format(wort=wort, grund=t[f"zahlung.grund.{grund}"])
    aktion = {"aktion": "kein-beleg", "grund": grund, "immer": immer, **({"zweck": zweck} if zweck else {})}
    folge = (t["zahlung.hinweis.zweck"].format(name=name, zweck=zweck) if zweck else
             t["zahlung.hinweis.immer"].format(name=name) if immer else "")  # #351: Text und Aktion sagen dasselbe
    return {"aktion": aktion, "begruendung": begruendung + folge}


def _juengster(eintraege: list[dict]) -> dict | None:
    return next((e for e in reversed(eintraege) if e["art"] != "fehler"), None)


def stand(eintraege: list[dict], versuche: int = VERSUCHE) -> str | None:
    """Stand aus dem jüngsten Eintrag ohne `fehler`; ohne Einträge None. #206: Stehen auf einen wartenden Eintrag
    `versuche` Fehler, ist der Stand „ungedeutet“."""
    if (e := _juengster(eintraege)) is None:
        return None
    s = _STAND.get(e["text"] if e["art"] == "entscheidung" else e["art"])
    fehler = sum(1 for f in eintraege if f["art"] == "fehler" and f.get("bezug") == e.get("nr"))
    return "ungedeutet" if s == "wartet" and fehler >= versuche else s


def wartende(pfad: Path, versuche: int = VERSUCHE) -> list[tuple[str, int]]:
    """#206, nur lesend: (finom_id, nr des jüngsten Eintrags) der Zahlungen auf „wartet“, älteste zuerst."""
    return sorted(((f, _juengster(e)["nr"]) for f, e in lies(pfad).items() if stand(e, versuche) == "wartet"),
                  key=lambda x: x[1])


def lies(pfad: Path) -> dict[str, list[dict]]:
    """Nur lesend: finom_id -> Einträge {nr, art, text, aktion, bezug, zeitpunkt}, älteste zuerst. Fehlt die Datei oder
    die Tabelle, ist das Ergebnis leer, und nichts wird angelegt."""
    if not pfad.exists():
        return {}
    db = sqlite3.connect(f"{pfad.resolve().as_uri()}?mode=ro", uri=True, timeout=zuordnung.WARTEN)
    try:
        if db.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'zahlung_hinweis'").fetchone() is None:
            return {}
        zeilen = db.execute("SELECT finom_id, nr, art, text, aktion, bezug, zeitpunkt FROM zahlung_hinweis ORDER BY nr").fetchall()
    finally:
        db.close()
    alle: dict[str, list[dict]] = {}
    for f, nr, art, text, aktion, bezug, zeit in zeilen:
        alle.setdefault(f, []).append({"nr": nr, "art": art, "text": text, "aktion": json.loads(aktion) if aktion else None,
                                       "bezug": bezug, "zeitpunkt": zeit})
    return alle


def fruehere(pfad: Path, ohne: str) -> dict:
    """#248, nur lesend: Konto der Zahlung `ohne`, die Regeln „Kein Beleg nötig“ und die übernommenen Vorschläge anderer
    Zahlungen (ohne Anhänge), je neueste zuerst. Fehlt die Datei oder eine Tabelle, sind die Werte leer, und nichts wird
    angelegt."""
    leer = {"konto": None, "regeln": [], "entscheidungen": []}
    if not pfad.exists():
        return leer
    db = sqlite3.connect(f"{pfad.resolve().as_uri()}?mode=ro", uri=True, timeout=zuordnung.WARTEN)
    try:
        da = {z[0] for z in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        zeilen = db.execute(
            "SELECT e.finom_id, v.aktion, (SELECT h.text FROM zahlung_hinweis h WHERE h.finom_id = v.finom_id "
            "AND h.art IN ('hinweis', 'antwort') AND h.nr < v.nr ORDER BY h.nr DESC LIMIT 1) FROM zahlung_hinweis e "
            "JOIN zahlung_hinweis v ON v.nr = e.bezug AND v.art = 'vorschlag' WHERE e.art = 'entscheidung' "
            "AND e.text = 'uebernommen' AND e.finom_id != ? AND substr(e.finom_id, 1, ?) != ? ORDER BY e.nr DESC LIMIT ?",
            (ohne, len(_ANHANG), _ANHANG, ENTSCHEIDUNGEN_MAX)).fetchall() if "zahlung_hinweis" in da else []
        bank = {z[0]: z[1:] for z in db.execute(
            "SELECT finom_id, substr(datum, 1, 10), gegenpartei, iban, zweck FROM transaktion WHERE finom_id IN (%s)"
            % ", ".join("?" * (len(zeilen) + 1)), (ohne, *(z[0] for z in zeilen)))} if "transaktion" in da else {}
    finally:
        db.close()
    regeln = [{"gegenpartei": r["name"], "grund": r["grund"],
               "konto": r["schluessel"].split(zuordnung.ZWECK)[0].removeprefix(zuordnung.KONTO) if r["schluessel"].startswith(zuordnung.KONTO) else None,
               **({"zweck": r["schluessel"].split(zuordnung.ZWECK)[1]} if zuordnung.ZWECK in r["schluessel"] else {})}
              for r in zuordnung.lies_regeln(pfad)[:REGELN_MAX]]
    return {"konto": zuordnung.iban(bank.get(ohne, (None,) * 4)[2]), "regeln": regeln,
            "entscheidungen": [_entschieden(bank.get(f, (None,) * 4), json.loads(a), text) for f, a, text in zeilen]}


def _entschieden(zahlung: tuple, aktion: dict, betreiber: str | None) -> dict:
    """#248: eine übernommene Entscheidung für Claude: Zahlung (Tag, Gegenpartei, Konto, Zweck), Aktion und der letzte
    Text des Betreibers davor."""
    tag, name, konto, zweck = zahlung
    return {"datum": tag, "gegenpartei": name, "konto": zuordnung.iban(konto), "verwendungszweck": zweck,
            **{k: aktion[k] for k in ("aktion", "grund", "immer", "adresse", "adressen") if k in aktion},
            "betreiber": betreiber}


def vorschlag(pfad: Path, finom_id: str, nr: int) -> tuple[dict, bool] | None:
    """(Aktion, offen) des Vorschlags nr dieser Zahlung; offen, wenn er der jüngste Eintrag ist. Sonst None."""
    eintraege = lies(pfad).get(finom_id, [])
    e = next((e for e in eintraege if e["nr"] == nr and e["art"] == "vorschlag"), None)
    return None if e is None else (e["aktion"], eintraege[-1]["nr"] == nr)


def _schreiben(pfad: Path):
    db = sqlite3.connect(pfad, isolation_level=None, timeout=zuordnung.WARTEN)
    db.execute("BEGIN IMMEDIATE")
    db.execute(TABELLE)
    return db


def _einfuegen(db, finom_id: str, art: str, text: str, aktion, bezug, jetzt: str) -> int:
    return db.execute("INSERT INTO zahlung_hinweis (finom_id, art, text, aktion, bezug, zeitpunkt, programm) "
                      "VALUES (?, ?, ?, ?, ?, ?, ?)", (finom_id, art, text, aktion and json.dumps(aktion), bezug, jetzt,
                                                       PROGRAMM)).lastrowid


def _letzter(db, finom_id: str):
    """(nr, art) des jüngsten Eintrags ohne `fehler`, sonst None."""
    return db.execute("SELECT nr, art FROM zahlung_hinweis WHERE finom_id = ? AND art != 'fehler' ORDER BY nr DESC LIMIT 1",
                      (finom_id,)).fetchone()


def speichere(pfad: Path, finom_id: str, text: str, deutung: dict | None, jetzt: str) -> None:
    """Hinweis und, wenn die Regel trifft, den Vorschlag dazu in einem Schreibvorgang. #206: Ist der jüngste Eintrag
    eine Rückfrage, wird der Text als `antwort` darauf gespeichert. #361: `art` in der Deutung: `rueckfrage` statt `vorschlag`."""
    db = _schreiben(pfad)
    try:
        letzter = _letzter(db, finom_id)
        frage = letzter[0] if letzter is not None and letzter[1] == "rueckfrage" else None
        nr = _einfuegen(db, finom_id, "antwort" if frage else "hinweis", text, None, frage, jetzt)
        if deutung is not None:
            _einfuegen(db, finom_id, deutung.get("art", "vorschlag"), deutung["begruendung"], deutung["aktion"], nr, jetzt)
        db.execute("COMMIT")
    finally:
        db.close()


@contextlib.contextmanager
def entscheidung(pfad: Path, finom_id: str, nr: int, text: str, jetzt: str):
    """#216: Hält die Schreibsperre der Bankdatenbank und liefert, ob der Vorschlag nr noch der jüngste Eintrag ist. Endet
    der Block ohne Fehler, ist dann die Entscheidung `text` gespeichert; bei einem Fehler nichts. Der Block darf selbst
    nicht in diese Datenbank schreiben und bleibt in einem Thread."""
    db = _schreiben(pfad)
    try:
        juengster = db.execute("SELECT nr, art FROM zahlung_hinweis WHERE finom_id = ? ORDER BY nr DESC LIMIT 1",
                               (finom_id,)).fetchone()
        offen = juengster == (nr, "vorschlag")
        yield offen
        if offen:
            _einfuegen(db, finom_id, "entscheidung", text, None, nr, jetzt)
            db.execute("COMMIT")
    finally:
        db.close()  # ohne COMMIT verworfen, die Sperre ist frei


def entscheide(pfad: Path, finom_id: str, nr: int, text: str, jetzt: str) -> bool:
    """Speichert „uebernommen“ oder „verworfen“ zum Vorschlag nr; False, wenn er nicht mehr der jüngste Eintrag ist
    (im selben Schreibvorgang geprüft)."""
    with entscheidung(pfad, finom_id, nr, text, jetzt) as offen:
        return offen


def speichere_ergebnis(pfad: Path, finom_id: str, nr: int, ergebnis: dict, jetzt: str) -> bool:
    """#206: Ergebnis von Claude (`vorschlag`, `rueckfrage` oder `fehler`) zum Eintrag nr; False und nichts gespeichert,
    wenn nr nicht mehr der jüngste Eintrag ohne `fehler` ist (im selben Schreibvorgang geprüft)."""
    db = _schreiben(pfad)
    try:
        letzter = _letzter(db, finom_id)
        if letzter is None or letzter[0] != nr:
            return False
        _einfuegen(db, finom_id, ergebnis["art"], ergebnis["text"], ergebnis.get("aktion"), nr, jetzt)
        db.execute("COMMIT")
    finally:
        db.close()
    return True
