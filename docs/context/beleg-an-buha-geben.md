# Kontext: Beleg an BuHa geben (#252)

## Auftrag
Überall in der Web-App eine Datei hineinziehen oder auswählen. BuHa entscheidet nach den Regeln des täglichen Laufs:
schon da / passt zu offener Zahlung (archivieren + zuordnen) / Beleg ohne Zahlung (wie offener Anhang) / kein Beleg (nicht archivieren, Grund).

## Vorhandene Bausteine
- **Nachreichen je Zahlung (#85, ADR-0014):** `dienst.py:1286-1350` – `NACHREICHEN_MAX` 20 MB, `_nachreichen_dateiname`
  (`X-Dateiname`), `_nachreichen_passt` (Art aus Inhalt via `formate.erkenne`, Endung in `[eingang] endungen`),
  `_nachreichen_ablegen` (in `_sperre`, `Speicher.nachreichen(..., ablegen=)`, Archiv in derselben Transaktion,
  `kern.nimm_auf(quelle="nachgereicht")`), Doppelschutz `Speicher.vergeben(h)` → 409.
- **Zuordnen per Klick (#167, ADR-0025):** `_zuordnen` dienst.py:1352 – Muster für „Datei kommt beim Zuordnen ins Archiv“.
- **Erkennung Beleg/kein Beleg:** `erkennung.beurteile` (erkennung.py:249) → BELEG / KEIN_BELEG / UNKLAR, gleiche Regeln wie
  `eingang/gmail.py:_belege` (268-292). BELEG wird im Lauf direkt archiviert, UNKLAR kommt als OFFEN in die Merkliste
  (`vorlage._merke`), KEIN_BELEG nicht. `Bekannt` (DATEV-Hashes/Texte, Rechnungsnummern, Kaufbelege) wird im Lauf aufgebaut.
- **Auslesen:** `auslesen.lies(daten, name, regeln)` → `Angaben` (aussteller, nummer, datum, betrag, …).
- **Zahlungsvorschläge:** `zuordnung.zahlungsvorschlaege(kandidat, zahlungen, gelernt)` (zuordnung.py:194), offene Zahlungen
  `dienst._offene_zahlungen` (dienst.py:377). Lauf-Zuordnung `ordne_zu`/`_eindeutig` in `cli.cmd_zuordnen` (reine Funktionen).
- **Gleiches Dokument:** `zuordnung._gleiches_dokument` (zuordnung.py:671): gleiche Rechnungsnummer oder Betrag+Datum;
  Angaben archivierter Belege liegen in `Speicher` (`beleg_angaben`).
- **Merkliste offener Anhänge:** `zustand.json["anhaenge"][sha]`, braucht heute `mail_id` (Datei wird aus Gmail geholt:
  `_hole`, `_archivieren`, `aufgabe_datei`). Ein hochgeladener offener Anhang hätte keine Mail → Bytes lokal halten.
- **Web-App:** Ablagefeld nur in `#ablage` (index.html:144-160, app.js:1035-1100). Kein globaler Drop-Handler;
  Kopfleiste `header.top` (index.html:24-35, `nav#nav`, `#tasten`, `#abmelden`), Meldeleiste `#leiste`. Texte über `texte_de.py`.

## Risiken
- Archiv unveränderbar (ADR-0008): falsche Datei bleibt für immer. ADR-0014 verlangt beim Nachreichen Bestätigung vor dem Ablegen.
- Sperre des Laufs (`_sperre`) – Upload während des Laufs → 409.
- Abnahme-Instanz `nur_lesen` → 403.
- Paralleltickets #251 (Suche in Aufgaben, Web-App) und #235/#247 (Aufnahme) – vor Änderung `origin/main` holen.

## Tests
- tests/test_dienst.py „#85“ ab ~2028 (`_nachreichen`), tests/test_oberflaeche.py „#85“ ab ~2804 (Playwright),
  tests/test_erkennung.py, tests/test_zuordnung.py, tests/test_vorlage.py.

## Analysis

### Art
Feature. Neuer Weg „Beleg an BuHa geben“ ohne vorher gewählte Zahlung.

### Ablauf (Empfehlung)
Zweistufig, wie ADR-0014 verlangt:
1. **Prüfen** (`POST /api/beleg/pruefen`, Datei roh, `X-Dateiname`): schreibt nichts, liefert ein Urteil.
   Reihenfolge: (a) gleicher Hash im Archiv → `schon_da`; (b) gleicher Beleg im Archiv per `_gleiches_dokument`
   (Rechnungsnummer oder Betrag+Datum gegen `beleg_angaben`) → `schon_da`; (c) DATEV-Bestand (`Bekannt`, Hash/Text/Nummer) →
   `schon_da` („liegt schon beim Steuerbüro“); (d) `erkennung.beurteile` → KEIN_BELEG → `kein_beleg` mit Grund;
   (e) `auslesen.lies` + Lauf-Regel `_eindeutig` gegen offene Zahlungen → `zahlung` (finom_id); sonst `ohne_zahlung`.
   UNKLAR mit eindeutiger Zahlung gilt als `zahlung`, ohne als `ohne_zahlung` (der Lauf merkt UNKLAR auch vor).
2. **Ablegen** (`POST /api/beleg/ablegen`): Server urteilt neu (kein Vertrauen auf den Client).
   `zahlung` → `Speicher.nachreichen(..., ablegen=kern.nimm_auf(quelle="hochgeladen"), regel="hochgeladen")` in `_sperre`.
   `ohne_zahlung` → Bytes lokal im Datenordner (`daten/hochgeladen/<sha>`), Merklisteneintrag `stand=offen`, `quelle=hochgeladen`,
   ohne `mail_id`; `_hole`/`vorlage.archiviere` lesen dann lokal. `schon_da`/`kein_beleg` → 409/422, nichts geschrieben.
   403 `nur-lesen`, 409 `lauf`, 413, 400 `format` wie beim Nachreichen.

### Zuordnungsregel
Nur `_eindeutig` wie der Lauf (Betrag exakt, 0–3 Tage, eindeutig im weiten Fenster). Mehrdeutig → `ohne_zahlung`, dort
greifen die bestehenden Vorschläge beim offenen Anhang (#167). Alternative „bis zu drei Vorschläge im Ergebnis“ (+~40 Zeilen,
weicht vom Lauf ab) verworfen.

### Varianten (Strategie-Bewertung)
| Variante | App-Code | Risiko |
|---|---|---|
| (a) zweistufig prüfen → ablegen | ~305 | niedrig, ADR-0014-konform |
| (b) einstufig sofort | ~210 | hoch: Fehlzuordnung ohne Bestätigung, unumkehrbar |
| Fall 3 (i) lokal + Merkliste | ~80 | mittel: neuer Speicherort, Aufräumen nach Archivieren |
| Fall 3 (ii) sofort archivieren ohne Zuordnung | ~25 | wie Lauf bei BELEG, aber gegen PO-Wortlaut „wie offener Anhang“ |
Empfehlung (a) + (i). Kippen würde (ii), wenn der PO „wie im Lauf“ höher wertet als „wie offener Anhang“.

### Aufteilung (Grenzen je Änderung)
~305 Zeilen App-Code in 7 Dateien → drei Schritte, je für sich auslieferbar:
1. **#252** Prüfen (Server, schreibt nichts): dienst.py, erkennung.py (Bestand zwischenspeichern), texte_de.py. ~140.
2. Ablegen inkl. offener Anhang ohne Mail: dienst.py, vorlage.py, zuordnung.py, texte_de.py. ~190. ADR-0014 ergänzen
   (Upload ohne Zahlung jetzt erlaubt, mit Bestätigung).
3. Oberfläche: Knopf „Beleg geben“ in der Kopfleiste, Ziehen überall, Ergebnisblatt. app.js, index.html, app.css. ~140.
   Erst nach #251 (ändert app.js/index.html gerade).

### Oberfläche (Entwurf A freigegeben, PO 27.12.2026)
`docs/artifacts/beleg-an-buha-geben/`: heute.png, entwurf-a-ziehen.png, entwurf-a-zahlung.png, entwurf-a-faelle.png,
alternative-b.png. Entwurf A: Schleier beim Ziehen, Ergebnis als Blatt in der Mitte je Fall. Alternative B: Ergebnis in der
dunklen Leiste unten, keine Blätter.

### Risiken
- Unumkehrbares Archiv: Ablegen nur nach Bestätigung, Server urteilt neu, Doppelschutz `vergeben` + Hash.
- DATEV-Bestand je Anfrage zu lesen ist langsam → einmal laden, bei Änderung des Ordners neu.
- Lokale Bytes für Fall 3 müssen nach dem Archivieren weg (Weglassen ist rückgängig machbar → erst beim Archivieren löschen).
