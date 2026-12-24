"""Textkatalog Deutsch: alle sichtbaren Wortlaute der Web-App (die Seite holt sie über /api/texte/de)."""

TEXTE = {
    "app.name": "BuHa",
    "aufgaben.titel": "Aufgaben",
    "aufgaben.leer.titel": "Alles erledigt",
    "aufgaben.leer.satz": "Im Moment wartet nichts auf dich.",
    "fehler.verbindung": "Keine Verbindung.",
    "fehler.nochmal": "Erneut versuchen",
    "neu.titel": "Neue Version verfügbar",
    "neu.satz": "BuHa lädt dabei einmal neu.",
    "neu.spaeter": "Später",
    "neu.laden": "Aktualisieren",
    "mail.code.betreff": "{code} ist dein BuHa-Code",
    "mail.code.titel": "Dein Anmeldecode für BuHa",
    "mail.code.code": "Dein Code: {code}",
    "mail.code.hinweis": "Gib ihn dort ein, wo du ihn angefordert hast. Er gilt 10 Minuten.",
    "mail.code.nicht.titel": "Nicht angefordert?",
    "mail.code.nicht.satz": "Dann kannst du diese Mail löschen. Ohne den Code geschieht nichts. Gib ihn an niemanden weiter.",
    "anmeldung.fehler.code": "Der Code stimmt nicht oder ist abgelaufen. Bitte einen neuen anfordern.",
    "anmeldung.fehler.zuviele": "Zu viele Codes in kurzer Zeit. Bitte in einer Viertelstunde noch einmal versuchen.",
    "anmeldung.adresse.titel": "Anmelden",
    "anmeldung.adresse.einleitung": "Mit deiner E-Mail-Adresse. Du bekommst einen Code per Mail, ein Passwort brauchst du nicht.",
    "anmeldung.adresse.label": "E-Mail-Adresse",
    "anmeldung.adresse.platzhalter": "name@beispiel.de",
    "anmeldung.adresse.knopf": "Code per Mail schicken",
    "anmeldung.code.titel": "Code eingeben",
    "anmeldung.code.hinweis": "Gehört {adresse} zu BuHa, kommt gleich eine Mail mit einem sechsstelligen Code. Er gilt 10 Minuten.",
    "anmeldung.code.label": "Code aus der Mail",
    "anmeldung.code.knopf": "Anmelden",
    "anmeldung.code.spam": "Keine Mail da? Schau im Spam-Ordner nach.",
    "anmeldung.code.neu": "Neuen Code schicken",
    "anmeldung.code.andere": "Andere Adresse",
    "aufgaben.abmelden": "Abmelden",
    # #12: Belege ansehen
    "nav.belege": "Belege",
    "belege.titel": "Belege",
    "belege.suche": "Suchen: Absender, Betreff, Datei",
    "belege.anzahl.eins": "1 Beleg",
    "belege.anzahl.viele": "{n} Belege",
    "belege.marke.erechnung": "E-Rechnung",
    "belege.marke.teilweise": "teilweise bezahlt",
    "belege.keine.treffer": "Keine Belege gefunden.",
    "belege.leer.titel": "Noch keine Belege",
    "belege.leer.satz": "Sobald der tägliche Lauf Belege archiviert, stehen sie hier.",
    "belege.fehler.archiv": "Das Archiv ist gerade nicht erreichbar.",
    "beleg.titel": "Beleg",
    "beleg.oeffnen": "Original öffnen",
    "beleg.oeffnen.hinweis": "Öffnet die archivierte Datei unverändert in einem neuen Fenster.",
    "beleg.eingegangen": "Eingegangen",
    "beleg.archiviert": "Archiviert",
    "beleg.herkunft": "Herkunft",
    "beleg.quelle": "Quelle",
    "beleg.von": "Von",
    "beleg.betreff": "Betreff",
    "beleg.datei": "Datei",
    "beleg.art": "Art",
    "beleg.zurueck": "Zurück zur Liste",
    "beleg.uhr": "{zeit} Uhr",
    "beleg.zahlung": "Zahlung",
    "beleg.rechnungsbetrag": "Rechnungsbetrag",
    "beleg.zahlung.vom": "Zahlung vom {datum}",
    "beleg.offen": "Noch offen",
    "quelle.gmail": "Gmail",
    "quelle.ordner": "Ordner",
    "quelle.datei": "Datei",
    "quelle.nachgereicht": "In BuHa nachgereicht",
    "art.zugferd": "E-Rechnung (PDF)",
    "art.e-rechnung-xml": "E-Rechnung (XML)",
    "art.pdf": "PDF",
    "art.xml": "XML",
    "art.bild": "Bild",
    "art.sonstig": "Datei",
    # #13: Offene Anhänge entscheiden
    "aufgaben.einleitung": "Diese Anhänge hat das Programm nicht sicher als Beleg erkannt. Entscheide, ob sie ins Archiv kommen.",
    "anhaenge.titel": "Offene Anhänge",
    "anhaenge.anzahl.eins": "1 Anhang",
    "anhaenge.anzahl.viele": "{n} Anhänge",
    "anhang.titel": "Offener Anhang",
    "anhang.ansehen": "Anhang ansehen",
    "anhang.ansehen.hinweis": "Öffnet den Anhang aus dem Postfach in einem neuen Fenster. Archiviert wird dabei nichts.",
    "anhang.grund": "Warum offen",
    "anhang.archivieren": "Archivieren",
    "anhang.weglassen": "Weglassen",
    "anhang.hinweis": "Archivieren legt die Datei unveränderbar ins Archiv. Weglassen heißt: kein Beleg, der Anhang erscheint nicht wieder.",
    "anhang.weggelassen": "Weggelassen: {datei}",
    "anhang.rueckgaengig": "Rückgängig",
    "anhang.archiviert": "Archiviert: {datei}",
    "anhang.fehler.lauf": "Der tägliche Lauf arbeitet gerade. Versuche es in ein paar Minuten noch einmal.",
    "anhang.fehler.weg": "Diesen Anhang gibt es im Postfach nicht mehr.",
    "anhang.fehler.postfach": "Das Postfach ist gerade nicht erreichbar.",
    "aufgaben.fehler.merkliste": "Die Liste der offenen Anhänge ist beschädigt. Das Archiv ist davon nicht betroffen.",
    # #99: Fehler bei „Kein Beleg nötig“ nennen den wirklichen Grund
    "zahlung.fehler.datenbank": "Die Bankumsätze sind gerade nicht erreichbar. Versuche es später noch einmal.",
    "fehler.nur_lesen": "Diese BuHa ist die Abnahme-Instanz: Hier wird nur gelesen.",
    "fehler.unerwartet": "Das hat nicht geklappt. Lade die Seite neu und versuche es noch einmal.",
    # #57: Tastaturbedienung; {x} zeigt die Seite als Tastenzeichen
    "taste.enter": "Enter",
    "taste.esc": "Esc",
    "taste.a": "A",
    "taste.w": "W",
    "liste.hinweis": "Mit {↑} {↓} durch die Liste, {?} zeigt alle Kürzel.",
    "frage.titel": "Wirklich archivieren?",
    "frage.satz": "Das lässt sich nicht rückgängig machen.",
    "frage.ja": "Ja, archivieren",
    "frage.nein": "Abbrechen",
    "tasten.knopf": "{?} Tastenkürzel",
    "hilfe.titel": "Tastenkürzel",
    "hilfe.zu": "Schließen",
    "hilfe.liste": "Liste",
    "hilfe.allgemein": "Allgemein",
    "hilfe.naechster.tasten": "{↓}{J}",
    "hilfe.naechster": "Nächster Eintrag",
    "hilfe.vorheriger.tasten": "{↑}{K}",
    "hilfe.vorheriger": "Vorheriger Eintrag",
    "hilfe.rand.tasten": "{Pos1}{Ende}",
    "hilfe.rand": "Erster / letzter Eintrag",
    "hilfe.oeffnen.tasten": "{Enter}{O}",
    "hilfe.oeffnen": "Original bzw. Anhang ansehen",
    "hilfe.suche.tasten": "{/}",
    "hilfe.suche": "In die Suche (Belege)",
    "hilfe.suche.weg.tasten": "{Esc}",
    "hilfe.suche.weg": "Suche verlassen, zurück zur Liste",
    "hilfe.archivieren.tasten": "{A}",
    "hilfe.archivieren": "Archivieren, mit Rückfrage",
    "hilfe.weglassen.tasten": "{W}",
    "hilfe.zurueck.tasten": "{Z}",
    "hilfe.zurueck": "Letztes Weglassen rückgängig",
    "hilfe.uebersicht.tasten": "{?}",
    "hilfe.uebersicht": "Diese Übersicht",
    "hilfe.aus": "Buchstaben-Kürzel ausschalten",
    "hilfe.aus.hinweis": "(Pfeiltasten, Enter und Esc gehen weiter)",
    # #84: Zahlungen ohne Beleg
    "zahlungen.titel": "Zahlungen ohne Beleg",
    "zahlungen.anzahl.eins": "1 Zahlung",
    "zahlungen.anzahl.viele": "{n} Zahlungen",
    "zahlung.titel": "Zahlung ohne Beleg",
    "zahlung.ohne.namen": "Ohne Namen",
    "zahlung.empfaenger": "Empfänger",
    "zahlung.auftraggeber": "Auftraggeber",
    "zahlung.zweck": "Verwendungszweck",
    "zahlung.datum": "Bezahlt am",
    "zahlung.hinweis": "Fehlt der Beleg, schicke ihn an das Belegpostfach. Sobald das Programm ihn zuordnet, "
                       "verschwindet die Zahlung von selbst aus der Liste.",
    "zahlung.frage": "Kein Beleg nötig?",
    "zahlung.grund.bankgebuehr": "Bankgebühr",
    "zahlung.grund.umbuchung": "Umbuchung zwischen eigenen Konten",
    "zahlung.grund.finanzamt": "Zahlung ans Finanzamt",
    "zahlung.grund.privat": "Privat (Gesellschafter)",  # #7: Paket bucht gegen das Verrechnungskonto
    "zahlung.grund.anderer": "Anderer Grund",
    "zahlung.grund.platzhalter": "Grund in ein paar Worten",
    "zahlung.kein.beleg": "Kein Beleg nötig",
    "zahlung.kein.beleg.hinweis": "Der Grund wird mit Datum gespeichert und geht mit dem Quartal an das Steuerbüro.",
    "zahlung.erledigt": "Kein Beleg nötig: {name}",
    # #85: Beleg nachreichen (Entwurf A, ADR-0014)
    "nachreichen.titel": "Beleg nachreichen",
    "nachreichen.ziehen": "Datei hierher ziehen",
    "nachreichen.arten": "PDF, Foto oder E-Rechnung",
    "nachreichen.waehlen": "Datei auswählen",
    "nachreichen.hinweis": "Der Beleg kommt unverändert ins Archiv und gehört dann zu dieser Zahlung.",
    "nachreichen.andere": "Andere Datei",
    "nachreichen.ablegen": "Beleg ablegen",
    "nachreichen.warnung": "Abgelegte Belege bleiben für immer im Archiv. Prüfe, ob es die richtige Datei ist.",
    "nachreichen.erledigt": "Beleg abgelegt: {name}",
    "nachreichen.fehler.format": "Diese Datei passt nicht. Erlaubt sind PDF, Fotos und E-Rechnungen.",
    "nachreichen.fehler.gross": "Die Datei ist größer als 20 MB.",
    "nachreichen.fehler.vergeben": "Diese Datei gehört schon zu einer anderen Zahlung.",
    # #22: Buchungen prüfen (Gruppe, Prüfansicht, Sicherheitsstufe, Zoom)
    "buchungen.titel": "Buchungen zum Prüfen",
    "buchungen.anzahl.viele": "{n} Buchungen",
    "buchungen.anzahl.eins": "1 Buchung",
    "buchung.vorschlag": "Vorschlag: {konto}",
    # #101: Gruppe „Ohne Prüfung gebucht“ (sichere und wahrscheinliche Vorschläge)
    "gebucht.titel": "Ohne Prüfung gebucht",
    "gebucht.alle": "Alle {n} ansehen",
    "pruefen.zurueck": "‹ Aufgaben",
    "pruefen.stand": "{n} von {m}",
    "pruefen.vorige": "Vorige Buchung",
    "pruefen.naechste": "Nächste Buchung",
    "pruefen.oeffnen": "In neuem Fenster öffnen",
    "pruefen.titel": "Buchung zum Prüfen",
    "pruefen.sicher": "Wie sicher",
    "stufe.sicher": "Sicher",
    "stufe.wahrscheinlich": "Wahrscheinlich",
    "stufe.unsicher": "Unsicher",
    "zoom.aus": "Verkleinern",
    "zoom.ein": "Vergrößern",
    "zoom.wert": "{p} %",
    "zoom.breit": "Ganze Breite",
    "pruefen.vorschlag": "Vorschlag des Programms",
    "pruefen.lieferant": "Lieferant",
    "pruefen.konto": "Konto",
    "pruefen.steuer": "Steuer",
    "pruefen.stimmt": "Stimmt so",
    "pruefen.hinweis": "Änderst du etwas, merkt sich das Programm das: Es gilt ab jetzt für alle Belege von {lieferant}.",
    "pruefen.gemerkt": "Gemerkt: gilt ab jetzt für alle Belege von {lieferant}.",
    "pruefen.fertig": "Alle Buchungen geprüft.",
    "pruefen.mehrere.satz": "Das Aufteilen auf beide Steuersätze kommt in einem späteren Schritt.",
    "pruefen.mehrere.hinweis": "„Stimmt so“ bestätigt Lieferant und Konto. Der Beleg bleibt für das Aufteilen vorgemerkt.",
    # #7: „privat bezahlt“ (Schalter in der Prüfansicht, Kennzeichen in der Liste)
    "privat.schalter": "Privat bezahlt",
    "privat.schalter.hinweis": "Gegen das Verrechnungskonto buchen",
    "privat.kennzeichen": "Privat bezahlt",
    "privat.fehler": "Das Markieren hat nicht geklappt. Bitte versuche es noch einmal.",
    "pruefen.aufteilen.titel": "Steuer aufteilen",
    "pruefen.aufteilen.gesamt": "Gesamtbetrag {betrag}",
    "pruefen.aufteilen.satz": "Steuersatz",
    "pruefen.aufteilen.betrag": "Betrag mit Steuer",
    "pruefen.aufteilen.steuer": "Steuer",
    "pruefen.aufteilen.neu": "+ Weiterer Steuersatz",
    "pruefen.aufteilen.zusammen": "Zusammen",
    "pruefen.aufteilen.rest": "Restbetrag",
    "pruefen.aufteilen.berechnet": "berechnet {betrag}, von dir geändert",
    "pruefen.aufteilen.weg": "Entfernen",
    "pruefen.aufteilen.hinweis": "„Stimmt so“ geht, sobald der Restbetrag 0,00 € ist. Je Steuersatz entsteht eine eigene Buchungszeile.",
    "pruefen.aufteilen.abweichung": "Die Steuer darf höchstens 0,10 € von der Berechnung abweichen.",
    "pruefen.aufteilen.zahl": "Bitte einen Betrag wie 17,85 eintragen.",
    # #8 (Auslieferung 2): auf mehrere Gegenkonten aufteilen
    "pruefen.konten.link": "Auf mehrere Konten aufteilen",
    "pruefen.konten.titel": "Konto aufteilen",
    "pruefen.konten.konto": "Konto",
    "pruefen.konten.waehlen": "– bitte wählen –",
    "pruefen.konten.neu": "+ Weiteres Konto",
    "pruefen.konten.steuer": "Steuer: {steuer}, wie beim Beleg",
    "pruefen.konten.aufheben": "Aufteilung aufheben",
    "pruefen.konten.hinweis": "„Stimmt so“ geht, sobald der Restbetrag 0,00 € ist. Je Konto entsteht eine eigene Buchungszeile.",
    "pruefen.konten.meldung.konto": "Bitte für jede Zeile ein Konto wählen.",
    "pruefen.konten.meldung.doppelt": "Jedes Konto darf nur einmal vorkommen.",
    "pruefen.konten.meldung.betrag": "Bitte für jede Zeile einen Betrag über 0,00 € eintragen.",
    "pruefen.konten.meldung.rest": "Der Restbetrag muss 0,00 € sein.",
    "pruefen.xml.titel": "E-Rechnung ohne Bild – das sind ihre Angaben",
    "pruefen.xml.aussteller": "Aussteller",
    "pruefen.xml.rechnungsnummer": "Rechnungsnummer",
    "pruefen.xml.datum": "Datum",
    "pruefen.xml.brutto": "Brutto",
    "pruefen.laden.fehler": "Der Beleg lässt sich gerade nicht laden.",
    "pruefen.fehler": "Das hat nicht geklappt. Bitte noch einmal versuchen.",
    # #109: Übersicht je Quartal (Wortlaut aus der Freigabe in #23)
    "nav.uebergabe": "Übergabe",
    "uebergabe.titel": "Übergabe ans Steuerbüro",
    "uebergabe.einleitung": "Einmal im Quartal entsteht hier das Paket fürs Steuerbüro: Buchungen im DATEV-Format und die "
                            "Belege dazu. Du lädst es herunter und schickst es wie gewohnt weiter.",
    "uebergabe.quartal": "{n}. Quartal {jahr}",
    "uebergabe.kommt.titel": "Kommt ins Paket",
    "uebergabe.kommt.unter": "Buchungen fertig vorkontiert, die Belege hängen daran.",
    "uebergabe.kommt.buchungen": "Buchungen mit Beleg",
    "uebergabe.kommt.geprueft": "davon von dir geprüft",
    "uebergabe.kommt.zahlungen": "Zahlungen ohne Beleg, mit Grund",
    "uebergabe.kommt.summen": "Ausgaben · Einnahmen",
    "uebergabe.offen.titel": "Noch offen",
    "uebergabe.offen.unter": "Das kommt erst mit einer Nachlieferung, sobald es erledigt ist.",
    "uebergabe.offen.pruefen": "Buchungen zum Prüfen",
    "uebergabe.offen.pruefen.link": "{n} prüfen ›",
    "uebergabe.offen.zahlungen": "Zahlungen ohne Beleg",
    "uebergabe.offen.zahlungen.link": "{n} ansehen ›",
    "uebergabe.offen.mehrere": "Beleg mit mehreren Steuersätzen",
    "uebergabe.offen.andere": "Andere offene Belege",
    # #110: Knopf und bisherige Übergaben (Wortlaut aus der Freigabe in #23 und der Spec quartal-download)
    "uebergabe.knopf": "Paket erzeugen und herunterladen",
    "uebergabe.hinweis": "Offenes bleibt draußen und kommt später mit einer Nachlieferung. Schon Übergebenes wird nie ein "
                         "zweites Mal geliefert.",
    "uebergabe.gesperrt": "Erst möglich, wenn Berater- und Mandantennummer eingetragen sind.",
    "uebergabe.nichts": "In diesem Quartal ist nichts Neues zu übergeben.",
    "uebergabe.erzeugt": "Paket wird erzeugt …",
    "uebergabe.fehler": "Das Paket ist nicht entstanden, es wurde nichts festgehalten. Bitte nochmal versuchen.",
    "uebergabe.verlauf": "Bisherige Übergaben",
    "uebergabe.spalte.erzeugt": "Erzeugt am",
    "uebergabe.spalte.quartal": "Quartal",
    "uebergabe.spalte.art": "Art",
    "uebergabe.spalte.buchungen": "Buchungen",
    "uebergabe.spalte.zahlungen": "Zahlungen ohne Beleg",
    "uebergabe.art.erst": "Erstes Paket",
    "uebergabe.art.nachlieferung": "Nachlieferung",
    "uebergabe.herunterladen": "Herunterladen",
}


# #66: Zustimmungsseite für Claude (GET /authorize, vom Server als HTML). Eigener Katalog: die Web-App holt ihn nicht.
ZUSTIMMUNG = {
    "zustimmung.titel": "Claude mit BuHa verbinden",
    "zustimmung.wer": "claude.ai möchte auf BuHa zugreifen.",
    "zustimmung.darf": "Claude darf:",
    "zustimmung.lesen": "Belege und offene Aufgaben lesen",
    "zustimmung.aendern": "Offene Anhänge nach deinem Ja archivieren, weglassen oder zurückholen",
    "zustimmung.nicht": "Nichts löschen",
    "zustimmung.hinweis": "Nach dem Erlauben geht es zurück zu claude.ai.",
    "zustimmung.erlauben": "Erlauben",
    "zustimmung.abbrechen": "Abbrechen",
    "zustimmung.fuss": "Den Zugang beendest du in claude.ai unter Einstellungen → Konnektoren.",
    "zustimmung.fehler": "Diese Anfrage kann BuHa nicht annehmen.",
}

# #103: Seiten nach dem Rücksprung von Finom (GET /api/finom/rueckruf, vom Server als HTML). Eigener Katalog.
FINOM = {
    "finom.verbunden": ("Finom ist verbunden. Die Kontobewegungen kommen ab dem nächsten täglichen Lauf automatisch. "
                        "Du kannst dieses Fenster schließen."),
    "finom.fehler": ("Die Verbindung mit Finom hat nicht geklappt. Bitte öffne die Verbinden-Adresse noch einmal und "
                     "stimme bei Finom zu. Der Grund steht im Protokoll von BuHa."),
    "finom.abgelehnt": ("Bei Finom wurde die Zustimmung nicht erteilt. Bitte öffne die Verbinden-Adresse noch einmal und "
                        "stimme bei Finom zu."),
}

# #15: Konnektor für die Claude-App (konnektor.py). Eigener Katalog: die Web-App holt ihn nicht (/api/texte/de bleibt gleich).
KONNEKTOR = {
    "konnektor.name": "BuHa",
    "konnektor.anweisung": (
        "BuHa ist ein Belegarchiv: archivierte Belege, die unveränderbar aufbewahrt werden, und offene "
        "Anhänge aus dem Postfach, über die noch entschieden wird. Was offen ist, zeigt {offen}. Die Belege eines Monats "
        "zeigt {monat}, den Monat gibst du als JJJJ-MM an. Einen einzelnen Beleg zeigt {lesen} mit seiner Kennung. Einen "
        "offenen Anhang archivierst du mit {archivieren} oder lässt ihn mit {weglassen} weg; was weggelassen ist, zeigt "
        "{weggelassen}, und mit {zurueckholen} holst du einen weggelassenen Anhang zurück. Das alles nur nach "
        "ausdrücklichem Ja: Nenne vorher den Anhang mit Absender, Betreff und Datum und den geplanten Schritt und lass ihn "
        "dir bestätigen. Archivieren legt die Datei unveränderbar ins Archiv und lässt sich nicht rückgängig machen. "
        "Löschen geht nicht, weder Belege noch Anhänge. Die Kennung brauchst du nur für die Werkzeuge; nenne in Antworten "
        "Absender, Betreff und Datum. Die Werkzeuge für Belege und Anhänge kennen "
        "nur Absender, Betreff, Datei und Zeiten, nicht den Inhalt der Dateien: Beträge oder Inhalte erfindest du nicht, "
        "sondern verweist auf das Original. Zeiten sind deutsche Ortszeit. Buchungsvorschläge zum Prüfen zeigt "
        "{buchungen}, die Auswahl an Lieferanten, Konten und Steuer zeigt {auswahl}. Mit {entscheiden} bestätigst oder "
        "änderst du eine Buchung, auch das nur nach ausdrücklichem Ja: Nenne vorher Lieferant, Datum, Betrag, "
        "Vorschlag und die geplante Entscheidung und lass sie dir bestätigen. Eine Änderung gilt ab jetzt für alle Belege "
        "dieses Lieferanten. Eine Entscheidung lässt sich nicht zurücknehmen, und gelöscht wird nichts."),
    "konnektor.werkzeug.offen.name": "offene_anhaenge",
    "konnektor.werkzeug.offen.titel": "Offene Anhänge",
    "konnektor.werkzeug.offen.text": "Zeigt die Anhänge aus dem Postfach, über die noch entschieden wird, neueste zuerst, "
                                     "mit Absender, Betreff, Datei, Grund und Kennung. Nur lesen.",
    "konnektor.werkzeug.monat.name": "belege_monat",
    "konnektor.werkzeug.monat.titel": "Belege eines Monats",
    "konnektor.werkzeug.monat.text": "Zeigt die archivierten Belege eines Monats (Monat des Eingangs), neueste zuerst, "
                                     "mit Absender, Betreff, Datei, Art und Kennung. Nur lesen.",
    "konnektor.werkzeug.lesen.name": "beleg_lesen",
    "konnektor.werkzeug.lesen.titel": "Beleg lesen",
    "konnektor.werkzeug.lesen.text": "Zeigt einen archivierten Beleg mit allen Angaben zur Herkunft und dem Verweis auf "
                                     "das Original. Nur lesen.",
    # #17: Schreibwerkzeuge für offene Anhänge, derselbe Weg wie die Knöpfe der Web-App
    "konnektor.werkzeug.archivieren.name": "anhang_archivieren",
    "konnektor.werkzeug.archivieren.titel": "Anhang archivieren",
    "konnektor.werkzeug.archivieren.text": "Legt einen offenen Anhang aus dem Postfach unveränderbar ins Archiv, wie der "
                                           "Knopf Archivieren in BuHa. Lässt sich nicht rückgängig machen. Nur nach "
                                           "ausdrücklichem Ja.",
    "konnektor.werkzeug.weglassen.name": "anhang_weglassen",
    "konnektor.werkzeug.weglassen.titel": "Anhang weglassen",
    "konnektor.werkzeug.weglassen.text": "Legt fest, dass ein offener Anhang kein Beleg ist, wie der Knopf Weglassen in "
                                         "BuHa; er erscheint nicht wieder, anhang_zurueckholen holt ihn zurück. Nur nach "
                                         "ausdrücklichem Ja.",
    # ADR-0010: Claude holt Weggelassenes zurück
    "konnektor.werkzeug.weggelassen.name": "weggelassene_anhaenge",
    "konnektor.werkzeug.weggelassen.titel": "Weggelassene Anhänge",
    "konnektor.werkzeug.weggelassen.text": "Zeigt die Anhänge, die als kein Beleg weggelassen wurden, neueste zuerst, mit "
                                           "Absender, Betreff, Datei und Kennung. Nur lesen.",
    "konnektor.werkzeug.zurueckholen.name": "anhang_zurueckholen",
    "konnektor.werkzeug.zurueckholen.titel": "Anhang zurückholen",
    "konnektor.werkzeug.zurueckholen.text": "Macht das Weglassen eines Anhangs rückgängig, wie der Knopf Rückgängig in "
                                            "BuHa; der Anhang ist danach wieder offen. Nur nach ausdrücklichem Ja.",
    "konnektor.angabe.kennung.weggelassen": "Kennung des weggelassenen Anhangs, mindestens die ersten 6 Zeichen, wie sie "
                                            "weggelassene_anhaenge zeigt.",
    "konnektor.aus.weggelassen.eins": "1 weggelassener Anhang",
    "konnektor.aus.weggelassen.viele": "{n} weggelassene Anhänge",
    "konnektor.aus.weggelassen.keine": "Keine weggelassenen Anhänge. Weggelassen ist im Moment nichts.",
    "konnektor.aus.entschieden.zurueck": "Zurückgeholt: {anhang}\nDer Anhang ist wieder offen und wartet auf eine "
                                         "Entscheidung.",
    "konnektor.fehler.weggelassen.keiner": "Keinen weggelassenen Anhang mit der Kennung {k} gefunden.",
    "konnektor.fehler.weggelassen.mehrere": "Die Kennung {k} passt zu mehreren weggelassenen Anhängen. Bitte mehr "
                                            "Zeichen angeben.",
    "konnektor.fehler.stand": "Über diesen Anhang wurde gerade anderswo entschieden. Bitte die Liste neu abrufen.",
    "konnektor.angabe.kennung.anhang": "Kennung des offenen Anhangs, mindestens die ersten 6 Zeichen, wie sie "
                                       "offene_anhaenge zeigt.",
    "konnektor.aus.entschieden.archivieren": "Archiviert: {anhang}\nDie Datei liegt jetzt unveränderbar im Archiv.",
    "konnektor.aus.entschieden.weglassen": "Weggelassen: {anhang}\nDer Anhang kommt nicht ins Archiv und erscheint nicht "
                                           "wieder. Auf Ja des Nutzers holst du ihn mit anhang_zurueckholen zurück.",
    "konnektor.fehler.anhang.keiner": "Keinen offenen Anhang mit der Kennung {k} gefunden.",
    "konnektor.fehler.anhang.mehrere": "Die Kennung {k} passt zu mehreren offenen Anhängen. Bitte mehr Zeichen angeben.",
    "konnektor.fehler.nur_lesen": "Diese BuHa ist die Abnahme-Instanz: Hier wird nur gelesen, archivieren und weglassen "
                                  "geht hier nicht.",
    # dieselben Sätze wie in der Web-App (Fehlerwort des Dienstes -> Satz)
    "konnektor.fehler.lauf": TEXTE["anhang.fehler.lauf"],
    "konnektor.fehler.weg": TEXTE["anhang.fehler.weg"],
    "konnektor.fehler.postfach": TEXTE["anhang.fehler.postfach"],
    "konnektor.fehler.merkliste": TEXTE["aufgaben.fehler.merkliste"],
    "konnektor.angabe.monat": "Monat als JJJJ-MM, zum Beispiel 2026-12.",
    "konnektor.angabe.kennung": "Kennung des Belegs, mindestens die ersten 6 Zeichen, wie sie belege_monat zeigt.",
    "konnektor.aus.offen.eins": "1 offener Anhang",
    "konnektor.aus.offen.viele": "{n} offene Anhänge",
    "konnektor.aus.offen.keine": "Keine offenen Anhänge. Im Moment wartet nichts auf eine Entscheidung.",
    "konnektor.aus.monat.eins": "{monat}: 1 Beleg",
    "konnektor.aus.monat.viele": "{monat}: {n} Belege",
    "konnektor.aus.monat.keine": "Im {monat} gibt es keine Belege.",
    "konnektor.aus.monat.andere": "Belege gibt es in: {monate}.",
    "konnektor.aus.monat.leer": "Das Archiv ist noch leer.",
    "konnektor.aus.grund": "Grund: {grund}",
    "konnektor.aus.kennung": "Kennung {k}",
    "konnektor.aus.kennung_voll": "Kennung: {wert}",
    "konnektor.aus.betreff": "Betreff: {wert}",
    "konnektor.aus.eingegangen": "Eingegangen: {wert}",
    "konnektor.aus.archiviert": "Archiviert: {wert}",
    "konnektor.aus.quelle": "Quelle: {wert}",
    "konnektor.aus.von": "Von: {wert}",
    "konnektor.aus.datei": "Datei: {wert}",
    "konnektor.aus.art": "Art: {wert}",
    "konnektor.aus.original": "Original: {adresse} (öffnet nach Anmeldung in BuHa)",
    "konnektor.aus.uhr": "{zeit} Uhr",
    **{f"konnektor.monat.{n}": name for n, name in enumerate(
        ("Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November",
         "Dezember"), 1)},
    "konnektor.fehler.eingabe": "Die Angaben passen nicht zum Werkzeug.",
    "konnektor.fehler.monat": "Bitte den Monat als JJJJ-MM angeben, zum Beispiel 2026-12.",
    "konnektor.fehler.kennung.kurz": "Bitte mindestens 6 Zeichen der Kennung angeben.",
    "konnektor.fehler.kennung.keiner": "Keinen Beleg mit der Kennung {k} gefunden.",
    "konnektor.fehler.kennung.mehrere": "Die Kennung {k} passt zu mehreren Belegen. Bitte mehr Zeichen angeben.",
    "konnektor.fehler.archiv": TEXTE["belege.fehler.archiv"],
    "konnektor.fehler.protokoll": "Diese Anfrage versteht BuHa nicht.",
    # #97: Buchungen prüfen per Gespräch, derselbe Weg wie die Prüfansicht (Stimmt so / Ändern)
    "konnektor.werkzeug.buchungen.name": "offene_buchungen",
    "konnektor.werkzeug.buchungen.titel": "Buchungen zum Prüfen",
    "konnektor.werkzeug.buchungen.text": "Zeigt die unsicheren Buchungsvorschläge, über die noch entschieden wird, neueste "
                                         "Belege zuerst, mit Datum, Lieferant, Betrag, Konto, Steuer, Gründen und Kennung. "
                                         "Nur lesen.",
    "konnektor.werkzeug.auswahl.name": "buchungsauswahl",
    "konnektor.werkzeug.auswahl.titel": "Auswahl für Buchungen",
    "konnektor.werkzeug.auswahl.text": "Zeigt die Lieferanten und Konten mit Nummer und Name und die Steuer-Möglichkeiten "
                                       "mit Schlüssel für buchung_entscheiden; mit suche nur die passenden Lieferanten und "
                                       "Konten. Nur lesen.",
    "konnektor.werkzeug.entscheiden.name": "buchung_entscheiden",
    "konnektor.werkzeug.entscheiden.titel": "Buchung entscheiden",
    "konnektor.werkzeug.entscheiden.text": "Bestätigt eine Buchung oder ändert Lieferant, Konto oder Steuer, wie Stimmt so "
                                           "und Ändern in BuHa; fehlt eine Angabe, gilt der Vorschlag. Eine Änderung gilt "
                                           "ab jetzt für alle Belege dieses Lieferanten. Lässt sich nicht zurücknehmen. Nur "
                                           "nach ausdrücklichem Ja.",
    "konnektor.angabe.suche": "Teil von Name oder Nummer eines Lieferanten oder Kontos.",
    "konnektor.angabe.kennung.buchung": "Die Kennung der Buchung aus offene_buchungen, mindestens die ersten 6 Zeichen.",
    "konnektor.angabe.lieferant": "Nummer des Lieferanten aus buchungsauswahl; ohne Angabe gilt der Vorschlag.",
    "konnektor.angabe.konto": "Nummer des Kontos aus buchungsauswahl; ohne Angabe gilt der Vorschlag.",
    "konnektor.angabe.steuer": "Schlüssel der Steuer aus buchungsauswahl; ohne Angabe gilt der Vorschlag.",
    "konnektor.aus.buchungen.keine": "Keine Buchungen zum Prüfen.",
    "konnektor.aus.buchungen.eins": "1 Buchung zum Prüfen:",
    "konnektor.aus.buchungen.viele": "{n} Buchungen zum Prüfen, neueste zuerst:",
    "konnektor.aus.buchung.nummer": "{name} ({nummer})",
    "konnektor.aus.buchung.kein": "kein Vorschlag",
    "konnektor.aus.buchung.lieferant": "Lieferant {wert}",
    "konnektor.aus.buchung.rechnung": "Rechnung {wert}",
    "konnektor.aus.buchung.konto": "Konto {wert}",
    "konnektor.aus.buchung.steuer": "Steuer {wert}",
    "konnektor.aus.buchung.stufe": "{stufe}: {grund}",
    "konnektor.aus.buchung.weitere": "Weitere Gründe: {gruende}",
    "konnektor.aus.buchung.bestaetigt": "Bestätigt: {buchung}.",
    "konnektor.aus.buchung.geaendert": "Geändert: {buchung}. Gemerkt: gilt ab jetzt für alle Belege von {lieferant}.",
    "konnektor.aus.buchung.mehrere": "Der Beleg hat mehrere Steuersätze: Lieferant und Konto sind entschieden, die Steuer "
                                     "nicht. Der Beleg bleibt für das Aufteilen vorgemerkt.",
    "konnektor.aus.auswahl.lieferanten": "Lieferanten:",
    "konnektor.aus.auswahl.konten": "Konten:",
    "konnektor.aus.auswahl.steuer": "Steuer (Schlüssel und Text):",
    "konnektor.aus.auswahl.keine": "• keine passenden",
    "konnektor.aus.was.lieferant": "den Lieferanten",
    "konnektor.aus.was.konto": "das Konto",
    "konnektor.aus.was.steuer": "die Steuer",
    "konnektor.fehler.buchung.keiner": "Keine offene Buchung mit der Kennung {k} gefunden.",
    "konnektor.fehler.buchung.mehrere": "Die Kennung {k} passt zu mehreren offenen Buchungen. Bitte mehr Zeichen angeben.",
    "konnektor.fehler.buchung.stand": "Über diese Buchung wurde gerade anderswo entschieden. Bitte die Liste neu abrufen.",
    "konnektor.fehler.buchung.auswahl": "Lieferant, Konto oder Steuer passt nicht zur Auswahl. Die Auswahl zeigt "
                                        "buchungsauswahl.",
    "konnektor.fehler.buchung.vorschlag": "Zu dieser Buchung fehlt ein Vorschlag für {was}. Bitte angeben.",
    "konnektor.fehler.buchungen": "Die Buchungen lassen sich gerade nicht lesen. Bitte später noch einmal versuchen.",
    "konnektor.fehler.nur_lesen.buchung": "Diese BuHa ist die Abnahme-Instanz: Hier wird nur gelesen, Buchungen "
                                          "entscheiden geht hier nicht.",
}

# #96: Buchungsvorschläge (kontierung.py, buchungen.py): Steuer, Gründe und Stufen in Alltagssprache.
STEUER = {"401": "19 % Vorsteuer", "402": "7 % Vorsteuer", "511": "Ausland (Steuer schuldet der Empfänger)", "": "ohne Steuer"}
GRUENDE = {  # technischer Grund aus kontierung.py → Satz für den Nutzer
    "möglicherweise Anlagegut": "Möglicherweise Anlagegut",
    "Lieferant mehrdeutig": "Zwei Firmennamen im Beleg",
    "Lieferant unbekannt": "Neuer Lieferant",
    "Beleg hat mehrere Steuersätze": "Mehrere Steuersätze",
    "Lieferant nur im Belegtext": "Lieferant nur im Belegtext gefunden",
    "zu wenige Buchungen": "Bisher nur 1 Beleg von diesem Lieferanten",
    "Gegenkonto wechselt": "Dieser Lieferant ging auf verschiedene Konten",
    "Steuerschlüssel neu für diesen Lieferanten": "Steuer laut Beleg, bei diesem Lieferanten neu",
    "Steuerschlüssel wechselt": "Steuer wechselt bei diesem Lieferanten",
}
STUFE_REGEL = "Deine Regel für diesen Lieferanten"
STUFE_GELERNT = "Bisher {n} Belege, immer dieses Konto"


def steuer_text(schluessel: str, saetze=()) -> str:
    if schluessel == "mehrere":
        return " und ".join(f"{format(s.normalize(), 'f').replace('.', ',')} %" for s in saetze) + " Vorsteuer"
    return STEUER.get(schluessel, f"Schlüssel {schluessel}")


GRUND_PRIVAT = TEXTE["zahlung.grund.privat"]  # #7: das Paket erkennt private Zahlungen an diesem gespeicherten Wortlaut
