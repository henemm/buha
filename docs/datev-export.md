# DATEV-Export

`belege datev-export LISTE.toml -o ORDNER` erzeugt ein Paket für den Steuerberater:

| Datei | Inhalt |
|---|---|
| `EXTF_Buchungsstapel_<von>_<bis>.csv` | Buchungsstapel im DATEV-Format, je Buchung mit Beleglink `BEDI "GUID"` |
| `Belege_Eingang_…zip`, `Belege_Ausgang_…zip`, `Belege_Sonstige_…zip` | Belege mit `document.xml` (XML-Schnittstelle online), je Belegkreis ein ZIP |
| `ohne_Beleglink/` | Ausweichweg: derselbe Stapel ohne Beleglink, Belege als Einzeldateien |
| `ANLEITUNG_Steuerberater.txt` | Inhalt, Importschritte, offene Fragen |
| `Pruefsummen.txt` | SHA-256 aller Dateien des Pakets |

Vorlage für die Liste: [`beispiele/testexport.toml`](../beispiele/testexport.toml) (mit Musterbelegen
in `beispiele/belege/`). Für den echten Test die Musterbelege durch echte Belege aus Dezember 2026
ersetzen und die Angaben vom Steuerberater in `config.toml` unter `[datev]` eintragen; fehlen sie,
setzt der Export Platzhalter ein (Beraternummer 1001, Mandant 1, Bankkonto 1800) und sagt das.

## Formate

**Buchungsstapel (EXTF).** Versionsnummer 700, Datenkategorie 21, Formatversion 13. Kopfzeile mit
31 Feldern, Spaltenköpfe mit 125 Spalten (`src/belege/datev/spalten.py`), Semikolon, Windows-1252,
CRLF, Dezimalkomma, Belegdatum `TTMM`. Ein Stapel umfasst höchstens ein Wirtschaftsjahr.
Festschreibung = 0, damit der Steuerberater noch korrigieren kann. Jede Buchung trägt als
Zusatzinformation den SHA-256 ihres Belegs – so lässt sich jede Buchung in DATEV bis zum Original
im Archiv zurückverfolgen.

Buchungslogik (vereinfacht; Steuerbüros buchen häufig über Personenkonten): Bank an/von Gegenkonto. Ausgabe = Bankkonto im Haben, Einnahme = Bankkonto im Soll.

**Beleg-ZIP (XML-Schnittstelle online, document.xml Version 5.0).** Je Beleg ein `<document>` mit
`guid`, `type` (1 = Rechnungseingang, 2 = Rechnungsausgang) und einer `File`-Extension. Die GUID wird
aus dem SHA-256 des Belegs abgeleitet (UUID v5) – derselbe Beleg hat bei jedem Export dieselbe
GUID. Die Tests prüfen `document.xml` gegen das offizielle DATEV-Schema (`tests/xsd/`).

Quellen: Feldliste aus [ledermann/datev](https://github.com/ledermann/datev) (MIT, Stand 02/2026);
XSD-Schemas und Importablauf aus dem OCA-Modul
[datev_export_xml](https://github.com/OCA/l10n-germany/tree/16.0/datev_export_xml);
DATEV-Entwicklerdokumentation: developer.datev.de (von hier aus nicht abrufbar, vor dem
Produktivbetrieb gegenlesen).

**Neue Kreditoren (#376).** Die Anleitung eines Quartalspakets (`belege datev-uebergabe`) nennt im Abschnitt
„NEUE KREDITOREN“ vor dem Stapel jeden in BuHa angelegten Lieferanten (#374) mit Nummer und Namen, der nicht als
Lieferant im Kontoblatt steht und noch in keiner Übergabe genannt wurde. Die echte Übergabe hält die Genannten in
`uebergabe_lieferant` fest, eine Probe nicht. Einen DATEV-Stammdatensatz gibt es bewusst nicht, weil dessen Import
Kreditoren gleicher Nummer beim Steuerbüro überschreiben könnte
([ADR-0044](adr/0044-neue-kreditoren-nur-in-der-anleitung.md)).

## Offene Punkte (klärt der Test beim Steuerberater)

- **Weg A** setzt voraus, dass für den Mandanten die Belegablage in DATEV Unternehmen online
  aktiviert ist; der Upload läuft über DATEV Belegtransfer (kann der Steuerberater machen). Ob
  ZIPs, die nur Belegbilder (ohne Rechnungsdaten-XML) enthalten, dort mit unserer GUID ankommen,
  zeigt erst der Test. Berichte aus der DATEV-Community sind uneinheitlich.
- **Alternative**, falls Weg A scheitert: je Beleg zusätzlich ein Rechnungsdaten-XML
  (`Belegverwaltung_online_invoice_v050`, wie im OCA-Modul); DATEV erzeugt daraus
  Buchungsvorschläge. Deckt aber keine reinen Bank-/Sachkontenbuchungen und nicht alle
  § 13b-Fälle ab.
- **Steuerschlüssel und Konten**: aus den bisherigen Buchungen des Steuerberaters (DATEV-Kontoblatt) ableiten.
