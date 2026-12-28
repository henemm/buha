# Adversary Dialog — installierhilfe-konto-menue
Spec: docs/specs/fast/installierhilfe-konto-menue.md
Datum: 2026-12-28 09:14

## Checkliste
- [x] **AC-1:** Given angemeldet am Rechner im Browser (Chromium ohne Angebot) / When man „Konto“ öffnet / Then stehen die Menüpunkte „Claude“, „Als App installieren“, „Was ist neu“, „Abmelden“ in dieser Reihenfolge (davor der Versionsknopf, wenn ein Helfer angemeldet ist), und Pfeiltasten wandern über alle. — Beleg: 152 passed
- [x] **AC-2:** Given AC-1 / When man „Als App installieren“ wählt / Then schließt sich das Menü, unten erscheint die Karte mit „BuHa als App installieren“, dem Satz, „Im Menü des Browsers gibt es dafür „App installieren“ oder „Zum Startbildschirm hinzufügen“.“ und „Verstanden“; „Verstanden“ schließt sie, ein zweiter Aufruf aus dem Menü zeigt sie wieder. — Beleg: 152 passed
- [x] **AC-3:** Given ein iPhone in Safari, auf dem „Verstanden“ der Karte schon getippt wurde (Merker gesetzt) / When man im Konto-Menü „Als App installieren“ wählt / Then zeigt die Karte „BuHa auf den Startbildschirm“, die drei iPhone-Schritte und „Verstanden“, vollständig oberhalb der Navigationsleiste. — Beleg: 152 passed
- [x] **AC-4:** Given ein Gerät, dessen Browser die Installation anbietet, Merker schon gesetzt (das Angebot kam erst nach dem Hinweis) / When man den Menüpunkt wählt / Then zeigt die Karte „Später“ und „Installieren“ ohne Schritte; „Installieren“ ruft das Angebot genau einmal auf und schließt die Karte; ein weiterer Aufruf zeigt danach die Variante ohne Angebot. — Beleg: 152 passed
- [x] **AC-5:** Given ein Mac in Safari / When man den Menüpunkt wählt / Then zeigt die Karte „BuHa als App installieren“, den Satz und „In Safari oben im Menü „Ablage“ auf „Zum Dock hinzufügen“ klicken.“ mit „Verstanden“. — Beleg: 152 passed
- [x] **AC-6:** Given ein Android-Handy ohne Angebot, Merker gesetzt / When man den Menüpunkt wählt / Then zeigt die Karte die zwei Android-Schritte und „Verstanden“. — Beleg: 152 passed
- [x] **AC-7:** Given BuHa läuft als installierte App (`display-mode: standalone` oder `navigator.standalone`) / When man „Konto“ öffnet / Then fehlt „Als App installieren“, und die Pfeiltasten überspringen ihn. — Beleg: 152 passed
- [x] **AC-8:** Given eine neue Version wartet und ihre Karte ist sichtbar / When man den Menüpunkt wählt / Then ist nur die Installieren-Karte sichtbar; nach „Verstanden“ erscheint die Versionskarte wieder. — Beleg: 152 passed
- [x] **AC-9:** Given ein erster Besuch am Rechner und ein erster Besuch auf iPhone in Safari (kein Merker) / When die Seite geladen ist / Then verhält sich die von selbst kommende Karte wie in #285: am Rechner keine Karte, auf dem iPhone die Karte mit den drei Schritten; auf Android mit gesetztem Merker ruft BuHa bei `beforeinstallprompt` kein `preventDefault` auf (die Leiste des Browsers bleibt), merkt das Angebot aber für den Menüpunkt; die Tests `test_285_*` bleiben grün. — Beleg: 152 passed
- [x] **AC-10:** Given der Textkatalog nach der Änderung / When die Notiz-Prüfungen laufen / Then sind alle neuen Wortlaute im Katalog (keiner in `app.js` oder `installieren.js`), Notiz 8 hat Satz und Punkt, und `tests/notizen_stand.json` endet mit dem neuen Stand und Notiz 8. — Beleg: 152 passed

## Dialog

### Runde 1
**Adversary:** Beweis je AC fordern: gezielter Lauf `-k "316 or 318 or 285 or 266 or 237 or notiz"` (Ränder: #318 Zusammenspiel, appinstalled, BED-02).
**Implementierer:** 152 passed, 0 failed (Browserstarts chromium=1, webkit=1). Tests test_316_ac1..ac9 (tests/test_oberflaeche.py:10006-10194) plus test_notizen für AC-10. AC-1 Reihenfolge index.html Claude, Als App installieren, Was ist neu, Abmelden; AC-2 bis AC-6 Varianten in installieren.js installierenPruefen; AC-7 `$('#kontoInstallieren').hidden = alsApp()` und menuePunkte filtert verborgene; AC-8 vorrangMit setzt #neu display none, Rückkehr beim Schließen; AC-9 `if (!istAndroid() || !erledigt()) e.preventDefault()`; AC-10 texte_de.py notiz.8, notizen_stand.json.
Code reference: src/belege/web/installieren.js:36

### Runde 2
**Adversary:** Angriff auf Ränder. (a) #318: „Aktualisiert“-Karte steht, Menüaufruf: Anzeige per style.display, hidden-Zustand und karteArt bleiben, OK nicht erreichbar, Rückkehr korrekt (app.js:1995, 2145). (b) appinstalled setzt angebot=null und prüft neu (installieren.js:end). (c) Android mit Angebot und Merker: kein preventDefault; ohne Merker preventDefault; Rechner immer. (d) Doppelkarte BED-02: von selbst kommende Karte verlangt #neu.hidden, gerufene Karte blendet #neu aus. (e) Abmelden bei offener gerufener Karte: `faellig = ausMenue || ...` prüft #nav nicht, Karte bliebe über dem Anmeldebild stehen bis „Verstanden“ (Randfall, Spec verlangt nichts dazu).
**Implementierer:** (a)-(d) durch Tests test_316_ac8/ac9 und Codelesen belegt; (e) bestätigt nur durch Code, folgenlos außer Merker setzen, Spec schweigt: Befund LOW „Spec-Klarstellung nötig“.
Code reference: src/belege/web/app.js:1995

### Runde 3
**Adversary:** Wortlaute nur im Katalog? installieren.js nutzt text(schluessel), index.html data-t; neue Schlüssel stehen in texte_de.py (konto.installieren, installieren.titel.rechner, .mac, .sonst, notiz.8.*), Notiz 8 und Stand-Datei endet auf Stand 8. Kein Wortlaut im JS gefunden.
**Implementierer:** test_notizen grün im Lauf.
Code reference: src/belege/texte_de.py:46

### Runde 4
**Adversary:** Zitate der Pflichtdateien für den Stempel.
Code reference: src/belege/texte_de.py:46
Code reference: src/belege/web/app.js:1995
Code reference: src/belege/web/installieren.js:36

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**VERIFIED**

152 Tests grün; alle AC belegt; ein LOW-Befund F001 (Spec-Klarstellung, Abmelden bei offener gerufener Karte).
Finding F001: Severity LOW, Category edge_case, Code reference src/belege/web/installieren.js:36. Karte erscheint bei ausMenue auch ohne sichtbare Navigation (kein #nav-Test). Spec schweigt; Klärung nötig, ob die Karte beim Abmelden schließen soll.

## Geprüfte Dateien

- sha256:87ad7673aa0f02f1561ed6294599ef8b2fc9076785b55926af266cbdace8aca7  src/belege/texte_de.py
- sha256:0358ba37a29a1a40b797089072c48bf62cb20a40d120cbea6bb907ab58c1b59e  src/belege/web/app.js
- sha256:bca139a52f8c5e3bf219810c88096aa9d88cd1bfca4d2e816edfbc2b7cafeaae  src/belege/web/installieren.js

## Prüfbasis

- base: 41774656fcd57fddeaa9a7c025bf705353f3a306
- blob:b99ecc34f39a6ecb2c41ac8319e3ecbdedea2586  src/belege/texte_de.py
- blob:3530b1d60beb15f784c6ce6f9d53fc80aff058c8  src/belege/web/app.js
- blob:75fb43beb0132f2d868c91082f25efc9fd494b83  src/belege/web/installieren.js
- fp:96aab03d29972fc08dfa80c236c5af8307e6b68037547eee920bb922aa8a94e5  src/belege/texte_de.py
- fp:61c05c79c0a6b6eb9b9ba8ad8e7cbe014d782b3bed5e6baeeee14c8bb0cc6c6e  src/belege/web/app.js
- fp:fd0f530da09f4d696d3232b94de73004c604523a3b9b113814c5af0fdf935d20  src/belege/web/installieren.js
