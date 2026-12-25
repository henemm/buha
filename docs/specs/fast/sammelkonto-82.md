# Mini-Spec: Gesamtprüfung wertet Buchungen des Steuerbüros auf ein Sammelkonto eigens

Issue: #82 (Epic #14, gefunden mit #51). Workflow: `sammelkonto-82`, Fast Track.

## Problem und Ziel

Das Steuerbüro bucht Rechnungen eines Lieferanten mit eigenem Personenkonto teils auf ein Sammelkonto („Diverse Lieferanten/Kreditoren“). BuHa schlägt das eigene Konto vor; die Gesamtprüfung zählt das heute als Abweichung „Personenkonto“, im Buchungsvorschlag und im Quartalspaket. Entscheidung (PO 2026-12-25, bestätigt vom Leitstand, Begründung ADR-0015): **Das eigene Konto gilt.** BuHa bleibt beim Vorschlag; die Gesamtprüfung wertet solche Fälle eigens als „Steuerbüro uneinheitlich“, nicht als Fehler von BuHa.

Ohne Modell: Ein Sammelkonto erkennt eine feste Regel an der Beschriftung des Personenkontos.

## Scope

Nur das Prüfwerkzeug, kein App-Code im Betrieb:

| Datei | Änderung |
|---|---|
| `werkzeuge/gesamt_schritte.py` | Sammelkonto erkennen; in `miss_vorschlag` und `miss_paket` zählt ein anderes Personenkonto gegen ein Sammelkonto nicht als Ursache, sondern als „Steuerbüro uneinheitlich“ |
| `werkzeuge/gesamt_daten.py` | `Ergebnis.uneinheitlich` (je Schritt Beleg → Werte) |
| `werkzeuge/gesamt_messen.py` | Bericht: Abschnitt je Schritt „Steuerbüro uneinheitlich {Schritt}: Sammelkonto statt Personenkonto des Lieferanten“ |
| `docs/specs/datev/gesamtpruefung.md` | Regel ergänzt |

Tests: `tests/test_gesamt_messen.py`, alle Namen, Konten und Beträge erfunden.

Nicht dabei: Änderungen an `kontierung.py` und am Betrieb (Vorschlag, Paket bleiben gleich), andere Ursachen aus #51.

## Festlegungen

- **Sammelkonto:** Personenkonto, dessen Beschriftung (Spalte „Beschriftung Konto“) nach führenden Satzzeichen mit „divers“ beginnt, ohne Groß/Klein („Diverse Lieferanten/Kreditoren“, „diverse Debitoren“).
- **Buchungsvorschlag:** Ist das gebuchte Personenkonto ein Sammelkonto und schlägt BuHa ein anderes Konto vor (nicht leer), entfällt die Ursache „Personenkonto“. Gegenkonto, Schlüssel und Aufteilung werden weiter verglichen. Bleibt keine Ursache und ist der Vorschlag nicht unsicher, lautet das Urteil `uneinheitlich`; der Fall steht in `e.uneinheitlich[Schritt]` mit den Werten wie bei einer Abweichung. Unsichere Vorschläge bleiben offen wie bisher.
- **Quartalspaket:** gleiche Regel je Zeile: Steht im Soll das Sammelkonto, zählt ein anderes Personenkonto nicht als Ursache; sonst wie bisher.
- **Zählung:** `uneinheitlich` zählt nicht in die Quote (weder richtig noch falsch), aber in die Grundmenge der Abdeckung, wie `offen`. In Sonderfall-Gruppen gilt es nicht als Abweichung.

## Acceptance Criteria

- **AC-1:** Given ein erfundener Lieferant mit eigenem Personenkonto und mehreren Rechnungen dort, dazu eine seiner Rechnungen auf dem Sammelkonto „Diverse Lieferanten/Kreditoren“ mit gleichem Gegenkonto und Schlüssel / When die Gesamtprüfung läuft / Then zählt diese Rechnung im Buchungsvorschlag und im Quartalspaket als `uneinheitlich`, steht in `uneinheitlich` beider Schritte und nicht in den Abweichungen.
- **AC-2:** Given dieselbe Rechnung auf dem Sammelkonto, aber mit anderem Gegenkonto als vorgeschlagen / When die Gesamtprüfung läuft / Then zählt sie als falsch mit der Ursache „Gegenkonto“ und ohne die Ursache „Personenkonto“.
- **AC-3:** Given eine Rechnung, die das Steuerbüro auf ein anderes Personenkonto ohne „Diverse“ in der Beschriftung bucht als vorgeschlagen / When die Gesamtprüfung läuft / Then bleibt sie eine Abweichung „Personenkonto“ wie bisher.
- **AC-4:** Given ein Ergebnis mit einem uneinheitlichen Fall / When der Bericht geschrieben wird / Then steht ein Abschnitt „Steuerbüro uneinheitlich“ je Schritt mit Dateiname und Werten, und die Quote des Schritts zählt den Fall nicht mit.

## Was darf sich nicht ändern

- Betrieb, `kontierung.py`, Paket und Archiv bleiben unberührt.
- Alle übrigen Urteile, Abweichungen und Gruppen der bestehenden Tests bleiben gleich.

## Test Plan

- Tests zuerst rot, dann grün; danach `tests/test_gesamt_messen.py` ganz und die ganze Testreihe.
- Nachweis: Gesamtdurchlauf auf dem Server vorher/nachher; der Fall steht nicht mehr unter „Personenkonto“, sondern unter „Steuerbüro uneinheitlich“, kein Schritt schlechter (Zahlen bleiben dort).

## Definition of Done

- AC-1 bis AC-4 erfüllt, alle Tests grün, PR mit grünen Prüfungen gemergt, Server auf neuem Stand.
- Gesamtdurchlauf vorher/nachher auf dem Server, Nachweis-Kommentar in #82 ohne Zahlen und Namen, Issue geschlossen.
