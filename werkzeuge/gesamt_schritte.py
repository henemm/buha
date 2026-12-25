"""Gesamtprüfung am DATEV-Bestand (#51), die fünf Vergleiche; Aufruf über gesamt_messen.py.

Jede Funktion `miss_…` misst einen Schritt gegen die Buchungen des Steuerbüros und trägt ihn in das `Ergebnis` ein.
"""
import tempfile
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

import auslesen_messen as am
import hinweis_messen as hm
import zuordnung_messen as zm
from belege import config, kontierung
from belege.archiv import dokument_schluessel
from belege.buchungen import DEBITOREN, KREDITOREN, Speicher, zeile
from belege.datev import paket
from belege.erkennung import bar_bezahlt, normiert, privat_bezahlt
from belege.hinweis import FRUEHER, deute
from gesamt_daten import (AUSLESEN, HINWEIS, PAKET, VORSCHLAG, ZUORDNEN, Abweichung, Beleg, Ergebnis, Fall, Rechnung,
                          kontozeilen)

FELDER = ("Betrag", "Soll/Haben", "Personenkonto", "Gegenkonto", "Schlüssel", "Datum", "Belegfeld 1")
AUFTEILUNG = "Aufteilung weicht ab"
PRIVAT = "privat bezahlt: Verrechnungskonto statt Lieferant"


def miss_auslesen(e: Ergebnis, gebucht: list[tuple[Beleg, Rechnung]]) -> None:
    for beleg, r in gebucht:
        je_bu = [am.vergleiche(beleg.angaben, r.als_dict(z.bu)) for z in r.zeilen]
        for angabe in am.ANGABEN:  # nur die Umsatzsteuer hängt am BU; bei mehreren zählt die schlechteste
            urteil = next((u for u in ("falsch", "leer", "richtig") if u in {v[angabe] for v in je_bu}), None)
            if urteil:
                e.angaben[angabe][urteil] += 1
            if urteil in ("falsch", "leer"):
                b = r.als_dict("/".join(sorted({z.bu for z in r.zeilen})))
                e.abweichungen.append(Abweichung(AUSLESEN, f"{angabe} {urteil}", beleg.dateiname, f"gelesen "
                                                 f"{am._wert(beleg.angaben, angabe)}, gebucht {am._gebucht(b, angabe)}"))
    mit_ziel = [z for n, z in e.angaben.items() if n != "aussteller" and z]
    if not mit_ziel:
        return e.schliesse(AUSLESEN, Counter())
    schlechteste = min(mit_ziel, key=lambda z: z["richtig"] / z.total())
    e.schliesse(AUSLESEN, Counter({"offen" if u == "leer" else u: n for u, n in schlechteste.items()}),
                (schlechteste["richtig"] / schlechteste.total(), min(1 - z["leer"] / z.total() for z in mit_ziel)))


def miss_zuordnen(e: Ergebnis, belege: list[Beleg], gebucht: list, rechnungen: list[Rechnung], blatt: Path,
                  finom: list[Path]) -> None:
    """Zahlungen aus dem Export; ohne ihn die Bankzeilen des Kontoblatts ohne Belegfeld 1 (Näherung)."""
    bank = zm.bankzahlungen(blatt)
    alle = zm.finom_zeilen(finom) if finom else [
        {"finom_id": f"K{i}", "datum": p["datum"], "status": "Completed", "waehrung": "EUR", "zweck": "",
         "betrag": -p["cent"] if roh["soll"] else p["cent"], "gegenpartei": roh["Beschriftung Konto"]}
        for i, (p, roh) in enumerate(zip(bank, kontozeilen(blatt, bank=True), strict=True))]
    e.luecken.update(p["datum"][:7] for p in bank if not any(
        abs(t["betrag"]) == p["cent"] and zm._tage(t["datum"], p["datum"]) <= zm.TAGE for t in alle))

    def melde(urteil, t, ist, soll):
        if urteil in ("falsch", "offen"):
            ursache = "anderer Beleg zugeordnet" if urteil == "falsch" else "kein Beleg zugeordnet"
            e.abweichungen.append(Abweichung(ZUORDNEN, ursache, soll, f"{t['datum']} {t['betrag'] / 100:.2f} "
                                             f"{t['gegenpartei']}, zugeordnet {ist}"))

    z = zm.messe_gelesen(zm.gebuchter_zeitraum(alle, bank), bank, rechnungen, [(b.dateiname, b.angaben) for b in belege],
                         {id(r): b.dateiname for b, r in gebucht}, melde)
    e.schliesse(ZUORDNEN, Counter({u: z[("gesamt", u)] for u in ("richtig", "falsch", "offen")}), naeherung=not finom)


def miss_vorschlag(e: Ergebnis, belege: list[Beleg], gebucht: list, rechnungen: list, k: config.Konfiguration) -> list[Fall]:
    """Eingaben wie `cmd_kontieren`, ohne Entscheidungen des Betreibers; gelernt ohne alle Zeilen der eigenen Rechnung."""
    haeufig = kontierung.haeufige_woerter(kontierung.lerne([z.buchung for r in rechnungen for z in r.zeilen]),
                                          [b.text for b in belege])
    eigene = k.regeln.empfaenger + k.regeln.anschrift
    aufwand = kontierung.AUFWAND_SKR03 if k.datev.kontenrahmen.upper() == "SKR03" else kontierung.AUFWAND_SKR04
    faelle, zaehler = [], Counter()
    for b, r in gebucht:
        regelwerk = kontierung.lerne([z.buchung for x in rechnungen if x is not r for z in x.zeilen])
        v = kontierung.schlage_vor(b.angaben, regelwerk, b.text, eigene, haeufig=haeufig, aufwand=aufwand)
        f = Fall(b, r, v, kontierung.stufe(v, regelwerk), karte=privat_bezahlt(b.text, k.regeln),
                 bar=(v.konto is None or v.konto in KREDITOREN) and bar_bezahlt(b.text))
        faelle.append(f)
        ist = {(v.gegenkonto, s) for s, _ in v.teile} or {(v.gegenkonto, v.schluessel)}
        soll = {(z.buchung.gegenkonto, z.buchung.schluessel) for z in r.zeilen}
        ursachen = ["Personenkonto"] if v.konto != r.konto else []
        if len(ist) != len(soll):
            ursachen.append(AUFTEILUNG)
        else:
            ursachen += [n for i, n in enumerate(("Gegenkonto", "Schlüssel")) if {x[i] for x in ist} != {x[i] for x in soll}]
        if f.stufe[0] == "unsicher":
            urteil, e.offen[VORSCHLAG][b.dateiname] = "offen", ", ".join(v.gruende)
        else:
            urteil = "falsch" if ursachen else "richtig"
            werte = f"vorgeschlagen {v.konto} {sorted(ist)}, gebucht {r.konto} {sorted(soll)}, {f.stufe[0]}: {f.stufe[1]}"
            e.abweichungen += [Abweichung(VORSCHLAG, u, b.dateiname, werte) for u in ursachen]
        zaehler[urteil] += 1
        e.zaehle(VORSCHLAG, f, urteil)
    e.schliesse(VORSCHLAG, zaehler)
    return faelle


def miss_hinweis(e: Ergebnis, blatt: Path) -> None:
    """Wie `hinweis_messen.messe`: der Buchungstext als Hinweis, gedeutet ohne die eigene Zeile."""
    zeilen, zaehler = hm.rechnungszeilen(blatt), Counter()
    for i, (datum, gegen, _, _, text) in enumerate(zeilen):
        andere = zeilen[:i] + zeilen[i + 1:]
        d = deute(text, {g: name for _, g, name, _, _ in andere if name}, [(t, g) for _, g, _, _, t in andere], {})
        urteil = "offen" if d.konto is None else "richtig" if d.konto == gegen else "falsch"
        zaehler[urteil] += 1
        if urteil == "falsch":
            quelle = "früherer Hinweis" if d.quelle == FRUEHER else "Kontoname"
            e.abweichungen.append(Abweichung(HINWEIS, f"{quelle} führt zu anderem Konto", f"Buchung vom {datum}",
                                             f"„{text}“: gedeutet {d.konto}, gebucht {gegen}"))
    e.schliesse(HINWEIS, zaehler)


# ---- Quartalspaket -----------------------------------------------------------------------------------------------

class Leser(dict):
    """Steht für das Archiv: Dokumentschlüssel → Inhalt, nur im Speicher."""
    lese, existiert = dict.__getitem__, dict.__contains__


def _stapelzeilen(gebucht: list[dict], inhalte: Leser, verrechnung: int | None) -> dict[str, list[tuple]]:
    """SHA-256 → Zeilen in der Folge von FELDER, aus Sicht des Personenkontos."""
    posten = paket.posten_aus_buchungen(gebucht, inhalte, verrechnung or 0)
    ergebnis = defaultdict(list)
    for b in paket._buchungen(posten, {}, 0, False):
        seite, konto, gegen = b.soll_haben, b.konto, b.gegenkonto
        if konto not in DEBITOREN:  # Aufwand an Kreditor
            seite, konto, gegen = "H" if seite == "S" else "S", gegen, konto
        ergebnis[dict(b.zusatz)["Beleg-SHA256"]].append(
            (b.umsatz, seite, konto, gegen, kontierung.vereinheitlicht(b.bu), b.belegdatum.isoformat(),
             normiert(b.belegfeld1)))
    return ergebnis


def _paketursachen(ist: list[tuple], soll: list[tuple], privat: bool) -> list[str]:
    """Je abweichender Angabe eine Ursache; bei anderer Zeilenzahl steht die Aufteilung für Betrag, Konto und Schlüssel."""
    geteilt = len(ist) != len(soll)
    spalte = set if geteilt else sorted
    ursachen = [AUFTEILUNG] if geteilt else []
    for i, feld in enumerate(FELDER):
        if spalte(z[i] for z in ist) != spalte(z[i] for z in soll) and not (
                geteilt and feld in ("Betrag", "Gegenkonto", "Schlüssel")):
            ursachen.append(PRIVAT if privat and feld == "Personenkonto" else feld)
    return ursachen or ([] if sorted(ist) == sorted(soll) else [AUFTEILUNG])


def _uebergeben(faelle: list[Fall], k: config.Konfiguration) -> tuple[list[dict], dict[str, str]]:
    """(gebucht, SHA-256 → Grund für offen) wie im Betrieb, aus einem Speicher in einem Wegwerfordner."""
    offen = {f.beleg.sha256: "mit privater Karte bezahlt" for f in faelle if f.karte}  # nimmt der Betrieb nicht an
    dabei = [f for f in faelle if not f.karte]
    with tempfile.TemporaryDirectory(prefix="gesamtpruefung-") as weg:
        speicher = Speicher(Path(weg) / "buchungen.sqlite")
        speicher.speichere([zeile(f.beleg, f.beleg.angaben, f.vorschlag, *f.stufe, "") for f in dabei], {}, [],
                           [f.beleg.sha256 for f in dabei if f.bar])
        gebucht, rest = speicher.gebuchte(date.min, date.max, {f.beleg.sha256: f.beleg.angaben.art for f in dabei},
                                          {f.beleg.sha256: None for f in dabei if f.fremd})
    offen |= {w["sha256"]: w["grund"] for w in rest}
    if not k.datev.verrechnungskonto:
        offen |= {w["sha256"]: "privat bezahlt, aber kein Verrechnungskonto eingerichtet" for w in gebucht if w["privat"]}
    return [w for w in gebucht if w["sha256"] not in offen], offen


def miss_paket(e: Ergebnis, faelle: list[Fall], dateien: dict[str, bytes], k: config.Konfiguration) -> None:
    gebucht, offen = _uebergeben(faelle, k)
    inhalte = Leser({dokument_schluessel(f.beleg.sha256): dateien[f.beleg.dateiname] for f in faelle})
    zeilen = _stapelzeilen(gebucht, inhalte, k.datev.verrechnungskonto)
    privat = {w["sha256"] for w in gebucht if w["privat"]}
    zaehler = Counter()
    for f in faelle:
        name, sha, r = f.beleg.dateiname, f.beleg.sha256, f.rechnung
        if sha in offen:
            urteil, e.offen[PAKET][name] = "offen", offen[sha]
        else:  # ein gekürztes Belegfeld 1 zählt als gleich, wie in `auslesen_messen.vergleiche`
            ist = [(*z[:-1], r.nummer if z[-1].startswith(r.nummer) else z[-1]) for z in zeilen[sha]]
            soll = [(z.betrag, "S" if z.soll else "H", r.konto, z.buchung.gegenkonto, z.buchung.schluessel, r.datum,
                     r.nummer) for z in r.zeilen]
            ursachen = _paketursachen(ist, soll, sha in privat)
            urteil = "falsch" if ursachen else "richtig"
            werte = f"BuHa {_zeilentext(ist)}, Steuerbüro {_zeilentext(soll)}"
            e.abweichungen += [Abweichung(PAKET, u, name, werte) for u in ursachen]
        zaehler[urteil] += 1
        e.zaehle(PAKET, f, urteil)
    e.schliesse(PAKET, zaehler)


def _zeilentext(zeilen: list[tuple]) -> str:
    return " + ".join(" ".join(str(wert or "–") for wert in z) for z in zeilen)
