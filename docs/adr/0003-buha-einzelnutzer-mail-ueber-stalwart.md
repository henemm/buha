# ADR-0003: BuHa hat genau einen Nutzer, Anmeldecode über den eigenen Mailserver

- **Status:** gilt
- **Datum:** 2026-12-22
- **Quelle:** Issue #14
- **Entscheidung von:** Betreiber. Nur der Betreiber hebt diese ADR auf.

## Kontext

Eine Rückfrage zu Mail-Schlüssel und Anmeldeadresse hielt den Betreiber auf.

## Entscheidung

BuHa nutzt nur der Betreiber. Der Anmeldecode geht über den eigenen Mailserver (Stalwart) von einer Adresse der eigenen Domain an die Adresse des Betreibers. Kein Resend, kein eigener Schlüssel. Fragen zu Nutzern, Rollen und Adressen entscheidet Claude nach dem einfachsten Weg.

## Wortlaut des Betreibers

Betreiber: „Ich nutze BuHa alleine!“

## Folgen

Keine Mehrnutzer-Funktionen, keine Rückfragen zu Adressen oder Rollen. Siehe auch ADR-0007.
