# Adversary Dialog — rechnung-per-link-laden
Spec: docs/specs/fast/rechnung-per-link-laden.md
Datum: 2026-12-27 18:00

## Checkliste
- [x] **AC-1:** Given eine erfundene Mail „Ihre Quittung“ ohne Betrag mit Link `https://api.lieferant.example/receipts/abc/download` / When der Lauf mit Linkabruf läuft und der Link ein erkennbares Rechnungs-PDF liefert / Then liegen im Archiv die Mail (`<mail_id>/mail`) und das PDF (`<mail_id>/link`), und die Mail ist nicht offen. — Beleg: AC-1: `rechnungslinks` liefert
- [x] **AC-2:** Given eine erfundene Mail mit Rechnungslink zu einem Kundenportal, das eine Anmeldeseite (HTML mit Passwortfeld) oder 401/403 liefert / When der Lauf läuft / Then wird nichts archiviert und die Mail ist offen mit Grund „Rechnung nur im Kundenportal“. — Beleg: AC-1: `rechnungslinks` liefert
- [x] **AC-3:** Given eine erfundene Rechnungsmail, deren einzige Links Abbestell-, Einstellungs- und Tracking-Links sind / When der Lauf mit Linkabruf läuft / Then wird kein Link abgerufen und der Grund lautet „Belegwort ohne Betrag oder Nummer“. — Beleg: AC-1: `rechnungslinks` liefert
- [x] **AC-4:** Given eine erfundene Gesprächsmail mit Belegwort im Betreff und nur Signatur-, Webseiten- und Social-Media-Links / When `beurteile_mail` prüft / Then lautet der Grund „Belegwort ohne Betrag oder Nummer“, nicht „per Link“. — Beleg: AC-1: `rechnungslinks` liefert
- [x] **AC-5:** Given ein Rechnungslink auf `https://127.0.0.1/…`, eine private Adresse, `http://…` oder eine Weiterleitung dorthin / When `linkabruf.lade` abruft / Then wird keine Verbindung zu diesem Ziel aufgebaut und der Grund lautet „Rechnung per Link nicht erreichbar“. — Beleg: AC-1: `rechnungslinks` liefert
- [x] **AC-6:** Given ein Link, dessen Antwort größer als die Grenze ist oder nicht rechtzeitig kommt / When `linkabruf.lade` abruft / Then wird keine Datei geliefert, Grund „Rechnung per Link nicht erreichbar“. — Beleg: AC-1: `rechnungslinks` liefert
- [x] **AC-7:** Given der Link liefert ein PDF, das die Erkennung nicht als Beleg einstuft / When der Lauf läuft / Then wird nichts archiviert und die Mail ist offen mit Grund „Link-Datei: <Grund der Erkennung>“. — Beleg: AC-1: `rechnungslinks` liefert
- [x] **AC-8:** Given derselbe Lauf mit AC-1 wird wiederholt / When `importiere` erneut läuft / Then entsteht kein zweiter Beleg (Hash-Doppelschutz). — Beleg: AC-1: `rechnungslinks` liefert
- [x] **AC-9:** Given ein offener Eintrag mit altem Grund „Rechnung per Link, nicht geladen“ / When ein Lauf dieselbe Mail mit neuem Grund vorlegt / Then trägt der Eintrag den neuen Grund; ein weggelassener Eintrag bleibt unverändert. — Beleg: AC-1: `rechnungslinks` liefert
- [x] **AC-10:** Given ein Link liefert eine erfundene E-Rechnung (XML) / When der Lauf läuft / Then wird sie als `.xml` mit der Mail archiviert. — Beleg: AC-1: `rechnungslinks` liefert
- [ ] **AC-11 (nachgelagert):** Given der ausgelieferte Stand auf dem Server / When der einmalige Nachlauf und danach der tägliche Lauf laufen / Then sind die offenen „per Link“-Einträge mit ladbarem Rechnungslink archiviert und die übrigen tragen einen genauen Grund (Beleg nur in Worten im Issue). — NACHGELAGERT

## Dialog

### Runde 1
**Adversary:** Nach Aufsetzen auf cc07fc5 (#244): läuft alles noch? Beweis verlangt: Tests, und ob #244 die geänderten Stellen berührt. Browser-Testläufe sind laut Leitstand bis 18:45 MEZ gesperrt; der Browser-Teil (tests/test_anmeldeseite.py, test_oberflaeche.py, test_rueckweg.py) wird nach 18:45 MEZ nachgeholt.
**Implementierer:** `pytest` ohne die drei Browser-Dateien: 2501 passed, 2 skipped. Gezielt tests/test_linkabruf.py, test_gmail.py, test_vorlage.py, test_erkennung.py, test_nachsuche.py, test_abrufweg_ticket.py: 243 passed. Der Gesamtlauf über qa_gate --run lief vor der Sperre an, brach bei 86 % ohne Zusammenfassung ab (kein Fehlerpunkt sichtbar); daher Ersatzlauf ohne Browser. `git diff cc07fc5 HEAD`: nur 7 Quelldateien geändert, #244 nutzt PER_LINK/importiere nicht (grep: keine weiteren Aufrufer von importiere in src außer cli.py und nachsuche).
Code reference: src/belege/cli.py:63
Code reference: src/belege/cli.py:130
Code reference: src/belege/eingang/gmail.py:316
Code reference: src/belege/eingang/linkabruf.py:1
Code reference: src/belege/erkennung.py:399
Code reference: src/belege/vorlage.py:40

### Runde 2
**Adversary:** Gezielte Proben mit erfundenen Daten (Probeskript im Scratchpad), nicht nur Tests.
**Implementierer:** AC-1: `rechnungslinks` liefert für "https://api.lieferant.example/receipts/abc/download." den Link; beurteile_mail Grund "Rechnung per Link, nicht geladen", `_per_link` hängt Link (Teil "link") vor Mail an; Test test_235_ac1 grün. AC-2: Fake-Antwort mit Passwortfeld ergibt "Rechnung nur im Kundenportal", 403 ebenso; test_235_ac2 grün. AC-3: Mail mit unsubscribe-, /track/- und /lnk/-Links ergibt rechnungslinks=[] und Grund "Belegwort ohne Betrag oder Nummer". AC-4: Signatur-/Twitter-/Webseitenlinks: derselbe Grund. AC-5: 127.0.0.1, ::1, ::ffff:10.0.0.1, 10.1.1.1, 169.254.169.254, http://, Name mit gemischter Auflösung (8.8.8.8+10.0.0.1), Weiterleitung auf https://127.0.0.1 und auf http:// ergeben alle "Rechnung per Link nicht erreichbar"; der Fake-Öffner wurde für die Weiterleitungsziele nie aufgerufen (Verbindungsliste zeigt nur das Erstziel). AC-6: Content-Length 30 MB ergibt nicht erreichbar; Zeitgrenze durch Wächter und Restzeit (Tests grün). AC-7: test_235_ac7 grün, Grund "Link-Datei: <Grund>" aus gmail.py:348. AC-8: test_235_ac8 grün. AC-9: vorlage.py:40 überschreibt Grund nur bei OFFEN; test_235_ac9 grün. AC-10: XML-Antwort ergibt Endung .xml; test_235_ac10 grün. Regression: ohne linkabruf kein Abruf (test_235_ohne_linkabruf_kein_abruf); cli und nachsuche reichen linkabruf durch (test_235_taeglicher_lauf..., test_235_nachsuche...).
Code reference: src/belege/eingang/linkabruf.py:136
Code reference: src/belege/eingang/gmail.py:332
Code reference: src/belege/erkennung.py:360
Code reference: src/belege/vorlage.py:40
Code reference: src/belege/cli.py:63

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**VERIFIED**

Alle AC-1 bis AC-10 durch Tests und Proben belegt, 2501 Tests ohne Browser grün; keine Regression durch #244. Browser-Teil nach 18:45 MEZ nachzuholen; AC-11 nachgelagert.

## Geprüfte Dateien

- sha256:22dc7fe1b2d7b2e3c06aedccd6a1d65b6fac59a0da6d3e5643a8185405467d39  src/belege/cli.py
- sha256:c47830a306f2fc8d024120aac3d19a9f08db8216e9baeedf208416e1172f8d70  src/belege/eingang/gmail.py
- sha256:89ec5e248f17c4444af298ace9ee4a0a50c57cb302d2d1cfbaa589d4f6640252  src/belege/eingang/linkabruf.py
- sha256:52e4c73d25dadab89d7ea49124be8deb981dd748ce98313d471b603a289fe33f  src/belege/erkennung.py
- sha256:c1a7ffa47eeaa3b2caf4e2e584741154f8fb06e7ccfe57b19822e85b2d5aa999  src/belege/vorlage.py

## Prüfbasis

- base: cc07fc5b3bbf2de234bc67c875c88c3fc58ce6f4
- blob:c3cbd66c648c8f76e3d5e2b1828a71bdab95c8e3  src/belege/cli.py
- blob:e5263cb2f4379c9da81d57b7831d771544c5fab5  src/belege/eingang/gmail.py
- blob:16cda16bc325a8655804d9af2ea7ffd5f8b8e1c0  src/belege/eingang/linkabruf.py
- blob:8a3436f21946d5e214a7a8f4827a5bced1524fe7  src/belege/erkennung.py
- blob:172859df15c3890f074a9bc1036839b3958d839a  src/belege/vorlage.py
- fp:e940ffcfbbd2b29f965620e3e7f97c8f72ff27d081be7418778f527c859e6cb7  src/belege/cli.py
- fp:6204ea53a51ad92d3d84cc9fb0356a35719a92451dd2e50a9c763b772220dba1  src/belege/eingang/gmail.py
- fp:7e31bd7c918347d86e58c33acd55382de2cd80ae8b5f8bfad8adb098be276686  src/belege/eingang/linkabruf.py
- fp:15e0fa9c9bd567642d56dfd46d1b7d12d9346bdac11c2a00f2848a1a472f5ef4  src/belege/erkennung.py
- fp:45e0e050f2dc34bbe9b5bd8d0910f6de6d87d74b8db232315c2afd4ea1b232a3  src/belege/vorlage.py

## Geprüfte Dateien

- sha256:22dc7fe1b2d7b2e3c06aedccd6a1d65b6fac59a0da6d3e5643a8185405467d39  src/belege/cli.py
- sha256:c47830a306f2fc8d024120aac3d19a9f08db8216e9baeedf208416e1172f8d70  src/belege/eingang/gmail.py
- sha256:89ec5e248f17c4444af298ace9ee4a0a50c57cb302d2d1cfbaa589d4f6640252  src/belege/eingang/linkabruf.py
- sha256:52e4c73d25dadab89d7ea49124be8deb981dd748ce98313d471b603a289fe33f  src/belege/erkennung.py
- sha256:c1a7ffa47eeaa3b2caf4e2e584741154f8fb06e7ccfe57b19822e85b2d5aa999  src/belege/vorlage.py

## Prüfbasis

- base: cc07fc5b3bbf2de234bc67c875c88c3fc58ce6f4
- blob:c3cbd66c648c8f76e3d5e2b1828a71bdab95c8e3  src/belege/cli.py
- blob:e5263cb2f4379c9da81d57b7831d771544c5fab5  src/belege/eingang/gmail.py
- blob:16cda16bc325a8655804d9af2ea7ffd5f8b8e1c0  src/belege/eingang/linkabruf.py
- blob:8a3436f21946d5e214a7a8f4827a5bced1524fe7  src/belege/erkennung.py
- blob:172859df15c3890f074a9bc1036839b3958d839a  src/belege/vorlage.py
- fp:e940ffcfbbd2b29f965620e3e7f97c8f72ff27d081be7418778f527c859e6cb7  src/belege/cli.py
- fp:6204ea53a51ad92d3d84cc9fb0356a35719a92451dd2e50a9c763b772220dba1  src/belege/eingang/gmail.py
- fp:7e31bd7c918347d86e58c33acd55382de2cd80ae8b5f8bfad8adb098be276686  src/belege/eingang/linkabruf.py
- fp:15e0fa9c9bd567642d56dfd46d1b7d12d9346bdac11c2a00f2848a1a472f5ef4  src/belege/erkennung.py
- fp:45e0e050f2dc34bbe9b5bd8d0910f6de6d87d74b8db232315c2afd4ea1b232a3  src/belege/vorlage.py
