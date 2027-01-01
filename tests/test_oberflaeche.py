"""Die Web-App BuHa im echten Browser (Playwright, Chromium und WebKit). Alle Daten sind erfunden."""
import asyncio
import contextlib
import hashlib
import json
import re
import shutil

import pytest

pytest.importorskip("playwright")
from playwright.async_api import TimeoutError as PlaywrightTimeoutError  # noqa: E402
from playwright.async_api import expect  # noqa: E402

from belege import dienst, texte_de, versionswort  # noqa: E402

HANDY, DESKTOP = (390, 844), (1280, 900)
_STAND_ZU_BEGINN = dienst.STAND_DER_APP


def stand_von(wort):
    """Gültiger Hex-Stand einer vorgespielten neuen Fassung (#236); das Versionswort weicht von dem der echten
    Fassung ab, sonst ließe sich „neues Wort“ nicht von „altem Wort“ unterscheiden."""
    for salz in range(1000):
        stand = hashlib.sha256(f"{wort}{salz}".encode()).hexdigest()[:16]
        if versionswort.name(stand) != versionswort.name(_STAND_ZU_BEGINN):
            return stand
    raise AssertionError("kein abweichender Stand gefunden")

GRUND = {"hell": "rgb(242, 244, 240)", "dunkel": "rgb(17, 22, 20)"}  # #165: wie Paula
TINTE = {"hell": "rgb(26, 37, 33)", "dunkel": "rgb(233, 238, 235)"}
KEIN_NETZ = "Kein Netz. BuHa versucht es von selbst wieder."  # #281: Ladezeile ohne Antwort des Dienstes
GESTOERT = "BuHa ist gerade gestört, an deinem Netz liegt es nicht. BuHa versucht es von selbst wieder."


async def dienst_starten(aiohttp_server, aiohttp_unused_port, buha):
    """Dienst mit eigenen Einstellungen (#11) auf freiem Port; gibt Server und Adresse (gleich BUHA_BASIS) zurück."""
    port = aiohttp_unused_port()
    server = await aiohttp_server(dienst.app_bauen(buha.einstellungen(port)), port=port)
    return server, f"http://{server.host}:{server.port}"


def umleiten_nur_ohne_helfer(kontext, seite):
    """#411: Bei erlaubtem Helfer gehen Abrufe in WebKit an `route` vorbei (#360), der Test wackelt dann nur dort und
    nur unter Last. Darum scheitert `route` hier sofort, in jedem Browser und bei jedem Lauf."""
    def gesperrt(*_, **__):
        raise AssertionError("route bei erlaubtem Helfer geht in WebKit an der Umleitung vorbei (#360, #411): "
                             "helfer=False setzen")
    seite.route = kontext.route = gesperrt


@pytest.fixture
async def buehne(aiohttp_server, aiohttp_unused_port, browser, buha):
    """Dienst auf freiem Port; `oeffnen` öffnet die Startseite in einer Größe und einem Farbschema, vorher meldet sich
    der Browser-Kontext über den echten Weg an (#11; `anmelden=False` lässt das weg). `helfer=False` sperrt den Service
    Worker: wer Anfragen per `route` umleitet, braucht das, denn betreut der Helfer die Seite, gehen ihre Abrufe in WebKit
    an `route` vorbei (#360; Playwright rät dann zu `service_workers="block"`)."""
    server, adresse = await dienst_starten(aiohttp_server, aiohttp_unused_port, buha)

    async def oeffnen(groesse=HANDY, schema="hell", vorher=None, anmelden=True, helfer=True):
        kontext = await browser.new_context(viewport={"width": groesse[0], "height": groesse[1]}, locale="de-DE",
                                            color_scheme="dark" if schema == "dunkel" else "light",
                                            service_workers="allow" if helfer else "block")
        if anmelden:
            await buha.anmelden_im_browser(kontext, adresse)
        seite = await kontext.new_page()
        seite.anfragen = []
        seite.on("request", lambda a: seite.anfragen.append(a.url))
        if helfer:
            umleiten_nur_ohne_helfer(kontext, seite)
        if vorher:
            await vorher(seite)
        antwort = await seite.goto(adresse + "/")
        seite.antwort = antwort
        return seite

    oeffnen.adresse = adresse
    return oeffnen


async def test_ac2_startseite_zeigt_kopfzeile_und_leeren_zustand(buehne):
    seite = await buehne()
    await expect(seite).to_have_title("BuHa")
    await expect(seite.locator(".top .mark")).to_be_visible()
    await expect(seite.locator("h1")).to_have_text("Aufgaben")
    await expect(seite.locator("#leer .ring svg")).to_be_visible()
    await expect(seite.locator("#leer strong")).to_have_text("Alles erledigt")
    await expect(seite.locator("#leer span")).to_have_text("Im Moment wartet nichts auf dich.")
    await expect(seite.locator("#fehler")).to_be_hidden()


async def test_ac4_leerer_zustand_folgt_aus_der_antwort_des_dienstes(buehne):
    # Der Dienst liefert hier einen gefüllten Stapel: dann darf der leere Zustand nicht erscheinen.
    async def gefuellt(seite):
        await seite.route("**/api/aufgaben", lambda r: r.fulfill(
            status=200, content_type="application/json", body=json.dumps({"stapel": [{"art": "beispiel"}]})))

    seite = await buehne(vorher=gefuellt, helfer=False)
    await expect(seite.locator("h1")).to_have_text("Aufgaben")
    await seite.wait_for_load_state("networkidle")
    await expect(seite.locator("#leer")).to_be_hidden()
    await expect(seite.locator("#fehler")).to_be_hidden()


async def test_ac4_scheitert_der_abruf_kommt_fehlerzeile_und_nochmal_laedt_neu(buehne):
    async def sperren(seite):
        await seite.route("**/api/aufgaben", lambda r: r.abort())

    seite = await buehne(vorher=sperren, helfer=False)
    await expect(seite.locator("#fehler span")).to_have_text(KEIN_NETZ)
    knopf = seite.get_by_role("button", name="Erneut versuchen")
    await expect(knopf).to_be_visible()
    assert (await knopf.bounding_box())["height"] >= 44
    await expect(seite.locator("#leer")).to_be_hidden()
    await seite.unroute("**/api/aufgaben")  # der Dienst ist wieder erreichbar
    await knopf.click()
    await expect(seite.locator("#leer strong")).to_have_text("Alles erledigt")
    await expect(seite.locator("#fehler")).to_be_hidden()


@pytest.mark.parametrize("schema", ["hell", "dunkel"])
async def test_ac5_seitengrund_und_schrift_folgen_dem_geraet(buehne, schema):
    seite = await buehne(schema=schema)
    await expect(seite.locator("#leer")).to_be_visible()
    farben = await seite.evaluate(
        "[getComputedStyle(document.body).backgroundColor, getComputedStyle(document.querySelector('h1')).color]")
    assert farben == [GRUND[schema], TINTE[schema]]


async def test_ac6_keine_anfrage_an_andere_adressen(buehne):
    seite = await buehne()
    await expect(seite.locator("#leer strong")).to_be_visible()
    await seite.wait_for_load_state("networkidle")
    fremd = [a for a in seite.anfragen if not a.startswith(buehne.adresse + "/")]
    assert fremd == []
    assert any(a.endswith(".woff2") for a in seite.anfragen)  # die Schriften kommen vom Dienst
    assert "default-src 'self'" in seite.antwort.headers["content-security-policy"]


@pytest.mark.parametrize("groesse", [HANDY, DESKTOP])
async def test_ac8_kein_seitliches_rollen_und_mittiger_inhalt(buehne, groesse):
    seite = await buehne(groesse)
    await expect(seite.locator("#leer strong")).to_be_visible()
    assert await seite.evaluate("document.scrollingElement.scrollWidth <= innerWidth")
    kasten = await seite.locator(".page").bounding_box()
    assert kasten["width"] <= 720
    if groesse == DESKTOP:
        assert abs(kasten["x"] - (groesse[0] - kasten["x"] - kasten["width"])) <= 1


# ==== #11 AC-15: Die App mit der Sperre im Dienst ==================================================================

STATUS_AUFGABEN = "fetch('/api/aufgaben', { cache: 'no-store' }).then(r => r.status)"


async def test_11_ac15_ohne_anmeldung_keine_daten(buehne):
    # #32, AC-15: ohne Sitzung zeigt die App die Anmeldeseite (Schritt 1) statt „Keine Verbindung.“
    seite = await buehne(anmelden=False)
    await expect(seite.locator("h1")).to_have_text("Anmelden")
    await expect(seite.get_by_label("E-Mail-Adresse", exact=True)).to_be_visible()
    await expect(seite.get_by_role("button", name="Code per Mail schicken", exact=True)).to_be_visible()
    await expect(seite.locator("#fehler")).to_be_hidden()
    await expect(seite.locator("#leer")).to_be_hidden()
    assert await seite.evaluate(STATUS_AUFGABEN) == 401
    assert [c for c in await seite.context.cookies() if c["name"] in ("buha", "__Host-buha")] == []


async def test_11_ac15_nach_anmeldung_alles_erledigt(buehne):
    seite = await buehne()
    await expect(seite.locator("#leer strong")).to_have_text("Alles erledigt")
    await expect(seite.locator("#fehler")).to_be_hidden()
    assert await seite.evaluate(STATUS_AUFGABEN) == 200
    cookies = [c for c in await seite.context.cookies() if c["name"] == "buha"]
    assert len(cookies) == 1 and cookies[0]["httpOnly"] and cookies[0]["sameSite"] == "Lax", cookies
    assert await seite.evaluate("document.cookie") == ""  # HttpOnly: das Skript der Seite sieht das Token nicht


# ==== #27: Start ohne Netz und Hinweis „Neue Version verfügbar“ ===========================
# Der Dienst liefert unter derselben Adresse einen neuen Helfer aus, die Seite fragt nach (registration.update), und der
# Test sieht nach, was der Browser tut. Den Stand eines Helfers verrät die Nachricht {typ: 'kennung'}.

async def helfer_bereit(seite):
    """Der Service Worker hat die App bevorratet und betreut die Seite."""
    # evaluate statt wait_for_function: Die CSP der Seite verbietet das Auswerten von Zeichenketten.
    await seite.evaluate("new Promise((fertig, fehler) => { const ende = Date.now() + 15000; const pruefen = () => "
                         "navigator.serviceWorker?.controller ? fertig() : Date.now() > ende ? fehler(new Error('kein Helfer')) "
                         ": setTimeout(pruefen, 50); pruefen(); })")


FRAGE_HELFER = """async wer => { const r = await navigator.serviceWorker.getRegistration();
  const w = wer === 'wartet' ? r && r.waiting : navigator.serviceWorker.controller;
  if (!w) return null;
  return await new Promise(fertig => { const k = new MessageChannel(); k.port1.onmessage = m => fertig(m.data);
    setTimeout(() => fertig('keine Antwort'), 3000); w.postMessage({ typ: 'kennung' }, [k.port2]); }); }"""
NACHSEHEN = "navigator.serviceWorker.getRegistration().then(r => r.update()).catch(() => {})"
GELADEN = "fetch('/app/app.css').then(r => r.text()).then(t => t.includes('/* Probe #27 */'))"
VORRAETE = "caches.keys().then(k => k.filter(n => n.startsWith('buha-')))"
ZURUECK = "document.dispatchEvent(new Event('visibilitychange'))"  # die App kehrt in den Vordergrund zurück
FLAECHE = {"hell": "rgb(255, 255, 255)", "dunkel": "rgb(29, 37, 35)"}
SPALTE = {"hell": "rgb(232, 235, 229)", "dunkel": "rgb(23, 29, 27)"}
AKZENT = {"hell": "rgb(31, 111, 91)", "dunkel": "rgb(98, 199, 171)"}
AUF_AKZENT = {"hell": "rgb(255, 255, 255)", "dunkel": "rgb(15, 21, 19)"}


async def warte_bis_wartet(seite, sekunden=15):
    for _ in range(sekunden * 10):
        if await seite.evaluate(FRAGE_HELFER, "wartet"):
            return
        await asyncio.sleep(0.1)
    raise AssertionError("keine neue Fassung wartet")


@pytest.fixture
async def versionen(request, aiohttp_server, aiohttp_unused_port, browser, tmp_path, monkeypatch, buha):
    """Dienst, eine Seite der App (Helfer bereit) und `ausliefern`, das eine neue Fassung bereitstellt: Kopie des
    Web-Ordners mit Probe-Zeile in app.css (ohne `fehlt`), neuer Stand der App; `notizen` ergänzt den Textkatalog der
    neuen Fassung um erfundene Änderungsnotizen (#238). `seite.ladungen` zählt jedes Laden.
    Mit dem Parameter `{"uhr": True}` läuft die Seite mit der Playwright-Uhr (vor dem Laden installiert)."""
    quelle = dienst.WEB
    server, adresse = await dienst_starten(aiohttp_server, aiohttp_unused_port, buha)
    kontext = await browser.new_context(viewport={"width": HANDY[0], "height": HANDY[1]}, locale="de-DE",
                                        user_agent=getattr(request, "param", {}).get("ua"))  # #285
    await buha.anmelden_im_browser(kontext, adresse)  # #11: über den echten Weg, die Sperre bleibt an
    seite = await kontext.new_page()
    seite.ladungen = []
    seite.on("load", lambda s: seite.ladungen.append(s.url))
    if getattr(request, "param", {}).get("uhr"):
        await seite.clock.install()  # die Zeit läuft weiter, lässt sich aber vorstellen
    await seite.goto(adresse + "/")
    await expect(seite.locator("#leer strong")).to_have_text("Alles erledigt")
    await helfer_bereit(seite)

    def ausliefern(wort, fehlt=None, notizen=None):
        kopie = tmp_path / wort
        shutil.copytree(quelle, kopie)
        with open(kopie / "app.css", "a", encoding="utf-8") as f:
            f.write("\n/* Probe #27 */\n")
        if fehlt:
            (kopie / fehlt).unlink()  # der Dienst antwortet für diese Datei mit 404
        monkeypatch.setattr(dienst, "WEB", kopie)
        monkeypatch.setattr(dienst, "STAND_DER_APP", stand_von(wort))
        if notizen:
            monkeypatch.setattr(texte_de, "TEXTE", {**texte_de.TEXTE, **notizen})

    yield seite, ausliefern
    await kontext.close()


async def test_27_ac5_ohne_netz_startet_das_geruest(buehne):
    seite = await buehne()
    await expect(seite.locator("#leer strong")).to_have_text("Alles erledigt")
    await helfer_bereit(seite)
    await seite.context.set_offline(True)
    await seite.reload()
    await expect(seite.locator("h1")).to_have_text("Aufgaben")
    await expect(seite.locator("#fehler span")).to_have_text(KEIN_NETZ)
    knopf = seite.get_by_role("button", name="Erneut versuchen")
    await expect(knopf).to_be_visible()
    await expect(seite.locator("#anmeldung")).to_be_hidden()  # #281 AC-1: weder leere Seite noch Anmeldung
    assert await seite.evaluate("document.fonts.ready.then(f => [...f].some(s => s.family.includes('Bricolage') "
                                "&& s.status === 'loaded'))")
    assert await seite.evaluate("getComputedStyle(document.querySelector('h1')).fontFamily.replaceAll('\"', '').startsWith('Bricolage')")
    farben = await seite.evaluate(
        "[getComputedStyle(document.body).backgroundColor, getComputedStyle(document.querySelector('h1')).color]")
    assert farben == [GRUND["hell"], TINTE["hell"]]
    await seite.context.set_offline(False)  # #240: das Netz ist zurück, die Liste kommt ohne Tippen
    await expect(seite.locator("#leer")).to_be_visible()
    await expect(seite.locator("#leer strong")).to_have_text("Alles erledigt")
    await expect(seite.locator("#fehler")).to_be_hidden()


async def test_27_ac6_aufgaben_kommen_nie_aus_dem_vorrat(buehne):
    seite = await buehne()
    await expect(seite.locator("#leer strong")).to_have_text("Alles erledigt")
    await helfer_bereit(seite)
    await seite.reload()  # jetzt bedient der Helfer jeden Abruf der Seite
    await expect(seite.locator("#leer strong")).to_have_text("Alles erledigt")
    await seite.wait_for_load_state("networkidle")
    pfade = await seite.evaluate("""async () => { const pfade = [];
      for (const name of await caches.keys()) for (const a of await (await caches.open(name)).keys()) pfade.push(new URL(a.url).pathname);
      return pfade; }""")
    assert "/" in pfade and "/app/app.js" in pfade and "/api/texte/de" in pfade  # der Vorrat ist da
    assert not [p for p in pfade if p.startswith("/api/aufgaben") or p.startswith("/api/gesundheit")], pfade


async def test_27_ac7_erster_besuch_ohne_karte_und_ohne_neuladen(versionen):
    seite, _ = versionen
    await seite.wait_for_timeout(1500)
    assert len(seite.ladungen) == 1
    assert await seite.evaluate(FRAGE_HELFER, "wartet") is None
    await expect(seite.locator("#neu")).to_be_hidden()


async def test_27_ac8_neue_fassung_wird_angekuendigt_alte_laeuft_weiter(versionen):
    seite, ausliefern = versionen
    alt = await seite.evaluate(FRAGE_HELFER, "laeuft")
    karte = seite.locator("#neu")
    await expect(karte).to_be_hidden()
    ausliefern("eins")
    await seite.evaluate(NACHSEHEN)
    await expect(karte).to_be_visible(timeout=15000)
    await expect(seite.locator("#neuTitel")).to_have_text("Neue Version verfügbar")
    await expect(seite.locator("#neuSatz")).to_have_text(  # #236: mit dem Wort der neuen Fassung
        f"{versionswort.name(stand_von('eins'))} · BuHa lädt dabei einmal neu.")
    await expect(karte.locator("button")).to_have_text(["Später", "Aktualisieren"])
    assert await seite.evaluate(FRAGE_HELFER, "wartet") == stand_von("eins")
    assert await seite.evaluate(FRAGE_HELFER, "laeuft") == alt != stand_von("eins")
    assert not await seite.evaluate(GELADEN)
    assert len(seite.ladungen) == 1


async def test_27_ac9_aktualisieren_laedt_genau_einmal_neu(versionen):
    seite, ausliefern = versionen
    ausliefern("eins")
    await seite.evaluate(NACHSEHEN)
    await expect(seite.locator("#neu")).to_be_visible(timeout=15000)
    async with seite.expect_navigation():
        await seite.locator("#neuLaden").click()
    await expect(seite.locator("#leer strong")).to_have_text("Alles erledigt")
    await helfer_bereit(seite)
    await seite.wait_for_timeout(4500)  # auch die Rückfallzeit von 4 Sekunden lädt nicht noch einmal
    assert len(seite.ladungen) == 2
    assert await seite.evaluate(FRAGE_HELFER, "laeuft") == stand_von("eins")
    assert await seite.evaluate(GELADEN)
    await expect(seite.locator("#neu")).to_be_hidden()
    assert await seite.evaluate(VORRAETE) == ["buha-" + stand_von("eins")]


async def test_27_ac10_spaeter_blendet_aus_bis_neu_laden_oder_zurueckkehren(versionen):
    seite, ausliefern = versionen
    alt = await seite.evaluate(FRAGE_HELFER, "laeuft")
    karte = seite.locator("#neu")
    ausliefern("eins")
    await seite.evaluate(NACHSEHEN)
    await expect(karte).to_be_visible(timeout=15000)
    await seite.locator("#neuSpaeter").click()
    await expect(karte).to_be_hidden()
    await seite.wait_for_timeout(500)
    await expect(karte).to_be_hidden()
    assert await seite.evaluate(FRAGE_HELFER, "laeuft") == alt and not await seite.evaluate(GELADEN)
    # Neu laden: die Karte ist wieder da, die alte Fassung läuft weiter.
    await seite.reload()
    await expect(karte).to_be_visible(timeout=15000)
    assert await seite.evaluate(FRAGE_HELFER, "laeuft") == alt and not await seite.evaluate(GELADEN)
    # Zurückkehren in die App: ebenso.
    await seite.locator("#neuSpaeter").click()
    await expect(karte).to_be_hidden()
    await seite.evaluate(ZURUECK)
    await expect(karte).to_be_visible()
    assert await seite.evaluate(FRAGE_HELFER, "laeuft") == alt


async def test_241_karte_nicht_ueber_ungespeicherten_eingaben(versionen):
    """#241 (PWA-04): Solange ein Eingabefeld ungespeicherten Text hält, erscheint die Karte nicht; danach kommt sie."""
    seite, ausliefern = versionen
    karte = seite.locator("#neu")
    await seite.evaluate("""() => { const f = document.createElement('input'); f.id = 'probefeld'; f.type = 'text';
      document.body.append(f); }""")
    await seite.locator("#probefeld").fill("angefangener Hinweis")
    ausliefern("eins")
    await seite.evaluate(NACHSEHEN)
    assert await seite.evaluate("new Promise(f => { const p = () => navigator.serviceWorker.getRegistration()"
                                ".then(r => r.waiting ? f(true) : setTimeout(p, 50)); p(); })")
    await seite.evaluate(ZURUECK)
    await seite.wait_for_timeout(500)
    await expect(karte).to_be_hidden()  # die neue Fassung ist bereit, die Karte bleibt aus
    await seite.locator("#probefeld").fill("")  # Text weg (gespeichert oder geleert)
    await expect(karte).to_be_visible(timeout=5000)
    await seite.locator("#probefeld").fill("wieder etwas")  # wieder angefangen: Karte geht weg
    await expect(karte).to_be_hidden()

async def test_27_ac11_unvollstaendige_fassung_wird_verworfen(versionen):
    seite, ausliefern = versionen
    alt = await seite.evaluate(FRAGE_HELFER, "laeuft")
    ausliefern("eins", fehlt="app.css")  # eine Datei der neuen Fassung kommt nicht an
    await seite.evaluate(NACHSEHEN)
    await seite.evaluate("new Promise(fertig => { const pruefen = () => navigator.serviceWorker.getRegistration()"
                         ".then(r => r.installing ? setTimeout(pruefen, 50) : fertig()); pruefen(); })")
    await asyncio.sleep(0.5)
    assert await seite.evaluate(FRAGE_HELFER, "wartet") is None
    await expect(seite.locator("#neu")).to_be_hidden()
    assert await seite.evaluate(FRAGE_HELFER, "laeuft") == alt
    assert await seite.evaluate(VORRAETE) == ["buha-" + alt]
    # Die laufende Fassung ist vollständig: Neu laden zeigt die App mit ihrer Gestaltung.
    await seite.reload()
    await expect(seite.locator("#leer strong")).to_have_text("Alles erledigt")
    assert await seite.evaluate("getComputedStyle(document.body).backgroundColor") == GRUND["hell"]
    # Ist die Datei beim nächsten Nachsehen ladbar, erscheint die Karte.
    ausliefern("zwei")
    await seite.evaluate(NACHSEHEN)
    await expect(seite.locator("#neu")).to_be_visible(timeout=15000)
    assert await seite.evaluate(FRAGE_HELFER, "wartet") == stand_von("zwei")


async def test_27_ac12_karte_unten_mittig_ueber_dem_inhalt(versionen):
    seite, ausliefern = versionen
    leer = await seite.locator("#leer").bounding_box()
    ausliefern("eins")
    await seite.evaluate(NACHSEHEN)
    karte = seite.locator("#neu")
    await expect(karte).to_be_visible(timeout=15000)
    for groesse in (HANDY, DESKTOP):
        await seite.set_viewport_size({"width": groesse[0], "height": groesse[1]})
        if groesse == HANDY:
            assert await seite.locator("#leer").bounding_box() == leer  # die Karte verschiebt den Inhalt nicht
        kasten = await karte.bounding_box()
        assert abs(kasten["x"] - (groesse[0] - kasten["x"] - kasten["width"])) <= 1  # mittig
        nav = await seite.locator("#nav").bounding_box()  # #165: über der Glas-Leiste (20 px Rand, 64 px Leiste, 12 px)
        assert abs(groesse[1] - (kasten["y"] + kasten["height"]) - 96) <= 1 and kasten["y"] + kasten["height"] <= nav["y"]
        assert kasten["width"] <= min(groesse[0] - 32, 26 * 16) + 0.5
        assert await karte.evaluate("k => getComputedStyle(k).position") == "fixed"
        for knopf in ("#neuSpaeter", "#neuLaden"):
            assert (await seite.locator(knopf).bounding_box())["height"] >= 44, knopf
        assert await seite.evaluate("document.scrollingElement.scrollWidth <= innerWidth"), groesse
    for schema in ("hell", "dunkel"):
        await seite.emulate_media(color_scheme="light" if schema == "hell" else "dark")
        stil = await seite.evaluate("""() => { const s = el => getComputedStyle(document.querySelector(el));
          return [s('#neu').backgroundColor, s('#neu').borderTopLeftRadius, s('#neuSpaeter').backgroundColor,
                  s('#neuSpaeter').color, s('#neuLaden').backgroundColor, s('#neuLaden').color,
                  s('#neuSpaeter').borderTopLeftRadius]; }""")
        assert stil == [FLAECHE[schema], "16px", SPALTE[schema], TINTE[schema], AKZENT[schema], AUF_AKZENT[schema],
                        "12px"], schema


# ---- #27 AC-8: Die App sieht selbst nach (Zurückkehren höchstens einmal je Minute, sonst alle 30 Minuten) ----------
# Kein registration.update() von außen: Nur das Nachsehen in app.js kann hier die neue Fassung finden.
MIT_UHR = pytest.mark.parametrize("versionen", [{"uhr": True}], indirect=True)
RUECKKEHR = ("dispatchEvent(new PageTransitionEvent('pageshow', { persisted: true })); "
             "document.dispatchEvent(new Event('visibilitychange'))")


@MIT_UHR
async def test_27_ac8_app_sieht_selbst_nach_beim_zurueckkehren(versionen):
    seite, ausliefern = versionen
    alt = await seite.evaluate(FRAGE_HELFER, "laeuft")
    karte = seite.locator("#neu")
    ausliefern("eins")
    # Weniger als eine Minute nach dem Anmelden: Zurückkehren sieht nicht nach.
    await seite.evaluate(RUECKKEHR)
    await seite.wait_for_timeout(2000)
    assert await seite.evaluate(FRAGE_HELFER, "wartet") is None
    await expect(karte).to_be_hidden()
    # Gut eine Minute später: Zurückkehren sieht nach, die Karte erscheint, die alte Fassung läuft weiter.
    await seite.clock.run_for(61_000)
    await seite.evaluate(RUECKKEHR)
    await expect(karte).to_be_visible(timeout=15000)
    assert await seite.evaluate(FRAGE_HELFER, "wartet") == stand_von("eins")
    assert await seite.evaluate(FRAGE_HELFER, "laeuft") == alt and not await seite.evaluate(GELADEN)
    assert len(seite.ladungen) == 1


@MIT_UHR
async def test_27_ac8_app_sieht_selbst_nach_alle_30_minuten(versionen):
    seite, ausliefern = versionen
    alt = await seite.evaluate(FRAGE_HELFER, "laeuft")
    karte = seite.locator("#neu")
    ausliefern("eins")
    await seite.clock.run_for(29 * 60_000)  # vor Ablauf der halben Stunde: noch kein Nachsehen
    await seite.wait_for_timeout(2000)
    assert await seite.evaluate(FRAGE_HELFER, "wartet") is None
    await expect(karte).to_be_hidden()
    await seite.clock.run_for(2 * 60_000)  # ohne Zurückkehren, nur durch das Intervall
    await expect(karte).to_be_visible(timeout=15000)
    assert await seite.evaluate(FRAGE_HELFER, "wartet") == stand_von("eins")
    assert await seite.evaluate(FRAGE_HELFER, "laeuft") == alt and not await seite.evaluate(GELADEN)


async def test_61_ac1_veraltet_wartender_aktiver_helfer_zeigt_keine_karte(versionen):
    seite, _ = versionen
    # WebKit nennt nach der ersten Installation kurz den schon aktiven Helfer als wartenden; hier dauerhaft nachgestellt.
    assert await seite.evaluate("""navigator.serviceWorker.ready.then(reg => {
      Object.defineProperty(ServiceWorkerRegistration.prototype, 'waiting',
        { configurable: true, get: () => navigator.serviceWorker.controller });
      return !!reg.waiting && reg.waiting === navigator.serviceWorker.controller; })""")
    await seite.evaluate(ZURUECK)
    await expect(seite.locator("#neu")).to_be_hidden()



# ==== #12: Belege ansehen (Entwurf A: Liste und Beleg nebeneinander) =============================================

BREIT = (1440, 900)


@pytest.fixture
async def belege_seite(aiohttp_server, aiohttp_unused_port, browser, buha, bestand):
    """`oeffnen(...)`: Dienst mit lokalem Archiv (ohne `konfig`: ohne Archiv), angemeldeter Kontext in Ortszeit UTC
    (die App zeigt trotzdem Europe/Berlin), Seite unter `pfad`. `seite.bestand` hält die erfundenen Belege."""
    kontexte = []

    async def oeffnen(belege=None, groesse=BREIT, konfig=True, vorher=None, pfad="/#belege", helfer=False):
        port = aiohttp_unused_port()
        b = bestand(belege)
        server = await aiohttp_server(dienst.app_bauen(buha.einstellungen(port), konfig=b.konfig if konfig else None),
                                      port=port)
        adresse = f"http://{server.host}:{server.port}"
        kontext = await browser.new_context(viewport={"width": groesse[0], "height": groesse[1]}, locale="de-DE",
                                            timezone_id="UTC", service_workers="allow" if helfer else "block")
        kontexte.append(kontext)
        await buha.anmelden_im_browser(kontext, adresse)
        seite = await kontext.new_page()
        seite.anfragen, seite.adresse, seite.bestand = [], adresse, b
        seite.on("request", lambda a: seite.anfragen.append(a.url))
        if helfer:
            umleiten_nur_ohne_helfer(kontext, seite)
        if vorher:
            await vorher(seite)
        await seite.goto(adresse + pfad)
        return seite

    yield oeffnen
    for k in kontexte:
        await k.close()


def zeile(seite, text):
    return seite.locator("#belegListe .zeile").filter(has_text=text)


async def angaben(seite):
    """Die Zeilen der rechten Spalte als [Bezeichnung, Wert]."""
    return await seite.evaluate("[...document.querySelectorAll('#beleg dl div')].map(d => "
                                "[d.querySelector('dt').textContent, d.querySelector('dd').textContent])")


KEIN_SEITLICHES_ROLLEN = "document.scrollingElement.scrollWidth <= innerWidth"


# ---- #12 AC-4 --------------------------------------------------------------------------------------------------

async def test_12_ac4_leiste_liste_nach_monat_und_neuester_beleg(belege_seite):
    seite = await belege_seite(pfad="/")
    await expect(seite.locator("#leer strong")).to_have_text("Alles erledigt")
    leiste = seite.locator("#nav")
    await expect(leiste.get_by_role("link")).to_have_text(["Aufgaben", "Belege", "Übergabe"])
    await expect(leiste.get_by_role("link", name="Aufgaben")).to_have_attribute("aria-current", "page")
    await leiste.get_by_role("link", name="Belege").click()
    await expect(seite).to_have_url(re.compile(r"/#belege$"))
    await expect(seite.locator("h1")).to_have_text("Belege")
    await expect(leiste.get_by_role("link", name="Belege")).to_have_attribute("aria-current", "page")
    await expect(leiste.get_by_role("link", name="Aufgaben")).not_to_have_attribute("aria-current", "page")
    abmelden = konto_knopf(seite)  # #266: „Abmelden“ steckt im Konto-Menü
    await expect(abmelden).to_be_visible()
    await expect(seite.locator("#belegListe .monat b")).to_have_text(["Dezember 2026", "November 2026"])
    await expect(seite.locator("#belegListe .monat span")).to_have_text(["2 Belege", "1 Beleg"])
    zeilen = seite.locator("#belegListe .zeile")
    await expect(zeilen).to_have_count(3)
    await expect(zeilen.locator(".txt b")).to_have_text(["Beispiel Mobilfunk AG", "Beispiel Hosting GmbH", "quittung-baumarkt.jpg"])
    await expect(zeilen.locator(".txt span")).to_have_text(["Ihre Rechnung Dezember 2026", "Rechnung R-4711 · Server-Hosting", "Bild"])
    await expect(zeilen.locator("time")).to_have_text(["10.12.", "02.12.", "28.11."])
    await expect(zeilen.nth(0).locator(".marke")).to_have_text("E-Rechnung")
    await expect(zeilen.locator(".marke")).to_have_count(1)
    await expect(seite.get_by_placeholder("Suchen: Absender, Betreff, Datei")).to_be_visible()
    # Rechts der neueste Beleg; Liste links, Beleg rechts, die Leiste unten (#165), „Konto“ oben rechts (#266).
    await expect(seite.locator("#beleg h2")).to_have_text("Beispiel Mobilfunk AG")
    await expect(seite.locator("#belegBetreff")).to_have_text("Ihre Rechnung Dezember 2026")
    await expect(seite.locator("#beleg .dkopf")).to_have_text("Beleg")
    await expect(seite.get_by_role("link", name="Original öffnen")).to_be_visible()
    await expect(seite.locator("#beleg .hinweis")).to_have_text("Öffnet die archivierte Datei unverändert in einem neuen Fenster.")
    await expect(seite.locator("#beleg .ueber")).to_have_text("Herkunft")
    assert (await angaben(seite))[0] == ["Eingegangen", "10.12.2026, 08:15 Uhr"]
    nav, liste, beleg = [await seite.locator(s).bounding_box() for s in ("#nav", "#belegListe", "#beleg")]
    knopf = await abmelden.bounding_box()
    assert nav["y"] > BREIT[1] / 2 and knopf["x"] > BREIT[0] / 2 and knopf["y"] < liste["y"]
    assert liste["x"] + liste["width"] <= beleg["x"]
    assert (await seite.get_by_role("link", name="Original öffnen").bounding_box())["height"] >= 44
    assert await seite.evaluate(KEIN_SEITLICHES_ROLLEN)
    # Neuladen zeigt wieder die Belege; nichts von fremden Adressen.
    await seite.reload()
    await expect(seite.locator("h1")).to_have_text("Belege")
    await expect(zeilen).to_have_count(3)
    await seite.wait_for_load_state("networkidle")
    assert [a for a in seite.anfragen if not a.startswith(seite.adresse + "/")] == []
    # Zurück zu den Aufgaben: Adresse ohne Zusatz.
    await leiste.get_by_role("link", name="Aufgaben").click()
    await expect(seite.locator("#leer strong")).to_have_text("Alles erledigt")
    await expect(seite).to_have_url(seite.adresse + "/")
    await expect(seite.locator("#belege")).to_be_hidden()


async def test_12_ac4_ohne_anmeldung_keine_leiste(belege_seite):
    seite = await belege_seite()
    await seite.context.clear_cookies()
    await seite.reload()
    await expect(seite.locator("h1")).to_have_text("Anmelden")
    await expect(seite.locator("#nav")).to_be_hidden()
    await expect(seite.locator("#belege")).to_be_hidden()


# ---- #12 AC-5 --------------------------------------------------------------------------------------------------

async def test_12_ac5_anderer_beleg_mit_allen_angaben(belege_seite):
    seite = await belege_seite()
    await zeile(seite, "Beispiel Hosting GmbH").click()
    await expect(seite.locator("#beleg h2")).to_have_text("Beispiel Hosting GmbH")
    await expect(seite.locator("#belegBetreff")).to_have_text("Rechnung R-4711 · Server-Hosting")
    assert await angaben(seite) == [
        ["Eingegangen", "02.12.2026, 09:41 Uhr"], ["Archiviert", "02.12.2026, 10:02 Uhr"], ["Quelle", "Gmail"],
        ["Von", "Beispiel Hosting GmbH <rechnung@hosting.beispiel>"], ["Betreff", "Rechnung R-4711 · Server-Hosting"],
        ["Datei", "hosting-dezember.pdf · 1 KB"], ["Art", "PDF"]]
    await zeile(seite, "quittung-baumarkt.jpg").click()
    await expect(seite.locator("#beleg h2")).to_have_text("quittung-baumarkt.jpg")
    assert await angaben(seite) == [
        ["Eingegangen", "–"], ["Archiviert", "28.11.2026, 16:20 Uhr"], ["Quelle", "Ordner"],
        ["Datei", "quittung-baumarkt.jpg · 51 KB"], ["Art", "Bild"]]
    await zeile(seite, "Beispiel Mobilfunk AG").focus()
    await seite.keyboard.press("Enter")  # die Zeilen sind Knöpfe
    await expect(seite.locator("#beleg h2")).to_have_text("Beispiel Mobilfunk AG")
    assert ["Art", "E-Rechnung (PDF)"] in await angaben(seite)


async def test_12_f003_anzeigename_mit_spitzen_klammern(belege_seite):
    seite = await belege_seite([{
        "dateiname": "nord.pdf", "daten": b"%PDF-1.4 erfunden", "format": "pdf", "mime": "application/pdf",
        "quelle": "gmail", "empfangen_am": "2026-12-03T08:00:00+00:00", "aufgenommen_am": "2026-12-03T08:05:00+00:00",
        "quell_info": {"von": '"Firma <Nord> GmbH" <rechnung@nord.beispiel>', "betreff": "Rechnung 7"}}])
    await expect(seite.locator("#belegListe .zeile .txt b")).to_have_text(["Firma <Nord> GmbH"])
    await expect(seite.locator("#beleg h2")).to_have_text("Firma <Nord> GmbH")



async def test_260_ac9_beleg_aus_dem_firmenpostfach_mit_mail_zeichen_und_herkunft(belege_seite):
    """#260: `quelle` „imap“ trägt das Mail-Zeichen wie Gmail, die Angaben nennen „Firmenpostfach“."""
    seite = await belege_seite([{
        "dateiname": "ERF-260.pdf", "daten": b"%PDF-1.4 erfunden 260", "format": "pdf", "mime": "application/pdf",
        "quelle": "imap", "empfangen_am": "2026-12-22T09:30:00+00:00", "aufgenommen_am": "2026-12-22T09:35:00+00:00",
        "quell_info": {"von": "Beispiel Druck GmbH <rechnung@druck.example>", "betreff": "Ihre Rechnung ERF-260"}}])
    await expect(seite.locator("#belegListe .zeile .sym svg rect")).to_have_count(1)  # das Mail-Zeichen (#symMail)
    await expect(seite.locator("#beleg h2")).to_have_text("Beispiel Druck GmbH")
    assert ["Quelle", "Firmenpostfach"] in await angaben(seite)

# ---- #12 F002: Wechsel der Ansicht, während eine Antwort noch aussteht ---------------------------------------------

async def test_12_f002_spaete_antwort_ueberschreibt_die_ansicht_nicht(belege_seite):
    seite = await belege_seite()
    await expect(seite.locator("#belegListe .zeile")).to_have_count(3)
    frei = asyncio.Event()

    async def halten(route):
        await frei.wait()
        await route.continue_()

    await seite.route("**/api/aufgaben", halten)
    leiste = seite.locator("#nav")
    async with seite.expect_request("**/api/aufgaben"):
        await leiste.get_by_role("link", name="Aufgaben").click()
    await leiste.get_by_role("link", name="Belege").click()
    await expect(seite.locator("#belegListe .zeile")).to_have_count(3)
    async with seite.expect_response("**/api/aufgaben"):
        frei.set()
    await seite.wait_for_timeout(300)
    await expect(seite.locator("h1")).to_have_text("Belege")
    await expect(seite.locator("#belege")).to_be_visible()
    await expect(seite.locator("#leer")).to_be_hidden()


# ---- #12 AC-6 --------------------------------------------------------------------------------------------------

async def test_12_ac6_original_oeffnen_neues_fenster_mit_identischen_bytes(belege_seite):
    seite = await belege_seite()
    b = seite.bestand.belege["quittung-baumarkt.jpg"]
    await zeile(seite, "quittung-baumarkt.jpg").click()
    verweis = seite.get_by_role("link", name="Original öffnen")
    pfad = f"/api/belege/{b['sha256']}/datei"
    await expect(verweis).to_have_attribute("href", pfad)
    await expect(verweis).to_have_attribute("target", "_blank")
    await expect(verweis).to_have_attribute("rel", "noopener")
    async with seite.context.expect_event("response", lambda a: a.url.endswith(pfad)) as antwort_info:
        async with seite.context.expect_page() as neu_info:
            await verweis.click()
    neu, antwort = await neu_info.value, await antwort_info.value
    assert neu.url == seite.adresse + pfad
    assert await antwort.body() == b["daten"]


# ---- #12 AC-7 --------------------------------------------------------------------------------------------------

async def test_12_ac7_suche_auf_dem_geraet(belege_seite):
    seite = await belege_seite()
    zeilen = seite.locator("#belegListe .zeile")
    await expect(zeilen).to_have_count(3)
    # Gerätemeldungen (#286) gehen zeitversetzt hinaus und sind kein Datenabruf (#362)
    api = lambda: [a for a in seite.anfragen if "/api/" in a and "/api/geraetelog" not in a]  # noqa: E731
    anfragen = len(api())
    suche = seite.get_by_placeholder("Suchen: Absender, Betreff, Datei")
    await suche.fill("HOSTING")
    await expect(zeilen.locator(".txt b")).to_have_text(["Beispiel Hosting GmbH"])
    await expect(seite.locator("#belegListe .monat b")).to_have_text(["Dezember 2026"])
    await expect(seite.locator("#belegListe .monat span")).to_have_text(["1 Beleg"])
    await expect(seite.locator("#beleg h2")).to_have_text("Beispiel Hosting GmbH")  # der erste Treffer
    await suche.fill("rechnung dezember")
    await expect(zeilen.locator(".txt b")).to_have_text(["Beispiel Mobilfunk AG", "Beispiel Hosting GmbH"])
    await expect(seite.locator("#belegListe .monat span")).to_have_text(["2 Belege"])
    await expect(seite.locator("#beleg h2")).to_have_text("Beispiel Hosting GmbH")  # bleibt gewählt
    await suche.fill("quittung")
    await expect(seite.locator("#belegListe .monat b")).to_have_text(["November 2026"])
    await suche.fill("gibtesnicht")
    await expect(zeilen).to_have_count(0)
    await expect(seite.get_by_text("Keine Belege gefunden.", exact=True)).to_be_visible()
    await expect(seite.locator("#belegListe .monat")).to_have_count(0)
    await suche.fill("")
    await expect(zeilen).to_have_count(3)
    await expect(seite.get_by_text("Keine Belege gefunden.", exact=True)).to_be_hidden()
    assert len(api()) == anfragen  # ohne neuen Abruf


# ---- #12 AC-3, AC-8 --------------------------------------------------------------------------------------------

async def test_12_ac8_leeres_archiv(belege_seite):
    seite = await belege_seite([])
    await expect(seite.get_by_text("Noch keine Belege", exact=True)).to_be_visible()
    await expect(seite.get_by_text("Sobald Belege archiviert sind, stehen sie hier.", exact=True)).to_be_visible()
    await expect(seite.locator("#beleg")).to_be_hidden()


async def test_12_ac8_netzfehler_und_erneut_versuchen(belege_seite):
    async def sperren(seite):
        await seite.route("**/api/belege", lambda r: r.abort())

    seite = await belege_seite(vorher=sperren)
    await expect(seite.locator("#fehler span")).to_have_text(KEIN_NETZ)
    knopf = seite.get_by_role("button", name="Erneut versuchen")
    await expect(knopf).to_be_visible()
    await expect(seite.locator("#leer")).to_be_hidden()
    await seite.unroute("**/api/belege")
    await knopf.click()
    await expect(seite.locator("#belegListe .zeile")).to_have_count(3)
    await expect(seite.locator("#fehler")).to_be_hidden()


async def test_12_ac3_archiv_nicht_erreichbar(belege_seite):
    seite = await belege_seite(konfig=False)
    await expect(seite.locator("#fehler span")).to_have_text("Das Archiv ist gerade nicht erreichbar.")
    await expect(seite.get_by_role("button", name="Erneut versuchen")).to_be_visible()
    await expect(seite.locator("h1")).to_have_text("Belege")
    # Die Aufgaben gehen weiter, mit dem gewohnten Satz.
    await seite.locator("#nav").get_by_role("link", name="Aufgaben").click()
    await expect(seite.locator("#leer strong")).to_have_text("Alles erledigt")
    await expect(seite.locator("#fehler")).to_be_hidden()


# ---- #12 AC-9 --------------------------------------------------------------------------------------------------

async def test_12_ac9_schmal_erst_liste_dann_beleg_und_zurueck(belege_seite):
    seite = await belege_seite(groesse=HANDY)
    liste, beleg = seite.locator("#belegListe"), seite.locator("#beleg")
    await expect(seite.locator("#belegListe .zeile")).to_have_count(3)
    await expect(beleg).to_be_hidden()
    await expect(seite.locator("#nav").get_by_role("link")).to_have_text(["Aufgaben", "Belege", "Übergabe"])
    assert await seite.evaluate(KEIN_SEITLICHES_ROLLEN)
    await zeile(seite, "Beispiel Hosting GmbH").click()
    await expect(liste).to_be_hidden()
    await expect(beleg.locator("h2")).to_have_text("Beispiel Hosting GmbH")
    zurueck = seite.get_by_role("button", name="Zurück zur Liste")
    await expect(zurueck).to_be_visible()
    assert (await zurueck.bounding_box())["y"] < (await beleg.locator("h2").bounding_box())["y"]
    assert await seite.evaluate(KEIN_SEITLICHES_ROLLEN)
    await zurueck.click()
    await expect(liste).to_be_visible()
    await expect(beleg).to_be_hidden()


# ---- #12 AC-10 -------------------------------------------------------------------------------------------------

async def test_12_ac10_nichts_auf_dem_geraet(belege_seite):
    seite = await belege_seite(helfer=True)
    await expect(seite.locator("#belegListe .zeile")).to_have_count(3)
    await helfer_bereit(seite)
    await seite.reload()  # jetzt läuft jeder Abruf über den Helfer
    await zeile(seite, "Beispiel Hosting GmbH").click()
    # Ein PDF lädt Chromium ohne Kopf herunter statt es anzuzeigen: gewartet wird auf die Antwort, nicht auf das Laden.
    async with seite.context.expect_event("response", lambda a: a.url.endswith("/datei")) as antwort_info:
        async with seite.context.expect_page():
            await seite.get_by_role("link", name="Original öffnen").click()
    assert (await antwort_info.value).status == 200
    await seite.wait_for_load_state("networkidle")
    inhalt = await seite.evaluate("""async () => {
      const teile = [], pfade = [];
      for (const name of await caches.keys()) for (const a of await (await caches.open(name)).keys()) {
        pfade.push(new URL(a.url).pathname); teile.push(await (await (await caches.open(name)).match(a)).text()); }
      for (const s of [localStorage, sessionStorage]) for (let i = 0; i < s.length; i++) teile.push(s.key(i), s.getItem(s.key(i)));
      const dbs = indexedDB.databases ? await indexedDB.databases() : [];
      return { teile, pfade, dbs: dbs.length }; }""")
    assert inhalt["dbs"] == 0
    assert "/api/texte/de" in inhalt["pfade"]  # der Vorrat ist da
    assert not [p for p in inhalt["pfade"] if p.startswith("/api/belege")], inhalt["pfade"]
    text = "\n".join(inhalt["teile"])
    for verboten in ["Beispiel Hosting", "Rechnung R-4711", "hosting-dezember.pdf",
                     seite.bestand.belege["hosting-dezember.pdf"]["sha256"]]:
        assert verboten not in text, verboten



# ==== #13: Offene Anhänge entscheiden (Entwurf A: Liste und Anhang nebeneinander) ===================================
# Merkliste, lokales Archiv und Gmail-Attrappe unter tmp_path (conftest.Merkliste); nie das echte Postfach.

@pytest.fixture
async def anhaenge_seite(aiohttp_server, aiohttp_unused_port, browser, buha, merkliste):
    """`oeffnen(...)` im Test: Dienst mit Merkliste und Attrappe, angemeldeter Kontext (Ortszeit UTC), Seite unter `pfad`.
    `seite.m` ist die Merkliste."""
    kontexte = []

    async def oeffnen(anhaenge=None, groesse=BREIT, schema="hell", vorher=None, pfad="/", helfer=False, zahlungen=None,
                      touch=False, ua=None):
        port = aiohttp_unused_port()
        m = merkliste(anhaenge)
        if zahlungen is not None:  # #84: erfundene Zahlungen in daten/bewegungen.sqlite, `[zuordnung] ab` gesetzt
            m.zahlungen(zahlungen)
        app = dienst.app_bauen(buha.einstellungen(port), konfig=m.konfig, postfach=m.postfach)
        server = await aiohttp_server(app, port=port)
        adresse = f"http://{server.host}:{server.port}"
        kontext = await browser.new_context(viewport={"width": groesse[0], "height": groesse[1]}, locale="de-DE",
                                            timezone_id="UTC", color_scheme="dark" if schema == "dunkel" else "light",
                                            service_workers="allow" if helfer else "block", has_touch=touch, is_mobile=touch,
                                            user_agent=ua)  # #317: ua für die Installierhilfe
        kontexte.append(kontext)
        await buha.anmelden_im_browser(kontext, adresse)
        seite = await kontext.new_page()
        seite.anfragen, seite.adresse, seite.m = [], adresse, m
        seite.on("request", lambda a: seite.anfragen.append(a.url))
        if helfer:
            umleiten_nur_ohne_helfer(kontext, seite)
        if vorher:
            await vorher(seite)
        await seite.goto(adresse + pfad)
        return seite

    yield oeffnen
    for k in kontexte:
        await k.close()


def anhang_zeilen(seite):
    return seite.locator("#anhangZeilen .zeile")


def anhang_zeile(seite, text):
    return anhang_zeilen(seite).filter(has_text=text)


def knopf(seite, name):
    return seite.locator("#anhang").get_by_role("button", name=name, exact=True)


async def anhang_angaben(seite):
    """Die Zeilen der rechten Spalte als [Bezeichnung, Wert]."""
    return await seite.evaluate("[...document.querySelectorAll('#anhang dl div')].map(d => "
                                "[d.querySelector('dt').textContent, d.querySelector('dd').textContent])")


ZAHL = "#navAufgaben .zahl"
EINLEITUNG = ("Hier steht alles, was deine Entscheidung braucht: Anhänge, die das Programm nicht sicher als Beleg "
              "erkannt hat, und Zahlungen ohne Beleg.")  # #202: steht über Liste und Detail
FOLGE_ARCHIVIEREN = "Kommt unveränderbar ins Archiv"  # #457: die Folge steht unter dem Knopf, kein Hinweissatz mehr
FOLGE_WEGLASSEN = "Kein Beleg, verschwindet aus der Liste"


# ---- #13 AC-8 --------------------------------------------------------------------------------------------------

async def test_13_ac8_aufgaben_mit_zahl_liste_und_oberstem_anhang(anhaenge_seite):
    seite = await anhaenge_seite()
    await expect(seite.locator("h1")).to_have_text("Aufgaben")
    await expect(seite.locator(ZAHL)).to_have_text("3")
    await expect(seite.get_by_text(EINLEITUNG, exact=True)).to_be_visible()
    await expect(seite.locator("#anhangListe .monat b")).to_have_text("Offene Anhänge")
    await expect(seite.locator("#anhangListe .monat span")).to_have_text("3 Anhänge")
    zeilen = anhang_zeilen(seite)
    await expect(zeilen).to_have_count(3)
    await expect(zeilen.locator(".txt b")).to_have_text(["Beispiel Werkstatt GmbH", "Beispiel Bahn", "Beispiel Software Ltd."])
    await expect(zeilen.locator(".txt span")).to_have_text(["Ihr Auftrag 2026-118", "Ihre Reiseunterlagen",
                                                            "Vertrag und Konditionen 2027"])
    await expect(zeilen.locator("time")).to_have_text(["18.12.", "15.12.", "09.12."])
    await expect(zeilen.locator(".grund")).to_have_text(["Scan ohne lesbaren Text", "Fahrschein ohne Kaufbeleg", "Abschluss"])
    await expect(zeilen.nth(0)).to_have_class(re.compile(r"\bgewaehlt\b"))
    await expect(seite.locator("#leer")).to_be_hidden()
    await expect(seite.locator("#belege")).to_be_hidden()
    # Rechts der oberste Anhang.
    detail = seite.locator("#anhang")
    await expect(detail.locator(".dkopf")).to_have_text("Offener Anhang")
    await expect(detail.locator("h2")).to_have_text("Beispiel Werkstatt GmbH")
    await expect(detail.locator(".dsub")).to_have_text("Ihr Auftrag 2026-118")
    ansehen = detail.get_by_role("link", name="Anhang ansehen")
    await expect(ansehen).to_have_attribute("href", f"/api/aufgaben/{seite.m.sha('scan-auftrag-118.pdf')}/datei")
    await expect(ansehen).to_have_attribute("target", "_blank")
    await expect(ansehen).to_have_attribute("rel", "noopener")
    await expect(detail.get_by_text(FOLGE_ARCHIVIEREN, exact=True)).to_be_visible()
    await expect(detail.get_by_text(FOLGE_WEGLASSEN, exact=True)).to_be_visible()
    assert await anhang_angaben(seite) == [
        ["Warum offen", "Das ist ein Scan, aus dem sich kein Text lesen lässt. Bitte sieh ihn dir kurz an."], ["Eingegangen", "18.12.2026"],
        ["Von", "Beispiel Werkstatt GmbH <auftrag@werkstatt.beispiel>"],
        ["Datei", "scan-auftrag-118.pdf"]]  # #202: der Betreff steht in der Unterzeile
    for name in ("Archivieren", "Weglassen"):
        await expect(knopf(seite, name)).to_be_enabled()
        assert (await knopf(seite, name).bounding_box())["height"] >= 44, name
    # Liste links, Anhang rechts (die Leiste unten, #165); kein seitliches Rollen, nichts von fremden Adressen.
    liste, rechts = [await seite.locator(s).bounding_box() for s in ("#anhangListe", "#anhang")]
    assert liste["x"] + liste["width"] <= rechts["x"]
    assert await seite.evaluate(KEIN_SEITLICHES_ROLLEN)
    await seite.wait_for_load_state("networkidle")
    assert [a for a in seite.anfragen if not a.startswith(seite.adresse + "/")] == []
    assert seite.m.verbindungen == 0  # Ansehen der Liste braucht das Postfach nicht


async def test_13_ac8_andere_zeile_per_klick_und_tastatur(anhaenge_seite):
    seite = await anhaenge_seite()
    await anhang_zeile(seite, "Beispiel Software Ltd.").click()
    await expect(seite.locator("#anhang h2")).to_have_text("Beispiel Software Ltd.")
    assert ["Warum offen", "Das sieht nach einem Abschluss, Vertrag oder Kontoauszug aus, nicht nach einer Rechnung."] in await anhang_angaben(seite)
    await anhang_zeile(seite, "Beispiel Bahn").focus()
    await seite.keyboard.press("Enter")  # die Zeilen sind Knöpfe
    await expect(seite.locator("#anhang h2")).to_have_text("Beispiel Bahn")
    assert ["Eingegangen", "15.12.2026"] in await anhang_angaben(seite)


async def test_13_ac8_ohne_absender_steht_der_dateiname_und_ein_anhang(anhaenge_seite):
    from conftest import anhang

    seite = await anhaenge_seite([anhang("scan-ohne-absender.pdf", von=None, betreff="Weitergeleitet", datum="2026-12-12",
                                         grund="Scan ohne lesbaren Text")])
    await expect(anhang_zeilen(seite).locator(".txt b")).to_have_text(["scan-ohne-absender.pdf"])
    await expect(seite.locator("#anhangListe .monat span")).to_have_text("1 Anhang")
    await expect(seite.locator(ZAHL)).to_have_text("1")
    await expect(seite.locator("#anhang h2")).to_have_text("scan-ohne-absender.pdf")


async def test_13_ac8_zahl_auch_beim_start_auf_belege(anhaenge_seite):
    seite = await anhaenge_seite(pfad="/#belege")
    await expect(seite.locator("h1")).to_have_text("Belege")
    await expect(seite.locator(ZAHL)).to_have_text("3")
    await expect(seite.locator("#anhaenge")).to_be_hidden()


async def test_13_ac8_ohne_offene_keine_zahl_und_alles_erledigt(anhaenge_seite):
    from conftest import anhaenge_standard

    seite = await anhaenge_seite([a for a in anhaenge_standard() if a["stand"] == "weglassen"])
    await expect(seite.locator("#leer strong")).to_have_text("Alles erledigt")
    await expect(seite.locator("#leer span")).to_have_text("Im Moment wartet nichts auf dich.")
    await expect(seite.locator(ZAHL)).to_be_hidden()
    await expect(seite.locator("#anhang")).to_be_hidden()


# ---- #458: „Warum offen“ zeigt Sätze, nie den rohen Schlüssel ---------------------------------------------------

async def test_458_warum_offen_ist_ein_satz_nie_der_rohe_schluessel(anhaenge_seite):
    from conftest import anhang

    seite = await anhaenge_seite([
        anhang("hochgeladen.pdf", von="Beispiel Werkstatt GmbH <auftrag@werkstatt.beispiel>", betreff="Neuer Beleg",
               datum="2026-12-20", grund="beleg"),
        anhang("seltsam.pdf", von="Beispiel Bahn <service@bahn.beispiel>", betreff="Etwas Neues", datum="2026-12-19",
               grund="irgendein_interner_schluessel")])
    await expect(anhang_zeilen(seite)).to_have_count(2)
    await expect(seite.locator(".grund").first).to_have_text("Ohne passende Zahlung")
    assert ["Warum offen", "Das sieht nach einem Beleg aus, aber es gibt dazu noch keine passende Zahlung."] \
        in await anhang_angaben(seite)
    await anhang_zeile(seite, "Beispiel Bahn").click()  # unbekannter Grund: die Zeile entfällt, nichts Rohes
    await expect(seite.locator("#anhang h2")).to_have_text("Beispiel Bahn")
    assert "Warum offen" not in [t for t, _ in await anhang_angaben(seite)]
    sichtbar = await seite.locator("#anhang").inner_text() + await seite.locator("#anhangListe").inner_text()
    assert "irgendein_interner_schluessel" not in sichtbar


# ---- #13 AC-9 --------------------------------------------------------------------------------------------------

async def test_13_ac9_anhang_ansehen_neues_fenster_mit_identischen_bytes(anhaenge_seite):
    from conftest import anhaenge_standard, anhang

    bild = b"\xff\xd8\xff\xe0" + bytes(range(256)) * 200
    seite = await anhaenge_seite([anhang("foto-quittung.jpg", von="Beispiel Café <kasse@cafe.beispiel>", betreff="Ihr Beleg",
                                         datum="2026-12-19", grund="Bild, Text nicht lesbar", daten=bild),
                                  *anhaenge_standard()])
    await expect(seite.locator("#anhang h2")).to_have_text("Beispiel Café")
    vorher = seite.m.zustand_roh()
    pfad = f"/api/aufgaben/{seite.m.sha('foto-quittung.jpg')}/datei"
    verweis = seite.locator("#anhang").get_by_role("link", name="Anhang ansehen")
    async with seite.context.expect_event("response", lambda a: a.url.endswith(pfad)) as antwort_info:
        async with seite.context.expect_page() as neu_info:
            await verweis.click()
    neu, antwort = await neu_info.value, await antwort_info.value
    assert neu.url == seite.adresse + pfad
    assert await antwort.body() == bild
    await expect(anhang_zeilen(seite)).to_have_count(4)
    await expect(seite.locator(ZAHL)).to_have_text("4")
    assert seite.m.zustand_roh() == vorher and seite.m.archiv_dateien() == []


# ---- #13 AC-10 -------------------------------------------------------------------------------------------------

async def test_13_ac10_weglassen_und_rueckgaengig(anhaenge_seite):
    seite = await anhaenge_seite()
    await expect(anhang_zeilen(seite)).to_have_count(3)
    await knopf(seite, "Weglassen").click()
    await expect(anhang_zeilen(seite)).to_have_count(2)
    await expect(seite.locator(ZAHL)).to_have_text("2")
    await expect(seite.locator("#anhangListe .monat span")).to_have_text("2 Anhänge")
    await expect(seite.locator("#anhang h2")).to_have_text("Beispiel Bahn")  # der nächste ist gewählt
    await expect(anhang_zeile(seite, "Beispiel Werkstatt GmbH")).to_have_count(0)
    await expect(seite.get_by_text("Weggelassen: scan-auftrag-118.pdf")).to_be_visible()
    rueckgaengig = seite.get_by_role("button", name="Rückgängig", exact=True)
    await expect(rueckgaengig).to_be_visible()
    sha = seite.m.sha("scan-auftrag-118.pdf")
    assert seite.m.zustand()["anhaenge"][sha]["stand"] == "weglassen" and seite.m.archiv_dateien() == []
    await rueckgaengig.click()
    await expect(anhang_zeilen(seite)).to_have_count(3)
    await expect(seite.locator(ZAHL)).to_have_text("3")
    await expect(anhang_zeile(seite, "Beispiel Werkstatt GmbH")).to_have_count(1)
    await expect(seite.get_by_text("Weggelassen: scan-auftrag-118.pdf")).to_be_hidden()
    assert seite.m.zustand()["anhaenge"][sha]["stand"] == "offen"


async def test_13_ac10_leiste_bleibt_bis_zur_naechsten_entscheidung(anhaenge_seite):
    seite = await anhaenge_seite()
    await knopf(seite, "Weglassen").click()
    await expect(seite.get_by_text("Weggelassen: scan-auftrag-118.pdf")).to_be_visible()
    await knopf(seite, "Weglassen").click()  # die nächste Entscheidung: Bahn
    await expect(seite.get_by_text("Weggelassen: reiseunterlagen.pdf")).to_be_visible()
    await expect(seite.get_by_text("Weggelassen: scan-auftrag-118.pdf")).to_be_hidden()
    await seite.locator("#nav").get_by_role("link", name="Belege").click()  # Verlassen der Ansicht
    await seite.locator("#nav").get_by_role("link", name="Aufgaben").click()
    await expect(anhang_zeilen(seite)).to_have_count(1)
    await expect(seite.get_by_text("Weggelassen: reiseunterlagen.pdf")).to_be_hidden()


async def test_13_f001_spaete_antwort_ueberschreibt_die_ansicht_belege_nicht(anhaenge_seite):
    frei = asyncio.Event()

    async def halten(route):
        await frei.wait()
        await route.continue_()

    seite = await anhaenge_seite()
    await expect(anhang_zeilen(seite)).to_have_count(3)
    await seite.route("**/api/aufgaben/*/weglassen", halten)
    async with seite.expect_request("**/api/aufgaben/*/weglassen"):
        await knopf(seite, "Weglassen").click()
    await seite.locator("#nav").get_by_role("link", name="Belege").click()
    await expect(seite.locator("h1")).to_have_text("Belege")
    async with seite.expect_response("**/api/aufgaben/*/weglassen"):
        frei.set()
    await expect(seite.locator(ZAHL)).to_have_text("2")  # der Stand folgt der Antwort
    await expect(seite.locator("h1")).to_have_text("Belege")
    await expect(seite.locator("#anhaenge")).to_be_hidden()
    await expect(seite.locator("#leiste")).to_be_hidden()
    await expect(seite.locator("#belegeLeer")).to_be_visible()  # die Merkliste hat keine archivierten Belege
    await seite.locator("#nav").get_by_role("link", name="Aufgaben").click()
    await expect(anhang_zeilen(seite)).to_have_count(2)


async def test_13_f002_rueckgaengig_bei_belegter_sperre_meldet_und_laesst_die_leiste(anhaenge_seite):
    seite = await anhaenge_seite()
    await knopf(seite, "Weglassen").click()
    await expect(seite.get_by_text("Weggelassen: scan-auftrag-118.pdf")).to_be_visible()
    await seite.route("**/api/aufgaben/*/zurueck", lambda r: r.fulfill(
        status=409, content_type="application/json", body=json.dumps({"fehler": "lauf"})))
    await seite.get_by_role("button", name="Rückgängig", exact=True).click()
    await expect(seite.locator("#anhang").get_by_text(
        "Gerade arbeitet ein anderer Vorgang auf dem Server (zum Beispiel der tägliche Lauf). Versuche es in ein paar Minuten noch einmal.", exact=True)).to_be_visible()
    await expect(seite.get_by_text("Weggelassen: scan-auftrag-118.pdf")).to_be_visible()
    await expect(anhang_zeilen(seite)).to_have_count(2)
    await seite.unroute("**/api/aufgaben/*/zurueck")
    await seite.get_by_role("button", name="Rückgängig", exact=True).click()  # Sperre wieder frei
    await expect(anhang_zeilen(seite)).to_have_count(3)


# ---- #13 AC-11 -------------------------------------------------------------------------------------------------

async def test_13_ac11_archivieren_bis_alles_erledigt(anhaenge_seite):
    seite = await anhaenge_seite()
    await expect(anhang_zeilen(seite)).to_have_count(3)
    await knopf(seite, "Archivieren").click()
    await expect(anhang_zeilen(seite)).to_have_count(2)
    await expect(seite.get_by_text("Archiviert: scan-auftrag-118.pdf")).to_be_visible()
    await expect(seite.get_by_role("button", name="Rückgängig", exact=True)).to_have_count(0)  # Archiv ist unveränderbar
    await expect(seite.locator(ZAHL)).to_have_text("2")
    await expect(seite.locator("#anhang h2")).to_have_text("Beispiel Bahn")
    assert [e.dateiname for e in seite.m.index()] == ["scan-auftrag-118.pdf"]
    # Unter „Belege“ steht er als archivierter Beleg.
    await seite.locator("#nav").get_by_role("link", name="Belege").click()
    await expect(seite.locator("#belegListe .zeile .txt b")).to_have_text(["Beispiel Werkstatt GmbH"])
    await seite.locator("#nav").get_by_role("link", name="Aufgaben").click()
    await expect(anhang_zeilen(seite)).to_have_count(2)
    await knopf(seite, "Archivieren").click()
    await expect(anhang_zeilen(seite)).to_have_count(1)
    await knopf(seite, "Archivieren").click()
    await expect(seite.locator("#leer strong")).to_have_text("Alles erledigt")
    await expect(seite.locator(ZAHL)).to_be_hidden()
    assert sorted(e.dateiname for e in seite.m.index()) == ["reiseunterlagen.pdf", "scan-auftrag-118.pdf", "vertrag-2027.pdf"]


# ---- #13 AC-12 -------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("status,fehler,satz", [
    (409, "lauf", "Gerade arbeitet ein anderer Vorgang auf dem Server (zum Beispiel der tägliche Lauf). Versuche es in ein paar Minuten noch einmal."),
    (410, "weg", "Diesen Anhang gibt es im Postfach nicht mehr."),
    (503, "postfach", "Das Postfach ist gerade nicht erreichbar.")])
async def test_13_ac12_fehler_beim_archivieren(anhaenge_seite, status, fehler, satz):
    frei = asyncio.Event()

    async def antworten(route):
        await frei.wait()
        await route.fulfill(status=status, content_type="application/json", body=json.dumps({"fehler": fehler}))

    async def vorher(seite):
        await seite.route("**/api/aufgaben/*/archivieren", antworten)

    seite = await anhaenge_seite(vorher=vorher)
    await expect(anhang_zeilen(seite)).to_have_count(3)
    async with seite.expect_request("**/api/aufgaben/*/archivieren"):
        await knopf(seite, "Archivieren").click()
    await expect(knopf(seite, "Archivieren")).to_be_disabled()  # während der Anfrage beide gesperrt
    await expect(knopf(seite, "Weglassen")).to_be_disabled()
    frei.set()
    await expect(seite.locator("#anhang").get_by_text(satz, exact=True)).to_be_visible()
    await expect(seite.locator("#anhang h2")).to_have_text("Beispiel Werkstatt GmbH")  # bleibt gewählt
    await expect(anhang_zeilen(seite)).to_have_count(3)
    await expect(anhang_zeilen(seite).nth(0)).to_have_class(re.compile(r"\bgewaehlt\b"))
    await expect(seite.locator(ZAHL)).to_have_text("3")
    await expect(knopf(seite, "Archivieren")).to_be_enabled()
    assert seite.m.archiv_dateien() == []


async def test_13_ac12_echter_fehler_vom_dienst_postfach(anhaenge_seite):
    # Ohne Umleitung: die Attrappe scheitert, der Dienst antwortet 503 postfach, die Seite zeigt den Satz.
    seite = await anhaenge_seite()
    seite.m.kaputt = True
    await knopf(seite, "Archivieren").click()
    await expect(seite.locator("#anhang").get_by_text("Das Postfach ist gerade nicht erreichbar.", exact=True)).to_be_visible()
    await expect(anhang_zeilen(seite)).to_have_count(3)


# ---- #13 AC-13 -------------------------------------------------------------------------------------------------

async def test_13_ac13_schmal_erst_liste_dann_anhang_und_zurueck(anhaenge_seite):
    seite = await anhaenge_seite(groesse=HANDY)
    liste, detail = seite.locator("#anhangListe"), seite.locator("#anhang")
    await expect(anhang_zeilen(seite)).to_have_count(3)
    await expect(detail).to_be_hidden()
    assert await seite.evaluate(KEIN_SEITLICHES_ROLLEN)
    await anhang_zeile(seite, "Beispiel Bahn").click()
    await expect(liste).to_be_hidden()
    await expect(detail.locator("h2")).to_have_text("Beispiel Bahn")
    zurueck = detail.get_by_role("button", name="Zurück zur Liste")
    await expect(zurueck).to_be_visible()
    await expect(knopf(seite, "Archivieren")).to_be_visible()
    assert await seite.evaluate(KEIN_SEITLICHES_ROLLEN)
    await zurueck.click()
    await expect(liste).to_be_visible()
    await expect(detail).to_be_hidden()


# ---- #13 AC-15 -------------------------------------------------------------------------------------------------

KONTRAST = r"""el => {
  const teile = s => { const z = (s.match(/[\d.]+/g) || []).map(Number);
    const rgb = s.startsWith('color(') ? z.slice(0, 3).map(v => v * 255) : z.slice(0, 3);
    return [...rgb, z.length > 3 ? z[3] : 1]; };
  const mischen = (o, u) => o.slice(0, 3).map((v, i) => v * o[3] + u[i] * (1 - o[3]));
  const grund = e => { if (!e) return [255, 255, 255];
    const f = teile(getComputedStyle(e).backgroundColor);
    return f[3] >= 1 ? f.slice(0, 3) : mischen(f, grund(e.parentElement)); };
  const hell = c => { const k = c.map(v => v / 255).map(v => v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4);
    return 0.2126 * k[0] + 0.7152 * k[1] + 0.0722 * k[2]; };
  const vorn = mischen(teile(getComputedStyle(el).color), grund(el));
  const [a, b] = [hell(vorn), hell(grund(el))].sort((x, y) => y - x);
  return (a + 0.05) / (b + 0.05); }"""


@pytest.mark.parametrize("schema", ["hell", "dunkel"])
async def test_13_ac15_neue_flaechen_mindestens_4_5_kontrast(anhaenge_seite, schema):
    seite = await anhaenge_seite(schema=schema)
    await expect(anhang_zeilen(seite)).to_have_count(3)
    pruefen = [seite.locator(ZAHL), anhang_zeilen(seite).nth(0).locator(".grund"), anhang_zeilen(seite).nth(1).locator(".grund"),
               seite.locator("#anhangListe .monat span"), seite.get_by_text(EINLEITUNG, exact=True),
               seite.locator("#anhang .dkopf"), seite.locator("#anhang").get_by_text(FOLGE_WEGLASSEN, exact=True),
               knopf(seite, "Archivieren"), knopf(seite, "Weglassen")]
    for ort in pruefen:
        assert await ort.first.evaluate(KONTRAST) >= 4.5, (schema, str(ort))
    await knopf(seite, "Weglassen").click()
    leiste = seite.get_by_text("Weggelassen: scan-auftrag-118.pdf")
    await expect(leiste).to_be_visible()
    for ort in (leiste, seite.get_by_role("button", name="Rückgängig", exact=True)):
        assert await ort.first.evaluate(KONTRAST) >= 4.5, (schema, str(ort))
    await knopf(seite, "Archivieren").click()
    archiviert = seite.get_by_text("Archiviert: reiseunterlagen.pdf")
    await expect(archiviert).to_be_visible()
    assert await archiviert.first.evaluate(KONTRAST) >= 4.5, schema
    # Fehlermeldung im Detailbereich
    await seite.route("**/api/aufgaben/*/archivieren", lambda r: r.fulfill(
        status=409, content_type="application/json", body=json.dumps({"fehler": "lauf"})))
    await knopf(seite, "Archivieren").click()
    meldung = seite.locator("#anhang").get_by_text(
        "Gerade arbeitet ein anderer Vorgang auf dem Server (zum Beispiel der tägliche Lauf). Versuche es in ein paar Minuten noch einmal.", exact=True)
    await expect(meldung).to_be_visible()
    assert await meldung.evaluate(KONTRAST) >= 4.5, schema


async def test_13_ac15_keine_anhangdaten_auf_dem_geraet(anhaenge_seite):
    seite = await anhaenge_seite(helfer=True)
    await expect(anhang_zeilen(seite)).to_have_count(3)
    await helfer_bereit(seite)
    await seite.reload()  # jetzt läuft jeder Abruf über den Helfer
    await expect(anhang_zeilen(seite)).to_have_count(3)
    async with seite.context.expect_event("response", lambda a: a.url.endswith("/datei")) as antwort_info:
        async with seite.context.expect_page():
            await seite.locator("#anhang").get_by_role("link", name="Anhang ansehen").click()
    assert (await antwort_info.value).status == 200
    await knopf(seite, "Weglassen").click()
    await expect(anhang_zeilen(seite)).to_have_count(2)
    await seite.wait_for_load_state("networkidle")
    inhalt = await seite.evaluate("""async () => {
      const teile = [], pfade = [];
      for (const name of await caches.keys()) for (const a of await (await caches.open(name)).keys()) {
        pfade.push(new URL(a.url).pathname); teile.push(await (await (await caches.open(name)).match(a)).text()); }
      for (const s of [localStorage, sessionStorage]) for (let i = 0; i < s.length; i++) teile.push(s.key(i), s.getItem(s.key(i)));
      const dbs = indexedDB.databases ? await indexedDB.databases() : [];
      return { teile, pfade, dbs: dbs.length }; }""")
    assert inhalt["dbs"] == 0
    assert "/api/texte/de" in inhalt["pfade"]  # der Vorrat ist da
    assert not [p for p in inhalt["pfade"] if p.startswith("/api/aufgaben")], inhalt["pfade"]
    text = "\n".join(inhalt["teile"])
    for verboten in ["Beispiel Werkstatt", "Ihr Auftrag 2026-118", "scan-auftrag-118.pdf", "Ihre Reiseunterlagen",
                     seite.m.sha("scan-auftrag-118.pdf"), seite.m.sha("reiseunterlagen.pdf")]:
        assert verboten not in text, verboten


# ---- #48: nichts in der Liste „Offene Anhänge“ wird abgeschnitten ---------------------------------------------------

@pytest.mark.parametrize("groesse", [HANDY, BREIT], ids=["390", "desktop"])
async def test_48_liste_schneidet_absender_betreff_und_grund_nicht_ab(anhaenge_seite, groesse):
    seite = await anhaenge_seite(groesse=groesse)
    await expect(anhang_zeilen(seite)).to_have_count(3)
    abgeschnitten = await seite.evaluate("""[...document.querySelectorAll('#anhangZeilen .txt > *')]
        .filter(e => e.scrollWidth > e.clientWidth + 1 || getComputedStyle(e).textOverflow === 'ellipsis')
        .map(e => e.textContent)""")
    assert abgeschnitten == []
    # Die Marke steht in eigener Zeile unter dem Betreff, das Datum bleibt rechts.
    for zeile in await anhang_zeilen(seite).all():
        betreff, grund = [await zeile.locator(s).bounding_box() for s in (".txt span", ".grund")]
        assert grund["y"] >= betreff["y"] + betreff["height"] - 1
    assert await seite.evaluate(KEIN_SEITLICHES_ROLLEN)


async def test_46_f004_wechsel_zu_belege_und_zurueck_waehrend_der_entscheidung_zeigt_den_stand(anhaenge_seite):
    frei = asyncio.Event()

    async def halten(route):
        await frei.wait()
        await route.continue_()

    seite = await anhaenge_seite()
    await expect(anhang_zeilen(seite)).to_have_count(3)
    await seite.route("**/api/aufgaben/*/weglassen", halten)
    async with seite.expect_request("**/api/aufgaben/*/weglassen"):
        await knopf(seite, "Weglassen").click()
    await seite.locator("#nav").get_by_role("link", name="Belege").click()
    await expect(seite.locator("h1")).to_have_text("Belege")
    await seite.locator("#nav").get_by_role("link", name="Aufgaben").click()
    await expect(anhang_zeilen(seite)).to_have_count(3)  # der Dienst hat die Entscheidung noch nicht
    async with seite.expect_response("**/api/aufgaben/*/weglassen"):
        frei.set()
    await expect(seite.locator(ZAHL)).to_have_text("2")
    await expect(anhang_zeilen(seite)).to_have_count(2)  # die Liste folgt der Antwort, ohne Klick
    await expect(anhang_zeile(seite, "Beispiel Werkstatt GmbH")).to_have_count(0)


async def test_294_veraltete_liste_nach_der_entscheidung_dreht_den_stand_nicht_zurueck(anhaenge_seite):
    """#294: Der Dienst beantwortet das Laden beim Zurückwechseln noch vor der Entscheidung (Stand 3), die Antwort
    kommt aber erst nach der Antwort auf `weglassen` an. Sie darf den nachgezogenen Stand (2) nicht zurückdrehen."""
    frei, entschieden = asyncio.Event(), asyncio.Event()

    async def halten(route):
        await frei.wait()
        await route.continue_()

    async def spaet(route):
        antwort = await route.fetch()  # der Dienst kennt die Entscheidung noch nicht
        koerper = (await antwort.text()).replace("Ihre Reiseunterlagen", "Ihre Reiseunterlagen spät")
        frei.set()
        await entschieden.wait()
        await route.fulfill(response=antwort, body=koerper)

    seite = await anhaenge_seite()
    await expect(anhang_zeilen(seite)).to_have_count(3)
    await seite.route("**/api/aufgaben/*/weglassen", halten)
    async with seite.expect_request("**/api/aufgaben/*/weglassen"):
        await knopf(seite, "Weglassen").click()
    await seite.locator("#nav").get_by_role("link", name="Belege").click()
    await expect(seite.locator("h1")).to_have_text("Belege")
    await seite.route("**/api/aufgaben", spaet)
    async with seite.expect_response("**/api/aufgaben/*/weglassen"):
        await seite.locator("#nav").get_by_role("link", name="Aufgaben").click()
    await expect(seite.locator(ZAHL)).to_have_text("2")
    entschieden.set()
    await expect(anhang_zeile(seite, "Ihre Reiseunterlagen spät")).to_have_count(1)  # die späte Antwort ist da
    await expect(seite.locator(ZAHL)).to_have_text("2")
    await expect(anhang_zeilen(seite)).to_have_count(2)
    await expect(anhang_zeile(seite, "Beispiel Werkstatt GmbH")).to_have_count(0)


async def test_46_f005_rueckgaengig_scheitert_ohne_offene_anhaenge_meldung_sichtbar(anhaenge_seite):
    seite = await anhaenge_seite()
    for _ in range(3):
        await knopf(seite, "Weglassen").click()
    await expect(anhang_zeilen(seite)).to_have_count(0)
    await expect(seite.locator("#anhang")).to_be_hidden()
    await seite.route("**/api/aufgaben/*/zurueck", lambda r: r.fulfill(
        status=409, content_type="application/json", body=json.dumps({"fehler": "lauf"})))
    await seite.get_by_role("button", name="Rückgängig", exact=True).click()
    satz = "Gerade arbeitet ein anderer Vorgang auf dem Server (zum Beispiel der tägliche Lauf). Versuche es in ein paar Minuten noch einmal."
    await expect(seite.locator("#leiste").get_by_text(satz, exact=True)).to_be_visible()
    await expect(seite.get_by_role("button", name="Rückgängig", exact=True)).to_be_visible()  # die Leiste bleibt
    await seite.unroute("**/api/aufgaben/*/zurueck")
    await seite.get_by_role("button", name="Rückgängig", exact=True).click()
    await expect(anhang_zeilen(seite)).to_have_count(1)
    await expect(seite.locator("#leiste")).to_be_hidden()


# ---- #46 F003: beschädigte Merkliste ---------------------------------------------------------------------------

MERKLISTE_KAPUTT = "Die Liste der offenen Anhänge ist beschädigt. Das Archiv ist davon nicht betroffen."


async def test_46_f003_kaputte_merkliste_beim_laden_eigener_satz(anhaenge_seite):
    async def vorher(seite):
        seite.m.konfig.zustand_pfad.write_text('{"anhaenge": {', encoding="utf-8")

    seite = await anhaenge_seite(vorher=vorher)
    await expect(seite.locator("#fehler span")).to_have_text(MERKLISTE_KAPUTT)
    await expect(anhang_zeilen(seite)).to_have_count(0)
    await seite.locator("#navBelege").click()  # in der Ansicht Belege steht der Satz nicht mehr
    await seite.route("**/api/belege", lambda r: r.abort())
    await seite.locator("#navAufgaben").click()
    await seite.locator("#navBelege").click()
    await expect(seite.locator("#fehler span")).to_have_text(KEIN_NETZ)


async def test_46_f003_kaputte_merkliste_beim_entscheiden_eigener_satz(anhaenge_seite):
    seite = await anhaenge_seite()
    await expect(anhang_zeilen(seite)).to_have_count(3)
    seite.m.konfig.zustand_pfad.write_text('{"anhaenge": {', encoding="utf-8")
    await knopf(seite, "Weglassen").click()
    await expect(seite.locator("#anhang").get_by_text(MERKLISTE_KAPUTT, exact=True)).to_be_visible()
    await expect(anhang_zeilen(seite)).to_have_count(3)

# ==== #57: Tastaturbedienung (Entwurf A: Tastenzeichen an den Knöpfen) =============================================

LISTHINWEIS = "Mit ↑ ↓ durch die Liste, ? zeigt alle Kürzel, Tab wechselt zwischen Anhängen und Zahlungen."  # #202
FOKUS_TEXT = "document.activeElement ? document.activeElement.textContent : ''"


def viele_anhaenge(n):
    from conftest import anhang

    return [anhang(f"scan-{i:02d}.pdf", von=f"Beispiel Firma {i:02d} <post@firma{i:02d}.beispiel>", betreff=f"Auftrag {i:02d}",
                   datum=f"2026-12-{28 - i:02d}", grund="Scan ohne lesbaren Text") for i in range(n)]


async def hilfe_oeffnen(seite):
    await seite.keyboard.press("?")
    dialog = seite.get_by_role("dialog", name="Tastenkürzel")
    await expect(dialog).to_be_visible()
    return dialog


async def buchstaben_ausschalten(seite):
    dialog = await hilfe_oeffnen(seite)
    await dialog.get_by_label("Buchstaben-Kürzel ausschalten").check()
    await seite.keyboard.press("Escape")
    await expect(dialog).to_be_hidden()


# ---- #57 AC-1 --------------------------------------------------------------------------------------------------

async def test_57_ac1_pfeile_und_j_k_in_der_anhang_liste(anhaenge_seite):
    seite = await anhaenge_seite()
    zeilen = anhang_zeilen(seite)
    await expect(zeilen).to_have_count(3)
    titel = seite.locator("#anhang h2")
    for taste, name, i in [("ArrowDown", "Beispiel Bahn", 1), ("j", "Beispiel Software Ltd.", 2),
                           ("j", "Beispiel Software Ltd.", 2), ("ArrowDown", "Beispiel Software Ltd.", 2),
                           ("ArrowUp", "Beispiel Bahn", 1), ("k", "Beispiel Werkstatt GmbH", 0),
                           ("k", "Beispiel Werkstatt GmbH", 0)]:
        await seite.keyboard.press(taste)
        await expect(titel).to_have_text(name)
        await expect(zeilen.nth(i)).to_have_class(re.compile(r"\bgewaehlt\b"))
        await expect(zeilen.nth(i)).to_be_focused()
    await expect(seite.locator("#anhangZeilen .gewaehlt")).to_have_count(1)


async def test_57_ac1_pfeile_in_der_belege_liste(belege_seite):
    seite = await belege_seite()
    await expect(zeile(seite, "Beispiel Mobilfunk AG")).to_have_class(re.compile(r"\bgewaehlt\b"))
    await seite.keyboard.press("ArrowDown")
    await expect(seite.locator("#beleg h2")).to_have_text("Beispiel Hosting GmbH")
    await expect(zeile(seite, "Beispiel Hosting GmbH")).to_be_focused()
    await seite.keyboard.press("j")
    await expect(seite.locator("#beleg h2")).to_have_text("quittung-baumarkt.jpg")
    await seite.keyboard.press("k")
    await expect(seite.locator("#beleg h2")).to_have_text("Beispiel Hosting GmbH")


# ---- #57 AC-2 --------------------------------------------------------------------------------------------------

async def test_57_ac2_pos1_und_ende_mit_rollen_ins_bild(anhaenge_seite):
    seite = await anhaenge_seite(viele_anhaenge(16))
    zeilen = anhang_zeilen(seite)
    await expect(zeilen).to_have_count(16)
    await seite.keyboard.press("End")
    await expect(seite.locator("#anhang h2")).to_have_text("Beispiel Firma 15")
    letzte = zeilen.nth(15)
    await expect(letzte).to_be_focused()
    await expect(letzte).to_be_in_viewport()
    await seite.keyboard.press("Home")
    await expect(seite.locator("#anhang h2")).to_have_text("Beispiel Firma 00")
    await expect(zeilen.nth(0)).to_be_focused()
    await expect(zeilen.nth(0)).to_be_in_viewport()


async def test_57_ac2_pos1_und_ende_in_den_belegen(belege_seite):
    seite = await belege_seite()
    await expect(seite.locator("#belegListe .zeile")).to_have_count(3)
    await seite.keyboard.press("End")
    await expect(seite.locator("#beleg h2")).to_have_text("quittung-baumarkt.jpg")
    await seite.keyboard.press("Home")
    await expect(seite.locator("#beleg h2")).to_have_text("Beispiel Mobilfunk AG")


# ---- #57 AC-3 --------------------------------------------------------------------------------------------------

async def test_57_ac3_enter_und_o_oeffnen_den_anhang(anhaenge_seite):
    seite = await anhaenge_seite()
    await expect(anhang_zeilen(seite)).to_have_count(3)
    vorher = seite.m.zustand_roh()
    await seite.keyboard.press("ArrowDown")
    await expect(seite.locator("#anhang h2")).to_have_text("Beispiel Bahn")
    for taste in ("Enter", "o"):
        pfad = f"/api/aufgaben/{seite.m.sha('reiseunterlagen.pdf')}/datei"
        async with seite.context.expect_event("response", lambda a: a.url.endswith(pfad)) as antwort_info:
            async with seite.context.expect_page() as neu_info:
                await seite.keyboard.press(taste)
        assert (await antwort_info.value).status == 200, taste  # die Antwort kommt zur Adresse des gewählten Anhangs
        await (await neu_info.value).close()
        await expect(seite.locator("#anhang h2")).to_have_text("Beispiel Bahn")
    assert seite.m.zustand_roh() == vorher and seite.m.archiv_dateien() == []


async def test_57_ac3_enter_und_o_oeffnen_das_original(belege_seite):
    seite = await belege_seite()
    await expect(seite.locator("#belegListe .zeile")).to_have_count(3)
    await seite.keyboard.press("ArrowDown")
    await expect(seite.locator("#beleg h2")).to_have_text("Beispiel Hosting GmbH")
    pfad = f"/api/belege/{seite.bestand.belege['hosting-dezember.pdf']['sha256']}/datei"
    for taste in ("o", "Enter"):
        async with seite.context.expect_event("response", lambda a: a.url.endswith(pfad)) as antwort_info:
            async with seite.context.expect_page() as neu_info:
                await seite.keyboard.press(taste)
        assert (await antwort_info.value).status == 200, taste
        await (await neu_info.value).close()


# ---- #57 AC-4 --------------------------------------------------------------------------------------------------

async def test_57_ac4_schraegstrich_in_die_suche_esc_zurueck_zur_liste(belege_seite):
    seite = await belege_seite()
    suche = seite.locator("#suche")
    await expect(seite.locator("#belegListe .zeile")).to_have_count(3)
    await seite.keyboard.press("/")
    await expect(suche).to_be_focused()
    await expect(suche).to_have_value("")
    await seite.keyboard.type("hosting")
    await expect(seite.locator("#belegListe .zeile")).to_have_count(1)
    await seite.keyboard.press("Escape")
    await expect(zeile(seite, "Beispiel Hosting GmbH")).to_be_focused()
    await expect(suche).not_to_be_focused()


# ---- #57 AC-5 --------------------------------------------------------------------------------------------------

async def test_57_ac5_w_weglassen_und_z_rueckgaengig(anhaenge_seite):
    seite = await anhaenge_seite()
    await expect(anhang_zeilen(seite)).to_have_count(3)
    sha = seite.m.sha("scan-auftrag-118.pdf")
    await seite.keyboard.press("w")
    await expect(anhang_zeilen(seite)).to_have_count(2)
    await expect(seite.get_by_text("Weggelassen: scan-auftrag-118.pdf")).to_be_visible()
    await expect(seite.get_by_role("button", name="Rückgängig", exact=True)).to_be_visible()
    assert seite.m.zustand()["anhaenge"][sha]["stand"] == "weglassen" and seite.m.archiv_dateien() == []
    await seite.keyboard.press("z")
    await expect(anhang_zeilen(seite)).to_have_count(3)
    await expect(seite.get_by_text("Weggelassen: scan-auftrag-118.pdf")).to_be_hidden()
    assert seite.m.zustand()["anhaenge"][sha]["stand"] == "offen"


# ---- #57 AC-6 --------------------------------------------------------------------------------------------------

async def test_57_ac6_a_fragt_erst_nach_esc_und_abbrechen_aendern_nichts(anhaenge_seite):
    seite = await anhaenge_seite()
    await expect(anhang_zeilen(seite)).to_have_count(3)
    vorher, dateien = seite.m.zustand_roh(), seite.m.archiv_dateien()
    frage = seite.get_by_text("Wirklich archivieren?", exact=True)
    for abbrechen in ("Escape", "Klick"):
        await seite.keyboard.press("a")
        await expect(frage).to_be_visible()
        await expect(knopf(seite, "Ja, archivieren")).to_be_visible()
        await expect(knopf(seite, "Abbrechen")).to_be_visible()
        await expect(knopf(seite, "Archivieren")).to_be_hidden()
        await expect(knopf(seite, "Weglassen")).to_be_hidden()
        await seite.wait_for_load_state("networkidle")
        assert not [a for a in seite.anfragen if a.endswith("/archivieren")]
        assert seite.m.zustand_roh() == vorher and seite.m.archiv_dateien() == dateien == [] and seite.m.index() == []
        if abbrechen == "Escape":
            await seite.keyboard.press("Escape")
        else:
            await knopf(seite, "Abbrechen").click()
        await expect(frage).to_be_hidden()
        await expect(knopf(seite, "Archivieren")).to_be_visible()
        await expect(knopf(seite, "Weglassen")).to_be_visible()
        await expect(anhang_zeilen(seite)).to_have_count(3)
    assert seite.m.zustand_roh() == vorher and seite.m.archiv_dateien() == []


async def test_57_ac6_erst_enter_oder_ja_archiviert(anhaenge_seite):
    seite = await anhaenge_seite()
    await expect(anhang_zeilen(seite)).to_have_count(3)
    await seite.keyboard.press("a")
    await expect(seite.get_by_text("Wirklich archivieren?", exact=True)).to_be_visible()
    await seite.keyboard.press("Enter")
    await expect(seite.get_by_text("Archiviert: scan-auftrag-118.pdf")).to_be_visible()
    await expect(anhang_zeilen(seite)).to_have_count(2)
    assert [e.dateiname for e in seite.m.index()] == ["scan-auftrag-118.pdf"]
    await expect(knopf(seite, "Archivieren")).to_be_visible()
    await seite.keyboard.press("a")
    await knopf(seite, "Ja, archivieren").click()
    await expect(seite.get_by_text("Archiviert: reiseunterlagen.pdf")).to_be_visible()
    await expect(anhang_zeilen(seite)).to_have_count(1)
    assert sorted(e.dateiname for e in seite.m.index()) == ["reiseunterlagen.pdf", "scan-auftrag-118.pdf"]


async def test_57_ac6_klick_auf_archivieren_bleibt_ohne_rueckfrage(anhaenge_seite):
    seite = await anhaenge_seite()
    await knopf(seite, "Archivieren").click()
    await expect(seite.get_by_text("Archiviert: scan-auftrag-118.pdf")).to_be_visible()
    await expect(seite.get_by_text("Wirklich archivieren?", exact=True)).to_be_hidden()


async def test_80_mehrfaches_enter_schickt_nur_eine_archiv_anfrage(anhaenge_seite):
    seite = await anhaenge_seite()
    await expect(anhang_zeilen(seite)).to_have_count(3)
    await seite.keyboard.press("a")
    await expect(knopf(seite, "Ja, archivieren")).to_be_visible()
    # drei Klicks im selben Augenblick, wie schnelles Mehrfach-Enter auf dem Knopf
    await seite.evaluate("() => { const b = document.querySelector('#frageJa'); b.click(); b.click(); b.click(); }")
    await expect(seite.get_by_text("Archiviert: scan-auftrag-118.pdf")).to_be_visible()
    await seite.wait_for_load_state("networkidle")
    assert len([a for a in seite.anfragen if a.endswith("/archivieren")]) == 1
    assert [e.dateiname for e in seite.m.index()] == ["scan-auftrag-118.pdf"]


async def test_80_tastenereignis_ohne_key_macht_keinen_fehler(anhaenge_seite):
    seite = await anhaenge_seite()
    await expect(anhang_zeilen(seite)).to_have_count(3)
    fehler = []
    seite.on("pageerror", lambda e: fehler.append(str(e)))
    await seite.evaluate("() => document.dispatchEvent(new Event('keydown', { bubbles: true }))")
    await seite.keyboard.press("j")  # danach bedient die Tastatur weiter
    assert fehler == []


# ---- #57 AC-7 --------------------------------------------------------------------------------------------------

async def test_57_ac7_fragezeichen_zeigt_alle_kuerzel_esc_schliesst(anhaenge_seite):
    seite = await anhaenge_seite()
    await expect(anhang_zeilen(seite)).to_have_count(3)
    await seite.keyboard.press("ArrowDown")
    await expect(anhang_zeile(seite, "Beispiel Bahn")).to_be_focused()
    dialog = await hilfe_oeffnen(seite)
    await expect(dialog.get_by_role("heading", name="Tastenkürzel")).to_be_visible()
    for satz in ("Nächster Eintrag", "Vorheriger Eintrag", "Erster / letzter Eintrag", "Original bzw. Anhang ansehen",
                 "In die Suche (Belege, Aufgaben)", "Suche verlassen, zurück zur Liste", "Archivieren, mit Rückfrage", "Weglassen",
                 "Letztes Weglassen rückgängig", "Diese Übersicht"):
        await expect(dialog.get_by_text(satz, exact=True)).to_be_visible()
    tasten = await dialog.locator("kbd").all_text_contents()
    for t in ("↓", "J", "↑", "K", "Pos1", "Ende", "Enter", "O", "/", "Esc", "A", "W", "Z", "?"):
        assert t in tasten, t
    await expect(dialog.get_by_label("Buchstaben-Kürzel ausschalten")).not_to_be_checked()
    await seite.keyboard.press("Escape")
    await expect(dialog).to_be_hidden()
    await expect(anhang_zeile(seite, "Beispiel Bahn")).to_be_focused()


async def test_510_tastenkuerzel_steht_im_konto_menue(belege_seite):
    seite = await belege_seite()
    await expect(seite.locator("#belegListe .zeile")).to_have_count(3)
    await expect(seite.get_by_role("button", name="Tastenkürzel")).to_have_count(0)  # nicht mehr in der Kopfzeile
    dialog = seite.get_by_role("dialog", name="Tastenkürzel")
    for wie in ("klick", "enter"):
        menue = await konto_oeffnen(seite)
        eintrag = menue.get_by_role("menuitem", name="Tastenkürzel")
        await expect(eintrag).to_have_text("Tastenkürzel ?")
        await expect(eintrag.locator("kbd")).to_have_text("?")
        await expect(eintrag).to_have_attribute("title", "Tastenkürzel (?)")  # ADR-0017
        if wie == "klick":
            await eintrag.click()
        else:
            await eintrag.focus()
            await seite.keyboard.press("Enter")
        await expect(dialog).to_be_visible()
        await expect(menue).to_be_hidden()
        await dialog.get_by_role("button", name="Schließen", exact=True).click()
        await expect(dialog).to_be_hidden()
        await expect(konto_knopf(seite)).to_be_focused()
    await hilfe_oeffnen(seite)  # die Taste ? öffnet weiter direkt


# ---- #57 AC-8 --------------------------------------------------------------------------------------------------

async def test_57_ac8_buchstaben_aus_bleibt_nach_neuladen(anhaenge_seite):
    seite = await anhaenge_seite()
    await expect(anhang_zeilen(seite)).to_have_count(3)
    await buchstaben_ausschalten(seite)
    for _ in range(2):
        vorher = seite.m.zustand_roh()
        for taste in ("j", "k", "w", "a", "z", "o"):
            await seite.keyboard.press(taste)
        await expect(seite.locator("#anhang h2")).to_have_text("Beispiel Werkstatt GmbH")
        await expect(seite.get_by_text("Wirklich archivieren?", exact=True)).to_be_hidden()
        await seite.wait_for_load_state("networkidle")
        assert seite.m.zustand_roh() == vorher and len(seite.context.pages) == 1
        await expect(anhang_zeilen(seite)).to_have_count(3)
        # Pfeile, Pos1/Ende und ? wirken weiter
        await seite.keyboard.press("ArrowDown")
        await expect(seite.locator("#anhang h2")).to_have_text("Beispiel Bahn")
        await seite.keyboard.press("End")
        await expect(seite.locator("#anhang h2")).to_have_text("Beispiel Software Ltd.")
        await seite.keyboard.press("Home")
        await expect(seite.locator("#anhang h2")).to_have_text("Beispiel Werkstatt GmbH")
        dialog = await hilfe_oeffnen(seite)
        await expect(dialog.get_by_label("Buchstaben-Kürzel ausschalten")).to_be_checked()
        await seite.keyboard.press("Escape")
        await expect(dialog).to_be_hidden()
        await seite.reload()
        await expect(anhang_zeilen(seite)).to_have_count(3)


async def test_57_ac8_schraegstrich_aus_enter_weiter(belege_seite):
    seite = await belege_seite()
    await expect(seite.locator("#belegListe .zeile")).to_have_count(3)
    await buchstaben_ausschalten(seite)
    await seite.keyboard.press("/")
    await expect(seite.locator("#suche")).not_to_be_focused()
    async with seite.context.expect_event("response", lambda a: a.url.endswith("/datei")):
        async with seite.context.expect_page():
            await seite.keyboard.press("Enter")


async def test_88_fokus_bleibt_nicht_im_geschlossenen_hilfe_dialog(belege_seite):
    # Ursache des wackelnden Tests (#88): WebKit lässt den Fokus auf dem Kontrollkästchen des geschlossenen Dialogs;
    # dann ignoriert das Kürzel-System Enter (Ziel ist ein Eingabefeld). Unter Linux fokussiert schon der Klick, hier explizit.
    seite = await belege_seite()
    await expect(seite.locator("#belegListe .zeile")).to_have_count(3)
    dialog = await hilfe_oeffnen(seite)
    kaestchen = dialog.get_by_label("Buchstaben-Kürzel ausschalten")
    await kaestchen.check()
    await kaestchen.focus()
    # Gleich nach dem Schließen, ohne dem Browser Zeit für sein Nachführen des Fokus zu lassen:
    aktiv = await seite.evaluate("""() => new Promise(fertig => {
        const d = document.querySelector('#hilfe');
        d.addEventListener('close', () => setTimeout(() => fertig(document.activeElement.id || document.activeElement.tagName), 0));
        d.close();
    })""")
    assert aktiv == "BODY"
    async with seite.context.expect_event("response", lambda a: a.url.endswith("/datei")):
        async with seite.context.expect_page():
            await seite.keyboard.press("Enter")


# ---- #57 AC-9 --------------------------------------------------------------------------------------------------

async def test_57_ac9_tippen_in_der_anmeldung_bleibt_tippen(buehne):
    seite = await buehne(BREIT, anmelden=False)
    feld = seite.get_by_label("E-Mail-Adresse")
    await feld.click()
    await seite.keyboard.type("jkowaz/?")
    await expect(feld).to_have_value("jkowaz/?")
    await expect(seite.locator("dialog[open]")).to_have_count(0)


async def test_57_ac9_suche_strg_cmd_alt_und_offener_dialog(anhaenge_seite):
    seite = await anhaenge_seite(pfad="/#belege")
    await expect(seite.locator("h1")).to_have_text("Belege")
    # Die Merkliste hat keine archivierten Belege: Suchfeld gibt es erst mit Belegen, also zu den Aufgaben.
    await seite.locator("#nav").get_by_role("link", name="Aufgaben").click()
    await expect(anhang_zeilen(seite)).to_have_count(3)
    vorher = seite.m.zustand_roh()
    for taste in ("Control+j", "Meta+j", "Alt+j", "Control+a", "Meta+a", "Alt+a", "Alt+w", "Control+z"):
        await seite.keyboard.press(taste)
    await expect(seite.locator("#anhang h2")).to_have_text("Beispiel Werkstatt GmbH")
    await expect(seite.get_by_text("Wirklich archivieren?", exact=True)).to_be_hidden()
    dialog = await hilfe_oeffnen(seite)
    for taste in ("j", "w", "a", "o"):
        await seite.keyboard.press(taste)
    await expect(dialog).to_be_visible()
    await seite.keyboard.press("Escape")
    await expect(dialog).to_be_hidden()
    await expect(seite.locator("#anhang h2")).to_have_text("Beispiel Werkstatt GmbH")
    await expect(seite.get_by_text("Wirklich archivieren?", exact=True)).to_be_hidden()
    await seite.wait_for_load_state("networkidle")
    assert seite.m.zustand_roh() == vorher and len(seite.context.pages) == 1
    await expect(anhang_zeilen(seite)).to_have_count(3)


async def test_57_ac9_tippen_in_der_suche(belege_seite):
    seite = await belege_seite()
    suche = seite.locator("#suche")
    await suche.click()
    await seite.keyboard.type("jkowaz?")
    await expect(suche).to_have_value("jkowaz?")
    await expect(seite.locator("dialog[open]")).to_have_count(0)
    await expect(seite.locator("#beleg h2")).to_be_hidden()  # keine Treffer, nichts gewählt


# ---- #57 AC-10 -------------------------------------------------------------------------------------------------

async def test_57_ac10_tastenzeichen_und_listhinweis_am_desktop(anhaenge_seite):
    seite = await anhaenge_seite()
    await expect(anhang_zeilen(seite)).to_have_count(3)
    ansehen = seite.locator("#anhang").get_by_role("link", name="Anhang ansehen")
    for ort, zeichen in [(ansehen, "Enter"), (knopf(seite, "Archivieren"), "A"), (knopf(seite, "Weglassen"), "W")]:
        await expect(ort.locator("kbd")).to_have_text(zeichen)
        await expect(ort.locator("kbd")).to_be_visible()
    hinweis = seite.locator("#anhangListe").get_by_text(LISTHINWEIS, exact=True)
    await expect(hinweis).to_be_visible()
    liste = await seite.locator("#anhangZeilen").bounding_box()
    assert (await hinweis.bounding_box())["y"] >= liste["y"] + liste["height"] - 1
    await buchstaben_ausschalten(seite)
    await expect(knopf(seite, "Archivieren").locator("kbd")).to_be_hidden()
    await expect(knopf(seite, "Weglassen").locator("kbd")).to_be_hidden()
    await expect(ansehen.locator("kbd")).to_be_visible()


async def test_57_ac10_handy_ohne_tastenzeichen_und_hinweis(anhaenge_seite):
    seite = await anhaenge_seite(groesse=HANDY)
    await expect(anhang_zeilen(seite)).to_have_count(3)
    await expect(seite.get_by_text(LISTHINWEIS, exact=True)).to_be_hidden()
    await konto_oeffnen(seite)
    await expect(seite.get_by_role("menuitem", name="Tastenkürzel")).to_be_hidden()
    await seite.keyboard.press("Escape")
    await anhang_zeile(seite, "Beispiel Bahn").click()
    await expect(knopf(seite, "Archivieren")).to_be_visible()
    sichtbar = await seite.evaluate("[...document.querySelectorAll('kbd')].filter(k => k.getClientRects().length).length")
    assert sichtbar == 0
    assert await seite.evaluate(KEIN_SEITLICHES_ROLLEN)


# ==== #84: Zahlungen ohne Beleg in der Aufgabenliste (Entwurf A: eine Liste, zwei Gruppen) ==========================

def tag_vor(n):
    """Der Tag n Tage vor heute (Europe/Berlin) als Datum JJJJ-MM-TT."""
    from datetime import datetime, timedelta
    from zoneinfo import ZoneInfo

    return (datetime.now(ZoneInfo("Europe/Berlin")).date() - timedelta(days=n)).isoformat()


def kurz(datum):
    return f"{datum[8:10]}.{datum[5:7]}."


def lang(datum):
    return f"{datum[8:10]}.{datum[5:7]}.{datum[:4]}"


def zahlungen_beispiel():
    """Zwei offene Zahlungen: ein Ausgang (neuer) und ein Eingang."""
    from conftest import zahlung

    return [zahlung("Z-AUS", tag_vor(30), -490, "Beispielbank AG", "Kontoführung November"),
            zahlung("Z-EIN", tag_vor(40), 250000, "Beispiel Kunde GmbH", "Rechnung 77")]


def zahlung_zeilen(seite):
    return seite.locator("#zahlungZeilen .zeile")


async def zahlung_waehlen(seite, i):
    """#202: Zahlungen stehen im Reiter „Zahlungen“; erst der Reiter, dann die Zeile."""
    await seite.locator("#reiterZahlungen").click()
    await zahlung_zeilen(seite).nth(i).click()


def kein_beleg_knopf(seite):
    return seite.locator("#zahlung").get_by_role("button", name="Kein Beleg nötig", exact=True)


async def zahlung_angaben(seite):
    return await seite.evaluate("[...document.querySelectorAll('#zahlung dl div')].map(d => "
                                "[d.querySelector('dt').textContent, d.querySelector('dd').textContent])")


def ohne_beleg_zeilen(seite):
    import sqlite3

    db = sqlite3.connect(seite.m.bewegungen)
    try:
        return db.execute("SELECT finom_id, grund FROM ohne_beleg ORDER BY 1").fetchall()
    except sqlite3.OperationalError:
        return []
    finally:
        db.close()


GRUENDE = ["Bankgebühr", "Umbuchung zwischen eigenen Konten", "Zahlung ans Finanzamt", "Anderer Grund"]
LAUF = "Gerade arbeitet ein anderer Vorgang auf dem Server (zum Beispiel der tägliche Lauf). Versuche es in ein paar Minuten noch einmal."


async def test_84_ac7_liste_mit_zahl_gruppe_und_zeilen(anhaenge_seite):
    anhaenge = [a for a in __import__("conftest").anhaenge_standard() if a["dateiname"] == "scan-auftrag-118.pdf"]
    seite = await anhaenge_seite(anhaenge, zahlungen=zahlungen_beispiel())
    await expect(seite.locator(ZAHL)).to_have_text("3")
    await expect(seite.locator("#anhangListe .monat b")).to_have_text("Offene Anhänge")
    await expect(seite.locator("#zahlungKopf b")).to_have_text("Zahlungen ohne Beleg")
    await expect(seite.locator("#zahlungKopf span")).to_have_text("2 Zahlungen")
    zeilen = zahlung_zeilen(seite)
    await expect(zeilen).to_have_count(2)
    await expect(zeilen.locator(".txt b")).to_have_text(["Beispielbank AG", "Beispiel Kunde GmbH"])
    await expect(zeilen.locator(".txt span")).to_have_text(["Kontoführung November", "Rechnung 77"])
    await expect(zeilen.locator("time")).to_have_text([kurz(tag_vor(30)), kurz(tag_vor(40))])
    await expect(zeilen.locator(".betrag")).to_have_text(["−4,90 €", "+2.500,00 €"])
    await expect(zeilen.locator(".sym svg")).to_have_count(2)
    # #202: Die Gruppe steht im Reiter „Zahlungen“; gewählt ist der Reiter „Anhänge“ mit dem obersten Anhang.
    await expect(seite.locator("#zahlungKopf")).to_be_hidden()
    await expect(anhang_zeilen(seite).nth(0)).to_have_class(re.compile(r"\bgewaehlt\b"))
    await expect(seite.locator("#anhang")).to_be_visible()
    await expect(seite.locator("#zahlung")).to_be_hidden()
    assert await seite.evaluate(KEIN_SEITLICHES_ROLLEN)
    await seite.wait_for_load_state("networkidle")
    assert [a for a in seite.anfragen if not a.startswith(seite.adresse + "/")] == []


async def test_84_ac7_eine_zahlung_heisst_1_zahlung_und_ohne_zahlungen_keine_gruppe(anhaenge_seite):
    seite = await anhaenge_seite(zahlungen=zahlungen_beispiel()[:1])
    await expect(seite.locator("#zahlungKopf span")).to_have_text("1 Zahlung")
    await expect(seite.locator(ZAHL)).to_have_text("4")
    seite = await anhaenge_seite(zahlungen=[])
    await expect(seite.locator(ZAHL)).to_have_text("3")
    await expect(seite.locator("#zahlungKopf")).to_be_hidden()
    await expect(zahlung_zeilen(seite)).to_have_count(0)


async def test_84_ac7_zahlung_antippen_zeigt_alle_angaben_ausgang_und_eingang(anhaenge_seite):
    seite = await anhaenge_seite([], zahlungen=zahlungen_beispiel())
    detail = seite.locator("#zahlung")
    await expect(detail.locator(".dkopf")).to_have_text("Zahlung ohne Beleg")
    await expect(detail.locator("h2")).to_have_text("−4,90 €")
    await expect(detail.locator(".dsub")).to_have_text(f"Beispielbank AG · {lang(tag_vor(30))}")
    assert await zahlung_angaben(seite) == [["Verwendungszweck", "Kontoführung November"]]  # #202: Rest in der Unterzeile
    # #85: der Kasten „Beleg nachreichen“ ersetzt den Hinweis aufs Belegpostfach (Spec, Entwurf A)
    await expect(detail.get_by_text("Fehlt der Beleg, schicke ihn an das Belegpostfach.", exact=False)).to_have_count(0)
    await expect(detail.get_by_text("Kein Beleg nötig?", exact=True)).to_be_visible()
    await expect(detail.get_by_text("Der Grund wird mit Datum gespeichert und geht mit dem Quartal an das Steuerbüro.",
                                    exact=True)).to_be_visible()
    await zahlung_zeilen(seite).nth(1).click()
    await expect(detail.locator("h2")).to_have_text("+2.500,00 €")
    await expect(detail.locator(".dsub")).to_have_text(f"Beispiel Kunde GmbH · {lang(tag_vor(40))}")
    assert await zahlung_angaben(seite) == [["Verwendungszweck", "Rechnung 77"]]
    await expect(zahlung_zeilen(seite).nth(1)).to_have_class(re.compile(r"\bgewaehlt\b"))
    await expect(zahlung_zeilen(seite).nth(0)).not_to_have_class(re.compile(r"\bgewaehlt\b"))


async def test_84_ac7_ohne_gegenpartei_ohne_namen_und_ohne_zweck_keine_zeile(anhaenge_seite):
    from conftest import zahlung

    seite = await anhaenge_seite([], zahlungen=[zahlung("Z-X", tag_vor(30), -1250, None, "")])
    await expect(zahlung_zeilen(seite).locator(".txt b")).to_have_text("Ohne Namen")
    await expect(seite.locator("#zahlung .dsub")).to_have_text(f"Ohne Namen · {lang(tag_vor(30))}")
    assert await zahlung_angaben(seite) == []  # #202: Name und Datum stehen in der Unterzeile


async def test_84_ac8_knopf_gesperrt_bis_ein_grund_gewaehlt_ist(anhaenge_seite):
    seite = await anhaenge_seite([], zahlungen=zahlungen_beispiel())
    detail = seite.locator("#zahlung")
    await expect(detail.get_by_role("radio")).to_have_count(4)
    for name in GRUENDE:
        await expect(detail.get_by_role("radio", name=name, exact=True)).not_to_be_checked()
        kasten = await detail.get_by_role("radio", name=name, exact=True).locator("xpath=..").bounding_box()
        assert kasten["height"] >= 44, name
    await expect(kein_beleg_knopf(seite)).to_be_disabled()
    feld = detail.get_by_placeholder("Grund in ein paar Worten")
    await expect(feld).to_be_hidden()
    await detail.get_by_role("radio", name="Anderer Grund", exact=True).check()
    await expect(feld).to_be_visible()
    await expect(kein_beleg_knopf(seite)).to_be_disabled()
    await feld.fill("   ")
    await expect(kein_beleg_knopf(seite)).to_be_disabled()
    await feld.fill("Rückzahlung Kaution")
    await expect(kein_beleg_knopf(seite)).to_be_enabled()
    await feld.fill("")
    await expect(kein_beleg_knopf(seite)).to_be_disabled()
    await detail.get_by_role("radio", name="Bankgebühr", exact=True).check()
    await expect(kein_beleg_knopf(seite)).to_be_enabled()
    await expect(feld).to_be_hidden()
    assert (await kein_beleg_knopf(seite).bounding_box())["height"] >= 44
    # Eine andere Zahlung beginnt ohne vorgewählten Grund.
    await zahlung_zeilen(seite).nth(1).click()
    await expect(detail.get_by_role("radio", name="Bankgebühr", exact=True)).not_to_be_checked()
    await expect(kein_beleg_knopf(seite)).to_be_disabled()


async def test_84_ac8_freier_text_hoechstens_200_zeichen(anhaenge_seite):
    seite = await anhaenge_seite([], zahlungen=zahlungen_beispiel())
    await seite.locator("#zahlung").get_by_role("radio", name="Anderer Grund", exact=True).check()
    feld = seite.locator("#zahlung").get_by_placeholder("Grund in ein paar Worten")
    await feld.fill("x" * 300)
    assert len(await feld.input_value()) == 200


async def test_84_ac9_kein_beleg_waehlt_die_naechste_zeigt_die_leiste_und_rueckgaengig_holt_zurueck(anhaenge_seite):
    seite = await anhaenge_seite([], zahlungen=zahlungen_beispiel())
    await expect(zahlung_zeilen(seite)).to_have_count(2)
    await expect(seite.locator(ZAHL)).to_have_text("2")
    await seite.locator("#zahlung").get_by_role("radio", name="Bankgebühr", exact=True).check()
    await kein_beleg_knopf(seite).click()
    await expect(zahlung_zeilen(seite)).to_have_count(1)
    await expect(seite.locator(ZAHL)).to_have_text("1")
    await expect(seite.locator("#zahlungKopf span")).to_have_text("1 Zahlung")
    await expect(seite.locator("#zahlung h2")).to_have_text("+2.500,00 €")  # die andere ist gewählt
    await expect(seite.get_by_text("Kein Beleg nötig: Beispielbank AG", exact=True)).to_be_visible()
    rueckgaengig = seite.get_by_role("button", name="Rückgängig", exact=True)
    await expect(rueckgaengig).to_be_visible()
    assert ohne_beleg_zeilen(seite) == [("Z-AUS", "Bankgebühr")]
    await rueckgaengig.click()
    await expect(zahlung_zeilen(seite)).to_have_count(2)
    await expect(seite.locator(ZAHL)).to_have_text("2")
    await expect(seite.get_by_text("Kein Beleg nötig: Beispielbank AG")).to_be_hidden()
    await expect(zahlung_zeilen(seite).nth(0)).to_have_class(re.compile(r"\bgewaehlt\b"))
    assert ohne_beleg_zeilen(seite) == []


async def test_84_ac9_freier_text_wird_gespeichert_und_taste_z_macht_rueckgaengig(anhaenge_seite):
    seite = await anhaenge_seite([], zahlungen=zahlungen_beispiel())
    await seite.locator("#zahlung").get_by_role("radio", name="Anderer Grund", exact=True).check()
    await seite.locator("#zahlung").get_by_placeholder("Grund in ein paar Worten").fill("  Rückzahlung Kaution ")
    await kein_beleg_knopf(seite).click()
    await expect(zahlung_zeilen(seite)).to_have_count(1)
    assert ohne_beleg_zeilen(seite) == [("Z-AUS", "Rückzahlung Kaution")]
    await seite.locator("body").press("z")
    await expect(zahlung_zeilen(seite)).to_have_count(2)
    assert ohne_beleg_zeilen(seite) == []


async def test_84_ac9_mit_anhaengen_waehlt_die_naechste_zahlung_oder_die_vorherige(anhaenge_seite):
    seite = await anhaenge_seite(zahlungen=zahlungen_beispiel())
    await zahlung_waehlen(seite, 1)
    await seite.locator("#zahlung").get_by_role("radio", name="Zahlung ans Finanzamt", exact=True).check()
    await kein_beleg_knopf(seite).click()
    await expect(zahlung_zeilen(seite)).to_have_count(1)
    await expect(seite.locator("#zahlung h2")).to_have_text("−4,90 €")  # keine nächste: die vorherige
    await expect(seite.locator(ZAHL)).to_have_text("4")


async def test_223_nach_dem_erledigen_beginnt_die_naechste_zahlung_oben(anhaenge_seite):
    """#223: Wer das Detail nach unten gerollt hat und die Zahlung erledigt, sieht die nächste von oben."""
    seite = await anhaenge_seite(zahlungen=zahlungen_beispiel(), groesse=(1440, 420))
    await zahlung_waehlen(seite, 1)
    detail = seite.locator("#zahlung")
    await detail.evaluate("d => { d.scrollTop = d.scrollHeight; }")
    assert await detail.evaluate("d => d.scrollTop") > 0  # Voraussetzung: das Detail rollt wirklich
    await detail.get_by_role("radio", name="Zahlung ans Finanzamt", exact=True).check()
    await detail.evaluate("d => { d.scrollTop = d.scrollHeight; }")
    await kein_beleg_knopf(seite).click()
    await expect(seite.locator("#zahlung h2")).to_have_text("−4,90 €")
    assert await detail.evaluate("d => d.scrollTop") == 0


async def test_223_wechsel_per_klick_auf_eine_andere_zahlung_beginnt_oben(anhaenge_seite):
    seite = await anhaenge_seite(zahlungen=zahlungen_beispiel(), groesse=(1440, 420))
    await zahlung_waehlen(seite, 1)
    detail = seite.locator("#zahlung")
    await detail.evaluate("d => { d.scrollTop = d.scrollHeight; }")
    assert await detail.evaluate("d => d.scrollTop") > 0
    await zahlung_zeilen(seite).nth(0).click()
    assert await detail.evaluate("d => d.scrollTop") == 0


async def test_84_ac10_ohne_anhaenge_zahlung_gewaehlt_dann_alles_erledigt(anhaenge_seite):
    seite = await anhaenge_seite([], zahlungen=zahlungen_beispiel()[:1])
    await expect(zahlung_zeilen(seite)).to_have_count(1)
    await expect(seite.get_by_text(EINLEITUNG, exact=True)).to_be_visible()  # #202: nennt beide Aufgabenarten
    await expect(seite.locator("#anhangListe .monat b")).to_be_hidden()
    await expect(seite.locator("#anhang")).to_be_hidden()
    await expect(seite.locator("#zahlung h2")).to_have_text("−4,90 €")
    await expect(zahlung_zeilen(seite).nth(0)).to_have_class(re.compile(r"\bgewaehlt\b"))
    await expect(seite.locator("#leer")).to_be_hidden()
    await seite.locator("#zahlung").get_by_role("radio", name="Umbuchung zwischen eigenen Konten", exact=True).check()
    await kein_beleg_knopf(seite).click()
    await expect(seite.locator("#leer strong")).to_have_text("Alles erledigt")
    await expect(seite.locator(ZAHL)).to_be_hidden()
    await expect(seite.get_by_text("Kein Beleg nötig: Beispielbank AG", exact=True)).to_be_visible()
    await seite.get_by_role("button", name="Rückgängig", exact=True).click()
    await expect(zahlung_zeilen(seite)).to_have_count(1)
    await expect(seite.locator("#leer")).to_be_hidden()
    await expect(seite.locator(ZAHL)).to_have_text("1")


async def test_84_ac10_mit_anhaengen_und_zahlungen_bleibt_die_einleitung(anhaenge_seite):
    seite = await anhaenge_seite(zahlungen=zahlungen_beispiel())
    await expect(seite.get_by_text(EINLEITUNG, exact=True)).to_be_visible()
    await expect(seite.locator("#anhangListe .monat b")).to_be_visible()


async def test_84_ac11_tab_geht_von_der_anhang_zeile_zur_zahlung_und_w_laesst_nichts_weg(anhaenge_seite):
    anhaenge = [a for a in __import__("conftest").anhaenge_standard() if a["dateiname"] == "scan-auftrag-118.pdf"]
    seite = await anhaenge_seite(anhaenge, zahlungen=zahlungen_beispiel()[:1])
    await expect(anhang_zeilen(seite)).to_have_count(1)
    await expect(zahlung_zeilen(seite)).to_have_count(1)
    await expect(anhang_zeilen(seite).nth(0)).to_have_class(re.compile(r"\bgewaehlt\b"))
    await seite.keyboard.press("ArrowDown")  # #202: ↑ ↓ bleiben im Reiter „Anhänge“
    await expect(seite.locator("#anhang h2")).to_have_text("Beispiel Werkstatt GmbH")
    await seite.keyboard.press("Tab")  # #202: Tab wechselt zum Reiter „Zahlungen“
    await expect(seite.locator("#zahlung .dkopf")).to_have_text("Zahlung ohne Beleg")
    await expect(seite.locator("#zahlung h2")).to_have_text("−4,90 €")
    await expect(seite.locator("#anhang")).to_be_hidden()
    await expect(zahlung_zeilen(seite).nth(0)).to_be_focused()
    await expect(seite.locator("#anhaenge .gewaehlt")).to_have_count(1)
    sha = seite.m.sha("scan-auftrag-118.pdf")
    for taste in ("w", "a"):  # wirken nur bei einem gewählten Anhang
        await seite.keyboard.press(taste)
    await expect(anhang_zeilen(seite)).to_have_count(1)
    await expect(seite.locator("#frage")).to_be_hidden()
    await expect(seite.get_by_text("Weggelassen: scan-auftrag-118.pdf")).to_be_hidden()
    assert seite.m.zustand()["anhaenge"][sha]["stand"] == "offen"
    await seite.keyboard.press("ArrowDown")  # am Ende bleibt sie stehen
    await expect(zahlung_zeilen(seite).nth(0)).to_have_class(re.compile(r"\bgewaehlt\b"))
    await seite.keyboard.press("k")  # #202: auch nach oben bleibt sie im Reiter
    await expect(seite.locator("#zahlung h2")).to_have_text("−4,90 €")
    await expect(seite.locator("#anhang")).to_be_hidden()
    await seite.keyboard.press("Shift+Tab")
    await expect(seite.locator("#anhang h2")).to_have_text("Beispiel Werkstatt GmbH")
    await expect(seite.locator("#zahlung")).to_be_hidden()


async def test_84_ac11_enter_in_der_zahlung_oeffnet_nichts_und_kein_buchstabe_fuer_kein_beleg(anhaenge_seite):
    seite = await anhaenge_seite([], zahlungen=zahlungen_beispiel())
    await zahlung_zeilen(seite).nth(0).focus()
    n = len(seite.anfragen)
    await seite.keyboard.press("Enter")
    await seite.keyboard.press("o")
    await seite.keyboard.press("n")
    await seite.keyboard.press("Space")
    await expect(zahlung_zeilen(seite)).to_have_count(2)
    assert len(seite.anfragen) == n and len(seite.context.pages) == 1
    assert ohne_beleg_zeilen(seite) == []


async def test_84_ac12_schmal_erst_liste_dann_zahlung_allein_und_zurueck(anhaenge_seite):
    from conftest import zahlung

    lang_name = "Beispiel-Gesellschaft-fuer-sehr-lange-Namen-und-Zahlungen-mbH-" * 2
    seite = await anhaenge_seite([], groesse=HANDY, zahlungen=[
        zahlung("Z-LANG", tag_vor(30), -490, lang_name, "Verwendungszweck-" * 10)] + zahlungen_beispiel()[1:])
    liste, detail = seite.locator("#anhangListe"), seite.locator("#zahlung")
    await expect(zahlung_zeilen(seite)).to_have_count(2)
    await expect(detail).to_be_hidden()
    assert await seite.evaluate(KEIN_SEITLICHES_ROLLEN)
    await zahlung_zeilen(seite).nth(0).click()
    await expect(liste).to_be_hidden()
    await expect(detail.locator("h2")).to_have_text("−4,90 €")
    await expect(seite.locator("#anhang")).to_be_hidden()
    zurueck = detail.get_by_role("button", name="Zurück zur Liste")
    await expect(zurueck).to_be_visible()
    assert await seite.evaluate(KEIN_SEITLICHES_ROLLEN)
    for name in GRUENDE:
        kasten = await detail.get_by_role("radio", name=name, exact=True).locator("xpath=..").bounding_box()
        assert kasten["height"] >= 44, name
    assert (await kein_beleg_knopf(seite).bounding_box())["height"] >= 44
    await detail.get_by_role("radio", name="Anderer Grund", exact=True).check()
    assert await seite.evaluate(KEIN_SEITLICHES_ROLLEN)
    await zurueck.click()
    await expect(liste).to_be_visible()
    await expect(detail).to_be_hidden()


async def test_84_ac12_schmal_nach_kein_beleg_ist_die_liste_wieder_da(anhaenge_seite):
    seite = await anhaenge_seite([], groesse=HANDY, zahlungen=zahlungen_beispiel())
    await zahlung_zeilen(seite).nth(0).click()
    await seite.locator("#zahlung").get_by_role("radio", name="Bankgebühr", exact=True).check()
    await kein_beleg_knopf(seite).click()
    await expect(zahlung_zeilen(seite)).to_have_count(1)
    await expect(seite.get_by_text("Kein Beleg nötig: Beispielbank AG", exact=True)).to_be_visible()
    assert await seite.evaluate(KEIN_SEITLICHES_ROLLEN)


async def test_84_ac13_antwort_409_meldung_im_detail_zahlung_bleibt_gewaehlt(anhaenge_seite):
    frei = asyncio.Event()

    async def antworten(route):
        await frei.wait()
        await route.fulfill(status=409, content_type="application/json", body=json.dumps({"fehler": "lauf"}))

    async def vorher(seite):
        await seite.route("**/api/zahlungen/*/kein-beleg", antworten)

    seite = await anhaenge_seite([], vorher=vorher, zahlungen=zahlungen_beispiel())
    detail = seite.locator("#zahlung")
    await detail.get_by_role("radio", name="Bankgebühr", exact=True).check()
    async with seite.expect_request("**/api/zahlungen/Z-AUS/kein-beleg"):
        await kein_beleg_knopf(seite).click()
    await expect(kein_beleg_knopf(seite)).to_be_disabled()  # während der Anfrage gesperrt
    frei.set()
    await expect(detail.get_by_text(LAUF, exact=True)).to_be_visible()
    await expect(detail.locator("h2")).to_have_text("−4,90 €")
    await expect(zahlung_zeilen(seite)).to_have_count(2)
    await expect(zahlung_zeilen(seite).nth(0)).to_have_class(re.compile(r"\bgewaehlt\b"))
    await expect(seite.locator(ZAHL)).to_have_text("2")
    await expect(kein_beleg_knopf(seite)).to_be_enabled()
    await expect(detail.get_by_role("radio", name="Bankgebühr", exact=True)).to_be_checked()
    await expect(seite.get_by_role("button", name="Rückgängig", exact=True)).to_be_hidden()
    assert ohne_beleg_zeilen(seite) == []
    await zahlung_zeilen(seite).nth(1).click()  # wer die Zahlung wechselt, sieht die Meldung nicht mehr
    await expect(detail.get_by_text(LAUF, exact=True)).to_be_hidden()


async def test_84_ac13_echter_lauf_bei_belegter_datenbank(anhaenge_seite, monkeypatch):
    import sqlite3

    from belege import zuordnung

    monkeypatch.setattr(zuordnung, "WARTEN", 0.2)
    seite = await anhaenge_seite([], zahlungen=zahlungen_beispiel())
    sperre = sqlite3.connect(seite.m.bewegungen, isolation_level=None)
    sperre.execute("BEGIN IMMEDIATE")
    try:
        await seite.locator("#zahlung").get_by_role("radio", name="Bankgebühr", exact=True).check()
        await kein_beleg_knopf(seite).click()
        await expect(seite.locator("#zahlung").get_by_text(LAUF, exact=True)).to_be_visible()
    finally:
        sperre.execute("ROLLBACK")
        sperre.close()
    await kein_beleg_knopf(seite).click()
    await expect(zahlung_zeilen(seite)).to_have_count(1)
    await expect(seite.locator("#zahlung").get_by_text(LAUF, exact=True)).to_be_hidden()


async def test_84_ac13_404_laedt_die_liste_neu_und_netzfehler_mit_erneut_versuchen(anhaenge_seite):
    seite = await anhaenge_seite([], zahlungen=zahlungen_beispiel())
    await seite.locator("#zahlung").get_by_role("radio", name="Bankgebühr", exact=True).check()
    await seite.route("**/api/zahlungen/*/kein-beleg", lambda r: r.abort())
    await kein_beleg_knopf(seite).click()
    detail = seite.locator("#zahlung")
    await expect(detail.get_by_text("Keine Verbindung.", exact=True)).to_be_visible()
    nochmal = detail.get_by_role("button", name="Erneut versuchen")
    await expect(nochmal).to_be_visible()
    await expect(zahlung_zeilen(seite)).to_have_count(2)
    await seite.unroute("**/api/zahlungen/*/kein-beleg")
    await nochmal.click()
    await expect(zahlung_zeilen(seite)).to_have_count(1)
    assert ohne_beleg_zeilen(seite) == [("Z-AUS", "Bankgebühr")]
    # 404: die Zahlung ist schon weg (zugeordnet); die Liste wird neu geladen
    await seite.locator("#zahlung").get_by_role("radio", name="Bankgebühr", exact=True).check()
    vorher = len([a for a in seite.anfragen if a.endswith("/api/aufgaben")])
    await seite.route("**/api/zahlungen/*/kein-beleg", lambda r: r.fulfill(status=404, content_type="application/json",
                                                                          body=json.dumps({})))
    await kein_beleg_knopf(seite).click()
    for _ in range(100):
        if len([a for a in seite.anfragen if a.endswith("/api/aufgaben")]) > vorher:
            break
        await asyncio.sleep(0.05)
    assert len([a for a in seite.anfragen if a.endswith("/api/aufgaben")]) > vorher


async def test_84_ac13_ohne_anmeldung_401_zeigt_die_anmeldung(anhaenge_seite):
    seite = await anhaenge_seite([], zahlungen=zahlungen_beispiel())
    await seite.route("**/api/zahlungen/*/kein-beleg", lambda r: r.fulfill(status=401, content_type="application/json",
                                                                          body=json.dumps({})))
    await seite.locator("#zahlung").get_by_role("radio", name="Bankgebühr", exact=True).check()
    await kein_beleg_knopf(seite).click()
    await expect(seite.locator("h1")).to_have_text("Anmelden")


async def test_84_zahl_auch_beim_start_auf_belege_und_belege_liste_unveraendert(anhaenge_seite):
    seite = await anhaenge_seite(zahlungen=zahlungen_beispiel(), pfad="/#belege")
    await expect(seite.locator(ZAHL)).to_have_text("5")


@pytest.mark.parametrize("schema", ["hell", "dunkel"])
async def test_84_neue_flaechen_mindestens_4_5_kontrast(anhaenge_seite, schema):
    seite = await anhaenge_seite([], schema=schema, zahlungen=zahlungen_beispiel())
    detail = seite.locator("#zahlung")
    await detail.get_by_role("radio", name="Bankgebühr", exact=True).check()
    pruefen = [seite.locator(ZAHL), zahlung_zeilen(seite).nth(0).locator(".betrag"), zahlung_zeilen(seite).nth(0).locator("time"),
               zahlung_zeilen(seite).nth(0).locator(".txt span"), seite.locator("#zahlungKopf span"),
               detail.locator(".dkopf"), detail.locator(".dsub"), detail.get_by_text("Kein Beleg nötig?", exact=True),
               detail.get_by_text("Der Beleg kommt unverändert", exact=False), detail.locator(".wahl label").nth(0),
               detail.locator(".wahl label").nth(1), kein_beleg_knopf(seite),
               detail.get_by_text("Der Grund wird mit Datum gespeichert", exact=False)]
    for ort in pruefen:
        assert await ort.first.evaluate(KONTRAST) >= 4.5, (schema, str(ort))
    await kein_beleg_knopf(seite).click()
    leiste = seite.get_by_text("Kein Beleg nötig: Beispielbank AG", exact=True)
    await expect(leiste).to_be_visible()
    for ort in (leiste, seite.get_by_role("button", name="Rückgängig", exact=True)):
        assert await ort.first.evaluate(KONTRAST) >= 4.5, (schema, str(ort))
    await seite.route("**/api/zahlungen/*/kein-beleg", lambda r: r.fulfill(
        status=409, content_type="application/json", body=json.dumps({"fehler": "lauf"})))
    await detail.get_by_role("radio", name="Bankgebühr", exact=True).check()
    await kein_beleg_knopf(seite).click()
    meldung = detail.get_by_text(LAUF, exact=True)
    await expect(meldung).to_be_visible()
    assert await meldung.evaluate(KONTRAST) >= 4.5, schema


async def test_84_nichts_auf_dem_geraet_gespeichert(anhaenge_seite):
    seite = await anhaenge_seite([], helfer=True, zahlungen=zahlungen_beispiel())
    await expect(zahlung_zeilen(seite)).to_have_count(2)
    await seite.wait_for_load_state("networkidle")
    speicher = await seite.evaluate("JSON.stringify([Object.entries(localStorage), Object.entries(sessionStorage)])")
    assert "Beispielbank" not in speicher and "Z-AUS" not in speicher
    zwischen = await seite.evaluate("""async () => (await Promise.all((await caches.keys()).map(async k =>
        (await (await caches.open(k)).keys()).map(r => r.url)))).flat()""")
    assert not [u for u in zwischen if "/api/aufgaben" in u or "/api/zahlungen" in u]


DATENBANK = "Die Bankumsätze sind gerade nicht erreichbar. Versuche es später noch einmal."
NUR_LESEN = "Diese BuHa ist die Abnahme-Instanz: Hier wird nur gelesen."
UNERWARTET = "Das hat nicht geklappt. Lade die Seite neu und versuche es noch einmal."


async def test_99_ac1_waehrend_kein_beleg_laeuft_bleibt_die_auswahl_und_die_meldung_bei_der_zahlung(anhaenge_seite):
    frei = asyncio.Event()

    async def antworten(route):
        await frei.wait()
        await route.fulfill(status=409, content_type="application/json", body=json.dumps({"fehler": "lauf"}))

    async def vorher(seite):
        await seite.route("**/api/zahlungen/*/kein-beleg", antworten)

    seite = await anhaenge_seite([], vorher=vorher, zahlungen=zahlungen_beispiel())
    detail = seite.locator("#zahlung")
    await detail.get_by_role("radio", name="Bankgebühr", exact=True).check()
    async with seite.expect_request("**/api/zahlungen/Z-AUS/kein-beleg"):
        await kein_beleg_knopf(seite).click()
    await zahlung_zeilen(seite).nth(1).click()  # andere Zahlung, während die Anfrage läuft
    await zahlung_zeilen(seite).nth(0).focus()
    await seite.keyboard.press("ArrowDown")
    await expect(zahlung_zeilen(seite).nth(0)).to_have_class(re.compile(r"\bgewaehlt\b"))
    await expect(detail.locator("h2")).to_have_text("−4,90 €")
    frei.set()
    await expect(detail.get_by_text(LAUF, exact=True)).to_be_visible()
    await expect(detail.locator("h2")).to_have_text("−4,90 €")
    await expect(zahlung_zeilen(seite).nth(0)).to_have_class(re.compile(r"\bgewaehlt\b"))
    await zahlung_zeilen(seite).nth(1).click()  # danach wieder frei wählbar
    await expect(detail.locator("h2")).to_have_text("+2.500,00 €")


async def test_99_ac2_waehrend_archivieren_laeuft_bleibt_die_auswahl(anhaenge_seite):
    frei = asyncio.Event()

    async def antworten(route):
        await frei.wait()
        await route.fulfill(status=409, content_type="application/json", body=json.dumps({"fehler": "lauf"}))

    async def vorher(seite):
        await seite.route("**/api/aufgaben/*/archivieren", antworten)

    seite = await anhaenge_seite(__import__("conftest").anhaenge_standard(), vorher=vorher, zahlungen=zahlungen_beispiel())
    await expect(anhang_zeilen(seite).nth(0)).to_have_class(re.compile(r"\bgewaehlt\b"))
    async with seite.expect_request("**/api/aufgaben/*/archivieren"):
        await seite.locator("#ohneZahlung").click()  # #457: mit gefundener Zahlung ordnet der Hauptknopf zu, ohne Zahlung archiviert der Verweis
    await anhang_zeilen(seite).nth(1).click()
    await seite.locator("#reiterZahlungen").click()  # #202: auch der Reiter wechselt nicht, solange die Anfrage läuft
    await expect(seite.locator("#reiterAnhaenge")).to_have_attribute("aria-selected", "true")
    await expect(anhang_zeilen(seite).nth(0)).to_have_class(re.compile(r"\bgewaehlt\b"))
    await expect(seite.locator("#zahlung")).to_be_hidden()
    frei.set()
    await expect(seite.locator("#anhang").get_by_text(LAUF, exact=True)).to_be_visible()
    await expect(anhang_zeilen(seite).nth(0)).to_have_class(re.compile(r"\bgewaehlt\b"))


@pytest.mark.parametrize("status, fehler, satz", [
    (503, "datenbank", DATENBANK), (403, "nur-lesen", NUR_LESEN), (400, "grund", UNERWARTET)])
async def test_99_ac3_ac4_fehler_bei_kein_beleg_nennen_den_grund(anhaenge_seite, status, fehler, satz):
    async def vorher(seite):
        await seite.route("**/api/zahlungen/*/kein-beleg", lambda r: r.fulfill(
            status=status, content_type="application/json", body=json.dumps({"fehler": fehler})))

    seite = await anhaenge_seite([], vorher=vorher, zahlungen=zahlungen_beispiel())
    detail = seite.locator("#zahlung")
    await detail.get_by_role("radio", name="Bankgebühr", exact=True).check()
    await kein_beleg_knopf(seite).click()
    await expect(detail.get_by_text(satz, exact=True)).to_be_visible()
    await expect(detail.get_by_text("Keine Verbindung.", exact=True)).to_be_hidden()
    await expect(detail.get_by_role("button", name="Erneut versuchen")).to_be_hidden()
    await expect(zahlung_zeilen(seite)).to_have_count(2)


@pytest.mark.parametrize("status, fehler, satz", [
    (503, "datenbank", DATENBANK), (403, "nur-lesen", NUR_LESEN), (400, "x", UNERWARTET)])
async def test_99_ac5_rueckgaengig_nach_kein_beleg_nennt_den_grund(anhaenge_seite, status, fehler, satz):
    seite = await anhaenge_seite([], zahlungen=zahlungen_beispiel())
    await seite.locator("#zahlung").get_by_role("radio", name="Bankgebühr", exact=True).check()
    await kein_beleg_knopf(seite).click()
    await expect(zahlung_zeilen(seite)).to_have_count(1)
    await seite.route("**/api/zahlungen/*/zurueck", lambda r: r.fulfill(
        status=status, content_type="application/json", body=json.dumps({"fehler": fehler})))
    await seite.get_by_role("button", name="Rückgängig", exact=True).click()
    await expect(seite.get_by_text(satz, exact=True)).to_be_visible()
    await expect(seite.get_by_text("Keine Verbindung.", exact=True)).to_be_hidden()


# ==== #22: Buchungen prüfen (Prüfansicht mit Beleg links, ADR-0012; AC-6 bis AC-16) ===================================

def buchungen_beispiel():
    """Drei erfundene unsichere Buchungen, neueste zuerst: Hosting (zwei Firmennamen), Mobilfunk (neu), Baumarkt."""
    from conftest import buchung

    return [buchung("hosting-4471.pdf", datum="2026-12-18", rechnungsnummer="R-4471"),
            buchung("mobilfunk-12.pdf", lieferant=70102, datum="2026-12-15", betrag=3990, gruende=("Lieferant unbekannt",),
                    rechnungsnummer="M-12"),
            buchung("baumarkt.pdf", lieferant=70103, konto=4930, datum="2026-12-01", betrag=2380, rechnungsnummer="B-1")]


@pytest.fixture
async def pruef_seite(aiohttp_server, aiohttp_unused_port, browser_22, buha, merkliste):
    """`oeffnen(...)`: wie `anhaenge_seite`, dazu erfundene Vorschläge in daten/buchungen.sqlite samt Belegen im Archiv.
    `seite.m` ist die Merkliste, `seite.sha` Dateiname -> sha256, `seite.art` der Browser."""
    kontexte = []

    async def oeffnen(buchungen=None, groesse=BREIT, schema="hell", anhaenge=(), zahlungen=None, vorher=None):
        port = aiohttp_unused_port()
        m = merkliste(list(anhaenge))
        if zahlungen is not None:
            m.zahlungen(zahlungen)
        m.buchungen(buchungen_beispiel() if buchungen is None else buchungen)
        server = await aiohttp_server(dienst.app_bauen(buha.einstellungen(port), konfig=m.konfig, postfach=m.postfach),
                                      port=port)
        adresse = f"http://{server.host}:{server.port}"
        kontext = await browser_22.new_context(viewport={"width": groesse[0], "height": groesse[1]}, locale="de-DE",
                                               timezone_id="UTC", color_scheme="dark" if schema == "dunkel" else "light",
                                               service_workers="block")
        kontexte.append(kontext)
        await buha.anmelden_im_browser(kontext, adresse)
        seite = await kontext.new_page()
        seite.anfragen, seite.adresse, seite.m, seite.sha = [], adresse, m, m.buchung_sha
        seite.art = browser_22.browser_type.name
        seite.on("request", lambda a: seite.anfragen.append(a.method + " " + a.url))
        if vorher:
            await vorher(seite)
        await seite.goto(adresse + "/")
        return seite

    yield oeffnen
    for k in kontexte:
        await k.close()


def buchung_zeilen(seite):
    return seite.locator("#buchungZeilen .zeile")


def stimmt(seite):
    return seite.locator("#pruefen").get_by_role("button", name="Stimmt so", exact=True)


def entscheidungen(seite):
    import sqlite3

    db = sqlite3.connect(seite.m.buchungen_db)
    try:
        return db.execute("SELECT sha256, art, konto, gegenkonto, schluessel FROM entscheidung ORDER BY rowid").fetchall()
    finally:
        db.close()


def posts(seite):
    return [a for a in seite.anfragen if a.startswith("POST ") and a.endswith("/entscheiden")]


async def oeffne_pruefen(seite, nr=0):
    await buchung_zeilen(seite).nth(nr).click()
    await expect(seite.locator("#pruefen")).to_be_visible()


async def dargestellt(seite, pfad):
    """Bildschirmfoto der Belegfläche mit sichtbarem Inhalt: deutlich mehr Bildinformation als dieselbe Fläche leer."""
    flaeche, mit, ohne = seite.locator("#pruefFlaeche"), b"", b""
    for _ in range(60):
        mit = await flaeche.screenshot(path=str(pfad))
        await seite.evaluate("document.querySelector('#pruefFlaeche .vorschau').style.visibility = 'hidden'")
        ohne = await flaeche.screenshot()
        await seite.evaluate("document.querySelector('#pruefFlaeche .vorschau').style.visibility = ''")
        if len(mit) > 1.3 * len(ohne) + 2000:
            return
        await asyncio.sleep(0.25)
    raise AssertionError(f"Beleg nicht dargestellt ({len(mit)} gegen {len(ohne)} Bytes)")


def bild_png(breite=600, hoehe=1100):
    """Erfundener Bildbeleg ohne Abhängigkeit: weiß mit dunklen Querbalken (PNG)."""
    import struct
    import zlib

    import random

    zufall = random.Random(22)  # Körnung wie ein Scan: das Bildschirmfoto hat sichtbar Inhalt
    zeilen = b"".join(b"\x00" + (zufall.randbytes(3 * breite) if (y // 40) % 3 == 0 else b"\xff\xff\xff" * breite)
                      for y in range(hoehe))

    def teil(art, daten):
        return struct.pack(">I", len(daten)) + art + daten + struct.pack(">I", zlib.crc32(art + daten))

    return (b"\x89PNG\r\n\x1a\n" + teil(b"IHDR", struct.pack(">IIBBBBB", breite, hoehe, 8, 2, 0, 0, 0))
            + teil(b"IDAT", zlib.compress(zeilen)) + teil(b"IEND", b""))


def zwei_seiten_pdf():
    import io

    from pypdf import PdfWriter

    from conftest import text_pdf

    w = PdfWriter()
    for zeilen in (["MUSTER - kein echter Beleg", "Beispiel Hosting GmbH", "Seite 1 von 2"] + ["Leistung 10,00 EUR"] * 30,
                   ["Seite 2 von 2", "Gesamt 119,00 EUR"]):
        w.append(io.BytesIO(text_pdf(zeilen)))
    buf = io.BytesIO()
    w.write(buf)
    return buf.getvalue()


def bild_buchung(name="quittung.png", **kw):
    from conftest import buchung

    return buchung(name, daten=bild_png(), format="bild", mime="image/png", **kw)


# ---- #22 AC-6 --------------------------------------------------------------------------------------------------

async def test_22_ac6_gruppe_unter_zahlungen_mit_zeilen_und_zahl(pruef_seite):
    anhaenge = [a for a in __import__("conftest").anhaenge_standard() if a["dateiname"] == "scan-auftrag-118.pdf"]
    seite = await pruef_seite(anhaenge=anhaenge, zahlungen=zahlungen_beispiel())
    await expect(seite.locator(ZAHL)).to_have_text("6")
    await seite.locator("#reiterZahlungen").click()  # #202: Buchungen stehen im Reiter „Zahlungen“
    kopf = seite.locator("#buchungKopf")
    await expect(kopf.locator("b")).to_have_text("Buchungen zum Prüfen")
    await expect(kopf.locator("span")).to_have_text("3 Buchungen")
    zeilen = buchung_zeilen(seite)
    await expect(zeilen).to_have_count(3)
    await expect(zeilen.locator(".txt b")).to_have_text(["Beispiel Hosting GmbH", "Beispiel Mobilfunk AG", "Beispiel Baumarkt KG"])
    await expect(zeilen.locator(".vorschlag")).to_have_text(["Vorschlag: Telefon und Internet", "Vorschlag: Telefon und Internet",
                                                             "Vorschlag: Bürobedarf"])
    await expect(zeilen.locator("time")).to_have_text(["18.12.", "15.12.", "01.12."])
    await expect(zeilen.locator(".betrag")).to_have_text(["119,00 €", "39,90 €", "23,80 €"])
    zahlung_box, kopf_box = await seite.locator("#zahlungZeilen").bounding_box(), await kopf.bounding_box()
    assert kopf_box["y"] >= zahlung_box["y"] + zahlung_box["height"] - 1
    assert await seite.evaluate(KEIN_SEITLICHES_ROLLEN)
    await expect(seite.locator("#pruefen")).to_be_hidden()


async def test_22_ac6_eine_buchung_heisst_1_buchung_ohne_keine_gruppe(pruef_seite):
    seite = await pruef_seite(buchungen_beispiel()[:1])
    await expect(seite.locator("#buchungKopf span")).to_have_text("1 Buchung")
    await expect(seite.locator(ZAHL)).to_have_text("1")
    seite = await pruef_seite([])
    await expect(seite.get_by_text("Alles erledigt", exact=True)).to_be_visible()
    await expect(seite.locator("#buchungGruppe")).to_be_hidden()


# ---- #22 AC-7 --------------------------------------------------------------------------------------------------

async def test_22_ac7_klick_oeffnet_pruefansicht_mit_beleg_und_vorschlag(pruef_seite, tmp_path):
    seite = await pruef_seite()
    await oeffne_pruefen(seite)
    p, sha = seite.locator("#pruefen"), seite.sha["hosting-4471.pdf"]
    await expect(seite.locator("#anhaenge")).to_be_hidden()
    await expect(p.locator("#pruefStand")).to_have_text("1 von 3")
    await expect(p.get_by_role("button", name="‹ Aufgaben", exact=True)).to_be_visible()
    await expect(p.get_by_text("Buchungen zum Prüfen", exact=True)).to_be_visible()
    await expect(p.locator("#pruefDatei")).to_have_text("hosting-4471.pdf")
    await expect(p.get_by_role("link", name="In neuem Fenster öffnen")).to_have_attribute("href", f"/api/belege/{sha}/datei")
    await expect(p.get_by_text("Buchung zum Prüfen", exact=True)).to_be_visible()
    await expect(p.locator("#pruefBetrag")).to_have_text("119,00 €")
    await expect(p.locator("#pruefSub")).to_have_text("Beispiel Hosting GmbH · 18.12.2026")
    await expect(p.get_by_text("Wie sicher", exact=True)).to_be_visible()
    await expect(p.locator("#pruefGrund")).to_have_text("Zwei Firmennamen im Beleg")
    await expect(p.get_by_text("Vorschlag des Programms", exact=True)).to_be_visible()
    for feld, wert, text in [("Lieferant", "70101", "Beispiel Hosting GmbH"), ("Konto", "4920", "Telefon und Internet"),
                             ("Steuer", "k401", "19 % Vorsteuer")]:
        auswahl = p.get_by_label(feld, exact=True)
        await expect(auswahl).to_have_value(wert)
        assert await auswahl.evaluate("s => s.selectedOptions[0].textContent") == text
    await expect(stimmt(seite)).to_be_enabled()
    await expect(p.get_by_text("Änderst du etwas, merkt sich das Programm das: Es gilt ab jetzt für alle Belege von "
                               "Beispiel Hosting GmbH.", exact=True)).to_be_visible()
    vorschau = p.locator("#pruefFlaeche .vorschau")
    await expect(vorschau).to_be_visible()
    await expect(vorschau).to_have_attribute("src", f"/api/belege/{sha}/datei#view=FitH")
    breite = await seite.locator("#pruefFlaeche").evaluate("f => f.clientWidth")
    assert abs((await vorschau.bounding_box())["width"] - breite) <= 2
    links, rechts = await p.locator("#pruefFlaeche").bounding_box(), await stimmt(seite).bounding_box()
    assert links["x"] + links["width"] <= rechts["x"]  # Beleg links, Vorschlag rechts
    if seite.art == "chromium":  # WebKit von Playwright zeigt keine PDFs (siehe browser_22)
        await dargestellt(seite, tmp_path / "pdf-vorschau.png")


async def test_22_ac7_bildbeleg_wird_dargestellt(pruef_seite, tmp_path):
    seite = await pruef_seite([bild_buchung()])
    await oeffne_pruefen(seite)
    await expect(seite.locator("#pruefFlaeche img.vorschau")).to_be_visible()
    await dargestellt(seite, tmp_path / "bild-vorschau.png")


# ---- #22 AC-8, AC-9 --------------------------------------------------------------------------------------------

async def test_22_ac8_stimmt_so_speichert_und_zeigt_die_naechste_bis_alle_geprueft(pruef_seite):
    seite = await pruef_seite()
    await oeffne_pruefen(seite)
    p, stand = seite.locator("#pruefen"), seite.locator("#pruefStand")
    await expect(stand).to_have_text("1 von 3")
    await stimmt(seite).click()
    await expect(stand).to_have_text("1 von 2")
    await expect(p.locator("#pruefDatei")).to_have_text("mobilfunk-12.pdf")
    await expect(p.locator("#pruefFlaeche .vorschau")).to_have_attribute("src", f"/api/belege/{seite.sha['mobilfunk-12.pdf']}/datei#view=FitH")
    assert entscheidungen(seite) == [(seite.sha["hosting-4471.pdf"], "bestaetigt", 70101, 4920, "401")]
    await expect(seite.get_by_text("Gemerkt:", exact=False)).to_be_hidden()
    await stimmt(seite).click()
    await expect(stand).to_have_text("1 von 1")
    await stimmt(seite).click()
    await expect(p).to_be_hidden()
    await expect(seite.get_by_text("Alle Buchungen geprüft.", exact=True)).to_be_visible()
    await expect(seite.locator("#buchungGruppe")).to_be_hidden()
    await expect(seite.locator(ZAHL)).to_be_hidden()
    assert [e[1] for e in entscheidungen(seite)] == ["bestaetigt"] * 3 and len(posts(seite)) == 3


async def test_22_ac9_geaendertes_konto_wird_zur_regel(pruef_seite):
    seite = await pruef_seite()
    await oeffne_pruefen(seite)
    await seite.locator("#pruefen").get_by_label("Konto", exact=True).select_option(label="Software und Lizenzen")
    await stimmt(seite).click()
    await expect(seite.get_by_text("Gemerkt: gilt ab jetzt für alle Belege von Beispiel Hosting GmbH.", exact=True)).to_be_visible()
    await expect(seite.locator("#pruefStand")).to_have_text("1 von 2")
    sha = seite.sha["hosting-4471.pdf"]
    assert entscheidungen(seite) == [(sha, "geaendert", 70101, 4964, "401")]
    import sqlite3

    db = sqlite3.connect(seite.m.buchungen_db)
    assert db.execute("SELECT konto, gegenkonto, schluessel, sha256 FROM regel").fetchall() == [(70101, 4964, "401", sha)]
    db.close()


async def test_22_ac9_hinweis_nennt_den_gewaehlten_lieferanten(pruef_seite):
    seite = await pruef_seite()
    await oeffne_pruefen(seite)
    await seite.locator("#pruefen").get_by_label("Lieferant", exact=True).select_option(label="Beispiel Baumarkt KG")
    await expect(seite.get_by_text("Es gilt ab jetzt für alle Belege von Beispiel Baumarkt KG.", exact=False)).to_be_visible()


# ---- #22 AC-10, AC-11 ------------------------------------------------------------------------------------------

async def test_22_ac10_mehrere_steuersaetze_kasten_statt_auswahl(pruef_seite):
    """Bei „mehrere“ ohne bekannten Betrag bleibt es wie vor #3: Kasten mit Hinweis statt Steuer-Auswahl (mit Betrag: #3b)."""
    from conftest import buchung

    seite = await pruef_seite([{**buchung("feinkost.pdf", lieferant=70104, konto=4650, schluessel="mehrere", saetze=("7", "19"),
                                          gruende=("Beleg hat mehrere Steuersätze",)), "betrag": None}])
    await oeffne_pruefen(seite)
    p = seite.locator("#pruefen")
    await expect(p.locator("#pruefFlaeche .vorschau")).to_be_visible()
    await expect(p.get_by_label("Steuer", exact=True)).to_be_hidden()
    await expect(p.locator("#aufteilen")).to_be_hidden()
    kasten = p.locator("#mehrere")
    await expect(kasten).to_be_visible()
    await expect(kasten.get_by_text("7 % und 19 % Vorsteuer", exact=True)).to_be_visible()
    await expect(kasten.get_by_text("Das Aufteilen auf beide Steuersätze kommt in einem späteren Schritt.", exact=True)).to_be_visible()
    assert await kasten.evaluate("k => getComputedStyle(k).borderTopStyle") == "dashed"
    await expect(p.get_by_text("„Stimmt so“ bestätigt Lieferant und Konto. Der Beleg bleibt für das Aufteilen vorgemerkt.",
                               exact=True)).to_be_visible()
    await stimmt(seite).click()
    await expect(seite.get_by_text("Alle Buchungen geprüft.", exact=True)).to_be_visible()
    assert entscheidungen(seite) == [(seite.sha["feinkost.pdf"], "bestaetigt", 70104, 4650, None)]


async def test_22_ac11_e_rechnung_ohne_pdf_zeigt_ihre_angaben(pruef_seite, ubl_xml):
    from conftest import buchung

    seite = await pruef_seite([buchung("e-rechnung.xml", daten=ubl_xml, format="e-rechnung-xml", mime="application/xml",
                                       rechnungsnummer="4711", datum="2026-12-07", betrag=2380)])
    await oeffne_pruefen(seite)
    p = seite.locator("#pruefen")
    await expect(p.get_by_text("E-Rechnung ohne Bild – das sind ihre Angaben", exact=True)).to_be_visible()
    angaben = await p.evaluate("p => [...p.querySelectorAll('#pruefFlaeche dl div')].map(d => "
                               "[d.querySelector('dt').textContent, d.querySelector('dd').textContent])")
    assert angaben == [["Aussteller", "Beispiel Hosting GmbH"], ["Rechnungsnummer", "4711"], ["Datum", "07.12.2026"],
                       ["Steuer", "19 % Vorsteuer"], ["Brutto", "23,80 €"]]
    await expect(p.locator("#pruefFlaeche .vorschau")).to_have_count(0)
    await expect(p.locator("#zoom")).to_be_hidden()
    await stimmt(seite).click()
    await expect(seite.get_by_text("Alle Buchungen geprüft.", exact=True)).to_be_visible()
    assert len(entscheidungen(seite)) == 1


async def test_22_ac11_archiv_liefert_nicht_meldung_und_stimmt_so_geht(pruef_seite):
    seite = await pruef_seite()
    await seite.route("**/api/belege/*/datei", lambda r: r.fulfill(status=503, content_type="application/json",
                                                                 body=json.dumps({"fehler": "archiv"})))
    await oeffne_pruefen(seite)
    p = seite.locator("#pruefen")
    await expect(p.get_by_text("Der Beleg lässt sich gerade nicht laden.", exact=True)).to_be_visible()
    await expect(p.locator("#zoom")).to_be_hidden()
    await expect(p.locator("#pruefFlaeche .vorschau")).to_have_count(0)
    await stimmt(seite).click()
    await expect(seite.locator("#pruefStand")).to_have_text("1 von 2")
    assert len(entscheidungen(seite)) == 1


# ---- #22 AC-12 -------------------------------------------------------------------------------------------------

async def test_22_ac12_doppelklick_schickt_eine_anfrage(pruef_seite):
    seite = await pruef_seite()
    await oeffne_pruefen(seite)
    await seite.evaluate("() => { const b = document.querySelector('#stimmt'); b.click(); b.click(); b.click(); }")
    await expect(seite.locator("#pruefStand")).to_have_text("1 von 2")
    await seite.wait_for_load_state("networkidle")
    assert len(posts(seite)) == 1 and len(entscheidungen(seite)) == 1


async def test_22_ac12_mehrfaches_enter_schickt_eine_anfrage(pruef_seite):
    seite = await pruef_seite()
    await oeffne_pruefen(seite)

    async def langsam(route):
        await asyncio.sleep(0.6)
        await route.continue_()

    await seite.route("**/entscheiden", langsam)
    await stimmt(seite).focus()
    for _ in range(3):
        await seite.keyboard.press("Enter")
    await expect(seite.locator("#pruefStand")).to_have_text("1 von 2")
    await asyncio.sleep(0.8)
    assert len(posts(seite)) == 1 and len(entscheidungen(seite)) == 1


async def test_22_ac12_fehler_beim_speichern_buchung_bleibt_gewaehlt(pruef_seite):
    seite = await pruef_seite()
    await oeffne_pruefen(seite)
    await seite.route("**/entscheiden", lambda r: r.fulfill(status=500, body="kaputt"))
    await stimmt(seite).click()
    await expect(seite.get_by_text("Das hat nicht geklappt. Bitte noch einmal versuchen.", exact=True)).to_be_visible()
    await expect(seite.locator("#pruefStand")).to_have_text("1 von 3")
    await expect(seite.locator("#pruefDatei")).to_have_text("hosting-4471.pdf")
    await expect(stimmt(seite)).to_be_enabled()
    assert entscheidungen(seite) == []
    await seite.unroute("**/entscheiden")
    await stimmt(seite).click()
    await expect(seite.locator("#pruefStand")).to_have_text("1 von 2")
    await expect(seite.get_by_text("Das hat nicht geklappt. Bitte noch einmal versuchen.", exact=True)).to_be_hidden()


# ---- #22 AC-13 -------------------------------------------------------------------------------------------------

async def tab_bis(seite, auswahl, rueckwaerts=False):
    """Tab (WebKit wie Safari: Alt+Tab erreicht auch Knöpfe) bis `auswahl` den Fokus hat.

    Nach jedem Tab wartet die Hilfe, bis der Fokus wieder auf einem Element liegt: Lädt der PDF-Betrachter
    gerade, hängt der Fokus kurz an `body`, und ein sofort folgender Tab übersprang sonst ein Element (#121).
    """
    taste = ("Shift+" if rueckwaerts else "") + ("Alt+Tab" if seite.art == "webkit" else "Tab")
    weg = []
    for _ in range(40):
        wer = await seite.evaluate("() => { const a = document.activeElement; return a ? (a.id || a.tagName) : 'null'; }")
        weg.append(wer)
        if await seite.evaluate("s => !!document.activeElement && document.activeElement.matches(s)", auswahl):
            return
        await seite.keyboard.press(taste)
        with contextlib.suppress(PlaywrightTimeoutError):
            await seite.wait_for_function("() => document.activeElement && document.activeElement !== document.body",
                                          timeout=500)
    raise AssertionError("per Tab nicht erreichbar: " + auswahl + " (Fokusweg: " + " ".join(weg) + ")")


async def test_22_ac13_pfeile_und_zurueck_ohne_entscheidung_per_tastatur(pruef_seite):
    seite = await pruef_seite()
    await expect(buchung_zeilen(seite)).to_have_count(3)
    await buchung_zeilen(seite).nth(0).focus()
    await seite.keyboard.press("Enter")
    stand = seite.locator("#pruefStand")
    await expect(stand).to_have_text("1 von 3")
    await expect(seite.get_by_role("button", name="Vorige Buchung")).to_be_disabled()
    await tab_bis(seite, "#pruefNach")
    await seite.keyboard.press("Enter")
    await expect(stand).to_have_text("2 von 3")
    await expect(seite.locator("#pruefDatei")).to_have_text("mobilfunk-12.pdf")
    await seite.keyboard.press("Enter")
    await expect(stand).to_have_text("3 von 3")
    await expect(seite.get_by_role("button", name="Nächste Buchung")).to_be_disabled()
    await tab_bis(seite, "#pruefVor", rueckwaerts=True)
    await seite.keyboard.press("Enter")
    await expect(stand).to_have_text("2 von 3")
    await expect(seite.locator("#zoom")).to_be_visible()  # die Zoomleiste erscheint erst nach der Antwort auf HEAD
    for ziel in ("#wahlLieferant", "#wahlKonto", "#wahlSteuer", "#stimmt", "#zoomEin", "#zoomBreit", "#pruefOeffnen"):
        await tab_bis(seite, ziel)
    await tab_bis(seite, "#pruefZurueck", rueckwaerts=True)
    await seite.keyboard.press("Enter")
    await expect(seite.locator("#pruefen")).to_be_hidden()
    await expect(buchung_zeilen(seite)).to_have_count(3)
    assert entscheidungen(seite) == [] and posts(seite) == []


async def test_22_ac13_pfeile_mit_der_maus(pruef_seite):
    seite = await pruef_seite()
    await oeffne_pruefen(seite, 1)
    await expect(seite.locator("#pruefStand")).to_have_text("2 von 3")
    await seite.get_by_role("button", name="Vorige Buchung").click()
    await expect(seite.locator("#pruefStand")).to_have_text("1 von 3")
    await seite.get_by_role("button", name="‹ Aufgaben", exact=True).click()
    await expect(buchung_zeilen(seite)).to_have_count(3)
    assert entscheidungen(seite) == []


# ---- #22 AC-14 -------------------------------------------------------------------------------------------------

async def test_22_ac14_schmal_beleg_ueber_dem_vorschlag(pruef_seite):
    seite = await pruef_seite(groesse=HANDY)
    await oeffne_pruefen(seite)
    flaeche, kasten = await seite.locator("#pruefFlaeche").bounding_box(), await seite.locator("#pruefKasten").bounding_box()
    assert flaeche["y"] + flaeche["height"] <= kasten["y"]
    assert await seite.evaluate(KEIN_SEITLICHES_ROLLEN)
    for ort in ("#pruefFlaeche", "#pruefKasten", "#stimmt", ".pkopf"):
        box = await seite.locator(ort).bounding_box()
        assert box["x"] >= 0 and box["x"] + box["width"] <= HANDY[0], ort
    await stimmt(seite).click()
    await expect(seite.locator("#pruefStand")).to_have_text("1 von 2")


# ---- #22 AC-15 -------------------------------------------------------------------------------------------------

async def test_22_ac15_stufe_mit_drei_punkten_in_worten_und_als_text(pruef_seite, tmp_path):
    seite = await pruef_seite(buchungen_beispiel()[:2])
    zeilen = buchung_zeilen(seite)
    await expect(zeilen).to_have_count(2)
    await expect(zeilen.locator(".stufe")).to_have_text(["Unsicher", "Unsicher"])
    await expect(zeilen.locator(".stufegrund")).to_have_text(["Zwei Firmennamen im Beleg", "Neuer Lieferant"])
    await expect(zeilen.get_by_role("img", name="Unsicher", exact=True)).to_have_count(2)
    for i in range(2):
        await expect(zeilen.nth(i).locator(".pt")).to_have_count(3)
        await expect(zeilen.nth(i).locator(".pt.an")).to_have_count(1)
    await seite.evaluate("document.documentElement.style.filter = 'grayscale(1)'")
    await seite.screenshot(path=str(tmp_path / "liste-grau.png"))
    voll, leer = [await zeilen.nth(0).locator(".pt").nth(i).evaluate("u => getComputedStyle(u).backgroundColor") for i in (0, 1)]
    assert voll != leer and leer in ("rgba(0, 0, 0, 0)", "transparent")  # gefüllt gegen hohl, nicht nur Farbe
    await seite.evaluate("document.documentElement.style.filter = ''")
    for nr, grund in ((0, "Zwei Firmennamen im Beleg"), (1, "Neuer Lieferant")):
        await oeffne_pruefen(seite, nr)
        box = seite.locator("#pruefen .sicher-box")
        await expect(box.get_by_text("Wie sicher", exact=True)).to_be_visible()
        await expect(box.locator(".stufe")).to_have_text("Unsicher")
        await expect(box.get_by_role("img", name="Unsicher", exact=True)).to_have_count(1)
        await expect(box.locator(".pt.an")).to_have_count(1)
        await expect(box.locator("#pruefGrund")).to_have_text(grund)
        await seite.get_by_role("button", name="‹ Aufgaben", exact=True).click()
        await expect(zeilen).to_have_count(2)


# ---- #22 AC-16 -------------------------------------------------------------------------------------------------

async def boxen(seite):
    return [await seite.locator(o).bounding_box() for o in ("#pruefStand", "#stimmt", "#pruefKasten")]


@pytest.mark.parametrize("art", ["pdf", "bild"])
async def test_22_ac16_zoom_vergroessert_in_der_linken_spalte(pruef_seite, tmp_path, art):
    from conftest import buchung

    erste = bild_buchung() if art == "bild" else buchung("zwei-seiten.pdf", daten=zwei_seiten_pdf(), datum="2026-12-19")
    seite = await pruef_seite([erste, buchungen_beispiel()[2]])
    await oeffne_pruefen(seite)
    p, wert = seite.locator("#pruefen"), seite.locator("#zoomWert")
    vorschau, flaeche = p.locator("#pruefFlaeche .vorschau"), p.locator("#pruefFlaeche")
    await expect(vorschau).to_be_visible()
    await expect(wert).to_have_text("100 %")
    ein, aus = p.get_by_role("button", name="Vergrößern", exact=True), p.get_by_role("button", name="Verkleinern", exact=True)
    breit = p.get_by_role("button", name="Ganze Breite", exact=True)
    vorher, b100 = await boxen(seite), (await vorschau.bounding_box())["width"]
    await ein.focus()
    await seite.keyboard.press("Enter")
    await seite.keyboard.press("Enter")
    await expect(wert).to_have_text("150 %")
    innen = await flaeche.evaluate("f => f.clientWidth")
    b150 = (await vorschau.bounding_box())["width"]
    assert abs(b150 - 1.5 * innen) <= 2 and b150 > 1.4 * b100
    assert await flaeche.evaluate("f => f.scrollWidth > f.clientWidth && f.scrollHeight > f.clientHeight")
    unten = await flaeche.evaluate("f => { f.scrollTop = f.scrollHeight; f.scrollLeft = f.scrollWidth; return f.scrollTop; }")
    assert unten > 0
    await flaeche.screenshot(path=str(tmp_path / f"zoom-150-{art}.png"))
    assert await boxen(seite) == vorher  # Vorschlag, „n von m“ und „Stimmt so“ bleiben stehen
    assert await seite.evaluate(KEIN_SEITLICHES_ROLLEN)
    for erwartet in ("125 %", "100 %", "75 %", "50 %"):
        await aus.click()
        await expect(wert).to_have_text(erwartet)
    await expect(aus).to_be_disabled()
    await breit.click()
    await expect(wert).to_have_text("100 %")
    await ein.click()
    await expect(wert).to_have_text("125 %")
    await stimmt(seite).click()
    await expect(seite.locator("#pruefStand")).to_have_text("1 von 1")
    await expect(wert).to_have_text("100 %")
    assert abs((await vorschau.bounding_box())["width"] - await flaeche.evaluate("f => f.clientWidth")) <= 2


def png_pixel(daten):
    """Bildschirmfoto (PNG, 8 Bit, RGB/RGBA) ohne Abhängigkeit dekodieren: (breite, hoehe, zeilen mit Grauwerten)."""
    import struct
    import zlib

    pos, idat, breite, hoehe, farbe = 8, b"", 0, 0, 2
    while pos < len(daten):
        laenge, art = struct.unpack(">I4s", daten[pos:pos + 8])
        inhalt = daten[pos + 8:pos + 8 + laenge]
        if art == b"IHDR":
            breite, hoehe, _, farbe = struct.unpack(">IIBB", inhalt[:10])
        elif art == b"IDAT":
            idat += inhalt
        pos += 12 + laenge
    bpp = 4 if farbe == 6 else 3
    roh, stride, vorige, zeilen = zlib.decompress(idat), breite * bpp, bytearray(breite * bpp), []
    for y in range(hoehe):
        f, z = roh[y * (stride + 1)], bytearray(roh[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        for i in range(stride):
            a = z[i - bpp] if i >= bpp else 0
            b, c = vorige[i], (vorige[i - bpp] if i >= bpp else 0)
            if f == 1:
                z[i] = (z[i] + a) & 255
            elif f == 2:
                z[i] = (z[i] + b) & 255
            elif f == 3:
                z[i] = (z[i] + (a + b) // 2) & 255
            elif f == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                z[i] = (z[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        zeilen.append([(z[x] + z[x + 1] + z[x + 2]) // 3 for x in range(0, stride, bpp)])
        vorige = z
    return breite, hoehe, zeilen


def schrifthoehe(daten):
    """Mittlere Höhe der Textzeilen auf der weißen Seite: Folgen von Zeilen mit dunklen Bildpunkten neben viel Weiß."""
    breite, _, zeilen = png_pixel(daten)
    hoehen, lauf = [], 0
    for z in zeilen:
        weiss, dunkel = sum(1 for g in z if g > 235), sum(1 for g in z if g < 110)
        if weiss > 0.15 * breite and 0 < dunkel < weiss:
            lauf += 1
        elif lauf:
            hoehen.append(lauf)
            lauf = 0
    hoehen = sorted(h for h in hoehen if h > 1)
    return hoehen[len(hoehen) // 2] if hoehen else 0


async def gemessene_schrift(seite, flaeche, mindestens=0.0):
    """Wartet, bis der PDF-Betrachter Text zeigt (und, falls verlangt, groß genug); liefert die letzte Messung.
    Gemessen wird nur der Streifen der Seite (52 bis 90 % der Breite), nicht die Vorschaubilder links und nicht der
    dunkle Rand rechts im Betrachter (#165)."""
    h = 0
    for _ in range(40):
        await asyncio.sleep(0.25)
        b = await flaeche.bounding_box()
        h = schrifthoehe(await seite.screenshot(clip={"x": b["x"] + b["width"] * .52, "y": b["y"],
                                                      "width": b["width"] * .38, "height": b["height"]}))
        if h and h >= mindestens:
            break
    return h


async def test_22_ac16_pdf_zoom_vergroessert_den_belegtext(pruef_seite):
    """Befund aus dem Durchlauf: Zoom darf nicht nur den Rahmen vergrößern, der PDF-Text selbst muss größer werden."""
    from conftest import buchung

    seite = await pruef_seite([buchung("zwei-seiten.pdf", daten=zwei_seiten_pdf(), datum="2026-12-19")])
    if seite.art != "chromium":
        pytest.skip("WebKit von Playwright zeigt keine PDFs (siehe browser_22)")
    await oeffne_pruefen(seite)
    p, flaeche = seite.locator("#pruefen"), seite.locator("#pruefFlaeche")
    await expect(p.locator("#zoomWert")).to_have_text("100 %")
    vorher = await gemessene_schrift(seite, flaeche)
    assert vorher > 0, "kein Belegtext im Bildschirmfoto"
    ein = p.get_by_role("button", name="Vergrößern", exact=True)
    await ein.click()
    await ein.click()
    await expect(p.locator("#zoomWert")).to_have_text("150 %")
    nachher = await gemessene_schrift(seite, flaeche, 1.3 * vorher)
    assert nachher >= 1.3 * vorher, f"Text nicht größer: {vorher} -> {nachher} Bildpunkte Zeilenhöhe"


# ---- #22: die Zahl an „Aufgaben“ zählt die Buchungen auch nach dem Entscheiden mit ------------------------------

@pytest.mark.parametrize("was", ["anhang", "zahlung"])
async def test_22_zahl_zaehlt_buchungen_nach_entscheiden_waehrend_ansichtswechsel(pruef_seite, was):
    anhaenge = [a for a in __import__("conftest").anhaenge_standard() if a["dateiname"] == "scan-auftrag-118.pdf"]
    seite = await pruef_seite(anhaenge=anhaenge, zahlungen=zahlungen_beispiel())
    await expect(seite.locator(ZAHL)).to_have_text("6")

    async def langsam(route):
        await asyncio.sleep(0.8)
        await route.continue_()

    if was == "anhang":
        await seite.route("**/weglassen", langsam)
        await seite.locator("#weglassen").click()
    else:
        await zahlung_waehlen(seite, 0)
        await seite.route("**/kein-beleg", langsam)
        await seite.locator("#zahlung").get_by_role("radio", name="Bankgebühr", exact=True).check()
        await kein_beleg_knopf(seite).click()
    await seite.locator("#navBelege").click()  # Ansicht wechselt, während die Anfrage läuft
    await expect(seite.locator(ZAHL)).to_have_text("5")  # 3 Buchungen zählen weiter mit


# ==== #85: Beleg nachreichen (AC-8 bis AC-10) ======================================================================

def nachreichen_kasten(seite):
    return seite.locator("#zahlung .nachreichen")


def ablegen_knopf(seite):
    return seite.locator("#zahlung").get_by_role("button", name="Beleg ablegen", exact=True)


def zuordnung_zeilen(seite):
    import sqlite3

    db = sqlite3.connect(seite.m.bewegungen)
    try:
        return db.execute("SELECT finom_id, regel FROM zuordnung ORDER BY 1").fetchall()
    except sqlite3.OperationalError:
        return []
    finally:
        db.close()


async def datei_waehlen(seite, name="rechnung-dezember.pdf", daten=None, mime="application/pdf"):
    from conftest import pdf

    daten = pdf(text="Erfundene Rechnung") if daten is None else daten
    # #118: Erst wenn die Zahlung gezeigt ist, gehört die Wahl zu ihr; vorher leert das Zeigen sie wieder.
    await expect(seite.locator("#zahlung")).to_be_visible()
    await seite.locator("#zahlung input[type=file]").set_input_files({"name": name, "mimeType": mime, "buffer": daten})
    return daten


async def test_85_ac8_kasten_datei_waehlen_ablegen_zahlung_verschwindet(anhaenge_seite):
    import hashlib

    seite = await anhaenge_seite([], zahlungen=zahlungen_beispiel())
    kasten = nachreichen_kasten(seite)
    await expect(kasten.get_by_text("Beleg nachreichen", exact=True)).to_be_visible()
    await expect(kasten.get_by_text("Datei hierher ziehen", exact=True)).to_be_visible()
    await expect(kasten.get_by_text("PDF, Foto oder E-Rechnung", exact=True)).to_be_visible()
    await expect(kasten.get_by_text("Datei auswählen", exact=True)).to_be_visible()
    await expect(kasten.get_by_text("Der Beleg kommt unverändert ins Archiv und gehört dann zu dieser Zahlung.",
                                    exact=True)).to_be_visible()
    await expect(ablegen_knopf(seite)).to_be_hidden()
    # Der Kasten steht über „Kein Beleg nötig?“.
    oben = await kasten.bounding_box()
    unten = await seite.locator("#zahlung").get_by_text("Kein Beleg nötig?", exact=True).bounding_box()
    assert oben["y"] + oben["height"] <= unten["y"]
    daten = await datei_waehlen(seite)
    await expect(kasten.get_by_text("rechnung-dezember.pdf", exact=True)).to_be_visible()
    await expect(kasten.get_by_text(re.compile(r"^PDF · \d+(,\d)? KB$"))).to_be_visible()
    await expect(kasten.get_by_role("button", name="Andere Datei", exact=True)).to_be_visible()
    await expect(kasten.get_by_text("Abgelegte Belege bleiben für immer im Archiv. Prüfe, ob es die richtige Datei ist.",
                                    exact=True)).to_be_visible()
    await ablegen_knopf(seite).click()
    await expect(zahlung_zeilen(seite)).to_have_count(1)
    await expect(seite.locator("#zahlung h2")).to_have_text("+2.500,00 €")  # die nächste ist gewählt
    await expect(seite.get_by_text("Beleg abgelegt: rechnung-dezember.pdf", exact=True)).to_be_visible()
    await expect(seite.get_by_role("button", name="Rückgängig", exact=True)).to_be_hidden()
    await expect(ablegen_knopf(seite)).to_be_hidden()  # die neue Zahlung hat keine Wahl geerbt
    assert zuordnung_zeilen(seite) == [("Z-AUS", "nachgereicht")]
    assert [e.sha256 for e in seite.m.index()] == [hashlib.sha256(daten).hexdigest()]


async def test_85_ac9_falsche_art_satz_im_kasten_wahl_bleibt_andere_datei_und_wechsel(anhaenge_seite):
    seite = await anhaenge_seite([], zahlungen=zahlungen_beispiel())
    kasten = nachreichen_kasten(seite)
    await datei_waehlen(seite, "notiz.txt", b"nur ein Text", "text/plain")
    await ablegen_knopf(seite).click()
    await expect(kasten.get_by_text("Diese Datei passt nicht. Erlaubt sind PDF, Fotos und E-Rechnungen.",
                                    exact=True)).to_be_visible()
    await expect(seite.locator("#zahlung h2")).to_have_text("−4,90 €")
    await expect(kasten.get_by_text("notiz.txt", exact=True)).to_be_visible()
    await expect(ablegen_knopf(seite)).to_be_enabled()
    assert zuordnung_zeilen(seite) == [] and seite.m.archiv_dateien() == []
    async with seite.expect_file_chooser() as wahl:
        await kasten.get_by_role("button", name="Andere Datei", exact=True).click()
    await (await wahl.value).set_files({"name": "beleg.pdf", "mimeType": "application/pdf",
                                        "buffer": __import__("conftest").pdf()})
    await expect(kasten.get_by_text("beleg.pdf", exact=True)).to_be_visible()
    await expect(kasten.get_by_text("Diese Datei passt nicht.", exact=False)).to_be_hidden()
    await zahlung_zeilen(seite).nth(1).click()  # Wechsel der Zahlung leert die Wahl
    await expect(kasten.get_by_text("beleg.pdf", exact=True)).to_be_hidden()
    await expect(ablegen_knopf(seite)).to_be_hidden()
    await expect(kasten.get_by_text("Datei hierher ziehen", exact=True)).to_be_visible()


@pytest.mark.parametrize("fehler,status,satz", [
    ("gross", 413, "Die Datei ist größer als 20 MB."),
    ("vergeben", 409, "Diese Datei gehört schon zu einer anderen Zahlung."),
    ("lauf", 409, LAUF)])
async def test_85_ac9_weitere_abweisungen_nennen_den_grund(anhaenge_seite, fehler, status, satz):
    async def vorher(seite):
        await seite.route("**/api/zahlungen/*/beleg", lambda r: r.fulfill(
            status=status, content_type="application/json", body=json.dumps({"fehler": fehler})))

    seite = await anhaenge_seite([], vorher=vorher, zahlungen=zahlungen_beispiel())
    await datei_waehlen(seite)
    await ablegen_knopf(seite).click()
    await expect(nachreichen_kasten(seite).get_by_text(satz, exact=True)).to_be_visible()
    await expect(zahlung_zeilen(seite)).to_have_count(2)
    await expect(seite.locator("#zahlung h2")).to_have_text("−4,90 €")


async def test_118_datei_waehlen_wartet_auf_die_gezeigte_zahlung(anhaenge_seite):
    """#118: Kommt die Seite langsam (wie in der CI), darf die Wahl nicht vor dem Zeigen der Zahlung landen, sonst leert
    der Zahlungswechsel sie wieder und „Beleg ablegen“ erscheint nie."""
    async def vorher(seite):
        async def langsam(route):
            await asyncio.sleep(1.5)
            await route.continue_()

        await seite.route("**/api/aufgaben", langsam)

    seite = await anhaenge_seite([], vorher=vorher, zahlungen=zahlungen_beispiel())
    await datei_waehlen(seite)
    await expect(ablegen_knopf(seite)).to_be_visible(timeout=8000)
    await expect(nachreichen_kasten(seite).get_by_text("rechnung-dezember.pdf", exact=True)).to_be_visible()


async def test_85_ac10_beleg_erscheint_in_belege_mit_herkunft_nachgereicht(anhaenge_seite):
    seite = await anhaenge_seite([], zahlungen=zahlungen_beispiel())
    await datei_waehlen(seite, "nachgereicht-beispiel.pdf")
    await ablegen_knopf(seite).click()
    await expect(seite.get_by_text("Beleg abgelegt: nachgereicht-beispiel.pdf", exact=True)).to_be_visible()
    await seite.locator("#navBelege").click()
    await expect(seite.locator("#belegListe .zeile")).to_have_count(1)
    await expect(seite.locator("#belegHerkunft")).to_contain_text("In BuHa nachgereicht")


async def test_113_ac7_leiste_zeigt_dateinamen_mit_dollar_zeichen_woertlich(anhaenge_seite):
    # GIVEN eine offene Zahlung und eine Datei „Rechnung $& 1.pdf“
    # WHEN sie abgelegt wird
    # THEN zeigt die Leiste wörtlich „Beleg abgelegt: Rechnung $& 1.pdf“ (kein Ersetzungsmuster von String.replace)
    seite = await anhaenge_seite([], zahlungen=zahlungen_beispiel())
    await datei_waehlen(seite, "Rechnung $& 1.pdf")
    await ablegen_knopf(seite).click()
    await expect(seite.locator("#leisteText")).to_have_text("Beleg abgelegt: Rechnung $& 1.pdf")


async def test_126_namen_mit_dollar_zeichen_stehen_woertlich_in_liste_hinweis_und_merkmeldung(pruef_seite, monkeypatch):
    # GIVEN ein Lieferant „Muster $& GmbH“ und ein Konto „Konto $& 1“ (Muster von String.replace)
    import conftest

    namen = [(n, {70101: "Muster $& GmbH", 4920: "Konto $& 1"}.get(n, t), a) for n, t, a in conftest.NAMEN_22]
    monkeypatch.setattr(conftest, "NAMEN_22", namen)
    seite = await pruef_seite()
    # THEN steht das Konto wörtlich im Vorschlag der Liste
    await expect(seite.locator("#buchungZeilen")).to_contain_text("Konto $& 1")
    await oeffne_pruefen(seite)
    # THEN nennt der Hinweis den Lieferanten wörtlich
    await expect(seite.locator("#pruefHinweis")).to_contain_text("Muster $& GmbH")
    # WHEN ein anderes Konto gewählt wird, THEN meldet „Gemerkt“ ihn wörtlich
    await seite.locator("#pruefen").get_by_label("Konto", exact=True).select_option(label="Software und Lizenzen")
    await stimmt(seite).click()
    await expect(seite.get_by_text("Gemerkt: gilt ab jetzt für alle Belege von Muster $& GmbH.", exact=True)).to_be_visible()



async def test_371_neuer_lieferant_hinweis_ohne_dateinamen_und_regel_am_lieferanten(pruef_seite):
    # GIVEN ein Beleg eines neuen Lieferanten (kein Lieferant, kein Konto vorgeschlagen), Datei rechnung-beispiel.pdf
    from conftest import buchung

    seite = await pruef_seite([buchung("rechnung-beispiel.pdf", lieferant=None, konto=None, gruende=("Lieferant unbekannt",))])
    await oeffne_pruefen(seite)
    hinweis = seite.locator("#pruefHinweis")
    # THEN nennt der Hinweis keinen Dateinamen, sondern „dieses Lieferanten“
    await expect(hinweis).to_have_text(
        "Änderst du etwas, merkt sich das Programm das: Es gilt ab jetzt für alle Belege dieses Lieferanten.")
    # WHEN Lieferant und Konto gewählt werden, THEN nennt er den gewählten Lieferanten
    p = seite.locator("#pruefen")
    await p.get_by_label("Lieferant", exact=True).select_option(label="Beispiel Baumarkt KG")
    await expect(hinweis).to_have_text(REGEL_HINWEIS)
    await p.get_by_label("Konto", exact=True).select_option(label="Software und Lizenzen")
    await stimmt(seite).click()
    await expect(seite.get_by_text("Gemerkt: gilt ab jetzt für alle Belege von Beispiel Baumarkt KG.", exact=True)).to_be_visible()
    # THEN hängt die gemerkte Regel am Lieferanten, nicht am Dateinamen
    import sqlite3

    db = sqlite3.connect(seite.m.buchungen_db)
    try:
        assert db.execute("SELECT konto FROM regel").fetchall() == [(70103,)]
    finally:
        db.close()

# ==== #109 Übersicht je Quartal: Seite „Übergabe“ (Spec docs/specs/fast/quartal-uebersicht.md), AC-7 bis AC-12 ==========
# Vereinbarungen für die Umsetzung: Abschnitt `#uebergabe`, Leisteneintrag „Übergabe“ (Link auf /#uebergabe, aria-current),
# Reiter mit role="tab" und aria-selected="true" beim gewählten; eine Zeile eines Kastens ist das Elternelement ihrer
# Beschriftung (Beschriftung und Wert stehen darin); Fehlerzeile `#fehler` mit dem Knopf „Erneut versuchen“ (Katalog:
# fehler.nochmal, in der Spec „Nochmal“ genannt).

UEBERGABE_EINLEITUNG = ("Einmal im Quartal entsteht hier das Paket fürs Steuerbüro: Buchungen im DATEV-Format und die "
                        "Belege dazu. Du lädst es herunter und schickst es wie gewohnt weiter.")
KOMMT_UNTERTITEL = "Buchungen fertig vorkontiert, die Belege hängen daran."
OFFEN_UNTERTITEL = "Das kommt erst mit einer Nachlieferung, sobald es erledigt ist."


@pytest.fixture
async def uebergabe_seite(aiohttp_server, aiohttp_unused_port, browser, buha, tmp_path):
    """`oeffnen(...)`: Dienst mit den Daten aus conftest.uebersicht_bestand (feste Uhr), angemeldeter Kontext, Seite unter
    `pfad`. `jetzt`: JETZT_23_12_2026 (nur 2026-4) oder JETZT_05_01_2027 (2026-4 und 2027-1, mit `zusatz`)."""
    from conftest import JETZT_23_12_2026, uebersicht_bestand

    kontexte, zaehler = [], iter(range(100))

    async def oeffnen(jetzt=JETZT_23_12_2026, zusatz=(), groesse=BREIT, pfad="/", vorher=None):
        ordner = tmp_path / f"uebergabe-{next(zaehler)}"
        ordner.mkdir()
        k, _ = uebersicht_bestand(ordner, "2026-10-01", zusatz)
        buha.uhr.t = jetzt
        port = aiohttp_unused_port()
        server = await aiohttp_server(dienst.app_bauen(buha.einstellungen(port), jetzt=buha.uhr, konfig=k), port=port)
        adresse = f"http://{server.host}:{server.port}"
        kontext = await browser.new_context(viewport={"width": groesse[0], "height": groesse[1]}, locale="de-DE",
                                            timezone_id="UTC", service_workers="block")
        kontexte.append(kontext)
        await buha.anmelden_im_browser(kontext, adresse)
        seite = await kontext.new_page()
        seite.anfragen, seite.adresse = [], adresse
        seite.on("request", lambda a: seite.anfragen.append(a.url))
        if vorher:
            await vorher(seite)
        await seite.goto(adresse + pfad)
        return seite

    yield oeffnen
    for k in kontexte:
        await k.close()


def _abfragen(seite):
    return [u for u in seite.anfragen if u.split("?")[0].endswith("/api/uebergabe")]


def _norm(text):
    return re.sub(r"\s+", " ", text).strip()


async def _zeile(seite, beschriftung):
    """Der normalisierte Text der Zeile (Elternelement der Beschriftung) in `#uebergabe`."""
    label = seite.locator("#uebergabe").get_by_text(beschriftung, exact=True)
    await expect(label).to_have_count(1)
    return _norm(await label.locator("xpath=..").inner_text())


async def _oeffne_uebergabe(seite):
    await expect(seite.locator("#nav")).to_be_visible()
    await seite.locator("#nav").get_by_role("link", name="Übergabe", exact=True).click()
    await expect(seite.locator("#uebergabe")).to_be_visible()


async def test_109_ac7_seite_mit_zahlen_wortlaut_und_kaesten_nebeneinander(uebergabe_seite):
    """AC-7: GIVEN angemeldet mit den Daten aus AC-1 (Desktop) WHEN „Übergabe“ in der Leiste angeklickt wird THEN Adresse
    /#uebergabe, aria-current="page", Überschrift, Einleitung, Reiter, Kästen mit Untertiteln, Zeilen und Zahlen wörtlich,
    „120,50 € · 1.000,00 €“, die Kästen stehen nebeneinander."""
    seite = await uebergabe_seite()
    leiste = seite.locator("#nav")
    await expect(leiste.get_by_role("link", name="Übergabe", exact=True)).to_be_visible()
    await _oeffne_uebergabe(seite)
    assert seite.url.endswith("/#uebergabe")
    await expect(leiste.get_by_role("link", name="Übergabe", exact=True)).to_have_attribute("aria-current", "page")
    await expect(leiste.get_by_role("link", name="Aufgaben")).not_to_have_attribute("aria-current", "page")
    await expect(seite.get_by_role("heading", name="Übergabe ans Steuerbüro")).to_be_visible()
    await expect(seite.get_by_text(UEBERGABE_EINLEITUNG, exact=True)).to_be_visible()
    await expect(seite.get_by_role("tab")).to_have_text(["4. Quartal 2026"])
    await expect(seite.get_by_role("tab", name="4. Quartal 2026")).to_have_attribute("aria-selected", "true")
    for text in ("Kommt ins Paket", KOMMT_UNTERTITEL, "Noch offen", OFFEN_UNTERTITEL):
        await expect(seite.locator("#uebergabe").get_by_text(text, exact=True)).to_be_visible()
    assert await _zeile(seite, "Buchungen mit Beleg") == "Buchungen mit Beleg 3"
    assert await _zeile(seite, "davon von dir geprüft") == "davon von dir geprüft 1"
    assert await _zeile(seite, "Zahlungen ohne Beleg, mit Grund") == "Zahlungen ohne Beleg, mit Grund 2"
    assert await _zeile(seite, "Ausgaben · Einnahmen") == "Ausgaben · Einnahmen 120,50 € · 1.000,00 €"
    assert await _zeile(seite, "Buchungen zum Prüfen") == "Buchungen zum Prüfen 2 prüfen ›"
    assert await _zeile(seite, "Zahlungen ohne Beleg") == "Zahlungen ohne Beleg 1 ansehen ›"
    assert await _zeile(seite, "Beleg mit mehreren Steuersätzen") == "Beleg mit mehreren Steuersätzen 1 ansehen ›"
    assert await _zeile(seite, "Andere offene Belege") == "Andere offene Belege 1 ansehen ›"
    kommt = await seite.locator("#uebergabe").get_by_text("Kommt ins Paket", exact=True).bounding_box()
    offen = await seite.locator("#uebergabe").get_by_text("Noch offen", exact=True).bounding_box()
    assert abs(kommt["y"] - offen["y"]) < 20 and offen["x"] > kommt["x"] + 200, (kommt, offen)


async def test_109_ac7_direkt_unter_der_adresse(uebergabe_seite):
    """AC-7: GIVEN die Adresse /#uebergabe WHEN die Seite lädt THEN steht die Übergabe da, der Eintrag trägt aria-current."""
    seite = await uebergabe_seite(pfad="/#uebergabe")
    await expect(seite.get_by_role("heading", name="Übergabe ans Steuerbüro")).to_be_visible()
    await expect(seite.locator("#nav").get_by_role("link", name="Übergabe", exact=True)).to_have_attribute("aria-current", "page")


async def test_109_ac8_reiterwechsel_ohne_weitere_anfrage(uebergabe_seite):
    """AC-8: GIVEN zwei Quartale mit verschiedenen Zahlen WHEN der andere Reiter angeklickt wird THEN zeigen die Kästen
    dessen Zahlen, der Reiter ist gewählt, und es geht keine weitere Anfrage an /api/uebergabe."""
    from conftest import JETZT_05_01_2027

    seite = await uebergabe_seite(JETZT_05_01_2027, zusatz=[(70001, 6805, "401", 5000, "2027-01-03", "sicher")],
                                  pfad="/#uebergabe")
    await expect(seite.get_by_role("tab")).to_have_text(["4. Quartal 2026", "1. Quartal 2027"])
    await expect(seite.get_by_role("tab", name="4. Quartal 2026")).to_have_attribute("aria-selected", "true")
    assert await _zeile(seite, "Buchungen mit Beleg") == "Buchungen mit Beleg 3"
    assert len(_abfragen(seite)) == 1
    await seite.get_by_role("tab", name="1. Quartal 2027").click()
    await expect(seite.get_by_role("tab", name="1. Quartal 2027")).to_have_attribute("aria-selected", "true")
    await expect(seite.get_by_role("tab", name="4. Quartal 2026")).not_to_have_attribute("aria-selected", "true")
    assert await _zeile(seite, "Buchungen mit Beleg") == "Buchungen mit Beleg 1"
    assert await _zeile(seite, "Ausgaben · Einnahmen") == "Ausgaben · Einnahmen 50,00 € · 0,00 €"
    await seite.get_by_role("tab", name="4. Quartal 2026").click()
    assert await _zeile(seite, "Buchungen mit Beleg") == "Buchungen mit Beleg 3"
    assert len(_abfragen(seite)) == 1, "Reiterwechsel ohne neue Anfrage"


async def test_109_ac9_links_zur_aufgabenliste_nur_bei_mehr_als_null(uebergabe_seite):
    """AC-9: GIVEN 2 Buchungen zum Prüfen und 1 offene Zahlung WHEN „2 prüfen ›“ bzw. „1 ansehen ›“ angeklickt wird THEN
    ist die Aufgabenliste zu sehen; bei 0 steht nur „0“ ohne Link; „Andere offene Belege“ nur bei mindestens einem Beleg."""
    from conftest import JETZT_05_01_2027

    seite = await uebergabe_seite(JETZT_05_01_2027, zusatz=[(70001, 6805, "401", 5000, "2027-01-03", "sicher")],
                                  pfad="/#uebergabe")
    for link in ("2 prüfen ›", "1 ansehen ›"):
        await expect(seite.get_by_role("link", name=link, exact=True)).to_be_visible()
        await seite.get_by_role("link", name=link, exact=True).click()
        await expect(seite.get_by_role("heading", name="Aufgaben", exact=True)).to_be_visible()
        await expect(seite.locator("#uebergabe")).to_be_hidden()
        assert not seite.url.endswith("#uebergabe")
        await seite.locator("#nav").get_by_role("link", name="Übergabe", exact=True).click()
        await expect(seite.locator("#uebergabe")).to_be_visible()
    await seite.get_by_role("tab", name="1. Quartal 2027").click()
    assert await _zeile(seite, "Buchungen zum Prüfen") == "Buchungen zum Prüfen 0"
    assert await _zeile(seite, "Zahlungen ohne Beleg") == "Zahlungen ohne Beleg 0"
    assert await _zeile(seite, "Beleg mit mehreren Steuersätzen") == "Beleg mit mehreren Steuersätzen 0"
    await expect(seite.locator("#uebergabe").get_by_role("link", name=re.compile("prüfen ›|ansehen ›"))).to_have_count(0)
    await expect(seite.locator("#uebergabe").get_by_text("Andere offene Belege", exact=True)).to_have_count(0)


# Der #109-Test „kein Knopf, keine Liste“ (AC-10) ist durch test_110_ac10_knopf_und_satz_unter_den_kaesten_ohne_verlauf
# ersetzt (Spec docs/specs/fast/quartal-download.md).


async def test_109_ac11_fehler_und_nochmal(uebergabe_seite):
    """AC-11: GIVEN /api/uebergabe antwortet mit einem Fehler WHEN die Seite lädt THEN erscheint die Fehlerzeile mit dem
    Knopf zum erneuten Versuch, und nach erfolgreichem Versuch stehen die Kästen da."""
    async def kaputt(seite):
        await seite.route("**/api/uebergabe", lambda r: r.fulfill(status=503, content_type="application/json",
                                                                  body=json.dumps({"fehler": "datenbank"})))

    seite = await uebergabe_seite(pfad="/#uebergabe", vorher=kaputt)
    knopf = seite.get_by_role("button", name="Erneut versuchen")
    await expect(seite.locator("#fehler")).to_be_visible()
    await expect(knopf).to_be_visible()
    await expect(seite.get_by_text("Buchungen mit Beleg", exact=True)).to_have_count(0)
    await seite.unroute("**/api/uebergabe")
    await knopf.click()
    await expect(seite.locator("#fehler")).to_be_hidden()
    assert await _zeile(seite, "Buchungen mit Beleg") == "Buchungen mit Beleg 3"
    await expect(seite.locator("#uebergabe").get_by_text("Noch offen", exact=True)).to_be_visible()


async def test_109_ac12_drei_eintraege_je_nur_ihr_inhalt(uebergabe_seite):
    """AC-12: GIVEN die Seiten „Aufgaben“ und „Belege“ WHEN zwischen allen drei Einträgen der Leiste gewechselt wird THEN
    zeigt jede Ansicht nur ihren Inhalt (die bisherigen Tests von Aufgaben und Belegen bleiben grün)."""
    seite = await uebergabe_seite()
    leiste = seite.locator("#nav")
    await expect(leiste.get_by_role("link", name="Übergabe", exact=True)).to_be_visible()
    await expect(leiste.get_by_role("link")).to_have_text([re.compile(r"^Aufgaben"), "Belege", "Übergabe"])  # mit Zähler
    for name, sichtbar in (("Belege", "#belegeLeer"), ("Übergabe", "#uebergabe"), ("Aufgaben", "#anhaenge"),
                           ("Übergabe", "#uebergabe"), ("Belege", "#belegeLeer")):  # die Daten haben keine Belege im Archiv
        eintrag = leiste.get_by_role("link", name=re.compile("^" + name))  # „Aufgaben“ trägt den Zähler im Namen
        await eintrag.click()
        await expect(eintrag).to_have_attribute("aria-current", "page")
        await expect(seite.locator(sichtbar)).to_be_visible()
        for anderes in {"#belege", "#belegeLeer", "#uebergabe", "#anhaenge"} - {sichtbar}:
            await expect(seite.locator(anderes)).to_be_hidden()
    await expect(seite.get_by_role("heading", name="Übergabe ans Steuerbüro")).to_be_hidden()


async def test_109_ac7_betraege_brechen_nicht_um(uebergabe_seite):
    """AC-7 (Befund 23.12.2026): GIVEN Desktop-Breite WHEN die Seite „Übergabe“ steht THEN ist der Wert der Zeile
    „Ausgaben · Einnahmen“ einzeilig, so hoch wie der einzeilige Wert „Buchungen mit Beleg“; ein Betrag bricht nie um."""
    seite = await uebergabe_seite(pfad="/#uebergabe")

    async def wert(beschriftung):
        label = seite.locator("#uebergabe").get_by_text(beschriftung, exact=True)
        await expect(label).to_have_count(1)
        return await label.locator("xpath=following-sibling::*[1]").bounding_box()

    summen, eine_zeile = await wert("Ausgaben · Einnahmen"), await wert("Buchungen mit Beleg")
    assert abs(summen["height"] - eine_zeile["height"]) < 4, (summen, eine_zeile)


# ==== #110 Knopf und Download (Spec docs/specs/fast/quartal-download.md), AC-9 bis AC-14 ==============================
# Vereinbarungen für die Umsetzung: Knopfzeile `.tun` in `#uebergabe` mit dem Knopf `#paketLos` und dem Satz daneben
# (`#paketHinweis`); Abschnitt `.verlauf` mit Überschrift „Bisherige Übergaben“ und einer Tabelle (Kopfzeile, dann je
# Übergabe eine Zeile).

PAKET_KNOPF = "Paket erzeugen und herunterladen"
PAKET_HINWEIS = ("Offenes bleibt draußen und kommt später mit einer Nachlieferung. Schon Übergebenes wird nie ein zweites "
                 "Mal geliefert.")
PAKET_GESPERRT = "Erst möglich, wenn Berater- und Mandantennummer eingetragen sind."
PAKET_NICHTS = "In diesem Quartal ist nichts Neues zu übergeben."
PAKET_LAEUFT = "Paket wird erzeugt …"
PAKET_FEHLER = "Das Paket ist nicht entstanden, es wurde nichts festgehalten. Bitte nochmal versuchen."


@pytest.fixture
async def paket_seite(aiohttp_server, aiohttp_unused_port, browser, buha, tmp_path):
    """`oeffnen(...)`: Dienst mit den Daten aus test_uebergaben.paket_bestand (feste Uhr), angemeldeter Kontext, Seite
    /#uebergabe. `vorbereiten(k, shas, ordner)` läuft vor dem Start (etwa frühere Übergaben), `vorher(seite)` vor dem Laden."""
    from conftest import JETZT_23_12_2026
    from test_uebergaben import PAKET_CONFIG, paket_bestand

    kontexte, zaehler = [], iter(range(100))

    async def oeffnen(jetzt=JETZT_23_12_2026, datev=PAKET_CONFIG, vorbereiten=None, vorher=None):
        ordner = tmp_path / f"paket-{next(zaehler)}"
        ordner.mkdir()
        k, shas = paket_bestand(ordner, datev)
        if vorbereiten:
            vorbereiten(k, shas, ordner)
        buha.uhr.t = jetzt
        port = aiohttp_unused_port()
        server = await aiohttp_server(dienst.app_bauen(buha.einstellungen(port), jetzt=buha.uhr, konfig=k), port=port)
        adresse = f"http://{server.host}:{server.port}"
        kontext = await browser.new_context(viewport={"width": BREIT[0], "height": BREIT[1]}, locale="de-DE",
                                            timezone_id="UTC", service_workers="block", accept_downloads=True)
        kontexte.append(kontext)
        await buha.anmelden_im_browser(kontext, adresse)
        seite = await kontext.new_page()
        seite.anfragen, seite.downloads, seite.daten = [], [], ordner
        seite.on("request", lambda a: seite.anfragen.append((a.method, a.url)))
        seite.on("download", lambda d: seite.downloads.append(d))
        if vorher:
            await vorher(seite)
        await seite.goto(adresse + "/#uebergabe")
        await expect(seite.locator("#uebergabe")).to_be_visible()
        return seite

    yield oeffnen
    for k in kontexte:
        await k.close()


def _erzeugt(seite):
    return [u for m, u in seite.anfragen if m == "POST" and u.endswith("/api/uebergaben")]


def _tun(seite):
    return seite.locator("#uebergabe .tun")


async def _zeilen_110(seite):
    """Die Zeilen der Tabelle „Bisherige Übergaben“ ohne Kopfzeile, je als Liste der Zelltexte."""
    zeilen = seite.locator("#uebergabe .verlauf").get_by_role("row")
    return [[_norm(t) for t in await zeilen.nth(i).get_by_role("cell").all_inner_texts()]
            for i in range(1, await zeilen.count())]


async def test_110_ac10_knopf_und_satz_unter_den_kaesten_ohne_verlauf(paket_seite):
    """AC-10 (ersetzt den #109-Test „kein Knopf, keine Liste“): Knopf und Satz wörtlich unter den Kästen, frei; ohne
    bisherige Übergabe kein Abschnitt „Bisherige Übergaben“."""
    seite = await paket_seite()
    knopf = _tun(seite).get_by_role("button", name=PAKET_KNOPF, exact=True)
    await expect(knopf).to_be_visible()
    await expect(knopf).to_be_enabled()
    await expect(_tun(seite).get_by_text(PAKET_HINWEIS, exact=True)).to_be_visible()
    kasten = await seite.locator("#uebergabe .zwei").bounding_box()
    zeile = await _tun(seite).bounding_box()
    assert zeile["y"] >= kasten["y"] + kasten["height"], (kasten, zeile)
    knopf_box, satz_box = await knopf.bounding_box(), await _tun(seite).get_by_text(PAKET_HINWEIS).bounding_box()
    assert satz_box["x"] > knopf_box["x"] + knopf_box["width"], "der Satz steht neben dem Knopf"
    await expect(seite.get_by_text("Bisherige Übergaben")).to_be_hidden()  # der Abschnitt steht nicht da
    await expect(seite.locator("#uebergabe .verlauf").get_by_role("row")).to_have_count(0)
    assert _erzeugt(seite) == []


async def test_110_ac9_klick_laedt_herunter_und_zeigt_den_neuen_stand(paket_seite):
    import zipfile

    seite = await paket_seite()
    async with seite.expect_download() as info:
        await _tun(seite).get_by_role("button", name=PAKET_KNOPF, exact=True).click()
    download = await info.value
    assert download.suggested_filename == "Uebergabe_2026-Q4_1.zip"
    with zipfile.ZipFile(await download.path()) as zf:
        assert "2026-Q4_1/Pruefsummen.txt" in zf.namelist()
    await expect(_tun(seite).get_by_text(PAKET_NICHTS, exact=True)).to_be_visible()
    await expect(seite.locator("#paketLos")).to_be_disabled()
    await expect(seite.get_by_role("tab", name="4. Quartal 2026")).to_have_attribute("aria-selected", "true")
    assert await _zeile(seite, "Buchungen mit Beleg") == "Buchungen mit Beleg 0"
    assert await _zeile(seite, "Zahlungen ohne Beleg, mit Grund") == "Zahlungen ohne Beleg, mit Grund 0"
    await expect(seite.locator("#uebergabe .verlauf").get_by_role("heading", name="Bisherige Übergaben")).to_be_visible()
    await expect(seite.locator("#uebergabe .verlauf").get_by_role("columnheader")).to_have_text(
        ["Erzeugt am", "Quartal", "Art", "Buchungen", "Zahlungen ohne Beleg", ""])
    assert await _zeilen_110(seite) == [["23.12.2026, 12:00", "4. Quartal 2026", "Erstes Paket", "3", "1", "Herunterladen"]]
    assert len(_erzeugt(seite)) == 1 and len(seite.downloads) == 1


async def test_110_ac11_gesperrt_ohne_nummern_keine_anfrage(paket_seite):
    from test_uebergaben import OHNE_MANDANT

    seite = await paket_seite(datev=OHNE_MANDANT)
    knopf = seite.locator("#paketLos")
    await expect(_tun(seite).get_by_text(PAKET_GESPERRT, exact=True)).to_be_visible()
    await expect(_tun(seite).get_by_text(PAKET_HINWEIS, exact=True)).to_have_count(0)
    await expect(knopf).to_be_disabled()
    await knopf.click(force=True)
    await knopf.dispatch_event("click")
    await seite.wait_for_timeout(300)
    assert _erzeugt(seite) == [] and seite.downloads == []


def _zwei_uebergaben(k, shas, ordner):
    """Erstes Paket am 20.12.2026 10:00 und Nachlieferung am 03.01.2027 09:15 (Berlin), beide für 2026-4."""
    from datetime import datetime
    from zoneinfo import ZoneInfo

    from belege import uebergaben
    from test_uebergaben import _entscheide

    berlin = ZoneInfo("Europe/Berlin")
    assert uebergaben.uebergib(k, "2026-4", datetime(2026, 12, 20, 10, 0, tzinfo=berlin))
    _entscheide(ordner, shas[3], 70001, 6815)
    assert uebergaben.uebergib(k, "2026-4", datetime(2027, 1, 3, 9, 15, tzinfo=berlin))


async def test_110_ac12_tabelle_neueste_oben_unabhaengig_vom_reiter_und_herunterladen(paket_seite):
    from conftest import JETZT_05_01_2027

    seite = await paket_seite(JETZT_05_01_2027, vorbereiten=_zwei_uebergaben)
    erwartet = [["03.01.2027, 09:15", "4. Quartal 2026", "Nachlieferung", "1", "0", "Herunterladen"],
                ["20.12.2026, 10:00", "4. Quartal 2026", "Erstes Paket", "3", "1", "Herunterladen"]]
    await expect(seite.get_by_role("tab")).to_have_text(["4. Quartal 2026", "1. Quartal 2027"])
    await expect(seite.locator("#uebergabe .verlauf").get_by_role("row")).to_have_count(3)
    assert await _zeilen_110(seite) == erwartet
    await seite.get_by_role("tab", name="1. Quartal 2027").click()
    await expect(seite.get_by_role("tab", name="1. Quartal 2027")).to_have_attribute("aria-selected", "true")
    assert await _zeilen_110(seite) == erwartet
    aeltere = seite.locator("#uebergabe .verlauf").get_by_role("row").nth(2)
    async with seite.expect_download() as info:
        await aeltere.get_by_role("link", name="Herunterladen", exact=True).click()
    assert (await info.value).suggested_filename == "Uebergabe_2026-Q4_1.zip"
    assert _erzeugt(seite) == []


async def test_110_ac13_fehler_nichts_heruntergeladen_knopf_wieder_frei(paket_seite):
    async def kaputt(seite):
        await seite.route("**/api/uebergaben", lambda r: r.fulfill(status=503, content_type="application/json",
                                                                   body=json.dumps({"fehler": "archiv"})))

    seite = await paket_seite(vorher=kaputt)
    await _tun(seite).get_by_role("button", name=PAKET_KNOPF, exact=True).click()
    await expect(_tun(seite).get_by_text(PAKET_FEHLER, exact=True)).to_be_visible()
    await expect(seite.locator("#paketLos")).to_be_enabled()
    await expect(seite.locator("#paketLos")).to_have_text(PAKET_KNOPF)
    await seite.wait_for_timeout(300)
    assert seite.downloads == [] and len(_erzeugt(seite)) == 1


async def test_110_ac14_waehrend_der_anfrage_gesperrt_kein_zweiter_klick(paket_seite):
    freigabe = asyncio.Event()

    async def langsam(route):
        await freigabe.wait()
        await route.fulfill(status=503, content_type="application/json", body=json.dumps({"fehler": "archiv"}))

    async def vorher(seite):
        await seite.route("**/api/uebergaben", langsam)

    seite = await paket_seite(vorher=vorher)
    knopf = seite.locator("#paketLos")
    await knopf.click()
    await expect(knopf).to_be_disabled()
    await expect(knopf).to_have_text(PAKET_LAEUFT)
    await knopf.click(force=True)
    await knopf.dispatch_event("click")
    await seite.wait_for_timeout(300)
    assert len(_erzeugt(seite)) == 1
    freigabe.set()
    await expect(knopf).to_be_enabled()
    assert len(_erzeugt(seite)) == 1


# ==== #101: Gruppe „Ohne Prüfung gebucht“ mit Sicherheitsstufe (AC-3 bis AC-6) ======================================

GRUND_REGEL, GRUND_GELERNT = "Deine Regel für diesen Lieferanten", "Bisher 4 Belege, immer dieses Konto"


def gebuchte_beispiel(n=2):
    """`n` erfundene Buchungen ohne Prüfung, neueste zuerst (20.12., 19.12., …): abwechselnd sicher (Regel) und
    wahrscheinlich (gelernt), Lieferanten der Reihe nach Hosting, Mobilfunk, Baumarkt, Feinkost."""
    from conftest import buchung

    return [buchung(f"gebucht-{i + 1}.pdf", lieferant=70101 + i % 4, datum=f"2026-12-{20 - i:02d}", betrag=1000 * (i + 1),
                    rechnungsnummer=f"G-{i + 1}", stufe="sicher" if i % 2 == 0 else "wahrscheinlich",
                    stufe_grund=GRUND_REGEL if i % 2 == 0 else GRUND_GELERNT) for i in range(n)]


def gebucht_zeilen(seite):
    return seite.locator("#gebuchtZeilen .zeile")


async def test_101_ac3_gruppe_unter_buchungen_mit_stufe_grund_und_zahl_ohne_sie(pruef_seite):
    """AC-3: GIVEN drei unsichere und zwei ohne Prüfung gebuchte Buchungen; WHEN die Aufgabenliste lädt;
    THEN unter „Buchungen zum Prüfen“ die Gruppe „Ohne Prüfung gebucht“ mit „2 Buchungen“, je Zeile Lieferant,
    Vorschlag, ●●● Sicher bzw. ●●○ Wahrscheinlich und Grund; die Zahl an „Aufgaben“ bleibt 3."""
    seite = await pruef_seite(buchungen_beispiel() + gebuchte_beispiel(2))
    await expect(seite.locator(ZAHL)).to_have_text("3")
    kopf = seite.locator("#gebuchtKopf")
    await expect(kopf.locator("b")).to_have_text("Ohne Prüfung gebucht")
    await expect(kopf.locator("span")).to_have_text("2 Buchungen")
    zeilen = gebucht_zeilen(seite)
    await expect(zeilen).to_have_count(2)
    await expect(zeilen.locator(".txt b")).to_have_text(["Beispiel Hosting GmbH", "Beispiel Mobilfunk AG"])
    await expect(zeilen.locator(".vorschlag")).to_have_text(["Vorschlag: Telefon und Internet"] * 2)
    await expect(zeilen.locator(".stufe")).to_have_text(["Sicher", "Wahrscheinlich"])
    await expect(zeilen.locator(".stufegrund")).to_have_text([GRUND_REGEL, GRUND_GELERNT])
    await expect(zeilen.get_by_role("img", name="Sicher", exact=True)).to_have_count(1)
    await expect(zeilen.get_by_role("img", name="Wahrscheinlich", exact=True)).to_have_count(1)
    for i, an in ((0, 3), (1, 2)):
        await expect(zeilen.nth(i).locator(".pt")).to_have_count(3)
        await expect(zeilen.nth(i).locator(".pt.an")).to_have_count(an)
    await expect(zeilen.locator("time")).to_have_text(["20.12.", "19.12."])
    await expect(zeilen.locator(".betrag")).to_have_text(["10,00 €", "20,00 €"])
    await expect(buchung_zeilen(seite)).to_have_count(3)
    buchung_box, kopf_box = await seite.locator("#buchungZeilen").bounding_box(), await kopf.bounding_box()
    assert kopf_box["y"] >= buchung_box["y"] + buchung_box["height"] - 1
    await expect(seite.locator("#gebuchtAlle")).to_be_hidden()
    assert await seite.evaluate(KEIN_SEITLICHES_ROLLEN)


async def test_101_ac3_eine_heisst_1_buchung_ohne_keine_gruppe(pruef_seite):
    """AC-3: GIVEN eine gebuchte Buchung THEN „1 Buchung“; GIVEN keine THEN keine Gruppe."""
    seite = await pruef_seite(buchungen_beispiel() + gebuchte_beispiel(1))
    await expect(seite.locator("#gebuchtKopf span")).to_have_text("1 Buchung")
    await expect(seite.locator(ZAHL)).to_have_text("3")
    seite = await pruef_seite(buchungen_beispiel())
    await expect(buchung_zeilen(seite)).to_have_count(3)
    await expect(seite.locator("#gebuchtGruppe")).to_be_hidden()


async def test_101_ac4_sieben_zeigen_fuenf_und_knopf_alle_7_ansehen(pruef_seite):
    """AC-4: GIVEN sieben gebuchte Buchungen; WHEN die Liste lädt; THEN die neuesten 5 und „Alle 7 ansehen“;
    WHEN Klick darauf; THEN alle 7 und der Knopf ist weg."""
    seite = await pruef_seite(buchungen_beispiel() + gebuchte_beispiel(7))
    await expect(seite.locator("#gebuchtKopf span")).to_have_text("7 Buchungen")
    zeilen, alle = gebucht_zeilen(seite), seite.locator("#gebuchtAlle")
    await expect(zeilen).to_have_count(5)
    await expect(zeilen.locator("time")).to_have_text(["20.12.", "19.12.", "18.12.", "17.12.", "16.12."])
    await expect(alle).to_be_visible()
    await expect(alle).to_have_text("Alle 7 ansehen")
    await alle.click()
    await expect(zeilen).to_have_count(7)
    await expect(zeilen.locator("time")).to_have_text(["20.12.", "19.12.", "18.12.", "17.12.", "16.12.", "15.12.", "14.12."])
    await expect(alle).to_be_hidden()
    await expect(seite.locator(ZAHL)).to_have_text("3")


async def test_101_ac4_genau_fuenf_ohne_knopf(pruef_seite):
    """AC-4: GIVEN genau 5 gebuchte; THEN 5 Zeilen und kein Knopf „Alle … ansehen“."""
    seite = await pruef_seite(buchungen_beispiel() + gebuchte_beispiel(5))
    await expect(gebucht_zeilen(seite)).to_have_count(5)
    await expect(seite.locator("#gebuchtAlle")).to_be_hidden()


async def test_101_ac5_klick_oeffnet_pruefansicht_der_gruppe_aenderung_wird_regel(pruef_seite):
    """AC-5: GIVEN drei unsichere und sieben gebuchte; WHEN Klick auf die erste gebuchte Zeile; THEN Prüfansicht
    „1 von 7“ mit Beleg, Stufe Sicher und Grund; WHEN Konto ändern und „Stimmt so“; THEN Entscheidung „geaendert“ und
    Regel gespeichert, „Gemerkt: …“, „1 von 6“; zurück in der Liste fehlt die Zeile, „Buchungen zum Prüfen“ unverändert."""
    seite = await pruef_seite(buchungen_beispiel() + gebuchte_beispiel(7))
    await gebucht_zeilen(seite).nth(0).click()
    p = seite.locator("#pruefen")
    await expect(p).to_be_visible()
    sha = seite.sha["gebucht-1.pdf"]
    await expect(p.locator("#pruefStand")).to_have_text("1 von 7")
    await expect(p.locator("#pruefDatei")).to_have_text("gebucht-1.pdf")
    await expect(p.get_by_role("link", name="In neuem Fenster öffnen")).to_have_attribute("href", f"/api/belege/{sha}/datei")
    box = p.locator(".sicher-box")
    await expect(box.locator(".stufe")).to_have_text("Sicher")
    await expect(box.locator(".pt.an")).to_have_count(3)
    await expect(box.locator("#pruefGrund")).to_have_text(GRUND_REGEL)
    await p.get_by_label("Konto", exact=True).select_option(label="Software und Lizenzen")
    await stimmt(seite).click()
    await expect(seite.get_by_text("Gemerkt: gilt ab jetzt für alle Belege von Beispiel Hosting GmbH.", exact=True)).to_be_visible()
    await expect(p.locator("#pruefStand")).to_have_text("1 von 6")
    await expect(p.locator("#pruefDatei")).to_have_text("gebucht-2.pdf")
    assert entscheidungen(seite) == [(sha, "geaendert", 70101, 4964, "401")]
    import sqlite3

    db = sqlite3.connect(seite.m.buchungen_db)
    try:
        assert db.execute("SELECT konto, gegenkonto, schluessel, sha256 FROM regel").fetchall() == [(70101, 4964, "401", sha)]
    finally:
        db.close()
    await seite.get_by_role("button", name="‹ Aufgaben", exact=True).click()
    await expect(seite.locator("#gebuchtKopf span")).to_have_text("6 Buchungen")
    await expect(gebucht_zeilen(seite).locator("time")).to_have_text(["19.12.", "18.12.", "17.12.", "16.12.", "15.12."])
    await expect(seite.locator("#gebuchtAlle")).to_have_text("Alle 6 ansehen")
    await expect(buchung_zeilen(seite)).to_have_count(3)
    await expect(seite.locator(ZAHL)).to_have_text("3")


async def test_101_ac5_nach_der_letzten_gebuchten_zur_liste(pruef_seite):
    """AC-5: GIVEN nur zwei gebuchte; WHEN beide mit „Stimmt so“ bestätigt; THEN zurück zur Liste mit
    „Alle Buchungen geprüft.“, die Gruppe ist weg, beide als bestätigt gespeichert."""
    seite = await pruef_seite(gebuchte_beispiel(2))
    await gebucht_zeilen(seite).nth(0).click()
    stand = seite.locator("#pruefStand")
    await expect(stand).to_have_text("1 von 2")
    await stimmt(seite).click()
    await expect(stand).to_have_text("1 von 1")
    await stimmt(seite).click()
    await expect(seite.locator("#pruefen")).to_be_hidden()
    await expect(seite.get_by_text("Alle Buchungen geprüft.", exact=True)).to_be_visible()
    await expect(seite.locator("#gebuchtGruppe")).to_be_hidden()
    assert [e[1] for e in entscheidungen(seite)] == ["bestaetigt"] * 2


async def test_101_ac6_nur_gebuchte_liste_statt_alles_erledigt_zahl_0(pruef_seite):
    """AC-6: GIVEN keine Anhänge, Zahlungen oder unsicheren Buchungen, aber zwei gebuchte; WHEN die Liste lädt;
    THEN die Gruppe „Ohne Prüfung gebucht“ steht da, kein „Alles erledigt“, die Zahl an „Aufgaben“ ist 0 (ausgeblendet)."""
    seite = await pruef_seite(gebuchte_beispiel(2))
    await expect(seite.locator("#gebuchtGruppe")).to_be_visible()
    await expect(gebucht_zeilen(seite)).to_have_count(2)
    await expect(seite.locator("#anhaenge")).to_be_visible()
    await expect(seite.get_by_text("Alles erledigt", exact=True)).to_be_hidden()
    await expect(seite.locator("#buchungGruppe")).to_be_hidden()
    await expect(seite.locator(ZAHL)).to_be_hidden()


# ==== #5: teilweise bezahlt mit Restbetrag (Entwurf A: rote Marke, Zahlungsblock im Beleg) ==========================

async def _r1001_teilweise(seite):
    from conftest import teilzahlungen_anlegen

    seite.r1001 = seite.bestand.belege["R-1001.pdf"]["sha256"]
    seite.bewegungen = seite.bestand.konfig.zustand_pfad.parent / "bewegungen.sqlite"
    teilzahlungen_anlegen(seite.bewegungen, seite.r1001, [("T1", "2026-11-12", 20000), ("T2", "2026-12-03", 10000)])


def _mit_r1001():
    from conftest import belege_standard, r1001

    return belege_standard() + [r1001()]


async def zahlung_block(seite):
    return await seite.evaluate("[...document.querySelectorAll('#belegZahlung dl div')].map(d => "
                                "[d.querySelector('dt').textContent, d.querySelector('dd').textContent])")


async def test_5_ac5_marke_in_der_zeile_und_zahlungsblock_im_beleg(belege_seite):
    # GIVEN R-1001 (480,00 €) mit Raten über 200,00 € und 100,00 €; Desktop, hell
    seite = await belege_seite(_mit_r1001(), vorher=_r1001_teilweise)
    r = zeile(seite, "Rechnung R-1001")
    # THEN die Zeile trägt die rote Marke „teilweise bezahlt“ hinter dem Datum, sonst keine Zeile
    await expect(r.locator(".rechts .marke.m-warn")).to_have_text("teilweise bezahlt")
    await expect(seite.locator("#belegListe .m-warn")).to_have_count(1)
    await expect(zeile(seite, "Beispiel Mobilfunk AG").locator(".marke")).to_have_text("E-Rechnung")
    assert await r.locator(".rechts").evaluate("e => [...e.children].map(k => k.tagName)") == ["TIME", "I"]
    warn = await r.locator(".marke").evaluate("e => getComputedStyle(e).color")
    assert warn == "rgb(194, 65, 45)"
    # Der neueste Beleg (Mobilfunk) zeigt keinen Zahlungsblock
    block = seite.locator("#belegZahlung")
    await expect(seite.locator("#beleg h2")).to_have_text("Beispiel Mobilfunk AG")
    await expect(block).to_be_hidden()
    # WHEN R-1001 gewählt wird: Block unter „Original öffnen“ mit Überschrift und Marke, Beträge, rot und fett „Noch offen“
    await r.click()
    await expect(seite.locator("#beleg h2")).to_have_text("Muster Büroservice GmbH")
    await expect(block).to_be_visible()
    await expect(block.locator("p span")).to_have_text("Zahlung")
    await expect(block.locator("p .marke.m-warn")).to_have_text("teilweise bezahlt")
    assert await zahlung_block(seite) == [["Rechnungsbetrag", "480,00 €"], ["Zahlung vom 12.11.2026", "200,00 €"],
                                          ["Zahlung vom 03.12.2026", "100,00 €"], ["Noch offen", "180,00 €"]]
    rest = block.locator("dl div").last
    for teil in ("dt", "dd"):
        stil = await rest.locator(teil).evaluate("e => [getComputedStyle(e).color, getComputedStyle(e).fontWeight]")
        assert stil == ["rgb(194, 65, 45)", "700"], teil
    oeffnen, kasten, zeiten = [await seite.locator(s).bounding_box() for s in ("#oeffnen", "#belegZahlung", "#belegZeiten")]
    assert oeffnen["y"] + oeffnen["height"] <= kasten["y"] and kasten["y"] + kasten["height"] <= zeiten["y"]
    assert await seite.evaluate(KEIN_SEITLICHES_ROLLEN)
    # Andere Belege: weder Marke noch Block
    await zeile(seite, "Beispiel Hosting GmbH").click()
    await expect(seite.locator("#beleg h2")).to_have_text("Beispiel Hosting GmbH")
    await expect(block).to_be_hidden()
    assert await zahlung_block(seite) == []
    assert (await angaben(seite))[0] == ["Eingegangen", "02.12.2026, 09:41 Uhr"]


async def test_5_ac6_voll_bezahlt_nach_neuladen_ohne_marke_und_block(belege_seite):
    # GIVEN R-1001 teilweise bezahlt, dann eine weitere Zahlung über 180,00 € (Summe = Rechnungsbetrag)
    from conftest import teilzahlungen_anlegen

    seite = await belege_seite(_mit_r1001(), vorher=_r1001_teilweise)
    r = zeile(seite, "Rechnung R-1001")
    await expect(r.locator(".marke")).to_have_text("teilweise bezahlt")
    teilzahlungen_anlegen(seite.bewegungen, seite.r1001, [("T3", "2026-12-20", 18000)])
    # WHEN die Ansicht neu geladen wird
    await seite.reload()
    await expect(seite.locator("#belegListe .zeile")).to_have_count(4)
    # THEN sind Marke und Block weg
    await expect(r.locator(".marke")).to_have_count(0)
    await expect(seite.locator("#belegListe .m-warn")).to_have_count(0)
    await r.click()
    await expect(seite.locator("#beleg h2")).to_have_text("Muster Büroservice GmbH")
    await expect(seite.locator("#belegZahlung")).to_be_hidden()
    assert await zahlung_block(seite) == []


# ==== #7 Auslieferung 3: „Privat bezahlt“ als Schalter in der Prüfansicht, Kennzeichen in der Liste =====================

def privat_schalter(seite):
    return seite.locator("#pruefen").get_by_role("switch", name="Privat bezahlt")


def privat_posts(seite):
    return [a for a in seite.anfragen if a.startswith("POST ") and a.endswith("/privat")]


def privat_zeilen(seite):
    import sqlite3

    db = sqlite3.connect(seite.m.buchungen_db)
    try:
        return db.execute("SELECT sha256, privat FROM bezahlung ORDER BY rowid").fetchall()
    finally:
        db.close()


async def test_7b_ac2_schalter_zwischen_steuer_und_stimmt_so_aus(pruef_seite):
    seite = await pruef_seite()
    await oeffne_pruefen(seite)
    schalter = privat_schalter(seite)
    await expect(schalter).to_be_visible()
    await expect(schalter).to_have_attribute("aria-checked", "false")
    await expect(seite.locator("#pruefKasten")).to_contain_text("Gegen das Verrechnungskonto buchen")
    steuer, privat, knopf = [await seite.locator(x).bounding_box() for x in ("#steuerZeile", "#privatZeile", "#stimmt")]
    assert steuer["y"] < privat["y"] < knopf["y"]
    await expect(seite.locator("#pruefSub .privat-kz")).to_have_count(0)


async def test_7b_ac3_umlegen_markiert_und_nimmt_zurueck(pruef_seite):
    seite = await pruef_seite()
    await oeffne_pruefen(seite)
    sha = seite.sha["hosting-4471.pdf"]
    await privat_schalter(seite).click()
    await expect(privat_schalter(seite)).to_have_attribute("aria-checked", "true")
    await expect(seite.locator("#pruefSub .privat-kz")).to_have_text("Privat bezahlt")
    assert privat_zeilen(seite) == [(sha, 1)]
    await privat_schalter(seite).click()
    await expect(privat_schalter(seite)).to_have_attribute("aria-checked", "false")
    await expect(seite.locator("#pruefSub .privat-kz")).to_have_count(0)
    assert privat_zeilen(seite) == [(sha, 1), (sha, 0)] and len(privat_posts(seite)) == 2


async def test_7b_ac4_liste_zeigt_nur_kennzeichen_ohne_zweiten_knopf(pruef_seite):
    seite = await pruef_seite()
    from belege import buchungen

    buchungen.Speicher(seite.m.buchungen_db).setze_privat(seite.sha["mobilfunk-12.pdf"], True, "2026-12-20T08:00:00+00:00")
    await seite.reload()
    zeilen = buchung_zeilen(seite)
    await expect(zeilen).to_have_count(3)
    await expect(zeilen.locator(".privat-kz")).to_have_count(1)
    await expect(zeilen.nth(1).locator(".privat-kz")).to_have_text("Privat bezahlt")
    assert await seite.locator("#buchungZeilen button").count() == 3, "die Zeile ist die einzige Schaltfläche"
    await oeffne_pruefen(seite, 1)
    await expect(privat_schalter(seite)).to_have_attribute("aria-checked", "true")
    await expect(seite.locator("#pruefSub .privat-kz")).to_have_text("Privat bezahlt")


async def test_7b_ac4_kennzeichen_auch_in_der_gruppe_ohne_pruefung_gebucht(pruef_seite):
    from conftest import buchung

    from belege import buchungen

    seite = await pruef_seite([buchung("sicher.pdf", gruende=(), stufe="sicher", stufe_grund="Regel")])
    buchungen.Speicher(seite.m.buchungen_db).setze_privat(seite.sha["sicher.pdf"], True, "2026-12-20T08:00:00+00:00")
    await seite.reload()
    await expect(seite.locator("#gebuchtZeilen .zeile .privat-kz")).to_have_text("Privat bezahlt")


async def test_7b_ac5_ohne_lieferant_oder_mit_debitor_kein_schalter(pruef_seite):
    from conftest import buchung

    seite = await pruef_seite([buchung("kunde.pdf", lieferant=10011, konto=4400)])
    await oeffne_pruefen(seite)
    await expect(seite.locator("#privatZeile")).to_be_hidden()


async def test_7b_ac6_fehler_schalter_springt_zurueck(pruef_seite):
    seite = await pruef_seite()
    await seite.route("**/privat", lambda r: r.fulfill(status=503, content_type="application/json", body='{"fehler":"datenbank"}'))
    await oeffne_pruefen(seite)
    await privat_schalter(seite).click()
    await expect(seite.locator("#pruefMeldung")).to_have_text("Das Markieren hat nicht geklappt. Bitte versuche es noch einmal.")
    await expect(privat_schalter(seite)).to_have_attribute("aria-checked", "false")
    await expect(seite.locator("#pruefSub .privat-kz")).to_have_count(0)


async def test_7b_ac7_stimmt_so_aendert_die_markierung_nicht(pruef_seite):
    seite = await pruef_seite()
    await oeffne_pruefen(seite)
    # Erst die Antwort auf das Speichern der Markierung abwarten: Das Häkchen springt sofort,
    # der Server ist dann noch nicht fertig, und „Stimmt so“ würde mit dem Speichern wetteifern (#307).
    async with seite.expect_response(lambda a: a.url.endswith("/privat") and a.request.method == "POST"):
        await privat_schalter(seite).click()
    await expect(privat_schalter(seite)).to_have_attribute("aria-checked", "true")
    await stimmt(seite).click()
    await expect(seite.locator("#pruefStand")).to_have_text("1 von 2")
    assert len(privat_posts(seite)) == 1
    assert privat_zeilen(seite) == [(seite.sha["hosting-4471.pdf"], 1)]


@pytest.mark.parametrize("groesse,schema", [(BREIT, "hell"), ((390, 844), "hell"), (BREIT, "dunkel")])
async def test_7b_ac8_tastatur_name_und_keine_ueberlaeufe(pruef_seite, groesse, schema):
    seite = await pruef_seite(groesse=groesse, schema=schema)
    await oeffne_pruefen(seite)
    schalter = privat_schalter(seite)
    await schalter.focus()
    await seite.keyboard.press("Space")
    await expect(schalter).to_have_attribute("aria-checked", "true")
    assert await seite.evaluate(KEIN_SEITLICHES_ROLLEN)
    box, vp = await seite.locator("#privatZeile").bounding_box(), seite.viewport_size
    assert box["x"] >= 0 and box["x"] + box["width"] <= vp["width"]
    farbe = await seite.evaluate("getComputedStyle(document.querySelector('#privatZeile small')).color")
    hintergrund = await seite.evaluate("getComputedStyle(document.querySelector('#privatZeile')).backgroundColor")
    assert farbe != hintergrund
# ==== #3 Auslieferung 2: Steuer von Hand aufteilen in der Prüfansicht (Spec steuer-aufteilen-oberflaeche, AC-1 bis AC-8) ==
#
# Vereinbarte Bausteine (die Umsetzung baut genau diese; Tests lesen nur darüber):
#   #aufteilen              Kasten „Steuer aufteilen“ in #pruefKasten (nur bei „mehrere“ mit Betrag > 0, sonst hidden/nicht da);
#                           ersetzt #mehrere (der alte Kasten ist dann weg), die Steuer-Auswahl (#steuerZeile) bleibt ausgeblendet
#   #aufteilen h3           Kopf „Steuer aufteilen“; #gesamtbetrag zeigt „Gesamtbetrag 39,25 €“ (Kopfzeile rechts)
#   #aufteilen .teil-zeile  eine Zeile je Satz; darin
#       select.teil-satz    Steuersatz (aria-label „Steuersatz“), Optionen „19 %“ (401), „7 %“ (402), „ohne Steuer“ ("");
#                           ein schon in anderer Zeile gewählter Satz ist hier option.disabled
#       input.teil-betrag   „Betrag mit Steuer“ (aria-label), Text, deutsches Format, mit oder ohne „€“
#       input.teil-steuer   „Steuer“ (aria-label), berechnet und überschreibbar; bei „ohne Steuer“ „0,00“ und readonly/disabled;
#                           überschrieben: Klasse „ueberschrieben“ am Feld
#       .teil-hinweis       nur bei überschriebener Steuer: „berechnet 1,40 €, von dir geändert“
#       button.teil-weg     „×“, aria-label „Entfernen“
#   #teilNeu                Knopf „+ Weiterer Steuersatz“ (weg, wenn alle drei Sätze gewählt sind)
#   #summen                 aria-live="polite", enthält #zusammen („Zusammen“-Wert, z. B. „17,85 €“) und #restbetrag
#                           („21,40 €“; Klasse „ok“ nur bei genau 0,00 €, sonst Warnfarbe)
#   #aufteilenMeldung       aria-live="polite", role bleibt frei; zeigt die Fehlermeldungen („Bitte einen Betrag wie 17,85
#                           eintragen.“, „Die Steuer darf höchstens 0,10 € von der Berechnung abweichen.“), sonst leer/hidden
#   #stimmt                 „Stimmt so“, disabled bis alles gilt; #pruefHinweis zeigt den neuen Hinweistext
#   Anfrage                 POST …/entscheiden mit {lieferant, konto, steuer: "mehrere", teile: [{schluessel, betrag, steuer}]},
#                           Beträge ganzzahlig in Cent, Reihenfolge der Zeilen

AUFTEILEN_HINWEIS = ("„Stimmt so“ geht, sobald der Restbetrag 0,00 € ist. Je Steuersatz entsteht eine eigene Buchungszeile.")
ALT_SATZ = "Das Aufteilen auf beide Steuersätze kommt in einem späteren Schritt."
ALT_HINWEIS = "„Stimmt so“ bestätigt Lieferant und Konto. Der Beleg bleibt für das Aufteilen vorgemerkt."
MELDUNG_ZAHL = "Bitte einen Betrag wie 17,85 eintragen."
MELDUNG_STEUER = "Die Steuer darf höchstens 0,10 € von der Berechnung abweichen."


def mehrere_beleg(name="baumarkt-mehrere.pdf", datum="2026-12-10", **kw):
    """Erfundener Beleg „Beispiel Baumarkt KG“ mit 7 % und 19 %, 39,25 €."""
    from conftest import buchung

    werte = {"lieferant": 70103, "konto": 4930, "schluessel": "mehrere", "saetze": ("7", "19"), "betrag": 3925,
             "gruende": ("Beleg hat mehrere Steuersätze",), "datum": datum, "rechnungsnummer": "B-77"}
    return buchung(name, **{**werte, **kw})


def teil_zeilen(seite):
    return seite.locator("#aufteilen .teil-zeile")


async def teil_tippen(seite, nr, feld, text):
    await teil_zeilen(seite).nth(nr).locator(f".teil-{feld}").fill(text)


async def teil_satz(seite, nr, label):
    await teil_zeilen(seite).nth(nr).locator("select.teil-satz").select_option(label=label)


async def pruefen_mit(pruef_seite, belege=None, **kw):
    seite = await pruef_seite([mehrere_beleg()] if belege is None else belege, **kw)
    seite.bodies = []
    seite.on("request", lambda a: seite.bodies.append(a.post_data_json)
             if a.method == "POST" and a.url.endswith("/entscheiden") else None)
    await oeffne_pruefen(seite)
    return seite


async def voll_aufteilen(seite):
    """7 % 21,40 € und 19 % 17,85 €: Restbetrag 0,00 €."""
    await teil_tippen(seite, 0, "betrag", "21,40")
    await teil_tippen(seite, 1, "betrag", "17,85")


# ---- #3b AC-1: der Kasten erscheint -----------------------------------------------------------------------------

async def test_3b_ac1_kasten_mit_gesamtbetrag_zeilen_und_restbetrag(pruef_seite):
    seite = await pruefen_mit(pruef_seite)
    p = seite.locator("#pruefen")
    kasten = p.locator("#aufteilen")
    await expect(kasten).to_be_visible()
    await expect(kasten.get_by_text("Steuer aufteilen", exact=True)).to_be_visible()
    await expect(kasten.locator("#gesamtbetrag")).to_have_text("Gesamtbetrag 39,25 €")
    await expect(teil_zeilen(seite)).to_have_count(2)
    assert await teil_zeilen(seite).locator("select.teil-satz").evaluate_all("l => l.map(s => s.value)") == ["402", "401"]
    assert await teil_zeilen(seite).locator(".teil-betrag").evaluate_all("l => l.map(i => i.value)") == ["", ""]
    await expect(kasten.locator("#restbetrag")).to_have_text("39,25 €")
    await expect(kasten.locator("#zusammen")).to_have_text("0,00 €")
    await expect(stimmt(seite)).to_be_disabled()
    await expect(p.locator("#steuerZeile")).to_be_hidden()
    await expect(p.locator("#mehrere")).to_be_hidden()
    await expect(p.get_by_text(ALT_SATZ, exact=True)).to_be_hidden()
    await expect(p.get_by_text(ALT_HINWEIS, exact=True)).to_have_count(0)
    await expect(p.locator("#pruefHinweis")).to_have_text(AUFTEILEN_HINWEIS)


async def test_3b_ac1_beschriftungen_und_tastatur(pruef_seite):
    seite = await pruefen_mit(pruef_seite)
    zeile1 = teil_zeilen(seite).nth(0)
    await expect(zeile1.locator("select.teil-satz")).to_have_attribute("aria-label", "Steuersatz")
    await expect(zeile1.locator(".teil-betrag")).to_have_attribute("aria-label", "Betrag mit Steuer")
    await expect(zeile1.locator(".teil-steuer")).to_have_attribute("aria-label", "Steuer")
    await expect(zeile1.locator("button.teil-weg")).to_have_attribute("aria-label", "Entfernen")
    await expect(seite.locator("#aufteilen #teilNeu")).to_have_text("+ Weiterer Steuersatz")
    await expect(seite.locator("#summen")).to_have_attribute("aria-live", "polite")
    await expect(seite.locator("#aufteilenMeldung")).to_have_attribute("aria-live", "polite")
    await zeile1.locator("select.teil-satz").focus()
    # WebKit (macOS-Voreinstellung) lässt Tab nicht auf Knöpfen halten; dort gilt die Reihenfolge bis zum Steuerfeld
    for erwartet in (".teil-betrag", ".teil-steuer") + ((".teil-weg",) if seite.art != "webkit" else ()):
        await seite.keyboard.press("Tab")
        assert await seite.evaluate("(s) => document.activeElement.matches(s) && "
                                    "!!document.activeElement.closest('.teil-zeile')", erwartet), erwartet


async def test_3b_ac1_texte_aus_texte_de(pruef_seite):
    from belege import texte_de

    erwartet = {"pruefen.aufteilen.titel": "Steuer aufteilen", "pruefen.aufteilen.gesamt": "Gesamtbetrag {betrag}",
                "pruefen.aufteilen.satz": "Steuersatz", "pruefen.aufteilen.betrag": "Betrag mit Steuer",
                "pruefen.aufteilen.steuer": "Steuer", "pruefen.aufteilen.neu": "+ Weiterer Steuersatz",
                "pruefen.aufteilen.zusammen": "Zusammen", "pruefen.aufteilen.rest": "Restbetrag",
                "pruefen.aufteilen.berechnet": "berechnet {betrag}, von dir geändert",
                "pruefen.aufteilen.weg": "Entfernen", "pruefen.aufteilen.hinweis": AUFTEILEN_HINWEIS,
                "pruefen.aufteilen.abweichung": MELDUNG_STEUER, "pruefen.aufteilen.zahl": MELDUNG_ZAHL}
    texte = {k: v for d in (getattr(texte_de, n) for n in dir(texte_de) if isinstance(getattr(texte_de, n), dict))
             for k, v in d.items()}
    assert {k: texte.get(k) for k in erwartet} == erwartet


# ---- #3b AC-2: Rechnen ------------------------------------------------------------------------------------------

async def test_3b_ac2_betrag_rechnet_steuer_zusammen_und_rest(pruef_seite):
    seite = await pruefen_mit(pruef_seite)
    await teil_tippen(seite, 1, "betrag", "17,85")
    await expect(teil_zeilen(seite).nth(1).locator(".teil-steuer")).to_have_value(re.compile(r"^2,85( €)?$"))
    await expect(seite.locator("#zusammen")).to_have_text("17,85 €")
    await expect(seite.locator("#restbetrag")).to_have_text("21,40 €")
    await expect(seite.locator("#restbetrag")).not_to_have_class(re.compile(r"\bok\b"))
    await expect(stimmt(seite)).to_be_disabled()
    await teil_tippen(seite, 0, "betrag", "21,40 €")
    await expect(seite.locator("#restbetrag")).to_have_text("0,00 €")
    await expect(seite.locator("#restbetrag")).to_have_class(re.compile(r"\bok\b"))
    await expect(teil_zeilen(seite).nth(0).locator(".teil-steuer")).to_have_value(re.compile(r"^1,40( €)?$"))
    await expect(stimmt(seite)).to_be_enabled()


async def test_3b_ac2_ohne_steuer_ist_null_und_nicht_aenderbar(pruef_seite):
    seite = await pruefen_mit(pruef_seite)
    await teil_satz(seite, 0, "ohne Steuer")
    await teil_tippen(seite, 0, "betrag", "10,00")
    steuer = teil_zeilen(seite).nth(0).locator(".teil-steuer")
    await expect(steuer).to_have_value(re.compile(r"^0,00( €)?$"))
    assert await steuer.evaluate("e => e.readOnly || e.disabled")


async def test_3b_ac2_satzwechsel_rechnet_neu(pruef_seite):
    seite = await pruefen_mit(pruef_seite)
    await teil_tippen(seite, 0, "betrag", "10,70")
    await expect(teil_zeilen(seite).nth(0).locator(".teil-steuer")).to_have_value(re.compile(r"^0,70( €)?$"))
    await teil_satz(seite, 0, "ohne Steuer")
    await expect(teil_zeilen(seite).nth(0).locator(".teil-steuer")).to_have_value(re.compile(r"^0,00( €)?$"))


# ---- #3b AC-3: Steuer überschreiben -----------------------------------------------------------------------------

async def test_3b_ac3_ueberschreiben_bis_zehn_cent_dann_meldung_und_neu_rechnen(pruef_seite):
    seite = await pruefen_mit(pruef_seite)
    await voll_aufteilen(seite)
    zeile = teil_zeilen(seite).nth(0)
    steuer = zeile.locator(".teil-steuer")
    await expect(steuer).to_have_value(re.compile(r"^1,40( €)?$"))
    await steuer.fill("1,41")
    await expect(steuer).to_have_value(re.compile(r"^1,41( €)?$"))
    await expect(steuer).to_have_class(re.compile(r"\bueberschrieben\b"))
    await expect(zeile.locator(".teil-hinweis")).to_have_text("berechnet 1,40 €, von dir geändert")
    await expect(seite.locator("#aufteilenMeldung")).not_to_contain_text(MELDUNG_STEUER)
    await expect(stimmt(seite)).to_be_enabled()
    await steuer.fill("1,60")
    await expect(seite.locator("#aufteilenMeldung")).to_have_text(MELDUNG_STEUER)
    await expect(stimmt(seite)).to_be_disabled()
    await steuer.fill("1,41")
    await expect(stimmt(seite)).to_be_enabled()
    await teil_tippen(seite, 0, "betrag", "20,00")  # Betrag ändern: neu rechnen, Überschreiben aufgehoben
    await expect(steuer).to_have_value(re.compile(r"^1,31( €)?$"))
    await expect(steuer).not_to_have_class(re.compile(r"\bueberschrieben\b"))
    await expect(zeile.locator(".teil-hinweis")).not_to_be_visible()


async def test_3b_ac3_satzwechsel_hebt_ueberschreiben_auf(pruef_seite):
    seite = await pruefen_mit(pruef_seite)
    await teil_tippen(seite, 1, "betrag", "17,85")
    await teil_tippen(seite, 1, "steuer", "2,90")
    steuer = teil_zeilen(seite).nth(1).locator(".teil-steuer")
    await expect(steuer).to_have_class(re.compile(r"\bueberschrieben\b"))
    await teil_satz(seite, 1, "ohne Steuer")
    await expect(steuer).to_have_value(re.compile(r"^0,00( €)?$"))
    await expect(steuer).not_to_have_class(re.compile(r"\bueberschrieben\b"))
    await teil_satz(seite, 1, "19 %")
    await expect(steuer).to_have_value(re.compile(r"^2,85( €)?$"))


# ---- #3b AC-4: Absenden und Speicher (Ende zu Ende) -------------------------------------------------------------

async def test_3b_ac4_stimmt_so_schickt_teile_in_cent_und_speichert_sie(pruef_seite):
    from datetime import date

    from belege import buchungen

    seite = await pruefen_mit(pruef_seite)
    await voll_aufteilen(seite)
    await teil_tippen(seite, 0, "steuer", "1,41")
    await stimmt(seite).click()
    await expect(seite.get_by_text("Alle Buchungen geprüft.", exact=True)).to_be_visible()
    await expect(buchung_zeilen(seite)).to_have_count(0)
    assert seite.bodies == [{"lieferant": 70103, "konto": 4930, "steuer": "mehrere",
                             "teile": [{"schluessel": "402", "betrag": 2140, "steuer": 141},
                                       {"schluessel": "401", "betrag": 1785, "steuer": 285}]}]
    sha = seite.sha["baumarkt-mehrere.pdf"]
    [(s, art, konto, gegenkonto, schluessel)] = entscheidungen(seite)
    assert (s, art, konto, gegenkonto, schluessel) == (sha, "bestaetigt", 70103, 4930, None)  # Steuer wird bei „mehrere“ nicht als Schlüssel entschieden
    gebucht, offen = buchungen.Speicher(seite.m.buchungen_db).gebuchte(date(2026, 10, 1), date(2026, 12, 31), {sha: "rechnung"})
    [b] = [g for g in gebucht if g["sha256"] == sha]
    assert b["teile"] == [{"schluessel": "402", "betrag": 2140, "steuer": 141},
                          {"schluessel": "401", "betrag": 1785, "steuer": 285}] and b["geprueft"]
    assert not offen


async def test_3b_ac4_betrag_aus_text_ganzzahlig_ohne_gleitkomma(pruef_seite):
    seite = await pruefen_mit(pruef_seite, [mehrere_beleg(betrag=3003)])
    await teil_tippen(seite, 0, "betrag", "10,10 €")
    await teil_tippen(seite, 1, "betrag", "19,93")  # 10,10 + 19,93 = 30,03 (Gleitkomma gäbe 30,029999…)
    await expect(seite.locator("#restbetrag")).to_have_text("0,00 €")
    await stimmt(seite).click()
    await expect(seite.get_by_text("Alle Buchungen geprüft.", exact=True)).to_be_visible()
    teile = seite.bodies[0]["teile"]
    assert [(t["schluessel"], t["betrag"]) for t in teile] == [("402", 1010), ("401", 1993)]
    assert all(type(t["betrag"]) is int and type(t["steuer"]) is int for t in teile)


# ---- #3b AC-5: ungültige Eingaben -------------------------------------------------------------------------------

async def test_3b_ac5_satz_nicht_doppelt_und_weiterer_satz_nur_frei(pruef_seite):
    seite = await pruefen_mit(pruef_seite)
    zeile2 = teil_zeilen(seite).nth(1).locator("select.teil-satz")
    sperren = await zeile2.evaluate("s => [...s.options].filter(o => o.disabled).map(o => o.text)")
    assert sperren == ["7 %"]
    neu = seite.locator("#teilNeu")
    await expect(neu).to_have_text("+ Weiterer Steuersatz")
    await neu.click()
    await expect(teil_zeilen(seite)).to_have_count(3)
    assert await teil_zeilen(seite).nth(2).locator("select.teil-satz").input_value() == "offen"  # #482: nichts geraten
    await expect(neu).to_be_hidden()
    await teil_zeilen(seite).nth(2).locator("button.teil-weg").click()
    await expect(teil_zeilen(seite)).to_have_count(2)
    await expect(neu).to_be_visible()


async def test_3b_ac5_keine_zahl_oder_null_sperrt_stimmt_so(pruef_seite):
    seite = await pruefen_mit(pruef_seite)
    await teil_tippen(seite, 0, "betrag", "abc")
    await expect(seite.locator("#aufteilenMeldung")).to_have_text(MELDUNG_ZAHL)
    await expect(stimmt(seite)).to_be_disabled()
    await teil_tippen(seite, 0, "betrag", "39,25")
    await expect(seite.locator("#aufteilenMeldung")).not_to_contain_text(MELDUNG_ZAHL)
    await expect(seite.locator("#restbetrag")).to_have_text("0,00 €")
    await expect(stimmt(seite)).to_be_disabled()  # die zweite Zeile hat keinen Betrag > 0 (Spec: gesperrt)
    await teil_zeilen(seite).nth(1).locator("button.teil-weg").click()
    await expect(stimmt(seite)).to_be_enabled()
    await seite.locator("#teilNeu").click()
    await teil_tippen(seite, 1, "betrag", "0")
    await expect(stimmt(seite)).to_be_disabled()
    await teil_tippen(seite, 1, "betrag", "-1,00")
    await expect(stimmt(seite)).to_be_disabled()


async def test_3b_ac5_zeile_entfernt_aendert_rest(pruef_seite):
    seite = await pruefen_mit(pruef_seite)
    await voll_aufteilen(seite)
    await teil_zeilen(seite).nth(1).locator("button.teil-weg").click()
    await expect(teil_zeilen(seite)).to_have_count(1)
    await expect(seite.locator("#restbetrag")).to_have_text("17,85 €")
    await expect(stimmt(seite)).to_be_disabled()


# ---- #3b AC-6: Absicherung, nichts ändert sich für andere Belege -------------------------------------------------

async def test_3b_ac6_ein_steuersatz_ohne_kasten(pruef_seite):
    seite = await pruef_seite()
    await oeffne_pruefen(seite)
    await expect(seite.locator("#aufteilen")).to_be_hidden()
    await expect(seite.locator("#pruefen").get_by_label("Steuer", exact=True)).to_be_visible()
    await stimmt(seite).click()
    await expect(seite.locator("#pruefStand")).to_have_text("1 von 2")
    assert [e[1] for e in entscheidungen(seite)] == ["bestaetigt"]


async def test_3b_ac6_mehrere_ohne_betrag_ohne_kasten_wie_heute(pruef_seite):
    ohne = {**mehrere_beleg(), "betrag": None}  # PDF mit Betrag, der Vorschlag kennt ihn aber nicht
    seite = await pruef_seite([ohne])
    await oeffne_pruefen(seite)
    await expect(seite.locator("#aufteilen")).to_be_hidden()
    await expect(seite.locator("#pruefen").get_by_label("Steuer", exact=True)).to_be_hidden()


# ---- #3b AC-7: Zustand gehört zum Beleg -------------------------------------------------------------------------

async def test_3b_ac7_blaettern_setzt_den_zustand_aus_dem_vorschlag_neu(pruef_seite):
    zweiter = {**mehrere_beleg("tischler-mehrere.pdf", datum="2026-12-05", lieferant=70104, konto=4650),
               "teile": [["402", 2140], ["401", 1785]]}
    seite = await pruefen_mit(pruef_seite, [mehrere_beleg(datum="2026-12-10"), zweiter])
    await expect(seite.locator("#pruefStand")).to_have_text("1 von 2")
    await teil_tippen(seite, 0, "betrag", "5,00")
    await expect(seite.locator("#restbetrag")).to_have_text("34,25 €")
    await seite.locator("#pruefNach").click()
    await expect(seite.locator("#pruefStand")).to_have_text("2 von 2")
    betraege = await teil_zeilen(seite).locator(".teil-betrag").evaluate_all("l => l.map(i => i.value.replace(' €', ''))")
    assert betraege == ["21,40", "17,85"]
    await expect(seite.locator("#restbetrag")).to_have_text("0,00 €")
    await seite.locator("#pruefVor").click()
    await expect(seite.locator("#pruefStand")).to_have_text("1 von 2")
    betraege = await teil_zeilen(seite).locator(".teil-betrag").evaluate_all("l => l.map(i => i.value)")
    assert betraege == ["", ""]
    await expect(seite.locator("#restbetrag")).to_have_text("39,25 €")
    await expect(stimmt(seite)).to_be_disabled()


# ---- #3b AC-8: schmal und breit, hell und dunkel ----------------------------------------------------------------

@pytest.mark.parametrize("schema", ["hell", "dunkel"])
@pytest.mark.parametrize("groesse", [HANDY, BREIT], ids=["390", "breit"])
async def test_3b_ac8_kein_seitliches_rollen_44_px_und_lesbarer_restbetrag(pruef_seite, groesse, schema):
    seite = await pruef_seite([mehrere_beleg()], groesse=groesse, schema=schema)
    await oeffne_pruefen(seite)
    await expect(seite.locator("#aufteilen")).to_be_visible()
    assert await seite.evaluate(KEIN_SEITLICHES_ROLLEN)
    await teil_tippen(seite, 0, "betrag", "abc")
    for ort in (teil_zeilen(seite).locator("select.teil-satz"), teil_zeilen(seite).locator(".teil-betrag"),
                teil_zeilen(seite).locator(".teil-steuer"), teil_zeilen(seite).locator("button.teil-weg"),
                seite.locator("#teilNeu"), seite.locator("#stimmt")):
        for i in range(await ort.count()):
            await ort.nth(i).scroll_into_view_if_needed()
            assert (await ort.nth(i).bounding_box())["height"] >= 43.99, str(ort)
    for ort in (seite.locator("#restbetrag"), seite.locator("#aufteilenMeldung"), seite.locator("#zusammen")):
        assert await ort.evaluate(KONTRAST) >= 4.5, (schema, str(ort))
    await teil_tippen(seite, 0, "betrag", "21,40")
    await teil_tippen(seite, 1, "betrag", "17,85")
    await expect(seite.locator("#restbetrag")).to_have_class(re.compile(r"\bok\b"))
    assert await seite.locator("#restbetrag").evaluate(KONTRAST) >= 4.5, schema
    await teil_zeilen(seite).nth(0).locator(".teil-steuer").fill("1,41")
    assert await seite.evaluate(KEIN_SEITLICHES_ROLLEN)


# ---- #3b Befunde der Gegenprüfung -------------------------------------------------------------------------------

async def test_3b_f002_leerzeichen_in_der_zahl_ungueltig_am_rand_egal(pruef_seite):
    seite = await pruefen_mit(pruef_seite)
    for text in ("17 85", "1 234,50"):
        await teil_tippen(seite, 0, "betrag", text)
        await expect(seite.locator("#aufteilenMeldung")).to_have_text(MELDUNG_ZAHL)
        await expect(stimmt(seite)).to_be_disabled()
    await teil_tippen(seite, 0, "betrag", "\u00a0 21,40\u00a0€ ")
    await expect(seite.locator("#aufteilenMeldung")).to_have_text("")
    await expect(seite.locator("#zusammen")).to_have_text("21,40 €")


async def test_3b_f003_gleiche_steuer_ist_keine_aenderung(pruef_seite):
    seite = await pruefen_mit(pruef_seite)
    await teil_tippen(seite, 0, "betrag", "21,40")
    steuer, zeile = teil_zeilen(seite).nth(0).locator(".teil-steuer"), teil_zeilen(seite).nth(0)
    await steuer.fill("1,41")
    await expect(zeile.locator(".teil-hinweis")).to_have_text("berechnet 1,40 €, von dir geändert")
    await steuer.fill("1,40")
    await expect(steuer).not_to_have_class(re.compile(r"\bueberschrieben\b"))
    await expect(zeile.locator(".teil-hinweis")).not_to_be_visible()


# ---- #16 Prüfansicht per Tastatur, Tooltips an Knöpfen mit Kürzel (ADR-0017) -------------------------------------

async def test_16_pfeile_und_jk_blaettern_in_der_pruefansicht(pruef_seite):
    seite = await pruef_seite()
    await oeffne_pruefen(seite)
    stand = seite.locator("#pruefStand")
    await expect(stand).to_have_text("1 von 3")
    await seite.locator("#stimmt").blur()  # kein Eingabefeld im Fokus
    for taste, erwartet in (("ArrowRight", "2 von 3"), ("j", "3 von 3"), ("ArrowRight", "3 von 3"),
                            ("ArrowLeft", "2 von 3"), ("k", "1 von 3"), ("ArrowLeft", "1 von 3")):
        await seite.keyboard.press(taste)
        await expect(stand).to_have_text(erwartet)


async def test_16_in_eingabefeldern_wird_nicht_geblaettert(pruef_seite):
    seite = await pruef_seite()
    await oeffne_pruefen(seite)
    feld = seite.locator("#wahlLieferant")
    await feld.focus()
    for taste in ("ArrowRight", "j", "k", "ArrowLeft"):
        await seite.keyboard.press(taste)
    await expect(seite.locator("#pruefStand")).to_have_text("1 von 3")



async def test_372_auswahl_lieferant_alphabetisch(pruef_seite):
    """#372: Die Auswahl „Lieferant“ steht alphabetisch (nicht nach interner Nummer), „Konto“ nach Nummer."""
    seite = await pruef_seite()
    await oeffne_pruefen(seite)
    texte = "l => l.map(o => o.textContent)"
    assert await seite.locator("#wahlLieferant option").evaluate_all(texte) == [
        "Bitte wählen …", "Neuer Lieferant …", "Beispiel Baumarkt KG", "Beispiel Feinkost GmbH", "Beispiel Hosting GmbH",
        "Beispiel Mobilfunk AG"]
    assert await seite.locator("#wahlKonto option").evaluate_all(texte) == [
        "Bitte wählen …", "Bewirtung", "Telefon und Internet", "Bürobedarf", "Software und Lizenzen"]

async def test_16_blaetterknoepfe_haben_tooltip_mit_kuerzel(pruef_seite):
    seite = await pruef_seite()
    await oeffne_pruefen(seite)
    await expect(seite.locator("#pruefVor")).to_have_attribute("title", "Vorige Buchung (←)")
    await expect(seite.locator("#pruefNach")).to_have_attribute("title", "Nächste Buchung (→)")


async def test_16_uebersicht_nennt_die_kuerzel_der_pruefansicht(pruef_seite):
    seite = await pruef_seite()
    await oeffne_pruefen(seite)
    await seite.keyboard.press("?")
    dialog = seite.locator("#hilfe")
    await expect(dialog).to_be_visible()
    await expect(dialog.get_by_text("Vorige / nächste Buchung", exact=True)).to_be_visible()
    tasten = await dialog.locator("kbd").all_text_contents()
    for t in ("←", "→"):
        assert t in tasten, t


async def test_16_jeder_knopf_mit_kuerzel_hat_einen_tooltip(pruef_seite):
    seite = await pruef_seite()
    await oeffne_pruefen(seite)
    fehlt = await seite.evaluate("""() => [...document.querySelectorAll('button, a')]
        .filter(e => e.querySelector('kbd') || e.dataset.kz)
        .map(e => [e.id, e.title, e.dataset.kz || [...e.querySelectorAll('kbd')].map(k => k.textContent).join('')])
        .filter(([, t, kz]) => !t || !t.includes('(' + kz + ')') && !t.includes('(' + kz.toLowerCase() + ')'))""")
    assert fehlt == [], fehlt
    ids = await seite.evaluate("() => [...document.querySelectorAll('button, a')].filter(e => e.querySelector('kbd') || e.dataset.kz).map(e => e.id)")
    for i in ("pruefVor", "pruefNach", "archivieren", "weglassen", "ansehen", "tasten", "frageJa", "frageNein", "hilfeZu"):
        assert i in ids, i


# ==== #8 Auslieferung 2: Aufteilen auf mehrere Gegenkonten in der Prüfansicht (Spec gegenkonto-aufteilen-oberflaeche) ====
#
# Vereinbarte Bausteine (Entwurf A; Tests lesen nur darüber):
#   #kontoZeile             Zeile „Konto“ (Auswahl #wahlKonto)
#   #kontenLink             Knopf „Auf mehrere Konten aufteilen“ direkt unter #kontoZeile; nur bei einem Steuersatz und
#                           Betrag > 0, sonst hidden; bei offenem Kasten ebenfalls hidden
#   #konten                 Kasten „Konto aufteilen“ (h3), #kontenGesamt „Gesamtbetrag 119,00 €“
#   #konten .konto-zeile    eine Zeile je Konto; darin select.konto-wahl (aria-label „Konto“, erste Option
#                           „– bitte wählen –“ mit Wert ""), input.konto-betrag (aria-label „Betrag mit Steuer“),
#                           button.konto-weg „×“ (aria-label „Entfernen“)
#   #kontoNeu               „+ Weiteres Konto“
#   #kontenSteuer           „Steuer: 19 % Vorsteuer, wie beim Beleg“
#   #kontenZusammen, #kontenRest   Werte zu „Zusammen“ und „Restbetrag“; #kontenRest Klasse „ok“ nur bei 0,00 €
#   #kontenMeldung          Grund, warum „Stimmt so“ noch nicht geht, sonst leer
#   #kontenAufheben         „Aufteilung aufheben“
#   Anfrage                 POST …/entscheiden mit {lieferant, konto: Vorschlagskonto, steuer: Schlüssel des Belegs,
#                           teile: [{gegenkonto, betrag in Cent}]}

BITTE_WAEHLEN = "– bitte wählen –"
KONTEN_HINWEIS = "„Stimmt so“ geht, sobald der Restbetrag 0,00 € ist. Je Konto entsteht eine eigene Buchungszeile."
REGEL_HINWEIS = "Änderst du etwas, merkt sich das Programm das: Es gilt ab jetzt für alle Belege von Beispiel Baumarkt KG."
KONTEN_MELDUNG = {"konto": "Bitte für jede Zeile ein Konto wählen.", "doppelt": "Jedes Konto darf nur einmal vorkommen.",
                  "betrag": "Bitte für jede Zeile einen Betrag über 0,00 € eintragen.",
                  "rest": "Der Restbetrag muss 0,00 € sein."}


def baumarkt_119(name="baumarkt-119.pdf", datum="2026-12-10", **kw):
    """Erfundener Beleg „Beispiel Baumarkt KG“, 119,00 €, 19 %, Vorschlag Bürobedarf (4930)."""
    from conftest import buchung

    return buchung(name, **{"lieferant": 70103, "konto": 4930, "datum": datum, "betrag": 11900, "rechnungsnummer": "B-119",
                            **kw})


def konto_zeilen(seite):
    return seite.locator("#konten .konto-zeile")


async def konto_setzen(seite, nr, konto=None, betrag=None):
    zeile = konto_zeilen(seite).nth(nr)
    if konto is not None:
        await zeile.locator("select.konto-wahl").select_option(label=konto)
    if betrag is not None:
        await zeile.locator(".konto-betrag").fill(betrag)


async def konten_oeffnen(seite):
    await seite.locator("#kontenLink").click()
    await expect(seite.locator("#konten")).to_be_visible()


def regeln(seite):
    import sqlite3

    db = sqlite3.connect(seite.m.buchungen_db)
    try:
        return db.execute("SELECT konto, gegenkonto, schluessel FROM regel").fetchall()
    finally:
        db.close()


async def wie_ohne_aufteilen(seite):
    """AC-1: Konto- und Steuer-Zeile, Link, Regel-Hinweis, kein Kasten."""
    p = seite.locator("#pruefen")
    await expect(p.locator("#konten")).to_be_hidden()
    await expect(p.locator("#kontoZeile")).to_be_visible()
    await expect(p.locator("#steuerZeile")).to_be_visible()
    await expect(p.locator("#kontenLink")).to_be_visible()
    await expect(p.locator("#kontenLink")).to_have_text("Auf mehrere Konten aufteilen")
    await expect(p.locator("#pruefHinweis")).to_have_text(REGEL_HINWEIS)


# ---- #8 AC-1: Link unter dem Konto ------------------------------------------------------------------------------

async def test_8_ac1_link_unter_dem_konto_bei_einem_satz_mit_betrag(pruef_seite):
    seite = await pruefen_mit(pruef_seite, [baumarkt_119()])
    await wie_ohne_aufteilen(seite)
    await expect(stimmt(seite)).to_be_enabled()
    konto = await seite.locator("#kontoZeile").bounding_box()
    link = await seite.locator("#kontenLink").bounding_box()
    steuer = await seite.locator("#steuerZeile").bounding_box()
    assert konto["y"] + konto["height"] <= link["y"] + 1 and link["y"] + link["height"] <= steuer["y"] + 1
    assert link["height"] >= 43.99


async def test_8_ac1_kein_link_bei_mehreren_saetzen_oder_ohne_betrag(pruef_seite):
    ohne = {**baumarkt_119("ohne-betrag.pdf", datum="2026-12-05"), "betrag": None}
    seite = await pruefen_mit(pruef_seite, [mehrere_beleg(datum="2026-12-10"), ohne])
    await expect(seite.locator("#aufteilen")).to_be_visible()
    await expect(seite.locator("#kontenLink")).to_be_hidden()
    await seite.locator("#pruefNach").click()
    await expect(seite.locator("#pruefStand")).to_have_text("2 von 2")
    await expect(seite.locator("#kontoZeile")).to_be_visible()
    await expect(seite.locator("#kontenLink")).to_be_hidden()


async def test_8_ac1_kein_link_ohne_vorschlagskonto(pruef_seite):
    """Befund F001: ohne Vorschlagskonto kein Link (sonst bliebe „Stimmt so“ im Kasten gesperrt)."""
    seite = await pruefen_mit(pruef_seite, [baumarkt_119(konto=None)])
    await expect(seite.locator("#kontoZeile")).to_be_visible()
    await expect(seite.locator("#wahlKonto")).to_have_value("")
    await expect(seite.locator("#kontenLink")).to_be_hidden()
    await expect(seite.locator("#konten")).to_be_hidden()


async def test_8_ac1_texte_aus_texte_de(pruef_seite):
    from belege import texte_de

    erwartet = {"pruefen.konten.link": "Auf mehrere Konten aufteilen", "pruefen.konten.titel": "Konto aufteilen",
                "pruefen.konten.konto": "Konto", "pruefen.konten.waehlen": BITTE_WAEHLEN,
                "pruefen.konten.neu": "+ Weiteres Konto", "pruefen.konten.steuer": "Steuer: {steuer}, wie beim Beleg",
                "pruefen.konten.aufheben": "Aufteilung aufheben", "pruefen.konten.hinweis": KONTEN_HINWEIS,
                **{"pruefen.konten.meldung." + k: v for k, v in KONTEN_MELDUNG.items()}}
    assert {k: texte_de.TEXTE.get(k) for k in erwartet} == erwartet


# ---- #8 AC-2: der Kasten „Konto aufteilen“ ----------------------------------------------------------------------

async def test_8_ac2_kasten_mit_gesamtbetrag_zwei_zeilen_und_steuer_des_belegs(pruef_seite):
    seite = await pruefen_mit(pruef_seite, [baumarkt_119()])
    await konten_oeffnen(seite)
    p, kasten = seite.locator("#pruefen"), seite.locator("#konten")
    await expect(kasten.get_by_role("heading", name="Konto aufteilen", exact=True)).to_be_visible()
    await expect(kasten.locator("#kontenGesamt")).to_have_text("Gesamtbetrag 119,00 €")
    await expect(konto_zeilen(seite)).to_have_count(2)
    wahl = konto_zeilen(seite).locator("select.konto-wahl")
    assert await wahl.evaluate_all("l => l.map(s => [s.value, s.selectedOptions[0].text])") == [["", BITTE_WAEHLEN]] * 2
    optionen = await wahl.nth(0).evaluate("s => [...s.options].map(o => o.text)")
    assert optionen[0] == BITTE_WAEHLEN and {"Bürobedarf", "Software und Lizenzen", "Bewirtung"} <= set(optionen)
    assert await konto_zeilen(seite).locator(".konto-betrag").evaluate_all("l => l.map(i => i.value)") == ["", ""]
    zeile1 = konto_zeilen(seite).nth(0)
    await expect(zeile1.locator("select.konto-wahl")).to_have_attribute("aria-label", "Konto")
    await expect(zeile1.locator(".konto-betrag")).to_have_attribute("aria-label", "Betrag mit Steuer")
    await expect(zeile1.locator("button.konto-weg")).to_have_attribute("aria-label", "Entfernen")
    await expect(kasten.locator("#kontoNeu")).to_have_text("+ Weiteres Konto")
    await expect(kasten.get_by_text("Zusammen", exact=True)).to_be_visible()
    await expect(kasten.locator("#kontenZusammen")).to_have_text("0,00 €")
    await expect(kasten.get_by_text("Restbetrag", exact=True)).to_be_visible()
    await expect(kasten.locator("#kontenRest")).to_have_text("119,00 €")
    await expect(kasten.locator("#kontenSteuer")).to_have_text("Steuer: 19 % Vorsteuer, wie beim Beleg")
    await expect(p.locator("#kontenAufheben")).to_have_text("Aufteilung aufheben")
    await expect(p.locator("#kontenAufheben")).to_be_visible()
    await expect(p.locator("#kontoZeile")).to_be_hidden()
    await expect(p.locator("#steuerZeile")).to_be_hidden()
    await expect(p.locator("#kontenLink")).to_be_hidden()
    await expect(p.get_by_text(REGEL_HINWEIS, exact=True)).to_have_count(0)
    await expect(p.locator("#pruefHinweis")).to_have_text(KONTEN_HINWEIS)
    await expect(p.locator("#aufteilen")).to_be_hidden()
    await expect(stimmt(seite)).to_be_disabled()


async def test_8_ac2_steuer_hinweis_nennt_den_satz_des_belegs_und_weiteres_konto(pruef_seite):
    seite = await pruefen_mit(pruef_seite, [baumarkt_119(schluessel="402", saetze=("7",))])
    await konten_oeffnen(seite)
    await expect(seite.locator("#kontenSteuer")).to_have_text("Steuer: 7 % Vorsteuer, wie beim Beleg")
    await seite.locator("#kontoNeu").click()
    await expect(konto_zeilen(seite)).to_have_count(3)
    assert await konto_zeilen(seite).nth(2).locator("select.konto-wahl").input_value() == ""


@pytest.mark.parametrize("groesse", [HANDY, BREIT], ids=["390", "breit"])
async def test_8_ac2_schmal_und_breit_ohne_seitliches_rollen(pruef_seite, groesse):
    seite = await pruefen_mit(pruef_seite, [baumarkt_119()], groesse=groesse)
    await konten_oeffnen(seite)
    await konto_setzen(seite, 0, "Software und Lizenzen", "80,00")
    assert await seite.evaluate(KEIN_SEITLICHES_ROLLEN)
    for ort in (konto_zeilen(seite).locator("select.konto-wahl"), konto_zeilen(seite).locator(".konto-betrag"),
                konto_zeilen(seite).locator("button.konto-weg"), seite.locator("#kontoNeu"), seite.locator("#kontenAufheben")):
        for i in range(await ort.count()):
            await ort.nth(i).scroll_into_view_if_needed()
            assert (await ort.nth(i).bounding_box())["height"] >= 43.99, str(ort)


# ---- #8 AC-3: live rechnen, „Stimmt so“ erst wenn alles gilt ----------------------------------------------------

async def test_8_ac3_zusammen_und_restbetrag_live_stimmt_so_erst_bei_null(pruef_seite):
    seite = await pruefen_mit(pruef_seite, [baumarkt_119()])
    await konten_oeffnen(seite)
    await konto_setzen(seite, 0, "Bürobedarf", "80,00")
    await konto_setzen(seite, 1, "Software und Lizenzen")
    await expect(seite.locator("#kontenZusammen")).to_have_text("80,00 €")
    await expect(seite.locator("#kontenRest")).to_have_text("39,00 €")
    await expect(seite.locator("#kontenRest")).not_to_have_class(re.compile(r"\bok\b"))
    await expect(stimmt(seite)).to_be_disabled()
    await konto_setzen(seite, 1, betrag="39,00 €")
    await expect(seite.locator("#kontenZusammen")).to_have_text("119,00 €")
    await expect(seite.locator("#kontenRest")).to_have_text("0,00 €")
    await expect(seite.locator("#kontenRest")).to_have_class(re.compile(r"\bok\b"))
    await expect(seite.locator("#kontenMeldung")).to_have_text("")
    await expect(stimmt(seite)).to_be_enabled()
    await konto_setzen(seite, 1, betrag="40,00")
    await expect(seite.locator("#kontenRest")).to_have_text("-1,00 €")
    await expect(seite.locator("#kontenMeldung")).to_have_text(KONTEN_MELDUNG["rest"])
    await expect(stimmt(seite)).to_be_disabled()


async def test_8_ac3_gruende_stehen_als_meldung_im_kasten(pruef_seite):
    seite = await pruefen_mit(pruef_seite, [baumarkt_119()])
    await konten_oeffnen(seite)
    meldung = seite.locator("#kontenMeldung")
    await expect(meldung).to_have_text(KONTEN_MELDUNG["konto"])
    await konto_setzen(seite, 0, "Bürobedarf", "80,00")
    await konto_setzen(seite, 1, betrag="39,00")
    await expect(seite.locator("#kontenRest")).to_have_text("0,00 €")
    await expect(meldung).to_have_text(KONTEN_MELDUNG["konto"])  # Restbetrag stimmt, aber eine Zeile ohne Konto
    await expect(stimmt(seite)).to_be_disabled()
    await konto_setzen(seite, 1, "Bürobedarf")
    await expect(meldung).to_have_text(KONTEN_MELDUNG["doppelt"])
    await expect(stimmt(seite)).to_be_disabled()
    await konto_setzen(seite, 1, "Bewirtung")
    await expect(stimmt(seite)).to_be_enabled()
    await konto_setzen(seite, 1, betrag="abc")
    await expect(meldung).to_have_text("Bitte einen Betrag wie 17,85 eintragen.")
    await expect(stimmt(seite)).to_be_disabled()
    await konto_setzen(seite, 0, betrag="119,00")
    await konto_setzen(seite, 1, betrag="0")
    await expect(seite.locator("#kontenRest")).to_have_text("0,00 €")
    await expect(meldung).to_have_text(KONTEN_MELDUNG["betrag"])
    await expect(stimmt(seite)).to_be_disabled()


# ---- #8 AC-4: Absenden (Ende zu Ende) ---------------------------------------------------------------------------

async def test_8_ac4_stimmt_so_schickt_teile_in_cent_keine_regel_und_zeigt_den_naechsten(pruef_seite):
    from datetime import date

    from belege import buchungen

    seite = await pruefen_mit(pruef_seite, [baumarkt_119(), baumarkt_119("baumarkt-zwei.pdf", datum="2026-12-05",
                                                                         rechnungsnummer="B-120")])
    await expect(seite.locator("#pruefStand")).to_have_text("1 von 2")
    await konten_oeffnen(seite)
    await konto_setzen(seite, 0, "Bürobedarf", "80,00")
    await konto_setzen(seite, 1, "Software und Lizenzen", "39,00")
    await stimmt(seite).click()
    await expect(seite.locator("#pruefStand")).to_have_text("1 von 1")
    assert seite.bodies == [{"lieferant": 70103, "konto": 4930, "steuer": "401",
                             "teile": [{"gegenkonto": 4930, "betrag": 8000}, {"gegenkonto": 4964, "betrag": 3900}]}]
    assert all(type(t["betrag"]) is int and type(t["gegenkonto"]) is int for t in seite.bodies[0]["teile"])
    sha = seite.sha["baumarkt-119.pdf"]
    assert entscheidungen(seite) == [(sha, "bestaetigt", 70103, 4930, "401")]
    assert regeln(seite) == []
    await expect(seite.locator("#leiste")).to_be_hidden()  # kein „Gemerkt: …“
    await wie_ohne_aufteilen(seite)  # der nächste Beleg ohne Kasten
    gebucht, _ = buchungen.Speicher(seite.m.buchungen_db).gebuchte(date(2026, 10, 1), date(2026, 12, 31), {sha: "rechnung"})
    [b] = [g for g in gebucht if g["sha256"] == sha]
    assert b["teile"] == [{"schluessel": "401", "betrag": 8000, "steuer": None, "gegenkonto": 4930},
                          {"schluessel": "401", "betrag": 3900, "steuer": None, "gegenkonto": 4964}]


async def test_8_ac4_konto_und_steuer_kommen_vom_vorschlag_des_belegs(pruef_seite):
    seite = await pruefen_mit(pruef_seite, [baumarkt_119()])
    await seite.locator("#wahlKonto").select_option(label="Bewirtung")
    await seite.locator("#wahlSteuer").select_option(label="7 % Vorsteuer")
    await konten_oeffnen(seite)
    await konto_setzen(seite, 0, "Bewirtung", "100,00")
    await konto_setzen(seite, 1, "Telefon und Internet", "19,00")
    await stimmt(seite).click()
    await expect(seite.get_by_text("Alle Buchungen geprüft.", exact=True)).to_be_visible()
    assert seite.bodies == [{"lieferant": 70103, "konto": 4930, "steuer": "401",
                             "teile": [{"gegenkonto": 4650, "betrag": 10000}, {"gegenkonto": 4920, "betrag": 1900}]}]
    assert regeln(seite) == []


# ---- #480: dasselbe Konto doppelt führt per Handgriff in die Steuer-Aufteilung (ADR-0049) -------------------------

async def test_480_konto_doppelt_bietet_den_handgriff_in_die_steuer_aufteilung(pruef_seite):
    from datetime import date

    from belege import buchungen

    seite = await pruefen_mit(pruef_seite, [baumarkt_119()])
    await konten_oeffnen(seite)
    knopf = seite.locator("#kontenSteuerTeilen")
    await expect(knopf).to_be_hidden()
    await konto_setzen(seite, 0, "Bürobedarf", "100,00")
    await konto_setzen(seite, 1, "Bürobedarf", "19,00")
    await expect(seite.locator("#kontenMeldung")).to_have_text(KONTEN_MELDUNG["doppelt"])
    await expect(knopf).to_be_visible()
    await expect(knopf).to_have_text("Nach Steuersätzen aufteilen")
    await knopf.click()
    await expect(seite.locator("#konten")).to_be_hidden()
    await expect(seite.locator("#aufteilen")).to_be_visible()
    await expect(seite.locator("#wahlKonto")).to_have_value("4930")
    await expect(teil_zeilen(seite)).to_have_count(2)
    assert await teil_zeilen(seite).locator(".teil-betrag").evaluate_all("l => l.map(i => i.value)") == ["100,00", "19,00"]
    saetze = await teil_zeilen(seite).locator("select.teil-satz").evaluate_all("l => l.map(s => s.value)")
    assert saetze == ["401", "offen"]  # Satz des Belegs zuerst, der zweite noch zu wählen (#482)
    await expect(seite.locator("#restbetrag")).to_have_text("0,00 €")
    await teil_satz(seite, 1, "7 %")
    await expect(stimmt(seite)).to_be_enabled()
    await stimmt(seite).click()
    await expect(seite.get_by_text("Alle Buchungen geprüft.", exact=True)).to_be_visible()
    assert seite.bodies == [{"lieferant": 70103, "konto": 4930, "steuer": "mehrere",
                             "teile": [{"schluessel": "401", "betrag": 10000, "steuer": 1597},
                                       {"schluessel": "402", "betrag": 1900, "steuer": 124}]}]
    sha = seite.sha["baumarkt-119.pdf"]
    assert entscheidungen(seite) == [(sha, "geaendert", 70103, 4930, None)]
    assert regeln(seite) == []
    gebucht, _ = buchungen.Speicher(seite.m.buchungen_db).gebuchte(date(2026, 10, 1), date(2026, 12, 31), {sha: "rechnung"})
    [b] = [g for g in gebucht if g["sha256"] == sha]
    assert b["teile"] == [{"schluessel": "401", "betrag": 10000, "steuer": 1597},
                          {"schluessel": "402", "betrag": 1900, "steuer": 124}]


async def test_480_handgriff_an_der_steuer_zeile_oeffnet_die_aufteilung_und_speichert_wie_3(pruef_seite):
    seite = await pruefen_mit(pruef_seite, [baumarkt_119()])
    await seite.locator("#wahlKonto").select_option(label="Bewirtung")
    link = seite.locator("#steuerTeilenLink")
    await expect(link).to_have_text("Nach Steuersätzen aufteilen")
    await link.click()
    await expect(seite.locator("#aufteilen")).to_be_visible()
    await expect(seite.locator("#wahlKonto")).to_have_value("4650")
    await expect(seite.locator("#steuerZeile")).to_be_hidden()
    await expect(link).to_be_hidden()
    await expect(teil_zeilen(seite)).to_have_count(2)
    await teil_tippen(seite, 0, "betrag", "100,00")
    await teil_tippen(seite, 1, "betrag", "19,00")
    await teil_satz(seite, 1, "7 %")
    await expect(stimmt(seite)).to_be_enabled()
    await stimmt(seite).click()
    await expect(seite.get_by_text("Alle Buchungen geprüft.", exact=True)).to_be_visible()
    assert seite.bodies == [{"lieferant": 70103, "konto": 4650, "steuer": "mehrere",
                             "teile": [{"schluessel": "401", "betrag": 10000, "steuer": 1597},
                                       {"schluessel": "402", "betrag": 1900, "steuer": 124}]}]
    assert regeln(seite) == []


async def test_480_knopf_nur_bei_demselben_konto_in_allen_zeilen(pruef_seite):
    seite = await pruefen_mit(pruef_seite, [baumarkt_119()])
    await konten_oeffnen(seite)
    await konto_setzen(seite, 0, "Bürobedarf", "100,00")
    await konto_setzen(seite, 1, "Bewirtung", "19,00")  # verschiedene Konten: Verhalten wie bisher
    await expect(seite.locator("#kontenSteuerTeilen")).to_be_hidden()
    await expect(stimmt(seite)).to_be_enabled()
    await konto_setzen(seite, 1, "Bürobedarf")
    await expect(seite.locator("#kontenSteuerTeilen")).to_be_visible()
    await konto_setzen(seite, 1, "Bewirtung")
    await expect(seite.locator("#kontenSteuerTeilen")).to_be_hidden()


# ---- #482: der Wechsel in die Steuer-Aufteilung behält die Eingaben und rät keinen Satz ----------------------------

async def in_die_aufteilung(seite, weg):
    """`zeile`: Handgriff an der Steuer-Zeile; `doppelt`: über zweimal dasselbe Konto."""
    if weg == "zeile":
        await seite.locator("#steuerTeilenLink").click()
    else:
        await konten_oeffnen(seite)
        await konto_setzen(seite, 0, "Bürobedarf", "100,00")
        await konto_setzen(seite, 1, "Bürobedarf", "19,00")
        await seite.locator("#kontenSteuerTeilen").click()
    await expect(seite.locator("#aufteilen")).to_be_visible()


def teil_saetze(seite):
    return teil_zeilen(seite).locator("select.teil-satz").evaluate_all("l => l.map(s => s.value)")


@pytest.mark.parametrize("weg", ["zeile", "doppelt"])
async def test_482_gewaehlter_lieferant_bleibt(pruef_seite, weg):
    seite = await pruefen_mit(pruef_seite, [baumarkt_119()])
    await seite.locator("#wahlLieferant").select_option(label="Beispiel Feinkost GmbH")
    gewaehlt = await seite.locator("#wahlLieferant").input_value()
    await in_die_aufteilung(seite, weg)
    await expect(seite.locator("#wahlLieferant")).to_have_value(gewaehlt)


@pytest.mark.parametrize("weg", ["zeile", "doppelt"])
async def test_482_neuer_lieferant_mit_eigenem_namen_bleibt(pruef_seite, weg):
    seite = await pruefen_mit(pruef_seite, [baumarkt_119()])
    await seite.locator("#wahlLieferant").select_option(label="Neuer Lieferant …")
    await seite.locator("#lieferantName").fill("Muster Gartenbau GmbH")
    await in_die_aufteilung(seite, weg)
    await expect(seite.locator("#wahlLieferant")).to_have_value("neu")
    await expect(seite.locator("#lieferantName")).to_be_visible()
    await expect(seite.locator("#lieferantName")).to_have_value("Muster Gartenbau GmbH")


@pytest.mark.parametrize("weg", ["zeile", "doppelt"])
async def test_482_nur_der_satz_des_belegs_ist_vorgewaehlt(pruef_seite, weg):
    seite = await pruefen_mit(pruef_seite, [baumarkt_119()])
    await in_die_aufteilung(seite, weg)
    if weg == "zeile":
        await teil_tippen(seite, 0, "betrag", "100,00")
        await teil_tippen(seite, 1, "betrag", "19,00")
    assert await teil_saetze(seite) == ["401", "offen"]
    await expect(seite.locator("#restbetrag")).to_have_text("0,00 €")
    await expect(stimmt(seite)).to_be_disabled()
    await expect(seite.locator("#stimmtFehlt")).to_have_text("Es fehlt noch: Steuer.")
    offen = teil_zeilen(seite).nth(1).locator("select.teil-satz")
    await expect(offen).to_have_attribute("aria-invalid", "true")
    await teil_satz(seite, 1, "ohne Steuer")
    await expect(stimmt(seite)).to_be_enabled()
    await expect(offen).not_to_have_attribute("aria-invalid", "true")
    await expect(seite.locator("#stimmtFehlt")).to_be_hidden()


async def test_482_satz_des_betreibers_zaehlt_und_weiterer_satz_ist_offen(pruef_seite):
    seite = await pruefen_mit(pruef_seite, [baumarkt_119()])
    await seite.locator("#wahlSteuer").select_option(label="7 % Vorsteuer")
    await in_die_aufteilung(seite, "zeile")
    assert await teil_saetze(seite) == ["402", "offen"]
    await seite.locator("#teilNeu").click()
    assert await teil_saetze(seite) == ["402", "offen", "offen"]
    await expect(seite.locator("#teilNeu")).to_be_hidden()


async def test_482_ohne_gewaehlte_steuer_sind_beide_teile_offen(pruef_seite):
    seite = await pruefen_mit(pruef_seite, [baumarkt_119()])
    await seite.locator("#wahlSteuer").select_option(label="Bitte wählen …")
    await in_die_aufteilung(seite, "zeile")
    assert await teil_saetze(seite) == ["offen", "offen"]


@pytest.mark.parametrize("weg", ["zeile", "doppelt"])
async def test_482_neuer_lieferant_7_und_ohne_steuer_wird_so_gespeichert(pruef_seite, weg):
    from datetime import date

    from belege import buchungen

    seite = await pruefen_mit(pruef_seite, [baumarkt_119()])
    await seite.locator("#wahlLieferant").select_option(label="Neuer Lieferant …")
    await seite.locator("#lieferantName").fill("Muster Gartenbau GmbH")
    await seite.locator("#wahlSteuer").select_option(label="7 % Vorsteuer")
    await in_die_aufteilung(seite, weg)
    if weg == "zeile":
        await teil_tippen(seite, 0, "betrag", "100,00")
        await teil_tippen(seite, 1, "betrag", "19,00")
    await teil_satz(seite, 1, "ohne Steuer")
    await stimmt(seite).click()
    await expect(seite.get_by_text("Alle Buchungen geprüft.", exact=True)).to_be_visible()
    konto = 4930
    teile = [{"schluessel": "402", "betrag": 10000, "steuer": 654}, {"schluessel": "", "betrag": 1900, "steuer": 0}]
    assert seite.bodies == [{"neuer_lieferant": "Muster Gartenbau GmbH", "konto": konto, "steuer": "mehrere",
                             "teile": teile}]
    sha = seite.sha["baumarkt-119.pdf"]
    [(_, weg_, nummer, k, _s)] = entscheidungen(seite)
    assert (weg_, k) == ("geaendert", konto) and nummer != 70103
    gebucht, _ = buchungen.Speicher(seite.m.buchungen_db).gebuchte(date(2026, 10, 1), date(2026, 12, 31), {sha: "rechnung"})
    [b] = [g for g in gebucht if g["sha256"] == sha]
    assert b["teile"] == teile
    assert (b["personenkonto"], b["name"]) == (nummer, "Muster Gartenbau GmbH")


# ---- #8 AC-5: aufheben und wechseln -----------------------------------------------------------------------------

async def test_8_ac5_aufteilung_aufheben_zeigt_die_ansicht_wie_vorher(pruef_seite):
    seite = await pruefen_mit(pruef_seite, [baumarkt_119()])
    await konten_oeffnen(seite)
    await konto_setzen(seite, 0, "Bürobedarf", "80,00")
    await seite.locator("#kontenAufheben").click()
    await wie_ohne_aufteilen(seite)
    await expect(seite.locator("#kontenAufheben")).to_be_hidden()
    await expect(stimmt(seite)).to_be_enabled()
    await konten_oeffnen(seite)  # neu geöffnet: nichts von vorher
    assert await konto_zeilen(seite).locator(".konto-betrag").evaluate_all("l => l.map(i => i.value)") == ["", ""]
    await expect(seite.locator("#kontenRest")).to_have_text("119,00 €")
    await seite.locator("#kontenAufheben").click()
    await stimmt(seite).click()
    await expect(seite.get_by_text("Alle Buchungen geprüft.", exact=True)).to_be_visible()
    assert seite.bodies == [{"lieferant": 70103, "konto": 4930, "steuer": "401"}]


async def test_8_ac5_wechsel_zu_einem_anderen_beleg_nimmt_keine_halbe_aufteilung_mit(pruef_seite):
    seite = await pruefen_mit(pruef_seite, [baumarkt_119(), baumarkt_119("baumarkt-zwei.pdf", datum="2026-12-05",
                                                                         rechnungsnummer="B-120", betrag=5000)])
    await konten_oeffnen(seite)
    await konto_setzen(seite, 0, "Bürobedarf", "80,00")
    await seite.locator("#pruefNach").click()
    await expect(seite.locator("#pruefStand")).to_have_text("2 von 2")
    await wie_ohne_aufteilen(seite)
    await konten_oeffnen(seite)
    await expect(seite.locator("#kontenGesamt")).to_have_text("Gesamtbetrag 50,00 €")
    assert await konto_zeilen(seite).locator(".konto-betrag").evaluate_all("l => l.map(i => i.value)") == ["", ""]
    await seite.locator("#pruefVor").click()
    await expect(seite.locator("#pruefStand")).to_have_text("1 von 2")
    await wie_ohne_aufteilen(seite)
    await expect(stimmt(seite)).to_be_enabled()


# ---- #8 AC-6: Steuer-Kasten aus #3 und Prüfen ohne Aufteilen unverändert ----------------------------------------

async def test_8_ac6_steuer_kasten_bei_mehreren_saetzen_unveraendert(pruef_seite):
    seite = await pruefen_mit(pruef_seite)
    await expect(seite.locator("#aufteilen")).to_be_visible()
    await expect(seite.locator("#konten")).to_be_hidden()
    await expect(seite.locator("#kontenLink")).to_be_hidden()
    await expect(seite.locator("#pruefHinweis")).to_have_text(AUFTEILEN_HINWEIS)
    await voll_aufteilen(seite)
    await stimmt(seite).click()
    await expect(seite.get_by_text("Alle Buchungen geprüft.", exact=True)).to_be_visible()
    assert seite.bodies == [{"lieferant": 70103, "konto": 4930, "steuer": "mehrere",
                             "teile": [{"schluessel": "402", "betrag": 2140, "steuer": 140},
                                       {"schluessel": "401", "betrag": 1785, "steuer": 285}]}]


async def test_8_ac6_auswahl_und_stimmt_so_ohne_aufteilen_wie_bisher(pruef_seite):
    seite = await pruefen_mit(pruef_seite, [baumarkt_119(), baumarkt_119("baumarkt-zwei.pdf", datum="2026-12-05",
                                                                         rechnungsnummer="B-120")])
    await stimmt(seite).click()
    await expect(seite.locator("#pruefStand")).to_have_text("1 von 1")
    await seite.locator("#wahlKonto").select_option(label="Bewirtung")
    await stimmt(seite).click()
    await expect(seite.get_by_text("Gemerkt: gilt ab jetzt für alle Belege von Beispiel Baumarkt KG.")).to_be_visible()
    assert seite.bodies == [{"lieferant": 70103, "konto": 4930, "steuer": "401"},
                            {"lieferant": 70103, "konto": 4650, "steuer": "401"}]
    assert regeln(seite) == [(70103, 4650, "401")]


# ==== #15 Auslieferung 2: Hinweisfeld in der Prüfansicht (Entwurf A, PO-Wahl 24.12.2026) =================================
#   #hinweisZeile   Zeile „Hinweis“ unter Steuer (Label + Feld), nur bei einem Konto (nicht beim Aufteilen, nicht bei „mehrere“)
#   #hinweisText    Eingabefeld, höchstens 80 Zeichen; Eintippen deutet nach kurzer Pause per POST …/hinweis
#   #hinweisErgebnis  Satz unter dem Feld: Treffer mit Haken, sonst „bitte oben wählen“; leer, wenn das Feld leer ist
#   Treffer         trägt Konto (und Steuer, falls bekannt) sofort in die Auswahllisten ein; sonst ändert sich nichts
#   Anfrage         POST …/entscheiden mit {…, hinweis: Text}, nur wenn das Feld sichtbar und nicht leer ist

HW_KONTO_STEUER = "✓ Konto und Steuer oben eingetragen: Software und Lizenzen, 7 % Vorsteuer."
HW_NUR_KONTO = "✓ Konto oben eingetragen: Software und Lizenzen. Die Steuer bleibt, wie sie war."
HW_KEINS = "Dazu finde ich kein Konto – bitte oben wählen."
HW_MEHRERE = "Das passt zu mehreren Konten – bitte oben wählen."


async def hinweis_tippen(seite, text):
    await seite.locator("#hinweisText").fill(text)


async def test_15b_ac1_treffer_traegt_konto_ein_und_zeigt_haken(pruef_seite):
    seite = await pruefen_mit(pruef_seite, [buchung_hw("hosting-4471.pdf")])
    p = seite.locator("#pruefen")
    await expect(p.get_by_label("Hinweis", exact=True)).to_be_visible()
    await expect(p.locator("#hinweisErgebnis")).to_be_hidden()
    await hinweis_tippen(seite, "Software")
    await expect(p.locator("#hinweisErgebnis")).to_have_text(HW_NUR_KONTO)
    await expect(p.get_by_label("Konto", exact=True)).to_have_value("4964")
    await expect(p.get_by_label("Steuer", exact=True)).to_have_value("k401")
    await expect(stimmt(seite)).to_be_enabled()


async def test_15b_ac2_bekannter_schluessel_wird_mit_eingetragen(pruef_seite):
    seite = await pruefen_mit(pruef_seite, [buchung_hw("erster.pdf", datum="2026-12-18"),
                                            buchung_hw("zweiter.pdf", datum="2026-12-17")])
    p = seite.locator("#pruefen")
    await p.get_by_label("Konto", exact=True).select_option(value="4964")
    await p.get_by_label("Steuer", exact=True).select_option(value="k402")
    await stimmt(seite).click()
    await expect(seite.locator("#pruefStand")).to_have_text("1 von 1")
    await hinweis_tippen(seite, "Lizenz")
    await expect(p.locator("#hinweisErgebnis")).to_have_text(HW_KONTO_STEUER)
    await expect(p.get_by_label("Konto", exact=True)).to_have_value("4964")
    await expect(p.get_by_label("Steuer", exact=True)).to_have_value("k402")


async def test_15b_ac3_kein_treffer_aendert_nichts_und_sagt_es(pruef_seite):
    seite = await pruefen_mit(pruef_seite, [buchung_hw("hosting-4471.pdf")])
    p = seite.locator("#pruefen")
    await hinweis_tippen(seite, "Xyzzy")
    await expect(p.locator("#hinweisErgebnis")).to_have_text(HW_KEINS)
    await expect(p.get_by_label("Konto", exact=True)).to_have_value("4920")
    await expect(p.get_by_label("Steuer", exact=True)).to_have_value("k401")
    await expect(p.locator("#pruefMeldung")).to_be_hidden()


async def test_15b_ac4_mehrere_treffer_aendern_nichts(pruef_seite):
    seite = await pruefen_mit(pruef_seite, [buchung_hw("hosting-4471.pdf")])
    p = seite.locator("#pruefen")

    async def antwort(route):
        await route.fulfill(status=200, content_type="application/json", body='{"konto":null,"steuer":null,"quelle":null,"mehrdeutig":true}')

    await seite.route("**/api/buchungen/*/hinweis", antwort)
    await hinweis_tippen(seite, "Software")
    await expect(p.locator("#hinweisErgebnis")).to_have_text(HW_MEHRERE)
    await expect(p.get_by_label("Konto", exact=True)).to_have_value("4920")


async def test_15b_ac5_leeren_nimmt_die_zeile_zurueck_und_aendert_die_listen_nicht(pruef_seite):
    seite = await pruefen_mit(pruef_seite, [buchung_hw("hosting-4471.pdf")])
    p = seite.locator("#pruefen")
    await hinweis_tippen(seite, "Software")
    await expect(p.locator("#hinweisErgebnis")).to_be_visible()
    await hinweis_tippen(seite, "  ")
    await expect(p.locator("#hinweisErgebnis")).to_be_hidden()
    await expect(p.get_by_label("Konto", exact=True)).to_have_value("4964")  # von Hand änderbar, nichts springt zurück


async def test_15b_ac6_hinweis_wird_mit_der_entscheidung_gespeichert(pruef_seite):
    seite = await pruefen_mit(pruef_seite, [buchung_hw("hosting-4471.pdf"), buchung_hw("zweiter.pdf", datum="2026-12-17")])
    await hinweis_tippen(seite, " Software ")
    await expect(seite.locator("#hinweisErgebnis")).to_have_text(HW_NUR_KONTO)
    await stimmt(seite).click()
    await expect(seite.locator("#pruefStand")).to_have_text("1 von 1")
    assert seite.bodies[0]["hinweis"] == "Software" and seite.bodies[0]["konto"] == 4964
    import sqlite3

    db = sqlite3.connect(seite.m.buchungen_db)
    assert db.execute("SELECT hinweis FROM entscheidung").fetchall() == [("Software",)]
    db.close()
    await expect(seite.locator("#hinweisText")).to_have_value("")  # nächster Beleg: Feld leer
    await expect(seite.locator("#hinweisErgebnis")).to_be_hidden()


async def test_15b_ac7_ohne_hinweis_geht_keiner_mit(pruef_seite):
    seite = await pruefen_mit(pruef_seite, [buchung_hw("hosting-4471.pdf")])
    await stimmt(seite).click()
    await expect(seite.locator("#pruefen")).to_be_hidden()
    assert "hinweis" not in seite.bodies[0]


async def test_15b_ac8_link_zum_aufteilen_bleibt_und_beim_aufteilen_verschwindet_das_feld(pruef_seite):
    seite = await pruefen_mit(pruef_seite, [buchung_hw("hosting-4471.pdf")])
    p = seite.locator("#pruefen")
    await expect(p.locator("#kontenLink")).to_be_visible()
    await expect(p.locator("#hinweisZeile")).to_be_visible()
    steuer, hinweis = await p.locator("#steuerZeile").bounding_box(), await p.locator("#hinweisZeile").bounding_box()
    assert steuer["y"] + steuer["height"] <= hinweis["y"] + 1
    await hinweis_tippen(seite, "Software")
    await expect(p.locator("#hinweisErgebnis")).to_be_visible()
    await konten_oeffnen(seite)
    await expect(p.locator("#hinweisZeile")).to_be_hidden()
    await p.locator("#kontenAufheben").click()
    await expect(p.locator("#hinweisZeile")).to_be_visible()
    await expect(p.locator("#kontenLink")).to_be_visible()


async def test_15b_ac9_blaettern_leert_das_feld(pruef_seite):
    seite = await pruefen_mit(pruef_seite, [buchung_hw("hosting-4471.pdf"), buchung_hw("zweiter.pdf", datum="2026-12-17")])
    await hinweis_tippen(seite, "Software")
    await expect(seite.locator("#hinweisErgebnis")).to_be_visible()
    await seite.locator("#pruefNach").click()
    await expect(seite.locator("#hinweisText")).to_have_value("")
    await expect(seite.locator("#hinweisErgebnis")).to_be_hidden()


async def test_15b_ac10_bei_mehreren_steuersaetzen_kein_feld(pruef_seite):
    seite = await pruefen_mit(pruef_seite, [mehrere_beleg(datum="2026-12-10")])
    await expect(seite.locator("#hinweisZeile")).to_be_hidden()


async def test_15b_ac11_tasten_im_feld_blaettern_nicht(pruef_seite):
    seite = await pruefen_mit(pruef_seite, [buchung_hw("hosting-4471.pdf"), buchung_hw("zweiter.pdf", datum="2026-12-17")])
    await seite.locator("#hinweisText").click()
    await seite.keyboard.type("jk")
    await expect(seite.locator("#pruefStand")).to_have_text("1 von 2")
    await expect(seite.locator("#hinweisText")).to_have_value("jk")


def buchung_hw(name, **kw):
    """Erfundener Beleg Beispiel Hosting GmbH mit Vorschlag Telefon und Internet (4920), 19 %."""
    from conftest import buchung

    return buchung(name, **kw)



# ==== #163: Unklare Anhänge von Claude auf Relevanz prüfen lassen (docs/specs/eingang/unklare-anhaenge-relevanz.md) ===
# Aufgaben zeigen unter den offenen Anhängen die Gruppe „Weggelassene“ (#weggelassenGruppe, Zeilen #weggelassenZeilen
# .zeile); ein automatisch weggelassener steht dort mit „Automatisch weggelassen: <Begründung>“ und dem Knopf „Zurückholen“.
# Nur erfundene Daten; `claude -p` ist immer eine Attrappe (conftest.FakeClaude).

def weggelassen_zeile(seite, text):
    return seite.locator("#weggelassenZeilen .zeile").filter(has_text=text)


async def test_relevanz_ac14_grussmail_weggelassen_rechnungsvorschlag_offen(anhaenge_seite, monkeypatch):
    from conftest import GRUSS_BEGRUENDUNG, FakeClaude, claude_antwort, gruss_anhang, nach_betreff, vorschlag_anhang

    from belege import cli, relevanz

    claude = FakeClaude(nach_betreff({"Weihnachtsgrüße": claude_antwort("sicher_irrelevant", GRUSS_BEGRUENDUNG)}))
    monkeypatch.setattr(relevanz, "rufe", claude)

    async def durchlauf(seite):  # vor dem Öffnen: der Lauf `belege relevanz` mit der Attrappe des Postfachs
        monkeypatch.setattr(cli.gmail, "verbinde", lambda *a, **k: seite.m.service)
        assert cli.main(["--config", seite.m.config_pfad, "relevanz"]) == 0

    seite = await anhaenge_seite([gruss_anhang(), vorschlag_anhang()], vorher=durchlauf)
    await expect(seite.locator("#anhangListe .monat b")).to_have_text("Offene Anhänge")
    await expect(anhang_zeilen(seite)).to_have_count(1)
    await expect(anhang_zeile(seite, "Rechnungsvorschlag Dezember")).to_have_count(1)
    await expect(anhang_zeile(seite, "Weihnachtsgrüße")).to_have_count(0)
    await expect(seite.locator(ZAHL)).to_have_text("1")
    await expect(seite.locator("#weggelassenGruppe")).to_be_visible()
    await expect(seite.locator("#weggelassenGruppe")).to_contain_text("Weggelassene")
    zeile = weggelassen_zeile(seite, "Weihnachtsgrüße")
    await expect(zeile).to_have_count(1)
    await expect(zeile).to_contain_text("Automatisch weggelassen: " + GRUSS_BEGRUENDUNG)
    assert len(claude.aufrufe) == 2 and seite.m.archiv_dateien() == []


async def test_relevanz_ac11_zurueckholen_in_der_web_app(anhaenge_seite):
    from conftest import GRUSS_BEGRUENDUNG, automatisch_weggelassen, gruss_anhang, vorschlag_anhang

    async def vorher(seite):
        automatisch_weggelassen(seite.m, "IMG_1.jpg")

    seite = await anhaenge_seite([gruss_anhang(stand="weglassen"), vorschlag_anhang()], vorher=vorher)
    zeile = weggelassen_zeile(seite, "Weihnachtsgrüße")
    await expect(zeile).to_contain_text("Automatisch weggelassen: " + GRUSS_BEGRUENDUNG)
    await expect(seite.locator(ZAHL)).to_have_text("1")
    await zeile.get_by_role("button", name="Zurückholen", exact=True).click()
    await expect(anhang_zeile(seite, "Weihnachtsgrüße")).to_have_count(1)
    await expect(weggelassen_zeile(seite, "Weihnachtsgrüße")).to_have_count(0)
    await expect(seite.locator(ZAHL)).to_have_text("2")
    e = seite.m.zustand()["anhaenge"][seite.m.sha("IMG_1.jpg")]
    assert e["stand"] == "offen" and e["relevanz_geprueft"] and seite.m.archiv_dateien() == []  # die Marke bleibt


# ==== #165: Gestaltung wie die anderen PWAs, Bereiche als Glas-Leiste unten (ADR-0024) ===============================

LAGE = """() => { const r = e => document.querySelector(e).getBoundingClientRect();
  return { nav: r('#nav').toJSON(), page: r('.page').toJSON(), lage: getComputedStyle(document.querySelector('#nav')).position,
    vorher: getComputedStyle(document.querySelector('.top'), '::before').content }; }"""


@pytest.mark.parametrize("groesse", [BREIT, HANDY], ids=["desktop", "handy"])
async def test_165_ac1_leiste_fest_unten_mittig_ohne_seitenleiste(belege_seite, groesse):
    seite = await belege_seite(groesse=groesse)
    await expect(seite.locator("#belegListe .zeile")).to_have_count(3)
    for _ in range(2):  # auch nach dem Rollen bleibt die Leiste am selben Ort
        m = await seite.evaluate(LAGE)
        nav, page = m["nav"], m["page"]
        assert m["lage"] == "fixed"
        assert 0 <= groesse[1] - nav["bottom"] <= 40
        assert abs(nav["left"] - (groesse[0] - nav["right"])) <= 2
        assert nav["width"] <= 460
        assert m["vorher"] in ("none", "normal")  # keine Fläche der Seitenleiste
        assert abs(page["left"] - (groesse[0] - page["right"])) <= 2  # Inhalt mittig, kein Platz für eine Seitenleiste
        await seite.mouse.wheel(0, 400)


async def test_165_ac2_glas_symbole_markierung_und_wechsel(belege_seite):
    seite = await belege_seite()
    nav = seite.locator("#nav")
    await expect(seite.locator("#belegListe .zeile")).to_have_count(3)
    glas = await nav.evaluate("n => { const s = getComputedStyle(n); return [s.backdropFilter || s.webkitBackdropFilter, "
                              "s.backgroundColor]; }")
    assert "blur(14px)" in glas[0]
    assert "0.58" in glas[1]  # Fläche zu 58 % durchscheinend
    eintraege = nav.get_by_role("link")
    await expect(eintraege).to_have_text(["Aufgaben", "Belege", "Übergabe"])
    for i in range(3):
        symbol, wort = eintraege.nth(i).locator("svg"), eintraege.nth(i).locator("span")
        await expect(symbol).to_be_visible()
        s, w = await symbol.bounding_box(), await wort.bounding_box()
        assert s["y"] + s["height"] <= w["y"] + 1  # Symbol über dem Wort
    belege, aufgaben = nav.get_by_role("link", name="Belege"), nav.get_by_role("link", name="Aufgaben")
    await expect(belege).to_have_attribute("aria-current", "page")
    farben = await seite.evaluate("""() => [...document.querySelectorAll('#nav a')].map(a => [getComputedStyle(a).color,
      getComputedStyle(a).backgroundColor])""")
    assert farben[1][0] == AKZENT["hell"] and farben[0][0] != AKZENT["hell"]
    assert farben[1][1] != farben[0][1]  # Pille hinter dem gewählten Bereich
    await aufgaben.click()
    await expect(seite).to_have_url(seite.adresse + "/")
    await expect(aufgaben).to_have_attribute("aria-current", "page")
    await expect(belege).not_to_have_attribute("aria-current", "page")
    await nav.get_by_role("link", name="Übergabe", exact=True).click()
    await expect(seite).to_have_url(re.compile(r"/#uebergabe$"))
    await expect(nav.get_by_role("link", name="Übergabe", exact=True)).to_have_attribute("aria-current", "page")


async def test_165_ac3_zahl_offener_aufgaben_am_symbol(anhaenge_seite):
    seite = await anhaenge_seite()
    await expect(anhang_zeilen(seite)).to_have_count(3)
    await expect(seite.locator(ZAHL)).to_have_text("3")
    await expect(seite.locator("#anhangListe .monat span")).to_have_text("3 Anhänge")
    z, s = await seite.locator(ZAHL).bounding_box(), await seite.locator("#navAufgaben svg").bounding_box()
    assert z["x"] < s["x"] + s["width"] and s["x"] < z["x"] + z["width"]  # die Plakette sitzt am Symbol
    assert z["y"] < s["y"] + s["height"] and s["y"] < z["y"] + z["height"]
    await knopf(seite, "Weglassen").click()
    await expect(anhang_zeilen(seite)).to_have_count(2)
    await expect(seite.locator(ZAHL)).to_have_text("2")


@pytest.mark.parametrize("schema", ["hell", "dunkel"])
async def test_165_ac4_farben_wie_die_anderen_pwas(anhaenge_seite, schema):
    seite = await anhaenge_seite(schema=schema)
    await expect(anhang_zeilen(seite)).to_have_count(3)
    farben = await seite.evaluate("""() => { const s = e => getComputedStyle(document.querySelector(e));
      return [s('body').backgroundColor, s('h1').color, s('#navAufgaben').color, s('#anhangListe .gruppe').backgroundColor]; }""")
    assert farben == [GRUND[schema], TINTE[schema], AKZENT[schema], FLAECHE[schema]]
    farbe = await seite.evaluate("[...document.querySelectorAll('meta[name=theme-color]')].map(m => [m.media, m.content])")
    assert farbe == [["(prefers-color-scheme: light)", "#F2F4F0"], ["(prefers-color-scheme: dark)", "#111614"]]


async def test_165_ac5_tastenkuerzel_eintrag_nur_mit_maus(anhaenge_seite):
    seite = await anhaenge_seite()
    await expect(anhang_zeilen(seite)).to_have_count(3)
    await konto_oeffnen(seite)
    await expect(menuepunkt_tasten(seite)).to_be_visible()
    await seite.keyboard.press("Escape")
    await hilfe_oeffnen(seite)  # die Taste ? öffnet weiter die Übersicht
    for groesse in ((1024, 1366), HANDY):  # Tablet und Handy mit Touch
        beruehrt = await anhaenge_seite(groesse=groesse, touch=True)
        await expect(anhang_zeilen(beruehrt)).to_have_count(3)
        menue = await konto_oeffnen(beruehrt)
        await expect(menuepunkt_tasten(beruehrt)).to_be_hidden()
        # #510: der verborgene Eintrag wird auch beim Blättern im Menü übersprungen
        punkte = menue.get_by_role("menuitem")
        await punkte.first.focus()
        for i in range(1, await punkte.count()):
            await beruehrt.keyboard.press("ArrowDown")
            await expect(punkte.nth(i)).to_be_focused()
        await beruehrt.keyboard.press("ArrowDown")
        await expect(punkte.first).to_be_focused()


def menuepunkt_tasten(seite):
    return seite.get_by_role("menuitem", name="Tastenkürzel")


@pytest.mark.parametrize("groesse", [BREIT, DESKTOP, HANDY], ids=["breit", "desktop", "handy"])
async def test_165_ac6_nichts_wird_von_der_leiste_verdeckt(anhaenge_seite, groesse):
    seite = await anhaenge_seite(viele_anhaenge(25), groesse=groesse)
    await expect(anhang_zeilen(seite)).to_have_count(25)
    await seite.evaluate("scrollTo(0, document.scrollingElement.scrollHeight)")
    await seite.evaluate("(l => l.scrollTop = l.scrollHeight)(document.querySelector('#anhangListe'))")  # #202
    nav = await seite.locator("#nav").bounding_box()
    letzte = await anhang_zeilen(seite).last.bounding_box()
    assert letzte["y"] + letzte["height"] <= nav["y"]  # die letzte Zeile lässt sich ganz über die Leiste rollen
    assert await seite.evaluate(KEIN_SEITLICHES_ROLLEN)
    if groesse == HANDY:
        await anhang_zeilen(seite).last.click()
    await knopf(seite, "Weglassen").click()
    await expect(seite.locator("#leiste")).to_be_visible()
    await seite.evaluate("document.querySelector('#neu').hidden = false")  # Hinweis „neu“ gleichzeitig
    for kasten in ("#leiste", "#neu"):
        k = await seite.locator(kasten).bounding_box()
        assert k["y"] + k["height"] <= nav["y"], kasten
    assert await seite.evaluate(KEIN_SEITLICHES_ROLLEN)

# ==== #167: Beleg mit einem Klick zuordnen (AC-8, AC-9) ============================================================
# Annahme der Markup-Kennungen (wie `.nachreichen`): Kasten `#zahlung .vorschlaege`, je Vorschlag eine Zeile `.vorschlag`
# mit einem „Zuordnen“-Knopf und einem Verweis „Ansehen“ (href auf die Datei).

def vorschlaege_kasten(seite):
    return seite.locator("#zahlung .vorschlaege")


def vorschlag_zeile(seite, text):
    return vorschlaege_kasten(seite).locator(".vorschlag").filter(has_text=text)


def zuordnen_knoepfe(seite):
    return vorschlaege_kasten(seite).get_by_role("button", name="Zuordnen", exact=True)


def zahlungen_167():
    from conftest import zahlung

    return [zahlung("Z-AUS", tag_vor(30), -490, "Beispielbank AG", "Kontoführung November"),
            zahlung("Z-EIN", tag_vor(40), 250000, "Muster Kunde GmbH", "Rechnung 77")]


def vorbereiten_167(*, mail=False, archiv=False):
    """`vorher` für `anhaenge_seite`: trägt die Angaben der offenen Anhänge ein (wie der tägliche Lauf) und legt auf
    Wunsch einen archivierten Beleg an. Alle Beträge 4,90 €, passend zu Z-AUS."""
    async def vorher(seite):
        import types

        from test_dienst import _beleg_167

        zustand = seite.m.zustand()
        for name, datum in (("scan-auftrag-118.pdf", tag_vor(31)), ("reiseunterlagen.pdf", tag_vor(33))):
            if name in seite.m.anhaenge:
                zustand["anhaenge"][seite.m.sha(name)]["angaben"] = {"betrag": 490, "datum": datum, "aussteller": None,
                                                                     "nummer": None}
        if mail:
            zustand["anhaenge"][seite.m.sha("reiseunterlagen.pdf")]["teil_id"] = "mail"
        with open(seite.m.konfig.zustand_pfad, "w", encoding="utf-8") as f:
            json.dump(zustand, f)
        if archiv:
            _beleg_167(types.SimpleNamespace(m=seite.m), "archiviert-167", "im-archiv-167.pdf", 490, datum=tag_vor(30),
                       aussteller="Muster Aussteller GmbH")
    return vorher


def _standard_167(*namen):
    return [a for a in __import__("conftest").anhaenge_standard() if a["dateiname"] in namen]


async def test_167_ac8_kasten_mit_herkunft_marken_ansehen_zuordnen_ueber_nachreichen(anhaenge_seite):
    # GIVEN eine Zahlung mit drei Vorschlägen: offener Anhang, Mail ohne Anhang, archivierter Beleg
    seite = await anhaenge_seite(_standard_167("scan-auftrag-118.pdf", "reiseunterlagen.pdf"), zahlungen=zahlungen_167(),
                                 vorher=vorbereiten_167(mail=True, archiv=True))
    await zahlung_waehlen(seite, 0)
    # WHEN die Zahlung gewählt ist (die neueste ist es schon), THEN steht der Kasten
    kasten = vorschlaege_kasten(seite)
    await expect(seite.locator("#zahlung h2")).to_have_text("−4,90 €")
    await expect(kasten.get_by_text("Passt einer dieser Belege?", exact=True)).to_be_visible()
    await expect(kasten.get_by_text("Vorschläge nach Betrag, Datum und Absender.", exact=True)).to_be_visible()
    await expect(kasten.get_by_text("Ein offener Anhang oder eine Mail kommt beim Zuordnen unverändert ins Archiv.",
                                    exact=True)).to_be_visible()
    await expect(kasten.locator(".vorschlag")).to_have_count(3)
    await expect(zuordnen_knoepfe(seite)).to_have_count(3)
    anhang, mail, im_archiv = (vorschlag_zeile(seite, t) for t in ("scan-auftrag-118.pdf", "reiseunterlagen.pdf",
                                                                    "im-archiv-167.pdf"))
    await expect(anhang.get_by_text("Offener Anhang", exact=True)).to_be_visible()
    await expect(anhang.get_by_text("Beispiel Werkstatt GmbH", exact=True)).to_be_visible()  # Absender, es gibt keinen Aussteller
    await expect(anhang.get_by_text("Betrag gleich", exact=True)).to_be_visible()
    await expect(anhang.get_by_text("1 Tag später", exact=True)).to_be_visible()
    await expect(anhang).to_contain_text("4,90 €")
    await expect(mail.get_by_text("Mail ohne Anhang", exact=True)).to_be_visible()
    await expect(mail.get_by_text("3 Tage später", exact=True)).to_be_visible()
    await expect(im_archiv.get_by_text("Im Archiv", exact=True)).to_be_visible()
    await expect(im_archiv.get_by_text("Muster Aussteller GmbH", exact=True)).to_be_visible()
    await expect(im_archiv.get_by_text("Am selben Tag", exact=True)).to_be_visible()
    # „Ansehen“ zeigt auf die Datei: Anhang und Mail aus dem Postfach, der Beleg aus dem Archiv
    sha_a, sha_m = seite.m.sha("scan-auftrag-118.pdf"), seite.m.sha("reiseunterlagen.pdf")
    assert (await anhang.get_by_text("Ansehen", exact=True).get_attribute("href")).endswith(f"/api/aufgaben/{sha_a}/datei")
    assert (await mail.get_by_text("Ansehen", exact=True).get_attribute("href")).endswith(f"/api/aufgaben/{sha_m}/datei")
    assert "/api/belege/" in await im_archiv.get_by_text("Ansehen", exact=True).get_attribute("href")
    # Der Kasten steht über „Beleg nachreichen“.
    oben, unten = await kasten.bounding_box(), await nachreichen_kasten(seite).bounding_box()
    assert oben["y"] + oben["height"] <= unten["y"]


async def test_167_ac8_ohne_vorschlaege_ohne_zeilen_mit_suchfeld(anhaenge_seite):
    # GIVEN Z-AUS hat Vorschläge, Z-EIN (Eingang, anderer Betrag und Name) keine (#170: der Kasten steht trotzdem)
    seite = await anhaenge_seite(_standard_167("scan-auftrag-118.pdf"), zahlungen=zahlungen_167(),
                                 vorher=vorbereiten_167())
    await zahlung_waehlen(seite, 0)
    await expect(vorschlaege_kasten(seite)).to_have_count(1)
    await expect(vorschlaege_kasten(seite).locator(".vorschlag")).to_have_count(1)
    # WHEN die zweite Zahlung gewählt wird
    await zahlung_zeilen(seite).nth(1).click()
    await expect(seite.locator("#zahlung h2")).to_have_text("+2.500,00 €")
    # THEN steht der Kasten ohne Zeilen, mit Suchfeld; „Beleg nachreichen“ bleibt
    await expect(vorschlaege_kasten(seite)).to_have_count(1)
    await expect(vorschlaege_kasten(seite).locator(".vorschlag")).to_have_count(0)
    await expect(suchfeld_170(seite)).to_be_visible()
    await expect(nachreichen_kasten(seite).get_by_text("Beleg nachreichen", exact=True)).to_be_visible()

# ==== #170: Suche „Andere Anhänge, Mails und Belege durchsuchen“ (AC-4 bis AC-6) ====================================

def suchfeld_170(seite):
    return vorschlaege_kasten(seite).get_by_placeholder("Andere Anhänge, Mails und Belege durchsuchen", exact=True)


def suche_zeile(seite, text):
    return vorschlaege_kasten(seite).locator(".suche-treffer .vorschlag").filter(has_text=text)


async def test_170_ac4_ac5_suchfeld_unter_den_vorschlaegen_treffer_und_nichts_gefunden(anhaenge_seite):
    # GIVEN eine Zahlung ohne Vorschläge (die Anhänge tragen keine Angaben) und zwei offene Anhänge
    seite = await anhaenge_seite(_standard_167("scan-auftrag-118.pdf", "reiseunterlagen.pdf"), zahlungen=zahlungen_167())
    await zahlung_waehlen(seite, 0)
    # THEN steht der Kasten mit Suchfeld, ohne Zeilen
    await expect(vorschlaege_kasten(seite).get_by_text("Passt einer dieser Belege?", exact=True)).to_be_visible()
    await expect(suchfeld_170(seite)).to_be_visible()
    await expect(vorschlaege_kasten(seite).locator(".vorschlag")).to_have_count(0)
    # WHEN ein Absender eingetippt wird
    await suchfeld_170(seite).fill("werkstatt")
    # THEN erscheint der Treffer mit Herkunft, Datum, „Ansehen“ und „Zuordnen“
    zeile = suche_zeile(seite, "scan-auftrag-118.pdf")
    await expect(zeile).to_have_count(1)
    await expect(suche_zeile(seite, "reiseunterlagen.pdf")).to_have_count(0)
    await expect(zeile.get_by_text("Offener Anhang", exact=True)).to_be_visible()
    await expect(zeile.get_by_text("Beispiel Werkstatt GmbH", exact=True)).to_be_visible()
    await expect(zeile.get_by_text("Ansehen", exact=True)).to_be_visible()
    await expect(zeile.get_by_role("button", name="Zuordnen", exact=True)).to_be_visible()
    # WHEN nichts passt
    await suchfeld_170(seite).fill("gibtesnicht")
    await expect(vorschlaege_kasten(seite).get_by_text("Nichts gefunden.", exact=True)).to_be_visible()
    await expect(vorschlaege_kasten(seite).locator(".suche-treffer .vorschlag")).to_have_count(0)


async def test_170_ac5_suchfehler_als_satz_im_kasten(anhaenge_seite):
    async def vorher(seite):
        await seite.route("**/api/zahlungen/*/suche*", lambda r: r.fulfill(
            status=500, content_type="application/json", body=json.dumps({"fehler": "intern"})))

    seite = await anhaenge_seite(_standard_167("scan-auftrag-118.pdf"), zahlungen=zahlungen_167(), vorher=vorher)
    await zahlung_waehlen(seite, 0)
    await suchfeld_170(seite).fill("werkstatt")
    await expect(vorschlaege_kasten(seite).get_by_text("Die Suche hat nicht geklappt. Bitte versuche es noch einmal.",
                                                       exact=True)).to_be_visible()


async def test_170_ac5_alte_antworten_werden_verworfen(anhaenge_seite):
    # GIVEN die Antwort auf „werkstatt“ kommt spät, die auf „bahn“ früh
    async def vorher(seite):
        async def verzoegert(route):
            if "q=werkstatt" in route.request.url:
                await asyncio.sleep(1.5)
            await route.continue_()

        await seite.route("**/api/zahlungen/*/suche*", verzoegert)

    seite = await anhaenge_seite(_standard_167("scan-auftrag-118.pdf", "reiseunterlagen.pdf"), zahlungen=zahlungen_167(),
                                 vorher=vorher)
    await zahlung_waehlen(seite, 0)
    await suchfeld_170(seite).fill("werkstatt")
    await seite.wait_for_timeout(600)  # über die Wartezeit hinaus: die erste Anfrage läuft
    await suchfeld_170(seite).fill("bahn")
    await expect(suche_zeile(seite, "reiseunterlagen.pdf")).to_have_count(1)
    await seite.wait_for_timeout(2000)
    # THEN bleibt der Stand der letzten Frage
    await expect(suche_zeile(seite, "scan-auftrag-118.pdf")).to_have_count(0)
    await expect(suche_zeile(seite, "reiseunterlagen.pdf")).to_have_count(1)


async def test_170_ac6_zuordnen_ueber_treffer_zahlung_und_anhang_verschwinden(anhaenge_seite):
    # GIVEN ein Suchtreffer (offener Anhang)
    seite = await anhaenge_seite(_standard_167("scan-auftrag-118.pdf"), zahlungen=zahlungen_167())
    await zahlung_waehlen(seite, 0)
    sha = seite.m.sha("scan-auftrag-118.pdf")
    await suchfeld_170(seite).fill("werkstatt")
    # WHEN „Zuordnen“ geklickt wird
    await suche_zeile(seite, "scan-auftrag-118.pdf").get_by_role("button", name="Zuordnen", exact=True).click()
    # THEN verschwinden Zahlung und Anhang, die Leiste meldet es, die Datei liegt im Archiv, eine Zeile „manuell“
    await expect(zahlung_zeilen(seite)).to_have_count(1)
    await expect(seite.locator("#zahlung h2")).to_have_text("+2.500,00 €")
    await expect(anhang_zeile(seite, "Ihr Auftrag 2026-118")).to_have_count(0)
    await expect(seite.get_by_text("Beleg zugeordnet: scan-auftrag-118.pdf", exact=True)).to_be_visible()
    assert zuordnung_zeilen(seite) == [("Z-AUS", "manuell")]
    assert [e.sha256 for e in seite.m.index()] == [sha] and sha not in seite.m.zustand().get("anhaenge", {})

async def test_167_ac9_zuordnen_zahlung_und_anhang_verschwinden_leiste_datei_im_archiv(anhaenge_seite):
    # GIVEN ein offener Anhang als Vorschlag zur ersten Zahlung
    seite = await anhaenge_seite(_standard_167("scan-auftrag-118.pdf"), zahlungen=zahlungen_167(), vorher=vorbereiten_167())
    await expect(anhang_zeile(seite, "Ihr Auftrag 2026-118")).to_have_count(1)
    await zahlung_waehlen(seite, 0)
    sha = seite.m.sha("scan-auftrag-118.pdf")
    # WHEN „Zuordnen“ geklickt wird
    await zuordnen_knoepfe(seite).click()
    # THEN verschwindet die Zahlung, die nächste ist gewählt, der Anhang ist aus „Offene Anhänge“ weg, die Leiste meldet es
    await expect(zahlung_zeilen(seite)).to_have_count(1)
    await expect(seite.locator("#zahlung h2")).to_have_text("+2.500,00 €")
    await expect(anhang_zeile(seite, "Ihr Auftrag 2026-118")).to_have_count(0)
    await expect(seite.get_by_text("Beleg zugeordnet: scan-auftrag-118.pdf", exact=True)).to_be_visible()
    assert zuordnung_zeilen(seite) == [("Z-AUS", "manuell")]
    assert [e.sha256 for e in seite.m.index()] == [sha] and sha not in seite.m.zustand().get("anhaenge", {})


@pytest.mark.parametrize("fehler,status,satz", [
    ("vergeben", 409, "Dieser Beleg gehört schon zu einer anderen Zahlung."),
    ("teilbezahlt", 409, "Diese Rechnung ist schon zum Teil bezahlt. Mit dieser Zahlung wäre mehr zugeordnet, als sie kostet."),
    ("weg", 410, "Den Anhang gibt es im Postfach nicht mehr."),
    ("lauf", 409, LAUF)])
async def test_167_ac9_abweisung_satz_im_kasten_zahlung_bleibt_gewaehlt(anhaenge_seite, fehler, status, satz):
    async def vorher(seite):
        await vorbereiten_167()(seite)
        await seite.route("**/api/zahlungen/*/zuordnen", lambda r: r.fulfill(
            status=status, content_type="application/json", body=json.dumps({"fehler": fehler})))

    seite = await anhaenge_seite(_standard_167("scan-auftrag-118.pdf"), zahlungen=zahlungen_167(), vorher=vorher)
    await zahlung_waehlen(seite, 0)
    await zuordnen_knoepfe(seite).click()
    await expect(vorschlaege_kasten(seite).get_by_text(satz, exact=True)).to_be_visible()
    await expect(zahlung_zeilen(seite)).to_have_count(2)
    await expect(seite.locator("#zahlung h2")).to_have_text("−4,90 €")
    await expect(zuordnen_knoepfe(seite)).to_be_enabled()
    assert zuordnung_zeilen(seite) == []


async def test_167_ac9_waehrend_der_anfrage_sind_alle_zuordnen_knoepfe_gesperrt(anhaenge_seite):
    async def vorher(seite):
        await vorbereiten_167(archiv=True)(seite)

        async def langsam(route):
            await asyncio.sleep(1.0)
            await route.continue_()

        await seite.route("**/api/zahlungen/*/zuordnen", langsam)

    seite = await anhaenge_seite(_standard_167("scan-auftrag-118.pdf"), zahlungen=zahlungen_167(), vorher=vorher)
    await zahlung_waehlen(seite, 0)
    await expect(zuordnen_knoepfe(seite)).to_have_count(2)
    await vorschlag_zeile(seite, "scan-auftrag-118.pdf").get_by_role("button", name="Zuordnen", exact=True).click()
    for i in range(2):
        await expect(zuordnen_knoepfe(seite).nth(i)).to_be_disabled()
    await expect(zahlung_zeilen(seite)).to_have_count(1, timeout=8000)

# ==== #155: „Kein Beleg nötig“ als Regel je Gegenpartei ==============================================================

def regel_zeilen(seite):
    import sqlite3

    db = sqlite3.connect(seite.m.bewegungen)
    try:
        return db.execute("SELECT schluessel, grund FROM ohne_beleg_regel ORDER BY 1").fetchall()
    except sqlite3.OperationalError:
        return []
    finally:
        db.close()


def zahlungen_regel():
    """Zwei Zahlungen derselben Gegenpartei, eine andere, eine ohne Namen."""
    from conftest import zahlung

    return [zahlung("Z-AUS", tag_vor(30), -490, "Beispielbank AG", "Kontoführung November"),
            zahlung("Z-AUS2", tag_vor(40), -490, "BEISPIELBANK AG", "Kontoführung Oktober"),
            zahlung("Z-EIN", tag_vor(50), 250000, "Beispiel Kunde GmbH", "Rechnung 77"),
            zahlung("Z-LEER", tag_vor(60), -100, None, "")]


def immer_kaestchen(seite):
    return seite.locator("#zahlung").get_by_role("checkbox", name="Für alle Zahlungen an Beispielbank AG merken", exact=True)


async def test_155_ac9_kaestchen_merkt_regel_gruppe_zeigt_sie_und_aufheben_holt_zahlungen_zurueck(anhaenge_seite):
    seite = await anhaenge_seite([], zahlungen=zahlungen_regel())
    await expect(zahlung_zeilen(seite)).to_have_count(4)
    await expect(seite.locator("#regelKopf")).to_be_hidden()  # ohne Regeln keine Gruppe
    await expect(immer_kaestchen(seite)).not_to_be_checked()  # nicht vorgewählt
    await expect(seite.get_by_text("Gilt auch für künftige Zahlungen", exact=False)).to_be_hidden()
    await seite.locator("#zahlung").get_by_role("radio", name="Bankgebühr", exact=True).check()
    await immer_kaestchen(seite).check()
    await expect(seite.get_by_text("Gilt auch für künftige Zahlungen, solange kein Beleg zugeordnet ist. "
                                   "Du kannst die Regel unten in der Liste aufheben.", exact=True)).to_be_visible()
    await kein_beleg_knopf(seite).click()
    await expect(zahlung_zeilen(seite)).to_have_count(2)  # beide der Bank sind weg
    await expect(seite.locator(ZAHL)).to_have_text("2")
    await expect(seite.get_by_text("Kein Beleg nötig: Beispielbank AG", exact=True)).to_be_visible()
    assert regel_zeilen(seite) == [("BEISPIELBANKAG", "Bankgebühr")]
    await expect(seite.locator("#regelKopf")).to_be_visible()
    await expect(seite.locator("#regelKopf")).to_contain_text("Regeln: Kein Beleg nötig")
    await expect(seite.locator("#regelKopf span")).to_have_text("1 Regel")
    zeile = seite.locator("#regelZeilen .zeile")
    await expect(zeile).to_have_count(1)
    await expect(zeile.locator(".name")).to_have_text("Beispielbank AG")
    await expect(zeile.locator(".sub")).to_have_text(re.compile(r"^Bankgebühr · seit \d{2}\.\d{2}\.\d{4}$"))
    aufheben = zeile.get_by_role("button", name="Aufheben", exact=True)
    assert (await aufheben.bounding_box())["height"] >= 44
    await expect(seite.locator(ZAHL)).to_have_text("2")  # die Gruppe zählt nicht zu den Aufgaben
    await aufheben.click()
    await expect(seite.locator("#regelKopf")).to_be_hidden()
    await expect(zahlung_zeilen(seite)).to_have_count(3)  # Z-AUS bleibt als Einzeleintrag weg
    assert regel_zeilen(seite) == [] and ohne_beleg_zeilen(seite) == [("Z-AUS", "Bankgebühr")]
    await seite.reload()
    await expect(seite.locator("#regelKopf")).to_be_hidden()
    await expect(zahlung_zeilen(seite)).to_have_count(3)


async def test_155_ac7_rueckgaengig_nimmt_einzeleintrag_und_regel_zurueck(anhaenge_seite):
    seite = await anhaenge_seite([], zahlungen=zahlungen_regel())
    await seite.locator("#zahlung").get_by_role("radio", name="Bankgebühr", exact=True).check()
    await immer_kaestchen(seite).check()
    await kein_beleg_knopf(seite).click()
    await expect(zahlung_zeilen(seite)).to_have_count(2)
    await seite.get_by_role("button", name="Rückgängig", exact=True).click()
    await expect(zahlung_zeilen(seite)).to_have_count(4)
    await expect(seite.locator("#regelKopf")).to_be_hidden()
    assert regel_zeilen(seite) == [] and ohne_beleg_zeilen(seite) == []


async def test_155_ac7_ohne_kaestchen_bleibt_rueckgaengig_wie_bisher_und_keine_regel(anhaenge_seite):
    seite = await anhaenge_seite([], zahlungen=zahlungen_regel())
    await seite.locator("#zahlung").get_by_role("radio", name="Bankgebühr", exact=True).check()
    await kein_beleg_knopf(seite).click()
    await expect(zahlung_zeilen(seite)).to_have_count(3)
    assert regel_zeilen(seite) == [] and ohne_beleg_zeilen(seite) == [("Z-AUS", "Bankgebühr")]
    await expect(seite.locator("#regelKopf")).to_be_hidden()


async def test_155_ac5_ohne_namen_gibt_es_das_kaestchen_nicht(anhaenge_seite):
    seite = await anhaenge_seite([], zahlungen=zahlungen_regel())
    await zahlung_zeilen(seite).nth(3).click()
    await expect(seite.locator("#zahlung .dsub")).to_contain_text(lang(tag_vor(60)))
    await expect(seite.locator("#zahlung").get_by_role("checkbox")).to_have_count(0)
    await zahlung_zeilen(seite).nth(0).click()
    await expect(seite.locator("#zahlung").get_by_role("checkbox")).to_have_count(1)


async def test_155_ac9_regel_gruppe_ist_keine_pfeiltasten_zeile(anhaenge_seite):
    seite = await anhaenge_seite([], zahlungen=zahlungen_regel())
    await seite.locator("#zahlung").get_by_role("radio", name="Bankgebühr", exact=True).check()
    await immer_kaestchen(seite).check()
    await kein_beleg_knopf(seite).click()
    await expect(seite.locator("#regelZeilen .zeile")).to_have_count(1)
    for _ in range(8):
        await seite.keyboard.press("ArrowDown")
    await expect(seite.locator("#regelZeilen .zeile.gewaehlt")).to_have_count(0)
    await expect(zahlung_zeilen(seite).nth(1)).to_have_class(re.compile(r"\bgewaehlt\b"))


async def test_155_ac9_schmal_gruppe_regeln_ohne_seitliches_rollen(anhaenge_seite):
    seite = await anhaenge_seite([], groesse=HANDY, zahlungen=zahlungen_regel())
    await zahlung_zeilen(seite).nth(0).click()
    await seite.locator("#zahlung").get_by_role("radio", name="Bankgebühr", exact=True).check()
    await immer_kaestchen(seite).check()
    assert await seite.evaluate(KEIN_SEITLICHES_ROLLEN)
    await kein_beleg_knopf(seite).click()
    await expect(seite.get_by_text("Kein Beleg nötig: Beispielbank AG", exact=True)).to_be_visible()
    await expect(seite.locator("#regelZeilen .zeile")).to_have_count(1)
    assert await seite.evaluate(KEIN_SEITLICHES_ROLLEN)
    aufheben = seite.locator("#regelZeilen").get_by_role("button", name="Aufheben", exact=True)
    assert (await aufheben.bounding_box())["height"] >= 44
    await aufheben.click()
    await expect(seite.locator("#regelKopf")).to_be_hidden()
    await expect(zahlung_zeilen(seite)).to_have_count(3)
    assert [a for a in seite.anfragen if not a.startswith(seite.adresse + "/")] == []


async def test_155_aufheben_fehler_lauf_409_meldung_regel_bleibt(anhaenge_seite):
    seite = await anhaenge_seite([], zahlungen=zahlungen_regel())
    await seite.locator("#zahlung").get_by_role("radio", name="Bankgebühr", exact=True).check()
    await immer_kaestchen(seite).check()
    await kein_beleg_knopf(seite).click()
    await expect(seite.locator("#regelZeilen .zeile")).to_have_count(1)
    await seite.route("**/api/regeln/*/aufheben", lambda r: r.fulfill(status=409, content_type="application/json",
                                                                       body='{"fehler": "lauf"}'))
    await seite.locator("#regelZeilen").get_by_role("button", name="Aufheben", exact=True).click()
    await expect(seite.locator("#regelZeilen .zeile")).to_have_count(1)
    assert regel_zeilen(seite) == [("BEISPIELBANKAG", "Bankgebühr")]


# ==== #158: Kasten „Woher kommt der Beleg?“ im Zahlungskasten (docs/specs/fast/belegquelle-je-gegenpartei.md) ========
# Kasten `#zahlung .belegquelle`, je Adresse eine Zeile `.quellzeile`.

GELERNT_158 = "rechnung@muster-hosting.example"
EIGEN_158 = "buchhaltung@muster-hosting.example"
PLATZHALTER_158 = "Weitere Absenderadresse, z. B. rechnung@firma.de"
HINWEIS_158 = ("Gilt für alle Zahlungen an Muster Hosting GmbH. Eine neue Adresse wird beim nächsten täglichen Lauf "
               "durchsucht.")


def zahlungen_158():
    """Offen: Muster Hosting (gelernte Quelle über H0), Lieferant ohne Paar, PayPal, ohne Namen; H0 wird gepaart."""
    from conftest import zahlung

    return [zahlung("H1", tag_vor(30), -11900, "Muster Hosting GmbH", "Hosting November"),
            zahlung("N1", tag_vor(35), -2500, "Muster Neu GmbH", "Erste Rechnung"),
            zahlung("P1", tag_vor(40), -3000, "PayPal Europe S.a.r.l.", "Kauf"),
            zahlung("L1", tag_vor(45), -100, None, ""),
            zahlung("H0", tag_vor(60), -11900, "Muster Hosting GmbH", "Hosting Oktober")]


def gelernt_158():
    """`vorher` für `anhaenge_seite`: H0 ist mit einem Beleg aus einer Mail von GELERNT_158 gepaart (wie der Lauf)."""
    async def vorher(seite):
        from belege import manifest, zuordnung

        zuordnung.Speicher(seite.m.bewegungen).speichere({}, [("H0", "S-H0", -11900, "name")], "2026-01-02T05:17:00+00:00")
        manifest.anhaengen(seite.m.konfig.index_pfad, manifest.Eintrag(
            sha256="S-H0", groesse=1, mime="application/pdf", format="pdf", dateiname="hosting-oktober.pdf",
            quelle="gmail", quell_id=None, empfangen_am=None, aufgenommen_am="2026-01-02T05:17:00+00:00",
            quell_info={"von": f"Muster Hosting <{GELERNT_158}>"}))
    return vorher


def quell_kasten(seite):
    return seite.locator("#zahlung .belegquelle")


def quell_zeilen(seite):
    return quell_kasten(seite).locator(".quellzeile")


def quell_feld(seite):
    return quell_kasten(seite).get_by_placeholder(PLATZHALTER_158, exact=True)


def hinzufuegen_knopf(seite):
    return quell_kasten(seite).get_by_role("button", name="Hinzufügen", exact=True)


def belegquelle_zeilen(seite):
    import sqlite3

    db = sqlite3.connect(seite.m.bewegungen)
    try:
        return db.execute("SELECT schluessel, adresse, art FROM belegquelle ORDER BY 1, 2").fetchall()
    except sqlite3.OperationalError:
        return []
    finally:
        db.close()


def aufgaben_abrufe(seite):
    return len([a for a in seite.anfragen if a.split("?")[0].endswith("/api/aufgaben")])


async def test_158_ac8_kasten_wortlaut_hinzufuegen_entfernen_auswahl_bleibt_und_neuladen_gleich(anhaenge_seite):
    # GIVEN eine offene Zahlung an Muster Hosting mit gelernter Adresse
    seite = await anhaenge_seite([], zahlungen=zahlungen_158(), vorher=gelernt_158())
    # WHEN der Betreiber die Zahlung wählt
    await zahlung_zeilen(seite).nth(0).click()
    await expect(seite.locator("#zahlung h2")).to_have_text("−119,00 €")
    kasten = quell_kasten(seite)
    # THEN zeigt der Kasten den Wortlaut der Spec
    await expect(kasten.get_by_text("Woher kommt der Beleg?", exact=True)).to_be_visible()
    await expect(kasten.get_by_text("Hier sucht das Programm jeden Tag nach Belegen von Muster Hosting GmbH.",
                                    exact=True)).to_be_visible()
    await expect(quell_zeilen(seite)).to_have_count(1)
    gelernt = quell_zeilen(seite).filter(has_text=GELERNT_158)
    await expect(gelernt.get_by_text(GELERNT_158, exact=True)).to_be_visible()
    await expect(gelernt.get_by_text("gelernt", exact=True)).to_be_visible()
    await expect(gelernt.get_by_role("button", name="Entfernen", exact=True)).to_be_visible()
    await expect(quell_feld(seite)).to_be_visible()
    await expect(hinzufuegen_knopf(seite)).to_be_visible()
    await expect(kasten.get_by_text(HINWEIS_158, exact=True)).to_be_visible()
    # Der Kasten steht zwischen „Beleg nachreichen“ und „Kein Beleg nötig?“.
    oben = await nachreichen_kasten(seite).bounding_box()
    mitte = await kasten.bounding_box()
    unten = await seite.locator("#zahlung").get_by_text("Kein Beleg nötig?", exact=True).bounding_box()
    assert oben["y"] + oben["height"] <= mitte["y"] and mitte["y"] + mitte["height"] <= unten["y"]
    abrufe = aufgaben_abrufe(seite)
    # WHEN er eine Adresse mit der Eingabetaste hinzufügt
    await quell_feld(seite).fill(EIGEN_158)
    await quell_feld(seite).press("Enter")
    # THEN steht sie mit Marke „von dir“ in der Liste
    await expect(quell_zeilen(seite)).to_have_count(2)
    await expect(quell_zeilen(seite).filter(has_text=EIGEN_158).get_by_text("von dir", exact=True)).to_be_visible()
    # WHEN er die gelernte entfernt
    await gelernt.get_by_role("button", name="Entfernen", exact=True).click()
    # THEN steht nur noch die neue Adresse mit „von dir“ da
    await expect(quell_zeilen(seite)).to_have_count(1)
    await expect(quell_zeilen(seite).get_by_text(EIGEN_158, exact=True)).to_be_visible()
    await expect(quell_zeilen(seite).get_by_text("von dir", exact=True)).to_be_visible()
    await expect(kasten.get_by_text("gelernt", exact=True)).to_have_count(0)
    # und die Zahlung bleibt ausgewählt, ohne dass die Liste neu geladen wurde
    await expect(zahlung_zeilen(seite).nth(0)).to_have_class(re.compile(r"\bgewaehlt\b"))
    await expect(seite.locator("#zahlung h2")).to_have_text("−119,00 €")
    assert aufgaben_abrufe(seite) == abrufe
    assert belegquelle_zeilen(seite) == [("MUSTERHOSTINGGMBH", EIGEN_158, "hinzu"), ("MUSTERHOSTINGGMBH", GELERNT_158, "aus")]
    # WHEN die Seite neu geladen wird, THEN ist der Stand derselbe
    await seite.reload()
    await zahlung_zeilen(seite).nth(0).click()
    await expect(seite.locator("#zahlung h2")).to_have_text("−119,00 €")
    await expect(quell_zeilen(seite)).to_have_count(1)
    await expect(quell_zeilen(seite).get_by_text(EIGEN_158, exact=True)).to_be_visible()
    await expect(quell_zeilen(seite).get_by_text("von dir", exact=True)).to_be_visible()
    assert [a for a in seite.anfragen if not a.startswith(seite.adresse + "/")] == []


async def test_158_ac8_ohne_bekannte_adresse_eigener_satz_dann_hinzufuegen_per_knopf(anhaenge_seite):
    # GIVEN eine offene Zahlung an einen Lieferanten ohne bisheriges Paar
    seite = await anhaenge_seite([], zahlungen=zahlungen_158(), vorher=gelernt_158())
    # WHEN der Betreiber sie wählt
    await zahlung_zeilen(seite).nth(1).click()
    await expect(seite.locator("#zahlung h2")).to_have_text("−25,00 €")
    kasten = quell_kasten(seite)
    # THEN steht der Satz ohne Adresse, keine Zeile, das Feld ist da
    await expect(kasten.get_by_text("Noch ist keine Absenderadresse für Muster Neu GmbH bekannt.", exact=True)).to_be_visible()
    await expect(quell_zeilen(seite)).to_have_count(0)
    await expect(quell_feld(seite)).to_be_visible()
    # WHEN er eine Adresse per Knopf hinzufügt
    await quell_feld(seite).fill("rechnung@muster-neu.example")
    await hinzufuegen_knopf(seite).click()
    # THEN steht sie mit „von dir“ da und der Satz mit Adressen
    await expect(quell_zeilen(seite)).to_have_count(1)
    await expect(quell_zeilen(seite).get_by_text("von dir", exact=True)).to_be_visible()
    await expect(kasten.get_by_text("Hier sucht das Programm jeden Tag nach Belegen von Muster Neu GmbH.",
                                    exact=True)).to_be_visible()
    await expect(zahlung_zeilen(seite).nth(1)).to_have_class(re.compile(r"\bgewaehlt\b"))
    assert belegquelle_zeilen(seite) == [("MUSTERNEUGMBH", "rechnung@muster-neu.example", "hinzu")]


async def test_158_ac9_ungueltige_eingabe_fehler_am_feld_liste_unveraendert(anhaenge_seite):
    # GIVEN die gewählte Zahlung an Muster Hosting mit gelernter Adresse
    seite = await anhaenge_seite([], zahlungen=zahlungen_158(), vorher=gelernt_158())
    await zahlung_zeilen(seite).nth(0).click()
    await expect(quell_zeilen(seite)).to_have_count(1)
    # WHEN der Betreiber eine ungültige Eingabe macht und „Hinzufügen“ drückt
    await quell_feld(seite).fill("rechnung")
    await hinzufuegen_knopf(seite).click()
    # THEN erscheint der Fehler am Feld, und die Liste bleibt unverändert
    meldung = quell_kasten(seite).get_by_text("Das ist keine vollständige E-Mail-Adresse.", exact=True)
    await expect(meldung).to_be_visible()
    await expect(quell_zeilen(seite)).to_have_count(1)
    await expect(quell_zeilen(seite).get_by_text(GELERNT_158, exact=True)).to_be_visible()
    await expect(zahlung_zeilen(seite).nth(0)).to_have_class(re.compile(r"\bgewaehlt\b"))
    assert belegquelle_zeilen(seite) == []


@pytest.mark.parametrize("status,fehler,satz", [(400, "zu-viele", "Mehr als zehn Adressen gehen nicht."),
                                                (409, "lauf", LAUF), (503, "datenbank", DATENBANK)])
async def test_158_ac9_abweisung_des_dienstes_satz_im_kasten_liste_unveraendert(anhaenge_seite, status, fehler, satz):
    # GIVEN der Dienst weist das Hinzufügen ab
    async def vorher(seite):
        await gelernt_158()(seite)
        await seite.route("**/api/zahlungen/*/quelle", lambda r: r.fulfill(
            status=status, content_type="application/json", body=json.dumps({"fehler": fehler})))

    seite = await anhaenge_seite([], zahlungen=zahlungen_158(), vorher=vorher)
    await zahlung_zeilen(seite).nth(0).click()
    # WHEN der Betreiber eine gültige Adresse hinzufügt
    await quell_feld(seite).fill(EIGEN_158)
    await hinzufuegen_knopf(seite).click()
    # THEN steht der Satz im Kasten, die Liste und die Auswahl bleiben
    await expect(quell_kasten(seite).get_by_text(satz, exact=True)).to_be_visible()
    await expect(quell_zeilen(seite)).to_have_count(1)
    await expect(seite.locator("#zahlung h2")).to_have_text("−119,00 €")
    assert belegquelle_zeilen(seite) == []


async def test_158_ac10_kein_kasten_bei_zahlungsdienst_oder_ohne_namen(anhaenge_seite):
    # GIVEN offene Zahlungen an Muster Hosting, PayPal und ohne Namen
    seite = await anhaenge_seite([], zahlungen=zahlungen_158(), vorher=gelernt_158())
    await zahlung_zeilen(seite).nth(0).click()
    await expect(quell_kasten(seite)).to_have_count(1)
    # WHEN der Betreiber die Zahlung an PayPal wählt, THEN gibt es keinen Kasten
    await zahlung_zeilen(seite).nth(2).click()
    await expect(seite.locator("#zahlung h2")).to_have_text("−30,00 €")
    await expect(quell_kasten(seite)).to_have_count(0)
    await expect(seite.get_by_text("Woher kommt der Beleg?", exact=True)).to_have_count(0)
    # WHEN er die Zahlung ohne Namen wählt, THEN auch nicht
    await zahlung_zeilen(seite).nth(3).click()
    await expect(seite.locator("#zahlung h2")).to_have_text("−1,00 €")
    await expect(quell_kasten(seite)).to_have_count(0)
    await expect(seite.get_by_text("Woher kommt der Beleg?", exact=True)).to_have_count(0)
    # „Beleg nachreichen“ bleibt
    await expect(nachreichen_kasten(seite).get_by_text("Beleg nachreichen", exact=True)).to_be_visible()


# ==== #182 Übergabe-Ansicht rollt am Handy nicht seitlich ==============================================================

@pytest.mark.parametrize("breite", [320, 390])
async def test_182_uebergabe_rollt_am_handy_nicht_seitlich(paket_seite, breite):
    """Bei Handybreite bleibt die Seite „Übergabe“ samt Knopfzeile und Hinweis innerhalb des Bildschirms."""
    seite = await paket_seite()
    await seite.set_viewport_size({"width": breite, "height": 844})
    await expect(_tun(seite).get_by_text(PAKET_HINWEIS, exact=True)).to_be_visible()
    breiter = await seite.evaluate("""() => [...document.querySelectorAll('body *')].filter(e => e.getBoundingClientRect().right > innerWidth + 0.5)
        .map(e => e.tagName + '#' + e.id + '.' + e.className)""")
    assert await seite.evaluate(KEIN_SEITLICHES_ROLLEN), breiter
    hinweis = await seite.locator("#paketHinweis").bounding_box()
    assert hinweis["x"] + hinweis["width"] <= breite + 0.5, hinweis
# ==== #171: Offener Anhang „Gehört zu einer Zahlung?“ (AC-3 bis AC-5, Desktop) ===============================# Annahme der Markup-Kennungen (Linie #165, Stile der Vorschlagszeilen aus #167 wiederverwendet): Kasten
# `#anhang .vorschlaege` in der gemeinsamen Ansicht offener Anhänge und Mails, je Zahlung eine Zeile `.vorschlag` mit
# „Ansehen“ (wählt die Zahlung) und einem Knopf „Zuordnen“. Daten wie #167: Z-AUS (−4,90 €, vor 30 Tagen) passt im
# Betrag zum Anhang (Belegdatum vor 31 Tagen) und zur Mail (vor 33 Tagen); Z-EIN passt zu nichts, der Vertrag zu nichts.

HINWEIS_171 = "Beim Zuordnen kommt der Anhang unverändert ins Archiv und gehört dann zur Zahlung."


def zahlung_kasten_171(seite):
    return seite.locator("#anhang .vorschlaege")


def zahlung_vorschlag_171(seite, text):
    return zahlung_kasten_171(seite).locator(".vorschlag").filter(has_text=text)


def zuordnen_knoepfe_171(seite):
    return zahlung_kasten_171(seite).get_by_role("button", name="Zuordnen", exact=True)


def _archiviert_171(seite, name):
    from belege import archiv

    return archiv.LokalesArchiv(seite.m.konfig.archiv_pfad).lese(archiv.dokument_schluessel(seite.m.sha(name)))


async def test_171_ac3_457_hauptknopf_archivieren_und_zuordnen_mit_folge_sonst_archivieren(anhaenge_seite):
    # GIVEN ein offener Anhang und eine offene Mail mit je einer passenden Zahlung, ein Anhang ohne passende Zahlung
    seite = await anhaenge_seite(_standard_167("scan-auftrag-118.pdf", "reiseunterlagen.pdf", "vertrag-2027.pdf"),
                                 zahlungen=zahlungen_167(), vorher=vorbereiten_167(mail=True))
    # WHEN der Anhang gewählt ist (der neueste ist es schon)
    await expect(seite.locator("#anhang h2")).to_have_text("Beispiel Werkstatt GmbH")
    # THEN ist der Hauptknopf „Archivieren und zuordnen“, seine Folge steht darunter, es gibt keinen Kasten (#457)
    await expect(knopf(seite, "Archivieren und zuordnen")).to_be_visible()
    await expect(seite.locator("#archivierenFolge")).to_have_text(f"Wird der Zahlung vom {kurz(tag_vor(30))} (4,90 €) zugeordnet")
    await expect(zahlung_kasten_171(seite)).to_have_count(0)
    await expect(knopf(seite, "Archivieren")).to_have_count(0)
    await expect(knopf(seite, "Ohne Zahlung archivieren")).to_be_visible()
    await expect(seite.locator("#ohneZahlungZeile")).to_contain_text("nur archivieren, nicht zuordnen")
    await expect(knopf(seite, "Weglassen")).to_be_visible()
    await expect(seite.locator("#entscheiden .folge").last).to_have_text("Kein Beleg, verschwindet aus der Liste")
    # WHEN die offene Mail gewählt wird, THEN ist „Rechnung hochladen“ der Hauptknopf, ihre Zahlung steht im Kasten
    await anhang_zeile(seite, "Ihre Reiseunterlagen").click()
    await expect(seite.locator("#anhang h2")).to_have_text("Beispiel Bahn")
    await expect(knopf(seite, "Rechnung hochladen")).to_be_visible()
    await expect(knopf(seite, "Archivieren und zuordnen")).to_have_count(0)
    await expect(zahlung_kasten_171(seite).locator(".vorschlag")).to_have_count(1)
    # WHEN ein Anhang ohne passende Zahlung gewählt wird, THEN heißt der Knopf „Archivieren“ mit eigener Folge
    await anhang_zeile(seite, "Vertrag und Konditionen 2027").click()
    await expect(seite.locator("#anhang h2")).to_have_text("Beispiel Software Ltd.")
    await expect(knopf(seite, "Archivieren")).to_be_visible()
    await expect(seite.locator("#archivierenFolge")).to_have_text("Kommt unveränderbar ins Archiv")
    await expect(knopf(seite, "Ohne Zahlung archivieren")).to_be_hidden()
    assert await seite.evaluate(KEIN_SEITLICHES_ROLLEN)


@pytest.mark.parametrize("name,betreff", [("scan-auftrag-118.pdf", "Ihr Auftrag 2026-118"),
                                          ("reiseunterlagen.pdf", "Ihre Reiseunterlagen")])
async def test_171_ac4_zuordnen_datei_unveraendert_im_archiv_anhang_und_zahlung_verschwinden(anhaenge_seite, name, betreff):
    # GIVEN der Kasten bei einem offenen Anhang bzw. einer offenen Mail
    seite = await anhaenge_seite(_standard_167("scan-auftrag-118.pdf", "reiseunterlagen.pdf"), zahlungen=zahlungen_167(),
                                 vorher=vorbereiten_167(mail=True))
    await anhang_zeile(seite, betreff).click()
    original, sha = seite.m.anhaenge[name]["daten"], seite.m.sha(name)
    # WHEN „Archivieren und zuordnen“ (Datei, #457: kein Kasten bei einer Zahlung) bzw. im Kasten „Zuordnen“ (Mail) geklickt wird
    if name == "reiseunterlagen.pdf":
        await zuordnen_knoepfe_171(seite).click()
    else:
        await knopf(seite, "Archivieren und zuordnen").click()
    # THEN verschwinden Anhang und Zahlung, die Leiste meldet es, die Datei liegt unverändert im Archiv
    await expect(seite.get_by_text(f"Beleg zugeordnet: {name}", exact=True)).to_be_visible()
    await expect(anhang_zeile(seite, betreff)).to_have_count(0)
    await expect(anhang_zeilen(seite)).to_have_count(1)
    await expect(zahlung_zeilen(seite)).to_have_count(1)
    await expect(zahlung_zeilen(seite).filter(has_text="Beispielbank AG")).to_have_count(0)
    assert zuordnung_zeilen(seite) == [("Z-AUS", "manuell")]
    assert [e.sha256 for e in seite.m.index()] == [sha] and _archiviert_171(seite, name) == original
    assert sha not in seite.m.zustand().get("anhaenge", {})


async def test_171_ac4_abweisung_satz_im_kasten_anhang_bleibt_gewaehlt_knoepfe_waehrend_anfrage_gesperrt(anhaenge_seite):
    from conftest import zahlung

    frei = asyncio.Event()

    async def vorher(seite):
        await vorbereiten_167()(seite)

        async def abweisen(route):
            await frei.wait()
            await route.fulfill(status=409, content_type="application/json", body=json.dumps({"fehler": "vergeben"}))

        await seite.route("**/api/zahlungen/*/zuordnen", abweisen)

    # GIVEN der Kasten bei einem offenen Anhang mit zwei passenden Zahlungen
    zahlungen = zahlungen_167() + [zahlung("Z-AUS2", tag_vor(36), -490, "Erfundene Kasse", "Barzahlung")]
    seite = await anhaenge_seite(_standard_167("scan-auftrag-118.pdf", "reiseunterlagen.pdf"), zahlungen=zahlungen,
                                 vorher=vorher)
    await expect(seite.locator("#anhang h2")).to_have_text("Beispiel Werkstatt GmbH")
    await expect(zuordnen_knoepfe_171(seite)).to_have_count(2)
    # WHEN „Zuordnen“ geklickt wird, THEN sind während der Anfrage alle „Zuordnen“-Knöpfe gesperrt
    await zahlung_vorschlag_171(seite, "Beispielbank AG").get_by_role("button", name="Zuordnen", exact=True).click()
    for i in range(2):
        await expect(zuordnen_knoepfe_171(seite).nth(i)).to_be_disabled()
    frei.set()
    # THEN steht bei Abweisung der Satz im Kasten, der Anhang bleibt gewählt, nichts wird geschrieben
    await expect(zahlung_kasten_171(seite).get_by_text("Dieser Beleg gehört schon zu einer anderen Zahlung.",
                                                        exact=True)).to_be_visible()
    await expect(seite.locator("#anhang h2")).to_have_text("Beispiel Werkstatt GmbH")
    await expect(anhang_zeile(seite, "Ihr Auftrag 2026-118")).to_have_class(re.compile(r"\bgewaehlt\b"))
    await expect(anhang_zeilen(seite)).to_have_count(2)
    await expect(zahlung_zeilen(seite)).to_have_count(3)
    await expect(zuordnen_knoepfe_171(seite).first).to_be_enabled()
    assert zuordnung_zeilen(seite) == [] and seite.m.index() == [] and seite.m.archiv_dateien() == []


async def test_171_ac5_ansehen_waehlt_die_zahlung_ohne_zahlung_archivieren_wie_bisher_mit_rueckfrage(anhaenge_seite):
    # GIVEN der Kasten beim offenen Anhang
    seite = await anhaenge_seite(_standard_167("scan-auftrag-118.pdf", "reiseunterlagen.pdf"), zahlungen=zahlungen_167(),
                                 vorher=vorbereiten_167(mail=True))
    await expect(knopf(seite, "Archivieren und zuordnen")).to_be_visible()
    # WHEN „a“ gedrückt wird, THEN die Rückfrage wie bisher; nichts ist archiviert
    await seite.keyboard.press("a")
    await expect(seite.get_by_text("Wirklich archivieren?", exact=True)).to_be_visible()
    await expect(knopf(seite, "Ja, archivieren")).to_be_visible()
    await expect(knopf(seite, "Archivieren und zuordnen")).to_be_hidden()
    assert seite.m.index() == [] and seite.m.archiv_dateien() == []
    # WHEN „Abbrechen“ und dann „Ohne Zahlung archivieren“ geklickt wird, THEN archiviert ohne Zuordnung
    await knopf(seite, "Abbrechen").click()
    await knopf(seite, "Ohne Zahlung archivieren").click()
    await expect(seite.get_by_text("Archiviert: scan-auftrag-118.pdf")).to_be_visible()
    assert [e.dateiname for e in seite.m.index()] == ["scan-auftrag-118.pdf"] and zuordnung_zeilen(seite) == []
    # WHEN bei der Mail „Mail archivieren“ geklickt wird, THEN archiviert ohne Zuordnung
    await expect(seite.locator("#anhang h2")).to_have_text("Beispiel Bahn")
    await knopf(seite, "Mail archivieren").click()
    await expect(seite.get_by_text("Archiviert: reiseunterlagen.pdf")).to_be_visible()
    assert sorted(e.dateiname for e in seite.m.index()) == ["reiseunterlagen.pdf", "scan-auftrag-118.pdf"]
    assert zuordnung_zeilen(seite) == []
    await expect(zahlung_zeilen(seite)).to_have_count(2)


# ==== #177: Funde der Belegrecherche im Kasten „Passt einer dieser Belege?“ (AC-10 bis AC-12) ========================
# Zeilen der Tabelle `recherche` und Postfach-Mails legen die Hilfen aus test_dienst an (`_recherche_177`, `_postfach_177`).

BEGRUENDUNG_SICHER_177 = "Betrag, Datum und Absender passen genau."
BEGRUENDUNG_MITTEL_177 = "Betrag passt, der Absender nur ungefähr."
BEGRUENDUNG_SCHWACH_177 = "Betrag passt, die Rechnung liegt nur als Link vor."


def zahlungen_177():
    from conftest import zahlung

    return [zahlung("Z-S", tag_vor(30), -490, "Beispielbank AG", "Kontoführung November"),
            zahlung("Z-M", tag_vor(32), -1234, "Erfundener Laden", "Bestellung 4711"),
            zahlung("Z-W", tag_vor(34), -2500, "Muster Funk GmbH", "Kundennr 0815"),
            zahlung("Z-N", tag_vor(36), -3300, "Muster Versand", ""),
            zahlung("Z-O", tag_vor(38), -777, "Muster Verein", "")]


async def test_177_ac10_sicher_oben_mittel_mit_sicherheit_schwach_nur_hinweis_ohne_funde_wie_bisher(anhaenge_seite):
    from test_dienst import _nicht_gefunden_177, _postfach_177, _recherche_177

    # GIVEN je ein sicherer (offener Anhang, sonst zweiter Regel-Vorschlag), mittlerer (Postfach) und schwacher Fund,
    # dazu „nicht gefunden“ und eine Zahlung ohne Funde
    async def vorher(seite):
        await vorbereiten_167()(seite)  # beide Anhänge passen mit 4,90 € zu Z-S, „reiseunterlagen.pdf“ stünde an zweiter Stelle
        seite.m.konfig.recherche_aktiv = True
        sha, _ = _postfach_177(seite.m)
        _recherche_177(seite.m, "Z-S", quelle="merkliste", sha256=seite.m.sha("reiseunterlagen.pdf"),
                       mail_id="m-reiseunterlagen.pdf", stufe="sicher", sicherheit=92, begruendung=BEGRUENDUNG_SICHER_177)
        _recherche_177(seite.m, "Z-M", sha256=sha, mail_id="m-fund-177", stufe="mittel", sicherheit=72,
                       begruendung=BEGRUENDUNG_MITTEL_177)
        _recherche_177(seite.m, "Z-W", sha256="5" * 64, mail_id="m-schwach", teil_id="mail", stufe="schwach",
                       sicherheit=35, begruendung=BEGRUENDUNG_SCHWACH_177, naechster_schritt="Rechnung über den Link abrufen")
        _nicht_gefunden_177(seite.m, "Z-N")

    seite = await anhaenge_seite(_standard_167("scan-auftrag-118.pdf", "reiseunterlagen.pdf"), zahlungen=zahlungen_177(),
                                 vorher=vorher)
    kasten, zeilen = vorschlaege_kasten(seite), vorschlaege_kasten(seite).locator(".vorschlag")
    # WHEN die Zahlung mit dem sicheren Fund gewählt ist, THEN steht er mit Marke „Sicher“ ganz oben
    await zahlung_waehlen(seite, 0)
    await expect(seite.locator("#zahlung h2")).to_have_text("−4,90 €")
    await expect(zeilen).to_have_count(2)
    await expect(zeilen.nth(0)).to_contain_text("reiseunterlagen.pdf")
    await expect(zeilen.nth(0).get_by_text("Sicher", exact=True)).to_be_visible()
    await expect(zeilen.nth(0).get_by_text("Sicherheit 92 von 100", exact=True)).to_be_visible()
    await expect(zeilen.nth(0).get_by_text(BEGRUENDUNG_SICHER_177, exact=True)).to_be_visible()
    await expect(zeilen.nth(1)).to_contain_text("scan-auftrag-118.pdf")
    await expect(zeilen.nth(1).get_by_text("Sicher", exact=True)).to_have_count(0)
    await expect(zuordnen_knoepfe(seite)).to_have_count(2)
    # WHEN der mittlere Fund, THEN Sicherheit, Begründung, Fundort und „Zuordnen“, ohne Marke „Sicher“
    await zahlung_zeilen(seite).nth(1).click()
    await expect(seite.locator("#zahlung h2")).to_have_text("−12,34 €")
    await expect(zeilen).to_have_count(1)
    postfach = vorschlag_zeile(seite, "Im Postfach gefunden")
    await expect(postfach).to_have_count(1)
    await expect(postfach.get_by_text("Sicherheit 72 von 100", exact=True)).to_be_visible()
    await expect(postfach.get_by_text(BEGRUENDUNG_MITTEL_177, exact=True)).to_be_visible()
    await expect(postfach.get_by_role("button", name="Zuordnen", exact=True)).to_be_visible()
    await expect(postfach.get_by_text("Sicher", exact=True)).to_have_count(0)
    # WHEN der schwache Fund, THEN nur der Hinweis mit dem nächsten Schritt, ohne „Zuordnen“
    await zahlung_zeilen(seite).nth(2).click()
    await expect(seite.locator("#zahlung h2")).to_have_text("−25,00 €")
    await expect(kasten.get_by_text(f"Mögliche Rechnung, aber zu unsicher zum Zuordnen: {BEGRUENDUNG_SCHWACH_177}",
                                    exact=True)).to_be_visible()
    await expect(kasten.get_by_text("Nächster Schritt: Rechnung über den Link abrufen", exact=True)).to_be_visible()
    await expect(zeilen).to_have_count(0)
    await expect(zuordnen_knoepfe(seite)).to_have_count(0)
    # WHEN „nicht gefunden“, THEN der Hinweis ohne Fund
    await zahlung_zeilen(seite).nth(3).click()
    await expect(seite.locator("#zahlung h2")).to_have_text("−33,00 €")
    await expect(kasten.get_by_text("Die Recherche hat keinen passenden Beleg gefunden.", exact=True)).to_be_visible()
    await expect(kasten.get_by_text("Nächster Schritt: beim Lieferanten anfordern", exact=True)).to_be_visible()
    await expect(zuordnen_knoepfe(seite)).to_have_count(0)
    # WHEN eine Zahlung ohne Funde, THEN sieht der Kasten aus wie bisher
    await zahlung_zeilen(seite).nth(4).click()
    await expect(seite.locator("#zahlung h2")).to_have_text("−7,77 €")
    await expect(kasten.get_by_text("Passt einer dieser Belege?", exact=True)).to_be_visible()
    await expect(suchfeld_170(seite)).to_be_visible()
    await expect(zeilen).to_have_count(0)
    for wort in ("Sicherheit", "Nächster Schritt", "Recherche", "Im Postfach gefunden"):
        await expect(kasten).not_to_contain_text(wort)


async def test_177_ac11_postfach_fund_zuordnen_zahlung_weg_leiste_datei_im_archiv(anhaenge_seite):
    from belege import archiv
    from test_dienst import _postfach_177, _recherche_177

    funde = {}

    async def vorher(seite):
        seite.m.konfig.recherche_aktiv = True
        funde["sha"], funde["daten"] = _postfach_177(seite.m)
        _recherche_177(seite.m, "Z-S", sha256=funde["sha"], mail_id="m-fund-177", stufe="sicher", sicherheit=92,
                       begruendung=BEGRUENDUNG_SICHER_177)

    seite = await anhaenge_seite([], zahlungen=[zahlungen_177()[0], zahlungen_177()[4]], vorher=vorher)
    await zahlung_zeilen(seite).nth(0).click()
    await expect(seite.locator("#zahlung h2")).to_have_text("−4,90 €")
    zeile = vorschlag_zeile(seite, "Im Postfach gefunden")
    await expect(zeile.get_by_text("Sicher", exact=True)).to_be_visible()
    merkliste_vorher = seite.m.zustand_roh()
    # WHEN „Zuordnen“ geklickt wird
    await zeile.get_by_role("button", name="Zuordnen", exact=True).click()
    # THEN verschwindet die Zahlung, die Leiste meldet es, das Archiv enthält die Datei unverändert
    await expect(zahlung_zeilen(seite)).to_have_count(1)
    await expect(seite.locator("#zahlung h2")).to_have_text("−7,77 €")
    await expect(seite.get_by_text("Beleg zugeordnet: fund-177.pdf", exact=True)).to_be_visible()
    assert zuordnung_zeilen(seite) == [("Z-S", "manuell")]
    assert [e.sha256 for e in seite.m.index()] == [funde["sha"]]
    assert archiv.LokalesArchiv(seite.m.konfig.archiv_pfad).lese(archiv.dokument_schluessel(funde["sha"])) == funde["daten"]
    assert seite.m.zustand_roh() == merkliste_vorher


NEUE_WORTLAUTE_177 = ("Sicher", "Sicherheit {n} von 100", "Im Postfach gefunden",
                      "Mögliche Rechnung, aber zu unsicher zum Zuordnen: {begruendung}",
                      "Die Recherche hat keinen passenden Beleg gefunden.", "Nächster Schritt: {schritt}")
WERKZEUGWORT = re.compile(r"\b(git|github|commit|branch|merge|rebase|pull request|pytest|tests?|testlauf|playwright|"
                          r"workflow|claude|sha-?256|json|sqlite|api|issue|spec)\b", re.I)


def ohne_claude_208(schluessel, wert):
    """#208: Der Kasten „Hinweis an Claude“ nennt Claude beim Namen (Spec, Wortlaut vom PO); nur dort zählt es nicht.
    #284: ebenso das Fenster „Claude“ (Texte `claude.*`, Wortlaut aus der Spec). #460: ebenso „Mit Claude besprechen“ in
    der Prüfansicht (Texte `gespraech.*`, Wortlaut freigegeben) und dessen Änderungsnotizen (#479, #486); #511: die Claude-App."""
    return re.sub(r"\bClaude\b", "", wert) if schluessel.startswith(("zhinweis.", "claude.", "gespraech.", "notiz.31.", "notiz.33.", "notiz.38.", "notiz.41.", "notiz.49.")) else wert


def test_177_ac12_neue_texte_im_katalog_und_kein_werkzeugwort():
    from belege import texte_de

    werte = set(texte_de.TEXTE.values())
    assert [w for w in NEUE_WORTLAUTE_177 if w not in werte] == []
    assert [(k, v) for k, v in texte_de.TEXTE.items() if WERKZEUGWORT.search(ohne_claude_208(k, v))] == []


# ==== #179: Fund ablehnen (docs/specs/fast/recherche-ablehnen.md, AC-5) ================================================
# Neben „Zuordnen“ steht in jeder Zeile mit Recherche-Fund der Knopf „Ablehnen“ (Desktop-Breite); ein Klick lässt den Fund
# verschwinden (Zeile bzw. Kennzeichnung), Zahlung und Regel-Vorschläge bleiben, und nach dem Neuladen kommt er nicht zurück.

def ablehnen_knoepfe_179(seite):
    return vorschlaege_kasten(seite).get_by_role("button", name="Ablehnen", exact=True)


def ablehnungen_179(seite):
    import sqlite3

    db = sqlite3.connect(seite.m.bewegungen)
    try:
        return db.execute("SELECT finom_id, sha256, stufe, sicherheit FROM ablehnung ORDER BY rowid").fetchall()
    except sqlite3.OperationalError:
        return []
    finally:
        db.close()


async def test_179_ac5_knopf_ablehnen_neben_zuordnen_fund_verschwindet_regel_vorschlag_bleibt_auch_nach_neuladen(anhaenge_seite):
    from test_dienst import _postfach_177, _recherche_177

    funde = {}

    # GIVEN ein sicherer Fund auf einen offenen Anhang (dazu ein Regel-Vorschlag) und ein mittlerer Postfach-Fund
    async def vorher(seite):
        await vorbereiten_167()(seite)
        seite.m.konfig.recherche_aktiv = True
        funde["sha"], _ = _postfach_177(seite.m)
        _recherche_177(seite.m, "Z-S", quelle="merkliste", sha256=seite.m.sha("reiseunterlagen.pdf"),
                       mail_id="m-reiseunterlagen.pdf", stufe="sicher", sicherheit=92, begruendung=BEGRUENDUNG_SICHER_177)
        _recherche_177(seite.m, "Z-M", sha256=funde["sha"], mail_id="m-fund-177", stufe="mittel", sicherheit=72,
                       begruendung=BEGRUENDUNG_MITTEL_177)

    seite = await anhaenge_seite(_standard_167("scan-auftrag-118.pdf", "reiseunterlagen.pdf"),
                                 zahlungen=[zahlungen_177()[0], zahlungen_177()[1]], vorher=vorher)
    zeilen = vorschlaege_kasten(seite).locator(".vorschlag")
    await zahlung_waehlen(seite, 0)
    await expect(seite.locator("#zahlung h2")).to_have_text("−4,90 €")
    await expect(zeilen).to_have_count(2)
    # THEN steht in der Zeile des Funds „Ablehnen“ neben „Zuordnen“, die Regel-Zeile hat nur „Zuordnen“
    fund = vorschlag_zeile(seite, "reiseunterlagen.pdf")
    await expect(fund.get_by_role("button", name="Zuordnen", exact=True)).to_be_visible()
    await expect(fund.get_by_role("button", name="Ablehnen", exact=True)).to_be_visible()
    zu, ab = (fund.get_by_role("button", name=n, exact=True).bounding_box() for n in ("Zuordnen", "Ablehnen"))
    zu, ab = await zu, await ab
    assert abs((zu["y"] + zu["height"] / 2) - (ab["y"] + ab["height"] / 2)) < zu["height"]  # nebeneinander, nicht darunter
    await expect(ablehnen_knoepfe_179(seite)).to_have_count(1)
    await expect(zuordnen_knoepfe(seite)).to_have_count(2)
    # WHEN „Ablehnen“ geklickt wird
    await fund.get_by_role("button", name="Ablehnen", exact=True).click()
    # THEN verschwindet die Kennzeichnung der Recherche; beide Anhänge bleiben Regel-Vorschläge, die Zahlung bleibt
    await expect(zeilen).to_have_count(2)
    await expect(vorschlag_zeile(seite, "reiseunterlagen.pdf")).to_have_count(1)
    await expect(vorschlag_zeile(seite, "Sicherheit 92 von 100")).to_have_count(0)
    await expect(vorschlaege_kasten(seite).get_by_text("Sicher", exact=True)).to_have_count(0)
    await expect(ablehnen_knoepfe_179(seite)).to_have_count(0)
    await expect(zahlung_zeilen(seite)).to_have_count(2)
    assert ablehnungen_179(seite) == [("Z-S", seite.m.sha("reiseunterlagen.pdf"), "sicher", 92)]
    # WHEN neu geladen wird, THEN kommt er nicht zurück
    await seite.reload()
    await zahlung_waehlen(seite, 0)
    await expect(seite.locator("#zahlung h2")).to_have_text("−4,90 €")
    await expect(zeilen).to_have_count(2)
    await expect(vorschlag_zeile(seite, "Sicherheit 92 von 100")).to_have_count(0)
    await expect(ablehnen_knoepfe_179(seite)).to_have_count(0)
    await expect(vorschlaege_kasten(seite).get_by_text("Sicher", exact=True)).to_have_count(0)
    # der mittlere Postfach-Fund: Zeile weg (die ganze Zeile), Zahlung bleibt
    await zahlung_zeilen(seite).nth(1).click()
    await expect(seite.locator("#zahlung h2")).to_have_text("−12,34 €")
    postfach = vorschlag_zeile(seite, "Im Postfach gefunden")
    await expect(postfach.get_by_role("button", name="Ablehnen", exact=True)).to_be_visible()
    await postfach.get_by_role("button", name="Ablehnen", exact=True).click()
    await expect(zeilen).to_have_count(0)
    await expect(zahlung_zeilen(seite)).to_have_count(2)
    assert [(z, s) for z, _, s, _ in ablehnungen_179(seite)] == [("Z-S", "sicher"), ("Z-M", "mittel")]


# ==== #198: DATEV-Funde im Kasten (docs/specs/fast/recherche-datev-funde-kasten.md, AC-7, AC-8) ======================

async def test_198_ac7_datev_funde_im_kasten_zuordnen_ist_bestaetigen(anhaenge_seite, tmp_path):
    import sqlite3

    from test_dienst import _bestand_198, _datev_datei_198, _datev_fund_198

    funde = {}

    async def vorher(seite):
        seite.m.konfig.recherche_aktiv = True
        ordner = _bestand_198(seite, tmp_path)
        funde["sicher"], _ = _datev_datei_198(ordner, "sicher-198.pdf")
        funde["mittel"], _ = _datev_datei_198(ordner, "mittel-198.pdf")
        funde["schwach"], _ = _datev_datei_198(ordner, "schwach-198.pdf")
        _datev_fund_198(seite, "Z-S", funde["sicher"], stufe="sicher", sicherheit=92, begruendung=BEGRUENDUNG_SICHER_177)
        _datev_fund_198(seite, "Z-M", funde["mittel"], stufe="mittel", sicherheit=72, begruendung=BEGRUENDUNG_MITTEL_177)
        _datev_fund_198(seite, "Z-W", funde["schwach"], stufe="schwach", sicherheit=35, begruendung=BEGRUENDUNG_SCHWACH_177,
                        naechster_schritt="Beleg liegt bei DATEV")

    seite = await anhaenge_seite([], zahlungen=zahlungen_177()[:3], vorher=vorher)
    kasten, zeilen = vorschlaege_kasten(seite), vorschlaege_kasten(seite).locator(".vorschlag")
    # WHEN der sichere Fund gewählt ist, THEN Fundort, Marke, Sicherheit, Begründung und der Hinweis zum Bestand
    await zahlung_zeilen(seite).nth(0).click()
    await expect(seite.locator("#zahlung h2")).to_have_text("−4,90 €")
    await expect(zeilen).to_have_count(1)
    await expect(zeilen.nth(0).get_by_text("Beleg liegt bei DATEV", exact=True)).to_be_visible()
    await expect(zeilen.nth(0).get_by_text("Sicher", exact=True)).to_be_visible()
    await expect(zeilen.nth(0).get_by_text("Sicherheit 92 von 100", exact=True)).to_be_visible()
    await expect(zeilen.nth(0).get_by_text(BEGRUENDUNG_SICHER_177, exact=True)).to_be_visible()
    await expect(kasten.get_by_text("Der Beleg bleibt bei DATEV, ins Archiv kommt nichts.", exact=True)).to_be_visible()
    # der mittlere Fund: ohne Marke „Sicher“
    await zahlung_zeilen(seite).nth(1).click()
    await expect(seite.locator("#zahlung h2")).to_have_text("−12,34 €")
    mittel = vorschlag_zeile(seite, "Beleg liegt bei DATEV")
    await expect(mittel).to_have_count(1)
    await expect(mittel.get_by_text("Sicherheit 72 von 100", exact=True)).to_be_visible()
    await expect(mittel.get_by_text(BEGRUENDUNG_MITTEL_177, exact=True)).to_be_visible()
    await expect(mittel.get_by_text("Sicher", exact=True)).to_have_count(0)
    # der schwache Fund: nur der Hinweis, ohne „Zuordnen“
    await zahlung_zeilen(seite).nth(2).click()
    await expect(seite.locator("#zahlung h2")).to_have_text("−25,00 €")
    await expect(kasten.get_by_text(f"Mögliche Rechnung, aber zu unsicher zum Zuordnen: {BEGRUENDUNG_SCHWACH_177}",
                                    exact=True)).to_be_visible()
    await expect(kasten.get_by_text("Nächster Schritt: Beleg liegt bei DATEV", exact=True)).to_be_visible()
    await expect(zeilen).to_have_count(0)
    await expect(zuordnen_knoepfe(seite)).to_have_count(0)
    # WHEN beim sicheren Fund „Zuordnen“ geklickt wird
    await zahlung_zeilen(seite).nth(0).click()
    merkliste_vorher = seite.m.zustand_roh()
    await vorschlag_zeile(seite, "Beleg liegt bei DATEV").get_by_role("button", name="Zuordnen", exact=True).click()
    # THEN verschwindet die Zahlung, die Leiste meldet es, nichts kommt ins Archiv oder in zuordnung
    await expect(zahlung_zeilen(seite)).to_have_count(2)
    await expect(seite.get_by_text("Zahlung bei DATEV gedeckt", exact=True)).to_be_visible()
    db = sqlite3.connect(seite.m.bewegungen)
    try:
        assert db.execute("SELECT finom_id, sha256, regel FROM datev_deckung").fetchall() == [("Z-S", funde["sicher"], "manuell")]
    finally:
        db.close()
    assert zuordnung_zeilen(seite) == [] and seite.m.index() == [] and seite.m.zustand_roh() == merkliste_vorher


NEUE_WORTLAUTE_198 = ("Beleg liegt bei DATEV", "Zahlung bei DATEV gedeckt",
                      "Der Beleg bleibt bei DATEV, ins Archiv kommt nichts.",
                      "Den Beleg gibt es im DATEV-Bestand nicht mehr.")


def test_198_ac8_neue_texte_im_katalog_und_kein_werkzeugwort():
    from belege import texte_de

    werte = set(texte_de.TEXTE.values())
    assert [w for w in NEUE_WORTLAUTE_198 if w not in werte] == []
    assert [(k, v) for k, v in texte_de.TEXTE.items() if WERKZEUGWORT.search(ohne_claude_208(k, v))] == []


# ==== #203: Zahlungen an Finanzbehörden als Zeile der Regelgruppe (docs/specs/fast/finanzamt-regel.md) ==============

NEUE_WORTLAUTE_203 = ["Zahlungen an Finanzbehörden", "Automatisch erkannt · {n} Zahlungen", "Automatisch erkannt · 1 Zahlung",
                      "Automatisch erkannt", "Ausschalten", "Ausgeschaltet · {n} Zahlungen stehen unter den Aufgaben",
                      "Ausgeschaltet · 1 Zahlung steht unter den Aufgaben", "Ausgeschaltet", "Einschalten"]


def zahlungen_203():
    """Eine Zahlung ans Finanzamt, eine an einen Lieferanten (erfunden)."""
    from conftest import zahlung

    return [zahlung("Z-FA", tag_vor(30), -50000, "Finanzamt Musterstadt", "Umsatzsteuer Voranmeldung"),
            zahlung("Z-LIEF", tag_vor(40), -11900, "Beispiel Software GmbH", "Rechnung 77")]


def automatik_zeile(seite):
    return seite.locator("#regelZeilen .zeile").filter(has_text="Zahlungen an Finanzbehörden")


async def _stand_203(seite, aus: bool):
    zeile = automatik_zeile(seite)
    await expect(zeile).to_have_count(1)
    await expect(zeile.locator(".name")).to_have_text("Zahlungen an Finanzbehörden")
    if aus:
        await expect(zeile.locator(".sub")).to_have_text("Ausgeschaltet · 1 Zahlung steht unter den Aufgaben")
        await expect(zeile.get_by_role("button", name="Einschalten", exact=True)).to_be_visible()
        await expect(zahlung_zeilen(seite)).to_have_count(2)
        await expect(zahlung_zeilen(seite).filter(has_text="Finanzamt Musterstadt")).to_have_count(1)
        await expect(seite.locator(ZAHL)).to_have_text("2")
    else:
        await expect(zeile.locator(".sub")).to_have_text("Automatisch erkannt · 1 Zahlung")
        await expect(zeile.get_by_role("button", name="Ausschalten", exact=True)).to_be_visible()
        await expect(zahlung_zeilen(seite)).to_have_count(1)
        await expect(zahlung_zeilen(seite).first).to_contain_text("Beispiel Software GmbH")
        await expect(seite.locator(ZAHL)).to_have_text("1")
    await expect(seite.locator("#regelKopf")).to_be_visible()
    await expect(seite.locator("#regelKopf")).to_contain_text("Regeln: Kein Beleg nötig")
    await expect(seite.locator("#regelKopf span")).to_have_text("1 Regel")  # die Gruppenzahl zählt die Zeile mit


async def test_203_ac11_nur_die_lieferantenzahlung_offen_und_regelzeile_automatisch_erkannt(anhaenge_seite):
    seite = await anhaenge_seite([], zahlungen=zahlungen_203())
    await _stand_203(seite, aus=False)
    await expect(seite.locator("#zahlungKopf b")).to_have_text("Zahlungen ohne Beleg")
    knopf = automatik_zeile(seite).get_by_role("button", name="Ausschalten", exact=True)
    assert (await knopf.bounding_box())["height"] >= 44


async def test_203_ac12_ausschalten_und_einschalten_mit_neuladen(anhaenge_seite):
    seite = await anhaenge_seite([], zahlungen=zahlungen_203())
    await _stand_203(seite, aus=False)
    await automatik_zeile(seite).get_by_role("button", name="Ausschalten", exact=True).click()
    await _stand_203(seite, aus=True)
    await seite.reload()
    await _stand_203(seite, aus=True)
    await automatik_zeile(seite).get_by_role("button", name="Einschalten", exact=True).click()
    await _stand_203(seite, aus=False)
    await seite.reload()
    await _stand_203(seite, aus=False)
    assert [a for a in seite.anfragen if not a.startswith(seite.adresse + "/")] == []


def test_203_wortlaute_im_katalog():
    from belege import texte_de

    werte = set(texte_de.TEXTE.values())
    assert [w for w in NEUE_WORTLAUTE_203 if w not in werte] == []


# ==== #202: Aufgabenseite am Desktop (Entwurf A): Reiter „Anhänge / Zahlungen“, Liste und Detail rollen je für sich ====

EINLEITUNG_202 = ("Hier steht alles, was deine Entscheidung braucht: Anhänge, die das Programm nicht sicher als Beleg "
                  "erkannt hat, und Zahlungen ohne Beleg.")
LISTHINWEIS_202 = "Mit ↑ ↓ durch die Liste, ? zeigt alle Kürzel, Tab wechselt zwischen Anhängen und Zahlungen."
GEWAEHLT = re.compile(r"\bgewaehlt\b")


def aufgaben_reiter(seite, name):
    return seite.locator("#anhaenge").get_by_role("tab", name=re.compile("^" + name))


def viele_zahlungen(n):
    from conftest import zahlung

    return [zahlung(f"Z-{i:02d}", tag_vor(20 + i), -(1000 + i), f"Beispiel Laden {i:02d}", f"Einkauf {i:02d}")
            for i in range(n)]


async def leiste_oben(seite):
    """Oberkante der Glas-Leiste: bis dorthin muss alles Wichtige sichtbar sein."""
    return (await seite.locator("#nav").bounding_box())["y"]


async def ganz_sichtbar(seite, ort):
    box, unten = await ort.bounding_box(), await leiste_oben(seite)
    return box is not None and box["y"] >= 0 and box["y"] + box["height"] <= unten


async def alles_ergaenzen(seite):
    """Ergänzt die echte Antwort um erfundene Weggelassene, eine Buchung, eine gebuchte Buchung und eine Regel."""
    buchung = {"lieferant": {"name": "Beispiel Buchung GmbH", "nummer": 70001}, "konto": {"name": "Erfundenes Konto"},
               "stufe": "unsicher", "stufe_grund": "Erfundener Grund", "datum": "2026-12-10", "betrag": 1190,
               "dateiname": "buchung-beispiel.pdf"}

    async def antwort(route):
        echt = await route.fetch()
        daten = await echt.json()
        daten.update(weggelassen=[{"sha256": "f" * 64, "dateiname": "gruss-beispiel.jpg", "betreff": "Erfundene Grüße",
                                   "von": "Beispiel Absender <gruss@beispiel.example>"}],
                     buchungen=[buchung], gebucht=[dict(buchung, lieferant={"name": "Beispiel Gebucht GmbH"})],
                     regeln=[{"schluessel": "beispiel-regel", "name": "Beispiel Regel AG", "grund": "Bankgebühr",
                              "zeitpunkt": "2026-12-01T10:00:00+00:00"}])
        await route.fulfill(response=echt, json=daten)

    await seite.route("**/api/aufgaben", antwort)


async def test_202_ac1_reiter_zahlungen_zeigt_die_erste_zahlung_ohne_rollen(anhaenge_seite):
    seite = await anhaenge_seite(viele_anhaenge(16), zahlungen=viele_zahlungen(6))
    await expect(anhang_zeilen(seite)).to_have_count(16)
    await aufgaben_reiter(seite, "Zahlungen").click()
    erste = zahlung_zeilen(seite).first
    await expect(erste).to_be_visible()
    assert await seite.evaluate("scrollY") == 0
    assert await seite.evaluate("document.querySelector('#anhangListe').scrollTop") == 0
    assert await ganz_sichtbar(seite, erste)


async def test_202_ac2_letzte_zeile_und_detail_zugleich_sichtbar(anhaenge_seite):
    seite = await anhaenge_seite(viele_anhaenge(24))
    zeilen = anhang_zeilen(seite)
    await expect(zeilen).to_have_count(24)
    await zeilen.nth(23).click()
    await expect(seite.locator("#anhang h2")).to_have_text("Beispiel Firma 23")
    for ort in (zeilen.nth(23), seite.locator("#anhang h2"), knopf(seite, "Archivieren")):
        assert await ganz_sichtbar(seite, ort), ort
    assert await seite.evaluate("scrollY") == 0  # die Seite selbst rollt nicht, nur die Liste


async def test_202_ac3_tab_wechselt_den_reiter_pfeile_bleiben_im_reiter(anhaenge_seite):
    seite = await anhaenge_seite(zahlungen=zahlungen_beispiel())
    anhaenge, zahlungen = aufgaben_reiter(seite, "Anhänge"), aufgaben_reiter(seite, "Zahlungen")
    await expect(anhang_zeilen(seite)).to_have_count(3)
    await expect(anhaenge).to_have_attribute("aria-selected", "true")
    await seite.keyboard.press("Tab")
    await expect(zahlungen).to_have_attribute("aria-selected", "true")
    await expect(anhaenge).to_have_attribute("aria-selected", "false")
    await expect(anhang_zeilen(seite).first).to_be_hidden()
    titel = seite.locator("#zahlung h2")
    await expect(titel).to_have_text("−4,90 €")
    for taste, text, i in [("ArrowDown", "+2.500,00 €", 1), ("ArrowDown", "+2.500,00 €", 1),
                           ("ArrowUp", "−4,90 €", 0), ("ArrowUp", "−4,90 €", 0)]:
        await seite.keyboard.press(taste)
        await expect(titel).to_have_text(text)
        await expect(zahlung_zeilen(seite).nth(i)).to_have_class(GEWAEHLT)
    await expect(seite.locator("#anhang")).to_be_hidden()
    await seite.keyboard.press("Shift+Tab")
    await expect(anhaenge).to_have_attribute("aria-selected", "true")
    await expect(seite.locator("#anhang h2")).to_have_text("Beispiel Werkstatt GmbH")
    await seite.keyboard.press("ArrowDown")
    await expect(seite.locator("#anhang h2")).to_have_text("Beispiel Bahn")
    # ← → auf der fokussierten Reiterleiste (ARIA-Muster)
    await anhaenge.focus()
    await seite.keyboard.press("ArrowRight")
    await expect(zahlungen).to_have_attribute("aria-selected", "true")
    await expect(zahlungen).to_be_focused()
    await seite.keyboard.press("ArrowLeft")
    await expect(anhaenge).to_have_attribute("aria-selected", "true")
    await expect(anhaenge).to_be_focused()
    await expect(seite.locator("#anhang h2")).to_have_text("Beispiel Bahn")


async def test_202_ac4_tab_im_textfeld_wechselt_den_reiter_nicht(anhaenge_seite):
    seite = await anhaenge_seite(zahlungen=zahlungen_beispiel())
    zahlungen = aufgaben_reiter(seite, "Zahlungen")
    await zahlungen.click()
    await seite.locator("#zahlung").get_by_role("radio", name="Anderer Grund", exact=True).check()
    feld = seite.locator("#zahlung").get_by_placeholder("Grund in ein paar Worten")
    await feld.fill("Erfundener Grund")
    await feld.focus()
    await seite.keyboard.press("Tab")
    await expect(feld).not_to_be_focused()
    await expect(zahlungen).to_have_attribute("aria-selected", "true")
    await expect(seite.locator("#zahlung h2")).to_have_text("−4,90 €")
    await expect(feld).to_have_value("Erfundener Grund")


async def test_202_ac5_reiterleiste_mit_rollen_und_zaehlern(anhaenge_seite):
    seite = await anhaenge_seite(zahlungen=zahlungen_beispiel())
    leiste = seite.locator("#anhaenge [role=tablist]")
    await expect(leiste).to_be_visible()
    reiter = leiste.get_by_role("tab")
    await expect(reiter).to_have_count(2)
    await expect(reiter).to_have_text([re.compile(r"^Anhänge\s*3$"), re.compile(r"^Zahlungen\s*2$")])
    await expect(reiter.nth(0)).to_have_attribute("aria-selected", "true")
    await expect(reiter.nth(1)).to_have_attribute("aria-selected", "false")
    for i in range(2):
        ziel = await reiter.nth(i).get_attribute("aria-controls")
        await expect(seite.locator("#" + ziel)).to_have_attribute("role", "tabpanel")
    assert await leiste.evaluate("e => getComputedStyle(e).position") == "sticky"
    liste = await seite.locator("#anhangListe").bounding_box()
    assert (await leiste.bounding_box())["y"] <= (await anhang_zeilen(seite).first.bounding_box())["y"]
    assert (await leiste.bounding_box())["y"] >= liste["y"] - 1


async def test_202_ac6_weggelassene_unter_anhaengen_der_rest_unter_zahlungen(anhaenge_seite):
    seite = await anhaenge_seite(zahlungen=zahlungen_beispiel(), vorher=alles_ergaenzen)
    nur_zahlungen = [seite.locator(s) for s in ("#zahlungGruppe", "#buchungGruppe", "#gebuchtGruppe", "#regelGruppe")]
    weggelassen = seite.locator("#weggelassenGruppe")
    await expect(aufgaben_reiter(seite, "Anhänge")).to_have_attribute("aria-selected", "true")
    await expect(anhang_zeilen(seite).first).to_be_visible()
    await expect(weggelassen).to_be_visible()
    for gruppe in nur_zahlungen:
        await expect(gruppe).to_be_hidden()
    await aufgaben_reiter(seite, "Zahlungen").click()
    await expect(weggelassen).to_be_hidden()
    await expect(anhang_zeilen(seite).first).to_be_hidden()
    for gruppe in nur_zahlungen:
        await expect(gruppe).to_be_visible()


async def test_202_ac7_einleitung_hinweis_und_einheitliche_abschnittskoepfe(anhaenge_seite):
    seite = await anhaenge_seite(zahlungen=zahlungen_beispiel(), vorher=alles_ergaenzen)
    einleitung = seite.locator("#anhaenge").get_by_text(EINLEITUNG_202, exact=True)
    await expect(einleitung).to_be_visible()
    e, liste, detail = [await o.bounding_box() for o in (einleitung, seite.locator("#anhangListe"),
                                                         seite.locator("#anhang"))]
    assert e["y"] + e["height"] <= min(liste["y"], detail["y"]) + 1  # über Liste und Detail
    # ganze Breite, eingerückt wie die Köpfe (4 px)
    assert e["x"] <= liste["x"] + 5 and e["x"] + e["width"] >= detail["x"] + detail["width"] - 5
    await expect(seite.locator("#anhangListe").get_by_text(LISTHINWEIS_202, exact=True)).to_be_visible()
    koepfe = await seite.evaluate("""[...document.querySelectorAll('#anhaenge .zkopf, #anhaenge .monat')].map(k => {
        const b = k.querySelector('b'); return [k.id, getComputedStyle(k).textTransform, getComputedStyle(b).textTransform,
        getComputedStyle(b).fontSize]; })""")
    assert len(koepfe) >= 6
    assert all(k[1] == "none" and k[2] == "none" for k in koepfe), koepfe
    assert len({k[3] for k in koepfe}) == 1, koepfe


async def test_202_ac8_keine_doppelten_angaben_im_detail(anhaenge_seite):
    seite = await anhaenge_seite()
    await expect(seite.locator("#anhang .dsub")).to_have_text("Ihr Auftrag 2026-118")
    assert await anhang_angaben(seite) == [
        ["Warum offen", "Das ist ein Scan, aus dem sich kein Text lesen lässt. Bitte sieh ihn dir kurz an."], ["Eingegangen", "18.12.2026"],
        ["Von", "Beispiel Werkstatt GmbH <auftrag@werkstatt.beispiel>"], ["Datei", "scan-auftrag-118.pdf"]]
    seite = await anhaenge_seite([], zahlungen=zahlungen_beispiel())
    detail = seite.locator("#zahlung")
    await expect(detail.locator("h2")).to_have_text("−4,90 €")
    await expect(detail.locator(".dsub")).to_have_text(f"Beispielbank AG · {lang(tag_vor(30))}")
    assert await zahlung_angaben(seite) == [["Verwendungszweck", "Kontoführung November"]]


async def test_202_ac9_schmal_reiter_ueber_der_liste_und_zurueck(anhaenge_seite):
    seite = await anhaenge_seite(zahlungen=zahlungen_beispiel(), groesse=HANDY)
    leiste, detail = seite.locator("#anhaenge [role=tablist]"), seite.locator("#anhang")
    await expect(leiste).to_be_visible()
    l, z = [await o.bounding_box() for o in (leiste, anhang_zeilen(seite).first)]
    assert l["y"] + l["height"] <= z["y"] + 1
    await expect(detail).to_be_hidden()
    await anhang_zeile(seite, "Beispiel Bahn").click()
    await expect(detail.locator("h2")).to_have_text("Beispiel Bahn")
    await expect(detail.locator("h2")).to_be_visible()
    await expect(anhang_zeilen(seite).first).to_be_hidden()
    await expect(leiste).to_be_hidden()
    await detail.get_by_role("button", name="Zurück zur Liste").click()
    await expect(leiste).to_be_visible()
    await expect(anhang_zeilen(seite).first).to_be_visible()
    await expect(detail).to_be_hidden()
    await aufgaben_reiter(seite, "Zahlungen").click()
    await zahlung_zeilen(seite).nth(1).click()
    await expect(seite.locator("#zahlung h2")).to_have_text("+2.500,00 €")
    await expect(seite.locator("#zahlung h2")).to_be_visible()
    await seite.locator("#zahlung").get_by_role("button", name="Zurück zur Liste").click()
    await expect(zahlung_zeilen(seite).nth(1)).to_be_visible()
    await expect(aufgaben_reiter(seite, "Zahlungen")).to_have_attribute("aria-selected", "true")
    assert await seite.evaluate(KEIN_SEITLICHES_ROLLEN)


async def test_202_ac10_ohne_offene_anhaenge_ist_zahlungen_gewaehlt(anhaenge_seite):
    seite = await anhaenge_seite([], zahlungen=zahlungen_beispiel())
    await expect(aufgaben_reiter(seite, "Zahlungen")).to_have_attribute("aria-selected", "true")
    await expect(aufgaben_reiter(seite, "Anhänge")).to_have_attribute("aria-selected", "false")
    await expect(zahlung_zeilen(seite).first).to_be_visible()
    await expect(seite.locator("#zahlung h2")).to_have_text("−4,90 €")


# ==== #208 Hinweis an Claude in der Aufgabenseite (docs/specs/fast/hinweis-zahlung-oberflaeche.md, Entwurf A) ========
# Annahme der Markup-Kennungen: Kasten `#hinweisKasten` (statisch direkt nach `#zahlungAngaben`), Kopf `h3` mit Marke
# `.hinweis-marke` (Klasse je Stand), Verlauf `ol.hinweis-verlauf` mit `li` je Eintrag (`.claude`, `.rueckfrage`,
# `.karte`, `.leise`, Schlusszeile `.wartet`/`.ungedeutet`), Feld `#zhinweisText` (textarea), Knopf `#zhinweisSenden`, Satz
# `.hinweis-erklaerung`, Meldung `#zhinweisMeldung`; Marke der Listenzeile `.hinweis-marke` in der Zahlungszeile.
# `#hinweisText` ist schon das Feld der Prüfansicht (#15), darum das Präfix `zhinweis` wie bei den Texten.
# Einträge in `zahlung_hinweis` legt der Test direkt an (Claude läuft nie: ohne `[hinweis] claude`).

ZEIT_208 = "2026-12-20T08:00:00+00:00"  # deutsche Ortszeit 20.12. 09:00 (der Browser läuft in UTC)
UHR_208 = r"\d\d\.\d\d\. \d\d:\d\d"
ERKLAERUNG_208 = ("Claude deutet deinen Hinweis im Hintergrund. Ausgeführt wird nichts, bevor du „Übernehmen“ klickst. "
                  "Nur wenn du zu einer Zahlung einen Eigenbeleg verlangst, wird er sofort erstellt und abgelegt.")  # #361
REGEL_208 = "Steuervorauszahlung, braucht keinen Beleg"
REGEL_BEGR_208 = "Im Hinweis steht „Steuervorauszahlung“. Vorschlag: Kein Beleg nötig – Zahlung ans Finanzamt."
OFFEN_208 = "Gehört zur Rechnung vom 3.12. im Postfach"
WARTET_208 = "Claude liest den Hinweis. Du kannst weiterarbeiten, der Vorschlag erscheint hier."
UNGEDEUTET_208 = "Claude konnte den Hinweis nicht deuten. Schreib ihn anders oder entscheide unten selbst."
FRAGE_208 = "Welche Rechnung meinst du, die vom 3.12. oder die vom 5.12.?"
CLAUDE_BEGR_208 = "Betrag und Datum passen zum offenen Anhang vom Vortag."


def hinweis_kasten(seite):
    return seite.locator("#hinweisKasten")


def hinweis_verlauf(seite):
    return hinweis_kasten(seite).locator("ol.hinweis-verlauf > li")


def hinweis_feld(seite):
    return seite.locator("#hinweisKasten #zhinweisText")


def hinweis_knopf(seite):
    return seite.locator("#hinweisKasten #zhinweisSenden")


async def feld_fuellen_208(seite, text):
    await expect(hinweis_feld(seite)).to_be_visible()
    await hinweis_feld(seite).fill(text)


def kasten_knopf_208(seite, name):
    return hinweis_kasten(seite).get_by_role("button", name=name, exact=True)


def hinweis_ablegen_208(pfad, fid, text, zeit=ZEIT_208, regel=True):
    """Ein Hinweis wie über den Dienst (mit dem Vorschlag der Regel, falls sie trifft); gibt seine Nummer zurück."""
    from belege import zahlungshinweis

    zahlungshinweis.speichere(pfad, fid, text, zahlungshinweis.deute(text, None) if regel else None, zeit)
    return next(e["nr"] for e in reversed(zahlungshinweis.lies(pfad)[fid]) if e["art"] in ("hinweis", "antwort"))


def ergebnis_ablegen_208(pfad, fid, art, text, aktion=None, zeit=ZEIT_208):
    """Ein Ergebnis von Claude (`vorschlag`, `rueckfrage`, `fehler`) zum jüngsten Eintrag ohne Fehler."""
    from belege import zahlungshinweis

    nr = next(e["nr"] for e in reversed(zahlungshinweis.lies(pfad)[fid]) if e["art"] != "fehler")
    assert zahlungshinweis.speichere_ergebnis(pfad, fid, nr, {"art": art, "text": text, "aktion": aktion}, zeit)


def zuordnen_aktion_208(seite, name="scan-auftrag-118.pdf"):
    return {"aktion": "zuordnen", "sha256": seite.m.sha(name), "quelle": "anhang", "dateiname": name, "von": "claude",
            "modell": "sonnet"}


def hinweise_db_208(seite, fid="Z-AUS"):
    from belege import zahlungshinweis

    return zahlungshinweis.lies(seite.m.bewegungen).get(fid, [])


async def test_208_ac1_kasten_unter_den_angaben_ohne_marke_mit_feld_und_gesperrtem_knopf(anhaenge_seite):
    # GIVEN eine offene Zahlung ohne Hinweis, Schreibrecht
    seite = await anhaenge_seite([], zahlungen=zahlungen_beispiel())
    await expect(seite.locator("#zahlung h2")).to_have_text("−4,90 €")
    kasten = hinweis_kasten(seite)
    # THEN steht der Kasten direkt nach den Angaben, vor den übrigen Kästen
    await expect(kasten).to_be_visible()
    await expect(seite.locator("#zahlungAngaben + #hinweisKasten")).to_have_count(1)
    await expect(kasten.locator("h3")).to_have_text("Hinweis an Claude")
    await expect(kasten.locator(".hinweis-marke")).to_be_hidden()
    await expect(hinweis_verlauf(seite)).to_have_count(0)
    await expect(zahlung_zeilen(seite).nth(0).locator(".hinweis-marke")).to_have_count(0)
    oben, unten = await kasten.bounding_box(), await nachreichen_kasten(seite).bounding_box()
    assert oben["y"] + oben["height"] <= unten["y"]
    # Feld „Hinweis an Claude …“, höchstens 500 Zeichen; Knopf „Senden“ gesperrt, solange es leer ist
    feld, knopf_ = hinweis_feld(seite), hinweis_knopf(seite)
    await expect(feld).to_have_js_property("tagName", "TEXTAREA")
    await expect(feld).to_have_attribute("placeholder", "Hinweis an Claude …")
    await expect(knopf_).to_have_text("Senden")
    await expect(knopf_).to_be_disabled()
    await expect(kasten.locator(".hinweis-erklaerung")).to_have_text(ERKLAERUNG_208)
    await feld.fill("x" * 600)
    assert len(await feld.input_value()) == 500
    await expect(knopf_).to_be_enabled()
    await feld.fill("")
    await expect(knopf_).to_be_disabled()
    # die andere Zahlung zeigt denselben leeren Kasten
    await zahlung_zeilen(seite).nth(1).click()
    await expect(seite.locator("#zahlung h2")).to_have_text("+2.500,00 €")
    await expect(kasten.locator("h3")).to_have_text("Hinweis an Claude")
    await expect(hinweis_verlauf(seite)).to_have_count(0)


async def test_208_ac2_senden_zeigt_hinweis_und_vorschlagskarte_marke_und_leeres_feld(anhaenge_seite):
    # GIVEN eine offene Zahlung ohne Hinweis
    seite = await anhaenge_seite([], zahlungen=zahlungen_beispiel())
    await expect(seite.locator("#zahlung h2")).to_have_text("−4,90 €")
    await feld_fuellen_208(seite, REGEL_208)
    abrufe = aufgaben_abrufe(seite)
    # WHEN „Senden“
    async with seite.expect_response("**/api/zahlungen/Z-AUS/hinweis"):
        await hinweis_knopf(seite).click()
    # THEN „Du · {zeit}“ mit dem Text, darunter die Karte „Vorschlag · {zeit}“ mit Begründung und Knöpfen
    verlauf = hinweis_verlauf(seite)
    await expect(verlauf).to_have_count(2)
    du, karte = verlauf.nth(0), verlauf.nth(1)
    await expect(du.get_by_text(re.compile(rf"^Du · {UHR_208}$"))).to_have_count(1)
    await expect(du.get_by_text(REGEL_208, exact=True)).to_be_visible()
    await expect(karte).to_have_class(re.compile(r"\bkarte\b"))
    await expect(karte.get_by_text(re.compile(rf"^Vorschlag · {UHR_208}$"))).to_have_count(1)
    await expect(karte.get_by_text(REGEL_BEGR_208, exact=True)).to_be_visible()
    await expect(karte.get_by_role("button", name="Übernehmen", exact=True)).to_be_visible()
    await expect(karte.get_by_role("button", name="Verwerfen", exact=True)).to_be_visible()
    # Kopf und Listenzeile tragen die Marke „Vorschlag“; das Feld ist leer mit „Anderer Hinweis …“
    await expect(hinweis_kasten(seite).locator(".hinweis-marke")).to_have_text("Vorschlag")
    await expect(hinweis_kasten(seite).locator(".hinweis-marke")).to_have_class(re.compile(r"\bvorschlag\b"))
    marke = zahlung_zeilen(seite).nth(0).locator(".hinweis-marke")
    await expect(marke).to_have_text("Vorschlag")
    await expect(marke).to_have_class(re.compile(r"\bvorschlag\b"))
    await expect(zahlung_zeilen(seite).nth(1).locator(".hinweis-marke")).to_have_count(0)
    await expect(hinweis_feld(seite)).to_have_value("")
    await expect(hinweis_feld(seite)).to_have_attribute("placeholder", "Anderer Hinweis …")
    await expect(hinweis_knopf(seite)).to_have_text("Senden")
    await expect(hinweis_knopf(seite)).to_be_disabled()
    # nichts ausgeführt, die Seite ist nicht neu geladen
    assert ohne_beleg_zeilen(seite) == []
    await expect(zahlung_zeilen(seite)).to_have_count(2)
    assert aufgaben_abrufe(seite) == abrufe
    assert [e["art"] for e in hinweise_db_208(seite)] == ["hinweis", "vorschlag"]


def vorschlag_kein_beleg_208():
    async def vorher(seite):
        hinweis_ablegen_208(seite.m.bewegungen, "Z-AUS", REGEL_208)
    return vorher


async def test_208_ac3_uebernehmen_kein_beleg_wie_der_knopf(anhaenge_seite):
    # GIVEN ein offener Vorschlag „kein-beleg“ (aus der Aufgabenliste, mit Ortszeit)
    seite = await anhaenge_seite([], zahlungen=zahlungen_beispiel(), vorher=vorschlag_kein_beleg_208())
    karte = hinweis_verlauf(seite).nth(1)
    await expect(hinweis_verlauf(seite).nth(0).get_by_text("Du · 20.12. 09:00", exact=True)).to_be_visible()
    await expect(karte.get_by_text("Vorschlag · 20.12. 09:00", exact=True)).to_be_visible()
    await expect(zahlung_zeilen(seite).nth(0).locator(".hinweis-marke")).to_have_text("Vorschlag")
    # WHEN „Übernehmen“
    await kasten_knopf_208(seite, "Übernehmen").click()
    # THEN wie nach „Kein Beleg nötig“: die Zeile fällt weg, die nächste ist gewählt, die Leiste meldet es
    await expect(zahlung_zeilen(seite)).to_have_count(1)
    await expect(seite.locator("#zahlung h2")).to_have_text("+2.500,00 €")
    await expect(seite.get_by_text("Kein Beleg nötig: Beispielbank AG", exact=True)).to_be_visible()
    assert ohne_beleg_zeilen(seite) == [("Z-AUS", "Zahlung ans Finanzamt")]
    await expect(hinweis_verlauf(seite)).to_have_count(0)  # die nächste Zahlung hat keinen Hinweis


# ---- #361 Eigenbeleg aus dem Hinweis ----

async def eigenbeleg_erledigt_361(seite):
    """Wie nach „Beleg ablegen“: Zeile weg, nächste gewählt, Leiste ohne „Rückgängig“, Zahlung im Archiv belegt."""
    await expect(zahlung_zeilen(seite)).to_have_count(1)
    await expect(seite.locator("#zahlung h2")).to_have_text("+2.500,00 €")
    await expect(seite.get_by_text("Eigenbeleg erstellt und abgelegt: Beispielbank AG", exact=True)).to_be_visible()
    await expect(seite.get_by_role("button", name="Rückgängig", exact=True)).to_be_hidden()
    await expect(seite.locator(ZAHL)).to_have_text("1")
    await expect(hinweis_feld(seite)).to_have_value("")
    await expect(hinweis_verlauf(seite)).to_have_count(0)
    assert zuordnung_zeilen(seite) == [("Z-AUS", "eigenbeleg")] and ohne_beleg_zeilen(seite) == []
    assert [e.quelle for e in seite.m.index()] == ["eigenbeleg"]


async def test_361_geforderter_eigenbeleg_zahlung_verschwindet_und_die_leiste_meldet_es(anhaenge_seite):
    seite = await anhaenge_seite([], zahlungen=zahlungen_beispiel())
    await feld_fuellen_208(seite, "Bitte Eigenbeleg erstellen: Parken in Musterstadt")
    await hinweis_knopf(seite).click()
    await eigenbeleg_erledigt_361(seite)
    # unter „Belege“ steht die Herkunft in Alltagssprache
    await seite.goto(seite.adresse + "/#belege")
    await expect(seite.get_by_text("Eigenbeleg aus BuHa").first).to_be_visible()


async def test_361_vorschlag_eigenbeleg_erst_uebernehmen_legt_ab(anhaenge_seite):
    seite = await anhaenge_seite([], zahlungen=zahlungen_beispiel())
    await feld_fuellen_208(seite, "Parken in Musterstadt. Es gibt keine Rechnung.")
    await hinweis_knopf(seite).click()
    karte = hinweis_verlauf(seite).nth(1)
    await expect(karte.get_by_text("Gegenstand: Parken in Musterstadt.")).to_be_visible()
    await expect(zahlung_zeilen(seite)).to_have_count(2)
    assert zuordnung_zeilen(seite) == [] and seite.m.index() == []
    await kasten_knopf_208(seite, "Übernehmen").click()
    await eigenbeleg_erledigt_361(seite)


async def test_361_waehrend_des_sendens_andere_ansicht_die_zahl_stimmt(anhaenge_seite):
    """Wechselt die Ansicht, bevor die Antwort da ist, zählt die belegte Zahlung trotzdem nicht mehr mit (#218)."""
    seite = await anhaenge_seite([], zahlungen=zahlungen_beispiel())
    await expect(seite.locator(ZAHL)).to_have_text("2")
    weiter = asyncio.Event()

    async def halten(route):
        antwort = await route.fetch()
        await weiter.wait()
        await route.fulfill(response=antwort)

    await seite.route("**/api/zahlungen/Z-AUS/hinweis", halten)
    await feld_fuellen_208(seite, "Bitte Eigenbeleg erstellen: Parken in Musterstadt")
    await hinweis_knopf(seite).click()
    await seite.locator("#navBelege").click()
    await expect(seite.locator("#anhaenge")).to_be_hidden()
    weiter.set()
    await expect(seite.locator(ZAHL)).to_have_text("1")


async def test_361_waehrend_des_sendens_andere_zahlung_auswahl_und_text_bleiben(anhaenge_seite):
    """Wer während des Sendens schon an der nächsten Zahlung schreibt, wird nicht weggeschoben und verliert keinen Text."""
    from conftest import zahlung

    seite = await anhaenge_seite([], zahlungen=[zahlung(f"Z{i}", tag_vor(30 + i), -1000 - i, f"Firma {i}", "Karte") for i in (1, 2, 3)])
    weiter = asyncio.Event()

    async def halten(route):
        antwort = await route.fetch()
        await weiter.wait()
        await route.fulfill(response=antwort)

    await seite.route("**/api/zahlungen/Z1/hinweis", halten)
    await feld_fuellen_208(seite, "Bitte Eigenbeleg erstellen: Parken in Musterstadt")
    await hinweis_knopf(seite).click()
    await zahlung_waehlen(seite, 2)
    await hinweis_feld(seite).fill("Text zu Firma 3")
    weiter.set()
    await expect(zahlung_zeilen(seite)).to_have_count(2)
    await expect(seite.locator("#zahlung h2")).to_have_text("−10,03 €")
    await expect(hinweis_feld(seite)).to_have_value("Text zu Firma 3")


async def test_208_ac3_verwerfen_zahlung_bleibt_verlauf_endet_mit_verworfen(anhaenge_seite):
    seite = await anhaenge_seite([], zahlungen=zahlungen_beispiel(), vorher=vorschlag_kein_beleg_208())
    await expect(kasten_knopf_208(seite, "Verwerfen")).to_be_visible()
    # WHEN „Verwerfen“
    await kasten_knopf_208(seite, "Verwerfen").click()
    # THEN bleibt die Zahlung; der Verlauf endet leise mit „Verworfen · {zeit}“, keine Marke, keine Knöpfe
    verlauf = hinweis_verlauf(seite)
    await expect(verlauf).to_have_count(3)
    await expect(verlauf.nth(2)).to_have_class(re.compile(r"\bleise\b"))
    await expect(verlauf.nth(2)).to_have_text(re.compile(rf"^\s*Verworfen · {UHR_208}\s*$"))
    await expect(verlauf.nth(1)).not_to_have_class(re.compile(r"\bkarte\b"))  # der Vorschlag ist nicht mehr offen
    await expect(kasten_knopf_208(seite, "Übernehmen")).to_have_count(0)
    await expect(kasten_knopf_208(seite, "Verwerfen")).to_have_count(0)
    await expect(hinweis_kasten(seite).locator(".hinweis-marke")).to_be_hidden()
    await expect(zahlung_zeilen(seite).nth(0).locator(".hinweis-marke")).to_have_count(0)
    await expect(hinweis_feld(seite)).to_have_attribute("placeholder", "Hinweis an Claude …")
    await expect(zahlung_zeilen(seite)).to_have_count(2)
    await expect(seite.locator("#zahlung h2")).to_have_text("−4,90 €")
    assert ohne_beleg_zeilen(seite) == []
    assert hinweise_db_208(seite)[-1]["text"] == "verworfen"


async def test_208_ac4_wartet_und_der_vorschlag_von_claude_erscheint_beim_naechsten_nachsehen(anhaenge_seite):
    async def vorher(seite):
        await vorbereiten_167()(seite)
        await seite.clock.install()  # die Zeit läuft weiter, das Nachsehen lässt sich vorstellen

    # GIVEN eine offene Zahlung mit einem passenden offenen Anhang
    seite = await anhaenge_seite(_standard_167("scan-auftrag-118.pdf"), zahlungen=zahlungen_167(), vorher=vorher)
    await zahlung_waehlen(seite, 0)
    await expect(seite.locator("#zahlung h2")).to_have_text("−4,90 €")
    # WHEN ein Hinweis ohne Regeltreffer gesendet wird
    await feld_fuellen_208(seite, OFFEN_208)
    await hinweis_knopf(seite).click()
    # THEN die gestrichelte Zeile, Marke „Claude liest …“ in Kopf und Liste, Feld „Weiterer Hinweis …“
    schluss = hinweis_kasten(seite).locator("ol.hinweis-verlauf > li.wartet")
    await expect(schluss).to_have_text(WARTET_208)
    assert "dashed" in await schluss.evaluate("e => { const s = getComputedStyle(e); return [s.borderTopStyle, "
                                              "s.borderRightStyle, s.borderBottomStyle, s.borderLeftStyle].join(' '); }")
    await expect(hinweis_kasten(seite).locator(".hinweis-marke")).to_have_text("Claude liest …")
    marke = zahlung_zeilen(seite).nth(0).locator(".hinweis-marke")
    await expect(marke).to_have_text("Claude liest …")
    await expect(marke).to_have_class(re.compile(r"\bwartet\b"))
    await expect(hinweis_feld(seite)).to_have_attribute("placeholder", "Weiterer Hinweis …")
    await expect(hinweis_knopf(seite)).to_have_text("Senden")
    # WHEN der Dienst inzwischen einen Vorschlag von Claude „zuordnen“ gespeichert hat und ein Text halb geschrieben ist
    await seite.evaluate("window.nichtNeuGeladen208 = true")
    await feld_fuellen_208(seite, "Und außerdem")
    ergebnis_ablegen_208(seite.m.bewegungen, "Z-AUS", "vorschlag", CLAUDE_BEGR_208, zuordnen_aktion_208(seite))
    abrufe = aufgaben_abrufe(seite)
    await expect(kasten_knopf_208(seite, "Übernehmen")).to_have_count(0)  # erst beim nächsten Nachsehen
    await seite.clock.run_for(10_000)
    # THEN erscheint er ohne Neuladen als Karte „Claude · {zeit} · Vorschlag“ mit Dateiname und „Ansehen“
    karte = hinweis_kasten(seite).locator("ol.hinweis-verlauf > li.karte")
    await expect(karte).to_have_count(1)
    await expect(karte).to_have_class(re.compile(r"\bclaude\b"))
    await expect(karte.get_by_text("Claude · 20.12. 09:00 · Vorschlag", exact=True)).to_be_visible()
    await expect(karte.get_by_text(CLAUDE_BEGR_208, exact=True)).to_be_visible()
    await expect(karte).to_contain_text("scan-auftrag-118.pdf")
    await expect(karte.get_by_role("link", name="Ansehen", exact=True)).to_be_visible()
    await expect(karte.get_by_role("button", name="Übernehmen", exact=True)).to_be_visible()
    await expect(marke).to_have_text("Vorschlag")
    await expect(hinweis_kasten(seite).locator("li.wartet")).to_have_count(0)
    assert aufgaben_abrufe(seite) > abrufe
    assert await seite.evaluate("window.nichtNeuGeladen208 === true")
    await expect(hinweis_feld(seite)).to_have_value("Und außerdem")
    await expect(seite.locator("#zahlung h2")).to_have_text("−4,90 €")


def rueckfrage_208():
    async def vorher(seite):
        hinweis_ablegen_208(seite.m.bewegungen, "Z-AUS", OFFEN_208, regel=False)
        ergebnis_ablegen_208(seite.m.bewegungen, "Z-AUS", "rueckfrage", FRAGE_208, zeit="2026-12-20T08:05:00+00:00")
    return vorher


async def test_208_ac5_rueckfrage_orange_antworten_und_danach_claude_liest(anhaenge_seite):
    # GIVEN der jüngste Eintrag ist eine Rückfrage von Claude
    seite = await anhaenge_seite([], zahlungen=zahlungen_beispiel(), vorher=rueckfrage_208())
    verlauf = hinweis_verlauf(seite)
    frage = hinweis_kasten(seite).locator("ol.hinweis-verlauf > li.rueckfrage")
    # THEN „Claude · {zeit} · Rückfrage“ hervorgehoben, Marke „Rückfrage“, Feld „Deine Antwort an Claude …“, Knopf „Antworten“
    await expect(frage).to_have_count(1)
    await expect(frage.get_by_text("Claude · 20.12. 09:05 · Rückfrage", exact=True)).to_be_visible()
    await expect(frage.get_by_text(FRAGE_208, exact=True)).to_be_visible()
    await expect(verlauf.nth(0).get_by_text("Du · 20.12. 09:00", exact=True)).to_be_visible()
    await expect(hinweis_kasten(seite).locator(".hinweis-marke")).to_have_text("Rückfrage")
    marke = zahlung_zeilen(seite).nth(0).locator(".hinweis-marke")
    await expect(marke).to_have_text("Rückfrage")
    await expect(marke).to_have_class(re.compile(r"\brueckfrage\b"))
    await expect(hinweis_feld(seite)).to_have_attribute("placeholder", "Deine Antwort an Claude …")
    await expect(hinweis_knopf(seite)).to_have_text("Antworten")
    await expect(hinweis_knopf(seite)).to_be_disabled()
    # WHEN der Betreiber antwortet
    await feld_fuellen_208(seite, "Die vom 3.12., sie liegt im Postfach")
    await hinweis_knopf(seite).click()
    # THEN steht „Du · {zeit} · Antwort“ im Verlauf, der Stand ist „Claude liest …“
    antwort = verlauf.filter(has_text="Die vom 3.12., sie liegt im Postfach")
    await expect(antwort.get_by_text(re.compile(rf"^Du · {UHR_208} · Antwort$"))).to_have_count(1)
    await expect(hinweis_kasten(seite).locator(".hinweis-marke")).to_have_text("Claude liest …")
    await expect(marke).to_have_text("Claude liest …")
    await expect(hinweis_kasten(seite).locator("li.wartet")).to_have_text(WARTET_208)
    await expect(hinweis_feld(seite)).to_have_value("")
    await expect(hinweis_feld(seite)).to_have_attribute("placeholder", "Weiterer Hinweis …")
    assert hinweise_db_208(seite)[-1]["art"] == "antwort"


async def test_208_ac6_claude_vorschlag_zuordnen_uebernehmen_und_ansehen(anhaenge_seite):
    async def vorher(seite):
        await vorbereiten_167()(seite)
        hinweis_ablegen_208(seite.m.bewegungen, "Z-AUS", OFFEN_208, regel=False)
        ergebnis_ablegen_208(seite.m.bewegungen, "Z-AUS", "vorschlag", CLAUDE_BEGR_208, zuordnen_aktion_208(seite))

    # GIVEN ein Vorschlag „zuordnen“ von Claude zum offenen Anhang
    seite = await anhaenge_seite(_standard_167("scan-auftrag-118.pdf"), zahlungen=zahlungen_167(), vorher=vorher)
    await zahlung_waehlen(seite, 0)
    sha = seite.m.sha("scan-auftrag-118.pdf")
    karte = hinweis_kasten(seite).locator("ol.hinweis-verlauf > li.karte")
    await expect(karte.get_by_text("Claude · 20.12. 09:00 · Vorschlag", exact=True)).to_be_visible()
    await expect(karte).to_contain_text("scan-auftrag-118.pdf")
    # „Ansehen“ öffnet die Datei in einem neuen Fenster über denselben Weg wie die Vorschlagsliste
    ansehen = karte.get_by_role("link", name="Ansehen", exact=True)
    await expect(ansehen).to_have_attribute("target", "_blank")
    href = await ansehen.get_attribute("href")
    assert href.endswith(f"/api/aufgaben/{sha}/datei")
    liste = await vorschlag_zeile(seite, "scan-auftrag-118.pdf").get_by_text("Ansehen", exact=True).get_attribute("href")
    assert href == liste
    # WHEN „Übernehmen“ THEN zugeordnet wie über „Zuordnen“: Zeile und Anhang weg, die nächste gewählt, die Leiste meldet es
    await karte.get_by_role("button", name="Übernehmen", exact=True).click()
    await expect(zahlung_zeilen(seite)).to_have_count(1)
    await expect(seite.locator("#zahlung h2")).to_have_text("+2.500,00 €")
    await expect(anhang_zeile(seite, "Ihr Auftrag 2026-118")).to_have_count(0)
    await expect(seite.get_by_text("Beleg zugeordnet: scan-auftrag-118.pdf", exact=True)).to_be_visible()
    assert zuordnung_zeilen(seite) == [("Z-AUS", "manuell")]
    assert [e.sha256 for e in seite.m.index()] == [sha]
    assert hinweise_db_208(seite)[-1]["text"] == "uebernommen"


async def test_208_ac7_ungedeutet_marke_zeile_und_neuer_hinweis_moeglich(anhaenge_seite):
    async def vorher(seite):
        from belege import zahlungshinweis

        hinweis_ablegen_208(seite.m.bewegungen, "Z-AUS", OFFEN_208, regel=False)
        for _ in range(zahlungshinweis.VERSUCHE):
            ergebnis_ablegen_208(seite.m.bewegungen, "Z-AUS", "fehler", "zeitgrenze")

    # GIVEN Stand „ungedeutet“
    seite = await anhaenge_seite([], zahlungen=zahlungen_beispiel(), vorher=vorher)
    # THEN Marke „Nicht gedeutet“ und die Schlusszeile
    await expect(hinweis_kasten(seite).locator(".hinweis-marke")).to_have_text("Nicht gedeutet")
    marke = zahlung_zeilen(seite).nth(0).locator(".hinweis-marke")
    await expect(marke).to_have_text("Nicht gedeutet")
    await expect(marke).to_have_class(re.compile(r"\bungedeutet\b"))
    await expect(hinweis_kasten(seite).locator("ol.hinweis-verlauf > li.ungedeutet")).to_have_text(UNGEDEUTET_208)
    await expect(hinweis_kasten(seite).get_by_text(OFFEN_208, exact=True)).to_be_visible()
    await expect(hinweis_kasten(seite).get_by_text("zeitgrenze")).to_have_count(0)  # Fehler stehen nicht im Verlauf
    await expect(hinweis_feld(seite)).to_have_attribute("placeholder", "Hinweis an Claude …")
    await expect(hinweis_knopf(seite)).to_have_text("Senden")
    # WHEN ein neuer Hinweis THEN gilt er (hier trifft die Regel)
    await feld_fuellen_208(seite, REGEL_208)
    await hinweis_knopf(seite).click()
    await expect(hinweis_kasten(seite).locator(".hinweis-marke")).to_have_text("Vorschlag")
    await expect(kasten_knopf_208(seite, "Übernehmen")).to_be_visible()
    await expect(hinweis_kasten(seite).locator("li.ungedeutet")).to_have_count(0)


async def test_208_ac8_html_im_hinweis_erscheint_woertlich_als_text(anhaenge_seite):
    seite = await anhaenge_seite([], zahlungen=zahlungen_beispiel())
    text = "Rechnung <b>fett</b> und <script>window.boese208 = 1</script> <img src=x onerror=\"window.boese208 = 2\">"
    await feld_fuellen_208(seite, text)
    await hinweis_knopf(seite).click()
    await expect(hinweis_kasten(seite).get_by_text(text, exact=True)).to_be_visible()
    verlauf = hinweis_kasten(seite).locator("ol.hinweis-verlauf")
    await expect(verlauf.locator("b, script, img")).to_have_count(0)
    assert await seite.evaluate("window.boese208 === undefined")


async def test_208_ac8_lauf_belegt_die_datenbank_meldung_im_kasten_text_bleibt(anhaenge_seite, monkeypatch):
    import sqlite3

    from belege import zuordnung

    monkeypatch.setattr(zuordnung, "WARTEN", 0.2)
    seite = await anhaenge_seite([], zahlungen=zahlungen_beispiel())
    await expect(hinweis_feld(seite)).to_be_visible()
    sperre = sqlite3.connect(seite.m.bewegungen, isolation_level=None)
    sperre.execute("BEGIN IMMEDIATE")
    try:
        await feld_fuellen_208(seite, OFFEN_208)
        await hinweis_knopf(seite).click()
        await expect(hinweis_kasten(seite).locator("#zhinweisMeldung")).to_have_text(LAUF)
    finally:
        sperre.execute("ROLLBACK")
        sperre.close()
    await expect(hinweis_feld(seite)).to_have_value(OFFEN_208)
    await expect(hinweis_verlauf(seite)).to_have_count(0)
    assert hinweise_db_208(seite) == []
    # danach geht es: Meldung weg, Hinweis im Verlauf
    await hinweis_knopf(seite).click()
    await expect(hinweis_kasten(seite).get_by_text(OFFEN_208, exact=True)).to_be_visible()
    await expect(hinweis_kasten(seite).locator("#zhinweisMeldung")).to_be_hidden()


async def test_208_ac8_uebernehmen_mit_409_nicht_offen_laedt_die_liste_neu(anhaenge_seite):
    # GIVEN die Seite zeigt einen offenen Vorschlag; inzwischen kam ein neuer Hinweis dazu (anderes Fenster)
    seite = await anhaenge_seite([], zahlungen=zahlungen_beispiel(), vorher=vorschlag_kein_beleg_208())
    await expect(kasten_knopf_208(seite, "Übernehmen")).to_be_visible()
    hinweis_ablegen_208(seite.m.bewegungen, "Z-AUS", "Doch nicht, die Rechnung kommt noch", regel=False)
    abrufe = aufgaben_abrufe(seite)
    # WHEN „Übernehmen“ (der Dienst antwortet 409 „nicht-offen“)
    async with seite.expect_response("**/api/zahlungen/Z-AUS/hinweis/*/uebernehmen") as r:
        await kasten_knopf_208(seite, "Übernehmen").click()
    assert (await r.value).status == 409
    # THEN wird die Liste neu geladen und zeigt den aktuellen Stand
    await expect(hinweis_kasten(seite).get_by_text("Doch nicht, die Rechnung kommt noch", exact=True)).to_be_visible()
    await expect(hinweis_kasten(seite).locator(".hinweis-marke")).to_have_text("Claude liest …")
    await expect(kasten_knopf_208(seite, "Übernehmen")).to_have_count(0)
    assert aufgaben_abrufe(seite) > abrufe
    assert ohne_beleg_zeilen(seite) == []
    await expect(zahlung_zeilen(seite)).to_have_count(2)


async def test_208_ac9_nur_lesen_meldung_im_kasten_und_nichts_gespeichert(anhaenge_seite, buha, monkeypatch):
    # GIVEN die Abnahme-Instanz (BUHA_NUR_LESEN=1, jeder ändernde Weg antwortet 403)
    echt = buha.einstellungen
    monkeypatch.setattr(buha, "einstellungen", lambda port, **werte: echt(port, BUHA_NUR_LESEN="1", **werte))
    seite = await anhaenge_seite([], zahlungen=zahlungen_beispiel())
    await expect(hinweis_kasten(seite)).to_be_visible()  # die Seite kennt das Leserecht nicht vorab
    # WHEN „Senden“
    await feld_fuellen_208(seite, OFFEN_208)
    async with seite.expect_response("**/api/zahlungen/Z-AUS/hinweis") as r:
        await hinweis_knopf(seite).click()
    assert (await r.value).status == 403
    # THEN die Meldung für „nur lesen“ im Kasten, der Text bleibt, nichts ist gespeichert
    await expect(hinweis_kasten(seite).locator("#zhinweisMeldung")).to_have_text(NUR_LESEN)
    await expect(hinweis_feld(seite)).to_have_value(OFFEN_208)
    await expect(hinweis_verlauf(seite)).to_have_count(0)
    assert hinweise_db_208(seite) == []


async def test_208_ac9_ohne_hinweis_bleiben_die_uebrigen_kaesten_wie_sie_sind(anhaenge_seite):
    # GIVEN eine Zahlung ohne Hinweis mit einem passenden offenen Anhang
    seite = await anhaenge_seite(_standard_167("scan-auftrag-118.pdf"), zahlungen=zahlungen_167(), vorher=vorbereiten_167())
    await expect(anhang_zeile(seite, "Ihr Auftrag 2026-118")).to_have_count(1)
    await zahlung_waehlen(seite, 0)
    detail = seite.locator("#zahlung")
    # THEN Vorschlagsliste, Belegquelle, Nachreichen und „Kein Beleg nötig?“ stehen wie bisher
    await expect(vorschlaege_kasten(seite).get_by_text("Passt einer dieser Belege?", exact=True)).to_be_visible()
    await expect(vorschlag_zeile(seite, "scan-auftrag-118.pdf")).to_have_count(1)
    await expect(zuordnen_knoepfe(seite)).to_have_count(1)
    await expect(quell_kasten(seite)).to_have_count(1)
    await expect(nachreichen_kasten(seite).get_by_text("Beleg nachreichen", exact=True)).to_be_visible()
    await expect(detail.get_by_text("Kein Beleg nötig?", exact=True)).to_be_visible()
    await expect(detail.get_by_role("radio")).to_have_count(4)
    await expect(kein_beleg_knopf(seite)).to_be_disabled()
    # und darüber, direkt nach den Angaben, der leere Kasten „Hinweis an Claude“
    await expect(seite.locator("#zahlungAngaben + #hinweisKasten")).to_have_count(1)
    await expect(hinweis_kasten(seite).locator("h3")).to_have_text("Hinweis an Claude")
    oben, unten = await hinweis_kasten(seite).bounding_box(), await vorschlaege_kasten(seite).bounding_box()
    assert oben["y"] + oben["height"] <= unten["y"]
    await expect(hinweis_verlauf(seite)).to_have_count(0)


# ---- #208 Nachprüfung (Befunde B1–B3): Marke als kleine Pille, Quelle übernehmen, Nachsehen ruht, Fehler, Wettlauf ----

async def marke_masse_208(marke):
    return await marke.evaluate("e => { const s = getComputedStyle(e), r = e.getBoundingClientRect(); return {display: "
                                "s.display, oben: parseFloat(s.paddingTop), hoehe: r.height, sw: e.scrollWidth, "
                                "cw: e.clientWidth}; }")


async def test_208_b1_marke_vorschlag_ist_eine_kleine_pille_in_liste_und_kopf(anhaenge_seite):
    # GIVEN ein offener Vorschlag (nach AC-2); die Marke darf keine Regel der Vorschlagsliste (`.vorschlag`) erben
    seite = await anhaenge_seite([], zahlungen=zahlungen_beispiel(), vorher=vorschlag_kein_beleg_208())
    for marke in (zahlung_zeilen(seite).nth(0).locator(".hinweis-marke"), hinweis_kasten(seite).locator(".hinweis-marke")):
        await expect(marke).to_have_text("Vorschlag")
        m = await marke_masse_208(marke)
        assert m["display"] != "flex", m
        assert m["oben"] < 4 and m["hoehe"] < 24, m
        assert 0 < m["sw"] <= m["cw"], m  # der Text ist nicht abgeschnitten


async def test_208_b2_uebernehmen_quelle_zahlung_bleibt_und_die_quelle_steht_im_kasten(anhaenge_seite):
    # GIVEN eine Zahlung an Muster Hosting mit Belegquelle; der Hinweis nennt eine Adresse (die Regel schlägt „quelle“ vor)
    seite = await anhaenge_seite([], zahlungen=zahlungen_158(), vorher=gelernt_158())
    await zahlung_zeilen(seite).nth(0).click()
    await expect(seite.locator("#zahlung h2")).to_have_text("−119,00 €")
    zeilen = await zahlung_zeilen(seite).count()
    await feld_fuellen_208(seite, f"Die Rechnungen kommen von {EIGEN_158}")
    await hinweis_knopf(seite).click()
    await expect(kasten_knopf_208(seite, "Übernehmen")).to_be_visible()
    await expect(quell_zeilen(seite).filter(has_text=EIGEN_158)).to_have_count(0)
    # WHEN „Übernehmen“
    await kasten_knopf_208(seite, "Übernehmen").click()
    # THEN bleibt die Zahlung gewählt, der Verlauf zeigt „Übernommen · {zeit}“, die Quelle steht im Kasten „Belegquelle“
    await expect(hinweis_verlauf(seite).last).to_have_text(re.compile(rf"^\s*Übernommen · {UHR_208}\s*$"))
    await expect(hinweis_verlauf(seite).last).to_have_class(re.compile(r"\bleise\b"))
    await expect(quell_zeilen(seite).filter(has_text=EIGEN_158)).to_have_count(1)
    await expect(seite.locator("#zahlung h2")).to_have_text("−119,00 €")
    await expect(zahlung_zeilen(seite)).to_have_count(zeilen)
    await expect(kasten_knopf_208(seite, "Übernehmen")).to_have_count(0)
    assert [(a, art) for _, a, art in belegquelle_zeilen(seite) if a == EIGEN_158] == [(EIGEN_158, "hinzu")]
    assert hinweise_db_208(seite, "H1")[-1]["text"] == "uebernommen"


async def sichtbarkeit_208(seite, zustand):
    await seite.evaluate("z => { Object.defineProperty(document, 'visibilityState', {configurable: true, get: () => z}); "
                         "document.dispatchEvent(new Event('visibilitychange')); }", zustand)


async def keine_abrufe_208(seite, abrufe, ms=30_000):
    await seite.clock.run_for(ms)
    await seite.wait_for_timeout(300)  # ein gestarteter Abruf wäre jetzt als Anfrage gezählt
    assert aufgaben_abrufe(seite) == abrufe


async def test_208_b2_nachsehen_ruht_ohne_wartet_und_bei_verdeckter_seite(anhaenge_seite):
    async def vorher(seite):
        hinweis_ablegen_208(seite.m.bewegungen, "Z-AUS", REGEL_208)
        await seite.clock.install()

    # GIVEN Stand „vorschlag“ (kein „wartet“): kein Nachsehen
    seite = await anhaenge_seite([], zahlungen=zahlungen_beispiel(), vorher=vorher)
    await expect(kasten_knopf_208(seite, "Übernehmen")).to_be_visible()
    await keine_abrufe_208(seite, aufgaben_abrufe(seite))
    # GIVEN „wartet“, aber die Seite ist verdeckt: kein Nachsehen
    await feld_fuellen_208(seite, OFFEN_208)
    await hinweis_knopf(seite).click()
    await expect(hinweis_kasten(seite).locator("li.wartet")).to_have_count(1)
    await sichtbarkeit_208(seite, "hidden")
    await keine_abrufe_208(seite, aufgaben_abrufe(seite))
    # WHEN die Seite wieder sichtbar ist THEN sieht sie innerhalb von 10 s nach
    await sichtbarkeit_208(seite, "visible")
    async with seite.expect_request("**/api/aufgaben"):
        await seite.clock.run_for(10_000)


@pytest.mark.parametrize("antwort, satz", [
    (None, "Keine Verbindung."),
    ((410, {"fehler": "weg"}), "Den Anhang gibt es im Postfach nicht mehr."),
    ((503, {"fehler": "datenbank"}), DATENBANK),
])
async def test_208_b2_fehler_im_kasten_und_der_text_bleibt(anhaenge_seite, antwort, satz):
    seite = await anhaenge_seite([], zahlungen=zahlungen_beispiel())

    async def abfangen(route):
        if antwort is None:
            return await route.abort()
        await route.fulfill(status=antwort[0], content_type="application/json", body=json.dumps(antwort[1]))

    await seite.route("**/api/zahlungen/Z-AUS/hinweis", abfangen)
    await feld_fuellen_208(seite, OFFEN_208)
    await hinweis_knopf(seite).click()
    await expect(hinweis_kasten(seite).locator("#zhinweisMeldung")).to_have_text(satz)
    await expect(hinweis_feld(seite)).to_have_value(OFFEN_208)
    await expect(hinweis_knopf(seite)).to_be_enabled()
    await expect(hinweis_verlauf(seite)).to_have_count(0)
    assert hinweise_db_208(seite) == []


async def test_208_b3_nachsehen_verwirft_eine_antwort_von_vor_dem_senden(anhaenge_seite):
    async def vorher(seite):
        hinweis_ablegen_208(seite.m.bewegungen, "Z-AUS", OFFEN_208, regel=False)
        await seite.clock.install()

    # GIVEN Stand „wartet“; das Nachsehen startet, seine Antwort (Stand von vorher) wird zurückgehalten
    seite = await anhaenge_seite([], zahlungen=zahlungen_beispiel(), vorher=vorher)
    await expect(hinweis_kasten(seite).locator("li.wartet")).to_have_count(1)
    gehalten = asyncio.get_running_loop().create_future()

    async def halten(route):
        if gehalten.done():  # nur das erste Nachsehen wird zurückgehalten
            return await route.continue_()
        gehalten.set_result((route, await route.fetch()))

    await seite.route("**/api/aufgaben", halten)
    await seite.clock.run_for(10_000)
    route, alt = await asyncio.wait_for(gehalten, 10)
    # WHEN währenddessen ein Hinweis gesendet wird (die Regel trifft: Stand „vorschlag“) und danach die alte Antwort kommt
    await feld_fuellen_208(seite, REGEL_208)
    await hinweis_knopf(seite).click()
    await expect(kasten_knopf_208(seite, "Übernehmen")).to_be_visible()
    async with seite.expect_event("requestfinished"):
        await route.fulfill(response=alt)
    await seite.unroute("**/api/aufgaben")
    await seite.wait_for_timeout(300)
    # THEN bleibt der neue Stand stehen
    await expect(hinweis_kasten(seite).locator(".hinweis-marke")).to_have_text("Vorschlag")
    await expect(zahlung_zeilen(seite).nth(0).locator(".hinweis-marke")).to_have_text("Vorschlag")
    await expect(kasten_knopf_208(seite, "Übernehmen")).to_be_visible()
    await expect(hinweis_kasten(seite).locator("li.wartet")).to_have_count(0)


# ==== #212: Knöpfe des offenen Anhangs bleiben am Desktop sichtbar (Entwurf A „Knöpfe kleben unten“) ===================
# Daten wie #171/#167 (erfunden): drei Zahlungen ohne Beleg mit 4,90 € passen zum Anhang, der Inhalt der Detailspalte
# wird damit länger als sichtbar. Die Knopfreihe klebt unten in der rollenden Spalte, über der Glas-Leiste.

def zahlungen_212():
    from conftest import zahlung

    return zahlungen_167() + [zahlung("Z-AUS2", tag_vor(32), -490, "Erfundene Kasse", "Barzahlung Werkstatt"),
                              zahlung("Z-AUS3", tag_vor(34), -490, "Beispiel Tankstelle", "Kartenzahlung 4711")]


async def seite_212(anhaenge_seite, zahlungen=True):
    seite = await anhaenge_seite(_standard_167("scan-auftrag-118.pdf", "vertrag-2027.pdf"),
                                 zahlungen=zahlungen_212() if zahlungen else None, vorher=vorbereiten_167())
    await expect(seite.locator("#anhang h2")).to_have_text("Beispiel Werkstatt GmbH")
    return seite


async def detail_212(seite):
    """Sichtbarer Bereich der Detailspalte (bis zur Glas-Leiste) und ob ihr Inhalt länger ist als sie."""
    return await seite.evaluate("""() => { const d = document.querySelector('#anhang'), r = d.getBoundingClientRect();
        return {oben: r.top, unten: Math.min(r.bottom, document.querySelector('#nav').getBoundingClientRect().top),
                laeuft_ueber: d.scrollHeight > d.clientHeight + 1}; }""")


async def im_detail_sichtbar_212(seite, ort):
    box, d = await ort.bounding_box(), await detail_212(seite)
    return box is not None and box["y"] >= d["oben"] - 0.5 and box["y"] + box["height"] <= d["unten"] + 0.5


async def oben_auf_212(seite, ort):
    """Kein anderes Element liegt über der Mitte von `ort` (der Klick erreicht ihn)."""
    return await ort.evaluate("e => { const r = e.getBoundingClientRect(); "
                              "const t = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2); "
                              "return t === e || e.contains(t); }")


async def test_212_ac1_knoepfe_ohne_rollen_im_sichtbaren_bereich_und_klickbar(anhaenge_seite):
    # GIVEN Desktop 1440×900, ein offener Anhang mit mehreren Zahlungsvorschlägen, Inhalt länger als die Spalte
    seite = await seite_212(anhaenge_seite)
    await expect(zuordnen_knoepfe_171(seite)).to_have_count(3)
    assert (await detail_212(seite))["laeuft_ueber"]
    # WHEN das Detail angezeigt wird, ohne zu rollen
    assert await seite.evaluate("document.querySelector('#anhang').scrollTop") == 0
    # THEN liegen beide Knöpfe vollständig sichtbar in der Spalte über der Glas-Leiste, der Klick erreicht den Knopf
    for name in ("Archivieren und zuordnen", "Weglassen"):
        ort = knopf(seite, name)
        await expect(ort).to_be_visible()
        assert await im_detail_sichtbar_212(seite, ort), name
        assert await oben_auf_212(seite, ort), name
    sha = seite.m.sha("scan-auftrag-118.pdf")
    await knopf(seite, "Ohne Zahlung archivieren").click()  # ohne force; der Mausklick archiviert ohne Rückfrage (#13)
    await expect(anhang_zeile(seite, "Ihr Auftrag 2026-118")).to_have_count(0)
    assert [e.sha256 for e in seite.m.index()] == [sha]


async def test_212_ac2_nach_rollen_bis_unten_knoepfe_sichtbar_letzte_zeile_und_hinweis_erreichbar(anhaenge_seite):
    # GIVEN dieselbe Lage
    seite = await seite_212(anhaenge_seite)
    await expect(zuordnen_knoepfe_171(seite)).to_have_count(3)
    # WHEN die Detailspalte bis ganz nach unten gerollt wird
    await seite.locator("#anhang").evaluate("d => d.scrollTop = d.scrollHeight")
    await seite.wait_for_timeout(100)
    # THEN bleiben beide Knöpfe sichtbar, letzte Vorschlagszeile samt „Zuordnen“ und Hinweissatz sind frei
    for name in ("Archivieren und zuordnen", "Weglassen"):
        assert await im_detail_sichtbar_212(seite, knopf(seite, name)), name
    letzte = zahlung_kasten_171(seite).locator(".vorschlag").last
    zuordnen = letzte.get_by_role("button", name="Zuordnen", exact=True)
    hinweis = seite.locator("#ohneZahlungZeile")
    for ort in (letzte, zuordnen, hinweis):
        await ort.scroll_into_view_if_needed()
        assert await im_detail_sichtbar_212(seite, ort), ort
        assert await oben_auf_212(seite, ort), ort
    await zuordnen.click(trial=True)  # ohne force: kein anderes Element fängt den Klick


async def test_212_ac3_kurzer_inhalt_knopfreihe_direkt_unter_dem_letzten_inhalt(anhaenge_seite):
    # GIVEN ein offener Anhang mit kurzem Inhalt (keine Vorschläge)
    seite = await seite_212(anhaenge_seite, zahlungen=False)
    await expect(zahlung_kasten_171(seite)).to_have_count(0)
    # seit #215 ist der Kasten „Hinweis an Claude“ Teil des Inhalts; läuft die Spalte dadurch über, klebt die Reihe unten
    # (#212) und steht nach dem Rollen ans Ende direkt unter dem Kasten
    await seite.locator("#anhang").evaluate("d => d.scrollTop = d.scrollHeight")
    await seite.wait_for_timeout(100)
    kasten = await seite.locator("#hinweisKasten").bounding_box()
    reihe = await seite.locator("#entscheiden").bounding_box()
    abstand = reihe["y"] - (kasten["y"] + kasten["height"])
    assert 0 <= abstand <= 40, abstand
    assert await im_detail_sichtbar_212(seite, seite.locator("#entscheiden"))


async def test_212_ac4_rueckfrage_bei_langem_inhalt_im_sichtbaren_bereich(anhaenge_seite):
    # GIVEN die Rückfrage „Wirklich archivieren?“ ist offen bei langem Inhalt
    seite = await seite_212(anhaenge_seite)
    await expect(zuordnen_knoepfe_171(seite)).to_have_count(3)
    await seite.keyboard.press("a")  # die Taste öffnet die Rückfrage (#13)
    await expect(seite.locator("#frage")).to_be_visible()
    await seite.locator("#anhang").evaluate("d => d.scrollTop = 0")
    # THEN liegen „Ja, archivieren“ und „Abbrechen“ im sichtbaren Bereich der Spalte und sind klickbar
    for name in ("Ja, archivieren", "Abbrechen"):
        ort = knopf(seite, name)
        await expect(ort).to_be_visible()
        assert await im_detail_sichtbar_212(seite, ort), name
        assert await oben_auf_212(seite, ort), name


# ==== #215 Hinweis an Claude beim offenen Anhang (docs/specs/fast/hinweis-anhang-oberflaeche.md) ========================
# Derselbe Kasten `#hinweisKasten` wie bei der Zahlung (#208): bei gewähltem Anhang steht er direkt nach `#anhangAngaben`,
# bei gewählter Zahlung direkt nach `#zahlungAngaben`. Einträge unter „anhang:“ + Prüfsumme legt der Test direkt an.

ANHANG_215 = "scan-auftrag-118.pdf"
WEG_215 = "Privates Foto"
WEG_BEGR_215 = "Im Hinweis steht „Foto“. Vorschlag: Weglassen."
ARCH_215 = "Das ist die Rechnung"
ZUORD_215 = "Gehört zur Zahlung an Beispielbank"


def anhaenge_215(*namen):
    return _standard_167(*(namen or (ANHANG_215, "vertrag-2027.pdf")))


def anhang_schluessel_215(seite, name=ANHANG_215):
    from belege import anhanghinweis

    return anhanghinweis.schluessel(seite.m.sha(name))


def anhang_hinweis_215(seite, name, text, zeit=ZEIT_208):
    """Ein Hinweis zum Anhang wie über den Dienst (mit dem Vorschlag der Regel, falls sie trifft)."""
    from belege import anhanghinweis, zahlungshinweis

    offene = [{"finom_id": z["finom_id"], "gegenpartei": z["gegenpartei"], "betrag": z["betrag"], "datum": z["datum"]}
              for z in seite.m.zahlungen_liste] if hasattr(seite.m, "zahlungen_liste") else [
        {"finom_id": "Z-AUS", "gegenpartei": "Beispielbank AG", "betrag": -490, "datum": tag_vor(30)}]
    zahlungshinweis.speichere(seite.m.bewegungen, anhang_schluessel_215(seite, name), text, anhanghinweis.regel(text, offene), zeit)


def vorher_215(*hinweise, **kw):
    """`vorher` für `anhaenge_seite`: Angaben der Anhänge wie #167, dann Hinweise (Name, Text)."""
    async def vorher(seite):
        await vorbereiten_167()(seite)
        for name, text in hinweise:
            anhang_hinweis_215(seite, name, text)
    return vorher


async def seite_215(anhaenge_seite, *hinweise, namen=None, **kw):
    kw.setdefault("zahlungen", zahlungen_167())
    seite = await anhaenge_seite(anhaenge_215(*(namen or ())), vorher=vorher_215(*hinweise), **kw)
    await expect(seite.locator("#anhang h2")).to_have_text("Beispiel Werkstatt GmbH")
    return seite


def marke_zeile_215(seite, text="Ihr Auftrag 2026-118"):
    return anhang_zeile(seite, text).locator(".hinweis-marke")


async def test_215_ac1_kasten_nach_den_angaben_des_anhangs_ohne_marke_und_nur_einer(anhaenge_seite):
    # GIVEN ein offener Anhang ohne Hinweis
    seite = await seite_215(anhaenge_seite)
    kasten = hinweis_kasten(seite)
    # THEN steht der Kasten direkt nach den Angaben des Anhangs, ohne Marke, mit Feld, gesperrtem „Senden“, Erklärsatz
    await expect(kasten).to_be_visible()
    await expect(seite.locator("#anhangAngaben + #hinweisKasten")).to_have_count(1)
    await expect(seite.locator("#hinweisKasten")).to_have_count(1)
    await expect(kasten.locator("h3")).to_have_text("Hinweis an Claude")
    await expect(kasten.locator(".hinweis-marke")).to_be_hidden()
    await expect(marke_zeile_215(seite)).to_have_count(0)
    await expect(hinweis_verlauf(seite)).to_have_count(0)
    await expect(hinweis_feld(seite)).to_have_attribute("placeholder", "Hinweis an Claude …")
    await expect(hinweis_knopf(seite)).to_have_text("Senden")
    await expect(hinweis_knopf(seite)).to_be_disabled()
    await expect(kasten.locator(".hinweis-erklaerung")).to_have_text(ERKLAERUNG_208)
    # WHEN eine Zahlung gewählt wird THEN steht er (weiter nur einer) nach deren Angaben
    await zahlung_waehlen(seite, 0)
    await expect(seite.locator("#zahlungAngaben + #hinweisKasten")).to_have_count(1)
    await expect(seite.locator("#hinweisKasten")).to_have_count(1)
    await expect(kasten).to_be_visible()


async def test_215_ac2_senden_zeigt_hinweis_und_vorschlagskarte_anhang_bleibt_offen(anhaenge_seite):
    seite = await seite_215(anhaenge_seite)
    sha = seite.m.sha(ANHANG_215)
    await feld_fuellen_208(seite, WEG_215)
    zeilen, abrufe = await anhang_zeilen(seite).count(), aufgaben_abrufe(seite)
    # WHEN „Senden“
    async with seite.expect_response(f"**/api/aufgaben/{sha}/hinweis"):
        await hinweis_knopf(seite).click()
    # THEN „Du · {zeit}“ und die Karte „Vorschlag · {zeit}“ mit Begründung und Knöpfen
    verlauf = hinweis_verlauf(seite)
    await expect(verlauf).to_have_count(2)
    await expect(verlauf.nth(0).get_by_text(re.compile(rf"^Du · {UHR_208}$"))).to_have_count(1)
    await expect(verlauf.nth(0).get_by_text(WEG_215, exact=True)).to_be_visible()
    karte = verlauf.nth(1)
    await expect(karte).to_have_class(re.compile(r"\bkarte\b"))
    await expect(karte.get_by_text(re.compile(rf"^Vorschlag · {UHR_208}$"))).to_have_count(1)
    await expect(karte.get_by_text(WEG_BEGR_215, exact=True)).to_be_visible()
    await expect(karte.get_by_role("button", name="Übernehmen", exact=True)).to_be_visible()
    await expect(karte.get_by_role("button", name="Verwerfen", exact=True)).to_be_visible()
    # Marke in Kopf und Anhangszeile, Feld leer, nichts ausgeführt, nicht neu geladen
    await expect(hinweis_kasten(seite).locator(".hinweis-marke")).to_have_text("Vorschlag")
    await expect(marke_zeile_215(seite)).to_have_text("Vorschlag")
    await expect(marke_zeile_215(seite)).to_have_class(re.compile(r"\bvorschlag\b"))
    await expect(hinweis_feld(seite)).to_have_value("")
    await expect(hinweis_feld(seite)).to_have_attribute("placeholder", "Anderer Hinweis …")
    await expect(anhang_zeilen(seite)).to_have_count(zeilen)
    assert seite.m.zustand()["anhaenge"][sha]["stand"] == "offen" and seite.m.archiv_dateien() == []
    assert aufgaben_abrufe(seite) == abrufe
    assert [e["art"] for e in hinweise_db_208(seite, anhang_schluessel_215(seite))] == ["hinweis", "vorschlag"]


async def test_215_ac3_uebernehmen_weglassen_wie_der_knopf(anhaenge_seite):
    seite = await seite_215(anhaenge_seite, (ANHANG_215, WEG_215))
    sha = seite.m.sha(ANHANG_215)
    await expect(marke_zeile_215(seite)).to_have_text("Vorschlag")
    await kasten_knopf_208(seite, "Übernehmen").click()
    # THEN wie nach „Weglassen“: Zeile weg, nächster Anhang gewählt, Leiste mit „Rückgängig“
    await expect(anhang_zeile(seite, "Ihr Auftrag 2026-118")).to_have_count(0)
    await expect(seite.locator("#anhang h2")).to_have_text("Beispiel Software Ltd.")
    await expect(seite.get_by_text(f"Weggelassen: {ANHANG_215}", exact=True)).to_be_visible()
    await expect(seite.get_by_role("button", name="Rückgängig", exact=True)).to_be_visible()
    assert seite.m.zustand()["anhaenge"][sha]["stand"] == "weglassen"
    await expect(hinweis_verlauf(seite)).to_have_count(0)  # der nächste Anhang hat keinen Hinweis


async def test_215_ac3_uebernehmen_archivieren_wie_der_knopf(anhaenge_seite):
    seite = await seite_215(anhaenge_seite, (ANHANG_215, ARCH_215))
    sha = seite.m.sha(ANHANG_215)
    await kasten_knopf_208(seite, "Übernehmen").click()
    await expect(anhang_zeile(seite, "Ihr Auftrag 2026-118")).to_have_count(0)
    await expect(seite.get_by_text(f"Archiviert: {ANHANG_215}", exact=True)).to_be_visible()
    assert [e.sha256 for e in seite.m.index()] == [sha]


async def test_215_ac3_verwerfen_anhang_bleibt_verlauf_endet_mit_verworfen(anhaenge_seite):
    seite = await seite_215(anhaenge_seite, (ANHANG_215, WEG_215))
    await kasten_knopf_208(seite, "Verwerfen").click()
    verlauf = hinweis_verlauf(seite)
    await expect(verlauf).to_have_count(3)
    await expect(verlauf.nth(2)).to_have_class(re.compile(r"\bleise\b"))
    await expect(verlauf.nth(2)).to_have_text(re.compile(rf"^\s*Verworfen · {UHR_208}\s*$"))
    await expect(kasten_knopf_208(seite, "Übernehmen")).to_have_count(0)
    await expect(hinweis_kasten(seite).locator(".hinweis-marke")).to_be_hidden()
    await expect(marke_zeile_215(seite)).to_have_count(0)
    await expect(anhang_zeile(seite, "Ihr Auftrag 2026-118")).to_have_count(1)
    assert seite.m.zustand()["anhaenge"][seite.m.sha(ANHANG_215)]["stand"] == "offen"


async def test_215_ac4_zuordnen_zeigt_zahlung_und_uebernehmen_ordnet_zu(anhaenge_seite):
    seite = await seite_215(anhaenge_seite, (ANHANG_215, ZUORD_215))
    karte = hinweis_verlauf(seite).nth(1)
    # THEN nennt die Karte Gegenpartei, Betrag und Datum der Zahlung (kein „Ansehen“-Verweis)
    await expect(karte).to_contain_text("Beispielbank AG")
    await expect(karte).to_contain_text("−4,90 €")
    await expect(karte).to_contain_text(lang(tag_vor(30)))
    await expect(karte.get_by_role("link", name="Ansehen", exact=True)).to_have_count(0)
    # WHEN „Übernehmen“ THEN fallen Anhang und Zahlung weg
    await kasten_knopf_208(seite, "Übernehmen").click()
    await expect(anhang_zeile(seite, "Ihr Auftrag 2026-118")).to_have_count(0)
    await expect(seite.get_by_text(f"Beleg zugeordnet: {ANHANG_215}", exact=True)).to_be_visible()
    assert zuordnung_zeilen(seite) == [("Z-AUS", "manuell")]
    await seite.locator("#reiterZahlungen").click()
    await expect(zahlung_zeilen(seite)).to_have_count(1)


async def test_472_vorschlag_nennt_den_beleg_den_der_anhang_ersetzt(anhaenge_seite):
    """#472 (erfundene Daten): Hat die vorgeschlagene Zahlung schon einen Beleg, nennt die Karte ihn als Folge."""
    async def vorher(seite):
        await vorbereiten_167()(seite)
        anhang_hinweis_215(seite, ANHANG_215, "Such nach Beispielhost")
        ergebnis_ablegen_208(seite.m.bewegungen, anhang_schluessel_215(seite), "vorschlag", CLAUDE_BEGR_208, {
            "aktion": "zuordnen", "finom_id": "Z-HOST", "gegenpartei": "BEISPIEL-HOST.NET* X1", "betrag": -1200,
            "datum": tag_vor(30), "ersetzt": "cd" * 32, "ersetzt_datei": "verlaengerung-info.html", "von": "claude",
            "modell": "sonnet"})

    seite = await anhaenge_seite(anhaenge_215(), zahlungen=zahlungen_167(), vorher=vorher)
    await expect(seite.locator("#anhang h2")).to_have_text("Beispiel Werkstatt GmbH")
    karte = hinweis_kasten(seite).locator("ol.hinweis-verlauf > li.karte")
    await expect(karte).to_contain_text("BEISPIEL-HOST.NET* X1")
    await expect(karte.get_by_text("Ersetzt den bisherigen Beleg verlaengerung-info.html; er bleibt im Archiv.",
                                   exact=True)).to_be_visible()
    assert "cd" * 32 not in await karte.inner_text()


async def test_215_ac5_rueckfrage_orange_antworten_dann_claude_liest(anhaenge_seite):
    async def vorher(seite):
        await vorher_215((ANHANG_215, OFFEN_208))(seite)
        ergebnis_ablegen_208(seite.m.bewegungen, anhang_schluessel_215(seite), "rueckfrage", FRAGE_208,
                             zeit="2026-12-20T08:05:00+00:00")

    seite = await anhaenge_seite(anhaenge_215(), zahlungen=zahlungen_167(), vorher=vorher)
    frage = hinweis_kasten(seite).locator("ol.hinweis-verlauf > li.rueckfrage")
    await expect(frage.get_by_text("Claude · 20.12. 09:05 · Rückfrage", exact=True)).to_be_visible()
    await expect(frage.get_by_text(FRAGE_208, exact=True)).to_be_visible()
    await expect(hinweis_kasten(seite).locator(".hinweis-marke")).to_have_text("Rückfrage")
    await expect(marke_zeile_215(seite)).to_have_class(re.compile(r"\brueckfrage\b"))
    await expect(hinweis_feld(seite)).to_have_attribute("placeholder", "Deine Antwort an Claude …")
    await expect(hinweis_knopf(seite)).to_have_text("Antworten")
    await feld_fuellen_208(seite, "Die vom 3.12., sie liegt im Postfach")
    await hinweis_knopf(seite).click()
    antwort = hinweis_verlauf(seite).filter(has_text="Die vom 3.12., sie liegt im Postfach")
    await expect(antwort.get_by_text(re.compile(rf"^Du · {UHR_208} · Antwort$"))).to_have_count(1)
    await expect(hinweis_kasten(seite).locator(".hinweis-marke")).to_have_text("Claude liest …")
    await expect(marke_zeile_215(seite)).to_have_text("Claude liest …")


async def test_215_ac6_wartet_und_der_vorschlag_erscheint_beim_naechsten_nachsehen(anhaenge_seite):
    async def vorher(seite):
        await vorbereiten_167()(seite)
        await seite.clock.install()

    seite = await anhaenge_seite(anhaenge_215(), zahlungen=zahlungen_167(), vorher=vorher)
    await expect(seite.locator("#anhang h2")).to_have_text("Beispiel Werkstatt GmbH")
    await feld_fuellen_208(seite, OFFEN_208)
    await hinweis_knopf(seite).click()
    await expect(hinweis_kasten(seite).locator("li.wartet")).to_have_text(WARTET_208)
    await expect(marke_zeile_215(seite)).to_have_text("Claude liest …")
    # WHEN der Dienst inzwischen einen Vorschlag gespeichert hat und ein Text halb geschrieben ist
    await seite.evaluate("window.nichtNeuGeladen215 = true")
    await feld_fuellen_208(seite, "Und außerdem")
    ergebnis_ablegen_208(seite.m.bewegungen, anhang_schluessel_215(seite), "vorschlag", CLAUDE_BEGR_208,
                         {"aktion": "archivieren", "von": "claude", "modell": "sonnet"})
    await expect(kasten_knopf_208(seite, "Übernehmen")).to_have_count(0)  # erst beim nächsten Nachsehen
    await seite.clock.run_for(10_000)
    # THEN erscheint er ohne Neuladen; der halb geschriebene Text bleibt
    karte = hinweis_kasten(seite).locator("ol.hinweis-verlauf > li.karte")
    await expect(karte.get_by_text("Claude · 20.12. 09:00 · Vorschlag", exact=True)).to_be_visible()
    await expect(karte.get_by_text(CLAUDE_BEGR_208, exact=True)).to_be_visible()
    await expect(marke_zeile_215(seite)).to_have_text("Vorschlag")
    assert await seite.evaluate("window.nichtNeuGeladen215 === true")
    await expect(hinweis_feld(seite)).to_have_value("Und außerdem")


async def test_215_ac7_ungedeutet_marke_und_hinweissatz(anhaenge_seite):
    async def vorher(seite):
        from belege import zahlungshinweis

        await vorher_215((ANHANG_215, OFFEN_208))(seite)
        for _ in range(zahlungshinweis.VERSUCHE):
            ergebnis_ablegen_208(seite.m.bewegungen, anhang_schluessel_215(seite), "fehler", "zeitgrenze")

    seite = await anhaenge_seite(anhaenge_215(), zahlungen=zahlungen_167(), vorher=vorher)
    await expect(hinweis_kasten(seite).locator(".hinweis-marke")).to_have_text("Nicht gedeutet")
    await expect(marke_zeile_215(seite)).to_have_class(re.compile(r"\bungedeutet\b"))
    await expect(hinweis_kasten(seite).locator("ol.hinweis-verlauf > li.ungedeutet")).to_have_text(UNGEDEUTET_208)
    await expect(hinweis_kasten(seite).get_by_text("zeitgrenze")).to_have_count(0)


async def test_215_ac7_quelle_uebernommen_anhang_bleibt_offen(anhaenge_seite):
    async def vorher(seite):
        await vorher_215((ANHANG_215, OFFEN_208))(seite)
        ergebnis_ablegen_208(seite.m.bewegungen, anhang_schluessel_215(seite), "vorschlag", CLAUDE_BEGR_208,
                             {"aktion": "quelle", "adresse": "rechnung@beispiel.example", "name": "Beispielbank AG",
                              "finom_id": "Z-AUS", "gegenpartei": "Beispielbank AG", "betrag": -490,
                              "datum": tag_vor(30), "von": "claude", "modell": "sonnet"})

    seite = await anhaenge_seite(anhaenge_215(), zahlungen=zahlungen_167(), vorher=vorher)
    abrufe = aufgaben_abrufe(seite)
    await kasten_knopf_208(seite, "Übernehmen").click()
    await expect(hinweis_verlauf(seite).last).to_have_text(re.compile(rf"^\s*Übernommen · {UHR_208}\s*$"))
    await expect(anhang_zeile(seite, "Ihr Auftrag 2026-118")).to_have_count(1)
    await expect(seite.locator("#anhang h2")).to_have_text("Beispiel Werkstatt GmbH")
    assert aufgaben_abrufe(seite) > abrufe  # Liste neu geladen
    assert seite.m.zustand()["anhaenge"][seite.m.sha(ANHANG_215)]["stand"] == "offen"


async def test_215_ac8_html_im_hinweis_erscheint_woertlich(anhaenge_seite):
    seite = await seite_215(anhaenge_seite)
    text = "Rechnung <b>fett</b> und <script>window.boese215 = 1</script> <img src=x onerror=\"window.boese215 = 2\">"
    await feld_fuellen_208(seite, text)
    await hinweis_knopf(seite).click()
    await expect(hinweis_kasten(seite).get_by_text(text, exact=True)).to_be_visible()
    await expect(hinweis_kasten(seite).locator("ol.hinweis-verlauf").locator("b, script, img")).to_have_count(0)
    assert await seite.evaluate("window.boese215 === undefined")


async def test_215_ac8_lauf_belegt_meldung_im_kasten_text_bleibt(anhaenge_seite, monkeypatch):
    import sqlite3

    from belege import zuordnung

    monkeypatch.setattr(zuordnung, "WARTEN", 0.2)
    seite = await seite_215(anhaenge_seite)
    sperre = sqlite3.connect(seite.m.bewegungen, isolation_level=None)
    sperre.execute("BEGIN IMMEDIATE")
    try:
        await feld_fuellen_208(seite, OFFEN_208)
        await hinweis_knopf(seite).click()
        await expect(hinweis_kasten(seite).locator("#zhinweisMeldung")).to_have_text(LAUF)
    finally:
        sperre.execute("ROLLBACK")
        sperre.close()
    await expect(hinweis_feld(seite)).to_have_value(OFFEN_208)
    await expect(hinweis_verlauf(seite)).to_have_count(0)
    assert hinweise_db_208(seite, anhang_schluessel_215(seite)) == []


async def test_215_ac8_nur_lesen_meldung_nichts_gespeichert(anhaenge_seite, buha, monkeypatch):
    echt = buha.einstellungen
    monkeypatch.setattr(buha, "einstellungen", lambda port, **werte: echt(port, BUHA_NUR_LESEN="1", **werte))
    seite = await seite_215(anhaenge_seite)
    await feld_fuellen_208(seite, OFFEN_208)
    async with seite.expect_response("**/api/aufgaben/*/hinweis") as r:
        await hinweis_knopf(seite).click()
    assert (await r.value).status == 403
    await expect(hinweis_kasten(seite).locator("#zhinweisMeldung")).to_have_text(NUR_LESEN)
    await expect(hinweis_feld(seite)).to_have_value(OFFEN_208)
    assert hinweise_db_208(seite, anhang_schluessel_215(seite)) == []


async def test_215_ac9_je_gegenstand_eigener_text_und_verlauf(anhaenge_seite):
    # GIVEN Anhang A (Text im Feld), Anhang B mit Hinweis, Zahlung mit Hinweis
    async def vorher(seite):
        await vorher_215(("vertrag-2027.pdf", WEG_215))(seite)
        hinweis_ablegen_208(seite.m.bewegungen, "Z-AUS", REGEL_208)

    seite = await anhaenge_seite(anhaenge_215(), zahlungen=zahlungen_167(), vorher=vorher)
    await expect(seite.locator("#anhang h2")).to_have_text("Beispiel Werkstatt GmbH")
    await feld_fuellen_208(seite, "halber Text")
    # WHEN Anhang B gewählt wird THEN ist das Feld leer und B zeigt seinen eigenen Verlauf
    await anhang_zeile(seite, "Vertrag und Konditionen 2027").click()
    await expect(seite.locator("#anhang h2")).to_have_text("Beispiel Software Ltd.")
    await expect(hinweis_feld(seite)).to_have_value("")
    await expect(hinweis_kasten(seite).get_by_text(WEG_215, exact=True)).to_be_visible()
    await feld_fuellen_208(seite, "noch ein Text")
    # WHEN eine Zahlung gewählt wird THEN ebenso, mit deren Verlauf
    await zahlung_waehlen(seite, 0)
    await expect(hinweis_feld(seite)).to_have_value("")
    await expect(hinweis_kasten(seite).get_by_text(REGEL_208, exact=True)).to_be_visible()
    await expect(hinweis_kasten(seite).get_by_text(WEG_215, exact=True)).to_have_count(0)

# ==== #219: Offener Anhang sagt, ob eine Zahlung im Konto ihn braucht (AC-7 bis AC-11) =============================
# Zeile `dt` „Zahlung im Konto“ / `dd.konto` in `#anhangAngaben` direkt nach „Warum offen“. Fall 1 (offene Zahlung
# passt, aus `zahlungen` des Eintrags): `dd.konto.ok` mit `b` und `small`; Fall 2 bis 4 aus `konto` der Dienst-Antwort.
# Daten wie #167/#171, die Zahlung Z-AUS (−4,90 €, vor 30 Tagen) geht an „Beispiel Werkstatt GmbH“.

WARN_219 = {"hell": "rgb(194, 65, 45)", "dunkel": "rgb(242, 115, 95)"}
LEISE_219 = {"hell": "rgb(76, 87, 82)", "dunkel": "rgb(152, 164, 159)"}
FOLGE_OFFEN_219 = "gefunden im Konto"


def zahlungen_219():
    from conftest import zahlung

    return [zahlung("Z-AUS", tag_vor(30), -490, "Beispiel Werkstatt GmbH", "Auftrag 2026-118")]


def konto_219(seite):
    return seite.locator("#anhangAngaben dd.konto")


async def angaben_titel_219(seite):
    return await seite.evaluate("[...document.querySelectorAll('#anhangAngaben dt')].map(d => d.textContent)")


async def farbe_219(ort):
    return await ort.evaluate("e => getComputedStyle(e).color")


def konto_aus_dem_dienst_219(werte, davor=None):
    """`vorher` für `anhaenge_seite`: ersetzt in jeder Antwort von /api/aufgaben `konto` je Dateiname (None: ohne `konto`)."""
    async def vorher(seite):
        if davor is not None:
            await davor(seite)

        async def aendern(route):
            echt = await route.fetch()
            daten = await echt.json()
            for s in daten.get("stapel", []):
                if s["dateiname"] in werte:
                    if werte[s["dateiname"]] is None:
                        s.pop("konto", None)
                    else:
                        s["konto"] = werte[s["dateiname"]]
            await route.fulfill(response=echt, json=daten)

        await seite.route("**/api/aufgaben", aendern)
    return vorher


async def test_219_ac7_offene_zahlung_passt_zeile_unter_warum_offen_in_akzentfarbe_kasten_bleibt(anhaenge_seite):
    # GIVEN BuHa (1440 px), ein offener Anhang und eine passende offene Zahlung „Beispiel Werkstatt GmbH“, −4,90 €
    seite = await anhaenge_seite(_standard_167("scan-auftrag-118.pdf", "reiseunterlagen.pdf"), zahlungen=zahlungen_219(),
                                 vorher=vorbereiten_167())
    # WHEN der Anhang gewählt ist (der neueste ist es schon)
    await expect(seite.locator("#anhang h2")).to_have_text("Beispiel Werkstatt GmbH")
    zeile = konto_219(seite)
    # THEN steht direkt unter „Warum offen“ die Zeile „Zahlung im Konto“, die übrigen Angaben in alter Reihenfolge
    await expect(zeile).to_be_visible()
    assert await angaben_titel_219(seite) == ["Warum offen", "Zahlung im Konto", "Eingegangen", "Von", "Datei"]
    assert await zeile.evaluate("d => d.previousElementSibling.textContent") == "Zahlung im Konto"
    # THEN erste Zeile in Akzentfarbe, darunter klein die Folge
    await expect(zeile).to_have_class(re.compile(r"\bok\b"))
    await expect(zeile).not_to_have_class(re.compile(r"\bleer\b"))
    await expect(zeile.locator("b")).to_have_text(f"Beispiel Werkstatt GmbH, 4,90 €, {kurz(tag_vor(30))}, ohne Beleg")
    await expect(zeile.locator("small")).to_have_text(FOLGE_OFFEN_219)
    assert await farbe_219(zeile.locator("b")) == AKZENT["hell"]
    assert await farbe_219(zeile.locator("small")) == LEISE_219["hell"]
    oben, unten = await zeile.locator("b").bounding_box(), await zeile.locator("small").bounding_box()
    assert unten["y"] >= oben["y"] + oben["height"] - 1  # untereinander
    # THEN der Hauptknopf ordnet zu (#457), ohne Kasten bei einer einzigen Zahlung
    await expect(zahlung_kasten_171(seite)).to_have_count(0)
    await expect(knopf(seite, "Archivieren und zuordnen")).to_be_visible()
    assert await seite.evaluate(KEIN_SEITLICHES_ROLLEN)


async def test_219_ac8_schon_belegt_in_warnfarbe_ohne_kasten(anhaenge_seite):
    # GIVEN ein offener Anhang, dessen Dienst-Antwort konto: {"belegt": "rechnung-118.pdf"} trägt
    seite = await anhaenge_seite(_standard_167("scan-auftrag-118.pdf", "reiseunterlagen.pdf"),
                                 vorher=konto_aus_dem_dienst_219({"scan-auftrag-118.pdf": {"belegt": "rechnung-118.pdf"},
                                                                  "reiseunterlagen.pdf": {}}))
    # WHEN der Anhang gewählt ist
    await expect(seite.locator("#anhang h2")).to_have_text("Beispiel Werkstatt GmbH")
    zeile = konto_219(seite)
    # THEN „Schon belegt mit rechnung-118.pdf“ in Warnfarbe und die Folge; kein Kasten
    await expect(zeile).to_have_class(re.compile(r"\bwarn\b"))
    await expect(zeile.locator("b")).to_have_text("Schon belegt mit rechnung-118.pdf")
    await expect(zeile.locator("small")).to_have_text("wahrscheinlich doppelt")
    assert await farbe_219(zeile.locator("b")) == WARN_219["hell"]
    assert (await angaben_titel_219(seite))[:2] == ["Warum offen", "Zahlung im Konto"]
    await expect(zahlung_kasten_171(seite)).to_have_count(0)
    await expect(seite.get_by_text("Gehört zu einer Zahlung?", exact=True)).to_have_count(0)
    # THEN die Knöpfe bleiben wie bisher
    await expect(knopf(seite, "Archivieren")).to_be_visible()
    await expect(knopf(seite, "Weglassen")).to_be_visible()


async def test_219_ac9_keine_passende_noch_nicht_pruefbar_und_ohne_konto_keine_zeile(anhaenge_seite):
    # GIVEN je ein Anhang mit konto: {}, konto: {"bis": "2026-12-15"} und ohne konto
    seite = await anhaenge_seite(_standard_167("scan-auftrag-118.pdf", "reiseunterlagen.pdf", "vertrag-2027.pdf"),
                                 vorher=konto_aus_dem_dienst_219({"scan-auftrag-118.pdf": {},
                                                                  "reiseunterlagen.pdf": {"bis": "2026-12-15"},
                                                                  "vertrag-2027.pdf": None}))
    zeile = konto_219(seite)
    # WHEN der erste gewählt ist, THEN „Keine passende“ ohne zweite Zeile, ohne Farbe
    await expect(seite.locator("#anhang h2")).to_have_text("Beispiel Werkstatt GmbH")
    await expect(zeile).to_have_text("Keine passende")
    await expect(zeile.locator("small")).to_have_count(0)
    await expect(zeile).not_to_have_class(re.compile(r"\b(ok|warn|leer)\b"))
    assert (await angaben_titel_219(seite))[:2] == ["Warum offen", "Zahlung im Konto"]
    # WHEN der zweite gewählt wird, THEN „Noch nicht prüfbar“ mit „Konto reicht erst bis 15.12.“
    await anhang_zeile(seite, "Ihre Reiseunterlagen").click()
    await expect(seite.locator("#anhang h2")).to_have_text("Beispiel Bahn")
    await expect(zeile.locator("span")).to_have_text("Noch nicht prüfbar")
    await expect(zeile.locator("small")).to_have_text("Konto reicht erst bis 15.12.")
    await expect(zeile).not_to_have_class(re.compile(r"\b(ok|warn|leer)\b"))
    # WHEN der dritte gewählt wird, THEN fehlt die Zeile „Zahlung im Konto“
    await anhang_zeile(seite, "Vertrag und Konditionen 2027").click()
    await expect(seite.locator("#anhang h2")).to_have_text("Beispiel Software Ltd.")
    await expect(zeile).to_have_count(0)
    assert await angaben_titel_219(seite) == ["Warum offen", "Eingegangen", "Von", "Datei"]


async def test_219_ac10_nach_zuordnen_an_anderen_anhang_zeigt_die_zeile_den_fall_aus_konto(anhaenge_seite):
    # GIVEN zwei Anhänge, deren einzige passende offene Zahlung Z-AUS ist; konto beider ist {}
    seite = await anhaenge_seite(_standard_167("scan-auftrag-118.pdf", "reiseunterlagen.pdf"), zahlungen=zahlungen_219(),
                                 vorher=konto_aus_dem_dienst_219({"scan-auftrag-118.pdf": {}, "reiseunterlagen.pdf": {}},
                                                                 davor=vorbereiten_167()))
    await expect(seite.locator("#anhang h2")).to_have_text("Beispiel Werkstatt GmbH")
    zeile = konto_219(seite)
    await expect(zeile.locator("b")).to_have_text(f"Beispiel Werkstatt GmbH, 4,90 €, {kurz(tag_vor(30))}, ohne Beleg")
    # WHEN die Zahlung dem anderen Anhang zugeordnet wird
    await anhang_zeile(seite, "Ihre Reiseunterlagen").click()
    await expect(seite.locator("#anhang h2")).to_have_text("Beispiel Bahn")
    await expect(knopf(seite, "Archivieren und zuordnen")).to_be_visible()
    await knopf(seite, "Archivieren und zuordnen").click()
    await expect(seite.get_by_text("Beleg zugeordnet: reiseunterlagen.pdf", exact=True)).to_be_visible()
    # WHEN danach der erste Anhang gewählt wird
    await anhang_zeile(seite, "Ihr Auftrag 2026-118").click()
    await expect(seite.locator("#anhang h2")).to_have_text("Beispiel Werkstatt GmbH")
    # THEN zeigt die Zeile nicht mehr die Zahlung, sondern den Fall aus konto; der Kasten fehlt
    await expect(zeile).to_have_text("Keine passende")
    await expect(zeile).not_to_have_class(re.compile(r"\bok\b"))
    await expect(zeile.get_by_text(FOLGE_OFFEN_219)).to_have_count(0)
    await expect(zahlung_kasten_171(seite)).to_have_count(0)
    await expect(knopf(seite, "Archivieren")).to_be_visible()


@pytest.mark.parametrize("schema", ["hell", "dunkel"])
async def test_219_ac11_handy_zeile_ohne_rollen_und_abschneiden_hell_und_dunkel_lesbar(anhaenge_seite, schema):
    # GIVEN BuHa mit 390 px Breite und ein Anhang mit Fall 1
    seite = await anhaenge_seite(_standard_167("scan-auftrag-118.pdf", "reiseunterlagen.pdf"), zahlungen=zahlungen_219(),
                                 vorher=vorbereiten_167(), groesse=HANDY, schema=schema)
    # WHEN der Anhang angezeigt wird
    await anhang_zeile(seite, "Ihr Auftrag 2026-118").click()
    await expect(seite.locator("#anhang h2")).to_have_text("Beispiel Werkstatt GmbH")
    zeile = konto_219(seite)
    await expect(zeile.locator("b")).to_have_text(f"Beispiel Werkstatt GmbH, 4,90 €, {kurz(tag_vor(30))}, ohne Beleg")
    await expect(zeile.locator("small")).to_have_text(FOLGE_OFFEN_219)
    # THEN kein waagerechtes Rollen und kein abgeschnittener Text
    assert await seite.evaluate(KEIN_SEITLICHES_ROLLEN)
    lage = await zeile.evaluate("""d => { const r = d.getBoundingClientRect(), z = d.parentElement;
        const kinder = [...d.children].map(k => k.getBoundingClientRect());
        return {dd: d.scrollWidth <= d.clientWidth + 1, zeile: z.scrollWidth <= z.clientWidth + 1,
                innen: kinder.every(k => k.width > 0 && k.left >= r.left - 1 && k.right <= r.right + 1),
                rand: r.left >= 0 && r.right <= innerWidth,
                ellipse: [d, ...d.children].some(e => getComputedStyle(e).textOverflow === 'ellipsis')}; }""")
    assert lage == {"dd": True, "zeile": True, "innen": True, "rand": True, "ellipse": False}, lage
    # THEN hell und dunkel lesbar: Akzentfarbe des Schemas, Kontrast mindestens 4,5
    assert await farbe_219(zeile.locator("b")) == AKZENT[schema]
    for ort in (zeile.locator("b"), zeile.locator("small"), seite.locator("#anhangAngaben dt").nth(1)):
        assert await ort.evaluate(KONTRAST) >= 4.5, (schema, str(ort))


# --- #244: Eintrag „Ticket“ im Verlauf (Claude hat für einen fehlenden Abrufweg ein Ticket angelegt) ---

TICKET_244 = "Für Beispiel Bank fehlt BuHa noch ein Weg, Rechnungen abzuholen. Er ist vorgemerkt; der Beleg kommt nach dem Einbau von selbst."  # #401: ohne Nummer


async def ticket_244(seite):
    hinweis_ablegen_208(seite.m.bewegungen, "Z-AUS", OFFEN_208, regel=False)
    ergebnis_ablegen_208(seite.m.bewegungen, "Z-AUS", "ticket", TICKET_244,
                         {"aktion": "abrufweg", "anbieter": "Beispiel Bank", "von": "claude", "nummer": 301},
                         zeit="2026-12-20T08:05:00+00:00")


async def test_244_ticket_im_verlauf_als_claude_zeile_ohne_knoepfe(anhaenge_seite):
    seite = await anhaenge_seite([], zahlungen=zahlungen_beispiel(), vorher=ticket_244)
    zeile = hinweis_kasten(seite).locator("ol.hinweis-verlauf > li.claude")
    await expect(zeile).to_have_count(1)
    await expect(zeile.get_by_text("Claude · 20.12. 09:05", exact=True)).to_be_visible()  # #401: ohne „Ticket“
    await expect(zeile.get_by_text(TICKET_244, exact=True)).to_be_visible()
    await expect(zeile.locator("button")).to_have_count(0)
    await expect(hinweis_kasten(seite).get_by_text("Du · 20.12. 09:05")).to_have_count(0)


# --- #401: Ausweg statt weiterer Rückfrage: Claude-Zeile mit dem direkten Weg, keine Marke, Feld für einen neuen Hinweis ---

AUSWEG_401 = ("Mit deinen Angaben findet BuHa keinen passenden Beleg. Lade ihn direkt an dieser Zahlung über "
              "„Beleg nachreichen“ hoch oder entscheide unten selbst.")


async def ausweg_401(seite):
    hinweis_ablegen_208(seite.m.bewegungen, "Z-AUS", OFFEN_208, regel=False)
    ergebnis_ablegen_208(seite.m.bewegungen, "Z-AUS", "ausweg", AUSWEG_401, None, zeit="2026-12-20T08:05:00+00:00")


async def test_401_ausweg_im_verlauf_als_claude_zeile_ohne_marke_und_mit_feld_fuer_neuen_hinweis(anhaenge_seite):
    seite = await anhaenge_seite([], zahlungen=zahlungen_beispiel(), vorher=ausweg_401)
    kasten = hinweis_kasten(seite)
    zeile = kasten.locator("ol.hinweis-verlauf > li.claude")
    await expect(zeile).to_have_count(1)
    await expect(zeile.get_by_text("Claude · 20.12. 09:05", exact=True)).to_be_visible()
    await expect(zeile.get_by_text(AUSWEG_401, exact=True)).to_be_visible()
    await expect(zeile.locator("button")).to_have_count(0)
    await expect(seite.locator("#zhinweisMarke")).to_be_hidden()
    await expect(seite.locator("#zhinweisText")).to_have_attribute("placeholder", "Hinweis an Claude …")
    await expect(seite.locator("#zhinweisSenden")).to_have_text("Senden")

# ==== #251 Suche in „Aufgaben“ (docs/specs/fast/aufgaben-suche.md): ein Feld über der Reiterleiste, Suche im Browser ====

PLATZHALTER_251 = "Suchen: Name, Betreff, Zweck, Betrag"
HILFE_SUCHE_251 = "In die Suche (Belege, Aufgaben)"


def nichts_offenes_251(begriff):
    return f"Nichts Offenes zu ‚{begriff}‘."


def suchfeld_251(seite):
    return seite.locator("#anhaenge").get_by_placeholder(PLATZHALTER_251, exact=True)


def zahlungen_251():
    """Fünf erfundene offene Zahlungen, neueste zuerst; Beträge für die Betragsregel (119,00 / 1.119,00 / 119,50)."""
    from conftest import zahlung

    return [zahlung("Z-A", tag_vor(10), -11900, "Beispiel Druckerei GmbH", "Visitenkarten Dezember"),
            zahlung("Z-B", tag_vor(12), -111900, "Beispiel Möbelhaus KG", "Schreibtisch Eiche"),
            zahlung("Z-C", tag_vor(14), -11950, "Beispiel Druckerei GmbH", "Flyer Januar"),
            zahlung("Z-D", tag_vor(16), 250000, "Beispiel Kunde AG", "Rechnung 77 Dezember"),
            zahlung("Z-E", tag_vor(18), -4990, "Beispiel Werkstatt GmbH", "Reparatur Auftrag")]


def buchung_251(name, betrag, datum="2026-12-10"):
    return {"lieferant": {"name": name, "nummer": 70001}, "konto": {"name": "Erfundenes Konto"}, "stufe": "unsicher",
            "stufe_grund": "Erfundener Grund", "gruende": ["Erfundener Grund"], "datum": datum, "betrag": betrag,
            "dateiname": name.lower().replace(" ", "-") + ".pdf"}


GEBUCHT_251 = [dict(buchung_251(f"Beispiel Gebucht {i} GmbH", 2000 + i, f"2026-12-{20 - i:02d}"), stufe="sicher")
               for i in range(1, 7)] + [dict(buchung_251("Beispiel Archivgut GmbH", 777, "2026-12-01"), stufe="sicher")]
WEGGELASSEN_251 = [{"sha256": "e" * 64, "dateiname": "jahresgruss.jpg", "betreff": "Erfundene Jahresgrüße",
                    "von": "Beispiel Kartenverlag <karte@verlag.beispiel>"}]


def ergaenzen_251(weggelassen=WEGGELASSEN_251, buchungen=(buchung_251("Beispiel Hosting GmbH", 11900),),
                  gebucht=GEBUCHT_251):
    """Ergänzt die echte Antwort von /api/aufgaben um erfundene Weggelassene, Buchungen zum Prüfen und gebuchte."""
    async def vorher(seite):
        async def antwort(route):
            echt = await route.fetch()
            daten = await echt.json()
            daten.update(weggelassen=list(weggelassen), buchungen=list(buchungen), gebucht=list(gebucht))
            await route.fulfill(response=echt, json=daten)

        await seite.route("**/api/aufgaben", antwort)

    return vorher


async def seite_251(anhaenge_seite, **kw):
    seite = await anhaenge_seite(zahlungen=zahlungen_251(), vorher=ergaenzen_251(), **kw)
    await expect(anhang_zeilen(seite)).to_have_count(3)
    return seite


async def test_251_ac1_absender_und_gegenpartei_in_beiden_reitern(anhaenge_seite):
    seite = await seite_251(anhaenge_seite)
    feld = suchfeld_251(seite)
    await expect(feld).to_be_visible()
    await expect(feld).to_have_attribute("type", "search")
    f, leiste = [await o.bounding_box() for o in (feld, seite.locator("#anhaenge [role=tablist]"))]
    assert f["y"] + f["height"] <= leiste["y"] + 1  # über der Reiterleiste
    anhaenge, zahlungen = aufgaben_reiter(seite, "Anhänge"), aufgaben_reiter(seite, "Zahlungen")
    api = len([a for a in seite.anfragen if "/api/" in a])
    await feld.press_sequentially("werkstatt")
    await expect(anhang_zeilen(seite).locator(".txt b")).to_have_text(["Beispiel Werkstatt GmbH"])
    await expect(seite.locator("#anhangAnzahl")).to_have_text("1 Anhang")
    await expect(anhaenge).to_have_text(re.compile(r"^Anhänge\s*1$"))
    await expect(zahlungen).to_have_text(re.compile(r"^Zahlungen\s*1$"))
    await zahlungen.click()
    await expect(zahlung_zeilen(seite).locator(".txt b")).to_have_text(["Beispiel Werkstatt GmbH"])
    await expect(seite.locator("#zahlungAnzahl")).to_have_text("1 Zahlung")
    await expect(buchung_zeilen(seite)).to_have_count(0)
    # mehrere Wörter: alle müssen passen
    await feld.fill("druckerei januar")
    await expect(zahlung_zeilen(seite).locator(".txt span")).to_have_text(["Flyer Januar"])
    await expect(zahlungen).to_have_text(re.compile(r"^Zahlungen\s*1$"))
    await feld.fill("druckerei")
    await expect(zahlung_zeilen(seite)).to_have_count(2)
    await expect(seite.locator("#zahlungAnzahl")).to_have_text("2 Zahlungen")
    await expect(zahlungen).to_have_text(re.compile(r"^Zahlungen\s*2$"))
    await expect(anhaenge).to_have_text(re.compile(r"^Anhänge\s*0?$"))
    await feld.fill("werkstatt reparatur")
    await anhaenge.click()
    await expect(anhang_zeilen(seite)).to_have_count(0)
    await feld.fill("")
    await expect(anhang_zeilen(seite)).to_have_count(3)
    await expect(anhaenge).to_have_text(re.compile(r"^Anhänge\s*3$"))
    await expect(zahlungen).to_have_text(re.compile(r"^Zahlungen\s*5$"))
    assert len([a for a in seite.anfragen if "/api/" in a]) == api  # die Suche ruft den Dienst nicht


async def test_251_ac2_verwendungszweck_und_betrag(anhaenge_seite):
    seite = await seite_251(anhaenge_seite)
    await aufgaben_reiter(seite, "Zahlungen").click()
    feld, betraege = suchfeld_251(seite), zahlung_zeilen(seite).locator(".betrag")
    await feld.fill("visitenkarten")
    await expect(betraege).to_have_text(["−119,00 €"])
    await feld.fill("119")
    await expect(betraege).to_have_text(["−119,00 €"])  # nicht −1.119,00 € und nicht −119,50 €
    await expect(buchung_zeilen(seite).locator(".betrag")).to_have_text(["119,00 €"])  # die Buchung mit 119,00 €
    await feld.fill("119,00")
    await expect(betraege).to_have_text(["−119,00 €"])


async def test_251_ac2_betragsregel_randfaelle(anhaenge_seite):
    seite = await seite_251(anhaenge_seite)
    await aufgaben_reiter(seite, "Zahlungen").click()
    feld, betraege = suchfeld_251(seite), zahlung_zeilen(seite).locator(".betrag")
    for begriff, erwartet in [("119", ["−119,00 €"]), ("119,00", ["−119,00 €"]), ("119.5", ["−119,50 €"]),
                              ("119,50", ["−119,50 €"]), ("2500", ["+2.500,00 €"]),
                              ("januar 119.5", ["−119,50 €"]), ("januar 119", []), ("11", [])]:
        await feld.fill(begriff)
        if erwartet:
            await expect(betraege).to_have_text(erwartet)
        else:
            await expect(zahlung_zeilen(seite)).to_have_count(0)
        assert "−1.119,00 €" not in await betraege.all_text_contents(), begriff
    await feld.fill("")
    await expect(zahlung_zeilen(seite)).to_have_count(5)


async def test_251_ac3_nichts_offenes_zum_begriff(anhaenge_seite):
    seite = await seite_251(anhaenge_seite)
    feld, liste = suchfeld_251(seite), seite.locator("#anhangListe")
    satz = liste.get_by_text(nichts_offenes_251("eiche"), exact=True)
    await feld.fill("eiche")  # trifft nur eine Zahlung, im Reiter „Anhänge“ nichts
    await expect(satz).to_be_visible()
    await expect(anhang_zeilen(seite)).to_have_count(0)
    await aufgaben_reiter(seite, "Zahlungen").click()  # dort ist eine offene Zahlung: kein Satz
    await expect(zahlung_zeilen(seite).locator(".txt span")).to_have_text(["Schreibtisch Eiche"])
    await expect(liste.get_by_text("Nichts Offenes zu", exact=False)).to_have_count(0)
    await aufgaben_reiter(seite, "Anhänge").click()
    await expect(satz).to_be_visible()
    await feld.fill("bahn")
    await expect(anhang_zeilen(seite)).to_have_count(1)
    await expect(liste.get_by_text("Nichts Offenes zu", exact=False)).to_have_count(0)
    await feld.fill("eiche")
    await expect(satz).to_be_visible()
    await feld.fill("")
    await expect(anhang_zeilen(seite)).to_have_count(3)
    await expect(liste.get_by_text("Nichts Offenes zu", exact=False)).to_have_count(0)


async def test_251_ac4_treffer_unter_weggelassen_und_gebucht_bleiben(anhaenge_seite):
    seite = await seite_251(anhaenge_seite)
    feld, liste = suchfeld_251(seite), seite.locator("#anhangListe")
    weg = seite.locator("#weggelassenZeilen .zeile")
    await feld.fill("kartenverlag")
    await expect(liste.get_by_text(nichts_offenes_251("kartenverlag"), exact=True)).to_be_visible()
    await expect(anhang_zeilen(seite)).to_have_count(0)
    await expect(weg).to_have_count(1)
    await expect(weg.first).to_be_visible()
    await expect(weg.first).to_contain_text("Beispiel Kartenverlag")
    # Gebucht: ohne Suche liegt „Archivgut“ hinter „Alle anzeigen“
    await feld.fill("")
    await aufgaben_reiter(seite, "Zahlungen").click()
    await expect(gebucht_zeilen(seite)).to_have_count(5)
    await expect(seite.locator("#gebuchtAlle")).to_be_visible()
    await expect(gebucht_zeilen(seite).filter(has_text="Beispiel Archivgut GmbH")).to_have_count(0)
    await feld.fill("archivgut")
    await expect(liste.get_by_text(nichts_offenes_251("archivgut"), exact=True)).to_be_visible()
    await expect(zahlung_zeilen(seite)).to_have_count(0)
    await expect(buchung_zeilen(seite)).to_have_count(0)
    await expect(gebucht_zeilen(seite).locator(".txt b")).to_have_text(["Beispiel Archivgut GmbH"])
    await expect(gebucht_zeilen(seite).first).to_be_visible()
    await expect(seite.locator("#gebuchtAlle")).to_be_hidden()
    await feld.fill("gebucht")  # sechs Treffer: alle, nicht nur die neuesten fünf
    await expect(gebucht_zeilen(seite)).to_have_count(6)
    await expect(seite.locator("#gebuchtAlle")).to_be_hidden()


async def test_251_ac5_ausgeblendete_wahl_springt_auf_den_ersten_treffer(anhaenge_seite):
    seite = await seite_251(anhaenge_seite)
    feld = suchfeld_251(seite)
    await anhang_zeile(seite, "Beispiel Bahn").click()
    await expect(seite.locator("#anhang h2")).to_have_text("Beispiel Bahn")
    await feld.fill("ihr auftrag")  # nur der Anhang der Werkstatt
    await expect(anhang_zeilen(seite)).to_have_count(1)
    await expect(anhang_zeile(seite, "Beispiel Werkstatt GmbH")).to_have_class(GEWAEHLT)
    await expect(seite.locator("#anhang h2")).to_have_text("Beispiel Werkstatt GmbH")
    await feld.fill("kartenverlag")  # nur ein Weggelassener: kein offener Anhang im Reiter
    await expect(anhang_zeilen(seite)).to_have_count(0)
    await expect(seite.locator("#anhang")).to_be_hidden()
    await expect(seite.locator("#zahlung")).to_be_hidden()
    await feld.fill("")
    await aufgaben_reiter(seite, "Zahlungen").click()
    await zahlung_zeilen(seite).filter(has_text="Schreibtisch Eiche").click()
    await expect(seite.locator("#zahlung h2")).to_have_text("−1.119,00 €")
    await feld.fill("druckerei")
    await expect(zahlung_zeilen(seite).first).to_have_class(GEWAEHLT)
    await expect(seite.locator("#zahlung h2")).to_have_text("−119,00 €")


async def test_251_ac6_schraegstrich_esc_pfeile_und_tab(anhaenge_seite):
    seite = await seite_251(anhaenge_seite)
    feld, zahlungen = suchfeld_251(seite), aufgaben_reiter(seite, "Zahlungen")
    await zahlungen.click()
    await expect(seite.locator("#zahlung h2")).to_have_text("−119,00 €")
    await seite.locator("#zahlung h2").click()  # Fokus aus der Reiterleiste, in kein Eingabefeld
    await seite.keyboard.press("/")
    await expect(feld).to_be_focused()
    await expect(feld).to_have_value("")  # der Schrägstrich landet nicht im Feld
    await seite.keyboard.type("druckerei")
    await expect(zahlung_zeilen(seite)).to_have_count(2)
    await seite.keyboard.press("Escape")
    await expect(feld).not_to_be_focused()
    await expect(feld).to_have_value("druckerei")
    titel = seite.locator("#zahlung h2")
    for taste, betrag in [("ArrowDown", "−119,50 €"), ("ArrowDown", "−119,50 €"), ("ArrowUp", "−119,00 €")]:
        await seite.keyboard.press(taste)
        await expect(titel).to_have_text(betrag)  # die ausgeblendete −1.119,00 € dazwischen wird übersprungen
    await expect(zahlung_zeilen(seite).filter(has_text="Visitenkarten Dezember")).to_have_class(GEWAEHLT)
    # Tab im Feld: normales Weiterspringen, kein Reiterwechsel
    await seite.keyboard.press("/")
    await expect(feld).to_be_focused()
    await seite.keyboard.press("Tab")
    await expect(feld).not_to_be_focused()
    await expect(zahlungen).to_have_attribute("aria-selected", "true")
    await expect(aufgaben_reiter(seite, "Anhänge")).to_have_attribute("aria-selected", "false")


async def test_251_ac7_suche_bleibt_beim_neuladen_und_leert_sich_beim_seitenwechsel(anhaenge_seite):
    seite = await anhaenge_seite()  # ohne Zahlungen: der Knopf heißt dann „Archivieren“ (#171)
    await expect(anhang_zeilen(seite)).to_have_count(3)
    feld = suchfeld_251(seite)
    await feld.fill("ihr")  # Werkstatt („Ihr Auftrag“) und Bahn („Ihre Reiseunterlagen“), nicht Software
    await expect(anhang_zeilen(seite).locator(".txt b")).to_have_text(["Beispiel Werkstatt GmbH", "Beispiel Bahn"])
    await knopf(seite, "Archivieren").click()  # die Liste wird danach neu aufgebaut (ohne neuen Abruf, #13)
    await expect(seite.get_by_text("Archiviert: scan-auftrag-118.pdf")).to_be_visible()
    await expect(anhang_zeilen(seite).locator(".txt b")).to_have_text(["Beispiel Bahn"])
    await expect(feld).to_have_value("ihr")
    await seite.locator("#nav").get_by_role("link", name="Belege").click()
    await expect(seite.locator("#belegListe .zeile")).to_have_count(1)
    await seite.locator("#nav").get_by_role("link", name="Aufgaben").click()
    await expect(anhang_zeilen(seite)).to_have_count(2)
    await expect(feld).to_have_value("")


async def test_251_ac8_schmal_suche_und_zurueck(anhaenge_seite):
    seite = await seite_251(anhaenge_seite, groesse=HANDY)
    feld, liste, detail = suchfeld_251(seite), seite.locator("#anhangListe"), seite.locator("#anhang")
    await expect(feld).to_be_visible()
    await expect(detail).to_be_hidden()
    await feld.fill("bahn")
    await expect(anhang_zeilen(seite).locator(".txt b")).to_have_text(["Beispiel Bahn"])
    assert await seite.evaluate(KEIN_SEITLICHES_ROLLEN)
    await anhang_zeile(seite, "Beispiel Bahn").click()
    await expect(detail.locator("h2")).to_have_text("Beispiel Bahn")
    await expect(liste).to_be_hidden()
    await detail.get_by_role("button", name="Zurück zur Liste").click()
    await expect(liste).to_be_visible()
    await expect(detail).to_be_hidden()
    await expect(feld).to_have_value("bahn")
    await expect(anhang_zeilen(seite)).to_have_count(1)
    await aufgaben_reiter(seite, "Zahlungen").click()
    await feld.fill("druckerei")
    await expect(zahlung_zeilen(seite)).to_have_count(2)
    await zahlung_zeilen(seite).nth(1).click()
    await expect(seite.locator("#zahlung h2")).to_have_text("−119,50 €")
    await seite.locator("#zahlung").get_by_role("button", name="Zurück zur Liste").click()
    await expect(zahlung_zeilen(seite)).to_have_count(2)
    await expect(feld).to_be_visible()
    assert await seite.evaluate(KEIN_SEITLICHES_ROLLEN)


async def test_251_ac9_uebersicht_der_kuerzel_nennt_beide_suchen(anhaenge_seite):
    from belege import texte_de

    assert texte_de.TEXTE["hilfe.suche"] == HILFE_SUCHE_251
    seite = await anhaenge_seite()
    await expect(anhang_zeilen(seite)).to_have_count(3)
    dialog = await hilfe_oeffnen(seite)
    zeile = dialog.locator("li").filter(has_text=HILFE_SUCHE_251)
    await expect(zeile).to_have_count(1)
    await expect(zeile).to_contain_text("/")

# ---- #238: Änderungsnotizen in der Karte „Neue Version“ (docs/specs/fast/aenderungsnotizen.md) -------------------------
# Die Notizen der wartenden Fassung kommen aus deren Vorrat; der Merker je Gerät liegt in localStorage. Alle Notizen hier
# sind erfunden (`notizen_238`), nur Notiz 1 ist die echte aus dem Katalog.

MERKER_238 = "buha-notiz-gesehen"


@pytest.fixture(autouse=True)
def nur_notiz_eins(request, monkeypatch):
    """Die Prüfungen zu #238 erfinden die Notizen ab Nummer 2 selbst: Der Katalog endet für sie bei Notiz 1, auch wenn
    spätere Auslieferungen eigene Notizen mitbringen."""
    if request.node.name.startswith("test_238_"):
        texte = {k: v for k, v in texte_de.TEXTE.items() if not re.match(r"notiz\.([2-9]|\d\d)", k)}
        monkeypatch.setattr(texte_de, "TEXTE", texte)

MERKER_LESEN_238 = f"localStorage.getItem('{MERKER_238}')"
STANDARD_238 = "Kleine Fehlerbehebungen und Verbesserungen."


def satz_238(n):
    return f"Beispiel: Neuerung Nummer {n}."


def punkt_238(n, k):
    return f"Beispiel: Einzelheit {k} zu Neuerung {n}."


def notizen_238(von, bis, punkte=0):
    """Erfundene Notizen von..bis, je mit `punkte` Einzelheiten."""
    texte = {}
    for n in range(von, bis + 1):
        texte[f"notiz.{n}.satz"] = satz_238(n)
        texte.update({f"notiz.{n}.punkt.{k}": punkt_238(n, k) for k in range(1, punkte + 1)})
    return texte


async def merker_abwarten_238(seite, wert, sekunden=5):
    for _ in range(sekunden * 10):
        if await seite.evaluate(MERKER_LESEN_238) == wert:
            return
        await asyncio.sleep(0.1)
    assert await seite.evaluate(MERKER_LESEN_238) == wert


async def merker_238(seite, wert):
    await seite.evaluate("([k, w]) => localStorage.setItem(k, w)", [MERKER_238, wert])


async def wartende_karte_238(seite, ausliefern, wort, notizen):
    """Merker 1, dann eine neue Fassung mit `notizen` ausliefern; gibt die sichtbare Karte zurück."""
    await merker_238(seite, "1")
    ausliefern(wort, notizen=notizen)
    await seite.evaluate(NACHSEHEN)
    karte = seite.locator("#neu")
    await expect(karte).to_be_visible(timeout=15000)
    return karte


async def karte_lesbar_238(seite):
    """AC-10: jede Schrift der Karte mit mindestens 4,5 : 1 in hell und dunkel; Karte unten mittig wie #27 AC-12."""
    karte = seite.locator("#neu")
    for schema in ("hell", "dunkel"):
        await seite.emulate_media(color_scheme="light" if schema == "hell" else "dark")
        orte = karte.locator("strong, p, li, button")
        geprueft = 0
        for i in range(await orte.count()):
            ort = orte.nth(i)
            if await ort.is_visible():
                assert await ort.evaluate(KONTRAST) >= 4.5, (schema, await ort.inner_text())
                geprueft += 1
        assert geprueft >= 3, schema
    breite, hoehe = seite.viewport_size["width"], seite.viewport_size["height"]
    kasten = await karte.bounding_box()
    assert abs(kasten["x"] - (breite - kasten["x"] - kasten["width"])) <= 1  # mittig
    nav = await seite.locator("#nav").bounding_box()
    assert abs(hoehe - (kasten["y"] + kasten["height"]) - 96) <= 1 and kasten["y"] + kasten["height"] <= nav["y"]
    assert kasten["width"] <= min(breite - 32, 26 * 16) + 0.5
    assert await karte.evaluate("k => getComputedStyle(k).position") == "fixed"
    assert await seite.evaluate("document.scrollingElement.scrollWidth <= innerWidth")


async def ohne_helfer_238(aiohttp_server, aiohttp_unused_port, browser, buha):
    """Angemeldete Seite ohne Helfer (Service Worker gesperrt): Die Texte kommen immer frisch vom Dienst."""
    server, adresse = await dienst_starten(aiohttp_server, aiohttp_unused_port, buha)
    kontext = await browser.new_context(viewport={"width": HANDY[0], "height": HANDY[1]}, locale="de-DE",
                                        service_workers="block")
    await buha.anmelden_im_browser(kontext, adresse)
    seite = await kontext.new_page()
    await seite.goto(adresse + "/")
    await expect(seite.locator("#leer strong")).to_have_text("Alles erledigt")
    return kontext, seite


async def test_238_ac3_karte_zeigt_notiz_der_wartenden_fassung(versionen):
    seite, ausliefern = versionen
    karte = await wartende_karte_238(seite, ausliefern, "zwei", notizen_238(2, 2, punkte=2))
    await expect(seite.locator("#neuTitel")).to_have_text("Neue Version verfügbar")
    await expect(seite.locator("#neuSatz")).to_have_text(f"{versionswort.name(stand_von('zwei'))} · BuHa lädt dabei einmal neu.")
    await expect(karte.get_by_text(satz_238(2), exact=True)).to_be_visible()
    await expect(karte.get_by_text(texte_de.TEXTE["notiz.1.satz"], exact=True)).to_have_count(0)
    await expect(karte.locator("button")).to_have_text(["Mehr erfahren", "Später", "Aktualisieren"])
    # Aus dem Vorrat der wartenden Fassung: Über fetch bekäme die Seite die Texte der laufenden, ohne Notiz 2.
    assert await seite.evaluate("fetch('/api/texte/de').then(r => r.json()).then(t => t['notiz.2.satz'] ?? null)") is None
    assert await seite.evaluate(MERKER_LESEN_238) == "1"


async def test_238_ac4_mehr_erfahren_klappt_die_punkte_auf_und_zu(versionen):
    seite, ausliefern = versionen
    karte = await wartende_karte_238(seite, ausliefern, "zwei", notizen_238(2, 2, punkte=2))
    mehr = seite.locator("#neuMehr")
    await expect(mehr).to_have_text("Mehr erfahren")
    await expect(mehr).to_have_attribute("aria-expanded", "false")
    punkte = [karte.get_by_text(punkt_238(2, k), exact=True) for k in (1, 2)]
    for punkt in punkte:
        await expect(punkt).to_be_hidden()
    await mehr.click()
    await expect(mehr).to_have_text("Weniger")
    await expect(mehr).to_have_attribute("aria-expanded", "true")
    for punkt in punkte:
        await expect(punkt).to_be_visible()
    await expect(karte.get_by_text(satz_238(2), exact=True)).to_be_visible()
    await mehr.click()
    await expect(mehr).to_have_text("Mehr erfahren")
    await expect(mehr).to_have_attribute("aria-expanded", "false")
    for punkt in punkte:
        await expect(punkt).to_be_hidden()


async def test_238_ac4b_aufgeklappt_bleibt_nach_klick_auf_die_seite(versionen):
    seite, ausliefern = versionen
    karte = await wartende_karte_238(seite, ausliefern, "zwei", notizen_238(2, 2, punkte=2))
    mehr = seite.locator("#neuMehr")
    await mehr.click()
    await expect(mehr).to_have_text("Weniger")
    await seite.mouse.click(5, 5)  # irgendwo ausserhalb der Karte
    await seite.wait_for_timeout(500)
    await expect(mehr).to_have_text("Weniger")
    await expect(karte.get_by_text(punkt_238(2, 1), exact=True)).to_be_visible()


async def test_238_ac5_mehrere_notizen_neueste_zuerst(versionen):
    seite, ausliefern = versionen
    karte = await wartende_karte_238(seite, ausliefern, "sieben", notizen_238(2, 7, punkte=1))
    await expect(karte.get_by_text("6 Aktualisierungen auf einmal:", exact=True)).to_be_visible()
    await expect(karte.locator("#neuNotizen li:visible")).to_have_text([satz_238(n) for n in (7, 6, 5, 4)])
    await expect(karte.get_by_text("und 2 weitere.", exact=True)).to_be_visible()
    mehr = seite.locator("#neuMehr")
    await mehr.click()
    await expect(mehr).to_have_text("Weniger")
    sichtbar = await karte.locator("#neuNotizen").inner_text()
    stellen = [sichtbar.find(satz_238(n)) for n in (7, 6, 5, 4, 3, 2)]
    assert -1 not in stellen and stellen == sorted(stellen), sichtbar  # alle sechs, neueste zuerst
    for n in range(2, 8):
        assert punkt_238(n, 1) in sichtbar, n


async def test_238_ac6_ohne_neue_notiz_standardsatz_ohne_mehr(versionen):
    seite, ausliefern = versionen
    await merker_238(seite, "1")
    ausliefern("eins")  # die neue Fassung bringt keine Notiz über dem Merker
    await seite.evaluate(NACHSEHEN)
    karte = seite.locator("#neu")
    await expect(karte).to_be_visible(timeout=15000)
    await expect(karte.get_by_text(STANDARD_238, exact=True)).to_be_visible()
    await expect(seite.locator("#neuMehr")).to_have_count(0)
    await expect(karte.locator("button")).to_have_text(["Später", "Aktualisieren"])


async def test_238_ac6_vorrat_ohne_texte_standardsatz(versionen):
    seite, ausliefern = versionen
    karte = await wartende_karte_238(seite, ausliefern, "zwei", notizen_238(2, 2, punkte=2))
    await expect(karte.get_by_text(satz_238(2), exact=True)).to_be_visible()
    # Der Vorrat der wartenden Fassung verliert ihre Texte; beim nächsten Zeigen gelten keine Notizen.
    await seite.evaluate("n => caches.open(n).then(c => c.delete('/api/texte/de'))", "buha-" + stand_von("zwei"))
    await seite.locator("#neuSpaeter").click()
    await expect(karte).to_be_hidden()
    await seite.evaluate(ZURUECK)
    await expect(karte).to_be_visible(timeout=15000)
    await expect(karte.get_by_text(STANDARD_238, exact=True)).to_be_visible()
    await expect(karte.get_by_text(satz_238(2), exact=True)).to_have_count(0)
    await expect(seite.locator("#neuMehr")).to_have_count(0)


async def test_238_ac7_aktualisieren_setzt_merker_ohne_karte_danach(versionen):
    seite, ausliefern = versionen
    karte = await wartende_karte_238(seite, ausliefern, "zwei", notizen_238(2, 2, punkte=2))
    await expect(karte.get_by_text(satz_238(2), exact=True)).to_be_visible()
    async with seite.expect_navigation():
        await seite.locator("#neuLaden").click()
    await expect(seite.locator("#leer strong")).to_have_text("Alles erledigt")
    await helfer_bereit(seite)
    await seite.wait_for_timeout(4500)  # auch die Rückfallzeit lädt nicht noch einmal, und keine Karte „Aktualisiert“
    assert len(seite.ladungen) == 2
    assert await seite.evaluate(FRAGE_HELFER, "laeuft") == stand_von("zwei")
    assert await seite.evaluate(MERKER_LESEN_238) == "2"
    await expect(karte).to_be_hidden()


async def test_238_ac8_karte_aktualisiert_nach_start_ohne_tipp(aiohttp_server, aiohttp_unused_port, browser, buha,
                                                                monkeypatch):
    kontext, seite = await ohne_helfer_238(aiohttp_server, aiohttp_unused_port, browser, buha)
    karte = seite.locator("#neu")
    await merker_abwarten_238(seite, "1")  # neues Gerät: Merker auf die eigene höchste Notiz, keine Karte
    await expect(karte).to_be_hidden()
    monkeypatch.setattr(texte_de, "TEXTE", {**texte_de.TEXTE, **notizen_238(2, 3)})  # die Fassung kam ohne Tipp
    await seite.reload()
    await expect(seite.locator("#leer strong")).to_have_text("Alles erledigt")
    await expect(karte).to_be_visible(timeout=15000)
    await expect(seite.locator("#neuTitel")).to_have_text("Aktualisiert")
    await expect(seite.locator("#neuSatz")).to_have_text(f"Du benutzt jetzt die Version „{versionswort.name(dienst.STAND_DER_APP)}“.")
    await expect(karte.get_by_text("2 Aktualisierungen auf einmal:", exact=True)).to_be_visible()
    await expect(karte.locator("#neuNotizen li:visible")).to_have_text([satz_238(3), satz_238(2)])
    await expect(karte.locator("button")).to_have_text(["OK"])
    assert await seite.evaluate(MERKER_LESEN_238) == "3"
    await karte.get_by_role("button", name="OK").click()
    await expect(karte).to_be_hidden()
    await seite.reload()
    await expect(seite.locator("#leer strong")).to_have_text("Alles erledigt")
    await seite.wait_for_timeout(1500)
    await expect(karte).to_be_hidden()
    await kontext.close()


async def test_238_ac9_ohne_merker_mit_helfer_einmal_aktualisiert(versionen):
    seite, _ = versionen
    await seite.evaluate(f"localStorage.removeItem('{MERKER_238}')")
    await seite.reload()  # der Helfer steuert die Seite schon: die App lief hier, nur der Merker fehlt
    await expect(seite.locator("#leer strong")).to_have_text("Alles erledigt")
    karte = seite.locator("#neu")
    await expect(karte).to_be_visible(timeout=15000)
    await expect(seite.locator("#neuTitel")).to_have_text("Aktualisiert")
    await expect(karte.get_by_text(texte_de.TEXTE["notiz.1.satz"], exact=True)).to_be_visible()
    await expect(karte.locator("button")).to_have_text(["Mehr erfahren", "OK"])
    await seite.locator("#neuMehr").click()
    for k in (1, 2, 3):
        await expect(karte.get_by_text(texte_de.TEXTE[f"notiz.1.punkt.{k}"], exact=True)).to_be_visible()
    assert await seite.evaluate(MERKER_LESEN_238) == "1"
    await seite.reload()
    await expect(seite.locator("#leer strong")).to_have_text("Alles erledigt")
    await seite.wait_for_timeout(1500)
    await expect(karte).to_be_hidden()


async def test_238_ac10_karte_vorher_lesbar_und_unten_mittig(versionen):
    seite, ausliefern = versionen
    karte = await wartende_karte_238(seite, ausliefern, "zwei", notizen_238(2, 2, punkte=2))
    await seite.locator("#neuMehr").click()
    await expect(karte.get_by_text(punkt_238(2, 2), exact=True)).to_be_visible()
    await karte_lesbar_238(seite)


async def test_238_ac10_karte_aktualisiert_lesbar_und_unten_mittig(aiohttp_server, aiohttp_unused_port, browser, buha,
                                                                    monkeypatch):
    kontext, seite = await ohne_helfer_238(aiohttp_server, aiohttp_unused_port, browser, buha)
    monkeypatch.setattr(texte_de, "TEXTE", {**texte_de.TEXTE, **notizen_238(2, 3, punkte=1)})
    await seite.reload()
    karte = seite.locator("#neu")
    await expect(seite.locator("#neuTitel")).to_have_text("Aktualisiert", timeout=15000)
    await expect(seite.locator("#neuSatz")).to_be_visible()
    await seite.locator("#neuMehr").click()
    await expect(karte.get_by_text(punkt_238(3, 1), exact=True)).to_be_visible()
    await karte_lesbar_238(seite)
    await kontext.close()


async def test_238_karte_aktualisiert_weg_beim_abmelden_merker_bleibt(aiohttp_server, aiohttp_unused_port, browser,
                                                                     buha, monkeypatch):
    """Spec #238, Klarstellung „Anmeldeseite“: Wechselt die Ansicht zur Anmeldung, verschwindet eine offene Karte
    „Aktualisiert“; der Merker bleibt."""
    kontext, seite = await ohne_helfer_238(aiohttp_server, aiohttp_unused_port, browser, buha)
    await merker_abwarten_238(seite, "1")
    monkeypatch.setattr(texte_de, "TEXTE", {**texte_de.TEXTE, **notizen_238(2, 3)})
    await seite.reload()
    karte = seite.locator("#neu")
    await expect(karte).to_be_visible(timeout=15000)
    await expect(seite.locator("#neuTitel")).to_have_text("Aktualisiert")
    await merker_abwarten_238(seite, "3")
    await abmelden_waehlen(seite)  # #266: über das Konto-Menü
    await expect(seite.locator("h1")).to_have_text("Anmelden")
    await expect(karte).to_be_hidden()
    assert await seite.evaluate(MERKER_LESEN_238) == "3"
    await kontext.close()


def test_238_ac10_app_js_ohne_neue_wortlaute():
    quelle = (dienst.WEB / "app.js").read_text(encoding="utf-8")
    for wort in ("Mehr erfahren", "Kleine Fehlerbehebungen", "Aktualisierungen auf einmal", "weitere.", "Du benutzt jetzt",
                 "Bei einer neuen Version", "Vor dem Aktualisieren", "Nach dem Aktualisieren", "Jede Version hat"):
        assert wort not in quelle, wort
    for wort in ("Weniger", "Aktualisiert", "OK"):
        assert not any(q + wort + q in quelle for q in "'\"`"), wort


async def test_238_ac11_notizen_seit_liefert_neueste_zuerst(buehne):
    seite = await buehne()
    await expect(seite.locator("#leer strong")).to_have_text("Alles erledigt")
    texte = {"notiz.1.satz": "Beispiel: erste.", "notiz.1.punkt.1": "Beispiel: eins-a.", "notiz.2.satz": "Beispiel: zweite.",
             "notiz.3.satz": "Beispiel: dritte.", "notiz.3.punkt.1": "Beispiel: drei-a.", "notiz.3.punkt.2": "Beispiel: drei-b.",
             "notiz.mehr": "Mehr erfahren", "app.name": "BuHa"}
    alle, eine = await seite.evaluate("t => [notizenSeit(t, 0, 3), notizenSeit(t, 1, 2)]", texte)
    assert alle == [{"nummer": 3, "satz": "Beispiel: dritte.", "punkte": ["Beispiel: drei-a.", "Beispiel: drei-b."]},
                    {"nummer": 2, "satz": "Beispiel: zweite.", "punkte": []},
                    {"nummer": 1, "satz": "Beispiel: erste.", "punkte": ["Beispiel: eins-a."]}]
    assert eine == [{"nummer": 2, "satz": "Beispiel: zweite.", "punkte": []}]


# ---- #239: Zeitgrenze für Anfragen (Vorbild Kotoba #72) -------------------------------------------------------------

@pytest.fixture
def haengen(monkeypatch):
    """Schlüssel: Ende des Pfads; Wert: "kopf" (Antwort kommt nie) oder "halb" (Kopf und halber Körper, dann Stillstand).
    Der Dienst hängt dann dort, wie bei schwachem Netz im Tunnel. Vor `buehne`/`anhaenge_seite` anfordern."""
    from aiohttp import web

    pfade = {}
    echt = dienst.app_bauen

    def bauen(*args, **kwargs):
        app = echt(*args, **kwargs)

        @web.middleware
        async def stocken(anfrage, handler):
            wie = next((w for p, w in pfade.items() if anfrage.path.endswith(p)), None)
            if wie is None:
                return await handler(anfrage)
            if wie == "kopf":
                antwort = None
            else:
                antwort = web.StreamResponse(headers={"Content-Type": "application/json", "Content-Length": "1000"})
                await antwort.prepare(anfrage)
                await antwort.write(b'{"stapel": [')
            for _ in range(600):  # höchstens 30 s; der Browser bricht vorher ab und schließt die Verbindung
                if anfrage.transport is None or anfrage.transport.is_closing():
                    break
                await asyncio.sleep(0.05)
            return antwort if antwort is not None else web.Response(status=499)

        app.middlewares.append(stocken)
        return app

    monkeypatch.setattr(dienst, "app_bauen", bauen)
    return pfade


async def _uhr(seite):
    await seite.clock.install()  # die Zeit läuft weiter, lässt sich aber vorstellen


async def _anfrage_da(seite, ende):
    for _ in range(200):
        if any(a.split("?")[0].endswith(ende) for a in seite.anfragen):
            return
        await asyncio.sleep(0.05)
    raise AssertionError(f"Anfrage {ende} kam nie")


@pytest.mark.parametrize("wie", ["kopf", "halb"])
async def test_239_ac1_haengende_aufgabenliste_endet_nach_zehn_sekunden_mit_nochmal(haengen, buehne, wie):
    haengen["/api/aufgaben"] = wie
    seite = await buehne(vorher=_uhr)
    await _anfrage_da(seite, "/api/aufgaben")
    await seite.clock.fast_forward(9000)
    await expect(seite.locator("#fehler")).to_be_hidden()  # vor der Grenze wird gewartet
    await seite.clock.fast_forward(1500)
    await expect(seite.locator("#fehler")).to_be_visible()
    await expect(seite.locator("#fehler span")).to_have_text(KEIN_NETZ)
    knopf = seite.get_by_role("button", name="Erneut versuchen")
    await expect(knopf).to_be_visible()
    haengen.clear()  # der Dienst antwortet wieder
    await knopf.click()
    await expect(seite.locator("#leer strong")).to_have_text("Alles erledigt")


@pytest.mark.parametrize("wie", ["kopf", "halb"])
async def test_239_ac2_haengende_entscheidung_meldet_keine_verbindung_mit_nochmal(haengen, anhaenge_seite, wie):
    haengen["/weglassen"] = wie
    seite = await anhaenge_seite(vorher=_uhr)
    await expect(anhang_zeilen(seite)).to_have_count(3)
    await knopf(seite, "Weglassen").click()
    await _anfrage_da(seite, "/weglassen")
    await seite.clock.fast_forward(9000)
    await expect(seite.locator("#anhangMeldung")).to_be_hidden()
    await seite.clock.fast_forward(1500)
    await expect(seite.locator("#anhangMeldungText")).to_have_text("Keine Verbindung.")
    await expect(seite.locator("#anhangNochmal")).to_be_visible()
    await expect(knopf(seite, "Weglassen")).to_be_enabled()  # die Knöpfe sind wieder frei
    haengen.clear()
    await seite.locator("#anhangNochmal").click()
    await expect(anhang_zeilen(seite)).to_have_count(2)


async def test_239_ac3_der_upload_darf_laenger_dauern_als_zehn_sekunden(haengen, anhaenge_seite):
    haengen["/beleg"] = "kopf"
    seite = await anhaenge_seite([], zahlungen=zahlungen_beispiel(), vorher=_uhr)
    await zahlung_waehlen(seite, 0)
    await datei_waehlen(seite)
    await ablegen_knopf(seite).click()
    await _anfrage_da(seite, "/beleg")
    await seite.clock.fast_forward(30000)
    await expect(ablegen_knopf(seite)).to_be_disabled()  # läuft noch
    await expect(seite.locator("#zahlung").get_by_text("Keine Verbindung.", exact=True)).to_be_hidden()
    await seite.clock.fast_forward(100000)  # nach der längeren Grenze (120 s) ist Schluss
    await expect(seite.locator("#zahlung").get_by_text("Keine Verbindung.", exact=True)).to_be_visible()
    await expect(ablegen_knopf(seite)).to_be_enabled()


# ---- #236: Versionswort ---------------------------------------------------------------------------------------------
# Seit #266 steht das Wort im Kopf des Konto-Menüs (nicht mehr im Tastenkürzel-Blatt).

async def test_versionswort_blatt_zeigt_laufende_fassung(buehne):
    seite = await buehne()
    await expect(seite.locator("#leer strong")).to_have_text("Alles erledigt")
    await helfer_bereit(seite)
    wort = versionswort.name(dienst.STAND_DER_APP)
    menue = await konto_oeffnen(seite)
    await expect(menue.get_by_text(wort, exact=True)).to_be_visible()
    assert int(await menue.get_by_text(wort, exact=True).evaluate("e => getComputedStyle(e).fontWeight")) >= 600
    await expect(menue.get_by_text(VERSION_ZEILE, exact=True)).to_be_visible()
    assert not re.search(r"\d{4}|\d{1,2}\.\d{1,2}\.", await menue.inner_text())  # kein Datum


async def test_versionswort_hinweis_zeigt_neue_fassung(versionen):
    seite, ausliefern = versionen
    alt = versionswort.name(dienst.STAND_DER_APP)
    ausliefern("eins")
    neu = versionswort.name(stand_von("eins"))
    assert alt != neu
    await seite.evaluate(NACHSEHEN)
    await expect(seite.locator("#neu")).to_be_visible(timeout=15000)
    await expect(seite.locator("#neuTitel")).to_have_text("Neue Version verfügbar")
    await expect(seite.locator("#neuSatz")).to_have_text(f"{neu} · BuHa lädt dabei einmal neu.")
    menue = await konto_oeffnen(seite)
    await expect(menue.get_by_text(alt, exact=True)).to_be_visible()  # das Menü zeigt die laufende, nicht die wartende
    await expect(menue.get_by_text(neu, exact=True)).to_have_count(0)


async def test_versionswort_nach_aktualisieren(versionen):
    seite, ausliefern = versionen
    ausliefern("eins")
    await seite.evaluate(NACHSEHEN)
    await expect(seite.locator("#neu")).to_be_visible(timeout=15000)
    async with seite.expect_navigation():
        await seite.locator("#neuLaden").click()
    await expect(seite.locator("#leer strong")).to_have_text("Alles erledigt")
    await helfer_bereit(seite)
    await expect(seite.locator("#neu")).to_be_hidden()
    menue = await konto_oeffnen(seite)
    await expect(menue.get_by_text(versionswort.name(stand_von("eins")), exact=True)).to_be_visible()


async def test_versionswort_rueckfall_ohne_helfer(aiohttp_server, aiohttp_unused_port, browser, buha):
    server, adresse = await dienst_starten(aiohttp_server, aiohttp_unused_port, buha)
    kontext = await browser.new_context(viewport={"width": HANDY[0], "height": HANDY[1]}, locale="de-DE",
                                        service_workers="block")
    await buha.anmelden_im_browser(kontext, adresse)
    seite = await kontext.new_page()
    await seite.goto(adresse + "/")
    await expect(seite.locator("#leer strong")).to_have_text("Alles erledigt")
    menue = await konto_oeffnen(seite)
    await expect(menue.get_by_text(versionswort.name(dienst.STAND_DER_APP), exact=True)).to_be_visible()
    await kontext.close()
    # Ohne jedes Wort entfällt der Kopf (nie ein leeres „·“); siehe auch #266 AC-8.
    kontext = await browser.new_context(viewport={"width": HANDY[0], "height": HANDY[1]}, locale="de-DE",
                                        service_workers="block")
    await buha.anmelden_im_browser(kontext, adresse)
    seite = await kontext.new_page()
    await seite.route("**/api/version", lambda r: r.abort())
    await seite.goto(adresse + "/")
    await expect(seite.locator("#leer strong")).to_have_text("Alles erledigt")
    menue = await konto_oeffnen(seite)
    await expect(menue.get_by_text("Version", exact=True)).to_be_hidden()
    await expect(menue.get_by_text(VERSION_ZEILE, exact=True)).to_be_hidden()
    await kontext.close()


# ---- #240: Verbindung kommt von selbst zurück (Vorbild Kotoba outbox.js, 30 s nur bei sichtbarer Seite) ----------------

async def _tot(seite):
    """Der Dienst stellt sich tot: jede Abfrage der Liste scheitert wie ohne Netz."""
    await seite.clock.install()
    await seite.route("**/api/aufgaben", lambda r: r.abort())


async def _keine_verbindung(seite):
    await expect(seite.locator("#fehler span")).to_have_text(KEIN_NETZ)
    await expect(seite.locator("#fehler")).to_be_visible()


async def _liste_da(seite):
    await expect(seite.locator("#leer")).to_be_visible()
    await expect(seite.locator("#leer strong")).to_have_text("Alles erledigt")
    await expect(seite.locator("#fehler")).to_be_hidden()


async def test_240_ac1_nach_dreissig_sekunden_kommt_die_liste_von_selbst(buehne):
    seite = await buehne(vorher=_tot, helfer=False)
    await _keine_verbindung(seite)
    await seite.clock.fast_forward(31000)  # noch tot: es bleibt bei der Fehlerzeile und wird später wieder versucht
    await _keine_verbindung(seite)
    await seite.unroute("**/api/aufgaben")  # der Dienst ist wieder da
    await seite.clock.fast_forward(29000)
    await _keine_verbindung(seite)  # vor den 30 s wird nicht gefragt
    await seite.clock.fast_forward(2000)
    await _liste_da(seite)
    await expect(seite.locator("#fehler")).to_be_hidden()


@pytest.mark.parametrize("buehne_art", ["buehne", "belege_seite", "anhaenge_seite"])
@pytest.mark.parametrize("wo", ["seite", "kontext"])
async def test_411_umleiten_bei_erlaubtem_helfer_scheitert_sofort_in_jedem_browser(buehne, belege_seite, anhaenge_seite,
                                                                                    buehne_art, wo):
    """#411: Umleiten bei erlaubtem Helfer wackelt nur in WebKit (#360); das fällt jetzt in jedem Lauf sofort auf."""
    oeffnen = {"buehne": buehne, "belege_seite": belege_seite, "anhaenge_seite": anhaenge_seite}[buehne_art]

    async def umleiten(seite):
        ziel = seite if wo == "seite" else seite.context
        await ziel.route("**/api/aufgaben", lambda r: r.abort())

    with pytest.raises(AssertionError, match="helfer=False"):
        await oeffnen(vorher=umleiten, helfer=True)


@pytest.mark.parametrize("ereignis", ["online", "visibilitychange"])
async def test_240_ac2_netz_zurueck_oder_zurueck_in_der_app_laedt_sofort(buehne, ereignis):
    seite = await buehne(vorher=_tot, helfer=False)
    await _keine_verbindung(seite)
    await seite.unroute("**/api/aufgaben")
    ziel = "window" if ereignis == "online" else "document"
    await seite.evaluate(f"{ziel}.dispatchEvent(new Event('{ereignis}'))")
    await _liste_da(seite)


async def test_240_ac3_im_hintergrund_wird_nicht_gefragt_erst_beim_zurueckkehren(buehne):
    seite = await buehne(vorher=_tot, helfer=False)
    await _keine_verbindung(seite)
    await seite.evaluate("Object.defineProperty(document, 'visibilityState', {value: 'hidden', configurable: true})")
    await seite.unroute("**/api/aufgaben")
    vorher = len(seite.anfragen)
    await seite.clock.fast_forward(61000)
    assert not any(a.endswith("/api/aufgaben") for a in seite.anfragen[vorher:])  # verborgen: keine Anfrage
    await _keine_verbindung(seite)
    await seite.evaluate("Object.defineProperty(document, 'visibilityState', {value: 'visible', configurable: true});"
                         "document.dispatchEvent(new Event('visibilitychange'))")
    await _liste_da(seite)


async def test_240_ac4_eine_antwort_des_dienstes_wird_nicht_wiederholt(buehne):
    """503 ist kein Netzfehler: der Dienst antwortet, nur die Merkliste fehlt; das bleibt bei „Erneut versuchen“."""
    async def kaputt(seite):
        await seite.clock.install()
        await seite.route("**/api/aufgaben", lambda r: r.fulfill(status=503, json={"fehler": "merkliste"}))

    seite = await buehne(vorher=kaputt, helfer=False)
    await expect(seite.locator("#fehler")).to_be_visible()
    vorher = len(seite.anfragen)
    await seite.clock.fast_forward(61000)
    assert not any(a.endswith("/api/aufgaben") for a in seite.anfragen[vorher:])


# ==== #283 (PWA-13): über alle Ansichten geht keine Anfrage an einen fremden Server ==================================

async def test_283_alle_ansichten_laden_nur_vom_eigenen_dienst(anhaenge_seite):
    from conftest import zahlung

    seite = await anhaenge_seite(zahlungen=[zahlung("f-283", "2026-12-10", -4200, zweck="Erfundene Rechnung")], helfer=True)
    await expect(seite.locator("#anhangZeilen .zeile").first).to_be_visible()
    for nav, titel in (("#navBelege", "Belege"), ("#navUebergabe", None), ("#navAufgaben", "Aufgaben")):
        await seite.locator(nav).click()
        if titel:
            await expect(seite.locator("h1")).to_have_text(titel)
        await seite.wait_for_load_state("networkidle")
    zeilen = seite.locator("#anhangZeilen .zeile")
    await zeilen.nth(1).click()  # ein anderer Anhang: Vorschau und Angaben laden mit
    await seite.wait_for_load_state("networkidle")
    fremd = [a for a in seite.anfragen if not a.startswith(seite.adresse + "/") and not a.startswith("data:")
             and not a.startswith("blob:")]
    assert fremd == []
    assert any(a.endswith(".woff2") for a in seite.anfragen)  # die Schriften kommen vom Dienst
    assert len(seite.anfragen) > 5  # es wurde wirklich etwas geladen, die Prüfung ist nicht leer


# ---- #281: „Kein Netz“ und „BuHa gestört“ getrennt; beides fragt nach 30 s nach, weg erst mit einer Antwort -----------

HTML_502 = "<html><body><h1>502 Bad Gateway</h1></body></html>"  # so antwortet der Webserver, wenn BuHa nicht läuft
ARCHIV_WEG = "Das Archiv ist gerade nicht erreichbar."
GESTOERT_FAELLE = {
    "aufgaben-502-html": ("/api/aufgaben", 502, "text/html", HTML_502),
    "aufgaben-503-ohne-wort": ("/api/aufgaben", 503, "application/json", "{}"),
}


def _antwort(pfad, status, art, koerper, uhr=False):
    async def vorher(seite):
        if uhr:
            await seite.clock.install()
        await seite.route("**" + pfad, lambda r: r.fulfill(status=status, content_type=art, body=koerper))
    return vorher


def _abfragen_nach(seite, vorher, ende):
    return [a for a in seite.anfragen[vorher:] if a.split("?")[0].endswith(ende)]


async def _ansicht_oeffnen(seite, pfad):
    """Erst stehen die Aufgaben da, dann zu den Belegen bzw. zur Übergabe über die Leiste."""
    await expect(seite.locator("#leer strong")).to_have_text("Alles erledigt")
    await seite.locator("#navBelege" if pfad == "/api/belege" else "#navUebergabe").click()


async def _gestoert_mit_nochmal(seite):
    await expect(seite.locator("#fehler span")).to_have_text(GESTOERT)
    await expect(seite.get_by_role("button", name="Erneut versuchen")).to_be_visible()
    await expect(seite.locator("#anmeldung")).to_be_hidden()


@pytest.mark.parametrize("fall", GESTOERT_FAELLE)
async def test_281_ac2_gestoerter_dienst_sagt_es_liegt_nicht_am_netz(buehne, fall):
    seite = await buehne(vorher=_antwort(*GESTOERT_FAELLE[fall]), helfer=False)
    await _gestoert_mit_nochmal(seite)


async def test_281_ac2_belege_datenbank_gestoert_ist_nicht_das_archiv(belege_seite):
    # ohne Helfer: WebKit leitet Anfragen des Helfers an `route` vorbei
    seite = await belege_seite(vorher=_antwort("/api/belege", 503, "application/json", '{"fehler": "datenbank"}'))
    await expect(seite.locator("h1")).to_have_text("Belege")
    await _gestoert_mit_nochmal(seite)


async def test_281_ac3_gestoert_fragt_nach_dreissig_sekunden_von_selbst(buehne):
    seite = await buehne(vorher=_antwort("/api/aufgaben", 502, "text/html", HTML_502, uhr=True), helfer=False)
    await expect(seite.locator("#fehler span")).to_have_text(GESTOERT)
    await seite.unroute("**/api/aufgaben")  # BuHa läuft wieder
    vorher = len(seite.anfragen)
    await seite.clock.fast_forward(29000)
    assert not _abfragen_nach(seite, vorher, "/api/aufgaben")  # vor den 30 s wird nicht gefragt
    await expect(seite.locator("#fehler span")).to_have_text(GESTOERT)
    await seite.clock.fast_forward(2000)
    await _liste_da(seite)


async def test_281_ac4_netz_zurueck_zeile_bleibt_bis_der_dienst_antwortet(buehne):
    seite = await buehne(vorher=lambda s: s.route("**/api/aufgaben", lambda r: r.abort()), helfer=False)
    await expect(seite.locator("#fehler span")).to_have_text(KEIN_NETZ)
    gehalten, frei = asyncio.Event(), asyncio.Event()

    async def aufhalten(route):
        gehalten.set()
        await frei.wait()
        await route.continue_()

    await seite.unroute("**/api/aufgaben")
    await seite.route("**/api/aufgaben", aufhalten)
    await seite.evaluate("window.dispatchEvent(new Event('online'))")
    try:  # #360: auf die gehaltene Anfrage warten statt auf eine feste Pause
        await asyncio.wait_for(gehalten.wait(), 5)
    except TimeoutError:
        raise AssertionError("online fragt nicht nach") from None
    # die Anfrage läuft, der Dienst hat noch nicht geantwortet: die Zeile steht noch
    await expect(seite.locator("#fehler")).to_be_visible()
    await expect(seite.locator("#fehler span")).to_have_text(KEIN_NETZ)
    await expect(seite.locator("#leer")).to_be_hidden()
    frei.set()
    await _liste_da(seite)


@pytest.mark.parametrize("pfad", ["/api/belege", "/api/uebergabe"])
async def test_281_ac5_archiv_weg_eigener_satz_ohne_nachfrage(buehne, pfad):
    seite = await buehne(vorher=_antwort(pfad, 503, "application/json", '{"fehler": "archiv"}', uhr=True), helfer=False)
    await _ansicht_oeffnen(seite, pfad)
    await expect(seite.locator("#fehler span")).to_have_text(ARCHIV_WEG)
    vorher = len(seite.anfragen)
    await seite.clock.fast_forward(61000)
    assert not _abfragen_nach(seite, vorher, pfad)  # wie #240: bleibt bei „Erneut versuchen“
    await expect(seite.locator("#fehler span")).to_have_text(ARCHIV_WEG)


# ==== #282 (PWA-09): Speichern bleibt bei offener Tastatur sichtbar ================================================

# Vorgetäuschter sichtbarer Teil (visualViewport): ohne Gerät öffnet sich keine Tastatur; `window.__vv.tastatur(px)`
# lässt den sichtbaren Teil um px niedriger werden als das Fenster und meldet das wie iOS mit „resize“.
SICHTBAR_VORTAEUSCHEN = """(() => {
  const vv = new EventTarget();
  vv.offsetTop = 0; vv.offsetLeft = 0; vv.scale = 1; vv.pageTop = 0; vv.pageLeft = 0;
  vv.width = innerWidth; vv.height = innerHeight;
  vv.tastatur = px => { vv.width = innerWidth; vv.height = innerHeight - px; vv.dispatchEvent(new Event('resize')); };
  Object.defineProperty(window, 'visualViewport', { get: () => vv, configurable: true });
  window.__vv = vv;
})()"""
# Ein Browser ohne visualViewport (ältere Fassungen).
OHNE_SICHTBAR = "Object.defineProperty(window, 'visualViewport', { value: undefined, configurable: true })"

FELDSCHRIFTEN = """() => {
  // Später eingeblendete Felder (Teilbeträge, Konten, Suchfeld): wie app.js sie baut, in ihren Kästen.
  for (const [ort, html] of [['#aufteilen', '<div class="r"><div class="fl"><input class="feld teil-netto"></div><select class="feld teil-satz"></select></div>'],
                             ['#konten', '<div class="konto-zeile r"><select class="feld konto-wahl"></select><input class="feld konto-betrag"></div>'],
                             ['#pruefKasten', '<input class="feld suchfeld">']]) {
    const d = document.createElement('div'); d.innerHTML = html; d.dataset.test282 = ''; document.querySelector(ort).append(d);
  }
  const felder = [...document.querySelectorAll('input, select, textarea')]
    .filter(f => !['checkbox', 'radio', 'file', 'hidden', 'button', 'submit'].includes(f.type));
  return felder.map(f => [f.id || f.className, parseFloat(getComputedStyle(f).fontSize)]);
}"""


async def test_282_ac1_alle_eingabefelder_mindestens_16px(pruef_seite):
    seite = await pruef_seite(groesse=HANDY)
    await oeffne_pruefen(seite)
    groessen = await seite.evaluate(FELDSCHRIFTEN)
    namen = {n for n, _ in groessen}
    assert {"wahlLieferant", "wahlKonto", "hinweisText", "zhinweisText", "adresse", "code", "suche", "aufSuche",
            "feld teil-netto", "feld konto-betrag", "feld suchfeld"} <= namen
    zu_klein = [(n, g) for n, g in groessen if g < 16]
    assert zu_klein == [], seite.art


async def test_282_ac2_tastaturhoehe_rechnung(pruef_seite):
    seite = await pruef_seite(groesse=HANDY)
    werte = await seite.evaluate("""async () => {
      const { tastaturHoehe } = await import('/app/tastatur.js');
      return [[800, 500, 0], [800, 400, 100], [800, 740, 0], [800, 721, 0], [800, 720, 0], [800, 900, 0], [800, 800, 50]]
        .map(([innen, hoehe, oben]) => tastaturHoehe({ innen, hoehe, oben }));
    }""")
    assert werte == [300, 300, 0, 0, 80, 0, 0]


async def test_282_ac3_stimmt_so_bleibt_bei_tastatur_sichtbar(pruef_seite):
    async def vortaeuschen(seite):
        await seite.add_init_script(SICHTBAR_VORTAEUSCHEN)

    seite = await pruef_seite(groesse=HANDY, vorher=vortaeuschen)
    await oeffne_pruefen(seite)
    await seite.locator("#hinweisText").focus()
    await seite.evaluate("window.__vv.tastatur(300)")
    await expect(seite.locator("html")).to_have_class(re.compile(r"\btastatur\b"))
    # Ganz im sichtbaren Teil (oben 0 bis innen − 300), auch nach dem Rücken des Felds.
    await seite.wait_for_function("""() => { const r = document.querySelector('#stimmt').getBoundingClientRect(), vv = window.__vv;
      return r.height > 0 && r.top >= vv.offsetTop && r.bottom <= vv.offsetTop + vv.height; }""", timeout=3000)
    await asyncio.sleep(0.6)
    assert await seite.evaluate("""() => { const r = document.querySelector('#stimmt').getBoundingClientRect(), vv = window.__vv;
      return r.top >= vv.offsetTop && r.bottom <= vv.offsetTop + vv.height; }"""), seite.art
    assert await seite.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--tastatur').trim()") == "300px"


async def test_282_ac4_ohne_tastatur_bleibt_alles_wie_bisher(pruef_seite):
    async def vortaeuschen(seite):
        await seite.add_init_script(SICHTBAR_VORTAEUSCHEN)

    seite = await pruef_seite(groesse=HANDY, vorher=vortaeuschen)
    await oeffne_pruefen(seite)
    await seite.locator("#hinweisText").focus()
    await seite.evaluate("window.__vv.tastatur(40)")  # Adressleiste, keine Tastatur
    await asyncio.sleep(0.4)
    assert not await seite.evaluate("document.documentElement.classList.contains('tastatur')")
    assert await seite.evaluate("getComputedStyle(document.querySelector('#stimmt')).position") != "sticky"


async def test_282_ac5_ohne_visual_viewport_startet_die_app(pruef_seite):
    fehler = []

    async def ohne(seite):
        await seite.add_init_script(OHNE_SICHTBAR)
        seite.on("pageerror", lambda f: fehler.append(str(f)))

    seite = await pruef_seite(groesse=HANDY, vorher=ohne)
    assert await seite.evaluate("window.visualViewport === undefined")
    await oeffne_pruefen(seite)
    await seite.locator("#hinweisText").focus()
    await asyncio.sleep(0.4)
    assert not await seite.evaluate("document.documentElement.classList.contains('tastatur')")
    assert fehler == []


# ==== #249: Ablehnung eines Link-Falls zeigt den Grund (docs/specs/fast/link-fall-zuordnen.md) =====================

SATZ_249 = ("Die Rechnung hinter dem Link ließ sich nicht laden: Rechnung nur im Kundenportal. Die Mail bleibt offen. "
            "Lade die Rechnung selbst herunter und reiche sie an der Zahlung nach.")
LINK_422_249 = {"status": 422, "content_type": "application/json",
                "body": json.dumps({"fehler": "link", "grund": "Rechnung nur im Kundenportal"})}


async def test_249_ac6_archivieren_abgelehnt_zeigt_text_samt_grund(anhaenge_seite):
    async def vorher(seite):
        await seite.route("**/api/aufgaben/*/archivieren", lambda r: r.fulfill(**LINK_422_249))

    seite = await anhaenge_seite(vorher=vorher)
    await expect(anhang_zeilen(seite)).to_have_count(3)
    await knopf(seite, "Archivieren").click()
    await expect(seite.locator("#anhang").get_by_text(SATZ_249, exact=True)).to_be_visible()
    await expect(seite.locator("#anhang").get_by_text("Keine Verbindung.", exact=True)).to_have_count(0)
    await expect(anhang_zeilen(seite)).to_have_count(3)


async def test_249_ac6_zuordnen_abgelehnt_zeigt_text_samt_grund(anhaenge_seite):
    async def vorher(seite):
        await vorbereiten_167()(seite)
        await seite.route("**/api/zahlungen/*/zuordnen", lambda r: r.fulfill(**LINK_422_249))

    seite = await anhaenge_seite(_standard_167("scan-auftrag-118.pdf"), zahlungen=zahlungen_167(), vorher=vorher)
    await zahlung_waehlen(seite, 0)
    await zuordnen_knoepfe(seite).click()
    await expect(vorschlaege_kasten(seite).get_by_text(SATZ_249, exact=True)).to_be_visible()
    await expect(vorschlaege_kasten(seite).get_by_text("Keine Verbindung.", exact=True)).to_have_count(0)
    await expect(zahlung_zeilen(seite)).to_have_count(2)


# ==== #285: Hilfe zum Installieren (PWA-24), Karte unten ===============================================================
# Kennung des Geräts je Test gesetzt; das Installationsangebot des Browsers ist ein nachgestelltes Ereignis.
_IOS = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) "
IPHONE_SAFARI = _IOS + "Version/18.0 Mobile/15E148 Safari/604.1"
IPHONE_CHROME = _IOS + "CriOS/130.0.6723.90 Mobile/15E148 Safari/604.1"
IPHONE_YANDEX = _IOS + "Version/18.0 YaBrowser/24.10.5.100.10 SA/3 Mobile/15E148 Safari/604.1"
ANDROID = ("Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) "
           "Chrome/130.0.0.0 Mobile Safari/537.36")
ANGEBOT = """() => { const e = new Event('beforeinstallprompt', { cancelable: true });
  window.angebote = 0; e.prompt = () => { window.angebote++; return Promise.resolve(); };
  dispatchEvent(e); return e.defaultPrevented; }"""


@pytest.fixture
async def handy(aiohttp_server, aiohttp_unused_port, browser, buha):
    server, adresse = await dienst_starten(aiohttp_server, aiohttp_unused_port, buha)
    kontexte = []

    async def oeffnen(ua, anmelden=True, skript=None):
        kontext = await browser.new_context(viewport={"width": HANDY[0], "height": HANDY[1]}, locale="de-DE",
                                            user_agent=ua, has_touch=True, service_workers="block")
        kontexte.append(kontext)
        if anmelden:
            await buha.anmelden_im_browser(kontext, adresse)
        seite = await kontext.new_page()
        if skript:
            await seite.add_init_script(skript)
        await seite.goto(adresse + "/")
        await geladen(seite, anmelden)
        return seite

    yield oeffnen
    for k in kontexte:
        await k.close()


async def geladen(seite, angemeldet=True):
    await expect(seite.locator("#leer strong" if angemeldet else "#schritt1")).to_be_visible()


async def test_285_ac1_iphone_safari_zeigt_drei_schritte_ueber_der_leiste(handy):
    seite = await handy(IPHONE_SAFARI)
    karte = seite.locator("#installieren")
    await expect(karte).to_be_visible()
    await expect(karte.locator("strong")).to_have_text("BuHa auf den Startbildschirm")
    await expect(karte.locator("p")).to_have_text("Dann öffnet sich BuHa wie eine eigene App, ohne Adresszeile.")
    await expect(karte.locator("li:visible")).to_have_text([
        "In Safari auf „Teilen“ tippen. Fehlt der Knopf, lange auf die Adresszeile drücken.",
        "„Zum Home-Bildschirm“ wählen.", "Auf „Hinzufügen“ tippen."])
    await expect(karte.locator("button:visible")).to_have_text(["Verstanden"])
    kasten, nav = await karte.bounding_box(), await seite.locator("#nav").bounding_box()
    assert kasten["y"] >= 0 and kasten["y"] + kasten["height"] <= nav["y"]
    assert abs(kasten["x"] - (HANDY[0] - kasten["x"] - kasten["width"])) <= 1


async def test_285_ac2_verstanden_gilt_auch_nach_neuem_laden(handy):
    seite = await handy(IPHONE_SAFARI)
    await seite.locator("#installieren").get_by_role("button", name="Verstanden").click()
    await expect(seite.locator("#installieren")).to_be_hidden()
    await seite.reload()
    await geladen(seite)
    await expect(seite.locator("#installieren")).to_be_hidden()


@pytest.mark.parametrize("knopf,aufrufe", [("Installieren", 1), ("Später", 0)])
async def test_285_ac3_android_mit_angebot(handy, knopf, aufrufe):
    seite = await handy(ANDROID)
    assert await seite.evaluate(ANGEBOT) is True  # der Browser zeigt keine eigene Leiste daneben
    karte = seite.locator("#installieren")
    await expect(karte.locator("button:visible")).to_have_text(["Später", "Installieren"])
    await expect(karte.locator("li:visible")).to_have_count(0)
    await karte.get_by_role("button", name=knopf).click()
    await expect(karte).to_be_hidden()
    assert await seite.evaluate("window.angebote") == aufrufe
    await seite.reload()
    await geladen(seite)
    await expect(karte).to_be_hidden()
    assert await seite.evaluate(ANGEBOT) is False  # erledigt: der Browser darf selbst wieder anbieten


async def test_285_ac4_android_ohne_angebot_zeigt_schritte(handy):
    seite = await handy(ANDROID)
    karte = seite.locator("#installieren")
    await expect(karte.locator("li:visible")).to_have_text([
        "Oben rechts auf die drei Punkte tippen.",
        "„App installieren“ oder „Zum Startbildschirm hinzufügen“ wählen."])
    await expect(karte.locator("button:visible")).to_have_text(["Verstanden"])


@pytest.mark.parametrize("skript", [
    "Object.defineProperty(navigator, 'standalone', { get: () => true })",
    "{ const m = matchMedia.bind(window); window.matchMedia = q => q === '(display-mode: standalone)' "
    "? { matches: true, addEventListener() {} } : m(q); }"])
async def test_285_ac5_nicht_in_der_installierten_app(handy, skript):
    seite = await handy(IPHONE_SAFARI, skript=skript)
    await expect(seite.locator("#installieren")).to_have_count(1)
    await expect(seite.locator("#installieren")).to_be_hidden()


@pytest.mark.parametrize("versionen", [{"ua": IPHONE_SAFARI}], indirect=True)
async def test_285_ac6_versionskarte_hat_vorrang(versionen):
    seite, ausliefern = versionen
    karte = seite.locator("#installieren")
    await expect(karte).to_be_visible()
    ausliefern("eins")
    await seite.evaluate(NACHSEHEN)
    await expect(seite.locator("#neu")).to_be_visible(timeout=15000)
    await expect(karte).to_be_hidden()
    await seite.locator("#neuSpaeter").click()
    await expect(karte).to_be_visible()


@pytest.mark.parametrize("versionen", [{"ua": IPHONE_SAFARI}], indirect=True)
async def test_285_ac6_karte_aktualisiert_hat_vorrang(versionen):
    """„Aktualisiert“ (#238) steht in derselben Karte wie die neue Version: erst nach „OK“ rückt der Hinweis nach."""
    seite, _ = versionen
    karte, neu = seite.locator("#installieren"), seite.locator("#neu")
    await seite.evaluate("localStorage.setItem('buha-notiz-gesehen', '0')")
    await seite.reload()
    await expect(seite.locator("#neuTitel")).to_have_text("Aktualisiert")
    await expect(neu).to_be_visible()
    await expect(karte).to_be_hidden()
    await neu.get_by_role("button", name="OK").click()
    await expect(neu).to_be_hidden()
    await expect(karte).to_be_visible()


async def test_318_aktualisiert_bleibt_beim_tippen_bis_ok_dann_folgt_die_neue_version(versionen):
    """Wartet eine neue Fassung, während die Karte „Aktualisiert“ (alter Merker) offen ist, wechselt sie weder von selbst
    noch beim Tippen auf die Karte: erst nach „OK“ rückt die Versionskarte nach (#318)."""
    seite, ausliefern = versionen
    neu = seite.locator("#neu")
    await seite.evaluate("localStorage.setItem('buha-notiz-gesehen', '0')")
    await seite.reload()
    await expect(seite.locator("#neuTitel")).to_have_text("Aktualisiert")
    ausliefern("zwei")
    await seite.evaluate(NACHSEHEN)
    await warte_bis_wartet(seite)
    await seite.wait_for_timeout(500)
    await seite.locator("#neuTitel").click()  # Tippen auf die Karte selbst
    await seite.locator("#neuNotizen").click()
    await seite.wait_for_timeout(300)
    await expect(seite.locator("#neuTitel")).to_have_text("Aktualisiert")
    await expect(neu.get_by_role("button", name="OK")).to_be_visible()
    await expect(seite.locator("#neuLaden")).to_have_count(0)
    await neu.get_by_role("button", name="OK").click()
    await expect(seite.locator("#neuTitel")).to_have_text("Neue Version verfügbar")
    await expect(seite.locator("#neuLaden")).to_be_visible()


@pytest.mark.parametrize("ua,anmelden", [(None, True), (IPHONE_CHROME, True), (IPHONE_SAFARI, False), (ANDROID, False)])
async def test_285_ac7_kein_hinweis(handy, ua, anmelden):
    seite = await handy(ua, anmelden=anmelden)
    await expect(seite.locator("#installieren")).to_have_count(1)
    await expect(seite.locator("#installieren")).to_be_hidden()


async def test_285_f001_iphone_quer_karte_ganz_im_bild(handy):
    """Quer ist die Seite niedriger als die Karte: Titel und Knopf bleiben sichtbar, die Schritte lassen sich rollen."""
    seite = await handy(IPHONE_SAFARI)
    await seite.set_viewport_size({"width": 844, "height": 340})
    karte = seite.locator("#installieren")
    await expect(karte).to_be_visible()
    kasten, nav = await karte.bounding_box(), await seite.locator("#nav").bounding_box()
    assert kasten["y"] >= 0 and kasten["y"] + kasten["height"] <= nav["y"]
    for teil in (karte.locator("strong"), karte.get_by_role("button", name="Verstanden")):
        b = await teil.bounding_box()
        assert kasten["y"] <= b["y"] and b["y"] + b["height"] <= kasten["y"] + kasten["height"], (b, kasten)
    await karte.evaluate("k => k.scrollTop = k.scrollHeight")
    letzter = await karte.locator("li:visible").last.bounding_box()
    knopf = await karte.get_by_role("button", name="Verstanden").bounding_box()
    assert letzter["y"] + letzter["height"] <= knopf["y"]  # am Ende verdeckt der Knopf keinen Schritt


async def test_285_f002_yandex_auf_dem_iphone_ohne_hinweis(handy):
    seite = await handy(IPHONE_YANDEX)  # nennt sich auch „Version/“ und „Safari“
    await expect(seite.locator("#installieren")).to_be_hidden()


# ---- #317: Randfälle der Karte -----------------------------------------------------------------------------------------
async def test_317_karte_verdeckt_in_der_anhangansicht_keinen_knopf(anhaenge_seite):
    """Auf dem Handy stehen „Archivieren“ und „Weglassen“ im Bild und frei, auch solange die Karte noch offen ist."""
    seite = await anhaenge_seite(groesse=HANDY, ua=IPHONE_SAFARI, pfad="/#anhaenge")
    karte = seite.locator("#installieren")
    await expect(karte).to_be_visible()
    await anhang_zeilen(seite).first.click()
    await expect(seite.locator("#anhang")).to_be_visible()
    for name in ("Archivieren", "Weglassen"):
        await seite.locator("#anhang").get_by_role("button", name=name).scroll_into_view_if_needed()
        k = await seite.locator("#anhang").get_by_role("button", name=name).bounding_box()
        treffer = await seite.evaluate("([x, y]) => document.elementFromPoint(x, y)?.closest('#installieren') !== null",
                                       [k["x"] + k["width"] / 2, k["y"] + k["height"] / 2])
        assert not treffer, f"{name} liegt unter der Karte"
    await expect(karte).to_be_visible()  # sie bleibt, bis man sie wegtippt


async def test_317_android_angebot_bleibt_vor_der_anmeldung_beim_browser(handy):
    """Auf der Anmeldeseite hält BuHa das Angebot nicht zurück; nach der Anmeldung läuft die Karte wie bisher."""
    seite = await handy(ANDROID, anmelden=False)
    assert await seite.evaluate(ANGEBOT) is False  # nicht abgefangen: die Leiste des Browsers bleibt


async def test_317_karte_erscheint_gleich_nach_dem_senden_des_hinweises(anhaenge_seite):
    """Nach „Senden“ ist das Feld leer: die Karte kommt sofort, nicht erst beim nächsten Tipp."""
    seite = await anhaenge_seite([], zahlungen=zahlungen_beispiel(), groesse=HANDY, ua=IPHONE_SAFARI)
    karte = seite.locator("#installieren")
    await zahlung_zeilen(seite).first.click()  # auf dem Handy öffnet erst der Tipp das Detail
    await expect(seite.locator("#zahlung h2")).to_have_text("−4,90 €")
    await expect(karte).to_be_visible()
    await feld_fuellen_208(seite, "Steuervorauszahlung")
    await expect(karte).to_be_hidden()
    await hinweis_knopf(seite).click()
    await expect(hinweis_feld(seite)).to_have_value("")
    await expect(karte).to_be_visible(timeout=1500)


# BED-02 (docs/pwa-standard.md): nie über ungespeicherten Eingaben, und „Neue Version“ geht vor. Das Probefeld steht in
# #leer, einem Bereich, den die App beim Laden kurz aus- und wieder einblendet.
PROBEFELD_285 = """() => { const f = document.createElement('input'); f.id = 'probefeld'; f.type = 'text';
  document.querySelector('#leer').append(f); }"""
NEU_GELADEN_285 = """() => new Promise(f => { const l = document.querySelector('#leer');
  new MutationObserver(() => { if (!l.hidden) setTimeout(f, 100); }).observe(l, { attributes: true });
  dispatchEvent(new PopStateEvent('popstate')); })"""
WARTET_285 = ("new Promise(f => { const p = () => navigator.serviceWorker.getRegistration()"
              ".then(r => r.waiting ? f(true) : setTimeout(p, 50)); p(); })")


@pytest.mark.parametrize("ua", [IPHONE_SAFARI, ANDROID], ids=["iphone", "android"])
async def test_285_bed02_nicht_ueber_ungespeicherten_eingaben(handy, ua):
    seite = await handy(ua)
    karte = seite.locator("#installieren")
    await expect(karte).to_be_visible()
    await seite.evaluate(PROBEFELD_285)
    await seite.locator("#probefeld").fill("angefangener Hinweis")
    await expect(karte).to_be_hidden()
    await seite.evaluate(NEU_GELADEN_285)  # die Liste lädt neu, der Text steht noch da
    await expect(seite.locator("#probefeld")).to_have_value("angefangener Hinweis")
    await expect(karte).to_be_hidden()
    if ua == ANDROID:
        assert await seite.evaluate(ANGEBOT) is True  # das Angebot wird gemerkt, die Karte bleibt aus
        await expect(karte).to_be_hidden()
    await seite.locator("#probefeld").fill("")
    await expect(karte).to_be_visible()


@pytest.mark.parametrize("versionen", [{"ua": IPHONE_SAFARI}], indirect=True)
@pytest.mark.parametrize("weg", ["geleert", "bereich verlassen"])
async def test_285_bed02_nach_der_eingabe_kommt_zuerst_die_neue_version(versionen, weg):
    seite, ausliefern = versionen
    karte, neu = seite.locator("#installieren"), seite.locator("#neu")
    await expect(karte).to_be_visible()
    await seite.evaluate(PROBEFELD_285)
    await seite.locator("#probefeld").fill("angefangener Hinweis")
    ausliefern("eins")
    await seite.evaluate(NACHSEHEN)
    assert await seite.evaluate(WARTET_285)
    await seite.evaluate(ZURUECK)
    await seite.wait_for_timeout(300)
    await expect(neu).to_be_hidden()
    await expect(karte).to_be_hidden()  # die Version wartet nur wegen der Eingabe: keine der beiden Karten
    if weg == "geleert":
        await seite.locator("#probefeld").fill("")
    else:
        await seite.evaluate("history.pushState(null, '', '/#belege'); dispatchEvent(new PopStateEvent('popstate'))")
        await expect(seite.locator("#navBelege")).to_have_attribute("aria-current", "page")
    await expect(neu).to_be_visible()
    await expect(karte).to_be_hidden()
    if weg == "geleert":  # nach „Später“ rückt der Hinweis nach, auch er weicht der Eingabe
        await seite.locator("#neuSpaeter").click()
        await expect(karte).to_be_visible()
        await seite.locator("#probefeld").fill("noch etwas")
        await expect(karte).to_be_hidden()
        await seite.locator("#probefeld").fill("")
        await expect(karte).to_be_visible()
        await expect(neu).to_be_hidden()  # „Später“ gilt weiter


# ---- #280: frische Daten bei Rückkehr in die App (PWA-05): still nachfragen, nur bei Änderung neu zeichnen -------------
# Der Dienst läuft mit erfundenen Daten; geändert wird direkt in seinen Dateien (wie nach dem täglichen Lauf), bei der
# Übergabe per Route. Rückkehr: `visibilitychange` (sichtbar), `focus` oder `online`.

RUECKKEHR_280 = {"visibilitychange": "document.dispatchEvent(new Event('visibilitychange'))",
                 "focus": "window.dispatchEvent(new Event('focus'))",
                 "online": "window.dispatchEvent(new Event('online'))"}
SICHT_280 = "w => Object.defineProperty(document, 'visibilityState', {value: w, configurable: true})"


def _anhang_dazu_280(m, name="druck-280.pdf", betreff="Rechnung D-280"):
    from test_dienst import _anhang_dazu_280 as dazu

    dazu(m, name=name)
    if betreff != "Rechnung D-280":
        z = m.zustand()
        next(a for a in z["anhaenge"].values() if a["dateiname"] == name)["betreff"] = betreff
        with open(m.konfig.zustand_pfad, "w", encoding="utf-8") as f:
            json.dump(z, f, indent=2, ensure_ascii=False)


def _anhang_weg_280(m, name):
    """Der Anhang ist aus der Merkliste verschwunden (etwa anderswo entschieden)."""
    z = m.zustand()
    del z["anhaenge"][m.sha(name)]
    with open(m.konfig.zustand_pfad, "w", encoding="utf-8") as f:
        json.dump(z, f, indent=2, ensure_ascii=False)


def _abrufe_280(seite, pfad="/api/aufgaben"):
    """Alle GET-Abrufe genau dieses Endpunkts (mit oder ohne `?seit=`); `seite.anfragen` mit oder ohne Methode davor."""
    return [a for a in seite.anfragen if not a.startswith("POST ") and a.split(" ")[-1].split("?")[0].endswith(pfad)]


async def _zurueck_280(seite, ereignis="visibilitychange"):
    await seite.evaluate(RUECKKEHR_280[ereignis])


async def _gezaehlt_280(seite):
    """Belege und Übergabe zählen nach dem Laden noch die Aufgaben für die Navigation; solange der Abruf läuft, fragt
    `frisch` bei der Rückkehr nicht nach (#324). Die Zahl entsteht erst nach dem Ende des Abrufs (#360)."""
    await expect(seite.locator(ZAHL)).to_have_count(1)


async def _keine_nachfrage_280(seite, pfad="/api/aufgaben"):
    """Jede Art der Rückkehr, danach fragt die Seite nicht beim Endpunkt nach."""
    vorher = len(_abrufe_280(seite, pfad))
    for ereignis in RUECKKEHR_280:
        await _zurueck_280(seite, ereignis)
    await seite.wait_for_timeout(800)
    assert _abrufe_280(seite, pfad)[vorher:] == []


async def _warte_280(liste, was="Nachfrage"):
    for _ in range(100):
        if liste:
            return
        await asyncio.sleep(0.05)
    raise AssertionError(f"{was} kam nie")


@pytest.mark.parametrize("ereignis", ["visibilitychange", "focus", "online"])
async def test_280_ac1_neuer_anhang_nach_rueckkehr_ohne_neuladen(anhaenge_seite, ereignis):
    """AC-1: GIVEN die Aufgabenliste mit drei erfundenen Anhängen ist geladen WHEN der Dienst einen neuen Anhang hat und
    die App zurückkehrt (visibilitychange/focus/online) THEN steht er ohne Neuladen der Seite in der Liste, die Zahl in
    der Navigation stimmt."""
    seite = await anhaenge_seite()
    await expect(anhang_zeilen(seite)).to_have_count(3)
    await expect(seite.locator(ZAHL)).to_have_text("3")
    await seite.evaluate("window.ohneNeuladen280 = true")
    _anhang_dazu_280(seite.m)
    await _zurueck_280(seite, ereignis)
    await expect(anhang_zeilen(seite)).to_have_count(4)
    await expect(anhang_zeile(seite, "Beispiel Druckerei GmbH")).to_be_visible()
    await expect(seite.locator(ZAHL)).to_have_text("4")
    assert await seite.evaluate("window.ohneNeuladen280 === true")
    await expect(seite.locator("#fehler")).to_be_hidden()


async def test_280_ac2_neuer_beleg_nach_rueckkehr(belege_seite):
    """AC-2: GIVEN die Belegliste mit drei erfundenen Belegen WHEN ein neuer Beleg im Archiv liegt und die App
    zurückkehrt THEN steht er ohne Neuladen in der Belegliste."""
    from test_dienst import _beleg_dazu_280

    seite = await belege_seite()
    await expect(seite.locator("#belegListe .zeile")).to_have_count(3)
    await _gezaehlt_280(seite)
    await seite.evaluate("window.ohneNeuladen280 = true")
    _beleg_dazu_280(seite.bestand)
    await _zurueck_280(seite)
    await expect(seite.locator("#belegListe .zeile")).to_have_count(4)
    await expect(zeile(seite, "Beispiel Druckerei GmbH")).to_be_visible()
    assert await seite.evaluate("window.ohneNeuladen280 === true")


async def _umschreiben_280(seite, pfad, aendern):
    """Route vor dem Dienst: holt die echte Antwort (ohne `seit`), ändert sie mit `aendern(daten)`, setzt `stand` über den
    Inhalt und antwortet bei gleichem `seit` mit 304 (wie der Dienst nach #280)."""
    import hashlib
    import urllib.parse

    async def bedienen(route):
        url = route.request.url
        echt = await route.fetch(url=url.split("?")[0])
        daten = await echt.json()
        daten.pop("stand", None)
        aendern(daten)
        stand = hashlib.sha256(json.dumps(daten, sort_keys=True).encode()).hexdigest()[:16]
        if urllib.parse.parse_qs(urllib.parse.urlparse(url).query).get("seit") == [stand]:
            await route.fulfill(status=304, headers={"Cache-Control": "no-store"}, body="")
        else:
            await route.fulfill(status=200, headers={"Cache-Control": "no-store"}, json={**daten, "stand": stand})

    await seite.route(re.compile(re.escape(pfad) + r"(\?.*)?$"), bedienen)


async def test_280_ac2_uebergabe_neuer_stand_gewaehltes_quartal_bleibt(uebergabe_seite):
    """AC-2: GIVEN die Übergabe mit den Quartalen 2026-4 und 2027-1, gewählt ist 2027-1 (nicht das vorgewählte)
    WHEN sich die Zahlen von 2027-1 im Dienst ändern und die App zurückkehrt THEN zeigt sie den neuen Stand und
    2027-1 bleibt gewählt."""
    from conftest import JETZT_05_01_2027

    aenderung = {}

    def aendern(daten):
        for q in daten["quartale"]:
            q["kommt"].update(aenderung.get(q["quartal"], {}))

    async def vorher(seite):
        await _umschreiben_280(seite, "/api/uebergabe", aendern)

    seite = await uebergabe_seite(jetzt=JETZT_05_01_2027, zusatz=[(70001, 6805, "401", 5000, "2027-01-03", "sicher")],
                                  pfad="/#uebergabe", vorher=vorher)
    await expect(seite.locator("#uebergabe")).to_be_visible()
    await seite.locator("#reiter [data-q='2027-1']").click()
    await expect(seite.locator("#reiter [data-q='2027-1']")).to_have_attribute("aria-selected", "true")
    await _gezaehlt_280(seite)
    aenderung["2027-1"] = {"buchungen": 42}
    await _zurueck_280(seite)
    await expect(seite.locator("#kommtZeilen .kz b").first).to_have_text("42")
    await expect(seite.locator("#reiter [data-q='2027-1']")).to_have_attribute("aria-selected", "true")
    await expect(seite.locator("#reiter [data-q='2026-4']")).to_have_attribute("aria-selected", "false")


async def test_280_ac3_unveraendert_304_und_dieselben_knoten(anhaenge_seite):
    """AC-3: GIVEN die geladene Aufgabenliste und ihr `stand` WHEN die App ohne Änderung im Dienst zurückkehrt THEN fragt
    sie mit `?seit=<stand>`, der Dienst antwortet 304 und die Zeilen der Liste sind dieselben DOM-Knoten."""
    import urllib.parse

    seite = await anhaenge_seite()
    await expect(anhang_zeilen(seite)).to_have_count(3)
    stand = await seite.evaluate("fetch('/api/aufgaben').then(r => r.json()).then(d => d.stand ?? null)")
    assert stand, "die Antwort trägt keinen stand"
    await seite.evaluate("document.querySelectorAll('#anhangZeilen .zeile, #anhang h2').forEach(z => z.dataset.p280 = 'alt')")
    async with seite.expect_response(lambda r: urllib.parse.urlparse(r.url).path == "/api/aufgaben" and "seit=" in r.url,
                                     timeout=5000) as info:
        await _zurueck_280(seite)
    antwort = await info.value
    assert antwort.status == 304
    assert urllib.parse.parse_qs(urllib.parse.urlparse(antwort.url).query)["seit"] == [stand]
    await seite.wait_for_timeout(300)
    assert await seite.evaluate("[...document.querySelectorAll('#anhangZeilen .zeile, #anhang h2')].map(z => z.dataset.p280)") \
        == ["alt"] * 4


@pytest.mark.parametrize("groesse", [HANDY, BREIT])
async def test_280_ac4_gewaehlter_anhang_detail_und_suchtext_bleiben(anhaenge_seite, groesse):
    """AC-4: GIVEN ein gewählter Anhang (nicht der erste), offene Detailansicht und Suchtext WHEN ein neuer Anhang dazukommt
    und die App zurückkehrt THEN bleibt der Anhang gewählt, das Detail offen (auch in Handygröße), der Suchtext steht."""
    seite = await anhaenge_seite(groesse=groesse)
    await expect(anhang_zeilen(seite)).to_have_count(3)
    await seite.locator("#aufSuche").fill("Beispiel")
    await seite.locator("#aufSuche").blur()
    await anhang_zeile(seite, "Beispiel Bahn").click()
    await expect(seite.locator("#anhang h2")).to_have_text("Beispiel Bahn")
    _anhang_dazu_280(seite.m)
    await _zurueck_280(seite)
    await expect(anhang_zeilen(seite)).to_have_count(4)
    await expect(anhang_zeile(seite, "Beispiel Bahn")).to_have_class(re.compile(r"\bgewaehlt\b"))
    await expect(seite.locator("#anhang")).to_be_visible()
    await expect(seite.locator("#anhang h2")).to_have_text("Beispiel Bahn")
    await expect(seite.locator("#aufSuche")).to_have_value("Beispiel")
    if groesse == HANDY:
        await expect(seite.locator("body")).to_have_class(re.compile(r"\bbeleg-offen\b"))


@pytest.mark.parametrize("groesse", [HANDY, BREIT])
async def test_280_ac4_gewaehlte_zahlung_bleibt(anhaenge_seite, groesse):
    """AC-4: GIVEN die ältere von zwei erfundenen Zahlungen ist gewählt WHEN eine neuere Zahlung dazukommt und die App
    zurückkehrt THEN bleibt sie gewählt und ihr Detail offen."""
    from conftest import zahlung

    seite = await anhaenge_seite(zahlungen=zahlungen_beispiel(), groesse=groesse)
    await expect(zahlung_zeilen(seite)).to_have_count(2)
    await zahlung_waehlen(seite, 1)
    await expect(seite.locator("#zahlung")).to_contain_text("Beispiel Kunde GmbH")
    # neuer als Z-EIN (40 Tage), aber älter als 7 Tage: jüngere Zahlungen zeigt der Dienst noch nicht
    seite.m.zahlungen([zahlung("Z-280", tag_vor(20), -3300, "Beispiel Druckerei GmbH", "Rechnung D-280")])
    await _zurueck_280(seite)
    await expect(zahlung_zeilen(seite)).to_have_count(3)
    await expect(zahlung_zeilen(seite).filter(has_text="Beispiel Kunde GmbH")).to_have_class(re.compile(r"\bgewaehlt\b"))
    await expect(seite.locator("#zahlung")).to_be_visible()
    await expect(seite.locator("#zahlung")).to_contain_text("Beispiel Kunde GmbH")
    if groesse == HANDY:
        await expect(seite.locator("body")).to_have_class(re.compile(r"\bbeleg-offen\b"))


@pytest.mark.parametrize("groesse", [HANDY, BREIT])
async def test_280_ac4_gewaehlter_beleg_und_suchtext_bleiben(belege_seite, groesse):
    """AC-4: GIVEN in den Belegen Suchtext und ein gewählter Beleg (nicht der neueste) WHEN ein neuerer Beleg dazukommt und
    die App zurückkehrt THEN bleibt der Beleg gewählt, das Detail offen und der Suchtext steht."""
    from test_dienst import _beleg_dazu_280

    seite = await belege_seite(groesse=groesse)
    await expect(seite.locator("#belegListe .zeile")).to_have_count(3)
    await seite.locator("#suche").fill("Beispiel")
    await seite.locator("#suche").blur()
    await expect(seite.locator("#belegListe .zeile")).to_have_count(2)
    await zeile(seite, "Beispiel Hosting").click()
    await expect(seite.locator("#belegTitel")).to_contain_text("Beispiel Hosting")
    await _gezaehlt_280(seite)
    _beleg_dazu_280(seite.bestand)
    await _zurueck_280(seite)
    await expect(seite.locator("#belegListe .zeile")).to_have_count(3)
    await expect(zeile(seite, "Beispiel Hosting")).to_have_class(re.compile(r"\bgewaehlt\b"))
    await expect(seite.locator("#beleg")).to_be_visible()
    await expect(seite.locator("#belegTitel")).to_contain_text("Beispiel Hosting")
    await expect(seite.locator("#suche")).to_have_value("Beispiel")
    if groesse == HANDY:
        await expect(seite.locator("body")).to_have_class(re.compile(r"\bbeleg-offen\b"))


async def test_280_ac4_verschwundener_anhang_schliesst_das_detail_ohne_fehler(anhaenge_seite):
    """AC-4: GIVEN in Handygröße ist ein Anhang gewählt und sein Detail offen WHEN er im Dienst nicht mehr vorhanden ist
    und die App zurückkehrt THEN schließt das Detail, die Liste steht ohne ihn und ohne Fehlermeldung."""
    seite = await anhaenge_seite(groesse=HANDY)
    await expect(anhang_zeilen(seite)).to_have_count(3)
    await anhang_zeile(seite, "Beispiel Bahn").click()
    await expect(seite.locator("body")).to_have_class(re.compile(r"\bbeleg-offen\b"))
    _anhang_weg_280(seite.m, "reiseunterlagen.pdf")
    await _zurueck_280(seite)
    await expect(anhang_zeilen(seite)).to_have_count(2)
    await expect(seite.locator("body")).not_to_have_class(re.compile(r"\bbeleg-offen\b"))
    await expect(seite.locator("#anhangListe")).to_be_visible()
    await expect(anhang_zeile(seite, "Beispiel Bahn")).to_have_count(0)
    await expect(seite.locator("#fehler")).to_be_hidden()
    await expect(seite.get_by_role("alert")).to_have_count(0)


async def test_280_ac5_fokus_in_der_suche_fragt_nicht(anhaenge_seite):
    """AC-5: GIVEN der Fokus steht in der Suche der Aufgaben WHEN die App zurückkehrt THEN keine Anfrage an
    /api/aufgaben, das Bild bleibt; WHEN danach ohne Fokus THEN kommt der neue Stand."""
    seite = await anhaenge_seite()
    await expect(anhang_zeilen(seite)).to_have_count(3)
    await seite.locator("#aufSuche").focus()
    _anhang_dazu_280(seite.m)
    await _keine_nachfrage_280(seite)
    await expect(anhang_zeilen(seite)).to_have_count(3)
    await seite.locator("#aufSuche").blur()
    await _zurueck_280(seite)
    await expect(anhang_zeilen(seite)).to_have_count(4)


async def test_280_ac5_fokus_im_hinweisfeld_fragt_nicht(anhaenge_seite):
    """AC-5: GIVEN eine Zahlung ist gewählt und der Fokus steht im (leeren) Hinweisfeld WHEN die App zurückkehrt
    THEN keine Anfrage, die Zahl bleibt; WHEN danach ohne Fokus THEN kommt der neue Stand."""
    seite = await anhaenge_seite(zahlungen=zahlungen_beispiel())
    await zahlung_waehlen(seite, 0)
    await expect(seite.locator(ZAHL)).to_have_text("5")
    await hinweis_feld(seite).focus()
    _anhang_dazu_280(seite.m)
    await _keine_nachfrage_280(seite)
    await expect(seite.locator(ZAHL)).to_have_text("5")
    await hinweis_feld(seite).blur()
    await _zurueck_280(seite)
    await expect(seite.locator(ZAHL)).to_have_text("6")


async def test_280_ac5_text_im_hinweisfeld_ohne_fokus_fragt_nicht(anhaenge_seite):
    """AC-5: GIVEN im Hinweisfeld steht ungesendeter Text, der Fokus ist weg WHEN die App zurückkehrt THEN keine Anfrage,
    der Text bleibt; WHEN das Feld danach leer ist THEN kommt der neue Stand."""
    seite = await anhaenge_seite(zahlungen=zahlungen_beispiel())
    await zahlung_waehlen(seite, 0)
    await expect(seite.locator(ZAHL)).to_have_text("5")
    await hinweis_feld(seite).fill("Bitte bei der Druckerei nachfragen")
    await hinweis_feld(seite).blur()
    _anhang_dazu_280(seite.m)
    await _keine_nachfrage_280(seite)
    await expect(seite.locator(ZAHL)).to_have_text("5")
    await expect(hinweis_feld(seite)).to_have_value("Bitte bei der Druckerei nachfragen")
    await hinweis_feld(seite).fill("")
    await hinweis_feld(seite).blur()
    await _zurueck_280(seite)
    await expect(seite.locator(ZAHL)).to_have_text("6")


async def test_280_ac5_laufende_anfrage_fragt_nicht(anhaenge_seite):
    """AC-5: GIVEN Archivieren läuft noch (der Dienst antwortet nicht) WHEN die App zurückkehrt THEN keine Anfrage an
    /api/aufgaben; WHEN die Anfrage vorbei ist (Netzfehler) und die App erneut zurückkehrt THEN kommt der neue Stand."""
    seite = await anhaenge_seite()
    await expect(anhang_zeilen(seite)).to_have_count(3)
    gehalten = []

    async def halten(route):
        gehalten.append(route)

    await seite.route(re.compile(r"/api/aufgaben/[0-9a-f]{64}/archivieren$"), halten)
    await knopf(seite, "Archivieren").click()
    await _warte_280(gehalten, "Archivieren")
    _anhang_dazu_280(seite.m)
    await _keine_nachfrage_280(seite)
    await expect(anhang_zeilen(seite)).to_have_count(3)
    await gehalten[0].abort()
    await expect(knopf(seite, "Archivieren")).to_be_enabled()
    await _zurueck_280(seite)
    await expect(anhang_zeilen(seite)).to_have_count(4)


async def test_280_ac5_offene_pruefansicht_fragt_nicht(pruef_seite):
    """AC-5: GIVEN die Prüfansicht einer Buchung ist offen WHEN die App zurückkehrt THEN keine Anfrage an /api/aufgaben,
    die Prüfansicht bleibt; WHEN sie geschlossen ist und die App erneut zurückkehrt THEN kommt der neue Stand."""
    seite = await pruef_seite()
    await expect(buchung_zeilen(seite)).to_have_count(3)
    await oeffne_pruefen(seite)
    _anhang_dazu_280(seite.m)
    await _keine_nachfrage_280(seite)
    await expect(seite.locator("#pruefen")).to_be_visible()
    await seite.locator("#pruefZurueck").click()
    await expect(anhang_zeilen(seite)).to_have_count(1)
    _anhang_dazu_280(seite.m, name="druck-281.pdf", betreff="Rechnung D-281")
    await _zurueck_280(seite)
    await expect(anhang_zeilen(seite)).to_have_count(2)
    await expect(anhang_zeile(seite, "Rechnung D-281")).to_have_count(1)  # der Reiter bleibt bei den Buchungen


async def test_280_ac6_spaete_antwort_nach_ansichtswechsel_wird_verworfen(belege_seite):
    """AC-6: GIVEN die Belege sind offen, ein neuer Beleg liegt im Dienst, die Antwort des stillen Nachfragens hängt
    WHEN vorher zu den Aufgaben gewechselt wird und die Antwort danach kommt THEN bleibt die Ansicht bei den Aufgaben."""
    from test_dienst import _beleg_dazu_280

    async def langsam(seite):  # #324: das Zählen der Aufgaben läuft nach dem Belegladen noch (wie auf einem trägen Rechner)
        async def spaet(route):
            await asyncio.sleep(1.5)
            await route.continue_()

        await seite.route(re.compile(r"/api/aufgaben$"), spaet)

    seite = await belege_seite(vorher=langsam)
    await expect(seite.locator("#belegListe .zeile")).to_have_count(3)
    await _gezaehlt_280(seite)  # #324: `frisch` fragt nicht nach, solange noch ein Abruf läuft
    gehalten = []

    async def halten(route):
        gehalten.append(route)

    await seite.route(re.compile(r"/api/belege\?(.*&)?seit="), halten)
    _beleg_dazu_280(seite.bestand)
    await _zurueck_280(seite)
    await _warte_280(gehalten)
    await seite.locator("#nav").get_by_role("link", name="Aufgaben").click()
    await expect(seite.locator("#leer strong")).to_have_text("Alles erledigt")
    await gehalten[0].continue_()
    await seite.wait_for_timeout(800)
    await expect(seite.locator("#leer")).to_be_visible()
    await expect(seite.locator("#belege")).to_be_hidden()
    await expect(seite.locator("#navAufgaben")).to_have_attribute("aria-current", "page")


async def test_280_ac6_netzfehler_beim_nachfragen_ohne_fehlerzeile(anhaenge_seite):
    """AC-6: GIVEN die geladene Aufgabenliste WHEN das stille Nachfragen am Netz scheitert THEN keine Fehlerzeile und
    die Liste bleibt, wie sie war."""
    seite = await anhaenge_seite()
    await expect(anhang_zeilen(seite)).to_have_count(3)
    gescheitert = []

    async def abbrechen(route):
        gescheitert.append(route.request.url)
        await route.abort()

    await seite.route(re.compile(r"/api/aufgaben\?(.*&)?seit="), abbrechen)
    _anhang_dazu_280(seite.m)
    await _zurueck_280(seite)
    await _warte_280(gescheitert)
    await seite.wait_for_timeout(500)
    await expect(seite.locator("#fehler")).to_be_hidden()
    await expect(seite.locator("#anhaenge")).to_be_visible()
    await expect(anhang_zeilen(seite)).to_have_count(3)


async def test_280_ac7_im_hintergrund_keine_nachfrage(anhaenge_seite):
    """AC-7: GIVEN die Seite ist nicht sichtbar (visibilityState hidden) WHEN visibilitychange, focus oder online kommt
    THEN fragt sie nicht nach; WHEN sie wieder sichtbar wird THEN kommt der neue Stand."""
    seite = await anhaenge_seite()
    await expect(anhang_zeilen(seite)).to_have_count(3)
    _anhang_dazu_280(seite.m)
    await seite.evaluate(SICHT_280, "hidden")
    await _keine_nachfrage_280(seite)
    await expect(anhang_zeilen(seite)).to_have_count(3)
    await seite.evaluate(SICHT_280, "visible")
    await _zurueck_280(seite)
    await expect(anhang_zeilen(seite)).to_have_count(4)


# ---- #266: Konto-Menü mit Version und „Was ist neu“ (docs/specs/fast/konto-menue.md) -------------------------------
# Der Knopf „Konto“ ersetzt „Abmelden“ in der Kopfzeile; das Menü trägt oben das Versionswort, darunter „Was ist neu“,
# „Claude“ und „Abmelden“. Versionswörter und Notizen in diesen Fällen sind erfunden.

VERSION_ZEILE = "So heißt die Version, die du gerade benutzt."
WAS_IST_NEU = re.compile(r"^\s*Was ist neu")  # der Pfeil „›“ dahinter gehört nicht zum Namen
INSTALLIEREN_316 = "Als App installieren"  # #316 (BED-09): Menüpunkt zwischen „Claude“ und „Was ist neu“
PUNKT_316 = re.compile(r"^\s*Als App installieren\s*$")
PUNKT_510 = re.compile(r"^\s*Tastenkürzel \?\s*$")  # #510: zwischen „Claude“ und „Als App installieren“


def konto_knopf(seite):
    return seite.get_by_role("button", name="Konto", exact=True)


def konto_menue(seite):
    return seite.get_by_role("menu")


def menuepunkt(seite, name):
    if name == "Was ist neu":
        return seite.get_by_role("menuitem", name=WAS_IST_NEU)
    return seite.get_by_role("menuitem", name=name, exact=True)


async def konto_oeffnen(seite):
    """Klick auf „Konto“; gibt das sichtbare Menü zurück."""
    await konto_knopf(seite).click()
    menue = konto_menue(seite)
    await expect(menue).to_be_visible()
    return menue


async def abmelden_waehlen(seite):
    """Wie früher der Klick auf „Abmelden“, jetzt über das Konto-Menü."""
    if await konto_knopf(seite).get_attribute("aria-expanded") != "true":
        await konto_oeffnen(seite)
    await menuepunkt(seite, "Abmelden").click()


async def kurz_warten_266(seite):
    await seite.wait_for_timeout(300)


def notizen_266():
    """Drei erfundene Notizen, die mittlere mit zwei Punkten; der echte Katalog ohne seine eigenen Notizen."""
    texte = {k: v for k, v in texte_de.TEXTE.items() if not re.match(r"notiz\.\d+\.", k)}
    texte.update({"notiz.1.satz": satz_238(1), "notiz.2.satz": satz_238(2), "notiz.2.punkt.1": punkt_238(2, 1),
                  "notiz.2.punkt.2": punkt_238(2, 2), "notiz.3.satz": satz_238(3)})
    return texte


EIGENE_TEXTE_266 = """(d) => [...d.querySelectorAll('*')].map(e => [
    [...e.childNodes].filter(n => n.nodeType === 3).map(n => n.textContent).join('').replace(/\\s+/g, ' ').trim(),
    Number(getComputedStyle(e).fontWeight)]).filter(([t]) => t)"""


async def neu_dialog_oeffnen(seite):
    await konto_oeffnen(seite)
    await menuepunkt(seite, "Was ist neu").click()
    dialog = seite.get_by_role("dialog", name="Was ist neu")
    await expect(dialog).to_be_visible()
    return dialog


async def test_266_ac1_knopf_konto_statt_abmelden_in_der_kopfzeile(buehne):
    seite = await buehne(DESKTOP)
    await expect(seite.locator("#leer strong")).to_have_text("Alles erledigt")
    kopf = seite.locator("header")
    konto = kopf.get_by_role("button", name="Konto", exact=True)
    await expect(konto).to_be_visible()
    await expect(konto).to_have_attribute("aria-haspopup", "menu")
    await expect(konto).to_have_attribute("aria-expanded", "false")
    ziel = await konto.get_attribute("aria-controls")
    assert ziel, "aria-controls fehlt"
    await expect(seite.locator(f"#{ziel}")).to_have_attribute("role", "menu")
    await expect(kopf.get_by_role("button", name="Abmelden", exact=True)).to_have_count(0)
    await expect(seite.get_by_role("menuitem")).to_have_count(0)  # das Menü ist zu
    kasten = await konto.bounding_box()
    assert kasten["x"] > DESKTOP[0] / 2 and kasten["y"] < 80  # oben rechts
    # Ohne Anmeldung kein Konto, wie früher kein „Abmelden“.
    ohne = await buehne(DESKTOP, anmelden=False)
    await expect(ohne.locator("h1")).to_have_text("Anmelden")
    await expect(konto_knopf(ohne)).to_be_hidden()


async def test_266_ac2_menue_mit_versionskopf_und_drei_punkten(buehne, monkeypatch):
    monkeypatch.setattr(dienst, "STAND_DER_APP", stand_von("konto"))
    wort = versionswort.name(stand_von("konto"))
    seite = await buehne(DESKTOP)
    await expect(seite.locator("#leer strong")).to_have_text("Alles erledigt")
    await helfer_bereit(seite)  # #237 K4: erst mit angemeldetem Helfer ist der Versionsknopf der erste Punkt
    menue = await konto_oeffnen(seite)
    await expect(konto_knopf(seite)).to_have_attribute("aria-expanded", "true")
    await expect(menue.get_by_text("Version", exact=True)).to_be_visible()
    await expect(menue.get_by_text(wort, exact=True)).to_be_visible()
    await expect(menue.get_by_text(VERSION_ZEILE, exact=True)).to_be_visible()
    farbe = await menue.get_by_text(wort, exact=True).evaluate("e => getComputedStyle(e).color")
    assert farbe == AKZENT["hell"]
    await expect(menue.get_by_role("menuitem")).to_have_text([re.compile(r"^\s*Auf Neueres prüfen\s*$"),  # #237 K4
                                                              re.compile(r"^\s*Claude\s*$"), PUNKT_510, PUNKT_316,  # #316 BED-09
                                                              WAS_IST_NEU, re.compile(r"^\s*Abmelden\s*$")])
    # Der Kopf ist kein Menüpunkt und steht über den Punkten; das Menü steht rechtsbündig unter dem Knopf.
    kopf = await menue.get_by_text(wort, exact=True).bounding_box()
    erster = await menuepunkt(seite, "Was ist neu").bounding_box()
    assert kopf["y"] + kopf["height"] <= erster["y"]
    knopf, kasten = await konto_knopf(seite).bounding_box(), await menue.bounding_box()
    assert kasten["y"] >= knopf["y"] + knopf["height"] - 1
    assert abs((kasten["x"] + kasten["width"]) - (knopf["x"] + knopf["width"])) <= 2
    assert await seite.evaluate(KEIN_SEITLICHES_ROLLEN)


async def test_266_ac3_tastatur_oeffnen_wandern_und_esc(buehne):
    seite = await buehne(DESKTOP)
    await expect(seite.locator("#leer strong")).to_have_text("Alles erledigt")
    await helfer_bereit(seite)  # #237 K4: erst mit angemeldetem Helfer ist der Versionsknopf der erste Punkt
    konto, menue = konto_knopf(seite), konto_menue(seite)
    # #237 K4: mit Helfer ist der Versionsknopf der erste Punkt.
    # Enter öffnet, Fokus auf dem ersten Punkt; Pfeil runter wandert; Esc schließt und gibt den Fokus zurück.
    await konto.focus()
    await seite.keyboard.press("Enter")
    await expect(menuepunkt(seite, V_PRUEFEN)).to_be_focused()
    await expect(konto).to_have_attribute("aria-expanded", "true")
    await seite.keyboard.press("ArrowDown")  # #316 BED-09: Claude, Als App installieren, Was ist neu, Abmelden
    await expect(menuepunkt(seite, "Claude")).to_be_focused()
    await seite.keyboard.press("ArrowDown")
    await expect(menuepunkt(seite, "Tastenkürzel ?")).to_be_focused()  # #510
    await seite.keyboard.press("ArrowDown")
    await expect(menuepunkt(seite, INSTALLIEREN_316)).to_be_focused()
    await seite.keyboard.press("ArrowDown")
    await expect(menuepunkt(seite, "Was ist neu")).to_be_focused()
    await seite.keyboard.press("ArrowDown")
    await expect(menuepunkt(seite, "Abmelden")).to_be_focused()
    await seite.keyboard.press("ArrowDown")  # umlaufend
    await expect(menuepunkt(seite, V_PRUEFEN)).to_be_focused()
    await seite.keyboard.press("ArrowUp")  # umlaufend rückwärts
    await expect(menuepunkt(seite, "Abmelden")).to_be_focused()
    await seite.keyboard.press("Home")
    await expect(menuepunkt(seite, V_PRUEFEN)).to_be_focused()
    await seite.keyboard.press("End")
    await expect(menuepunkt(seite, "Abmelden")).to_be_focused()
    await seite.keyboard.press("Escape")
    await expect(menue).to_be_hidden()
    await expect(konto).to_have_attribute("aria-expanded", "false")
    await expect(konto).to_be_focused()
    # Leertaste öffnet ebenso.
    await seite.keyboard.press(" ")
    await expect(menuepunkt(seite, V_PRUEFEN)).to_be_focused()
    await seite.keyboard.press("Escape")
    await expect(konto).to_be_focused()
    # Pfeil runter auf dem Knopf: erster Punkt; Pfeil hoch: letzter Punkt.
    await seite.keyboard.press("ArrowDown")
    await expect(menuepunkt(seite, V_PRUEFEN)).to_be_focused()
    await seite.keyboard.press("Escape")
    await expect(konto).to_be_focused()
    await seite.keyboard.press("ArrowUp")
    await expect(menuepunkt(seite, "Abmelden")).to_be_focused()
    await seite.keyboard.press("ArrowDown")
    await expect(menuepunkt(seite, V_PRUEFEN)).to_be_focused()
    await seite.keyboard.press("Escape")
    await expect(menue).to_be_hidden()
    await expect(konto).to_be_focused()


async def test_266_ac4_klick_ausserhalb_und_tab_schliessen_kuerzel_ruhen(buehne):
    seite = await buehne(DESKTOP)  # #237 K4: mit Helfer ist der Versionsknopf der erste Punkt
    await expect(seite.locator("#leer strong")).to_have_text("Alles erledigt")
    await helfer_bereit(seite)  # #237 K4: erst mit angemeldetem Helfer ist der Versionsknopf der erste Punkt
    hilfe = seite.get_by_role("dialog", name="Tastenkürzel")
    await hilfe_oeffnen(seite)  # die Seite nimmt Tasten an (WebKit, siehe #236 Rückfall)
    await seite.keyboard.press("Escape")
    await expect(hilfe).to_be_hidden()
    konto, menue = konto_knopf(seite), konto_menue(seite)
    # Klick außerhalb
    await konto_oeffnen(seite)
    await seite.locator("#leer").click()
    await expect(menue).to_be_hidden()
    await expect(konto).to_have_attribute("aria-expanded", "false")
    # Tab
    await konto.focus()
    await seite.keyboard.press("Enter")
    await expect(menuepunkt(seite, V_PRUEFEN)).to_be_focused()
    await seite.keyboard.press("Tab")
    await expect(menue).to_be_hidden()
    await expect(konto).to_have_attribute("aria-expanded", "false")
    # Bei offenem Menü öffnet ? kein Blatt.
    await konto.focus()
    await seite.keyboard.press("Enter")
    await expect(menuepunkt(seite, V_PRUEFEN)).to_be_focused()
    await seite.keyboard.press("?")
    await kurz_warten_266(seite)
    await expect(hilfe).to_be_hidden()
    await seite.keyboard.press("Escape")
    await expect(menue).to_be_hidden()


@pytest.mark.parametrize("wie", ["klick", "enter"])
async def test_266_ac5_abmelden_aus_dem_menue(buehne, wie):
    seite = await buehne(DESKTOP)
    await expect(seite.locator("#leer strong")).to_have_text("Alles erledigt")
    async with seite.expect_request(lambda a: a.url.endswith("/api/anmeldung/abmelden")):
        if wie == "klick":
            await konto_oeffnen(seite)
            await menuepunkt(seite, "Abmelden").click()
        else:
            await konto_knopf(seite).focus()
            await seite.keyboard.press("ArrowUp")
            await expect(menuepunkt(seite, "Abmelden")).to_be_focused()
            await seite.keyboard.press("Enter")
    await expect(seite.locator("h1")).to_have_text("Anmelden")
    await expect(konto_knopf(seite)).to_be_hidden()
    assert await seite.evaluate(STATUS_AUFGABEN) == 401


async def test_266_ac6_was_ist_neu_zeigt_alle_notizen_neueste_zuerst(buehne, monkeypatch):
    monkeypatch.setattr(texte_de, "TEXTE", notizen_266())
    seite = await buehne(DESKTOP)
    await expect(seite.locator("#leer strong")).to_have_text("Alles erledigt")
    dialog = await neu_dialog_oeffnen(seite)
    await expect(konto_menue(seite)).to_be_hidden()
    await expect(dialog.get_by_role("heading", name="Was ist neu", exact=True)).to_be_visible()
    await expect(dialog.get_by_text("Neueste Version zuerst.", exact=True)).to_be_visible()
    await expect(dialog.get_by_role("button", name="Schließen", exact=True)).to_be_visible()
    await expect(dialog.get_by_text("Diese Version", exact=True)).to_have_count(1)
    texte = await dialog.evaluate(EIGENE_TEXTE_266)
    reihe = [t for t, _ in texte if t.startswith("Beispiel:") or t == "Diese Version"]
    erwartet = [satz_238(3), satz_238(2), punkt_238(2, 1), punkt_238(2, 2), satz_238(1)]
    assert [t for t in reihe if t != "Diese Version"] == erwartet
    assert reihe.index("Diese Version") < reihe.index(satz_238(2))  # nur die höchste trägt die Marke
    gewicht = dict(texte)
    for n in (1, 2, 3):
        assert gewicht[satz_238(n)] >= 600, n  # der Satz fett
    await expect(dialog.locator("li")).to_have_text([punkt_238(2, 1), punkt_238(2, 2)])  # Punkte als Liste


async def test_266_ac7_schliessen_mit_esc_und_knopf_fokus_auf_konto_merker_bleibt(buehne, monkeypatch):
    monkeypatch.setattr(texte_de, "TEXTE", notizen_266())
    seite = await buehne(DESKTOP)
    await expect(seite.locator("#leer strong")).to_have_text("Alles erledigt")
    await merker_abwarten_238(seite, "3")
    vorher = await seite.evaluate(MERKER_LESEN_238)
    dialog = await neu_dialog_oeffnen(seite)
    await seite.keyboard.press("Escape")
    await expect(dialog).to_be_hidden()
    await expect(konto_knopf(seite)).to_be_focused()
    assert await seite.evaluate(MERKER_LESEN_238) == vorher
    dialog = await neu_dialog_oeffnen(seite)
    await dialog.get_by_role("button", name="Schließen", exact=True).click()
    await expect(dialog).to_be_hidden()
    await expect(konto_knopf(seite)).to_be_focused()
    assert await seite.evaluate(MERKER_LESEN_238) == vorher


async def test_266_ac8_ohne_wort_ohne_kopf_punkte_bedienbar(aiohttp_server, aiohttp_unused_port, browser, buha):
    server, adresse = await dienst_starten(aiohttp_server, aiohttp_unused_port, buha)
    kontext = await browser.new_context(viewport={"width": DESKTOP[0], "height": DESKTOP[1]}, locale="de-DE",
                                        service_workers="block")
    await buha.anmelden_im_browser(kontext, adresse)
    seite = await kontext.new_page()
    await seite.route("**/api/version", lambda r: r.abort())
    await seite.goto(adresse + "/")
    await expect(seite.locator("#leer strong")).to_have_text("Alles erledigt")
    menue = await konto_oeffnen(seite)
    await kurz_warten_266(seite)
    await expect(menue.get_by_text("Version", exact=True)).to_be_hidden()
    await expect(menue.get_by_text(VERSION_ZEILE, exact=True)).to_be_hidden()
    await expect(menue.get_by_role("menuitem")).to_have_text([re.compile(r"^\s*Claude\s*$"), PUNKT_510, PUNKT_316,  # #316
                                                              WAS_IST_NEU, re.compile(r"^\s*Abmelden\s*$")])
    await menuepunkt(seite, "Was ist neu").click()
    dialog = seite.get_by_role("dialog", name="Was ist neu")
    await expect(dialog).to_be_visible()
    await seite.keyboard.press("Escape")
    await expect(dialog).to_be_hidden()
    await abmelden_waehlen(seite)
    await expect(seite.locator("h1")).to_have_text("Anmelden")
    await kontext.close()


async def test_266_ac9_tastenkuerzel_blatt_ohne_versionswort(buehne):
    seite = await buehne(DESKTOP)
    await expect(seite.locator("#leer strong")).to_have_text("Alles erledigt")
    await helfer_bereit(seite)
    wort = versionswort.name(dienst.STAND_DER_APP)
    menue = await konto_oeffnen(seite)
    await expect(menue.get_by_text(wort, exact=True)).to_be_visible()  # das Wort ist geladen
    await seite.keyboard.press("Escape")
    await expect(menue).to_be_hidden()
    dialog = await hilfe_oeffnen(seite)
    await expect(dialog.get_by_text(wort)).to_have_count(0)
    await expect(dialog.get_by_text(VERSION_ZEILE)).to_have_count(0)


async def test_266_klarstellung_verborgene_menuepunkte_werden_uebersprungen(buehne):
    seite = await buehne(DESKTOP)  # #237 K4: mit Helfer ist der Versionsknopf der erste Punkt
    await expect(seite.locator("#leer strong")).to_have_text("Alles erledigt")
    await helfer_bereit(seite)  # #237 K4: erst mit angemeldetem Helfer ist der Versionsknopf der erste Punkt
    konto = konto_knopf(seite)
    # Wie #237 später: ein Block mit eigenem Menüpunkt in einem verborgenen Vorfahren vor dem ersten Punkt, dazu ein
    # selbst verborgener Punkt vor „Abmelden“.
    await konto.evaluate("""k => {
        const m = document.getElementById(k.getAttribute('aria-controls'));
        const punkte = m.querySelectorAll('[role=menuitem]');
        const block = document.createElement('div'); block.hidden = true;
        const a = document.createElement('button'); a.type = 'button'; a.setAttribute('role', 'menuitem');
        a.textContent = 'Probe verborgen A'; block.append(a);
        punkte[0].parentNode.insertBefore(block, punkte[0]);
        const b = document.createElement('button'); b.type = 'button'; b.setAttribute('role', 'menuitem');
        b.textContent = 'Probe verborgen B'; b.hidden = true;
        const letzter = punkte[punkte.length - 1];
        letzter.parentNode.insertBefore(b, letzter);
    }""")
    fokus = "() => document.activeElement.textContent.trim()"
    await konto.focus()
    await seite.keyboard.press("Enter")
    await expect(menuepunkt(seite, V_PRUEFEN)).to_be_focused()
    await seite.keyboard.press("ArrowUp")
    await expect(menuepunkt(seite, "Abmelden")).to_be_focused()
    await seite.keyboard.press("ArrowUp")
    await expect(menuepunkt(seite, "Was ist neu")).to_be_focused()  # #316: „Was ist neu“ steht jetzt vor „Abmelden“
    await seite.keyboard.press("ArrowDown")
    await expect(menuepunkt(seite, "Abmelden")).to_be_focused()
    await seite.keyboard.press("ArrowDown")
    await expect(menuepunkt(seite, V_PRUEFEN)).to_be_focused()
    await seite.keyboard.press("End")
    await expect(menuepunkt(seite, "Abmelden")).to_be_focused()
    await seite.keyboard.press("Home")
    await expect(menuepunkt(seite, V_PRUEFEN)).to_be_focused()
    assert not (await seite.evaluate(fokus)).startswith("Probe")
    await seite.keyboard.press("Escape")
    await expect(konto).to_be_focused()
    await seite.keyboard.press("ArrowUp")
    await expect(menuepunkt(seite, "Abmelden")).to_be_focused()
    await seite.keyboard.press("Escape")


@pytest.mark.parametrize("wie", ["klick", "enter"])
async def test_266_klarstellung_claude_im_menue_oeffnet_das_fenster(buehne, wie):
    seite = await buehne(DESKTOP)
    await expect(seite.locator("#leer strong")).to_have_text("Alles erledigt")
    await konto_oeffnen(seite)
    claude = menuepunkt(seite, "Claude")
    await expect(claude).to_have_attribute("data-oeffnet", "claude")
    await expect(claude).to_have_text(texte_de.TEXTE["claude.titel"])
    if wie == "klick":
        await claude.click()
    else:
        await claude.focus()
        await seite.keyboard.press("Enter")
    fenster = seite.locator("dialog#claude")
    await expect(fenster).to_have_attribute("open", "")
    await expect(seite.get_by_role("dialog", name="Claude", exact=True)).to_be_visible()
    await expect(konto_menue(seite)).to_be_hidden()
    await expect(konto_knopf(seite)).to_have_attribute("aria-expanded", "false")
    await seite.keyboard.press("Escape")
    await expect(fenster).to_be_hidden()
    await expect(konto_knopf(seite)).to_be_focused()


def test_266_texte_im_katalog_und_nicht_in_app_js():
    # Lösung 8 / Sichtbare Texte: die neuen Wortlaute wörtlich im Katalog, keiner davon in app.js.
    erwartet = {"konto.knopf": "Konto", "konto.version": "Version", "konto.neu": "Was ist neu",
                "neu.liste.titel": "Was ist neu", "neu.liste.zeile": "Neueste Version zuerst.",
                "neu.liste.diese": "Diese Version"}
    assert {k: texte_de.TEXTE.get(k) for k in erwartet} == erwartet
    quelle = (dienst.WEB / "app.js").read_text(encoding="utf-8")
    for wort in ("Was ist neu", "Neueste Version zuerst", "Diese Version"):
        assert wort not in quelle, wort
    for wort in ("Konto", "Version"):
        assert not any(q + wort + q in quelle for q in "'\"`"), wort


def test_266_index_html_ohne_doppelte_ids():
    # Adversary F001: „Was ist neu“ trug die id von „+ Weiteres Konto“; jede id darf nur einmal vorkommen.
    ids = re.findall(r'\sid="([^"]+)"', (dienst.WEB / "index.html").read_text(encoding="utf-8"))
    assert ids and sorted({i for i in ids if ids.count(i) > 1}) == []


async def test_266_ac4_tab_im_menue_geht_vom_knopf_aus_weiter(belege_seite):
    # Adversary F002: Tab schließt das Menü, der Fokus springt vom Konto-Knopf weiter, nicht auf die Seite (BODY).
    seite = await belege_seite()
    await expect(seite.locator("#belegListe .zeile")).to_have_count(3)
    konto = konto_knopf(seite)
    imkonto = "() => document.activeElement === document.body || !!document.activeElement.closest('#konto')"
    # WebKit springt mit Tab nur zwischen Eingabefeldern (wie Safari ohne „Mit Tab alle Elemente“): rückwärts vor „Konto“
    # liegen nur Knöpfe und Verweise, darum Shift+Tab nur in Chromium.
    tasten = ("Tab", "Shift+Tab") if seite.context.browser.browser_type.name == "chromium" else ("Tab",)
    for taste in tasten:
        await konto.focus()
        await seite.keyboard.press("Enter")
        await expect(menuepunkt(seite, "Claude")).to_be_focused()  # #316: ohne Helfer ist „Claude“ der erste Punkt
        await seite.keyboard.press(taste)
        await expect(konto_menue(seite)).to_be_hidden()
        assert not await seite.evaluate(imkonto), (taste, await seite.evaluate("document.activeElement.outerHTML.slice(0, 120)"))
    if len(tasten) == 2:
        await expect(seite.get_by_role("button", name=texte_de.TEXTE["geben.knopf"])).to_be_focused()  # das Element vor „Konto“


# ---- #237: „Auf Neueres prüfen“ und „Aktualisieren“ im Konto-Menü (docs/specs/fast/versionszeile-pruefen-aktualisieren.md)
# Kopie von Paula #25 (event-planer PR #32, dort Kopie von Friedas vier Fällen und Kotobas „wartet nach Später“). Die
# Stellschrauben sitzen als Test-Middleware im Dienst der Bühne (`helfer_dienst`), nicht im Dienst selbst: Das
# Umleiten durch Playwright erreicht die Prüfung des Service Workers nicht. Versionswörter sind erfunden.

V_PRUEFEN, V_LADEN = "Auf Neueres prüfen", "Aktualisieren"
V_PRUEFE, V_LAEDT = "Prüfe …", "Neue Version wird geladen …"
V_AKTUELL = "Aktuell: Es gibt keine neuere Version."
V_OFFLINE = "Ohne Netz nicht prüfbar."
V_FEHLER = "Gerade nicht prüfbar. Bitte später noch einmal."
V_DA = "Neue Version verfügbar: "
NACHSEHEN_OHNE_WARTEN = "void navigator.serviceWorker.getRegistration().then(r => r.update()).catch(() => {})"
HELFER_STAND = "navigator.serviceWorker.getRegistration().then(r => ({ laedt: !!r.installing, wartet: !!r.waiting }))"
LAGE_237 = """() => { const k = document.querySelector('#kontoKopf'), b = document.querySelector('#versionBlock'),
  s = document.querySelector('#versionStatus'), p = document.querySelector('#versionKnopf'),
  n = document.querySelector('#kontoNeuigkeiten'), a = document.querySelector('#versionAnsage');
  return { imMenue: !!b && !!b.closest('#kontoMenue') && b.contains(s) && b.contains(p),
    nachKopf: !!b && !!(k.compareDocumentPosition(b) & 4), vorNeu: !!b && !!(b.compareDocumentPosition(n) & 4),
    knopfNachStatus: !!s && !!p && !!(s.compareDocumentPosition(p) & 4), art: p && p.getAttribute('type'),
    rolle: p && p.getAttribute('role'), marke: p && s ? p.tagName + ' ' + s.tagName : null,
    live: s && s.getAttribute('aria-live'), statusRolle: s && s.getAttribute('role'), gruppe: b && b.getAttribute('role'),
    verborgen: s && s.getAttribute('aria-hidden'), ansage: a && a.getAttribute('aria-live'),
    ansageAussen: !!a && !a.closest('#kontoMenue') }; }"""  # K3: Ansage außerhalb des Menüs, sichtbare Zeile aria-hidden
# Schreibt jeden Zustand des Blocks mit: [Statuszeile, Menüpunkt, gesperrt].
MITSCHREIBEN_237 = """() => { window.__verlauf = [];
  const lesen = () => { const s = document.querySelector('#versionStatus'), k = document.querySelector('#versionKnopf');
    if (s && k) window.__verlauf.push([s.textContent.trim(), k.textContent.trim(), k.getAttribute('aria-disabled') === 'true']); };
  new MutationObserver(lesen).observe(document.querySelector('#kontoMenue'),
    { subtree: true, childList: true, characterData: true, attributes: true }); }"""
# Zählt, wie oft die Seite einem Helfer „uebernehmen“ schickt, und hält die Nachricht zurück; dazu fällt der Rückfall
# von 4 Sekunden in uebernehmen() weg, damit die Seite für die Prüfung stehen bleibt.
UEBERNEHMEN_ZAEHLEN_237 = """() => { window.__uebernehmen = 0; const echt = ServiceWorker.prototype.postMessage;
  ServiceWorker.prototype.postMessage = function (nachricht, ...rest) {
    if (nachricht && nachricht.typ === 'uebernehmen') { window.__uebernehmen++; return; }
    return echt.call(this, nachricht, ...rest); };
  const uhr = window.setTimeout;
  window.setTimeout = (f, ms, ...rest) => (ms === 4000 ? 0 : uhr(f, ms, ...rest)); }"""
# Hält die Anmeldung des Helfers zurück, bis der Test `window.__anmelden()` ruft.
ANMELDUNG_HALTEN = """() => { const sw = navigator.serviceWorker, echt = sw.register.bind(sw);
  const frei = new Promise(los => { window.__anmelden = los; });
  sw.register = (...angaben) => frei.then(() => echt(...angaben)); }"""


class HelferDienst:
    """Stellschrauben am Dienst der Bühne (Kopie von Paulas `helfer_dienst`): `sw.js` verzögern oder mit einem Fehler
    beantworten, eine Datei des Vorrats verzögern, Anfragen an `sw.js` zählen."""

    def __init__(self):
        self.verzoegerung = 0.0  # Sekunden, die eine Antwort auf sw.js liegen bleibt
        self.status = 200        # anderer Wert: sw.js antwortet mit diesem Fehler
        self.dateien = {}        # Datei unter /app/ -> Sekunden Verzögerung (langsames Laden einer neuen Fassung)
        self.anfragen = []       # je Anfrage an sw.js der Stand, den sie beim Eintreffen sah


@pytest.fixture
def helfer_dienst(monkeypatch):
    """Middleware im Dienst der Bühne; vor `versionen` anfordern, weil der Dienst beim Bauen entsteht."""
    from aiohttp import web

    stell = HelferDienst()
    echt = dienst.app_bauen

    async def liegen(anfrage, sekunden):
        ende = asyncio.get_running_loop().time() + sekunden
        while asyncio.get_running_loop().time() < ende:
            if anfrage.transport is None or anfrage.transport.is_closing():
                return  # der Browser hat aufgegeben oder der Test ist zu Ende
            await asyncio.sleep(0.05)

    def bauen(*args, **kwargs):
        app = echt(*args, **kwargs)

        @web.middleware
        async def stellschrauben(anfrage, handler):
            if anfrage.path == "/sw.js":
                stell.anfragen.append(dienst.STAND_DER_APP)
                if stell.status != 200:
                    return web.Response(status=stell.status, text="Erfundene Störung")
                antwort = await handler(anfrage)  # der Inhalt vom Eintreffen der Anfrage, auch wenn sie danach liegt
                if stell.verzoegerung:
                    await liegen(anfrage, stell.verzoegerung)
                return antwort
            if anfrage.path.startswith("/app/") and stell.dateien.get(anfrage.path[len("/app/"):]):
                await liegen(anfrage, stell.dateien[anfrage.path[len("/app/"):]])
            return await handler(anfrage)

        app.middlewares.append(stellschrauben)
        return app

    monkeypatch.setattr(dienst, "app_bauen", bauen)
    return stell


async def warte_bis_237(bedingung, sekunden=15):
    for _ in range(sekunden * 20):
        if bedingung():
            return
        await asyncio.sleep(0.05)
    raise AssertionError("Bedingung nie erfüllt")


def wort_237(name):
    return versionswort.name(stand_von(name))


async def version_block(seite):
    """Öffnet das Konto-Menü per Klick; gibt Statuszeile und Menüpunkt des Blocks zurück."""
    await konto_oeffnen(seite)
    status, knopf = seite.locator("#versionStatus"), seite.locator("#versionKnopf")
    await expect(knopf).to_be_visible()
    return status, knopf


async def gesperrt_237(knopf):
    await expect(knopf).to_have_attribute("aria-disabled", "true")
    assert not await knopf.evaluate("k => k.disabled")  # F1a: aria-disabled, nicht disabled (bleibt fokussierbar)


async def frei_237(knopf):
    await expect(knopf).not_to_have_attribute("aria-disabled", "true")
    assert not await knopf.evaluate("k => k.disabled")


async def test_237_ac1_block_unter_dem_versionskopf_vor_was_ist_neu(helfer_dienst, versionen):
    seite, _ = versionen
    helfer_dienst.anfragen.clear()
    status, knopf = await version_block(seite)
    menue = konto_menue(seite)
    await expect(knopf).to_have_text(V_PRUEFEN)
    await expect(status).to_have_text("")  # in Ruhe keine Statuszeile
    await frei_237(knopf)
    await expect(menue.get_by_role("menuitem")).to_have_text([re.compile(r"^\s*Auf Neueres prüfen\s*$"),
                                                              re.compile(r"^\s*Claude\s*$"), *([PUNKT_510] if await seite.locator("#tasten").is_visible() else []), PUNKT_316,  # #316
                                                              WAS_IST_NEU, re.compile(r"^\s*Abmelden\s*$")])
    assert await seite.evaluate(LAGE_237) == {"imMenue": True, "nachKopf": True, "vorNeu": True, "knopfNachStatus": True,
                                              "art": "button", "rolle": "menuitem", "marke": "BUTTON DIV",
                                              "live": None, "statusRolle": None, "gruppe": "group", "verborgen": "true",
                                              "ansage": "polite", "ansageAussen": True}
    await expect(seite.locator("#versionWort")).to_be_visible()  # der Kopf erscheint erst nach der Antwort des Helfers
    kopf = await seite.locator("#versionWort").bounding_box()
    assert kopf["y"] + kopf["height"] <= (await knopf.bounding_box())["y"]  # direkt unter dem Kopf
    assert (await knopf.bounding_box())["height"] >= 44
    await seite.wait_for_timeout(300)
    assert helfer_dienst.anfragen == []  # das Öffnen allein prüft nicht
    # Enter auf „Konto“: der Block ist der erste Menüpunkt.
    await konto_knopf(seite).click()
    await expect(menue).to_be_hidden()
    await konto_knopf(seite).focus()
    await seite.keyboard.press("Enter")
    await expect(knopf).to_be_focused()


async def test_237_ac1_tastatur_im_menue_mit_block(versionen):
    seite, _ = versionen
    konto, knopf = konto_knopf(seite), seite.locator("#versionKnopf")
    await konto.focus()
    await seite.keyboard.press("Enter")
    await expect(knopf).to_be_focused()
    await seite.keyboard.press("ArrowDown")
    await expect(menuepunkt(seite, "Claude")).to_be_focused()  # #316 BED-09: nach dem Block kommt „Claude“
    await seite.keyboard.press("ArrowUp")
    await expect(knopf).to_be_focused()
    await seite.keyboard.press("ArrowUp")  # umlaufend
    await expect(menuepunkt(seite, "Abmelden")).to_be_focused()
    await seite.keyboard.press("ArrowDown")
    await expect(knopf).to_be_focused()
    await seite.keyboard.press("End")
    await expect(menuepunkt(seite, "Abmelden")).to_be_focused()
    await seite.keyboard.press("Home")
    await expect(knopf).to_be_focused()
    await seite.keyboard.press("Escape")
    await expect(konto_menue(seite)).to_be_hidden()
    await expect(konto).to_be_focused()
    await seite.keyboard.press("ArrowDown")  # Pfeil runter auf dem Knopf: erster Punkt ist der Block
    await expect(knopf).to_be_focused()
    await seite.keyboard.press("Escape")


async def test_237_ac1_ohne_helfer_kein_block_menue_wie_266(aiohttp_server, aiohttp_unused_port, browser, buha):
    server, adresse = await dienst_starten(aiohttp_server, aiohttp_unused_port, buha)
    kontext = await browser.new_context(viewport={"width": DESKTOP[0], "height": DESKTOP[1]}, locale="de-DE",
                                        service_workers="block")
    await buha.anmelden_im_browser(kontext, adresse)
    seite = await kontext.new_page()
    await seite.goto(adresse + "/")
    await expect(seite.locator("#leer strong")).to_have_text("Alles erledigt")
    menue = await konto_oeffnen(seite)
    await kurz_warten_266(seite)
    await expect(seite.locator("#versionBlock")).to_have_count(1)  # das Markup steht da, bleibt aber verborgen
    await expect(seite.locator("#versionBlock")).to_be_hidden()
    await expect(menue.get_by_role("menuitem")).to_have_text([re.compile(r"^\s*Claude\s*$"), PUNKT_510, PUNKT_316,  # #316
                                                              WAS_IST_NEU, re.compile(r"^\s*Abmelden\s*$")])
    await konto_knopf(seite).click()
    await expect(menue).to_be_hidden()
    await konto_knopf(seite).focus()
    await seite.keyboard.press("Enter")
    await expect(menuepunkt(seite, "Claude")).to_be_focused()  # der verborgene Block wird übersprungen (#316: Claude zuerst)
    await seite.keyboard.press("ArrowUp")
    await expect(menuepunkt(seite, "Abmelden")).to_be_focused()
    await seite.keyboard.press("Escape")
    await kontext.close()


async def test_237_ac1_helfer_meldet_sich_nach_dem_oeffnen_an(versionen):
    seite, _ = versionen
    await seite.add_init_script(f"({ANMELDUNG_HALTEN})()")
    await seite.reload()
    await expect(seite.locator("#leer strong")).to_have_text("Alles erledigt")
    menue = await konto_oeffnen(seite)
    await kurz_warten_266(seite)
    await expect(seite.locator("#versionBlock")).to_have_count(1)
    await expect(seite.locator("#versionBlock")).to_be_hidden()  # noch kein Helfer: kein Block
    await seite.evaluate("window.__anmelden()")
    knopf = seite.locator("#versionKnopf")
    await expect(knopf).to_be_visible()
    await expect(knopf).to_have_text(V_PRUEFEN)
    await expect(seite.locator("#versionStatus")).to_have_text("")
    await expect(menue).to_be_visible()
    await frei_237(knopf)


@pytest.mark.parametrize("wie", ["klick", "enter", "leertaste"])
async def test_237_ac2_pruefen_sperrt_meldet_pruefe_menue_bleibt_offen(helfer_dienst, versionen, wie):
    seite, _ = versionen
    menue, knopf, status = konto_menue(seite), seite.locator("#versionKnopf"), seite.locator("#versionStatus")
    helfer_dienst.verzoegerung = 3
    helfer_dienst.anfragen.clear()
    if wie == "klick":
        await version_block(seite)
        await knopf.click()
    else:
        await konto_knopf(seite).focus()
        await seite.keyboard.press("Enter")
        await expect(knopf).to_be_focused()
        await seite.keyboard.press("Enter" if wie == "enter" else " ")
    await expect(status).to_have_text(V_PRUEFE, timeout=1000)
    await gesperrt_237(knopf)
    await expect(menue).to_be_visible()
    # WebKit fokussiert einen Knopf beim Klick nicht (wie Safari); den Fokus prüfen dort nur Enter und Leertaste.
    if wie != "klick" or seite.context.browser.browser_type.name == "chromium":
        await expect(knopf).to_be_focused()
    await warte_bis_237(lambda: len(helfer_dienst.anfragen) >= 1)
    # Ein Auslösen im gesperrten Zustand tut nichts.
    if wie == "klick":
        await knopf.click(force=True)
    else:
        await seite.keyboard.press("Enter" if wie == "enter" else " ")
    await seite.wait_for_timeout(1500)  # die Antwort liegt noch beim Dienst
    await expect(status).to_have_text(V_PRUEFE, timeout=500)
    await gesperrt_237(knopf)
    await expect(status).to_have_text(V_AKTUELL, timeout=20000)
    await frei_237(knopf)
    await expect(menue).to_be_visible()
    if wie != "klick":
        await expect(knopf).to_be_focused()
    await seite.wait_for_timeout(500)
    assert len(helfer_dienst.anfragen) == 2, helfer_dienst.anfragen  # der zweite Tipp hat nicht neu geprüft


async def test_237_ac3_ohne_neuen_stand_zwei_abrufe_dann_aktuell(helfer_dienst, versionen):
    seite, _ = versionen
    alt = await seite.evaluate(FRAGE_HELFER, "laeuft")
    status, knopf = await version_block(seite)
    helfer_dienst.anfragen.clear()
    await knopf.click()
    await expect(status).to_have_text(V_AKTUELL, timeout=15000)
    await expect(seite.locator("#versionAnsage")).to_have_text(V_AKTUELL)  # K3: dieselbe Meldung in der Ansage
    await expect(knopf).to_have_text(V_PRUEFEN)
    await frei_237(knopf)
    await expect(konto_menue(seite)).to_be_visible()
    await seite.wait_for_timeout(500)
    assert len(helfer_dienst.anfragen) == 2, helfer_dienst.anfragen
    assert await seite.evaluate(HELFER_STAND) == {"laedt": False, "wartet": False}
    assert await seite.evaluate(FRAGE_HELFER, "laeuft") == alt


async def test_237_ac4_neuer_stand_ein_abruf_laedt_dann_aktualisieren(helfer_dienst, versionen):
    seite, ausliefern = versionen
    status, knopf = await version_block(seite)
    await expect(knopf).to_have_text(V_PRUEFEN)
    ausliefern("eins")
    helfer_dienst.dateien = {"app.css": 1.0}  # das Laden dauert, damit der Zwischenstand sicher zu sehen ist
    helfer_dienst.anfragen.clear()
    await seite.evaluate(MITSCHREIBEN_237)
    await knopf.click()
    await expect(status).to_have_text(V_DA + wort_237("eins"), timeout=15000)
    await expect(knopf).to_have_text(V_LADEN)
    await frei_237(knopf)
    await expect(konto_menue(seite)).to_be_visible()
    await seite.wait_for_timeout(500)
    assert helfer_dienst.anfragen == [stand_von("eins")]  # keine zweite Prüfung, wenn schon etwas lädt
    assert await seite.evaluate(FRAGE_HELFER, "wartet") == stand_von("eins")
    verlauf = await seite.evaluate("window.__verlauf")
    assert [z for z in verlauf if z[0] == V_LAEDT and z[2]], verlauf  # „wird geladen“ bei gesperrtem Menüpunkt
    assert V_AKTUELL not in [z[0] for z in verlauf], verlauf


async def test_237_ac5_zusammengelegte_pruefung_findet_die_neue_fassung(helfer_dienst, versionen):
    seite, ausliefern = versionen
    status, knopf = await version_block(seite)
    await expect(knopf).to_have_text(V_PRUEFEN)
    helfer_dienst.verzoegerung = 3
    helfer_dienst.anfragen.clear()
    await seite.evaluate(NACHSEHEN_OHNE_WARTEN)
    await warte_bis_237(lambda: len(helfer_dienst.anfragen) >= 1)  # die laufende Prüfung hat sw.js im alten Stand gelesen
    ausliefern("eins")
    helfer_dienst.verzoegerung = 0
    await knopf.click()
    await expect(knopf).to_have_text(V_LADEN, timeout=30000)
    await expect(status).to_have_text(V_DA + wort_237("eins"))
    assert await seite.evaluate(FRAGE_HELFER, "wartet") == stand_von("eins")


async def test_237_ac6_ohne_netz_ohne_abruf(helfer_dienst, versionen):
    seite, _ = versionen
    status, knopf = await version_block(seite)
    helfer_dienst.anfragen.clear()
    await seite.context.set_offline(True)
    assert await seite.evaluate("!navigator.onLine")
    await knopf.click()
    await expect(status).to_have_text(V_OFFLINE)
    await expect(knopf).to_have_text(V_PRUEFEN)
    await frei_237(knopf)
    await seite.wait_for_timeout(500)
    assert helfer_dienst.anfragen == []
    await seite.context.set_offline(False)


async def test_237_ac7_stoerung_503_meldet_gerade_nicht_pruefbar(helfer_dienst, versionen):
    seite, _ = versionen
    status, knopf = await version_block(seite)
    helfer_dienst.status = 503
    helfer_dienst.anfragen.clear()
    await knopf.click()
    await expect(status).to_have_text(V_FEHLER, timeout=15000)
    await expect(knopf).to_have_text(V_PRUEFEN)
    await frei_237(knopf)
    assert helfer_dienst.anfragen  # die Seite hat wirklich angefragt
    assert await seite.evaluate(HELFER_STAND) == {"laedt": False, "wartet": False}


async def test_237_ac8_gescheitertes_laden_meldet_fehler_nie_aktuell(helfer_dienst, versionen):
    seite, ausliefern = versionen
    status, knopf = await version_block(seite)
    ausliefern("eins", fehlt="app.css")  # eine Datei des Vorrats fehlt: der Dienst antwortet mit 404
    await seite.evaluate(MITSCHREIBEN_237)
    await knopf.click()
    await expect(status).to_have_text(V_FEHLER, timeout=15000)
    await expect(knopf).to_have_text(V_PRUEFEN)
    await frei_237(knopf)
    assert await seite.evaluate(HELFER_STAND) == {"laedt": False, "wartet": False}
    verlauf = await seite.evaluate("window.__verlauf")
    assert V_AKTUELL not in [z[0] for z in verlauf], verlauf


@MIT_UHR
async def test_237_ac8_laden_laenger_als_90_sekunden_meldet_fehler(helfer_dienst, versionen):
    seite, ausliefern = versionen
    status, knopf = await version_block(seite)
    ausliefern("eins")
    helfer_dienst.dateien = {"app.css": 300}  # die Datei kommt in diesem Test nie an
    await seite.evaluate(MITSCHREIBEN_237)
    await knopf.click()
    await expect(status).to_have_text(V_LAEDT, timeout=15000)
    await gesperrt_237(knopf)
    await seite.clock.run_for(80_000)  # vor Ablauf der 90 s: es wird weiter gewartet
    await expect(status).to_have_text(V_LAEDT)
    await gesperrt_237(knopf)
    await seite.clock.run_for(11_000)
    await expect(status).to_have_text(V_FEHLER, timeout=5000)
    await expect(knopf).to_have_text(V_PRUEFEN)
    await frei_237(knopf)
    verlauf = await seite.evaluate("window.__verlauf")
    assert V_AKTUELL not in [z[0] for z in verlauf], verlauf


async def test_237_ac9_wartet_nach_spaeter_im_menue_aktualisieren(helfer_dienst, versionen):
    seite, ausliefern = versionen
    karte = seite.locator("#neu")
    ausliefern("eins")
    await seite.evaluate(NACHSEHEN)
    await expect(karte).to_be_visible(timeout=15000)
    await seite.locator("#neuSpaeter").click()
    await expect(karte).to_be_hidden()
    helfer_dienst.anfragen.clear()
    status, knopf = await version_block(seite)
    await expect(status).to_have_text(V_DA + wort_237("eins"), timeout=2000)
    await expect(knopf).to_have_text(V_LADEN)
    await frei_237(knopf)
    assert helfer_dienst.anfragen == []  # ohne Prüfung: die Fassung wartet schon
    async with seite.expect_navigation():
        await knopf.click()
    await expect(seite.locator("#leer strong")).to_have_text("Alles erledigt")
    await helfer_bereit(seite)
    await seite.wait_for_timeout(4500)  # auch die Rückfallzeit von 4 Sekunden lädt nicht noch einmal
    assert len(seite.ladungen) == 2
    assert await seite.evaluate(FRAGE_HELFER, "laeuft") == stand_von("eins")
    await konto_oeffnen(seite)
    await expect(seite.locator("#versionWort")).to_have_text(wort_237("eins"))


async def test_237_ac10_aktualisieren_bleibt_gesperrt_bis_zum_neuladen(versionen):
    seite, ausliefern = versionen
    ausliefern("eins")
    await seite.evaluate(NACHSEHEN)
    await warte_bis_wartet(seite)
    status, knopf = await version_block(seite)
    await expect(knopf).to_have_text(V_LADEN)
    await expect(status).to_have_text(V_DA + wort_237("eins"))
    await seite.evaluate(UEBERNEHMEN_ZAEHLEN_237)
    await knopf.click()
    await gesperrt_237(knopf)
    await expect(konto_menue(seite)).to_be_visible()
    await knopf.evaluate("k => k.click()")  # ein zweiter Tipp auf den gesperrten Menüpunkt
    await seite.wait_for_timeout(300)
    assert await seite.evaluate("window.__uebernehmen") == 1
    await konto_knopf(seite).click()  # Menü zu und wieder auf
    await expect(konto_menue(seite)).to_be_hidden()
    status, knopf = await version_block(seite)
    await expect(knopf).to_have_text(V_LADEN)
    await expect(status).to_have_text(V_DA + wort_237("eins"))
    await gesperrt_237(knopf)
    await knopf.evaluate("k => k.click()")
    await seite.wait_for_timeout(300)
    assert await seite.evaluate("window.__uebernehmen") == 1
    assert len(seite.ladungen) == 1


async def test_237_ac11_offenes_menue_zieht_nach_fokus_bleibt(versionen):
    seite, ausliefern = versionen
    knopf, status = seite.locator("#versionKnopf"), seite.locator("#versionStatus")
    await konto_knopf(seite).focus()
    await seite.keyboard.press("Enter")
    await expect(knopf).to_be_focused()
    await expect(knopf).to_have_text(V_PRUEFEN)
    await knopf.evaluate("k => { k.__probe = true; }")
    ausliefern("eins")
    await seite.evaluate(NACHSEHEN)  # Nachsehen von außen, ohne Tipp auf den Menüpunkt
    await expect(status).to_have_text(V_DA + wort_237("eins"), timeout=15000)
    await expect(knopf).to_have_text(V_LADEN)
    await frei_237(knopf)
    await expect(knopf).to_be_focused()
    assert await knopf.evaluate("k => k.__probe === true")  # derselbe Menüpunkt, nur der Text wechselt
    await expect(konto_menue(seite)).to_be_visible()


async def test_237_ac11_schliessen_waehrend_der_pruefung_und_meldung_weg(helfer_dienst, versionen):
    seite, _ = versionen
    menue = konto_menue(seite)
    status, knopf = await version_block(seite)
    helfer_dienst.verzoegerung = 3
    helfer_dienst.anfragen.clear()
    await knopf.click()
    await expect(status).to_have_text(V_PRUEFE, timeout=1000)
    await konto_knopf(seite).click()  # Menü zu, die Prüfung läuft weiter
    await expect(menue).to_be_hidden()
    status, knopf = await version_block(seite)
    await expect(status).to_have_text(V_PRUEFE, timeout=500)
    await gesperrt_237(knopf)
    await expect(status).to_have_text(V_AKTUELL, timeout=20000)
    await frei_237(knopf)
    await seite.wait_for_timeout(500)
    assert len(helfer_dienst.anfragen) == 2, helfer_dienst.anfragen  # dieselbe Prüfung, keine neue
    # Die Meldung gilt bis zum Schließen; beim nächsten Öffnen ist der Block wieder in Ruhe.
    await konto_knopf(seite).click()
    await expect(menue).to_be_hidden()
    status, knopf = await version_block(seite)
    await expect(status).to_have_text("")
    await expect(knopf).to_have_text(V_PRUEFEN)
    await frei_237(knopf)


@pytest.mark.parametrize("schema", ["hell", "dunkel"])
async def test_237_ac12_offenes_menue_mit_block_ohne_axe_verstoss(versionen, schema):
    axe_modul = pytest.importorskip("axe_playwright_python.async_playwright")
    seite, ausliefern = versionen
    await seite.emulate_media(color_scheme="dark" if schema == "dunkel" else "light")

    async def pruefen(zustand):
        ergebnis = await axe_modul.Axe().run(seite)  # voller Regelsatz wie #287 (PWA-26), auch menu und menuitem
        verstoesse = [(v["id"], v["help"], [k["target"] for k in v["nodes"]]) for v in ergebnis.response["violations"]]
        assert not verstoesse, (schema, zustand, verstoesse)

    status, knopf = await version_block(seite)
    await expect(knopf).to_have_text(V_PRUEFEN)
    await pruefen("Ruhe")
    await knopf.click()
    await expect(status).to_have_text(V_AKTUELL, timeout=15000)
    await pruefen("Aktuell")
    ausliefern("eins")
    await knopf.click()
    await expect(status).to_have_text(V_DA + wort_237("eins"), timeout=15000)
    await expect(knopf).to_have_text(V_LADEN)
    await pruefen("wartet")


def test_237_ac12_texte_im_katalog_und_nicht_in_app_js():
    erwartet = {"version.pruefen": V_PRUEFEN, "version.pruefe": V_PRUEFE, "version.laedt": V_LAEDT,
                "version.aktuell": V_AKTUELL, "version.offline": V_OFFLINE, "version.fehler": V_FEHLER,
                "version.da": V_DA + "{wort}"}
    assert {k: texte_de.TEXTE.get(k) for k in erwartet} == erwartet
    assert texte_de.TEXTE["neu.titel"] == "Neue Version verfügbar" and texte_de.TEXTE["neu.laden"] == V_LADEN
    quelle = (dienst.WEB / "app.js").read_text(encoding="utf-8")
    for wort in (V_PRUEFEN, "Prüfe", "Neue Version wird geladen", "Es gibt keine neuere Version", "Ohne Netz nicht",
                 "Gerade nicht prüfbar", "Neue Version verfügbar"):
        assert wort not in quelle, wort


# ==== #316: Hilfe zum Installieren dauerhaft im Konto-Menü (docs/specs/fast/installierhilfe-konto-menue.md) ==========
# PWA-24/BED-09: „Als App installieren“ nach „Claude“, vor „Was ist neu“; ein Tipp zeigt die Karte #installieren unten,
# unabhängig vom Merker. Gerätekennung je Test, Merker per localStorage vorbelegt, das Angebot des Browsers ist das
# nachgestellte `ANGEBOT` aus #285 mit gezähltem prompt(). Die Wortlaute stehen wörtlich wie in der Spec; dass sie im
# Katalog stehen, prüft tests/test_notizen.py (AC-10). Alle Daten sind erfunden.
RECHNER_CHROME = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
                  "Chrome/130.0.0.0 Safari/537.36")
MAC_SAFARI = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) "
              "Version/18.0 Safari/605.1.15")
TITEL_HANDY_316, TITEL_RECHNER_316 = "BuHa auf den Startbildschirm", "BuHa als App installieren"
SATZ_316 = "Dann öffnet sich BuHa wie eine eigene App, ohne Adresszeile."
MAC_316 = "In Safari oben im Menü „Ablage“ auf „Zum Dock hinzufügen“ klicken."
SONST_316 = "Im Menü des Browsers gibt es dafür „App installieren“ oder „Zum Startbildschirm hinzufügen“."
IPHONE_SCHRITTE_316 = ["In Safari auf „Teilen“ tippen. Fehlt der Knopf, lange auf die Adresszeile drücken.",
                       "„Zum Home-Bildschirm“ wählen.", "Auf „Hinzufügen“ tippen."]
ANDROID_SCHRITTE_316 = ["Oben rechts auf die drei Punkte tippen.",
                        "„App installieren“ oder „Zum Startbildschirm hinzufügen“ wählen."]
MERKER_316 = "try { localStorage.setItem('buha-installhinweis', '1'); } catch {}"
ALS_APP_316 = {
    "standalone": "Object.defineProperty(navigator, 'standalone', { get: () => true })",
    "display-mode": "{ const m = matchMedia.bind(window); window.matchMedia = q => q === '(display-mode: standalone)' "
                    "? { matches: true, addEventListener() {} } : m(q); }"}


@pytest.fixture
async def geraet_316(aiohttp_server, aiohttp_unused_port, browser, buha):
    """`oeffnen(ua, merker=False, skript=None)`: angemeldete Startseite mit der Kennung `ua`; iPhone und Android als Handy
    mit Berührung, sonst als Rechner ohne Berührung (ein Mac mit Berührung gälte als iPad). Ohne Helfer, also ohne
    Versionsknopf im Menü."""
    server, adresse = await dienst_starten(aiohttp_server, aiohttp_unused_port, buha)
    kontexte = []

    async def oeffnen(ua, merker=False, skript=None):
        handy = ua in (IPHONE_SAFARI, ANDROID)
        groesse = HANDY if handy else DESKTOP
        kontext = await browser.new_context(viewport={"width": groesse[0], "height": groesse[1]}, locale="de-DE",
                                            user_agent=ua, has_touch=handy, service_workers="block")
        kontexte.append(kontext)
        await buha.anmelden_im_browser(kontext, adresse)
        seite = await kontext.new_page()
        if merker:
            await seite.add_init_script(MERKER_316)
        if skript:
            await seite.add_init_script(skript)
        await seite.goto(adresse + "/")
        await geladen(seite)
        return seite

    yield oeffnen
    for k in kontexte:
        await k.close()


async def installieren_waehlen_316(seite):
    """Öffnet „Konto“ und tippt „Als App installieren“; das Menü schließt sich, die Karte steht unten."""
    await konto_oeffnen(seite)
    await menuepunkt(seite, INSTALLIEREN_316).click()
    await expect(konto_menue(seite)).to_be_hidden()
    await expect(konto_knopf(seite)).to_have_attribute("aria-expanded", "false")
    karte = seite.locator("#installieren")
    await expect(karte).to_be_visible()
    return karte


async def saetze_316(karte, sichtbar):
    """Der Satz aus #285 steht immer da; von den Sätzen für den Rechner genau `sichtbar` (oder keiner)."""
    await expect(karte.get_by_text(SATZ_316, exact=True)).to_be_visible()
    for satz in (MAC_316, SONST_316):
        if satz == sichtbar:
            await expect(karte.get_by_text(satz, exact=True)).to_be_visible()
        else:
            await expect(karte.get_by_text(satz, exact=True)).to_be_hidden()


async def test_316_ac1_rechner_menue_reihenfolge_und_pfeiltasten(geraet_316):
    """GIVEN angemeldet am Rechner im Browser (Chromium ohne Angebot, ohne Helfer) / WHEN man „Konto“ öffnet / THEN
    stehen „Claude“, „Als App installieren“, „Was ist neu“, „Abmelden“ in dieser Reihenfolge, und die Pfeiltasten
    wandern über alle (umlaufend)."""
    seite = await geraet_316(RECHNER_CHROME)
    await expect(seite.locator("#installieren")).to_be_hidden()  # von selbst kommt am Rechner keine Karte (#285)
    menue = await konto_oeffnen(seite)
    await expect(menue.get_by_role("menuitem")).to_have_text([re.compile(r"^\s*Claude\s*$"), PUNKT_510, PUNKT_316, WAS_IST_NEU,
                                                              re.compile(r"^\s*Abmelden\s*$")])
    punkt = menuepunkt(seite, INSTALLIEREN_316)
    await expect(punkt).to_have_attribute("id", "kontoInstallieren")
    await expect(punkt.locator("svg")).to_have_count(0)  # ohne Pfeil
    await konto_knopf(seite).click()
    await expect(menue).to_be_hidden()
    await konto_knopf(seite).focus()
    await seite.keyboard.press("Enter")
    reihe = ["Claude", "Tastenkürzel ?", INSTALLIEREN_316, "Was ist neu", "Abmelden", "Claude"]
    await expect(menuepunkt(seite, reihe[0])).to_be_focused()
    for name in reihe[1:]:
        await seite.keyboard.press("ArrowDown")
        await expect(menuepunkt(seite, name)).to_be_focused()
    for name in ["Abmelden", "Was ist neu", INSTALLIEREN_316, "Tastenkürzel ?", "Claude"]:
        await seite.keyboard.press("ArrowUp")
        await expect(menuepunkt(seite, name)).to_be_focused()
    await seite.keyboard.press("Escape")
    await expect(menue).to_be_hidden()


async def test_316_ac2_rechner_karte_mit_satz_verstanden_und_erneut(geraet_316):
    """GIVEN AC-1 / WHEN man „Als App installieren“ wählt / THEN schließt sich das Menü, unten steht die Karte mit
    „BuHa als App installieren“, dem Satz, dem Satz für andere Browser und „Verstanden“; „Verstanden“ schließt sie und
    setzt den Merker, ein zweiter Aufruf aus dem Menü zeigt sie wieder."""
    seite = await geraet_316(RECHNER_CHROME)
    karte = await installieren_waehlen_316(seite)
    await expect(karte.locator("strong")).to_have_text(TITEL_RECHNER_316)
    await saetze_316(karte, SONST_316)
    await expect(karte.locator("li:visible")).to_have_count(0)
    await expect(karte.locator("button:visible")).to_have_text(["Verstanden"])
    kasten = await karte.bounding_box()
    assert kasten["y"] > DESKTOP[1] / 2  # unten (BED-01)
    await karte.get_by_role("button", name="Verstanden").click()
    await expect(karte).to_be_hidden()
    assert await seite.evaluate("localStorage.getItem('buha-installhinweis')") is not None
    karte = await installieren_waehlen_316(seite)
    await expect(karte.locator("strong")).to_have_text(TITEL_RECHNER_316)
    await saetze_316(karte, SONST_316)


async def test_316_ac3_iphone_safari_merker_gesetzt_drei_schritte_ueber_der_leiste(geraet_316):
    """GIVEN ein iPhone in Safari, auf dem „Verstanden“ schon getippt wurde (Merker gesetzt) / WHEN man im Konto-Menü
    „Als App installieren“ wählt / THEN zeigt die Karte „BuHa auf den Startbildschirm“, die drei iPhone-Schritte und
    „Verstanden“, vollständig oberhalb der Navigationsleiste."""
    seite = await geraet_316(IPHONE_SAFARI, merker=True)
    await expect(seite.locator("#installieren")).to_be_hidden()  # von selbst nicht mehr
    karte = await installieren_waehlen_316(seite)
    await expect(karte.locator("strong")).to_have_text(TITEL_HANDY_316)
    await saetze_316(karte, None)
    await expect(karte.locator("li:visible")).to_have_text(IPHONE_SCHRITTE_316)
    await expect(karte.locator("button:visible")).to_have_text(["Verstanden"])
    kasten, nav = await karte.bounding_box(), await seite.locator("#nav").bounding_box()
    assert kasten["y"] >= 0 and kasten["y"] + kasten["height"] <= nav["y"]
    await karte.get_by_role("button", name="Verstanden").click()
    await expect(karte).to_be_hidden()


@pytest.mark.parametrize("ua", [ANDROID, RECHNER_CHROME], ids=["android", "rechner"])
async def test_316_ac4_angebot_nach_dem_hinweis_installieren_genau_einmal(geraet_316, ua):
    """GIVEN ein Gerät, dessen Browser die Installation anbietet, Merker schon gesetzt (das Angebot kam erst nach dem
    Hinweis) / WHEN man den Menüpunkt wählt / THEN zeigt die Karte „Später“ und „Installieren“ ohne Schritte;
    „Installieren“ ruft das Angebot genau einmal auf und schließt die Karte; ein weiterer Aufruf zeigt danach die
    Variante ohne Angebot."""
    seite = await geraet_316(ua, merker=True)
    zurueckgehalten = await seite.evaluate(ANGEBOT)
    # Android: der Hinweis ist erledigt, die Leiste des Browsers bleibt (AC-9); am Rechner hält BuHa das Angebot immer.
    assert zurueckgehalten is (ua == RECHNER_CHROME)
    await seite.wait_for_timeout(300)
    karte = seite.locator("#installieren")
    await expect(karte).to_be_hidden()  # das Angebot allein bringt keine Karte
    karte = await installieren_waehlen_316(seite)
    await expect(karte.locator("strong")).to_have_text(TITEL_HANDY_316 if ua == ANDROID else TITEL_RECHNER_316)
    await expect(karte.locator("button:visible")).to_have_text(["Später", "Installieren"])
    await expect(karte.locator("li:visible")).to_have_count(0)
    await saetze_316(karte, None)
    await karte.get_by_role("button", name="Installieren").click()
    await expect(karte).to_be_hidden()
    assert await seite.evaluate("window.angebote") == 1
    karte = await installieren_waehlen_316(seite)  # das Angebot ist verbraucht
    await expect(karte.locator("button:visible")).to_have_text(["Verstanden"])
    if ua == ANDROID:
        await expect(karte.locator("li:visible")).to_have_text(ANDROID_SCHRITTE_316)
        await saetze_316(karte, None)
    else:
        await expect(karte.locator("li:visible")).to_have_count(0)
        await saetze_316(karte, SONST_316)
    await karte.get_by_role("button", name="Verstanden").click()
    await expect(karte).to_be_hidden()
    assert await seite.evaluate("window.angebote") == 1


async def test_316_ac5_mac_safari_satz_zum_dock(geraet_316):
    """GIVEN ein Mac in Safari (ohne Berührung), erster Besuch / WHEN man den Menüpunkt wählt / THEN zeigt die Karte
    „BuHa als App installieren“, den Satz und „In Safari oben im Menü „Ablage“ auf „Zum Dock hinzufügen“ klicken.“ mit
    „Verstanden“; von selbst kam vorher keine Karte."""
    seite = await geraet_316(MAC_SAFARI)
    await seite.wait_for_timeout(300)
    await expect(seite.locator("#installieren")).to_be_hidden()
    karte = await installieren_waehlen_316(seite)
    await expect(karte.locator("strong")).to_have_text(TITEL_RECHNER_316)
    await saetze_316(karte, MAC_316)
    await expect(karte.locator("li:visible")).to_have_count(0)
    await expect(karte.locator("button:visible")).to_have_text(["Verstanden"])


async def test_316_ac6_android_ohne_angebot_merker_gesetzt_zwei_schritte(geraet_316):
    """GIVEN ein Android-Handy ohne Angebot, Merker gesetzt / WHEN man den Menüpunkt wählt / THEN zeigt die Karte die
    zwei Android-Schritte und „Verstanden“."""
    seite = await geraet_316(ANDROID, merker=True)
    await expect(seite.locator("#installieren")).to_be_hidden()
    karte = await installieren_waehlen_316(seite)
    await expect(karte.locator("strong")).to_have_text(TITEL_HANDY_316)
    await saetze_316(karte, None)
    await expect(karte.locator("li:visible")).to_have_text(ANDROID_SCHRITTE_316)
    await expect(karte.locator("button:visible")).to_have_text(["Verstanden"])


@pytest.mark.parametrize("ua,wie", [(IPHONE_SAFARI, "standalone"), (RECHNER_CHROME, "display-mode")],
                         ids=["iphone-standalone", "rechner-display-mode"])
async def test_316_ac7_installierte_app_ohne_menuepunkt(geraet_316, ua, wie):
    """GIVEN BuHa läuft als installierte App (`navigator.standalone` oder `display-mode: standalone`) / WHEN man
    „Konto“ öffnet / THEN fehlt „Als App installieren“ (das Markup steht, bleibt verborgen), und die Pfeiltasten
    überspringen ihn."""
    seite = await geraet_316(ua, skript=ALS_APP_316[wie])
    menue = await konto_oeffnen(seite)
    await expect(seite.locator("#kontoInstallieren")).to_have_count(1)
    await expect(seite.locator("#kontoInstallieren")).to_be_hidden()
    await expect(menue.get_by_role("menuitem")).to_have_text([re.compile(r"^\s*Claude\s*$"), *([PUNKT_510] if await seite.locator("#tasten").is_visible() else []), WAS_IST_NEU,
                                                              re.compile(r"^\s*Abmelden\s*$")])
    await konto_knopf(seite).click()
    await expect(menue).to_be_hidden()
    await konto_knopf(seite).focus()
    await seite.keyboard.press("Enter")
    await expect(menuepunkt(seite, "Claude")).to_be_focused()
    await seite.keyboard.press("ArrowDown")
    if await seite.locator("#tasten").is_visible():  # #510: nur am Rechner
        await expect(menuepunkt(seite, "Tastenkürzel ?")).to_be_focused()
        await seite.keyboard.press("ArrowDown")
    await expect(menuepunkt(seite, "Was ist neu")).to_be_focused()
    await seite.keyboard.press("ArrowUp")
    if await seite.locator("#tasten").is_visible():
        await seite.keyboard.press("ArrowUp")
    await expect(menuepunkt(seite, "Claude")).to_be_focused()
    await seite.keyboard.press("Escape")


@pytest.mark.parametrize("versionen", [{"ua": RECHNER_CHROME}], indirect=True)
@pytest.mark.parametrize("fall", ["neue version", "aktualisiert"])
async def test_316_ac8_installieren_karte_steht_allein_versionskarte_kommt_wieder(versionen, fall):
    """GIVEN eine neue Version wartet (bzw. „Aktualisiert“ ist fällig) und ihre Karte ist sichtbar / WHEN man den
    Menüpunkt wählt / THEN ist nur die Installieren-Karte sichtbar; nach „Verstanden“ erscheint die Versionskarte
    wieder (BED-02)."""
    seite, ausliefern = versionen
    neu = seite.locator("#neu")
    if fall == "neue version":
        ausliefern("eins")
        await seite.evaluate(NACHSEHEN)
    else:
        await seite.evaluate("localStorage.setItem('buha-notiz-gesehen', '0')")
        await seite.reload()
        await expect(seite.locator("#neuTitel")).to_have_text("Aktualisiert")
    await expect(neu).to_be_visible(timeout=15000)
    karte = await installieren_waehlen_316(seite)
    await expect(neu).to_be_hidden()
    await expect(karte.locator("strong")).to_have_text(TITEL_RECHNER_316)
    await karte.get_by_role("button", name="Verstanden").click()
    await expect(karte).to_be_hidden()
    await expect(neu).to_be_visible()
    if fall == "aktualisiert":
        await expect(seite.locator("#neuTitel")).to_have_text("Aktualisiert")


async def test_336_installieren_karte_schliesst_beim_abmelden(geraet_316):
    """GIVEN die aus dem Konto-Menü gerufene Karte „Als App installieren“ steht / WHEN man „Abmelden“ wählt / THEN
    zeigt die Seite die Anmeldung ohne die Karte; der Merker bleibt ungesetzt (nichts wurde bestätigt)."""
    seite = await geraet_316(RECHNER_CHROME)
    karte = await installieren_waehlen_316(seite)
    await abmelden_waehlen(seite)
    await expect(seite.locator("h1")).to_have_text("Anmelden")
    await expect(karte).to_be_hidden()
    assert await seite.evaluate("localStorage.getItem('buha-installhinweis')") is None


async def test_316_ac9_android_mit_merker_kein_preventdefault_angebot_im_menue(geraet_316):
    """GIVEN Android mit gesetztem Merker / WHEN der Browser `beforeinstallprompt` schickt / THEN ruft BuHa kein
    `preventDefault` auf (die Leiste des Browsers bleibt), zeigt keine Karte von selbst, merkt das Angebot aber: im
    Konto-Menü erscheint der Knopf „Installieren“."""
    seite = await geraet_316(ANDROID, merker=True)
    assert await seite.evaluate(ANGEBOT) is False
    await seite.wait_for_timeout(300)
    await expect(seite.locator("#installieren")).to_be_hidden()
    karte = await installieren_waehlen_316(seite)
    await expect(karte.get_by_role("button", name="Installieren")).to_be_visible()
    await expect(karte.locator("button:visible")).to_have_text(["Später", "Installieren"])


async def test_316_ac9_rechner_erster_besuch_keine_karte_angebot_zurueckgehalten(geraet_316):
    """GIVEN ein erster Besuch am Rechner (kein Merker) / WHEN die Seite geladen ist und der Browser die Installation
    anbietet / THEN kommt wie in #285 keine Karte von selbst; BuHa hält das Angebot aber zurück (`preventDefault`) und
    bietet es im Menü an."""
    seite = await geraet_316(RECHNER_CHROME)
    await expect(seite.locator("#installieren")).to_be_hidden()
    assert await seite.evaluate(ANGEBOT) is True
    await seite.wait_for_timeout(300)
    await expect(seite.locator("#installieren")).to_be_hidden()
    karte = await installieren_waehlen_316(seite)
    await expect(karte.locator("button:visible")).to_have_text(["Später", "Installieren"])


# ==== #254: Beleg an BuHa geben, Schritt 3: überall hineinziehen und Ergebnis zeigen ================================
# Spec docs/specs/fast/beleg-geben-oberflaeche.md. Ziehen per synthetischem DataTransfer; alle Daten sind erfunden.

FALLEN_254 = """([ziel, dateien, arten]) => {
  const dt = new DataTransfer();
  for (const [name, b64] of dateien)
    dt.items.add(new File([Uint8Array.from(atob(b64), c => c.charCodeAt(0))], name, { type: 'application/pdf' }));
  const ort = document.querySelector(ziel);
  for (const art of arten) ort.dispatchEvent(new DragEvent(art, { bubbles: true, cancelable: true, dataTransfer: dt }));
}"""
FENSTER_254 = "#gebenFenster"
NUR_LESEN = "Diese BuHa ist die Abnahme-Instanz: Hier wird nur gelesen."
WARNUNG_254 = "Abgelegte Belege bleiben für immer im Archiv. Prüfe, ob es die richtige Datei ist."


def rechnung_254(nummer="RE-2026-0815", tage=12, betrag="49,90"):
    """Erfundene Rechnung als lesbares PDF (Aussteller, Nummer, Datum `tage` vor heute, Betrag)."""
    from conftest import text_pdf

    tag = tag_vor(tage)
    return text_pdf(["Beispiel Software GmbH", "Musterweg 1, 12345 Musterstadt", "Rechnung",
                     f"Rechnungsnummer: {nummer}", f"Rechnungsdatum: {tag[8:10]}.{tag[5:7]}.{tag[:4]}",
                     "Leistung: Softwarelizenz", "Nettobetrag 41,93 EUR", "USt 19 % 7,97 EUR", f"Gesamtbetrag {betrag} EUR"])


def werbung_254():
    from conftest import text_pdf

    return text_pdf(["Beispiel Shop", "Unser Newsletter im Januar", "Neue Angebote und Ideen fuer dein Zuhause"])


def zahlungen_254():
    """Eine offene Zahlung, zu der `rechnung_254` eindeutig passt, und die zwei Beispiele (die Liste zeigt Zahlungen erst
    nach sieben Tagen)."""
    from conftest import zahlung

    return [zahlung("Z-SW", tag_vor(10), -4990, "Beispiel Software GmbH", "Lizenz Dezember"), *zahlungen_beispiel()]


async def ziehen_254(seite, *dateien, arten=("dragenter", "dragover", "drop"), ziel="main"):
    import base64

    await expect(seite.locator("#nav")).to_be_visible()  # gezogen wird erst nach der Anmeldung
    await seite.wait_for_load_state("networkidle")
    await seite.evaluate(FALLEN_254, [ziel, [[n, base64.b64encode(d).decode()] for n, d in dateien], list(arten)])


def fenster_254(seite):
    return seite.locator(FENSTER_254)


def fenster_knopf_254(seite, name):
    return fenster_254(seite).get_by_role("button", name=name, exact=True)


def beleg_anfragen_254(seite):
    return [a for a in seite.anfragen if "/api/beleg/" in a]


async def test_254_ac1_knopf_in_der_kopfleiste_waehlt_datei_fenster_zeigt_name_art_groesse(anhaenge_seite):
    seite = await anhaenge_seite([], zahlungen=zahlungen_254(), groesse=DESKTOP)
    knopf = seite.locator(".top").get_by_role("button", name="Beleg hochladen", exact=True)
    await expect(knopf).to_be_visible()
    async with seite.expect_file_chooser() as wahl:
        await knopf.click()
    await (await wahl.value).set_files({"name": "rechnung-254.pdf", "mimeType": "application/pdf", "buffer": rechnung_254()})
    fenster = fenster_254(seite)
    await expect(fenster.locator("#gebenTitel")).to_have_text("Passt zu einer Zahlung ohne Beleg")
    await expect(fenster.locator("#gebenName")).to_have_text("rechnung-254.pdf")
    await expect(fenster.locator("#gebenArt")).to_have_text(re.compile(r"^PDF · \d+(,\d)? KB$"))
    kasten = await fenster.bounding_box()
    assert abs(kasten["x"] + kasten["width"] / 2 - DESKTOP[0] / 2) <= 2  # in der Mitte
    await expect(fenster_knopf_254(seite, "Ablegen und zuordnen")).to_be_focused()


async def test_254_ac1_ohne_anmeldung_kein_knopf(buehne):
    seite = await buehne(anmelden=False)
    await expect(seite.locator("h1")).to_have_text("Anmelden")
    await expect(seite.get_by_role("button", name="Beleg hochladen", exact=True)).to_be_hidden()


async def test_254_ac2_schleier_auf_jeder_seite_verschwindet_beim_verlassen_und_mit_esc(anhaenge_seite):
    seite = await anhaenge_seite([], zahlungen=zahlungen_254(), groesse=DESKTOP)
    schleier = seite.locator("#schleier")
    for nav, titel in (("#navAufgaben", "Aufgaben"), ("#navBelege", "Belege"), ("#navUebergabe", re.compile("^Übergabe"))):
        await seite.locator(nav).click()
        await expect(seite.locator("h1")).to_have_text(titel)
        await ziehen_254(seite, ("a.pdf", rechnung_254()), arten=("dragenter", "dragover"))
        await expect(schleier.get_by_text("Loslassen: BuHa prüft die Datei", exact=True)).to_be_visible()
        await expect(schleier.get_by_text("Es wird noch nichts abgelegt.", exact=True)).to_be_visible()
        assert await schleier.bounding_box() == {"x": 0, "y": 0, "width": DESKTOP[0], "height": 900}
        await ziehen_254(seite, ("a.pdf", rechnung_254()), arten=("dragleave",))
        await expect(schleier).to_be_hidden()
    await ziehen_254(seite, ("a.pdf", rechnung_254()), arten=("dragenter", "dragover"))
    await expect(schleier).to_be_visible()
    await seite.keyboard.press("Escape")
    await expect(schleier).to_be_hidden()
    await expect(fenster_254(seite)).to_be_hidden()
    assert beleg_anfragen_254(seite) == []


async def test_254_ac3_passt_zur_zahlung_erst_nach_klick_im_archiv_und_zugeordnet(anhaenge_seite):
    seite = await anhaenge_seite([], zahlungen=zahlungen_254())
    await expect(zahlung_zeilen(seite).filter(has_text="Beispiel Software GmbH")).to_have_count(1)
    daten = rechnung_254()
    await ziehen_254(seite, ("rechnung-254.pdf", daten))
    fenster = fenster_254(seite)
    await expect(fenster.locator("#gebenTitel")).to_have_text("Passt zu einer Zahlung ohne Beleg")
    karte = fenster.locator(".angaben")
    for text in ("Beispiel Software GmbH", "Lizenz Dezember", "−49,90 €"):
        await expect(karte).to_contain_text(text)
    await expect(fenster.get_by_text("Der Beleg kommt unverändert ins Archiv und gehört dann zu dieser Zahlung.",
                                     exact=True)).to_be_visible()
    await expect(fenster.get_by_text(WARNUNG_254, exact=True)).to_be_visible()
    await expect(fenster_knopf_254(seite, "Abbrechen")).to_be_visible()
    assert seite.m.index() == [] and zuordnung_zeilen(seite) == []
    await fenster_knopf_254(seite, "Ablegen und zuordnen").click()
    await expect(seite.locator("#leisteText")).to_have_text("Beleg abgelegt: rechnung-254.pdf")
    await expect(fenster).to_be_hidden()
    assert [e.sha256 for e in seite.m.index()] == [hashlib.sha256(daten).hexdigest()]
    assert [z[0] for z in zuordnung_zeilen(seite)] == ["Z-SW"]
    await expect(zahlung_zeilen(seite).filter(has_text="Beispiel Software GmbH")).to_have_count(0)


async def test_254_ac4_ohne_zahlung_merken_steht_bei_den_offenen_anhaengen(anhaenge_seite):
    seite = await anhaenge_seite([], zahlungen=zahlungen_beispiel())
    await ziehen_254(seite, ("rechnung-254.pdf", rechnung_254()))
    fenster = fenster_254(seite)
    await expect(fenster.locator("#gebenTitel")).to_have_text("Beleg, aber noch keine Zahlung dazu")
    for text in ("Beispiel Software GmbH", "49,90 €", tag_vor(12)[8:10] + "." + tag_vor(12)[5:7] + "."):
        await expect(fenster.locator(".angaben")).to_contain_text(text)
    await expect(fenster).to_contain_text("BuHa merkt ihn sich bei den offenen Anhängen")
    await expect(anhang_zeilen(seite)).to_have_count(0)
    await fenster_knopf_254(seite, "Merken").click()
    await expect(seite.locator("#leisteText")).to_have_text("Gemerkt bei den offenen Anhängen: rechnung-254.pdf")
    await expect(fenster).to_be_hidden()
    await expect(anhang_zeilen(seite)).to_have_count(1)
    assert seite.m.index() == [] and seite.m.archiv_dateien() == []


async def test_254_ac5_schon_da_mit_ansehen_und_kein_beleg_mit_grund_nichts_geschrieben(anhaenge_seite):
    from belege import archiv
    from belege.eingang import kern

    seite = await anhaenge_seite([], zahlungen=zahlungen_beispiel())
    daten = rechnung_254()
    kern.nimm_auf(archiv.LokalesArchiv(seite.m.konfig.archiv_pfad), daten, dateiname="alt.pdf", quelle="gmail",
                  index_pfad=seite.m.konfig.index_pfad)
    vorher = (seite.m.archiv_dateien(), seite.m.zustand_roh(), zuordnung_zeilen(seite))
    await ziehen_254(seite, ("nochmal.pdf", daten))
    fenster = fenster_254(seite)
    await expect(fenster.locator("#gebenTitel")).to_have_text("Hast du schon")
    await expect(fenster.get_by_text("Diese Datei liegt schon im Archiv.", exact=True)).to_be_visible()
    await expect(fenster.get_by_text("Es ist nichts zu tun, er wird nicht noch einmal abgelegt.", exact=True)).to_be_visible()
    ansehen = fenster.get_by_role("link", name="Beleg ansehen", exact=True)
    href = await ansehen.get_attribute("href")
    assert href == f"/api/belege/{hashlib.sha256(daten).hexdigest()}/datei"
    assert await ansehen.get_attribute("target") == "_blank"
    assert await seite.evaluate("h => fetch(h).then(r => r.status)", href) == 200
    await expect(fenster_knopf_254(seite, "Fertig")).to_be_focused()
    await fenster_knopf_254(seite, "Fertig").click()
    await expect(fenster).to_be_hidden()
    await ziehen_254(seite, ("newsletter.pdf", werbung_254()))
    await expect(fenster.locator("#gebenTitel")).to_have_text("Kein Beleg")
    await expect(fenster.get_by_text(re.compile(r"^Die Datei sieht nicht nach einer Rechnung oder Quittung aus: .+\. "
                                                r"Sie kommt nicht ins Archiv\.$"))).to_be_visible()
    await expect(fenster.get_by_role("link", name="Beleg ansehen")).to_have_count(0)
    await expect(fenster.locator("#gebenKnoepfe button")).to_have_text(["Fertig"])
    await fenster_knopf_254(seite, "Fertig").click()
    assert (seite.m.archiv_dateien(), seite.m.zustand_roh(), zuordnung_zeilen(seite)) == vorher
    assert not [a for a in beleg_anfragen_254(seite) if "ablegen" in a]


async def test_254_ac6_abbrechen_und_esc_schliessen_ohne_zu_schreiben(anhaenge_seite):
    seite = await anhaenge_seite([], zahlungen=zahlungen_254())
    vorher = seite.m.zustand_roh()
    fenster = fenster_254(seite)
    await ziehen_254(seite, ("rechnung-254.pdf", rechnung_254()))
    await expect(fenster_knopf_254(seite, "Ablegen und zuordnen")).to_be_visible()
    await fenster_knopf_254(seite, "Abbrechen").click()
    await expect(fenster).to_be_hidden()
    await ziehen_254(seite, ("rechnung-254.pdf", rechnung_254()))
    await expect(fenster_knopf_254(seite, "Ablegen und zuordnen")).to_be_focused()
    await seite.keyboard.press("Escape")
    await expect(fenster).to_be_hidden()
    assert seite.m.index() == [] and zuordnung_zeilen(seite) == [] and seite.m.zustand_roh() == vorher
    assert not [a for a in beleg_anfragen_254(seite) if "ablegen" in a]
    await expect(zahlung_zeilen(seite).filter(has_text="Beispiel Software GmbH")).to_have_count(1)


async def test_254_ac7_geaendert_zeigt_neues_urteil_mit_seinen_knoepfen(anhaenge_seite):
    neu = {"urteil": "ohne_zahlung", "sha256": "a" * 64, "grund": "beleg", "text": "Beleg ohne passende Zahlung.",
           "unklar": False, "dateiname": "rechnung-254.pdf",
           "angaben": {"aussteller": "Beispiel Software GmbH", "nummer": "RE-2026-0815", "datum": "2026-12-01", "betrag": 4990}}

    async def vorher(seite):
        await seite.route("**/api/beleg/ablegen", lambda r: r.fulfill(
            status=409, content_type="application/json", body=json.dumps({"fehler": "geaendert", "urteil": neu})))

    seite = await anhaenge_seite([], zahlungen=zahlungen_254(), vorher=vorher)
    await ziehen_254(seite, ("rechnung-254.pdf", rechnung_254()))
    await fenster_knopf_254(seite, "Ablegen und zuordnen").click()
    fenster = fenster_254(seite)
    await expect(fenster.get_by_text("Seit dem Prüfen hat sich etwas geändert. So sieht es jetzt aus:",
                                     exact=True)).to_be_visible()
    await expect(fenster.locator("#gebenTitel")).to_have_text("Beleg, aber noch keine Zahlung dazu")
    await expect(fenster.locator("#gebenKnoepfe button")).to_have_text(["Abbrechen", "Merken"])
    assert seite.m.index() == [] and zuordnung_zeilen(seite) == []


@pytest.mark.parametrize("zahlungen,knopf,status,fehler,satz", [
    (zahlungen_254, "Ablegen und zuordnen", 409, "lauf", LAUF),
    (zahlungen_beispiel, "Merken", 403, "nur-lesen", NUR_LESEN)])
async def test_254_ac8_lauf_und_abnahme_meldung_im_fenster_das_offen_bleibt(anhaenge_seite, zahlungen, knopf, status,
                                                                         fehler, satz):
    async def vorher(seite):
        await seite.route("**/api/beleg/ablegen", lambda r: r.fulfill(
            status=status, content_type="application/json", body=json.dumps({"fehler": fehler})))

    seite = await anhaenge_seite([], zahlungen=zahlungen(), vorher=vorher)
    await ziehen_254(seite, ("rechnung-254.pdf", rechnung_254()))
    await fenster_knopf_254(seite, knopf).click()
    await expect(fenster_254(seite).get_by_text(satz, exact=True)).to_be_visible()
    await expect(fenster_254(seite)).to_be_visible()
    await expect(fenster_knopf_254(seite, knopf)).to_be_enabled()


async def test_254_ac9_ueber_dem_ablagefeld_kein_schleier_nachreichen_wie_bisher(anhaenge_seite):
    seite = await anhaenge_seite([], zahlungen=zahlungen_254())
    await expect(seite.locator("#zahlung #ablage")).to_be_visible()
    await ziehen_254(seite, ("beleg-zur-zahlung.pdf", rechnung_254()), arten=("dragenter", "dragover"), ziel="#ablage")
    await expect(seite.locator("#schleier")).to_be_hidden()
    await ziehen_254(seite, ("beleg-zur-zahlung.pdf", rechnung_254()), arten=("drop",), ziel="#ablage")
    await expect(nachreichen_kasten(seite).get_by_text("beleg-zur-zahlung.pdf", exact=True)).to_be_visible()
    await expect(ablegen_knopf(seite)).to_be_visible()
    await expect(fenster_254(seite)).to_be_hidden()
    assert beleg_anfragen_254(seite) == []


async def test_254_ac10_zwei_dateien_meldung_in_der_leiste_nichts_geprueft(anhaenge_seite):
    seite = await anhaenge_seite([], zahlungen=zahlungen_254())
    await expect(seite.locator("#zahlung")).to_be_visible()
    await ziehen_254(seite, ("eins.pdf", rechnung_254()), ("zwei.pdf", werbung_254()))
    await expect(seite.locator("#leisteText")).to_have_text("Bitte nur eine Datei auf einmal.")
    await expect(seite.locator("#schleier")).to_be_hidden()
    await expect(fenster_254(seite)).to_be_hidden()
    assert beleg_anfragen_254(seite) == []


URTEILE_254 = {
    "zahlung": {"urteil": "zahlung", "grund": "eindeutig", "text": "Passt zu einer Zahlung.", "finom_id": "Z-SW",
                "unklar": False, "zahlung": {"datum": "2026-12-03", "betrag": -4990, "gegenpartei": "Beispiel Software GmbH",
                                             "zweck": "Lizenz Dezember mit einem recht langen Verwendungszweck zum Umbruch"}},
    "ohne_zahlung": {"urteil": "ohne_zahlung", "grund": "beleg", "text": "Beleg ohne passende Zahlung.", "unklar": False,
                     "angaben": {"aussteller": "Beispiel Software GmbH", "nummer": "RE-1", "datum": "2026-12-01",
                                 "betrag": 4990}},
    "schon_da": {"urteil": "schon_da", "grund": "archiv_gleich",
                 "text": "Dieser Beleg liegt schon im Archiv (gleiche Rechnung).",
                 "beleg": {"sha256": "b" * 64, "angaben": {"aussteller": "Beispiel Software GmbH", "nummer": "RE-1",
                                                           "datum": "2026-11-20", "betrag": 4990}}},
    "kein_beleg": {"urteil": "kein_beleg", "grund": "kein Belegmerkmal", "text": "Das ist kein Beleg: kein Belegmerkmal"},
}
KONTRAST_254 = """sel => {
  const rgb = s => (s.match(/[\\d.]+/g) || []).map(Number);
  const lum = c => { const f = v => (v /= 255) <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
    return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2]); };
  const grund = e => { for (; e; e = e.parentElement) { const c = rgb(getComputedStyle(e).backgroundColor);
    if (c.length === 3 || c[3] > 0.9) return c; } return [255, 255, 255]; };
  const werte = [];
  for (const e of document.querySelectorAll(sel + ' *')) {
    if (!e.checkVisibility() || ![...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())) continue;
    const [a, b] = [lum(rgb(getComputedStyle(e).color)), lum(grund(e))];
    werte.push([e.textContent.trim().slice(0, 30), (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05)]);
  }
  return werte;
}"""
UEBERLAPPT_254 = """sel => {
  const f = document.querySelector(sel), r = f.getBoundingClientRect();
  const kinder = [...f.children].filter(k => k.checkVisibility()).map(k => k.getBoundingClientRect());
  const fehler = [];
  kinder.forEach((k, i) => { if (k.left < r.left - 0.5 || k.right > r.right + 0.5) fehler.push('breit ' + i);
    if (i && k.top < kinder[i - 1].bottom - 0.5) fehler.push('ueber ' + i); });
  const knoepfe = [...f.querySelectorAll('#gebenKnoepfe > *')].map(k => k.getBoundingClientRect());
  knoepfe.forEach((k, i) => { if (i && k.left < knoepfe[i - 1].right - 0.5 && k.top < knoepfe[i - 1].bottom - 0.5) fehler.push('knopf ' + i); });
  if (f.scrollWidth > f.clientWidth || r.right > innerWidth) fehler.push('rollt');
  return fehler;
}"""


@pytest.mark.parametrize("schema", ["hell", "dunkel"])
async def test_254_ac12_schleier_und_vier_ergebnisse_lesbar_ohne_ueberlappung(anhaenge_seite, schema):
    urteil = {}

    async def vorher(seite):
        await seite.route("**/api/beleg/pruefen", lambda r: r.fulfill(
            status=200, content_type="application/json",
            body=json.dumps({**urteil, "sha256": "a" * 64, "dateiname": "rechnung-mit-langem-namen-254.pdf"})))

    seite = await anhaenge_seite([], zahlungen=zahlungen_beispiel(), groesse=DESKTOP, schema=schema, vorher=vorher)
    await ziehen_254(seite, ("a.pdf", rechnung_254()), arten=("dragenter", "dragover"))
    await expect(seite.locator("#schleier")).to_be_visible()
    werte = await seite.evaluate(KONTRAST_254, "#schleier")
    assert len(werte) == 2 and min(w for _, w in werte) >= 4.5, werte
    await ziehen_254(seite, ("a.pdf", rechnung_254()), arten=("dragleave",))
    for art, u in URTEILE_254.items():
        urteil.clear()
        urteil.update(u)
        await ziehen_254(seite, ("rechnung-mit-langem-namen-254.pdf", rechnung_254()))
        await expect(fenster_254(seite).locator("#gebenPunkt")).to_have_class(re.compile(art))
        werte = await seite.evaluate(KONTRAST_254, FENSTER_254)
        assert werte and min(w for _, w in werte) >= 4.5, (art, werte)
        assert await seite.evaluate(UEBERLAPPT_254, FENSTER_254) == [], art
        await seite.keyboard.press("Escape")
        await expect(fenster_254(seite)).to_be_hidden()


async def test_254_f001_spaete_antwort_des_ablegens_trifft_nicht_das_fenster_der_naechsten_datei(anhaenge_seite):
    """Prüfung F001: „Ablegen“, dann „Abbrechen“ und eine zweite Datei; die späte 409-Antwort der ersten wird verworfen."""
    freigabe = asyncio.Event()
    neu = {"urteil": "ohne_zahlung", "sha256": "a" * 64, "grund": "beleg", "text": "Beleg ohne passende Zahlung.",
           "unklar": False, "dateiname": "rechnung-254.pdf", "angaben": {"aussteller": "Beispiel Software GmbH"}}

    async def halten(route):
        await freigabe.wait()
        await route.fulfill(status=409, content_type="application/json",
                            body=json.dumps({"fehler": "geaendert", "urteil": neu}))

    async def vorher(seite):
        await seite.route("**/api/beleg/ablegen", halten)

    seite = await anhaenge_seite([], zahlungen=zahlungen_254(), vorher=vorher)
    await ziehen_254(seite, ("rechnung-254.pdf", rechnung_254()))
    await fenster_knopf_254(seite, "Ablegen und zuordnen").click()
    await fenster_knopf_254(seite, "Abbrechen").click()
    await expect(fenster_254(seite)).to_be_hidden()
    await ziehen_254(seite, ("newsletter.pdf", werbung_254()))
    fenster = fenster_254(seite)
    await expect(fenster.locator("#gebenTitel")).to_have_text("Kein Beleg")
    async with seite.expect_response("**/api/beleg/ablegen") as antwort:
        freigabe.set()
    await (await antwort.value).finished()
    await seite.wait_for_timeout(300)
    await expect(fenster.locator("#gebenTitel")).to_have_text("Kein Beleg")
    await expect(fenster.locator("#gebenName")).to_have_text("newsletter.pdf")
    await expect(fenster.locator("#gebenGeaendert")).to_be_hidden()
    await expect(fenster.locator("#gebenKnoepfe button")).to_have_text(["Fertig"])
    await expect(seite.locator("#leiste")).to_be_hidden()


async def test_254_f002_bei_offenem_fenster_faengt_die_seite_eine_datei_ab(anhaenge_seite):
    """Prüfung F002: angemeldet und Fenster offen: Dragover und Drop werden abgefangen (der Browser öffnet die Datei
    nicht), ohne Schleier und ohne weiteres Prüfen."""
    seite = await anhaenge_seite([], zahlungen=zahlungen_254())
    await ziehen_254(seite, ("newsletter.pdf", werbung_254()))
    await expect(fenster_254(seite).locator("#gebenTitel")).to_have_text("Kein Beleg")
    vorher = len(beleg_anfragen_254(seite))
    nicht_abgefangen = await seite.evaluate("""() => {
      const dt = new DataTransfer();
      dt.items.add(new File(['x'], 'b.pdf', { type: 'application/pdf' }));
      return ['dragenter', 'dragover', 'drop'].filter(art =>
        document.querySelector('main').dispatchEvent(new DragEvent(art, { bubbles: true, cancelable: true, dataTransfer: dt })));
    }""")
    assert "dragover" not in nicht_abgefangen and "drop" not in nicht_abgefangen
    await expect(seite.locator("#schleier")).to_be_hidden()
    await expect(fenster_254(seite).locator("#gebenName")).to_have_text("newsletter.pdf")
    assert len(beleg_anfragen_254(seite)) == vorher


V_ERST_SPEICHERN = "Neue Version verfügbar – erst speichern, dann aktualisieren"
# Ein sichtbares Textfeld, das kein Suchfeld ist (wie in test_241_karte_nicht_ueber_ungespeicherten_eingaben).
PROBEFELD_326 = """() => { const f = document.createElement('input'); f.id = 'probefeld'; f.type = 'text';
  document.body.append(f); }"""


async def test_326_ac1_ac2_pruefen_bei_offenem_text_meldet_erst_speichern(helfer_dienst, versionen):
    """#326 AC-1/AC-2: Wartet eine Fassung, während ein Textfeld ungespeicherten Text hält, meldet „Auf Neueres prüfen“
    sie mit „erst speichern“, nie mit „Aktuell“; „Aktualisieren“ ist hervorgehoben, aber gesperrt und lädt nicht neu."""
    seite, ausliefern = versionen
    await seite.evaluate(PROBEFELD_326)
    await seite.locator("#probefeld").fill("Entwurf")
    status, knopf = await version_block(seite)
    await expect(knopf).to_have_text(V_PRUEFEN)
    ausliefern("eins")
    helfer_dienst.dateien = {"app.css": 1.0}  # das Laden dauert wie in test_237_ac4
    await seite.evaluate(MITSCHREIBEN_237)
    await knopf.click()
    # AC-1: die Prüfung findet die wartende Fassung trotz offenem Text
    await expect(status).to_have_text(V_ERST_SPEICHERN, timeout=15000)
    await expect(knopf).to_have_text(V_LADEN)
    await expect(knopf).to_have_class(re.compile(r"\bwartet\b"))
    await gesperrt_237(knopf)
    verlauf = await seite.evaluate("window.__verlauf")
    assert V_AKTUELL not in [z[0] for z in verlauf], verlauf
    assert await seite.evaluate(FRAGE_HELFER, "wartet") == stand_von("eins")
    # AC-2: Menü zu und wieder auf: hervorgehoben, aber gesperrt; ein Tipp lädt nicht neu, der Text bleibt
    await konto_knopf(seite).click()
    await expect(konto_menue(seite)).to_be_hidden()
    status, knopf = await version_block(seite)
    await expect(status).to_have_text(V_ERST_SPEICHERN)
    await expect(knopf).to_have_text(V_LADEN)
    await expect(knopf).to_have_class(re.compile(r"\bwartet\b"))
    await gesperrt_237(knopf)
    await seite.evaluate("window.__marke_326 = true")
    await knopf.evaluate("k => k.click()")  # Tipp auf den gesperrten Menüpunkt
    await seite.wait_for_timeout(500)
    assert len(seite.ladungen) == 1
    assert await seite.evaluate("window.__marke_326") is True
    await expect(seite.locator("#probefeld")).to_have_value("Entwurf")
    await expect(status).to_have_text(V_ERST_SPEICHERN)
    assert await seite.evaluate(FRAGE_HELFER, "wartet") == stand_von("eins")


async def test_326_ac3_nach_leeren_meldet_das_menue_die_neue_version_frei(helfer_dienst, versionen):
    """#326 AC-3: Ist das Textfeld geleert, zeigt das erneut geöffnete Menü „Neue Version verfügbar: ‹Wort›“, und
    „Aktualisieren“ ist frei und lädt die neue Fassung wie bisher."""
    seite, ausliefern = versionen
    await seite.evaluate(PROBEFELD_326)
    await seite.locator("#probefeld").fill("Entwurf")
    ausliefern("eins")
    await seite.evaluate(NACHSEHEN)
    await warte_bis_wartet(seite)
    status, knopf = await version_block(seite)
    await expect(status).to_have_text(V_ERST_SPEICHERN)
    await gesperrt_237(knopf)
    await konto_knopf(seite).click()
    await expect(konto_menue(seite)).to_be_hidden()
    await seite.locator("#probefeld").fill("")  # Text weg (gespeichert oder geleert)
    status, knopf = await version_block(seite)
    await expect(status).to_have_text(V_DA + wort_237("eins"))
    await expect(knopf).to_have_text(V_LADEN)
    await expect(knopf).to_have_class(re.compile(r"\bwartet\b"))
    await frei_237(knopf)
    async with seite.expect_navigation():
        await knopf.click()
    await expect(seite.locator("#leer strong")).to_have_text("Alles erledigt")
    await helfer_bereit(seite)
    assert await seite.evaluate(FRAGE_HELFER, "laeuft") == stand_von("eins")


def test_326_ac5_text_und_notiz_im_katalog_nicht_in_app_js():
    """#326 AC-5: Der neue Satz und die Änderungsnotiz stehen im Katalog, nicht in app.js."""
    assert texte_de.TEXTE["version.erst_speichern"] == V_ERST_SPEICHERN
    notiz = "Im Konto-Menü siehst du eine neue Version jetzt auch, während du noch schreibst."
    assert notiz in [w for s, w in texte_de.TEXTE.items() if re.fullmatch(r"notiz\.\d+\.satz", s)]
    quelle = (dienst.WEB / "app.js").read_text(encoding="utf-8")
    for wort in ("erst speichern", "während du noch schreibst"):
        assert wort not in quelle, wort


# ==== #363: „Zuordnen“ bei einer Mail mit nicht ladbarem Rechnungslink: der Grund steht sichtbar am Knopf ===========

GRUND_363 = "Rechnung per Link nicht erreichbar"


async def _seite_363(anhaenge_seite, monkeypatch, groesse=BREIT):
    """Echter Weg ohne vorgetäuschte Antwort: eine offene Mail ohne Anhang mit Rechnungslink (Absender wie die Zahlung,
    ein Tag früher), der Abruf scheitert (erfunden, nie das Netz); dazu zwei Zahlungen, damit die Liste nicht leer ist."""
    from conftest import abruf_249, link_fall, zahlung

    from belege.eingang import linkabruf

    monkeypatch.setattr(linkabruf, "lade", abruf_249(None, GRUND_363))

    async def vorher(seite):
        h = link_fall(seite.m, betreff="Ihre Quittung")
        zustand = seite.m.zustand()
        zustand["anhaenge"][h].update(von="Beispiel Shop <rechnung@shop.example>", datum=tag_vor(31))
        with open(seite.m.konfig.zustand_pfad, "w", encoding="utf-8") as f:
            json.dump(zustand, f)

    return await anhaenge_seite([], groesse=groesse, vorher=vorher, zahlungen=[
        zahlung("Z-363", tag_vor(30), -11900, "Beispiel Shop GmbH", "Bestellung"),
        zahlung("Z-ANDERE", tag_vor(40), -2500, "Muster Verlag KG", "Abo")])


@pytest.mark.parametrize("groesse", [BREIT, (1280, 720)])
async def test_363_zuordnen_link_nicht_ladbar_grund_im_blick_zahlung_bleibt(anhaenge_seite, monkeypatch, groesse):
    # GIVEN die Zahlung mit dem Vorschlag „Mail ohne Anhang“ (Absender passt, 1 Tag später) ist gewählt
    seite = await _seite_363(anhaenge_seite, monkeypatch, groesse)
    await zahlung_waehlen(seite, 0)
    zeile = vorschlag_zeile(seite, "Mail ohne Anhang")
    await expect(zeile).to_have_count(1)
    await expect(zeile.get_by_text("Absender passt", exact=True)).to_be_visible()
    # WHEN „Zuordnen“ (wie der Betreiber: der Knopf ist im Blick, die Seite ist nicht gescrollt)
    await zeile.get_by_role("button", name="Zuordnen", exact=True).click()
    # THEN der Satz mit dem Grund steht im Blick, ohne zu scrollen; die Zahlung bleibt
    satz = vorschlaege_kasten(seite).get_by_text(re.compile(GRUND_363))
    await expect(satz).to_be_visible()
    await expect(satz).to_be_in_viewport()
    await expect(zahlung_zeilen(seite)).to_have_count(2)


# ---- #356: Bestätigung mit „Rückgängig“ blendet von selbst aus ------------------------------------------------

async def test_356_weggelassen_zeile_blendet_von_selbst_aus_rueckgaengig_wirkt_bis_dahin(anhaenge_seite):
    seite = await anhaenge_seite()
    await knopf(seite, "Weglassen").click()
    zeile = seite.get_by_text("Weggelassen: scan-auftrag-118.pdf")
    await expect(zeile).to_be_visible()
    await seite.wait_for_timeout(2000)  # nach 2 s ist sie noch da und „Rückgängig“ wirkt
    await expect(zeile).to_be_visible()
    await expect(seite.get_by_role("button", name="Rückgängig", exact=True)).to_be_visible()
    await expect(seite.locator("#leiste")).to_be_hidden(timeout=9000)  # dann blendet sie von selbst aus
    assert seite.m.zustand()["anhaenge"][seite.m.sha("scan-auftrag-118.pdf")]["stand"] == "weglassen"


async def test_356_rueckgaengig_wirkt_innerhalb_der_zeit(anhaenge_seite):
    seite = await anhaenge_seite()
    await knopf(seite, "Weglassen").click()
    await seite.wait_for_timeout(2000)
    await seite.get_by_role("button", name="Rückgängig", exact=True).click()
    await expect(anhang_zeilen(seite)).to_have_count(3)
    assert seite.m.zustand()["anhaenge"][seite.m.sha("scan-auftrag-118.pdf")]["stand"] == "offen"


# ==== #359: Kurzfassung offener Anhänge in Liste und Detail (docs/specs/fast/anhang-kurzfassung.md, AC-5) ==============
# Erfundene Werte: die Werkstatt-Mail trägt eine Kurzfassung von Claude und die gelesenen Angaben der Regeln (Betrag in
# Cent, Datum, Nummer gehen vor); die Bahn-Mail hat keine und sieht aus wie heute.

KURZ_359 = {"an": "Beispiel Werkstatt GmbH", "wofuer": "Inspektion Transporter", "betrag": "99 EUR",
            "datum": "2026-12-01", "nummer": "A-2026-118"}
ALT_SATZ_359 = "Quittung prüfen und als bezahlt ablegen."  # #457: früherer Satz des Modells, erscheint nie


def kurzfassung_359(**anders):
    async def vorher(seite):
        zustand = seite.m.zustand()
        e = zustand["anhaenge"][seite.m.sha("scan-auftrag-118.pdf")]
        e.update(kurzfassung={**KURZ_359, **anders}, vorschlag=ALT_SATZ_359, kurzfassung_am="2026-12-28T05:20:00+00:00",
                 angaben={"betrag": 18950, "datum": "2026-12-17", "aussteller": None, "nummer": None})
        with open(seite.m.konfig.zustand_pfad, "w", encoding="utf-8") as f:
            json.dump(zustand, f)
    return vorher


async def test_359_ac5_zeile_zeigt_kurzfassung_und_satz_ohne_wie_heute(anhaenge_seite):
    # GIVEN BuHa (1440 px), ein offener Anhang mit Kurzfassung und einer ohne
    seite = await anhaenge_seite(_standard_167("scan-auftrag-118.pdf", "reiseunterlagen.pdf"), vorher=kurzfassung_359())
    # WHEN die Aufgabenseite geladen ist
    mit, ohne = anhang_zeile(seite, "Werkstatt"), anhang_zeile(seite, "Bahn")
    # THEN steht in der Zeile „Betrag · wofür“ statt des Betreffs (der Empfänger ist der Absender darüber, also nicht
    # doppelt); der alte Satz des Modells erscheint nirgends (#457)
    await expect(mit.locator(".txt > span")).to_have_text("189,50 € · Inspektion Transporter")
    await expect(mit.locator(".txt > i")).to_have_text("Scan ohne lesbaren Text")
    assert ALT_SATZ_359 not in await seite.locator("body").inner_text()
    # und der Anhang ohne Kurzfassung sieht aus wie heute
    await expect(ohne.locator(".txt > span")).to_have_text("Ihre Reiseunterlagen")
    await expect(ohne.locator(".txt > i")).to_have_text("Fahrschein ohne Kaufbeleg")


async def test_359_ac5_zeile_nennt_empfaenger_wenn_anders_als_absender(anhaenge_seite):
    # GIVEN ein offener Anhang, dessen Geld an jemand anderen geht als an den Absender der Mail
    seite = await anhaenge_seite(_standard_167("scan-auftrag-118.pdf"), vorher=kurzfassung_359(an="Beispiel Leasing AG"))
    # WHEN die Aufgabenseite geladen ist
    # THEN steht der Empfänger vorn in Zeile 2
    await expect(anhang_zeile(seite, "Werkstatt").locator(".txt > span")).to_have_text(
        "Beispiel Leasing AG · 189,50 € · Inspektion Transporter")


async def test_359_ac5_detail_zeigt_sechs_angaben_vor_warum_offen(anhaenge_seite):
    seite = await anhaenge_seite(_standard_167("scan-auftrag-118.pdf", "reiseunterlagen.pdf"), vorher=kurzfassung_359())
    await expect(seite.locator("#anhang h2")).to_have_text("Beispiel Werkstatt GmbH")
    await expect(seite.locator("#anhangBetreff")).to_have_text("Ihr Auftrag 2026-118")  # der Betreff bleibt im Detail
    assert await anhang_angaben(seite) == [
        ["Gezahlt an", "Beispiel Werkstatt GmbH"], ["Wofür", "Inspektion Transporter"], ["Betrag", "189,50 €"],
        ["Datum", "17.12.2026"], ["Nummer", "A-2026-118"],
        ["Warum offen", "Das ist ein Scan, aus dem sich kein Text lesen lässt. Bitte sieh ihn dir kurz an."], ["Eingegangen", "18.12.2026"],
        ["Von", "Beispiel Werkstatt GmbH <auftrag@werkstatt.beispiel>"], ["Datei", "scan-auftrag-118.pdf"]]
    # ohne Kurzfassung wie heute
    await anhang_zeile(seite, "Bahn").click()
    await expect(seite.locator("#anhang h2")).to_have_text("Beispiel Bahn")
    assert [t for t, _ in await anhang_angaben(seite)] == ["Warum offen", "Eingegangen", "Von", "Datei"]


async def test_359_ac5_suche_findet_betreff_und_kurzfassung(anhaenge_seite):
    seite = await anhaenge_seite(_standard_167("scan-auftrag-118.pdf", "reiseunterlagen.pdf"), vorher=kurzfassung_359())
    await expect(anhang_zeilen(seite)).to_have_count(2)
    for begriff in ("Auftrag 2026-118", "Inspektion"):
        await seite.locator("#aufSuche").fill(begriff)
        await expect(anhang_zeilen(seite)).to_have_count(1)
        await expect(anhang_zeile(seite, "Werkstatt")).to_have_count(1)


async def test_359_ac5_zahlung_im_konto_bleibt_direkt_nach_warum_offen(anhaenge_seite):
    seite = await anhaenge_seite(_standard_167("scan-auftrag-118.pdf", "reiseunterlagen.pdf"),
                                 vorher=konto_aus_dem_dienst_219({"scan-auftrag-118.pdf": {}}, davor=kurzfassung_359()))
    await expect(konto_219(seite)).to_have_text("Keine passende")
    assert await angaben_titel_219(seite) == ["Gezahlt an", "Wofür", "Betrag", "Datum", "Nummer",
                                              "Warum offen", "Zahlung im Konto", "Eingegangen", "Von", "Datei"]


# ---- #377: „Stimmt nicht“ in der Prüfansicht ---------------------------------------------------------------

async def _pruef_mit_zahlung(pruef_seite):
    """Prüfansicht mit erfundener Zahlung, an der der Hosting-Beleg hängt."""
    from belege import zuordnung
    from conftest import zahlung

    seite = await pruef_seite(zahlungen=[zahlung("Z-377", "2026-12-12", -11900, "Beispiel Hosting GmbH")])
    zuordnung.Speicher(seite.m.bewegungen).speichere({}, [("Z-377", seite.sha["hosting-4471.pdf"], 11900, "name")],
                                                     "2026-12-13T05:17:00+00:00")
    await seite.reload()
    return seite


async def test_377_kein_beleg_und_anzeige_in_der_belegansicht(pruef_seite, tmp_path):
    seite = await _pruef_mit_zahlung(pruef_seite)
    await oeffne_pruefen(seite)
    p, leiste = seite.locator("#pruefen"), seite.locator("#leiste")
    await expect(seite.locator("#nichtWahl")).to_be_hidden()
    await p.get_by_role("button", name="Stimmt nicht", exact=True).click()
    await expect(seite.locator("#nichtWahl")).to_be_visible()
    await expect(seite.locator("#nichtKein")).to_be_focused()
    await seite.locator("#nichtKein").click()
    await expect(seite.locator("#pruefStand")).to_have_text("1 von 2")
    await expect(leiste).to_contain_text("Kein Beleg: hosting-4471.pdf. Die Zahlung ist wieder offen.")
    await expect(seite.locator("#rueckgaengig")).to_be_visible()
    await seite.screenshot(path=str(tmp_path / "377-kein-beleg.png"))
    # Belegansicht: „Kein Beleg, markiert am …“
    await seite.locator("#navBelege").click()
    await expect(seite.locator("#belegZeiten")).to_contain_text("Kein Beleg, markiert am")


async def test_377_rueckgaengig_stellt_den_beleg_in_der_pruefung_wieder_her(pruef_seite):
    seite = await _pruef_mit_zahlung(pruef_seite)
    await oeffne_pruefen(seite)
    await seite.locator("#stimmtNicht").click()
    await seite.locator("#nichtKein").click()
    await expect(seite.locator("#pruefStand")).to_have_text("1 von 2")
    await seite.locator("#rueckgaengig").click()
    await expect(seite.locator("#leiste")).to_be_hidden()
    assert [a for a in seite.anfragen if a.endswith("/stimmt-nicht/zurueck")]
    await expect(seite.locator("#buchungZeilen .zeile")).to_have_count(3)


async def test_377_falsche_zahlung_laesst_den_beleg_pruefbar(pruef_seite):
    seite = await _pruef_mit_zahlung(pruef_seite)
    await oeffne_pruefen(seite)
    await seite.locator("#stimmtNicht").click()
    await seite.locator("#nichtFalsch").click()
    await expect(seite.locator("#leiste")).to_contain_text("Zuordnung gelöst: hosting-4471.pdf. Die Zahlung ist wieder offen.")
    await expect(seite.locator("#pruefStand")).to_have_text("1 von 3")
    await expect(seite.locator("#nichtWahl")).to_be_hidden()


async def test_377_abbrechen_schliesst_die_auswahl_ohne_anfrage(pruef_seite):
    seite = await pruef_seite()
    await oeffne_pruefen(seite)
    await seite.locator("#stimmtNicht").click()
    await seite.locator("#nichtAbbrechen").click()
    await expect(seite.locator("#nichtWahl")).to_be_hidden()
    assert not [a for a in seite.anfragen if "/stimmt-nicht" in a]
    await expect(seite.locator("#stimmtNicht")).to_be_focused()


async def test_377_leiste_verschwindet_nach_acht_sekunden(pruef_seite):
    seite = await _pruef_mit_zahlung(pruef_seite)
    await seite.clock.install()
    await oeffne_pruefen(seite)
    await seite.locator("#stimmtNicht").click()
    await seite.locator("#nichtKein").click()
    await expect(seite.locator("#leiste")).to_be_visible()
    await seite.clock.run_for(9000)
    await expect(seite.locator("#leiste")).to_be_hidden()


async def test_377_bei_eigenbeleg_nur_kein_beleg(pruef_seite):
    from conftest import buchung

    seite = await pruef_seite(buchungen=[buchung("eigenbeleg-parken.pdf", quelle="eigenbeleg"), buchung("hosting-4471.pdf")])
    await oeffne_pruefen(seite)
    await seite.locator("#stimmtNicht").click()
    await expect(seite.locator("#nichtKein")).to_be_visible()
    await expect(seite.locator("#nichtFalsch")).to_be_hidden()
    await seite.locator("#nichtAbbrechen").click()
    await seite.locator("#pruefNach").click()
    await seite.locator("#stimmtNicht").click()
    await expect(seite.locator("#nichtFalsch")).to_be_visible()


# ---- #383: Spätere Rechnung ersetzt den Eigenbeleg (ADR-0045) ------------------------------------------------------
# Erfunden: Z-AUS (−4,90 €, Beispiel Werkstatt GmbH, vor 30 Tagen) trägt nur einen Eigenbeleg; der offene Anhang
# scan-auftrag-118.pdf passt dazu.

EIGEN_383 = "Eigenbeleg-Werkstatt-383.pdf"


def vorbereiten_383():
    async def vorher(seite):
        from test_dienst import _eigenbeleg_383

        await vorbereiten_167()(seite)
        _eigenbeleg_383(seite.m, "Z-AUS", 490, datum=tag_vor(30), name=EIGEN_383)
    return vorher


async def test_383_ac5_ac6_anhang_ersetzt_den_eigenbeleg_und_die_belegansicht_sagt_es(anhaenge_seite, tmp_path):
    # GIVEN BuHa (1440 px), der offene Anhang passt zur Zahlung mit Eigenbeleg
    seite = await anhaenge_seite(_standard_167("scan-auftrag-118.pdf"), zahlungen=zahlungen_219(), vorher=vorbereiten_383())
    await expect(seite.locator("#anhang h2")).to_have_text("Beispiel Werkstatt GmbH")
    # THEN die Zeile „Zahlung im Konto“ nennt den Eigenbeleg und die Folge
    zeile = konto_219(seite)
    await expect(zeile.locator("b")).to_have_text(f"Belegt mit Eigenbeleg {EIGEN_383}")
    await expect(zeile.locator("small")).to_have_text("die Rechnung ersetzt ihn")
    await expect(zeile).to_have_class(re.compile(r"\bok\b"))
    # THEN der Hauptknopf nennt in der Folge den Eigenbeleg-Fall, ein Kasten fehlt (#457)
    await expect(seite.locator("#archivierenFolge")).to_have_text(
        f"Wird der Zahlung vom {kurz(tag_vor(30))} (4,90 €) zugeordnet, ersetzt den Eigenbeleg")
    assert await seite.evaluate(KEIN_SEITLICHES_ROLLEN)
    await seite.screenshot(path=str(tmp_path / "383-anhang.png"))
    # WHEN „Archivieren und zuordnen“ THEN verschwindet der Anhang aus den Aufgaben
    await knopf(seite, "Archivieren und zuordnen").click()
    await expect(seite.locator("#leiste")).to_be_visible()
    await expect(anhang_zeile(seite, "scan-auftrag-118.pdf")).to_have_count(0)
    # WHEN die Belegansicht den Eigenbeleg zeigt THEN „Ersetzt durch …, am …“ statt „Kein Beleg“
    await seite.locator("#navBelege").click()
    await seite.locator("#belegZeilen").get_by_text(EIGEN_383).first.click()
    await expect(seite.locator("#belegZeiten")).to_contain_text("Ersetzt durch scan-auftrag-118.pdf, am")
    await expect(seite.locator("#belegZeiten")).not_to_contain_text("Kein Beleg")
    await seite.screenshot(path=str(tmp_path / "383-beleg.png"))


# ---- #365 Knopf „Eigenbeleg erstellen“ an der Zahlung ----

def eigenbeleg_fenster_365(seite):
    return seite.locator("#eigenbelegFenster")


async def test_365_knopf_nur_an_der_ausgabe_oeffnet_ein_fenster_mit_bestaetigung(anhaenge_seite):
    seite = await anhaenge_seite([], zahlungen=zahlungen_beispiel())
    knopf = seite.get_by_role("button", name="Eigenbeleg erstellen …", exact=True)
    await expect(seite.locator("#zahlung h2")).to_have_text("−4,90 €")
    await expect(knopf).to_be_visible()
    fenster = eigenbeleg_fenster_365(seite)
    await expect(fenster).to_be_hidden()  # öffnet sich nie von selbst (BED-07)
    await zahlung_waehlen(seite, 1)  # der Zahlungseingang
    await expect(seite.locator("#zahlung h2")).to_have_text("+2.500,00 €")
    await expect(knopf).to_be_hidden()
    await zahlung_waehlen(seite, 0)
    await knopf.click()
    await expect(fenster).to_be_visible()
    await expect(fenster.get_by_text("Beispielbank AG · −4,90 €", exact=False)).to_be_visible()
    await expect(fenster.get_by_text("bleibt für immer im Archiv", exact=False)).to_be_visible()
    await expect(fenster.locator("#eigenbelegEmpfaengerZeile")).to_be_hidden()  # der Name ist bekannt
    ablegen = fenster.get_by_role("button", name="Eigenbeleg ablegen", exact=True)
    await expect(ablegen).to_be_disabled()  # ohne Anlass nichts
    await fenster.get_by_role("button", name="Abbrechen", exact=True).click()
    await expect(fenster).to_be_hidden()
    assert seite.m.index() == [] and zuordnung_zeilen(seite) == []  # nichts abgelegt
    await knopf.click()
    await seite.keyboard.press("Escape")
    await expect(fenster).to_be_hidden()
    assert seite.m.index() == []


async def test_365_anlass_bestaetigt_legt_ab_zahlung_verschwindet_und_die_leiste_meldet_es(anhaenge_seite):
    seite = await anhaenge_seite([], zahlungen=zahlungen_beispiel())
    await seite.get_by_role("button", name="Eigenbeleg erstellen …", exact=True).click()
    fenster = eigenbeleg_fenster_365(seite)
    await fenster.locator("#eigenbelegAnlass").fill("Parken am Bahnhof")
    await fenster.get_by_role("button", name="Eigenbeleg ablegen", exact=True).click()
    await expect(fenster).to_be_hidden()
    await expect(seite.get_by_text("Eigenbeleg erstellt und abgelegt: Beispielbank AG", exact=True)).to_be_visible()
    await expect(zahlung_zeilen(seite)).to_have_count(1)
    await expect(seite.locator("#zahlung h2")).to_have_text("+2.500,00 €")
    assert zuordnung_zeilen(seite) == [("Z-AUS", "eigenbeleg")]
    assert [e.quelle for e in seite.m.index()] == ["eigenbeleg"]


async def test_365_ohne_namen_fragt_das_fenster_nach_dem_empfaenger(anhaenge_seite):
    from conftest import zahlung

    seite = await anhaenge_seite([], zahlungen=[zahlung("Z-AUS", tag_vor(30), -490, "", "Karte")])
    await seite.get_by_role("button", name="Eigenbeleg erstellen …", exact=True).click()
    fenster = eigenbeleg_fenster_365(seite)
    await expect(fenster.locator("#eigenbelegEmpfaengerZeile")).to_be_visible()
    ablegen = fenster.get_by_role("button", name="Eigenbeleg ablegen", exact=True)
    await fenster.locator("#eigenbelegAnlass").fill("Parken am Bahnhof")
    await expect(ablegen).to_be_disabled()  # der Empfänger fehlt noch
    await fenster.locator("#eigenbelegEmpfaenger").fill("Parkhaus Beispiel")
    await ablegen.click()
    await expect(fenster).to_be_hidden()
    await expect(zahlung_zeilen(seite)).to_have_count(0)
    assert [e.quelle for e in seite.m.index()] == ["eigenbeleg"]


async def test_365_fehler_bleibt_im_fenster_und_nichts_wird_abgelegt(anhaenge_seite):
    seite = await anhaenge_seite([], zahlungen=zahlungen_beispiel())
    await seite.get_by_role("button", name="Eigenbeleg erstellen …", exact=True).click()
    fenster = eigenbeleg_fenster_365(seite)
    await fenster.locator("#eigenbelegAnlass").fill("东京停车场")
    await fenster.get_by_role("button", name="Eigenbeleg ablegen", exact=True).click()
    await expect(fenster.locator("#eigenbelegMeldung")).to_have_text(
        "Der Eigenbeleg kann nur lateinische Schrift abbilden. Bitte schreib Anlass und Empfänger so.")
    await expect(fenster).to_be_visible()
    await expect(zahlung_zeilen(seite)).to_have_count(2)
    assert seite.m.index() == []


# ==== #425: Quittung eines Zahlungsdienstes mit abgelaufenem Link (erfundene Daten, echter Weg ohne Netz) =============

LINK_425 = "https://dashboard.zahlungsdienst.example/receipts/payment/AbC123"
BETREFF_425 = "Your Beispiel App receipt [#1234-5678]"


async def _seite_425(anhaenge_seite, monkeypatch, text):
    from conftest import abruf_249, link_fall

    from belege.eingang import linkabruf

    monkeypatch.setattr(linkabruf, "lade", abruf_249(None, linkabruf.ABGELAUFEN))

    async def vorher(seite):
        seite.h425 = link_fall(seite.m, betreff=BETREFF_425, text=text)

    seite = await anhaenge_seite([], vorher=vorher)
    await expect(anhang_zeilen(seite)).to_have_count(1)
    return seite


async def test_425_abgelaufener_link_ohne_betrag_sagt_es_am_anhang(anhaenge_seite, monkeypatch):
    seite = await _seite_425(anhaenge_seite, monkeypatch, f"Receipt from Beispiel App\nView receipt: {LINK_425}\n")
    await knopf(seite, "Mail archivieren").click()
    satz = seite.locator("#anhang").get_by_text(re.compile("Rechnungslink abgelaufen, beim Anbieter neu anfordern"))
    await expect(satz).to_be_visible()
    await expect(anhang_zeilen(seite)).to_have_count(1)
    assert seite.m.zustand()["anhaenge"][seite.h425]["stand"] == "offen"


async def test_425_quittung_mit_betrag_und_nummer_wird_trotz_abgelaufenem_link_archiviert(anhaenge_seite, monkeypatch):
    text = f"Receipt from Beispiel App\nReceipt #1234-5678\nAmount paid\n9,99 EUR\nView receipt: {LINK_425}\n"
    seite = await _seite_425(anhaenge_seite, monkeypatch, text)
    await knopf(seite, "Mail archivieren").click()
    await expect(anhang_zeilen(seite)).to_have_count(0)
    assert seite.h425 not in seite.m.zustand()["anhaenge"]


# ==== #457 Teil 2: Mail ohne Datei, „Rechnung hochladen“ ======================================================


async def test_457_mail_ohne_datei_zeigt_tatsache_und_hauptknopf_rechnung_hochladen(anhaenge_seite):
    # GIVEN eine offene Mail, deren Rechnung nicht anhängt
    seite = await anhaenge_seite(_standard_167("reiseunterlagen.pdf"), vorher=vorbereiten_167(mail=True))
    await expect(seite.locator("#anhang h2")).to_have_text("Beispiel Bahn")
    # THEN steht die Tatsache statt „Datei“, der Hauptknopf ist „Rechnung hochladen“ mit Folge, leise „Mail archivieren“, „Weglassen“
    assert ["Anhang", "Keine Datei, die Rechnung hängt nicht an"] in await anhang_angaben(seite)
    assert "Datei" not in [t for t, _ in await anhang_angaben(seite)]
    await expect(seite.get_by_role("link", name="Mail ansehen")).to_be_visible()
    await expect(knopf(seite, "Rechnung hochladen")).to_have_class(re.compile(r"^btn$"))
    await expect(seite.get_by_text("Du wählst die Datei; sie kommt ins Archiv, diese Mail wird weggelassen", exact=True)).to_be_visible()
    await expect(knopf(seite, "Mail archivieren")).to_have_class(re.compile(r"\bquiet\b"))
    await expect(seite.get_by_text("Wenn die Rechnung im Mailtext steht", exact=True)).to_be_visible()
    await expect(knopf(seite, "Weglassen")).to_be_visible()
    await expect(knopf(seite, "Ohne Zahlung archivieren")).to_be_hidden()
    assert await seite.evaluate(KEIN_SEITLICHES_ROLLEN)


async def test_457_rechnung_hochladen_legt_die_datei_ab_und_laesst_die_mail_weg(anhaenge_seite):
    # GIVEN eine offene Mail ohne Datei und eine passende offene Zahlung
    seite = await anhaenge_seite(_standard_167("reiseunterlagen.pdf"), zahlungen=zahlungen_254(),
                                 vorher=vorbereiten_167(mail=True))
    await expect(seite.locator("#anhang h2")).to_have_text("Beispiel Bahn")
    daten = rechnung_254()
    # WHEN die Datei über „Rechnung hochladen“ gewählt und im Fenster abgelegt wird
    async with seite.expect_file_chooser() as wahl:
        await knopf(seite, "Rechnung hochladen").click()
    await (await wahl.value).set_files({"name": "rechnung-254.pdf", "mimeType": "application/pdf", "buffer": daten})
    await fenster_knopf_254(seite, "Ablegen und zuordnen").click()
    # THEN liegt die Rechnung im Archiv, die Mail ist weggelassen und steht nicht mehr offen
    await expect(seite.locator("#leisteText")).to_be_visible()
    await expect(anhang_zeile(seite, "Ihre Reiseunterlagen")).to_have_count(0)
    assert hashlib.sha256(daten).hexdigest() in [e.sha256 for e in seite.m.index()]
    assert seite.m.zustand()["anhaenge"][seite.m.sha("reiseunterlagen.pdf")]["stand"] == "weglassen"


# ==== #491: „Andere offene Belege“ öffnen, DATEV-Zeile ===============================================================

async def test_491_zahl_oeffnet_belege_mit_grund_und_handgriffen(uebergabe_seite, tmp_path):
    """GIVEN eine Kundengutschrift als anderer offener Beleg WHEN die Zahl angeklickt wird THEN steht er mit Grund und
    Handgriffen da; „Das ist kein Beleg“ nimmt ihn heraus, „Rückgängig“ holt ihn auf derselben Seite zurück."""
    from belege import config, manifest
    from belege.archiv import LokalesArchiv

    seite = await uebergabe_seite(pfad="/#uebergabe")
    ordner = next(tmp_path.glob("uebergabe-*"))  # der Index, den der Dienst für „Stimmt nicht“ braucht
    manifest.baue_index(LokalesArchiv(ordner / "archiv"), config.lade(ordner / "config.toml").index_pfad)
    zeile = seite.locator("#uebergabe .kz", has_text="Andere offene Belege")
    await zeile.get_by_role("button", name="1 ansehen ›").click()
    beleg = seite.locator("#uebergabe .offen-belege li")
    await expect(beleg).to_have_count(1)
    await expect(beleg).to_contain_text("Gutschrift an einen Kunden.")
    await expect(beleg).to_contain_text("10,00 €")
    await expect(beleg.get_by_role("link", name="Beleg ansehen")).to_be_visible()
    await beleg.get_by_role("button", name="Das ist kein Beleg").click()
    await expect(seite.locator("#uebergabe").get_by_text("Andere offene Belege", exact=True)).to_have_count(0)
    await seite.locator("#rueckgaengig").click()
    await expect(seite.locator("#uebergabe").get_by_text("Andere offene Belege", exact=True)).to_be_visible()
    assert seite.url.endswith("/#uebergabe")


async def test_491_pruefen_oeffnet_die_pruefansicht(uebergabe_seite):
    """GIVEN ein Beleg mit mehreren Steuersätzen WHEN „1 ansehen ›“ und dann „Prüfen“ THEN steht seine Prüfansicht da."""
    seite = await uebergabe_seite(pfad="/#uebergabe")
    zeile = seite.locator("#uebergabe .kz", has_text="Beleg mit mehreren Steuersätzen")
    await zeile.get_by_role("button", name="1 ansehen ›").click()
    pruefen = seite.locator("#uebergabe .offen-belege li").get_by_role("button", name="Prüfen")
    await seite.set_viewport_size({"width": 390, "height": 900})  # schmal: das Wort bricht nicht um
    assert (await pruefen.bounding_box())["height"] <= 48
    await pruefen.click()
    await expect(seite.locator("#pruefen")).to_be_visible()
    await expect(seite.locator("#pruefBetrag")).to_have_text("50,00 €")


async def test_491_datev_zeile_nur_wenn_etwas_dort_liegt(uebergabe_seite, tmp_path):
    """GIVEN ohne Deckung keine Zeile; mit einer gedeckten Einnahme steht sie unter „Kommt ins Paket“."""
    from belege import zuordnung
    from conftest import zahlung, zahlungen_anlegen

    seite = await uebergabe_seite(pfad="/#uebergabe")
    await expect(seite.locator("#kommtDatev")).to_be_hidden()
    pfad = next(tmp_path.glob("uebergabe-*/bewegungen.sqlite"))
    zahlungen_anlegen(pfad, [zahlung("D-1", "2026-11-03", 100000, "Beispiel AG", "Ausgangsrechnung")])
    assert zuordnung.Speicher(pfad).decke_einzeln("D-1", "d" * 64, 100000, "2026-12-22T08:00:00+00:00")
    await seite.reload()
    await expect(seite.locator("#kommtDatev")).to_have_text(
        "Schon bei DATEV und deshalb nicht im Paket: 1 Zahlung · Ausgaben 0,00 € · Einnahmen 1.000,00 €")
