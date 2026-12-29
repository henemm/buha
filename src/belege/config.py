"""Konfiguration aus config.toml."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from .erkennung import Regeln


@dataclass
class DatevKonfig:
    """Angaben für den Export. Beraternummer, Mandantennummer, Sachkontenlänge und Bankkonto
    gibt der Steuerberater vor; fehlen sie, werden Platzhalter eingesetzt."""

    beraternummer: int | None = None
    mandantennummer: int | None = None
    sachkontenlaenge: int = 4
    wj_beginn: str = "01-01"  # MM-TT
    bankkonto: int | None = None  # Sachkonto des Finom-Kontos in DATEV
    verrechnungskonto: int | None = None  # #7: Verrechnung Gesellschafter, nur für private Zahlungen
    kursdifferenzkonto: int | None = None  # #140: Kursdifferenz bei Fremdwährung, Pflicht bei einer Differenz
    kontenrahmen: str = ""  # nur zur Information, z. B. "SKR04"
    mandantenname: str = "HENEMM GmbH"
    firma: str = ""  # #65: mandantenname nur, wenn eingetragen; leer: keine Prüfung auf den Empfänger
    exportiert_von: str = "HENEMM GmbH"
    diktatkuerzel: str = ""

    @property
    def platzhalter(self) -> list[str]:
        fehlt = []
        if self.beraternummer is None:
            fehlt.append("Beraternummer")
        if self.mandantennummer is None:
            fehlt.append("Mandantennummer")
        if self.bankkonto is None:
            fehlt.append("Bankkonto")
        return fehlt


SUCHE_MAIL = ("-has:attachment -in:sent -in:drafts -in:spam -in:trash"
              " (Rechnung OR Invoice OR Beleg OR Quittung OR Receipt OR Gutschrift)")


STICHWOERTER = ["Rechnung", "Invoice", "Beleg", "Quittung", "Receipt", "Gutschrift"]


@dataclass
class ImapKonfig:
    """#255: Firmenpostfach, nur lesend. Das Passwort steht nur in `passwort_datei` (chmod 600), nie in config.toml."""

    host: str
    benutzer: str
    passwort_datei: Path
    port: int = 993
    ordner: list[str] = field(default_factory=lambda: ["INBOX"])
    stichwoerter: list[str] = field(default_factory=lambda: list(STICHWOERTER))  # Mails ohne Anhang, ganzes Wort


@dataclass
class Konfiguration:
    archiv_typ: str = "lokal"
    archiv_pfad: Path = Path("daten/archiv")
    bucket: str | None = None
    index_pfad: Path = Path("daten/manifest.jsonl")
    zustand_pfad: Path = Path("daten/zustand.json")
    gmail_suche: str = "label:Belege has:attachment"
    gmail_suche_mail: str = SUCHE_MAIL  # #154: Mails ohne Anhang mit Rechnung im Text; leer = aus
    gmail_credentials: Path = Path("credentials.json")
    gmail_token: Path = Path("token.json")
    endungen: list[str] = field(
        default_factory=lambda: ["pdf", "xml", "jpg", "jpeg", "png", "heic", "tif", "tiff"]
    )
    min_bildgroesse_kb: int = 30
    regeln: Regeln = field(default_factory=Regeln)
    bestand: Path | None = None  # Ordner mit Belegen, die schon bei DATEV liegen
    zuordnung_ab: str | None = None  # JJJJ-MM-TT: ab hier zählen Zahlungen ohne Beleg (#84); ohne Eintrag keine
    kontoblatt: Path | None = None  # DATEV-Kontoblatt für die Buchungsvorschläge (#96); ohne Eintrag keine
    datev: "DatevKonfig" = None  # type: ignore[assignment]
    relevanz_aktiv: bool = True  # #163: unklare Anhänge von Claude (`claude -p`) auf Relevanz prüfen lassen
    relevanz_modell: str = "sonnet"
    relevanz_zeitgrenze: int = 120  # Sekunden je Aufruf
    relevanz_max_je_lauf: int = 40  # `belege relevanz`: so viele offene je Lauf, der Rest beim nächsten
    recherche_aktiv: bool = False  # #173: Belegrecherche durch Claude; erst nach der Messung (#175) einschalten
    recherche_modell: str = "sonnet"
    recherche_zeitgrenze: int = 120  # Sekunden je Aufruf
    recherche_max_je_lauf: int = 20  # offene Ausgaben je Lauf, neueste zuerst
    recherche_tage_nachlauf: int = 7  # jüngere Zahlungen noch nicht: die Rechnung kann nachkommen (zuordnung.VOR)
    recherche_schwelle_sicher: int | None = None  # leer: nichts ist „sicher“, bis die Messung einen Wert zeigt
    recherche_schwelle_mittel: int | None = None
    recherche_selbst_ablegen: bool = False  # #180: sichere Funde selbst ablegen (ADR-0046)
    hinweis_claude: bool = False  # #206: Hinweise zu Zahlungen, die keine Regel deutet, von Claude deuten lassen
    hinweis_modell: str = "sonnet"
    hinweis_zeitgrenze: int = 120  # Sekunden je Aufruf
    hinweis_abstand: int = 60  # Sekunden zwischen zwei Durchgängen der Hintergrundarbeit
    hinweis_versuche: int = 3  # Fehler auf denselben Eintrag, dann „ungedeutet“
    hinweis_ticket_repo: str = ""  # #244: „Besitzer/Repo“ für Tickets bei fehlendem Abrufweg; leer: aus (Token in BUHA_TICKET_TOKEN)
    imap: ImapKonfig | None = None  # #255: ohne Abschnitt [imap] ist `belege imap` aus

    def __post_init__(self):
        if self.datev is None:
            self.datev = DatevKonfig()


def lade(pfad: Path | str = "config.toml") -> Konfiguration:
    pfad = Path(pfad)
    if not pfad.exists():
        raise FileNotFoundError(
            f"{pfad} fehlt. Kopiere config.example.toml nach config.toml und passe sie an."
        )
    roh = tomllib.loads(pfad.read_text(encoding="utf-8"))
    basis = pfad.resolve().parent

    def p(wert: str) -> Path:
        q = Path(wert)
        return q if q.is_absolute() else basis / q

    archiv = roh.get("archiv", {})
    index = roh.get("index", {})
    gmail = roh.get("gmail", {})
    eingang = roh.get("eingang", {})
    k = Konfiguration()
    k.archiv_typ = archiv.get("typ", k.archiv_typ)
    k.archiv_pfad = p(archiv.get("pfad", str(k.archiv_pfad)))
    k.bucket = archiv.get("bucket")
    k.index_pfad = p(index.get("pfad", str(k.index_pfad)))
    k.zustand_pfad = p(index.get("zustand", str(k.zustand_pfad)))
    k.gmail_suche = gmail.get("suche", k.gmail_suche)
    k.gmail_suche_mail = str(gmail.get("suche_mail", k.gmail_suche_mail))
    k.gmail_credentials = p(gmail.get("credentials", str(k.gmail_credentials)))
    k.gmail_token = p(gmail.get("token", str(k.gmail_token)))
    k.endungen = [e.lower().lstrip(".") for e in eingang.get("endungen", k.endungen)]
    k.min_bildgroesse_kb = int(eingang.get("min_bildgroesse_kb", k.min_bildgroesse_kb))
    e = roh.get("erkennung", {})
    k.regeln = Regeln(
        empfaenger=[str(x) for x in e.get("empfaenger", [])],
        private_karten=[str(x) for x in e.get("private_karten", [])],
        karten_ausnahmen=[str(x) for x in e.get("karten_ausnahmen", []) if str(x).strip()],
        anschrift=[str(x) for x in e.get("anschrift", []) if str(x).strip()],
    )
    k.bestand = p(e["bestand"]) if e.get("bestand") else None
    ab = roh.get("zuordnung", {}).get("ab")
    if ab is not None:
        try:
            k.zuordnung_ab = date.fromisoformat(str(ab)).isoformat()
        except ValueError:
            raise ValueError(f"zuordnung.ab muss ein Datum JJJJ-MM-TT sein, nicht {ab!r}") from None
    kb = roh.get("kontierung", {}).get("kontoblatt")
    k.kontoblatt = p(str(kb)) if kb else None
    r = roh.get("relevanz", {})
    k.relevanz_aktiv = bool(r.get("aktiv", k.relevanz_aktiv))
    k.relevanz_modell = str(r.get("modell", k.relevanz_modell))
    k.relevanz_zeitgrenze = int(r.get("zeitgrenze", k.relevanz_zeitgrenze))
    k.relevanz_max_je_lauf = int(r.get("max_je_lauf", k.relevanz_max_je_lauf))
    r = roh.get("recherche", {})
    k.recherche_aktiv = bool(r.get("aktiv", k.recherche_aktiv))
    k.recherche_modell = str(r.get("modell", k.recherche_modell))
    k.recherche_selbst_ablegen = bool(r.get("selbst_ablegen", k.recherche_selbst_ablegen))
    for n in ("zeitgrenze", "max_je_lauf", "tage_nachlauf"):
        setattr(k, "recherche_" + n, int(r.get(n, getattr(k, "recherche_" + n))))
    for n in ("schwelle_sicher", "schwelle_mittel"):
        setattr(k, "recherche_" + n, None if r.get(n) in (None, "") else int(r[n]))
    h = roh.get("hinweis", {})
    k.hinweis_claude = bool(h.get("claude", k.hinweis_claude))
    k.hinweis_modell = str(h.get("modell", k.hinweis_modell))
    k.hinweis_ticket_repo = str(h.get("ticket_repo", k.hinweis_ticket_repo)).strip()
    for n in ("zeitgrenze", "abstand", "versuche"):
        setattr(k, "hinweis_" + n, int(h.get(n, getattr(k, "hinweis_" + n))))
    k.imap = _imap(roh["imap"], p) if "imap" in roh else None
    d = roh.get("datev", {})
    k.datev = DatevKonfig(
        beraternummer=d.get("beraternummer"),
        mandantennummer=d.get("mandantennummer"),
        sachkontenlaenge=int(d.get("sachkontenlaenge", 4)),
        wj_beginn=d.get("wj_beginn", "01-01"),
        bankkonto=d.get("bankkonto"),
        verrechnungskonto=d.get("verrechnungskonto"),
        kursdifferenzkonto=d.get("kursdifferenzkonto"),
        kontenrahmen=d.get("kontenrahmen", ""),
        mandantenname=d.get("mandantenname", "HENEMM GmbH"),
        firma=d.get("mandantenname", ""),
        exportiert_von=d.get("exportiert_von", d.get("mandantenname", "HENEMM GmbH")),
        diktatkuerzel=d.get("diktatkuerzel", ""),
    )
    if k.archiv_typ not in ("lokal", "gcs"):
        raise ValueError(f"archiv.typ muss 'lokal' oder 'gcs' sein, nicht {k.archiv_typ!r}")
    if k.archiv_typ == "gcs" and not k.bucket:
        raise ValueError("archiv.bucket fehlt (nötig bei typ = 'gcs')")
    return k


def _imap(i: dict, p) -> ImapKonfig:
    if "passwort" in i:
        raise ValueError("imap.passwort gehört nicht in config.toml, nur imap.passwort_datei")
    try:
        return ImapKonfig(host=str(i["host"]), benutzer=str(i["benutzer"]), passwort_datei=p(str(i["passwort_datei"])),
                          port=int(i.get("port", 993)), ordner=[str(x) for x in i.get("ordner", ["INBOX"])],
                          stichwoerter=[str(x) for x in i.get("stichwoerter", STICHWOERTER)])
    except KeyError as ex:
        raise ValueError(f"imap.{ex.args[0]} fehlt in config.toml") from None
