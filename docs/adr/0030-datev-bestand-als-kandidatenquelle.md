# ADR-0030: DATEV-Bestand als Kandidatenquelle der Recherche, Funde nur als Vorschlag „Beleg liegt bei DATEV“

- **Status:** gilt (Schritt 1c; `[recherche] aktiv = false` bis zur Messung, Einschalten in #178)
- **Datum:** 2026-12-27
- **Quelle:** Issue #176 (Epic #152), Spec `docs/specs/eingang/beleg-recherche-datev.md`; baut auf [ADR-0029](0029-belegrecherche-durch-claude.md) und [ADR-0002](0002-datev-bestand-nur-lernmaterial.md) auf, berührt [ADR-0008](0008-archiv-unveraenderbar.md)
- **Entscheidung von:** Betreiber (Anforderung „die Recherche findet auch Belege, die schon bei DATEV liegen“), Umsetzung Tech Lead

## Kontext

Ein großer Teil der Belege liegt schon bei DATEV (Bestandsordner `[erkennung] bestand`). Die Recherche aus ADR-0029 sieht nur Postfach und Merkliste. Die feste Regel `zuordnung.ordne_datev_zu` (#156) deckt Zahlungen, deren DATEV-Beleg eindeutig passt, schon ohne Modell; alle danach noch offenen Zahlungen bleiben ohne Hinweis auf einen DATEV-Beleg (Nulllinie). Der DATEV-Bestand ist nur Lernmaterial und kommt nie ins Archiv (ADR-0002).

## Entscheidung

- **Eigener Rest des Bestands:** Je Lauf einmal liest das Programm den Bestandsordner (rekursiv, ohne Dateien mit Punktnamen, jede Prüfsumme einmal). Dateien, deren Prüfsumme in `zuordnung`, in `datev_deckung` oder im Archiv-Index steht, fallen weg; nur für den Rest werden die Angaben gelesen. Unlesbare Dateien haben leere Angaben und werden kein Kandidat; eine eigene Texterkennung gibt es dafür nicht.
- **Auswahl je Zahlung:** Eine Bestandsdatei wird Kandidat, wenn Betrag (exakt oder umgerechnet), Rechnungsnummer oder Aussteller passen; der Tagesabstand allein reicht nicht. Höchstens 4 je Zahlung, höchster Deckel zuerst, hinter den Kandidaten aus Postfach und Merkliste (höchstens 12 wie bisher). Eine Datei, die auch als Mailanhang gefunden wurde, zählt nur dort.
- **Modell und Sicherheit unverändert:** Aufruf, Antwortformat, Deckel und Sicherheit = min(Einschätzung, Deckel) wie in ADR-0029. Dateitexte aus dem Bestand sind Daten, keine Anweisungen; sie gehen gekürzt (4000 Zeichen) wie Mailanhänge an Claude (Abo, ADR-0023). Eine Zahlung ohne Postfach-Kandidaten, aber mit DATEV-Kandidaten, geht zum Modell.
- **Fund nur als Vorschlag:** Zeile in `recherche` mit Quelle `datev`, Prüfsumme der Bestandsdatei, ohne Mail-Kennung und Teil; den nächsten Schritt setzt das Programm per Regel auf „Beleg liegt bei DATEV“. Nichts kommt ins Archiv, in `zuordnung`, `ohne_beleg`, Merkliste oder `datev_deckung`; der Bestandsordner wird nur gelesen. Die spätere Bestätigung (#198) führt zu einem Eintrag wie in `datev_deckung`, nie ins Archiv.
- **Kandidatenhash:** Die DATEV-Kandidaten gehen wie die übrigen in den Hash; ohne DATEV-Kandidaten bleibt er gleich, bestehende Zeilen werden nicht neu gefragt.
- **Keine neue Konfiguration:** Die Quelle ist an, wenn `[erkennung] bestand` gesetzt ist. Fehlt der Ordner oder ist er nicht lesbar, zählt das als ein Fehler (nur die Art im Protokoll, nie der Pfad), und Lauf und Messung gehen ohne DATEV-Quelle weiter.

## Messung

`belege recherche --messen` bekommt die Gruppe „DATEV“ neben „Regel-Paare“ und „von Hand“: Zahlungen aus `datev_deckung` (erledigte Ausgaben in EUR, neueste zuerst, höchstens N), wahre Prüfsumme ist die gedeckte Datei. Für die gemessene Zahlung zählt ihre eigene Deckung nicht als vergeben, die Deckungen aller anderen schon. Die Gegenprobe läuft ohne die wahre Datei (auch nicht als gleicher Mailanhang); jeder Fund ist ein Fehlgriff. Die Funde gehen in dieselben Bänder, dieselbe Regel-Spalte und dieselbe Schwellenregel wie in ADR-0029; die Ausgabe nennt nur Zahlen, und die Messung schreibt nichts. Auch „Regel-Paare“ und „von Hand“ sehen in der Messung die DATEV-Kandidaten wie der Lauf im Betrieb; ihre Zahlen können sich gegenüber #175 verschieben. Bevor die Quelle im Betrieb zählt, wird die Messung mit DATEV-Paaren auf dem Server gefahren; ins Issue kommt nur das Urteil in Worten.

## Alternative

DATEV-Belege weiter nur über die feste Regel (#156): sicher, aber Zahlungen, deren DATEV-Beleg keine Regel eindeutig erkennt, bleiben ohne Hinweis. DATEV-Funde direkt in `datev_deckung` schreiben: wäre eine Zuordnung ohne Bestätigung; verworfen. Eigene Texterkennung für Scans aus dem Bestand: mehr Treffer, aber eigener Aufwand und eigene Fehlerquelle; zurückgestellt, bis die Messung den Bedarf zeigt.

## Folgen

Für offene Ausgaben können Vorschläge „Beleg liegt bei DATEV“ entstehen, ohne dass etwas archiviert, zugeordnet oder angezeigt wird. Rechenzeit: Angaben des Bestandsrests werden je Lauf einmal gelesen; ist das zu langsam, folgt ein Cache als eigener Schritt. Scans ohne lesbaren Text werden nie Kandidat; die Messung zeigt das als „wahrer Beleg nicht unter Kandidaten“. Anzeige und Bestätigen folgen in #198, Einschalten in #178. Vor dem Einschalten muss der Funde-Kasten (#177) DATEV-Funde ohne Mail behandeln: Sie haben keine `mail_id` und würden sonst als Postfach-Fund erscheinen.

## Nachtrag #198: Anzeige und Bestätigen

DATEV-Funde der Stufe sicher oder mittel erscheinen im Kasten „Passt einer dieser Belege?“ mit dem Fundort „Beleg liegt bei DATEV“; sie sind an `quelle = datev` erkennbar und führen nie zu Gmail (auch ein Postfach-Fund ohne `mail_id` ergibt 404). „Ansehen“ liest die Datei über die Prüfsumme aus dem Bestandsordner (nie ein Pfad aus der Anfrage; fehlt sie: 410 `bestand`). „Zuordnen“ bestätigt nur: eine Zeile in `datev_deckung` mit Regel `manuell` (`Speicher.decke_einzeln`, eigene Schreib-Transaktion, nur Einfügen); Archiv, `zuordnung`, Merkliste und Bestandsordner bleiben unverändert. Ist die Zahlung oder die Datei schon vergeben, antwortet der Dienst mit 409 `vergeben`. Ein Fund fehlt, sobald seine Datei in `datev_deckung` oder `zuordnung` steht.

## Nachtrag 28.12.2026: gleiche Datei im Postfach zählt als DATEV-Datei (#369)

- **Entscheidung von:** Tech Lead (folgt aus ADR-0002, nichts aus dem DATEV-Bestand ins Archiv).
- **Kontext:** Eine Rechnung lag als Mailanhang im Postfach und identisch im DATEV-Bestand. Der Abruf ließ sie zu Recht
  aus („liegt schon in DATEV“), die Recherche führte sie aber als Postfach-Kandidaten. Ein „Zuordnen“ dieses Funds
  hätte die Datei aus Gmail ins Archiv gelegt.
- **Entscheidung:** Hat ein Mailanhang dieselbe Prüfsumme wie eine Datei aus dem eigenen Rest des Bestands, zählt er
  als diese DATEV-Datei (Quelle `datev`, ohne Mail-Kennung und Teil, nächster Schritt „Beleg liegt bei DATEV“).
  „Zuordnen“ bestätigt dann nur die Deckung. Die bisherige Regel „zählt nur dort“ (im Postfach) entfällt.
- **Alternative:** Postfach-Kandidat behalten und nur das Archivieren beim Zuordnen sperren; verworfen, weil die
  Zahlung dann gar nicht zu decken wäre. Kippen würde das, wenn DATEV-Belege doch ins Archiv sollen (ADR-0002).

## Nachtrag 29.12.2026: gedeckte Zahlung kommt nicht noch einmal ins Quartalspaket (#450)

- **Entscheidung von:** Tech Lead (folgt aus ADR-0002 und ADR-0013: was beim Steuerbüro liegt, geht nicht ein zweites Mal hin; ADR-0008: Archiv bleibt unverändert).
- **Kontext:** Das Quartalspaket entsteht je Archivbeleg, nicht je Zahlung. Ist eine Zahlung durch eine Datei aus dem
  DATEV-Bestand gedeckt und wird später ein Archivbeleg derselben Zahlung zugeordnet (etwa per Regel „name“), kam der
  Archivbeleg bisher als Buchung ins Paket, obwohl das Steuerbüro die Ausgabe schon hat.
- **Entscheidung:** Die Zuordnung entsteht weiter und bleibt erhalten; sie ist der Beleg dafür, dass der Archivbeleg zu
  einer schon gedeckten Zahlung gehört. Das Paket lässt einen Archivbeleg weg, dessen geltend zugeordnete Zahlungen alle
  in `datev_deckung` stehen (weder gebucht noch offen, wie „kein Beleg“). Ist nur ein Teil seiner Zahlungen gedeckt,
  bleibt er offen mit Grund „teils bei DATEV gedeckt“ und kommt nicht ins Paket, bis der Betreiber es klärt. Wurde
  der Beleg schon übergeben, nennt die Anleitung der nächsten Nachlieferung ihn mit „heute bei DATEV gedeckt“.
  Gelesen wird nur (`zuordnung.lies_datev_doppel`); Archiv, `zuordnung` und `datev_deckung` bleiben unverändert.
- **Alternative:** Die Zuordnung zu einer gedeckten Zahlung gar nicht erst entstehen lassen. Verworfen, weil das Paket
  je Beleg entsteht: der Archivbeleg bliebe ungebunden und käme trotzdem ins Paket, die Doppelung wäre dann nicht mehr
  erkennbar. Kippen würde die Entscheidung, wenn sich zeigt, dass solche Paare oft eine andere Rechnung desselben
  Lieferanten treffen (dann gehört der Beleg zu einer anderen, offenen Zahlung): dann zusätzlich gedeckte Zahlungen beim
  Zuordnen als vergeben behandeln.

## Nachtrag 31.12.2026: zugeordneter Beleg liegt bytegleich bei DATEV, die Zahlung ist erledigt (#499)

- **Entscheidung von:** Betreiber (was das Steuerbüro nachweislich hat, braucht keinen Handgriff), Regeln vom Tech Lead.
- **Kontext:** `datev_deckung` entsteht nur für Zahlungen ohne Beleg. War ein Archivbeleg schon zugeordnet und lag dieselbe
  Datei auch im DATEV-Bestand, wertete BuHa das nicht aus: Die Zahlung stand als „Nicht gebucht“ bei den Aufgaben
  ([ADR-0051](0051-ersetzen-zuruecknehmen-und-ohne-buchung-offen.md)), oder der Beleg kam ein zweites Mal ins Paket.
- **Entscheidung:** `zuordnen` hält die Prüfsummen des Bestands in `datev_datei` fest, nur ergänzend: Ein später leerer oder
  ausgetauschter Ordner führt nicht zu einer zweiten Buchung. Was BuHa selbst übergeben hat, zählt nicht dazu. Hat der
  geltend zugeordnete Beleg eine dieser Prüfsummen, ist die Zahlung wie eine gedeckte erledigt: keine Aufgabe, kein offener Punkt der Übergabe, keine Buchung, nicht im Paket. Das wird beim Lesen abgeleitet
  (`zuordnung._bei_datev`), nicht gespeichert; es gilt auch für bestehende Zuordnungen, und nach dem Lösen des Belegs ist die
  Zahlung wieder offen.
- **Schutz vor der falschen Zahlung:** Der Beleg zählt nur, wenn er nach den Regeln aus
  [ADR-0052](0052-abweichung-beim-zuordnen-bestaetigen.md) zu jeder seiner Zahlungen passt und nicht in `datev_deckung` schon eine
  andere deckt. Wurde das Paar ohne Rechnungsnummer und ohne Handgriff gefunden (über den Namen, einen
  Zahlungsdienst oder die Recherche), liegen Beleg und Zahlung höchstens 20 Tage auseinander: Sonst verdeckt die Abo-Rechnung des Vormonats, dass die jetzige fehlt. Höchstens 3 Tage neben der Zahlung darf die Zahlung bis zu
  25 % höher sein als der Beleg (Trinkgeld). Eine Sammelzahlung ist erst erledigt, wenn alle ihre Belege bei DATEV liegen; von Mail und Datei
  derselben Rechnung genügt eine.
- **Von Hand zugeordnet:** Was der Beleg nicht hergibt (kein Betrag, kein Datum, Währung ohne Kurs), hindert wie in ADR-0052
  nicht; der Betreiber hat die Zuordnung selbst getroffen. Hat BuHa das Paar ohne Rechnungsnummer selbst gefunden, muss der Betrag
  dagegen prüfbar sein, sonst bleibt die Zahlung offen.
- **Liegt dort, gehört aber nicht sicher zu einer Zahlung** (auch nach „Stimmt nicht“ ohne Zahlung): Der Beleg kommt trotzdem nicht noch einmal ins Paket, und die Anleitung kündigt ihn nicht als Nachlieferung an. Er bleibt in der Übergabe offen
  mit Grund „Liegt schon bei DATEV, gehört aber nicht sicher zu einer Zahlung.“, vor dem Startdatum bleibt die Zahlung bei den Aufgaben.
- **Alternative:** Eine Zeile in `datev_deckung` je solcher Zahlung schreiben. Verworfen: Die Zeile bliebe nach dem Lösen des Belegs
  stehen, und die Zahlung wäre still erledigt. Kippen würde das, wenn das Ableiten beim Lesen zu
  langsam wird. Eine feste Tagesgrenze für alle Paare: verworfen, weil spät bezahlte Rechnungen mit Rechnungsnummer im Zweck oder
  von Hand zugeordnete dann grundlos offen blieben.
