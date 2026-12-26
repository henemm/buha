# Adversary Dialog — belegquelle-je-lieferant
Spec: docs/specs/fast/belegquelle-je-lieferant.md
Datum: 2026-12-26 19:53

## Checkliste
- [ ] **AC-1:** Given eine offene Zahlung mit Gegenpartei / When „Kein Beleg nötig“ mit `immer` gewählt wird / Then sind Einzeleintrag und Regel gespeichert und jede andere Zahlung derselben normierten Gegenpartei ohne zugeordneten Beleg fehlt in der Liste und im Zähler.
- [ ] **AC-2:** Given eine Regel / When später eine neue Zahlung derselben Gegenpartei ohne Beleg im Bestand steht / Then erscheint sie nicht in der Aufgabenliste; Zahlungen anderer Gegenparteien bleiben unberührt.
- [ ] **AC-3:** Given eine Regel und eine Zahlung dieser Gegenpartei mit zugeordnetem Beleg / When die Listen gelesen werden / Then bleibt die Zuordnung maßgeblich: die Zahlung steht nicht unter „Kein Beleg nötig“ der Übergabe.
- [ ] **AC-4:** Given eine Regel / When die Quartalsübergabe die Zahlungen ohne Beleg liest (`lies_ohne_beleg`) / Then stehen alle von der Regel getroffenen Zahlungen des Zeitraums mit dem Grund der Regel darin, ohne Doppelung bei vorhandenem Einzeleintrag.
- [ ] **AC-5:** Given eine Zahlung ohne Namen / When `immer` gesendet wird / Then antwortet der Server 400 `ohne-namen` und schreibt weder Einzeleintrag noch Regel; die Oberfläche zeigt das Kästchen für solche Zahlungen gar nicht.
- [ ] **AC-6:** Given eine Regel / When „Aufheben“ (`/api/regeln/{schluessel}/aufheben`) gewählt wird / Then ist die Regel weg, ihre Zahlungen stehen wieder in der Liste, bestehende Einzeleinträge bleiben; unbekannter Schlüssel 404.
- [ ] **AC-7:** Given `immer` bei „Rückgängig“ / When `zurueck` mit `immer` läuft / Then sind Einzeleintrag und Regel gelöscht; ohne `immer` bleibt die Regel.
- [ ] **AC-8:** Given die Abnahme-Instanz (`nur_lesen`), fremde Herkunft oder fehlende Anmeldung / When einer der neuen Schreibwege oder `immer` genutzt wird / Then 403 bzw. 401 und nichts geschrieben.
- [ ] **AC-9:** Given Regeln vorhanden / When die Aufgabenliste in der Web-App geöffnet wird (Desktop 1280 px und schmal 390 px) / Then steht die Gruppe „Regeln: Kein Beleg nötig“ mit Name, Grund, Datum und „Aufheben“ da, und das Kästchen im Zahlungskasten merkt eine neue Regel in einem Durchlauf mit Aufheben und Neuladen.
- [ ] **AC-10:** Given eine alte Datenbank ohne Tabelle `ohne_beleg_regel` / When gelesen wird / Then verhält sich alles wie bisher, ohne dass eine Datei angelegt oder verändert wird.

## Dialog

### Runde 1
**Adversary:** Beweise AC-1..AC-10 und greife die Schluessel-Behandlung an (Umlaute, lange Namen).
**Implementierer:** Gezielter Lauf tests/test_zuordnung, test_dienst, test_oberflaeche, test_anmeldung: 1053 passed, 1 skipped. Tests zu AC-1 bis AC-8 (tests/test_dienst.py ab Zeile 3440), Lesen mit Regel in lies_offene_zahlungen/lies_ohne_beleg, alte DB ohne Tabelle liest per mode=ro.
Code reference: src/belege/zuordnung.py:70
Code reference: src/belege/dienst.py:797
**Adversary-Probe:** Name "Müller & Söhne GmbH": normiert() (erkennung.py:96, \W unicode) liefert MÜLLERSÖHNEGMBH, die Regel wird gespeichert (200), aber POST /api/regeln/MÜLLERSÖHNEGMBH/aufheben liefert 404, weil _REGEL_SCHLUESSEL nur [A-Za-z0-9] erlaubt. Gleiches bei Schluessel über 100 Zeichen (Name mit 15x "Beispiel"). Die Oberfläche behandelt 404 als Erfolg (app.js regelAufheben) und lädt neu: die Regel bleibt, ihr Aufheben scheitert unbemerkt. Reproduziert mit temporärem Test (danach entfernt).

### Runde 2
**Adversary:** Restliche Punkte: AC-2/3/4 (zuordnung.py:70-80 und 470-492: Zuordnung, Einzeleintrag und DATEV-Deckung ausgeschlossen, Sortierung nach Datum und finom_id, keine Doppelung), AC-5 (zuordnung.py kein_beleg wirft ValueError vor jedem Schreiben, dienst.py 400 ohne-namen), AC-7 (zurueck mit immer löscht Regel nur wenn Einzeleintrag da war), AC-8 (nur_lesen 403 über _zahlung_schreiben, aufheben prueft nur_lesen), AC-9 (app.js regelListe, immerZeigen, Playwright-Tests laufen grün bei 1280 und 390), AC-10 (lies_regeln und lies_offene_zahlungen prüfen sqlite_master, mode=ro).
**Implementierer:** Alle zugehörigen Tests grün (1053 passed, 1 skipped).
Code reference: src/belege/texte_de.py:161
Code reference: src/belege/web/app.js:326
**Adversary-Fazit:** Ausser der Schluessel-Grenze (F001) kein weiterer Bruch gefunden; die Aufheben-Sperre ist nur über Namen mit Umlauten, ß oder über 100 Zeichen auslösbar, bei deutschen Gegenparteien aber häufig.

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

Kein Sprachprofil konfiguriert (precondition_origins.default_lang); keine Tabelle angehängt.

## Verdict
**BROKEN**

F001 HIGH: Regel mit Umlaut-Namen oder Schlüssel über 100 Zeichen lässt sich nicht aufheben (404), AC-6 verletzt.

## Geprüfte Dateien

- sha256:c31f3436a1e65596a3f379e09d10ccb0934a5f49ea8a7971d4a37eb036210942  src/belege/dienst.py
- sha256:1ddbed970a885791b705d5780ed8d5c27fe2e163aacd5cbd59e82095ba559ca9  src/belege/texte_de.py
- sha256:7e25cb87eb685ddc09199ffefa50fdd9561314cc2d81944be597a79e97552ac5  src/belege/web/app.js
- sha256:3da67a6f7ea94e30da407a56f7c76501c38454d5be63973ceac74d116b3835b2  src/belege/zuordnung.py

## Prüfbasis

- base: 4ec974a193bd8785996a41d265f6b9f80264df76
- blob:2126a27e13778c8174f4459e88c851645163c52f  src/belege/dienst.py
- blob:f47a3e0b0f98c701826861d37c04a68347a7ebb8  src/belege/texte_de.py
- blob:40ca052c050d99230e87d156707b30a4d65bd37d  src/belege/web/app.js
- blob:1fcfffd2cee124555350c6f3f6c77594a123040e  src/belege/zuordnung.py
- fp:24c3902dd74bb8c75a77b84f57d661be19b8433c7932fae5b31b0895de73dd96  src/belege/dienst.py
- fp:99fa2076bb23837e541639e700840e758bcdac6e1f20e13b86113613939013eb  src/belege/texte_de.py
- fp:73c26f0c5dd760c21fb57e589c13a6cff39ff9db89f3056fb80c5356f6a2ead9  src/belege/web/app.js
- fp:abb133f5bf5b14ad3ad6c6e406c01fa98cb22c0d81f7854252b79e79242a8540  src/belege/zuordnung.py
