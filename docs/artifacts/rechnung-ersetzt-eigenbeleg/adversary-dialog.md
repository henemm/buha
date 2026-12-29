# Adversary Dialog — rechnung-ersetzt-eigenbeleg
Spec: docs/specs/fast/rechnung-ersetzt-eigenbeleg.md
Datum: 2026-12-29 01:05

## Checkliste
- [x] **AC-1:** Wird einer Zahlung, deren einziger Beleg ein Eigenbeleg ist, eine Rechnung zugeordnet (`nachreichen`), zeigt die Zahlung danach nur auf die Rechnung, der Eigenbeleg ist als ersetzt markiert, und an Zuordnungstabelle und Archiv ist keine Zeile geändert oder gelöscht. — Beleg: 34 passed
- [x] **AC-2:** Ein ersetzter Eigenbeleg fehlt in Quartalspaket und Buchungsliste; die Rechnung steht darin. — Beleg: 34 passed
- [x] **AC-3:** Ein zweiter Eigenbeleg ersetzt nichts, eine Zahlung mit Eigenbeleg und weiterem Beleg nimmt keine Rechnung an, und scheitert das Ablegen der Rechnung, bleibt der Eigenbeleg unverändert gültig. — Beleg: 34 passed
- [x] **AC-4:** Der tägliche Lauf ordnet eine spätere Rechnung, die nach seinen Regeln eindeutig zu einer Zahlung mit Eigenbeleg passt, dieser Zahlung zu und ersetzt den Eigenbeleg; DATEV-Bestand deckt eine solche Zahlung nicht. — Beleg: 34 passed
- [x] **AC-5:** Ein offener Anhang, der zu einer Zahlung mit Eigenbeleg passt, zeigt „Belegt mit Eigenbeleg {datei}“ mit „→ zuordnen, die Rechnung ersetzt ihn“ und im Kasten die Zahlung mit „Ersetzt den Eigenbeleg“; „Zuordnen“ ordnet zu und ersetzt. — Beleg: 34 passed
- [x] **AC-6:** Die Belegansicht zeigt beim ersetzten Eigenbeleg „Ersetzt durch {datei}, am {zeit}“ statt „Kein Beleg“. — Beleg: 34 passed
- [x] **AC-7:** „Rückgängig“ zu „Stimmt nicht“ nimmt eine Ersetzung nie zurück, weder am Eigenbeleg noch an der Rechnung. — Beleg: 34 passed

## Dialog

### Runde 1
**Adversary:** Verdacht der Hauptsitzung: `_NUR_EIGEN` liest `zuordnung` roh, gelöste Paare (einspruch gilt=0) zählten mit. Beweis gefordert.
**Implementierer/Beleg:** `zuordnung` ist in jeder Verbindung eine TEMP VIEW der geltenden Paare: `lesend()` (zuordnung.py:104) und `Speicher._verbinde` (zuordnung.py:1051) rufen `_nur_geltende`, `_GELTENDE` (zuordnung.py:84) filtert `COALESCE(e.gilt,1)=1`. `_NUR_EIGEN` (zuordnung.py:68) und `_ersetze` (zuordnung.py:894) laufen auf dieser Sicht. Wegwerf-Test /private/tmp/claude-501/s/902233545071/scratchpad/test_adv383.py: (a) Zahlung mit Eigenbeleg plus per einspruch gelöstem weiterem Beleg gilt als nur Eigenbeleg und wird ersetzt (test_a_direkt grün). Hinweis: `stimmt_nicht` löst per #375 alle Paare der Zahlung samt Eigenbeleg; der Fall entsteht über diesen Weg nicht. (b) Nach Ersetzung und "Stimmt nicht" an der Rechnung: nur_eigenbeleg leer, lies_eigenbeleg_zahlungen leer, Zurück am Eigenbeleg None, Zurück an der Rechnung bringt den Eigenbeleg nicht zurück, zweite Rechnung ersetzt nichts neu (test_b grün). (c) ersetzter Eigenbeleg wird nicht erneut vorgeschlagen (gleicher Test). (d) cli.py:264 zählt je ersetzter Zahlung einen Eigenbeleg ab; Zahlung kann nur einen Eigenbeleg tragen (nachreichen lehnt zweiten ab, Test ac3 grün).
Code reference: src/belege/zuordnung.py:68
Code reference: src/belege/cli.py:264

### Runde 2
**Adversary:** Weitere Angriffe: Zahlung mit Eigenbeleg und Zeile in ohne_beleg; gleiche Rechnung an zweite Zahlung; zweiter Eigenbeleg per speichere; Stimmt-nicht-Rücknahme nach Neuzuordnung; GoBD (nur ergänzend); Suite.
**Implementierer/Beleg:** test_f: speichere ersetzt trotz ohne_beleg-Zeile (nur Eigenbeleg-Zahlung mit Kein-Beleg-nötig ist auf keinem Weg erreichbar, nachreichen prüft es; kein Geld-/Archivschaden, nur Randfall, ohne Spec-Aussage). test_g: dieselbe Rechnung an zweite Zahlung wird abgelehnt (False). test_h: Regel eigenbeleg über speichere ersetzt nichts, beide gelten. test_b2: Zurück an R1 nach Neuzuordnung R2 bringt den Eigenbeleg nicht zurück. Alle Schreibwege nur INSERT in einspruch/zuordnung (Trigger blockieren UPDATE/DELETE, zuordnung.py:80). Gezielt: tests -k 383/eigenbeleg 34 passed; test_oberflaeche -k 383 2 passed. Gesamtlauf ohne Browsertests: 3693 passed, 2 skipped, 3 FAILED, alle in tests/test_notizen.py (test_jede_app_version_hat_eine_notiz, test_266_ac10..., test_316_ac10...): Die App hat einen neuen Stand (app.js/texte_de) ohne Notiz; verlangt Notiz 25 in texte_de.py und neuen Eintrag in tests/notizen_stand.json. Das ist ein roter Test durch diese Änderung (CI würde rot).
Code reference: src/belege/texte_de.py:190
Code reference: src/belege/web/app.js:332
Code reference: src/belege/dienst.py:539

### Runde 3
**Adversary:** Nachprüfung F001. Eigene Läufe nach Commit fix (Notiz 25).
**Beleg:** git show --stat HEAD: nur texte_de.py (+3), tests/notizen_stand.json, tests/test_dienst.py (+3), Artefakt green-targeted.txt; kein weiterer App-Code. Gesamtlauf ohne Browser: 3696 passed, 2 skipped, 0 failed; test_notizen, test_zuordnung, test_cli, test_uebergaben 361 passed; test_dienst -k "383 or notiz" 7 passed; test_oberflaeche -k 383 2 passed. Notiztext deckt sich mit Spec (AC-5: Marke "Ersetzt den Eigenbeleg", Zuordnen; AC-2: Paket ohne Eigenbeleg; GoBD: Archiv unverändert). Finding F002 (LOW, Spec-Klarstellung): Punkt 2 "Ans Steuerbüro geht dann nur die Rechnung" gilt nicht für einen schon übergebenen Eigenbeleg (Spec "Nicht dabei": bleibt im Paket, Nachlieferung zeigt ihn als kein Beleg). Kein Bruch, nur Wortlaut-Frage für den PO.
Code reference: src/belege/texte_de.py:190

### Runde 4
**Adversary:** Nachprüfung F002.
**Beleg:** git show --stat HEAD: nur texte_de.py (1 Zeile, notiz.25.punkt.2 "Ins nächste Paket ... nur die Rechnung"), notizen_stand.json, test_dienst.py, green-targeted.txt. pytest test_notizen + test_dienst -k "383 or notiz or katalog": 31 passed. F002 erledigt: Wortlaut sagt nicht mehr, ein schon übergebenes Paket ändere sich.
Code reference: src/belege/texte_de.py:190

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**BROKEN**

Fachlogik hält (Verdacht roh gelesene Tabelle widerlegt: zuordnung ist TEMP VIEW der geltenden Paare). Aber Gesamtlauf nicht grün: 3 Tests in tests/test_notizen.py rot (F001), Notiz 25 und Eintrag in tests/notizen_stand.json fehlen.
Finding F001: Severity MEDIUM, Category regression, Code reference: src/belege/texte_de.py:190. Die geänderte App (app.js, texte_de) hat neuen Stand ohne Notiz; test_jede_app_version_hat_eine_notiz, test_266_ac10, test_316_ac10 rot. Spec: Definition of Done volle Testreihe grün. Abhilfe: Notiz 25 in texte_de.py und neuen Stand in tests/notizen_stand.json (ob die Notiz Kundentext ist, entscheidet der PO).

## Geprüfte Dateien

- sha256:70cae485643b84013a5b1247f922c3def6052258d395061a25751be73f36a32c  src/belege/cli.py
- sha256:668be740d23149cbe49e82e9146aaa7e16ef8c477fc05e3616cd8466070b7138  src/belege/dienst.py
- sha256:106800ae4abc0c87b157fe349127951cfa6ca30aaad7f219971f6ffad46b5d88  src/belege/texte_de.py
- sha256:ce8a761dfaccde2aa87b8a4fbe4fc268f943d892198b7614e3c7965e56d01f0c  src/belege/web/app.js
- sha256:793e946b84da5130a8588a833502b31106dd6a2d8e22fddf8baa54719f1ebcea  src/belege/zuordnung.py

## Prüfbasis

- base: 7ad9c09de4fc732e5a8d390830ca39b340e9f5f5
- blob:dedd9869521e1b7b7e42fcdda9eefd6d10338a07  src/belege/cli.py
- blob:6f7d8b0575646626e23ca011943b1da49d115944  src/belege/dienst.py
- blob:e88d66beff265d53d0c25ce29c649062e91369c7  src/belege/texte_de.py
- blob:4a0a175bc0b66a8c48cf007843ea6c4768019f31  src/belege/web/app.js
- blob:e75b583b0027018baf43c8f61aa14495fe4cc260  src/belege/zuordnung.py
- fp:1c0823249b647db9d842525d54c7c76696584293128e757b4810749c996ae8b5  src/belege/cli.py
- fp:12553f790ddb5e972bb004a0777dd9c5372af7889a2211ffef5b4661321ecd0b  src/belege/dienst.py
- fp:5fd30a29b16932834ac54aaf54a810673e1b2bd7fbd42a4cab0ae6b9916a197c  src/belege/texte_de.py
- fp:8af38de1c3bbb91de98743c03443053a49bdc7897a17eb0f45b8bce6c5de0991  src/belege/web/app.js
- fp:249a02a0beae892c7fe6725c87fd9fcfccffc8faf710f71bbbfcf5ce98fb30dd  src/belege/zuordnung.py

## Verdict
**VERIFIED**

F001 behoben, Suite grün (3696 passed). Offen nur F002 (LOW, Notiz-Wortlaut zu übergebenem Eigenbeleg), kein Bruch.

## Geprüfte Dateien

- sha256:70cae485643b84013a5b1247f922c3def6052258d395061a25751be73f36a32c  src/belege/cli.py
- sha256:668be740d23149cbe49e82e9146aaa7e16ef8c477fc05e3616cd8466070b7138  src/belege/dienst.py
- sha256:34d91acbaf7686cd91d7b3241da8550d40df6fdaefaaf2ceb3e8ed63e5e1cf91  src/belege/texte_de.py
- sha256:ce8a761dfaccde2aa87b8a4fbe4fc268f943d892198b7614e3c7965e56d01f0c  src/belege/web/app.js
- sha256:793e946b84da5130a8588a833502b31106dd6a2d8e22fddf8baa54719f1ebcea  src/belege/zuordnung.py

## Prüfbasis

- base: 7ad9c09de4fc732e5a8d390830ca39b340e9f5f5
- blob:dedd9869521e1b7b7e42fcdda9eefd6d10338a07  src/belege/cli.py
- blob:6f7d8b0575646626e23ca011943b1da49d115944  src/belege/dienst.py
- blob:0faa88342aa07da611098a4c6d1003afa51f9cd3  src/belege/texte_de.py
- blob:4a0a175bc0b66a8c48cf007843ea6c4768019f31  src/belege/web/app.js
- blob:e75b583b0027018baf43c8f61aa14495fe4cc260  src/belege/zuordnung.py
- fp:1c0823249b647db9d842525d54c7c76696584293128e757b4810749c996ae8b5  src/belege/cli.py
- fp:12553f790ddb5e972bb004a0777dd9c5372af7889a2211ffef5b4661321ecd0b  src/belege/dienst.py
- fp:9bac541a8a4da3fc2ecff39697e2673f9ed145bd2ef3363f48ce6fa0d5af9819  src/belege/texte_de.py
- fp:8af38de1c3bbb91de98743c03443053a49bdc7897a17eb0f45b8bce6c5de0991  src/belege/web/app.js
- fp:249a02a0beae892c7fe6725c87fd9fcfccffc8faf710f71bbbfcf5ce98fb30dd  src/belege/zuordnung.py

## Verdict
**VERIFIED**

F002 erledigt, gezielte Läufe grün, keine offenen Befunde.

## Geprüfte Dateien

- sha256:70cae485643b84013a5b1247f922c3def6052258d395061a25751be73f36a32c  src/belege/cli.py
- sha256:668be740d23149cbe49e82e9146aaa7e16ef8c477fc05e3616cd8466070b7138  src/belege/dienst.py
- sha256:0913d93bd48f06682f46e3756975fbbab8bf99e752db6e474569a841a7f7c00b  src/belege/texte_de.py
- sha256:ce8a761dfaccde2aa87b8a4fbe4fc268f943d892198b7614e3c7965e56d01f0c  src/belege/web/app.js
- sha256:793e946b84da5130a8588a833502b31106dd6a2d8e22fddf8baa54719f1ebcea  src/belege/zuordnung.py

## Prüfbasis

- base: 7ad9c09de4fc732e5a8d390830ca39b340e9f5f5
- blob:dedd9869521e1b7b7e42fcdda9eefd6d10338a07  src/belege/cli.py
- blob:6f7d8b0575646626e23ca011943b1da49d115944  src/belege/dienst.py
- blob:410a524a024d582007375fe1cc5c6018c6037a99  src/belege/texte_de.py
- blob:4a0a175bc0b66a8c48cf007843ea6c4768019f31  src/belege/web/app.js
- blob:e75b583b0027018baf43c8f61aa14495fe4cc260  src/belege/zuordnung.py
- fp:1c0823249b647db9d842525d54c7c76696584293128e757b4810749c996ae8b5  src/belege/cli.py
- fp:12553f790ddb5e972bb004a0777dd9c5372af7889a2211ffef5b4661321ecd0b  src/belege/dienst.py
- fp:fafbcce22b738cca72b1c8511166a9c26798644dc1e6d1847a6bd729370d2712  src/belege/texte_de.py
- fp:8af38de1c3bbb91de98743c03443053a49bdc7897a17eb0f45b8bce6c5de0991  src/belege/web/app.js
- fp:249a02a0beae892c7fe6725c87fd9fcfccffc8faf710f71bbbfcf5ce98fb30dd  src/belege/zuordnung.py
