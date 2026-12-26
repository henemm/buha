# Mini-Spec: Beleg mit einem Klick einer Zahlung zuordnen (#167, Schritt 1)

Teil von Epic #152. Schritt 1 von 3 (Aufteilung 26.12.2026): Schritt 2 Suche (#170), Schritt 3 Umkehrung beim offenen Anhang (#171). Gestaltung: Entwurf A, vom PO am 26.12.2026 gewählt (Issue-Kommentar „Auswahl des PO“, ADR-0024). Baut auf #85 (Beleg nachreichen) und ADR-0022 (Mail ohne Anhang als Fund, `teil_id` „mail“).

## Ziel

In der Ansicht einer Zahlung ohne Beleg zeigt BuHa bis zu drei passende Belege aus dem, was schon im System liegt: offene Anhänge, offene Mails ohne Anhang und archivierte Belege, die noch keiner Zahlung gehören. Ein Klick auf „Zuordnen“ ordnet den Beleg der Zahlung zu; ein offener Anhang oder eine Mail kommt dabei unverändert ins Archiv. Die Zahlung verschwindet aus der Liste.

## Festlegungen

- **Angaben offener Anhänge (täglicher Lauf):** `vorlage.aktualisiere` bekommt `regeln`; beim Merken eines Funds (auch bei jedem Wiederfinden, solange der Eintrag noch keine trägt) speichert der Eintrag `angaben = {betrag (Cent, Brutto, nur EUR), datum, aussteller, nummer}` aus `auslesen.lies(fund.daten, fund.dateiname, regeln)`. Scheitert das Auslesen, bleibt `angaben` weg (kein Abbruch des Laufs). Damit bekommen auch schon offene Einträge ihre Angaben beim nächsten Lauf, ohne eigenen Nachholschritt.
- **Vorschlagsregel (`zuordnung.vorschlaege(zahlung, kandidaten, gelernt)`, feste Regeln, kein Modell):** Merkmale je Kandidat: `betrag` (EUR-Betrag exakt gleich dem Betrag der Zahlung), `nummer` (normierte Rechnungsnummer steht im Verwendungszweck, wie `_nennt_nummer`), `name` (Aussteller, sonst Absendername des Anhangs, steht in Gegenpartei oder Zweck, wie `_nennt_name`, oder gelernt nach #72). Kandidat nur mit `betrag` oder `nummer`, oder mit `name`, wenn der Zahltag höchstens `VOR_WEIT` Tage vor und `NACH` Tage nach dem Belegdatum liegt (Belegdatum aus den Angaben, sonst Eingangsdatum). Reihenfolge: Punkte (nummer 4, betrag 2, name 1) absteigend, dann Abstand in Tagen aufsteigend, dann Prüfsumme. Höchstens 3.
- **Kandidaten:** offene Einträge der Merkliste (Quelle `anhang`, bei `teil_id == "mail"` Quelle `mail`) und Einträge des Index, die weder in `zuordnung` noch in `datev_deckung` stehen und Angaben im Zwischenstand `beleg_angaben` haben (Quelle `beleg`). Weggelassene Anhänge nie.
- **`/api/aufgaben`:** jede Zahlung in `zahlungen` trägt `vorschlaege: [{sha256, quelle, titel, betreff, dateiname, datum, betrag, gruende, tage}]` (`titel`: Aussteller, sonst Absender; `gruende` ⊆ {betrag, nummer, name}; `tage` = Zahltag − Belegdatum). Keine Mail-Kennungen, keine Pfade.
- **Zuordnen:** `POST /api/zahlungen/{finom_id}/zuordnen`, Körper `{"sha256": "<64 hex>"}`. Zahlung nicht offen 404; falsche Kennung 400; Abnahme-Instanz 403 `nur-lesen`; Herkunftsprüfung und Anmeldung wie bei den übrigen POST-Wegen. In der gemeinsamen Sperre (belegt 409 `lauf`):
  - offener Merklisten-Eintrag: `Speicher.nachreichen(f, h, betrag, jetzt, regel="manuell", ablegen=…)`, wobei `ablegen` `vorlage.archiviere` ausführt (Mail bzw. Anhang unverändert aus Gmail, nur ergänzen); nicht mehr im Postfach 410 `weg`, Archiv 503 `archiv`, Postfach 503 `postfach`, dann zurückgerollt; nach dem Commit wird `zustand.json` gespeichert (Eintrag gestrichen).
  - archivierter Beleg ohne Zahlung: `Speicher.nachreichen(…, regel="manuell")` ohne `ablegen`; nichts wird geschrieben außer der neuen Zeile in `zuordnung`.
  - sonst 404. Zuordnung abgewiesen (Zahlung oder Datei schon vergeben, „Kein Beleg nötig“) 409 `vergeben`.
  - Antwort `{"ok": true, "sha256", "dateiname"}`.
- **Speicher:** `nachreichen` bekommt den Parameter `regel` (Vorgabe `"nachgereicht"`); `bestaetigte()` zählt `manuell` mit, damit #72 aus der Zuordnung lernt und #158 sie später auswerten kann. Bestehende Zeilen werden nie geändert.
- **Oberfläche (Entwurf A):** Kasten „Passt einer dieser Belege?“ über „Beleg nachreichen“, nur wenn es Vorschläge gibt; Untertitel „Vorschläge nach Betrag, Datum und Absender.“ Je Zeile: Titel, Herkunft („Offener Anhang“, „Mail ohne Anhang“, „Im Archiv“), Betreff bzw. Dateiname, Marken, Betrag, Datum, „Ansehen“ (Anhang/Mail `/api/aufgaben/{sha}/datei`, Beleg `/api/belege/{sha}/datei`) und Knopf „Zuordnen“. Darunter der Hinweis. Erfolg: Zahlung verschwindet, nächste ist gewählt, ein zugeordneter offener Anhang verschwindet aus „Offene Anhänge“, Leiste „Beleg zugeordnet: {name}“. Fehler stehen als Satz im Kasten, die Zahlung bleibt gewählt. Während einer Anfrage sind alle „Zuordnen“-Knöpfe gesperrt.
- **Texte (wörtlich, `texte_de.py`):** „Passt einer dieser Belege?“, „Vorschläge nach Betrag, Datum und Absender.“, „Offener Anhang“, „Mail ohne Anhang“, „Im Archiv“, „Betrag gleich“, „Nummer im Zweck“, „Absender passt“, „Am selben Tag“, „1 Tag später“, „{n} Tage später“, „1 Tag früher“, „{n} Tage früher“, „Ansehen“, „Zuordnen“, „Ein offener Anhang oder eine Mail kommt beim Zuordnen unverändert ins Archiv.“, „Beleg zugeordnet: {name}“, „Dieser Beleg gehört schon zu einer anderen Zahlung.“, „Den Anhang gibt es im Postfach nicht mehr.“ (vorhandenen Text wiederverwenden, wenn gleichbedeutend).
- **Linie #165:** Gestaltet in den heutigen Stilen der App; kommt #165 vorher in den Hauptstand, wird darauf aufgesetzt (Glas-Leiste, Grün).
- Keine echten Belegdaten in Code, Tests, Doku oder Issues; Tests nur mit erfundenen Daten und lokalem Archiv.

## Acceptance Criteria

- **AC-1:** Given ein offener Anhang mit erfundener PDF-Rechnung im täglichen Lauf / When der Lauf ihn merkt oder wiederfindet / Then trägt sein Merklisten-Eintrag `angaben` mit Betrag in Cent, Datum, Aussteller und Nummer; ein Eintrag mit unlesbarer Datei hat keine `angaben`, und der Lauf endet trotzdem erfolgreich.
- **AC-2:** Given eine Zahlung ohne Beleg und Kandidaten mit gleichem Betrag, mit Nummer im Zweck, mit passendem Absender und unpassende / When `/api/aufgaben` gelesen wird / Then trägt die Zahlung höchstens drei `vorschlaege` in der Reihenfolge Nummer vor Betrag vor Name, mit `gruende` und `tage`; unpassende, weggelassene, schon zugeordnete und DATEV-gedeckte Belege fehlen.
- **AC-3:** Given ein offener Anhang als Vorschlag / When `POST …/zuordnen` mit seiner Prüfsumme / Then liegt die Datei unverändert (gleiche SHA-256) im lokalen Archiv, `zuordnung` hat genau eine neue Zeile mit Regel `manuell`, der Eintrag ist aus der Merkliste gestrichen und die Zahlung fehlt in `/api/aufgaben`.
- **AC-4:** Given ein archivierter Beleg ohne Zahlung / When `POST …/zuordnen` / Then entsteht genau eine Zeile mit Regel `manuell`, und Archiv und Index bleiben Byte für Byte unverändert.
- **AC-5:** Given Datei oder Zahlung schon vergeben, „Kein Beleg nötig“ eingetragen, unbekannte Prüfsumme, nicht offene Zahlung, Abnahme-Instanz, gehaltene Sperre oder fremde Herkunft / When `POST …/zuordnen` / Then antwortet der Dienst mit 409 `vergeben`, 404, 404, 404, 403 `nur-lesen`, 409 `lauf` bzw. Abweisung, und nichts wird geschrieben.
- **AC-6:** Given das Archiv scheitert oder der Anhang ist nicht mehr im Postfach / When `POST …/zuordnen` für einen offenen Anhang / Then 503 `archiv` bzw. 410 `weg`, keine Zeile in `zuordnung`, der Eintrag bleibt offen.
- **AC-7:** Given eine `manuell`-Zuordnung / When `bestaetigte()` gelesen wird / Then enthält das Ergebnis dieses Paar.
- **AC-8:** Given die Web-App (Desktop) mit einer Zahlung mit Vorschlägen / When die Zahlung gewählt ist / Then steht der Kasten „Passt einer dieser Belege?“ über „Beleg nachreichen“ mit Herkunft, Marken, „Ansehen“ und „Zuordnen“ je Vorschlag; ohne Vorschläge fehlt der Kasten.
- **AC-9:** Given die Web-App / When „Zuordnen“ bei einem offenen Anhang geklickt wird / Then verschwindet die Zahlung aus der Liste und der Anhang aus „Offene Anhänge“, die Leiste zeigt „Beleg zugeordnet: {name}“, und die Datei liegt im Archiv; bei Abweisung steht der passende Satz im Kasten und die Zahlung bleibt gewählt.

## Was darf sich nicht ändern

- Originale werden nie geändert oder gelöscht; bestehende Zeilen in `zuordnung` bleiben unverändert (GoBD).
- „Beleg nachreichen“ (#85), „Kein Beleg nötig“ und die Entscheidungen offener Anhänge funktionieren wie bisher.
- Die automatische Zuordnung des Laufs ändert ihr Ergebnis nur über die zusätzlich gelernten Namen aus `manuell`-Paaren.

## Scope

App-Code: `src/belege/zuordnung.py` (Vorschläge, `regel`, `bestaetigte`), `src/belege/vorlage.py` (Angaben), `src/belege/cli.py` (eine Zeile: `regeln` übergeben), `src/belege/dienst.py` (Vorschläge in `aufgaben`, Weg `zuordnen`), `src/belege/texte_de.py`, `src/belege/web/index.html`, `src/belege/web/app.js`, `src/belege/web/app.css`. Geschätzt rund 220 Zeilen; mehr als fünf Dateien, davon vier klein (Texte, Markup, Stil, eine Zeile CLI), wie bei #85. Keine neuen Abhängigkeiten, keine neuen Berechtigungen, keine neuen Tabellen. Nicht dabei: Suche (#170), Umkehrung beim Anhang (#171), Lösen einer Zuordnung, Belegquelle je Lieferant (#158).

## Definition of Done

Alle AC erfüllt, alle Tests grün, Durchlauf in der Web-App mit hellen Bildschirmfotos (erfundene Daten), ADR-0024 angelegt, README und Verfahrensdokumentation (neuer Zuordnungsweg) aktualisiert, ausgeliefert nach `docs/betrieb.md`, Stand im Issue.

## Test Plan

Rot zuerst: `tests/test_zuordnung.py` (Vorschlagsregel AC-2, `regel`/`bestaetigte` AC-7), `tests/test_vorlage.py` bzw. Lauf-Test (AC-1), `tests/test_dienst.py` mit Fixture `zahlungen_client` (AC-2 bis AC-6, lokales Archiv in `tmp_path`, Gmail-Attrappe), `tests/test_oberflaeche.py` mit Playwright (AC-8, AC-9). Dann umsetzen bis grün, danach `.venv/bin/pytest` komplett, Durchlauf in der Web-App mit hellen Bildschirmfotos.

## Inline-Test (wird während Implementierung geschrieben)

- [ ] Vorschlagsregel mit erfundenen Kandidaten
- [ ] Zuordnen eines offenen Anhangs end-to-end mit lokalem Archiv
