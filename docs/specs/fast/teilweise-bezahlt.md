# Mini-Spec: BuHa zeigt „teilweise bezahlt“ mit Restbetrag

Issue: #5 (Teil von #13). Workflow: `teilweise-bezahlt`, Fast Track. Nur Regeln, kein Modell: Summen aus der Tabelle `zuordnung`.

## Problem und Ziel

Raten auf eine Rechnung werden seit #140 mit Regel `teil` zugeordnet, BuHa zeigt aber nicht, dass ein Beleg erst teilweise bezahlt ist und wie viel noch fehlt. Danach zeigt die Belege-Ansicht bei solchen Belegen eine rote Marke „teilweise bezahlt“ (Liste und Kopf des Belegs) und im Detail Rechnungsbetrag, jede Zahlung mit Datum und Betrag und rot „Noch offen“. Ist alles bezahlt, verschwinden Marke und Angaben.

## Grundlage

- Betreiber-Entscheidung 24.12.2026 (Issue #5): **Entwurf A** (rote Marke in Liste und Kopf; Detail mit Rechnungsbetrag, Zahlungen, rot „Noch offen“). Verworfen: Alternative B (Marke „Rest …“ mit Fortschrittsbalken). Entwurf: `docs/artifacts/teilweise-bezahlt/entwurf.html`.
- Daten: Tabelle `zuordnung` (Zeile je Zahlung und Beleg, `betrag` in Cent, Regel `teil`, #140), `beleg_angaben` (Brutto des Belegs), `transaktion` (Zahltag). Kein Schemawechsel.
- Die Prüfansicht (#3) bleibt unberührt. Nicht dabei: Fremdwährung, Gutschriften, Ändern oder Lösen von Zuordnungen, Quartalspaket.

## Scope

App-Code rund 90 Zeilen in fünf Dateien:

| Datei | Änderung |
|---|---|
| `src/belege/zuordnung.py` | neu `lies_teilzahlungen(pfad)` (nur lesend) |
| `src/belege/dienst.py` | `GET /api/belege` ergänzt je betroffenem Beleg das Feld `teilzahlung` |
| `src/belege/web/app.js` | Marke in der Zeile, Zahlungsblock im Detail |
| `src/belege/web/app.css` | Klassen `m-warn` (Marke) und `rest` (Zeile „Noch offen“) aus dem Entwurf |
| `src/belege/web/index.html`, `src/belege/texte_de.py` | Zahlungsblock, neue Wortlaute |

Tests (zählen nicht): `tests/test_zuordnung.py`, `tests/test_dienst.py`, `tests/test_oberflaeche.py`.

## Festlegungen

**`lies_teilzahlungen(pfad)`.** Öffnet die Datenbank nur lesend (`mode=ro`, wie `lies_offene_zahlungen`); fehlt Datei oder eine der Tabellen `zuordnung`, `beleg_angaben`, `transaktion`, ist das Ergebnis leer, nichts wird angelegt. Ergebnis je sha256: Rechnungsbetrag in Cent, Zahlungen als Liste (`datum` = erste 10 Zeichen von `transaktion.datum`, `betrag` in Cent) nach Datum, dann finom_id. Ein Beleg zählt nur, wenn alle seine Zeilen die Regel `teil` tragen (wie `Speicher.teilbetraege`), sein Brutto aus `beleg_angaben` (Programmstand wie in `lese`) bekannt und positiv ist und die Summe der Zahlungen kleiner ist als der Rechnungsbetrag. Gleich oder größer: kein Eintrag.

**`GET /api/belege`.** Je Beleg, der in `lies_teilzahlungen` steht, das zusätzliche Feld `teilzahlung`: `{"rechnungsbetrag": Cent, "zahlungen": [{"datum": "JJJJ-MM-TT", "betrag": Cent}], "offen": Cent}`; `offen` = Rechnungsbetrag − Summe. Alle anderen Belege haben das Feld nicht. Ist `bewegungen.sqlite` nicht lesbar (`sqlite3.Error`, `OSError`), fehlt das Feld überall; die Liste kommt trotzdem. Die Datenbank wird bei jedem Abruf gelesen, nichts bleibt im Speicher.

**Oberfläche (Entwurf A).** Zeile: hinter dem Datum die Marke „teilweise bezahlt“ (rot, Klasse `marke m-warn`), bei E-Rechnungen vor der Marke „E-Rechnung“. Detail: unter „Original öffnen“ ein Block mit Überschrift „Zahlung“ samt derselben Marke, darunter „Rechnungsbetrag“, je Zahlung „Zahlung vom TT.MM.JJJJ“ mit Betrag, zuletzt rot und fett „Noch offen“. Beträge deutsch mit Komma und „€“ („480,00 €“). Ohne `teilzahlung` sind Marke und Block verborgen. Alles als Text, nie als HTML.

| Schlüssel | Wortlaut |
|---|---|
| `belege.marke.teilweise` | teilweise bezahlt |
| `beleg.zahlung` | Zahlung |
| `beleg.rechnungsbetrag` | Rechnungsbetrag |
| `beleg.zahlung.vom` | Zahlung vom {datum} |
| `beleg.offen` | Noch offen |

## Acceptance Criteria

- **AC-1:** Given erfundene Rechnung R-1001 (480,00 €) und zwei Zahlungen vom 12.11. (200,00 €) und 03.12.2026 (100,00 €) mit Regel `teil` / When `lies_teilzahlungen` läuft / Then liefert es für den Beleg Rechnungsbetrag 48000, die beiden Zahlungen nach Datum und die Summe 30000.
- **AC-2:** Given ein Beleg, dessen Zahlungen den Rechnungsbetrag erreichen, ein 1:1 zugeordneter Beleg (Regel `nummer`), ein Beleg ohne Zuordnung, einer mit gemischten Regeln / When `lies_teilzahlungen` läuft / Then kommt keiner davon im Ergebnis vor; fehlt die Datenbank oder eine Tabelle, ist das Ergebnis leer und es wird nichts angelegt.
- **AC-3:** Given AC-1 / When `GET /api/belege` (angemeldet) läuft / Then trägt R-1001 `teilzahlung` mit rechnungsbetrag 48000, zwei Zahlungen und offen 18000; alle anderen Belege haben das Feld nicht.
- **AC-4:** Given eine unlesbare Datenbank / When `GET /api/belege` läuft / Then antwortet er 200 mit der Liste ohne `teilzahlung`.
- **AC-5:** Given AC-3 / When die Belege-Ansicht im Browser (Desktop, hell) geöffnet wird / Then zeigt die Zeile von R-1001 die Marke „teilweise bezahlt“, das Detail Rechnungsbetrag „480,00 €“, „Zahlung vom 12.11.2026“ „200,00 €“, „Zahlung vom 03.12.2026“ „100,00 €“ und „Noch offen“ „180,00 €“; andere Belege zeigen weder Marke noch Block.
- **AC-6:** Given R-1001 und eine weitere Zahlung über 180,00 € (Summe = Rechnungsbetrag) / When die Ansicht neu geladen wird / Then sind Marke und Block weg.

## Test Plan

- Unit (`tests/test_zuordnung.py`): `lies_teilzahlungen` für AC-1 und AC-2 (erfundene Daten, `tmp_path`-Datenbank, Datenbank fehlt, Tabelle fehlt, gemischte Regeln, Summe = Betrag).
- Dienst (`tests/test_dienst.py`): `GET /api/belege` für AC-3 und AC-4, einschließlich angemeldet/abgemeldet.
- Oberfläche (`tests/test_oberflaeche.py`, Playwright, Desktop, hell): AC-5 und AC-6 mit erfundenen Belegen im lokalen Archiv.
- Alle Tests zuerst rot (TDD), dann grün; danach Lauf der gesamten Suite und App im Simulator-Ersatz: Dienst lokal starten (`BUHA_MAIL_DATEI`, `BUHA_DATEN`) und den Ablauf als Nutzer durchspielen.

## Definition of Done

- Alle Acceptance Criteria durch Tests belegt, `.venv/bin/pytest` grün, Ablauf im lokal gestarteten Dienst (Desktop-Breite, hell und dunkel) durchgespielt.
- Doku: `docs/architektur.md` (Belege-Ansicht, Feld `teilzahlung`) und `docs/specs/fast/webapp-belege-ansehen.md` (Feldliste) aktualisiert; Issue #5 mit Beleg kommentiert.
- Nebenwirkungen: keine neue Berechtigung, keine neue Abhängigkeit, kein Schemawechsel; Datenbank wird nur gelesen.
