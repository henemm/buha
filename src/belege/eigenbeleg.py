"""Eigenbeleg (#361, ADR-0040): Wunsch aus dem Hinweis des Betreibers lesen und den Beleg als PDF bauen.

Nur feste Regeln, kein Modell. Ein Eigenbeleg kommt unveränderbar ins Archiv, darum zählt nur eine klare Aussage: das Wort
„Eigenbeleg“ oder „es gibt keine Rechnung“. Fragen, Verneinungen und „noch keine Rechnung“ lösen nichts aus.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from . import pdf, texte_de, zahlungshinweis
from .eingang import nachsuche
from .hinweis import _FALTEN

T = texte_de.TEXTE
FRAGEN = {"gegenstand": T["eigenbeleg.frage.gegenstand"], "empfaenger": T["eigenbeleg.frage.empfaenger"],
          "beides": T["eigenbeleg.frage.beides"]}
_WORT = re.compile(r"\beigen-?beleg\w*", re.IGNORECASE)
_BELEG = r"(?:rechnung(?:en)?|belege?|quittung(?:en)?|kassenbons?|bons?|kassenzettel)\b"
_KEINE = re.compile(rf"\b(?:gibt|gab)\b(?:\s+\w+){{0,4}}?\s+keine?n?\s+(?:\w+\s+)?{_BELEG}|"
                    rf"\bkeine?n?\s+(?:\w+\s+)?{_BELEG}(?:\s+\w+){{0,4}}?\s+(?:ausgestellt|vorhanden|verfügbar|gibt|gab)\b|"
                    rf"\b{_BELEG}\s+(?:gibt|gab)\s+es\s+(?:\w+\s+)?nicht\b", re.IGNORECASE)
_NICHT = re.compile(r"\bkeine?n?\s+(?:\w+\s+)?eigen-?beleg|\beigen-?beleg\w*(?:\s+\w+){0,3}\s+nicht\b|\bnicht\b(?:\s+\w+){0,3}\s+eigen-?beleg"
                    r"|\bnoch\s+keine?n?\b|\b(?:nötig|notwendig|erforderlich)\b|\?", re.IGNORECASE)
_IMMER = re.compile(r"\b(?:immer|stets|künftig|zukünftig|monatlich|regelmäßig)\b|"
                    r"\b(?:alle|jede[nrs]?)\s+(?:\w+\s+){1,2}?(?:an|bei|von|dies\w+)\b", re.IGNORECASE)
_FUER = re.compile(r"^.*?\beigen-?beleg\w*\s+(?:\w+\s+)?(?:für|über|wegen)\s+", re.IGNORECASE)
_SAETZE = re.compile(r"(?<=[.!?;:])\s+(?=[A-ZÄÖÜ\"„])|\n+|(?<=[a-zäöüß]{3})\.\s+")
# Wörter, die allein keinen Gegenstand ergeben („Bitte immer für alle Zahlungen an diesen Empfänger“)
_LEER = frozenset("""bitte immer stets kuenftig zukuenftig alle jede jeden jedes jeder diese dieser diesen dieses dafuer dazu hier
    das die der den dem des ein eine einen gilt gelten fuer auch und oder so es ist sind war wie von bei beim zum zur mit zahlung
    zahlungen buchung buchungen empfaenger betreiber anbieter erstellen erstelle anlegen lege mache machen nutze brauche brauchen
    ich wir danke ja leider aber nur noch mal einfach monatlich regelmaessig""".split())


@dataclass(frozen=True)
class Auftrag:
    empfaenger: str
    gegenstand: str
    hinweis: str  # Wortlaut des Betreibers
    immer: bool = False


def _aussage(text: str) -> str:
    """Der Text ohne die Sätze und Satzteile, die nur den Eigenbeleg verlangen, die fehlende Rechnung nennen oder die Regel."""
    teile = []
    for satz in _SAETZE.split(text):
        satz = _FUER.sub("", satz)
        klar = not (_WORT.search(satz) or _KEINE.search(satz))
        for stueck in [satz] if klar else re.split(r",\s+|\s+[–-]\s+|\s+(?:und|weil|denn|da)\s+", satz):
            stueck = re.sub(r"\s+(?:erstellen|anlegen|machen)\s*$", "", stueck.strip(" .,;:!")).strip()
            if _WORT.search(stueck) or _KEINE.search(stueck) or not _sagt_etwas(stueck):
                continue
            teile.append(stueck)
    return "; ".join(teile)


def _sagt_etwas(text: str) -> bool:
    return any(len(w) >= 3 and w.lower().translate(_FALTEN) not in _LEER for w in re.findall(r"[^\W\d_]+", text))


def deute(text: str, name: str | None, eintraege: list[dict] = ()) -> Auftrag | str | None:
    """Der Auftrag, eine Rückfrage nach genau der fehlenden Angabe oder None (kein Eigenbeleg verlangt). `eintraege` ist der
    Verlauf der Zahlung vor diesem Text; aus ihm zählen die Texte des Betreibers ab dem jüngsten Hinweis."""
    name = (name or "").strip()
    start = max((i for i, e in enumerate(eintraege) if e["art"] == "hinweis"), default=0)
    verlauf = [e for e in eintraege[start:] if e["art"] != "fehler"]
    frage = next((f for f, wortlaut in FRAGEN.items() if verlauf and verlauf[-1]["art"] == "rueckfrage"
                  and verlauf[-1]["text"] == wortlaut), None)
    if _NICHT.search(text) or not (frage or _WORT.search(text) or _KEINE.search(text)):
        return None
    if not frage and not _WORT.search(text) and zahlungshinweis.deute(text, name) is not None:
        return None  # „keine Rechnung, Bankgebühr“ bleibt „Kein Beleg nötig“
    # auf eine Rückfrage von Claude (anderer Wortlaut) folgt der Text als Antwort: der Hinweis davor gehört dazu
    davor = [e["text"] for e in verlauf if e["art"] in ("hinweis", "antwort")] if verlauf and verlauf[-1]["art"] == "rueckfrage" else []
    texte = [*davor, text]
    antwort = " ".join(text.split())
    gegenstand = antwort if frage in ("gegenstand", "beides") else "; ".join(
        a for t in (davor if frage == "empfaenger" else texte) if (a := _aussage(t)))
    empfaenger = name or (antwort if frage in ("empfaenger", "beides") else "")
    if not (gegenstand and empfaenger):
        return FRAGEN["beides" if not (gegenstand or empfaenger) else "empfaenger" if gegenstand else "gegenstand"]
    immer = nachsuche.mit_namen(name) and any(_IMMER.search(t) for t in texte)
    return Auftrag(empfaenger, gegenstand, "\n".join(texte), immer)


def _tag(iso: str) -> str:
    return f"{iso[8:10]}.{iso[5:7]}.{iso[:4]}"


def betrag(cent: int) -> str:
    return f"{abs(cent) // 100:,}".replace(",", ".") + f",{abs(cent) % 100:02d} EUR"


def dateiname(zahlung: dict, empfaenger: str) -> str:
    kern = re.sub(r"[^\w-]+", "-", empfaenger).strip("-_")[:60].rstrip("-_")
    return f"Eigenbeleg_{zahlung['datum'][:10]}_{kern or 'Zahlung'}.pdf"


def dokument(auftrag: Auftrag, zahlung: dict, heute: str, ersteller: str) -> bytes:
    """Das PDF mit allen Pflichtangaben; `auslesen` liest die Angaben unter denselben Namen (`eigenbeleg.angabe.*`) zurück."""
    angaben = [("vermerk", T["eigenbeleg.vermerk"]), ("datum", _tag(zahlung["datum"])), ("betrag", betrag(zahlung["betrag"])),
               ("empfaenger", auftrag.empfaenger), ("gegenstand", auftrag.gegenstand), ("grund", T["eigenbeleg.grund"]),
               ("hinweis", auftrag.hinweis), ("bank", T["eigenbeleg.bank"].format(
                   tag=_tag(zahlung["datum"]), betrag=betrag(zahlung["betrag"]), nr=zahlung["finom_id"])),
               ("zweck", zahlung.get("zweck") or "–"), ("erstellt", _tag(heute)), ("ersteller", ersteller)]
    return pdf.erzeuge(T["eigenbeleg.titel"], [(T["eigenbeleg.angabe." + n] + ":", w) for n, w in angaben])
