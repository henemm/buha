# ADR-0051: Ersetzte Belege zählen nicht mehr, das Ersetzen geht ganz zurück; belegte Zahlungen ohne Buchung bleiben offen

- **Status:** gilt
- **Datum:** 2026-12-31
- **Quelle:** Issue #492; ergänzt [ADR-0011](0011-zahlungen-ohne-beleg-ab-startdatum.md) und [ADR-0041](0041-stimmt-nicht-nur-ergaenzend.md), ändert [ADR-0045](0045-rechnung-ersetzt-eigenbeleg.md) nur für Belege, die keine Eigenbelege sind
- **Entscheidung von:** Tech Lead nach dem Ziel des Betreibers (31.12.2026)

## Kontext

Ersetzte ein Beleg von Hand den bisherigen einer Zahlung (#472), galt der alte nur als „falsche Zahlung“: Er behielt seine
Buchung und stand ohne Zahlung dauerhaft unter den offenen Belegen. War der neue Beleg älter als das Startdatum, bekam er keine
Buchung; die Zahlung galt als belegt und fehlte in Paket und offenen Punkten.

## Entscheidung

- **Ersetzen:** Jeder von Hand ersetzte Beleg bekommt in `einspruch` das gelöste Paar mit Grund `ersetzt`. Ob er ersetzt ist, wird
  beim Lesen abgeleitet, nicht markiert: Er gehört zu keiner Zahlung, die jüngste Entscheidung zu ihm ist die Ersetzung, und an
  jeder Zahlung, an der er ersetzt ist, hängt der neue Beleg oder einer, der wiederum diesen ersetzt hat. Kommt nach dem Lösen des
  neuen ein dritter an die Zahlung, bleibt der frühere sichtbar. Dann fehlt er in Paket, offenen Belegen und Vorschlägen und trägt im Archiv
  „Ersetzt durch …“. Der tägliche Lauf bildet das Paar nicht wieder. Eine Sammelzahlung wird nicht ersetzt. Eigenbelege behalten
  ihre Marke aus ADR-0045.
- **Ersetzen zurücknehmen** (`ersetzen_zurueck`): ein eigener Handgriff an der Zahlung. Es gilt genau wieder, was der jetzige Beleg
  ersetzt hatte, mit Betrag und Regel von damals; der jetzige ist dadurch seinerseits ersetzt und zählt nicht als offen. Mehrere
  Ersetzungen gehen einzeln zurück. Ganz oder gar nicht: Ist über den früheren Beleg inzwischen anders entschieden („kein Beleg“,
  Rechnung liegt an einer anderen Zahlung) oder war er ein Eigenbeleg, geht es nicht.
- **„Stimmt nicht“** zum neuen Beleg bleibt, wie ADR-0041 es festlegt: Die Zahlung ist offen. Der frühere Beleg ist dann von selbst
  wieder sichtbar frei und nach der Rücknahme wieder ersetzt.
- **Früher Ersetztes:** `zuordnen` trägt den Grund für Ersetzungen aus der Zeit davor einmal nach, auch über
  mehrere Schritte, nur ergänzend und nur, wo über den alten Beleg seither nicht anders entschieden ist.
- **Belegt, aber ohne Buchung:** Hat eine Zahlung ab dem Startdatum nur Belege ohne Buchungsvorschlag (bei einer Sammelzahlung:
  mindestens einen), nennt die Übergabe sie als offen, mit Zahltag, Betrag und Grund („Beleg vor dem Startdatum“, „ohne Datum“,
  „Art unbekannt“, „Buchung folgt“). Ausgenommen ist, was schon übergeben oder durch DATEV gedeckt ist;
  seit #499 auch, wessen Beleg bytegleich im DATEV-Bestand liegt
  ([ADR-0030](0030-datev-bestand-als-kandidatenquelle.md), Nachtrag 31.12.2026).

## Alternative

Beim Lösen des neuen Belegs mit „Stimmt nicht“ den früheren von selbst wieder gelten lassen: ein Handgriff weniger, aber Lösen,
Rücknahme und Wiederherstellen greifen dann ineinander, und die Gegenprüfung fand mehrere Folgen, nach denen ein Beleg unsichtbar
blieb oder gegen eine Sperre wieder galt. Es kippt, wenn „Stimmt nicht“ und das Zurücknehmen zu einem Knopf werden sollen.

Belege vor dem Startdatum doch buchen, sobald sie an einer Zahlung im Zeitraum hängen: Dann käme ein falsch zugeordneter Beleg des
Vorjahrs ins Paket, und was vor dem Startdatum liegt, hat das Steuerbüro womöglich schon. Es kippt, wenn das Startdatum kein
Schnitt gegenüber dem Steuerbüro mehr ist.

## Folgen

Die Zahl „Andere offene Belege“ der Übergabe kann steigen: Sie nennt jetzt auch, was vorher still fehlte.
