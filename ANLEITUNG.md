# Anleitung: Länder ergänzen

Diese Datei beschreibt, wie neue Länder in `data.json` kommen. Sie ist für die automatischen Läufe und für Handarbeit gleich.

## Ablauf pro Land

1. Nächstes Land aus der Warteliste deines Kontinents `queue/<kontinent>.json` (`todo`, von oben) nehmen. Steht `"recheck": true` dabei, ist das Land schon drin und wird mit den aktuellen Regeln neu abgerufen.
2. Quelle finden: WebSearch `bento.travel <Englischer Ländername> apps` mit `allowed_domains: ["bento.travel","www.bento.travel"]`. Die Länderseite ist meist `https://www.bento.travel/<slug>`.
3. Länderseite mit WebFetch und genau diesem Prompt abrufen:

   > Return ONLY valid minified JSON, no prose. Schema: {"updated":"<Last updated text or empty>","note":"<one German sentence, the most important practical tip from the 'What to know' section, max 140 chars>","apps":[{"name":"","cat":"","pkg":"","ess":true,"note":"","city":"","use":"ok","req":""}]}. Include every app listed on the page EXCEPT: Guac, bento.travel, WhatsApp, Google Translate, Google Maps, any eSIM app. cat must be one of: entry (visa/arrival/customs), transit (city public transport), rail (trains, long-distance bus, ferries), taxi (ride hailing/taxi), carshare (car rental/sharing), micro (bike/scooter), parking, maps (navigation apps other than Google Maps), delivery (food/grocery delivery, restaurants), payment, tourism (attractions, city passes, tours), shopping, safety (emergency, weather warnings), flights, hotels, lgbtq (LGBTQ+ community, dating, gay/queer travel guides), misc. pkg = the Android package id exactly as in the page's Google Play link (id=...), empty if none shown. ess = true if marked Essential. note = short German description, max 60 chars, in your own words. city = English city name if the app only works in one specific city, else empty. use = "no" if the page says a foreign visitor cannot really use it (needs a local phone number, local bank account, local ID, residence or local SIM), "limited" if usable with conditions (e.g. guest mode only, NFC card needed, some features need a local number), otherwise "ok". req = short German note naming the condition (e.g. "Lokale Telefonnummer nötig", "Nur mit lokalem Bankkonto"), empty if use is ok.

4. **Nutzbarkeit für Ausländer prüfen.** Ziel: Für jede App ist klar, ob ein Tourist mit deutscher Handynummer und deutscher Karte sie nutzen kann. Bei Bezahl-Apps, Banking und allen Apps, bei denen die Quelle nichts zur Registrierung sagt, aber eine lokale Nummer, ein lokales Konto oder ein Ausweis typisch ist, mit einer kurzen Suche nachprüfen. Bedingungen in `req` eintragen, `use` entsprechend setzen. Apps mit `use: "no"` bleiben drin, die App zeigt sie ganz unten unter „Nur mit Voraussetzungen“; `req` muss dann sagen, was nötig ist (z. B. „Norwegische Telefonnummer nötig“).
5. Ergebnis als `raw/<ISO>.json` speichern und `"src": "<URL der Länderseite>"` ergänzen.
6. **Fehlende Kategorien gezielt suchen.** Die Länderseite listet oft nur das Wichtigste. Deshalb pro Land zusätzlich je eine Suche (mode standard, bei dünnem Ergebnis extended) für:
   * Carsharing und Mietwagen per App (`carshare`)
   * E-Scooter und Leihräder (`micro`)
   * Taxi und Fahrdienste (`taxi`), falls die Länderseite weniger als 2 nennt
   * Essens- und Lebensmittellieferung (`delivery`), falls die Länderseite weniger als 2 nennt
   Bevorzugt Betreiberseiten, offizielle Stadt- oder Tourismusseiten und aktuelle Artikel (2025/2026). Nur Apps, die es laut Quelle aktuell gibt, mit `use`/`req` wie in Punkt 4 (bei Carsharing typisch: Führerschein-Prüfung in der App, Mindestalter, Kreditkarte). Treffer mit eigenem `src` in dieselbe `raw/<ISO>.json` schreiben.
7. **LGBTQ+ (Kategorie `lgbtq`).**
   * Rechtslage und Sicherheit für LGBTQ+-Reisende prüfen, bevorzugt in den Reise- und Sicherheitshinweisen des Auswärtigen Amts (Abschnitt zu besonderen Strafrechtsbestimmungen) oder bei ILGA World. Ergebnis als ein sachlicher deutscher Satz in `"lgbtq_note"` und Quelle in `"lgbtq_src"` in `raw/<ISO>.json` (z. B. „Gleichgeschlechtliche Handlungen sind strafbar, Dating-Apps werden von der Polizei überwacht.“ oder „Keine strafrechtlichen Einschränkungen, offene Szene in den Großstädten.“).
   * Ist eine weltweite Dating-App (z. B. Grindr) im Land gesperrt oder gefährlich, einen Eintrag mit gleichem `name`/`pkg`, `cat: "lgbtq"`, `use: "no"` und passendem `req` schreiben.
   * Lokale LGBTQ+-Apps und offizielle Pride-/Community-Guides der großen Städte nur mit Quelle aufnehmen.
8. **Städte ergänzen.** Für die 3 bis 5 meistbesuchten Städte des Landes je eine Suche nach der offiziellen ÖPNV-App, dem offiziellen Stadtpass bzw. der Tourismus-App und, falls üblich, der Park-App. Nur aufnehmen, wenn eine offizielle Quelle (Verkehrsbetrieb, Stadt, Tourismusbehörde) die App nennt und `use`/`req` wie in Punkt 4 gesetzt sind. Einträge mit `"city": "<englischer Stadtname>"` und eigenem `"src"` in dieselbe `raw/<ISO>.json` schreiben.
9. Gibt es keine bento-Seite: mit 2 bis 4 Suchen offizielle Quellen finden (Verkehrsbetrieb, Tourismusbehörde, Regierung) und `raw/<ISO>.json` im gleichen Format von Hand schreiben, jede App mit `src`. `pkg` nur, wenn der Paketname in einer Quelle steht. Findet sich nichts Belastbares (z. B. sehr kleine Gebiete), Land ohne Datei als erledigt markieren und im Lauf-Bericht nennen.
10. **Bestehende Einträge des Landes prüfen** (nur wenn das Land schon in `data.json` steht): Einträge ohne `src` und ohne `"mine": true` nachprüfen: bestätigen (als Eintrag mit `src` in `raw/<ISO>.json`) oder, wenn es die App nicht mehr gibt, unter `discontinued` eintragen. Bei Timos eigenen Apps (`"mine": true`) nur prüfen, ob Ausländer sie nutzen können, und das Ergebnis als Eintrag mit gleichem `name`/`pkg` und `use`/`req` in `raw/<ISO>.json` schreiben; `merge_raw.py` übernimmt dann nur diesen Hinweis. Eigene Apps nie löschen.
11. In `raw/<ISO>.json` `"fetched": "<heutiges Datum>"` setzen. Apps, die laut Quelle eingestellt wurden, in `"discontinued": [{"name": "", "pkg": "", "src": ""}]` eintragen; `merge_raw.py` entfernt sie (eigene Apps werden nur markiert).
    Hat eine App einen neuen Paketnamen oder gibt es sie nur noch im Web bzw. als APK, in `"replace": [{"old": "<alter pkg>", "pkg": "<neuer pkg>", "name": "", "note": "", "url": "", "nostore": false, "src": ""}]` eintragen. Das gilt auch für Timos eigene Einträge; den neuen Paketnamen vorher auf play.google.com prüfen.
12. Land in `queue/<kontinent>.json` von `todo` nach `done` verschieben.

## Weitere Quellen, wenn nichts Spezielles zu finden ist

Findet sich bei bento.travel, beim Betreiber oder bei Stadt und Tourismusbehörde nichts, der Reihe nach weitersuchen. Erst wenn alle Stufen leer sind, gilt ein Land oder eine Stadt als „nichts Belegtes“.
1. **Google Play Suche:** `https://play.google.com/store/search?q=<Ort>+<Begriff>&c=apps&gl=<ISO>` (Begriffe: taxi, bus, metro, transit, ferry, parking, tourism, visa, weather, delivery). Treffer zählen nur, wenn der Entwickler der Betreiber, die Stadt, die Behörde oder ein bekanntes Unternehmen ist.
2. **Apple App Store:** Suchschnittstelle `https://itunes.apple.com/search?term=<Begriff>+<Ort>&country=<iso klein>&entity=software&limit=25` (Felder `trackName`, `sellerName`, `trackViewUrl`, `primaryGenreName`). Gibt es den Ländercode im App Store nicht (Antwort 400), mit `country=us` und dem Ortsnamen im Suchbegriff suchen. Die App-Store-Seite darf `src` sein, wenn `sellerName` der Betreiber ist. Für die Android-App trotzdem den Paketnamen bei Google Play suchen und prüfen; gibt es keine Android-Version, nur mit Web-Angebot (`url` + `nostore: true`) aufnehmen.
3. **Huawei AppGallery:** `https://appgallery.huawei.com/search/<Begriff>` (wichtig vor allem für China und Länder, in denen Google-Dienste fehlen). Wie beim App Store: als Beleg nutzbar, Eintrag braucht Play-Paket oder Web-Angebot.
4. **Weitere Belege:** Seiten des Auswärtigen Amts (Einreise, Notfall), Flughafen-Seiten (Taxi, Transfer), Fährgesellschaften, nationale Wetterdienste, Seiten von Mobilfunkanbietern (Bezahl-Apps) und aktuelle Reiseartikel 2025/2026.
5. **Weltweite Apps prüfen:** Ist in einem Land wirklich kein lokaler Anbieter belegbar, prüfen, ob weltweite Apps dort laut Anbieter-Standortliste funktionieren (Uber, Bolt, inDrive, Yango, Careem, Grab, Moovit, Rome2Rio, Wolt, Glovo usw.), und dann beim Eintrag in `WW` das Land in `countries` ergänzen.

Alle Regeln gelten weiter: nichts erfinden, Paketnamen selbst prüfen, `use`/`req` ehrlich setzen.

**Nicht offiziell heißt nicht streichen:** Ist eine App nicht eindeutig vom Betreiber, zuerst die offizielle App suchen. Auf der Seite des Betreibers, der Stadt oder Behörde nachsehen, welche App sie verlinkt und wo man sie bekommt: Google Play, offizielle Downloadseite (`url` + `nostore: true`), AppGallery oder Web-App. Eine App eines Dienstleisters gilt als offiziell, wenn der Betreiber sie verlinkt; `src` ist dann diese Betreiberseite. Nur wenn belegt keine offizielle App existiert, die Drittanbieter-App weglassen.

## Automatische Store-Prüfung (wöchentlich)

Die GitHub Action „Store-Prüfung“ ruft jeden Montag alle Paketnamen bei Google Play ab (`tools/store_check.py`) und schreibt Auffälligkeiten nach `queue/store-pruefung.json`: Apps, die es nicht mehr gibt, und Apps, deren Play-Titel sich stark geändert hat. Jeder Pflege-Lauf arbeitet diese Liste zuerst ab: Nachfolger oder Web-Angebot suchen und per `replace` eintragen, sonst `discontinued`. Erledigte Einträge aus der Liste entfernen.

## iPhone-Versionen (täglich, automatisch)

Die GitHub Action „iPhone-Apps zuordnen“ sucht zu jeder App die iPhone-Version über die Apple-Suche (`tools/ios_ids.py`, bis zu 1200 Apps pro Tag) und schreibt sie nach `info/ios.json`. Zugeordnet wird nur, wenn Bundle-ID gleich Paketname ist oder Name und Anbieter (laut Google Play) zusammenpassen. `merge_raw.py` setzt daraus `"ios": <App-Store-ID>` an jeder App. Apps ohne Treffer stehen mit `"id": 0` drin und werden nach 30 Tagen neu gesucht. Eine falsche Zuordnung von Hand in `info/ios.json` auf `"id": 0, "fix": true` setzen (oder die richtige ID mit `"fix": true`). `ios` nie in `raw/` eintragen.

## Länder-Infos von Hand (info/info-ergaenzt.json)

Notruf, Stecker, Spannung und Vorwahl kommen aus Wikidata (`info/wikidata.py`). Fehlt dort ein Wert (oft bei kleinen Inseln und Überseegebieten), kann er belegt in `info/info-ergaenzt.json` stehen: je Land das Feld (`emergency`, `plugs`, `voltage`, `calling`, gleiches Format wie in Wikidata) und `<feld>_src` mit der Quelle (Behörde, Netzbetreiber, Tourismusbehörde, sonst eine verlässliche Übersicht). `merge_raw.py` nimmt einen Wert nur, wenn Wikidata das Feld nicht liefert und eine Quelle dabeisteht. Die genutzten Quellen landen als `src_more` (Feld -> Adresse) in den Länder-Infos, App und Web nennen sie unter „Weitere Angaben“ neben Wikidata.

## Feiertage und Stadt-Koordinaten (automatisch)

Dieselbe tägliche Action lädt einmal pro Woche die gesetzlichen Feiertage aller Länder für dieses und nächstes Jahr (`tools/feiertage.py`, Quelle date.nager.at, nach `info/feiertage.json`) und sucht Koordinaten für neue Städte (`tools/city_geo.py`, Open-Meteo/GeoNames CC BY 4.0, nach `info/stadt-koordinaten.json`). `merge_raw.py` setzt daraus `info.holidays` (ab gestern etwa 400 Tage) und `ll` an jeder Stadt. Falsche Koordinaten von Hand in `info/stadt-koordinaten.json` korrigieren. Nichts davon in `raw/` eintragen.

## Fehlende Paketnamen (automatisch)

Dieselbe Action sucht für Apps ohne `pkg` (außer `nostore`/`dl`) den Google-Play-Eintrag (`tools/pkg_suche.py`, bis zu 400 pro Tag, nach `info/pkg.json`). Übernommen wird nur, wenn der Play-Titel zum Namen passt und ein Beleg dazukommt: gleiche Domain wie `url`/`src` (`domain`), Behördendomain desselben Landes (`gov`), gleicher Name mit diesem Paket in einem anderen Land (`daten`), gleicher Anbieter wie die iPhone-Version (`apple`) oder Titel und Entwickler beginnen eindeutig mit dem Namen (`anbieter`). Die beiden schwachen Belege `daten` und `anbieter` trägt der tägliche Lauf nicht selbst ein, sondern setzt sie als `vorschlag` auf die Prüfliste (Erstlauf am 23.11.2026 mit `--alle` und Durchsicht von Hand, 33 Fehlgriffe als `abgelehnt` gesperrt). `merge_raw.py` setzt daraus `pkg`, wenn der Eintrag keinen hat. Alles ohne sicheren Treffer steht mit Kandidaten in `queue/pkg-pruefung.json`; den richtigen Paketnamen dann von Hand in `info/pkg.json` als `{"pkg": "...", "fix": true}` eintragen (oder direkt in `raw/`). Falsche Zuordnung: `{"pkg": "", "fix": true}`.

## App-Logos (automatisch)

Dieselbe Action sucht zu jeder App mit Paketname die Adresse ihres Logos auf der Google-Play-Seite (`tools/icons.py`, nach `info/icons.json`, gefundene alle 30 Tage, fehlende alle 14 Tage neu). Es werden keine Bilder gespeichert oder über unsere Server verteilt: `merge_raw.py` setzt nur `"ic"` (Pfad hinter `https://play-lh.googleusercontent.com/`) an jede App, App und Web-Version laden das Logo direkt von Google Play. `ic` nie in `raw/` eintragen.

**Store-Regionen** (`tools/region.py`, Action `region.yml` jeden Mittwoch): Viele Apps gibt es nur im Store ihres Landes. Das Werkzeug prüft je Paket die Google-Play-Seite mit `gl=<Land>` (der Knopf „Install“ bzw. `itemprop="offers"` erscheint nur, wo die App erhältlich ist; erst DE und US, fehlt sie in einem, dann alle Länder aus `REF` und das eigene Land) und je App-Store-ID die offizielle Abfrage `itunes.apple.com/lookup?country=`. Ergebnis `info/region.json`, daraus setzt `merge_raw.py` `"pn"` (Play) und `"an"` (Apple): Länder aus `data["region_ref"]`, in denen die App fehlt, `["*"]` = in keinem. App und Web zeigen damit „Google-Konto aus … nötig“ bzw. „Apple-ID aus … nötig“. `pn`/`an` nie in `raw/` eintragen.

## Leihräder, E-Scooter und Carsharing aus GBFS (automatisch)

Dieselbe tägliche Action liest die offene Liste aller GBFS-Systeme von MobilityData (`tools/gbfs.py`, Lizenz CC BY 3.0, nach `info/gbfs.json`). Aus dem Feed jedes Betreibers kommen nur Name, Ort, Fahrzeugarten und die offizielle Android-App; jeder Paketname wird bei Google Play geprüft. `merge_raw.py` (`add_gbfs`) baut daraus bei jedem Lauf neu Einträge mit `"auto": "gbfs"`: Kategorie `micro` (bei reinen Auto-Systemen `carshare` mit Hinweis Führerscheinprüfung), in der Stadt, wenn das System nur in einer unserer Städte fährt, sonst auf Landesebene mit den Orten in `note` (höchstens 12 je Land, Systeme mit vielen Orten zuerst). Steht die App im Land schon (gleicher Paketname), passiert nichts; weltweite Apps mit Länderliste (z. B. Lime, Voi, Bolt) bekommen nur das Land dazu. `auto`-Einträge nie in `raw/` kopieren oder von Hand ändern; Korrekturen als normaler Eintrag mit gleichem `pkg` in `raw/<ISO>.json`, der hat Vorrang.

## Lücken füllen (wöchentlich, Aufgabe „laf-luecken-fuellen“)

`python3 tools/luecken.py` schreibt alle Länder mit einer leeren Kernkategorie nach `queue/luecken.json` (transit, rail, taxi, carshare, micro, parking, delivery, payment, tourism, safety, entry; `entry` nicht für EU/EWR/Schweiz). Weltweite Apps zählen nur mit Länderliste. Länder mit vielen Einträgen kommen zuerst. Wer eine Lücke ohne Ergebnis gesucht hat, trägt sie als leer ein; sie ruht dann 60 Tage (`info/luecken-versuche.json`).

Ablauf je Lauf: Liste erzeugen, die ersten etwa 120 Lücken recherchieren (Regeln wie oben: offizielle Quellen, Paketname bei Google Play geprüft, `use`/`req` ehrlich, `note` max. 60 Zeichen ohne Gedankenstriche, nur iPhone = weglassen), Ergebnis als
`{"apps": [{"cc","name","cat","pkg","note","city","use","req","url","nostore","src"}], "leer": [{"cc","cat","notiz"}]}`
speichern und mit `python3 tools/luecken_einspielen.py <datei>` einspielen. Das Werkzeug prüft die Einträge, schreibt `raw/<ISO>.json` und merkt sich die Versuche. Danach `merge_raw.py`, `tools/luecken.py` neu, committen und pushen.

## Vollständigkeit (wöchentlich, gleiche Aufgabe)

Ziel ist nicht eine App je Kategorie, sondern alle, die Touristen im Land nutzen können. `python3 tools/tiefe.py 12` wählt die nächsten 12 Länder (große Reiseziele zuerst) und schreibt sie mit den schon vorhandenen Apps je Kategorie nach `queue/tiefe.json`. Den Auftrag für die Recherche enthält `tools/tiefe-auftrag.md` (Hauptwerkzeug Google-Play-Suche je Land, Entwickler und Aktualität prüfen). Ergebnisse wie bei den Lücken mit `tools/luecken_einspielen.py` einspielen (es überspringt Apps, die im Land schon stehen), dann `python3 tools/tiefe.py --erledigt <ISO ...>`. Jedes Land kommt nach 45 Tagen wieder dran (`info/tiefe-versuche.json`).

## Stadt-Tiefe (täglich, Cloud-Aufgabe „Länder und Apps“)

Viele Städte haben nur eine oder zwei Apps. `python3 tools/staedte_tiefe.py 30` wählt die nächsten 30 Städte (nie geprüfte zuerst, darin die mit den wenigsten Apps, große Reiseländer zuerst) und schreibt sie mit den schon vorhandenen Stadt- und Landes-Apps nach `queue/staedte-tiefe.json`. Den Auftrag enthält `tools/staedte-auftrag.md`: je Stadt offizielle Apps für ÖPNV, Taxi-Zentrale, Parken, Leihräder, Tourismus, Flughafen, Fähren und Bergbahnen, zuerst auf den Seiten der Stadt und des Betreibers, dann per Google-Play-Suche. Ergebnisse mit `tools/luecken_einspielen.py` einspielen, danach `python3 tools/staedte_tiefe.py --erledigt <ISO:Stadt> <Anzahl neuer Apps> ...`. Jede Stadt kommt nach 90 Tagen wieder dran (`queue/staedte-versuche.json`).

## Flughafen-Apps (täglich, Cloud-Aufgabe „Länder und Apps“)

`info/flughaefen.json` enthält die großen Linienflughäfen aus OurAirports (ourairports.com/data, gemeinfrei), die GitHub Action „App-Kandidaten“ lädt sie im Januar, April, Juli und Oktober neu (`python3 tools/flughaefen.py --aktualisieren`). `python3 tools/flughaefen.py 20` schreibt die nächsten 20 Flughäfen, zu denen noch keine App passt, nach `queue/flughaefen.json` (Flughäfen in Städten der App zuerst, mit den Flug-Apps, die im Land schon stehen). Je Flughafen auf der Seite des Betreibers nachsehen, ob er eine offizielle App verlinkt, und den Paketnamen bei Google Play prüfen. Gibt es keine, nichts eintragen. Neue Apps mit `cat: "flights"` und `city` = Stadt der App (sonst leer) über `tools/luecken_einspielen.py` einspielen, danach `python3 tools/flughaefen.py --erledigt <IATA> <Anzahl neuer Apps> ...`. Ein Flughafen kommt nach 180 Tagen wieder dran (`queue/flughafen-versuche.json`).

## Wikidata-Kandidaten (täglich, Cloud-Aufgabe „Länder und Apps“)

`python3 tools/wikidata_kandidaten.py` holt alle Wikidata-Objekte (CC0) mit Google-Play-Paket (P3418) und Land, deren Paket noch nicht in `data.json` steht, und schreibt sie nach `queue/wikidata.json` (Medien, Banken, Streaming, Spiele u. ä. fallen schon heraus, bearbeitete bleiben unter `erledigt`). Die GitHub Action „App-Kandidaten“ holt die Liste am 1. jedes Monats neu (der Wikidata-Dienst bremst bei vielen Abfragen, das Werkzeug wartet dann selbst). Der Lauf nimmt mit `--zeigen 30` die nächsten 30 und entscheidet je Eintrag: Ist es eine App, die Touristen im Land nutzen (Verkehr, Taxi, Parken, Tourismus, Lieferdienst, Einkauf, Flughafen, Airline, Wetter, Notruf)? Dann wie jede andere App prüfen (Google-Play-Seite, Entwickler, Aktualität, `use`/`req`) und einspielen; `src` ist die Seite des Anbieters oder die Play-Seite, nie Wikidata allein. Danach alle 30 mit `--erledigt <Q-IDs>` abhaken, auch die unpassenden.

## Sehenswürdigkeiten (monatlich, GitHub Action „App-Kandidaten“)

`python3 tools/sehenswuerdigkeiten.py [Anzahl | ISO|Stadt ...]` schreibt je Stadt die Orte, zu denen Touristen gehen, nach `info/sehenswuerdigkeiten.json`; `merge_raw.py` hängt sie als `sights` an die Städte in `data.json`, App und Web-Version zeigen sie als eigene Seite „Sehenswürdigkeiten“ mit Karte (getrennt von den LGBTQ+-Orten). Quelle ist Wikidata (CC0): alle Objekte bis 10 km um die Stadt mit mindestens 3 Wikipedia-Artikeln, eingeteilt in 13 Kategorien (Freizeitparks, Zoos & Aquarien, Museen, Parks & Gärten, Burgen & Schlösser, Kirchen & Tempel, Historische Stätten, Aussichtspunkte, Strände & Natur, Plätze & Märkte, Theater & Konzerte, Stadien, Wahrzeichen & Denkmäler), je Kategorie die bekanntesten (Höchstzahlen `MAX` im Werkzeug). Freizeitparks, Zoos, Aquarien und Wasserparks kommen vollständig bis 40 km dazu, aber nur, wenn ihre eigene Webseite antwortet (geschlossene Parks fallen so heraus). Geschlossene Orte (P576, P3999), Kunstwerke in Sammlungen, Orte selbst, Hotels und Listenartikel fallen heraus. Jede Stadt wird nach 90 Tagen neu geprüft, die Action nimmt monatlich die 900 ältesten (drei Städte gleichzeitig, Wikidata erlaubt bis zu fünf gleichzeitige Abfragen).

`info/einreise-fristen.json` (von Hand gepflegt) hält je Einreise-App (Kategorie `entry`, Schlüssel `Land|Name`) Art und Frist aus amtlichen Quellen (Behörde des Ziellandes oder Auswärtiges Amt, mit Quelle und Beleg): `art` (visum, genehmigung, karte, versicherung, freiwillig, info), `bis`/`ab` = spätestens/frühestens so viele Tage vor dem Bezugstag `bez` (ankunft oder abflug), `de` = für Deutsche nötig, `vf` = Deutsche ohne den Eintrag bis zu so vielen Tagen erlaubt. `merge_raw.py` hängt das als `ein` an die Apps; App und Web-Version machen daraus auf der Reise-Checkliste „spätestens bis …“ mit Datum. Fehlt eine Frist, gilt: Visum und Genehmigung vor der Abreise, Einreisekarten vor der Ankunft. Stichprobenartig prüfen, wenn sich Einreiseregeln ändern.

Beliebte Reiseziele ohne eigene Apps (Torremolinos, Rothenburg ob der Tauber, Ronda …): `python3 tools/reiseziele.py` schreibt `info/reiseziele.json` mit allen Orten und Gemeinden, zu denen es einen Wikivoyage-Reiseführer in mindestens 5 von 18 Sprachen gibt (gezählt über Wikidata, CC0), außer sie liegen näher als 8 km an einer vorhandenen Stadt oder einem bekannteren Reiseziel. Das Sehenswürdigkeiten-Werkzeug rechnet sie mit, `merge_raw.py` legt sie als Städte ohne Apps mit `"ziel": 1` an, aber nur, wenn sie Sehenswürdigkeiten haben. App und Web zeigen bei ihnen die Zahl der Orte statt „+0 Apps“ (Web: eigene Karte „Beliebte Reiseziele“). Bekommt so ein Ort echte Apps in `raw/`, wird er eine normale Stadt. Die Action holt die Liste vierteljährlich neu. Das Werkzeug meldet außerdem vorhandene Städte, deren Koordinaten weit von Wikidata abweichen („Koordinaten prüfen“); bei echten Fehlern (nicht bei gleichnamigen Orten) in `info/stadt-koordinaten.json` korrigieren.

OpenStreetMap: Das Werkzeug fragt Overpass nie selbst ab (große Abfragen führten am 11.12.2026 zu einer dauerhaften Sperre bei overpass-api.de). Liegt eine OSM-Datei `.cache/sehens/_osm_welt.json` vor, ergänzt es Freizeitparks und Zoos daraus; die Datei steht dann unter ODbL und braucht die Quellenangabe „© OpenStreetMap-Mitwirkende“.

## Länder und Apps aktuell halten (Cloud-Aufgabe „LocalAppFinder: Länder und Apps“, täglich)

Läuft in der Claude-Cloud ohne PC und ersetzt die früheren Aufgaben „laf-luecken-fuellen“ und den Dauerlauf. Ein Lauf hat höchstens 200 Websuchen; Hauptwerkzeug ist deshalb die Google-Play-Suche per curl (zählt nicht dazu). Arbeitsordner für Zwischenstände: `/tmp/laf`.

Ablauf je Lauf, der Reihe nach, bis etwa 3 Stunden Arbeit erreicht sind:
1. `pip install -q pycountry`.
2. **Store-Prüfung:** die ersten etwa 25 Einträge aus `queue/store-pruefung.json` (`offen`) wie unter „Automatische Store-Prüfung“ abarbeiten: Nachfolger oder Web-Angebot per `replace`, sonst `discontinued` in `raw/<ISO>.json`; erledigte aus der Liste entfernen.
3. **Vollständigkeit:** `python3 tools/tiefe.py 3` und die Länder aus `queue/tiefe.json` nach `tools/tiefe-auftrag.md` bearbeiten (`<ARBEITSORDNER>` = `/tmp/laf`, ohne Unteragenten selbst arbeiten), mit `python3 tools/luecken_einspielen.py /tmp/laf/erg_1.json` einspielen, dann `python3 tools/tiefe.py --erledigt <ISO ...>`.
4. **Stadt-Tiefe:** `python3 tools/staedte_tiefe.py 30` und die Städte aus `queue/staedte-tiefe.json` nach `tools/staedte-auftrag.md` bearbeiten (siehe „Stadt-Tiefe“), einspielen, dann `python3 tools/staedte_tiefe.py --erledigt <ISO:Stadt> <n> ...`.
5. **Flughäfen:** `python3 tools/flughaefen.py 20` und je Flughafen aus `queue/flughaefen.json` die offizielle App suchen (siehe „Flughafen-Apps“), einspielen, dann `python3 tools/flughaefen.py --erledigt <IATA> <n> ...`.
6. **Wikidata:** `python3 tools/wikidata_kandidaten.py --zeigen 30` und die Einträge prüfen (siehe „Wikidata-Kandidaten“), passende einspielen, dann alle 30 mit `python3 tools/wikidata_kandidaten.py --erledigt <Q-IDs>` abhaken.
7. **Lücken:** `python3 tools/luecken.py`, die ersten etwa 20 offenen Lücken recherchieren und wie unter „Lücken füllen“ einspielen.
8. **Pflege:** die 2 Länder mit dem ältesten `checked` in `data.json` (in geraden ISO-Wochen aus Europa, Nord- und Südamerika, sonst aus Asien, Afrika, Ozeanien) nach „Ablauf pro Land“ neu abrufen; dabei Städte mit nur einer App gezielt ergänzen (ÖPNV, Taxi, Parken, Tourismus).
9. `python3 merge_raw.py --check` ohne Fehler, danach `git checkout -- data.json`. Committen nur `raw/`, `queue/`, `info/luecken-versuche.json`, `info/tiefe-versuche.json`, mit Wiederholung pushen wie unter „Parallel arbeiten“. Commit-Nachricht: „Länder: <ISO-Codes>, <n> neue Apps, <n> ersetzt/entfernt“.

Reicht die Zeit nicht für alles, gehen die Schritte 4 bis 6 vor den Lücken und der Pflege: Sie bringen die meisten neuen Apps.

Alle Regeln aus diesem Dokument gelten: nichts erfinden, Paketnamen bei Google Play prüfen, `use`/`req` ehrlich, `note` höchstens 60 Zeichen ohne Gedankenstriche, Timos eigene Apps nie löschen.

## Termine aktuell halten (Cloud-Aufgabe „LocalAppFinder: Termine“, montags und donnerstags)

Läuft in der Claude-Cloud ohne PC. Sie arbeitet nur mit `info/prides.json` (LGBTQ+-Termine), `info/events.json`, `info/events-offen.json` und `info/events-orte.json` (Weihnachtsmärkte und andere Feste für alle) sowie `info/festtage.json` (Festtermine für den Gruß in der App). `data.json` baut danach die GitHub Action „Daten zusammenführen“.

Quellen: nur Webseiten der Veranstalter, der Stadt, des Stadtmarketings oder der Tourismusbehörde, bei CSDs in Deutschland auch der Terminkalender von CSD Deutschland, bei Prides auch Wikipedia und Nachrichten. Keine Gay-Guides, keine Sammel- oder Ticketportale als einzige Quelle. Ein Termin kommt nur mit festem Datum (Jahr dabei) und `src` hinein. Nichts erfinden, nichts schätzen.

Ablauf je Lauf:
1. **Pride-Termine ohne Datum:** `python3 tools/prides_pruefen.py` listet unter „OHNE DATUM, IN DEN NÄCHSTEN 6 MONATEN“ die Prides, deren übliche Zeit naht. Davon etwa 60 nehmen, die mit dem ältesten oder fehlenden `last` zuerst. Beim Veranstalter nachsehen: Steht der neue Termin fest, `start`, `end`, `month`, `url`, `src` setzen. In jedem Fall `last` auf das heutige Datum setzen, damit beim nächsten Lauf andere drankommen. Ist die Seite tot, die neue offizielle Seite suchen und `url` ersetzen; gibt es die Veranstaltung belegt nicht mehr, `"drop": true` setzen.
2. **Vorbei:** Einträge unter „VORBEI“ bekommen den nächsten Termin, sobald er veröffentlicht ist; sonst `start`/`end` leeren und `month` stehen lassen.
3. **Neue LGBTQ+-Termine:** je Lauf zwei Regionen im Wechsel (ISO-Woche gerade: Deutschland, Österreich, Schweiz und übriges Europa; ungerade: Amerika, Asien, Ozeanien, Afrika) nach Prides, CSDs, queeren Festivals, Bären-, Fetisch-, Lesben-, Ski- und Filmwochen, queeren Weihnachtsmärkten (`cat: "xmas"`), Silvester (`"nye"`) und Karneval (`"carn"`) suchen, die noch fehlen (Abgleich über Stadt und Namen). Festivals bekommen `"type": "fest"` und eine `cat` wie die vorhandenen. Neue Einträge: `name, city, cc, lat, lon, start, end, month, url, src, last`, danach `python3 -X utf8 tools/prides_alt.py`.
4. **Weihnachtsmärkte (September bis Dezember):** `info/events-offen.json` von oben prüfen (etwa 40 je Lauf), gefundene Termine als Liste speichern und mit `python3 tools/events_einspielen.py <datei>` einspielen, dann aus `events-offen.json` streichen. Ab September zusätzlich `python3 tools/events_einspielen.py --faellig` nehmen und für etwa 80 Märkte den neuen Termin beim Veranstalter suchen. Einmal im Januar `--aufraeumen`.
4b. **Festtermine (etwa einmal im Monat, wenn `geprueft` in `info/festtage.json` älter als 28 Tage ist):** Die Datei enthält Feste, die in den gesetzlichen Feiertagen eines Landes fehlen (Diwali, Holi, Eid, Vesak, Mondneujahr, Mittherbstfest, Chanukka); daraus malt der Papierflieger in App und Web sein Festmotiv. Für jeden Eintrag (`e` Fest, `l` Länder) prüfen, ob in `d` ein Tag in den nächsten 13 Monaten steht. Fehlt er, den offiziellen Termin suchen: Feiertagsliste der Regierung (Indien: DoPT bzw. india.gov.in, Singapur: Ministry of Manpower), Mondneujahr und Mittherbstfest: Hong Kong Observatory, Chanukka: Hebcal. Nur Termine aus selbst abgerufener offizieller Quelle, als neuer Eintrag `{"e", "l", "d", "q"}` (q = Quelle); Eid nie aus Rechenformeln, nur wenn eine Regierung den Tag veröffentlicht hat. Den Namen `e` genau so schreiben wie bei den vorhandenen Einträgen. Danach `geprueft` auf heute setzen.
5. Prüfen: `python3 tools/prides_pruefen.py` ohne Fehler, `python3 merge_raw.py --check` ohne Fehler, danach `git checkout -- data.json`. In `info/prides.json` bzw. `info/events.json` `updated` auf heute setzen.
6. Nur die genannten `info/`-Dateien committen (nie `data.json`) und mit Wiederholung pushen wie unter „Parallel arbeiten“. Commit-Nachricht nennt, was neu ist, z. B. „Termine: 12 Prides mit Datum, 3 neue Festivals“.

## Weltweite Apps (Land „WW“)

Apps unter `WW` erscheinen in der App zusätzlich bei jedem Land, in dem sie funktionieren:
* `"where": "all"`: überall nutzbar (Buchung, Flüge, Touren, Karten, Revolut usw.).
* `"countries": ["DE", ...]`: nur in diesen Ländern, mit `src` als Beleg (z. B. Länderliste des Anbieters oder bento.travel/apps/<app>).
* Ohne beides wird die App nur angezeigt, wo die Länderdaten sie selbst enthalten.
Im Pflege-Modus pro Lauf eine weltweite App ohne Länderliste (z. B. Lime, Voi, Wolt, Uber Eats, FlixBus, Omio, EasyPark) anhand der offiziellen Standortseite des Anbieters mit `countries` und `src` ergänzen.

## Parallel arbeiten (mehrere Aufgaben gleichzeitig)

* Eine alte `queue.json` im Hauptordner ist veraltet: ignorieren und, falls vorhanden, mit `git rm queue.json` entfernen. Länder darin, die schon eine aktuelle `raw/<ISO>.json` haben, gelten als erledigt.

* Jede Aufgabe arbeitet nur mit ihrem Kontinent: `queue/europa.json`, `nordamerika`, `suedamerika`, `asien`, `afrika`, `ozeanien`.
* Aufgaben schreiben **nur** `raw/<ISO>.json` und ihre eigene `queue/<kontinent>.json`. **Nie `data.json` committen**, die baut die GitHub Action „Daten zusammenführen“ nach jedem Push automatisch neu.
* Vor dem Commit prüfen: `python3 merge_raw.py --check` muss ohne Fehler durchlaufen. Danach `git checkout -- data.json`, falls sich etwas geändert hat.
* Hochladen mit Wiederholung, weil andere Aufgaben gleichzeitig pushen:

```
git add raw queue
git commit -m "Länder ergänzt: <ISO-Codes>"
for i in 1 2 3 4 5; do git fetch --depth=50 origin main && git rebase origin/main && git push origin HEAD:main && break; sleep $((i*10)); done
```

## Pflege-Modus (2-Wochen-Rhythmus)

Wenn alle Wartelisten leer sind, übernimmt eine Pflege-Aufgabe. Jedes Land in `data.json` hat ein Feld `checked`.
* In **geraden** Kalenderwochen (ISO): Europa, Nordamerika, Südamerika.
* In **ungeraden** Kalenderwochen: Asien, Afrika, Ozeanien.
* Pro Lauf die Länder der Wochengruppe mit dem ältesten oder fehlenden `checked` nehmen (Länderliste je Kontinent: `done` in `queue/<kontinent>.json`) und genau wie oben neu abrufen (Schritte 2 bis 11). Die alte `raw/<ISO>.json` wird ersetzt.
* Vorher `queue/store-pruefung.json` abarbeiten (siehe „Automatische Store-Prüfung“).
* Dazu pro Lauf eine weltweite App ohne Länderliste ergänzen (siehe oben).
* Länder oder Städte ohne Einträge mit den „Weiteren Quellen“ erneut versuchen.
So ist jedes Land etwa alle 2 Wochen frisch geprüft.

## Nach jedem Lauf

Siehe „Parallel arbeiten“: prüfen, nur `raw/` und `queue/` committen, mit Wiederholung pushen. `data.json` und die Version (Zeitstempel) setzt die GitHub Action.

## EU, Schengen und Euro (`info/eu.json`, von Hand)

Je Land Datum (JJJJ-MM-TT) des EU-Beitritts (`eu`), der Schengen-Anwendung (`schengen`, bei Teilbeitritt zusätzlich `schengen_full`), der Euro-Einführung (`euro`, bei den Gründern `euro_cash` für das Bargeld), `eea` für den EWR und `eu_left` (Austritt). `"part"` heißt: gehört über ein Mitgliedsland dazu (z. B. Åland, französische Überseedepartements). Sonderfälle stehen als Kürzel in `notes` (z. B. `outermost`, `oct`, `open_border`, `customs_union_part`, `candidate`, `cta`), für einzelne Städte unter `cities` (z. B. Kanaren: `canary`). Die Sätze dazu stehen in der App (`Kunde.kt`, `euNote`) und der Web-Version (`EU_HINWEIS`) und werden dort in alle Sprachen übersetzt; ein neues Kürzel muss in beiden ergänzt werden. Quelle: european-union.europa.eu (EU-Länder, Euro, Erweiterung) und home-affairs.ec.europa.eu (Schengen). Bei Änderungen (Beitritt, Euro, Schengen) Datei anpassen und `_stand` setzen. `merge_raw.py` hängt das als `info.eu` an.

## Landeskunde: Dos, Don'ts, Gesetze, Fakten (`info/landeskunde.json`)

Je Land eine Liste `{"art": "warnung|do|dont|gesetz|fakt", "de": "…", "city": "<englischer Stadtname oder leer>", "src": "https://…"}`. Regeln: nur Belegtes von der abgerufenen Seite (Auswärtiges Amt Reise- und Sicherheitshinweise, offizielle Tourismus- und Regierungsseiten, für Fakten auch Wikipedia), eigene Worte, höchstens 200 Zeichen, keine Gedankenstriche, Trinkgeld nur wenn `info/trinkgeld.json` das Land nicht hat. Große Reiseländer 8 bis 12 Einträge plus 1 bis 3 je Stadt, kleine Gebiete 2 bis 4. Vorlage für Recherche-Aufträge: `tools/kunde-auftrag.md`.

* Einspielen: `python3 tools/kunde.py einspielen <datei.json>` (prüft und ersetzt die genannten Länder ganz).
* Übersetzen: Die App zeigt die Texte in allen 31 Sprachen. Übersetzungen liegen in `info/landeskunde_i18n/<sprache>.json` (Schlüssel = deutscher Text). `python3 tools/kunde.py fehlend fehlend.json` listet, was fehlt; Ergebnis je Sprache mit `python3 tools/kunde.py uebersetzung <datei.json> <sprache>` einspielen. Fehlt eine Übersetzung, zeigt die App Englisch, sonst Deutsch.
* Prüfen: `python3 tools/kunde.py pruefen` (mit `--aufraeumen` verwaiste Übersetzungen entfernen).
* Die Übersetzungsdateien gehen mit `website/verteilen.sh` im App-Projekt nach localappfinder.uk/kunde/<sprache>.json. Nach neuen Übersetzungen also einmal verteilen.
* Pflege-Modus: Bei jedem neu abgerufenen Land die Landeskunde mitprüfen (Gesetze ändern sich), Länder ohne Einträge ergänzen, danach fehlende Übersetzungen nachziehen.

## Wetter (Durchschnitt je Monat)

`python3 tools/klima.py` holt für jede Hauptstadt (Koordinaten aus Wikidata, CC0) und jede Stadt mit Koordinaten (`info/stadt-koordinaten.json`) die Tageswerte 2011 bis 2025 von NASA POWER (power.larc.nasa.gov) und rechnet je Monat: `hi`/`lo` mittlere Tageshöchst- und Tiefsttemperatur in °C, `mm` Niederschlag im Monat, `rt` Tage mit mindestens 1 mm. Ergebnis `info/klima.json`; ohne Schalter nur neue oder verschobene Orte, `--alle` rechnet alles neu (etwa einmal im Jahr, dann `VON`/`BIS` anpassen). `merge_raw.py` setzt daraus `info.klima` (mit `ort` und `ll` für das aktuelle Wetter) und `cities[].klima`. Das aktuelle Wetter holt die App selbst live von Open-Meteo.

## Regeln

* Nichts erfinden. Jede App braucht eine Quelle (`src`).
* Bei jeder App klarstellen, ob Ausländer sie nutzen können: `use` (ok, limited, no) und `req` (was nötig ist). Nicht nutzbare Apps nicht löschen, sondern mit `use: "no"` markieren.
* Notizen auf Deutsch, eigene Worte, keine Gedankenstriche.
* Einreise-Hinweise beziehen sich auf deutsche Staatsbürger.

## Copyright

© 2026 Timo Feist. Alle Rechte vorbehalten. App-Namen und Marken gehören den jeweiligen Inhabern. Die Quellen stehen je Eintrag im Feld `src`.
