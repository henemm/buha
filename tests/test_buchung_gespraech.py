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


def test_mehrere_saetze_kein_vorschlag_und_kein_buchen(speicher):
    erg = bg.pruefe(_aus({"antwort": "So.", "vorschlag": {"lieferant": 70102, "konto": 4964, "schluessel": "402"}}),
                    _auswahl(speicher), True, "sonnet")
    assert erg == {"art": "antwort", "text": "So.", "vorschlag": None, "modell": "sonnet"}
    assert bg.pruefe(_aus({"aktion": "buchen"}), _auswahl(speicher), True, "sonnet") == {"art": "fehler", "text": "mehrere"}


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
