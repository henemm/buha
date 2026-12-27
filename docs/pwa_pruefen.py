#!/usr/bin/env python3
"""Prüft einen Projektordner gegen den PWA-Standard (henemm-infra#1026). Bedienung und Regeln: docs/pwa-pruefen.md

Nur Regeln, kein Netz, kein Schreiben. `erfüllt` gibt es nur bei PWA-01 und PWA-14; sonst heißt ein gefundenes
Anzeichen `nicht prüfbar` (ein Mensch oder Test muss hinsehen), ein fehlendes `fehlt`. Im Zweifel `nicht prüfbar`.
Quelle: henemm-infra/scripts/pwa_pruefen.py, in den Projekten liegt eine unveränderte Kopie neben pwa-standard.md.
"""
import argparse
import ast
import io
import json
import os
import re
import sys
import tokenize
import warnings
from collections import Counter
from functools import cached_property
from pathlib import Path

HIER = Path(__file__).resolve().parent
KOPIE, EINSTELLUNGEN = "docs/pwa-standard.md", "docs/pwa-standard.json"
PFLICHT = ("kennung", "grund", "seit", "beleg")
UNKLAR = "\0"  # Wert, der erst zur Laufzeit feststeht
NICHT_LESBAR = (SyntaxError, ValueError, RecursionError, MemoryError, tokenize.TokenError)

AUSGELASSEN = {"docs", "node_modules", "bower_components", "site-packages", "vendor", "dist", "build", "venv", "out", "target", "coverage",
               "__pycache__"}
ENTWURF = re.compile(r"^design$|^(.*[-_ ])?(mock-?ups?|handoff)$", re.I)  # Gestaltungsordner ganz oben im Projekt
SPERRDATEI = re.compile(r"(-lock\.(json|ya?ml)|^npm-shrinkwrap\.json|mock-?ups?\.html|^(test_)?pwa_pruefen\.py)$", re.I)
ENDUNGEN = {".py", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".svelte", ".html", ".css", ".go", ".yml", ".yaml", ".json",
            ".webmanifest", ".conf"}
JS = {".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".svelte"}
TESTDATEI = re.compile(r"(^|/)(tests?|e2e|__tests__|fixtures)/|(^|/)(test_[^/]*|conftest)\.py$|[._](test|spec)\.\w+$")
ARBEITER = re.compile(r"(^|/)(sw|service-?worker)\b[^/]*$")
TEXTDATEI = re.compile(r"(^|/)(texte?|i18n|messages|locales?)\b|(^|/)texte?_")
DIENSTSEITE = re.compile(r"(^|/)(server|scripts|werkzeuge|tools|betrieb|ops)/")

# Je Kennung alle nötigen Anzeichen: (Name, Muster, wo gesucht wird). Fehlt eines, ist es eine Lücke.
REGELN = {
    "PWA-02": [("eigener Vorrat im Service Worker", r"caches\.open\(", "arbeiter")],
    "PWA-03": [("Suche nach neuer Version", r"\.update\(\)", "ui"), ("wartende Version", r"\.waiting\b", "ui")],
    "PWA-04": [("Schutz angefangener Eingaben", r"eingabeOffen|ungespeichert|awaitPendingSave|unsaved|isDirty|beforeunload", "ui")],
    "PWA-05": [("Reaktion auf die Rückkehr (visibilitychange)", r"visibilitychange", "ui")],
    "PWA-06": [("Zeitgrenze für Netzabrufe", r"AbortSignal\.timeout|new AbortController", "ui")],
    "PWA-07": [("Meldung bei fehlendem Netz", r"navigator\.onLine|[\"']offline[\"']|OfflineError|(kein|ohne) netz|keine verbindung", "ui"),
               ("Meldung bei gestörtem Dienst", r"status\s*[<>]=?\s*50\d|gestört|störung|nicht erreichbar", "ui")],
    "PWA-08": [("Randabstand (safe-area-inset)", r"safe-area-inset", "app"),
               ("volle Höhe", r"\b100[dsl]?vh\b|\bh-(screen|[dsl]vh)\b|fill-available|--(viewport|hoehe|app-h)", "ui")],
    "PWA-09": [("Rücksicht auf die Tastatur (visualViewport)", r"visualViewport|interactive-widget", "ui")],
    "PWA-10": [("Zurückziehen von Zugängen", r"entzieh|entzogen|widerruf|revoke(?!ObjectURL)|zur(ü|ue)ckzieh", "app")],
    "PWA-11": [("Leeren des Geräts beim Abmelden", r"caches\.delete|deleteDatabase|localStorage\.clear|clear-site-data"
                                                   r"|store\.clear\(", "seite")],
    "PWA-12": [("Content-Security-Policy", r"content-security-policy|\bcsp:\s*\{", "app"), ("frame-ancestors", r"frame-ancestors", "app"),
               ("nosniff", r"nosniff", "app"), ("Referrer-Policy", r"referrer-policy", "app")],
    "PWA-13": [("Test gegen fremde Anfragen", r"nichts[ _]fremdes|kein\w*[ _]fremde\w?[ _](adress|server|host|anfrag|skript|quelle)"
                                                  r"|fremdanfrage|(foreign|external)\W?(host|origin|request)", "test")],
    "PWA-15": [("Browser-Tests in der CI (Playwright)", r"playwright", "ci"),
               ("Chromium", r"playwright install(?!.*(firefox|webkit))|playwright install.*chromium|microsoft\.com/playwright", "ci"),
               ("WebKit", r"playwright install(?!.*(chrom|firefox))|playwright install.*webkit|microsoft\.com/playwright", "ci")],
    "PWA-16": [("Anzeige „Stand von …“", r"[\"'`>„·(-] ?(?-i:Stand)(:? \{| vo[nm]\b)", "texte")],
    "PWA-17": [("Warteschlange auf dem Gerät", r"outbox|warteschlange|ausgang|vormerken|ungesendet", "ui"),
               ("Kennung je Eingabe", r"randomUUID|getRandomValues|idempot", "ui")],
    "PWA-18": [("Tipp auf die Mitteilung (notificationclick)", r"notificationclick", "ui"),
               ("Anmeldung für Mitteilungen (pushManager)", r"pushManager\.", "ui")],
    "PWA-19": [("Anmeldung (OAuth)", r"/oauth/|oauth-(authorization-server|protected-resource)", "app"),
               ("readOnlyHint", r"readOnlyHint", "app")],
    "PWA-20": [("Datenschutzseite", r"/(datenschutz|privacy)", "app")],
    "PWA-21": [("Konto löschen", r"(konto|account)[ _.]?(selbst )?(l(ö|oe)sch|delet)|(delete|remove|l(ö|oe)sche)_?(konto|account|user\b)", "app")],
    "PWA-22": [("Eigene Daten herunterladen", r"/export\b|export_antwort|daten_?export|data_?export", "app")],
    "PWA-23": [("Überall abmelden", r"(alle|(ü|ue)berall|allen ger(ä|ae)ten)[ _]?abmelden|(logout|signout|revoke)_?all", "app")],
    "PWA-24": [("Hilfe zum Installieren", r"beforeinstallprompt|(home|start)-?bildschirm|home screen", "texte")],
    "PWA-25": [("Abfangen von Fehlern", r"(^|[^\w.]|window\.)addEventListener\([\"'](error|unhandledrejection)|window\.onerror", "ui"),
               ("Meldung an den eigenen Dienst", r"sendBeacon|device-?log|client-?error", "ui")],
    "PWA-26": [("Prüfung mit axe", r"axe-core|axe\.min|axebuilder|axe_modul|axe\.run|axe[_-]playwright", "test")],
    "PWA-27": [("„Was ist neu“", r"was ist neu|whats-?new|what(’|'|\\')s new", "texte")],
}
# Gefunden heißt Lücke, auch wenn alle Anzeichen da sind. Gesucht wird über Zeilen hinweg.
FREMD = r"(https?:)?//(?!localhost|127\.)"
VERSTOESSE = {
    "PWA-12": ("unsafe-inline für Skripte", r"script-src(?:(?!-src\b)[^;]){0,400}unsafe-inline", "app"),
    "PWA-13": ("fremde Adresse", "|".join((
        rf"<(script|img|iframe|source|video|audio|embed)\b[^>]+\bsrc(set)?=\\?[\"']?{FREMD}",
        rf"<link\b(?![^>]*\brel=\\?[\"']?(canonical|alternate|author|license|me|help|next|prev|search)\b)[^>]+\bhref=\\?[\"']?{FREMD}",
        rf"(@import\s+(url\()?|\burl\()[\"']?{FREMD}", rf"\b(from|import|importScripts)\s*\(?\s*[\"'`](?=http){FREMD}",
        r"fonts\.(googleapis|gstatic)\.com", r"https?://[^\"'\s]*\{z\}")), "ui"),
}


# --- Projekt lesen -------------------------------------------------------------------------------------------------

TEXT = r"(?P<text>\"(?:\\.|[^\"\\\n])*\"|'(?:\\.|[^'\\\n])*'"
BLOCK = r"/\*.*?(?:\*/|\Z)"
STIL = re.compile(rf"{TEXT})|{BLOCK}", re.S)
REGEX = r"(?<=[=(,:!&|?{};\[\n])[ \t]*/(?![/*])(?:\\.|\[(?:\\.|[^\]\\\n])*\]|[^/\\\n\[])+/"
SKRIPT = re.compile(rf"{TEXT}|`(?:\\.|[^`\\])*`|{REGEX})|(?<![:\\])//[^\n]*|{BLOCK}", re.S)


def leeren(m):
    return m.groupdict().get("text") or " " + "\n" * m[0].count("\n")


def ohne_kommentare(text, endung, baum):
    """Gleiche Zeilenzahl, Kommentare geleert. Python-Beschreibungen (Docstrings) zählen als Kommentar."""
    if endung in {".html", ".svelte"}:
        text = re.sub(r"<!--.*?-->", leeren, text, flags=re.S)
    if endung == ".css" or endung in JS | {".html", ".go"}:
        text = (STIL if endung == ".css" else SKRIPT).sub(leeren, text)
    zeilen = text.split("\n")
    if endung == ".py" and baum:
        for k in ast.walk(baum):
            if isinstance(k, ast.Expr) and isinstance(k.value, ast.Constant) and isinstance(k.value.value, str):
                zeilen[k.lineno - 1:k.end_lineno] = [""] * (k.end_lineno - k.lineno + 1)
        try:
            for t in tokenize.generate_tokens(io.StringIO(text).readline):
                if t.type == tokenize.COMMENT:
                    zeilen[t.start[0] - 1] = zeilen[t.start[0] - 1][:t.start[1]]
            return zeilen
        except NICHT_LESBAR:
            pass
    if endung in {".py", ".yml", ".yaml", ".conf"}:
        return [re.sub(r"^\s*#.*|\s#\s.*", "", z) for z in zeilen]
    return zeilen


class Datei:
    def __init__(self, pfad, text):
        self.pfad, self.endung = pfad, Path(pfad).suffix.lower()
        self.text = text
        ci = pfad.startswith(".github/workflows/")
        test = not ci and bool(TESTDATEI.search(pfad))
        ui = self.endung in JS | {".html", ".css"} and not test and not DIENSTSEITE.search(pfad)
        arbeiter = ui and bool(ARBEITER.search(pfad))
        app = not ci and not test
        self.orte = {ort for ort, ja in (("ci", ci), ("test", test), ("app", app), ("ui", ui), ("arbeiter", arbeiter),
                                         ("seite", ui and not arbeiter), ("texte", ui or app and TEXTDATEI.search(pfad))) if ja}

    @cached_property
    def baum(self):
        try:
            return ast.parse(self.text) if self.endung == ".py" else None
        except NICHT_LESBAR:
            return None

    @cached_property
    def zeilen(self):
        return ohne_kommentare(self.text, self.endung, self.baum)


def lies_bytes(pfad):
    """Inhalt; None, wenn es die Datei nicht gibt; False, wenn sie da, aber unlesbar ist."""
    try:
        return pfad.read_bytes()
    except (FileNotFoundError, NotADirectoryError):
        return None
    except OSError:
        return False


def als_text(roh):
    return roh.decode("utf-8-sig", errors="replace").replace("\r\n", "\n")


def lies_projekt(ordner):
    """(Dateien, nicht gelesene Ordner, Unlesbares)"""
    dateien, ausgelassen, unlesbar = [], [], []

    def relativ(pfad):
        return Path(pfad).relative_to(ordner).as_posix()

    for wurzel, unter, namen in os.walk(ordner, onerror=lambda f: unlesbar.append(relativ(f.filename))):
        oben = Path(wurzel) == ordner
        if "pyvenv.cfg" in namen:
            ausgelassen.append(relativ(wurzel))
            unter[:] = []
            continue
        weg = {u for u in unter if u in AUSGELASSEN or oben and ENTWURF.search(u)}
        ausgelassen += sorted(relativ(Path(wurzel, u)) for u in weg - {"__pycache__"})
        unter[:] = sorted(u for u in unter if u not in weg and (not u.startswith(".") or oben and u == ".github"))
        for name in sorted(namen):
            pfad = Path(wurzel, name)
            if pfad.suffix.lower() not in ENDUNGEN or SPERRDATEI.search(name) or os.path.islink(pfad):
                continue
            roh = lies_bytes(pfad)
            if roh is False:
                unlesbar.append(relativ(pfad))
            elif roh:
                dateien.append(Datei(relativ(pfad), als_text(roh)))
    return dateien, ausgelassen, unlesbar


def suche(dateien, muster, ort, ganz=False):
    """Fundstellen als pfad:zeile; mit `ganz` über Zeilen hinweg."""
    regel = re.compile(muster, re.I)
    dateien = [d for d in dateien if ort in d.orte]
    if not ganz:
        dateien = [d for d in dateien if ort == "ci" or regel.search(d.text)]  # spart das Zerlegen aller übrigen
        return [f"{d.pfad}:{nr}" for d in dateien for nr, z in enumerate(d.zeilen, 1) if regel.search(z)]
    texte = ((d.pfad, "\n".join(d.zeilen)) for d in dateien)
    return [f"{pfad}:{text.count(chr(10), 0, m.start()) + 1}" for pfad, text in texte for m in regel.finditer(text)]


def kurz(stellen):
    return ", ".join(stellen[:2]) + (f" (+{len(stellen) - 2})" if len(stellen) > 2 else "")


# --- PWA-01: Manifest ----------------------------------------------------------------------------------------------

def py_wert(k, werte):
    """Wert eines Ausdrucks aus festen Angaben, ohne ihn auszuführen; alles andere ist UNKLAR."""
    if isinstance(k, ast.Constant):
        return k.value
    if isinstance(k, ast.Name):
        return werte.get(k.id, UNKLAR)
    if isinstance(k, (ast.Tuple, ast.List)):
        return [py_wert(e, werte) for e in k.elts]
    if isinstance(k, ast.JoinedStr):
        return "".join(str(py_wert(e, werte)) for e in k.values)
    if isinstance(k, ast.FormattedValue):
        return py_wert(k.value, werte) if k.conversion == -1 and not k.format_spec else UNKLAR
    if isinstance(k, ast.Dict):
        inhalt = {}
        for s, w in zip(k.keys, k.values):
            wert = py_wert(w, werte)
            inhalt.update({str(py_wert(s, werte)): wert} if s else wert if isinstance(wert, dict) else {UNKLAR: UNKLAR})
        return inhalt
    if isinstance(k, ast.BinOp) and isinstance(k.op, ast.Add):
        links, rechts = py_wert(k.left, werte), py_wert(k.right, werte)
        return links + rechts if isinstance(links, str) and isinstance(rechts, str) else UNKLAR
    if isinstance(k, ast.ListComp):
        runden = [werte]
        for g in k.generators:
            ziele = getattr(g.target, "elts", [g.target])
            namen = [n.id for n in ziele if isinstance(n, ast.Name)]
            neue = []
            for w in runden:
                liste = py_wert(g.iter, w)
                if not isinstance(liste, list) or g.ifs or len(namen) < len(ziele):
                    return UNKLAR
                neue += [{**w, **dict(zip(namen, e if isinstance(e, list) else [e]))} for e in liste]
            runden = neue
        return [py_wert(k.elt, w) for w in runden]
    return UNKLAR


def spaeter_ergaenzt(name, text):
    """Ob ein Wörterbuch nach dem Anlegen noch Werte bekommt oder in ein anderes eingeht."""
    n = re.escape(name)
    return re.search(rf"\b{n}\s*(\[[^\]]*\]\s*=[^=]|\.(update|setdefault)\(|\.\w+\s*=[^=]|\|)|(\*\*|\.\.\.){n}\b"
                     rf"|Object\.assign\(\s*{n}\b", text)


def py_manifeste(datei):
    """(Zeile, Inhalt, offen); offen heißt, dass Teile von anderswo kommen können."""
    if "icons" not in datei.text or not datei.baum:
        return
    knoten, text = list(ast.walk(datei.baum)), "\n".join(datei.zeilen)
    gesetzt = Counter(k.id for k in knoten if isinstance(k, ast.Name) and isinstance(k.ctx, ast.Store))
    gesetzt.update(k.arg for k in knoten if isinstance(k, ast.arg))
    werte, offen = {}, set()
    for k in datei.baum.body:
        ziel = k.targets[0] if isinstance(k, ast.Assign) else k.target if isinstance(k, ast.AnnAssign) and k.value else None
        if isinstance(ziel, ast.Name) and gesetzt[ziel.id] == 1 and not spaeter_ergaenzt(ziel.id, re.sub(r"\*\*", "", text)):
            werte[ziel.id] = py_wert(k.value, werte)
    for k in knoten:
        if isinstance(k, ast.BinOp) and isinstance(k.op, ast.BitOr):
            offen |= {id(k.left), id(k.right)}
        elif isinstance(k, (ast.Assign, ast.AnnAssign)):
            namen = [z.id for z in getattr(k, "targets", None) or [k.target] if isinstance(z, ast.Name)]
            if any(spaeter_ergaenzt(n, text) for n in namen if isinstance(k.value, ast.Dict)):
                offen.add(id(k.value))
    for k in knoten:
        if isinstance(k, ast.Dict):
            schluessel = {s.value for s in k.keys if isinstance(s, ast.Constant)}
            if "icons" in schluessel and schluessel & {"start_url", "short_name"}:
                yield k.lineno, py_wert(k, werte), id(k) in offen


def js_json(m):
    """Ein Baustein eines JS-Objekts als JSON."""
    teil = m[0]
    if teil[0] in "'`":
        return json.dumps(UNKLAR if teil[0] == "`" and "${" in teil else re.sub(r"\\(.)", r"\1", teil[1:-1]))
    if teil[0] in '",' or teil in ("true", "false", "null"):
        return "" if teil[0] == "," else teil
    return json.dumps(teil if m["schluessel"] else UNKLAR)


def js_manifeste(datei):
    text = "\n".join(datei.zeilen)
    for m in re.finditer(r"\bicons[\"']?\s*:", text):
        tiefe, anfang = 0, m.start()
        while anfang > 0 and tiefe < 1:
            anfang -= 1
            tiefe += {"{": 1, "}": -1}.get(text[anfang], 0)
        ende, tiefe = anfang, 0
        while ende < len(text):
            tiefe += {"{": 1, "}": -1}.get(text[ende], 0)
            ende += 1
            if tiefe == 0:
                break
        objekt = text[anfang:ende]
        if re.search(r"\b(start_url|short_name)\b", objekt):
            roh = re.sub(r"'(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\"|`[^`]*`|(?P<schluessel>[A-Za-z_$][\w$]*(?=\s*:))|[A-Za-z_$][\w$.]*"
                         r"|,(?=\s*[}\]])", js_json, objekt)
            davor = text[max(0, anfang - 300):anfang]
            name = re.search(r"\b(?:const|let|var)\s+(\w+)\s*(?::[^=;]+)?=\s*$", davor)
            offen = re.search(r"Object\.assign\([^;]*$", davor) or name and spaeter_ergaenzt(name[1], text)
            yield text.count("\n", 0, anfang) + 1, lade_json(roh), bool(offen)


def lade_json(text):
    try:
        return json.loads(text)
    except (ValueError, RecursionError):
        return None


def manifeste(dateien):
    for d in dateien:
        if "app" in d.orte:
            name = d.pfad.rsplit("/", 1)[-1]
            if d.endung == ".webmanifest" or name == "manifest.json":
                inhalt = lade_json(d.text)
                if not isinstance(inhalt, dict) or "manifest_version" not in inhalt:  # sonst Browser-Erweiterung
                    yield f"{d.pfad}:1", inhalt, False
            elif d.endung == ".py" or d.endung in JS:
                for zeile, inhalt, offen in (py_manifeste if d.endung == ".py" else js_manifeste)(d):
                    yield f"{d.pfad}:{zeile}", inhalt, offen


def pruefe_manifest(m, offen):
    """(fehlende Teile, Teile ohne feststellbaren Wert)"""
    if not isinstance(m, dict):
        return [], ["Inhalt"]
    fehlt, unklar = [], []
    for feld in ("id", "name", "short_name", "lang", "start_url", "scope", "display", "background_color", "theme_color"):
        wert = m.get(feld)
        if not isinstance(wert, str) or not wert.strip() or feld == "display" and UNKLAR not in wert and wert != "standalone":
            fehlt.append("display: standalone" if feld == "display" else feld)
        elif UNKLAR in wert:
            unklar.append(feld)
    symbole = m.get("icons")
    if json.dumps(UNKLAR)[1:-1] in json.dumps(symbole, default=str):
        unklar.append("Symbole")
    else:
        symbole = [s for s in (symbole if isinstance(symbole, list) else []) if isinstance(s, dict) and isinstance(s.get("src"), str)]
        zwecke = [(s["src"], str(s.get("purpose") or "any").split(), str(s.get("sizes")).split()) for s in symbole]
        normale = {quelle for quelle, zweck, _ in zwecke if "any" in zweck}
        fehlt += [f"Symbol {g}" for g in ("192", "512") if not any("any" in zweck and f"{g}x{g}" in groessen for _, zweck, groessen in zwecke)]
        if not any("maskable" in zweck and quelle not in normale for quelle, zweck, _ in zwecke):
            fehlt.append("eigenes maskierbares Symbol (maskierbar)")
    return ([], unklar + fehlt) if offen or UNKLAR in m else (fehlt, unklar)


def pwa_01(dateien):
    gefunden = [(ort, *pruefe_manifest(m, offen)) for ort, m, offen in manifeste(dateien)]
    luecken = [f"{ort} ohne {', '.join(fehlt)}" for ort, fehlt, _ in gefunden if fehlt] if gefunden else ["kein Manifest gefunden"]
    unklar = [f"{ort}: {', '.join(teile)} erst zur Laufzeit bekannt" for ort, _, teile in gefunden if teile]
    if not suche(dateien, r"<link\b[^>]*\brel=\\?[\"']?apple-touch-icon", "app", ganz=True):
        erwaehnt = suche(dateien, "apple-touch-icon", "app")
        (unklar if erwaehnt else luecken).append(f"apple-touch-icon nur erwähnt in {kurz(erwaehnt)}" if erwaehnt else "apple-touch-icon fehlt")
    if luecken:
        return "fehlt", "; ".join(luecken + ["weitere Werte erst zur Laufzeit bekannt"] * bool(unklar))
    if not suche(dateien, r"<link\b[^>]*\brel=\\?[\"']?manifest", "app", ganz=True):
        unklar.append(f"kein Verweis auf das Manifest {gefunden[0][0]} gefunden")
    return ("nicht prüfbar", "; ".join(unklar)) if unklar else ("erfüllt", ", ".join(ort for ort, _, _ in gefunden))


# --- Übrige Regeln -------------------------------------------------------------------------------------------------

ERWAEHNT = re.compile(r"gitleaks|trufflehog|ggshield|detect-secrets|secretlint|secret-?scan|pre-commit", re.I)
# Nur diese Formen gelten als Suchlauf, der den ganzen Stand prüft und bei einem Fund rot wird.
AKTION = re.compile(r"uses:\s*[\"']?gitleaks/gitleaks-action@[\w.-]+[\"']?$")
BEFEHL = re.compile(r"\"?([^\s\"]*/)?gitleaks\"?\s+(git|dir|detect)(\s+\.)?(\s+--(redact|no-banner|verbose|config[= ]\S+|exit-code[= ][1-9]))*$")
SONDERWEG = re.compile(r"\|\||&&|\bset \+|\bexit\b|<<|\\$|^\s*(if|for|while|until|case|function|trap|eval)\b|\{\s*$", re.M)


def einzug(z):
    return len(z) - len(z.lstrip())


def unterblock(zeilen, i):
    """Zeilen unterhalb von Zeile i, die tiefer eingerückt sind, als (Nummer, Text) ohne Leerzeilen."""
    block = []
    for nr in range(i + 1, len(zeilen)):
        if zeilen[nr].strip():
            if einzug(zeilen[nr]) <= einzug(zeilen[i]):
                break
            block.append((nr, zeilen[nr]))
    return block


def ausloeser(zeilen):
    """(Namen der Auslöser, ob jede Änderung sicher einen Lauf startet: jeder Push auf main, und kein Filter vor dem Zusammenführen)"""
    i = next((i for i, z in enumerate(zeilen) if re.match(r"[\"']?on[\"']?:", z)), None)
    if i is None:
        return set(), False
    kurzform = zeilen[i].split(":", 1)[1].strip()
    if kurzform:
        namen = set(re.findall(r"\w+", kurzform))
        return namen, bool(re.fullmatch(r"\[?[\w, ]+\]?", kurzform) and "push" in namen)
    block, namen, immer = unterblock(zeilen, i), set(), set()
    for nr, z in block:
        if einzug(z) == einzug(block[0][1]) and (m := re.match(r"\s*(?:- )?(\w+)(:?)\s*(.*)$", z)):
            namen.add(m[1])
            filter_ = "\n".join(t for _, t in unterblock(zeilen, nr))
            arten = set(re.findall(r"^\s*([\w-]+):", filter_, re.M))
            zweige = not arten or "branches" in arten and arten <= {"branches", "tags"} and "!" not in filter_ and \
                re.search(r"(^|[\s\"'\[,])(main|master|\*\*)(?=$|[\s\"'\],])", filter_)
            immer |= {m[1]} if zweige and not m[3] else set()
    return namen, "push" in immer and "pull_request" not in namen - immer


def vorbehalt(zeilen, i):
    """Warum die Nennung in Zeile i nicht sicher ein Suchlauf ist, der rot werden kann; None, wenn sie es ist."""
    auftrag = [n for n in range(i) if zeilen[n].strip() and re.match(r"\s+[\w-]+:\s*$", zeilen[n]) and any(
        zeilen[v].startswith("jobs:") for v in range(n)) and i in {nr for nr, _ in unterblock(zeilen, n)}]
    schritte = next((n for n in auftrag if zeilen[n].strip() == "steps:"), None)
    if schritte is None:
        return "nur erwähnt"
    drin = unterblock(zeilen, schritte)
    anfaenge = [nr for nr, z in drin if einzug(z) == einzug(drin[0][1]) and z.lstrip().startswith("- ")]
    von = max((a for a in anfaenge if a <= i), default=i)
    bis = min((a for a in anfaenge if a > i), default=drin[-1][0] + 1)
    schritt = [re.sub(r"^(\s*)- ", r"\1  ", z) for z in zeilen[von:bis]]
    kopf = [z for nr, z in unterblock(zeilen, auftrag[0]) if nr < schritte or nr > drin[-1][0]] + \
        [z for z in schritt if einzug(z) == einzug(schritt[0])]
    if any(re.match(r"\s*(if|needs|continue-on-error|shell|working-directory|defaults)\s*:", z) for z in kopf) or \
            any(z.startswith("defaults:") for z in zeilen):
        return "läuft nur unter einer Bedingung oder kann nicht rot werden"
    zeile = schritt[i - von].strip()
    if AKTION.match(zeile) or zeile.startswith("run:") and BEFEHL.match(zeile[4:].strip()):
        return None
    start = next((n for n, z in enumerate(schritt) if re.match(r"\s*run:\s*\|[-+]?\s*$", z)), len(schritt))
    davor = "\n".join(schritt[start + 1:i - von])
    sicher = start < i - von and BEFEHL.match(zeile) and not SONDERWEG.search(davor.replace("\\\n", " ") if not davor.endswith("\\") else davor)
    return None if sicher and not davor.count('"') % 2 and not davor.count("'") % 2 else "nicht als sicherer Suchlauf erkannt"


def pwa_14(dateien):
    """Erfüllt nur, wenn ein bekannter Suchlauf bei jeder Änderung ohne Bedingung startet und rot werden kann."""
    offen, nie = [], []
    for d in (d for d in dateien if "ci" in d.orte):
        namen, immer = ausloeser(d.zeilen)
        for i in (i for i, z in enumerate(d.zeilen) if ERWAEHNT.search(z)):
            grund = vorbehalt(d.zeilen, i)
            if immer and not grund:
                return "erfüllt", f"{d.pfad}:{i + 1}"
            if namen and namen <= {"schedule", "workflow_dispatch"}:
                nie.append(f"{d.pfad}:{i + 1} läuft nicht bei Änderungen")
            else:
                offen.append((bool(grund), f"{d.pfad}:{i + 1} {grund or 'läuft nicht sicher bei jeder Änderung'}"))
    if offen:
        return "nicht prüfbar", min(offen, key=lambda o: o[0])[1]
    return "fehlt", nie[0] if nie else "keine Suche nach Geheimnissen in der CI"


def pruefe_kennung(kennung, dateien):
    if kennung in ("PWA-01", "PWA-14"):
        return {"PWA-01": pwa_01, "PWA-14": pwa_14}[kennung](dateien)
    if kennung not in REGELN:
        return "nicht prüfbar", "keine Regel im Skript, Skript-Kopie erneuern"
    teile = [(name, suche(dateien, muster, ort)) for name, muster, ort in REGELN[kennung]]
    luecken = [name for name, stellen in teile if not stellen]
    if kennung in VERSTOESSE:
        name, muster, ort = VERSTOESSE[kennung]
        if stellen := suche(dateien, muster, ort, ganz=True):
            luecken.insert(0, f"{name} in {kurz(stellen)}")
    if luecken:
        da = [f"{name} {kurz(stellen)}" for name, stellen in teile if stellen]
        return "fehlt", "; ".join(luecken) + (f" | vorhanden: {'; '.join(da)}" if da else "")
    return "nicht prüfbar", "; ".join(f"{name}: {kurz(stellen)}" for name, stellen in teile)


# --- Standard, Einstellungen, Hinweise -----------------------------------------------------------------------------

def pruefe_sicher(kennung, dateien, unlesbar):
    try:
        ergebnis, detail = pruefe_kennung(kennung, dateien)
    except Exception as f:  # eine Regel darf den Lauf nie abbrechen
        return "nicht prüfbar", f"Regel abgebrochen ({type(f).__name__}), bitte in henemm-infra melden"
    if unlesbar and ergebnis != "nicht prüfbar":
        return "nicht prüfbar", f"nicht alles lesbar, ohne das wäre es „{ergebnis}“: {detail}"
    return ergebnis, detail


def lies_standard(pfad):
    """[(Kennung, Stufe, Merkmal oder None)], Fassung und Vorbild-Verweise; Kann-Punkte stehen nicht in Tabellen."""
    text = als_text(lies_bytes(pfad) or b"")
    anforderungen, verweise, stufe, merkmal = [], [], None, None
    for z in text.splitlines():
        if z.startswith("## "):
            stufe = next((s for s in ("Muss", "Soll") if z.startswith(f"## {s}")), None)
            treffer = re.search(r"Merkmal `([\w-]+)`", z)
            merkmal = treffer and treffer[1]
        elif stufe and (m := re.match(r"\| (PWA-\d+) \|(?: `([\w-]+)` \|)?", z)):
            anforderungen.append((m[1], stufe, m[2] or merkmal))
            verweise += [(m[1], *v.groups()) for v in re.finditer(r"`([\w-]+):([^`#\s]+)(?:#([^`]+))?`", z)]
    fassung = re.search(r"Fassung (\d+)", text)
    return anforderungen, int(fassung[1]) if fassung else 0, verweise


def lies_ausnahmen(eintraege, bekannt):
    gueltig, fehler = {}, []
    for e in eintraege if isinstance(eintraege, list) else [eintraege]:
        if not isinstance(e, dict):
            fehler.append(f"Ausnahme {str(e)[:40]!r} ist kein Eintrag mit {', '.join(PFLICHT)}")
            continue
        leer = [f for f in PFLICHT if not isinstance(e.get(f), str) or not e[f].strip()]
        kennung = " ".join(str(e.get("kennung") or "").split())
        if leer:
            fehler.append(f"Ausnahme {kennung or 'ohne Kennung'} nicht angewendet: {', '.join(leer)} fehlt")
        elif kennung not in bekannt:
            fehler.append(f"Ausnahme {kennung} nicht angewendet: Kennung unbekannt")
        else:
            gueltig[kennung] = " ".join(f"{e['grund']} (seit {e['seit']}, {e['beleg']})".split())
    return gueltig, fehler


def lies_einstellungen(pfad, name, anforderungen, fassung):
    """(Merkmale oder None, Ausnahmen, Hinweise, Fehler)"""
    roh = lies_bytes(pfad)
    inhalt = lade_json(als_text(roh)) if roh else None
    if not isinstance(inhalt, dict):
        return None, {}, [f"{name} {'fehlt' if roh is None else 'ist unlesbar'}: Merkmale und Ausnahmen unbekannt"], []
    hinweise, merkmale = [], inhalt.get("merkmale")
    if not isinstance(merkmale, list) or not all(isinstance(m, str) for m in merkmale):
        merkmale = None
        hinweise.append(f"{name} nennt keine gültige Liste der Merkmale")
    bekannt = {m for _, _, m in anforderungen if m}
    hinweise += [f"{name}: Merkmal {m!r} ist unbekannt (bekannt: {', '.join(sorted(bekannt))})" for m in merkmale or [] if m not in bekannt]
    eigene = inhalt.get("fassung")
    if type(eigene) is not int or eigene < fassung:
        hinweise.append(f"{name}: Fassung {eigene} ist älter als Fassung {fassung} des Standards")
    ausnahmen, fehler = lies_ausnahmen(inhalt.get("ausnahmen", []), {k for k, _, _ in anforderungen})
    return merkmale, ausnahmen, hinweise, fehler


def tote_verweise(verweise, klone):
    for kennung, repo, pfad, name in verweise:
        datei = klone / repo / pfad
        roh = lies_bytes(datei)
        grund = "Datei fehlt" if roh is None else "Datei unlesbar" if roh is False else None
        if not grund and name and not re.search(rf"(?<!\w){re.escape(name)}(?!\w)", als_text(roh)):
            grund = "Name fehlt"
        if grund:
            yield f"Vorbild {repo}:{pfad}{'#' + name if name else ''} ({kennung}) zeigt ins Leere: {grund}"


def lies_aufruf():
    p = argparse.ArgumentParser(description="Prüft einen Projektordner gegen den PWA-Standard.")
    p.add_argument("projekt", type=Path)
    p.add_argument("--streng", action="store_true", help="Exit 1 bei Muss-Lücken oder ungültigen Ausnahmen")
    p.add_argument("--einstellungen", type=Path, metavar="DATEI", help=f"statt {EINSTELLUNGEN} des Projekts")
    p.add_argument("--verweise", type=Path, metavar="ORDNER", help="Vorbild-Verweise gegen Repo-Klone in ORDNER prüfen")
    a = p.parse_args()
    for ordner in filter(None, (a.projekt, a.verweise)):
        if not ordner.is_dir():
            p.error(f"Ordner fehlt: {ordner}")
    if a.einstellungen and not a.einstellungen.is_file():
        p.error(f"Datei fehlt: {a.einstellungen}")
    a.standard = next((q for q in (HIER / "pwa-standard.md", HIER.parent / "claude-global" / "pwa-standard.md") if q.is_file()), None)
    if not a.standard:
        p.error("pwa-standard.md liegt nicht neben dem Skript")
    a.inhalt = lies_standard(a.standard)
    if not a.inhalt[0]:
        p.error(f"{a.standard} ist unlesbar oder nennt keine Kennungen")
    return a


def hinweise_zur_kopie(kopie, standard):
    roh = lies_bytes(kopie)
    if roh is None:
        return [f"{KOPIE} fehlt: Kopie des Standards ablegen"]
    if roh is False:
        return [f"{KOPIE} ist unlesbar"]
    return [] if roh == lies_bytes(standard) else [f"{KOPIE} weicht vom Standard ab: Kopie erneuern"]


def bericht(a):
    """(Zeilen, ob `--streng` anschlägt)"""
    ordner = a.projekt.resolve()
    anforderungen, fassung, verweise = a.inhalt
    merkmale, ausnahmen, hinweise, fehler = lies_einstellungen(
        a.einstellungen or ordner / EINSTELLUNGEN, a.einstellungen or EINSTELLUNGEN, anforderungen, fassung)
    hinweise += hinweise_zur_kopie(ordner / KOPIE, a.standard)
    hinweise += tote_verweise(verweise, a.verweise) if a.verweise else []
    dateien, ausgelassen, unlesbar = lies_projekt(ordner)
    fehler += [f"{pfad} unlesbar, Ergebnis unvollständig" for pfad in unlesbar]

    zeilen, stand, muss_luecke = [f"Prüfung von {ordner.name} gegen den PWA-Standard, Fassung {fassung}", ""], [], False
    for kennung, stufe, merkmal in anforderungen:
        if kennung in ausnahmen:
            ergebnis, detail = "Ausnahme", ausnahmen[kennung]
        elif merkmal and merkmale is None:
            ergebnis, detail = "nicht prüfbar", f"gilt nur mit Merkmal {merkmal}, Merkmale unbekannt"
        elif merkmal and merkmal not in merkmale:
            ergebnis, detail = "gilt nicht", f"ohne Merkmal {merkmal}"
        else:
            ergebnis, detail = pruefe_sicher(kennung, dateien, unlesbar)
        muss_luecke |= stufe == "Muss" and ergebnis == "fehlt"
        stand.append(ergebnis)
        zeilen.append(f"{kennung}  {ergebnis:<13}  {detail}{' (Soll)' if stufe == 'Soll' else ''}")
    zeilen += ["", ", ".join(f"{stand.count(e)} {e}" for e in ("erfüllt", "fehlt", "nicht prüfbar", "Ausnahme", "gilt nicht"))]
    zeilen += [f"Nicht gelesen: {', '.join(ausgelassen)}"] if ausgelassen else []
    zeilen += [f"Hinweis: {h}" for h in hinweise] + [f"Fehler: {f}" for f in fehler]
    return zeilen, muss_luecke or bool(fehler)


def main():
    warnings.simplefilter("ignore")  # fremder Code darf veraltete Schreibweisen enthalten
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    a = lies_aufruf()
    zeilen, schlecht = bericht(a)
    print("\n".join(zeilen))
    return int(a.streng and schlecht)


if __name__ == "__main__":
    sys.exit(main())
