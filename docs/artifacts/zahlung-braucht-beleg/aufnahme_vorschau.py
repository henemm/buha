"""Nur für die Vorschau #219 (nicht committen): Heute und Entwürfe als Bild aus der echten App, alles erfunden."""
import os

import pytest
from test_oberflaeche import BREIT, anhaenge_seite, browser  # noqa: F401
from playwright.async_api import expect

ZIEL = os.environ.get("VORSCHAU_ZIEL", "/tmp/vorschau-219")

CSS = """
#entscheiden{position:sticky;bottom:0;z-index:3;margin:0 -2px;padding:10px 2px;background:var(--glas);
  backdrop-filter:blur(18px) saturate(1.4);-webkit-backdrop-filter:blur(18px) saturate(1.4);border-radius:14px}
.kasten.claude .kopf{display:flex;justify-content:space-between;align-items:center}
.kasten.claude .stand{font-size:.75rem;font-weight:600;color:var(--muted);background:var(--col);border-radius:6px;padding:2px 8px}
.kasten.claude .blase{background:var(--col);border-radius:10px;padding:8px 12px;margin:10px 0}
.kasten.claude .blase small{display:block;color:var(--muted);font-size:.75rem}
.kasten.claude .eingabe{display:flex;gap:10px}.kasten.claude .eingabe .feld{flex:1}
.antwort{display:flex;gap:12px;align-items:flex-start;margin:6px 0 4px}
.antwort .sym{flex:none;width:34px;height:34px;border-radius:10px;display:grid;place-items:center;background:var(--col);color:var(--muted)}
.antwort .sym svg{width:20px;height:20px;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}
.antwort.warn .sym{background:color-mix(in srgb,var(--warn) 12%,transparent);color:var(--warn)}
.antwort b{display:block;font-size:1rem}
.antwort span{color:var(--muted);font-size:.875rem}
.gruende-liste{margin:8px 0 0;padding:0 0 0 18px;color:var(--ink);font-size:.875rem;line-height:1.5}
.gruende-liste li{margin:2px 0}
.belegt-zeile{display:flex;justify-content:space-between;gap:12px;align-items:center;border:1px solid var(--line);border-radius:12px;padding:10px 12px;margin:10px 0 0}
.belegt-zeile .txt{display:flex;flex-direction:column;gap:2px}
.belegt-zeile .txt span{color:var(--muted);font-size:.875rem}
.belegt-zeile .marke{font-style:normal;font-size:.75rem;font-weight:600;color:var(--muted);background:var(--col);border-radius:99px;padding:1px 8px;align-self:flex-start}
.belegt-zeile .wert{text-align:right;font-variant-numeric:tabular-nums}.belegt-zeile .wert time{display:block;color:var(--muted);font-size:.8125rem}
dl.angaben dd.konto{display:flex;flex-direction:column;align-items:flex-end;gap:2px;text-align:right}
dl.angaben dd.konto b{font-weight:700}
dl.angaben dd.konto.warn b{color:var(--warn)}
dl.angaben dd.konto.ok b{color:var(--accent)}
dl.angaben dd.konto small{color:var(--muted);font-size:.8125rem}
dl.angaben dd.konto a{color:var(--accent);font-weight:600;font-size:.875rem;text-decoration:none}
"""

GELD = ('<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="6" width="18" height="12" rx="2.5"/>'
        '<circle cx="12" cy="12" r="2.5"/></svg>')
WARN = ('<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 4l9 16H3z"/><path d="M12 10v4M12 17.2v.1"/></svg>')

CLAUDE = """<div class="kasten claude"><div class="kopf"><h3>Hinweis an Claude</h3><span class="stand">Claude liest …</span></div>
<div class="blase"><small>Du · 27.12. 09:12</small>Bitte prüfen, ob das zum Auftrag 118 gehört.</div>
<div class="eingabe"><input class="feld" placeholder="Weiterer Hinweis …"><button class="btn quiet" type="button">Senden</button></div></div>"""

A_KEINE = f"""<div class="kasten vorschlaege entwurf"><h3>Gehört zu einer Zahlung?</h3>
<div class="antwort"><span class="sym">{GELD}</span><div><b>Im Konto wartet keine Zahlung auf diesen Beleg.</b>
<span>Geprüft: alle Zahlungen ohne Beleg vom 1.10. bis 20.12.2026.</span></div></div>
<ul class="gruende-liste"><li>Noch nicht bezahlt oder erst in den letzten 7 Tagen: dann erscheint die Zahlung später hier.</li>
<li>Von einem anderen Konto oder bar bezahlt: dann archivieren.</li>
<li>Kein Beleg, etwa Angebot, Mahnung oder Werbung: dann weglassen.</li></ul></div>"""

A_BELEGT = f"""<div class="kasten vorschlaege entwurf"><h3>Gehört zu einer Zahlung?</h3>
<div class="antwort warn"><span class="sym">{WARN}</span><div><b>Die passende Zahlung hat schon einen Beleg.</b>
<span>Vielleicht ist dieser Anhang derselbe Beleg noch einmal.</span></div></div>
<div class="belegt-zeile"><div class="txt"><b>Beispiel Werkstatt GmbH</b><span>Auftrag 2026-118</span>
<i class="marke">Beleg: rechnung-118.pdf</i></div><div class="wert"><b>−480,00 €</b><time>17.12.2026</time></div></div>
<p class="hinweis">Ist es derselbe Beleg, lass den Anhang weg. Ist es ein anderer (etwa eine zweite Rate), archiviere ihn.</p></div>"""


def _b_zeile(art):
    if art == "keine":
        dd = ('<dd class="konto"><b>Keine wartet auf diesen Beleg</b><small>geprüft vom 1.10. bis 20.12.2026</small></dd>')
    elif art == "belegt":
        dd = ('<dd class="konto warn"><b>Schon belegt: Beispiel Werkstatt GmbH, 17.12.</b>'
              '<small>möglicher Doppelbeleg</small></dd>')
    else:
        dd = '<dd class="konto ok"><b>2 passende Zahlungen ohne Beleg</b><a href="#">Unten zuordnen ↓</a></dd>'
    return f'<div><dt>Zahlung im Konto</dt>{dd}</div>'


B_HILFE = {"keine": '<p class="hinweis">Noch nicht bezahlt (Zahlungen der letzten 7 Tage fehlen noch), anderes Konto '
                    'oder bar: archivieren, wenn es ein Beleg ist. Angebot, Mahnung, Werbung: weglassen.</p>',
           "belegt": '<p class="hinweis">Die Zahlung an Beispiel Werkstatt GmbH über 480,00 € hat schon den Beleg '
                     'rechnung-118.pdf. Derselbe Beleg noch einmal: weglassen.</p>'}


async def _vorbereiten(seite, mit_claude=True):
    await seite.evaluate("c => { const s = new CSSStyleSheet(); s.replaceSync(c); document.adoptedStyleSheets = [...document.adoptedStyleSheets, s]; }", CSS)
    if mit_claude:
        await seite.evaluate("h => document.querySelector('#anhangAngaben').insertAdjacentHTML('afterend', h)", CLAUDE)


async def _bild(seite, name, unten=False):
    if unten:
        await seite.evaluate("document.querySelector('#anhaenge > .detail').scrollTop = 1e6")
    await seite.wait_for_timeout(300)
    await seite.screenshot(path=os.path.join(ZIEL, name))


@pytest.mark.parametrize("browser", ["chromium"], indirect=True)
async def test_vorschau(anhaenge_seite):
    from conftest import anhaenge_standard, zahlung

    os.makedirs(ZIEL, exist_ok=True)
    daten = [a for a in anhaenge_standard() if a["dateiname"] in ("scan-auftrag-118.pdf", "reiseunterlagen.pdf",
                                                                  "vertrag-2027.pdf")]
    zahlungen = [zahlung("Z-EIN", "2026-11-20", 250000, "Muster Kunde GmbH", "Rechnung 77")]

    erste = await anhaenge_seite(daten, groesse=BREIT, zahlungen=zahlungen)

    async def neu():
        await erste.reload()
        await expect(erste.locator("#anhang h2")).to_have_text("Beispiel Werkstatt GmbH")
        return erste

    s = await neu()
    await _bild(s, "heute.png")
    # Entwurf A: Kasten immer da
    for art, html in (("keine", A_KEINE), ("belegt", A_BELEGT)):
        s = await neu()
        await _vorbereiten(s)
        await s.evaluate("h => document.querySelector('#entscheiden').insertAdjacentHTML('beforebegin', h)", html)
        await _bild(s, f"a-{art}-oben.png")
        await _bild(s, f"a-{art}.png", unten=True)
    # Entwurf B: Antwort in den Angaben
    for art in ("keine", "belegt"):
        s = await neu()
        await _vorbereiten(s)
        await s.evaluate("""([z, h]) => { const dl = document.querySelector('#anhangAngaben');
          dl.firstElementChild.insertAdjacentHTML('afterend', z); if (h) dl.insertAdjacentHTML('afterend', h); }""",
                         [_b_zeile(art), B_HILFE.get(art, "")])
        await _bild(s, f"b-{art}.png")
