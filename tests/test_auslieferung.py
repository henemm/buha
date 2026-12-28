"""Auslieferung nach grünen Tests (#51): scripts/auslieferung.sh, geprüft mit echtem Wegwerf-Git.

Schnittstelle, die das Skript erfüllen muss (Spec docs/specs/fast/buha-auslieferung.md):

    bash scripts/auslieferung.sh            # ohne Argumente, Cron alle 5 Minuten

Umgebungsvariablen (alle mit Standard für den Betrieb, in Tests gesetzt):

    AUSLIEFERUNG_REPO       Klon, der ausgeliefert wird. Standard: Ordner über scripts/
    AUSLIEFERUNG_STEMPEL    Erfolgsstempel. Standard: ~/backups/buha-auslieferung.success
    AUSLIEFERUNG_MELDEN     Telegram-Skript. Standard: ~/henemm-infra/scripts/notify-telegram.sh
                            Aufruf: "$AUSLIEFERUNG_MELDEN" --topic actions "<Text, höchstens 3 Zeilen>"
    AUSLIEFERUNG_WARTEZEIT  Sekunden je Dienst für /api/gesundheit. Standard: 30.
                            0 heißt: genau ein Versuch.

Exit-Code: 0 bei Erfolg, nichts Neuem, Warten auf Tests, Pause und Fenster; 1 bei einem Fehler
(roter Commit, gescheitertes Einspielen, lokale Änderung, anderer Zweig, GitHub nicht erreichbar).

Alles Weitere relativ zum Klon: daten/auslieferung/ausgeliefert, daten/auslieferung/gescheitert
(je eine Zeile mit dem vollen Commit), Pause daten/auslieferung.aus, Sperre daten/lauf.lock
(flock -n). Befehle, die das Skript über PATH aufruft und die hier nachgebaut sind: gh, sudo,
curl, flock, date. git ist echt. Im Klon: .venv/bin/pip und .venv/bin/belege (Attrappen).

- gh run list --workflow Tests --commit <sha> --event push -L 1 --json status,conclusion
  (mit oder ohne --jq; die Attrappe wendet --jq mit echtem jq an).
- sudo systemctl restart buha buha-abnahme (ein Aufruf für beide Dienste).
- curl auf http://127.0.0.1:8437/api/gesundheit und http://127.0.0.1:8438/api/gesundheit;
  gesund ist Antwort 200 mit "ok": true. Die Attrappe versteht -o und -w '%{http_code}'.
- date: die Attrappe ersetzt %H durch die gesteuerte UTC-Stunde, sonst echtes date.
- Die Warnung nennt den Commit (mindestens die ersten 7 Zeichen) und den Grund mit einem dieser
  Wörter: "pip", "Rauchtest", "Neustart", "Gesundheit" (Einspielen) bzw. "rot" (Tests).

Die Attrappen für pip, belege, sudo und curl schlagen fehl, wenn der Klon gerade auf dem Commit
steht, der in *_SCHEITERT_BEI bzw. CURL_KRANK_BEI genannt ist; so zeigt das Protokoll, mit
welchem Stand die Dienste nach der Rücknahme laufen.
"""

import json
import os
import subprocess
from pathlib import Path

import pytest

SKRIPT = Path(__file__).parent.parent / "scripts" / "auslieferung.sh"

GIT_UMGEBUNG = {
    "GIT_AUTHOR_NAME": "Test", "GIT_AUTHOR_EMAIL": "test@example.com",
    "GIT_COMMITTER_NAME": "Test", "GIT_COMMITTER_EMAIL": "test@example.com",
    "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
}


def _programm(pfad: Path, inhalt: str) -> None:
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.write_text("#!/bin/bash\n" + inhalt)
    pfad.chmod(0o755)


def _git(ordner: Path, *args: str) -> str:
    erg = subprocess.run(["git", "-C", str(ordner), *args], capture_output=True, text=True,
                         env={**os.environ, **GIT_UMGEBUNG}, check=True)
    return erg.stdout.strip()


# Gemeinsamer Kopf der Attrappen: protokolliert "<name> <args> @<HEAD des Klons>".
_KOPF = 'kopf=$(git -C "$AUSLIEFERUNG_REPO" rev-parse HEAD 2>/dev/null)\n'

GH = r'''
echo "gh $*" >> "$PROTOKOLL/gh.log"
[ "$GH_ZUSTAND" = fehler ] && { echo "error connecting to api.github.com" >&2; exit 1; }
[ "$1 $2" = "run list" ] || exit 1
zustand="$GH_ZUSTAND"; commit=""
args=("$@")
for i in "${!args[@]}"; do [ "${args[$i]}" = "--commit" ] && commit="${args[$((i+1))]}"; done
for p in ${GH_ZUSTAENDE//,/ }; do [ "${p%%=*}" = "$commit" ] && zustand="${p#*=}"; done
case "$zustand" in
  success) json='[{"status":"completed","conclusion":"success"}]' ;;
  failure) json='[{"status":"completed","conclusion":"failure"}]' ;;
  in_progress) json='[{"status":"in_progress","conclusion":""}]' ;;
  leer) json='[]' ;;
  *) json="[{\"status\":\"completed\",\"conclusion\":\"$zustand\"}]" ;;
esac
jqausdruck=""
while [ $# -gt 0 ]; do
  [ "$1" = "--jq" ] && { jqausdruck="$2"; shift; }
  case "$1" in --jq=*) jqausdruck="${1#--jq=}" ;; esac
  shift
done
if [ -n "$jqausdruck" ]; then echo "$json" | jq -r "$jqausdruck"; else echo "$json"; fi
'''

SUDO = _KOPF + r'''
echo "sudo $* @$kopf" >> "$PROTOKOLL/sudo.log"
[ -n "$SUDO_SCHEITERT_BEI" ] && [ "$kopf" = "$SUDO_SCHEITERT_BEI" ] && { echo "Job failed" >&2; exit 1; }
exit 0
'''

CURL = _KOPF + r'''
url=""; ausgabe=""; format=""
while [ $# -gt 0 ]; do
  case "$1" in
    -o|--output) ausgabe="$2"; shift ;;
    -w|--write-out) format="$2"; shift ;;
    http*) url="$1" ;;
  esac
  shift
done
echo "curl $url @$kopf" >> "$PROTOKOLL/curl.log"
if [ -n "$CURL_KRANK_BEI" ] && [ "$kopf" = "$CURL_KRANK_BEI" ]; then
  echo "curl: (7) Failed to connect" >&2; exit 7
fi
koerper='{"ok": true}'
if [ -n "$ausgabe" ]; then printf '%s' "$koerper" > "$ausgabe"; else printf '%s' "$koerper"; fi
[ -n "$format" ] && printf '%s' "${format//%\{http_code\}/200}"
exit 0
'''

FLOCK = r'''
echo "flock $*" >> "$PROTOKOLL/flock.log"
[ "$SPERRE_BELEGT" = 1 ] && exit 1
exit 0
'''

DATE = r'''
args=()
for a in "$@"; do args+=("${a//%H/$STUNDE}"); done
exec /bin/date "${args[@]}"
'''

MELDEN = r'''
python3 -c 'import json, sys; print(json.dumps(sys.argv[1:]))' "$@" >> "$PROTOKOLL/meldungen.log"
'''

PIP = _KOPF + r'''
echo "pip $* @$kopf" >> "$PROTOKOLL/pip.log"
[ -n "$PIP_SCHEITERT_BEI" ] && [ "$kopf" = "$PIP_SCHEITERT_BEI" ] && [ -n "$PIP_LOCK" ] && touch "$AUSLIEFERUNG_REPO/.git/index.lock"
[ -n "$PIP_SCHEITERT_BEI" ] && [ "$kopf" = "$PIP_SCHEITERT_BEI" ] && { echo "ERROR: pip failed" >&2; exit 1; }
exit 0
'''

BELEGE = _KOPF + r'''
echo "belege $* @$kopf" >> "$PROTOKOLL/belege.log"
[ -n "$BELEGE_SCHEITERT_BEI" ] && [ "$kopf" = "$BELEGE_SCHEITERT_BEI" ] && { echo "Traceback" >&2; exit 1; }
exit 0
'''


class Umgebung:
    def __init__(self, tmp_path: Path):
        self.tmp = tmp_path
        self.ursprung = tmp_path / "ursprung.git"
        self.arbeit = tmp_path / "arbeit"
        self.klon = tmp_path / "klon"
        self.protokoll = tmp_path / "protokoll"
        self.protokoll.mkdir()
        self.stempel = tmp_path / "home" / "backups" / "buha-auslieferung.success"
        self.stempel.parent.mkdir(parents=True)
        self.bin = tmp_path / "bin"
        self.melden = tmp_path / "notify-telegram.sh"

        git_env = {**os.environ, **GIT_UMGEBUNG}
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(self.ursprung)],
                       check=True, env=git_env)
        subprocess.run(["git", "init", "-q", "-b", "main", str(self.arbeit)], check=True, env=git_env)
        _git(self.arbeit, "remote", "add", "origin", str(self.ursprung))
        # wie im echten Repo: daten/, .venv/ und .claude/ (Sitzungsschalter, #388) sind ausgenommen
        (self.arbeit / ".gitignore").write_text("daten/\n.venv/\n.claude/\n")
        (self.arbeit / "README.md").write_text("Erfundener Stand 1\n")
        _git(self.arbeit, "add", ".")
        _git(self.arbeit, "commit", "-q", "-m", "Stand 1")
        _git(self.arbeit, "push", "-q", "origin", "main")
        subprocess.run(["git", "clone", "-q", "-b", "main", str(self.ursprung), str(self.klon)],
                       check=True, env=git_env)
        self.alt = _git(self.klon, "rev-parse", "HEAD")
        (self.klon / "daten" / "auslieferung").mkdir(parents=True)
        self.ausgeliefert = self.klon / "daten" / "auslieferung" / "ausgeliefert"
        self.gescheitert = self.klon / "daten" / "auslieferung" / "gescheitert"
        self.rot = self.klon / "daten" / "auslieferung" / "rot"
        self.ausgeliefert.write_text(self.alt + "\n")

        for name, inhalt in (("gh", GH), ("sudo", SUDO), ("curl", CURL), ("flock", FLOCK),
                             ("date", DATE)):
            _programm(self.bin / name, inhalt)
        _programm(self.melden, MELDEN)
        _programm(self.klon / ".venv" / "bin" / "pip", PIP)
        _programm(self.klon / ".venv" / "bin" / "belege", BELEGE)

    def neuer_stand(self, text: str = "Erfundener Stand 2") -> str:
        (self.arbeit / "README.md").write_text(text + "\n")
        _git(self.arbeit, "commit", "-q", "-am", text)
        _git(self.arbeit, "push", "-q", "origin", "main")
        return _git(self.arbeit, "rev-parse", "HEAD")

    def starte(self, **steuerung: str) -> subprocess.CompletedProcess:
        env = {
            **os.environ, **GIT_UMGEBUNG,
            "PATH": f"{self.bin}:{os.environ['PATH']}",
            "HOME": str(self.tmp / "home"),
            "AUSLIEFERUNG_REPO": str(self.klon),
            "AUSLIEFERUNG_STEMPEL": str(self.stempel),
            "AUSLIEFERUNG_MELDEN": str(self.melden),
            "AUSLIEFERUNG_WARTEZEIT": "0",
            "PROTOKOLL": str(self.protokoll),
            "GH_ZUSTAND": "success", "GH_ZUSTAENDE": "", "STUNDE": "12", "SPERRE_BELEGT": "0",
            "PIP_SCHEITERT_BEI": "", "PIP_LOCK": "", "BELEGE_SCHEITERT_BEI": "", "SUDO_SCHEITERT_BEI": "",
            "CURL_KRANK_BEI": "",
            **steuerung,
        }
        return subprocess.run(["bash", str(SKRIPT)], env=env, capture_output=True, text=True,
                              timeout=60)

    def log(self, name: str) -> list[str]:
        pfad = self.protokoll / f"{name}.log"
        return pfad.read_text().splitlines() if pfad.exists() else []

    def meldungen(self) -> list[list[str]]:
        return [json.loads(z) for z in self.log("meldungen")]

    def kopf(self) -> str:
        return _git(self.klon, "rev-parse", "HEAD")

    def origin_main_im_klon(self) -> str:
        return _git(self.klon, "rev-parse", "origin/main")

    def neustarts(self) -> list[str]:
        return [z for z in self.log("sudo") if "systemctl restart buha buha-abnahme" in z]


@pytest.fixture
def u(tmp_path):
    return Umgebung(tmp_path)


def _inhalt(pfad: Path) -> str:
    return pfad.read_text().strip() if pfad.exists() else ""


# --- AC-1: grüner neuer Commit wird eingespielt -------------------------------------------


@pytest.mark.parametrize("stunde", ["12", "04", "07"])
def test_ac1_gruener_commit_wird_eingespielt(u, stunde):
    """GIVEN ein neuer Commit auf main, dessen Tests grün sind (außerhalb 05-07 UTC)
    WHEN das Skript läuft
    THEN steht der Klon per fast-forward auf dem Commit, beide Dienste wurden neu gestartet und
    antworten gesund, ausgeliefert nennt den Commit, der Stempel ist da, keine Meldung."""
    neu = u.neuer_stand()
    erg = u.starte(STUNDE=stunde)
    assert erg.returncode == 0, erg.stdout + erg.stderr
    assert u.kopf() == neu
    assert _git(u.klon, "rev-parse", "--abbrev-ref", "HEAD") == "main"
    assert _inhalt(u.ausgeliefert) == neu
    assert u.stempel.exists()
    assert u.neustarts() and u.neustarts()[-1].endswith("@" + neu)
    assert any("install -e .[google,web]" in z and z.endswith("@" + neu) for z in u.log("pip"))
    assert any("--help" in z and z.endswith("@" + neu) for z in u.log("belege"))
    curl = u.log("curl")
    assert any("127.0.0.1:8437/api/gesundheit @" + neu in z for z in curl)
    assert any("127.0.0.1:8438/api/gesundheit @" + neu in z for z in curl)
    gh = " ".join(u.log("gh"))
    assert "run list" in gh and "Tests" in gh and neu in gh
    assert u.meldungen() == []


def test_ac1_stempel_wird_erneuert(u):
    """GIVEN ein alter Stempel und ein grüner neuer Commit
    WHEN das Skript läuft
    THEN ist der Stempel neuer als vorher."""
    u.stempel.touch()
    os.utime(u.stempel, (1_000_000, 1_000_000))
    u.neuer_stand()
    u.starte()
    assert u.stempel.stat().st_mtime > 1_000_000


def test_ac1_nichts_neues_stempelt_ohne_neustart(u):
    """GIVEN main entspricht dem ausgelieferten Stand
    WHEN das Skript läuft
    THEN bleibt alles, wie es ist, kein Neustart, keine Meldung, aber der Stempel."""
    erg = u.starte()
    assert erg.returncode == 0, erg.stdout + erg.stderr
    assert u.kopf() == u.alt and u.stempel.exists()
    assert u.neustarts() == [] and u.meldungen() == []


def test_ac1_erster_lauf_uebernimmt_head(u):
    """GIVEN es gibt noch keine Datei ausgeliefert, main entspricht HEAD
    WHEN das Skript läuft
    THEN gilt HEAD als ausgeliefert (Datei nennt ihn), nichts wird neu eingespielt, Stempel ja."""
    u.ausgeliefert.unlink()
    erg = u.starte()
    assert erg.returncode == 0, erg.stdout + erg.stderr
    assert _inhalt(u.ausgeliefert) == u.alt
    assert u.kopf() == u.alt and u.stempel.exists()
    assert u.neustarts() == [] and u.log("pip") == [] and u.meldungen() == []


# --- AC-2: roter Commit ------------------------------------------------------------------


def test_ac2_roter_commit_bleibt_draussen_und_warnt_einmal(u):
    """GIVEN ein neuer Commit, dessen Tests rot sind
    WHEN das Skript zweimal läuft
    THEN bleibt der alte Stand, rot nennt den Commit (gescheitert bleibt leer), genau eine Warnung
    mit dem Commit, kein Stempel; der zweite Lauf warnt nicht erneut und stempelt auch nicht."""
    neu = u.neuer_stand()
    u.starte(GH_ZUSTAND="failure")
    assert u.kopf() == u.alt
    assert _inhalt(u.ausgeliefert) == u.alt
    assert _inhalt(u.rot) == neu and _inhalt(u.gescheitert) == ""
    assert not u.stempel.exists()
    assert u.neustarts() == [] and u.log("pip") == []
    meldungen = u.meldungen()
    assert len(meldungen) == 1
    assert meldungen[0][:2] == ["--topic", "actions"]
    assert neu[:7] in meldungen[0][-1]
    assert "rot" in meldungen[0][-1].lower()

    u.starte(GH_ZUSTAND="failure")
    assert len(u.meldungen()) == 1
    assert u.kopf() == u.alt and not u.stempel.exists()


def test_ac2_gruene_wiederholung_desselben_commits_wird_eingespielt(u):
    """GIVEN ein neuer Commit, dessen Tests rot waren (Warnung schon gesendet)
    WHEN der Lauf desselben Commits wiederholt wird, grün endet, und das Skript erneut läuft
    THEN wird der Commit eingespielt, rot ist leer, Stempel da, keine zweite Warnung."""
    neu = u.neuer_stand()
    u.starte(GH_ZUSTAND="failure")
    assert len(u.meldungen()) == 1
    erg = u.starte(GH_ZUSTAND="success")
    assert erg.returncode == 0, erg.stdout + erg.stderr
    assert u.kopf() == neu and _inhalt(u.ausgeliefert) == neu
    assert _inhalt(u.rot) == "" and _inhalt(u.gescheitert) == ""
    assert len(u.neustarts()) == 1 and u.stempel.exists()
    assert len(u.meldungen()) == 1


# --- AC-3: Tests laufen noch oder fehlen -------------------------------------------------


@pytest.mark.parametrize("zustand", ["in_progress", "leer"])
def test_ac3_tests_offen_wartet_mit_stempel(u, zustand):
    """GIVEN ein neuer Commit, dessen Tests noch laufen (in_progress) oder fehlen (leer)
    WHEN das Skript läuft
    THEN wird nichts eingespielt, keine Warnung, nichts gescheitert, aber der Stempel ist da."""
    u.neuer_stand()
    erg = u.starte(GH_ZUSTAND=zustand)
    assert erg.returncode == 0, erg.stdout + erg.stderr
    assert u.kopf() == u.alt and _inhalt(u.ausgeliefert) == u.alt
    assert _inhalt(u.gescheitert) == ""
    assert u.neustarts() == [] and u.log("pip") == [] and u.meldungen() == []
    assert u.stempel.exists()


# --- AC-4: Einspielen scheitert, Rücknahme ------------------------------------------------


@pytest.mark.parametrize("steuerung,grund", [
    ("PIP_SCHEITERT_BEI", "pip"),
    ("BELEGE_SCHEITERT_BEI", "rauchtest"),
    ("SUDO_SCHEITERT_BEI", "neustart"),
    ("CURL_KRANK_BEI", "gesundheit"),
], ids=["pip", "rauchtest", "neustart", "gesundheit"])
def test_ac4_scheitern_nimmt_zurueck(u, steuerung, grund):
    """GIVEN ein grüner neuer Commit, dessen Einspielen an pip, Rauchtest, Neustart oder
    Gesundheit scheitert
    WHEN das Skript läuft
    THEN steht der Klon wieder auf dem alten Commit, pip lief und die Dienste wurden zuletzt mit
    dem alten Stand neu gestartet, gescheitert nennt den Commit, ausgeliefert bleibt alt, genau
    eine Warnung nennt Commit und Grund (höchstens 3 Zeilen), kein Stempel."""
    neu = u.neuer_stand()
    erg = u.starte(**{steuerung: neu})
    assert erg.returncode == 1, erg.stdout + erg.stderr
    assert u.kopf() == u.alt
    assert _git(u.klon, "status", "--porcelain") == ""
    assert _inhalt(u.gescheitert) == neu
    assert _inhalt(u.ausgeliefert) == u.alt
    assert not u.stempel.exists()
    # Rücknahme: pip erneut und Neustart mit dem alten Stand, der wieder gesund antwortet
    assert u.log("pip")[-1].endswith("@" + u.alt)
    assert u.neustarts() and u.neustarts()[-1].endswith("@" + u.alt)
    assert any(z.endswith("@" + u.alt) for z in u.log("curl"))
    meldungen = u.meldungen()
    assert len(meldungen) == 1
    text = meldungen[0][-1]
    assert meldungen[0][:2] == ["--topic", "actions"]
    assert neu[:7] in text
    assert grund in text.lower()
    assert len(text.splitlines()) <= 3


def test_ac4_gescheiterter_commit_wird_nicht_wiederholt(u):
    """GIVEN ein Commit, dessen Einspielen gescheitert ist
    WHEN das Skript noch einmal läuft
    THEN wird er nicht erneut versucht und es kommt keine zweite Warnung."""
    neu = u.neuer_stand()
    u.starte(PIP_SCHEITERT_BEI=neu)
    pip_vorher = len(u.log("pip"))
    u.starte(PIP_SCHEITERT_BEI=neu)
    assert pip_vorher > 0 and len(u.log("pip")) == pip_vorher
    assert len(u.meldungen()) == 1
    assert u.kopf() == u.alt and not u.stempel.exists()


# --- AC-5: Sperre und Fenster ------------------------------------------------------------


def test_ac5_belegte_sperre_beruehrt_klon_nicht(u):
    """GIVEN der tägliche Lauf hält daten/lauf.lock, es gibt einen grünen neuen Commit
    WHEN das Skript läuft
    THEN wird nichts eingespielt, nicht einmal geholt (origin/main im Klon unverändert), kein
    gh, kein Neustart, keine Meldung, kein Stempel."""
    u.neuer_stand()
    u.starte(SPERRE_BELEGT="1")
    assert any("-n" in z for z in u.log("flock"))
    assert u.kopf() == u.alt and u.origin_main_im_klon() == u.alt
    assert u.log("gh") == [] and u.neustarts() == [] and u.meldungen() == []
    assert not u.stempel.exists()


@pytest.mark.parametrize("stunde", ["05", "06"])
def test_ac5_fenster_spielt_nichts_ein(u, stunde):
    """GIVEN es ist zwischen 05:00 und 07:00 UTC, es gibt einen grünen neuen Commit
    WHEN das Skript läuft
    THEN wird nichts eingespielt und der Klon nicht berührt (kein fetch), der Stempel ist da."""
    u.neuer_stand()
    erg = u.starte(STUNDE=stunde)
    assert erg.returncode == 0, erg.stdout + erg.stderr
    assert u.kopf() == u.alt and u.origin_main_im_klon() == u.alt
    assert u.log("gh") == [] and u.neustarts() == [] and u.meldungen() == []
    assert u.stempel.exists()


# --- AC-6: Pause -------------------------------------------------------------------------


def test_ac6_pause_tut_nichts_ausser_stempel(u):
    """GIVEN daten/auslieferung.aus existiert, es gibt einen grünen neuen Commit
    WHEN das Skript läuft
    THEN wird nichts geholt oder eingespielt, kein gh, kein Neustart, keine Meldung, Stempel ja."""
    (u.klon / "daten" / "auslieferung.aus").touch()
    u.neuer_stand()
    erg = u.starte()
    assert erg.returncode == 0, erg.stdout + erg.stderr
    assert u.kopf() == u.alt and u.origin_main_im_klon() == u.alt
    assert _inhalt(u.ausgeliefert) == u.alt and _inhalt(u.gescheitert) == ""
    assert u.log("gh") == [] and u.log("pip") == [] and u.neustarts() == [] and u.meldungen() == []
    assert u.stempel.exists()


# --- AC-7: lokale Änderung, anderer Zweig, GitHub nicht erreichbar ---------------------------


def test_ac7_lokale_aenderung_bleibt_unangetastet(u):
    """GIVEN eine lokale Änderung an einer Datei im Klon und ein grüner neuer Commit
    WHEN das Skript läuft
    THEN bleiben Änderung und HEAD, kein Neustart, kein Stempel."""
    u.neuer_stand()
    (u.klon / "README.md").write_text("von Hand geändert\n")
    erg = u.starte()
    assert erg.returncode == 1, erg.stdout + erg.stderr
    assert (u.klon / "README.md").read_text() == "von Hand geändert\n"
    assert u.kopf() == u.alt and _inhalt(u.ausgeliefert) == u.alt
    assert u.neustarts() == [] and u.log("pip") == []
    assert not u.stempel.exists()


def test_ac7_anderer_zweig_bleibt_unangetastet(u):
    """GIVEN der Klon steht auf einem anderen Zweig und es gibt einen grünen neuen Commit
    WHEN das Skript läuft
    THEN bleiben Zweig und HEAD, kein Neustart, kein Stempel."""
    u.neuer_stand()
    _git(u.klon, "checkout", "-q", "-b", "versuch")
    erg = u.starte()
    assert erg.returncode == 1, erg.stdout + erg.stderr
    assert _git(u.klon, "rev-parse", "--abbrev-ref", "HEAD") == "versuch"
    assert u.kopf() == u.alt and _git(u.klon, "rev-parse", "main") == u.alt
    assert u.neustarts() == [] and u.log("pip") == []
    assert not u.stempel.exists()


@pytest.mark.parametrize("art", ["gh", "fetch"])
def test_ac7_github_nicht_erreichbar(u, art):
    """GIVEN ein neuer Commit, aber GitHub ist nicht erreichbar (gh scheitert bzw. git fetch
    scheitert, weil der Ursprung fehlt)
    WHEN das Skript läuft
    THEN wird nichts verändert (HEAD, ausgeliefert, gescheitert), kein Neustart, kein Stempel."""
    u.neuer_stand()
    steuerung = {}
    if art == "gh":
        steuerung["GH_ZUSTAND"] = "fehler"
    else:
        u.ursprung.rename(u.tmp / "weg.git")
    erg = u.starte(**steuerung)
    if art == "gh":
        assert any("run list" in z for z in u.log("gh"))
    assert erg.returncode == 1, erg.stdout + erg.stderr
    assert u.kopf() == u.alt and _inhalt(u.ausgeliefert) == u.alt
    assert _inhalt(u.gescheitert) == ""
    assert u.neustarts() == [] and u.log("pip") == []
    assert not u.stempel.exists()


# --- Nachträge aus der Prüfung (Adversary F001-F003) ---------------------------------------


def test_ac4_gescheiterter_fast_forward_nimmt_zurueck(u):
    """GIVEN eine nicht erfasste Datei im Klon, die der grüne neue Commit anlegt (fast-forward scheitert)
    WHEN das Skript läuft
    THEN bleibt der Klon auf dem alten Commit samt Datei, ausgeliefert bleibt alt, gescheitert nennt
    den Commit, kein pip, kein Neustart, genau eine Warnung mit Commit und "fast-forward", kein
    Stempel, Exit 1; ein zweiter Lauf versucht es nicht erneut."""
    (u.arbeit / "neu.txt").write_text("Erfundene neue Datei\n")
    _git(u.arbeit, "add", "neu.txt")
    _git(u.arbeit, "commit", "-q", "-m", "neue Datei")
    _git(u.arbeit, "push", "-q", "origin", "main")
    neu = _git(u.arbeit, "rev-parse", "HEAD")
    (u.klon / "neu.txt").write_text("liegt schon da\n")
    erg = u.starte()
    assert erg.returncode == 1, erg.stdout + erg.stderr
    assert u.kopf() == u.alt
    assert (u.klon / "neu.txt").read_text() == "liegt schon da\n"
    assert _inhalt(u.ausgeliefert) == u.alt
    assert _inhalt(u.gescheitert) == neu
    assert u.log("pip") == [] and u.neustarts() == []
    assert not u.stempel.exists()
    meldungen = u.meldungen()
    assert len(meldungen) == 1
    assert meldungen[0][:2] == ["--topic", "actions"]
    assert neu[:7] in meldungen[0][-1] and "fast-forward" in meldungen[0][-1].lower()
    u.starte()
    assert len(u.meldungen()) == 1 and u.neustarts() == [] and not u.stempel.exists()


@pytest.mark.parametrize("zustand", ["timed_out", "startup_failure", "action_required"])
def test_ac2_weitere_rote_ergebnisse(u, zustand):
    """GIVEN die Tests des neuen Commits enden mit timed_out, startup_failure oder action_required
    WHEN das Skript läuft
    THEN gilt der Commit als rot: rot nennt ihn, eine Warnung, kein Stempel."""
    neu = u.neuer_stand()
    erg = u.starte(GH_ZUSTAND=zustand)
    assert erg.returncode == 1, erg.stdout + erg.stderr
    assert u.kopf() == u.alt and _inhalt(u.rot) == neu
    assert len(u.meldungen()) == 1 and "rot" in u.meldungen()[0][-1].lower()
    assert not u.stempel.exists()


@pytest.mark.parametrize("zustand", ["cancelled", "skipped", "neutral", "stale"])
def test_ac3_ohne_aussage_kein_stempel(u, zustand):
    """GIVEN die Tests des neuen Commits enden ohne Aussage (cancelled, skipped, neutral, stale)
    WHEN das Skript läuft
    THEN wird nichts eingespielt, nichts vermerkt, keine Warnung und kein Stempel (main wartet
    nicht mehr auf seine Tests, der Monitor soll nach 45 min warnen)."""
    u.neuer_stand()
    u.starte(GH_ZUSTAND=zustand)
    assert u.kopf() == u.alt and _inhalt(u.ausgeliefert) == u.alt
    assert _inhalt(u.gescheitert) == ""
    assert u.log("pip") == [] and u.neustarts() == [] and u.meldungen() == []
    assert not u.stempel.exists()


def test_ac1_fehlender_datenordner_wird_angelegt(u):
    """GIVEN der Ordner daten/ fehlt im Klon, es gibt einen grünen neuen Commit
    WHEN das Skript läuft
    THEN legt es daten/ an und spielt den Commit ein."""
    import shutil
    shutil.rmtree(u.klon / "daten")
    neu = u.neuer_stand()
    erg = u.starte()
    assert erg.returncode == 0, erg.stdout + erg.stderr
    assert u.kopf() == neu and _inhalt(u.ausgeliefert) == neu
    assert u.stempel.exists()


# --- Doppelfehler der Rücknahme (#82, F004 und F005 aus der Prüfung zu #51) ----------------


def test_f004_scheiternde_ruecknahme_stempelt_nie(u):
    """GIVEN die Rücknahme scheitert selbst (stale .git/index.lock, den pip beim neuen Stand anlegt),
    der Klon bleibt auf dem gescheiterten Commit, die Dienste laufen mit dem alten Stand
    WHEN die Sperre später weg ist und das Skript wieder läuft
    THEN stempelt es nicht und endet mit Exit 1 (ausgeliefert bleibt alt, keine zweite Warnung),
    solange der Klon auf dem gescheiterten Commit steht; erst nach Wiederherstellung auf alt
    stempelt der nächste Lauf wieder."""
    neu = u.neuer_stand()
    erg = u.starte(PIP_SCHEITERT_BEI=neu, PIP_LOCK="1")
    assert erg.returncode == 1, erg.stdout + erg.stderr
    assert u.kopf() == neu  # Rücknahme ist an der Sperre gescheitert
    assert "NICHT wieder auf" in u.meldungen()[0][-1]
    (u.klon / ".git" / "index.lock").unlink()
    assert not u.stempel.exists()
    erg = u.starte()
    assert erg.returncode == 1, erg.stdout + erg.stderr
    assert not u.stempel.exists()
    assert _inhalt(u.ausgeliefert) == u.alt and _inhalt(u.gescheitert) == neu
    assert len(u.meldungen()) == 1
    _git(u.klon, "reset", "-q", "--hard", u.alt)
    _git(u.arbeit, "reset", "-q", "--hard", u.alt)
    _git(u.arbeit, "push", "-q", "-f", "origin", "main")
    erg = u.starte()
    assert erg.returncode == 0, erg.stdout + erg.stderr
    assert u.stempel.exists()


@pytest.mark.skipif(os.geteuid() == 0, reason="root ignoriert Schreibrechte")
def test_f005_stand_ordner_nicht_schreibbar_spielt_nichts_ein(u):
    """GIVEN daten/auslieferung ist nicht beschreibbar, es gibt einen grünen neuen Commit
    WHEN das Skript läuft (auch mehrfach)
    THEN spielt es nichts ein: kein pip, kein Neustart, Klon bleibt alt, keine Warnung, kein
    Stempel, Exit 1 (der Monitor warnt über den alten Stempel)."""
    u.neuer_stand()
    stand = u.klon / "daten" / "auslieferung"
    stand.chmod(0o555)
    try:
        for _ in range(2):
            erg = u.starte()
            assert erg.returncode == 1, erg.stdout + erg.stderr
            assert "nicht schreibbar" in erg.stdout
            assert u.kopf() == u.alt
            assert u.log("pip") == [] and u.neustarts() == [] and u.meldungen() == []
            assert not u.stempel.exists()
    finally:
        stand.chmod(0o755)


# --- Dichte Änderungen: auf den neuesten grünen Vorgänger zurückfallen (#10) ---------------------


def _zustaende(**je_commit: str) -> str:
    return ",".join(f"{sha}={z}" for sha, z in je_commit.items())


def test_f10_laufende_tests_spielen_gruenen_vorgaenger_ein(u):
    """GIVEN zwei neue Commits, die Tests des neuesten laufen noch, die des Vorgängers sind grün
    WHEN das Skript läuft
    THEN steht der Klon auf dem Vorgänger, beide Dienste wurden damit neu gestartet, ausgeliefert
    nennt ihn, Stempel ja, keine Warnung; ein weiterer Lauf mit grünem neuesten Stand spielt diesen ein."""
    mitte = u.neuer_stand("Erfundener Stand 2")
    neu = u.neuer_stand("Erfundener Stand 3")
    z = _zustaende(**{neu: "in_progress"})
    erg = u.starte(GH_ZUSTAENDE=z)
    assert erg.returncode == 0, erg.stdout + erg.stderr
    assert u.kopf() == mitte and _inhalt(u.ausgeliefert) == mitte
    assert u.neustarts() and u.neustarts()[-1].endswith("@" + mitte)
    assert u.stempel.exists() and u.meldungen() == []
    erg = u.starte()
    assert erg.returncode == 0, erg.stdout + erg.stderr
    assert u.kopf() == neu and _inhalt(u.ausgeliefert) == neu
    assert len(u.neustarts()) == 2


def test_f10_neuester_gruener_unter_mehreren_vorgaengern(u):
    """GIVEN drei neue Commits: der neueste läuft noch, der mittlere ist rot, der erste grün
    WHEN das Skript läuft
    THEN wird der erste (neueste grüne) eingespielt."""
    erster = u.neuer_stand("Erfundener Stand 2")
    mitte = u.neuer_stand("Erfundener Stand 3")
    neu = u.neuer_stand("Erfundener Stand 4")
    z = _zustaende(**{neu: "in_progress", mitte: "failure"})
    erg = u.starte(GH_ZUSTAENDE=z)
    assert erg.returncode == 0, erg.stdout + erg.stderr
    assert u.kopf() == erster and _inhalt(u.ausgeliefert) == erster
    assert u.stempel.exists()


def test_f10_kein_gruener_vorgaenger_wartet(u):
    """GIVEN zwei neue Commits, beide Tests laufen noch
    WHEN das Skript läuft
    THEN bleibt der Klon alt, kein Neustart, keine Warnung, Stempel ja (Warten)."""
    mitte = u.neuer_stand("Erfundener Stand 2")
    neu = u.neuer_stand("Erfundener Stand 3")
    erg = u.starte(GH_ZUSTAENDE=_zustaende(**{neu: "in_progress", mitte: "in_progress"}))
    assert erg.returncode == 0, erg.stdout + erg.stderr
    assert u.kopf() == u.alt and u.neustarts() == [] and u.meldungen() == []
    assert u.stempel.exists()


def test_f10_nur_ein_neuer_commit_kein_vorgaenger(u):
    """GIVEN ein einziger neuer Commit, dessen Tests laufen noch
    WHEN das Skript läuft
    THEN wird nichts eingespielt (der ausgelieferte Stand ist kein neuer Vorgänger)."""
    neu = u.neuer_stand()
    u.starte(GH_ZUSTAENDE=_zustaende(**{neu: "in_progress"}))
    assert u.kopf() == u.alt and u.neustarts() == [] and u.stempel.exists()


def test_f10_vorgaenger_scheitert_wird_zurueckgenommen(u):
    """GIVEN der grüne Vorgänger scheitert beim Neustart
    WHEN das Skript läuft
    THEN steht der Klon wieder auf dem alten Stand, der Vorgänger ist als gescheitert vermerkt,
    genau eine Warnung, Exit 1, kein Stempel."""
    mitte = u.neuer_stand("Erfundener Stand 2")
    neu = u.neuer_stand("Erfundener Stand 3")
    erg = u.starte(GH_ZUSTAENDE=_zustaende(**{neu: "in_progress"}), SUDO_SCHEITERT_BEI=mitte)
    assert erg.returncode == 1, erg.stdout + erg.stderr
    assert u.kopf() == u.alt and _inhalt(u.ausgeliefert) == u.alt
    assert _inhalt(u.gescheitert) == mitte
    assert len(u.meldungen()) == 1 and mitte[:7] in u.meldungen()[0][-1]
    assert not u.stempel.exists()
    # gescheiterter Vorgänger wird nicht erneut versucht
    u.starte(GH_ZUSTAENDE=_zustaende(**{neu: "in_progress"}))
    assert u.kopf() == u.alt and len(u.meldungen()) == 1


# --- #46: Programmumgebung ------------------------------------------------------------------


def test_beschaedigte_umgebung_wird_neu_angelegt(u):
    """GIVEN `.venv` ist ein Verweis auf sich selbst (so geschehen am 24.12.2026)
    WHEN ein grüner neuer Commit kommt
    THEN legt das Skript die Umgebung neu an, spielt ein und stempelt, ohne Warnung.
    """
    neu = u.neuer_stand()
    umgebung = u.klon / ".venv"
    umgebung.rename(u.tmp / "heile-umgebung")
    umgebung.symlink_to(".venv")
    _programm(u.bin / "python3", f'[ "$*" = "-m venv .venv" ] && cp -r "{u.tmp}/heile-umgebung" .venv\n')
    erg = u.starte()
    assert erg.returncode == 0, erg.stdout + erg.stderr
    assert u.kopf() == neu and not umgebung.is_symlink()
    assert u.neustarts() and u.meldungen() == []


def test_umgebung_liegt_nicht_im_repo():
    """Eine versionierte `.venv` überschreibt beim Einspielen die des Servers."""
    repo = SKRIPT.parent.parent
    if not (repo / ".git").exists():
        pytest.skip("kein git-Klon")
    assert _git(repo, "ls-files", ".venv") == ""


# --- Ordner schon vorgezogen: maßgeblich ist der ausgelieferte Stand ------------------------


def test_vorgezogener_ordner_wird_trotzdem_ausgeliefert(u):
    """GIVEN der Klon steht schon auf dem neuen Commit, ausgeliefert ist noch der alte
    WHEN das Skript läuft
    THEN werden beide Dienste neu gestartet und ausgeliefert nennt den neuen Commit."""
    neu = u.neuer_stand()
    _git(u.klon, "pull", "-q", "--ff-only")
    erg = u.starte()
    assert erg.returncode == 0, erg.stdout + erg.stderr
    assert u.neustarts() and u.neustarts()[-1].endswith("@" + neu)
    assert _inhalt(u.ausgeliefert) == neu and u.meldungen() == []


def test_vorgezogener_ordner_spielt_gruenen_vorgaenger_ein(u):
    """GIVEN der Klon ist auf den neuesten Commit vorgezogen, dessen Tests laufen noch, der Vorgänger ist grün
    WHEN das Skript läuft (#386)
    THEN steht der Klon auf dem Vorgänger (Zweig main, sauber), beide Dienste laufen damit, ausgeliefert
    nennt ihn, Stempel ja, keine Warnung; sind die Tests des neuesten grün, kommt er beim nächsten Lauf."""
    mitte = u.neuer_stand("Erfundener Stand 2")
    neu = u.neuer_stand("Erfundener Stand 3")
    _git(u.klon, "pull", "-q", "--ff-only")
    assert u.kopf() == neu
    erg = u.starte(GH_ZUSTAENDE=_zustaende(**{neu: "in_progress"}))
    assert erg.returncode == 0, erg.stdout + erg.stderr
    assert u.kopf() == mitte and _inhalt(u.ausgeliefert) == mitte
    assert _git(u.klon, "rev-parse", "--abbrev-ref", "HEAD") == "main"
    assert _git(u.klon, "status", "--porcelain") == ""
    assert len(u.neustarts()) == 1 and u.neustarts()[0].endswith("@" + mitte)
    assert any("install -e" in z and z.endswith("@" + mitte) for z in u.log("pip"))
    assert u.stempel.exists() and u.meldungen() == [] and _inhalt(u.gescheitert) == ""
    erg = u.starte()
    assert erg.returncode == 0, erg.stdout + erg.stderr
    assert u.kopf() == neu and _inhalt(u.ausgeliefert) == neu and len(u.neustarts()) == 2


def test_vorgezogener_ordner_hinter_dem_gruenen_vorgaenger(u):
    """GIVEN der Klon ist nur bis vor den grünen Vorgänger vorgezogen, der neueste Commit läuft noch
    WHEN das Skript läuft
    THEN wird der Vorgänger per fast-forward eingespielt."""
    u.neuer_stand("Erfundener Stand 2")
    _git(u.klon, "pull", "-q", "--ff-only")
    mitte = u.neuer_stand("Erfundener Stand 3")
    neu = u.neuer_stand("Erfundener Stand 4")
    erg = u.starte(GH_ZUSTAENDE=_zustaende(**{neu: "in_progress"}))
    assert erg.returncode == 0, erg.stdout + erg.stderr
    assert u.kopf() == mitte and _inhalt(u.ausgeliefert) == mitte and u.meldungen() == []


def test_vorgezogener_ordner_ohne_gruenen_vorgaenger_wartet(u):
    """GIVEN der Klon ist vorgezogen, kein neuer Commit ist grün
    WHEN das Skript läuft
    THEN wird nichts eingespielt, zurückgenommen oder als gescheitert vermerkt, Stempel ja."""
    mitte = u.neuer_stand("Erfundener Stand 2")
    neu = u.neuer_stand("Erfundener Stand 3")
    _git(u.klon, "pull", "-q", "--ff-only")
    erg = u.starte(GH_ZUSTAENDE=_zustaende(**{neu: "in_progress", mitte: "failure"}))
    assert erg.returncode == 0, erg.stdout + erg.stderr
    assert u.neustarts() == [] and u.meldungen() == [] and _inhalt(u.gescheitert) == ""
    assert u.kopf() == neu and _inhalt(u.ausgeliefert) == u.alt and u.stempel.exists()


def test_vorgezogener_ordner_gescheiterter_vorgaenger_kehrt_auf_alt_zurueck(u):
    """GIVEN der Klon ist vorgezogen, der grüne Vorgänger scheitert beim Neustart
    WHEN das Skript läuft
    THEN läuft wieder der zuletzt ausgelieferte Stand, eine Warnung, kein Stempel."""
    mitte = u.neuer_stand("Erfundener Stand 2")
    neu = u.neuer_stand("Erfundener Stand 3")
    _git(u.klon, "pull", "-q", "--ff-only")
    erg = u.starte(GH_ZUSTAENDE=_zustaende(**{neu: "in_progress"}), SUDO_SCHEITERT_BEI=mitte)
    assert erg.returncode == 1, erg.stdout + erg.stderr
    assert u.kopf() == u.alt and _inhalt(u.ausgeliefert) == u.alt and _inhalt(u.gescheitert) == mitte
    assert u.neustarts()[-1].endswith("@" + u.alt)
    assert len(u.meldungen()) == 1 and not u.stempel.exists()


@pytest.mark.parametrize("zustand", ["in_progress", "success"])
def test_eigene_commits_im_ordner_bleiben_unangetastet(u, zustand):
    """GIVEN im Klon liegt ein Commit, der nicht auf origin/main ist
    WHEN das Skript läuft, egal ob der neueste Stand grün ist oder noch läuft
    THEN geht der Commit nicht verloren: nichts angefasst, kein Neustart, kein Stempel, Exit 1."""
    u.neuer_stand("Erfundener Stand 2")
    neu = u.neuer_stand("Erfundener Stand 3")
    _git(u.klon, "pull", "-q", "--ff-only")
    (u.klon / "eigenes.txt").write_text("nur hier\n")
    _git(u.klon, "add", "eigenes.txt")
    _git(u.klon, "commit", "-q", "-m", "nur im Klon")
    eigener = u.kopf()
    erg = u.starte(GH_ZUSTAENDE=_zustaende(**{neu: zustand}))
    assert erg.returncode == 1, erg.stdout + erg.stderr
    assert u.kopf() == eigener and _inhalt(u.ausgeliefert) == u.alt
    assert u.neustarts() == [] and u.log("pip") == [] and not u.stempel.exists()


def test_eigene_commits_im_ordner_ohne_neuen_stand_kein_stempel(u):
    """GIVEN main entspricht dem ausgelieferten Stand, im Klon liegt aber ein eigener Commit
    WHEN das Skript läuft
    THEN bleibt der Commit, kein Stempel, Exit 1."""
    _git(u.klon, "commit", "-q", "--allow-empty", "-m", "nur im Klon")
    eigener = u.kopf()
    erg = u.starte()
    assert erg.returncode == 1, erg.stdout + erg.stderr
    assert u.kopf() == eigener and not u.stempel.exists()


def test_vorgezogener_ordner_ueberschreibt_keine_fremde_datei(u):
    """GIVEN der Klon ist vorgezogen, der neueste Commit hat eine Datei entfernt, die lokal unerfasst neu liegt
    WHEN der grüne Vorgänger (mit dieser Datei) eingespielt werden soll
    THEN bleibt die lokale Datei erhalten, der Klon bleibt stehen, eine Warnung, kein Neustart, kein Stempel."""
    (u.arbeit / "f.txt").write_text("aus dem Repo\n")
    _git(u.arbeit, "add", "f.txt")
    _git(u.arbeit, "commit", "-q", "-m", "Datei")
    _git(u.arbeit, "push", "-q", "origin", "main")
    _git(u.klon, "pull", "-q", "--ff-only")
    u.ausgeliefert.write_text(u.kopf() + "\n")
    mitte = u.neuer_stand("Erfundener Stand 2")
    _git(u.arbeit, "rm", "-q", "f.txt")
    neu = u.neuer_stand("Erfundener Stand 3")
    _git(u.klon, "pull", "-q", "--ff-only")
    (u.klon / "f.txt").write_text("nur hier\n")
    erg = u.starte(GH_ZUSTAENDE=_zustaende(**{neu: "in_progress"}))
    assert erg.returncode == 1, erg.stdout + erg.stderr
    assert (u.klon / "f.txt").read_text() == "nur hier\n"
    assert u.kopf() == neu and _inhalt(u.gescheitert) == mitte
    assert u.neustarts() == [] and len(u.meldungen()) == 1 and not u.stempel.exists()


# --- #390: mehrere gescheiterte Stände -------------------------------------------------------


def test_zwei_gescheiterte_vorgaenger_wechseln_sich_nicht_ab(u):
    """GIVEN drei neue Commits, die Tests des neuesten laufen noch, die beiden Vorgänger sind grün,
    scheitern aber beim Einspielen (pip bzw. Neustart)
    WHEN das Skript dreimal läuft
    THEN wird jeder Vorgänger genau einmal versucht und genau einmal gewarnt, der dritte Lauf
    nimmt nichts zurück, startet nichts neu und wartet mit Stempel; gescheitert nennt beide."""
    erster = u.neuer_stand("Erfundener Stand 2")
    mitte = u.neuer_stand("Erfundener Stand 3")
    neu = u.neuer_stand("Erfundener Stand 4")
    steuerung = {"GH_ZUSTAENDE": _zustaende(**{neu: "in_progress"}),
                 "PIP_SCHEITERT_BEI": erster, "SUDO_SCHEITERT_BEI": mitte}
    for _ in range(3):
        u.stempel.unlink(missing_ok=True)
        erg = u.starte(**steuerung)
    assert erg.returncode == 0, erg.stdout + erg.stderr
    assert u.stempel.exists()
    assert len([z for z in u.log("pip") if z.endswith("@" + erster)]) == 1
    assert len([z for z in u.neustarts() if z.endswith("@" + mitte)]) == 1
    assert len(u.meldungen()) == 2
    assert u.kopf() == u.alt and _inhalt(u.ausgeliefert) == u.alt
    assert set(_inhalt(u.gescheitert).splitlines()) == {erster, mitte}


def test_gescheitert_behaelt_die_letzten_zehn(u):
    """GIVEN gescheitert nennt schon zehn Commits
    WHEN ein weiterer Commit beim Einspielen scheitert
    THEN stehen dort die letzten zehn: der älteste fällt heraus, der neue steht als letzter."""
    alte = [f"{i:040x}" for i in range(1, 11)]
    u.gescheitert.write_text("\n".join(alte) + "\n")
    neu = u.neuer_stand()
    erg = u.starte(SUDO_SCHEITERT_BEI=neu)
    assert erg.returncode == 1, erg.stdout + erg.stderr
    zeilen = _inhalt(u.gescheitert).splitlines()
    assert zeilen == alte[1:] + [neu]


def test_alter_gescheiterter_eintrag_sperrt_weiter(u):
    """GIVEN gescheitert nennt den neuesten Commit in einer früheren Zeile, nicht in der letzten
    WHEN das Skript läuft
    THEN wird er nicht erneut versucht."""
    neu = u.neuer_stand()
    u.gescheitert.write_text(neu + "\n" + "f" * 40 + "\n")
    erg = u.starte()
    assert erg.returncode == 1, erg.stdout + erg.stderr
    assert u.kopf() == u.alt and u.neustarts() == [] and u.meldungen() == []
# --- #388: Sitzungen ziehen den Auslieferungsordner nicht vor -------------------------------
#
# agent-os-openspec liest örtliche Schalter aus der ersten lesbaren dieser Dateien (config_loader,
# LOCAL_OVERRIDE_NAMES): .claude/settings.local.json, settings.local.json,
# .claude/.settings.local.json, .settings.local.json. Die Auslieferung setzt dort
# main_folder.auto_sync und session_banner.behind_check auf false.

_SCHALTER_DATEIEN = (".claude/settings.local.json", "settings.local.json",
                     ".claude/.settings.local.json", ".settings.local.json")


def _wirksame_schalter(klon: Path) -> tuple[str, dict]:
    """Datei und Inhalt, die agent-os-openspec im Klon lesen würde (wie config_loader)."""
    for name in _SCHALTER_DATEIEN:
        pfad = klon / name
        if pfad.exists():
            try:
                return name, json.loads(pfad.read_text())
            except json.JSONDecodeError:
                continue
    return "", {}


def _vorziehen_aus(daten: dict) -> bool:
    return (daten.get("main_folder", {}).get("auto_sync") is False
            and daten.get("session_banner", {}).get("behind_check") is False)


@pytest.mark.parametrize("fall", ["neuer_stand", "nichts_neues", "pause", "fenster", "sperre"])
def test_388_schalter_ohne_vorhandene_datei(u, fall):
    """GIVEN der Klon hat keine örtliche Schalterdatei
    WHEN das Skript läuft (einspielen, nichts Neues, Pause, Fenster oder Sperre belegt)
    THEN liegt .claude/.settings.local.json mit beiden Schaltern auf false vor, sonst nichts;
    ein grüner Stand wird trotzdem eingespielt."""
    steuerung = {}
    neu = u.neuer_stand() if fall == "neuer_stand" else u.alt
    if fall == "pause":
        (u.klon / "daten" / "auslieferung.aus").touch()
    elif fall == "fenster":
        steuerung["STUNDE"] = "05"
    elif fall == "sperre":
        steuerung["SPERRE_BELEGT"] = "1"
    erg = u.starte(**steuerung)
    assert erg.returncode == 0, erg.stdout + erg.stderr
    name, daten = _wirksame_schalter(u.klon)
    assert name == ".claude/.settings.local.json"
    assert daten == {"main_folder": {"auto_sync": False}, "session_banner": {"behind_check": False}}
    assert "Sitzungsschalter" in erg.stdout
    assert u.kopf() == neu


def test_388_vorhandene_claude_datei_wird_ergaenzt(u):
    """GIVEN .claude/settings.local.json liegt schon da, mit eigenen Einträgen und auto_sync true
    WHEN das Skript läuft
    THEN stehen beide Schalter dort auf false, alle anderen Einträge bleiben, keine zweite Datei."""
    pfad = u.klon / ".claude" / "settings.local.json"
    pfad.parent.mkdir()
    pfad.write_text(json.dumps({"permissions": {"allow": ["Bash(ls)"]},
                                "env": {"OPENSPEC_ACTIVE_WORKFLOW": "beispiel"},
                                "main_folder": {"auto_sync": True, "anderes": 1}}))
    erg = u.starte()
    assert erg.returncode == 0, erg.stdout + erg.stderr
    name, daten = _wirksame_schalter(u.klon)
    assert name == ".claude/settings.local.json" and _vorziehen_aus(daten)
    assert daten["permissions"] == {"allow": ["Bash(ls)"]}
    assert daten["env"] == {"OPENSPEC_ACTIVE_WORKFLOW": "beispiel"}
    assert daten["main_folder"]["anderes"] == 1
    assert not (u.klon / ".claude" / ".settings.local.json").exists()


def test_388_ungueltige_datei_wird_uebergangen(u):
    """GIVEN .claude/settings.local.json ist kein gültiges JSON (die Werkzeuge übergehen sie)
    WHEN das Skript läuft
    THEN bleibt sie unverändert, die Schalter stehen in .claude/.settings.local.json."""
    pfad = u.klon / ".claude" / "settings.local.json"
    pfad.parent.mkdir()
    pfad.write_text("{kaputt")
    erg = u.starte()
    assert erg.returncode == 0, erg.stdout + erg.stderr
    assert pfad.read_text() == "{kaputt"
    name, daten = _wirksame_schalter(u.klon)
    assert name == ".claude/.settings.local.json" and _vorziehen_aus(daten)


def test_388_zweiter_lauf_schreibt_nicht_erneut(u):
    """GIVEN die Schalter sind schon gesetzt
    WHEN das Skript erneut läuft
    THEN bleibt die Datei unberührt (gleicher Inhalt und Zeitstempel) und das Protokoll schweigt dazu."""
    u.starte()
    pfad = u.klon / ".claude" / ".settings.local.json"
    vorher = (pfad.read_text(), pfad.stat().st_mtime_ns)
    os.utime(pfad, ns=(1_000_000_000, 1_000_000_000))
    erg = u.starte()
    assert erg.returncode == 0, erg.stdout + erg.stderr
    assert pfad.read_text() == vorher[0] and pfad.stat().st_mtime_ns == 1_000_000_000
    assert "Sitzungsschalter" not in erg.stdout


def test_388_schalter_nicht_schreibbar_auslieferung_laeuft_weiter(u):
    """GIVEN .claude ist eine Datei, die Schalter lassen sich nicht ablegen
    WHEN ein grüner Stand wartet
    THEN wird er trotzdem eingespielt (Exit 0, Stempel) und das Protokoll nennt den Fehler."""
    (u.klon / ".claude").write_text("keine Ordner\n")
    neu = u.neuer_stand()
    erg = u.starte()
    assert erg.returncode == 0, erg.stdout + erg.stderr
    assert u.kopf() == neu and u.stempel.exists()
    assert "Sitzungsschalter nicht gesetzt" in erg.stdout


def test_388_schalterdateien_sind_im_repo_ausgenommen():
    """Die Schalterdatei darf den Klon nie „mit lokalen Änderungen“ zeigen: .gitignore nimmt sie aus."""
    repo = SKRIPT.parent.parent
    for name in (".claude/settings.local.json", ".claude/.settings.local.json"):
        erg = subprocess.run(["git", "-C", str(repo), "check-ignore", "-q", name])
        assert erg.returncode == 0, name
