# Adversary Dialog — link-fall-zuordnen
Spec: docs/specs/fast/link-fall-zuordnen.md
Datum: 2026-12-27 22:25

## Checkliste
- [x] **AC-1:** Given ein offener erfundener Link-Fall (Mail „Ihre Quittung“ ohne Betrag mit Link `https://shop.example/receipts/abc/download`) und ein Abruf, der ein erkennbares Rechnungs-PDF liefert / When der Nutzer „Archivieren“ wählt (`POST /api/aufgaben/<h>/archivieren`) / Then liegen im Archiv das PDF (`<mail_id>/link`) und die Mail (`<mail_id>/mail`), und der Eintrag ist nicht mehr in der Merkliste. — Beleg: qa_gate --run: 3614 passed, 1 skipped, 0 failed
- [x] **AC-2:** Given derselbe Link-Fall und eine offene erfundene Zahlung / When der Nutzer ihn der Zahlung zuordnet (`POST /api/zahlungen/<z>/zuordnen`) / Then sind PDF und Mail archiviert, der Zahlung ist die Prüfsumme des PDFs zugeordnet (nicht die der Mail), und die Antwort nennt den Namen des PDFs. — Beleg: qa_gate --run: 3614 passed, 1 skipped, 0 failed
- [x] **AC-3:** Given derselbe Link-Fall als Hinweis-Vorschlag „zuordnen“ an einer Zahlung / When der Nutzer den Vorschlag übernimmt (`POST /api/zahlungen/<z>/hinweis/<nr>/uebernehmen`) / Then gilt dasselbe wie in AC-2. — Beleg: qa_gate --run: 3614 passed, 1 skipped, 0 failed
- [x] **AC-4:** Given ein Link-Fall, dessen Link nur eine Anmeldeseite liefert (oder nicht erreichbar ist, oder ein PDF, das kein Beleg ist) / When der Nutzer archiviert oder zuordnet / Then antwortet der Dienst mit 422, Fehlerwort `link` und dem Grund (etwa „Rechnung nur im Kundenportal“), nichts ist archiviert oder zugeordnet, und der Eintrag ist weiter offen. — Beleg: qa_gate --run: 3614 passed, 1 skipped, 0 failed
- [x] **AC-5:** Given ein Link-Fall, dessen Link nicht ladbar ist / When das Konnektor-Werkzeug `archivieren` ihn archivieren soll / Then meldet das Werkzeug den Text „Die Rechnung hinter dem Link ließ sich nicht laden: <Grund>. …“, und nichts ist archiviert. — Beleg: qa_gate --run: 3614 passed, 1 skipped, 0 failed
- [x] **AC-6:** Given ein Link-Fall mit nicht ladbarem Link / When die Web-App die Ablehnung beim Archivieren oder Zuordnen anzeigt / Then steht dort der neue Text samt Grund, nicht „Verbindung“ (UI-Test im Browser). — Beleg: qa_gate --run: 3614 passed, 1 skipped, 0 failed
- [x] **AC-7:** Given eine erfundene Mail mit Rechnungslink, die selbst Betrag und Nummer trägt, und ein nicht ladbarer Link / When der Nutzer archiviert / Then wird die Mail allein archiviert wie bisher. — Beleg: qa_gate --run: 3614 passed, 1 skipped, 0 failed
- [x] **AC-8:** Given ein offener PDF-Anhang oder eine Mail ohne Rechnungslink / When der Nutzer archiviert oder zuordnet / Then wird kein Link abgerufen, und das Ergebnis ist dasselbe wie bisher. — Beleg: qa_gate --run: 3614 passed, 1 skipped, 0 failed
- [x] **AC-9:** Given ein Link-Fall, dessen geladene Datei schon einer anderen Zahlung gehört / When der Nutzer ihn zuordnet / Then antwortet der Dienst mit 409 „vergeben“, und nichts wird archiviert. — Beleg: qa_gate --run: 3614 passed, 1 skipped, 0 failed
- [x] **AC-10:** Given ein Link-Fall mit ladbarer Rechnung / When `belege entscheiden --nimm <kennung>` läuft / Then sind Datei und Mail archiviert wie in AC-1. — Beleg: qa_gate --run: 3614 passed, 1 skipped, 0 failed
- [x] **AC-11:** Given ein erfundener Link-Fall, der nicht in der Merkliste steht, sondern als Postfach-Fund eines Hinweis-Vorschlags (#247, `mail_id`) kommt / When der Nutzer den Vorschlag „zuordnen“ übernimmt / Then gilt dasselbe wie in AC-2, und bei nicht ladbarem Link dasselbe wie in AC-4. — Beleg: qa_gate --run: 3614 passed, 1 skipped, 0 failed

## Dialog

### Runde 1
**Adversary:** Konfliktauflösung: ist vorlage.archiviere noch über imap.hole_vorgemerkt (Weiche #260) und trotzdem mit Link-Pfad? Wird die IMAP-Verbindung in cli und dienst geschlossen?
**Implementierer:** vorlage.archiviere holt via imap.hole_vorgemerkt(service, postfach or imap.Bedarf(None), ...) und legt über lege_ab(mit_rechnung(...)) ab. cli._nimm_vorgemerkte hat try/finally postfach.schliesse() (cli.py:402), LinkFehler wird in der Schleife abgefangen. dienst._archivieren nutzt `with _firmenpostfach(app)`, _hole ebenso. Tests mit imap:-Kennung (tests/test_vorlage.py:322ff, tests/test_dienst.py:6942ff) laufen grün.
Code reference: src/belege/vorlage.py:147
Code reference: src/belege/cli.py:382
Code reference: src/belege/dienst.py:1676
**Adversary:** Volle Reihe und AC-1..AC-11 belegen; Funktionslängen.
**Implementierer:** qa_gate --run: 3614 passed, 1 skipped, 0 failed. Link-Fall: mit_rechnung (vorlage.py:123) lädt nur bei Teil mail mit Rechnungslink, Ausnahme Betrag+Nummer (AC-7), LinkFehler sonst; dienst _mit_rechnung -> 422 "link" mit grund (AC-4/9/11); _zuordnen ordnet sha256(funde[0]) zu, Abruf vor der Transaktion (AC-2/3); cli (AC-10); gekürzte Text/UI in texte_de.py/app.js (AC-5/6) durch Testlauf gedeckt. Längste geänderte Funktion _zuordnen 42 Zeilen (<=50).
Code reference: src/belege/dienst.py:1416
Code reference: src/belege/eingang/gmail.py:349
Code reference: src/belege/texte_de.py:1
Code reference: src/belege/web/app.js:1

### Runde 2
**Adversary:** Zweite Runde: #236/#243 verloren? Doppelte ADR-Nummer? Verweise?
**Implementierer:** Tests (inkl. test_konnektor/test_linkabruf/Abrufweg) grün in der vollen Reihe. ADR-Dateien 0035 (IMAP), 0036 (Abrufweg), 0037 (Link-Fall) eindeutig, kein doppeltes Präfix (uniq -d leer); README.md, docs/adr/README.md, docs/architektur.md:671 verweisen auf 0037, ADR-0035/0036-Verweise der anderen Seiten unverändert. Rest: die Spec selbst nennt noch "ADR-0035" (veralteter Text im Dokument, kein Code).
Code reference: src/belege/dienst.py:62

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**VERIFIED**

3614 passed, 1 skipped; #260/#243 erhalten, ADR-Nummern eindeutig, AC-1..11 belegt. Finding LOW: Spec nennt noch ADR-0035 statt 0037 (Spec-Klarstellung nötig).

## Geprüfte Dateien

- sha256:b04f2af9f7867c2894a6e13c6d4ee78f61b7aed13cd4db5fe405db8c21bbd452  src/belege/cli.py
- sha256:549226566a2e604f8a036219a5ce7533f3a8caec52f5e69a3ecb69becb43cc71  src/belege/dienst.py
- sha256:a76291f76a20597b2b24beba994df1791fd55f6e1fa87d1aafcc8a08563162db  src/belege/eingang/gmail.py
- sha256:5239f138f663c6e625e5400e1ce97929b4a44bbc328a3cc83d9e07101d9c9435  src/belege/texte_de.py
- sha256:efd09216db7445d30e3c0afd1ddd07cb4a18300c01b49e9289d874ae8a86a3de  src/belege/vorlage.py
- sha256:3069f136b6b8f2fe2780dcf70e818abbf507ee80c59be26d9cc951a2c07ed211  src/belege/web/app.js

## Prüfbasis

- base: 4dd85703f72770b2d79d5925885dd3c5965b285d
- blob:7fbbdb1eb11ecc799b55cde1c6e1b05cfd3c4cd0  src/belege/cli.py
- blob:cea5006c56318ab142427806bfc87aa32acd3c2f  src/belege/dienst.py
- blob:da1d962bafe92df1e047fa4b95ae0ae006e0caa5  src/belege/eingang/gmail.py
- blob:a65fae6f26af5d38fb9d11609010046551ab68b0  src/belege/texte_de.py
- blob:73874fe9fbf4e150c7f0fba7eddea8c642a13107  src/belege/vorlage.py
- blob:fa63cbdb2ce18d45490ef6fe2a36823219e8e5c1  src/belege/web/app.js
- fp:6c98c133ce3e8bcde23d338fe2fa3667175eec6f318ccaa55aff2c532080d3d3  src/belege/cli.py
- fp:2726fc5126ec3ca286ab2441ba5790c4e8c9ee997dd38b6eaa3c3abfb46e5637  src/belege/dienst.py
- fp:a0bf884e18429ebd3d6b43d23163275a314dc43f6952ff5e7ba9d730a5c4be83  src/belege/eingang/gmail.py
- fp:f56588adb6538919a66066807eccaba5bf41679a77067803f230d2e1145f4578  src/belege/texte_de.py
- fp:e7d55c77424962c80f76d375561827a5edaf84eceb09bfea8a9557c1d3611004  src/belege/vorlage.py
- fp:02593bdddd4974a385254c8e9f48bb7785fffe96695550408367eb82a1f12d34  src/belege/web/app.js
