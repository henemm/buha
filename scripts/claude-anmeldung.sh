#!/usr/bin/env bash
# Eigene, schmale Claude-Anmeldung für den Dienst BuHa (#222, ADR-0032).
# Nimmt das Token aus `claude setup-token` ohne Anzeige entgegen, prüft die Form, schreibt es mit Rechten 600 genau
# einmal als CLAUDE_CODE_OAUTH_TOKEN in die Umgebungsdatei und ruft danach die Prüfung auf. Das Token erscheint nie
# in der Ausgabe. Rückbau: die Zeile aus der Umgebungsdatei entfernen und `[hinweis] claude = false` setzen.
set -euo pipefail

UMGEBUNGSDATEI="${BUHA_ENV_DATEI:-$HOME/.config/buha/buha.env}"
ABLAUFDATEI="${BUHA_TOKEN_ABLAUF_DATEI:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/daten/claude-token-ablauf}"
HIER="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [ -t 0 ]; then
  printf 'Token aus "claude setup-token" (Eingabe bleibt unsichtbar): ' >&2
  IFS= read -rs token || true
  printf '\n' >&2
else
  IFS= read -r token || true
fi

if ! [[ "$token" =~ ^sk-ant-[A-Za-z0-9_-]{30,}$ ]]; then
  echo "Abgelehnt: das ist kein Token von \"claude setup-token\" (Form stimmt nicht). Nichts geändert." >&2
  exit 1
fi

umask 077
mkdir -p "$(dirname "$UMGEBUNGSDATEI")"
neu="$(mktemp "$UMGEBUNGSDATEI.XXXXXX")"
trap 'rm -f "$neu"' EXIT
if [ -f "$UMGEBUNGSDATEI" ]; then
  grep -v '^CLAUDE_CODE_OAUTH_TOKEN=' "$UMGEBUNGSDATEI" > "$neu" || true
fi
printf 'CLAUDE_CODE_OAUTH_TOKEN=%s\n' "$token" >> "$neu"
chmod 600 "$neu"
mv "$neu" "$UMGEBUNGSDATEI"
trap - EXIT
echo "Token in $UMGEBUNGSDATEI eingetragen (Rechte 600)."

# Ablaufdatum (#230): das Token gilt ein Jahr. Nur das Datum wird festgehalten, nie das Token; das Server-Monitoring
# warnt 30 Tage vorher.
ablauf="$(date -u -d '+365 days' +%F 2>/dev/null || date -u -v+365d +%F)"
mkdir -p "$(dirname "$ABLAUFDATEI")"
printf '%s\n' "$ablauf" > "$ABLAUFDATEI.neu"
mv "$ABLAUFDATEI.neu" "$ABLAUFDATEI"
echo "Ablaufdatum $ablauf in $ABLAUFDATEI festgehalten."

if [ "${BUHA_OHNE_PRUEFUNG:-}" = "1" ]; then
  exit 0
fi
exec "$HIER/claude-pruefen.sh"
