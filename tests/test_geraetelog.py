"""#286 (PWA-25): Annahme der Zeilen vom Gerät unter POST /api/geraetelog, ohne Browser. Alle Daten sind erfunden."""
import json
import sqlite3

import pytest

from belege import dienst, geraetelog

GERAET = "beispiel-geraet-0001"
TAG = 86400


def zeile(s=1, t=1_900_000_000_000, k="anfrage", d=None):
    return {"s": s, "t": t, "k": k, "d": {"pfad": "/api/aufgaben", "dauer": 120, "ergebnis": 200} if d is None else d}


def koerper(*zeilen, geraet=GERAET):
    return {"geraet": geraet, "zeilen": list(zeilen) or [zeile()]}


@pytest.fixture
async def client(aiohttp_client, aiohttp_unused_port, buha):
    port = aiohttp_unused_port()
    c = await aiohttp_client(dienst.app_bauen(buha.einstellungen(port), jetzt=buha.uhr), server_kwargs={"port": port})
    c.basis, c.buha = f"http://127.0.0.1:{port}", buha
    return c


async def angemeldet(client):
    await client.buha.anmelden(client, client.basis)
    return client


def gespeichert(buha) -> list[tuple]:
    with sqlite3.connect(buha.daten / "anmeldung.sqlite") as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name = 'geraetelog'").fetchone():
            return []
        return db.execute("SELECT geraet, nr, zeit, art, daten FROM geraetelog ORDER BY geraet, nr").fetchall()


async def senden(client, daten, **kopf):
    kopf = {"Origin": client.basis, **kopf}
    return await client.post("/api/geraetelog", data=json.dumps(daten), headers={"Content-Type": "application/json", **kopf})


# ---- pruefen: feste Grenzen --------------------------------------------------------------------------------------

def test_286_pruefen_nimmt_gueltige_zeilen():
    assert geraetelog.pruefen(koerper(zeile(1, k="start", d={"fassung": None, "online": True, "installiert": False}),
                                      zeile(2, k="fehler", d={"meldung": "x" * 200, "ort": "app.js:12"}),
                                      zeile(3, k="stau", d={}), zeile(4, t=0, k="haengt",
                                                                    d={"pfad": "/api/aufgaben", "dauer": 5000})))
    assert geraetelog.pruefen(koerper(*[zeile(i) for i in range(1, 501)]))
    assert geraetelog.pruefen(koerper(geraet="a" * 8)) and geraetelog.pruefen(koerper(geraet="A-1" * 21 + "b"))
    for art in ("start", "sichtbar", "verborgen", "online", "offline", "anfrage", "haengt", "stau", "fehler", "ablehnung"):
        assert geraetelog.pruefen(koerper(zeile(k=art))), art


@pytest.mark.parametrize("daten", [
    None, [], "text", {}, {"geraet": GERAET}, {"zeilen": [zeile()]},
    koerper(geraet="kurz-7x"), koerper(geraet="a" * 65), koerper(geraet="beispiel geraet"), koerper(geraet="geraet_0001"),
    koerper(geraet=12345678), {"geraet": GERAET, "zeilen": []}, {"geraet": GERAET, "zeilen": zeile()},
    koerper(*[zeile(i) for i in range(1, 502)]),
    koerper(zeile(s=0)), koerper(zeile(s=-1)), koerper(zeile(s=1.5)), koerper(zeile(s="1")), koerper(zeile(s=True)),
    koerper(zeile(s=2 ** 63)), koerper(zeile(s=2 ** 70)), koerper(zeile(t=2 ** 63)),  # über der Grenze von SQLite
    koerper(zeile(d={"zahl": 2 ** 63})), koerper(zeile(d={"zahl": -2 ** 63 - 1})),
    koerper(zeile(t=-1)), koerper(zeile(t=1.5)), koerper(zeile(t=None)), koerper(zeile(t=False)),
    koerper(zeile(k="unbekannt")), koerper(zeile(k=None)),
    koerper(zeile(k=["start"])), koerper(zeile(k={"a": 1})), koerper(zeile(k=1)),  # unhashbar oder kein Text
    koerper(zeile(d={"meldung": "\ud800"})), koerper(zeile(d={"meldung": "Beispiel \udc00 Ende"})),  # allein stehendes Surrogat
    koerper(zeile(d={"me\ud800": 1})), koerper(geraet="beispiel-\ud800-geraet"),
    koerper(zeile(d=[])), koerper(zeile(d="text")), koerper(zeile(d={"pfad": {"tief": 1}})), koerper(zeile(d={"liste": [1]})),
    koerper(zeile(d={"meldung": "x" * 201})), koerper(zeile(d={"zahl": 1.5})), koerper(zeile(d={"Gross": 1})),
    koerper(zeile(d={"a" * 17: 1})), koerper(zeile(d={"mit-strich": 1})), koerper(zeile(d={"": 1})),
    koerper(zeile(d={c: 1 for c in "abcdefghi"})),
    koerper(zeile(d={"zahl": 10 ** 2500})),  # als JSON über 2000 Zeichen
    {"geraet": GERAET, "zeilen": [{"s": 1, "t": 0, "k": "start"}]},
    {"geraet": GERAET, "zeilen": [{**zeile(), "x": 1}]},
], ids=lambda d: str(d)[:60])
def test_286_pruefen_weist_ab(daten):
    assert not geraetelog.pruefen(daten)


# ---- AC-4: Annahme hinter Anmeldung und Herkunftsprüfung --------------------------------------------------------

async def test_286_ac4_ohne_sitzung_401_nichts_gespeichert(client):
    antwort = await senden(client, koerper())
    assert antwort.status == 401 and await antwort.json() == {"fehler": "anmeldung"}
    assert gespeichert(client.buha) == []


async def test_286_ac4_fremde_herkunft_403_auch_mit_sitzung(client):
    await angemeldet(client)
    for kopf in ({"Origin": "http://fremd.beispiel"}, {"Origin": "null"}):
        antwort = await senden(client, koerper(), **kopf)
        assert antwort.status == 403 and await antwort.json() == {"fehler": "herkunft"}
    antwort = await client.post("/api/geraetelog", json=koerper())  # ohne Origin
    assert antwort.status == 403
    assert gespeichert(client.buha) == []


@pytest.mark.parametrize("daten", [
    koerper(zeile(k="unbekannt")), koerper(zeile(d={"pfad": {"tief": "/api/aufgaben"}})),
    koerper(zeile(d={"meldung": "x" * 201})), koerper(*[zeile(i) for i in range(1, 502)]), koerper(geraet="kurz"),
    koerper(zeile(1), zeile(2, k="unbekannt")),  # eine schlechte Zeile: das ganze Paket nicht
], ids=["art", "verschachtelt", "zu-lang", "501-zeilen", "geraet", "eine-schlechte"])
async def test_286_ac4_koerper_ausserhalb_der_grenzen_400(client, daten):
    await angemeldet(client)
    antwort = await senden(client, daten)
    assert antwort.status == 400 and await antwort.json() == {"fehler": "geraetelog"}
    assert gespeichert(client.buha) == []


def test_286_pruefen_nimmt_zahlen_bis_zur_grenze_von_sqlite():
    assert geraetelog.pruefen(koerper(zeile(s=2 ** 63 - 1, t=2 ** 63 - 1, d={"zahl": 2 ** 63 - 1, "klein": -2 ** 63})))


async def test_286_ac4_zu_grosse_zahl_400_statt_500(client):
    await angemeldet(client)
    for daten in (koerper(zeile(s=2 ** 70)), koerper(zeile(t=2 ** 63)), koerper(zeile(d={"zahl": 2 ** 63}))):
        antwort = await senden(client, daten)
        assert antwort.status == 400 and await antwort.json() == {"fehler": "geraetelog"}
    assert gespeichert(client.buha) == []


async def test_286_ac4_unspeicherbarer_koerper_400_statt_500(client):
    await angemeldet(client)
    for roh in ('{"geraet": "%s", "zeilen": [{"s": 1, "t": 1, "k": "fehler", "d": {"meldung": "\\ud800"}}]}' % GERAET,
                '{"geraet": "%s", "zeilen": [{"s": 1, "t": 1, "k": ["x"], "d": {}}]}' % GERAET,
                '{"geraet": "%s", "zeilen": [{"s": 1, "t": 1, "k": {"a": 1}, "d": {}}]}' % GERAET):
        antwort = await client.post("/api/geraetelog", data=roh,
                                    headers={"Origin": client.basis, "Content-Type": "application/json"})
        assert antwort.status == 400 and await antwort.json() == {"fehler": "geraetelog"}, roh
    assert gespeichert(client.buha) == []


async def test_286_ac4_unlesbarer_koerper_400(client):
    await angemeldet(client)
    for roh in (b"{kein json", b"\xff\xfe", b""):
        antwort = await client.post("/api/geraetelog", data=roh,
                                    headers={"Origin": client.basis, "Content-Type": "application/json"})
        assert antwort.status == 400 and await antwort.json() == {"fehler": "geraetelog"}
    assert gespeichert(client.buha) == []


async def test_286_ac4_gueltig_200_doppelt_einmal_und_60_tage(client):
    await angemeldet(client)
    erste = koerper(zeile(1, k="start", d={"online": True}), zeile(2))
    antwort = await senden(client, erste)
    assert antwort.status == 200 and await antwort.json() == {"ok": True}
    assert antwort.headers["Cache-Control"] == "no-store"
    assert (await senden(client, erste)).status == 200  # dieselben Zeilen noch einmal: stehen einmal da
    assert (await senden(client, koerper(zeile(2), zeile(3, k="stau", d={})))).status == 200
    zeilen = gespeichert(client.buha)
    assert [(g, n, a) for g, n, _, a, _ in zeilen] == [(GERAET, 1, "start"), (GERAET, 2, "anfrage"), (GERAET, 3, "stau")]
    assert json.loads(zeilen[1][4]) == {"pfad": "/api/aufgaben", "dauer": 120, "ergebnis": 200}
    assert zeilen[0][2] == 1_900_000_000_000
    # 59 Tage später: alles bleibt; 61 Tage nach dem ersten Empfang ist es beim nächsten Speichern weg
    client.buha.uhr.vor(59 * TAG)
    assert (await senden(client, koerper(zeile(1), geraet="anderes-geraet"))).status == 200
    assert len(gespeichert(client.buha)) == 4
    client.buha.uhr.vor(2 * TAG)
    assert (await senden(client, koerper(zeile(9), geraet="drittes-geraet"))).status == 200
    assert [(g, n) for g, n, *_ in gespeichert(client.buha)] == [("anderes-geraet", 1), ("drittes-geraet", 9)]


def test_286_speichern_in_einem_zug(tmp_path):
    db = sqlite3.connect(tmp_path / "anmeldung.sqlite", isolation_level=None)
    geraetelog.anlegen(db)
    geraetelog.speichern(db, GERAET, [zeile(1), zeile(1), zeile(2)], 1000.0)
    assert db.execute("SELECT nr, empfangen FROM geraetelog ORDER BY nr").fetchall() == [(1, 1000.0), (2, 1000.0)]
    assert not db.in_transaction
