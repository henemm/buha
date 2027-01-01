"""Der Konnektor für die Claude-App (MCP über HTTP, Protokoll von Hand): Protokoll, Lese- und Schreibwerkzeuge.

Eine JSON-RPC-Nachricht hinein, eine Antwort heraus (Weg POST /mcp in dienst.py). Die Lesewerkzeuge lesen nur den lokalen
Index und die Merkliste, wie /api/belege und /api/aufgaben; sie öffnen das Archiv nicht und schreiben nichts. Die beiden
Schreibwerkzeuge (#17, ADR-0010) archivieren einen offenen Anhang, lassen ihn weg oder holen einen weggelassenen zurück,
über denselben Weg wie die Knöpfe der Web-App (Zugang.entscheiden); löschen kann keins. Für die Buchungen (#97) liest
Zugang.buchungen dasselbe wie die Prüfansicht, und Zugang.buchung entscheidet wie „Stimmt so“ und „Ändern“. Kontobewegungen (#511, ADR-0055)
liest Zugang.zahlungen nur, mit dem Stand der Web-App; Kontostand und IBAN gibt es hier nicht. Alle Wortlaute stehen im Textkatalog unter konnektor.…
(texte_de.KONNEKTOR), Quelle und Art wie in der Web-App.
"""
from __future__ import annotations

import math
import re
import unicodedata
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime
from zoneinfo import ZoneInfo

from . import manifest, texte_de, vorlage, zahlungsstand
from .eingang import kern
from .erkennung import _klein, normiert
from .kontierung import MEHRERE

PROTOKOLLE = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
VERSION = "1"
BERLIN = ZoneInfo("Europe/Berlin")
_MONAT = re.compile(r"(\d{4})-(0[1-9]|1[0-2])")
_TAG = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
ZAHLUNGEN_MAX = 50  # #511: höchstens so viele Kontobewegungen je Antwort, die Antwort sagt es
_HEX = re.compile(r"[0-9a-f]+")
GRUENDE = ("kein-beleg", "falsche-zahlung")  # #378: wie POST /api/buchungen/{sha}/stimmt-nicht
ANGABEN = {"monat": {"type": "string"}, "kennung": {"type": "string", "minLength": vorlage.MIN_PRAEFIX},
           "suche": {"type": "string"}, "lieferant": {"type": "integer"}, "konto": {"type": "integer"},
           "steuer": {"type": "string"}, "grund": {"type": "string", "enum": list(GRUENDE)},
           "von": {"type": "string"}, "bis": {"type": "string"}, "name": {"type": "string"}, "betrag": {"type": "number"},
           "nur_offene": {"type": "boolean"}}
# Werkzeuge: (interner Name, Angaben, Pflichtangaben, Wirkung). Texte: konnektor.werkzeug.<name>.name/.titel/.text
WERKZEUGE = (
    ("offen", [], [], "lesen"),
    ("monat", ["monat"], ["monat"], "lesen"),
    ("lesen", ["kennung"], ["kennung"], "lesen"),
    ("weggelassen", [], [], "lesen"),
    ("archivieren", ["kennung"], ["kennung"], "schreiben"),
    ("weglassen", ["kennung"], ["kennung"], "schreiben"),
    ("zurueckholen", ["kennung"], ["kennung"], "schreiben"),
    ("buchungen", [], [], "lesen"),
    ("auswahl", ["suche"], [], "lesen"),
    ("entscheiden", ["kennung", "lieferant", "konto", "steuer"], ["kennung"], "schreiben"),
    ("stimmt_nicht", ["kennung", "grund"], ["kennung", "grund"], "schreiben"),
    ("stimmt_nicht_zurueck", ["kennung"], ["kennung"], "schreiben"),
    ("zahlungen", ["von", "bis", "name", "betrag", "nur_offene"], [], "lesen"),
)


class Fehler(Exception):
    """Fachlicher Fehler eines Werkzeugs; der Text steht unter konnektor.fehler.<code>."""

    def __init__(self, code: str, **angaben):
        super().__init__(code)
        self.code, self.angaben = code, angaben


@dataclass
class Zugang:
    konfig: object  # config.Konfiguration oder None (ohne config.toml)
    basis: str  # Adresse der Web-App (Einstellungen.basis), für den Verweis auf das Original
    entscheiden: Callable[[str, str], None] | None = None  # (Prüfsumme, Weg) wie die Knöpfe; wirft Fehler(<Fehlerwort>)
    nur_lesen: bool = False  # Abnahme-Instanz (BUHA_NUR_LESEN, #62): kein Schreibwerkzeug wirkt
    buchungen: Callable[[], tuple[list[dict], dict]] | None = None  # #97: (offene, auswahl) wie /api/aufgaben; wirft Fehler
    buchung: Callable[[str, int, int, str | None], bool] | None = None  # #97: entscheide(); True: Regel entstand
    stimmt_nicht: Callable[[str, str | None], list[str] | None] | None = None  # #378: (sha, Grund; None: zurücknehmen) -> offene Zahlungen
    zahlungen: Callable[[], list[dict]] | None = None  # #511: alle Kontobewegungen mit Stand (zahlungsstand.lies); wirft Fehler


def t(schluessel: str, /, **angaben) -> str:
    return texte_de.KONNEKTOR["konnektor." + schluessel].format(**angaben)


def werkzeuge() -> list[dict]:
    """Die Werkzeuge, wie die Claude-App sie sieht; Namen, Beschreibungen und Angaben aus dem Textkatalog."""
    return [{
        "name": t(f"werkzeug.{name}.name"), "title": t(f"werkzeug.{name}.titel"), "description": t(f"werkzeug.{name}.text"),
        "inputSchema": {"type": "object", "properties": {a: dict(ANGABEN[a], description=_angabe(name, a, wirkung)) for a in angaben},
                        "additionalProperties": False, "required": list(pflicht)},
        "annotations": {"readOnlyHint": wirkung == "lesen", "destructiveHint": False, "idempotentHint": wirkung == "lesen",
                        "openWorldHint": False},
    } for name, angaben, pflicht, wirkung in WERKZEUGE]


def _angabe(name: str, a: str, wirkung: str) -> str:
    """Beschreibung einer Angabe; die Kennung der Schreibwerkzeuge meint einen (weggelassenen) Anhang oder eine Buchung."""
    if wirkung != "schreiben" or a != "kennung":
        return t("angabe." + a)
    return t("angabe.kennung." + {"zurueckholen": "weggelassen", "entscheiden": "buchung",
                                                  "stimmt_nicht": "buchung", "stimmt_nicht_zurueck": "beleg"}.get(name, "anhang"))


def _passt(wert, art: str) -> bool:
    if art == "boolean" or isinstance(wert, bool):
        return art == "boolean" and isinstance(wert, bool)
    if art == "number":
        return isinstance(wert, (int, float)) and abs(wert) < 1e12  # auch kein NaN, kein Unendlich
    return isinstance(wert, int if art == "integer" else str)


def _intern(name, eingabe) -> str:
    """Interner Name des Werkzeugs; LookupError, wenn es keins gibt, Fehler("eingabe") bei unpassenden Angaben."""
    for intern, angaben, pflicht, _ in WERKZEUGE:
        if name == t(f"werkzeug.{intern}.name"):
            eingabe = {} if eingabe is None else eingabe
            if not isinstance(eingabe, dict) or set(eingabe) - set(angaben) or set(pflicht) - set(eingabe) or \
                    not all(_passt(w, ANGABEN[a]["type"]) for a, w in eingabe.items()):
                raise Fehler("eingabe")
            return intern
    raise LookupError(name)


# ---- Ausgabe: kurzer Text für das Gespräch, Zeiten in Europe/Berlin -------------------------------------------------

def _ort(zeit: str) -> datetime:
    return datetime.fromisoformat(zeit).astimezone(BERLIN)


def _zeit(zeit: str | None) -> str:
    return t("aus.uhr", zeit=_ort(zeit).strftime("%d.%m.%Y, %H:%M")) if zeit else "–"


def _absender(von: str | None, ersatz: str = "") -> str:
    """Anzeigename ohne die Adresse in spitzen Klammern (wie die Web-App), sonst der ganze Kopf."""
    if not von:
        return ersatz
    return re.sub(r"\s*<[^<>]*>\s*$", "", von).replace('"', "").strip() or von


def _betreff(betreff: str | None) -> str:
    return f"„{betreff}“" if betreff else ""


def _groesse(n: int) -> str:
    """Wie die Web-App: KB = 1024 Byte aufgerundet, ab 1024 KB in MB mit einer Nachkommastelle."""
    kb = math.ceil(n / 1024)
    return f"{kb} KB" if kb < 1024 else f"{n / 1048576:.1f}".removesuffix(".0").replace(".", ",") + " MB"


def _art(e: manifest.Eintrag, profil: bool = False) -> str:
    art = texte_de.TEXTE.get("art." + e.format, texte_de.TEXTE["art.sonstig"])
    if profil and e.format == "zugferd" and e.erkennung.get("profil"):
        art += f" ({e.erkennung['profil']})"
    return art


def _zeile(teile) -> str:
    return "• " + " · ".join(teil for teil in teile if teil)


def _wann(e: manifest.Eintrag) -> str:
    return e.empfangen_am or e.aufgenommen_am  # wie in der Web-App: Eingang, sonst Archivierung


def _monat_von(e: manifest.Eintrag) -> tuple[int, int]:
    d = _ort(_wann(e))
    return d.year, d.month


def _monat_name(jahr: int, monat: int) -> str:
    return f"{t(f'monat.{monat}')} {jahr}"


# ---- Die drei Werkzeuge --------------------------------------------------------------------------------------------

def _anhang_teile(an: dict) -> tuple:
    """Datum, Absender, Betreff und Datei eines Anhangs der Merkliste."""
    datum = date.fromisoformat(an["datum"][:10]).strftime("%d.%m.%Y") if an.get("datum") else ""
    return datum, _absender(an.get("von")), _betreff(an.get("betreff")), an.get("dateiname")


def _liste(stand: str, art: str):
    """Wie /api/aufgaben: Anhänge der Merkliste mit diesem Stand, neueste zuerst; keine Mail-Kennungen."""
    def ausfuehren(z: Zugang, a: dict) -> str:
        zustand = kern.lade_zustand(z.konfig.zustand_pfad)
        treffer = sorted(vorlage.mit_stand(zustand, stand).items(), key=lambda p: (p[1].get("datum") or "", p[0]), reverse=True)
        if not treffer:
            return t(f"aus.{art}.keine")
        zeilen = [t(f"aus.{art}.eins") if len(treffer) == 1 else t(f"aus.{art}.viele", n=len(treffer))]
        for h, an in treffer:
            grund = t("aus.grund", grund=an.get("grund")) if stand == vorlage.OFFEN else ""
            if stand == vorlage.WEGLASSEN and an.get("automatisch") and an.get("modell_grund"):  # #163
                grund = texte_de.TEXTE["weggelassen.automatisch"].format(grund=an["modell_grund"])
            zeilen.append(_zeile((*_anhang_teile(an), grund, t("aus.kennung", k=h[:vorlage.KURZ]))))
        return "\n".join(zeilen)
    return ausfuehren


def _monat(z: Zugang, a: dict) -> str:
    treffer = _MONAT.fullmatch(a["monat"].strip())
    if not treffer:
        raise Fehler("monat")
    ziel = (int(treffer[1]), int(treffer[2]))
    eintraege = sorted(manifest.lese_index(z.konfig.index_pfad), key=lambda e: (_wann(e), e.sha256), reverse=True)
    belege, name = [e for e in eintraege if _monat_von(e) == ziel], _monat_name(*ziel)
    if not belege:
        zahl = sorted(Counter(_monat_von(e) for e in eintraege).items(), reverse=True)[:12]
        andere = ", ".join(f"{_monat_name(*m)} ({n})" for m, n in zahl)
        return t("aus.monat.keine", monat=name) + "\n" + (t("aus.monat.andere", monate=andere) if zahl else t("aus.monat.leer"))
    zeilen = [t("aus.monat.eins", monat=name) if len(belege) == 1 else t("aus.monat.viele", monat=name, n=len(belege))]
    zeilen += [_zeile((_ort(_wann(e)).strftime("%d.%m."), _absender(e.quell_info.get("von"), e.dateiname),
                       _betreff(e.quell_info.get("betreff")), e.dateiname, _art(e), t("aus.kennung", k=e.sha256[:vorlage.KURZ])))
               for e in belege]
    return "\n".join(zeilen)


def _beleg(z: Zugang, kennung: str) -> manifest.Eintrag:
    """Der eine archivierte Beleg, dessen Prüfsumme mit der Kennung beginnt."""
    k = kennung.strip().lower()
    if len(k) < vorlage.MIN_PRAEFIX or not _HEX.fullmatch(k):
        raise Fehler("kennung.kurz")
    treffer = {e.sha256: e for e in manifest.lese_index(z.konfig.index_pfad) if e.sha256.startswith(k)}
    if len(treffer) != 1:
        raise Fehler("kennung.mehrere" if treffer else "kennung.keiner", k=kennung)
    return next(iter(treffer.values()))


def _lesen(z: Zugang, a: dict) -> str:
    """Ein Beleg mit allen Angaben zur Herkunft; die Kennung sind die ersten Zeichen der Prüfsumme."""
    e = _beleg(z, a["kennung"])
    von, betreff = e.quell_info.get("von"), e.quell_info.get("betreff")
    zeilen = [_absender(von, e.dateiname), betreff and t("aus.betreff", wert=betreff),
              t("aus.eingegangen", wert=_zeit(e.empfangen_am)), t("aus.archiviert", wert=_zeit(e.aufgenommen_am)),
              t("aus.quelle", wert=texte_de.TEXTE.get("quelle." + e.quelle, e.quelle)), von and t("aus.von", wert=von),
              t("aus.datei", wert=f"{e.dateiname} · {_groesse(e.groesse)}"), t("aus.art", wert=_art(e, profil=True)),
              t("aus.kennung_voll", wert=e.sha256), t("aus.original", adresse=f"{z.basis}/api/belege/{e.sha256}/datei")]
    return "\n".join(zeile for zeile in zeilen if zeile)


def _anhang(z: Zugang, kennung: str, stand: str) -> tuple[str, dict]:
    """Der eine Anhang der Merkliste mit diesem Stand, dessen Prüfsumme mit der Kennung beginnt (wie beleg_lesen)."""
    k = kennung.strip().lower()
    if len(k) < vorlage.MIN_PRAEFIX or not _HEX.fullmatch(k):
        raise Fehler("kennung.kurz")
    try:
        zustand = kern.lade_zustand(z.konfig.zustand_pfad)
    except (OSError, ValueError):
        raise Fehler("merkliste") from None
    if not isinstance(zustand, dict) or not isinstance(zustand.get("anhaenge", {}), dict):
        raise Fehler("merkliste")
    treffer = {h: an for h, an in vorlage.mit_stand(zustand, stand).items() if h.startswith(k)}
    if len(treffer) != 1:
        art = "anhang" if stand == vorlage.OFFEN else "weggelassen"
        raise Fehler(f"{art}.mehrere" if treffer else f"{art}.keiner", k=kennung)
    return next(iter(treffer.items()))


def _schreiben(weg: str, stand: str = vorlage.OFFEN):
    """Werkzeug für einen Weg der Knöpfe: den Anhang finden, dann entscheiden (nur_lesen prüft schon `aufrufen`)."""
    def ausfuehren(z: Zugang, a: dict) -> str:
        h, an = _anhang(z, a["kennung"], stand)
        z.entscheiden(h, weg)
        return t("aus.entschieden." + weg, anhang=" · ".join(teil for teil in _anhang_teile(an) if teil))
    return ausfuehren


# ---- Buchungen prüfen (#97): Lesen und Entscheiden über Zugang.buchungen/.buchung, wie die Prüfansicht -----------------

def _euro(cent: int) -> str:
    return f"{cent // 100:,}".replace(",", ".") + f",{cent % 100:02d} €"


def _datum(iso: str | None) -> str:
    return date.fromisoformat(iso[:10]).strftime("%d.%m.%Y") if iso else ""


def _nr(wert: dict | None) -> str:
    """„Name (Nummer)“ eines Lieferanten oder Kontos; ohne Vorschlag „kein Vorschlag“."""
    if wert is None:
        return t("aus.buchung.kein")
    return t("aus.buchung.nummer", name=wert["name"], nummer=wert["nummer"]) if wert["name"] else str(wert["nummer"])


def _buchungen(z: Zugang, a: dict) -> str:
    offen = z.buchungen()[0]
    if not offen:
        return t("aus.buchungen.keine")
    zeilen = [t("aus.buchungen.eins") if len(offen) == 1 else t("aus.buchungen.viele", n=len(offen))]
    for b in offen:
        weitere = [g for g in b["gruende"] if g != b["stufe_grund"]]
        zeilen.append(_zeile((
            _datum(b["datum"]), t("aus.buchung.lieferant", wert=_nr(b["lieferant"])),
            b["betrag"] is not None and _euro(b["betrag"]),
            b["rechnungsnummer"] and t("aus.buchung.rechnung", wert=b["rechnungsnummer"]), b["dateiname"],
            t("aus.buchung.konto", wert=_nr(b["konto"])),
            t("aus.buchung.steuer", wert=b["steuer"]["text"] if b["steuer"] else t("aus.buchung.kein")),
            t("aus.buchung.stufe", stufe=texte_de.TEXTE.get("stufe." + b["stufe"], b["stufe"]), grund=b["stufe_grund"]),
            weitere and t("aus.buchung.weitere", gruende=", ".join(weitere)), t("aus.kennung", k=b["sha256"]))))
    return "\n".join(zeilen)


def _auswahl(z: Zugang, a: dict) -> str:
    """Lieferanten und Konten (mit `suche` nur die passenden), die Steuer-Möglichkeiten immer vollständig."""
    wahl, suche = z.buchungen()[1], a.get("suche", "").strip().casefold()
    zeilen = []
    for art in ("lieferanten", "konten"):
        treffer = [x for x in wahl[art] if suche in str(x["nummer"]) or suche in x["name"].casefold()]
        zeilen += [t(f"aus.auswahl.{art}"), *(f"• {x['nummer']} {x['name']}" for x in treffer)]
        if not treffer:
            zeilen.append(t("aus.auswahl.keine"))
        if art == "lieferanten":  # #374: anlegen nur in der Web-App, mit dem Beleg daneben
            zeilen.append(t("aus.auswahl.neu"))
    zeilen += [t("aus.auswahl.steuer"), *(f"• „{s['schluessel']}“: {s['text']}" for s in wahl["steuer"])]
    return "\n".join(zeilen)


def _offene_buchung(z: Zugang, kennung: str) -> tuple[dict, dict]:
    """Die eine offene Buchung, deren Prüfsumme mit der Kennung beginnt, und die Auswahl."""
    k = kennung.strip().lower()
    if len(k) < vorlage.MIN_PRAEFIX or not _HEX.fullmatch(k):
        raise Fehler("kennung.kurz")
    offen, wahl = z.buchungen()
    treffer = [b for b in offen if b["sha256"].startswith(k)]
    if len(treffer) != 1:
        raise Fehler("buchung.mehrere" if treffer else "buchung.keiner", k=kennung)
    return treffer[0], wahl


def _entscheiden(z: Zugang, a: dict) -> str:
    """Fehlt eine Angabe, gilt der Vorschlag; bei mehreren Steuersätzen wird die Steuer nicht entschieden (#98)."""
    b, wahl = _offene_buchung(z, a["kennung"])
    mehrere = b["steuer"] is not None and b["steuer"]["schluessel"] == MEHRERE
    werte = {"lieferant": a.get("lieferant", b["lieferant"] and b["lieferant"]["nummer"]),
             "konto": a.get("konto", b["konto"] and b["konto"]["nummer"]),
             "steuer": None if mehrere else a.get("steuer", b["steuer"] and b["steuer"]["schluessel"])}
    for was in ("lieferant", "konto", "steuer"):
        if werte[was] is None and not (was == "steuer" and mehrere):
            if was == "lieferant":
                raise Fehler("buchung.lieferant")
            raise Fehler("buchung.vorschlag", was=t("aus.was." + was))
    regel = z.buchung(b["sha256"], werte["lieferant"], werte["konto"], werte["steuer"])
    name = {art: next((x["name"] for x in wahl[liste] if x["nummer"] == werte[art]), "")
            for art, liste in (("lieferant", "lieferanten"), ("konto", "konten"))}
    lieferant = _nr({"nummer": werte["lieferant"], "name": name["lieferant"]})
    teile = (lieferant, _datum(b["datum"]), b["betrag"] is not None and _euro(b["betrag"]),
             t("aus.buchung.konto", wert=_nr({"nummer": werte["konto"], "name": name["konto"]})),
             not mehrere and texte_de.STEUER.get(werte["steuer"], werte["steuer"]))
    text = t("aus.buchung.geaendert" if regel else "aus.buchung.bestaetigt", buchung=", ".join(x for x in teile if x),
             lieferant=name["lieferant"] or werte["lieferant"])
    return text + ("\n" + t("aus.buchung.mehrere") if mehrere else "")


def _stimmt_nicht(z: Zugang, a: dict) -> str:
    """#378: wie der Knopf „Stimmt nicht“ der Prüfansicht (ADR-0041), nur für eine offene Buchung."""
    if a["grund"] not in GRUENDE:
        raise Fehler("stimmt_nicht.grund")
    b, _ = _offene_buchung(z, a["kennung"])
    if b.get("eigenbeleg") and a["grund"] == "falsche-zahlung":
        raise Fehler("stimmt_nicht.eigenbeleg")
    zahlungen = z.stimmt_nicht(b["sha256"], a["grund"])
    if zahlungen is None:
        raise Fehler("stimmt_nicht.nichts." + ("kein" if a["grund"] == "kein-beleg" else "falsch"))
    beleg = ", ".join(x for x in (b["lieferant"] and b["lieferant"]["name"], _datum(b["datum"]),
                                  b["betrag"] is not None and _euro(b["betrag"]), b["dateiname"]) if x)
    text = t("aus.stimmt_nicht." + ("kein" if a["grund"] == "kein-beleg" else "falsch"), beleg=beleg)
    return text + (" " + t("aus.stimmt_nicht.zahlung" if len(zahlungen) == 1 else "aus.stimmt_nicht.zahlungen") if zahlungen else "")


def _stimmt_nicht_zurueck(z: Zugang, a: dict) -> str:
    """#378: wie „Rückgängig“ nach „Stimmt nicht“; der Beleg steht nicht mehr in der Liste, darum Suche im Archiv."""
    e = _beleg(z, a["kennung"])
    zahlungen = z.stimmt_nicht(e.sha256, None)
    if zahlungen is None:
        raise Fehler("stimmt_nicht.zurueck.nichts")
    return t("aus.stimmt_nicht.zurueck", beleg=e.dateiname) + " " + t(
        "aus.stimmt_nicht.zurueck." + ("zahlung" if zahlungen else "marke"))


# ---- Kontobewegungen (#511): nur suchen und ansehen, Stand wie in der Web-App (zahlungsstand.py) ------------------------

def _tag(a: dict, feld: str) -> str | None:
    if feld not in a:
        return None
    try:
        if _TAG.fullmatch(wert := a[feld].strip()):
            return date.fromisoformat(wert).isoformat()
    except ValueError:
        pass
    raise Fehler("tag")


def _suchtext(text: str | None) -> str:
    """Groß-/Kleinschreibung, Umlaute, Leer- und Satzzeichen zählen nicht („Müller“ findet „MUELLER“)."""
    return normiert(_klein(unicodedata.normalize("NFC", text or "")))


_TRENNER = str.maketrans({"·": "-", "•": "-", "„": "'", "“": "'", "”": "'"})


def _fremd(text: str | None) -> str:
    """Name, Zweck und Dateiname schreibt, wer überweist oder mailt: ohne Umbrüche, Steuerzeichen und die Trenner der Liste,
    damit daraus weder eine eigene Zeile noch ein falscher Stand wird."""
    sichtbar = "".join(" " if c.isspace() else c for c in text or "" if c.isspace() or unicodedata.category(c)[0] != "C")
    return " ".join(sichtbar.translate(_TRENNER).split())


def _zahlung_zeile(z: dict, namen: dict[str, str]) -> str:
    belege = ", ".join(t("aus.zahlung.datei", datei=_fremd(namen[s]), k=s[:vorlage.KURZ]) for s in z["belege"] if s in namen)
    grund = t("aus.zahlung.grund." + z["grund"]) if z["stand"] == zahlungsstand.OHNE_BUCHUNG else z["grund"]
    art, zweck = "eingang" if z["betrag"] > 0 else "ausgang", _fremd(z["zweck"])
    return _zeile((_datum(z["datum"]), _fremd(z["gegenpartei"]) or t("aus.zahlung.ohne_namen"),
                   t("aus.zahlung." + art, betrag=_euro(abs(z["betrag"]))), zweck and t("aus.zahlung.zweck", zweck=zweck),
                   t("aus.zahlung.stand." + z["stand"]) + (f" ({_fremd(grund)})" if grund else ""), belege))


def _zahlungen(z: Zugang, a: dict) -> str:
    von, bis = _tag(a, "von"), _tag(a, "bis")
    worte = [_suchtext(w) for w in a.get("name", "").split()]
    worte = [w for w in worte if w]
    if von and bis and von > bis:
        raise Fehler("zeitraum")
    if "name" in a and not worte:
        raise Fehler("name")
    cent = abs(round(a["betrag"] * 100)) if "betrag" in a else None
    alle = z.zahlungen()
    if not alle:
        return t("aus.zahlungen.leer")
    treffer = [x for x in alle if (not von or x["datum"] >= von) and (not bis or x["datum"] <= bis)
               and (cent is None or abs(x["betrag"]) == cent)
               and (not a.get("nur_offene") or x["stand"] in zahlungsstand.IN_BUHA_OFFEN)
               and all(w in _suchtext(f"{x['gegenpartei'] or ''} {x['zweck'] or ''}") for w in worte)]
    if not treffer:
        return t("aus.zahlungen.keine", von=_datum(alle[-1]["datum"]), bis=_datum(alle[0]["datum"]))
    namen = {e.sha256: e.dateiname for e in manifest.lese_index(z.konfig.index_pfad)}
    n = len(treffer)
    kopf = t("aus.zahlungen.eins") if n == 1 else t("aus.zahlungen.viele", n=n) if n <= ZAHLUNGEN_MAX else \
        t("aus.zahlungen.gekuerzt", n=n, max=ZAHLUNGEN_MAX)
    return "\n".join([kopf, *(_zahlung_zeile(x, namen) for x in treffer[:ZAHLUNGEN_MAX])])


_SCHREIBEN = {name for name, *_, wirkung in WERKZEUGE if wirkung == "schreiben"}
_SCHREIBEN_ANHANG = {"archivieren", "weglassen", "zurueckholen"}
_AUSFUEHREN = {"offen": _liste(vorlage.OFFEN, "offen"), "monat": _monat, "lesen": _lesen,
               "weggelassen": _liste(vorlage.WEGLASSEN, "weggelassen"), "archivieren": _schreiben("archivieren"),
               "weglassen": _schreiben("weglassen"), "zurueckholen": _schreiben("zurueck", vorlage.WEGLASSEN),
               "buchungen": _buchungen, "auswahl": _auswahl, "entscheiden": _entscheiden,
               "stimmt_nicht": _stimmt_nicht, "stimmt_nicht_zurueck": _stimmt_nicht_zurueck,
               "zahlungen": _zahlungen}


def aufrufen(z: Zugang, name, eingabe) -> tuple[str, bool]:
    """Ein Werkzeug ausführen: (Text für das Gespräch, ist es eine Fehlermeldung?). LookupError: kein solches Werkzeug."""
    try:
        intern = _intern(name, eingabe)
        if z.nur_lesen and intern in _SCHREIBEN:  # Abnahme-Instanz: vor allem anderen, auch ohne config.toml
            raise Fehler("nur_lesen" if intern in _SCHREIBEN_ANHANG else "nur_lesen.buchung")
        if z.konfig is None:
            raise Fehler("archiv")
        return _AUSFUEHREN[intern](z, eingabe or {}), False
    except Fehler as f:
        return t("fehler." + f.code, **f.angaben), True


# ---- Protokoll (JSON-RPC, eine Antwort je Anfrage) -----------------------------------------------------------------

def anweisung() -> str:
    return t("anweisung", **{name: t(f"werkzeug.{name}.name") for name, *_ in WERKZEUGE})


def antwort(z: Zugang, nachricht) -> dict | None:
    """Antwort auf eine Nachricht der Claude-App; Mitteilungen ohne id bekommen keine."""
    if not isinstance(nachricht, dict) or not isinstance(nachricht.get("method"), str):
        return {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": t("fehler.protokoll")}}
    if "id" not in nachricht:
        return None
    kennung, methode, p = nachricht["id"], nachricht["method"], nachricht.get("params")
    p = p if isinstance(p, dict) else {}

    def ok(ergebnis: dict) -> dict:
        return {"jsonrpc": "2.0", "id": kennung, "result": ergebnis}

    def fehler(code: int) -> dict:
        return {"jsonrpc": "2.0", "id": kennung, "error": {"code": code, "message": t("fehler.protokoll")}}

    if methode == "initialize":
        gewuenscht = p.get("protocolVersion")
        return ok({"protocolVersion": gewuenscht if gewuenscht in PROTOKOLLE else PROTOKOLLE[0],
                   "capabilities": {"tools": {}}, "serverInfo": {"name": "buha", "title": t("name"), "version": VERSION},
                   "instructions": anweisung()})
    if methode == "ping":
        return ok({})
    if methode == "tools/list":
        return ok({"tools": werkzeuge()})
    if methode == "tools/call":
        try:
            text, ist_fehler = aufrufen(z, p.get("name"), p.get("arguments"))
        except LookupError:
            return fehler(-32602)
        return ok({"content": [{"type": "text", "text": text}], "isError": ist_fehler})
    return fehler(-32601)
