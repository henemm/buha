# Mini-Spec: Finom-Rücksprung reparieren und Ablehnungsgrund protokollieren (#103)

Bezug: #18, #84, ADR-0007. Lehnt Finom den Rücksprung `/api/finom/rueckruf` ab (400, `finom.rueckruf` liefert `False`),
soll der Grund im Protokoll stehen.

## Acceptance Criteria
- **AC-1:** Given ein Rücksprung von Finom ohne `code`, mit `error=access_denied` / When `/api/finom/rueckruf` aufgerufen wird / Then schreibt der Dienst genau eine Warnzeile ins Dienstprotokoll mit Art der Ablehnung (`finom-fehler`), Finoms Fehlerwort (höchstens 40 Zeichen, nur `[A-Za-z0-9_.-]`, sonst `?`) und den Namen der Abfragefelder (sortiert), aber nie den Wert von `code`, `state`, `error_description` oder einem Schlüssel; nichts wird in `finom.json` geändert.
- **AC-2:** Given ein Rücksprung mit fehlendem `code` oder `state`, mit falschem `state`, ohne offene Anmeldung oder mit über 10 Minuten altem `state` / When der Rücksprung verarbeitet wird / Then steht im Protokoll je Fall die eigene Art (`code-fehlt`, `state-fehlt`, `state-falsch`, `nicht-offen`, `abgelaufen`) mit den Feldnamen, ohne Werte, und es wird nichts gespeichert (Verhalten wie bisher).
- **AC-3:** Given Finom lehnt den Tausch Code gegen Schlüssel ab oder das Netz fällt aus / When der Rücksprung verarbeitet wird / Then steht im Protokoll die Art `tausch` mit Klassenname der Ausnahme und deren Text (der schon heute nur Pfad, Status und Fehlerwort enthält), nie Schlüssel; dasselbe gilt für `verbinden` (Art `verbinden`).
- **AC-4 (umgekehrt 2026-12-24, #1):** Given BuHa leitet zur Anmeldung bei Finom weiter oder tauscht den Code oder erneuert den Zugang / When die Adresse für `/pa/v1/oauth/authorize` gebaut oder `/pa/v1/oauth/token` aufgerufen wird / Then enthalten alle drei `resource = <basis>/mcp` (RFC 8707). Grund: Finoms MCP weist Schlüssel ohne diese Bindung mit 401 `invalid_token` ab; die Bindung entsteht bei der Zustimmung, eine bloße Erneuerung repariert alte Schlüssel nicht.
- **AC-5:** Given der Rücksprung gelingt / When der Betreiber zurück auf BuHa kommt / Then sieht er eine einfache Seite (HTML, ohne Speicherung im Zwischenspeicher) mit dem Text „Finom ist verbunden. Die Kontobewegungen kommen ab dem nächsten täglichen Lauf automatisch. Du kannst dieses Fenster schließen.“
- **AC-6:** Given der Rücksprung scheitert (abgelehnt, falscher oder alter state, Tausch gescheitert) / When der Betreiber zurück auf BuHa kommt / Then sieht er statt `{"fehler": "finom"}` eine einfache Seite mit gleichem Statuscode wie bisher (400 bzw. 503) und dem Text „Die Verbindung mit Finom hat nicht geklappt. Bitte öffne die Verbinden-Adresse noch einmal und stimme bei Finom zu. Der Grund steht im Protokoll von BuHa.“; bei Finoms Fehlerwort `access_denied` stattdessen „Bei Finom wurde die Zustimmung nicht erteilt. Bitte öffne die Verbinden-Adresse noch einmal und stimme bei Finom zu.“
- **AC-7:** Given ein beliebiger Rücksprung / When das Zugriffsprotokoll und das Dienstprotokoll geschrieben werden / Then erscheinen dort weder `code`, `state` noch Schlüssel (bestehende Regel #72 bleibt grün, neuer Test prüft auch die Warnzeilen).

## Was darf sich nicht ändern
- Prüfungen beim Rücksprung (state-Vergleich in konstanter Zeit, 10-Minuten-Fenster, PKCE S256), Speicherort und Rechte von `finom.json`.
- Abruf der Bewegungen (`hole_bewegungen`, MCP-Ablauf), Rückgabewerte des Befehls `belege finom`.
- `verbinden` ohne Sitzung bleibt gesperrt, ohne Konfiguration bleibt es 503 `archiv` (JSON), bei belegter Sperre 409 (JSON).
- Registrierung des Clients (`/pa/v1/oauth/register`) unverändert, vorhandene `client_id` bleibt gültig.

## Manuelle Test-Schritte
1. Im Test-Dienst mit nachgebautem Finom: verbinden, Rücksprung mit `error=access_denied`, Protokollzeile und Seite prüfen.
2. Nach Auslieferung: Der Betreiber öffnet die Verbinden-Adresse ein Mal und stimmt zu; Dienstprotokoll und `finom.json` belegen das Ergebnis, danach ein täglicher Lauf mit Finom-Schritt und Erfolgsstempel (Nachweis für #18).

## Inline-Test (wird während Implementierung geschrieben)
- [ ] tests/test_finom.py: AC-1 bis AC-7 mit dem vorhandenen nachgebauten Finom, nur erfundene Werte.

## Scope
- src/belege/eingang/finom.py (Ablehnungsgrund zurückgeben), src/belege/dienst.py (Protokollzeile, Seiten), tests/test_finom.py. Geschätzt unter 60 Zeilen App-Code.

## Definition of Done
- Gezielte Tests und tests/test_finom.py grün, ausgeliefert auf dem Server; Ursache in #103 festgehalten; Issue #103 erst nach dem ersten täglichen Lauf mit Finom-Schritt und Erfolgsstempel geschlossen.

## Test Plan
- tests/test_finom.py: je AC ein gezielter Test (Rücksprung mit `error`, fehlendem/falschem/altem state, gescheitertem Tausch; kein `resource` in authorize, Code-Tausch und Erneuerung; Seitentexte und Statuscodes; keine Werte von code/state/Schlüsseln in Zugriffs- und Dienstprotokoll), danach der ganze Lauf von tests/test_finom.py und tests/test_dienst*.py.
