# Mini-Spec: Funde der Belegrecherche im Kasten „Passt einer dieser Belege?“ zeigen und zuordnen (#177, Schritt 2 der Belegrecherche)

Teil von Epic #152, folgt auf #173 (Recherche und Speicher, ADR-0029) und baut auf dem Kasten aus #167 und #170 (ADR-0025) auf. Spec der Recherche: `docs/specs/eingang/beleg-recherche.md`, Folgeschritt 2. Zugeordnet wird über denselben Weg `POST /api/zahlungen/{id}/zuordnen` mit Regel `manuell`; es gibt keinen zweiten Schreibweg.

## Ziel

Hat die Belegrecherche (`belege recherche`, Tabelle `recherche`) zu einer offenen Zahlung etwas gefunden, sieht der Betreiber das im Kasten der Zahlung: mit Sicherheit (0 bis 100), Begründung und Fundort. Je nach Stufe:

- **sicher:** gekennzeichnet und ganz oben, ein Klick „Zuordnen“.
- **mittel:** Vorschlag mit Sicherheit und Begründung, ein Klick „Zuordnen“.
- **schwach** und **nicht gefunden:** nur ein Hinweis mit dem nächsten Schritt („Rechnung über den Link abrufen“, „beim Lieferanten anfordern“, „im Portal abrufen“), ohne Zuordnen-Knopf.

Auch ein Fund aus dem Postfach, der nicht in der Merkliste steht, lässt sich zuordnen: BuHa holt die Datei beim Zuordnen aus Gmail, legt sie unverändert ins Archiv und ordnet sie zu. Es wird nichts von selbst abgelegt, abgelehnt oder eingeschaltet.

## Festlegungen

- **Quelle der Anzeige:** Je Zahlung zählt die neueste Zeile in `recherche` (nur lesend; fehlt die Tabelle oder ist die Datenbank unlesbar, gibt es keine Funde). Ist `[recherche] aktiv = false`, zeigt BuHa nichts davon, auch wenn alte Zeilen da sind.
- **Stufe** steht in der Zeile (`sicher`, `mittel`, `schwach`); solange `schwelle_sicher` und `schwelle_mittel` leer sind, ist jeder Fund `schwach`, also nur ein Hinweis. Die Oberfläche rechnet die Stufe nie neu.
- **Veraltete Funde fehlen:** Ein Fund, dessen Datei inzwischen einer Zahlung gehört, in der Merkliste weggelassen ist oder zur Zahlung schon zugeordnet wurde, wird nicht gezeigt.
- **Ein Beleg, eine Zeile:** Nennt ein Fund einen Beleg, der schon als Regel-Vorschlag (`zuordnung.vorschlaege`) oder als Kandidat (offener Anhang, Mail, Archiv) bekannt ist, trägt dieselbe Zeile zusätzlich die Angaben der Recherche (kein Doppel). Nur ein reiner Postfach-Fund bekommt eine eigene Zeile; sie zeigt Begründung und Fundort („Im Postfach gefunden“), weil BuHa von ihm sonst nichts gespeichert hat.
- **Reihenfolge im Kasten:** sicher, dann die Regel-Vorschläge, dann mittlere Funde; der Hinweis steht unter den Zeilen. Die Regel-Vorschläge bleiben höchstens drei; Funde kommen dazu.
- **Zuordnen eines Postfach-Funds:** Nur für einen Fund der Stufe `sicher` oder `mittel`, der in der neuesten Zeile dieser Zahlung steht (andere Prüfsummen: 404). BuHa holt die Datei mit `gmail.hole(mail_id, sha256)`, legt sie wie beim Archivieren aus der Merkliste ab (`vorlage.nimm_fund`, nur ergänzen) und ordnet sie zu, in derselben Schreib-Transaktion wie bisher (`nachreichen(ablegen=…, regel="manuell")`). Die Merkliste bleibt unverändert. Mail nicht mehr im Postfach: 410 `weg`; Gmail oder Archiv nicht erreichbar: 503 `postfach` bzw. `archiv`; dann bleibt die Zahlung offen.
- **Ansehen eines Postfach-Funds:** `GET /api/zahlungen/{finom_id}/fund/{sha256}/datei` liefert die Datei unverändert aus Gmail (nur für Funde der neuesten Zeile dieser Zahlung, sonst 404), archiviert nichts.
- **Texte (wörtlich, `texte_de.py`):** Marke „Sicher“; „Sicherheit {n} von 100“; Fundort „Im Postfach gefunden“; Hinweis bei schwachem Fund „Mögliche Rechnung, aber zu unsicher zum Zuordnen: {begruendung}“; Hinweis ohne Fund „Die Recherche hat keinen passenden Beleg gefunden.“; „Nächster Schritt: {schritt}“. Die Begründung steht als Zeile unter dem Titel.
- Keine echten Belegdaten in Code, Tests, Doku oder Issues.

## Acceptance Criteria

- **AC-1:** Given eine erfundene `recherche`-Tabelle mit mehreren Zeilen je Zahlung / When `recherche.lies_funde` liest / Then liefert sie je Zahlung nur die neueste Zeile, bei fehlender Tabelle oder unlesbarer Datenbank ein leeres Ergebnis, und schreibt nichts.
- **AC-2:** Given Zeilen mit `sicher`, `mittel` und `schwach` und `[recherche] aktiv = false` / When `GET /api/aufgaben` / Then tragen die Zahlungen keine Angaben der Recherche; mit `aktiv = true` erscheinen sie.
- **AC-3:** Given ein sicherer Fund auf einen offenen Anhang der Merkliste und zwei Regel-Vorschläge / When `GET /api/aufgaben` / Then steht der Fund als erster Vorschlag, trägt `recherche` mit Stufe, Sicherheit und Begründung, und der Beleg steht nicht doppelt (ist er auch Regel-Vorschlag, trägt dessen Zeile die Angaben).
- **AC-4:** Given ein mittlerer reiner Postfach-Fund (Prüfsumme nirgends sonst bekannt) / When `GET /api/aufgaben` / Then gibt es dazu eine Zeile mit Quelle `postfach`, Sicherheit und Begründung, nach den Regel-Vorschlägen.
- **AC-5:** Given ein schwacher Fund mit nächstem Schritt „Rechnung über den Link abrufen“ und eine zweite Zahlung mit `nicht_gefunden` und „beim Lieferanten anfordern“ / When `GET /api/aufgaben` / Then entsteht für beide kein Vorschlag, sondern ein Hinweis mit Stufe, Sicherheit (beim Fund), Begründung und nächstem Schritt.
- **AC-6:** Given ein Fund, dessen Datei inzwischen zugeordnet oder in der Merkliste weggelassen ist / When `GET /api/aufgaben` / Then fehlt der Fund (kein Vorschlag, kein Hinweis auf ihn).
- **AC-7:** Given ein mittlerer Postfach-Fund und ein `FakeGmail` mit der Mail / When `GET …/fund/{sha256}/datei` / Then kommt die Datei unverändert, es wird nichts archiviert; für eine fremde Prüfsumme, einen schwachen Fund oder eine nicht offene Zahlung: 404.
- **AC-8:** Given derselbe Fund / When `POST …/zuordnen` mit seiner Prüfsumme / Then liegt die Datei unverändert im Archiv, `zuordnung` hat genau eine neue Zeile mit Regel `manuell`, die Merkliste ist unverändert, die Zahlung ist nicht mehr offen.
- **AC-9:** Given ein Zuordnen für eine Prüfsumme, die kein Fund dieser Zahlung ist, für einen schwachen Fund, für eine Mail, die im Postfach nicht mehr liegt, und bei Gmail-Fehler / When `POST …/zuordnen` / Then 404, 404, 410 `weg` bzw. 503 `postfach`, und weder Archiv noch `zuordnung` ändern sich.
- **AC-10:** Given die Web-App (Desktop) mit erfundenen Daten und je einem sicheren, mittleren und schwachen Fund auf drei Zahlungen / When die Zahlungen nacheinander gewählt werden / Then zeigt der Kasten beim sicheren Fund die Marke „Sicher“ ganz oben, beim mittleren Sicherheit und Begründung, beim schwachen nur den Hinweis mit „Nächster Schritt: …“ ohne „Zuordnen“; ohne Funde sieht der Kasten aus wie bisher.
- **AC-11:** Given der sichere Fund eines reinen Postfach-Funds in der Web-App / When „Zuordnen“ geklickt wird / Then verschwindet die Zahlung, die Leiste zeigt „Beleg zugeordnet: {name}“, und das Archiv enthält die Datei.
- **AC-12:** Given die Texte der Recherche im Kasten / When der Katalog `texte_de.TEXTE` geprüft wird / Then stehen alle neuen Texte darin, und kein Text der Oberfläche enthält ein Git-, Test- oder Werkzeugwort.

## Was darf sich nicht ändern

- Das Archiv bleibt unveränderbar (GoBD): Originale werden nie geändert oder gelöscht; die Anzeige schreibt nichts; Ablegen nur über „Zuordnen“ mit Klick.
- `belege recherche`, die Tabelle `recherche` und `[recherche] aktiv = false` bleiben unverändert; der tägliche Lauf ruft die Recherche weiter nicht auf (#178).
- Regel-Vorschläge, Suche (#170), „Beleg nachreichen“ und „Kein Beleg nötig“ funktionieren wie bisher; nichts wird vorgewählt, abgelehnt oder von selbst abgelegt.
- Die App schlägt keine Stufe selbst vor: die Stufe kommt nur aus der Tabelle (Schwellen setzt die Messung, #175).

## Scope

App-Code: `src/belege/recherche.py` (`lies_funde`), `src/belege/dienst.py` (Anzeige in `aufgaben`, Weg `…/fund/{sha256}/datei`, Zuordnen eines Postfach-Funds), `src/belege/texte_de.py`, `src/belege/web/app.js`, `src/belege/web/app.css`. Geschätzt rund 150 Zeilen, fünf Dateien. Keine neuen Abhängigkeiten, Berechtigungen, Tabellen oder Konfigurationsschlüssel. Nicht dabei: Ablehnen (#179), Einschalten im täglichen Lauf (#178), DATEV-Funde (#176), Messung (#175), Selbst-Ablegen (#180).

## Alternative

Funde als eigener Kasten statt in der Liste der Vorschläge: verworfen, weil der Betreiber dann zwei Stellen für dasselbe prüft (ADR-0025: ein Kasten, ein Zuordnen-Weg). Kippen würde das, wenn Funde viel häufiger als Vorschläge würden und die Liste unübersichtlich machen.

## Definition of Done

Alle AC erfüllt, alle Tests grün, Durchlauf in der lokal gestarteten Web-App mit hellen Bildschirmfotos (erfundene Daten, mit Stand zum Commit), ADR-0029 um die Anzeige ergänzt, README aktualisiert, Stand im Issue.

## Test Plan

Rot zuerst: `tests/test_recherche.py` (AC-1), `tests/test_dienst.py` mit `zahlungen_client` und `FakeGmail` (AC-2 bis AC-9), `tests/test_oberflaeche.py` mit Playwright (AC-10, AC-11, AC-12). Dann umsetzen bis grün, `.venv/bin/pytest` komplett, Durchlauf mit hellen Bildschirmfotos. Alle Daten erfunden.
