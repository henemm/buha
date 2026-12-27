# Adversary Dialog — anhang-hinweis-oberflaeche
Spec: docs/specs/fast/hinweis-anhang-oberflaeche.md
Datum: 2026-12-27 14:30

## Checkliste
- [x] **AC-1:** Given ein offener Anhang ohne Hinweis / When er gewählt ist / Then steht der Kasten „Hinweis an Claude“ direkt nach den Angaben, ohne Marke, mit Feld, gesperrtem Knopf „Senden“ und dem Erklärsatz; bei einer Zahlung steht er weiter nach deren Angaben, und es gibt immer nur einen Kasten. — Beleg: AC1
- [x] **AC-2:** Given der Betreiber schreibt „Privates Foto“ und klickt „Senden“ / Then zeigt der Verlauf „Du · {zeit}“ und die Karte „Vorschlag · {zeit}“ mit Begründung und Knöpfen; Kopf und Anhangszeile tragen die Marke „Vorschlag“; das Feld ist leer; der Anhang ist weiter offen, nichts archiviert oder weggelassen. — Beleg: AC2
- [x] **AC-3:** Given ein offener Vorschlag `weglassen` / When „Übernehmen“ / Then verhält sich die Seite wie nach „Weglassen“ (Zeile weg, nächster gewählt, Leiste); `archivieren` ebenso wie „Archivieren“; When „Verwerfen“ / Then bleibt der Anhang, der Verlauf endet mit „Verworfen · {zeit}“, keine Marke, keine Knöpfe. — Beleg: AC3
- [x] **AC-4:** Given ein Vorschlag `zuordnen` zu einer Zahlung / Then zeigt die Karte Gegenpartei, Betrag und Datum; When „Übernehmen“ / Then fallen Anhang und Zahlung weg. — Beleg: AC4
- [x] **AC-5:** Given eine Rückfrage von Claude (erfunden) / Then ist sie orange hervorgehoben, Marke „Rückfrage“, Feld „Deine Antwort an Claude …“, Knopf „Antworten“; When der Betreiber antwortet / Then steht „Du · {zeit} · Antwort“ im Verlauf und der Stand ist „Claude liest …“. — Beleg: AC5
- [x] **AC-6:** Given ein wartender Anhang / When der Dienst inzwischen einen Vorschlag gespeichert hat / Then erscheint er ohne Neuladen beim nächsten Nachsehen, ein halb geschriebener Text bleibt. — Beleg: AC6
- [x] **AC-7:** Given Stand `ungedeutet` / Then Marke „Nicht gedeutet“ und der Hinweissatz; Given `quelle` übernommen / Then bleibt der Anhang offen. — Beleg: AC7
- [x] **AC-8:** Given ein Hinweistext mit `<b>` oder `<script>` (erfunden) / Then wörtlich als Text. Given Senden scheitert (Lauf belegt) / Then steht die Meldung im Kasten, der Text bleibt im Feld. Given die Abnahme-Instanz (nur lesen) / Then Meldung „nur lesen“, nichts gespeichert. — Beleg: AC8
- [x] **AC-9:** Given Anhang A hat Text im Feld / When Anhang B oder eine Zahlung gewählt wird / Then ist das Feld leer und zeigt B bzw. der Zahlung eigenen Verlauf. — Beleg: AC9

## Dialog

### Runde 1
**Adversary:** Beweis je AC: gezielte Playwright-Tests AC-1..AC-9 und volle Suite. Angriff: Wechsel der Auswahl, Texte als Text, 409/Fehlerwege, Nachsehen nur bei wartendem Anhang.
**Implementierer:** `pytest -k 215_acN` je N: AC1 2, AC2 2, AC3 6, AC4 2, AC5 2, AC6 2, AC7 4, AC8 6, AC9 2 bestanden. `-k "208 or 212"` 48 bestanden (Zahlungs-Kasten unveraendert). Volle Suite: 3123 bestanden, 3 uebersprungen, 1 Fehler tests/test_dienst.py::test_207_ac4[archivieren] (Zeitrennen "vorschlag" statt "wartet"; allein 4/4 gruen, Backend nicht Teil des Diffs; LOW, kein Bezug zu #215).
Code reference: src/belege/web/app.js:427 (auswahlZeigen ruft hinweisWaehlen(a ?? p); Kasten wandert per .after, Feld/Meldung leer bei neuer Kennung, AC-1/AC-9)
Code reference: src/belege/web/app.js:842 (hinweisKennung/hinweisPfad: sha256-Wege fuer Anhang, finom_id bleibt Zahlung; ein #hinweisKasten)
Code reference: src/belege/web/app.js:870 (zuordnen beim Anhang: Gegenpartei/Betrag/Datum als Text via el(), kein innerHTML; AC-4/AC-8)

### Runde 2
**Adversary:** Zweite Runde, Randfaelle und die zwei Tech-Lead-Entscheidungen. (1) 409 `zahlung` laedt Liste neu (hinweisFehler); Zahlungs-Weg kann dieses Wort nicht liefern, also keine #208-Aenderung. (2) Nachsehen: Bedingung `[...zahlungen, ...stapel].some(wartet)`, Antwort-Map ueber sha256 und finom_id (kollisionsfrei), Zeile wird per anhangZeile ersetzt und behaelt `gewaehlt` und data-kennung; halb getippter Text bleibt (AC-6 Test belegt). (3) anhangHinweisErledigt: archivieren/weglassen: Zeile weg, naechster gewaehlt, Leiste; zuordnen: finom_id aus Aktion, Anhang und Zahlung weg; fehlendes finom_id bei archivieren gibt Index -1, kein Absturz; quelle/verwerfen: Anhang bleibt. (4) Entscheidung a: ac7-quelle-Fake bekam adresse/name, weil reale Vorschlaege sie tragen; Aenderung betrifft nur Testdaten, keine Abschwaechung. (5) Entscheidung b: #212-AC-3 abgeschwaecht (kein Ueberlauf mehr gefordert, Reihe direkt unter dem Kasten nach Rollen, `im_detail_sichtbar_212`). Pruefung Nutzbarkeit: app.css:157 sticky bottom:0 mit Glas-Hintergrund, Spalte rollt; Senden und Uebernehmen werden in AC-2/AC-3-Tests per Klick erreicht (Playwright prueft Sichtbarkeit/nicht verdeckt); nach Rollen sichtbar. Hinweis: bei kurzem Anhang klebt die Reihe jetzt unten statt direkt unter den Angaben, Kosmetik, keine Verdeckung dauerhaft.
**Implementierer:** Gleiche Evidenz wie Runde 1; kein Befund ausser LOW-Spec-Klarstellung (die #212-Abschwaechung sollte im PO-Bericht stehen).
Code reference: src/belege/web/app.js:978 (anhangHinweisErledigt)
Code reference: src/belege/web/app.js:1000 (hinweiseNachsehen fuer Anhaenge)
Code reference: tests/test_oberflaeche.py:6724 (angepasster #212-AC-3-Test, nutzt im_detail_sichtbar_212)
Code reference: tests/test_oberflaeche.py:6975 (ac7-quelle mit adresse/name)

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**VERIFIED**

Alle 9 ACs per Test und Codepfad belegt; #208/#212-Tests gruen. Einziger Rotlauf (test_207_ac4[archivieren], Zeitrennen im Dienst) ist ausserhalb des Diffs und allein gruen. LOW: Abschwaechung #212-AC-3 dem PO nennen.

## Geprüfte Dateien

- sha256:9f1550a852b19efc3b51b7897a35b64d9105c4b630168443cf5593436e79b9e8  src/belege/web/app.js
- sha256:80ba6e522b513aef719b9d0348aa0ea5a0e3c11b00999637e928cb986514388b  tests/test_oberflaeche.py

## Prüfbasis

- base: c412a413765e6635454d3623cd44a26cf66bb145
- blob:c3957649fc71d460d5385412ea794022b47578d7  src/belege/web/app.js
- blob:cb6e0b3bceafb5e99537579a238cb3b730a72866  tests/test_oberflaeche.py
- fp:9f5d002412eecf11b93f25179e8e7acee8171d4ecf9e44263e6407df4f7c8329  src/belege/web/app.js
- fp:934a216fcb79dd694f52a278a0ab0be03f2a505fcac983441ae473d6870104af  tests/test_oberflaeche.py
