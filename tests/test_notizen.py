"""Änderungsnotizen (#238): Notizen im Textkatalog und je App-Stand eine Notiz. Muster als Kopie von Paula (#24).
Alle Stände in den Prüffällen sind erfunden."""
import json
import re
from pathlib import Path

from belege import dienst, texte_de

NOTIZEN_STAND = Path(__file__).parent / "notizen_stand.json"
_NOTIZ = re.compile(r"notiz\.(\d+)\.(.+)$")


def notizen_pruefen(texte):
    """Prüft die Notizen `notiz.<n>.satz` und `notiz.<n>.punkt.<k>` eines Katalogs. Gibt die Meldungen zurück; leer
    heißt: in Ordnung."""
    notizen = {}
    meldungen = []
    for schluessel, wert in texte.items():
        m = _NOTIZ.match(schluessel)
        if not m:
            continue
        n, rest = int(m.group(1)), m.group(2)
        eintrag = notizen.setdefault(n, {"satz": None, "punkte": []})
        punkt = re.fullmatch(r"punkt\.(\d+)", rest)
        if rest == "satz":
            eintrag["satz"] = wert
        elif punkt:
            eintrag["punkte"].append(int(punkt.group(1)))
        else:
            meldungen.append(f"Unbekannter Schlüssel {schluessel}: erlaubt sind notiz.{n}.satz und notiz.{n}.punkt.<k>.")
    if sorted(notizen) != list(range(1, len(notizen) + 1)):
        meldungen.append(f"Die Notiznummern sind nicht lückenlos ab 1: {sorted(notizen)}.")
    for n, eintrag in sorted(notizen.items()):
        if not isinstance(eintrag["satz"], str) or not eintrag["satz"].strip():
            meldungen.append(f"Notiz {n} hat keinen Satz (notiz.{n}.satz).")
        if sorted(eintrag["punkte"]) != list(range(1, len(eintrag["punkte"]) + 1)):
            meldungen.append(f"Die Punkte von Notiz {n} sind nicht lückenlos ab 1: {sorted(eintrag['punkte'])}.")
    return meldungen


def hoechste_notiz(texte=None):
    """Die höchste Notiznummer im Textkatalog; ohne Notiz 0."""
    texte = texte_de.TEXTE if texte is None else texte
    return max((int(m.group(1)) for m in (re.match(r"notiz\.(\d+)\.satz$", s) for s in texte) if m), default=0)


def notizen_stand_pruefen(eintraege, stand, hoechste):
    """Prüft `tests/notizen_stand.json` („Stand der App“ -> „höchste Notiznummer“, in der Reihenfolge der
    Auslieferungen) gegen den Stand der App und die höchste Notiznummer im Katalog. Gibt die Meldungen zurück; jede
    nennt, welche Notiz zu schreiben und welcher Stand mit welcher Nummer einzutragen ist. Leer heißt: in Ordnung."""
    staende, nummern = list(eintraege), list(eintraege.values())
    if not staende or staende[-1] != stand:
        # Die App hat sich geändert. Ist die Notiz dazu schon geschrieben, fehlt nur der Eintrag.
        n = max(hoechste, (nummern[-1] if nummern and stand not in staende else 0) + 1)
        return [f"Die App hat einen neuen Stand ohne Notiz: Schreibe die Notiz {n} in den Textkatalog src/belege/texte_de.py "
                f"(notiz.{n}.satz und bei Bedarf notiz.{n}.punkt.1, einfache Sprache) und trage in tests/notizen_stand.json als "
                f"letzten Eintrag \"{stand}\": {n} ein. Ist der bisher letzte Eintrag noch nicht ausgeliefert, "
                f"ersetze ihn stattdessen durch \"{stand}\": {max(hoechste, 1)}."]
    meldungen = []
    if any(not isinstance(n, int) or isinstance(n, bool) or n < 1 for n in nummern) or any(b <= a for a, b in zip(nummern, nummern[1:])):
        meldungen.append(f"Die Notiznummern in tests/notizen_stand.json steigen nicht streng ({nummern}): Jede Auslieferung "
                         f"braucht eine eigene Notiz. Richtig ist als letzter Eintrag \"{stand}\": {hoechste}.")
    if nummern[-1] != hoechste:
        meldungen.append(f"Der Stand \"{stand}\" steht bei Notiz {nummern[-1]}, die höchste Notiz im Katalog ist {hoechste}: "
                         f"Schreibe die fehlende Notiz oder trage in tests/notizen_stand.json \"{stand}\": {hoechste} ein.")
    return meldungen


def test_ac1_notizen_im_katalog_sind_lueckenlos():
    # AC-1: GIVEN der Textkatalog / WHEN die Notizen geprüft werden / THEN sind die Nummern lückenlos ab 1, jede Notiz
    # hat einen nicht leeren Satz, ihre Punkte sind lückenlos ab 1, und es gibt keinen anderen Schlüssel unter notiz.<n>.
    assert notizen_pruefen(texte_de.TEXTE) == []
    assert hoechste_notiz() >= 1
    assert texte_de.TEXTE["notiz.1.satz"] == "Bei einer neuen Version siehst du jetzt, was neu ist."
    assert [texte_de.TEXTE.get(f"notiz.1.punkt.{k}") for k in (1, 2, 3, 4)] == [
        "Vor dem Aktualisieren steht hier ein Satz dazu; „Mehr erfahren“ zeigt die Einzelheiten.",
        "Nach dem Aktualisieren zeigt BuHa einmal, was seit deinem letzten Besuch neu ist.",
        "Jede Version hat einen Namen aus zwei Wörtern; du findest ihn oben rechts unter „Konto“.",  # #266
        None]


def test_ac1_sichtbare_texte_der_karte_stehen_im_katalog():
    # Lösung 7 / Sichtbare Texte: die neuen Wortlaute wörtlich im Katalog.
    assert {k: texte_de.TEXTE.get(k) for k in (
        "notiz.mehr", "notiz.weniger", "notiz.standard", "notiz.mehrere", "notiz.weitere", "notiz.aktualisiert",
        "notiz.jetzt", "notiz.ok")} == {
        "notiz.mehr": "Mehr erfahren", "notiz.weniger": "Weniger",
        "notiz.standard": "Kleine Fehlerbehebungen und Verbesserungen.",
        "notiz.mehrere": "{n} Aktualisierungen auf einmal:", "notiz.weitere": "und {n} weitere.",
        "notiz.aktualisiert": "Aktualisiert", "notiz.jetzt": "Du benutzt jetzt die Version „{wort}“.", "notiz.ok": "OK"}


def test_ac1_pruefung_meldet_luecken_und_fremde_schluessel():
    # AC-1: Die Prüfung selbst, mit erfundenen Katalogen.
    gut = {"notiz.1.satz": "Eins.", "notiz.2.satz": "Zwei.", "notiz.2.punkt.1": "a", "notiz.2.punkt.2": "b",
           "notiz.mehr": "Mehr erfahren"}
    assert notizen_pruefen(gut) == []
    assert len(notizen_pruefen({"notiz.2.satz": "Zwei."})) == 1  # Nummern nicht ab 1
    assert len(notizen_pruefen({"notiz.1.satz": "Eins.", "notiz.3.satz": "Drei."})) == 1  # Lücke
    assert len(notizen_pruefen({"notiz.1.satz": " "})) == 1  # leerer Satz
    assert len(notizen_pruefen({"notiz.1.punkt.1": "a"})) == 1  # Notiz ohne Satz
    assert len(notizen_pruefen({"notiz.1.satz": "Eins.", "notiz.1.punkt.2": "b"})) == 1  # Punkte nicht ab 1
    assert len(notizen_pruefen({"notiz.1.satz": "Eins.", "notiz.1.titel": "x"})) == 1  # fremder Schlüssel
    assert hoechste_notiz(gut) == 2 and hoechste_notiz({}) == 0


def test_jede_app_version_hat_eine_notiz():
    # AC-2: GIVEN tests/notizen_stand.json / WHEN der Stand geprüft wird / THEN ist der letzte Schlüssel der Stand
    # der App, die Nummern steigen streng, und die letzte Nummer ist die höchste Notiznummer im Katalog. Wer die App
    # ändert (Dateien in src/belege/web/ oder die App-Texte), bekommt hier gesagt, was einzutragen ist.
    eintraege = json.loads(NOTIZEN_STAND.read_text(encoding="utf-8")) if NOTIZEN_STAND.exists() else {}
    assert isinstance(eintraege, dict)
    meldungen = notizen_stand_pruefen(eintraege, dienst.STAND_DER_APP, hoechste_notiz())
    assert not meldungen, "\n".join(meldungen)
    assert hoechste_notiz() >= 1


def test_stand_pruefung_meldet_fehlende_notiz():
    # AC-2: Die Prüfung meldet für einen fehlenden Stand, eine nicht steigende Nummer und eine Nummer ungleich der
    # höchsten je eine Meldung, die „Notiz“ und den einzutragenden Stand nennt. Die Stände hier sind erfunden.
    assert notizen_stand_pruefen({"aaaa1111": 1}, "aaaa1111", 1) == []
    assert notizen_stand_pruefen({"aaaa1111": 1, "bbbb2222": 2}, "bbbb2222", 2) == []
    assert notizen_stand_pruefen({"aaaa1111": 1, "bbbb2222": 3}, "bbbb2222", 3) == []  # eine Auslieferung mit zwei Notizen

    def eine(eintraege, stand, hoechste, eintrag):
        meldungen = notizen_stand_pruefen(eintraege, stand, hoechste)
        assert len(meldungen) == 1 and "Notiz" in meldungen[0] and eintrag in meldungen[0], meldungen
        assert "tests/notizen_stand.json" in meldungen[0]

    # Der Stand fehlt: Die App wurde geändert, die Notiz ist noch nicht geschrieben oder nur noch nicht eingetragen.
    eine({"aaaa1111": 1}, "bbbb2222", 1, '"bbbb2222": 2')
    eine({"aaaa1111": 1}, "bbbb2222", 2, '"bbbb2222": 2')
    eine({}, "aaaa1111", 0, '"aaaa1111": 1')
    eine({}, "aaaa1111", 1, '"aaaa1111": 1')
    # Der Stand steht da, aber nicht als letzter Eintrag.
    eine({"bbbb2222": 2, "aaaa1111": 1}, "bbbb2222", 2, '"bbbb2222": 2')
    # Die Nummern steigen nicht streng: dieselbe Notiz für zwei Auslieferungen.
    eine({"aaaa1111": 2, "bbbb2222": 2}, "bbbb2222", 2, '"bbbb2222": 2')
    eine({"aaaa1111": 0, "bbbb2222": 1}, "bbbb2222", 1, '"bbbb2222": 1')
    # Die letzte Nummer ist nicht die höchste Notiz im Katalog.
    eine({"aaaa1111": 1, "bbbb2222": 2}, "bbbb2222", 3, '"bbbb2222": 3')
    eine({"aaaa1111": 1, "bbbb2222": 3}, "bbbb2222", 2, '"bbbb2222": 2')


def test_266_ac10_neue_notiz_zum_konto_menue_und_ihr_stand():
    # #266 AC-10: GIVEN der Textkatalog nach der Änderung / WHEN die Notiz-Prüfungen aus #238 laufen / THEN sind die
    # Notizen lückenlos, die neue Notiz hat Satz und zwei Punkte, notiz.1.punkt.3 nennt „Konto“, und
    # tests/notizen_stand.json endet mit dem neuen Stand und der neuen Nummer.
    texte = texte_de.TEXTE
    assert notizen_pruefen(texte) == []
    assert "„Konto“" in texte["notiz.1.punkt.3"]
    neu = [int(m.group(1)) for s, w in texte.items()
           if (m := re.fullmatch(r"notiz\.(\d+)\.satz", s)) and w == "Oben rechts gibt es jetzt das Konto-Menü."]
    assert len(neu) == 1, neu
    n = neu[0]
    assert n == 4 and hoechste_notiz() >= 5  # #237 K5: Notiz 4 bleibt; spätere Notizen (#254: 6, #318: 7, #316: 8, #326: 9, #317: 10, #286: 11) kommen dazu
    assert [texte.get(f"notiz.{n}.punkt.{k}") for k in (1, 2, 3)] == [
        "Dort stehen der Name deiner Version, „Was ist neu“ und „Abmelden“.",
        "„Was ist neu“ zeigt die Neuerungen aller Versionen, die neueste zuerst.",
        None]
    eintraege = json.loads(NOTIZEN_STAND.read_text(encoding="utf-8"))
    staende = list(eintraege.items())
    assert n in eintraege.values()  # #237 K5: der Eintrag der Notiz 4 ist vorhanden
    assert len(staende) >= 2 and staende[-1] == (dienst.STAND_DER_APP, hoechste_notiz())
    assert staende[-2][1] < hoechste_notiz()


NEUE_TEXTE_316 = {
    "konto.installieren": "Als App installieren",
    "installieren.titel.rechner": "BuHa als App installieren",
    "installieren.mac": "In Safari oben im Menü „Ablage“ auf „Zum Dock hinzufügen“ klicken.",
    "installieren.sonst": "Im Menü des Browsers gibt es dafür „App installieren“ oder „Zum Startbildschirm hinzufügen“.",
    "notiz.8.satz": "Die Hilfe zum Installieren findest du jetzt jederzeit im Konto-Menü.",
    "notiz.8.punkt.1": "„Als App installieren“ zeigt, wie BuHa auf den Startbildschirm oder ins Dock kommt, auch am Rechner.",
}


def test_316_ac10_neue_wortlaute_im_katalog_notiz_8_und_ihr_stand():
    # #316 AC-10: GIVEN der Textkatalog nach der Änderung / WHEN die Notiz-Prüfungen laufen / THEN sind alle neuen
    # Wortlaute im Katalog (keiner in app.js oder installieren.js), Notiz 8 hat Satz und einen Punkt, und
    # tests/notizen_stand.json endet mit dem neuen Stand und der höchsten Notiz.
    texte = texte_de.TEXTE
    assert {k: texte.get(k) for k in NEUE_TEXTE_316} == NEUE_TEXTE_316
    assert notizen_pruefen(texte) == []
    assert texte.get("notiz.8.punkt.2") is None
    assert hoechste_notiz() >= 8  # spätere Notizen dürfen dazukommen
    for datei in ("app.js", "installieren.js"):
        quelle = (dienst.WEB / datei).read_text(encoding="utf-8")
        for wort in list(NEUE_TEXTE_316.values()) + ["Als App installieren", "Zum Dock hinzufügen", "im Konto-Menü"]:
            assert wort not in quelle, (datei, wort)
    eintraege = json.loads(NOTIZEN_STAND.read_text(encoding="utf-8"))
    staende = list(eintraege.items())
    assert 8 in eintraege.values()
    assert staende[-1] == (dienst.STAND_DER_APP, hoechste_notiz())
    assert len(staende) >= 2 and staende[-2][1] < staende[-1][1]
