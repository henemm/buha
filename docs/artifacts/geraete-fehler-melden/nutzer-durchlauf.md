# Nutzer-Durchlauf #286 (2026-12-28T07:32:09Z, Stand 32ff917)

Lokaler Dienst (belege dienst, Wegwerf-Daten), Anmeldung über die Oberfläche per Code, Chromium und WebKit mit Helfer (sw.js). Danach ein nicht abgefangener Fehler und eine Ablehnung mit erfundenen Daten (Beleg-4711, max@beispiel.example, rechnung_2026.pdf, ?q=Geheimwort 12345), Seite neu geladen. App zeigt „Aufgaben – Alles erledigt“ wie sonst.

```
243855d7|1|start|{"fassung":null,"online":true,"installiert":false,"helfer":false}
243855d7|2|anfrage|{"pfad":"/api/texte/de","dauer":2,"ergebnis":200}
243855d7|3|anfrage|{"pfad":"/api/aufgaben","dauer":16,"ergebnis":401}
243855d7|4|anfrage|{"pfad":"/api/anmeldung/code","dauer":3,"ergebnis":200}
243855d7|5|anfrage|{"pfad":"/api/anmeldung/pruefen","dauer":3,"ergebnis":200}
243855d7|6|anfrage|{"pfad":"/api/aufgaben","dauer":2,"ergebnis":200}
243855d7|7|fehler|{"meldung":"Error: Probe Beleg-{n} an {adresse} {datei}","ort":null}
243855d7|8|ablehnung|{"meldung":"Ablehnung  {n}"}
243855d7|9|verborgen|{}
243855d7|10|start|{"fassung":"4e00b24f6a36f295","online":true,"installiert":false,"helfer":true}
243855d7|11|anfrage|{"pfad":"/api/texte/de","dauer":1,"ergebnis":200}
243855d7|12|anfrage|{"pfad":"/api/aufgaben","dauer":4,"ergebnis":200}
e077fef9|1|start|{"fassung":null,"online":true,"installiert":false,"helfer":false}
e077fef9|2|anfrage|{"pfad":"/api/texte/de","dauer":2,"ergebnis":200}
e077fef9|3|anfrage|{"pfad":"/api/aufgaben","dauer":1,"ergebnis":401}
e077fef9|4|anfrage|{"pfad":"/api/anmeldung/code","dauer":42,"ergebnis":200}
e077fef9|5|anfrage|{"pfad":"/api/anmeldung/pruefen","dauer":16,"ergebnis":200}
e077fef9|6|anfrage|{"pfad":"/api/aufgaben","dauer":1,"ergebnis":200}
e077fef9|7|fehler|{"meldung":"Uncaught Error: Probe Beleg-{n} an {adresse} {datei}","ort":null}
e077fef9|8|ablehnung|{"meldung":"Ablehnung  {n}"}
e077fef9|9|verborgen|{}
e077fef9|10|start|{"fassung":"4e00b24f6a36f295","online":true,"installiert":false,"helfer":true}
e077fef9|11|anfrage|{"pfad":"/api/texte/de","dauer":2,"ergebnis":200}
```

Zeilen mit 4711, @, ?, Geheimwort oder rechnung: 0

## Wiederholung nach Hauptstand-Merge (2026-12-28T09:53:53Z, Stand 2726260, Fassung ca3acbb13afb6f99)

Gleicher Ablauf in Chromium (Anmeldung per Code, erfundener Fehler und Ablehnung, Seite neu geladen). App zeigt „Alles erledigt“ wie sonst; „Was ist neu“ zeigt die Spur-Notiz oben (adversary-screenshot.png). Beim Dienst:

```
c37cb993|1|start|{"fassung":null,"online":true,"installiert":false,"helfer":false}
c37cb993|2|anfrage|{"pfad":"/api/texte/de","dauer":1,"ergebnis":200}
c37cb993|3|anfrage|{"pfad":"/api/aufgaben","dauer":1,"ergebnis":401}
c37cb993|4|anfrage|{"pfad":"/api/anmeldung/code","dauer":38,"ergebnis":200}
c37cb993|5|anfrage|{"pfad":"/api/anmeldung/pruefen","dauer":9,"ergebnis":200}
c37cb993|6|anfrage|{"pfad":"/api/aufgaben","dauer":1,"ergebnis":200}
c37cb993|7|fehler|{"meldung":"Uncaught Error: Probe Beleg-{n} an {adresse} {datei}","ort":null}
c37cb993|8|ablehnung|{"meldung":"Ablehnung  {n}"}
c37cb993|9|verborgen|{}
c37cb993|10|start|{"fassung":"ca3acbb13afb6f99","online":true,"installiert":false,"helfer":true}
c37cb993|11|anfrage|{"pfad":"/api/texte/de","dauer":1,"ergebnis":200}
```

## Wiederholung nach Merge mit #317 (2026-12-28T10:41:35Z, Stand 3157ce6, Fassung 8afe15022a21b856)

Gleicher Ablauf in Chromium. App zeigt „Alles erledigt“ wie sonst; „Was ist neu“ zeigt die Spur-Notiz (jetzt Nummer 11) oben. Beim Dienst:

```
cf29e8e4|1|start|{"fassung":null,"online":true,"installiert":false,"helfer":false}
cf29e8e4|2|anfrage|{"pfad":"/api/texte/de","dauer":1,"ergebnis":200}
cf29e8e4|3|anfrage|{"pfad":"/api/aufgaben","dauer":1,"ergebnis":401}
cf29e8e4|4|anfrage|{"pfad":"/api/anmeldung/code","dauer":35,"ergebnis":200}
cf29e8e4|5|anfrage|{"pfad":"/api/anmeldung/pruefen","dauer":2,"ergebnis":200}
cf29e8e4|6|anfrage|{"pfad":"/api/aufgaben","dauer":1,"ergebnis":200}
cf29e8e4|7|fehler|{"meldung":"Uncaught Error: Probe Beleg-{n} an {adresse} {datei}","ort":null}
cf29e8e4|8|ablehnung|{"meldung":"Ablehnung  {n}"}
cf29e8e4|9|verborgen|{}
cf29e8e4|10|start|{"fassung":"8afe15022a21b856","online":true,"installiert":false,"helfer":true}
cf29e8e4|11|anfrage|{"pfad":"/api/texte/de","dauer":2,"ergebnis":200}
```

## Wiederholung nach Merge mit #336 (2026-12-28T10:59:04Z, Stand d297ab4, Fassung 258a45576892099d)

Gleicher Ablauf in Chromium. App zeigt „Alles erledigt“ wie sonst. Beim Dienst:

```
8a790d5b|1|start|{"fassung":null,"online":true,"installiert":false,"helfer":false}
8a790d5b|2|anfrage|{"pfad":"/api/texte/de","dauer":1,"ergebnis":200}
8a790d5b|3|anfrage|{"pfad":"/api/aufgaben","dauer":1,"ergebnis":401}
8a790d5b|4|anfrage|{"pfad":"/api/anmeldung/code","dauer":35,"ergebnis":200}
8a790d5b|5|anfrage|{"pfad":"/api/anmeldung/pruefen","dauer":3,"ergebnis":200}
8a790d5b|6|anfrage|{"pfad":"/api/aufgaben","dauer":2,"ergebnis":200}
8a790d5b|7|fehler|{"meldung":"Uncaught Error: Probe Beleg-{n} an {adresse} {datei}","ort":null}
8a790d5b|8|ablehnung|{"meldung":"Ablehnung  {n}"}
8a790d5b|9|verborgen|{}
8a790d5b|10|start|{"fassung":"258a45576892099d","online":true,"installiert":false,"helfer":true}
8a790d5b|11|anfrage|{"pfad":"/api/texte/de","dauer":3,"ergebnis":200}
```
