# Adversary Dialog — beleg-gegenkonten-aufteilen
Spec: docs/specs/fast/beleg-gegenkonten-aufteilen.md
Datum: 2026-12-24 16:02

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
**Adversary:** Nachprüfung nach Rebase auf #7. 551 Tests der betroffenen Dateien grün. Hand-Merge in uebergaben.py geprüft: Vergleich privat und Gegenkonto-Teile stehen unabhängig nebeneinander; privat bezahlter Beleg mit Gegenkonto-Teilen bucht je Teil auf eigenes Gegenkonto gegen 1800, Summe 119,00 €.
Code reference: src/belege/uebergaben.py:101
Code reference: src/belege/uebergaben.py:130
Code reference: src/belege/uebergaben.py:152
Code reference: src/belege/datev/paket.py:193
Code reference: src/belege/buchungen.py:142
Code reference: src/belege/buchungen.py:294
Code reference: src/belege/dienst.py:540
AC-1 bis AC-8 bewiesen (siehe vorheriger Dialog, unverändert gültig).
**Implementierer:** Keine Änderung nötig.

### Runde 2
**Adversary:** Zweite Runde: Gegenkonto-Teile ohne Änderung gelten nicht als geändert, Wechsel privat wird erkannt, alte Zeilen mit zwei Werten ergeben Gegenkonto 0 auf beiden Seiten.
Code reference: src/belege/uebergaben.py:129
**Implementierer:** Keine Änderung nötig.

## Herkunft der Vorbedingungen

Vorbedingungen: Gegenkonto je Teil entsteht nur in buchungen.py bei Gegenkonto-Teilen.

## Verdict
**VERIFIED**

## Geprüfte Dateien

- sha256:58fe4a979d0a870f6f15b8b5f8d427958c56f1292ad2374a5125558fd1b66d9a  src/belege/buchungen.py
- sha256:adc5892bf3bf26dc212f766823be2756fcb1833217c8a63b5c6a19795ca359fd  src/belege/datev/paket.py
- sha256:d89e4bc01496e940c00cecbe1883b8a0e049b341fe92e5cde9de743f49e14931  src/belege/dienst.py
- sha256:fa4f282071a8582b978944ac20f0cf51060fb1f55811922182e726d43db09dfa  src/belege/uebergaben.py

## Prüfbasis

- base: 4191e3a4f2b28523cf271d4d145bc76b6ce6ba78
- blob:b5da0820fdd39007946b9b8c6667d1080aecc9e7  src/belege/buchungen.py
- blob:fa89f71d1c5b7ecf1ac0ad8472e5413333085b33  src/belege/datev/paket.py
- blob:710aa059a57feadd09bcdf3d902864614751cb8d  src/belege/dienst.py
- blob:299731eb6a3fd1d1aa7ebd7b00328cb5eaf6faab  src/belege/uebergaben.py
- fp:9c3eb1c411803d51e21571cb333db1ae6aebee394e45514a5185d20443bd86aa  src/belege/buchungen.py
- fp:176b2c121950645c27a0208379599f5bb6cd731ea3ac9b0c697c7a13d2926a04  src/belege/datev/paket.py
- fp:03a0acf7d46f32353646af16166aa78d838ca5e1ab2e01fe2ca7eb450c82318f  src/belege/dienst.py
- fp:ea33adea7370d47ded3437f0d56f815fd1d46a68f525b8d9aa3e7cbca3b97405  src/belege/uebergaben.py
