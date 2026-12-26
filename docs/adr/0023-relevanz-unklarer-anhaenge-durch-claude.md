# ADR-0023: Unklare Anhänge prüft Claude auf Relevanz, nur „sicher irrelevant“ wird weggelassen

- **Status:** gilt
- **Datum:** 2026-12-26
- **Quelle:** Issue #163, Spec `docs/specs/eingang/unklare-anhaenge-relevanz.md`; ergänzt ADR-0016, ADR-0020, ADR-0022
- **Entscheidung von:** Betreiber (Anforderung vom 26.12.2026), Umsetzung Tech Lead

## Kontext

Was die Erkennungsregeln als unklar einstufen, landet in der Merkliste „Offene Anhänge“ und muss von Hand weggelassen werden, auch wenn es offensichtlich kein Beleg ist (private Mail mit Foto, Grußmail). Die Regeln können das nicht besser: Ein privates Foto hat keinen Text mit Belegwörtern, sie sagen nur „Bild, Text nicht lesbar“. Ohne Modell bleiben alle unklaren Fälle offen (Nulllinie).

## Entscheidung

- **Regeln zuerst:** `erkennung.beurteile` und `beurteile_mail` entscheiden Beleg und Kein Beleg unverändert. Nur was danach unklar ist, geht an das Modell.
- **Aufruf:** `claude -p --output-format json --model <modell> --no-session-persistence --allowedTools Read --add-dir <Wegwerf-Ordner>` über das Abo, nie die Messages API mit eigenem Schlüssel (`ANTHROPIC_API_KEY` wird aus der Umgebung entfernt). Nur das Werkzeug Read, Arbeitsordner ist ein frisch angelegter, leerer Ordner, der nach dem Aufruf gelöscht wird. Zeitgrenze je Aufruf (Vorgabe 120 s).
- **Eingabe:** Absender, Betreff, Dateiname, Dateiart, Grund der Regeln; Mailtext oder PDF-Text gekürzt auf 4000 Zeichen; Bilder und Scans liegen im Wegwerf-Ordner und werden mit Read gelesen.
- **Antwort:** genau ein JSON-Objekt `{"urteil": "sicher_irrelevant" | "moeglich", "begruendung": "…"}`. Nur „sicher_irrelevant“ lässt den Anhang automatisch weg (`stand=weglassen`, `automatisch`, `modell_grund`, `entschieden_am`, `relevanz_geprueft`). Alles andere und jeder Fehler (Zeitgrenze, Exit-Code, Programm fehlt, nicht angemeldet, nicht lesbare Antwort) zählt als „moeglich“; ein Fehler setzt keine Marke, der nächste Lauf fragt erneut. Fehler brechen nie den Lauf ab.
- **Nie gelöscht, nie archiviert:** Automatisch Weggelassenes steht unter „Weggelassene“ mit „Automatisch weggelassen: <Begründung>“ (Web-App und Konnektor) und lässt sich zurückholen. Was eine Marke trägt, auch Zurückgeholtes, fragt kein Lauf wieder.
- **Läufe:** `belege gmail` legt neue unklare Funde vor; `belege relevanz` beurteilt offene Einträge ohne Marke nach (höchstens `max_je_lauf`, Vorgabe 40), `scripts/taeglicher-lauf.sh` ruft es nach `gmail` auf. Schalter `[relevanz] aktiv` (ohne Abschnitt: an), dazu `modell`, `zeitgrenze`, `max_je_lauf`.
- **Datenschutz:** Der Inhalt des Anhangs geht zur Beurteilung an Claude (Abo), ausdrücklich gewünscht, anders als beim Auslesen von Zahlen (ADR-0020). Protokoll, Fehlertexte und Berichte nennen nie Absender, Dateinamen oder Inhalte, nur Art und Zahl.
- **Messung vor dem Einschalten:** `belege relevanz --messen` ändert nichts und gibt nur Zählungen aus: (a) archivierte Belege aus dem Postfach (bekannt relevant), (b) vom Menschen weggelassene Anhänge (bekannt irrelevant). Ist in Gruppe (a) auch nur einer „weggelassen“, bleibt `aktiv = false`.

## Alternative

Weiter alles von Hand weglassen (Nulllinie): sicher, aber jede Grußmail kostet einen Handgriff. Schärfere Regeln: helfen bei Bildern ohne Text nicht. Messages API mit eigenem Schlüssel: zusätzliche Kosten und ein weiteres Geheimnis, ausgeschlossen.

## Folgen

Offensichtlich Privates verschwindet ohne Handgriff aus „Offene Anhänge“, bleibt aber unter „Weggelassene“ sichtbar und zurückholbar. Auf dem Server muss `claude` angemeldet laufen; ist es nicht erreichbar, bleibt alles offen wie zuvor. Die Archivregeln (GoBD) sind nicht berührt: Das Modell archiviert und löscht nichts.
