# Mini-Spec: Beleg an BuHa geben, Schritt 2: geprüfte Datei ablegen oder merken (#253)

## Ausgangslage
#252 liefert `POST /api/beleg/pruefen`: ein Urteil über eine Datei (`schon_da`, `kein_beleg`, `zahlung`, `ohne_zahlung`),
ohne etwas zu schreiben. Was nach der Bestätigung im Blatt (#254) geschieht, fehlt: „Ablegen und zuordnen“ und „Merken“.
Offene Anhänge der Merkliste stammen heute immer aus einer Mail und werden zum Ansehen und Archivieren neu aus dem Postfach
geholt; eine hochgeladene Datei hat keine Mail dahinter.

## Scope
Nur Server (Weg, Merkliste, Weiche zum Holen der Datei) und ADR-0014. Nicht dabei: die Oberfläche (#254), Änderungen an
`pruefen` außer den vollständigen Mitbewerbern beim Ablegen.

## Lösung
1. **Neuer Weg `POST /api/beleg/ablegen`** (dienst.py): Körper = dieselbe Datei roh, Name in `X-Dateiname` (gleiche Prüfung
   von Größe, Name und Art wie `pruefen`), dazu die Bestätigung `X-Urteil` (`zahlung` oder `ohne_zahlung`) und bei `zahlung`
   `X-Zahlung` (die `finom_id` aus dem Urteil). Abnahme-Instanz (`nur_lesen`): 403 „nur-lesen“.
2. **Neu urteilen in der Sperre des Laufs** (`_sperre`, belegt: 409 „lauf“), mit derselben Funktion wie `pruefen`, aber mit
   vollständigen Mitbewerbern (Befund F003 aus #252): Archivbelege ohne gespeicherte `beleg_angaben` werden aus dem Archiv
   gelesen und ausgelesen (`auslesen.lies`), wie der Lauf in `cmd_zuordnen`; sie zählen für `archiv_gleich` und als freie
   Belege. Weicht das neue Urteil von der Bestätigung ab (anderes Urteil oder andere Zahlung), wird nichts geschrieben:
   409 `{"fehler": "geaendert", "urteil": <neues Urteil>}`.
3. **`zahlung`:** wie das Nachreichen (#85/#113): zuordnen (`Speicher.nachreichen`, Regel `nachgereicht`) und in derselben
   Schreib-Transaktion unverändert ins Archiv (Quelle `hochgeladen`, `quell_info` mit `finom_id`); abgewiesen (Zahlung oder
   Datei schon vergeben, „Kein Beleg nötig“): 409 „vergeben“, nichts abgelegt; Archiv scheitert: 503 „archiv“, Zahlung bleibt
   offen.
4. **`ohne_zahlung`:** als offener Anhang merken (vorlage.py). Die Datei wird unter `daten/hochgeladen/<sha256>` gespeichert
   (erst in eine Zwischendatei, dann umbenannt), dann der Eintrag in die Merkliste: `stand` offen, `teil_id` „hochgeladen“,
   `mail_id` „hochgeladen:<sha256>“, Dateiname, heutiges Datum, `von` „BuHa“, `betreff` „in BuHa gegeben“, `grund` aus dem
   Urteil, `angaben` wie bei Mail-Anhängen, `relevanz_geprueft` gesetzt (das Modell lässt eine bewusst gegebene Datei nie
   automatisch weg). Schon offen: nichts geändert (Erfolg). Weggelassen: wieder offen (`vorlage.zurueck`).
5. **Hochgeladene Einträge überall wie Anhänge:** eine Weiche `vorlage.hole_datei` liefert für `teil_id` „hochgeladen“ die
   Datei aus dem Ordner (Prüfsumme muss stimmen, sonst wie „nicht mehr im Postfach“), sonst wie bisher aus Gmail. Sie nutzen
   `vorlage.archiviere` (Knopf „Archivieren“, Zuordnen eines offenen Anhangs, `belege entscheiden --nimm`) und das Ansehen
   (`GET /api/aufgaben/{sha256}/datei`). Nach erfolgreichem Archivieren wird die Datei im Ordner gelöscht (nur die Kopie
   außerhalb des Archivs). `belege relevanz --messen` lässt hochgeladene Einträge aus.
6. **Antwort bei Erfolg:** 200 `{"ok": true, "urteil": …, "sha256": …, "dateiname": …}`, bei `zahlung` zusätzlich `finom_id`.
7. **ADR-0014 ergänzen:** Upload ohne Zahlung, BuHa prüft, erst die Bestätigung schreibt, der Server urteilt neu.

Restrisiko: Kommt dieselbe Datei später per Mail und wird archiviert, streicht der Lauf den offenen Eintrag; die Kopie im
Ordner bleibt liegen (harmlos, wird bei erneutem Hochladen überschrieben).

## Acceptance Criteria
- **AC-1:** Given eine erfundene Rechnung, die eindeutig zu einer offenen Zahlung ohne Beleg passt / When `ablegen` mit `X-Urteil: zahlung` und deren `finom_id` / Then liegt sie unverändert im Archiv (Quelle `hochgeladen`), die Zahlung ist mit Regel `nachgereicht` zugeordnet und die Antwort ist 200 mit `finom_id`.
- **AC-2:** Given eine erfundene Rechnung ohne passende Zahlung / When `ablegen` mit `X-Urteil: ohne_zahlung` / Then steht sie als offener Anhang mit `teil_id` „hochgeladen“ und `relevanz_geprueft` in der Merkliste, die Datei liegt unter `hochgeladen/<sha256>`, im Archiv ist nichts neu.
- **AC-3:** Given eine Datei, die schon im Archiv liegt oder kein Beleg ist / When `ablegen` mit irgendeiner Bestätigung / Then 409 „geaendert“ mit dem neuen Urteil, Archiv, Zuordnung, Merkliste und Ordner bleiben unverändert.
- **AC-4:** Given die Bestätigung nennt eine andere Zahlung oder `ohne_zahlung`, das neue Urteil ist aber `zahlung` (oder umgekehrt) / When `ablegen` / Then 409 „geaendert“, nichts geschrieben.
- **AC-5:** Given ein Archivbeleg ohne gespeicherte `beleg_angaben` mit gleichem Betrag, der um dieselbe Zahlung konkurriert / When `ablegen` mit `X-Urteil: zahlung` / Then 409 „geaendert“ (neues Urteil `ohne_zahlung`), nichts zugeordnet.
- **AC-6:** Given die Sperre des Laufs ist belegt / When `ablegen` / Then 409 „lauf“, nichts geschrieben; Given die Abnahme-Instanz / Then 403 „nur-lesen“.
- **AC-7:** Given ein hochgeladener offener Anhang / When „Archivieren“ (`POST /api/aufgaben/{sha256}/archivieren`) / Then liegt die Datei unverändert im Archiv, der Eintrag ist aus der Merkliste gestrichen, die Kopie im Ordner ist gelöscht, Gmail wurde nicht gefragt.
- **AC-8:** Given ein hochgeladener offener Anhang / When `GET /api/aufgaben/{sha256}/datei` / Then kommt die Datei unverändert aus dem Ordner, ohne Gmail; fehlt die Datei oder passt die Prüfsumme nicht, 410 „weg“.
- **AC-9:** Given ein hochgeladener offener Anhang und eine offene Zahlung / When `POST …/zahlungen/{finom_id}/zuordnen` mit seiner Prüfsumme / Then wird er archiviert und zugeordnet wie ein Mail-Anhang, ohne Gmail.
- **AC-10:** Given dieselbe Datei ist schon als offener Anhang gemerkt bzw. weggelassen / When `ablegen` mit `ohne_zahlung` / Then genau ein Eintrag, Stand offen (weggelassen wird wieder offen), Antwort 200.
- **AC-11:** Given das Zuordnen wird abgewiesen, weil die Zahlung zwischen Urteil und Schreiben „Kein Beleg nötig“ wurde, oder das Archiv scheitert / When `ablegen` mit `zahlung` / Then 409 „vergeben“ bzw. 503 „archiv“, im Archiv und in der Zuordnung nichts neu.

## Test Plan
- Dienst-Tests (aiohttp-Testclient, lokales Archiv, erfundene PDFs und Bewegungen) je AC-1 bis AC-11, zuerst rot.
- Einheitstests für `vorlage.merke_hochgeladen`, `vorlage.hole_datei` und `vorlage.archiviere` mit hochgeladenem Eintrag.
- Lauf der betroffenen Testdateien (Dienst, Merkliste, Prüfen, Nachreichen), danach Gesamtlauf.

## Definition of Done
- Alle AC durch Tests belegt, betroffene Tests und Gesamtlauf grün.
- Ablauf im lokal gestarteten Dienst mit erfundener Datei durchgespielt (prüfen, ablegen, ansehen, archivieren).
- ADR-0014 ergänzt, Issue #253 mit Ergebnis kommentiert.

## Dateien
`src/belege/dienst.py`, `src/belege/vorlage.py`, `src/belege/cli.py`, `docs/adr/0014-beleg-nachreichen-mit-bestaetigung.md`,
Tests in `tests/` (nur erfundene Dateien).
