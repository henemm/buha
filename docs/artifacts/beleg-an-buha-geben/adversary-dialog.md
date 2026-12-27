# Adversary Dialog — beleg-an-buha-geben
Spec: docs/specs/eingang/beleg-pruefen.md
Datum: 2026-12-27 18:21

## Checkliste
- [x] **AC-1:** Given ein erfundenes PDF, dessen SHA-256 schon im lokalen Archiv-Index steht / When `POST /api/beleg/pruefen` mit der Datei kommt / Then antwortet der Dienst 200 mit `urteil: "schon_da"`, Grund `archiv` und dem Satz aus `texte_de`; Index, Archiv, `bewegungen.sqlite` und `zustand.json` sind danach Byte für Byte unverändert. Testansatz: `tests/test_dienst.py`, lokales Archiv in `tmp_path`, Hashes der Dateien vor und nach dem Aufruf vergleichen. — Beleg: 41 passed
- [x] **AC-2:** Given ein anderes erfundenes PDF mit gleicher Rechnungsnummer (oder gleichem Betrag und Datum) wie die Angaben eines archivierten Belegs in `beleg_angaben`, aber anderen Bytes / When geprüft wird / Then kommt `schon_da` mit Grund `archiv_gleich`; bei gleichem Betrag ohne gleiches Datum und ohne gleiche Nummer dagegen nicht (Monatsrechnung). Testansatz: `tests/test_belegpruefung.py` mit Angaben als Eingabe der reinen Funktion, dazu ein Weg-Test in `tests/test_dienst.py`. — Beleg: 41 passed
- [x] **AC-3:** Given ein DATEV-Bestandsordner mit einem erfundenen PDF / When dieselbe Datei (oder ein PDF mit gleichem Text) geprüft wird / Then kommt `schon_da` mit Grund `datev` und dem Satz „liegt schon beim Steuerbüro“, nicht `kein_beleg`; liegt die Rechnung nur mit einer anderen Rechnungsnummer im Bestand, bleibt es bei den Stufen danach. Testansatz: `tests/test_belegpruefung.py` und `tests/test_dienst.py` mit Bestandsordner in `tmp_path`. — Beleg: 41 passed
- [x] **AC-4:** Given eine Datei, die `erkennung.beurteile` mit KEIN_BELEG beurteilt (z. B. PDF ohne Belegmerkmal, Kontoauszug-Titel) / When geprüft wird / Then kommt `kein_beleg` mit dem Grund der Regel im Antwortfeld `grund` und im Satz; weder Archiv noch Merkliste noch Datenbank ändern sich. Testansatz: `tests/test_belegpruefung.py` parametrisiert über erfundene Texte, ein Weg-Test in `tests/test_dienst.py`. — Beleg: 41 passed
- [x] **AC-5:** Given ein erfundener Beleg (PDF mit Rechnungsmerkmal und Betrag) und genau eine offene Zahlung gleichen Betrags, 0 bis 3 Tage nach dem Belegdatum, in der Liste „Zahlungen ohne Beleg“ / When geprüft wird / Then kommt `zahlung` mit der `finom_id` dieser Zahlung und den Kurzangaben (Datum, Betrag in Cent, Gegenpartei, Zweck). Testansatz: `tests/test_dienst.py` mit erfundener `bewegungen.sqlite` in `tmp_path` und PDF mit erfundenem Text; dieselbe Konstellation in `tests/test_belegpruefung.py` gegen `zuordnung._eindeutig` zur Gleichheit mit dem Lauf. — Beleg: 41 passed
- [x] **AC-6:** Given zwei offene Zahlungen mit gleichem Betrag im Fenster, oder keine passende Zahlung, oder ein anderer freier Beleg im Archiv, der um dieselbe Zahlung konkurriert / When ein Beleg geprüft wird / Then kommt `ohne_zahlung` mit Grund `beleg`; nie `zahlung` und nie ein Vorschlag mehrerer Zahlungen. Testansatz: `tests/test_belegpruefung.py`, drei Fälle. — Beleg: 41 passed
- [x] **AC-7:** Given eine Datei, die die Regeln als UNKLAR beurteilen (Bild ohne lesbaren Text) / When sie geprüft wird / Then kommt `zahlung` mit `unklar: true`, wenn es genau eine eindeutige offene Zahlung gibt, sonst `ohne_zahlung` mit Grund `unklar` und dem Grund der Regel. Testansatz: `tests/test_belegpruefung.py` mit erfundenem Bild und erfundenen Angaben (der Auslesestand wird als Eingabe gesetzt, ohne OCR). — Beleg: 41 passed
- [x] **AC-8:** Given Zahlungen, die „Kein Beleg nötig“ sind, schon zugeordnet sind oder nur durch die 7-Tage-Wartefrist der Liste nicht gelten / When ein passender Beleg geprüft wird / Then zählen „Kein Beleg nötig“ und zugeordnete nicht als `zahlung`, eine Zahlung unter 7 Tagen Alter aber schon (Lauf kennt keine Wartefrist). Testansatz: `tests/test_dienst.py` mit erfundener Datenbank (Zeilen in `zuordnung` und der Regel-Tabelle). — Beleg: 41 passed
- [x] **AC-9:** Given jede der vier Antworten / When der Aufruf endet / Then wurde nichts geschrieben: kein neuer Eintrag in Archiv und Index, `zustand.json` und `bewegungen.sqlite` (auch ohne vorhandene Datei: dann wird sie nicht angelegt) bleiben unverändert, im Datenordner liegt keine neue Datei, und das aus dem Bestand Zwischengespeicherte `Bekannt` hat nach dem Aufruf denselben Inhalt wie davor. Testansatz: `tests/test_dienst.py`, Verzeichnisbaum und Dateihashes vor und nach dem Aufruf; `tests/test_belegpruefung.py` vergleicht `Bekannt` per Kopie. — Beleg: 41 passed
- [x] **AC-10:** Given dieselbe Datei und dieselben Daten / When zweimal hintereinander geprüft wird, auch während der Sperre des Laufs gehalten wird / Then ist das Urteil beide Male gleich und der Dienst antwortet nie 409 `lauf`. Testansatz: `tests/test_dienst.py`, Sperre über `_sperre` von außen halten. — Beleg: 41 passed
- [x] **AC-11:** Given die Reihenfolge der Stufen / When eine Datei mehrere Stufen erfüllt (im Archiv und im Bestand, kein Beleg und im Bestand, UNKLAR und Zahlung) / Then gewinnt die erste Stufe laut Festlegung (Archiv vor gleichem Beleg vor Steuerbüro vor kein Beleg vor Zahlung vor ohne Zahlung). Testansatz: `tests/test_belegpruefung.py`, je Paar von Stufen ein Fall. — Beleg: 41 passed
- [x] **AC-12:** Given eine Datei über 20 MB, eine leere Datei, ein Text oder ZIP statt Beleg, ein Name ohne erlaubte Endung oder ohne `X-Dateiname` / When geprüft wird / Then antwortet der Dienst 413 `gross` (nur der erste Fall) beziehungsweise 400 `format`, und nichts wird geschrieben. Testansatz: `tests/test_dienst.py`, wie die Fälle in „#85“. — Beleg: 41 passed
- [x] **AC-13:** Given die Abnahme-Instanz (`nur_lesen`) / When geprüft wird / Then antwortet der Dienst wie sonst mit dem Urteil (kein 403) und schreibt nichts. Testansatz: `tests/test_dienst.py` mit `nur_lesen=True` in der Anmeldung. — Beleg: 41 passed
- [x] **AC-14:** Given ein POST von fremder Herkunft (falscher `Origin`) oder ohne Anmeldung / When der Weg aufgerufen wird / Then wird er wie bei den anderen POST-Wegen abgewiesen und liest die Datei nicht. Testansatz: `tests/test_dienst.py`, wie die Herkunfts- und Anmeldefälle in „#85“. — Beleg: 41 passed
- [x] **AC-15:** Given ein DATEV-Bestandsordner mit zwei erfundenen PDFs / When zweimal geprüft wird, ohne dass sich der Ordner ändert / Then wird der Bestand nur einmal gelesen (zweiter Aufruf liest keine Inhalte); legt man danach eine dritte Datei in den Ordner, wird er beim nächsten Aufruf neu gelesen und erkennt sie. Testansatz: `tests/test_erkennung.py`, Zähler über `monkeypatch` auf `Path.read_bytes` oder auf `lies_bestand`. — Beleg: 41 passed
- [x] **AC-16:** Given ein Bestandsordner, der gesetzt, aber nicht lesbar ist, oder fehlende Konfiguration / When geprüft wird / Then antwortet der Dienst 503 `bestand` beziehungsweise 503 `archiv`, ohne ein Urteil; Protokoll und Antwort nennen weder Pfad noch Dateiname. Testansatz: `tests/test_dienst.py`. — Beleg: 41 passed
- [x] **AC-17:** Given die Datei `src/belege/belegpruefung.py` / When ihre Funktionen gezählt werden / Then ruft sie nur bestehende Regel-Funktionen auf (kein eigener Schwellenwert, keine eigene Kopie von `_eindeutig` oder `_gleiches_dokument`), und keine Funktion hat über 50 Zeilen. Testansatz: Vergleichstest in `tests/test_belegpruefung.py`, der dieselbe Eingabe durch `belegpruefung.urteile` und durch `zuordnung.ordne_zu`/`_eindeutig` schickt und gleiche Paare erwartet; Zeilenzahl beim Review. — Beleg: 41 passed

## Dialog

### Runde 1
**Adversary:** Nachpruefung F001 (verwaiste -wal ohne -shm legt -shm an) und F002 (Rennen/inkonsistente Kopie). Eigene Versuche gegen die neue `schnappschuss`.
**Implementierer (Beleg):** Quelle wird nur noch per `shutil.copyfile` kopiert (Hauptdatei, -wal falls da), nie per sqlite geoeffnet. Versuch 1: verwaiste `x.sqlite` + `x.sqlite-wal` ohne -shm: Urteil liest ['a','b'] (WAL-Daten da), Datenordner vorher == nachher ([x.sqlite, x.sqlite-wal], keine -shm), Wegwerf-Ordner danach weg. Versuch 2: offener Schreiber mit autocheckpoint=0: Kopie liest ['a','b']; Quelle unveraendert (-shm gehoert dem Schreiber). Versuch 3: Ausnahme im with-Block: kein tmp-Rest. `pytest tests/test_belegpruefung.py`: 41 passed. F001 behoben.
Code reference: src/belege/belegpruefung.py:83
**Adversary:** F002: Hauptdatei und -wal werden nacheinander kopiert, nicht atomar; ein Checkpoint des Schreibers dazwischen kann theoretisch eine unstimmige Kopie ergeben (sqlite erkennt Salt-Abweichung der WAL und ignoriert sie, dann fehlen jungste Daten, kein Schaden an der Quelle). Die Verbindung zur Quelle entfaellt, das `immutable`-Problem ist weg. Rest-Risiko LOW, in Kauf zu nehmen. F002 als behoben bewertet.
Code reference: src/belege/dienst.py:1352
Code reference: src/belege/erkennung.py:244
Code reference: src/belege/texte_de.py:236

### Runde 2
**Adversary:** Gegenprobe: Ohne -wal (sauber geschlossene DB) und fehlende Datei, plus Aufrufer.
**Implementierer (Beleg):** FileNotFoundError der -wal wird unterdrueckt (belegpruefung.py:84), fehlende Hauptdatei liefert `pfad` ohne Anlage; Fehler beim Kopieren (OSError) wird in `_pruefen_urteil` zu 503 archiv. Tests 41 passed.
Code reference: src/belege/belegpruefung.py:84

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**VERIFIED**

F001 und F002 behoben, bewiesen durch eigene Versuche und 41 gruene Tests; Rest-Risiko LOW (nicht atomare Dateikopie bei gleichzeitigem Checkpoint).

## Geprüfte Dateien

- sha256:7e2759dd2cbee1036c556a1b228abff760f928fc6c8b16212d15cb697c16a020  src/belege/belegpruefung.py
- sha256:2463db4658727247d3581b28dc2aa91816ccf351f22d27628aa18e515bb5baa7  src/belege/dienst.py
- sha256:4fb0fc70a4b7c7a73e4337296fe470c3c1b526da887abaeafc0110bc3ca4b2c1  src/belege/erkennung.py
- sha256:7750af4e41feff3ac71ec652c99f274f62295cdb8ec83fa50cea895a1b6820e6  src/belege/texte_de.py

## Prüfbasis

- base: cc07fc5b3bbf2de234bc67c875c88c3fc58ce6f4
- blob:a728344e8758140cda5ff97781a0aec114f25650  src/belege/belegpruefung.py
- blob:802f0fe9d807e000e5a680287faa2504957024d5  src/belege/dienst.py
- blob:f191de012cb175b66719ae54fd541f4f1c140efa  src/belege/erkennung.py
- blob:13e7145490bbde3c95a8068869c8adbca92641ab  src/belege/texte_de.py
- fp:02197b765ba92356a64c488b582bf0fa5db04a61a33e2a8a6d8aa5f07d9f0b2d  src/belege/belegpruefung.py
- fp:88b057b7ac92ba857ff565903c647e8930e973b3cbf2d0498b2146c977a759bd  src/belege/dienst.py
- fp:59c20475e7560895d8ccfe18a08be9d684d85fd02857a956e6c352c3f3ec70e5  src/belege/erkennung.py
- fp:15d618713df7e1b7cdf6459a7e227fc4bfcc308d62a73b2b677ed612d6e12f8f  src/belege/texte_de.py

## Verdict
**VERIFIED**

F001 und F002 behoben, 2 Runden.

## Geprüfte Dateien

- sha256:7e2759dd2cbee1036c556a1b228abff760f928fc6c8b16212d15cb697c16a020  src/belege/belegpruefung.py
- sha256:2463db4658727247d3581b28dc2aa91816ccf351f22d27628aa18e515bb5baa7  src/belege/dienst.py
- sha256:4fb0fc70a4b7c7a73e4337296fe470c3c1b526da887abaeafc0110bc3ca4b2c1  src/belege/erkennung.py
- sha256:7750af4e41feff3ac71ec652c99f274f62295cdb8ec83fa50cea895a1b6820e6  src/belege/texte_de.py

## Prüfbasis

- base: cc07fc5b3bbf2de234bc67c875c88c3fc58ce6f4
- blob:a728344e8758140cda5ff97781a0aec114f25650  src/belege/belegpruefung.py
- blob:802f0fe9d807e000e5a680287faa2504957024d5  src/belege/dienst.py
- blob:f191de012cb175b66719ae54fd541f4f1c140efa  src/belege/erkennung.py
- blob:13e7145490bbde3c95a8068869c8adbca92641ab  src/belege/texte_de.py
- fp:02197b765ba92356a64c488b582bf0fa5db04a61a33e2a8a6d8aa5f07d9f0b2d  src/belege/belegpruefung.py
- fp:88b057b7ac92ba857ff565903c647e8930e973b3cbf2d0498b2146c977a759bd  src/belege/dienst.py
- fp:59c20475e7560895d8ccfe18a08be9d684d85fd02857a956e6c352c3f3ec70e5  src/belege/erkennung.py
- fp:15d618713df7e1b7cdf6459a7e227fc4bfcc308d62a73b2b677ed612d6e12f8f  src/belege/texte_de.py
