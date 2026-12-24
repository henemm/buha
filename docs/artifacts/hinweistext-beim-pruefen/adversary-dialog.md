# Adversary Dialog — hinweistext-beim-pruefen
Spec: docs/specs/fast/hinweistext-beim-pruefen.md
Datum: 2026-12-24 16:07

## Checkliste
- [x] **AC-1:** Given die Konten „Software und Lizenzen“ und „Reisekosten“ / When der Hinweis „Software“ gedeutet wird / Then ist das Konto „Software und Lizenzen“ die Deutung mit Quelle „kontoname“; „Lizenz“ trifft dasselbe Konto, „Büromaterial“ trifft keines.
- [x] **AC-2:** Given ein früherer Hinweis „Cloud“ mit Gegenkonto X / When „cloud“ oder „Cloud!“ gedeutet wird / Then gilt Gegenkonto X mit Quelle „frueher“, auch wenn ein Kontoname besser passt; bei zwei früheren gleichen Hinweisen das jüngere.
- [x] **AC-3:** Given zwei Konten mit gleich guter Übereinstimmung, ein Hinweis ohne Treffer oder nur Füllwörter / When gedeutet wird / Then gibt es kein Konto; bei Gleichstand ist `mehrdeutig` wahr, sonst falsch.
- [x] **AC-4:** Given frühere Entscheidungen auf Gegenkonto X mit zweimal Schlüssel 401 und einmal 402 / When ein Hinweis auf X deutet / Then ist der Schlüssel 401; ohne frühere Entscheidung kein Schlüssel.
- [x] **AC-5:** Given ein offener Beleg / When `entscheide` mit Hinweis „ Software “ läuft / Then ist „Software“ gespeichert; ein Hinweis mit 81 Zeichen, eine Zahl als Hinweis führt zu ValueError und nichts wird gespeichert; ohne Hinweis wie bisher; eine Datenbank ohne die Spalte läuft fehlerfrei.
- [x] **AC-6:** Given eine Entscheidung mit Hinweis „Software“ auf Beleg A eines Ausstellers / When ein neuer Beleg desselben Ausstellers vorgeschlagen wird / Then kommt er mit dem gewählten Konto und ohne neuen Hinweis als sicher.
- [x] **AC-7:** Given der Dienst / When `POST …/hinweis` mit „Software“ kommt / Then 200 mit Konto, Schlüssel (falls bekannt), Quelle, und die Datenbank ist unverändert; unbekannter Beleg 404; leerer, zu langer oder nicht-String-Text 400; `entscheiden` mit `hinweis` speichert ihn, mit ungültigem 400.
- [x] **AC-8:** Given ein erfundenes Kontoblatt / When `hinweis_messen.py` läuft / Then stehen nur Zahlen und Quote in der Ausgabe, keine Namen, Konten oder Beträge, und die Regel ohne Modell liefert reproduzierbar dieselben Zahlen.

## Dialog

### Runde 1
**Adversary:** Konfliktaufloesung: `git diff origin/main -- buchungen.py dienst.py` zeigt nur Hinweis-Zusaetze (Import, Spalte hinweis, _spalte_hinweis, _gepruefter_hinweis, entscheide(hinweis), deute, _deutung, buchung_hinweis, Route /hinweis); setze_privat (buchungen.py:328), _privat_stand (:119), bezahlung-Tabelle (:34), buchung_privat (dienst.py:579) und Route /privat (dienst.py:1105) tauchen im Diff nicht auf, sind also unversehrt. NFC-Probe: NFD "Büro Größe" ergibt dieselben Woerter wie NFC (buero, groesse); deute mit NFD-Hinweis trifft "Bürokosten". Zeilennummer-Probe mit erfundenem Kontoblatt: kaputtes Datum in Zeile 5 -> "Kontoblatt Zeile 5 unlesbar" (Kopf Zeile 2), kaputte Kontonummer Zeile 4 -> Zeile 4; Exit 1 auf stderr, kein Zellwert (GEHEIM, abcSECRET) in der Ausgabe; gueltiges Blatt Exit 0, nur Zahlen. Zusammenspiel privat+hinweis (Scratchpad-Test, erfundene Daten): setze_privat True, entscheide mit Hinweis, deute fuer anderen Beleg liefert 6815/402/frueher, Zuruecknehmen von privat aendert die Deutung nicht, bezahlung und entscheidung getrennt und beide korrekt. Tests: 517 passed.
**Implementierer:** keine Einwaende.

### Runde 2
**Adversary:** Risiko niedrig, eine Runde genuegt; alle 8 Punkte wurden mit Tests und Proben belegt.
**Implementierer:** -


## Bestaetigungen
Confirmation:
  AC: AC-1
  Code reference: src/belege/hinweis.py:30
  Evidence: woerter normalisiert NFC, faltet Umlaute; Kontoname-Treffer unveraendert, Probe mit NFD bestaetigt.
  Status: CONFIRMED

Confirmation:
  AC: AC-2
  Code reference: src/belege/buchungen.py:404
  Evidence: fruehere Hinweise aus entscheidung nach zeitpunkt/rowid; Probe liefert quelle frueher.
  Status: CONFIRMED

Confirmation:
  AC: AC-3
  Code reference: src/belege/buchungen.py:392
  Evidence: deute liefert Deutung mit mehrdeutig; Tests tests/test_hinweis.py gruen (517 passed).
  Status: CONFIRMED

Confirmation:
  AC: AC-4
  Code reference: src/belege/buchungen.py:406
  Evidence: Schluessel je Gegenkonto aus Entscheidungen gesammelt; Probe 402 nach Entscheidung 402, sonst None.
  Status: CONFIRMED

Confirmation:
  AC: AC-5
  Code reference: src/belege/buchungen.py:358
  Evidence: _gepruefter_hinweis vor der Transaktion (ValueError, nichts gespeichert); _spalte_hinweis ruestet nach; Konfliktstelle mit #7 intakt.
  Status: CONFIRMED

Confirmation:
  AC: AC-6
  Code reference: src/belege/buchungen.py:377
  Evidence: Entscheidung und Regel entstehen wie bisher, Hinweis nur Zusatzspalte; Test test_15_ac6 gruen.
  Status: CONFIRMED

Confirmation:
  AC: AC-7
  Code reference: src/belege/dienst.py:609
  Evidence: buchung_hinweis: 404/400/200, speichert nichts; entscheiden reicht d.get("hinweis") durch; /privat-Route daneben unversehrt (dienst.py:579, :1105).
  Status: CONFIRMED

Confirmation:
  AC: AC-8
  Code reference: werkzeuge/hinweis_messen.py:28
  Evidence: Fehlermeldung nur mit Zeilennummer (richtig: Datenzeile + Kopf + 1), Probe ohne Zellwerte; Ausgabe nur Zahlen und Quote.
  Status: CONFIRMED

Weitere Datei: Code reference: src/belege/dienst.py:1105 (Konfliktstelle, Route /privat und /hinweis nebeneinander)

## Herkunft der Vorbedingungen

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
Findings: keine.
VERDICT: VERIFIED
Tests: 517 passed, 0 failed, 0 uebersprungen
Edge cases: NFC, Zeilennummer, privat+hinweis geprueft, nichts gebrochen
Regressions: None found
Checklist: 8/8 points proven

## Geprüfte Dateien

- sha256:5df4fbf678b4d7235554a40dd503d98d318e7a1c67a5c756b4a17020ccd0fa9e  src/belege/buchungen.py
- sha256:ca83e855fbb8599fd3c126cea7256778ef835f5407fa1bd8ccd300647d3630f0  src/belege/dienst.py
- sha256:696b0e18497125bde7df7d5d1795bb14999ff27d55a74ce5fe9bd679f54891e9  src/belege/hinweis.py
- sha256:5384365d33b261442d7eb6131d18981fa4f9609ee2abb40157ade089ae4c9ce7  werkzeuge/hinweis_messen.py

## Prüfbasis

- base: 4191e3a4f2b28523cf271d4d145bc76b6ce6ba78
- blob:d90a9d89483c61b0459985eb5a9f1f138c2d59b4  src/belege/buchungen.py
- blob:1d26fdb042d2bcb2c50d3d70b47d3f43dcd12813  src/belege/dienst.py
- blob:9b618b02037830a74e3cebdf525979962a635526  src/belege/hinweis.py
- blob:db66891cc9f74e6213b5bc6b0dc5b79fe134311c  werkzeuge/hinweis_messen.py
- fp:a508b67554bec7608222f9d3680e9616280c590fcfdfb49103fd514bad83b220  src/belege/buchungen.py
- fp:97d18ae2fe4e8ee54b24d66e78612e6b164b1db27abc134ee7a59afd265da7b7  src/belege/dienst.py
- fp:2a12040ccfd44e6be5114ce948cdefd6806b88145f1265554c04e3c66c013b68  src/belege/hinweis.py
- fp:cbb210747c0ea0788c4c35b813c36fb9927ff441558175fd0f381ef56e91b29b  werkzeuge/hinweis_messen.py

## Geprüfte Dateien

- sha256:5df4fbf678b4d7235554a40dd503d98d318e7a1c67a5c756b4a17020ccd0fa9e  src/belege/buchungen.py
- sha256:ca83e855fbb8599fd3c126cea7256778ef835f5407fa1bd8ccd300647d3630f0  src/belege/dienst.py
- sha256:696b0e18497125bde7df7d5d1795bb14999ff27d55a74ce5fe9bd679f54891e9  src/belege/hinweis.py
- sha256:5384365d33b261442d7eb6131d18981fa4f9609ee2abb40157ade089ae4c9ce7  werkzeuge/hinweis_messen.py

## Prüfbasis

- base: 4191e3a4f2b28523cf271d4d145bc76b6ce6ba78
- blob:d90a9d89483c61b0459985eb5a9f1f138c2d59b4  src/belege/buchungen.py
- blob:1d26fdb042d2bcb2c50d3d70b47d3f43dcd12813  src/belege/dienst.py
- blob:9b618b02037830a74e3cebdf525979962a635526  src/belege/hinweis.py
- blob:db66891cc9f74e6213b5bc6b0dc5b79fe134311c  werkzeuge/hinweis_messen.py
- fp:a508b67554bec7608222f9d3680e9616280c590fcfdfb49103fd514bad83b220  src/belege/buchungen.py
- fp:97d18ae2fe4e8ee54b24d66e78612e6b164b1db27abc134ee7a59afd265da7b7  src/belege/dienst.py
- fp:2a12040ccfd44e6be5114ce948cdefd6806b88145f1265554c04e3c66c013b68  src/belege/hinweis.py
- fp:cbb210747c0ea0788c4c35b813c36fb9927ff441558175fd0f381ef56e91b29b  werkzeuge/hinweis_messen.py
