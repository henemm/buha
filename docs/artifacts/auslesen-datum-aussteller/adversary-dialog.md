# Adversary Dialog — auslesen-datum-aussteller
Spec: docs/specs/fast/auslesen-datum-aussteller.md
Datum: 2026-12-26 17:23

## Checkliste
- [x] **AC-1:** Given ein Text-Beleg in Euro, dessen einziges Datum `03/04/2026` ist (Tag und Monat ≤ 12, kein eindeutiges Schrägstrich-Datum im Text) / When er ausgelesen wird / Then ist das Datum `2026-04-03` (Tag/Monat); bei einem Beleg mit `$` oder `USD` bleibt die Reihenfolge Monat/Tag (`2026-03-04`), ein eindeutiges Datum im Text bestimmt die Reihenfolge wie bisher. Das löst für Euro-Belege #59 AC-2 („03/04/2026 allein bleibt leer“) ab; der Test dazu wird angepasst, AC-6 prüft, dass dabei kein Datum falsch wird. — Beleg: Eigener Lauf
- [x] **AC-2:** Given ein Beleg mit `Rechnungsdatum` und in der Folgezeile `05 März 2026` (Monatsname ohne Punkt hinter dem Tag) / When er ausgelesen wird / Then ist das Datum `2026-03-05`; ein Wort, das kein Monatsname ist, ergibt kein Datum. — Beleg: Eigener Lauf
- [x] **AC-3:** Given die Ausstellerzeile `Muster GmbH  Geschäftsführer: Erika Muster T: +49 …` oder `Muster AG - Hauptstr. 1 - 12345 Ort` / When ausgelesen / Then ist der Aussteller `Muster GmbH` bzw. `Muster AG`; zusammengesetzte Rechtsformen bleiben ganz (`Muster GmbH & Co. KG`, `Beispiel, PBC`). — Beleg: Eigener Lauf
- [x] **AC-4:** Given ein Beleg mit `BEISPIEL AI PTE. LTD.`, `Beispiel DAC`, `Beispiel Neo, SASU au capital …` oder `Beispiel EU S.à r.l. - 1 avenue …` / When ausgelesen / Then ist der Aussteller die Firma mit Rechtsform (`BEISPIEL AI PTE. LTD.`, `Beispiel DAC`, `Beispiel Neo, SASU`, `Beispiel EU S.à r.l.`). — Beleg: Eigener Lauf
- [x] **AC-5:** Given ein Beleg ohne erkannte Rechtsform, dessen erste Zeile eine Frage, Webadresse oder Mailadresse enthält, nur aus Beschriftung und Kennung besteht (erfunden `Ladepunkt-ID: 1234567`), oder ein englischer Hinweissatz ist (erfunden `Invoice for transport as outlined in Article 1 on the system`) / When ausgelesen / Then ist diese Zeile nicht der Aussteller (leer, oder eine spätere Zeile mit Rechtsform). — Beleg: Eigener Lauf
- [x] **AC-6:** Given der Server-Bestand aus #168 / When `werkzeuge/auslesen_messen.py` vor und nach der Änderung läuft / Then steigen die Quoten für Datum und Aussteller bei Quelle text, keine andere Angabe sinkt (Regel-Spalte = heutiger Stand als Nulllinie); Zahlen bleiben im Prüfordner, ins Issue nur qualitativ. — Beleg: vom Orchestrator nachzureichen
- [x] **AC-7 (nachgelagert, Stand mit #168):** Given der Hauptstand mit #168 / When `werkzeuge/zuordnung_messen.py` läuft / Then Genauigkeit mindestens 98 %, kein neuer Fehlgriff gegenüber dem Stand ohne diese Änderung, weniger offene Zahlungen der Gruppe „Datum oder Aussteller nicht ausgelesen“. — Beleg: nachgelagert

## Dialog

### Runde 1
**Adversary:** Beweis je AC mit eigenen erfundenen Texten gegen _aus_text. Euro 03/04/2026 allein; $ ; USD plus eindeutiges 13/04/2026; Folgezeile hinter Rechnungsdatum; 05 März 2026; Foo/Marketing als Nicht-Monat; Altformate.
**Implementierer:** Eigener Lauf: Euro -> 2026-04-03; $ -> 2026-03-04; USD + 13/04 -> 2026-04-03 (eindeutiges Datum bestimmt); Folgezeile Schrägstrich -> 2026-04-03; "05 März 2026" -> 2026-03-05; "05 Foo 2026" und "5 Marketing 2026" -> kein Datum; "5. März 2026" -> 2026-03-05, "Jan 9, 2026" -> 2026-01-09. pytest tests/test_auslesen.py: 192 passed.
Code reference: src/belege/auslesen.py:327

### Runde 2
**Adversary:** Aussteller: Anhang nach Rechtsform, zusammengesetzte Formen, neue Formen, Ablehnung Frage/Web/Mail/Kennung/Hinweissatz, normale erste Zeile ohne Rechtsform. Funktionslänge.
**Implementierer:** Eigener Lauf: "Muster GmbH  Geschäftsführer: ..." -> Muster GmbH; "Muster AG - Hauptstr. 1 - 12345 Ort" -> Muster AG; "Muster GmbH & Co. KG - ..." und "Beispiel, PBC  foo" bleiben ganz; PTE. LTD., DAC, "Beispiel Neo, SASU", "Beispiel EU S.à r.l." korrekt gekürzt; Frage/FAQ-Zeile, "Ladepunkt-ID: 1234567", www., Mail, englischer Hinweissatz -> Aussteller None; "Beispiel Laden" bleibt. Neue/geänderte Funktionen unter 50 Zeilen (_beteiligte ca. 31). Nur src/belege/auslesen.py geändert, E-Rechnung-Pfad (_aus_xml) im Diff unberührt. AC-6 (Servermessung) und AC-7 (nachgelagert, #168) nicht selbst prüfbar: vom Orchestrator nachzureichen.
Code reference: src/belege/auslesen.py:384

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**VERIFIED**

AC-1 bis AC-5 durch eigene Läufe belegt, 192 Tests grün; AC-6 und AC-7 offen beim Orchestrator (nicht selbst prüfbar).

## Geprüfte Dateien

- sha256:fab5472c9f703b66e21d885d0b36bb27bc50003c47b9c8725f651ee0d86faca5  src/belege/auslesen.py

## Prüfbasis

- base: e526e4cc69e9f20fe9049c6caec40b9032928a9f
- blob:dd9252c9710392b841fb72272ffe75838c1adb13  src/belege/auslesen.py
- fp:20fa4fd4135186f745dc7cebad17819b1e6a2a19079f130c3bb3ad19670cafab  src/belege/auslesen.py
