"""Der Konnektor für die Claude-App (#15), geprüft über den echten Weg POST /mcp des Dienstes. Alle Daten sind erfunden:
Belege aus beispiele/belege/ in einem lokalen Archiv unter tmp_path und eine erfundene Merkliste (conftest)."""
import math
import os

import pytest

from belege import dienst, konnektor, manifest, texte_de
from conftest import Bestand, Merkliste, anhaenge_standard, belege_standard, claude_tokens

K = texte_de.KONNEKTOR
ANWEISUNG = (
    "BuHa ist ein Belegarchiv: archivierte Belege, die unveränderbar aufbewahrt werden, und offene "
    "Anhänge aus dem Postfach, über die noch entschieden wird. Was offen ist, zeigt offene_anhaenge. Die Belege eines "
    "Monats zeigt belege_monat, den Monat gibst du als JJJJ-MM an. Einen einzelnen Beleg zeigt beleg_lesen mit seiner "
    "Kennung. Einen offenen Anhang archivierst du mit anhang_archivieren oder lässt ihn mit anhang_weglassen weg; was "
    "weggelassen ist, zeigt weggelassene_anhaenge, und mit anhang_zurueckholen holst du einen weggelassenen Anhang "
    "zurück. Das alles nur nach ausdrücklichem Ja: Nenne vorher den Anhang mit Absender, Betreff und Datum und "
    "den geplanten Schritt und lass ihn dir bestätigen. Archivieren legt die Datei unveränderbar ins Archiv und lässt "
    "sich nicht rückgängig machen. Löschen geht nicht, weder Belege noch Anhänge. Die Kennung brauchst du nur für die Werkzeuge; nenne in Antworten Absender, Betreff und Datum. Die "
    "Werkzeuge für Belege und Anhänge kennen nur Absender, Betreff, Datei und Zeiten, nicht den Inhalt der Dateien: "
    "Beträge oder Inhalte erfindest du nicht, sondern verweist auf das Original. Zeiten sind deutsche Ortszeit. "
    "Buchungsvorschläge zum Prüfen zeigt offene_buchungen, die Auswahl an Lieferanten, Konten und Steuer zeigt "
    "buchungsauswahl. Mit buchung_entscheiden bestätigst oder änderst du eine Buchung, auch das nur nach "
    "ausdrücklichem Ja: Nenne vorher Lieferant, Datum, Betrag, Vorschlag und die geplante Entscheidung und lass sie dir "
    "bestätigen. Eine Änderung gilt ab jetzt für alle Belege dieses Lieferanten. Eine Entscheidung lässt sich nicht "
    "zurücknehmen, und gelöscht wird nichts. Passt ein Beleg nicht (kein Beleg, etwa Werbung oder ein Doppel, oder "
    "falsche Zahlung), markierst du ihn mit buchung_stimmt_nicht, auch das nur nach ausdrücklichem Ja mit dem Grund; "
    "buchung_stimmt_nicht_zurueck nimmt es zurück. Kontobewegungen und ob ein Beleg da ist, zeigt "
    "kontobewegungen_suchen, nur zum Lesen: kein Zuordnen, kein Kontostand, keine Überweisung.")


def _anhaenge(*namen):
    standard = {a["dateiname"]: a for a in anhaenge_standard()}
    return [standard[n] for n in namen]


ZWEI_OFFEN = ("reiseunterlagen.pdf", "scan-auftrag-118.pdf", "newsletter-dezember.pdf")


@pytest.fixture
async def mcp_client(aiohttp_client, aiohttp_unused_port, buha, tmp_path):
    """bauen(belege, anhaenge, konfig): Dienst mit Archiv, Index und Merkliste in einem Ordner, Claude per Bearer angemeldet (#16).
    c.frage(methode, params) schickt eine Nachricht wie die Claude-App, c.ruf(name, angaben) ruft ein Werkzeug."""
    zaehler = iter(range(100))

    async def bauen(belege=None, anhaenge=ZWEI_OFFEN, konfig=True, **umgebung):
        port = aiohttp_unused_port()
        ordner = tmp_path / f"mcp-{next(zaehler)}"
        b = Bestand(ordner, belege_standard() if belege is None else belege)
        m = Merkliste(ordner, _anhaenge(*anhaenge))  # dieselbe config.toml, dazu daten/zustand.json
        app = dienst.app_bauen(buha.einstellungen(port, **umgebung), jetzt=buha.uhr, konfig=m.konfig if konfig else None,
                               postfach=m.postfach)
        c = await aiohttp_client(app, server_kwargs={"port": port})
        c.basis, c.b, c.m, c.ordner, c.nr = f"http://127.0.0.1:{port}", b, m, ordner, 0
        c.kopf = {"Authorization": "Bearer " + (await claude_tokens(c))["access_token"]}  # wie claude.ai: ohne Origin, ohne Cookie

        async def frage(methode, params=None):
            c.nr += 1
            antwort = await c.post("/mcp", json={"jsonrpc": "2.0", "id": c.nr, "method": methode, "params": params or {}},
                                   headers=c.kopf)
            assert antwort.status == 200, await antwort.text()
            assert antwort.headers["Cache-Control"] == "no-store"
            assert antwort.headers["Content-Type"].startswith("application/json")
            daten = await antwort.json()
            assert daten["jsonrpc"] == "2.0" and daten["id"] == c.nr
            return daten

        async def ruf(name, angaben=None, fehler=False):
            ergebnis = (await frage("tools/call", {"name": name, "arguments": angaben or {}}))["result"]
            assert ergebnis["isError"] is fehler, ergebnis
            return ergebnis["content"][0]["text"]

        c.frage, c.ruf = frage, ruf
        return c
    return bauen


def _dateien(ordner):
    """Alle Dateien unter dem Ordner (Archiv, Index, zustand.json) mit ihren Bytes."""
    inhalt = {}
    for d, _, namen in os.walk(ordner):
        for n in namen:
            with open(os.path.join(d, n), "rb") as f:
                inhalt[os.path.relpath(os.path.join(d, n), ordner)] = f.read()
    return inhalt


# ---- AC-1 ------------------------------------------------------------------------------------------------------

async def test_15_ac1_initialize_protokoll_und_anweisung(mcp_client):
    c = await mcp_client()
    ergebnis = (await c.frage("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                             "clientInfo": {"name": "claude-ai", "version": "1"}}))["result"]
    assert ergebnis["protocolVersion"] == "2025-06-18"
    assert ergebnis["capabilities"]["tools"] == {}
    assert ergebnis["serverInfo"] == {"name": "buha", "title": "BuHa", "version": "1"}
    assert ergebnis["instructions"] == ANWEISUNG
    assert len(ergebnis["instructions"].encode("utf-8")) < 2048
    assert all(n in ergebnis["instructions"] for n in ("offene_anhaenge", "belege_monat", "beleg_lesen"))
    unbekannt = (await c.frage("initialize", {"protocolVersion": "1999-01-01"}))["result"]
    assert unbekannt["protocolVersion"] == "2025-11-25"
    assert (await c.frage("initialize"))["result"]["protocolVersion"] == "2025-11-25"


# ---- AC-2 ------------------------------------------------------------------------------------------------------

async def test_15_ac2_drei_werkzeuge_nur_lesen_texte_aus_dem_katalog(mcp_client):
    c = await mcp_client()
    werkzeuge = (await c.frage("tools/list"))["result"]["tools"]
    assert [w["name"] for w in werkzeuge][:3] == ["offene_anhaenge", "belege_monat", "beleg_lesen"]
    pflicht = {"offene_anhaenge": [], "belege_monat": ["monat"], "beleg_lesen": ["kennung"]}
    for w, intern in zip(werkzeuge[:3], ("offen", "monat", "lesen")):
        assert w["name"] == K[f"konnektor.werkzeug.{intern}.name"]
        assert w["title"] == K[f"konnektor.werkzeug.{intern}.titel"]
        assert w["description"] == K[f"konnektor.werkzeug.{intern}.text"]
        schema = w["inputSchema"]
        assert schema["type"] == "object" and schema["additionalProperties"] is False
        assert schema["required"] == pflicht[w["name"]] and list(schema["properties"]) == pflicht[w["name"]]
        for angabe, form in schema["properties"].items():
            assert form["type"] == "string" and form["description"] == K["konnektor.angabe." + angabe]
        assert w["annotations"] == {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True,
                                    "openWorldHint": False}
    assert werkzeuge[2]["inputSchema"]["properties"]["kennung"]["minLength"] == 6


# ---- AC-3 ------------------------------------------------------------------------------------------------------

async def test_15_ac3_offene_anhaenge_neueste_zuerst_ohne_weggelassene(mcp_client):
    c = await mcp_client()
    text = await c.ruf("offene_anhaenge")
    assert text == "\n".join([
        "2 offene Anhänge",
        "• 18.12.2026 · Beispiel Werkstatt GmbH · „Ihr Auftrag 2026-118“ · scan-auftrag-118.pdf · "
        f"Grund: Scan ohne lesbaren Text · Kennung {c.m.sha('scan-auftrag-118.pdf')[:12]}",
        "• 15.12.2026 · Beispiel Bahn · „Ihre Reiseunterlagen“ · reiseunterlagen.pdf · "
        f"Grund: Fahrschein ohne Kaufbeleg · Kennung {c.m.sha('reiseunterlagen.pdf')[:12]}"])
    assert "newsletter" not in text and "m-" not in text and "@" not in text  # keine Mail-Kennung, keine Adresse


async def test_15_ac3_ein_und_kein_offener_anhang(mcp_client):
    c = await mcp_client(anhaenge=("reiseunterlagen.pdf", "newsletter-dezember.pdf"))
    assert (await c.ruf("offene_anhaenge")).split("\n")[0] == "1 offener Anhang"
    c = await mcp_client(anhaenge=("newsletter-dezember.pdf",))
    assert await c.ruf("offene_anhaenge") == "Keine offenen Anhänge. Im Moment wartet nichts auf eine Entscheidung."


# ---- AC-4 ------------------------------------------------------------------------------------------------------

async def test_15_ac4_belege_eines_monats_neueste_zuerst(mcp_client):
    c = await mcp_client()
    sha = {n: b["sha256"][:12] for n, b in c.b.belege.items()}
    assert await c.ruf("belege_monat", {"monat": "2026-12"}) == "\n".join([
        "Dezember 2026: 2 Belege",
        "• 10.12. · Beispiel Mobilfunk AG · „Ihre Rechnung Dezember 2026“ · mobilfunk-dezember.pdf · E-Rechnung (PDF) · "
        f"Kennung {sha['mobilfunk-dezember.pdf']}",
        "• 02.12. · Beispiel Hosting GmbH · „Rechnung R-4711 · Server-Hosting“ · hosting-dezember.pdf · PDF · "
        f"Kennung {sha['hosting-dezember.pdf']}"])
    # ohne Eingangszeit zählt die Archivierung; ohne Betreff entfällt der Teil, statt Absender der Dateiname
    assert await c.ruf("belege_monat", {"monat": "2026-11"}) == "\n".join([
        "November 2026: 1 Beleg",
        f"• 28.11. · quittung-baumarkt.jpg · quittung-baumarkt.jpg · Bild · Kennung {sha['quittung-baumarkt.jpg']}"])


async def test_15_ac4_leerer_monat_nennt_die_anderen_und_leeres_archiv(mcp_client):
    c = await mcp_client()
    assert await c.ruf("belege_monat", {"monat": "2026-10"}) == (
        "Im Oktober 2026 gibt es keine Belege.\nBelege gibt es in: Dezember 2026 (2), November 2026 (1).")
    c = await mcp_client(belege=[])
    assert await c.ruf("belege_monat", {"monat": "2026-12"}) == (
        "Im Dezember 2026 gibt es keine Belege.\nDas Archiv ist noch leer.")


async def test_15_ac4_hoechstens_die_12_neuesten_monate(mcp_client):
    c = await mcp_client(belege=[])
    for monat in range(1, 14):  # 2025-01 … 2026-01
        jahr, m = 2025 + (monat - 1) // 12, (monat - 1) % 12 + 1
        zeit = f"{jahr}-{m:02d}-15T10:00:00+00:00"
        manifest.anhaengen(c.m.konfig.index_pfad, manifest.Eintrag(
            sha256=f"{monat:02d}" + "a" * 62, groesse=10, mime="application/pdf", format="pdf", dateiname="x.pdf",
            quelle="datei", quell_id=None, empfangen_am=None, aufgenommen_am=zeit))
    text = await c.ruf("belege_monat", {"monat": "2026-12"})
    assert text.endswith("Januar 2026 (1), Dezember 2025 (1), November 2025 (1), Oktober 2025 (1), September 2025 (1), "
                         "August 2025 (1), Juli 2025 (1), Juni 2025 (1), Mai 2025 (1), April 2025 (1), März 2025 (1), "
                         "Februar 2025 (1).") and "Januar 2025" not in text


# ---- AC-5 ------------------------------------------------------------------------------------------------------

def _kb(b):
    return math.ceil(len(b["daten"]) / 1024)


async def test_15_ac5_beleg_lesen_mit_allen_angaben(mcp_client):
    c = await mcp_client()
    b = c.b.belege["hosting-dezember.pdf"]
    for kennung in (b["sha256"][:6], b["sha256"][:6].upper(), b["sha256"]):
        assert await c.ruf("beleg_lesen", {"kennung": kennung}) == "\n".join([
            "Beispiel Hosting GmbH",
            "Betreff: Rechnung R-4711 · Server-Hosting",
            "Eingegangen: 02.12.2026, 09:41 Uhr",
            "Archiviert: 02.12.2026, 10:02 Uhr",
            "Quelle: Gmail",
            "Von: Beispiel Hosting GmbH <rechnung@hosting.beispiel>",
            f"Datei: hosting-dezember.pdf · {_kb(b)} KB",
            "Art: PDF",
            f"Kennung: {b['sha256']}",
            f"Original: {c.basis}/api/belege/{b['sha256']}/datei (öffnet nach Anmeldung in BuHa)"])


async def test_15_ac5_ordner_beleg_ohne_von_und_betreff_und_zugferd_mit_profil(mcp_client):
    c = await mcp_client()
    b = c.b.belege["quittung-baumarkt.jpg"]
    text = await c.ruf("beleg_lesen", {"kennung": b["sha256"][:8]})
    assert text == "\n".join([
        "quittung-baumarkt.jpg", "Eingegangen: –", "Archiviert: 28.11.2026, 16:20 Uhr", "Quelle: Ordner",
        f"Datei: quittung-baumarkt.jpg · {_kb(b)} KB", "Art: Bild", f"Kennung: {b['sha256']}",
        f"Original: {c.basis}/api/belege/{b['sha256']}/datei (öffnet nach Anmeldung in BuHa)"])
    assert "geaendert_am" not in text and "beispiel-" not in text and str(c.ordner) not in text
    z = c.b.belege["mobilfunk-dezember.pdf"]
    assert "Art: E-Rechnung (PDF) (erfunden)" in (await c.ruf("beleg_lesen", {"kennung": z["sha256"][:6]})).split("\n")


async def test_15_ac5_groesse_ab_1024_kb_in_mb(mcp_client):
    c = await mcp_client(belege=[])
    manifest.anhaengen(c.m.konfig.index_pfad, manifest.Eintrag(
        sha256="c" * 64, groesse=1_258_291, mime="application/pdf", format="pdf", dateiname="gross.pdf", quelle="datei",
        quell_id=None, empfangen_am=None, aufgenommen_am="2026-12-01T10:00:00+00:00"))
    assert "Datei: gross.pdf · 1,2 MB" in (await c.ruf("beleg_lesen", {"kennung": "cccccc"})).split("\n")


# ---- AC-6 ------------------------------------------------------------------------------------------------------

async def test_15_ac6_falsche_angaben_als_text_und_nichts_geaendert(mcp_client):
    c = await mcp_client()
    for sha in ("abcdef" + "1" * 58, "abcdef" + "2" * 58):  # zwei erfundene Einträge mit demselben Anfang
        manifest.anhaengen(c.m.konfig.index_pfad, manifest.Eintrag(
            sha256=sha, groesse=10, mime="application/pdf", format="pdf", dateiname="x.pdf", quelle="datei",
            quell_id=None, empfangen_am=None, aufgenommen_am="2026-12-01T10:00:00+00:00"))
    vorher = _dateien(c.ordner)
    eingabe = "Die Angaben passen nicht zum Werkzeug."
    faelle = [
        ("belege_monat", {"monat": "Dezember"}, "Bitte den Monat als JJJJ-MM angeben, zum Beispiel 2026-12."),
        ("belege_monat", {"monat": "2026-13"}, "Bitte den Monat als JJJJ-MM angeben, zum Beispiel 2026-12."),
        ("belege_monat", {"monat": "2026-00"}, "Bitte den Monat als JJJJ-MM angeben, zum Beispiel 2026-12."),
        ("beleg_lesen", {"kennung": "ab"}, "Bitte mindestens 6 Zeichen der Kennung angeben."),
        ("beleg_lesen", {"kennung": "xyzxyzxyz"}, "Bitte mindestens 6 Zeichen der Kennung angeben."),
        ("beleg_lesen", {"kennung": "0000000"}, "Keinen Beleg mit der Kennung 0000000 gefunden."),
        ("beleg_lesen", {"kennung": "abcdef"}, "Die Kennung abcdef passt zu mehreren Belegen. Bitte mehr Zeichen angeben."),
        ("beleg_lesen", {}, eingabe),
        ("belege_monat", {"monat": 202612}, eingabe),
        ("belege_monat", {"monat": "2026-12", "jahr": "2026"}, eingabe),
        ("offene_anhaenge", {"alle": "ja"}, eingabe),
    ]
    for name, angaben, satz in faelle:
        assert await c.ruf(name, angaben, fehler=True) == satz, (name, angaben)
    ergebnis = (await c.frage("tools/call", {"name": "offene_anhaenge", "arguments": ["kein", "objekt"]}))["result"]
    assert ergebnis == {"content": [{"type": "text", "text": eingabe}], "isError": True}
    for name in ("offene_anhaenge", "belege_monat", "beleg_lesen"):
        await c.ruf(name, {"monat": "2026-12"} if name == "belege_monat" else
                    {"kennung": c.b.belege["hosting-dezember.pdf"]["sha256"][:6]} if name == "beleg_lesen" else {})
    assert _dateien(c.ordner) == vorher  # Archiv, Index und zustand.json byte-gleich, nichts dazu


# ---- AC-7 ------------------------------------------------------------------------------------------------------

async def test_15_ac7_ohne_konfiguration(mcp_client):
    c = await mcp_client(konfig=False)
    archiv = "Das Archiv ist gerade nicht erreichbar."
    assert await c.ruf("offene_anhaenge", fehler=True) == archiv
    assert await c.ruf("belege_monat", {"monat": "2026-12"}, fehler=True) == archiv
    assert await c.ruf("beleg_lesen", {"kennung": "abcdef"}, fehler=True) == archiv
    assert (await c.frage("initialize", {"protocolVersion": "2025-06-18"}))["result"]["instructions"] == ANWEISUNG
    assert len((await c.frage("tools/list"))["result"]["tools"]) == 13  # #97: drei Werkzeuge für Buchungen dazu, #378: zwei für „Stimmt nicht“, #511: Kontobewegungen


# ---- AC-8 ------------------------------------------------------------------------------------------------------

async def test_15_ac8_protokollfaelle(mcp_client):
    c = await mcp_client()
    antwort = await c.post("/mcp", json={"jsonrpc": "2.0", "method": "notifications/initialized"}, headers=c.kopf)
    assert antwort.status == 202 and await antwort.read() == b""
    assert (await c.frage("ping"))["result"] == {}
    assert (await c.frage("resources/list"))["error"]["code"] == -32601
    unbekannt = await c.frage("tools/call", {"name": "beleg_loeschen", "arguments": {}})
    assert unbekannt["error"]["code"] == -32602 and "result" not in unbekannt
    for koerper in ([{"jsonrpc": "2.0", "id": 1, "method": "ping"}], {"jsonrpc": "2.0", "id": 1, "method": 5}, "ping"):
        antwort = await c.post("/mcp", json=koerper, headers=c.kopf)
        assert antwort.status == 200
        daten = await antwort.json()
        assert daten["id"] is None and daten["error"]["code"] == -32600, koerper
    antwort = await c.post("/mcp", data=b"{kein json", headers={**c.kopf, "Content-Type": "application/json"})
    assert antwort.status == 400 and antwort.headers["Cache-Control"] == "no-store"
    daten = await antwort.json()
    assert daten["jsonrpc"] == "2.0" and daten["id"] is None and daten["error"]["code"] == -32700
    assert daten["error"]["message"] == K["konnektor.fehler.protokoll"]


# ---- AC-9 ------------------------------------------------------------------------------------------------------

async def test_15_ac9_sperre_401_403_405(mcp_client):
    c = await mcp_client()
    aufruf = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "belege_monat", "arguments": {"monat": "2026-12"}}}
    fremd = await c.post("/mcp", json=aufruf, headers={**c.kopf, "Origin": "https://boese.example"})
    assert fremd.status == 403 and "Beispiel" not in await fremd.text()
    assert (await c.get("/mcp", headers=c.kopf)).status == 405
    ohne = await c.post("/mcp", json=aufruf)
    assert ohne.status == 401 and await ohne.json() == {"fehler": "anmeldung"}
    assert ohne.headers["WWW-Authenticate"] == (
        f'Bearer resource_metadata="{c.basis}/.well-known/oauth-protected-resource/mcp"')
    assert ohne.headers["Cache-Control"] == "no-store"


# ==== #17: Schreibwerkzeuge für offene Anhänge (archivieren, weglassen; kein Löschen) ===============================

ANHANG_BAHN = "15.12.2026 · Beispiel Bahn · „Ihre Reiseunterlagen“ · reiseunterlagen.pdf"


async def test_17_ac1_zwei_schreibwerkzeuge_ohne_loeschen(mcp_client):
    c = await mcp_client()
    werkzeuge = (await c.frage("tools/list"))["result"]["tools"]
    assert [w["name"] for w in werkzeuge][:7] == ["offene_anhaenge", "belege_monat", "beleg_lesen", "weggelassene_anhaenge",
                                              "anhang_archivieren", "anhang_weglassen", "anhang_zurueckholen"]
    for w in werkzeuge[:4]:
        assert w["annotations"]["readOnlyHint"] is True
    w = werkzeuge[3]
    assert (w["title"], w["description"]) == (K["konnektor.werkzeug.weggelassen.titel"], K["konnektor.werkzeug.weggelassen.text"])
    assert w["inputSchema"]["required"] == [] and w["inputSchema"]["properties"] == {}
    for w, intern in zip(werkzeuge[4:], ("archivieren", "weglassen", "zurueckholen")):
        assert w["name"] == K[f"konnektor.werkzeug.{intern}.name"]
        assert w["title"] == K[f"konnektor.werkzeug.{intern}.titel"]
        assert w["description"] == K[f"konnektor.werkzeug.{intern}.text"]
        schema = w["inputSchema"]
        assert schema["type"] == "object" and schema["additionalProperties"] is False
        assert schema["required"] == ["kennung"] and list(schema["properties"]) == ["kennung"]
        kennung = schema["properties"]["kennung"]
        assert kennung["type"] == "string" and kennung["minLength"] == 6
        assert kennung["description"] == K["konnektor.angabe.kennung." + ("weggelassen" if intern == "zurueckholen" else "anhang")]
        assert w["annotations"] == {"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False,
                                    "openWorldHint": False}
    for w in werkzeuge:
        text = (w["name"] + w["title"] + w["description"]).lower()
        assert not any(wort in text for wort in ("lösch", "loesch", "delete", "remove", "entfern")), w["name"]


@pytest.mark.parametrize("laenge", [6, 12, 64])
async def test_17_ac2_weglassen_wie_der_knopf_der_web_app(mcp_client, laenge):
    from datetime import datetime

    c = await mcp_client()
    sha = c.m.sha("reiseunterlagen.pdf")
    vorher, archiv_vorher = c.m.zustand()["anhaenge"][sha], c.m.archiv_dateien()
    text = await c.ruf("anhang_weglassen", {"kennung": sha[:laenge].upper() if laenge == 12 else sha[:laenge]})
    assert text == ("Weggelassen: " + ANHANG_BAHN + "\nDer Anhang kommt nicht ins Archiv und erscheint nicht wieder. "
                    "Auf Ja des Nutzers holst du ihn mit anhang_zurueckholen zurück.")
    nachher = c.m.zustand()["anhaenge"][sha]
    assert nachher.pop("stand") == "weglassen" and datetime.fromisoformat(nachher.pop("entschieden_am")).tzinfo
    assert nachher == {k: v for k, v in vorher.items() if k != "stand"}
    assert c.m.archiv_dateien() == archiv_vorher and c.m.verbindungen == 0
    assert "reiseunterlagen.pdf" not in await c.ruf("offene_anhaenge")


async def test_17_ac4_unpassende_kennung_aendert_nichts(mcp_client):
    import json

    c = await mcp_client()
    zustand = c.m.zustand()
    vorlage_eintrag = zustand["anhaenge"][c.m.sha("reiseunterlagen.pdf")]
    for sha in ("abcdef" + "1" * 58, "abcdef" + "2" * 58):  # zwei erfundene offene Anhänge mit demselben Anfang
        zustand["anhaenge"][sha] = dict(vorlage_eintrag, dateiname="x.pdf")
    c.m.konfig.zustand_pfad.write_text(json.dumps(zustand), encoding="utf-8")
    vorher = _dateien(c.ordner)
    keiner = next(p for p in ("000000", "111111", "222222") if not any(h.startswith(p) for h in zustand["anhaenge"]))
    weggelassen = c.m.sha("newsletter-dezember.pdf")
    beleg = c.b.belege["hosting-dezember.pdf"]["sha256"]  # archivierter Beleg, kein offener Anhang
    faelle = [
        ({"kennung": "ab12"}, "Bitte mindestens 6 Zeichen der Kennung angeben."),
        ({"kennung": "xyzxyzxyz"}, "Bitte mindestens 6 Zeichen der Kennung angeben."),
        ({"kennung": keiner}, f"Keinen offenen Anhang mit der Kennung {keiner} gefunden."),
        ({"kennung": weggelassen}, f"Keinen offenen Anhang mit der Kennung {weggelassen} gefunden."),
        ({"kennung": beleg[:8]}, f"Keinen offenen Anhang mit der Kennung {beleg[:8]} gefunden."),
        ({"kennung": "abcdef"}, "Die Kennung abcdef passt zu mehreren offenen Anhängen. Bitte mehr Zeichen angeben."),
        ({}, "Die Angaben passen nicht zum Werkzeug."),
        ({"kennung": "abcdef1", "grund": "x"}, "Die Angaben passen nicht zum Werkzeug."),
    ]
    for name in ("anhang_archivieren", "anhang_weglassen"):
        for angaben, satz in faelle:
            assert await c.ruf(name, angaben, fehler=True) == satz, (name, angaben)
    assert _dateien(c.ordner) == vorher and c.m.verbindungen == 0  # zustand.json, Archiv und Index byte-gleich


async def test_17_ac6_abnahme_instanz_schreibt_nicht(mcp_client, monkeypatch):
    from belege import archiv

    c = await mcp_client(BUHA_NUR_LESEN="1")
    vorher = _dateien(c.ordner)
    gelesen = []
    monkeypatch.setattr(konnektor.kern, "lade_zustand", lambda *a: gelesen.append(a) or {})
    monkeypatch.setattr(archiv, "oeffne", lambda *a: gelesen.append(a))
    satz = K["konnektor.fehler.nur_lesen"]
    assert "nur gelesen" in satz
    for name, datei in (("anhang_archivieren", "reiseunterlagen.pdf"), ("anhang_weglassen", "reiseunterlagen.pdf"),
                        ("anhang_zurueckholen", "newsletter-dezember.pdf")):
        assert await c.ruf(name, {"kennung": c.m.sha(datei)[:6]}, fehler=True) == satz
    assert gelesen == [] and c.m.verbindungen == 0 and not os.path.exists(c.m.sperre)
    assert _dateien(c.ordner) == vorher


async def test_17_ac7_anweisung_nur_nach_ja_kein_loeschen(mcp_client):
    c = await mcp_client()
    anweisung = (await c.frage("initialize", {"protocolVersion": "2025-06-18"}))["result"]["instructions"]
    assert anweisung == ANWEISUNG and len(anweisung.encode("utf-8")) < 2048
    assert "liest du nur" not in anweisung
    for teil in ("anhang_archivieren", "anhang_weglassen", "weggelassene_anhaenge", "anhang_zurueckholen",
                 "ausdrücklichem Ja", "Absender, Betreff und Datum", "bestätigen", "Löschen geht nicht"):
        assert teil in anweisung, teil
    assert "in BuHa zurück" not in anweisung


ANHANG_VEREIN = "20.12.2026 · Beispiel Verein · „Neues im Dezember“ · newsletter-dezember.pdf"


async def test_17_ac8_weggelassene_anhaenge_neueste_zuerst(mcp_client):
    c = await mcp_client()
    vorher = _dateien(c.ordner)
    kurz = c.m.sha("newsletter-dezember.pdf")[:12]
    assert await c.ruf("weggelassene_anhaenge") == f"1 weggelassener Anhang\n• {ANHANG_VEREIN} · Kennung {kurz}"
    assert _dateien(c.ordner) == vorher
    await c.ruf("anhang_weglassen", {"kennung": c.m.sha("reiseunterlagen.pdf")})
    bahn = c.m.sha("reiseunterlagen.pdf")[:12]
    assert await c.ruf("weggelassene_anhaenge") == "\n".join([
        "2 weggelassene Anhänge", f"• {ANHANG_VEREIN} · Kennung {kurz}", f"• {ANHANG_BAHN} · Kennung {bahn}"])
    leer = await mcp_client(anhaenge=("reiseunterlagen.pdf",))
    assert await leer.ruf("weggelassene_anhaenge") == "Keine weggelassenen Anhänge. Weggelassen ist im Moment nichts."


@pytest.mark.parametrize("laenge", [6, 64])
async def test_17_ac9_zurueckholen_wie_rueckgaengig(mcp_client, laenge, monkeypatch):
    from belege import vorlage

    c = await mcp_client()
    sha = c.m.sha("newsletter-dezember.pdf")
    erwartet = c.m.zustand()
    # Uhr festhalten (#320): `zurueck` setzt die Marke `relevanz_geprueft` auf die Sekunde. Wechselt sie zwischen der
    # Erwartung hier und dem Aufruf im Dienst, wären beide Zustände verschieden (1 von 3782 Läufen).
    monkeypatch.setattr(vorlage, "jetzt_utc", lambda: "2026-12-28T05:20:00+00:00")
    vorlage.zurueck(erwartet, sha)  # derselbe Schritt wie „Rückgängig“ in der Web-App (POST …/zurueck)
    text = await c.ruf("anhang_zurueckholen", {"kennung": sha[:laenge]})
    assert text == "Zurückgeholt: " + ANHANG_VEREIN + "\nDer Anhang ist wieder offen und wartet auf eine Entscheidung."
    assert c.m.zustand() == erwartet and erwartet["anhaenge"][sha]["stand"] == "offen"
    assert "entschieden_am" not in erwartet["anhaenge"][sha]
    assert "newsletter-dezember.pdf" in await c.ruf("offene_anhaenge")
    assert await c.ruf("weggelassene_anhaenge") == "Keine weggelassenen Anhänge. Weggelassen ist im Moment nichts."


async def test_17_ac9_zurueckholen_unpassende_kennung_aendert_nichts(mcp_client):
    import json

    c = await mcp_client()
    zustand = c.m.zustand()
    weg = zustand["anhaenge"][c.m.sha("newsletter-dezember.pdf")]
    for sha in ("abcdef" + "1" * 58, "abcdef" + "2" * 58):  # zwei erfundene weggelassene Anhänge mit demselben Anfang
        zustand["anhaenge"][sha] = dict(weg, dateiname="x.pdf")
    c.m.konfig.zustand_pfad.write_text(json.dumps(zustand), encoding="utf-8")
    vorher = _dateien(c.ordner)
    offen = c.m.sha("reiseunterlagen.pdf")
    faelle = [
        ({"kennung": "ab12"}, "Bitte mindestens 6 Zeichen der Kennung angeben."),
        ({"kennung": offen[:8]}, f"Keinen weggelassenen Anhang mit der Kennung {offen[:8]} gefunden."),
        ({"kennung": "abcdef"}, "Die Kennung abcdef passt zu mehreren weggelassenen Anhängen. Bitte mehr Zeichen angeben."),
        ({}, "Die Angaben passen nicht zum Werkzeug."),
    ]
    for angaben, satz in faelle:
        assert await c.ruf("anhang_zurueckholen", angaben, fehler=True) == satz, angaben
    assert _dateien(c.ordner) == vorher


async def test_17_ac6_abnahme_instanz_ohne_konfiguration(mcp_client):
    c = await mcp_client(konfig=False, BUHA_NUR_LESEN="1")
    for name in ("anhang_archivieren", "anhang_weglassen", "anhang_zurueckholen"):
        assert await c.ruf(name, {"kennung": "abcdef"}, fehler=True) == K["konnektor.fehler.nur_lesen"]
    assert await c.ruf("offene_anhaenge", fehler=True) == K["konnektor.fehler.archiv"]  # Lesewerkzeuge wie bisher


# ==== #97: Buchungen prüfen per Gespräch (erfundene Vorschläge in daten/buchungen.sqlite, conftest.buchung) =========

def _buchungen_97():
    """Drei erfundene unsichere Vorschläge; neueste zuerst: Mobilfunk (15.12.), Hosting (12.12.), Baumarkt (01.12.)."""
    from conftest import buchung

    return [buchung("hosting-4471.pdf", datum="2026-12-12", betrag=123456, rechnungsnummer="R-4471",
                    gruende=("Lieferant mehrdeutig", "Gegenkonto wechselt")),
            buchung("mobilfunk-12.pdf", lieferant=70102, datum="2026-12-15", betrag=3990, gruende=("Lieferant unbekannt",),
                    rechnungsnummer="M-12"),
            buchung("baumarkt.pdf", lieferant=70103, konto=4930, datum="2026-12-01", betrag=2380, rechnungsnummer="B-1")]


async def _buchungen_client(mcp_client, liste=None, entschieden=(), **umgebung):
    c = await mcp_client(anhaenge=(), **umgebung)
    if liste is not False:
        c.m.buchungen(_buchungen_97() if liste is None else liste, entschieden)
    c.sha = getattr(c.m, "buchung_sha", {})
    return c


def _db_97(c, sql):
    import sqlite3

    db = sqlite3.connect(c.m.buchungen_db)
    try:
        return db.execute(sql).fetchall()
    finally:
        db.close()


def _entscheidungen_97(c):
    return _db_97(c, "SELECT sha256, art, konto, gegenkonto, schluessel FROM entscheidung ORDER BY rowid")


def _regeln_97(c):
    return _db_97(c, "SELECT konto, gegenkonto, schluessel, sha256 FROM regel ORDER BY rowid")


NEUE_WERKZEUGE_97 = ["offene_buchungen", "buchungsauswahl", "buchung_entscheiden"]
NEUE_WERKZEUGE_378 = ["buchung_stimmt_nicht", "buchung_stimmt_nicht_zurueck"]


async def test_97_ac1_drei_neue_werkzeuge_ohne_loeschen(mcp_client):
    c = await mcp_client()
    werkzeuge = (await c.frage("tools/list"))["result"]["tools"]
    assert [w["name"] for w in werkzeuge] == ["offene_anhaenge", "belege_monat", "beleg_lesen", "weggelassene_anhaenge",
                                              "anhang_archivieren", "anhang_weglassen", "anhang_zurueckholen",
                                              *NEUE_WERKZEUGE_97, *NEUE_WERKZEUGE_378, "kontobewegungen_suchen"]
    titel = {"offene_buchungen": "Buchungen zum Prüfen", "buchungsauswahl": "Auswahl für Buchungen",
             "buchung_entscheiden": "Buchung entscheiden"}
    for w, intern in zip(werkzeuge[7:10], ("buchungen", "auswahl", "entscheiden")):
        assert w["name"] == K[f"konnektor.werkzeug.{intern}.name"]
        assert w["title"] == K[f"konnektor.werkzeug.{intern}.titel"] == titel[w["name"]]
        assert w["description"] == K[f"konnektor.werkzeug.{intern}.text"]
        assert w["inputSchema"]["type"] == "object" and w["inputSchema"]["additionalProperties"] is False
    lesen, auswahl, entscheiden = werkzeuge[7:10]
    for w in (lesen, auswahl):
        assert w["annotations"] == {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True,
                                    "openWorldHint": False}
    assert lesen["inputSchema"]["required"] == [] and lesen["inputSchema"]["properties"] == {}
    assert auswahl["inputSchema"]["required"] == [] and list(auswahl["inputSchema"]["properties"]) == ["suche"]
    assert auswahl["inputSchema"]["properties"]["suche"]["type"] == "string"
    schema = entscheiden["inputSchema"]
    assert schema["required"] == ["kennung"] and list(schema["properties"]) == ["kennung", "lieferant", "konto", "steuer"]
    assert schema["properties"]["kennung"]["type"] == "string" and schema["properties"]["kennung"]["minLength"] == 6
    assert [schema["properties"][a]["type"] for a in ("lieferant", "konto", "steuer")] == ["integer", "integer", "string"]
    assert all(form["description"] for form in schema["properties"].values())
    assert entscheiden["annotations"] == {"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False,
                                          "openWorldHint": False}
    for w in werkzeuge:
        text = (w["name"] + w["title"] + w["description"]).lower()
        assert not any(wort in text for wort in ("lösch", "loesch", "delete", "remove", "entfern")), w["name"]


async def test_97_ac2_offene_buchungen_neueste_zuerst_mit_allen_angaben(mcp_client):
    c = await _buchungen_client(mcp_client, entschieden=("baumarkt.pdf",))
    text = await c.ruf("offene_buchungen")
    zeilen = text.split("\n")
    assert len(zeilen) == 3 and zeilen[0] == "2 Buchungen zum Prüfen, neueste zuerst:"
    mobil, hosting = zeilen[1:]
    for teil in ("15.12.2026", "Beispiel Mobilfunk AG (70102)", "39,90 €", "M-12", "mobilfunk-12.pdf",
                 "Telefon und Internet (4920)", "19 % Vorsteuer", "Unsicher: Neuer Lieferant",
                 c.sha["mobilfunk-12.pdf"]):
        assert teil in mobil, teil
    for teil in ("12.12.2026", "Beispiel Hosting GmbH (70101)", "1.234,56 €", "R-4471", "hosting-4471.pdf",
                 "Unsicher: Zwei Firmennamen im Beleg", "Dieser Lieferant ging auf verschiedene Konten",
                 c.sha["hosting-4471.pdf"]):
        assert teil in hosting, teil
    assert "baumarkt" not in text and str(c.ordner) not in text


async def test_97_ac2_kein_vorschlag_und_keine_offenen(mcp_client):
    from conftest import buchung

    c = await _buchungen_client(mcp_client, liste=[buchung("ohne.pdf", lieferant=None, konto=None, schluessel=None)])
    zeile = (await c.ruf("offene_buchungen")).split("\n")[1]
    assert zeile.count("kein Vorschlag") == 3
    c = await _buchungen_client(mcp_client, entschieden=("hosting-4471.pdf", "mobilfunk-12.pdf", "baumarkt.pdf"))
    assert await c.ruf("offene_buchungen") == "Keine Buchungen zum Prüfen."


async def test_97_ac2_ohne_datenbank_keine_und_nichts_angelegt(mcp_client):
    c = await _buchungen_client(mcp_client, liste=False)
    assert await c.ruf("offene_buchungen") == "Keine Buchungen zum Prüfen."
    await c.ruf("buchungsauswahl")
    assert sorted(p.name for p in c.m.buchungen_db.parent.glob("buchungen*")) == []


async def test_97_ac3_auswahl_ganz_und_mit_suche(mcp_client):
    from belege import texte_de as td

    c = await _buchungen_client(mcp_client)
    ganz = await c.ruf("buchungsauswahl")
    for teil in ("70101 Beispiel Hosting GmbH", "70102 Beispiel Mobilfunk AG", "70103 Beispiel Baumarkt KG",
                 "70104 Beispiel Feinkost GmbH", "4920 Telefon und Internet", "4964 Software und Lizenzen",
                 "4930 Bürobedarf", "4650 Bewirtung", *td.STEUER.values(), "„401“", "„402“", "„511“", "„“"):
        assert teil in ganz, teil
    mobil = await c.ruf("buchungsauswahl", {"suche": "MOBIL"})
    assert "70102 Beispiel Mobilfunk AG" in mobil and "Hosting" not in mobil and "4920" not in mobil
    assert all(s in mobil for s in td.STEUER.values())
    konten = await c.ruf("buchungsauswahl", {"suche": "49"})
    assert all(k in konten for k in ("4920", "4964", "4930")) and "4650" not in konten and "70101" not in konten
    assert all(s in konten for s in td.STEUER.values())



async def test_372_auswahl_lieferanten_alphabetisch(mcp_client):
    """#372: buchungsauswahl nennt die Lieferanten in derselben alphabetischen Reihenfolge wie BuHa, Konten nach Nummer."""
    c = await _buchungen_client(mcp_client)
    ganz = await c.ruf("buchungsauswahl")
    zeilen = [z for z in ganz.splitlines() if z.startswith("• 70") or z.startswith("• 4")]
    assert zeilen == ["• 70103 Beispiel Baumarkt KG", "• 70104 Beispiel Feinkost GmbH", "• 70101 Beispiel Hosting GmbH",
                      "• 70102 Beispiel Mobilfunk AG", "• 4650 Bewirtung", "• 4920 Telefon und Internet",
                      "• 4930 Bürobedarf", "• 4964 Software und Lizenzen"]

async def test_97_ac3_ohne_datenbank_alle_steuer_moeglichkeiten(mcp_client):
    from belege import texte_de as td

    c = await _buchungen_client(mcp_client, liste=False)
    for angaben in ({}, {"suche": "beispiel"}):
        text = await c.ruf("buchungsauswahl", angaben)
        for schluessel, wort in td.STEUER.items():
            assert f"„{schluessel}“: {wort}" in text, schluessel
        assert text.count(K["konnektor.aus.auswahl.keine"]) == 2  # Lieferanten und Konten leer
    assert sorted(p.name for p in c.m.buchungen_db.parent.glob("buchungen*")) == []


async def test_97_ac4_bestaetigen_mit_6_zeichen(mcp_client):
    c = await _buchungen_client(mcp_client)
    sha = c.sha["hosting-4471.pdf"]
    text = await c.ruf("buchung_entscheiden", {"kennung": sha[:6]})
    assert text.startswith("Bestätigt:") and "Gemerkt" not in text
    assert all(teil in text for teil in ("Beispiel Hosting GmbH", "12.12.2026", "1.234,56 €"))
    assert _entscheidungen_97(c) == [(sha, "bestaetigt", 70101, 4920, "401")] and _regeln_97(c) == []
    assert sha not in await c.ruf("offene_buchungen")


async def test_97_ac5_geaendert_mit_regel(mcp_client):
    c = await _buchungen_client(mcp_client)
    sha = c.sha["hosting-4471.pdf"]
    text = await c.ruf("buchung_entscheiden", {"kennung": sha[:8].upper(), "konto": 4964})
    assert text.startswith("Geändert:")
    assert "Gemerkt: gilt ab jetzt für alle Belege von Beispiel Hosting GmbH." in text
    assert _entscheidungen_97(c) == [(sha, "geaendert", 70101, 4964, "401")]
    assert _regeln_97(c) == [(70101, 4964, "401", sha)]


@pytest.mark.parametrize("angaben", [{}, {"steuer": "402"}])
async def test_97_ac6_mehrere_steuersaetze_nur_lieferant_und_konto(mcp_client, angaben):
    from conftest import buchung

    c = await _buchungen_client(mcp_client, liste=[buchung("feinkost.pdf", lieferant=70104, konto=4650,
                                                           schluessel="mehrere", saetze=("19", "7"))])
    sha = c.sha["feinkost.pdf"]
    assert "19 % und 7 % Vorsteuer" in await c.ruf("offene_buchungen")
    text = await c.ruf("buchung_entscheiden", {"kennung": sha, **angaben})
    assert K["konnektor.aus.buchung.mehrere"] in text and text.startswith("Bestätigt:")
    assert _entscheidungen_97(c) == [(sha, "bestaetigt", 70104, 4650, None)] and _regeln_97(c) == []


async def test_97_ac7_fehler_aendern_nichts(mcp_client):
    from conftest import buchung

    c = await _buchungen_client(mcp_client, entschieden=("baumarkt.pdf",))
    hosting, baumarkt = c.sha["hosting-4471.pdf"], c.sha["baumarkt.pdf"]
    fremd = next(p for p in ("000000", "111111", "222222") if not any(s.startswith(p) for s in c.sha.values()))
    vorher = (_entscheidungen_97(c), _regeln_97(c))
    faelle = [
        ({"kennung": fremd}, f"Keine offene Buchung mit der Kennung {fremd} gefunden."),
        ({"kennung": baumarkt[:6]}, f"Keine offene Buchung mit der Kennung {baumarkt[:6]} gefunden."),
        ({"kennung": "abc"}, K["konnektor.fehler.kennung.kurz"]),
        ({"kennung": "xyzxyzxyz"}, K["konnektor.fehler.kennung.kurz"]),
        ({"kennung": hosting, "konto": 1234}, "Lieferant, Konto oder Steuer passt nicht zur Auswahl. Die Auswahl zeigt "
                                              "buchungsauswahl."),
        ({"kennung": hosting, "lieferant": 79999}, "Lieferant, Konto oder Steuer passt nicht zur Auswahl. Die Auswahl "
                                                   "zeigt buchungsauswahl."),
        ({"kennung": hosting, "steuer": "999"}, "Lieferant, Konto oder Steuer passt nicht zur Auswahl. Die Auswahl zeigt "
                                                "buchungsauswahl."),
        ({"kennung": hosting, "konto": "4964"}, K["konnektor.fehler.eingabe"]),
        ({"kennung": hosting, "konto": True}, K["konnektor.fehler.eingabe"]),
        ({"lieferant": 70101}, K["konnektor.fehler.eingabe"]),
    ]
    for angaben, satz in faelle:
        assert await c.ruf("buchung_entscheiden", angaben, fehler=True) == satz, angaben
    assert (_entscheidungen_97(c), _regeln_97(c)) == vorher
    c = await _buchungen_client(mcp_client, liste=[buchung("ohne.pdf", lieferant=None, konto=None, schluessel=None)])
    sha = c.sha["ohne.pdf"]
    for angaben, was in (({}, None), ({"lieferant": 70101}, "das Konto"),
                         ({"lieferant": 70101, "konto": 4920}, "die Steuer")):
        satz = f"Zu dieser Buchung fehlt ein Vorschlag für {was}. Bitte angeben." if angaben else \
            K["konnektor.fehler.buchung.lieferant"]  # #374: nennt auch den Weg zu einem neuen Lieferanten
        assert await c.ruf("buchung_entscheiden", {"kennung": sha, **angaben}, fehler=True) == satz
    assert _entscheidungen_97(c) == [] and _regeln_97(c) == []
    assert (await c.ruf("buchung_entscheiden", {"kennung": sha, "lieferant": 70101, "konto": 4920, "steuer": ""})
            ).startswith("Geändert:")


async def test_97_ac7_kennung_passt_zu_mehreren(mcp_client):
    from conftest import NAMEN_22, buchungsdaten

    c = await _buchungen_client(mcp_client, liste=False)
    shas = ["abcdef0" + "1" * 57, "abcdef0" + "2" * 57]
    buchungsdaten(c.m.buchungen_db, [{"sha256": s, "konto": 70101, "gegenkonto": 4920, "schluessel": "401",
                                      "stufe": "unsicher", "datum": "2026-12-10", "betrag": 100} for s in shas],
                  namen=NAMEN_22)
    satz = "Die Kennung abcdef passt zu mehreren offenen Buchungen. Bitte mehr Zeichen angeben."
    assert await c.ruf("buchung_entscheiden", {"kennung": "abcdef"}, fehler=True) == satz
    assert _entscheidungen_97(c) == []
    assert (await c.ruf("buchung_entscheiden", {"kennung": "abcdef01"})).startswith("Bestätigt:")


async def test_97_ac7_gerade_anderswo_entschieden(mcp_client, monkeypatch):
    from belege import buchungen

    c = await _buchungen_client(mcp_client)
    sha = c.sha["hosting-4471.pdf"]
    offene = buchungen.Speicher.offene

    def offene_dann_anderswo(self, *a):
        erg = offene(self, *a)
        if not _entscheidungen_97(c):
            buchungen.Speicher(self.pfad).entscheide(sha, 70101, 4964, "401", "2026-12-21T08:00:00+00:00")
        return erg
    monkeypatch.setattr(buchungen.Speicher, "offene", offene_dann_anderswo)
    satz = "Über diese Buchung wurde gerade anderswo entschieden. Bitte die Liste neu abrufen."
    assert await c.ruf("buchung_entscheiden", {"kennung": sha[:6]}, fehler=True) == satz
    assert _entscheidungen_97(c) == [(sha, "geaendert", 70101, 4964, "401")]


async def test_97_ac8_lauf_belegt_und_unlesbar(mcp_client, monkeypatch):
    import sqlite3

    from belege import buchungen, zuordnung

    c = await _buchungen_client(mcp_client)
    sha = c.sha["hosting-4471.pdf"]
    monkeypatch.setattr(zuordnung, "WARTEN", 0.2)
    monkeypatch.setattr(buchungen, "WARTEN", 0.2)
    lauf = K["konnektor.fehler.lauf"]
    assert lauf == texte_de.TEXTE["anhang.fehler.lauf"]
    sperre = sqlite3.connect(c.m.buchungen_db, isolation_level=None)
    sperre.execute("BEGIN IMMEDIATE")
    try:
        assert await c.ruf("buchung_entscheiden", {"kennung": sha[:6]}, fehler=True) == lauf
    finally:
        sperre.execute("ROLLBACK")
        sperre.close()
    assert _entscheidungen_97(c) == []

    def belegt(*a):
        raise sqlite3.OperationalError("database is locked")
    monkeypatch.setattr(buchungen.Speicher, "offene", belegt)
    assert await c.ruf("offene_buchungen", fehler=True) == lauf
    assert await c.ruf("buchung_entscheiden", {"kennung": sha[:6]}, fehler=True) == lauf
    monkeypatch.undo()

    unlesbar = "Die Buchungen lassen sich gerade nicht lesen. Bitte später noch einmal versuchen."
    c = await _buchungen_client(mcp_client, liste=False)
    c.m.buchungen_db.write_bytes(b"das ist keine Datenbank" * 50)
    vorher = c.m.buchungen_db.read_bytes()
    for name, angaben in (("offene_buchungen", {}), ("buchungsauswahl", {}), ("buchung_entscheiden", {"kennung": "abcdef"})):
        assert await c.ruf(name, angaben, fehler=True) == unlesbar, name
    assert c.m.buchungen_db.read_bytes() == vorher


async def test_97_ac9_abnahme_instanz_entscheidet_nicht(mcp_client, monkeypatch):
    from belege import buchungen

    c = await _buchungen_client(mcp_client, BUHA_NUR_LESEN="1")
    sha = c.sha["hosting-4471.pdf"]
    satz = "Diese BuHa ist die Abnahme-Instanz: Hier wird nur gelesen, Buchungen entscheiden geht hier nicht."
    geoeffnet = []
    verbinde = buchungen.Speicher._verbinde
    monkeypatch.setattr(buchungen.Speicher, "_verbinde", lambda self: geoeffnet.append(1) or verbinde(self))
    vorher = _dateien(c.ordner)
    assert await c.ruf("buchung_entscheiden", {"kennung": sha[:6], "konto": 4964}, fehler=True) == satz
    assert geoeffnet == [] and _dateien(c.ordner) == vorher
    assert sha in await c.ruf("offene_buchungen")
    assert "4964 Software und Lizenzen" in await c.ruf("buchungsauswahl")
    assert _entscheidungen_97(c) == []


async def test_97_ac10_anweisung_nennt_neue_werkzeuge(mcp_client):
    c = await mcp_client()
    anweisung = (await c.frage("initialize", {"protocolVersion": "2025-06-18"}))["result"]["instructions"]
    assert anweisung == ANWEISUNG and len(anweisung.encode("utf-8")) < 2048
    for teil in (*NEUE_WERKZEUGE_97, "nur nach ausdrücklichem Ja",
                 "Lieferant, Datum, Betrag, Vorschlag und die geplante Entscheidung",
                 "gilt ab jetzt für alle Belege dieses Lieferanten", "nicht zurücknehmen", "gelöscht wird nichts"):
        assert teil in anweisung, teil



# ==== #163: automatisch weggelassene Anhänge (docs/specs/eingang/unklare-anhaenge-relevanz.md), AC-11 ==============

REISE_BEGRUENDUNG = "Private Reiseunterlagen ohne Bezug zur Buchhaltung."


async def test_relevanz_ac11_weggelassene_anhaenge_mit_begruendung_und_zurueckholen(mcp_client):
    from conftest import automatisch_weggelassen

    c = await mcp_client()
    automatisch_weggelassen(c.m, "reiseunterlagen.pdf", REISE_BEGRUENDUNG)
    bahn, verein = c.m.sha("reiseunterlagen.pdf"), c.m.sha("newsletter-dezember.pdf")
    zeilen = (await c.ruf("weggelassene_anhaenge")).split("\n")
    assert zeilen[0] == "2 weggelassene Anhänge"
    (automatisch,) = [z for z in zeilen if ANHANG_BAHN in z]
    assert "Automatisch weggelassen: " + REISE_BEGRUENDUNG in automatisch and automatisch.endswith(f"Kennung {bahn[:12]}")
    assert f"• {ANHANG_VEREIN} · Kennung {verein[:12]}" in zeilen  # vom Menschen weggelassen: wie bisher
    text = await c.ruf("anhang_zurueckholen", {"kennung": bahn[:12]})
    assert text.startswith("Zurückgeholt: ")
    e = c.m.zustand()["anhaenge"][bahn]
    assert e["stand"] == "offen" and e["relevanz_geprueft"] and "entschieden_am" not in e  # die Marke bleibt
    assert "reiseunterlagen.pdf" in await c.ruf("offene_anhaenge")


# ==== #249: Link-Fall nur mit der Rechnung aus dem Link (docs/specs/fast/link-fall-zuordnen.md) =====================

async def test_249_ac5_archivieren_nicht_ladbarer_link_meldet_den_grund_nichts_archiviert(mcp_client, monkeypatch):
    from conftest import abruf_249, link_fall

    from belege.eingang import linkabruf

    monkeypatch.setattr(linkabruf, "lade", abruf_249(grund="Rechnung per Link nicht erreichbar"))
    c = await mcp_client(anhaenge=())
    h = link_fall(c.m)
    vorher, zustand = c.m.archiv_dateien(), c.m.zustand_roh()
    text = await c.ruf("anhang_archivieren", {"kennung": h[:12]}, fehler=True)
    assert text == ("Die Rechnung hinter dem Link ließ sich nicht laden: Rechnung per Link nicht erreichbar. Die Mail "
                    "bleibt offen. Lade die Rechnung selbst herunter und reiche sie an der Zahlung nach.")
    assert c.m.archiv_dateien() == vorher and c.m.zustand_roh() == zustand


# ---- #378: „Stimmt nicht“ per Gespräch (ADR-0041), derselbe Weg wie die Prüfansicht (#377) ---------------------------

async def _mit_zahlung_378(mcp_client, liste=None, **umgebung):
    """Hosting-Beleg (erfunden) an einer erfundenen Zahlung; gibt (Client, sha) zurück."""
    from belege import zuordnung
    from conftest import zahlung

    c = await _buchungen_client(mcp_client, liste, **umgebung)
    c.m.zahlungen([zahlung("Z-378", "2026-12-12", -11900, "Beispiel Hosting GmbH")])
    sha = c.sha["hosting-4471.pdf"]
    zuordnung.Speicher(c.m.bewegungen).speichere({}, [("Z-378", sha, 11900, "name")], "2026-12-13T05:17:00+00:00")
    return c, sha


def _offene_zahlungen_378(c):
    from belege import zuordnung

    return [z["finom_id"] for z in zuordnung.lies_offene_zahlungen(c.m.bewegungen, "2026-01-01", "2026-12-31")]


async def test_378_werkzeuge_schema_und_hinweise(mcp_client):
    c = await mcp_client()
    nicht, zurueck = (await c.frage("tools/list"))["result"]["tools"][10:12]
    assert (nicht["name"], zurueck["name"]) == tuple(NEUE_WERKZEUGE_378)
    assert nicht["inputSchema"]["required"] == ["kennung", "grund"]
    assert nicht["inputSchema"]["properties"]["grund"]["enum"] == ["kein-beleg", "falsche-zahlung"]
    assert nicht["inputSchema"]["properties"]["kennung"]["minLength"] == 6
    assert zurueck["inputSchema"]["required"] == ["kennung"] and list(zurueck["inputSchema"]["properties"]) == ["kennung"]
    for w in (nicht, zurueck):
        assert w["annotations"] == {"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False,
                                    "openWorldHint": False}
        assert "ausdrücklichem Ja" in w["description"]


async def test_378_kein_beleg_markiert_loest_die_zahlung_und_verschwindet_aus_der_liste(mcp_client):
    from belege import zuordnung

    c, sha = await _mit_zahlung_378(mcp_client)
    text = await c.ruf("buchung_stimmt_nicht", {"kennung": sha[:6], "grund": "kein-beleg"})
    assert text.startswith("Als kein Beleg markiert:") and "hosting-4471.pdf" in text and "Die Zahlung ist wieder offen." in text
    assert list(zuordnung.lies_kein_beleg(c.m.bewegungen)) == [sha] and _offene_zahlungen_378(c) == ["Z-378"]
    assert sha not in await c.ruf("offene_buchungen")


async def test_378_falsche_zahlung_loest_nur_die_zuordnung_der_beleg_bleibt_in_der_liste(mcp_client):
    from belege import zuordnung

    c, sha = await _mit_zahlung_378(mcp_client)
    text = await c.ruf("buchung_stimmt_nicht", {"kennung": sha[:8].upper(), "grund": "falsche-zahlung"})
    assert text.startswith("Zuordnung gelöst:") and "Die Zahlung ist wieder offen." in text
    assert zuordnung.lies_kein_beleg(c.m.bewegungen) == {} and _offene_zahlungen_378(c) == ["Z-378"]
    assert sha in await c.ruf("offene_buchungen")


async def test_378_zurueck_findet_den_markierten_beleg_ohne_liste_und_stellt_her(mcp_client):
    c, sha = await _mit_zahlung_378(mcp_client)
    await c.ruf("buchung_stimmt_nicht", {"kennung": sha[:6], "grund": "kein-beleg"})
    text = await c.ruf("buchung_stimmt_nicht_zurueck", {"kennung": sha[:6]})
    assert text.startswith("Zurückgenommen:") and "Die Zuordnung zur Zahlung gilt wieder." in text
    assert _offene_zahlungen_378(c) == [] and sha in await c.ruf("offene_buchungen")
    satz = K["konnektor.fehler.stimmt_nicht.zurueck.nichts"]
    assert await c.ruf("buchung_stimmt_nicht_zurueck", {"kennung": sha[:6]}, fehler=True) == satz


async def test_378_zurueck_nach_inzwischen_vergebener_zahlung_sagt_es(mcp_client):
    from belege import zuordnung

    c, sha = await _mit_zahlung_378(mcp_client)
    await c.ruf("buchung_stimmt_nicht", {"kennung": sha[:6], "grund": "kein-beleg"})
    assert zuordnung.Speicher(c.m.bewegungen).nachreichen("Z-378", c.sha["mobilfunk-12.pdf"], 11900, "2026-12-14T08:00:00+00:00",
                                                          regel="manuell")
    text = await c.ruf("buchung_stimmt_nicht_zurueck", {"kennung": sha[:6]})
    assert text.startswith("Zurückgenommen:") and K["konnektor.aus.stimmt_nicht.zurueck.marke"] in text


async def test_378_nichts_zu_tun_unbekannt_und_ungueltig(mcp_client):
    c, sha = await _mit_zahlung_378(mcp_client)
    andere = c.sha["mobilfunk-12.pdf"]  # an keiner Zahlung
    assert await c.ruf("buchung_stimmt_nicht", {"kennung": andere[:6], "grund": "falsche-zahlung"}, fehler=True) == \
        K["konnektor.fehler.stimmt_nicht.nichts.falsch"]
    assert await c.ruf("buchung_stimmt_nicht", {"kennung": sha[:6], "grund": "quatsch"}, fehler=True) == \
        K["konnektor.fehler.stimmt_nicht.grund"]
    assert await c.ruf("buchung_stimmt_nicht", {"kennung": sha[:6]}, fehler=True) == K["konnektor.fehler.eingabe"]
    assert await c.ruf("buchung_stimmt_nicht", {"kennung": "abcdef", "grund": "kein-beleg"}, fehler=True) == \
        "Keine offene Buchung mit der Kennung abcdef gefunden."
    assert await c.ruf("buchung_stimmt_nicht", {"kennung": "abc", "grund": "kein-beleg"}, fehler=True) == \
        K["konnektor.fehler.kennung.kurz"]
    assert await c.ruf("buchung_stimmt_nicht_zurueck", {"kennung": "abcdef"}, fehler=True) == \
        "Keinen Beleg mit der Kennung abcdef gefunden."
    assert _offene_zahlungen_378(c) == []


async def test_378_ohne_zahlung_markiert_kein_beleg_nur_die_marke(mcp_client):
    c = await _buchungen_client(mcp_client)
    c.m.zahlungen([])
    sha = c.sha["mobilfunk-12.pdf"]
    text = await c.ruf("buchung_stimmt_nicht", {"kennung": sha[:6], "grund": "kein-beleg"})
    assert text.startswith("Als kein Beleg markiert:") and "wieder offen" not in text
    assert sha not in await c.ruf("offene_buchungen")
    assert (await c.ruf("buchung_stimmt_nicht_zurueck", {"kennung": sha[:6]})).startswith("Zurückgenommen:")


async def test_378_eigenbeleg_nur_kein_beleg(mcp_client):
    from conftest import buchung

    c, sha = await _mit_zahlung_378(mcp_client, [buchung("hosting-4471.pdf", quelle="eigenbeleg")])
    assert await c.ruf("buchung_stimmt_nicht", {"kennung": sha[:6], "grund": "falsche-zahlung"}, fehler=True) == \
        K["konnektor.fehler.stimmt_nicht.eigenbeleg"]
    assert _offene_zahlungen_378(c) == []
    assert (await c.ruf("buchung_stimmt_nicht", {"kennung": sha[:6], "grund": "kein-beleg"})).startswith("Als kein Beleg")


async def test_378_lauf_belegt_nichts_geschrieben(mcp_client):
    import fcntl

    c, sha = await _mit_zahlung_378(mcp_client)
    with open(c.m.sperre, "a") as f:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        assert await c.ruf("buchung_stimmt_nicht", {"kennung": sha[:6], "grund": "kein-beleg"}, fehler=True) == K["konnektor.fehler.lauf"]
        assert await c.ruf("buchung_stimmt_nicht_zurueck", {"kennung": sha[:6]}, fehler=True) == K["konnektor.fehler.lauf"]
    assert _offene_zahlungen_378(c) == []
    assert (await c.ruf("buchung_stimmt_nicht", {"kennung": sha[:6], "grund": "kein-beleg"})).startswith("Als kein Beleg")


async def test_378_abnahme_instanz_schreibt_nicht(mcp_client):
    c, sha = await _mit_zahlung_378(mcp_client, BUHA_NUR_LESEN="1")
    roh = c.m.bewegungen.read_bytes()
    for name, angaben in (("buchung_stimmt_nicht", {"kennung": sha[:6], "grund": "kein-beleg"}),
                          ("buchung_stimmt_nicht_zurueck", {"kennung": sha[:6]})):
        assert await c.ruf(name, angaben, fehler=True) == K["konnektor.fehler.nur_lesen.buchung"]
    assert c.m.bewegungen.read_bytes() == roh


async def test_378_stimmt_so_auf_inzwischen_markierten_beleg_wird_abgefangen(mcp_client, monkeypatch):
    c, sha = await _mit_zahlung_378(mcp_client)
    veraltet = dienst._lies_buchungen
    stand = veraltet(c.m.konfig)
    await c.ruf("buchung_stimmt_nicht", {"kennung": sha[:6], "grund": "kein-beleg"})
    monkeypatch.setattr(dienst, "_lies_buchungen", lambda k: stand)  # die Liste war schon geholt
    assert await c.ruf("buchung_entscheiden", {"kennung": sha[:6]}, fehler=True) == K["konnektor.fehler.buchung.markiert"]
    assert _entscheidungen_97(c) == []
