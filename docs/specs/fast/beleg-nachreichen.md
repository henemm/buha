# Fehlenden Beleg per Foto oder Datei nachreichen (#85)

Teil von Epic #36, baut auf #84 (Zahlungen ohne Beleg) und #99 auf. Gestaltung: Entwurf A, vom Betreiber am 23.12.2026 gewählt (ADR-0014, Issue-Kommentar mit Wortlaut).

## Ziel

In der Ansicht einer Zahlung ohne Beleg wählt der Betreiber eine Datei oder ein Foto. Nach „Beleg ablegen“ liegt die Datei Byte für Byte unverändert im Archiv und ist dieser Zahlung zugeordnet; die Zahlung verschwindet aus der Liste.

## Festlegungen

- **Weg:** `POST /api/zahlungen/{finom_id}/beleg`, Körper = die Datei roh, Dateiname im Kopf `X-Dateiname` (URL-kodiert, ohne Pfadanteile, höchstens 200 Zeichen). Herkunftsprüfung und Anmeldung wie bei den übrigen POST-Wegen (Middleware `schutz`).
- **Größe:** höchstens 20 MB (`client_max_size` der App auf 20 MB plus Rand); größer: 413 `{"fehler": "gross"}`. Leer: 400 `format`.
- **Arten:** angenommen nur, was `formate.erkenne` als `pdf`, `zugferd`, `e-rechnung-xml` oder `bild` erkennt und dessen Endung in `[eingang] endungen` steht; sonst 400 `{"fehler": "format"}`. Kein Mindestmaß für Bilder (Fotos sind gewollt).
- **Nur offene Zahlungen:** die Kennung muss in der aktuellen Liste „Zahlungen ohne Beleg“ stehen, sonst 404. Abnahme-Instanz (`nur_lesen`): 403 `nur-lesen`, nichts geschrieben.
- **Ablegen:** in der gemeinsamen Sperre (`daten/lauf.lock`, belegt: 409 `lauf`) über `eingang.kern.nimm_auf` mit `quelle = "nachgereicht"`, `quell_info = {"finom_id": …}`, Eintrag in den lokalen Index. Liegt dieselbe Datei schon im Archiv, wird nichts neu geschrieben (gilt als Erfolg). Archiv nicht erreichbar: 503 `archiv`. Nachtrag #113 (F001): Archiviert wird nur als Schritt `ablegen` in der Schreib-Transaktion von `Speicher.nachreichen`, also erst nach gesicherter Zuordnung; scheitert das Archiv, wird die Zuordnung zurückgerollt. Nachtrag #113 (F004): Liegt dieselbe Datei schon aus dem Postfach im Archiv, bleibt ihre Herkunft „Postfach“, die Zuordnung gilt trotzdem.
- **Zuordnen:** neue Methode `zuordnung.Speicher.nachreichen(finom_id, sha256, betrag, jetzt)`: fügt in derselben Transaktion eine Zeile in `zuordnung` mit `regel = "nachgereicht"` ein, nur wenn die Zahlung weder zugeordnet noch „Kein Beleg nötig“ ist und die Datei noch keiner anderen Zahlung gehört; sonst False → 409 `{"fehler": "vergeben"}`. Gehört die Datei schon einer anderen Zahlung, wird vor dem Archivieren abgewiesen. Bestehende Zeilen werden nie geändert.
- **Oberfläche (Entwurf A):** Kasten „Beleg nachreichen“ über „Kein Beleg nötig?“, ersetzt den Hinweis `zahlung.hinweis`. Ablagefeld (Ziehen und Ablegen oder „Datei auswählen“, `accept` mit PDF, Bildern und XML). Nach der Wahl: Name, Art und Größe, „Andere Datei“, Knopf „Beleg ablegen“, Warnhinweis. Erfolg: Zahlung verschwindet, nächste ist gewählt, Leiste „Beleg abgelegt: {Name}“ ohne „Rückgängig“. Fehler stehen als Satz im Kasten, die Datei bleibt gewählt. Wechsel der Zahlung leert die Wahl.
- **Texte (wörtlich, `texte_de.py`):** „Beleg nachreichen“, „Datei hierher ziehen“, „PDF, Foto oder E-Rechnung“, „Datei auswählen“, „Der Beleg kommt unverändert ins Archiv und gehört dann zu dieser Zahlung.“, „Andere Datei“, „Beleg ablegen“, „Abgelegte Belege bleiben für immer im Archiv. Prüfe, ob es die richtige Datei ist.“, „Beleg abgelegt: {name}“, „Diese Datei passt nicht. Erlaubt sind PDF, Fotos und E-Rechnungen.“, „Die Datei ist größer als 20 MB.“, „Diese Datei gehört schon zu einer anderen Zahlung.“, Herkunft „In BuHa nachgereicht“.
- Keine echten Belegdaten in Code, Tests, Doku oder Issues; Tests nur mit erfundenen Dateien und lokalem Archiv.

## Acceptance Criteria

- **AC-1:** Ein POST mit einem erfundenen PDF zu einer offenen Zahlung legt die Datei unverändert (gleiche SHA-256) im lokalen Archiv ab, mit Metadaten `quelle = "nachgereicht"` und der Zahlungskennung, und ergänzt den Index.
- **AC-2:** Nach dem POST steht in `zuordnung` genau eine Zeile (Zahlung, SHA-256, Betrag in Cent, Regel `nachgereicht`), und `/api/aufgaben` führt die Zahlung nicht mehr unter `zahlungen`.
- **AC-3:** Eine Datei, die keiner erlaubten Art entspricht (z. B. Text, ZIP, leere Datei), wird mit 400 `format` abgewiesen; Archiv und Datenbank bleiben unverändert.
- **AC-4:** Eine Datei über 20 MB wird mit 413 `gross` abgewiesen; nichts geschrieben.
- **AC-5:** Unbekannte oder nicht mehr offene Zahlung: 404; Abnahme-Instanz: 403 `nur-lesen`; gehaltene Sperre: 409 `lauf`; in allen drei Fällen nichts geschrieben.
- **AC-6:** Gehört dieselbe Datei schon einer anderen Zahlung, kommt 409 `vergeben`; keine neue Zeile in `zuordnung`.
- **AC-7:** Ein POST ohne passende Herkunft (fremder `Origin`) oder ohne Anmeldung wird abgewiesen, wie bei den anderen POST-Wegen.
- **AC-8:** In der Web-App (Desktop-Breite) zeigt die gewählte Zahlung den Kasten „Beleg nachreichen“ mit Ablagefeld; nach Wahl einer Datei stehen Name, Art und Größe und der Knopf „Beleg ablegen“ da; nach Klick verschwindet die Zahlung aus der Liste, die Leiste zeigt „Beleg abgelegt: {Name}“, und die Datei liegt im Archiv.
- **AC-9:** Weist der Dienst ab (z. B. falsche Art), steht der passende Satz im Kasten, die Zahlung bleibt gewählt und die Datei gewählt; „Andere Datei“ öffnet erneut die Auswahl; Wechsel zu einer anderen Zahlung leert die Wahl.
- **AC-10:** Der Beleg erscheint danach in „Belege“ mit Herkunft „In BuHa nachgereicht“.

## Scope

App-Code: `src/belege/dienst.py` (neuer Weg, Größe), `src/belege/zuordnung.py` (`nachreichen`), `src/belege/texte_de.py` (Texte), `src/belege/web/index.html`, `src/belege/web/app.js`, `src/belege/web/app.css`. Etwa 200 Zeilen, sechs Dateien (davon drei kleine: Texte, Markup, Stil); eine Teilung ergäbe keinen nutzbaren Zwischenstand. Keine neuen Abhängigkeiten, keine neuen Berechtigungen, keine neuen Tabellen (nur neue Zeilen in `zuordnung` mit neuer Regel). Nicht dabei: Hochladen ohne Zahlung, Lösen einer Zuordnung, Claude-Werkzeug zum Nachreichen.

## Definition of Done

Alle AC erfüllt, alle Tests grün, Durchlauf in der Web-App mit Bildschirmfotos (hell), README und Verfahrensdokumentation (neuer Eingangsweg) aktualisiert, ausgeliefert nach `docs/betrieb.md`, Stand im Issue.

## Test Plan

Rot zuerst: Dienst-Tests in `tests/test_dienst.py` (AC-1 bis AC-7, lokales Archiv in `tmp_path`), Speicher-Test in `tests/test_zuordnung.py` (`nachreichen`, AC-2/AC-6), Oberflächen-Test mit Playwright in `tests/test_oberflaeche.py` (AC-8 bis AC-10, `set_input_files` mit erfundenem PDF). Dann umsetzen bis grün, danach `.venv/bin/pytest` komplett.
