#!/bin/bash
# Auslieferung nach grünen Tests (Cron alle 5 Minuten, siehe docs/betrieb.md „Auslieferung“, Issue #51).
#
# Spielt den neuesten Stand von origin/main in diesen Klon ein, sobald der GitHub-Workflow „Tests“
# für genau diesen Commit grün ist, und startet buha und buha-abnahme neu. Laufen dessen Tests noch,
# kommt der neueste grüne Vorgänger, auch wenn der Ordner schon weiter vorgezogen ist (#386). Dass
# Claude-Sitzungen den Ordner gar nicht erst vorziehen, dafür sorgt sitzungsschalter (#388).
# Scheitert ein Schritt, wird der alte Stand wiederhergestellt, der Commit unter
# daten/auslieferung/gescheitert vermerkt (eine Zeile je Commit, die letzten 10, #390) und einmal
# per Telegram gewarnt. Den Erfolgsstempel überwacht das Server-Monitoring (außerhalb dieses Repos).
set -euo pipefail

REPO="${AUSLIEFERUNG_REPO:-$(cd "$(dirname "$0")/.." && pwd)}"
STEMPEL="${AUSLIEFERUNG_STEMPEL:-$HOME/backups/buha-auslieferung.success}"
MELDEN="${AUSLIEFERUNG_MELDEN:-$HOME/henemm-infra/scripts/notify-telegram.sh}"
WARTEZEIT="${AUSLIEFERUNG_WARTEZEIT:-30}"
STAND="daten/auslieferung"

stempeln() {
    touch "$STEMPEL"
}

melden() {
    "$MELDEN" --topic actions "$1" || echo "Warnung konnte nicht gesendet werden."
}

# Hängt den Commit an die Liste der gescheiterten an und behält die letzten 10 (#390).
vermerke_gescheitert() {
    local liste
    mkdir -p "$STAND" || return 1
    liste=$({ cat "$STAND/gescheitert" 2>/dev/null || true; echo "$1"; } | tail -n 10) || return 1
    printf '%s\n' "$liste" > "$STAND/gescheitert"
}

ist_gescheitert() {
    grep -qx "$1" "$STAND/gescheitert" 2>/dev/null
}

# Prüft einen Dienst bis zu WARTEZEIT Sekunden: Antwort 200 mit "ok": true. 0 heißt ein Versuch.
gesund() {
    local url="http://127.0.0.1:$1/api/gesundheit" koerper code start=$SECONDS
    koerper=$(mktemp)
    while true; do
        code=$(curl -s -o "$koerper" -w '%{http_code}' --max-time 5 "$url" 2>/dev/null) || code=""
        if [ "$code" = "200" ] && grep -Eq '"ok": *true' "$koerper"; then
            rm -f "$koerper"
            return 0
        fi
        if [ $((SECONDS - start)) -ge "$WARTEZEIT" ]; then
            rm -f "$koerper"
            return 1
        fi
        sleep 1
    done
}

# Startet die Dienste neu, nie mitten in einem Schreiben von BuHa (Schreibsperre, #503); nach einer Minute trotzdem.
neustart() {
    exec 8>daten/schreiben.lock
    flock -w 60 8 || echo "Schreibsperre belegt, starte trotzdem neu."
    local rc=0
    sudo systemctl restart buha buha-abnahme || rc=$?
    exec 8>&-
    return "$rc"
}

# Installiert, prüft und startet den Stand, auf dem der Klon gerade steht.
# Gibt bei einem Fehler den Grund aus (pip, Rauchtest, Neustart, Gesundheit).
starte_stand() {
    # Fehlt pip (etwa weil ein Commit die Umgebung überschrieben hat, #46), entsteht sie neu.
    if [ ! -x .venv/bin/pip ]; then
        echo "Programmumgebung .venv ist beschädigt, lege sie neu an." >&2
        { rm -rf .venv && python3 -m venv .venv >&2; } || { echo "pip"; return 1; }
    fi
    .venv/bin/pip install -e '.[google,web]' -q >&2 || { echo "pip"; return 1; }
    .venv/bin/belege --help > /dev/null || { echo "Rauchtest"; return 1; }
    neustart >&2 || { echo "Neustart"; return 1; }
    { gesund 8437 && gesund 8438; } || { echo "Gesundheit"; return 1; }
}

# Nimmt einen gescheiterten Stand zurück: Klon auf alt, alten Stand installieren und prüfen.
# Viertes Argument (Ordner ließ sich nicht setzen): der Commit, auf dem der Klon davor stand. Dort
# bleibt er, die Dienste bleiben unberührt; ein Zurücksetzen auf alt könnte fremde Dateien
# überschreiben, die git gerade geschützt hat (#386).
zuruecknehmen() {
    local alt="$1" neu="$2" grund="$3" ordner="${4:-$1}" zustand
    echo "Einspielen gescheitert ($grund), nehme ${neu:0:7} zurück."
    if [ "$(git rev-parse HEAD 2>/dev/null)" != "$ordner" ] || [ -n "$(git status --porcelain --untracked-files=no)" ]; then
        git reset -q --hard "$ordner" || echo "git reset auf ${ordner:0:7} gescheitert."
    fi
    if [ "$(git rev-parse HEAD 2>/dev/null)" != "$ordner" ]; then
        zustand="Klon steht NICHT wieder auf ${ordner:0:7}, bitte prüfen."
    elif [ -n "${4:-}" ]; then
        zustand="Alter Stand ${alt:0:7} läuft unverändert weiter."
    elif starte_stand > /dev/null; then
        zustand="Alter Stand ${alt:0:7} antwortet wieder."
    else
        zustand="Alter Stand ${alt:0:7} antwortet NICHT, bitte prüfen."
    fi
    vermerke_gescheitert "$neu" || echo "daten/auslieferung/gescheitert nicht schreibbar."
    melden "BuHa-Auslieferung gescheitert: ${neu:0:7} ($grund)."$'\n'"$zustand"
    echo "$zustand"
    return 1
}

# Setzt den Ordner auf den Commit: per fast-forward, oder zurück, wenn ihn jemand schon weiter
# vorgezogen hat (#386). ausliefern hat geprüft, dass alles im Ordner auch auf origin/main steht.
ordner_setzen() {
    if git merge-base --is-ancestor "$1" HEAD; then
        git reset -q --keep "$1" || return 1
    else
        git merge --ff-only -q "$1" || return 1
    fi
    [ "$(git rev-parse HEAD)" = "$1" ]
}

# Alle Schritte prüfen ihren Fehler selbst: einspielen läuft in einem "||"-Zusammenhang, dort
# wirkt set -e nicht.
einspielen() {
    local alt="$1" neu="$2" grund vorher
    vorher=$(git rev-parse HEAD)
    echo "Spiele ${neu:0:7} ein (bisher ${alt:0:7})."
    if ! ordner_setzen "$neu"; then
        zuruecknehmen "$alt" "$neu" "fast-forward" "$vorher"
        return 1
    fi
    grund=$(starte_stand) || { zuruecknehmen "$alt" "$neu" "$grund"; return 1; }
    if ! { mkdir -p "$STAND" && echo "$neu" > "$STAND/ausgeliefert"; }; then
        zuruecknehmen "$alt" "$neu" "Stand-Datei ausgeliefert nicht schreibbar"
        return 1
    fi
    echo "Ausgeliefert: ${neu:0:7}."
}

# Status und Ergebnis des Workflows „Tests“ für einen Commit, leer, wenn es keinen Lauf gibt.
testergebnis() {
    gh run list --workflow Tests --commit "$1" --event push -L 1 \
        --json status,conclusion --jq '.[] | .status + " " + .conclusion'
}

# Neuester Vorgänger von $2 (nach $1), dessen Tests grün sind; leer, wenn es keinen gibt (#10).
# Gescheiterte Commits und Commits ohne Ergebnis werden übersprungen.
gruener_vorgaenger() {
    local alt="$1" neu="$2" sha ergebnis
    for sha in $(git rev-list --first-parent -n 10 "$alt..$neu~1"); do
        ! ist_gescheitert "$sha" || continue
        ergebnis=$(testergebnis "$sha") || continue
        if [ "$ergebnis" = "completed success" ]; then
            echo "$sha"
            return 0
        fi
    done
}

klon_pruefen() {
    local zweig
    mkdir -p "$STAND" 2>/dev/null
    [ -w "$STAND" ] || { echo "$STAND nicht schreibbar: nichts eingespielt, kein Stempel."; return 1; }
    zweig=$(git rev-parse --abbrev-ref HEAD)
    [ "$zweig" = "main" ] || { echo "Klon steht auf Zweig $zweig, nicht main: nichts angefasst."; return 1; }
    if [ -n "$(git status --porcelain --untracked-files=no)" ]; then
        echo "Klon hat lokale Änderungen: nichts angefasst."
        return 1
    fi
}

ausliefern() {
    local alt neu ergebnis vorgaenger
    klon_pruefen || return 1
    git fetch -q origin || { echo "GitHub nicht erreichbar (git fetch)."; return 1; }
    alt=$(git rev-parse HEAD)
    neu=$(git rev-parse origin/main)
    if ! git merge-base --is-ancestor HEAD "$neu"; then
        echo "Klon hat eigene Commits, die nicht auf origin/main stehen: nichts angefasst."
        return 1
    fi
    if [ ! -f "$STAND/ausgeliefert" ]; then
        { mkdir -p "$STAND" && echo "$alt" > "$STAND/ausgeliefert"; } || { echo "$STAND nicht schreibbar."; return 1; }
    fi
    # Maßstab ist der ausgelieferte Stand, nicht HEAD: ein anderer kann den Ordner vorgezogen haben (#52).
    alt=$(cat "$STAND/ausgeliefert")
    if [ "$neu" = "$alt" ]; then
        stempeln; return 0
    fi
    if ist_gescheitert "$neu"; then
        echo "${neu:0:7} ist schon gescheitert und wird nicht erneut versucht."
        return 1
    fi
    if ! git merge-base --is-ancestor "$alt" "$neu"; then
        echo "Kein fast-forward von ${alt:0:7} nach ${neu:0:7} möglich."
        return 1
    fi
    ergebnis=$(testergebnis "$neu") || { echo "GitHub nicht erreichbar (gh)."; return 1; }
    case "$ergebnis" in
        "completed success")
            einspielen "$alt" "$neu" || return 1
            rm -f "$STAND/rot"
            stempeln ;;
        "completed cancelled"|"completed skipped"|"completed neutral"|"completed stale")
            echo "Tests für ${neu:0:7} ohne Aussage ($ergebnis): nichts eingespielt, kein Stempel."
            return 1 ;;
        completed*)
            # Rot sperrt nicht: wird der Lauf desselben Commits wiederholt und grün, kommt er
            # beim nächsten Lauf. daten/auslieferung/rot sorgt nur für eine Warnung je Commit.
            echo "Tests für ${neu:0:7} sind rot ($ergebnis)."
            if [ "$neu" != "$(cat "$STAND/rot" 2>/dev/null || true)" ]; then
                echo "$neu" > "$STAND/rot" || { echo "daten/auslieferung/rot nicht schreibbar."; return 1; }
                melden "BuHa-Auslieferung: Tests für ${neu:0:7} sind rot, alter Stand ${alt:0:7} läuft weiter."
            fi
            return 1 ;;
        *)
            echo "Tests für ${neu:0:7} laufen noch oder fehlen, warte."
            vorgaenger=$(gruener_vorgaenger "$alt" "$neu")
            if [ -n "$vorgaenger" ]; then
                echo "Spiele stattdessen den grünen Vorgänger ${vorgaenger:0:7} ein."
                einspielen "$alt" "$vorgaenger" || return 1
            fi
            stempeln ;;
    esac
}

# Schaltet in diesem Ordner das Vorziehen durch Claude-Sitzungen ab (agent-os-openspec:
# main_folder.auto_sync, session_banner.behind_check), damit nur die Auslieferung ihn bewegt (#388,
# ADR-0042). Die Werkzeuge lesen die erste gültige dieser Dateien; fehlen alle, entsteht
# .claude/.settings.local.json. Schreibt nur bei Änderung; ein Fehler hält die Auslieferung nicht an.
sitzungsschalter() {
    python3 - "$REPO" <<'PY' || echo "Sitzungsschalter nicht gesetzt: Sitzungen können den Ordner weiter vorziehen."
import json, os, sys, tempfile
root = sys.argv[1]
namen = [n for name in ("settings.local.json", ".settings.local.json")
         for n in (os.path.join(".claude", name), name)]
ziel, daten = os.path.join(".claude", ".settings.local.json"), {}
for name in namen:
    try:
        with open(os.path.join(root, name)) as f:
            daten = json.load(f)
        ziel = name
        break
    except (OSError, ValueError):
        daten = {}
if not isinstance(daten, dict):
    sys.exit(f"{ziel} ist kein JSON-Objekt.")
soll = {"main_folder": {"auto_sync": False}, "session_banner": {"behind_check": False}}
if all(isinstance(daten.get(a), dict) and daten[a].get(k) is False
       for a, werte in soll.items() for k in werte):
    sys.exit(0)
for abschnitt, werte in soll.items():
    if not isinstance(daten.get(abschnitt), dict):
        daten[abschnitt] = {}
    daten[abschnitt].update(werte)
pfad = os.path.join(root, ziel)
try:
    os.makedirs(os.path.dirname(pfad), exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(pfad), prefix=".schalter-")
    with os.fdopen(fd, "w") as f:
        json.dump(daten, f, indent=2)
        f.write("\n")
    if os.path.exists(pfad):
        os.chmod(tmp, os.stat(pfad).st_mode & 0o777)
    os.replace(tmp, pfad)
except OSError as fehler:
    sys.exit(f"{ziel}: {fehler}")
print(f"Sitzungsschalter gesetzt in {ziel}: Sitzungen ziehen diesen Ordner nicht mehr vor.")
PY
}

main() {
    cd "$REPO"
    sitzungsschalter
    if [ -e daten/auslieferung.aus ]; then
        echo "Auslieferung pausiert (daten/auslieferung.aus)."
        stempeln
        return 0
    fi
    case "$(date -u +%H)" in
        05|06) echo "Fenster des täglichen Laufs (05-07 UTC): nichts eingespielt."; stempeln; return 0 ;;
    esac
    mkdir -p daten
    exec 9>daten/lauf.lock
    flock -n 9 || { echo "Sperre daten/lauf.lock belegt, nächster Versuch in 5 Minuten."; return 0; }
    ausliefern
}

main "$@"
