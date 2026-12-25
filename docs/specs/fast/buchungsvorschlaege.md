# Mini-Spec: Buchungsvorschläge nach festen Regeln aus den DATEV-Buchungen 2026

Issue: #21 (Epic #37, Gesamtauftrag #25). Workflow: `buchungsvorschlaege`, Fast Track.

## Problem und Ziel

Das Programm liest seit #20 Betrag, Datum, Aussteller und Umsatzsteuer aus jedem Beleg, weiß aber nicht, wie er gebucht wird. Je Lieferant wird fast immer gleich gebucht. Nach diesem Schritt schlägt eine Funktion zu jedem Beleg Personenkonto, Gegenkonto und Steuerschlüssel vor und sagt, ob der Vorschlag **sicher** ist. Die Regeln lernt das Programm zur Laufzeit aus dem Kontoblatt, ohne Modell und ohne Lieferantennamen im Code. Eine Messung gegen eigene Buchungen zeigt die Trefferquote, nur als Zahlen.

Ohne Modell, weil Lieferant → Gegenkonto eine Nachschlagetabelle ist und der Steuersatz im Beleg steht (Regeln vor Modell).

## Grundlage

- Ein Kontoblatt als DATEV-CSV (Personenkonten: Kreditoren 70000–79999, Debitoren 10000–19999), nur lokal, nie ins Repo.
- Bausteine aus #20: `auslesen.lies` (`Angaben` mit `aussteller`, `steuersaetze`, `hinweis`), `werkzeuge/auslesen_messen.py` (`buchungen`, `zuordnen`, `_suchtext`: Zuordnung Beleg ↔ Buchung).
- ADR 0001 (echte Belege lesen), 0002 (DATEV-Bestand nur Lernmaterial), 0007 (einfachster Weg).

## Scope

App-Code, zusammen rund 200 Zeilen:

| Datei | Änderung |
|---|---|
| `src/belege/kontierung.py` (neu) | `lies_kontoblatt(pfad)`, `lerne(buchungen)` → `Regelwerk`, `schlage_vor(angaben, regelwerk, text="")` → `Vorschlag` |
| `src/belege/cli.py` | Befehl `belege vorschlagen --kontoblatt KB.csv DATEI …`, je Datei ein JSON-Objekt (ohne `config.toml`, wie `auslesen`) |

Werkzeug ohne App-Logik: `werkzeuge/kontierung_messen.py` (Messung, nutzt `zuordnen` aus `auslesen_messen.py`).
Tests (zählen nicht zum Umfang): `tests/test_kontierung.py`, `tests/test_kontierung_messen.py`, Ergänzung `tests/test_cli.py`; Kontoblatt und Belege erfunden und im Test erzeugt.

Nicht dabei: Zuordnung zu Zahlungen (#18, #19), Aufgabenliste und Prüfen in BuHa oder Claude (#22), Übergabe ans Steuerbüro und Änderung am DATEV-Export (#23), ein dauerhaft gespeichertes Regelwerk, Änderungen an `auslesen.py`, `datev/`, `dienst.py`, Archiv oder Manifest.

## Festlegungen

**Kontoblatt lesen (`lies_kontoblatt`):** dieselben Rechnungszeilen wie `auslesen_messen.buchungen` (Personenkonto 70000–79999 oder 10000–19999, Belegfeld 1 gesetzt, Gegenkonto nicht 1800–1899), je Zeile `Buchung(konto, name, gegenkonto, schluessel, datum, brutto, nummer)`. Schlüssel werden vereinheitlicht: `9` → `401` (derselbe Steuerschlüssel), `A` → leer (Automatikkonto, nichts einzutragen).

**Regelwerk (`lerne`):** je Personenkonto der Name (Beschriftung Konto), die Zahl der Buchungen, die Häufigkeit je Gegenkonto und je Schlüssel. Nur im Speicher; nichts wird geschrieben.

**Lieferant erkennen:** Namenswörter sind die Wörter der Beschriftung Konto mit mindestens 4 Buchstaben ohne Rechtsformen und Allerweltswörter (`GmbH`, `Deutschland`, `Germany`, `Europe`, `International`, `Limited`, `Services`, feste Liste im Modul). Punktzahl je Personenkonto = Zahl seiner Namenswörter im Aussteller (ohne Groß/Klein). Gewinnt genau ein Konto mit der höchsten Punktzahl über 0, ist der Lieferant erkannt. Ohne Treffer im Aussteller wird derselbe Vergleich im Belegtext `text` gemacht; ein Treffer nur dort gilt als erkannt, aber unsicher. Gleichstand → mehrdeutig, unsicher, kein Konto.

**Gegenkonto:** das häufigste Gegenkonto des erkannten Lieferanten (bei Gleichstand das zuletzt gebuchte). Sicher nur, wenn der Lieferant mindestens 2 Buchungen hat und alle auf dasselbe Gegenkonto gingen.

**Steuerschlüssel:** zuerst aus dem Beleg: Hinweis `13b` → `506` (USt-IdNr. des Ausstellers mit EU-Länderkennung außer DE, § 13b Abs. 1), sonst `511` (im Ausland ansässig, § 13b Abs. 2 Nr. 1; DE zählt nicht, meist die Nummer des Kunden); sonst genau ein Steuersatz 19 → `401`, 7 → `402`; sonst (kein Satz oder nur 0 %) nach der Historie. Ohne Angabe im Beleg den häufigsten Schlüssel der Historie; ohne Lieferant und ohne Angabe im Beleg kein Vorschlag. Sicher, wenn der Schlüssel aus dem Beleg kommt und in der Historie des Lieferanten schon vorkam, oder wenn er aus der Historie kommt und diese nur einen Schlüssel kennt (mindestens 2 Buchungen).

**`Vorschlag`:** `konto` (Personenkonto oder `None`), `gegenkonto`, `schluessel` (Text, leer = ohne Steuer), `sicher` (bool) und `gruende` (Liste fester deutscher Kurztexte als Konstanten im Modul, etwa „Lieferant unbekannt“, „Lieferant mehrdeutig“, „Lieferant nur im Belegtext“, „zu wenige Buchungen“, „Gegenkonto wechselt“, „Steuerschlüssel neu für diesen Lieferanten“, „Steuerschlüssel wechselt“). `sicher` ist wahr genau dann, wenn `gruende` leer ist. Nur Programm-Ausgabe, keine Oberfläche, daher nicht im Textkatalog. `als_dict()` wie `Angaben`.

**Befehl `belege vorschlagen --kontoblatt KB.csv DATEI …`:** liest das Kontoblatt, lernt, liest jede Datei mit `auslesen.lies` und gibt je Datei `{"datei", "vorschlag"}` als JSON aus; Ausgang 0, fehlende Datei oder fehlendes Kontoblatt → Fehlermeldung und Ausgang 1. Archiviert und schreibt nichts.

**Messung (`werkzeuge/kontierung_messen.py KONTOBLATT.csv BELEGE.zip [--details]`):**
- Ordnet Belege und Buchungen wie `auslesen_messen.zuordnen`; nicht zugeordnete Belege zählen nicht mit.
- Ehrlich ohne Selbsttreffer: je zugeordnetem Beleg wird das Regelwerk aus allen **übrigen** Buchungen gelernt (ohne die eigene).
- Vergleicht Personenkonto, Gegenkonto und Steuerschlüssel (beide vereinheitlicht) und den Vorschlag als Ganzes.
- Ausgabe nur Zahlen: Zahl der Belege, Anteil sicher / unsicher, je Gruppe und Angabe richtig / falsch / leer mit Quote in Prozent, dazu die Zahl je Grund. `--details` listet Abweichungen mit Dateinamen und Werten nur im Terminal; das geht nie ins Repo oder ins Issue.
- Ziel: mindestens 95 % der sicheren Vorschläge vollständig richtig. Wird das verfehlt, wird die Sicher-Regel verschärft (zuerst die Mindestzahl Buchungen) und neu gemessen; jede Verschärfung steht mit Zahlen im Issue.

## Acceptance Criteria

- **AC-1:** Given ein erfundenes Kontoblatt (DATEV-CSV) mit Rechnungs- und Zahlungszeilen / When `lies_kontoblatt` es liest / Then enthält das Ergebnis nur die Rechnungszeilen der Personenkonten mit Konto, Name, Gegenkonto und Schlüssel, und `9` steht als `401`, `A` als leer.
- **AC-2:** Given ein Lieferant mit drei Buchungen auf dasselbe Gegenkonto mit Schlüssel 401 und ein Beleg mit diesem Aussteller und 19 % / When `schlage_vor` läuft / Then sind Personenkonto, Gegenkonto und `401` vorgeschlagen, `sicher` ist wahr und `gruende` leer.
- **AC-3:** Given ein Lieferant, dessen Buchungen auf zwei verschiedene Gegenkonten gingen / When `schlage_vor` läuft / Then ist das häufigste Gegenkonto vorgeschlagen, `sicher` ist falsch, Grund „Gegenkonto wechselt“.
- **AC-4:** Given ein Lieferant mit Schlüssel 511 und 401 in der Historie und ein Beleg mit ausgewiesenen 19 % / When `schlage_vor` läuft / Then ist der Schlüssel `401` und sicher; derselbe Beleg mit Hinweis `13b` ergibt `511` (mit EU-USt-IdNr. des Ausstellers `506`), ein Beleg ohne Steuerangabe den häufigsten Schlüssel der Historie mit Grund „Steuerschlüssel wechselt“.
- **AC-5:** Given ein Lieferant mit nur einer Buchung / When `schlage_vor` läuft / Then werden Konto und Gegenkonto vorgeschlagen, aber `sicher` ist falsch mit Grund „zu wenige Buchungen“.
- **AC-6:** Given ein Aussteller, der zu keinem Personenkonto passt, und einer, der zu zwei Konten gleich gut passt (etwa „Beispiel Deutschland GmbH“ und „Beispiel Frankreich SAS“ bei Aussteller „Beispiel“) / When `schlage_vor` läuft / Then gibt es kein Konto, `sicher` ist falsch, Grund „Lieferant unbekannt“ bzw. „Lieferant mehrdeutig“; ein Schlüssel aus dem Beleg wird trotzdem vorgeschlagen.
- **AC-7:** Given ein Beleg ohne Aussteller, dessen Belegtext den Namen eines Lieferanten enthält / When `schlage_vor` mit diesem Text läuft / Then wird der Lieferant vorgeschlagen, `sicher` ist falsch mit Grund „Lieferant nur im Belegtext“.
- **AC-8:** Given ein erfundenes Kontoblatt und zwei erfundene Belege / When `belege vorschlagen --kontoblatt kb.csv a.pdf b.xml` läuft (ohne `config.toml`) / Then gibt der Befehl je Datei ein JSON-Objekt mit Dateiname und Vorschlag aus und endet mit 0; eine fehlende Datei ergibt eine Fehlermeldung und Ausgang 1.
- **AC-9:** Given ein erfundenes Kontoblatt und ein erfundenes Beleg-ZIP, bei dem ein Lieferant nur eine Buchung hat / When `werkzeuge/kontierung_messen.py` läuft / Then zählt dieser Beleg als unsicher (die eigene Buchung wird nicht mitgelernt), die Ausgabe nennt je Gruppe und Angabe richtig/falsch/leer mit Quote, und ohne `--details` stehen keine Dateinamen, Namen oder Beträge darin.
- **AC-10:** Given ein eigener Belegbestand / When die Messung läuft / Then liegt das Ergebnis (nur Zahlen) als Kommentar im Issue #21, und mindestens 95 % der sicheren Vorschläge sind vollständig richtig (sonst Verschärfung wie oben, mit Zahlen im Issue).

## Was darf sich nicht ändern

- Archiv, Manifest, Metadaten, der tägliche Lauf und der DATEV-Export bleiben unberührt; nichts wird geschrieben.
- `auslesen.lies` und `werkzeuge/auslesen_messen.py` liefern dieselben Ergebnisse (bestehende Tests grün).
- Keine Lieferantennamen, Kontonummern echter Lieferanten oder Belegdaten in Code, Tests oder Issue; das Regelwerk entsteht nur aus dem lokalen Kontoblatt. Keine neue Abhängigkeit.

## Test Plan

- Unit-Tests mit im Test erzeugtem Kontoblatt (CSV im DATEV-Aufbau) und `Angaben`-Objekten bzw. erfundenen Belegen aus `tests/conftest.py`.
- Jeder Test zuerst rot, dann grün; danach Lauf der betroffenen Tests (`test_kontierung`, `test_kontierung_messen`, `test_cli`, `test_auslesen`, `test_auslesen_messen`).
- Nachweis am echten Bestand: Messung gegen Kontoblatt und Beleg-ZIP (AC-10), `belege vorschlagen` an drei echten Belegen als Stichprobe angesehen (nur im Terminal).

## Definition of Done

- AC-1 bis AC-10 erfüllt, alle Tests grün, bestehende Tests unverändert grün.
- Messergebnis (nur Zahlen) als Kommentar in #21; Zusammenfassung im Issue aktualisiert.
- README (Abschnitt Befehle) nennt `belege vorschlagen`; `docs/architektur.md` nennt das neue Modul.
- Höchstens 5 Dateien App-Code, rund 200 Zeilen, Funktionen höchstens 50 Zeilen.

## Manuelle Test-Schritte

Entfallen (keine manuellen Tests); der Nachweis sind die Tests oben und die Messung gegen den Bestand 2026 (AC-10), selbst ausgeführt.

## Inline-Test (wird während Implementierung geschrieben)

- [ ] `tests/test_kontierung.py`: AC-1 bis AC-7
- [ ] `tests/test_cli.py`: AC-8
- [ ] `tests/test_kontierung_messen.py`: AC-9
