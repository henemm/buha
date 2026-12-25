# Mini-Spec: Fremdwährung zum EZB-Referenzkurs, Differenz als Kursdifferenz-Buchung

Issue: #140 (gehört zu Epic #14, entstanden aus #137; baut auf der Fremdwährungs-Zuordnung aus dem Vorgängerprojekt auf, siehe `sonderfall-fremdwaehrung.md`). Workflow: `kursdifferenz-fremdwaehrung`, Fast Track. Nur Regeln, kein Modell (Kurstabelle, Rundung, Konten).

## Problem und Ziel

Heute steht ein Fremdwährungsbeleg (USD) im Paket mit dem Betrag der zugeordneten Zahlung (Stand aus dem Vorgängerprojekt, `sonderfall-fremdwaehrung.md`). Das Steuerbüro rechnet den Beleg aber zum EZB-Referenzkurs des Belegtags und bucht die Differenz zur Zahlung als Kursdifferenz. Ziel: BuHa macht es genauso.

## Lösung

- **Neu `src/belege/kurse.py`:** liest die EZB-Tageskurse (`eurofxref-hist.csv`, neueste Zeile zuerst, `N/A` = kein Kurs). `kurs(waehrung, datum)` = Kurs des letzten Tages in der Datei, der nicht nach dem Belegtag liegt. Euro-Betrag = Fremdwährungsbetrag in Cent / Kurs, kaufmännisch auf ganze Cent gerundet. Download per `urllib` (keine neue Bibliothek), Ablage `daten/ezb-kurse.csv`; nachgeladen wird nur, wenn die Datei fehlt oder den Belegtag nicht abdeckt und älter als eine Stunde ist. Der Download ist austauschbar (Tests ohne Netz).
- **`uebergaben.bestand`:** liefert je Fremdwährungsbeleg `euro` (EZB-Betrag oder None) und `gezahlt` (Summe der zugeordneten Zahlung, `lies_euro`).
- **`buchungen.gebuchte(von, bis, arten, euro, gezahlt)`:** Paketbetrag = EZB-Betrag, Steuer-Teile anteilig (wie in `sonderfall-fremdwaehrung.md`). Ohne Kurs: offen, Grund „Fremdwährung ohne Kurs“. Ohne Zahlung: offen, Grund „Fremdwährung ohne Euro-Betrag“ (wie bisher). Sonst trägt die Zeile `kursdifferenz = gezahlt − EZB-Betrag` (mit Vorzeichen, in Cent).
- **`datev/paket.py`:** bei Differenz ≠ 0 entsteht ein zweiter Posten auf `[datev] kursdifferenzkonto`, Gegenkonto = Personenkonto des Lieferanten, Betrag = |Differenz|, gleiche Belegnummer und gleicher Beleg, Datum = Belegdatum, Text „Kursdifferenz <Lieferant>“. Soll/Haben: Zahlung höher als Beleg-Euro (bei Rechnung) heißt Verlust (Konto im Soll); die Gutschrift kehrt es um. Fehlt das Konto, bricht das Erzeugen mit klarer Meldung ab (ADR-0018-Muster).
- **`config.py`, `config.example.toml`:** `DatevKonfig.kursdifferenzkonto` (ein einziges Konto für Verlust und Gewinn (Soll/Haben); die echte Kontonummer steht nur in der Server-`config.toml`. Belegt am DATEV-Bestand (nur lesend): der Kontenrahmen des Steuerbüros führt nur ein Konto „Aufwendungen aus Währungsumrechnungen“, ein eigenes Ertragskonto gibt es nicht, Kursgewinne stehen dort im Haben desselben Kontos). `uebergib` reicht es durch.
- **`werkzeuge/gesamt_schritte.py`:** Beträge der Fremdwährungsbelege nach EZB, Kursdifferenz-Posten werden beim Stapelvergleich gesondert geführt (Steuerbüro-Kursdifferenzbuchung gilt als erklärt); `docs/specs/datev/gesamtpruefung.md` entsprechend angepasst.
- **Doku:** ADR-0021 samt Zeile in `docs/adr/README.md`; `sonderfall-fremdwaehrung.md`: Scope „Tageskurse von außen“ aufgehoben, AC-3 und AC-5 verweisen auf diese Spec.

## Scope

Nicht dabei: weitere Währungen als die der EZB-Datei (jede dort geführte Währung geht von selbst), Anzeige in BuHa, Sammel- und Teilzahlungen, Snapshot-Spalte `kursdifferenz` (Grenze, in der ADR). Rund 150 Zeilen App-Code in 6 Dateien; Aufteilung unnötig, weil kurse.py neu und der Rest Durchreichen ist.

## Test Plan

Unit-Tests mit erfundenen Daten und erfundener Kurstabelle (`tests/test_kurse.py` neu; `test_buchungen`, `test_uebergaben`, `test_paket`, Gesamtprüfung angepasst), zuerst rot. Danach Messung `werkzeuge/gesamt_messen.py` auf dem Server in Wegwerf-Kopie, nur lesend; Ergebnis ohne Zahlen aus dem Bestand ins Ticket.

## Definition of Done

Alle AC durch Tests belegt, alle Tests grün, CI grün, auf dem Server ausgeliefert, Messung ausgewertet (Ergebnis bleibt auf dem Server), Messkopie gelöscht, Issue geschlossen. Vor dem ersten Paketlauf ist `kursdifferenzkonto` in der Server-`config.toml` gesetzt und geprüft (Konto im Kontenrahmen des Steuerbüros vorhanden); sonst bricht das Paket nach AC-7 ab.

## Acceptance Criteria

- **AC-1:** Given eine erfundene EZB-Datei mit USD-Kursen für Montag und Mittwoch (Dienstag fehlt) / When `kurs("USD", Dienstag)` und `kurs("USD", Mittwoch)` / Then Kurs von Montag bzw. von Mittwoch; Zeilen mit „N/A“ zählen als fehlend und fallen auf den davorliegenden Tag zurück; eine Währung ohne Kurs liefert None.
- **AC-2:** Given Beleg USD 20,00 und Kurs 1,0800 / When der Euro-Betrag gerechnet wird / Then 18,52 € (kaufmännisch gerundet, ganze Cent).
- **AC-3:** Given dieser Beleg, zugeordnete Zahlung 18,55 € / When `gebuchte` läuft / Then steht er mit 18,52 € in `gebucht` und `kursdifferenz = 3` Cent; bei Zahlung genau 18,52 € ist die Differenz 0.
- **AC-4:** Given Beleg mit zwei Steuer-Teilen (15.00 und 5.00 USD) / When gebucht / Then ergeben die anteilig umgerechneten Teile genau den EZB-Betrag (Rest auf den letzten Teil).
- **AC-5:** Given Fremdwährungsbeleg ohne Kurs bzw. ohne zugeordnete Zahlung / Then bleibt er offen mit „Fremdwährung ohne Kurs“ bzw. „Fremdwährung ohne Euro-Betrag“.
- **AC-6:** Given Beleg mit Differenz +3 Cent (Zahlung höher) / When das Paket gebaut wird / Then gibt es neben dem Belegposten (18,52 €) einen Posten auf dem Kursdifferenzkonto über 0,03 €, Gegenkonto Personenkonto, gleiche Belegnummer, Text „Kursdifferenz …“, Verlust im Soll; Zahlung niedriger als Beleg-Euro: Gewinn im Haben; bei einer Gutschrift jeweils umgekehrt; bei Differenz 0 kein Zusatzposten.
- **AC-7:** Given Differenz ≠ 0 und fehlendes `kursdifferenzkonto` / When das Paket erzeugt wird / Then Abbruch mit Meldung, die den Eintrag nennt; ohne Differenzposten bleibt alles wie bisher.
- **AC-8:** Given EUR-Belege oder Belege ohne Währung / Then Betrag, Zuordnung und Paket unverändert.
- **AC-9:** Der Kursabruf lädt nur nach, wenn Datei fehlt oder Belegtag nicht abgedeckt und Datei älter als eine Stunde; bei Netzfehler bleibt der Beleg mit „Fremdwährung ohne Kurs“ offen, es bricht nichts ab.
- **AC-10 (nachgelagert):** Die Messung am eigenen Bestand (Server, Wegwerf-Kopie, nur lesend) zeigt: Fremdwährungsbeträge stimmen mit dem Steuerbüro überein, kein Schritt der Gesamtprüfung wird schlechter; im Ticket steht nur das Ergebnis ohne Zahlen aus dem Bestand. (nachgelagert)

## Was darf sich nicht ändern

EUR-Zuordnung und Paket, Archiv und Manifest (nur gelesen), keine neue Zeile in BuHa.
