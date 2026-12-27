# Adversary Dialog — hinweis-zahlung
Spec: docs/specs/fast/hinweis-zahlung.md
Datum: 2026-12-27 06:59

## Checkliste
- [x] **AC-1:** Given „Die Rechnung kommt immer per Mail von Buchhaltung@Lieferant.example“ und eine Gegenpartei mit Namen / When `deute` / Then Vorschlag `quelle` mit `buchhaltung@lieferant.example` und der Begründung mit Adresse und Name. — Beleg: Probelauf: AC-1 quelle buchhaltung
- [x] **AC-2:** Given „Steuervorauszahlung, braucht keinen Beleg“ / When `deute` / Then Vorschlag `kein-beleg` mit Grund `finanzamt`, `immer` falsch; „Privat bezahlt“ ergibt `privat`, „Kontoführungsgebühr der Bank“ `bankgebuehr`, „Übertrag aufs eigene Tagesgeldkonto“ `umbuchung`. — Beleg: Probelauf: AC-1 quelle buchhaltung
- [x] **AC-3:** Given „Das ist jeden Monat die Steuer, alle Zahlungen an die merken“ und eine Gegenpartei mit Namen / When `deute` / Then `finanzamt` mit `immer` wahr und der Begründung „Gilt für alle Zahlungen an {name}.“; ohne Namen `immer` falsch. — Beleg: Probelauf: AC-1 quelle buchhaltung
- [x] **AC-4:** Given „Rechnung vom Steuerberater kommt noch“, „nicht privat“, „privat, Bankgebühr“, zwei Adressen, Adresse plus „Steuer“, „Gehört zur Rechnung vom 3.12.“ / When `deute` / Then jeweils kein Vorschlag. — Beleg: Probelauf: AC-1 quelle buchhaltung
- [x] **AC-5:** Given eine offene Zahlung und Schreibrecht / When `POST …/hinweis` mit einem Regeltreffer / Then 200, Stand `vorschlag`, Verlauf mit Hinweis und Vorschlag samt Datum; ohne Treffer Stand `wartet` und nur der Hinweis; die Aufgabenliste zeigt `hinweis_stand` und `hinweise` dieser Zahlung. — Beleg: Probelauf: AC-1 quelle buchhaltung
- [x] **AC-6:** Given ein offener Vorschlag `kein-beleg` / When `…/uebernehmen` / Then die Zahlung steht als „Kein Beleg nötig“ mit dem Wortlaut des Grundes wie beim Knopf (mit `immer` auch die Regel der Gegenpartei), ist nicht mehr offen, Stand `erledigt`; ein offener Vorschlag `quelle` landet als eigene Belegquelle der Gegenpartei, die Zahlung bleibt offen. — Beleg: Probelauf: AC-1 quelle buchhaltung
- [x] **AC-7:** Given ein offener Vorschlag / When `…/verwerfen` / Then Stand `verworfen`, nichts ausgeführt, die Zahlung bleibt offen; ein zweites Übernehmen oder Verwerfen desselben Vorschlags und ein Vorschlag, auf den schon ein neuerer Hinweis folgte, ergeben 409 `nicht-offen`. — Beleg: Probelauf: AC-1 quelle buchhaltung
- [x] **AC-8:** Given leerer oder über 500 Zeichen langer Text, unbekannte oder nicht offene Zahlung, unbekannte nr, nur lesen / Then 400 `text`, 404, 404, 403; nichts gespeichert. — Beleg: Probelauf: AC-1 quelle buchhaltung
- [x] **AC-9:** Given eine Zahlung, deren Vorschlag übernommen wurde / When das Quartalspaket entsteht / Then steht der Hinweistext in der Spalte „Hinweis“ der Zahlungsliste, der Grund wie heute; Zahlungen ohne Hinweis haben die Spalte leer; eine `bewegungen.sqlite` ohne Tabelle `zahlung_hinweis` liest sich ohne Fehler und ohne angelegt zu werden. — Beleg: Probelauf: AC-1 quelle buchhaltung

## Dialog

### Runde 1
**Adversary:** AC-1 bis AC-4 (Regel): eigener Probelauf von deute() mit den Spec-Sätzen und Grenzfällen (Steuerberater, "nicht privat", "privat, Bankgebühr", zwei Adressen, Adresse+Steuer, Großschreibung, "Bank-Gebühr", "Steuerzahlung an eigenes Konto").
**Implementierer:** Probelauf: AC-1 quelle buchhaltung@lieferant.example mit Begründung; AC-2 finanzamt/privat/bankgebuehr/umbuchung, immer falsch; AC-3 finanzamt immer wahr mit Namen, ohne Namen falsch; AC-4 alle sechs None. "Bank-Gebühr" (getrennt) ergibt None (nie raten, kein Bruch). Mehrere Gründe -> None.
Code reference: src/belege/zahlungshinweis.py:55
Code reference: src/belege/texte_de.py:162

### Runde 2
**Adversary:** AC-5 bis AC-9 und die drei bekannten Punkte. Tests: 774 passed (test_zahlungshinweis, test_dienst, test_uebergaben, test_zuordnung, test_datev). Gelesen: dienst.py zahlung_hinweis (400 vor 404, 403 in _zahlung_kennung, Schreiben nur über Speicher mit BEGIN IMMEDIATE), zahlung_hinweis_entscheiden (404 unbekannte nr, 409 nicht-offen, Entscheidung im selben Schreibvorgang auf "jüngster Eintrag" geprüft), lies()/lies_ohne_beleg (mode=ro, Tabelle fehlt -> leer, nichts angelegt), CSV-Spalte "Hinweis" nach "Grund".
**Implementierer:** Tests belegen AC-5 (Vorschlag, wartet, Aufgabenliste), AC-6 (kein-beleg mit/ohne immer, quelle bleibt offen), AC-7 (verwerfen, zweites 409, neuerer Hinweis 409), AC-8 (400/404/403/409 lauf, nichts gespeichert), AC-9 (test_uebergaben). Punkt 1: Aktion vor Entscheidung ist laut Spec so gewollt ("erst nach Erfolg"); Doppelklick führt idempotent aus (kein_beleg gibt False -> 404, quelle INSERT idempotent), nur 409/404 statt 200 beim Zweiten; bei Datenbankfehler zwischen Aktion und Entscheidung bleibt der Vorschlag offen, bei kein-beleg ist die Zahlung dann aber nicht mehr offen (404 beim Wiederholen) und der Hinweis erreicht das Paket nicht: enges Fenster, LOW. Punkt 2: dieselbe Offen-Definition (_offene_zahlungen) wie Belegquelle-Knopf, spec-konform. Punkt 3: Steuerzahlung -> finanzamt steht in der Spec.
Code reference: src/belege/dienst.py:1065
Code reference: src/belege/dienst.py:1100
Code reference: src/belege/zuordnung.py:547
Code reference: src/belege/datev/paket.py:412

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**VERIFIED**

774 Tests grün, eigener Probelauf der Regel deckt AC-1 bis AC-4; Dienst, Übergabe und Nur-Lesen geprüft. Offen nur LOW: Aktion vor Entscheidung (Fenster bei Datenbankfehler), "Bank-Gebühr" mit Trennstrich trifft nicht (nie raten).

## Geprüfte Dateien

- sha256:1d42a59083c63150baec34bb753e57fe73383cf8f4eab7a49b3bf9b21a8f9520  src/belege/datev/paket.py
- sha256:a7218b609671759293a1e41f2fc75d489d28445d18926f6e04d9fa81ba140e1b  src/belege/dienst.py
- sha256:b838811ac485b6f0f6c36e4d7b580f7f47fd1d67e7b8fc57a80604bfa21891d6  src/belege/texte_de.py
- sha256:4c67402cd5a5be0ba40388328b9ad2fae910d4ddd40a657c9a5a43e0e085fc6f  src/belege/zahlungshinweis.py
- sha256:02ba8139f246f16b890d2a9dbf85d54a0ae2c122bf96d9d25ab85c8e5669ade8  src/belege/zuordnung.py

## Prüfbasis

- base: 8bfb84a2310c95d78a6a9bf81d35ebe3fd0ff52e
- blob:5f5bc61775033985ef4a465451eb0e800b833fdf  src/belege/datev/paket.py
- blob:0542b62cd4df1579f755e8fb4e2f222446d0525e  src/belege/dienst.py
- blob:d3e823e5ec5bba6fa29cee30315967db7380e019  src/belege/texte_de.py
- blob:f177e2c074383ac6d1394279a7f1114e319b5564  src/belege/zahlungshinweis.py
- blob:8568b595b5cb86d3c537f5b8c0220a636e920f4a  src/belege/zuordnung.py
- fp:65408703013b9bb26fb2b188cd7697a71c62198a7e41e1928f3c0459f3786f43  src/belege/datev/paket.py
- fp:775afab7350621aff9894670a960f2966b5e15e9f0c38c2cf3eefc4203981e04  src/belege/dienst.py
- fp:d7c2d11f9d675362b452c0aaf09b09c1ce3f0275058148ea8775ffb4942997c4  src/belege/texte_de.py
- fp:199dd8bf2181502e20c4a880302658ddc8413e7164139f90c81b301509e2c530  src/belege/zahlungshinweis.py
- fp:48c26baed799e803d96d09e2fbc9266ecbd96460d6f5f5d5288654752fc25a2c  src/belege/zuordnung.py
