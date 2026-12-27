# Mini-Spec: Aufgabenseite am Desktop neu ordnen (#202)

Grundlage: gewählter Entwurf A, Issue-Kommentar https://github.com/henemm/buha/issues/202#issuecomment-8113311043
(verworfen: B, eine Liste mit Sprungmarken). ADR-0004 (Desktop zuerst) und die Gestaltungslinie aus #165 gelten.

## Scope

Betroffen: `src/belege/web/index.html` (Abschnitt `#anhaenge`), `src/belege/web/app.js`
(`anhaengeZeigen`, `zahlungZeigen`, `anhangZeigen`, Tastatur), `src/belege/web/app.css`
(`.belege`-Raster, `.zkopf`/`.monat`), `src/belege/texte_de.py`. Tests: `tests/test_oberflaeche.py`.

- **Reiter:** Über der Liste klebt eine Reiterleiste (`role="tablist"`, je Reiter `role="tab"`,
  `aria-selected`, `aria-controls`) mit „Anhänge <Zahl>“ und „Zahlungen <Zahl>“. Der Zähler ist klein.
  - Reiter „Anhänge“ zeigt: offene Anhänge, darunter „Weggelassen“.
  - Reiter „Zahlungen“ zeigt: Zahlungen ohne Beleg, Buchungen, Gebucht, Regeln/DATEV-Zeile.
  - Zähler: Anhänge = Zahl offener Anhänge; Zahlungen = Zahl offener Zahlungen ohne Beleg.
  - Beim Öffnen ist „Anhänge“ gewählt, wenn es offene Anhänge gibt, sonst „Zahlungen“.
- **Rollflächen:** Liste und Detail rollen am Desktop (Breite ≥ Umbruch des Rasters) je für sich,
  Höhe bis zur Oberkante der Glas-Leiste (`--ueber-leiste`); die Seite selbst rollt nicht mehr.
  Am schmalen Bildschirm bleibt der heutige Wechsel Liste ↔ Detail mit „Zurück“.
- **Einleitung** steht über die ganze Breite oberhalb von Liste und Detail.
- **Abschnittsköpfe** (`.zkopf`, `.monat`) einheitlich in normaler Schrift, keine Großbuchstaben, Zähler klein.
- **Keine Doppel im Detail:** Anhang ohne Zeile „Betreff“ in den Angaben (steht in der Unterzeile);
  Zahlung ohne „Empfänger/Auftraggeber“ und ohne „Bezahlt am“ in den Angaben (stehen in Titel und Unterzeile).
- **Tastatur:** Tab bzw. Umschalt+Tab wechselt den Reiter, solange der Fokus nicht in einem Eingabefeld,
  Auswahlfeld oder Textbereich liegt (dort bleibt Tab normales Weiterspringen). ↑ ↓ bewegen in der Liste des
  gewählten Reiters; alle übrigen Kürzel (Enter, A, W, ?, Esc) wirken wie bisher. ← → auf der fokussierten
  Reiterleiste wechseln ebenfalls (ARIA-Muster).

### Neue sichtbare Texte (wörtlich)
- `aufgaben.einleitung`: „Hier steht alles, was deine Entscheidung braucht: Anhänge, die das Programm nicht sicher als Beleg erkannt hat, und Zahlungen ohne Beleg.“
- Reiter: „Anhänge“, „Zahlungen“
- `liste.hinweis`: „Mit ↑ ↓ durch die Liste, ? zeigt alle Kürzel, Tab wechselt zwischen Anhängen und Zahlungen.“

## Acceptance Criteria
- **AC-1:** Given 1440×900, viele erfundene offene Anhänge und Zahlungen ohne Beleg / When die Aufgabenseite öffnet und der Nutzer auf den Reiter „Zahlungen“ klickt / Then ist die erste Zahlungszeile im sichtbaren Bereich, ohne dass die Seite oder die Liste gerollt wurde.
- **AC-2:** Given 1440×900 und eine lange Anhangsliste / When die letzte Anhangzeile gewählt wird / Then sind gewählte Zeile und Detail (Titel und Knopf „Archivieren“) gleichzeitig im sichtbaren Bereich und nicht von der Glas-Leiste verdeckt.
- **AC-3:** Given die Aufgabenseite mit beiden Aufgabenarten / When der Nutzer Tab drückt (Fokus nicht in einem Eingabefeld) / Then wechselt der gewählte Reiter, ↑ ↓ wählen danach Zeilen nur dieses Reiters und das Detail zeigt die gewählte Zeile.
- **AC-4:** Given der Fokus liegt im Textfeld „anderer Grund“ einer Zahlung / When der Nutzer Tab drückt / Then bleibt der Reiter unverändert und der Fokus springt normal weiter.
- **AC-5:** Given die Reiterleiste / When sie gezeigt wird / Then hat sie role=tablist, die Reiter tragen die Zähler offener Anhänge bzw. offener Zahlungen, und der gewählte Reiter hat aria-selected=true.
- **AC-6:** Given Weggelassene, Buchungen, Gebucht und eine Regel-Zeile / When der jeweilige Reiter gewählt ist / Then erscheinen Weggelassene nur unter „Anhänge“ und Buchungen, Gebucht und Regeln nur unter „Zahlungen“.
- **AC-7:** Given die Aufgabenseite / When sie gezeigt wird / Then stehen Einleitung und Listenhinweis im neuen Wortlaut, und alle Abschnittsköpfe haben text-transform none mit gleicher Schriftgröße.
- **AC-8:** Given ein Anhang bzw. eine Zahlung im Detail / When das Detail gezeigt wird / Then fehlen in den Angaben die Zeilen „Betreff“ (Anhang) bzw. „Empfänger/Auftraggeber“ und „Bezahlt am“ (Zahlung), während Unterzeile bzw. Titel diese Angaben weiter zeigen.
- **AC-9:** Given ein schmaler Bildschirm (390×844) / When eine Zeile gewählt und „Zurück“ gedrückt wird / Then funktioniert der Wechsel Liste ↔ Detail wie bisher, mit Reitern über der Liste.
- **AC-10:** Given nur Zahlungen und keine offenen Anhänge / When die Seite öffnet / Then ist der Reiter „Zahlungen“ gewählt.

## Was darf sich nicht ändern
- Archivieren, Weglassen, Beleg nachreichen, Grund ohne Beleg, Regeln: Verhalten und Serveraufrufe unverändert.
- Alle bisherigen Tastenkürzel außer Tab in der Liste.
- Mobile Darstellung bis auf die Reiter; andere Seiten (Belege, Prüfen, Recherche).
- Dunkle Darstellung folgt denselben Farbvariablen.

## Test Plan

Automatisiert mit Playwright:
1. Fixture mit `viele_anhaenge(n)` und `zahlungen_beispiel`, 1440×900, hell: AC-1, AC-2, AC-5, AC-6, AC-7, AC-8, AC-10.
2. Tastatur-Durchlauf: AC-3, AC-4.
3. 390×844: AC-9.
4. Durchlauf mit hellen Bildschirmfotos unter `docs/artifacts/aufgabenseite-desktop/`.

## Definition of Done
- AC-1 bis AC-10 durch UI-Tests in `tests/test_oberflaeche.py` belegt, vorher rot, dann grün.
- Bestehende Oberflächentests grün.
- Durchlauf in der echten App mit hellen Bildschirmfotos (erfundene Daten) im Issue.

## Inline-Test (wird während Implementierung geschrieben)
- [ ] Reiter, Rollflächen, Tastatur und Texte gemäß AC-1 bis AC-10 in `tests/test_oberflaeche.py`
