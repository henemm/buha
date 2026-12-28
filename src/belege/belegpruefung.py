"""#252: Beleg an BuHa geben, Schritt 1: Urteil über eine Datei nach den Regeln des Laufs, ohne etwas zu schreiben.

`urteile` ist rein (liest und schreibt nichts); die Stufen rufen nur die bestehenden Regeln auf (`erkennung.beurteile`,
`auslesen.lies`, `zuordnung._eindeutig`, `zuordnung._gleiches_dokument`). `lies_bewegungen` liest die Datenbank nur
(`mode=ro`) und legt nichts an. Spec docs/specs/eingang/beleg-pruefen.md."""
from __future__ import annotations

import contextlib
import hashlib
import shutil
import sqlite3
import tempfile
from pathlib import Path

from . import auslesen, erkennung, texte_de, zuordnung
from .auslesen import Angaben
from .formate import mime_typ


def _antwort(urteil: str, sha: str, grund: str, schluessel: str, **mehr) -> dict:
    text = texte_de.TEXTE[schluessel].format(grund=grund, regel=mehr.get("regel", ""))
    return {"urteil": urteil, "sha256": sha, "grund": grund, "text": text, **mehr}


def _kurz(a: Angaben | None) -> dict:
    """#254: die gelesenen Angaben, die das Ergebnisfenster zeigt (Betrag in Cent, nur EUR)."""
    a = a or Angaben()
    datum = (a.datum or a.leistungsdatum or "")[:10] or None
    return {"aussteller": a.aussteller, "nummer": a.rechnungsnummer, "datum": datum,
            "betrag": zuordnung._cent(a) if a.brutto is not None and a.waehrung == "EUR" else None}


def _gleich_im_archiv(a: Angaben, archiv_angaben: dict[str, Angaben]) -> str | None:
    """Die Prüfsumme des ersten gleichen Belegs im Archiv, sonst None."""
    kandidat = _kurz(a)
    return next((s for s, b in archiv_angaben.items() if zuordnung._gleiches_dokument(kandidat, b)), None)


def _archivbeleg(sha: str, archiv_angaben: dict[str, Angaben], sonst: Angaben | None = None) -> dict:
    """#254: Prüfsumme und gespeicherte Angaben des archivierten Belegs (ohne gespeicherte: `sonst`)."""
    return {"beleg": {"sha256": sha, "angaben": _kurz(archiv_angaben.get(sha, sonst))}}


def _beim_steuerbuero(sha: str, text: str, bekannt: erkennung.Bekannt) -> bool:
    """Dieselbe Bedingung wie die erste Zeile von `erkennung.beurteile`, vorgezogen für den eigenen Grund."""
    return sha in bekannt.hashes or erkennung.normiert(text) in bekannt.texte


def _eindeutige_zahlung(sha: str, a: Angaben, zahlungen: list[dict], offene: list[dict],
                        freie_belege: list[tuple[str, Angaben]], vergeben: set[str]) -> dict | None:
    """Das Paar der Lauf-Regel `_eindeutig` mit dieser Datei, freie Belege als Mitbewerber; nur offene Zahlungen."""
    belege = [(sha, a), *((s, b) for s, b in freie_belege if s != sha)]
    ids = [p[0] for p in zuordnung._eindeutig(zahlungen, belege, set(vergeben)) if p[1] == sha]
    treffer = [z for z in offene if z["finom_id"] in ids]
    return treffer[0] if len(ids) == 1 and len(treffer) == 1 else None


def urteile(daten: bytes, name: str, regeln: erkennung.Regeln, bekannt: erkennung.Bekannt, archiv_hashes: set[str],
            archiv_angaben: dict[str, Angaben], zahlungen: list[dict], offene: list[dict],
            freie_belege: list[tuple[str, Angaben]], vergeben: set[str]) -> dict:
    """Urteil in fester Reihenfolge: schon_da (archiv, archiv_gleich, datev), kein_beleg, zahlung, ohne_zahlung."""
    sha = hashlib.sha256(daten).hexdigest()
    a = auslesen.lies(daten, name, regeln)
    angaben = _kurz(a)  # #254: gelesen wie vorher, nur jetzt auch vor dem ersten Urteil
    if sha in archiv_hashes:
        return _antwort("schon_da", sha, "archiv", "pruefen.schon_da.archiv", angaben=angaben,
                        **_archivbeleg(sha, archiv_angaben, a))  # dieselbe Datei: dieselben Angaben
    if (gleich := _gleich_im_archiv(a, archiv_angaben)) is not None:
        return _antwort("schon_da", sha, "archiv_gleich", "pruefen.schon_da.archiv_gleich", angaben=angaben,
                        **_archivbeleg(gleich, archiv_angaben))
    text = erkennung.pdf_text(daten) if mime_typ(daten, name) == "application/pdf" else ""
    if _beim_steuerbuero(sha, text, bekannt):
        return _antwort("schon_da", sha, "datev", "pruefen.schon_da.datev", angaben=angaben)
    regel = erkennung.beurteile(name, daten, text, regeln, bekannt)
    if regel.art == erkennung.KEIN_BELEG:
        return _antwort("kein_beleg", sha, regel.grund, "pruefen.kein_beleg")  # #252 AC-4: ohne Inhalte der Datei
    unklar = regel.art == erkennung.UNKLAR
    angaben = {} if unklar else {"angaben": angaben}  # #252 AC-4: von keinem sicheren Beleg keine Inhalte
    z = _eindeutige_zahlung(sha, a, zahlungen, offene, freie_belege, vergeben)
    if z is not None:
        kurz = {k: z[k] for k in ("datum", "betrag", "gegenpartei", "zweck")}
        return _antwort("zahlung", sha, "eindeutig", "pruefen.zahlung", finom_id=z["finom_id"], zahlung=kurz,
                        unklar=unklar, **angaben)
    if unklar:
        return _antwort("ohne_zahlung", sha, "unklar", "pruefen.ohne_zahlung.unklar", unklar=True, regel=regel.grund)
    return _antwort("ohne_zahlung", sha, "beleg", "pruefen.ohne_zahlung.beleg", unklar=False, **angaben)


@contextlib.contextmanager
def schnappschuss(pfad: Path):
    """Kopie der Datenbank in einem Wegwerf-Ordner, damit im Datenordner keine Datei entsteht (eine Verbindung zu einer
    Datenbank im WAL-Modus legt sonst `-shm` und `-wal` an, auch nur lesend). Die Quelle wird nie per sqlite geöffnet:
    Hauptdatei und, falls da, `-wal` werden als Dateien kopiert; sqlite spielt die WAL erst in der Kopie ein (`-shm`
    baut es dort neu). Fehlt die Datei: `pfad`."""
    if not pfad.exists():
        yield pfad
        return
    with tempfile.TemporaryDirectory() as ordner:
        kopie = Path(ordner) / pfad.name
        shutil.copyfile(pfad, kopie)
        with contextlib.suppress(FileNotFoundError):  # keine -wal: alles steht in der Hauptdatei
            shutil.copyfile(pfad.with_name(pfad.name + "-wal"), kopie.with_name(kopie.name + "-wal"))
        yield kopie


def lies_bewegungen(pfad: Path) -> tuple[list[dict], set[str], dict[str, Angaben]]:
    """Nur lesend (`mode=ro`): alle Zahlungen, die vergebenen Kennungen aus `zuordnung` (Zahlungen und Belege) und die
    Angaben archivierter Belege. Fehlt die Datei oder eine Tabelle, ist der Teil leer; nichts wird angelegt."""
    if not pfad.exists():
        return [], set(), {}
    db = zuordnung.lesend(pfad)
    db.row_factory = sqlite3.Row
    try:
        da = {z[0] for z in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        zahlungen = [dict(z) for z in db.execute("SELECT * FROM transaktion ORDER BY finom_id")] if "transaktion" in da else []
        vergeben = {x for z in db.execute("SELECT finom_id, sha256 FROM zuordnung") for x in z} if "zuordnung" in da else set()
        zeilen = db.execute("SELECT sha256, angaben FROM beleg_angaben").fetchall() if "beleg_angaben" in da else []
    finally:
        db.close()
    angaben = {}
    markiert = zuordnung.lies_kein_beleg(pfad)  # #375
    for sha, text in (z for z in zeilen if z[0] not in markiert):
        with contextlib.suppress(Exception):  # beschädigter Zwischenstand: zählt nicht
            angaben[sha] = zuordnung._aus_json(text)
    return zahlungen, vergeben, angaben
