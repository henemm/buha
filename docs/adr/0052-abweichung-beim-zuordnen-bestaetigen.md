# ADR-0052: Weicht ein von Hand zugeordneter Beleg nach Datum oder Betrag klar ab, braucht es eine Bestätigung

- **Status:** gilt
- **Datum:** 2026-12-31
- **Quelle:** Issue #492; ergänzt [ADR-0049](0049-handgriffe-statt-anleitungstexte.md) und [ADR-0051](0051-ersetzen-zuruecknehmen-und-ohne-buchung-offen.md), nutzt die Kurse aus [ADR-0021](0021-fremdwaehrung-ezb-kurs-kursdifferenz.md)
- **Entscheidung von:** Tech Lead nach dem Ziel des Betreibers (31.12.2026)

## Kontext

Beim Zuordnen von Hand prüfte BuHa nichts. So ließ sich die Rechnung vom Vorjahr einer Zahlung zuordnen, ohne dass Datum und
Betrag auffielen.

## Entscheidung

- **Regeln, kein Modell** (`abgleich.abweichung`). Gemeldet wird nur eine klare Abweichung; was der Beleg nicht hergibt, wird
  nicht gemeldet, und ein Fehler der Prüfung verhindert kein Zuordnen.
  - **Datum:** mehr als 60 Tage bei verschiedenen Kalenderjahren, sonst mehr als 183 Tage. Ohne Belegdatum zählt das Leistungsdatum.
  - **Betrag in Euro:** weder gleich noch ein Einzelpreis des Belegs noch bis 3 % darunter (Skonto).
  - **Fremdwährung:** mehr als 5 % neben dem EZB-Kurs am Zahltag; ohne Kurs außerhalb des Kursbands der Zuordnung.
- **Ein Weg für alle Handgriffe:** Vorschlag, Suchtreffer, Anhang, Hochladen und „Übernehmen“ eines Hinweis-Vorschlags. Ohne
  Bestätigung antwortet der Dienst 409 „abweichung“ mit beiden Wertepaaren und schreibt nichts, auch keine Entscheidung zum
  Vorschlag. Die Bestätigung ist dieselbe Anfrage mit der Kennung aus der
  Antwort in `X-Abweichung`. Sie steht für Beleg, Zahlung und die gezeigten Werte, nicht für die Bytes: Manche Portale bauen die
  Rechnung hinter einem Link bei jedem Abruf neu.
- **Anzeige:** beide Werte nebeneinander und der Knopf „Trotzdem zuordnen“, direkt an der Stelle des Handgriffs.

## Verworfen

- **Nur ein Hinweis nach dem Zuordnen:** Der Beleg wäre schon im Archiv und die Zahlung belegt.
- **Zuordnen verbieten:** Teilzahlungen, Sammelrechnungen und späte Zahlungen gibt es.
- **Abweichung schon an jedem Vorschlag zeigen:** Vorschläge nennen Betrag und Abstand in Tagen bereits; der Schutz gehört an den
  Schreibweg, sonst fehlt er bei Hochladen und Hinweis.
