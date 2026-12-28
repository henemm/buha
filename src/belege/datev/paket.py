"""Exportpaket für den Steuerberater aus einer Buchungsliste (TOML) oder den Buchungen eines Quartals (#23).

Erzeugt in einem Ausgabeordner:
  EXTF_Buchungsstapel_<von>_<bis>.csv           Buchungen mit Beleglink
  Belege_<Kreis>_<von>_<bis>.zip                Belege mit document.xml (je Belegkreis)
  ohne_Beleglink/EXTF_…_ohne_Beleglink.csv      Ausweichweg: Buchungen ohne Beleglink …
  ohne_Beleglink/Belege/                        … und die Belege als einzelne Dateien
  ANLEITUNG_Steuerberater.txt
  Pruefsummen.txt                               SHA-256 aller erzeugten Dateien

Die Buchungen sind aus Sicht des Bankkontos beschrieben: eine Ausgabe wird
„Bank im Haben an Gegenkonto“, eine Einnahme „Bank im Soll an Gegenkonto“. Posten mit Personenkonto
(Quartalspaket) buchen Aufwand an Kreditor bzw. Debitor an Erlös, ohne Zahlungen.
"""

from __future__ import annotations

import csv
import hashlib
import io
import tomllib
from dataclasses import dataclass, field, replace
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

from ..archiv import Archiv, dokument_schluessel, meta_schluessel
from ..buchungen import DEBITOREN, KREDITOREN, SATZ_JE_SCHLUESSEL, berechnete_steuer
from ..config import DatevKonfig
from ..formate import mime_typ
from ..mailfassung import fuers_steuerbuero
from ..texte_de import GRUND_PRIVAT, TEXTE
from . import belegzip, extf

PLATZHALTER_BERATER, PLATZHALTER_MANDANT, PLATZHALTER_BANK = 1001, 1, 1800
PLATZHALTER_VERRECHNUNG = 1370  # #49: nur Vorbelegung, nie im Paket (in SKR04 ist 1370 ein echtes Konto: Durchlaufende Posten)
BELEGKREISE = {"eingang": belegzip.EINGANG, "ausgang": belegzip.AUSGANG, "": belegzip.SONSTIGE}


@dataclass
class Posten:
    """Eine Zeile der Buchungsliste."""

    datum: date
    betrag: Decimal
    art: str  # ausgabe | einnahme
    konto: int  # Gegenkonto: Aufwand, Erlös, …
    bu: str
    belegnummer: str
    text: str
    belegkreis: int | None
    beleg: ZipBelegQuelle | None = None
    leistungsdatum: date | None = None
    notiz: str = ""
    gutschrift: bool = False  # #4: Gegenbuchung, Soll und Haben vertauscht
    personenkonto: int | None = None  # #23: Kreditor 7xxxx oder Debitor 1xxxx; ohne: Buchung über die Bank
    privat: bool = False  # #7: privat bezahlt, personenkonto ist dann das Verrechnungskonto Gesellschafter


@dataclass
class ZipBelegQuelle:
    daten: bytes
    sha256: str
    mime: str
    herkunft: str


@dataclass
class Ergebnis:
    ordner: Path
    dateien: list[Path] = field(default_factory=list)
    platzhalter: list[str] = field(default_factory=list)
    anzahl_buchungen: int = 0
    anzahl_belege: int = 0


@dataclass
class Begleit:
    """#108: Angaben der Übergabe für die Anleitung; ohne Angaben ein erstes Paket."""

    lauf: int = 1
    frueher: list = field(default_factory=list)  # (Lauf, Zeitpunkt, Zahl der Buchungen, Zahl der Zahlungen)
    offen: int = 0  # Belege des Quartals, die nicht im Paket sind
    geaendert: list = field(default_factory=list)  # (Momentaufnahme, heutige Buchung oder Text)
    probe: bool = False
    lieferanten: list = field(default_factory=list)  # #376: (Nummer, Name) neu angelegter Kreditoren, nach Nummer


class ListenFehler(ValueError):
    pass


def _betrag(wert, nr: int) -> Decimal:
    try:
        d = Decimal(str(wert).replace(",", "."))
    except InvalidOperation:
        raise ListenFehler(f"Buchung {nr}: Betrag {wert!r} ist keine Zahl") from None
    if d <= 0:
        raise ListenFehler(f"Buchung {nr}: Betrag muss positiv sein (Richtung über 'art')")
    return d


def _lade_beleg(eintrag: dict, basis: Path, archiv: Archiv | None, nr: int) -> ZipBelegQuelle | None:
    if "beleg" in eintrag:
        pfad = Path(eintrag["beleg"])
        pfad = pfad if pfad.is_absolute() else basis / pfad
        if not pfad.exists():
            raise ListenFehler(f"Buchung {nr}: Beleg {pfad} nicht gefunden")
        daten = pfad.read_bytes()
        return _quelle(None, daten, hashlib.sha256(daten).hexdigest(), mime_typ(daten, pfad.name), str(pfad))
    if "beleg_sha256" in eintrag:
        if archiv is None:
            raise ListenFehler(f"Buchung {nr}: beleg_sha256 braucht ein Archiv (config.toml)")
        h = eintrag["beleg_sha256"].lower()
        if not archiv.existiert(meta_schluessel(h)):
            raise ListenFehler(f"Buchung {nr}: Dokument {h[:12]}… nicht im Archiv")
        daten = archiv.lese(dokument_schluessel(h))
        if hashlib.sha256(daten).hexdigest() != h:
            raise ListenFehler(f"Buchung {nr}: Dokument {h[:12]}… im Archiv beschädigt")
        return _quelle(archiv, daten, h, mime_typ(daten), f"Archiv {h[:12]}")
    return None


def _quelle(archiv: Archiv | None, daten: bytes, h: str, mime: str, herkunft: str) -> ZipBelegQuelle:
    """#357: eine Mail geht als ihre PDF-Fassung ins Paket; Kennung (GUID) bleibt die des Originals."""
    daten, mime = fuers_steuerbuero(archiv, h, daten, mime)
    return ZipBelegQuelle(daten, h, mime, herkunft)


def lade_liste(pfad: Path, archiv: Archiv | None = None) -> tuple[dict, list[Posten]]:
    roh = tomllib.loads(pfad.read_text(encoding="utf-8"))
    kopf = roh.get("paket", {})
    for feld in ("von", "bis"):
        if not isinstance(kopf.get(feld), date):
            raise ListenFehler(f"[paket] {feld} fehlt oder ist kein Datum (JJJJ-MM-TT ohne Anführungszeichen)")
    posten = []
    for nr, e in enumerate(roh.get("buchung", []), start=1):
        for pflicht in ("datum", "betrag", "art", "konto"):
            if pflicht not in e:
                raise ListenFehler(f"Buchung {nr}: '{pflicht}' fehlt")
        if e["art"] not in ("ausgabe", "einnahme"):
            raise ListenFehler(f"Buchung {nr}: art muss 'ausgabe' oder 'einnahme' sein")
        kreis = e.get("belegkreis", "eingang" if e["art"] == "ausgabe" else "ausgang")
        if kreis not in BELEGKREISE:
            raise ListenFehler(f"Buchung {nr}: belegkreis muss eingang, ausgang oder leer sein")
        posten.append(
            Posten(
                datum=e["datum"],
                betrag=_betrag(e["betrag"], nr),
                art=e["art"],
                konto=int(e["konto"]),
                bu=str(e.get("bu", "")),
                belegnummer=extf.bereinige_belegfeld(str(e.get("belegnummer", ""))),
                text=str(e.get("text", ""))[:60],
                belegkreis=BELEGKREISE[kreis],
                beleg=_lade_beleg(e, pfad.parent, archiv, nr),
                leistungsdatum=e.get("leistungsdatum"),
                notiz=str(e.get("notiz", "")),
            )
        )
    if not posten:
        raise ListenFehler("Keine [[buchung]]-Einträge in der Liste")
    return kopf, posten


def _sha(daten: bytes) -> str:
    return hashlib.sha256(daten).hexdigest()


def erzeuge(
    liste: Path,
    ausgabe: Path,
    dk: DatevKonfig,
    archiv: Archiv | None = None,
    jetzt: datetime | None = None,
) -> Ergebnis:
    kopfdaten, posten = lade_liste(liste, archiv)
    von, bis = kopfdaten["von"], kopfdaten["bis"]
    bezeichnung = str(kopfdaten.get("bezeichnung", f"Belege {von:%m/%Y}"))
    return erzeuge_aus_posten(posten, von, bis, bezeichnung, ausgabe, dk, jetzt)


def posten_aus_buchungen(gebucht: list[dict], archiv: Archiv, verrechnung: int = PLATZHALTER_VERRECHNUNG,
                         kursdifferenz: int | None = None) -> list[Posten]:
    """#23: Posten aus den Zeilen von `buchungen.Speicher.gebuchte`; Belegkreis aus dem Personenkonto, jedes Dokument
    nur lesend aus dem Archiv und gegen seinen SHA-256 geprüft (ListenFehler, wenn es fehlt oder beschädigt ist). #7: Ein
    privat bezahlter Beleg eines Kreditors bucht gegen `verrechnung` statt gegen den Kreditor. #140: Eine Kursdifferenz
    wird ein eigener Posten auf `kursdifferenz` (ListenFehler, wenn das Konto fehlt)."""
    posten = []
    for z in gebucht:
        pk = z["personenkonto"]
        if pk in KREDITOREN:
            kreis, art = belegzip.EINGANG, "ausgabe"
        elif pk in DEBITOREN:
            kreis, art = belegzip.AUSGANG, "einnahme"
        else:
            raise ListenFehler(f"Personenkonto {pk} ist weder Kreditor noch Debitor")
        privat = bool(z.get("privat")) and pk in KREDITOREN
        nummer, beleg = z["rechnungsnummer"] or "", _archivbeleg(archiv, z["sha256"])
        datum = date.fromisoformat(z["datum"])
        ersatz = not extf.bereinige_belegfeld(nummer)  # #67: ohne lesbare Nummer die Ersatznummer des Steuerbüros
        for teil in z.get("teile") or [z]:  # #98: je Steuersatz ein Posten zum selben Beleg
            posten.append(Posten(
                datum=datum, betrag=Decimal(teil["betrag"]).scaleb(-2), art=art,
                konto=teil.get("gegenkonto", z["gegenkonto"]),  # #8: Teil mit eigenem Gegenkonto
                bu="" if kreis == belegzip.AUSGANG else (teil["schluessel"] or ""),
                belegnummer=ersatznummer(datum) if ersatz else extf.bereinige_belegfeld(nummer),
                text=(z["name"] or nummer)[:60], belegkreis=kreis,
                beleg=beleg, personenkonto=verrechnung if privat else pk, privat=privat,
                gutschrift=bool(z.get("gutschrift")),
                notiz=" · ".join(n for n in (_steuer_notiz(teil), ERSATZ_NOTIZ if ersatz else "") if n)))
        if z.get("kursdifferenz"):
            posten.append(_kursdifferenz_posten(posten[-1], z, kursdifferenz))
    return posten


def _kursdifferenz_posten(beleg: Posten, z: dict, konto: int | None) -> Posten:
    """#140 (ADR-0021): |Differenz| auf dem Kursdifferenzkonto gegen das Personenkonto, zum selben Beleg. Zahlung höher
    als der EZB-Betrag: bei einer Rechnung dieselbe Richtung wie der Beleg (Kreditor: Verlust im Soll; Debitor: Gewinn im
    Haben), sonst und bei einer Gutschrift umgekehrt."""
    if konto is None:
        raise ListenFehler("[datev] kursdifferenzkonto fehlt: Das Paket enthält eine Kursdifferenz bei Fremdwährung "
                           f"(Beleg {beleg.belegnummer}) und braucht dafür das Konto für Kursdifferenzen. Bitte in der "
                           "config.toml unter [datev] eintragen; es wurde kein Paket erzeugt.")
    return replace(beleg, betrag=Decimal(abs(z["kursdifferenz"])).scaleb(-2), konto=konto, bu="",
                   text=f"Kursdifferenz {z['name'] or z['rechnungsnummer'] or ''}".strip()[:60],
                   gutschrift=bool(z.get("gutschrift")) != (z["kursdifferenz"] < 0),
                   notiz=ERSATZ_NOTIZ if ERSATZ_NOTIZ in beleg.notiz else "")


ERSATZ_NOTIZ = "Belegnummer fehlt auf dem Beleg: Ersatznummer aus dem Belegdatum (TTMMJJJJ)"


def ersatznummer(datum: date) -> str:
    """#67: Das Steuerbüro trägt bei Belegen ohne Rechnungsnummer das Belegdatum als TTMMJJJJ in Belegfeld 1 ein."""
    return f"{datum:%d%m%Y}"


def _steuer_notiz(teil: dict) -> str:
    """#3: Zusatz für die Textliste, wenn die Steuer laut Beleg von der berechneten abweicht; sonst leer."""
    if teil.get("steuer") is None or teil["schluessel"] not in SATZ_JE_SCHLUESSEL:
        return ""
    soll = berechnete_steuer(teil["betrag"], SATZ_JE_SCHLUESSEL[teil["schluessel"]])
    if teil["steuer"] == soll:
        return ""
    return (f"Steuer laut Beleg {_euro(Decimal(teil['steuer']).scaleb(-2))} € "
            f"(berechnet {_euro(Decimal(soll).scaleb(-2))} €)")


def _archivbeleg(archiv: Archiv, h: str) -> ZipBelegQuelle:
    try:
        daten = archiv.lese(dokument_schluessel(h)) if archiv.existiert(dokument_schluessel(h)) else None
    except OSError:
        daten = None
    if daten is None:
        raise ListenFehler(f"Dokument {h[:12]}… nicht im Archiv")
    if _sha(daten) != h:
        raise ListenFehler(f"Dokument {h[:12]}… im Archiv beschädigt")
    return _quelle(archiv, daten, h, mime_typ(daten), f"Archiv {h[:12]}")


def _kopf(dk: DatevKonfig, von: date, bis: date, bezeichnung: str, jetzt: datetime) -> extf.Kopf:
    monat, tag = (int(x) for x in dk.wj_beginn.split("-"))
    wj_beginn = date(von.year if (von.month, von.day) >= (monat, tag) else von.year - 1, monat, tag)
    return extf.Kopf(
        beraternummer=dk.beraternummer or PLATZHALTER_BERATER,
        mandantennummer=dk.mandantennummer or PLATZHALTER_MANDANT,
        wj_beginn=wj_beginn,
        datum_von=von,
        datum_bis=bis,
        sachkontenlaenge=dk.sachkontenlaenge,
        bezeichnung=bezeichnung,
        exportiert_von=dk.exportiert_von,
        diktatkuerzel=dk.diktatkuerzel,
        erzeugt_am=jetzt,
    )


def _privat_posten(zahlungen: list[dict], konto: int) -> list[Posten]:
    """#7: je Zahlung mit dem Grund „Privat (Gesellschafter)“ ein Posten über die Bank gegen das Verrechnungskonto
    (Auszahlung Haben Bank, Rückbuchung Soll Bank)."""
    return [Posten(datum=date.fromisoformat(z["datum"][:10]), betrag=abs(Decimal(z["betrag"]).scaleb(-2)),
                   art="ausgabe" if z["betrag"] < 0 else "einnahme", konto=konto, bu="", belegnummer="",
                   text=(z["gegenpartei"] or GRUND_PRIVAT)[:60], belegkreis=None)
            for z in zahlungen if z["grund"] == GRUND_PRIVAT]


def _sammle_belege(posten: list[Posten]) -> dict[str, belegzip.ZipBeleg]:
    """Ein Beleg kann zu mehreren Buchungen gehören."""
    belege: dict[str, belegzip.ZipBeleg] = {}
    for p in posten:
        if p.beleg and p.beleg.sha256 not in belege:
            belege[p.beleg.sha256] = belegzip.ZipBeleg(
                sha256=p.beleg.sha256,
                daten=p.beleg.daten,
                mime=p.beleg.mime,
                belegkreis=p.belegkreis,
                beschreibung=" ".join(x for x in (p.belegnummer, p.text) if x)[:40],
            )
    return belege


def _richtung(p: Posten, bankkonto: int) -> tuple[str, int, int]:
    """(Soll/Haben, Konto, Gegenkonto): ohne Personenkonto aus Sicht der Bank, sonst Aufwand an Kreditor bzw. Debitor an
    Erlös (#23)."""
    if p.personenkonto is None:
        return ("H" if p.art == "ausgabe" else "S"), bankkonto, p.konto
    if p.belegkreis == belegzip.AUSGANG:  # Kundengutschriften bleiben offen; umgekehrt nur die Kursdifferenz (#140)
        return ("H" if p.gutschrift else "S"), p.personenkonto, p.konto
    return ("H" if p.gutschrift else "S"), p.konto, p.personenkonto


def _buchungen(posten: list[Posten], belege: dict, bankkonto: int, mit_link: bool) -> list[extf.Buchung]:
    return [
        extf.Buchung(
            umsatz=p.betrag,
            soll_haben=soll_haben,
            konto=konto,
            gegenkonto=gegenkonto,
            bu=p.bu,
            belegdatum=p.datum,
            belegfeld1=p.belegnummer,
            buchungstext=p.text,
            beleg_guid=belege[p.beleg.sha256].guid if (mit_link and p.beleg) else None,
            leistungsdatum=p.leistungsdatum,
            zusatz=[("Beleg-SHA256", p.beleg.sha256)] if p.beleg else [],
        )
        for p in posten
        for soll_haben, konto, gegenkonto in [_richtung(p, bankkonto)]
    ]


def _baue_zips(belege: dict, kopf: extf.Kopf, dk: DatevKonfig, jetzt) -> dict[int, tuple[str, bytes]]:
    von, bis = kopf.datum_von, kopf.datum_bis
    zips = {}
    for kreis in (belegzip.EINGANG, belegzip.AUSGANG, belegzip.SONSTIGE):
        auswahl = [b for b in belege.values() if b.belegkreis == kreis]
        if not auswahl:
            continue
        zips[kreis] = (f"Belege_{belegzip.BELEGKREIS_NAME[kreis]}_{von:%Y%m%d}_{bis:%Y%m%d}.zip", belegzip.baue_zip(
            auswahl,
            mandantenname=dk.mandantenname,
            beschreibung=f"{dk.mandantenname} Belege {von:%d.%m.%Y}–{bis:%d.%m.%Y}",
            beraternummer=dk.beraternummer,
            mandantennummer=dk.mandantennummer,
            erzeugt_am=jetzt,
        ))
    return zips


def erzeuge_aus_posten(posten: list[Posten], von: date, bis: date, bezeichnung: str, ausgabe: Path, dk: DatevKonfig,
                       jetzt: datetime | None = None, neu: bool = False, zahlungen: list[dict] | None = None,
                       begleit: Begleit | None = None) -> Ergebnis:
    """Schreibt das Paket; mit `neu` muss der Ausgabeordner neu entstehen (FileExistsError, nichts wird überschrieben).
    Alle Inhalte entstehen vor dem Ordner, ein Fehler darin hinterlässt keinen Ordner. Haben alle Posten ein
    Personenkonto, ist es ein Quartalspaket (#23): ohne Zahlungen, Bankkonto nicht gebraucht. `zahlungen` (#108): Zahlungen
    ohne Beleg als eigene Liste; ohne Posten entstehen dann weder Stapel noch ZIPs."""
    jetzt, zahlungen = jetzt or datetime.now(), zahlungen or []
    quartal = bool(posten or zahlungen) and all(p.personenkonto is not None for p in posten)
    privat = _privat_posten(zahlungen, dk.verrechnungskonto or PLATZHALTER_VERRECHNUNG) if quartal else []
    if (privat or any(p.privat for p in posten)) and not dk.verrechnungskonto:
        # #49: lieber kein Paket als ein Paket mit erfundenem Konto
        raise ListenFehler("[datev] verrechnungskonto fehlt: Das Paket enthält private Zahlungen oder privat bezahlte "
                           "Belege und braucht dafür das Verrechnungskonto Gesellschafter (SKR04 z. B. 3640). "
                           "Bitte in der config.toml unter [datev] eintragen; es wurde kein Paket erzeugt.")
    posten = posten + privat  # #7: private Zahlungen buchen über die Bank, das Paket bleibt ein Quartalspaket
    bankkonto = dk.bankkonto or PLATZHALTER_BANK
    kopf = _kopf(dk, von, bis, bezeichnung, jetzt)
    kopf.pruefe()
    belege = _sammle_belege(posten)

    inhalt, zips = [], {}
    if posten or not quartal:
        inhalt.append((ausgabe / extf.dateiname(kopf),
                       extf.buchungsstapel(kopf, _buchungen(posten, belege, bankkonto, True))))
        if belege or not quartal:
            zips = _baue_zips(belege, kopf, dk, jetzt)
            inhalt += [(ausgabe / name, daten) for name, daten in zips.values()]
            ohne = ausgabe / "ohne_Beleglink"
            inhalt.append((ohne / extf.dateiname(kopf, "_ohne_Beleglink"),
                           extf.buchungsstapel(kopf, _buchungen(posten, belege, bankkonto, False))))
            inhalt += [(ohne / "Belege" / b.dateiname(nr), b.daten) for nr, b in enumerate(belege.values(), start=1)]
    if zahlungen:
        inhalt.append((ausgabe / "Zahlungen_ohne_Beleg.csv", _zahlungen_csv(zahlungen)))

    zip_namen = {k: name for k, (name, _) in zips.items()}
    if quartal:
        anleitung = _anleitung_quartal(kopf, dk, posten, belege, zip_namen, jetzt, zahlungen, begleit or Begleit())
    else:
        anleitung = _anleitung(kopf, dk, posten, belege, zip_namen, bankkonto, jetzt)
    inhalt.append((ausgabe / "ANLEITUNG_Steuerberater.txt", anleitung.encode("utf-8")))
    summen = "".join(f"{_sha(daten)}  {pfad.relative_to(ausgabe).as_posix()}\n" for pfad, daten in inhalt)
    inhalt.append((ausgabe / "Pruefsummen.txt", summen.encode("utf-8")))

    ausgabe.mkdir(mode=0o700 if neu else 0o777, parents=True, exist_ok=not neu)
    for pfad, daten in inhalt:
        pfad.parent.mkdir(parents=True, exist_ok=True)
        pfad.write_bytes(daten)
    return Ergebnis(ordner=ausgabe, dateien=[pfad for pfad, _ in inhalt],
                    platzhalter=[x for x in dk.platzhalter if not (quartal and x == "Bankkonto" and not privat)],
                    anzahl_buchungen=len(posten), anzahl_belege=len(belege))


def _nummer(wert, platzhalter, name) -> str:
    return f"{wert}" if wert else f"{platzhalter}  ← PLATZHALTER, bitte {name} nennen"


def _euro(betrag: Decimal) -> str:
    return f"{betrag:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _tag(text: str) -> str:
    return date.fromisoformat(text[:10]).strftime("%d.%m.%Y")


def _zahlungen_csv(zahlungen: list[dict]) -> bytes:
    """#108: Zahlungen ohne Beleg für Excel: UTF-8 mit BOM, Semikolon, deutsche Beträge mit Vorzeichen."""
    puffer = io.StringIO()
    w = csv.writer(puffer, delimiter=";", lineterminator="\r\n")
    w.writerow(["Datum", "Betrag", "Gegenpartei", TEXTE["zahlung.zweck"], "Grund", "Hinweis", "Festgehalten am"])
    w.writerows([_tag(z["datum"]), _euro(Decimal(z["betrag"]).scaleb(-2)), z["gegenpartei"] or "", z["zweck"] or "",
                 z["grund"], z.get("hinweis") or "", _tag(z["zeitpunkt"])] for z in zahlungen)  # #205: Hinweis
    return ("\ufeff" + puffer.getvalue()).encode("utf-8")


def _gebucht_text(b: dict) -> str:
    teile = ", ".join(f"BU {t['schluessel']} {_euro(Decimal(t['betrag']).scaleb(-2))} €" for t in b.get("teile") or [])
    konten = f"privat bezahlt, Konto {b['gegenkonto']}" if b.get("privat") else f"{b['personenkonto']}/{b['gegenkonto']}"
    return (f"{konten} BU {b['schluessel'] or '-'} {_euro(Decimal(b['betrag']).scaleb(-2))} €"
            f" am {_tag(b['datum'])}" + (f" (Teile: {teile})" if teile else ""))


def _abschnitt_stapel(kopf, dk, posten, zip_namen) -> str:
    zeilen = []
    for p in posten:
        _, soll, haben = _richtung(p, dk.bankkonto or PLATZHALTER_BANK)
        zeilen.append(f"  {p.datum:%d.%m.%Y}  {_euro(p.betrag):>10} €  {soll} an {haben}  BU {p.bu or '-':<4}"
                      f"  {p.belegnummer or '-':<14}  {p.text}")
        if p.notiz:
            zeilen.append(f"{'':14}{p.notiz}")
    zips = "\n".join(
        f"       {name}  → Verzeichnis „{ {1: 'Rechnungseingang', 2: 'Rechnungsausgang'}.get(k, 'Sonstige') }“"
        for k, name in zip_namen.items()
    )
    return f"""1. INHALT (Soll an Haben)
{chr(10).join(zeilen)}

  Kopfdaten:  Beraternummer   {_nummer(dk.beraternummer, PLATZHALTER_BERATER, 'die Beraternummer')}
              Mandantennummer {_nummer(dk.mandantennummer, PLATZHALTER_MANDANT, 'die Mandantennummer')}
              Sachkontenlänge {kopf.sachkontenlaenge}
              Wirtschaftsjahr ab {kopf.wj_beginn:%d.%m.%Y}

2. WEG A – Buchungen mit verknüpften Belegbildern
  a) Beleg-ZIP(s) unverändert (nicht entpacken) über DATEV Belegtransfer hochladen:
{zips}
  b) Danach {extf.dateiname(kopf)} in Kanzlei-Rechnungswesen importieren.

3. WEG B – falls Weg A nicht passt
  Ordner ohne_Beleglink/: derselbe Stapel ohne Beleglink, die Belege als einzelne Dateien.
"""


def _abschnitt_zahlungen(zahlungen: list[dict]) -> str:
    zeilen = [f"  {_tag(z['datum'])}  {_euro(Decimal(z['betrag']).scaleb(-2)):>10} €  {z['gegenpartei'] or '-'}"
              f"  – Grund: {z['grund']}" for z in zahlungen]
    return ("ZAHLUNGEN OHNE BELEG (Grund festgehalten; dieselbe Liste in Zahlungen_ohne_Beleg.csv)\n"
            + "\n".join(zeilen) + "\n")


def _abschnitt_geaendert(geaendert: list) -> str:
    zeilen = [f"  {_tag(f['datum'])}  {f['rechnungsnummer'] or '-'}  früher {_gebucht_text(f)}; heute "
              + (_gebucht_text(h) if isinstance(h, dict) else h) for f, h in geaendert]
    return ("Nach früherer Übergabe geändert (nicht noch einmal im Stapel):\n" + "\n".join(zeilen)
            + "\n  Bitte prüfen und bei Bedarf von Hand korrigieren.\n")


def _abschnitt_kreditoren(lieferanten: list) -> str:
    """#376: in BuHa angelegte Lieferanten, die das Steuerbüro als Kreditoren anlegen soll (ADR-0044)."""
    return ("NEUE KREDITOREN\n"
            "Diese Lieferanten wurden seit der letzten Übergabe in unserem Belegsystem angelegt. Bitte legen Sie\n"
            "sie vor dem Import des Buchungsstapels als Kreditoren an. Ist eine Nummer bei Ihnen schon vergeben,\n"
            "bitte nicht überschreiben, sondern uns melden.\n"
            + "".join(f"  {nummer}  {name}\n" for nummer, name in lieferanten))


def _paketname(lauf: int) -> str:
    return "Erstes Paket" if lauf == 1 else f"Nachlieferung Nr. {lauf - 1}"


def _anleitung_quartal(kopf, dk, posten, belege, zip_namen, jetzt, zahlungen, b: Begleit) -> str:
    """#108: Anleitung für echte Übergaben (erstes Paket oder Nachlieferung) und Proben."""
    von = kopf.datum_von
    privat = [z for z in zahlungen if z["grund"] == GRUND_PRIVAT]
    teile = ["PROBE – nicht an das Steuerbüro geben\n"] if b.probe else []
    teile.append(f"{_paketname(b.lauf)} zum {(von.month + 2) // 3}. Quartal {von.year} – {dk.mandantenname}, "
                 f"{von:%d.%m.%Y} bis {kopf.datum_bis:%d.%m.%Y}\n"
                 f"Erstellt am {jetzt:%d.%m.%Y %H:%M} mit dem eigenen Belegsystem der {dk.mandantenname}.\n")
    if b.lauf > 1:
        teile.append("Dieses Paket enthält nur, was in früheren Paketen dieses Quartals noch nicht enthalten war.\n"
                     "Bitte zusätzlich importieren und nichts ersetzen. Frühere Pakete dieses Quartals:\n" + "\n".join(
                         f"  {_paketname(lauf)} vom {_tag(zeit)}: {nb} Buchungen, {nz} Zahlungen ohne Beleg"
                         for lauf, zeit, nb, nz in b.frueher) + "\n")
    teile.append("""Vorkontierte Rechnungen des Quartals nach Belegdatum: Eingangsrechnungen Aufwand an Kreditor,
Ausgangsrechnungen Debitor an Erlös. Enthalten sind geprüfte Buchungen und sichere Vorschläge,
die ohne Prüfung gebucht wurden. Der Stapel ist NICHT festgeschrieben (Festschreibung = 0).
Zahlungen sind nicht enthalten, bitte buchen Sie die Zahlungen wie bisher aus dem Bankabruf.
""" if not privat else f"""Vorkontierte Rechnungen des Quartals nach Belegdatum: Eingangsrechnungen Aufwand an Kreditor,
Ausgangsrechnungen Debitor an Erlös. Der Stapel ist NICHT festgeschrieben (Festschreibung = 0).
Private Zahlungen (Grund „{GRUND_PRIVAT}“) stehen als Buchung über die Bank gegen das Verrechnungskonto
{dk.verrechnungskonto} im Stapel. Alle übrigen
Zahlungen sind nicht enthalten, bitte buchen Sie sie wie bisher aus dem Bankabruf.
""")
    if any(p.privat for p in posten):  # #7
        teile.append("Privat bezahlte Belege (vom Gesellschafter privat bezahlt) stehen als Aufwand an das Verrechnungskonto "
                     f"{dk.verrechnungskonto}, "
                     "nicht an den Kreditor.\n")
    if b.lieferanten:
        teile.append(_abschnitt_kreditoren(b.lieferanten))
    if posten:
        teile.append(_abschnitt_stapel(kopf, dk, posten, zip_namen))
    if zahlungen:
        teile.append(_abschnitt_zahlungen(zahlungen))
    if b.offen:
        teile.append(f"Noch offen und nicht im Paket: {b.offen} Belege; sie folgen mit einer Nachlieferung.\n")
    if b.geaendert:
        teile.append(_abschnitt_geaendert(b.geaendert))
    teile.append(f"Prüfsummen (SHA-256) aller Dateien: Pruefsummen.txt\nBelege im Paket: {len(belege)} · Buchungen: "
                 f"{len(posten)} · Zahlungen ohne Beleg: {len(zahlungen)}\n")
    return "\n".join(teile)


def _anleitung(kopf, dk, posten, belege, zip_namen, bankkonto, jetzt) -> str:
    def nummer(wert, platzhalter, name):
        return f"{wert}" if wert else f"{platzhalter}  ← PLATZHALTER, bitte {name} nennen"

    zeilen = []
    for p in posten:
        richtung = "Ausgabe" if p.art == "ausgabe" else "Einnahme"
        beleg = "mit Beleg" if p.beleg else "ohne Beleg"
        betrag = f"{p.betrag:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        zeilen.append(
            f"  {p.datum:%d.%m.%Y}  {betrag:>10} €  {richtung:<8}  Gegenkonto {p.konto}"
            f"  BU {p.bu or '-':<4}  {p.belegnummer or '-':<14}  {p.text}  ({beleg})"
        )
    zips = "\n".join(
        f"       {name}  → Verzeichnis „{ {1: 'Rechnungseingang', 2: 'Rechnungsausgang'}.get(k, 'Sonstige') }“"
        for k, name in zip_namen.items()
    )
    return f"""{kopf.bezeichnung.upper()} – {dk.mandantenname}, {kopf.datum_von:%d.%m.%Y} bis {kopf.datum_bis:%d.%m.%Y}
Erstellt am {jetzt:%d.%m.%Y %H:%M} mit dem eigenen Belegsystem der {dk.mandantenname}.

Ziel: prüfen, ob Buchungsstapel und Belegbilder aus unserem System sauber in DATEV
ankommen, damit wir ab 2027 quartalsweise vorkontierte Buchungen mit Belegen liefern können.
Der Stapel ist NICHT festgeschrieben (Festschreibung = 0) und kann nach dem Test gelöscht werden.

1. INHALT
{chr(10).join(zeilen)}

  Kopfdaten:  Beraternummer   {nummer(dk.beraternummer, PLATZHALTER_BERATER, 'die Beraternummer')}
              Mandantennummer {nummer(dk.mandantennummer, PLATZHALTER_MANDANT, 'die Mandantennummer')}
              Sachkontenlänge {kopf.sachkontenlaenge}
              Bankkonto       {nummer(dk.bankkonto, PLATZHALTER_BANK, 'das Sachkonto des Finom-Kontos')}
              Wirtschaftsjahr ab {kopf.wj_beginn:%d.%m.%Y}
  Kontenrahmen, Gegenkonten und Steuerschlüssel sind Annahmen und bitte zu prüfen.

2. WEG A – Buchungen mit verknüpften Belegbildern
  Voraussetzung: Belegablage in DATEV Unternehmen online für unseren Mandanten aktiviert
  (einen eigenen Zugang brauchen wir dafür nicht).
  a) Beleg-ZIP(s) unverändert (nicht entpacken) über DATEV Belegtransfer in ein Verzeichnis
     mit aktivierter XML-Schnittstelle hochladen:
{zips}
  b) Danach {extf.dateiname(kopf)} in Kanzlei-Rechnungswesen importieren
     (Import DATEV-Format / Buchungsstapel).
  c) Prüfen: Hängt an jeder Buchung mit Beleg das Belegbild (Beleglink BEDI "GUID")?

3. WEG B – falls Weg A nicht passt
  Ordner ohne_Beleglink/: derselbe Stapel ohne Beleglink, die Belege als einzelne Dateien.
  Jeder Dateiname enthält die Belegnummer (Belegfeld 1) der zugehörigen Buchung.

4. UNSERE FRAGEN
  - Stimmen Beraternummer, Mandantennummer, Sachkontenlänge und das Bankkonto?
  - Welche Steuerschlüssel bzw. Automatikkonten sollen wir verwenden (auch für § 13b)?
  - Buchen Sie Zahlungen direkt gegen Aufwand/Erlös, oder über Kreditoren/Debitoren?
  - Entstehen für Weg A Kosten (Belegablage in DATEV Unternehmen online für unseren Mandanten)?
  - Bitte den Buchungsstapel 2026 als DATEV-Format-Export, die Sachkontenbeschriftungen und die
    Stammdaten der Kreditoren/Debitoren, damit wir Ihre Kontierung übernehmen können.

Prüfsummen (SHA-256) aller Dateien: Pruefsummen.txt
Belege im Paket: {len(belege)} · Buchungen: {len(posten)}
"""
