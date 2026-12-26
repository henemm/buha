# Adversary Dialog — recherche-funde-kasten
Spec: docs/specs/fast/recherche-funde-kasten.md
Datum: 2026-12-27 00:03

## Checkliste
- [x] **AC-1:** Given eine erfundene `recherche`-Tabelle mit mehreren Zeilen je Zahlung / When `recherche.lies_funde` liest / Then liefert sie je Zahlung nur die neueste Zeile, bei fehlender Tabelle oder unlesbarer Datenbank ein leeres Ergebnis, und schreibt nichts. — Beleg: Gezielter Lauf
- [x] **AC-2:** Given Zeilen mit `sicher`, `mittel` und `schwach` und `[recherche] aktiv = false` / When `GET /api/aufgaben` / Then tragen die Zahlungen keine Angaben der Recherche; mit `aktiv = true` erscheinen sie. — Beleg: Gezielter Lauf
- [x] **AC-3:** Given ein sicherer Fund auf einen offenen Anhang der Merkliste und zwei Regel-Vorschläge / When `GET /api/aufgaben` / Then steht der Fund als erster Vorschlag, trägt `recherche` mit Stufe, Sicherheit und Begründung, und der Beleg steht nicht doppelt (ist er auch Regel-Vorschlag, trägt dessen Zeile die Angaben). — Beleg: Gezielter Lauf
- [x] **AC-4:** Given ein mittlerer reiner Postfach-Fund (Prüfsumme nirgends sonst bekannt) / When `GET /api/aufgaben` / Then gibt es dazu eine Zeile mit Quelle `postfach`, Sicherheit und Begründung, nach den Regel-Vorschlägen. — Beleg: Gezielter Lauf
- [x] **AC-5:** Given ein schwacher Fund mit nächstem Schritt „Rechnung über den Link abrufen“ und eine zweite Zahlung mit `nicht_gefunden` und „beim Lieferanten anfordern“ / When `GET /api/aufgaben` / Then entsteht für beide kein Vorschlag, sondern ein Hinweis mit Stufe, Sicherheit (beim Fund), Begründung und nächstem Schritt. — Beleg: Gezielter Lauf
- [x] **AC-6:** Given ein Fund, dessen Datei inzwischen zugeordnet oder in der Merkliste weggelassen ist / When `GET /api/aufgaben` / Then fehlt der Fund (kein Vorschlag, kein Hinweis auf ihn). — Beleg: Gezielter Lauf
- [x] **AC-7:** Given ein mittlerer Postfach-Fund und ein `FakeGmail` mit der Mail / When `GET …/fund/{sha256}/datei` / Then kommt die Datei unverändert, es wird nichts archiviert; für eine fremde Prüfsumme, einen schwachen Fund oder eine nicht offene Zahlung: 404. — Beleg: Gezielter Lauf
- [x] **AC-8:** Given derselbe Fund / When `POST …/zuordnen` mit seiner Prüfsumme / Then liegt die Datei unverändert im Archiv, `zuordnung` hat genau eine neue Zeile mit Regel `manuell`, die Merkliste ist unverändert, die Zahlung ist nicht mehr offen. — Beleg: Gezielter Lauf
- [x] **AC-9:** Given ein Zuordnen für eine Prüfsumme, die kein Fund dieser Zahlung ist, für einen schwachen Fund, für eine Mail, die im Postfach nicht mehr liegt, und bei Gmail-Fehler / When `POST …/zuordnen` / Then 404, 404, 410 `weg` bzw. 503 `postfach`, und weder Archiv noch `zuordnung` ändern sich. — Beleg: Gezielter Lauf
- [x] **AC-10:** Given die Web-App (Desktop) mit erfundenen Daten und je einem sicheren, mittleren und schwachen Fund auf drei Zahlungen / When die Zahlungen nacheinander gewählt werden / Then zeigt der Kasten beim sicheren Fund die Marke „Sicher“ ganz oben, beim mittleren Sicherheit und Begründung, beim schwachen nur den Hinweis mit „Nächster Schritt: …“ ohne „Zuordnen“; ohne Funde sieht der Kasten aus wie bisher. — Beleg: Gezielter Lauf
- [x] **AC-11:** Given der sichere Fund eines reinen Postfach-Funds in der Web-App / When „Zuordnen“ geklickt wird / Then verschwindet die Zahlung, die Leiste zeigt „Beleg zugeordnet: {name}“, und das Archiv enthält die Datei. — Beleg: Gezielter Lauf
- [x] **AC-12:** Given die Texte der Recherche im Kasten / When der Katalog `texte_de.TEXTE` geprüft wird / Then stehen alle neuen Texte darin, und kein Text der Oberfläche enthält ein Git-, Test- oder Werkzeugwort. — Beleg: Gezielter Lauf

## Dialog

### Runde 1
**Adversary:** Nach dem Neuaufsetzen auf den Hauptstand mit #171: bleiben AC-1 bis AC-12 erfuellt, und stoert `_vorschlaege` (Funde plus `stapel[...]["zahlungen"]`) sich gegenseitig?
**Implementierer/Nachweis:** Gezielter Lauf `-k "fund or 171 or 177"`: 46 passed. Oberflaeche `-k "177 or 171"`: 15 passed (AC-10/11/12 und 171-AC3/4/5). Dateien test_recherche, test_dienst, test_zuordnung: 592 passed. Code: `_vorschlaege` berechnet erst je Zahlung die Regel-Vorschlaege und mischt dann den Fund ein (`_mit_fund`); danach bildet es `offen` aus `kandidaten` (ohne Quelle beleg) und `zuordnung.zahlungsvorschlaege`, das nur Felder der Zahlung wie betrag, gegenpartei, zweck, datum liest (zuordnung.py:164-177), nicht `vorschlaege` oder `hinweis`. Ein reiner Postfach-Fund steht nicht in `kandidaten`, bekommt also keinen Stapel-Eintrag, die Umkehrung bleibt unberuehrt. Beide Funktionen sind unveraendert nutzbar; `_vorschlaege` hat nur einen Aufrufer (dienst.py:428).
Code reference: src/belege/dienst.py:460
Code reference: src/belege/recherche.py:1
Code reference: src/belege/texte_de.py:1
Code reference: src/belege/web/app.js:1

### Runde 2
**Adversary:** Gezielter Neuangriff auf die Zusammenfuehrung: (a) eine Zahlung mit sicherem Fund UND Stapel-Eintrag aus #171 im selben /api/aufgaben-Aufruf, (b) Zuordnen eines Postfach-Funds nach der Zusammenfuehrung, (c) doppelte Schluessel oder Funktionen in texte_de.py und app.js.
**Implementierer/Nachweis:** (a) Probe in einer Kopie im Scratchpad (nichts am Repo geaendert): offener Anhang mit sicherem Fund auf Z1; die Zahlung traegt den Fund als ersten Vorschlag mit `recherche` (Stufe sicher), der Stapel-Eintrag traegt `zahlungen` = [Z1] ohne `recherche`: bestanden. (b) test_177_ac8 (Zuordnen eines Postfach-Funds, eine Zeile `manuell`, Archiv unveraendert) bestanden, ebenso 177-ac11 in der Oberflaeche (15 passed). (c) Skript-Pruefung: keine doppelten Schluessel in texte_de.py, keine doppelten Funktionsnamen in app.js, `node --check app.js` ok, texte_de.py parst.
Code reference: src/belege/dienst.py:460
Code reference: src/belege/recherche.py:1
Code reference: src/belege/texte_de.py:1
Code reference: src/belege/web/app.js:1

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**VERIFIED**

Alle AC mit gezielten Laeufen belegt; Zusammenspiel mit #171 ohne gemeinsame Felder, Gegenprobe-Tests gruen.

## Geprüfte Dateien

- sha256:cbe9efbf4e9fad69a643099b6149ec2b71b2fefbba3a406685c02f20e0763234  src/belege/dienst.py
- sha256:5af4e552f10468e247359c557274a350fc447a8cf5b6391e9c724cd13765baaf  src/belege/recherche.py
- sha256:78b76db4a36db11e3771e74fa49de81f66146aee947a5ffeb03eece89b763fe3  src/belege/texte_de.py
- sha256:7df7f3059f6b765b07a9557bc51e23f7eaa1356104edd46e5099ea5ae5a43c0f  src/belege/web/app.js

## Prüfbasis

- base: 1276e3d6d0ae64c158fd8ff390e2be173acb804e
- blob:17486009bd54836d3d59760a435f360b1d725aa7  src/belege/dienst.py
- blob:817ce386ca7ec1f7f56dbbfa46af17614bebb325  src/belege/recherche.py
- blob:8305d1f456806cc3c3b3d774df8df48cd63a8dfc  src/belege/texte_de.py
- blob:409b9a83c90ca51647a2ce4f8668eb5330d66baa  src/belege/web/app.js
- fp:0231413f3d8d989b41c13ce06804bfd55c06fe0a1713bc667b2b780f021e73ea  src/belege/dienst.py
- fp:f70a270b1b34b37fe5b090b3082891904e87264747eae420c9fffec171c9c05f  src/belege/recherche.py
- fp:a505aa5c198883585e1efccfe7a83b0cb8c10a4c896eeada588abb12d7eed5e2  src/belege/texte_de.py
- fp:1c60f2a925a150b096c29630518dd4a70f0eb1d6ef115d40cee8a5a52d834bfd  src/belege/web/app.js

## Verdict
**VERIFIED**

Nach Runde 2: Zusammenfuehrung mit #171 haelt, Fund und Stapel im selben Aufruf korrekt, keine Duplikate.

## Geprüfte Dateien

- sha256:cbe9efbf4e9fad69a643099b6149ec2b71b2fefbba3a406685c02f20e0763234  src/belege/dienst.py
- sha256:5af4e552f10468e247359c557274a350fc447a8cf5b6391e9c724cd13765baaf  src/belege/recherche.py
- sha256:78b76db4a36db11e3771e74fa49de81f66146aee947a5ffeb03eece89b763fe3  src/belege/texte_de.py
- sha256:7df7f3059f6b765b07a9557bc51e23f7eaa1356104edd46e5099ea5ae5a43c0f  src/belege/web/app.js

## Prüfbasis

- base: 1276e3d6d0ae64c158fd8ff390e2be173acb804e
- blob:17486009bd54836d3d59760a435f360b1d725aa7  src/belege/dienst.py
- blob:817ce386ca7ec1f7f56dbbfa46af17614bebb325  src/belege/recherche.py
- blob:8305d1f456806cc3c3b3d774df8df48cd63a8dfc  src/belege/texte_de.py
- blob:409b9a83c90ca51647a2ce4f8668eb5330d66baa  src/belege/web/app.js
- fp:0231413f3d8d989b41c13ce06804bfd55c06fe0a1713bc667b2b780f021e73ea  src/belege/dienst.py
- fp:f70a270b1b34b37fe5b090b3082891904e87264747eae420c9fffec171c9c05f  src/belege/recherche.py
- fp:a505aa5c198883585e1efccfe7a83b0cb8c10a4c896eeada588abb12d7eed5e2  src/belege/texte_de.py
- fp:1c60f2a925a150b096c29630518dd4a70f0eb1d6ef115d40cee8a5a52d834bfd  src/belege/web/app.js
