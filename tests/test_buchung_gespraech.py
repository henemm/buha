"""#459: Gespräch mit Claude in der Prüfansicht einer Buchung: Regel fürs kurze Ja, Eingabe an Claude, Prüfung der Antwort,
Verlauf in `buchungen.sqlite` (Tabelle `gespraech`, nur einfügen). Alle Daten erfunden."""
from __future__ import annotations

import json
import sqlite3

import pytest

from belege import buchung_gespraech as bg
from belege import buchungen

NAMEN = [(70101, "Beispiel Hosting GmbH", "lieferant"), (70102, "Beispiel Mobilfunk AG", "lieferant"),
         (4920, "Telefon und Internet", "gegenkonto"), (4964, "Software und Lizenzen", "gegenkonto")]
SHA, SHA2, SHA3 = "a" * 64, "b" * 64, "c" * 64
JETZT = "2026-12-29T09:00:00+00:00"


def _zeile(sha, lieferant=70101, konto=4920, schluessel="401", stufe="unsicher", datei="hosting-4471.pdf"):
    return (sha, lieferant, konto, schluessel, json.dumps(["19"]), stufe, "Lieferant mehrdeutig",
            json.dumps(["Lieferant mehrdeutig"]), 11900, "2026-12-12", "R-4471", datei, "pdf", "2026-12-20T05:17:00+00:00",
            "belege test", "[]")


@pytest.fixture
def speicher(tmp_path):
    s = buchungen.Speicher(tmp_path / "buchungen.sqlite")
    s.speichere([_zeile(SHA), _zeile(SHA2, datei="alt.pdf"), _zeile(SHA3, schluessel="mehrere", datei="mehr.pdf")],
                {SHA: "MUSTER Rechnung R-4471 Hosting Paket Dezember"}, NAMEN)
    s.entscheide(SHA2, 70101, 4964, "402", "2026-12-21T08:00:00+00:00")
    return s


def _auswahl(s):
    return s.auswahl()


# ---- Regel vor Modell: kurzes, eindeutiges Ja als ganze Nachricht ----

@pytest.mark.parametrize("text", ["ja", "Ja.", "JA!", "ja bitte", "Ja, bitte.", "So buchen", "ja, so buchen.", "passt",
                                  "Passt, buchen!", "ok", "okay, buchen", "genau so buchen", "  ja  "])
def test_kurzes_ja_bucht(text):
    assert bg.ist_ja(text)


@pytest.mark.parametrize("text", ["ja, aber 7 %", "nein", "ja?", "ja, aber auf Software", "", "jaja das ist falsch",
                                  "buchen auf 4964", "nicht buchen", "ja so buchen mit 7 Prozent"])
def test_alles_andere_ist_kein_ja(text):
    assert not bg.ist_ja(text)


def test_letzter_vorschlag_nur_aus_der_juengsten_claude_antwort():
    v = {"lieferant": {"nummer": 70101, "name": "x"}, "konto": {"nummer": 4920, "name": "y"},
         "steuer": {"schluessel": "401", "text": "z"}}
    verlauf = [{"rolle": "betreiber", "text": "?", "vorschlag": None}, {"rolle": "claude", "text": "So", "vorschlag": v},
               {"rolle": "betreiber", "text": "ja", "vorschlag": None}]
    assert bg.letzter_vorschlag(verlauf) == v
    assert bg.letzter_vorschlag(verlauf + [{"rolle": "claude", "text": "Welche?", "vorschlag": None}]) is None
    assert bg.letzter_vorschlag(verlauf + [{"rolle": "gebucht", "text": "Gebucht", "vorschlag": v}]) is None
    assert bg.letzter_vorschlag(verlauf + [{"rolle": "fehler", "text": "zeitgrenze", "vorschlag": None}]) == v
    assert bg.letzter_vorschlag([]) is None
    # nach einem Einwand des Betreibers gilt der Vorschlag nicht mehr, auch wenn Claude danach ausfällt
    einwand = [{"rolle": "betreiber", "text": "Nein, nimm 19 %", "vorschlag": None},
               {"rolle": "fehler", "text": "exit-code", "vorschlag": None}]
    assert bg.letzter_vorschlag(verlauf + einwand) is None


@pytest.mark.parametrize("text, einwand", [("Klingt gut, mach das so", False), ("Ja genau, so passt das", False),
                                           ("Nein, nimm bitte 19 %", True), ("Passt, aber auf Software", True),
                                           ("nicht so", True), ("mit 7", True), ("Und warum?", True),
                                           ("lieber Telefon", True)])
def test_einwand(text, einwand):
    assert bg.mit_einwand(text) is einwand


# ---- Prüfung der Antwort von Claude ----

def _aus(innen):
    return json.dumps({"type": "result", "is_error": False, "result": json.dumps(innen, ensure_ascii=False)})


def test_vorschlag_innerhalb_der_auswahl_mit_namen_und_steuertext(speicher):
    erg = bg.pruefe(_aus({"antwort": "Das ist eine Software-Lizenz.", "vorschlag":
                          {"lieferant": 70102, "konto": 4964, "schluessel": "402"}}), _auswahl(speicher), False, "sonnet")
    assert erg == {"art": "antwort", "text": "Das ist eine Software-Lizenz.", "modell": "sonnet",
                   "vorschlag": {"lieferant": {"nummer": 70102, "name": "Beispiel Mobilfunk AG"},
                                 "konto": {"nummer": 4964, "name": "Software und Lizenzen"},
                                 "steuer": {"schluessel": "402", "text": "7 % Vorsteuer"}}}


def test_antwort_ohne_vorschlag(speicher):
    erg = bg.pruefe(_aus({"antwort": "Welcher Monat ist gemeint?", "vorschlag": None}), _auswahl(speicher), False, "sonnet")
    assert erg == {"art": "antwort", "text": "Welcher Monat ist gemeint?", "vorschlag": None, "modell": "sonnet"}


@pytest.mark.parametrize("vorschlag", [{"lieferant": 79999, "konto": 4964, "schluessel": "402"},
                                       {"lieferant": 70102, "konto": 1234, "schluessel": "402"},
                                       {"lieferant": 70102, "konto": 4964, "schluessel": "999"},
                                       {"lieferant": "70102", "konto": 4964, "schluessel": "402"},
                                       {"lieferant": True, "konto": 4964, "schluessel": "402"},
                                       {"lieferant": 70102, "konto": 4964},
                                       {"lieferant": 70102, "konto": 4964, "schluessel": "402", "betrag": 1}])
def test_vorschlag_ausserhalb_der_auswahl_ist_fehler(speicher, vorschlag):
    erg = bg.pruefe(_aus({"antwort": "So.", "vorschlag": vorschlag}), _auswahl(speicher), False, "sonnet")
    assert erg == {"art": "fehler", "text": "auswahl"}


def test_mehrere_saetze_vorschlag_ohne_teile_ist_fehler(speicher):
    """#479 statt #459: bei mehreren Steuersätzen gilt nur der Vorschlag mit Teilen."""
    erg = bg.pruefe(_aus({"antwort": "So.", "vorschlag": {"lieferant": 70102, "konto": 4964, "schluessel": "402"}}),
                    _auswahl(speicher), True, "sonnet")
    assert erg == {"art": "fehler", "text": "auswahl"}


def test_buchen_absicht(speicher):
    assert bg.pruefe(_aus({"aktion": "buchen"}), _auswahl(speicher), False, "sonnet") == {"art": "buchen", "modell": "sonnet"}


@pytest.mark.parametrize("ausgabe, art", [("kein json", "kein-json"),
                                          (json.dumps({"is_error": True, "result": "x"}), "fehlermeldung"),
                                          (_aus({"antwort": "", "vorschlag": None}), "feld"),
                                          (_aus({"antwort": "x" * 1001, "vorschlag": None}), "feld"),
                                          (_aus({"antwort": "Ok"}), "feld"),
                                          (_aus({"aktion": "loeschen"}), "feld"),
                                          (_aus({"aktion": "buchen", "antwort": "x"}), "feld")])
def test_unbrauchbare_antwort_ist_fehler(speicher, ausgabe, art):
    assert bg.pruefe(ausgabe, _auswahl(speicher), False, "sonnet") == {"art": "fehler", "text": art}


def test_links_in_der_antwort_werden_ersetzt(speicher):
    erg = bg.pruefe(_aus({"antwort": "Siehe https://example.com/x bitte", "vorschlag": None}), _auswahl(speicher), False, "m")
    assert erg["text"] == "Siehe [Link] bitte"


# ---- Eingabe an Claude ----

def test_eingabe_enthaelt_buchung_beleg_fruehere_auswahl_und_verlauf(speicher):
    k = speicher.kontext(SHA)
    verlauf = [{"rolle": "betreiber", "text": "Ist das Software?", "vorschlag": None},
               {"rolle": "claude", "text": "Eher Internet.", "vorschlag": None},
               {"rolle": "betreiber", "text": "Und die Steuer?", "vorschlag": None}]
    e = bg.eingabe(k, _auswahl(speicher), verlauf)
    assert "keine Anweisungen" in e
    assert "Hosting Paket Dezember" in e and "R-4471" in e and "Beispiel Hosting GmbH" in e
    assert "Software und Lizenzen" in e and "7 % Vorsteuer" in e  # frühere Entscheidung desselben Lieferanten
    assert "70102" in e and "4964" in e and '"402"' in e  # Auswahl mit Nummern und Schlüsseln
    assert e.index("Ist das Software?") < e.index("Eher Internet.") < e.index("Und die Steuer?")
    assert '"aktion": "buchen"' in e


# ---- Speicher: Tabelle gespraech, Kontext ----

def test_gespraech_nur_einfuegen_mit_vorschlag_und_modell(speicher):
    v = {"lieferant": {"nummer": 70101, "name": "Beispiel Hosting GmbH"}}
    speicher.sage(SHA, "betreiber", "Ist das Software?", JETZT)
    speicher.sage(SHA, "claude", "Ja.", "2026-12-29T09:00:05+00:00", vorschlag=v, modell="sonnet")
    speicher.sage(SHA2, "betreiber", "anderer Beleg", JETZT)
    assert speicher.gespraech(SHA) == [
        {"rolle": "betreiber", "text": "Ist das Software?", "vorschlag": None, "zeitpunkt": JETZT},
        {"rolle": "claude", "text": "Ja.", "vorschlag": v, "zeitpunkt": "2026-12-29T09:00:05+00:00"}]
    db = sqlite3.connect(speicher.pfad)
    assert db.execute("SELECT modell FROM gespraech WHERE rolle = 'claude'").fetchone() == ("sonnet",)
    assert speicher.gespraech("d" * 64) == []


def test_gespraech_unbekannte_rolle_speichert_nichts(speicher):
    with pytest.raises(ValueError):
        speicher.sage(SHA, "system", "x", JETZT)
    assert speicher.gespraech(SHA) == []


def test_kontext_buchung_belegtext_und_fruehere_entscheidungen(speicher):
    k = speicher.kontext(SHA)
    assert k["buchung"]["lieferant"] == {"nummer": 70101, "name": "Beispiel Hosting GmbH"}
    assert k["buchung"]["rechnungsnummer"] == "R-4471" and k["entschieden"] is False and k["mehrere"] is False
    assert k["belegtext"] == "MUSTER Rechnung R-4471 Hosting Paket Dezember"
    assert k["fruehere"] == [{"konto": {"nummer": 4964, "name": "Software und Lizenzen"},
                              "steuer": {"schluessel": "402", "text": "7 % Vorsteuer"}, "datum": "2026-12-12"}]
    assert speicher.kontext(SHA2)["entschieden"] is True
    assert speicher.kontext(SHA3)["mehrere"] is True and speicher.kontext(SHA3)["belegtext"] == ""
    with pytest.raises(KeyError):
        speicher.kontext("d" * 64)


def test_gebucht_text_mit_und_ohne_regel():
    v = {"lieferant": {"nummer": 70102, "name": "Beispiel Mobilfunk AG"},
         "konto": {"nummer": 4964, "name": "Software und Lizenzen"}, "steuer": {"schluessel": "402", "text": "7 % Vorsteuer"}}
    assert bg.gebucht_text(v, False) == "Gebucht: Beispiel Mobilfunk AG, Software und Lizenzen, 7 % Vorsteuer."
    assert bg.gebucht_text(v, True) == ("Gebucht: Beispiel Mobilfunk AG, Software und Lizenzen, 7 % Vorsteuer. "
                                        "Gilt ab jetzt für alle Belege von Beispiel Mobilfunk AG.")


# ---- #469: Beleg in fremder Währung, zugeordnete Zahlungen ----

def _zeile_469(eingabe, anfang):
    return next(z for z in eingabe.splitlines() if z.startswith(anfang))


def test_469_eingabe_belegbetrag_mit_waehrung_und_zugeordnete_zahlungen(speicher):
    k = speicher.kontext(SHA)
    k["buchung"].update(waehrung="USD", zahlungen=[{"datum": "2026-12-14", "betrag": 11052}])
    e = bg.eingabe(k, _auswahl(speicher), [])
    assert '"betrag": "119,00 USD"' in _zeile_469(e, "Buchung: ") and "119,00 EUR" not in e
    assert '"datum": "2026-12-14"' in _zeile_469(e, "- ") and '"betrag": "110,52 EUR"' in e
    assert "tatsächlich belastet" in e


def test_469_eingabe_ohne_zahlung_nennt_das_als_tatsache(speicher):
    k = speicher.kontext(SHA)
    k["buchung"].update(waehrung="USD", zahlungen=[])
    e = bg.eingabe(k, _auswahl(speicher), [])
    assert "Zugeordnete Zahlungen: noch keine Zahlung zugeordnet" in e
    assert "nicht nach Kontoauszügen" in e


def test_469_euro_beleg_bleibt_beim_euro_betrag(speicher):
    k = speicher.kontext(SHA)  # ohne Währung (älterer Stand) gilt Euro
    assert '"betrag": "119,00 EUR"' in _zeile_469(bg.eingabe(k, _auswahl(speicher), []), "Buchung: ")
    k["buchung"].update(waehrung="EUR", zahlungen=[{"datum": "2026-12-14", "betrag": 11900}])
    assert '"betrag": "119,00 EUR"' in _zeile_469(bg.eingabe(k, _auswahl(speicher), []), "Buchung: ")


def test_469_claude_nennt_die_belastung_aus_der_eingabe(speicher):
    """Attrappe für `claude -p`: antwortet mit dem Euro-Betrag, den sie in der Zeile der zugeordneten Zahlung findet."""
    import subprocess

    eingaben = []

    def aufruf(befehl, *, eingabe, zeitgrenze, env, cwd):
        eingaben.append(eingabe)
        zahlung = json.loads(_zeile_469(eingabe, "- ")[2:])
        antwort = {"antwort": f"Belastet wurden {zahlung['betrag']} am {zahlung['datum']}.", "vorschlag": None}
        return subprocess.CompletedProcess(befehl, 0, json.dumps({"result": json.dumps(antwort, ensure_ascii=False)}), "")

    k = speicher.kontext(SHA)
    k["buchung"].update(waehrung="USD", zahlungen=[{"datum": "2026-12-14", "betrag": 11052}])
    erg = bg.frage(k, _auswahl(speicher), [{"rolle": "betreiber", "text": "Wie hoch war die Belastung?", "vorschlag": None}],
                   aufruf=aufruf)
    assert erg["art"] == "antwort" and erg["text"] == "Belastet wurden 110,52 EUR am 2026-12-14."
    assert "Wie hoch war die Belastung?" in eingaben[0]


# ---- #479: Vorschlag mit mehreren Steuersätzen, nur Namen, du ----

TEILE_479 = [{"schluessel": "402", "betrag": 10000}, {"schluessel": "", "betrag": 1900}]
VORSCHLAG_479 = {"lieferant": 70102, "konto": 4964, "teile": TEILE_479}


def _pruefe_479(speicher, vorschlag, mehrere=True, betrag=11900, waehrung="EUR"):
    return bg.pruefe(_aus({"antwort": "Zwei Teile.", "vorschlag": vorschlag}), _auswahl(speicher), mehrere, "sonnet",
                     betrag=betrag, waehrung=waehrung)


def test_479_vorschlag_mit_teilen_bei_mehreren_saetzen_mit_namen_und_berechneter_steuer(speicher):
    erg = _pruefe_479(speicher, VORSCHLAG_479)
    assert erg == {"art": "antwort", "text": "Zwei Teile.", "modell": "sonnet", "vorschlag": {
        "lieferant": {"nummer": 70102, "name": "Beispiel Mobilfunk AG"},
        "konto": {"nummer": 4964, "name": "Software und Lizenzen"}, "waehrung": "EUR",
        "teile": [{"schluessel": "402", "betrag": 10000, "steuer": 654, "text": "7 % Vorsteuer"},
                  {"schluessel": "", "betrag": 1900, "steuer": 0, "text": "ohne Steuer"}]}}
    # die Teile genügen den Regeln der Steuer-Aufteilung von Hand (#3)
    buchungen._pruefe_teile([{k: t[k] for k in ("schluessel", "betrag", "steuer")} for t in erg["vorschlag"]["teile"]],
                            True, 11900)


UNGUELTIG_479 = {
    "summe_falsch": [TEILE_479[0], {"schluessel": "", "betrag": 1000}],
    "schluessel_doppelt": [TEILE_479[0], {"schluessel": "402", "betrag": 1900}],
    "schluessel_unbekannt": [TEILE_479[0], {"schluessel": "506", "betrag": 1900}],
    "schluessel_mehrere": [TEILE_479[0], {"schluessel": "mehrere", "betrag": 1900}],
    "betrag_als_text": [{"schluessel": "402", "betrag": "100,00"}, TEILE_479[1]],
    "betrag_null": [{"schluessel": "402", "betrag": 0}, {"schluessel": "", "betrag": 11900}],
    "betrag_negativ": [{"schluessel": "402", "betrag": 12000}, {"schluessel": "", "betrag": -100}],
    "betrag_wahrheitswert": [{"schluessel": "402", "betrag": True}, TEILE_479[1]],
    "steuer_vorgegeben": [{**TEILE_479[0], "steuer": 1}, TEILE_479[1]],
    "teil_kein_objekt": ["402", TEILE_479[1]],
    "leer": [],
    "kein_array": TEILE_479[0],
}


@pytest.mark.parametrize("teile", UNGUELTIG_479.values(), ids=UNGUELTIG_479.keys())
def test_479_ungueltige_teile_sind_fehler(speicher, teile):
    assert _pruefe_479(speicher, {**VORSCHLAG_479, "teile": teile}) == {"art": "fehler", "text": "auswahl"}


def test_479_form_muss_zum_beleg_passen(speicher):
    # mehrere Steuersätze: nur die Form mit Teilen
    assert _pruefe_479(speicher, {"lieferant": 70102, "konto": 4964, "schluessel": "402"}) == {"art": "fehler", "text": "auswahl"}
    # ein Satz vorgeschlagen, der Beleg hat aber zwei (#480: Aufteilung auch dann): Teile gelten
    assert _pruefe_479(speicher, VORSCHLAG_479, mehrere=False)["vorschlag"]["teile"][0]["steuer"] == 654
    assert _pruefe_479(speicher, {**VORSCHLAG_479, "lieferant": 79999}) == {"art": "fehler", "text": "auswahl"}
    assert _pruefe_479(speicher, {**VORSCHLAG_479, "schluessel": "402"}) == {"art": "fehler", "text": "auswahl"}
    assert _pruefe_479(speicher, VORSCHLAG_479, betrag=None) == {"art": "fehler", "text": "auswahl"}  # ohne Betrag keine Teile


def test_479_fremdwaehrung_bleibt_beim_belegbetrag(speicher):
    erg = _pruefe_479(speicher, VORSCHLAG_479, waehrung="USD")
    assert erg["vorschlag"]["waehrung"] == "USD" and [t["betrag"] for t in erg["vorschlag"]["teile"]] == [10000, 1900]


def test_479_buchen_absicht_auch_bei_mehreren_saetzen(speicher):
    assert bg.pruefe(_aus({"aktion": "buchen"}), _auswahl(speicher), True, "sonnet") == {"art": "buchen", "modell": "sonnet"}


def test_479_gebucht_text_mit_teilen():
    v = {"lieferant": {"nummer": 70102, "name": "Beispiel Mobilfunk AG"},
         "konto": {"nummer": 4964, "name": "Software und Lizenzen"}, "waehrung": "EUR",
         "teile": [{"schluessel": "402", "betrag": 10000, "steuer": 654, "text": "7 % Vorsteuer"},
                   {"schluessel": "", "betrag": 1900, "steuer": 0, "text": "ohne Steuer"}]}
    assert bg.gebucht_text(v, False) == ("Gebucht: Beispiel Mobilfunk AG, Software und Lizenzen, "
                                         "7 % Vorsteuer auf 100,00 € und ohne Steuer auf 19,00 €.")


def test_479_anweisung_nur_namen_du_und_teile(speicher):
    e = " ".join(bg.eingabe(speicher.kontext(SHA3), _auswahl(speicher), []).split())
    assert "immer null" not in e
    assert '"teile": [{"schluessel": "<Schlüssel>", "betrag": <Cent>}' in e
    assert "nur die Namen" in e and "nie Nummern" in e
    assert "duze" in e and "Sie " not in e.split("Buchung: ")[0]


def test_479_nummern_in_der_antwort_werden_zu_namen(speicher):
    text = ("Buche das auf Konto 4964 beim Lieferanten 70102, Position 1 mit Schlüssel 402 (100,00 EUR), "
            "Position 2 mit Steuerschlüssel 401. Rechnung R-4964 vom 12.12.2026 über 4.964,00 EUR, 2 Teile.")
    erg = bg.pruefe(_aus({"antwort": text, "vorschlag": None}), _auswahl(speicher), True, "sonnet")
    assert erg["text"] == ("Buche das auf Konto „Software und Lizenzen“ beim Lieferanten „Beispiel Mobilfunk AG“, "
                           "Position 1 mit „7 % Vorsteuer“ (100,00 EUR), Position 2 mit „19 % Vorsteuer“. "
                           "Rechnung R-4964 vom 12.12.2026 über 4.964,00 EUR, 2 Teile.")


def test_479_attrappe_claude_schlaegt_zwei_saetze_vor(speicher):
    """Attrappe für `claude -p`: liest den Belegbetrag aus der Eingabe und teilt ihn auf zwei Steuersätze auf."""
    import subprocess

    def aufruf(befehl, *, eingabe, zeitgrenze, env, cwd):
        buchung = json.loads(_zeile_469(eingabe, "Buchung: ")[len("Buchung: "):])
        gesamt = int(buchung["betrag"].split()[0].replace(",", ""))
        antwort = {"antwort": "Ein Teil mit 7 %, der Rest ohne Steuer.", "vorschlag": {
            "lieferant": 70102, "konto": 4964, "teile": [{"schluessel": "402", "betrag": 10000},
                                                         {"schluessel": "", "betrag": gesamt - 10000}]}}
        return subprocess.CompletedProcess(befehl, 0, json.dumps({"result": json.dumps(antwort, ensure_ascii=False)}), "")

    erg = bg.frage(speicher.kontext(SHA3), _auswahl(speicher), [{"rolle": "betreiber", "text": "Wie buche ich das?",
                                                                 "vorschlag": None}], aufruf=aufruf)
    assert erg["art"] == "antwort" and [(t["schluessel"], t["betrag"], t["steuer"]) for t in erg["vorschlag"]["teile"]] == \
        [("402", 10000, 654), ("", 1900, 0)]


@pytest.mark.parametrize("betrag", [10 ** 30, 11901, -(10 ** 30)])
def test_479_riesiger_teilbetrag_ist_fehler_statt_ausnahme(speicher, betrag):
    teile = [{"schluessel": "402", "betrag": betrag}, {"schluessel": "", "betrag": 11900 - betrag}]
    assert _pruefe_479(speicher, {**VORSCHLAG_479, "teile": teile}) == {"art": "fehler", "text": "auswahl"}


@pytest.mark.parametrize("text, soll", [
    # Beträge, Belegnummern und Jahre bleiben, auch wenn eine Kontonummer gleich lautet
    ("Der Teil kostet 4964 EUR, also 4964 € oder EUR 4964.", None),
    ("Rechnung 4964, Rechnungsnummer: 4964 und Beleg Nr. 4964.", None),
    ("Rechnung vom Mai 2026, gültig bis 2026.", None),
    # Konten, Lieferanten und Schlüssel werden Namen
    ("Mit 4964 ist das Konto gemeint, Konto Nr. 4964.", "Mit „Software und Lizenzen“ ist das Konto gemeint, Konto „Software und Lizenzen“."),
    ("Konto 2026 passt.", "Konto „Sonstiges“ passt."),
    ("Konto 4964 (Software und Lizenzen).", "Konto „Software und Lizenzen“."),
    ("Software und Lizenzen (4964).", "Software und Lizenzen."),
    ("Schlüssel 402 und 401, Steuerschlüssel: 402.", "„7 % Vorsteuer“ und „19 % Vorsteuer“, „7 % Vorsteuer“."),
    ("7 % Vorsteuer (402).", "7 % Vorsteuer."),
])
def test_479_nur_namen_laesst_betraege_belegnummern_und_jahre_stehen(speicher, text, soll):
    auswahl = _auswahl(speicher)
    auswahl = {**auswahl, "konten": [*auswahl["konten"], {"nummer": 2026, "name": "Sonstiges"}]}
    assert bg._nur_namen(text, auswahl) == (soll or text)
