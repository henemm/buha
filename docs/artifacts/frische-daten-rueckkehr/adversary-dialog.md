# Adversary Dialog — frische-daten-rueckkehr
Spec: docs/specs/fast/frische-daten-rueckkehr.md
Datum: 2026-12-27 21:43

## Checkliste
- [x] **AC-1:** Hat sich der Inhalt von `/api/aufgaben` seit dem Laden geändert (erfundener neuer Anhang), zeigt die Aufgabenliste ihn nach `visibilitychange` (sichtbar), `focus` oder `online` ohne Neuladen der Seite; die Zahl in der Navigation stimmt. — Beleg: 1370 bestanden
- [x] **AC-2:** Ebenso zeigen die Belegliste einen neuen erfundenen Beleg und die Übergabe den geänderten Stand nach Rückkehr; das gewählte Quartal der Übergabe bleibt gewählt. — Beleg: 1370 bestanden
- [x] **AC-3:** Hat sich nichts geändert, antwortet der Dienst auf `?seit=<stand>` mit 304 ohne Inhalt; die Seite zeichnet nichts neu (die DOM-Knoten der Liste bleiben dieselben). Ohne `seit` oder mit anderem Stand kommt wie bisher 200 mit allen Feldern und zusätzlich `stand`. — Beleg: 1370 bestanden
- [x] **AC-4:** Ist eine Aufgabe, Zahlung oder ein Beleg gewählt und noch vorhanden, bleibt er nach dem Auffrischen gewählt, die Detailansicht bleibt offen (auch in Handygröße) und der Suchtext bleibt stehen. Ist er nicht mehr vorhanden, schließt das Detail und die Liste steht ohne Fehlermeldung. — Beleg: 1370 bestanden
- [x] **AC-5:** Gilt eine der Regeln für „nicht stören“ (Fokus im Hinweisfeld oder in der Suche, Text im Hinweisfeld ohne Fokus, eine laufende Anfrage, offene Prüfansicht), fragt die Seite bei Rückkehr nicht beim Dienst nach und das Bild bleibt unverändert; bei der nächsten Rückkehr ohne diese Lage kommt der neue Stand. — Beleg: 1370 bestanden
- [x] **AC-6:** Kommt die Antwort des stillen Nachfragens erst, nachdem die Ansicht gewechselt oder neu geladen wurde, wird sie verworfen (Zähler `ladung`); ein Netzfehler beim stillen Nachfragen zeigt keine Fehlerzeile und ändert das Bild nicht. — Beleg: 1370 bestanden
- [x] **AC-7:** Im Hintergrund (Seite nicht sichtbar) fragt die Seite nicht nach. — Beleg: 1370 bestanden

## Dialog

### Runde 1
**Adversary:** Beweis für AC-1 bis AC-3 und AC-7. Suite selbst gelaufen: tests/test_dienst.py und tests/test_oberflaeche.py, 1370 bestanden, 1 übersprungen (bestehend), 0 fehlgeschlagen. Angriffe: Stand-Schlüssel überschreibt ein vorhandenes Feld? Stand zeitabhängig (nie 304)? Mehrfache gleichzeitige Ereignisse (visibilitychange plus focus)?
**Implementierer:** `_mit_stand` hasht sortiertes JSON ohne `stand`, 304 nur bei gleichem `seit` mit no-store; im Dienst gibt es kein vorhandenes oberstes Feld `stand` in den drei Antworten. Der Zähler `holt` sperrt gleichzeitige Nachfragen, `frisch` prüft `visibilityState` zuerst (AC-7) und nach dem await erneut `ladung` und `stoeren()`. Tests test_280_ac1/ac3/ac7 grün (Chromium und WebKit).
Code reference: src/belege/dienst.py:91
Code reference: src/belege/web/app.js:1771

### Runde 2
**Adversary:** AC-4 bis AC-6 und #240. Angriffe: Zustand, der nicht im Fokus steht (WebKit fokussiert Knöpfe nicht); Neuzeichnen verliert Fokus der Zeile; Verlust des Fehlerbilds bei Übergabe; Antwort kommt nach Wechsel; Netzfehler; #240-Wiederverbindung.
**Implementierer:** `ladung` wird vor dem await gemerkt und danach verglichen (app.js:1775-1776), Netzfehler geht in `catch { return; }` ohne Fehlerzeile; `#fehler` sichtbar gibt `stoeren()` und #240 lädt wie bisher neu; Auswahl bleibt über `offen`/`gewaehlt`, bei Änderung wird `beleg-offen` entfernt (Handy). Alle #240-Tests der Suite grün. Gefunden (LOW): Nach 200 ersetzt `replaceChildren` die Listenzeilen; hatte eine Zeilenschaltfläche den Fokus, geht er auf body verloren (Tastaturbedienung). `stoeren()` schützt nur Eingabefelder. Kein Bruch einer AC. Auch: im Belegen-/Übergabe-Ansicht wird die Zahl in der Navigation nicht aufgefrischt (AC-1 verlangt sie nur für Aufgaben).
Code reference: src/belege/web/app.js:1775
Code reference: src/belege/dienst.py:442

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**VERIFIED**

Alle sieben Punkte durch Code und grüne Tests belegt; nur LOW-Befund (Fokusverlust der Zeilenschaltfläche nach stillem Neuzeichnen), keine Spec-Verletzung.

## Geprüfte Dateien

- sha256:3e6ad1638f235b06507d7bccfa2ac9b3fec62dd10fea6adf782fecc3f4ec4f07  src/belege/dienst.py
- sha256:7fec051edc214f308e9f5a031fc0dba7943ef8289579b14782d8084262c8c0f6  src/belege/web/app.js

## Prüfbasis

- base: 5b29c9ec43423e6265329a375e7ee4bcdfca8c13
- blob:ccdcaa759cf7da33cd884922ed613479b4e14bea  src/belege/dienst.py
- blob:86779cdd836284947397af863bc291f183b18850  src/belege/web/app.js
- fp:42c203196f74546ff41259a40c32796e2a167e3de89da382f7f1945703430332  src/belege/dienst.py
- fp:9b95115f6ba9708ed3088068d982ee11850ee695d8fcf629ead6efccb39ceb56  src/belege/web/app.js
