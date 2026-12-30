"""#483: In der Steuer-Aufteilung bucht das Gespräch nie einen Vorschlag mit nur einem Steuersatz (Karte, getipptes Ja,
Dienst), und Blättern behält die Eingaben. Claude ist eine Attrappe, alle Namen und Beträge sind erfunden."""
import pytest
from playwright.async_api import expect

from test_460_gespraech import _fragen, kasten
from test_dienst import VORSCHLAG_459, _claude_206
from test_oberflaeche import baumarkt_119, entscheidungen, pruef_seite, pruefen_mit, stimmt, teil_satz, teil_tippen, teil_zeilen  # noqa: F401

SATZ_483 = "Bei mehreren Steuersätzen buchst du mit „Stimmt so“."


async def _vorschlag_dann_aufteilung(pruef_seite, monkeypatch, *antworten):
    """Claude schlägt einen Satz vor, danach wechselt der Betreiber von Hand in die Steuer-Aufteilung."""
    claude = _claude_206(monkeypatch, *(antworten or (VORSCHLAG_459,)))
    seite = await pruefen_mit(pruef_seite, [baumarkt_119(stufe="unsicher")])
    seite.m.konfig.hinweis_claude = True
    seite.claude = claude
    await _fragen(seite, "Was ist das?")
    await expect(kasten(seite).get_by_role("button", name="So buchen")).to_be_visible()
    await seite.locator("#steuerTeilenLink").click()
    await expect(teil_zeilen(seite)).to_have_count(2)
    return seite


async def test_483_karte_bucht_in_der_aufteilung_keinen_einzelnen_satz(pruef_seite, monkeypatch):
    seite = await _vorschlag_dann_aufteilung(pruef_seite, monkeypatch)
    karte = kasten(seite).locator("li.karte")
    await expect(karte).to_contain_text(SATZ_483)
    await expect(karte.get_by_role("button")).to_have_count(0)
    assert entscheidungen(seite) == []


async def test_483_getipptes_ja_bucht_in_der_aufteilung_keinen_einzelnen_satz(pruef_seite, monkeypatch):
    seite = await _vorschlag_dann_aufteilung(pruef_seite, monkeypatch)
    await _fragen(seite, "Ja")
    await expect(kasten(seite).locator(".hinweis-verlauf li").last).to_have_text(SATZ_483)
    await expect(seite.locator("#aufteilen")).to_be_visible()
    assert entscheidungen(seite) == [] and len(seite.claude.eingaben) == 1
