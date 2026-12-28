# Mini-Spec: Hilfe zum Installieren für iPhone und Android (#285, PWA-24)

Entscheidung 27.12.2026 (Leitstand, nach henemm-infra#1035): **Entwurf A „Karte unten“** (`docs/artifacts/installieren-hilfe/entwurf.png`, Issue-Kommentar „Entscheidung Entwurf“). Verworfen: B „Fenster in der Mitte“.

## Ziel

Wer BuHa auf dem Handy im Browser nutzt, erfährt einmal, wie die App auf den Startbildschirm kommt. Vorbilder: `event-planer:paula/web/app.js#tippFaellig` (Vorrang der Versionskarte), `kotoba_line:client/src/install.js#offerInstall` (gekapselt, Android-Knopf).

## Scope

App-Code: neue Datei `src/belege/web/installieren.js`; `app.js` (Aufrufe), `index.html` (Karte), `app.css` (wenige Zeilen), `sw.js` (Vorrat), `dienst.py` (falls die Datei dort einzeln ausgeliefert oder für den Stand der App genannt werden muss), `texte_de.py`. Doku: ADR-0037 hebt den Punkt „Installieren-Hinweis bewusst nicht übernommen“ aus ADR-0033 auf (Betreiber 27.12.2026: „alle“, #234). Nicht dabei: Mitteilungen aufs Handy, Stelle zum erneuten Aufrufen.

## Festlegungen

- Gezeigt nur, wenn alles gilt: angemeldet; nicht als installierte App geöffnet; auf diesem Gerät noch kein Knopf der Karte getippt (`localStorage` `buha-installhinweis`); Android, oder iPhone/iPad in Safari; die Versionskarte `#neu` ist nicht sichtbar.
- Die Versionskarte hat immer Vorrang; verschwindet sie, darf der Hinweis erscheinen.
- Unten mittig wie „Neue Version“, über der Glas-Leiste; die Rückgängig-Leiste liegt darüber.
- Titel „BuHa auf den Startbildschirm“, Satz „Dann öffnet sich BuHa wie eine eigene App, ohne Adresszeile.“
- iPhone: „In Safari auf „Teilen“ tippen. Fehlt der Knopf, lange auf die Adresszeile drücken.“ / „„Zum Home-Bildschirm“ wählen.“ / „Auf „Hinzufügen“ tippen.“; Knopf „Verstanden“.
- Android mit Installationsangebot des Browsers: Knöpfe „Später“ und „Installieren“, ohne Schritte.
- Android ohne Angebot: „Oben rechts auf die drei Punkte tippen.“ / „„App installieren“ oder „Zum Startbildschirm hinzufügen“ wählen.“; Knopf „Verstanden“.
- Jeder Knopf, auch „Später“, beendet den Hinweis dauerhaft auf diesem Gerät.

## Acceptance Criteria

- **AC-1:** Given ein iPhone in Safari, angemeldet, erster Besuch / When die Seite geladen ist / Then zeigt die Karte unten Titel, Satz, die drei iPhone-Schritte und „Verstanden“, vollständig oberhalb der Navigationsleiste.
- **AC-2:** Given die Karte aus AC-1 / When man „Verstanden“ tippt und die Seite neu lädt / Then ist die Karte weg und erscheint nicht wieder.
- **AC-3:** Given ein Android-Handy, dessen Browser die Installation anbietet / When die Seite geladen ist / Then zeigt die Karte „Später“ und „Installieren“; „Installieren“ ruft genau einmal das Angebot des Browsers auf, und die Karte verschwindet; „Später“ schließt sie dauerhaft.
- **AC-4:** Given ein Android-Handy ohne Installationsangebot / When die Seite geladen ist / Then zeigt die Karte die zwei Android-Schritte und „Verstanden“.
- **AC-5:** Given die App läuft als installierte App (`display-mode: standalone` oder `navigator.standalone`) / When die Seite geladen ist / Then erscheint die Karte nicht.
- **AC-6:** Given eine neue Version wartet / When die Versionskarte sichtbar ist / Then ist der Installieren-Hinweis nicht sichtbar; nach „Später“ auf der Versionskarte darf er erscheinen.
- **AC-7:** Given ein Rechner ohne Handy-Kennung, ein anderer iPhone-Browser als Safari, oder die Anmeldeseite / Then erscheint die Karte nicht.

## Test Plan

- UI-Tests `test_285_*` in `tests/test_oberflaeche.py` mit erfundenen Daten, Kennung des Geräts je Test gesetzt, Installationsangebot als nachgestelltes Ereignis; zuerst rot, dann grün.
- Dazu die bestehenden Tests zur Versionskarte (#27, #236).

## Definition of Done

- Neue und betroffene Tests grün; Durchlauf in der lokal gestarteten App mit erfundenen Daten, Bild hell im Issue.
- Ausgeliefert und auf dem Server eingeschaltet; Issue geschlossen.

## Klarstellungen

- Die ADR trägt die Nummer 0038 (0036 und 0037 wurden inzwischen anderweitig vergeben).
- AC-1 gilt auch im Querformat: Die Karte rollt, wenn der Platz nicht reicht. Als Safari zählt nur dessen eigene Kennung.
- Rangfolge nach BED-02 (PWA-Standard Fassung 2): Über ungespeicherten Eingaben erscheint die Karte nicht. Ist eine wartende Version nur deshalb verborgen, kommt danach zuerst die Versionskarte; nach deren „Später“ darf der Hinweis erscheinen (AC-6).
- Erneutes Aufrufen im Konto-Menü (PWA-24/BED-09) ist nicht Teil dieses Issues.
