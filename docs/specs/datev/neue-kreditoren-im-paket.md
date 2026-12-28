---
entity_id: neue-kreditoren-im-paket
type: feature
created: 2026-12-28
updated: 2026-12-28
status: draft
version: "1.0"
workflow: 376-lieferanten-ins-paket
tags: [datev, uebergabe, paket, lieferant]
test_targets: [tests/test_uebergaben.py, tests/test_datev.py, tests/test_buchungen.py]
---

# Neu angelegte Lieferanten im Quartalspaket

## Approval

- [ ] Approved

## GitHub Issue

- **Issue:** #376 (Teil 2 von #374, Epic #367)

## Purpose

Seit #374 legt BuHa beim Prüfen einer Buchung neue Lieferanten mit eigener Kreditornummer an (`lieferant_neu`). Das Steuerbüro kennt diese Nummern nicht; ohne Hinweis passt der Buchungsstapel nicht zu seinem Kreditorenbestand. Die Anleitung im Quartalspaket nennt deshalb jeden in BuHa angelegten Lieferanten, der noch in keiner Übergabe genannt wurde und noch nicht im Kontoblatt steht, mit Nummer und Namen.

## Source

- **File:** `src/belege/uebergaben.py`, `src/belege/datev/paket.py`, `src/belege/buchungen.py`
- **Identifier:** `uebergaben.uebergib`, `uebergaben._halte_fest`, Tabelle `uebergabe_lieferant`, `paket.Begleit.lieferanten`, `paket._anleitung_quartal`, `buchungen.Speicher.unbekannte_lieferanten`

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `buchungen.lieferant_neu` (#374) | table | in BuHa angelegte Lieferanten (Nummer, Name), nur lesend |
| `buchungen.konto_name` | table | Kontoblatt des Steuerbüros; Nummer mit art `lieferant` dort = Steuerbüro kennt sie schon |
| `uebergaben.sqlite` | database | festgehaltene Übergaben; neue Tabelle `uebergabe_lieferant` |
| ADR-0043 | adr | Nummernvergabe beim Anlegen, Kollisionsfall mit unbekannten Kreditoren des Steuerbüros |

## Scope

- **Affected Files:** `src/belege/uebergaben.py` (+25), `src/belege/datev/paket.py` (+15), `src/belege/buchungen.py` (+12), `docs/adr/0044-neue-kreditoren-nur-in-der-anleitung.md` (neu), `docs/adr/README.md`, `docs/datev-export.md`, `changes/376-lieferanten-ins-paket.md`; Tests in `tests/test_uebergaben.py`, `tests/test_datev.py`, `tests/test_buchungen.py`
- **Estimated Changes:** ~+55 LoC App-Code in 3 Dateien (unter der Grenze von 5 Dateien / 250 Zeilen)

## Implementation Details

**Entscheidung: kein DATEV-Stammdatensatz, nur Nennung in der Anleitung** (Beleg im Issue-Kommentar vom 28.12.2026, ADR-0044). Kurz: Der Stammdaten-Import (EXTF Kategorie 16) überschreibt Konten gleicher Nummer; BuHa kennt nicht alle Kreditoren des Steuerbüros (ADR-0043), ein Import könnte einen fremden Kreditor still umbenennen. Die Nennung lässt das Steuerbüro die Kollision beim Anlegen bemerken.

**Lesen (buchungen.py):** `Speicher.unbekannte_lieferanten() -> dict[int, str]`: Nummer → Name aus `lieferant_neu`, ohne Nummern, die in `konto_name` mit art `lieferant` stehen; ohne Tabelle `lieferant_neu` (alter Stand) leer. Nur lesend, nutzt die vorhandene Hilfsfunktion `_neue_lieferanten`.

**Auswahl (uebergaben.py):** „seit der letzten Übergabe“ = in `unbekannte_lieferanten()` und noch nicht in `uebergabe_lieferant`. Kein Vergleich von Zeitstempeln (Übergaben in Berliner Zeit bzw. ohne Zone, Lieferanten in UTC).

```sql
CREATE TABLE IF NOT EXISTS uebergabe_lieferant (nummer INTEGER PRIMARY KEY,
  uebergabe INTEGER NOT NULL REFERENCES uebergabe(nr), name TEXT NOT NULL)
```

Unveränderbar wie die übrigen Tabellen: Trigger gegen UPDATE, DELETE und Ersetzen (über die vorhandenen Tupel in `TABELLEN`). Eine Probe auf einem vorhandenen Speicher ohne die Tabelle (alter Stand, nur lesend geöffnet) behandelt „keine Tabelle“ als „noch nichts genannt“.

**Ablauf in `uebergib`:**
1. Neue Lieferanten nach der Prüfung „nichts Neues → None“ bestimmen: ohne neue Belege oder Zahlungen entsteht weiterhin kein Paket, die Lieferanten warten aufs nächste.
2. Liste nach Nummer sortiert in `Begleit.lieferanten` (Liste von `(nummer, name)`).
3. Echte Übergabe: in `_halte_fest` je Lieferant eine Zeile `uebergabe_lieferant` in derselben Transaktion wie die Übergabe. Probe: nennt, hält nichts fest.

**Anleitung (paket.py, `_anleitung_quartal`):** vor dem Abschnitt zum Stapel, nur wenn `b.lieferanten` nicht leer:

```
NEUE KREDITOREN
Diese Lieferanten wurden seit der letzten Übergabe in unserem Belegsystem angelegt. Bitte legen Sie
sie vor dem Import des Buchungsstapels als Kreditoren an. Ist eine Nummer bei Ihnen schon vergeben,
bitte nicht überschreiben, sondern uns melden.
  70012  Muster Druck GmbH
  70013  Beispiel Software AG
```

Der TOML-Export (`_anleitung`) bleibt unverändert.

## Expected Behavior

- **Input:** Quartal, `buchungen.sqlite` mit `lieferant_neu` und `konto_name`, `uebergaben.sqlite`
- **Output:** Abschnitt „NEUE KREDITOREN“ in `ANLEITUNG_Steuerberater.txt` des Quartalspakets
- **Side effects:** Echte Übergabe schreibt Zeilen in `uebergabe_lieferant`; `buchungen.sqlite` wird nur gelesen

## Error Handling

- Scheitert das Paket nach dem Anlegen des Ordners, wird wie bisher der Ordner entfernt und die Transaktion zurückgerollt; dann ist auch kein Lieferant als genannt festgehalten.
- Fehlt `lieferant_neu` (alter Stand) oder `uebergabe_lieferant` (Probe auf altem Speicher): kein Fehler, leere Menge.

## Known Limitations

- Kein Stammdatensatz (siehe ADR-0044); das Steuerbüro legt die Kreditoren von Hand an.
- Die Übersicht je Quartal in BuHa zeigt die neuen Lieferanten nicht; sichtbar ist nichts in der Oberfläche.
- Ein Lieferant, der nach seiner Nennung umbenannt würde, wird nicht erneut genannt (Umbenennen gibt es nicht, Nicht-Ziel).

## Definition of Done

Fertig ist diese Änderung, wenn:

- [ ] Jede Acceptance Criterion unten ist durch einen automatischen Test belegt
- [ ] Ein Quartalspaket aus einem erfundenen Bestand mit einem in BuHa angelegten Lieferanten zeigt in der Anleitung den Abschnitt mit Nummer und Namen; ein zweites Paket nennt ihn nicht mehr
- [ ] Keine bestehende Funktion ist dabei kaputtgegangen (Regressionslauf grün)
- [ ] Notizdatei `changes/376-lieferanten-ins-paket.md` liegt bei (Format: `changes/README.md`); `CHANGELOG.md` und Versionsnummer bleiben unberührt, beides setzt `release.yml`

## Acceptance Criteria

- **AC-1:** Given ein in BuHa angelegter Lieferant (70012, „Muster Druck GmbH“), der noch in keiner Übergabe genannt wurde und nicht im Kontoblatt steht, und ein neuer gebuchter Beleg im Quartal / When eine echte Übergabe des Quartals entsteht / Then enthält die Anleitung den Abschnitt „NEUE KREDITOREN“ mit „70012“ und „Muster Druck GmbH“ vor dem Abschnitt zum Stapel, und `uebergabe_lieferant` hält 70012 mit der Nummer dieser Übergabe fest
  - Test: `tests/test_uebergaben.py::test_376_ac1_echte_uebergabe_nennt_und_haelt_fest`, `tests/test_datev.py::test_376_ac1_anleitung_nennt_neue_kreditoren_vor_dem_stapel`

- **AC-2:** Given der Lieferant 70012 wurde in einer früheren Übergabe (auch eines anderen Quartals) genannt / When eine weitere Übergabe mit neuen Belegen entsteht / Then nennt deren Anleitung 70012 nicht mehr; ohne weitere neue Lieferanten fehlt der Abschnitt „NEUE KREDITOREN“ ganz
  - Test: `tests/test_uebergaben.py::test_376_ac2_frueher_genannt_nicht_mehr`, `tests/test_datev.py::test_376_ac2_ohne_neue_lieferanten_kein_abschnitt`

- **AC-3:** Given ein in BuHa angelegter Lieferant, dessen Nummer inzwischen im Kontoblatt als Lieferant steht / When eine Übergabe entsteht / Then wird er nicht genannt und nicht in `uebergabe_lieferant` festgehalten
  - Test: `tests/test_uebergaben.py::test_376_ac3_im_kontoblatt_nicht_genannt`, `tests/test_buchungen.py::test_376_ac3_unbekannte_lieferanten_ohne_die_im_kontoblatt`

- **AC-4:** Given ein noch nicht genannter angelegter Lieferant / When eine Probe des Quartals erzeugt wird / Then nennt die Anleitung der Probe ihn, `uebergabe_lieferant` bleibt leer, und die nächste echte Übergabe nennt ihn ebenfalls
  - Test: `tests/test_uebergaben.py::test_376_ac4_probe_nennt_haelt_nichts_fest`

- **AC-5:** Given ein noch nicht genannter angelegter Lieferant, aber keine neuen Belege und keine neuen Zahlungen im Quartal / When eine Übergabe angestoßen wird / Then entsteht wie bisher kein Paket, und der Lieferant bleibt für die nächste Übergabe ungenannt
  - Test: `tests/test_uebergaben.py::test_376_ac5_ohne_neues_kein_paket_lieferant_wartet`

- **AC-6:** Given eine festgehaltene Zeile in `uebergabe_lieferant` / When jemand sie ändern, löschen oder per INSERT OR REPLACE ersetzen will / Then lehnt die Datenbank das mit „Übergaben sind unveränderbar“ ab
  - Test: `tests/test_uebergaben.py::test_376_ac6_uebergabe_lieferant_unveraenderbar` (update, delete, ersetzen)

- **AC-7:** Given ein `uebergaben.sqlite` aus altem Stand ohne Tabelle `uebergabe_lieferant` und ein `buchungen.sqlite` ohne `lieferant_neu` / When eine Probe bzw. Übergabe entsteht / Then gibt es keinen Fehler; ohne angelegte Lieferanten fehlt der Abschnitt
  - Test: `tests/test_uebergaben.py::test_376_ac7_alter_stand_ohne_tabellen_kein_fehler`, `tests/test_uebergaben.py::test_376_ac7_alter_uebergaben_speicher_probe_nennt`, `tests/test_buchungen.py::test_376_ac7_unbekannte_lieferanten_ohne_tabelle_leer`

- **AC-8:** Given der Paketbau scheitert nach dem Anlegen des Ordners / When `uebergib` abbricht / Then ist kein Lieferant als genannt festgehalten, und die nächste Übergabe nennt ihn
  - Test: `tests/test_uebergaben.py::test_376_ac8_abbruch_haelt_keinen_lieferanten_fest` (paketbau, festhalten)

## Test Plan

Automated tests (linked to AC above):
- `pytest tests/test_uebergaben.py tests/test_datev.py tests/test_buchungen.py`
- Durchlauf: `belege datev-uebergabe --quartal … --ausgabe <neuer Ordner>` (Probe) bzw. Übergabe über den lokalen Dienst mit erfundenem Bestand, Anleitung gelesen, Auszug ins Issue

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** ADR-0044 (neu): Neue Kreditoren gehen nur als Nennung in der Anleitung ans Steuerbüro, kein DATEV-Stammdatensatz
- **Rationale:** Stammdaten-Import überschreibt Konten gleicher Nummer, BuHa kennt nicht alle Kreditoren des Steuerbüros (ADR-0043). Alternative, die kippen würde: Das Steuerbüro bestätigt, dass es einen Stammdatensatz importieren will und Nummernkollisionen ausgeschlossen sind; dann Satz mit Konto, Name und Adressatentyp 2 nachrüsten.

## Changelog

- 2026-12-28: Initial spec created
