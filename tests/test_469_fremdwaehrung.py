"""#469: Beleg in fremder Währung in der Prüfansicht und im Gespräch: Betrag in Belegwährung, daneben die zugeordnete Zahlung
in Euro; Claude bekommt beides. Claude ist eine Attrappe (`hinweis_claude.rufe`), alle Namen, Beträge und Daten erfunden."""
from decimal import Decimal

from playwright.async_api import expect

from test_dienst import _claude_206
from test_oberflaeche import oeffne_pruefen, pruef_seite  # noqa: F401

ANTWORT = {"antwort": "Belastet wurden 110,52 € am 14.12.2026.", "vorschlag": None}


def _usd(sha, zahlungen=(("Z-USD", "2026-12-14", 11052),)):
    """vorher-Schritt: Hosting-Beleg als 119,00 USD gelesen, dazu die zugeordneten Zahlungen in Euro."""
    async def schritt(seite):
        from conftest import zahlung, zahlungen_anlegen

        from belege import zuordnung
        from belege.auslesen import Angaben

        sha_ = seite.sha[sha]
        zahlungen_anlegen(seite.m.bewegungen, [zahlung(f, d, -c, "Beispiel Hosting Inc") for f, d, c in zahlungen])
        angaben = Angaben(quelle="text", art="rechnung", rechnungsnummer="R-4471", datum="2026-12-12",
                          aussteller="Beispiel Hosting Inc", brutto=Decimal("119.00"), waehrung="USD")
        zuordnung.Speicher(seite.m.bewegungen).speichere({sha_: angaben}, [(f, sha_, c, "fremd") for f, _, c in zahlungen],
                                                         "2026-12-15T05:17:00+00:00")
    return schritt


async def _hosting(seite):
    await oeffne_pruefen(seite)
    await expect(seite.locator("#pruefSub")).to_contain_text("Hosting")


async def test_469_ac1_fremdwaehrung_zeigt_belegbetrag_und_belastete_zahlung(pruef_seite):
    seite = await pruef_seite(vorher=_usd("hosting-4471.pdf"))
    await expect(seite.locator("#buchungZeilen .zeile").nth(0).locator(".betrag")).to_have_text("119,00 $")
    await _hosting(seite)
    await expect(seite.locator("#pruefBetrag")).to_have_text("119,00 $")
    await expect(seite.locator("#pruefZahlung")).to_have_text("Belastet am 14.12.2026: 110,52 €")
    await expect(seite.locator("#pruefen")).not_to_contain_text("119,00 €")
    await seite.locator("#pruefen .seite-rechts").screenshot(path="docs/artifacts/469-fremdwaehrung/pruefansicht-hell.png")


async def test_469_ac1_mehrere_zahlungen_je_zeile(pruef_seite):
    seite = await pruef_seite(vorher=_usd("hosting-4471.pdf", (("Z-1", "2026-12-14", 6000), ("Z-2", "2026-12-20", 5052))))
    await _hosting(seite)
    await expect(seite.locator("#pruefZahlung")).to_have_text(
        "Belastet am 14.12.2026: 60,00 € · Belastet am 20.12.2026: 50,52 €")


async def test_469_ac3_ohne_zahlung_steht_das_als_tatsache_da(pruef_seite):
    seite = await pruef_seite(vorher=_usd("hosting-4471.pdf", ()))
    await _hosting(seite)
    await expect(seite.locator("#pruefBetrag")).to_have_text("119,00 $")
    await expect(seite.locator("#pruefZahlung")).to_have_text("Noch keine Zahlung zugeordnet")


async def test_469_ac4_euro_beleg_unveraendert(pruef_seite):
    seite = await pruef_seite()
    await _hosting(seite)
    await expect(seite.locator("#pruefBetrag")).to_have_text("119,00 €")
    await expect(seite.locator("#pruefZahlung")).to_be_hidden()


async def test_469_ac2_gespraech_bekommt_waehrung_und_zahlung(pruef_seite, monkeypatch):
    seite = await pruef_seite(vorher=_usd("hosting-4471.pdf"))
    seite.m.konfig.hinweis_claude = True
    claude = _claude_206(monkeypatch, ANTWORT)
    await _hosting(seite)
    await seite.locator("#gespraech").get_by_placeholder("Frag nach Konto, Steuer oder Lieferant").fill("Wie hoch war die Belastung?")
    await seite.locator("#gespraech").get_by_role("button", name="Fragen", exact=True).click()
    await expect(seite.locator("#gespraech .hinweis-verlauf li").nth(1)).to_contain_text("110,52 €")
    e = claude.eingaben[0]
    assert '"betrag": "119,00 USD"' in e and '{"datum": "2026-12-14", "betrag": "110,52 EUR"}' in e
