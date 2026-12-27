# Mini-Spec: Konto-Menü mit Version und „Was ist neu“ (#266)

## Ausgangslage
Oben rechts stehen heute „Tastenkürzel“ und „Abmelden“. Das Versionswort aus #236 (PR #258) steht nur im
Tastenkürzel-Blatt (`index.html` `#version` mit `#versionWort` und `version.zeile` im `<dialog id="hilfe">`, gesetzt von
`laufendesWort()` in `app.js`). Die Änderungsnotizen aus #238 (PR #272) erscheinen nur in der Karte unten, einmal je
Aktualisierung; `notizenSeit(texte, von, bis)` liefert sie als `{nummer, satz, punkte}`, neueste zuerst. PO-Wunsch
27.12.2026: „Abmelden“ zum Konto umfunktionieren und dort Version und Neuerungen hinterlegen.

Umsetzung beginnt erst, wenn #258 und #272 im Hauptstand sind; diese Spec baut auf deren Stand.

## Lösung (Variante A aus dem Entwurf im Issue: kleines Menü, Neuerungen im eigenen Fenster)
1. **Knopf „Konto“** ersetzt `#abmelden` an derselben Stelle (Personen-Symbol, Text „Konto“, Pfeil), sichtbar unter
   denselben Bedingungen wie heute „Abmelden“. Menü-Knopf nach WAI-ARIA Menu Button: `aria-haspopup="menu"`,
   `aria-expanded`, `aria-controls` auf das Menü.
2. **Menü** (`role="menu"`) unter dem Knopf, rechtsbündig: oben ein Kopf ohne Menüpunkt-Rolle mit „Version“, dem
   Versionswort (Akzentfarbe) und `version.zeile`; darunter die Menüpunkte (`role="menuitem"`) „Was ist neu ›“ und
   „Abmelden“. Liefert `laufendesWort()` kein Wort, entfällt der Kopf; die zwei Menüpunkte bleiben.
3. **Tastatur:** Enter, Leertaste oder Pfeil runter auf dem Knopf öffnen das Menü und setzen den Fokus auf den ersten
   Menüpunkt, Pfeil hoch auf den letzten; Pfeile wandern zwischen den Menüpunkten (umlaufend), Pos1/Ende springen an
   Anfang/Ende; Enter/Leertaste lösen aus; Esc schließt und gibt den Fokus an den Knopf zurück; Tab und ein Klick außerhalb
   schließen. Die übrigen Tastenkürzel der Seite (#57) greifen nicht, solange das Menü offen ist.
4. **„Abmelden“** ruft die bestehende Funktion `abmelden()` unverändert auf; ist die Seite beschäftigt, ist der Menüpunkt
   gesperrt wie heute der Knopf.
5. **„Was ist neu“** schließt das Menü und öffnet einen `<dialog>` wie das Tastenkürzel-Blatt: Titel „Was ist neu“, Knopf
   „Schließen“ mit Esc-Taste, Unterzeile „Neueste Version zuerst.“, darunter alle Notizen des eigenen Katalogs aus
   `notizenSeit(texte, 0, höchste)`: je Notiz der Satz fett, ihre Punkte als Liste; die höchste trägt die Marke
   „Diese Version“. Esc oder „Schließen“ schließen; der Fokus geht an den Konto-Knopf zurück. Der Merker
   `buha-notiz-gesehen` aus #238 bleibt unberührt.
6. **Tastenkürzel-Blatt:** Absatz `#version` fällt dort weg; `laufendesWort()` schreibt das Wort in den Menü-Kopf.
7. **Notizen:** `notiz.1.punkt.3` erhält den neuen Ort; dazu eine neue Notiz `notiz.<n>` (n = nächste freie Nummer beim
   Umsetzen) und ihr Eintrag in `tests/notizen_stand.json` (Pflicht aus #238 AC-2).
8. Alle sichtbaren Wörter stehen im Textkatalog; `app.js` enthält keinen Wortlaut.

### Sichtbare Texte (wörtlich)
- Neu: `konto.knopf` „Konto“, `konto.version` „Version“, `konto.neu` „Was ist neu“, `neu.liste.titel` „Was ist neu“,
  `neu.liste.zeile` „Neueste Version zuerst.“, `neu.liste.diese` „Diese Version“.
- Unverändert: „Abmelden“ (`aufgaben.abmelden`), „Schließen“ (`hilfe.zu`), `version.zeile` „So heißt die Version, die du
  gerade benutzt.“
- Geändert: `notiz.1.punkt.3` „Jede Version hat einen Namen aus zwei Wörtern; du findest ihn oben rechts unter „Konto“.“
- Neue Notiz: `notiz.<n>.satz` „Oben rechts gibt es jetzt das Konto-Menü.“,
  `notiz.<n>.punkt.1` „Dort stehen der Name deiner Version, „Was ist neu“ und „Abmelden“.“,
  `notiz.<n>.punkt.2` „„Was ist neu“ zeigt die Neuerungen aller Versionen, die neueste zuerst.“

## Acceptance Criteria
- **AC-1:** Given angemeldet auf der Aufgabenseite / When die Kopfzeile erscheint / Then steht oben rechts der Knopf „Konto“ mit `aria-haspopup="menu"` und `aria-expanded="false"`, und es gibt keinen eigenen Knopf „Abmelden“ mehr in der Kopfzeile.
- **AC-2:** Given eine laufende Fassung mit erfundenem Versionswort / When man „Konto“ anklickt / Then öffnet sich das Menü mit „Version“, dem Wort, „So heißt die Version, die du gerade benutzt.“, den Menüpunkten „Was ist neu“ und „Abmelden“ in dieser Reihenfolge, und `aria-expanded` ist `"true"`.
- **AC-3:** Given der Fokus liegt auf „Konto“ / When man Enter drückt, dann Pfeil runter, dann Esc / Then liegt der Fokus erst auf „Was ist neu“, dann auf „Abmelden“, danach ist das Menü zu und der Fokus wieder auf „Konto“; Leertaste öffnet ebenso, Pfeil hoch auf dem Knopf fokussiert „Abmelden“, Pfeil runter auf „Abmelden“ springt zu „Was ist neu“.
- **AC-4:** Given das Menü ist offen / When man außerhalb klickt oder Tab drückt / Then schließt es mit `aria-expanded="false"`, und ein Tastenkürzel wie `?` hat bei offenem Menü kein Blatt geöffnet.
- **AC-5:** Given das Menü ist offen / When man „Abmelden“ wählt (Klick oder Enter) / Then läuft dieselbe Abmeldung wie heute (Aufruf `/api/anmeldung/abmelden`, danach die Anmeldeseite).
- **AC-6:** Given ein Katalog mit drei erfundenen Notizen (eine davon mit zwei Punkten) / When man im Menü „Was ist neu“ wählt / Then öffnet ein Dialog mit Titel „Was ist neu“, „Neueste Version zuerst.“ und den drei Sätzen in absteigender Nummer, die Punkte unter ihrer Notiz, und nur die höchste trägt „Diese Version“.
- **AC-7:** Given der Dialog aus AC-6 ist offen / When man Esc drückt oder „Schließen“ anklickt / Then ist er zu, der Fokus liegt auf „Konto“, und `localStorage['buha-notiz-gesehen']` hat denselben Wert wie vor dem Öffnen.
- **AC-8:** Given `laufendesWort()` liefert kein Wort / When man das Menü öffnet / Then fehlt der Kopf mit „Version“, und „Was ist neu“ und „Abmelden“ sind da und bedienbar.
- **AC-9:** Given das Tastenkürzel-Blatt wird mit `?` geöffnet / When es erscheint / Then enthält es kein Versionswort und keine Zeile `version.zeile` mehr.
- **AC-10:** Given der Textkatalog nach der Änderung / When die Notiz-Prüfungen aus #238 laufen / Then sind die Notizen lückenlos, die neue Notiz hat Satz und zwei Punkte wie oben, `notiz.1.punkt.3` nennt „Konto“, und `tests/notizen_stand.json` endet mit dem neuen Stand und der neuen Nummer.

## Was darf sich nicht ändern
- Abmelden selbst (Endpunkt, Sitzung, Anmeldeseite danach), die Karte „Neue Version“ aus #236/#238 und ihr Merker.
- Tastenkürzel-Blatt bis auf den Versionsabsatz, alle Tastenkürzel außerhalb des offenen Menüs.
- Keine echten Belegdaten in Code, Tests, Doku oder Issues; Wörter und Notizen in Tests sind erfunden.

## Inline-Test (wird während Implementierung geschrieben)
- [ ] `tests/test_oberflaeche.py` (Browser, Chromium und WebKit): AC-1 bis AC-9, zuerst rot.
- [ ] `tests/test_notizen.py`: AC-10.

## Scope
- `src/belege/web/index.html`, `src/belege/web/app.js`, `src/belege/web/app.css`, `src/belege/texte_de.py`,
  `tests/notizen_stand.json`. Nicht: `dienst.py`, Anmeldung, Helfer (`sw.js`), Karte „Neue Version“.

## Definition of Done
- Gezielte Browser-Tests für AC-1 bis AC-10 grün in Chromium und WebKit, in der CI ebenfalls; App lokal gestartet und das
  Menü mit Maus und Tastatur durchgespielt, Belege im Issue (nur helle Bilder, erfundene Daten); PR gemergt, Issue zu.

## Test Plan
- `tests/test_oberflaeche.py` (neue Fälle für AC-1 bis AC-9, beide Browser) und `tests/test_notizen.py` (AC-10), dann die
  betroffenen Testdateien vollständig; Sichtprüfung im lokal gestarteten Dienst mit erfundenen Daten.

## Klarstellungen
- 27.12.2026, Absprache mit #237: Die Menü-Steuerung (Pfeile, Pos1/Ende, Öffnen mit Fokus auf ersten/letzten Punkt)
  berücksichtigt nur sichtbare Menüpunkte; Punkte mit `hidden` (auch in einem verborgenen Vorfahren) werden
  übersprungen. #237 setzt nach dem Merge unter den Versionskopf einen Block `#versionBlock` mit eigenem Menüpunkt;
  dessen Markup gehört nicht zu #266. Gezielter Test: ein verborgener Menüpunkt wird beim Wandern übersprungen.
- 27.12.2026, Auftrag des Leitstands (Rest aus #284, dort geschlossen): Das Menü erhält zwischen „Was ist neu“ und
  „Abmelden“ den Menüpunkt „Claude“ (Text aus dem vorhandenen `claude.titel`, kein neuer Wortlaut), nur mit Merkmal
  `data-oeffnet="claude"`; das Fenster `#claude` öffnet sich über den vorhandenen Auslöser aus #284 selbst, das Menü
  schließt dabei. Nach dem Schließen des Fensters liegt der Fokus auf „Konto“ (nicht auf dem verborgenen Menüpunkt).
  Reihenfolge der Menüpunkte damit: „Was ist neu“, „Claude“, „Abmelden“; AC-2/AC-3 gelten mit dieser Reihenfolge
  (Pfeil runter von „Was ist neu“ führt zu „Claude“, Pfeil hoch auf dem Knopf weiter zu „Abmelden“).
  Gezielter Test: Auswahl von „Claude“ im Menü öffnet das Fenster „Claude“; nach Esc liegt der Fokus auf „Konto“.
