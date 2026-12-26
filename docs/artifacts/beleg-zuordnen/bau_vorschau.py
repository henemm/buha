"""Erzeugt die Vorschau #167 (Heute, Entwurf A, Alternative B, Umkehrung A). Alle Daten erfunden."""
import pathlib, sys

ZIEL = pathlib.Path(sys.argv[1])

MAIL = '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="5" width="18" height="14" rx="2.5"/><path d="M4 7l8 6 8-6"/></svg>'
GELD = '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="6" width="18" height="12" rx="2.5"/><circle cx="12" cy="12" r="2.5"/></svg>'
ORDNER = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 7.5a2 2 0 012-2h4l2 2h8a2 2 0 012 2V17a2 2 0 01-2 2H5a2 2 0 01-2-2z"/></svg>'
CLIP = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M20 11.5l-8 8a5 5 0 01-7-7l8.5-8.5a3.3 3.3 0 014.7 4.7L9.7 17a1.7 1.7 0 01-2.4-2.4L15 7"/></svg>'
SUCHE = '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.5 15.5L20 20"/></svg>'
ICON_AUFG = '<svg viewBox="0 0 24 24"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>'
ICON_BEL = '<svg viewBox="0 0 24 24"><path d="M6 3h12v18l-2-1.6-2 1.6-2-1.6-2 1.6-2-1.6-2 1.6z"/></svg>'
ICON_UEB = '<svg viewBox="0 0 24 24"><path d="M4 13l8 7 8-7M12 4v16"/></svg>'
MARK = ('<svg class="mark" viewBox="0 0 56 56"><rect x="4" y="4" width="48" height="48" rx="14" fill="var(--accent)"/>'
        '<path d="M17 13h22v31l-3.7-3.2-3.6 3.2-3.7-3.2-3.7 3.2-3.6-3.2L17 44z" fill="var(--on-accent)"/>'
        '<path d="M22.5 27l4.2 4.2 7.3-8" fill="none" stroke="var(--accent)" stroke-width="3.4" stroke-linecap="round" stroke-linejoin="round"/></svg>')

ZUSATZ = """
.vz{margin:10px 0 0}
.vz .zeile{min-height:64px;cursor:default}
.vz .txt b{display:flex;flex-wrap:wrap;gap:2px 8px;align-items:baseline;white-space:normal}
.vz .txt>span{white-space:normal}
.vz .quelle{font-size:.75rem;font-weight:600;color:var(--muted)}
.vz .gruende{display:flex;gap:6px;margin-top:3px;flex-wrap:wrap}
.vz .gruende i{font-style:normal;font-size:.75rem;font-weight:600;color:var(--accent);background:color-mix(in srgb,var(--accent) 10%,transparent);border-radius:99px;padding:1px 8px}
.vz .rechts{display:flex;flex-direction:row;align-items:center;gap:12px;flex:none}
.vz .rechts .wert{display:flex;flex-direction:column;align-items:flex-end;gap:2px;font-variant-numeric:tabular-nums}
.vz .rechts .wert b{font-weight:700}
.vz .rechts .wert time{color:var(--muted);font-size:.8125rem}
.vz .ansehen{color:var(--accent);font-weight:600;font-size:.875rem;text-decoration:none;padding:0 4px}
.vz .btn{min-height:38px;padding:6px 14px}
.kasten .einl2{margin:0 0 4px;color:var(--muted);font-size:.875rem}
.kasten .suche{margin-top:12px}
.reiter{display:flex;gap:4px;padding:4px;background:var(--col);border-radius:12px;margin:10px 0 12px}
.reiter b,.reiter span{flex:1;text-align:center;padding:7px 10px;border-radius:9px;font-size:.875rem;font-weight:600;color:var(--muted)}
.reiter b{background:var(--surface);color:var(--ink);box-shadow:var(--shadow)}
.vz.wahl .zeile .kreis{width:20px;height:20px;border-radius:50%;border:2px solid var(--line);flex:none}
.vz.wahl .zeile.an{box-shadow:inset 3px 0 0 var(--accent);background:color-mix(in srgb,var(--accent) 6%,var(--surface))}
.vz.wahl .zeile.an .kreis{border:6px solid var(--accent)}
.kasten .knoepfe .btn.primaer{justify-content:center}
.kasten.zuordnen{border:1.5px solid color-mix(in srgb,var(--accent) 35%,transparent)}
.ablage.klein{padding:14px;flex-direction:row;gap:12px;justify-content:flex-start;text-align:left;min-height:0}
"""


def kopf(gruen, titel="Aufgaben"):
    css = '<link rel="stylesheet" href="../../../src/belege/web/app.css">'
    if gruen:
        css += '<link rel="stylesheet" href="glas-gemeinsam.css"><link rel="stylesheet" href="glas-entwurf-a.css">'
    nav = (f'<nav><a href="#" aria-current="page">{ICON_AUFG}Aufgaben<span class="zahl">6</span></a>'
           f'<a href="#">{ICON_BEL}Belege</a><a href="#">{ICON_UEB}Übergabe</a></nav>')
    if not gruen:
        nav = '<nav><a href="#" aria-current="page">Aufgaben<span class="zahl">6</span></a><a href="#">Belege</a><a href="#">Übergabe</a></nav>'
    knoepfe = '<button class="tk" type="button">Tastenkürzel</button><button class="abmelden" type="button">Abmelden</button>'
    return (f'<!doctype html><html lang="de"><head><meta charset="utf-8"><title>#167 Vorschau</title>{css}<style>{ZUSATZ}</style></head>'
            f'<body class="mit-leiste zeige-anhaenge"><div class="page"><header class="top">{MARK}<span class="name">BuHa</span>'
            f'<h1>{titel}</h1>{nav}{knoepfe}</header><main><section class="belege">')


def zeile(sym, titel, unter, rechts, gewaehlt=False, geld=False):
    k = ' gewaehlt' if gewaehlt else ''
    s = ' geld' if geld else ''
    return (f'<button class="zeile{k}" type="button"><span class="sym{s}">{sym}</span><span class="txt"><b>{titel}</b>'
            f'<span>{unter}</span></span><span class="rechts">{rechts}</span></button>')


def liste(zahlung_gewaehlt=True):
    an = [("Beispiel Software AG", "Ihre Rechnung Nr. BS-48213", "22.12."),
          ("rechnung@muster-hosting.example", "Ihre Rechnung für Dezember", "19.12."),
          ("Muster Druckerei", "Angebot Visitenkarten", "15.12.")]
    z = [("Muster Hosting GmbH", "MH-2026-1207 Server Dezember", "18.12.", "−119,00 €"),
         ("Beispiel Telefon GmbH", "Kundennr. 55 1029 Dezember", "12.12.", "−39,90 €"),
         ("Erfundene Kanzlei", "Honorar November", "05.12.", "−595,00 €")]
    h = '<div class="liste"><p class="einl">Diese Anhänge hat das Programm nicht sicher als Beleg erkannt. Entscheide, ob sie ins Archiv kommen.</p>'
    h += '<div class="monat"><b>Offene Anhänge</b><span>3</span></div><div class="gruppe">'
    for i, (a, b, d) in enumerate(an):
        h += zeile(MAIL, a, b, f'<time>{d}</time>', gewaehlt=(not zahlung_gewaehlt and i == 1))
    h += '</div><div class="zkopf"><b>Zahlungen ohne Beleg</b><span>3</span></div><div class="gruppe">'
    for i, (a, b, d, w) in enumerate(z):
        h += zeile(GELD, a, b, f'<time>{d}</time><span class="betrag">{w}</span>', gewaehlt=(zahlung_gewaehlt and i == 0), geld=True)
    return h + '</div></div>'


def zahlung_kopf():
    return ('<div class="detail"><button class="zurueck" type="button">Zurück</button><p class="dkopf">Zahlung ohne Beleg</p>'
            '<h2 class="gross">−119,00 €</h2><p class="dsub">Muster Hosting GmbH · 18.12.2026</p>'
            '<dl class="angaben"><div><dt>Empfänger</dt><dd>Muster Hosting GmbH</dd></div>'
            '<div><dt>Verwendungszweck</dt><dd>MH-2026-1207 Server Dezember</dd></div><div><dt>Bezahlt am</dt><dd>18.12.2026</dd></div></dl>')


def nachreichen(klein=False):
    if klein:
        return ('<div class="kasten nachreichen"><h3>Beleg nachreichen</h3><div class="ablage klein"><b>Datei hierher ziehen</b>'
                '<span>PDF, Foto oder E-Rechnung</span><button class="btn quiet" type="button">Datei auswählen</button></div></div>')
    return ('<div class="kasten nachreichen"><h3>Beleg nachreichen</h3><div class="ablage">'
            '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 15V4M7.5 8.5L12 4l4.5 4.5"/><path d="M4 14v4.5A1.5 1.5 0 005.5 20h13a1.5 1.5 0 001.5-1.5V14"/></svg>'
            '<b>Datei hierher ziehen</b><span>PDF, Foto oder E-Rechnung</span><button class="btn" type="button">Datei auswählen</button></div>'
            '<p class="hinweis">Der Beleg kommt unverändert ins Archiv und gehört dann zu dieser Zahlung.</p></div>')


KEIN = ('<div class="kasten"><h3>Kein Beleg nötig?</h3><div class="wahl"><label><input type="radio" name="g"><span>Bankgebühr</span></label>'
        '<label><input type="radio" name="g"><span>Umbuchung zwischen eigenen Konten</span></label>'
        '<label><input type="radio" name="g"><span>Zahlung ans Finanzamt</span></label><label><input type="radio" name="g"><span>Anderer Grund</span></label></div>'
        '<div class="knoepfe"><button class="btn primaer" type="button" disabled>Kein Beleg nötig</button></div></div>')

VORSCHLAEGE = [
    (MAIL, "Offener Anhang", "rechnung@muster-hosting.example", "Ihre Rechnung für Dezember · rechnung-mh-1207.pdf", "", "19.12.", ["Absender passt", "1 Tag später"]),
    (ORDNER, "Im Archiv", "Muster Hosting GmbH", "Rechnung MH-2026-1207", "119,00 €", "17.12.", ["Betrag gleich", "Nummer im Zweck"]),
    (CLIP, "Mail ohne Anhang", "Muster Hosting GmbH", "Zahlungsbestätigung Dezember", "119,00 €", "18.12.", ["Betrag gleich"]),
]


def vorschlag_zeile(v, knopf=True, an=False):
    sym, quelle, wer, was, betrag, datum, gruende = v
    g = ''.join(f'<i>{x}</i>' for x in gruende)
    wert = f'<span class="wert">{f"<b>{betrag}</b>" if betrag else ""}<time>{datum}</time></span>'
    rechts = wert + '<a class="ansehen" href="#">Ansehen</a>'
    if knopf:
        rechts += '<button class="btn" type="button">Zuordnen</button>'
    vorne = '' if knopf else '<span class="kreis"></span>'
    return (f'<div class="zeile{" an" if an else ""}">{vorne}<span class="sym">{sym}</span><span class="txt"><b>{wer}<span class="quelle">{quelle}</span></b>'
            f'<span>{was}</span><span class="gruende">{g}</span></span><span class="rechts">{rechts}</span></div>')


def heute():
    return kopf(False) + liste() + zahlung_kopf() + nachreichen() + KEIN + '</div></section></main></div></body></html>'


def entwurf_a():
    k = ('<div class="kasten zuordnen"><h3>Passt einer dieser Belege?</h3><p class="einl2">Vorschläge nach Betrag, Datum und Absender.</p>'
         '<div class="gruppe vz">' + ''.join(vorschlag_zeile(v) for v in VORSCHLAEGE) + '</div>'
         f'<label class="suche">{SUCHE}<input placeholder="Andere Anhänge, Mails und Belege durchsuchen"></label>'
         '<p class="hinweis">Ein offener Anhang oder eine Mail kommt beim Zuordnen unverändert ins Archiv.</p></div>')
    return kopf(True) + liste() + zahlung_kopf() + k + nachreichen(klein=True) + KEIN + '</div></section></main></div></body></html>'


def alternative_b():
    k = ('<div class="kasten nachreichen"><h3>Beleg zuordnen</h3><div class="reiter"><b>Vorhandenen wählen</b><span>Datei hochladen</span></div>'
         '<div class="gruppe vz wahl">' + ''.join(vorschlag_zeile(v, knopf=False, an=(i == 0)) for i, v in enumerate(VORSCHLAEGE)) + '</div>'
         f'<label class="suche">{SUCHE}<input placeholder="Andere Anhänge, Mails und Belege durchsuchen"></label>'
         '<div class="knoepfe"><button class="btn primaer" type="button">Beleg zuordnen</button></div>'
         '<p class="hinweis">Gewählt: rechnung-mh-1207.pdf. Zugeordnete Belege bleiben für immer im Archiv.</p></div>')
    return kopf(True) + liste() + zahlung_kopf() + k + KEIN + '</div></section></main></div></body></html>'


def umkehrung_a():
    z = [(GELD, "Zahlung", "Muster Hosting GmbH", "MH-2026-1207 Server Dezember", "−119,00 €", "18.12.", ["Absender passt", "1 Tag vorher"]),
         (GELD, "Zahlung", "Muster Hosting GmbH", "MH-2026-1107 Server November", "−119,00 €", "18.11.", ["Absender passt"])]
    k = ('<div class="kasten zuordnen"><h3>Gehört zu einer Zahlung?</h3><p class="einl2">Zahlungen ohne Beleg, die zu diesem Anhang passen.</p>'
         '<div class="gruppe vz">' + ''.join(vorschlag_zeile(v) for v in z) + '</div>'
         '<p class="hinweis">Beim Zuordnen kommt der Anhang unverändert ins Archiv und gehört dann zur Zahlung.</p></div>')
    d = ('<div class="detail"><button class="zurueck" type="button">Zurück</button><p class="dkopf">Offener Anhang</p>'
         '<h2>rechnung@muster-hosting.example</h2><p class="dsub">Ihre Rechnung für Dezember</p>'
         '<a class="btn quiet primaer" href="#">Anhang ansehen</a>'
         '<dl class="angaben"><div><dt>Eingegangen</dt><dd>19.12.2026</dd></div><div><dt>Datei</dt><dd>rechnung-mh-1207.pdf</dd></div></dl>'
         + k + '<div class="knoepfe"><button class="btn" type="button">Ohne Zahlung archivieren</button><button class="btn quiet" type="button">Weglassen</button></div></div>')
    return kopf(True) + liste(zahlung_gewaehlt=False) + d + '</section></main></div></body></html>'


for name, f in [("heute", heute), ("entwurf-a", entwurf_a), ("alternative-b", alternative_b), ("entwurf-a-umkehrung", umkehrung_a)]:
    (ZIEL / f"{name}.html").write_text(f(), encoding="utf-8")
print("ok")
