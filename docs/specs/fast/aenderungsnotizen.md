# Mini-Spec: Was ist neu in der neuen Version (#238)

## Ausgangslage
Liegt eine neue Fassung von BuHa bereit, zeigt die Karte unten „Neue Version verfügbar“, mit #236 dazu das Versionswort
(„‹Wort› · BuHa lädt dabei einmal neu.“). Was die Fassung bringt, sagt sie nicht. Kotoba-Line zeigt es vor und nach dem
Aktualisieren, Paula (#24) hat dasselbe Muster übernommen. ADR-0033: Muster als eigene Kopie übernehmen, nichts neu erfinden.

Stand im Code (nach #236, PR #258): `app.js` `wartet()`, `neueVersionZeigen()` (setzt `#neuSatz` mit `version.satz`),
`helferWort(w)` per MessageChannel, `laufendesWort()`, `uebernehmen()`, `controllerchange` → einmal neu laden; `sw.js`
beantwortet `{typ:'kennung'}` und `{typ:'wort'}`, Vorrat `buha-<Kennung>` enthält `/api/texte/de`; `dienst.STAND_DER_APP`
ist eine Prüfsumme über `web/` und `texte_de.TEXTE`; Karte `#neu` in `index.html` (`neuTitel`, `neuSatz`, `neuSpaeter`,
`neuLaden`), Gestaltung `.neu` in `app.css`.

## Lösung (Variante A: in der bestehenden Karte unten, vom PO gewählt am 27.12.2026)
1. **Notizen im Textkatalog** `texte_de.TEXTE` (Muster Paula): je Auslieferung eine Notiz `notiz.<n>.satz` (ein Satz) und
   `notiz.<n>.punkt.<k>` (Einzelheiten, k lückenlos ab 1, auch keine), n lückenlos ab 1. Höchste Notiz = höchstes n.
   Erste Notiz (n = 1) beschreibt diese Neuerung (Wortlaut unten).
2. **Stand ↔ Notiz** in `tests/notizen_stand.json` (Stand der App → Notiznummer, wie Paula): letzter Schlüssel ist
   `STAND_DER_APP`, Nummern steigen streng, letzte Nummer ist die höchste Notiz. Prüfung `notizen_stand_pruefen` und Test
   `test_jede_app_version_hat_eine_notiz` als Kopie von Paula; jede Meldung nennt „Notiz“, den einzutragenden Eintrag
   (`"<Stand>": <n>`) und `tests/notizen_stand.json`. Ein Satz dazu in `README.md` (Abschnitt Entwicklung).
3. **Notizen der wartenden Fassung** liest die Seite aus deren Vorrat: Kennung per `{typ:'kennung'}` vom wartenden Helfer,
   dann `caches.open('buha-<Kennung>')` → `/api/texte/de`. Nie über `fetch`, denn den beantwortet der alte Helfer mit den alten
   Texten (Kotoba `readChangelog`). Gelingt das nicht, gelten keine Notizen.
4. **Merker je Gerät** `localStorage['buha-notiz-gesehen']`: Nummer der höchsten Notiz, die dieses Gerät gezeigt bekam.
   Fehlt er (oder ist er keine Zahl), gilt eigene höchste Notiz − 1, damit die erste Auslieferung einmal erscheint
   (Kotoba `startingPoint`). Ist er größer als die eigene höchste Notiz, gilt die eigene.
5. **Karte vor dem Aktualisieren** (wartende Fassung da): Titel „Neue Version verfügbar“, Satz `version.satz` aus #236, darunter
   in Tintenfarbe die Neuerungen = Notizen der wartenden Fassung mit Nummer > Merker, neueste zuerst: eine → ihr Satz; mehrere →
   „N Aktualisierungen auf einmal:“ und bis zu vier Sätze als Liste, darüber hinaus „und N weitere.“; keine → Standardsatz
   „Kleine Fehlerbehebungen und Verbesserungen.“ Knopf „Mehr erfahren“ (links, Akzentfarbe, `aria-expanded`) nur, wenn es
   Einzelheiten gibt (Punkte oder mehr als vier Notizen); er klappt in der Karte die Einzelheiten auf (bei einer Notiz ihre
   Punkte, bei mehreren je Notiz Satz und Punkte, alle) und heißt dann „Weniger“. Dazu wie heute „Später“ und „Aktualisieren“.
   Tipp auf „Aktualisieren“ setzt den Merker auf die höchste Notiz der wartenden Fassung, bevor neu geladen wird (Kotoba
   `applyUpdate`: was gerade gelesen wurde, erscheint nicht noch einmal).
6. **Karte „Aktualisiert“** nach dem Start, wenn die eigene höchste Notiz größer als der Merker ist (die Fassung kam ohne Tipp,
   etwa nach Schließen und Öffnen, oder es ist die erste Auslieferung): an derselben Stelle Titel „Aktualisiert“, Satz „Du
   benutzt jetzt die Version „‹Wort›“.“ (Wort aus `laufendesWort()`, ohne Wort entfällt der Satz), die Neuerungen wie in 5 (aus dem eigenen
   Katalog), „Mehr erfahren“ wie in 5, Knopf „OK“. Beim Zeigen wird der Merker auf die eigene höchste Notiz gesetzt, damit
   Neuladen sie nicht wiederholt; „OK“ schließt die Karte. Wartet zugleich eine neue Fassung, zeigt die Karte nur diese (5),
   ab demselben Merker, also inklusive der verpassten Notizen (Kotoba `noteUpdated`).
7. Alle sichtbaren Wörter stehen im Textkatalog; `app.js` enthält keinen Wortlaut.
8. **Für #266 lesbar:** Eine reine Funktion `notizenSeit(texte, von, bis)` in `app.js` liefert die Notizen mit Nummer > `von`
   und ≤ `bis` als Liste `{nummer, satz, punkte}`, neueste zuerst; Karte 5 und 6 nutzen nur sie. Mit `von = 0` ist sie die
   Liste aller Versionen, die #266 im Konto-Menü zeigt; dafür ändert sich am Katalog nichts.

### Sichtbare Texte (wörtlich, neue Schlüssel)
- `notiz.mehr` „Mehr erfahren“, `notiz.weniger` „Weniger“, `notiz.standard` „Kleine Fehlerbehebungen und Verbesserungen.“
- `notiz.mehrere` „{n} Aktualisierungen auf einmal:“, `notiz.weitere` „und {n} weitere.“
- `notiz.aktualisiert` „Aktualisiert“, `notiz.jetzt` „Du benutzt jetzt die Version „{wort}“.“ (#346), `notiz.ok` „OK“
- `notiz.1.satz` „Bei einer neuen Version siehst du jetzt, was neu ist.“
- `notiz.1.punkt.1` „Vor dem Aktualisieren steht hier ein Satz dazu; „Mehr erfahren“ zeigt die Einzelheiten.“
- `notiz.1.punkt.2` „Nach dem Aktualisieren zeigt BuHa einmal, was seit deinem letzten Besuch neu ist.“
- `notiz.1.punkt.3` „Jede Version hat einen Namen aus zwei Wörtern; du findest ihn unter „Tastenkürzel“.“

## Acceptance Criteria
- **AC-1:** Given der Textkatalog / When die Notizen geprüft werden / Then sind die Nummern lückenlos ab 1, jede Notiz hat einen nicht leeren `satz`, ihre Punkte sind lückenlos ab 1, und es gibt keinen anderen Schlüssel unter `notiz.<Zahl>.`.
- **AC-2:** Given `tests/notizen_stand.json` / When `test_jede_app_version_hat_eine_notiz` läuft / Then ist der letzte Schlüssel `STAND_DER_APP`, die Nummern steigen streng und die letzte ist die höchste Notiz; die Prüfung meldet für fehlenden Stand, nicht steigende Nummer und falsche letzte Nummer je genau eine Meldung mit „Notiz“, dem einzutragenden Eintrag und `tests/notizen_stand.json` (erfundene Stände, Fälle wie Paula).
- **AC-3:** Given eine laufende Fassung mit Notiz 1, Merker 1, und eine neue Fassung mit Notiz 2 (Satz und zwei Punkte, erfunden) wartet / When die Karte erscheint / Then zeigt sie „Neue Version verfügbar“, den Satz mit dem Wort der neuen Fassung und den Satz von Notiz 2 (aus dem Vorrat der wartenden Fassung, nicht den der laufenden), „Mehr erfahren“, „Später“, „Aktualisieren“.
- **AC-4:** Given die Karte aus AC-3 / When man „Mehr erfahren“ tippt und danach „Weniger“ / Then stehen die zwei Punkte in der Karte und der Knopf heißt „Weniger“ mit `aria-expanded="true"`; danach sind die Punkte verborgen und er heißt wieder „Mehr erfahren“ mit `aria-expanded="false"`.
- **AC-5:** Given Merker 1 und eine wartende Fassung mit den Notizen 2 bis 7 (erfunden) / When die Karte erscheint / Then steht „6 Aktualisierungen auf einmal:“, darunter die Sätze der Notizen 7, 6, 5, 4 in dieser Reihenfolge und „und 2 weitere.“; „Mehr erfahren“ zeigt alle sechs Notizen mit Satz und Punkten.
- **AC-6:** Given eine wartende Fassung ohne Notiz über dem Merker, oder deren Vorrat liefert keine Texte / When die Karte erscheint / Then steht als Neuerung „Kleine Fehlerbehebungen und Verbesserungen.“ und es gibt keinen Knopf „Mehr erfahren“.
- **AC-7:** Given die Karte aus AC-3 / When man „Aktualisieren“ tippt / Then lädt die Seite genau einmal neu, der Merker ist 2, und nach dem Neuladen erscheint keine Karte „Aktualisiert“.
- **AC-8:** Given Merker 1 und die Seite startet mit einer Fassung mit höchster Notiz 3 (ohne vorherigen Tipp) / When die Seite geladen ist / Then zeigt die Karte unten „Aktualisiert“, „Du benutzt jetzt die Version „‹Wort›“.“, „2 Aktualisierungen auf einmal:“ mit den Sätzen der Notizen 3 und 2 und „OK“; der Merker ist 3; nach „OK“ ist die Karte weg, und nach erneutem Laden erscheint sie nicht wieder.
- **AC-9:** Given kein Merker auf dem Gerät und die laufende Fassung hat höchste Notiz 1 / When die Seite geladen ist / Then erscheint einmal „Aktualisiert“ mit dem Satz von Notiz 1 und „Mehr erfahren“ (drei Punkte); danach ist der Merker 1.
- **AC-10:** Given die Karten aus AC-3 und AC-8 in hell und dunkel / When ihre Texte geprüft werden / Then hat jede Schrift auf der Karte mindestens 4,5 : 1 Kontrast, die Karte bleibt unten mittig über dem Inhalt wie in #27 AC-12, und `app.js` enthält keinen der neuen Wortlaute.
- **AC-11:** Given ein erfundener Katalog mit den Notizen 1 bis 3 (Notiz 2 ohne Punkte) / When `notizenSeit(texte, 0, 3)` und `notizenSeit(texte, 1, 2)` laufen / Then liefert die erste die Notizen 3, 2, 1 mit Satz und Punkten in dieser Reihenfolge (Notiz 2 mit leerer Punkteliste), die zweite nur Notiz 2.
- **AC-12 (nachgelagert):** Given der ausgelieferte Stand auf dem Server / When der Dienst `/api/texte/de` liefert / Then enthält er `notiz.1.satz` und der Stand steht in `tests/notizen_stand.json` als letzter Eintrag (Beleg per `workflow.py nachweis`).

## Was darf sich nicht ändern
- Ablauf der neuen Fassung aus #27/#61: erster Besuch ohne Karte und ohne Neuladen, „Später“ blendet aus, „Aktualisieren“
  lädt genau einmal neu, unvollständige Fassung wird verworfen; Versionswort aus #236 (Karte und Tastenkürzel-Blatt).
- Archiv, Belege, Anmeldung, `/api/aufgaben` (nie aus dem Vorrat); der Konnektor-Katalog.
- Keine echten Daten; Beispielnotizen in Tests sind erfunden.

## Nicht dabei
- Variante B (Fenster mittig mit Abdunkelung): vom PO verworfen (27.12.2026).
- Konto-Menü mit Version und „Was ist neu“ (alle Neuerungen jederzeit nachlesbar): #266, eigene Sitzung danach. Auch keine
  eigene Seite „Alle Neuerungen“ und kein Verlauf im Tastenkürzel-Blatt in #238.
- Notizen in anderen Sprachen; Versionswort selbst (#236).

## Test Plan
Erfundene Daten, zuerst rot. `tests/test_notizen.py` (neu): AC-1, AC-2 (Prüfung als Kopie von Paula `test_dienst.py`
`notizen_stand_pruefen`). `tests/test_oberflaeche.py` mit dem Aufbau `versionen` (`ausliefern` ergänzt um erfundene Notizen
in `texte_de.TEXTE` per `monkeypatch`, Merker per `localStorage` gesetzt): AC-3 bis AC-11 (AC-11 per `seite.evaluate`); Browsertests laufen nur in CI
(am MacBook ausgenommen). AC-12 nach Auslieferung.

## Scope
`src/belege/texte_de.py`, `src/belege/web/app.js`, `src/belege/web/index.html`, `src/belege/web/app.css`,
`tests/notizen_stand.json`, Tests, ein Satz in `README.md`. Etwa 120 Zeilen App-Code.

## Definition of Done
Tests zuerst rot, dann grün (CI); ausgeliefert; Karte im Browser gegen den Dienst lokal durchgespielt (Vorher, Mehr erfahren,
Aktualisiert); Kommentar an #238 mit gewählter Variante; Meldung an den Leitstand.

## Klarstellungen
- Umsetzung erst, wenn #236 (PR #258) im Hauptstand ist; vorher nur Spec und rote Tests auf dessen Stand.
- Jede künftige Änderung an `web/` oder an den App-Texten ändert `STAND_DER_APP` und braucht damit eine neue Notiz; der Test
  aus AC-2 sagt, was einzutragen ist. Mehrere Notizen in einer Auslieferung sind erlaubt (Nummer springt).
- Der Merker gehört dem Gerät, nicht der Anmeldung; geht er verloren, erscheint höchstens einmal „Aktualisiert“.
- Erster Besuch (Tech Lead, 27.12.2026, damit #27 AC-7 „erster Besuch ohne Karte“ gilt): Fehlt der Merker und steuert beim
  Laden noch kein Helfer die Seite (`navigator.serviceWorker.controller` leer), ist es ein neues Gerät: Merker = eigene
  höchste Notiz, keine Karte. Nur mit steuerndem Helfer (die App lief hier schon) gilt Punkt 4 (höchste − 1) und damit AC-9.
- Anmeldeseite (Tech Lead, 27.12.2026, damit die Prüfungen der Anmeldeseite aus #27 weiter gelten): Solange die Anmeldung
  zu sehen ist, schreibt BuHa keinen Merker und zeigt keine Karte „Aktualisiert“. Beides geschieht erst, sobald die App
  angemeldet erscheint; ob es ein neues Gerät ist, entscheidet weiter der Zustand beim Laden der Seite. Nach der Anmeldung
  und nach dem Abmelden darf der Merker im Gerätespeicher liegen (er gehört dem Gerät); die Prüfung aus #27 AC-4, dass der
  Anmeldeeintrag verschwindet, prüft dort nur diesen Eintrag und erlaubt daneben allein den Merker. Wechselt die Ansicht
  zur Anmeldung (Abmelden, abgelaufene Sitzung), verschwindet eine offene Karte „Aktualisiert“; ihr Merker bleibt gesetzt.
- „Aktualisieren“, bevor die Notizen der wartenden Fassung geladen sind oder wenn ihr Vorrat keine Texte liefert (Tech
  Lead, 27.12.2026, Adversary F001): Der Merker bleibt, wie er war, weil das Gerät diese Notizen nicht gezeigt bekam; nach
  dem Neuladen erscheinen sie einmal unter „Aktualisiert“. AC-7 gilt für die Karte mit geladenen Notizen.
- Umsetzung baut auf dem Stand von PR #258 auf (zusammengeführt in diesen Zweig); ausgeliefert wird erst nach #258, dann mit
  dem Hauptstand abgeglichen und `tests/notizen_stand.json` auf den endgültigen Stand gesetzt.
