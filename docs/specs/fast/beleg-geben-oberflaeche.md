# Mini-Spec: Beleg an BuHa geben, Schritt 3: überall hineinziehen und Ergebnis zeigen (#254)

## Ausgangslage
#252 liefert `POST /api/beleg/pruefen` (Urteil `schon_da`, `kein_beleg`, `zahlung`, `ohne_zahlung`, schreibt nichts),
#253 liefert `POST /api/beleg/ablegen` (Bestätigung `X-Urteil`/`X-Zahlung`, Server urteilt in der Sperre neu, 409
„geaendert“ mit neuem Urteil). In der Web-App kann man eine Datei bisher nur im Detail einer Zahlung ablegen (Feld
`#ablage`, #85). Gestaltung: Entwurf A aus #252, vom PO am 27.12.2026 freigegeben (Schleier beim Ziehen, Ergebnis als
Fenster in der Mitte je Fall; Alternative B, Ergebnis in der Leiste unten, verworfen).

## Scope
Web-App (Kopfleiste, Ziehen über der ganzen Seite, Ergebnisfenster) und eine kleine Ergänzung der Antwort von `pruefen`
um die gelesenen Angaben, die der freigegebene Entwurf zeigt. Nicht dabei: mehrere Dateien auf einmal, eigene
Handy-Gestaltung, Änderungen an `ablegen` und an den Regeln des Urteils.

## Lösung
1. **Knopf „Beleg geben“ in der Kopfleiste** (index.html, rechts vor `#tasten`, mit Symbol, nur nach der Anmeldung
   sichtbar wie `#nav`) öffnet die Dateiauswahl (verstecktes `<input type="file">`, eine Datei, gleiche Arten wie beim
   Nachreichen).
2. **Ziehen überall:** Zieht man eine Datei über die Seite (nur bei `dataTransfer.types` mit `Files`, nur angemeldet),
   liegt ein Schleier über der ganzen Seite mit gestricheltem Feld in der Mitte: Symbol, „Loslassen: BuHa prüft die
   Datei“, „Es wird noch nichts abgelegt.“. Verlassen des Fensters oder Esc blendet ihn aus. Ausnahme: Über dem
   sichtbaren Ablagefeld einer Zahlung (`#ablage`) bleibt dessen bisheriges Verhalten (Nachreichen zu dieser Zahlung),
   kein Schleier. Mehr als eine Datei: Meldung in der Leiste „Bitte nur eine Datei auf einmal.“, nichts geprüft.
3. **Prüfen:** Nach dem Loslassen bzw. Auswählen öffnet sich ein `<dialog>` in der Mitte (Muster `.dialog`), zuerst mit
   Dateiname, Art und Größe und „BuHa prüft die Datei …“; die App schickt die Datei an `pruefen` (`X-Dateiname`
   URI-kodiert). Größer als 20 MB oder unpassende Art: Meldung im Fenster mit den vorhandenen Texten des Nachreichens.
4. **Ergebnis je Fall** (Kopfzeile immer: Dateiname, Art, Größe; Titel mit farbigem Punkt):
   - `zahlung`: „Passt zu einer Zahlung ohne Beleg“, Karte der Zahlung (Gegenpartei, Zweck, Datum, Betrag), Satz „Der
     Beleg kommt unverändert ins Archiv und gehört dann zu dieser Zahlung.“, Knöpfe „Abbrechen“ und „Ablegen und
     zuordnen“, darunter „Abgelegte Belege bleiben für immer im Archiv. Prüfe, ob es die richtige Datei ist.“
   - `ohne_zahlung`: „Beleg, aber noch keine Zahlung dazu“, gelesene Angaben (Aussteller, Betrag, Datum, soweit
     gelesen), Satz „Keine Zahlung ohne Beleg passt dazu. BuHa merkt ihn sich bei den offenen Anhängen; kommt die
     Zahlung, kannst du ihn dort zuordnen.“, Knöpfe „Abbrechen“ und „Merken“.
   - `schon_da`: „Hast du schon“, der Text des Urteils (Archiv, gleiche Rechnung oder Steuerbüro) mit den Angaben des
     archivierten Belegs, soweit vorhanden, und „Es ist nichts zu tun, er wird nicht noch einmal abgelegt.“; Knöpfe
     „Beleg ansehen“ (nur bei Archiv oder gleicher Rechnung, öffnet `/api/belege/{sha256}/datei` des archivierten
     Belegs in neuem Fenster) und „Fertig“.
   - `kein_beleg`: „Kein Beleg“, „Die Datei sieht nicht nach einer Rechnung oder Quittung aus: {grund}. Sie kommt nicht
     ins Archiv.“, Knopf „Fertig“.
   Esc und „Abbrechen“ schließen ohne zu schreiben.
5. **Ablegen bzw. Merken** schickt dieselbe Datei an `ablegen` mit `X-Urteil` (und bei `zahlung` `X-Zahlung` = die
   `finom_id` aus dem Urteil); der Knopf ist währenddessen gesperrt. Erfolg: Fenster zu, Meldung in der Leiste („Beleg
   abgelegt: {name}“ wie beim Nachreichen bzw. neu „Gemerkt bei den offenen Anhängen: {name}“), Aufgaben neu laden.
   409 „geaendert“: das Fenster zeigt das neue Urteil mit dem Satz „Seit dem Prüfen hat sich etwas geändert. So sieht es
   jetzt aus:“. Übrige Fehler als Meldung im Fenster mit den vorhandenen Texten (Lauf 409, Abnahme-Instanz 403,
   vergeben 409, Archiv 503, Verbindung); das Fenster bleibt offen.
6. **Angaben in der Antwort von `pruefen`** (belegpruefung.py): `angaben` mit `aussteller`, `nummer`, `datum`, `betrag`
   (Cent, nur EUR) aus `auslesen.lies`; bei `schon_da` aus Archiv und gleicher Rechnung zusätzlich `beleg` = Prüfsumme
   des archivierten Belegs und dessen gespeicherte Angaben. Die Regeln und die Reihenfolge des Urteils bleiben gleich;
   `ablegen` übernimmt die Ergänzung unverändert.
7. Alle Texte über `texte_de.py` (`geben.*`), hell und dunkel mit den vorhandenen Farbvariablen; Tastatur: Fenster per
   Esc schließbar, Fokus auf dem Hauptknopf.

## Acceptance Criteria
- **AC-1:** Given angemeldet in der Web-App / When ein Klick auf „Beleg geben“ in der Kopfleiste und Auswahl einer erfundenen Rechnung / Then öffnet sich das Fenster in der Mitte und zeigt nach dem Prüfen das Ergebnis mit Dateiname, Art und Größe.
- **AC-2:** Given angemeldet, auf einer beliebigen Seite (Aufgaben, Belege, Übergabe) / When eine Datei über die Seite gezogen wird / Then liegt der Schleier mit „Loslassen: BuHa prüft die Datei“ und „Es wird noch nichts abgelegt.“ über der ganzen Seite; beim Verlassen des Fensters verschwindet er, und es wurde nichts an den Server geschickt.
- **AC-3:** Given eine erfundene Rechnung, die eindeutig zu einer offenen Zahlung passt / When sie losgelassen wird / Then zeigt das Fenster „Passt zu einer Zahlung ohne Beleg“ mit der Karte der Zahlung und der Warnung, und erst nach Klick auf „Ablegen und zuordnen“ liegt sie im Archiv und gehört zur Zahlung; die Leiste meldet „Beleg abgelegt: {name}“ und die Zahlung steht nicht mehr unter den Zahlungen ohne Beleg.
- **AC-4:** Given eine erfundene Rechnung ohne passende Zahlung / When sie losgelassen und „Merken“ geklickt wird / Then steht sie unter den offenen Anhängen, im Archiv ist nichts neu, die Leiste meldet „Gemerkt bei den offenen Anhängen: {name}“.
- **AC-5:** Given eine Datei, die schon im Archiv liegt, bzw. eine erfundene Werbung ohne Betrag / When sie losgelassen wird / Then zeigt das Fenster „Hast du schon“ mit „Beleg ansehen“ und „Fertig“ bzw. „Kein Beleg“ mit Grund und „Fertig“, und es wird nichts geschrieben.
- **AC-6:** Given das Ergebnisfenster ist offen / When „Abbrechen“ oder Esc / Then schließt es, Archiv, Zuordnung und Merkliste bleiben unverändert.
- **AC-7:** Given zwischen Prüfen und Ablegen hat sich das Urteil geändert (Server antwortet 409 „geaendert“) / When „Ablegen und zuordnen“ / Then zeigt das Fenster „Seit dem Prüfen hat sich etwas geändert. So sieht es jetzt aus:“ und das neue Ergebnis mit dessen Knöpfen; nichts wurde geschrieben.
- **AC-8:** Given der tägliche Lauf arbeitet (409 „lauf“) bzw. die Abnahme-Instanz (403) / When „Ablegen und zuordnen“ oder „Merken“ / Then erscheint die vorhandene Fehlermeldung im Fenster, das Fenster bleibt offen.
- **AC-9:** Given das Detail einer Zahlung mit sichtbarem Ablagefeld / When eine Datei genau auf das Ablagefeld gezogen wird / Then erscheint kein Schleier und das Nachreichen zu dieser Zahlung läuft wie bisher.
- **AC-10:** Given zwei Dateien werden gleichzeitig losgelassen / When das Loslassen / Then meldet die Leiste „Bitte nur eine Datei auf einmal.“ und nichts wird geprüft.
- **AC-11:** Given eine erfundene Rechnung mit lesbarem Aussteller, Datum und Betrag / When `POST /api/beleg/pruefen` / Then enthält die Antwort `angaben` mit diesen Werten; bei einer gleichen Rechnung im Archiv zusätzlich `beleg` mit dessen Prüfsumme; das Urteil selbst ist unverändert.
- **AC-12:** Given helle und dunkle Darstellung / When Schleier und jedes der vier Ergebnisse angezeigt werden / Then sind alle Texte lesbar (Kontrast der vorhandenen Farbvariablen) und nichts überlappt bei 1280 px Breite.

## Test Plan
- UI-Tests (Playwright, `tests/test_oberflaeche.py`, lokaler Dienst mit erfundenen Daten) je AC-1 bis AC-10 und AC-12,
  hell und dunkel, zuerst rot; Ziehen per synthetischem `DataTransfer` mit erfundener Datei.
- Dienst-/Einheitstest für AC-11 (`belegpruefung.urteile`, Weg `pruefen`).
- Lauf der betroffenen Testdateien (Oberfläche, Prüfen, Ablegen, Texte-Katalog).

## Definition of Done
- Alle AC durch Tests belegt, betroffene Tests grün.
- Ablauf im lokal gestarteten Dienst mit erfundenen Dateien als Nutzer durchgespielt (Knopf und Ziehen, alle vier
  Fälle, Ablegen und Merken), Bildschirmfotos hell unter `docs/artifacts/beleg-geben-oberflaeche/`.
- Issue #254 mit Ergebnis kommentiert.

## Dateien
`src/belege/web/index.html`, `src/belege/web/app.js`, `src/belege/web/app.css`, `src/belege/texte_de.py`,
`src/belege/belegpruefung.py`; Tests in `tests/` (nur erfundene Dateien). Geschätzt ~200 Zeilen App-Code.
