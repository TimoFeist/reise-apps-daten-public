#!/usr/bin/env python3
# © 2026 Timo Feist. Alle Rechte vorbehalten.
"""Bars und Clubs pflegen (info/nachtleben.json, eigene Liste, jede Angabe mit offizieller Quelle).

  python3 tools/nachtleben.py einspielen <datei.json> [...]   Städte {"DE|Berlin": [...]} prüfen und übernehmen
                                                              (ersetzt die Stadt ganz, Datum "stand" = heute)
  python3 tools/nachtleben.py pruefen                         alles prüfen
  python3 tools/nachtleben.py liste                           Städte mit Anzahl Orte und Stand

Aufbau eines Orts:
  {"n": "Name", "k": "club|bar|cocktail|pub|live|wein", "a": "Adresse, wie auf der eigenen Seite",
   "u": "https://… eigene Webseite des Lokals", "q": true (nur wenn das Lokal sich selbst als LGBTQ+/queer beschreibt),
   "quelle": ["https://…", …]}
Der Schlüssel ist "<ISO>|<Stadt>" mit dem Stadtnamen genau wie in data.json.

Quellen: nur die eigene Seite des Lokals und offizielle Seiten (Stadt, Tourismusbehörde, Veranstalter des Lokals).
Verzeichnisse und Führer (Spartacus, Tripadvisor, Yelp, Google Maps, Resident Advisor, Time Out, Foursquare …) sind
geschützte Datenbanken oder keine offizielle Quelle: nie als Quelle, höchstens zum Finden. Keine Koordinaten aus
OpenStreetMap speichern (OSM-Daten nur live); App und Web öffnen die Adresse in der Karten-App.
"""
import datetime, json, os, re, sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATEI = os.path.join(HERE, "info", "nachtleben.json")
ARTEN = ["club", "bar", "cocktail", "pub", "live", "wein"]
VERBOTEN = ["spartacus", "gayguide", "tripadvisor.", "yelp.", "google.", "goo.gl", "residentadvisor.", "timeout.",
            "foursquare.", "facebook.", "instagram.", "misterb", "gaycities.", "travelgay.", "wikipedia.", "reddit.",
            "thefork.", "opentable.", "booking.", "clubbable.", "partyearth.", "nightlife.ca", "nachtleben-"]
QUELLE = "Eigene Zusammenstellung. Je Ort die Quellen im Feld quelle (eigene Seite des Lokals, Stadt, Tourismusbehörde)."


def lade():
    if os.path.exists(DATEI):
        return json.load(open(DATEI, encoding="utf-8"))
    return {"_quelle": QUELLE, "cities": {}}


def schreibe(d):
    d["cities"] = dict(sorted(d["cities"].items()))
    with open(DATEI, "w", encoding="utf-8", newline="\n") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
        f.write("\n")


def staedte():
    p = os.path.join(HERE, "data.json")
    d = json.load(open(p, encoding="utf-8"))
    return {c["code"] + "|" + ci["name"] for c in d["countries"] for ci in c.get("cities", [])}


def url_ok(u):
    return isinstance(u, str) and re.match(r"^https?://[^\s/]+\.[^\s]+$", u) is not None


def verboten(u):
    return any(v in u.lower() for v in VERBOTEN)


def kaputt(t):
    return any(x in t for x in ("Ã", "Â", "�"))


def fehler_ort(o):
    f = []
    if not isinstance(o, dict):
        return ["kein Objekt"]
    for k in ("n", "k", "a", "u"):
        if not str(o.get(k, "")).strip():
            f.append("fehlt: " + k)
    if o.get("k") and o["k"] not in ARTEN:
        f.append("Art unbekannt: %s" % o["k"])
    if o.get("u") and (not url_ok(o["u"]) or verboten(o["u"])):
        f.append("Webseite ungültig: %s" % o["u"])
    q = o.get("quelle") or []
    if not q:
        f.append("keine Quelle")
    for u in q:
        if not url_ok(u):
            f.append("Quelle ungültig: %s" % u)
        elif verboten(u):
            f.append("Quelle nicht erlaubt: %s" % u)
    for k in ("n", "a"):
        t = str(o.get(k, ""))
        if "–" in t or "—" in t:
            f.append("Gedankenstrich in " + k)
        if kaputt(t):
            f.append("Zeichen kaputt in " + k)
    if "q" in o and not isinstance(o["q"], bool):
        f.append("q muss true/false sein")
    return f


def sauber_ort(o):
    x = {"n": o["n"].strip(), "k": o["k"], "a": re.sub(r"\s+", " ", o["a"]).strip(), "u": o["u"].strip()}
    if o.get("q") is True:
        x["q"] = True
    x["quelle"] = sorted({u.strip() for u in o["quelle"]})
    return x


def einspielen(dateien):
    d = lade()
    bekannt = staedte()
    neu = 0
    for p in dateien:
        ein = json.load(open(p, encoding="utf-8"))
        for key, orte in ein.items():
            if key.startswith("_"):
                continue
            if key not in bekannt:
                print("  Stadt nicht in data.json, übersprungen:", key)
                continue
            gut, namen = [], set()
            for o in orte:
                f = fehler_ort(o)
                if f:
                    print("  %s / %s: %s" % (key, o.get("n") if isinstance(o, dict) else o, "; ".join(f)))
                    continue
                if o["n"].strip().lower() in namen:
                    continue
                namen.add(o["n"].strip().lower())
                gut.append(sauber_ort(o))
            if not gut:
                print("  keine gültigen Orte:", key)
                continue
            gut.sort(key=lambda x: (ARTEN.index(x["k"]), x["n"].lower()))
            d["cities"][key] = {"stand": datetime.date.today().isoformat(), "orte": gut}
            neu += len(gut)
            print("  %s: %d Orte" % (key, len(gut)))
    schreibe(d)
    print("übernommen: %d Orte" % neu)


def pruefen():
    d = lade()
    bekannt = staedte()
    n = fehler = 0
    for key, s in d["cities"].items():
        if key not in bekannt:
            print("  Stadt fehlt in data.json:", key)
            fehler += 1
        for o in s.get("orte", []):
            n += 1
            f = fehler_ort(o)
            if f:
                fehler += 1
                print("  %s / %s: %s" % (key, o.get("n"), "; ".join(f)))
    print("%d Städte, %d Orte, %d Fehler" % (len(d["cities"]), n, fehler))
    return fehler


def liste():
    for key, s in lade()["cities"].items():
        print(key, len(s.get("orte", [])), s.get("stand", ""))


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["einspielen"] and len(a) > 1:
        einspielen(a[1:])
    elif a[:1] == ["pruefen"]:
        sys.exit(1 if pruefen() else 0)
    elif a[:1] == ["liste"]:
        liste()
    else:
        print(__doc__)
