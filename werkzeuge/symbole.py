"""Erzeugt die Symbole der installierten App aus src/belege/web/symbol.svg (einmalig bzw. nach einer Änderung des Symbols).

Aufruf: .venv/bin/python werkzeuge/symbole.py  (braucht Playwright mit Chromium aus der Gruppe `dev`)
"""
import asyncio
import re
from pathlib import Path

from playwright.async_api import async_playwright

WEB = Path(__file__).parent.parent / "src" / "belege" / "web"
# Datei, Kantenlänge, randlos (Fläche bis zum Rand, wie Android-Masken und iOS es brauchen), Größe des Zeichens
BILDER = (("symbol-192.png", 192, False, 1.0), ("symbol-512.png", 512, False, 1.0),
          ("symbol-maske-512.png", 512, True, 0.72), ("symbol-apple-180.png", 180, True, 0.9))


def bild(svg: str, randlos: bool, anteil: float) -> str:
    if not randlos:
        return svg
    farbe = re.search(r'fill="(#[0-9A-Fa-f]{6})"', svg).group(1)
    innen = re.sub(r"^<svg[^>]*>|</svg>$", "", svg.strip())
    innen = re.sub(r'<rect x="4" y="4"[^>]*/>', "", innen, count=1)  # die abgerundete Fläche weicht der randlosen
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 56 56"><rect width="56" height="56" fill="{farbe}"/>'
            f'<g transform="translate(28 28) scale({anteil}) translate(-28 -28)">{innen}</g></svg>')


async def main() -> None:
    svg = (WEB / "symbol.svg").read_text(encoding="utf-8")
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        for datei, kante, randlos, anteil in BILDER:
            seite = await browser.new_page(viewport={"width": kante, "height": kante})
            await seite.set_content(f'<style>html,body{{margin:0;background:transparent}}svg{{display:block;width:{kante}px;height:{kante}px}}</style>'
                                    + bild(svg, randlos, anteil))
            await seite.screenshot(path=str(WEB / datei), omit_background=True)
            await seite.close()
        await browser.close()


asyncio.run(main())
