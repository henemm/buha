# Mini-Spec: Gestaltung wie die anderen PWAs, Bereiche als Glas-Leiste unten

Issue: #165. Workflow: `buha-glas-leiste`, Fast Track. Vorschau und Auswahl: Issue-Kommentare 8094681729 (Vorschau) und 8096805062 (Wahl PO 2026-12-26: Entwurf A mit Ergänzung).

## Problem und Ziel

BuHa sieht anders aus als Paula, Inbox und Frieda: blauer Akzent, Seitenleiste links ab 900 px, unter 900 px die Bereiche als Zeile im Kopf. Ziel: dieselbe Gestaltungslinie wie die anderen PWAs: grüne Farbpalette, die Bereiche „Aufgaben“, „Belege“, „Übergabe“ als schwebende Glas-Leiste unten mittig, großer Titel oben, Werkzeuge oben rechts.

## Festlegungen

1. **Farben** (hell) wie Paula/Inbox: Grund `#F2F4F0`, Fläche `#FFFFFF`, Spalte `#E8EBE5`, Text `#1A2521`, gedämpft `#4C5752`, Linie `#D3D9D0`, Akzent `#1F6F5B`, auf Akzent `#FFFFFF`. Dunkel wie Paula (Grund `#111614`, Akzent heller Grünton), Warn- und Ok-Farben bleiben. `theme-color` in `index.html` auf `#F2F4F0` / `#111614`. Schriften bleiben.
2. **Seitenleiste entfällt** (Regeln `.mit-leiste … ::before`, feste `nav`/`.tk`/`.abmelden` links, `margin-left` der `.page` einschließlich `.zeige-pruefen`). Inhalt mittig.
3. **Glas-Leiste** (`nav`): fest unten mittig, Abstand 20 px plus sichere Fläche, Höhe 64 px, Breite höchstens 460 px bzw. Bildschirm minus 28 px, runde Form, Fläche 58 % durchscheinend, Unschärfe 14 px, Sättigung 170 %, Schatten. Je Bereich Symbol (SVG in `index.html`) über dem Wort; gewählter Bereich als Pille im Akzent. Der Zähler offener Aufgaben steht als Plakette am Symbol „Aufgaben“. Gilt auf allen Breiten.
4. **Kopf:** Marke und Name klein links, rechts die Knöpfe „? Tastenkürzel“ und „Abmelden“ (beschriftet, rund, Fläche), darunter der Titel groß (iOS Large Title).
5. **Tastenkürzel-Knopf nur mit Maus/Trackpad:** sichtbar nur bei `@media (hover: hover) and (pointer: fine)`, sonst verborgen (Handy, Tablet). Die Tastenkürzel selbst (ADR-0017) bleiben unverändert, `?` öffnet die Übersicht.
6. **Nichts verdeckt:** `main` bekommt unten Platz für die Leiste; Rückgängig-Leiste `.leiste` und Hinweis `.neu` rücken über die Glas-Leiste; ein Verlauf am unteren Rand blendet Inhalt hinter der Leiste ab (klickt nicht).
7. Neue ADR 0024 „Gestaltungslinie wie die anderen PWAs“; ADR-0004 bleibt gültig.
8. Keine neuen sichtbaren Texte, keine neuen Abhängigkeiten, keine Änderung an Daten oder Schnittstellen.

## Scope

`src/belege/web/app.css` (Farbtokens, Kopf, Leiste, Ersatz der Seitenleisten-Regeln), `src/belege/web/index.html` (Symbole in `nav`, theme-color), `src/belege/web/app.js` (Zähler am Symbol, falls nötig, wenige Zeilen), `docs/adr/0024-…md`. Tests in `tests/test_oberflaeche.py` (Farbkonstanten, Layout) mit erfundenen Daten. Geschätzt rund 120 Zeilen App-Code.

## Acceptance Criteria

- **AC-1:** Am Desktop (1440 × 900) und am Handy (390 × 844) liegen die drei Bereiche als feste Leiste unten mittig (Abstand zum unteren Rand ≤ 40 px, horizontal mittig ± 2 px, Breite ≤ 460 px); eine Seitenleiste links gibt es nicht mehr.
- **AC-2:** Die Leiste ist durchscheinend mit Unschärfe (`backdrop-filter` enthält `blur(14px)`), jeder Bereich zeigt Symbol und Wort, der gewählte Bereich ist mit `aria-current="page"` markiert und im Akzent hervorgehoben; Tippen wechselt den Bereich.
- **AC-3:** Die Zahl offener Aufgaben steht am Symbol „Aufgaben“ in der Leiste und stimmt mit der Liste überein.
- **AC-4:** Farben hell und dunkel entsprechen Festlegung 1 (Grund, Text, Akzent, Fläche geprüft); `theme-color` ist `#F2F4F0` bzw. `#111614`.
- **AC-5:** Mit Maus (hover/fine pointer) ist „Tastenkürzel“ oben rechts neben „Abmelden“ sichtbar; auf einem Touch-Gerät (hasTouch, coarse pointer) ist nur „Abmelden“ sichtbar. Die Taste `?` öffnet am Desktop weiterhin die Übersicht.
- **AC-6:** Nichts wird verdeckt: das letzte Element der längsten Liste lässt sich vollständig über die Leiste rollen; Rückgängig-Leiste und Hinweis „neu“ liegen vollständig oberhalb der Glas-Leiste; kein seitliches Rollen auf allen geprüften Größen.
- **AC-7:** Alle bestehenden Oberflächentests bleiben grün (an die neuen Farben und das Layout angepasst), die Gesamtsuite ist grün.

## Test Plan

Playwright-Tests in `tests/test_oberflaeche.py`, zuerst rot: AC-1 (Lage der Leiste, keine Seitenleiste, Desktop und Handy), AC-2 (Glas, Symbole, aria-current, Wechsel), AC-3 (Zähler), AC-4 (Farben, theme-color), AC-5 (Maus- und Touch-Kontext), AC-6 (Überdeckung, kein seitliches Rollen). Danach Gesamtlauf und Bedienung im Browser mit erfundenen Daten (lokaler Dienst), Fotos hell als Nachweis ins Issue.

## Definition of Done

Tests grün, Durchlauf im Browser belegt, ADR 0024 angelegt, Wegwerf-Datei `tests/test_zz_vorschau165.py` entfernt, PR gemergt, Server aktualisiert und Dienst neu gestartet, Abschluss-Kommentar im Issue, Leitstand benachrichtigt.
