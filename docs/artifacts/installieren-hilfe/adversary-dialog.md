# Adversary Dialog — installieren-hilfe
Spec: docs/specs/fast/installieren-hilfe.md
Datum: 2026-12-27 22:30

## Checkliste
- [x] **AC-1:** Given ein iPhone in Safari, angemeldet, erster Besuch / When die Seite geladen ist / Then zeigt die Karte unten Titel, Satz, die drei iPhone-Schritte und „Verstanden“, vollständig oberhalb der Navigationsleiste. — Beleg: AC-1 CONFIRMED
- [x] **AC-2:** Given die Karte aus AC-1 / When man „Verstanden“ tippt und die Seite neu lädt / Then ist die Karte weg und erscheint nicht wieder. — Beleg: AC-2 CONFIRMED
- [x] **AC-3:** Given ein Android-Handy, dessen Browser die Installation anbietet / When die Seite geladen ist / Then zeigt die Karte „Später“ und „Installieren“; „Installieren“ ruft genau einmal das Angebot des Browsers auf, und die Karte verschwindet; „Später“ schließt sie dauerhaft. — Beleg: AC-3 CONFIRMED
- [x] **AC-4:** Given ein Android-Handy ohne Installationsangebot / When die Seite geladen ist / Then zeigt die Karte die zwei Android-Schritte und „Verstanden“. — Beleg: AC-4 CONFIRMED
- [x] **AC-5:** Given die App läuft als installierte App (`display-mode: standalone` oder `navigator.standalone`) / When die Seite geladen ist / Then erscheint die Karte nicht. — Beleg: AC-5 CONFIRMED
- [x] **AC-6:** Given eine neue Version wartet / When die Versionskarte sichtbar ist / Then ist der Installieren-Hinweis nicht sichtbar; nach „Später“ auf der Versionskarte darf er erscheinen. — Beleg: AC-6 CONFIRMED
- [x] **AC-7:** Given ein Rechner ohne Handy-Kennung, ein anderer iPhone-Browser als Safari, oder die Anmeldeseite / Then erscheint die Karte nicht. — Beleg: AC-7 CONFIRMED

## Dialog

### Runde 1
**Adversary:** Erneute Nachpruefung auf HEAD 31c0717 (Merge von #241 und #281, Rangfolge BED-02): jedes AC neu belegen.
**Implementierer:** Gezielte Tests (285, 27, 236, 240, 241, 281, 282, Katalog, Vorrat, 61): 123 bestanden, 0 fehlgeschlagen. Eigene Proben webkit und chromium bestanden. Lokaler Durchlauf mit erfundenen Daten, Bild adversary-screenshot.png erneuert.

Confirmation: AC-1 CONFIRMED. Karte bei 320x568, 390x844, 768x1024, 844x340, 667x331, 568x320 ganz im Bild und oberhalb der Navigationsleiste; nach echter Anmeldung ueber Code ohne Neuladen sichtbar.
Code reference: src/belege/web/installieren.js:26
Code reference: src/belege/web/app.css:78
Code reference: src/belege/texte_de.py:19
Confirmation: AC-2 CONFIRMED. "Verstanden", Neuladen, Karte weg, keine Seitenfehler; auch bei werfendem localStorage.
Code reference: src/belege/web/installieren.js:34
Confirmation: AC-3 CONFIRMED. test_285_ac3 gruen; verspaetetes Angebot schaltet um.
Code reference: src/belege/web/installieren.js:41
Confirmation: AC-4 CONFIRMED. Android ohne Angebot: zwei Schritte und "Verstanden".
Code reference: src/belege/web/installieren.js:28
Confirmation: AC-5 CONFIRMED. test_285_ac5 gruen (beide Wege).
Code reference: src/belege/web/installieren.js:12
Confirmation: AC-6 CONFIRMED. Wartende Version: Versionskarte sichtbar, Hinweis weg; nach "Spaeter" Hinweis sichtbar, auch nach Bereichswechsel; nach Rueckkehr wieder Versionskarte.
Code reference: src/belege/web/app.js:1820
Code reference: src/belege/web/app.js:1861
Confirmation: AC-7 CONFIRMED. Anmeldeseite, Mac, Windows, CriOS, FxiOS, EdgiOS, GSA, Instagram, Yandex: keine Karte; iPhone Safari und iPad: Karte.
Code reference: src/belege/web/installieren.js:19

### Runde 2
**Adversary:** Verschlechtert die neue Rangfolge die Versionskarte? Verdeckt eine Karte ungespeicherte Eingaben?
**Implementierer:** Ablauf in webkit und chromium: Tippen ohne Version: keine Karte; geleert: Hinweis. Version wartet bei offener Eingabe: keine Karte; geleert: zuerst Versionskarte; wieder tippen: weg; leer: wieder da; "Spaeter": Hinweis; Tippen: weg; leer: Hinweis; Rueckkehr in die App: Versionskarte. Keine Seitenfehler. Tests zu #27, #236, #241 gruen. Gegenueber main ruft ansicht() jetzt zusaetzlich hinweiseZeigen; ohne "Spaeter" ist das derselbe Weg wie beim Klick, mit "Spaeter" bleibt die Versionskarte weg.
Code reference: src/belege/web/app.js:116
Code reference: src/belege/web/app.js:1863
Code reference: src/belege/web/installieren.js:22
Code reference: src/belege/web/sw.js:17

Offen, alle LOW:
Finding F003: LOW, Spec-Klarstellung noetig. Bis zum ersten Tipp verdeckt die Karte in der Anhangansicht Archivieren und Weglassen.
Code reference: src/belege/web/app.css:75
Finding F004: LOW, edge_case. Ein Android-Angebot auf der Anmeldeseite wird zurueckgehalten, obwohl dort keine Karte erscheint.
Code reference: src/belege/web/installieren.js:46
Finding F005: LOW, edge_case (aus dem Code gelesen, nicht nachgestellt). Wird ein Feld erst nach der Serverantwort per Skript geleert (Hinweis an Claude gesendet), loest das kein Ereignis aus; die Karten erscheinen erst beim naechsten Tipp oder Fokuswechsel.
Code reference: src/belege/web/app.js:1019
Hinweis LOW: eingabeOffen zaehlt nur input und textarea, keine geaenderte Auswahlliste (Definition aus #241).
Code reference: src/belege/web/app.js:1785

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**VERIFIED**

AC-1 bis AC-7 und die Rangfolge BED-02 auf HEAD 31c0717 belegt; Versionskarte nicht verschlechtert. Gezielte Tests 123 bestanden, 0 fehlgeschlagen; kein Gesamtlauf in dieser Nachpruefung. Offen nur LOW (F003 bis F005).

## Nachprüfung der Zusammenführung mit #238 (unabhängiger Prüfer, Stand 97dae92)

Gegenstand: Konfliktauflösung in `app.js` und die neue Notiz in `texte_de.py`. Gezielte Tests 127 bestanden, `test_notizen.py` 5 bestanden; Gegenproben in Chromium und WebKit: nie beide Karten sichtbar, Hinweis erst nach „Später“ bzw. „OK“, mit und ohne Service Worker, An- und Abmelden.
F001 (LOW, stammt aus #238, nicht aus der Zusammenführung): Wartet eine Fassung bei altem Merker und wird getippt, wechselt die Karte zu „Aktualisiert“. Als Folge-Issue festgehalten.

**VERIFIED**

## Geprüfte Dateien

- sha256:9bda727ae34fe6423d57f875f9c3d488e6636dcd1aea60bd697a106fa17dc56e  src/belege/texte_de.py
- sha256:cfada6fd581739568b1cda8676f3b4cb4031e9a91079ce178681f155fd0f5150  src/belege/web/app.css
- sha256:a5cc0cbb9148ed9343ee1831d8676a66a4ecc06a57a1df05b37bc224c1dd5c13  src/belege/web/app.js
- sha256:f6ea96cb90e01e6069097cf109fc3a38324b6a5ccfb774cbe79a3a7375dce7f7  src/belege/web/installieren.js
- sha256:5738ae32b4c3b3221bd0c9e592480998b113d9fae5463055f52848d222f83024  src/belege/web/sw.js

## Prüfbasis

- base: cce8483b4cb52ed26acdd942ca61128ef38cc101
- blob:ed5f0a90c266936b327afe708287740f0ce178b7  src/belege/texte_de.py
- blob:ea3611527df8be42dab3a62654a0300656e7acae  src/belege/web/app.css
- blob:a74f4746d85c790b2d21a89258147cda84df9275  src/belege/web/app.js
- blob:199be835f41c543649177eafec423d38a30c791e  src/belege/web/installieren.js
- blob:d6e9779b9d0e7f864c2494de3bb49b8d6ab1e173  src/belege/web/sw.js
- fp:fe7e9ec8b8d2d904e003eefc61bca61f779fed8746bb8b88ef46c8fd6bee03ea  src/belege/texte_de.py
- fp:1082d73b38c5316d778ac0635a70dfe366d417f64e325b0812fff49330fa3418  src/belege/web/app.css
- fp:9f2f91bd9570d565093ed3a47396635946ab79c8289e1334f226d89a1b7fc7f5  src/belege/web/app.js
- fp:8265297828298ee4ad08a8c69adf7f01b1fe26469eaec8cba461ad5b3c010871  src/belege/web/installieren.js
- fp:105098e68c5368878f3c1e555a0ad87f3c3ccdfc51ec8d8f64a2cf57c512debf  src/belege/web/sw.js

## Geprüfte Dateien

- sha256:069d88115c15527b7bb96d89d7b337864addeb77a0ad5e1d19904ef691820a4c  src/belege/texte_de.py
- sha256:61e3845a0ea74a32c7eedafa6c976b4a1ab1d58a597d3ba85d609c1ef1944878  src/belege/web/app.css
- sha256:1ef304db31d2dd55661759150bb284c12022ddf56c5d1a5270fa694c6dab633c  src/belege/web/app.js
- sha256:f6ea96cb90e01e6069097cf109fc3a38324b6a5ccfb774cbe79a3a7375dce7f7  src/belege/web/installieren.js
- sha256:5738ae32b4c3b3221bd0c9e592480998b113d9fae5463055f52848d222f83024  src/belege/web/sw.js

## Prüfbasis

- base: 237352f08a8a16e09ecf18edde5c963656577775
- blob:7bca224ccbe530ae787201f80fa4b52daa746470  src/belege/texte_de.py
- blob:c7f947a20e57ef80e5df00245ced233b51e881c4  src/belege/web/app.css
- blob:c253265bda034a04633cf9e8c70a19ed11638c99  src/belege/web/app.js
- blob:199be835f41c543649177eafec423d38a30c791e  src/belege/web/installieren.js
- blob:d6e9779b9d0e7f864c2494de3bb49b8d6ab1e173  src/belege/web/sw.js
- fp:194f509546d6238bd28efe556338a1ac0f353f4775f71000592b71ec7f490685  src/belege/texte_de.py
- fp:1082d73b38c5316d778ac0635a70dfe366d417f64e325b0812fff49330fa3418  src/belege/web/app.css
- fp:d28b7267df9434cb62c1be32e7f01e61bae57b815a1081a1707e426cf5d5770a  src/belege/web/app.js
- fp:8265297828298ee4ad08a8c69adf7f01b1fe26469eaec8cba461ad5b3c010871  src/belege/web/installieren.js
- fp:105098e68c5368878f3c1e555a0ad87f3c3ccdfc51ec8d8f64a2cf57c512debf  src/belege/web/sw.js
