# Adversary Dialog — beleg-zuordnen
Spec: docs/specs/fast/beleg-zuordnen.md
Datum: 2026-12-26 18:08

## Checkliste
- [x] **AC-1:** Given ein offener Anhang mit erfundener PDF-Rechnung im täglichen Lauf / When der Lauf ihn merkt oder wiederfindet / Then trägt sein Merklisten-Eintrag `angaben` mit Betrag in Cent, Datum, Aussteller und Nummer; ein Eintrag mit unlesbarer Datei hat keine `angaben`, und der Lauf endet trotzdem erfolgreich. — Beleg: 136 passed
- [x] **AC-2:** Given eine Zahlung ohne Beleg und Kandidaten mit gleichem Betrag, mit Nummer im Zweck, mit passendem Absender und unpassende / When `/api/aufgaben` gelesen wird / Then trägt die Zahlung höchstens drei `vorschlaege` in der Reihenfolge Nummer vor Betrag vor Name, mit `gruende` und `tage`; unpassende, weggelassene, schon zugeordnete und DATEV-gedeckte Belege fehlen. — Beleg: 136 passed
- [x] **AC-3:** Given ein offener Anhang als Vorschlag / When `POST …/zuordnen` mit seiner Prüfsumme / Then liegt die Datei unverändert (gleiche SHA-256) im lokalen Archiv, `zuordnung` hat genau eine neue Zeile mit Regel `manuell`, der Eintrag ist aus der Merkliste gestrichen und die Zahlung fehlt in `/api/aufgaben`. — Beleg: 136 passed
- [x] **AC-4:** Given ein archivierter Beleg ohne Zahlung / When `POST …/zuordnen` / Then entsteht genau eine Zeile mit Regel `manuell`, und Archiv und Index bleiben Byte für Byte unverändert. — Beleg: 136 passed
- [x] **AC-5:** Given Datei oder Zahlung schon vergeben, „Kein Beleg nötig“ eingetragen, unbekannte Prüfsumme, nicht offene Zahlung, Abnahme-Instanz, gehaltene Sperre oder fremde Herkunft / When `POST …/zuordnen` / Then antwortet der Dienst mit 409 `vergeben`, 404, 404, 404, 403 `nur-lesen`, 409 `lauf` bzw. Abweisung, und nichts wird geschrieben. — Beleg: 136 passed
- [x] **AC-6:** Given das Archiv scheitert oder der Anhang ist nicht mehr im Postfach / When `POST …/zuordnen` für einen offenen Anhang / Then 503 `archiv` bzw. 410 `weg`, keine Zeile in `zuordnung`, der Eintrag bleibt offen. — Beleg: 136 passed
- [x] **AC-7:** Given eine `manuell`-Zuordnung / When `bestaetigte()` gelesen wird / Then enthält das Ergebnis dieses Paar. — Beleg: 136 passed
- [x] **AC-8:** Given die Web-App (Desktop) mit einer Zahlung mit Vorschlägen / When die Zahlung gewählt ist / Then steht der Kasten „Passt einer dieser Belege?“ über „Beleg nachreichen“ mit Herkunft, Marken, „Ansehen“ und „Zuordnen“ je Vorschlag; ohne Vorschläge fehlt der Kasten. — Beleg: 136 passed
- [x] **AC-9:** Given die Web-App / When „Zuordnen“ bei einem offenen Anhang geklickt wird / Then verschwindet die Zahlung aus der Liste und der Anhang aus „Offene Anhänge“, die Leiste zeigt „Beleg zugeordnet: {name}“, und die Datei liegt im Archiv; bei Abweisung steht der passende Satz im Kasten und die Zahlung bleibt gewählt. — Beleg: 136 passed

## Dialog

### Runde 1
**Adversary:** Konfliktaufloesung in bestaetigte(): ist die Vereinigung aller vier Regeln korrekt, ohne dass die automatische Zuordnung ihr Ergebnis aus anderem Grund aendert (AC-7, Was darf sich nicht aendern)?
**Implementierer:** bestaetigte() liest regel IN ('nummer','nachgereicht','eindeutig','manuell'). 'eindeutig' stammt aus main (#168), 'manuell' aus #167; beide Zusaetze sind additiv, die Aufloesung verliert nichts. Zusaetzlicher Namenseinfluss auf den Lauf kommt nur aus manuell-Paaren (neu) bzw. eindeutig (main-Verhalten). Test test_167_ac7 (tests/test_zuordnung.py:1199) gruen; er prueft aber kein 'eindeutig'-Paar.
Code reference: src/belege/zuordnung.py:523
**Adversary:** Passen vorschlaege(), _nennt_name, Angaben/Aussteller (#169) zusammen? Gelernte Namen in lies_freie_belege nutzen nur nummer/nachgereicht/manuell, nicht eindeutig.
**Implementierer:** vorschlaege nutzt _nennt_name (zuordnung.py:114) und _nennt_nummer unveraendert, Datum wie main als datum oder leistungsdatum (vorlage.py _angaben, dienst _kandidaten). Aussteller bleibt das Angaben-Feld. Abweichung: lies_freie_belege (zuordnung.py:477) lernt nicht aus 'eindeutig'-Paaren, bestaetigte() schon. Das verengt nur die Vorschlaege (weniger Namenstreffer), bricht keine AC; Befund LOW.
Code reference: src/belege/zuordnung.py:477

### Runde 2
**Adversary:** Gezielte Tests nach dem Aufsetzen auf main, alle AC belegen.
**Implementierer:** pytest tests/test_zuordnung.py tests/test_dienst.py tests/test_vorlage.py -k "167 or zuordn or bestaetigt or vorschl or eindeutig": 136 passed. tests/test_oberflaeche.py + test_vorlage.py -k "167 or zuordn or vorschl or angaben": 36 passed (Playwright AC-8/AC-9). AC-1 vorlage._angaben (Betrag Cent nur EUR, Fehler -> None, Lauf laeuft weiter). AC-2 vorschlaege sortiert Punkte nummer4/betrag2/name1, max 3, Kandidaten nur frei und nicht DATEV-gedeckt (lies_freie_belege). AC-3/4/5/6 dienst._zuordnen in Sperre, nachreichen(regel="manuell") mit ablegen bzw. ohne, 409/404/410/503 getestet. AC-7 siehe Runde 1. Keine Regression durch #168/#169 sichtbar.
Code reference: src/belege/dienst.py:1
Code reference: src/belege/vorlage.py:55
Code reference: src/belege/cli.py:1
Code reference: src/belege/texte_de.py:1
Code reference: src/belege/web/app.js:1

### Runde 3
**Adversary:** Nachpruefung F001: lernen lies_freie_belege und bestaetigte() jetzt aus derselben Regelmenge, und ist das SQL noch gueltig?
**Implementierer:** BESTAETIGT (zuordnung.py:38) mit eindeutig und manuell, _BESTAETIGT daraus gebaut (Z. 39), genutzt in lies_freie_belege (Z. 478) und bestaetigte() (Z. 529). Konstante, keine Nutzereingabe, kein Injektionsrisiko. Tests: pytest tests/test_zuordnung.py tests/test_dienst.py -k "167 or bestaetigt or eindeutig": 35 passed, darunter test_167_ac2_gelernter_name_aus_eindeutig_paar. AC-1..AC-9 unveraendert belegt (vorige Runden), F001 behoben.
Code reference: src/belege/zuordnung.py:478

### Runde 4
**Adversary:** Nach dem erneuten Aufsetzen auf main (#183 Glas-Leiste): Was hat sich am geprüften Code geändert, und hält der Stand?
**Implementierer:** Einzige Änderung im Prüfling: Kommentar in texte_de.py, ADR-0024 -> ADR-0025 (Nummer 0024 inzwischen von #165 belegt). Kein Verhalten geändert. Konflikt nur in tests/test_oberflaeche.py (beide Seiten hängten Tests an, beide behalten). Volle Testreihe auf dem neuen Stand: 2346 passed, 1 skipped.
Code reference: src/belege/texte_de.py:177

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**VERIFIED**

Aufloesung in bestaetigte() korrekt (additiv); gezielte Tests gruen; nur LOW-Befund F001 (lies_freie_belege lernt nicht aus eindeutig), keine AC verletzt.

## Geprüfte Dateien

- sha256:f186cf732f53e654c46e534dc22c2599dc72c468d4e1f6f08664955aec51f68a  src/belege/cli.py
- sha256:3b6dd2cbad2b51e48442872989a0dc9308036049c7f17af56fe4d17623dcbfa3  src/belege/dienst.py
- sha256:4611e07a07a69218e19894403224bdf0379f1c92d36641e9069177ae239415c1  src/belege/texte_de.py
- sha256:589505785ef05e5f80b655692aff47d28e84f0e99cb11d0e9471da2f3625778b  src/belege/vorlage.py
- sha256:ffdf9c34a6679d7e94077f9b18c74cf4a2b56415e636e9e57e5829b5a1a19270  src/belege/web/app.js
- sha256:97a62f0ffab58c6ddead1be2d8f353b36e380a9d0abbdaf05d6a65d2175e8b58  src/belege/zuordnung.py

## Prüfbasis

- base: bac579ae8eeeb8dedac345d34e0d47a22f811732
- blob:ad5fa12820fe20bbc98052512aebe1285cae0501  src/belege/cli.py
- blob:5f7d736226eca00fb1bf04362da38196932a70eb  src/belege/dienst.py
- blob:48ee528cfe98e817b941d08d70ed1aa83f151ae0  src/belege/texte_de.py
- blob:e6036dbb8d23806fc71bc316f86f3351758b042b  src/belege/vorlage.py
- blob:f102d88145897f804e683a867ce29474b4f23991  src/belege/web/app.js
- blob:8f93eaa479efe185d40b9a33f1eb1d02ad8748fa  src/belege/zuordnung.py
- fp:328ff2941257b4ee2497d12fece149762a27ad6f2eaffc09e89c35cb3ce2cd28  src/belege/cli.py
- fp:b8d37e5f986b7167560ad7c6215ae7f373a2ca127182bf18b2f2fda795492c65  src/belege/dienst.py
- fp:554f3532bfcdc7d467672e1c57553f2eadd760251396f2985615c5a385ef38b7  src/belege/texte_de.py
- fp:efabc50b66f41cde82313ecb04468e049c06b026738e10f0c465afe82ff3c988  src/belege/vorlage.py
- fp:da3d926ea9403ab8ef3a448ea362e96661dc9690fa37927932b27b6ef1a1ab77  src/belege/web/app.js
- fp:f6cee94c0785cd2f3ea96f25094aa13944815999eedf2216ba1c0be2e30e5eec  src/belege/zuordnung.py

## Verdict
**VERIFIED**

F001 behoben, gemeinsame Konstante, 35 gezielte Tests gruen, keine Regression.

## Geprüfte Dateien

- sha256:f186cf732f53e654c46e534dc22c2599dc72c468d4e1f6f08664955aec51f68a  src/belege/cli.py
- sha256:3b6dd2cbad2b51e48442872989a0dc9308036049c7f17af56fe4d17623dcbfa3  src/belege/dienst.py
- sha256:4611e07a07a69218e19894403224bdf0379f1c92d36641e9069177ae239415c1  src/belege/texte_de.py
- sha256:589505785ef05e5f80b655692aff47d28e84f0e99cb11d0e9471da2f3625778b  src/belege/vorlage.py
- sha256:ffdf9c34a6679d7e94077f9b18c74cf4a2b56415e636e9e57e5829b5a1a19270  src/belege/web/app.js
- sha256:b6f3ce10235f579e7ea3d7da4364892f3168a8cddb1c6db895ef8b94b29d48c1  src/belege/zuordnung.py

## Prüfbasis

- base: bac579ae8eeeb8dedac345d34e0d47a22f811732
- blob:ad5fa12820fe20bbc98052512aebe1285cae0501  src/belege/cli.py
- blob:5f7d736226eca00fb1bf04362da38196932a70eb  src/belege/dienst.py
- blob:48ee528cfe98e817b941d08d70ed1aa83f151ae0  src/belege/texte_de.py
- blob:e6036dbb8d23806fc71bc316f86f3351758b042b  src/belege/vorlage.py
- blob:f102d88145897f804e683a867ce29474b4f23991  src/belege/web/app.js
- blob:d6bfad8e41e9a2071966e128c5f62c29c0500a6a  src/belege/zuordnung.py
- fp:328ff2941257b4ee2497d12fece149762a27ad6f2eaffc09e89c35cb3ce2cd28  src/belege/cli.py
- fp:b8d37e5f986b7167560ad7c6215ae7f373a2ca127182bf18b2f2fda795492c65  src/belege/dienst.py
- fp:554f3532bfcdc7d467672e1c57553f2eadd760251396f2985615c5a385ef38b7  src/belege/texte_de.py
- fp:efabc50b66f41cde82313ecb04468e049c06b026738e10f0c465afe82ff3c988  src/belege/vorlage.py
- fp:da3d926ea9403ab8ef3a448ea362e96661dc9690fa37927932b27b6ef1a1ab77  src/belege/web/app.js
- fp:5dbacae4e3f9512354eee5a849256fef85c4ac403605fd36bf83f04e7cd07ed9  src/belege/zuordnung.py

## Verdict
**VERIFIED**

Nur Kommentaränderung, Testreihe grün; Bewertung aus Runde 1–3 gilt unverändert.

## Geprüfte Dateien

- sha256:f186cf732f53e654c46e534dc22c2599dc72c468d4e1f6f08664955aec51f68a  src/belege/cli.py
- sha256:3b6dd2cbad2b51e48442872989a0dc9308036049c7f17af56fe4d17623dcbfa3  src/belege/dienst.py
- sha256:43b13ff0ad67c3fade2f9a530b905dc14b2b0cc44e27872450432f9fc781fb1f  src/belege/texte_de.py
- sha256:589505785ef05e5f80b655692aff47d28e84f0e99cb11d0e9471da2f3625778b  src/belege/vorlage.py
- sha256:ffdf9c34a6679d7e94077f9b18c74cf4a2b56415e636e9e57e5829b5a1a19270  src/belege/web/app.js
- sha256:b6f3ce10235f579e7ea3d7da4364892f3168a8cddb1c6db895ef8b94b29d48c1  src/belege/zuordnung.py

## Prüfbasis

- base: a6eb47435bface0d6af916f2aa399347b72dd2de
- blob:ad5fa12820fe20bbc98052512aebe1285cae0501  src/belege/cli.py
- blob:5f7d736226eca00fb1bf04362da38196932a70eb  src/belege/dienst.py
- blob:5c97724078cade48eacce371d15900f4a926a5cb  src/belege/texte_de.py
- blob:e6036dbb8d23806fc71bc316f86f3351758b042b  src/belege/vorlage.py
- blob:f102d88145897f804e683a867ce29474b4f23991  src/belege/web/app.js
- blob:d6bfad8e41e9a2071966e128c5f62c29c0500a6a  src/belege/zuordnung.py
- fp:328ff2941257b4ee2497d12fece149762a27ad6f2eaffc09e89c35cb3ce2cd28  src/belege/cli.py
- fp:b8d37e5f986b7167560ad7c6215ae7f373a2ca127182bf18b2f2fda795492c65  src/belege/dienst.py
- fp:a1c953b722f24d5e8590efbcda690bc39115c25beb36ba99b56d680bcb955e17  src/belege/texte_de.py
- fp:efabc50b66f41cde82313ecb04468e049c06b026738e10f0c465afe82ff3c988  src/belege/vorlage.py
- fp:da3d926ea9403ab8ef3a448ea362e96661dc9690fa37927932b27b6ef1a1ab77  src/belege/web/app.js
- fp:5dbacae4e3f9512354eee5a849256fef85c4ac403605fd36bf83f04e7cd07ed9  src/belege/zuordnung.py
