"""PWA-13 (#283): Die Seiten laden nichts von fremden Servern. Alle Daten sind erfunden.

Drei Sicherungen, damit es dauerhaft so bleibt:
1. jede ausgelieferte Datei der App nennt keine fremde Adresse (neue Dateien im Ordner `web` zählen automatisch mit),
2. jede Schutzangabe des Dienstes erlaubt zum Laden nur die eigene Herkunft,
3. im echten Browser (tests/test_oberflaeche.py, `test_283_...`) geht über alle Ansichten keine Anfrage nach draußen.
"""
import re
from pathlib import Path

import pytest

from belege import dienst

WEB = dienst.WEB
# Dateien der App, die Adressen enthalten können; Lizenztexte der Schriften nennen Projektseiten, laden aber nichts.
DATEIEN = sorted(p for p in WEB.rglob("*") if p.suffix in {".html", ".js", ".css", ".svg", ".webmanifest", ".json"})
# Ein XML-Namensraum ist ein Name, keine Adresse, von der etwas geladen wird.
NAMENSRAUM = "http://www.w3.org/"
FREMD = re.compile(r"(?:https?:)?//[A-Za-z0-9][A-Za-z0-9.-]*\.[A-Za-z]{2,}|@import\s|importScripts\(")
# Schutzangaben: nur diese Quellen sind zum Laden erlaubt; `form-action` ist ein Ziel für Formulare, kein Laden.
ERLAUBT = {"'self'", "'none'", "data:", "sandbox"}


def test_283_es_gibt_dateien_zu_pruefen():
    namen = {p.name for p in DATEIEN}
    assert {"index.html", "app.js", "app.css", "sw.js", "viewport.js", "symbol.svg"} <= namen


@pytest.mark.parametrize("datei", DATEIEN, ids=lambda p: str(p.relative_to(WEB)))
def test_283_datei_nennt_keine_fremde_adresse(datei):
    text = datei.read_text(encoding="utf-8").replace(NAMENSRAUM, "")
    assert FREMD.findall(text) == []


def test_283_schriften_liegen_im_eigenen_ordner():
    assert list((WEB / "schriften").glob("*.woff2")), "die Schriften kommen vom Dienst, nicht von einem Fremdserver"
    assert "@font-face" in (WEB / "app.css").read_text(encoding="utf-8")


def _laden_erlaubt(csp: str) -> dict[str, list[str]]:
    """Alle Anweisungen einer Schutzangabe mit Quellen, die etwas Fremdes laden dürften."""
    zu_viel = {}
    for teil in filter(None, (t.strip() for t in csp.split(";"))):
        name, *quellen = teil.split()
        if name in {"form-action", "frame-ancestors", "base-uri"}:
            continue
        if fremd := [q for q in quellen if q not in ERLAUBT]:
            zu_viel[name] = fremd
    return zu_viel


def test_283_pruefung_erkennt_fremde_quellen():
    assert _laden_erlaubt("default-src 'self'; img-src 'self' data:; form-action https://claude.ai") == {}
    assert _laden_erlaubt("default-src 'self'; script-src https://cdn.beispiel") == {"script-src": ["https://cdn.beispiel"]}
    assert _laden_erlaubt("default-src *") == {"default-src": ["*"]}


@pytest.mark.parametrize("name", ["_SEITE_KOEPFE", "_ZUSTIMMUNG_KOEPFE"])
def test_283_schutzangaben_der_seiten_laden_nur_vom_eigenen_dienst(name):
    csp = getattr(dienst, name)["Content-Security-Policy"]
    assert csp.startswith("default-src 'self'")
    assert _laden_erlaubt(csp) == {}


@pytest.mark.parametrize("name", ["_CSP_DATEI", "_CSP_EINBETTEN"])
def test_283_schutzangaben_der_belegdateien_laden_gar_nichts(name):
    csp = getattr(dienst, name)
    assert csp.startswith("default-src 'none'")
    assert _laden_erlaubt(csp) == {}


async def test_283_ausgelieferte_seite_und_helfer_tragen_die_schutzangabe(aiohttp_client, aiohttp_unused_port, buha):
    port = aiohttp_unused_port()
    client = await aiohttp_client(dienst.app_bauen(buha.einstellungen(port), jetzt=buha.uhr), server_kwargs={"port": port})
    for pfad in ("/", "/sw.js"):
        antwort = await client.get(pfad)
        assert antwort.status == 200, pfad
        csp = antwort.headers["Content-Security-Policy"]
        assert csp.startswith("default-src 'self'") and _laden_erlaubt(csp) == {}, pfad
