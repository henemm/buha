# ADR-0038: BuHa zeigt auf dem Handy einmal, wie man die App installiert

- **Status:** gilt; hebt aus [ADR-0033](0033-web-app-baut-auf-den-erprobten-pwas-auf.md) den Punkt „Installieren-Hinweis bewusst nicht übernommen“ auf
- **Datum:** 2026-12-27
- **Quelle:** Issue #285 (Epic #234, PWA-24), Spec `docs/specs/fast/installieren-hilfe.md`
- **Entscheidung von:** Betreiber (dass die Hilfe kommt); Gestaltung: Leitstand nach dem einheitlichen Bedienkonzept (`henemm/henemm-infra#1035`). Nur der Betreiber hebt diese ADR auf.

## Kontext

ADR-0033 hatte den Installieren-Hinweis ausgelassen: BuHa hat genau einen Nutzer und wird zuerst am Desktop benutzt. Der PWA-Standard verlangt ihn als Soll (PWA-24). Der Betreiber wurde gefragt, ob die zwei Verbesserungen entfallen sollen, die nur das Handy betreffen.

## Entscheidung

BuHa zeigt auf dem Handy nach der Anmeldung einmal je Gerät eine Karte unten, die erklärt, wie die App auf den Startbildschirm kommt (iPhone und iPad in Safari, Android). Jeder Knopf der Karte beendet den Hinweis dauerhaft auf diesem Gerät. Die Karte „Neue Version“ hat immer Vorrang, und in der installierten App erscheint der Hinweis nicht.

## Wortlaut des Betreibers

„alle“ (27.12.2026, #234), auf die Frage, ob nur die sieben Verbesserungen für den Rechner oder alle neun gebaut werden sollen, auch die zwei nur fürs Handy.

## Alternative

- **Fenster in der Mitte mit abgedunkeltem Hintergrund:** verworfen. Es fällt mehr auf, unterbricht aber die Arbeit.

## Folgen

- Es gibt keine Stelle zum erneuten Aufrufen und keinen Hinweis in anderen iPhone-Browsern als Safari.
- Die übrigen Punkte aus ADR-0033 gelten weiter; Mitteilungen aufs Handy bleiben eine eigene, offene Frage.

## Nachtrag 28.12.2026 (#316)

Die Folge „keine Stelle zum erneuten Aufrufen“ entfällt: Im Konto-Menü steht dauerhaft der Punkt „Als App installieren“ (nach „Claude“, vor „Was ist neu“; in der installierten App verborgen). Ein Tipp zeigt die Installier-Karte unten, auch wenn sie schon weggetippt wurde, und auch am Rechner, dort mit einem zum Browser passenden Satz. Die einmalige automatische Karte auf dem Handy bleibt unverändert; die Entscheidung selbst bleibt bestehen. Spec: `docs/specs/fast/installierhilfe-konto-menue.md`.
