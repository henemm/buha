---
entity_id: claude-anmeldung
type: feature
created: 2026-12-22
updated: 2026-12-22
status: draft
version: "1.0"
workflow: claude-anmeldung
tags: [web, sicherheit, oauth, konnektor]
---

# Claude-Anmeldung, Schritt 1: Zugangsschlüssel für Claude (OAuth-Technik, keine sichtbare Änderung)

Issue: #16 (Epic #35, Gesamtauftrag #25). Workflow: `claude-anmeldung`. Betreiber-Entscheidung vom 22.12.2026: zwei Schritte. Dies ist Schritt 1; Zustimmungsseite `/authorize`, Rücksprung nach der Anmeldung und Einbindung in claude.ai folgen in #66.

## Approval

- [ ] Approved

## Purpose

Der Konnektor `POST /mcp` ist heute nur mit Cookie-Sitzung und passendem `Origin` erreichbar; claude.ai kann sich damit weder verbinden noch anmelden. Dieser Schritt baut die Technik, mit der Claude einen Zugangsschlüssel (OAuth 2.1 mit PKCE) bekommt und damit `/mcp` nur lesend nutzt: Client-Anmeldung, Codes, Tokens, Metadaten, Bearer-Sperre und Notweg zum Widerruf. Es gibt keine neue Oberfläche; ohne die Zustimmungsseite (#66) kann noch kein Mensch einen Code auslösen, die Tests stellen Codes direkt aus.

## Source

- **File:** `src/belege/oauth.py` (neu), `src/belege/dienst.py`, `src/belege/cli.py`
- **Identifier:** `oauth.Oauth` (Tabellen, Clients, Codes, Tokens), `oauth.code_ausstellen`, `oauth.alle_widerrufen`, `dienst.schutz`, `dienst.mcp`, `dienst.app_bauen`, `cli.cmd_claude_widerrufen`

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `aiohttp` (Gruppe `web`) | library | Routen, Middleware, Client für den CIMD-Abruf (schon vorhanden, keine neue Abhängigkeit) |
| Standardbibliothek (`sqlite3`, `secrets`, `hashlib`, `base64`, `json`, `urllib.parse`) | library | Tabellen, Zufallswerte, SHA-256, PKCE-Prüfung |
| `anmeldung.py` | module | Datenbank `anmeldung.sqlite`, `Einstellungen.basis` (streng geprüft), gleiche Verbindung und Uhr (`jetzt`) |
| `konnektor.py` | module | Protokoll und Lesewerkzeuge bleiben unverändert |
| `texte_de` | module | Fehlertexte nur im Katalog (falls ein Wortlaut nötig wird) |
| RFC 6749, 7636, 7591, 8414, 9728; MCP-Autorisierung | Standard | Verhalten von `/token`, `/register`, Metadaten, `WWW-Authenticate` |
| #15, #11, #14 | issue | Konnektor, Anmeldung der Web-App, Betrieb (fertig) |
| #66, #17 | issue | Nachfolger: Zustimmungsseite und Rücksprung; Schreibwerkzeuge |

## Scope

### Affected Files
| File | Change Type | Description |
|------|-------------|-------------|
| src/belege/oauth.py | CREATE | Tabellen (nur Hashes), DCR, CIMD, Code ausstellen und einlösen, Tokens, Rotation, Familien-Widerruf, `alle_widerrufen`, Metadaten |
| src/belege/dienst.py | MODIFY | Routen `/token`, `/register`, zwei Metadaten-Routen; `/mcp` nur mit Bearer; Herkunftsausnahmen in `schutz` |
| src/belege/cli.py | MODIFY | Befehl `belege claude-widerrufen` (alle Claude-Zugänge beenden) |
| docs/betrieb.md | MODIFY | Notweg beschreiben; Hinweis auf nginx-Drossel für `/token` und `/register` |
| tests/test_oauth.py | CREATE | Alle neuen Tests |
| tests/test_konnektor.py | MODIFY | `/mcp`-Aufrufe von Cookie auf Bearer umstellen |

### Estimated Changes
- Files: 3 App-Dateien (Grenze 4 bis 5, ±250 Zeilen), dazu Tests und Doku
- LoC: +190/-10 App-Code (Funktionen höchstens 50 Zeilen)

### Nicht dabei
- Zustimmungsseite `/authorize`, Rücksprung nach der Anmeldung, Einbindung in claude.ai (#66). Die Funktion zum Ausstellen eines Codes entsteht hier, `/authorize` ruft sie später auf.
- Schreibwerkzeuge (#17); Loopback-Clients für Claude Code (bewusst abgelehnt, Angriffsfläche).
- Neue Oberfläche zum Trennen (ADR 0007): Trennen in claude.ai, Ablauf der Tokens oder Notweg per Befehl.

## Implementation Details

**Tabellen** in `<BUHA_DATEN>/anmeldung.sqlite`, angelegt beim Start wie die bestehenden; Zeitwerte aus der Uhr `jetzt` der App. Nie Klartext von Code oder Token, nie im Protokoll.
- `oauth_client(client_id PRIMARY KEY, redirect_uri, angelegt)`: nur DCR-Clients (CIMD-Clients werden nicht gespeichert).
- `oauth_code(hash PRIMARY KEY, client_id, redirect_uri, challenge, familie, ablauf, benutzt)`: SHA-256 des Codes.
- `oauth_token(hash PRIMARY KEY, art, familie, client_id, ablauf, widerrufen)`: `art` ist `access` oder `refresh`; SHA-256 des Tokens; `familie` verbindet einen Code mit allen daraus entstandenen Tokens.

**Clients.**
- `POST /register` (RFC 7591, JSON): `redirect_uris` muss genau `["https://claude.ai/api/mcp/auth_callback"]` sein, sonst 400 `invalid_redirect_uri`. Antwort 201 mit `client_id` (Zufallswert), `redirect_uris`, `token_endpoint_auth_method: "none"`. Obergrenze 50 gespeicherte Clients; darüber 429, nichts wird gespeichert.
- CIMD: ist `client_id` genau `https://claude.ai/oauth/mcp-oauth-client-metadata`, wird sie nicht aus der Tabelle gelesen; der Abruf läuft per aiohttp ohne Weiterleitung (`allow_redirects=False`), Antwort höchstens 64 KB, Gesamt-Timeout 5 Sekunden, eigener User-Agent (nicht `Python-urllib`); Inhalt muss JSON mit `client_id` gleich der Adresse und `redirect_uris` enthaltend den festen Rücksprung sein. Jede andere `client_id`, die keine DCR-Zeile ist, gilt als unbekannt.

**Code ausstellen.** `code_ausstellen(client_id, redirect_uri, challenge)` prüft Client (DCR oder CIMD), dass `redirect_uri` der feste Rücksprung ist und `challenge` ein gültiger S256-Wert (43 Zeichen, URL-sicheres Base64); es gibt den Klartext-Code zurück (Gültigkeit 5 Minuten, einmalig) und legt eine neue Familie an. Fehler als `OauthFehler` mit RFC-Code.

**`POST /token`** (nur `application/x-www-form-urlencoded`, wie claude.ai):
- `grant_type=authorization_code`: verlangt `code`, `code_verifier`, `client_id`, `redirect_uri`; PKCE S256 ist Pflicht (`BASE64URL(SHA256(verifier))` gleich `challenge`, Vergleich mit `secrets.compare_digest`); Code unbekannt, abgelaufen, benutzt, falscher Client oder Rücksprung: 400 `invalid_grant`. Wird ein schon benutzter Code erneut vorgelegt, wird die ganze Familie widerrufen. Antwort: `access_token` (1 Stunde), `refresh_token` (90 Tage), `token_type: Bearer`, `expires_in`, `scope: "buha offline_access"`; `Cache-Control: no-store`.
- `grant_type=refresh_token`: gültiger Refresh liefert neues Paar und entwertet den alten (Rotation, gleiche Familie). Wird ein bereits rotierter oder widerrufener Refresh vorgelegt, wird die ganze Familie widerrufen (Access und Refresh) und die Antwort ist 400 `invalid_grant`.
- Andere `grant_type`, fehlende Felder, JSON-Körper: 400 `invalid_request` bzw. `unsupported_grant_type`; keine Fehlerobjekte oder Tokens im Protokoll.

**Metadaten** (ohne Anmeldung, GET, aus `BUHA_BASIS`, nie aus der Anfrage):
- `/.well-known/oauth-protected-resource/mcp`: `resource = <basis>/mcp`, `authorization_servers = [<basis>]`, `bearer_methods_supported = ["header"]`, `scopes_supported = ["buha", "offline_access"]`.
- `/.well-known/oauth-authorization-server`: `issuer = <basis>`, `authorization_endpoint = <basis>/authorize` (Seite folgt in #66), `token_endpoint`, `registration_endpoint`, `response_types_supported = ["code"]`, `grant_types_supported = ["authorization_code", "refresh_token"]`, `code_challenge_methods_supported = ["S256"]`, `token_endpoint_auth_methods_supported = ["none"]`, `client_id_metadata_document_supported = true`, `authorization_response_iss_parameter_supported = true`.

**`/mcp` und Sperre (`schutz`).**
- `/mcp` verlangt `Authorization: Bearer <access>`; das Cookie der Web-App öffnet `/mcp` nicht mehr. Fehlt der Kopf oder ist das Token unbekannt, abgelaufen oder widerrufen: 401 mit `WWW-Authenticate: Bearer resource_metadata="<basis>/.well-known/oauth-protected-resource/mcp"`, Körper `{"fehler": "anmeldung"}`. Ein Refresh-Token gilt nicht als Bearer.
- Herkunftsprüfung (`Origin == basis` bei POST) entfällt für `/token`, `/register` und `/mcp` (Aufrufe von Servern ohne `Origin`, Bearer statt Cookie, kein CSRF-Risiko). Trägt ein Aufruf an `/mcp` einen `Origin`, der nicht `basis` ist, bleibt es bei 403 `herkunft`; ohne `Origin` ist er zulässig. Für alle anderen POST-Routen gilt die Prüfung unverändert.
- `/token`, `/register` und die Metadaten sind `@frei` (kein Cookie nötig). `/mcp` ist ebenfalls frei von der Cookie-Sperre und prüft stattdessen den Bearer.

**Widerruf.** `alle_widerrufen()` markiert alle Tokens und löscht offene Codes; liefert die Zahl der beendeten Tokens. `belege claude-widerrufen` ruft es auf, nennt die Zahl und endet mit 0. Eine Abmeldung in der Web-App trifft Claude nicht (andere Tabelle).

**Betrieb.** nginx braucht für `/token` und `/register` keine Änderung des Durchreichens; die Zone `buha_api` je Adresse und fail2ban dürfen die gemeinsamen Adressen von claude.ai (160.79.104.0/21) nicht sperren (Eintrag in der Server-Konfiguration beim Ausliefern).

### Nebenwirkungen

- Das Cookie der Web-App öffnet `/mcp` nicht mehr: `tests/test_konnektor.py` wird auf Bearer umgestellt; jeder bisherige Aufruf von `/mcp` per Cookie bekommt 401.
- `schutz` bekommt drei Pfadausnahmen; ein Fehler dort würde die Herkunftsprüfung der anderen POST-Routen lockern (durch Test AC-13 abgesichert).
- `anmeldung.sqlite` bekommt drei Tabellen; ältere Dateien werden beim Start ergänzt, Daten bleiben.
- Neue öffentlich erreichbare Pfade (`/token`, `/register`, zwei Metadaten) vergrößern die Angriffsfläche; Gegenmaßnahmen: feste Rücksprung-Liste, Obergrenze 50, Hashes, kurze Laufzeiten, Familien-Widerruf.
- Ausgehender Abruf an claude.ai (CIMD) ist ein SSRF-Kandidat; nur die eine feste Adresse, keine Weiterleitung, 64 KB, Timeout.
- Keine neue Abhängigkeit, keine Änderung an Archiv, GoBD (nur lesend), Web-Oberfläche oder `sw.js`.

## Test Plan

### Automated Tests (TDD RED)
- [ ] Test 1: GIVEN die App WHEN `/register` mit dem Rücksprung von claude.ai aufgerufen wird THEN 201 mit `client_id`; mit fremder Adresse 400.
- [ ] Test 2: GIVEN ein ausgestellter Code WHEN `/token` mit richtigem Verifier kommt THEN Access und Refresh; zweiter Einlöseversuch 400 und Familie widerrufen.
- [ ] Test 3: GIVEN ein Refresh WHEN er rotiert und der alte erneut vorgelegt wird THEN 400 und auch der neue Refresh ist tot.
- [ ] Test 4: GIVEN kein oder ein ungültiger Bearer WHEN `/mcp` aufgerufen wird THEN 401 mit `WWW-Authenticate` und `resource_metadata`.
- [ ] Test 5: GIVEN ein gültiger Bearer WHEN `/mcp` ohne `Origin` aufgerufen wird THEN Antwort des Konnektors; mit fremdem `Origin` 403.
- [ ] Test 6: GIVEN CIMD-Server (lokal nachgebildet) WHEN der Abruf antwortet mit Weiterleitung, über 64 KB oder zu langsam THEN Ablehnung ohne Folgeabruf.
- [ ] Test 7: GIVEN Tokens WHEN `alle_widerrufen()` oder `belege claude-widerrufen` läuft THEN alle Bearer 401.

## Acceptance Criteria

- **AC-1:** Given die App / When `GET /.well-known/oauth-protected-resource/mcp` ohne Anmeldung kommt / Then 200 mit `resource` gleich `<basis>/mcp`, `authorization_servers` mit `<basis>` als erstem Eintrag und `bearer_methods_supported` gleich `["header"]`.
  - Test: tests/test_oauth.py::test_ac1_metadaten_ressource
- **AC-2:** Given die App / When `GET /.well-known/oauth-authorization-server` kommt / Then enthält die Antwort `issuer`, `token_endpoint`, `registration_endpoint`, `code_challenge_methods_supported` gleich `["S256"]`, `token_endpoint_auth_methods_supported` gleich `["none"]` und `client_id_metadata_document_supported` gleich wahr, alle Adressen aus `BUHA_BASIS` und nie aus `Host` oder `X-Forwarded-*`.
  - Test: tests/test_oauth.py::test_ac2_metadaten_server
  - Test: tests/test_oauth.py::test_ac2_metadaten_ignorieren_hostkopf
- **AC-3:** Given `POST /register` mit `redirect_uris` genau `https://claude.ai/api/mcp/auth_callback` / When er eintrifft (ohne `Origin`) / Then 201 mit `client_id` und `token_endpoint_auth_method` gleich `none`; jede andere Rücksprungadresse (fremder Host, Loopback, zusätzlicher Eintrag, kein http) ergibt 400 `invalid_redirect_uri` und speichert nichts.
  - Test: tests/test_oauth.py::test_ac3_register_nur_claude_ruecksprung
  - Test: tests/test_oauth.py::test_ac3_register_fremde_adressen_abgelehnt
- **AC-4:** Given 50 gespeicherte Clients / When der 51. `POST /register` kommt / Then 429 und die Zahl der Zeilen bleibt 50.
  - Test: tests/test_oauth.py::test_ac4_register_obergrenze_50
- **AC-5:** Given `client_id` gleich `https://claude.ai/oauth/mcp-oauth-client-metadata` / When ein Code ausgestellt wird / Then wird die Adresse einmal per aiohttp ohne Weiterleitung abgerufen und nur bei gültigem Dokument (`client_id` und fester Rücksprung) angenommen; jede andere Adresse, eine Antwort über 64 KB, eine Weiterleitung, ein Timeout oder ein Dokument mit fremdem Rücksprung wird abgelehnt.
  - Test: tests/test_oauth.py::test_ac5_cimd_gueltig
  - Test: tests/test_oauth.py::test_ac5_cimd_fremde_client_id
  - Test: tests/test_oauth.py::test_ac5_cimd_weiterleitung_zu_gross_timeout
- **AC-6:** Given ein ausgestellter Code mit S256-Challenge / When `POST /token` mit `grant_type=authorization_code`, passendem `code_verifier`, `client_id` und `redirect_uri` kommt / Then 200 mit `access_token`, `refresh_token`, `token_type` Bearer, `expires_in` gleich 3600 und `Cache-Control: no-store`; in der Datenbank steht von keinem Wert der Klartext.
  - Test: tests/test_oauth.py::test_ac6_code_gegen_token
  - Test: tests/test_oauth.py::test_ac6_nur_hashes_gespeichert
- **AC-7:** Given `POST /token` / When der Verifier nicht zur Challenge passt, fehlt, oder die Challenge nicht S256 ist, oder Client oder Rücksprung abweichen / Then 400 `invalid_grant` (bzw. `invalid_request` bei fehlenden Feldern) und kein Token entsteht; ein JSON-Körper statt Formular ergibt 400.
  - Test: tests/test_oauth.py::test_ac7_pkce_pflicht
  - Test: tests/test_oauth.py::test_ac7_falscher_client_oder_ruecksprung
  - Test: tests/test_oauth.py::test_ac7_nur_formular
- **AC-8:** Given ein Code / When er nach 5 Minuten und 1 Sekunde oder ein zweites Mal eingelöst wird / Then 400 `invalid_grant`; beim zweiten Einlösen sind zusätzlich alle daraus entstandenen Tokens der Familie widerrufen.
  - Test: tests/test_oauth.py::test_ac8_code_laeuft_nach_5_minuten_ab
  - Test: tests/test_oauth.py::test_ac8_code_nur_einmal_und_familie_widerrufen
- **AC-9:** Given ein Access-Token und ein Refresh-Token / When die Uhr 1 Stunde und 1 Sekunde, später 90 Tage und 1 Sekunde vorrückt / Then ist zuerst nur das Access-Token abgelaufen (`/mcp` 401, Refresh geht noch), dann auch der Refresh (`invalid_grant`).
  - Test: tests/test_oauth.py::test_ac9_access_1_stunde
  - Test: tests/test_oauth.py::test_ac9_refresh_90_tage
- **AC-10:** Given `grant_type=refresh_token` mit gültigem Refresh / When er eingelöst wird / Then neues Paar, der alte Refresh ist entwertet; legt man den alten erneut vor, antwortet `/token` 400 `invalid_grant` und das zuletzt ausgegebene Access- und Refresh-Token derselben Familie sind ebenfalls widerrufen.
  - Test: tests/test_oauth.py::test_ac10_refresh_rotation
  - Test: tests/test_oauth.py::test_ac10_wiederverwendung_widerruft_familie
- **AC-11:** Given `POST /mcp` / When der Kopf `Authorization: Bearer` fehlt, das Token unbekannt, abgelaufen oder widerrufen ist, ein Refresh-Token statt Access-Token oder nur das Cookie der Web-App gesendet wird / Then 401 mit `WWW-Authenticate: Bearer resource_metadata="<basis>/.well-known/oauth-protected-resource/mcp"`, und das Werkzeug wird nicht ausgeführt.
  - Test: tests/test_oauth.py::test_ac11_mcp_ohne_bearer_401_mit_zeiger
  - Test: tests/test_oauth.py::test_ac11_cookie_oeffnet_mcp_nicht
  - Test: tests/test_oauth.py::test_ac11_refresh_ist_kein_bearer
- **AC-12:** Given ein gültiger Bearer / When `POST /mcp` ohne `Origin` kommt / Then antwortet der Konnektor wie bisher (Protokoll und Lesewerkzeuge unverändert); mit `Origin` ungleich `basis` 403 `herkunft`.
  - Test: tests/test_oauth.py::test_ac12_mcp_mit_bearer_ohne_origin
  - Test: tests/test_oauth.py::test_ac12_mcp_fremder_origin_403
  - Test: tests/test_konnektor.py (ganze Datei, auf Bearer umgestellt)
- **AC-13:** Given die Herkunftsprüfung / When ein POST an eine andere Route (`/api/anmeldung/code`, `/api/aufgaben/…/archivieren`) ohne passenden `Origin` kommt / Then bleibt es bei 403 `herkunft`; die Ausnahme gilt nur für `/token`, `/register` und `/mcp`.
  - Test: tests/test_oauth.py::test_ac13_herkunft_sonst_unveraendert
- **AC-14:** Given ausgegebene Tokens und offene Codes / When `alle_widerrufen()` oder `belege claude-widerrufen` läuft / Then antwortet `/mcp` mit jedem davon 401, `/token` mit Refresh und Code 400, der Befehl nennt die Zahl der beendeten Tokens und endet mit 0; Sitzungen der Web-App bleiben gültig.
  - Test: tests/test_oauth.py::test_ac14_alle_widerrufen
  - Test: tests/test_oauth.py::test_ac14_cli_widerruft_und_nennt_zahl
- **AC-15:** Given `docs/betrieb.md` / When sie gelesen wird / Then beschreibt sie den Notweg (`belege claude-widerrufen`), den Ablauf der Tokens (1 Stunde, 90 Tage) und den Hinweis auf nginx-Drossel und fail2ban für `/token` und `/register`.
  - Test: tests/test_oauth.py::test_ac15_doku_nennt_notweg
- **AC-16:** Given die bestehende Testsuite / When sie nach der Änderung läuft / Then ist sie grün (Regressionslauf, einschließlich Chromium und WebKit), und `pip`-Abhängigkeiten sind unverändert.
  - Test: ganzer Lauf von tests/

## Definition of Done

- Alle ACs durch die genannten Tests belegt, zuerst rot, dann grün.
- Ganze Testsuite grün (`.venv/bin/pytest`), Chromium und WebKit.
- Durchlauf am laufenden Dienst lokal: Metadaten abrufbar, `/register`, Code über die Testfunktion, `/token`, `/mcp` mit Bearer liefert Lesewerkzeug-Daten, ohne Bearer 401.
- `docs/betrieb.md` aktualisiert; nginx-Drossel und fail2ban eingerichtet (außerhalb des Repos).
- App-Code höchstens ±250 Zeilen, keine neue Abhängigkeit.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Der Zuschnitt (zwei Schritte, nur claude.ai, Widerruf ohne neue Oberfläche) folgt ADR 0007 und der Betreiber-Entscheidung vom 22.12.2026; die Technik übernimmt ein bewährtes Muster ohne neues Framework, daher keine eigene Entscheidung.

## Changelog

- 2026-12-22: Initial spec created
