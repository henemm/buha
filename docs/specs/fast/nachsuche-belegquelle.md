# Mini-Spec: Gezielte Postfachsuche je offener Zahlung (#159)

Issue: #159 (Teil von Epic #152, Schritt 3c). Workflow: `issue-159-nachsuche`. Regeln statt Modell: Absender und Zeitfenster
stehen fest (gespeicherte Paare, Zahltag), die Erkennung der Funde ist dieselbe Regel wie im täglichen Lauf. Ein Modell
ist nicht nötig, weil nichts gedeutet, sondern nur gezielter gesucht wird.

## Problem und Ziel

Die allgemeine Suche des täglichen Laufs (`[gmail] suche`, Vorgabe `label:Belege has:attachment`, dazu `suche_mail` #154)
erfasst nur Mails, die gekennzeichnet sind oder Belegwörter tragen. Kommt ein Beleg eines bekannten Lieferanten ohne
Kennzeichnung, bleibt die Zahlung ohne Beleg offen, obwohl die Mail im Postfach liegt. Danach sucht ein neuer Schritt
für jede offene Zahlung bei den Absendern, von denen die Belege dieser Gegenpartei bisher kamen, im Zeitfenster um den
Zahltag, und nimmt Funde über denselben Weg auf wie `belege gmail`.

## Festlegungen

- **Neuer Befehl** `belege nachsuchen [--ohne-browser] [--trocken]`, schreibend (nimmt die Sperre wie `gmail`). Ohne
  `[zuordnung] ab` endet er mit Exit 0 und einem Hinweis, ohne Gmail oder Archiv anzufassen.
- **Offene Zahlungen:** `zuordnung.lies_offene_zahlungen(bewegungen.sqlite, ab=[zuordnung] ab, bis=heute)` (erledigt, EUR,
  Betrag ≠ 0, weder zugeordnet noch „Kein Beleg nötig“ noch DATEV-gedeckt). Zahlungen, deren Gegenpartei leer ist oder einen
  Zahlungsdienst nennt (`zuordnung.ZAHLUNGSDIENSTE`), werden nicht gezielt gesucht.
- **Belegquelle je Gegenpartei** (ohne #158, Tech-Lead-Entscheidung im Intake): Paare aus Tabelle `zuordnung`
  (finom_id, sha256) → Index-Eintrag mit `quelle == "gmail"` → `quell_info.von` → Adresse per `email.utils.parseaddr`,
  klein geschrieben; Schlüssel ist `erkennung.normiert(gegenpartei)` der zugeordneten Zahlung (wie `lerne_namen`).
  Eine Adresse, die zu mehr als einer Gegenpartei gehört (Weiterleitung, Zahlungsdienst, eigene Adresse), zählt nicht.
  Die Ableitung ist eine reine Funktion (Paare, Transaktionen, Index → Adressen je Gegenpartei), damit #158 sie übernehmen kann.
- **Suche je Zahlung:** `from:(<a1> OR <a2> …) -in:sent -in:drafts -in:spam -in:trash after:<Zahltag − 61 Tage>
  before:<Zahltag + 9 Tage>`, ohne Label-Filter. Das Fenster folgt der Zuordnung (`VOR, NACH = 7, 60`: Belegdatum
  60 Tage vor bis 7 Tage nach dem Zahltag) mit je einem Tag Puffer, weil Gmail `after:`/`before:` in US-Pazifikzeit rechnet (#153).
  Anhänge über `has:attachment`; ist `suche_mail` gesetzt, zusätzlich Mails ohne Anhang mit derselben Absender- und
  Zeitbedingung (`-has:attachment`), damit die Mailtext-Erkennung (#154) greift.
- **Aufnahme:** `gmail.importiere(...)` mit fertiger Suche und `seit=None`, dieselben `regeln`, `bestand`, `weglassen` und
  danach `vorlage.aktualisiere`: erkannte Belege ins Archiv, Unklares zu den offenen Anhängen, Weggelassenes bleibt weggelassen,
  schon Archiviertes zählt als „schon vorhanden“. Keine Relevanzstufe im Befehl; das erledigt der spätere Schritt
  `belege relevanz` im selben Lauf für alle offenen Anhänge.
- **Wiederholung begrenzen:** Zustand `nachsuche` in `zustand.json`: je finom_id die schon durchsuchten Adressen. Eine Zahlung
  wird erneut durchsucht, solange heute ≤ Zahltag + 8 Tage ist (es können noch Mails eintreffen) oder sobald eine neue Adresse
  für ihre Gegenpartei hinzukommt (dann nur mit den neuen Adressen). Einträge für Zahlungen, die nicht mehr offen sind, entfallen.
  `gmail_letzter_lauf` bleibt unberührt.
- **Täglicher Lauf:** `timeout 30m "$BELEGE" nachsuchen --ohne-browser` zwischen `finom` und `zuordnen`; ein Fehler (Gmail
  nicht erreichbar, Anmeldung fehlt) bricht den Lauf ohne Erfolgsstempel ab wie bei `gmail`.
- **Protokoll nur Zahlen:** „N offene Zahlungen, M mit bekannter Quelle, K durchsucht, X Mails, Y neu archiviert, Z offen
  vorgemerkt“, nie Absender, Betreff, Beträge oder Gegenparteien.
- ADR-0024 hält die Entscheidung fest (gezielte Nachsuche je Zahlung, Quelle aus den Paaren abgeleitet; Alternative: Quelle
  erst mit #158 speichern, würde bei Übernahme die Ableitung ersetzen).

## Acceptance Criteria

- **AC-1:** Given erfundene Paare, bei denen zwei Belege der Gegenpartei „Beispiel Hosting GmbH“ aus Mails von `rechnung@beispiel-hosting.test` stammen / When die Quelle abgeleitet wird / Then liefert sie für diese Gegenpartei genau diese Adresse, Belege aus anderen Quellen als `gmail` zählen nicht.
- **AC-2:** Given eine Absenderadresse, deren Belege zu zwei verschiedenen Gegenparteien gehören (Weiterleitung) / When die Quelle abgeleitet wird / Then fehlt diese Adresse bei beiden Gegenparteien.
- **AC-3:** Given eine offene Zahlung an „Beispiel Hosting GmbH“ am 2026-03-10 mit bekannter Adresse / When `nachsuchen` läuft / Then fragt das Fake-Postfach genau `from:(rechnung@beispiel-hosting.test)` mit `after:2026/01/08` und `before:2026/03/19` ohne Label-Filter ab.
- **AC-4:** Given im Fake-Postfach liegt dazu eine ungekennzeichnete Mail mit erkennbarer Rechnung und eine mit unklarem Anhang / When `nachsuchen` läuft / Then liegt die Rechnung im Archiv (`quelle=gmail`) und der unklare Anhang unter den offenen Anhängen.
- **AC-5:** Given ein Anhang ist schon archiviert oder weggelassen / When `nachsuchen` ihn findet (auch wiederholt) / Then entsteht kein zweiter Archiv-, Index- oder Merklisten-Eintrag und die Entscheidung bleibt.
- **AC-6:** Given eine offene Zahlung, deren Fenster abgelaufen ist (heute > Zahltag + 8) und deren Adressen schon durchsucht sind / When `nachsuchen` erneut läuft / Then stellt es für sie keine Anfrage; kommt eine neue Adresse hinzu, sucht es nur mit dieser.
- **AC-7:** Given offene Zahlungen ohne bekannte Quelle, mit leerer Gegenpartei oder an einen Zahlungsdienst / When `nachsuchen` läuft / Then stellt es für sie keine Anfrage.
- **AC-8:** Given `[zuordnung] ab` fehlt / When `nachsuchen` startet / Then endet es mit Exit 0 und Hinweis, ohne Gmail, Archiv oder Zustand anzufassen.
- **AC-9:** Given `--trocken` / When `nachsuchen` läuft / Then wird nichts archiviert und kein Zustand gespeichert; die vorgesehenen Funde werden nur gezählt.
- **AC-10:** Given der tägliche Lauf / When er läuft / Then ruft er `nachsuchen` nach `finom` und vor `zuordnen` auf; scheitert `nachsuchen`, gibt es keinen Erfolgsstempel.
- **AC-11:** Given ein Lauf von `nachsuchen` / When er sein Protokoll schreibt / Then enthält es nur Zahlen, keine Adresse, keinen Betreff, keinen Betrag und keine Gegenpartei.
- **AC-12 (nachgelagert):** Given der ausgelieferte Stand auf dem Server / When `belege nachsuchen` einmal läuft / Then endet es erfolgreich; das Ergebnis steht qualitativ (ohne Zahlen und Namen) als Kommentar an #159.

## Was darf sich nicht ändern

- Archiv wird nie geändert oder gelöscht, Gmail nur gelesen (`gmail.readonly`).
- `belege gmail`, seine Suche und `gmail_letzter_lauf` bleiben unverändert; ebenso Zuordnungsregeln und `bewegungen.sqlite` (nur lesend).

## Nicht dabei

Anzeige und Ändern der Belegquelle in der Web-App (#158), Rechnungen hinter Links (#154 Schritt B), Recherche durch Claude (#173),
Zahlungen in Fremdwährung (zählen nicht als offene Zahlung, wie bisher).

## Scope

App-Code rund 150 Zeilen: neu `src/belege/eingang/nachsuche.py` (Quelle ableiten, Suche bauen, Wiederholung), `src/belege/cli.py`
(Befehl `nachsuchen`), `scripts/taeglicher-lauf.sh` (eine Zeile). Dazu `README.md`, `docs/einrichtung.md` (ein Absatz), ADR-0024.
Keine neue Abhängigkeit, keine neue Berechtigung, kein neuer Konfigurationsschlüssel, neuer Zustandsschlüssel `nachsuche`.

## Test Plan

`tests/test_nachsuche.py` mit erfundenen Zahlungen, Paaren und dem Fake-Gmail-Dienst aus `tests/test_gmail.py`: AC-1 bis AC-9, AC-11.
`tests/test_taeglicher_lauf.py`: AC-10. Zuerst rot, dann grün; danach Lauf von test_nachsuche, test_gmail, test_cli,
test_vorlage, test_zuordnung, test_taeglicher_lauf.

## Definition of Done

Alle AC belegt, betroffene Tests grün, Ablauf lokal mit erfundenen Daten durchgespielt (`belege nachsuchen` mit Fake-Dienst, Fund
danach in der Web-App als offener Anhang sichtbar), ausgeliefert, Lauf auf dem Server einmal erfolgreich, Kommentar an #159.
