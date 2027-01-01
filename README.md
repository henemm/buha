# henemm-buchfuhrung

Belegerfassung und GoBD-konformes Archiv der HENEMM GmbH. Ziel: Belege automatisch
einsammeln, unveränderbar archivieren, mit den Banktransaktionen abgleichen, vorkontieren
und einmal im Quartal als DATEV-Paket (Buchungsstapel + Belege) an den Steuerberater geben.

## Stand

| Phase | Inhalt | Status |
|---|---|---|
| 0 | Testexport für den Steuerberater: Buchungsstapel (EXTF) + Beleg-ZIP | **fertig**, Import beim StB noch nicht getestet |
| 1 | Eingang (Gmail, Ordner, Dateien), unveränderbares Archiv, Herkunftsnachweis, Prüfung | **fertig** |
| 2 | Auslesen (E-Rechnung/Text, Befehl `belege auslesen`), Prüfung § 14 UStG, Abgleich mit Finom-Transaktionen | Auslesen und Prüfung **fertig** (#20), Abgleich offen |
| 3 | Kontierungsregeln (aus dem eigenen DATEV-Export), Buchungsstapel EXTF, Saldenabstimmung | Buchungsvorschläge und Prüfung **fertig** (#21, #22), Quartalspaket aus den Buchungen **fertig** (#23), Übergabe festhalten und Nachlieferung **fertig** (#108), Übersicht je Quartal in BuHa **fertig** (#109), Knopf und Download in BuHa **fertig** (#110), Belege in USD mit Euro-Betrag der Zahlung im Paket **fertig** (#145), Hinweistext beim Prüfen, Auslieferung 1 (Regel, Speicher, Dienst) **fertig** (#15; Feld in der Prüfansicht offen), Saldenabstimmung offen |
| 4 | Beleg-ZIP (DATEV XML-Schnittstelle online), USt-VA-Vorschau, MCP-Server | offen |

Architektur: [docs/architektur.md](docs/architektur.md) ·
Einrichtung: [docs/einrichtung.md](docs/einrichtung.md) ·
Verfahrensdokumentation: [docs/verfahrensdokumentation.md](docs/verfahrensdokumentation.md) ·
Abrufwege je Anbieter: [docs/abrufwege.md](docs/abrufwege.md)

## Schnellstart (lokal, ohne Google)

```bash
python3 -m venv .venv
.venv/bin/pip install -e '.[google,dev]'
cp config.example.toml config.toml      # archiv.typ = "lokal"
.venv/bin/belege format rechnung.pdf    # prüft, ob ein PDF eine echte E-Rechnung ist
.venv/bin/belege ordner ~/Downloads/belege
.venv/bin/belege liste
.venv/bin/belege pruefen
```

Für den Betrieb mit Gmail und Google Cloud Storage siehe [docs/einrichtung.md](docs/einrichtung.md).

## Befehle

| Befehl | Was er tut |
|---|---|
| `belege gmail [--seit JJJJ-MM-TT \| --rueckwirkend] [--trocken]` | holt Anhänge aller Mails, die zur Gmail-Suche passen (nur lesend); verweist eine Rechnungsmail ohne Anhang nur auf einen Rechnungslink, lädt er die Datei dahinter einmal lesend (nur `https`, nur öffentliche Adressen, 20 Sekunden, 20 MB) und archiviert Datei und Mail, wenn die Erkennung eine Rechnung findet, sonst bleibt die Mail mit Grund offen (#235, ADR-0034); `--rueckwirkend` sucht noch einmal ab dem Tag vor `[zuordnung] ab` ([wann](docs/einrichtung.md#6-täglicher-lauf)) |
| `belege imap [--seit JJJJ-MM-TT] [--trocken]` | liest das Firmenpostfach per IMAP, nur lesend (EXAMINE, BODY.PEEK[]; nichts wird markiert, verschoben oder gelöscht), nur die Ordner aus `[imap] ordner`, seit dem letzten Lauf minus drei Tage; je Mail dieselben Regeln wie bei `belege gmail`, Mails ohne Anhang nur mit einem Stichwort aus `[imap] stichwoerter` als ganzes Wort, eine Rechnung hinter einem Link lädt er wie `belege gmail` mit (#277); Belege tragen `quelle = "imap"`; unklare Anhänge erscheinen in der Web-App unter „Aufgaben“ (ansehen, archivieren, weglassen; #260). Ohne `[imap]` meldet er „Firmenpostfach nicht eingerichtet“ und endet mit 0; `--trocken` ändert nichts ([Einrichtung](docs/einrichtung.md#7-firmenpostfach-imap), ADR-0034, #255) |
| `belege link-nachladen [--trocken]` | einmalig für Mails mit Rechnungslink, die vor #249 nur als Mail archiviert wurden: lädt die Rechnung hinter dem Link mit denselben Regeln wie `belege gmail`, legt sie zusätzlich ins Archiv (`quell_id <mail_id>/link`) und hängt sie an dieselbe Zahlung wie die Mail (gleicher Betrag, gleiche Regel); nur ergänzen, nichts wird ersetzt. Je Mail eine Zeile mit Ergebnis, am Ende die Summen; ein zweiter Lauf meldet „schon vollständig“. `--trocken` lädt nur und zeigt das Vorhaben (#278) |
| `belege nachsuchen [--trocken]` | sucht je offener Zahlung ab `[zuordnung] ab` gezielt bei den Absendern, von denen die Belege ihrer Gegenpartei bisher kamen (abgeleitet aus den gespeicherten Paaren; eine Adresse mehrerer Gegenparteien zählt nicht, Zahlungsdienste und leere Gegenparteien werden nicht gesucht), im Zeitfenster 61 Tage vor bis 8 Tage nach dem Zahltag, ohne Label-Filter; Funde laufen durch dieselben Regeln wie bei `belege gmail` (Beleg ins Archiv, Unklares zu den offenen Anhängen, Weggelassenes bleibt weggelassen). Bis 8 Tage nach dem Zahltag wird täglich erneut gesucht, danach nur noch mit neu hinzugekommenen Adressen (Zustand `nachsuche` in `zustand.json`). Ohne `[zuordnung] ab` endet er mit einem Hinweis; `--trocken` zählt nur. Ausgabe nur Zahlen (ADR-0026, #159). Die Adressen sieht und ändert man in der Web-App bei jeder offenen Zahlung im Kasten „Woher kommt der Beleg?“ (hinzufügen, entfernen; gilt für die ganze Gegenpartei, gespeichert in der Tabelle `belegquelle`; #158, ADR-0028) |
| `belege relevanz [--messen]` | lässt Claude (`claude -p`, Abo) offene Anhänge ohne Marke auf Relevanz für die Buchhaltung prüfen (höchstens `[relevanz] max_je_lauf` je Lauf); nur bei „sicher keine Relevanz“ wird der Anhang weggelassen (mit Begründung, zurückholbar), im Zweifel und bei jedem Fehler bleibt er offen; derselbe Schritt läuft in `belege gmail` für neue unklare Funde; `--messen` ändert nichts und gibt nur Zählungen aus (ADR-0023, #163) |
| `belege recherche [--ohne-browser]` | sucht für offene Ausgaben ohne Beleg (ab `[zuordnung] ab`, mindestens `[recherche] tage_nachlauf` Tage alt, höchstens `[recherche] max_je_lauf` je Lauf, neueste zuerst) Kandidaten-Mails in Gmail und lässt Claude (`claude -p`, Abo, nur Werkzeug Read) die passende wählen; Funde und „nicht gefunden“ (mit nächstem Schritt) landen nur als Vorschläge in der Tabelle `recherche`, Zuordnung und Archiv bleiben unverändert; Sicherheit = Minimum aus Einschätzung des Modells und Deckel der festen Prüfungen, Stufen erst mit `schwelle_sicher`/`schwelle_mittel` nach der Messung (#175); Schalter `[recherche] aktiv`, standardmäßig aus; der tägliche Lauf ruft den Befehl nach `belege relevanz` auf (#178); Ausgabe nur Zahlen (ADR-0029, #173). Auch der Rest des DATEV-Bestands (`[erkennung] bestand`) liefert Kandidaten; ein Fund ist nur der Vorschlag „Beleg liegt bei DATEV“, nichts kommt ins Archiv (ADR-0030, #176). Die Funde zeigt die Web-App im Kasten „Passt einer dieser Belege?“ der offenen Zahlung (nur bei `aktiv = true`): „sicher“ ganz oben mit Marke, „mittel“ als Vorschlag mit Sicherheit und Begründung, jeweils mit „Zuordnen“ (auch für Funde, die nur im Postfach liegen; BuHa holt die Datei beim Zuordnen aus Gmail und legt sie unverändert ab); „schwach“ und „nicht gefunden“ erscheinen nur als Hinweis mit nächstem Schritt (#177); ein sicherer oder mittlerer DATEV-Fund steht mit Fundort „Beleg liegt bei DATEV“ im selben Kasten, „Ansehen“ zeigt die Bestandsdatei, „Zuordnen“ bestätigt nur: eine Zeile in `datev_deckung` (Regel `manuell`), nichts kommt ins Archiv oder in `zuordnung` (ADR-0030, #198) |
| `belege recherche --ablehnungen [--seit JJJJ-MM-TT]` | zählt je Stufe („sicher“, „mittel“), wie viele Funde der Recherche abgelehnt wurden und wie viele Paare (Zahlung, Beleg) vorgeschlagen waren; nur lesend, nur Zahlen, läuft auch bei `[recherche] aktiv = false`. Abgelehnt wird in der Web-App mit „Ablehnen“ neben „Zuordnen“ (nur „sicher“ und „mittel“); der Fund kommt nicht wieder, solange sich die Kandidaten der Zahlung nicht ändern (Tabelle `ablehnung`, nur einfügen; Grundlage der Probezeit, #179) |
| `belege recherche --messen [--anzahl N]` | misst die Recherche an den N neuesten bestätigten Ausgaben-Paaren mit genau einem Beleg (Vorgabe 40) und in einer Gegenprobe ohne den wahren Beleg und seine Mail, daneben die Regel allein (höchster Deckel); gibt je Gruppe, Sicherheitsband und Prüfung nur Zahlen aus, dazu vorgeschlagene Schwellen `sicher`/`mittel` für Modell und Regel und den Vergleich; ändert nichts und läuft auch bei `[recherche] aktiv = false` (ADR-0029, #175) |
| `belege entscheiden [--nimm …] [--weglassen …]` | Notweg zu BuHa „Aufgaben“: offene Anhänge auflisten, archivieren oder weglassen; eine Mail mit Rechnungslink kommt nur mit der Rechnung aus dem Link ins Archiv (#249, ADR-0037) |
| `belege ordner PFAD` / `belege datei DATEI…` | archiviert Scans, Portal-Downloads, Finom-Exporte |
| `belege format DATEI…` | erkennt ZUGFeRD/Factur-X/XRechnung und das Profil; archiviert nichts |
| `belege auslesen DATEI…` | liest Betrag, Datum, Aussteller, Rechnungsnummer und Umsatzsteuer aus und nennt fehlende Pflichtangaben (§ 14 UStG); je Datei eine JSON-Zeile, archiviert nichts |
| `belege vorschlagen --kontoblatt KB.csv DATEI…` | schlägt je Beleg Personenkonto, Gegenkonto und Steuerschlüssel vor, gelernt aus den Buchungen im DATEV-Kontoblatt, und sagt, ob der Vorschlag sicher ist (sonst mit Gründen); je Datei eine JSON-Zeile, archiviert und schreibt nichts |
| `python werkzeuge/kontierung_messen.py KONTOBLATT.csv BELEGE.zip [--details]` | misst die Buchungsvorschläge gegen das Kontoblatt (ohne Selbsttreffer); gibt nur Zahlen aus, `--details` nur fürs Terminal |
| `python werkzeuge/auslesen_messen.py KONTOBLATT.csv BELEGE.zip [--details]` | misst die Ausleseregeln gegen ein DATEV-Kontoblatt; gibt nur Zahlen aus, `--details` nur fürs Terminal |
| `belege abruf` | der häufige Abruf (alle 10 Minuten, [ADR-0054](docs/adr/0054-haeufiger-abruf.md)): Bank, Firmenpostfach und Gmail, bei Neuem zuordnen und kontieren; Claude nur für neu dazugekommene unklare Anhänge; ohne Neues nach Sekunden fertig; scheitert eine Quelle, laufen die anderen weiter (Exit-Code 1); 5: die Bank pausiert wegen zu vieler Anfragen |
| `belege finom` | holt die Kontobewegungen von Finom (nur lesend) nach `daten/bewegungen.sqlite`; Exit-Code 5: zu viele Anfragen, 4: Zugang fehlt oder abgelaufen, neu verbinden unter `<BUHA_BASIS>/api/finom/verbinden` (siehe [docs/betrieb.md](docs/betrieb.md#finom-verbinden)) |
| `belege zuordnen` | ordnet erledigte Zahlungen aus `daten/bewegungen.sqlite` eindeutig passenden Belegen des Archivs zu: 1:1, dann Sammelzahlungen (eine Zahlung für mehrere Belege desselben Ausstellers) und Teilzahlungen (mehrere Zahlungen für einen Beleg mit Rechnungsnummer im Verwendungszweck), nur EUR-Belege (Archiv und Index nur lesend; Regeln: [docs/architektur.md](docs/architektur.md#zuordnung-zahlung--beleg-19)). Passt danach zu einer offenen Zahlung ohne Namen oder Rechnungsnummer genau ein Beleg gleichen Betrags, 0 bis 3 Tage vor dem Zahltag ausgestellt, und gibt es in einem weiten Zeitraum (60 Tage danach bis 365 Tage davor) keinen zweiten Beleg und keine zweite Zahlung dieses Betrags, wird sie ihm zugeordnet (Regel „eindeutig“, #168); solche Paare lehren auch die Namensbrücke. Ist `[erkennung] bestand` gesetzt, decken danach Dateien im DATEV-Bestand die noch offenen Zahlungen nach denselben 1:1-Regeln (Tabelle `datev_deckung`, nichts kommt ins Archiv, Bestand nur lesend, #156); die Aufgabenliste zeigt sie als „n weitere liegen bei DATEV“, und die Übergabe zählt sie nicht als offen. Liegt ein schon zugeordneter Beleg bytegleich im DATEV-Bestand und passt er zur Zahlung, gilt sie ebenso als erledigt und wird nicht gebucht (#499, [ADR-0030](docs/adr/0030-datev-bestand-als-kandidatenquelle.md)). Ausgabe nur Zahlen, Exit-Code 1: Archiv liefert ein Dokument nicht oder der Bestandsordner ist nicht lesbar |
| `python werkzeuge/hinweis_messen.py KONTOBLATT.csv` | misst die Hinweisregel (#15) gegen ein DATEV-Kontoblatt: Buchungstext je Rechnungszeile als Hinweis, gedeutet ohne Selbsttreffer; gibt nur Zahlen aus (richtig, falsch, keine Deutung, Quote) |
| `python werkzeuge/gesamt_messen.py` | Gesamtprüfung (#51): alle Schritte vom Auslesen bis zum Quartalspaket mit einem Aufruf gegen die Buchungen des Steuerbüros; Bildschirm nur Urteile, Bericht mit Zahlen nach `~/messungen` (Einzelheiten: [docs/architektur.md](docs/architektur.md#gesamtprüfung-am-datev-bestand-51)) |
| `belege kontieren` | speichert für jede Rechnung und Gutschrift ab `[zuordnung] ab` einen Buchungsvorschlag (Lieferant, Konto, Steuer) mit Sicherheitsstufe in `daten/buchungen.sqlite`, gelernt aus `[kontierung] kontoblatt` (Regeln: [docs/architektur.md](docs/architektur.md#buchungsvorschläge-96)); Lieferanten werden sicher erkannt: die eigene Anschrift (`[erkennung] anschrift`) zählt nie als Lieferant, und eine gespeicherte Entscheidung gilt für weitere Belege derselben Aussteller-Schreibweise; Belege, die schon bytegleich bei DATEV liegen, bekommen keinen (#499); Archiv, Index und `bewegungen.sqlite` nur lesend; Ausgabe nur Zahlen; ohne `[kontierung]` geschieht nichts, Exit-Code 1 (ohne etwas zu speichern): Kontoblatt fehlt, ist leer oder kaputt (nur Kopfzeile, 0 Byte, ohne Kopfzeile) oder Archiv liefert ein Dokument nicht |
| `belege mailfassungen` | legt zu jedem Mail-Beleg (`.eml`) die PDF-Fassung ab, die noch fehlt (`fassungen/<sha256>.pdf`, nur ergänzend); BuHa zeigt Mails als diese PDF, das Paket ans Steuerbüro enthält sie statt der Mail (#357, [ADR-0022](docs/adr/0022-rechnung-im-mailtext.md)) |
| `belege liste [--monat 2027-01]` | zeigt archivierte Dokumente |
| `belege pruefen` | prüft jedes Dokument gegen seinen Hash und zeigt den Schutz des Archivs |
| `belege index` | baut den lokalen Index aus dem Archiv neu auf |
| `belege datev-uebergabe --quartal 2026-4` | Übergabe ans Steuerbüro (#23, #108; Weg ohne BuHa, dieselbe Übergabe wie der Knopf in BuHa, #110): Paket aus den gebuchten Rechnungen des Quartals (nach Belegdatum; geprüfte Buchungen und sichere Vorschläge): EXTF-Buchungsstapel, Beleg-ZIPs Eingang/Ausgang, `Zahlungen_ohne_Beleg.csv` (Zahlungen mit „Kein Beleg nötig“ und Grund), Anleitung, Prüfsummen und Ordner `ohne_Beleglink`. Eingangsrechnung: Aufwand an Kreditor, Ausgangsrechnung: Debitor an Erlös. Die Übergabe wird in `daten/uebergaben.sqlite` unveränderbar festgehalten, das Paket liegt in `daten/uebergaben/2026-Q4_1/`. Jede weitere Übergabe desselben Quartals ist eine Nachlieferung (`2026-Q4_2/` …) mit nur dem, was noch nie übergeben wurde; ohne Neues Ausgang 1 und keine Übergabe. Belege mit mehreren Steuersätzen (z. B. 7 % und 19 %) werden aufgeteilt (#98): je Steuersatz eine Buchungszeile mit eigenem Betrag und Steuerschlüssel, sofern Netto und Steuer je Satz sicher erkannt sind und zum Brutto passen. Offenes (unsicher, mehrere Steuersätze ohne sicher erkannte Teile, ohne Datum oder Betrag, Gutschriften, unbekannte Art) bleibt draußen und wird gezählt; Zahlungsbuchungen sind nicht enthalten. Archiv und Datenbanken nur lesend, siehe [docs/architektur.md](docs/architektur.md#übergabe-festhalten-und-nachlieferung-108) |
| `belege datev-uebergabe --quartal 2026-4 -o ORDNER` | Probe: dieselbe Auswahl (nur noch nicht Übergebenes) in einen neuen Ordner, Anleitung mit „PROBE – nicht an das Steuerbüro geben“; nichts wird festgehalten |
| `belege datev-export LISTE.toml -o ORDNER` | Buchungsstapel + Beleg-ZIP + Anleitung für den Steuerberater, siehe [docs/datev-export.md](docs/datev-export.md) |
| `belege dienst [--port N]` | startet die Web-App „BuHa“ auf `127.0.0.1` (Vorgabe-Port 8437); braucht `pip install -e '.[web]'`. Sie ist installierbar (Beschreibung `/manifest.webmanifest`), startet ihr Gerüst ohne Netz (Helfer `/sw.js`) und meldet neue Fassungen; auf dem Handy erklärt eine Karte nach der Anmeldung einmal je Gerät, wie sie auf den Startbildschirm kommt (#285, [ADR-0038](docs/adr/0038-hilfe-zum-installieren.md)). Unter „Aufgaben“ entscheidet man über offene Anhänge (ansehen, archivieren, weglassen) und sieht Zahlungen ohne Beleg (ab `[zuordnung] ab` in `config.toml`, mindestens 7 Tage alt; „Kein Beleg nötig“ mit Grund, rückgängig machbar, auf Wunsch als Regel „immer bei dieser Gegenpartei“, die in der Liste unter „Regeln“ aufgehoben werden kann und bei bekannter IBAN am Gegenkonto hängt, also unabhängig von der Schreibweise des Namens gilt: #155, #248, ADR-0027); Zahlungen an und Erstattungen von Finanzbehörden gelten von selbst als „Kein Beleg nötig“, die Regel steht unter „Regeln“ und lässt sich aus- und einschalten (#203, ADR-0031) und kann zu einer Zahlung ohne Beleg einen Beleg nachreichen (#85: PDF, Foto oder E-Rechnung, bis 20 MB; „Beleg ablegen“ archiviert die Datei unverändert und ordnet sie der Zahlung zu, in „Belege“ steht die Herkunft „In BuHa nachgereicht“; ADR-0014); gibt es zu einer Ausgabe keine Rechnung, erstellt BuHa auf ausdrückliche Forderung im Hinweis einen Eigenbeleg ohne Vorsteuerabzug und archiviert ihn (#361, [ADR-0040](docs/adr/0040-eigenbeleg-aus-dem-hinweis.md)); liegt der Beleg schon im System (offener Anhang, Mail ohne Anhang oder archivierter, noch nicht zugeordneter Beleg), schlägt BuHa bis zu drei passende vor (nach Betrag, Rechnungsnummer und Name, ohne Modell) und ordnet den gewählten mit einem Klick zu (#167: ein offener Anhang kommt dabei unverändert ins Archiv, Regel „manuell“; ADR-0025); fehlt der passende Beleg unter den Vorschlägen, durchsucht das Feld „Andere Anhänge, Mails und Belege durchsuchen“ unter den Vorschlägen alle übrigen Kandidaten nach Absender, Betreff, Dateiname, Rechnungsnummer oder Betrag (#170: nur was BuHa schon hat, nichts wird geschrieben, höchstens 10 Treffer, Zuordnen wie bei den Vorschlägen) und prüft unsichere Buchungsvorschläge (#22: Beleg links, Vorschlag mit Sicherheitsstufe rechts, „Stimmt so“ oder ändern; Änderungen gelten für alle Belege des Lieferanten, jede Entscheidung auch für weitere Belege derselben Aussteller-Schreibweise, nach `belege kontieren`), unter „Belege“ sieht man das Archiv, unter „Übergabe“ je Quartal (Reiter), was das nächste Paket ans Steuerbüro enthielte („Kommt ins Paket“) und was noch offen ist („Noch offen“, mit Sprung zur Aufgabenliste; #109); der Knopf „Paket erzeugen und herunterladen“ hält eine Übergabe fest und lädt das Paket als ZIP herunter, „Bisherige Übergaben“ listet alle zum erneuten Herunterladen (#110; gesperrt, solange Berater- oder Mandantennummer fehlen). Daten gibt sie nur nach Anmeldung per Code heraus (Einstellungen über `BUHA_*`, siehe unten), siehe [docs/architektur.md](docs/architektur.md) |
| `belege claude-widerrufen` | Notweg (#16): beendet alle Zugänge von Claude (widerruft alle Tokens, löscht offene Codes); die Anmeldung der Web-App bleibt; liest `BUHA_*` wie `belege dienst`, siehe [docs/betrieb.md](docs/betrieb.md) |
| `python werkzeuge/symbole.py` | erzeugt die Symbole der installierten App (`src/belege/web/symbol-*.png`) aus `symbol.svg`; braucht Playwright aus der Gruppe `dev` |

### Anmeldung in der Web-App (`belege dienst`)

Ohne Anmeldung gibt der Dienst keine Daten heraus. Nur die hinterlegte Adresse bekommt einen sechsstelligen Code per
Mail (im Betrieb über den eigenen Mailserver, siehe [docs/betrieb.md](docs/betrieb.md)); wer ihn eingibt, ist als Gerät angemeldet und bleibt es 365 Tage (bei Nutzung verlängert).
Die Sitzungen liegen in `<BUHA_DATEN>/anmeldung.sqlite` (Code und Token nur als SHA-256). Einstellungen über die Umgebung:

| Variable | Bedeutung | Vorgabe |
|---|---|---|
| `BUHA_ADRESSE` | die eine Mail-Adresse, die einen Code bekommt | keine: dann bekommt niemand einen Code |
| `BUHA_BASIS` | Adresse der App im Browser (Schema, Host, Port, ohne Pfad); `https://…` oder `http://` nur mit `127.0.0.1`/`localhost`. Schema und Host werden kleingeschrieben, ein Schrägstrich am Ende wird entfernt (zwei sind ein Fehler), ein Port muss 1 bis 65535 sein. Im Betrieb `https://buha.example.com` | `http://127.0.0.1:<port>` |
| `BUHA_DATEN` | Ordner der Datenbank `anmeldung.sqlite`; im Betrieb `~/henemm-buchfuhrung/daten/anmeldung` | `~/.local/share/buha` |
| `BUHA_SMTP_HOST`, `BUHA_SMTP_PORT`, `BUHA_SMTP_USER`, `BUHA_SMTP_PASS` | Mailversand; `BUHA_SMTP_PORT` muss eine ganze Zahl von 1 bis 65535 sein | `smtp.resend.com`, `587`, `resend`, kein Kennwort |
| `BUHA_ABSENDER` | Absender der Mail | `BuHa <buha@henemm.com>` |
| `BUHA_MAIL_DATEI` | Mails als JSON-Zeilen in diese Datei statt Versand; nur für Tests und lokales Ausprobieren, im Betrieb nie setzen (der Code steht dort lesbar), außer in der Abnahme-Instanz (nur 127.0.0.1, erfundene Adresse, siehe [docs/betrieb.md](docs/betrieb.md#abnahme-instanz)) | nicht gesetzt |
| `BUHA_NUR_LESEN` | `1`: nur lesend (Abnahme-Instanz, #62); Archivieren, Weglassen, Zurückholen, „Kein Beleg nötig“, Beleg nachreichen und das Entscheiden von Buchungen antworten mit 403 `{"fehler": "nur-lesen"}`. Erlaubt sind nur `1` und leer | nicht gesetzt (alles erlaubt) |

Betrieb auf dem Server (Dienst, nginx, Zertifikat, nächtliche Sicherung, Wiederherstellung, Ausfallwarnung, Auslieferung neuer Stände nach grünen Tests von selbst, #51):
[docs/betrieb.md](docs/betrieb.md).

Eine ungültige `BUHA_BASIS`, `BUHA_SMTP_PORT` oder `BUHA_NUR_LESEN` meldet `belege dienst` auf stderr und endet mit 2.

Die Ansicht „Belege“ zeigt die archivierten Belege aus dem lokalen Index (nach Monat, mit Suche) und öffnet jedes
Original unverändert in einem neuen Fenster; das Archiv wird dabei nur gelesen. Die Ansicht „Aufgaben“ hat ein Suchfeld
(Taste `/`, auf dem Gerät, ohne Serveraufruf; Wörter müssen alle passen, ein Betrag muss genau gleich sein, #251). Unter `POST /mcp` liegt der Konnektor für
die Claude-App (MCP; lesend: `offene_anhaenge`, `belege_monat`, `beleg_lesen`, `weggelassene_anhaenge`; nach dem Ja des Nutzers:
`anhang_archivieren`, `anhang_weglassen`, `anhang_zurueckholen` über denselben Weg wie die Knöpfe, #17, ADR-0010; Buchungen
prüfen, #97: lesend `offene_buchungen`, `buchungsauswahl`, nach dem Ja des Nutzers `buchung_entscheiden` wie „Stimmt so“ und
„Ändern“ in der Prüfansicht, #378: `buchung_stimmt_nicht` und `buchung_stimmt_nicht_zurueck` wie „Stimmt nicht“ und „Rückgängig“; Kontobewegungen suchen, #511: lesend `kontobewegungen_suchen`; Löschen gibt es nicht), nur mit Zugangsschlüssel (OAuth 2.1 mit PKCE, #16: `/register`, `/token` und die
Metadaten unter `/.well-known/…`; #66: Zustimmungsseite `/authorize`, nach der Anmeldung in der Web-App „Erlauben“ oder „Abbrechen“; #284: das Fenster „Claude“ in der Web-App listet die Verbindungen, trennt einzelne und zeigt die Adresse zum Einrichten), siehe [docs/architektur.md](docs/architektur.md#konnektor-für-die-claude-app-15). Den Archivzugang liest der Dienst aus
`BUHA_KONFIG`:

| Variable | Bedeutung | Vorgabe |
|---|---|---|
| `BUHA_KONFIG` | Pfad zur `config.toml` mit Archiv und Index. Fehlt die Datei, läuft der Dienst ohne Belege (die Ansicht meldet „Das Archiv ist gerade nicht erreichbar.“); eine fehlerhafte Datei meldet `belege dienst` auf stderr und endet mit 2 | `config.toml` im aktuellen Ordner |

## Grundsätze

- **Originale bleiben Originale.** Jede Datei wird Byte für Byte unter ihrem SHA-256-Hash abgelegt,
  nie verändert, nie gelöscht. Doppelt eingehende Dateien werden erkannt und nur einmal abgelegt.
- **Herkunft zu jedem Dokument** (Quelle, Mail-ID, Absender, Betreff, Eingangszeit) als eigenes,
  ebenfalls unveränderbares Objekt `meta/<sha256>.json`.
- **Schutz durch die Ablage, nicht durch das Programm:** Im Betrieb liegt das Archiv in einem
  Bucket mit gesperrter Aufbewahrungsfrist; der Dienst-Account darf nur anlegen und lesen.
- **Lokale Daten sind Kopien.** `daten/manifest.jsonl` lässt sich jederzeit aus dem Archiv
  neu aufbauen; Zugangsdaten (`credentials.json`, `token.json`, `config.toml`) werden nie committet.

## Tests

```bash
.venv/bin/pytest
```

Jede Änderung an `src/belege/web/` oder an den App-Texten braucht eine Änderungsnotiz (`notiz.<n>.satz` in `src/belege/texte_de.py`) und einen Eintrag in `tests/notizen_stand.json`; was einzutragen ist, sagt `tests/test_notizen.py`.

Browser-Tests starten je Lauf und Browserart genau einen Browser (Vorrat in `tests/browser_vorrat.py`,
Session-Fixture in `tests/conftest.py`); am Ende steht die Zeile `Browserstarts: …`. Neue Browser-Tests
nutzen die Fixtures `browser` und `browser_22` aus `tests/conftest.py`, erzeugen frische Kontexte je Test und
starten keinen eigenen Browser (ein Wächtertest in `tests/test_browser_vorrat.py` prüft das).

## Lizenz

BuHa stammt von der HENEMM GmbH und steht unter der [GNU Affero General Public License 3.0](LICENSE).
Mitgelieferte Fremdbestandteile: [THIRD_PARTY.md](THIRD_PARTY.md).

Aufgabennummern (`#…`) bis #147 in Doku und Code gehören zum nicht öffentlichen Vorgängerprojekt und haben hier keine Entsprechung.

**Alle Beispieldaten sind erfunden** (Belege in `beispiele/`, Testdaten in `tests/`).
