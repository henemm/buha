# Mini-Spec: Zahlungen ans Finanzamt von selbst als „Kein Beleg nötig“ erkennen (#203)

Issue: #203 (Teil von Epic #152). Workflow: `finanzamt-regel`. Regeln statt Modell: Wortliste und Muster über
Gegenpartei und Verwendungszweck reichen, ein Modell ist nicht nötig. Entscheidung: [ADR-0031](../../adr/0031-finanzamt-zahlungen-automatisch-beim-lesen.md).

## Problem und Ziel

Zahlungen an Finanzbehörden brauchen keinen Beleg, stehen aber unter „Zahlungen ohne Beleg“, bis der Betreiber sie von
Hand erledigt. Danach erkennt das Programm sie selbst: Sie gelten als „Kein Beleg nötig“ mit Grund, verschwinden aus den
Aufgaben, stehen weiter mit Grund in der Quartalsübergabe, und der Betreiber sieht die Regel in der Web-App und kann sie
ausschalten.

## Festlegungen

- **Erkennung** (`erkennung.finanzbehoerde(gegenpartei, zweck) -> bool`, reine Funktion, Groß-/Kleinschreibung und
  Umlaute egal, ü = ue):
  - *Name:* die Gegenpartei enthält am Wortanfang `finanzamt`, `finanzkasse`, `steuerverwaltung`, `steuerkasse` oder
    `bundeszentralamt für steuern`.
  - *Zweck:* der Verwendungszweck enthält eine Steuernummer (Stichwort `steuernummer`, `steuernr`, `st.-nr` oder `stnr`,
    danach Ziffern und Schrägstriche, mindestens 8 Zeichen) **und** eine Steuerart (`umsatzsteuer`, `ust`, `lohnsteuer`,
    `körperschaftsteuer`, `kst`, `einkommensteuer`, `solidaritätszuschlag`, `kapitalertragsteuer`). Eines allein genügt nicht.
  - *Ausnahme:* enthält die Gegenpartei `steuerberat`, `steuerkanzlei`, `lohnsteuerhilfe` oder `steuerbüro`, gilt die
    Zahlung nie als Finanzamt (Steuerberater bleiben unverändert).
- **Wirkung beim Lesen** (ADR-0027, nichts wird je Zahlung gespeichert): Eine erkannte Zahlung ist nicht „offen“
  (`zuordnung.lies_offene_zahlungen`) und zählt in `zuordnung.lies_ohne_beleg` (Quartalsübergabe) als „ohne Beleg“ mit Grund
  „Zahlung ans Finanzamt“ (Ausgang, Betrag < 0) bzw. „Erstattung vom Finanzamt“ (Eingang, Betrag > 0) und Feld
  `regel: "automatisch"`. Ein zugeordneter Beleg, ein Eintrag in `datev_deckung` und ein Einzeleintrag „Kein Beleg nötig“
  gehen vor: dann gilt die Zahlung nicht als automatisch erkannt und behält ihren Grund. Das Startdatum `[zuordnung] ab`
  gilt wie bei allen Zahlungen, die 7-Tage-Frist nur für die offene Liste.
- **Schalter des Betreibers:** neue Tabelle `automatik_aus` in `bewegungen.sqlite` (`art TEXT PRIMARY KEY`, `zeitpunkt`,
  `programm`; angelegt beim ersten Ausschalten); eine Zeile `finanzamt` heißt ausgeschaltet, dann wirkt die Erkennung
  nirgends und die Zahlungen stehen wieder offen. Einschalten löscht die Zeile. Ohne Datei oder Tabelle ist die Regel an.
- **API:** `GET /api/aufgaben` liefert zusätzlich `automatik: [{art: "finanzamt", an: bool, anzahl: n}]`. `anzahl` zählt die
  Zahlungen im Zeitraum ab `[zuordnung] ab`, die die Erkennung träfe und die weder zugeordnet noch gedeckt noch einzeln
  erledigt sind (auch bei ausgeschalteter Regel). Das Feld fehlt, wenn `anzahl` 0 ist und die Regel an ist. Neu
  `POST /api/automatik/finanzamt/aus` und `…/an`: 200 `{"ok": true}`, wiederholt ebenfalls 200; Abnahme-Instanz 403
  `nur-lesen`, Datenbank vom Lauf belegt 409 `lauf`, sonstiger Datenbankfehler 503 `datenbank`; unbekannte Art 404; im
  Fehlerfall wird nichts gespeichert. Schreibweg über `_zahlung_schreiben` wie „Kein Beleg nötig“.
- **Oberfläche:** keine neue Ansicht. In der Gruppe „Regeln: Kein Beleg nötig“ steht zusätzlich eine Zeile im Stil der
  vorhandenen Regelzeilen (kein Entwurf nötig, nur Wortlaut), wenn `automatik` einen Eintrag enthält; die Gruppenzahl zählt
  sie mit. Wortlaut (alle in `texte_de.py`):
  - Name: „Zahlungen an Finanzbehörden“
  - Untertitel an: „Automatisch erkannt · {n} Zahlungen“ (bei 1: „Automatisch erkannt · 1 Zahlung“; bei 0: „Automatisch erkannt“); Knopf „Ausschalten“
  - Untertitel aus: „Ausgeschaltet · {n} Zahlungen stehen unter den Aufgaben“ (bei 1: „… 1 Zahlung steht unter den Aufgaben“; bei 0: „Ausgeschaltet“); Knopf „Einschalten“
  - Nach jedem Klick wird die Aufgabenliste neu geladen (Zahlen und Gruppe stimmen sofort); Fehler mit den vorhandenen
    Fehlertexten der Regelgruppe.
- **Verworfen:** Einträge je Zahlung beim täglichen Lauf schreiben und ein Schalter je einzelner Zahlung (siehe ADR-0031).

## Acceptance Criteria

- **AC-1:** Given erfundene Empfänger „Finanzamt Musterstadt“, „Finanzkasse Beispielburg“, „Bundeszentralamt für Steuern“, „Steuerkasse Muster“ und „Steuerverwaltung Beispiel“ / When `erkennung.finanzbehoerde` gefragt wird / Then ist jede eine Finanzbehörde.
- **AC-2:** Given der Empfänger „Muster Landeskasse“ mit Zweck „Steuernummer 12/345/67890 Umsatzsteuer 3. Quartal“ und derselbe Zweck mit „Lohnsteuer“ statt „Umsatzsteuer“ / When gefragt wird / Then sind beide Finanzbehörden; der Zweck nur mit Steuernummer oder nur mit Steuerart ist es nicht.
- **AC-3:** Given Gegenbeispiele „Muster Steuerberatung GmbH“ (auch mit Zweck „Steuernummer 12/345/67890 Umsatzsteuer“), „Steuer-Soft GmbH“, „Finanzierung Beispiel AG“ und „Beispiel Lohnsteuerhilfeverein“ / When gefragt wird / Then ist keine eine Finanzbehörde.
- **AC-4:** Given erfundene Zahlungen an „Finanzamt Musterstadt“ (Ausgang und Eingang), an eine Steuerberatung und an einen Lieferanten, alle ohne Beleg / When `lies_offene_zahlungen` liest / Then fehlen die beiden Finanzamt-Zahlungen, die anderen stehen darin.
- **AC-5:** Given dieselben Zahlungen / When `lies_ohne_beleg` den Zeitraum liest / Then führt es die Finanzamt-Zahlungen mit Grund „Zahlung ans Finanzamt“ (Ausgang) bzw. „Erstattung vom Finanzamt“ (Eingang) und `regel: "automatisch"`, die anderen nicht.
- **AC-6:** Given eine Finanzamt-Zahlung mit zugeordnetem Beleg, eine mit Einzeleintrag „Bankgebühr“ und eine durch DATEV gedeckte / When gelesen wird / Then erscheint keine als automatisch; die mit Einzeleintrag behält ihren Grund „Bankgebühr“.
- **AC-7:** Given der Schalter ist ausgeschaltet / When `lies_offene_zahlungen` und `lies_ohne_beleg` lesen / Then stehen die Finanzamt-Zahlungen wieder offen und fehlen in der Übergabeliste; nach dem Einschalten ist es wie in AC-4 und AC-5.
- **AC-8:** Given erfundene Zahlungen / When `GET /api/aufgaben` abgerufen wird / Then enthält `automatik` den Eintrag mit `an` und `anzahl` der erkannten Zahlungen (auch bei ausgeschalteter Regel), und fehlt, wenn es keine solche Zahl gibt und die Regel an ist.
- **AC-9:** Given der Dienst / When `POST /api/automatik/finanzamt/aus` und `…/an` gesendet werden / Then antwortet er 200 und der Stand in `GET /api/aufgaben` ändert sich entsprechend; wiederholt bleibt es 200.
- **AC-10:** Given eine unbekannte Art, die Abnahme-Instanz oder eine vom Lauf gesperrte Datenbank / When der Schalter gesendet wird / Then antwortet der Dienst 404, 403 `nur-lesen` beziehungsweise 409 `lauf` und speichert nichts.
- **AC-11:** Given die lokal gestartete Web-App mit erfundenen Zahlungen (eine ans Finanzamt, eine an einen Lieferanten) / When der Betreiber „Aufgaben“ öffnet / Then steht nur die Lieferantenzahlung unter „Zahlungen ohne Beleg“, und die Regelgruppe zeigt „Zahlungen an Finanzbehörden“ mit „Automatisch erkannt · 1 Zahlung“.
- **AC-12:** Given dieselbe Web-App / When der Betreiber „Ausschalten“ drückt, dann „Einschalten“ / Then erscheint die Finanzamt-Zahlung unter „Zahlungen ohne Beleg“ und verschwindet wieder, die Zeile zeigt jeweils den Wortlaut der Spec, und nach Neuladen ist der Stand derselbe.
- **AC-13 (nachgelagert):** Given der ausgelieferte Stand auf dem Server / When die Web-App geöffnet wird / Then sind vorhandene offene Steuerzahlungen aus den Aufgaben verschwunden, die Regelzeile ist sichtbar, und die Erkennung trifft im echten Bestand keine Zahlung, die keine Steuerzahlung ist (Fehlgriffe geprüft); das Ergebnis steht ohne Namen, Beträge und Zahlen als Bewertung im Kommentar an #203.

## Was darf sich nicht ändern

- Archiv und Manifest bleiben unberührt; es wird nichts je Zahlung gespeichert, nur der Schalter.
- „Kein Beleg nötig“ je Zahlung, die Regel je Gegenpartei (#155), Beleg zuordnen (#167), die Nachsuche und die Übergabe
  verhalten sich wie vorher; Steuerberater und andere Lieferanten bleiben offen, wenn sie es vorher waren.
- Keine echten Namen, Beträge oder Zahlen aus dem eigenen Bestand in Code, Tests, Doku oder Issue; Messungen am echten
  Bestand nur auf dem Server, ins Issue nur die Bewertung.

## Nicht dabei

Weitere Behörden (Zoll, Gemeinden, Sozialversicherung), Erkennung per Modell, ein Schalter je einzelner Zahlung, Änderung der
Wortliste durch den Betreiber.

## Scope

App-Code rund 150 Zeilen in 5 Dateien: `src/belege/erkennung.py` (Erkennung), `src/belege/zuordnung.py` (Tabelle
`automatik_aus`, beide Lesewege, Schalter schreiben), `src/belege/dienst.py` (Feld `automatik`, zwei Endpunkte),
`src/belege/web/app.js` (Regelzeile), `src/belege/texte_de.py` (Wortlaut). Dazu ADR-0031, README (ein Satz). Keine neue
Abhängigkeit, keine neue Berechtigung, kein neuer Konfigurationsschlüssel.

## Test Plan

`tests/test_erkennung.py`: AC-1 bis AC-3. `tests/test_zuordnung.py`: AC-4 bis AC-7. `tests/test_dienst.py`: AC-8 bis
AC-10. `tests/test_oberflaeche.py` (Playwright, erfundene Daten): AC-11, AC-12. Zuerst rot, dann grün; danach Lauf von
test_erkennung, test_zuordnung, test_dienst, test_oberflaeche, test_uebergaben.

## Definition of Done

Alle AC belegt, betroffene Tests grün, Ablauf im lokalen Dienst mit erfundenen Daten als Nutzer durchgespielt
(Ausschalten und Einschalten, Neuladen), ausgeliefert, auf dem Server eingeschaltet (Dienst neu gestartet), vorhandene
offene Steuerzahlungen und Fehlgriffe dort geprüft (nur Bewertung ins Issue), Kommentar an #203.
