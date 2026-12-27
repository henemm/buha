# Adversary Dialog — finanzamt-regel
Spec: docs/specs/fast/finanzamt-regel.md
Datum: 2026-12-27 07:40

## Checkliste
- [x] **AC-1:** Given erfundene Empfänger „Finanzamt Musterstadt“, „Finanzkasse Beispielburg“, „Bundeszentralamt für Steuern“, „Steuerkasse Muster“ und „Steuerverwaltung Beispiel“ / When `erkennung.finanzbehoerde` gefragt wird / Then ist jede eine Finanzbehörde. — Beleg: Tests test_203_ac
- [x] **AC-2:** Given der Empfänger „Muster Landeskasse“ mit Zweck „Steuernummer 12/345/67890 Umsatzsteuer 3. Quartal“ und derselbe Zweck mit „Lohnsteuer“ statt „Umsatzsteuer“ / When gefragt wird / Then sind beide Finanzbehörden; der Zweck nur mit Steuernummer oder nur mit Steuerart ist es nicht. — Beleg: Tests test_203_ac
- [x] **AC-3:** Given Gegenbeispiele „Muster Steuerberatung GmbH“ (auch mit Zweck „Steuernummer 12/345/67890 Umsatzsteuer“), „Steuer-Soft GmbH“, „Finanzierung Beispiel AG“ und „Beispiel Lohnsteuerhilfeverein“ / When gefragt wird / Then ist keine eine Finanzbehörde. — Beleg: Tests test_203_ac
- [x] **AC-4:** Given erfundene Zahlungen an „Finanzamt Musterstadt“ (Ausgang und Eingang), an eine Steuerberatung und an einen Lieferanten, alle ohne Beleg / When `lies_offene_zahlungen` liest / Then fehlen die beiden Finanzamt-Zahlungen, die anderen stehen darin. — Beleg: Tests test_203_ac
- [x] **AC-5:** Given dieselben Zahlungen / When `lies_ohne_beleg` den Zeitraum liest / Then führt es die Finanzamt-Zahlungen mit Grund „Zahlung ans Finanzamt“ (Ausgang) bzw. „Erstattung vom Finanzamt“ (Eingang) und `regel: "automatisch"`, die anderen nicht. — Beleg: Tests test_203_ac
- [x] **AC-6:** Given eine Finanzamt-Zahlung mit zugeordnetem Beleg, eine mit Einzeleintrag „Bankgebühr“ und eine durch DATEV gedeckte / When gelesen wird / Then erscheint keine als automatisch; die mit Einzeleintrag behält ihren Grund „Bankgebühr“. — Beleg: Tests test_203_ac
- [x] **AC-7:** Given der Schalter ist ausgeschaltet / When `lies_offene_zahlungen` und `lies_ohne_beleg` lesen / Then stehen die Finanzamt-Zahlungen wieder offen und fehlen in der Übergabeliste; nach dem Einschalten ist es wie in AC-4 und AC-5. — Beleg: Tests test_203_ac
- [x] **AC-8:** Given erfundene Zahlungen / When `GET /api/aufgaben` abgerufen wird / Then enthält `automatik` den Eintrag mit `an` und `anzahl` der erkannten Zahlungen (auch bei ausgeschalteter Regel), und fehlt, wenn es keine solche Zahl gibt und die Regel an ist. — Beleg: Tests test_203_ac
- [x] **AC-9:** Given der Dienst / When `POST /api/automatik/finanzamt/aus` und `…/an` gesendet werden / Then antwortet er 200 und der Stand in `GET /api/aufgaben` ändert sich entsprechend; wiederholt bleibt es 200. — Beleg: Tests test_203_ac
- [x] **AC-10:** Given eine unbekannte Art, die Abnahme-Instanz oder eine vom Lauf gesperrte Datenbank / When der Schalter gesendet wird / Then antwortet der Dienst 404, 403 `nur-lesen` beziehungsweise 409 `lauf` und speichert nichts. — Beleg: Tests test_203_ac
- [x] **AC-11:** Given die lokal gestartete Web-App mit erfundenen Zahlungen (eine ans Finanzamt, eine an einen Lieferanten) / When der Betreiber „Aufgaben“ öffnet / Then steht nur die Lieferantenzahlung unter „Zahlungen ohne Beleg“, und die Regelgruppe zeigt „Zahlungen an Finanzbehörden“ mit „Automatisch erkannt · 1 Zahlung“. — Beleg: Tests test_203_ac
- [x] **AC-12:** Given dieselbe Web-App / When der Betreiber „Ausschalten“ drückt, dann „Einschalten“ / Then erscheint die Finanzamt-Zahlung unter „Zahlungen ohne Beleg“ und verschwindet wieder, die Zeile zeigt jeweils den Wortlaut der Spec, und nach Neuladen ist der Stand derselbe. — Beleg: Tests test_203_ac
- [ ] **AC-13 (nachgelagert):** Given der ausgelieferte Stand auf dem Server / When die Web-App geöffnet wird / Then sind vorhandene offene Steuerzahlungen aus den Aufgaben verschwunden, die Regelzeile ist sichtbar, und die Erkennung trifft im echten Bestand keine Zahlung, die keine Steuerzahlung ist (Fehlgriffe geprüft); das Ergebnis steht ohne Namen, Beträge und Zahlen als Bewertung im Kommentar an #203. — NACHGELAGERT

## Dialog

### Runde 1
**Adversary:** AC-1..3 Beweis: Erkennung gezielt angreifen (Umlaute, Grossschreibung, Steuerberater-Ausnahme, Steuernummer zu kurz, nur Nummer/nur Steuerart, None).
**Implementierer:** Direkte Aufrufe: alle 5 Behoerden-Namen True (auch BUNDESZENTRALAMT FÜR STEUERN); Landeskasse mit Steuernummer+Umsatzsteuer/Lohnsteuer/USt/Körperschaftsteuer/Solidaritätszuschlag True; nur Nummer, nur Art, Nummer 12/3 False; Steuerberatung (auch mit Zweck), Steuer-Soft, Finanzierung, Lohnsteuerhilfeverein, Steuerbüro, "Finanzamt Steuerbüro" False; None/None False. Tests test_203_ac1/ac3 grün.
Code reference: src/belege/erkennung.py:99

### Runde 2
**Adversary:** AC-4..7 und AC-8..10: Vorrang Beleg/DATEV/Einzeleintrag, Schalter, Startdatum, 403/404/409, kein Speichern im Fehlerfall.
**Implementierer:** lies_offene_zahlungen/lies_ohne_beleg filtern per NOT EXISTS auf zuordnung/ohne_beleg/datev_deckung vor der Erkennung; Einzeleintrag behält Grund (JOIN ohne_beleg). Schalter über automatik_aus, ohne Tabelle = an; automatik() legt Tabelle erst beim Ausschalten an, idempotent. dienst: 404 vor 403 (unbekannte Art), nur_lesen 403, _zahlung_schreiben 409/503. _automatik zählt mit regeln=False ab zuordnung_ab, Feld fehlt bei 0 und an. Tests test_203_ac4..ac10 grün. Gesamtlauf der betroffenen Dateien (erkennung, zuordnung, dienst, uebergaben, datev, oberflaeche): 1417 passed, 1 skipped (Skip bestand schon vorher, nicht #203).
Code reference: src/belege/zuordnung.py:77
Code reference: src/belege/dienst.py:996

### Runde 3
**Adversary:** AC-11/12 Oberfläche und Wortlaut; Entwickler-Hinweise (7 geänderte #155-Tests, anzahl ohne 7-Tage-Frist, zeitpunkt = Zahltag).
**Implementierer:** app.js: automatikZeile baut Untertitel an/aus mit .keine/.eins/.viele exakt nach Spec, Knopf Ausschalten/Einschalten, regelSenden lädt Liste neu; Gruppenzahl zählt Zeile mit. texte_de enthält alle Wortlaute. Playwright-Tests ac11/ac12 grün. Bewertung der Hinweise: Testdaten-Änderung Finanzamt->Stadtkasse ist nötig und unschädlich (sonst träfe die neue Regel absichtlich); 7-Tage-Frist: Spec sagt nur offene Liste; Zeitpunkt = Zahltag ist im Docstring dokumentiert, Spec nennt keinen Wert. Hinweise LOW, keine Verletzung. Beobachtungen LOW: "Mein Finanzamtservice" gilt als Treffer (Wortanfang laut Spec ok); POST …/aus ohne Datenbankdatei liefert 404 (nichts gespeichert), Spec schweigt.
Code reference: src/belege/web/app.js:331
Code reference: src/belege/texte_de.py:170

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**VERIFIED**

AC-1..12 belegt durch Direktaufrufe und grüne Tests (1417 passed, 1 skipped); nur LOW-Hinweise.

## Geprüfte Dateien

- sha256:4e616d8b4a16a3bd1b96667a6f80a0d6cfd32174e0b3bb8f7d41e5f22de94075  src/belege/dienst.py
- sha256:eca2fbf3fef13bc876b14204e62c99f82b068cc7bda4b46bb680d375642106b3  src/belege/erkennung.py
- sha256:b9447387e004a6581230a7bca698421d03fc8f773397e70353cd113aab951e67  src/belege/texte_de.py
- sha256:f027469e26ecd14e55b9770914786996d35ac91a17b0e7604c1fc657206e6b6b  src/belege/web/app.js
- sha256:b9d43923e443c05315c9a91054943a92b515882cf2436d5376c7922d257dfcc3  src/belege/zuordnung.py

## Prüfbasis

- base: 7d431de37dfa3261c8ffac6587223e834e7f215c
- blob:b8a8fb46bc1a99b4d1471bfb987826d9f3ee351a  src/belege/dienst.py
- blob:67e24522fd455ffa3e4bb4d299199e49a536075f  src/belege/erkennung.py
- blob:ca22fbcd5aa664ab245984bcaed452a052877a08  src/belege/texte_de.py
- blob:6adad5acff2f1da04b73c5e4337c8d18fdd6d7f2  src/belege/web/app.js
- blob:71c42c167c04165d9d8d69e21860a57d07201b8c  src/belege/zuordnung.py
- fp:ba1cca90e4898ec1f1b3a78032e241803c2181a5b26902517354b88214ce632a  src/belege/dienst.py
- fp:e4319d5db5d436ed9316e7b4fa0e7e517463183634a3e57ae0d692685ed6e950  src/belege/erkennung.py
- fp:14419237e1a2fb3816a47ae495616febe95e8b95c7975aa8ec4af9d05d805669  src/belege/texte_de.py
- fp:a69e0808d569687ebc2e3a9db7e38c80a774070774f9e95ad856f56ac5268ccf  src/belege/web/app.js
- fp:1ceb11a6de0dd62f28678670ffacc93a51f9c3547d87af723712c8d372c55350  src/belege/zuordnung.py
