# ADR-0034: Rechnung hinter einem Link lädt BuHa einmal lesend und archiviert sie nur nach erkannter Rechnung

- **Status:** gilt
- **Datum:** 2026-12-27
- **Quelle:** Issue #235 (Schritt B von Epic #152, Folge von #154), Spec `docs/specs/fast/rechnung-per-link-laden.md`;
  baut auf [ADR-0022](0022-rechnung-im-mailtext.md) auf
- **Entscheidung von:** Tech Lead

## Kontext

Manche Lieferanten schicken statt einer Rechnung nur einen Link zum Herunterladen. Seit #154 liegen solche Mails offen
als „Rechnung per Link, nicht geladen“, und zwar jede Rechnungsmail ohne Betrag oder Nummer mit irgendeinem Link, auch
Gesprächsmails mit Signaturlinks. Die Rechnung fehlt der Buchhaltung, bis jemand sie von Hand holt.

## Entscheidung

- **Nur ein Rechnungslink zählt** (`erkennung.rechnungslinks`, Regel statt Modell): `https`, ein Rechnungswort
  (`rechnung`, `invoice`, `receipt`, `beleg`, `quittung`, `download`, `pdf`) in Pfad oder Abfrage, kein
  Nie-öffnen-Merkmal (Abbestellen, Abmelden, Opt-out, Newsletter, Benachrichtigungen, Einstellungen, Tracking-Umwege wie
  `/lnk/`, `/wf/click`, `/ls/click`, Pfadteile `click`, `track`, `tracking`). Höchstens drei je Mail, in Textreihenfolge,
  ohne Doppel. Mails mit nur anderen Links: „Belegwort ohne Betrag oder Nummer“. Massenmails und Werbung werden vorher
  aussortiert, dort wird nie ein Link geöffnet.
- **Abruf** (`eingang/linkabruf.py`, nur Standardbibliothek): ein GET ohne Anmeldung, Cookies oder Formular; `https`
  auch bei jeder Weiterleitung (höchstens 5, selbst verfolgt); jedes Ziel muss öffentlich sein (keine privaten,
  lokalen, Link-local-, reservierten, Multicast- oder unbestimmten Adressen, auch nicht als IP-Schreibweise oder als
  IPv4 in IPv6). Der Name wird einmal aufgelöst und geprüft, die Verbindung geht genau an die geprüfte Adresse
  (Zertifikat, SNI und Host-Kopfzeile gelten dem Namen): Zwischen Prüfung und Verbindung kann keine zweite Auflösung
  umlenken. Zeitlimit 20 Sekunden für den ganzen Abruf, hart: vor jeder Weiterleitung geprüft; je Verbindung schließt
  ein Wächter (`threading.Timer` mit der Restzeit) den Socket bei Ablauf, ob beim Verbinden, beim Kopf oder beim
  Körper; gelesen wird in Stücken von höchstens 8 KiB mit der Restzeit als Socket-Timeout, ein vom Wächter
  abgebrochener Körper gilt als unvollständig (die Namensauflösung hat keine eigene Grenze, die Standardbibliothek
  bietet keine); höchstens 20 MB.
- **Antwort:** beginnt sie mit `%PDF`, ist es ein PDF; erkennt `formate.erkenne` eine E-Rechnung, ist es XML. Sonst
  bleibt die Mail offen: 401/403 oder eine Anmeldeseite → „Rechnung nur im Kundenportal“; 410 → „Rechnungslink abgelaufen, beim Anbieter neu anfordern“ (Nachtrag #425,
  2026-12-29: Zahlungsdienste lassen Quittungslinks nach 30 Tagen ablaufen); andere Seite oder Datei →
  „Link führt zu keiner Rechnung“; Fehler, Zeitüberschreitung, zu groß, unsichere Adresse → „Rechnung per Link nicht
  erreichbar“.
- **Archiv nur nach erkannter Rechnung:** die geladene Datei läuft durch `erkennung.beurteile` (unter neutralem Namen,
  damit das Belegwort aus dem Betreff nicht schon als Merkmal zählt). Nur bei BELEG kommen Datei
  (`Link_<Datum>_<Betreff-Kurzform>.pdf|.xml`, `quell_id` `<mail_id>/link`) und Mail (`.eml`, `<mail_id>/mail`) ins
  Archiv, Doppelschutz über den Hash. Sonst offen mit „Link-Datei: <Grund der Erkennung>“. Bei mehreren Links gilt die
  erste erkannte Rechnung, sonst der Grund zum ersten Link.
- **Offene Einträge** der Merkliste tragen ab jetzt den Grund des letzten Laufs; Entscheidungen bleiben unberührt.
- Der tägliche Lauf (`belege gmail`) und die Nachsuche (`belege nachsuchen`) laden; `gmail.importiere` lädt nur mit
  `linkabruf`. Kein neuer Schalter, keine neue Abhängigkeit, keine neue Berechtigung; neu ist nur ausgehendes HTTPS vom
  Server.

## Alternative

Ein Sprachmodell entscheidet, welcher Link die Rechnung ist: nicht nötig, weil echte Rechnungslinks die Rechnungswörter
in der Adresse tragen. Anmelden in Kundenportalen: außen vor, das bleibt Handarbeit (Grund „Rechnung nur im
Kundenportal“).

## Folgen

Rechnungen hinter einem Download-Link kommen ohne Handgriff ins Archiv, zusammen mit der Mail als Nachweis der Herkunft.
Kundenportale und kaputte Links liegen mit genauem Grund in der Merkliste. Ein Link wird bei jedem Lauf erneut
abgerufen, solange die Mail offen ist.
