# Abrufwege je Anbieter (#243, ADR-0036)

Manche Anbieter schicken Rechnungen nicht von selbst ins Belegpostfach. Für jeden solchen Anbieter gilt der einfachste
tragfähige Weg aus der Rangfolge unten. Entscheidung und Gründe: [ADR-0036](adr/0036-abrufweg-je-anbieter.md).

## Rangfolge

1. **Mail.** Das Belegpostfach wird beim Anbieter als (zusätzlicher) Rechnungsempfänger eingetragen. Der tägliche Lauf
   holt die Mail wie jeden anderen Anhang (`belege gmail`). Kein Code je Anbieter.
2. **Rechnung hinter einem Link in der Mail.** Die Mail kommt an, enthält aber nur einen Link zur Rechnung. Den Link
   lädt das Ladeteil aus #235.
3. **Offizielle Schnittstelle mit eigenem Zugang.** Ein kleiner Abrufteil je Anbieter holt die Rechnung über die
   Schnittstelle des Anbieters und gibt die Datei an die gemeinsame Aufnahme, so wie `belege finom` die Kontobewegungen
   holt.
4. **Kundenbereich mit hinterlegtem Zugang.** Nur, wo es keinen der Wege 1 bis 3 gibt; Passwort und Zwei-Faktor-Code
   müssten dafür auf dem Server liegen.

Einmalig fehlende Rechnungen (Weg noch nicht eingerichtet, Lücke in der Vergangenheit) werden von Hand aus dem
Kundenbereich geladen und mit `belege datei` aufgenommen.

## Gemeinsame Aufnahme

Jeder Weg endet in derselben Aufnahme ins Archiv (`eingang.kern.nimm_auf`):

- **Doppelschutz über die Prüfsumme:** Kommt dieselbe Datei auf zwei Wegen (Mail und Nachholen von Hand), liegt sie nur
  einmal im Archiv.
- **Danach Zuordnung zur Zahlung** im täglichen Lauf (`belege zuordnen`), auch für Rechnungen in Fremdwährung
  (Kursband und Zeitfenster, #145).
- Archiv nur ergänzt (ADR-0008): Kein Weg ändert oder löscht ein Original.

## Anbieterliste

| Anbieter | Weg | Absender | Einrichtung |
|---|---|---|---|
| GitHub | 1 (Mail) | `noreply@github.com`, Betreff „[GitHub] Payment Receipt for &lt;Konto&gt;“, Quittung als PDF | Ein persönliches GitHub-Konto kennt keine zusätzlichen Rechnungsempfänger (nur Organisationen, [GitHub Docs](https://docs.github.com/en/billing/using-the-billing-platform/setting-your-billing-email)); die Quittung geht an die Hauptadresse des Kontos. Ins Belegpostfach kommt sie über einen eng begrenzten Weiterleitungsfilter dort (eingerichtet 27.12.2026, Abschnitt „GitHub“ unten). Erkennung, Auslesen (Aussteller „GitHub, Inc.“, Betrag in USD) und Zuordnung arbeiten ohne Anpassung. GitHub schickt monatlich am Monatsanfang. |

### GitHub

GitHub bietet keine Schnittstelle für Quittungen (nur Verbrauchszahlen), der Kundenbereich bräuchte Passwort und
Zwei-Faktor-Code. Deshalb Weg 1. Die Quittungen Oktober bis Dezember 2026 wurden einmalig aus der Zahlungshistorie
(`github.com/account/billing/history`) nachgeholt.

Weil das persönliche Konto nur die Hauptadresse beliefert, braucht Weg 1 bei GitHub eine Weiterleitung der Quittungsmail
ins Belegpostfach. Sie ist seit 27.12.2026 eingerichtet, mit Zustimmung des Betreibers (#243): ein Filter im Postfach
der Hauptadresse leitet nur Mails von `noreply@github.com` mit „Payment Receipt“ im Betreff ans Belegpostfach weiter.
Eine allgemeine Weiterleitung des Postfachs gibt es nicht. Rücknahme: den Filter löschen (Schritte im Issue #243).
Fehlt trotzdem eine Quittung, wird sie wie oben von Hand nachgeholt.
