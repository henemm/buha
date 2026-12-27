# ADR-0035: Firmenpostfach direkt per IMAP lesen, nur lesend

- **Status:** gilt (Schritt 1 gebaut, auf dem Server erst mit Schritt 2 #260 eingeschaltet)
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
