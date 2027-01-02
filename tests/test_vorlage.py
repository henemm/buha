"""Merkliste über die Befehlszeile: vorlegen, erinnern, entscheiden."""

import json

import pytest

from belege import cli, erkennung
from test_gmail import FakeGmail, b64, nachricht

SCAN, RECHNUNG, SCAN2 = b"%PDF-1.7 S", b"%PDF-1.7 R", b"%PDF-1.7 T"
TEXTE = {SCAN: "", SCAN2: "", RECHNUNG: "Lieferant AG Musterweg 1, 12345 Musterstadt Rechnungsnummer: 4711 Summe 119,00 €"}


def mail(name, daten):
    return nachricht(name, [{"partId": "1", "mimeType": "application/pdf", "filename": name,
                             "body": {"data": b64(daten)}}])


@pytest.fixture
def umgebung(tmp_path, monkeypatch, capsys):
    (tmp_path / "config.toml").write_text(
        '[archiv]\ntyp = "lokal"\npfad = "archiv"\n[index]\npfad = "m.jsonl"\nzustand = "z.json"\n', encoding="utf-8")
    service = FakeGmail({"m1": mail("scan.pdf", SCAN), "m2": mail("re.pdf", RECHNUNG)}, {})
    monkeypatch.setattr(cli.gmail, "verbinde", lambda *a, **k: service)
    monkeypatch.setattr(erkennung, "pdf_text", TEXTE.__getitem__)

    def belege(*args):
        rc = cli.main(["--config", str(tmp_path / "config.toml"), *args])
        return rc, capsys.readouterr()

    belege.service = service
    belege.zustand = lambda: json.loads((tmp_path / "z.json").read_text(encoding="utf-8"))
    belege.archiviert = lambda: len(list((tmp_path / "archiv").glob("dokumente/*")))
    belege.kurz = lambda daten: cli.kern.sha256(daten)[:12]
    belege.pfad = tmp_path / "z.json"
    return belege


def test_offene_erscheinen_auch_ohne_erneuten_fund(umgebung):
    umgebung("gmail")
    umgebung.service.nachrichten.clear()
    _, aus = umgebung("gmail")
    assert "1 Anhänge offen" in aus.out and umgebung.kurz(SCAN) in aus.out and "scan.pdf" in aus.out


def test_weglassen_gilt_auch_fuer_erkannte_belege(umgebung):
    _, aus = umgebung("gmail", "--trocken")
    assert "1 Anhänge würden archiviert" in aus.out and "gmail_letzter_lauf" not in umgebung.zustand()
    rc, aus = umgebung("entscheiden", "--weglassen", umgebung.kurz(SCAN), umgebung.kurz(RECHNUNG))
    assert rc == 0 and "offen" not in aus.out
    _, aus = umgebung("gmail")
    assert "0 neu archiviert" in aus.out and "offen" not in aus.out and umgebung.archiviert() == 0
    # Umkehrbar, solange die Mail da ist
    assert umgebung("entscheiden", "--nimm", umgebung.kurz(RECHNUNG))[0] == 0
    assert umgebung.archiviert() == 1


def test_nimm_archiviert_und_schliesst_ab(umgebung):
    umgebung("gmail")
    rc, aus = umgebung("entscheiden", "--nimm", umgebung.kurz(SCAN))
    assert rc == 0 and "scan.pdf" in aus.out and umgebung.archiviert() == 2
    assert umgebung.zustand()["anhaenge"] == {}


def test_nimm_ohne_mail_bleibt_offen(umgebung):
    umgebung("gmail")
    umgebung.service.nachrichten["m1"] = mail("anders.pdf", SCAN2)
    rc, aus = umgebung("entscheiden", "--nimm", umgebung.kurz(SCAN))
    assert rc == 1 and "nicht mehr gefunden" in aus.err and "1 Anhänge offen" in aus.out


@pytest.mark.parametrize("args", [
    ["--weglassen", "abc"], ["--weglassen", "ffffffffffff"],
    ["--weglassen", "{scan}", "--nimm", "{scan}"], ["--weglassen", "{scan}", "ffffffffffff"],
])
def test_fehleingabe_aendert_nichts(umgebung, args):
    umgebung("gmail")
    vorher = umgebung.zustand()
    rc, aus = umgebung("entscheiden", *[a.format(scan=umgebung.kurz(SCAN)) for a in args])
    assert rc == 2 and "Nichts geändert" in aus.err and umgebung.zustand() == vorher


def test_probelauf_eintrag_verschwindet_nach_echtem_lauf(umgebung):
    umgebung("gmail", "--trocken")
    umgebung("gmail")
    assert [a["dateiname"] for a in umgebung.zustand()["anhaenge"].values()] == ["scan.pdf"]


def test_neue_regel_raeumt_offene_auf(umgebung, monkeypatch):
    umgebung("gmail")
    monkeypatch.setitem(TEXTE, SCAN, "Ein lesbarer Brief ohne jedes Merkmal, das für die Buchhaltung zählt.")
    umgebung("gmail")
    assert umgebung.zustand()["anhaenge"] == {}


def test_13_zurueck_hebt_weglassen_auf():
    from belege import vorlage

    zustand = {"anhaenge": {"a" * 64: {"stand": vorlage.OFFEN, "grund": "Scan ohne lesbaren Text", "dateiname": "scan.pdf",
                                       "datum": "2026-12-18", "von": None, "betreff": "Scan", "mail_id": "m1", "teil_id": "1"}}}
    vorlage.lasse_weg(zustand, "a" * 64)
    assert "entschieden_am" in zustand["anhaenge"]["a" * 64]
    vorlage.zurueck(zustand, "a" * 64)
    eintrag = zustand["anhaenge"]["a" * 64]
    assert eintrag["stand"] == vorlage.OFFEN and "entschieden_am" not in eintrag
    assert vorlage.mit_stand(zustand, vorlage.OFFEN) == {"a" * 64: eintrag}



# ==== #163: Relevanzprüfung durch Claude (docs/specs/eingang/unklare-anhaenge-relevanz.md), AC-6 und AC-11 ==========
# `claude -p` ist immer eine Attrappe (conftest.FakeClaude).

def test_relevanz_ac6_zurueckgeholt_wird_nie_wieder_gefragt(umgebung, monkeypatch):
    from conftest import GRUSS_BEGRUENDUNG, FakeClaude, claude_antwort

    from belege import relevanz, vorlage

    claude = FakeClaude(claude_antwort("sicher_irrelevant", GRUSS_BEGRUENDUNG))
    monkeypatch.setattr(relevanz, "rufe", claude)
    h = cli.kern.sha256(SCAN)
    assert umgebung("gmail")[0] == 0  # ohne [relevanz] in config.toml: die Stufe ist an
    e = umgebung.zustand()["anhaenge"][h]
    assert (e["stand"], e["automatisch"], e["modell_grund"]) == (vorlage.WEGLASSEN, True, GRUSS_BEGRUENDUNG)
    assert len(claude.aufrufe) == 1 and umgebung.archiviert() == 1  # nur die erkannte Rechnung

    zustand = umgebung.zustand()  # der Mensch holt den Anhang zurück (Web-App, Konnektor)
    vorlage.zurueck(zustand, h)
    cli.kern.speichere_zustand(umgebung.pfad, zustand)

    assert umgebung("relevanz")[0] == 0
    assert umgebung("gmail")[0] == 0
    assert len(claude.aufrufe) == 1  # keiner der beiden fragt erneut
    e = umgebung.zustand()["anhaenge"][h]
    assert e["stand"] == vorlage.OFFEN and e["relevanz_geprueft"]


def test_relevanz_ac11_automatisch_weggelassen_zurueckholen_marke_bleibt(tmp_path):
    from conftest import GRUSS_BEGRUENDUNG, GRUSS_JPG

    from belege import relevanz, vorlage
    from belege.archiv import LokalesArchiv
    from belege.eingang.gmail import Bericht, Fund

    fund = Fund("m1", "1", "IMG_1.jpg", GRUSS_JPG, "2026-12-24T09:00:00+00:00",
                {"von": "Tante Erna <erna@familie.example>", "betreff": "Weihnachtsgrüße", "datum": None,
                 "message_id": None}, False)
    h = cli.kern.sha256(GRUSS_JPG)
    bericht = Bericht(unklar=[(fund, "Bild, Text nicht lesbar")],
                      relevanz={h: relevanz.Urteil(relevanz.SICHER_IRRELEVANT, GRUSS_BEGRUENDUNG, True)})
    archiv, zustand = LokalesArchiv(tmp_path / "archiv"), {}
    vorlage.aktualisiere(zustand, bericht, archiv)
    e = zustand["anhaenge"][h]
    assert (e["stand"], e["automatisch"], e["modell_grund"]) == (vorlage.WEGLASSEN, True, GRUSS_BEGRUENDUNG)
    assert e["entschieden_am"] and e["relevanz_geprueft"] and e["grund"] == "Bild, Text nicht lesbar"
    assert vorlage.mit_stand(zustand, vorlage.OFFEN) == {} and list(archiv.liste("")) == []

    vorlage.zurueck(zustand, h)
    e = zustand["anhaenge"][h]
    assert e["stand"] == vorlage.OFFEN and "entschieden_am" not in e and e["relevanz_geprueft"]  # die Marke bleibt
    vorlage.aktualisiere(zustand, bericht, archiv)  # dasselbe Urteil noch einmal: der Zurückgeholte bleibt offen
    assert zustand["anhaenge"][h]["stand"] == vorlage.OFFEN


def test_relevanz_f001_von_hand_weggelassen_zurueckgeholt_fragt_nie(umgebung, monkeypatch):
    """Adversary F001: Was der Mensch selbst weggelassen und wieder zurückgeholt hat, beurteilt das Modell nie."""
    from conftest import GRUSS_BEGRUENDUNG, FakeClaude, claude_antwort

    from belege import relevanz, vorlage

    h = cli.kern.sha256(SCAN)
    assert umgebung("gmail")[0] == 0  # Modell nicht erreichbar (conftest): offen, ohne Marke
    assert "relevanz_geprueft" not in umgebung.zustand()["anhaenge"][h]
    assert umgebung("entscheiden", "--weglassen", umgebung.kurz(SCAN))[0] == 0  # der Mensch lässt weg
    zustand = umgebung.zustand()
    vorlage.zurueck(zustand, h)  # und holt zurück (Web-App, Konnektor)
    cli.kern.speichere_zustand(umgebung.pfad, zustand)

    e = umgebung.zustand()["anhaenge"][h]
    assert e["stand"] == vorlage.OFFEN and e["relevanz_geprueft"]
    vorlage.uebernimm(e, relevanz.Urteil(relevanz.SICHER_IRRELEVANT, GRUSS_BEGRUENDUNG, True))
    assert e["stand"] == vorlage.OFFEN and not e.get("automatisch")

    claude = FakeClaude(claude_antwort("sicher_irrelevant", GRUSS_BEGRUENDUNG))
    monkeypatch.setattr(relevanz, "rufe", claude)
    assert umgebung("relevanz")[0] == 0
    assert umgebung("gmail")[0] == 0
    assert umgebung("relevanz")[0] == 0
    # #359: einmal gefragt, nur für die Kurzfassung; das Urteil „sicher_irrelevant“ wirkt nicht
    assert len(claude.aufrufe) == 1
    e = umgebung.zustand()["anhaenge"][h]
    assert e["stand"] == vorlage.OFFEN and e["relevanz_geprueft"] and not e.get("automatisch") and e["kurzfassung_am"]


# ==== #167: Angaben offener Anhänge (AC-1) ==========================================================================

TEXT_167 = ("Beispiel Lieferant AG\nMusterweg 1, 12345 Musterstadt\nRechnung\nRechnungsnummer: RE-4711\n"
            "Rechnungsdatum: 03.12.2026\nSumme brutto 119,00 EUR")
LESBAR_167, UNLESBAR_167 = b"%PDF-1.7 lesbar167", b"%PDF-1.7 unlesbar167"


def fund_167(daten, name="rechnung.pdf"):
    from belege.eingang.gmail import Fund

    return Fund("m167", "1", name, daten, "2026-12-04T09:00:00+00:00",
                {"von": "Beispiel Lieferant AG <rechnung@lieferant.beispiel>", "betreff": "Ihre Rechnung", "datum": None,
                 "message_id": None}, False)


@pytest.fixture
def lesen_167(monkeypatch):
    monkeypatch.setattr(erkennung, "pdf_text", {LESBAR_167: TEXT_167, UNLESBAR_167: ""}.__getitem__)
    monkeypatch.setattr(erkennung, "ocr_text", lambda *a, **k: "")


def test_167_ac1_offener_anhang_traegt_angaben_betrag_in_cent_datum_aussteller_nummer(tmp_path, lesen_167):
    # GIVEN ein offener Anhang mit lesbarer erfundener Rechnung
    from belege import auslesen, vorlage
    from belege.archiv import LokalesArchiv
    from belege.eingang.gmail import Bericht

    fund, regeln = fund_167(LESBAR_167), erkennung.Regeln()
    zustand, h = {}, cli.kern.sha256(LESBAR_167)
    # WHEN der Lauf ihn merkt
    vorlage.aktualisiere(zustand, Bericht(unklar=[(fund, "Scan ohne lesbaren Text")]), LokalesArchiv(tmp_path / "archiv"), regeln)
    # THEN trägt der Eintrag die Angaben
    gelesen = auslesen.lies(LESBAR_167, "rechnung.pdf", regeln)
    angaben = zustand["anhaenge"][h]["angaben"]
    assert angaben == {"betrag": 11900, "datum": "2026-12-03", "aussteller": gelesen.aussteller, "nummer": "RE-4711"}
    assert angaben["aussteller"].startswith("Beispiel Lieferant AG")
    assert zustand["anhaenge"][h]["stand"] == vorlage.OFFEN


def test_167_ac1_unlesbare_datei_hat_keine_angaben_und_der_lauf_geht_weiter(tmp_path, lesen_167):
    from belege import vorlage
    from belege.archiv import LokalesArchiv
    from belege.eingang.gmail import Bericht

    fund = fund_167(UNLESBAR_167, "scan.pdf")
    zustand = {}
    vorlage.aktualisiere(zustand, Bericht(unklar=[(fund, "Scan ohne lesbaren Text")]), LokalesArchiv(tmp_path / "archiv"),
                         erkennung.Regeln())
    e = zustand["anhaenge"][cli.kern.sha256(UNLESBAR_167)]
    assert e["stand"] == vorlage.OFFEN and "angaben" not in e


def test_167_ac1_beim_wiederfinden_bekommt_ein_eintrag_ohne_angaben_sie_nachtraeglich(tmp_path, lesen_167):
    # GIVEN ein schon offener Eintrag ohne `angaben` (aus der Zeit vor #167)
    from belege import vorlage
    from belege.archiv import LokalesArchiv
    from belege.eingang.gmail import Bericht

    fund, h = fund_167(LESBAR_167), cli.kern.sha256(LESBAR_167)
    zustand = {"anhaenge": {h: {"stand": "offen", "grund": "alt", "dateiname": "rechnung.pdf", "datum": "2026-12-04",
                                "von": "x", "betreff": "y", "mail_id": "m167", "teil_id": "1"}}}
    # WHEN der Lauf ihn wiederfindet
    vorlage.aktualisiere(zustand, Bericht(unklar=[(fund, "Scan ohne lesbaren Text")]), LokalesArchiv(tmp_path / "archiv"),
                         erkennung.Regeln())
    # THEN trägt er jetzt Angaben; die übrigen Felder bleiben, der Grund ist der aktuelle (#235)
    e = zustand["anhaenge"][h]
    assert e["angaben"]["betrag"] == 11900 and e["angaben"]["nummer"] == "RE-4711"
    assert e["grund"] == "Scan ohne lesbaren Text" and e["dateiname"] == "rechnung.pdf" and e["von"] == "x"


def test_167_ac1_lauf_uebergibt_die_regeln_an_die_merkliste(umgebung, monkeypatch):
    # GIVEN der tägliche Lauf (befehl gmail)
    from belege import vorlage

    gesehen = []
    echt = vorlage.aktualisiere
    monkeypatch.setattr(vorlage, "aktualisiere", lambda *a, **k: gesehen.append((a, k)) or echt(*a, **k))
    # WHEN er läuft
    assert umgebung("gmail")[0] == 0
    # THEN bekommt `vorlage.aktualisiere` die Regeln der Konfiguration als vierten Wert
    (a, k), = gesehen
    regeln = a[3] if len(a) > 3 else k.get("regeln")
    assert isinstance(regeln, erkennung.Regeln)


def test_207_ac1_weglassen_mit_grund_und_zurueckholen_entfernt_ihn():
    from belege import vorlage

    # GIVEN zwei offene Anhänge
    zustand = {"anhaenge": {h: {"stand": "offen", "grund": "unklar", "dateiname": h, "datum": "2026-12-04", "von": "x",
                                "betreff": "y", "mail_id": "m", "teil_id": "1"} for h in ("a", "b")}}
    a, b = zustand["anhaenge"]["a"], zustand["anhaenge"]["b"]
    # WHEN einer mit Grund, der andere wie über den Knopf weggelassen wird
    vorlage.lasse_weg(zustand, "a", "Privates Foto")
    vorlage.lasse_weg(zustand, "b")
    # THEN trägt nur der erste `weglass_grund`; `modell_grund` bleibt dem automatischen Weglassen vorbehalten
    assert a["stand"] == b["stand"] == vorlage.WEGLASSEN and a["entschieden_am"]
    assert a["weglass_grund"] == "Privates Foto" and a["grund"] == "unklar"
    assert "modell_grund" not in a and "automatisch" not in a and "weglass_grund" not in b
    # WHEN zurückgeholt THEN offen und ohne Grund
    vorlage.zurueck(zustand, "a")
    assert a["stand"] == vorlage.OFFEN and "weglass_grund" not in a and "entschieden_am" not in a


# ==== #235: offene Einträge übernehmen den aktuellen Grund (docs/specs/fast/rechnung-per-link-laden.md) ==========

def test_235_ac9_offener_eintrag_traegt_den_neuen_grund_weggelassener_bleibt(tmp_path):
    from belege import vorlage
    from belege.archiv import LokalesArchiv
    from belege.eingang.gmail import Bericht

    offen, weg = fund_167(b"Mail offen 235", "Mail_a.eml"), fund_167(b"Mail weg 235", "Mail_b.eml")
    h_offen, h_weg = cli.kern.sha256(offen.daten), cli.kern.sha256(weg.daten)
    alt = {"grund": "Rechnung per Link, nicht geladen", "dateiname": "Mail.eml", "datum": "2026-12-04", "von": "x",
           "betreff": "y", "mail_id": "m167", "teil_id": "mail"}
    zustand = {"anhaenge": {h_offen: {"stand": "offen", **alt},
                            h_weg: {"stand": "weglassen", "entschieden_am": "2026-12-05T10:00:00+00:00", **alt}}}
    vorher_weg = dict(zustand["anhaenge"][h_weg])
    bericht = Bericht(unklar=[(offen, "Rechnung nur im Kundenportal"), (weg, "Rechnung nur im Kundenportal")])
    vorlage.aktualisiere(zustand, bericht, LokalesArchiv(tmp_path / "archiv"))
    assert zustand["anhaenge"][h_offen]["grund"] == "Rechnung nur im Kundenportal"
    assert zustand["anhaenge"][h_offen]["stand"] == "offen"
    assert zustand["anhaenge"][h_weg] == vorher_weg


# ==== #260: Firmenpostfach-Anhänge archivieren (docs/specs/fast/firmenpostfach-aufgaben.md) =========================



class _KeinGmail:
    """Gmail darf für `imap:`-Kennungen nicht gefragt werden."""

    def __getattr__(self, name):
        raise AssertionError("Gmail gefragt")


def _imap_merkliste():
    from types import SimpleNamespace

    from test_imap import BENUTZER, PASSWORT, RECHNUNG_PDF, UV, Firmenpostfach, rechnung_mail

    server = Firmenpostfach()
    uid = server.lege_ab("INBOX", rechnung_mail())
    h = cli.kern.sha256(RECHNUNG_PDF)
    zustand = {"anhaenge": {h: {"stand": "offen", "grund": "Belegmerkmal ohne Betrag", "dateiname": "ERF-255.pdf",
                                "datum": "2026-12-22", "von": "x", "betreff": "y", "mail_id": f"imap:INBOX:{UV}:{uid}",
                                "teil_id": "2"}}}

    def postfach():
        conn = server.fabrik()
        conn.login(BENUTZER, PASSWORT)
        return conn
    postfach.konfig = SimpleNamespace(ordner=["INBOX"])  # wie imap.Bedarf (#514)
    return server, zustand, h, postfach


def test_260_ac1_archiviere_holt_imap_anhang_aus_dem_firmenpostfach(tmp_path):
    from belege import manifest, vorlage
    from belege.archiv import LokalesArchiv, dokument_schluessel
    from test_imap import RECHNUNG_PDF

    server, zustand, h, postfach = _imap_merkliste()
    archiv = LokalesArchiv(tmp_path / "archiv")
    bericht = vorlage.archiviere(zustand, h, _KeinGmail(), archiv, tmp_path / "m.jsonl", postfach)
    assert bericht is not None and bericht.neu
    assert archiv.lese(dokument_schluessel(h)) == RECHNUNG_PDF
    (e,) = manifest.lese_index(tmp_path / "m.jsonl")
    assert e.quelle == "imap" and e.sha256 == h
    assert h not in zustand["anhaenge"]
    assert server.verbindungen


def test_260_ac2_archiviere_ohne_postfach_meldet_fehler_und_laesst_offen(tmp_path):
    from belege import vorlage
    from belege.archiv import LokalesArchiv
    from belege.eingang import imap

    _, zustand, h, _ = _imap_merkliste()
    with pytest.raises(imap.Fehler, match="nicht eingerichtet"):
        vorlage.archiviere(zustand, h, _KeinGmail(), LokalesArchiv(tmp_path / "archiv"), tmp_path / "m.jsonl")
    assert zustand["anhaenge"][h]["stand"] == "offen"
    assert not (tmp_path / "archiv").exists() or not list((tmp_path / "archiv").rglob("*.*"))
    assert not (tmp_path / "m.jsonl").exists()


# ==== #253: hochgeladene Dateien in der Merkliste (docs/specs/fast/beleg-ablegen.md) ===============================

HOCH_253 = b"%PDF-1.7 erfundene Rechnung 253"


def test_253_merke_hochgeladen_neu_offen_mit_datei_schon_offen_bleibt_weggelassen_wieder_offen(tmp_path):
    from belege import vorlage

    ordner, zustand = tmp_path / "hochgeladen", {"anhaenge": {}}
    h = vorlage.merke_hochgeladen(zustand, ordner, HOCH_253, "rechnung.pdf", "beleg", "2026-12-27")
    assert h == cli.kern.sha256(HOCH_253) and (ordner / h).read_bytes() == HOCH_253
    assert [p.name for p in ordner.iterdir()] == [h]
    e = zustand["anhaenge"][h]
    assert {k: e[k] for k in ("stand", "grund", "dateiname", "datum", "von", "betreff", "mail_id", "teil_id")} == {
        "stand": "offen", "grund": "beleg", "dateiname": "rechnung.pdf", "datum": "2026-12-27", "von": "BuHa",
        "betreff": "in BuHa gegeben", "mail_id": "hochgeladen:" + h, "teil_id": "hochgeladen"}
    assert e["relevanz_geprueft"]
    vorher = dict(e)
    vorlage.merke_hochgeladen(zustand, ordner, HOCH_253, "anders.pdf", "unklar", "2026-12-28")
    assert zustand["anhaenge"] == {h: vorher}
    vorlage.lasse_weg(zustand, h)
    vorlage.merke_hochgeladen(zustand, ordner, HOCH_253, "rechnung.pdf", "beleg", "2026-12-28")
    assert list(zustand["anhaenge"]) == [h] and zustand["anhaenge"][h]["stand"] == "offen"
    assert "entschieden_am" not in zustand["anhaenge"][h]


def test_253_hole_datei_aus_dem_ordner_ohne_gmail_falsche_pruefsumme_none(tmp_path):
    from belege import vorlage

    ordner, zustand = tmp_path / "hochgeladen", {"anhaenge": {}}
    h = vorlage.merke_hochgeladen(zustand, ordner, HOCH_253, "rechnung.pdf", "beleg", "2026-12-27")
    eintrag = zustand["anhaenge"][h]
    fund = vorlage.hole_datei(eintrag, h, None, ordner)  # kein Gmail-Dienst: er wird nie gebraucht
    assert fund.daten == HOCH_253 and fund.dateiname == "rechnung.pdf" and fund.quelle == "hochgeladen"
    (ordner / h).write_bytes(b"%PDF-1.7 anders")
    assert vorlage.hole_datei(eintrag, h, None, ordner) is None
    (ordner / h).unlink()
    assert vorlage.hole_datei(eintrag, h, None, ordner) is None


def test_253_hole_datei_mail_anhang_weiter_aus_gmail(tmp_path):
    from belege import vorlage

    service = FakeGmail({"m1": mail("scan.pdf", SCAN)}, {})
    h = cli.kern.sha256(SCAN)
    eintrag = {"stand": "offen", "mail_id": "m1", "teil_id": "1", "dateiname": "scan.pdf"}
    assert vorlage.hole_datei(eintrag, h, service, tmp_path / "hochgeladen").daten == SCAN


def test_253_archiviere_hochgeladen_ins_archiv_eintrag_und_kopie_weg(tmp_path):
    from belege import vorlage
    from belege.archiv import LokalesArchiv, dokument_schluessel

    ordner, zustand = tmp_path / "hochgeladen", {"anhaenge": {}}
    h = vorlage.merke_hochgeladen(zustand, ordner, HOCH_253, "rechnung.pdf", "beleg", "2026-12-27")
    archiv = LokalesArchiv(tmp_path / "archiv")
    bericht = vorlage.archiviere(zustand, h, None, archiv, tmp_path / "m.jsonl", ordner=ordner)
    assert bericht is not None and [e.sha256 for e in bericht.neu] == [h]
    assert archiv.lese(dokument_schluessel(h)) == HOCH_253 and bericht.neu[0].quelle == "hochgeladen"
    assert zustand["anhaenge"] == {} and not (ordner / h).exists()


def test_253_archiviere_hochgeladen_ohne_datei_bleibt_offen(tmp_path):
    from belege import vorlage
    from belege.archiv import LokalesArchiv

    ordner, zustand = tmp_path / "hochgeladen", {"anhaenge": {}}
    h = vorlage.merke_hochgeladen(zustand, ordner, HOCH_253, "rechnung.pdf", "beleg", "2026-12-27")
    (ordner / h).unlink()
    assert vorlage.archiviere(zustand, h, None, LokalesArchiv(tmp_path / "archiv"), None, ordner=ordner) is None
    assert zustand["anhaenge"][h]["stand"] == "offen"


def test_253_entscheiden_nimm_archiviert_hochgeladen_aus_dem_ordner(umgebung, tmp_path):
    from belege import vorlage
    from belege.eingang import kern

    zustand = {"anhaenge": {}}
    h = vorlage.merke_hochgeladen(zustand, tmp_path / "hochgeladen", HOCH_253, "rechnung.pdf", "beleg", "2026-12-27")
    kern.speichere_zustand(umgebung.pfad, zustand)
    rc, aus = umgebung("entscheiden", "--nimm", h[:12])
    assert rc == 0, aus.err
    assert umgebung.archiviert() == 1 and h not in umgebung.zustand()["anhaenge"]
    assert not (tmp_path / "hochgeladen" / h).exists()


def test_253_relevanz_messen_laesst_hochgeladene_aus(umgebung, tmp_path, monkeypatch):
    from belege import vorlage
    from belege.eingang import kern

    zustand = {"anhaenge": {}}
    h = vorlage.merke_hochgeladen(zustand, tmp_path / "hochgeladen", HOCH_253, "rechnung.pdf", "beleg", "2026-12-27")
    vorlage.lasse_weg(zustand, h)
    kern.speichere_zustand(umgebung.pfad, zustand)
    gefragt = []
    monkeypatch.setattr(cli.gmail, "hole", lambda service, mail_id, pruefsumme: gefragt.append(mail_id))
    rc, aus = umgebung("relevanz", "--messen")
    assert rc == 0, aus.err
    assert gefragt == [] and "Gruppe b (vom Menschen weggelassen, bekannt irrelevant): 0 vorgelegt" in aus.out


# ==== #249: Link-Fall nur mit der Rechnung aus dem Link archivieren (docs/specs/fast/link-fall-zuordnen.md) ==========

def _link_fall_249(text=None, betreff="Ihre Quittung"):
    """Postfach-Attrappe mit einer erfundenen Mail ohne Anhang (m1) und ihr offener Eintrag in der Merkliste."""
    from conftest import TEXT_249
    from test_gmail import postfach_154

    service = postfach_154(m1=(betreff, text or TEXT_249))
    h = cli.kern.sha256(service.rohmails["m1"])
    zustand = {"anhaenge": {h: {"stand": "offen", "grund": erkennung.PER_LINK, "dateiname": "Mail.eml",
                                "datum": "2027-01-01", "von": "x", "betreff": betreff, "mail_id": "m1",
                                "teil_id": "mail"}}}
    return service, zustand, h


def test_249_ac1_link_fall_kommt_mit_der_rechnung_ins_archiv(tmp_path):
    from conftest import LINK_249, RECHNUNG_249, abruf_249, text_pdf

    from belege import vorlage
    from belege.archiv import LokalesArchiv, dokument_schluessel

    service, zustand, h = _link_fall_249()
    rechnung, archiv = text_pdf(RECHNUNG_249), LokalesArchiv(tmp_path / "archiv")
    abruf = abruf_249(rechnung)
    b = vorlage.archiviere(zustand, h, service, archiv, tmp_path / "m.jsonl", linkabruf=abruf)
    assert [e.quell_id for e in b.neu] == ["m1/link", "m1/mail"]  # erst die Datei, dann die Mail
    assert b.neu[0].dateiname == "Link_2027-01-01_Ihre_Quittung.pdf" and b.neu[1].sha256 == h
    assert archiv.lese(dokument_schluessel(b.neu[0].sha256)) == rechnung
    assert zustand["anhaenge"] == {} and abruf.aufrufe == [LINK_249]


def test_249_ac4_nicht_ladbar_linkfehler_nichts_archiviert_bleibt_offen(tmp_path):
    from conftest import abruf_249

    from belege import vorlage
    from belege.archiv import LokalesArchiv

    service, zustand, h = _link_fall_249()
    archiv, vorher = LokalesArchiv(tmp_path / "archiv"), json.dumps(zustand)
    with pytest.raises(vorlage.LinkFehler) as fehler:
        vorlage.archiviere(zustand, h, service, archiv, tmp_path / "m.jsonl", linkabruf=abruf_249())
    assert fehler.value.grund == "Rechnung nur im Kundenportal"
    assert list(archiv.liste("")) == [] and json.dumps(zustand) == vorher


def test_249_ac7_mail_mit_betrag_und_nummer_allein_archiviert(tmp_path):
    from conftest import LINK_249, abruf_249

    from belege import vorlage
    from belege.archiv import LokalesArchiv

    text = f"Guten Tag,\nRechnungsnummer: RE-249\nSumme 119,00 EUR\nAls PDF: {LINK_249}\n"
    service, zustand, h = _link_fall_249(text)
    abruf = abruf_249()
    b = vorlage.archiviere(zustand, h, service, LokalesArchiv(tmp_path / "archiv"), tmp_path / "m.jsonl", linkabruf=abruf)
    assert [e.quell_id for e in b.neu] == ["m1/mail"] and abruf.aufrufe == [LINK_249] and zustand["anhaenge"] == {}


def test_249_ac8_anhang_und_mail_ohne_link_wie_bisher_ohne_abruf(tmp_path):
    from conftest import abruf_249

    from belege import vorlage
    from belege.archiv import LokalesArchiv

    abruf, archiv = abruf_249(b"%PDF-1.4 nie geladen"), LokalesArchiv(tmp_path / "archiv")
    service = FakeGmail({"m2": mail("re.pdf", RECHNUNG)}, {})
    zustand = {"anhaenge": {cli.kern.sha256(RECHNUNG): {"stand": "offen", "mail_id": "m2", "teil_id": "1"}}}
    b = vorlage.archiviere(zustand, cli.kern.sha256(RECHNUNG), service, archiv, None, linkabruf=abruf)
    assert [e.quell_id for e in b.neu] == ["m2/1"]
    service, zustand, h = _link_fall_249("Guten Tag,\nIhre Quittung folgt per Post.\n")
    b = vorlage.archiviere(zustand, h, service, archiv, None, linkabruf=abruf)
    assert [e.quell_id for e in b.neu] == ["m1/mail"] and abruf.aufrufe == []
    # ohne `linkabruf` (Vorgabe) bleibt auch ein Link-Fall wie bisher: die Mail allein
    service, zustand, h = _link_fall_249()
    b = vorlage.archiviere(zustand, h, service, LokalesArchiv(tmp_path / "archiv2"), None)
    assert [e.quell_id for e in b.neu] == ["m1/mail"]


# ==== #359: Kurzfassung offener Anhänge (docs/specs/fast/anhang-kurzfassung.md), AC-3 und AC-4 ==========================

def _urteil_359(urteil="moeglich", **kurz):
    from belege import relevanz

    return relevanz.Urteil(urteil, "Rechnung einer Druckerei.", True, kurzfassung=kurz or {"an": "Beispiel Druckerei GmbH"})


def test_kurzfassung_ac3_geprueft_ohne_kurzfassung_erhaelt_sie_bleibt_offen():
    from belege import vorlage

    eintrag = {"stand": "offen", "grund": "Scan", "relevanz_geprueft": "2026-12-20T05:20:00+00:00"}
    vorlage.uebernimm(eintrag, _urteil_359("sicher_irrelevant"))
    assert eintrag["stand"] == "offen" and "automatisch" not in eintrag
    assert eintrag["relevanz_geprueft"] == "2026-12-20T05:20:00+00:00"
    assert eintrag["kurzfassung"] == {"an": "Beispiel Druckerei GmbH"} and eintrag["kurzfassung_am"]
    assert "vorschlag" not in eintrag  # #457
    # schon gefragt: eine zweite Antwort ändert nichts
    vorlage.uebernimm(eintrag, _urteil_359(an="Andere GmbH"))
    assert eintrag["kurzfassung"] == {"an": "Beispiel Druckerei GmbH"}


def test_kurzfassung_ac3_antwort_ohne_felder_setzt_marke_ohne_kurzfassung():
    from belege import relevanz, vorlage

    eintrag = {"stand": "offen", "grund": "Scan"}
    vorlage.uebernimm(eintrag, relevanz.Urteil("moeglich", "Unklar.", True))
    assert eintrag["kurzfassung_am"] and eintrag["relevanz_geprueft"]
    assert "kurzfassung" not in eintrag and "vorschlag" not in eintrag


def test_kurzfassung_ac3_fehler_und_entschiedenes_bleiben_unberuehrt():
    from belege import relevanz, vorlage

    offen, weg = {"stand": "offen", "grund": "Scan"}, {"stand": "weglassen", "grund": "Scan"}
    vorlage.uebernimm(offen, relevanz.Urteil("moeglich", "Modell nicht erreichbar", False))
    vorlage.uebernimm(weg, _urteil_359())
    assert offen == {"stand": "offen", "grund": "Scan"} and weg == {"stand": "weglassen", "grund": "Scan"}


def test_kurzfassung_ac4_regeln_vorrangig_claude_fuellt_luecken():
    from belege import vorlage

    eintrag = {"stand": "offen", "angaben": {"betrag": 123456, "datum": "2026-12-21", "aussteller": "Druckerei Beispiel",
                                             "nummer": "RE-1"},
               "kurzfassung": {"an": "Beispiel Druckerei GmbH", "wofuer": "Visitenkarten", "betrag": "99 EUR",
                               "datum": "2026-12-01", "nummer": "RE-9"},
               "vorschlag": "Rechnung als bezahlt ablegen."}  # #457: alter Satz des Modells, wird nie angezeigt
    assert vorlage.kurzfassung(eintrag) == {"an": "Beispiel Druckerei GmbH", "wofuer": "Visitenkarten",
                                            "betrag": "1.234,56 €", "datum": "2026-12-21", "nummer": "RE-1"}


def test_kurzfassung_ac4_luecken_aus_claude_aussteller_ersatzweise():
    from belege import vorlage

    eintrag = {"angaben": {"betrag": None, "datum": None, "aussteller": "Druckerei Beispiel", "nummer": None},
               "kurzfassung": {"betrag": "120,00 USD", "datum": "2026-12-01"}}
    assert vorlage.kurzfassung(eintrag) == {"an": "Druckerei Beispiel", "betrag": "120,00 USD", "datum": "2026-12-01"}


def test_kurzfassung_ac4_ohne_antwort_von_claude_keine_kurzfassung():
    from belege import vorlage

    assert vorlage.kurzfassung({"angaben": {"betrag": 500, "aussteller": "Druckerei Beispiel"}}) is None
    assert vorlage.kurzfassung({"kurzfassung_am": "2026-12-28T05:20:00+00:00"}) is None
    assert vorlage.kurzfassung({"vorschlag": "Als bezahlt ablegen."}) is None  # #457: gespeicherter Modell-Satz erscheint nie


# ==== #425: Zahlungsdienst-Quittung mit abgelaufenem Link (erfundene Daten) ===========================================

def test_425_quittung_mit_betrag_und_rautennummer_wird_trotz_abgelaufenem_link_allein_archiviert(tmp_path):
    from belege import vorlage
    from belege.archiv import LokalesArchiv
    from belege.eingang import linkabruf

    link = "https://dashboard.zahlungsdienst.example/receipts/payment/AbC123"
    text = f"Receipt from Beispiel App\nReceipt #1234-5678\nAmount paid\n9,99 EUR\nView receipt: {link}\n"
    service, zustand, h = _link_fall_249(text, betreff="Your Beispiel App receipt [#1234-5678]")
    aufrufe = []

    def abruf(url):
        aufrufe.append(url)
        return linkabruf.Ergebnis(None, "", linkabruf.ABGELAUFEN)

    b = vorlage.archiviere(zustand, h, service, LokalesArchiv(tmp_path / "archiv"), tmp_path / "m.jsonl", linkabruf=abruf)
    assert [e.quell_id for e in b.neu] == ["m1/mail"] and aufrufe == [link] and zustand["anhaenge"] == {}
