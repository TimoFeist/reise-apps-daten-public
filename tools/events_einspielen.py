#!/usr/bin/env python3
# © 2026 Timo Feist. Alle Rechte vorbehalten.
"""
Spielt allgemeine Veranstaltungen (z. B. Weihnachtsmärkte) aus Recherche-Dateien in info/events.json ein.

Eingabe: eine oder mehrere JSON-Listen mit Einträgen
  {"name", "city", "start", "end", "days"?, "url", "src", "place"?, "lat"?, "lon"?, "cc"? (Standard DE), "cat"? (Standard xmas),
   "state"? (Bundesland), "district"? (Landkreis), "municipality"? (Gemeinde, wenn city ein Ortsteil ist)}
Nur Einträge mit festem Datum und Quelle werden übernommen. Fehlen Koordinaten, werden sie über die
Ortssuche von Open-Meteo (GeoNames) für die Stadt geholt und in info/events-orte.json gemerkt.
Gleicher Name + Stadt + cc ersetzt den alten Eintrag. Termine, die es schon als LGBTQ+-Termin in
info/prides.json gibt (gleiche Stadt, ähnlicher Name), werden nicht doppelt aufgenommen.

Aufruf:  python tools/events_einspielen.py datei1.json [datei2.json …]
         python tools/events_einspielen.py --faellig      (Vorjahres-Einträge, deren neue Termine noch fehlen, als JSON)
         python tools/events_einspielen.py --aufraeumen   (Einträge entfernen, die seit über 400 Tagen vorbei sind)
Vergangene Termine bleiben bis dahin stehen (merge_raw.py lässt sie in data.json weg): sie sind die
Startliste für die nächste Saison und werden durch den neuen Termin (gleicher Name + Stadt) ersetzt.
"""
import datetime as dt
import json
import os
import re
import sys
import time
import unicodedata
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ZIEL = os.path.join(HERE, "info", "events.json")
ORTE = os.path.join(HERE, "info", "events-orte.json")
ISO = re.compile(r"^\d{4}-\d{2}-\d{2}$")
# LGBTQ+-Veranstaltungen gehören nach info/prides.json, nicht in die Liste für alle
QUEER = re.compile(r"pink(?!-?m[üu]hle)|gay|queer|pride|lgbt|rosa |(?<!kita )(?<!kita \")regenbogen|rainbow|schwul|lesb|winterdays", re.I)


def norm(s):
    s = unicodedata.normalize("NFD", str(s or "").lower())
    return re.sub(r"[^a-z0-9]", "", "".join(c for c in s if not unicodedata.combining(c)).replace("ß", "ss"))


def lade(p, leer):
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else leer


def schreibe(p, d):
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
        f.write("\n")


KREISWORT = re.compile(r"landkreis|kreisfreiestadt|stadtkreis|kreis|stadt|regionalverband|region|stadteregion|staedteregion")


def kreis_norm(s):
    return KREISWORT.sub("", norm(s))


def passt(x, land, kreis, gemeinde):
    """Treffer der Ortssuche passt zu Bundesland / Landkreis / Gemeinde aus der Recherche."""
    if land and norm(land) not in norm(x.get("admin1")):
        return False
    if kreis:
        k = kreis_norm(kreis)
        if not k or not any(k and (k in kreis_norm(x.get(a)) or (kreis_norm(x.get(a)) and kreis_norm(x.get(a)) in k)) for a in ("admin2", "admin3", "admin4")):
            # kreisfreie Städte stehen oft ohne Kreis da: dann muss die Gemeinde selbst passen
            if not (k in norm(x.get("name")) or k in norm(x.get("admin4"))):
                return False
    if gemeinde and norm(gemeinde) not in (norm(x.get("admin4")) + norm(x.get("name"))):
        return False
    return True


def photon(q, cc, land, kreis, gemeinde):
    """Ausweich-Ortssuche über Photon (OpenStreetMap), nur mit passendem Bundesland/Landkreis."""
    such = " ".join(x for x in (q, gemeinde, re.sub(r"(?i)landkreis|kreis", "", kreis).strip()) if x)
    url = "https://photon.komoot.io/api/?" + urllib.parse.urlencode(
        [("q", such), ("lang", "de"), ("limit", "10"), ("layer", "city"), ("layer", "district"), ("layer", "locality")])
    try:
        r = json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "LocalAppFinder-Daten"}), timeout=20))
    except Exception as e:
        print("  Photon fehlgeschlagen:", q, e)
        return None
    time.sleep(0.5)
    for f in r.get("features", []):
        pr = f.get("properties", {})
        x = {"name": pr.get("name"), "admin1": pr.get("state"), "admin3": pr.get("county"), "admin4": pr.get("city")}
        if (pr.get("countrycode") or "").upper() == cc and norm(q.split("/")[0])[:6] in norm(pr.get("name")) and passt(x, land, kreis, ""):
            lon, lat = f["geometry"]["coordinates"]
            return [round(lat, 3), round(lon, 3)]
    return None


def geo(stadt, cc, orte, land="", kreis="", gemeinde=""):
    """Koordinaten für einen Ort. Mit Bundesland/Landkreis werden auch gleichnamige Dörfer sicher getrennt;
    ohne diese Angaben gewinnt der größte Ort des Namens (nur für Städte gedacht)."""
    key = "|".join([cc, land, kreis, stadt]) if (land or kreis) else cc + "|" + stadt
    if gemeinde:
        key += "|" + gemeinde
    if key in orte:
        return orte[key]
    q = re.sub(r"\s*\(.*?\)", "", stadt).replace(" a. d. ", " an der ").strip()
    treffer = []
    # erst der volle Name, dann ohne Zusatz („Lübbenau/Spreewald“, „Rottenburg am Neckar“), dann die Gemeinde
    namen = [q, q.split("/")[0].strip(), re.split(r" (?:am|an der|im|in der|ob der|o\. d\.|i\. ?d\.|bei) ", q)[0].strip()]
    if gemeinde:
        namen.append(gemeinde)
    for v in dict.fromkeys(namen):
        url = "https://geocoding-api.open-meteo.com/v1/search?" + urllib.parse.urlencode(
            {"name": v, "count": 100, "language": "de", "format": "json", "countryCode": cc})
        r = None
        for versuch in range(3):
            try:
                r = json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "LocalAppFinder-Daten"}), timeout=20))
                break
            except Exception as e:
                if versuch == 2:
                    print("  Ortssuche fehlgeschlagen:", stadt, e)
                    return None
                time.sleep(2)
        time.sleep(0.25)
        treffer = [x for x in r.get("results", []) if x.get("country_code", "").upper() == cc
                   and passt(x, land, kreis, gemeinde if v != gemeinde else "")]
        treffer.sort(key=lambda x: -(x.get("population") or 0))
        if treffer:
            break
    if not treffer and (land or kreis):
        ll = photon(q, cc, land, kreis, gemeinde)
        if ll:
            orte[key] = ll
            return ll
    if not treffer:
        print("  Ort nicht gefunden:", stadt, land, kreis)
        return None
    ll = [round(treffer[0]["latitude"], 3), round(treffer[0]["longitude"], 3)]
    orte[key] = ll
    return ll


def main(args):
    heute = dt.date.today().isoformat()
    ev = lade(ZIEL, {"updated": "", "src": "Webseiten der Städte, des Stadtmarketings und der Veranstalter; keine Daten aus Sammelseiten", "items": []})
    orte = lade(ORTE, {})
    if args == ["--faellig"]:
        f = [{k: e.get(k) for k in ("name", "city", "cc", "cat", "start", "end", "url", "src", "place") if e.get(k)}
             for e in ev["items"] if (e.get("end") or e.get("start")) < heute]
        print(json.dumps(f, ensure_ascii=False, indent=1))
        print(len(f), "fällig", file=sys.stderr)
        return 0
    if args == ["--aufraeumen"]:
        vor = len(ev["items"])
        grenze = (dt.date.today() - dt.timedelta(days=400)).isoformat()
        ev["items"] = [e for e in ev["items"] if (e.get("end") or e.get("start")) >= grenze]
        print("entfernt:", vor - len(ev["items"]))
        ev["updated"] = heute
        schreibe(ZIEL, ev)
        return 0
    queer = {}
    for p in lade(os.path.join(HERE, "info", "prides.json"), {"items": []})["items"]:
        queer.setdefault((p["cc"], norm(p["city"])), []).append(norm(p["name"]))
    alt = {(e["cc"], norm(e["city"]), norm(e["name"])): i for i, e in enumerate(ev["items"])}
    neu = ers = weg = 0
    ohne_ort = []
    for f in args:
        for e in json.load(open(f, encoding="utf-8")):
            cc = (e.get("cc") or "DE").upper()
            name, stadt = (e.get("name") or "").strip(), (e.get("city") or "").strip()
            st, en = e.get("start") or "", e.get("end") or e.get("start") or ""
            days = sorted(d for d in (e.get("days") or []) if ISO.match(str(d)))
            if days:
                st, en = days[0], days[-1]
            if not (name and stadt and ISO.match(st) and ISO.match(en) and st <= en and e.get("src")):
                print("  übersprungen (unvollständig):", name, stadt)
                weg += 1
                continue
            if en < heute:
                print("  schon vorbei:", name, stadt, en)
                weg += 1
                continue
            if QUEER.search(name) or any(n and (n in norm(name) or norm(name) in n) for n in queer.get((cc, norm(stadt)), [])):
                print("  schon als LGBTQ+-Termin da:", name, stadt)
                weg += 1
                continue
            if e.get("lat") is not None and e.get("lon") is not None:
                ll = [round(float(e["lat"]), 3), round(float(e["lon"]), 3)]
            else:
                ll = geo(stadt, cc, orte, (e.get("state") or "").strip(), (e.get("district") or "").strip(), (e.get("municipality") or "").strip())
            if not ll:
                ohne_ort.append({k: e.get(k) for k in ("name", "city", "municipality", "district", "state", "start", "end", "src") if e.get(k)})
                weg += 1
                continue
            x = {"name": name, "city": stadt, "cc": cc, "lat": ll[0], "lon": ll[1], "start": st, "end": en,
                 "month": int(st[5:7]), "type": "fest", "cat": e.get("cat") or "xmas"}
            if days and len(days) < (dt.date.fromisoformat(en) - dt.date.fromisoformat(st)).days + 1:
                x["days"] = days
            for k in ("place", "url", "src"):
                if e.get(k):
                    x[k] = str(e[k]).strip()
            if not str(x.get("url", "")).startswith("http"):
                x["url"] = x["src"]
            x["last"] = heute
            k = (cc, norm(stadt), norm(name))
            if k in alt:
                ev["items"][alt[k]] = x
                ers += 1
            else:
                alt[k] = len(ev["items"])
                ev["items"].append(x)
                neu += 1
    ev["items"].sort(key=lambda e: (e["cc"], e["city"], e["start"], e["name"]))
    ev["updated"] = heute
    schreibe(ZIEL, ev)
    schreibe(ORTE, dict(sorted(orte.items())))
    oo = os.path.join(HERE, "info", "events-ohne-ort.json")
    if os.path.exists(oo):
        os.remove(oo)
    if ohne_ort:
        schreibe(os.path.join(HERE, "info", "events-ohne-ort.json"), ohne_ort)
        print(len(ohne_ort), "ohne Koordinaten -> info/events-ohne-ort.json (Ort von Hand prüfen, lat/lon ergänzen, erneut einspielen)")
    print(f"neu {neu}, ersetzt {ers}, weggelassen {weg}, gesamt {len(ev['items'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
