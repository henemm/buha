# ADR-0033: Die Web-App baut auf den erprobten PWAs des Betreibers auf

- **Status:** gilt; der Punkt „Installieren-Hinweis nicht übernommen“ ist aufgehoben durch [ADR-0038](0038-hilfe-zum-installieren.md)
- **Datum:** 2026-12-27
- **Quelle:** Issue #234 (globale Regel `henemm/henemm-infra#1014`)
- **Entscheidung von:** Betreiber. Nur der Betreiber hebt diese ADR auf.

## Kontext

Der Betreiber betreibt vier erprobte Web-Apps (Paula plant `event-planer`, Frieda `frieda-reist`, `kotoba_line`, `gregor_zwanzig`). Sie haben die typischen PWA-Probleme schon gelöst: Verbindung und Rückkehr ohne Neuladen, Service Worker und Aktualisierung, Daten ohne Netz, iOS-Besonderheiten. BuHa hat Teile davon unabhängig neu gebaut, andere fehlen (zuerst aufgefallen: die benannte Version).

## Entscheidung

Wer an der Web-App von BuHa baut oder einen PWA-Fehler behebt, liest zuerst nach, wie diese vier Apps es lösen, und übernimmt ihr Muster als eigene Kopie (kein gemeinsamer Code). Abweichungen nur mit Grund, der im Issue steht. Der Abgleich je Thema steht im Kommentar von Issue #234.

## Wortlaut des Betreibers

„Ich habe so viel Erfahrung mit PWAs. Paula, Frieda, Kotoba-line, Gregor zwanzi – alle sind PWA und du verwendest nicht das Wissen und die Erfahrung die in diesen Projekten liegt? Das ist ja komplett bescheuert.“ – „Was z.B. auch beiden apps fehlt ist die Benannte Version (Frieda und Paula haben das).“ (27.12.2026)

## Folgen

- Jede neue Lücke zu den vier Apps wird ein eigenes Issue unter #234, ein Schritt je Issue.
- Bewusst nicht übernommen (mit Grund im Abgleich): ~~Installieren-Hinweis~~ (seit [ADR-0038](0038-hilfe-zum-installieren.md) übernommen), Offline-Warteschlange für Entscheidungen, Release-Mitteilung per Push.
