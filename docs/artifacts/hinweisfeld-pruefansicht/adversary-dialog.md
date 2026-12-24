# Adversary Dialog — hinweisfeld-pruefansicht
Spec: docs/specs/fast/hinweisfeld-pruefansicht.md
Datum: 2026-12-24 20:54

## Checkliste
- [x] **AC-1:** Given die Prüfansicht zeigt eine Buchung im Normalfall / When der Betreiber im Feld „Hinweis“ ein Stichwort wie „Software“ tippt und kurz pausiert / Then trägt BuHa das passende Konto oben ein und zeigt darunter einen Haken mit dem Ergebnis; es gibt keinen Übernehmen-Knopf.
- [x] **AC-2:** Given der Hinweis liefert Konto und Steuerschlüssel / When das Ergebnis eintrifft / Then werden beide Auswahlfelder oben gesetzt; liefert er nur ein Konto, bleibt die Steuer, wie sie war, und der Haken sagt das.
- [x] **AC-3:** Given ein Hinweis ohne Treffer / When das Ergebnis eintrifft / Then bleiben Konto und Steuer unverändert und der Text lautet „Dazu finde ich kein Konto – bitte oben wählen.“
- [x] **AC-4:** Given ein Hinweis mit mehreren möglichen Konten / When das Ergebnis eintrifft / Then bleibt alles unverändert und der Text lautet „Das passt zu mehreren Konten – bitte oben wählen.“
- [x] **AC-5:** Given ein Ergebnis steht da / When der Betreiber das Feld leert / Then verschwindet die Ergebniszeile und die Auswahllisten bleiben, wie sie sind.
- [x] **AC-6:** Given ein nicht leerer Hinweis / When der Betreiber „Stimmt so“ wählt / Then wird der Hinweis (ohne Randleerzeichen) mit der Entscheidung gespeichert; ohne Hinweis wird keiner mitgeschickt.
- [x] **AC-7:** Given die Prüfansicht im Normalfall / When sie geöffnet ist / Then ist der Link „Auf mehrere Konten aufteilen“ weiter sichtbar, das Feld steht unter der Steuer, und beim Aufteilen oder bei mehreren Steuersätzen ist das Feld ausgeblendet.
- [x] **AC-8:** Given ein getippter Hinweis / When der Betreiber zur nächsten Buchung blättert / Then ist das Feld leer; Tasten wie j und k im Feld blättern nicht.

## Dialog

### Runde 1
**Adversary:** Checkliste AC-1..AC-8 gegen Code geprüft, Tests: pytest -k 'test_15b or test_8' = 118 passed.
Code reference: src/belege/web/app.js:896-909 (Treffer setzt Konto, Steuer nur bei passender Option)
Code reference: src/belege/web/app.js:902-904 (mehrdeutig/kein Konto ändert nichts)
Code reference: src/belege/web/app.js:911-913 (leeres Feld blendet Ergebnis aus)
Code reference: src/belege/web/app.js:918 (hinweis nur bei sichtbarem, nicht leerem Feld, getrimmt)
Code reference: src/belege/web/app.js:834 (Zeile versteckt beim Aufteilen / mehreren Steuersätzen)
Code reference: src/belege/web/app.js:667 (Feld wird beim Blättern geleert)
Code reference: src/belege/web/app.js:1279 (Tasten j/k im Eingabefeld ohne Wirkung)
**Implementierer:** Alle Punkte belegt, kein Befund.

### Runde 2
**Adversary:** Zusatzpunkte: Race, Fehlerantwort, Länge, XSS, Aufteilen, Wiedersenden.
Code reference: src/belege/web/app.js:889-894 (veraltete Antworten verworfen, Textknoten statt HTML)
Code reference: src/belege/web/app.js:410-417 (Fehlerantwort blendet Ergebnis aus)
Code reference: src/belege/buchungen.py:141 (Backend lehnt über 80 Zeichen ab)
Code reference: src/belege/texte_de.py:238 (neue Texte)
Befunde: F001 LOW edge_case (altes Ergebnis bleibt bis zur neuen Antwort sichtbar, app.js:911-916); F002 LOW edge_case (nach Aufheben des Aufteilens erscheint der Feldtext wieder, app.js:865).
**Implementierer:** Beide nur Anzeige, im Rahmen der Spec; keine Änderung.

## Herkunft der Vorbedingungen

Keine Vorbedingungen aus Fremdquellen; Oberfläche liest nur die Antwort von POST /hinweis.

## Verdict

VERDICT: VERIFIED

## Geprüfte Dateien

- sha256:ef1177267bde37478de0ae6761651b34845cb505e0444996c32f7ba079904b94  src/belege/buchungen.py
- sha256:cecb04409d3a13cda7e7cbcccb536cc0627542b7966234694c67c6bff07e7c52  src/belege/texte_de.py
- sha256:b8993361bfd455a090c9a5b0d2d32f2dcc448483094281b0c09ce1c60c1da61c  src/belege/web/app.js

## Prüfbasis

- base: 71a36c0e061f78de2f9b14b71489e4011253e682
- blob:82710e85eddf1d7fde48067fdc0696d56bdee359  src/belege/buchungen.py
- blob:cf5c4d49bba4d564edeab1859ccf0c95b1ae9bc8  src/belege/texte_de.py
- blob:2d7b8ecd44a25b48c359712a8e105f36ff7156d2  src/belege/web/app.js
- fp:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  src/belege/buchungen.py
- fp:5e274559a8f52d02501d913ae440bdba87f7342fc4d23ce55faddab076410447  src/belege/texte_de.py
- fp:548fcc93323e88ee7aa2edba84ba75bae1797aa05f94caf2e741ea92546fabe2  src/belege/web/app.js

## Geprüfte Dateien

- sha256:ef1177267bde37478de0ae6761651b34845cb505e0444996c32f7ba079904b94  src/belege/buchungen.py
- sha256:cecb04409d3a13cda7e7cbcccb536cc0627542b7966234694c67c6bff07e7c52  src/belege/texte_de.py
- sha256:b8993361bfd455a090c9a5b0d2d32f2dcc448483094281b0c09ce1c60c1da61c  src/belege/web/app.js

## Prüfbasis

- base: 71a36c0e061f78de2f9b14b71489e4011253e682
- blob:82710e85eddf1d7fde48067fdc0696d56bdee359  src/belege/buchungen.py
- blob:cf5c4d49bba4d564edeab1859ccf0c95b1ae9bc8  src/belege/texte_de.py
- blob:2d7b8ecd44a25b48c359712a8e105f36ff7156d2  src/belege/web/app.js
- fp:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  src/belege/buchungen.py
- fp:5e274559a8f52d02501d913ae440bdba87f7342fc4d23ce55faddab076410447  src/belege/texte_de.py
- fp:548fcc93323e88ee7aa2edba84ba75bae1797aa05f94caf2e741ea92546fabe2  src/belege/web/app.js
