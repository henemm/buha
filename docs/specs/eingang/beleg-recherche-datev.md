# Spec: Belegrecherche, Schritt 1c: DATEV-Belege ohne Zahlung als Kandidatenquelle

Issue: #176 (Teil von Epic #152, Folgeschritt 1c der Spec `docs/specs/eingang/beleg-recherche.md`). Workflow: `datev-kandidaten`. ADR: neu ADR-0030 „DATEV-Bestand als Kandidatenquelle der Recherche“ (baut auf ADR-0029 und ADR-0002 auf, berührt ADR-0008).

Regel-Nulllinie (Regeln vor Modell): Die festen Regeln laufen unverändert zuerst. `zuordnung.ordne_datev_zu` (#156) deckt Zahlungen, deren DATEV-Beleg eindeutig passt, schon ohne Modell. Nulllinie dieses Schritts: alle Zahlungen, die danach noch offen sind, bleiben ohne Hinweis auf einen DATEV-Beleg. Das Modell darf diese Nulllinie nur verbessern; die Sicherheit eines Funds bleibt `min(Einschätzung, Deckel)` wie in ADR-0029. Ein DATEV-Fund ist nur ein gespeicherter Vorschlag: nichts wird archiviert, zugeordnet, gedeckt oder angezeigt.

## Zweck

Ein großer Teil der Belege liegt bei DATEV (Bestandsordner `[erkennung] bestand`). Die Recherche aus #173 sieht bisher nur Postfach und Merkliste. Dieser Schritt nimmt die DATEV-Dateien auf, die noch zu keiner Zahlung gehören, als zusätzliche Kandidaten auf. Ein Fund dort heißt „Beleg liegt bei DATEV“. Er wird in `recherche` mit Quelle `datev` gespeichert; die spätere Bestätigung (Schritt #198) führt zu einem Eintrag wie in `datev_deckung` (#156), nie ins Archiv und nie in `zuordnung`. Danach wird die Messung (#175) mit DATEV-Paaren neu gefahren, bevor die Quelle im Betrieb zählt (Einschalten bleibt #178).

## Scope

- **Dateien (App-Code):** `src/belege/recherche.py` (alles hier), geschätzt rund 90 Zeilen (Einzelheiten unter „Umfang“). `cli.py` und `config.py` bleiben unberührt: Der Bestandsordner ist schon `k.bestand`, der Bericht zählt weiter nur Art und Zahl.
- **Tests und Doku:** `tests/test_recherche.py` (Ergänzung), `docs/adr/0030-datev-bestand-als-kandidatenquelle.md` (neu), `docs/adr/README.md`.
- **Unberührt:** `zuordnung.py`, `erkennung.py`, `dienst.py`, Web-App, Konnektor, `scripts/taeglicher-lauf.sh`, `eingang/gmail.py`.
- **Issue-Abgrenzung:** Die Messung am echten Bestand läuft nach der Umsetzung auf dem Server (`belege recherche --messen --ablage`); ihr Urteil in Worten kommt ins Issue, keine Zahlen aus dem echten Bestand. #176 wird erst geschlossen, wenn diese Messung vorliegt.

## Abhängigkeiten

| Gegenstand | Art | Nutzen |
|---|---|---|
| ADR-0029, Spec `beleg-recherche.md` | Entscheidung | Ablauf, Deckel, Tabelle `recherche`, Messverfahren und Schwellenregel; bleiben unverändert |
| ADR-0002, ADR-0008 | Entscheidung | DATEV-Bestand nur Lernmaterial; Archiv unveränderbar |
| `zuordnung.lies_bestand`-Muster (`rglob`, ohne Dateien mit Punkt, `lies`) | Code, Vorbild | Eigene Lesefunktion in `recherche.py` mit Dateipfad statt nur Prüfsumme; `zuordnung.py` wird nicht geändert |
| Tabellen `zuordnung`, `datev_deckung` | Daten, nur lesend | Welche Prüfsummen schon vergeben oder gedeckt sind |
| `manifest.lese_index` | Code, nur lesend | Prüfsummen, die schon im Archiv liegen (gehören nicht zum „eigenen“ DATEV-Rest) |
| `recherche.pruefe`, `_frage`, `kandidaten_hash`, `_miss`, `messen`, `bericht` | Code | Werden erweitert, nicht ersetzt |
| Issue #198 | Folgeschritt | Anzeige und Bestätigen; hier nicht enthalten |

## Nicht-Ziele

- Kein DATEV-Beleg kommt je ins Archiv, in `zuordnung`, `ohne_beleg`, Merkliste oder `datev_deckung`; der Bestandsordner wird nie geschrieben.
- Kein Anzeigen und kein Bestätigen (#198), kein Einschalten (`[recherche] aktiv` bleibt `false`, #178).
- Keine neue Konfiguration: Die Quelle ist an, wenn `[erkennung] bestand` gesetzt ist. Ist es leer, verhält sich alles wie bisher.
- Keine Texterkennung nur für diese Quelle: Was `lies` aus einer DATEV-Datei nicht liest, kommt nicht als Kandidat (siehe Risiken).
- Keine Änderung der Deckel-Startwerte, Schwellen oder der Schwellenregel; die Messung entscheidet in einem eigenen Schritt.

## Umsetzung und Ablauf

**Eigener Rest des DATEV-Bestands (`datev_bestand`):** Lesefunktion in `recherche.py`. Sie geht wie `zuordnung.lies_bestand` durch den Bestandsordner (rekursiv, Dateien ohne Punktnamen), bildet je Datei die Prüfsumme und lässt jede Datei aus, deren Prüfsumme in `zuordnung`, in `datev_deckung` oder im Archiv-Index steht oder die schon einmal vorkam. Nur für den Rest liest sie die Angaben (`lies`); unlesbare Dateien haben leere Angaben. Ergebnis: Liste aus Dateiname, Daten, Prüfsumme und Angaben. Fehlt der Ordner oder ist er nicht lesbar (`OSError`), zählt das als ein Fehler (nur die Art im Protokoll) und der Lauf geht ohne DATEV-Quelle weiter. Gelesen wird einmal je Lauf, nicht je Zahlung.

**Kandidaten je Zahlung:** `kandidaten(...)` erhält zusätzlich den eigenen Rest. Für jede Datei daraus rechnet es `pruefe(zahlung, angaben, gelernt, kurse)`. Sie wird Kandidat, wenn mindestens eine der Prüfungen `betrag_exakt`, `betrag_umgerechnet`, `nummer` oder `aussteller` zutrifft (Tagesabstand allein reicht nicht). Sortiert nach Deckel absteigend, höchstens `MAX_DATEV = 4` je Zahlung; sie werden **hinter** die Postfach- und Merklisten-Kandidaten gestellt (höchstens 12 wie bisher), eine Datei mit derselben Prüfsumme wie ein Postfach-Kandidat zählt nur dort. Die Kandidatennummern des Modells laufen über die gesamte Liste; Quelle `datev`. Die Menge geht wie bisher in `kandidaten_hash`; ohne DATEV-Kandidaten bleibt der Hash gleich, und bestehende Zeilen werden nicht neu gefragt.

**Modellaufruf und Zeile:** unverändert (`_frage`, ADR-0029). Für einen DATEV-Fund gilt zusätzlich: `quelle = "datev"`, `mail_id` und `teil_id` leer, die Prüfsumme der Datei, `naechster_schritt` setzt das Programm per Regel auf „Beleg liegt bei DATEV“ (die Antwort des Modells wird dafür überschrieben). Die Link-Regel gilt nur für Mails und greift hier nicht. Die Zahlung ohne Postfach-Kandidaten, aber mit DATEV-Kandidaten, geht jetzt zum Modell statt „nicht gefunden“ zu werden.

**Messung (`messen`, `bericht`):** Neue Gruppe „DATEV“ neben „Regel-Paare“ und „von Hand“.
- **P:** Zahlungen aus `datev_deckung` (nur erledigte Ausgaben in EUR, neueste zuerst, höchstens N wie bisher je Gruppe), wahre Prüfsumme ist die gedeckte DATEV-Datei. Die Zahlung wird recherchiert, als wäre sie nicht gedeckt: Für diese eine Zahlung zählt ihre Deckung nicht als „vergeben“, alle anderen schon. Namensbrücke ohne dieses Paar wie bisher.
- **G (Gegenprobe):** dieselbe Zahlung ohne die wahre Datei unter den Kandidaten; jeder Fund ist ein Fehlgriff. Das gilt für die ganze Kandidatenmenge, also auch für Postfach-Treffer, die dieselbe Datei sind (gleiche Prüfsumme).
- **Klarstellung (Prüfung 2026-12-27):** Auch die Gruppen „Regel-Paare“ und „von Hand“ sehen in der Messung die DATEV-Kandidaten, wie der Lauf im Betrieb; ihre Zahlen können sich gegenüber #175 verschieben.
- Die Funde gehen in dieselben Bänder, dieselbe Regel-Spalte und dieselbe Schwellenregel wie die übrigen Gruppen (Gesamtmenge P und G). Die Ausgabe nennt die Gruppe „DATEV“ mit richtig, falsch, nicht gefunden, Fehler und „wahrer Beleg unter Kandidaten“, nur Zahlen. Nichts wird geändert.

**Datenschutz im Ablauf:** DATEV-Dateien gehen wie Mailanhänge an Claude (Abo, ADR-0023), gekürzt auf 4000 Zeichen Text je Kandidat; sonst unverändert. Protokolle und Bericht nennen nur Art und Zahl, nie Dateiname, Pfad, Betrag oder Gegenpartei.

## Datenmodell

Keine neue Tabelle, keine neue Spalte. `recherche.quelle` bekommt den Wert `datev` (bisher `postfach`, `merkliste`, `archiv`). Für `datev` bleiben `mail_id` und `teil_id` leer; `sha256` ist die Prüfsumme der Bestandsdatei, `naechster_schritt` „Beleg liegt bei DATEV“. Die Tabelle bleibt nur einfügen.

## Fehlerfälle

Alle Fehlerfälle aus ADR-0029 gelten unverändert. Neu: Bestandsordner fehlt oder ist nicht lesbar: eine Fehlerzählung, Lauf und Messung gehen ohne DATEV-Quelle weiter, Exit-Code 0. Eine einzelne unlesbare DATEI ist kein Fehler: sie hat leere Angaben und wird kein Kandidat.

## Datenschutz und Sicherheit

- **Prompt-Injektion:** Dateitexte aus dem Bestand sind Daten, keine Anweisungen; Rechte des Modells, Deckel und Prüfung der Kandidatennummer wie in ADR-0029.
- **Unumkehrbarkeit:** Der Bestandsordner wird nur gelesen; Archiv, `zuordnung`, `datev_deckung`, `ohne_beleg`, Merkliste bleiben unverändert (nur `recherche` bekommt Zeilen).
- **Öffentliches Repository:** Tests, Doku und ADR nutzen nur erfundene Dateien und Daten. Messwerte aus dem echten Bestand bleiben auf dem Server.

## Acceptance Criteria

- **AC-1:** Given eine erfundene offene Zahlung („Musterhandel GmbH“, 119,00 EUR, Zweck „RE-2026-0042“), eine erfundene DATEV-Datei im Bestandsordner mit passender Rechnung, kein Postfach-Treffer und ein gemocktes `claude -p` mit Einschätzung 90 / When `belege recherche` läuft / Then steht in `recherche` genau eine Zeile `ausgang=fund`, `quelle=datev`, die Prüfsumme der Datei, `mail_id` und `teil_id` leer, `naechster_schritt` „Beleg liegt bei DATEV“ und `sicherheit=min(90, Deckel)`.
- **AC-2:** Given dieselbe Zahlung und eine DATEV-Datei, deren Rechnung 99,00 EUR ausweist, aber mit passender Rechnungsnummer / When die Recherche läuft / Then ist die Datei Kandidat, der Deckel höchstens 39 und die gespeicherte Sicherheit nie größer als 39, auch bei Modellwert 95.
- **AC-3:** Given DATEV-Dateien, deren Prüfsumme in `zuordnung` steht, in `datev_deckung` steht oder im Archiv-Index liegt / When die Kandidaten gesammelt werden / Then ist keine davon Kandidat, auch wenn Betrag und Name passen, und für sie wird `lies` nicht aufgerufen.
- **AC-4:** Given eine DATEV-Datei mit passendem Betrag und dieselbe Datei (gleiche Prüfsumme) als Mailanhang im Postfach / When die Kandidaten gesammelt werden / Then erscheint sie genau einmal, mit Quelle `postfach`.
- **AC-5:** Given sechs erfundene DATEV-Dateien, alle mit passendem Betrag, aber unterschiedlichem Deckel / When die Kandidaten gesammelt werden / Then sind höchstens vier davon Kandidaten, die mit dem höchsten Deckel, und sie stehen hinter allen Postfach-Kandidaten.
- **AC-6:** Given eine DATEV-Datei, bei der nur der Tagesabstand passt (kein Betrag, keine Nummer, kein Aussteller), und eine Datei, deren Angaben nicht lesbar sind / When die Kandidaten gesammelt werden / Then ist keine von beiden Kandidat.
- **AC-7:** Given eine Zahlung ohne Postfach-Kandidaten, aber mit einem DATEV-Kandidaten / When die Recherche läuft / Then wird das Modell gefragt (nicht „nicht gefunden“ ohne Aufruf); ohne DATEV-Kandidaten bleibt es bei „nicht gefunden“ mit dem bisherigen nächsten Schritt und ohne Aufruf.
- **AC-8:** Given eine Zahlung mit schon gespeicherter Zeile und unveränderter Kandidatenmenge inklusive DATEV / When die Recherche ein zweites Mal läuft / Then wird das Modell nicht erneut gefragt und keine zweite Zeile eingefügt; kommt eine neue DATEV-Datei als Kandidat hinzu, wird neu gefragt.
- **AC-9:** Given `[erkennung] bestand` ist nicht gesetzt oder der Ordner fehlt / When die Recherche läuft / Then entstehen dieselben Zeilen wie vor diesem Schritt, der Befehl endet mit Exit-Code 0 und das Protokoll nennt bei fehlendem Ordner nur die Art des Fehlers, nie den Pfad.
- **AC-10:** Given ein Lauf mit DATEV-Funden und `nicht_gefunden`-Zeilen / When danach Archiv, Merkliste, `zuordnung`, `datev_deckung`, `ohne_beleg`, `beleg_angaben` und der Bestandsordner (Dateien samt Prüfsummen) verglichen werden / Then sind alle byte-gleich unverändert; nur `recherche` hat neue Zeilen.
- **AC-11:** Given ein Lauf mit erfundenem Dateinamen „muster-rechnung-0042.pdf“ im Bestand und einem Fehlerfall / When Ausgabe und Protokoll geprüft werden / Then enthalten sie weder Dateiname noch Pfad, Betrag oder Gegenpartei, nur Art und Zahl.
- **AC-12:** Given zwei erfundene Zahlungen in `datev_deckung` mit ihren Dateien im Bestand und ein gemocktes Modell / When `belege recherche --messen` läuft / Then zählt die Ausgabe eine Gruppe „DATEV“ mit richtig, falsch, nicht gefunden, Fehler und „wahrer Beleg unter Kandidaten“; die Datei der geprüften Zahlung ist dabei Kandidat, obwohl ihre Deckung besteht, die Deckungen anderer Zahlungen schließen ihre Dateien weiter aus.
- **AC-13:** Given dieselbe Messung / When die Gegenprobe läuft / Then ist die wahre Datei unter den Kandidaten nicht enthalten, jeder Fund zählt als Fehlgriff, und ohne verbleibenden Kandidaten gibt es keinen Modellaufruf.
- **AC-14:** Given die Messung mit DATEV-Paaren / When Bänder, Regel-Spalte und Schwellen berechnet werden / Then fließen die DATEV-Funde in dieselben Bänder und dieselbe Schwellenregel wie die übrigen Gruppen, die Ausgabe enthält nur Zahlen und endet mit „Nichts geändert.“, und die Messung schreibt weder `recherche` noch eine andere Tabelle noch den Bestandsordner.
- **AC-15:** Given `docs/adr/0030-datev-bestand-als-kandidatenquelle.md` ist angelegt / When `docs/adr/README.md` geprüft wird / Then enthält die Tabelle die Zeile für ADR-0030 mit Verweis auf ADR-0029; die Dateien `zuordnung.py`, `cli.py`, `config.py` und `taeglicher-lauf.sh` sind unverändert.

## Test Plan

Ergänzung in `tests/test_recherche.py` mit `FakeClaude`, `claude_antwort`, `FakeGmail` und der Fixture `_kein_echtes_claude`; ein erfundener Bestandsordner im `tmp_path` mit erfundenen PDF- oder Textrechnungen (Muster aus den bestehenden Tests zu `lies_bestand`). Echter `claude` und echtes Gmail werden nie aufgerufen. Zuerst rot, dann grün. Abdeckung: AC-1 bis AC-11 im Lauf, AC-12 bis AC-14 in der Messung, AC-15 als Dateiprüfung im Review. Danach Lauf von `test_recherche`, `test_zuordnung`, `test_gmail`, `test_relevanz`, `test_cli` (nichts anderes darf sich ändern).

- Test 1: GIVEN Zahlung und passende DATEV-Datei, Modell 90 WHEN Recherche THEN Zeile `fund`, Quelle `datev`, `min(90, Deckel)`.
- Test 2: GIVEN Datei schon in `datev_deckung` WHEN Kandidaten THEN keine Kandidatin.
- Test 3: GIVEN sechs passende Dateien WHEN Kandidaten THEN höchstens vier, hinter dem Postfach.
- Test 4: GIVEN DATEV-Paar in `datev_deckung` WHEN Messung THEN Gruppe „DATEV“ mit der wahren Datei als Kandidat; Gegenprobe ohne sie.

## Umfang

Geschätzter App-Code:

| Stelle | Änderung | Zeilen |
|---|---|---|
| `recherche.py` `datev_bestand` | neu: Bestand lesen, Rest bilden, Angaben nur für den Rest | +28 |
| `recherche.py` `kandidaten`, `lauf` | DATEV-Kandidaten auswählen, Bestand einmal je Lauf lesen, Fehlerfall | +24 |
| `recherche.py` `_frage` | Quelle `datev`: Fund ohne Mail, Regel-Schritt | +8 |
| `recherche.py` `messen`, `_paare`-Ergänzung, `bericht` | Gruppe „DATEV“ (P und G), Deckung für die Messung freigeben | +30 |
| Summe | eine Datei, keine neuen Abhängigkeiten | rund 90 |

Funktionen bleiben unter 50 Zeilen (`messen` wächst wenig, DATEV-P kommt in eine eigene Hilfsfunktion). Dazu ohne Zählung: Tests, ADR-0030, README-Tabelle. Unter der Grenze von 250 Zeilen und 4–5 Dateien.

## Risiken

- **Rechenzeit:** `lies` auf allen noch nicht vergebenen Bestandsdateien je Lauf. Gelesen wird einmal je Lauf und nur der Rest ohne Zuordnung, Deckung und Archiv; ist das auf dem Server zu langsam, kommt ein Cache der Angaben (eigener Schritt, Messung der Dauer zuerst).
- **Unlesbare Scans:** Ohne Angaben kein Kandidat. Das senkt die Trefferzahl, verfälscht aber keinen Fund; die Messung zeigt es als „wahrer Beleg nicht unter Kandidaten“.
- **Kandidatenhash:** Zahlungen, für die jetzt DATEV-Kandidaten auftauchen, werden einmal neu gefragt; sonst ändert sich nichts.

## Definition of Done

AC-1 bis AC-15 belegt, betroffene Tests grün, ADR-0030 geschrieben, `[recherche] aktiv` bleibt `false`, keine Änderung an `zuordnung.py`, `cli.py`, `config.py`, `gmail.py` und `taeglicher-lauf.sh`, Messung auf dem Server gelaufen und ihr Urteil in Worten im Issue.

## Changelog

- 2026-12-27: Erste Fassung (Schritt 1c, #176).
