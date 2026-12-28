# ADR-0044: Neue Kreditoren gehen nur als Nennung in der Anleitung ans Steuerbüro

- **Status:** gilt
- **Datum:** 2026-12-28
- **Quelle:** Issue #376 (Teil 2 von #374, Epic #367); Beleg im [Issue-Kommentar](https://github.com/henemm/buha/issues/376#issuecomment-8164142803)
- **Entscheidung von:** Tech Lead (vom Ticket als Alternative vorgesehen)

## Kontext

Seit #374 legt BuHa beim Prüfen neue Lieferanten mit eigener Kreditornummer an ([ADR-0043](0043-neuer-lieferant-beim-pruefen.md)). Das Steuerbüro kennt diese Nummern nicht; ohne Hinweis passt der Buchungsstapel nicht zu seinem Kreditorenbestand.

## Entscheidung

- **Kein DATEV-Stammdatensatz:** Das Quartalspaket enthält keinen Stammdaten-Import (EXTF Kategorie 16). Der Import überschreibt Konten gleicher Nummer; BuHa kennt nicht alle Kreditoren des Steuerbüros (ADR-0043), ein Import könnte einen fremden Kreditor still umbenennen.
- **Nennung in der Anleitung:** `ANLEITUNG_Steuerberater.txt` nennt im Abschnitt „NEUE KREDITOREN“ vor dem Stapel jeden in BuHa angelegten Lieferanten mit Nummer und Namen, mit der Bitte, ihn vor dem Import anzulegen und eine schon vergebene Nummer nicht zu überschreiben, sondern zu melden. So bemerkt das Steuerbüro eine Kollision beim Anlegen.
- **Einmal genannt:** Genannt wird, wer nicht als Lieferant im Kontoblatt steht und noch in keiner Übergabe genannt wurde. Die echte Übergabe hält die Genannten unveränderbar in `uebergabe_lieferant` fest, in derselben Transaktion wie die Übergabe; eine Probe nennt, hält aber nichts fest. Kein Vergleich von Zeitstempeln.
- **Ohne neue Belege oder Zahlungen kein Paket:** Die Lieferanten warten dann aufs nächste.

## Alternative

Stammdatensatz mit Konto, Name und Adressatentyp 2 im Paket: verworfen wegen der stillen Überschreibung. Es kippt, wenn das Steuerbüro bestätigt, dass es einen Stammdatensatz importieren will und Nummernkollisionen ausgeschlossen sind; dann wird der Satz nachgerüstet.

## Folgen

Das Steuerbüro legt die Kreditoren von Hand an. In der BuHa-Oberfläche ist die Nennung nicht sichtbar. Ein Lieferant wird nach seiner Nennung nicht erneut genannt.
