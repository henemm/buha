# ADR-0029: Belegrecherche durch Claude: Programm sammelt, Claude urteilt, Funde sind nur Vorschläge

- **Status:** gilt (seit 28.12.2026 im täglichen Lauf eingeschaltet, Schwelle „sicher“ seit #197 gesetzt, siehe Nachträge)
- **Datum:** 2026-12-26
- **Quelle:** Issue #173 (Epic #152), Spec `docs/specs/eingang/beleg-recherche.md`; baut auf ADR-0023 auf, berührt ADR-0008, ADR-0011, ADR-0021, ADR-0022
- **Entscheidung von:** Betreiber (Anforderung „Claude recherchiert den Beleg je offener Zahlung“), Umsetzung Tech Lead

## Kontext

Nach allen festen Regeln der Zuordnung (Namensbrücke, Sammel- und Teilzahlung, DATEV-Deckung) bleiben Ausgaben ohne Beleg, deren Beleg oft im Postfach liegt, aber von keiner Regel erkannt wird. Ohne Modell bleiben alle diese Zahlungen offen und ohne Hinweis (Nulllinie). Später sollen sichere Funde selbst abgelegt werden; das ist unumkehrbar (ADR-0008) und braucht deshalb eine verlässliche, messbare Sicherheit.

## Entscheidung

- **Regeln zuerst:** Die Zuordnung läuft unverändert. Nur offene Ausgaben ab Startdatum (ADR-0011) bis heute minus `tage_nachlauf`, neueste zuerst, höchstens `max_je_lauf` (Vorgabe 20), gehen in die Recherche. Eingänge nicht.
- **Programm sammelt, Claude urteilt (Variante A):** Das Programm sucht je Zahlung im Postfach (Namen samt Namensbrücke, Betrag in zwei Schreibweisen, Nummern aus dem Verwendungszweck, Zeitfenster um den Zahltag) und legt die Kandidaten nummeriert und gekürzt (4000 Zeichen) in einen Wegwerf-Ordner. Claude bekommt kein Suchwerkzeug und keinen Zugang zu Postfach oder Archiv (Variante B verworfen); eine zweite Suchrunde mit Suchbegriffen von Claude (A+) ist ein eigener späterer Schritt.
- **Aufruf wie ADR-0023:** `claude -p --output-format json --model <modell> --no-session-persistence --allowedTools Read --add-dir <Wegwerf-Ordner>` über das Abo, ohne `ANTHROPIC_API_KEY` und `ANTHROPIC_AUTH_TOKEN`, Zeitgrenze je Aufruf (Vorgabe 120 s), Ordner danach gelöscht. Antwort: genau ein JSON-Objekt `{"kandidat", "einschaetzung", "begruendung", "naechster_schritt"}`; eine Kandidatennummer außerhalb der vorgelegten Menge ist ein Fehler.
- **Sicherheit = min(Einschätzung des Modells, Deckel der festen Prüfungen):** Startwerte Betrag exakt 40, Betrag umgerechnet (EZB, ADR-0021) 25, Aussteller passt (auch über die Namensbrücke) 20, Rechnungsnummer im Zweck 15, Tagesabstand im Fenster 10; ohne Betragstreffer höchstens 39, mit einem zweiten Kandidaten nahe am besten höchstens 59. Das Modell kann nur senken, nie über die Regeln heben; Anweisungen in Mailtexten heben höchstens die Einschätzung.
- **Stufen erst nach Messung:** `schwelle_sicher` und `schwelle_mittel` sind leer; ein leerer Wert vergibt die Stufe nicht, alles ist „schwach“, bis die Messung (#175) eine Schwelle ohne Fehlgriff zeigt.
- **Ohne Kandidaten kein Modellaufruf:** Zeile „nicht gefunden“ mit nächstem Schritt aus Regeln: bei bekannten Zahlungsdiensten „im Portal abrufen“, sonst „beim Lieferanten anfordern“.
- **Rechnung nur als Link (ADR-0022):** Wählt Claude eine Mail ohne Anhang, deren Text einen Link enthält, setzt das Programm „Rechnung über den Link abrufen“. Kein Link wird geöffnet oder gespeichert; Fundort ist die Mail-Kennung.
- **Speicher:** eigene Tabelle `recherche` in `daten/bewegungen.sqlite`, nur einfügen. `zuordnung`, `ohne_beleg`, `beleg_angaben`, Archiv und Merkliste bleiben unberührt; `zuordnung` bleibt die einzige Wahrheit über Paare. Gleiche Kandidatenmenge (Hash) wie beim letzten Mal: nicht neu fragen.
- **Fehler:** kein JSON, fehlendes Feld, Einschätzung außerhalb 0 bis 100, fremde Kandidatennummer, Zeitgrenze, Exit-Code, `claude` fehlt, Gmail-Abfrage scheitert: keine Zeile, der Lauf geht weiter, der nächste Lauf fragt erneut. Bericht und Protokoll nennen nur Art und Zahl.
- **Schalter:** `belege recherche`, Abschnitt `[recherche]` mit `aktiv` (ohne Abschnitt: aus), `modell`, `zeitgrenze`, `max_je_lauf`, `tage_nachlauf`, `schwelle_sicher`, `schwelle_mittel`. Der tägliche Lauf ruft die Recherche erst nach der Messung auf.

## Messverfahren (#175)

`belege recherche --messen [--anzahl N]` liest nur (`bewegungen.sqlite` mit `mode=ro`, keine Tabelle `recherche`, kein Zustand, keine Merkliste, kein Archiv) und läuft unabhängig von `[recherche] aktiv`.

- **Gruppe P:** bestätigte Paare (`regel IN zuordnung.BESTAETIGT`) mit genau einem Beleg, nur erledigte Ausgaben in EUR, neueste zuerst, höchstens N (Vorgabe 40). Jede Zahlung wird recherchiert, als hätte sie keinen Beleg. Getrennt gezählt: Regel-Paare (`nummer`, `eindeutig`) und von Hand (`manuell`, `nachgereicht`), dem ehrlichen Maß. Fund mit der wahren Prüfsumme = richtig, mit anderer = falsch; dazu nicht gefunden, Fehler und wie oft der wahre Beleg unter den Kandidaten war.
- **Namensbrücke ohne Leck:** je Paar aus allen bestätigten Paaren außer genau diesem.
- **Gruppe G (Gegenprobe):** dieselben Zahlungen ohne die wahre Prüfsumme und ohne jeden Kandidaten aus der Mail des wahren Belegs (Mail-Kennung aus dem Archiv-Index). Jeder Fund ist ein Fehlgriff; ohne verbleibenden Kandidaten kein Modellaufruf.
- **Regel-Spalte (Nulllinie ohne Modell):** auf denselben Mengen der Kandidat mit eindeutig höchstem Deckel über 0, Sicherheit = Deckel samt Kappung „zweiter nahe“.
- **Ausgabe:** nur Zahlen je Gruppe, je Sicherheitsband (0–9 … 90–100) und je feste Prüfung; Schwellen für Modell und Regel, Vergleich, Schlusszeile „Nichts geändert.“. Die Ausgabe am echten Bestand bleibt auf dem Server (ADR-0016); ins Issue kommt nur das Urteil in Worten.

## Schwellenregel (#175)

Je Weg (Modell, Regel) auf den Bandgrenzen 0, 10 … 90; Fehlgriff = falsch in P oder Fund in G; `MINDEST` = 10 richtige Funde.

- **`schwelle_sicher`:** niedrigste Bandgrenze ab 60, ab der kein Fehlgriff liegt und mindestens `MINDEST` richtige Funde. Der Boden 60 folgt aus den Deckeln (ohne Betragstreffer höchstens 39, mit nahem zweiten Kandidaten höchstens 59).
- **`schwelle_mittel`:** niedrigste Bandgrenze unter `schwelle_sicher` (ohne sie: unter 100) mit Präzision richtig / (richtig + Fehlgriffe) ab 90 % bei mindestens `MINDEST` richtigen Funden.
- Ist eine Bedingung nirgends erfüllt, bleibt die Schwelle leer.
- **Regeln vor Modell:** Hat die Regel ab ihrer Schwelle „sicher“ mindestens so viele richtige Funde wie das Modell (oder hat das Modell keine Schwelle), lautet der Vergleich „Regel gleich gut oder besser“; dann werden keine Schwellen eingetragen, und vor dem Einschalten (#178) folgt ein Issue zum Zuschnitt. Die Deckel-Startwerte bleiben in diesem Schritt unverändert.

## Alternative

Weiter alles von Hand suchen (Nulllinie): sicher, aber jede offene Zahlung kostet eine Suche. Claude mit eigenem Postfach-Werkzeug (Variante B): näher an „recherchiert selbst“, aber neuer Zugriff für das Modell, schwankende und kaum messbare Ergebnisse, höheres Risiko durch Prompt-Injektion; verworfen. Mittelwert aus Modell und Regeln statt Minimum: ließe das Modell über die Regeln heben; verworfen.

## Folgen

Für offene Ausgaben entstehen Vorschläge mit Sicherheit, Begründung und Fundort oder „nicht gefunden“ mit nächstem Schritt, ohne dass etwas zugeordnet, archiviert oder angezeigt wird. Vor dem Einschalten ist die Messung (#175) Pflicht; Anzeige und Zuordnen (#177), DATEV-Bestand als Quelle (#176), Ablehnen und Probezeit (#179) und Selbst-Ablegen (#180, eigene ADR) folgen als eigene Schritte. Auf dem Server muss `claude` angemeldet laufen; ist es nicht erreichbar, bleibt alles offen wie zuvor.

## Nachtrag 28.12.2026: Einschalten ohne Schwellen (#178)

- **Entscheidung von:** Betreiber (28.12.2026, „Ja, Belegsuche jetzt sofort einschalten.“), Vorschlag Tech Lead.
- **Kontext:** Die Messung braucht mindestens `MINDEST` richtige Funde. Bestätigte Paare entstehen vor allem durch
  Zuordnen von Hand; ohne eingeschaltete Recherche fehlen dafür die Vorschläge, die Messung wartete also auf Daten, die
  erst das Einschalten liefert.
- **Entscheidung:** Die Recherche darf ohne Schwellen eingeschaltet werden (`[recherche] aktiv = true`, täglicher Lauf
  nach `belege relevanz`), solange nichts selbst abgelegt oder zugeordnet wird. Ohne Schwellen ist jeder Fund „schwach“
  und erscheint in BuHa nur als Hinweis (#177). Die Messung bleibt Pflicht vor jeder Schwelle und vor dem Selbst-Ablegen
  (#180); offen in #197.
- **Alternative:** warten, bis genug Paare von Hand zugeordnet sind; verworfen, weil es Wochen dauern kann und die
  Hinweise genau diese Paare schneller entstehen lassen.

## Nachtrag 28.12.2026: Schwelle „sicher“ gesetzt (#197)

- **Entscheidung von:** Betreiber (28.12.2026, „ja, Knopf Zuordnen bei sicheren Funden“), Vorschlag Tech Lead.
- **Kontext:** Die Messung vom 28.12.2026 (mit den Zahlungen, deren Beleg im DATEV-Bestand liegt, als bekannte Paare)
  hatte genug richtige Funde für Schwellen. Das Modell lag vor der Regel allein; ab einer Schwelle im unteren Bereich der
  zulässigen Grenzen gab es weder falsche Funde noch Fehlgriffe in der Gegenprobe. Für „mittel“ ergab sich keine Schwelle.
  Die Werte stehen nicht im Repo (ADR-0016); das Messergebnis liegt auf dem Server.
- **Entscheidung:** `schwelle_sicher` steht seitdem in der `[recherche]`-Konfiguration des Servers, `schwelle_mittel`
  bleibt leer. Sichere Funde zeigt BuHa mit dem Knopf „Zuordnen“ (#177); Selbst-Ablegen (#180) bleibt aus.
- **Einschränkung:** Fast alle bekannten Paare der Messung stammen aus dem DATEV-Bestand, Paare aus dem Postfach sind
  weiter wenige. Vor dem Selbst-Ablegen (#180) folgt deshalb eine Nachmessung mit Postfach-Paaren; erst sie darf das
  Ablegen freigeben.
- **Stufe nachziehen:** Der Lauf stuft vorhandene Funde nach der aktuellen Schwelle neu ein (nur die Stufe, nie Fund,
  Sicherheit oder Zuordnung); sonst bliebe die Stufe der Funde von vor dem Setzen für immer „schwach“.
- **Alternative:** Schwelle der Regel allein statt des Modells; verworfen, das Modell lag in der Messung vorn.

## Nachtrag 28.12.2026: Betrag genau auch bei einem anderen Summenbetrag (#369)

- **Entscheidung von:** Tech Lead (Behebung, kein neues Verhalten in BuHa).
- **Kontext:** Eine Telefonrechnung nannte „Rechnungsbetrag“ und darunter einen höheren „Zu zahlenden Betrag“ (mit
  offenem Rest aus dem Vormonat). Das Auslesen nimmt als Brutto den größten Summenbetrag; abgebucht wurde aber der
  Rechnungsbetrag. Damit fehlte „Betrag exakt“, der Deckel ohne Betragstreffer (39) griff, und der eindeutig richtige
  Fund blieb „schwach“.
- **Entscheidung:** „Betrag exakt“ gilt in der Recherche auch, wenn der Zahlbetrag genau einem anderen Betrag hinter
  einem Summenwort des Belegs entspricht (Steuersummen ausgenommen, Euro wie bisher). Posten, Netto und Zeilen ohne
  Summenwort zählen nicht, ebenso Summenzeilen mit einem Zusatz, der sie zu Netto, Steuer, Rabatt oder Posten macht
  („Summe netto“, „Gesamt exkl. MwSt“, „Total 19 % MwSt“, „Summe Rabatt“, „Summe 5 Stück“); „inkl. MwSt“ und
  „brutto“ bleiben erlaubt. Die DATEV-Vorauswahl (welche Bestandsdateien überhaupt Kandidat werden) bleibt beim
  Brutto: Bestandsdateien tragen nur ihre Angaben, keinen Text; eine Datei mit passender Nummer oder passendem
  Aussteller wird weiter vorgeschlagen und dann wie jeder Kandidat mit allen Summenbeträgen geprüft. Das Auslesen selbst (Brutto im Archiv, Kontierung, Pflichtangaben) bleibt unverändert.
- **Alternative:** die Brutto-Wahl im Auslesen ändern (Rechnungsbetrag vor dem zu zahlenden Betrag); verworfen, weil
  sie Brutto, Kontierung und Zuordnung aller Belege mit mehreren Summen verschiebt. Kippen würde das, wenn das Archiv
  ohnehin den Rechnungsbetrag statt des Zahlbetrags führen soll.

## Nachtrag 29.12.2026: Selbst-Ablegen ohne eigene Postfach-Nachmessung (#180)

- **Entscheidung von:** Betreiber (29.12.2026, nicht auf ein Datum warten, Schwelle aus der Messung am Bestand).
- **Kontext:** Postfach-Paare bleiben zu wenige für eine eigene Nachmessung. Die Messung vom 29.12.2026 bestätigte die
  Schwelle „sicher“ vom 28.12. auf demselben Wert ohne falschen Fund und ohne Fehlgriff der Gegenprobe; alle richtigen
  Postfach-Funde ohne Fehlgriff.
- **Entscheidung:** Die geforderte Nachmessung mit Postfach-Paaren entfällt; das Selbst-Ablegen regelt
  [ADR-0046](0046-sichere-funde-selbst-ablegen.md).
