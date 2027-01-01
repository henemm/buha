#!/bin/bash
# Täglicher Lauf auf dem Server (Cron, siehe docs/einrichtung.md Abschnitt 6).
#
# Holt neue Belege aus dem Postfach ins Archiv. Über offene Anhänge entscheidet der Mensch
# in der Web-App BuHa unter „Aufgaben“. Nach der Zuordnung recherchiert Claude zu offenen Zahlungen (#178). Am Monatsersten zusätzlich `belege pruefen`.
# Den Erfolgsstempel setzt nur ein vollständig gelungener Lauf; ihn überwacht
# das Server-Monitoring (außerhalb dieses Repos). Scheitert nur das Firmenpostfach (`belege imap`, #260),
# laufen die übrigen Schritte weiter, aber ohne Erfolgsstempel (Exit 1); ein Fehler von `belege gmail` hält sofort an. Ebenso `belege link-nachladen` (#438).
set -euo pipefail

ORDNER="${BELEGE_ORDNER:-$(cd "$(dirname "$0")/.." && pwd)}"
BELEGE="${BELEGE_BEFEHL:-$ORDNER/.venv/bin/belege}"
STEMPEL="${BELEGE_STEMPEL:-$HOME/backups/belege-lauf.success}"

main() {
    cd "$ORDNER"
    exec 9>daten/lauf.lock  # nie zwei Läufe zugleich; BuHa sperren die Befehle nur beim Schreiben (daten/schreiben.lock, #503)
    flock -w 600 9 || { echo "Es läuft schon ein Lauf."; exit 1; }  # #504: einen häufigen Abruf abwarten
    export BELEGE_SPERRE_GEHALTEN=1  # die Befehle unten nehmen die Sperre nicht noch einmal
    # Zeitgrenze: ohne gültige Anmeldung würde das Programm sonst endlos auf den Browser warten.
    timeout 45m "$BELEGE" gmail --ohne-browser
    local firmenpostfach=0
    timeout 30m "$BELEGE" imap || firmenpostfach=$?  # #255: Firmenpostfach, nur lesend; ohne [imap] aus (Exit 0)
    local linknachladen=0
    timeout 30m "$BELEGE" link-nachladen --still || linknachladen=$?  # #438: Rechnungen hinter Links schon archivierter Mails; nur ergänzend, ändert beim zweiten Aufruf nichts
    timeout 10m "$BELEGE" finom  # Kontobewegungen; Exit-Code 4: Finom neu verbinden
    timeout 30m "$BELEGE" nachsuchen --ohne-browser  # #159: je offener Zahlung bei den bekannten Absendern suchen
    timeout 15m "$BELEGE" zuordnen  # Zahlung ↔ Beleg, nur eindeutige Paare
    timeout 15m "$BELEGE" kontieren  # Buchungsvorschläge (Lieferant, Konto, Steuer) für BuHa
    timeout 90m "$BELEGE" relevanz --ohne-browser  # #163: offene Anhänge von Claude prüfen; Modellfehler: Exit 0
    timeout 60m "$BELEGE" recherche --ohne-browser  # #178: Claude sucht Belege zu offenen Zahlungen; nur Vorschläge
    timeout 15m "$BELEGE" mailfassungen  # #357: zu jedem Mail-Beleg die PDF-Fassung, nur ergänzend
    if [ "$(date +%d)" = "01" ]; then
        timeout 45m "$BELEGE" pruefen
    fi
    if [ "$firmenpostfach" -ne 0 ]; then
        echo "Firmenpostfach nicht gelesen, kein Erfolgsstempel."
        exit 1
    fi
    if [ "$linknachladen" -ne 0 ]; then
        echo "Link-Nachladen fehlgeschlagen, kein Erfolgsstempel."
        exit 1
    fi
    touch "$STEMPEL"
    echo "Lauf erfolgreich."
}

main "$@"
