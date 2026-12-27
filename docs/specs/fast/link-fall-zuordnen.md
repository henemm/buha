# Mini-Spec: Link-Fall beim Archivieren und Zuordnen nur mit der Rechnung aus dem Link

Issue: #249 (Teil von #152, Epic #14, Folge von #235). Workflow: `link-fall-zuordnen`. Schritt 1 von 2; die Reparatur schon archivierter Mails ist Schritt 2 in #278 (aufgeteilt wegen der Grenze je Änderung). Regeln statt Modell: Linkadresse, Antworttyp und die bestehende Belegerkennung entscheiden wie in #235 (ADR-0034); ohne Modell geht es, weil dieselben Regeln schon im täglichen Lauf tragen.

## Problem und Ziel

Archivieren und Zuordnen legen einen offenen Fund heute unverändert ins Archiv (#167, #206). Ist der Fund eine Mail ohne Anhang mit Rechnungslink („Rechnung per Link, nicht geladen“ oder ein späterer Link-Grund aus #235), landet nur die `.eml` im Archiv, die Rechnung fehlt dem Steuerbüro. Danach gilt: Ein Link-Fall kommt nur zusammen mit der Rechnung aus dem Link ins Archiv; bei einer Zuordnung gehört die geladene Rechnung zur Zahlung. Lässt sich keine Rechnung laden, wird abgelehnt und die Mail bleibt offen.

## Scope

App-Code rund 120 Zeilen in fünf Dateien: `src/belege/eingang/gmail.py` (gemeinsame Hilfe `mit_link`, aus `_per_link` gebaut), `src/belege/vorlage.py` (`archiviere` mit Parameter `linkabruf`), `src/belege/dienst.py` (`_archivieren`, `_zuordnen`, App-Schlüssel für den Abruf, Fehlerwort `link`), `src/belege/texte_de.py` (Fehlertexte Web-App und Konnektor), `src/belege/web/app.js` (Fehlerwort `link` zeigt den Text samt Grund). Dazu ADR-0035 und Doku. `cli.py` (`belege entscheiden --nimm`) übergibt `linkabruf.lade` mit einer Zeile. Keine neue Abhängigkeit, kein neuer Konfigurationsschlüssel, keine Änderung am Archivformat oder an der Zuordnungs-Tabelle.

Nicht dabei: Reparatur schon archivierter Mails (#278), Anmelden in Kundenportalen, Anzeige im Viewer, Änderungen am täglichen Lauf.

## Festlegungen

- **Link-Fall:** ein Fund mit Teil `mail` (Mail ohne Anhang), dessen Text mindestens einen Rechnungslink nach `erkennung.rechnungslinks` (#235) enthält. Anhänge und Mails ohne Rechnungslink laufen wie bisher.
- **Gemeinsame Hilfe** `gmail.mit_link(fund, linkabruf, regeln, bekannt) -> (link_fund | None, grund)`: dieselbe Logik wie `_per_link` im täglichen Lauf (erste Datei, die die Erkennung als BELEG einstuft; sonst der Grund zum ersten Link); der tägliche Lauf nutzt sie unverändert weiter.
- **Archivieren** (Knopf „Archivieren“, `belege entscheiden --nimm`, Konnektor-Werkzeug `archivieren`): erst die Rechnung laden, dann Datei (`quell_id <mail_id>/link`) und Mail (`<mail_id>/mail`) archivieren, in dieser Reihenfolge wie im täglichen Lauf; danach ist der Eintrag aus der Merkliste gestrichen.
- **Zuordnen** (Knopf „Zuordnen“, Hinweis-Vorschläge an Zahlung und Anhang, Postfach-Fund nach #177/#247): Der Abruf läuft vor der Schreib-Transaktion (in der Sperre des Laufs, nie innerhalb der Datenbank-Transaktion). Der Zahlung zugeordnet wird die Prüfsumme der geladenen Datei, nicht die der Mail; `ablegen` archiviert Datei und Mail. Die Antwort nennt Name und Prüfsumme der geladenen Datei. Gehört die Datei schon einer anderen Zahlung: 409 „vergeben“ wie bisher.
- **Keine Rechnung ladbar** (Link nicht erreichbar, nur im Kundenportal, führt zu keiner Rechnung, Link-Datei kein Beleg): Ablehnen mit Status 422, Fehlerwort `link` und dem genauen Grund aus #235 (`grund`); nichts wird archiviert, nichts zugeordnet, die Mail bleibt offen und unverändert in der Merkliste. Begründung: das Archiv ist unveränderbar, eine allein archivierte Mail wäre genau der Fehler; die Rechnung kann der Nutzer selbst herunterladen und an der Zahlung nachreichen (#85).
- **Ausnahme:** trägt die Mail selbst Betrag und Nummer (`erkennung.BETRAG` und `MAIL_NUMMER`), ist sie selbst ein Beleg; scheitert dann der Abruf, wird die Mail wie bisher allein archiviert bzw. zugeordnet.
- **Sichtbare Texte (neu, wörtlich):**
  - Web-App (`link.fehler`): „Die Rechnung hinter dem Link ließ sich nicht laden: {grund}. Die Mail bleibt offen. Lade die Rechnung selbst herunter und reiche sie an der Zahlung nach.“
  - Konnektor (`konnektor.fehler.link`): derselbe Text.
- **Ohne `linkabruf`** (Vorgabe von `vorlage.archiviere`) bleibt alles wie bisher; der Dienst setzt `linkabruf.lade`, Tests setzen einen erfundenen Abruf.

## Acceptance Criteria

- **AC-1:** Given ein offener erfundener Link-Fall (Mail „Ihre Quittung“ ohne Betrag mit Link `https://shop.example/receipts/abc/download`) und ein Abruf, der ein erkennbares Rechnungs-PDF liefert / When der Nutzer „Archivieren“ wählt (`POST /api/aufgaben/<h>/archivieren`) / Then liegen im Archiv das PDF (`<mail_id>/link`) und die Mail (`<mail_id>/mail`), und der Eintrag ist nicht mehr in der Merkliste.
- **AC-2:** Given derselbe Link-Fall und eine offene erfundene Zahlung / When der Nutzer ihn der Zahlung zuordnet (`POST /api/zahlungen/<z>/zuordnen`) / Then sind PDF und Mail archiviert, der Zahlung ist die Prüfsumme des PDFs zugeordnet (nicht die der Mail), und die Antwort nennt den Namen des PDFs.
- **AC-3:** Given derselbe Link-Fall als Hinweis-Vorschlag „zuordnen“ an einer Zahlung / When der Nutzer den Vorschlag übernimmt (`POST /api/zahlungen/<z>/hinweis/<nr>/uebernehmen`) / Then gilt dasselbe wie in AC-2.
- **AC-4:** Given ein Link-Fall, dessen Link nur eine Anmeldeseite liefert (oder nicht erreichbar ist, oder ein PDF, das kein Beleg ist) / When der Nutzer archiviert oder zuordnet / Then antwortet der Dienst mit 422, Fehlerwort `link` und dem Grund (etwa „Rechnung nur im Kundenportal“), nichts ist archiviert oder zugeordnet, und der Eintrag ist weiter offen.
- **AC-5:** Given ein Link-Fall, dessen Link nicht ladbar ist / When das Konnektor-Werkzeug `archivieren` ihn archivieren soll / Then meldet das Werkzeug den Text „Die Rechnung hinter dem Link ließ sich nicht laden: <Grund>. …“, und nichts ist archiviert.
- **AC-6:** Given ein Link-Fall mit nicht ladbarem Link / When die Web-App die Ablehnung beim Archivieren oder Zuordnen anzeigt / Then steht dort der neue Text samt Grund, nicht „Verbindung“ (UI-Test im Browser).
- **AC-7:** Given eine erfundene Mail mit Rechnungslink, die selbst Betrag und Nummer trägt, und ein nicht ladbarer Link / When der Nutzer archiviert / Then wird die Mail allein archiviert wie bisher.
- **AC-8:** Given ein offener PDF-Anhang oder eine Mail ohne Rechnungslink / When der Nutzer archiviert oder zuordnet / Then wird kein Link abgerufen, und das Ergebnis ist dasselbe wie bisher.
- **AC-9:** Given ein Link-Fall, dessen geladene Datei schon einer anderen Zahlung gehört / When der Nutzer ihn zuordnet / Then antwortet der Dienst mit 409 „vergeben“, und nichts wird archiviert.
- **AC-10:** Given ein Link-Fall mit ladbarer Rechnung / When `belege entscheiden --nimm <kennung>` läuft / Then sind Datei und Mail archiviert wie in AC-1.
- **AC-11:** Given ein erfundener Link-Fall, der nicht in der Merkliste steht, sondern als Postfach-Fund eines Hinweis-Vorschlags (#247, `mail_id`) kommt / When der Nutzer den Vorschlag „zuordnen“ übernimmt / Then gilt dasselbe wie in AC-2, und bei nicht ladbarem Link dasselbe wie in AC-4.

## Was darf sich nicht ändern

Täglicher Lauf und Nachsuche (#235 samt `_per_link`-Verhalten), Anhang-Archivieren, Weglassen und Zurückholen, Nachreichen (#85), DATEV-Zuordnung (#198), Zuordnung archivierter Belege ohne Zahlung, Archiv-Hash und Doppelschutz, Sperre des Laufs.

## Test Plan

`tests/test_vorlage.py` AC-1, AC-7, AC-8 (Archivieren mit erfundenem Abruf); `tests/test_dienst.py` AC-1 bis AC-4, AC-8, AC-9, AC-11 (Fake-Gmail, Fake-Abruf, Fake-Archiv); `tests/test_konnektor.py` AC-5; `tests/test_cli.py` AC-10; UI-Test (Playwright, erfundene Daten) AC-6. Nur erfundene Mails und Adressen (`.example`), zuerst rot, dann grün; danach test_vorlage, test_dienst, test_konnektor, test_cli, test_gmail, test_linkabruf.

## Definition of Done

AC-1 bis AC-11 belegt, betroffene Tests grün, Ablauf lokal im Dienst mit erfundener Mail und lokalem Fake-Link durchgespielt (Archivieren, Zuordnen, Ablehnung), ADR-0035 geschrieben, ausgeliefert und im Dienst auf dem Server eingeschaltet. Issue bleibt bis zur Reparatur (#278) als Vorgänger verlinkt; geschlossen nach Auslieferung dieses Schritts.
