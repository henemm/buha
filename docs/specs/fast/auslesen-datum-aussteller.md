# Mini-Spec: Belegdatum und Aussteller schlecht ausgelesener Belege (#169)

Teil von #152, Rest aus #168. Nur Ausleseregeln in `src/belege/auslesen.py` (Text-PDFs), kein Modell: alles
deterministisch, die heutigen Regeln sind die Nulllinie. Befunde qualitativ, Zahlen nur im Server-Prüfordner
`~/messungen/169`. Alle Beispiele erfunden.

## Befund (qualitativ, am Bestand auf dem Server)

- **Datum leer:** Schrägstrich-Daten, bei denen Tag und Monat beide ≤ 12 sind (erfunden `03/04/2026`), bleiben heute
  leer, wenn im Text kein eindeutiges Schrägstrich-Datum steht; betrifft europäische Belege (Euro, französisch).
  Monatsnamen ohne Punkt hinter dem Tag (erfunden `05 März 2026`) erkennt die Datumsregel nicht.
- **Aussteller falsch oder leer:** (a) die Zeile mit der Rechtsform trägt Fußzeilen-Anhang (erfunden
  `Muster GmbH  Geschäftsführer: … Bank: …`, `Muster AG - Hauptstr. 1 - 12345 Ort`); (b) Rechtsformen fehlen in der
  Liste (Großschreibung `PTE. LTD.`, `DAC`, `SASU`, `S.à r.l.`), dann greift die erste Zeile, die eine FAQ- oder
  Hinweiszeile sein kann (erfunden `Une question ? Consultez notre FAQ : https://…`); (c) ein englischer Hinweissatz
  in der ersten Zeile gilt nicht als Fließtext.

## Scope

- `src/belege/auslesen.py`: Datumsregel (Schrägstrich-Reihenfolge, Monatsname ohne Punkt), Ausstellerregel
  (Rechtsformen, Kürzen nach der Rechtsform, Ausschluss von Frage-, Web- und Hinweiszeilen). ±60 Zeilen.
- `tests/test_auslesen.py`: neue Tests mit erfundenen Texten.
- Nicht dabei: Zuordnungslogik (#168), Messwerkzeuge.

## Acceptance Criteria

- **AC-1:** Given ein Text-Beleg in Euro, dessen einziges Datum `03/04/2026` ist (Tag und Monat ≤ 12, kein eindeutiges Schrägstrich-Datum im Text) / When er ausgelesen wird / Then ist das Datum `2026-04-03` (Tag/Monat); bei einem Beleg mit `$` oder `USD` bleibt die Reihenfolge Monat/Tag (`2026-03-04`), ein eindeutiges Datum im Text bestimmt die Reihenfolge wie bisher. Das löst für Euro-Belege #59 AC-2 („03/04/2026 allein bleibt leer“) ab; der Test dazu wird angepasst, AC-6 prüft, dass dabei kein Datum falsch wird.
- **AC-2:** Given ein Beleg mit `Rechnungsdatum` und in der Folgezeile `05 März 2026` (Monatsname ohne Punkt hinter dem Tag) / When er ausgelesen wird / Then ist das Datum `2026-03-05`; ein Wort, das kein Monatsname ist, ergibt kein Datum.
- **AC-3:** Given die Ausstellerzeile `Muster GmbH  Geschäftsführer: Erika Muster T: +49 …` oder `Muster AG - Hauptstr. 1 - 12345 Ort` / When ausgelesen / Then ist der Aussteller `Muster GmbH` bzw. `Muster AG`; zusammengesetzte Rechtsformen bleiben ganz (`Muster GmbH & Co. KG`, `Beispiel, PBC`).
- **AC-4:** Given ein Beleg mit `BEISPIEL AI PTE. LTD.`, `Beispiel DAC`, `Beispiel Neo, SASU au capital …` oder `Beispiel EU S.à r.l. - 1 avenue …` / When ausgelesen / Then ist der Aussteller die Firma mit Rechtsform (`BEISPIEL AI PTE. LTD.`, `Beispiel DAC`, `Beispiel Neo, SASU`, `Beispiel EU S.à r.l.`).
- **AC-5:** Given ein Beleg ohne erkannte Rechtsform, dessen erste Zeile eine Frage, Webadresse oder Mailadresse enthält, nur aus Beschriftung und Kennung besteht (erfunden `Ladepunkt-ID: 1234567`), oder ein englischer Hinweissatz ist (erfunden `Invoice for transport as outlined in Article 1 on the system`) / When ausgelesen / Then ist diese Zeile nicht der Aussteller (leer, oder eine spätere Zeile mit Rechtsform).
- **AC-6:** Given der Server-Bestand aus #168 / When `werkzeuge/auslesen_messen.py` vor und nach der Änderung läuft / Then steigen die Quoten für Datum und Aussteller bei Quelle text, keine andere Angabe sinkt (Regel-Spalte = heutiger Stand als Nulllinie); Zahlen bleiben im Prüfordner, ins Issue nur qualitativ.
- **AC-7 (nachgelagert, Stand mit #168):** Given der Hauptstand mit #168 / When `werkzeuge/zuordnung_messen.py` läuft / Then Genauigkeit mindestens 98 %, kein neuer Fehlgriff gegenüber dem Stand ohne diese Änderung, weniger offene Zahlungen der Gruppe „Datum oder Aussteller nicht ausgelesen“.

## Was darf sich nicht ändern

- Belege mit E-Rechnung (XML) unverändert; Archiv und Bestand nur lesend.
- Alle bestehenden Tests in `tests/test_auslesen.py` bleiben grün; keine echten Daten in Code, Tests, Issue.

## Test Plan

- Unit-Tests je AC-1 bis AC-5 (rot vor der Änderung, dann grün), danach `.venv/bin/pytest tests/test_auslesen.py`
  und die ganze Suite.
- Messung AC-6 auf dem Server vor/nach (Prüfordner `~/messungen/169`, Arbeitskopie des Branches).

## Definition of Done

- Tests grün, Messung AC-6 belegt und qualitativ im Issue, ausgeliefert auf dem Server; AC-7 nach #168 gemessen.

## Inline-Test (wird während Implementierung geschrieben)

- [ ] Tests je AC-1 bis AC-5 in `tests/test_auslesen.py` mit erfundenen Texten, zuerst rot.
