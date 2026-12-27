# Mini-Spec: Rechnung hinter einem Link selbst laden (Schritt B von #152)

Issue: #235 (Teil von Epic #152, Folge von #154). Workflow: `rechnung-per-link-laden`. Regeln statt Modell: Linkadresse, Antworttyp und die bestehende Belegerkennung entscheiden. Ohne Modell geht es, weil die Messung am echten Bestand (Issue-Kommentar vom 27.12.2026) zeigt: echte Rechnungslinks tragen Wörter wie `receipt`, `download`, `rechnung` in der Adresse, Fehlgriffe sind Gesprächsmails mit Signaturlinks.

## Problem und Ziel

Heute legt `erkennung.beurteile_mail` jede Rechnungsmail ohne Betrag oder Nummer, die irgendeinen Link enthält, als offen „Rechnung per Link, nicht geladen“ ab; geladen wird nichts. Danach gilt: Nur ein Link, der nach Rechnung aussieht, zählt als „per Link“. BuHa ruft ihn einmal lesend ab; kommt ein PDF oder eine E-Rechnung, die die Erkennung als Beleg einstuft, archiviert BuHa die Mail (`.eml`) und die geladene Datei. Sonst bleibt die Mail offen mit einem genauen Grund.

## Scope

App-Code rund 150 Zeilen in fünf Dateien: neu `src/belege/eingang/linkabruf.py` (Abruf mit Schutzregeln), `src/belege/erkennung.py` (Regel „Rechnungslink“, `rechnungslinks`), `src/belege/eingang/gmail.py` (Abruf in `_mails_ohne_anhang`, Parameter `linkabruf`), `src/belege/vorlage.py` (offene Einträge übernehmen den aktuellen Grund), `src/belege/cli.py` (täglicher Lauf und Nachsuche übergeben den Abruf). Dazu ADR-0033 und Doku. Keine neue Abhängigkeit (nur `urllib`, `ipaddress`, `socket` der Standardbibliothek), kein neuer Konfigurationsschlüssel, keine Änderung am Archivformat, keine neue Berechtigung; neu ist ausgehender HTTPS-Abruf vom Server.

Nicht dabei: Anmelden in Kundenportalen, Formulare, Cookies, JavaScript-Seiten, Links in Anhang-Mails, Links in der Belegrecherche durch Claude (#173), Anzeige im Viewer.

## Festlegungen

- **Rechnungslink** (Regel in `erkennung`): `https`-Adresse, deren Pfad oder Abfrage eines der Wörter `rechnung`, `invoice`, `receipt`, `beleg`, `quittung`, `download`, `pdf` enthält, und die keines der Nie-öffnen-Merkmale trägt: `unsubscribe`, `abbestell`, `abmeld`, `opt-out`/`optout`, `newsletter`, `notification`, `preferences`, `einstellungen`, Tracking-Umwege (`/lnk/`, `/wf/click`, `/ls/click`, Pfadteil `click`, `track`, `tracking`). Höchstens drei Links je Mail, in Reihenfolge des Textes, jede Adresse einmal.
- **Grund „Rechnung per Link, nicht geladen“** nur noch bei mindestens einem Rechnungslink; Mails mit nur anderen Links bekommen „Belegwort ohne Betrag oder Nummer“. Massenmail- und Werbe-Prüfung laufen wie bisher vorher: dort wird nie ein Link geöffnet.
- **Abruf** (`linkabruf.lade`): nur GET, ohne Anmeldung, Cookies oder Formular; `https` auch bei jeder Weiterleitung; Ziel muss eine öffentliche Adresse sein (keine privaten, lokalen, Link-local-, reservierten Adressen, keine IP-Schreibweise auf solche), auch nach jeder Weiterleitung; Zeitlimit 20 Sekunden; höchstens 20 MB (größer: abgebrochen).
- **Antwort:** beginnt sie mit `%PDF` → PDF; erkennt `formate.erkenne` eine E-Rechnung (XML) → E-Rechnung; sonst keine Datei. Gründe für offen: Antwort 401/403 oder HTML mit Passwortfeld oder Anmeldewort → „Rechnung nur im Kundenportal“; andere Webseite oder Datei → „Link führt zu keiner Rechnung“; Zeitüberschreitung, Fehler, zu groß, unsichere Adresse → „Rechnung per Link nicht erreichbar“.
- **Archiv nur nach erkannter Rechnung:** die geladene Datei durchläuft `erkennung.beurteile`; nur bei BELEG werden Mail (`.eml`, `quell_id <mail_id>/mail`) und Datei (`Link_<Datum>_<Betreff-Kurzform>.pdf` bzw. `.xml`, `quell_id <mail_id>/link`) archiviert, Doppelschutz über den Hash wie bei Anhängen. Sonst offen mit „Link-Datei: <Grund der Erkennung>“.
- **Offene Einträge** übernehmen beim nächsten Lauf den aktuellen Grund (bisher blieb der erste); Entscheidungen (weggelassen) bleiben unberührt.
- **Einmal nachladen:** nach der Auslieferung auf dem Server ein Lauf `belege gmail --seit <Tag vor dem ältesten offenen „per Link“-Eintrag>`; derselbe Code wie im täglichen Lauf.
- **Ohne `linkabruf`** (Vorgabe von `importiere`) bleibt alles wie bisher: kein Abruf.

## Acceptance Criteria

- **AC-1:** Given eine erfundene Mail „Ihre Quittung“ ohne Betrag mit Link `https://api.lieferant.example/receipts/abc/download` / When der Lauf mit Linkabruf läuft und der Link ein erkennbares Rechnungs-PDF liefert / Then liegen im Archiv die Mail (`<mail_id>/mail`) und das PDF (`<mail_id>/link`), und die Mail ist nicht offen.
- **AC-2:** Given eine erfundene Mail mit Rechnungslink zu einem Kundenportal, das eine Anmeldeseite (HTML mit Passwortfeld) oder 401/403 liefert / When der Lauf läuft / Then wird nichts archiviert und die Mail ist offen mit Grund „Rechnung nur im Kundenportal“.
- **AC-3:** Given eine erfundene Rechnungsmail, deren einzige Links Abbestell-, Einstellungs- und Tracking-Links sind / When der Lauf mit Linkabruf läuft / Then wird kein Link abgerufen und der Grund lautet „Belegwort ohne Betrag oder Nummer“.
- **AC-4:** Given eine erfundene Gesprächsmail mit Belegwort im Betreff und nur Signatur-, Webseiten- und Social-Media-Links / When `beurteile_mail` prüft / Then lautet der Grund „Belegwort ohne Betrag oder Nummer“, nicht „per Link“.
- **AC-5:** Given ein Rechnungslink auf `https://127.0.0.1/…`, eine private Adresse, `http://…` oder eine Weiterleitung dorthin / When `linkabruf.lade` abruft / Then wird keine Verbindung zu diesem Ziel aufgebaut und der Grund lautet „Rechnung per Link nicht erreichbar“.
- **AC-6:** Given ein Link, dessen Antwort größer als die Grenze ist oder nicht rechtzeitig kommt / When `linkabruf.lade` abruft / Then wird keine Datei geliefert, Grund „Rechnung per Link nicht erreichbar“.
- **AC-7:** Given der Link liefert ein PDF, das die Erkennung nicht als Beleg einstuft / When der Lauf läuft / Then wird nichts archiviert und die Mail ist offen mit Grund „Link-Datei: <Grund der Erkennung>“.
- **AC-8:** Given derselbe Lauf mit AC-1 wird wiederholt / When `importiere` erneut läuft / Then entsteht kein zweiter Beleg (Hash-Doppelschutz).
- **AC-9:** Given ein offener Eintrag mit altem Grund „Rechnung per Link, nicht geladen“ / When ein Lauf dieselbe Mail mit neuem Grund vorlegt / Then trägt der Eintrag den neuen Grund; ein weggelassener Eintrag bleibt unverändert.
- **AC-10:** Given ein Link liefert eine erfundene E-Rechnung (XML) / When der Lauf läuft / Then wird sie als `.xml` mit der Mail archiviert.
- **AC-11 (nachgelagert):** Given der ausgelieferte Stand auf dem Server / When der einmalige Nachlauf und danach der tägliche Lauf laufen / Then sind die offenen „per Link“-Einträge mit ladbarem Rechnungslink archiviert und die übrigen tragen einen genauen Grund (Beleg nur in Worten im Issue).

## Was darf sich nicht ändern

Anhang-Läufe, Erkennung von PDFs und Mails mit Betrag und Nummer, Massenmail- und Werbe-Prüfung, Merkliste (Weglassen, Zurückholen, Archivieren aus der Merkliste), `hole`, Archiv-Hash, Zeitraum-Logik (#153), Belegrecherche (#173).

## Test Plan

`tests/test_linkabruf.py` (neu, Abruf mit erfundenen Antworten und gesperrten Adressen, ohne Netz) AC-5, AC-6 und Antworttypen; `tests/test_erkennung.py` AC-4 und Regel Rechnungslink/Nie-öffnen; `tests/test_gmail.py` (Fake-Gmail, Fake-Abruf) AC-1, AC-2, AC-3, AC-7, AC-8, AC-10; `tests/test_vorlage.py` AC-9. Nur erfundene Mails und Adressen (`.example`), zuerst rot, dann grün; danach test_erkennung, test_gmail, test_vorlage, test_cli, test_linkabruf, test_nachsuche.

## Definition of Done

AC-1 bis AC-10 belegt, betroffene Tests grün, Ablauf lokal mit erfundener Mail und lokalem Fake-Link im Probelauf durchgespielt, ADR-0033 geschrieben, ausgeliefert, auf dem Server Nachlauf (AC-11) mit Beleg in Worten im Issue, Issue geschlossen.
