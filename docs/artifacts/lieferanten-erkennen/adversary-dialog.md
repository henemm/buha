# Adversary Dialog — lieferanten-erkennen
Spec: docs/specs/fast/lieferanten-erkennen.md
Datum: 2026-12-24 09:08

## Checkliste
- [x] **AC-1:** Given Lieferant „MuP Service“ und Lieferant „Musterstadt Druck“ im Kontoblatt, `anschrift = ["Musterstadt"]` / When ein Beleg von „MuP Service“ mit Empfängeranschrift in Musterstadt vorgeschlagen wird / Then ist das Konto von „MuP Service“ gewählt und der Grund nicht „Lieferant mehrdeutig“.
- [x] **AC-2:** Given dieselben Lieferanten und `anschrift = ["Musterstadt"]` / When in einem Beleg nur „Musterstadt“ trifft / Then gibt es keinen Lieferanten-Vorschlag (Grund „Lieferant unbekannt“); ohne `anschrift` wäre „Musterstadt Druck“ gewählt (Gegenprobe).
- [x] **AC-3:** Given ein Lieferant „MuP Service“ / When der Text „MuPa“ oder „Kmup“ enthält, aber nicht „MuP“ als eigenes Wort / Then zählt das nicht als Treffer für „MuP“; Füllwörter wie „und“ oder „für“ zählen nie.
- [x] **AC-4:** Given ein Beleg der Schreibweise „Erfunden Druck GmbH“ wurde mit „Stimmt so“ auf Konto 70020 / Gegenkonto 6600 / Schlüssel 401 entschieden und das Konto ist sonst mehrdeutig / When ein zweiter Beleg derselben Schreibweise (auch in anderer Groß- und Kleinschreibung oder Zeichensetzung) kontiert wird / Then lautet der Vorschlag 70020 / 6600 / 401 mit Stufe „sicher“.
- [x] **AC-5:** Given für dieselbe Schreibweise gibt es zwei Entscheidungen / When kontiert wird / Then gilt die jüngere; ist für deren Konto eine Regel jünger als die Entscheidung, gelten Gegenkonto und Schlüssel dieser Regel.
- [x] **AC-6:** Given ein Beleg ohne Aussteller oder mit einer noch nie entschiedenen Schreibweise / When kontiert wird / Then läuft die Erkennung wie bisher über die Namenswörter; alle bisherigen Tests in `tests/test_kontierung.py` bleiben grün.
- [x] **AC-7:** Given `config.toml` ohne `anschrift` / When `belege kontieren` läuft / Then funktioniert es wie bisher (leere Liste), und die Belegerkennung ändert ihr Ergebnis durch `anschrift` nie.

## Dialog

### Runde 1
**Adversary:** Alle sieben AC mit eigenen Proben bestätigt (Suite grün: 1362 bestanden, 1 übersprungen). Befunde:
- F1 (MEDIUM, edge_case): `haeufige_woerter` zählte Dreibuchstaben-Wörter als Teilstring („mup“ in „mupa“), Kurzname könnte fälschlich als häufig ausgeblendet werden.
  Code reference: src/belege/kontierung.py:213
- F2 (LOW, edge_case): Gleichstand der Zeitpunkte zweier Entscheidungen derselben Schreibweise, Lesereihenfolge ohne ORDER BY.
  Code reference: src/belege/buchungen.py:138
- F3 (LOW): „Regel gleich alt wie Entscheidung“ in AC-5 nicht ausdrücklich geregelt.
Verdict Runde 1: AMBIGUOUS.

**Implementierer:**
- F1 behoben: Zählung mit derselben Wortgrenzen-Regel wie `_erkenne`/`_ohne`. Test `test_2_f1_haeufige_woerter_kurzname_nur_als_ganzes_wort` (vorher rot).
 
  Code reference: src/belege/kontierung.py:145
 
  Code reference: src/belege/kontierung.py:219
- F2 behoben: `lese` sortiert nach `zeitpunkt, rowid`, `bekannte_aussteller` nimmt bei Gleichstand die später gelesene Entscheidung. Tests `test_2_f2_gleicher_zeitpunkt_spaeter_gelesene_entscheidung_gilt`, `test_2_f2_lese_entscheidungen_nach_zeitpunkt_und_einfuegung` (vorher rot).
 
  Code reference: src/belege/buchungen.py:147
 
  Code reference: src/belege/kontierung.py:197
- F3: siehe Klarstellungen, keine Änderung.

### Runde 2
**Adversary:** F1 und F2 mit eigenen Proben als behoben bestätigt; Wörter ab vier Buchstaben verhalten sich in `haeufige_woerter` wie bisher; keine Regression durch die Sortierung (Schema unverändert, `rowid` vorhanden). Gezielter Lauf 94 bestanden. Keine neuen Findings. Verdict Runde 2: VERIFIED.

**Implementierer:** Keine weiteren Änderungen. Belege der übrigen geänderten Dateien:
- (Zuordnung `bekannt`, eigene Namen plus Anschrift an `schlage_vor`)
  Code reference: src/belege/cli.py:306
- (`[erkennung] anschrift`, Standard leere Liste, AC-7)
  Code reference: src/belege/config.py:98
- (Feld `Regeln.anschrift`, von der Empfängerprüfung nicht genutzt)
  Code reference: src/belege/erkennung.py:75
-
 
  Code reference: src/belege/zuordnung.py:81
  Code reference: src/belege/zuordnung.py:121 (`namenswoerter(..., 4)`: Zahlungszuordnung verhält sich wie vor der Änderung)
- `namenswoerter` ab drei Buchstaben; `schlage_vor` mit `bekannt`
  Code reference: src/belege/kontierung.py:140
  Code reference: src/belege/kontierung.py:222

## Klarstellungen

- AC-5 „jünger“ heißt strikt jünger: Hat eine Regel denselben Zeitpunkt wie die Entscheidung, gelten die Werte der Entscheidung (bei „geändert“ sind beide identisch, weil die Regel im selben Zug entsteht). Tech-Lead-Auslegung, kein Produktumfang betroffen.
- `src/belege/zuordnung.py` steht nicht im Scope der Spec; die Änderung hält dort nur das bisherige Verhalten (Grenze vier Buchstaben) fest.

## Herkunft der Vorbedingungen

Kein Sprachprofil (`precondition_origins.default_lang`) in der Projektkonfiguration; alle Testvorbedingungen sind erfundene Daten, die die Tests selbst anlegen (tmp_path, erfundenes Kontoblatt, `Speicher.entscheide`).

## Verdict
VERDICT: VERIFIED

## Geprüfte Dateien

- sha256:0c985877fd56177649a851204e2270be6590499ace152d8d907d888670e8a2fa  src/belege/buchungen.py
- sha256:0d9d1fafe22e5e3473ece879fcb3947fed83225d6b5ec4f20a9c4513575e0286  src/belege/cli.py
- sha256:4f89fa831c660d96051407d8f9fa20e6116c9e8726eb3e61358119edc99ed99a  src/belege/config.py
- sha256:38760e4701c5624210739b9973918c2fc19a82d3062184726041ec05cb52825d  src/belege/erkennung.py
- sha256:7e0bc0b05e2e3b151df0ca6f4d10ea2d9a212278624b01ec0952329947fc48d6  src/belege/kontierung.py
- sha256:bcb5bcfee562ac74cb07c2169c48b402fa90052b446e7b75e718387685d85b9b  src/belege/zuordnung.py

## Prüfbasis

- base: 72aa45062aca5514f632f79a29f29f77a15f2eb1
- blob:a4e1ef17d8ca6fad651d92168ee8ad4f327c9051  src/belege/buchungen.py
- blob:7b3138108aeedd05721ed06a47f4ad0d448c22a9  src/belege/cli.py
- blob:b657dcae988bc050e9e34b145bfc708cd4b91d60  src/belege/config.py
- blob:a999e1c000b499157d9841e32e61026b91f5ff8b  src/belege/erkennung.py
- blob:2970ca57bda6b8fc8df5e0d2467c58247aceadb8  src/belege/kontierung.py
- blob:22c10a086935f27fd62633c0853726ec9afa2a46  src/belege/zuordnung.py
- fp:4bfb138f1488062417a04039546c5c0f08917bbd9f00a4282e9cf7a11ede4164  src/belege/buchungen.py
- fp:1e248ed76e6253a065f194b50affdc5e14b01004e5e7894e9feb80c6ee50e99b  src/belege/cli.py
- fp:0c7f2cb56a6a3366c161cfefbddad3dd0843e2b3ff5b1a7d64d65f41b8d0ce2f  src/belege/config.py
- fp:0df712dad476fa88470e0975053135cbf673dba02e20fc5ec7156f032d1b962a  src/belege/erkennung.py
- fp:84930cf87b7a124835dbb4921c864495125927d3baf558de6228edd5d3676e2b  src/belege/kontierung.py
- fp:8570ea784411926fcfad8b4654b5eedf01393f4bd5b7b36e936b555158604942  src/belege/zuordnung.py
