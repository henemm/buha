# Adversary Dialog — teilweise-bezahlt
Spec: docs/specs/fast/teilweise-bezahlt.md
Datum: 2026-12-24

## Checkliste
- [x] AC-1 .. AC-6 (siehe Spec), Bewertung unten

## Dialog

### Runde 1
**Adversary:** Gesamtlauf: 1391 passed, 1 skipped (vorbestehender WebKit-Skip, tests/test_oberflaeche.py:2728), Ausgabe in test-run-output.txt. Sondierung mit erfundener tmp-Datenbank: Summe 300,00 von 480,00 liefert nur Beleg A (Zahlungen nach Datum, Zeitstempel auf 10 Zeichen gekürzt); Summe gleich, Summe größer, gemischte Regeln (teil+nummer), nur nummer, ohne Zuordnung, Brutto 0, negativ, null, ohne Angaben, kaputtes JSON, anderer Programmstand: alle ohne Eintrag. Datei fehlt, 0-Byte-Datei, je eine fehlende Tabelle: leer, nichts angelegt, Bytes der Datenbank unverändert, Verzeichnis unverändert (mode=ro).
**Implementierer:** (nicht beteiligt, Isolation)

Confirmation:
  AC: AC-1
  Code reference: src/belege/zuordnung.py:111
  Evidence: Sondierung A: rechnungsbetrag 48000, Zahlungen 2026-11-12/20000 vor 2026-12-03/10000 trotz umgekehrter Einfügereihenfolge (ORDER BY tag, finom_id).
  Status: CONFIRMED

Confirmation:
  AC: AC-2
  Code reference: src/belege/zuordnung.py:118
  Evidence: Alle Ausschlussfälle und fehlende Datei/Tabelle liefern {}; Datei bleibt byteidentisch, keine neue Datei (mode=ro, Tabellenprüfung vor Abfrage).
  Status: CONFIRMED

Confirmation:
  AC: AC-3
  Code reference: src/belege/dienst.py:899
  Evidence: Feld teilzahlung nur für Schlüssel aus lies_teilzahlungen, offen = Rechnungsbetrag minus Summe; Test test_5_ac3 grün (offen 18000, übrige Belege ohne Feld, je Abruf neu gelesen).
  Status: CONFIRMED

Confirmation:
  AC: AC-4
  Code reference: src/belege/dienst.py:902
  Evidence: except (sqlite3.Error, OSError) setzt teile = {}; Liste kommt mit 200; test_5_ac4 grün.
  Status: CONFIRMED

Confirmation:
  AC: AC-5
  Code reference: src/belege/web/app.js:195
  Evidence: Marke 'marke m-warn' per el() mit textContent (app.js:179, nie HTML, kein innerHTML in der Änderung); Block zahlungSetzen (app.js:231) mit Wortlauten aus T[...], die 5 Schlüssel in texte_de.py stimmen wörtlich mit der Spec-Tabelle; vollDatum ergibt TT.MM.JJJJ, euro deutsch; Playwright-Test grün.
  Status: CONFIRMED

Confirmation:
  AC: AC-6
  Code reference: src/belege/web/app.js:232
  Evidence: zahlungSetzen setzt hidden = !tz und leert die Liste; Server gibt bei Summe = Betrag kein Feld mehr (zuordnung.py:139 strikt kleiner); Playwright-Test AC-6 grün.
  Status: CONFIRMED

Confirmation:
  AC: Wortlaute
  Code reference: src/belege/texte_de.py:42
  Evidence: belege.marke.teilweise, beleg.zahlung, beleg.rechnungsbetrag, beleg.zahlung.vom, beleg.offen wörtlich wie Spec.
  Status: CONFIRMED

### Runde 2
**Adversary:** Gegenprobe zu eigenen Annahmen. (a) Annahme "alle Fehler fangen": Brutto "NaN" in beleg_angaben löst Decimal-InvalidOperation aus, nicht gefangen in lies_teilzahlungen (zuordnung.py:136, Vergleich außerhalb des try) und nicht im Dienst (dienst.py:902 fängt nur sqlite3.Error, OSError): ganze Liste würde 500 liefern. Praktisch nur bei beschädigtem Zwischenstand; _aus_json schreibt aus echten Angaben nie NaN. (b) Annahme "JOIN ist harmlos": eine Zuordnungszeile ohne Transaktion fällt aus dem INNER JOIN (zuordnung.py:121), die Summe sinkt, "Noch offen" wird zu groß (Probe: 30,00 € statt 60,00 € Zahlung, offen überhöht). Im Betrieb entsteht eine Zuordnung nur zu einer vorhandenen Transaktion. (c) Annahme "hidden wirkt": #belegZahlung hat kein display, hidden greift. (d) Skip ist vorbestehend, kein Beitrag der Änderung. (e) Docs (architektur.md, webapp-belege-ansehen.md) sind noch nicht geändert: Definition of Done, kein AC.

Finding:
  ID: F001
  Severity: LOW
  Category: edge_case
  Code reference: src/belege/zuordnung.py:136
  Description: Brutto 'NaN' im Zwischenstand wirft decimal.InvalidOperation (a.brutto > 0), nicht Teil des try; dienst.py:902 fängt es nicht, GET /api/belege würde 500 liefern statt Feld weglassen.
  Spec requirement: AC-4 — Fehler: Feld fehlt, Liste kommt (Spec nennt nur sqlite3.Error/OSError)
  Conflict: Nur bei künstlich beschädigten Daten; Spec deckt es wörtlich nicht ab.
  Remediation: Vergleich in das try der Schleife ziehen (except Exception: continue).

Finding:
  ID: F002
  Severity: LOW
  Category: edge_case
  Code reference: src/belege/zuordnung.py:121
  Description: INNER JOIN auf transaktion lässt Zuordnungszeilen ohne Transaktion still weg; Summe zu klein, offen zu hoch.
  Spec requirement: AC-1 — Summe aller Zahlungen
  Conflict: Nur bei verwaister Zuordnung, die der Betrieb nicht erzeugt.
  Remediation: Optional LEFT JOIN oder Beleg überspringen, wenn Zeilenzahl abweicht.

Finding:
  ID: F003
  Severity: LOW
  Category: spec_violation
  Code reference: src/belege/web/app.js:231
  Description: Docs aus der Definition of Done (docs/architektur.md, docs/specs/fast/webapp-belege-ansehen.md) sind im Diff nicht enthalten.
  Spec requirement: Definition of Done — Doku aktualisiert
  Conflict: Noch offen, gehört in die nächste Phase; kein AC.
  Remediation: Vor Abschluss nachziehen.

## Herkunft der Vorbedingungen

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict

═══════════════════════════════════════
VERDICT: VERIFIED
═══════════════════════════════════════
Tests: 1391 passed, 0 failed, 1 übersprungen (vorbestehend, WebKit-PDF)
Edge cases: geprüft, drei LOW-Hinweise (F001-F003), kein Bruch eines AC
Regressions: None found
Checklist: 6/6 points proven

## Geprüfte Dateien

- sha256:480e4010b3f3e477f2c62cba9367359462b7a4f416724d1ce682d80a45f9cbac  src/belege/dienst.py
- sha256:c18d934500e9e1f7a71a5b5dcbf8a21f14d6b50cc692b58b45f9032a1985d428  src/belege/texte_de.py
- sha256:fcb709aa4902f4a22a7b9e101ae091011ffc6cd6764e5702619a29840b44eea0  src/belege/web/app.js
- sha256:a38edecbb8bf5fd8948c61ff7fbffb7fb4c3b8ea2038f656f3f61f81b1890188  src/belege/zuordnung.py

## Prüfbasis

- base: ee031d52a2875372e41e35621fe6f79ffc74fc0a
- blob:03e41594ee07d7f550cc1a8ee23b789b2ab1db96  src/belege/dienst.py
- blob:0221d27e9c953bdd64078c58cb2302d988d1b164  src/belege/texte_de.py
- blob:94d09e7d70b78fc0e418f1eec328817d279abfda  src/belege/web/app.js
- blob:94c47adf8c28ae56c2d0db628819869f7d44057f  src/belege/zuordnung.py
- fp:d61622132349c44c4f237711a9a1cbeeb637911d64fe60b6417a6f9cab97bb27  src/belege/dienst.py
- fp:1a6f3b39c1407979243e78d7855e36cb1b5559d4d6f1eed67b2668e13a13e419  src/belege/texte_de.py
- fp:6fa1170cfec9af304c492b430a34e824411d0aafaee986f90b618a6a10feb206  src/belege/web/app.js
- fp:f88866ef42140e83f4849fd0dbbbfcfa60f309f83f1371325ee98af1baff7ab9  src/belege/zuordnung.py

## Geprüfte Dateien

- sha256:480e4010b3f3e477f2c62cba9367359462b7a4f416724d1ce682d80a45f9cbac  src/belege/dienst.py
- sha256:c18d934500e9e1f7a71a5b5dcbf8a21f14d6b50cc692b58b45f9032a1985d428  src/belege/texte_de.py
- sha256:fcb709aa4902f4a22a7b9e101ae091011ffc6cd6764e5702619a29840b44eea0  src/belege/web/app.js
- sha256:a38edecbb8bf5fd8948c61ff7fbffb7fb4c3b8ea2038f656f3f61f81b1890188  src/belege/zuordnung.py

## Prüfbasis

- base: ee031d52a2875372e41e35621fe6f79ffc74fc0a
- blob:03e41594ee07d7f550cc1a8ee23b789b2ab1db96  src/belege/dienst.py
- blob:0221d27e9c953bdd64078c58cb2302d988d1b164  src/belege/texte_de.py
- blob:94d09e7d70b78fc0e418f1eec328817d279abfda  src/belege/web/app.js
- blob:94c47adf8c28ae56c2d0db628819869f7d44057f  src/belege/zuordnung.py
- fp:d61622132349c44c4f237711a9a1cbeeb637911d64fe60b6417a6f9cab97bb27  src/belege/dienst.py
- fp:1a6f3b39c1407979243e78d7855e36cb1b5559d4d6f1eed67b2668e13a13e419  src/belege/texte_de.py
- fp:6fa1170cfec9af304c492b430a34e824411d0aafaee986f90b618a6a10feb206  src/belege/web/app.js
- fp:f88866ef42140e83f4849fd0dbbbfcfa60f309f83f1371325ee98af1baff7ab9  src/belege/zuordnung.py
