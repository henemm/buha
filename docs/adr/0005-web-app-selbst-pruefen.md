# ADR-0005: Anzeige der Web-App selbst prüfen, nie den Betreiber fragen

- **Status:** gilt
- **Datum:** 2026-12-22
- **Quelle:** Issue #14, #62
- **Entscheidung von:** Betreiber. Nur der Betreiber hebt diese ADR auf.

## Kontext

Auf die Rückfrage, ob Belegbilder angezeigt werden, antwortete der Betreiber „Ja, alles da“; tatsächlich zeigten sie einen Fehler. Seine Antwort ersetzt keinen eigenen Nachweis.

## Entscheidung

Claude prüft, was BuHa anzeigt, selbst (Abnahme-Instanz, Issue #62) und fragt den Betreiber nicht, ob etwas angezeigt wird.

## Wortlaut des Betreibers

Betreiber: Er will nicht gefragt werden, ob etwas richtig angezeigt wird; Claude soll sich selbst in die Lage versetzen, das zu prüfen.

## Folgen

Eigene Prüfmöglichkeit nutzen und bauen. Im Produktivdienst gibt Claude keine Anmeldecodes selbst ein und umgeht die Anmeldung nie.
