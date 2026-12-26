# ADR-0026: Gezielte Postfachsuche je offener Zahlung, Belegquelle aus den Paaren abgeleitet

- **Status:** gilt
- **Datum:** 2026-12-26
- **Quelle:** Issue #159 (Epic #152), Spec `docs/specs/fast/nachsuche-belegquelle.md`; ergänzt ADR-0011, ADR-0022
- **Entscheidung von:** Tech Lead (Intake zu #159)

## Kontext

Die allgemeine Suche des täglichen Laufs (`[gmail] suche`, dazu `suche_mail` aus #154) findet nur Mails, die
gekennzeichnet sind oder Belegwörter tragen. Kommt die Rechnung eines bekannten Lieferanten ohne Kennzeichnung, bleibt
die Zahlung ohne Beleg offen, obwohl die Mail im Postfach liegt. Eine gespeicherte Belegquelle je Lieferant gibt es noch
nicht (#158).

## Entscheidung

- Neuer Befehl `belege nachsuchen`, im täglichen Lauf zwischen `finom` und `zuordnen`: je offener Zahlung eine
  Gmail-Suche `from:(…) -in:sent -in:drafts -in:spam -in:trash` im Fenster der Zuordnung (60 Tage vor bis 7 Tage nach
  dem Zahltag, je ein Tag Puffer), ohne Label-Filter. Aufgenommen wird über denselben Weg wie in `belege gmail`.
- Die Absender je Gegenpartei werden aus den gespeicherten Paaren abgeleitet (Zahlung → Beleg aus Gmail → Absender),
  als reine Funktion. Eine Adresse, die zu mehr als einer Gegenpartei gehört, zählt nicht; Zahlungsdienste und leere
  Gegenparteien werden nicht gesucht.
- Wiederholung begrenzt der Zustand `nachsuche` in `zustand.json`: bis 8 Tage nach dem Zahltag täglich, danach nur
  mit neu hinzugekommenen Adressen. Protokoll nur Zahlen.

## Alternative

Die Belegquelle erst mit #158 speichern und pflegen: Die Nachsuche würde erst danach helfen. Übernimmt #158 eine
gespeicherte Quelle, ersetzt sie die Ableitung; Suche, Fenster und Aufnahme bleiben.

## Folgen

Nicht gekennzeichnete Belege bekannter Lieferanten kommen ohne Handgriff ins Archiv oder zu den offenen Anhängen.
Gmail bleibt nur gelesen, `bewegungen.sqlite` nur gelesen, `belege gmail` und `gmail_letzter_lauf` bleiben unverändert.
Lieferanten ohne bisheriges Paar aus Gmail werden nicht gezielt gesucht.
