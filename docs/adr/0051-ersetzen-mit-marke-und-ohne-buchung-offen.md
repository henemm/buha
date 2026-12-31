# ADR-0051: Ersetzte Belege tragen eine Marke und gelten nach dem Lösen wieder; belegte Zahlungen ohne Buchung bleiben offen

- **Status:** gilt
- **Datum:** 2026-12-31
- **Quelle:** Issue #492; ergänzt [ADR-0011](0011-zahlungen-ohne-beleg-ab-startdatum.md) und [ADR-0041](0041-stimmt-nicht-nur-ergaenzend.md), ändert [ADR-0045](0045-rechnung-ersetzt-eigenbeleg.md) nur für Belege, die keine Eigenbelege sind
- **Entscheidung von:** Tech Lead nach dem Ziel des Betreibers (31.12.2026)

## Kontext

Ersetzte ein Beleg von Hand den bisherigen einer Zahlung (#472), galt der alte nur als „falsche Zahlung“: Er behielt seine
Buchung und stand ohne Zahlung dauerhaft unter den offenen Belegen. War der neue Beleg älter als das Startdatum, bekam er keine
Buchung; die Zahlung galt als belegt und fehlte in Paket und offenen Punkten.

## Entscheidung

- **Ersetzen:** Jeder von Hand ersetzte Beleg bekommt in `einspruch` Marke und gelöstes Paar mit Grund `ersetzt`, wie der
  Eigenbeleg in ADR-0045. Er fehlt in Paket, offenen Belegen und Vorschlägen und trägt im Archiv „Ersetzt durch …“. Keine Marke,
  solange er noch zu einer weiteren Zahlung gehört. Eine Sammelzahlung wird nicht ersetzt.
- **Richtigstellen:** Wird der neue Beleg mit „Stimmt nicht“ gelöst, gilt der ersetzte wieder; Rückgängig kehrt auch das um.
  Zurück kommt genau, was der Vorgang des gelösten Belegs ersetzt hatte. Ist darüber inzwischen anders entschieden (verworfen,
  neu zugeordnet, Rechnung liegt an einer anderen Zahlung), gilt der Beleg davor und so weiter. Ein Eigenbeleg kommt nie zurück.
- **Früher Ersetztes:** `zuordnen` trägt die Marke für Ersetzungen aus der Zeit davor einmal nach, auch über
  mehrere Schritte, nur ergänzend und nur, wo über den alten Beleg seither nicht anders entschieden ist.
- **Belegt, aber ohne Buchung:** Hat eine Zahlung ab dem Startdatum nur Belege ohne Buchungsvorschlag (bei einer Sammelzahlung:
  mindestens einen), nennt die Übergabe sie als offen, mit Zahltag, Betrag und Grund („Beleg vor dem Startdatum“, „ohne Datum“,
  „Art unbekannt“, „Buchung folgt“). Ausgenommen ist, was schon übergeben oder durch DATEV gedeckt ist.

## Alternative

Belege vor dem Startdatum doch buchen, sobald sie an einer Zahlung im Zeitraum hängen: Dann käme ein falsch zugeordneter Beleg des
Vorjahrs ins Paket, und was vor dem Startdatum liegt, hat das Steuerbüro womöglich schon. Es kippt, wenn das Startdatum kein
Schnitt gegenüber dem Steuerbüro mehr ist.

## Folgen

Die Zahl „Andere offene Belege“ der Übergabe kann steigen: Sie nennt jetzt auch, was vorher still fehlte.
