# Adversary Dialog — belegquelle-je-lieferant
Spec: docs/specs/fast/belegquelle-je-lieferant.md
Datum: 2026-12-26 19:57

## Checkliste
- [ ] **AC-1:** Given eine offene Zahlung mit Gegenpartei / When „Kein Beleg nötig“ mit `immer` gewählt wird / Then sind Einzeleintrag und Regel gespeichert und jede andere Zahlung derselben normierten Gegenpartei ohne zugeordneten Beleg fehlt in der Liste und im Zähler.
- [ ] **AC-2:** Given eine Regel / When später eine neue Zahlung derselben Gegenpartei ohne Beleg im Bestand steht / Then erscheint sie nicht in der Aufgabenliste; Zahlungen anderer Gegenparteien bleiben unberührt.
- [ ] **AC-3:** Given eine Regel und eine Zahlung dieser Gegenpartei mit zugeordnetem Beleg / When die Listen gelesen werden / Then bleibt die Zuordnung maßgeblich: die Zahlung steht nicht unter „Kein Beleg nötig“ der Übergabe.
- [ ] **AC-4:** Given eine Regel / When die Quartalsübergabe die Zahlungen ohne Beleg liest (`lies_ohne_beleg`) / Then stehen alle von der Regel getroffenen Zahlungen des Zeitraums mit dem Grund der Regel darin, ohne Doppelung bei vorhandenem Einzeleintrag.
- [ ] **AC-5:** Given eine Zahlung ohne Namen / When `immer` gesendet wird / Then antwortet der Server 400 `ohne-namen` und schreibt weder Einzeleintrag noch Regel; die Oberfläche zeigt das Kästchen für solche Zahlungen gar nicht.
- [x] **AC-6:** Given eine Regel / When „Aufheben“ (`/api/regeln/{schluessel}/aufheben`) gewählt wird / Then ist die Regel weg, ihre Zahlungen stehen wieder in der Liste, bestehende Einzeleinträge bleiben; unbekannter Schlüssel 404. — Beleg: aufheben liefert 404
- [ ] **AC-7:** Given `immer` bei „Rückgängig“ / When `zurueck` mit `immer` läuft / Then sind Einzeleintrag und Regel gelöscht; ohne `immer` bleibt die Regel.
- [ ] **AC-8:** Given die Abnahme-Instanz (`nur_lesen`), fremde Herkunft oder fehlende Anmeldung / When einer der neuen Schreibwege oder `immer` genutzt wird / Then 403 bzw. 401 und nichts geschrieben.
- [ ] **AC-9:** Given Regeln vorhanden / When die Aufgabenliste in der Web-App geöffnet wird (Desktop 1280 px und schmal 390 px) / Then steht die Gruppe „Regeln: Kein Beleg nötig“ mit Name, Grund, Datum und „Aufheben“ da, und das Kästchen im Zahlungskasten merkt eine neue Regel in einem Durchlauf mit Aufheben und Neuladen.
- [ ] **AC-10:** Given eine alte Datenbank ohne Tabelle `ohne_beleg_regel` / When gelesen wird / Then verhält sich alles wie bisher, ohne dass eine Datei angelegt oder verändert wird.

## Dialog

### Runde 1
**Adversary:** Fix F001 (Muster [^\W_]+ in src/belege/dienst.py:789) pruefen: Umlaute, lange Namen, Pfadtricks, Schreibweise. normiert() (erkennung.py:96) = re.sub([\W_],"").upper(). upper() kann Zeichen zu Folgen mit kombinierenden Marken erweitern (U+1E96, U+0390), die nicht zu \w zaehlen.
**Implementierer:** Test test_155_ac6_regel_mit_umlaut_oder_langem_namen_ist_aufhebbar. Eigener Lauf (PYTHONPATH=src, da die .venv das Hauptrepo importiert): tests/test_dienst.py + tests/test_zuordnung.py 488 passed. Umlaute, Eszett, langer Name, Pfadtricks (%2e%2e, Bindestrich, Leerzeichen) bestanden. Gegenprobe mit Namen mit U+1E96 und U+0390: Regel entsteht mit Schluessel BH̱TEST bzw. Ϊ́HELLAS, aufheben liefert 404. Zeichenscan ueber ganz Unicode: 26 Zeichen betroffen.
Code reference: src/belege/dienst.py:789

### Runde 2
**Adversary:** Gross-/Kleinschreibung und Pfadtricks: Kleinschreibung trifft die Regel nicht (exakter DB-Vergleich, 404, korrekt, da Schluessel immer gross). Schraegstrich, Punkte, Bindestrich, Leerzeichen scheitern an fullmatch, das ist gewollt.
**Implementierer:** Regel-Regex ist die einzige Huerde; Zeichen ausserhalb von \w ohne Unterstrich werden abgelehnt, SQL parametrisiert (zuordnung.py:636), kein Pfadzugriff.
Code reference: src/belege/zuordnung.py:636

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (precondition_origins.default_lang)

## Verdict
**BROKEN**

F002 MEDIUM edge_case, src/belege/dienst.py:789: Regeln fuer Gegenparteien, deren normierter Schluessel nach upper() kombinierende Marken enthaelt (z. B. U+1E96, U+0390, 26 Zeichen), bleiben nicht aufhebbar (404), AC-6 weiter verletzt, nur seltener. Abhilfe: Muster ohne Zeichenklasse, etwa Laengen- und Steuerzeichenpruefung ohne Schraegstrich, oder Marken (\p{M}) zulassen, und Test mit U+1E96. Der urspruengliche Befund F001 (Umlaut, Laenge) ist behoben.

## Geprüfte Dateien

- sha256:7910f71d46083bf654f59dfa76cfff349a100d6bd0443e561cc06aad59ab6271  src/belege/dienst.py
- sha256:3da67a6f7ea94e30da407a56f7c76501c38454d5be63973ceac74d116b3835b2  src/belege/zuordnung.py

## Prüfbasis

- base: 4ec974a193bd8785996a41d265f6b9f80264df76
- blob:8bf4b33712e12352f8111fc95cb1ac2de4bfbb72  src/belege/dienst.py
- blob:1fcfffd2cee124555350c6f3f6c77594a123040e  src/belege/zuordnung.py
- fp:d891d2335ca9245cfa0a67c4f75f1b263b21baa055b2f84628e11239de25bf5e  src/belege/dienst.py
- fp:abb133f5bf5b14ad3ad6c6e406c01fa98cb22c0d81f7854252b79e79242a8540  src/belege/zuordnung.py
