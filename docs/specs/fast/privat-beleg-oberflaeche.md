# „Privat bezahlt“ in der Prüfansicht und als Kennzeichen in der Liste, Auslieferung 3 (#7)

Teil von Ticket #7 (Epic #13). Auslieferung 1: `privat-gesellschafter-zahlung.md`, 2: `privat-bezahlter-beleg.md` (Schnittstelle `POST /api/buchungen/{sha256}/privat`). **Diese Spec: Oberfläche.** Entscheidung des Betreibers (24.12.2026, Ticket #7): **Variante B**. Markiert wird nur per Schalter in der Prüfansicht; die Aufgabenliste zeigt nur das Kennzeichen, keinen Knopf in der Zeile. Verworfen: Knopf in jeder Zeile und Umschalter „Firma | Privat“.

## Ziel

In der Prüfansicht lässt sich ein Beleg mit einem Schalter als „privat bezahlt“ markieren und wieder zurücknehmen. Wer privat bezahlt ist, trägt in der Liste und in der Prüfansicht das Kennzeichen „Privat bezahlt“.

## Scope

App-Code geschätzt 55 Zeilen in 5 Dateien: `src/belege/buchungen.py` (`offene` liefert `privat`), `src/belege/texte_de.py`, `src/belege/web/index.html`, `app.js`, `app.css`. Tests: `tests/test_buchungen.py`, `tests/test_oberflaeche.py`. Nicht dabei: Knopf in der Liste, Markieren in der Liste, Claude-Anbindung.

## Festlegungen

- **Daten:** Jeder Eintrag von `/api/aufgaben` unter `buchungen` und `gebucht` hat `privat` (0|1; aus `bezahlung`, jüngste Zeile; ohne Tabelle 0). Der Schalter schickt `POST /api/buchungen/{sha256}/privat` sofort beim Umlegen (unabhängig von „Stimmt so“) und wirkt auch bei ohne Prüfung gebuchten Belegen.
- **Wortlaut (wörtlich, `texte_de`):** Schalter `privat.schalter` = „Privat bezahlt“, darunter `privat.schalter.hinweis` = „Gegen das Verrechnungskonto buchen“; Kennzeichen `privat.kennzeichen` = „Privat bezahlt“; Fehler `privat.fehler` = „Das Markieren hat nicht geklappt. Bitte versuche es noch einmal.“
- **Prüfansicht:** Schalter (`role="switch"`, `aria-checked`) im Kasten „Vorschlag des Programms“ zwischen den Auswahllisten und „Stimmt so“; das Kennzeichen steht hinter Lieferant und Datum. Nur sichtbar, wenn der Vorschlag einen Lieferanten (Kreditor, Nummer ab 70000) hat; sonst ausgeblendet (Debitor-Belege können nicht privat bezahlt sein).
- **Liste:** Das Kennzeichen steht in der Zeile hinter dem Stufengrund, in beiden Gruppen („Buchungen zum Prüfen“, „Ohne Prüfung gebucht“); die Zeile bleibt eine Schaltfläche zum Öffnen der Prüfansicht, ohne zweiten Knopf.
- **Fehler:** Antwort ≠ 200 (außer 401 → Anmeldung): Schalter springt zurück, `privat.fehler` erscheint im Meldungsfeld der Prüfansicht.
- Weiterblättern oder „Stimmt so“ ändert die Markierung nicht.

## Acceptance Criteria

- **AC-1:** Given ein offener und ein gebuchter Vorschlag, einer davon privat bezahlt / When `/api/aufgaben` / Then tragen `buchungen` und `gebucht` je Eintrag `privat` 0 oder 1 (Markierung gilt in beiden Gruppen; ohne Tabelle `bezahlung` überall 0).
- **AC-2:** Given die Prüfansicht eines Belegs mit Lieferant / Then steht der Schalter „Privat bezahlt“ mit „Gegen das Verrechnungskonto buchen“ zwischen Steuer und „Stimmt so“, aus.
- **AC-3:** Given der Schalter aus / When er umgelegt wird / Then geht `POST …/privat` mit `{"privat": true}` hinaus, der Schalter steht auf an (`aria-checked=true`), das Kennzeichen „Privat bezahlt“ erscheint hinter Lieferant und Datum, und `bezahlung` enthält die Markierung; erneutes Umlegen nimmt sie zurück (`false`, Kennzeichen weg).
- **AC-4:** Given ein privat bezahlter Beleg / When die Liste angezeigt wird / Then zeigt seine Zeile das Kennzeichen, die anderen nicht; es gibt in keiner Zeile einen zweiten Knopf (die Zeile ist die einzige Schaltfläche); die Prüfansicht öffnet mit gesetztem Schalter.
- **AC-5:** Given die Prüfansicht eines Belegs ohne Lieferanten bzw. mit Debitor / Then ist der Schalter nicht sichtbar.
- **AC-6:** Given der Dienst lehnt ab (z. B. 503) / When der Schalter umgelegt wird / Then springt er zurück, die Meldung „Das Markieren hat nicht geklappt. Bitte versuche es noch einmal.“ erscheint, das Kennzeichen bleibt aus.
- **AC-7:** Given der Schalter ist an / When „Stimmt so“ gedrückt wird / Then bleibt die Markierung bestehen (kein zweiter Aufruf von `…/privat`).
- **AC-8:** Der Schalter ist mit der Tastatur bedienbar (Fokus, Leertaste) und trägt einen zugänglichen Namen „Privat bezahlt“; schmale Breite (390 px) und dunkle Darstellung brechen nicht um oder werden unlesbar (Prüfung im Test, Bilder bleiben bei Claude).

## Was darf sich nicht ändern

- Feste Felder von `/api/aufgaben` bleiben, nur `privat` kommt dazu; „Stimmt so“, Entscheiden, Regeln, Paket und Übergabe unverändert; die Liste hat keine zusätzliche Schaltfläche.

## Test Plan

`tests/test_buchungen.py` AC-1 (Speicher), `tests/test_oberflaeche.py` AC-2 bis AC-8 (Chromium und WebKit, Desktop hell; AC-8 zusätzlich schmal und dunkel). Erfundene Daten, zuerst rot, dann grün; danach Lauf von test_buchungen, test_dienst, test_oberflaeche, test_konnektor.

## Definition of Done

Alle AC belegt, Tests grün, die App im Simulator-Ersatz (Browser mit erfundenen Daten) als Nutzer durchgespielt (Schalter, Liste, Prüfansicht, Fehlerfall), ausgeliefert und auf dem Server aktiv; danach Ticket #7 erledigt.
