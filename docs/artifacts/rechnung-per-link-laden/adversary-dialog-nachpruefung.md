# Adversary Dialog — rechnung-per-link-laden
Spec: docs/specs/fast/rechnung-per-link-laden.md
Datum: 2026-12-27 17:37

## Checkliste
- [x] **AC-1:** Given eine erfundene Mail „Ihre Quittung“ ohne Betrag mit Link `https://api.lieferant.example/receipts/abc/download` / When der Lauf mit Linkabruf läuft und der Link ein erkennbares Rechnungs-PDF liefert / Then liegen im Archiv die Mail (`<mail_id>/mail`) und das PDF (`<mail_id>/link`), und die Mail ist nicht offen. — Beleg: Tests: 302 passed
- [x] **AC-2:** Given eine erfundene Mail mit Rechnungslink zu einem Kundenportal, das eine Anmeldeseite (HTML mit Passwortfeld) oder 401/403 liefert / When der Lauf läuft / Then wird nichts archiviert und die Mail ist offen mit Grund „Rechnung nur im Kundenportal“. — Beleg: Tests: 302 passed
- [x] **AC-3:** Given eine erfundene Rechnungsmail, deren einzige Links Abbestell-, Einstellungs- und Tracking-Links sind / When der Lauf mit Linkabruf läuft / Then wird kein Link abgerufen und der Grund lautet „Belegwort ohne Betrag oder Nummer“. — Beleg: Tests: 302 passed
- [x] **AC-4:** Given eine erfundene Gesprächsmail mit Belegwort im Betreff und nur Signatur-, Webseiten- und Social-Media-Links / When `beurteile_mail` prüft / Then lautet der Grund „Belegwort ohne Betrag oder Nummer“, nicht „per Link“. — Beleg: Tests: 302 passed
- [x] **AC-5:** Given ein Rechnungslink auf `https://127.0.0.1/…`, eine private Adresse, `http://…` oder eine Weiterleitung dorthin / When `linkabruf.lade` abruft / Then wird keine Verbindung zu diesem Ziel aufgebaut und der Grund lautet „Rechnung per Link nicht erreichbar“. — Beleg: Tests: 302 passed
- [ ] **AC-6:** Given ein Link, dessen Antwort größer als die Grenze ist oder nicht rechtzeitig kommt / When `linkabruf.lade` abruft / Then wird keine Datei geliefert, Grund „Rechnung per Link nicht erreichbar“.
- [x] **AC-7:** Given der Link liefert ein PDF, das die Erkennung nicht als Beleg einstuft / When der Lauf läuft / Then wird nichts archiviert und die Mail ist offen mit Grund „Link-Datei: <Grund der Erkennung>“. — Beleg: Tests: 302 passed
- [x] **AC-8:** Given derselbe Lauf mit AC-1 wird wiederholt / When `importiere` erneut läuft / Then entsteht kein zweiter Beleg (Hash-Doppelschutz). — Beleg: Tests: 302 passed
- [x] **AC-9:** Given ein offener Eintrag mit altem Grund „Rechnung per Link, nicht geladen“ / When ein Lauf dieselbe Mail mit neuem Grund vorlegt / Then trägt der Eintrag den neuen Grund; ein weggelassener Eintrag bleibt unverändert. — Beleg: Tests: 302 passed
- [x] **AC-10:** Given ein Link liefert eine erfundene E-Rechnung (XML) / When der Lauf läuft / Then wird sie als `.xml` mit der Mail archiviert. — Beleg: Tests: 302 passed
- [ ] **AC-11 (nachgelagert):** Given der ausgelieferte Stand auf dem Server / When der einmalige Nachlauf und danach der tägliche Lauf laufen / Then sind die offenen „per Link“-Einträge mit ladbarem Rechnungslink archiviert und die übrigen tragen einen genauen Grund (Beleg nur in Worten im Issue). — NACHGELAGERT

## Dialog

### Runde 1
**Adversary:** Tests: 302 passed (linkabruf, erkennung, gmail, vorlage, cli, nachsuche). F001: lade() setzt ende, ruft _rest(ende) vor jedem Hop (Zeile 138) und in _lies vor jedem Lesen (Zeile 102); Kette ueber die Frist wirft TimeoutError (OSError) -> Grund NICHT_ERREICHBAR (Zeile 147-149). SSRF (Zeile 51-62, 133) und Verbindung zur geprueften IP (Zeile 73-75) unveraendert; Groesse (Zeile 98, 108) unveraendert; Fehlerpfade liefern Ergebnis statt Ausnahme.
Angriff Slow-Drip: Antwort mit korrektem Kopf, danach 1 Byte alle 0,2 s, Frist 1,0 s. Die Frist wird nur als Socket-Timeout je recv gesetzt; HTTPResponse.read(64 KiB) blockiert, bis 64 KiB da sind, und jedes recv bekommt wieder die volle Restzeit. Messung (Skript im Scratchpad drip.py, socketpair, kein Netz): Dauer 9,14 s bei Frist 1,0 s, erst danach TimeoutError. Mit 1 Byte pro 19 s bei 20 s Frist waere der Abruf praktisch unbegrenzt (bis 64 KiB oder Größengrenze). Gleiches gilt fuer den Antwortkopf (getresponse mit Timeout je recv) und Verbindung plus Kopf (je bis Restzeit, also bis ca. 2x).
**Implementierer:** Tests belegen Kette ueber die Frist und Lesen mit Restzeit; Drip-Fall nicht abgedeckt.
Code reference: src/belege/eingang/linkabruf.py:105

### Runde 2
**Adversary:** Bestaetigungen je Datei und Befund.
Finding F003: Severity MEDIUM, Category: spec_violation. Slow-Drip umgeht die Frist; Spec AC-6 "nicht rechtzeitig kommt". Remediation: Lesen in kleinen Stuecken (read1/recv mit Restzeit je Stueck, z. B. antwort.read1(8192) oder Stuecke von 1 KiB) und Kopf mit Frist (Timer/Watchdog-Thread oder sock.settimeout nach Restzeit vor jedem recv).
**Implementierer:** Confirmations AC-1,2,3,4,7,8,9,10: Tests gruen (302).
Confirmation: AC-1/AC-2/AC-5/AC-6 (Groesse, Kette) CONFIRMED, Evidence Frist je Hop und Lesen.
Code reference: src/belege/eingang/linkabruf.py:138
Confirmation: Archivierung/Grund bei Link (AC-1, AC-7, AC-8, AC-10) CONFIRMED.
Code reference: src/belege/eingang/gmail.py:1
Confirmation: Erkennung Link-Grund (AC-3, AC-4) CONFIRMED.
Code reference: src/belege/erkennung.py:1
Confirmation: Merkliste Grundersetzung (AC-9) CONFIRMED.
Code reference: src/belege/vorlage.py:1
Confirmation: CLI-Verdrahtung CONFIRMED.
Code reference: src/belege/cli.py:1

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**BROKEN**

F003 MEDIUM src/belege/eingang/linkabruf.py:105 - Slow-Drip-Antwort umgeht die Gesamtfrist (gemessen 9,14 s bei 1,0 s Frist). F001 fuer Hops und Pausen behoben, AC-5 ohne Rueckschritt, 302 Tests gruen.

## Geprüfte Dateien

- sha256:22dc7fe1b2d7b2e3c06aedccd6a1d65b6fac59a0da6d3e5643a8185405467d39  src/belege/cli.py
- sha256:c47830a306f2fc8d024120aac3d19a9f08db8216e9baeedf208416e1172f8d70  src/belege/eingang/gmail.py
- sha256:42bf8e26d4947aabb87f95d38b49f4697858e652e8eb83a8c98ec87c2cdd995a  src/belege/eingang/linkabruf.py
- sha256:52e4c73d25dadab89d7ea49124be8deb981dd748ce98313d471b603a289fe33f  src/belege/erkennung.py
- sha256:c1a7ffa47eeaa3b2caf4e2e584741154f8fb06e7ccfe57b19822e85b2d5aa999  src/belege/vorlage.py

## Prüfbasis

- base: 0b4a2d09f3a35d174cda6b649ee8657e8e43fc19
- blob:c3cbd66c648c8f76e3d5e2b1828a71bdab95c8e3  src/belege/cli.py
- blob:e5263cb2f4379c9da81d57b7831d771544c5fab5  src/belege/eingang/gmail.py
- blob:6bbe2b1e6679136995f98212312d9a57d72f68d9  src/belege/eingang/linkabruf.py
- blob:8a3436f21946d5e214a7a8f4827a5bced1524fe7  src/belege/erkennung.py
- blob:172859df15c3890f074a9bc1036839b3958d839a  src/belege/vorlage.py
- fp:e940ffcfbbd2b29f965620e3e7f97c8f72ff27d081be7418778f527c859e6cb7  src/belege/cli.py
- fp:6204ea53a51ad92d3d84cc9fb0356a35719a92451dd2e50a9c763b772220dba1  src/belege/eingang/gmail.py
- fp:0421c57e93957584b9202b63db4b75f1a021f4b0030e24b6a3501bf1be2fba82  src/belege/eingang/linkabruf.py
- fp:15e0fa9c9bd567642d56dfd46d1b7d12d9346bdac11c2a00f2848a1a472f5ef4  src/belege/erkennung.py
- fp:45e0e050f2dc34bbe9b5bd8d0910f6de6d87d74b8db232315c2afd4ea1b232a3  src/belege/vorlage.py
