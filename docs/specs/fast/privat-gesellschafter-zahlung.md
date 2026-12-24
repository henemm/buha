# Private Käufe mit Geschäftskarte: Grund „Privat (Gesellschafter)“ im Paket, Auslieferung 1 (#7)

Teil von Ticket #7 (Epic #13). Zwei Auslieferungen (Tech Lead, wegen der Größenvorgabe): **1. Zahlungsseite (diese Spec)**: privater Kauf mit Geschäftskarte samt Rückbuchung; 2. Belegseite („privat bezahlt“ am Beleg), 3. Oberfläche mit Entwurfsbildern (Entscheidung des Betreibers). Nach dieser Auslieferung ist der Grund über den Dienst wählbar; Knopf in der Aufgabenliste folgt mit der Oberfläche.

## Ziel

Eine Zahlung ohne Beleg mit dem Grund „Privat (Gesellschafter)“ wird im Quartalspaket als Buchung gegen das Gesellschafter-Verrechnungskonto an die Bank an das Steuerbüro gegeben (nicht nur als Zeile der Liste). Eine Rückbuchung zum Kauf trägt denselben Grund und bucht in Gegenrichtung; beide heben sich im Verrechnungskonto auf.

## Scope

App-Code geschätzt 70 Zeilen in 5 Dateien: `src/belege/texte_de.py` (Wortlaut), `src/belege/dienst.py` (Grund wählbar), `src/belege/config.py` (`verrechnungskonto`), `src/belege/datev/paket.py` (Posten, Anleitung), `src/belege/uebergaben.py` (Zahlungen als Posten). Tests: `tests/test_dienst.py`, `tests/test_datev.py`, `tests/test_uebergaben.py`. Nicht dabei: Belegseite, Knopf in der Oberfläche, automatisches Erkennen privater Käufe.

## Festlegungen

- **Wortlaut:** Grund „Privat (Gesellschafter)“ (`zahlung.grund.privat`), Wahl `privat` im Dienst (`POST …/kein-beleg`, `grund: "privat"`). Der gespeicherte Grundtext ist dieser Wortlaut; `GRUND_PRIVAT` in `texte_de` ist die einzige Quelle, das Paket erkennt private Zahlungen daran.
- **Konto:** `[datev] verrechnungskonto` (Sachkonto Verrechnung Gesellschafter, gibt das Steuerbüro vor). Fehlt es, setzt das Paket einen Platzhalter ein (wie beim Bankkonto) und nennt „Verrechnungskonto“ in der Platzhalterliste und in der Anleitung, aber nur, wenn eine private Zahlung im Paket ist.
- **Buchung:** je private Zahlung ein Posten über die Bank: Auszahlung (Betrag < 0) = Haben Bank / Gegenkonto Verrechnungskonto, Eingang (Rückbuchung, Betrag > 0) = Soll Bank / Gegenkonto Verrechnungskonto; Betrag absolut, Datum = Zahlungsdatum, kein BU, Buchungstext = Gegenpartei (höchstens 60 Zeichen), Belegfeld leer, kein Beleglink. Die Zahlung steht zusätzlich wie bisher in `Zahlungen_ohne_Beleg.csv` und der Anleitung.
- **Paketart:** Ein Paket mit privaten Zahlungen bleibt ein Quartalspaket (Zahlungsposten über die Bank zählen mit), das Bankkonto fehlt dann nicht in der Platzhalterliste, wenn es nicht gesetzt ist.
- **Übergabe:** Die Posten entstehen nur aus Zahlungen, die noch nie übergeben wurden (wie die Liste); Festhalten unverändert (`uebergabe_zahlung.grund` trägt den Wortlaut).
- Keine echten Belegdaten in Code, Tests, Doku oder Issues.

## Acceptance Criteria

- **AC-1:** Given eine offene Zahlung / When der Dienst `grund: "privat"` erhält / Then ist sie mit dem Grund „Privat (Gesellschafter)“ gespeichert (200) und nicht mehr offen.
- **AC-2:** Given eine private Auszahlung −40,00 € („Taxi Beispielstadt“) und `verrechnungskonto = 1350` / When das Quartalspaket entsteht / Then enthält der Stapel einen Posten 40,00 €, Haben Bank, Gegenkonto 1350, ohne BU, mit Text „Taxi Beispielstadt“.
- **AC-3:** Given dazu eine Rückbuchung +40,00 € mit demselben Grund / Then steht im Stapel ein zweiter Posten 40,00 € als Soll Bank, Gegenkonto 1350; die Summe im Verrechnungskonto ist 0.
- **AC-4:** Given Zahlungen mit anderem Grund (z. B. Bankgebühr) / Then entsteht für sie kein Posten, sie stehen nur in der Liste.
- **AC-5:** Given private Zahlungen und kein `verrechnungskonto` / Then bricht das Erzeugen mit der Meldung „[datev] verrechnungskonto fehlt …“ ab, es entsteht kein Paket (#49, vorher Platzhalter 1370, der in SKR04 ein echtes Konto ist); ohne private Zahlungen läuft alles wie bisher.
- **AC-6:** Given eine Übergabe mit privaten Zahlungen / When sie festgehalten und eine Nachlieferung erzeugt wird / Then ist die private Zahlung nicht noch einmal im Stapel.
- **AC-7:** Given ein Paket nur mit privaten Zahlungen (keine Belege) / Then entsteht trotzdem Stapel und Anleitung als Quartalspaket, ohne Belege-ZIPs.
- **AC-8:** Given ein Paket mit Belegen (Personenkonto) und einer privaten Zahlung / Then bleibt es ein Quartalspaket (Stapel mit Belegposten und Zahlungsposten, Belege-ZIPs nur zu den Belegen, Anleitung in Quartalsform) und das Bankkonto steht als Platzhalter in der Liste, wenn es fehlt.

## Was darf sich nicht ändern

- Zahlungen mit den bisherigen Gründen und freiem Text: nur Liste, kein Posten. Belegbuchungen, Prüfsummen, Festhalten; Zahlungen_ohne_Beleg.csv unverändert.

## Test Plan

`tests/test_dienst.py` AC-1; `tests/test_datev.py` AC-2 bis AC-5, AC-7; `tests/test_uebergaben.py` AC-6. Erfundene Daten, zuerst rot, dann grün; danach Lauf von test_dienst, test_datev, test_uebergaben, test_konnektor, test_zuordnung.

## Definition of Done

Alle AC belegt, betroffene Tests grün, Ablauf lokal mit erfundener Zahlung über den Dienst bis ins Paket durchgespielt; ausgeliefert und auf dem Server aktiv (Ticket #7 bleibt offen für Auslieferung 2 und 3).
