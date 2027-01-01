"""Zuordnung Zahlung ↔ Beleg (#19): feste Regeln, nur eindeutige Paare; Speicher in `daten/bewegungen.sqlite`.

Die Tabelle `transaktion`, Archiv und Manifest werden nur gelesen. `zuordnung` wird nur ergänzt, `beleg_angaben` ist ein
jederzeit neu erzeugbarer Zwischenstand von `auslesen.lies`. `ohne_beleg` (#84) hält Zahlungen, für die „Kein Beleg nötig“
gewählt wurde, mit Grund und Zeitpunkt; `ohne_beleg_regel` (#155) hält die Regel „für alle Zahlungen dieser Gegenpartei“,
die erst beim Lesen wirkt (nichts wird in `ohne_beleg` kopiert). `datev_deckung` (#156) hält Zahlungen, deren Beleg im DATEV-Bestand liegt
(nie im Archiv); sie wird erst beim ersten Eintrag angelegt. `einspruch` (#375, ADR-0041) hält „Stimmt nicht“ (kein Beleg,
falsche Zahlung) und dessen Rücknahme, nur ergänzt; Leser nehmen `lesend`, das nur geltende Zuordnungen zeigt.
"""
from __future__ import annotations

import contextlib
import hashlib
import json
import os
import re
import sqlite3
from collections import Counter
from itertools import combinations
from dataclasses import asdict, replace
from datetime import date
from decimal import Decimal
from pathlib import Path

from . import __version__, texte_de
from .auslesen import STAND, Angaben, Teil, lies
from .erkennung import Regeln, finanzbehoerde, normiert
from .kontierung import FIRMENBEIWOERTER, namenswoerter

PROGRAMM = f"belege {__version__}"
ANGABEN = f"{PROGRAMM} auslesen {STAND}"  # #446: Zwischenstand gilt nur für diesen Stand der Lesart (ADR-0047)
VOR_WEIT = 60  # #75: Rechnung erst nach der Zahlung ausgestellt; nur mit Namenstreffer und genau einem Kandidaten
VOR, NACH = 7, 60  # Zahltag frühestens 7 Tage vor, spätestens 60 Tage nach dem Belegdatum
SERIE_MIN = 8  # #246: so lange Buchstaben-Vorsilbe der Rechnungsnummer kennzeichnet die Serie eines Kontos (nicht „INV“)
EINDEUTIG_NACH = 3  # #168: Regel „eindeutig“: Zahltag 0 bis 3 Tage nach dem Belegdatum
WEIT_VOR, WEIT_NACH = 60, 365  # #168: weites Fenster, in dem kein zweiter Beleg bzw. keine zweite Zahlung gleichen Betrags liegt
NACH_FREMD = 10  # #145: Fremdwährung wird am Belegtag per Karte gezahlt; 60 Tage machten Monatsabos mehrdeutig
KURS = {"USD": (Decimal("0.80"), Decimal("1.05"))}  # #145: Kursband in Euro je Einheit
MIN_NUMMER = 4
SUCHE_MAX = 10  # #170: höchstens so viele Suchtreffer
_SUCHFELDER = ("absender", "von", "betreff", "dateiname", "aussteller", "nummer")
_SUCHBETRAG = re.compile(r"(\d+)(?:[.,](\d{1,2}))?")  # 119, 119,00, 119.5
# #218: Domains, die nichts über den Aussteller sagen: allgemeine Mail-Anbieter und Versanddienste (auch im Auftrag Dritter)
MAILDIENSTE = frozenset({"gmail", "googlemail", "web", "gmx", "outlook", "hotmail", "live", "msn", "yahoo", "icloud", "me", "mac",
                         "aol", "tonline", "posteo", "mailbox", "proton", "protonmail", "freenet", "arcor", "email", "mail",
                         "sendgrid", "mailchimp", "mcsv", "mailgun", "amazonses", "sendinblue", "brevo", "mandrillapp",
                         "sparkpostmail", "mailjet", "postmarkapp", "rsgsv", "emarsys", "createsend", "datev"})
MIN_DOMAIN = 4  # #218: kürzere Domainnamen treffen zu leicht fremde Gegenparteien
ZAHLUNGSDIENSTE = ("paypal", "klarna", "stripe", "sumup", "mollie", "adyen", "payone", "amazon pay", "apple pay", "google pay")  # #73
MONAT_ABSTAND = 20  # #69: Konkurrenten liegen mindestens so viele Tage auseinander (andere Monatsrechnung), sonst bleibt es mehrdeutig
MAX_KANDIDATEN, MAX_SAMMEL = 12, 6  # Sammelzahlung (#140): höchstens 12 Belege je Aussteller, 2 bis 6 je Lösung
BESTAETIGT = ("nummer", "nachgereicht", "eindeutig", "manuell")  # Regeln, aus denen #72 Namen lernt (#168, #167)
_BESTAETIGT = "(" + ", ".join(f"'{r}'" for r in BESTAETIGT) + ")"
REGEL_SCHLUESSEL_MAX = 200  # längere Gegenparteinamen bekommen keine Regel „immer“ (Schlüssel steht in der Adresse zum Aufheben)
WARTEN = 5.0  # Sekunden, die ein Schreiben auf den täglichen Lauf (belegte Datenbank) wartet
TABELLEN = ("CREATE TABLE IF NOT EXISTS zuordnung (finom_id TEXT NOT NULL, sha256 TEXT NOT NULL, betrag INTEGER NOT NULL, "
            "regel TEXT NOT NULL, zeitpunkt TEXT NOT NULL, programm TEXT NOT NULL, PRIMARY KEY (finom_id, sha256))",
            "CREATE TABLE IF NOT EXISTS beleg_angaben (sha256 TEXT PRIMARY KEY, angaben TEXT NOT NULL, programm TEXT NOT NULL)",
            "CREATE TABLE IF NOT EXISTS ohne_beleg (finom_id TEXT PRIMARY KEY, grund TEXT NOT NULL, zeitpunkt TEXT NOT NULL, "
            "programm TEXT NOT NULL)",
            "CREATE TABLE IF NOT EXISTS ohne_beleg_regel (schluessel TEXT PRIMARY KEY, name TEXT NOT NULL, grund TEXT NOT NULL, "
            "zeitpunkt TEXT NOT NULL, programm TEXT NOT NULL)")
DECKUNG = ("CREATE TABLE IF NOT EXISTS datev_deckung (finom_id TEXT PRIMARY KEY, sha256 TEXT NOT NULL UNIQUE, "
           "betrag INTEGER NOT NULL, regel TEXT NOT NULL, zeitpunkt TEXT NOT NULL, programm TEXT NOT NULL)")
# #499: Prüfsummen der Dateien im DATEV-Bestand, bei jedem Lauf ergänzt; gelesen nur von `_bei_datev`
DATEV_DATEI = "CREATE TABLE IF NOT EXISTS datev_datei (sha256 TEXT PRIMARY KEY)"
NAH, TRINKGELD = 3, Decimal("0.25")  # #499: so nah am Zahltag darf die Zahlung um so viel höher sein als der Beleg
FRIST = 20  # #499: ohne Rechnungsnummer oder Handgriff gefunden und weiter auseinander: womöglich die Rechnung eines anderen Monats
OHNE_FRIST = (*BESTAETIGT, "sammel-nummer", "teil")
KEIN_BELEG, FALSCHE_ZAHLUNG = "kein_beleg", "falsche_zahlung"  # #375: Gründe für „Stimmt nicht“
# Weitere Gründe: mitgelöster Beleg einer Sammelzahlung; danach neu zugeordnet; „Stimmt nicht“ zurückgenommen
_SAMMEL, _ZUGEORDNET, _ZURUECK = "sammelzahlung", "zugeordnet", "zurueck"
# #383: eine spätere Rechnung ersetzt den Eigenbeleg (ADR-0045), nie zurückzunehmen; #492: ein Beleg ersetzt den bisherigen der
# Zahlung (ADR-0051): nur das Paar trägt den Grund, ersetzt ist der Beleg, solange die Zahlung einen anderen hat (`_ersetzte`)
ERSETZT = "ersetzt"
_NUR_EIGEN = ("SELECT finom_id, min(sha256) AS sha256 FROM zuordnung GROUP BY finom_id "
              "HAVING SUM(regel != 'eigenbeleg') = 0")  # #383: Zahlungen, deren geltende Zuordnungen alle Eigenbelege sind
_UNVERAENDERBAR = "BEGIN SELECT RAISE(ABORT, 'Einträge sind unveränderbar'); END"
# Ohne finom_id: Marke „kein Beleg“ am Beleg (gilt 0: kein Beleg), sonst Stand des Paars; je Beleg oder Paar gilt die größte nr.
# `ausloeser` ist der Beleg, zu dem entschieden wurde, `vorgang` hält die Zeilen einer Entscheidung oder Zuordnung zusammen.
# `z_erledigt`: die Zahlung war schon beim Lösen anders erledigt; `b_vergeben`: 1 ein anderes Exemplar der Rechnung, 2 der Beleg
# selbst gehörte da auch zu einer anderen Zahlung (`_woanders`).
# `bezug`: der Vorgang, dessen Rücknahme diese Zeile schrieb; er ist damit zurückgenommen.
EINSPRUCH = ("CREATE TABLE IF NOT EXISTS einspruch (nr INTEGER PRIMARY KEY, vorgang INTEGER NOT NULL, ausloeser TEXT NOT NULL, "
             "finom_id TEXT, sha256 TEXT NOT NULL, gilt INTEGER NOT NULL CHECK (gilt IN (0, 1)), grund TEXT NOT NULL, "
             "betrag INTEGER, regel TEXT, z_erledigt INTEGER NOT NULL DEFAULT 0, b_vergeben INTEGER NOT NULL DEFAULT 0, "
             "bezug INTEGER, zeitpunkt TEXT NOT NULL, programm TEXT NOT NULL)",
             f"CREATE TRIGGER IF NOT EXISTS einspruch_kein_update BEFORE UPDATE ON einspruch FOR EACH ROW {_UNVERAENDERBAR}",
             f"CREATE TRIGGER IF NOT EXISTS einspruch_kein_delete BEFORE DELETE ON einspruch FOR EACH ROW {_UNVERAENDERBAR}",
             "CREATE TRIGGER IF NOT EXISTS einspruch_kein_ersetzen BEFORE INSERT ON einspruch FOR EACH ROW WHEN EXISTS "
             f"(SELECT 1 FROM einspruch WHERE nr = NEW.nr) {_UNVERAENDERBAR}")
_GELTENDE = ("CREATE TEMP VIEW zuordnung AS SELECT z.finom_id, z.sha256, COALESCE(e.betrag, z.betrag) AS betrag, "
             "COALESCE(e.regel, z.regel) AS regel, COALESCE(e.zeitpunkt, z.zeitpunkt) AS zeitpunkt, "
             "z.programm FROM main.zuordnung z LEFT JOIN main.einspruch e "
             "ON e.nr = (SELECT max(x.nr) FROM main.einspruch x WHERE x.finom_id = z.finom_id AND x.sha256 = z.sha256) "
             "WHERE COALESCE(e.gilt, 1) = 1")
_KEIN_BELEG = ("SELECT sha256, zeitpunkt FROM einspruch WHERE gilt = 0 AND nr IN "
               "(SELECT max(nr) FROM einspruch WHERE finom_id IS NULL GROUP BY sha256)")
AUTOMATIK = ("finanzamt",)  # #203: Arten der festen Erkennung; eine Zeile in `automatik_aus` heißt ausgeschaltet
AUTOMATIK_AUS = "CREATE TABLE IF NOT EXISTS automatik_aus (art TEXT PRIMARY KEY, zeitpunkt TEXT NOT NULL, programm TEXT NOT NULL)"
GRUND_FINANZAMT = (texte_de.TEXTE["zahlung.grund.finanzamt"], texte_de.TEXTE["automatik.erstattung"])  # Ausgang, Eingang
_IBAN = re.compile(r"[A-Z0-9]{15,34}")
KONTO = "iban:"  # #248: Schlüssel einer Regel am Gegenkonto; aus normiert() entsteht nie ein Doppelpunkt
ZWECK = "~zweck~"  # #351: Schlüssel einer Regel mit Stichwort: `<Konto oder Name>~zweck~<normiertes Stichwort>`; normiert() lässt keine Tilde zu
ZWECK_MIN, ZWECK_MAX = 4, 40  # Zeichen des normierten Stichworts: kürzere träfen zu viele Zahlungen


def lesend(pfad: Path) -> sqlite3.Connection:
    """Nur lesende Verbindung zu `bewegungen.sqlite`, in der `zuordnung` nur die geltenden Zeilen zeigt (#375)."""
    db = sqlite3.connect(f"{pfad.resolve().as_uri()}?mode=ro", uri=True, timeout=WARTEN)
    try:
        return _nur_geltende(db)
    except BaseException:
        db.close()
        raise


def _nur_geltende(db: sqlite3.Connection) -> sqlite3.Connection:
    """#375: legt für diese Verbindung eine Sicht über die Tabelle `zuordnung`; die Datei bleibt unverändert, geschrieben wird
    über `main.zuordnung`. Ohne Tabelle `einspruch` (alter Stand) gilt jede Zeile."""
    if db.execute("SELECT 1 FROM main.sqlite_master WHERE type = 'table' AND name = 'einspruch'").fetchone():
        db.execute(_GELTENDE)
    return db


def lies_kein_beleg(pfad: Path) -> dict[str, str]:
    """#375: Prüfsumme → Zeitpunkt der Belege, die als „kein Beleg“ markiert oder ersetzt (#492) sind. Nur lesend: ohne Datei
    oder Tabelle leer."""
    if not pfad.exists():
        return {}
    db = lesend(pfad)
    try:
        return _zaehlt_nicht(db)
    finally:
        db.close()


def lies_ersetzt(pfad: Path) -> dict[str, dict]:
    """#383, #492: Prüfsumme des ersetzten Belegs → {"zeit", "durch": Prüfsumme des neuen}: Eigenbelege, solange ihre jüngste
    Marke die Ersetzung ist, andere nach `_ersetzte`. Nur lesend: ohne Datei oder Tabelle leer."""
    if not pfad.exists():
        return {}
    db = lesend(pfad)
    try:
        if not db.execute("SELECT 1 FROM main.sqlite_master WHERE type = 'table' AND name = 'einspruch'").fetchone():
            return {}
        markiert = _markierte(db)
        return {s: z for s, z in _ersetzte(db).items() if s not in markiert} | {
            z[0]: {"zeit": z[1], "durch": z[2]} for z in db.execute(
                "SELECT sha256, zeitpunkt, ausloeser FROM einspruch WHERE gilt = 0 AND grund = ? AND nr IN "
                "(SELECT max(nr) FROM einspruch WHERE finom_id IS NULL GROUP BY sha256)", (ERSETZT,))}
    finally:
        db.close()


def lies_eigenbeleg_zahlungen(pfad: Path, ab: str, bis: str) -> list[dict]:
    """#383: Zahlungen, deren geltende Zuordnungen alle Eigenbelege sind (erledigt, EUR, Betrag ≠ 0, Tag von `ab` bis
    `bis`), in den Feldern von `lies_offene_zahlungen` und mit `sha256` des Eigenbelegs; neueste zuerst. Nur lesend: fehlt
    die Datei oder eine Tabelle, ist die Liste leer, und nichts wird angelegt."""
    if not pfad.exists():
        return []
    db = lesend(pfad)
    try:
        if {"transaktion", "zuordnung"} - {z[0] for z in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}:
            return []
        zeilen = db.execute(
            "SELECT t.finom_id, substr(t.datum, 1, 10) AS tag, t.betrag, t.gegenpartei, t.zweck, e.sha256 FROM transaktion t "
            f"JOIN ({_NUR_EIGEN}) e ON e.finom_id = t.finom_id WHERE t.status = 'Completed' AND t.waehrung = 'EUR' "
            "AND t.betrag != 0 AND tag BETWEEN ? AND ? ORDER BY tag DESC, t.finom_id", (ab, bis)).fetchall()
    finally:
        db.close()
    return [{"finom_id": f, "datum": d, "betrag": b, "gegenpartei": g, "zweck": z, "sha256": sha} for f, d, b, g, z, sha in zeilen]


def _markierte(db: sqlite3.Connection) -> dict[str, str]:
    da = db.execute("SELECT 1 FROM main.sqlite_master WHERE type = 'table' AND name = 'einspruch'").fetchone()
    return {z[0]: z[1] for z in db.execute(_KEIN_BELEG)} if da else {}


def _ersetzte(db: sqlite3.Connection) -> dict[str, dict]:
    """#492 (ADR-0051): von Hand ersetzte Belege → {"zeit", "durch"}, abgeleitet statt markiert: Die jüngste Entscheidung zu
    einem Paar des Belegs ist die Ersetzung, er gehört zu keiner Zahlung, und wo er ersetzt ist, gilt der neue (oder wer den ersetzte).
    Wird der neue gelöst, ist er damit von selbst wieder frei, und mit dessen Rücknahme wieder ersetzt."""
    if not db.execute("SELECT 1 FROM main.sqlite_master WHERE type = 'table' AND name = 'einspruch'").fetchone():
        return {}
    geltend = {(z[0], z[1]) for z in db.execute("SELECT finom_id, sha256 FROM zuordnung")}
    belege = {s for _, s in geltend}
    je_beleg: dict[str, list[tuple]] = {}
    for z in db.execute("SELECT sha256, finom_id, grund, regel, zeitpunkt, ausloeser FROM einspruch WHERE nr IN (SELECT max(nr) "
                        "FROM einspruch WHERE finom_id IS NOT NULL GROUP BY finom_id, sha256) ORDER BY nr"):
        je_beleg.setdefault(z[0], []).append(tuple(z)[1:])
    durch = {(f, s): neu for s, z in je_beleg.items() for f, grund, _, _, neu in z if grund == ERSETZT}

    def gilt(f: str, s: str) -> bool:
        gesehen = set()
        while (f, s) not in geltend:
            if s in gesehen or (f, s) not in durch:
                return False
            gesehen.add(s)
            s = durch[f, s]
        return True
    return {s: {"zeit": z[-1][3], "durch": z[-1][4]} for s, z in je_beleg.items()
            if z[-1][1] == ERSETZT and z[-1][2] != "eigenbeleg" and s not in belege
            and all(gilt(f, s) for f, grund, *_ in z if grund == ERSETZT)}


def _zaehlt_nicht(db: sqlite3.Connection) -> dict[str, str]:
    """#375, #492: markierte und ersetzte Belege → Zeitpunkt: nie im Paket, nie offen, nie ein Vorschlag."""
    return {s: z["zeit"] for s, z in _ersetzte(db).items()} | _markierte(db)


def iban(wert: str | None) -> str | None:
    """#248: die IBAN der Gegenpartei ohne Leerraum und groß; None, wenn sie nicht aus 15 bis 34 Buchstaben und Ziffern
    besteht."""
    kern = "".join((wert or "").split()).upper()
    return kern if _IBAN.fullmatch(kern) else None


def regel_schluessel(name: str | None, konto: str | None) -> str:
    """#248: Schlüssel der Regel „Kein Beleg nötig“ für alle: `iban:<IBAN>` mit gültigem Gegenkonto, sonst der normierte
    Name (#155)."""
    return KONTO + k if (k := iban(konto)) else normiert(name or "")


def zweck_schluessel(basis: str, stichwort: str) -> str | None:
    """#351: der Schlüssel der Regel `basis` mit Stichwort im Verwendungszweck; None, wenn das Stichwort zu kurz oder zu lang ist."""
    kern = normiert(stichwort)
    return basis + ZWECK + kern if ZWECK_MIN <= len(kern) <= ZWECK_MAX else None


def _passende_regel(schluessel, name: str | None, konto: str | None, zweck: str | None = None) -> str | None:
    """#248: der Schlüssel der Regel, die die Zahlung erledigt (Konto vor Name), sonst None. #351: Eine Regel mit Stichwort
    gilt nur, wenn der Verwendungszweck das Stichwort enthält (Groß-/Kleinschreibung und Trennzeichen egal)."""
    k = iban(konto)
    z = normiert(zweck or "")
    for basis in (KONTO + k if k else "", normiert(name or "")):
        if not basis:
            continue
        if basis in schluessel:
            return basis
        treffer = next((s for s in sorted(schluessel) if s.startswith(basis + ZWECK) and s[len(basis) + len(ZWECK):] in z), None)
        if treffer is not None:
            return treffer
    return None


def zahlungen(transaktionen: list[dict]) -> list[dict]:
    """Nur erledigte Zahlungen in EUR zählen; Beträge 0 bilden nie ein Paar (ordne_zu)."""
    return [t for t in transaktionen if t.get("status") == "Completed" and t.get("waehrung") == "EUR"]


def lies_offene_zahlungen(pfad: Path, ab: str, bis: str, regeln: bool = True) -> list[dict]:
    """Zahlungen ohne Beleg (#84): erledigt, EUR, Betrag ≠ 0, Datum von `ab` bis `bis` (JJJJ-MM-TT, beide eingeschlossen),
    weder zugeordnet noch „Kein Beleg nötig“ (einzeln, und mit `regeln` auch nicht durch eine Regel je Gegenpartei, #155); neueste zuerst. Nur lesend: fehlt die Datei oder `transaktion`, ist die Liste
    leer, und nichts wird angelegt (auch nicht in der Abnahme-Instanz)."""
    if not pfad.exists():
        return []
    db = lesend(pfad)
    try:
        da = {z[0] for z in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        if "transaktion" not in da:
            return []
        ohne = "".join(f" AND NOT EXISTS (SELECT 1 FROM {t} x WHERE x.finom_id = t.finom_id)"
                       for t in ("zuordnung", "ohne_beleg", "datev_deckung") if t in da)
        schluessel = {r[0] for r in db.execute("SELECT schluessel FROM ohne_beleg_regel")} if regeln and "ohne_beleg_regel" in da else set()
        automatisch = regeln and _finanzamt_an(db, da)
        zeilen = db.execute(
            "SELECT finom_id, substr(datum, 1, 10) AS tag, betrag, gegenpartei, zweck, iban FROM transaktion t "
            "WHERE status = 'Completed' AND waehrung = 'EUR' AND betrag != 0 AND tag BETWEEN ? AND ?" + ohne
            + " ORDER BY tag DESC, finom_id", (ab, bis)).fetchall()
    finally:
        db.close()
    return [{"finom_id": f, "datum": d, "betrag": b, "gegenpartei": g, "zweck": z} for f, d, b, g, z, i in zeilen
            if not (schluessel and _passende_regel(schluessel, g, i, z))  # #155, #248: Regel je Gegenpartei oder Konto, nur beim Lesen
            and not (automatisch and finanzbehoerde(g or "", z or ""))]  # #203: Finanzbehörden, nur beim Lesen


def _finanzamt_an(db: sqlite3.Connection, da: set[str]) -> bool:
    """#203: die Erkennung der Finanzbehörden ist an, solange `automatik_aus` keine Zeile `finanzamt` hat."""
    return "automatik_aus" not in da or db.execute("SELECT 1 FROM automatik_aus WHERE art = 'finanzamt'").fetchone() is None


def lies_automatik_aus(pfad: Path) -> set[str]:
    """#203: die ausgeschalteten Arten. Nur lesend: ohne Datei oder Tabelle leer (alles an)."""
    if not pfad.exists():
        return set()
    db = lesend(pfad)
    try:
        if "automatik_aus" not in {z[0] for z in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}:
            return set()
        return {z[0] for z in db.execute("SELECT art FROM automatik_aus")}
    finally:
        db.close()


def lies_regeln(pfad: Path) -> list[dict]:
    """#155: Regeln „Kein Beleg nötig“ je Gegenpartei, neueste zuerst. Nur lesend: ohne Datei oder Tabelle leer."""
    if not pfad.exists():
        return []
    db = lesend(pfad)
    try:
        if "ohne_beleg_regel" not in {z[0] for z in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}:
            return []
        zeilen = db.execute("SELECT schluessel, name, grund, zeitpunkt FROM ohne_beleg_regel "
                            "ORDER BY zeitpunkt DESC, rowid DESC").fetchall()
    finally:
        db.close()
    return [dict(zip(("schluessel", "name", "grund", "zeitpunkt"), z)) for z in zeilen]


def _regel(t: dict, a: Angaben, gelernt: dict[str, set[str]] | None = None, frueh: bool = False,
           serie: dict[str, set[str]] | None = None) -> str | None:
    """'nummer', 'name' oder None, wenn der Beleg kein Kandidat der Zahlung ist. EUR: Betrag exakt;
    Währung in KURS (#145): Euro-Betrag der Zahlung im Kursband, Zahltag höchstens NACH_FREMD Tage nach dem Beleg."""
    kurs = KURS.get(a.waehrung)
    if kurs is None and abs(a.brutto) * 100 != abs(t["betrag"]):
        return None
    if kurs is not None and not abs(a.brutto) * 100 * kurs[0] <= abs(t["betrag"]) <= abs(a.brutto) * 100 * kurs[1]:
        return None
    if a.art not in (("rechnung",) if t["betrag"] < 0 else ("rechnung", "gutschrift")):
        return None
    tage = (date.fromisoformat(t["datum"][:10]) - date.fromisoformat((a.datum or a.leistungsdatum)[:10])).days
    nummer = normiert(a.rechnungsnummer or "")
    if _nennt_nummer(t, nummer):
        return "nummer"  # #70: genannte Rechnungsnummer gilt auch außerhalb des Zeitfensters
    if not -(VOR_WEIT if frueh else VOR) <= tage <= (NACH if kurs is None else NACH_FREMD):
        return None
    woerter = namenswoerter(t.get("gegenpartei") or "", 4) | namenswoerter(t.get("zweck") or "", 4)
    gelernt = (gelernt or {}).get(normiert(t.get("gegenpartei") or ""), ())  # #72: Aussteller zum Banknamen aus bestätigten Paaren
    # #74: bei Eingängen steht der Kunde als Empfänger auf der eigenen Ausgangsrechnung
    for partei in (a.aussteller, a.empfaenger if t["betrag"] > 0 else None):
        namen = {partei, *(serie or {}).get(partei, ())} if partei else ()  # #246: frühere Aussteller derselben Serie
        if partei and (any(_nennt_name(woerter, n) for n in namen) or partei.lower() in gelernt):
            return "frueh" if tage < -VOR else "name"
    if tage < -VOR:
        return None  # #75: das frühe Fenster gilt nur mit Namenstreffer
    if kurs is not None:
        return None  # #137: ohne exakten Betrag tragen Zeit und Kursband allein nicht (Zahlungsdienst-Regel nur in EUR)
    gegen = (t.get("gegenpartei") or "").lower()
    return "zahlungsdienst" if any(d in gegen for d in ZAHLUNGSDIENSTE) else None  # #73: Händlername fehlt bei der Bank


def lerne_namen(transaktionen: list[dict], belege: list[tuple[str, Angaben]], paare) -> dict[str, set[str]]:
    gelernt: dict[str, set[str]] = {}
    bank, beleg = {t["finom_id"]: t for t in transaktionen}, dict(belege)
    for fid, sha in paare:
        if (t := bank.get(fid)) and (a := beleg.get(sha)) and a.aussteller and normiert(t.get("gegenpartei") or ""):
            gelernt.setdefault(normiert(t["gegenpartei"]), set()).add(a.aussteller.lower())
    return gelernt


def _nennt_name(woerter: set[str], partei: str) -> bool:
    """Ein Namenswort der Bank steht im Aussteller; #116: auch ohne Leerzeichen und Satzzeichen (EXAMPLEPAY.COM ↔ Example Pay)."""
    kompakt = normiert(partei).lower()
    # #226: gewöhnliche Beiwörter (online, group …) der Kontierung (#79) verbinden nie, auch nicht im Binnenwort
    return any(w in partei.lower() or w in kompakt for w in woerter - FIRMENBEIWOERTER)


def _nennt_nummer(t: dict, nummer: str) -> bool:
    """#71: die Rechnungsnummer (normiert) steht im Verwendungszweck oder im Feld der Gegenpartei."""
    return len(nummer) >= MIN_NUMMER and any(nummer in normiert(t.get(f) or "") for f in ("zweck", "gegenpartei"))


def vorschlaege(t: dict, kandidaten: list[dict], gelernt: dict[str, set[str]]) -> list[dict]:
    """#167: höchstens drei Vorschläge zur Zahlung `t` nach festen Regeln: Betrag gleich (EUR, Cent), Rechnungsnummer im
    Zweck, Name (Aussteller, sonst Absender) bei Gegenpartei oder Zweck bzw. gelernt (#72), dieser nur im Zeitfenster.
    Reihenfolge: Punkte (nummer 4, betrag 2, name 1), dann Abstand in Tagen, dann Prüfsumme."""
    treffer = []
    for k in kandidaten:
        if (b := _bewerte(t, k, gelernt))[0]:
            gruende, tage, rang = b
            treffer.append(((*rang, k["sha256"]), _vorschlag(k, gruende, tage)))
    return [v for _, v in sorted(treffer, key=lambda x: x[0])[:3]]


def zahlungsvorschlaege(kandidat: dict, zahlungen: list[dict], gelernt: dict[str, set[str]]) -> list[dict]:
    """#171: Umkehrung von `vorschlaege` mit derselben Bewertung: höchstens drei Zahlungen zum Beleg `kandidat`.
    Reihenfolge: Punkte, dann Abstand in Tagen, dann finom_id; `tage` = Zahltag − Belegdatum."""
    treffer = []
    for z in zahlungen:
        if (b := _bewerte(z, kandidat, gelernt))[0]:
            gruende, tage, rang = b
            treffer.append(((*rang, z["finom_id"]), {
                "finom_id": z["finom_id"], "gegenpartei": z.get("gegenpartei"), "zweck": z.get("zweck"),
                "betrag": z["betrag"], "datum": z.get("datum"), "gruende": gruende, "tage": tage}))
    return [v for _, v in sorted(treffer, key=lambda x: x[0])[:3]]


def _bewerte(t: dict, k: dict, gelernt: dict[str, set[str]]) -> tuple[list[str], int | None, tuple[int, int]]:
    """#167/#171: Gründe (nummer, betrag, name), Abstand in Tagen und Rang (−Punkte, |Abstand|) für Zahlung `t` und
    Beleg `k`. Name nur im Zeitfenster, auch gelernt (#72) oder über die Absenderdomain (#218)."""
    tage = _abstand(t, k)
    name = k.get("aussteller") or k.get("absender")
    gruende = [g for g, ja in (
        ("nummer", _nennt_nummer(t, normiert(k.get("nummer") or ""))),
        ("betrag", k.get("betrag") is not None and k["betrag"] == abs(t["betrag"])),
        ("name", tage is not None and -VOR_WEIT <= tage <= NACH and (bool(name) and (
            _nennt_name(namenswoerter(t.get("gegenpartei") or "", 4) | namenswoerter(t.get("zweck") or "", 4), name)
            or name.lower() in gelernt.get(normiert(t.get("gegenpartei") or ""), ())) or _nennt_domain(t, k.get("von"))))) if ja]
    punkte = sum({"nummer": 4, "betrag": 2, "name": 1}[g] for g in gruende)
    return gruende, tage, (-punkte, abs(tage) if tage is not None else 10 ** 6)


def _domain(adresse: str | None) -> str:
    """#218: der Name der Absenderdomain (shop@mail.beispiel-bahn.co.uk → BEISPIELBAHN, normiert); leer bei allgemeinen
    Mail-Anbietern, Versanddiensten oder unter `MIN_DOMAIN` Zeichen."""
    teile = (adresse or "").rpartition("@")[2].lower().split(".")
    if len(teile) > 2 and teile[-2] in ("co", "com", "org", "net", "gov", "ac", "or"):
        teile = teile[:-1]
    kern = normiert(teile[-2]) if len(teile) >= 2 else ""
    return kern if len(kern) >= MIN_DOMAIN and kern.lower() not in MAILDIENSTE else ""


def _nennt_domain(t: dict, adresse: str | None) -> bool:
    """#218: die Gegenpartei hat an einer Wortgrenze, auch im Binnenwort (StadtBeispielbahn), den Domainnamen
    (StadtBeispielbahn Pay ↔ beispielbahn.de; nicht bahn.de, das mitten im Wort stünde)."""
    woerter = re.findall(r"[^\W_]+", re.sub(r"(?<=[a-zß-ÿ])(?=[A-ZÀ-Þ])", " ", t.get("gegenpartei") or ""))
    return bool(kern := _domain(adresse)) and any(normiert("".join(woerter[i:])).startswith(kern) for i in range(len(woerter)))


def _vorschlag(k: dict, gruende: list[str], tage: int | None) -> dict:
    """#167: die Felder eines Vorschlags (auch eines Suchtreffers, #170), ohne Pfade und Mail-Kennungen."""
    return {"sha256": k["sha256"], "quelle": k["quelle"], "titel": k.get("aussteller") or k.get("absender"),
            "betreff": k.get("betreff"), "dateiname": k.get("dateiname"), "datum": k.get("datum"),
            "betrag": k.get("betrag"), "gruende": gruende, "tage": tage}


def _passt(wort: str, k: dict) -> bool:
    """#170: das Wort (normiert) steht in einem Suchfeld des Kandidaten, oder es ist ein Betrag gleich dem des Kandidaten
    in Cent. Ein Wort aus einem Zeichen zählt nur als ganzes Wort, sonst passte jeder Kandidat mit diesem Buchstaben."""
    kern, texte = normiert(wort), [str(k.get(f) or "") for f in _SUCHFELDER]
    if len(kern) == 1:
        im_text = any(kern in {normiert(x) for x in re.split(r"[\W_]+", text)} for text in texte)
    else:
        im_text = any(kern in normiert(text) for text in texte)
    m = _SUCHBETRAG.fullmatch(wort)
    return im_text or (m is not None and k.get("betrag") == int(m[1]) * 100 + int((m[2] or "0").ljust(2, "0")))


def suche(t: dict, kandidaten: list[dict], frage: str, ausser: set[str]) -> list[dict]:
    """#170: Kandidaten zur Frage nach festen Regeln: jedes Wort muss passen (`_passt`); Fragen unter 2 Zeichen ergeben
    nichts, Kandidaten aus `ausser` (die Vorschläge) fehlen. Reihenfolge: Abstand in Tagen (ohne Datum zuletzt), dann
    Prüfsumme; höchstens `SUCHE_MAX`. Felder wie bei den Vorschlägen, `gruende` leer."""
    woerter = [w for w in frage.split() if normiert(w)]
    if len(frage.strip()) < 2 or not woerter:
        return []
    treffer = []
    for k in kandidaten:
        if k["sha256"] not in ausser and all(_passt(w, k) for w in woerter):
            tage = _abstand(t, k)
            treffer.append(((tage is None, abs(tage or 0), k["sha256"]), _vorschlag(k, [], tage)))
    return [v for _, v in sorted(treffer, key=lambda x: x[0])[:SUCHE_MAX]]


def _abstand(t: dict, k: dict) -> int | None:
    """#167: Zahltag − Belegdatum in Tagen; ohne lesbares Datum None (dann zählt der Name nicht)."""
    try:
        return (_tag(t["datum"]) - _tag(k["datum"])).days
    except (KeyError, TypeError, ValueError):
        return None


def _ohne_eigenbeleg(belege: list[tuple[str, Angaben]]) -> list[tuple[str, Angaben]]:
    """#361: Ein Eigenbeleg gehört nur zu der Zahlung, für die er erstellt wurde; die Regeln hängen ihn an keine andere."""
    return [(s, a) for s, a in belege if a.hinweis != "eigenbeleg"]


def ordne_zu(transaktionen: list[dict], belege: list[tuple[str, Angaben]], vergeben: set[str], bestaetigt=(),
             gesperrt=frozenset()) -> list[tuple]:
    """Neue Paare (finom_id, sha256, betrag in Cent, regel): nur wenn Zahlung und Beleg je genau einen Kandidaten haben.
    #72: Banknamen lernt sie aus `bestaetigt` und den Nummern-Paaren dieses Laufs. #168: danach die Regel „eindeutig“.
    #375: Paare in `gesperrt` (als falsch gelöst) sind keine Kandidaten.
    #361: ohne Eigenbelege (`_ohne_eigenbeleg`)."""
    belege = _ohne_eigenbeleg(belege)
    erste = _paare(transaktionen, belege, vergeben, lerne_namen(transaktionen, belege, bestaetigt), gesperrt)
    paare = _paare(transaktionen, belege, vergeben, lerne_namen(transaktionen, belege, [*bestaetigt, *(p[:2] for p in erste if p[3] == "nummer")]), gesperrt)
    return sorted(paare + _eindeutig(transaktionen, belege, vergeben | {x for p in paare for x in p[:2]}, gesperrt))


def _eindeutig(transaktionen: list[dict], belege: list[tuple[str, Angaben]], vergeben: set[str], gesperrt=frozenset()) -> list[tuple]:
    """#168: Paar ohne Namen oder Nummer für noch offene Zahlungen und freie Belege: beide in EUR, Betrag exakt, Art passt,
    Zahltag 0 bis EINDEUTIG_NACH Tage nach dem Belegdatum, und im weiten Fenster (Belegdatum WEIT_VOR Tage nach bis WEIT_NACH
    Tage vor dem Zahltag) hat die Zahlung nur diesen Beleg gleichen Betrags und passender Art, der Beleg nur diese Zahlung."""
    offen = [t for t in zahlungen(transaktionen) if t["finom_id"] not in vergeben and t.get("datum") and t["betrag"]]
    frei = [(s, a) for s, a in _einzeln(belege, vergeben) if s not in vergeben and a.brutto and (a.datum or a.leistungsdatum)]
    weit = [(t, s, a, tage) for t in offen for s, a in frei
            if (t["finom_id"], s) not in gesperrt and abs(a.brutto) * 100 == abs(t["betrag"]) and a.art in (("rechnung",) if t["betrag"] < 0 else ("rechnung", "gutschrift"))
            and -WEIT_VOR <= (tage := (_tag(t["datum"]) - _tag(a.datum or a.leistungsdatum)).days) <= WEIT_NACH]
    je_zahlung = Counter(k[0]["finom_id"] for k in weit)
    je_beleg = Counter(k[1] for k in weit)
    return [(t["finom_id"], s, abs(t["betrag"]), "eindeutig") for t, s, a, tage in weit
            if a.waehrung == "EUR" and 0 <= tage <= EINDEUTIG_NACH and je_zahlung[t["finom_id"]] == 1 and je_beleg[s] == 1]


def ordne_datev_zu(transaktionen: list[dict], belege: list[tuple[str, Angaben]], bestand: list[tuple[str, Angaben]],
                   vergeben: set[str], bestaetigt=(), gesperrt=frozenset()) -> list[tuple]:
    """#156: Paare (finom_id, sha256, betrag in Cent, regel) mit Bestandsdateien nach denselben Regeln wie `ordne_zu`.
    Archiv-Belege konkurrieren mit (mehrdeutig bleibt offen), bilden hier aber nie ein Paar."""
    eigene = {s for s, _ in bestand} - {s for s, _ in belege}
    return [p for p in ordne_zu(transaktionen, [*belege, *bestand], vergeben, bestaetigt, gesperrt) if p[1] in eigene]


def lies_bestand(ordner: Path, regeln: Regeln, lesen=None) -> list[tuple[str, Angaben]]:
    """#156: (sha256, Angaben) je Datei im DATEV-Bestand, nur lesend; fehlt der Ordner: FileNotFoundError. `lesen` statt
    `auslesen.lies`: gemerkte Angaben (#502)."""
    if not ordner.is_dir():
        raise FileNotFoundError("Bestandsordner fehlt")
    aus: dict[str, Angaben] = {}
    for pfad in sorted(p for p in ordner.rglob("*") if p.is_file() and not p.name.startswith(".")):
        daten = pfad.read_bytes()
        sha = hashlib.sha256(daten).hexdigest()
        if sha not in aus:
            aus[sha] = (lesen or lies)(daten, pfad.name, regeln)
    return list(aus.items())


def zaehle_datev(pfad: Path, ab: str, bis: str) -> int:
    """#156: Zahlungen wie `lies_offene_zahlungen`, deren Beleg im DATEV-Bestand liegt. Nur lesend, legt nichts an."""
    if not pfad.exists():
        return 0
    db = lesend(pfad)
    try:
        da = {z[0] for z in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        if {"transaktion", "datev_deckung"} - da:
            return 0
        ohne = "".join(f" AND NOT EXISTS (SELECT 1 FROM {t} x WHERE x.finom_id = t.finom_id)"
                       for t in ("zuordnung", "ohne_beleg") if t in da)
        return db.execute(
            "SELECT count(*) FROM transaktion t JOIN datev_deckung d ON d.finom_id = t.finom_id WHERE t.status = 'Completed' "
            "AND t.waehrung = 'EUR' AND t.betrag != 0 AND substr(t.datum, 1, 10) BETWEEN ? AND ?" + ohne, (ab, bis)).fetchone()[0]
    finally:
        db.close()


def _einzeln(belege: list[tuple[str, Angaben]], vergeben: set[str]) -> list[tuple[str, Angaben]]:
    """#103: Dateien mit gleicher Rechnungsnummer, gleichem Aussteller, Empfänger, Betrag, Datum und Art sind eine Rechnung:
    die kleinste Kennung vertritt sie, die anderen entfallen; ist eine davon schon vergeben, gilt die Rechnung als vergeben.
    Ohne Rechnungsnummer wird nie zusammengefasst."""
    gruppen = _rechnungen(belege)
    weg = {s for g in gruppen for s in sorted(g)[1:]} | {s for g in gruppen if vergeben & set(g) for s in g}
    return [(s, a) for s, a in belege if s not in weg]


def _rechnungen(belege: list[tuple[str, Angaben]]) -> list[list[str]]:
    """#103: die Prüfsummen je Rechnung mit Rechnungsnummer (Merkmale wie in `_einzeln`)."""
    gruppen: dict[tuple, list[str]] = {}
    for s, a in belege:
        if nummer := normiert(a.rechnungsnummer or ""):
            gruppen.setdefault((nummer, normiert(a.aussteller or ""), normiert(a.empfaenger or ""), a.brutto,
                                a.datum or a.leistungsdatum, a.art, a.waehrung), []).append(s)
    return list(gruppen.values())


def ganze_rechnung(gesperrt: set[tuple[str, str]], belege: list[tuple[str, Angaben]]) -> set[tuple[str, str]]:
    """#375: Gehört eine Datei nicht zu einer Zahlung, dann auch keine andere Datei derselben Rechnung: `gesperrt` samt diesen."""
    return gesperrt | {(f, s) for g in _rechnungen(belege) for f, b in gesperrt if b in g for s in g}


def _paare(transaktionen: list[dict], belege: list[tuple[str, Angaben]], vergeben: set[str], gelernt: dict,
           gesperrt=frozenset()) -> list[tuple]:
    offen = [t for t in zahlungen(transaktionen) if t["finom_id"] not in vergeben and t.get("datum") and t["betrag"]]
    frei = [(s, a) for s, a in _einzeln(belege, vergeben) if s not in vergeben and a.brutto and a.waehrung in ("EUR", *KURS)
            and (a.datum or a.leistungsdatum)]
    serie = _serien(belege)
    # Mit frühem Fenster sind die gewohnten Kandidaten genau die mit einer anderen Regel als „frueh“.
    weit = [(t, s, r, _tag(t["datum"]), _tag(a.datum or a.leistungsdatum))
            for t in offen for s, a in frei if (t["finom_id"], s) not in gesperrt and (r := _regel(t, a, gelernt, True, serie))]
    kandidaten = [k for k in weit if k[2] != "frueh"]
    belegt_z, belegt_b = {k[0]["finom_id"] for k in kandidaten}, {k[1] for k in kandidaten}
    # #75: frühes Fenster nur für Zahlungen und Belege ohne gewohnten Kandidaten, und nur bei genau einem Kandidaten (EUR)
    waehrung = {s: a.waehrung for s, a in frei}
    frueh = [k for k in weit if k[2] == "frueh" and k[0]["finom_id"] not in belegt_z and k[1] not in belegt_b]
    kandidaten += [k for k in frueh if waehrung[k[1]] not in KURS
                   and sum(x[0] is k[0] for x in frueh) == 1 and sum(x[1] == k[1] for x in frueh) == 1]
    kandidaten += _gleichwertig(weit, dict(frei))
    je_zahlung: dict[str, list] = {}
    je_beleg: dict[str, list] = {}
    for k in kandidaten:
        je_zahlung.setdefault(k[0]["finom_id"], []).append(k)
        je_beleg.setdefault(k[1], []).append(k)
    return sorted((k[0]["finom_id"], k[1], abs(k[0]["betrag"]), k[2]) for k in kandidaten
                  if _beste(je_zahlung[k[0]["finom_id"]], k, 4) and _beste(je_beleg[k[1]], k, 3))


def _serien(belege: list[tuple[str, Angaben]]) -> dict[str, set[str]]:
    """#246: Aussteller → andere Aussteller mit Rechnungsnummern derselben Serie (gleiche Buchstaben-Vorsilbe ab SERIE_MIN
    Zeichen), etwa nach dem Wechsel des Rechtsträgers bei gleichem Rechnungskonto."""
    gruppen: dict[str, set[str]] = {}
    for _, a in belege:
        if a.aussteller and len(vorsilbe := re.match(r"[A-Z]*", normiert(a.rechnungsnummer or "")).group()) >= SERIE_MIN:
            gruppen.setdefault(vorsilbe, set()).add(a.aussteller)
    return {n: g - {n} for g in gruppen.values() if len(g) > 1 for n in g}


def _gleichwertig(weit: list, frei: dict[str, Angaben]) -> list:
    """#75: gleichwertige Gruppe aus n >= 2 Zahlungen und n Rechnungen gleichen Ausstellers, Betrags und Währung: jede Zahlung
    passt per Regel „frueh“ zu jeder Rechnung, keine hat einen weiteren Kandidaten (gewohnt oder früh). Dann paarweise
    Zahltag aufsteigend zu Belegdatum aufsteigend, bei Gleichstand nach Kennung. Das Paar ist vertauschbar."""
    zu_beleg: dict[str, set[str]] = {}
    zu_zahlung: dict[str, set[str]] = {}
    for k in weit:
        zu_beleg.setdefault(k[0]["finom_id"], set()).add(k[1])
        zu_zahlung.setdefault(k[1], set()).add(k[0]["finom_id"])
    kante = {(k[0]["finom_id"], k[1]): k for k in weit}
    paare, gesehen = [], set()
    for fid, belege in zu_beleg.items():
        if fid in gesehen:
            continue
        gruppe = set().union(*(zu_zahlung[s] for s in belege))
        gesehen |= gruppe
        if len(belege) < 2 or len(gruppe) != len(belege) or any(zu_beleg[z] != belege for z in gruppe):
            continue
        if any(kante[z, s][2] != "frueh" for z in gruppe for s in belege):
            continue
        if len({(normiert(frei[s].aussteller or ""), frei[s].brutto, frei[s].waehrung) for s in belege}) != 1:
            continue
        erste = next(iter(belege))
        zahl = sorted(gruppe, key=lambda z: (kante[z, erste][3], z))
        bel = sorted(belege, key=lambda s: (kante[fid, s][4], s))
        paare += [kante[z, s] for z, s in zip(zahl, bel)]
    return paare


def _tag(text: str) -> date:
    return date.fromisoformat(text[:10])


def _beste(konkurrenz: list, k: tuple, achse: int) -> bool:
    """#69: `k` ist einziger Kandidat, oder strikt der mit der besten Regel und dem kleinsten Tagesabstand zwischen Zahltag
    und Belegdatum, und jeder Konkurrent liegt auf `achse` (3 Zahltag, 4 Belegdatum) mindestens MONAT_ABSTAND Tage entfernt
    (andere Monatsrechnung). Sonst bleibt es mehrdeutig."""
    andere = [x for x in konkurrenz if x is not k]
    if k[2] == "zahlungsdienst" or any(x[2] == "zahlungsdienst" for x in andere):
        return not andere  # #73: Betrag und Zeit allein tragen nur bei genau einem Kandidaten
    if k[2] == "nummer" and all(x[2] != "nummer" for x in andere):
        return True  # #70: genannte Rechnungsnummer entscheidet allein, Namenstreffer desselben Betrags stören nicht
    rang = lambda x: (x[2] != "nummer", abs((x[3] - x[4]).days))
    return all(rang(k) < rang(x) and abs((x[achse] - k[achse]).days) >= MONAT_ABSTAND for x in andere)


def lies_euro(pfad: Path) -> dict[str, int]:
    """#145: SHA-256 -> Summe von `zuordnung.betrag` in Cent (jede Regel, auch mehrere Zeilen je Beleg). Nur lesend:
    fehlt die Datei oder `zuordnung`, ist das Ergebnis leer, und nichts wird angelegt."""
    if not pfad.exists():
        return {}
    db = lesend(pfad)
    try:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'zuordnung'").fetchone():
            return {}
        return dict(db.execute("SELECT sha256, sum(betrag) FROM zuordnung GROUP BY sha256").fetchall())
    finally:
        db.close()


def lies_zahlungen(pfad: Path) -> dict[str, list[dict]]:
    """#469: SHA-256 -> zugeordnete Zahlungen [{"datum": JJJJ-MM-TT, "betrag": Cent}] (Betrag der Zuordnung, jede Regel) nach
    Datum, dann finom_id. Nur lesend: fehlt die Datei, `zuordnung` oder `transaktion`, ist das Ergebnis leer."""
    if not pfad.exists():
        return {}
    db = lesend(pfad)
    try:
        if {"zuordnung", "transaktion"} - {z[0] for z in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}:
            return {}
        zeilen = db.execute("SELECT z.sha256, substr(t.datum, 1, 10) AS tag, z.betrag FROM zuordnung z JOIN transaktion t "
                            "ON t.finom_id = z.finom_id ORDER BY z.sha256, tag, z.finom_id").fetchall()
    finally:
        db.close()
    je_beleg: dict[str, list[dict]] = {}
    for sha, tag, betrag in zeilen:
        je_beleg.setdefault(sha, []).append({"datum": tag, "betrag": abs(betrag)})
    return je_beleg


def _passt_zur_zahlung(z) -> bool:
    """#499: Gehört der Beleg so sicher zur Zahlung, dass sie mit ihm erledigt ist? Sonst hängt womöglich die Rechnung des
    Vorjahrs oder Vormonats an ihr. Datum und Betrag dürfen nicht klar abweichen (ADR-0052); nur Paare aus
    OHNE_FRIST liegen mehr als FRIST Tage auseinander. Der Betrag zählt nicht bei Sammel- und Teilzahlungen; höchstens NAH
    Tage neben der Zahlung darf sie um TRINKGELD höher sein. Ohne Kursdatei gilt für Fremdwährung das weite Band."""
    from . import abgleich, kurse  # abgleich braucht dieses Modul

    _, _, regel, tag, betrag, text = z
    try:
        a = _aus_json(text)
    except Exception:  # noch nicht gelesen oder beschädigt: nichts zu vergleichen
        return regel in OHNE_FRIST
    belegtag = a.datum or a.leistungsdatum
    abstand = abs((_tag(tag) - _tag(belegtag)).days) if belegtag else None
    if regel not in OHNE_FRIST and (abstand is None or abstand > FRIST):
        return False
    if regel.startswith("sammel") or regel == "teil":
        a = replace(a, brutto=None)
    elif regel not in OHNE_FRIST and (not a.brutto or (a.waehrung or "EUR") not in {"EUR", *KURS}):
        return False  # von selbst gefunden, und der Betrag ist nicht prüfbar
    mehr = abgleich.abweichung({"datum": tag, "betrag": betrag}, a, kurse.Kurse([]))
    if mehr is None:
        return True
    brutto = mehr["beleg"]["betrag"]
    return (mehr["was"] == "betrag" and abstand is not None and abstand <= NAH and mehr["beleg"]["waehrung"] == "EUR"
            and 0 <= abs(betrag) - brutto <= TRINKGELD * brutto)


def _bei_datev(db: sqlite3.Connection) -> tuple[set[str], set[str], set[str]]:
    """#499: (Zahlungen, Belege, unklare Belege). Die ersten beiden sind erledigt, weil der geltend zugeordnete Beleg mit gleicher Prüfsumme im DATEV-Bestand
    liegt (`datev_datei`), zu seiner Zahlung passt und nicht schon eine andere deckt (`datev_deckung`). Mail und Datei derselben Rechnung:
    eine genügt; eine Sammelzahlung erst, wenn alle dort liegen. Ohne Tabelle (alter Stand) leer. Beim Lesen abgeleitet: Nach dem
    Lösen des Belegs ist die Zahlung wieder offen. Unklar: liegt dort, gehört aber nicht sicher zu einer Zahlung (auch ganz
    ohne, etwa nach dem Lösen); nie noch einmal ins Paket."""
    da = {z[0] for z in db.execute("SELECT name FROM main.sqlite_master WHERE type = 'table'")}
    if {"zuordnung", "datev_datei", "beleg_angaben", "transaktion"} - da:
        return set(), set(), set()
    zeilen = db.execute(
        "SELECT z.finom_id, z.sha256, z.regel, t.datum, t.betrag, b.angaben FROM zuordnung z JOIN transaktion t ON t.finom_id = "
        "z.finom_id LEFT JOIN beleg_angaben b ON b.sha256 = z.sha256 WHERE z.sha256 IN (SELECT sha256 FROM datev_datei)").fetchall()
    deckung = {z[0]: z[1] for z in db.execute("SELECT sha256, finom_id FROM datev_deckung")} if "datev_deckung" in da else {}
    # ein Beleg zählt nur, wenn er zu jeder seiner Zahlungen passt; sonst verschwände die andere mit ihm
    weg = {z[1] for z in zeilen if deckung.get(z[1], z[0]) != z[0] or not _passt_zur_zahlung(z)}
    paare = {(z[0], z[1]) for z in zeilen if z[1] not in weg}
    fehlt = {z[0] for z in db.execute("SELECT finom_id, sha256 FROM zuordnung WHERE regel LIKE 'sammel%'") if (z[0], z[1]) not in paare}
    erledigt = {s for _, s in paare}
    return {f for f, _ in paare} - fehlt, erledigt, {z[0] for z in db.execute("SELECT sha256 FROM datev_datei")} - erledigt


def lies_bei_datev(pfad: Path) -> tuple[set[str], set[str]]:
    """#499: Prüfsummen im DATEV-Bestand: (erledigt, unklar), siehe `_bei_datev`. Nur lesend."""
    if not pfad.exists():
        return set(), set()
    db = lesend(pfad)
    try:
        return _bei_datev(db)[1:]
    finally:
        db.close()


def _gedeckte(db: sqlite3.Connection) -> set[str]:
    """#156, #499: Zahlungen, deren Beleg schon bei DATEV liegt: aus `datev_deckung` und abgeleitet (`_bei_datev`)."""
    da = db.execute("SELECT 1 FROM main.sqlite_master WHERE type = 'table' AND name = 'datev_deckung'").fetchone()
    return ({z[0] for z in db.execute("SELECT finom_id FROM datev_deckung")} if da else set()) | _bei_datev(db)[0]


def lies_alle_zahlungen(pfad: Path) -> list[dict]:
    """#511: alle Zahlungen (erledigt, EUR, Betrag ≠ 0, mit Datum), neueste zuerst, in den Feldern von `lies_offene_zahlungen`, dazu
    `belege` (Prüfsummen der geltenden Zuordnungen), `eigenbeleg` (alle davon Eigenbelege) und `datev` (`_gedeckte`). Nur
    lesend: fehlt die Datei oder `transaktion`, ist die Liste leer, und nichts wird angelegt."""
    if not pfad.exists():
        return []
    db = lesend(pfad)
    try:
        da = {z[0] for z in db.execute("SELECT name FROM main.sqlite_master WHERE type = 'table'")}
        if "transaktion" not in da:
            return []
        gedeckt, je_zahlung = _gedeckte(db), {}
        if "zuordnung" in da:
            for f, sha, regel in db.execute("SELECT finom_id, sha256, regel FROM zuordnung ORDER BY finom_id, sha256"):
                je_zahlung.setdefault(f, []).append((sha, regel))
        zeilen = db.execute("SELECT finom_id, substr(datum, 1, 10) AS tag, betrag, gegenpartei, zweck FROM transaktion WHERE "
                            "status = 'Completed' AND waehrung = 'EUR' AND betrag != 0 AND datum IS NOT NULL ORDER BY tag DESC, finom_id").fetchall()
    finally:
        db.close()
    return [{"finom_id": f, "datum": d, "betrag": b, "gegenpartei": g, "zweck": z, "datev": f in gedeckt,
             "belege": [s for s, _ in je_zahlung.get(f, [])],
             "eigenbeleg": f in je_zahlung and all(r == "eigenbeleg" for _, r in je_zahlung[f])} for f, d, b, g, z in zeilen]


def lies_datev_doppel(pfad: Path) -> tuple[set[str], set[str]]:
    """#450: (ganz, teils): Prüfsummen geltend zugeordneter Belege, deren Zahlungen alle bzw. nur zum Teil schon durch
    den DATEV-Bestand gedeckt sind (`_gedeckte`); #499: ganz auch, wer selbst dort liegt. Nur lesend: fehlt die Datei oder
    die Tabelle, ist beides leer."""
    if not pfad.exists():
        return set(), set()
    db = lesend(pfad)
    try:
        if not db.execute("SELECT 1 FROM main.sqlite_master WHERE type = 'table' AND name = 'zuordnung'").fetchone():
            return set(), set()
        gedeckt, ganz = _gedeckte(db), _bei_datev(db)[1]
        je_beleg: dict[str, set[str]] = {}
        for f, s in db.execute("SELECT finom_id, sha256 FROM zuordnung"):
            je_beleg.setdefault(s, set()).add(f)
    finally:
        db.close()
    ganz |= {s for s, z in je_beleg.items() if z <= gedeckt}
    return ganz, {s for s, z in je_beleg.items() if z & gedeckt} - ganz


def lies_datev_quartal(pfad: Path, von, bis) -> dict:
    """#491: Zahlungen von `von` bis `bis`, deren Beleg schon bei DATEV liegt (`_gedeckte`): {"anzahl", "einnahmen",
    "ausgaben"} in Cent. Nur lesend: fehlt die Datei oder eine Tabelle, ist alles 0."""
    leer = {"anzahl": 0, "einnahmen": 0, "ausgaben": 0}
    if not pfad.exists():
        return leer
    db = lesend(pfad)
    try:
        if not db.execute("SELECT 1 FROM main.sqlite_master WHERE type = 'table' AND name = 'transaktion'").fetchone():
            return leer
        gedeckt = _gedeckte(db)
        betraege = [b for f, b in db.execute(
            "SELECT finom_id, betrag FROM transaktion WHERE status = 'Completed' AND waehrung = 'EUR' AND betrag != 0 "
            "AND substr(datum, 1, 10) BETWEEN ? AND ?", (str(von), str(bis))) if f in gedeckt]
    finally:
        db.close()
    return {"anzahl": len(betraege), "einnahmen": sum(b for b in betraege if b > 0),
            "ausgaben": -sum(b for b in betraege if b < 0)}


def lies_teilzahlungen(pfad: Path) -> dict[str, dict]:
    """#5: Belege, die erst teilweise bezahlt sind: alle Zeilen Regel 'teil', Brutto (jüngster Zwischenstand)
    bekannt und positiv, Summe kleiner als der Rechnungsbetrag. Je sha256 {"rechnungsbetrag": Cent, "zahlungen":
    [{"datum", "betrag"}]} nach Datum, dann finom_id. Nur lesend: fehlt die Datei oder `zuordnung`, `beleg_angaben` oder
    `transaktion`, ist das Ergebnis leer, und nichts wird angelegt."""
    if not pfad.exists():
        return {}
    db = lesend(pfad)
    try:
        if {"zuordnung", "beleg_angaben", "transaktion"} - {z[0] for z in db.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'")}:
            return {}
        zeilen = db.execute(
            "SELECT z.sha256, substr(t.datum, 1, 10) AS tag, z.betrag FROM zuordnung z "
            "JOIN transaktion t ON t.finom_id = z.finom_id WHERE z.sha256 IN (SELECT sha256 FROM zuordnung "
            "GROUP BY sha256 HAVING SUM(regel != 'teil') = 0) ORDER BY z.sha256, tag, z.finom_id").fetchall()
        angaben = dict(db.execute("SELECT sha256, angaben FROM beleg_angaben").fetchall())  # #446: jüngster Stand
    finally:
        db.close()
    je_beleg = {}
    for sha, tag, betrag in zeilen:
        je_beleg.setdefault(sha, []).append({"datum": tag, "betrag": betrag})
    teile = {}
    for sha, liste in je_beleg.items():
        try:
            a = _aus_json(angaben[sha])
        except Exception:  # kein oder beschädigter Zwischenstand: Brutto unbekannt
            continue
        if a.brutto is not None and a.brutto > 0 and sum(z["betrag"] for z in liste) < _cent(a):
            teile[sha] = {"rechnungsbetrag": _cent(a), "zahlungen": liste}
    return teile


def _grund(t: dict, a: Angaben) -> str | None:
    """#140: wie _regel, nur ohne Betragsvergleich und nur für Rechnungen in EUR mit Brutto > 0: 'nummer', 'name' oder None."""
    if a.art != "rechnung" or a.waehrung != "EUR" or not a.brutto or a.brutto <= 0 or not (a.datum or a.leistungsdatum):
        return None
    tage = (date.fromisoformat(t["datum"][:10]) - date.fromisoformat((a.datum or a.leistungsdatum)[:10])).days
    if not -VOR <= tage <= NACH:
        return None
    nummer = normiert(a.rechnungsnummer or "")
    if _nennt_nummer(t, nummer):
        return "nummer"
    woerter = namenswoerter(t.get("gegenpartei") or "", 4) | namenswoerter(t.get("zweck") or "", 4)
    return "name" if a.aussteller and _nennt_name(woerter, a.aussteller) else None


def _cent(a: Angaben) -> int:
    return int(abs(a.brutto) * 100)


def _offen_und_frei(transaktionen: list[dict], belege: list[tuple[str, Angaben]], vergeben: set[str]) -> tuple[list, list]:
    """Offene Zahlungen und freie Belege wie in ordne_zu."""
    offen = [t for t in zahlungen(transaktionen) if t["finom_id"] not in vergeben and t.get("datum") and t["betrag"]]
    frei = [(s, a) for s, a in belege if s not in vergeben and a.brutto and a.waehrung == "EUR"
            and (a.datum or a.leistungsdatum)]
    return offen, frei


def _loesungen(t: dict, frei: list[tuple[str, Angaben]]) -> list[dict[str, str]] | None:
    """Lösungen einer Zahlung als {sha256: Grund}: 2 bis MAX_SAMMEL Belege eines Ausstellers, Brutto-Summe = Betrag;
    None, wenn eine Gruppe mehr als MAX_KANDIDATEN Belege hat (dann wird nichts gerechnet)."""
    gruppen: dict[str, list] = {}
    for s, a in frei:
        if grund := _grund(t, a):
            gruppen.setdefault(normiert(a.aussteller), []).append((s, _cent(a), grund))
    if any(len(g) > MAX_KANDIDATEN for g in gruppen.values()):
        return None
    return [{s: g for s, _, g in kombi} for gruppe in gruppen.values() for n in range(2, MAX_SAMMEL + 1)
            for kombi in combinations(gruppe, n) if sum(c for _, c, _ in kombi) == abs(t["betrag"])]


def ordne_sammel_zu(transaktionen: list[dict], belege: list[tuple[str, Angaben]], vergeben: set[str],
                    gesperrt=frozenset()) -> list[tuple]:
    """Sammelzahlung (#140): neue Zeilen (finom_id, sha256, Brutto in Cent, 'sammel-nummer'/'sammel-name'), je Beleg der
    Lösung eine; nur wenn die Lösung eindeutig ist und keiner ihrer Belege in einer Lösung einer anderen Zahlung vorkommt."""
    belege = _ohne_eigenbeleg(belege)
    offen, frei = _offen_und_frei(transaktionen, belege, vergeben)
    eins = {s for t in offen for s, a in frei if (t["finom_id"], s) not in gesperrt and _regel(t, a)}  # 1:1-Kandidaten gehören der 1:1-Regel
    frei = [(s, a) for s, a in frei if s not in eins and normiert(a.aussteller or "")]
    gewaehlt, vorkommen = {}, Counter()
    for t in offen:
        loesungen = _loesungen(t, [f for f in frei if (t["finom_id"], f[0]) not in gesperrt]) or []
        vorkommen.update({s for l in loesungen for s in l})
        nummer = [l for l in loesungen if set(l.values()) == {"nummer"}]
        if len(nummer) == 1:
            gewaehlt[t["finom_id"]] = (nummer[0], "sammel-nummer")
        elif len(loesungen) == 1 and not nummer:
            gewaehlt[t["finom_id"]] = (loesungen[0], "sammel-name")
    cent = {s: _cent(a) for s, a in frei}
    return sorted((f, s, cent[s], regel) for f, (l, regel) in gewaehlt.items() if all(vorkommen[s] == 1 for s in l)
                  for s in l)


def ordne_teil_zu(transaktionen: list[dict], belege: list[tuple[str, Angaben]], vergeben: set[str],
                  teile: dict[str, int], gesperrt=frozenset()) -> list[tuple]:
    """Teilzahlung (#140): neue Zeilen (finom_id, sha256, Zahlbetrag in Cent, 'teil'); der Zweck nennt die Nummer genau
    eines Belegs; je Beleg alle neuen Teile oder keiner, bisherige Teile (`teile`) plus neue höchstens Brutto."""
    belege = _ohne_eigenbeleg(belege)
    offen, frei = _offen_und_frei(transaktionen, belege, vergeben)
    neu: dict[str, list[dict]] = {}
    for t in offen:
        if any((t["finom_id"], s) not in gesperrt and _regel(t, a) for s, a in frei):
            continue
        zweck = normiert(t.get("zweck") or "")
        genannt = [(s, a) for s, a in belege if len(n := normiert(a.rechnungsnummer or "")) >= MIN_NUMMER and n in zweck]
        if len(genannt) != 1:
            continue
        s, a = genannt[0]
        if (t["finom_id"], s) in gesperrt or (s in vergeben and s not in teile) or _grund(t, a) != "nummer" or abs(t["betrag"]) >= _cent(a):
            continue
        neu.setdefault(s, []).append(t)
    angaben = dict(belege)
    return sorted((t["finom_id"], s, abs(t["betrag"]), "teil") for s, ts in neu.items()
                  if teile.get(s, 0) + sum(abs(t["betrag"]) for t in ts) <= _cent(angaben[s]) for t in ts)


def _als_json(a: Angaben) -> str:
    return json.dumps(asdict(a), ensure_ascii=False, default=str, sort_keys=True)


def _aus_json(text: str) -> Angaben:
    d = json.loads(text)
    for feld in ("netto", "steuer", "brutto"):
        d[feld] = None if d.get(feld) is None else Decimal(d[feld])
    d["steuersaetze"] = [Decimal(s) for s in d.get("steuersaetze", [])]
    d["positionen"] = [Decimal(p) for p in d.get("positionen", [])]  # #399
    d["teile"] = [Teil(*(Decimal(t[k]) for k in ("satz", "netto", "steuer"))) for t in d.get("teile", [])]
    return Angaben(**{k: v for k, v in d.items() if k in Angaben.__dataclass_fields__})


def lies_ohne_beleg(pfad: Path, von, bis) -> list[dict]:
    """#108: Zahlungen mit „Kein Beleg nötig“ nach Zahlungsdatum von `von` bis `bis` (beide eingeschlossen), nach Datum und
    finom_id; dazu (#203) die erkannten Finanzbehörden mit `regel: "automatisch"` (Zeitpunkt: der Zahltag). Nur lesend:
    fehlt die Datei oder `transaktion`, ist die Liste leer, und nichts wird angelegt."""
    if not pfad.exists():
        return []
    db = lesend(pfad)
    try:
        da = {z[0] for z in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        if "transaktion" not in da:
            return []
        zeilen = db.execute(
            "SELECT t.finom_id, substr(t.datum, 1, 10) AS tag, t.betrag, t.gegenpartei, t.zweck, o.grund, o.zeitpunkt "
            "FROM ohne_beleg o JOIN transaktion t ON t.finom_id = o.finom_id WHERE tag BETWEEN ? AND ? "
            "ORDER BY tag, t.finom_id", (str(von), str(bis))).fetchall() if "ohne_beleg" in da else []
        regeln = {r[0]: (r[1], r[2]) for r in db.execute("SELECT schluessel, grund, zeitpunkt FROM ohne_beleg_regel")} \
            if "ohne_beleg_regel" in da else {}
        automatisch = _finanzamt_an(db, da)
        if regeln or automatisch:  # #155, #203: Einzeleintrag, Beleg und Deckung gelten vor den Regeln
            frei = "".join(f" AND NOT EXISTS (SELECT 1 FROM {t} x WHERE x.finom_id = t.finom_id)"
                           for t in ("zuordnung", "ohne_beleg", "datev_deckung") if t in da)
            for f, tag, b, g, z, i in db.execute(
                    "SELECT finom_id, substr(datum, 1, 10) AS tag, betrag, gegenpartei, zweck, iban FROM transaktion t "
                    "WHERE status = 'Completed' AND waehrung = 'EUR' AND betrag != 0 AND tag BETWEEN ? AND ?" + frei,
                    (str(von), str(bis))).fetchall():
                if (s := _passende_regel(regeln, g, i, z)) is not None:  # #248: Konto vor Name
                    zeilen.append((f, tag, b, g, z, *regeln[s]))
                elif automatisch and finanzbehoerde(g or "", z or ""):
                    zeilen.append((f, tag, b, g, z, GRUND_FINANZAMT[b > 0], tag, "automatisch"))
            zeilen.sort(key=lambda z: (z[1], z[0]))
        hinweise = dict(db.execute(  # #205: der Hinweistext, dessen Vorschlag übernommen wurde (mehrere: der jüngste)
            "SELECT h.finom_id, h.text FROM zahlung_hinweis e JOIN zahlung_hinweis v ON v.nr = e.bezug "
            "JOIN zahlung_hinweis h ON h.nr = v.bezug WHERE e.art = 'entscheidung' AND e.text = 'uebernommen' "
            "ORDER BY e.nr").fetchall()) if "zahlung_hinweis" in da else {}
    finally:
        db.close()
    return [{**dict(zip(("finom_id", "datum", "betrag", "gegenpartei", "zweck", "grund", "zeitpunkt", "regel"), z)),
             "hinweis": hinweise.get(z[0], "")} for z in zeilen]


def lies_freie_belege(pfad: Path) -> tuple[dict[str, Angaben], dict[str, set[str]]]:
    """#167, nur lesend: Angaben (Zwischenstand) der Belege, die weder zugeordnet noch durch DATEV gedeckt sind, und die
    gelernten Namen (#72) aus den bestätigten Paaren. Fehlt die Datei oder eine Tabelle, ist das Ergebnis leer.
    #361: Eigenbelege fehlen (`_ohne_eigenbeleg`)."""
    if not pfad.exists():
        return {}, {}
    db = lesend(pfad)
    try:
        da = {z[0] for z in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        if not {"beleg_angaben", "zuordnung"} <= da:
            return {}, {}
        ohne = " AND sha256 NOT IN (SELECT sha256 FROM datev_deckung)" if "datev_deckung" in da else ""
        zeilen = db.execute("SELECT sha256, angaben FROM beleg_angaben WHERE sha256 NOT IN (SELECT sha256 FROM zuordnung)"
                            + ohne).fetchall()
        markiert = _zaehlt_nicht(db)  # #375: „kein Beleg“ ist nie ein Vorschlag
        paare = db.execute("SELECT t.gegenpartei, b.angaben FROM zuordnung z JOIN transaktion t ON t.finom_id = z.finom_id "
                           "JOIN beleg_angaben b ON b.sha256 = z.sha256 WHERE z.regel IN " + _BESTAETIGT
                           ).fetchall() if "transaktion" in da else []
    finally:
        db.close()
    frei, gelernt = {}, {}
    for sha, text in (z for z in zeilen if z[0] not in markiert):
        with contextlib.suppress(Exception):  # beschädigter Zwischenstand: kein Vorschlag
            frei[sha] = _aus_json(text)
    for gegen, text in paare:
        with contextlib.suppress(Exception):
            if (a := _aus_json(text)).aussteller and normiert(gegen or ""):
                gelernt.setdefault(normiert(gegen), set()).add(a.aussteller.lower())
    return dict(_ohne_eigenbeleg(list(frei.items()))), gelernt


def lies_belegte_zahlungen(pfad: Path, ab: str, bis: str) -> list[dict]:
    """#219: zugeordnete Zahlungen (erledigt, EUR, Betrag ≠ 0, Tag von `ab` bis `bis`), je Zeile von `zuordnung` mit
    `sha256` und den Angaben des Belegs; fehlen diese oder sind sie beschädigt, fällt die Zeile weg. Nur lesend: fehlt
    die Datei oder eine Tabelle, ist die Liste leer, und nichts wird angelegt. #361: Ein Eigenbeleg ist nur Ersatz und
    macht eine spätere Rechnung nicht zum Doppel, seine Zeile fehlt."""
    if not pfad.exists():
        return []
    db = lesend(pfad)
    try:
        if {"transaktion", "zuordnung", "beleg_angaben"} - {z[0] for z in db.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'")}:
            return []
        zeilen = db.execute(
            "SELECT t.finom_id, substr(t.datum, 1, 10) AS tag, t.betrag, t.gegenpartei, t.zweck, z.sha256, b.angaben "
            "FROM zuordnung z JOIN transaktion t ON t.finom_id = z.finom_id JOIN beleg_angaben b ON b.sha256 = z.sha256 "
            "WHERE t.status = 'Completed' AND t.waehrung = 'EUR' AND t.betrag != 0 AND tag BETWEEN ? AND ? "
            "ORDER BY tag, t.finom_id, z.sha256", (ab, bis)).fetchall()
    finally:
        db.close()
    belegte = []
    for f, d, b, g, z, sha, text in zeilen:
        with contextlib.suppress(Exception):  # beschädigter Zwischenstand: Zeile fällt weg
            belegte.append({"finom_id": f, "datum": d, "betrag": b, "gegenpartei": g, "zweck": z, "sha256": sha,
                            "angaben": _aus_json(text)})
    return [b for b in belegte if b["angaben"].hinweis != "eigenbeleg"]


def belegt_mit(kandidat: dict, belegte: list[dict], gelernt: dict[str, set[str]]) -> dict | None:
    """#219: die schon zugeordnete Zahlung, die nach `_bewerte` zum offenen Anhang `kandidat` passt und deren Beleg
    erkennbar dasselbe Dokument ist (`_gleiches_dokument`); mehrere: der beste Rang, dann finom_id. Sonst None."""
    treffer = [((*b[2], z["finom_id"]), z) for z in belegte
               if (b := _bewerte(z, kandidat, gelernt))[0] and _gleiches_dokument(kandidat, z["angaben"])]
    return min(treffer, key=lambda x: x[0])[1] if treffer else None


def _gleiches_dokument(kandidat: dict, a: Angaben) -> bool:
    """#219: gleiche Rechnungsnummer (normiert, mindestens `MIN_NUMMER` Zeichen) oder gleicher Betrag (Cent, EUR) und
    gleiches Datum. Gleicher Betrag und Name allein genügen nicht (Monatsrechnung)."""
    nummer = normiert(kandidat.get("nummer") or "")
    if len(nummer) >= MIN_NUMMER and normiert(a.rechnungsnummer or "") == nummer:
        return True
    datum = (kandidat.get("datum") or "")[:10]
    return (kandidat.get("betrag") is not None and a.brutto is not None and a.waehrung == "EUR"
            and kandidat["betrag"] == _cent(a) and bool(datum) and datum == (a.datum or "")[:10])


def _gegenpartei(db: sqlite3.Connection, finom_id: str) -> str:
    z = db.execute("SELECT gegenpartei FROM transaktion WHERE finom_id = ?", (finom_id,)).fetchone()
    return (z[0] or "").strip() if z else ""


def _schluessel(db: sqlite3.Connection, finom_id: str) -> str:
    """#248: der Schlüssel, unter dem `kein_beleg` mit `immer` die Regel dieser Zahlung anlegt."""
    z = db.execute("SELECT iban FROM transaktion WHERE finom_id = ?", (finom_id,)).fetchone()
    return regel_schluessel(_gegenpartei(db, finom_id), z[0] if z else None)


def _vorgang(db: sqlite3.Connection) -> int:
    return db.execute("SELECT COALESCE(max(vorgang), 0) + 1 FROM einspruch").fetchone()[0]


def _ergaenze(db: sqlite3.Connection, vorgang: int, ausloeser: str, zeilen: list[tuple], jetzt: str, bezug: int | None = None) -> None:
    """#375: neue Zeilen (finom_id, sha256, gilt, grund, betrag, regel, z_erledigt, b_vergeben) in `einspruch`."""
    db.executemany("INSERT INTO einspruch (vorgang, ausloeser, finom_id, sha256, gilt, grund, betrag, regel, z_erledigt, "
                   "b_vergeben, bezug, zeitpunkt, programm) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                   [(vorgang, ausloeser, *z, bezug, jetzt, PROGRAMM) for z in zeilen])


def _trage_ein(db: sqlite3.Connection, finom_id: str, sha256: str, betrag: int, regel: str, jetzt: str, vorgang: int) -> None:
    """Ein neues Paar. #375: Gab es zu der Zahlung schon einen Einspruch, hält eine Zeile mit `vorgang` die neue Belegung fest
    (`_belegung`); eine gelöste Zeile gilt so mit Betrag und Regel von jetzt wieder."""
    paar = (finom_id, sha256)
    geloest = db.execute("SELECT 1 FROM main.zuordnung WHERE finom_id = ? AND sha256 = ?", paar).fetchone() and \
        not db.execute("SELECT 1 FROM zuordnung WHERE finom_id = ? AND sha256 = ?", paar).fetchone()
    if not geloest:
        db.execute("INSERT INTO main.zuordnung (finom_id, sha256, betrag, regel, zeitpunkt, programm) VALUES (?, ?, ?, ?, ?, ?)",
                   (*paar, betrag, regel, jetzt, PROGRAMM))
    if db.execute("SELECT 1 FROM einspruch WHERE finom_id = ?", (finom_id,)).fetchone():
        _ergaenze(db, vorgang, sha256, [(*paar, 1, _ZUGEORDNET, betrag, regel, 0, 0)], jetzt)


def _ersetze(db: sqlite3.Connection, finom_id: str, sha256: str, regel: str, jetzt: str, vorgang: int, alle: bool = False) -> None:
    """#383 (ADR-0045): Trägt die Zahlung nur Eigenbelege und ist die neue Zuordnung keiner, ersetzt `sha256` sie: je
    Eigenbeleg die Marke und das gelöste Paar mit Grund `ersetzt`, nur ergänzend und in der Transaktion des Aufrufers.
    #492: Mit `alle` ersetzt er jeden Beleg der Zahlung; nur Eigenbelege bekommen die Marke, für andere gilt `_ersetzte`."""
    if regel == "eigenbeleg":
        return
    belegt = db.execute("SELECT sha256, betrag, regel FROM zuordnung WHERE finom_id = ? ORDER BY sha256", (finom_id,)).fetchall()
    if belegt and (alle or all(z["regel"] == "eigenbeleg" for z in belegt)):
        marken = [(None, z["sha256"], 0, ERSETZT, None, None, 0, 0) for z in belegt if z["regel"] == "eigenbeleg"]
        _ergaenze(db, vorgang, sha256, marken + _ersetzt_zeilen(db, finom_id, belegt), jetzt)


def _ersetzt_zeilen(db: sqlite3.Connection, finom_id: str, belegt: list) -> list[tuple]:
    """#492: je Beleg in `belegt` das an der Zahlung gelöste Paar mit Grund `ersetzt`."""
    orte, exemplare = _anders_vergeben(db, {(finom_id, z["sha256"]) for z in belegt})[1], _exemplare(db)
    return [(finom_id, z["sha256"], 0, ERSETZT, z["betrag"], z["regel"], 0, _woanders(orte, exemplare, z["sha256"], {finom_id}))
            for z in belegt]


def _ersetzte_in(db: sqlite3.Connection, finom_id: str, sha256: str) -> int:
    """#492: wie `_belegung`, auch wenn der Beleg mehrfach an die Zahlung kam: Eine Rücknahme (`bezug`) führt zurück auf die
    Belegung, die vor dem zurückgenommenen Vorgang galt."""
    grenze = None
    for z in db.execute("SELECT nr, vorgang, grund, bezug FROM einspruch WHERE finom_id = ? AND sha256 = ? AND gilt = 1 "
                        "ORDER BY nr DESC", (finom_id, sha256)).fetchall():
        if grenze is None or z["nr"] < grenze:
            if z["grund"] == _ZUGEORDNET:
                return z["vorgang"]
            grenze = db.execute("SELECT min(nr) FROM einspruch WHERE vorgang = ?", (z["bezug"],)).fetchone()[0]
    return 0


def _zurueckgenommen_in(db: sqlite3.Connection, finom_id: str, sha256: str) -> int:
    """#492: der Vorgang, in dem „Ersetzen zurücknehmen“ das Paar wiederherstellte, wenn er der jüngste des Paars ist, sonst 0.
    Sein `bezug` ist die zurückgenommene Belegung; beim Wiederherstellen danach ist es ein Zurücknehmen, das zählt nicht."""
    z = db.execute("SELECT vorgang, grund, bezug FROM einspruch WHERE finom_id = ? AND sha256 = ? ORDER BY nr DESC", (finom_id, sha256)).fetchone()
    return z["vorgang"] if z and z["grund"] == _ZURUECK and db.execute(
        "SELECT 1 FROM einspruch WHERE vorgang = ? AND finom_id = ? AND grund = ?", (z["bezug"], finom_id, _ZUGEORDNET)).fetchone() else 0


def lies_vorige(pfad: Path, zahlungen: list[str]) -> dict[str, list[str]]:
    """#492: je Zahlung, an der sich das Ersetzen zurücknehmen lässt (`_voriger_stand`), die Belege, die dann wieder gelten."""
    if not pfad.exists():
        return {}
    db = lesend(pfad)
    try:
        db.row_factory = sqlite3.Row
        if {"einspruch", "ohne_beleg", "beleg_angaben"} - {z[0] for z in db.execute("SELECT name FROM sqlite_master")}:
            return {}
        return {f: [z["sha256"] for z in alte] for f in zahlungen if (alte := _voriger_stand(db, f)[1])}
    finally:
        db.close()


def _voriger_stand(db: sqlite3.Connection, finom_id: str, wieder: bool = False) -> tuple[list, list]:
    """#492: (geltende Belege der Zahlung, Paarzeilen der Belege, die deren Belegung ersetzt hatte; mit `wieder` derer, die das
    letzte Zurücknehmen von der Zahlung nahm). Beides leer, wenn sie
    nichts ersetzt hat oder der vorige Stand nicht ganz zurückkann: Eigenbeleg (ADR-0045), inzwischen „kein Beleg“ oder zu
    diesem Paar anders entschieden, Rechnung liegt an einer anderen Zahlung."""
    jetzige = db.execute("SELECT sha256, betrag, regel FROM zuordnung WHERE finom_id = ? ORDER BY sha256", (finom_id,)).fetchall()
    stand = max(((_zurueckgenommen_in if wieder else _ersetzte_in)(db, finom_id, z["sha256"]) for z in jetzige), default=0)
    alte = {z["sha256"]: z for z in db.execute("SELECT * FROM einspruch WHERE vorgang = ? AND finom_id = ? AND grund = ? "
                                               "ORDER BY nr", (stand, finom_id, ERSETZT))}
    je_paar, markiert = {(finom_id, s): z for s, z in alte.items()}, _markierte(db)
    orte, exemplare = _anders_vergeben(db, {(finom_id, z["sha256"]) for z in jetzige})[1], _exemplare(db)
    for s, z in alte.items():
        zuletzt = db.execute("SELECT grund FROM einspruch WHERE finom_id = ? AND sha256 = ? ORDER BY nr DESC", (finom_id, s)).fetchone()
        if z["regel"] == "eigenbeleg" or zuletzt["grund"] != ERSETZT or s in markiert or _zuviel(db, finom_id, s, z["betrag"]) \
                or _versperrt(db, z, {finom_id}, je_paar, orte, exemplare):
            return [], []
    return (jetzige, list(alte.values())) if alte else ([], [])


def _belegung(db: sqlite3.Connection, finom_id: str, sha256: str) -> int:
    """#375: die Belegung der Zahlung, zu der das Paar gehört (0: die vor jedem Einspruch). Nur Belege derselben Belegung
    (Sammelzahlung, Mail und Datei) gehören zugleich an eine Zahlung."""
    return db.execute("SELECT COALESCE(max(vorgang), 0) FROM einspruch WHERE finom_id = ? AND sha256 = ? AND grund = ?",
                      (finom_id, sha256, _ZUGEORDNET)).fetchone()[0]


def _anders_vergeben(db: sqlite3.Connection, ohne=frozenset()) -> tuple[set[str], dict[str, set[str]]]:
    """#375: (Zahlungen mit „Kein Beleg nötig“ oder Deckung durch DATEV, je Beleg seine Zahlungen samt Deckungen); die Paare in
    `ohne` zählen nicht."""
    zahlungen = {z[0] for z in db.execute("SELECT finom_id FROM ohne_beleg")}
    paare = {(z[0], z[1]) for z in db.execute("SELECT finom_id, sha256 FROM zuordnung")} - set(ohne)
    if db.execute("SELECT 1 FROM main.sqlite_master WHERE type = 'table' AND name = 'datev_deckung'").fetchone():
        deckung = {(z[0], z[1]) for z in db.execute("SELECT finom_id, sha256 FROM datev_deckung")}
        zahlungen, paare = zahlungen | {f for f, _ in deckung}, paare | deckung
    orte: dict[str, set[str]] = {}
    for f, s in paare:
        orte.setdefault(s, set()).add(f)
    return zahlungen, orte


def _exemplare(db: sqlite3.Connection) -> dict[str, set[str]]:
    """#375: je Datei alle Dateien derselben Rechnung (`_rechnungen`, aus dem Zwischenstand); ohne Rechnungsnummer fehlt sie."""
    belege = []
    for sha, text in db.execute("SELECT sha256, angaben FROM beleg_angaben"):
        with contextlib.suppress(Exception):  # beschädigter Zwischenstand: ohne Exemplare
            belege.append((sha, _aus_json(text)))
    return {s: set(g) for g in _rechnungen(belege) for s in g}


class ZuvielZugeordnet(Exception):
    """#422: Der Rechnung würde mehr Geld zugeordnet, als sie kostet; sie ist schon zum Teil bezahlt."""


def _zuviel(db: sqlite3.Connection, finom_id: str, sha256: str, betrag: int) -> bool:
    """#422: Ist die Rechnung der Datei (mit allen ihren Exemplaren, `_exemplare`) schon anderen Zahlungen zugeordnet, und
    kämen mit `betrag` mehr als ihr Bruttobetrag zusammen? Mail und Datei an derselben Zahlung zählen einmal. Ohne bekannten
    Betrag (EUR) oder ohne andere Zuordnung: False, es ändert sich nichts."""
    rechnung = {sha256} | _exemplare(db).get(sha256, set())
    marken = ", ".join("?" * len(rechnung))
    bisher: dict[str, int] = {}
    for f, b in db.execute(f"SELECT finom_id, betrag FROM zuordnung WHERE sha256 IN ({marken})", tuple(rechnung)):
        if f != finom_id:
            bisher[f] = max(b, bisher.get(f, 0))
    angaben = db.execute("SELECT angaben FROM beleg_angaben WHERE sha256 = ?", (sha256,)).fetchone()  # #446: jüngster Stand
    if not bisher or angaben is None:
        return False
    try:
        a = _aus_json(angaben[0])
    except Exception:  # beschädigter Zwischenstand: Betrag unbekannt
        return False
    return a.brutto is not None and a.brutto > 0 and a.waehrung == "EUR" and sum(bisher.values()) + betrag > _cent(a)


def _woanders(orte: dict[str, set[str]], exemplare: dict[str, set[str]], sha256: str, eigene: set[str]) -> int:
    """#375: 2: Der Beleg gehört zu einer Zahlung; 1: ein anderes Exemplar seiner Rechnung zu einer außer `eigene` (dort lagen
    beide zugleich: Mail und Datei); 0: keins."""
    if orte.get(sha256):
        return 2
    return int(any(orte.get(x, set()) - eigene for x in exemplare.get(sha256, set()) - {sha256}))


def _teil_passt(db: sqlite3.Connection, z: sqlite3.Row, geloest: dict, orte: dict[str, set[str]],
                exemplare: dict[str, set[str]]) -> bool:
    """#384: Die gelöste Teilzahlung `z` darf trotz späterer Zuordnungen ihrer Rechnung zurück: Alle geltenden Zuordnungen
    jedes Exemplars sind Teilzahlungen (keine Deckung durch DATEV), und sie passen mit allen Teilzahlungen, die dieselbe
    Entscheidung zur Rechnung gelöst hat (`geloest`: Paar -> Zeile), in den Rechnungsbetrag. Sonst bleibt `z` offen."""
    rechnung = {z["sha256"]} | exemplare.get(z["sha256"], set())
    marken = ", ".join("?" * len(rechnung))
    jetzt = db.execute(f"SELECT finom_id, betrag, regel FROM zuordnung WHERE sha256 IN ({marken})", tuple(rechnung)).fetchall()
    zurueck = [g for p, g in geloest.items() if p[1] in rechnung]
    angaben = db.execute("SELECT angaben FROM beleg_angaben WHERE sha256 = ?", (z["sha256"],)).fetchone()  # #446
    if z["regel"] != "teil" or angaben is None or any(x["regel"] != "teil" for x in jetzt + zurueck) or \
            {f for s in rechnung for f in orte.get(s, ())} - {x["finom_id"] for x in jetzt}:
        return False
    try:
        a = _aus_json(angaben[0])
    except Exception:  # beschädigter Zwischenstand: Betrag unbekannt
        return False
    je_zahlung = {x["finom_id"]: x["betrag"] for x in jetzt + zurueck}  # Mail und Datei an einer Zahlung zählen einmal
    return a.brutto is not None and a.brutto > 0 and a.waehrung == "EUR" and sum(je_zahlung.values()) <= _cent(a)


def _versperrt(db: sqlite3.Connection, z: sqlite3.Row, eigene: set[str], geloest: dict, orte: dict[str, set[str]],
               exemplare: dict[str, set[str]]) -> bool:
    """#375: Die Rechnung der Paarzeile `z` liegt inzwischen anders, als sie beim Lösen lag. #384: Eine Teilzahlung prüft jede
    geltende Zuordnung der Rechnung gegen den Rechnungsbetrag (`_teil_passt`), auch die, die schon beim Lösen bestand."""
    if z["regel"] == "teil" and any(orte.get(x) for x in {z["sha256"]} | exemplare.get(z["sha256"], set())):
        return not _teil_passt(db, z, geloest, orte, exemplare)  # ohne Ausnahme für `eigene`: jede Zuordnung zählt
    return _woanders(orte, exemplare, z["sha256"], eigene) > z["b_vergeben"]


def _zu_loesen(db: sqlite3.Connection, sha256: str, grund: str) -> list[tuple]:
    """#375: die Paarzeilen für „Stimmt nicht“ zum Beleg: seine eigenen und die weiteren Belege derselben Zahlungen, die mit
    ihm fallen: bei einer Sammelzahlung alle (die Summe stimmt nicht mehr), bei „falsche Zahlung“ auch die Mail zur Datei."""
    paare = [tuple(z) for z in db.execute(
        "SELECT finom_id, sha256, betrag, regel FROM zuordnung WHERE finom_id IN "
        "(SELECT finom_id FROM zuordnung WHERE sha256 = ?) ORDER BY finom_id, sha256", (sha256,))]
    paare = [z for z in paare if z[1] == sha256 or z[3].startswith("sammel") or grund == FALSCHE_ZAHLUNG]
    (erledigt, orte), exemplare = _anders_vergeben(db, {z[:2] for z in paare}), _exemplare(db)
    return [(f, s, 0, _SAMMEL if regel.startswith("sammel") and s != sha256 else grund, betrag, regel, f in erledigt,
             _woanders(orte, exemplare, s, {z[0] for z in paare if z[1] == s})) for f, s, betrag, regel in paare]


def _letzte_entscheidung(db: sqlite3.Connection, sha256: str) -> int:
    """#375: der jüngste Vorgang „Stimmt nicht“ zum Beleg, der weder zurückgenommen noch ganz überholt ist; 0: keiner.
    #383: Eine Ersetzung ist keine solche Entscheidung."""
    return db.execute("SELECT COALESCE(max(e.vorgang), 0) FROM einspruch e WHERE e.ausloeser = ? AND e.gilt = 0 AND e.grund != ? "
                      "AND NOT EXISTS "
                      "(SELECT 1 FROM einspruch x WHERE x.bezug = e.vorgang) AND NOT EXISTS (SELECT 1 FROM einspruch y "
                      "WHERE y.nr > e.nr AND y.finom_id IS e.finom_id AND y.sha256 = e.sha256)", (sha256, ERSETZT)).fetchone()[0]


def _ruecknahme(db: sqlite3.Connection, vorgang: int, sha256: str) -> tuple[bool, list[sqlite3.Row], list[tuple]]:
    """#375: was die Rücknahme der Entscheidung `vorgang` zum Beleg bewirkt: (Marke fällt, Paarzeilen, die wieder gelten,
    [(Paarzeile, Vorgang, Beleg, Grund)], die an die Entscheidung zu einem anderen Beleg übergehen). Je Zahlung ganz oder gar
    nicht: Ist über sie oder eine ihrer Rechnungen inzwischen anders entschieden, bleibt sie, wie sie ist. Hindert nur „kein
    Beleg“ oder „falsche Zahlung“ zu einem anderen Beleg derselben Belegung, geht das Lösen an diese Entscheidung über; fällt
    auch sie, gilt der alte Stand wieder."""
    juengste = {(z["finom_id"], z["sha256"]): z for z in db.execute(
        "SELECT finom_id, sha256, vorgang, gilt, grund, max(nr) FROM einspruch GROUP BY finom_id, sha256")}
    zeilen = {(z["finom_id"], z["sha256"]): z for z in db.execute(
        "SELECT * FROM einspruch WHERE vorgang = ? AND gilt = 0 ORDER BY nr", (vorgang,))}
    marke = zeilen.pop((None, sha256), None) is not None and juengste[None, sha256]["vorgang"] == vorgang
    markiert = set(_markierte(db)) - ({sha256} if marke else set())
    (erledigt, orte), exemplare = _anders_vergeben(db), _exemplare(db)
    geloest = {p: z for p, z in zeilen.items() if juengste[p]["vorgang"] == vorgang}  # #384: noch so gelöst wie hier
    wieder, weiter = [], []
    for f in sorted({p[0] for p in zeilen}):
        gruppe = [z for p, z in zeilen.items() if p[0] == f]
        belegung = {_belegung(db, f, z["sha256"]) for z in gruppe} | {
            _belegung(db, f, z[0]) for z in db.execute("SELECT sha256 FROM zuordnung WHERE finom_id = ?", (f,)).fetchall()}
        if len(belegung) > 1 or any(
                juengste[f, z["sha256"]]["vorgang"] != vorgang or (f in erledigt and not z["z_erledigt"])
                or _versperrt(db, z, {p[0] for p in zeilen if p[1] == z["sha256"]}, geloest, orte, exemplare) for z in gruppe):
            continue
        if any(p[0] == f and z["grund"] == ERSETZT and z["vorgang"] > vorgang and (
                _belegung(db, f, p[1]) in belegung or any(p[1] in exemplare.get(g["sha256"], ()) for g in gruppe))
               for p, z in juengste.items()):
            continue  # #492: die Rechnung ist an dieser Zahlung inzwischen ersetzt
        falsch = [z for p, z in juengste.items() if p[0] == f and z["grund"] == FALSCHE_ZAHLUNG and z["vorgang"] > vorgang]
        if dazu := [z for z in falsch if _belegung(db, f, z["sha256"]) in belegung]:  # Mail zur Datei: gehört auch nicht hierher
            weiter += [(z, dazu[0]["vorgang"], dazu[0]["sha256"], FALSCHE_ZAHLUNG) for z in gruppe]
            continue
        if any(z["sha256"] in exemplare.get(g["sha256"], ()) for z in falsch for g in gruppe):
            continue  # die Rechnung gehört nach jüngerer Entscheidung nicht zu dieser Zahlung
        sperrt = [z["sha256"] for z in gruppe if z["sha256"] in markiert]
        if any(db.execute("SELECT 1 FROM einspruch WHERE vorgang = ? AND finom_id != ? AND sha256 = ?",
                          (juengste[None, s]["vorgang"], f, z["sha256"])).fetchone() for s in sperrt for z in gruppe):
            continue  # gehörte beim Markieren schon zu einer anderen Zahlung
        sammel = any(z["regel"].startswith("sammel") for z in gruppe)
        for z in gruppe:
            if sperrt and (sammel or z["sha256"] in markiert):
                halter = sperrt[0] if sammel else z["sha256"]
                weiter.append((z, juengste[None, halter]["vorgang"], halter, KEIN_BELEG if z["sha256"] == halter else _SAMMEL))
            else:
                wieder.append(z)
    return marke, wieder, weiter


class Speicher:
    def __init__(self, pfad: Path):
        pfad.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        pfad.touch(mode=0o600, exist_ok=True)
        os.chmod(pfad, 0o600)
        self.pfad = pfad

    def _verbinde(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.pfad, isolation_level=None, timeout=WARTEN)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA journal_mode=WAL")
        for tabelle in TABELLEN + EINSPRUCH:
            db.execute(tabelle)
        return _nur_geltende(db)

    def lese(self) -> tuple[list[dict], list[tuple[str, str]], dict[str, Angaben]]:
        """(Transaktionen, vergebene Paare, Zwischenstand passend zum Stand der Lesart, #446); ohne Tabelle transaktion leer."""
        db = self._verbinde()
        try:
            da = db.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'transaktion'").fetchone()
            transaktionen = [dict(z) for z in db.execute("SELECT * FROM transaktion ORDER BY finom_id")] if da else []
            paare = [(z["finom_id"], z["sha256"]) for z in db.execute("SELECT finom_id, sha256 FROM zuordnung")]
            zwischen = {}
            for z in db.execute("SELECT sha256, angaben FROM beleg_angaben WHERE programm = ?", (ANGABEN,)):
                try:
                    zwischen[z["sha256"]] = _aus_json(z["angaben"])
                except Exception:  # beschädigter Zwischenstand: wie fehlend, wird neu gelesen und ersetzt
                    pass
        finally:
            db.close()
        return transaktionen, paare, zwischen

    def bestaetigte(self) -> list[tuple[str, str]]:
        db = self._verbinde()
        try:
            return [(z[0], z[1]) for z in db.execute(
                "SELECT finom_id, sha256 FROM zuordnung WHERE regel IN " + _BESTAETIGT)]
        finally:
            db.close()

    def speichere(self, angaben: dict[str, Angaben], paare: list[tuple], jetzt: str) -> None:
        """Zwischenstand und neue Paare in einer Transaktion; Paare nur ergänzen, nie ändern."""
        db = self._verbinde()
        try:
            db.execute("BEGIN IMMEDIATE")
            db.executemany("INSERT OR REPLACE INTO beleg_angaben (sha256, angaben, programm) VALUES (?, ?, ?)",
                           [(s, _als_json(a), ANGABEN) for s, a in angaben.items()])
            markiert, vorgang = _zaehlt_nicht(db), _vorgang(db)  # #375: inzwischen „kein Beleg“; Sammelzahlung nur ganz
            ohne = {p[0] for p in paare if p[1] in markiert}
            for p in paare:
                if p[0] not in ohne:
                    _ersetze(db, p[0], p[1], p[3], jetzt, vorgang)  # #383
                    _trage_ein(db, *p, jetzt, vorgang)
            db.execute("COMMIT")
        finally:
            db.close()

    def teilbetraege(self) -> dict[str, int]:
        """#140: je sha256, dessen Zeilen alle die Regel 'teil' tragen, die Summe von betrag (Cent)."""
        db = self._verbinde()
        try:
            return {z[0]: z[1] for z in db.execute("SELECT sha256, SUM(betrag) FROM zuordnung GROUP BY sha256 "
                                                   "HAVING SUM(regel != 'teil') = 0")}
        finally:
            db.close()

    def decke(self, paare: list[tuple], jetzt: str) -> None:
        """#156: Deckungen durch den DATEV-Bestand einfügen; schon gedeckte Zahlungen oder Dateien bleiben, wie sie sind.
        #375: Als „kein Beleg“ markierte Dateien decken nichts."""
        db = self._verbinde()
        try:
            db.execute("BEGIN IMMEDIATE")
            db.execute(DECKUNG)
            markiert = _zaehlt_nicht(db)
            db.executemany("INSERT OR IGNORE INTO datev_deckung (finom_id, sha256, betrag, regel, zeitpunkt, programm) "
                           "VALUES (?, ?, ?, ?, ?, ?)", [(*p, jetzt, PROGRAMM) for p in paare if p[1] not in markiert])
            db.execute("COMMIT")
        finally:
            db.close()

    def merke_bestand(self, dateien) -> None:
        """#499: hält die Prüfsummen der Dateien im DATEV-Bestand fest, nur ergänzend: Was das Steuerbüro einmal hatte, bucht BuHa
        auch dann nicht, wenn der Ordner später leer oder ausgetauscht ist."""
        db = self._verbinde()
        try:
            db.execute("BEGIN IMMEDIATE")
            db.execute(DATEV_DATEI)
            db.executemany("INSERT OR IGNORE INTO datev_datei (sha256) VALUES (?)", [(s,) for s in dateien])
            db.execute("COMMIT")
        finally:
            if db.in_transaction:
                db.execute("ROLLBACK")
            db.close()

    def decke_einzeln(self, finom_id: str, sha256: str, betrag: int, jetzt: str, regel: str = "manuell") -> bool:
        """#198: eine Deckung durch den DATEV-Bestand mit Regel 'manuell' (#180: 'recherche' beim Selbst-Ablegen; nur Einfügen, eigene Transaktion); False, wenn
        die Zahlung oder die Datei schon gedeckt oder zugeordnet ist, die Zahlung „Kein Beleg nötig“ trägt oder die Datei als
        „kein Beleg“ markiert ist (#375)."""
        db = self._verbinde()
        try:
            db.execute("BEGIN IMMEDIATE")
            db.execute(DECKUNG)
            neu = db.execute("INSERT INTO datev_deckung (finom_id, sha256, betrag, regel, zeitpunkt, programm) "
                             "SELECT ?, ?, ?, ?, ?, ? WHERE NOT EXISTS "
                             "(SELECT 1 FROM datev_deckung WHERE finom_id = ? OR sha256 = ?) AND NOT EXISTS "
                             "(SELECT 1 FROM zuordnung WHERE finom_id = ? OR sha256 = ?) AND NOT EXISTS "
                             "(SELECT 1 FROM ohne_beleg WHERE finom_id = ?)",
                             (finom_id, sha256, betrag, regel, jetzt, PROGRAMM, finom_id, sha256, finom_id, sha256, finom_id)
                             ).rowcount == 1 if sha256 not in _zaehlt_nicht(db) else False
            db.execute("COMMIT")
        finally:
            db.close()
        return neu

    def gedeckte(self) -> list[tuple[str, str]]:
        """#156: (finom_id, sha256) aus `datev_deckung`; ohne Tabelle leer."""
        db = self._verbinde()
        try:
            if not db.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'datev_deckung'").fetchone():
                return []
            return [(z[0], z[1]) for z in db.execute("SELECT finom_id, sha256 FROM datev_deckung")]
        finally:
            db.close()

    def datev_vergeben(self) -> set[str]:
        """#156: was für die Deckung nicht mehr frei ist: gedeckte Zahlungen und Dateien, „Kein Beleg nötig“."""
        db = self._verbinde()
        try:
            ohne = {z[0] for z in db.execute("SELECT finom_id FROM ohne_beleg")}
        finally:
            db.close()
        return ohne | {x for p in self.gedeckte() for x in p}

    def offene_zahlungen(self, ab: str, bis: str) -> list[dict]:
        return lies_offene_zahlungen(self.pfad, ab, bis)

    def regeln(self) -> list[dict]:
        """#155: die Regeln je Gegenpartei, neueste zuerst."""
        return lies_regeln(self.pfad)

    def regel_aufheben(self, schluessel: str) -> bool:
        """#155: löscht die Regel; Einzeleinträge bleiben. False, wenn es keine gab."""
        db = self._verbinde()
        try:
            db.execute("BEGIN IMMEDIATE")
            weg = db.execute("DELETE FROM ohne_beleg_regel WHERE schluessel = ?", (schluessel,)).rowcount == 1
            db.execute("COMMIT")
        finally:
            db.close()
        return weg

    def kein_beleg(self, finom_id: str, grund: str, jetzt: str, immer: bool = False, zweck: str | None = None) -> bool:
        """Trägt „Kein Beleg nötig“ ein; mit `immer` (#155) zusätzlich die Regel für die Gegenpartei dieser Zahlung (#248: am Gegenkonto, wenn sie eines hat; Name aus
        der Datenbank; ohne Namen `ValueError("ohne-namen")`, nichts geschrieben; eine vorhandene Regel bleibt); False, wenn die Zahlung schon eingetragen ist oder der Lauf ihr inzwischen
        einen Beleg zugeordnet hat (#99, im selben Schreibvorgang geprüft). Belegt der Lauf die Datenbank länger als
        WARTEN Sekunden, kommt `sqlite3.OperationalError`. #351: Mit `immer` und `zweck` gilt die Regel nur für Zahlungen, in
        deren Verwendungszweck das Stichwort steht; ein unbrauchbares Stichwort ergibt `ValueError("zweck")`."""
        db = self._verbinde()
        try:
            db.execute("BEGIN IMMEDIATE")
            regel = None
            if immer:
                name = _gegenpartei(db, finom_id)
                if not normiert(name):
                    raise ValueError("ohne-namen")  # die Verbindung schließt, nichts ist geschrieben
                if len(normiert(name)) > REGEL_SCHLUESSEL_MAX:
                    raise ValueError("name-zu-lang")  # sonst ließe sich die Regel nicht mehr per Adresse aufheben
                regel = _schluessel(db, finom_id)
                if zweck is not None:
                    if (regel := zweck_schluessel(regel, zweck)) is None:
                        raise ValueError("zweck")
                    name = texte_de.TEXTE["regeln.zweck"].format(name=name, zweck=" ".join(zweck.split()))
            neu = db.execute("INSERT OR IGNORE INTO ohne_beleg (finom_id, grund, zeitpunkt, programm) SELECT ?, ?, ?, ? "
                             "WHERE NOT EXISTS (SELECT 1 FROM zuordnung WHERE finom_id = ?)",
                             (finom_id, grund, jetzt, PROGRAMM, finom_id)).rowcount == 1
            if immer and neu:
                db.execute("INSERT OR IGNORE INTO ohne_beleg_regel (schluessel, name, grund, zeitpunkt, programm) "
                           "VALUES (?, ?, ?, ?, ?)", (regel, name, grund, jetzt, PROGRAMM))
            db.execute("COMMIT")
        finally:
            db.close()
        return neu

    def automatik(self, art: str, an: bool, jetzt: str) -> bool:
        """#203: schaltet die Erkennung `art` an (Zeile löschen) oder aus (Zeile anlegen, Tabelle beim ersten Mal); wiederholt
        ändert sich nichts. Belegt der Lauf die Datenbank länger als WARTEN Sekunden, kommt `sqlite3.OperationalError`."""
        db = self._verbinde()
        try:
            db.execute("BEGIN IMMEDIATE")
            if not an:
                db.execute(AUTOMATIK_AUS)
                db.execute("INSERT OR IGNORE INTO automatik_aus (art, zeitpunkt, programm) VALUES (?, ?, ?)", (art, jetzt, PROGRAMM))
            elif db.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'automatik_aus'").fetchone():
                db.execute("DELETE FROM automatik_aus WHERE art = ?", (art,))
            db.execute("COMMIT")
        finally:
            db.close()
        return True

    def ergaenze_wie(self, mail_sha: str, datei_sha: str, jetzt: str) -> int:
        """#278: Hängt die Datei an dieselben Zahlungen wie die Mail (gleicher Betrag, gleiche Regel); nur einfügen, nichts,
        wenn die Datei schon einer anderen Zahlung gehört oder „kein Beleg“ ist (#375). Rückgabe: Zahl der neuen Zeilen."""
        db = self._verbinde()
        try:
            db.execute("BEGIN IMMEDIATE")
            zeilen = db.execute("SELECT finom_id, betrag, regel FROM zuordnung WHERE sha256 = ?", (mail_sha,)).fetchall()
            schon = {z[0] for z in db.execute("SELECT finom_id FROM zuordnung WHERE sha256 = ?", (datei_sha,))}
            if schon - {z["finom_id"] for z in zeilen} or datei_sha in _zaehlt_nicht(db):
                zeilen = []
            neu = [z for z in zeilen if z["finom_id"] not in schon]
            for z in neu:
                _trage_ein(db, z["finom_id"], datei_sha, z["betrag"], z["regel"], jetzt, _belegung(db, z["finom_id"], mail_sha))
            db.execute("COMMIT")
        finally:
            db.close()
        return len(neu)

    def nur_eigenbeleg(self) -> set[str]:
        """#383: Zahlungen, deren geltende Zuordnungen alle Eigenbelege sind; für die Regeln des Laufs offen."""
        db = self._verbinde()
        try:
            return {z[0] for z in db.execute(_NUR_EIGEN)}
        finally:
            db.close()

    def vergeben(self, sha256: str) -> bool:
        """True, wenn die Datei schon einer Zahlung zugeordnet ist."""
        db = self._verbinde()
        try:
            return db.execute("SELECT 1 FROM zuordnung WHERE sha256 = ?", (sha256,)).fetchone() is not None
        finally:
            db.close()

    def nachreichen(self, finom_id: str, sha256: str, betrag: int, jetzt: str, ablegen=None, regel: str = "nachgereicht",
                    ersetzt: str | None = None) -> bool:
        """Ordnet einen nachgereichten Beleg zu (#85, Regel 'nachgereicht'; #167: 'manuell' beim Zuordnen); False, wenn die Zahlung schon zugeordnet
        (#383: außer nur mit Eigenbelegen, die der Beleg dann ersetzt, `_ersetze`)
        oder „Kein Beleg nötig“ ist oder die Datei schon einer Zahlung gehört (im selben Schreibvorgang geprüft).
        #472: Mit `ersetzt`, dem bisherigen Beleg, ersetzt er alle Belege der Zahlung (#492: `_ersetze`); False (und nichts
        gelöst), wenn der bisherige nicht mehr an ihr hängt, sie eine Sammelzahlung ist oder nicht zugeordnet wird.
        Bestehende Zeilen werden nie geändert. `ablegen` (#113) läuft nach dem Einfügen in derselben Transaktion;
        scheitert er, wird zurückgerollt und der Fehler weitergegeben."""
        db = self._verbinde()
        try:
            db.execute("BEGIN IMMEDIATE")
            bisher = {z[0]: z[1] for z in db.execute("SELECT sha256, regel FROM zuordnung WHERE finom_id = ?", (finom_id,))}
            if ersetzt is not None and (ersetzt not in bisher or any(x.startswith("sammel") for x in bisher.values())):
                return False
            tausch = ersetzt is not None or (regel != "eigenbeleg" and set(bisher.values()) == {"eigenbeleg"})  # #472, #383
            neu = not db.execute("SELECT 1 FROM zuordnung WHERE (finom_id = ? AND NOT ?) OR sha256 = ? UNION ALL "
                                 "SELECT 1 FROM ohne_beleg WHERE finom_id = ?", (finom_id, tausch, sha256, finom_id)).fetchone()
            if neu and _zuviel(db, finom_id, sha256, betrag):
                raise ZuvielZugeordnet(sha256)
            if neu:
                vorgang = _vorgang(db)
                _ersetze(db, finom_id, sha256, regel, jetzt, vorgang, alle=ersetzt is not None)
                if sha256 in _markierte(db):  # #375: die jüngere Entscheidung gilt
                    _ergaenze(db, vorgang, sha256, [(None, sha256, 1, _ZUGEORDNET, None, None, 0, 0)], jetzt)
                _trage_ein(db, finom_id, sha256, betrag, regel, jetzt, vorgang)
            if neu and ablegen is not None:
                try:
                    ablegen()
                except BaseException:
                    db.execute("ROLLBACK")
                    raise
            db.execute("COMMIT")
        finally:
            if db.in_transaction:
                db.execute("ROLLBACK")
            db.close()
        return neu

    def ersetzungen_nachtragen(self, jetzt: str) -> int:
        """#492: Was vor #492 ersetzt wurde (#472), steht als „falsche Zahlung“ da, im selben Augenblick und Folgevorgang neu
        zugeordnet. Ist über den alten Beleg seither nirgends anders entschieden und gilt der neue noch (oder ist selbst
        ersetzt, daher schrittweise die Kette zurück), kommt das Paar mit Grund `ersetzt` zu jenem Folgevorgang dazu,
        nur ergänzend. Gibt die Zahl der Belege zurück."""
        db, zahl = self._verbinde(), 0
        try:
            db.execute("BEGIN IMMEDIATE")
            while alte := db.execute(
                    "SELECT e.finom_id, e.sha256, e.betrag, e.regel, e.b_vergeben, n.vorgang, n.ausloeser FROM einspruch e JOIN "
                    "einspruch n ON n.vorgang = e.vorgang + 1 AND n.finom_id = e.finom_id AND n.zeitpunkt = e.zeitpunkt AND "
                    "n.grund = ? AND n.sha256 != e.sha256 WHERE e.grund = ? AND e.gilt = 0 "
                    "AND e.nr = (SELECT max(nr) FROM einspruch x WHERE x.sha256 = e.sha256) "
                    "AND NOT EXISTS (SELECT 1 FROM zuordnung x WHERE x.sha256 = e.sha256) "
                    "AND (EXISTS (SELECT 1 FROM zuordnung x WHERE x.finom_id = n.finom_id AND x.sha256 = n.sha256) OR ? = "
                    "(SELECT grund FROM einspruch x WHERE x.finom_id = n.finom_id AND x.sha256 = n.sha256 ORDER BY nr DESC LIMIT 1)) "
                    "ORDER BY e.nr", (_ZUGEORDNET, FALSCHE_ZAHLUNG, ERSETZT)).fetchall():
                for z in alte:
                    _ergaenze(db, z["vorgang"], z["ausloeser"], [(z["finom_id"], z["sha256"], 0, ERSETZT, z["betrag"], z["regel"],
                                                                  0, z["b_vergeben"])], jetzt)
                zahl += len(alte)
            db.execute("COMMIT")
        finally:
            if db.in_transaction:
                db.execute("ROLLBACK")
            db.close()
        return zahl

    def ersetzen_zurueck(self, finom_id: str, sha256: str, jetzt: str, wieder: bool = False) -> list[str] | None:
        """#492: Nimmt das Ersetzen an der Zahlung zurück, an der jetzt `sha256` hängt: Es gilt wieder, was er ersetzt hatte,
        ganz oder gar nicht; er selbst ist dadurch ersetzt (hängt an keiner Zahlung, zählt nicht als offen). Nur ergänzend.
        Mit `wieder` nimmt es eben dieses Zurücknehmen zurück, solange seither an der Zahlung nichts geschah. Gibt
        die Prüfsummen der wieder geltenden Belege zurück, None, wenn das nicht geht (`_voriger_stand`). Laufsperre wie bei
        `stimmt_nicht`."""
        db = self._verbinde()
        try:
            db.execute("BEGIN IMMEDIATE")
            jetzige, alte = _voriger_stand(db, finom_id, wieder)
            if sha256 not in {z["sha256"] for z in jetzige}:
                return None
            _ergaenze(db, _vorgang(db), alte[0]["sha256"], _ersetzt_zeilen(db, finom_id, jetzige) + [
                (finom_id, z["sha256"], 1, _ZURUECK, z["betrag"], z["regel"], 0, 0) for z in alte], jetzt, alte[0]["vorgang"])
            db.execute("COMMIT")
        finally:
            if db.in_transaction:
                db.execute("ROLLBACK")
            db.close()
        return [z["sha256"] for z in alte]

    def gesperrt(self) -> set[tuple[str, str]]:
        """#375: Paare (finom_id, sha256), die als falsche Zahlung gelöst oder von Hand ersetzt (#492) sind; der Lauf bildet
        sie nicht wieder."""
        db = self._verbinde()
        try:
            return {(z[0], z[1]) for z in db.execute(
                "SELECT finom_id, sha256 FROM einspruch WHERE gilt = 0 AND (grund = ? OR grund = ? AND regel != 'eigenbeleg') AND nr IN "
                "(SELECT max(nr) FROM einspruch WHERE finom_id IS NOT NULL GROUP BY finom_id, sha256)", (FALSCHE_ZAHLUNG, ERSETZT))}
        finally:
            db.close()

    def stimmt_nicht(self, sha256: str, grund: str, jetzt: str) -> list[str] | None:
        """#375: „Stimmt nicht“ zum Beleg, nur ergänzend. `kein_beleg`: markiert ihn und löst seine Zuordnungen;
        `falsche_zahlung`: löst nur die Zuordnungen. Gibt die finom_id der gelösten Zahlungen zurück, die danach offen sind
        (wie `lies_offene_zahlungen`); None, wenn nichts zu tun ist (schon markiert bzw. keiner Zahlung zugeordnet).
        Ob es den Beleg gibt, prüft der Aufrufer; er hält auch die Laufsperre (`dienst._sperre`), sonst ordnet ein
        gleichzeitiger Lauf nach dem alten Stand zu.
        Belegt der Lauf die Datenbank länger als WARTEN Sekunden, kommt `sqlite3.OperationalError`."""
        if grund not in (KEIN_BELEG, FALSCHE_ZAHLUNG):
            raise ValueError("grund")
        db = self._verbinde()
        try:
            db.execute("BEGIN IMMEDIATE")
            zeilen = _zu_loesen(db, sha256, grund)
            if (sha256 in _markierte(db)) if grund == KEIN_BELEG else not zeilen:
                return None
            marke = [(None, sha256, 0, grund, None, None, 0, 0)] if grund == KEIN_BELEG else []
            _ergaenze(db, _vorgang(db), sha256, marke + zeilen, jetzt)
            db.execute("COMMIT")
        finally:
            if db.in_transaction:
                db.execute("ROLLBACK")
            db.close()
        return sorted({z[0] for z in zeilen} & {z["finom_id"] for z in lies_offene_zahlungen(self.pfad, "0000", "9999-12-31")})

    def stimmt_nicht_zurueck(self, sha256: str, jetzt: str) -> list[str] | None:
        """#375: nimmt die jüngste noch wirksame Entscheidung „Stimmt nicht“ zu diesem Beleg zurück, ebenfalls nur ergänzend. Zuordnungen
        gelten wieder, soweit seitdem nichts anderes entschieden ist (`_ruecknahme`). Gibt deren finom_id zurück (leer: nur die
        Marke oder die Sperre fällt); None, wenn es nichts zurückzunehmen gibt. Laufsperre wie bei `stimmt_nicht`."""
        db = self._verbinde()
        try:
            db.execute("BEGIN IMMEDIATE")
            letzte = _letzte_entscheidung(db, sha256)
            marke, wieder, weiter = _ruecknahme(db, letzte, sha256)
            if not (marke or wieder or weiter):
                return None
            _ergaenze(db, _vorgang(db), sha256, ([(None, sha256, 1, _ZURUECK, None, None, 0, 0)] if marke else []) + [
                (z["finom_id"], z["sha256"], 1, _ZURUECK, z["betrag"], z["regel"], 0, 0) for z in wieder], jetzt, letzte)
            for z, vorgang, halter, grund in weiter:
                _ergaenze(db, vorgang, halter, [(z["finom_id"], z["sha256"], 0, grund, z["betrag"], z["regel"], z["z_erledigt"],
                                                 z["b_vergeben"])], jetzt, letzte)
            db.execute("COMMIT")
        finally:
            if db.in_transaction:
                db.execute("ROLLBACK")
            db.close()
        return sorted({z["finom_id"] for z in wieder})

    def zurueck(self, finom_id: str, immer: bool = False) -> bool:
        """Nimmt „Kein Beleg nötig“ zurück, mit `immer` (#155) auch die Regel dieser Gegenpartei; False, wenn nichts
        eingetragen war."""
        db = self._verbinde()
        try:
            db.execute("BEGIN IMMEDIATE")
            weg = db.execute("DELETE FROM ohne_beleg WHERE finom_id = ?", (finom_id,)).rowcount == 1
            if immer and weg:
                db.execute("DELETE FROM ohne_beleg_regel WHERE schluessel = ?", (_schluessel(db, finom_id),))
            db.execute("COMMIT")
        finally:
            db.close()
        return weg
