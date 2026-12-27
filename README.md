# Bucureștiul acum

Hartă live a Bucureștiului. Arată unde sunt tramvaiele, troleibuzele și autobuzele, când vine următorul în stație, pe unde trec avioanele, ce puncte termice au probleme, cum e aerul și ce știri sunt din oraș.

https://bucuresti-live.onrender.com

Serverul e gratuit și se oprește când nu intră nimeni, așa că prima deschidere poate dura un minut.

![Vehiculele STB pe harta orașului](web/previzualizare.png)

*In English: a live map of Bucharest showing public transport, station arrivals, planes, heating outages, air quality and local news. FastAPI backend with one async collector per source, updates pushed to the browser over Server-Sent Events, MapLibre GL frontend without a build step.*

## Cum funcționează

Serverul citește fiecare sursă la intervalul ei, păstrează ultima stare în memorie și anunță browserele deschise când apare ceva nou. Browserul nu întreabă direct nicio sursă de date, ia doar fondul hărții de la OpenFreeMap.

```
surse publice  ->  app/sources  ->  app/hub.py  ->  /api/stream  ->  web/
                   câte un fișier   ultima stare    SSE              MapLibre + canvas
                   pe sursă         și istoricul
```

Dacă o sursă pică, restul merg mai departe, iar serverul o încearcă din ce în ce mai rar până își revine.

Python 3.10+, FastAPI, httpx, SQLite. În browser, JavaScript simplu și MapLibre GL.

## Ce a fost mai greu

- Metroul nu are poziții live, deci trenurile sunt calculate din orar. Orarul are ore doar la 24 din cele 60 de stații. Restul le calculez după distanța prin tunel.
- În același orar, aproape jumătate din cursele M4 au ora de plecare greșită, uneori cu câteva ore. Sosirile sunt bune, așa că plecarea se reface din durata obișnuită a drumului.
- `route_id` din GTFS nu este numărul liniei. 134, de exemplu, este linia 312.
- La nivelul întregului oraș, un autobuz se mișcă mai puțin de un pixel între două citiri. De aceea fiecare vehicul lasă în urmă drumul din ultimele cinci minute.

## Rulare locală

```
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python run.py
```

Harta se deschide la http://127.0.0.1:8000. Comenzile sunt pentru Windows. Pe Linux și macOS, în loc de `.venv\Scripts\python` scrii `.venv/bin/python`.

Testele folosesc răspunsuri reale salvate în `tests/fixtures`:

```
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m pytest
```

Pentru publicare pe Render există `render.yaml`. `HARTA_ISTORIC=0` oprește istoricul, iar `HARTA_FARA=traffic,reports` oprește sursele numite.

## Date

| Ce | De unde | La cât timp |
|---|---|---|
| Vehicule | TPBI, GTFS Realtime | 20 s |
| Sosiri în stații | TPBI, Trip Updates | 30 s |
| Metrou | orarul GTFS | 10 min |
| Avioane | adsb.fi, rezervă adsb.lol | 1 min |
| Căldură și apă caldă | Termoenergetica | 10 min |
| Aer | sensor.community | 5 min |
| Vreme | Open-Meteo | 15 min |
| Știri | B365, Buletin de București | 10 min |
| Trafic și raportări | maps.mo-bi.ro | 5 min, 3 min |
| Fondul hărții | OpenFreeMap, OpenMapTiles, OpenStreetMap | la cerere |

Traficul și raportările sunt oprite în versiunea publică.

## Limite

- Metroul nu arată întârzierile și nici programul special de sărbători.
- Locul unei știri e dedus din text și poate fi greșit.
- Numerele de înmatriculare apar în feedul TPBI, dar nu sunt păstrate.

Proiect independent, fără legătură cu STB, Metrorex sau TPBI.

## Licență

Codul este sub licența MIT. MapLibre GL JS (BSD-3) și fontul Sofia Sans (OFL) au licențele lor, în `web/vendor` și `web/fonts`. Datele aparțin surselor de mai sus.
