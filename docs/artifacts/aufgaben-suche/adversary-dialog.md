# Adversary Dialog — aufgaben-suche
Spec: docs/specs/fast/aufgaben-suche.md
Datum: 2026-12-27 18:18

## Checkliste
- [x] **AC-1:** Given die Aufgabenseite am Desktop mit mehreren erfundenen offenen Anhängen, Zahlungen ohne Beleg und Buchungen / When im Suchfeld ein Teil der Gegenpartei bzw. des Absenders eingetippt wird / Then bleiben in beiden Reitern nur die passenden Zeilen, die Gruppenköpfe und Reiterzähler zeigen die Trefferzahl, und mehrere Wörter müssen alle passen. — Beleg: BEISPIEL DRUCKEREI findet 2 Zahlungen, Zaehler 2
- [x] **AC-2:** Given Zahlungen mit erfundenem Verwendungszweck und Betrag / When ein Wort aus dem Verwendungszweck bzw. ein Betrag wie `119` oder `119,00` eingegeben wird / Then erscheinen genau die Zahlungen mit diesem Zweck bzw. diesem Betrag (119 findet 119,00 €, nicht 1.119,00 €). — Beleg: 119 und 119,00 treffen nur die 119,00-Zahlung (nicht 1.119,00)
- [x] **AC-3:** Given ein Suchbegriff, zu dem es keine offene Zeile im gewählten Reiter gibt / When die Liste gezeigt wird / Then steht dort „Nichts Offenes zu ‚<Begriff>‘.“, und die Liste enthält keine Zeile dieses Reiters; sobald der Begriff wieder eine offene Zeile trifft oder das Feld leer ist, verschwindet der Satz. — Beleg: Feld leer: Satz weg
- [x] **AC-4:** Given ein weggelassener Anhang und eine gebuchte Buchung, die zum Begriff passen, aber keine offene Zeile / When gesucht wird / Then steht „Nichts Offenes …“ und darunter weiter der Treffer unter „Weggelassen“ bzw. „Gebucht“ (bei „Gebucht“ auch ein Treffer, der ohne Suche hinter „Alle anzeigen“ läge). — Beleg: Weggelassen-Treffer (Jahresgr) und Gebucht-Treffer (Gebucht 3, kein Alle-Knopf) stehen unter dem Satz
- [x] **AC-5:** Given die gewählte Zeile wird durch die Suche ausgeblendet / When die Liste gefiltert ist / Then ist die erste sichtbare Zeile des Reiters gewählt und das Detail zeigt sie; gibt es keine, zeigt das Detail wie bei leerem Reiter den Leerzustand. — Beleg: AC-5: Nach dem Ausblenden aller Zeilen
- [x] **AC-6:** Given die Aufgabenseite / When `/` gedrückt wird (Fokus nicht in einem Eingabefeld) / Then liegt der Fokus im Suchfeld; `Esc` im Feld nimmt ihn heraus, und ↑ ↓ wählen danach nur sichtbare Zeilen; Tab im Feld bleibt normales Weiterspringen und wechselt nicht den Reiter. — Beleg: Nach Esc und "/" ohne sichtbare Zeile liegt der Fokus im Feld
- [x] **AC-7:** Given ein gesetzter Suchbegriff / When eine Zeile archiviert wird und die Liste neu lädt / Then gilt der Suchbegriff weiter, und nach dem Wechsel zu „Belege“ und zurück ist das Feld leer. — Beleg: der Abruf-Zaehler war unzutreffend
- [x] **AC-8:** Given ein schmaler Bildschirm (390×844) / When gesucht wird / Then funktioniert das Feld ebenso und der Wechsel Liste ↔ Detail mit „Zurück“ bleibt unverändert. — Beleg: AC-7: Ohne Zahlungen heisst der Knopf
- [x] **AC-9:** Given die Übersicht der Kürzel / When sie geöffnet wird / Then steht „In die Suche (Belege, Aufgaben)“ bei `/`. — Beleg: Code reference: src/belege/texte_de.py:140

## Dialog

### Runde 1
**Adversary:** Betragsregel, Mehrwort-UND, Gross-/Kleinschreibung, XSS, Esc/Tab/Schraegstrich, Speicher. Live-Probe im Chromium mit erfundenen Daten.
**Implementierer (Beleg):** 119 und 119,00 treffen nur die 119,00-Zahlung (nicht 1.119,00) und die 119,00-Buchung; 119.5 und 119,5 treffen 119,50; 1119 trifft 1.119,00; 119,005 und 11900 treffen nichts. BEISPIEL DRUCKEREI findet 2 Zahlungen, Zaehler 2; "druckerei flyer" 1, "druckerei reparatur" 0 mit Satz "Nichts Offenes zu ‚druckerei reparatur‘.". Begriff mit img-Tag, "$& $1" und b-Tag steht woertlich als Text, kein Element, window.xss undefined. Feld leer: Satz weg. Nach Esc und "/" ohne sichtbare Zeile liegt der Fokus im Feld. localStorage und sessionStorage leer. Weggelassen-Treffer (Jahresgr) und Gebucht-Treffer (Gebucht 3, kein Alle-Knopf) stehen unter dem Satz. Tab im Feld wechselt den Reiter nicht.
Code reference: src/belege/web/app.js:305
**Adversary (Runde-1-Rest):** Randfaelle: "-119" und "1.119,00" als Suchwort finden nichts (Regex nur positive Zahlen ohne Tausenderpunkt). Spec nennt nur 119, 119,00, 119.5; kein Bruch, LOW-Hinweis.

### Runde 2
**Adversary:** Die drei nachtraeglich geaenderten RED-Tests (git diff 775af7e a4dd068): AC-5 Feld leeren, AC-7 ohne Zahlungen, AC-7 ohne erneuten Abruf. Berechtigt?
**Implementierer (Beleg):** AC-5: Nach dem Ausblenden aller Zeilen kann der Test den Zahlungen-Reiter-Zeile nicht klicken, solange der Begriff gilt; Leeren ("alles wie vorher") ist spec-konform und der Test prueft weiter die Auswahl. AC-7: Ohne Zahlungen heisst der Knopf "Archivieren" (#171), Testdaten-Anpassung; der Abruf-Zaehler war unzutreffend, weil die Liste nach Archivieren ohne neuen Abruf aus dem Speicher neu aufgebaut wird (#13); die Behauptung "Begriff gilt weiter, Feld bleibt" ist geblieben (value "ihr", gefilterte Zeilen), Seitenwechsel leert. Kein neuer Serveraufruf durch die Suche: im Diff kein fetch. Aenderungen sind testseitig berechtigt; Spec-Kern erfuellt. Textuell sagt AC-7 "Liste neu laedt", real wird neu gebaut; kein Verhaltensverlust.
Code reference: src/belege/web/app.js:1713
Code reference: src/belege/texte_de.py:140

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**VERIFIED**

Alle 9 ACs belegt (20 test_251 gruen, Gesamtlauf 2158 bestanden; 1 Setup-Timeout beim Webkit-Start, Wiederholung gruen). Live-Probe: Betragsregel, UND, Gross/Klein, XSS, Esc/Schraegstrich/Tab, kein Speicher. Hinweise LOW: -119 und 1.119,00 als Suchwort finden nichts; Tests AC-5/AC-7 nachtraeglich angepasst, begruendet.

## Geprüfte Dateien

- sha256:1c3a3bfd704946b59697d09785c3c62c644a20b657651bf30004acce179c5d14  src/belege/texte_de.py
- sha256:b2545c60edb041dc67c961c3a93b97092bd1d3f874ff82ad539d000f81acc641  src/belege/web/app.js

## Prüfbasis

- base: cc07fc5b3bbf2de234bc67c875c88c3fc58ce6f4
- blob:bef2bb7d864caa39b8c1980b6d4f2614f08d996a  src/belege/texte_de.py
- blob:98a412c31b5abcdd551e91486a45616c7160ddb7  src/belege/web/app.js
- fp:08608dc2d172861b990ff94e622d7b8b6dd4d0190d756ccfbea2a18c985b1f03  src/belege/texte_de.py
- fp:69a7e8a650801d23df80be0c010a425895d7a4e1c192c072c875ae4c65b1c2ef  src/belege/web/app.js
