# Mini-Spec: Übergaben – geänderte Steuer-Teile eines übergebenen Belegs erkennen

Issue: #123 (Folge aus der Gegenprüfung zu #98, Epic #24). Workflow: `uebergaben-steuer-teile`, Fast Track.

## Problem und Ziel

Seit #98 geht ein Beleg mit mehreren Steuersätzen mit seinen Steuer-Teilen (je Schlüssel ein Bruttoteil) ans Steuerbüro. Die Momentaufnahme `uebergabe_beleg` hält diese Teile nicht fest, und `_geaendert` vergleicht nur Personenkonto, Gegenkonto, Schlüssel, Betrag und Datum. Ändern sich danach nur die Teile (Schlüssel bleibt „mehrere“, Gesamtbetrag gleich), erscheint der Beleg in der Nachlieferung nicht unter „Nach früherer Übergabe geändert“, und das Steuerbüro bucht mit den alten Teilen weiter.

Danach: Jede Übergabe hält die Teile je Beleg fest; weichen die heutigen Teile von den festgehaltenen ab, steht der Beleg in der Anleitung der nächsten Nachlieferung unter „geändert“, mit früheren und heutigen Teilen.

## Scope

| Datei | Änderung |
|---|---|
| `src/belege/uebergaben.py` | Spalte `teile TEXT NOT NULL DEFAULT '[]'` an `uebergabe_beleg` (neu in `TABELLEN`, für alte Speicher per `ALTER TABLE` beim schreibenden Öffnen nachgerüstet, wie `buchungen._spalte_teile`, gleichzeitiger Start abgefangen); `_halte_fest` schreibt die Teile als JSON-Liste `[[schluessel, betrag], …]`; `_geaendert` liest sie (fehlt die Spalte im nur lesend geöffneten alten Speicher: keine) und vergleicht sie normalisiert (sortiert) mit den heutigen, aber nur, wenn festgehaltene Teile vorhanden sind |
| `src/belege/datev/paket.py` | `_gebucht_text` hängt bei vorhandenen Teilen „(Teile: BU 401 119,00 €, BU 402 107,00 €)“ an, für frühere und heutige Buchung |

Rund 25 Zeilen App-Code. Tests in `tests/test_uebergaben.py`, nur erfundene Belege. Trigger gegen UPDATE und DELETE bleiben unverändert; `ALTER TABLE ADD COLUMN` löst sie nicht aus, alte Zeilen behalten `'[]'`.

**Warum nur bei festgehaltenen Teilen vergleichen:** Eine Zeile aus der Zeit vor dieser Änderung hat `'[]'`, obwohl der Beleg vielleicht Teile hatte; ein Vergleich würde ihn fälschlich als geändert melden. Wechselt ein Beleg von einem Satz zu mehreren oder umgekehrt, ändert sich ohnehin der Schlüssel, und das erkennt der bisherige Vergleich.

**Alternative (verworfen):** Teile aus dem EXTF-Stapel des früheren Pakets zurücklesen, ohne neue Spalte. Verworfen, weil Parsen des Stapels fehleranfälliger ist und die Momentaufnahme ohnehin der Ort ist, an dem festgehalten wird, was übergeben wurde (#108).

## Acceptance Criteria

- **AC-1:** Given ein Beleg mit den Teilen 401 (119,00 €) und 402 (107,00 €) / When er übergeben wird / Then steht in `uebergabe_beleg.teile` für ihn genau diese Liste als JSON; ein Beleg mit einem Satz hat `'[]'`.
- **AC-2:** Given dieser Beleg ist übergeben, danach ändern sich nur seine Teile (z. B. 401 129,00 €, 402 97,00 €, Schlüssel und Gesamtbetrag gleich) und ein anderer Beleg ist neu gebucht / When die Nachlieferung erzeugt wird / Then steht er in der Anleitung unter „Nach früherer Übergabe geändert“ mit früheren und heutigen Teilen und ist nicht noch einmal im Stapel.
- **AC-3:** Given ein übergebener Beleg mit Teilen, deren Reihenfolge sich heute unterscheidet, die Werte aber gleich sind / When die Nachlieferung erzeugt wird / Then steht er nicht unter „geändert“.
- **AC-4:** Given ein Übergaben-Speicher aus altem Stand ohne Spalte `teile` mit einer festgehaltenen Übergabe / When eine Nachlieferung erzeugt wird / Then läuft sie ohne Fehler, die Spalte ist danach da, die alte Zeile hat `'[]'`, und Belege der alten Zeilen gelten nur bei Abweichung in Konto, Schlüssel, Betrag oder Datum als geändert.
- **AC-5:** Given derselbe alte Speicher / When eine Probe (`probe`, nur lesend) läuft / Then läuft sie ohne Fehler und ändert den Speicher nicht (keine neue Spalte).
- **AC-6:** Given eine festgehaltene Übergabe / When jemand `teile` einer Zeile per UPDATE ändern will / Then bricht SQLite mit „Übergaben sind unveränderbar“ ab.

## Was darf sich nicht ändern

- Ein Beleg geht höchstens einmal ans Steuerbüro; der geänderte kommt nicht noch einmal in den Stapel.
- Anleitung und Stapel für Belege ohne Teile bleiben Wort für Wort wie heute (bestehende Tests zu #108 bleiben grün).
- Archiv, `buchungen.sqlite` und `bewegungen.sqlite` werden nur gelesen.

## Definition of Done

Alle sechs Kriterien durch Tests mit erfundenen Belegen belegt, `tests/test_uebergaben.py` grün; eine lokale Nachlieferung mit erfundenem Beleg, dessen Teile sich nach der ersten Übergabe geändert haben, zeigt ihn in der Anleitung unter „geändert“ mit früheren und heutigen Teilen; ausgeliefert auf den Server, sodass der nächste echte Übergabe-Lauf die Teile festhält.

## Test Plan

- `tests/test_uebergaben.py`: AC-1 bis AC-6 mit erfundenen Belegen; der alte Speicher für AC-4/AC-5 wird im Test mit dem Schema vor dieser Änderung angelegt.
- Kurzer Lauf `tests/test_uebergaben.py` und `tests/test_cli.py -k uebergab`.
