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
