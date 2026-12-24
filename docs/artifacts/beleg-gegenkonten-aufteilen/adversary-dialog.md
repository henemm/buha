# Adversary Dialog — beleg-gegenkonten-aufteilen
Spec: docs/specs/fast/beleg-gegenkonten-aufteilen.md
Datum: 2026-12-24 15:46

## Checkliste
- [x] **AC-1:** Given ein offener Beleg mit einem Steuersatz (erfunden, 119,00 €, 19 %) / When `entscheide` mit zwei gültigen Gegenkonto-Teilen (z. B. 80,00 € auf 6815, 39,00 € auf 6805) aufgerufen wird / Then ist die Entscheidung mit diesen Teilen gespeichert und `gebuchte` liefert den Beleg mit genau diesen Teilen samt Gegenkonto und dem Schlüssel des Belegs.
- [x] **AC-2:** Given derselbe Beleg / When Teile mit falscher Summe, doppeltem Gegenkonto, unbekanntem Gegenkonto, Betrag ≤ 0, nicht ganzzahligem Betrag, nur einem Teil, leerer Liste oder gemischt mit Steuer-Teilen übergeben werden / Then wirft `entscheide` ValueError und `entscheidung` bleibt leer.
- [x] **AC-3:** Given ein Beleg „mehrere Steuersätze“ oder ohne bekannten Betrag / When Gegenkonto-Teile übergeben werden / Then wird abgelehnt (ValueError); Given Steuer-Teile aus #3 / Then wirken sie unverändert.
- [x] **AC-4:** Given der Dienst / When der Entscheiden-Aufruf Gegenkonto-Teile enthält / Then antwortet er bei gültigen Teilen 200 und speichert sie, bei ungültigen Teilen oder falscher Form (Betrag als Text, Gegenkonto fehlt) 400 `werte` und speichert nichts.
- [x] **AC-5:** Given ein so entschiedener Beleg / When das Quartalspaket entsteht / Then enthält der DATEV-Stapel je Teil eine Buchungszeile mit eigenem Betrag, dem Gegenkonto des Teils, gleichem BU und gleichem Belegfeld; die Summe ist das Belegbrutto.
- [x] **AC-6:** Given eine Datenbank mit Entscheidungen im alten Format (drei Werte je Teil) / When `gebuchte` sie liest / Then läuft alles ohne Fehler, die Teile sind ohne Gegenkonto wie bisher.
- [x] **AC-7:** Given ein Beleg in Fremdwährung mit Gegenkonto-Teilen / When `gebuchte` ihn umrechnet / Then bleibt je Teil das Gegenkonto, die Summe ist der Euro-Betrag.
- [x] **AC-8:** Given eine übergebene Momentaufnahme / When sich die Gegenkonten der Teile unterscheiden oder ein ohne Teile übergebener Beleg Gegenkonto-Teile bekommt / Then meldet der Vergleich den Beleg als geändert; bei gleichen Teilen nicht.

## Dialog

### Runde 1
**Adversary:** Alle 8 ACs gegen den Stand im Arbeitsordner geprüft (540 Tests grün, Probierskripte im Scratchpad). Beweise:
- AC-1:
Code reference: src/belege/buchungen.py:338 (Speichern) und src/belege/buchungen.py:284 (Lesen)
   Probe 8000 auf 6815 plus 3900 auf 6805 gibt gespeichert [["402",8000,null,6815],["402",3900,null,6805]], gebuchte liefert beide Teile mit Gegenkonto.
- AC-2:
Code reference: src/belege/buchungen.py:133
   bool, None, Float, Text als Gegenkonto/Betrag, Extra-Schlüssel, Lieferantenkonto, falsche Summe, ein Teil, leere Liste, Betrag <= 0, Mischung: alle ValueError, entscheidung leer.
- AC-3:
Code reference: src/belege/buchungen.py:134
   „mehrere“ und Betrag unbekannt abgelehnt, Steuer-Teile aus #3 unverändert.
- AC-4:
Code reference: src/belege/dienst.py:540 und src/belege/dienst.py:563
   ungültige Form gibt 400 werte, nichts gespeichert; gültig 200.
- AC-5:
Code reference: src/belege/datev/paket.py:190
   Konto je Teil, BU/Belegfeld vom Beleg, Summe 119,00.
- AC-6:
Code reference: src/belege/buchungen.py:284 (len==4 trennt altes Format)
   Tests grün.
- AC-7:
Code reference: src/belege/buchungen.py:62
   fünf Euro-Beträge, Summe stimmt, Gegenkonto bleibt.
- AC-8:
Code reference: src/belege/uebergaben.py:101, src/belege/uebergaben.py:123, src/belege/uebergaben.py:151
   getauschte Konten gelten als geändert, gleiche Teile nicht.
Funde: F001 LOW edge_case: Fremdwährung mit sehr kleinem Euro-Betrag kann Teil mit 0 Cent ergeben (Probe Euro=1), bestehende Rundung aus #145/#3, evidence src/belege/buchungen.py:62. F002 LOW: Textliste zeigt Gegenkonto nicht, evidence src/belege/datev/paket.py:381, gehört in Auslieferung 2.
**Implementierer:** F001: unverändert aus #145/#3, nicht Teil dieser Spec; wird nicht behoben. F002: laut Spec Oberfläche, Auslieferung 2.

### Runde 2
**Adversary:** Gegenprüfung der eigenen Behauptungen: 400 bei teile=null kommt aus der Formprüfung, die schon vor #8 so war; erneutes Entscheiden wirft weiter ValueError; Vorschlag mit eigenen Steuer-Teilen lässt Gegenkonto-Teile zu und gebuchte liefert vier Werte; Fremdwährungssumme stimmt in allen Fällen, Rest auf den letzten Teil wie bisher. Kein Bruch, VERIFIED.
**Implementierer:** Keine weitere Änderung nötig.

## Herkunft der Vorbedingungen

Vorbedingungen: Gegenkonten stammen aus auswahl() (Art „gegenkonto“); alter Speicherstand mit drei Werten je Teil wird über die Länge erkannt.

## Verdict
**VERIFIED**

## Geprüfte Dateien

- sha256:2c3e881a4f555686658a92b0597feee464131c2ecbd0df0d81189e4f95584c74  src/belege/buchungen.py
- sha256:f95bd106312348a602021ba392dca5ad4d131b7a2e5a51cf4f63cea9b59a1c33  src/belege/datev/paket.py
- sha256:12140e707915bc17cf0eed751b45a40a14fd9505e43445ced5052a443b7f1a0b  src/belege/dienst.py
- sha256:2052d3007a5fde2086b5918ab5303472146bb47e916eab0f66fc37bb57675eeb  src/belege/uebergaben.py

## Prüfbasis

- base: ad420a16856399ba4b44ea6650ad716ff4f633e3
- blob:a4c967e05bb79f5ec258b78a7f13cab8505e83cf  src/belege/buchungen.py
- blob:1b391853d9b478d9dcbb351109641d847b160453  src/belege/datev/paket.py
- blob:35bd31b0251b17ba8251ffbac14c8b75e2ac5391  src/belege/dienst.py
- blob:107934d05ea1e7f424356874c42620db0d03971a  src/belege/uebergaben.py
- fp:9c3eb1c411803d51e21571cb333db1ae6aebee394e45514a5185d20443bd86aa  src/belege/buchungen.py
- fp:176b2c121950645c27a0208379599f5bb6cd731ea3ac9b0c697c7a13d2926a04  src/belege/datev/paket.py
- fp:03a0acf7d46f32353646af16166aa78d838ca5e1ab2e01fe2ca7eb450c82318f  src/belege/dienst.py
- fp:cc17b18eb2ed119c457d5ee82f76e5cbb3350b3e3428395cd239618fc600e00c  src/belege/uebergaben.py
