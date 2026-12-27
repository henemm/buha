# Adversary Dialog — link-fall-zuordnen
Spec: docs/specs/fast/link-fall-zuordnen.md
Datum: 2026-12-27 21:36

## Checkliste
- [x] **AC-1:** Given ein offener erfundener Link-Fall (Mail „Ihre Quittung“ ohne Betrag mit Link `https://shop.example/receipts/abc/download`) und ein Abruf, der ein erkennbares Rechnungs-PDF liefert / When der Nutzer „Archivieren“ wählt (`POST /api/aufgaben/<h>/archivieren`) / Then liegen im Archiv das PDF (`<mail_id>/link`) und die Mail (`<mail_id>/mail`), und der Eintrag ist nicht mehr in der Merkliste. — Beleg: Zielsuite 863 passed
- [x] **AC-2:** Given derselbe Link-Fall und eine offene erfundene Zahlung / When der Nutzer ihn der Zahlung zuordnet (`POST /api/zahlungen/<z>/zuordnen`) / Then sind PDF und Mail archiviert, der Zahlung ist die Prüfsumme des PDFs zugeordnet (nicht die der Mail), und die Antwort nennt den Namen des PDFs. — Beleg: Zielsuite 863 passed
- [x] **AC-3:** Given derselbe Link-Fall als Hinweis-Vorschlag „zuordnen“ an einer Zahlung / When der Nutzer den Vorschlag übernimmt (`POST /api/zahlungen/<z>/hinweis/<nr>/uebernehmen`) / Then gilt dasselbe wie in AC-2. — Beleg: Zielsuite 863 passed
- [x] **AC-4:** Given ein Link-Fall, dessen Link nur eine Anmeldeseite liefert (oder nicht erreichbar ist, oder ein PDF, das kein Beleg ist) / When der Nutzer archiviert oder zuordnet / Then antwortet der Dienst mit 422, Fehlerwort `link` und dem Grund (etwa „Rechnung nur im Kundenportal“), nichts ist archiviert oder zugeordnet, und der Eintrag ist weiter offen. — Beleg: Zielsuite 863 passed
- [x] **AC-5:** Given ein Link-Fall, dessen Link nicht ladbar ist / When das Konnektor-Werkzeug `archivieren` ihn archivieren soll / Then meldet das Werkzeug den Text „Die Rechnung hinter dem Link ließ sich nicht laden: <Grund>. …“, und nichts ist archiviert. — Beleg: Zielsuite 863 passed
- [x] **AC-6:** Given ein Link-Fall mit nicht ladbarem Link / When die Web-App die Ablehnung beim Archivieren oder Zuordnen anzeigt / Then steht dort der neue Text samt Grund, nicht „Verbindung“ (UI-Test im Browser). — Beleg: Zielsuite 863 passed
- [x] **AC-7:** Given eine erfundene Mail mit Rechnungslink, die selbst Betrag und Nummer trägt, und ein nicht ladbarer Link / When der Nutzer archiviert / Then wird die Mail allein archiviert wie bisher. — Beleg: Zielsuite 863 passed
- [x] **AC-8:** Given ein offener PDF-Anhang oder eine Mail ohne Rechnungslink / When der Nutzer archiviert oder zuordnet / Then wird kein Link abgerufen, und das Ergebnis ist dasselbe wie bisher. — Beleg: Zielsuite 863 passed
- [x] **AC-9:** Given ein Link-Fall, dessen geladene Datei schon einer anderen Zahlung gehört / When der Nutzer ihn zuordnet / Then antwortet der Dienst mit 409 „vergeben“, und nichts wird archiviert. — Beleg: Zielsuite 863 passed
- [x] **AC-10:** Given ein Link-Fall mit ladbarer Rechnung / When `belege entscheiden --nimm <kennung>` läuft / Then sind Datei und Mail archiviert wie in AC-1. — Beleg: Zielsuite 863 passed
- [x] **AC-11:** Given ein erfundener Link-Fall, der nicht in der Merkliste steht, sondern als Postfach-Fund eines Hinweis-Vorschlags (#247, `mail_id`) kommt / When der Nutzer den Vorschlag „zuordnen“ übernimmt / Then gilt dasselbe wie in AC-2, und bei nicht ladbarem Link dasselbe wie in AC-4. — Beleg: Zielsuite 863 passed

## Dialog

### Runde 1
**Adversary:** Konfliktaufloesung in dienst.py/test_dienst.py falsch? Wechselwirkung #252/#268 mit #249-Wegen? Rueckgabe-Arity von _zuordnen (jetzt 3-Tupel) bei zweitem Aufrufer?
**Implementierer:** Importzeile ffuehrt belegpruefung und linkabruf zusammen (dienst.py:30-31). Einziger weiterer Aufrufer von _zuordnen (dienst.py:1193, Hinweis-Aktion) ignoriert den Rueckgabewert, also unkritisch. beleg_pruefen/_pruefen_urteil (dienst.py:1374-1412) ist read-only, ruft weder _archivieren, _zuordnen noch _mit_rechnung; eigener _Abbruch ohne mehr, kompatibel mit dem neuen Konstruktor (**mehr leer). Katalogtest: link.fehler (texte_de.py:283) plus WORTLAUTE_252 (test_dienst.py:222) beide vorhanden; konnektor.fehler.link verweist auf link.fehler (texte_de.py:520). Keine Konfliktmarker in src/tests. _Abbruch mit mehr wird in aufgabe_entscheiden, _vorschlag_entscheiden, zahlung_zuordnen und Konnektor (konnektor.Fehler(**ab.mehr)) durchgereicht. Alle Wege _archivieren (1660), _zuordnen/_aus_der_merkliste/_mit_rechnung (632-660, 1413-1456), CLI (cli.py:380) unveraendert gegenueber der VERIFIED-Fassung.
Tests: Zielsuite 863 passed; test_oberflaeche -k 249: 4 passed; Gesamtlauf 3526 passed, 1 skipped, 0 failed.
Code reference: src/belege/dienst.py:1413

### Runde 2
**Adversary:** Abdeckung aller geaenderten Dateien.
**Implementierer:** Alle sechs Dateien geprueft, keine Konfliktmarker, Tests gruen.
Code reference: src/belege/cli.py:380
Code reference: src/belege/dienst.py:1660
Code reference: src/belege/eingang/gmail.py:277
Code reference: src/belege/texte_de.py:283
Code reference: src/belege/vorlage.py:139
Code reference: src/belege/web/app.js:1

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (precondition_origins.default_lang)

## Verdict
**VERIFIED**

Konfliktaufloesung korrekt, keine Wechselwirkung mit #252/#268, Tests gruen.

## Verdict
**VERIFIED**

Alle Punkte belegt, keine Befunde.

## Geprüfte Dateien

- sha256:03b1654670366429c85cb331812a7c75059584c8a358bed483fcaa0ac37f5293  src/belege/cli.py
- sha256:f117f7221c5acb145397719885c0f31631cf708807fa53dfa618618d3b645400  src/belege/dienst.py
- sha256:a76291f76a20597b2b24beba994df1791fd55f6e1fa87d1aafcc8a08563162db  src/belege/eingang/gmail.py
- sha256:54ae3568b76a2417d750323e6124ce0d4cd79dd927ff707a02174f298024867f  src/belege/texte_de.py
- sha256:0517e0f14945aaf9a4e531feb453502669e247dd77903de066168f039d5e369e  src/belege/vorlage.py
- sha256:c53194d80554af94863d45eb8764063fc559aa3e46a1e1767e02cd22e94916bf  src/belege/web/app.js

## Prüfbasis

- base: fb50b47ac11df7bc4e935cc56b183dc03cb63861
- blob:ba21e75351286b1384428332edfff6180b42e25e  src/belege/cli.py
- blob:ec3763fd53159ce9216bab9127ace7d05d8cc9b2  src/belege/dienst.py
- blob:da1d962bafe92df1e047fa4b95ae0ae006e0caa5  src/belege/eingang/gmail.py
- blob:96c32b98b67a84bf433a561ede8d25745d38b49e  src/belege/texte_de.py
- blob:ec49aaa8579e93a96252681524f5ba30fbe32814  src/belege/vorlage.py
- blob:fa00f61a8aaf857b2de6727da6871e2bd5659b83  src/belege/web/app.js
- fp:423a6fe09766a6668571fd9d00fe3cdc4a4d2344cd3504a0b120b642ba1e7308  src/belege/cli.py
- fp:bbcf73ea98a5654c57e74f63ece943d7e70b868e7823b3ec70e5de8873888d9f  src/belege/dienst.py
- fp:a0bf884e18429ebd3d6b43d23163275a314dc43f6952ff5e7ba9d730a5c4be83  src/belege/eingang/gmail.py
- fp:f56588adb6538919a66066807eccaba5bf41679a77067803f230d2e1145f4578  src/belege/texte_de.py
- fp:370a778370d4bc04acb5433895365304c471655ae909cdba29df938394bfe587  src/belege/vorlage.py
- fp:02593bdddd4974a385254c8e9f48bb7785fffe96695550408367eb82a1f12d34  src/belege/web/app.js
