#!/bin/bash
# Häufiger Abruf auf dem Server (#504, ADR-0054; Cron alle 10 Minuten, siehe docs/einrichtung.md Abschnitt 6).
#
# Holt Neues von Bank, Firmenpostfach und Gmail und ordnet es zu; Claude prüft nur neue unklare Anhänge (#508). Läuft schon ein Lauf (oder eine
# Auslieferung), endet er still und versucht es beim nächsten Takt. Der eigene Stempel sagt dem Server-Monitoring
# (außerhalb dieses Repos), wann zuletzt ein Abruf ganz gelang; den Erfolgsstempel des täglichen Laufs setzt er nie.
set -euo pipefail

ORDNER="${BELEGE_ORDNER:-$(cd "$(dirname "$0")/.." && pwd)}"
BELEGE="${BELEGE_BEFEHL:-$ORDNER/.venv/bin/belege}"
STEMPEL="${BELEGE_ABRUF_STEMPEL:-$HOME/backups/belege-abruf.success}"

main() {
    cd "$ORDNER"
    exec 9>daten/lauf.lock  # nie zwei Läufe zugleich
    flock -n 9 || exit 0
    export BELEGE_SPERRE_GEHALTEN=1
    local rc=0
    timeout -k 10 9m "$BELEGE" abruf || rc=$?  # kürzer als die 10 Minuten, die der tägliche Lauf auf die Sperre wartet
    [ "$rc" -eq 5 ] && exit 0  # die Bank pausiert: kein Fehler, aber kein Stempel; hält das an, warnt das Monitoring
    [ "$rc" -eq 0 ] || exit "$rc"
    touch "$STEMPEL"
}

main "$@"
