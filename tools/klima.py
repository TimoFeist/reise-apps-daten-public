#!/usr/bin/env python3
# © 2026 Timo Feist. Alle Rechte vorbehalten.
"""Durchschnittswetter je Monat für jedes Land (Hauptstadt) und jede Stadt, mit Ausfallsicherung.

Quellen je Ort, die erste gültige gewinnt:
  1. Messstation (NOAA GHCN-Daily, gemeinfrei, https://www.ncei.noaa.gov): nächste Station bis 30 km,
     Höhenunterschied bis 200 m, TMAX/TMIN/PRCP für genug Jahre. Echte Messwerte, am zuverlässigsten.
     Gegenprobe mit NASA POWER: weicht die Station im Jahresmittel um mehr als 5 °C ab, nächste Station.
  2. NASA POWER (MERRA-2, https://power.larc.nasa.gov), Temperatur auf die Höhe des Ortes umgerechnet
     (6,5 °C je 1000 m), weil eine Gitterzelle Berg und Tal mittelt.
  3. ERA5 über Open-Meteo (https://open-meteo.com, CC BY 4.0), nur wenn NASA POWER ausfällt.
  4. Bisheriger Wert aus info/klima.json (wird nie gelöscht, nur ersetzt).
Jedes Ergebnis wird auf Plausibilität geprüft. Zeitraum 2011 bis 2025, je Monat: hi/lo mittlere
Tageshöchst- und Tiefsttemperatur (°C), mm Niederschlag im Monat, rt Tage mit mindestens 1 mm.
Höhe des Ortes: Open-Meteo Elevation (Copernicus DEM). Hauptstädte: Wikidata (CC0).

Aufruf: python3 tools/klima.py           (nur neue, verschobene oder noch nicht geprüfte Orte)
        python3 tools/klima.py --alle    (alles neu, etwa einmal im Jahr)
Zwischenstände in .cache/klima/ (nicht im Git). Ergebnis: info/klima.json.
"""
import collections, json, math, os, sys, threading, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(HERE, "info", "klima.json")
CACHE = os.path.join(HERE, ".cache", "klima")
VON, BIS = 2011, 2025
UA = "LaenderInfoScript/1.0 (python-urllib)"
LOCK = threading.Lock()


def hole(url, tries=4, roh=False):
    for i in range(tries):
        try:
            r = urllib.request.Request(url, headers={"User-Agent": UA})
            b = urllib.request.urlopen(r, timeout=120).read()
            return b if roh else json.loads(b)
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(5 * (i + 1))


class Cache:
    def __init__(self, name):
        self.p = os.path.join(CACHE, name + ".json")
        self.d = json.load(open(self.p, encoding="utf-8")) if os.path.exists(self.p) else {}

    def get(self, k):
        return self.d.get(k)

    def put(self, k, v):
        with LOCK:
            self.d[k] = v

    def save(self):
        with LOCK:
            tmp = self.p + ".neu"
            json.dump(self.d, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
            os.replace(tmp, self.p)


def plausibel(k):
    try:
        if not all(len(k[x]) == 12 for x in ("hi", "lo", "mm", "rt")):
            return False
        for m in range(12):
            if not (-70 <= k["lo"][m] <= k["hi"][m] <= 60): return False
            if not (0 <= k["mm"][m] <= 3000 and 0 <= k["rt"][m] <= 31): return False
        return True
    except Exception:
        return False


def monate(tage, min_jahre=8, min_tage=20):
    """tage: {"JJJJMMTT" oder "JJJJ-MM-TT": (hi, lo, mm)} -> Monatsmittel oder None, wenn zu lückenhaft."""
    hi, lo, pr = (collections.defaultdict(list) for _ in range(3))
    for tag, (a, b, c) in tage.items():
        t = tag.replace("-", "")
        j, m = int(t[:4]), int(t[4:6])
        if a is not None: hi[(j, m)].append(a)
        if b is not None: lo[(j, m)].append(b)
        if c is not None: pr[(j, m)].append(c)
    out = {"hi": [], "lo": [], "mm": [], "rt": []}
    for m in range(1, 13):
        lang = lambda j: 31 if m in (1, 3, 5, 7, 8, 10, 12) else 30 if m != 2 else (29 if j % 4 == 0 else 28)
        jh = [sum(hi[(j, m)]) / len(hi[(j, m)]) for j in range(VON, BIS + 1) if len(hi[(j, m)]) >= min_tage]
        jl = [sum(lo[(j, m)]) / len(lo[(j, m)]) for j in range(VON, BIS + 1) if len(lo[(j, m)]) >= min_tage]
        # Niederschlag: nur fast vollständige Monate, auf volle Monatslänge hochgerechnet
        jp = [(sum(pr[(j, m)]) * lang(j) / len(pr[(j, m)]), sum(1 for v in pr[(j, m)] if v >= 1) * lang(j) / len(pr[(j, m)]))
              for j in range(VON, BIS + 1) if len(pr[(j, m)]) >= min_tage]
        if len(jh) < min_jahre or len(jl) < min_jahre or len(jp) < min_jahre:
            return None
        out["hi"].append(round(sum(jh) / len(jh), 1))
        out["lo"].append(round(sum(jl) / len(jl), 1))
        out["mm"].append(round(sum(x[0] for x in jp) / len(jp)))
        out["rt"].append(round(sum(x[1] for x in jp) / len(jp)))
    return out


def hoehen_korr(k, dh):
    """Temperatur von einer um dh Meter höheren Quelle auf den Ort umrechnen (6,5 °C je 1000 m)."""
    if k is None or abs(dh) < 100:
        return k
    d = dh * 0.0065
    k = dict(k)
    k["hi"] = [round(v + d, 1) for v in k["hi"]]
    k["lo"] = [round(v + d, 1) for v in k["lo"]]
    return k


# ---------- Quelle: NASA POWER ----------
def nasa(lat, lon):
    u = ("https://power.larc.nasa.gov/api/temporal/daily/point?parameters=T2M_MAX,T2M_MIN,PRECTOTCORR"
         "&community=RE&longitude=%s&latitude=%s&start=%d0101&end=%d1231&format=JSON" % (lon, lat, VON, BIS))
    d = hole(u)
    p = d["properties"]["parameter"]
    f = lambda v: None if v == -999 else v
    tage = {t: (f(p["T2M_MAX"].get(t, -999)), f(p["T2M_MIN"].get(t, -999)), f(p["PRECTOTCORR"].get(t, -999))) for t in p["T2M_MAX"]}
    k = monate(tage, 12, 25)
    if k is not None:
        k["h"] = round(d["geometry"]["coordinates"][2])
    return k


def nasa_hoehe(lat, lon):
    d = hole("https://power.larc.nasa.gov/api/temporal/daily/point?parameters=T2M_MAX&community=RE"
             "&longitude=%s&latitude=%s&start=20240101&end=20240102&format=JSON" % (lon, lat))
    return round(d["geometry"]["coordinates"][2])


# ---------- Quelle: ERA5 über Open-Meteo ----------
def era5(lat, lon):
    u = ("https://archive-api.open-meteo.com/v1/archive?latitude=%s&longitude=%s&start_date=%d-01-01&end_date=%d-12-31"
         "&daily=temperature_2m_max,temperature_2m_min,precipitation_sum&timezone=auto" % (lat, lon, VON, BIS))
    d = hole(u)
    dd = d["daily"]
    tage = {t: (dd["temperature_2m_max"][i], dd["temperature_2m_min"][i], dd["precipitation_sum"][i]) for i, t in enumerate(dd["time"])}
    k = monate(tage, 12, 25)
    if k is not None:
        k["h"] = round(d.get("elevation", 0))
    return k


# ---------- Quelle: Messstation NOAA GHCN-Daily ----------
STATIONEN = None


def stationen():
    """GHCN-Stationen mit TMAX, TMIN und PRCP im Zeitraum: id -> (lat, lon, höhe, name)."""
    global STATIONEN
    if STATIONEN is not None:
        return STATIONEN
    os.makedirs(CACHE, exist_ok=True)

    def datei(n):
        p = os.path.join(CACHE, n)
        if not os.path.exists(p) or time.time() - os.path.getmtime(p) > 30 * 86400:
            try:
                open(p + ".neu", "wb").write(hole("https://www.ncei.noaa.gov/pub/data/ghcn/daily/" + n, roh=True))
                os.replace(p + ".neu", p)
            except Exception as e:
                print("NOAA-Liste", n, "nicht abrufbar:", e, flush=True)
                if not os.path.exists(p):
                    return []
        return open(p, encoding="latin-1").read().splitlines()

    inv = collections.defaultdict(dict)
    for z in datei("ghcnd-inventory.txt"):
        try:
            sid, el, a, b = z[0:11], z[31:35], int(z[36:40]), int(z[41:45])
        except ValueError:
            continue
        if el in ("TMAX", "TMIN", "PRCP"):
            inv[sid][el] = (a, b)
    out = {}
    for z in datei("ghcnd-stations.txt"):
        sid = z[0:11]
        e = inv.get(sid, {})
        if len(e) == 3 and all(a <= VON + 3 and b >= BIS - 1 for a, b in e.values()):
            try:
                h = float(z[31:37])
            except ValueError:
                h = -999.9
            out[sid] = (float(z[12:20]), float(z[21:30]), None if h <= -999 else h, z[41:71].strip())
    STATIONEN = out
    return out


def km(a, b, c, d):
    r = math.radians
    x = math.sin(r(c - a) / 2) ** 2 + math.cos(r(a)) * math.cos(r(c)) * math.sin(r(d - b) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(x))


def kandidaten(lat, lon, h):
    l = []
    for sid, (a, b, sh, name) in stationen().items():
        if abs(a - lat) > 0.3 or abs(b - lon) > 0.3 / max(0.2, math.cos(math.radians(lat))):
            continue
        d = km(lat, lon, a, b)
        if d > 30:
            continue
        if h is not None and sh is not None and abs(sh - h) > 200:
            continue
        l.append((d, sid, sh, name))
    return sorted(l)[:4]


def station(sid):
    u = ("https://www.ncei.noaa.gov/access/services/data/v1?dataset=daily-summaries&stations=%s"
         "&startDate=%d-01-01&endDate=%d-12-31&dataTypes=TMAX,TMIN,PRCP&format=json&units=metric" % (sid, VON, BIS))
    f = lambda v: None if v in (None, "") else float(v)
    tage = {r["DATE"]: (f(r.get("TMAX")), f(r.get("TMIN")), f(r.get("PRCP"))) for r in hole(u)}
    return monate(tage, 8, 20)


# ---------- Höhe der Orte ----------
def hoehen(punkte, cache):
    fehlt = sorted({p for p in punkte if cache.get("%s,%s" % p) is None})
    for i in range(0, len(fehlt), 100):
        teil = fehlt[i:i + 100]
        for versuch in range(3):
            try:
                d = hole("https://api.open-meteo.com/v1/elevation?latitude=%s&longitude=%s" % (
                    ",".join(str(p[0]) for p in teil), ",".join(str(p[1]) for p in teil)))
                for p, h in zip(teil, d["elevation"]):
                    cache.put("%s,%s" % p, h)
                break
            except Exception as e:
                print("Höhe nicht abrufbar:", e, flush=True)
                time.sleep(60)
        time.sleep(3)


def hauptstaedte():
    q = """SELECT ?iso ?lat ?lon ?name WHERE {
  ?c wdt:P297 ?iso; wdt:P36 ?cap.
  ?cap p:P625/psv:P625 ?k. ?k wikibase:geoLatitude ?lat; wikibase:geoLongitude ?lon.
  OPTIONAL { ?cap rdfs:label ?name. FILTER(LANG(?name) = "en") }
}"""
    d = hole("https://query.wikidata.org/sparql?format=json&query=" + urllib.parse.quote(q))
    out = {}
    for b in d["results"]["bindings"]:
        iso = b["iso"]["value"].upper()
        if iso not in out:
            out[iso] = (round(float(b["lat"]["value"]), 4), round(float(b["lon"]["value"]), 4), b.get("name", {}).get("value", ""))
    return out


def main():
    alle = "--alle" in sys.argv
    os.makedirs(CACHE, exist_ok=True)
    alt = json.load(open(OUT, encoding="utf-8")).get("orte", {}) if os.path.exists(OUT) else {}
    c_nasa, c_st, c_era, c_h = Cache("nasa"), Cache("station"), Cache("era5"), Cache("hoehe")
    if alle:
        c_nasa.d, c_st.d, c_era.d = {}, {}, {}
    else:
        # Ältere Läufe ohne Quellenangabe waren reine NASA-POWER-Werte: als Zwischenstand übernehmen
        for k in alt.values():
            pk = "%s,%s" % (k["lat"], k["lon"])
            if "q" not in k and c_nasa.get(pk) is None:
                c_nasa.put(pk, {x: k[x] for x in ("hi", "lo", "mm", "rt")})
    data = json.load(open(os.path.join(HERE, "data.json"), encoding="utf-8"))
    geo = json.load(open(os.path.join(HERE, "info", "stadt-koordinaten.json"), encoding="utf-8")).get("cities", {})
    cp = os.path.join(CACHE, "hauptstaedte.json")
    try:
        caps = hauptstaedte()
        json.dump(caps, open(cp, "w", encoding="utf-8"), ensure_ascii=False)
    except Exception as e:
        print("Wikidata nicht abrufbar, nehme letzten Stand:", e, flush=True)
        caps = {a: tuple(b) for a, b in json.load(open(cp, encoding="utf-8")).items()} if os.path.exists(cp) else {}
    ziele = []
    for c in data["countries"]:
        cc = c["code"]
        if cc in ("WW", "ALL"):
            continue
        if cc in caps:
            ziele.append((cc, caps[cc][0], caps[cc][1], caps[cc][2]))
        elif cc in alt:
            k = alt[cc]; ziele.append((cc, k["lat"], k["lon"], k.get("ort", "")))
        for ci in c.get("cities", []):
            ll = geo.get(cc + "|" + ci["name"])
            if ll:
                ziele.append((cc + "|" + ci["name"], ll[0], ll[1], ci["name"]))
    hoehen([(z[1], z[2]) for z in ziele], c_h)
    c_h.save()
    stationen()
    print(len(ziele), "Orte,", len(STATIONEN), "geeignete Messstationen", flush=True)

    def eins(z):
        key, lat, lon, name = z
        pk = "%s,%s" % (lat, lon)
        h = c_h.get(pk)
        log = []
        # NASA POWER: immer, auch als Gegenprobe für die Station
        n = c_nasa.get(pk)
        if n is None:
            try:
                n = nasa(lat, lon)
                if n is not None:
                    c_nasa.put(pk, n)
            except Exception as e:
                log.append("NASA: %s" % e)
        if n is not None and "h" not in n:
            try:
                n = dict(n, h=nasa_hoehe(lat, lon)); c_nasa.put(pk, n)
            except Exception as e:
                log.append("NASA-Höhe: %s" % e)
        n_k = hoehen_korr(n, n["h"] - h) if (n and h is not None and "h" in n) else n
        if n_k is not None and not plausibel(n_k):
            log.append("NASA unplausibel"); n_k = None
        # Messstation
        wahl = None
        for d, sid, sh, sname in kandidaten(lat, lon, h):
            s = c_st.get(sid)
            if s is None:
                try:
                    s = station(sid) or {}
                except Exception as e:
                    log.append("Station %s: %s" % (sid, e)); continue
                c_st.put(sid, s)
            if not s:
                continue
            s_k = hoehen_korr(s, sh - h) if (sh is not None and h is not None) else s
            if not plausibel(s_k):
                log.append("Station %s unplausibel" % sid); continue
            if n_k is not None:
                ds = abs(sum(s_k["hi"]) - sum(n_k["hi"])) / 12 + abs(sum(s_k["lo"]) - sum(n_k["lo"])) / 12
                if ds > 10:
                    log.append("Station %s weicht ab (%.1f °C)" % (sid, ds / 2)); continue
            wahl = dict({x: s_k[x] for x in ("hi", "lo", "mm", "rt")}, q="station", st=sname.title(), sid=sid, km=round(d, 1))
            break
        if wahl is None and n_k is not None:
            wahl = dict({x: n_k[x] for x in ("hi", "lo", "mm", "rt")}, q="nasa")
        if wahl is None:
            e5 = c_era.get(pk)
            if e5 is None:
                try:
                    e5 = era5(lat, lon)
                    if e5 is not None:
                        c_era.put(pk, e5)
                except Exception as e:
                    log.append("ERA5: %s" % e)
            e5_k = hoehen_korr(e5, e5["h"] - h) if (e5 and h is not None) else e5
            if e5_k is not None and plausibel(e5_k):
                wahl = dict({x: e5_k[x] for x in ("hi", "lo", "mm", "rt")}, q="era5")
        if wahl is None and key in alt and plausibel(alt[key]):
            wahl = dict(alt[key]); log.append("alter Wert bleibt")
        if wahl is not None:
            wahl.update({"lat": lat, "lon": lon})
            if h is not None:
                wahl["h"] = round(h)  # Höhe des Ortes; fehlt sie, wird der Ort beim nächsten Lauf neu gerechnet
            if "|" not in key and name:
                wahl["ort"] = name
        return key, wahl, log

    offen = [z for z in ziele if alle or z[0] not in alt or alt[z[0]].get("q") is None or alt[z[0]].get("h") is None
             or alt[z[0]].get("lat") != z[1] or alt[z[0]].get("lon") != z[2]]
    print(len(offen), "Orte zu rechnen", flush=True)
    orte = dict(alt)
    zahl = collections.Counter()
    n = 0
    with ThreadPoolExecutor(4) as ex:  # die Dienste vertragen wenige gleichzeitige Abfragen
        for key, wahl, log in ex.map(eins, offen):
            if log:
                print(key, "|", "; ".join(log), flush=True)
            if wahl is None:
                zahl["ohne"] += 1; continue
            orte[key] = wahl
            zahl[wahl.get("q", "alt")] += 1
            n += 1
            if n % 25 == 0:
                speichern(orte); c_nasa.save(); c_st.save(); c_era.save()
                print(n, "Orte …", dict(zahl), flush=True)
    gueltig = {z[0] for z in ziele}
    orte = {k: v for k, v in orte.items() if k in gueltig}
    speichern(orte); c_nasa.save(); c_st.save(); c_era.save()
    print("fertig:", n, "neu,", len(orte), "gesamt,", dict(zahl), flush=True)


def speichern(orte):
    out = {"_quelle": "Je Ort die zuverlässigste verfügbare Quelle (Feld q): station = Messstation NOAA GHCN-Daily (gemeinfrei), "
                      "nasa = NASA POWER (MERRA-2) auf die Ortshöhe umgerechnet, era5 = ERA5 über Open-Meteo (CC BY 4.0). "
                      "Tageswerte %d bis %d, daraus Monatsmittel. Hauptstädte aus Wikidata (CC0)." % (VON, BIS),
           "_stand": time.strftime("%Y-%m-%d"), "von": VON, "bis": BIS, "orte": dict(sorted(orte.items()))}
    tmp = OUT + ".neu"
    json.dump(out, open(tmp, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, OUT)


if __name__ == "__main__":
    main()
