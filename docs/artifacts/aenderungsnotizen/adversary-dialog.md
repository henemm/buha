# Adversary Dialog — aenderungsnotizen
Spec: docs/specs/fast/aenderungsnotizen.md
Datum: 2026-12-27 22:15

## Checkliste
- [x] **AC-1:** Given der Textkatalog / When die Notizen geprüft werden / Then sind die Nummern lückenlos ab 1, jede Notiz hat einen nicht leeren `satz`, ihre Punkte sind lückenlos ab 1, und es gibt keinen anderen Schlüssel unter `notiz.<Zahl>.`. — Beleg: der #238-Code in app.js (notizenSeit, merker, neuerungenSetzen, mehrKnopf) ist unveraendert
- [x] **AC-2:** Given `tests/notizen_stand.json` / When `test_jede_app_version_hat_eine_notiz` läuft / Then ist der letzte Schlüssel `STAND_DER_APP`, die Nummern steigen streng und die letzte ist die höchste Notiz; die Prüfung meldet für fehlenden Stand, nicht steigende Nummer und falsche letzte Nummer je genau eine Meldung mit „Notiz“, dem einzutragenden Eintrag und `tests/notizen_stand.json` (erfundene Stände, Fälle wie Paula). — Beleg: der #238-Code in app.js (notizenSeit, merker, neuerungenSetzen, mehrKnopf) ist unveraendert
- [x] **AC-3:** Given eine laufende Fassung mit Notiz 1, Merker 1, und eine neue Fassung mit Notiz 2 (Satz und zwei Punkte, erfunden) wartet / When die Karte erscheint / Then zeigt sie „Neue Version verfügbar“, den Satz mit dem Wort der neuen Fassung und den Satz von Notiz 2 (aus dem Vorrat der wartenden Fassung, nicht den der laufenden), „Mehr erfahren“, „Später“, „Aktualisieren“. — Beleg: der #238-Code in app.js (notizenSeit, merker, neuerungenSetzen, mehrKnopf) ist unveraendert
- [x] **AC-4:** Given die Karte aus AC-3 / When man „Mehr erfahren“ tippt und danach „Weniger“ / Then stehen die zwei Punkte in der Karte und der Knopf heißt „Weniger“ mit `aria-expanded="true"`; danach sind die Punkte verborgen und er heißt wieder „Mehr erfahren“ mit `aria-expanded="false"`. — Beleg: der #238-Code in app.js (notizenSeit, merker, neuerungenSetzen, mehrKnopf) ist unveraendert
- [x] **AC-5:** Given Merker 1 und eine wartende Fassung mit den Notizen 2 bis 7 (erfunden) / When die Karte erscheint / Then steht „6 Aktualisierungen auf einmal:“, darunter die Sätze der Notizen 7, 6, 5, 4 in dieser Reihenfolge und „und 2 weitere.“; „Mehr erfahren“ zeigt alle sechs Notizen mit Satz und Punkten. — Beleg: der #238-Code in app.js (notizenSeit, merker, neuerungenSetzen, mehrKnopf) ist unveraendert
- [x] **AC-6:** Given eine wartende Fassung ohne Notiz über dem Merker, oder deren Vorrat liefert keine Texte / When die Karte erscheint / Then steht als Neuerung „Kleine Fehlerbehebungen und Verbesserungen.“ und es gibt keinen Knopf „Mehr erfahren“. — Beleg: der #238-Code in app.js (notizenSeit, merker, neuerungenSetzen, mehrKnopf) ist unveraendert
- [x] **AC-7:** Given die Karte aus AC-3 / When man „Aktualisieren“ tippt / Then lädt die Seite genau einmal neu, der Merker ist 2, und nach dem Neuladen erscheint keine Karte „Aktualisiert“. — Beleg: der #238-Code in app.js (notizenSeit, merker, neuerungenSetzen, mehrKnopf) ist unveraendert
- [x] **AC-8:** Given Merker 1 und die Seite startet mit einer Fassung mit höchster Notiz 3 (ohne vorherigen Tipp) / When die Seite geladen ist / Then zeigt die Karte unten „Aktualisiert“, „Du benutzt jetzt ‹Wort›.“, „2 Aktualisierungen auf einmal:“ mit den Sätzen der Notizen 3 und 2 und „OK“; der Merker ist 3; nach „OK“ ist die Karte weg, und nach erneutem Laden erscheint sie nicht wieder. — Beleg: der #238-Code in app.js (notizenSeit, merker, neuerungenSetzen, mehrKnopf) ist unveraendert
- [x] **AC-9:** Given kein Merker auf dem Gerät und die laufende Fassung hat höchste Notiz 1 / When die Seite geladen ist / Then erscheint einmal „Aktualisiert“ mit dem Satz von Notiz 1 und „Mehr erfahren“ (drei Punkte); danach ist der Merker 1. — Beleg: der #238-Code in app.js (notizenSeit, merker, neuerungenSetzen, mehrKnopf) ist unveraendert
- [x] **AC-10:** Given die Karten aus AC-3 und AC-8 in hell und dunkel / When ihre Texte geprüft werden / Then hat jede Schrift auf der Karte mindestens 4,5 : 1 Kontrast, die Karte bleibt unten mittig über dem Inhalt wie in #27 AC-12, und `app.js` enthält keinen der neuen Wortlaute. — Beleg: der #238-Code in app.js (notizenSeit, merker, neuerungenSetzen, mehrKnopf) ist unveraendert
- [x] **AC-11:** Given ein erfundener Katalog mit den Notizen 1 bis 3 (Notiz 2 ohne Punkte) / When `notizenSeit(texte, 0, 3)` und `notizenSeit(texte, 1, 2)` laufen / Then liefert die erste die Notizen 3, 2, 1 mit Satz und Punkten in dieser Reihenfolge (Notiz 2 mit leerer Punkteliste), die zweite nur Notiz 2. — Beleg: der #238-Code in app.js (notizenSeit, merker, neuerungenSetzen, mehrKnopf) ist unveraendert
- [ ] **AC-12 (nachgelagert):** Given der ausgelieferte Stand auf dem Server / When der Dienst `/api/texte/de` liefert / Then enthält er `notiz.1.satz` und der Stand steht in `tests/notizen_stand.json` als letzter Eintrag (Beleg per `workflow.py nachweis`). — NACHGELAGERT

## Dialog

### Runde 1
**Adversary:** Hat Merge 1a01756 etwas von #238 verloren oder #260/#252 beschaedigt? Beweis verlangt.
**Implementierer:** `git diff 191d4fb HEAD -- src/` zeigt nur texte_de.py (+13, Notizen-Abschnitt notiz.mehr bis notiz.1.punkt.3), app.js, app.css, index.html; 11 geloeschte Zeilen sind alle die helferWort->helferFrage-Umstellung bzw. #238-Umbau, keine #260/#252-Zeilen. #260-Aenderungen (cli.py, dienst.py, vorlage.py, texte_de +1) stehen im Diff gegen 191d4fb nicht. Anzeige: notizenSeit, merker, neuerungenSetzen, mehrKnopf in app.js.
Code reference: src/belege/texte_de.py:16
Code reference: src/belege/web/app.js:1802
**Adversary:** tests/notizen_stand.json: passt der Schluessel, und wie entsteht er nach Squash?
**Implementierer:** STAND_DER_APP = Hash ueber Dateinamen+Inhalt von web/ und json(TEXTE), ohne Zeit/Pfad (dienst.py _stand_der_app). Aktuell eb3067d2a7724831 = Eintrag in der Datei. test_notizen.py: 5 passed. origin/main steht weiter auf 191d4fb; ein Squash liefert denselben Baum wie HEAD, also denselben Hash. Vorbehalt: zieht main noch einmal web/ oder TEXTE, ist der Schluessel neu zu berechnen (Test meldet es).
Code reference: tests/notizen_stand.json:2
Code reference: src/belege/dienst.py:70
**Adversary:** Wortlaute in tests/test_dienst.py vollstaendig?
**Implementierer:** test_ac3 (Z.216-229) enthaelt **WORTLAUTE_219, **WORTLAUTE_251, **WORTLAUTE_252, **WORTLAUTE_260 je einmal und 12 notiz-Schluessel (8 Karten, 1 satz, 3 punkte) wie in der Spec; Diff gegen main nur diese +9 Zeilen. pytest tests/test_dienst.py -k "wortlaut or texte or notiz": 21 passed, Gleichheit gegen texte_de.TEXTE.
Code reference: tests/test_dienst.py:221

### Runde 2
**Adversary:** Haben sich die browsergeprueften ACs (3-10) durch den Merge geaendert? Beweis verlangt, da kein Browserlauf erlaubt ist.
**Implementierer:** `git diff 931e32f HEAD -- src/belege/web src/belege/texte_de.py` (931e32f = #238-Stand vor dem Merge) zeigt nur texte_de.py +1 und app.js 1 Zeile, beides die #260-Aenderung aus 191d4fb; der #238-Code in app.js (notizenSeit, merker, neuerungenSetzen, mehrKnopf) ist unveraendert, damit gilt das Browser-Ergebnis der Runde 3 des alten Dialogs fort. AC-1/AC-2/AC-11 per test_notizen.py (5 passed), AC-12 per Katalogtest und Stand eb3067d2a7724831 als letzter Eintrag.
Code reference: src/belege/web/app.js:1822

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

Keine Tabelle angehaengt: kein Sprachprofil konfiguriert (`precondition_origins.default_lang`). Der Auftrag prueft nur den Merge-Abgleich, keine neuen Schreibstellen.

## Verdict
**VERIFIED**

Merge ohne Verlust, src-Diff gegen 191d4fb ist genau die #238-Aenderung, Stand-Schluessel passt (eb3067d2a7724831), Wortlaute vollstaendig ohne Doppel. test_notizen 5 passed, test_dienst-Auswahl 21 passed. Browser-/Volllauf bewusst nicht gelaufen (Hauptsitzung).

## Geprüfte Dateien

- sha256:bd7855f503ca5c089f7e3ccbaee77af680df5b1686d8ba7ee46e0dcca336e89f  src/belege/dienst.py
- sha256:cd067e03c3784214cc87e894b33fd22e7b331a5f8e6cb65d020b86ddde300161  src/belege/texte_de.py
- sha256:b2ae73329bf0fd7283438964d469fe6d230813f68a54da1fccae700d3d85de8e  src/belege/web/app.js
- sha256:5e7c5af611e37b1698e2999161da6e186b6a0af918e25eb31da49d99c1afbe64  tests/notizen_stand.json
- sha256:f25e75e9ca1db838cae274bed4170942ca5c260df6984ffe23b93c7a604c81f1  tests/test_dienst.py

## Prüfbasis

- base: 191d4fb20e0d1231b62db1754a4ad8b1108801df
- blob:291d845dbef232c517cb5b40c7ba3fddcc802230  src/belege/dienst.py
- blob:144c5e5935dcd122a3c64f340405ab9d6d1bc680  src/belege/texte_de.py
- blob:cdb344564e808334e7e13fb404749c3435c99843  src/belege/web/app.js
- blob:aadfabe98b8ca9e8a0db3c7632e47d49c08c3c7d  tests/notizen_stand.json
- blob:c2dfed62d364c9a81a35d479888e8995a6be7470  tests/test_dienst.py
- fp:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  src/belege/dienst.py
- fp:7043265c8d7d1b9e9eb8a962d889bfb8413802dd6cb5f3ae490f8dc486012537  src/belege/texte_de.py
- fp:5f9af734158cf2b00980c8005dec7e1efbfa835bc5c18c5898898d5347aba3e9  src/belege/web/app.js
- fp:4dce16ea956158a234094fc83c83c1899dc49b6ff61ec81642863b6c6d63b5be  tests/notizen_stand.json
- fp:3d04cc934cbc2b1bc49b8084553cc1b53915d5b4c9dbf7ab4217e042f3519009  tests/test_dienst.py
