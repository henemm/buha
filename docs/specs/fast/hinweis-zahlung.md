# Mini-Spec: Hinweis zu einer Zahlung, Regelweg und Vorschlag bestätigen (#205)

Teil von #204, Schritt 1. **Diese Spec: Regel, Speicher, Schnittstelle, Quartalsübergabe.** Die Oberfläche (Hinweisfeld, Verlauf, Stand, Knöpfe „Übernehmen“ und „Verwerfen“, samt Entwurf) ist am 27.12.2026 nach #208 abgetrennt, weil der ganze Schritt über die Grenze je Änderung ginge. Deutung durch Claude im Hintergrund und Rückfragen: #206; offene Anhänge: #207.

## Ziel

Zu einer offenen Zahlung ohne Beleg lässt sich ein freier Hinweis speichern. Einfache Fälle deutet eine Regel sofort zu einem Vorschlag mit Begründung in Alltagssprache; was keine Regel eindeutig trifft, bleibt auf „wartet“ (für #206). Ein Vorschlag wird erst auf Bestätigung ausgeführt, über dieselben Wege wie die vorhandenen Knöpfe, oder verworfen. Hinweis und Entscheidung stehen mit Datum im Verlauf der Zahlung und der Hinweistext geht in die Quartalsübergabe.

## Scope

App-Code geschätzt 220 Zeilen in 5 Dateien: `src/belege/zahlungshinweis.py` (neu: Regel und Verlauf), `src/belege/dienst.py` (drei Schreibwege, Verlauf in der Aufgabenliste), `src/belege/zuordnung.py` (`lies_ohne_beleg` liefert den Hinweis), `src/belege/datev/paket.py` (Spalte in der Zahlungsliste), `src/belege/texte_de.py` (Begründungen). Tests: `tests/test_zahlungshinweis.py` (neu), `tests/test_dienst.py`, `tests/test_uebergaben.py`. Nicht dabei: Oberfläche (#208), Modell (#206), Anhänge (#207). Kein Modell, keine neue Abhängigkeit.

## Festlegungen

- **Speicher:** Tabelle `zahlung_hinweis (nr INTEGER PRIMARY KEY AUTOINCREMENT, finom_id, art, text, aktion, bezug, zeitpunkt, programm)` in `bewegungen.sqlite`, nur einfügen, nie ändern oder löschen. `art`: `hinweis` (Text des Betreibers), `vorschlag` (`text` = Begründung, `aktion` = JSON der Aktion, `bezug` = nr des Hinweises), `entscheidung` (`text` = `uebernommen` | `verworfen`, `bezug` = nr des Vorschlags). `rueckfrage` und `antwort` sind für #206 vorgesehen, hier entsteht keine.
- **Stand** je Zahlung aus dem jüngsten Eintrag: `hinweis` → `wartet`; `vorschlag` → `vorschlag`; `entscheidung uebernommen` → `erledigt`; `entscheidung verworfen` → `verworfen` (Zahlung bleibt offen, ein neuer Hinweis ist möglich). Ohne Einträge kein Stand.
- **Regel (`deute(text, name)`)**, Wörter wie in `hinweis.woerter` (klein, Umlaute gefaltet), nie raten:
  - Eine E-Mail-Adresse (dasselbe Muster wie beim Belegquelle-Knopf, klein geschrieben) → Aktion `{"aktion": "quelle", "adressen": [...]}`, nur wenn die Zahlung eine Gegenpartei mit Namen hat. Seit #247 (docs/specs/fast/hinweis-selbst-suchen.md) werden mehrere Adressen ein Vorschlag mit allen Adressen (ohne Doppel, höchstens `nachsuche.EIGENE_MAX`); auch eine einzelne Adresse steht als Liste mit einem Eintrag. Ein schon gespeicherter alter Vorschlag mit `adresse` lässt sich weiter übernehmen.
  - Wörter für die festen Gründe → Aktion `{"aktion": "kein-beleg", "grund": …, "immer": …}`: `finanzamt` (Finanzamt, Finanzkasse, Steuerkasse, Wörter auf „-steuer“/„-steuern“, Steuer-/Steuervorauszahlung, Steuernachzahlung, Steuererstattung; nicht Steuerberater oder Steuerbüro, abgestimmt mit #203), `privat` (Wörter, die mit „privat“ beginnen), `bankgebuehr` (Bank-, Konto-, Kartengebühr, Kontoführung), `umbuchung` (Umbuchung, Übertrag, „eigenes/eigene Konto/Konten“).
  - `immer` ist wahr, wenn eines der Wörter „immer“, „alle“, „jede/jeden/jedes“, „stets“, „monatlich“, „regelmäßig“ vorkommt und die Gegenpartei einen Namen hat (sonst falsch).
  - Kein Vorschlag (Stand `wartet`), wenn „nicht“ im Text steht, Wörter mehrerer Gründe zugleich treffen, Adressen und Grund zugleich vorkommen, oder nichts trifft (bis #247 auch bei mehr als einer Adresse).
- **Begründung** (Alltagssprache, Wortlaut in `texte_de.py`): Grund: „Im Hinweis steht „{wort}“. Vorschlag: Kein Beleg nötig – {Grund}.“, mit `immer` ergänzt um „ Gilt für alle Zahlungen an {name}.“; Adresse: „Im Hinweis steht die Adresse {adresse}. Vorschlag: Belege von dieser Adresse künftig {name} zuordnen.“; mehrere Adressen (#247, Schlüssel `zahlung.hinweis.adressen`): „Im Hinweis stehen die Adressen {adressen}. Vorschlag: Belege von diesen Adressen künftig {name} zuordnen.“ `{Grund}` ist der sichtbare Wortlaut des festen Grundes.
- **Dienst**, alle nur mit Schreibrecht und nur für offene Zahlungen (wie die Knöpfe: 403 nur lesen, 404 unbekannt oder nicht offen, 409 Lauf belegt die Datenbank, 503 Datenbankfehler):
  - `POST /api/zahlungen/{finom_id}/hinweis` mit `{"text": …}` (getrimmt 1 bis 500 Zeichen, sonst 400 `text`): speichert den Hinweis, wendet die Regel an, speichert einen Vorschlag, wenn sie trifft. Antwort `{"stand": …, "verlauf": […]}`.
  - `POST /api/zahlungen/{finom_id}/hinweis/{nr}/uebernehmen`: nr muss der offene Vorschlag dieser Zahlung sein (jüngster Eintrag), sonst 409 `nicht-offen`. Führt die Aktion über dieselben Wege wie die Knöpfe aus (`Speicher.kein_beleg` mit dem Wortlaut des Grundes und `immer`; `nachsuche.quelle_aendern` mit `hinzu`), Fehler wie dort (400 `ohne-namen`, `name-zu-lang`, `zu-viele`); erst nach Erfolg die Entscheidung `uebernommen`. Antwort `{"stand": "erledigt", "verlauf": […]}`.
  - `POST /api/zahlungen/{finom_id}/hinweis/{nr}/verwerfen`: dieselbe Prüfung, speichert `verworfen`, führt nichts aus.
  - In der Aufgabenliste tragen Zahlungen mit Einträgen `hinweis_stand` und `hinweise` (Liste `{nr, art, text, aktion, zeitpunkt}`, älteste zuerst); andere Zahlungen bleiben unverändert.
- **Übergabe:** `lies_ohne_beleg` liefert je Zahlung `hinweis`: den Hinweistext, dessen Vorschlag übernommen wurde (mehrere: der jüngste), sonst leer. Die Zahlungsliste (CSV) im Quartalspaket bekommt nach „Grund“ die Spalte „Hinweis“. Grund, Momentaufnahme der Übergabe und Vergleich bleiben wie heute.
- Keine echten Belegdaten in Code, Tests, Doku oder Issues; Beispiele erfunden (etwa „Steuervorauszahlung, braucht keinen Beleg“, „Die Rechnung kommt immer per Mail von buchhaltung@lieferant.example“).

## Acceptance Criteria

- **AC-1:** Given „Die Rechnung kommt immer per Mail von Buchhaltung@Lieferant.example“ und eine Gegenpartei mit Namen / When `deute` / Then Vorschlag `quelle` mit `buchhaltung@lieferant.example` und der Begründung mit Adresse und Name.
- **AC-2:** Given „Steuervorauszahlung, braucht keinen Beleg“ / When `deute` / Then Vorschlag `kein-beleg` mit Grund `finanzamt`, `immer` falsch; „Privat bezahlt“ ergibt `privat`, „Kontoführungsgebühr der Bank“ `bankgebuehr`, „Übertrag aufs eigene Tagesgeldkonto“ `umbuchung`.
- **AC-3:** Given „Das ist jeden Monat die Steuer, alle Zahlungen an die merken“ und eine Gegenpartei mit Namen / When `deute` / Then `finanzamt` mit `immer` wahr und der Begründung „Gilt für alle Zahlungen an {name}.“; ohne Namen `immer` falsch.
- **AC-4:** Given „Rechnung vom Steuerberater kommt noch“, „nicht privat“, „privat, Bankgebühr“, zwei Adressen, Adresse plus „Steuer“, „Gehört zur Rechnung vom 3.12.“ / When `deute` / Then jeweils kein Vorschlag. (#247: zwei Adressen ohne Grund ergeben seit #247 einen Vorschlag `quelle` mit beiden.)
- **AC-5:** Given eine offene Zahlung und Schreibrecht / When `POST …/hinweis` mit einem Regeltreffer / Then 200, Stand `vorschlag`, Verlauf mit Hinweis und Vorschlag samt Datum; ohne Treffer Stand `wartet` und nur der Hinweis; die Aufgabenliste zeigt `hinweis_stand` und `hinweise` dieser Zahlung.
- **AC-6:** Given ein offener Vorschlag `kein-beleg` / When `…/uebernehmen` / Then die Zahlung steht als „Kein Beleg nötig“ mit dem Wortlaut des Grundes wie beim Knopf (mit `immer` auch die Regel der Gegenpartei), ist nicht mehr offen, Stand `erledigt`; ein offener Vorschlag `quelle` landet als eigene Belegquelle der Gegenpartei, die Zahlung bleibt offen.
- **AC-7:** Given ein offener Vorschlag / When `…/verwerfen` / Then Stand `verworfen`, nichts ausgeführt, die Zahlung bleibt offen; ein zweites Übernehmen oder Verwerfen desselben Vorschlags und ein Vorschlag, auf den schon ein neuerer Hinweis folgte, ergeben 409 `nicht-offen`.
- **AC-8:** Given leerer oder über 500 Zeichen langer Text, unbekannte oder nicht offene Zahlung, unbekannte nr, nur lesen / Then 400 `text`, 404, 404, 403; nichts gespeichert.
- **AC-9:** Given eine Zahlung, deren Vorschlag übernommen wurde / When das Quartalspaket entsteht / Then steht der Hinweistext in der Spalte „Hinweis“ der Zahlungsliste, der Grund wie heute; Zahlungen ohne Hinweis haben die Spalte leer; eine `bewegungen.sqlite` ohne Tabelle `zahlung_hinweis` liest sich ohne Fehler und ohne angelegt zu werden.

## Was darf sich nicht ändern

- Die vorhandenen Knöpfe (Kein Beleg nötig, Zurück, Belegquelle, Zuordnen, Nachreichen) und ihre Antworten; Regeln je Gegenpartei; Grund, Momentaufnahme und Vergleich der Übergabe; das Archiv. Nichts wird ohne Bestätigung ausgeführt.

## Test Plan

`tests/test_zahlungshinweis.py` AC-1 bis AC-4 (Regel, erfundene Sätze) und Stand/Verlauf; `tests/test_dienst.py` AC-5 bis AC-8; `tests/test_uebergaben.py` AC-9. Zuerst rot, dann grün; danach Lauf von test_zahlungshinweis, test_dienst, test_uebergaben, test_zuordnung, test_datev.

## Definition of Done

Alle AC belegt, betroffene Tests grün, Ablauf im lokal gestarteten Dienst mit erfundener Zahlung per Schnittstelle durchgespielt (Hinweis → Vorschlag → Übernehmen bzw. Verwerfen → Paket); ausgeliefert und auf dem Server aktiv. Die sichtbare Bedienung folgt mit #208.
