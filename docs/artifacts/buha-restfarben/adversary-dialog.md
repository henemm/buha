# Adversary Dialog — buha-restfarben
Spec: docs/specs/fast/restfarben.md
Datum: 2026-12-26 17:55

## Checkliste
- [x] **AC-1:** `GET /manifest.webmanifest` nennt als `background_color` und als `theme_color` jeweils `#F2F4F0`; der übrige Inhalt bleibt unverändert. — Beleg: Confirmation AC-1: background_color und theme_color sind #F2F4F0
- [x] **AC-2:** `symbol.svg` enthält als Farben nur `#1F6F5B` und Weiß; die randlosen PNG-Symbole haben am Eckpunkt `#1F6F5B`, die übrigen bleiben dort durchsichtig, alle Kantenlängen unverändert. — Beleg: Confirmation AC-2: SVG nur #1F6F5B und Weiß
- [x] **AC-3:** Die gestaltete Anmelde-Mail verwendet ausschließlich die Farben aus Festlegung 3 und Weiß; keine der bisherigen blauen oder blaugrauen Farbwerte kommt mehr vor. — Beleg: Confirmation AC-3: Mail nutzt nur die Farben aus Festlegung 3 und Weiß
- [x] **AC-4:** Betreff, reiner Text und Wortlaut der Anmelde-Mail bleiben unverändert; die bestehenden Tests der Anmeldung bleiben grün. — Beleg: Confirmation AC-4: Aufbau und Wortlaut gleich

## Dialog

### Runde 1
**Adversary:** Beweise je Punkt: Manifest nur in zwei Werten geändert; kein Blau in SVG und allen vier PNG (auch bei durchsichtiger Ecke); Mail nur erlaubte Farben; Aufbau und Wortlaut gleich.
**Implementierer:** AC-1: git diff von dienst.py ändert genau die Zeile mit background_color und theme_color auf #F2F4F0; Schlüsselmenge und icons sind im Test festgehalten.
AC-2: symbol.svg trägt nur #1F6F5B und #FFFFFF. Pixelzählung aller vier PNG: 0 bläuliche Pixel, Kantenlängen 192/512/180/512 und Alphakanal gleich HEAD; Eckpunkt apple-180 und maske-512 = (31,111,91,255), 192 und 512 durchsichtig.
AC-3: mail_html('000000') enthält genau #1A2521 #1F6F5B #4C5752 #D3D9D0 #E8EBE5 #F2F4F0 #FFFFFF; keine Farbnamen oder rgb; Sichtprüfung mail.png zeigt Code grün auf hellem Grund.
AC-4: mail_html alt (HEAD) und neu sind nach Ersetzen aller Farbwerte identisch; Betreff und Textteil liegen außerhalb des Diffs.
Code reference: src/belege/dienst.py:1065
Code reference: src/belege/anmeldung.py:182

### Runde 2
**Adversary:** Zweiter Angriff: Sind die PNG wirklich mit werkzeuge/symbole.py aus dem neuen SVG entstanden? Liefert der Service Worker bei Bestandsinstallationen weiter das blaue Symbol? Bleiben anderswo alte Farbwerte?
**Implementierer:** Neuerzeugung in einer Kopie im Scratchpad ergibt alle vier PNG bytegleich. _stand_der_app() bildet die Kennung über alle Dateien unter web/ samt Inhalt, die neuen Symbole ergeben also einen neuen Vorrat buha-<Stand>. Suche nach den sieben alten Werten in src, werkzeuge, docs/*.md, README.md: kein Treffer. Gezielte Tests (174, 27_ac1, 27_ac2, test_32): 19 passed.
Ein bereits auf dem Home-Bildschirm abgelegtes Symbol kann das Betriebssystem weiter alt zeigen; das steht schon im PO-Briefing und liegt außerhalb der AC.
Code reference: src/belege/dienst.py:64
Code reference: src/belege/web/symbol.svg:1

### Runde 3
**Adversary:** Abschluss: Gesamtlauf und Abdeckung je Punkt.
**Implementierer:** qa_gate.py --run: 2307 passed, 1 skipped in 889.33s, keine Fehlschläge.
Confirmation AC-1: background_color und theme_color sind #F2F4F0, übriger Manifest-Inhalt unverändert. CONFIRMED
Code reference: src/belege/dienst.py:1065
Confirmation AC-2: SVG nur #1F6F5B und Weiß, Eckpunkte und Kantenlängen wie gefordert, PNG bytegleich reproduzierbar. CONFIRMED
Code reference: src/belege/web/symbol.svg:1
Confirmation AC-3: Mail nutzt nur die Farben aus Festlegung 3 und Weiß. CONFIRMED
Code reference: src/belege/anmeldung.py:189
Confirmation AC-4: Aufbau und Wortlaut gleich, Anmeldungs-Tests im Gesamtlauf grün. CONFIRMED
Code reference: src/belege/anmeldung.py:175

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**VERIFIED**

AC-1 bis AC-4 belegt; Gesamtlauf 2307 passed, 0 failed, 1 übersprungen; keine Befunde.

## Geprüfte Dateien

- sha256:b16ac9ec2ccf91c5702e280a86cd8c0463e31296b8e966b800bf3dbb3bc1827c  src/belege/anmeldung.py
- sha256:a3b86767b5d9e3d6edb3d1a307933cf156c33ceb7b3539d97a30552d1d8e1971  src/belege/dienst.py
- sha256:04df6c7d49712bb6c89ebb56e5bb033b50e02e1f3693cf54ee9f55bc51d94495  src/belege/web/symbol.svg

## Prüfbasis

- base: a6eb47435bface0d6af916f2aa399347b72dd2de
- blob:26389bd28bd5d7f06ab418bb049c933bedf2020a  src/belege/anmeldung.py
- blob:fdc833957739627a0023e335864086ac6ecde07a  src/belege/dienst.py
- blob:6ba2c314ae1833fb89ddccb46d14e91abd24d9ce  src/belege/web/symbol.svg
- fp:9e2a6599648d21ac57c5fb9a9c0916ba61b7cbf5c352130a795cda94ff5e7579  src/belege/anmeldung.py
- fp:92d6d23aa3d4aa6c67de76adf0534122426d93a757fbc4f181d86c6fdc96f4b6  src/belege/dienst.py
- fp:ae7f2ba5aea306ba2d9c19d6d0f960ea512ef8418d275592bba501f88640568e  src/belege/web/symbol.svg
