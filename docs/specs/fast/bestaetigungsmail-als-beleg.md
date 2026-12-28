# Mini-Spec: Bestätigungsmail einer genannten Belegquelle als Beleg, Nachsuche bei neuem Erkennungsstand (#350)

Teil von #347 (Fall 2). Baut auf ADR-0022 (Rechnung im Mailtext), ADR-0026 (Nachsuche je Zahlung) und ADR-0028/#158 (Belegquelle, vom Betreiber genannte Adressen) auf. Entscheidung des Tech Lead vom 28.12.2026 im Issue.

## Ziel

Manche Anbieter schicken keine Rechnung, sondern nur eine Bestätigungsmail ohne Anhang und ohne Belegwort im Betreff („Order Summary“, „auto-renewal information“), mit Bestell- oder Transaktionsnummer und Endbetrag. `erkennung.beurteile_mail` lehnt sie ab; die Zahlung bleibt offen, obwohl der Betreiber den Absender als Belegquelle genannt hat.

Künftig nimmt die Nachsuche zu einer offenen Zahlung eine solche Mail als Beleg, wenn alles zusammen passt: Absender vom Betreiber genannt, Bestell- oder Transaktionsnummer im Text, Endbetrag passt genau zur Zahlung (Fremdwährung über den EZB-Kurs im Spielraum der Recherche), keine privaten oder fremden Merkmale. Ändert sich der Erkennungsstand, durchsucht die Nachsuche noch offene Zahlungen einmal neu.

## Scope

App-Code geschätzt 90 Zeilen in 4 Dateien: `src/belege/erkennung.py` (Muster `BESTELLNUMMER`, Gründe als Konstanten), `src/belege/eingang/nachsuche.py` (`genannte`, `bestaetigung`, `ERKENNUNG`, Zustandsschlüssel), `src/belege/eingang/gmail.py` (optionaler Parameter `bestaetigung` bis `beurteile_ohne_anhang`), `src/belege/cli.py` (`cmd_nachsuchen`, `_durchsuche`). Tests: `tests/test_erkennung.py`, `tests/test_nachsuche.py`, `tests/test_gmail.py` bei Bedarf. Dazu Nachtrag in ADR-0022. Keine neue Abhängigkeit. Nicht dabei: der normale Lauf `belege gmail` (ohne Zahlungsbezug bleibt ADR-0022 unverändert), Mails mit Anhang, gelernte (nicht genannte) Belegquellen, Änderungen an Zuordnung, Recherche und Web-App.

## Festlegungen

- **`erkennung.BESTELLNUMMER`:** Order Number/No./ID, Transaction ID/Number/No., Bestellnummer/Bestell-Nr., Auftragsnummer/Auftrags-Nr., Transaktionsnummer; Doppelpunkt optional, der Wert (mindestens eine Ziffer, Buchstaben, Ziffern, `-`, `/`) steht in derselben oder in der nächsten nicht leeren Zeile.
- **Gründe als Konstanten:** Die Texte der Urteile aus `beurteile_mail` werden Konstanten (Wortlaut unverändert). Lockerbar sind nur `OHNE_RECHNUNG` („keine Rechnung im Mailtext“), `OHNE_BELEGWORT` („Rechnungsangaben ohne Belegwort im Betreff“), `OHNE_ANGABEN` („Belegwort ohne Betrag oder Nummer“) und `PER_LINK` (nur wenn der Linkabruf keine Datei liefert). Nie lockerbar: privat bezahlt, schon als PDF vorhanden, anderer Rechnungsempfänger, Massenmail und Werbung mit Belegwort.
- **`nachsuche.genannte(pfad)`:** je normierter Gegenpartei die Adressen mit `art = 'hinzu'` aus `lies_aenderungen`, klein geschrieben; gelernte Quellen zählen nicht.
- **`nachsuche.bestaetigung(t, adressen, kurse, regeln, bekannt)`** liefert eine Prüfung `Fund → bool`, wahr nur wenn alles gilt: Absender (`parseaddr(info["von"])`, klein) unter den genannten Adressen der Gegenpartei von `t`; `BESTELLNUMMER` im Mailtext, normiert nicht unter `bekannt.rechnungen`; nicht `privat_bezahlt`; kein fremder Empfänger (`regeln.empfaenger`); `auslesen.lies` ergibt Art `rechnung` mit Brutto; Betrag in EUR genau gleich `abs(t["betrag"])`, sonst EZB-Betrag (`kurse.euro_betrag`) innerhalb `recherche.KURS_SPIELRAUM` (gleicher Vergleich wie `recherche.pruefe`). Ohne Kurs oder Datum: falsch.
- **`gmail.importiere(..., bestaetigung=None)`** reicht die Prüfung über `_mails_ohne_anhang` an `beurteile_ohne_anhang`. Ist das Urteil kein Beleg aus einem lockerbaren Grund und die Prüfung wahr, wird es BELEG mit Grund „Bestätigung einer genannten Belegquelle“ und die Mail (.eml, unverändert) wird aufgenommen wie eine Rechnung im Mailtext. Ohne Prüfung verhält sich alles wie bisher.
- **`cli._durchsuche`** baut die Prüfung je geplanter Zahlung aus `nachsuche.genannte(db)` und `kurse.lies(k.zustand_pfad.parent / kurse.DATEI)`; fehlt die Kursdatei, gilt nur der EUR-Vergleich.
- **Erkennungsstand:** `nachsuche.ERKENNUNG = 1` und Zustandsschlüssel `nachsuche.ZUSTAND_ERKENNUNG`. Weicht der gespeicherte Stand ab oder fehlt er, gilt `durchsucht = {}` (offene Zahlungen mit Quelle werden einmal ganz neu durchsucht). Gespeichert wird der Stand zusammen mit `vermerke`, nur nach gelungenem Lauf und nie im Probelauf. Künftige Lockerungen erhöhen `ERKENNUNG`.
- **Protokoll:** wie bisher nur Zahlen, nie Absender, Betreff oder Beträge.
- Keine echten Belegdaten in Code, Tests, Doku, Issues; Beispielmail erfunden (Absender `billing@domain-beispiel.test`, Endbetrag in USD und EUR).

## Acceptance Criteria

- **AC-1:** Given eine erfundene Bestätigungsmail ohne Belegwort im Betreff mit „Order Number“ und „Transaction ID“, deren Wert jeweils auf der Folgezeile steht / Then findet `BESTELLNUMMER` beide Nummern; `MAIL_NUMMER` und das Urteil von `beurteile_mail` bleiben unverändert („keine Rechnung im Mailtext“).
- **AC-2:** Given eine offene Zahlung über 12,34 € an „Domain Beispiel Ltd“ (erfunden), der Absender vom Betreiber als Belegquelle genannt (`belegquelle` art `hinzu`) und die Bestätigungsmail mit Endbetrag 12,34 EUR / When die Nachsuche läuft / Then wird die Mail mit Grund „Bestätigung einer genannten Belegquelle“ archiviert.
- **AC-3:** Given dieselbe Mail mit Endbetrag in USD, dessen EZB-Betrag am Belegtag innerhalb von 5 % der Zahlung liegt / Then wird sie archiviert; liegt er außerhalb oder fehlt der Kurs, nicht.
- **AC-4:** Given jeweils genau eine Abweichung: Absender nur gelernt statt genannt, keine Bestell- oder Transaktionsnummer, Betrag um einen Cent anders, privat bezahlt, anderer Rechnungsempfänger, Nummer schon als Rechnung bekannt / Then wird die Mail nicht archiviert und das Urteil bleibt das bisherige.
- **AC-5:** Given `gmail.importiere` ohne Prüfung `bestaetigung` (normaler Lauf `belege gmail`) / Then wird dieselbe Mail wie bisher nicht aufgenommen.
- **AC-6:** Given ein Zustand, in dem die Zahlung schon als durchsucht steht, ohne oder mit älterem Erkennungsstand, und der Zahltag liegt mehr als `VOR + 1` Tage zurück / When die Nachsuche läuft / Then wird die Zahlung erneut durchsucht und danach ist `ERKENNUNG` gespeichert; ein zweiter Lauf mit gleichem Stand durchsucht sie nicht mehr. Im Probelauf und bei gescheitertem Lauf wird der Stand nicht gespeichert.
- **AC-7 (nachgelagert):** Given ausgeliefert / When der Morgenlauf auf dem Server gelaufen ist (oder vorgezogen) / Then ist die betroffene Zahlung aus #347 Fall 2 gedeckt, am Server nur lesend geprüft; ins Issue kommt nur „gedeckt ja/nein“, keine echten Daten. Beleg per `workflow.py nachweis`.

## Was darf sich nicht ändern

- ADR-0022 für alle Mails außerhalb der Nachsuche und für alle nicht genannten Absender; Wortlaut der bestehenden Gründe; Mails mit Anhang; Linkabruf (#235); Zeitfenster und Suche der Nachsuche; Protokoll nur mit Zahlen; Archiv wird nie geändert oder gelöscht.

## Test Plan

`tests/test_erkennung.py`: `BESTELLNUMMER` gleiche Zeile und Folgezeile, deutsche und englische Wörter, unverändertes Urteil (AC-1). `tests/test_nachsuche.py`: `genannte`, `bestaetigung` mit EUR, USD in und außerhalb des Spielraums, ohne Kurs, alle Abweichungen aus AC-4; Lauf mit Fixture `bestand` und FakeGmail aus `test_gmail` (AC-2 bis AC-4, AC-6); `importiere` ohne Prüfung (AC-5). Zuerst rot, dann grün; danach Lauf dieser Dateien und von `tests/test_gmail.py`.

## Definition of Done

AC-1 bis AC-6 belegt, betroffene Tests grün, CI grün; ADR-0022 mit Nachtrag „#350“; ausgeliefert; Morgenlauf auf dem Server vorgezogen und AC-7 lesend belegt; Probe-Skripte auf dem Server gelöscht.
