"""Gesamtprüfung am DATEV-Bestand (#51), die fünf Vergleiche; Aufruf über gesamt_messen.py.

Jede Funktion `miss_…` misst einen Schritt gegen die Buchungen des Steuerbüros und trägt ihn in das `Ergebnis` ein.
"""
import re
import tempfile
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

import auslesen_messen as am
import hinweis_messen as hm
import zuordnung_messen as zm
from belege import config, kontierung, kurse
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
UNEINHEITLICH = "Sammelkonto statt Personenkonto des Lieferanten"


def ist_sammelkonto(beschriftung: str) -> bool:
    """„Diverse Lieferanten/Kreditoren“ und ähnliche: Die Beschriftung beginnt nach Satzzeichen mit „divers“ (#82)."""
    return re.sub(r"^\W+", "", beschriftung).lower().startswith("divers")


def miss_auslesen(e: Ergebnis, gebucht: list[tuple[Beleg, Rechnung]]) -> None:
    for beleg, r in gebucht:
        je_bu = [am.vergleiche(beleg.angaben, r.als_dict(z.bu)) for z in r.zeilen]
        for angabe in am.ANGABEN:  # nur die Umsatzsteuer hängt am BU; bei mehreren zählt die schlechteste
            urteil = next((u for u in ("falsch", "leer", "richtig") if u in {v[angabe] for v in je_bu}), None)
            if urteil:
                e.angaben[angabe][urteil] += 1
            else:
                e.nicht_vergleichbar[angabe] += 1
            if urteil in ("falsch", "leer"):
                b = r.als_dict("/".join(sorted({z.bu for z in r.zeilen})))
                e.abweichungen.append(Abweichung(AUSLESEN, f"{angabe} {urteil}", beleg.dateiname, f"gelesen "
                                                 f"{am._wert(beleg.angaben, angabe)}, gebucht {am._gebucht(b, angabe)}"))
    mit_ziel = [z for n, z in e.angaben.items() if n != "aussteller"]
    if not all(mit_ziel):  # eine Angabe ganz ohne vergleichbaren Wert: Das Ziel „je Angabe“ ist nicht belegbar
        return e.schliesse(AUSLESEN, Counter())
    schlechteste = min(mit_ziel, key=lambda z: z["richtig"] / z.total())
    e.schliesse(AUSLESEN, Counter({"offen" if u == "leer" else u: n for u, n in schlechteste.items()}),
                (schlechteste["richtig"] / schlechteste.total(), min(1 - z["leer"] / z.total() for z in mit_ziel)))


HOEHER = "Zahlung höher als die genannte Rechnung, keine eindeutige Sammelzahlung"
OHNE_GENANNTE = "Sammelzahlung enthält die genannte Rechnung nicht"


def _zahlungswahrheit(zahlungen: list[dict], bank: list[dict], rechnungen: list[Rechnung], belege: list[Beleg],
                      gebucht: list[tuple[Beleg, Rechnung]]) -> tuple[dict[str, set[str]], dict[str, str]]:
    """(finom_id → alle Belege, die die Zahlung begleicht; finom_id → Grund, warum keine Wahrheit feststeht).
    Eine erkannte Sammelzahlung geht vor, wenn sie die genannte Rechnung enthält; sonst ist offen, was bezahlt ist. Ist
    eine Zahlung in Euro höher als die eine Rechnung, deren Nummer sie nennt, sind weitere bezahlt, die niemand kennt."""
    beleg_zu = {id(r): b.dateiname for b, r in gebucht}
    waehrung = {b.dateiname: b.angaben.waehrung or "EUR" for b in belege}
    cent, betrag = {b.dateiname: r.brutto * 100 for b, r in gebucht}, {t["finom_id"]: abs(t["betrag"]) for t in zahlungen}
    genannt = zm.wahrheit(zahlungen, bank, rechnungen, beleg_zu)
    sammel = zm.sammel_wahrheit(zahlungen, bank, rechnungen, beleg_zu, waehrung)
    offen = {fid: OHNE_GENANNTE for fid, name in genannt.items() if fid in sammel and name not in sammel[fid]}
    offen |= {fid: HOEHER for fid, name in genannt.items()
              if fid not in sammel and waehrung[name] == "EUR" and betrag[fid] > cent[name]}
    einzeln = {fid: {name} for fid, name in genannt.items() if fid not in offen}
    return (einzeln | {fid: s for fid, s in sammel.items() if fid not in offen}), offen


def miss_zuordnen(e: Ergebnis, belege: list[Beleg], gebucht: list, rechnungen: list[Rechnung], blatt: Path,
                  finom: list[Path]) -> dict[str, int]:
    """Zahlungen aus dem Export; ohne ihn die Bankzeilen des Kontoblatts ohne Belegfeld 1 (Näherung). Gibt je Beleg die
    Summe der einzelnen Zahlungen in Cent zurück, die BuHa ihm zuordnet (wie `zuordnung.lies_euro`)."""
    bank = zm.bankzahlungen(blatt)
    alle = zm.finom_zeilen(finom) if finom else [
        {"finom_id": f"K{i}", "datum": p["datum"], "status": "Completed", "waehrung": "EUR", "zweck": "",
         "betrag": -p["cent"] if roh["soll"] else p["cent"], "gegenpartei": roh["Beschriftung Konto"]}
        for i, (p, roh) in enumerate(zip(bank, kontozeilen(blatt, bank=True), strict=True))]
    e.luecken.update(p["datum"][:7] for p in bank if not any(
        abs(t["betrag"]) == p["cent"] and zm._tage(t["datum"], p["datum"]) <= zm.TAGE for t in alle))
    zahlungen = zm.gebuchter_zeitraum(alle, bank)
    wahrheit, ohne = _zahlungswahrheit(zahlungen, bank, rechnungen, belege, gebucht)
    for t in zahlungen:
        if t["finom_id"] in ohne:
            e.offen[ZUORDNEN][f"{t['datum']} {t['betrag'] / 100:.2f} {t['gegenpartei']}"] = ohne[t["finom_id"]]
    _, zugeordnet = zm._drei_schritte(zahlungen, [(b.dateiname, b.angaben) for b in belege])
    zaehler, gezahlt = Counter(), Counter()
    for t in zahlungen:
        ist, soll = zugeordnet.get(t["finom_id"], set()), wahrheit.get(t["finom_id"])
        if len(ist) == 1:  # Sammelzahlungen gibt es nur für Belege in Euro, dort zählt der Betrag nicht
            gezahlt[min(ist)] += abs(t["betrag"])
        if soll is None:
            continue
        urteil = "offen" if not ist else "richtig" if ist == soll else "falsch"
        zaehler[urteil] += 1
        if urteil != "richtig":
            ursache = "anderer Beleg zugeordnet" if ist else "kein Beleg zugeordnet"
            e.abweichungen.append(Abweichung(ZUORDNEN, ursache, ", ".join(sorted(soll)), f"{t['datum']} "
                                  f"{t['betrag'] / 100:.2f} {t['gegenpartei']}, zugeordnet {', '.join(sorted(ist)) or '–'}"))
    e.schliesse(ZUORDNEN, zaehler, naeherung=not finom)
    return gezahlt


def miss_vorschlag(e: Ergebnis, belege: list[Beleg], gebucht: list, rechnungen: list, k: config.Konfiguration) -> list[Fall]:
    """Eingaben wie `cmd_kontieren`, ohne Entscheidungen des Betreibers; gelernt ohne alle Zeilen der eigenen Rechnung."""
    haeufig = kontierung.haeufige_woerter(kontierung.lerne([z.buchung for r in rechnungen for z in r.zeilen]),
                                          [b.text for b in belege])
    eigene = k.regeln.empfaenger + k.regeln.anschrift
    aufwand = kontierung.AUFWAND_SKR03 if k.datev.kontenrahmen.upper() == "SKR03" else kontierung.AUFWAND_SKR04
    faelle, zaehler = [], Counter()
    for b, r in gebucht:
        regelwerk = kontierung.lerne([z.buchung for x in rechnungen if x is not r for z in x.zeilen])
        v = kontierung.schlage_vor(b.angaben, regelwerk, b.text, eigene, haeufig=haeufig, aufwand=aufwand,
                                   firma=k.datev.firma)
        f = Fall(b, r, v, kontierung.stufe(v, regelwerk), karte=privat_bezahlt(b.text, k.regeln),
                 bar=(v.konto is None or v.konto in KREDITOREN) and bar_bezahlt(b.text))
        faelle.append(f)
        ist = {(v.gegenkonto, s) for s, _ in v.teile} or {(v.gegenkonto, v.schluessel)}
        soll = {(z.buchung.gegenkonto, z.buchung.schluessel) for z in r.zeilen}
        sammel = v.konto is not None and v.konto != r.konto and ist_sammelkonto(r.zeilen[0].buchung.name)
        ursachen = ["Personenkonto"] if v.konto != r.konto and not sammel else []
        if len(ist) != len(soll):
            ursachen.append(AUFTEILUNG)
        else:
            ursachen += [n for i, n in enumerate(("Gegenkonto", "Schlüssel")) if {x[i] for x in ist} != {x[i] for x in soll}]
        if f.stufe[0] == "unsicher":
            urteil, e.offen[VORSCHLAG][b.dateiname] = "offen", ", ".join(v.gruende)
        else:
            urteil = "falsch" if ursachen else "uneinheitlich" if sammel else "richtig"
            werte = f"vorgeschlagen {v.konto} {sorted(ist)}, gebucht {r.konto} {sorted(soll)}, {f.stufe[0]}: {f.stufe[1]}"
            if urteil == "uneinheitlich":
                e.uneinheitlich[VORSCHLAG][b.dateiname] = werte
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
    # #140: Kursdifferenz-Posten gesondert, nicht im Vergleich; die Kursdifferenzbuchung des Steuerbüros gilt als erklärt
    posten = paket.posten_aus_buchungen([{**w, "kursdifferenz": 0} for w in gebucht], inhalte, verrechnung or 0)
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


OHNE_KURSDIFFERENZKONTO = "Kursdifferenz, aber kein Kursdifferenzkonto eingerichtet"


def _uebergeben(faelle: list[Fall], gezahlt: dict[str, int], k: config.Konfiguration) -> tuple[list[dict], dict[str, str]]:
    """(gebucht, SHA-256 → Grund für offen) wie `uebergaben.bestand`, aus einem Speicher in einem Wegwerfordner. Kurse
    (#140) nur lesend aus der Kursdatei im Daten-Ordner der Messung; ohne sie bleiben Fremdwährungsbelege offen."""
    tabelle = kurse.lies(k.zustand_pfad.parent / kurse.DATEI)
    offen = {f.beleg.sha256: "mit privater Karte bezahlt" for f in faelle if f.karte}  # nimmt der Betrieb nicht an
    dabei = [f for f in faelle if not f.karte]
    with tempfile.TemporaryDirectory(prefix="gesamtpruefung-") as weg:
        speicher = Speicher(Path(weg) / "buchungen.sqlite")
        speicher.speichere([zeile(f.beleg, f.beleg.angaben, f.vorschlag, *f.stufe, "") for f in dabei], {}, [],
                           [f.beleg.sha256 for f in dabei if f.bar])
        fremd = [f for f in dabei if f.fremd]
        gebucht, rest = speicher.gebuchte(date.min, date.max, {f.beleg.sha256: f.beleg.angaben.art for f in dabei},
                                          {f.beleg.sha256: kurse.euro_betrag(tabelle, f.beleg.angaben) for f in fremd},
                                          {f.beleg.sha256: gezahlt.get(f.beleg.dateiname) for f in fremd})
    offen |= {w["sha256"]: w["grund"] for w in rest}
    if not k.datev.verrechnungskonto:
        offen |= {w["sha256"]: "privat bezahlt, aber kein Verrechnungskonto eingerichtet" for w in gebucht if w["privat"]}
    if not k.datev.kursdifferenzkonto:
        offen |= {w["sha256"]: OHNE_KURSDIFFERENZKONTO for w in gebucht if w.get("kursdifferenz")}
    return [w for w in gebucht if w["sha256"] not in offen], offen


def miss_paket(e: Ergebnis, faelle: list[Fall], gezahlt: dict[str, int], dateien: dict[str, bytes],
               k: config.Konfiguration) -> None:
    """gezahlt: aus `miss_zuordnen`, für die Kursdifferenz von Belegen in fremder Währung (#140)."""
    gebucht, offen = _uebergeben(faelle, gezahlt, k)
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
            # Sammelkonto im Soll (#82): BuHas Personenkonto gilt, verglichen wird der Rest
            sammel = (ist and ist[0][2] is not None and ist[0][2] != r.konto
                      and (ist[0][2] in KREDITOREN or ist[0][2] in DEBITOREN) and ist_sammelkonto(r.zeilen[0].buchung.name))
            verglichen = [(*z[:2], ist[0][2], *z[3:]) for z in soll] if sammel else soll
            ursachen = _paketursachen(ist, verglichen, sha in privat)
            urteil = "falsch" if ursachen else "uneinheitlich" if sammel else "richtig"
            werte = f"BuHa {_zeilentext(ist)}, Steuerbüro {_zeilentext(soll)}"
            if urteil == "uneinheitlich":
                e.uneinheitlich[PAKET][name] = werte
            e.abweichungen += [Abweichung(PAKET, u, name, werte) for u in ursachen]
        zaehler[urteil] += 1
        e.zaehle(PAKET, f, urteil)
    e.schliesse(PAKET, zaehler)


def _zeilentext(zeilen: list[tuple]) -> str:
    return " + ".join(" ".join(str(wert or "–") for wert in z) for z in zeilen)
