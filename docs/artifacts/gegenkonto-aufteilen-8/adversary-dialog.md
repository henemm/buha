# Adversary Dialog — gegenkonto-aufteilen-8
Spec: docs/specs/fast/gegenkonto-aufteilen-oberflaeche.md
Datum: 2026-12-24 17:14

## Checkliste
- [x] **AC-1:** Given ein Beleg mit genau einem Steuersatz und bekanntem Betrag > 0 in der Prüfansicht / When die Ansicht geöffnet wird / Then sieht man wie bisher Konto und „Stimmt so“, dazu unter dem Konto den Link „Auf mehrere Konten aufteilen“; bei Belegen mit mehreren Steuersätzen oder ohne Betrag fehlt der Link.
- [x] **AC-2:** Given der Link wurde geklickt / When der Kasten „Konto aufteilen“ erscheint / Then zeigt er „Gesamtbetrag {betrag}“, zwei Zeilen mit Konto-Auswahl („– bitte wählen –“) und Betragsfeld, „+ Weiteres Konto“, „Zusammen“, „Restbetrag“, den Hinweis „Steuer: 19 % Vorsteuer, wie beim Beleg“ (Satz des Belegs) und „Aufteilung aufheben“; die Konto-Zeile, die Steuer-Zeile und der Regel-Hinweis sind dann ausgeblendet.
- [x] **AC-3:** Given der Kasten ist offen / When Beträge eingegeben werden / Then rechnen Zusammen und Restbetrag live (Restbetrag grün bei 0,00 €), und „Stimmt so“ ist nur aktiv, wenn jede Zeile ein Konto und einen Betrag > 0 hat, kein Konto doppelt vorkommt und der Restbetrag genau 0,00 € ist; sonst steht der Grund als Meldung im Kasten.
- [x] **AC-4:** Given ein gültig ausgefüllter Kasten / When „Stimmt so“ geklickt wird / Then sendet die Seite die Entscheidung mit Lieferant, dem Vorschlagskonto als Konto, dem Steuerschlüssel des Belegs und `teile` = Liste `{gegenkonto, betrag in Cent}`; es entsteht keine Regel; danach ist der Beleg gebucht und die Ansicht zeigt den nächsten.
- [x] **AC-5:** Given der Kasten ist offen / When „Aufteilung aufheben“ geklickt wird oder zu einem anderen Beleg gewechselt wird / Then ist der Kasten weg und die Ansicht wie in AC-1; ein Wechsel nimmt keine halbe Aufteilung mit.
- [x] **AC-6:** Given ein Beleg mit mehreren Steuersätzen / When der Steuer-Kasten aus #3 benutzt wird / Then verhält er sich unverändert; ebenso die Auswahl und „Stimmt so“ ohne Aufteilen.

## Dialog

### Runde 1
**Adversary:** F001-Nachpruefung. Tests test_8_ (32 passed, 0 failed). kontenMoeglich verlangt nun b.steuer und b.konto; Datenform aus buchungen.py:246-252 (konto = {nummer:int,name}, steuer = {schluessel,text} oder None) passt zu Number(b.konto.nummer) und b.steuer.schluessel. Beleg mit Konto aber ohne Steuerschluessel: steuer null, Link bleibt versteckt (wie bisher, kein Absturz, da kontenMoeglich vor b.steuer.text greift). Beleg ohne Konto: Link weg, normale Ansicht, Test test_8_ac1_kein_link_ohne_vorschlagskonto gruen. stimmtSo greift nur bei offenem Kasten, der nur mit Konto+Steuer oeffnet, also kein null-Zugriff. Bei Regression der AC-6-Pfade keine Aenderung im else-Zweig.
**Implementierer:** keine weitere Antwort noetig.

Confirmation:
  AC: AC-1
  Code reference: src/belege/web/app.js:763
  Evidence: Link nur bei steuer, konto, ein Satz, Betrag > 0; F001 behoben.
  Status: CONFIRMED

Confirmation:
  AC: AC-2
  Code reference: src/belege/web/app.js:790
  Evidence: Kasten oeffnet nur wenn kontenMoeglich; blendet Konto-/Steuerzeile aus.
  Status: CONFIRMED

Confirmation:
  AC: AC-3
  Code reference: src/belege/web/app.js:812
  Evidence: kontenRechnen: live Summe/Rest, Meldung, gueltig-Flag.
  Status: CONFIRMED

Confirmation:
  AC: AC-4
  Code reference: src/belege/web/app.js:904
  Evidence: Sendet Number(b.konto.nummer), b.steuer.schluessel, teile {gegenkonto,betrag}.
  Status: CONFIRMED

Confirmation:
  AC: AC-5
  Code reference: src/belege/web/app.js:652
  Evidence: buchungZeigen ruft kontenAufbauen(b,false); Aufheben-Handler schliesst.
  Status: CONFIRMED

Confirmation:
  AC: AC-6
  Code reference: src/belege/web/app.js:906
  Evidence: Unveraenderter else-Zweig fuer Steuer-Kasten und normales Stimmt so; Tests gruen.
  Status: CONFIRMED

Confirmation:
  AC: AC-4
  Code reference: src/belege/texte_de.py:1
  Evidence: Texte fuer den Kasten in texte_de (Test test_8_ac1_texte_aus_texte_de gruen).
  Status: CONFIRMED


### Runde 2
**Adversary:**
**Implementierer:**

## Herkunft der Vorbedingungen

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict

═══════════════════════════════════════
VERDICT: VERIFIED
═══════════════════════════════════════
Tests: 32 passed, 0 failed, 0 übersprungen (test_8_)
Edge cases: Beleg ohne Konto, ohne Steuerschluessel, Kontonummer als Zahl geprueft
Regressions: None found
Checklist: 6/6 points proven

## Geprüfte Dateien

- sha256:6c49f5c34e53e3c98dfe33f7f3d975584261f5039fcbfaba351f2cef0c02a43a  src/belege/texte_de.py
- sha256:a9a9a39498888fd8e531853e009424c3890e2bdc266e858f67613547c3cfd21f  src/belege/web/app.js

## Prüfbasis

- base: 619e0ea29cdae08aaf01c9d550fa52219cb3e1df
- blob:27dfb42445ffd049c3443192a3b52c4bcd69a934  src/belege/texte_de.py
- blob:0f660601079d7b2cba62b537989c6db6fb2630c4  src/belege/web/app.js
- fp:9a14afb5052aafcb0cb09b6b5c8f40fd3f6d65a118297eac18d8e4d34290134f  src/belege/texte_de.py
- fp:9ca158ec574399cc576cb642ab6f4f878602c914e84da442d85f04f83b35e5f1  src/belege/web/app.js

## Geprüfte Dateien

- sha256:6c49f5c34e53e3c98dfe33f7f3d975584261f5039fcbfaba351f2cef0c02a43a  src/belege/texte_de.py
- sha256:a9a9a39498888fd8e531853e009424c3890e2bdc266e858f67613547c3cfd21f  src/belege/web/app.js

## Prüfbasis

- base: 619e0ea29cdae08aaf01c9d550fa52219cb3e1df
- blob:27dfb42445ffd049c3443192a3b52c4bcd69a934  src/belege/texte_de.py
- blob:0f660601079d7b2cba62b537989c6db6fb2630c4  src/belege/web/app.js
- fp:9a14afb5052aafcb0cb09b6b5c8f40fd3f6d65a118297eac18d8e4d34290134f  src/belege/texte_de.py
- fp:9ca158ec574399cc576cb642ab6f4f878602c914e84da442d85f04f83b35e5f1  src/belege/web/app.js

## Geprüfte Dateien

- sha256:6c49f5c34e53e3c98dfe33f7f3d975584261f5039fcbfaba351f2cef0c02a43a  src/belege/texte_de.py
- sha256:a9a9a39498888fd8e531853e009424c3890e2bdc266e858f67613547c3cfd21f  src/belege/web/app.js

## Prüfbasis

- base: 619e0ea29cdae08aaf01c9d550fa52219cb3e1df
- blob:27dfb42445ffd049c3443192a3b52c4bcd69a934  src/belege/texte_de.py
- blob:0f660601079d7b2cba62b537989c6db6fb2630c4  src/belege/web/app.js
- fp:9a14afb5052aafcb0cb09b6b5c8f40fd3f6d65a118297eac18d8e4d34290134f  src/belege/texte_de.py
- fp:9ca158ec574399cc576cb642ab6f4f878602c914e84da442d85f04f83b35e5f1  src/belege/web/app.js
