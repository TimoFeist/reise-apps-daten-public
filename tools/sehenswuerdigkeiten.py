"""Sehenswürdigkeiten je Stadt aus Wikidata (CC0) und OpenStreetMap (ODbL), sortiert nach Kategorien.

Nur Orte, zu denen Touristen wirklich gehen: Wikidata-Objekte mit mehreren Wikipedia-Artikeln (Bekanntheit), dazu
aus OpenStreetMap alle Freizeitparks, Zoos, Aquarien und Wasserparks, wenn eine OSM-Datei vorliegt (siehe osm_welt). Freizeitparks, Zoos, Aquarien und Wasserparks werden bis 40 km
um die Stadt vollständig gesucht; ohne Wikipedia-Artikel bleiben sie nur, wenn ihre eigene Webseite erreichbar ist.
Geschlossene Orte (Wikidata P576/P3999, OSM disused/abandoned) fallen heraus.

Ergebnis info/sehenswuerdigkeiten.json (CC0, mit OSM-Daten eigene Datenbank unter ODbL):
{"_quelle", "_lizenz", "_stand", "kategorien": [...], "cities": {"CC|Stadt": [{"n", "de", "k", "ll", "p", "web", "wd", "osm"}]}}
n = Name (englisch, sonst Ortsname), de = deutscher Name (nur wenn anders), k = Kategorie, ll = [Breite, Länge],
p = Bekanntheit (Zahl der Wikipedia-Artikel), web = Webseite, wd = Wikidata-ID, osm = OSM-Objekt (n/w/r + Nummer).
merge_raw.py (add_sights) hängt die Liste als "sights" an die Städte in data.json.

Aufruf: python3 tools/sehenswuerdigkeiten.py [Anzahl Städte | ISO|Stadt ...]   (ohne Angabe: alle, die älter als
90 Tage sind; Zwischenstände in .cache/sehens/, ein Abbruch verliert nichts)   © 2026 Timo Feist
"""
import datetime, json, math, os, re, sys, time, urllib.error, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
import threading

LOCK = threading.Lock()

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(HERE, "info", "sehenswuerdigkeiten.json")
CACHE = os.path.join(HERE, ".cache", "sehens")
UA = "LocalAppFinder-Daten/1.0 (+https://localappfinder.uk)"
WD = "https://query.wikidata.org/sparql"
R_STADT, R_WEIT = 10, 40  # km
TAGE = 90
today = datetime.date.today()

# Kategorie -> Wikidata-Oberklassen (alle IDs per Abfrage geprüft). Reihenfolge = Vorrang, wenn mehrere passen.
KATS = [
    ("freizeitpark", ["Q194195", "Q2416723", "Q740326"]),          # Vergnügungs-, Themen-, Wasserpark
    ("zoo", ["Q43501", "Q2281788", "Q1711697", "Q642682"]),        # Zoo, Aquarium, Wildpark, Safaripark
    ("museum", ["Q33506", "Q207694", "Q1007870", "Q2087181"]),     # Museum, Kunstmuseum, Galerie, Hausmuseum
    ("park", ["Q22698", "Q167346", "Q1107656", "Q46169"]),         # Park, botanischer Garten, Garten, Nationalpark
    ("schloss", ["Q23413", "Q16560", "Q57821", "Q1785071", "Q751876"]),  # Burg, Palast, Befestigung, Fort, Château
    ("religion", ["Q16970", "Q2977", "Q32815", "Q44539", "Q34627", "Q44613", "Q845945", "Q5393308"]),
    ("historisch", ["Q839954", "Q109607", "Q54831", "Q15243209"]),  # Ausgrabung, Ruine, Amphitheater, Altstadt
    ("aussicht", ["Q6017969", "Q1440300", "Q202570"]),             # Aussichtspunkt, -turm, Riesenrad
    ("natur", ["Q40080", "Q34038", "Q35509"]),                     # Strand, Wasserfall, Höhle
    ("platz", ["Q174782", "Q330284", "Q132510"]),                  # Platz, Marktplatz, Markt
    ("kultur", ["Q24354", "Q153562", "Q1060829"]),                 # Theater, Oper, Konzerthaus
    ("stadion", ["Q483110"]),
    ("wahrzeichen", ["Q570116", "Q2319498", "Q4895393", "Q4989906", "Q12518", "Q179700", "Q39715"]),
]
KAT_NAMEN = [k for k, _ in KATS]
# Nie aufnehmen (direkte Art P31): Hotels (außer weltbekannten, siehe BEKANNT), Listenartikel. Orte selbst fallen über
# die Einwohnerzahl (P1082) heraus; über Oberklassen geht das nicht, Burgen hängen in Wikidata auch unter „Siedlung“.
AUS = {"Q27686", "Q13406463"}
# Bauwerke ohne eigene Kategorie zählen als Wahrzeichen, wenn sie sehr bekannt sind (Burj Khalifa, Burj Al Arab)
BAU = ["Q811979", "Q41176"]  # Bauwerk, Gebäude
# ... aber nie Flughäfen, Hochschulen und Bildungseinrichtungen, Rennstrecken, Krankenhäuser, Forschungsinstitute
NEIN = ["Q1248784", "Q2385804", "Q1777138", "Q16917", "Q31855"]
BEKANNT = 30
P_PARK = 15  # Freizeitparks/Zoos ab so vielen Wikipedia-Artikeln ohne Webseitenprüfung (manche Seiten sperren Abrufe)
R_FERN, P_FERN = 20, 50  # sehr bekannte Orte (>= 50 Wikipedia-Artikel) bis 20 km, Stadtmittelpunkte sind nicht immer mittig
# Höchstzahl je Kategorie (die bekanntesten), Freizeitparks und Zoos immer alle
MAX = {"museum": 40, "park": 25, "schloss": 20, "religion": 20, "historisch": 15, "aussicht": 10, "natur": 15,
       "platz": 15, "kultur": 15, "stadion": 5, "wahrzeichen": 30}
WEIT = {"freizeitpark", "zoo"}
# Mindestzahl Wikipedia-Artikel je Kategorie (Freizeitparks/Zoos: siehe Webseitenprüfung)
MIN_P = {"freizeitpark": 0, "zoo": 0, "museum": 4, "park": 3, "schloss": 4, "religion": 6, "historisch": 3,
         "aussicht": 3, "natur": 3, "platz": 6, "kultur": 6, "stadion": 25, "wahrzeichen": 5}
UNESCO = "Q9259"  # Welterbe (P1435): zählt immer, Kategorie notfalls „wahrzeichen“
MIN_HA = 2  # Freizeitparks/Zoos nur aus OSM (ohne Wikipedia): Fläche mindestens 2 ha, Punkte zählen nicht
OSM_KAT = [  # (Schlüssel, Wert) -> Kategorie
    ("tourism", "theme_park", "freizeitpark"), ("leisure", "water_park", "freizeitpark"),
    ("tourism", "zoo", "zoo"), ("tourism", "aquarium", "zoo"),
    ("tourism", "museum", "museum"), ("tourism", "gallery", "museum"),
    ("leisure", "park", "park"), ("leisure", "garden", "park"),
    ("historic", "castle", "schloss"), ("historic", "fort", "schloss"),
    ("historic", "ruins", "historisch"), ("historic", "archaeological_site", "historisch"),
    ("historic", "city_gate", "wahrzeichen"), ("historic", "monument", "wahrzeichen"),
    ("tourism", "viewpoint", "aussicht"), ("natural", "beach", "natur"),
    ("tourism", "attraction", "wahrzeichen"),
]


def abruf(url, data=None, hdr=None, timeout=120):
    req = urllib.request.Request(url, data=data, headers=dict({"User-Agent": UA}, **(hdr or {})))
    return urllib.request.urlopen(req, timeout=timeout).read()


def sparql(q):
    for v in range(5):
        try:
            r = abruf(WD, urllib.parse.urlencode({"query": q}).encode(), {"Accept": "application/sparql-results+json"})
            return json.loads(r.decode("utf-8"))["results"]["bindings"]
        except urllib.error.HTTPError as ex:
            if ex.code not in (429, 500, 502, 503, 504) or v == 4:
                raise
            time.sleep(int(ex.headers.get("Retry-After") or 20 * (v + 1)))
        except (urllib.error.URLError, TimeoutError):
            if v == 4:
                raise
            time.sleep(20 * (v + 1))


def qid(u):
    return u.rsplit("/", 1)[1]


def punkt(wkt):
    m = re.match(r"Point\(([-\d.eE]+) ([-\d.eE]+)\)", wkt)
    return [round(float(m.group(2)), 5), round(float(m.group(1)), 5)] if m else None


def abstand(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


def norm(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


# ---------- Typen -> Kategorie (mit Zwischenspeicher, Oberklassen über P279*)
TYP_DATEI = os.path.join(CACHE, "_typen.json")
os.makedirs(CACHE, exist_ok=True)
typen = json.load(open(TYP_DATEI, encoding="utf-8")) if os.path.exists(TYP_DATEI) else {}
WURZEL = dict({q: k for k, qs in KATS for q in qs}, **{q: "_bau" for q in BAU}, **{q: "_nein" for q in NEIN})


def typen_aufloesen(ids):
    with LOCK:  # mehrere Städte laufen gleichzeitig
        _typen_aufloesen(ids)


def _typen_aufloesen(ids):
    neu = sorted({t for t in ids if t not in typen})
    for k in range(0, len(neu), 150):
        teil = neu[k:k + 150]
        for t in teil:
            typen[t] = []
        werte = " ".join("wd:" + t for t in teil)
        # alle Oberklassen holen und hier mit den Wurzeln abgleichen (zehnmal schneller als die Wurzeln in der Abfrage)
        for b in sparql("SELECT DISTINCT ?t ?r WHERE { VALUES ?t { %s } ?t wdt:P279* ?r }" % werte):
            r = qid(b["r"]["value"])
            if r in WURZEL:
                typen[qid(b["t"]["value"])].append(WURZEL[r])
    if neu:
        json.dump(typen, open(TYP_DATEI, "w", encoding="utf-8"))


def kategorie(kats):
    for k in KAT_NAMEN:
        if k in kats:
            return k
    return None


# Alle Unterklassen von Freizeitpark/Zoo, damit die 40-km-Suche ohne teure Pfadabfrage auskommt
WEIT_DATEI = os.path.join(CACHE, "_weit.json")
if os.path.exists(WEIT_DATEI):
    WEIT_TYPEN = json.load(open(WEIT_DATEI, encoding="utf-8"))
else:
    wurzeln = " ".join("wd:" + q for k, qs in KATS if k in WEIT for q in qs)
    WEIT_TYPEN = sorted({qid(b["t"]["value"]) for b in sparql("SELECT DISTINCT ?t WHERE { VALUES ?r { %s } ?t wdt:P279* ?r }" % wurzeln)})
    json.dump(WEIT_TYPEN, open(WEIT_DATEI, "w", encoding="utf-8"))


WD_WELT = os.path.join(CACHE, "_wd_welt.json")
_WD_WELT = None
FELDER = """?i wikibase:sitelinks ?sl . OPTIONAL { ?i wdt:P856 ?web } OPTIONAL { ?i wdt:P195 ?slg } OPTIONAL { ?i wdt:P1082 ?einw } OPTIONAL { ?i wdt:P576 ?ende } OPTIONAL { ?i wdt:P3999 ?zu }
      OPTIONAL { ?i wdt:P1435 ?erbe FILTER(?erbe = wd:%s) }
      OPTIONAL { ?i rdfs:label ?en FILTER(lang(?en)="en") } OPTIONAL { ?i rdfs:label ?de FILTER(lang(?de)="de") }
      OPTIONAL { ?i rdfs:label ?mul FILTER(lang(?mul)="mul") }""" % UNESCO


def sammeln(rows, roh):
    for b in rows:
        q = qid(b["i"]["value"])
        e = roh.setdefault(q, {"wd": q, "t": [], "ll": punkt(b["c"]["value"]), "p": int(b["sl"]["value"]),
                               "zu": False, "erbe": False, "web": "", "en": "", "de": "", "mul": ""})
        t = qid(b["t"]["value"])
        if t not in e["t"]:
            e["t"].append(t)
        e["zu"] |= "ende" in b or "zu" in b or "slg" in b or "einw" in b  # geschlossen, Kunstwerk in Sammlung, Ort selbst
        e["erbe"] |= "erbe" in b
        for f in ("web", "en", "de", "mul"):
            if f in b and not e[f]:
                e[f] = b[f]["value"]
    return roh


def wd_welt():
    """Alle Freizeitparks, Zoos, Aquarien usw. weltweit aus Wikidata (je 8 Typen eine Abfrage), 30 Tage gemerkt."""
    global _WD_WELT
    if _WD_WELT is None:
        if os.path.exists(WD_WELT) and time.time() - os.path.getmtime(WD_WELT) < 30 * 86400:
            _WD_WELT = json.load(open(WD_WELT, encoding="utf-8"))
        else:
            roh = {}
            for k in range(0, len(WEIT_TYPEN), 8):
                werte = " ".join("wd:" + t for t in WEIT_TYPEN[k:k + 8])
                sammeln(sparql("SELECT ?i ?c ?sl ?t ?web ?ende ?zu ?erbe ?slg ?einw ?en ?de ?mul WHERE { VALUES ?t { %s } ?i wdt:P31 ?t ; wdt:P625 ?c . %s }"
                               % (werte, FELDER)), roh)
            _WD_WELT = [e for e in roh.values() if e["ll"]]
            json.dump(_WD_WELT, open(WD_WELT, "w", encoding="utf-8"), ensure_ascii=False)
    return _WD_WELT


def wikidata(ll):
    """Objekte im Umkreis: Stadt (10 km, mit Wikipedia-Artikeln) und Freizeitparks/Zoos (40 km, alle, aus der Weltliste)."""
    mitte = 'bd:serviceParam wikibase:center "Point(%s %s)"^^geo:wktLiteral' % (ll[1], ll[0])
    q1 = """SELECT ?i ?c ?sl ?t ?web ?ende ?zu ?erbe ?slg ?einw ?en ?de ?mul WHERE {
      SERVICE wikibase:around { ?i wdt:P625 ?c . %s . bd:serviceParam wikibase:radius "%d" . }
      ?i wikibase:sitelinks ?sl0 . FILTER(?sl0 >= 3) ?i wdt:P31 ?t . %s }""" % (mitte, R_STADT, FELDER)
    q3 = """SELECT ?i ?c ?sl ?t ?web ?ende ?zu ?erbe ?slg ?einw ?en ?de ?mul WHERE {
      SERVICE wikibase:around { ?i wdt:P625 ?c . %s . bd:serviceParam wikibase:radius "%d" . }
      ?i wikibase:sitelinks ?sl0 . FILTER(?sl0 >= %d) ?i wdt:P31 ?t . %s }""" % (mitte, R_FERN, P_FERN, FELDER)
    roh = sammeln(sparql(q1) + sparql(q3), {})
    for e in wd_welt():
        if e["wd"] not in roh and abs(e["ll"][0] - ll[0]) < 0.4 and abstand(ll, e["ll"]) <= R_WEIT:
            roh[e["wd"]] = dict(e, t=list(e["t"]))
    return roh


OSM_WELT = os.path.join(CACHE, "_osm_welt.json")


def osm_welt():
    """Freizeitparks, Zoos, Aquarien und Wasserparks weltweit aus OpenStreetMap, nur aus einer vorhandenen Datei
    (.cache/sehens/_osm_welt.json, Liste der Overpass-Elemente mit center, bounds, tags). Das Werkzeug fragt Overpass
    nie selbst ab: große Abfragen haben am 11.12.2026 zu einer Sperre bei overpass-api.de geführt. Fehlt die Datei,
    bleibt es bei Wikidata."""
    if os.path.exists(OSM_WELT):
        return json.load(open(OSM_WELT, encoding="utf-8"))
    return []


_WELT = None


def osm(ll):
    """Freizeitparks, Zoos, Aquarien und Wasserparks bis 40 km um die Stadt aus OpenStreetMap."""
    global _WELT
    if _WELT is None:
        _WELT = osm_welt()
    aus = []
    for el in _WELT:
        c = el.get("center") or {"lat": el.get("lat"), "lon": el.get("lon")}
        if c.get("lat") is None or abs(c["lat"] - ll[0]) > 0.4 or abstand(ll, [c["lat"], c["lon"]]) > R_WEIT:
            continue
        tg = el.get("tags", {})
        if any(k.startswith(("disused", "abandoned", "was:", "removed")) for k in tg) or tg.get("opening_hours") == "closed":
            continue
        kat = next((k for a, b, k in OSM_KAT if tg.get(a) == b), None)
        if not kat:
            continue
        bb, ha = el.get("bounds"), 0
        if bb:
            hoehe = (bb["maxlat"] - bb["minlat"]) * 111.32
            breite = (bb["maxlon"] - bb["minlon"]) * 111.32 * math.cos(math.radians(c["lat"]))
            ha = hoehe * breite * 100 * 0.6  # Rechteck mal 0,6 als grobe Fläche in Hektar
        aus.append({"osm": el["type"][0] + str(el["id"]), "k": kat, "ha": ha, "ll": [round(c["lat"], 5), round(c["lon"], 5)],
                    "name": tg.get("name:en") or tg.get("name"), "de": tg.get("name:de", ""), "wd": tg.get("wikidata", "").strip(),
                    "wp": bool(tg.get("wikipedia")), "web": tg.get("website") or tg.get("contact:website") or ""})
    return aus


WEB_DATEI = os.path.join(CACHE, "_web.json")
WEB_OK = json.load(open(WEB_DATEI, encoding="utf-8")) if os.path.exists(WEB_DATEI) and time.time() - os.path.getmtime(WEB_DATEI) < 14 * 86400 else {}


def webseite_lebt(url):
    if not url.startswith("http"):
        return False
    if url not in WEB_OK:
        ok = False
        for meth in ("HEAD", "GET"):
            try:
                req = urllib.request.Request(url, method=meth, headers={"User-Agent": "Mozilla/5.0 (LocalAppFinder-Daten)"})
                ok = urllib.request.urlopen(req, timeout=20).status < 400
            except urllib.error.HTTPError as ex:
                ok = ex.code in (401, 403, 429)  # Seite da, sperrt nur Abrufe
            except Exception:
                ok = False
            if ok:
                break
        WEB_OK[url] = ok
    return WEB_OK[url]


def zusatz_wd(ids):
    """Bekanntheit, Schließung und Namen für Wikidata-IDs, die nur über OSM kamen."""
    aus = {}
    for k in range(0, len(ids), 150):
        werte = " ".join("wd:" + q for q in ids[k:k + 150])
        for b in sparql("""SELECT ?i ?sl ?c ?ende ?zu ?en ?de WHERE { VALUES ?i { %s } ?i wikibase:sitelinks ?sl .
            OPTIONAL { ?i wdt:P625 ?c } OPTIONAL { ?i wdt:P576 ?ende } OPTIONAL { ?i wdt:P3999 ?zu }
            OPTIONAL { ?i rdfs:label ?en FILTER(lang(?en)="en") } OPTIONAL { ?i rdfs:label ?de FILTER(lang(?de)="de") } }""" % werte):
            q = qid(b["i"]["value"])
            e = aus.setdefault(q, {"p": int(b["sl"]["value"]), "zu": False, "en": "", "de": "", "ll": None})
            if "c" in b and not e["ll"]:
                e["ll"] = punkt(b["c"]["value"])
            e["zu"] |= "ende" in b or "zu" in b
            for f in ("en", "de"):
                if f in b and not e[f]:
                    e[f] = b[f]["value"]
    return aus


def stadt(ll):
    t0 = time.time()
    roh = wikidata(ll)
    t1 = time.time()
    typen_aufloesen({t for e in roh.values() for t in e["t"]})
    t2 = time.time()
    orte = {}
    for e in roh.values():
        wurzeln = {k for t in e["t"] for k in typen.get(t, [])}
        if set(e["t"]) & AUS and e["p"] < BEKANNT:
            continue
        kat = kategorie(wurzeln) or ("wahrzeichen" if e["erbe"] or ("_bau" in wurzeln and "_nein" not in wurzeln and e["p"] >= BEKANNT) else None)
        if not kat or e["zu"] or not e["ll"]:
            continue
        name = e["en"] or e["mul"] or e["de"]
        if not name or re.fullmatch(r"Q\d+", name):
            continue
        if kat not in WEIT and abstand(ll, e["ll"]) > (R_FERN if e["p"] >= P_FERN else R_STADT) + 0.5:
            continue
        if e["p"] < MIN_P[kat] and not e["erbe"]:
            continue
        orte[e["wd"]] = {"n": name, "de": e["de"] if e["de"] and e["de"] != name else "", "k": kat, "ll": e["ll"],
                         "p": e["p"], "web": e["web"], "wd": e["wd"], "osm": ""}
    t3 = time.time()
    o = osm(ll)
    t4 = time.time()
    fehlt = sorted({x["wd"] for x in o if re.fullmatch(r"Q\d+", x["wd"]) and x["wd"] not in orte and x["wd"] not in roh})
    extra = zusatz_wd(fehlt) if fehlt else {}
    for x in o:
        if x["wd"] in orte:  # schon aus Wikidata: OSM-Verweis und ggf. Webseite ergänzen
            orte[x["wd"]]["osm"] = x["osm"]
            orte[x["wd"]]["web"] = orte[x["wd"]]["web"] or x["web"]
            continue
        if x["wd"] in roh:  # in Wikidata geprüft und verworfen (geschlossen, andere Art, zu unbekannt)
            continue
        info = extra.get(x["wd"], {})
        if info.get("zu") or (info.get("ll") and abstand(info["ll"], x["ll"]) > 2):  # geschlossen oder falscher Verweis
            continue
        p = info.get("p", 0)
        if x["k"] in WEIT:
            if (p < 3 and x["ha"] < MIN_HA) or not webseite_lebt(x["web"]):
                continue
        elif p < MIN_P[x["k"]]:
            continue
        name = info.get("en") or x["name"]
        de = info.get("de") or x["de"]
        # Doppelte ohne Wikidata-Verweis: gleicher Name oder sehr nah mit gleicher Kategorie
        if any(norm(v["n"]) == norm(name) or (v["k"] == x["k"] and abstand(v["ll"], x["ll"]) < 0.1) for v in orte.values()):
            continue
        schluessel = x["wd"] or x["osm"]
        orte[schluessel] = {"n": name, "de": de if de and de != name else "", "k": x["k"], "ll": x["ll"], "p": p,
                            "web": x["web"], "wd": x["wd"] if re.fullmatch(r"Q\d+", x["wd"]) else "", "osm": x["osm"]}
    if os.environ.get("ZEIT"):
        print(f"  Wikidata {t1-t0:.0f}s, Typen {t2-t1:.0f}s, Prüfung {t3-t2:.0f}s, OSM {t4-t3:.0f}s, Rest {time.time()-t4:.0f}s", flush=True)
    # Freizeitparks und Zoos aus Wikidata: nur, wenn OSM den Park kennt oder die eigene Webseite antwortet (geschlossene
    # Parks haben meist beides nicht mehr)
    for q in [q for q, v in orte.items() if v["k"] in WEIT and v["p"] < P_PARK and not v["osm"] and not webseite_lebt(v["web"])]:
        del orte[q]
    liste = sorted(orte.values(), key=lambda v: (KAT_NAMEN.index(v["k"]), -v["p"], v["n"].lower()))
    zahl = {}
    liste = [v for v in liste if (zahl.__setitem__(v["k"], zahl.get(v["k"], 0) + 1) or zahl[v["k"]]) <= MAX.get(v["k"], 10 ** 6)]
    for e in liste:  # keine Gedankenstriche in den Namen (Bindestrich statt Halbgeviert-/Geviertstrich)
        for f in ("n", "de"):
            e[f] = e[f].replace("\u2013", "-").replace("\u2014", "-")
    return [{k: v for k, v in e.items() if v not in ("", None)} for e in liste]


def main():
    koord = json.load(open(os.path.join(HERE, "info", "stadt-koordinaten.json"), encoding="utf-8"))["cities"]
    rz = os.path.join(HERE, "info", "reiseziele.json")  # beliebte Orte ohne eigene Apps (tools/reiseziele.py)
    if os.path.exists(rz):
        for k, v in json.load(open(rz, encoding="utf-8"))["cities"].items():
            koord.setdefault(k, v["ll"])
    alt = json.load(open(OUT, encoding="utf-8")) if os.path.exists(OUT) else {"cities": {}, "_geprueft": {}}
    geprueft = alt.get("_geprueft", {})
    args = sys.argv[1:]
    if args and not args[0].isdigit():
        wahl = [a for a in args if a in koord]
    else:
        offen = [k for k in koord if k not in geprueft or (today - datetime.date.fromisoformat(geprueft[k])).days >= TAGE]
        offen.sort(key=lambda k: geprueft.get(k, ""))
        wahl = offen[:int(args[0])] if args else offen
    print("Städte:", len(wahl), flush=True)
    # Webseiten aller Freizeitparks/Zoos im Umkreis vorab parallel prüfen (eine tote Seite kostet sonst bis zu 40 s)
    urls = sorted({e["web"] for e in wd_welt() + [{"web": x.get("tags", {}).get("website", ""), "ll": None} for x in osm_welt()]
                   if e.get("web") and e["web"] not in WEB_OK})
    if urls:
        with ThreadPoolExecutor(16) as ex:
            list(ex.map(webseite_lebt, urls))
        json.dump(WEB_OK, open(WEB_DATEI, "w", encoding="utf-8"))
        print("Webseiten geprüft:", len(urls), "davon erreichbar:", sum(WEB_OK[u] for u in urls), flush=True)
    def eine(k):
        zw = os.path.join(CACHE, re.sub(r"[^\w|-]", "_", k).replace("|", "__") + ".json")
        if os.path.exists(zw) and (time.time() - os.path.getmtime(zw)) < 20 * 86400:
            return k, json.load(open(zw, encoding="utf-8"))
        try:
            erg = stadt(koord[k])
        except Exception as ex:
            print(" Fehler", k, ex, flush=True)
            return k, None
        json.dump(erg, open(zw, "w", encoding="utf-8"), ensure_ascii=False)
        time.sleep(2)
        return k, erg

    # drei Städte gleichzeitig (Wikidata erlaubt bis zu fünf gleichzeitige Abfragen je Absender)
    with ThreadPoolExecutor(3) as ex:
        for n, (k, erg) in enumerate(ex.map(eine, wahl), 1):
            if erg is None:
                continue
            alt["cities"][k] = erg
            geprueft[k] = today.isoformat()
            if n % 20 == 0 or n == len(wahl):
                schreiben(alt, geprueft)
                with LOCK:
                    json.dump(dict(WEB_OK), open(WEB_DATEI, "w", encoding="utf-8"))
                print(f" {n}/{len(wahl)} {k}: {len(erg)}", flush=True)


def schreiben(alt, geprueft):
    mit_osm = any(e.get("osm") for v in alt["cities"].values() for e in v)
    aus = {"_quelle": "Wikidata (CC0) und OpenStreetMap (© OpenStreetMap-Mitwirkende)" if mit_osm else "Wikidata (CC0)",
           "_lizenz": "Open Database License (ODbL) 1.0, https://opendatacommons.org/licenses/odbl/1-0/" if mit_osm
           else "CC0 1.0, https://creativecommons.org/publicdomain/zero/1.0/",
           "_stand": today.isoformat(), "kategorien": KAT_NAMEN, "_geprueft": dict(sorted(geprueft.items())),
           "cities": dict(sorted(alt["cities"].items()))}
    tmp = OUT + ".neu"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write("{\n")
        teile = [f"{json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}" for k, v in aus.items() if k != "cities"]
        f.write(",\n".join(teile) + ',\n"cities": {\n')
        f.write(",\n".join(f"{json.dumps(k, ensure_ascii=False)}: {json.dumps(v, ensure_ascii=False, separators=(',', ':'))}"
                           for k, v in aus["cities"].items()))
        f.write("\n}}\n")
    os.replace(tmp, OUT)


if __name__ == "__main__":
    main()
