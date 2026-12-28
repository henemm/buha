"""#159: gezielte Postfachsuche je offener Zahlung (AC-1 bis AC-9, AC-11). Alle Daten erfunden."""

import hashlib
import json
import re

import pytest

from belege import bewegungen, manifest, zuordnung
from belege.cli import main
from belege.eingang import nachsuche

CONFIG = '[archiv]\ntyp = "lokal"\npfad = "archiv"\n[index]\npfad = "manifest.jsonl"\nzustand = "zustand.json"\n'
AB = '[zuordnung]\nab = "2026-01-01"\n'
HOSTING = "Beispiel Hosting GmbH"
ADRESSE = "rechnung@beispiel-hosting.test"
NEUE_ADRESSE = "buchhaltung@beispiel-hosting.test"


def _sha(daten: bytes) -> str:
    return hashlib.sha256(daten).hexdigest()


def _eintrag(sha: str, quelle: str = "gmail", von: str | None = f"Beispiel Hosting <{ADRESSE}>") -> manifest.Eintrag:
    return manifest.Eintrag(sha256=sha, groesse=1, mime="application/pdf", format="pdf", dateiname=f"{sha}.pdf",
                            quelle=quelle, quell_id=None, empfangen_am=None, aufgenommen_am="2026-01-01T00:00:00+00:00",
                            quell_info={"von": von} if von else {})


def _zahlung(fid: str, tag: str, name: str | None, betrag: float = 119.0) -> dict:
    return {"id": fid, "amount": betrag, "direction": "Outgoing", "status": "Completed", "currency": "EUR",
            "executed": f"{tag}T09:00:00Z", "participantName": name, "description": "Erfundene Zahlung"}


def _rechnung(nummer: str = "ERF-159") -> bytes:
    from conftest import text_pdf

    return text_pdf(["Beispiel Hosting GmbH", "Erfundene Straße 4, 12345 Musterstadt", f"Rechnungsnummer: {nummer}",
                     "Rechnungsdatum: 01.03.2026", "1 Leistung 119,00 €", "MwSt 19 %", "Gesamtbetrag 119,00 €"])


def _scan(kennung: str = "Scan 159") -> bytes:
    from conftest import text_pdf

    return text_pdf([kennung])


# ---- reine Ableitung der Quelle (AC-1, AC-2) ----------------------------------------------------------------------

def test_ac1_quelle_aus_paaren_nur_gmail():
    transaktionen = [{"finom_id": "T1", "gegenpartei": HOSTING}, {"finom_id": "T2", "gegenpartei": "BEISPIEL HOSTING GMBH"},
                     {"finom_id": "T3", "gegenpartei": HOSTING}]
    paare = [("T1", "a"), ("T2", "b"), ("T3", "c")]
    index = [_eintrag("a"), _eintrag("b", von=ADRESSE.upper()), _eintrag("c", quelle="ordner", von="ordner@x.test")]
    assert nachsuche.quellen(paare, transaktionen, index) == {"BEISPIELHOSTINGGMBH": {ADRESSE}}


def test_ac2_weiterleitung_zaehlt_bei_keiner_gegenpartei():
    transaktionen = [{"finom_id": "T1", "gegenpartei": HOSTING}, {"finom_id": "T2", "gegenpartei": "Muster Druck GmbH"},
                     {"finom_id": "T3", "gegenpartei": "Muster Druck GmbH"}]
    weiter = "Ich <weiter@eigene-firma.test>"
    paare = [("T1", "a"), ("T2", "b"), ("T3", "c")]
    index = [_eintrag("a", von=weiter), _eintrag("b", von=weiter), _eintrag("c", von="druck@muster-druck.test")]
    assert nachsuche.quellen(paare, transaktionen, index) == {"MUSTERDRUCKGMBH": {"druck@muster-druck.test"}}


# ---- Befehl belege nachsuchen ---------------------------------------------------------------------------------------

@pytest.fixture
def bestand(tmp_path, monkeypatch):
    """Zwei frühere Zahlungen an Beispiel Hosting mit Belegen aus Mails von ADRESSE, eine offene am 2026-03-10."""
    from belege import cli
    from test_gmail import FakeGmail, b64, nachricht

    (tmp_path / "config.toml").write_text(CONFIG + AB, encoding="utf-8")
    db = tmp_path / "bewegungen.sqlite"
    bewegungen.Speicher(db).speichere([_zahlung("T0", "2026-01-10", HOSTING), _zahlung("T00", "2026-02-10", HOSTING),
                                       _zahlung("T1", "2026-03-10", HOSTING)], "2026-03-11T05:17:00+00:00")
    zuordnung.Speicher(db).speichere({}, [("T0", "alt1", -11900, "name"), ("T00", "alt2", -11900, "name")],
                                     "2026-03-11T05:17:00+00:00")
    for sha in ("alt1", "alt2"):
        manifest.anhaengen(tmp_path / "manifest.jsonl", _eintrag(sha))

    def mail(betreff: str, name: str, daten: bytes) -> dict:
        return nachricht(betreff, [{"partId": "1", "mimeType": "application/pdf", "filename": name,
                                    "body": {"data": b64(daten)}}])

    service = FakeGmail({"m1": mail("Ihre Rechnung Geheimbetreff", "rechnung.pdf", _rechnung()),
                         "m2": mail("Unterlagen Geheimbetreff", "scan.pdf", _scan())}, {})
    uhr = {"heute": "2026-03-12"}
    zugriffe = []
    monkeypatch.setattr(cli.kern, "jetzt_utc", lambda: f"{uhr['heute']}T05:17:00+00:00")
    monkeypatch.setattr(cli.gmail, "verbinde", lambda *a, **k: zugriffe.append("gmail") or service)
    oeffne = cli.archiv_mod.oeffne
    monkeypatch.setattr(cli.archiv_mod, "oeffne", lambda k: zugriffe.append("archiv") or oeffne(k))

    class Bestand:
        pass

    b = Bestand()
    b.cfg, b.service, b.uhr, b.zugriffe, b.db = ["--config", str(tmp_path / "config.toml")], service, uhr, zugriffe, db
    b.zustand = lambda: json.loads((tmp_path / "zustand.json").read_text(encoding="utf-8"))
    b.index = lambda: [e.sha256 for e in manifest.lese_index(tmp_path / "manifest.jsonl")]
    return b


def _stand(tmp_path) -> dict:
    dateien = [p for p in (tmp_path / "archiv").rglob("*") if p.is_file()] + [tmp_path / "manifest.jsonl"]
    return {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in dateien}


def test_ac3_suche_mit_absender_und_zeitfenster_ohne_label(bestand):
    assert main(bestand.cfg + ["nachsuchen", "--ohne-browser"]) == 0
    assert bestand.service.suchen
    for q in bestand.service.suchen:
        assert q.startswith(f"from:({ADRESSE}) "), q
        assert "after:2026/01/08" in q and "before:2026/03/19" in q, q
        assert "label:" not in q, q
    assert any(" has:attachment" in q for q in bestand.service.suchen)


def test_ac4_rechnung_ins_archiv_unklares_zu_den_offenen(bestand):
    assert main(bestand.cfg + ["nachsuchen", "--ohne-browser"]) == 0
    from belege.manifest import lese_index

    neu = [e for e in lese_index(bestand.db.parent / "manifest.jsonl") if e.sha256 == _sha(_rechnung())]
    assert len(neu) == 1 and neu[0].quelle == "gmail"
    anhaenge = bestand.zustand()["anhaenge"]
    assert anhaenge[_sha(_scan())]["stand"] == "offen"
    assert _sha(_rechnung()) not in anhaenge


def test_ac5_wiederholt_kein_zweiter_eintrag_entscheidung_bleibt(bestand, tmp_path):
    assert main(bestand.cfg + ["nachsuchen"]) == 0
    assert main(bestand.cfg + ["entscheiden", "--weglassen", _sha(_scan())[:12]]) == 0
    archiv_vorher, merkliste_vorher = _stand(tmp_path), bestand.zustand()["anhaenge"]
    for _ in range(2):
        assert main(bestand.cfg + ["nachsuchen"]) == 0
    assert _stand(tmp_path) == archiv_vorher
    assert bestand.index().count(_sha(_rechnung())) == 1
    assert bestand.zustand()["anhaenge"] == merkliste_vorher
    assert merkliste_vorher[_sha(_scan())]["stand"] == "weglassen"


def test_ac6_abgelaufenes_fenster_nur_neue_adressen(bestand):
    assert main(bestand.cfg + ["nachsuchen"]) == 0
    assert bestand.zustand()["nachsuche"] == {"T1": [ADRESSE]}
    bestand.uhr["heute"] = "2026-03-18"  # Zahltag + 8: es wird noch einmal gesucht
    bestand.service.suchen.clear()
    assert main(bestand.cfg + ["nachsuchen"]) == 0
    assert bestand.service.suchen
    bestand.uhr["heute"] = "2026-03-19"  # Fenster abgelaufen, Adressen schon durchsucht
    bestand.service.suchen.clear()
    assert main(bestand.cfg + ["nachsuchen"]) == 0
    assert bestand.service.suchen == []
    # eine neue Adresse kommt hinzu: nur mit ihr wird gesucht
    zuordnung.Speicher(bestand.db).speichere({}, [("T0", "alt3", -11900, "name")], "2026-03-19T05:17:00+00:00")
    manifest.anhaengen(bestand.db.parent / "manifest.jsonl", _eintrag("alt3", von=NEUE_ADRESSE))
    assert main(bestand.cfg + ["nachsuchen"]) == 0
    assert bestand.service.suchen and all(q.startswith(f"from:({NEUE_ADRESSE}) ") for q in bestand.service.suchen)
    assert bestand.zustand()["nachsuche"] == {"T1": sorted([ADRESSE, NEUE_ADRESSE])}


def test_ac6_eintraege_nicht_mehr_offener_zahlungen_entfallen(bestand):
    assert main(bestand.cfg + ["nachsuchen"]) == 0
    zuordnung.Speicher(bestand.db).speichere({}, [("T1", _sha(_rechnung()), -11900, "name")], "2026-03-13T05:17:00+00:00")
    assert main(bestand.cfg + ["nachsuchen"]) == 0
    assert bestand.zustand()["nachsuche"] == {}


def test_ac7_ohne_quelle_leer_oder_zahlungsdienst_keine_anfrage(bestand, capsys):
    zuordnung.Speicher(bestand.db).speichere({}, [("T1", "x", -11900, "name")], "2026-03-11T05:17:00+00:00")  # Hosting erledigt
    bewegungen.Speicher(bestand.db).speichere([
        _zahlung("P0", "2026-02-01", "PayPal Europe S.a.r.l."), _zahlung("P1", "2026-03-05", "PayPal Europe S.a.r.l."),
        _zahlung("U1", "2026-03-06", "Unbekannt AG"), _zahlung("L1", "2026-03-07", None)], "2026-03-11T05:17:00+00:00")
    zuordnung.Speicher(bestand.db).speichere({}, [("P0", "pp", -11900, "zahlungsdienst")], "2026-03-11T05:17:00+00:00")
    manifest.anhaengen(bestand.db.parent / "manifest.jsonl", _eintrag("pp", von="service@paypal.test"))
    capsys.readouterr()
    assert main(bestand.cfg + ["nachsuchen"]) == 0
    assert bestand.service.suchen == []
    assert "3 offene Zahlungen, 0 mit bekannter Quelle, 0 durchsucht" in capsys.readouterr().out


def test_ac8_ohne_startdatum_hinweis_ohne_zugriff(bestand, tmp_path, capsys):
    (tmp_path / "config.toml").write_text(CONFIG, encoding="utf-8")
    index_vorher = (tmp_path / "manifest.jsonl").read_bytes()
    assert main(bestand.cfg + ["nachsuchen"]) == 0
    assert "[zuordnung] ab" in capsys.readouterr().out
    assert bestand.zugriffe == [] and bestand.service.suchen == []
    assert not (tmp_path / "zustand.json").exists() and not (tmp_path / "archiv").exists()
    assert (tmp_path / "manifest.jsonl").read_bytes() == index_vorher


def test_ac9_trocken_archiviert_nichts_und_speichert_keinen_zustand(bestand, tmp_path, capsys):
    (tmp_path / "zustand.json").write_text(json.dumps({"gmail_letzter_lauf": "2026-03-11T05:17:00+00:00"}), encoding="utf-8")
    zustand_vorher, index_vorher = (tmp_path / "zustand.json").read_bytes(), (tmp_path / "manifest.jsonl").read_bytes()
    assert main(bestand.cfg + ["nachsuchen", "--trocken"]) == 0
    assert bestand.service.suchen
    assert (tmp_path / "zustand.json").read_bytes() == zustand_vorher
    assert (tmp_path / "manifest.jsonl").read_bytes() == index_vorher
    assert not [p for p in (tmp_path / "archiv").rglob("*") if p.is_file()]
    assert "Probelauf: 1 Anhänge würden archiviert" in capsys.readouterr().out


def test_ac11_protokoll_nur_zahlen(bestand, capsys):
    assert main(bestand.cfg + ["nachsuchen"]) == 0
    aus = capsys.readouterr()
    text = aus.out + aus.err
    for verboten in (ADRESSE, "beispiel-hosting", "Beispiel Hosting", "Geheimbetreff", "119", "rechnung.pdf", "scan.pdf",
                     "lieferant.example"):
        assert verboten.lower() not in text.lower(), verboten
    assert re.sub(r"\d+", "N", text).strip().splitlines() == [
        "N offene Zahlungen, N mit bekannter Quelle, N durchsucht, N Mails, N neu archiviert, N offen vorgemerkt"]
    assert "1 offene Zahlungen, 1 mit bekannter Quelle, 1 durchsucht" in text
    assert "1 neu archiviert, 1 offen vorgemerkt" in text


# ==== #158: Belegquelle je Gegenpartei sichtbar und änderbar (docs/specs/fast/belegquelle-je-gegenpartei.md) =========
# Schnittstelle in nachsuche.py:
#   wirksame_quellen(pfad, index) -> {schluessel: {adresse: "gelernt" | "eigen"}}  (abgeleitet ∪ hinzu − aus, nur lesend)
#   quelle_aendern(pfad, *, name, adresse, art, jetzt)  art "hinzu" | "aus"; Schlüssel = normiert(name), Tabelle belegquelle

MUSTER = "Muster Hosting GmbH"
MUSTER_SCHLUESSEL = "MUSTERHOSTINGGMBH"
GELERNT_158 = "rechnung@muster-hosting.example"
EIGEN_158 = "buchhaltung@muster-hosting.example"


def _bestand_158(tmp_path):
    """Zwei bestätigte Paare: frühere Zahlungen an Muster Hosting, Belege aus Mails von GELERNT_158; eine offene Zahlung."""
    db, index = tmp_path / "bewegungen.sqlite", tmp_path / "manifest.jsonl"
    bewegungen.Speicher(db).speichere([_zahlung("M0", "2026-01-10", MUSTER), _zahlung("M00", "2026-02-10", MUSTER),
                                       _zahlung("M1", "2026-03-10", MUSTER)], "2026-03-11T05:17:00+00:00")
    zuordnung.Speicher(db).speichere({}, [("M0", "m-alt1", -11900, "name"), ("M00", "m-alt2", -11900, "name")],
                                     "2026-03-11T05:17:00+00:00")
    for sha in ("m-alt1", "m-alt2"):
        manifest.anhaengen(index, _eintrag(sha, von=f"Muster Hosting <{GELERNT_158}>"))
    return db, index


def _tabellen(db) -> set[str]:
    import sqlite3

    verbindung = sqlite3.connect(db)
    try:
        return {z[0] for z in verbindung.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    finally:
        verbindung.close()


def _belegquelle(db) -> list[tuple]:
    import sqlite3

    verbindung = sqlite3.connect(db)
    try:
        return verbindung.execute("SELECT schluessel, adresse, art, name, zeitpunkt, programm FROM belegquelle "
                                  "ORDER BY schluessel, adresse").fetchall()
    finally:
        verbindung.close()


def test_158_ac1_ohne_aenderung_ist_die_wirksame_quelle_die_gelernte(tmp_path):
    # GIVEN erfundene Paare, nach denen GELERNT_158 die Quelle von Muster Hosting ist, und keine Änderung des Betreibers
    db, index = _bestand_158(tmp_path)
    # WHEN die wirksame Quelle gelesen wird
    wirksam = nachsuche.wirksame_quellen(db, manifest.lese_index(index))
    # THEN enthält sie genau diese Adresse mit Art „gelernt“, und das Lesen legt keine Tabelle an
    assert wirksam == {MUSTER_SCHLUESSEL: {GELERNT_158: "gelernt"}}
    assert "belegquelle" not in _tabellen(db)


def test_158_ac1_ohne_datenbank_leer_und_nichts_angelegt(tmp_path):
    # GIVEN keine Datenbank
    pfad = tmp_path / "fehlt.sqlite"
    # WHEN die wirksame Quelle gelesen wird
    wirksam = nachsuche.wirksame_quellen(pfad, [])
    # THEN ist sie leer, und es entsteht keine Datei
    assert wirksam == {} and not pfad.exists()


def test_158_ac2_hinzu_und_aus_bleiben_auch_nach_einem_weiteren_paar(tmp_path):
    # GIVEN der Betreiber hat EIGEN_158 hinzugefügt und die gelernte Adresse entfernt
    db, index = _bestand_158(tmp_path)
    nachsuche.quelle_aendern(db, name=MUSTER, adresse=EIGEN_158, art="hinzu", jetzt="2026-03-12T10:00:00+00:00")
    nachsuche.quelle_aendern(db, name=MUSTER, adresse=GELERNT_158, art="aus", jetzt="2026-03-12T10:01:00+00:00")
    # WHEN die wirksame Quelle gelesen wird
    # THEN enthält sie nur EIGEN_158 mit Art „eigen“
    assert nachsuche.wirksame_quellen(db, manifest.lese_index(index)) == {MUSTER_SCHLUESSEL: {EIGEN_158: "eigen"}}
    # WHEN ein weiteres Paar die gelernte Adresse bestätigt
    zuordnung.Speicher(db).speichere({}, [("M1", "m-neu", -11900, "name")], "2026-03-13T05:17:00+00:00")
    manifest.anhaengen(index, _eintrag("m-neu", von=GELERNT_158))
    # THEN bleibt die gelernte Adresse entfernt
    assert nachsuche.wirksame_quellen(db, manifest.lese_index(index)) == {MUSTER_SCHLUESSEL: {EIGEN_158: "eigen"}}
    # und gespeichert sind nur die beiden Änderungen des Betreibers, mit Name, Zeitpunkt und Programm
    zeilen = _belegquelle(db)
    assert [z[:5] for z in zeilen] == [(MUSTER_SCHLUESSEL, EIGEN_158, "hinzu", MUSTER, "2026-03-12T10:00:00+00:00"),
                                       (MUSTER_SCHLUESSEL, GELERNT_158, "aus", MUSTER, "2026-03-12T10:01:00+00:00")]
    assert all(z[5] for z in zeilen)


def test_158_ac2_erneutes_hinzufuegen_hebt_das_entfernen_auf_neue_aenderung_ersetzt_die_alte(tmp_path):
    # GIVEN die gelernte Adresse ist entfernt
    db, index = _bestand_158(tmp_path)
    nachsuche.quelle_aendern(db, name=MUSTER, adresse=GELERNT_158, art="aus", jetzt="2026-03-12T10:00:00+00:00")
    assert nachsuche.wirksame_quellen(db, manifest.lese_index(index)).get(MUSTER_SCHLUESSEL, {}) == {}
    # WHEN der Betreiber sie wieder hinzufügt
    nachsuche.quelle_aendern(db, name=MUSTER, adresse=GELERNT_158, art="hinzu", jetzt="2026-03-12T10:05:00+00:00")
    # THEN ist sie wieder wirksam, und es gibt nur eine Zeile für diese Adresse
    assert set(nachsuche.wirksame_quellen(db, manifest.lese_index(index))[MUSTER_SCHLUESSEL]) == {GELERNT_158}
    assert [z[:3] for z in _belegquelle(db)] == [(MUSTER_SCHLUESSEL, GELERNT_158, "hinzu")]


def test_158_ac2_eigene_adresse_bei_zwei_gegenparteien_zaehlt_fuer_beide(tmp_path):
    # GIVEN der Betreiber trägt dieselbe Adresse bei zwei Gegenparteien ein (die Regel der Ableitung gilt hier nicht)
    db, index = _bestand_158(tmp_path)
    gruppe = "rechnungen@muster-gruppe.example"
    for name in (MUSTER, "Muster Druck GmbH"):
        nachsuche.quelle_aendern(db, name=name, adresse=gruppe, art="hinzu", jetzt="2026-03-12T10:00:00+00:00")
    # WHEN die wirksame Quelle gelesen wird
    wirksam = nachsuche.wirksame_quellen(db, manifest.lese_index(index))
    # THEN gilt sie für beide
    assert wirksam == {MUSTER_SCHLUESSEL: {GELERNT_158: "gelernt", gruppe: "eigen"}, "MUSTERDRUCKGMBH": {gruppe: "eigen"}}


def test_158_ac7_ausserhalb_des_fensters_nur_mit_neuer_nie_mit_entfernter_adresse(bestand):
    # GIVEN ein erster Lauf hat die offene Zahlung T1 bei der gelernten Adresse durchsucht
    assert main(bestand.cfg + ["nachsuchen"]) == 0
    assert bestand.zustand()["nachsuche"] == {"T1": [ADRESSE]}
    # und der Betreiber fügt eine Adresse hinzu und entfernt die gelernte
    nachsuche.quelle_aendern(bestand.db, name=HOSTING, adresse=NEUE_ADRESSE, art="hinzu", jetzt="2026-03-18T10:00:00+00:00")
    nachsuche.quelle_aendern(bestand.db, name=HOSTING, adresse=ADRESSE, art="aus", jetzt="2026-03-18T10:01:00+00:00")
    # WHEN belege nachsuchen außerhalb des 8-Tage-Fensters läuft
    bestand.uhr["heute"] = "2026-03-19"
    bestand.service.suchen.clear()
    assert main(bestand.cfg + ["nachsuchen"]) == 0
    # THEN fragt das Fake-Postfach genau mit der neuen Adresse und nie mit der entfernten
    assert bestand.service.suchen
    assert all(q.startswith(f"from:({NEUE_ADRESSE}) ") for q in bestand.service.suchen), bestand.service.suchen
    assert not any(ADRESSE in q for q in bestand.service.suchen)
    assert bestand.zustand()["nachsuche"] == {"T1": sorted([ADRESSE, NEUE_ADRESSE])}
    # und beim nächsten Lauf ist auch die neue Adresse schon durchsucht
    bestand.service.suchen.clear()
    assert main(bestand.cfg + ["nachsuchen"]) == 0
    assert bestand.service.suchen == []


def test_158_ac7_im_fenster_nur_die_wirksame_quelle(bestand):
    # GIVEN der Betreiber hat vor dem ersten Lauf eine Adresse hinzugefügt und die gelernte entfernt
    nachsuche.quelle_aendern(bestand.db, name=HOSTING, adresse=NEUE_ADRESSE, art="hinzu", jetzt="2026-03-11T10:00:00+00:00")
    nachsuche.quelle_aendern(bestand.db, name=HOSTING, adresse=ADRESSE, art="aus", jetzt="2026-03-11T10:01:00+00:00")
    # WHEN belege nachsuchen im Fenster läuft
    assert main(bestand.cfg + ["nachsuchen"]) == 0
    # THEN nur mit der neuen Adresse
    assert bestand.service.suchen
    assert all(q.startswith(f"from:({NEUE_ADRESSE}) ") for q in bestand.service.suchen), bestand.service.suchen
    assert bestand.zustand()["nachsuche"] == {"T1": [NEUE_ADRESSE]}


def test_158_ac7_lieferant_ohne_paar_mit_eigener_adresse_wird_durchsucht(bestand, capsys):
    # GIVEN eine offene Zahlung an einen Lieferanten ohne bisheriges Paar, für den der Betreiber eine Adresse eingetragen hat
    bewegungen.Speicher(bestand.db).speichere([_zahlung("U1", "2026-03-09", "Muster Neu GmbH")], "2026-03-11T05:17:00+00:00")
    nachsuche.quelle_aendern(bestand.db, name="Muster Neu GmbH", adresse="rechnung@muster-neu.example", art="hinzu",
                             jetzt="2026-03-11T10:00:00+00:00")
    capsys.readouterr()
    # WHEN belege nachsuchen läuft
    assert main(bestand.cfg + ["nachsuchen"]) == 0
    # THEN wird auch bei dieser Adresse gesucht, das Protokoll bleibt nur Zahlen
    assert any(q.startswith("from:(rechnung@muster-neu.example) ") for q in bestand.service.suchen)
    text = capsys.readouterr().out
    assert "2 offene Zahlungen, 2 mit bekannter Quelle, 2 durchsucht" in text
    assert "muster-neu" not in text.lower() and "Muster Neu" not in text


# ==== #235: die Nachsuche lädt Rechnungen hinter Links wie der tägliche Lauf =====================================

def test_235_nachsuche_uebergibt_den_linkabruf(bestand, monkeypatch):
    from belege import cli
    from belege.eingang import linkabruf

    gesehen, echt = [], cli.gmail.importiere
    monkeypatch.setattr(cli.gmail, "importiere", lambda *a, **k: gesehen.append(k) or echt(*a, **k))
    assert main(bestand.cfg + ["nachsuchen", "--ohne-browser"]) == 0
    assert gesehen and all(k.get("linkabruf") is linkabruf.lade for k in gesehen)


# ==== #247: mehrere Adressen in einem Schreibvorgang (docs/specs/fast/hinweis-selbst-suchen.md, AC-4) ===============
# quelle_aendern(pfad, *, name, adressen=[...], art, jetzt): alle in einer Transaktion; eigene „hinzu“-Adressen außer den
# zu schreibenden + Zahl der neuen > EIGENE_MAX: ValueError("zu-viele"), nichts geschrieben.

def _eigene_247(db, n):
    for i in range(n):
        nachsuche.quelle_aendern(db, name=MUSTER, adresse=f"alt{i}@muster-hosting.example", art="hinzu",
                                 jetzt="2026-03-12T10:00:00+00:00")


def test_247_mehrere_adressen_zu_viele_nichts_geschrieben(tmp_path):
    db, _ = _bestand_158(tmp_path)
    _eigene_247(db, nachsuche.EIGENE_MAX - 1)
    vorher = _belegquelle(db)
    neu = [f"neu{i}@muster-hosting.example" for i in range(3)]
    with pytest.raises(ValueError, match="zu-viele"):
        nachsuche.quelle_aendern(db, name=MUSTER, adressen=neu, art="hinzu", jetzt="2026-03-13T10:00:00+00:00")
    assert _belegquelle(db) == vorher and len(vorher) == nachsuche.EIGENE_MAX - 1


def test_247_mehrere_adressen_in_einem_schritt_bis_eigene_max(tmp_path):
    db, _ = _bestand_158(tmp_path)
    _eigene_247(db, nachsuche.EIGENE_MAX - 2)
    neu = ["neu0@muster-hosting.example", "neu1@muster-hosting.example"]
    nachsuche.quelle_aendern(db, name=MUSTER, adressen=neu, art="hinzu", jetzt="2026-03-13T10:00:00+00:00")
    zeilen = _belegquelle(db)
    assert len(zeilen) == nachsuche.EIGENE_MAX
    assert [(z[1], z[2], z[4]) for z in zeilen if z[1] in neu] == [(a, "hinzu", "2026-03-13T10:00:00+00:00") for a in neu]


def test_247_schon_vorhandene_adresse_zaehlt_nicht_doppelt(tmp_path):
    db, _ = _bestand_158(tmp_path)
    _eigene_247(db, nachsuche.EIGENE_MAX - 1)  # alt0 … alt8
    nachsuche.quelle_aendern(db, name=MUSTER, adressen=["alt0@muster-hosting.example", "neu0@muster-hosting.example"],
                             art="hinzu", jetzt="2026-03-13T10:00:00+00:00")
    assert len(_belegquelle(db)) == nachsuche.EIGENE_MAX


# ==== #350: Bestätigungsmail einer genannten Belegquelle (docs/specs/fast/bestaetigungsmail-als-beleg.md) ============
# genannte(pfad) -> {schluessel: {adresse}} nur art „hinzu“
# bestaetigung(t, adressen, kurse, regeln, bekannt) -> Prüfung Fund → bool
# gmail.importiere(..., bestaetigung=None); ERKENNUNG und ZUSTAND_ERKENNUNG in zustand.json. Alle Daten erfunden.

DOMAIN = "Domain Beispiel Ltd"
DOMAIN_SCHLUESSEL = "DOMAINBEISPIELLTD"
BILLING = "billing@domain-beispiel.test"
KURSE_350 = "Date,USD,GBP,\n2026-03-10,1.1000,0.8500,\n2026-03-09,1.0900,0.8400,\n"


def _regeln_350():
    from belege.erkennung import Regeln

    return Regeln(empfaenger=["Muster GmbH"], private_karten=["4242"])


def _text_350(betrag: str = "12,34 EUR", *, nummern: bool = True, datum: str = "2026-03-10", extra: str = "") -> str:
    zeilen = ["Domain Beispiel Ltd", "Order Summary"]
    if nummern:
        zeilen += ["Order Number:", "DB-2026-0310", "Transaction ID", "TX5550123"]
    zeilen += ([f"Date: {datum}"] if datum else []) + ["Domain renewal example.test, 1 year", f"Total: {betrag}"]
    return "\n".join(zeilen) + "\n" + extra


def _eml_350(text: str, von: str = f"Domain Beispiel <{BILLING}>", betreff: str = "Order Summary") -> bytes:
    from email.message import EmailMessage

    m = EmailMessage()
    m["From"], m["To"], m["Subject"] = von, "buchhaltung@muster.example", betreff
    m["Date"], m["Message-ID"] = "Tue, 10 Mar 2026 10:00:00 +0000", "<350-1@domain-beispiel.test>"
    if "\r" in text:  # AC-7: base64 erhält CRLF im Text wie bei echten Mails; set_content(str) glättet Zeilenenden
        m.set_content(text.encode(), "text", "plain", cte="base64", params={"charset": "utf-8"})
    else:
        m.set_content(text)
    return m.as_bytes()


def _fund_350(text: str, von: str = f"Domain Beispiel <{BILLING}>"):
    from belege import erkennung
    from belege.eingang import gmail

    daten = _eml_350(text, von)
    return gmail.Fund("d1", gmail.MAIL_TEIL, "Mail_2026-03-10_Order_Summary.eml", daten, "2026-03-10T10:00:00+00:00",
                      {"von": von, "betreff": "Order Summary"}, False, erkennung.mail_text(daten))


def _zahlung_350(cent: int = -1234) -> dict:
    return {"finom_id": "D1", "datum": "2026-03-10", "betrag": cent, "gegenpartei": DOMAIN, "zweck": "Erfunden"}


def _pruefe_350(fund, *, adressen=None, kurse=None, bekannt=None, cent: int = -1234) -> bool:
    from belege import erkennung
    from belege import kurse as kurse_mod

    adressen = {DOMAIN_SCHLUESSEL: {BILLING}} if adressen is None else adressen
    tabelle = kurse_mod.Kurse.aus_text(KURSE_350) if kurse is None else kurse
    pruefung = nachsuche.bestaetigung(_zahlung_350(cent), adressen, tabelle, _regeln_350(), bekannt or erkennung.Bekannt())
    return pruefung(fund)


def test_350_genannte_nur_hinzu_klein_geschrieben(tmp_path):
    db, index = _bestand_158(tmp_path)  # gelernt: GELERNT_158 bei Muster Hosting
    nachsuche.quelle_aendern(db, name=DOMAIN, adresse="Billing@Domain-Beispiel.test", art="hinzu",
                             jetzt="2026-03-11T10:00")
    nachsuche.quelle_aendern(db, name=MUSTER, adresse=EIGEN_158, art="hinzu", jetzt="2026-03-11T10:00")
    nachsuche.quelle_aendern(db, name=MUSTER, adresse=EIGEN_158, art="aus", jetzt="2026-03-11T10:01")
    assert nachsuche.genannte(db) == {DOMAIN_SCHLUESSEL: {BILLING}}
    assert nachsuche.genannte(tmp_path / "fehlt.sqlite") == {}


def test_350_ac2_bestaetigung_mit_eur_endbetrag():
    assert _pruefe_350(_fund_350(_text_350())) is True


def test_350_ac3_usd_im_spielraum_ja_ausserhalb_oder_ohne_kurs_nein():
    from belege import kurse as kurse_mod

    assert _pruefe_350(_fund_350(_text_350("USD 13.57"))) is True  # 13,57 / 1,10 = 12,34 €
    assert _pruefe_350(_fund_350(_text_350("USD 14.20"))) is True  # 12,91 €: innerhalb 5 %
    assert _pruefe_350(_fund_350(_text_350("USD 15.00"))) is False  # 13,64 €: außerhalb
    assert _pruefe_350(_fund_350(_text_350("USD 13.57")), kurse=kurse_mod.Kurse([])) is False  # ohne Kurs
    assert _pruefe_350(_fund_350(_text_350("USD 13.57", datum=""))) is False  # ohne Datum


@pytest.mark.parametrize("fall", ["gelernt", "ohne_nummer", "cent", "privat", "empfaenger", "bekannt"])
def test_350_ac4_jede_einzelne_abweichung_kein_beleg(fall):
    from belege import erkennung

    text, kw = _text_350(), {}
    if fall == "gelernt":
        kw["adressen"] = {}  # nur gelernt: unter den genannten Adressen steht der Absender nicht
    elif fall == "ohne_nummer":
        text = _text_350(nummern=False)
    elif fall == "cent":
        kw["cent"] = -1235
    elif fall == "privat":
        text = _text_350(extra="Paid with Visa **** 4242\n")
    elif fall == "empfaenger":
        text = _text_350(extra="Bill to\nAndere Firma GmbH\n")
    else:
        kw["bekannt"] = erkennung.Bekannt(rechnungen={erkennung.normiert("DB-2026-0310")})
    assert _pruefe_350(_fund_350(text), **kw) is False


def test_350_ac4_andere_gegenpartei_oder_anderer_absender_kein_beleg():
    assert _pruefe_350(_fund_350(_text_350()), adressen={"ANDEREGMBH": {BILLING}}) is False
    assert _pruefe_350(_fund_350(_text_350(), von="Fremd <billing@fremd.test>")) is False


def _postfach_350(text: str, von: str = f"Domain Beispiel <{BILLING}>"):
    from test_gmail import FakeGmail, mail_ohne_anhang

    return FakeGmail({"d1": mail_ohne_anhang("Order Summary", text)}, {}, rohmails={"d1": _eml_350(text, von)})


def _importiere_350(service, tmp_path, **kw):
    from belege.archiv import LokalesArchiv
    from belege.eingang import gmail

    return gmail.importiere(service, LokalesArchiv(tmp_path / "archiv"), suche="from:x has:attachment", seit=None,
                            endungen=["pdf"], min_bildgroesse_kb=30, index_pfad=tmp_path / "m.jsonl",
                            regeln=_regeln_350(), suche_mail="from:x -has:attachment", **kw)


def test_350_ac5_importiere_ohne_pruefung_wie_bisher(tmp_path):
    b = _importiere_350(_postfach_350(_text_350()), tmp_path)
    assert b.neu == [] and [u[2] for u in b.uebersprungen] == ["keine Rechnung im Mailtext"]


def test_350_ac2_importiere_mit_pruefung_nimmt_die_mail_unveraendert_auf(tmp_path, monkeypatch):
    from belege import erkennung
    from belege.archiv import LokalesArchiv, dokument_schluessel

    gruende, echt = [], erkennung.Urteil
    monkeypatch.setattr(erkennung, "Urteil", lambda art, grund: gruende.append(grund) or echt(art, grund))
    service = _postfach_350(_text_350())
    gesehen = []
    b = _importiere_350(service, tmp_path, bestaetigung=lambda f: gesehen.append(f.info["von"]) or True)
    assert len(b.neu) == 1 and b.neu[0].dateiname.endswith(".eml") and b.uebersprungen == []
    assert LokalesArchiv(tmp_path / "archiv").lese(dokument_schluessel(b.neu[0].sha256)) == service.rohmails["d1"]
    assert gesehen and erkennung.BESTAETIGUNG in gruende


def test_350_ac4_pruefung_lockert_nur_lockerbare_gruende(tmp_path):
    # privat bezahlt bleibt kein Beleg, auch wenn die Prüfung wahr wäre; das Urteil bleibt das bisherige
    privat = _postfach_350(_text_350(extra="Paid with Visa **** 4242\n"))
    b = _importiere_350(privat, tmp_path, bestaetigung=lambda f: True)
    assert b.neu == [] and [u[2] for u in b.uebersprungen] == ["mit privater Karte bezahlt"]
    b = _importiere_350(_postfach_350(_text_350()), tmp_path / "zwei", bestaetigung=lambda f: False)
    assert b.neu == [] and [u[2] for u in b.uebersprungen] == ["keine Rechnung im Mailtext"]


def _domain_350(bestand, text: str, *, nennen: bool = True, lernen: bool = False, cent: float = 12.34):
    """Offene Zahlung D1 an Domain Beispiel am 2026-03-10 und die Bestätigungsmail im Fake-Postfach."""
    from test_gmail import mail_ohne_anhang

    zahlungen = [_zahlung("D1", "2026-03-10", DOMAIN, betrag=cent)]
    if lernen:
        zahlungen.append(_zahlung("D0", "2026-02-10", DOMAIN, betrag=cent))
    bewegungen.Speicher(bestand.db).speichere(zahlungen, "2026-03-11T05:17:00+00:00")
    if lernen:
        zuordnung.Speicher(bestand.db).speichere({}, [("D0", "d-alt", -1234, "name")], "2026-03-11T05:17:00+00:00")
        manifest.anhaengen(bestand.db.parent / "manifest.jsonl", _eintrag("d-alt", von=f"Domain Beispiel <{BILLING}>"))
    if nennen:
        nachsuche.quelle_aendern(bestand.db, name=DOMAIN, adresse=BILLING, art="hinzu",
                                 jetzt="2026-03-11T10:00:00+00:00")
    bestand.service.nachrichten["d1"] = mail_ohne_anhang("Order Summary", text)
    bestand.service.rohmails["d1"] = _eml_350(text)
    return _sha(_eml_350(text))


def test_350_ac7_nachsuche_archiviert_die_bestaetigung_mit_crlf_und_geschuetztem_leerzeichen(bestand):
    """Echte Mails kommen mit Zeilenende CRLF und geschütztem Leerzeichen (am Server nachgestellt, Werte erfunden)."""
    from belege import erkennung

    text = _text_350().replace("Order Number:", "Order Number\u00a0").replace("\n", "\r\n")
    assert "\r\n" in erkennung.mail_text(_eml_350(text))
    sha = _domain_350(bestand, text)
    assert main(bestand.cfg + ["nachsuchen", "--ohne-browser"]) == 0
    assert bestand.index().count(sha) == 1


def test_350_ac2_nachsuche_archiviert_die_bestaetigung(bestand):
    sha = _domain_350(bestand, _text_350())
    assert main(bestand.cfg + ["nachsuchen", "--ohne-browser"]) == 0
    assert bestand.index().count(sha) == 1
    assert any(q.startswith(f"from:({BILLING}) ") for q in bestand.service.suchen)


def test_350_ac3_nachsuche_usd_mit_kursdatei_ohne_kursdatei_nicht(bestand, tmp_path):
    sha = _domain_350(bestand, _text_350("USD 13.57"))
    assert main(bestand.cfg + ["nachsuchen"]) == 0
    assert sha not in bestand.index()  # keine Kursdatei: nur der Vergleich in Euro
    (tmp_path / "ezb-kurse.csv").write_text(KURSE_350, encoding="utf-8")
    (tmp_path / "zustand.json").unlink()  # die Zahlung neu durchsuchen
    assert main(bestand.cfg + ["nachsuchen"]) == 0
    assert bestand.index().count(sha) == 1


@pytest.mark.parametrize("fall", ["gelernt", "cent"])
def test_350_ac4_nachsuche_archiviert_nicht(bestand, fall):
    if fall == "gelernt":
        sha = _domain_350(bestand, _text_350(), nennen=False, lernen=True)
    else:
        sha = _domain_350(bestand, _text_350("12,35 EUR"))
    assert main(bestand.cfg + ["nachsuchen"]) == 0
    assert any(q.startswith(f"from:({BILLING}) ") for q in bestand.service.suchen)  # gesucht wurde
    assert sha not in bestand.index()


def test_350_ac11_protokoll_nur_zahlen(bestand, capsys):
    _domain_350(bestand, _text_350())
    capsys.readouterr()
    assert main(bestand.cfg + ["nachsuchen"]) == 0
    aus = capsys.readouterr()
    text = aus.out + aus.err
    for verboten in (BILLING, "domain", "12,34", "12.34", "Order", "DB-2026"):
        assert verboten.lower() not in text.lower(), verboten
    assert re.sub(r"\d+", "N", text).strip().splitlines() == [
        "N offene Zahlungen, N mit bekannter Quelle, N durchsucht, N Mails, N neu archiviert, N offen vorgemerkt"]


@pytest.mark.parametrize("stand", [None, 0, 1])
def test_350_ac6_neuer_erkennungsstand_durchsucht_einmal_neu(bestand, tmp_path, stand):
    alt = {"nachsuche": {"T1": [ADRESSE]}}
    if stand is not None:
        alt[nachsuche.ZUSTAND_ERKENNUNG] = stand
    (tmp_path / "zustand.json").write_text(json.dumps(alt), encoding="utf-8")
    bestand.uhr["heute"] = "2026-03-19"  # Zahltag + VOR + 2: sonst nur neue Adressen
    assert main(bestand.cfg + ["nachsuchen"]) == 0
    assert any(q.startswith(f"from:({ADRESSE}) ") for q in bestand.service.suchen)
    assert bestand.zustand()[nachsuche.ZUSTAND_ERKENNUNG] == nachsuche.ERKENNUNG == 2  # AC-7: Stand 1 neu durchsuchen
    assert bestand.zustand()["nachsuche"] == {"T1": [ADRESSE]}
    bestand.service.suchen.clear()
    assert main(bestand.cfg + ["nachsuchen"]) == 0
    assert bestand.service.suchen == []


def test_350_ac6_probelauf_und_gescheiterter_lauf_speichern_den_stand_nicht(bestand, tmp_path, monkeypatch):
    from belege import cli

    (tmp_path / "zustand.json").write_text(json.dumps({"nachsuche": {"T1": [ADRESSE]}}), encoding="utf-8")
    vorher = (tmp_path / "zustand.json").read_bytes()
    bestand.uhr["heute"] = "2026-03-19"
    assert main(bestand.cfg + ["nachsuchen", "--trocken"]) == 0
    assert bestand.service.suchen and (tmp_path / "zustand.json").read_bytes() == vorher

    def kaputt(*a, **k):
        raise RuntimeError("Postfach weg")

    monkeypatch.setattr(cli.gmail, "importiere", kaputt)
    assert main(bestand.cfg + ["nachsuchen"]) == 1
    assert (tmp_path / "zustand.json").read_bytes() == vorher


# ---- F001: PER_LINK ist nur lockerbar, wenn kein Link eine Datei geliefert hat ---------------------------------------
LINK_TEXT_350 = ("Your invoice is ready\nhttps://portal.domain-beispiel.test/invoice/a1\n"
                 "https://portal.domain-beispiel.test/invoice/b2\nOrder Number: DB-2026-0310\n")


def _link_350(*ergebnisse):
    from belege.eingang import linkabruf

    folge = list(ergebnisse)
    return lambda url: folge.pop(0) if folge else linkabruf.Ergebnis(None, "", "nicht erreichbar")


def _postfach_link_350():
    from test_gmail import FakeGmail, mail_ohne_anhang

    betreff = "Ihre Rechnung steht bereit"
    return FakeGmail({"d1": mail_ohne_anhang(betreff, LINK_TEXT_350)}, {},
                     rohmails={"d1": _eml_350(LINK_TEXT_350, betreff=betreff)})


@pytest.mark.parametrize("erster_ohne_daten", [False, True])
def test_350_f001_link_datei_ohne_beleg_wird_nicht_zur_bestaetigung(tmp_path, erster_ohne_daten):
    from belege.eingang import linkabruf

    leer, datei = linkabruf.Ergebnis(None, "", "nicht erreichbar"), linkabruf.Ergebnis(_scan(), ".pdf", "")
    abruf = _link_350(*([leer, datei] if erster_ohne_daten else [datei]))
    b = _importiere_350(_postfach_link_350(), tmp_path, linkabruf=abruf, bestaetigung=lambda f: True)
    assert b.neu == [] and len(b.unklar) == 1
    if not erster_ohne_daten:
        assert b.unklar[0][1].startswith("Link-Datei: ")


def test_350_f001_linkabruf_ohne_datei_bleibt_lockerbar(tmp_path):
    b = _importiere_350(_postfach_link_350(), tmp_path, linkabruf=_link_350(), bestaetigung=lambda f: True)
    assert len(b.neu) == 1 and b.neu[0].dateiname.endswith(".eml") and b.unklar == []
    ohne = _importiere_350(_postfach_link_350(), tmp_path / "ohne", linkabruf=_link_350(), bestaetigung=None)
    assert ohne.neu == [] and [g for _, g in ohne.unklar] == ["nicht erreichbar"]
