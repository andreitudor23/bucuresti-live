"""Orarul GTFS: numele liniilor, traseele și stațiile.

Feed-ul live dă doar `route_id`, un cod intern: 134 este linia 312. Fără acest
fișier, fiecare vehicul ar purta un număr greșit.
"""
from __future__ import annotations

import csv
import io
import json
import time
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

import httpx

from .geo import simplify

URL = "https://gtfs.tpbi.ro/regional/BUCHAREST-REGION.zip"
MODES = {"0": "tramvai", "1": "metrou", "3": "autobuz", "11": "troleibuz"}
MAX_AGE = 86400


def digest(files: dict[str, str]) -> dict:
    """Reduce fișierele GTFS la ce folosește harta."""
    def rows(name):
        return csv.DictReader(io.StringIO(files[name].lstrip("\ufeff")))

    routes = {
        r["route_id"]: {"n": r["route_short_name"], "name": r["route_long_name"],
                        "mode": MODES.get(r["route_type"], "autobuz")}
        for r in rows("routes.txt")
    }
    votes, heads = defaultdict(Counter), {}
    for t in rows("trips.txt"):
        way = (t["route_id"], t["direction_id"] or "0")
        votes[way][t["shape_id"]] += 1
        heads.setdefault((way, t["shape_id"]), t["trip_headsign"])
    chosen = {way: c.most_common(1)[0][0] for way, c in votes.items()}
    wanted = set(chosen.values())
    lines = defaultdict(list)
    for p in rows("shapes.txt"):
        if p["shape_id"] in wanted:
            lines[p["shape_id"]].append(
                (int(p["shape_pt_sequence"]), float(p["shape_pt_lon"]), float(p["shape_pt_lat"])))
    for (route, direction), shape in chosen.items():
        if route in routes and shape in lines:
            path = simplify([(lon, lat) for _, lon, lat in sorted(lines[shape])])
            routes[route].setdefault("ways", {})[direction] = {
                "to": heads[((route, direction), shape)],
                "path": [[round(x, 5), round(y, 5)] for x, y in path],
            }
    stops = {s["stop_name"]: (float(s["stop_lon"]), float(s["stop_lat"]))
             for s in rows("stops.txt") if s.get("stop_lat") and s.get("stop_lon")}
    return {"routes": routes, "stops": stops}


async def load(http: httpx.AsyncClient, cache: Path) -> dict:
    """Citește orarul din cache; îl descarcă din nou dacă are peste o zi."""
    if cache.exists() and time.time() - cache.stat().st_mtime < MAX_AGE:
        return json.loads(cache.read_text("utf-8"))
    try:
        response = await http.get(URL, timeout=120)
        response.raise_for_status()
        with zipfile.ZipFile(io.BytesIO(response.content)) as z:
            files = {n: z.read(n).decode("utf-8-sig")
                     for n in ("routes.txt", "trips.txt", "shapes.txt", "stops.txt")}
        result = digest(files)
    except Exception:
        if cache.exists():  # un orar vechi e mai bun decât niciunul
            return json.loads(cache.read_text("utf-8"))
        raise
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(result, ensure_ascii=False), "utf-8")
    return result
