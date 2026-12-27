# Mini-Spec: Knöpfe des offenen Anhangs bleiben am Desktop sichtbar (#212)

Befund F001 aus der Gegenprüfung zu #202. PO-Wahl 27.12.2026: **Entwurf A „Knöpfe kleben unten“** (Issue-Kommentar „Entscheidung Entwurf“, Vorschau `docs/artifacts/knoepfe-glasleiste/`). Verworfen: B „Knöpfe oben“, C „Vorschläge eingeklappt“.

## Ziel

Am Desktop (Breite ab 900 px, Detail rollt in eigener Spalte, #202) steht die Knopfreihe des offenen Anhangs („Archivieren“ bzw. „Ohne Zahlung archivieren“ und „Weglassen“) immer im sichtbaren Bereich der Detailspalte, auch wenn „Gehört zu einer Zahlung?“ mehrere Zahlungen vorschlägt und künftig der Kasten „Hinweis an Claude“ (#215) direkt unter den Angaben steht.

## Scope

App-Code: nur `src/belege/web/app.css` (rund 5 Zeilen). Tests: `tests/test_oberflaeche.py` (UI-Test, Chromium und WebKit). Kein Markup, keine Logik, keine neuen Texte, keine Abhängigkeit. Nicht dabei: Kasten „Hinweis an Claude“ (#215), schmale Ansicht (Handy), Zahlungsdetail.

## Festlegungen

- Reihenfolge im Detail bleibt: Angaben → (ab #215 Hinweis an Claude) → Gehört zu einer Zahlung? → Meldung → Knopfreihe → Hinweissatz.
- `#anhang #entscheiden` und die Rückfrage `#anhang #frage`, die an derselben Stelle die Knöpfe ersetzt, bekommen in der Desktop-Regel `position: sticky; bottom: 0` innerhalb der rollenden Detailspalte, darüber die Glas-Optik der Navigationsleiste (halbdurchsichtige Fläche, Weichzeichner, `--glas-schatten`, runde Ecken, Innenabstand) und eine Ebene über dem Inhalt.
- Ist genug Platz, steht die Reihe wie heute direkt unter dem letzten Kasten; sie klebt erst, wenn der Inhalt länger ist als die Spalte.
- Tastenkürzel, Fokus und Bedienung unverändert.

## Acceptance Criteria

- **AC-1:** Given Desktop 1440×900, ein offener Anhang mit mehreren Zahlungsvorschlägen, sodass der Inhalt der Detailspalte länger als sichtbar ist / When das Detail angezeigt wird, ohne zu rollen / Then liegen „Ohne Zahlung archivieren“ und „Weglassen“ vollständig im sichtbaren Bereich der Detailspalte und oberhalb der Navigationsleiste, und ein Klick auf „Ohne Zahlung archivieren“ erreicht den Knopf (kein anderes Element liegt darüber).
- **AC-2:** Given dieselbe Lage / When die Detailspalte bis ganz nach unten gerollt wird / Then bleiben beide Knöpfe sichtbar und die letzte Vorschlagszeile samt „Zuordnen“ und der Hinweissatz sind erreichbar (nicht dauerhaft von der Knopfreihe verdeckt).
- **AC-3:** Given ein offener Anhang mit kurzem Inhalt (keine Vorschläge) / Then steht die Knopfreihe direkt unter dem letzten Inhalt wie bisher (kein Sprung an den unteren Rand), Knopf heißt „Archivieren“.
- **AC-4:** Given die Rückfrage „Wirklich archivieren?“ ist offen bei langem Inhalt / Then liegt sie mit „Ja, archivieren“ und „Abbrechen“ ebenso im sichtbaren Bereich der Detailspalte.

## Test Plan

- UI-Test `test_212_*` in `tests/test_oberflaeche.py` mit der Fixture `anhaenge_seite`, Daten wie #171/#167 (erfunden), zusätzliche passende Zahlungen, damit der Inhalt überläuft; Chromium und WebKit, 1440×900, hell.
- Prüft per Begrenzungsrahmen: Knöpfe innerhalb der Detailspalte und oberhalb der Navigationsleiste (AC-1, AC-4), nach Rollen bis unten weiterhin sichtbar und letzte Zeile erreichbar (AC-2), Knopfreihe ohne Vorschläge direkt unter dem letzten Inhalt (AC-3); Klick per `click()` ohne `force`.
- Zuerst rot gegen den heutigen Stand, dann grün; dazu die bestehenden Tests zu #171, #202 und #13.

## Definition of Done

- UI-Test rot → grün, betroffene Tests (#13, #171, #202) grün.
- Durchlauf in der lokal gestarteten Web-App mit erfundenen Daten, Bild hell als Nachweis im Issue.
- Ausgeliefert und auf dem Server eingeschaltet; Issue geschlossen.
