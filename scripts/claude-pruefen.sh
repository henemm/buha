#!/usr/bin/env bash
# Prüft, ob `claude -p` im Schutzraum des Dienstes BuHa läuft (#222, ADR-0032): gleiche Schutzeinstellungen wie der
# Dienst (aus `systemctl show buha`), dieselbe Umgebungsdatei, derselbe CLAUDE_CONFIG_DIR, kein ANTHROPIC_API_KEY.
# Meldet nur "ok" oder die Art des Fehlers (kein Programm, keine Anmeldung, Zeit, Speicher), nie Inhalte oder das Token.
# Läuft auf dem Server als Benutzer buha mit sudo (systemd-run braucht Rechte).
set -uo pipefail

DIENST="${BUHA_DIENST:-buha}"
ZEIT="${BUHA_PRUEF_ZEIT:-90}"

zeigen() { systemctl show "$DIENST" --value -p "$1" 2>/dev/null; }

umgebungsdatei="$(zeigen EnvironmentFiles | sed 's/ (ignore_errors=[a-z]*)$//' | head -n1)"
if [ -z "$umgebungsdatei" ]; then
  echo "Fehler: Dienst $DIENST nicht gefunden (Dienstdatei nicht übernommen?)." >&2
  exit 2
fi

eigenschaften=()
for name in User Group WorkingDirectory NoNewPrivileges ProtectSystem ProtectHome PrivateTmp PrivateDevices \
            ProtectKernelTunables ProtectKernelModules ProtectControlGroups RestrictSUIDSGID LockPersonality \
            UMask MemoryMax BindReadOnlyPaths BindPaths; do
  wert="$(zeigen "$name")"
  [ -n "$wert" ] && [ "$wert" != "infinity" ] && eigenschaften+=(-p "$name=$wert")
done

konfig="$(zeigen Environment | tr ' ' '\n' | grep '^CLAUDE_CONFIG_DIR=' | head -n1)"
pfad="$(zeigen Environment | tr ' ' '\n' | grep '^PATH=' | head -n1)"

ausgabe="$(sudo systemd-run --quiet --wait --pipe --collect \
  "${eigenschaften[@]}" -p "EnvironmentFile=$umgebungsdatei" \
  -E "$konfig" -E "$pfad" -E "HOME=$(zeigen WorkingDirectory)" \
  -p "TimeoutStartSec=$ZEIT" \
  timeout "$ZEIT" env -u ANTHROPIC_API_KEY claude -p "Antworte nur mit dem Wort: ok" 2>&1)"
status=$?

kleinschrift="$(printf '%s' "$ausgabe" | tr '[:upper:]' '[:lower:]')"
if [ "$status" -eq 0 ] && printf '%s' "$kleinschrift" | grep -q '\bok\b'; then
  echo "ok"
  exit 0
fi
if [ "$status" -eq 124 ]; then
  echo "Fehler: Zeit überschritten (keine Antwort in ${ZEIT} s)."
elif printf '%s' "$kleinschrift" | grep -q 'not found\|no such file\|kein programm'; then
  echo "Fehler: kein Programm (claude ist im Schutzraum nicht erreichbar)."
elif printf '%s' "$kleinschrift" | grep -q 'login\|authenticat\|oauth\|token\|401\|unauthor'; then
  echo "Fehler: keine Anmeldung (Token fehlt, ist abgelaufen oder wurde nicht angenommen)."
elif [ "$status" -eq 137 ] || printf '%s' "$kleinschrift" | grep -q 'killed\|out of memory\|oom'; then
  echo "Fehler: Speicher (MemoryMax reicht nicht)."
else
  echo "Fehler: unbekannt (Ende-Code $status)."
fi
exit 1
