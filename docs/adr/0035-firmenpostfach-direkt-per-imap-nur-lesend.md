# ADR-0035: Firmenpostfach direkt per IMAP lesen, nur lesend

- **Status:** gilt (Schritt 1 #255 und Schritt 2 #260 gebaut; auf dem Server einzuschalten mit #260)
- **Datum:** 2026-12-27
- **Quelle:** Issue #255 (Epic #14, Anlass #246), Spec `docs/specs/fast/imap-firmenpostfach.md`
- **Entscheidung von:** Betreiber (Leitstand, 27.12.2026, Möglichkeit 1); Umsetzung Tech Lead

## Kontext

Der tägliche Lauf liest nur das Gmail-Postfach. Mails an die Firmenadresse auf dem eigenen Mailserver kommen dort nie
an, weil es keine Weiterleitung gibt; ihre Belege erreichen das Archiv nicht.

## Entscheidung

Ein eigener Befehl `belege imap` liest das Firmenpostfach direkt per IMAP über TLS mit geprüftem Zertifikat, im
täglichen Lauf direkt nach `belege gmail`. Er liest nur: Ordner werden mit `EXAMINE` geöffnet, Mails mit
`BODY.PEEK[]` geholt, nichts wird markiert, verschoben oder gelöscht. Gelesen werden nur die eingestellten Ordner
(Vorgabe `INBOX`), ab dem letzten erfolgreichen Lauf minus drei Tage. Je Mail gelten dieselben Regeln wie bei Gmail,
mit demselben Code (Erkennung, DATEV-Bestand, Weglass-Liste, Merkliste, Relevanzurteil); Mails ohne Anhang nur, wenn
ein Stichwort als ganzes Wort im Betreff oder Text steht. Belege tragen `quelle = "imap"` und die Kennung
`imap:<ordner>:<uidvalidity>:<uid>`. Das Passwort liegt nur in einer eigenen Datei mit Rechten 600, nie in
`config.toml` und nie in einer Ausgabe. Ohne Abschnitt `[imap]` ist der Befehl aus und endet mit 0.

## Alternative

- **Weiterleitung an das Gmail-Postfach:** verworfen. Belege lägen doppelt bei Google, die Weiterleitung kann
  unbemerkt ausfallen, und die Herkunft (Firmenpostfach) ginge im Archiv verloren.
- **Abruf über das Gmail-Konto (Gmail holt das Firmenpostfach per POP/IMAP):** verworfen. Google verändert dabei den
  Bestand im Firmenpostfach oder holt nur unregelmäßig ab, und der Lauf hinge an einer Einstellung, die außerhalb des
  Repos liegt und sich nicht testen lässt.

## Folgen

- Schritt 2 (#260): Archivieren und Ansehen von Firmenpostfach-Anhängen aus „Aufgaben“ und mit
  `belege entscheiden --nimm`, Zeichen „Mail“ in der Belegliste; erst dann wird der Zugang auf dem Server eingerichtet.
- Nachsuche und Recherche bleiben bei Gmail.
- Kippen würde die Entscheidung, wenn der Mailserver kein IMAP über TLS mehr anbietet, ein nur lesender Zugang nicht
  möglich ist oder alle Firmenmails ohnehin bei Gmail ankommen.

## Nachtrag #260: Aufgaben und Fehler im täglichen Lauf

Wo ein vorgemerkter Anhang erneut geholt wird (BuHa „Aufgaben“, `belege entscheiden --nimm`, `belege relevanz` und
`--messen`), entscheidet allein die Kennung über die Weiche `imap.hole_vorgemerkt`: `imap:` aus dem Firmenpostfach,
sonst Gmail. BuHa baut den Gmail-Dienst nur für Gmail-Kennungen und öffnet für `imap:`-Kennungen je Anfrage eine eigene
Verbindung; Fehler des Firmenpostfachs ergeben wie bei Gmail 503 `postfach`, eine fehlende Mail 410 `weg`.

Im täglichen Lauf ist `belege imap` eine zweite, unabhängige Quelle: scheitert er (Exit ungleich 0 oder Zeitgrenze),
laufen `finom`, `nachsuchen`, `zuordnen`, `kontieren`, `relevanz` und am Monatsersten `pruefen` trotzdem; am Ende gibt es
keinen Erfolgsstempel und Exit 1. Begründung: Zuordnung, Kontierung und Relevanz hängen nicht vom Firmenpostfach ab;
ein Ausfall des eigenen Mailservers soll nicht einen ganzen Tag Gmail- und Bankarbeit kosten, der Alarm über den
fehlenden Stempel bleibt. Ein Fehler von `belege gmail` hält den Lauf weiter sofort an (ADR-0026). Verworfen: alles
bleibt bei `set -e` (einfacher, aber ein Mailserver-Ausfall hielte dann auch Bank und Zuordnung an).

## Nachtrag #514: Archivierte und verschobene Mails

Anlass: Der Betreiber archiviert Mails mit Rechnungen gleich aus dem Posteingang (02.01.2027). Eine Mail wird gleich
behandelt, ob sie im Posteingang oder im Archivordner liegt.

- `[imap] ordner` nennt zusätzlich den Archivordner (`["INBOX", "Archive"]`). Die Vorgabe im Code bleibt `["INBOX"]`,
  weil der Name vom Mailprogramm abhängt. Der erste Ordner ist Pflicht; fehlt ein weiterer, wird der
  Rest gelesen und archiviert, der Lauf endet aber mit Exit 1, ohne Erfolgsstempel und ohne das Suchfenster
  vorzurücken: sonst fehlten archivierte Mails still. Papierkorb, Junk, Entwürfe und Gesendet bleiben außen vor.
- Es gilt das bestehende Zeitfenster; der alte Bestand des Archivordners wird nicht nachgelesen.
- Beim Verschieben ändert sich die Kennung, nicht der Inhalt. Doppeltes verhindert wie bisher die Prüfsumme. Ist ein
  vorgemerkter Anhang unter seiner Kennung nicht mehr da, sucht `imap.hole` ihn in den eingestellten Ordnern unter den
  Mails um den Eingangstag; der nächste Lauf übernimmt den neuen Ort in den offenen Eintrag (nur
  Einträge aus dem Firmenpostfach; Hochgeladenes und Gmail behalten ihren Ort).
- Gmail braucht nichts: Die Suche dort ist nicht auf den Posteingang beschränkt.

Alternative: die `Message-ID` merken und danach suchen. Verworfen, weil schon vorgemerkte Anhänge keine haben, sie fehlen
oder doppelt sein kann und die Prüfsumme am Ende ohnehin entscheidet. Kippen würde das, wenn der Mailserver das
Eingangsdatum beim Verschieben nicht erhält oder an einem Tag so viele Mails kommen, dass die Suche spürbar dauert.
