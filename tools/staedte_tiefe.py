"""Stadt-Tiefe: wählt Städte mit wenigen Apps aus, deren örtliche Apps komplett durchsucht werden sollen (ÖPNV, Taxi,
Parken, Leihräder, Tourismus, Flughafen usw.), und schreibt sie mit den schon vorhandenen Apps nach queue/staedte-tiefe.json.

Reihenfolge: nie geprüfte Städte zuerst, darin Städte mit den wenigsten Apps, bei Gleichstand große Reiseländer zuerst.
Eine Stadt kommt erst 90 Tage nach ihrer letzten Prüfung wieder dran (queue/staedte-versuche.json:
{"staedte": {"<ISO>:<Stadt>": {"am": "JJJJ-MM-TT", "neu": <Anzahl neuer Apps>}}}).

Aufruf: python3 tools/staedte_tiefe.py 30                          (die nächsten 30 Städte nach queue/staedte-tiefe.json)
        python3 tools/staedte_tiefe.py --erledigt ES:Valencia 3 JP:Nara 0   (Prüfung mit Anzahl neuer Apps eintragen)
Ergebnisse mit tools/luecken_einspielen.py einspielen (Feld city = Stadtname wie in der Liste).
© 2026 Timo Feist
"""
import datetime, json, os, sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VERS = os.path.join(HERE, "queue", "staedte-versuche.json")
OUT = os.path.join(HERE, "queue", "staedte-tiefe.json")
TAGE = 90
# Kategorien, die je Stadt üblich sind (Rest bleibt Ländersache)
KAT = ["transit", "taxi", "parking", "micro", "carshare", "tourism", "flights", "rail", "delivery", "safety", "lgbtq"]
today = datetime.date.today()
vers = json.load(open(VERS, encoding="utf-8")) if os.path.exists(VERS) else {"staedte": {}}


def save():
    json.dump({"staedte": dict(sorted(vers["staedte"].items()))}, open(VERS, "w", encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)


if len(sys.argv) > 1 and sys.argv[1] == "--erledigt":
    a = sys.argv[2:]
    if len(a) % 2:
        sys.exit("Aufruf: --erledigt <ISO:Stadt> <Anzahl neuer Apps> [...]")
    for key, n in zip(a[::2], a[1::2]):
        cc, _, stadt = key.partition(":")
        if not stadt:
            sys.exit("Stadt fehlt: " + key)
        vers["staedte"][cc.upper() + ":" + stadt] = {"am": today.isoformat(), "neu": int(n)}
    save()
    print("eingetragen:", len(a) // 2, "Städte")
    sys.exit(0)

n = int(sys.argv[1]) if len(sys.argv) > 1 else 30
data = json.load(open(os.path.join(HERE, "data.json"), encoding="utf-8"))
ww = next((c for c in data["countries"] if c["code"] == "WW"), {"apps": []})
cand = []
for c in data["countries"]:
    cc = c["code"]
    if cc == "WW":
        continue
    gewicht = len(c["apps"]) + sum(len(ci["apps"]) for ci in c.get("cities", []))
    for ci in c.get("cities", []):
        key = cc + ":" + ci["name"]
        last = vers["staedte"].get(key)
        if last and (today - datetime.date.fromisoformat(last["am"])).days < TAGE:
            continue
        cand.append((1 if last else 0, len(ci["apps"]), -gewicht, key, c, ci))
cand.sort(key=lambda x: x[:4])
out = []
for _, _, _, key, c, ci in cand[:n]:
    stadt = {}
    for a in ci["apps"]:
        stadt.setdefault(a["cat"], []).append(a["name"])
    land = {}
    for a in c["apps"]:
        if a["cat"] in KAT:
            land.setdefault(a["cat"], []).append(a["name"])
    for a in ww["apps"]:
        if a["cat"] in KAT and (c["code"] in a.get("countries", []) or a.get("where") == "all"):
            land.setdefault(a["cat"], []).append(a["name"] + " (weltweit)")
    out.append({"cc": c["code"], "land": c["name"], "stadt": ci["name"], "andere_namen": ci.get("match", []),
                "vorhanden_stadt": {k: sorted(set(v)) for k, v in stadt.items()},
                "vorhanden_land": {k: sorted(set(v)) for k, v in land.items()}})
json.dump({"stand": today.isoformat(), "kategorien": KAT, "staedte": out},
          open(OUT, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
print("ausgewählt:", ", ".join(x["cc"] + ":" + x["stadt"] for x in out), "· danach noch offen:", len(cand) - len(out))
