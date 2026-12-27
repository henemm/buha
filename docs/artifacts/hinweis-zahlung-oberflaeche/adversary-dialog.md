# Adversary Dialog — hinweis-zahlung-oberflaeche
Spec: docs/specs/fast/hinweis-zahlung-oberflaeche.md
Datum: 2026-12-27 11:37

## Checkliste
- [x] **AC-1:** Given eine offene Zahlung ohne Hinweis und Schreibrecht / When sie im Reiter „Zahlungen“ gewählt wird / Then steht direkt unter den Angaben der Kasten „Hinweis an Claude“ ohne Marke, mit Feld „Hinweis an Claude …“, gesperrtem Knopf „Senden“ und dem Satz „Claude deutet deinen Hinweis im Hintergrund. Ausgeführt wird nichts, bevor du „Übernehmen“ klickst.“ — Beleg: AC-1 bis AC-9 haben je einen test_208_ac*-Test
- [x] **AC-2:** Given der Betreiber schreibt „Steuervorauszahlung, braucht keinen Beleg“ (erfunden) und klickt „Senden“ / Then zeigt der Verlauf „Du · {zeit}“ mit dem Text und darunter die hervorgehobene Karte „Vorschlag · {zeit}“ mit der Begründung der Regel und den Knöpfen „Übernehmen“ und „Verwerfen“; Kopf und Listenzeile tragen die Marke „Vorschlag“; das Feld ist leer mit „Anderer Hinweis …“. — Beleg: AC-1 bis AC-9 haben je einen test_208_ac*-Test
- [x] **AC-3:** Given ein offener Vorschlag `kein-beleg` / When „Übernehmen“ / Then verschwindet die Zahlung aus der Liste wie nach „Kein Beleg nötig“, die nächste ist gewählt; When stattdessen „Verwerfen“ / Then bleibt die Zahlung, der Verlauf endet mit „Verworfen · {zeit}“, keine Marke, keine Knöpfe mehr, Feld „Hinweis an Claude …“. — Beleg: AC-1 bis AC-9 haben je einen test_208_ac*-Test
- [x] **AC-4:** Given ein Hinweis ohne Regeltreffer („Gehört zur Rechnung vom 3.12. im Postfach“) / When gesendet / Then zeigt der Kasten die gestrichelte Zeile „Claude liest den Hinweis. Du kannst weiterarbeiten, der Vorschlag erscheint hier.“, Marke „Claude liest …“ in Kopf und Liste, Feld „Weiterer Hinweis …“; When der Dienst inzwischen einen Vorschlag von Claude `zuordnen` gespeichert hat / Then erscheint er ohne Neuladen der Seite innerhalb des nächsten Nachsehens als Karte „Claude · {zeit} · Vorschlag“ mit Dateiname und „Ansehen“, und ein halb geschriebener Text im Feld bleibt stehen. — Beleg: AC-1 bis AC-9 haben je einen test_208_ac*-Test
- [x] **AC-5:** Given der jüngste Eintrag ist eine Rückfrage von Claude (erfunden) / Then ist sie als „Claude · {zeit} · Rückfrage“ orange hervorgehoben, Marke „Rückfrage“, Feld „Deine Antwort an Claude …“ mit Knopf „Antworten“; When der Betreiber antwortet / Then steht seine Zeile „Du · {zeit} · Antwort“ im Verlauf und der Stand ist „Claude liest …“. — Beleg: AC-1 bis AC-9 haben je einen test_208_ac*-Test
- [x] **AC-6:** Given ein Vorschlag `zuordnen` von Claude / When „Übernehmen“ / Then ist der Beleg zugeordnet und die Zahlung verschwindet wie nach dem Knopf „Zuordnen“; „Ansehen“ öffnet die Datei des Kandidaten über denselben Weg wie die Vorschlagsliste. — Beleg: AC-1 bis AC-9 haben je einen test_208_ac*-Test
- [x] **AC-7:** Given Stand `ungedeutet` / Then Marke „Nicht gedeutet“ und Zeile „Claude konnte den Hinweis nicht deuten. Schreib ihn anders oder entscheide unten selbst.“; ein neuer Hinweis ist möglich. — Beleg: AC-1 bis AC-9 haben je einen test_208_ac*-Test
- [x] **AC-8:** Given ein Hinweistext mit `<b>` oder `<script>` (erfunden) / Then erscheint er im Verlauf wörtlich als Text. Given Senden scheitert (Lauf belegt die Datenbank) / Then steht die Meldung „Der tägliche Lauf arbeitet gerade. …“ im Kasten und der Text bleibt im Feld; Given `…/uebernehmen` antwortet 409 `nicht-offen` / Then wird die Liste neu geladen und zeigt den aktuellen Stand. — Beleg: AC-1 bis AC-9 haben je einen test_208_ac*-Test
- [x] **AC-9:** Given die Abnahme-Instanz (nur lesen) / When „Senden“ / Then steht die Meldung für „nur lesen“ im Kasten und nichts ist gespeichert. Given eine Zahlung ohne Hinweis / Then ändern sich Anhänge, Vorschlagsliste, Belegquelle, Nachreichen und „Kein Beleg nötig?“ nicht. — Beleg: AC-1 bis AC-9 haben je einen test_208_ac*-Test

## Dialog

### Runde 1
**Adversary:** Beweis je AC und je Vorrunden-Befund. test_208 (40 Tests) laufen grün; test_dienst, test_anhanghinweis, test_vorlage 655 grün; test_oberflaeche bis 57 % ohne Fehler (nur ein vorhandenes skip), Rest läuft in der Hauptsitzung.
**Implementierer:** AC-1 bis AC-9 haben je einen test_208_ac*-Test (kasten, senden/Karte, übernehmen/verwerfen, nachsehen, rückfrage, zuordnen+Ansehen gleiche Adresse wie Vorschlagsliste, ungedeutet, HTML als Text, 409 lauf/nicht-offen, nur lesen, übrige Kästen unverändert), alle grün.
Code reference: src/belege/web/app.js:832
**Adversary:** B1 nicht glauben, selbst ansehen: eigenes helles Bild 1440x900 (adversary-screenshot.png). Marke „Vorschlag“ ist in Liste neben dem Datum und im Kopf eine kleine Pille mit vollem Text; Karten, Rückfrage (orange), Antwort, Claude-Vorschlag mit Dateiname und Ansehen sichtbar. Klassen stand-*; Suche in app.css nach Kollisionen der neuen Klassen (karte, claude, leise, wartet, ungedeutet, rueckfrage, wer, datum, verweis, knoepfe, feld, meldung, hinweis): keine ungewollte Regel; .verweis/.knoepfe/.feld/.meldung/.hinweis/.marke werden bewusst genutzt und im Kasten überschrieben. Test test_208_b1 misst Display, Padding, Höhe, Abschneiden.
**Implementierer:** Bestätigt durch Bild und Test.
Code reference: src/belege/web/app.css:218

### Runde 2
**Adversary:** B2/B3 und Zusammenführung. Nachsehen: hinweiseNachsehen prüft sichtbar, wartet, nicht hinweisLaeuft, Schreibzähler vor und nach holen; Test b3 hält die alte Antwort zurück, sendet, lässt die alte kommen: neuer Stand bleibt. b2: quelle-Übernehmen (Zahlung bleibt, Quelle im Kasten), Ruhen ohne wartet und bei verdeckter Seite, Fehler 0/410/503 mit Text im Feld. Probe Randfälle: Ersetzte Listenzeile behält Klasse gewaehlt (zahlungZeile nutzt offen); Nachsehen für entfernte Zahlung ignoriert; Texte nur über textContent. Textkatalog nach Merge: keine doppelten Schlüssel (Skript), zhinweis.* und die #207-Schlüssel stehen beide; test_dienst/test_anhanghinweis/test_vorlage grün.
**Implementierer:** Kein Gegenbeweis gefunden. Kleinigkeit (kein Befund): beim Ersetzen der Listenzeile durch das Nachsehen geht der Tastaturfokus dieser Zeile verloren.
Code reference: src/belege/texte_de.py:173

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**VERIFIED**

Alle AC belegt, B1 am eigenen Bild und per Test, B2/B3 durch Tests, Merge mit #207 ohne Schaden; keine Befunde über LOW.

## Geprüfte Dateien

- sha256:95ea153a2f0b449cb1acdb123eeedea58c8d66416f8bc6f3fe3000502409aa17  src/belege/texte_de.py
- sha256:6424635aee1d38eff55e0a36ad9634680d41bd20cd281f3c0148ba0e4603d956  src/belege/web/app.css
- sha256:1be1bd41794ae13b4e01736bd0ae2d9e2eaacd726447aada06eeb8a193790641  src/belege/web/app.js

## Prüfbasis

- base: 8322a71333af8cf575c30e850e6dec7194fa2a39
- blob:8bbe0dcb5e53fc5a4f8db77e6a76c8ffef184521  src/belege/texte_de.py
- blob:4cb3f7d23be510d506057cfab7e45c6c6f590aab  src/belege/web/app.css
- blob:0f31f2e290540dc6b66dda300606d57dc743b42a  src/belege/web/app.js
- fp:4820dbb4b9ef01e6bac7e0845cbb90e3d4b03937e4129182d86a7745304f8deb  src/belege/texte_de.py
- fp:cc74a67db0c19aca757d1b8543074e96a7c3b0326c5c070108dab2bf3f038d92  src/belege/web/app.css
- fp:8278b17b2f9f6336f8dddea4f2386bc0c25d904c3159bcd1463262d622fa1d6f  src/belege/web/app.js
