# Mini-Spec: Symbol, Manifest und Anmelde-Mail in der grünen Palette

Issue: #174. Workflow: `buha-restfarben`, Fast Track. Grundlage: ADR 0024.

## Problem und Ziel

Seit #165 ist die Oberfläche grün. Das Symbol auf dem Home-Bildschirm, die Farben in der Beschreibung der installierbaren App (Manifest) und die Anmelde-Mail sind noch blau. Ziel: überall dieselbe Palette.

## Festlegungen

1. **Manifest** (`src/belege/dienst.py`): `background_color` und `theme_color` sind `#F2F4F0`.
2. **Symbol** (`src/belege/web/symbol.svg`): Fläche und Haken `#1F6F5B`, Beleg weiß, Form unverändert. Die vier PNG-Dateien werden mit `werkzeuge/symbole.py` neu erzeugt.
3. **Anmelde-Mail** (`mail_html` in `src/belege/anmeldung.py`): Grund `#F2F4F0`, Text `#1A2521`, gedämpft `#4C5752`, Rahmen `#D3D9D0`, Code-Kasten Fläche `#E8EBE5` mit Rahmen `#D3D9D0`, Code in `#1F6F5B`. Aufbau und Wortlaut unverändert, nur helle Fassung wie bisher.
4. Keine neuen Texte, Abhängigkeiten oder Schnittstellen.

## Scope

`src/belege/dienst.py`, `src/belege/anmeldung.py`, `src/belege/web/symbol.svg`, vier PNG-Symbole, Tests in `tests/test_dienst.py` und `tests/test_anmeldung.py` (erfundene Daten). Unter 20 Zeilen App-Code.

## Acceptance Criteria

- **AC-1:** `GET /manifest.webmanifest` nennt als `background_color` und als `theme_color` jeweils `#F2F4F0`; der übrige Inhalt bleibt unverändert.
- **AC-2:** `symbol.svg` enthält als Farben nur `#1F6F5B` und Weiß; die randlosen PNG-Symbole haben am Eckpunkt `#1F6F5B`, die übrigen bleiben dort durchsichtig, alle Kantenlängen unverändert.
- **AC-3:** Die gestaltete Anmelde-Mail verwendet ausschließlich die Farben aus Festlegung 3 und Weiß; keine der bisherigen blauen oder blaugrauen Farbwerte kommt mehr vor.
- **AC-4:** Betreff, reiner Text und Wortlaut der Anmelde-Mail bleiben unverändert; die bestehenden Tests der Anmeldung bleiben grün.

## Test Plan

Zuerst rot: Manifest-Farben (AC-1), Eckpunkt der Symbole und Farben im SVG (AC-2), Farbwerte der Mail (AC-3). Danach Gesamtlauf, lokaler Dienst mit erfundener Adresse: Manifest abrufen, Anmelde-Mail aus der Mail-Datei als Bild rendern, neues Symbol ansehen.

## Definition of Done

Tests grün, Durchlauf belegt, Bild im Issue, ausgeliefert und auf dem Server aktiv, Issue geschlossen.
