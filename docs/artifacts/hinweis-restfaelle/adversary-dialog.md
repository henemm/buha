# Adversary Dialog — hinweis-restfaelle
Spec: docs/specs/fast/hinweis-restfaelle.md
Datum: 2026-12-27 10:53

## Checkliste
- [x] **AC-1:** Given ein offener Vorschlag und ein laufendes Übernehmen / When gleichzeitig Verwerfen desselben Vorschlags kommt / Then Übernehmen 200, Verwerfen 409 `nicht-offen` (oder 404, wenn die Zahlung dann nicht mehr offen ist), im Verlauf steht genau eine Entscheidung `uebernommen`; gilt für Zahlungen und offene Anhänge. — Beleg: genau eine Entscheidung uebernommen
- [x] **AC-2:** Given ein laufendes Übernehmen / When gleichzeitig ein neuer Hinweis zum selben Schlüssel kommt / Then endet das Übernehmen mit 200, und der neue Hinweis steht im Verlauf nach der Entscheidung. — Beleg: Reihenfolge hinweis, vorschlag, entscheidung uebernommen, neuer hinweis
- [x] **AC-3:** Given der Text `"Foto \ud800"` / When er als Hinweis zu einer Zahlung oder einem Anhang gesendet wird / Then 400 `text`, nichts gespeichert; als freier Grund bei „Kein Beleg nötig“ / Then 400 `grund`, nichts gespeichert. — Beleg: alle 400 text; kein-beleg mit anderer: 400 grund; 0 neue Zeilen
- [x] **AC-4:** Given ein offener Vorschlag `archivieren` oder `weglassen` und eine länger als die Wartezeit gesperrte Bankdatenbank / When Übernehmen / Then 409 `lauf`, nichts ausgeführt, der Vorschlag bleibt offen; nach Ende der Sperre führt ein neues Übernehmen aus und speichert. — Beleg: 409 lauf nach 5,0 s, Merkliste byte-gleich, Archiv leer
- [x] **AC-5:** Given ein Übernehmen von `archivieren` oder `weglassen`, dessen Aktion scheitert / When der Fehler gemeldet wird / Then wie heute, keine Entscheidung im Verlauf, die Sperre ist wieder frei. — Beleg: 503 postfach, keine Entscheidung, BEGIN IMMEDIATE mit timeout 0 gelingt sofort

## Dialog

### Runde 1
**Adversary:** Beweise je Punkt, nicht nur gruene Tests. tests/test_dienst.py und tests/test_zahlungshinweis.py: 586 passed. Zusaetzlich eigener Ablauf per HTTP gegen den lokal gestarteten Dienst (Port 8561, BUHA_DATEN und Archiv im Scratchpad, erfundene Daten, Bankdatenbank WAL), Ueberlappung durch eine zweite Verbindung mit 1,5 s Schreibsperre.
**Implementierer:**
- AC-1: asyncio.Lock um Pruefen, Ausfuehren, Speichern. Live: Zahlung (kein-beleg) und Anhang (weglassen), Uebernehmen 200, Verwerfen bzw. zweites Uebernehmen 409 nicht-offen, im Verlauf genau eine Entscheidung uebernommen. Stoss aus 12 gemischten Aufrufen: einmal 200, elfmal 409, genau eine Entscheidung.
- AC-2: Live Zahlung und Anhang: beide 200, Reihenfolge hinweis, vorschlag, entscheidung uebernommen, neuer hinweis. _hinweis_speichern nimmt denselben Lock.
- AC-3: Live je 5 rohe Koerper (einzelne und verkehrt gepaarte Ersatzzeichen, rohe Surrogat-Bytes) an Zahlung und Anhang: alle 400 text; kein-beleg mit anderer: 400 grund; 0 neue Zeilen.
- AC-4: Live weglassen und archivieren mit 6,5 s Sperre: 409 lauf nach 5,0 s, Merkliste byte-gleich, Archiv leer, Verlauf hinweis, vorschlag; danach weglassen 200 mit entscheidung.
- AC-5: Live archivieren ohne Postfach: 503 postfach, keine Entscheidung, BEGIN IMMEDIATE mit timeout 0 gelingt sofort. Tests decken archiv, postfach, datenbank.
Code reference: src/belege/dienst.py:1195
Code reference: src/belege/dienst.py:1129
Code reference: src/belege/dienst.py:929
Code reference: src/belege/dienst.py:945
Code reference: src/belege/dienst.py:1113
Code reference: src/belege/dienst.py:1178
Code reference: src/belege/zahlungshinweis.py:161
Code reference: src/belege/zahlungshinweis.py:175

### Runde 2
**Adversary:** Fruehe Einigkeit angezweifelt. Angriffe: (1) andere Schreiber am Lock vorbei (Claude-Hintergrund speichere_ergebnis), (2) Deadlock zwischen Schreibsperre und lauf.lock, (3) Fehlerabbildung, weil die Aktion jetzt innerhalb von _zahlung_schreiben laeuft, (4) Nebenwirkung der gehaltenen Schreibsperre bei langsamem Archivieren, (5) schreibt archivieren doch in die Bankdatenbank.
**Implementierer:**
- (1) speichere_ergebnis schreibt nur, wenn der Eintrag noch der juengste ist, und verarbeitet nur Staende wartet; bei offenem Vorschlag kann nichts dazwischen geraten. Keine weiteren Schreiber von zahlung_hinweis. Code reference: src/belege/zahlungshinweis.py:185
- (2) lauf.lock wird ohne Warten genommen (LOCK_NB), daher kein gegenseitiges Haengen. Code reference: src/belege/dienst.py:1522
- (3) OSError aus der Aktion wird wie frueher zu 503 datenbank, _Abbruch und HTTPNotFound laufen durch, ohne COMMIT verwirft db.close(). Code reference: src/belege/dienst.py:950
- (4) Probe mit kuenstlich angehaltenem Archivieren: kein-beleg zu einer anderen Zahlung antwortet 409 lauf (vorher 200), Lesen der Aufgaben 200, das Uebernehmen danach 200. Tritt nur bei Aktionen ueber 5 s Wartezeit auf, nur bei Gleichzeitigkeit, und folgt aus der Festlegung der Spec. Befund F001.
- (5) _archivieren und lasse_weg nutzen Postfach, Archiv, Index und Merkliste, nicht bewegungen.sqlite. Code reference: src/belege/dienst.py:1534

Finding:
  ID: F001
  Severity: LOW
  Category: edge_case
  Code reference: src/belege/dienst.py:1173
  Description: Waehrend archivieren/weglassen bleibt die Schreibsperre der Bankdatenbank gehalten. Dauert die Aktion laenger als 5 s (Postfach, Archiv), bekommen andere Schreiber (kein-beleg, zuordnen, quelle) 409 lauf, obwohl kein taeglicher Lauf laeuft; ein Claude-Ergebnis in dieser Zeit wird verworfen und im naechsten Durchgang neu erfragt.
  Spec requirement: Festlegung "Gesperrte Bankdatenbank bei archivieren und weglassen"
  Conflict: Kein Verstoss, die Spec verlangt die Sperre; die Nebenwirkung ist dort nicht genannt. Spec-Klarstellung noetig: ist sie hingenommen?
  Remediation: In der Spec als hingenommen vermerken.

Confirmation:
  AC: AC-1
  Code reference: src/belege/dienst.py:1195
  Evidence: Lock umfasst Pruefen und _entscheidung_ausfuehren; live genau eine Entscheidung.
  Status: CONFIRMED
Confirmation:
  AC: AC-2
  Code reference: src/belege/dienst.py:1129
  Evidence: Speichern des Hinweises wartet am selben Lock; Zeitpunkt wird erst darin gebildet.
  Status: CONFIRMED
Confirmation:
  AC: AC-3
  Code reference: src/belege/dienst.py:929
  Evidence: _speicherbar in _grund und _hinweistext; live 400 text und 400 grund ohne neue Zeile.
  Status: CONFIRMED
Confirmation:
  AC: AC-4
  Code reference: src/belege/dienst.py:1178
  Evidence: BEGIN IMMEDIATE vor der Aktion; live 409 lauf, nichts ausgefuehrt, danach erfolgreich.
  Status: CONFIRMED
Confirmation:
  AC: AC-5
  Code reference: src/belege/zahlungshinweis.py:175
  Evidence: Fehler im Block ueberspringt COMMIT, close gibt die Sperre frei; live Sperre sofort frei.
  Status: CONFIRMED

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**VERIFIED**

AC-1 bis AC-5 belegt (586 Tests gruen, Ablauf im lokalen Dienst). Ein Befund LOW (F001, Spec-Klarstellung zur Nebenwirkung der gehaltenen Schreibsperre).

## Geprüfte Dateien

- sha256:3d5d47e670e061d4c47be7d7b7a030a86c0d8b65446e3bd4de9cb307ec6f8ed4  src/belege/dienst.py
- sha256:2fbdabbd32a4c0b3958dfa57fd3c42c119fd453f633d21e4fdc97ba7316c8650  src/belege/zahlungshinweis.py

## Prüfbasis

- base: 8322a71333af8cf575c30e850e6dec7194fa2a39
- blob:e6f7eac6219a79f92b9f25a376702b6336bf7337  src/belege/dienst.py
- blob:eca342c01e10823c6f3a58be4bb69e9178b48db8  src/belege/zahlungshinweis.py
- fp:8721d981df6fe14f97a7de72e3035dcdcfd31d33a743cc3510ddd19441497857  src/belege/dienst.py
- fp:66e616ec15da88837edd8242d71937c2a713c976a48843664627495284f31143  src/belege/zahlungshinweis.py
