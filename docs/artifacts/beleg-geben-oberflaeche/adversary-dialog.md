# Adversary Dialog — beleg-geben-oberflaeche
Spec: docs/specs/fast/beleg-geben-oberflaeche.md
Datum: 2026-12-28 07:36

## Checkliste
- [x] **AC-1:** Given angemeldet in der Web-App / When ein Klick auf „Beleg geben“ in der Kopfleiste und Auswahl einer erfundenen Rechnung / Then öffnet sich das Fenster in der Mitte und zeigt nach dem Prüfen das Ergebnis mit Dateiname, Art und Größe. — Beleg: 933 passed, 1 skipped, 752 deselected
- [x] **AC-2:** Given angemeldet, auf einer beliebigen Seite (Aufgaben, Belege, Übergabe) / When eine Datei über die Seite gezogen wird / Then liegt der Schleier mit „Loslassen: BuHa prüft die Datei“ und „Es wird noch nichts abgelegt.“ über der ganzen Seite; beim Verlassen des Fensters verschwindet er, und es wurde nichts an den Server geschickt. — Beleg: 933 passed, 1 skipped, 752 deselected
- [x] **AC-3:** Given eine erfundene Rechnung, die eindeutig zu einer offenen Zahlung passt / When sie losgelassen wird / Then zeigt das Fenster „Passt zu einer Zahlung ohne Beleg“ mit der Karte der Zahlung und der Warnung, und erst nach Klick auf „Ablegen und zuordnen“ liegt sie im Archiv und gehört zur Zahlung; die Leiste meldet „Beleg abgelegt: {name}“ und die Zahlung steht nicht mehr unter den Zahlungen ohne Beleg. — Beleg: 933 passed, 1 skipped, 752 deselected
- [x] **AC-4:** Given eine erfundene Rechnung ohne passende Zahlung / When sie losgelassen und „Merken“ geklickt wird / Then steht sie unter den offenen Anhängen, im Archiv ist nichts neu, die Leiste meldet „Gemerkt bei den offenen Anhängen: {name}“. — Beleg: 933 passed, 1 skipped, 752 deselected
- [x] **AC-5:** Given eine Datei, die schon im Archiv liegt, bzw. eine erfundene Werbung ohne Betrag / When sie losgelassen wird / Then zeigt das Fenster „Hast du schon“ mit „Beleg ansehen“ und „Fertig“ bzw. „Kein Beleg“ mit Grund und „Fertig“, und es wird nichts geschrieben. — Beleg: 933 passed, 1 skipped, 752 deselected
- [x] **AC-6:** Given das Ergebnisfenster ist offen / When „Abbrechen“ oder Esc / Then schließt es, Archiv, Zuordnung und Merkliste bleiben unverändert. — Beleg: 933 passed, 1 skipped, 752 deselected
- [x] **AC-7:** Given zwischen Prüfen und Ablegen hat sich das Urteil geändert (Server antwortet 409 „geaendert“) / When „Ablegen und zuordnen“ / Then zeigt das Fenster „Seit dem Prüfen hat sich etwas geändert. So sieht es jetzt aus:“ und das neue Ergebnis mit dessen Knöpfen; nichts wurde geschrieben. — Beleg: 933 passed, 1 skipped, 752 deselected
- [x] **AC-8:** Given der tägliche Lauf arbeitet (409 „lauf“) bzw. die Abnahme-Instanz (403) / When „Ablegen und zuordnen“ oder „Merken“ / Then erscheint die vorhandene Fehlermeldung im Fenster, das Fenster bleibt offen. — Beleg: 933 passed, 1 skipped, 752 deselected
- [x] **AC-9:** Given das Detail einer Zahlung mit sichtbarem Ablagefeld / When eine Datei genau auf das Ablagefeld gezogen wird / Then erscheint kein Schleier und das Nachreichen zu dieser Zahlung läuft wie bisher. — Beleg: 933 passed, 1 skipped, 752 deselected
- [x] **AC-10:** Given zwei Dateien werden gleichzeitig losgelassen / When das Loslassen / Then meldet die Leiste „Bitte nur eine Datei auf einmal.“ und nichts wird geprüft. — Beleg: 933 passed, 1 skipped, 752 deselected
- [x] **AC-11:** Given eine erfundene Rechnung mit lesbarem Aussteller, Datum und Betrag / When `POST /api/beleg/pruefen` / Then enthält die Antwort `angaben` mit diesen Werten; bei einer gleichen Rechnung im Archiv zusätzlich `beleg` mit dessen Prüfsumme; das Urteil selbst ist unverändert. — Beleg: 933 passed, 1 skipped, 752 deselected
- [x] **AC-12:** Given helle und dunkle Darstellung / When Schleier und jedes der vier Ergebnisse angezeigt werden / Then sind alle Texte lesbar (Kontrast der vorhandenen Farbvariablen) und nichts überlappt bei 1280 px Breite. — Beleg: 933 passed, 1 skipped, 752 deselected

## Dialog

### Runde 1
**Adversary:** Suite gezielt (notizen, dienst, belegpruefung, oberflaeche -k 254/266/237/notiz/dienst/beleg) gelaufen: 931 passed, 1 skipped, 2 FAILED: test_jede_app_version_hat_eine_notiz und test_266_ac10. Behauptung "alles gruen nach Kommentar-Fix" ist falsch.
**Implementierer:** keine Evidenz. Die Pruefsumme der App (dienst._stand_der_app) ist b510a639cb2bcff5, in tests/notizen_stand.json steht ed26cc3ecd9ec246 (Stand vor dem Kommentar-Fix; app.js ist neuer als notizen_stand.json).
Code reference: src/belege/web/app.js:1292
Code reference: src/belege/belegpruefung.py:41
Code reference: src/belege/texte_de.py:303

### Runde 2
**Adversary:** Konfliktreste, Kopfleiste, Kuerzel, Notizen 3-5.
**Implementierer:** Keine Konfliktmarken in src/tests/docs/specs (grep). Sichtbarkeit app.js:103 `$('#konto').hidden = $('#tasten').hidden = $('#gebenKnopf').hidden = !liste;` beide hidden im index.html (Zeilen 33/36), beide nach Anmeldung sichtbar; Uberlappungstests 254/266 gruen. Kuerzel gesperrt bei offenem Fenster: app.js:2486 enthaelt `$('#gebenFenster').open`, Konto-Menue `!$('#kontoMenue').hidden`. notizen_stand.json Eintraege 1-5 unveraendert (git diff: nur Zeile 6 neu). Fehler bleibt: Stand-Hash veraltet.
Code reference: src/belege/web/app.js:2486
Code reference: src/belege/web/app.js:103

### Runde 3
**Adversary:** F001 nachgeprueft: notizen_stand.json letzter Eintrag "b510a639cb2bcff5": 6 gleich STAND_DER_APP b510a639cb2bcff5. Lauf wiederholt: 933 passed, 1 skipped, 0 failed (Beleg-Zitat: "933 passed, 1 skipped, 752 deselected"). Je Spec-Punkt durch die gezielten Tests 254 abgedeckt und gruen:
**Implementierer:** Beleg je Punkt (Code reference unten):
- AC-1 Knopf gebenKnopf klickt gebenDatei, Fenster showModal (app.js:1279, 1254).
- AC-2 Schleier nur bei mitDateien, nicht bei offenem Fenster (app.js:1291).
- AC-3 Ablegen-Knopf geben.zahlung.ablegen (app.js:1200), Text "Ablegen und zuordnen" (texte_de.py).
- AC-4 geben.ohne.merken (app.js:1202), Text "Gemerkt bei den offenen Anhängen: {name}".
- AC-5 geben.schon.titel "Hast du schon", geben.kein.titel "Kein Beleg", fertigKnopf (app.js:1182).
- AC-6 abbrechenKnopf = gebenZu (app.js:1174, 1181), cancel nur bei laufender Pruefung gesperrt (app.js:1285).
- AC-7 Text geben.geaendert "Seit dem Prüfen hat sich etwas geändert. So sieht es jetzt aus:".
- AC-8 Fenster bleibt offen bei Fehler (app.js:1257 Pruefung nr/open).
- AC-9 aufAblage-Ausnahme (app.js:1293 Umfeld, aufAblage).
- AC-10 geben.eine "Bitte nur eine Datei auf einmal.".
- AC-11 belegpruefung.py:41 liefert {"beleg": {"sha256", "angaben"}}, Urteil unveraendert (Tests gruen).
- AC-12 Hell/Dunkel- und Ueberlappungstests 254 in test_oberflaeche gruen; Konto-Menue und Knopf koexistieren (app.js:103).
Code reference: src/belege/web/app.js:1279
Code reference: src/belege/belegpruefung.py:41
Code reference: src/belege/texte_de.py:303

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**BROKEN**

F001 HIGH regression: tests/notizen_stand.json:6 hat "ed26cc3ecd9ec246": 6, der Stand der App ist b510a639cb2bcff5 (app.js nach Eintrag geaendert). Zwei Tests rot. Abhilfe: Eintrag durch "b510a639cb2bcff5": 6 ersetzen (Notiz 6 noch nicht ausgeliefert), danach neu pruefen. Sonst Spec-Punkte inhaltlich unauffaellig.

## Geprüfte Dateien

- sha256:e741ce6b94f2449b7b9541de46936ed722f10c504131355eb58ab81871905d11  src/belege/belegpruefung.py
- sha256:8c0c0db4161abb103b65287d3bf2da1e389657b68bd7e886bbd08ac95977ba54  src/belege/texte_de.py
- sha256:e15c332f3b4a2a96c9b68c65fc4f7ad50736cffd9c52dec151e6d92e8e1c0a3c  src/belege/web/app.js

## Prüfbasis

- base: 2436f5d6c3aa04dd4e81b70cdd4b0548d37ad204
- blob:b2863ea3373a13ac8c63c7a996df5387db388ced  src/belege/belegpruefung.py
- blob:b71fc73df2bda39eba6d12432c016a213f853371  src/belege/texte_de.py
- blob:75c26f8590b6b56e6c230cceb95e8e193dbc4bf3  src/belege/web/app.js
- fp:9bf836f97ec26a2877e7db02b9ffc665fd722957debfdd5e5a2b1da85b207406  src/belege/belegpruefung.py
- fp:974871a1fabcfe8be4c11bcbd91678c4dab3404db04b19d18cc94de3cb573ef4  src/belege/texte_de.py
- fp:3c770049a7a00d52afdb86aac02144210461f36d25cf4ad8f11549ab05af1aa2  src/belege/web/app.js

## Verdict
**VERIFIED**

F001 behoben (Stand-Hash b510a639cb2bcff5 stimmt), 933 passed, 1 skipped, 0 failed; alle 12 Punkte belegt.

## Geprüfte Dateien

- sha256:e741ce6b94f2449b7b9541de46936ed722f10c504131355eb58ab81871905d11  src/belege/belegpruefung.py
- sha256:8c0c0db4161abb103b65287d3bf2da1e389657b68bd7e886bbd08ac95977ba54  src/belege/texte_de.py
- sha256:e15c332f3b4a2a96c9b68c65fc4f7ad50736cffd9c52dec151e6d92e8e1c0a3c  src/belege/web/app.js

## Prüfbasis

- base: 2436f5d6c3aa04dd4e81b70cdd4b0548d37ad204
- blob:b2863ea3373a13ac8c63c7a996df5387db388ced  src/belege/belegpruefung.py
- blob:b71fc73df2bda39eba6d12432c016a213f853371  src/belege/texte_de.py
- blob:75c26f8590b6b56e6c230cceb95e8e193dbc4bf3  src/belege/web/app.js
- fp:9bf836f97ec26a2877e7db02b9ffc665fd722957debfdd5e5a2b1da85b207406  src/belege/belegpruefung.py
- fp:974871a1fabcfe8be4c11bcbd91678c4dab3404db04b19d18cc94de3cb573ef4  src/belege/texte_de.py
- fp:3c770049a7a00d52afdb86aac02144210461f36d25cf4ad8f11549ab05af1aa2  src/belege/web/app.js

## Geprüfte Dateien

- sha256:e741ce6b94f2449b7b9541de46936ed722f10c504131355eb58ab81871905d11  src/belege/belegpruefung.py
- sha256:8c0c0db4161abb103b65287d3bf2da1e389657b68bd7e886bbd08ac95977ba54  src/belege/texte_de.py
- sha256:e15c332f3b4a2a96c9b68c65fc4f7ad50736cffd9c52dec151e6d92e8e1c0a3c  src/belege/web/app.js

## Prüfbasis

- base: 2436f5d6c3aa04dd4e81b70cdd4b0548d37ad204
- blob:b2863ea3373a13ac8c63c7a996df5387db388ced  src/belege/belegpruefung.py
- blob:b71fc73df2bda39eba6d12432c016a213f853371  src/belege/texte_de.py
- blob:75c26f8590b6b56e6c230cceb95e8e193dbc4bf3  src/belege/web/app.js
- fp:9bf836f97ec26a2877e7db02b9ffc665fd722957debfdd5e5a2b1da85b207406  src/belege/belegpruefung.py
- fp:974871a1fabcfe8be4c11bcbd91678c4dab3404db04b19d18cc94de3cb573ef4  src/belege/texte_de.py
- fp:3c770049a7a00d52afdb86aac02144210461f36d25cf4ad8f11549ab05af1aa2  src/belege/web/app.js
