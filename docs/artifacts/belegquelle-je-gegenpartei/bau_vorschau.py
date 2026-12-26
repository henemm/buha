"""Vorschau #158: Heute, Entwurf A, Alternative B als echte Web-App-Bilder (hell, 1440 px). Alle Daten erfunden.

Aufruf: python bau_vorschau.py <basis-url> <mail-datei> <zielordner>; der Dienst läuft mit BUHA_ADRESSE=test@example.com.
/api/aufgaben wird per Playwright-Route mit erfundenen Zahlungen beantwortet; die Entwürfe entstehen per DOM-Einschub.
"""
import asyncio, json, pathlib, re, sys
from playwright.async_api import async_playwright

BASIS, MAIL, ZIEL = sys.argv[1], pathlib.Path(sys.argv[2]), pathlib.Path(sys.argv[3])
ADRESSE = "test@example.com"

AUFGABEN = {
    "stapel": [
        {"sha256": "a" * 64, "grund": "kein Betrag", "dateiname": "angebot.pdf", "datum": "2026-12-15",
         "von": "Muster Druckerei <info@muster-druckerei.example>", "betreff": "Angebot Visitenkarten"},
    ],
    "weggelassen": [],
    "zahlungen": [
        {"finom_id": "z1", "gegenpartei": "Muster Hosting GmbH", "zweck": "MH-2026-1207 Server Dezember",
         "datum": "2026-12-18", "betrag": -11900, "vorschlaege": []},
        {"finom_id": "z2", "gegenpartei": "Beispiel Telefon GmbH", "zweck": "Kundennr. 55 1029 Dezember",
         "datum": "2026-12-12", "betrag": -3990, "vorschlaege": []},
        {"finom_id": "z3", "gegenpartei": "Erfundene Kanzlei", "zweck": "Honorar November",
         "datum": "2026-12-05", "betrag": -59500, "vorschlaege": []},
    ],
    "buchungen": [], "gebucht": [],
}

KASTEN_A = """
const k = document.createElement('div'); k.className = 'kasten quelle-vz';
k.innerHTML = '<h3>Woher kommt der Beleg?</h3>'
 + '<p class="dsub">Hier sucht das Programm jeden Tag nach Belegen von Muster Hosting GmbH.</p>'
 + '<div class="kz"><span><b class="adr">rechnung@muster-hosting.example</b> <i class="marke leise">gelernt</i></span><button class="verweis" type="button">Entfernen</button></div>'
 + '<div class="kz"><span><b class="adr">buchhaltung@muster-hosting.example</b> <i class="marke">von dir</i></span><button class="verweis" type="button">Entfernen</button></div>'
 + '<div class="zufuegen" style="display:grid;grid-template-columns:1fr auto;gap:10px;margin-top:12px"><input class="feld" style="margin:0;width:100%" placeholder="Weitere Absenderadresse, z. B. rechnung@firma.de"><button class="btn quiet" type="button">Hinzufügen</button></div>'
 + '<p class="hinweis">Gilt für alle Zahlungen an Muster Hosting GmbH. Eine neue Adresse wird beim nächsten täglichen Lauf durchsucht.</p>';
const st = document.createElement('style');
st.textContent = '.quelle-vz .adr{color:var(--ink);font-weight:600;overflow-wrap:anywhere}.quelle-vz .kz span{display:flex;gap:8px;align-items:center;flex-wrap:wrap}'
 + '.quelle-vz .kz .verweis{padding:4px 0;font-size:.875rem}.quelle-vz .zufuegen{display:flex!important;flex-direction:row!important;flex-wrap:nowrap;gap:10px;margin-top:12px}.quelle-vz .zufuegen .feld{margin:0;flex:1;width:auto}.quelle-vz .zufuegen .btn{flex:none}'
 + '.quelle-vz .marke.leise{color:var(--muted);border-color:var(--line)}';
document.head.append(st);
"""

async def anmelden(seite):
    await seite.request.post(BASIS + "/api/anmeldung/code", data=json.dumps({"adresse": ADRESSE}),
                             headers={"Content-Type": "application/json", "Origin": BASIS})
    codes = []
    for _ in range(50):
        if MAIL.exists() and (codes := re.findall(r"\b(\d{6})\b", MAIL.read_text())):
            break
        await asyncio.sleep(0.1)
    r = await seite.request.post(BASIS + "/api/anmeldung/pruefen", data=json.dumps({"adresse": ADRESSE, "code": codes[-1]}),
                                 headers={"Content-Type": "application/json", "Origin": BASIS})
    assert r.ok, await r.text()

async def bild(seite, name):
    await seite.set_viewport_size({"width": 1440, "height": 900})
    await seite.wait_for_timeout(200)
    h = await seite.evaluate("Math.max(document.documentElement.scrollHeight, document.body.scrollHeight)")
    await seite.set_viewport_size({"width": 1440, "height": max(900, h)})
    await seite.wait_for_timeout(200)
    await seite.screenshot(path=str(ZIEL / f"{name}.png"))

async def frisch(seite):
    await seite.goto(BASIS + "/")
    await seite.wait_for_selector("#zahlungZeilen .zeile")
    await seite.locator("#zahlungZeilen .zeile").first.click()
    await seite.wait_for_selector("#zahlung:not([hidden])")
    await seite.wait_for_timeout(300)

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        seite = await b.new_page(viewport={"width": 1440, "height": 900}, color_scheme="light")
        await anmelden(seite)
        await seite.route("**/api/aufgaben", lambda r: r.fulfill(status=200, content_type="application/json",
                                                                 body=json.dumps(AUFGABEN)))
        await frisch(seite)
        await bild(seite, "heute")

        await frisch(seite)
        await seite.evaluate(KASTEN_A + "document.querySelector('#zahlung .nachreichen').after(k);")
        await bild(seite, "entwurf-a")

        await frisch(seite)
        await seite.evaluate(KASTEN_A + """
k.querySelector('h3').remove(); k.querySelector('.dsub').textContent = 'Absenderadressen, bei denen das Programm jeden Tag nach Belegen sucht.';
const liste = document.querySelector('#zahlungGruppe');
const kopf = document.createElement('div'); kopf.className = 'zkopf'; kopf.innerHTML = '<b>Belegquellen</b><span>3 Geschäftspartner</span>';
const g = document.createElement('div'); g.className = 'gruppe';
const zeilen = [['Muster Hosting GmbH','2 Adressen'],['Beispiel Telefon GmbH','rechnung@beispiel-telefon.example'],['Erfundene Kanzlei','noch keine Adresse']];
g.innerHTML = zeilen.map((z, i) => '<button class="zeile' + (i === 0 ? ' gewaehlt' : '') + '" type="button"><span class="txt"><b>' + z[0] + '</b><span>' + z[1] + '</span></span></button>').join('');
liste.after(kopf, g);
for (const x of document.querySelectorAll('#zahlungZeilen .zeile')) x.classList.remove('gewaehlt');
const z = document.querySelector('#zahlung');
z.querySelectorAll(':scope > :not(.zurueck)').forEach(e => e.remove());
z.insertAdjacentHTML('beforeend', '<p class="dkopf">Belegquelle</p><h2>Muster Hosting GmbH</h2><p class="dsub">Gilt für alle Zahlungen an diesen Geschäftspartner.</p>');
z.append(k);
""")
        await bild(seite, "alternative-b")
        await b.close()

asyncio.run(main())
print("ok")
