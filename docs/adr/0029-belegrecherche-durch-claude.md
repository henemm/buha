# ADR-0029: Belegrecherche durch Claude: Programm sammelt, Claude urteilt, Funde sind nur Vorschläge

- **Status:** gilt (Schritt 1; `[recherche] aktiv = false` bis zur Messung)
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

## Alternative

Weiter alles von Hand suchen (Nulllinie): sicher, aber jede offene Zahlung kostet eine Suche. Claude mit eigenem Postfach-Werkzeug (Variante B): näher an „recherchiert selbst“, aber neuer Zugriff für das Modell, schwankende und kaum messbare Ergebnisse, höheres Risiko durch Prompt-Injektion; verworfen. Mittelwert aus Modell und Regeln statt Minimum: ließe das Modell über die Regeln heben; verworfen.

## Folgen

Für offene Ausgaben entstehen Vorschläge mit Sicherheit, Begründung und Fundort oder „nicht gefunden“ mit nächstem Schritt, ohne dass etwas zugeordnet, archiviert oder angezeigt wird. Vor dem Einschalten ist die Messung (#175) Pflicht; Anzeige und Zuordnen (#177), DATEV-Bestand als Quelle (#176), Ablehnen und Probezeit (#179) und Selbst-Ablegen (#180, eigene ADR) folgen als eigene Schritte. Auf dem Server muss `claude` angemeldet laufen; ist es nicht erreichbar, bleibt alles offen wie zuvor.
