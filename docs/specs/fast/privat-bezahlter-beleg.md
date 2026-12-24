# Beleg „privat bezahlt“: das Quartalspaket bucht ihn gegen das Verrechnungskonto, Auslieferung 2 (#7)

Teil von Ticket #7 (Epic #13). Auslieferung 1 (Zahlungsseite) steht in `privat-gesellschafter-zahlung.md`. **Diese Spec: Belegseite** (Speicher, Paket, Übergabe, Dienst-Schnittstelle). Auslieferung 3 (Knopf in der Aufgabenliste, Markierung in der Prüfansicht) folgt nach der Entscheidung des Betreibers über die Entwürfe.

## Ziel

Ein Beleg, den der Gesellschafter privat bezahlt hat (private Karte, nie über die Firmenbank gelaufen), lässt sich als „privat bezahlt“ markieren. Das Quartalspaket bucht ihn dann nicht als Verbindlichkeit beim Lieferanten (Kreditor), sondern Aufwand an Verrechnungskonto Gesellschafter. Wechselt die Markierung, nachdem der Beleg schon übergeben wurde, taucht er in der Nachlieferung unter „Nach früherer Übergabe geändert“ auf.

## Scope

App-Code geschätzt 90 Zeilen in 5 Dateien: `src/belege/buchungen.py` (Speicher), `src/belege/datev/paket.py` (Posten, Platzhalter, Text), `src/belege/uebergaben.py` (Momentaufnahme, Vergleich), `src/belege/dienst.py` (Schnittstelle), `src/belege/texte_de.py` (Wortlaut). Tests: `tests/test_buchungen.py`, `tests/test_uebergaben.py`, `tests/test_dienst.py`. Nicht dabei: Knopf und Markierung in der Oberfläche, Claude-Anbindung, automatisches Erkennen.

## Festlegungen

- **Speicher:** Tabelle `bezahlung (sha256, privat 0|1, zeitpunkt)` in `buchungen.sqlite`, nur ergänzend (wie `regel`): je Wechsel eine Zeile, die jüngste gilt. `Speicher.setze_privat(sha256, privat, jetzt)` → True, wenn sich der Stand ändert; gleicher Stand schreibt nichts (False); KeyError bei unbekanntem Beleg. Wie `entscheidung` steht die Tabelle unabhängig davon, ob der Beleg schon geprüft ist.
- **Nur Eingangsbelege:** Gilt nur für Kreditoren (Personenkonto 7xxxx). Bei Debitor-Belegen wird die Markierung gespeichert, aber ignoriert (`gebuchte` setzt `privat` nur für Kreditoren); `setze_privat` lehnt Debitor-Belege mit ValueError ab.
- **Buchung:** `gebuchte` liefert `privat` (0|1) je Beleg. Im Paket ist die Gegenseite der Buchung das `[datev] verrechnungskonto` (fehlt es, entsteht kein Paket, #49) statt des Kreditors: Soll Aufwand (Gegenkonto des Belegs) an Verrechnungskonto; Gutschrift: Haben. Steuerschlüssel, Teile, Belegfeld, Beleglink und Belegbild bleiben wie bei jedem Beleg. Der Beleg bleibt im Belegkreis Eingang.
- **Platzhalter:** Enthält das Paket einen privat bezahlten Beleg und fehlt `verrechnungskonto`, steht „Verrechnungskonto“ in der Platzhalterliste und die Anleitung nennt den Platzhalter (wie bei privaten Zahlungen).
- **Übergabe:** `uebergabe_beleg` bekommt die Spalte `privat` (nachgerüstet wie `teile`, alte Zeilen 0). Weicht `privat` heute von der Momentaufnahme ab, gilt der Beleg als geändert (nicht noch einmal im Stapel); der Text nennt „privat bezahlt“ bzw. „nicht privat bezahlt“.
- **Dienst:** `POST /api/buchungen/{sha256}/privat` mit `{"privat": true|false}`, nur mit Schreibrecht (wie Entscheiden), Antwort `{"privat": …, "geaendert": …}`; 404 unbekannter Beleg, 400 ungültige Anfrage, 409 Debitor-Beleg.
- Keine echten Belegdaten in Code, Tests, Doku oder Issues.

## Acceptance Criteria

- **AC-1:** Given ein gebuchter Eingangsbeleg / When `setze_privat(sha, True)` / Then liefert `gebuchte` ihn mit `privat = 1`; ein zweiter gleicher Aufruf ändert nichts (False, keine neue Zeile); `setze_privat(sha, False)` setzt zurück, die Zeilen bleiben (nur ergänzend).
- **AC-2:** Given ein privat bezahlter Beleg (Aufwand 6805, 119,00 €, BU 401) und `verrechnungskonto = 1350` / When das Quartalspaket entsteht / Then steht im Stapel Soll 6805 an 1350, 119,00 €, BU 401, mit Belegfeld und Beleglink, und der Beleg liegt im Eingangs-ZIP; ohne Markierung bleibt Soll 6805 an Kreditor.
- **AC-3:** Given ein privat bezahlter Beleg mit mehreren Steuersätzen (Teile) / Then bucht jeder Teil gegen das Verrechnungskonto.
- **AC-4:** Given ein privat bezahlter Beleg und kein `verrechnungskonto` / Then bricht das Erzeugen mit der Meldung „[datev] verrechnungskonto fehlt …“ ab, es entsteht kein Paket (#49: 1370 ist in SKR04 ein echtes Konto); ohne privat bezahlte Belege und Zahlungen läuft alles wie bisher.
- **AC-5:** Given ein schon übergebener Beleg / When er danach als privat bezahlt markiert wird und eine Nachlieferung entsteht / Then steht er unter „Nach früherer Übergabe geändert“ (früher Kreditor, heute privat bezahlt) und nicht noch einmal im Stapel; ebenso umgekehrt.
- **AC-6:** Given ein übergebener, privat bezahlter Beleg, der unverändert blieb / Then steht er nicht unter „geändert“.
- **AC-7:** Given ein Übergaben-Speicher aus altem Stand ohne Spalte `privat` / When eine Nachlieferung (echt) bzw. Probe läuft / Then läuft sie ohne Fehler, die echte rüstet die Spalte nach (alte Zeilen 0), die Probe ändert nichts. Ebenso liest `gebuchte` eine `buchungen.sqlite` ohne Tabelle `bezahlung` (alle `privat = 0`).
- **AC-8:** Given ein Debitor-Beleg / When `setze_privat` / Then ValueError, nichts gespeichert; steht die Markierung dennoch gespeichert, bucht das Paket ihn unverändert gegen den Debitor.
- **AC-9:** Dienst: Given Schreibrecht / When `POST …/privat` mit `{"privat": true}` / Then 200 und `gebuchte` zeigt ihn privat; unbekannter Beleg 404; fehlendes oder kein Wahrheitswert 400; Debitor 409; ohne Schreibrecht 403.

## Was darf sich nicht ändern

- Belege ohne Markierung buchen wie bisher; Prüfsummen, Zahlungsposten, Entscheiden, Vorschläge und Regeln unverändert (die Markierung ändert keine Regel).

## Test Plan

`tests/test_buchungen.py` AC-1, AC-7 (Lesen), AC-8; `tests/test_uebergaben.py` AC-2 bis AC-7; `tests/test_dienst.py` AC-9. Erfundene Daten, zuerst rot, dann grün; danach Lauf von test_buchungen, test_uebergaben, test_datev, test_dienst, test_cli, test_konnektor.

## Definition of Done

Alle AC belegt, betroffene Tests grün, Ablauf lokal mit erfundenem Beleg über den Dienst bis ins Paket durchgespielt; ausgeliefert und auf dem Server aktiv (Ticket #7 bleibt offen für Auslieferung 3).
