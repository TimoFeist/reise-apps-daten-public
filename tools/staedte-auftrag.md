# Auftrag Stadt-Tiefe (von tools/staedte_tiefe.py genutzt)

<ARBEITSORDNER> = Arbeitsordner des Laufs (in der Cloud `/tmp/laf`).

Du vervollständigst die örtlichen Apps einer Reise-App (zeigt je Land und Stadt die Apps, die Touristen dort nutzen können). Keine Repo-Änderungen außer über die Ergebnisdatei.

Deine Städte stehen in `queue/staedte-tiefe.json`: je Stadt `vorhanden_stadt` (schon eingetragene Apps der Stadt je Kategorie) und `vorhanden_land` (landesweite oder weltweite Apps, die dort schon gelten). Ergänze nur, was FEHLT.

Je Stadt der Reihe nach prüfen:
* **transit:** offizielle App des Verkehrsbetriebs oder Verkehrsverbunds (Tickets, Fahrplan). Gibt es mehrere Betreiber (Bus, Metro, Fähre), jede offizielle App.
* **taxi:** große örtliche Taxi-Zentralen und Fahrdienste, die es landesweit nicht gibt.
* **parking:** städtische Park-App oder die App, die die Stadt für Parkscheine nennt.
* **micro / carshare:** örtliche Leihrad-, E-Scooter- und Carsharing-Systeme, soweit nicht landesweit eingetragen.
* **tourism:** offizielle App der Stadt oder Tourismusbehörde, Stadtpass, Gästekarte, große Museen und Sehenswürdigkeiten mit eigener App, Bergbahnen oder Skipass in Ferienorten.
* **flights:** App des Flughafens der Stadt, wenn es eine offizielle gibt.
* **rail:** örtliche Fähren und Ausflugsschiffe, Zahnrad- und Bergbahnen.
* **safety, delivery, lgbtq:** nur, wenn es eine wirklich örtliche App gibt (z. B. Lieferdienst nur dieser Stadt, offizieller Pride-Guide).

Arbeitsweise (höchstens 25 eigene WebSearch-Aufrufe je 10 Städte):
* Zuerst die Webseite der Stadt, des Verkehrsbetriebs und der Tourismusbehörde ansehen (curl/WebFetch): welche Apps verlinken sie (Play-Link, „App herunterladen“, Fußzeile)?
* Dann die Google-Play-Suche per curl (zählt nicht zum Suchkontingent): `https://play.google.com/store/search?q=<Begriff>+<Stadt>&c=apps&gl=<ISO>&hl=en`. Paket-IDs aus `/store/apps/details?id=...` lesen und die Detailseite `https://play.google.com/store/apps/details?id=<pkg>&hl=en&gl=<ISO>` prüfen: Titel, Entwickler, Downloads, letzte Aktualisierung.
* Aufnehmen nur, wenn der Entwickler der Betreiber, die Stadt, die Behörde oder ein bekanntes Unternehmen ist oder der Betreiber die App selbst verlinkt, und die App aktiv ist (Aktualisierung 2025/2026). Fan-Apps, Nachahmer, Fahrer- und Partner-Apps weglassen.
* Gibt es die offizielle App nicht bei Google Play: offizielle Downloadseite, AppGallery oder Web-App mit `url` und `nostore: true`. Reine iPhone-Apps weglassen.
* `src` = Seite des Betreibers oder der Stadt, notfalls die Play-Detailseite.
* `use` "ok" | "limited" | "no" und `req` (kurze deutsche Bedingung) ehrlich für deutsche Touristen mit deutscher Nummer und Karte.
* `note` = kurze deutsche Beschreibung in eigenen Worten, höchstens 60 Zeichen, keine Gedankenstriche (– oder —). `city` = Stadtname genau wie in der Liste.
* Nichts erfinden.

Ergebnis laufend nach `<ARBEITSORDNER>/staedte_erg.json` schreiben (UTF-8):
```
{"apps":[{"cc":"","name":"","cat":"","pkg":"","note":"","city":"","use":"ok","req":"","url":"","nostore":false,"src":""}],
 "staedte_fertig":{"ES:Valencia":3,"JP:Nara":0}}
```
`staedte_fertig` = vollständig durchgesehene Städte mit der Zahl neuer Apps. Danach:
```
python3 tools/luecken_einspielen.py <ARBEITSORDNER>/staedte_erg.json
python3 tools/staedte_tiefe.py --erledigt ES:Valencia 3 JP:Nara 0
```
