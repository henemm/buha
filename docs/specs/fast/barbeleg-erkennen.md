# Mini-Spec: Barbeleg wird erkannt und wie „privat bezahlt“ gebucht

Issue: #9 (Teil von #13, baut auf #7). Workflow: `barbeleg-ohne-kontobewegung`. Nur Regeln, kein Modell: Textmuster auf dem Belegtext. Regel-Nulllinie: es gibt keine bessere Quelle, die Zahlungsart steht nur im Beleg.

## Problem und Ziel

Eine Quittung mit „Bar bezahlt“ wird heute wie jede Rechnung gebucht (Aufwand an Kreditor). Weil nie eine Bankzahlung kommt, bleibt der Posten ewig offen. Danach erkennt das Programm beim Vorschlagen einen Barbeleg und markiert ihn wie „privat bezahlt“ (#7). Das Quartalspaket bucht ihn dann gegen das Verrechnungskonto; eine eigene Kasse gibt es nicht. Wer die Markierung nicht will, nimmt sie in der Prüfansicht zurück (vorhandener Schalter).

## Scope

App-Code rund 45 Zeilen in vier Dateien: `src/belege/erkennung.py` (neu `bar_bezahlt(text)`), `src/belege/cli.py` (`cmd_kontieren` sammelt Barbelege), `src/belege/buchungen.py` (`speichere` bekommt `bar`, schreibt die Markierung), `src/belege/texte_de.py` (Hinweiswortlaut in der Prüfansicht, falls nötig). Kein Schemawechsel, keine neue Abhängigkeit, kein neuer Schlüssel in Einstellungen.

Nicht dabei: eigene Kasse, Kassenbuch, Barbelege, die schon geprüft (entschieden) sind, Fremdsprachen außer deutschen Mustern.

## Festlegungen

- **Muster (Regel, ohne Groß-/Kleinschreibung):** „bar bezahlt“, „bezahlt in/per bar“, „bar erhalten“, „bar beglichen“; Zahlungsfeld „Zahlungsart/Zahlungsweise/Zahlungsmethode/Zahlungsform/Zahlung: Bar“ oder „…: Barzahlung“; „Barzahlung“ als eigene Zeile. Kein Treffer bei Wortteilen („Barcode“, „Bargeldlos“, „Barbara“), bei „Überweisung oder Barzahlung“, „Barzahlung nicht möglich“ und „nicht bar“.
- **Einmal gesetzt, nie überschrieben:** Die Erkennung schreibt die Markierung (Tabelle `bezahlung`, privat 1) nur für einen Beleg, der noch keine Zeile in `bezahlung` hat und noch keine Entscheidung. Nimmt der Betreiber die Markierung zurück, bleibt sie zurückgenommen, auch bei jedem späteren Lauf.
- **Nur Lieferantenbelege:** Das Paket ignoriert die Markierung bei Debitoren (#7). Die Erkennung markiert nur Belege, deren vorgeschlagenes Konto ein Kreditor ist oder noch fehlt.
- **Messung:** Fehlalarme werden am eigenen Bestand auf dem Server gemessen (erkannte Belege einzeln durchsehen); Zahlen und Namen daraus kommen nie ins Repo oder Issue, nur „keine Fehlalarme“ oder die daraus geschärfte Regel.

## Acceptance Criteria

- **AC-1:** Given erfundene Belegtexte „Café Erfunden, 3,50 €, 7 %, Bar bezahlt“, „Zahlungsart: Bar“, „Zahlungsweise: Barzahlung“ und „Betrag bar erhalten“ / When `bar_bezahlt` prüft / Then ist jeder ein Barbeleg.
- **AC-2:** Given Texte „Barcode 4006381333931“, „Überweisung oder Barzahlung möglich“, „Barzahlung nicht möglich“, „bargeldlos“ und eine Rechnung ohne Zahlungsart / When `bar_bezahlt` prüft / Then ist keiner ein Barbeleg.
- **AC-3:** Given ein erfundener Barbeleg eines bekannten Lieferanten, noch ohne Entscheidung / When `belege kontieren` läuft / Then steht er in `bezahlung` mit privat 1 und `gebuchte` liefert privat = 1.
- **AC-4:** Given derselbe Beleg, dessen Markierung der Betreiber danach zurücknimmt (`setze_privat` False) / When `belege kontieren` erneut läuft / Then bleibt er unmarkiert (keine neue Zeile).
- **AC-5:** Given ein Barbeleg, der schon eine Entscheidung hat / When `belege kontieren` läuft / Then ändert sich nichts an `bezahlung`.
- **AC-6:** Given ein Beleg ohne Barhinweis / When `belege kontieren` läuft / Then entsteht keine Zeile in `bezahlung` und die Buchung bleibt Aufwand an Kreditor.
- **AC-7:** Given ein erkannter Barbeleg (Aufwand 6805, 3,50 €) und `verrechnungskonto = 1350` / When das Quartalspaket entsteht / Then steht im Stapel Soll 6805 an 1350 statt an den Kreditor (Buchung wie bei „privat bezahlt“).
- **AC-8:** Given ein Debitor-Beleg mit Barhinweis / When `belege kontieren` läuft / Then wird nichts markiert.
- **AC-9:** Given eine `buchungen.sqlite` aus altem Stand ohne Tabelle `bezahlung` / When `belege kontieren` läuft / Then läuft es ohne Fehler und legt die Tabelle an.

## Was darf sich nicht ändern

Belege ohne Barhinweis, Entscheiden, Regeln, Stufen der Vorschläge, Zahlungsposten, Prüfsummen und die Übergabe bleiben unverändert.

## Test Plan

`tests/test_erkennung.py` AC-1, AC-2; `tests/test_cli.py` AC-3 bis AC-6, AC-8, AC-9; `tests/test_uebergaben.py` AC-7. Nur erfundene Daten, zuerst rot, dann grün; danach Lauf von test_erkennung, test_buchungen, test_cli, test_uebergaben, test_dienst.

## Definition of Done

Alle AC belegt, betroffene Tests grün, Ablauf lokal mit erfundenem Barbeleg von `kontieren` bis ins Paket durchgespielt, Fehlalarm-Messung auf dem Server ohne Befund, ausgeliefert und aktiv.
