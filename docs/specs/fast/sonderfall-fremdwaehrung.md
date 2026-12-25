# Mini-Spec: Sonderfall Ausland und Fremdwährung (#145)

Teil von #24. Belege in fremder Währung (heute nur USD) dürfen nie mit ihrem
Fremdwährungsbetrag ins Quartalspaket. Der Euro-Betrag kommt aus der zugeordneten Finom-Zahlung (Finom liefert keinen
Originalbetrag, darum Regel mit festem Kursband, kein Modell). Reverse Charge (Schlüssel 511/506) liest BuHa schon richtig;
falsch war nur die Bemessung.

## Betroffene Dateien

- `src/belege/zuordnung.py`: Kursband `KURS = {"USD": (0,80, 1,05)}` Euro je Dollar,
  Zahlfenster für Fremdwährung `NACH_FREMD = 10` Tage (Kartenzahlung am Belegtag; 60 Tage würden Monatsabos mehrdeutig
  machen), `VOR` bleibt 7. `_regel`: EUR wie bisher exakt; Währung in `KURS` → Betrag im Band. `ordne_zu` nimmt Belege
  in EUR oder einer Währung aus `KURS`. Signaturen bleiben (Absprache mit #140). Neu: `lies_euro` (nur lesend,
  SHA-256 → Summe `zuordnung.betrag` in Cent, auch Regel „nachgereicht“ und mehrere Zeilen je Beleg aus #140).
- `src/belege/buchungen.py`: `gebuchte(von, bis, arten, euro=None)`; `euro` nennt für jeden Beleg in fremder Währung
  den Euro-Betrag oder None. Mit Betrag: Paketbetrag = Euro-Betrag, Steuer-Teile anteilig umgerechnet (ganze Cent, Rest
  auf den letzten Teil, Summe = Euro-Betrag). Ohne: offen mit Grund „Fremdwährung ohne Euro-Betrag“.
- `src/belege/uebergaben.py`: `bestand` baut `euro` aus `lies_angaben` und `lies_euro`.

## Scope

- Drin: USD-Belege (Kursband), Euro-Betrag aus der zugeordneten Zahlung ins Paket, eigener offener Grund ohne Zahlung.
- Nicht drin: weitere Währungen (KURS lässt sich später ergänzen), neue Anzeige in BuHa,
  Sammel- und Teilzahlungen.
- Überholt durch henemm/buha#140 (neues Repo, nicht die alte #140; ADR-0021, `kursdifferenz-fremdwaehrung.md`): Tageskurse der EZB sind jetzt drin; AC-3 und AC-5 gelten dort mit dem EZB-Betrag statt dem Zahlbetrag, die Zahlung liefert nur noch die Kursdifferenz.

## Test Plan

- Unit-Tests mit erfundenen Daten für AC-1 bis AC-6 (zuerst rot, dann grün), danach die betroffenen Testdateien
  `tests/test_zuordnung.py`, `tests/test_uebergaben.py`, `tests/test_buchungen.py` komplett.
- Ende-zu-Ende-Messung: `ordne_zu` mit den Bankzeilen des Kontoblatts gegen die eigenen DATEV-Belege,
  gezählt USD richtig/falsch/keins und EUR-Treffer vorher/nachher.

## Definition of Done

- Alle AC durch Tests belegt, alle Tests grün, CI grün, auf dem Server ausgeliefert.
- Messung am eigenen Bestand ausgewertet (Ergebnis bleibt auf dem Server), Issue geschlossen, Messdaten gelöscht.

## Acceptance Criteria

- **AC-1:** Given ein Beleg „Example Cloud Inc., Total USD 20.00, Reverse charge“ (Schlüssel 511) und eine Finom-Kartenzahlung −18,55 € an „EXAMPLE CLOUD“ am Belegtag / When `ordne_zu` läuft / Then entsteht genau ein Paar mit Betrag 1855 Cent und Regel „name“.
- **AC-2:** Given derselbe USD-Beleg und eine Zahlung außerhalb des Kursbands (−25,00 €) oder mehr als 10 Tage nach dem Belegdatum / When `ordne_zu` läuft / Then entsteht kein Paar.
- **AC-3:** Given der USD-Beleg ist der Zahlung −18,55 € zugeordnet und als „wahrscheinlich“ vorgeschlagen / When das Quartalspaket (oder die Übersicht) gebaut wird / Then steht er mit 18,55 € und Schlüssel 511 im Paket, nie mit 20,00. (Seit #140: Betrag zum EZB-Kurs, siehe `kursdifferenz-fremdwaehrung.md` AC-3.)
- **AC-4:** Given ein USD-Beleg ohne zugeordnete Zahlung / When das Quartalspaket gebaut wird / Then fehlt er im Paket und steht unter „Noch offen“ mit dem Grund „Fremdwährung ohne Euro-Betrag“.
- **AC-5:** Given ein USD-Beleg mit zwei Steuer-Teilen (z. B. 15.00 und 5.00 USD) und Euro-Betrag 18,55 € / When das Paket gebaut wird / Then werden die Teile anteilig in ganze Euro-Cent umgerechnet und ergeben zusammen genau 18,55 €. (Seit #140: anteilig zum EZB-Betrag, siehe `kursdifferenz-fremdwaehrung.md` AC-4.)
- **AC-6:** Given Belege in EUR oder ohne Währungsangabe / When Zuordnung und Paket laufen / Then verhalten sie sich genau wie vorher (exakter Betrag, 60-Tage-Fenster, Betrag vom Beleg).

## Was darf sich nicht ändern

- EUR-Zuordnung (exakter Betrag, Fenster −7 bis +60 Tage, Nummer oder Name nötig, nur eindeutige Paare).
- Signaturen von `ordne_zu` und `_regel` (#140 baut darauf auf).
- Archiv, Manifest und `zuordnung` werden nur gelesen bzw. wie bisher nur ergänzt.
- Keine neue sichtbare Zeile in BuHa: der neue Grund zählt in der Übersicht unter den übrigen offenen Belegen.

## Manuelle Test-Schritte

1. Keine (Projektregel: keine manuellen Tests). Nachweis über automatische Tests mit erfundenen Daten und eine
   Messung am eigenen Bestand (Ergebnis bleibt auf dem Server).

## Inline-Test (wird während Implementierung geschrieben)

- [ ] tests/test_zuordnung.py: Kursband, Fenster, Eindeutigkeit, EUR unverändert, `lies_euro` summiert.
- [ ] tests/test_uebergaben.py: Paket mit Euro-Betrag und Schlüssel 511, offen mit neuem Grund, Teile anteilig.
- [ ] Messung: Trefferquote USD (richtig/falsch/keins) und EUR vorher/nachher am eigenen Bestand.
