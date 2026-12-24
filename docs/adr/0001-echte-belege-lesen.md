# ADR-0001: Echte Belege lesen und daraus lernen

- **Status:** gilt
- **Datum:** 2026-12-22
- **Quelle:** Issue #62
- **Entscheidung von:** Betreiber. Nur der Betreiber hebt diese ADR auf.

## Kontext

Sitzungen fragten wiederholt, ob sie echte Belege (Archiv, Abnahme-Instanz) ansehen dürfen.

## Entscheidung

Claude liest echte Belege ohne Rückfrage, nur lesend, und lernt daraus. Die Regel „keine echten Belegdaten“ gilt nur für Code, Tests, Doku und Issues, auch nicht als Bildschirmfoto.

## Wortlaut des Betreibers

Betreiber, mehrfach: Claude soll echte Belege ansehen und daraus lernen.

## Folgen

Nie fragen, ob echte Belege angesehen werden dürfen. Nichts aus echten Belegen in Repo oder Issues übernehmen; dort nur erfundene Daten. Das Archiv bleibt unverändert (ADR-0008).
