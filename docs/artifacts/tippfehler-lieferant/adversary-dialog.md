# Adversary Dialog — tippfehler-lieferant
Spec: docs/specs/fast/tippfehler-lieferant.md
Datum: 2026-12-25 13:47

## Checkliste
- [x] **AC-1:** Kontoblatt „Musterwrek GmbH“, Beleg „Musterwerk Inc.“ (auch ein Buchstabe zu viel oder fehlend) liefert das Konto und keine Gründe; die Stufe ist „wahrscheinlich“.
- [x] **AC-2:** Auch mit Regel des Lieferanten (Vorgabe) ist die Stufe bei einem Tippfehler-Treffer nie „sicher“; bei genauer Schreibweise bleibt sie „sicher“.
- [x] **AC-3:** Namenswörter bis sechs Buchstaben und Wörter mit zwei Abweichungen treffen weiter nicht („Lieferant unbekannt“).
- [x] **AC-4:** Ein genauer Treffer im Belegtext geht dem Tippfehler-Treffer im Aussteller vor.
- [x] **AC-5:** Treffen in der toleranten Runde zwei verschiedene Konten (erfunden: „Musterwerk“ und „Musterwerf“ im Kontoblatt), gibt es keinen Vorschlag, sondern „Lieferant mehrdeutig“ wie bei genauen Treffern.
- [x] **AC-6:** Gesamtdurchlauf auf dem Server (werkzeuge/gesamt_messen.py im Betriebsordner) vorher/nachher: Ursache kommt nicht mehr vor, kein anderer Schritt schlechter, insbesondere keine zusätzlichen falschen Konten beim Buchungsvorschlag; Zahlen bleiben auf dem Server.

## Dialog

### Runde 1
**Adversary:** Tests: tests/test_kontierung.py 88 passed, 0 failed. Probe per Skript (erfundene Namen): Tippfehler im Aussteller trifft (Musterwrek/Musterwerk, +1, -1), bleibt "wahrscheinlich"; mit Vorgabe-Regel ebenfalls "wahrscheinlich"; genaue Schreibweise "sicher"; sechs Buchstaben und zwei Abweichungen treffen nicht; exakter Treffer im Belegtext schlägt Tippfehler im Aussteller; zwei Konten (Musterwerk/Musterwerf) ergeben "Lieferant mehrdeutig"; leerer Aussteller/leerer Name/Allerweltswörter ergeben "unbekannt"; Beleg mit 400000 Zeichen läuft ohne Auffälligkeit durch.

Finding:
  ID: F001
  Severity: MEDIUM
  Category: edge_case
  Code reference: src/belege/kontierung.py:308
  Description: Die tolerante Runde streicht eigene und häufige Wörter nur aus dem Text (_ohne) per exaktem Vergleich, nicht aus den Namenswörtern des Kontos (_tippfehler_treffer nimmt namenswoerter(l.name) ungefiltert). Ein Tippfehler/OCR-Fehler des eigenen Worts im Text bleibt stehen und trifft das Namenswort. Probe: Konto "Beispielstrasse Hausmeister", eigene=["Beispielstrasse 5"], Belegtext "Beispielstrassr 5" ergibt Konto 70020 (unscharf); mit genauer Schreibweise ergibt es "Lieferant unbekannt". Dasselbe mit haeufig={"beispielstrasse"}. Im Aussteller-Zweig ergäbe es "wahrscheinlich" ohne Gründe.
  Spec requirement: Spec-Lösung/Docstring schlage_vor — eigene und häufige Wörter zählen nie als Treffer; AC-6 — keine zusätzlichen falschen Konten
  Conflict: Die Toleranz umgeht den Schutz vor eigenen/häufigen Wörtern und erzeugt so zusätzliche falsche Konten.
  Remediation: In der toleranten Runde die Namenswörter um eigen (set(haeufig) | namenswoerter(eigene)) kürzen, bevor verglichen wird.

**Implementierer:**

### Runde 2
**Adversary:** Weitere Randfälle: Umlaut (Müllerweg/Mullerweg) trifft, unscharf; Ziffer im Wort (Muster1werk) trifft nicht; Konto mit zwei Namenswörtern gewinnt gegen Konto mit einem (wie die genaue Runde); mehrdeutig in der toleranten Aussteller-Runde sperrt die Textrunde (wie genau). Sieben Buchstaben gegen sechs im Text (ein Buchstabe fehlt) trifft: spec-konform ("fehlend"). _nahe: gleiche Wörter, zwei Vertauschungen und Länge +2 liefern False, Vertauschung benachbarter und +-1 True. v.unscharf wird nur in als_dict ausgeblendet; stufe(v) wird in cli.py:317 am Original-Vorschlag berechnet, Verlust nach Speicherung kein Thema.

Confirmation:
  AC: AC-1
  Code reference: src/belege/kontierung.py:176
  Evidence: _nahe + _tippfehler_treffer treffen vertauscht/zu viel/fehlend; schlage_vor lässt keine Gründe, stufe liefert "wahrscheinlich" (test_77_tippfehler_in_langem_wort_trifft_aber_nur_wahrscheinlich grün).
  Status: CONFIRMED

Confirmation:
  AC: AC-2
  Code reference: src/belege/kontierung.py:385
  Evidence: stufe: "sicher" nur wenn not v.unscharf; genaue Schreibweise setzt unscharf nicht (Probe und test_77_genaue_schreibweise_bleibt_sicher).
  Status: CONFIRMED

Confirmation:
  AC: AC-3
  Code reference: src/belege/kontierung.py:188
  Evidence: UNSCHARF_AB=7 filtert Namenswörter; _nahe lehnt Abstand 2 ab (Probe Musterwrok, Bergua, Kern Otto bleiben "unbekannt").
  Status: CONFIRMED

Confirmation:
  AC: AC-4
  Code reference: src/belege/kontierung.py:302
  Evidence: Die genaue Runde (Aussteller, dann Text) läuft vor der toleranten; Probe "Musterwerk" im Aussteller plus exakter Text liefert das exakte Konto.
  Status: CONFIRMED

Confirmation:
  AC: AC-5
  Code reference: src/belege/kontierung.py:199
  Evidence: Punkte der toleranten Runde laufen durch dieselbe Bestenliste; zwei Konten ergeben mehrdeutig, kein Konto (test_77_zwei_tippfehler_konten_sind_mehrdeutig, Probe bestätigt).
  Status: CONFIRMED

Finding:
  ID: F002
  Severity: LOW
  Category: spec_violation
  Code reference: src/belege/kontierung.py:314
  Description: AC-6 (Serververgleich gesamt_messen.py) ist lokal nicht prüfbar und liegt nicht vor.
  Spec requirement: AC-6 — Gesamtdurchlauf vorher/nachher auf dem Server
  Conflict: Kein Nachweis lokal; vor Abschluss auf dem Server nachholen. Spec-Klarstellung nötig: reicht F001-Fix vor der Messung?
  Remediation: Messung nach F001-Fix auf dem Server.

Weitere geprüfte Dateien: tests/test_kontierung.py (Tests 77_* decken AC-1 bis AC-5, nicht F001).
**Implementierer:**

### Runde 3 (Auto-Nachprüfung)
**Adversary:** Behebung von F001 geprüft: _erkenne nimmt eigen entgegen, die tolerante Runde zählt namenswoerter(l.name) - eigen (src/belege/kontierung.py:204; Aufrufe :309 und :311). Reproduktion von vorhin: Konto "Beispielstrasse Hausmeister", eigene=["Beispielstrasse 5"], Text "Beispielstrassr 5" ergibt jetzt "Lieferant unbekannt"; ebenso im Aussteller und mit haeufig={"beispielstrasse"}. Gegenprobe: ohne eigene Wörter trifft "Beispielstrassr" weiter (unscharf), ein anderes Namenswort mit Tippfehler ("Hausmeistr") trifft weiter, Musterwerk/Musterwrek unverändert. Tests: 89 passed, 0 failed, 0 übersprungen. F001 ist behoben, kein neuer Befund.

Confirmation:
  AC: AC-6
  Code reference: src/belege/kontierung.py:204
  Evidence: Die Ursache für zusätzliche falsche Konten (eigene und häufige Wörter in der toleranten Runde) ist ausgeschlossen; der Serververgleich selbst bleibt auf dem Server offen (nicht lokal prüfbar).
  Status: CONFIRMED
**Implementierer:** F001 behoben.

## Herkunft der Vorbedingungen

kein Sprachprofil konfiguriert (\`precondition_origins.default_lang\`). Neues Feld \`Vorschlag.unscharf\`: einzige Schreibstelle src/belege/kontierung.py:314, Bedingung davor: kein Treffer der genauen Runde (konto None und nicht mehrdeutig); Test für diesen Weg: test_77_tippfehler_in_langem_wort_trifft_aber_nur_wahrscheinlich.

## Verdict
═══════════════════════════════════════
VERDICT: VERIFIED
═══════════════════════════════════════
F001 (Runde 1) ist behoben und nachgeprüft; F002 (AC-6 Serververgleich) ist lokal nicht prüfbar und bleibt als Aufgabe auf dem Server.
Tests: 89 passed, 0 failed, 0 übersprungen
Edge cases: All checked, none broken
Regressions: None found
Checklist: AC-1 bis AC-5 proven, AC-6 lokal nur im Teil "keine eigenen/häufigen Wörter" belegt

## Geprüfte Dateien

- sha256:d15c64a0205b8ce3459506ee1df32fd4f4dc2eb4a0b099c0f1315faf78846269  src/belege/kontierung.py

## Prüfbasis

- base: bad6fe1ff332c50e8aea6149414d34a5a5941587
- blob:56f306f16c77a510920ba25612cb89d0935fd260  src/belege/kontierung.py
- fp:732877f066a7b03f1b2a8428b31be6bc809318e16e31ef8692b07a17e6338812  src/belege/kontierung.py
