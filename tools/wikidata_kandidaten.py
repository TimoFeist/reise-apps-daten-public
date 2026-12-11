"""Wikidata-Kandidaten: Objekte mit Google-Play-Paket (P3418) und Land (P17), deren Paket noch nicht in data.json steht,
nach queue/wikidata.json. Der Lauf prüft je Eintrag, ob es eine für Touristen nützliche App ist, und spielt sie wie
eine Lücke ein. Quelle: Wikidata (CC0), nur als Hinweis; Beleg (src) bleibt die Seite des Anbieters oder Google Play.

Medien, Banken, Streaming, Spiele usw. fallen schon hier heraus (Liste RAUS). Bearbeitete Einträge stehen unter
"erledigt" und kommen nicht wieder.

Aufruf: python3 tools/wikidata_kandidaten.py                (Liste neu von Wikidata holen, erledigte bleiben)
        python3 tools/wikidata_kandidaten.py --zeigen 30    (die nächsten 30 offenen anzeigen)
        python3 tools/wikidata_kandidaten.py --erledigt Q123 Q456   (als bearbeitet eintragen)
© 2026 Timo Feist
"""
import datetime, json, os, sys, time, urllib.error, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(HERE, "queue", "wikidata.json")
today = datetime.date.today().isoformat()
alt = json.load(open(OUT, encoding="utf-8")) if os.path.exists(OUT) else {"offen": [], "erledigt": {}}

if len(sys.argv) > 1 and sys.argv[1] == "--erledigt":
    for q in sys.argv[2:]:
        alt["erledigt"][q] = today
    alt["offen"] = [x for x in alt["offen"] if x["q"] not in alt["erledigt"]]
    json.dump(alt, open(OUT, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
    print("eingetragen:", len(sys.argv) - 2, "· offen:", len(alt["offen"]))
    sys.exit(0)
if len(sys.argv) > 1 and sys.argv[1] == "--zeigen":
    print(json.dumps(alt["offen"][:int(sys.argv[2]) if len(sys.argv) > 2 else 30], ensure_ascii=False, indent=1))
    sys.exit(0)

# Arten, die für Reisende nicht passen (Wikidata-IDs)
RAUS = {
    # Streaming und Video: Videostreamingdienst, Streaming-Service, Abrufvideo, Over-the-top content, Streaming Media,
    # Videoportal, Musikstreamingdienst, Internetfernsehen, Live-Streaming-Dienst, Podcastverzeichnis
    "Q59152282", "Q63241860", "Q723685", "Q829548", "Q220499", "Q559856", "Q15590336", "Q841645", "Q102336293", "Q24579448",
    # Rundfunk und Presse: Hörfunksender, Fernsehkanal, Fernsehsender, Rundfunkveranstalter, Fernsehnetzwerk,
    # Spartenprogramm, Internetradio, Nachrichtenportal, Nachrichten-Website, Verlag, Zeitung, Tageszeitung, Zeitschrift,
    # Massenmedien, Nachrichtenmedien, Newsaggregator
    "Q14350", "Q2001305", "Q1616075", "Q15265344", "Q1254874", "Q561068", "Q184973", "Q1153191", "Q17232649", "Q2085381",
    "Q11032", "Q1110794", "Q41298", "Q11033", "Q1193236", "Q28933155",
    # Banken und Finanzen: Bank, Kreditinstitut, Kreditgenossenschaft, Neobank, Geschäftsbank, Kryptobörse, Finanzmanagement
    "Q22687", "Q730038", "Q745877", "Q60767305", "Q848507", "Q25401607", "Q4738155",
    # Sonstiges: sozialer Netzwerkdienst, Online-Community, Fußballverein, Sportseite, Sportdatenbank, Profi-Sportliga,
    # COVID-19-App, Singlebörse, Computerspiel, Bildungstechnologie, VPN-Anbieter, Suchmaschine, Browsererweiterung,
    # Chrome-Erweiterung, Chatbot, Mikrobloggen, Online-Filmdatenbank, Automobilhersteller, Automobilmarke
    "Q3220391", "Q6576792", "Q476028", "Q39835986", "Q29043181", "Q15991290", "Q89288125", "Q612825", "Q7889", "Q1068473",
    "Q56240391", "Q4182287", "Q874411", "Q5583816", "Q870780", "Q92438", "Q130735522", "Q786820", "Q10429667",
}


def sparql(q):
    """Abfrage beim Wikidata Query Service, bei 429/5xx mit Pause (Retry-After) bis zu 5 Versuche."""
    for versuch in range(5):
        req = urllib.request.Request("https://query.wikidata.org/sparql", data=urllib.parse.urlencode({"query": q}).encode(),
                                     headers={"User-Agent": "LocalAppFinder-Datenpflege/1.0",
                                              "Accept": "application/sparql-results+json"})
        try:
            return json.loads(urllib.request.urlopen(req, timeout=180).read().decode("utf-8"))["results"]["bindings"]
        except urllib.error.HTTPError as ex:
            if ex.code not in (429, 500, 502, 503, 504) or versuch == 4:
                raise
            time.sleep(int(ex.headers.get("Retry-After") or 30 * (versuch + 1)))
        time.sleep(1)


# Erst nur Objekt und Paket (große Abfragen mit Land, Namen oder Webseite brechen ab), dann den Rest in Blöcken
pakete = sparql("SELECT ?i ?p WHERE { ?i wdt:P3418 ?p }")
namen, typen, webs, laender = {}, {}, {}, {}
ids = sorted({b["i"]["value"].rsplit("/", 1)[1] for b in pakete})
for k in range(0, len(ids), 200):
    werte = " ".join("wd:" + x for x in ids[k:k + 200])
    for b in sparql("SELECT ?i ?cc WHERE { VALUES ?i { %s } ?i wdt:P17 ?c . ?c wdt:P297 ?cc }" % werte):
        laender.setdefault(b["i"]["value"].rsplit("/", 1)[1], set()).add(b["cc"]["value"])
    for b in sparql('SELECT ?i ?l WHERE { VALUES ?i { %s } ?i rdfs:label ?l FILTER(lang(?l) IN ("de","en")) }' % werte):
        qid = b["i"]["value"].rsplit("/", 1)[1]
        if qid not in namen or b["l"].get("xml:lang") == "de":
            namen[qid] = b["l"]["value"]
    for b in sparql("SELECT ?i ?t WHERE { VALUES ?i { %s } ?i wdt:P31 ?t }" % werte):
        typen.setdefault(b["i"]["value"].rsplit("/", 1)[1], set()).add(b["t"]["value"].rsplit("/", 1)[1])
    for b in sparql("SELECT ?i ?w WHERE { VALUES ?i { %s } ?i wdt:P856 ?w }" % werte):
        webs.setdefault(b["i"]["value"].rsplit("/", 1)[1], b["w"]["value"])

data = json.load(open(os.path.join(HERE, "data.json"), encoding="utf-8"))
pk = set()
for c in data["countries"]:
    for a in c["apps"] + [x for ci in c.get("cities", []) for x in ci["apps"]]:
        if a.get("pkg"):
            pk.add(a["pkg"].lower())
items = {}
for b in pakete:
    qid = b["i"]["value"].rsplit("/", 1)[1]
    if qid not in laender:
        continue  # ohne Land lässt sich die App keinem Reiseziel zuordnen
    e = items.setdefault(qid, {"q": qid, "name": namen.get(qid, ""), "pkg": set(), "cc": set(),
                               "typ": typen.get(qid, set()), "web": webs.get(qid, "")})
    e["pkg"].add(b["p"]["value"])
    e["cc"] |= laender[qid]
offen = []
for e in items.values():
    if e["q"] in alt["erledigt"] or e["typ"] & RAUS or {p.lower() for p in e["pkg"]} & pk:
        continue
    offen.append({"q": e["q"], "name": e["name"], "pkg": sorted(e["pkg"]), "cc": sorted(e["cc"]), "typ": sorted(e["typ"]),
                  "web": e["web"], "wikidata": "https://www.wikidata.org/wiki/" + e["q"]})
offen.sort(key=lambda x: (x["cc"][0], x["name"].lower()))
json.dump({"stand": today, "quelle": "Wikidata (CC0)", "offen": offen, "erledigt": alt["erledigt"]},
          open(OUT, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
print("offen:", len(offen), "· erledigt:", len(alt["erledigt"]))
