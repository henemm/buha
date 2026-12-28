# ADR-0040: Eigenbeleg aus dem Hinweis, sofort nur auf ausdrückliche Forderung

- **Status:** gilt
- **Datum:** 2026-12-28
- **Quelle:** Issue #361 (Baustein: #364, Epic #367); baut auf [ADR-0014](0014-beleg-nachreichen-mit-bestaetigung.md) und
  [ADR-0032](0032-claude-deutet-zahlungshinweise-im-hintergrund.md) auf
- **Entscheidung von:** Betreiber (Eigenbeleg, wenn es keine Rechnung gibt, „nur wenn ich es fordere“), Umsetzung Tech Lead

## Kontext

Zu manchen Zahlungen gibt es keine Rechnung (Ladesäule, Parkautomat). Bisher blieb die Zahlung offen, und BuHa fragte
weiter nach einer Rechnung. Ein Eigenbeleg hält Datum, Betrag, Empfänger, Gegenstand und den Grund der fehlenden Rechnung
fest. Er berechtigt nicht zum Vorsteuerabzug. Das Archiv ist unveränderbar, ein falscher Eigenbeleg bliebe für immer.

## Entscheidung

- **Gefordert heißt sofort:** Fordert eine einzige Nachricht den Eigenbeleg in fester Form („Eigenbeleg für …“, „Bitte
  Eigenbeleg erstellen: …“) und nennt den Gegenstand, erstellt BuHa ihn ohne weiteren Klick, archiviert ihn und ordnet ihn der
  Zahlung zu. Das ist die Ausnahme von „nichts ohne Klick“ (ADR-0032): Die Forderung ist die Bestätigung.
- **Das bloße Wort genügt nicht:** Fragen, Verneinungen und Aufgeschobenes („noch keinen Eigenbeleg“) lösen nichts aus. Steht das
  Wort in anderer Form da, entsteht höchstens ein Vorschlag mit „Übernehmen“ und „Verwerfen“.
- **Der Gegenstand muss eine Sache benennen:** Steht dort nur Datum, Betrag oder „die andere Zahlung“, fragt BuHa nach. Bei ganzen
  Aussagen („für Parken schreibt Frau Muster“), mehreren Zahlungen, Vorbehalten („Entwurf“), einem zweiten Satz oder einem „Nein, …“
  vor der Forderung entsteht nur ein Vorschlag.
- **Fehlt eine Angabe,** fragt BuHa einmal genau danach; die Antwort ergibt den Vorschlag, nie sofort den Beleg.
- **Nur „es gibt keine Rechnung“** mit Gegenstand ergibt den Vorschlag, ohne Gegenstand nichts (der Hinweis geht wie bisher an
  Claude). Ein fester Grund (etwa Bankgebühr) bleibt „Kein Beleg nötig“.
- **Nie automatisch:** keine Regel „immer“, kein Eigenbeleg durch den täglichen Lauf (Betreiber, 28.12.2026; #366 deshalb
  geschlossen).
- **Nur Ausgaben.** Ein Zahlungseingang braucht eine eigene Rechnung, keinen Eigenbeleg.
- **Regeln vor Modell:** Den Wunsch lesen feste Regeln (`eigenbeleg.py`), nur sie lösen das sofortige Erstellen aus. Versteht
  keine Regel den Hinweis, darf Claude (ADR-0032) einen Eigenbeleg vorschlagen, nie erstellen. Empfänger und Vorschlagstext setzt
  das Programm, von Claude kommt nur der Gegenstand. Sagt der Betreiber, dass es keine Rechnung gibt, fragt Claude nicht weiter
  danach, sondern höchstens nach dem Gegenstand.
- **Inhalt:** Zahlungsdatum, Betrag, Empfänger, Gegenstand, Grund, Wortlaut des Betreibers, Bankbuchung, Erstellungstag, Ersteller
  (Firma und angemeldete Adresse) und der Vermerk „Eigenbeleg, kein Vorsteuerabzug“.
- **Archiv:** Quelle `eigenbeleg`, Quellkennung ist die Zahlung; Zuordnungsregel `eigenbeleg`. Scheitert das Archiv, wird nichts
  gespeichert und die Zahlung bleibt offen. Scheitert danach nur das Speichern von Hinweis oder Entscheidung, gilt der Beleg als
  erstellt. Scheitert nach der Ablage die Zuordnung, bleibt die Zahlung offen; der nächste Versuch nimmt den vorhandenen Beleg,
  statt einen zweiten zu erstellen, auch bei geändertem Wortlaut. Ein mit „Stimmt nicht“ gelöster
  ([ADR-0041](0041-stimmt-nicht-nur-ergaenzend.md)) kommt nicht wieder, dann entsteht ein neuer. Weder der tägliche Lauf noch ein
  Vorschlag hängt einen Eigenbeleg an eine andere Zahlung.
- **Buchung ohne Steuer:** Der Buchungsvorschlag trägt nie einen Steuerschlüssel. Ein Konto, das die Vorsteuer von selbst zieht,
  führt zur Prüfung durch den Betreiber.
- **PDF in reinem Python** (`pdf.py`), damit es im abgeschotteten Dienst ohne Browser entsteht. Es stellt lateinische Schrift dar:
  Bei Gegenstand oder Empfänger in anderer Schrift fragt BuHa nach, einzelne andere Zeichen im Wortlaut stehen als „[U+1F697]“ da.

## Alternativen

- **Immer erst „Übernehmen“:** hielte ADR-0032 ohne Ausnahme, verlangt aber nach einer klaren Anweisung einen zweiten Klick.
- **Auch bei „es gibt keine Rechnung“ sofort erstellen:** verworfen, weil das Archiv unumkehrbar ist und der Betreiber den
  Eigenbeleg fordern will.
- **Das Wort „Eigenbeleg“ genügt als Forderung:** einfacher zu erklären, verworfen, weil auch „noch keinen Eigenbeleg“ oder eine
  Frage danach unwiderruflich einen Beleg erzeugt hätte.
- **PDF über Chromium:** verworfen, im Dienst nicht vorhanden und für seine Speichergrenze zu groß.

## Folgen

- Ein irrtümlich geforderter Eigenbeleg bleibt im Archiv; taucht die Rechnung später auf, kommt sie als weiterer Beleg dazu.
  Sie ersetzt den Eigenbeleg ([ADR-0045](0045-rechnung-ersetzt-eigenbeleg.md), #383): Paket und Buchungsliste lassen ihn aus.
- `pdf.py` steht auch für andere erzeugte Belege bereit (#357).
