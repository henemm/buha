# Mini-Spec: Hinweis zu einer Zahlung, Feld, Verlauf und Vorschlag in der Web-App (#208)

Teil von #204, Schritt 1b. Baut auf #205 (Regel, Speicher, Schnittstelle) und #206 (Claude deutet im Hintergrund, Rückfrage, Stand `ungedeutet`, Aktion `zuordnen`) auf. **Diese Spec: nur die sichtbare Bedienung in der Aufgabenseite.** Gewählt ist Entwurf A „Gespräch oben“ (PO über Leitstand, 27.12.2026; Vorschau, Entscheidung und Wortlaut im Issue #208). Grundlage ist der neue Aufbau der Aufgabenseite aus #202 (Reiter „Anhänge / Zahlungen“, PR 214): Die Umsetzung beginnt erst, wenn #202 im Hauptstand ist, und setzt darauf auf.

## Ziel

Im Detail einer Zahlung ohne Beleg steht direkt unter den Angaben der Kasten „Hinweis an Claude“. Dort schreibt der Betreiber einen Satz zur Zahlung, sieht den Verlauf als kurzes Gespräch, beantwortet Rückfragen im selben Feld und übernimmt oder verwirft einen Vorschlag mit einem Klick. Die Liste zeigt je Zahlung, wo Claude gerade steht. Nichts wird ohne „Übernehmen“ ausgeführt.

## Scope

App-Code geschätzt 230 Zeilen in 4 Dateien: `src/belege/web/app.js` (Kasten zeichnen, Senden, Übernehmen, Verwerfen, Stand-Marke in der Listenzeile, Nachsehen während „wartet“), `src/belege/web/index.html` (Kasten im Zahlungsdetail), `src/belege/web/app.css` (Kasten, Gesprächszeilen, Vorschlagskarte, Rückfrage, Marken), `src/belege/texte_de.py` (sichtbare Texte, Schlüssel `zhinweis.*`). Tests: `tests/test_oberflaeche.py` (UI-Tests, Playwright). Keine Änderung an Dienst, Regel oder Claude-Anbindung; keine neue Abhängigkeit. Nicht dabei: offene Anhänge (#207), Handy-Darstellung über das hinaus, was die Seite heute schon schmal kann.

## Festlegungen

- **Ort:** Kasten `#hinweisKasten` im Zahlungsdetail direkt nach `#zahlungAngaben`, vor „Passt einer dieser Belege?“. Er erscheint bei jeder offenen Zahlung, auch ohne Einträge. Leserecht kennt die Seite nicht vorab; wie bei den vorhandenen Knöpfen meldet ein Schreibversuch auf der Abnahme-Instanz (403 `nur-lesen`) den Text „fehler.nur_lesen“.
- **Daten:** aus der Aufgabenliste wie geliefert: `hinweis_stand` und `hinweise` (`nr, art, text, aktion, zeitpunkt`, älteste zuerst, ohne `fehler`). Antworten der Schreibwege (`{stand, verlauf}`) ersetzen beides für diese Zahlung, ohne die ganze Seite neu zu laden.
- **Kopf:** „Hinweis an Claude“, rechts die Stand-Marke (siehe unten), ohne Stand keine Marke.
- **Verlauf** als Gesprächszeilen, Zeit in deutscher Ortszeit `TT.MM. HH:MM`:
  - `hinweis` → Kopf „Du · {zeit}“, darunter der Text.
  - `antwort` → Kopf „Du · {zeit} · Antwort“.
  - `rueckfrage` → Kopf „Claude · {zeit} · Rückfrage“, Zeile orange hervorgehoben.
  - `vorschlag` → Kopf „Claude · {zeit} · Vorschlag“, wenn `aktion.von == "claude"`, sonst „Vorschlag · {zeit}“; darunter die Begründung. Bei Aktion `zuordnen` Dateiname und Verweis „Ansehen“ (neues Fenster, derselbe Dateiweg wie in der Vorschlagsliste je `quelle`: Postfach und DATEV über `…/fund/{sha256}/datei`, Beleg über `/api/belege/…`, Anhang über `/api/aufgaben/…`). Ist der Vorschlag der jüngste Eintrag (Stand `vorschlag`), ist die Zeile als Karte hervorgehoben und trägt die Knöpfe „Übernehmen“ und „Verwerfen“; ältere Vorschläge ohne Knöpfe.
  - `entscheidung` → leise Zeile „Übernommen · {zeit}“ bzw. „Verworfen · {zeit}“.
  - Stand `wartet` → zusätzlich am Ende die gestrichelte Zeile „Claude liest den Hinweis. Du kannst weiterarbeiten, der Vorschlag erscheint hier.“
  - Stand `ungedeutet` → zusätzlich am Ende „Claude konnte den Hinweis nicht deuten. Schreib ihn anders oder entscheide unten selbst.“
  - Texte aus Hinweis, Antwort, Rückfrage und Begründung werden immer als Text gesetzt, nie als HTML.
- **Feld und Knopf** (Textfeld, höchstens 500 Zeichen, Knopf gesperrt, solange es leer ist oder eine Anfrage läuft; Enter mit Befehlstaste sendet):
  - Stand `rueckfrage` → Platzhalter „Deine Antwort an Claude …“, Knopf „Antworten“.
  - Stand `wartet` → „Weiterer Hinweis …“, Knopf „Senden“.
  - Stand `vorschlag` → „Anderer Hinweis …“, Knopf „Senden“.
  - ohne Stand, `erledigt`, `verworfen`, `ungedeutet` → „Hinweis an Claude …“, Knopf „Senden“.
  - Darunter immer: „Claude deutet deinen Hinweis im Hintergrund. Ausgeführt wird nichts, bevor du „Übernehmen“ klickst.“
  - Senden geht an `POST /api/zahlungen/{finom_id}/hinweis` mit `{"text": …}`; der Dienst entscheidet selbst, ob es eine Antwort ist. Nach Erfolg ist das Feld leer und der Verlauf aus der Antwort gezeichnet.
- **Übernehmen / Verwerfen:** `POST …/hinweis/{nr}/uebernehmen` bzw. `…/verwerfen`. Ist die Zahlung danach nicht mehr offen (Aktion `kein-beleg` oder `zuordnen`), verhält sich die Seite wie nach dem Knopf „Kein Beleg nötig“ bzw. „Zuordnen“: die Zeile fällt weg, die nächste Zahlung ist gewählt, die vorhandene Rückmeldeleiste erscheint; mit `immer` wird die Liste neu geladen wie dort. Bei `quelle` bleibt die Zahlung, der Verlauf zeigt „Übernommen“, die Belegquelle steht im Kasten „Belegquelle“ wie nach dem Knopf „Hinzufügen“. Verwerfen zeichnet nur den Verlauf neu.
- **Stand-Marke in der Listenzeile** neben dem Datum (Reiter „Zahlungen“): `vorschlag` → „Vorschlag“ (grün), `rueckfrage` → „Rückfrage“ (orange), `wartet` → „Claude liest …“ (grau), `ungedeutet` → „Nicht gedeutet“ (grau); `erledigt`, `verworfen` und ohne Stand → keine Marke. Dieselbe Marke im Kopf des Kastens.
- **Nachsehen während „wartet“:** Solange in der Liste eine Zahlung auf `wartet` steht und die Seite sichtbar ist, holt die Seite alle 10 Sekunden die Aufgabenliste und übernimmt nur `hinweis_stand` und `hinweise` der vorhandenen Zahlungen (Kasten und Marken neu, Feld, Auswahl und andere Eingaben bleiben unberührt). Ohne `wartet` oder bei verdeckter Seite ruht es.
- **Fehler** als Meldung im Kasten (Muster wie `zahlungMeldung`): 0 → Verbindung, 403 → nur lesen, 409 `lauf` bzw. ohne Fehlerwort → „anhang.fehler.lauf“, 409 `nicht-offen` → Liste neu laden (der Vorschlag ist überholt), 404 → Liste neu laden, 410 → „zuordnen.fehler.weg“, 400 `ohne-namen`/`name-zu-lang`/`zu-viele` → vorhandene Texte der Belegquelle bzw. „fehler.unerwartet“, 503 → „zahlung.fehler.datenbank“. Der Text im Feld bleibt bei einem Fehler stehen.
- **Texte** nur im Textkatalog (`texte_de.py`), in der Web-App kein Wortlaut. Neue Schlüssel unter `zhinweis.` (der Schlüssel `zahlung.hinweis` ist schon vergeben).
- Desktop zuerst (1440 × 900, ADR und Memory „BuHa Desktop zuerst“); schmal muss der Kasten nur lesbar und bedienbar bleiben. Keine echten Belegdaten in Tests, Doku oder Bildern; Beispiele erfunden.

## Acceptance Criteria

- **AC-1:** Given eine offene Zahlung ohne Hinweis und Schreibrecht / When sie im Reiter „Zahlungen“ gewählt wird / Then steht direkt unter den Angaben der Kasten „Hinweis an Claude“ ohne Marke, mit Feld „Hinweis an Claude …“, gesperrtem Knopf „Senden“ und dem Satz „Claude deutet deinen Hinweis im Hintergrund. Ausgeführt wird nichts, bevor du „Übernehmen“ klickst.“
- **AC-2:** Given der Betreiber schreibt „Steuervorauszahlung, braucht keinen Beleg“ (erfunden) und klickt „Senden“ / Then zeigt der Verlauf „Du · {zeit}“ mit dem Text und darunter die hervorgehobene Karte „Vorschlag · {zeit}“ mit der Begründung der Regel und den Knöpfen „Übernehmen“ und „Verwerfen“; Kopf und Listenzeile tragen die Marke „Vorschlag“; das Feld ist leer mit „Anderer Hinweis …“.
- **AC-3:** Given ein offener Vorschlag `kein-beleg` / When „Übernehmen“ / Then verschwindet die Zahlung aus der Liste wie nach „Kein Beleg nötig“, die nächste ist gewählt; When stattdessen „Verwerfen“ / Then bleibt die Zahlung, der Verlauf endet mit „Verworfen · {zeit}“, keine Marke, keine Knöpfe mehr, Feld „Hinweis an Claude …“.
- **AC-4:** Given ein Hinweis ohne Regeltreffer („Gehört zur Rechnung vom 3.12. im Postfach“) / When gesendet / Then zeigt der Kasten die gestrichelte Zeile „Claude liest den Hinweis. Du kannst weiterarbeiten, der Vorschlag erscheint hier.“, Marke „Claude liest …“ in Kopf und Liste, Feld „Weiterer Hinweis …“; When der Dienst inzwischen einen Vorschlag von Claude `zuordnen` gespeichert hat / Then erscheint er ohne Neuladen der Seite innerhalb des nächsten Nachsehens als Karte „Claude · {zeit} · Vorschlag“ mit Dateiname und „Ansehen“, und ein halb geschriebener Text im Feld bleibt stehen.
- **AC-5:** Given der jüngste Eintrag ist eine Rückfrage von Claude (erfunden) / Then ist sie als „Claude · {zeit} · Rückfrage“ orange hervorgehoben, Marke „Rückfrage“, Feld „Deine Antwort an Claude …“ mit Knopf „Antworten“; When der Betreiber antwortet / Then steht seine Zeile „Du · {zeit} · Antwort“ im Verlauf und der Stand ist „Claude liest …“.
- **AC-6:** Given ein Vorschlag `zuordnen` von Claude / When „Übernehmen“ / Then ist der Beleg zugeordnet und die Zahlung verschwindet wie nach dem Knopf „Zuordnen“; „Ansehen“ öffnet die Datei des Kandidaten über denselben Weg wie die Vorschlagsliste.
- **AC-7:** Given Stand `ungedeutet` / Then Marke „Nicht gedeutet“ und Zeile „Claude konnte den Hinweis nicht deuten. Schreib ihn anders oder entscheide unten selbst.“; ein neuer Hinweis ist möglich.
- **AC-8:** Given ein Hinweistext mit `<b>` oder `<script>` (erfunden) / Then erscheint er im Verlauf wörtlich als Text. Given Senden scheitert (Lauf belegt die Datenbank) / Then steht die Meldung „Der tägliche Lauf arbeitet gerade. …“ im Kasten und der Text bleibt im Feld; Given `…/uebernehmen` antwortet 409 `nicht-offen` / Then wird die Liste neu geladen und zeigt den aktuellen Stand.
- **AC-9:** Given die Abnahme-Instanz (nur lesen) / When „Senden“ / Then steht die Meldung für „nur lesen“ im Kasten und nichts ist gespeichert. Given eine Zahlung ohne Hinweis / Then ändern sich Anhänge, Vorschlagsliste, Belegquelle, Nachreichen und „Kein Beleg nötig?“ nicht.

## Was darf sich nicht ändern

- Schnittstellen, Regel und Hintergrundarbeit aus #205/#206; die vorhandenen Knöpfe des Zahlungsdetails und ihre Wege; der Aufbau der Aufgabenseite aus #202 (Reiter, getrennte Rollflächen, Tastenkürzel). Nichts wird ohne „Übernehmen“ ausgeführt.

## Test Plan

`tests/test_oberflaeche.py` (Playwright, Chromium und WebKit wie die vorhandenen Tests, Dienst mit erfundenen Zahlungen und Einträgen in `zahlung_hinweis`; Claude-Ergebnisse als direkt gespeicherte Einträge, nie das echte `claude`): AC-1 bis AC-9, AC-4 mit verkürztem Nachseh-Abstand. Zuerst rot, dann grün; danach Lauf von `test_oberflaeche` und `test_dienst`.

## Definition of Done

Alle AC belegt, betroffene Tests grün; lokal gestarteter Dienst mit erfundener Zahlung im Browser als Nutzer durchgespielt (Hinweis → Vorschlag → Verwerfen; Hinweis → wartet → Rückfrage → Antwort → Vorschlag → Übernehmen), helle Bildschirmfotos als Nachweis im Issue; ausgeliefert und auf dem Server aktiv.
