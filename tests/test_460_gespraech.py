"""#460: Oberfläche „Mit Claude besprechen“ in der Prüfansicht (Variante A aus #459, Texte wörtlich). Claude ist eine
Attrappe (`hinweis_claude.rufe`), alle Namen und Daten erfunden."""
import asyncio
import sqlite3

import pytest
from playwright.async_api import expect

from test_dienst import GEBUCHT_459, VORSCHLAG_459, _claude_206
from test_370_leiste import GROESSEN, ganz_nach_unten, ueber_der_leiste
from test_oberflaeche import entscheidungen, oeffne_pruefen, pruef_seite, stimmt  # noqa: F401


def kasten(seite):
    return seite.locator("#gespraech")


async def _fragen(seite, text):
    await kasten(seite).get_by_placeholder("Frag nach Konto, Steuer oder Lieferant").fill(text)
    await kasten(seite).get_by_role("button", name="Fragen", exact=True).click()


async def _offen(pruef_seite, monkeypatch, *antworten, claude=True, groesse=None):
    seite = await (pruef_seite(groesse=groesse) if groesse else pruef_seite())
    seite.m.konfig.hinweis_claude = claude
    seite.claude = _claude_206(monkeypatch, *antworten) if antworten else None
    await oeffne_pruefen(seite)
    await expect(seite.locator("#pruefSub")).to_contain_text("Hosting")
    return seite


async def test_460_frage_vorschlag_in_den_feldern_und_so_buchen_geht_weiter(pruef_seite, monkeypatch):
    seite = await _offen(pruef_seite, monkeypatch, VORSCHLAG_459)
    await expect(kasten(seite).get_by_role("heading", name="Mit Claude besprechen")).to_be_visible()
    await _fragen(seite, "Ist das nicht Software?")
    verlauf = kasten(seite).locator(".hinweis-verlauf li")
    await expect(verlauf.nth(0)).to_have_text("DuIst das nicht Software?")
    await expect(verlauf.nth(1)).to_have_text("ClaudeDas ist eine Software-Lizenz.")
    karte = kasten(seite).locator("li.karte")
    await expect(karte).to_contain_text("Vorschlag von Claude")
    await expect(karte).to_contain_text("Lieferant: Beispiel Mobilfunk AG")
    await expect(karte).to_contain_text("Konto: Software und Lizenzen")
    await expect(karte).to_contain_text("Steuer: 7 % Vorsteuer")
    # Die Werte stehen sofort markiert oben in den Feldern
    await expect(seite.locator("#wahlLieferant")).to_have_value("70102")
    await expect(seite.locator("#wahlKonto")).to_have_value("4964")
    await expect(seite.locator("#wahlSteuer")).to_have_value("k402")
    for feld in ("#wahlLieferant", "#wahlKonto", "#wahlSteuer"):
        await expect(seite.locator(feld)).to_have_class("feld von-claude")
    await expect(kasten(seite).get_by_placeholder("Frag nach Konto, Steuer oder Lieferant")).to_have_value("")
    await karte.get_by_role("button", name="So buchen", exact=True).click()
    await expect(seite.locator("#leisteText")).to_have_text(GEBUCHT_459)
    await expect(seite.locator("#pruefStand")).to_have_text("1 von 2")  # weiter wie nach „Stimmt so“
    await expect(seite.locator("#pruefSub")).not_to_contain_text("Hosting")
    await expect(kasten(seite).locator(".hinweis-verlauf li")).to_have_count(0)  # nächste Buchung, eigenes Gespräch
    await expect(seite.locator("#wahlKonto")).not_to_have_class("feld von-claude")
    assert entscheidungen(seite) == [(seite.sha["hosting-4471.pdf"], "geaendert", 70102, 4964, "402")]
    assert len(seite.claude.eingaben) == 1


async def test_460_kurzes_ja_bucht_ohne_claude(pruef_seite, monkeypatch):
    seite = await _offen(pruef_seite, monkeypatch, VORSCHLAG_459)
    await _fragen(seite, "Was ist das?")
    await expect(kasten(seite).locator("li.karte")).to_be_visible()
    await _fragen(seite, "Ja, so buchen.")
    await expect(seite.locator("#leisteText")).to_have_text(GEBUCHT_459)
    await expect(seite.locator("#pruefStand")).to_have_text("1 von 2")
    assert len(seite.claude.eingaben) == 1 and len(entscheidungen(seite)) == 1


async def test_460_geaendertes_feld_verliert_die_markierung_und_verlauf_bleibt(pruef_seite, monkeypatch):
    seite = await _offen(pruef_seite, monkeypatch, VORSCHLAG_459)
    await _fragen(seite, "Was ist das?")
    await expect(seite.locator("#wahlKonto")).to_have_class("feld von-claude")
    await seite.locator("#wahlKonto").select_option("4930")
    await expect(seite.locator("#wahlKonto")).to_have_class("feld")
    await expect(seite.locator("#wahlSteuer")).to_have_class("feld von-claude")
    await seite.locator("#pruefNach").click()
    await expect(kasten(seite).locator(".hinweis-verlauf li")).to_have_count(0)
    await seite.locator("#pruefVor").click()  # gespeicherter Verlauf kommt vom Dienst zurück
    await expect(kasten(seite).locator(".hinweis-verlauf li")).to_have_count(3)
    await expect(kasten(seite).locator("li.karte").get_by_role("button", name="So buchen")).to_be_visible()


async def test_460_weitere_frage_nimmt_dem_alten_vorschlag_den_knopf(pruef_seite, monkeypatch):
    seite = await _offen(pruef_seite, monkeypatch, VORSCHLAG_459, {"antwort": "Bleibt so.", "vorschlag": None})
    await _fragen(seite, "Was ist das?")
    await _fragen(seite, "Und warum?")
    await expect(kasten(seite).locator(".hinweis-verlauf li")).to_have_count(5)
    await expect(kasten(seite).locator("li.karte")).to_have_count(1)
    await expect(kasten(seite).get_by_role("button", name="So buchen")).to_have_count(0)


@pytest.mark.parametrize("antwort, satz", [
    ("exit", "Claude hat nicht verständlich geantwortet. Frag bitte noch einmal."),
    ({"aktion": "buchen"}, "Noch nicht gebucht: Es gibt keinen Vorschlag von Claude."),
])
async def test_460_fehler_im_verlauf_als_satz(pruef_seite, monkeypatch, antwort, satz):
    seite = await _offen(pruef_seite, monkeypatch, antwort)
    await _fragen(seite, "Bitte buchen")
    await expect(kasten(seite).locator(".hinweis-verlauf li").last).to_have_text(satz)
    assert entscheidungen(seite) == []


async def test_460_claude_aus_sagt_es_und_behaelt_den_text(pruef_seite, monkeypatch):
    seite = await _offen(pruef_seite, monkeypatch, claude=False)
    await _fragen(seite, "Was ist das?")
    await expect(kasten(seite).get_by_role("alert")).to_have_text("Claude ist hier ausgeschaltet.")
    await expect(kasten(seite).get_by_placeholder("Frag nach Konto, Steuer oder Lieferant")).to_have_value("Was ist das?")


async def test_460_knopf_fragen_erst_mit_text_und_stimmt_so_bleibt(pruef_seite, monkeypatch):
    seite = await _offen(pruef_seite, monkeypatch, VORSCHLAG_459)
    await expect(kasten(seite).get_by_role("button", name="Fragen", exact=True)).to_be_disabled()
    await kasten(seite).get_by_placeholder("Frag nach Konto, Steuer oder Lieferant").fill("  ")
    await expect(kasten(seite).get_by_role("button", name="Fragen", exact=True)).to_be_disabled()
    await expect(stimmt(seite)).to_be_visible()


HOSTING_460 = {"antwort": "Das ist Webhosting, also Internet.", "vorschlag": {"lieferant": 70101, "konto": 4920, "schluessel": "401"}}


@GROESSEN
async def test_460_ganz_unten_stehen_eingabe_und_so_buchen_ueber_der_leiste(pruef_seite, monkeypatch, groesse):
    seite = await _offen(pruef_seite, monkeypatch, HOSTING_460, groesse=groesse)
    await _fragen(seite, "Ist das Internet?")
    await expect(kasten(seite).locator("li.karte")).to_contain_text("Lieferant: Beispiel Hosting GmbH")
    await ganz_nach_unten(seite, ".seite-rechts")
    for ort in (kasten(seite).get_by_role("button", name="So buchen"), kasten(seite).get_by_role("button", name="Fragen", exact=True),
                kasten(seite).get_by_placeholder("Frag nach Konto, Steuer oder Lieferant")):
        assert await ueber_der_leiste(seite, ort)


FELD_460 = "Frag nach Konto, Steuer oder Lieferant"


async def _haelt_an(seite):
    """Hält die Antwort des Dienstes auf die Frage an, bis `frei.set()` gerufen wird."""
    import asyncio
    frei = asyncio.Event()

    async def halten(route):
        if route.request.method != "POST":
            return await route.continue_()
        await frei.wait()
        await route.continue_()

    await seite.route("**/api/buchungen/*/claude*", halten)
    return frei


async def test_470_gesendeter_text_verlaesst_das_feld_sobald_er_im_verlauf_steht(pruef_seite, monkeypatch):
    seite = await _offen(pruef_seite, monkeypatch, VORSCHLAG_459)
    frei = await _haelt_an(seite)
    feld = kasten(seite).get_by_placeholder(FELD_460)
    await feld.fill("Ist das nicht Software?")
    await feld.press("ControlOrMeta+Enter")  # per Tastatur
    await expect(kasten(seite).locator(".hinweis-verlauf li").first).to_have_text("DuIst das nicht Software?")
    await expect(kasten(seite).locator(".wartet")).to_be_visible()  # Claude antwortet noch
    await expect(feld).to_have_value("")
    # Der Knopf zeigt seine Beschriftung, nie eine rohe Zahl (#470)
    await expect(kasten(seite).locator("#gespraechFragen")).to_have_text("Fragen")
    frei.set()
    await expect(kasten(seite).locator("li.karte")).to_be_visible()
    await expect(feld).to_have_value("")


async def test_470_knopf_leert_das_feld_ebenso(pruef_seite, monkeypatch):
    seite = await _offen(pruef_seite, monkeypatch, VORSCHLAG_459)
    frei = await _haelt_an(seite)
    feld = kasten(seite).get_by_placeholder(FELD_460)
    await _fragen(seite, "Was ist das?")
    await expect(kasten(seite).locator(".wartet")).to_be_visible()
    await expect(feld).to_have_value("")
    frei.set()
    await expect(kasten(seite).locator("li.karte")).to_be_visible()


async def test_470_scheitert_das_senden_steht_der_text_wieder_im_feld(pruef_seite, monkeypatch):
    seite = await _offen(pruef_seite, monkeypatch, claude=False)
    feld = kasten(seite).get_by_placeholder(FELD_460)
    await _fragen(seite, "Was ist das?")
    await expect(kasten(seite).get_by_role("alert")).to_have_text("Claude ist hier ausgeschaltet.")
    await expect(feld).to_have_value("Was ist das?")
    await expect(kasten(seite).locator("#gespraechFragen")).to_have_text("Fragen")
    await expect(kasten(seite).locator("#gespraechFragen")).to_be_enabled()


@GROESSEN
async def test_477_fragen_knopf_liegt_nie_unter_der_leiste_solange_das_feld_sichtbar_ist(pruef_seite, monkeypatch, groesse):
    # GIVEN die Prüfansicht mit Gespräch; WHEN die Spalte bzw. Seite in Schritten gerollt wird
    seite = await _offen(pruef_seite, monkeypatch, VORSCHLAG_459, groesse=groesse)
    await expect(kasten(seite).get_by_role("button", name="Fragen", exact=True)).to_be_attached()
    zu_sehen = await seite.evaluate("""async () => {
      const feld = document.querySelector('#gespraechText'), knopf = document.querySelector('#gespraechFragen');
      const nav = document.querySelector('#nav').getBoundingClientRect().top, bad = [];
      const spalte = document.querySelector('.seite-rechts');
      const rolle = spalte && spalte.scrollHeight > spalte.clientHeight + 1 ? spalte : document.scrollingElement;
      const max = rolle.scrollHeight;
      for (let y = 0; y <= max; y += 40) {
        rolle.scrollTop = y; await new Promise(r => setTimeout(r, 30));
        const f = feld.getBoundingClientRect(), k = knopf.getBoundingClientRect();
        if (f.top < 0 || f.bottom > nav) continue;  // Feld nicht ganz sichtbar: nichts zu prüfen
        const t = document.elementFromPoint(k.left + k.width / 2, Math.min(k.top + k.height / 2, innerHeight - 1));
        if (k.bottom > nav + 0.5 || !(t === knopf || knopf.contains(t))) bad.push([y, k.top, k.bottom, nav]);
      }
      return bad;
    }""")
    assert zu_sehen == []


# ---- #479: Vorschlag mit mehreren Steuersätzen ----

TEILE_479 = {"antwort": "Ein Teil mit 7 %, der Rest mit 19 %.", "vorschlag": {
    "lieferant": 70104, "konto": 4650, "teile": [{"schluessel": "402", "betrag": 2140}, {"schluessel": "401", "betrag": 1785}]}}


async def _mehrere_479(pruef_seite, monkeypatch, *antworten):
    from test_oberflaeche import mehrere_beleg

    seite = await pruef_seite([mehrere_beleg(lieferant=70101, konto=4920)])
    seite.m.konfig.hinweis_claude = True
    seite.claude = _claude_206(monkeypatch, *antworten)
    await oeffne_pruefen(seite)
    await expect(seite.locator("#aufteilen")).to_be_visible()
    return seite


async def test_479_vorschlag_mit_teilen_in_karte_und_aufteilung_so_buchen_bucht(pruef_seite, monkeypatch):
    seite = await _mehrere_479(pruef_seite, monkeypatch, TEILE_479)
    await _fragen(seite, "Wie buche ich das?")
    karte = kasten(seite).locator("li.karte")
    await expect(karte).to_contain_text("Lieferant: Beispiel Feinkost GmbH")
    await expect(karte).to_contain_text("Konto: Bewirtung")
    await expect(karte).to_contain_text("Steuer: 7 % Vorsteuer auf 21,40 €")
    await expect(karte).to_contain_text("Steuer: 19 % Vorsteuer auf 17,85 €")
    # Lieferant, Konto und die Teile stehen markiert bzw. eingetragen in der Ansicht, wie von Hand aufgeteilt
    await expect(seite.locator("#wahlLieferant")).to_have_value("70104")
    await expect(seite.locator("#wahlKonto")).to_have_value("4650")
    for feld in ("#wahlLieferant", "#wahlKonto"):
        await expect(seite.locator(feld)).to_have_class("feld von-claude")
    zeilen = seite.locator("#aufteilen .teil-zeile")
    await expect(zeilen).to_have_count(2)
    assert await zeilen.locator("select.teil-satz").evaluate_all("l => l.map(s => s.value)") == ["402", "401"]
    assert await zeilen.locator(".teil-betrag").evaluate_all("l => l.map(i => i.value)") == ["21,40", "17,85"]
    await expect(seite.locator("#restbetrag")).to_have_text("0,00 €")
    await expect(stimmt(seite)).to_be_enabled()
    await karte.get_by_role("button", name="So buchen", exact=True).click()
    await expect(seite.locator("#leisteText")).to_have_text(
        "Gebucht: Beispiel Feinkost GmbH, Bewirtung, 7 % Vorsteuer auf 21,40 € und 19 % Vorsteuer auf 17,85 €. "
        "Gilt ab jetzt für alle Belege von Beispiel Feinkost GmbH.")
    sha = next(iter(seite.sha.values()))
    assert entscheidungen(seite) == [(sha, "geaendert", 70104, 4650, None)]


# ---- #479 auf #480: der Beleg nennt nur einen Steuersatz, Claude teilt ihn trotzdem auf ----

EINZEL_TEILE_479 = {"antwort": "Ein Teil mit 7 %, der Rest ohne Steuer.", "vorschlag": {
    "lieferant": 70104, "konto": 4650, "teile": [{"schluessel": "402", "betrag": 10000}, {"schluessel": "", "betrag": 1900}]}}
EINZEL_479 = {"antwort": "Alles mit 19 %.", "vorschlag": {"lieferant": 70103, "konto": 4930, "schluessel": "401"}}


async def _einzel_479(pruef_seite, monkeypatch, *antworten):
    from test_oberflaeche import baumarkt_119

    seite = await pruef_seite([baumarkt_119()])
    seite.m.konfig.hinweis_claude = True
    seite.claude = _claude_206(monkeypatch, *antworten)
    await oeffne_pruefen(seite)
    await expect(seite.locator("#steuerZeile")).to_be_visible()
    return seite


async def _aufgeteilt_479(seite, betraege):
    zeilen = seite.locator("#aufteilen .teil-zeile")
    await expect(seite.locator("#aufteilen")).to_be_visible()
    await expect(zeilen).to_have_count(len(betraege))
    assert await zeilen.locator(".teil-betrag").evaluate_all("l => l.map(i => i.value)") == betraege
    await expect(seite.locator("#steuerZeile")).to_be_hidden()
    await expect(seite.locator("#steuerTeilenLink")).to_be_hidden()


@pytest.mark.parametrize("weg", ["ja", "knopf", "stimmt"])
async def test_479_teile_bei_einem_erkannten_satz_oeffnen_die_aufteilung_und_buchen(pruef_seite, monkeypatch, weg):
    seite = await _einzel_479(pruef_seite, monkeypatch, EINZEL_TEILE_479)
    await _fragen(seite, "Wie buche ich das?")
    await _aufgeteilt_479(seite, ["100,00", "19,00"])
    await expect(seite.locator("#wahlLieferant")).to_have_value("70104")
    await expect(seite.locator("#wahlKonto")).to_have_value("4650")
    await expect(seite.locator("#restbetrag")).to_have_text("0,00 €")
    if weg == "ja":
        await _fragen(seite, "Ja")
    elif weg == "knopf":
        await kasten(seite).get_by_role("button", name="So buchen", exact=True).click()
    else:
        await stimmt(seite).click()
    await expect(seite.get_by_text("Alle Buchungen geprüft.", exact=True)).to_be_visible()
    sha = next(iter(seite.sha.values()))
    assert entscheidungen(seite) == [(sha, "geaendert", 70104, 4650, None)]
    db = sqlite3.connect(seite.m.buchungen_db)
    assert db.execute("SELECT teile FROM entscheidung").fetchall() == [('[["402", 10000, 654], ["", 1900, 0]]',)]
    assert db.execute("SELECT COUNT(*) FROM regel").fetchone() == (0,)  # einmalige Aufteilung, keine Regel (#480)
    db.close()


async def test_479_neuer_vorschlag_mit_einem_satz_fuehrt_zurueck_zur_steuerzeile(pruef_seite, monkeypatch):
    seite = await _einzel_479(pruef_seite, monkeypatch, EINZEL_TEILE_479, EINZEL_479)
    await _fragen(seite, "Wie buche ich das?")
    await _aufgeteilt_479(seite, ["100,00", "19,00"])
    await _fragen(seite, "Nein, alles mit 19 %")
    await expect(seite.locator("#aufteilen")).to_be_hidden()
    await expect(seite.locator("#steuerZeile")).to_be_visible()
    await expect(seite.locator("#wahlSteuer")).to_have_value("k401")
    await stimmt(seite).click()
    await expect(seite.get_by_text("Alle Buchungen geprüft.", exact=True)).to_be_visible()
    assert [e[2:] for e in entscheidungen(seite)] == [(70103, 4930, "401")]


async def test_479_aufteilen_von_hand_bleibt_trotz_vorschlag_mit_einem_satz(pruef_seite, monkeypatch):
    from test_oberflaeche import baumarkt_119

    seite = await pruef_seite([baumarkt_119(), baumarkt_119("zweiter.pdf", datum="2026-12-11", rechnungsnummer="B-120")])
    seite.m.konfig.hinweis_claude = True
    _claude_206(monkeypatch, EINZEL_479)
    await oeffne_pruefen(seite)
    await _fragen(seite, "Wie buche ich das?")
    await expect(kasten(seite).locator("li.karte")).to_have_count(1)
    await seite.locator("#steuerTeilenLink").click()
    await expect(seite.locator("#aufteilen")).to_be_visible()
    await seite.locator("#pruefNach").click()
    await expect(seite.locator("#steuerZeile")).to_be_visible()
    await seite.locator("#pruefVor").click()
    await expect(kasten(seite).locator("li.karte")).to_have_count(1)  # Verlauf ist wieder geladen
    await expect(seite.locator("#aufteilen")).to_be_visible()
    await expect(seite.locator("#steuerZeile")).to_be_hidden()


async def test_479_teile_schliessen_eine_offene_konto_aufteilung(pruef_seite, monkeypatch):
    seite = await _einzel_479(pruef_seite, monkeypatch, EINZEL_TEILE_479)
    await seite.locator("#kontenLink").click()
    await expect(seite.locator("#konten")).to_be_visible()
    await _fragen(seite, "Wie buche ich das?")
    await _aufgeteilt_479(seite, ["100,00", "19,00"])
    await expect(seite.locator("#konten")).to_be_hidden()
    await expect(stimmt(seite)).to_be_enabled()


async def test_479_antwort_mit_einem_satz_nach_dem_weiterblaettern_hebt_claudes_teile_auf(pruef_seite, monkeypatch):
    """Felder und Karte dürfen nie Verschiedenes zeigen: Die Antwort kam an, während ein anderer Beleg offen war."""
    from test_oberflaeche import baumarkt_119

    seite = await pruef_seite([baumarkt_119(), baumarkt_119("zweiter.pdf", datum="2026-12-11", rechnungsnummer="B-120")])
    seite.m.konfig.hinweis_claude = True
    _claude_206(monkeypatch, EINZEL_TEILE_479, EINZEL_479)
    await oeffne_pruefen(seite)
    await _fragen(seite, "Wie buche ich das?")
    await _aufgeteilt_479(seite, ["100,00", "19,00"])
    gehalten = asyncio.Event()

    async def halten(route):
        antwort = await route.fetch()
        await gehalten.wait()
        await route.fulfill(response=antwort)

    await seite.route(lambda u: u.endswith("/claude"), lambda r: halten(r) if r.request.method == "POST" else r.continue_())
    await _fragen(seite, "Nein, alles mit 19 %")
    await seite.locator("#pruefNach").click()
    await expect(seite.locator("#steuerZeile")).to_be_visible()
    async with seite.expect_response(lambda a: a.request.method == "POST"):
        gehalten.set()
    await seite.locator("#pruefVor").click()
    await expect(kasten(seite).locator("li.karte")).to_have_count(2)
    await expect(seite.locator("#aufteilen")).to_be_hidden()
    await expect(seite.locator("#steuerZeile")).to_be_visible()
    await expect(seite.locator("#wahlSteuer")).to_have_value("k401")
