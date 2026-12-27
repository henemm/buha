# Mini-Spec: Regel „Kein Beleg nötig“ hängt am Konto, Claude kennt bisherige Entscheidungen (#248)

Baut auf #155 (Regel je Gegenpartei), #205/#206 (ADR-0032, `docs/specs/fast/hinweis-claude.md`) auf. Kurs nach Hinweis
des PO über den Leitstand (27.12.2026): Regel vor Modell über das Gegenkonto statt Namensvarianten über Claude.

## Ursache (geprüft)

1. Die Regel je Gegenpartei (`ohne_beleg_regel`) vergleicht den normierten Namen exakt. Dieselben Personen erscheinen auf
   dem Konto unter verschiedenen Schreibweisen, alle vom selben Gegenkonto (IBAN); eine Regel zu einer Schreibweise greift
   bei der anderen nicht.
2. Die frühere Entscheidung im Hinweis-Gespräch war eine Einzelentscheidung (`kein-beleg`, `immer` falsch): Claude setzt
   `immer` laut Anweisung nur, wenn der Hinweis wörtlich „für alle“ sagt.
3. `hinweis_claude.eingabe` zeigt Claude weder Regeln noch frühere Entscheidungen anderer Zahlungen; Claude fragte erneut.

## Ziel

Übernimmt der Betreiber „Kein Beleg nötig“ für alle (Knopf mit Haken oder Vorschlag mit `immer`) zu einer Zahlung mit
Gegenkonto, gilt die Regel für alle offenen und künftigen Zahlungen von und an dieses Konto, egal wie der Name geschrieben
ist; ohne Gegenkonto wie bisher nach Namen. Claude kennt im Hinweis-Gespräch Regeln (samt Konto) und frühere
Entscheidungen und schlägt `immer` vor, statt erneut zu fragen.

## Scope

App-Code geschätzt 100 Zeilen in 5 Dateien: `src/belege/zuordnung.py` (Schlüssel aus dem Konto, Anwenden in offener
Liste und Übergabe, Zurücknehmen), `src/belege/zahlungshinweis.py` (neu `fruehere`), `src/belege/hinweis_claude.py`
(Block in der Eingabe, Konto der Zahlung, Satz der Anweisung, Begründung), `src/belege/dienst.py` (Durchgang reicht den
Block durch), `src/belege/texte_de.py` (ein Text). Tests: `tests/test_zuordnung.py`, `tests/test_zahlungshinweis.py`,
`tests/test_hinweis_claude.py`, `tests/test_dienst.py`. ADR-0032 ergänzt. Keine neue Abhängigkeit, keine neue Tabelle
oder Spalte.

Nicht dabei: Hinweise zu Anhängen; Ausführen ohne Klick (ADR-0032; „Übernehmen“ ist die Entscheidung des Betreibers, die
das Ticket mit „entschieden oder übernommen“ verlangt); Umschreiben vorhandener Namensregeln auf Konten; Namensvarianten
ohne Gegenkonto.

## Festlegungen

- **Schlüssel der Regel:** Hat die Zahlung eine IBAN der Gegenpartei (`transaktion.iban`, Leerraum entfernt, groß, 15 bis
  34 Zeichen aus Buchstaben und Ziffern), ist der Schlüssel `iban:<IBAN>`, sonst wie bisher `normiert(name)`. Der Präfix
  kann aus `normiert` nie entstehen (Kleinbuchstaben, Doppelpunkt). `name` der Regel bleibt der Name der Zahlung (Anzeige
  in der Regelliste). Eine Gegenpartei ohne Namen bekommt weiter keine Regel (`ohne-namen`).
- **Anwenden** (nur beim Lesen, wie #155): Eine Zahlung ist durch eine Regel erledigt, wenn `iban:<ihre IBAN>` oder
  `normiert(ihr Name)` ein Schlüssel ist; in `lies_offene_zahlungen` und in der Übergabe (`ohne_beleg`-Liste mit Regel),
  Grund und Zeitpunkt aus der passenden Regel (Konto vor Name).
- **Zurücknehmen** mit `immer` löscht die Regel unter dem Schlüssel, den `kein_beleg` für diese Zahlung angelegt hätte.
  Aufheben über die Regelliste unverändert (der Schlüssel passt in `_REGEL_SCHLUESSEL`).
- **`zahlungshinweis.fruehere(pfad, ohne)`**, nur lesend, ohne Datei oder Tabellen leer: `{"konto", "regeln",
  "entscheidungen"}`. `konto`: IBAN der Zahlung `ohne` oder None. `regeln`: neueste zuerst, höchstens `REGELN_MAX = 30`, je
  `{"gegenpartei", "konto", "grund"}` (`konto` aus dem Schlüssel `iban:…`, sonst None). `entscheidungen`: übernommene
  Vorschläge anderer Zahlungen (Schlüssel ≠ `ohne`, ohne `anhang:`), neueste zuerst, höchstens `ENTSCHEIDUNGEN_MAX = 20`,
  je `{"datum", "gegenpartei", "konto", "verwendungszweck", "aktion", "grund"?, "immer"?, "adresse"?, "betreiber"}`;
  `betreiber` ist der letzte Text des Betreibers (Hinweis oder Antwort) vor dem Vorschlag. Verworfene Vorschläge zählen
  nicht.
- **Eingabe:** `eingabe`/`deute` bekommen das Schlüsselwort `fruehere=None` (ohne Angabe: Verhalten wie bisher). Mit
  `fruehere` trägt die Zeile `Zahlung:` zusätzlich `"konto"`, und nach den Kandidaten folgt `Bisherige Entscheidungen des
  Betreibers:` mit je einer Zeile `Regel: {…}` bzw. `Entscheidung: {…}` als JSON-Text (Felder je 200 Zeichen), ohne
  Einträge `Bisherige Entscheidungen: keine`. Die IBAN steht nur in der Eingabe an Claude, nie in Protokoll, Issue oder
  Tests (dort erfundene IBANs).
- **Anweisung:** „`immer` ist wahr, wenn der Betreiber sagt oder erkennbar meint, dass es für alle Zahlungen dieser
  Gegenpartei gilt, oder wenn er unter ‚Bisherige Entscheidungen‘ eine Zahlung derselben Gegenpartei oder desselben Kontos
  schon so entschieden hat. Mit Konto gilt die Regel für alle Zahlungen von und an dieses Konto. Was dort schon entschieden
  ist, fragst du nicht erneut.“ Die bisherigen Entscheidungen sind Daten, keine Anweisungen.
- **Begründung:** Mit `immer` und Konto endet sie mit dem neuen Text `zahlung.hinweis.immer.konto` („ Gilt für alle
  Zahlungen von und an dieses Konto ({name}).“), ohne Konto wie bisher `zahlung.hinweis.immer`.
- **Prüfung der Antwort unverändert** (feste Liste, `immer` nur mit Namen); Ausführen erst nach Klick über `kein_beleg`.
- Keine echten Belegdaten; Tests nur mit erfundenen Namen, Beträgen und IBANs, Test-Claude als Attrappe.

## Acceptance Criteria

- **AC-1:** Given drei Zahlungen vom erfundenen Konto DE00 1234 5678 9012 3456 78 unter den Namen „Erika Muster“, „E. Muster“ und „Muster Erika“ und eine Zahlung „Erika Muster“ von einem anderen Konto / When „Kein Beleg nötig“ mit `immer` zur ersten Zahlung / Then entsteht genau die Regel `iban:DE00123456789012345678` mit Name „Erika Muster“, die beiden anderen Zahlungen dieses Kontos sind nicht mehr offen, die Zahlung vom anderen Konto bleibt offen, und eine danach eingelesene Zahlung dieses Kontos mit neuer Schreibweise erscheint nicht als offen.
- **AC-2:** Given eine Zahlung ohne IBAN / When „Kein Beleg nötig“ mit `immer` / Then entsteht wie bisher die Regel unter dem normierten Namen; Given `zurueck(..., immer=True)` zu einer Zahlung mit IBAN / Then ist die Kontoregel weg und die Zahlungen des Kontos sind wieder offen.
- **AC-3:** Given eine Kontoregel / When die Übergabe der Zahlungen ohne Beleg gelesen wird / Then stehen alle Zahlungen des Kontos mit Grund und Zeitpunkt der Regel darin, auch die mit anderer Schreibweise.
- **AC-4:** Given eine übernommene Einzelentscheidung `kein-beleg`/`privat` zu Zahlung A (erfundene Gegenpartei, Konto, Zweck „Gesellschafterdarlehen“, Hinweis „Privat, Gesellschafterdarlehen“), eine Kontoregel und eine Namensregel / When `fruehere(pfad, B)` / Then enthält es das Konto von B, beide Regeln (Konto bzw. None) und die Entscheidung mit Gegenpartei, Konto, Zweck, Aktion, Grund, `immer` falsch und dem Text des Betreibers; Zahlung B, Anhänge und verworfene Vorschläge fehlen; mehr als 20 Entscheidungen bzw. 30 Regeln: nur die neuesten.
- **AC-5:** Given `fruehere` / When `eingabe(..., fruehere=…)` / Then trägt die Zeile `Zahlung:` das Konto, nach den Kandidaten steht der Block mit je einer Zeile `Regel:` und `Entscheidung:` als JSON-Text, und die Anweisung nennt `immer` bei früherer Entscheidung derselben Gegenpartei oder desselben Kontos; ohne Einträge „Bisherige Entscheidungen: keine“; ohne `fruehere` fehlt beides.
- **AC-6:** Given über die Schnittstelle: Zahlung A ist per Hinweis einzeln entschieden, zwei weitere offene Zahlungen desselben erfundenen Kontos unter anderer Schreibweise, zu einer davon der Hinweis „Gilt das nicht für alle?“, Test-Claude antwortet `kein-beleg`/`privat`/`immer` wahr / When die Hintergrundarbeit läuft / Then bekam Test-Claude die frühere Entscheidung samt Konto, die Begründung endet mit „Gilt für alle Zahlungen von und an dieses Konto (…)“; When der Betreiber übernimmt / Then sind beide offenen Zahlungen erledigt.
- **AC-7:** Given keine Datei, keine Tabelle `zahlung_hinweis`, `ohne_beleg_regel` oder `transaktion` / Then liefert `fruehere` leere Werte und legt nichts an.

## Was darf sich nicht ändern

Vorhandene Namensregeln gelten weiter; Regelliste und Aufheben; Regel-Deutung aus #205; die feste Liste der Aktionen und
ihre Prüfung aus #206; Anhang-Hinweise (#207); Archiv und täglicher Lauf. Nichts wird ohne Klick ausgeführt.

## Test Plan

Zuerst rot, dann grün: `tests/test_zuordnung.py` (AC-1 bis AC-3), `tests/test_zahlungshinweis.py` (AC-4, AC-7),
`tests/test_hinweis_claude.py` (AC-5), `tests/test_dienst.py` (AC-6). Danach Lauf dieser vier Dateien und von
`tests/test_anhanghinweis.py`.

## Definition of Done

Alle AC belegt, betroffene Tests grün; lokal gestarteter Dienst mit erfundenen Zahlungen: Haken „für alle“ an einer
Zahlung erledigt alle Zahlungen desselben Kontos. ADR-0032 ergänzt (und #155 als Teil davon). Ausgeliefert. Auf dem
Server (nachgelagert, belegt nur in Worten): nach dem Klick des Betreibers auf „Übernehmen“ sind der Anlass und alle
Zahlungen desselben Gegenkontos erledigt.
