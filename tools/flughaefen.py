"""Flughafen-Apps: listet große Linienflughäfen, zu denen in data.json noch keine App (Kategorie flights) passt,
nach queue/flughaefen.json. Der Lauf sucht dann die offizielle App des Flughafenbetreibers.

Flughafenliste: OurAirports (https://ourairports.com/data/, gemeinfrei), daraus nur large_airport mit Linienverkehr,
gespeichert als info/flughaefen.json (wird nur mit --aktualisieren neu geladen, etwa einmal im Quartal).
Ein Flughafen kommt erst 180 Tage nach seiner letzten Prüfung wieder dran (queue/flughafen-versuche.json).
Flughäfen in Städten, die die App kennt, kommen zuerst.

Aufruf: python3 tools/flughaefen.py --aktualisieren       (Liste von OurAirports neu laden)
        python3 tools/flughaefen.py 20                    (die nächsten 20 nach queue/flughaefen.json)
        python3 tools/flughaefen.py --erledigt MAD 1 BKK 0 (IATA-Code und Anzahl neuer Apps eintragen)
Ergebnisse mit tools/luecken_einspielen.py einspielen (cat flights, city = Stadt der App, sonst leer).
© 2026 Timo Feist
"""
import csv, datetime, io, json, os, re, sys, unicodedata, urllib.request

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LISTE = os.path.join(HERE, "info", "flughaefen.json")
VERS = os.path.join(HERE, "queue", "flughafen-versuche.json")
OUT = os.path.join(HERE, "queue", "flughaefen.json")
QUELLE = "https://davidmegginson.github.io/ourairports-data/airports.csv"
TAGE = 180
today = datetime.date.today()


def fold(x):
    return "".join(ch for ch in unicodedata.normalize("NFKD", (x or "").lower()) if not unicodedata.combining(ch))


if len(sys.argv) > 1 and sys.argv[1] == "--aktualisieren":
    req = urllib.request.Request(QUELLE, headers={"User-Agent": "LocalAppFinder-Datenpflege/1.0"})
    roh = urllib.request.urlopen(req, timeout=120).read().decode("utf-8")
    out = []
    for r in csv.DictReader(io.StringIO(roh)):
        if r["type"] != "large_airport" or r["scheduled_service"] != "yes" or not r["iata_code"]:
            continue
        out.append({"iata": r["iata_code"], "name": r["name"], "ort": r["municipality"], "cc": r["iso_country"],
                    "ll": [round(float(r["latitude_deg"]), 3), round(float(r["longitude_deg"]), 3)],
                    "web": r.get("home_link") or ""})
    out.sort(key=lambda x: (x["cc"], x["iata"]))
    json.dump({"quelle": "OurAirports, ourairports.com/data (gemeinfrei)", "stand": today.isoformat(), "flughaefen": out},
              open(LISTE, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=0)
    print("Flughäfen:", len(out))
    sys.exit(0)

vers = json.load(open(VERS, encoding="utf-8")) if os.path.exists(VERS) else {"flughaefen": {}}
if len(sys.argv) > 1 and sys.argv[1] == "--erledigt":
    a = sys.argv[2:]
    if len(a) % 2:
        sys.exit("Aufruf: --erledigt <IATA> <Anzahl neuer Apps> [...]")
    for code, n in zip(a[::2], a[1::2]):
        vers["flughaefen"][code.upper()] = {"am": today.isoformat(), "neu": int(n)}
    json.dump({"flughaefen": dict(sorted(vers["flughaefen"].items()))}, open(VERS, "w", encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)
    print("eingetragen:", len(a) // 2, "Flughäfen")
    sys.exit(0)

n = int(sys.argv[1]) if len(sys.argv) > 1 else 20
liste = json.load(open(LISTE, encoding="utf-8"))["flughaefen"]
data = json.load(open(os.path.join(HERE, "data.json"), encoding="utf-8"))
laender = {c["code"]: c for c in data["countries"] if c["code"] != "WW"}
cand = []
for f in liste:
    c = laender.get(f["cc"])
    if not c:
        continue
    last = vers["flughaefen"].get(f["iata"])
    if last and (today - datetime.date.fromisoformat(last["am"])).days < TAGE:
        continue
    flug = [a for a in c["apps"] if a["cat"] == "flights"]
    stadt = None
    for ci in c.get("cities", []):
        flug += [dict(a, _stadt=ci["name"]) for a in ci["apps"] if a["cat"] == "flights"]
        if fold(f["ort"]) and fold(f["ort"]) in [fold(x) for x in [ci["name"]] + ci.get("match", [])]:
            stadt = ci["name"]
    # passt schon eine App? IATA-Code als eigenes Wort, Ort oder ein langes Wort aus dem Flughafennamen
    worte = [w for w in re.findall(r"[a-z]{5,}", fold(f["name"])) if w not in ("international", "airport", "aeroporto", "aeropuerto", "aeroport", "flughafen", "regional")]
    passend = []
    for a in flug:
        text = fold(" ".join([a["name"], a.get("note", ""), a.get("pkg", "")]))
        if re.search(r"\b" + f["iata"].lower() + r"\b", text) or (fold(f["ort"]) and fold(f["ort"]) in text) or any(w in text for w in worte):
            passend.append(a["name"])
    if passend:
        continue
    cand.append((0 if stadt else 1, 1 if last else 0, f["cc"], f["iata"], f, stadt, sorted({a["name"] for a in flug})))
cand.sort(key=lambda x: x[:4])
out = [{"iata": f["iata"], "name": f["name"], "ort": f["ort"], "cc": f["cc"], "stadt_in_app": stadt or "",
        "web": f["web"], "flights_im_land": fl} for _, _, _, _, f, stadt, fl in cand[:n]]
json.dump({"stand": today.isoformat(), "flughaefen": out}, open(OUT, "w", encoding="utf-8", newline="\n"),
          ensure_ascii=False, indent=1)
print("ausgewählt:", " ".join(x["iata"] for x in out), "· danach noch offen:", len(cand) - len(out))
