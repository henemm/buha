# Adversary Dialog — link-nachladen
Spec: docs/specs/fast/link-nachladen.md
Datum: 2026-12-27 23:51

## Checkliste
- [x] **AC-1:** Given eine erfundene archivierte Mail „Ihre Quittung“ mit Link `https://shop.example/receipts/abc/download`, einer Zahlung zugeordnet (Regel `eindeutig`), und ein Abruf, der ein erkennbares Rechnungs-PDF liefert / When `belege link-nachladen` läuft / Then liegt das PDF mit `quell_id <mail_id>/link` im Archiv, die Zahlung hat zusätzlich eine Zeile mit der Prüfsumme des PDFs (gleiche Regel und gleicher Betrag), und die Zeile der Mail ist unverändert. — Beleg: Index `m1/link` einmal, 2 Zuordnungszeilen
- [x] **AC-2:** Given dieselbe Mail und derselbe Abruf / When `belege link-nachladen --trocken` läuft / Then zeigt die Ausgabe „nachgeladen, an 1 Zahlung(en)“ als vorgesehen, und Archiv, Index und Datenbank sind byte-gleich wie vorher. — Beleg: Vergleich Archivstand, Index-Bytes und Zuordnungszeilen vor/nach dem Trockenlauf: True (nichts geschrieben)
- [x] **AC-3:** Given eine archivierte Mail mit Rechnungslink, deren Link nur eine Anmeldeseite liefert (oder ein PDF, das kein Beleg ist) / When der Befehl läuft / Then wird nichts archiviert und nichts zugeordnet, und die Ausgabe nennt „nicht ladbar:“ mit dem Grund aus #235. — Beleg: Kandidat nur bei
- [x] **AC-4:** Given eine Mail, deren `<mail_id>/link` schon im Archiv liegt, deren Datei aber noch nicht an der Zahlung der Mail hängt / When der Befehl läuft / Then wird kein Link abgerufen, und die Zahlung bekommt die fehlende Zeile („nur Zuordnung ergänzt“). — Beleg: Datei an Z1 -> „nur Zuordnung ergänzt“
- [x] **AC-5:** Given der Befehl ist einmal vollständig gelaufen / When er ein zweites Mal läuft / Then wird kein Link abgerufen, nichts geschrieben, und jede Mail steht als „schon vollständig“. — Beleg: dritter Lauf beide „schon vollständig“, nichts neu
- [x] **AC-6:** Given eine Mail, deren nachgeladene Datei schon einer anderen Zahlung zugeordnet ist / When der Befehl läuft / Then wird keine Zeile eingefügt, und die Ausgabe nennt „Datei gehört schon zu einer anderen Zahlung“. — Beleg: ergaenze_wie` prüft nochmals in BEGIN IMMEDIATE
- [x] **AC-7:** Given eine archivierte Mail mit Rechnungslink ohne Zuordnung / When der Befehl läuft / Then wird das PDF archiviert, keine Zuordnung angelegt („nachgeladen, ohne Zahlung“). — Beleg: ohne Zuordnung „nachgeladen, ohne Zahlung“, keine Zeile
- [x] **AC-8:** Given eine Mail, die zwei Zahlungen mit Regel `teil` zugeordnet ist / When der Befehl läuft / Then bekommt jede der beiden Zahlungen eine Zeile mit der Prüfsumme des PDFs, ihrem Teilbetrag und Regel `teil`. — Beleg: Z2 bekommt 6900/teil, Wiederholung „schon vollständig“
- [x] **AC-9:** Given ein archivierter PDF-Anhang und eine archivierte Mail ohne Rechnungslink / When der Befehl läuft / Then wird kein Link abgerufen, und beide bleiben ohne Zusatz. — Beleg: Kandidat nur bei
- [x] **AC-10:** Given die Sperre des Laufs ist belegt / When der Befehl startet / Then endet er mit Meldung und Exit-Code ≠ 0, ohne Archiv oder Datenbank anzufassen. — Beleg: in cli.py:725, Test test_cli AC-10

## Dialog

### Runde 1
**Adversary:** Nachprüfung F001/F002 mit probe.py (Scratchpad). Fall „gleiche Bytes als `m1/anhang` archiviert“: Lauf 1 meldet jetzt „nur Zuordnung ergänzt“, Lauf 2 „schon vollständig“, Index unverändert (`['m1/mail','m1/anhang']`), kein `m1/link` angelegt. Fall „doppelte Index-Zeile der Mail“: Ausgabe „nachgeladen, an 1 Zahlung(en)“ und danach „schon vollständig“, ein Abruf (AC-5-Sonderfall laut neuer Spec-Klarstellung: Abruf je Lauf erneut, nichts geschrieben).
**Implementierer:** Code `_eine`: `datei_sha not in shas` entscheidet, ob abgelegt wird; `links[schluessel]` und `shas` werden fortgeschrieben. Tests test_278_link_datei_schon_als_anhang_im_archiv_nur_zuordnung_dann_vollstaendig und test_278_doppelte_indexzeile_derselben_mail_nur_ein_abruf.
Code reference: src/belege/linkreparatur.py:57
Code reference: src/belege/zuordnung.py:899
Code reference: src/belege/cli.py:73

### Runde 2
**Adversary:** Trockenlauf mit doppelter Index-Zeile (probe2.py): Ausgabe „nachgeladen, an 1 Zahlung(en) (vorgesehen)“ und „schon vollständig“; Vergleich Archivstand, Index-Bytes und Zuordnungszeilen vor/nach dem Trockenlauf: True (nichts geschrieben). In-Memory-Fortschreibung von `paare`, `links`, `shas` im Trockenlauf wirkt nur auf die Anzeige, `nimm_fund` und `ergaenze_wie` werden mit `trocken` nicht gerufen (linkreparatur.py:37 und :57). Danach echter Lauf: „nachgeladen, an 1 Zahlung(en)“ + „schon vollständig“, Index `m1/link` einmal, 2 Zuordnungszeilen; dritter Lauf beide „schon vollständig“, nichts neu. AC-8: Z1/Z2 `teil`, Datei an Z1 -> „nur Zuordnung ergänzt“, Z2 bekommt 6900/teil, Wiederholung „schon vollständig“. AC-7: ohne Zuordnung „nachgeladen, ohne Zahlung“, keine Zeile. Abruf-Ausnahme bricht den Lauf (Exit 1), real fängt `linkabruf.lade` ab. Gezielt 307 Tests grün; Gesamtlauf läuft über qa_gate.
**Implementierer:** AC-6: `_zuordnen` gibt bei `datei - eigene` None zurück (linkreparatur.py:30), `ergaenze_wie` prüft nochmals in BEGIN IMMEDIATE. AC-10: `schreibend=True` in cli.py:725, Test test_cli AC-10. AC-9: Kandidat nur bei `rechnungslinks(text)`.
Code reference: src/belege/linkreparatur.py:37
Code reference: src/belege/linkreparatur.py:30

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`). Eigenprüfung: einzige neue Schreibstelle in `zuordnung` ist `Speicher.ergaenze_wie` (src/belege/zuordnung.py:899); Bedingung davor: Zeile der Mail vorhanden und Datei an keiner fremden Zahlung (im selben BEGIN IMMEDIATE); Test für diesen Weg: tests/test_zuordnung.py (ergaenze_wie) und tests/test_linkreparatur.py AC-1, AC-6, AC-8.

## Verdict
**VERIFIED**

F001 und F002 behoben und nachgeprüft; Gesamtlauf 3686 passed, 1 skipped (vorbestehend). Keine neuen Befunde. Restbeobachtung (LOW, bewusst laut Spec-Klarstellung): im Sonderfall F001 wird der Link je Lauf erneut nur lesend abgerufen.

## Geprüfte Dateien

- sha256:66f21524671ae8d53603a03572561090963591a280e2b1880688ab0ba86b3f8e  src/belege/cli.py
- sha256:d9ce524d87d4e7fb142a17b74161f4e33270dbadf195499cec9a8800639a94e2  src/belege/linkreparatur.py
- sha256:e0fbf69af3b51d3bdc226655d4b8e214a41e9466d365f146916878bdd2f856f4  src/belege/zuordnung.py

## Prüfbasis

- base: c10619c214fd9935c8e0fc556935d61253caa189
- blob:6d9280725ccea8090f7737c90c1af7c9dd06e7d9  src/belege/cli.py
- blob:008948acac02b699079be68df6a921b23c114b2d  src/belege/linkreparatur.py
- blob:959e7e0b684016cf9fc919a557b9f036d585fef7  src/belege/zuordnung.py
- fp:b911dc29e9ad40b8e627062f36d6261ca8566c522985ff9626288954ede4dd63  src/belege/cli.py
- fp:2e7e17b7d022d8e0af58f513e799919b2454f7226fa30101d11a61922d07afdb  src/belege/linkreparatur.py
- fp:6c18f708c09c8a56ef61128e8a6798d19024d165504c9c1a2a1cab1aac61c96a  src/belege/zuordnung.py

## Geprüfte Dateien

- sha256:66f21524671ae8d53603a03572561090963591a280e2b1880688ab0ba86b3f8e  src/belege/cli.py
- sha256:d9ce524d87d4e7fb142a17b74161f4e33270dbadf195499cec9a8800639a94e2  src/belege/linkreparatur.py
- sha256:e0fbf69af3b51d3bdc226655d4b8e214a41e9466d365f146916878bdd2f856f4  src/belege/zuordnung.py

## Prüfbasis

- base: c10619c214fd9935c8e0fc556935d61253caa189
- blob:6d9280725ccea8090f7737c90c1af7c9dd06e7d9  src/belege/cli.py
- blob:008948acac02b699079be68df6a921b23c114b2d  src/belege/linkreparatur.py
- blob:959e7e0b684016cf9fc919a557b9f036d585fef7  src/belege/zuordnung.py
- fp:b911dc29e9ad40b8e627062f36d6261ca8566c522985ff9626288954ede4dd63  src/belege/cli.py
- fp:2e7e17b7d022d8e0af58f513e799919b2454f7226fa30101d11a61922d07afdb  src/belege/linkreparatur.py
- fp:6c18f708c09c8a56ef61128e8a6798d19024d165504c9c1a2a1cab1aac61c96a  src/belege/zuordnung.py
