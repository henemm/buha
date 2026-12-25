"""Hinweistext beim Prüfen, die Regel (#15, Auslieferung 1, AC-1 bis AC-4). Alle Konten und Hinweise erfunden.

Spec: docs/specs/fast/hinweistext-beim-pruefen.md, Entscheidung: docs/adr/0016-hinweistext-beim-pruefen.md.

Schnittstelle, wie diese Tests sie festlegen:

    belege.hinweis.deute(text, konten, fruehere, schluessel_je_konto) -> Deutung

- `text`: der Hinweis des Betreibers (str).
- `konten`: Gegenkonten zum Deuten, {Nummer: Bezeichnung}, etwa {6837: "Software und Lizenzen"}.
- `fruehere`: frühere Hinweise mit dem Gegenkonto ihrer Entscheidung, [(Hinweis, Gegenkonto)], älteste zuerst
  (Reihenfolge wie `Speicher.lese`: nach Zeitpunkt, dann Einfügen); der letzte passende ist der jüngste.
- `schluessel_je_konto`: je Gegenkonto die Steuerschlüssel der früheren Entscheidungen, {Gegenkonto: [Schlüssel]},
  älteste zuerst; der letzte ist der jüngste.
- `Deutung` (NamedTuple oder Dataclass, gelesen über Attribute):
  `konto` (int | None), `schluessel` (str | None), `quelle` ("frueher" | "kontoname" | None, ohne Deutung None),
  `mehrdeutig` (bool, nur bei Gleichstand der Kontobezeichnungen wahr).

Die Funktion liest nur. Ohne Deutung sind konto, schluessel und quelle None.
"""

import pytest

SOFTWARE, REISE, HOSTING, CLOUD, SERVER_MIETE, BUERO, ANDERES = 6837, 6650, 6815, 6820, 6821, 4930, 6830
KONTEN = {SOFTWARE: "Software und Lizenzen", REISE: "Reisekosten"}


def deute(text, konten=KONTEN, fruehere=(), schluessel_je_konto=None):
    from belege.hinweis import deute as regel

    return regel(text, dict(konten), list(fruehere), dict(schluessel_je_konto or {}))


def werte(d) -> tuple:
    return d.konto, d.schluessel, d.quelle, d.mehrdeutig


KEINE = (None, None, None, False)


# ---- AC-1: Kontobezeichnung ---------------------------------------------------------------------------------------

def test_ac1_software_trifft_software_und_lizenzen_aus_dem_kontonamen():
    assert werte(deute("Software")) == (SOFTWARE, None, "kontoname", False)


def test_ac1_lizenz_trifft_dasselbe_konto_ueber_den_wortanfang():
    # „lizenz“ und „lizenzen“ haben beide mindestens 5 Buchstaben, eines beginnt mit dem anderen
    assert werte(deute("Lizenz")) == (SOFTWARE, None, "kontoname", False)


def test_ac1_bueromaterial_trifft_keines():
    assert werte(deute("Büromaterial")) == KEINE


@pytest.mark.parametrize("text", ["software", "SOFTWARE", "  Software!  ", "Softwarepaket"])
def test_ac1_gross_klein_satzzeichen_und_laengeres_wort(text):
    # „softwarepaket“ beginnt mit „software“ (beide ab 5 Buchstaben)
    assert deute(text).konto == SOFTWARE and deute(text).quelle == "kontoname"


def test_ac1_wortanfang_auch_umgekehrt_reise_trifft_reisekosten():
    assert werte(deute("Reise")) == (REISE, None, "kontoname", False)


@pytest.mark.parametrize("text", ["Bürobedarf", "Buerobedarf", "büro", "Buero"])
def test_ac1_umlaute_werden_gefaltet(text):
    # ä/ö/ü/ß werden zu ae/oe/ue/ss, im Hinweis wie in der Bezeichnung
    assert werte(deute(text, {BUERO: "Bürobedarf", REISE: "Reisekosten"})) == (BUERO, None, "kontoname", False)


def test_ac1_zerlegter_umlaut_nfd_wird_wie_ue_gefaltet():
    """Adversary F001: „ü“ als u plus Trema (NFD) trifft wie „ü“ (NFC) und „ue“, im Hinweis und in der Bezeichnung."""
    import unicodedata

    zerlegt = unicodedata.normalize("NFD", "Bürobedarf")
    assert len(zerlegt) == len("Bürobedarf") + 1
    assert werte(deute(zerlegt, {BUERO: "Bürobedarf", REISE: "Reisekosten"})) == (BUERO, None, "kontoname", False)
    assert werte(deute("Buerobedarf", {BUERO: zerlegt, REISE: "Reisekosten"})) == (BUERO, None, "kontoname", False)


def test_ac1_eszett_wird_gefaltet():
    assert deute("Strasse", {ANDERES: "Straßenreinigung", REISE: "Reisekosten"}).konto == ANDERES


# ---- AC-2: früherer Hinweis -----------------------------------------------------------------------------------------

KONTEN_CLOUD = {HOSTING: "Hosting", CLOUD: "Cloud Dienste"}


def test_ac2_ohne_frueheren_hinweis_gilt_der_kontoname():
    assert werte(deute("Cloud", KONTEN_CLOUD)) == (CLOUD, None, "kontoname", False)


@pytest.mark.parametrize("text", ["cloud", "Cloud!", " CLOUD "])
def test_ac2_frueherer_hinweis_geht_vor_auch_wenn_ein_kontoname_besser_passt(text):
    assert werte(deute(text, KONTEN_CLOUD, [("Cloud", HOSTING)])) == (HOSTING, None, "frueher", False)


def test_ac2_gleicher_hinweis_mit_verschiedenen_konten_wird_nicht_geraten():
    """#85: früher einmal auf das eine, einmal auf das andere Konto gebucht: keine Deutung, sondern Auswahl."""
    fruehere = [("Cloud", HOSTING), ("cloud", ANDERES)]
    assert werte(deute("Cloud", KONTEN_CLOUD, fruehere)) == (None, None, None, True)
    assert werte(deute("Cloud", KONTEN_CLOUD, list(reversed(fruehere)))) == (None, None, None, True)


def test_ac2_gleicher_hinweis_mehrfach_auf_demselben_konto_gilt():
    fruehere = [("Cloud", HOSTING), ("cloud", HOSTING)]
    assert werte(deute("Cloud", KONTEN_CLOUD, fruehere)) == (HOSTING, None, "frueher", False)


def test_ac2_frueherer_hinweis_mit_anderen_woertern_gilt_nicht():
    assert werte(deute("Cloud", KONTEN_CLOUD, [("Cloud Speicher", HOSTING)])) == (CLOUD, None, "kontoname", False)


def test_ac2_fuellwoerter_im_frueheren_hinweis_zaehlen_nicht():
    assert werte(deute("Cloud", KONTEN_CLOUD, [("Cloud Kosten", HOSTING)])) == (HOSTING, None, "frueher", False)


# ---- AC-3: Gleichstand, kein Treffer, nur Füllwörter ----------------------------------------------------------------

KONTEN_SERVER = {HOSTING: "Hosting Server", SERVER_MIETE: "Server Miete"}


def test_ac3_gleichstand_kein_konto_und_mehrdeutig():
    assert werte(deute("Server", KONTEN_SERVER)) == (None, None, None, True)


def test_ac3_mehr_treffer_gewinnt_allein():
    assert werte(deute("Server Hosting", KONTEN_SERVER)) == (HOSTING, None, "kontoname", False)


@pytest.mark.parametrize("text", ["Zahnpasta", "Soft", "IT", "123 456"])
def test_ac3_ohne_treffer_kein_konto_nicht_mehrdeutig(text):
    # „Soft“ hat nur 4 Buchstaben: kein Treffer über den Wortanfang; „IT“ ist kürzer als 3 Buchstaben
    assert werte(deute(text)) == KEINE


@pytest.mark.parametrize("text", ["", "   ", "!!", "Kosten", "Konto", "und die Kosten", "für das Konto"])
def test_ac3_nur_fuellwoerter_oder_leer_keine_deutung(text):
    assert werte(deute(text, KONTEN, [("Kosten", REISE)], {REISE: ["401"]})) == KEINE


def test_ac3_kosten_trifft_reisekosten_nicht():
    # „kosten“ ist ein Füllwort und zählt nicht als Treffer, auch nicht über den Wortanfang
    assert werte(deute("Kosten", {REISE: "Reisekosten"})) == KEINE


# ---- AC-4: Steuerschlüssel aus früheren Entscheidungen --------------------------------------------------------------

def test_ac4_haeufigster_schluessel_des_gegenkontos():
    assert werte(deute("Software", KONTEN, (), {SOFTWARE: ["401", "402", "401"]})) == (SOFTWARE, "401", "kontoname", False)


def test_ac4_bei_gleichstand_der_juengste():
    assert deute("Software", KONTEN, (), {SOFTWARE: ["401", "402"]}).schluessel == "402"
    assert deute("Software", KONTEN, (), {SOFTWARE: ["402", "401"]}).schluessel == "401"
    assert deute("Software", KONTEN, (), {SOFTWARE: ["402", "401", "401", "402"]}).schluessel == "402"


def test_ac4_ohne_fruehere_entscheidung_kein_schluessel():
    assert deute("Software", KONTEN, (), {}).schluessel is None
    assert deute("Software", KONTEN, (), {REISE: ["401"]}).schluessel is None  # nur ein anderes Konto


def test_ac4_schluessel_auch_beim_frueheren_hinweis():
    d = deute("Cloud", KONTEN_CLOUD, [("Cloud", HOSTING)], {HOSTING: ["402"], CLOUD: ["401"]})
    assert werte(d) == (HOSTING, "402", "frueher", False)


def test_ac4_ohne_deutung_kein_schluessel():
    assert werte(deute("Server", KONTEN_SERVER, (), {HOSTING: ["401"], SERVER_MIETE: ["401"]})) == (None, None, None, True)
    assert werte(deute("Zahnpasta", KONTEN, (), {SOFTWARE: ["401"]})) == KEINE


def test_deute_aendert_die_eingaben_nicht():
    from belege.hinweis import deute as regel

    konten, fruehere, schluessel = dict(KONTEN), [("Cloud", HOSTING)], {SOFTWARE: ["401"]}
    regel("Software", konten, fruehere, schluessel)
    assert (konten, fruehere, schluessel) == (KONTEN, [("Cloud", HOSTING)], {SOFTWARE: ["401"]})
