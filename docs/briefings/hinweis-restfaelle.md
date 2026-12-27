---
spec_file: docs/specs/fast/hinweis-restfaelle.md
spec_sha256: bafc2cf555514edc6ab86076636953086f535e7cd99e414e9a2370c198072cf1
spec_frozen_sha256: 557f812169a1508aa9a3bbd1d01341b3f1e64ea72f30b12897cbc2999e5a9ba8
---

# PO-Briefing: hinweis-restfaelle

- **Spec:** docs/specs/fast/hinweis-restfaelle.md
- **Issue:** #216
- **Erstellt:** 2026-12-27

## Was gebaut wird

Der Verlauf eines Hinweises stimmt auch bei gleichzeitigen Klicks, und unbrauchbare Zeichen werden sauber abgelehnt.

## Sichtbare Änderung

- **Heute:** „Verwerfen“ während eines laufenden „Übernehmen“ gelingt, obwohl die Aktion trotzdem ausgeführt wird. Ein ungültiges Zeichen im Hinweis erzeugt einen Serverfehler.
- **Danach:** Beispiel: Während „Übernehmen“ eine Datei archiviert, wird „Verwerfen“ abgelehnt; im Verlauf steht „übernommen“. Das ungültige Zeichen wird als fehlerhafter Text zurückgewiesen. Ist beim Archivieren oder Weglassen die Bankdatenbank gesperrt, wird nichts ausgeführt und der Vorschlag bleibt offen.
- **Was wegfällt oder schlechter wird:** Nichts fällt weg; gleichzeitige Entscheidungen und neue Hinweise warten, bis die laufende Aktion fertig ist.

## Definition of Done

Gleichzeitiges Übernehmen und Verwerfen hinterlässt genau eine zutreffende Entscheidung im Verlauf, und die Korrektur läuft auf dem Server.

## Wie geprüft wird

Tests stellen Gleichzeitigkeit, gesperrte Datenbank und ungültige Zeichen mit erfundenen Daten künstlich nach; die Oberfläche prüfen sie nicht.

## Kritische Anmerkungen

- Sperre der Bankdatenbank: Zuordnen, „Kein Beleg nötig“ und Quelle bleiben ausgenommen; Restrisiko laut Spec sehr eng.
- Zusätzlich: Ungültige Zeichen werden auch bei der freien Begründung „Kein Beleg nötig“ mit passender Meldung abgelehnt.
- Eine gemeinsame Warteschlange gilt für alle Vorschläge; bei einem einzelnen Betreiber kaum spürbar.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
