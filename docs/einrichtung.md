# Einrichtung

Einmalig, ca. 30 Minuten. Benötigt: Google-Konto des Postfachs, `gcloud`
([Installation](https://cloud.google.com/sdk/docs/install)), Python ≥ 3.11.

## 1. Gmail vorbereiten

1. Label **„Belege“** anlegen.
2. Filter anlegen, die eingehende Rechnungen automatisch so labeln, z. B.:
   - an `belege@example.com` (Alias/Weiterleitung, an die Lieferanten Rechnungen schicken)
   - von bekannten Absendern (`from:(rechnung@… OR invoice@… OR billing@…)`)
3. Alte Rechnungsmails aus 2026 einmal von Hand mit „Belege“ labeln – der erste Lauf holt dann
   auch den Bestand nach.

Die Suche ist in `config.toml` unter `[gmail] suche` frei einstellbar (Gmail-Suchsyntax). Ohne
Label geht es auch: Mit `suche = "has:attachment"` sieht das Programm jeden Anhang an und
entscheidet nach festen Regeln, was ein Beleg ist. Dafür den Abschnitt `[erkennung]` ausfüllen:

- `empfaenger`: Namen, auf die eigene Rechnungen lauten. Andere Empfänger werden vorgelegt.
- `anschrift`: die eigene Anschrift, etwa `["Musterstadt", "Erfundener Weg"]`. Sie zählt bei Buchungsvorschlägen
  nie als Lieferant (der eigene Ort steht auf jedem Beleg); die Belegerkennung nutzt sie nicht.
- `private_karten`: letzte vier Ziffern privater Karten. Damit Bezahltes wird nie archiviert,
  auch wenn die Rechnung auf die Firma lautet.
- `karten_ausnahmen`: Texte wie `Beispiel Entwicklerprogramm`; steht einer davon im Beleg, gilt er
  trotz privater Karte als Firmenbeleg.
- `bestand`: Ordner mit Belegen, die schon bei DATEV liegen. Sie werden nicht erneut archiviert.

Unklare Anhänge (Scans, Bilder, Verträge, fremde Empfänger) archiviert das Programm nicht,
sondern merkt sie sich, bis über sie entschieden ist. Entschieden wird in der Web-App BuHa unter
„Aufgaben“: Anhang ansehen, dann „Archivieren“ oder „Weglassen“ (direkt danach mit „Rückgängig“
umkehrbar). Notweg auf dem Server ist die Befehlszeile mit derselben Wirkung:

```bash
belege entscheiden                          # offene Anhänge auflisten
belege entscheiden --nimm 4f1c22ab90de      # aus Gmail laden und archivieren
belege entscheiden --weglassen 77aa01c3e5f2 # nie archivieren, nie wieder vorlegen
```

**Relevanzprüfung durch Claude (#163).** Unklare Anhänge, die offensichtlich nichts mit der Buchhaltung zu tun haben
(Grüße, private Fotos), lässt das Programm von Claude prüfen: `claude -p` im Abo, auf dem Server angemeldet, ohne
API-Schlüssel. Der Inhalt des Anhangs geht dafür an Claude. Nur bei „sicher keine Relevanz“ wird der Anhang
automatisch weggelassen; BuHa zeigt ihn unter „Weggelassene“ mit der Begründung, „Zurückholen“ macht ihn wieder
offen. Im Zweifel und bei jedem Fehler bleibt er offen. Nichts wird gelöscht oder archiviert. In `config.toml`:

```toml
[relevanz]
aktiv = true        # false schaltet die Prüfung ab (Vorgabe ohne Abschnitt: an)
modell = "sonnet"
zeitgrenze = 120    # Sekunden je Aufruf
max_je_lauf = 40    # `belege relevanz`: so viele offene je Lauf, der Rest beim nächsten
```

Vor dem Einschalten auf dem Server `belege relevanz --messen` laufen lassen (ändert nichts, gibt nur Zählungen aus):
Bereits archivierte Belege dürfen dabei nie als „weggelassen“ erscheinen, sonst `aktiv = false` lassen. Danach
prüft `belege relevanz` die heute offenen Anhänge einmal nach; der tägliche Lauf ruft es auf, der häufige Abruf für neu dazugekommene Anhänge (#508).

**Zahlungen ohne Beleg.** Dieselbe Liste zeigt in einer zweiten Gruppe Zahlungen, zu denen der Lauf keinen Beleg
zugeordnet hat (mindestens 7 Tage alt, Ein- und Ausgänge). „Kein Beleg nötig“ mit Grund nimmt eine Zahlung aus der
Liste; der Grund wird mit Zeitpunkt in `daten/bewegungen.sqlite` (Tabelle `ohne_beleg`) gespeichert, die Kontobewegungen
bleiben unberührt. Damit alte Zahlungen nicht auftauchen, die schon beim Steuerbüro liegen, zählt BuHa nur Zahlungen
ab einem Startdatum, das in `config.toml` steht:

```toml
[zuordnung]
ab = "2026-10-01"   # Beispielwert: erster Tag des ersten Quartals, das noch nicht beim Steuerbüro liegt
```

Fehlt der Eintrag, bleibt die Gruppe leer (nie „alle Zahlungen“). Das Datum setzt man bei der Einrichtung auf den
ersten Tag des Quartals nach dem letzten Datum, das das Kontoblatt des Steuerbüros gebucht hat; es gehört nur in
`config.toml`, nicht ins Repo. Ohne verbundenes Finom (`belege finom`) gibt es keine Bewegungen und die Gruppe bleibt leer.

**Hinweise zu Zahlungen und offenen Anhängen (Claude).** Hinweise, die keine feste Regel deutet, kann Claude im Hintergrund des Dienstes
deuten (`claude -p` mit Abo, auf dem Server muss `claude` angemeldet sein). Er schlägt nur vor oder fragt zurück;
ausgeführt wird erst auf Klick. Bedienung: In der Aufgabenseite, Reiter „Zahlungen“, im Detail einer offenen Zahlung
ohne Beleg im Kasten „Hinweis an Claude“ einen Satz schreiben (z. B. „Das ist die Miete für das Lager, Beleg kommt
von hausverwaltung@beispiel.example“), Rückfragen im selben Feld beantworten und einen Vorschlag mit „Übernehmen“
oder „Verwerfen“ entscheiden. Gibt es keine Rechnung: „Eigenbeleg für …“ mit dem Anlass schreiben, dann entsteht der Eigenbeleg
sofort, auch ohne Claude (#361, [ADR-0040](adr/0040-eigenbeleg-aus-dem-hinweis.md)). Kommt die Rechnung später doch, ersetzt sie beim Zuordnen den Eigenbeleg
(#383, [ADR-0045](adr/0045-rechnung-ersetzt-eigenbeleg.md)); er bleibt im Archiv. Ohne `claude = true` deuten nur die festen Regeln;
passt keine, bleibt der Hinweis auf „Claude liest …“ stehen. „Nicht gedeutet“ erscheint erst, wenn Claude dreimal
scheitert. Ohne Abschnitt bleibt Claude aus:

```toml
[hinweis]
claude = true       # Standard: false
modell = "sonnet"   # Modell für `claude -p`
zeitgrenze = 120    # Sekunden je Aufruf
abstand = 60        # Sekunden zwischen zwei Durchgängen
versuche = 3        # Fehler je Hinweis, danach ungedeutet bis zum nächsten Hinweis
```

**Buchungsvorschläge.** `belege kontieren` lernt aus dem DATEV-Kontoblatt (CSV-Export des Steuerbüros). Die Datei
liegt nur unter `daten/` (nie im Repo) und wird einmal abgelegt, z. B. `scp kontoblatt.csv server:~/henemm-buchfuhrung/daten/`;
danach in `config.toml`:

```toml
[kontierung]
kontoblatt = "daten/kontoblatt.csv"   # relativ zur config.toml
```

Ohne Eintrag erzeugt der Lauf keine Vorschläge; steht der Eintrag da und fehlt die Datei, scheitert der Schritt. Ebenso bricht er mit Meldung und Exit-Code 1 ab, wenn das Kontoblatt leer oder kaputt ist (nur Kopfzeile, 0 Byte oder ohne Kopfzeile): Es wird nichts gespeichert und der Erfolgsstempel des Laufs bleibt aus.

Damit Vorsteuer nur bei Rechnungen an die Firma vorgeschlagen wird (#65), trägt man in `config.toml` unter `[datev]`
bei `mandantenname` den Firmennamen ein, wie er auf den Rechnungen steht. Ein Beleg über 250 € brutto, der weder
diesen Namen noch die USt-IdNr. des Kunden nennt, wird dann ohne Vorsteuerschlüssel als unsicher vorgeschlagen.
Ohne den Eintrag findet diese Prüfung nicht statt.

Die Zeichenfolge steht in der Liste vor jedem Anhang (Anfang der Prüfsumme). `--weglassen` lässt
sich mit `--nimm` umkehren, solange die Mail noch im Postfach liegt. Auch ein Probelauf
(`belege gmail --trocken`) füllt die Liste, mit allem, was er archivieren würde.

## 2. Google-Cloud-Projekt

```bash
gcloud projects create mein-belege-projekt --name="Belege"
gcloud config set project mein-belege-projekt
gcloud billing accounts list
gcloud billing projects link mein-belege-projekt --billing-account=XXXXXX-XXXXXX-XXXXXX
gcloud services enable gmail.googleapis.com storage.googleapis.com
```

Ist die Projekt-ID vergeben, einen Zusatz anhängen (z. B. `mein-belege-projekt-01`).

## 3. Archiv-Bucket in Frankfurt

```bash
gcloud storage buckets create gs://mein-belege-archiv \
  --location=europe-west3 \
  --uniform-bucket-level-access \
  --public-access-prevention
```

Aufbewahrungsfrist setzen – **zunächst ohne Sperre**, um alles auszuprobieren:

```bash
gcloud storage buckets update gs://mein-belege-archiv --retention-period=10y
```

Warum 10 Jahre: Buchungsbelege müssen 8 Jahre aufbewahrt werden (§ 147 AO), gerechnet ab Ende
des Kalenderjahres; Bücher und Abschlüsse 10 Jahre. Die Frist im Bucket zählt ab dem Hochladen,
10 Jahre decken die Belegfrist also sicher ab. Verlängern geht später, verkürzen nicht.

Wenn ein Testlauf funktioniert hat, **sperren**:

```bash
gcloud storage buckets update gs://mein-belege-archiv --lock-retention-period
```

> ⚠ Die Sperre ist endgültig. Danach kann niemand – auch Google-Support nicht – ein Objekt vor
> Ablauf der Frist löschen, und der Bucket lässt sich erst löschen, wenn alle Objekte abgelaufen
> sind. Versehentlich archivierte private Dateien bleiben also 10 Jahre liegen (Kosten: Cent-Beträge).
> Deshalb vor dem Sperren mit `--trocken` prüfen, was die Gmail-Suche erfasst.

`belege pruefen` zeigt an, ob die Frist gesetzt und gesperrt ist.

## 4. Zugriff auf den Bucket

**Auf dem eigenen Rechner:**

```bash
gcloud auth application-default login
```

**Für einen Server oder Cloud-Run-Job** einen Dienst-Account, der nur anlegen und lesen darf
(`objectCreator` darf weder löschen noch überschreiben):

```bash
gcloud iam service-accounts create belege-job --display-name="Belege-Job"
SA=belege-job@mein-belege-projekt.iam.gserviceaccount.com
gcloud storage buckets add-iam-policy-binding gs://mein-belege-archiv \
  --member=serviceAccount:$SA --role=roles/storage.objectCreator
gcloud storage buckets add-iam-policy-binding gs://mein-belege-archiv \
  --member=serviceAccount:$SA --role=roles/storage.objectViewer
# nur lesen: Einstellungen des Buckets, damit `belege pruefen` Frist und Sperre kontrollieren kann
gcloud storage buckets add-iam-policy-binding gs://mein-belege-archiv \
  --member=serviceAccount:$SA --role=roles/storage.bucketViewer
```

## 5. Gmail-Zugang (OAuth)

In der Google Cloud Console → **Google Auth Platform**:

1. **Branding:** Startseite `https://www.example.com`, Datenschutz
   `https://www.example.com/datenschutz/`, autorisierte Domain `example.com`. Kein Logo
   hochladen, das löst eine Prüfung durch Google aus.
   **Zielgruppe:** „Extern“ und **„In production“**. Im Testmodus laufen die Anmeldungen nach
   7 Tagen ab. Die App bleibt ungeprüft; bei der Anmeldung erscheint deshalb ein Warnhinweis,
   den der Kontoinhaber einmal bestätigt.
2. **Datenzugriff:** Scope `https://www.googleapis.com/auth/gmail.readonly` hinzufügen.
3. **Clients → Client erstellen → Typ „Desktop-App“**, JSON herunterladen und als
   `credentials.json` neben `config.toml` legen.

Erster Lauf (öffnet die Google-Anmeldung, legt `token.json` an):

```bash
cp config.example.toml config.toml   # archiv.typ = "gcs", bucket = "mein-belege-archiv"
.venv/bin/belege gmail --trocken     # zeigt, was archiviert würde
.venv/bin/belege gmail
.venv/bin/belege pruefen
```

Auf einem Server ohne Browser: einmal lokal anmelden und `token.json` sicher auf den Server
kopieren (Dateirechte 600), oder `belege gmail --ohne-browser` mit SSH-Port-Weiterleitung.

## 6. Täglicher Lauf

Voraussetzung für gescannte Belege (ADR-0020): `sudo apt install tesseract-ocr tesseract-ocr-deu tesseract-ocr-eng poppler-utils`.

Läuft auf dem Server unter `~/henemm-buchfuhrung` (Benutzer `buha`), täglich um 05:17 UTC
(06:17 MEZ, 07:17 MESZ). Dort liegen, nie im Repository: `config.toml`, die Gmail-Anmeldung, der
Schlüssel des Dienst-Accounts (`belege-job.key.json`), alle mit Rechten 600, und der
DATEV-Bestand unter `daten/`.

```
17 5 * * * bash -o pipefail -c 'GOOGLE_APPLICATION_CREDENTIALS=$HOME/henemm-buchfuhrung/belege-job.key.json $HOME/henemm-buchfuhrung/scripts/taeglicher-lauf.sh 2>&1 >> $HOME/backups/belege-lauf.log'
```

`scripts/taeglicher-lauf.sh` holt neue Belege ins Archiv, danach mit `belege finom` die Kontobewegungen
(einmalig verbinden: [docs/betrieb.md](betrieb.md#finom-verbinden)), ordnet dann mit `belege zuordnen` die Zahlungen
eindeutig passenden Belegen zu (höchstens 15 Minuten; scheitert der Schritt, gibt es keinen Erfolgsstempel), speichert
mit `belege kontieren` die Buchungsvorschläge in `daten/buchungen.sqlite` (ebenso höchstens 15 Minuten, ohne
Erfolgsstempel bei Fehler) und prüft am Monatsersten zusätzlich das
ganze Archiv. Offene Anhänge legt es nicht mehr in einem GitHub-Issue ab; sie stehen in BuHa unter
„Aufgaben“. BuHa bleibt während des Laufs benutzbar: Der Lauf hält `daten/lauf.lock` (nie zwei Läufe zugleich), die
gemeinsame Schreibsperre `daten/schreiben.lock` aber nur, solange er wirklich schreibt; BuHa wartet so lange
([ADR-0053](adr/0053-schreibsperre-und-laufsperre.md)). Nur nach einem
vollständig gelungenen Lauf erneuert es `~/backups/belege-lauf.success`. Ist dieser Stempel älter
als 26 Stunden, sollte das Server-Monitoring (außerhalb dieses Repos) warnen.

**Häufiger Abruf.** Alle 10 Minuten holt `scripts/haeufiger-lauf.sh` mit `belege abruf` Neues von Bank, Firmenpostfach und
Gmail und ordnet es zu; Claude prüft nur neu dazugekommene unklare Anhänge ([ADR-0054](adr/0054-haeufiger-abruf.md)).
Ohne Neues ist er nach Sekunden fertig. Läuft
schon ein Lauf, endet er still; der tägliche Lauf wartet umgekehrt bis zu 10 Minuten auf ihn. Die Minuten sind versetzt,
damit er nicht mit der Auslieferung (alle 5 Minuten) zusammenfällt.

```
3-59/10 * * * * bash -o pipefail -c 'GOOGLE_APPLICATION_CREDENTIALS=$HOME/henemm-buchfuhrung/belege-job.key.json $HOME/henemm-buchfuhrung/scripts/haeufiger-lauf.sh >> $HOME/backups/belege-abruf.log 2>&1'
```

Nur ein Abruf ohne Fehler erneuert `~/backups/belege-abruf.success`. Einzelne Fehlschläge sind normal (Netz, Anbieter);
warnen sollte das Server-Monitoring erst, wenn der Stempel mehrere Stunden alt ist. Meldet Finom zu viele Anfragen, pausiert
die Bank hier eine Stunde.

**Postfach rückwirkend lesen.** Der tägliche Lauf sucht nur seit dem letzten Lauf. Sollen auch ältere Mails ab dem
Startdatum `[zuordnung] ab` ins Archiv, führt man einmal von Hand
`.venv/bin/belege gmail --rueckwirkend --ohne-browser` aus (auf dem Server mit gesetztem
`GOOGLE_APPLICATION_CREDENTIALS` wie im Cron-Eintrag). Gesucht wird ab dem Tag davor, weil Gmail
Tage nach US-Zeit zählt; Mails von diesem Tag kommen mit. Der Befehl darf beliebig oft laufen: Nichts wird doppelt
abgelegt, und weggelassene Anhänge bleiben weggelassen. Unklare Anhänge stehen danach in BuHa unter „Aufgaben“. Ohne
Startdatum oder zusammen mit `--seit` bricht er ab, ohne etwas zu ändern.

**Gezielte Nachsuche.** Nach `belege finom` und vor `belege zuordnen` ruft der Lauf `belege nachsuchen --ohne-browser`
auf (höchstens 30 Minuten). Er sucht je offener Zahlung bei den Absendern, von denen die Belege dieser Gegenpartei bisher
kamen, im Zeitfenster um den Zahltag und ohne Label-Filter, damit auch nicht gekennzeichnete Rechnungen bekannter
Lieferanten ins Archiv kommen. Er braucht `[zuordnung] ab` (sonst nur ein Hinweis) und keine weitere Einstellung; ist
Gmail nicht erreichbar oder die Anmeldung abgelaufen, gibt es wie bei `belege gmail` keinen Erfolgsstempel (ADR-0026).
Eine Bestätigungsmail einer genannten Belegquelle (Mailtext ohne PDF-Anhang) nimmt die Nachsuche ebenfalls als Beleg
auf, wenn sie zu einer offenen Zahlung passt; private Mails, Mails mit PDF, fremde Empfänger, Massenmails und Werbung
bleiben ausgeschlossen (#350, ADR-0022). Nach dieser Änderung werden bereits durchsuchte Mails einmal neu durchsucht;
das Protokoll nennt nur Zahlen.

**Belegrecherche.** Nach `belege relevanz` ruft der Lauf `belege recherche --ohne-browser` auf (höchstens 60 Minuten).
Claude sucht je offener Ausgabe ohne Beleg unter den gesammelten Kandidaten (Postfach, Merkliste, DATEV-Bestand) den
passenden Beleg und speichert nur einen Vorschlag; zugeordnet oder archiviert wird nichts (ADR-0029). Eingeschaltet wird
sie in `config.toml` mit `[recherche] aktiv = true`; ohne den Abschnitt endet der Schritt mit 0 und tut nichts.
Solange `schwelle_sicher` und `schwelle_mittel` leer sind, zeigt BuHa jeden Fund nur als Hinweis unter der Zahlung;
die Schwellen trägt man erst nach einer Messung mit `belege recherche --messen --ablage ~/backups` ein (#197).
Mit `[recherche] selbst_ablegen = true` legt der Schritt sichere Funde danach selbst ab: Postfach- und Merklisten-Funde
ins Archiv und zugeordnet, DATEV-Funde nur gedeckt; Abgelehntes, Weggelassenes und „Stimmt nicht“ bleiben unberührt
(ADR-0046, #180).
Antwortet Claude nicht oder falsch, endet der Schritt trotzdem mit 0 und der nächste Lauf fragt erneut; ist Gmail nicht
erreichbar, gibt es keinen Erfolgsstempel. Das Protokoll nennt nur Art und Zahl.

**PDF-Fassung der Mail-Belege.** Nach `belege recherche` ruft der Lauf `belege mailfassungen` auf (höchstens
15 Minuten). Zu jedem Mail-Beleg (`.eml`) ohne PDF-Fassung legt er sie unter `fassungen/<sha256>.pdf` ab, auch für
früher archivierte Mails; Originale bleiben unverändert (#357, ADR-0022). Ein beschädigtes Original bekommt keine
Fassung, der Schritt endet dann mit 1 und es gibt keinen Erfolgsstempel. Das Protokoll nennt nur Zahlen.

**Firmenpostfach.** Direkt nach `belege gmail` ruft der Lauf `belege imap` auf (höchstens 30 Minuten). Ohne
Abschnitt `[imap]` endet er mit 0 und der Lauf geht weiter. Ist das Postfach nicht erreichbar, scheitert die Anmeldung,
ist die Passwortdatei falsch oder reicht die Zeit nicht, laufen die übrigen Schritte (Bank, Nachsuche, Zuordnung,
Kontierung, Relevanz, am Monatsersten die Prüfung) trotzdem; am Ende meldet der Lauf „Firmenpostfach nicht gelesen,
kein Erfolgsstempel.“, endet mit 1 und erneuert den Erfolgsstempel nicht (#260, ADR-0035). Ein Fehler von
`belege gmail` hält den Lauf dagegen sofort an (Einrichtung: Abschnitt 7).

Die Web-App läuft als Systemdienst; Einrichtung, Neustart, nginx, Sicherung und Ausfallwarnung:
[docs/betrieb.md](betrieb.md).

## 7. Firmenpostfach (IMAP)

`belege imap` liest das Postfach der Firmenadresse auf dem eigenen Mailserver, nur lesend (ADR-0035). Offene Anhänge
aus dem Firmenpostfach lassen sich unter „Aufgaben“ ansehen und archivieren wie die aus Gmail, ebenso mit
`belege entscheiden --nimm`; `belege relevanz --messen` holt sie von dort (#260). BuHa öffnet dafür je Anfrage eine
eigene Verbindung mit demselben Abschnitt `[imap]` und schließt sie danach. Belege aus dem Firmenpostfach tragen in der
Belegliste das Mail-Zeichen, als Herkunft steht „Firmenpostfach“. Nachsuche und Recherche bleiben bei Gmail.

1. Passwort des Postfachs in eine eigene Datei neben `config.toml` legen, nur für den Eigentümer lesbar. Die Datei
   `imap-passwort` ist in `.gitignore` eingetragen und wird nie committet:
   ```bash
   (umask 077; read -rs -p "Passwort: " pw && printf '%s\n' "$pw" > imap-passwort)
   chmod 600 imap-passwort
   ```
2. In `config.toml` den Abschnitt `[imap]` aus `config.example.toml` übernehmen und anpassen (`host`, `benutzer`,
   `passwort_datei`, `ordner`). Das Passwort selbst gehört nie in `config.toml`.
   In `ordner` steht zuerst der Posteingang, danach der Ordner, in den das Mailprogramm archivierte Mails legt (meist
   `Archive`), sonst sieht BuHa eine vor dem nächsten Abruf archivierte Mail nie (#514). Der erste Ordner muss da sein;
   fehlt ein weiterer, wird der Rest gelesen, der Lauf gilt aber als gescheitert (Exit 1, kein Erfolgsstempel), und das
   Suchfenster bleibt stehen, bis der Ordner wieder da ist. Papierkorb, Junk, Entwürfe und
   Gesendet gehören nicht hinein. Kommt ein Ordner später dazu, gilt auch für ihn nur das übliche Fenster (letzter Lauf
   minus drei Tage), sein alter Bestand wird nicht nachgelesen. Nur der allererste Lauf liest alle Ordner ganz.
   BuHa liest `config.toml` beim Start: nach einer Änderung den Dienst neu starten.
3. Probelauf, ändert nichts: `.venv/bin/belege imap --trocken`.
4. Danach einmal echt: `.venv/bin/belege imap`; er muss mit 0 enden. Ab dann liest der tägliche Lauf das Postfach.

Ist die Passwortdatei für andere lesbar oder fehlt sie, bricht der Befehl vor der Anmeldung ab und nennt nur die Datei.
Fehlermeldungen nennen nur die Art des Fehlers, nie das Passwort oder Inhalte von Mails.

### Auslieferung

Neuer Programmstand kommt automatisch nach grünen Tests: `scripts/auslieferung.sh` alle 5 Minuten (Ablauf, Pause über
`daten/auslieferung.aus`, Stand-Dateien `daten/auslieferung/ausgeliefert` und `gescheitert`, Rücknahme:
[docs/betrieb.md](betrieb.md#auslieferung)). Einmal einrichten:

```
*/5 * * * * bash -o pipefail -c '$HOME/henemm-buchfuhrung/scripts/auslieferung.sh 2>&1 >> $HOME/backups/buha-auslieferung.log'
```

Das Skript darf beide Dienste ohne Kennwort neu starten, mehr nicht (`/etc/sudoers.d/buha-auslieferung`, Rechte 440):

```
buha ALL=(root) NOPASSWD: /usr/bin/systemctl restart buha buha-abnahme
```

Danach `sudo visudo -c`; erst wenn es „parsed OK“ meldet, ist die Datei in Ordnung.
