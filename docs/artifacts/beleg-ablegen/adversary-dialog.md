# Adversary Dialog — beleg-ablegen
Spec: docs/specs/fast/beleg-ablegen.md
Datum: 2026-12-27 22:37

## Checkliste
- [x] **AC-1:** Given eine erfundene Rechnung, die eindeutig zu einer offenen Zahlung ohne Beleg passt / When `ablegen` mit `X-Urteil: zahlung` und deren `finom_id` / Then liegt sie unverändert im Archiv (Quelle `hochgeladen`), die Zahlung ist mit Regel `nachgereicht` zugeordnet und die Antwort ist 200 mit `finom_id`. — Beleg: 3620 passed, 1 skipped, 0 failed
- [x] **AC-2:** Given eine erfundene Rechnung ohne passende Zahlung / When `ablegen` mit `X-Urteil: ohne_zahlung` / Then steht sie als offener Anhang mit `teil_id` „hochgeladen“ und `relevanz_geprueft` in der Merkliste, die Datei liegt unter `hochgeladen/<sha256>`, im Archiv ist nichts neu. — Beleg: 3620 passed, 1 skipped, 0 failed
- [x] **AC-3:** Given eine Datei, die schon im Archiv liegt oder kein Beleg ist / When `ablegen` mit irgendeiner Bestätigung / Then 409 „geaendert“ mit dem neuen Urteil, Archiv, Zuordnung, Merkliste und Ordner bleiben unverändert. — Beleg: 3620 passed, 1 skipped, 0 failed
- [x] **AC-4:** Given die Bestätigung nennt eine andere Zahlung oder `ohne_zahlung`, das neue Urteil ist aber `zahlung` (oder umgekehrt) / When `ablegen` / Then 409 „geaendert“, nichts geschrieben. — Beleg: 3620 passed, 1 skipped, 0 failed
- [x] **AC-5:** Given ein Archivbeleg ohne gespeicherte `beleg_angaben` mit gleichem Betrag, der um dieselbe Zahlung konkurriert / When `ablegen` mit `X-Urteil: zahlung` / Then 409 „geaendert“ (neues Urteil `ohne_zahlung`), nichts zugeordnet. — Beleg: 3620 passed, 1 skipped, 0 failed
- [x] **AC-6:** Given die Sperre des Laufs ist belegt / When `ablegen` / Then 409 „lauf“, nichts geschrieben; Given die Abnahme-Instanz / Then 403 „nur-lesen“. — Beleg: 3620 passed, 1 skipped, 0 failed
- [x] **AC-7:** Given ein hochgeladener offener Anhang / When „Archivieren“ (`POST /api/aufgaben/{sha256}/archivieren`) / Then liegt die Datei unverändert im Archiv, der Eintrag ist aus der Merkliste gestrichen, die Kopie im Ordner ist gelöscht, Gmail wurde nicht gefragt. — Beleg: 3620 passed, 1 skipped, 0 failed
- [x] **AC-8:** Given ein hochgeladener offener Anhang / When `GET /api/aufgaben/{sha256}/datei` / Then kommt die Datei unverändert aus dem Ordner, ohne Gmail; fehlt die Datei oder passt die Prüfsumme nicht, 410 „weg“. — Beleg: 3620 passed, 1 skipped, 0 failed
- [x] **AC-9:** Given ein hochgeladener offener Anhang und eine offene Zahlung / When `POST …/zahlungen/{finom_id}/zuordnen` mit seiner Prüfsumme / Then wird er archiviert und zugeordnet wie ein Mail-Anhang, ohne Gmail. — Beleg: 3620 passed, 1 skipped, 0 failed
- [x] **AC-10:** Given dieselbe Datei ist schon als offener Anhang gemerkt bzw. weggelassen / When `ablegen` mit `ohne_zahlung` / Then genau ein Eintrag, Stand offen (weggelassen wird wieder offen), Antwort 200. — Beleg: 3620 passed, 1 skipped, 0 failed
- [x] **AC-11:** Given das Zuordnen wird abgewiesen, weil die Zahlung zwischen Urteil und Schreiben „Kein Beleg nötig“ wurde, oder das Archiv scheitert / When `ablegen` mit `zahlung` / Then 409 „vergeben“ bzw. 503 „archiv“, im Archiv und in der Zuordnung nichts neu. — Beleg: 3620 passed, 1 skipped, 0 failed

## Dialog

### Runde 1
**Adversary:** Zusammenfuehrung mit #260 pruefen, Positionsverwechslung postfach/ordner. Alle Aufrufstellen: `vorlage.archiviere(zustand, h, service, ziel, index_pfad, postfach, ordner)` in dienst.py:1763 und cli.py:385 (beide mit postfach vor ordner); `vorlage.hole_datei(eintrag, h, service, ordner, postfach)` in vorlage.py:172 sowie dienst.py:1718 (`None, ordner`, kein Postfach noetig); die Tests rufen `archiviere(..., ordner=ordner)` benannt auf (test_vorlage.py:428, 441). Weiche vorlage.py:145-158: hochgeladen kommt aus dem Ordner mit Pruefsummenkontrolle, sonst `imap.hole_vorgemerkt` (Gmail oder `imap:`). dienst.py:1756 holt den Gmail-Dienst nur fuer Nicht-Hochgeladene, `_firmenpostfach` umschliesst den Aufruf, `_gmail_fuer` liefert None fuer `imap:`. `_hole_eintrag` (dienst.py:1714) leitet Nicht-Hochgeladene unveraendert an `_hole` (IMAP oder Gmail wie in #260). `relevanz` (cli.py:265) uebergeht hochgeladene wegen gesetzter `relevanz_geprueft`, `--messen` schliesst sie aus (cli.py:325). Keine Konfliktmarker.
**Implementierer:** Keine Verwechslung, imap- und Gmail-Eintraege laufen wie in #260.
Code reference: src/belege/dienst.py:1763
Code reference: src/belege/vorlage.py:145
Code reference: src/belege/cli.py:385

### Runde 2
**Adversary:** Gesamtlauf `PYTHONPATH=src .venv/bin/pytest -q`: 3620 passed, 1 skipped, 0 failed (inkl. aller test_253_* und der #260-Tests fuer imap-Archivieren, Ansehen, Zuordnen, entscheiden --nimm). F001-Fix intakt: `_ablegen` im Zweig zahlung streicht nach Erfolg einen hochgeladenen Eintrag samt Kopie; Probe-Skript (Wegwerfdatei im Scratchpad) liefert weiter Eintrag None, Ordner leer, Zuordnung Z1 nachgereicht; Mail-Eintrag gleicher Pruefsumme bleibt wie in der Spec vorgesehen. AC-7/AC-9: hochgeladene Eintraege archivieren und zuordnen ohne Gmail und ohne IMAP (service None, postfach nur als Huelle).
**Implementierer:** Alles gruen, keine neuen Befunde. Die LOW-Beobachtung F002 (speichere_zustand im Zweig zahlung nicht gegen OSError gefangen) bleibt bestehen.
Code reference: src/belege/dienst.py:1437
Code reference: src/belege/vorlage.py:172
Code reference: src/belege/cli.py:326

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**VERIFIED**

Zusammenfuehrung mit #260 korrekt, Gesamtlauf 3620 passed, 1 skipped.

## Geprüfte Dateien

- sha256:314701b76603fae1c8b5a2114be0af2fd127fb884c4ef91f718dc6e7ddac1343  src/belege/cli.py
- sha256:f541cb39c8a7d7fb2826304503a2b64901df0143fb29805eeb3424b1c977d325  src/belege/dienst.py
- sha256:5c640592da3f0b770e7ed914820dddb2f150fd541d6f54e03f8c30e845a87586  src/belege/vorlage.py

## Prüfbasis

- base: 4dd85703f72770b2d79d5925885dd3c5965b285d
- blob:a9928d1a2ad220579de878dbac36f8c054e67d3b  src/belege/cli.py
- blob:10358becef8a9c9597eac0f63e3b12d8df46e72f  src/belege/dienst.py
- blob:83aece60e83dc97b93e35d4ce9252a53f30a9b24  src/belege/vorlage.py
- fp:7dda452fff44c9bb0d2160038452b66765f5e22c4279d3908f8785480069e6f2  src/belege/cli.py
- fp:eea56c2632cec1e37e29eabe70c6eea156a6b42c4f1e2a04e4e22bb2135c1345  src/belege/dienst.py
- fp:b770858902cf77417ef93f42dca7fbab98860c1cd7617252896a1bc99b767f81  src/belege/vorlage.py
