# Mini-Spec: Kurzfassung offener Anhänge (#359)

## Ziel

Bei jedem offenen Anhang steht in der Liste und in der Detailansicht eine Kurzfassung der Mail: an wen gezahlt, wofür, Betrag, Datum, Nummer und ein Satz, was zu tun ist (PO 28.12.2026, Kommentar im Issue). Heute zeigt BuHa nur Absender, Betreff, Dateiname und den technischen Grund; für den Inhalt muss der Betreiber den Anhang öffnen.

## Analyse: Regel vor Modell

- **Was die Regeln schon liefern:** `vorlage._angaben` (aus `auslesen.lies`) speichert je offenem Eintrag Betrag (nur EUR, Cent), Datum, Aussteller und Rechnungsnummer. Nachgemessen am Server (nur dort, Zahlen nicht hier): die meisten offenen Einträge sind Mails ohne Anhang; Datum, Aussteller und Nummer sind teils gelesen, ein Betrag fast nie (Beträge in Fremdwährung werden verworfen, Beträge ohne Summenwort im Mailtext nicht erkannt). Fest beschriftete Felder („Zahlung an:“) kommen in den heutigen offenen Mails praktisch nicht vor.
- **Ohne Modell geht es nicht, weil** „an wen gezahlt“ und „wofür“ in diesen Mails Fließtext sind (keine Beschriftung, kein festes Muster je Absender), und der Satz „was zu tun ist“ eine Deutung der ganzen Mail ist. Die Nulllinie (nur Regeln) bleibt die Anzeige von heute plus Betrag/Datum/Nummer, wo gelesen.
- **Kein zusätzlicher Aufruf:** Die Relevanzprüfung (ADR-0023) schickt den Inhalt jedes unklaren Anhangs ohnehin an Claude (`claude -p`, Abo). Ihre Antwort wird um `kurzfassung` und `vorschlag` erweitert. Einträge, die schon geprüft sind (oder in BuHa gegeben wurden und daher nie geprüft werden), fragt `belege relevanz` einmal nach, nur für die Kurzfassung; das Urteil wirkt dort nicht (die vorhandene Marke verhindert das automatische Weglassen).
- **Vorrang:** Betrag, Datum und Nummer aus den Regeln gehen vor; Claude füllt nur Lücken. „An wen“ kommt von Claude, ohne Antwort ersatzweise der gelesene Aussteller. „Wofür“ und der Satz kommen nur von Claude.

## Scope

Zwei Schritte im selben Ticket, je eine Auslieferung, jeweils unter 5 Dateien App-Code:

1. **Daten** (`src/belege/relevanz.py`, `src/belege/vorlage.py`, `src/belege/cli.py`): Anweisung und Antwort erweitern, prüfen, speichern, nachfragen, Zusammenführen mit den Regeln (`vorlage.kurzfassung`). Nachtrag ADR-0023. Tests `tests/test_relevanz.py`, `tests/test_vorlage.py`, `tests/test_cli*.py`.
2. **Anzeige** (`src/belege/dienst.py`, `src/belege/web/app.js`, `src/belege/texte_de.py`): Aufgabenliste trägt `kurz`; Liste und Detailansicht zeigen es. Browsertest in `tests/test_oberflaeche.py`.

Nicht dabei: Entscheidungen über Anhänge (archivieren, weglassen) ändern sich nicht; kein neuer Schalter (`[relevanz]` gilt); kein Aufruf beim Seitenaufruf; der Konnektor bleibt unverändert.

## Festlegungen

- **Antwort von Claude:** `{"urteil": …, "begruendung": …, "kurzfassung": {"an": …, "wofuer": …, "betrag": …, "datum": "JJJJ-MM-TT", "nummer": …}, "vorschlag": "<ein Satz>"}`; unbekannte Felder `null`. Fehlen `kurzfassung`/`vorschlag` oder sind sie ungültig, bleibt das Urteil gültig (rückwärtsverträglich), nur ohne Kurzfassung.
- **Prüfung:** Texte auf eine Zeile gefaltet, Links durch „[Link]“ ersetzt, je Feld höchstens 120 Zeichen (Satz 200), sonst das Feld verworfen; `datum` nur als gültiges ISO-Datum; leere Felder entfallen.
- **Speichern:** am Eintrag `kurzfassung` (nur gefüllte Felder), `vorschlag` und `kurzfassung_am` (Zeitpunkt, Marke „schon gefragt“). Ein Fehler setzt nichts; der nächste Lauf fragt erneut. Das automatische Weglassen bleibt wie in ADR-0023 an `relevanz_geprueft` gebunden.
- **Nachfragen (Bestand):** Das Ticket verlangt als Fertig-Kriterium, dass die offenen Anhänge am Server eine Kurzfassung tragen; das geht für schon geprüfte und in BuHa gegebene Einträge nur mit je einem einmaligen Aufruf. „Kein zusätzlicher Aufruf“ im Ticket meint neue Funde: dort kommt die Kurzfassung im selben Aufruf wie das Urteil. Der Nachholaufruf läuft im täglichen Lauf über das Abo (keine Kosten je Aufruf), höchstens `max_je_lauf` je Lauf, danach nie wieder je Eintrag. `belege relevanz` nimmt offene Einträge ohne `relevanz_geprueft` **oder** ohne `kurzfassung_am`, höchstens `max_je_lauf`; Dateien holt die Weiche `vorlage.hole_datei` (auch in BuHa gegebene).
- **Anzeige (Bedienkonzept BED-14, Desktop zuerst):** Liste: zweite Zeile die Kurzfassung „an · Betrag · wofür“ statt des Betreffs, dritte Zeile der Satz statt des technischen Grunds; ohne Kurzfassung wie heute. Der Betreff bleibt in der Detailansicht unter dem Titel stehen (wie heute), der technische Grund dort als „Warum offen“; die Suche über die Liste findet weiter auch den Betreff. Detail: oben in den Angaben „Gezahlt an“, „Wofür“, „Betrag“, „Datum“, „Nummer“, „Was zu tun ist“, darunter wie heute „Warum offen“, Zahlung im Konto, Eingang, Absender, Datei.
- Protokoll und Berichte nennen nie Inhalte, nur Zahlen. Tests nur mit erfundenen Daten und Attrappe statt `claude`.

## Acceptance Criteria

- **AC-1:** Given eine erfundene unklare Mail / When Claude (Attrappe) ein Urteil samt gültiger Kurzfassung und Satz liefert / Then trägt der Eintrag `kurzfassung`, `vorschlag` und `kurzfassung_am`, und das Urteil wirkt wie bisher.
- **AC-2:** Given eine Antwort ohne `kurzfassung` oder mit ungültigen Feldern (zu lang, kein Datum, Link) / When sie gelesen wird / Then bleibt das Urteil gültig, ungültige Felder fehlen, Links sind ersetzt; bei einem Aufruffehler wird nichts gesetzt.
- **AC-3:** Given ein offener, schon geprüfter Eintrag ohne Kurzfassung (auch ein in BuHa gegebener) / When `belege relevanz` läuft / Then wird er einmal gefragt, erhält die Kurzfassung, bleibt offen, auch wenn das Urteil „sicher_irrelevant“ lautet; ein zweiter Lauf fragt ihn nicht wieder.
- **AC-4:** Given gelesene Angaben (Betrag in Cent, Datum, Nummer) und eine Kurzfassung mit anderen Werten / When `vorlage.kurzfassung` zusammenführt / Then gelten die Werte der Regeln, Claude füllt nur Lücken; ohne „an“ von Claude steht der Aussteller.
- **AC-5:** Given ein offener Anhang mit Kurzfassung / When die Aufgabenseite im Browser (Chromium und WebKit) geladen wird / Then zeigt die Zeile „an · Betrag · wofür“ und den Satz, die Detailansicht die sechs Angaben; ein Anhang ohne Kurzfassung sieht aus wie heute.
- **AC-6 (nachgelagert):** Given der tägliche Lauf nach der Auslieferung / When er gelaufen ist / Then tragen die offenen Anhänge am Server eine Kurzfassung (gezählt nur am Server), und die Seite zeigt sie (Bild mit erfundenen Daten im Issue).

## Test Plan

- `tests/test_relevanz.py`: Antwort mit Kurzfassung und Satz (AC-1), ohne/ungültig/mit Link (AC-2), Anweisung verlangt die Felder; Attrappe statt `claude`.
- `tests/test_vorlage.py`: `uebernimm` speichert Kurzfassung auch bei vorhandener Marke ohne Weglassen (AC-3), `kurzfassung` führt zusammen (AC-4).
- `tests/test_cli*.py`: `belege relevanz` fragt geprüfte Einträge ohne Kurzfassung einmal nach, auch hochgeladene (AC-3).
- `tests/test_oberflaeche.py`: Zeile und Detail mit und ohne Kurzfassung, Chromium und WebKit (AC-5).
- Jeder Test zuerst rot, dann grün.

## Definition of Done

- Alle Tests grün lokal und in der CI, beide Auslieferungen gemergt und auf dem Server live.
- ADR-0023 um Kurzfassung ergänzt.
- Durchlauf im Browser mit erfundenen Daten, helles Bild im Issue; am Server nach dem Lauf nachgezählt (Zahlen nur im Chat).
