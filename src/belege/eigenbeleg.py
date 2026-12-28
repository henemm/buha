"""Eigenbeleg (#361, ADR-0040): Wunsch aus dem Hinweis des Betreibers lesen und den Beleg als PDF bauen.

Nur feste Regeln, kein Modell. Ein Eigenbeleg kommt unveränderbar ins Archiv. Sofort entsteht er deshalb nur, wenn eine einzige
Nachricht ihn in einer der festen Formen (`_FORDERUNG`) fordert und den Gegenstand nennt (`verlangt`). Alles andere ist höchstens
ein Auftrag zum Vorschlagen; Fragen, Verneinungen und Aufgeschobenes (`_SPERRE`) lösen nichts aus.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from . import pdf, texte_de, zahlungshinweis
from .hinweis import _FALTEN

T = texte_de.EIGENBELEG
FRAGEN = {n: T["frage." + n] for n in ("gegenstand", "empfaenger", "beides", "schrift")}
_WORT = re.compile(r"\beigen-?beleg", re.IGNORECASE)
_FUELL = r"(?:bitte|mir|mal|dafür|hierfür|hierzu|dazu|hier|einfach|jetzt|dann|also|ja|danke)"
_TUN = r"(?:erstellen|anlegen|machen|ausstellen|erzeugen)"
# Die einzigen Formen, die den Beleg fordern: „(Bitte) (einen) Eigenbeleg (für X) (erstellen)“ und „Erstelle … Eigenbeleg (für X)“
_FORDERUNG = re.compile(rf"(?:{_FUELL}\s+)*(?:(?:(?:ich|wir)\s+)?brauchen?\s+)?(?:(?:erstell|leg|mach|erzeug)e?\s+(?:{_FUELL}\s+)*)?(?:(?:einen|den|ein)\s+)?eigen-?beleg"
                        rf"(?:\s+{_FUELL})*(?:\s+an)?(?:\s+{_TUN})?(?:\s+{_FUELL})*"
                        rf"(?:\s+(?:für|über|wegen)\s+(?P<wofuer>.+?)(?:\s+{_FUELL})*(?:\s+{_TUN})?)?", re.IGNORECASE)
_BELEG = r"(?:rechnung(?:en)?|belege?|quittung(?:en)?|kassenbons?|bons?|kassenzettel)\b"
_DAVOR = r"(?:\b(?:weil|denn|da|und|aber)\s+)?(?:\b(?:es|dafür|hierfür|dazu|leider|wurde)\s+)*"
_KEINE = re.compile(rf"{_DAVOR}(?:\b(?:gibt|gab)\b(?:\s+\w+){{0,4}}?\s+keine?n?\s+{_BELEG}|"
                    rf"\bkeine?n?\s+{_BELEG}(?:\s+\w+){{0,2}}?\s+(?:ausgestellt|vorhanden|verfügbar|erhalten|bekommen|gibt|gab)\b|"
                    rf"\b{_BELEG}\s+(?:gibt|gab)\s+es\s+(?:\w+\s+)?nicht\b|"
                    rf"(?<![^\s,;.])keine?n?\s+{_BELEG}(?=\s*(?:[,;.!]|$)))(?:\s+(?:für|über)\s+)?", re.IGNORECASE)
_ZEIT = r"noch|bisher|bislang|derzeit|momentan|vorerst|zunächst"
_NOCH = re.compile(rf"\b(?:{_ZEIT})\b|\?|(?:^|[.!;:\n]\s*)"
                   r"(?:(?:gibt|gab|kann|kannst|soll|muss|darf|hast)\s|(?:brauchen?|haben?)\s+(?:ich|wir|man)\b)", re.IGNORECASE)
# Antwort auf eine Frage nach der Rechnung: nimmt die Forderung danach nicht zurück, macht sie aber zum Vorschlag
_EINLEITUNG = re.compile(r"\s*(?:(?:nein|nee|nö)\b|wie\s+(?:(?:schon|bereits|oben|eben)\s+)?gesagt\b)[\s,.:!–-]*(?=\w)", re.IGNORECASE)
_KEIN_ZUGANG = re.compile(r"\bkeine?n?\s+(?:app|konto|kundenkonto|portal|kundenportal|zugang|login)(?=\s*(?:[,;.!]|$))", re.IGNORECASE)
# Bleibt nach dem Herausnehmen von „es gibt keine Rechnung“ eines dieser Wörter, ist der Text keine klare Anweisung
_SPERRE = re.compile(rf"\b(?:nicht|nein|nee|nö|nie|niemals|kein\w*|ohne|statt|anstatt|stattdessen|falls|wenn|sobald|sofern|erst|später|"
                     r"vielleicht|eventuell|evtl|ggf|gegebenenfalls|eigentlich|kommt|kommen|kam|folgt|doch|sondern|stopp?|halt|warte|"
                     r"moment|abbrechen|abbruch|lass|lassen|vergiss|wie|was|warum|wieso|weshalb|wer|wann|ob|selbst|selber|löschen?|"
                     r"stornier\w*|unnötig|überflüssig|falsch|schon|bereits|such\w*|gefunden|liegt|nachreich\w*|lade|weiß|unklar|"
                     r"portal|kundenportal|kundenkonto|postfach|per\s+(?:e-?)?mail|per\s+post|rechnung\w*|(?<!eigen-)belege?|quittung\w*)\b",
                     re.IGNORECASE)
# Dann nur vorschlagen: ganze Aussagen („… war ein Irrtum“), Aufgeschobenes, Satzreste („An der Säule“)
_UNSICHER = re.compile(r"\b(?:ich|wir|man|brauchen?|(?:kassen)?bons?|kassenzettel|ist|sind|war|waren|wäre|wird|hat|morgen|bald|danach|nachher|steuerb\w+)\b|"
                       r"(?:^|[.!;,:\n]\s*)(?:an|am|auf|bei|beim|in|im|für|von|vom)\s", re.IGNORECASE)
_OHNE_FUER = re.compile(rf"(?:{_FUELL}\s+)*(?i:eigen-?beleg)\s+(?=[A-ZÄÖÜ])")  # „Eigenbeleg Ladung Firmenwagen“
# Nach Zahl oder Abkürzung („3. Dezember“, „St. Gallen“) endet ein Satz nur vor einer neuen Forderung
_SAETZE = re.compile(r"(?<=[!;])\s+(?=[A-ZÄÖÜ\"„])|(?<=:)\s+|\n+|(?<=[a-zäöüß]{3})\.\s+|(?<=\san)\.\s+|"
                     r"(?<=\.)\s+(?=(?:Bitte|Eigen-?[Bb]eleg|Erstell|Leg|Mach|Danke)\w*\b)")
# Wörter, die allein keinen Gegenstand ergeben („Bitte immer für alle Zahlungen an diesen Empfänger“)
_LEER = frozenset("""bitte immer stets kuenftig zukuenftig alle jede jeden jedes jeder diese dieser diesen dieses dafuer dazu hier
    das die der den dem des ein eine einen gilt gelten fuer auch und oder so es ist sind war wie von bei beim zum zur mit zahlung
    zahlungen buchung buchungen empfaenger betreiber anbieter erstellen erstelle anlegen lege mache machen nutze brauche brauchen
    ich wir habe hab danke ja leider aber nur noch mal einfach monatlich regelmaessig okay gut genau weil denn wurde geschaeftlich betrieblich
    dienstlich""".split())
# Zeit, Betrag und „die andere Zahlung“ sagen auch zusammen nicht, wofür gezahlt wurde
_NEBENBEI = _LEER | frozenset("""vom bis ueber eur euro cent andere anderen anderer januar februar maerz april mai juni juli august
    september oktober november dezember firma betrag abbuchung kartenzahlung kreditkartenzahlung ueberweisung lastschrift umsatz posten
    ausgabe ausgaben kosten vorgang bankbuchung kauf rechnung beleg sonstiges unbekannt heute gestern""".split())
# Sofort nur bei schlichter Benennung: Hauptwörter, Zahlen, diese Bindewörter und ein Eigenschaftswort vorn („das monatliche Laden“).
# Jedes andere kleingeschriebene Wort („Parken macht Anna“) und jeder Vorbehalt führt zum Vorschlag.
_BINDE = frozenset("""der die das den dem des ein eine einen einem einer eines und oder am an im in ins auf aus bei beim mit nach vom von
    vor zu zum zur für bis ab je pro über unter zwischen""".split())
_VORBEHALT = re.compile(r"\b(?:all\w*|dies\w*|jede\w*|ander\w*|nächste\w*|beide\w*|mehrere\w*|original\w*|entwurf|vorschlag|kopie|notfall|fall|test|"
                        r"verlust|irrtum|storno|klärung|prüfung|ansicht|rückfrage|anfrage|ablehnung|verzicht|fehlanzeige|quatsch|unsinn|von\s+hand|(?:mon|diens|donners|frei|sams|sonn)tag|mittwoch|woche)\b", re.IGNORECASE)


@dataclass(frozen=True)
class Auftrag:
    empfaenger: str
    gegenstand: str
    hinweis: str  # Wortlaut des Betreibers
    verlangt: bool  # der Betreiber fordert den Eigenbeleg; sonst nur vorschlagen


def _sagt_etwas(text: str) -> bool:
    return any(len(w) >= 3 and w.lower().translate(_FALTEN) not in _LEER for w in re.findall(r"[^\W\d_]+", text))


def _schlicht(gegenstand: str, name: str) -> bool:
    """Der Gegenstand benennt nur eine Sache; der Empfänger allein ist keine."""
    if _VORBEHALT.search(gegenstand) or gegenstand.lower() == name.lower():
        return False
    for teil in re.split(r"[,;]\s+", gegenstand):
        klein = [w for w in teil.split() if w[:1].islower() and w not in _BINDE]
        vorn = next((w for w in teil.split() if w not in _BINDE), "")
        if klein and not (klein == [vorn] and re.search(r"e[mnrs]?$", vorn)):
            return False
    return True


def _aussage(text: str) -> tuple[str, bool] | None:
    """(Gegenstand, gefordert) aus einem Text des Betreibers; None, wenn er fragt, verneint oder aufschiebt. Der Gegenstand ist der
    Text ohne die Satzteile, die nur den Eigenbeleg fordern oder die fehlende Rechnung nennen."""
    if einleitung := _EINLEITUNG.match(text):
        text = text[einleitung.end():]
    rest = _KEINE.sub(", ", text)
    if kein_zugang := _KEIN_ZUGANG.search(rest):
        rest = _KEIN_ZUGANG.sub(", ", rest)
    if _NOCH.search(text) or _SPERRE.search(rest):
        return None
    saetze, gefordert, satzrest, unklar = [], False, False, bool(einleitung or kein_zugang or _UNSICHER.search(rest))
    for satz in _SAETZE.split(rest):
        teile = []
        for stueck in re.split(r",\s*(?!\d)|\s+[–-]\s+", satz):
            stueck = re.sub(r"^(?:und|aber)\s+", "", stueck.strip(" .,;:!"))
            if m := _FORDERUNG.fullmatch(stueck):
                gefordert, stueck = True, m["wofuer"] or ""
            elif _WORT.search(stueck):
                unklar = True  # das Wort steht da, aber in keiner der festen Formen
                if not (m := _OHNE_FUER.match(stueck)):
                    continue
                stueck = stueck[m.end():]
            if _sagt_etwas(stueck):
                teile.append(stueck)
                satzrest = satzrest or stueck.split()[-1].isalpha() and stueck.split()[-1].islower()  # „… zurücknehmen“, „… erledigt“
        saetze += [", ".join(teile)] if teile else []
    if not any(w.lower().translate(_FALTEN) not in _NEBENBEI for s in saetze for w in re.findall(r"[^\W\d_]{3,}", s)):
        saetze, satzrest = [], False
    return "; ".join(saetze), gefordert and not (unklar or satzrest) and len(saetze) < 2  # ein zweiter Satz könnte ein Vorbehalt sein


def deute(text: str, name: str | None, eintraege: list[dict] = ()) -> Auftrag | str | None:
    """Der Auftrag, eine Rückfrage nach genau der fehlenden Angabe oder None (kein Eigenbeleg verlangt). `eintraege` ist der
    Verlauf der Zahlung vor diesem Text; aus ihm zählen die Texte des Betreibers ab dem jüngsten Hinweis."""
    name = pdf.lesbar(name or "") or ""  # fremde Schrift: den Namen nennt der Betreiber
    start = max((i for i, e in enumerate(eintraege) if e["art"] == "hinweis"), default=0)
    verlauf = [e for e in eintraege[start:] if e["art"] != "fehler"]
    frage = next((f for f, wortlaut in FRAGEN.items() if verlauf and verlauf[-1]["art"] == "rueckfrage"
                  and verlauf[-1]["text"] == wortlaut), None)
    if not (frage or _WORT.search(text) or _KEINE.search(text)) or (eigen := _aussage(text)) is None:
        return None
    gegenstand, gefordert = eigen
    if zahlungshinweis.deute(text, name) is not None:
        if frage or not _WORT.search(text):
            return None  # „keine Rechnung, Bankgebühr“ bleibt „Kein Beleg nötig“
        gefordert = False
    davor = [e["text"] for e in verlauf if e["art"] in ("hinweis", "antwort")]
    frueher = "; ".join(a[0] for t in davor if (a := _aussage(t)) and a[0] and pdf.lesbar(a[0]))
    empfaenger = name
    if frage in ("empfaenger", "beides") and gegenstand:
        empfaenger = name or gegenstand
        gegenstand = frueher or gegenstand
    elif not gegenstand and frueher:
        gegenstand, gefordert, text = frueher, False, "\n".join([*davor, text])
    if (lateinisch := pdf.lesbar(gegenstand)) is None:
        return FRAGEN["schrift"]
    if (empfaenger := pdf.lesbar(empfaenger)) is None:
        return FRAGEN["empfaenger"]
    if lateinisch and empfaenger:
        ganz = lateinisch == " ".join(gegenstand.split())  # sonst fiel ein Zeichen wie „❌“ weg
        return Auftrag(empfaenger, lateinisch, text, gefordert and ganz and not frage and _schlicht(lateinisch, empfaenger))
    if frage or not gefordert and not (_WORT.search(text) and lateinisch):
        return None  # nichts gefordert oder schon gefragt: keine Rückfrage von hier
    return FRAGEN["beides" if not (lateinisch or empfaenger) else "empfaenger" if lateinisch else "gegenstand"]


def wortlaut(eintraege: list[dict]) -> str:
    """Alle Texte des Betreibers zu einer Zahlung, für einen übernommenen Vorschlag."""
    return "\n".join(e["text"] for e in eintraege if e["art"] in ("hinweis", "antwort"))


def _tag(iso: str) -> str:
    return f"{iso[8:10]}.{iso[5:7]}.{iso[:4]}"


def betrag(cent: int) -> str:
    return f"{abs(cent) // 100:,}".replace(",", ".") + f",{abs(cent) % 100:02d} EUR"


def dateiname(zahlung: dict, empfaenger: str) -> str:
    kern = re.sub(r"[^\w-]+", "-", empfaenger).strip("-_")[:60].rstrip("-_")
    return f"Eigenbeleg_{zahlung['datum'][:10]}_{kern or 'Zahlung'}.pdf"


def dokument(auftrag: Auftrag, zahlung: dict, heute: str, ersteller: str) -> bytes:
    """Das PDF mit allen Pflichtangaben; `auslesen` liest die Angaben unter denselben Namen (`angabe.*`) zurück."""
    angaben = [("vermerk", T["vermerk"]), ("datum", _tag(zahlung["datum"])), ("betrag", betrag(zahlung["betrag"])),
               ("empfaenger", auftrag.empfaenger), ("gegenstand", auftrag.gegenstand), ("grund", T["grund"]),
               ("hinweis", auftrag.hinweis), ("bank", T["bank"].format(
                   tag=_tag(zahlung["datum"]), betrag=betrag(zahlung["betrag"]), nr=zahlung["finom_id"])),
               ("zweck", zahlung.get("zweck") or "–"), ("erstellt", _tag(heute)), ("ersteller", ersteller)]
    return pdf.erzeuge(T["titel"], [(T["angabe." + n] + ":", w) for n, w in angaben])
