# București live

Planul viu al orașului: transport public, trafic, avarii la căldură, aer, raportări din trafic și știri, pe o singură hartă.

**[Deschide harta live](https://bucuresti-live.onrender.com)**. Serverul gratuit adoarme când nu are vizitatori, deci prima deschidere poate dura un minut.

## Pornire (Windows, PyCharm)

1. Deschide folderul `bucuresti-live` în PyCharm.
2. În Terminalul din PyCharm:

```
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python run.py
```

Harta se deschide la http://127.0.0.1:8000. Data viitoare e suficientă ultima comandă. Oprești cu Ctrl+C. Are nevoie de Python 3.10 sau mai nou.

## Cum e construit

```
app/sources/   câte un fișier pe sursă: fetch (rețea) și parse (pur, testat)
app/gtfs.py    numele liniilor și traseele (route_id 134 este linia 312)
app/hub.py     pornește colectorii, ține ultima stare, anunță browserele prin SSE
app/history.py instantanee comprimate în SQLite, 14 zile (data/istoric.db)
web/           interfața, fără pas de build: MapLibre GL și module ES
tests/         parserele, pe răspunsuri reale din 22.12.2026
```

O sursă nouă înseamnă un fișier în `app/sources/`, o intrare în lista din `hub.py` și un semn în `web/js/signs.js`.

Teste: `.venv\Scripts\python -m pip install -r requirements-dev.txt`, apoi `.venv\Scripts\python -m pytest`

Culorile hărții sunt în `web/js/palette.js`, iar cele ale panourilor la începutul lui `web/style.css`.

## Publicare

`render.yaml` descrie serverul pentru [Render](https://render.com): New > Blueprint, apoi alegi repository-ul. Setări, ca variabile de mediu:

- `HARTA_ISTORIC=0` oprește salvarea istoricului.
- `HARTA_FARA=traffic,reports` oprește surse anume; dispar și din legendă.

## Surse

| Strat | Sursă | Citire |
|---|---|---|
| Vehicule | TPBI, feed oficial GTFS Realtime | 20 s |
| Sosiri în stații | TPBI, feed oficial Trip Updates | 30 s |
| Metrou | calculat din orarul GTFS, fără poziții live | 10 min |
| Avioane | adsb.fi, cu adsb.lol ca rezervă, rază de 25 de mile marine | 60 s |
| Vreme | Open-Meteo | 15 min |
| Trafic, raportări | maps.mo-bi.ro | 5 min, 3 min |
| Căldură și apă caldă | Termoenergetica, paginile publice | 10 min |
| Aer | sensor.community | 5 min |
| Știri | RSS B365, Buletin de București | 10 min |
| Fond | OpenFreeMap, OpenMapTiles, OpenStreetMap | la cerere |

## De știut

- API-urile `maps.mo-bi.ro` nu sunt documentate. Înainte de publicare, cere acordul TPBI.
- Numerele de înmatriculare există în feed, dar nu sunt păstrate.
- Metroul nu are poziții live: trenurile sunt calculate din orar, deci nu arată întârzierile și nici programul special de sărbători.
- Locul unei știri e dedus din text și poate fi greșit.
- Între două poziții raportate, vehiculele alunecă lin. Poziția exactă e cea de la ultima raportare.

## Licențe

MapLibre GL JS (BSD-3), Sofia Sans (OFL). Textele sunt în `web/vendor` și `web/fonts`. Designul a urmat regulile [Impeccable](https://github.com/pbakaus/impeccable) (Apache 2.0).
