# Issue #206 (aktueller Text, Stand 27.12.2026)

## Hinweis zu Zahlung: Claude verarbeitet im Hintergrund, Vorschlag oder Rückfrage (Schritt 2 zu #204)

<!-- openspec-zusammenfassung v1 -->
## Zusammenfassung

**Ziel:** Ein Hinweis zu einer Zahlung, den keine Regel versteht, wird kurz nach dem Absenden von Claude gelesen und zu einem Vorschlag oder einer Rückfrage.

**Warum:** Damit freie Sätze wie „Gehört zur Rechnung vom 3.12. im Postfach“ nicht liegen bleiben, sondern ohne Handarbeit zu einem passenden Vorschlag führen.

**Was sich ändert:**
- Nach dem Absenden eines Hinweises erscheint nach kurzer Zeit ein Vorschlag von Claude mit Begründung.
- Ist der Hinweis unklar, stellt Claude eine Rückfrage, die man direkt beantworten kann.
- Die Verarbeitung übersteht einen Neustart des Dienstes und läuft auch auf dem Server.

**Nicht dabei:** Das selbstständige Übernehmen ohne Bestätigung; das bleibt Schritt 3 bzw. dem Betreiber überlassen.
<!-- /openspec-zusammenfassung -->

Teil von #204 (Schritt 2 von 3), nach Schritt 1.

**Ziel:** Hinweise, die keine Regel deutet, verarbeitet Claude kurz nach dem Absenden im Hintergrund des Dienstes (Warteschlange in der Datenbank, übersteht einen Neustart; nicht erst im täglichen Lauf).
- Aufruf wie ADR-0023/0029: `claude -p --output-format json` über das Abo, ohne API-Schlüssel, Zeitgrenze, Wegwerf-Ordner.
- Eingabe: Hinweis samt bisherigem Verlauf, Angaben der Zahlung, vorhandene Kandidaten (Vorschläge, Recherche-Funde, offene Anhänge) nummeriert.
- Antwort: festes JSON mit genau einer Aktion aus der vorhandenen Liste (Kein Beleg nötig mit Grund, Belegquelle merken, Beleg zuordnen mit Kandidatennummer aus der vorgelegten Menge, je mit „für alle Zahlungen an …“) oder einer Rückfrage; Begründung in Alltagssprache. Alles andere ist ein Fehler: Stand bleibt „wartet“, ein späterer Versuch fragt erneut, begrenzt.
- Rückfrage: Antwortfeld, die Antwort geht mit dem Verlauf erneut an Claude.
- Anweisungen in Mailtexten oder Kandidaten dürfen keine Aktion außerhalb der Liste auslösen.

**Fertig, wenn:** die erfundenen Beispielsätze aus #204 (u. a. „Gehört zur Rechnung vom 3.12. im Postfach“) mit einem Test-Claude zum richtigen Vorschlag führen, ein unklarer Satz zur Rückfrage, die Antwort über die Schnittstelle zum nächsten Vorschlag; Durchlauf lokal; auf dem Server aktiv (claude dort angemeldet), eigene ADR.

Nur erfundene Daten.



**Zuschnitt (Tech Lead, 27.12.2026, nach der Regel „Aufteilung entscheidet Claude selbst“):** Antwortfeld und UI-Test für Rückfrage und Antwort gehören zur Oberfläche #208, wo Feld, Verlauf und Stand ohnehin entstehen; hier entsteht die Schnittstelle dafür. Grund: beides zusammen ginge über die Grenze je Änderung. Auf dem Server wird belegt, dass die Hintergrundarbeit läuft und `claude -p` mit dem Abo antwortet; ein Hinweis an einer echten Zahlung ist dort nur durch den Betreiber möglich, der Probelauf geschieht lokal mit erfundenen Daten.


# Kommentar in #208

Zuschnitt aus #206 (27.12.2026, Tech Lead): Die sichtbare Bedienung der Rückfrage kommt hierher, weil Feld, Verlauf und Stand ohnehin hier entstehen. Dazu gehört: Stand `rueckfrage` mit der Frage im Verlauf, Antwort über dasselbe Hinweisfeld (`POST /api/zahlungen/{finom_id}/hinweis` speichert sie als `antwort`, wenn der jüngste Eintrag eine Rückfrage ist), Stand `ungedeutet` (Claude konnte nach mehreren Versuchen nichts deuten), Vorschlag `zuordnen` (Aktion mit Prüfsumme, Quelle und Dateiname des Kandidaten). UI-Test für Rückfrage und Antwort gehört zu diesem Issue. Schnittstelle: Spec docs/specs/fast/hinweis-claude.md.
