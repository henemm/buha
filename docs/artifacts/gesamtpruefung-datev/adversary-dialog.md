# Adversary Dialog — gesamtpruefung-datev
Spec: docs/specs/datev/gesamtpruefung.md
Datum: 2026-12-25 08:20

## Checkliste
- [x] **Input:** Belegordner oder ZIP, Kontoblatt, wahlweise Finom-CSV, `config.toml`
- [x] **Output:** Bericht außerhalb des Repos, Urteile je Schritt auf dem Bildschirm
- [x] **Side effects:** genau eine neue Berichtsdatei; nichts in `daten/`, im Archiv oder im Repo
- [x] **AC-1:** Given ein erfundener Belegordner und ein erfundenes Kontoblatt / When `gesamt_messen.py` einmal läuft / Then enthält der Bericht alle fünf Schritte mit Ziel, Quote, Abdeckung und Urteil, und der Ausgang ist 0, auch wenn ein Ziel verfehlt ist.
- [x] **AC-2:** Given derselbe Bestand als Ordner und als ZIP, darin eine Datei doppelt / When beide gemessen werden / Then sind die Ergebnisse gleich, und die doppelte Datei zählt einmal.
- [x] **AC-3:** Given ein Lieferant, dessen einzige Rechnung im Kontoblatt auf zwei Zeilen aufgeteilt ist / When der Buchungsvorschlag gemessen wird / Then ist der Lieferant für diesen Beleg unbekannt, weil keine der beiden eigenen Zeilen mitgelernt wird.
- [x] **AC-4:** Given eine Rechnung, die genau wie vom Steuerbüro vorgeschlagen wird, und eine mit anderem Gegenkonto / When der Paketvergleich läuft / Then zählt die erste als richtig und die zweite als falsch mit der Ursache „Gegenkonto“, und eine unsichere Rechnung zählt als offen statt als falsch.
- [x] **AC-5:** Given eine Lieferanten-Gutschrift und eine Rechnung mit zwei Steuersätzen, beide wie vom Steuerbüro gebucht / When der Paketvergleich läuft / Then stimmen Soll/Haben-Richtung und alle Teilzeilen überein, und beide stehen in ihrer Sonderfall-Gruppe.
- [x] **AC-6:** Given keine Finom-CSV / When die Zuordnung gemessen wird / Then werden die Bankzeilen des Kontoblatts ohne Belegfeld 1 als Zahlungen verwendet, und das Urteil lautet „nicht belegbar“ mit dem Zusatz der Näherung; mit Finom-CSV lautet es „erreicht“ oder „nicht erreicht“, und Bankzeilen ohne passende Zeile im Export stehen als Lücke im Bericht.
- [x] **AC-7:** Given ein Berichtsordner in einem Git-Repo oder unter `daten/` / When der Aufruf startet / Then endet er mit Ausgang 1 und einer Meldung, ohne zu messen und ohne eine Datei anzulegen.
- [x] **AC-8:** Given ein erfolgreicher Lauf / When Bildschirmausgabe und Berichtsdatei geprüft werden / Then enthält der Bildschirm keine Quoten, Dateinamen, Namen oder Beträge, und die Berichtsdatei hat die Rechte 600.
- [x] **AC-9:** Given ein Lauf mit erfundenem Bestand / When Eingabeordner und Kontoblatt vorher und nachher verglichen werden / Then sind sie unverändert, und kein Wegwerfordner bleibt übrig, auch nicht nach einem Abbruch.
- [x] **AC-11:** Given ein Barbeleg, ein Beleg mit privater Karte, eine Rechnung in Fremdwährung ohne Zahlung und eine § 13b-Rechnung, alle beim Lieferanten gebucht / When der Paketvergleich läuft / Then bucht der Barbeleg gegen das Verrechnungskonto und zählt als Abweichung „privat bezahlt“, der Beleg mit privater Karte und die Fremdwährung zählen als offen mit ihrem Grund, die § 13b-Rechnung zählt als richtig, und jeder steht in seiner Gruppe mit deren Urteil.
- [x] **AC-12:** Given ein Bestand, in dem weniger als die Hälfte der Belege einen Vorschlag der Stufen „sicher“ oder „wahrscheinlich“ hat und diese alle stimmen / When der Lauf endet / Then lautet das Urteil „erreicht, aber nur für einen kleinen Teil der Belege“.
- [x] **AC-10:** Given der echte Bestand auf dem Server / When der Gesamtdurchlauf läuft / Then endet er in höchstens zwei Minuten, das Ticket #51 nennt je Schritt das Urteil ohne Zahlen, und jede Abweichungsursache hat ein eigenes Folge-Issue mit erfundenem Beispiel unter #14.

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
**Adversary:** Stand 688f9ea. F001, F002, F003, F006 (SIGHUP), F007 behoben und nachgeprüft; F004 weitgehend (Schwellen und Belegfeld 1 jetzt durch Tests belegt); F005 behoben für den Fall ganz ohne vergleichbaren Wert; F008, F009 in der Spec geklärt; F010 bewusst belassen. Drei neue Befunde LOW.

Finding:
  ID: F011
  Severity: LOW
  Category: edge_case
  Code reference: werkzeuge/gesamt_schritte.py:55
  Description: Zahlungen höher als die genannte Rechnung ohne eindeutige Sammelzahlung fallen ganz weg: nicht gezählt, nicht im Bericht, auch keine Anzahl. Versuch: BuHa ordnet einen fremden Beleg zu (Teilbetrag einer unbekannten Sammlung bzw. Mahngebühr), Zähler und Abweichungen bleiben leer.
  Spec requirement: Klarstellungen/Zuordnen: zählt nicht mit (spec-konform), Sichtbarkeit nicht geregelt
  Remediation: Anzahl und Liste im Bericht; ist ohne die genannte Rechnung als falsch erwägen.

Finding:
  ID: F012
  Severity: LOW
  Category: edge_case
  Code reference: werkzeuge/gesamt_schritte.py:57
  Description: Sammelwahrheit überschreibt die Kontoblatt-Zeile, auch wenn die Kombination die genannte Rechnung nicht enthält. Versuch: Rate 50 zu Rechnung A (100), zufällig Summe B+C: BuHa nimmt B+C, zählt richtig. Zudem kein Test für Vorrang und für teilweise richtige Mengen (Mutationen überleben: Reihenfolge der Vereinigung, 'ist & soll').
  Spec requirement: Zuordnen: Genauigkeit gegen bekannte Wahrheit
  Remediation: Sammelwahrheit nur, wenn sie die genannte Rechnung enthält oder die Zahlung höher ist; zwei Testfälle.

Finding:
  ID: F013
  Severity: LOW
  Category: edge_case
  Code reference: werkzeuge/zuordnung_messen.py:73
  Description: Überlappende Finom-CSV (Vorgabe nimmt alle in ~/messungen/finom) machen Zahlungen doppelt; die Wahrheit entfällt still. Versuch: dieselbe Datei zweimal ergibt Zuordnen 'nicht belegbar' ohne Zähler. Die Regel stammt aus dem vorhandenen Messwerkzeug.
  Spec requirement: Zuordnen: Zahlungen mit bekannter Rechnung
  Remediation: Gleiche Zeilen aus verschiedenen Dateien nur einmal lesen oder melden.

Confirmation:
  AC: Input
  Code reference: werkzeuge/gesamt_daten.py:158
  Evidence: Gleichnamige ZIP-Einträge zählen einzeln (test_ac2_zip_mit_gleichem_namen_*).
  Status: CONFIRMED

Confirmation:
  AC: Output
  Code reference: werkzeuge/gesamt_messen.py:55
  Evidence: Bericht nennt nicht vergleichbare Angaben; Bildschirm unverändert (test_ac8_*).
  Status: CONFIRMED

Confirmation:
  AC: Side effects
  Code reference: werkzeuge/gesamt_messen.py:102
  Evidence: daten als Verweis: Ausgang 1, nichts geschrieben (eigener Versuch).
  Status: CONFIRMED

Confirmation:
  AC: AC-1
  Code reference: werkzeuge/gesamt_schritte.py:41
  Evidence: Alle BU unbekannt: Auslesen 'nicht belegbar' (eigener Versuch).
  Status: CONFIRMED

Confirmation:
  AC: AC-2
  Code reference: werkzeuge/gesamt_daten.py:173
  Evidence: Neu vergebene Namen überschreiben keinen echten Eintrag; Ordner und ZIP gleich.
  Status: CONFIRMED

Confirmation:
  AC: AC-3
  Code reference: werkzeuge/gesamt_schritte.py:99
  Evidence: test_ac3_* grün; Vorschlag unverändert seit Runde 1.
  Status: CONFIRMED

Confirmation:
  AC: AC-4
  Code reference: werkzeuge/gesamt_schritte.py:199
  Evidence: Belegfeld-1-Fall belegt; Mutation erkannt.
  Status: CONFIRMED

Confirmation:
  AC: AC-5
  Code reference: werkzeuge/gesamt_schritte.py:182
  Evidence: test_ac5_* grün.
  Status: CONFIRMED

Confirmation:
  AC: AC-6
  Code reference: werkzeuge/gesamt_schritte.py:60
  Evidence: Jede Zahlung mit Wahrheit genau ein Urteil (Schleife je finom_id); Sammel- und Teilzahlungen zählen; F011 bis F013 offen.
  Status: CONFIRMED

Confirmation:
  AC: AC-7
  Code reference: werkzeuge/gesamt_messen.py:102
  Evidence: test_ac7_* einschließlich daten-ist-verweis grün.
  Status: CONFIRMED

Confirmation:
  AC: AC-8
  Code reference: werkzeuge/gesamt_messen.py:133
  Evidence: Nur Art und Funktion auf stderr.
  Status: CONFIRMED

Confirmation:
  AC: AC-9
  Code reference: werkzeuge/gesamt_messen.py:124
  Evidence: SIGHUP während gebuchte: kein Rest; SIGHUP/SIGTERM an Elternprozess und Gruppe beim Lesen (1500 Belege): Ende unter 1 s, keine Prozesse, kein Ordner.
  Status: CONFIRMED

Confirmation:
  AC: AC-11
  Code reference: werkzeuge/gesamt_schritte.py:180
  Evidence: Fremdwährung mit Zahlung bekommt den Eurobetrag (test_ac11_fremdwaehrung_*); Mutation erkannt.
  Status: CONFIRMED

Confirmation:
  AC: AC-12
  Code reference: werkzeuge/gesamt_daten.py:135
  Evidence: test_ac12_* und test_ziel_gilt_genau_ab_seiner_grenze.
  Status: CONFIRMED

AC-10: Lauf belegt (Angabe des Auftraggebers: 27 s, Ausgang 0, Prüfsummen gleich, Bericht 600, kein Wegwerfordner), Ticketteil offen; Prüfung in der Validierung. Vom Prüfer nicht selbst ausgeführt.

Regression: `werkzeuge/zuordnung_messen.py:133` ist gegenüber a6254f4 die einzige Änderung am alten Messwerkzeug (gebuchter_zeitraum ausgelagert).

Tests: Messwerkzeuge auf 688f9ea 89 passed. Die 37 Fehler aus Runde 1 auf 688f9ea erneut: 37 passed. Volllauf und qa_gate auf 688f9ea führt der Auftraggeber aus.

**Implementierer:** Behebungen wie oben; Prozesszahl wird bewusst nicht getestet; die 37 Fehler kamen von der fehlenden Gruppe google in der Testumgebung.

## Herkunft der Vorbedingungen

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict

VERDICT: VERIFIED

Kein HIGH oder MEDIUM offen. Offen: F011, F012, F013 (LOW). AC-10 Ticketteil offen. Voraussetzung: der Volllauf des Auftraggebers ist grün.

### Nachtrag AC-10 (Orchestrator, nach Runde 2)

Evidence: Echter Lauf auf 688f9ea in unter zwei Minuten, Ausgang 0; Urteile je Schritt ohne Zahlen als Kommentar an #51; Ursachen als #52 bis #88 unter #14, je mit erfundenem Beispiel. F011 bis F013 sind #88.

## Geprüfte Dateien

- sha256:571303ecb3d135009c94795788da5edf3e4233d6d8cfaa94e57ae8d248a7523a  werkzeuge/gesamt_daten.py
- sha256:3ef4eb90d20021b85dfd77dc485fe4a49cbecf0e57166b4cd61756b2b511f223  werkzeuge/gesamt_messen.py
- sha256:e8ebf7e391999677621cd2048feb0a45032a1b9305df517f532f8508ca8b8877  werkzeuge/gesamt_schritte.py
- sha256:874832e84e3c0deb8f9e03254847b0d41ec224dcace6da02d70b62c1debd666f  werkzeuge/zuordnung_messen.py

## Prüfbasis

- base: a6254f408e94cf4e9ebecc7056642a0749edb96d
- blob:be69ece6fda06cecb0559adf2bc09957a6f68152  werkzeuge/gesamt_daten.py
- blob:2d4571738fc78d3e84eb167ddd61ea5281f52bf4  werkzeuge/gesamt_messen.py
- blob:83f6478e3c5ab4573c3b7e36712c64622eaa32e2  werkzeuge/gesamt_schritte.py
- blob:f6a03c0824b8509f0318e5ff1112886f816472ce  werkzeuge/zuordnung_messen.py
- fp:bc9f015374b72170fe3b13573c072095032d5b17ae40392639f5d4d9703d1e4b  werkzeuge/gesamt_daten.py
- fp:05ce6248210c2333334568d2e18bb5d0a98d6e301b770ecceddb8e1c136f6280  werkzeuge/gesamt_messen.py
- fp:9f240d17db3dfd1f47d8ce62977eb0c963fb71b3636e945752c07f2e087e49db  werkzeuge/gesamt_schritte.py
- fp:21ed6ec9cf75936c76479d28f31dff93effe1f7e3b10ff310d11588c03d50379  werkzeuge/zuordnung_messen.py

## Geprüfte Dateien

- sha256:571303ecb3d135009c94795788da5edf3e4233d6d8cfaa94e57ae8d248a7523a  werkzeuge/gesamt_daten.py
- sha256:3ef4eb90d20021b85dfd77dc485fe4a49cbecf0e57166b4cd61756b2b511f223  werkzeuge/gesamt_messen.py
- sha256:e8ebf7e391999677621cd2048feb0a45032a1b9305df517f532f8508ca8b8877  werkzeuge/gesamt_schritte.py
- sha256:874832e84e3c0deb8f9e03254847b0d41ec224dcace6da02d70b62c1debd666f  werkzeuge/zuordnung_messen.py

## Prüfbasis

- base: a6254f408e94cf4e9ebecc7056642a0749edb96d
- blob:be69ece6fda06cecb0559adf2bc09957a6f68152  werkzeuge/gesamt_daten.py
- blob:2d4571738fc78d3e84eb167ddd61ea5281f52bf4  werkzeuge/gesamt_messen.py
- blob:83f6478e3c5ab4573c3b7e36712c64622eaa32e2  werkzeuge/gesamt_schritte.py
- blob:f6a03c0824b8509f0318e5ff1112886f816472ce  werkzeuge/zuordnung_messen.py
- fp:bc9f015374b72170fe3b13573c072095032d5b17ae40392639f5d4d9703d1e4b  werkzeuge/gesamt_daten.py
- fp:05ce6248210c2333334568d2e18bb5d0a98d6e301b770ecceddb8e1c136f6280  werkzeuge/gesamt_messen.py
- fp:9f240d17db3dfd1f47d8ce62977eb0c963fb71b3636e945752c07f2e087e49db  werkzeuge/gesamt_schritte.py
- fp:21ed6ec9cf75936c76479d28f31dff93effe1f7e3b10ff310d11588c03d50379  werkzeuge/zuordnung_messen.py
