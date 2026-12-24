# Mini-Spec: Quartalsübergabe – Knopf und Download in BuHa

Issue: #110 (Epic #37, Schritt 4 von 4, Gesamtauftrag #25). Workflow: `quartal-download`, Fast Track. Baut auf #108 (`uebergaben.uebergib`, Spec `docs/specs/fast/quartal-nachlieferung.md`) und #109 (Seite „Übergabe“, `GET /api/uebergabe`, Spec `docs/specs/fast/quartal-uebersicht.md`) auf. Entscheidungen: ADR-0013 (Entwurf A; Paket auch bei Offenem; Knopf nur gesperrt, solange Berater- oder Mandantennummer fehlen), ADR-0007 (Download statt Versand), ADR-0008 (Archiv nur lesen), ADR-0004 (Desktop zuerst). Gestaltung: Entwurf A, Freigabe und Texte wörtlich in #23 (Kommentar „Freigabe des Betreibers“, 23.12.2026).

## Problem und Ziel

Das Paket fürs Steuerbüro entsteht heute nur per Befehl auf dem Server (`belege datev-uebergabe`), und frühere Übergaben sind in BuHa nicht zu sehen. Nach diesem Schritt hat die Seite „Übergabe“ unter den beiden Kästen den Knopf „Paket erzeugen und herunterladen“: Er hält für das gewählte Quartal eine Übergabe fest (beim ersten Mal das Erstpaket, danach eine Nachlieferung mit nur Neuem, Regeln aus #108) und lädt das Paket als eine ZIP-Datei herunter. Darunter listet „Bisherige Übergaben“ alle festgehaltenen Übergaben; jede lässt sich erneut herunterladen, immer genau so, wie sie damals entstanden ist.

## Scope

App-Code rund 190 Zeilen in 6 Dateien. Wie in #109 sind Seite, Verhalten, Aussehen und Texte eine Einheit; ein Schnitt in „Dienst“ und „Oberfläche“ ergäbe einen Schritt ohne sichtbares Ergebnis (Tech-Lead-Entscheidung, Grenze 5 Dateien bewusst überschritten, Zeilengrenze eingehalten).

| Datei | Änderung | Zeilen |
|---|---|---|
| `src/belege/uebergaben.py` | `liste(k)` (alle Übergaben, nur lesend) und `paket_zip(k, nr)` (ZIP des Ordners nach Prüfsummen-Prüfung) | ~45 |
| `src/belege/dienst.py` | `GET /api/uebergabe` um `uebergaben` und `gesperrt` ergänzt; `POST /api/uebergaben`; `GET /api/uebergaben/{nr}/paket` | ~55 |
| `src/belege/texte_de.py` | Texte für Knopf, Hinweise, Tabelle | ~14 |
| `src/belege/web/index.html` | Knopfzeile `.tun` und Abschnitt `.verlauf` in `#uebergabe` | ~10 |
| `src/belege/web/app.js` | Knopf (Sperre, Erzeugen, Download, Neuladen), Tabelle | ~55 |
| `src/belege/web/app.css` | `.tun`, `.verlauf`, `.tabelle` | ~12 |

Tests (zählen nicht): `tests/test_uebergaben.py`, `tests/test_dienst.py`, `tests/test_oberflaeche.py`; nur erfundene Daten. Doku: README (BuHa-Seiten, Befehl `datev-uebergabe` als Weg ohne BuHa), `docs/architektur.md` (Schnittstellen), `docs/betrieb.md` (Übergaben entstehen jetzt aus BuHa).

Nicht dabei: Versand ans Steuerbüro (bleibt wie gewohnt per Hand, ADR-0007); Zugriff über Claude; Handy-Feinschliff (ADR-0004); Änderungen an `uebergib`, Paket, Anleitung und am Befehl `belege datev-uebergabe`; Aufnahme der Übergaben in die Server-Sicherung (außerhalb dieses Repos).

## Festlegungen

**Erweiterung `GET /api/uebergabe`** (bestehende Felder unverändert):
- `gesperrt`: `true`, solange in `[datev]` Berater- oder Mandantennummer fehlen (`"Beraternummer"` oder `"Mandantennummer"` in `k.datev.platzhalter`). Ein fehlendes Bankkonto sperrt nicht (das Quartalspaket bucht ohne Bankkonto, #23).
- `uebergaben`: alle festgehaltenen Übergaben aller Quartale, neueste zuerst, je `{"nr", "quartal": "2026-4", "jahr", "quartal_nr", "art": "erst"|"nachlieferung", "zeitpunkt" (ISO), "buchungen", "zahlungen"}`; `buchungen` = Zahl der Zeilen in `uebergabe_beleg`, `zahlungen` = in `uebergabe_zahlung`. Fehlt `uebergaben.sqlite`: leere Liste, die Datei entsteht nicht (wie #109).

**`POST /api/uebergaben`** (angemeldet), Körper `{"quartal": "2026-4"}`:
- Quartal nicht in der Reiter-Liste (`uebergaben.quartale`, also nicht vor dem Startdatum und nicht in der Zukunft) oder Form falsch: 400 `{"fehler": "quartal"}`.
- `gesperrt`: 409 `{"fehler": "nummern"}`, nichts entsteht (der Dienst prüft selbst, nicht nur die Seite).
- Sonst `uebergaben.uebergib(k, quartal, jetzt)` im Hintergrund-Thread, `jetzt` = Zeit des Dienstes in Europe/Berlin. `None` (nichts Neues): 409 `{"fehler": "nichts-neu"}`. Erfolg: 201 `{"nr", "art", "buchungen", "zahlungen"}`.
- Archiv nicht lesbar oder Prüfung eines Belegs gescheitert: 503 `{"fehler": "archiv"}`; Datenbank- oder Dateifehler: 503 `{"fehler": "datenbank"}`. In beiden Fällen gilt die Rücknahme aus #108: kein Ordner, kein Eintrag.
- Zwei gleichzeitige Anfragen: `uebergib` arbeitet in `BEGIN IMMEDIATE`, die zweite findet nichts Neues mehr (409) oder legt eine echte Nachlieferung an; nie zweimal dasselbe.

**`GET /api/uebergaben/{nr}/paket`** (angemeldet), `nr` nur Ziffern:
- Unbekannte Nummer: 404 `{"fehler": "unbekannt"}`.
- Der Ordner kommt allein aus `uebergabe.ordner` (relativ zu `daten/`) und muss unter `daten/uebergaben/` liegen. Vor dem Senden wird geprüft: SHA-256 von `Pruefsummen.txt` = gespeicherte `pruefsumme`, jede dort genannte Datei vorhanden und mit passender Prüfsumme, keine weitere Datei im Ordner. Abweichung oder fehlender Ordner: 503 `{"fehler": "pruefsumme"}`, nichts wird gesendet.
- Antwort: `application/zip`, `Content-Disposition: attachment; filename="Uebergabe_2026-Q4_1.zip"` (Ordnername), `Cache-Control: no-store`. Die ZIP enthält den Ordner als oberste Ebene (`2026-Q4_1/…`), Dateien unverändert (`ZIP_STORED`, die Beleg-ZIPs sind schon gepackt), Reihenfolge wie in `Pruefsummen.txt`, dann `Pruefsummen.txt`; feste Zeitstempel aus `uebergabe.zeitpunkt`, damit jeder Download derselben Übergabe Byte für Byte gleich ist.
- Liest nur; Ordner und `uebergaben.sqlite` bleiben unverändert.

**Seite** (unter den beiden Kästen, Wortlaut aus der Freigabe):
- Knopfzeile wie im Entwurf: Knopf „Paket erzeugen und herunterladen“ (mit Download-Symbol aus dem Entwurf), daneben „Offenes bleibt draußen und kommt später mit einer Nachlieferung. Schon Übergebenes wird nie ein zweites Mal geliefert.“
- Der Knopf gilt für den gewählten Reiter. Er ist gesperrt (`disabled`), und der Satz daneben ist ersetzt:
  - bei `gesperrt`: „Erst möglich, wenn Berater- und Mandantennummer eingetragen sind.“ (**neuer Text**, nicht im Entwurf)
  - wenn `kommt.buchungen` und `kommt.zahlungen` des Quartals 0 sind: „In diesem Quartal ist nichts Neues zu übergeben.“ (**neuer Text**, nicht im Entwurf)
- Klick: Knopf gesperrt mit „Paket wird erzeugt …“ (**neuer Text**), `POST /api/uebergaben`. Bei 201 startet der Download über `/api/uebergaben/<nr>/paket` (Link mit `download`), danach lädt die Seite `/api/uebergabe` neu, bleibt auf demselben Reiter, die Kästen zeigen die neuen Zahlen, die Tabelle die neue Zeile oben. Bei 409 „nichts-neu“ oder „nummern“ lädt die Seite ebenso neu (dann greift die passende Sperre). Bei jedem anderen Fehler steht neben dem Knopf „Das Paket ist nicht entstanden, es wurde nichts festgehalten. Bitte nochmal versuchen.“ (**neuer Text**), der Knopf ist wieder frei.
- Abschnitt „Bisherige Übergaben“ nur, wenn es mindestens eine gibt: Tabelle mit den Spalten „Erzeugt am“ (`TT.MM.JJJJ, HH:MM`, Europe/Berlin), „Quartal“ („4. Quartal 2026“), „Art“ („Erstes Paket“ / „Nachlieferung“), „Buchungen“, „Zahlungen ohne Beleg“ (beide rechtsbündig) und je Zeile dem Link „Herunterladen“ (mit Symbol) auf `/api/uebergaben/<nr>/paket`. Die Tabelle zeigt alle Quartale und hängt nicht vom gewählten Reiter ab.
- Farben und Abstände aus `app.css`; Desktop-Breite (ADR-0004).

**Service Worker.** Der Service Worker leitet `/api/…` (außer `/api/texte/`) schon heute unverändert ins Netz; der Download geht also nie über den Vorrat. Bleibt beim Umsetzen zu belegen (AC-9).

## Acceptance Criteria

- **AC-1:** Given angemeldet, Berater- und Mandantennummer gesetzt, für 2026-4 drei gebuchte Belege und eine Zahlung ohne Beleg mit Grund (erfundene Daten, lokales Archiv) / When `POST /api/uebergaben` mit `{"quartal": "2026-4"}` kommt / Then 201 mit `art` `erst`, 3 Buchungen, 1 Zahlung, es gibt `daten/uebergaben/2026-Q4_1/`, und `uebergaben.sqlite` hat genau diese eine Übergabe.
- **AC-2:** Given die Übergabe aus AC-1 und keine neuen Buchungen oder Zahlungen / When derselbe POST noch einmal kommt / Then 409 `nichts-neu`, kein neuer Ordner, kein neuer Eintrag; kommt danach ein weiterer gebuchter Beleg hinzu, ergibt derselbe POST 201 mit `art` `nachlieferung` und genau 1 Buchung (Ordner `2026-Q4_2/`).
- **AC-3:** Given in `[datev]` fehlt die Mandantennummer (bzw. die Beraternummer) / When der POST kommt / Then 409 `nummern`, weder Ordner noch `uebergaben.sqlite` entstehen, und `GET /api/uebergabe` meldet `gesperrt: true`; fehlt nur das Bankkonto, ist `gesperrt` `false`.
- **AC-4:** Given Startdatum 2026-10-01 und heute der 23.12.2026 / When der POST mit `2026-3`, `2027-1` oder `2026-13` kommt / Then 400 `quartal`, nichts entsteht.
- **AC-5:** Given keine Anmeldung / When `POST /api/uebergaben` oder `GET /api/uebergaben/1/paket` kommt / Then 401, nichts entsteht, keine Paketdaten.
- **AC-6:** Given das Archiv ist nicht lesbar (im Test erzwungen) / When der POST kommt / Then 503 `archiv`, kein Ordner und kein Eintrag in `uebergaben.sqlite`.
- **AC-7:** Given die Übergabe aus AC-1 / When `GET /api/uebergaben/1/paket` zweimal kommt / Then beide Antworten sind 200 `application/zip` mit `attachment; filename="Uebergabe_2026-Q4_1.zip"`, Byte für Byte gleich, und die ZIP enthält unter `2026-Q4_1/` genau die Dateien des Ordners mit unverändertem Inhalt (gleiche SHA-256 wie in `Pruefsummen.txt`); `GET /api/uebergaben/99/paket` ergibt 404.
- **AC-8:** Given im Ordner der Übergabe wurde eine Datei verändert, gelöscht oder hinzugefügt, oder `Pruefsummen.txt` passt nicht mehr zur gespeicherten Prüfsumme / When das Paket angefragt wird / Then 503 `pruefsumme` und keine ZIP.
- **AC-9:** Given angemeldet in Desktop-Breite auf der Seite „Übergabe“ mit den Daten aus AC-1 / When „Paket erzeugen und herunterladen“ angeklickt wird / Then lädt der Browser `Uebergabe_2026-Q4_1.zip` herunter, die Kästen zeigen danach unter „Kommt ins Paket“ 0 Buchungen und 0 Zahlungen, der Knopf ist mit „In diesem Quartal ist nichts Neues zu übergeben.“ gesperrt, und „Bisherige Übergaben“ zeigt eine Zeile mit heutigem Datum und Uhrzeit, „4. Quartal 2026“, „Erstes Paket“, 3, 1 und „Herunterladen“.
- **AC-10:** Given die Seite vor dem Klick / When sie angezeigt wird / Then stehen der Knopf und der Satz „Offenes bleibt draußen und kommt später mit einer Nachlieferung. Schon Übergebenes wird nie ein zweites Mal geliefert.“ wörtlich unter den Kästen, und ohne bisherige Übergabe gibt es keinen Abschnitt „Bisherige Übergaben“.
- **AC-11:** Given `gesperrt: true` / When die Seite angezeigt wird / Then ist der Knopf gesperrt, daneben steht „Erst möglich, wenn Berater- und Mandantennummer eingetragen sind.“, und ein Klick schickt keine Anfrage.
- **AC-12:** Given zwei festgehaltene Übergaben (Erstpaket und Nachlieferung, zwei Quartale) / When in der Tabelle „Herunterladen“ der älteren Zeile angeklickt wird / Then lädt der Browser deren ZIP mit ihrem Ordnernamen herunter; die Tabelle zeigt die neuere Zeile oben und „Nachlieferung“ bei der Nachlieferung, unabhängig vom gewählten Reiter.
- **AC-13:** Given `POST /api/uebergaben` antwortet mit 503 / When der Knopf angeklickt wird / Then steht neben dem Knopf „Das Paket ist nicht entstanden, es wurde nichts festgehalten. Bitte nochmal versuchen.“, kein Download startet, und der Knopf ist wieder frei.
- **AC-14:** Given ein Klick auf den Knopf / When die Antwort noch aussteht / Then ist der Knopf gesperrt und zeigt „Paket wird erzeugt …“; ein zweiter Klick schickt keine zweite Anfrage.
- **AC-15:** Given Archiv, `buchungen.sqlite` und `bewegungen.sqlite` vor dem Klick / When ein Paket erzeugt und danach zweimal heruntergeladen wird / Then sind alle drei unverändert, und der Ordner der Übergabe ist nach den Downloads unverändert.

## Was darf sich nicht ändern

- `uebergib`, Paket, Anleitung, `belege datev-uebergabe` und `belege datev-export` (Tests aus #23 und #108 bleiben grün).
- Die Kästen und Reiter aus #109 und die Felder von `GET /api/uebergabe` aus #109 (Tests aus #109 bleiben grün; der #109-Test „kein Knopf, keine Liste“ wird durch AC-10 ersetzt).
- Aufgabenliste, Belege-Ansicht, Tastaturbedienung, Anmeldung.
- Archiv, `buchungen.sqlite` und `bewegungen.sqlite` werden nur gelesen; ein festgehaltener Übergabe-Ordner wird nie verändert.

## Test Plan

- `tests/test_uebergaben.py`: `liste` und `paket_zip` (AC-7, AC-8) mit der erfundenen Datenbank aus `_quartal_bestand`.
- `tests/test_dienst.py`: AC-1 bis AC-8, AC-15 über die drei Wege mit festem `jetzt` und lokalem Archiv.
- `tests/test_oberflaeche.py` (Playwright, Chromium und WebKit): AC-9 bis AC-14, Download über das Download-Ereignis von Playwright; der #109-Test zu AC-10 wird auf die neue Lage angepasst.
- Alle zuerst rot, dann grün; danach die drei Testdateien komplett.

## Manuelle Test-Schritte

Keine (Projektregel). In /60-validate startet Claude den Dienst lokal mit erfundenen Daten und spielt die Seite in Desktop-Breite durch: Paket erzeugen, ZIP öffnen und gegen `Pruefsummen.txt` prüfen, erneut herunterladen, Sperren (hell und dunkel selbst geprüft, dem Betreiber nur hell). Auf dem Server nach der Auslieferung nur lesend: `GET /api/uebergabe` meldet `gesperrt: false` und keine Übergaben. Eine echte Übergabe löst nur der Betreiber mit dem Knopf aus, keine Probeübergabe gegen die echten Daten (sie würde Belege als übergeben festhalten).

## Definition of Done

- Alle AC-Tests grün, betroffene Testdateien und CI grün; Funktionen höchstens 50 Zeilen, App-Code höchstens 250 Zeilen.
- README, `docs/architektur.md`, `docs/betrieb.md` ergänzt; nach Auslieferung auf dem Server eingeschaltet.
- Kein echter Beleg und keine echte Zahlung in Tests, Spec oder Issue.

## Known Limitations

- **Ein Klick hält fest.** Wer das Paket erzeugt, es aber nicht ans Steuerbüro schickt, findet es in „Bisherige Übergaben“ und kann es jederzeit erneut herunterladen; die nächste Nachlieferung enthält es nicht noch einmal. Rückgängig machen lässt sich eine Übergabe nicht (unveränderbar nach #108).
- **Sicherung:** Übergaben und ihre Ordner liegen nur auf dem Server, bis der Betreiber ihre Sicherung einrichtet.
- **Laufendes Quartal:** Der Knopf ist auch im laufenden Quartal frei (ADR-0013 sperrt nur bei fehlenden Nummern); was danach noch gebucht wird, kommt per Nachlieferung.

## Changelog

- 2026-12-23: Mini-Spec erstellt
