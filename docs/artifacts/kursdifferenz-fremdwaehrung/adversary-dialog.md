# Adversary Dialog — kursdifferenz-fremdwaehrung
Spec: docs/specs/fast/kursdifferenz-fremdwaehrung.md
Datum: 2026-12-25 21:30

## Checkliste
- [x] **AC-1:** Given eine erfundene EZB-Datei mit USD-Kursen für Montag und Mittwoch (Dienstag fehlt) / When `kurs("USD", Dienstag)` und `kurs("USD", Mittwoch)` / Then Kurs von Montag bzw. von Mittwoch; Zeilen mit „N/A“ zählen als fehlend und fallen auf den davorliegenden Tag zurück; eine Währung ohne Kurs liefert None. — Beleg: Probe mit erfundener Kurstabelle
- [x] **AC-2:** Given Beleg USD 20,00 und Kurs 1,0800 / When der Euro-Betrag gerechnet wird / Then 18,52 € (kaufmännisch gerundet, ganze Cent). — Beleg: gibt 1852 Cent (AC-2)
- [x] **AC-3:** Given dieser Beleg, zugeordnete Zahlung 18,55 € / When `gebuchte` läuft / Then steht er mit 18,52 € in `gebucht` und `kursdifferenz = 3` Cent; bei Zahlung genau 18,52 € ist die Differenz 0. — Beleg: Differenz Zahlung minus EZB bei
- [x] **AC-4:** Given Beleg mit zwei Steuer-Teilen (15.00 und 5.00 USD) / When gebucht / Then ergeben die anteilig umgerechneten Teile genau den EZB-Betrag (Rest auf den letzten Teil). — Beleg: Rest geht auf den letzten Teil
- [x] **AC-5:** Given Fremdwährungsbeleg ohne Kurs bzw. ohne zugeordnete Zahlung / Then bleibt er offen mit „Fremdwährung ohne Kurs“ bzw. „Fremdwährung ohne Euro-Betrag“. — Beleg: Offen-Gründe: buchungen.py:79-82
- [x] **AC-6:** Given Beleg mit Differenz +3 Cent (Zahlung höher) / When das Paket gebaut wird / Then gibt es neben dem Belegposten (18,52 €) einen Posten auf dem Kursdifferenzkonto über 0,03 €, Gegenkonto Personenkonto, gleiche Belegnummer, Text „Kursdifferenz …“, Verlust im Soll; Zahlung niedriger als Beleg-Euro: Gewinn im Haben; bei einer Gutschrift jeweils umgekehrt; bei Differenz 0 kein Zusatzposten. — Beleg: Soll/Haben: paket.py:210-221
- [x] **AC-7:** Given Differenz ≠ 0 und fehlendes `kursdifferenzkonto` / When das Paket erzeugt wird / Then Abbruch mit Meldung, die den Eintrag nennt; ohne Differenzposten bleibt alles wie bisher. — Beleg: Fehlendes Konto: paket.py:213-216
- [x] **AC-8:** Given EUR-Belege oder Belege ohne Währung / Then Betrag, Zuordnung und Paket unverändert. — Beleg: daher ändert die Umkehr im Ausgangskreis den EUR-Pfad nicht (AC-8)
- [x] **AC-9:** Der Kursabruf lädt nur nach, wenn Datei fehlt oder Belegtag nicht abgedeckt und Datei älter als eine Stunde; bei Netzfehler bleibt der Beleg mit „Fremdwährung ohne Kurs“ offen, es bricht nichts ab. — Beleg: lade() mit IncompleteRead gibt ohne Datei 0 Tage
- [ ] **AC-10 (nachgelagert):** Die Messung am eigenen Bestand (Server, Wegwerf-Kopie, nur lesend) zeigt: Fremdwährungsbeträge stimmen mit dem Steuerbüro überein, kein Schritt der Gesamtprüfung wird schlechter; im Ticket steht nur das Ergebnis ohne Zahlen aus dem Bestand. — NACHGELAGERT

## Dialog

### Runde 1
**Adversary:** Testlauf der fünf Testdateien: 360 passed, 0 failed. Eigene Probe mit erfundener Kurstabelle (Mo 2026-03-02 USD 1.1000, Mi 2026-03-04 USD 1.0800 und JPY N/A): Beleg 2026-03-04 USD 20,00 gibt 1852 Cent (AC-2), USD am 2026-03-01 (vor Dateibeginn) gibt None, JPY mit N/A am Mittwoch fällt auf Montag zurück (150) bzw. liefert 13 Cent bei 20 JPY, Kleinbuchstabe "usd" gibt None (kein Absturz), in_euro(5 Cent, 2) = 3 und in_euro(-5, 2) = -3 (kaufmännisch von Null weg). Code: src/belege/kurse.py:44 (letzter Tag nicht nach dem Belegtag, Währung muss im Tag vorhanden sein), :47-52 (N/A, 0, negativ, nicht endlich zählen als fehlend), :55-57 (ROUND_HALF_UP). Teile-Rest: src/belege/buchungen.py:65-76, Rest geht auf den letzten Teil; Differenz Zahlung minus EZB bei :79-86 (Differenz 0 bleibt 0, paket.py:204 `if z.get("kursdifferenz")` erzeugt dann keinen Zusatzposten). Offen-Gründe: buchungen.py:79-82 und :98-99 (ohne Kurs vor ohne Euro-Betrag). Soll/Haben: paket.py:210-221 und :300-302; Kunden-Gutschrift bleibt nach buchungen.py:108 offen, daher ändert die Umkehr im Ausgangskreis den EUR-Pfad nicht (AC-8). Fehlendes Konto: paket.py:213-216 wirft ListenFehler mit "[datev] kursdifferenzkonto fehlt". Nachladen: kurse.py:92 (nur bei fehlender Datei oder nicht abgedecktem Tag und älter als 3600 s), :102-105 (Netzfehler: alte Datei bleibt, mtime wird erneuert).
**Implementierer:** Die Tests belegen das je AC.

### Runde 2
**Adversary:** Gegenprobe mit Randfällen. (1) Negative Beträge: src/belege/kurse.py:71 rechnet `int(a.brutto * 100)` ohne abs(); alle Nachbarstellen nehmen abs (src/belege/buchungen.py:112 `abs(a.brutto)`, src/belege/zuordnung.py:72-76). Probe: euro_betrag mit brutto -20.00 USD gibt -1852; buchungen.py:97 weist w["betrag"] <= 0 als "ohne Betrag" zurück, die Fremdwährungs-Lieferantengutschrift mit negativem Brutto bliebe offen (vor #140 kam der Betrag aus der Zahlung und war positiv). Befund F001. (2) Netzfehler: kurse.py:21 FEHLER = (OSError, ValueError, KeyError, BadZipFile). Probe: http.client.IncompleteRead ist weder OSError noch ValueError (issubclass gibt False); urlopen(...).read() in kurse.py:77 wirft sie bei abgebrochener Übertragung, sie läuft durch lade() bis in uebergaben.bestand und bricht ab, obwohl AC-9 "es bricht nichts ab" fordert. Befund F002. (3) Privat bezahlter Kreditor: paket.py:221 kopiert den Belegposten, dessen personenkonto dann das Verrechnungskonto ist; die Kursdifferenz geht dann gegen das Verrechnungskonto statt gegen das Personenkonto des Lieferanten. Spec nennt Personenkonto; Fall in der Spec nicht behandelt, Befund F003 (Spec-Klarstellung). (4) Mehrere Teile: posten[-1] ist der letzte Teil, die Kopie setzt bu="" und eigenes Konto, ok. Differenz 0 und Euro-Belege unberührt (Tests grün). Nicht gebrochen: Kurstag vor Dateibeginn, Wochenende, N/A, Rundung, Differenz 0, fehlendes Konto, alte Datei bei Netzfehler (OSError).
**Implementierer:** keine Antwort (nur lesende Prüfung).

Finding:
  ID: F001
  Severity: MEDIUM
  Category: edge_case
  Code reference: src/belege/kurse.py:71
  Description: euro_betrag rechnet int(a.brutto * 100) ohne abs(); negatives Brutto gibt negativen Euro-Betrag (Probe: -1852).
  Spec requirement: AC-2 / AC-5 — Euro-Betrag je Fremdwährungsbeleg, Gutschrift soll gebucht werden können
  Conflict: buchungen.py:97 wertet Betrag <= 0 als "ohne Betrag"; ein USD-Lieferantengutschrift mit negativem Brutto bleibt offen, anders als in zuordnung.py:72 und buchungen.py:112, die abs() nehmen.
  Remediation: abs(a.brutto) verwenden.

Finding:
  ID: F002
  Severity: MEDIUM
  Category: edge_case
  Code reference: src/belege/kurse.py:21
  Description: FEHLER fängt http.client.HTTPException (IncompleteRead, BadStatusLine) nicht ab.
  Spec requirement: AC-9 — bei Netzfehler bleibt der Beleg offen, es bricht nichts ab
  Conflict: Abgebrochene Übertragung lässt lade() und damit bestand() mit Ausnahme scheitern.
  Remediation: http.client.HTTPException in FEHLER aufnehmen, Test mit holen, der IncompleteRead wirft.

Finding:
  ID: F003
  Severity: LOW
  Category: spec_violation
  Code reference: src/belege/datev/paket.py:221
  Description: Spec-Klarstellung nötig: Bei privat bezahltem Kreditorbeleg steht das Verrechnungskonto als Gegenkonto der Kursdifferenz, nicht das Personenkonto des Lieferanten.
  Spec requirement: AC-6 — Gegenkonto = Personenkonto des Lieferanten
  Conflict: Spec lässt den Privatfall offen; die Frage: gilt das Verrechnungskonto?
  Remediation: In der Spec festhalten.

Confirmation:
  AC: AC-1
  Code reference: src/belege/kurse.py:44
  Evidence: Probe gab Montagskurs für Dienstag, None vor Dateibeginn und für unbekannte Währung, N/A fällt zurück.
  Status: CONFIRMED

Confirmation:
  AC: AC-2
  Code reference: src/belege/kurse.py:57
  Evidence: Probe 20,00 USD zu 1,0800 gibt 1852 Cent, ROUND_HALF_UP.
  Status: CONFIRMED

Confirmation:
  AC: AC-3
  Code reference: src/belege/buchungen.py:84
  Evidence: kursdifferenz = gezahlt - euro; Tests in test_buchungen.py grün.
  Status: CONFIRMED

Confirmation:
  AC: AC-4
  Code reference: src/belege/buchungen.py:72
  Evidence: Rest auf den letzten Teil, Summe = EZB-Betrag.
  Status: CONFIRMED

Confirmation:
  AC: AC-5
  Code reference: src/belege/buchungen.py:81
  Evidence: Gründe "Fremdwährung ohne Kurs" bzw. "ohne Euro-Betrag" getrennt.
  Status: CONFIRMED

Confirmation:
  AC: AC-6
  Code reference: src/belege/datev/paket.py:218
  Evidence: Betrag |Differenz|, gutschrift = Gutschrift != (Differenz < 0), Probe der Richtungen und Tests test_140_ac6 grün.
  Status: CONFIRMED

Confirmation:
  AC: AC-7
  Code reference: src/belege/datev/paket.py:213
  Evidence: ListenFehler nennt "[datev] kursdifferenzkonto"; config.py:24 liest den Eintrag, uebergaben.py:181 reicht ihn durch.
  Status: CONFIRMED

Confirmation:
  AC: AC-8
  Code reference: src/belege/uebergaben.py:66
  Evidence: euro_je_beleg gibt für EUR und ohne Währung leeres Dict (kurse.py:111-113), kein Kursabruf; Kundengutschriften bleiben offen (buchungen.py:108).
  Status: CONFIRMED

Finding-Bezug AC-9: DISPROVEN durch F002 (kurse.py:21).

Weitere Dateien: werkzeuge/gesamt_schritte.py:160 (Kursdifferenz im Stapelvergleich auf 0 gesetzt, gesondert über :206-207 als offen ohne Konto; Tests grün), src/belege/config.py:24.

### Runde 3 (Nachprüfung F001-F003)
**Adversary:** Tests test_kurse, test_datev, test_buchungen, test_uebergaben, test_gesamt_messen: 363 passed, 0 failed. F001 behoben: src/belege/kurse.py:72 rechnet jetzt `int(abs(a.brutto) * 100)`; Test test_140_f001 (tests/test_kurse.py:148) prüft 20.00 und -20.00. F002 behoben: src/belege/kurse.py:22 enthält http.client.HTTPException; eigene Probe: lade() mit IncompleteRead gibt ohne Datei 0 Tage und mit alter Datei deren Kurse zurück, kein Abbruch (AC-9 bewiesen); Test tests/test_kurse.py:159. F003 geklärt: ADR-0021 hält fest, dass bei privat bezahltem Beleg die Kursdifferenz gegen das Verrechnungskonto bucht; Test test_140_f003 in tests/test_datev.py grün, paket.py:221 unverändert. F001-F003 sind damit erledigt.
**Implementierer:** Behoben wie beschrieben.

## Herkunft der Vorbedingungen

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict

**VERIFIED** nach Nachprüfung: F001, F002 und F003 behoben und belegt (Runde 3); 363 Tests grün.

## Geprüfte Dateien

- sha256:4cd6aba8665e2fdb3abee15bda0b1ba168a9f5d1c36cdf43fe819f7661a37276  src/belege/buchungen.py
- sha256:626ae3dd2db80970573867777a166378f4b0a13cc3b6c209fbe305648cb34545  src/belege/datev/paket.py
- sha256:290d6b936ea94e75c6f8780cb944f90b8484ee713e4af90202f4eb6565bd48cc  src/belege/kurse.py
- sha256:6e648b2e996c3b7d2078d1697c2bdf924669fcd3d929245344bbd03a11016fe5  src/belege/uebergaben.py

## Prüfbasis

- base: 7aae90fcedc685938acbeabdc198f3737a5e14f7
- blob:ab755e8763966c12f9a7579bfdd2e5acf409a5ba  src/belege/buchungen.py
- blob:412995dcbd46e1cf2cd445e1d75afa04e16aa5fb  src/belege/datev/paket.py
- blob:1187bf1caa93e5232f8ced02bb4a84960351c1b3  src/belege/kurse.py
- blob:b0c7cd413c031c8b3dd095a4cd1bfbcb309e56db  src/belege/uebergaben.py
- fp:e14318f30e45354e0bb74d2cbcf36824d32910b6c9e0d338914129e924df366c  src/belege/buchungen.py
- fp:0470ed6f875c4a68e9fb788f9cc7e80a0f6be0f0f2ed903b38a69ca7ec513b96  src/belege/datev/paket.py
- fp:32919994b6a8b10f1d4700544479cf1f97460425b07efc58f39547fa16f55130  src/belege/kurse.py
- fp:eedbef7ec19d845d07a28e73c2f0609c11643f5c5a7b91860e41990f9f904e47  src/belege/uebergaben.py

## Geprüfte Dateien

- sha256:4cd6aba8665e2fdb3abee15bda0b1ba168a9f5d1c36cdf43fe819f7661a37276  src/belege/buchungen.py
- sha256:626ae3dd2db80970573867777a166378f4b0a13cc3b6c209fbe305648cb34545  src/belege/datev/paket.py
- sha256:48f67378eabb883a85132329b8ed30beed5e6f5e035127a2dff22020230c7ced  src/belege/kurse.py
- sha256:6e648b2e996c3b7d2078d1697c2bdf924669fcd3d929245344bbd03a11016fe5  src/belege/uebergaben.py

## Prüfbasis

- base: 7aae90fcedc685938acbeabdc198f3737a5e14f7
- blob:ab755e8763966c12f9a7579bfdd2e5acf409a5ba  src/belege/buchungen.py
- blob:412995dcbd46e1cf2cd445e1d75afa04e16aa5fb  src/belege/datev/paket.py
- blob:2a0dfa978387df47521c1c8870b21ad9940e727a  src/belege/kurse.py
- blob:b0c7cd413c031c8b3dd095a4cd1bfbcb309e56db  src/belege/uebergaben.py
- fp:e14318f30e45354e0bb74d2cbcf36824d32910b6c9e0d338914129e924df366c  src/belege/buchungen.py
- fp:0470ed6f875c4a68e9fb788f9cc7e80a0f6be0f0f2ed903b38a69ca7ec513b96  src/belege/datev/paket.py
- fp:202946c2b9f9e68af49817d58817c82fd687fc651f71d790e771fa96526e46fa  src/belege/kurse.py
- fp:eedbef7ec19d845d07a28e73c2f0609c11643f5c5a7b91860e41990f9f904e47  src/belege/uebergaben.py

## Geprüfte Dateien

- sha256:4cd6aba8665e2fdb3abee15bda0b1ba168a9f5d1c36cdf43fe819f7661a37276  src/belege/buchungen.py
- sha256:626ae3dd2db80970573867777a166378f4b0a13cc3b6c209fbe305648cb34545  src/belege/datev/paket.py
- sha256:48f67378eabb883a85132329b8ed30beed5e6f5e035127a2dff22020230c7ced  src/belege/kurse.py
- sha256:6e648b2e996c3b7d2078d1697c2bdf924669fcd3d929245344bbd03a11016fe5  src/belege/uebergaben.py

## Prüfbasis

- base: 7aae90fcedc685938acbeabdc198f3737a5e14f7
- blob:ab755e8763966c12f9a7579bfdd2e5acf409a5ba  src/belege/buchungen.py
- blob:412995dcbd46e1cf2cd445e1d75afa04e16aa5fb  src/belege/datev/paket.py
- blob:2a0dfa978387df47521c1c8870b21ad9940e727a  src/belege/kurse.py
- blob:b0c7cd413c031c8b3dd095a4cd1bfbcb309e56db  src/belege/uebergaben.py
- fp:e14318f30e45354e0bb74d2cbcf36824d32910b6c9e0d338914129e924df366c  src/belege/buchungen.py
- fp:0470ed6f875c4a68e9fb788f9cc7e80a0f6be0f0f2ed903b38a69ca7ec513b96  src/belege/datev/paket.py
- fp:202946c2b9f9e68af49817d58817c82fd687fc651f71d790e771fa96526e46fa  src/belege/kurse.py
- fp:eedbef7ec19d845d07a28e73c2f0609c11643f5c5a7b91860e41990f9f904e47  src/belege/uebergaben.py

## Geprüfte Dateien

- sha256:4cd6aba8665e2fdb3abee15bda0b1ba168a9f5d1c36cdf43fe819f7661a37276  src/belege/buchungen.py
- sha256:626ae3dd2db80970573867777a166378f4b0a13cc3b6c209fbe305648cb34545  src/belege/datev/paket.py
- sha256:48f67378eabb883a85132329b8ed30beed5e6f5e035127a2dff22020230c7ced  src/belege/kurse.py
- sha256:6e648b2e996c3b7d2078d1697c2bdf924669fcd3d929245344bbd03a11016fe5  src/belege/uebergaben.py

## Prüfbasis

- base: 7aae90fcedc685938acbeabdc198f3737a5e14f7
- blob:ab755e8763966c12f9a7579bfdd2e5acf409a5ba  src/belege/buchungen.py
- blob:412995dcbd46e1cf2cd445e1d75afa04e16aa5fb  src/belege/datev/paket.py
- blob:2a0dfa978387df47521c1c8870b21ad9940e727a  src/belege/kurse.py
- blob:b0c7cd413c031c8b3dd095a4cd1bfbcb309e56db  src/belege/uebergaben.py
- fp:e14318f30e45354e0bb74d2cbcf36824d32910b6c9e0d338914129e924df366c  src/belege/buchungen.py
- fp:0470ed6f875c4a68e9fb788f9cc7e80a0f6be0f0f2ed903b38a69ca7ec513b96  src/belege/datev/paket.py
- fp:202946c2b9f9e68af49817d58817c82fd687fc651f71d790e771fa96526e46fa  src/belege/kurse.py
- fp:eedbef7ec19d845d07a28e73c2f0609c11643f5c5a7b91860e41990f9f904e47  src/belege/uebergaben.py

## Geprüfte Dateien

- sha256:4cd6aba8665e2fdb3abee15bda0b1ba168a9f5d1c36cdf43fe819f7661a37276  src/belege/buchungen.py
- sha256:626ae3dd2db80970573867777a166378f4b0a13cc3b6c209fbe305648cb34545  src/belege/datev/paket.py
- sha256:48f67378eabb883a85132329b8ed30beed5e6f5e035127a2dff22020230c7ced  src/belege/kurse.py
- sha256:6e648b2e996c3b7d2078d1697c2bdf924669fcd3d929245344bbd03a11016fe5  src/belege/uebergaben.py

## Prüfbasis

- base: 7aae90fcedc685938acbeabdc198f3737a5e14f7
- blob:ab755e8763966c12f9a7579bfdd2e5acf409a5ba  src/belege/buchungen.py
- blob:412995dcbd46e1cf2cd445e1d75afa04e16aa5fb  src/belege/datev/paket.py
- blob:2a0dfa978387df47521c1c8870b21ad9940e727a  src/belege/kurse.py
- blob:b0c7cd413c031c8b3dd095a4cd1bfbcb309e56db  src/belege/uebergaben.py
- fp:e14318f30e45354e0bb74d2cbcf36824d32910b6c9e0d338914129e924df366c  src/belege/buchungen.py
- fp:0470ed6f875c4a68e9fb788f9cc7e80a0f6be0f0f2ed903b38a69ca7ec513b96  src/belege/datev/paket.py
- fp:202946c2b9f9e68af49817d58817c82fd687fc651f71d790e771fa96526e46fa  src/belege/kurse.py
- fp:eedbef7ec19d845d07a28e73c2f0609c11643f5c5a7b91860e41990f9f904e47  src/belege/uebergaben.py

## Geprüfte Dateien

- sha256:4cd6aba8665e2fdb3abee15bda0b1ba168a9f5d1c36cdf43fe819f7661a37276  src/belege/buchungen.py
- sha256:626ae3dd2db80970573867777a166378f4b0a13cc3b6c209fbe305648cb34545  src/belege/datev/paket.py
- sha256:48f67378eabb883a85132329b8ed30beed5e6f5e035127a2dff22020230c7ced  src/belege/kurse.py
- sha256:6e648b2e996c3b7d2078d1697c2bdf924669fcd3d929245344bbd03a11016fe5  src/belege/uebergaben.py

## Prüfbasis

- base: 7aae90fcedc685938acbeabdc198f3737a5e14f7
- blob:ab755e8763966c12f9a7579bfdd2e5acf409a5ba  src/belege/buchungen.py
- blob:412995dcbd46e1cf2cd445e1d75afa04e16aa5fb  src/belege/datev/paket.py
- blob:2a0dfa978387df47521c1c8870b21ad9940e727a  src/belege/kurse.py
- blob:b0c7cd413c031c8b3dd095a4cd1bfbcb309e56db  src/belege/uebergaben.py
- fp:e14318f30e45354e0bb74d2cbcf36824d32910b6c9e0d338914129e924df366c  src/belege/buchungen.py
- fp:0470ed6f875c4a68e9fb788f9cc7e80a0f6be0f0f2ed903b38a69ca7ec513b96  src/belege/datev/paket.py
- fp:202946c2b9f9e68af49817d58817c82fd687fc651f71d790e771fa96526e46fa  src/belege/kurse.py
- fp:eedbef7ec19d845d07a28e73c2f0609c11643f5c5a7b91860e41990f9f904e47  src/belege/uebergaben.py

## Geprüfte Dateien

- sha256:4cd6aba8665e2fdb3abee15bda0b1ba168a9f5d1c36cdf43fe819f7661a37276  src/belege/buchungen.py
- sha256:626ae3dd2db80970573867777a166378f4b0a13cc3b6c209fbe305648cb34545  src/belege/datev/paket.py
- sha256:48f67378eabb883a85132329b8ed30beed5e6f5e035127a2dff22020230c7ced  src/belege/kurse.py
- sha256:6e648b2e996c3b7d2078d1697c2bdf924669fcd3d929245344bbd03a11016fe5  src/belege/uebergaben.py

## Prüfbasis

- base: 7aae90fcedc685938acbeabdc198f3737a5e14f7
- blob:ab755e8763966c12f9a7579bfdd2e5acf409a5ba  src/belege/buchungen.py
- blob:412995dcbd46e1cf2cd445e1d75afa04e16aa5fb  src/belege/datev/paket.py
- blob:2a0dfa978387df47521c1c8870b21ad9940e727a  src/belege/kurse.py
- blob:b0c7cd413c031c8b3dd095a4cd1bfbcb309e56db  src/belege/uebergaben.py
- fp:e14318f30e45354e0bb74d2cbcf36824d32910b6c9e0d338914129e924df366c  src/belege/buchungen.py
- fp:0470ed6f875c4a68e9fb788f9cc7e80a0f6be0f0f2ed903b38a69ca7ec513b96  src/belege/datev/paket.py
- fp:202946c2b9f9e68af49817d58817c82fd687fc651f71d790e771fa96526e46fa  src/belege/kurse.py
- fp:eedbef7ec19d845d07a28e73c2f0609c11643f5c5a7b91860e41990f9f904e47  src/belege/uebergaben.py

## Geprüfte Dateien

- sha256:4cd6aba8665e2fdb3abee15bda0b1ba168a9f5d1c36cdf43fe819f7661a37276  src/belege/buchungen.py
- sha256:3823910e9f387712f9b6b3808a8234298751afbaf1e16d052a4f732a058976a1  src/belege/datev/paket.py
- sha256:fe449ae241fff2d9345957b92574f03c001ff4802d047fac0ae0e4081781e0a2  src/belege/kurse.py
- sha256:6e648b2e996c3b7d2078d1697c2bdf924669fcd3d929245344bbd03a11016fe5  src/belege/uebergaben.py

## Prüfbasis

- base: 23b33cc10013c7bf50ed9d1b798e36b294b4894b
- blob:ab755e8763966c12f9a7579bfdd2e5acf409a5ba  src/belege/buchungen.py
- blob:9c780679320e8d4889703acf3ee6e60636167ed8  src/belege/datev/paket.py
- blob:bd97191a55080d82d4437be8b10986ab54ca36ed  src/belege/kurse.py
- blob:b0c7cd413c031c8b3dd095a4cd1bfbcb309e56db  src/belege/uebergaben.py
- fp:e14318f30e45354e0bb74d2cbcf36824d32910b6c9e0d338914129e924df366c  src/belege/buchungen.py
- fp:27a8fbd10fb5fc7019ca18f1991ec860da613ecf8660956c822cb87524bde9f0  src/belege/datev/paket.py
- fp:317278ab55a7a441a2b60f4c1688cf914a25e8d6146760f6f0d20d3b4deca710  src/belege/kurse.py
- fp:eedbef7ec19d845d07a28e73c2f0609c11643f5c5a7b91860e41990f9f904e47  src/belege/uebergaben.py
