# Verfahrensdokumentation – Belegerfassung und Archivierung

**Unternehmen:** TODO: Firma
**Gegenstand:** Erfassung, Archivierung und Weitergabe von Buchungsbelegen
**Stand:** Entwurf, Phase 1 (Eingang und Archiv) · Versionierung über die Git-Historie dieses Repositorys

> Vorlage zum Anpassen. Mit `TODO` markierte Stellen sind vor Inbetriebnahme auszufüllen. Gliederung angelehnt
> an die GoBD (BMF-Schreiben vom 28.11.2019, geändert am 14.07.2025) und die Muster-
> Verfahrensdokumentation von AWV/DStV.

## 1. Allgemeine Beschreibung

### 1.1 Zweck und Umfang
Das Verfahren stellt sicher, dass alle Buchungsbelege des Unternehmens vollständig, unverändert,
geordnet und jederzeit lesbar aufbewahrt und dem Steuerberater zur Verbuchung übergeben werden.
Erfasst werden Eingangsrechnungen, Ausgangsrechnungen, Kontoauszüge und sonstige Belege.

Mengengerüst: TODO Banktransaktionen und Ausgangsrechnungen pro Jahr.

### 1.2 Beteiligte und Verantwortung
| Rolle | Person/Stelle | Aufgabe |
|---|---|---|
| Geschäftsführung | TODO: Name | Verantwortung für das Verfahren, Freigaben, Kontrollen |
| Steuerberater | TODO: Kanzlei | Verbuchung in DATEV, Abschluss, Steuererklärungen |
| Technischer Betrieb | Geschäftsführung | Betrieb des Programms `belege`, Zugänge |

### 1.3 Eingesetzte Systeme
| System | Zweck |
|---|---|
| Gmail (Google Workspace) | Eingang elektronischer Belege |
| Finom | Geschäftskonto, Erstellung der Ausgangsrechnungen (ZUGFeRD/XRechnung), Kontoauszüge |
| Programm `belege` (dieses Repository) | Einsammeln, Formaterkennung, Archivierung, Prüfung |
| Google Cloud Storage, Region europe-west3 (Frankfurt) | unveränderbares Archiv |
| DATEV (beim Steuerberater) | Finanzbuchhaltung |

## 2. Anwenderdokumentation

### 2.1 Belegeingang
| Belegart | Eingangsweg | Aufnahme ins Archiv |
|---|---|---|
| Eingangsrechnungen per Mail | Gmail, alle Anhänge; Auswahl nach festen Regeln, siehe 2.1.1 | alle 10 Minuten `belege abruf`, täglich `belege gmail` |
| Rechnungen aus Kundenportalen | Download durch GF | `belege ordner`/`belege datei` |
| Papierbelege | Scan (TODO: App/Gerät), siehe 2.3 | `belege ordner`/`belege datei` |
| Ausgangsrechnungen | Erstellung in Finom, Download als ZUGFeRD | `belege datei` |
| Kontoauszüge | monatlicher PDF-Auszug aus Finom | `belege datei` |
| Fehlende Belege zu Zahlungen | Datei oder Foto, in der Web-App BuHa unter „Aufgaben“ zur Zahlung ohne Beleg nachgereicht (PDF, Foto, E-Rechnung, bis 20 MB) | „Beleg ablegen“ nach Bestätigung; Quelle `nachgereicht`, Zuordnung zur Zahlung |
| Ausgaben, zu denen es keine Rechnung gibt | Eigenbeleg als PDF, von BuHa aus dem Hinweis des Betreibers erstellt (Datum, Betrag, Empfänger, Gegenstand, Grund, Wortlaut, Ersteller; Vermerk „kein Vorsteuerabzug“) | nur auf ausdrückliche Forderung oder nach „Übernehmen“, nie automatisch; Quelle `eigenbeleg`, Zuordnung zur Zahlung, Buchung ohne Vorsteuer; kommt später die Rechnung, ersetzt sie den Eigenbeleg (Grund `ersetzt`), der Eigenbeleg bleibt unverändert archiviert |

Mails, die zur Suche passen, aber keinen verwertbaren Anhang haben (z. B. nur Link zum Portal),
listet der Lauf ausdrücklich auf. Die GF holt diese Belege zeitnah aus dem Portal.

#### 2.1.1 Auswahl der Belege aus dem Postfach
Das Programm prüft jeden Anhang nach festen, im Quelltext nachlesbaren Regeln
(`src/belege/erkennung.py`); ein Sprachmodell ist nicht beteiligt. Es gibt drei Ergebnisse:

| Ergebnis | Kriterium | Folge |
|---|---|---|
| Beleg | XML-Rechnung, oder Belegwort (z. B. Rechnung, Quittung, Invoice) und Geldbetrag | wird archiviert |
| kein Beleg | liegt schon bei DATEV; mit privater Karte bezahlt; Fahrschein oder Zahlungsbestätigung zu vorhandener Rechnung; Bild aus Signatur oder Rundmail; kein Belegmerkmal | wird nicht archiviert, mit Grund aufgelistet |
| unklar | Scan oder Bild ohne lesbaren Text; Abschluss, Vertrag, Kontoauszug; anderer Rechnungsempfänger; Belegwort ohne Betrag; Stornierung | wird nicht archiviert, der GF bei jedem Lauf vorgelegt, bis sie entscheidet |

Ausnahme von der Kartenregel: Belege mit einem in `config.toml` hinterlegten Text (`karten_ausnahmen`)
gelten trotz privater Karte als Firmenbeleg.

Die GF entscheidet über vorgelegte Anhänge in der Web-App BuHa unter „Aufgaben“ (archivieren oder
weglassen, nach Ansicht des Anhangs aus dem Postfach); `belege entscheiden` bleibt als Notweg mit
derselben Wirkung. Ansehen archiviert nichts, Archivieren ergänzt das Archiv nur.
Weggelassenes wird nicht archiviert und nicht erneut vorgelegt; die Entscheidung steht mit
Zeitpunkt in `daten/zustand.json`.

Belege, die vor Einführung des Archivs an DATEV übergeben wurden, werden dort aufbewahrt und nicht
doppelt archiviert.

### 2.2 Zeitgerechte Erfassung
Elektronische Belege werden automatisch archiviert, in der Regel innerhalb weniger Minuten, spätestens mit dem täglichen Lauf. Portal- und Papierbelege werden
spätestens wöchentlich aufgenommen. Die Übergabe an den Steuerberater erfolgt quartalsweise,
spätestens zum TODO. Tag nach Quartalsende.

### 2.3 Ersetzendes Scannen von Papierbelegen
1. Scan in Farbe, mindestens 300 dpi, vollständig (alle Seiten, Vorder- und Rückseite mit Inhalt).
2. Sichtprüfung auf Lesbarkeit und Vollständigkeit unmittelbar nach dem Scan.
3. Aufnahme ins Archiv; `belege liste` zeigt den Beleg mit Hash.
4. Danach darf das Papieroriginal vernichtet werden, außer seine Aufbewahrung im Original ist
   gesetzlich vorgeschrieben. TODO: Aufbewahrung des Papiers bis Ende des Quartals als Puffer?

### 2.4 Elektronische Rechnungen (E-Rechnungen)
E-Rechnungen werden im empfangenen Format aufbewahrt; maßgeblich ist der strukturierte
Datensatz (XML). Bei hybriden Formaten (ZUGFeRD/Factur-X) wird die vollständige PDF-Datei mit
eingebettetem XML archiviert. Bei der Aufnahme werden Format und Profil erkannt und im
Herkunftsnachweis vermerkt; Profile unterhalb der EN 16931 (MINIMUM, BASIC WL) werden als
„keine E-Rechnung“ gekennzeichnet.

## 3. Technische Systemdokumentation

### 3.1 Ablage
Jedes Dokument wird Byte für Byte unter seinem SHA-256-Hashwert abgelegt
(`dokumente/<sha256>`). Zu jedem Dokument entsteht ein Herkunftsnachweis
(`meta/<sha256>.json`) mit: Hashwert, Größe, Dateityp, erkanntem Format/Profil, ursprünglichem
Dateinamen, Quelle (gmail/ordner/datei/nachgereicht/eigenbeleg), Quellkennung (z. B. Gmail-Nachrichten-ID, bei nachgereicht und eigenbeleg die Zahlungskennung), Absender,
Betreff, Eingangszeitpunkt laut Quelle, Zeitpunkt der Archivierung (UTC), Programmversion.

Ein Dokument, dessen Hash bereits im Archiv ist, wird nicht erneut abgelegt (Dubletten).

### 3.2 Unveränderbarkeit
- Der Bucket hat eine **gesperrte Aufbewahrungsfrist von 10 Jahren** (Bucket Lock): Objekte können
  vor Ablauf weder gelöscht noch überschrieben werden, auch nicht durch Administratoren.
  TODO: Datum der Sperrung eintragen: ____
- Das Programm schreibt nur mit der Bedingung „Objekt existiert noch nicht“.
- Der Dienst-Account des Programms hat nur die Rollen *Objekte anlegen*, *Objekte lesen* und
  *Bucket-Einstellungen lesen* (für die Kontrolle von Frist und Sperre).
- Der Hashwert im Objektnamen macht jede nachträgliche Veränderung erkennbar (`belege pruefen`).

### 3.3 Lokale Daten
`daten/manifest.jsonl` (Index) und `daten/zustand.json` (Zeitpunkt des letzten Gmail-Laufs,
offene Anhänge und Entscheidungen) sind Arbeitsdaten ohne Belegfunktion; der Index wird bei Bedarf
aus dem Archiv neu erzeugt.

### 3.4 Zugangsdaten
Gmail-Zugriff ausschließlich lesend (OAuth-Scope `gmail.readonly`). OAuth-Client und Token
liegen nur auf dem ausführenden Rechner (Dateirechte 600) und nie im Repository.

### 3.5 Programmänderungen
Jede Änderung am Programm ist in der Git-Historie dieses Repositorys nachvollziehbar
(Wer, Wann, Was). Die Programmversion wird in jedem Herkunftsnachweis mitgespeichert.
Änderungen werden vor dem Einsatz mit der automatischen Testsuite geprüft.

## 4. Betriebsdokumentation

### 4.1 Ausführung
- täglich um 05:17 UTC (06:17 MEZ, 07:17 MESZ) auf dem Server des Unternehmens: `belege gmail` über
  `scripts/taeglicher-lauf.sh`; ein ausbleibender oder fehlgeschlagener Lauf wird gemeldet, der
  nächste Lauf holt alles seit dem letzten Erfolg nach
- alle 10 Minuten `belege abruf` (Bank, Firmenpostfach, Gmail) über `scripts/haeufiger-lauf.sh`
- am 1. jedes Monats im täglichen Lauf: `belege pruefen`
- bei Bedarf: `belege ordner`, `belege datei`
- einmalig oder bei Bedarf: `belege gmail --rueckwirkend` (liest das Postfach ab dem Vortag des
  Zuordnungsbeginns erneut; das Postfach wird nur gelesen, nichts wird doppelt archiviert)

### 4.2 Kontrollen (internes Kontrollsystem)
| Kontrolle | Häufigkeit | Durchführung |
|---|---|---|
| Liste „Mails ohne Anhang“ abarbeiten | wöchentlich | GF |
| Offene Anhänge in BuHa („Aufgaben“) durchsehen und festlegen | wöchentlich | GF |
| `belege pruefen` (Vollständigkeit, Hashwerte, Sperre aktiv) | monatlich | automatisch, Ergebnis GF |
| Abgleich Belege ↔ Banktransaktionen | quartalsweise, ab Phase 2 automatisch | GF |
| Übergabe an Steuerberater bestätigt | quartalsweise | GF |

### 4.3 Datensicherung
Google Cloud Storage speichert Objekte redundant über mehrere Zonen der Region. TODO: Entscheiden,
ob zusätzlich eine zweite Kopie außerhalb von Google gehalten wird (z. B. jährlicher Export).

### 4.4 Datenzugriff der Finanzverwaltung
- Z1/Z2: Einsicht in das Archiv über `belege liste`/Download einzelner Dokumente.
- Z3: Übergabe des Bucket-Inhalts (Dokumente + Herkunftsnachweise im JSON-Format) auf Datenträger.

### 4.5 Aufbewahrung
Buchungsbelege 8 Jahre, Bücher und Abschlüsse 10 Jahre (§ 147 AO), jeweils ab Ende des
Kalenderjahres. Die Frist im Bucket (10 Jahre ab Ablage) deckt dies ab.

## 5. Änderungshistorie dieses Dokuments
Siehe Git-Historie von `docs/verfahrensdokumentation.md`.
