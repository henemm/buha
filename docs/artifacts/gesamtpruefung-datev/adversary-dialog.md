# Adversary Dialog — gesamtpruefung-datev
Spec: docs/specs/datev/gesamtpruefung.md
Datum: 2026-12-25 08:20

## Checkliste
- [ ] **Input:** Belegordner oder ZIP, Kontoblatt, wahlweise Finom-CSV, `config.toml`
- [ ] **Output:** Bericht außerhalb des Repos, Urteile je Schritt auf dem Bildschirm
- [ ] **Side effects:** genau eine neue Berichtsdatei; nichts in `daten/`, im Archiv oder im Repo
- [ ] **AC-1:** Given ein erfundener Belegordner und ein erfundenes Kontoblatt / When `gesamt_messen.py` einmal läuft / Then enthält der Bericht alle fünf Schritte mit Ziel, Quote, Abdeckung und Urteil, und der Ausgang ist 0, auch wenn ein Ziel verfehlt ist.
- [ ] **AC-2:** Given derselbe Bestand als Ordner und als ZIP, darin eine Datei doppelt / When beide gemessen werden / Then sind die Ergebnisse gleich, und die doppelte Datei zählt einmal.
- [ ] **AC-3:** Given ein Lieferant, dessen einzige Rechnung im Kontoblatt auf zwei Zeilen aufgeteilt ist / When der Buchungsvorschlag gemessen wird / Then ist der Lieferant für diesen Beleg unbekannt, weil keine der beiden eigenen Zeilen mitgelernt wird.
- [ ] **AC-4:** Given eine Rechnung, die genau wie vom Steuerbüro vorgeschlagen wird, und eine mit anderem Gegenkonto / When der Paketvergleich läuft / Then zählt die erste als richtig und die zweite als falsch mit der Ursache „Gegenkonto“, und eine unsichere Rechnung zählt als offen statt als falsch.
- [ ] **AC-5:** Given eine Lieferanten-Gutschrift und eine Rechnung mit zwei Steuersätzen, beide wie vom Steuerbüro gebucht / When der Paketvergleich läuft / Then stimmen Soll/Haben-Richtung und alle Teilzeilen überein, und beide stehen in ihrer Sonderfall-Gruppe.
- [ ] **AC-6:** Given keine Finom-CSV / When die Zuordnung gemessen wird / Then werden die Bankzeilen des Kontoblatts ohne Belegfeld 1 als Zahlungen verwendet, und das Urteil lautet „nicht belegbar“ mit dem Zusatz der Näherung; mit Finom-CSV lautet es „erreicht“ oder „nicht erreicht“, und Bankzeilen ohne passende Zeile im Export stehen als Lücke im Bericht.
- [ ] **AC-7:** Given ein Berichtsordner in einem Git-Repo oder unter `daten/` / When der Aufruf startet / Then endet er mit Ausgang 1 und einer Meldung, ohne zu messen und ohne eine Datei anzulegen.
- [ ] **AC-8:** Given ein erfolgreicher Lauf / When Bildschirmausgabe und Berichtsdatei geprüft werden / Then enthält der Bildschirm keine Quoten, Dateinamen, Namen oder Beträge, und die Berichtsdatei hat die Rechte 600.
- [ ] **AC-9:** Given ein Lauf mit erfundenem Bestand / When Eingabeordner und Kontoblatt vorher und nachher verglichen werden / Then sind sie unverändert, und kein Wegwerfordner bleibt übrig, auch nicht nach einem Abbruch.
- [ ] **AC-11:** Given ein Barbeleg, ein Beleg mit privater Karte, eine Rechnung in Fremdwährung ohne Zahlung und eine § 13b-Rechnung, alle beim Lieferanten gebucht / When der Paketvergleich läuft / Then bucht der Barbeleg gegen das Verrechnungskonto und zählt als Abweichung „privat bezahlt“, der Beleg mit privater Karte und die Fremdwährung zählen als offen mit ihrem Grund, die § 13b-Rechnung zählt als richtig, und jeder steht in seiner Gruppe mit deren Urteil.
- [ ] **AC-12:** Given ein Bestand, in dem weniger als die Hälfte der Belege einen Vorschlag der Stufen „sicher“ oder „wahrscheinlich“ hat und diese alle stimmen / When der Lauf endet / Then lautet das Urteil „erreicht, aber nur für einen kleinen Teil der Belege“.
- [ ] **AC-10:** Given der echte Bestand auf dem Server / When der Gesamtdurchlauf läuft / Then endet er in höchstens zwei Minuten, das Ticket #51 nennt je Schritt das Urteil ohne Zahlen, und jede Abweichungsursache hat ein eigenes Folge-Issue mit erfundenem Beispiel unter #14.

## Dialog

### Runde 1
**Adversary:** Zehn Befunde. Volllauf mit .claude/testumgebung: 1798 passed, 37 failed, 1 skipped (test_dienst, test_oberflaeche, test_gmail, test_vorlage; u. a. fehlende Module googleapiclient/httplib2; keine Quelldatei dieser Tests im Diff). qa_gate --run scheiterte, weil .venv kein pytest hat. Gezielt: 55 passed (gesamt, zuordnung).

Finding:
  ID: F001
  Severity: HIGH
  Category: spec_violation
  Code reference: werkzeuge/zuordnung_messen.py:145
  Description: Zuordnen wertet nur die 1:1-Paare (ist) aus; Sammel- und Teilzahlungen (menge) zaehlen im Werkzeug nicht. Versuch: richtig zugeordnete Sammelzahlung (zuordnung_messen: sammel richtig=1) ergibt offen mit Abweichung 'kein Beleg zugeordnet'; falsche Sammelzuordnung {a,b} statt c ergibt offen statt falsch.
  Spec requirement: Zuordnen: Zahlungen mit bekannter Rechnung, Genauigkeit mindestens 98 %
  Remediation: menge und sammel_wahrheit in Zaehler und Abweichungen einbeziehen.

Finding:
  ID: F002
  Severity: MEDIUM
  Category: spec_violation
  Code reference: werkzeuge/gesamt_schritte.py:157
  Description: Jeder Fremdwaehrungsbeleg bekommt euro=None, auch mit Zahlung im Export. Versuch: Zuordnen richtig, Paket 'Fremdwährung ohne Euro-Betrag'.
  Spec requirement: Nur Fremdwaehrung OHNE Zahlung bleibt offen, wie im Betrieb
  Remediation: Euro-Betrag aus den zugeordneten Zahlungen uebergeben.

Finding:
  ID: F003
  Severity: MEDIUM
  Category: spec_violation
  Code reference: werkzeuge/gesamt_messen.py:101
  Description: resolve() entfernt den Namen daten, wenn daten ein Verweis ist. Versuch: daten als Verweis, --bericht daten/berichte: Ausgang 0, Bericht geschrieben.
  Spec requirement: AC-7
  Remediation: Zusaetzlich den unaufgeloesten Pfad und das aufgeloeste daten/ pruefen.

Finding:
  ID: F004
  Severity: MEDIUM
  Category: anti_pattern
  Code reference: werkzeuge/gesamt_daten.py:140
  Description: Schwellen und Belegfeld 1 sind nicht durch Tests belegt. Mutationen ueberleben: '<' zu '<=', Zuordnen 0,98 zu 0,80, Paket und Vorschlag 0,95 zu 0,81, Hinweis 0,95 zu 0,70, FELDER[:6] im Paketvergleich, ProcessPoolExecutor(8).
  Spec requirement: Ziele je Schritt; Vergleich samt Belegfeld 1; zwei Prozesse
  Remediation: Grenzfalltests (genau 95/98 %, knapp darunter) und ein Belegfeld-1-Fall.

Finding:
  ID: F005
  Severity: LOW
  Category: edge_case
  Code reference: werkzeuge/gesamt_schritte.py:38
  Description: Eine Angabe ohne jeden vergleichbaren Wert faellt aus mit_ziel; ebenso zaehlt ein unbekannter BU nicht in die Abdeckung. Versuch: alle Zeilen BU 8: Umsatzsteuer leer, Auslesen 'erreicht' 100 %.
  Spec requirement: Je Angabe mindestens 95 %; leere Grundmenge ist nicht belegbar
  Remediation: Leere Angabe fuehrt zu 'nicht belegbar'.

Finding:
  ID: F006
  Severity: LOW
  Category: edge_case
  Code reference: werkzeuge/gesamt_messen.py:122
  Description: Nur SIGTERM ist abgefangen. Versuch: SIGHUP waehrend gebuchte: Ordner gesamtpruefung-*/buchungen.sqlite bleibt liegen. SIGKILL des Elternprozesses laesst beide Leseprozesse haengen.
  Spec requirement: AC-9: auch nach Abbruch kein Wegwerfordner
  Remediation: SIGHUP wie SIGTERM behandeln.

Finding:
  ID: F007
  Severity: LOW
  Category: edge_case
  Code reference: werkzeuge/gesamt_daten.py:162
  Description: ZIP-Eintraege mit gleichem Namen ueberschreiben sich im Woerterbuch; ein Beleg faellt still weg (Codelesung, nicht ausgefuehrt).
  Spec requirement: AC-2: nur gleicher Inhalt zaehlt einmal
  Remediation: Nach Inhalt statt Name sammeln.

Finding:
  ID: F008
  Severity: LOW
  Category: spec_violation
  Code reference: werkzeuge/gesamt_schritte.py:104
  Description: Spec-Klarstellung noetig: Hinweistext laesst nur die eigene Zeile weg, Schwesterzeilen derselben Rechnung bleiben Lernstoff.
  Spec requirement: Ohne Selbsttreffer
  Remediation: In der Spec festlegen oder alle Zeilen der Rechnung auslassen.

Finding:
  ID: F009
  Severity: LOW
  Category: spec_violation
  Code reference: werkzeuge/gesamt_daten.py:106
  Description: Spec-Klarstellung noetig: vierter Gruppenwert 'ohne Abweichung (alle offen)', die Spec nennt drei.
  Spec requirement: Je Gruppe drei Urteile
  Remediation: Spec ergaenzen.

Finding:
  ID: F010
  Severity: LOW
  Category: edge_case
  Code reference: werkzeuge/gesamt_messen.py:84
  Description: Neue Zwischenordner bekommen nicht 700 (gemessen 770); Verweisschleife als Berichtsordner ergibt Traceback (nur Pfad).
  Spec requirement: Neu angelegter Ordner mit 700
  Remediation: Jeden neu angelegten Ordner mit 700; resolve im try.

Confirmation:
  AC: Input
  Code reference: werkzeuge/gesamt_daten.py:156
  Evidence: Ordner/ZIP, Kontoblatt, Finom, config: test_ac1_vorgaben_ohne_argumente, test_ac2_*; Randfall F007.
  Status: CONFIRMED

Confirmation:
  AC: Output
  Code reference: werkzeuge/gesamt_messen.py:91
  Evidence: Nur Urteile und Pfad: test_ac8_*; kaputte Einzelbelege brechen nicht ab (8 erfundene Faelle).
  Status: CONFIRMED

Confirmation:
  AC: Side effects
  Code reference: werkzeuge/gesamt_messen.py:86
  Evidence: test_ac9_eingaben_unveraendert_*; Ausnahme F003 (Schreiben nach daten/ ueber Verweis).
  Status: CONFIRMED

Confirmation:
  AC: AC-1
  Code reference: werkzeuge/gesamt_messen.py:55
  Evidence: test_ac1_* gruen; fuenf Schritte, Ausgang 0.
  Status: CONFIRMED

Confirmation:
  AC: AC-2
  Code reference: werkzeuge/gesamt_daten.py:166
  Evidence: test_ac2_ordner_und_zip_gleich_doppelte_datei_einmal.
  Status: CONFIRMED

Confirmation:
  AC: AC-3
  Code reference: werkzeuge/gesamt_schritte.py:76
  Evidence: test_ac3_*; Mutation 'Selbsttreffer' beim Hinweis erkannt.
  Status: CONFIRMED

Confirmation:
  AC: AC-4
  Code reference: werkzeuge/gesamt_schritte.py:136
  Evidence: test_ac4_*.
  Status: CONFIRMED

Confirmation:
  AC: AC-5
  Code reference: werkzeuge/gesamt_schritte.py:164
  Evidence: test_ac5_*.
  Status: CONFIRMED

Confirmation:
  AC: AC-6
  Code reference: werkzeuge/gesamt_schritte.py:65
  Evidence: test_ac6_* gruen; Bewertung der Zuordnung selbst siehe F001.
  Status: CONFIRMED

Confirmation:
  AC: AC-7
  Code reference: werkzeuge/gesamt_messen.py:100
  Evidence: test_ac7_* (repo, worktree, daten, verweis) gruen; Luecke F003.
  Status: BROKEN

Confirmation:
  AC: AC-8
  Code reference: werkzeuge/gesamt_messen.py:126
  Evidence: test_ac8_*; Fehlermeldung nennt nur Art und Funktion.
  Status: CONFIRMED

Confirmation:
  AC: AC-9
  Code reference: werkzeuge/gesamt_schritte.py:152
  Evidence: test_ac9_*; SIGTERM an Elternprozess und Gruppe bei 1500 Belegen: Ende in 0,2 s, nichts uebrig. Rest F006.
  Status: CONFIRMED

Confirmation:
  AC: AC-11
  Code reference: werkzeuge/gesamt_daten.py:82
  Evidence: test_ac11_*; Fremdwaehrung mit Zahlung siehe F002.
  Status: CONFIRMED

Confirmation:
  AC: AC-12
  Code reference: werkzeuge/gesamt_daten.py:133
  Evidence: test_ac12 (genau die Haelfte und darunter); genau 95 % rechnerisch geprueft (19/20 erreicht, 94/100 nicht), 49/50 Zuordnen erreicht.
  Status: CONFIRMED

Confirmation:
  AC: AC-10
  Code reference: werkzeuge/gesamt_messen.py:27
  Evidence: Nicht geprueft: echter Lauf durch den Auftraggeber.
  Status: NICHT GEPRUEFT

**Implementierer:**

### Runde 2
**Adversary:**
**Implementierer:**

## Herkunft der Vorbedingungen

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict

VERDICT: BROKEN (vorläufig, Runde 1). Tragend: F001; dazu F002, F003, F004.

## Geprüfte Dateien

- sha256:02b7098a7cf6dd7ce77bb8a0bc5cc356f399e08fc453390ae61e116528059046  werkzeuge/gesamt_daten.py
- sha256:37843dc9ccc1d2403af4e8a5263b9d259e020f378859980e27070ea6917d9d83  werkzeuge/gesamt_messen.py
- sha256:aa73b09d4ffc5ea1d2327002bf8147bafa205ec40f93bc3e8f65a09b32810fb9  werkzeuge/gesamt_schritte.py
- sha256:9e030109665815f168399885dac22825bca24fe78b05ac495118210a46be7b06  werkzeuge/zuordnung_messen.py

## Prüfbasis

- base: a6254f408e94cf4e9ebecc7056642a0749edb96d
- blob:b7234f7d5ce11e4db1962eaf8c164632bd291474  werkzeuge/gesamt_daten.py
- blob:3d95e5467a29adbc0c60219e9e9e581a2ff7741e  werkzeuge/gesamt_messen.py
- blob:fc9c966c2f0d5f06ce4116925f1540f42a9b1a86  werkzeuge/gesamt_schritte.py
- blob:9dba5b3c8889d0e36ec2362029a729361404a0d9  werkzeuge/zuordnung_messen.py
- fp:b84164ecf48cca90d763ac601145aedaa3483a5f838e8a3b6d087fe144f4bc78  werkzeuge/gesamt_daten.py
- fp:6cb104085da3db64ef6128491b7964ac6e744a94bd044fc10161309f62a2faec  werkzeuge/gesamt_messen.py
- fp:559bfe3511bf44561a443e021af83e8eff7e00279003e8e7400361e0b46528f7  werkzeuge/gesamt_schritte.py
- fp:c114e922447bf726b9a226e74636f5c8bce9a5f7ec383c23167a014ee9a8c134  werkzeuge/zuordnung_messen.py
