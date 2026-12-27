"""Anmeldung per Code im Dienst der Web-App BuHa (#11): Sperre, Code, Grenzen, Sitzung, Herkunft, Mailversand.

Echte App, echte SQLite-Datei, echte Mail-Datei; ersetzt werden nur die Uhr und (AC-13) `smtplib.SMTP`. Cookies führt
jeder Test selbst (Set-Cookie lesen, Kopf `Cookie` setzen). Alle Daten sind erfunden.
"""
import asyncio
import logging
import re
import smtplib
import stat
import threading
import time

import aiohttp
import pytest
from aiohttp import web

from belege import cli, dienst, texte_de
from conftest import ADRESSE, code_aus
from test_dienst import _ohne_stand  # #280: die Aufgabenliste trägt zusätzlich `stand`

FREMD = "fremd@beispiel.example"
CODE_FEHLER = "Der Code stimmt nicht oder ist abgelaufen. Bitte einen neuen anfordern."
ZUVIELE = "Zu viele Codes in kurzer Zeit. Bitte in einer Viertelstunde noch einmal versuchen."
ABSENDER = "BuHa <buha@henemm.com>"
MAIL_TEXT = """Dein Anmeldecode für BuHa

Dein Code: {code}

Gib ihn dort ein, wo du ihn angefordert hast. Er gilt 10 Minuten.

Nicht angefordert?
Dann kannst du diese Mail löschen. Ohne den Code geschieht nichts. Gib ihn an niemanden weiter."""
MINUTE, STUNDE, TAG = 60, 3600, 86400
JAHR = 365 * TAG


class Dienst:
    """Ein laufender Dienst im Test: Client ohne eigenes Cookie-Gedächtnis, Adresse, Helfer."""

    def __init__(self, client, basis, buha, name):
        self.client, self.basis, self.buha, self.name = client, basis, buha, name
        self.uhr = buha.uhr

    async def post(self, pfad, koerper=None, *, origin="eigen", token=None, roh=None):
        koepfe = {}
        if origin == "eigen":
            koepfe["Origin"] = self.basis
        elif origin is not None:
            koepfe["Origin"] = origin
        if token is not None:
            koepfe["Cookie"] = f"{self.name}={token}"
        if roh is not None:
            koepfe["Content-Type"] = "application/json"
            return await self.client.post(pfad, data=roh, headers=koepfe)
        return await self.client.post(pfad, json=koerper, headers=koepfe)

    async def holen(self, pfad, token=None, cookie=None):
        koepfe = {}
        if token is not None:
            koepfe["Cookie"] = f"{self.name}={token}"
        if cookie is not None:
            koepfe["Cookie"] = cookie
        return await self.client.get(pfad, headers=koepfe)

    async def anfordern(self, adresse=ADRESSE, **kw):
        return await self.post("/api/anmeldung/code", {"adresse": adresse}, **kw)

    async def pruefen(self, code, adresse=ADRESSE, **kw):
        return await self.post("/api/anmeldung/pruefen", {"adresse": adresse, "code": code}, **kw)

    async def code_holen(self):
        return await self.buha.code_holen(self.client, self.basis)

    async def anmelden(self):
        return await self.buha.anmelden(self.client, self.basis, self.name)

    async def beenden(self):
        """Beendet den Dienst; die App wartet dabei den Mailversand im Hintergrund ab."""
        await self.client.close()


@pytest.fixture
def starten(aiohttp_client, aiohttp_unused_port, buha):
    """Startet den Dienst mit Einstellungen aus der Umgebung (BUHA_*; Werte überschreiben die Vorgaben der Tests)."""
    async def los(app_anpassen=None, **umgebung):
        port = aiohttp_unused_port()
        einstellungen = buha.einstellungen(port, **umgebung)
        basis = umgebung.get("BUHA_BASIS") or f"http://127.0.0.1:{port}"
        basis = basis.rstrip("/")
        app = dienst.app_bauen(einstellungen, jetzt=buha.uhr)
        if app_anpassen:
            app_anpassen(app)
        client = await aiohttp_client(app, server_kwargs={"port": port}, cookie_jar=aiohttp.DummyCookieJar())
        return Dienst(client, basis, buha, "__Host-buha" if basis.startswith("https://") else "buha")
    return los


@pytest.fixture
async def d(starten):
    return await starten()


def set_cookies(antwort):
    return antwort.headers.getall("Set-Cookie", [])


def cookie_teile(zeile):
    """Name, Wert und die Angaben (klein geschrieben) eines Set-Cookie-Kopfes."""
    erstes, *rest = [t.strip() for t in zeile.split(";")]
    name, _, wert = erstes.partition("=")
    return name, wert.strip('"'), {t.lower() for t in rest if t}


async def gesperrt(antwort):
    assert antwort.status == 401, (antwort.status, await antwort.text())
    assert await antwort.json() == {"fehler": "anmeldung"}
    assert antwort.headers["Cache-Control"] == "no-store"


async def code_fehler(antwort):
    assert antwort.status == 401, (antwort.status, await antwort.text())
    assert await antwort.json() == {"fehler": CODE_FEHLER}
    assert antwort.headers["Cache-Control"] == "no-store"
    assert set_cookies(antwort) == []


async def ok_ohne_cookie(antwort):
    assert antwort.status == 200, (antwort.status, await antwort.text())
    assert await antwort.json() == {"ok": True}
    assert antwort.headers["Cache-Control"] == "no-store"
    assert set_cookies(antwort) == []


async def zu_viele(antwort):
    assert antwort.status == 429, (antwort.status, await antwort.text())
    assert await antwort.json() == {"fehler": ZUVIELE}
    assert antwort.headers["Cache-Control"] == "no-store"
    assert set_cookies(antwort) == []


async def herkunft(antwort):
    assert antwort.status == 403, (antwort.status, await antwort.text())
    assert await antwort.json() == {"fehler": "herkunft"}
    assert antwort.headers["Cache-Control"] == "no-store"
    assert set_cookies(antwort) == []


def anderer(code):
    return f"{(int(code) + 1) % 10**6:06d}"


# ---- AC-1: Ohne Sitzung gesperrt -----------------------------------------------------------------------------

async def test_ac1_ohne_sitzung_gesperrt(d):
    for pfad in ("/api/aufgaben", "/api/gibtsnicht", "/irgendwas"):
        await gesperrt(await d.holen(pfad))
    await gesperrt(await d.client.options("/api/aufgaben"))
    token = await d.anmelden()
    # Ein unbekannter Wert, ein zu kurzer, ein zu langer und ein abgeschnittenes echtes Token zählen wie kein Cookie.
    for wert in ("x" * 43, "abc", token[:19], token + "x" * 60):
        await gesperrt(await d.holen("/api/aufgaben", token=wert))
        await gesperrt(await d.holen("/api/gibtsnicht", token=wert))
    # Nur der Name, der zu BUHA_BASIS gehört (http: `buha`), wird gelesen.
    await gesperrt(await d.holen("/api/aufgaben", cookie=f"__Host-buha={token}"))


async def test_ac1_mit_sitzung_offen(d):
    token = await d.anmelden()
    antwort = await d.holen("/api/aufgaben", token=token)
    assert antwort.status == 200 and _ohne_stand(await antwort.json()) == {"stapel": [], "zahlungen": []}
    assert antwort.headers["Cache-Control"] == "no-store"
    for pfad in ("/api/gibtsnicht", "/irgendwas"):
        antwort = await d.holen(pfad, token=token)
        assert antwort.status == 404, pfad
        assert antwort.headers["Cache-Control"] == "no-store", pfad


# ---- AC-2: Freie Routen --------------------------------------------------------------------------------------

FREIE_KOEPFE = {
    "/": {"Content-Security-Policy": "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; "
                                     "form-action 'none'",
          "Referrer-Policy": "same-origin", "X-Content-Type-Options": "nosniff", "Cache-Control": "no-cache"},
    "/app/app.js": {"Content-Type": "text/javascript; charset=utf-8", "Cache-Control": "no-cache",
                    "X-Content-Type-Options": "nosniff"},
    "/sw.js": {"Content-Type": "text/javascript; charset=utf-8", "Cache-Control": "no-cache",
               "X-Content-Type-Options": "nosniff", "Content-Security-Policy": "default-src 'self'"},
    "/manifest.webmanifest": {"Content-Type": "application/manifest+json; charset=utf-8", "Cache-Control": "no-cache"},
    "/api/gesundheit": {"Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-cache"},
    "/api/texte/de": {"Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-cache"},
}


async def test_ac2_freie_routen_ohne_sitzung(d):
    for pfad, koepfe in FREIE_KOEPFE.items():
        for methode in (d.client.get, d.client.head):
            antwort = await methode(pfad)
            assert antwort.status == 200, (methode, pfad, antwort.status)
            for name, wert in koepfe.items():
                assert antwort.headers.get(name) == wert, (pfad, name, antwort.headers.get(name))
            assert set_cookies(antwort) == [], pfad
    assert await (await d.holen("/api/gesundheit")).json() == {"ok": True}
    assert await (await d.holen("/api/texte/de")).json() == texte_de.TEXTE


FREI = {"/", "/app/{pfad}", "/sw.js", "/manifest.webmanifest", "/api/gesundheit", "/api/texte/de", "/api/version",  # #236
        "/api/anmeldung/code", "/api/anmeldung/pruefen", "/api/anmeldung/abmelden",
        "/token", "/register", "/.well-known/oauth-protected-resource/mcp", "/.well-known/oauth-authorization-server",  # #16
        "/authorize"}  # #66: GET und POST prüfen die Sitzung selbst


async def test_ac2_genau_die_festgelegten_handler_sind_frei(starten, buha, aiohttp_unused_port):
    app = dienst.app_bauen(buha.einstellungen(aiohttp_unused_port()), jetzt=buha.uhr)
    frei, gesperrt_ = set(), set()
    for route in app.router.routes():
        (frei if getattr(route.handler, "frei", False) else gesperrt_).add(route.resource.canonical)
    assert frei == FREI
    assert "/api/aufgaben" in gesperrt_ and not frei & gesperrt_

    # Eine neue Route ohne Markierung ist gesperrt, ohne dass jemand eine Liste pflegt.
    async def probe(anfrage):
        return web.json_response({"geheim": "probe"})

    d = await starten(app_anpassen=lambda a: a.router.add_get("/api/probe", probe))
    await gesperrt(await d.holen("/api/probe"))
    token = await d.anmelden()
    antwort = await d.holen("/api/probe", token=token)
    assert antwort.status == 200 and await antwort.json() == {"geheim": "probe"}


# ---- AC-3: Mail an die hinterlegte Adresse -----------------------------------------------------------------------

async def test_ac3_mail_an_hinterlegte_adresse(d):
    await ok_ohne_cookie(await d.anfordern())
    await d.beenden()  # wartet den Versand ab: danach steht fest, was in der Mail-Datei steht
    mails = d.buha.mails_jetzt()
    assert len(mails) == 1
    mail = mails[0]
    assert mail["an"] == ADRESSE and mail["von"] == ABSENDER
    code = code_aus(mail)
    assert re.fullmatch(r"\d{6}", code)
    assert mail["betreff"] == f"{code} ist dein BuHa-Code"
    assert mail["text"].rstrip("\n") == MAIL_TEXT.format(code=code)
    assert "http" not in mail["text"] and "http" not in mail["betreff"]


async def test_ac3_schreibweise_der_adresse_egal(d):
    await ok_ohne_cookie(await d.anfordern("  CHEFIN@Beispiel.Example \t"))
    mails = await d.buha.mails(1)
    assert len(mails) == 1 and mails[0]["an"] == ADRESSE  # an den hinterlegten Wert, nie an den eingegebenen Text
    antwort = await d.pruefen(code_aus(mails[0]), adresse=" Chefin@BEISPIEL.example ")
    assert antwort.status == 200 and await antwort.json() == {"ok": True}
    assert "buha" in antwort.cookies


# ---- AC-4: Fremde Adresse ----------------------------------------------------------------------------------------

def _koepfe_ohne_datum(antwort):
    return sorted((k, v) for k, v in antwort.headers.items() if k.lower() != "date")


async def test_ac4_fremde_adresse_gleiche_antwort(d):
    fremd = await d.anfordern(FREMD)
    fremd_koerper = await fremd.read()
    eigen = await d.anfordern()
    eigen_koerper = await eigen.read()
    assert fremd.status == eigen.status == 200
    assert fremd_koerper == eigen_koerper and await eigen.json() == {"ok": True}
    assert _koepfe_ohne_datum(fremd) == _koepfe_ohne_datum(eigen)
    assert set_cookies(fremd) == set_cookies(eigen) == []
    mails = await d.buha.mails(1)
    code = code_aus(mails[-1])
    await code_fehler(await d.pruefen(code, adresse=FREMD))
    await code_fehler(await d.pruefen(anderer(code), adresse=FREMD))
    await d.beenden()
    assert len(d.buha.mails_jetzt()) == 1  # nur die Mail für die hinterlegte Adresse


async def test_ac4_ohne_hinterlegte_adresse_keine_mail(starten):
    d = await starten(BUHA_ADRESSE=None)
    for adresse in (ADRESSE, FREMD, ""):
        await ok_ohne_cookie(await d.anfordern(adresse))
    for adresse in (ADRESSE, ""):
        await code_fehler(await d.pruefen("123456", adresse=adresse))
    await d.beenden()
    assert d.buha.mails_jetzt() == []


# ---- AC-5: Anmelden ----------------------------------------------------------------------------------------------

async def test_ac5_anmelden_setzt_cookie(d):
    code = await d.code_holen()
    antwort = await d.pruefen(code)
    assert antwort.status == 200 and await antwort.json() == {"ok": True}
    assert antwort.headers["Cache-Control"] == "no-store"
    zeilen = set_cookies(antwort)
    assert len(zeilen) == 1, zeilen
    name, wert, angaben = cookie_teile(zeilen[0])
    assert name == "buha" and 20 <= len(wert) <= 100
    assert angaben == {"httponly", "samesite=lax", "path=/", "max-age=31536000"}, angaben  # ohne Secure


async def test_ac5_danach_aufgabenliste_erreichbar(d):
    await gesperrt(await d.holen("/api/aufgaben"))
    token = await d.anmelden()
    antwort = await d.holen("/api/aufgaben", token=token)
    assert antwort.status == 200 and _ohne_stand(await antwort.json()) == {"stapel": [], "zahlungen": []}


# ---- AC-6: Form des Cookies und Prüfung von BUHA_BASIS -------------------------------------------------------------

async def test_ac6_https_cookie_host_und_secure(starten):
    d = await starten(BUHA_BASIS="https://buha.example/")  # der Schrägstrich am Ende wird entfernt
    assert d.basis == "https://buha.example"
    code = await d.code_holen()
    antwort = await d.pruefen(code)
    assert antwort.status == 200
    zeilen = set_cookies(antwort)
    assert len(zeilen) == 1, zeilen
    name, token, angaben = cookie_teile(zeilen[0])
    assert name == "__Host-buha"
    assert angaben == {"httponly", "secure", "samesite=lax", "path=/", "max-age=31536000"}, angaben
    assert (await d.holen("/api/aufgaben", token=token)).status == 200
    await gesperrt(await d.holen("/api/aufgaben", cookie=f"buha={token}"))  # nur der Name zur Basis zählt
    await herkunft(await d.anfordern(origin="http://buha.example"))


UNGUELTIGE_BASIS = ["http://buha.example", "http://192.168.1.5:8437", "http://127.0.0.1.boese.example",
                    "ftp://127.0.0.1", "ws://localhost:8437", "buha.example", "https://buha.example/pfad",
                    "http://127.0.0.1:8437/app", "https://buha.example?x=1"]


def test_ac6_ungueltige_basis_ergibt_einstellungsfehler(buha):
    from belege import anmeldung

    for basis in UNGUELTIGE_BASIS:
        buha.umgebung(8437, BUHA_BASIS=basis)
        with pytest.raises(anmeldung.EinstellungsFehler) as fehler:
            anmeldung.einstellungen_aus_umgebung(8437)
        satz = str(fehler.value)
        assert "BUHA_BASIS" in satz and len(satz.replace("BUHA_BASIS", "").strip()) >= 10, (basis, satz)
    for basis in ("https://buha.example", "https://buha.example/", "http://127.0.0.1:8437", "http://localhost:8437"):
        buha.umgebung(8437, BUHA_BASIS=basis)
        anmeldung.einstellungen_aus_umgebung(8437)  # erlaubt: kein Fehler


def test_ac6_belege_dienst_endet_mit_2(buha, monkeypatch, capsys):
    aufrufe = []
    monkeypatch.setattr(dienst.web, "run_app", lambda app, **kw: aufrufe.append(kw))  # hängt nie, auch nicht in RED
    buha.umgebung(9102, BUHA_BASIS="http://buha.example")
    try:
        ergebnis = cli.main(["dienst", "--port", "9102"])
    except SystemExit as ende:
        ergebnis = ende.code
    assert ergebnis == 2
    assert aufrufe == []  # der Dienst startet nicht
    fehler = capsys.readouterr().err
    assert "BUHA_BASIS" in fehler and len(fehler.replace("BUHA_BASIS", "").strip()) >= 10, fehler


# ---- AC-7: Fehlschläge beim Prüfen ---------------------------------------------------------------------------------

async def test_ac7_falscher_code(d):
    code = await d.code_holen()
    falsch = anderer(code)
    for eingabe in (falsch, f" {falsch[:3]} {falsch[3:]} ", "000000" if code != "000000" else "111111", falsch):
        await code_fehler(await d.pruefen(eingabe))
    # Vier Fehlversuche: Der richtige Code gilt noch (auch mit Leerraum), der Code blieb gespeichert.
    antwort = await d.pruefen(f" {code[:3]} {code[3:]}\n")
    assert antwort.status == 200 and "buha" in antwort.cookies


async def test_ac7_abgelaufener_code(d):
    code = await d.code_holen()
    d.uhr.vor(10 * MINUTE + 1)
    await code_fehler(await d.pruefen(code))
    d.uhr.vor(-(10 * MINUTE + 1))  # gelöscht: auch zurückgestellt gilt er nicht mehr
    await code_fehler(await d.pruefen(code))


async def test_ac7_code_fremder_adresse(d):
    code = await d.code_holen()
    await code_fehler(await d.pruefen(code, adresse=FREMD))
    await code_fehler(await d.pruefen(code, adresse="chefin@beispiel.example.boese"))


async def test_ac7_ersetzter_code(d):
    erster = await d.code_holen()
    zweiter = await d.code_holen()
    while zweiter == erster:  # sehr selten gleich: dann noch einmal anfordern
        zweiter = await d.code_holen()
    await code_fehler(await d.pruefen(erster))
    antwort = await d.pruefen(zweiter)
    assert antwort.status == 200 and "buha" in antwort.cookies


async def test_ac7_nach_fuenf_versuchen_scheitert_auch_der_richtige(d):
    code = await d.code_holen()
    falsch = anderer(code)
    # Vier falsche Ziffernfolgen und eine Eingabe ohne sechs Ziffern: fünf Fehlversuche.
    for eingabe in (falsch, falsch, falsch, falsch, "12a45b"):
        await code_fehler(await d.pruefen(eingabe))
    await code_fehler(await d.pruefen(code))
    # Auch andere Formen ohne sechs Ziffern zählen als Fehlversuch.
    code = await d.code_holen()
    for eingabe in ("12345", "1234567", "", "abcdef", "12345."):
        await code_fehler(await d.pruefen(eingabe))
    await code_fehler(await d.pruefen(code))


# ---- AC-8: Nachfrist -------------------------------------------------------------------------------------------

async def test_ac8_nachfrist_60_sekunden(d):
    code = await d.code_holen()
    erste = await d.pruefen(code)
    assert erste.status == 200
    d.uhr.vor(60)
    zweite = await d.pruefen(code)
    assert zweite.status == 200 and await zweite.json() == {"ok": True}
    eins, zwei = erste.cookies["buha"].value, zweite.cookies["buha"].value
    assert eins != zwei  # eigene Sitzung
    for token in (eins, zwei):
        assert (await d.holen("/api/aufgaben", token=token)).status == 200


async def test_ac8_nach_61_sekunden_vorbei(d):
    code = await d.code_holen()
    assert (await d.pruefen(code)).status == 200
    d.uhr.vor(61)
    await code_fehler(await d.pruefen(code))


async def test_ac8_falscher_code_beendet_nachfrist(d):
    code = await d.code_holen()
    assert (await d.pruefen(code)).status == 200
    d.uhr.vor(5)
    await code_fehler(await d.pruefen(anderer(code)))
    await code_fehler(await d.pruefen(code))


# ---- AC-9: Grenzen für Anforderungen ----------------------------------------------------------------------------

async def test_ac9_dritte_in_15_minuten_vierte_gesperrt(d):
    for _ in range(3):
        await ok_ohne_cookie(await d.anfordern())
    mails = await d.buha.mails(3)
    assert len(mails) == 3
    await zu_viele(await d.anfordern())
    await zu_viele(await d.anfordern(" CHEFIN@beispiel.example"))
    # Kein neuer Code: Der dritte gilt weiter.
    antwort = await d.pruefen(code_aus(mails[-1]))
    assert antwort.status == 200
    d.uhr.vor(14 * MINUTE)  # noch innerhalb der 15 Minuten
    await zu_viele(await d.anfordern())
    await d.beenden()
    assert len(d.buha.mails_jetzt()) == 3  # nichts verschickt


async def test_ac9_fremde_adresse_gleich_begrenzt(d):
    for _ in range(3):
        await ok_ohne_cookie(await d.anfordern(FREMD))
    fremd = await d.anfordern(FREMD)
    await zu_viele(fremd)
    for _ in range(3):
        await ok_ohne_cookie(await d.anfordern())
    eigen = await d.anfordern()
    await zu_viele(eigen)
    assert _koepfe_ohne_datum(fremd) == _koepfe_ohne_datum(eigen)
    await d.beenden()
    assert len(d.buha.mails_jetzt()) == 3


async def test_ac9_nach_15_minuten_wieder_moeglich(d):
    for _ in range(3):
        await ok_ohne_cookie(await d.anfordern())
    await zu_viele(await d.anfordern())
    d.uhr.vor(15 * MINUTE + 1)
    await ok_ohne_cookie(await d.anfordern())
    mails = await d.buha.mails(4)
    assert len(mails) == 4
    assert (await d.pruefen(code_aus(mails[-1]))).status == 200


async def test_ac9_elfte_in_24_stunden(d):
    # Je drei bei 0, 16 und 32 Minuten, eine bei 48 (zusammen zehn), die elfte bei 64: Dann greift nur die Tagesgrenze.
    start = d.uhr.t
    for minuten, anzahl in ((0, 3), (16, 3), (32, 3), (48, 1)):
        d.uhr.t = start + minuten * MINUTE
        for _ in range(anzahl):
            await ok_ohne_cookie(await d.anfordern())
    d.uhr.t = start + 64 * MINUTE
    await zu_viele(await d.anfordern())
    # Eine fremde Adresse vom selben Anfragenden geht noch: Es ist die Grenze je Adresse.
    await ok_ohne_cookie(await d.anfordern(FREMD))
    d.uhr.t = start + 24 * STUNDE + 1  # die ersten drei sind aus dem Fenster
    await ok_ohne_cookie(await d.anfordern())
    await d.beenden()
    assert len(d.buha.mails_jetzt()) == 11


async def test_ac9_elfte_je_anfragendem_in_einer_stunde(d):
    for i in range(10):
        await ok_ohne_cookie(await d.anfordern(f"person{i}@beispiel.example"))
    await zu_viele(await d.anfordern("person10@beispiel.example"))
    await zu_viele(await d.anfordern())  # auch die hinterlegte Adresse
    d.uhr.vor(STUNDE + 1)
    await ok_ohne_cookie(await d.anfordern())
    await d.beenden()
    assert len(d.buha.mails_jetzt()) == 1


# ---- AC-10: Datenbank, Rechte, Dauer der Sitzung ------------------------------------------------------------------

async def test_ac10_nichts_im_klartext_rechte_700_600(d):
    geheim = []
    for _ in range(2):
        code = await d.code_holen()
        antwort = await d.pruefen(code)
        assert antwort.status == 200
        geheim += [code, antwort.cookies["buha"].value]
    offen = await d.code_holen()  # ein Code, der noch nicht eingelöst ist
    geheim.append(offen)
    await ok_ohne_cookie(await d.anfordern(FREMD))
    datei = d.buha.daten / "anmeldung.sqlite"
    assert datei.is_file()
    inhalt = b"".join(p.read_bytes() for p in (datei, datei.with_name("anmeldung.sqlite-wal"),
                                               datei.with_name("anmeldung.sqlite-shm")) if p.exists())
    for wert in geheim:
        assert wert.encode() not in inhalt, "Klartext in der Datenbank"
    assert FREMD.encode() not in inhalt  # keine fremden Adressen in der Datei
    assert stat.S_IMODE(d.buha.daten.stat().st_mode) == 0o700
    assert stat.S_IMODE(datei.stat().st_mode) == 0o600


async def test_ac10_sitzung_gilt_364_tage(d):
    token = await d.anmelden()
    d.uhr.vor(364 * TAG)
    antwort = await d.holen("/api/aufgaben", token=token)
    assert antwort.status == 200 and _ohne_stand(await antwort.json()) == {"stapel": [], "zahlungen": []}


async def test_ac10_verlaengerung_nach_24_stunden(d):
    token = await d.anmelden()
    start = d.uhr.t
    d.uhr.t = start + 23 * STUNDE
    antwort = await d.holen("/api/aufgaben", token=token)
    assert antwort.status == 200 and set_cookies(antwort) == []  # vorher nicht verlängert
    d.uhr.t = start + 24 * STUNDE + 1
    antwort = await d.holen("/api/aufgaben", token=token)
    assert antwort.status == 200
    zeilen = set_cookies(antwort)
    assert len(zeilen) == 1, zeilen
    name, wert, angaben = cookie_teile(zeilen[0])
    assert (name, wert) == ("buha", token)
    assert angaben == {"httponly", "samesite=lax", "path=/", "max-age=31536000"}, angaben
    d.uhr.t = start + 24 * STUNDE + 2
    assert set_cookies(await d.holen("/api/aufgaben", token=token)) == []  # gerade verlängert: nicht noch einmal
    d.uhr.t = start + JAHR + 10  # nach dem ersten Ablauf, vor dem verlängerten
    assert (await d.holen("/api/aufgaben", token=token)).status == 200


async def test_ac10_nach_365_tagen_abgelaufen(d):
    token = await d.anmelden()
    d.uhr.vor(2 * TAG)
    antwort = await d.holen("/api/aufgaben", token=token)
    assert antwort.status == 200 and len(set_cookies(antwort)) == 1  # letzte Verlängerung
    d.uhr.vor(JAHR + 1)
    await gesperrt(await d.holen("/api/aufgaben", token=token))
    d.uhr.vor(-(JAHR + 1) + 10)  # gelöscht beim Antreffen: auch zurückgestellt gilt sie nicht mehr
    await gesperrt(await d.holen("/api/aufgaben", token=token))


# ---- AC-11: Abmelden -----------------------------------------------------------------------------------------

async def test_ac11_abmelden_loescht_sitzung_und_cookie(d):
    erstes = await d.anmelden()
    antwort = await d.post("/api/anmeldung/abmelden", token=erstes)
    assert antwort.status == 200 and await antwort.json() == {"ok": True}
    assert antwort.headers["Cache-Control"] == "no-store"
    zeilen = set_cookies(antwort)
    assert len(zeilen) == 1, zeilen
    name, wert, angaben = cookie_teile(zeilen[0])
    assert name == "buha" and wert == ""
    assert {"max-age=0", "httponly", "samesite=lax", "path=/"} <= angaben and "secure" not in angaben, angaben
    await gesperrt(await d.holen("/api/aufgaben", token=erstes))


async def test_ac11_anderes_geraet_bleibt_angemeldet(d):
    erstes = await d.anmelden()
    zweites = await d.anmelden()
    assert erstes != zweites
    assert (await d.post("/api/anmeldung/abmelden", token=erstes)).status == 200
    await gesperrt(await d.holen("/api/aufgaben", token=erstes))
    antwort = await d.holen("/api/aufgaben", token=zweites)
    assert antwort.status == 200 and _ohne_stand(await antwort.json()) == {"stapel": [], "zahlungen": []}


async def test_ac11_ohne_sitzung_gleiche_antwort(d):
    for token in (None, "x" * 43, "abc"):
        antwort = await d.post("/api/anmeldung/abmelden", token=token)
        assert antwort.status == 200 and await antwort.json() == {"ok": True}, token
        assert antwort.headers["Cache-Control"] == "no-store"


# ---- AC-12: Herkunft und Form der Anfrage ------------------------------------------------------------------------

async def _herkunft_nichts_geaendert(d, origin):
    token = await d.anmelden()  # eine Anforderung gezählt, eine Mail
    # Abmelden ohne passende Herkunft: Sitzung bleibt.
    await herkunft(await d.post("/api/anmeldung/abmelden", token=token, origin=origin))
    assert (await d.holen("/api/aufgaben", token=token)).status == 200
    # Code anfordern ohne passende Herkunft: keine Mail, kein Zähler.
    for _ in range(3):
        await herkunft(await d.anfordern(origin=origin))
        await herkunft(await d.anfordern(FREMD, origin=origin))
    await ok_ohne_cookie(await d.anfordern())  # zweite gezählte Anforderung
    code = code_aus((await d.buha.mails(2))[-1])
    # Prüfen ohne passende Herkunft: kein Fehlversuch, keine Sitzung, auch mit dem richtigen Code.
    for _ in range(5):
        await herkunft(await d.pruefen(anderer(code), origin=origin))
    await herkunft(await d.pruefen(code, origin=origin))
    antwort = await d.pruefen(code)
    assert antwort.status == 200  # die fünf Versuche oben zählten nicht
    await ok_ohne_cookie(await d.anfordern())  # dritte gezählte Anforderung
    await zu_viele(await d.anfordern())  # die 403 oben zählten nicht
    await d.beenden()
    assert len(d.buha.mails_jetzt()) == 3


async def test_ac12_ohne_origin_403_nichts_geaendert(d):
    await _herkunft_nichts_geaendert(d, None)


async def test_ac12_fremder_origin_403_nichts_geaendert(d):
    await _herkunft_nichts_geaendert(d, "https://boese.example")


async def test_ac12_unbekannter_pfad_403(d):
    token = await d.anmelden()
    andere_herkunft = (None, "https://boese.example", "null", d.basis + "/", d.basis.replace("127.0.0.1", "localhost"))
    for origin in andere_herkunft:
        for t in (None, token):
            await herkunft(await d.post("/api/gibtsnicht", {}, origin=origin, token=t))
    for methode in ("PUT", "DELETE", "PATCH"):
        await herkunft(await d.client.request(methode, "/api/aufgaben", headers={"Cookie": f"buha={token}"}))
    await gesperrt(await d.post("/api/gibtsnicht", {}))  # passende Herkunft, keine Sitzung
    antwort = await d.post("/api/gibtsnicht", {}, token=token)
    assert antwort.status == 404 and antwort.headers["Cache-Control"] == "no-store"
    assert (await d.holen("/api/aufgaben", token=token)).status == 200  # Sitzung bleibt


async def test_ac12_ungueltiger_koerper_400(d):
    lang = "a" * 243 + "@beispiel.de"  # 255 Zeichen
    assert len(lang) == 255
    falsch = {
        "/api/anmeldung/code": ["kein json", "[]", '"text"', "null", "5", "{}", '{"adresse": 5}', '{"adresse": null}',
                                '{"adresse": ["x"]}', '{"adresse": "%s"}' % lang],
        "/api/anmeldung/pruefen": ["kein json", "[]", "null", "{}", '{"adresse": "%s"}' % ADRESSE,
                                   '{"adresse": "%s", "code": 123456}' % ADRESSE, '{"code": "123456"}',
                                   '{"adresse": 5, "code": "123456"}', '{"adresse": "%s", "code": "123456"}' % lang],
    }
    for pfad, koerper in falsch.items():
        for roh in koerper:
            antwort = await d.post(pfad, roh=roh.encode())
            assert antwort.status == 400, (pfad, roh, antwort.status)
            assert await antwort.json() == {"fehler": "anfrage"}, (pfad, roh)
            assert antwort.headers["Cache-Control"] == "no-store"
            assert set_cookies(antwort) == []
    # 254 Zeichen sind erlaubt.
    await ok_ohne_cookie(await d.anfordern(lang[1:]))
    await code_fehler(await d.pruefen("123456", adresse=lang[1:]))


# ---- AC-13: Mailversand im Hintergrund und über SMTP ---------------------------------------------------------------

class SmtpAttrappe:
    """Ersetzt smtplib.SMTP; merkt sich die Aufrufe, kann den Versand anhalten oder scheitern lassen."""

    aufrufe: list = []
    nachrichten: list = []
    begonnen = threading.Event()
    freigabe = threading.Event()
    fertig = threading.Event()
    anhalten = False
    scheitern = False

    def __init__(self, host, port=0, *args, **kw):
        self.aufrufe.append(("verbinden", host, port, kw.get("timeout", args[1] if len(args) > 1 else None)))
        self.begonnen.set()

    def __enter__(self):
        return self

    def __exit__(self, *fehler):
        self.quit()
        return False

    def ehlo(self, *a, **kw):
        return (250, b"ok")

    def starttls(self, *a, **kw):
        self.aufrufe.append(("starttls",))
        return (220, b"ok")

    def login(self, user, kennwort):
        self.aufrufe.append(("login", user, kennwort))
        return (235, b"ok")

    def send_message(self, nachricht, *a, **kw):
        self.aufrufe.append(("senden",))
        self.nachrichten.append(nachricht)
        if self.anhalten:
            self.freigabe.wait(10)  # Sicherung: hängt nie länger als 10 Sekunden
        if self.scheitern:
            raise smtplib.SMTPException("Probe: Versand gescheitert")
        self.fertig.set()
        return {}

    sendmail = send_message

    def quit(self):
        self.aufrufe.append(("beenden",))


@pytest.fixture
def smtp(monkeypatch):
    class Attrappe(SmtpAttrappe):
        aufrufe, nachrichten = [], []
        begonnen, freigabe, fertig = threading.Event(), threading.Event(), threading.Event()

    monkeypatch.setattr(smtplib, "SMTP", Attrappe)
    yield Attrappe
    Attrappe.freigabe.set()  # immer freigeben, sonst hängt der Abbau


async def _warten(bedingung, sekunden=5.0):
    ende = time.monotonic() + sekunden
    while not bedingung():
        if time.monotonic() > ende:
            return False
        await asyncio.sleep(0.02)
    return True


SMTP_UMGEBUNG = {"BUHA_MAIL_DATEI": None, "BUHA_SMTP_PASS": "probe-kennwort-erfunden"}


async def test_ac13_antwort_kommt_waehrend_versand_laeuft(starten, smtp):
    smtp.anhalten = True
    d = await starten(**SMTP_UMGEBUNG)
    try:
        antwort = await asyncio.wait_for(d.anfordern(), timeout=3)
        await ok_ohne_cookie(antwort)
        assert await _warten(smtp.begonnen.is_set), "Versand hat nicht begonnen"
        assert not smtp.fertig.is_set()  # die Antwort ist da, der Versand läuft noch
    finally:
        smtp.freigabe.set()
    assert await _warten(smtp.fertig.is_set), "Versand nicht beendet"
    assert not d.buha.mail_datei.exists()


async def test_ac13_fehler_beim_versand_nur_im_protokoll(starten, smtp, caplog):
    caplog.set_level(logging.DEBUG)
    smtp.scheitern = True
    d = await starten(**SMTP_UMGEBUNG)
    antwort = await d.anfordern()
    await ok_ohne_cookie(antwort)
    assert "Probe" not in await antwort.text()
    assert await _warten(lambda: smtp.nachrichten), "kein Versuch zu versenden"
    assert await _warten(lambda: any(r.levelno >= logging.WARNING for r in caplog.records)), "kein Fehler im Protokoll"
    await d.beenden()
    code = code_aus({"betreff": str(smtp.nachrichten[0]["Subject"])})
    assert code not in caplog.text
    assert not [r for r in caplog.records if code in r.getMessage()]


async def test_ac13_smtp_mit_starttls_und_login(starten, smtp):
    d = await starten(**SMTP_UMGEBUNG)
    await ok_ohne_cookie(await d.anfordern(" Chefin@Beispiel.example"))
    assert await _warten(smtp.fertig.is_set), "keine Mail über SMTP"
    await d.beenden()
    schritte = [a[0] for a in smtp.aufrufe]
    assert schritte.index("verbinden") < schritte.index("starttls") < schritte.index("login") < schritte.index("senden")
    _, host, port, frist = smtp.aufrufe[0]
    assert (host, int(port), frist) == ("smtp.resend.com", 587, 20)
    assert ("login", "resend", "probe-kennwort-erfunden") in smtp.aufrufe
    assert len(smtp.nachrichten) == 1
    nachricht = smtp.nachrichten[0]
    assert nachricht["From"] == ABSENDER and nachricht["To"] == ADRESSE
    code = code_aus({"betreff": str(nachricht["Subject"])})
    # #32: die Nachricht kann mehrteilig sein; der reine Text ist der Teil text/plain (wie in #11).
    teil = nachricht.get_body(preferencelist=("plain",))
    assert teil.get_content_type() == "text/plain" and teil.get_content_charset() == "utf-8"
    text = teil.get_payload(decode=True).decode("utf-8")
    assert text.replace("\r\n", "\n").rstrip("\n") == MAIL_TEXT.format(code=code)
    assert not d.buha.mail_datei.exists()


# ---- #32 AC-11 und AC-12: Mail als multipart/alternative, gestaltete Fassung ohne Link ---------------------------

async def _smtp_nachricht(starten, smtp):
    d = await starten(**SMTP_UMGEBUNG)
    await ok_ohne_cookie(await d.anfordern())
    assert await _warten(smtp.fertig.is_set), "keine Mail über SMTP"
    await d.beenden()
    assert len(smtp.nachrichten) == 1
    nachricht = smtp.nachrichten[0]
    return nachricht, code_aus({"betreff": str(nachricht["Subject"])})


async def _mail_aus_datei(d):
    await ok_ohne_cookie(await d.anfordern())
    await d.beenden()
    mails = d.buha.mails_jetzt()
    assert len(mails) == 1
    return mails[0], code_aus(mails[0])


async def test_32_ac11_mail_ist_multipart_alternative(starten, smtp):
    nachricht, _ = await _smtp_nachricht(starten, smtp)
    assert nachricht.get_content_type() == "multipart/alternative"
    teile = list(nachricht.iter_parts())
    assert [t.get_content_type() for t in teile] == ["text/plain", "text/html"]
    assert [t.get_content_charset() for t in teile] == ["utf-8", "utf-8"]


async def test_32_ac11_reiner_text_bleibt_wie_in_11(d):
    mail, code = await _mail_aus_datei(d)
    assert set(mail) == {"an", "von", "betreff", "text", "html"}
    assert mail["an"] == ADRESSE and mail["von"] == ABSENDER
    assert mail["betreff"] == f"{code} ist dein BuHa-Code"
    assert mail["text"].rstrip("\n") == MAIL_TEXT.format(code=code)
    assert isinstance(mail["html"], str) and code in mail["html"]


async def test_32_ac11_smtp_sendet_beide_fassungen(starten, smtp):
    nachricht, code = await _smtp_nachricht(starten, smtp)
    assert nachricht["From"] == ABSENDER and nachricht["To"] == ADRESSE
    assert str(nachricht["Subject"]) == f"{code} ist dein BuHa-Code"
    text = nachricht.get_body(preferencelist=("plain",)).get_content()
    assert text.replace("\r\n", "\n").rstrip("\n") == MAIL_TEXT.format(code=code)
    html_teil = nachricht.get_body(preferencelist=("html",))
    assert html_teil is not None and html_teil.get_content_type() == "text/html"
    html = html_teil.get_content()
    assert code in html and "Dein Anmeldecode für BuHa" in html
    assert "http" not in text


async def test_32_ac12_html_ohne_link_skript_und_bild(d):
    mail, code = await _mail_aus_datei(d)
    html = mail.get("html")
    assert isinstance(html, str) and code in html, "keine gestaltete Fassung in der Mail-Datei"
    klein = html.lower()
    for verboten in ("<a", "href", "http", "<script", "<img"):
        assert verboten not in klein, verboten
    assert "Dein Code:" not in html  # der Kasten zeigt nur den Code
    for schluessel in ("mail.code.titel", "mail.code.hinweis", "mail.code.nicht.titel", "mail.code.nicht.satz"):
        assert texte_de.TEXTE[schluessel] in html, schluessel


# ---- #174 AC-3: gestaltete Fassung in der grünen Palette (ADR-0024) ----------------------------------------------

async def test_174_ac3_mail_nur_in_der_gruenen_palette(d):
    mail, code = await _mail_aus_datei(d)
    farben = []  # (Element, Eigenschaft, Farbe) in der Reihenfolge der Mail
    for element, stil in re.findall(r'<(\w+)[^>]*? style="([^"]*)"', mail["html"]):
        for angabe in stil.split(";"):
            eigenschaft, _, wert = angabe.partition(":")
            if eigenschaft in ("color", "background", "border"):
                farben.append((element, eigenschaft, wert.split()[-1]))
    assert farben == [
        ("body", "background", "#F2F4F0"), ("body", "color", "#1A2521"),
        ("div", "background", "#FFFFFF"), ("div", "border", "#D3D9D0"),
        ("h1", "color", "#1A2521"),
        ("div", "background", "#E8EBE5"), ("div", "border", "#D3D9D0"),  # Kasten um den Code
        ("span", "color", "#1F6F5B"),  # der Code
        ("p", "color", "#4C5752"), ("strong", "color", "#1A2521")]
    # auch außerhalb der geprüften Angaben keine andere Farbe
    assert set(re.findall(r"#[0-9A-Fa-f]{3,8}\b", mail["html"].replace(code, ""))) == {f for _, _, f in farben}
    assert "rgb" not in mail["html"]


# ---- AC-14: Wortlaute nur im Katalog -----------------------------------------------------------------------------

NEUE_SCHLUESSEL = ("mail.code.betreff", "mail.code.titel", "mail.code.code", "mail.code.hinweis",
                   "mail.code.nicht.titel", "mail.code.nicht.satz", "anmeldung.fehler.code", "anmeldung.fehler.zuviele")


def test_ac14_wortlaute_nur_im_katalog():
    paket = dienst.WEB.parent
    quellen = {name: (paket / name).read_text(encoding="utf-8") for name in ("anmeldung.py", "dienst.py")}
    for schluessel in NEUE_SCHLUESSEL:
        wort = texte_de.TEXTE[schluessel]
        # Platzhalter herausnehmen: auch „ist dein BuHa-Code“ oder „Dein Code:“ allein darf nicht im Code stehen.
        teile = [t.strip() for t in wort.split("{code}") if len(t.strip()) >= 8]
        for name, quelle in quellen.items():
            assert not [t for t in teile if t in quelle], (schluessel, name)



# ---- #14: strenge Prüfung von BUHA_SMTP_PORT und BUHA_BASIS ------------------------------------------------------

def _fehler_mit(buha, name, **werte):
    from belege import anmeldung

    buha.umgebung(8437, **werte)
    with pytest.raises(anmeldung.EinstellungsFehler) as fehler:
        anmeldung.einstellungen_aus_umgebung(8437)
    satz = str(fehler.value)
    assert name in satz and len(satz.replace(name, "").strip()) >= 10, (werte, satz)


def _gelesen(buha, **werte):
    from belege import anmeldung

    buha.umgebung(8437, **werte)
    return anmeldung.einstellungen_aus_umgebung(8437)


def test_ac3_smtp_port_ungueltig(buha):
    for wert in ("abc", "0", "65536", "  ", "-1", "587.0"):
        _fehler_mit(buha, "BUHA_SMTP_PORT", BUHA_SMTP_PORT=wert)


def test_ac3_smtp_port_gueltig(buha):
    assert _gelesen(buha, BUHA_SMTP_PORT="587").smtp[1] == 587
    assert _gelesen(buha, BUHA_SMTP_PORT="2525").smtp[1] == 2525
    assert _gelesen(buha, BUHA_SMTP_PORT=None).smtp[1] == 587  # Vorgabe


def test_ac3_belege_dienst_smtp_port_exit_2(buha, monkeypatch, capsys):
    aufrufe = []
    monkeypatch.setattr(dienst.web, "run_app", lambda app, **kw: aufrufe.append(kw))  # hängt nie, auch nicht in RED
    buha.umgebung(9103, BUHA_SMTP_PORT="abc")
    try:
        ergebnis = cli.main(["dienst", "--port", "9103"])
    except SystemExit as ende:
        ergebnis = ende.code
    except ValueError as ex:  # RED: heute bricht int() mit Traceback ab
        pytest.fail(f"Traceback statt Satz: {ex!r}")
    assert ergebnis == 2 and aufrufe == []
    fehler = capsys.readouterr().err
    assert "BUHA_SMTP_PORT" in fehler and "Traceback" not in fehler, fehler
    assert len(fehler.strip().splitlines()) == 1, fehler


def test_ac4_basis_kleingeschrieben_und_ohne_schraegstrich(buha):
    e = _gelesen(buha, BUHA_BASIS="HTTPS://Buha.Example/")
    assert e.basis == "https://buha.example" and e.cookie == "__Host-buha"
    assert _gelesen(buha, BUHA_BASIS="http://LOCALHOST:8437").basis == "http://localhost:8437"
    assert _gelesen(buha, BUHA_BASIS="https://buha.example").basis == "https://buha.example"


def test_ac4_basis_zwei_schraegstriche(buha):
    _fehler_mit(buha, "BUHA_BASIS", BUHA_BASIS="https://buha.example//")


def test_ac5_basis_ohne_host(buha):
    for basis in ("https://", "https://:8443"):
        _fehler_mit(buha, "BUHA_BASIS", BUHA_BASIS=basis)


def test_ac5_basis_port_ausserhalb(buha):
    for basis in ("https://buha.example:0", "https://buha.example:70000", "https://buha.example:abc",
                  "http://127.0.0.1:0"):
        _fehler_mit(buha, "BUHA_BASIS", BUHA_BASIS=basis)


def test_ac5_basis_mit_gueltigem_port(buha):
    assert _gelesen(buha, BUHA_BASIS="https://buha.example:8443").basis == "https://buha.example:8443"


def test_ac5_basis_kaputte_klammer(buha, monkeypatch, capsys):
    for basis in ("https://[::1", "https://[::1]:abc"):
        _fehler_mit(buha, "BUHA_BASIS", BUHA_BASIS=basis)
    monkeypatch.setattr(dienst.web, "run_app", lambda app, **kw: pytest.fail("darf nicht starten"))
    buha.umgebung(9104, BUHA_BASIS="https://[::1")
    try:
        ergebnis = cli.main(["dienst", "--port", "9104"])
    except SystemExit as ende:
        ergebnis = ende.code
    fehler = capsys.readouterr().err
    assert ergebnis == 2 and "BUHA_BASIS" in fehler and "Traceback" not in fehler, fehler


def test_ac5_basis_host_ungueltig(buha):
    for basis in ("https://buha .example", "https://buha.example:443:80", "https://buha_example", "https://[zz::1]"):
        _fehler_mit(buha, "BUHA_BASIS", BUHA_BASIS=basis)
    assert _gelesen(buha, BUHA_BASIS="https://[2001:DB8::1]:8443").basis == "https://[2001:db8::1]:8443"



# ---- #62: BUHA_NUR_LESEN streng ----------------------------------------------------------------------------------

def test_62_ac3_nur_lesen_ungueltig(buha):
    for wert in ("ja", "0", "true", " 1", "2"):
        _fehler_mit(buha, "BUHA_NUR_LESEN", BUHA_NUR_LESEN=wert)


def test_62_ac3_nur_lesen_gueltig(buha):
    assert _gelesen(buha, BUHA_NUR_LESEN="1").nur_lesen is True
    assert _gelesen(buha, BUHA_NUR_LESEN="").nur_lesen is False
    assert _gelesen(buha, BUHA_NUR_LESEN=None).nur_lesen is False  # Vorgabe


def test_62_ac3_belege_dienst_nur_lesen_exit_2(buha, monkeypatch, capsys):
    aufrufe = []
    monkeypatch.setattr(dienst.web, "run_app", lambda app, **kw: aufrufe.append(kw))  # startet nie, auch nicht in RED
    buha.umgebung(9103, BUHA_NUR_LESEN="ja")
    ergebnis = cli.main(["dienst", "--port", "9103"])
    assert ergebnis == 2 and aufrufe == []
    fehler = capsys.readouterr().err
    assert "BUHA_NUR_LESEN" in fehler and "Traceback" not in fehler, fehler
    assert len(fehler.strip().splitlines()) == 1, fehler
