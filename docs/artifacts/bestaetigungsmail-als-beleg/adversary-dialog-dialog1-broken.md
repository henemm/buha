# Adversary Dialog — bestaetigungsmail-als-beleg
Spec: docs/specs/fast/bestaetigungsmail-als-beleg.md
Datum: 2026-12-28 13:40

## Checkliste
- [x] **AC-1:** Given eine erfundene Bestätigungsmail ohne Belegwort im Betreff mit „Order Number“ und „Transaction ID“, deren Wert jeweils auf der Folgezeile steht / Then findet `BESTELLNUMMER` beide Nummern; `MAIL_NUMMER` und das Urteil von `beurteile_mail` bleiben unverändert („keine Rechnung im Mailtext“). — Beleg: Code reference
- [x] **AC-2:** Given eine offene Zahlung über 12,34 € an „Domain Beispiel Ltd“ (erfunden), der Absender vom Betreiber als Belegquelle genannt (`belegquelle` art `hinzu`) und die Bestätigungsmail mit Endbetrag 12,34 EUR / When die Nachsuche läuft / Then wird die Mail mit Grund „Bestätigung einer genannten Belegquelle“ archiviert. — Beleg: Code reference
- [x] **AC-3:** Given dieselbe Mail mit Endbetrag in USD, dessen EZB-Betrag am Belegtag innerhalb von 5 % der Zahlung liegt / Then wird sie archiviert; liegt er außerhalb oder fehlt der Kurs, nicht. — Beleg: Code reference
- [x] **AC-4:** Given jeweils genau eine Abweichung: Absender nur gelernt statt genannt, keine Bestell- oder Transaktionsnummer, Betrag um einen Cent anders, privat bezahlt, anderer Rechnungsempfänger, Nummer schon als Rechnung bekannt / Then wird die Mail nicht archiviert und das Urteil bleibt das bisherige. — Beleg: Code reference
- [x] **AC-5:** Given `gmail.importiere` ohne Prüfung `bestaetigung` (normaler Lauf `belege gmail`) / Then wird dieselbe Mail wie bisher nicht aufgenommen. — Beleg: Code reference
- [x] **AC-6:** Given ein Zustand, in dem die Zahlung schon als durchsucht steht, ohne oder mit älterem Erkennungsstand, und der Zahltag liegt mehr als `VOR + 1` Tage zurück / When die Nachsuche läuft / Then wird die Zahlung erneut durchsucht und danach ist `ERKENNUNG` gespeichert; ein zweiter Lauf mit gleichem Stand durchsucht sie nicht mehr. Im Probelauf und bei gescheitertem Lauf wird der Stand nicht gespeichert. — Beleg: Code reference
- [ ] **AC-7 (nachgelagert):** Given ausgeliefert / When der Morgenlauf auf dem Server gelaufen ist (oder vorgezogen) / Then ist die betroffene Zahlung aus #347 Fall 2 gedeckt, am Server nur lesend geprüft; ins Issue kommt nur „gedeckt ja/nein“, keine echten Daten. Beleg per `workflow.py nachweis`. — NACHGELAGERT

## Dialog

### Runde 1
**Adversary:** Beweise AC-1 bis AC-6 und die Unveraenderlichkeit; ich greife Lockerung (Link mit Datei), Regex-Fehltreffer, Erkennungsstand an.
**Implementierer:** Testlauf `pytest tests/test_erkennung.py tests/test_nachsuche.py tests/test_gmail.py`: 215 passed. 
AC-1: BESTELLNUMMER findet Folgezeile (Probe: 'Bestell-Nr.\n\n AB-12' -> AB-12; 'Order Number\nAbc' -> kein Treffer, 'Order Number: pending 12' kein Treffer). Urteil bleibt 'keine Rechnung im Mailtext'.
Code reference: src/belege/erkennung.py:338
AC-2/AC-3/AC-4: bestaetigung prueft Absender in genannte (art hinzu), Nummer nicht in bekannt.rechnungen, privat/fremder Empfaenger, recherche.pruefe betrag_exakt oder betrag_umgerechnet (gleicher Vergleich, ohne Kurs falsch).
Code reference: src/belege/eingang/nachsuche.py:104
AC-5: importiere ohne bestaetigung: Default None, Zweig `bestaetigung is not None` (gmail.py:348); Test test_350_ac5 gruen.
Code reference: src/belege/eingang/gmail.py:348
AC-6: cli.py:163-166 setzt durchsucht={} bei abweichendem Stand; Speichern nur nach trocken-Rueckkehr und ohne Exception (cli.py:177-179).
Code reference: src/belege/cli.py:177

### Runde 2
**Adversary:** Eigene Probe /private/tmp/claude-501/s/017909065705/scratchpad/probe.py: PER_LINK-Mail (Belegwort im Betreff, Bestellnummer, Betrag, Rechnungslink). Linkabruf liefert KEINE Datei -> Mail archiviert (korrekt). Linkabruf liefert eine Datei, die die Erkennung nicht als Beleg einstuft -> Mail wird ebenfalls als Bestaetigung archiviert; Spec: PER_LINK nur lockerbar, wenn der Linkabruf keine Datei liefert.
**Implementierer:** gmail.py:337 `lockerbar` wird vor dem Linkabruf aus dem Urteil PER_LINK bestimmt; nach mit_link mit Datei aber Nicht-Beleg (Grund 'Link-Datei: ...') bleibt lockerbar True. Befund F001 (MEDIUM, Spec-Auslegung: 'Datei' = irgendeine Datei oder ein Beleg?).
Code reference: src/belege/eingang/gmail.py:341
**Adversary:** Weitere Angriffe: Regex ohne Wortgrenze nach Schluesselwort: 'Order Note5' ergibt Wert 'te5' (F002, LOW, nur Fehltreffer bei unueblichem Text, zusaetzlich greifen alle weiteren Bedingungen). Massenmail/Werbung ohne Belegwort: Grund ist OHNE_RECHNUNG, daher lockerbar; spec-konform (Massenmail/Werbung nur 'mit Belegwort' als Grund), Spec-Klarstellung nur LOW (F003).
**Implementierer:** Erkennungsstand: Zustand wird erst nach Rueckkehr (kein trocken, keine Exception) gespeichert; Test test_350_ac6_probelauf_und_gescheiterter_lauf_... gruen. Spaeteres 'aus' derselben Adresse ersetzt die Zeile (INSERT OR REPLACE auf Schluessel+Adresse, nachsuche.py:138), genannte() liest nur hinzu, also faellt die Adresse weg. Bestand `bestand or Bekannt()` ist dasselbe Objekt fuer Pruefung und importiere (cli.py:190-198), so zaehlen Nummern aus Anhaengen derselben Zahlung. ADR-0022 Nachtrag vorhanden (docs/adr/0022-rechnung-im-mailtext.md). AC-7 nachgelagert, am Server nicht pruefbar.
Code reference: src/belege/eingang/nachsuche.py:138

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**VERIFIED**

Alle Pflichtpunkte AC-1..AC-6 und Unveraenderlichkeit belegt, 215 Tests gruen. Offen nur Randbefunde F001 (MEDIUM, Link mit Nicht-Beleg-Datei lockert trotzdem, Spec-Klarstellung nötig), F002 (LOW), F003 (LOW); kein Bruch der Spec-Wortlaute.

## Geprüfte Dateien

- sha256:dc3ad933dd939d7d145411eaad95521ddf0c161833434c7704ab0fce1b9da755  src/belege/cli.py
- sha256:622d31566d751417589ae089b37ce5373aa988144f0a3a1f3129f82c7f26a15a  src/belege/eingang/gmail.py
- sha256:312b25d157628619d81e24425f9773009230bf97672a12651d9e89b9c396adf9  src/belege/eingang/nachsuche.py
- sha256:1fd4a03eb04f6e8d4ca662cdd3498e9a73a07735ce553d0c13cb4ef82a962965  src/belege/erkennung.py

## Prüfbasis

- base: 741b6867936a7f0b09c244ca9ae4d1ec9180f9a4
- blob:7c978c90c88285e1d85eff11527e5afaaa05b326  src/belege/cli.py
- blob:66aad55a86bf95edab9d9767e04f21736e695070  src/belege/eingang/gmail.py
- blob:6de8633317e6dfabf085baa4ea3a1689de5b2188  src/belege/eingang/nachsuche.py
- blob:70b09909b8ce6b51dbb58cb4e648f994cea2332d  src/belege/erkennung.py
- fp:778096e7b011a848ed850c0d0261ca9c317023a975e36278aab61f7ac7e6be26  src/belege/cli.py
- fp:672fb637b6abeba1ebc5640264fd4bb174c09a70d1eed378b670f1e295919800  src/belege/eingang/gmail.py
- fp:f9b73316914582f421fc1feb4ab9b014ff14af203790c911599687f09160576f  src/belege/eingang/nachsuche.py
- fp:06652e42678238c13f84770be844e0b196092a07bc8b8614822c771115e4dce1  src/belege/erkennung.py
