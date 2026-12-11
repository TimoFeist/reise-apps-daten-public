#!/usr/bin/env python3
# © 2026 Timo Feist. Alle Rechte vorbehalten.
"""
Beliebte Reiseziele ohne eigene Apps als zusätzliche Städte (z. B. Torremolinos, Rothenburg ob der Tauber, Hallstatt).

Maß für „Touristen fahren dorthin“: Zu dem Ort gibt es einen Wikivoyage-Reiseführer in mindestens MIN_SPRACHEN der
SPRACHEN unten (gezählt über die Wikidata-Seitenlinks, Wikidata CC0). Aufgenommen werden nur Orte und Gemeinden
(Oberklasse Siedlung oder Gemeinde, keine Inseln, Regionen oder Parks) mit Koordinaten in einem Land, das es in
data.json gibt. Ein Ort, der weniger als ABSTAND km von einer schon vorhandenen Stadt oder einem bekannteren neuen
Ort im selben Land liegt, fällt heraus (Stadtteile wie Eixample, Vororte).

Ergebnis info/reiseziele.json:
{"_quelle", "_lizenz", "_stand", "cities": {"ES|Torremolinos": {"ll": [lat, lon], "match": [...], "wd": "Q492737", "wv": 8}}}
Name = deutscher Wikidata-Name (sonst englisch), match = weitere Namen für die Suche. merge_raw.py legt daraus Städte
an, wenn es für sie Sehenswürdigkeiten gibt (tools/sehenswuerdigkeiten.py rechnet sie mit). Städte, die später echte
Apps bekommen, stehen dann ohnehin in raw/ und werden hier übersprungen.

Aufruf: python3 tools/reiseziele.py   (etwa 5 Minuten, Wikidata-Abfragen je Sprache einzeln, schont den Dienst)
"""
import datetime, json, math, os, re, sys, time, unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sehenswuerdigkeiten import sparql, qid  # gleiche Wikidata-Abfrage mit Wiederholungen

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(HERE, "info", "reiseziele.json")
SPRACHEN = ["en", "de", "fr", "it", "es", "nl", "pl", "ru", "pt", "sv", "zh", "he", "uk", "fi", "el", "ja", "vi", "fa"]
MIN_SPRACHEN = 5
ABSTAND = 8  # km
ORT = {"Q486972", "Q15284"}  # menschliche Siedlung, Gemeinde
NAME_RAUS = re.compile(r"\b(District|Province|Region|Island|Islands|County|Prefecture|Municipality)\b")


def falten(s):
    """Name ohne Akzente, Bindestriche und Großschreibung (San Sebastián = San Sebastian)."""
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def abstand(a, b):
    p = math.pi / 180
    x = math.sin((b[0] - a[0]) * p / 2) ** 2 + math.cos(a[0] * p) * math.cos(b[0] * p) * math.sin((b[1] - a[1]) * p / 2) ** 2
    return 12742 * math.asin(math.sqrt(x))


def main():
    data = json.load(open(os.path.join(HERE, "data.json"), encoding="utf-8"))
    laender = {c["code"] for c in data["countries"]}
    vorhanden = {}  # vorhandene Städte mit Apps: Code -> [ll]
    namen = {}  # gefalteter Name -> (Stadtname, ll)
    koord = json.load(open(os.path.join(HERE, "info", "stadt-koordinaten.json"), encoding="utf-8"))["cities"]
    for c in data["countries"]:
        for ci in c.get("cities", []):
            ll = ci.get("ll") or koord.get(f"{c['code']}|{ci['name']}")
            for m in [ci["name"]] + ci.get("match", []):
                namen[f"{c['code']}|{falten(m)}"] = (ci["name"], ll)
            if ll:
                vorhanden.setdefault(c["code"], []).append(ll)

    # 1. Wikivoyage-Artikel je Sprache (eine Abfrage je Sprache, ~40 s insgesamt)
    wv = {}
    for l in SPRACHEN:
        for b in sparql("SELECT ?i ?c WHERE { ?a schema:isPartOf <https://%s.wikivoyage.org/> ; schema:about ?i . "
                        "?i wdt:P17 ?c . }" % l):
            e = wv.setdefault(qid(b["i"]["value"]), {"l": set(), "c": set()})
            e["l"].add(l)
            e["c"].add(qid(b["c"]["value"]))
        print(l, len(wv), flush=True)
        time.sleep(1)
    ids = [q for q, e in wv.items() if len(e["l"]) >= MIN_SPRACHEN]
    print("mit mindestens", MIN_SPRACHEN, "Sprachen:", len(ids), flush=True)

    # 2. Angaben zu diesen Orten
    det = {}
    for k in range(0, len(ids), 300):
        werte = " ".join("wd:" + q for q in ids[k:k + 300])
        for b in sparql("""SELECT ?i ?t ?c ?sl ?en ?de ?mul WHERE { VALUES ?i { %s } ?i wikibase:sitelinks ?sl .
            OPTIONAL { ?i wdt:P31 ?t } OPTIONAL { ?i wdt:P625 ?c } OPTIONAL { ?i rdfs:label ?en FILTER(lang(?en) = "en") }
            OPTIONAL { ?i rdfs:label ?de FILTER(lang(?de) = "de") } OPTIONAL { ?i rdfs:label ?mul FILTER(lang(?mul) = "mul") } }""" % werte):
            e = det.setdefault(qid(b["i"]["value"]), {"t": set(), "c": None, "sl": int(b["sl"]["value"]), "en": "", "de": "", "mul": ""})
            if "t" in b:
                e["t"].add(qid(b["t"]["value"]))
            if "c" in b and not e["c"]:
                e["c"] = b["c"]["value"]
            for f in ("en", "de", "mul"):
                if f in b:
                    e[f] = b[f]["value"]

    # 3. Arten auflösen (alle Oberklassen holen, hier mit ORT abgleichen)
    typen = sorted({t for e in det.values() for t in e["t"]})
    ort_typ = set()
    for k in range(0, len(typen), 150):
        for b in sparql("SELECT DISTINCT ?t ?r WHERE { VALUES ?t { %s } ?t wdt:P279* ?r }" % " ".join("wd:" + t for t in typen[k:k + 150])):
            if qid(b["r"]["value"]) in ORT:
                ort_typ.add(qid(b["t"]["value"]))

    # 4. Länder-Codes
    lq = sorted({c for q in det for c in wv[q]["c"]})
    iso = {qid(b["c"]["value"]): b["iso"]["value"]
           for b in sparql("SELECT ?c ?iso WHERE { VALUES ?c { %s } ?c wdt:P297 ?iso }" % " ".join("wd:" + c for c in lq))}

    # 5. Auswahl: bekannteste zuerst, Abstand zu vorhandenen und schon gewählten Orten
    kand = []
    for q, e in det.items():
        name = e["de"] or e["en"] or e["mul"]
        m = re.match(r"Point\(([-\d.eE]+) ([-\d.eE]+)\)", e["c"] or "")
        cc = {iso[c] for c in wv[q]["c"] if c in iso}
        if not name or not m or not (e["t"] & ort_typ) or len(cc) != 1 or NAME_RAUS.search(e["en"]):
            continue
        cc = cc.pop()
        if cc not in laender:
            continue
        kand.append((len(wv[q]["l"]), e["sl"], q, cc, name, [round(float(m.group(2)), 4), round(float(m.group(1)), 4)], e))
    kand.sort(key=lambda x: (-x[0], -x[1], x[2]))
    neu = {}
    for n, sl, q, cc, name, ll, e in kand:
        weitere = sorted({x for x in (e["en"], e["mul"]) if x and x != name})
        gleich = [namen[f"{cc}|{falten(x)}"] for x in [name] + weitere if f"{cc}|{falten(x)}" in namen]
        if gleich:
            alt_name, alt_ll = gleich[0]
            if alt_ll and abstand(ll, alt_ll) > 25:  # gleiche Stadt, aber Koordinaten weit weg: wohl falsch geortet
                print(f"Koordinaten prüfen: {cc}|{alt_name} {alt_ll}, Wikidata {q} {name} {ll}, {abstand(ll, alt_ll):.0f} km")
            continue
        if any(abstand(ll, v) < ABSTAND for v in vorhanden.get(cc, [])):
            continue
        neu[f"{cc}|{name}"] = {"ll": ll, "match": weitere, "wd": q, "wv": n}
        vorhanden.setdefault(cc, []).append(ll)
        namen[f"{cc}|{falten(name)}"] = (name, ll)
    aus = {"_quelle": "Wikidata (CC0): Orte mit Wikivoyage-Reiseführer in mindestens %d von %d Sprachen" % (MIN_SPRACHEN, len(SPRACHEN)),
           "_lizenz": "CC0 1.0, https://creativecommons.org/publicdomain/zero/1.0/",
           "_stand": datetime.date.today().isoformat(), "cities": dict(sorted(neu.items()))}
    with open(OUT + ".neu", "w", encoding="utf-8", newline="\n") as f:
        f.write('{\n"_quelle": %s,\n"_lizenz": %s,\n"_stand": %s,\n"cities": {\n' % tuple(json.dumps(aus[k], ensure_ascii=False) for k in ("_quelle", "_lizenz", "_stand")))
        f.write(",\n".join(f"{json.dumps(k, ensure_ascii=False)}: {json.dumps(v, ensure_ascii=False, separators=(',', ':'))}" for k, v in aus["cities"].items()))
        f.write("\n}}\n")
    os.replace(OUT + ".neu", OUT)
    print("neue Reiseziele:", len(neu))


if __name__ == "__main__":
    main()
