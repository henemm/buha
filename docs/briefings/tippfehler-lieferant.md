---
spec_file: docs/specs/fast/tippfehler-lieferant.md
spec_sha256: 15d0ea0293dc8d6c75cb56d33965ca39ebf12378c516907a8b3ae506c0d46ec1
spec_frozen_sha256: 7a46d33a3f49370a1f0a1231fc7065328e140fac227bc99529d62053bf271c1f
---

# PO-Briefing: tippfehler-lieferant

- **Spec:** docs/specs/fast/tippfehler-lieferant.md
- **Issue:** #77
- **Erstellt:** 2026-12-25

## Was gebaut wird

Ein Tippfehler in einem langen Lieferantennamen des Kontoblatts verhindert die Lieferantenerkennung im Buchungsvorschlag nicht mehr.

## Sichtbare Änderung

- **Heute:** Kontoblatt „Musterwrek“, Beleg „Musterwerk Inc.“ ergibt „Lieferant unbekannt“.
- **Danach:** Derselbe Beleg bekommt das Konto des Lieferanten, mit Stufe „wahrscheinlich“, nie „sicher“. Passen zwei Konten gleich gut, steht „Lieferant mehrdeutig“.
- **Was wegfällt oder schlechter wird:** Nichts. Kurze Namenswörter (bis sechs Buchstaben) und zwei Fehler treffen weiterhin nicht.

## Definition of Done

Ein Beleg mit einem Tippfehler im Namen erhält auf dem Server das Konto als „wahrscheinlich“, und der Gesamtdurchlauf zeigt die Ursache nicht mehr.

## Wie geprüft wird

Automatische Tests prüfen Treffer, Grenzen, Stufe und Mehrdeutigkeit; ob der Gesamtdurchlauf keine falschen Konten erzeugt, zeigt nur der Serververgleich.

## Kritische Anmerkungen

- Keine — Spec deckt die Anfrage ab, jede Anforderung hat einen Test oder den Serververgleich.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
