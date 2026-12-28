# Mini-Spec: Auf Neueres prüfen bei offenem Text (#326)

Issue: #326 (Epic #234). Fast Track, Gestaltung nach Bedienkonzept (BED-09, PWA-04, BED-02) im Intake-Kommentar entschieden.

## Problem

`wartet()` in `src/belege/web/app.js` liefert seit #241 `null`, solange ein sichtbares Eingabefeld ungespeicherten Text hält
(`eingabeOffen()`). `helferPruefen()` und `versionBlock()` (#237) nutzen dieselbe Funktion; deshalb meldet „Auf Neueres prüfen“
bei offenem Text „Aktuell: Es gibt keine neuere Version.“, obwohl eine Fassung wartet.

## Umsetzung

- `app.js`: neue Funktion `bereit()` = bisheriges `wartet()` ohne die Bedingung `!eingabeOffen()`;
  `wartet()` = `eingabeOffen() ? null : bereit()`. Karte #neu, `uebernehmen()` und das Neuladen bleiben bei `wartet()` (PWA-04).
- `helferPruefen()`: `if (bereit()) return ''` statt `wartet()`.
- `versionBlock()`: `da = pruefung ? null : bereit()`; bei `da && eingabeOffen()` Statuszeile `T['version.erst_speichern']`,
  Menüpunkt „Aktualisieren“ (`neu.laden`) mit Klasse `wartet`, aber `aria-disabled="true"`. Ohne offenen Text wie bisher
  („Neue Version verfügbar: ‹Wort›“, Menüpunkt frei).
- `src/belege/texte_de.py`: Schlüssel `version.erst_speichern` = „Neue Version verfügbar – erst speichern, dann aktualisieren“;
  Änderungsnotiz mit der nächsten freien Nummer (Pflicht aus #238, heute 6; parallel laufende Tickets #316–#318 können sie belegen,
  dann die nächste) samt Eintrag in `tests/notizen_stand.json`.
- Neuer sichtbarer Text, wörtlich: „Neue Version verfügbar – erst speichern, dann aktualisieren“ und der Satz der Änderungsnotiz
  „Im Konto-Menü siehst du eine neue Version jetzt auch, während du noch schreibst.“

## Scope

| Datei | Änderung |
|---|---|
| `src/belege/web/app.js` | `bereit()` neben `wartet()`; `helferPruefen()` und `versionBlock()` werten die wartende Fassung ohne Eingabe-Sperre aus, Menüpunkt bei offenem Text gesperrt |
| `src/belege/texte_de.py` | Schlüssel `version.erst_speichern`, eine Änderungsnotiz |
| `tests/notizen_stand.json` | Eintrag der neuen Notiz |

Rund 15 Zeilen App-Code. Tests: `tests/test_oberflaeche.py`; nur erfundene Eingaben. Nicht dabei: Karte #neu, Rückfrage beim Aktualisieren (verworfen, BED-06).

## Acceptance Criteria

- **AC-1:** Given eine neue Fassung wartet und ein sichtbares Textfeld enthält ungespeicherten Text („Entwurf“) / When der Nutzer im Konto-Menü auf „Auf Neueres prüfen“ tippt / Then steht in der Statuszeile „Neue Version verfügbar – erst speichern, dann aktualisieren“ und nie „Aktuell: Es gibt keine neuere Version.“
- **AC-2:** Given dieselbe Lage (Fassung wartet, Text offen) / When das Konto-Menü geöffnet wird / Then zeigt der Menüpunkt „Aktualisieren“ mit Hervorhebung, ist aber gesperrt (aria-disabled="true"); ein Tipp darauf lädt die Seite nicht neu und der Text „Entwurf“ bleibt erhalten.
- **AC-3:** Given die Fassung wartet und das Textfeld wurde geleert (oder gespeichert) / When das Konto-Menü erneut geöffnet wird / Then steht dort „Neue Version verfügbar: ‹Wort›“ und „Aktualisieren“ ist frei und lädt die neue Fassung wie bisher.
- **AC-4:** Given eine Fassung wartet und Text ist offen / When der Nutzer weitertippt / Then erscheint die Karte „Neue Version verfügbar“ unten weiterhin nicht (Verhalten aus #241 unverändert).
- **AC-5:** Given der neue Text und die Änderungsnotiz / When die Text-Prüfungen laufen / Then stehen beide im Katalog `texte_de.py` und nicht in `app.js`, und die Notiz ist in `tests/notizen_stand.json` eingetragen.

## Was darf sich nicht ändern

- Karte #neu und automatisches Neuladen warten weiter, solange Text offen ist (#241, PWA-04); Suchfelder zählen weiter nicht.
- Alle Tests `test_237_*` und `test_241_*` bleiben grün; ohne offenen Text verhält sich das Konto-Menü wie bisher.
- Sperre nach dem Tipp auf „Aktualisieren“ bis zum Neuladen (`gewollt`, #237 AC-10) bleibt.

## Test Plan

- `tests/test_oberflaeche.py` (Playwright, Fixture `versionen` bzw. `helfer_dienst` wie `test_237_*`): Fassung wartet, Textfeld mit „Entwurf“, Menü öffnen, „Auf Neueres prüfen“ → neuer Satz, nie „Aktuell“ (AC-1); Menüpunkt „Aktualisieren“ mit `aria-disabled="true"`, Tipp lädt nicht neu, Feld behält „Entwurf“ (AC-2); Feld leeren, Menü neu öffnen → „Neue Version verfügbar: ‹Wort›“, Menüpunkt frei (AC-3).
- AC-4 über den bestehenden `test_241_karte_nicht_ueber_ungespeicherten_eingaben`, AC-5 über `test_237_ac12_texte_im_katalog_und_nicht_in_app_js` und `tests/test_notizen.py`.
- Zuerst rot, dann grün; danach `test_237_*`, `test_241_*` und `tests/test_notizen.py` vollständig.

## Definition of Done

- Alle AC durch Tests belegt, betroffene Tests grün.
- Ablauf in BuHa im Browser selbst durchgespielt (ADR-0005), nur mit erfundenen Eingaben.
- Zusammengeführt und auf dem Server ausgeliefert (docs/betrieb.md), Dienst antwortet.

## Manuelle Test-Schritte

Entfallen (Regel: keine manuellen Tests); stattdessen Browser-Tests und ein Durchlauf in der lokal gestarteten App.

## Inline-Test (wird während Implementierung geschrieben)

- [ ] `tests/test_oberflaeche.py` neben `test_237_*` / `test_241_*`: AC-1 und AC-2 (Prüfen bei offenem Text: neuer Satz, Menüpunkt gesperrt, kein Neuladen, Text erhalten)
- [ ] AC-3: nach Leeren des Felds und erneutem Öffnen „Neue Version verfügbar: ‹Wort›“ und „Aktualisieren“ frei
- [ ] AC-4 über den bestehenden `test_241_karte_nicht_ueber_ungespeicherten_eingaben`; AC-5 über die bestehenden Katalog- und Notiz-Tests
