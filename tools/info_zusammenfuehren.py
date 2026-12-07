#!/usr/bin/env python3
"""Führt eine von einem Werkzeug neu erzeugte Datei (info/*.json, queue/pkg-pruefung.json) mit dem frisch geholten Stand zusammen.

Hintergrund: Die Actions ios-ids.yml und region.yml arbeiten stundenlang auf dem Stand vom Start des Laufs.
Würde danach die ganze Datei überschrieben, gingen Änderungen verloren, die in der Zwischenzeit hochgeladen
wurden (zum Beispiel "fix": true in info/ios.json oder info/pkg.json, siehe ANLEITUNG.md).

Drei Stände je Datei:
  basis    Stand beim Start des Laufs (vor den Werkzeugen)
  neu      Ergebnis der Werkzeuge
  aktuell  frisch geholter Stand von origin/main (wird mit dem Ergebnis überschrieben)

Werte der obersten Ebene, die Objekte sind (zum Beispiel "apps", "cities", "play", "apple", "countries"), werden
Eintrag für Eintrag zusammengeführt, alles andere als Ganzes. Regeln je Eintrag:
  1. Trägt der aktuelle Eintrag eine Markierung von Hand ("fix": true oder "abgelehnt", beides beachten
     tools/ios_ids.py, tools/pkg_suche.py und tools/pkg_quelle.py), gilt der aktuelle Eintrag.
  2. Hat das Werkzeug den Eintrag nicht verändert (neu gleich basis), gilt der aktuelle Stand. So bleiben
     Korrekturen und Löschungen von Hand erhalten, ebenso Einträge, die nur im aktuellen Stand stehen.
  3. Sonst gilt der neue Wert des Werkzeugs (auch wenn das Werkzeug den Eintrag entfernt hat).
Fehlt die Basis-Datei, gilt: Regel 1, sonst der neue Wert, sonst (nur im aktuellen Stand) der aktuelle Wert.

Das Format (Einrückung, Trenner, Zeilenende am Schluss, sortierte Schlüssel) richtet sich nach der neuen Datei.
Ist das Ergebnis gleich dem aktuellen Stand, bleibt die Datei unberührt.
Fehlt die neue Datei oder ist sie unlesbar (Werkzeug abgebrochen), bleibt die aktuelle Datei ebenfalls unberührt.

Aufruf: python3 tools/info_zusammenfuehren.py <basis> <neu> <aktuell>
        python3 -I tools/info_zusammenfuehren.py --selbsttest
© 2026 Timo Feist. Alle Rechte vorbehalten.
"""
import json, os, re, sys

FEHLT = object()  # Eintrag ist in diesem Stand nicht vorhanden
zaehler = {"von_hand": 0, "aktuell": 0, "neu": 0}


def von_hand(w):
    """True, wenn der Eintrag eine Markierung von Hand trägt."""
    return isinstance(w, dict) and (bool(w.get("fix")) or "abgelehnt" in w)


def eintrag(b, g, f, mit_basis):
    """Ein Eintrag: b = basis, g = neu, f = aktuell (jeweils FEHLT möglich). Ergebnis kann FEHLT sein."""
    if von_hand(f):
        if g != f:
            zaehler["von_hand"] += 1
        return f
    if mit_basis:
        if g == b:
            if f != g:
                zaehler["aktuell"] += 1
            return f
        if g != f:
            zaehler["neu"] += 1
        return g
    if g is FEHLT:
        return f
    if g != f:
        zaehler["neu"] += 1
    return g


def zusammenfuehren(b, g, f, mit_basis=True):
    if not (isinstance(g, dict) and isinstance(f, dict)):
        return eintrag(b if mit_basis else FEHLT, g, f, mit_basis)
    if not isinstance(b, dict):
        b = {}
    erg = {}
    for k in list(g) + [k for k in f if k not in g]:
        gv, fv, bv = g.get(k, FEHLT), f.get(k, FEHLT), b.get(k, FEHLT)
        if isinstance(gv, dict) and isinstance(fv, dict) and (bv is FEHLT or isinstance(bv, dict)):
            bd = bv if isinstance(bv, dict) else {}
            teil = {}
            for e in list(gv) + [e for e in fv if e not in gv]:
                w = eintrag(bd.get(e, FEHLT), gv.get(e, FEHLT), fv.get(e, FEHLT), mit_basis)
                if w is not FEHLT:
                    teil[e] = w
            if len(gv) > 1 and list(gv) == sorted(gv):
                teil = dict(sorted(teil.items()))  # das Werkzeug schreibt sortiert
            erg[k] = teil
        else:
            w = eintrag(bv, gv, fv, mit_basis)
            if w is not FEHLT:
                erg[k] = w
    return erg


def format_erkennen(text):
    """Liest Einrückung, Trenner und Zeilenende am Schluss aus dem Text einer JSON-Datei."""
    m = re.match(r"[\[{]\n( *)", text)
    if m:
        art = {"indent": len(m.group(1)), "separators": (",", ": ")}
    else:
        m = re.match(r'\{"(?:[^"\\]|\\.)*"(:\s?)', text)
        art = {"indent": None, "separators": (",", ":") if m and m.group(1) == ":" else (", ", ": ")}
    return art, text.endswith("\n")


def als_text(obj, art, zeilenende):
    return json.dumps(obj, ensure_ascii=False, **art) + ("\n" if zeilenende else "")


def gleich(a, b):
    """Gleich einschließlich Reihenfolge der Schlüssel."""
    return json.dumps(a, ensure_ascii=False) == json.dumps(b, ensure_ascii=False)


def lesen(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def schreiben(p, text):
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def datei(basis, neu, aktuell):
    if not os.path.exists(neu):
        print(f"{aktuell}: keine neue Datei, bleibt wie sie ist")
        return
    g_text = lesen(neu)
    try:
        g = json.loads(g_text)
    except ValueError:
        print(f"{aktuell}: neue Datei unlesbar (Werkzeug abgebrochen?), bleibt wie sie ist")
        return
    if not os.path.exists(aktuell):
        os.makedirs(os.path.dirname(aktuell) or ".", exist_ok=True)
        schreiben(aktuell, g_text)
        print(f"{aktuell}: neu angelegt")
        return
    f = json.loads(lesen(aktuell))
    mit_basis = os.path.exists(basis)
    b = json.loads(lesen(basis)) if mit_basis else None
    for k in zaehler:
        zaehler[k] = 0
    erg = zusammenfuehren(b, g, f, mit_basis)
    if gleich(erg, f):
        print(f"{aktuell}: unverändert")
        return
    if gleich(erg, g):
        schreiben(aktuell, g_text)
    else:
        art, zeilenende = format_erkennen(g_text)
        schreiben(aktuell, als_text(erg, art, zeilenende))
    print(f"{aktuell}: {zaehler['neu']} neu vom Werkzeug, {zaehler['aktuell']} vom aktuellen Stand behalten, "
          f"{zaehler['von_hand']} mit Markierung von Hand behalten" + ("" if mit_basis else " (ohne Basis)"))


def selbsttest():
    import tempfile

    # 1. Drei Stände wie bei info/ios.json
    b = {"apps": {"a": {"id": 0, "checked": "2026-01-01"}, "b": {"id": 1}, "c": {"id": 5}, "d": {"id": 7}}}
    g = {"apps": {"a": {"id": 9, "checked": "2026-12-07"}, "b": {"id": 1}, "c": {"id": 5}, "e": {"id": 3}}}
    f = {"apps": {"a": {"id": 0, "fix": True}, "b": {"id": 2}, "c": {"id": 5}, "d": {"id": 7}, "h": {"id": 4}}}
    erg = zusammenfuehren(b, g, f)["apps"]
    assert erg["a"] == {"id": 0, "fix": True}, "fix von Hand muss gewinnen"
    assert erg["b"] == {"id": 2}, "Korrektur von Hand bei unverändertem Werkzeug-Wert muss bleiben"
    assert erg["c"] == {"id": 5}
    assert "d" not in erg, "vom Werkzeug entfernter Eintrag muss weg sein"
    assert erg["e"] == {"id": 3}, "neuer Eintrag des Werkzeugs fehlt"
    assert erg["h"] == {"id": 4}, "Eintrag nur im aktuellen Stand muss bleiben"
    assert list(erg) == ["a", "b", "c", "e", "h"]

    # 2. Beide geändert ohne Markierung: Werkzeug gewinnt; "abgelehnt" zählt als Markierung
    b = {"apps": {"x": {"pkg": ""}, "y": {"pkg": ""}}}
    g = {"apps": {"x": {"pkg": "neu.x"}, "y": {"pkg": "neu.y"}}}
    f = {"apps": {"x": {"pkg": "hand.x"}, "y": {"pkg": "", "abgelehnt": "neu.y"}}}
    erg = zusammenfuehren(b, g, f)["apps"]
    assert erg["x"] == {"pkg": "neu.x"}
    assert erg["y"] == {"pkg": "", "abgelehnt": "neu.y"}

    # 3. Ohne Basis: Markierung, sonst neu, sonst aktuell
    g = {"apps": {"a": {"id": 1}, "b": {"id": 2}}}
    f = {"apps": {"a": {"id": 5, "fix": True}, "b": {"id": 6}, "c": {"id": 7}}}
    erg = zusammenfuehren(None, g, f, mit_basis=False)["apps"]
    assert erg == {"a": {"id": 5, "fix": True}, "b": {"id": 2}, "c": {"id": 7}}, erg

    # 4. Werte der obersten Ebene als Ganzes, Listen als Ganzes
    b = {"ref": ["AT", "DE"], "checked": "2026-01-01", "systems": [1, 2], "play": {}}
    g = {"ref": ["AT", "DE"], "checked": "2026-12-07", "systems": [1, 2], "play": {"p": {"checked": "2026-12-07"}}}
    f = {"ref": ["AT", "CH", "DE"], "checked": "2026-01-01", "systems": [1], "play": {}}
    erg = zusammenfuehren(b, g, f)
    assert erg["ref"] == ["AT", "CH", "DE"] and erg["checked"] == "2026-12-07" and erg["systems"] == [1]
    assert erg["play"] == {"p": {"checked": "2026-12-07"}}

    # 5. Sortierte Dateien bleiben sortiert
    b = {"cities": {"DE|Berlin": [52.5, 13.4], "FR|Paris": [48.9, 2.3]}}
    g = {"cities": {"DE|Berlin": [52.5, 13.4], "ES|Madrid": [40.4, -3.7], "FR|Paris": [48.9, 2.3]}}
    f = {"cities": {"AT|Wien": [48.2, 16.4], "DE|Berlin": [52.52, 13.41], "FR|Paris": [48.9, 2.3]}}
    erg = zusammenfuehren(b, g, f)["cities"]
    assert list(erg) == ["AT|Wien", "DE|Berlin", "ES|Madrid", "FR|Paris"], list(erg)
    assert erg["DE|Berlin"] == [52.52, 13.41], "Koordinaten von Hand müssen bleiben"

    # 6. Format wird genau getroffen
    probe = {"apps": {"ä|DE": {"id": 1, "l": [1, 2]}}, "ref": ["AT"]}
    for art, zeilenende in (({"indent": 1, "separators": (",", ": ")}, False), ({"indent": 0, "separators": (",", ": ")}, True),
                            ({"indent": None, "separators": (",", ":")}, False), ({"indent": None, "separators": (", ", ": ")}, True)):
        text = als_text(probe, art, zeilenende)
        assert format_erkennen(text) == (art, zeilenende), (text, format_erkennen(text))
        assert als_text(json.loads(text), *format_erkennen(text)) == text

    # 7. Ganzer Ablauf mit Dateien
    with tempfile.TemporaryDirectory() as d:
        p = lambda *n: os.path.join(d, *n)
        schreiben(p("basis.json"), json.dumps({"apps": {"a": {"id": 0}, "b": {"id": 1}}}, indent=0) + "\n")
        neu_text = json.dumps({"apps": {"a": {"id": 4}, "b": {"id": 1}, "c": {"id": 2}}}, ensure_ascii=False, indent=0) + "\n"
        schreiben(p("neu.json"), neu_text)
        # a) aktuell = basis: Ergebnis gleich neu, Datei byte-genau wie neu
        schreiben(p("aktuell.json"), lesen(p("basis.json")))
        datei(p("basis.json"), p("neu.json"), p("aktuell.json"))
        assert lesen(p("aktuell.json")) == neu_text
        # b) aktuell mit fix von Hand und neuem Eintrag: zusammengeführt im Format von neu
        schreiben(p("aktuell.json"), json.dumps({"apps": {"a": {"id": 0, "fix": True}, "b": {"id": 1}, "z": {"id": 8}}}, indent=1))
        datei(p("basis.json"), p("neu.json"), p("aktuell.json"))
        t = lesen(p("aktuell.json"))
        assert gleich(json.loads(t), {"apps": {"a": {"id": 0, "fix": True}, "b": {"id": 1}, "c": {"id": 2}, "z": {"id": 8}}}), t
        assert t.startswith('{\n"apps": {\n"a": {') and t.endswith("}\n"), t
        # c) Ergebnis gleich aktuell: Datei bleibt unberührt (auch ihr Format)
        alt = lesen(p("aktuell.json"))
        datei(p("basis.json"), p("neu.json"), p("aktuell.json"))
        assert lesen(p("aktuell.json")) == alt
        # d) keine oder abgebrochene neue Datei: nichts passiert; e) keine aktuelle Datei: neue wird übernommen
        datei(p("basis.json"), p("fehlt.json"), p("aktuell.json"))
        assert lesen(p("aktuell.json")) == alt
        schreiben(p("kaputt.json"), neu_text[:20])
        datei(p("basis.json"), p("kaputt.json"), p("aktuell.json"))
        assert lesen(p("aktuell.json")) == alt
        datei(p("basis.json"), p("neu.json"), p("unter", "leer.json"))
        assert lesen(p("unter", "leer.json")) == neu_text
    print("Selbsttest ok")


def main(argv):
    if argv == ["--selbsttest"]:
        selbsttest()
        return 0
    if len(argv) != 3:
        print(__doc__)
        return 2
    datei(*argv)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
