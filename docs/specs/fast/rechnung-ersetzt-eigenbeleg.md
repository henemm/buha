# Mini-Spec: Spätere Rechnung ersetzt den Eigenbeleg

Issue: #383 (Epic #367). Workflow: `rechnung-ersetzt-eigenbeleg`, Fast Track. Baut auf #361 (ADR-0040) und #375 (ADR-0041) auf.

## Problem und Ziel

Ein Eigenbeleg liegt unveränderbar im Archiv. Kommt die echte Rechnung zur selben Zahlung später doch noch, liegen heute beide
Belege im Quartalspaket, und zu beiden gibt es einen Buchungsvorschlag: Das Steuerbüro könnte den Aufwand doppelt buchen.
Danach gilt: Gehört eine spätere Rechnung zu einer Zahlung, deren einziger Beleg ein Eigenbeleg ist, ersetzt sie ihn. Die
Zahlung zeigt auf die Rechnung, Paket und Buchungsliste lassen den Eigenbeleg aus, er bleibt im Archiv und ist als ersetzt
gekennzeichnet; am offenen Anhang sagt BuHa, dass die Rechnung den Eigenbeleg ersetzt.

## Grundlage

- Betreiber 28.12.2026 im Issue: „Ja, die spätere Rechnung soll den Eigenbeleg ersetzen.“ Möglichkeit (a); der bloße Warnhinweis
  im Paket ist verworfen.
- Bausteine, nichts neu erfinden: Einspruchstabelle aus #375 (nur ergänzend, `gilt = 0` löst ein Paar, eine Marke ohne Zahlung
  nimmt den Beleg aus Paket, Buchungsliste und Vorschlägen), Zuordnungsregel `eigenbeleg` (#361), Zeile „Zahlung im Konto“ und
  Kasten „Passende Zahlung“ am offenen Anhang (#219, #171), Zeile „Prüfung“ in der Belegansicht (#377).

## Scope

App-Code rund 120 Zeilen in 5 Dateien:

| Datei | Änderung |
|---|---|
| `src/belege/zuordnung.py` | Grund `ersetzt`; Ersetzen beim Zuordnen (`nachreichen`, `speichere`); Zahlungen nur mit Eigenbeleg lesen; ersetzte Eigenbelege lesen; „Rückgängig“ greift nicht |
| `src/belege/cli.py` | Der tägliche Lauf sieht Zahlungen nur mit Eigenbeleg als offen für die Regeln, nicht für die DATEV-Deckung |
| `src/belege/dienst.py` | Offener Anhang schlägt die Zahlung mit Eigenbeleg vor; Zuordnen dorthin erlaubt; Belegansicht trägt `ersetzt` |
| `src/belege/texte_de.py` | vier neue Wortlaute |
| `src/belege/web/app.js` | Zeile „Zahlung im Konto“, Marke im Kasten, Zeile „Prüfung“ der Belegansicht |

Dazu ADR-0045 und der Verweis in ADR-0040 (Folgen). Tests zählen nicht: `tests/test_zuordnung.py`, `tests/test_cli.py`,
`tests/test_dienst.py`, `tests/test_oberflaeche.py`; nur erfundene Daten.

Nicht dabei: Ein Eigenbeleg, der schon übergeben ist, steht in der Nachlieferung wie bisher bei den geänderten Belegen als
„kein Beleg“, die Rechnung kommt als neuer Beleg dazu (das Paket selbst bleibt unverändert). Wird die Rechnung später mit
„Stimmt nicht“ gelöst, kommt der Eigenbeleg nicht zurück; die Zahlung ist dann wieder offen.

## Festlegungen

**Wann ersetzt wird.** Beim Zuordnen einer Datei zu einer Zahlung, deren geltende Zuordnungen alle die Regel `eigenbeleg`
tragen, und nur wenn die neue Zuordnung selbst nicht die Regel `eigenbeleg` hat. Gilt für jeden Weg: Zuordnen in BuHa
(Regel `manuell`), Nachreichen (`nachgereicht`) und den täglichen Lauf (alle Regeln samt Sammel- und Teilzahlung).
Trägt die Zahlung neben dem Eigenbeleg noch einen anderen Beleg, wird nichts ersetzt und nichts zugeordnet (wie bisher).

**Wie ersetzt wird (nur ergänzend, in derselben Schreib-Transaktion wie die neue Zuordnung).** Je Eigenbeleg der Zahlung zwei
Zeilen in `einspruch`: die Marke (ohne Zahlung, `gilt = 0`, Grund `ersetzt`) und das gelöste Paar (Zahlung, Eigenbeleg,
`gilt = 0`, Grund `ersetzt`, Betrag und Regel des Paars). Auslöser ist die neue Rechnung. Archiv, Zuordnungstabelle und
Index bleiben unverändert. Mit der Marke fehlt der Eigenbeleg in Quartalspaket, Buchungsliste, Vorschlägen und freien Belegen
wie jeder als „kein Beleg“ markierte (#375). Scheitert das Ablegen der Rechnung, wird auch nicht ersetzt.

**Nicht zurücknehmbar über „Stimmt nicht“.** Eine Ersetzung ist keine Entscheidung „Stimmt nicht“: `stimmt_nicht_zurueck`
nimmt sie nie zurück, weder am Eigenbeleg noch an der Rechnung.

**Täglicher Lauf.** Zahlungen, deren geltende Zuordnungen alle `eigenbeleg` sind, gelten für `ordne_zu`, `ordne_sammel_zu`
und `ordne_teil_zu` als nicht vergeben (der Eigenbeleg selbst bleibt vergeben); für die Deckung durch DATEV bleiben sie vergeben.

**Offener Anhang.** Passt ein offener Anhang nach denselben Regeln wie bei offenen Zahlungen (`zahlungsvorschlaege`) zu einer
Zahlung mit Eigenbeleg (Zeitraum wie die offenen Zahlungen, Eigenbeleg im Index), trägt der Eintrag diese Zahlung zusätzlich
in `zahlungen` mit `eigenbeleg` (Dateiname des Eigenbelegs), nach den offenen. Der Kasten „Passende Zahlung“ zeigt sie mit der
Marke „Ersetzt den Eigenbeleg“ und dem Knopf „Zuordnen“; die Zeile „Zahlung im Konto“ zeigt, wenn keine offene Zahlung passt,
„Belegt mit Eigenbeleg {datei}“ und darunter „→ zuordnen, die Rechnung ersetzt ihn“. `POST /api/zahlungen/{finom_id}/zuordnen`
nimmt eine solche Zahlung an.

**Belegansicht.** Ein ersetzter Eigenbeleg trägt `ersetzt` {Zeitpunkt, Dateiname der Rechnung} statt `kein_beleg`; die Zeile
„Prüfung“ zeigt „Ersetzt durch {datei}, am {zeit}“.

Sichtbare Texte, wörtlich (neu in `texte_de.py`):

| Schlüssel | Wortlaut |
|---|---|
| `anhang.konto.eigenbeleg` | Belegt mit Eigenbeleg {datei} |
| `anhang.konto.eigenbeleg.folge` | → zuordnen, die Rechnung ersetzt ihn |
| `zuordnen.zahlung.eigenbeleg` | Ersetzt den Eigenbeleg |
| `beleg.ersetzt` | Ersetzt durch {datei}, am {zeit} |

## Acceptance Criteria

- **AC-1:** Wird einer Zahlung, deren einziger Beleg ein Eigenbeleg ist, eine Rechnung zugeordnet (`nachreichen`), zeigt die Zahlung danach nur auf die Rechnung, der Eigenbeleg ist als ersetzt markiert, und an Zuordnungstabelle und Archiv ist keine Zeile geändert oder gelöscht.
- **AC-2:** Ein ersetzter Eigenbeleg fehlt in Quartalspaket und Buchungsliste; die Rechnung steht darin.
- **AC-3:** Ein zweiter Eigenbeleg ersetzt nichts, eine Zahlung mit Eigenbeleg und weiterem Beleg nimmt keine Rechnung an, und scheitert das Ablegen der Rechnung, bleibt der Eigenbeleg unverändert gültig.
- **AC-4:** Der tägliche Lauf ordnet eine spätere Rechnung, die nach seinen Regeln eindeutig zu einer Zahlung mit Eigenbeleg passt, dieser Zahlung zu und ersetzt den Eigenbeleg; DATEV-Bestand deckt eine solche Zahlung nicht.
- **AC-5:** Ein offener Anhang, der zu einer Zahlung mit Eigenbeleg passt, zeigt „Belegt mit Eigenbeleg {datei}“ mit „→ zuordnen, die Rechnung ersetzt ihn“ und im Kasten die Zahlung mit „Ersetzt den Eigenbeleg“; „Zuordnen“ ordnet zu und ersetzt.
- **AC-6:** Die Belegansicht zeigt beim ersetzten Eigenbeleg „Ersetzt durch {datei}, am {zeit}“ statt „Kein Beleg“.
- **AC-7:** „Rückgängig“ zu „Stimmt nicht“ nimmt eine Ersetzung nie zurück, weder am Eigenbeleg noch an der Rechnung.

## Test Plan

- `tests/test_zuordnung.py`: Ersetzen über `nachreichen` und `speichere`, unveränderte Tabellen, zweiter Eigenbeleg, weiterer
  Beleg, scheiterndes Ablegen, Rücknahme greift nicht, Lesen der Zahlungen mit Eigenbeleg (AC-1, AC-3, AC-7).
- `tests/test_cli.py`: täglicher Lauf mit Eigenbeleg und späterer Rechnung; DATEV-Bestand (AC-4).
- `tests/test_dienst.py`: `/api/aufgaben` mit Vorschlag `eigenbeleg`, Zuordnen, Paket ohne Eigenbeleg, Belegansicht (AC-2, AC-5, AC-6).
- `tests/test_oberflaeche.py` (ein gezielter Browsertest, erfundene Daten): Zeile, Marke, Zuordnen; Belegansicht (AC-5, AC-6).
- Durchlauf im lokalen Dienst mit erfundenen Belegen, Bildschirmfoto hell ins Issue.

## Definition of Done

- Alle AC durch Tests belegt, zuerst rot, dann grün; volle Testreihe in CI grün (MacBook: nur gezielte Läufe).
- Gegenprüfung durch einen frischen Teilagenten vor dem Merge (Geld, Archiv).
- Durchlauf im lokalen Dienst als Nutzer durchgespielt, Beleg ins Issue.
- Ausgeliefert, auf dem Server eingeschaltet, Issue geschlossen, Leitstand benachrichtigt.
