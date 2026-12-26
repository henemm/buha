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
