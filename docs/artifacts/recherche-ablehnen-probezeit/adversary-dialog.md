# Adversary Dialog — recherche-ablehnen-probezeit
Spec: docs/specs/fast/recherche-ablehnen.md
Datum: 2026-12-27 01:43

## Checkliste
- [x] **AC-1:** Given eine erfundene offene Zahlung („Musterhandel GmbH“, 119,00 EUR) mit einem „sicheren“ Fund (Schwellen in der Testkonfiguration gesetzt) / When die Web-App `…/fund/{sha256}/ablehnen` aufruft / Then antwortet sie 200, in `ablehnung` steht genau eine Zeile mit Zahlung, Beleg, Stufe „sicher“, Sicherheit und dem Hash der Recherche-Zeile, und `recherche` ist unverändert. — Beleg: Gesamtlauf 2625 passed, 3 skipped
- [x] **AC-2:** Given ein abgelehnter Fund / When die Zahlungen geladen werden / Then fehlt die Kennzeichnung der Recherche (bei einem Postfach-Fund die ganze Zeile); fragt die Recherche danach mit anderen Kandidaten (neuer Hash) neu und findet denselben Beleg, erscheint er wieder. — Beleg: Gesamtlauf 2625 passed, 3 skipped
- [x] **AC-3:** Given ein „mittlerer“ Fund / When er abgelehnt wird / Then gilt dasselbe wie in AC-1 und AC-2 mit Stufe „mittel“; ein zweites Ablehnen desselben Funds schreibt keine zweite Zeile (Antwort 200). — Beleg: Gesamtlauf 2625 passed, 3 skipped
- [x] **AC-4:** Given ein schwacher Fund, „nicht gefunden“, ein fremder Beleg, eine nicht offene Zahlung oder die Abnahme-Instanz / When abgelehnt wird / Then 404 bzw. 403 und nichts geschrieben; belegt der tägliche Lauf die Sperre, 409. — Beleg: Gesamtlauf 2625 passed, 3 skipped
- [x] **AC-5:** Given Desktop-Breite und erfundene Funde / When die Zeile eines Funds betrachtet wird / Then steht neben „Zuordnen“ der Knopf „Ablehnen“; ein Klick lässt den Fund verschwinden, die Zahlung und ihre Regel-Vorschläge bleiben, und beim Neuladen kommt er nicht zurück. — Beleg: Gesamtlauf 2625 passed, 3 skipped
- [x] **AC-6:** Given zwei abgelehnte „sichere“ und ein abgelehnter „mittlerer“ Fund sowie fünf „sichere“ Vorschläge insgesamt / When `belege recherche --ablehnungen` läuft / Then nennt die Ausgabe „sicher: 2 von 5 abgelehnt“ und „mittel: 1 von …“; mit `--seit` zählt nur ab dem Datum; ohne Datenbank, Tabelle oder Funde steht überall 0 und der Befehl endet mit Erfolg. — Beleg: Gesamtlauf 2625 passed, 3 skipped
- [x] **AC-7:** Given leere Schwellen / When Funde abgelehnt oder gezählt werden / Then entsteht keine Ablehnung (kein Fund hat Stufe „sicher“ oder „mittel“) und die Zählung zeigt 0, ohne Fehler. — Beleg: Gesamtlauf 2625 passed, 3 skipped
- [ ] **AC-8 (nachgelagert):** Nach Einschalten und Beginn der Probezeit zählt Claude zwei Wochen später mit `--ablehnungen --seit <Beginn>` auf dem Server und bewertet das Ergebnis; der Beginn steht in Memory. — NACHGELAGERT

## Dialog

### Runde 1
**Adversary:** AC-1 bis AC-4: Beweis, dass Route, Speicher und Filter stimmen; Stufe/Hash nie aus dem Körper; 404/403/409; doppeltes Ablehnen.
**Implementierer:** Route prüft Kennung und offene Zahlung (404), holt den Fund über _fund_von mit abgelehnt=False aus der neuesten Zeile, lehne_ab fügt in BEGIN IMMEDIATE nur ein und liefert beim zweiten Mal False (200, keine zweite Zeile); Abnahme-Instanz 403 in _zahlung_kennung vor jedem Schreiben; Sperre flock -> 409. Eigene Läufe: -k "179 or recherche or ablehn" 100 passed; Gesamtlauf 2625 passed, 3 skipped.
Code reference: src/belege/dienst.py:546
Code reference: src/belege/recherche.py:424
Code reference: src/belege/dienst.py:490

### Runde 2
**Adversary:** AC-5 bis AC-7 und Grenzfälle der Zählung/CLI: leere Schwellen, --seit-Grenzen, fehlende DB, NULL-Hash, Schreibwege dürfen recherche/zuordnung nie ändern.
**Implementierer:** Eigene Probe: zaehle ohne Datei -> 0/0 und Datei wird nicht angelegt; ohne Tabelle 0; --seit foo / 2026-13-99 / leer -> 0 ohne Fehler (keine Datumsprüfung, LOW). lehne_ab: stufe schwach oder sha None -> False. Beobachtung: bei kandidaten_hash NULL schreibt ein zweites lehne_ab eine zweite Zeile (SQL "= NULL"), produktiv wird der Hash aber immer gesetzt (recherche.py:281), also nur theoretisch (LOW). CLI --ablehnungen läuft vor Gmail und unabhängig von aktiv (cli.py:243), Tests test_179_ac6/ac7 grün, Datei-Bytes unverändert. UI: Knopf nur bei Recherche-Fund neben Zuordnen, Playwright-Test test_179_ac5 grün; 404 lädt neu, Fehler zeigt Satz im Kasten.
Code reference: src/belege/cli.py:243
Code reference: src/belege/recherche.py:466
Code reference: src/belege/web/app.js:763
Code reference: src/belege/texte_de.py:230

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**VERIFIED**

Alle Tests grün (2625 passed, 3 skipped, die Übersprungenen vorbestehend); AC-1 bis AC-7 belegt. Nur LOW-Anmerkungen: kein Datumsformat-Check bei --seit; NULL-Hash theoretisch doppelt ablehnbar.

## Geprüfte Dateien

- sha256:af6bc3614e4b58b9150e510bb3d9342144e19d64ec55e726926b58e9266f9ffa  src/belege/cli.py
- sha256:c0be5dee400315389afc18952e948bf902bce0529f9a2532f524b64826ff9faf  src/belege/dienst.py
- sha256:035cb80696c2a4761b1cfa256885da9231880a97044b5e46f1e7ad9d190abcc8  src/belege/recherche.py
- sha256:5a8c1934fa756a98081547483175466a2b637b9e5628c8a727b71677233853ef  src/belege/texte_de.py
- sha256:ecb6c4b85472c21ef68ab1a2bcdcef85eb7c5a4c99fdc2bb042dec036238707c  src/belege/web/app.js

## Prüfbasis

- base: 180eadc0812c7b59b2e441b1d7b50d85a093abc9
- blob:a19b0b4eeed5bd485d1038667d66a892994556ed  src/belege/cli.py
- blob:4710ca496312f23f509d8571dfe3d5a601139a62  src/belege/dienst.py
- blob:abf528e2ea765710ccc6d916a5fc52093b867a36  src/belege/recherche.py
- blob:59752ee94ae60d45d4b2784da0218c0e4ccf1e6c  src/belege/texte_de.py
- blob:7d627e85aaa8292cc3de05de279c9b4e2fce41a7  src/belege/web/app.js
- fp:a69b05c5b4519d1c5f083744e7e981a69385561eded1f606af9dc41c11033ce1  src/belege/cli.py
- fp:2fd7ad60070053a2c74372bbff2c9f20a82bbd7244665244d969beb8bd5896e0  src/belege/dienst.py
- fp:bd9206b425cef622f2c6098300bc382545d985110a191633d82e8039f03314bc  src/belege/recherche.py
- fp:9180e9664374239210e9f2e5e2ba8519adaecd0ed9bd057c5a3e65ddb284e8fe  src/belege/texte_de.py
- fp:46d04333ad1b004f0993396fa7ddecc0533bfd6d8ab6c184e3ef52c7d9545bfa  src/belege/web/app.js

## Geprüfte Dateien

- sha256:af6bc3614e4b58b9150e510bb3d9342144e19d64ec55e726926b58e9266f9ffa  src/belege/cli.py
- sha256:c0be5dee400315389afc18952e948bf902bce0529f9a2532f524b64826ff9faf  src/belege/dienst.py
- sha256:035cb80696c2a4761b1cfa256885da9231880a97044b5e46f1e7ad9d190abcc8  src/belege/recherche.py
- sha256:5a8c1934fa756a98081547483175466a2b637b9e5628c8a727b71677233853ef  src/belege/texte_de.py
- sha256:ecb6c4b85472c21ef68ab1a2bcdcef85eb7c5a4c99fdc2bb042dec036238707c  src/belege/web/app.js

## Prüfbasis

- base: 180eadc0812c7b59b2e441b1d7b50d85a093abc9
- blob:a19b0b4eeed5bd485d1038667d66a892994556ed  src/belege/cli.py
- blob:4710ca496312f23f509d8571dfe3d5a601139a62  src/belege/dienst.py
- blob:abf528e2ea765710ccc6d916a5fc52093b867a36  src/belege/recherche.py
- blob:59752ee94ae60d45d4b2784da0218c0e4ccf1e6c  src/belege/texte_de.py
- blob:7d627e85aaa8292cc3de05de279c9b4e2fce41a7  src/belege/web/app.js
- fp:a69b05c5b4519d1c5f083744e7e981a69385561eded1f606af9dc41c11033ce1  src/belege/cli.py
- fp:2fd7ad60070053a2c74372bbff2c9f20a82bbd7244665244d969beb8bd5896e0  src/belege/dienst.py
- fp:bd9206b425cef622f2c6098300bc382545d985110a191633d82e8039f03314bc  src/belege/recherche.py
- fp:9180e9664374239210e9f2e5e2ba8519adaecd0ed9bd057c5a3e65ddb284e8fe  src/belege/texte_de.py
- fp:46d04333ad1b004f0993396fa7ddecc0533bfd6d8ab6c184e3ef52c7d9545bfa  src/belege/web/app.js
