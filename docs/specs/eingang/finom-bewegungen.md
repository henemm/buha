---
entity_id: finom-bewegungen
type: module
created: 2026-12-22
updated: 2026-12-22
status: draft
version: "1.0"
tags: [eingang, finom, sicherheit, lauf]
---

# Finom-Kontobewegungen täglich holen

Issue: #18 (Epic #36, Schritt 1 von 3). Workflow: `finom-bewegungen`. Folgeschritte: Anzeige in BuHa und Claude-Werkzeug (eigene Schritte im Epic), Zuordnung zu Belegen (#19).

## Approval

- [ ] Approved

## Purpose

BuHa kennt die Zahlungen des Geschäftskontos nicht und kann deshalb nicht sagen, zu welcher Zahlung ein Beleg fehlt. Dieser Schritt holt jeden Tag alle Kontobewegungen von Finom (nur lesend, über den Finom-MCP, Weg A der Analyse), legt jede Bewegung genau einmal ab und meldet im Lauf eindeutig, wenn der Zugang fehlt oder abgelaufen ist.

## Source

- **File:** `src/belege/eingang/finom.py` (neu), `src/belege/bewegungen.py` (neu), `src/belege/cli.py`, `src/belege/dienst.py`, `scripts/taeglicher-lauf.sh`
- **Identifier:** `finom.verbinden_url`, `finom.rueckruf`, `finom.hole_bewegungen`, `finom.ZugangFehler`, `finom.AntwortFehler`, `bewegungen.Speicher`, `cli.cmd_finom`, `dienst.finom_verbinden`, `dienst.finom_rueckruf`

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `aiohttp` (Gruppe `web`) | library | Aufrufe an Finom (Client) im Lauf, Routen im Dienst, Testserver als Finom-Attrappe; keine neue Abhängigkeit |
| Standardbibliothek (`sqlite3`, `json`, `secrets`, `hashlib`, `base64`, `asyncio`, `os`, `logging`) | library | Speicher, PKCE, atomares Schreiben |
| Finom-MCP `https://app.finom.co/mcp` (OAuth: `/pa/v1/oauth/register`, `authorize`, `token`) | service | Quelle der Bewegungen; Werkzeug `transactions__listTransactions`, nur lesend |
| `eingang/kern.py` (`sperre`, `SperreBelegt`) und `dienst._sperre` | module | Gemeinsame Sperre `daten/lauf.lock` beim Schreiben der Zugangsdatei |
| `eingang/gmail.py` (`startdatum`) | module | Vorbild für Startzeitpunkt mit Überlappung und Zustand `zustand.json` |
| `anmeldung.py` | module | Vorbild für SQLite (WAL, Ordner 700, Datei 600); der Dienst schützt die neuen Routen schon über `schutz` |
| `scripts/taeglicher-lauf.sh`, `tests/test_taeglicher_lauf.py` | script, test | Neuer Schritt im Lauf; Attrappe über `BELEGE_BEFEHL` |
| `docs/adr/0007-ein-personen-app-einfachster-weg.md` | ADR | Weg A gegenüber A' (Befehlszeile) und B (PSD2) |
| #19, #16 | issue | Folgeschritt Zuordnung; `konnektor.py` wird dort umgebaut und bleibt hier unberührt |

## Scope

- **Affected Files:**
  - `src/belege/eingang/finom.py` (neu, ca. 140 Zeilen): Anmeldung (Registrierung, PKCE, Code tauschen, Erneuerung), Zugangsdatei, MCP-Aufruf über JSON-RPC mit HTTP, Blättern
  - `src/belege/bewegungen.py` (neu, ca. 45 Zeilen): Speicher `daten/bewegungen.sqlite`, Upsert per `finom_id`
  - `src/belege/cli.py` (ca. 20 Zeilen): Befehl `belege finom` (`schreibend=True`), Exit-Code 4
  - `src/belege/dienst.py` (ca. 35 Zeilen): Routen `/api/finom/verbinden` und `/api/finom/rueckruf`
  - `scripts/taeglicher-lauf.sh` (ca. 3 Zeilen): Schritt `timeout 10m "$BELEGE" finom` nach `gmail`
  - Tests (zählen nicht zum Umfang): `tests/test_finom.py` (neu, mit Finom-Attrappe als aiohttp-Testserver), `tests/test_taeglicher_lauf.py` (erweitert)
  - Doku: `docs/architektur.md` (Tabelle `transaktion`, Eingang Finom), `README.md` bzw. `docs/betrieb.md` (Verbinden, Exit-Code 4)
- **Estimated Changes:** ca. 243 Zeilen App-Code in 5 Dateien (Grenze je Änderung: höchstens 5 Dateien, ±250 Zeilen, Funktionen höchstens 50 Zeilen). Wird die Grenze beim Bauen überschritten, wird „Verbinden im Dienst“ abgetrennt (Variante A': Zugang aus der Befehlszeile) und beim Tech Lead rückgefragt.
- **Nicht dabei:** Anzeige in BuHa, Claude-Werkzeug, Zuordnung zu Belegen (#19), Eintrag der Bewegungen ins GoBD-Archiv (Bankbewegungen sind keine Belege, Finom bleibt die Quelle). Keine neue Abhängigkeit, kein MCP-SDK, `src/belege/konnektor.py` bleibt unverändert, `betrieb/buha.service` bleibt unverändert (`daten/` ist schon schreibbar).

## Implementation Details

Entschieden: Weg A, der Server meldet sich selbst beim Finom-MCP an (ADR-0007).

**Adresse von Finom.** Vorgabe `https://app.finom.co`; die Umgebungsvariable `BELEGE_FINOM_BASIS` ersetzt sie (nur für Tests mit der Attrappe). Die Rücksprungadresse ist `<BUHA_BASIS>/api/finom/rueckruf`.

**Zugangsdatei** `daten/finom.json` (Rechte 600, Ordner `daten/` wie bisher). Inhalt: `client_id`, `zugang` (Zugangsschlüssel), `erneuerung` (Erneuerungsschlüssel), `ablauf` (Zeitpunkt), und nur während einer laufenden Anmeldung `offen` mit `state`, `pruefwert` (PKCE) und Zeitpunkt. Geschrieben wird immer atomar (Temp-Datei im selben Ordner, `os.fsync`, `os.replace`, Rechte 600 vor dem Ersetzen) und nur unter der gemeinsamen Sperre `daten/lauf.lock`. Die Datei ist nicht im Git (`daten/` ist schon ausgeschlossen; Test prüft es).

**Verbinden (einmalig, Dienst).** `GET /api/finom/verbinden` (nur angemeldet, kein `@frei`):
1. Fehlt `client_id`, wird BuHa bei Finom registriert (RFC 7591 an `/pa/v1/oauth/register`: öffentliches Programm, `token_endpoint_auth_method=none`, Rücksprungadresse wie oben, `grant_types` `authorization_code` und `refresh_token`). Die erhaltene `client_id` wird gespeichert; es steht keine `client_id` im Repo.
2. `state` (`secrets.token_urlsafe(32)`) und PKCE-Prüfwert (S256) erzeugen, in `offen` speichern, Weiterleitung (302) zu `/pa/v1/oauth/authorize` mit `response_type=code`, `client_id`, Rücksprungadresse, `state`, `code_challenge`, `code_challenge_method=S256`.

`GET /api/finom/rueckruf` (nur angemeldet; das Cookie `SameSite=Lax` reist bei der Weiterleitung mit): Stimmt `state` nicht mit `offen` überein (`secrets.compare_digest`), fehlt `offen` oder ist es älter als 10 Minuten, antwortet 400 `{"fehler": "finom"}` und nichts wird gespeichert. Sonst wird der `code` an `/pa/v1/oauth/token` gegen Zugangs- und Erneuerungsschlüssel getauscht (mit PKCE-Prüfwert, ohne Geheimnis), `offen` gelöscht und gespeichert; Antwort 200 mit einem kurzen Text „Finom ist verbunden“. Beide Routen schreiben in der Sperre; ist sie belegt, antwortet der Dienst 409 `{"fehler": "lauf"}` wie bei den Aufgaben. Ohne Konfiguration (`KONFIG` ist `None`) 503 `{"fehler": "archiv"}`. Antworten tragen `Cache-Control: no-store` und enthalten nie einen Schlüssel.

**Holen (täglich, `belege finom`).**
1. `finom.json` lesen. Fehlt sie oder ohne Schlüssel: `ZugangFehler` („nie verbunden“).
2. Ist der Zugangsschlüssel abgelaufen oder läuft er in weniger als 60 Sekunden ab, wird er mit dem Erneuerungsschlüssel erneuert (`grant_type=refresh_token`). Gibt Finom einen neuen Erneuerungsschlüssel aus (Rotation), wird er sofort atomar gespeichert, bevor irgendetwas anderes passiert. Antwortet Finom mit 400 oder 401 (`invalid_grant`), ist das `ZugangFehler` („abgelaufen oder widerrufen“). Jeder andere Fehler (Netz, 5xx, Zeitüberschreitung) ist ein normaler Fehler.
3. MCP-Sitzung: `initialize`, `notifications/initialized`, dann `tools/call` mit `transactions__listTransactions`. Die Nachrichten sind JSON-RPC, Antworten kommen als JSON oder als SSE (`data:`-Zeilen), `Mcp-Session-Id` wird mitgeführt, der Bearer-Kopf trägt den Zugangsschlüssel. Antwortet der MCP mit 401, ist das `ZugangFehler`.
4. Zeitraum: `dateFrom` = Zeitpunkt des letzten erfolgreichen Abrufs (`finom_letzter_lauf` in `zustand.json`) minus 7 Tage Überlappung; beim ersten Lauf (kein Eintrag) kein `dateFrom`, also der gesamte Verlauf. `Hidden` bleibt aus.
5. Blättern: Die Antwort ist nach „feed date“ absteigend sortiert. Die nächste Seite fragt mit `dateBefore` = ältester Zeitpunkt der Seite ab. Weil `dateBefore` exklusiv ist, können Bewegungen mit genau gleichem Zeitpunkt an der Seitengrenze fehlen; Schutz: die nächste Seite fragt mit `dateBefore` = ältester Zeitpunkt plus 1 Sekunde und die Bewegungen werden über `id` entdoppelt. Liefert eine Seite keine neue Kennung und `limitReached` gilt noch, bricht der Abruf mit `AntwortFehler` ab (kein Endlosblättern, kein stilles Weitermachen). Ohne `limitReached` oder bei einer leeren Seite ist der Abruf zu Ende. Das Feld, das den „feed date“ trägt, wird beim ersten lesenden Abruf gegen das echte Konto belegt und hier im Changelog festgehalten; bis dahin gilt `executed`, ersatzweise `created`.
6. Unbekannte Antwort = Fehler: Fehlt `transactions`, ist es keine Liste, fehlt bei einer Bewegung `id` oder `amount` oder kommt ein JSON-RPC-Fehler oder ein unbekanntes Ergebnis, bricht der Abruf mit `AntwortFehler` ab. Es wird dann nichts gespeichert (alle Seiten werden erst gesammelt, dann in einer Transaktion geschrieben) und `finom_letzter_lauf` bleibt unverändert.
7. Speichern: `bewegungen.Speicher.speichere(liste, jetzt)` schreibt in einer SQLite-Transaktion per Upsert (`INSERT … ON CONFLICT(finom_id) DO UPDATE`). Danach setzt der Befehl `finom_letzter_lauf` auf den Beginn dieses Laufs (UTC) und speichert `zustand.json` (wie `cmd_gmail`).

**Speicher** `daten/bewegungen.sqlite` (Muster `anmeldung.py`: `isolation_level=None`, WAL, Ordner 700, Datei 600). Tabelle `transaktion` nach `docs/architektur.md`: `finom_id` (Primärschlüssel), `datum` (Zeitpunkt, ISO, UTC), `betrag` (mit Vorzeichen: `Outgoing` negativ, `Incoming` positiv; der Betrag steht in Cent als ganze Zahl, damit nichts rundet), `waehrung`, `richtung`, `status`, `gegenpartei` (`participantName`), `iban` (`participantIban`), `zweck` (`description`), `kategorie`, `roh` (die Bewegung als JSON), `erstmals` und `zuletzt` (Zeitpunkt des Laufs). Beim Upsert bleibt `erstmals` unverändert, alle anderen Felder werden überschrieben (Statuswechsel, etwa `ToPay` zu `Completed`). Die Tabelle `zuordnung` gehört zu #19. Es gibt kein Löschen.

**Befehl** `belege finom` (`schreibend=True`, damit `kern.sperre` greift; im Lauf ist die Sperre schon gehalten, `BELEGE_SPERRE_GEHALTEN=1`). Ausgabe: „N Bewegungen geholt, M neu, K aktualisiert“. Rückgabe 0 bei Erfolg, 4 bei `ZugangFehler` (Text auf stderr: „Finom-Zugang fehlt oder ist abgelaufen. Neu verbinden: <BUHA_BASIS>/api/finom/verbinden“), 1 bei jedem anderen Fehler (`AntwortFehler`, Netz; Text ohne Kopfzeilen und ohne Schlüssel), 3 bei belegter Sperre (wie bisher).

**Lauf** `scripts/taeglicher-lauf.sh`: nach `gmail` eine Zeile `timeout 10m "$BELEGE" finom`. Wegen `set -e` bricht das Skript bei jedem Fehler von `finom` ab, `touch "$STEMPEL"` wird nicht erreicht (kein Erfolgsstempel bei Finom-Fehler), und der Exit-Code 4 bleibt als Exit-Code des Skripts erhalten. Der Gmail-Teil ist dann trotzdem erledigt. `check_belege` warnt nach 26 Stunden. Ist Finom noch nie verbunden, ist das ebenfalls ein Fehler (sonst merkt niemand, dass nichts kommt).

**Sicherheit.** Schlüssel (`zugang`, `erneuerung`), `code`, `state` und PKCE-Prüfwert stehen nie im Protokoll, in der Ausgabe, in Fehlertexten, in Antworten des Dienstes, im Repo oder in Tests mit echten Werten. Fehlertexte von Finom werden auf Statuscode und das Wort `error` aus dem JSON gekürzt. Nur lesende Werkzeuge werden aufgerufen; der Code ruft ausschließlich `transactions__listTransactions` auf.

**Tests, Aufbau.** Die Finom-Attrappe ist ein lokaler aiohttp-Testserver in `tests/test_finom.py` mit den Wegen `/pa/v1/oauth/register`, `/authorize`, `/token` und `/mcp` (Antwort als JSON und als SSE, `Mcp-Session-Id`, Seiten mit Grenze 10, Sortierung absteigend, `dateBefore` und `dateFrom`). Alle Bewegungen, Namen und IBAN (Beispiel-IBAN mit `DE00`), Schlüssel und `client_id` (`test-client`) sind erfunden. Der Dienst-Teil wird mit `app_bauen(einstellungen, konfig=…)` und der Attrappe als `BELEGE_FINOM_BASIS` gebaut und meldet sich über den echten Weg an. Der Lauf-Test erweitert die Attrappe `belege` in `tests/test_taeglicher_lauf.py` um den Befehl `finom`. Es gibt keine Tests gegen das echte Konto.

## Expected Behavior

- **Input:** `belege finom` aus dem täglichen Lauf (Cron 05:17 UTC); einmalig der Aufruf von `/api/finom/verbinden` im Browser durch den angemeldeten Nutzer, danach der Rücksprung von Finom.
- **Output:** Zeile mit der Zahl der geholten, neuen und aktualisierten Bewegungen; Exit-Code 0, 1, 3 oder 4 wie oben; im Dienst 302, 200, 400, 409 oder 503.
- **Side effects:** `daten/finom.json` (Zugang, atomar), `daten/bewegungen.sqlite` (Bewegungen), `zustand.json` (`finom_letzter_lauf`). Es wird bei Finom nichts verändert; die einmalige Registrierung legt dort nur einen Programmzugang an.

## Known Limitations

- Laufzeit von Zugangs- und Erneuerungsschlüssel ist unbekannt; sie wird nach der ersten Anmeldung gemessen und in der Doku festgehalten. Läuft der Erneuerungsschlüssel ab, ist Neuverbinden nötig (Exit-Code 4).
- Der Finom-MCP ist neu und für Claude und ChatGPT gedacht; Namen und Felder können sich ändern. Das fällt durch „unbekannte Antwort = Fehler“ auf, nicht durch stilles Überspringen.
- Sortierung nach „feed date“ und Seitengrenze von 10 Bewegungen sind der Recherche entnommen; der erste lesende Abruf gegen das echte Konto belegt sie (siehe Changelog).
- Das Kreditkarten-Konto (`isCreditCardWallet`) und die doppelte Tilgung werden nur gespeichert (`roh`); die Behandlung gehört zu #19.
- Der Dienst erneuert nie selbst; nur der Lauf erneuert. Verbinden und Lauf schließen sich über die Sperre aus; ein Verbinden während des Laufs antwortet 409.

## Definition of Done

Fertig ist diese Änderung, wenn:

- [ ] Jede Acceptance Criterion unten ist durch einen automatischen Test belegt (nur gegen die Finom-Attrappe)
- [ ] Der App-Code umfasst höchstens 5 Dateien und ±250 Zeilen (ohne Tests und Doku); `konnektor.py` und `betrieb/buha.service` sind unverändert
- [ ] `docs/architektur.md` und die Betriebsdoku nennen Finom-Eingang, Speicher, Verbinden und Exit-Code 4
- [ ] In Repo, Tests und Protokollen steht weder eine echte `client_id` noch ein Schlüssel noch ein echter Kontodatensatz
- [ ] Regressionslauf grün

## Acceptance Criteria

- **AC-1:** Given der Dienst läuft mit Anmeldung und ohne gespeicherte `client_id` / When der angemeldete Nutzer `GET /api/finom/verbinden` aufruft / Then registriert er BuHa bei der Attrappe (öffentliches Programm, Rücksprungadresse `<BUHA_BASIS>/api/finom/rueckruf`), speichert die `client_id` in `daten/finom.json` (Rechte 600) und antwortet 302 zu `/pa/v1/oauth/authorize` mit `response_type=code`, `state`, `code_challenge` und `code_challenge_method=S256`; ohne Sitzung antwortet dieselbe Route 401.
  - Test: tests/test_finom.py::test_ac1_verbinden_registriert_und_leitet_weiter
  - Test: tests/test_finom.py::test_ac1_verbinden_ohne_sitzung_gesperrt
- **AC-2:** Given eine laufende Anmeldung mit gespeichertem `state` / When `GET /api/finom/rueckruf?code=…&state=…` mit richtigem `state` kommt / Then tauscht der Dienst den Code mit dem PKCE-Prüfwert gegen Zugangs- und Erneuerungsschlüssel, speichert sie atomar in `daten/finom.json` (Rechte 600), löscht `offen` und antwortet 200 ohne Schlüssel im Körper; bei falschem, fehlendem oder über 10 Minuten altem `state` antwortet er 400 `{"fehler": "finom"}` und `finom.json` bleibt unverändert.
  - Test: tests/test_finom.py::test_ac2_rueckruf_tauscht_code_und_speichert
  - Test: tests/test_finom.py::test_ac2_rueckruf_falscher_state_400_nichts_gespeichert
  - Test: tests/test_finom.py::test_ac2_rueckruf_state_nach_10_minuten_abgelaufen
- **AC-3:** Given ein Zugang und eine Attrappe mit 25 erfundenen Bewegungen in Seiten zu 10 / When `belege finom` zum ersten Mal läuft / Then liest es den gesamten Verlauf über `dateBefore`, legt genau 25 Zeilen in `bewegungen.sqlite` ab (Betrag in Cent, `Outgoing` negativ), meldet „25 Bewegungen geholt, 25 neu, 0 aktualisiert“ und endet mit 0; ein zweiter Lauf direkt danach legt keine Zeile zusätzlich an.
  - Test: tests/test_finom.py::test_ac3_erster_lauf_holt_gesamten_verlauf
  - Test: tests/test_finom.py::test_ac3_zweiter_lauf_legt_nichts_doppelt_an
- **AC-4:** Given eine Bewegung mit `id` X liegt als `ToPay` im Speicher / When ein späterer Lauf dieselbe `id` als `Completed` mit anderem Datum liefert / Then bleibt es eine Zeile, `status` und `datum` sind neu, `erstmals` bleibt unverändert und `zuletzt` ist der neue Lauf; der Lauf fragt `dateFrom` mit dem letzten erfolgreichen Abruf minus 7 Tage ab.
  - Test: tests/test_finom.py::test_ac4_statuswechsel_aktualisiert_per_finom_id
  - Test: tests/test_finom.py::test_ac4_ueberlappung_sieben_tage_im_dateFrom
- **AC-5:** Given mehrere Bewegungen haben genau den Zeitpunkt der Seitengrenze / When geblättert wird / Then fehlt keine von ihnen und keine steht doppelt im Speicher; liefert eine Seite keine neue Kennung bei gesetztem `limitReached`, bricht der Abruf mit Exit-Code 1 ab, speichert nichts und lässt `finom_letzter_lauf` unverändert.
  - Test: tests/test_finom.py::test_ac5_gleicher_zeitpunkt_an_seitengrenze_nichts_verloren
  - Test: tests/test_finom.py::test_ac5_seite_ohne_neue_kennung_bricht_ab
- **AC-6:** Given der Zugangsschlüssel ist abgelaufen / When `belege finom` läuft / Then wird er mit dem Erneuerungsschlüssel erneuert, ein neuer (rotierter) Erneuerungsschlüssel steht danach atomar in `finom.json`, bevor die Bewegungen abgefragt werden, und der Abruf gelingt; stürzt der Lauf nach der Erneuerung ab, enthält `finom.json` trotzdem den neuen Erneuerungsschlüssel.
  - Test: tests/test_finom.py::test_ac6_erneuerung_speichert_rotierten_schluessel_zuerst
  - Test: tests/test_finom.py::test_ac6_absturz_nach_erneuerung_schluessel_gesichert
- **AC-7:** Given `finom.json` fehlt, hat keinen Schlüssel, oder Finom lehnt die Erneuerung mit `invalid_grant` ab / When `belege finom` läuft / Then endet es mit Exit-Code 4, schreibt auf stderr „Finom-Zugang fehlt oder ist abgelaufen. Neu verbinden: …/api/finom/verbinden“ und legt nichts im Speicher an; ein Netzfehler oder 5xx von Finom ergibt dagegen Exit-Code 1.
  - Test: tests/test_finom.py::test_ac7_nie_verbunden_exit_4
  - Test: tests/test_finom.py::test_ac7_invalid_grant_exit_4_mit_text
  - Test: tests/test_finom.py::test_ac7_netzfehler_exit_1
- **AC-8:** Given Finom antwortet unerwartet (kein `transactions`, `transactions` keine Liste, eine Bewegung ohne `id`, JSON-RPC-Fehler, unbekanntes Ergebnis) / When `belege finom` läuft / Then endet es mit Exit-Code 1, nennt den Grund ohne Schlüssel und ohne Kopfzeilen, schreibt keine einzige Bewegung (auch nicht die der ersten Seite) und `finom_letzter_lauf` bleibt unverändert.
  - Test: tests/test_finom.py::test_ac8_unbekannte_antwort_ist_fehler_und_speichert_nichts
  - Test: tests/test_finom.py::test_ac8_letzter_lauf_bleibt_bei_fehler
- **AC-9:** Given die Attrappe antwortet auf `initialize` mit `Mcp-Session-Id` und liefert die Bewegungen als SSE / When `belege finom` läuft / Then führt es `initialize`, `notifications/initialized` und `tools/call transactions__listTransactions` in dieser Reihenfolge mit Bearer-Kopf und der Sitzungskennung aus, liest die SSE-Antwort richtig, und es wird kein anderes Werkzeug als `transactions__listTransactions` aufgerufen (nur lesend).
  - Test: tests/test_finom.py::test_ac9_mcp_ablauf_mit_sitzung_und_sse
  - Test: tests/test_finom.py::test_ac9_nur_lesendes_werkzeug
- **AC-10:** Given der tägliche Lauf mit der Attrappe `belege` / When `finom` mit Exit-Code 4 oder 1 scheitert / Then endet das Skript mit demselben Exit-Code (4 bleibt 4), `gmail` ist vorher gelaufen, der Erfolgsstempel wird nicht gesetzt; gelingt `finom`, wird der Stempel gesetzt und `finom` läuft nach `gmail` unter `timeout 10m`.
  - Test: tests/test_taeglicher_lauf.py::test_finom_fehler_stempelt_nicht
  - Test: tests/test_taeglicher_lauf.py::test_finom_zugang_abgelaufen_exit_4_ohne_stempel
  - Test: tests/test_taeglicher_lauf.py::test_finom_nach_gmail_mit_timeout_10m
- **AC-11:** Given Zugangsschlüssel, Erneuerungsschlüssel, `code`, `state` und PKCE-Prüfwert mit erfundenen, eindeutig erkennbaren Werten / When Verbinden, Rücksprung, Erneuerung, ein erfolgreicher Lauf und jeder Fehlerfall durchlaufen (Protokoll über `caplog`, Ausgabe, Antworten des Dienstes) / Then kommt keiner dieser Werte in Protokoll, stdout, stderr oder einer Antwort des Dienstes vor; `daten/finom.json` und `bewegungen.sqlite` haben Rechte 600, der Ordner 700.
  - Test: tests/test_finom.py::test_ac11_schluessel_nie_im_protokoll_oder_antwort
  - Test: tests/test_finom.py::test_ac11_rechte_600_und_700
- **AC-12:** Given der Dienst hält die Sperre `daten/lauf.lock` (Lauf läuft) / When `/api/finom/verbinden` oder `/api/finom/rueckruf` aufgerufen wird / Then antwortet er 409 `{"fehler": "lauf"}` und ändert `finom.json` nicht; `belege finom` bei belegter Sperre (ohne `BELEGE_SPERRE_GEHALTEN`) endet mit 3.
  - Test: tests/test_finom.py::test_ac12_dienst_bei_belegter_sperre_409
  - Test: tests/test_finom.py::test_ac12_befehl_bei_belegter_sperre_exit_3
- **AC-13:** Given die fertige Änderung / When der Umfang geprüft wird / Then umfasst der App-Code höchstens 5 Dateien (`finom.py`, `bewegungen.py`, `cli.py`, `dienst.py`, `taeglicher-lauf.sh`) und `src/belege/konnektor.py`, `pyproject.toml` und `betrieb/buha.service` sind unverändert; in Spec, Tests und Repo steht keine echte `client_id` (Suche nach dem Muster der Registrierungsantwort ergibt nur `test-client`).
  - Test: tests/test_finom.py::test_ac13_keine_neue_abhaengigkeit_konnektor_unveraendert
  - Test: tests/test_finom.py::test_ac13_keine_echte_client_id_im_repo

## Test Plan

Automatische Tests (jeweils an eine AC oben gebunden, GIVEN/WHEN/THEN wie in den ACs):
- `.venv/bin/python -m pytest tests/test_finom.py tests/test_taeglicher_lauf.py tests/test_dienst.py tests/test_anmeldung.py -q`
- `tests/test_finom.py` (neu): AC-1 bis AC-9 und AC-11 bis AC-13 gegen die Finom-Attrappe (aiohttp-Testserver, erfundene Daten, freier Port, `BELEGE_FINOM_BASIS`), mit einstellbarer Uhr und `tmp_path` für `daten/`.
- `tests/test_taeglicher_lauf.py` (erweitert): AC-10 mit der Attrappe `belege` (Befehl `finom`, Exit-Code über `SCHEITERT` und eine neue Variable für den Code).
- Vor der Abnahme (nicht Teil der automatischen Tests): ein einmaliger lesender Abruf gegen das eigene Konto (der Betreiber meldet sich bei Finom an); Ergebnis nur als Zahl und Feldnamen im Changelog, keine Kontodaten.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Der Weg ist durch ADR-0007 („einfachster Weg“) und die Entscheidung im Issue #18 (Weg A) gedeckt; es gibt keine neue Betreiber-Entscheidung. Die technische Wahl (JSON-RPC über aiohttp statt MCP-SDK, Zugang unter `daten/`, Erneuerung nur im Lauf) steht in `docs/architektur.md`, Abschnitt „Entscheidungen“, und wird dort ergänzt. Verworfen: B PSD2 über Enable Banking (Aufwand, Freigabe alle 180 Tage), A' Anmeldung über die Befehlszeile (Neuverbinden bräuchte Claude im Browser), D CSV von Hand (nur Notweg).

## Changelog

- 2026-12-22: Initial spec created
