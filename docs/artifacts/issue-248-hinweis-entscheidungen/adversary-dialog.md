# Adversary Dialog — issue-248-hinweis-entscheidungen
Spec: docs/specs/fast/hinweis-entscheidungen.md
Datum: 2026-12-27 18:25

## Checkliste
- [x] **AC-1:** Given drei Zahlungen vom erfundenen Konto DE00 1234 5678 9012 3456 78 unter den Namen „Erika Muster“, „E. Muster“ und „Muster Erika“ und eine Zahlung „Erika Muster“ von einem anderen Konto / When „Kein Beleg nötig“ mit `immer` zur ersten Zahlung / Then entsteht genau die Regel `iban:DE00123456789012345678` mit Name „Erika Muster“, die beiden anderen Zahlungen dieses Kontos sind nicht mehr offen, die Zahlung vom anderen Konto bleibt offen, und eine danach eingelesene Zahlung dieses Kontos mit neuer Schreibweise erscheint nicht als offen. — Beleg: Gezielter Lauf (zuordnung, zahlungshinweis, hinweis_claude, dienst, anhanghinweis): 952 passed
- [x] **AC-2:** Given eine Zahlung ohne IBAN / When „Kein Beleg nötig“ mit `immer` / Then entsteht wie bisher die Regel unter dem normierten Namen; Given `zurueck(..., immer=True)` zu einer Zahlung mit IBAN / Then ist die Kontoregel weg und die Zahlungen des Kontos sind wieder offen. — Beleg: Gezielter Lauf (zuordnung, zahlungshinweis, hinweis_claude, dienst, anhanghinweis): 952 passed
- [x] **AC-3:** Given eine Kontoregel / When die Übergabe der Zahlungen ohne Beleg gelesen wird / Then stehen alle Zahlungen des Kontos mit Grund und Zeitpunkt der Regel darin, auch die mit anderer Schreibweise. — Beleg: Gezielter Lauf (zuordnung, zahlungshinweis, hinweis_claude, dienst, anhanghinweis): 952 passed
- [x] **AC-4:** Given eine übernommene Einzelentscheidung `kein-beleg`/`privat` zu Zahlung A (erfundene Gegenpartei, Konto, Zweck „Gesellschafterdarlehen“, Hinweis „Privat, Gesellschafterdarlehen“), eine Kontoregel und eine Namensregel / When `fruehere(pfad, B)` / Then enthält es das Konto von B, beide Regeln (Konto bzw. None) und die Entscheidung mit Gegenpartei, Konto, Zweck, Aktion, Grund, `immer` falsch und dem Text des Betreibers; Zahlung B, Anhänge und verworfene Vorschläge fehlen; mehr als 20 Entscheidungen bzw. 30 Regeln: nur die neuesten. — Beleg: Gezielter Lauf (zuordnung, zahlungshinweis, hinweis_claude, dienst, anhanghinweis): 952 passed
- [x] **AC-5:** Given `fruehere` / When `eingabe(..., fruehere=…)` / Then trägt die Zeile `Zahlung:` das Konto, nach den Kandidaten steht der Block mit je einer Zeile `Regel:` und `Entscheidung:` als JSON-Text, und die Anweisung nennt `immer` bei früherer Entscheidung derselben Gegenpartei oder desselben Kontos; ohne Einträge „Bisherige Entscheidungen: keine“; ohne `fruehere` fehlt beides. — Beleg: Gezielter Lauf (zuordnung, zahlungshinweis, hinweis_claude, dienst, anhanghinweis): 952 passed
- [x] **AC-6:** Given über die Schnittstelle: Zahlung A ist per Hinweis einzeln entschieden, zwei weitere offene Zahlungen desselben erfundenen Kontos unter anderer Schreibweise, zu einer davon der Hinweis „Gilt das nicht für alle?“, Test-Claude antwortet `kein-beleg`/`privat`/`immer` wahr / When die Hintergrundarbeit läuft / Then bekam Test-Claude die frühere Entscheidung samt Konto, die Begründung endet mit „Gilt für alle Zahlungen von und an dieses Konto (…)“; When der Betreiber übernimmt / Then sind beide offenen Zahlungen erledigt. — Beleg: Gezielter Lauf (zuordnung, zahlungshinweis, hinweis_claude, dienst, anhanghinweis): 952 passed
- [x] **AC-7:** Given keine Datei, keine Tabelle `zahlung_hinweis`, `ohne_beleg_regel` oder `transaktion` / Then liefert `fruehere` leere Werte und legt nichts an. — Beleg: Gezielter Lauf (zuordnung, zahlungshinweis, hinweis_claude, dienst, anhanghinweis): 952 passed

## Dialog

### Runde 1
**Adversary:** AC-1/2/3: Beweis, dass Kontoregel alle Schreibweisen erledigt, anderes Konto offen bleibt, zurueck(immer) die richtige Regel löscht, Konto vor Name; Probe mit Kleinbuchstaben/Leerraum/zu kurzer/langer IBAN/None.
**Implementierer:** Eigene Probe: iban("de00 1234 5678 9012 3456 78") -> DE00123456789012345678; "short", 35 Zeichen, None, Umlaute -> None; regel_schluessel ohne gültige IBAN -> normierter Name; _passende_regel Konto vor Name. kein_beleg und zurueck nutzen denselben _schluessel. Gezielter Lauf (zuordnung, zahlungshinweis, hinweis_claude, dienst, anhanghinweis): 952 passed, darunter test_ac1_*, test_ac2_*, test_ac3_* (248).
Code reference: src/belege/zuordnung.py:67
Code reference: src/belege/dienst.py:1463

### Runde 2
**Adversary:** AC-4/5/6/7: fruehere ohne Datei/Tabellen, IBAN nie im Protokoll, Grenzen, Anweisung, Begründung mit Konto, Durchreichen im Dienst, Aufheben iban:-Schlüssel über HTTP-Regex.
**Implementierer:** Probe: fruehere auf fehlender Datei -> leer, kein Verzeichniseintrag; leere DB -> leer, keine Tabelle angelegt (mode=ro). Abfrage filtert e.finom_id != ohne und anhang:, verworfene fehlen (nur art entscheidung/uebernommen), LIMIT 20, Regeln [:30]. eingabe: Zeile Zahlung: mit konto, Block nach Kandidaten, "keine" bei leer, ohne fruehere unverändert; Felder auf 200 gekürzt. Begründung hängt .konto an nur bei immer und Konto. Dienst reicht fruehere(pfad, f) durch, Log nur Fehlerart. _REGEL_SCHLUESSEL erlaubt Doppelpunkt, Schlüssel max 39 Zeichen. Tests test_ac4_*, test_ac5_*, test_ac6 (test_dienst), test_ac7_* grün. Restrisiko (kein Bruch): ein fruehere-Fehler (z.B. defektes JSON) hält den ganzen Durchgang an, wie bisherige Fehlerpfade (nur Warnung).
Code reference: src/belege/zahlungshinweis.py:122
Code reference: src/belege/hinweis_claude.py:92
Code reference: src/belege/texte_de.py:178

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**VERIFIED**

Keine Brüche gefunden; 952 gezielte Tests grün, Proben bestätigen Spec.

## Geprüfte Dateien

- sha256:3e4dc2edfd7b0cc53339edfcfcd066d424e5fa91c08e8c1135c25c711ea60ceb  src/belege/dienst.py
- sha256:515549f721f737fc1920da94e8a1a0d806c9b352dfb1ce2066d7eaa487eedc26  src/belege/hinweis_claude.py
- sha256:9ab9dd6a2911217a58ddea076b3bd845ccef024862289aae1fbdd4718fb52e45  src/belege/texte_de.py
- sha256:0c03c654e4b720f7e25e4f273a6215b61ec8e0818f5aa262c44b601bd70acb8d  src/belege/zahlungshinweis.py
- sha256:f78de4093d148d97500616725915fefa2265d75ec94ac5e788cf16c41bcb1707  src/belege/zuordnung.py

## Prüfbasis

- base: b88aeb6a1a9cb4b31b686094f94ed1793c4ed59f
- blob:90c54ac19e70e63ad70a86fff14520c4ad4c2f6f  src/belege/dienst.py
- blob:4fe7f43d9f636c9a1a176f53faeac8e8bea8e07c  src/belege/hinweis_claude.py
- blob:f4322d15dabe5b44fb4eebdcc0415b9fa1472cc5  src/belege/texte_de.py
- blob:f92b96ffdd087243755846f3b02a994a61da91ee  src/belege/zahlungshinweis.py
- blob:4b15bb96265fc9497a1c50704a5bf5ce781cb9f5  src/belege/zuordnung.py
- fp:65a261993ee89de81c5d7dc0b983b88f0128f47b30d7c890223440e8c641d071  src/belege/dienst.py
- fp:26d3fbca02de78a305fef099946502686face44ab74615dcd0f0409f067f2e40  src/belege/hinweis_claude.py
- fp:e6e15dd79825f3e8ad8e241dac148fe0e1e8606bee67e5073a83daf1773cf5df  src/belege/texte_de.py
- fp:6939b408bd954f1e91a128062b9fa5e42efbd880f097672e2ced556bf9679c2f  src/belege/zahlungshinweis.py
- fp:b4cddb9e297551106745e3fa15bc61fb73529017d4955610d5289aeeab85b4a7  src/belege/zuordnung.py
