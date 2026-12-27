# Adversary Dialog — claude-zugaenge
Spec: docs/specs/fast/claude-zugaenge.md
Datum: 2026-12-27 22:31

## Checkliste
- [x] **AC-1:** Given zwei Familien (eine mit rotiertem Refresh-Token, eine widerrufen) und eine dritte mit abgelaufenem Refresh / When `Oauth.verbindungen()` läuft / Then genau die erste erscheint, mit `seit` = erste Ausstellung und `zuletzt` = letzte Access-Ausstellung (feste Uhr im Test). — Beleg: HAVING SUM(refresh, nicht widerrufen
- [x] **AC-2:** Given eine laufende Verbindung / When `Oauth.trennen(kennung)` / Then `True`, alle Tokens der Familie sind widerrufen, ihr Access-Token öffnet `/mcp` nicht mehr (401), ein Refresh mit ihrem Refresh-Token scheitert mit `invalid_grant`; eine andere Familie bleibt gültig. Ein zweites `trennen` derselben Kennung liefert `False`. — Beleg: zweites Trennen 404
- [x] **AC-3:** Given keine Sitzung / When `GET /api/claude` oder `POST /api/claude/{kennung}/trennen` / Then 401; POST mit fremder Herkunft 403; unbekannte oder schon getrennte Kennung 404; mit Sitzung liefert GET die Liste ohne Token-Hashes und `adresse` = eingestellte Basis + `/mcp`. — Beleg: GET ohne Sitzung 401; POST ohne Origin 403
- [x] **AC-4:** Given eine angemeldete Web-App mit einer erfundenen Verbindung / When der Nutzer im Konto-Menü „Claude“ wählt / Then öffnet sich das Fenster „Claude“ mit „Verbunden am …“, „Zuletzt genutzt am …“, „Trennen“, den fünf Schritten und der Adresse; Esc schließt es und der Fokus steht wieder auf dem Konto-Knopf bzw. dem Menüeintrag. — Beleg: ac4 (Fenster, Esc, Fokus zurueck
- [x] **AC-5:** Given das offene Fenster / When der Nutzer „Trennen“ wählt / Then erscheint die Rückfrage mit dem Wortlaut `claude.frage` und dem Datum, Fokus auf „Abbrechen“; „Abbrechen“ lässt die Verbindung bestehen; „Trennen“ entfernt die Karte, und ohne weitere Verbindung steht „Noch keine Verbindung.“. — Beleg: ac5 (Rueckfrage mit claude.frage
- [x] **AC-6:** Given das offene Fenster / When der Nutzer „Kopieren“ wählt / Then steht die Adresse in der Zwischenablage und „Kopiert.“ wird angesagt (`aria-live`). — Beleg: ac6 (Zwischenablage, aria-live)
- [x] **AC-7:** Given die Zustimmungsseite / Then der Fuß lautet wie `zustimmung.fuss` (neu). — Beleg: zustimmung.fuss geprueft von test_284_ac7
- [x] **AC-8:** Given das offene Fenster mit Rückfrage, hell und dunkel / Then sind alle Knöpfe mindestens 44 px hoch, jeder Knopf hat einen zugänglichen Namen, und ist die axe-Prüfung aus #287 im Hauptstand, besteht das Fenster sie. — Beleg: ac8 44 px und Namen hell/dunkel gruen

## Dialog

### Runde 1
**Adversary:** AC-1/AC-2: Beweis, dass nur Familien mit laufendem Refresh erscheinen und Trennen genau eine Familie trifft; was bei Familie ohne Access (zuletzt NULL)?
**Implementierer:** SQL in _laufende gruppiert je Familie, HAVING SUM(refresh, nicht widerrufen, ablauf>=jetzt)>0; trennen prueft Mitgliedschaft und ruft _familie_widerrufen(familie) (WHERE familie=?). _paar legt immer Access+Refresh an, zuletzt ist nie NULL.
Eigener Probelauf: tests test_284_ac1_*, test_284_ac2_* gruen (22 passed, 4 skipped = nur axe, laut Spec Klarstellung AC-8 erlaubt). Lokaler Dienst: zwei Familien, Trennen von a*32 liefert 200, zweites Trennen 404, b*32 bleibt in der Liste.
Code reference: src/belege/oauth.py:164
Code reference: src/belege/oauth.py:177

**Adversary:** AC-3 und Sicherheit: Routen ohne Sitzung, Herkunft, Hashes, adresse aus Host/XFF, Kennungsmuster.
**Implementierer:** Eigener Probelauf gegen den Dienst aus dem Worktree (PYTHONPATH=src): GET ohne Sitzung 401; POST ohne Origin 403; POST mit Origin http://evil 403; POST ohne Sitzung mit Origin 401; mit Sitzung unbekannt/getrennt 404 {"fehler":"unbekannt"}; GET mit X-Forwarded-Host/Proto/Forwarded liefert adresse http://127.0.0.1:8437/mcp (aus Einstellung); Antwort enthaelt nur kennung/seit/zuletzt, keine Hashes; Cache-Control no-store. Grossbuchstaben-Kennung trifft die Route nicht (aiohttp-404 als Text, nicht JSON) - nur kosmetisch, Oberflaeche sendet nur Kennungen aus der Liste.
Code reference: src/belege/dienst.py:298
Code reference: src/belege/dienst.py:1951

### Runde 2
**Adversary:** AC-4 bis AC-8 und Texte: Beweis aus Oberflaeche, nicht nur aus Code. Fokus, Rueckfrage, Kopieren, 44 px, hell/dunkel, Zustimmungsfuss.
**Implementierer:** tests/test_claude_fenster.py laeuft in Chromium und WebKit (Browserstarts chromium=1 webkit=1): ac4 (Fenster, Esc, Fokus zurueck an data-oeffnet-Ausloeser, gem. Klarstellung), ac5 (Rueckfrage mit claude.frage und Datum, Fokus Abbrechen, Abbrechen erhaelt, Trennen entfernt, leere Liste), ac5-Fehlerfall, ac6 (Zwischenablage, aria-live) plus Fehlerfall, ac8 44 px und Namen hell/dunkel gruen. Axe-Tests (4) uebersprungen, Modul nicht installiert, laut Klarstellung zulaessig. app.js: Fokus nach Abbrechen/Trennen gesetzt (app.js claudeFrage), Kuerzel gesperrt bei offenem Fenster. texte_de enthaelt alle Schluessel wortgleich zur Spec; zustimmung.fuss geprueft von test_284_ac7. Regression: Datum mit Europe/Berlin (BERLIN), Menueeintrag bewusst nicht Teil (Klarstellung).
Code reference: src/belege/web/app.js:1876
Code reference: src/belege/texte_de.py:417

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

Kein Sprachprofil konfiguriert (`precondition_origins.default_lang`); keine Tabelle angehaengt. Neue Felder: keine (kein Schemawechsel); oauth_token.widerrufen wird nur durch bestehendes _familie_widerrufen geschrieben.

## Verdict
**VERIFIED**

Alle 8 AC belegt (22 passed, 4 axe uebersprungen laut Spec). Befund LOW F001 (Spec-Klarstellung): nicht passende Kennung liefert aiohttp-Text-404 statt JSON; axe nicht installiert, Kontrast des Warnknopfs ungeprueft.
Finding F001: Severity LOW, spec_violation(Klarstellung noetig), Code reference: src/belege/dienst.py:1951 - Kennung ausserhalb [0-9a-f]{32} ergibt 404 als Text statt {"fehler":"unbekannt"}; Spec dazu offen.

## Geprüfte Dateien

- sha256:ac1ab8ef0f122ef7e8b5c044894bb421921bb6d50ef4da3e49524b5f93e6a8b8  src/belege/dienst.py
- sha256:4bc491eef8669adf5fa46708f47c99b032f6e7b00b3cfdf7c7286234f81ace01  src/belege/oauth.py
- sha256:60dc2e4de0cf9b7aba150adc50c969b9b53f7c01126b68c164a689477dda496b  src/belege/texte_de.py
- sha256:203e17aefe684f4eb435688256d981cf3fffebd5afb9c788b49afac33ff80ed5  src/belege/web/app.js

## Prüfbasis

- base: 4dd85703f72770b2d79d5925885dd3c5965b285d
- blob:7cc61c22e43dcd3b2f2c0107342b9fd688e6cc02  src/belege/dienst.py
- blob:6174d6b6f70b689176584e65c623d10487b27f49  src/belege/oauth.py
- blob:ff0c8bad7e86120ed2bce19bc08f0f4293bb568e  src/belege/texte_de.py
- blob:fd01f37fb531b2a49d59a063d839d4bcc96885ac  src/belege/web/app.js
- fp:a10c92f1b0f36d3b4105b664972fba8e65c745d8a12ab1dde8d6d339f99704e0  src/belege/dienst.py
- fp:2524ec31e7ee8c32692994df9af2a856d71e41ab38b724220c82d1f3143cb902  src/belege/oauth.py
- fp:820118ea59b7431038543c8019ea43ac5e5a226b07257e0ecddb561825ac2c44  src/belege/texte_de.py
- fp:6aca4a0f2d1bea25bf259edf05f9dbf9c08c0ac74bace8a28900d4d1631a9a55  src/belege/web/app.js
