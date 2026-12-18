#!/usr/bin/env python3
# © 2026 Timo Feist. Alle Rechte vorbehalten.
"""Führt recherchierte Länderdaten aus raw/<ISO>.json in data.json zusammen.

Regeln:
* data.json ist die Hauptdatei. Nichts wird gelöscht, Einträge mit "mine": true bleiben unverändert.
* Pro Land werden fehlende Apps ergänzt (Abgleich über pkg, sonst über den Namen).
* Apps mit "city" landen in der passenden Stadt (Abgleich über "match"), neue Städte werden angelegt.
* "version" wird nur neu gesetzt, wenn sich der Inhalt (alles außer "version") geändert hat.
  Sonst bleibt die alte Version und data.json wird nicht neu geschrieben.
* "use": "ok" | "limited" | "no" und "req" (was als Ausländer nötig ist).
  Apps mit "use": "no" bleiben drin und erscheinen in der App ganz unten unter
  "Nur mit Voraussetzungen". Timos eigene Apps ("mine") bekommen nur den Hinweis.

Aufruf: python3 merge_raw.py            (bei Änderung Version = jetzt, UTC, "JJJJ-MM-TT HH:MM")
        python3 merge_raw.py <Version>  (Version von Hand, wird immer gesetzt)
        python3 merge_raw.py --check    (nur prüfen, nichts schreiben)
Normalerweise läuft das automatisch per GitHub Action nach jedem Push.
Format raw/<ISO>.json:
{"src": "https://...", "fetched": "JJJJ-MM-TT", "updated": "...", "note": "Tipp für das Land",
 "discontinued": [{"name": "", "pkg": "", "src": ""}],
 "replace": [{"old": "<alter pkg oder Name>", "pkg": "<neuer pkg oder leer>", "name": "", "cat": "", "note": "", "url": "", "nostore": false, "city": "<nur diese Stadt; leer = nur Landes-Eintrag; fehlt = überall>", "src": ""}],
 "apps": [{"name": "", "cat": "", "pkg": "", "ess": true, "note": "", "city": "",
           "use": "ok", "req": ""}]}
"""
import glob, hashlib, json, os, re, sys

import pycountry, gettext  # pip install pycountry

HERE = os.path.dirname(os.path.abspath(__file__))
DE = gettext.translation("iso3166-1", pycountry.LOCALES_DIR, languages=["de"])

# Deutsche Namen für Städte (Anzeige). Englischer Name bleibt immer in "match".
EXONYM = {
    "Prague": "Prag", "Copenhagen": "Kopenhagen", "Rome": "Rom", "Milan": "Mailand", "Vienna": "Wien", "Munich": "München",
    "Cologne": "Köln", "Lisbon": "Lissabon", "Brussels": "Brüssel", "Warsaw": "Warschau", "Moscow": "Moskau", "Athens": "Athen",
    "Venice": "Venedig", "Florence": "Florenz", "Naples": "Neapel", "Belgrade": "Belgrad", "Bucharest": "Bukarest",
    "Tokyo": "Tokio", "Beijing": "Peking", "Gothenburg": "Göteborg", "Zurich": "Zürich", "Geneva": "Genf", "Krakow": "Krakau",
    "Kraków": "Krakau", "Seville": "Sevilla", "Nuremberg": "Nürnberg", "The Hague": "Den Haag", "Antwerp": "Antwerpen",
    "Ghent": "Gent", "Bruges": "Brügge", "Turin": "Turin", "Genoa": "Genua", "Saint Petersburg": "Sankt Petersburg",
    "Kyiv": "Kiew", "Mexico City": "Mexiko-Stadt", "Cairo": "Kairo", "Tunis": "Tunis", "Marrakesh": "Marrakesch",
    "Singapore": "Singapur", "Seoul": "Seoul", "Bangkok": "Bangkok", "Hanoi": "Hanoi", "Reykjavik": "Reykjavík",
    # Regionen, die völkerrechtlich zum Land gehören (eigene Fläche auf der Weltkugel der App)
    "Transnistria": "Transnistrien", "Abkhazia": "Abchasien", "South Ossetia": "Südossetien", "Northern Cyprus": "Nordzypern",
}
# Ländernamen, die pycountry nicht (oder nur umständlich) kennt
NAME_EXTRA = {"XK": "Kosovo", "VA": "Vatikanstadt"}
# Übliche deutsche Kurznamen statt der amtlichen ISO-Langformen aus pycountry (Quelle: CLDR, wie Android und Browser
# sie für alle anderen Sprachen zeigen). Eigennamen bleiben unübersetzt, z. B. Isle of Man, Sint Maarten.
# Gilt bei jedem Lauf auch für Länder, die schon in data.json stehen.
NAME_DE = {
    "AX": "Ålandinseln", "BO": "Bolivien", "CC": "Kokosinseln", "CX": "Weihnachtsinsel", "FK": "Falklandinseln",
    "FM": "Mikronesien", "FO": "Färöer", "IM": "Isle of Man", "IR": "Iran", "KR": "Südkorea", "LA": "Laos",
    "MD": "Republik Moldau", "MF": "Saint-Martin", "RU": "Russland", "SB": "Salomonen", "SX": "Sint Maarten",
    "SY": "Syrien", "TW": "Taiwan", "TZ": "Tansania", "VE": "Venezuela",
}

VALID_CATS = None


def flag(code):
    return "".join(chr(0x1F1E6 + ord(ch) - ord("A")) for ch in code.upper()) if len(code) == 2 else "🏳️"


def key(a):
    return (a.get("pkg") or a["name"]).strip().lower()


def clean_app(a, src):
    out = {"name": a["name"].strip(), "cat": a.get("cat") or "misc"}
    if out["cat"] not in VALID_CATS:
        out["cat"] = "misc"
    pkg = (a.get("pkg") or "").strip()
    if pkg and "." in pkg and " " not in pkg:
        out["pkg"] = pkg
    if a.get("note"):
        out["note"] = a["note"].strip()
    if a.get("ess"):
        out["ess"] = True
    if a.get("url"):
        out["url"] = a["url"]
    if a.get("nostore") and out.get("url"):
        out["nostore"] = True
    use = (a.get("use") or "ok").strip().lower()
    out["use"] = use if use in ("ok", "limited", "no") else "ok"
    if a.get("req"):
        out["req"] = a["req"].strip()
    if out["use"] == "ok":
        out.pop("use")
    out["src"] = a.get("src") or src
    return out


def find_city(country, name):
    n = name.strip().lower()
    for c in country["cities"]:
        names = [c["name"].lower()] + [m.lower() for m in c.get("match", [])]
        if n in names:
            return c
    return None


def merge(data, code, raw):
    code = code.upper()
    country = next((c for c in data["countries"] if c["code"] == code), None)
    if country is None:
        pc = pycountry.countries.get(alpha_2=code)
        name = NAME_EXTRA.get(code) or NAME_DE.get(code) or (DE.gettext(pc.name) if pc else code)
        country = {"code": code, "name": name, "flag": flag(code), "apps": [], "cities": []}
        data["countries"].append(country)
    country.setdefault("cities", [])
    src = raw.get("src")
    if raw.get("note"):
        country["note"] = raw["note"].strip()
    if src:
        country["src"] = src
    if raw.get("lgbtq_note"):
        country["lgbtq_note"] = raw["lgbtq_note"].strip()
        if raw.get("lgbtq_src"):
            country["lgbtq_src"] = raw["lgbtq_src"]
    if raw.get("fetched"):
        country["checked"] = raw["fetched"]
    added = 0
    # Wie oft jeder Name je Ort in raw steht (Korrekturen nur bei eindeutigem Namen übernehmen)
    namen = {}
    for a in raw.get("apps", []):
        nk = ((a.get("city") or "").strip(), a["name"].strip().lower())
        namen[nk] = namen.get(nk, 0) + 1
    for a in raw.get("apps", []):
        app = clean_app(a, src)
        if code == "WW" and a.get("countries"):
            app["countries"] = sorted({x.upper() for x in a["countries"]})
        city_name = (a.get("city") or "").strip()
        if city_name:
            city = find_city(country, city_name)
            if city is None:
                display = EXONYM.get(city_name, city_name)
                city = {"name": display, "match": sorted({city_name, display}), "apps": []}
                country["cities"].append(city)
            target = city["apps"]
        else:
            target = country["apps"]
        existing = {key(x): x for x in target}
        k = key(app)
        if k in existing:
            old = existing[k]
            if old.get("mine"):
                if app.get("ess"):
                    old["ess"] = True
                if app.get("countries") and old.get("where") != "all":
                    old["countries"] = sorted(set(old.get("countries", [])) | set(app["countries"]))
                for f in ("use", "req"):
                    if f in app:
                        old[f] = app[f]
                continue
            # Recherchierten Eintrag aktualisieren
            for f in ("cat", "note", "pkg", "src", "ess", "use", "req"):
                if f in app:
                    old[f] = app[f]
            if app.get("countries") and old.get("where") != "all":
                old["countries"] = sorted(set(old.get("countries", [])) | set(app["countries"]))
            if "use" not in app:
                old.pop("use", None)
            if "req" not in app:
                old.pop("req", None)
            continue
        # Gleicher Name ohne Paket vorhanden? Dann Paket nachtragen
        same_name = next((x for x in target if x["name"].strip().lower() == app["name"].lower()), None)
        if same_name is not None:
            if "pkg" in app and not same_name.get("pkg"):
                same_name["pkg"] = app["pkg"]
            if app.get("ess"):
                same_name["ess"] = True
            # Paketname kam später (info/pkg.json): Korrekturen aus raw trotzdem übernehmen
            if not same_name.get("mine") and "pkg" not in app and namen.get((city_name, app["name"].lower())) == 1:
                for f in ("cat", "note", "src", "use", "req"):
                    if f in app:
                        same_name[f] = app[f]
            continue
        target.append(app)
        added += 1
    # Laut Quelle eingestellte Apps: recherchierte Einträge entfernen, eigene nur markieren
    for gone in raw.get("discontinued", []):
        gk = ((gone.get("pkg") or gone.get("name") or "").strip().lower())
        if not gk:
            continue
        for lst in [country["apps"]] + [ci["apps"] for ci in country["cities"]]:
            for x in list(lst):
                if key(x) == gk or x["name"].strip().lower() == (gone.get("name") or "").strip().lower():
                    if x.get("mine"):
                        x["use"] = "no"
                        x["req"] = "Laut Quelle eingestellt"
                    else:
                        lst.remove(x)
    # Geänderte Paketnamen oder Wechsel auf Web/APK: gilt auch für eigene Einträge
    for rep in raw.get("replace", []):
        old = (rep.get("old") or "").strip().lower()
        if not old:
            continue
        new = (rep.get("pkg") or "").strip()
        for lst in [country["apps"]] + [ci["apps"] for ci in country["cities"]]:
            for x in list(lst):
                # Auch per Name, wenn der Eintrag seinen Paketnamen erst später bekam (info/pkg.json)
                if (x.get("pkg") or "").lower() != old and x["name"].strip().lower() != old:
                    continue
                if "city" in rep and not rep["city"] and lst is not country["apps"]:
                    continue  # "city": "" = nur der Landes-Eintrag
                if rep.get("city") and lst is country["apps"]:
                    continue
                if rep.get("city") and not any(lst is ci["apps"] and ci["name"].lower() == rep["city"].lower() for ci in country["cities"]):
                    continue
                names = {x["name"].strip().lower(), (rep.get("name") or "").strip().lower()} - {""}
                succ = None
                if new:
                    succ = next((y for y in lst if y is not x and ((y.get("pkg") or "").lower() == new.lower()
                                 or (not y.get("pkg") and y["name"].strip().lower() in names))), None)
                if succ is not None:
                    # Nachfolger steht schon in der Liste: Paket nachtragen, alten Eintrag entfernen
                    if not succ.get("pkg"):
                        succ["pkg"] = new
                    lst.remove(x)
                    continue
                if new and x.get("req") == "Laut Quelle eingestellt":
                    x.pop("use", None)
                    x.pop("req", None)
                if new:
                    x["pkg"] = new
                for f in ("name", "note", "url", "src"):
                    if rep.get(f):
                        x[f] = rep[f]
                if rep.get("cat") in VALID_CATS:
                    x["cat"] = rep["cat"]
                if "nostore" in rep:
                    if rep["nostore"]:
                        x["nostore"] = True
                    else:
                        x.pop("nostore", None)
    country["cities"].sort(key=lambda c: c["name"])
    return added


def add_continents_and_info(data):
    """Setzt "cont" (Kontinent aus queue/*.json), "info" (info/wikidata.json + info/info-ergaenzt.json + info/trinkgeld.json + info/eu.json + info/landeskunde.json + info/klima.json) "ios" je App (info/ios.json), Feiertage (info/feiertage.json), Festtage (info/festtage.json) und Stadt-Koordinaten "ll" (info/stadt-koordinaten.json)."""
    cont = {}
    for f in glob.glob(os.path.join(HERE, "queue", "*.json")):
        q = json.load(open(f, encoding="utf-8"))
        for k in ("todo", "done"):
            for e in q.get(k, []):
                cont[e["code"].upper()] = q["continent"]

    def load(name):
        p = os.path.join(HERE, "info", name)
        return json.load(open(p, encoding="utf-8")).get("countries", {}) if os.path.exists(p) else {}

    wd = load("wikidata.json")
    # Von Hand belegte Werte für Gebiete, zu denen Wikidata nichts hat (Notruf, Stecker, Spannung, Vorwahl; je Feld "<feld>_src").
    # Gelten nur, wo Wikidata das Feld nicht liefert.
    ergaenzt = load("info-ergaenzt.json")
    tips = load("trinkgeld.json")
    eu = load("eu.json")  # EU/Schengen/Euro, Quelle offizielle EU-Seiten
    kunde = load("landeskunde.json")  # Dos, Don'ts, Gesetze, Fakten (je Eintrag "src")
    hol = load("feiertage.json")  # tools/feiertage.py, Quelle date.nager.at
    # Festtage, die in den gesetzlichen Feiertagen fehlen (Diwali, Eid, Mondneujahr ...), von Hand mit offizieller Quelle
    fp = os.path.join(HERE, "info", "festtage.json")
    feste = json.load(open(fp, encoding="utf-8")).get("fest", []) if os.path.exists(fp) else []
    kp = os.path.join(HERE, "info", "klima.json")  # tools/klima.py, Quelle NASA POWER
    klima = json.load(open(kp, encoding="utf-8")).get("orte", {}) if os.path.exists(kp) else {}
    kw = lambda k: {x: k[x] for x in ("hi", "lo", "mm", "rt", "q", "st") if x in k}  # q = Quelle, st = Messstation
    import datetime as _dt
    h_from = (_dt.date.today() - _dt.timedelta(days=2)).isoformat()
    h_to = (_dt.date.today() + _dt.timedelta(days=400)).isoformat()
    geo = {}
    gp = os.path.join(HERE, "info", "stadt-koordinaten.json")
    if os.path.exists(gp):
        geo = json.load(open(gp, encoding="utf-8")).get("cities", {})
    for c in data["countries"]:
        code = c["code"]
        if code in cont:
            c["cont"] = cont[code]
        info = dict(wd.get(code, {}))
        mehr = {}
        for k, v in ergaenzt.get(code, {}).items():
            if k in ("emergency", "plugs", "voltage", "calling") and v and not info.get(k) and ergaenzt[code].get(k + "_src"):
                info[k] = v
                mehr[k] = ergaenzt[code][k + "_src"]
        if mehr:
            info["src_more"] = mehr  # App und Web nennen diese Quellen neben Wikidata
        t = tips.get(code)
        if t and t.get("tip"):
            info["tip"] = t["tip"]
            info["tip_src"] = t.get("src", "")
        e = dict(eu.get(code, {}))
        e_cities = e.pop("cities", {})
        if e:
            info["eu"] = e
        kl = [k for k in kunde.get(code, []) if k.get("de") and k.get("src")]
        land_k = [{x: k[x] for x in ("art", "de", "src") if k.get(x)} for k in kl if not k.get("city")]
        if land_k:
            info["kunde"] = land_k
        if code in klima:
            k = klima[code]
            info["klima"] = dict(kw(k), ort=k.get("ort", ""), ll=[k["lat"], k["lon"]])
        hl = [h for h in hol.get(code, []) if h_from <= h["d"] <= h_to]
        if hl:
            info["holidays"] = hl
            info["holidays_src"] = "https://date.nager.at"
        fe = sorted({(d, f["e"]) for f in feste if code in f.get("l", []) and f.get("q") for d in f.get("d", []) if h_from <= d <= h_to})
        if fe:
            info["fest"] = [{"d": d, "e": e} for d, e in fe]  # nur für den Gruß des Papierfliegers in App und Web
        for ci in c.get("cities", []):
            ck = [{x: k[x] for x in ("art", "de", "src") if k.get(x)} for k in kl if k.get("city") == ci["name"]]
            if ck:
                ci["kunde"] = ck
            else:
                ci.pop("kunde", None)
            if e_cities.get(ci["name"]):
                ci["eu"] = e_cities[ci["name"]]
            else:
                ci.pop("eu", None)
            if code + "|" + ci["name"] in klima:
                ci["klima"] = kw(klima[code + "|" + ci["name"]])
            else:
                ci.pop("klima", None)
            ll = geo.get(code + "|" + ci["name"])
            if ll:
                ci["ll"] = ll
            else:
                ci.pop("ll", None)
        if info:
            c["info"] = info
        else:
            c.pop("info", None)

    # Fehlende Paketnamen (info/pkg.json, erzeugt von tools/pkg_suche.py, nur mit Beleg oder von Hand "fix")
    p = os.path.join(HERE, "info", "pkg.json")
    found = json.load(open(p, encoding="utf-8")).get("apps", {}) if os.path.exists(p) else {}
    pkg_ok = re.compile(r"^[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z0-9_]+)+$")
    for c in data["countries"]:
        for lst in [c["apps"]] + [ci["apps"] for ci in c.get("cities", [])]:
            for a in lst:
                if a.get("pkg") or a.get("nostore") or a.get("dl"):
                    continue
                f = found.get(a["name"] + "|" + c["code"], {}).get("pkg", "")
                if f and pkg_ok.match(f):
                    a["pkg"] = f

    # iPhone-Version (info/ios.json, erzeugt von tools/ios_ids.py): App-Store-ID je Paket oder Name|Land
    p = os.path.join(HERE, "info", "ios.json")
    ios = json.load(open(p, encoding="utf-8")).get("apps", {}) if os.path.exists(p) else {}
    # IDs, die laut tools/region.py in keinem geprüften Land mehr im App Store stehen, nicht anzeigen
    p = os.path.join(HERE, "info", "region.json")
    ios_weg = {k for k, e in (json.load(open(p, encoding="utf-8")).get("apple", {}) if os.path.exists(p) else {}).items()
               if e.get("weg")}
    for c in data["countries"]:
        for lst in [c["apps"]] + [ci["apps"] for ci in c.get("cities", [])]:
            for a in lst:
                key = a.get("pkg") or (a["name"] + "|" + c["code"])
                i = ios.get(key, {}).get("id", 0) or ios.get(a["name"] + "|" + c["code"], {}).get("id", 0)
                if i and str(i) not in ios_weg:
                    a["ios"] = i
                else:
                    a.pop("ios", None)

    # Logo-Adresse bei Google Play (info/icons.json, erzeugt von tools/icons.py), nur der Pfad hinter play-lh.googleusercontent.com/
    p = os.path.join(HERE, "info", "icons.json")
    ic = json.load(open(p, encoding="utf-8")).get("apps", {}) if os.path.exists(p) else {}
    for c in data["countries"]:
        for lst in [c["apps"]] + [ci["apps"] for ci in c.get("cities", [])]:
            for a in lst:
                u = ic.get(a.get("pkg") or "", {}).get("u")
                if u and not a.get("dl"):
                    a["ic"] = u
                else:
                    a.pop("ic", None)


def add_gbfs(data):
    """Leihräder, E-Scooter und Carsharing aus info/gbfs.json (tools/gbfs.py, offene GBFS-Daten von MobilityData, CC BY 3.0).
    Erzeugte Einträge tragen "auto": "gbfs" und werden bei jedem Lauf neu gebaut. Apps, die im Land schon stehen
    (Paketname), bleiben unberührt; weltweite Apps mit Länderliste bekommen nur das Land dazu."""
    p = os.path.join(HERE, "info", "gbfs.json")
    if not os.path.exists(p):
        return
    g = json.load(open(p, encoding="utf-8"))
    play = g.get("play", {})
    ww = next((c for c in data["countries"] if c["code"] == "WW"), {"apps": []})
    ww_pkg = {a.get("pkg"): a for a in ww["apps"] if a.get("pkg")}
    groups = {}
    for s in g.get("systems", []):
        if s["pkg"] in play:
            groups.setdefault((s["cc"], s["pkg"]), []).append(s)
    words = {"bicycle": "Leihräder", "cargo_bicycle": "Lastenräder", "scooter_standing": "E-Scooter",
             "scooter_seated": "E-Roller", "scooter": "E-Roller", "moped": "E-Roller", "car": "Carsharing"}
    added = 0
    per_country = {}  # höchstens 12 GBFS-Einträge je Land auf Landesebene, Systeme mit vielen Orten zuerst
    for (cc, pkg), sy in sorted(groups.items(), key=lambda kv: (kv[0][0], -len(kv[1]), kv[0][1])):
        country = next((c for c in data["countries"] if c["code"] == cc), None)
        if country is None:
            continue
        w = ww_pkg.get(pkg)
        if w is not None:
            if w.get("where") != "all":
                lst = w.setdefault("countries", [])
                if cc not in lst:
                    lst.append(cc)
                    lst.sort()
            continue
        if any(a.get("pkg") == pkg for lst in [country["apps"]] + [ci["apps"] for ci in country.get("cities", [])] for a in lst):
            continue
        ff = set().union(*[set(s.get("ff") or []) for s in sy])
        title = play[pkg]["t"]
        cat = "carshare" if ("car" in ff and not ff & {"bicycle", "scooter_standing"}) or re.search(r"car ?(rental|sharing)", title, re.I) else "micro"
        if cat == "carshare":
            ff = {"car"} | (ff & {"cargo_bicycle"})
        kinds = []
        for f in ("bicycle", "cargo_bicycle", "scooter_standing", "scooter_seated", "scooter", "moped", "car"):
            if f in ff and words[f] not in kinds:
                kinds.append(words[f])
        if not kinds:
            kinds = ["Carsharing"] if cat == "carshare" else ["Leihräder"]
        if len(kinds) > 2:
            kinds = kinds[:2]
        pc = pycountry.countries.get(alpha_2=cc)
        land = {cc.lower(), country["name"].lower()} | ({pc.name.lower(), getattr(pc, "common_name", pc.name).lower()} if pc else set())
        locs = set()
        for s in sy:
            l = re.sub(r"\s*\(.*?\)", "", s["loc"].split(",")[0]).strip()
            if l and l.lower() not in land:
                locs.add(EXONYM.get(l, l))
        locs = sorted(locs)
        cities = {id(find_city(country, l)): find_city(country, l) for l in locs if find_city(country, l)}
        name = re.sub(r"\s*\(.*?\)", "", re.split(r"\s[-–—|]\s|:\s", title)[0]).strip() or sy[0]["name"]
        what = " und ".join(kinds)
        app = {"name": name, "cat": cat, "pkg": pkg, "auto": "gbfs",
               "src": next((s["url"] for s in sy if s.get("url")), g.get("src", ""))}
        if cat == "carshare":
            app["use"] = "limited"
            app["req"] = "Registrierung mit Führerscheinprüfung in der App nötig"
        if len(cities) == 1 and len(locs) == 1:
            city = list(cities.values())[0]
            app["note"] = what + " per App"
            city["apps"].append(app)
        else:
            if per_country.get(cc, 0) >= 12:
                continue
            per_country[cc] = per_country.get(cc, 0) + 1
            if not locs:
                where = ""
            elif len(locs) <= 3:
                where = (", ".join(locs[:-1]) + " und " if len(locs) > 1 else "") + locs[-1]
            else:
                where = ", ".join(locs[:2]) + " und %d weiteren Orten" % (len(locs) - 2)
            note = what + (" in " + where if where else " an vielen Orten im Land" if not locs else "")
            app["note"] = note if len(note) <= 90 else what + " in %d Orten" % len(locs)
            country["apps"].append(app)
        added += 1
    data["gbfs_src"] = "Leihräder, E-Scooter und Carsharing teils aus GBFS-Daten von MobilityData (CC BY 3.0)"
    return added


def add_prides(data, src="prides.json", ziel="prides"):
    """Pride-/CSD-Termine aus info/prides.json (gepflegt von Hand bzw. von der monatlichen Prüfung) als data["prides"],
    ebenso allgemeine Veranstaltungen für alle (Weihnachtsmärkte …) aus info/events.json als data["events"].
    Vergangene Termine fallen weg; "lc" = Stadt der App im Umkreis von 40 km (für die Anzeige auf der Stadtseite)."""
    import datetime as _dt, math
    p = os.path.join(HERE, "info", src)
    if not os.path.exists(p):
        data.pop(ziel, None)
        return
    items = json.load(open(p, encoding="utf-8")).get("items", [])
    geo = {}
    gp = os.path.join(HERE, "info", "stadt-koordinaten.json")
    if os.path.exists(gp):
        geo = json.load(open(gp, encoding="utf-8")).get("cities", {})
    names = {c["code"]: {ci["name"] for ci in c.get("cities", [])} for c in data["countries"]}

    def km(a, b, c, d):
        r = math.pi / 180
        h = math.sin((c - a) * r / 2) ** 2 + math.cos(a * r) * math.cos(c * r) * math.sin((d - b) * r / 2) ** 2
        return 12742 * math.asin(math.sqrt(h))

    today = (_dt.date.today() - _dt.timedelta(days=1)).isoformat()
    out = []
    for e in items:
        if e.get("drop"):
            continue
        st, en = e.get("start") or "", e.get("end") or e.get("start") or ""
        if st and en < today:
            continue
        if not st and not (1 <= int(e.get("month") or 0) <= 12):
            continue
        x = {k: e[k] for k in ("name", "city", "cc", "lat", "lon", "start", "end", "month", "url", "last", "alt", "type", "cat", "days", "place") if e.get(k) not in (None, "", [])}
        best = None
        for key, ll in geo.items():
            cc, nm = key.split("|", 1)
            if cc == e["cc"] and nm in names.get(cc, ()):
                d = km(e["lat"], e["lon"], ll[0], ll[1])
                if d <= 40 and (best is None or d < best[0]):
                    best = (d, nm)
        if best:
            x["lc"] = best[1]
        out.append(x)
    out.sort(key=lambda x: x.get("start") or "9999")
    data[ziel] = out
    data[ziel + "_src"] = "Webseiten der Veranstalter"


def add_lounges(data):
    """Flughafen-Lounges aus info/lounges.json (eigene Liste, gepflegt mit tools/lounges.py) als data["lounges"]:
    IATA-Code → Flughafen mit Lounges und Zugängen. Texte Deutsch, Übersetzung über /kunde/<sprache>.json."""
    p = os.path.join(HERE, "info", "lounges.json")
    if not os.path.exists(p):
        data.pop("lounges", None)
        return 0
    ap = json.load(open(p, encoding="utf-8")).get("airports", {})
    data["lounges"] = ap
    return sum(len(a.get("lounges", [])) for a in ap.values())


def add_sights(data):
    """Sehenswürdigkeiten aus info/sehenswuerdigkeiten.json (tools/sehenswuerdigkeiten.py, Wikidata CC0 und
    OpenStreetMap ODbL) als "sights" an den Städten, dazu data["sights_src"]/["sights_lizenz"] für die Quellenangabe."""
    p = os.path.join(HERE, "info", "sehenswuerdigkeiten.json")
    st = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}
    orte = st.get("cities", {})
    # Beliebte Reiseziele ohne eigene Apps (info/reiseziele.json, tools/reiseziele.py) als Städte ohne Apps anlegen,
    # aber nur mit Sehenswürdigkeiten. "ziel": 1 markiert sie (App und Web zeigen dann die Orte statt „+0 Apps“).
    rp = os.path.join(HERE, "info", "reiseziele.json")
    ziele = json.load(open(rp, encoding="utf-8")).get("cities", {}) if os.path.exists(rp) else {}
    neu = 0
    for c in data["countries"]:
        # data.json wird fortgeschrieben: Reiseziele jedes Mal neu anlegen; hat eines inzwischen Apps, ist es eine normale Stadt
        c["cities"] = [ci for ci in c.get("cities", []) if not (ci.get("ziel") and not ci["apps"])]
        for ci in c["cities"]:
            ci.pop("ziel", None)
        da = {ci["name"].lower() for ci in c.get("cities", [])}
        for k, z in ziele.items():
            cc, name = k.split("|", 1)
            if cc != c["code"] or name.lower() in da or not orte.get(k):
                continue
            c.setdefault("cities", []).append({"name": name, "match": sorted({name, *z.get("match", [])}), "apps": [], "ll": z["ll"], "ziel": 1})
            neu += 1
        c.get("cities", []).sort(key=lambda ci: ci["name"])
    if neu:
        print(f"  {neu} Reiseziele ohne eigene Apps als Städte")
    n = 0
    for c in data["countries"]:
        for ci in c.get("cities", []):
            liste = orte.get(c["code"] + "|" + ci["name"])
            if liste:
                ci["sights"] = liste
                n += len(liste)
            else:
                ci.pop("sights", None)
    if n:
        data["sights_src"] = st.get("_quelle", "")
        data["sights_lizenz"] = st.get("_lizenz", "")
    else:
        data.pop("sights_src", None)
        data.pop("sights_lizenz", None)
    return n


def add_nightlife(data):
    """Bars und Clubs aus info/nachtleben.json (eigene Liste, gepflegt mit tools/nachtleben.py) als "night" an den
    Städten: [{"n", "k", "a", "u", "q"?}]. Quellen bleiben in info/nachtleben.json."""
    p = os.path.join(HERE, "info", "nachtleben.json")
    st = json.load(open(p, encoding="utf-8")).get("cities", {}) if os.path.exists(p) else {}
    n = 0
    for c in data["countries"]:
        for ci in c.get("cities", []):
            s = st.get(c["code"] + "|" + ci["name"])
            if s and s.get("orte"):
                ci["night"] = [{k: o[k] for k in ("n", "k", "a", "u", "q") if k in o} for o in s["orte"]]
                n += len(ci["night"])
            else:
                ci.pop("night", None)
    return n


def add_entry_rules(data):
    """Einreise-Fristen aus info/einreise-fristen.json (amtliche Quellen, gepflegt von Hand) als "ein" an den Apps der
    Kategorie "entry": {"art", "bis"?, "ab"?, "bez"?, "de"?, "vf"?}. Schlüssel "Land|Name". art: visum, genehmigung,
    karte, versicherung, freiwillig, info. bis/ab: spätestens/frühestens so viele Tage vor dem Bezugstag bez (ankunft oder
    abflug). de: für Deutsche nötig (true/false). vf: Deutsche ohne den Eintrag bis zu so vielen Tagen erlaubt.
    Quelle und Beleg bleiben in der Datei."""
    p = os.path.join(HERE, "info", "einreise-fristen.json")
    regeln = json.load(open(p, encoding="utf-8")).get("apps", {}) if os.path.exists(p) else {}
    n = 0
    for c in data["countries"]:
        for a in c["apps"]:
            a.pop("ein", None)
            r = regeln.get(c["code"] + "|" + a["name"]) if a.get("cat") == "entry" else None
            if not r or not r.get("art"):
                continue
            e = {"art": r["art"]}
            for k in ("bis", "ab", "vf"):
                if isinstance(r.get(k), int) and r[k] >= 0:
                    e[k] = r[k]
            if r.get("bez") in ("ankunft", "abflug"):
                e["bez"] = r["bez"]
            if isinstance(r.get("de"), bool):
                e["de"] = r["de"]
            a["ein"] = e
            n += 1
    return n


def add_region(data):
    """Store-Regionen (info/region.json, erzeugt von tools/region.py): "pn" = Länder aus data["region_ref"], in denen
    die App nicht bei Google Play steht, "an" = dasselbe für den Apple App Store. ["*"] = in keinem davon.
    Nur gesetzt, wenn die App im Store ihres eigenen Landes erhältlich ist (sonst wäre der Hinweis falsch)."""
    p = os.path.join(HERE, "info", "region.json")
    reg = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}
    ref = reg.get("ref") or []
    data["region_ref"] = ref
    n = 0
    for c in data["countries"]:
        for lst in [c["apps"]] + [ci["apps"] for ci in c.get("cities", [])]:
            for a in lst:
                a.pop("pn", None)
                a.pop("an", None)
                if c["code"] == "WW":
                    continue
                for feld, quelle, schluessel in (("pn", "play", a.get("pkg")), ("an", "apple", str(a.get("ios") or ""))):
                    if feld == "pn" and (a.get("dl") or a.get("nostore")):
                        continue
                    e = reg.get(quelle, {}).get(schluessel or "", {})
                    no = set(e.get("no") or [])
                    if not no or c["code"] in no:
                        continue
                    fehlt = sorted(no & set(ref) - {c["code"]})
                    if not fehlt:
                        continue
                    a[feld] = ["*"] if set(fehlt) >= set(ref) - {c["code"]} else fehlt
                    n += 1
    return n


def inhalt_hash(data):
    """Prüfsumme über den Inhalt ohne "version" (kanonisch: sortierte Schlüssel, ohne Leerzeichen)."""
    ohne = {k: v for k, v in data.items() if k != "version"}
    text = json.dumps(ohne, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def main():
    global VALID_CATS
    import datetime
    check_only = "--check" in sys.argv
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    version = args[0] if args else None  # von Hand übergebene Version
    path = os.path.join(HERE, "data.json")
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    alt_hash = inhalt_hash(data)
    alt_version = data.get("version")
    VALID_CATS = {c["id"] for c in data["categories"]}
    total = 0
    # Automatisch erzeugte Einträge (GBFS) vorher entfernen, add_gbfs baut sie neu
    for c in data["countries"]:
        for lst in [c["apps"]] + [ci["apps"] for ci in c.get("cities", [])]:
            lst[:] = [a for a in lst if a.get("auto") != "gbfs"]
    for f in sorted(glob.glob(os.path.join(HERE, "raw", "*.json"))):
        code = os.path.splitext(os.path.basename(f))[0]
        raw = json.load(open(f, encoding="utf-8"))
        n = merge(data, code, raw)
        total += n
        print(f"{code}: +{n}")
    for c in data["countries"]:
        if c["code"] in NAME_DE:
            c["name"] = NAME_DE[c["code"]]
    print("GBFS: +%s" % add_gbfs(data))
    add_continents_and_info(data)
    add_prides(data)
    add_prides(data, "events.json", "events")
    print("Lounges: %s" % add_lounges(data))
    print("Sehenswürdigkeiten: %s" % add_sights(data))
    print("Bars und Clubs: %s" % add_nightlife(data))
    print("Store-Regionen: %s Hinweise" % add_region(data))
    print("Einreise-Fristen: %s" % add_entry_rules(data))
    # Version nur hochsetzen, wenn sich der Inhalt geändert hat (sonst bleibt data.json unverändert)
    geaendert = inhalt_hash(data) != alt_hash
    if version:
        geaendert = geaendert or version != alt_version
        data["version"] = version
    elif geaendert:
        data["version"] = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M")
    # Grundprüfung
    for c in data["countries"]:
        assert c["code"] and c["name"] and "apps" in c, c
        for a in c["apps"] + [x for ci in c.get("cities", []) for x in ci["apps"]]:
            assert a["name"] and a["cat"] in VALID_CATS, (c["code"], a)
    if check_only:
        print("Prüfung ok, nichts geschrieben.")
    elif not geaendert:
        print("Inhalt unverändert, data.json bleibt wie sie ist.")
    else:
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
    n_apps = sum(len(c["apps"]) + sum(len(ci["apps"]) for ci in c.get("cities", [])) for c in data["countries"])
    print(f"neu: {total} · {len(data['countries'])} Länder · {n_apps} Einträge · Stand {data['version']}")


if __name__ == "__main__":
    main()
