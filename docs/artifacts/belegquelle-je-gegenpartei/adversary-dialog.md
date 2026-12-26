# Adversary Dialog — belegquelle-je-gegenpartei
Spec: docs/specs/fast/belegquelle-je-gegenpartei.md
Datum: 2026-12-26 21:41

## Checkliste
- [x] **AC-1:** Given erfundene Paare, nach denen `rechnung@muster-hosting.example` die Quelle von „Muster Hosting GmbH“ ist, und keine Änderung des Betreibers / When die wirksame Quelle gelesen wird / Then enthält sie genau diese Adresse mit Art `gelernt`. — Beleg: 14 passed (AC-8 Wortlaut
- [x] **AC-2:** Given der Betreiber hat für „Muster Hosting GmbH“ `buchhaltung@muster-hosting.example` hinzugefügt und die gelernte Adresse entfernt / When die wirksame Quelle gelesen wird, auch nachdem ein weiteres Paar die gelernte Adresse bestätigt / Then enthält sie nur `buchhaltung@muster-hosting.example` mit Art `eigen`. — Beleg: 14 passed (AC-8 Wortlaut
- [x] **AC-3:** Given eine offene Zahlung an „Muster Hosting GmbH“ und ein Lieferant ohne bisheriges Paar / When `GET /api/aufgaben` abgerufen wird / Then trägt jede dieser Zahlungen `quellen` (beim Lieferanten ohne Paar leer), Zahlungen mit leerer Gegenpartei oder an einen Zahlungsdienst tragen kein Feld `quellen`. — Beleg: 14 passed (AC-8 Wortlaut
- [x] **AC-4:** Given eine offene Zahlung / When `POST …/quelle` mit `{"adresse": " Rechnung@Beispiel-Telefon.example ", "aktion": "hinzu"}` gesendet wird / Then antwortet der Dienst 200 mit `rechnung@beispiel-telefon.example` als `eigen` und die Tabelle `belegquelle` enthält den Schlüssel der Gegenpartei aus der Zahlung, nicht aus dem Körper. — Beleg: 14 passed (AC-8 Wortlaut
- [x] **AC-5:** Given Adressen wie `rechnung`, `@firma.example`, `a b@firma.example`, `x@firma.example) OR (y@z.example`, eine Adresse über 254 Zeichen oder eine unbekannte Aktion / When `POST …/quelle` gesendet wird / Then antwortet der Dienst 400 mit dem passenden Fehler und speichert nichts. — Beleg: 14 passed (AC-8 Wortlaut
- [x] **AC-6:** Given eine nicht offene Zahlung, die Abnahme-Instanz, eine vom Lauf gesperrte Datenbank oder schon zehn eigene Adressen / When `POST …/quelle` gesendet wird / Then antwortet der Dienst 404, 403 `nur-lesen`, 409 `lauf` beziehungsweise 400 `zu-viele` und speichert nichts. — Beleg: 14 passed (AC-8 Wortlaut
- [x] **AC-7:** Given der Betreiber hat für eine Gegenpartei eine Adresse hinzugefügt und eine gelernte entfernt / When `belege nachsuchen` für eine offene Zahlung dieser Gegenpartei außerhalb des 8-Tage-Fensters läuft / Then fragt das Fake-Postfach genau mit der neuen Adresse und nie mit der entfernten. — Beleg: 14 passed (AC-8 Wortlaut
- [x] **AC-8:** Given die Web-App mit einer erfundenen offenen Zahlung an „Muster Hosting GmbH“ mit gelernter Adresse / When der Betreiber die Zahlung wählt, eine Adresse hinzufügt und die gelernte entfernt / Then zeigt der Kasten „Woher kommt der Beleg?“ den Wortlaut der Spec, danach nur noch die neue Adresse mit Marke „von dir“, die Zahlung bleibt ausgewählt, und nach Neuladen ist der Stand derselbe. — Beleg: 14 passed (AC-8 Wortlaut
- [x] **AC-9:** Given eine ungültige Eingabe im Feld / When der Betreiber „Hinzufügen“ drückt / Then erscheint „Das ist keine vollständige E-Mail-Adresse.“ am Feld und die Liste bleibt unverändert. — Beleg: 14 passed (AC-8 Wortlaut
- [x] **AC-10:** Given eine offene Zahlung an einen Zahlungsdienst oder mit leerer Gegenpartei / When der Betreiber sie wählt / Then gibt es keinen Kasten „Woher kommt der Beleg?“. — Beleg: 14 passed (AC-8 Wortlaut
- [ ] **AC-11 (nachgelagert):** Given der ausgelieferte Stand auf dem Server / When der tägliche Lauf einmal durchläuft und die Web-App eine offene Zahlung zeigt / Then endet der Lauf mit Erfolgsstempel und der Kasten erscheint; das Ergebnis steht ohne Namen und Zahlen als Kommentar an #158. — NACHGELAGERT

## Dialog

### Runde 1
**Adversary:** Nachpruefung 444a26c: git diff 1523023 444a26c aendert nur app.js (+4/-5) und green-targeted.txt. Aenderung: Entfernen Klasse verweis (button type=button bleibt, Klick-Handler gleich), Hinzufuegen btn quiet ohne .knoepfe-Wrapper; Eingabetaste, quelleAendern, Texte, API unveraendert. CSS-Klassen .verweis und .btn.quiet existieren in app.css:62 und :69. Beweis fuer AC-8 bis AC-10 verlangt.
**Implementierer:** gezielter Lauf test_oberflaeche -k "158 or quelle": 14 passed (AC-8 Wortlaut/Hinzufuegen/Entfernen/Auswahl/Neuladen, AC-9 Fehler am Feld, AC-10 kein Kasten bei Zahlungsdienst/ohne Namen); green-targeted.txt: 1131 passed, 1 skipped. Screenshot adversary-screenshot.png zeigt Kasten mit Wortlaut, Marken gelernt/von dir, Entfernen als Verweis, Hinzufuegen leise, langer Adresse umbricht lesbar (Hinweis c erledigt).
Code reference: src/belege/web/app.js:601
Code reference: src/belege/web/app.js:610

### Runde 2
**Adversary:** Nebenwirkungen: dienst.py, nachsuche.py, cli.py, texte_de.py seit 1523023 unveraendert (diff nur app.js), daher gelten die Ergebnisse AC-1 bis AC-7 des ersten Protokolls (Gesamtlauf 2475 passed, 3 skipped) unveraendert. Entfernen als verweis: andere .verweis-Regeln sind auf .vorschlag/.schritt/.zoom begrenzt, kein Seiteneffekt. Hinzufuegen ohne .knoepfe: Klick- und Eingabetasten-Weg gleich (senden), Fehlermeldung m weiter zwischen Feld und Knopf. Keine Befunde.
**Implementierer:** siehe Diff und Testlauf oben.
Code reference: src/belege/dienst.py:825
Code reference: src/belege/eingang/nachsuche.py:70
Code reference: src/belege/cli.py:99
Code reference: src/belege/texte_de.py:182

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**VERIFIED**

Nur Darstellung der zwei Knoepfe geaendert; AC-1 bis AC-10 belegt, gezielte Tests gruen, AC-11 nachgelagert.

## Geprüfte Dateien

- sha256:0c1d0238563a4ff4f0f8d7ffc7c81736eaa1dd0ca2bcdc388821acb92ddb6dd2  src/belege/cli.py
- sha256:0e7b53e630909e8d9910011f1a764ae6cef359947e9dd67ad0274c5e60ef2a8a  src/belege/dienst.py
- sha256:eaba017320051af2d9707fdad461e9e5519d1b4fd003f48e1276a50d1f271640  src/belege/eingang/nachsuche.py
- sha256:5224c2ea0ba739971f04fd488396f9d3e4b60f3b1f79ab45d447d1131b8925a9  src/belege/texte_de.py
- sha256:efd6b25415d6f79cbb3e2196ae8feea4ea7a2240e56f435980bc3de22f90a8e1  src/belege/web/app.js

## Prüfbasis

- base: 96fabd47563e00d6a2c77c8b3a063cb078606f9c
- blob:9ae6f218b7aa45ab8e3384d08547aa3955151fdb  src/belege/cli.py
- blob:a235fee940e998e51f9c03c868dbab7ee213caf7  src/belege/dienst.py
- blob:6bbdcc83adee5e9bd5ea539f2210869944da865e  src/belege/eingang/nachsuche.py
- blob:efd4ccba7b0ea1b74339211ce8e5a2eca7908042  src/belege/texte_de.py
- blob:be28f31ee54edc57992c64a51f6413df44e192b4  src/belege/web/app.js
- fp:b77ab4e1a66ca04fdac7227692f53d90b9d35428560156d0dd53ea8fa4fc6c16  src/belege/cli.py
- fp:aa8908a7fef0cce09bb4b73aff804297dd6ab2b5946a9a8ac396afd492685617  src/belege/dienst.py
- fp:31ef465387f2bb6f2ffee002ad678cb313661f0670f540f6590c92cfcd6b00e0  src/belege/eingang/nachsuche.py
- fp:fb4f47c05f2797230cc539620ea1eaa2e21bb4026b84ca5f5113cccb4206f556  src/belege/texte_de.py
- fp:9a5ea71f5eb135501c0ec912d59f562f2a4073c44604581206d1c0f359042014  src/belege/web/app.js
