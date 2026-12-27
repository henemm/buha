# Mini-Spec: Firmenpostfach im täglichen Lauf lesen (#255, Schritt 1 von 2)

Teil von #14, Anlass #246. Leitstand hat am 27.12.2026 Möglichkeit 1 entschieden: das Firmenpostfach direkt per IMAP lesen, nur lesend, mit denselben Regeln wie das Gmail-Postfach. Alle Beispiele erfunden (`belege@example.com`, `mail.example.com`).

## Problem
Der tägliche Lauf liest nur das Gmail-Postfach. Mails an die Firmenadresse auf dem eigenen Mailserver kommen dort nie an (keine Weiterleitung), ihre Belege erreichen das Archiv nicht.

## Lösung
Neuer Befehl `belege imap`, im täglichen Lauf direkt nach `belege gmail`. Er meldet sich mit IMAP über TLS (Zertifikat geprüft) am Firmenpostfach an und liest nur: Ordner werden mit `EXAMINE` geöffnet (nur lesend), Mails mit `BODY.PEEK[]` geholt (setzt kein „gelesen“), nichts wird verschoben, markiert oder gelöscht. Gelesen werden nur die eingestellten Ordner (Vorgabe `INBOX`), Mails ab dem letzten erfolgreichen Lauf minus drei Tage (wie bei Gmail; erster Lauf ohne `--seit`: alle Mails der Ordner).

Je Mail gelten dieselben Regeln wie bei Gmail, mit demselben Code:
- **Mit Anhang:** jeder Anhang durchläuft Endungs- und Größenprüfung (`soll_aufnehmen`) und danach die Erkennung (`gmail._belege`) samt DATEV-Bestand, Weglass-Liste und Archiv-Abgleich.
- **Ohne Anhang:** nur wenn Betreff oder Text eines der Stichwörter als ganzes Wort enthält (Groß/Klein egal; Vorgabe wie Gmail: Rechnung, Invoice, Beleg, Quittung, Receipt, Gutschrift), wird die ganze Mail als `.eml` wie bei Gmail beurteilt (`erkennung.beurteile_mail`).
- Sichere Belege kommen ins Archiv mit `quelle = "imap"`, unklare in die Merkliste (Aufgaben) mit Relevanzurteil wie bei Gmail; Probelauf `--trocken` ändert nichts.

Kennung einer Mail: `imap:<ordner>:<uidvalidity>:<uid>`. Wird ein vorgemerkter Anhang später gebraucht (Relevanz nachbeurteilen), holt eine Weiche (`imap.hole_vorgemerkt`) ihn je nach Kennung aus Gmail oder aus dem Firmenpostfach, das erst beim ersten Bedarf verbunden wird; passt die Prüfsumme nicht oder gibt es die Mail (oder die UIDVALIDITY) nicht mehr: „nicht mehr im Postfach“.

Gemeinsam genutzt aus `gmail.py`, ohne Änderung des Gmail-Verhaltens: `Fund` bekommt das Feld `quelle` (Vorgabe `"gmail"`), `nimm_fund` schreibt `fund.quelle`; die Beurteilung je Mail ohne Anhang wird aus `_mails_ohne_anhang` herausgelöst; `startdatum`/`schliesst_an` nehmen den Schlüssel des Zeitstempels (`gmail_letzter_lauf` bzw. `imap_letzter_lauf`).

Konfiguration, neuer Abschnitt `[imap]` (ohne Abschnitt ist der Befehl aus, meldet das und endet mit 0): `host`, `port` (993), `benutzer`, `passwort_datei` (Datei mit nur dem Passwort, gitignored, nur für den Eigentümer lesbar), `ordner` (`["INBOX"]`), `stichwoerter` (Vorgabe siehe oben). Das Passwort steht nie in `config.toml`, nie in einer Ausgabe oder Fehlermeldung.

## Aufteilung (Tech Lead)
Die ganze Änderung berührt sieben Dateien App-Code und überschreitet damit die Grenze von 4–5 Dateien. Schnitt:
- **Schritt 1 (dieses Issue):** Abruf im täglichen Lauf, Archiv, Merkliste, Relevanz; `imap.py` (neu), `gmail.py`, `config.py`, `cli.py`, dazu `scripts/taeglicher-lauf.sh` und Doku. Auf dem Server noch nicht eingeschaltet.
- **Schritt 2 (#260 im Epic #14):** Archivieren und Ansehen von Firmenpostfach-Anhängen aus „Aufgaben“ in der Web-App und mit `belege entscheiden --nimm` (`vorlage.py`, `dienst.py`, `cli.py`), Zeichen „Mail“ für Belege mit `quelle = "imap"` in der Belegliste (`app.js`), dann Zugang auf dem Server einrichten und einschalten.
Eingeschaltet wird erst mit Schritt 2, damit in „Aufgaben“ nie ein Anhang steht, der sich nicht archivieren lässt.

## Acceptance Criteria
- **AC-1:** Given ein Firmenpostfach mit einer Mail samt PDF-Rechnung (Regeln erkennen sie als Beleg) / When `belege imap` läuft / Then liegt das PDF im Archiv mit `quelle = "imap"` und Kennung `imap:INBOX:<uidvalidity>:<uid>/<teil>`, der Lauf meldet „1 neu archiviert“.
- **AC-2:** Given dieselbe Mail ist schon archiviert oder ihre Prüfsumme steht im DATEV-Bestand oder in der Weglass-Liste / When `belege imap` erneut läuft / Then wird nichts doppelt oder neu archiviert (schon vorhanden, DATEV-Bestand ausgelassen, Weggelassenes bleibt weg).
- **AC-3:** Given eine Mail mit einem Anhang, den die Regeln nicht sicher einordnen / When `belege imap` läuft / Then steht er in der Merkliste als offen mit Kennung `imap:…`, Absender, Betreff, Datum, mit Relevanzurteil, wenn die Relevanzstufe an ist; ins Archiv kommt er nicht.
- **AC-4:** Given eine Mail ohne Anhang mit „Rechnung“ im Betreff und eine ohne Anhang ohne Stichwort / When `belege imap` läuft / Then wird nur die erste als ganze Mail (`.eml`, Teil `mail`) beurteilt, die zweite gar nicht; „Rechnungsnummer“ allein zählt nicht als Stichwort.
- **AC-5:** Given ein Firmenpostfach / When `belege imap` läuft / Then öffnet er jeden Ordner nur mit `EXAMINE`, holt nur mit `BODY.PEEK[]`, sendet nie `STORE`, `COPY`, `MOVE`, `EXPUNGE`, `DELETE` oder `SELECT`, und liest nur die eingestellten Ordner.
- **AC-6:** Given ein erster erfolgreicher Lauf am Tag X / When der nächste Lauf startet / Then sucht er Mails ab X minus drei Tage (`SINCE`), mit `--seit` ab dem angegebenen Tag; der Stempel `imap_letzter_lauf` wird nur nach vollständigem Lauf ohne `--trocken` gesetzt; mit `--trocken` ändern sich Archiv, Merkliste und Zustand nicht.
- **AC-7:** Given kein Abschnitt `[imap]` in `config.toml` / When `belege imap` läuft / Then meldet er „Firmenpostfach nicht eingerichtet“, verbindet sich nicht und endet mit 0; der tägliche Lauf läuft weiter.
- **AC-8:** Given das Postfach ist nicht erreichbar oder die Anmeldung scheitert / When `belege imap` läuft / Then endet er mit Fehlercode ungleich 0, nennt nur die Art des Fehlers (nie Passwort, nie Mailinhalte), speichert keinen neuen Stempel, und der tägliche Lauf setzt keinen Erfolgsstempel.
- **AC-9:** Given die Passwortdatei ist für andere als den Eigentümer lesbar oder fehlt / When `belege imap` läuft / Then bricht er vor der Anmeldung mit einer Meldung ohne Passwort ab und ändert nichts.
- **AC-10:** Given ein offener Firmenpostfach-Anhang ohne Relevanzmarke / When `belege relevanz` läuft / Then wird er über die Weiche aus dem Firmenpostfach geholt und beurteilt; gibt es die Mail nicht mehr, zählt er als „nicht mehr im Postfach“ und der Lauf bricht nicht ab; Gmail-Einträge laufen wie bisher.
- **AC-11:** Given bestehende Gmail-Läufe / When `belege gmail`, `nachsuchen`, `relevanz` laufen / Then ist ihr Verhalten unverändert (alle bisherigen Tests grün), archivierte Gmail-Belege tragen weiter `quelle = "gmail"`.

## Was darf sich nicht ändern
- Gmail-Abruf, Gmail-Kennungen und `quelle = "gmail"` im Archiv.
- Archiv nur ergänzen (GoBD), nie ändern oder löschen; keine Probeläufe gegen das echte Archiv.
- Keine neue Abhängigkeit (nur `imaplib`, `ssl`, `email` aus der Standardbibliothek).
- Zugangsdaten nie im Repo, nie in Ausgaben; nur erfundene Daten in Tests und Doku.

## Nicht dabei
Weiterleitung, Nachsuche (`belege nachsuchen`) und Recherche im Firmenpostfach (bleiben bei Gmail), andere Ordner als die eingestellten, Archivieren aus „Aufgaben“ (Schritt 2), Einschalten auf dem Server (Schritt 2).

## Betroffene Dateien
`src/belege/eingang/imap.py` (neu), `src/belege/eingang/gmail.py`, `src/belege/config.py`, `src/belege/cli.py`, `scripts/taeglicher-lauf.sh`, `config.example.toml`, `README.md`, `docs/einrichtung.md`, neue ADR in `docs/adr/`; Tests `tests/test_imap.py` (neu) mit einer Attrappe des IMAP-Servers, die jeden Befehl mitschreibt.

## Scope
Schritt 1 von 2: Abruf des Firmenpostfachs per IMAP im täglichen Lauf mit Archiv, Merkliste und Relevanz; App-Code in vier Dateien (`imap.py` neu, `gmail.py`, `config.py`, `cli.py`), geschätzt rund 200 Zeilen. Keine Änderung an Web-App, Archivinhalt oder Gmail-Verhalten.

## Test Plan
Neue Tests in `tests/test_imap.py` gegen eine Attrappe des IMAP-Servers (ohne Netz, ohne Browser), zuerst rot, dann grün; danach die betroffenen Testdateien zu Gmail, Merkliste, Relevanz, Lauf und Konfiguration sowie der ganze Testlauf ohne Browser (auf dem MacBook nur mit `--ignore` der vier Browser-Testdateien `test_oberflaeche.py`, `test_viewport.py`, `test_rueckweg.py`, `test_anmeldeseite.py`; Browser-Belege nur in der CI).

## Inline-Test (wird während Implementierung geschrieben)
- [ ] Test je AC-1 bis AC-10 in `tests/test_imap.py`, zuerst rot, dann grün (Attrappe zeichnet IMAP-Befehle auf; AC-5 prüft die Befehlsliste).
- [ ] AC-11: bisherige Tests zu Gmail, Merkliste, Relevanz und Lauf grün.
- [ ] Kein Browser-Test (Änderung ohne Oberfläche).

## Definition of Done
Neue und betroffene Tests grün, ganzer Testlauf ohne Browser grün, Doku und ADR geschrieben, Folge-Issue #260 für Schritt 2 im Epic #14 angelegt (erledigt 27.12.2026).
