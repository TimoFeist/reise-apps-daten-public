#!/usr/bin/env python3
# © 2026 Timo Feist. Alle Rechte vorbehalten.
"""Flughafen-Lounges pflegen (info/lounges.json, eigene Liste, jede Angabe mit offizieller Quelle).

  python3 tools/lounges.py einspielen <datei.json> [...]   Flughäfen {"FRA": {...}} prüfen und übernehmen
                                                           (ersetzt den Flughafen ganz, Datum "stand" = heute)
  python3 tools/lounges.py pruefen                         alles prüfen
  python3 tools/lounges.py liste                           Flughäfen mit Anzahl Lounges und Stand

Aufbau eines Flughafens:
  {"cc": "DE", "name": "Frankfurt", "quelle": "https://…" (Lounge-Übersicht des Flughafens, leer wenn nicht erreichbar),
   "programme": {"pp": "https://…", "lk": "", "dp": ""},        Links zur Seite des Programms für diesen Flughafen
   "lounges": [{"name", "ort", "zeiten", "zugang": [{"z", "b"}], "eintritt", "hinweis", "url", "quelle": [...]}]}

Quellen: nur Flughafen, Fluggesellschaft, Lounge-Betreiber, Allianz, Kartenausgeber. Die Verzeichnisse von Priority
Pass, LoungeKey, DragonPass und Co. sind geschützte Datenbanken: dorthin nur verlinken ("programme"), nie als Quelle.
Die Texte ort, zeiten, eintritt, hinweis und b sind Deutsch; die Übersetzungen liegen mit der Landeskunde in
info/landeskunde_i18n (tools/kunde.py fehlend/uebersetzung).
"""
import datetime, json, os, re, sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATEI = os.path.join(HERE, "info", "lounges.json")
ZUGAENGE = ["pp", "lk", "dp", "amex", "sa_gold", "ow_emerald", "ow_sapphire", "st_plus", "first", "business"]
PROGRAMME = {"pp": "prioritypass.com", "lk": "loungekey.com", "dp": "dragonpass"}
VERBOTEN = ["prioritypass.", "loungekey.", "dragonpass.", "loungebuddy.", "loungereview.", "loungepass.",
            "dinersclub.", "lounge-pass.", "tripadvisor.", "reddit.", "flyertalk.", "vielfliegertreff.", "wikipedia."]
TEXTE = ("ort", "zeiten", "eintritt", "hinweis")
QUELLE = "Eigene Zusammenstellung. Je Lounge die Quellen im Feld quelle (Flughafen, Fluggesellschaft, Betreiber)."


def lade():
    if os.path.exists(DATEI):
        return json.load(open(DATEI, encoding="utf-8"))
    return {"_quelle": QUELLE, "airports": {}}


def schreibe(d):
    d["airports"] = dict(sorted(d["airports"].items()))
    with open(DATEI, "w", encoding="utf-8", newline="\n") as f:
        json.dump({"_quelle": QUELLE, "airports": d["airports"]}, f, ensure_ascii=False, indent=1)
        f.write("\n")


def url_ok(u):
    return bool(re.match(r"^https://[^\s\"<>]+$", u or ""))


def verboten(u):
    return any(v in (u or "").lower() for v in VERBOTEN)


def strich(t):
    return "–" in t or "—" in t or " - " in t


def kaputt(t):
    return "Ã" in t or "â€" in t or "\\u00" in t


def fehler_lounge(l):
    f = []
    if not (l.get("name") or "").strip():
        f.append("name leer")
    for k in ("name",) + TEXTE:
        t = l.get(k) or ""
        if not isinstance(t, str):
            f.append(k + " kein Text")
        elif strich(t):
            f.append("Gedankenstrich in " + k)
        elif kaputt(t):
            f.append("Kodierung kaputt in " + k)
    z = l.get("zugang") or []
    if not isinstance(z, list):
        f.append("zugang keine Liste")
        z = []
    for x in z:
        if not isinstance(x, dict) or x.get("z") not in ZUGAENGE:
            f.append("Zugang unbekannt: %r" % (x,))
        elif strich(x.get("b") or "") or kaputt(x.get("b") or ""):
            f.append("Bedingung fehlerhaft: %r" % x.get("b"))
    q = l.get("quelle") or []
    if isinstance(q, str):
        q = [q]
    if not q or not all(url_ok(u) for u in q):
        f.append("quelle fehlt oder nicht https")
    if any(verboten(u) for u in q):
        f.append("verbotene Quelle (Verzeichnis eines Programms)")
    if l.get("url") and (not url_ok(l["url"]) or verboten(l["url"])):
        f.append("url ungültig")
    return f


def sauber_lounge(l):
    q = l.get("quelle") or []
    if isinstance(q, str):
        q = [q]
    x = {"name": l["name"].strip()}
    for k in TEXTE:
        if (l.get(k) or "").strip():
            x[k] = l[k].strip()
    zz, gesehen = [], set()
    for z in l.get("zugang") or []:
        if z["z"] in gesehen:
            continue
        gesehen.add(z["z"])
        e = {"z": z["z"]}
        if (z.get("b") or "").strip():
            e["b"] = z["b"].strip()
        zz.append(e)
    zz.sort(key=lambda e: ZUGAENGE.index(e["z"]))
    x["zugang"] = zz
    if (l.get("url") or "").strip():
        x["url"] = l["url"].strip()
    x["quelle"] = [u.strip() for u in q]
    return x


def fehler_flughafen(code, a):
    f = []
    if not re.match(r"^[A-Z]{3}$", code):
        f.append("IATA-Code ungültig")
    if not re.match(r"^[A-Z]{2}$", a.get("cc") or ""):
        f.append("cc ungültig")
    if not (a.get("name") or "").strip() or strich(a.get("name") or ""):
        f.append("name fehlt oder Gedankenstrich")
    if a.get("quelle") and (not url_ok(a["quelle"]) or verboten(a["quelle"])):
        f.append("quelle ungültig")
    for k, u in (a.get("programme") or {}).items():
        if k not in PROGRAMME:
            f.append("programm unbekannt: " + k)
        elif u and (not url_ok(u) or PROGRAMME[k] not in u):
            f.append("programm-Link passt nicht: %s %s" % (k, u))
    return f


def einspielen(dateien):
    d = lade()
    heute = datetime.date.today().isoformat()
    for p in dateien:
        neu = json.load(open(p, encoding="utf-8"))
        for code, a in neu.items():
            code = code.strip().upper()
            f = fehler_flughafen(code, a)
            if f:
                print("%s verworfen: %s" % (code, ", ".join(f)))
                continue
            gut = []
            for l in a.get("lounges") or []:
                fl = fehler_lounge(l)
                if fl:
                    print("  %s, Lounge verworfen (%s): %s" % (code, ", ".join(fl), l.get("name")))
                    continue
                gut.append(sauber_lounge(l))
            if not gut:
                print("%s: keine gültige Lounge, nicht übernommen" % code)
                continue
            prog = {k: u.strip() for k, u in (a.get("programme") or {}).items() if u and u.strip()}
            x = {"cc": a["cc"], "name": a["name"].strip(), "quelle": (a.get("quelle") or "").strip(), "stand": heute, "lounges": gut}
            if prog:
                x["programme"] = prog
            d["airports"][code] = x
            print("%s %s: %d Lounges" % (code, x["name"], len(gut)))
    schreibe(d)


def pruefen():
    d = lade()
    fehler = 0
    for code, a in d["airports"].items():
        for f in fehler_flughafen(code, a):
            fehler += 1
            print(code, f)
        for l in a.get("lounges", []):
            for f in fehler_lounge(l):
                fehler += 1
                print(code, l.get("name"), f)
    print("%d Flughäfen, %d Lounges, Fehler: %d" % (len(d["airports"]), sum(len(a["lounges"]) for a in d["airports"].values()), fehler))
    return fehler


def texte():
    """Deutsche Texte, die übersetzt werden (für tools/kunde.py)."""
    d = lade()
    s = set()
    for a in d["airports"].values():
        for l in a["lounges"]:
            for k in TEXTE:
                if l.get(k):
                    s.add(l[k])
            for z in l.get("zugang", []):
                if z.get("b"):
                    s.add(z["b"])
    return s


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    if a[0] == "einspielen":
        einspielen(a[1:])
    elif a[0] == "pruefen":
        sys.exit(1 if pruefen() else 0)
    elif a[0] == "liste":
        for code, x in lade()["airports"].items():
            print(code, x["name"], len(x["lounges"]), x.get("stand", ""))
    else:
        sys.exit(__doc__)
