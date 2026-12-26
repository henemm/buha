# ADR-0024: Gestaltungslinie wie die anderen PWAs

- **Status:** gilt
- **Datum:** 2026-12-26
- **Quelle:** Issue #165, Spec `docs/specs/fast/glas-leiste.md`, Vorschau `docs/artifacts/glas-leiste/` (Entwurf A)
- **Entscheidung von:** Betreiber (Wahl von Entwurf A am 26.12.2026), Umsetzung Tech Lead; ADR-0004 bleibt gültig

## Kontext

BuHa sah anders aus als die übrigen Web-Apps des Betreibers (Paula, Inbox, Frieda): blauer Akzent, ab 900 px eine Seitenleiste links, darunter die Bereiche als Zeile im Kopf. Wer zwischen den Apps wechselt, soll sich nicht umgewöhnen müssen.

## Entscheidung

- **Farben wie Paula und Inbox:** hell Grund `#F2F4F0`, Fläche `#FFFFFF`, Spalte `#E8EBE5`, Text `#1A2521`, gedämpft `#4C5752`, Linie `#D3D9D0`, Akzent `#1F6F5B`; dunkel wie Paula (Grund `#111614`, Akzent `#62C7AB`). Warn- und Ok-Farben und die Schriften bleiben. `theme-color` `#F2F4F0` / `#111614`.
- **Bereiche als Glas-Leiste unten mittig auf allen Breiten:** fest 20 px über dem unteren Rand (plus sichere Fläche), 64 px hoch, höchstens 460 px breit, rund, Fläche 58 % durchscheinend mit Unschärfe 14 px und Sättigung 170 %. Je Bereich Symbol über dem Wort, der gewählte als Pille im Akzent, der Zähler offener Aufgaben als Plakette am Symbol „Aufgaben“. Die Seitenleiste entfällt, der Inhalt steht mittig.
- **Kopf:** Marke und Name klein links, rechts „Tastenkürzel“ und „Abmelden“ als runde Knöpfe, darunter der Titel groß (iOS Large Title).
- **„Tastenkürzel“ nur mit Maus oder Trackpad** (`(hover: hover) and (pointer: fine)`), auf Touch-Geräten verborgen. Die Kürzel selbst (ADR-0017) bleiben, `?` öffnet die Übersicht.
- **Nichts verdeckt:** Platz unten im Inhalt, Rückgängig-Leiste und Hinweis „neu“ stehen über der Glas-Leiste, ein Verlauf am unteren Rand blendet Inhalt hinter der Leiste ab.

## Alternative

Alternative B (Werkzeuge mit in der Leiste unten) und der bisherige Stand mit Seitenleiste; der Betreiber hat Entwurf A gewählt.

## Folgen

BuHa folgt der gemeinsamen Gestaltungslinie; neue Ansichten übernehmen Farben, Kopf und Leiste von hier. ADR-0004 gilt weiter: Am Desktop stehen Liste und Detail nebeneinander, nur die Bereiche wandern in die Leiste unten.
