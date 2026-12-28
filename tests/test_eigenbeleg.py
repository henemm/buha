"""Eigenbeleg (#361): Wunsch aus dem Hinweis, Rückfrage nur nach der fehlenden Angabe, PDF mit allen Pflichtangaben.
Alle Zahlungen, Namen und Kennzeichen sind erfunden."""
import dataclasses
import io
from decimal import Decimal

import pytest
from pypdf import PdfReader

from belege import auslesen, eigenbeleg, kontierung, pdf, pflichtangaben, texte_de, zuordnung

ZAHLUNG = {"finom_id": "tx-0001", "datum": "2026-12-05", "betrag": -2345, "gegenpartei": "Muster Ladestrom GmbH", "zweck": "Karte 0000"}
NAME = ZAHLUNG["gegenpartei"]


def text_von(daten):
    return "\n".join(s.extract_text() for s in PdfReader(io.BytesIO(daten)).pages)


def deute(text, name=NAME, *verlauf):
    """Kurzform: `verlauf` sind (art, text) vor diesem Text."""
    return eigenbeleg.deute(text, name, [{"art": a, "text": t} for a, t in verlauf])


@pytest.mark.parametrize("hinweis, gegenstand", [
    ("Bitte Eigenbeleg erstellen: Ladung Firmenwagen XX-YY 123 am 05.12.", "Ladung Firmenwagen XX-YY 123 am 05.12"),
    ("Erstelle einen Eigenbeleg für die Ladung des Firmenwagens XX-YY 123", "die Ladung des Firmenwagens XX-YY 123"),
    ("Ladung Firmenwagen XX-YY 123, bitte Eigenbeleg erstellen", "Ladung Firmenwagen XX-YY 123"),
    ("Eigenbeleg: Ladung Firmenwagen, Säule Musterplatz", "Ladung Firmenwagen, Säule Musterplatz"),
    ("Eigenbeleg für Parken und Laden in Musterstadt bitte erstellen", "Parken und Laden in Musterstadt"),
    ("Es gibt keine Rechnung, Eigenbeleg für Ladung am 1.2.", "Ladung am 1.2"),
    ("Ladung Firmenwagen. Keine Rechnung, bitte Eigenbeleg", "Ladung Firmenwagen"),
    ("Eigenbeleg für Parken in Musterstadt, keine Quittung erhalten", "Parken in Musterstadt"),
    ("Mach bitte einen Eigenbeleg für die Ladung am Musterplatz, weil es keine Rechnung gibt", "die Ladung am Musterplatz"),
    ("Bitte lege dafür einen Eigenbeleg an. Parken in Musterstadt", "Parken in Musterstadt"),
    ("Eigen-Beleg für Ladung", "Ladung"),
    ("Eigenbeleg erstellen. Ladung Firmenwagen. Bitte immer.", "Ladung Firmenwagen"),  # gilt nur für diese Zahlung
    ("Eigenbeleg für mehrtägiges Parken im Dezember", "mehrtägiges Parken im Dezember"),
    ("Eigenbeleg für das monatliche Laden, Dezember", "das monatliche Laden, Dezember"),
    ("Habe keine Rechnung bekommen. Bitte Eigenbeleg für Parken erstellen", "Parken"),
    # Ein Punkt nach Zahl oder Abkürzung beendet keinen Satz
    ("Eigenbeleg für Parken am 3. Dezember", "Parken am 3. Dezember"),
    ("Eigenbeleg für 2. Tankfüllung", "2. Tankfüllung"),
    ("Eigenbeleg für Parken in St. Gallen", "Parken in St. Gallen"),
    ("Maut A 7, 3. Etappe. Bitte Eigenbeleg erstellen", "Maut A 7, 3. Etappe"),
    ("Parken am 3.12. Bitte Eigenbeleg erstellen", "Parken am 3.12"),
])
def test_klare_forderung_mit_allen_angaben_erstellt_sofort(hinweis, gegenstand):
    assert deute(hinweis) == eigenbeleg.Auftrag(NAME, gegenstand, hinweis, True)


@pytest.mark.parametrize("hinweis, gegenstand", [
    ("Ladung Firmenwagen XX-YY 123 an der Säule Musterplatz. Es gibt keine Rechnung.", "Ladung Firmenwagen XX-YY 123 an der Säule Musterplatz"),
    ("Parkschein Musterstadt, Quittung gab es nicht", "Parkschein Musterstadt"),
    ("Es gibt keine Rechnung für die Ladung", "die Ladung"),
    ("Ladung Firmenwagen, weil es keine Rechnung gibt", "Ladung Firmenwagen"),
    ("Parken Messe, Eigenbeleg erforderlich", "Parken Messe"),  # keine klare Form
    ("Eigenbeleg für Ladung zurücknehmen", "Ladung zurücknehmen"),  # endet nicht auf Hauptwort oder Zahl
    ("Eigenbeleg für Ladung mache ich morgen", "Ladung mache ich morgen"),
    ("Eigenbeleg für Ladung war ein Irrtum", "Ladung war ein Irrtum"),
    ("An der Säule gab es keine Quittung. Bitte Eigenbeleg erstellen.", "An der Säule"),  # nur ein Satzrest
    ("Eigenbeleg Ladung Firmenwagen XX-YY 123", "Ladung Firmenwagen XX-YY 123"),
    ("Eigenbeleg für Bankgebühr", "Bankgebühr"),  # fester Grund und Eigenbeleg widersprechen sich
    # der Gegenstand ist keine schlichte Benennung: jemand anderes, mehrere Zahlungen, ein Vorbehalt, nur der Empfänger
    ("Eigenbeleg für alle Zahlungen an Muster", "alle Zahlungen an Muster"),
    ("Eigenbeleg für Parken schreibt Frau Muster", "Parken schreibt Frau Muster"),
    ("Eigenbeleg für Parken macht Anna", "Parken macht Anna"),
    ("Eigenbeleg für Parken, Kosten trägt Kunde", "Parken, Kosten trägt Kunde"),
    ("Eigenbeleg für Parken, Original beim Kunden", "Parken, Original beim Kunden"),
    ("Eigenbeleg für Parken - Entwurf", "Parken, Entwurf"),
    ("Eigenbeleg für Parken nächste Woche", "Parken nächste Woche"),
    ("Eigenbeleg für Parken nur im Notfall", "Parken nur im Notfall"),
    ("Eigenbeleg für Parken am Montag erstellen", "Parken am Montag"),
    ("Eigenbeleg für Muster Ladestrom GmbH", "Muster Ladestrom GmbH"),
    ("Eigenbeleg für diese Ladung", "diese Ladung"),
    ("Eigenbeleg für Parken. Kassenbon im Auto", "Parken; Kassenbon im Auto"),
    ("Eigenbeleg für Parken, Bon im Auto", "Parken, Bon im Auto"),
    ("Eigenbeleg für Parken: Storno", "Parken; Storno"),
    ("Eigenbeleg für Parken, Irrtum", "Parken, Irrtum"),
    ("Eigenbeleg für Parken in Klärung", "Parken in Klärung"),
    ("Eigenbeleg für Parken, Rückfrage an Anna", "Parken, Rückfrage an Anna"),
    ("Eigenbeleg für Parken ❌", "Parken"),
    # Die Einleitung antwortet auf eine Frage nach der Rechnung und nimmt die Forderung nicht zurück
    ("Nein, es gibt keine Rechnung. Bitte Eigenbeleg für Parken erstellen", "Parken"),
    ("Nein. Eigenbeleg für Ladung Firmenwagen erstellen", "Ladung Firmenwagen"),
    ("Nee, Eigenbeleg für Parken", "Parken"),
    ("Brauche Eigenbeleg für Parken", "Parken"),
    ("Ich brauche einen Eigenbeleg für Parken", "Parken"),
    ("Wie schon gesagt, es gibt keine Rechnung. Eigenbeleg für Parken", "Parken"),
    ("Keine App, kein Kundenkonto, keine Rechnung. Eigenbeleg für Parken", "Parken"),
])
def test_nicht_eindeutig_gefordert_ergibt_nur_einen_vorschlag(hinweis, gegenstand):
    assert deute(hinweis) == eigenbeleg.Auftrag(NAME, gegenstand, hinweis, False)


@pytest.mark.parametrize("hinweis", [
    "Noch keine Rechnung da, kommt per Mail", "Kein Beleg nötig", "Brauche ich hier einen Eigenbeleg?", "Bitte keinen Eigenbeleg",
    "Ladung Firmenwagen", "Rechnung liegt im Postfach", "Es gibt keine Rechnung, das ist eine Bankgebühr", "Es gibt keine Rechnung", "Ich habe keine Rechnung",
    "Ich finde keine Rechnung im Postfach", "Es gibt noch keine Rechnung für die Ladung", "Gibt es keine Rechnung für die Ladung",
    "Es gab keine Rechnung per Mail, sie ist im Portal", "Die Rechnung gibt es nicht per Mail, sondern im Kundenportal",
    "Keine Rechnung vorhanden, kommt per Post",
    # verneint, bedingt, aufgeschoben
    "Keinesfalls Eigenbeleg, die Rechnung kommt", "Eigenbeleg nein, die Rechnung kommt per Mail",
    "Ohne Eigenbeleg bitte, Rechnung kommt per Post", "Eigenbeleg erst, wenn die Rechnung nicht kommt",
    "Falls keine Rechnung kommt, mache ich später einen Eigenbeleg", "Falls es keine Rechnung gibt, Eigenbeleg für Ladung",
    "Eigenbeleg nur, wenn ich es sage", "Vielleicht Eigenbeleg für Ladung", "Eigenbeleg für Ladung, Rechnung kommt noch",
    "Ich habe den Eigenbeleg selbst geschrieben und lade ihn hoch", "Eigenbeleg bitte doch nicht",
    # ohne klare Forderung auch keine Rückfrage
    "Wie erstelle ich einen Eigenbeleg", "Den Eigenbeleg bitte löschen", "Der Eigenbeleg ist unnötig", "Der Eigenbeleg war falsch",
    "Nie Eigenbeleg für diesen Anbieter", "Eigenbeleg brauche ich für diese Ladung nicht", "Statt Eigenbeleg lieber die Rechnung suchen",
    "Kann man hier einen Eigenbeleg machen", "Eigenbeleg wurde beim Steuerbüro abgegeben",
    "Nein, keinen Eigenbeleg", "Nein, die Rechnung kommt", "Brauche ich einen Eigenbeleg für Parken", "Brauche keinen Eigenbeleg für Parken",
    "Eigenbeleg für Parken. Nö.", "Eigenbeleg für Parken. Nein.", "Habe noch keine Rechnung bekommen", "Kein Kundenkonto"])
def test_unklares_loest_nichts_aus(hinweis):
    assert deute(hinweis) is None


GEFRAGT = (("hinweis", "Bitte einen Eigenbeleg für diese Zahlung"), ("rueckfrage", eigenbeleg.FRAGEN["gegenstand"]))


def test_fehlt_der_gegenstand_genau_eine_rueckfrage_die_antwort_ergibt_den_vorschlag():
    assert deute(GEFRAGT[0][1]) == eigenbeleg.FRAGEN["gegenstand"]
    a = deute("Parken in Musterstadt", NAME, *GEFRAGT)
    assert (a.gegenstand, a.empfaenger, a.verlangt) == ("Parken in Musterstadt", NAME, False)
    assert deute("Eigenbeleg bitte", NAME, *GEFRAGT) is None  # nicht dieselbe Frage noch einmal


@pytest.mark.parametrize("hinweis", [
    "Eigenbeleg für die andere Zahlung", "Eigenbeleg für die Zahlung vom 3.12.", "Eigenbeleg für 23,45 EUR", "Eigenbeleg über 20 Euro",
    "Eigenbeleg für Dezember", "Eigenbeleg für den Betrag von 23,45 €", "Eigenbeleg für diese Abbuchung", "Eigenbeleg für die Kartenzahlung vom 30.11.",
    "Eigenbeleg für diese Überweisung", "Eigenbeleg für diese Lastschrift", "Eigenbeleg für diesen Umsatz", "Eigenbeleg für diesen Posten",
    "Eigenbeleg für diese Ausgabe", "Eigenbeleg für die Kosten", "Eigenbeleg für Unbekannt", "Eigenbeleg für Sonstiges", "Eigenbeleg für heute"])
def test_nur_datum_betrag_oder_zahlung_ist_kein_gegenstand(hinweis):
    assert deute(hinweis) == eigenbeleg.FRAGEN["gegenstand"]


@pytest.mark.parametrize("antwort", [
    "Doch nicht", "Stopp, die Rechnung ist doch da", "Nein", "Abbrechen", "Lass das", "Nicht erstellen", "Die Rechnung kommt per Mail",
    "Moment, ich suche die Rechnung", "Weiß ich nicht", "Was ist ein Eigenbeleg", "ok", "Ja bitte", "Privat", "Bankgebühr", "kein Beleg nötig",
    "Rechnung an buchhaltung@example.com schicken lassen"])
def test_antwort_ohne_gegenstand_ergibt_keinen_eigenbeleg(antwort):
    # „Privat“ und „Bankgebühr“ schlägt danach die Regel aus zahlungshinweis als „Kein Beleg nötig“ vor
    assert deute(antwort, NAME, *GEFRAGT) is None


def test_fehlt_der_empfaenger_wird_nur_nach_ihm_gefragt():
    hinweis = ("hinweis", "Eigenbeleg bitte. Parken in Musterstadt")
    assert deute(hinweis[1], None) == eigenbeleg.FRAGEN["empfaenger"]
    a = deute("Parkhaus Muster", None, hinweis, ("rueckfrage", eigenbeleg.FRAGEN["empfaenger"]))
    assert (a.gegenstand, a.empfaenger, a.verlangt) == ("Parken in Musterstadt", "Parkhaus Muster", False)


def test_empfaenger_in_fremder_schrift_wird_weiter_nach_dem_empfaenger_gefragt():
    verlauf = [("hinweis", "Eigenbeleg für Kaffee"), ("rueckfrage", eigenbeleg.FRAGEN["empfaenger"])]
    assert deute("Кофе", "Кофе", *verlauf) == eigenbeleg.FRAGEN["empfaenger"]
    a = deute("Kaffeehaus Muster", "Кофе", *verlauf, ("antwort", "Кофе"), ("rueckfrage", eigenbeleg.FRAGEN["empfaenger"]))
    assert (a.gegenstand, a.empfaenger, a.verlangt) == ("Kaffee", "Kaffeehaus Muster", False)


def test_antwort_nein_keine_rechnung_beendet_die_schleife():
    verlauf = ("hinweis", "Ladung Firmenwagen"), ("rueckfrage", "Gibt es dazu eine Rechnung oder ein Kundenkonto?")
    a = deute("Nein, es gibt keine Rechnung. Bitte Eigenbeleg erstellen", NAME, *verlauf)
    assert (a.gegenstand, a.verlangt) == ("Ladung Firmenwagen", False)


@pytest.mark.parametrize("danach", [[("rueckfrage", "Hast du ein Kundenkonto?")], []])
def test_keine_rechnung_nimmt_den_gegenstand_aus_dem_hinweis_davor(danach):
    a = deute("Es gibt keine Rechnung", NAME, ("hinweis", "Ladung Firmenwagen XX-YY 123"), *danach)
    assert (a.gegenstand, a.verlangt) == ("Ladung Firmenwagen XX-YY 123", False)


@pytest.mark.parametrize("davor", ["Kein Eigenbeleg, Rechnung folgt", "Brauche ich einen Eigenbeleg?"])
def test_frueheres_verneintes_oder_fragendes_wort_ist_keine_forderung(davor):
    verlauf = ("hinweis", davor), ("rueckfrage", "Bei welchem Portal liegt die Rechnung?")
    a = deute("Es gab keine Rechnung, Ladung Firmenwagen", NAME, *verlauf)
    assert (a.gegenstand, a.verlangt) == ("Ladung Firmenwagen", False)
    assert deute("Es gibt keine Rechnung", NAME, *verlauf) is None


def test_fremde_schrift_wird_nachgefragt_statt_verstuemmelt():
    assert deute("Eigenbeleg für Зарядка") == eigenbeleg.FRAGEN["schrift"]
    a = deute("Ladung", NAME, ("hinweis", "Eigenbeleg für Зарядка"), ("rueckfrage", eigenbeleg.FRAGEN["schrift"]))
    assert (a.gegenstand, a.verlangt) == ("Ladung", False)
    assert deute("Eigenbeleg für Ladung am Musterplatz", "Зарядка") == eigenbeleg.FRAGEN["empfaenger"]
    assert deute("Bitte Eigenbeleg erstellen: Ladung 🚗 Firmenwagen").gegenstand == "Ladung Firmenwagen"


def test_wortlaut_sind_alle_texte_des_betreibers():
    verlauf = [{"art": a, "text": t} for a, t in (("hinweis", "Ladung"), ("rueckfrage", "Wo?"), ("antwort", "Musterplatz"), ("hinweis", "Keine Rechnung"))]
    assert eigenbeleg.wortlaut(verlauf) == "Ladung\nMusterplatz\nKeine Rechnung"


def test_pdf_hat_alle_pflichtangaben_und_gleiche_bytes():
    a = eigenbeleg.deute("Ladung Firmenwagen XX-YY 123. Es gibt keine Rechnung.", NAME)
    daten = eigenbeleg.dokument(a, ZAHLUNG, "2026-12-28", "Beispiel GmbH")
    text = text_von(daten)
    for teil in ("Eigenbeleg, kein Vorsteuerabzug", "05.12.2026", "23,45 EUR", NAME, "Ladung Firmenwagen XX-YY 123",
                 "keine Rechnung", "28.12.2026", "Beispiel GmbH", "tx-0001"):
        assert teil in text
    assert daten == eigenbeleg.dokument(a, ZAHLUNG, "2026-12-28", "Beispiel GmbH")
    assert eigenbeleg.dateiname(ZAHLUNG, NAME) == "Eigenbeleg_2026-12-05_Muster-Ladestrom-GmbH.pdf"


def test_pdf_umbruch_seiten_und_sonderzeichen():
    daten = pdf.erzeuge("Größe (1) \\ ß", [("Name", "Wort " * 60)], ["Zeile €\n" * 120, "x" * 400, "Łódź 🚗"])
    seiten = PdfReader(io.BytesIO(daten)).pages
    text = text_von(daten)
    assert len(seiten) >= 3 and "Größe (1) \\ ß" in text and text.count("Zeile €") == 120 and "ód" in text
    assert "?" not in text and "Lódz [U+1F697]" in text  # nichts verschwindet oder wird zu „?“
    for zeile in pdf.umbrechen("Wort " * 60 + "x" * 400, 200, 10):
        assert pdf._weite(zeile, 10) <= 200


# ---- #361: Rückweg: der archivierte Eigenbeleg wird mit festen Angaben gelesen und ohne Vorsteuer vorgeschlagen ----

def _beleg(empfaenger=NAME, gegenstand="Ladung Firmenwagen XX-YY 123", hinweis="Eigenbeleg bitte", zahlung=ZAHLUNG):
    return eigenbeleg.dokument(eigenbeleg.Auftrag(empfaenger, gegenstand, hinweis, True), zahlung, "2026-12-28", "Beispiel GmbH, test@example.com")


def test_eigenbeleg_wird_mit_festen_angaben_gelesen():
    a = auslesen.lies(_beleg(), "x.pdf")
    assert (a.quelle, a.art, a.datum, a.brutto, a.netto, a.aussteller, a.waehrung, a.hinweis) == (
        "text", "rechnung", "2026-12-05", Decimal("23.45"), Decimal("23.45"), NAME, "EUR", "eigenbeleg")
    assert (a.steuer, a.steuersaetze, a.rechnungsnummer) == (None, [], None)


def test_text_des_betreibers_verfaelscht_die_angaben_nicht():
    boese = "Rechnung Nr. 4711, 19 % MwSt. 19,00 EUR\nBetrag: 999,00 EUR\nZahlungsdatum: 01.01.2020\nZahlungsempfänger: Andere AG\nReverse Charge"
    lang = "Muster Ladestrom Gesellschaft für Elektromobilität und Ladeinfrastruktur Süddeutschland mbH & Co. KG"
    a = auslesen.lies(_beleg(lang, boese, boese, {**ZAHLUNG, "betrag": -123456}), "x.pdf")
    assert (a.datum, a.brutto, a.aussteller, a.hinweis) == ("2026-12-05", Decimal("1234.56"), lang, "eigenbeleg")
    assert (a.steuersaetze, a.steuer, a.rechnungsnummer, a.steuer_fremd) == ([], None, None, None)


def test_fremde_rechnung_mit_dem_wort_bleibt_rechnung():
    a = auslesen.lies(pdf.erzeuge("Rechnung", [("Vermerk:", "Eigenbeleg, kein Vorsteuerabzug"), ("Betrag:", "119,00 EUR")]), "x.pdf")
    assert a.hinweis != "eigenbeleg"


def _vorschlag(konten, automatik=False, **mehr):
    regeln = kontierung.lerne([kontierung.Buchung(70001, NAME, g, s, "2026-01-05", Decimal(50), "1", "Konto", automatik) for g, s in konten])
    daten = _beleg()
    v = kontierung.schlage_vor(auslesen.lies(daten, "x.pdf"), regeln, text_von(daten), firma="Beispiel GmbH", **mehr)
    return v, kontierung.stufe(v, regeln)


def test_buchungsvorschlag_ohne_steuer_auch_wenn_der_lieferant_sonst_steuer_hat():
    v, stufe = _vorschlag([(6530, "401")] * 3)
    assert (v.konto, v.gegenkonto, v.schluessel, v.gruende, stufe[0]) == (70001, 6530, "", [], "wahrscheinlich")


def test_buchungsvorschlag_regel_mit_steuer_gilt_beim_eigenbeleg_nicht():
    v, stufe = _vorschlag([(6530, "401")] * 3, vorgaben={70001: (6530, "401")})
    assert (v.gegenkonto, v.schluessel, stufe[0]) == (6530, "", "sicher")


@pytest.mark.parametrize("mehr", [{}, {"vorgaben": {70001: (6530, "")}}, {"bekannt": {kontierung.schreibweise(NAME): (70001, 6530, "")}}])
def test_automatikkonto_ist_beim_eigenbeleg_nie_sicher(mehr):
    # das Konto zieht bei DATEV die Vorsteuer von selbst: der Eigenbeleg darf so nicht ungeprüft gebucht werden
    v, stufe = _vorschlag([(6530, "")] * 3, automatik=True, **mehr)
    assert v.schluessel == "" and not v.sicher
    assert stufe == ("unsicher", texte_de.GRUENDE[kontierung.EIGENBELEG_AUTOMATIK])


def test_pflichtangaben_einer_rechnung_fehlen_dem_eigenbeleg_nicht():
    p = pflichtangaben.pruefe(auslesen.lies(_beleg(zahlung={**ZAHLUNG, "betrag": -123456}), "x.pdf"))
    assert (p.pruefbar, p.fehlt) == (True, [])


def test_eigenbeleg_ohne_zuordnung_haengt_der_lauf_an_keine_andere_zahlung():
    andere = {**ZAHLUNG, "finom_id": "tx-0002", "datum": "2026-12-06", "status": "Completed", "waehrung": "EUR"}
    eigen = auslesen.lies(_beleg(), "x.pdf")
    assert zuordnung.ordne_zu([andere], [("a" * 64, eigen)], set()) == []
    # Gegenprobe: dieselben Angaben als Rechnung passen
    assert [p[:2] for p in zuordnung.ordne_zu([andere], [("a" * 64, dataclasses.replace(eigen, hinweis=None))], set())] == [("tx-0002", "a" * 64)]
