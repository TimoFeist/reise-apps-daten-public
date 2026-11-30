"""Prüft, in welchen Ländern eine App im Google Play Store und im Apple App Store erhältlich ist.

Viele Apps gibt es nur im Store ihres Landes (zum Beispiel nur mit einem Google-Konto aus Japan).
Dieses Werkzeug misst das für die Länder unserer Sprachen (REF) und das Land, unter dem die App bei uns steht.

Google Play: Die Seite play.google.com/store/apps/details?id=<paket>&gl=<land> zeigt den Knopf „Install“
(itemprop="offers") nur, wenn die App in diesem Land erhältlich ist. Erst werden DE und US geprüft;
fehlt die App in einem der beiden, werden alle REF-Länder und das eigene Land geprüft.
Apple: offizielle Abfrage itunes.apple.com/lookup?id=…&country=<land> (bis 150 IDs je Abfrage).

Ergebnis info/region.json:
  {"play": {"<paket>": {"no": ["AT", …], "checked": "JJJJ-MM-TT"}},
   "apple": {"<id>": {"no": [...], "checked": "…"}}}
"no" fehlt = überall erhältlich, wo geprüft wurde. "weg": true = gar nicht (mehr) im Store.
merge_raw.py setzt daraus "pn" (Play) und "an" (Apple) an jede App: Länder aus REF, in denen sie fehlt.
Aufruf: python3 tools/region.py [play|apple|beide] [max. Anzahl Pakete]   © 2026 Timo Feist
"""
import datetime, gzip, json, os, re, sys, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(HERE, "info", "region.json")
# Länder der 31 Sprachen der App und die größten weiteren Märkte unserer Nutzer
REF = ["AL", "AT", "AU", "BE", "BG", "BR", "CA", "CH", "CY", "CZ", "DE", "DK", "EE", "ES", "FI", "FR", "GB", "GR", "HR",
       "HU", "IE", "IS", "IT", "LT", "LU", "LV", "MT", "NL", "NO", "PL", "PT", "RO", "RS", "SE", "SI", "SK", "TR", "UA", "US"]
PKG = re.compile(r"^[A-Za-z0-9_]+(\.[A-Za-z0-9_]+)+$")
heute = datetime.date.today()


def laden():
    data = json.load(open(os.path.join(HERE, "data.json"), encoding="utf-8"))
    play, apple = {}, {}
    for c in data["countries"]:
        for lst in [c["apps"]] + [ci["apps"] for ci in c.get("cities", [])]:
            for a in lst:
                heim = {c["code"]} if c["code"] != "WW" else set()
                p = a.get("pkg")
                if p and PKG.match(p) and not a.get("dl") and not a.get("nostore"):
                    play.setdefault(p, set()).update(heim)
                if a.get("ios"):
                    apple.setdefault(str(a["ios"]), set()).update(heim)
    return play, apple


def faellig(e, tage_ok=60, tage_no=30):
    if not e:
        return True
    try:
        alter = (heute - datetime.date.fromisoformat(e.get("checked", "2000-01-01"))).days
    except ValueError:
        return True
    return alter > (tage_no if e.get("no") or e.get("weg") else tage_ok)


def holen(url, kopf=None):
    """Gibt (status, text) zurück, status 0 = Fehler."""
    req = urllib.request.Request(url, headers=dict({"User-Agent": "Mozilla/5.0", "Accept-Language": "en",
                                                    "Accept-Encoding": "gzip"}, **(kopf or {})))
    for v in range(4):
        try:
            r = urllib.request.urlopen(req, timeout=30)
            b = r.read()
            if r.headers.get("Content-Encoding") == "gzip":
                b = gzip.decompress(b)
            return 200, b.decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return 404, ""
            time.sleep(15 * (v + 1) if e.code in (403, 429) else 5)
        except Exception:
            time.sleep(5)
    return 0, ""


def play_land(p, gl):
    st, s = holen("https://play.google.com/store/apps/details?id=%s&hl=en&gl=%s" % (p, gl))
    if st == 404:
        return "weg"
    if st != 200:
        return None
    if 'itemprop="offers"' in s or ">Install<" in s:
        return True
    # Seite ohne Kopf (Fehlerseite) nicht als „fehlt“ werten
    return False if 'og:title' in s else None


def play_eins(p, heim):
    ergebnis = {}
    for gl in ["DE", "US"]:
        ergebnis[gl] = play_land(p, gl)
    if any(v is None for v in ergebnis.values()):
        return p, None
    if all(v == "weg" for v in ergebnis.values()):
        return p, {"weg": True}
    if all(v is True for v in ergebnis.values()):
        return p, {}
    for gl in sorted((set(REF) | heim) - set(ergebnis)):
        ergebnis[gl] = play_land(p, gl)
        if ergebnis[gl] is None:
            return p, None
    return p, {"no": sorted(gl for gl, v in ergebnis.items() if v is not True)}


def play(idx, limit):
    pkgs, _ = laden()
    todo = [p for p in sorted(pkgs) if faellig(idx.get(p))][:limit]
    print("Google Play: zu prüfen", len(todo), "von", len(pkgs), flush=True)
    t0 = time.time()
    with ThreadPoolExecutor(8) as ex:
        for i, (p, e) in enumerate(ex.map(lambda p: play_eins(p, pkgs[p]), todo)):
            if e is not None:
                e["checked"] = heute.isoformat()
                idx[p] = e
            if i % 100 == 0:
                print(i, "%.0f s" % (time.time() - t0), p, e, flush=True)
                speichern()
    for p in list(idx):
        if p not in pkgs:
            del idx[p]


def apple(idx, limit):
    _, ids = laden()
    todo = [i for i in sorted(ids) if faellig(idx.get(i))][:limit]
    print("Apple: zu prüfen", len(todo), "von", len(ids), flush=True)
    # Je Land die IDs, die dort geprüft werden: alle für REF, sonst nur die mit diesem Heimatland
    je_land = {gl: list(todo) for gl in REF}
    for i in todo:
        for h in ids[i]:
            if h not in je_land:
                je_land.setdefault(h, []).append(i)
    da = {i: set() for i in todo}
    geprueft = {i: set() for i in todo}
    for n, (gl, lst) in enumerate(sorted(je_land.items())):
        for k in range(0, len(lst), 150):
            teil = lst[k:k + 150]
            st, s = holen("https://itunes.apple.com/lookup?id=%s&country=%s&entity=software" % (",".join(teil), gl.lower()))
            time.sleep(3.2)
            if st != 200:
                continue
            try:
                for r in json.loads(s).get("results", []):
                    if str(r.get("trackId")) in da:
                        da[str(r["trackId"])].add(gl)
            except ValueError:
                continue
            for i in teil:
                geprueft[i].add(gl)
        if n % 10 == 0:
            print("Apple", n, gl, flush=True)
    for i in todo:
        if not geprueft[i] >= set(REF):
            continue  # nicht vollständig geprüft, beim nächsten Lauf wieder
        if not da[i]:
            idx[i] = {"weg": True, "checked": heute.isoformat()}
        else:
            no = sorted(geprueft[i] - da[i])
            idx[i] = dict({"no": no} if no else {}, checked=heute.isoformat())
    for i in list(idx):
        if i not in ids:
            del idx[i]


alles = json.load(open(OUT, encoding="utf-8")) if os.path.exists(OUT) else {}
alles.setdefault("play", {})
alles.setdefault("apple", {})


def speichern():
    tmp = OUT + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        json.dump({"ref": REF, "play": dict(sorted(alles["play"].items())), "apple": dict(sorted(alles["apple"].items()))},
                  f, ensure_ascii=False, indent=0, sort_keys=False)
        f.write("\n")
    os.replace(tmp, OUT)


if __name__ == "__main__":
    was = sys.argv[1] if len(sys.argv) > 1 else "beide"
    limit = int(sys.argv[2]) if len(sys.argv) > 2 else 100000
    if was in ("play", "beide"):
        play(alles["play"], limit)
        speichern()
    if was in ("apple", "beide"):
        apple(alles["apple"], limit)
        speichern()
    n_p = sum(1 for e in alles["play"].values() if e.get("no"))
    n_a = sum(1 for e in alles["apple"].values() if e.get("no"))
    print("fertig: Play", len(alles["play"]), "geprüft,", n_p, "regional; Apple", len(alles["apple"]), "geprüft,", n_a, "regional")
