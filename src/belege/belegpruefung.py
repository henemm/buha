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


def _gleich_im_archiv(a: Angaben, archiv_angaben: dict[str, Angaben]) -> bool:
    kandidat = {"nummer": a.rechnungsnummer, "datum": (a.datum or a.leistungsdatum or "")[:10],
                "betrag": zuordnung._cent(a) if a.brutto is not None and a.waehrung == "EUR" else None}
    return any(zuordnung._gleiches_dokument(kandidat, b) for b in archiv_angaben.values())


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
    if sha in archiv_hashes:
        return _antwort("schon_da", sha, "archiv", "pruefen.schon_da.archiv")
    a = auslesen.lies(daten, name, regeln)
    if _gleich_im_archiv(a, archiv_angaben):
        return _antwort("schon_da", sha, "archiv_gleich", "pruefen.schon_da.archiv_gleich")
    text = erkennung.pdf_text(daten) if mime_typ(daten, name) == "application/pdf" else ""
    if _beim_steuerbuero(sha, text, bekannt):
        return _antwort("schon_da", sha, "datev", "pruefen.schon_da.datev")
    regel = erkennung.beurteile(name, daten, text, regeln, bekannt)
    if regel.art == erkennung.KEIN_BELEG:
        return _antwort("kein_beleg", sha, regel.grund, "pruefen.kein_beleg")
    unklar = regel.art == erkennung.UNKLAR
    z = _eindeutige_zahlung(sha, a, zahlungen, offene, freie_belege, vergeben)
    if z is not None:
        kurz = {k: z[k] for k in ("datum", "betrag", "gegenpartei", "zweck")}
        return _antwort("zahlung", sha, "eindeutig", "pruefen.zahlung", finom_id=z["finom_id"], zahlung=kurz,
                        unklar=unklar)
    if unklar:
        return _antwort("ohne_zahlung", sha, "unklar", "pruefen.ohne_zahlung.unklar", unklar=True, regel=regel.grund)
    return _antwort("ohne_zahlung", sha, "beleg", "pruefen.ohne_zahlung.beleg", unklar=False)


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
    db = sqlite3.connect(f"{pfad.resolve().as_uri()}?mode=ro", uri=True, timeout=zuordnung.WARTEN)
    db.row_factory = sqlite3.Row
    try:
        da = {z[0] for z in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        zahlungen = [dict(z) for z in db.execute("SELECT * FROM transaktion ORDER BY finom_id")] if "transaktion" in da else []
        vergeben = {x for z in db.execute("SELECT finom_id, sha256 FROM zuordnung") for x in z} if "zuordnung" in da else set()
        zeilen = db.execute("SELECT sha256, angaben FROM beleg_angaben").fetchall() if "beleg_angaben" in da else []
    finally:
        db.close()
    angaben = {}
    for sha, text in zeilen:
        with contextlib.suppress(Exception):  # beschädigter Zwischenstand: zählt nicht
            angaben[sha] = zuordnung._aus_json(text)
    return zahlungen, vergeben, angaben
