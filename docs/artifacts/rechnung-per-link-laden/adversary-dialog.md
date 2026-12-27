# Adversary Dialog — rechnung-per-link-laden
Spec: docs/specs/fast/rechnung-per-link-laden.md
Datum: 2026-12-27 17:42

## Checkliste
- [x] **AC-1:** Given eine erfundene Mail „Ihre Quittung“ ohne Betrag mit Link `https://api.lieferant.example/receipts/abc/download` / When der Lauf mit Linkabruf läuft und der Link ein erkennbares Rechnungs-PDF liefert / Then liegen im Archiv die Mail (`<mail_id>/mail`) und das PDF (`<mail_id>/link`), und die Mail ist nicht offen. — Beleg: Suite: 305 passed
- [x] **AC-2:** Given eine erfundene Mail mit Rechnungslink zu einem Kundenportal, das eine Anmeldeseite (HTML mit Passwortfeld) oder 401/403 liefert / When der Lauf läuft / Then wird nichts archiviert und die Mail ist offen mit Grund „Rechnung nur im Kundenportal“. — Beleg: Suite: 305 passed
- [x] **AC-3:** Given eine erfundene Rechnungsmail, deren einzige Links Abbestell-, Einstellungs- und Tracking-Links sind / When der Lauf mit Linkabruf läuft / Then wird kein Link abgerufen und der Grund lautet „Belegwort ohne Betrag oder Nummer“. — Beleg: Suite: 305 passed
- [x] **AC-4:** Given eine erfundene Gesprächsmail mit Belegwort im Betreff und nur Signatur-, Webseiten- und Social-Media-Links / When `beurteile_mail` prüft / Then lautet der Grund „Belegwort ohne Betrag oder Nummer“, nicht „per Link“. — Beleg: Suite: 305 passed
- [x] **AC-5:** Given ein Rechnungslink auf `https://127.0.0.1/…`, eine private Adresse, `http://…` oder eine Weiterleitung dorthin / When `linkabruf.lade` abruft / Then wird keine Verbindung zu diesem Ziel aufgebaut und der Grund lautet „Rechnung per Link nicht erreichbar“. — Beleg: Suite: 305 passed
- [x] **AC-6:** Given ein Link, dessen Antwort größer als die Grenze ist oder nicht rechtzeitig kommt / When `linkabruf.lade` abruft / Then wird keine Datei geliefert, Grund „Rechnung per Link nicht erreichbar“. — Beleg: Suite: 305 passed
- [x] **AC-7:** Given der Link liefert ein PDF, das die Erkennung nicht als Beleg einstuft / When der Lauf läuft / Then wird nichts archiviert und die Mail ist offen mit Grund „Link-Datei: <Grund der Erkennung>“. — Beleg: Suite: 305 passed
- [x] **AC-8:** Given derselbe Lauf mit AC-1 wird wiederholt / When `importiere` erneut läuft / Then entsteht kein zweiter Beleg (Hash-Doppelschutz). — Beleg: Suite: 305 passed
- [x] **AC-9:** Given ein offener Eintrag mit altem Grund „Rechnung per Link, nicht geladen“ / When ein Lauf dieselbe Mail mit neuem Grund vorlegt / Then trägt der Eintrag den neuen Grund; ein weggelassener Eintrag bleibt unverändert. — Beleg: Suite: 305 passed
- [x] **AC-10:** Given ein Link liefert eine erfundene E-Rechnung (XML) / When der Lauf läuft / Then wird sie als `.xml` mit der Mail archiviert. — Beleg: Suite: 305 passed
- [ ] **AC-11 (nachgelagert):** Given der ausgelieferte Stand auf dem Server / When der einmalige Nachlauf und danach der tägliche Lauf laufen / Then sind die offenen „per Link“-Einträge mit ladbarem Rechnungslink archiviert und die übrigen tragen einen genauen Grund (Beleg nur in Worten im Issue). — NACHGELAGERT

## Dialog

### Runde 1
**Adversary:** F003 neu messen: lokaler TLS-Server (Skript scratchpad/tls.py), Frist 2 s, Modi tropfender Kopf, Körper ohne und mit Content-Length, stummer Server, Erfolg, Weiterleitung.
**Implementierer:** Messung: kopf 2.0 s, koerper 2.0 s, koerperCL 2.0 s, stumm 2.0 s, alle "Rechnung per Link nicht erreichbar", daten None (kein halbes PDF). ok: 0.0 s, PDF, 8 Bytes. Weiterleitungsschleife: Grund statt Ausnahme. Nach allen Läufen 0 Timer-Fäden (nur Server-Handler). Wächter feuert nach normalem Ende ohne Fehler (cancel in beende, OSError abgefangen). AC-5: _sichere_adresse und Verbindung zur geprüften IP unverändert; AC-6: HOECHSTENS-Prüfung in _lies. Suite: 305 passed.
Code reference: src/belege/eingang/linkabruf.py:84
Code reference: src/belege/eingang/linkabruf.py:124
Code reference: src/belege/eingang/linkabruf.py:156
Code reference: src/belege/cli.py:1
Code reference: src/belege/eingang/gmail.py:1
Code reference: src/belege/erkennung.py:1
Code reference: src/belege/vorlage.py:1

### Runde 2
**Adversary:** Runde 2, drei Angriffe (Skript scratchpad/tls2.py, lokaler TLS-Server): (1) Frist knapp um die Antwortzeit (4 bis 30 ms, 320 Abrufe), damit der Wächter zwischen Lesen und Rückgabe feuert; (2) 200 Abrufe nacheinander, danach Timer-Fäden zählen; (3) Weiterleitung mit sehr kleiner Gesamtfrist (20 bis 200 ms, 50 Abrufe), Ziel startet mit Fristrest nahe 0.
**Implementierer:** (1) Ergebnis entweder PDF oder "Rechnung per Link nicht erreichbar", nie Ausnahme, nie halbe Daten (bad=[]; bei 4 ms 39 PDF, 1 nicht erreichbar). (2) Nach 200 Abrufen 0 Timer-Fäden, Fadenzahl gleich Ausgangswert. (3) 50 von 50 "Rechnung per Link nicht erreichbar" ohne Ausnahme (Weiterleitungsschleife, _rest wirft TimeoutError, in lade als OSError gefangen). Nichts gefunden.
Code reference: src/belege/eingang/linkabruf.py:112
Code reference: src/belege/eingang/linkabruf.py:117
Code reference: src/belege/eingang/linkabruf.py:175

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`)

## Verdict
**VERIFIED**

F003 behoben und selbst nachgemessen, keine Fadenlecks, keine Rückschritte, 305 Tests grün.

## Geprüfte Dateien

- sha256:22dc7fe1b2d7b2e3c06aedccd6a1d65b6fac59a0da6d3e5643a8185405467d39  src/belege/cli.py
- sha256:c47830a306f2fc8d024120aac3d19a9f08db8216e9baeedf208416e1172f8d70  src/belege/eingang/gmail.py
- sha256:0b034eda63c5d4feedfd229389a37f54951177483071ec0fc062c5b75697a8a7  src/belege/eingang/linkabruf.py
- sha256:52e4c73d25dadab89d7ea49124be8deb981dd748ce98313d471b603a289fe33f  src/belege/erkennung.py
- sha256:c1a7ffa47eeaa3b2caf4e2e584741154f8fb06e7ccfe57b19822e85b2d5aa999  src/belege/vorlage.py

## Prüfbasis

- base: 0b4a2d09f3a35d174cda6b649ee8657e8e43fc19
- blob:c3cbd66c648c8f76e3d5e2b1828a71bdab95c8e3  src/belege/cli.py
- blob:e5263cb2f4379c9da81d57b7831d771544c5fab5  src/belege/eingang/gmail.py
- blob:d9e58feb57041dac4fdaa98fef3edea452d22b7b  src/belege/eingang/linkabruf.py
- blob:8a3436f21946d5e214a7a8f4827a5bced1524fe7  src/belege/erkennung.py
- blob:172859df15c3890f074a9bc1036839b3958d839a  src/belege/vorlage.py
- fp:e940ffcfbbd2b29f965620e3e7f97c8f72ff27d081be7418778f527c859e6cb7  src/belege/cli.py
- fp:6204ea53a51ad92d3d84cc9fb0356a35719a92451dd2e50a9c763b772220dba1  src/belege/eingang/gmail.py
- fp:d9031ddcef3e62d8eb4d10c77e15c9930d85d7a94001b27d4b926b08e7482b51  src/belege/eingang/linkabruf.py
- fp:15e0fa9c9bd567642d56dfd46d1b7d12d9346bdac11c2a00f2848a1a472f5ef4  src/belege/erkennung.py
- fp:45e0e050f2dc34bbe9b5bd8d0910f6de6d87d74b8db232315c2afd4ea1b232a3  src/belege/vorlage.py

## Verdict
**VERIFIED**

Runde 2: Wächter-Rennen, Fadenreste und Weiterleitung mit Restfrist nahe 0 ohne Befund.

## Geprüfte Dateien

- sha256:22dc7fe1b2d7b2e3c06aedccd6a1d65b6fac59a0da6d3e5643a8185405467d39  src/belege/cli.py
- sha256:c47830a306f2fc8d024120aac3d19a9f08db8216e9baeedf208416e1172f8d70  src/belege/eingang/gmail.py
- sha256:0b034eda63c5d4feedfd229389a37f54951177483071ec0fc062c5b75697a8a7  src/belege/eingang/linkabruf.py
- sha256:52e4c73d25dadab89d7ea49124be8deb981dd748ce98313d471b603a289fe33f  src/belege/erkennung.py
- sha256:c1a7ffa47eeaa3b2caf4e2e584741154f8fb06e7ccfe57b19822e85b2d5aa999  src/belege/vorlage.py

## Prüfbasis

- base: 0b4a2d09f3a35d174cda6b649ee8657e8e43fc19
- blob:c3cbd66c648c8f76e3d5e2b1828a71bdab95c8e3  src/belege/cli.py
- blob:e5263cb2f4379c9da81d57b7831d771544c5fab5  src/belege/eingang/gmail.py
- blob:d9e58feb57041dac4fdaa98fef3edea452d22b7b  src/belege/eingang/linkabruf.py
- blob:8a3436f21946d5e214a7a8f4827a5bced1524fe7  src/belege/erkennung.py
- blob:172859df15c3890f074a9bc1036839b3958d839a  src/belege/vorlage.py
- fp:e940ffcfbbd2b29f965620e3e7f97c8f72ff27d081be7418778f527c859e6cb7  src/belege/cli.py
- fp:6204ea53a51ad92d3d84cc9fb0356a35719a92451dd2e50a9c763b772220dba1  src/belege/eingang/gmail.py
- fp:d9031ddcef3e62d8eb4d10c77e15c9930d85d7a94001b27d4b926b08e7482b51  src/belege/eingang/linkabruf.py
- fp:15e0fa9c9bd567642d56dfd46d1b7d12d9346bdac11c2a00f2848a1a472f5ef4  src/belege/erkennung.py
- fp:45e0e050f2dc34bbe9b5bd8d0910f6de6d87d74b8db232315c2afd4ea1b232a3  src/belege/vorlage.py
