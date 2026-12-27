---
spec_file: docs/specs/web/versionswort.md
spec_sha256: 6abe17d7e1089ea013826365d30439f85006da7116daea36b74d05e66ec819f0
spec_frozen_sha256: e35a8d55fc1ef143759fcc4b4baacdd47e523f249ae69778788d780ce1f69e6d
---

# PO-Briefing: versionswort

- **Spec:** docs/specs/web/versionswort.md
- **Issue:** #236
- **Erstellt:** 2026-12-27

## Was gebaut wird

Jede App-Fassung bekommt einen merkbaren Namen aus zwei Wörtern, sichtbar im Tastenkürzel-Blatt und im Hinweis „Neue Version verfügbar“.

## Sichtbare Änderung

- **Heute:** Nirgends steht, welche Fassung läuft oder ob die gemeldete neue wirklich anders ist.
- **Danach:** Unten im Tastenkürzel-Blatt steht fett etwa „Fuchs-Laterne“ mit dem Satz „So heißt die Version, die du gerade benutzt.“. Im Hinweis steht der Name der neuen Fassung, dazu „BuHa lädt dabei einmal neu.“.
- **Was wegfällt oder schlechter wird:** Der bisherige Satz im Hinweis wird ersetzt und erscheint nur noch, wenn kein Name ermittelt werden kann. Sonst nichts.

## Definition of Done

Im Tastenkürzel-Blatt steht der Name der laufenden Fassung, im Hinweis der Name der neuen, und beide stimmen mit dem Server überein.

## Wie geprüft wird

Automatische Tests in Chromium und WebKit prüfen Name, Anzeige und Rückfall; die Übereinstimmung auf dem echten Server wird erst nach Auslieferung von Hand belegt.

## Kritische Anmerkungen

- Zusätzlich zum Ticket entsteht ein öffentlicher Abruf der Versionsnamens ohne Anmeldung (Rückfall); er verrät nur den Namen.
- Die Wortlisten sind nach Auslieferung unveränderlich; spätere Erweiterung ändert allen Fassungen den Namen.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
