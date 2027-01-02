"""Befehlszeile: belege <befehl> …"""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import functools
import json
import os
import sqlite3
import sys
import time
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

from . import abruf
from . import archiv as archiv_mod
from . import auslesen, config, erkennung, formate, kontierung, manifest, pflichtangaben, relevanz, vorlage
from . import bewegungen, buchungen, kurse, linkreparatur, mailfassung, ohne_buchung, recherche, selbstablage, texte_de, zuordnung
from .bestandsspeicher import Bestandsspeicher
from .eingang import gmail, imap, kern, linkabruf, nachsuche, ordner
from .eingang import finom
from .formate import erkenne
from .pruefung import pruefe


def _kurz(e: manifest.Eintrag) -> str:
    fmt = e.format
    if e.erkennung.get("profil"):
        fmt += f" ({e.erkennung['profil']})"
    return f"{e.sha256[:12]}  {fmt:<26} {e.dateiname}"


def _bekannt(k: config.Konfiguration) -> erkennung.Bekannt | None:
    """Der DATEV-Bestand für die Erkennung, mit gemerkten Texten (#502); ohne `[erkennung] bestand` None."""
    return erkennung.lies_bestand(k.bestand, k.regeln, Bestandsspeicher(k.zustand_pfad, k.regeln).text) if k.bestand else None


def cmd_gmail(args, k: config.Konfiguration) -> int:
    if args.rueckwirkend and (args.seit is not None or not k.zuordnung_ab):
        print("Fehler: " + ("--rueckwirkend und --seit gehen nicht zusammen" if args.seit is not None else
                            "--rueckwirkend braucht ein Startdatum, in config.toml fehlt [zuordnung] ab")
              + ". Nichts geändert.", file=sys.stderr)
        return 2
    archiv = archiv_mod.oeffne(k)
    service = gmail.verbinde(k.gmail_credentials, k.gmail_token, browser=not args.ohne_browser)
    zustand, vorher = kern.lade_stand(k.zustand_pfad)
    seit = date.fromisoformat(args.seit) if args.seit else gmail.startdatum(zustand)
    if args.rueckwirkend:  # Vortag als Puffer: Gmail rechnet `after:` ab Mitternacht US-Pazifikzeit (#153)
        seit = date.fromisoformat(k.zuordnung_ab) - timedelta(days=1)
    bestand = _bekannt(k)
    lauf_beginn = kern.jetzt_utc()
    print(f"Suche: {gmail.suche_mit_zeitraum(k.gmail_suche, seit)}")
    if k.gmail_suche_mail:
        print(f"Suche nach Mails ohne Anhang: {gmail.suche_mit_zeitraum(k.gmail_suche_mail, seit)}")
    b = gmail.importiere(
        service,
        archiv,
        suche=k.gmail_suche,
        seit=seit,
        endungen=k.endungen,
        min_bildgroesse_kb=k.min_bildgroesse_kb,
        index_pfad=k.index_pfad,
        trocken=args.trocken,
        regeln=k.regeln,
        bestand=bestand,
        weglassen=vorlage.mit_stand(zustand, vorlage.WEGLASSEN),
        suche_mail=k.gmail_suche_mail,
        relevanz=_stufe(k) if k.relevanz_aktiv and not args.trocken and not args.haeufig else None,
        geprueft={h for h, a in vorlage.liste(zustand).items() if a.get("relevanz_geprueft")},
        linkabruf=linkabruf.lade,
        schutz=lambda: kern.archivierschutz(k.zustand_pfad),
    )
    vorlage.aktualisiere(zustand, b, archiv, k.regeln)
    _zeige_bericht(b, zustand, args.trocken, args.haeufig)
    if not args.trocken and gmail.schliesst_an(zustand, seit):
        zustand["gmail_letzter_lauf"] = lauf_beginn
    kern.fuehre_zusammen(k.zustand_pfad, vorher, zustand, k.index_pfad)
    return 0


def cmd_link_nachladen(args, k: config.Konfiguration) -> int:
    """#278: Rechnungen hinter den Links schon archivierter Mails nachladen und der Zahlung der Mail zuordnen."""
    try:
        ergebnisse = linkreparatur.nachladen(
            archiv_mod.oeffne(k), k.index_pfad, zuordnung.Speicher(k.zustand_pfad.parent / "bewegungen.sqlite"),
            linkabruf.lade, k.regeln, kern.jetzt_utc(), trocken=args.trocken,
            schutz=lambda: kern.archivierschutz(k.zustand_pfad))
    except Exception as ex:  # Archiv- oder Datenbankfehler: was schon geschrieben ist, bleibt (nur ergänzt)
        print(f"Fehler beim Nachladen: {ex}", file=sys.stderr)
        return 1
    if args.trocken:
        print("Probelauf: nichts archiviert, nichts zugeordnet.")
    if args.still:  # #438: im täglichen Lauf nicht jeden Tag dieselben abgelaufenen oder weggelassenen Links melden
        ergebnisse = [(n, e) for n, e in ergebnisse if not e.startswith(("nicht ladbar", "in BuHa weggelassen"))]
    for name, ergebnis in ergebnisse:
        print(f"{name}: {ergebnis}")
    for ergebnis, n in Counter(e for _, e in ergebnisse).most_common():
        print(f"{n}× {ergebnis}")
    return 0


def _zeige_bericht(b: gmail.Bericht, zustand: dict, trocken: bool, kurz: bool = False) -> None:
    print(f"{b.mails} Mails, {len(b.neu)} neu archiviert, {len(b.doppelt)} schon vorhanden")
    if b.relevanz:
        print(_relevanz_bericht(b.relevanz.values()))
    for e in b.neu:
        print("  neu   " + _kurz(e))
    if kurz:  # #504: Offenes und Übersprungenes meldet der tägliche Lauf
        return
    if trocken:
        print(f"Probelauf: {len(b.vorgesehen)} Anhänge würden archiviert:")
        for f in b.vorgesehen:
            print(f"  - {kern.sha256(f.daten)[:vorlage.KURZ]}  {f.empfangen[:10]}  {f.dateiname}"
                  f"  von: {f.info['von']}  aus: {f.info['betreff']}")
    _zeige_offene(zustand, ausser={kern.sha256(f.daten) for f in b.vorgesehen})
    if b.uebersprungen:
        print(f"{len(b.uebersprungen)} Anhänge übersprungen:")
        for betreff, name, grund in b.uebersprungen:
            print(f"  - {name}  [{grund}]  aus: {betreff}")
    if b.ohne_anhang:
        print(f"{len(b.ohne_anhang)} Mails ohne passenden Anhang – Beleg ggf. im Portal holen:")
        for tag, von, betreff in b.ohne_anhang:
            print(f"  - {tag}  {von}  {betreff}")


def cmd_imap(args, k: config.Konfiguration) -> int:
    """#255: Belege aus dem Firmenpostfach (IMAP, nur lesend) mit denselben Regeln wie `gmail`; `--trocken` ändert nichts."""
    if k.imap is None:
        print("Firmenpostfach nicht eingerichtet ([imap] fehlt in config.toml). Nichts geändert.")
        return 0
    zustand, vorher = kern.lade_stand(k.zustand_pfad)
    seit = date.fromisoformat(args.seit) if args.seit else gmail.startdatum(zustand, schluessel=imap.STEMPEL)
    lauf_beginn = kern.jetzt_utc()
    try:
        conn = imap.verbinde(k.imap)
    except imap.Fehler as ex:
        print(f"Fehler: {ex}. Nichts geändert.", file=sys.stderr)
        return 1
    try:
        archiv = archiv_mod.oeffne(k)
        b = imap.importiere(
            conn, archiv, ordner=k.imap.ordner, seit=seit, endungen=k.endungen, min_bildgroesse_kb=k.min_bildgroesse_kb,
            index_pfad=k.index_pfad, regeln=k.regeln, stichwoerter=k.imap.stichwoerter, trocken=args.trocken,
            bestand=_bekannt(k),
            weglassen=vorlage.mit_stand(zustand, vorlage.WEGLASSEN),
            relevanz=_stufe(k) if k.relevanz_aktiv and not args.trocken and not args.haeufig else None,
            geprueft={h for h, a in vorlage.liste(zustand).items() if a.get("relevanz_geprueft")},
            linkabruf=linkabruf.lade,  # #277
            schutz=lambda: kern.archivierschutz(k.zustand_pfad))
    except imap.LESEFEHLER as ex:  # nur die Art des Fehlers, nie Inhalte
        print(f"Fehler beim Lesen des Firmenpostfachs: {ex if isinstance(ex, imap.Fehler) else type(ex).__name__}. "
              "Kein neuer Stand gespeichert.", file=sys.stderr)
        return 1
    finally:
        imap.schliesse(conn)
    if not args.trocken:
        vorlage.aktualisiere(zustand, b, archiv, k.regeln)
    _zeige_bericht(b, zustand, args.trocken, args.haeufig)
    if b.fehlende_ordner:  # #514: Gelesenes gilt, aber kein Erfolg: das Suchfenster bleibt stehen, bis der Ordner da ist
        print(f"Fehler: Ordner {', '.join(b.fehlende_ordner)} im Firmenpostfach nicht gefunden; die übrigen sind gelesen.",
              file=sys.stderr)
    rc = 1 if b.fehlende_ordner else 0
    if args.trocken:
        return rc
    if rc == 0 and gmail.schliesst_an(zustand, seit, schluessel=imap.STEMPEL):
        zustand[imap.STEMPEL] = lauf_beginn
    kern.fuehre_zusammen(k.zustand_pfad, vorher, zustand, k.index_pfad)
    return rc


def cmd_nachsuchen(args, k: config.Konfiguration) -> int:
    """#159: je offener Zahlung bei den bisherigen Absendern ihrer Gegenpartei suchen; Gmail und bewegungen.sqlite nur
    lesend, Protokoll nur Zahlen (nie Absender, Betreff, Beträge oder Gegenparteien)."""
    if not k.zuordnung_ab:
        print("Ohne [zuordnung] ab in config.toml gibt es keine offenen Zahlungen; nichts durchsucht.")
        return 0
    (zustand, vorher), db = kern.lade_stand(k.zustand_pfad), k.zustand_pfad.parent / "bewegungen.sqlite"
    heute = date.fromisoformat(kern.jetzt_utc()[:10])
    offene = zuordnung.lies_offene_zahlungen(db, k.zuordnung_ab, heute.isoformat())
    bekannt = nachsuche.mit_quelle(offene, nachsuche.wirksame_quellen(db, manifest.lese_index(k.index_pfad)))  # #158
    # #350: anderer oder fehlender Erkennungsstand: offene Zahlungen einmal ganz neu durchsuchen
    neu_stand = zustand.get(nachsuche.ZUSTAND_ERKENNUNG) != nachsuche.ERKENNUNG
    durchsucht = {} if neu_stand else zustand.get(nachsuche.ZUSTAND, {})
    plan = nachsuche.plane(bekannt, durchsucht, heute)
    try:
        berichte = _durchsuche(args, k, zustand, plan, db) if plan else []
    except Exception as ex:  # nur die Art: Fehlertexte von Gmail enthalten die Suche samt Absender
        print(f"Nachsuche gescheitert ({type(ex).__name__}); Zustand nicht gespeichert", file=sys.stderr)
        return 1
    neu, unklar = {e.sha256 for b in berichte for e in b.neu}, {kern.sha256(f.daten) for b in berichte for f, _ in b.unklar}
    print(f"{len(offene)} offene Zahlungen, {len(bekannt)} mit bekannter Quelle, {len(plan)} durchsucht, "
          f"{sum(b.mails for b in berichte)} Mails, {len(neu)} neu archiviert, {len(unklar)} offen vorgemerkt")
    if args.trocken:
        print(f"Probelauf: {len({kern.sha256(f.daten) for b in berichte for f in b.vorgesehen})} Anhänge würden archiviert")
        return 0
    zustand[nachsuche.ZUSTAND] = nachsuche.vermerke(durchsucht, offene, plan)
    zustand[nachsuche.ZUSTAND_ERKENNUNG] = nachsuche.ERKENNUNG
    kern.fuehre_zusammen(k.zustand_pfad, vorher, zustand, k.index_pfad)
    return 0


def _durchsuche(args, k: config.Konfiguration, zustand: dict, plan: list, db: Path) -> list[gmail.Bericht]:
    """Je geplanter Zahlung ein Lauf wie `belege gmail` mit fertiger Suche; ohne Probelauf in die Merkliste übernommen.
    #350: mit der Prüfung auf Bestätigungen genannter Belegquellen; ohne Kursdatei gilt nur der Vergleich in Euro."""
    archiv = archiv_mod.oeffne(k)
    service = gmail.verbinde(k.gmail_credentials, k.gmail_token, browser=not args.ohne_browser)
    bestand = _bekannt(k)
    weglassen, berichte = vorlage.mit_stand(zustand, vorlage.WEGLASSEN), []
    genannt, tabelle = nachsuche.genannte(db), kurse.lies(k.zustand_pfad.parent / kurse.DATEI)
    for t, adressen in plan:
        suche, bekannt = nachsuche.suche(adressen, t), bestand or erkennung.Bekannt()
        b = gmail.importiere(service, archiv, suche=f"{suche} has:attachment", seit=None, endungen=k.endungen,
                             min_bildgroesse_kb=k.min_bildgroesse_kb, index_pfad=k.index_pfad, trocken=args.trocken,
                             regeln=k.regeln, bestand=bekannt, weglassen=weglassen,
                             suche_mail=f"{suche} -has:attachment" if k.gmail_suche_mail else "",
                             linkabruf=linkabruf.lade, schutz=lambda: kern.archivierschutz(k.zustand_pfad),
                             bestaetigung=nachsuche.bestaetigung(t, genannt, tabelle, k.regeln, bekannt))
        if not args.trocken:
            vorlage.aktualisiere(zustand, b, archiv)
        berichte.append(b)
    return berichte


def cmd_finom(args, k: config.Konfiguration) -> int:
    """Kontobewegungen von Finom holen und speichern; 4: Zugang fehlt oder abgelaufen, 5: zu viele Anfragen,
    1: anderer Fehler."""
    daten, (zustand, vorher), lauf_beginn = k.zustand_pfad.parent, kern.lade_stand(k.zustand_pfad), kern.jetzt_utc()
    try:
        liste = asyncio.run(finom.hole_bewegungen(daten / "finom.json", finom.startzeit(zustand)))
        with kern.schreibsperre(k.zustand_pfad, kern.LAUF_WARTEN):
            neu, aktualisiert = bewegungen.Speicher(daten / "bewegungen.sqlite").speichere(liste, lauf_beginn)
    except finom.ZugangFehler:
        print("Finom-Zugang fehlt oder ist abgelaufen. Neu verbinden: "
              f"{os.environ.get('BUHA_BASIS', '')}/api/finom/verbinden", file=sys.stderr)
        return 4
    except finom.ZuOft as ex:
        print(f"Finom nimmt gerade keine Anfragen an: {ex}", file=sys.stderr)
        return abruf.ZU_OFT
    except Exception as ex:  # nur der eigene Fehlertext, sonst die Art (nie Kopfzeilen oder Schlüssel)
        print(f"Finom-Abruf gescheitert: {ex if isinstance(ex, finom.AntwortFehler) else type(ex).__name__}", file=sys.stderr)
        return 1
    zustand["finom_letzter_lauf"] = lauf_beginn
    kern.fuehre_zusammen(k.zustand_pfad, vorher, zustand, k.index_pfad)
    print(f"{len(liste)} Bewegungen geholt, {neu} neu, {aktualisiert} aktualisiert")
    return 0


def cmd_abruf(args, k: config.Konfiguration) -> int:
    """#504: Bank und Postfächer häufig abrufen, nur Neues zuordnen und kontieren; Claude nur für neu dazugekommene unklare Anhänge (#508)."""
    still = argparse.Namespace(seit=None, rueckwirkend=False, trocken=False, ohne_browser=True, haeufig=True)
    befehle = {"finom": cmd_finom, "imap": cmd_imap, "gmail": cmd_gmail, "zuordnen": cmd_zuordnen, "kontieren": cmd_kontieren}
    def pruefe(nur: set[str], bis: float) -> int:
        return cmd_relevanz(argparse.Namespace(messen=False, ohne_browser=True, nur=nur, bis=bis), k)
    return abruf.lauf(k, {"relevanz": pruefe,
                          **{name: functools.partial(befehl, still, k) for name, befehl in befehle.items()}})


def cmd_zuordnen(args, k: config.Konfiguration) -> int:
    """Zahlungen und Belege nach festen Regeln zuordnen (#19); Archiv, Index und transaktion nur lesen; 1: Archiv liefert nicht.
    #399: in der Merkliste nur die Angaben offener, in BuHa gegebener Dateien neu. #503: Archiv und DATEV-Bestand werden ohne
    Sperre gelesen; was inzwischen dazukommt, nimmt der nächste Lauf."""
    zustand, vorher = kern.lade_stand(k.zustand_pfad)  # #399: gegebene Dateien neu auslesen, für die Vorschläge in BuHa
    if vorlage.lies_hochgeladene_neu(zustand, vorlage.hochgeladen_ordner(k.zustand_pfad), k.regeln):
        kern.fuehre_zusammen(k.zustand_pfad, vorher, zustand, k.index_pfad)
    speicher = zuordnung.Speicher(k.zustand_pfad.parent / "bewegungen.sqlite")
    with kern.schreibsperre(k.zustand_pfad, kern.LAUF_WARTEN):
        speicher.ersetzungen_nachtragen(kern.jetzt_utc())  # #492: Ersetztes aus der Zeit vor der Marke
    zwischen = speicher.lese()[2]
    eintraege, neu, arch = manifest.lese_index(k.index_pfad), {}, None
    try:
        for e in eintraege:
            if e.sha256 not in zwischen and e.sha256 not in neu:
                arch = arch or archiv_mod.oeffne(k)
                daten = arch.lese(archiv_mod.dokument_schluessel(e.sha256))
                neu[e.sha256] = auslesen.lies(daten, e.dateiname, k.regeln)
    except Exception as ex:  # nur die Art, nie Dateinamen
        print(f"Archiv liefert ein Dokument nicht ({type(ex).__name__}); nichts gespeichert", file=sys.stderr)
        return 1
    angaben = {**zwischen, **neu}
    alle = [(s, angaben[s]) for s in dict.fromkeys(e.sha256 for e in eintraege)]
    try:  # #156: Belege im DATEV-Bestand decken die danach noch offenen Zahlungen; nichts davon kommt ins Archiv
        bestand = zuordnung.lies_bestand(k.bestand, k.regeln, Bestandsspeicher(k.zustand_pfad, k.regeln).angaben) if k.bestand else None
    except OSError as ex:  # nur die Art, nie Pfade
        print(f"Bestandsordner nicht lesbar ({type(ex).__name__}, [erkennung] bestand); nichts gespeichert", file=sys.stderr)
        return 1
    with kern.schreibsperre(k.zustand_pfad, kern.LAUF_WARTEN):
        _ordne_zu(k, speicher, alle, neu, bestand)
    return 0


def _ordne_zu(k: config.Konfiguration, speicher: zuordnung.Speicher, alle: list, neu: dict, bestand: list | None) -> None:
    """#503, in der Schreibsperre: Paare, Ablehnungen und Marken frisch lesen, rechnen und speichern; BuHa entscheidet solange nichts."""
    transaktionen, alte, _ = speicher.lese()
    markiert, gesperrt = zuordnung.lies_kein_beleg(speicher.pfad), speicher.gesperrt()  # #375
    gesperrt = zuordnung.ganze_rechnung(gesperrt, alle)  # samt markierten: deren Sperre gilt auch für ihre Doppel
    belege = [(s, a) for s, a in alle if s not in markiert]
    eigen = speicher.nur_eigenbeleg()  # #383: für die Regeln offen, die neue Rechnung ersetzt den Eigenbeleg
    vergeben = {x for p in alte for x in p} - eigen
    paare = zuordnung.ordne_zu(transaktionen, belege, vergeben, speicher.bestaetigte(), gesperrt)
    vergeben |= {x for p in paare for x in p[:2]}
    sammel = zuordnung.ordne_sammel_zu(transaktionen, belege, vergeben, gesperrt)  # #140
    vergeben |= {x for p in sammel for x in p[:2]}
    paare += sammel + zuordnung.ordne_teil_zu(transaktionen, belege, vergeben, speicher.teilbetraege(), gesperrt)
    jetzt = kern.jetzt_utc()
    speicher.speichere(neu, paare, jetzt)
    # #499: was erst BuHas Übergabe zu DATEV brachte, war dort nicht vorher gebucht
    uebergeben = ohne_buchung.shas(k.zustand_pfad.parent / "uebergaben.sqlite", "uebergabe_beleg")
    speicher.merke_bestand({s for s, _ in bestand or []} - uebergeben)
    geprueft = zuordnung.zahlungen(transaktionen)
    zugeordnet = {f for f, _ in alte} | {p[0] for p in paare}
    ersetzt = sum(f in eigen and f in {p[0] for p in paare} for f, _ in alte)  # #383: diese Eigenbelege gelten nicht mehr
    gedeckt, datev = [], set()
    if bestand is not None:
        frei = vergeben | eigen | {x for p in paare for x in p[:2]} | speicher.datev_vergeben()  # #383: nicht durch DATEV
        gesperrt = zuordnung.ganze_rechnung(gesperrt, [*alle, *bestand])
        bestand = [(s, a) for s, a in bestand if s not in markiert]
        gedeckt = zuordnung.ordne_datev_zu(transaktionen, belege, bestand, frei, speicher.bestaetigte(), gesperrt)
        speicher.decke(gedeckt, jetzt)
        datev = {t["finom_id"] for t in geprueft} & {f for f, _ in speicher.gedeckte()} - zugeordnet
    offen = sum(t["finom_id"] not in zugeordnet | datev for t in geprueft)
    print(f"{len(geprueft)} Zahlungen geprüft, {len(paare)} neu zugeordnet, {len(alte) - ersetzt + len(paare)} insgesamt zugeordnet, "
          f"{offen} offen")
    if bestand is not None:
        print(f"{len(datev)} bei DATEV gedeckt ({len(gedeckt)} neu)")


def _stufe(k: config.Konfiguration) -> relevanz.Stufe:
    return relevanz.Stufe(modell=k.relevanz_modell, zeitgrenze=k.relevanz_zeitgrenze)


def _relevanz_bericht(urteile, fehlt: int = 0) -> str:
    """#163: nur Zählungen, nie Absender, Dateinamen oder Inhalte."""
    u = list(urteile)
    weg = sum(x.gelesen and x.urteil == relevanz.SICHER_IRRELEVANT for x in u)
    fehler = sum(not x.gelesen for x in u)
    return (f"Relevanzprüfung: {len(u)} vorgelegt, {weg} automatisch weggelassen, {len(u) - weg - fehler} bleiben offen, "
            f"{fehler} ohne Antwort (nächster Lauf fragt erneut), {fehlt} im Postfach nicht mehr gefunden")


def cmd_relevanz(args, k: config.Konfiguration) -> int:
    """#163: Offene Anhänge ohne Marke einmal nachbeurteilen (höchstens `max_je_lauf`); `--messen` ändert nichts.
    #359: ebenso einmal offene ohne `kurzfassung_am` (auch in BuHa gegebene), nur für die Kurzfassung."""
    if args.messen:
        return _relevanz_messen(args, k)
    if not k.relevanz_aktiv:
        print("Relevanzprüfung abgeschaltet ([relevanz] aktiv = false). Nichts geändert.")
        return 0
    zustand, vorher = kern.lade_stand(k.zustand_pfad)
    offen = [(h, a) for h, a in vorlage.mit_stand(zustand, vorlage.OFFEN).items()  # #359: auch ohne Kurzfassung
             if (not a.get("relevanz_geprueft") or not a.get("kurzfassung_am")) and (args.nur is None or h in args.nur)]
    ordner = vorlage.hochgeladen_ordner(k.zustand_pfad)
    urteile, fehlt = [], 0
    if offen:
        service, stufe = gmail.verbinde(k.gmail_credentials, k.gmail_token, browser=not args.ohne_browser), _stufe(k)
        postfach = imap.Bedarf(k.imap)  # #255: Firmenpostfach erst beim ersten `imap:`-Eintrag verbinden
        try:
            for h, a in offen:
                if len(urteile) >= k.relevanz_max_je_lauf or (args.bis is not None and time.monotonic() >= args.bis):
                    break
                fund = vorlage.hole_datei(a, h, service, ordner, postfach)
                if fund is None:  # nicht mehr im Postfach: bleibt offen ohne Marke
                    fehlt += 1
                    continue
                urteile.append(stufe.beurteile(fund, a["grund"]))
                vorlage.uebernimm(a, urteile[-1])
        except imap.IMAPFEHLER as ex:
            return _imap_fehler(ex)
        finally:
            postfach.schliesse()
            kern.fuehre_zusammen(k.zustand_pfad, vorher, zustand, k.index_pfad)
    print(_relevanz_bericht(urteile, fehlt))
    return 0


def cmd_recherche(args, k: config.Konfiguration) -> int:
    """#173: Belegrecherche durch Claude für offene Ausgaben; Funde nur in der Tabelle recherche, Bericht nur Zahlen.
    #175: `--messen` misst an bestätigten Paaren, unabhängig vom Schalter, und ändert nichts."""
    if args.ablehnungen:  # #179: nur lesend, ohne Gmail, unabhängig vom Schalter `aktiv`
        for stufe, (ab, vor) in recherche.zaehle(k.zustand_pfad.parent / "bewegungen.sqlite", args.seit).items():
            print(f"{stufe}: {ab} von {vor} abgelehnt")
        return 0
    if args.messen:
        service = gmail.verbinde(k.gmail_credentials, k.gmail_token, browser=not args.ohne_browser)
        text = "\n".join(recherche.bericht(recherche.messen(k, service, anzahl=args.anzahl)))
        print(text)
        if args.ablage:
            ziel = Path(args.ablage).expanduser()
            ziel.mkdir(parents=True, exist_ok=True)
            (ziel / f"recherche-messung-{date.today().isoformat()}.txt").write_text(text + "\n", encoding="utf-8")
        return 0
    if not k.recherche_aktiv:
        print("Recherche abgeschaltet ([recherche] aktiv = false). Nichts geändert.")
        return 0
    service = gmail.verbinde(k.gmail_credentials, k.gmail_token, browser=not args.ohne_browser)
    b = recherche.lauf(k, service, heute=date.today())
    print(f"Recherche: {b.funde} Funde, {b.nicht_gefunden} nicht gefunden, {b.fehler} Fehler (nächster Lauf fragt erneut), "
          f"{b.unveraendert} unverändert")
    if k.recherche_selbst_ablegen:  # #180, ADR-0046: sichere Funde selbst ablegen, Bericht nur Zahlen
        a = selbstablage.lege_selbst_ab(k, service, heute=date.today())
        print(f"Selbst abgelegt: {a.abgelegt} abgelegt, {a.gedeckt} gedeckt (DATEV), {a.fehler} Fehler")
    return 0


MESS_GRUND = "von den Regeln nicht sicher erkannt"


def _relevanz_messen(args, k: config.Konfiguration) -> int:
    """#163, AC-13: (a) archivierte Belege aus dem Postfach, (b) vom Menschen weggelassene Anhänge; nur Zählungen."""
    zustand, n = kern.lade_zustand(k.zustand_pfad), k.relevanz_max_je_lauf
    # #260: auch Belege aus dem Firmenpostfach; dort enthalten Ordnernamen „/“, der Teil steht nach dem letzten
    archiviert = [(e.sha256, e.quell_id.rsplit("/", 1)[0], MESS_GRUND, (e.empfangen_am or "")[:10]) for e in manifest.lese_index(k.index_pfad)
                  if e.quelle in ("gmail", "imap") and e.quell_id][-n:]
    weggelassen = [(h, a["mail_id"], a["grund"], a["datum"]) for h, a in vorlage.mit_stand(zustand, vorlage.WEGLASSEN).items()
                   if not a.get("automatisch") and a.get("teil_id") != vorlage.HOCHGELADEN][-n:]  # #253: keine Mail
    service, stufe = gmail.verbinde(k.gmail_credentials, k.gmail_token, browser=not args.ohne_browser), _stufe(k)
    postfach = imap.Bedarf(k.imap)
    try:
        for name, gruppe in (("a (archivierte Belege, bekannt relevant)", archiviert),
                             ("b (vom Menschen weggelassen, bekannt irrelevant)", weggelassen)):
            urteile, fehlt = [], 0
            for h, mail_id, grund, datum in gruppe:
                fund = imap.hole_vorgemerkt(service, postfach, mail_id, h, datum)
                if fund is None:
                    fehlt += 1
                    continue
                urteile.append(stufe.beurteile(fund, grund))
            weg = sum(u.urteil == relevanz.SICHER_IRRELEVANT for u in urteile)
            print(f"Gruppe {name}: {len(urteile)} vorgelegt · Regel: {len(urteile)} offen · Modell: {weg} weggelassen, "
                  f"{len(urteile) - weg} offen (davon {sum(not u.gelesen for u in urteile)} ohne Antwort) · "
                  f"{fehlt} im Postfach nicht mehr gefunden")
    except imap.IMAPFEHLER as ex:
        return _imap_fehler(ex)
    finally:
        postfach.schliesse()
    print("Zielwert: Gruppe a weggelassen = 0. Nichts geändert.")
    return 0


def _zeige_offene(zustand: dict, ausser: set[str] = frozenset()) -> None:
    offen = {h: a for h, a in vorlage.mit_stand(zustand, vorlage.OFFEN).items() if h not in ausser}
    if not offen:
        return
    print(f"{len(offen)} Anhänge offen, nicht archiviert – mit `belege entscheiden` festlegen:")
    for h, a in sorted(offen.items(), key=lambda x: x[1]["datum"]):
        print("  - " + vorlage.zeile(h, a))


def cmd_entscheiden(args, k) -> int:
    zustand = kern.lade_zustand(k.zustand_pfad)
    try:
        weglassen = [vorlage.finde(zustand, p) for p in args.weglassen]
        nehmen = [vorlage.finde(zustand, p) for p in args.nimm]
        if set(weglassen) & set(nehmen):
            raise ValueError("Derselbe Anhang steht bei --nimm und --weglassen")
    except ValueError as ex:
        print(f"Fehler: {ex}. Nichts geändert.", file=sys.stderr)
        return 2
    for h in weglassen:
        vorlage.lasse_weg(zustand, h)
        print("  weggelassen  " + vorlage.zeile(h, vorlage.liste(zustand)[h]))
    kern.speichere_zustand(k.zustand_pfad, zustand)
    rc = _nimm_vorgemerkte(args, k, zustand, nehmen) if nehmen else 0
    _zeige_offene(zustand)
    return rc


def _nimm_vorgemerkte(args, k, zustand: dict, nehmen: list[str]) -> int:
    archiv = archiv_mod.oeffne(k)
    service = gmail.verbinde(k.gmail_credentials, k.gmail_token, browser=not args.ohne_browser)
    postfach, rc = imap.Bedarf(k.imap), 0  # #260: Firmenpostfach erst beim ersten `imap:`-Eintrag verbinden
    try:
        for h in dict.fromkeys(nehmen):
            eintrag = vorlage.liste(zustand)[h]
            try:
                b = vorlage.archiviere(zustand, h, service, archiv, k.index_pfad, postfach,
                                        linkabruf.lade, k.regeln,
                                        vorlage.hochgeladen_ordner(k.zustand_pfad))  # #249, #253
            except vorlage.LinkFehler as ex:  # nichts archiviert, der Eintrag bleibt offen
                print("  " + texte_de.TEXTE["link.fehler"].format(grund=ex.grund) + " " + vorlage.zeile(h, eintrag),
                      file=sys.stderr)
                rc = 1
                continue
            if b is None:
                print("  im Postfach nicht mehr gefunden: " + vorlage.zeile(h, eintrag), file=sys.stderr)
                rc = 1
                continue
            print(("  neu   " if b.neu else "  alt   ") + _kurz((b.neu or b.doppelt)[0]))
            kern.speichere_zustand(k.zustand_pfad, zustand)
    except imap.IMAPFEHLER as ex:  # schon Archiviertes bleibt archiviert, der Rest offen
        return _imap_fehler(ex)
    finally:
        postfach.schliesse()
    return rc


def _imap_fehler(ex: Exception) -> int:
    """Eine Zeile auf stderr, nur die Art des Fehlers, nie Passwort oder Mailinhalte; Exit 1."""
    print(f"Fehler beim Lesen des Firmenpostfachs: {ex if isinstance(ex, imap.Fehler) else type(ex).__name__}",
          file=sys.stderr)
    return 1


def _dateien(args, k, quelle: str, dateien: list[Path]) -> int:
    archiv = archiv_mod.oeffne(k)
    ergebnisse, uebersprungen = ordner.importiere_dateien(
        archiv,
        dateien,
        endungen=k.endungen,
        min_bildgroesse_kb=k.min_bildgroesse_kb,
        index_pfad=k.index_pfad,
        quelle=quelle,
        trocken=args.trocken,
    )
    neu = [e for e in ergebnisse if e.neu]
    print(f"{len(dateien)} Dateien, {len(neu)} neu archiviert, {len(ergebnisse) - len(neu)} schon vorhanden")
    for erg in ergebnisse:
        print(("  neu   " if erg.neu else "  alt   ") + _kurz(erg.eintrag))
    for pfad, grund in uebersprungen:
        print(f"  übersprungen: {pfad}  [{grund}]")
    return 0


def cmd_ordner(args, k) -> int:
    pfad = Path(args.pfad)
    if not pfad.is_dir():
        print(f"{pfad} ist kein Ordner", file=sys.stderr)
        return 2
    return _dateien(args, k, "ordner", ordner.dateien_im_ordner(pfad))


def cmd_datei(args, k) -> int:
    return _dateien(args, k, "datei", [Path(p) for p in args.pfade])


def cmd_format(args, k) -> int:
    rc = 0
    for p in args.pfade:
        e = erkenne(Path(p).read_bytes(), Path(p).name)
        print(f"{p}:")
        print(json.dumps(e.als_dict(), ensure_ascii=False, indent=2))
        if e.format in ("zugferd", "e-rechnung-xml") and not e.gilt_als_e_rechnung:
            print("  ⚠ Profil erfüllt nicht die EN 16931 – keine E-Rechnung im Sinne des UStG")
            rc = 1
    return rc


def cmd_auslesen(args, k) -> int:
    regeln = config.lade(args.config).regeln if Path(args.config).is_file() else erkennung.Regeln()
    rc = 0
    for p in args.pfade:
        pfad = Path(p)
        if not pfad.is_file():
            print(f"Fehler: {p} fehlt", file=sys.stderr)
            rc = 1
            continue
        a = auslesen.lies(pfad.read_bytes(), pfad.name, regeln)
        pr = pflichtangaben.pruefe(a)
        print(json.dumps({"datei": pfad.name, "angaben": a.als_dict(), "pruefbar": pr.pruefbar,
                          "kleinbetrag": pr.kleinbetrag, "fehlt": pr.fehlt}, ensure_ascii=False, default=str))
    return rc


def _belegtext(daten: bytes, name: str) -> str:
    mime = formate.mime_typ(daten, name)
    if mime == "application/pdf":
        return erkennung.pdf_text(daten)
    if mime == "message/rfc822":  # #357: der Text der Mail wie im Mailprogramm, nicht ihre Rohform mit allen Kopfzeilen
        return erkennung.mail_text(daten)
    return daten.decode("utf-8", "ignore")


def _rohe_mail(e, texte: dict) -> bool:
    """#357: Text einer Mail, der vor dem Fix aus der Rohform gespeichert wurde (mit MIME-Kopf); wird neu gelesen."""
    return e.mime == "message/rfc822" and "Content-Type:" in texte.get(e.sha256, "")


def cmd_vorschlagen(args, k) -> int:
    if not Path(args.kontoblatt).is_file():
        print(f"Fehler: {args.kontoblatt} fehlt", file=sys.stderr)
        return 1
    regelwerk = kontierung.lerne(kontierung.lies_kontoblatt(Path(args.kontoblatt)))
    k = config.lade(args.config) if Path(args.config).is_file() else None
    regeln, firma = (k.regeln, k.datev.firma) if k else (erkennung.Regeln(), "")
    rc = 0
    for p in args.pfade:
        pfad = Path(p)
        if not pfad.is_file():
            print(f"Fehler: {p} fehlt", file=sys.stderr)
            rc = 1
            continue
        daten = pfad.read_bytes()
        v = kontierung.schlage_vor(auslesen.lies(daten, pfad.name, regeln), regelwerk, _belegtext(daten, pfad.name),
                                   firma=firma)
        print(json.dumps({"datei": pfad.name, "vorschlag": v.als_dict()}, ensure_ascii=False, default=str))
    return rc


def _kontier_belege(k, angaben: dict, texte: dict) -> tuple[list, dict]:
    """(Index-Einträge im Zeitraum, neue Belegtexte); liest das Archiv nur, wo Angaben oder Text fehlen."""
    if not k.zuordnung_ab:  # ohne Startdatum keine Belege
        return [], {}
    eintraege = list({e.sha256: e for e in manifest.lese_index(k.index_pfad)}.values())
    neu, arch = {}, None
    for e in eintraege:
        bekannt = e.sha256 in angaben
        if bekannt and ((e.sha256 in texte and not _rohe_mail(e, texte)) or
                        not ohne_buchung.im_zeitraum(angaben[e.sha256], k.zuordnung_ab)):
            continue
        arch = arch or archiv_mod.oeffne(k)
        daten = arch.lese(archiv_mod.dokument_schluessel(e.sha256))
        if not bekannt:
            angaben[e.sha256] = auslesen.lies(daten, e.dateiname, k.regeln)
        if ohne_buchung.im_zeitraum(angaben[e.sha256], k.zuordnung_ab):
            neu[e.sha256] = _belegtext(daten, e.dateiname)
    return [e for e in eintraege if ohne_buchung.im_zeitraum(angaben[e.sha256], k.zuordnung_ab)], neu


def cmd_kontieren(args, k) -> int:
    """Buchungsvorschläge für Belege ab [zuordnung] ab speichern (#96); Archiv, Index und bewegungen.sqlite nur lesen."""
    if k.kontoblatt is None:
        print("Kontierung nicht eingerichtet")
        return 0
    if not k.kontoblatt.is_file():
        print(f"Fehler: Kontoblatt {k.kontoblatt} fehlt", file=sys.stderr)
        return 1
    try:
        gebucht = kontierung.lies_kontoblatt(k.kontoblatt)
        kreditoren = kontierung.lies_kreditoren(k.kontoblatt)  # #374
    except ValueError as ex:
        print(f"Fehler: Kontoblatt {k.kontoblatt} unlesbar ({ex}); nichts gespeichert", file=sys.stderr)
        return 1
    if not gebucht:
        print(f"Fehler: Kontoblatt {k.kontoblatt} enthält keine Buchungen; nichts gespeichert", file=sys.stderr)
        return 1
    regelwerk = kontierung.lerne(gebucht)
    daten = k.zustand_pfad.parent
    speicher = buchungen.Speicher(daten / "buchungen.sqlite")
    texte, vorgaben, entschieden, regelzeiten = speicher.lese()
    kontierung.ergaenze_lieferanten(regelwerk, speicher.neue_lieferanten() | kreditoren, vorgaben)
    angaben = buchungen.lies_angaben(daten / "bewegungen.sqlite")
    try:
        belege, neu = _kontier_belege(k, angaben, texte)
    except Exception as ex:  # nur die Art, nie Dateinamen
        print(f"Archiv liefert ein Dokument nicht ({type(ex).__name__}); nichts gespeichert", file=sys.stderr)
        return 1
    bei_datev = zuordnung.lies_bei_datev(daten / "bewegungen.sqlite")[0]  # #499: hat das Steuerbüro schon, keine Buchung
    belege = [e for e in belege if e.sha256 not in bei_datev]
    texte.update(neu)
    haeufig = kontierung.haeufige_woerter(regelwerk, [texte.get(e.sha256, "") for e in belege])
    bekannt = kontierung.bekannte_aussteller(entschieden, angaben, vorgaben, regelzeiten)  # #2
    eigene = k.regeln.empfaenger + k.regeln.anschrift
    aufwand = kontierung.AUFWAND_SKR03 if k.datev.kontenrahmen.upper() == "SKR03" else kontierung.AUFWAND_SKR04  # #6
    jetzt, zeilen, bar = kern.jetzt_utc(), [], []
    for e in belege:
        if e.sha256 not in entschieden:
            a = angaben[e.sha256]
            v = kontierung.schlage_vor(a, regelwerk, texte.get(e.sha256, ""), eigene, vorgaben, haeufig, bekannt, aufwand,
                                       k.datev.firma)
            zeilen.append(buchungen.zeile(e, a, v, *kontierung.stufe(v, regelwerk), jetzt))
            if (v.konto is None or v.konto in buchungen.KREDITOREN) and erkennung.bar_bezahlt(texte.get(e.sha256, "")):
                bar.append(e.sha256)  # #9: Barbeleg eines Lieferanten
    # #374: auch Kreditoren ohne Rechnungszeile; in BuHa angelegte (ohne Buchung) stehen in ihrer eigenen Tabelle
    lieferanten = kreditoren | {n: l.name for n, l in regelwerk.items() if l.anzahl}
    namen = [(n, s, "lieferant") for n, s in lieferanten.items()]
    namen += [(n, s, "gegenkonto") for n, s in regelwerk.gegenkonto_namen.items()]
    with kern.schreibsperre(k.zustand_pfad, kern.LAUF_WARTEN):  # #503
        speicher.speichere(zeilen, neu, namen, bar, jetzt)
    stufen = Counter(z[5] for z in zeilen)
    print(f"{len(belege)} Belege, {stufen['sicher']} sicher, {stufen['wahrscheinlich']} wahrscheinlich, "
          f"{stufen['unsicher']} unsicher, {len(belege) - len(zeilen)} entschieden")
    return 0


def cmd_pruefen(args, k) -> int:
    archiv = archiv_mod.oeffne(k)
    schutz = archiv.schutz()
    print("Archiv:", json.dumps(schutz, ensure_ascii=False))
    b = pruefe(archiv)
    print(f"{b.geprueft} Dokumente geprüft, {len(b.fehler)} Fehler, {len(b.warnungen)} Warnungen")
    for f in b.fehler:
        print("  FEHLER  " + f)
    for w in b.warnungen:
        print("  Warnung " + w)
    if schutz.get("hinweis"):
        print("  Hinweis " + schutz["hinweis"])
    return 0 if b.ok else 1


def cmd_index(args, k) -> int:
    n = manifest.baue_index(archiv_mod.oeffne(k), k.index_pfad)
    print(f"Index neu aufgebaut: {n} Einträge in {k.index_pfad}")
    return 0


def cmd_mailfassungen(args, k) -> int:
    """#357: zu jedem Mail-Beleg die PDF-Fassung ablegen, die noch fehlt; nur ergänzend, Originale bleiben unverändert."""
    try:
        neu, alle = mailfassung.nachtragen(archiv_mod.oeffne(k), manifest.lese_index(k.index_pfad))
    except Exception as ex:  # nur die Art, nie Dateinamen
        print(f"PDF-Fassung nicht abgelegt ({type(ex).__name__}: {ex})", file=sys.stderr)
        return 1
    print(f"{alle} Mail-Belege, {neu} PDF-Fassungen neu abgelegt")
    return 0


def cmd_liste(args, k) -> int:
    eintraege = manifest.lese_index(k.index_pfad)
    if args.monat:
        eintraege = [e for e in eintraege if (e.empfangen_am or e.aufgenommen_am).startswith(args.monat)]
    for e in eintraege:
        tag = (e.empfangen_am or e.aufgenommen_am)[:10]
        print(f"{tag}  {_kurz(e)}")
    zaehler = Counter(e.format for e in eintraege)
    print(f"{len(eintraege)} Dokumente: " + ", ".join(f"{n}× {f}" for f, n in zaehler.most_common()))
    return 0


def cmd_datev_export(args, k) -> int:
    from .datev import paket

    liste = Path(args.liste)
    archiv = archiv_mod.oeffne(k) if "beleg_sha256" in liste.read_text(encoding="utf-8") else None
    try:
        erg = paket.erzeuge(liste, Path(args.ausgabe), k.datev, archiv)
    except (paket.ListenFehler, ValueError) as ex:
        print(f"Fehler: {ex}", file=sys.stderr)
        return 1
    print(f"{erg.anzahl_buchungen} Buchungen, {erg.anzahl_belege} Belege → {erg.ordner}")
    for p in erg.dateien:
        print("  " + p.relative_to(erg.ordner).as_posix())
    if erg.platzhalter:
        print("⚠ Platzhalter für: " + ", ".join(erg.platzhalter)
              + " – Werte vom Steuerberater in config.toml [datev] eintragen und neu erzeugen.")
    return 0


def cmd_datev_uebergabe(args, k) -> int:
    """#23/#108: ohne --ausgabe echte Übergabe (festgehalten in daten/uebergaben.sqlite, Paket in daten/uebergaben/), mit
    --ausgabe Probe in einen neuen Ordner; jeweils nur, was noch nie übergeben wurde. Archiv und Datenbanken nur lesen."""
    from datetime import datetime

    from . import uebergaben
    from .datev import quartal

    probe = Path(args.ausgabe) if args.ausgabe is not None else None
    try:
        if probe is not None and not args.ausgabe.strip():
            raise ValueError("--ausgabe braucht einen Ordner; ohne --ausgabe ist es eine echte Übergabe")
        if probe is not None and probe.exists():
            raise FileExistsError(f"Ausgabeordner {probe} gibt es schon; bitte einen neuen Ordner angeben")
        erg = uebergaben.uebergib(k, args.quartal, datetime.now(), probe=probe)
        if erg is None:
            offen = uebergaben.bestand(k, *quartal.grenzen(args.quartal))[1]
            raise ValueError(f"Nichts Neues für {args.quartal}: im Quartal ist nichts gebucht, was noch nicht übergeben "
                             f"wurde, und keine neue Zahlung ohne Beleg ({len(offen)} Belege offen)")
    except (ValueError, OSError, sqlite3.Error) as ex:
        print(f"Fehler: {ex}", file=sys.stderr)
        return 1
    zahl = f"{erg.anzahl_buchungen} Buchungen, {erg.anzahl_belege} Belege, {erg.anzahl_zahlungen} Zahlungen ohne Beleg"
    if probe:
        print(f"Probe, nicht festgehalten: {zahl} → {erg.ordner}")
    else:
        art = "erstes Paket" if erg.lauf == 1 else "Nachlieferung"
        print(f"Übergabe {erg.quartal} Nr. {erg.lauf} ({art}) festgehalten: {zahl} → {erg.ordner}")
    if erg.offen:
        gruende = Counter(z["grund"] for z in erg.offen)
        print(f"Offen, nicht im Paket: {len(erg.offen)} (" + ", ".join(f"{g}: {n}" for g, n in gruende.most_common()) + ")")
    if erg.platzhalter:
        print("⚠ Platzhalter für: " + ", ".join(erg.platzhalter)
              + " – Werte vom Steuerberater in config.toml [datev] eintragen und neu erzeugen.")
    return 0


def cmd_dienst(args, k) -> int:
    from . import dienst  # erst hier: aiohttp gehört zur Gruppe `web`, die übrigen Befehle brauchen sie nicht

    try:
        dienst.starten(args.port)
    except dienst.anmeldung.EinstellungsFehler as ex:
        print(f"Fehler: {ex} Der Dienst startet nicht.", file=sys.stderr)
        return 2
    return 0


def cmd_claude_widerrufen(args, k) -> int:
    """Notweg (#16): beendet alle Claude-Zugänge in BUHA_DATEN/anmeldung.sqlite; die Web-App bleibt angemeldet."""
    import time

    from . import anmeldung, oauth

    try:
        a = anmeldung.Anmeldung(anmeldung.einstellungen_aus_umgebung(8437), time.time)
    except anmeldung.EinstellungsFehler as ex:
        print(f"Fehler: {ex}", file=sys.stderr)
        return 2
    try:
        anzahl = oauth.Oauth(a.db, time.time).alle_widerrufen()
    finally:
        a.db.close()
    print(f"Claude-Zugänge beendet: {anzahl} Tokens widerrufen, offene Codes gelöscht.")
    return 0


def baue_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="belege", description="Belegerfassung und GoBD-Archiv")
    p.add_argument("--config", default="config.toml", help="Pfad zur config.toml")
    sub = p.add_subparsers(dest="befehl", required=True)

    s = sub.add_parser("gmail", help="Belege aus Gmail holen")
    s.add_argument("--seit", help="ab Datum JJJJ-MM-TT suchen (Standard: seit letztem Lauf)")
    s.add_argument("--rueckwirkend", action="store_true",
                   help="ab dem Tag vor [zuordnung] ab suchen, auch wenn der letzte Lauf jünger ist (nicht mit --seit)")
    s.add_argument("--trocken", action="store_true", help="nur anzeigen, nichts archivieren")
    s.add_argument("--ohne-browser", action="store_true", help="Anmelde-Link nur ausgeben")
    s.set_defaults(func=cmd_gmail, schreibend=True, haeufig=False)

    s = sub.add_parser("link-nachladen", help="Rechnungen hinter den Links schon archivierter Mails nachladen und der "
                                               "Zahlung der Mail zuordnen (#278; nur ergänzen)")
    s.add_argument("--trocken", action="store_true", help="Links nur laden und anzeigen, nichts schreiben")
    s.add_argument("--still", action="store_true", help="nicht ladbare Links nicht melden (täglicher Lauf, #438)")
    s.set_defaults(func=cmd_link_nachladen, schreibend=True)

    s = sub.add_parser("imap", help="Belege aus dem Firmenpostfach holen (IMAP, nur lesend; ohne [imap] aus)")
    s.add_argument("--seit", help="ab Datum JJJJ-MM-TT suchen (Standard: seit letztem Lauf)")
    s.add_argument("--trocken", action="store_true", help="nur anzeigen, nichts archivieren, nichts speichern")
    s.set_defaults(func=cmd_imap, schreibend=True, haeufig=False)

    s = sub.add_parser("nachsuchen", help="je offener Zahlung bei den bisherigen Absendern ihrer Gegenpartei im Zeitfenster "
                                           "um den Zahltag suchen und Funde wie `gmail` aufnehmen (#159)")
    s.add_argument("--trocken", action="store_true", help="nur zählen, nichts archivieren, keinen Zustand speichern")
    s.add_argument("--ohne-browser", action="store_true", help="Anmelde-Link nur ausgeben")
    s.set_defaults(func=cmd_nachsuchen, schreibend=True)

    s = sub.add_parser("relevanz", help="offene Anhänge ohne Prüfung von Claude (claude -p) auf Relevanz prüfen lassen; "
                                         "nur „sicher irrelevant“ wird automatisch weggelassen")
    s.add_argument("--messen", action="store_true", help="nur messen und Zählungen ausgeben, nichts ändern")
    s.add_argument("--ohne-browser", action="store_true", help="Anmelde-Link nur ausgeben")
    s.set_defaults(func=cmd_relevanz, schreibend=True, nur=None, bis=None)

    s = sub.add_parser("recherche", help="offene Ausgaben ohne Beleg von Claude (claude -p) unter gesammelten Kandidaten "
                                          "recherchieren lassen; Funde nur als Vorschlag gespeichert")
    s.add_argument("--messen", action="store_true", help="an bestätigten Paaren messen und Schwellen vorschlagen; "
                                                         "nur Zahlen, nichts ändern")
    s.add_argument("--anzahl", type=int, default=40, help="höchstens so viele Paare messen (Vorgabe 40)")
    s.add_argument("--ablage", help="mit --messen: Ausgabe zusätzlich in <Ordner>/recherche-messung-<Datum>.txt ablegen")
    s.add_argument("--ablehnungen", action="store_true", help="abgelehnte Funde je Stufe zählen (Probezeit); nur Zahlen, "
                                                              "nur lesend")
    s.add_argument("--seit", metavar="JJJJ-MM-TT", help="mit --ablehnungen: nur ab diesem Datum zählen")
    s.add_argument("--ohne-browser", action="store_true", help="Anmelde-Link nur ausgeben")
    s.set_defaults(func=cmd_recherche, schreibend=True)

    s = sub.add_parser("finom", help="Kontobewegungen von Finom holen (nur lesend)")
    s.set_defaults(func=cmd_finom, schreibend=True)

    s = sub.add_parser("abruf", help="Bank und Postfächer abrufen, nur Neues zuordnen und kontieren; ohne Claude, für den "
                                      "häufigen Takt (#504)")
    s.set_defaults(func=cmd_abruf, schreibend=True)

    s = sub.add_parser("zuordnen", help="Zahlungen eindeutig passenden Belegen zuordnen (Archiv nur lesend)")
    s.set_defaults(func=cmd_zuordnen, schreibend=True)

    s = sub.add_parser("kontieren", help="Buchungsvorschläge (Lieferant, Konto, Steuer) für Belege ab [zuordnung] ab "
                                          "speichern (Archiv nur lesend)")
    s.set_defaults(func=cmd_kontieren, schreibend=True)

    s = sub.add_parser("entscheiden", help="offene Anhänge archivieren oder weglassen; ohne Angabe: auflisten")
    s.add_argument("--nimm", nargs="+", default=[], metavar="PRÜFSUMME",
                   help="aus Gmail oder dem Firmenpostfach laden und archivieren")
    s.add_argument("--weglassen", nargs="+", default=[], metavar="PRÜFSUMME",
                   help="nie archivieren, nie wieder vorlegen (mit --nimm umkehrbar)")
    s.add_argument("--ohne-browser", action="store_true", help="Anmelde-Link nur ausgeben")
    s.set_defaults(func=cmd_entscheiden, schreibend=True, ganz=True)

    s = sub.add_parser("ordner", help="alle Dateien eines Ordners archivieren")
    s.add_argument("pfad")
    s.add_argument("--trocken", action="store_true")
    s.set_defaults(func=cmd_ordner, schreibend=True, ganz=True)

    s = sub.add_parser("datei", help="einzelne Dateien archivieren")
    s.add_argument("pfade", nargs="+")
    s.add_argument("--trocken", action="store_true")
    s.set_defaults(func=cmd_datei, schreibend=True, ganz=True)

    s = sub.add_parser("format", help="E-Rechnungsformat einer Datei prüfen (archiviert nichts)")
    s.add_argument("pfade", nargs="+")
    s.set_defaults(func=cmd_format, ohne_config=True)

    s = sub.add_parser("auslesen", help="Betrag, Datum, Aussteller, Umsatzsteuer und Pflichtangaben auslesen (archiviert nichts)")
    s.add_argument("pfade", nargs="+")
    s.set_defaults(func=cmd_auslesen, ohne_config=True)

    s = sub.add_parser("vorschlagen", help="Personenkonto, Gegenkonto und Steuerschlüssel nach den Buchungen im Kontoblatt vorschlagen (archiviert nichts)")
    s.add_argument("--kontoblatt", required=True, help="DATEV-Kontoblatt (CSV), aus dem die Regeln gelernt werden")
    s.add_argument("pfade", nargs="+")
    s.set_defaults(func=cmd_vorschlagen, ohne_config=True)

    s = sub.add_parser("pruefen", help="Archiv auf Vollständigkeit und Unverändertheit prüfen")
    s.set_defaults(func=cmd_pruefen)

    s = sub.add_parser("index", help="lokalen Index aus dem Archiv neu aufbauen")
    s.set_defaults(func=cmd_index, schreibend=True, ganz=True)

    s = sub.add_parser("mailfassungen", help="zu jedem Mail-Beleg (.eml) die PDF-Fassung ablegen, die noch fehlt")
    s.set_defaults(func=cmd_mailfassungen, schreibend=True)

    s = sub.add_parser("datev-export", help="Buchungsstapel + Beleg-ZIP für den Steuerberater erzeugen")
    s.add_argument("liste", help="Buchungsliste (TOML), siehe beispiele/testexport.toml")
    s.add_argument("-o", "--ausgabe", required=True, help="Ausgabeordner")
    s.set_defaults(func=cmd_datev_export)

    s = sub.add_parser("datev-uebergabe", help="Quartalspaket für das Steuerbüro übergeben und festhalten; weitere Pakete "
                                               "eines Quartals sind Nachlieferungen (Archiv und Datenbanken nur lesend)")
    s.add_argument("--quartal", required=True, help="z. B. 2026-4")
    s.add_argument("-o", "--ausgabe", help="Probe in diesen neuen Ordner; nichts wird festgehalten")
    s.set_defaults(func=cmd_datev_uebergabe)

    s = sub.add_parser("liste", help="archivierte Dokumente anzeigen")
    s.add_argument("--monat", help="z. B. 2027-01")
    s.set_defaults(func=cmd_liste)

    s = sub.add_parser("dienst", help="Web-App BuHa auf 127.0.0.1 ausliefern (Anmeldung per Code; Einstellungen über BUHA_*, siehe README)")
    s.add_argument("--port", type=int, default=8437, help="Port (Vorgabe 8437)")
    s.set_defaults(func=cmd_dienst, ohne_config=True)

    s = sub.add_parser("claude-widerrufen", help="alle Zugänge von Claude beenden (Notweg; Einstellungen über BUHA_*)")
    s.set_defaults(func=cmd_claude_widerrufen, ohne_config=True)
    return p


def _nur_lesend(args) -> bool:
    """#434: Messung und Zählung ändern nichts; sie nehmen die Laufsperre nicht (sonst sperren sie BuHa)."""
    return any(getattr(args, name, False) for name in ("messen", "ablehnungen"))


def main(argv: list[str] | None = None) -> int:
    args = baue_parser().parse_args(argv)
    k = None if getattr(args, "ohne_config", False) else config.lade(args.config)
    if not getattr(args, "schreibend", False) or _nur_lesend(args):
        return args.func(args, k)
    try:
        with kern.sperre(k.zustand_pfad):
            # #503: `ganz`: Handbefehle halten auch die Schreibsperre durchgehend, der Lauf nur um jedes Schreiben
            with kern.schreibsperre(k.zustand_pfad, kern.LAUF_WARTEN) if getattr(args, "ganz", False) else contextlib.nullcontext():
                return args.func(args, k)
    except kern.SperreBelegt as ex:
        ende = "Nichts geändert; bitte" if str(ex) == "daten/lauf.lock" else "Nicht alles gespeichert; bitte"
        print(f"Es läuft schon ein Lauf oder ein anderer schreibender Befehl ({ex} ist belegt). {ende} später erneut versuchen.",
              file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(main())
