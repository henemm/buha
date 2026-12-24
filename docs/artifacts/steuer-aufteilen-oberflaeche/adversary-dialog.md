# Adversary Dialog — steuer-aufteilen-oberflaeche
Spec: docs/specs/fast/steuer-aufteilen-oberflaeche.md
Datum: 2026-12-24 15:58

## Checkliste
- [x] **AC-1:** Given ein offener Beleg mit „mehrere“ (7 % und 19 %, 39,25 €) / When der Betreiber ihn in BuHa prüft / Then erscheint „Steuer aufteilen“ mit Gesamtbetrag 39,25 €, je Satz einer Zeile und Restbetrag 39,25 €; „Stimmt so“ ist gesperrt und der alte Hinweis ist weg.
- [x] **AC-2:** Given die Prüfansicht / When der Betreiber 17,85 € bei 19 % eingibt / Then zeigt die Zeile Steuer 2,85 €, Zusammen 17,85 € und Restbetrag 21,40 €; erst mit 21,40 € bei 7 % ist der Restbetrag 0,00 € (grün) und „Stimmt so“ frei.
- [x] **AC-3:** Given eine Zeile mit berechneter Steuer 1,40 € / When der Betreiber 1,41 € einträgt / Then bleibt der Wert, die Zeile zeigt „berechnet 1,40 €, von dir geändert“; bei 1,60 € erscheint die Meldung zur Abweichung und „Stimmt so“ ist gesperrt; eine Änderung des Betrags rechnet die Steuer neu und hebt das Überschreiben auf.
- [x] **AC-4:** Given gültige Teile und der Klick auf „Stimmt so“ / When die Anfrage an den Dienst geht / Then enthält sie `teile` mit Schlüssel, Betrag und Steuer in Cent (402/2140/141 und 401/1785/285), der Beleg verschwindet aus der Liste und ist im Dienst als gebucht mit genau diesen Teilen gespeichert (Ende-zu-Ende mit echtem Dienst, erfundene Daten).
- [x] **AC-5:** Given ein Satz kommt doppelt oder ein Betrag ist keine Zahl oder ≤ 0 / When der Betreiber eingibt / Then bleibt „Stimmt so“ gesperrt (ein Satz lässt sich nicht doppelt wählen; „+ Weiterer Steuersatz“ bietet nur freie Sätze; ein Eintrag wie „abc“ zeigt „Bitte einen Betrag wie 17,85 eintragen.“).
- [x] **AC-6:** Given ein Beleg mit einem Steuersatz oder „mehrere“ ohne Betrag / When er geprüft wird / Then verhält sich die Prüfansicht wie heute (kein Kasten „Steuer aufteilen“).
- [x] **AC-7:** Given zwei „mehrere“-Belege / When der Betreiber beim ersten Beträge einträgt und zum zweiten blättert / Then zeigt der zweite seine Vorbelegung ohne Werte des ersten; zurück zum ersten zeigt dessen Vorschlag neu.
- [x] **AC-8:** Given Chromium und WebKit, schmales (390 px) und breites Fenster, hell und dunkel / When die Prüfansicht mit dem Kasten offen ist / Then gibt es kein seitliches Rollen, Knöpfe und Felder sind mindestens 44 px hoch, und der Restbetrag ist in beiden Farbschemata gut lesbar.

## Dialog

### Runde 1
**Adversary:** Ziel: Behebung von F001, F002, F003 widerlegen und Nebenwirkungen finden. Aufbau: frischer Wegwerf-Dienst aus der Arbeitskopie (PYTHONPATH=src, erfundene Belege, Skripte unter scratchpad/adv4/), Playwright Chromium; Tests der Arbeitskopie gezielt: `pytest -k "22_ac10 or 3b_f00 or 3b_ac1 or 3b_ac3 or 3b_ac5 or 3b_ac6 or 3b_ac7"` = 28 passed.
- F001 behoben: Beleg „mehrere“ ohne Betrag (Vorschlag betrag NULL): `#aufteilen` hidden, `#mehrere` sichtbar mit „7 % und 19 % Vorsteuer / Das Aufteilen ... kommt in einem späteren Schritt.“, `#steuerZeile` hidden, Hinweis „Stimmt so bestätigt Lieferant und Konto...“, „Stimmt so“ frei, sendet `{lieferant,konto,steuer:"mehrere"}` (Dienst: bestaetigt, teile []) (Code reference: src/belege/web/app.js:635, :691, :748). „mehrere“ mit Betrag: nur `#aufteilen` sichtbar, `#mehrere` hidden, Hinweis der Aufteilung. Keine Doppelanzeige. Texte `pruefen.mehrere.*` wieder vorhanden (Code reference: src/belege/texte_de.py:192).
- F002 behoben: „17 85“, „1 234,50“, „17 ,85“, „1 .234,50“, „1.2.3“ -> Meldung „Bitte einen Betrag wie 17,85 eintragen.“, Rest unverändert 39,25 €, gesperrt. Gültig: „1.234,50“ (1.234,50 €), „17,85“, „17,85 €“, „17,85€“, „ 17,85 “, NBSP-umrahmt „17,85 €“ (je Zusammen 17,85 €, Rest 21,40 €). Regex ohne Leerzeichen im Inneren (Code reference: src/belege/web/app.js:645). Steuerfeld: „1,40 €“ und „ 1,40 “ gültig, „1.40“ und „1,400“ Meldung.
- F003 behoben: Steuer „1,40“ bei berechnet 1,40 -> kein „von dir geändert“, keine Klasse `ueberschrieben`; „1,4“ ebenso; „1,41“ -> „berechnet 1,40 €, von dir geändert“; „1,45“ dann zurück auf „1,40“ -> Hinweis weg; Betrag neu getippt hebt Überschreiben auf (Code reference: src/belege/web/app.js:716). Leeres Steuerfeld nach Überschreiben: Zahl-Meldung, gesperrt.
- Ende-zu-Ende: 21,40 (7 %) + „17,85 €“ (19 %) mit Steuer 2,85 von Hand (gleich Berechnung) -> Anfrage `teile` 402/2140/140 und 401/1785/285; Datenbank `entscheidung.teile` = [["402",2140,140],["401",1785,285]]. Konsolenfehler: keine.
- Tests geprüft: `test_22_ac10_...` behält alle alten Assertionen (Kasten sichtbar, beide Texte, gestrichelter Rand, Hinweis, Absenden, gespeicherte Entscheidung) und ändert nur die Vorbedingung (`betrag: None`) plus eine Zusatzprüfung `#aufteilen` hidden; `test_3b_ac6_mehrere_ohne_betrag_...` prüft nur „kein Kasten, Steuer-Auswahl hidden“, nicht den alten Hinweis, der Rest wird aber von test_22_ac10 abgedeckt. Anpassung legitim: die alte Vorbedingung (mehrere MIT Betrag) widerspricht AC-1 („alter Hinweis ist weg“), Spec-Klarstellung und AC-6 („ohne Betrag wie heute“) decken die neue; der Test ist nicht abgeschwächt, sondern auf den Fall zugeschnitten, für den der alte Kasten noch gilt. `test_3b_f002_*` (17 85, 1 234,50 ungültig, NBSP/€ am Rand gültig) und `test_3b_f003_*` (1,41 dann 1,40 -> Klasse weg, Hinweis unsichtbar) prüfen die Behebung tatsächlich.
- Beobachtung ohne Befund: Steuer vor dem Betrag getippt lässt ein leeres, sichtbares `.teil-hinweis`-Element (kein Text, keine Wirkung). F004 bewusst offen (Spec: Klarstellungen), nicht erneut gewertet.
**Implementierer:** (Prüfer-Lauf, kein Code geändert.)

### Runde 2
**Adversary:** Zweiter Zugriff auf Nebenwirkungen: Beleg mit einem Satz bleibt unverändert (`#aufteilen` hidden, Steuer-Auswahl sichtbar, Test test_3b_ac6_ein_steuersatz ... grün); Blättern (test_3b_ac7) grün; „ohne Steuer“-Zeile readonly, Steuer 0,00. Kein weiterer Befund.
**Implementierer:** (Prüfer-Lauf, kein Code geändert.)

## Herkunft der Vorbedingungen

Alle Belege, Namen und Beträge erfunden; Wegwerf-Dienst unter scratchpad/adv4 (Seed seed3.py plus ein SQL-Update: Betrag des Belegs C leer), danach nur über die Oberfläche bedient; Dienst per PID beendet.

Code reference: src/belege/web/app.js:635
Code reference: src/belege/texte_de.py:192

## Verdict
**VERIFIED**

F001, F002, F003 sind behoben, ohne Nebenwirkung; Anpassung der AC-1-/AC-6-Tests legitim. F004 bewusst offen.

## Geprüfte Dateien

- sha256:78d31eb5b98886aff8a7e91b1131194ab91e3f757b3c6b7c7cdd5612dd7a01a8  src/belege/texte_de.py
- sha256:a07f1cdc497b49e6996853dfd88a896b7cacc5bfef338f2857721f174c0b2c77  src/belege/web/app.js

## Prüfbasis

- base: ffce23a3c45524d3d3ceb1f82d02325a75e7df67
- blob:5eb6ece78ff22a0fd16c58d5bee8af1d41a960da  src/belege/texte_de.py
- blob:c501401a38e4c6cef3ce02c2fe9d681119cb0790  src/belege/web/app.js
- fp:edaff7ee2ff8e696198b330c2dd82e14a4789bd7377cba547101e07e368b0005  src/belege/texte_de.py
- fp:fe68c080a6f9ff88a99ceececa6b454d49149d36160ab3284255594582bd68bf  src/belege/web/app.js
