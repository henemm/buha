"""#163: Unklare Anhänge von Claude auf Relevanz für die Buchhaltung prüfen lassen
(docs/specs/eingang/unklare-anhaenge-relevanz.md, AC-1 bis AC-3, AC-10, AC-12).

Schnittstelle (belege.relevanz):
- `Stufe(modell="sonnet", zeitgrenze=120, aufruf=None)`; `stufe.beurteile(fund, grund) -> Urteil`.
- `Urteil(urteil, begruendung, gelesen)`: `urteil` ist SICHER_IRRELEVANT ("sicher_irrelevant") oder MOEGLICH ("moeglich");
  `gelesen` ist False bei jedem Fehler (dann keine Marke, der nächste Lauf fragt erneut).
- `aufruf(befehl, *, eingabe, zeitgrenze, env)` startet `claude -p` (Eingabe über stdin) und gibt ein
  `subprocess.CompletedProcess` zurück; ohne `aufruf` gilt `relevanz.rufe`, zur Zeit des Aufrufs nachgeschlagen.
- `gmail.importiere(..., relevanz=stufe)` legt die UNKLAR-Funde der Stufe vor; `Bericht.relevanz`: Prüfsumme -> Urteil;
  `vorlage.aktualisiere` übernimmt das Urteil in die Merkliste.
Nur erfundene Mails; `claude` ist immer eine Attrappe (conftest.FakeClaude), nie das echte Programm.
"""

import logging
import os
import subprocess
from datetime import date

import pytest

from belege.archiv import LokalesArchiv
from belege.eingang import gmail
from belege.erkennung import Regeln
from conftest import GRUSS_BEGRUENDUNG, GRUSS_JPG, MOEGLICH_BEGRUENDUNG, FakeClaude, claude_antwort, text_pdf
from test_gmail import FakeGmail, b64, nachricht

GRUSS_VON = "Tante Erna <erna@familie.example>"
REGEL_GRUND = "Bild, Text nicht lesbar"
NICHT_ERREICHBAR, NICHT_LESBAR = "Modell nicht erreichbar", "Antwort nicht lesbar"


def gruss_fund(**anders) -> gmail.Fund:
    werte = dict(mail_id="m1", teil_id="1", dateiname="IMG_1.jpg", daten=GRUSS_JPG, empfangen="2026-12-24T09:00:00+00:00",
                 info={"von": GRUSS_VON, "betreff": "Weihnachtsgrüße", "datum": "Thu, 24 Dec 2026 10:00:00 +0100",
                       "message_id": None}, massenmail=False)
    werte.update(anders)
    return gmail.Fund(**werte)


def gruss_mail(betreff="Weihnachtsgrüße", dateiname="IMG_1.jpg", daten=GRUSS_JPG, von=GRUSS_VON) -> dict:
    m = nachricht(betreff, [{"partId": "1", "mimeType": "image/jpeg", "filename": dateiname, "body": {"data": b64(daten)}}])
    m["payload"]["headers"][0]["value"] = von  # From
    return m


def lauf(service, archiv, tmp_path, stufe):
    return gmail.importiere(service, archiv, suche="label:Belege", seit=date(2026, 12, 20), endungen=["pdf", "jpg", "png"],
                            min_bildgroesse_kb=30, index_pfad=tmp_path / "m.jsonl", regeln=Regeln(), relevanz=stufe)


def eintrag_nach_lauf(tmp_path, claude, zustand=None):
    """Ein Lauf mit der Grußmail, danach die Merkliste wie in `belege gmail`."""
    from belege import relevanz, vorlage

    service, archiv = FakeGmail({"m1": gruss_mail()}, {}), LokalesArchiv(tmp_path / "archiv")
    b = lauf(service, archiv, tmp_path, relevanz.Stufe(aufruf=claude))
    zustand = {} if zustand is None else zustand
    vorlage.aktualisiere(zustand, b, archiv)
    return b, zustand, zustand["anhaenge"][gmail.sha256(GRUSS_JPG)], archiv


# ---- AC-1 ------------------------------------------------------------------------------------------------------

def test_relevanz_ac1_sicher_irrelevant_mit_begruendung():
    from belege import relevanz

    claude = FakeClaude(claude_antwort("sicher_irrelevant", GRUSS_BEGRUENDUNG))
    urteil = relevanz.Stufe(aufruf=claude).beurteile(gruss_fund(), REGEL_GRUND)
    assert (relevanz.SICHER_IRRELEVANT, relevanz.MOEGLICH) == ("sicher_irrelevant", "moeglich")
    assert (urteil.urteil, urteil.begruendung, urteil.gelesen) == (relevanz.SICHER_IRRELEVANT, GRUSS_BEGRUENDUNG, True)
    assert len(claude.aufrufe) == 1


def test_relevanz_ac1_lauf_laesst_automatisch_weg_und_archiviert_nichts(tmp_path):
    from belege import vorlage

    b, _, e, archiv = eintrag_nach_lauf(tmp_path, FakeClaude(claude_antwort("sicher_irrelevant", GRUSS_BEGRUENDUNG)))
    assert not b.neu and list(archiv.liste("")) == []
    assert e["stand"] == vorlage.WEGLASSEN and e["automatisch"] is True and e["modell_grund"] == GRUSS_BEGRUENDUNG
    assert e["entschieden_am"] and e["relevanz_geprueft"]
    assert e["grund"] == REGEL_GRUND and e["dateiname"] == "IMG_1.jpg"  # die Angaben der Regeln bleiben


# ---- AC-2 ------------------------------------------------------------------------------------------------------

def test_relevanz_ac2_moeglich_bleibt_offen_mit_marke(tmp_path):
    from belege import relevanz, vorlage

    antwort = claude_antwort("moeglich", MOEGLICH_BEGRUENDUNG)
    urteil = relevanz.Stufe(aufruf=FakeClaude(antwort)).beurteile(gruss_fund(), REGEL_GRUND)
    assert (urteil.urteil, urteil.begruendung, urteil.gelesen) == (relevanz.MOEGLICH, MOEGLICH_BEGRUENDUNG, True)

    b, _, e, archiv = eintrag_nach_lauf(tmp_path, FakeClaude(antwort))
    assert e["stand"] == vorlage.OFFEN and e["relevanz_geprueft"]
    assert not e.get("automatisch") and "entschieden_am" not in e
    assert not b.neu and list(archiv.liste("")) == []


# ---- AC-3 ------------------------------------------------------------------------------------------------------

FEHLER = {
    "kein-json": (claude_antwort(roh="Das sieht privat aus."), NICHT_LESBAR),
    "ohne-begruendung": (claude_antwort(roh='{"urteil": "sicher_irrelevant"}'), NICHT_LESBAR),
    "leere-begruendung": (claude_antwort("sicher_irrelevant", "   "), NICHT_LESBAR),
    "unbekannter-wert": (claude_antwort("vielleicht", "Schwer zu sagen."), NICHT_LESBAR),
    "ausgabe-kein-json": (claude_antwort(ausgabe="Fehler: unerwartete Ausgabe"), NICHT_LESBAR),
    "zeitgrenze": (subprocess.TimeoutExpired(["claude", "-p"], 120), NICHT_ERREICHBAR),
    "exit-code-1": (claude_antwort("sicher_irrelevant", GRUSS_BEGRUENDUNG, code=1), NICHT_ERREICHBAR),
    "programm-fehlt": (FileNotFoundError(2, "No such file or directory", "claude"), NICHT_ERREICHBAR),
    "nicht-angemeldet": (claude_antwort(roh="Invalid API key · Please run /login", code=1, fehler=True), NICHT_ERREICHBAR),
}


@pytest.mark.parametrize("antwort, begruendung", FEHLER.values(), ids=FEHLER.keys())
def test_relevanz_ac3_fehler_zaehlt_als_moeglich_ohne_marke(antwort, begruendung):
    from belege import relevanz

    urteil = relevanz.Stufe(aufruf=FakeClaude(antwort)).beurteile(gruss_fund(), REGEL_GRUND)  # wirft nicht
    assert (urteil.urteil, urteil.begruendung, urteil.gelesen) == (relevanz.MOEGLICH, begruendung, False)


@pytest.mark.parametrize("antwort", [a for a, _ in FEHLER.values()], ids=FEHLER.keys())
def test_relevanz_ac3_lauf_bricht_nicht_ab_naechster_lauf_fragt_erneut(tmp_path, antwort):
    from belege import vorlage

    b, zustand, e, archiv = eintrag_nach_lauf(tmp_path, FakeClaude(antwort))
    assert e["stand"] == vorlage.OFFEN and "relevanz_geprueft" not in e and not e.get("automatisch")
    assert not b.neu and list(archiv.liste("")) == []
    # der nächste Lauf versucht es erneut, diesmal mit einer Antwort
    claude = FakeClaude(claude_antwort("sicher_irrelevant", GRUSS_BEGRUENDUNG))
    _, _, e, _ = eintrag_nach_lauf(tmp_path, claude, zustand)
    assert len(claude.aufrufe) == 1
    assert e["stand"] == vorlage.WEGLASSEN and e["automatisch"] is True and e["modell_grund"] == GRUSS_BEGRUENDUNG


# ---- AC-10 -----------------------------------------------------------------------------------------------------

def _werte(befehl: list[str], schalter: tuple[str, ...]) -> list[str]:
    return [befehl[i + 1] for i, x in enumerate(befehl[:-1]) if x in schalter]


def test_relevanz_ac10_aufruf_nur_read_ohne_schluessel_ordner_danach_weg(monkeypatch):
    from belege import relevanz

    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-erfunden-0000")
    claude = FakeClaude(claude_antwort("sicher_irrelevant", GRUSS_BEGRUENDUNG))
    relevanz.Stufe(aufruf=claude).beurteile(gruss_fund(), REGEL_GRUND)
    (a,) = claude.aufrufe
    befehl = a.befehl
    assert os.path.basename(befehl[0]) == "claude"
    assert "-p" in befehl and "--no-session-persistence" in befehl
    assert befehl[befehl.index("--settings") + 1] == '{"outputStyle":"default"}'  # #497: Stil der Einstellung aus
    assert _werte(befehl, ("--output-format",)) == ["json"]
    assert _werte(befehl, ("--model",)) == ["sonnet"]  # Vorgabe
    assert _werte(befehl, ("--allowedTools", "--allowed-tools")) == ["Read"]  # nur Read, keine Shell
    assert not any("Bash" in x or "dangerously" in x or "bypassPermissions" in x for x in befehl)
    assert not any("sk-ant" in x or "api-key" in x.lower() for x in befehl)  # kein API-Schlüssel
    assert a.env is not None and "ANTHROPIC_API_KEY" not in a.env and "sk-ant-erfunden-0000" not in a.env.values()
    assert a.zeitgrenze == 120  # Vorgabe
    # das Bild liegt im frisch angelegten Wegwerf-Ordner, sonst nichts; danach ist der Ordner gelöscht
    assert _werte(befehl, ("--add-dir",)) == [str(a.ordner)]
    assert a.dateien is not None and list(a.dateien.values()) == [GRUSS_JPG]
    assert not a.ordner.exists()
    # die Eingabe nennt Absender, Betreff, Dateiname und den Grund der Regeln
    for teil in (GRUSS_VON, "Weihnachtsgrüße", "IMG_1.jpg", REGEL_GRUND):
        assert teil in a.eingabe, teil


def test_relevanz_ac10_modell_und_zeitgrenze_aus_der_stufe():
    from belege import relevanz

    claude = FakeClaude()
    relevanz.Stufe(modell="haiku", zeitgrenze=7, aufruf=claude).beurteile(gruss_fund(), REGEL_GRUND)
    assert _werte(claude.aufrufe[0].befehl, ("--model",)) == ["haiku"] and claude.aufrufe[0].zeitgrenze == 7


@pytest.mark.parametrize("antwort", [subprocess.TimeoutExpired(["claude"], 120), PermissionError("kaputt"),
                                     claude_antwort(code=1), claude_antwort(roh="kein JSON")],
                         ids=["zeitgrenze", "oserror", "exit-code-1", "nicht-lesbar"])
def test_relevanz_ac10_wegwerf_ordner_auch_nach_fehler_geloescht(antwort):
    from belege import relevanz

    claude = FakeClaude(antwort)
    relevanz.Stufe(aufruf=claude).beurteile(gruss_fund(), REGEL_GRUND)
    assert claude.aufrufe[0].ordner is not None and not claude.aufrufe[0].ordner.exists()


def test_relevanz_ac10_mail_ohne_anhang_nur_betreff_und_text_gekuerzt():
    from belege import relevanz

    text = "Liebe Grüße aus dem Schnee, bis bald!\n" + "x" * 5000 + "ENDE-MARKE"
    fund = gruss_fund(teil_id="mail", dateiname="Mail_2026-12-24_Weihnachtsgruesse.eml", daten=b"From: erfunden\n\n" +
                      text.encode(), text=text)
    claude = FakeClaude()
    relevanz.Stufe(aufruf=claude).beurteile(fund, "Belegwort ohne Betrag oder Nummer")
    a = claude.aufrufe[0]
    assert not a.dateien  # keine Datei zum Lesen, nur Betreff und Text
    assert "Weihnachtsgrüße" in a.eingabe and "Liebe Grüße aus dem Schnee" in a.eingabe
    assert "ENDE-MARKE" not in a.eingabe  # Mailtext gekürzt (4000 Zeichen)


def test_relevanz_ac10_text_pdf_text_gekuerzt_in_der_eingabe():
    from belege import relevanz

    text = "ANFANG Angebot für Visitenkarten " + "y" * 9000 + " ENDE-MARKE"
    fund = gruss_fund(dateiname="angebot.pdf", daten=text_pdf(["Angebot fuer Visitenkarten"]), text=text)
    claude = FakeClaude()
    relevanz.Stufe(aufruf=claude).beurteile(fund, "Belegmerkmal ohne Betrag")
    assert "ANFANG Angebot für Visitenkarten" in claude.aufrufe[0].eingabe
    assert "ENDE-MARKE" not in claude.aufrufe[0].eingabe


def test_relevanz_ac10_ohne_aufruf_gilt_relevanz_rufe(monkeypatch):
    from belege import relevanz

    claude = FakeClaude(claude_antwort("sicher_irrelevant", GRUSS_BEGRUENDUNG))
    monkeypatch.setattr(relevanz, "rufe", claude)  # zur Zeit des Aufrufs nachgeschlagen, nicht beim Bau der Stufe
    assert relevanz.Stufe().beurteile(gruss_fund(), REGEL_GRUND).urteil == relevanz.SICHER_IRRELEVANT
    assert len(claude.aufrufe) == 1


def test_relevanz_ac10_rufe_startet_das_programm_mit_eingabe_und_zeitgrenze(tmp_path, _kein_echtes_claude):
    """Der echte Aufrufer mit einem erfundenen Programm `claude` (nie das echte): Eingabe über stdin, Zeitgrenze."""
    rufe = _kein_echtes_claude
    assert rufe is not None
    programm = tmp_path / "claude"
    programm.write_text('#!/bin/bash\ncat > "$(dirname "$0")/stdin"\n'
                        'echo \'{"type": "result", "is_error": false, "result": "ok"}\'\n')
    programm.chmod(0o755)
    erg = rufe([str(programm), "-p"], eingabe="Erfundene Eingabe", zeitgrenze=10, env={"PATH": os.environ["PATH"]})
    assert erg.returncode == 0 and '"result": "ok"' in erg.stdout
    assert (tmp_path / "stdin").read_text() == "Erfundene Eingabe"
    programm.write_text("#!/bin/bash\nexec sleep 5\n")
    with pytest.raises(subprocess.TimeoutExpired):
        rufe([str(programm), "-p"], eingabe="", zeitgrenze=0.5, env={"PATH": os.environ["PATH"]})


# ---- AC-12 -----------------------------------------------------------------------------------------------------

PRIVAT_VON = "Erika Mustermann <erika.mustermann@privat.example>"
PRIVAT_DATEI, PRIVAT_BETREFF, PRIVAT_INHALT = "Familienfest_Erika.jpg", "Fotos vom Familienfest", "INHALT-GEHEIM-4711"
PRIVAT = ("Erika Mustermann", "erika.mustermann@privat.example", PRIVAT_DATEI, PRIVAT_BETREFF, PRIVAT_INHALT)
PRIVAT_JPG = b"\xff\xd8\xff\xe0" + PRIVAT_INHALT.encode() + b"\x03" * (40 * 1024)
ECHO = f"Fehler bei {PRIVAT_DATEI} von {PRIVAT_VON}, {PRIVAT_BETREFF}: {PRIVAT_INHALT}"

PRIVATE_FEHLER = {
    "exit-code-1": claude_antwort(ausgabe=ECHO, code=1),
    "zeitgrenze": subprocess.TimeoutExpired(["claude", "-p", PRIVAT_DATEI], 120, output=ECHO),
    "programm-fehlt": FileNotFoundError(2, ECHO, PRIVAT_DATEI),
    "nicht-lesbar": claude_antwort(roh=ECHO),
    "unbekannter-wert": claude_antwort("vielleicht", ECHO),
}


@pytest.mark.parametrize("antwort", PRIVATE_FEHLER.values(), ids=PRIVATE_FEHLER.keys())
def test_relevanz_ac12_fehler_ohne_absender_dateiname_inhalt(tmp_path, caplog, capsys, antwort):
    from belege import relevanz, vorlage

    caplog.set_level(logging.DEBUG)
    fund = gruss_fund(dateiname=PRIVAT_DATEI, daten=PRIVAT_JPG,
                      info={"von": PRIVAT_VON, "betreff": PRIVAT_BETREFF, "datum": None, "message_id": None})
    urteil = relevanz.Stufe(aufruf=FakeClaude(antwort)).beurteile(fund, REGEL_GRUND)
    assert urteil.begruendung in (NICHT_ERREICHBAR, NICHT_LESBAR) and not urteil.gelesen  # nur die Art des Fehlers

    # derselbe Fehler im Lauf
    service, archiv = FakeGmail({"m1": gruss_mail(PRIVAT_BETREFF, PRIVAT_DATEI, PRIVAT_JPG, PRIVAT_VON)}, {}), \
        LokalesArchiv(tmp_path / "archiv")
    b = lauf(service, archiv, tmp_path, relevanz.Stufe(aufruf=FakeClaude(antwort)))
    zustand = {}
    vorlage.aktualisiere(zustand, b, archiv)
    assert [a["stand"] for a in zustand["anhaenge"].values()] == [vorlage.OFFEN]

    aus = capsys.readouterr()
    gemeldet = "\n".join([caplog.text, aus.out, aus.err, urteil.begruendung,
                          *(u.begruendung for u in b.relevanz.values())])
    for teil in PRIVAT:
        assert teil not in gemeldet, teil


# ==== #359: Kurzfassung und Satz „was zu tun ist“ in derselben Antwort (docs/specs/fast/anhang-kurzfassung.md) ==========

def _mit_kurzfassung(urteil="moeglich", kurzfassung=None, vorschlag=None, **weitere):  # #457: Modell liefert keinen Satz mehr
    import json

    innen = {"urteil": urteil, "begruendung": MOEGLICH_BEGRUENDUNG, **weitere}
    if kurzfassung is not None:
        innen["kurzfassung"] = kurzfassung
    if vorschlag is not None:
        innen["vorschlag"] = vorschlag
    return claude_antwort(roh=json.dumps(innen, ensure_ascii=False))


KURZ_DRUCKEREI = {"an": "Beispiel Druckerei GmbH", "wofuer": "Visitenkarten, 500 Stück", "betrag": "89,25 EUR",
                  "datum": "2026-12-21", "nummer": "RV-2026-17"}


def test_kurzfassung_ac1_antwort_traegt_kurzfassung_und_satz():
    from belege import relevanz

    u = relevanz.Stufe(aufruf=FakeClaude(_mit_kurzfassung(kurzfassung=KURZ_DRUCKEREI))).beurteile(gruss_fund(), REGEL_GRUND)
    assert u.gelesen and u.urteil == relevanz.MOEGLICH
    assert u.kurzfassung == KURZ_DRUCKEREI and not hasattr(u, "vorschlag")


def test_kurzfassung_ac1_anweisung_verlangt_die_felder():
    from belege import relevanz

    for feld in ('"kurzfassung"', '"an"', '"wofuer"', '"betrag"', '"datum"', '"nummer"'):
        assert feld in relevanz.ANWEISUNG
    assert '"vorschlag"' not in relevanz.ANWEISUNG  # #457: keine Handlungsanweisung vom Modell


def test_kurzfassung_ac1_lauf_speichert_am_eintrag(tmp_path):
    claude = FakeClaude(_mit_kurzfassung(kurzfassung=KURZ_DRUCKEREI))
    _, _, e, _ = eintrag_nach_lauf(tmp_path, claude)
    assert e["stand"] == "offen" and e["relevanz_geprueft"]
    assert e["kurzfassung"] == KURZ_DRUCKEREI and "vorschlag" not in e and e["kurzfassung_am"]


def test_kurzfassung_ac2_ohne_kurzfassung_bleibt_urteil_gueltig():
    from belege import relevanz

    u = relevanz.Stufe(aufruf=FakeClaude(claude_antwort("moeglich", MOEGLICH_BEGRUENDUNG))).beurteile(gruss_fund(), "x")
    assert u.gelesen and u.urteil == relevanz.MOEGLICH and u.kurzfassung == {}


@pytest.mark.parametrize("kurzfassung", ["kein Objekt", ["Liste"], 17])
def test_kurzfassung_ac2_kurzfassung_falscher_art_bleibt_urteil_gueltig(kurzfassung):
    from belege import relevanz

    u = relevanz.Stufe(aufruf=FakeClaude(_mit_kurzfassung(kurzfassung=kurzfassung, vorschlag=None))).beurteile(
        gruss_fund(), "x")
    assert u.gelesen and u.kurzfassung == {}


def test_kurzfassung_ac2_ungueltige_felder_fehlen_links_ersetzt():
    from belege import relevanz

    kurz = {"an": "Beispiel\n  Druckerei https://druckerei.beispiel/re?id=1 GmbH", "wofuer": "x" * 121,
            "betrag": "", "datum": "gestern", "nummer": None, "fremd": "nicht verlangt"}
    u = relevanz.Stufe(aufruf=FakeClaude(_mit_kurzfassung(kurzfassung=kurz, vorschlag="y" * 201))).beurteile(
        gruss_fund(), "x")
    assert u.gelesen and u.kurzfassung == {"an": "Beispiel Druckerei [Link] GmbH"}


def test_kurzfassung_ac2_datum_nur_gueltig_iso():
    from belege import relevanz

    for datum, erwartet in (("2026-12-21", "2026-12-21"), ("2026-02-30", None), ("21.12.2026", None), (20261221, None)):
        u = relevanz.Stufe(aufruf=FakeClaude(_mit_kurzfassung(kurzfassung={"datum": datum}))).beurteile(gruss_fund(), "x")
        assert u.kurzfassung.get("datum") == erwartet


def test_kurzfassung_ac2_fehler_setzt_nichts(tmp_path):
    _, _, e, _ = eintrag_nach_lauf(tmp_path, FakeClaude(claude_antwort(code=1)))
    assert not any(k in e for k in ("relevanz_geprueft", "kurzfassung", "vorschlag", "kurzfassung_am"))
