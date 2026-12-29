"""Der tägliche Lauf: Stempel nur nach Erfolg; offene Anhänge entscheidet BuHa (#13), kein GitHub-Issue mehr."""

import os
import re
import subprocess
from pathlib import Path

import pytest

SKRIPT = Path(__file__).parent.parent / "scripts" / "taeglicher-lauf.sh"


def _programm(pfad: Path, inhalt: str) -> None:
    pfad.write_text("#!/bin/bash\n" + inhalt)
    pfad.chmod(0o755)


@pytest.fixture
def lauf(tmp_path):
    (tmp_path / "daten").mkdir()
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    protokoll = tmp_path / "gh.log"
    protokoll.touch()
    _programm(bin_ / "flock", "exit 0\n")
    _programm(bin_ / "timeout", f'echo "timeout $1 $(basename "$2") $3" >> "{protokoll}"; shift; exec "$@"\n')
    _programm(bin_ / "date", 'echo "${TAG:-15}"\n')
    _programm(bin_ / "gh", f'''echo "gh $*" >> "{protokoll}"
exit 1
''')  # #13: jeder Aufruf von gh ist ein Fehler
    _programm(bin_ / "belege", f'''echo "belege $1" >> "{protokoll}"
[ "$1" = "$SCHEITERT" ] && exit "${{CODE:-1}}"
[ "$1" = entscheiden ] && [ -n "$OFFEN" ] && echo "$OFFEN"
exit 0
''')
    stempel = tmp_path / "stempel"

    def starte(**umgebung):
        env = {
            **os.environ, "PATH": f"{bin_}:{os.environ['PATH']}", "BELEGE_ORDNER": str(tmp_path),
            "BELEGE_BEFEHL": str(bin_ / "belege"), "BELEGE_STEMPEL": str(stempel),
            "OFFEN": "", "SCHEITERT": "", "TAG": "15", **umgebung,
        }
        erg = subprocess.run([str(SKRIPT)], env=env, capture_output=True, text=True)
        starte.ausgabe = erg.stdout + erg.stderr
        return erg.returncode, protokoll.read_text(), stempel.exists()

    return starte


def test_erfolg_ohne_offene_stempelt(lauf):
    rc, log, stempel = lauf()
    assert rc == 0 and stempel
    assert "issue create" not in log and "belege pruefen" not in log


@pytest.mark.parametrize("befehl,tag", [("gmail", "15"), ("pruefen", "01")])
def test_fehler_stempelt_nicht(lauf, befehl, tag):
    rc, _, stempel = lauf(SCHEITERT=befehl, TAG=tag)
    assert rc != 0 and not stempel


def test_13_ac14_offene_anhaenge_ohne_gh_und_mit_stempel(lauf):
    rc, log, stempel = lauf(OFFEN="1 Anhang offen")
    assert rc == 0 and stempel
    assert "belege gmail" in log  # archiviert wie bisher
    assert "gh " not in log and "belege entscheiden" not in log  # kein Sammel-Issue, keine Liste dafür


def test_13_ac14_skript_ruft_kein_gh_auf():
    quelle = SKRIPT.read_text(encoding="utf-8")
    assert "melde_offene" not in quelle
    assert not re.search(r"(^|[\s;&|(])gh\s", quelle, re.M)


def test_monatserster_prueft_archiv(lauf):
    rc, log, stempel = lauf(TAG="01")
    assert rc == 0 and stempel and "belege pruefen" in log

# ---- #18 AC-10: Finom-Schritt im Lauf ------------------------------------------------------------------------

def test_finom_fehler_stempelt_nicht(lauf):
    rc, log, stempel = lauf(SCHEITERT="finom")
    assert rc == 1 and not stempel
    aufrufe = [z for z in log.splitlines() if z.startswith("belege ")]
    assert aufrufe[:4] == ["belege gmail", "belege imap", "belege link-nachladen", "belege finom"]  # Gmail und Firmenpostfach (#255) vorher


def test_finom_zugang_abgelaufen_exit_4_ohne_stempel(lauf):
    rc, log, stempel = lauf(SCHEITERT="finom", CODE="4")
    assert rc == 4 and not stempel  # 4 bleibt 4
    assert "belege gmail" in log


def test_finom_nach_gmail_mit_timeout_10m(lauf):
    rc, log, stempel = lauf()
    assert rc == 0 and stempel
    assert "timeout 10m belege finom" in log
    assert log.index("belege gmail") < log.index("belege finom")


# ---- #19 AC-10: Zuordnung im Lauf --------------------------------------------------------------------------------

def test_zuordnen_fehler_stempelt_nicht(lauf):
    rc, log, stempel = lauf(SCHEITERT="zuordnen")
    assert rc == 1 and not stempel
    aufrufe = [z for z in log.splitlines() if z.startswith("belege ")]
    assert aufrufe[:6] == ["belege gmail", "belege imap", "belege link-nachladen", "belege finom",
                          "belege nachsuchen", "belege zuordnen"]  # #159, #255


def test_zuordnen_nach_finom_mit_timeout_15m(lauf):
    rc, log, stempel = lauf()
    assert rc == 0 and stempel
    assert "timeout 15m belege zuordnen" in log
    assert log.index("belege finom") < log.index("belege zuordnen")


# ---- #159 AC-10: gezielte Nachsuche im Lauf ----------------------------------------------------------------------

def test_159_ac10_nachsuchen_zwischen_finom_und_zuordnen(lauf):
    rc, log, stempel = lauf()
    assert rc == 0 and stempel
    assert "timeout 30m belege nachsuchen" in log
    assert log.index("belege finom") < log.index("belege nachsuchen") < log.index("belege zuordnen")


def test_159_ac10_nachsuchen_fehler_stempelt_nicht(lauf):
    rc, log, stempel = lauf(SCHEITERT="nachsuchen")
    assert rc != 0 and not stempel
    assert "belege zuordnen" not in log


# ---- #260 AC-10: ein Fehler des Firmenpostfachs hält die übrigen Schritte nicht an ----------------------------

@pytest.mark.parametrize("code", ["1", "124"], ids=["fehler", "zeitgrenze"])
def test_260_ac10_imap_fehler_laesst_die_uebrigen_schritte_laufen_ohne_stempel(lauf, code):
    rc, log, stempel = lauf(SCHEITERT="imap", CODE=code, TAG="01")
    assert rc == 1 and not stempel
    aufrufe = [z for z in log.splitlines() if z.startswith("belege ")]
    assert aufrufe == ["belege gmail", "belege imap", "belege link-nachladen", "belege finom", "belege nachsuchen", "belege zuordnen",
                       "belege kontieren", "belege relevanz", "belege recherche", "belege mailfassungen", "belege pruefen"]


def test_260_ac10_imap_fehler_meldet_kein_erfolgsstempel(lauf):
    rc, _, stempel = lauf(SCHEITERT="imap")
    assert rc == 1 and not stempel
    assert "Firmenpostfach nicht gelesen, kein Erfolgsstempel." in lauf.ausgabe
    assert "Lauf erfolgreich." not in lauf.ausgabe


def test_260_ac10_gmail_fehler_haelt_den_lauf_sofort_an(lauf):
    rc, log, stempel = lauf(SCHEITERT="gmail")
    assert rc == 1 and not stempel
    assert [z for z in log.splitlines() if z.startswith("belege ")] == ["belege gmail"]


# ---- #178: Belegrecherche im Lauf ---------------------------------------------------------------------------------

def test_178_recherche_nach_zuordnen_und_relevanz_mit_timeout_60m(lauf):
    rc, log, stempel = lauf(TAG="01")
    assert rc == 0 and stempel
    assert "timeout 60m belege recherche" in log
    assert log.index("belege zuordnen") < log.index("belege relevanz") < log.index("belege recherche")
    assert log.index("belege recherche") < log.index("belege pruefen")


def test_178_recherche_fehler_stempelt_nicht(lauf):
    rc, _, stempel = lauf(SCHEITERT="recherche")
    assert rc != 0 and not stempel


# ---- #438: Link-Nachladen im Lauf ---------------------------------------------------------------------------------

def test_438_link_nachladen_nach_imap_vor_zuordnen_ohne_meldung_abgelaufener_links(lauf):
    rc, log, stempel = lauf()
    assert rc == 0 and stempel
    aufrufe = [z for z in log.splitlines() if z.startswith("belege ")]
    assert aufrufe.index("belege link-nachladen") == aufrufe.index("belege imap") + 1
    assert aufrufe.index("belege link-nachladen") < aufrufe.index("belege zuordnen")
    assert re.search(r"^timeout \S+ belege link-nachladen\b", log, re.M)
    assert "belege link-nachladen" in SKRIPT.read_text(encoding="utf-8") and "--still" in SKRIPT.read_text(encoding="utf-8")


@pytest.mark.parametrize("code", ["1", "124"], ids=["fehler", "zeitgrenze"])
def test_438_link_nachladen_fehler_laesst_den_lauf_weiterlaufen_ohne_stempel(lauf, code):
    rc, log, stempel = lauf(SCHEITERT="link-nachladen", CODE=code)
    assert rc == 1 and not stempel
    aufrufe = [z for z in log.splitlines() if z.startswith("belege ")]
    assert "belege zuordnen" in aufrufe and aufrufe[-1] == "belege mailfassungen"
    assert "Lauf erfolgreich." not in lauf.ausgabe and "Link-Nachladen" in lauf.ausgabe
