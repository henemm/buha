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

## Nachtrag 28.12.2026: Kurzfassung offener Anhänge (#359)

- **Dieselbe Antwort, zwei Felder mehr:** `kurzfassung` (`an`, `wofuer`, `betrag`, `datum` als JJJJ-MM-TT, `nummer`; Unbekanntes `null`) und `vorschlag` (ein Satz, was zu tun ist). Fehlen sie oder sind sie ungültig, bleibt das Urteil gültig. Jedes Feld wird auf eine Zeile gefaltet, Links werden zu „[Link]“, höchstens 120 Zeichen (Satz 200), sonst entfällt es; ein Datum nur als gültiges ISO-Datum.
- **Gespeichert** am offenen Eintrag: `kurzfassung` (nur gefüllte Felder), `vorschlag`, `kurzfassung_am` (Marke „schon gefragt“, auch wenn die Antwort keine Felder hatte). Ein Fehler setzt nichts.
- **Einmal nachholen:** `belege relevanz` nimmt auch offene Einträge, die schon eine Marke `relevanz_geprueft` tragen (zurückgeholte, in BuHa gegebene), aber noch kein `kurzfassung_am`, und fragt sie genau einmal; Dateien holt die Weiche `vorlage.hole_datei`. Bei diesen Einträgen wirkt das Urteil nicht: „sicher_irrelevant“ lässt sie nicht weg. Obergrenze wie bisher `max_je_lauf` Aufrufe je Lauf (Vorgabe 40, beide Fälle zusammen), über das Abo; danach nie wieder je Eintrag. Damit gilt „Was eine Marke trägt, fragt kein Lauf wieder“ für das Urteil; für die Kurzfassung gibt es den einen Nachholaufruf.
- **Vorrang beim Anzeigen** (`vorlage.kurzfassung`): Betrag, Datum und Nummer aus den Regeln (`angaben`, ADR-0020) gehen vor, Claude füllt nur Lücken; „an“ von Claude, sonst der gelesene Aussteller. Ohne Antwort von Claude gibt es keine Kurzfassung, die Anzeige bleibt wie zuvor.
- **Ohne Modell geht es nicht, weil** „an wen“ und „wofür“ in den offenen Mails Fließtext ohne Beschriftung sind und der Satz eine Deutung der ganzen Mail ist. Nulllinie: die Angaben der Regeln allein.
