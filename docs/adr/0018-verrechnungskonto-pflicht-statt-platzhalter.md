# ADR-0018: Verrechnungskonto ist Pflicht, kein Platzhalter im Paket

- **Status:** gilt
- **Datum:** 2026-12-24
- **Quelle:** Issue #49 (Folge aus #29)
- **Entscheidung von:** Tech Lead (Vorgabe des Leitstands)

## Kontext

Fehlte `[datev] verrechnungskonto`, setzte das Quartalspaket den Platzhalter 1370 ein. In SKR04 ist 1370 aber das echte Konto „Durchlaufende Posten“; ein solches Paket würde auf ein bestehendes, falsches Konto buchen.

## Entscheidung

Kommt im Paket eine Zahlung „Privat (Gesellschafter)“ oder ein privat bezahlter Beleg vor und fehlt `[datev] verrechnungskonto`, bricht das Erzeugen mit einer klaren Meldung ab, die den fehlenden Eintrag nennt. Es entsteht kein Paket und keine Übergabe. Ohne solche Posten ändert sich nichts. Lieber kein Paket als ein falsch bebuchtes Konto.

## Folgen

Einrichtungen ohne den Eintrag müssen ihn setzen, bevor sie ein solches Paket erzeugen (auf dem Server seit #29 gesetzt: 3640). Die Web-Oberfläche zeigt bei diesem Abbruch die allgemeine Meldung „Das Paket ist nicht entstanden“.
