"""#286 (PWA-25): die Spur der App im echten Browser (Chromium und WebKit) bis in anmeldung.sqlite. Alle Daten sind erfunden."""
import asyncio
import contextlib
import json
import re
import sqlite3
import time
from datetime import date, timedelta

import pytest

pytest.importorskip("playwright")
from playwright.async_api import expect  # noqa: E402

from belege import dienst  # noqa: E402

BREIT = (1280, 900)
SUCHBEGRIFF = "Wunderbegriffxyz"
ADRESSE_FREMD = "anna.beispiel@beispiel.example"
ZAHLUNG = "Z-BEISPIEL-0815"
# Beide Sendedurchgänge abwarten: ein laufender (etwa der der App) und ein frischer mit allem, was bis jetzt notiert ist.
SENDEN = """async () => {
  const m = await import('/app/spur.js');
  const post = z => fetch('/api/geraetelog', { method: 'POST', headers: { 'Content-Type': 'application/json' },
                                               body: JSON.stringify(z) }).then(r => r.status);
  await m.spurSenden(post);
  await m.spurSenden(post);
}"""


@pytest.fixture
async def spur_seite(aiohttp_server, aiohttp_unused_port, browser, buha, merkliste):
    """`oeffnen(...)`: Dienst (mit Merkliste und Zahlungen, wenn `zahlungen` gesetzt), angemeldeter Kontext ohne Helfer,
    Startseite. `seite.fehler` sammelt Seitenfehler; `init` ist ein Skript, das vor der App läuft."""
    kontexte = []

    async def oeffnen(vorher=None, anmelden=True, zahlungen=None, init=None):
        port = aiohttp_unused_port()
        m = None
        if zahlungen is not None:
            m = merkliste()
            m.zahlungen(zahlungen)
        app = dienst.app_bauen(buha.einstellungen(port), **({"konfig": m.konfig, "postfach": m.postfach} if m else {}))
        server = await aiohttp_server(app, port=port)
        adresse = f"http://{server.host}:{server.port}"
        kontext = await browser.new_context(viewport={"width": BREIT[0], "height": BREIT[1]}, locale="de-DE",
                                            timezone_id="UTC", service_workers="block")
        kontexte.append(kontext)
        if anmelden:
            await buha.anmelden_im_browser(kontext, adresse)
        if init:
            await kontext.add_init_script(script=init)
        seite = await kontext.new_page()
        seite.adresse, seite.m, seite.app, seite.fehler = adresse, m, app, []
        seite.on("pageerror", lambda f: seite.fehler.append(str(f)))
        if vorher:
            await vorher(seite)
        await seite.goto(adresse + "/")
        return seite

    yield oeffnen
    for k in kontexte:
        await k.close()


def zeilen(buha) -> list[dict]:
    """Die beim Dienst gespeicherten Zeilen als {nr, art, d, roh} (roh: Art und Angaben als Text)."""
    with contextlib.closing(sqlite3.connect(buha.daten / "anmeldung.sqlite")) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name = 'geraetelog'").fetchone():
            return []
        roh = db.execute("SELECT nr, art, daten FROM geraetelog ORDER BY geraet, nr").fetchall()
    return [{"nr": n, "art": a, "d": json.loads(d), "roh": a + " " + d} for n, a, d in roh]


async def warten_auf(buha, bedingung, sekunden=8.0):
    """Wartet kurz abfragend, bis die gespeicherten Zeilen `bedingung` erfüllen; gibt sie zurück."""
    ende = time.monotonic() + sekunden
    while not bedingung(z := zeilen(buha)) and time.monotonic() < ende:
        await asyncio.sleep(0.1)
    return z


def arten(z):
    return [x["art"] for x in z]


async def aufgaben_da(seite, timeout=5000):
    await expect(seite.locator("#leer strong")).to_be_visible(timeout=timeout)  # der Wortlaut steht schon vor der Liste
    await expect(seite.locator("#leer strong")).to_have_text("Alles erledigt")
    await expect(seite.locator("#fehler")).to_be_hidden()


# ---- AC-1: Fehler und Ablehnung kommen an -------------------------------------------------------------------------

async def test_286_ac1_fehler_und_ablehnung_beim_dienst(spur_seite, buha):
    seite = await spur_seite(zahlungen=[])  # mit Archiv: die Liste der Belege lädt
    await expect(seite.locator("#anhangZeilen .zeile")).to_have_count(3)
    # Die App sendet nach dem ersten gelungenen Abruf von selbst: Start und Anfragen sind da.
    z = await warten_auf(buha, lambda z: {"start", "anfrage"} <= set(arten(z)))
    start = next(x for x in z if x["art"] == "start")["d"]
    assert set(start) == {"fassung", "online", "installiert", "helfer"} and start["online"] is True
    # Ein nicht abgefangener Fehler im Code der App (der Knopf zum Feld #zhinweisText fehlt, nur app.js fasst ihn an) und
    # ein nicht abgefangener Promise-Fehler
    await seite.evaluate("() => { document.querySelector('#zhinweisSenden').remove();"
                         " document.querySelector('#zhinweisText').dispatchEvent(new Event('input')); }")
    await seite.evaluate(f"() => {{ Promise.reject(new Error('Abruf für {ADRESSE_FREMD} mit Nummer 4711 ' + 'lang '.repeat(80))); }}")
    await seite.wait_for_timeout(300)
    assert len(seite.fehler) == 2, seite.fehler  # beide bleiben unbehandelt: die Spur fängt sie nicht ab
    # danach lädt eine Liste
    async with seite.expect_response(lambda a: a.url.endswith("/api/belege") and a.ok):
        await seite.locator("#navBelege").click()
    await seite.evaluate(SENDEN)
    z = zeilen(buha)
    fehler = [x["d"] for x in z if x["art"] == "fehler"]
    ablehnung = [x["d"] for x in z if x["art"] == "ablehnung"]
    assert len(fehler) == 1 and len(ablehnung) == 1, arten(z)
    assert re.fullmatch(r"(app|spur)\.js:\d+", fehler[0]["ort"]), fehler[0]
    assert fehler[0]["meldung"] and len(fehler[0]["meldung"]) <= 200
    meldung = ablehnung[0]["meldung"]
    assert meldung.startswith("Abruf für {adresse} mit Nummer {n} lang") and len(meldung) == 200, meldung
    assert arten(z).count("start") == 1
    assert {"pfad": "/api/belege", "ergebnis": 200} == {k: v for k, v in next(
        x["d"] for x in z if x["art"] == "anfrage" and x["d"]["pfad"] == "/api/belege").items() if k != "dauer"}


# ---- AC-2: Hänger und Zeitgrenze ----------------------------------------------------------------------------------

async def test_286_ac2_haengende_anfrage_steht_als_haengt(spur_seite, buha):
    async def vorher(seite):
        async def zurueckhalten(route):
            await asyncio.sleep(6)
            with contextlib.suppress(Exception):
                await route.continue_()

        await seite.route("**/api/aufgaben", zurueckhalten)

    seite = await spur_seite(vorher=vorher)
    await aufgaben_da(seite, timeout=12000)
    await seite.evaluate(SENDEN)
    haengt = [x["d"] for x in zeilen(buha) if x["art"] == "haengt"]
    assert len(haengt) == 1 and haengt[0]["pfad"] == "/api/aufgaben" and haengt[0]["dauer"] >= 5000, haengt
    anfrage = [x["d"] for x in zeilen(buha) if x["art"] == "anfrage" and x["d"]["pfad"] == "/api/aufgaben"]
    assert anfrage and anfrage[0]["ergebnis"] == 200 and anfrage[0]["dauer"] >= 6000, anfrage


async def test_286_ac2_zeitgrenze_steht_als_anfrage(spur_seite, buha):
    async def vorher(seite):
        async def nie(route):
            await asyncio.sleep(11)
            with contextlib.suppress(Exception):
                await route.abort()

        await seite.route("**/api/aufgaben", nie)

    seite = await spur_seite(vorher=vorher)
    await expect(seite.locator("#fehler")).to_be_visible(timeout=15000)  # nach 10 s bricht die App ab
    await seite.evaluate(SENDEN)
    anfrage = [x["d"] for x in zeilen(buha) if x["art"] == "anfrage" and x["d"]["pfad"] == "/api/aufgaben"]
    assert anfrage and anfrage[0]["ergebnis"] == "zeitgrenze" and anfrage[0]["dauer"] >= 10000, anfrage
    assert [x["d"]["pfad"] for x in zeilen(buha) if x["art"] == "haengt"] == ["/api/aufgaben"]


# ---- AC-3: keine Belegdaten in der Spur ---------------------------------------------------------------------------

async def test_286_ac3_suche_und_kennungen_bleiben_auf_dem_geraet(spur_seite, buha):
    from conftest import zahlung

    tag = (date.today() - timedelta(days=30)).isoformat()
    seite = await spur_seite(zahlungen=[zahlung(ZAHLUNG, tag, -490, "Beispielbank AG", "Kontoführung")])
    sha = seite.m.sha("scan-auftrag-118.pdf")
    # Ein Anhang wird entschieden (Pfad mit Belegkennung), eine Zahlung durchsucht (Kennung und Suchbegriff)
    knopf = seite.locator("#anhang").get_by_role("button", name="Weglassen", exact=True)
    async with seite.expect_response(lambda a: a.url.endswith(f"/api/aufgaben/{sha}/weglassen")):
        await knopf.click()
    await seite.locator("#reiterZahlungen").click()
    await seite.locator("#zahlungZeilen .zeile").nth(0).click()
    feld = seite.locator("#zahlung .vorschlaege").get_by_placeholder("Andere Anhänge, Mails und Belege durchsuchen",
                                                                       exact=True)
    async with seite.expect_response(lambda a: "/suche?q=" + SUCHBEGRIFF in a.url):
        await feld.fill(SUCHBEGRIFF)
    # Eine Datei der Belege abgerufen und eine Fehlermeldung mit Pfad, Abfrage und Adresse
    await seite.evaluate("""async ([sha, begriff, adresse]) => {
      const m = await import('/app/spur.js');
      m.notieren('anfrage', { pfad: m.spurPfad('/api/aufgaben/' + sha + '/datei?q=' + begriff + '#seite=2'), dauer: 1, ergebnis: 200 });
      Promise.reject(new Error('Zeitgrenze /api/aufgaben/' + sha + '/datei?q=' + begriff + ' an ' + adresse));
    }""", [sha, SUCHBEGRIFF, ADRESSE_FREMD])
    await seite.wait_for_timeout(200)
    await seite.evaluate(SENDEN)
    z = zeilen(buha)
    pfade = {x["d"].get("pfad") for x in z}
    assert {"/api/zahlungen/{x}/suche", "/api/aufgaben/{x}/datei", "/api/aufgaben/{x}/weglassen"} <= pfade, pfade
    assert "Zeitgrenze /api/aufgaben/{x}/datei an {adresse}" in [x["d"].get("meldung") for x in z]
    for x in z:
        for verboten in (SUCHBEGRIFF, sha, sha[:16], ZAHLUNG, "0815", "?", "@", ADRESSE_FREMD):
            assert verboten not in x["roh"], (verboten, x["roh"])


def _beispiel(name: str) -> str:
    """Ein erfundener Wert für einen Platzhalter der Route, so wie Kennungen aussehen."""
    return {"sha256": "ab12" * 16, "nr": "4711", "finom_id": ZAHLUNG, "schluessel": "beispiel-regel"}.get(name, "beispielwert")


async def test_286_ac3_spurpfad_und_spurtext_fuer_jede_route(spur_seite):
    seite = await spur_seite(anmelden=False)
    faelle = []
    for route in seite.app.router.routes():
        info = route.resource.get_info()
        muster = info.get("formatter") or info.get("path")
        eingabe = re.sub(r"\{(\w+)[^}]*\}", lambda t: _beispiel(t.group(1)), muster)
        faelle.append([eingabe + f"?q={SUCHBEGRIFF}&an={ADRESSE_FREMD}#teil", re.sub(r"\{[^}]*\}", "{x}", muster)])
    assert len(faelle) > 40 and any("{x}" in e for _, e in faelle)
    ergebnis = await seite.evaluate("""async faelle => {
      const m = await import('/app/spur.js');
      return faelle.map(([e]) => [m.spurPfad(e), m.spurText('Zeitgrenze ' + e)]);
    }""", faelle)
    for (eingabe, erwartet), (pfad, text) in zip(faelle, ergebnis):
        assert pfad == erwartet, eingabe
        assert text == "Zeitgrenze " + erwartet, eingabe


async def test_286_ac3_spurtext_regeln(spur_seite):
    seite = await spur_seite(anmelden=False)
    texte = await seite.evaluate("""async () => {
      const m = await import('/app/spur.js');
      return [m.spurText('Fehler bei anna@beispiel.example in Zeile 12345'), m.spurText('Kennung ' + 'c0ffee'.repeat(4) + ' fehlt'),
              m.spurText('Abruf /x?q=geheim&b=1 scheiterte'), m.spurText('x'.repeat(500)).length, m.spurText(undefined),
              m.spurText('Fassung 3f2a9c1e-5b7d-4e2a-9c1e-5b7d4e2a9c1e weg'), m.spurPfad('Begriff'), m.spurPfad('/api/aufgaben?q=a'),
              m.spurText('Rechnung_Beispiel_GmbH.pdf fehlt'), m.spurText('Laden von /belege/Beispiel.pdf scheiterte'),
              m.spurText('beispiel-lieferant.xml, scan.JPG und archiv.zip?x=1 weg'),
              m.spurText('Fehler in app.js, spur.js, sw.js und viewport.js'), m.spurText('Ende. Neuer Satz'),
              m.spurText('Siehe Beispiel_Rechnung.pdf.'), m.spurText('Rechnung_ä.pdf und ä.pdf fehlen'),
              m.spurText('Müller_Rechnung.pdf fehlt'), m.spurText('Rechnung(1).pdf, Anlage.xml; Ende'),
              m.spurText('Fehler in app.js:12'), m.spurText('Mu\\u0308ller_Rechnung.pdf fehlt'), m.spurText('a\\u0308.pdf'),
              m.spurText('Beleg_\\u{1F600}.pdf fehlt'), m.spurText('Beleg \\u{1F600}.pdf fehlt'),
              m.spurText('Anhang:Beispiel_Lieferung.pdf, sonst nichts')];
    }""")
    assert texte == ["Fehler bei {adresse} in Zeile {n}", "Kennung {x} fehlt", "Abruf /x scheiterte", 200, "undefined",
                     "Fassung {x} weg", "{x}", "/api/aufgaben",
                     "{datei} fehlt", "Laden von {datei} scheiterte", "{datei}, {datei} und {datei} weg",
                     "Fehler in app.js, spur.js, sw.js und viewport.js", "Ende. Neuer Satz",
                     "Siehe {datei}.", "{datei} und {datei} fehlen", "{datei} fehlt", "{datei}, {datei}; Ende",
                     "Fehler in app.js:12", "{datei} fehlt", "{datei}", "{datei} fehlt", "Beleg {datei} fehlt",
                     "Anhang:{datei}, sonst nichts"]


async def test_286_eigene_skripte_der_app_bleiben_in_meldungen_stehen(spur_seite):
    # Jedes Skript unter web/ ist eine eigene Datei der App: ein neues muss in EIGENE (spur.js), sonst wird fehler {datei}:<Zeile>
    skripte = sorted(p.name for p in dienst.WEB.glob("*.js"))
    assert {"app.js", "spur.js", "sw.js", "viewport.js"} <= set(skripte)
    seite = await spur_seite(anmelden=False)
    texte = await seite.evaluate("""async namen => {
      const m = await import('/app/spur.js');
      return namen.map(n => m.spurText('Fehler in ' + n + ':12'));
    }""", skripte)
    assert texte == [f"Fehler in {n}:12" for n in skripte]


async def test_286_spurtext_kuerzt_nie_mitten_durch_ein_zeichenpaar(spur_seite):
    seite = await spur_seite(anmelden=False)
    texte = await seite.evaluate(r"""async () => {
      const m = await import('/app/spur.js'), lose = /[\uD800-\uDBFF](?![\uDC00-\uDFFF])|(^|[^\uD800-\uDBFF])[\uDC00-\uDFFF]/;
      const proben = ['z'.repeat(199) + '\u{1F600}x', 'z'.repeat(198) + '\u{1F600}x', 'a\uD800b', 'a\uDC00b', '\u{1F600}'];
      return proben.map(p => { const t = m.spurText(p); return [t.length, lose.test(t), t.endsWith('\u{1F600}')]; });
    }""")
    assert texte == [[199, False, False], [200, False, True], [2, False, False], [2, False, False], [2, False, True]]


# ---- AC-5: die Spur stört nie ------------------------------------------------------------------------------------

GESPERRT = """(() => {
  const nein = () => { throw new DOMException('gesperrt', 'SecurityError'); };
  Object.defineProperty(window, 'localStorage', { get: nein, configurable: true });
  for (const n of ['getItem', 'setItem', 'removeItem', 'key', 'clear']) Storage.prototype[n] = nein;
})();"""


async def test_286_ac5_gesperrter_speicher_app_laeuft_zeilen_aus_dem_speicher_des_laufs(spur_seite, buha):
    seite = await spur_seite(init=GESPERRT)
    await aufgaben_da(seite)
    z = await warten_auf(buha, lambda z: "start" in arten(z))
    assert "start" in arten(z) and seite.fehler == []


async def test_286_ac5_gescheitertes_senden_kommt_spaeter_mit_400_haelt_nicht_auf(spur_seite, buha):
    antworten, gesehen = ["netz", 401, 500], []

    async def vorher(seite):
        async def geraetelog(route):
            gesehen.append(art := antworten.pop(0) if antworten else "weiter")
            if art == "netz":
                await route.abort()
            elif art == "weiter":
                await route.continue_()
            else:
                await route.fulfill(status=art, content_type="application/json", body='{"fehler": "x"}')

        await seite.route("**/api/geraetelog", geraetelog)

    seite = await spur_seite(vorher=vorher)
    await aufgaben_da(seite)
    for _ in range(50):  # die App sendet nach dem ersten gelungenen Abruf von selbst: Netzfehler
        if gesehen:
            break
        await seite.wait_for_timeout(100)
    assert gesehen == ["netz"]
    await seite.evaluate(SENDEN)  # 401, dann 500
    assert gesehen == ["netz", 401, 500] and zeilen(buha) == []
    await seite.evaluate(SENDEN)  # jetzt geht es durch: alles von vorher kommt mit
    assert {"start", "anfrage"} <= set(arten(zeilen(buha)))
    await aufgaben_da(seite)
    # Ein mit 400 abgewiesenes Paket gilt als gesendet und hält spätere nicht auf
    antworten.append(400)
    await seite.evaluate("dispatchEvent(new Event('online'))")
    await seite.evaluate(SENDEN)
    await seite.evaluate("dispatchEvent(new Event('offline'))")
    await seite.evaluate(SENDEN)
    assert "offline" in arten(zeilen(buha)) and "online" not in arten(zeilen(buha))
    assert seite.fehler == []


async def test_286_ac5_dienst_antwortet_500_app_zeigt_aufgaben(spur_seite):
    beantwortet = []

    async def vorher(seite):
        async def kaputt(route):
            await route.fulfill(status=500, body="kaputt")
            beantwortet.append(500)

        await seite.route("**/api/geraetelog", kaputt)

    seite = await spur_seite(vorher=vorher)
    await aufgaben_da(seite)
    for _ in range(50):
        if beantwortet:
            break
        await seite.wait_for_timeout(100)
    assert beantwortet == [500]
    await aufgaben_da(seite)
    assert seite.fehler == []


# ---- AC-6: höchstens 3000 Zeilen, 7 Tage, Nummern steigen ---------------------------------------------------------

async def test_286_ac6_gekuerzt_rein(spur_seite):
    seite = await spur_seite(anmelden=False)
    ergebnis = await seite.evaluate("""async () => {
      const { gekuerzt } = await import('/app/spur.js'), jetzt = 2e12, tag = 864e5;
      const alt = Array.from({ length: 100 }, (_, i) => ({ s: i + 1, t: jetzt - 8 * tag, k: 'stau', d: {} }));
      const neu = Array.from({ length: 3200 }, (_, i) => ({ s: i + 101, t: jetzt - tag, k: 'stau', d: {} }));
      const r = gekuerzt([...alt, ...neu], jetzt), r2 = gekuerzt([...alt, ...neu.slice(0, 10)], jetzt);
      return [r.length, r[0].s, r.at(-1).s, r2.map(z => z.s)];
    }""")
    assert ergebnis == [3000, 301, 3300, list(range(101, 111))]


async def test_286_ac6_geraetespeicher_wird_gekuerzt_nummern_ueber_der_gesendeten(spur_seite, buha):
    vorrat = """(() => {
      if (sessionStorage.getItem('vorrat')) return;
      sessionStorage.setItem('vorrat', '1');
      const jetzt = Date.now(), tag = 864e5;
      const z = Array.from({ length: 3300 }, (_, i) => ({ s: i + 1, t: jetzt - (i < 100 ? 8 * tag : tag), k: 'stau', d: {} }));
      localStorage.setItem('buha.spur', JSON.stringify(z));
      localStorage.setItem('buha.spur.gesendet', '5000');
    })();"""
    seite = await spur_seite(init=vorrat)
    await aufgaben_da(seite)
    await seite.wait_for_function("() => JSON.parse(localStorage.getItem('buha.spur')).some(z => z.s > 5000)")
    gespeichert = await seite.evaluate("JSON.parse(localStorage.getItem('buha.spur'))")
    assert len(gespeichert) <= 3000
    assert min(x["t"] for x in gespeichert) >= time.time() * 1000 - 7 * 864e5
    nummern = [x["s"] for x in gespeichert]
    assert 3300 in nummern and 300 not in nummern
    assert all(s > 5000 for s in nummern if s > 3300) and nummern == sorted(nummern)
    z = await warten_auf(buha, lambda z: "start" in arten(z))
    assert z and all(x["nr"] > 5000 for x in z), [x["nr"] for x in z]  # Gesendetes geht nicht noch einmal hinauf
