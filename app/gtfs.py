"""Orarul GTFS: numele liniilor, traseele și stațiile.

Feed-ul live dă doar `route_id`, un cod intern: 134 este linia 312. Fără acest
fișier, fiecare vehicul ar purta un număr greșit.
"""
from __future__ import annotations

import asyncio
import csv
import io
import json
import time
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

import httpx

from .geo import simplify
from .sources.metro import along, fill_times, mend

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


def stations(rows) -> tuple[list, dict[str, str]]:
    """Stațiile de pe hartă și, pentru peroanele de metrou, stația de care țin."""
    rows = list(rows)
    parents = {r["stop_id"] for r in rows if r.get("location_type") == "1"}
    platform = {r["stop_id"]: r["parent_station"] for r in rows if r.get("parent_station") in parents}
    out = []
    for r in rows:
        kind = "metrou" if r["stop_id"] in parents else "statie"
        ordinary = r.get("location_type") in ("", "0", None) and r["stop_id"] not in platform
        if (kind == "metrou" or ordinary) and r.get("stop_lat") and r.get("stop_lon"):
            out.append([r["stop_id"], r["stop_name"], round(float(r["stop_lon"]), 5),
                        round(float(r["stop_lat"]), 5), kind])
    return out, platform


def seconds(clock: str) -> int:
    """„25:10:00” e valid în GTFS: 01:10 în noaptea de după."""
    h, m, s = clock.split(":")
    return int(h) * 3600 + int(m) * 60 + int(s)


def metro(trips, shapes, calendar, stop_times, metro_routes: set[str], platform: dict[str, str],
          where: dict[str, tuple[float, float]]) -> dict:
    """Doar ce trebuie pentru trenuri; `stop_times` se parcurge o dată, fără să fie ținut în memorie."""
    runs = {t["trip_id"]: t for t in trips if t["route_id"] in metro_routes}
    calls = defaultdict(list)
    header = next(stop_times)
    trip, arrive, leave, stop, order = (header.index(c) for c in (
        "trip_id", "arrival_time", "departure_time", "stop_id", "stop_sequence"))
    for row in stop_times:
        if row and row[trip] in runs and platform.get(row[stop], row[stop]) in where:
            arrives, leaves = row[arrive] or row[leave], row[leave] or row[arrive]
            calls[row[trip]].append((int(row[order]), platform.get(row[stop], row[stop]),
                                     seconds(arrives) if arrives else None, seconds(leaves) if leaves else None))
    wanted = {t["shape_id"] for t in runs.values()}
    lines = defaultdict(list)
    for p in shapes:
        if p["shape_id"] in wanted:
            lines[p["shape_id"]].append(
                (int(p["shape_pt_sequence"]), float(p["shape_pt_lon"]), float(p["shape_pt_lat"])))
    shapes_of = {i: [[lon, lat] for _, lon, lat in sorted(points)] for i, points in lines.items()}
    marks: dict[tuple, list[float] | None] = {}  # cursele aceleiași linii opresc în aceleași stații

    ordered = {i: [list(c[1:]) for c in sorted(calls[i], key=lambda c: c[0])] for i in runs}
    mend(list(ordered.values()))

    def timed(trip_id: str, shape: str) -> list[list]:
        stops = ordered[trip_id]
        pattern = (shape, *(c[0] for c in stops))
        if pattern not in marks:
            try:
                marks[pattern] = along(shapes_of.get(shape, []), [where[c[0]] for c in stops])
            except (ValueError, IndexError):
                marks[pattern] = None
        return fill_times(stops, marks[pattern])

    trips_out = []
    for i, t in runs.items():
        stops = timed(i, t["shape_id"])
        if len(stops) > 1:
            trips_out.append({"id": i, "route": t["route_id"], "service": t["service_id"],
                              "to": t["trip_headsign"], "shape": t["shape_id"], "calls": stops})
    days = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
    return {
        "calendar": {c["service_id"]: {"days": [c[d] == "1" for d in days],
                                       "from": c["start_date"], "to": c["end_date"]} for c in calendar},
        "shapes": shapes_of,
        "trips": trips_out,
    }


def unpack(archive: bytes) -> dict:
    """Citește arhiva GTFS. Durează câteva secunde, deci rulează pe alt fir."""
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        files = {n: z.read(n).decode("utf-8-sig")
                 for n in ("routes.txt", "trips.txt", "shapes.txt", "stops.txt", "calendar.txt")}

        def rows(name):
            return csv.DictReader(io.StringIO(files[name]))

        result = digest(files)
        result["stations"], platform = stations(rows("stops.txt"))
        with z.open("stop_times.txt") as raw:
            result["metro"] = metro(
                rows("trips.txt"), rows("shapes.txt"), rows("calendar.txt"),
                csv.reader(io.TextIOWrapper(raw, "utf-8-sig", newline="")),
                {i for i, r in result["routes"].items() if r["mode"] == "metrou"}, platform,
                {i: (lon, lat) for i, _, lon, lat, _ in result["stations"]})
    return result


FORMAT = 4  # crește când se schimbă forma fișierului, ca un cache vechi să nu fie citit greșit


def cache_file(data: Path) -> Path:
    return data / f"gtfs-{FORMAT}.json"


def cached(data: Path) -> dict | None:
    """Orarul salvat, oricât de vechi: harta pornește cu el și îl împrospătează apoi."""
    try:
        return json.loads(cache_file(data).read_text("utf-8"))
    except (OSError, ValueError):
        return None


def stale(data: Path) -> bool:
    file = cache_file(data)
    return not file.exists() or time.time() - file.stat().st_mtime > MAX_AGE


async def download(http: httpx.AsyncClient, data: Path) -> dict:
    response = await http.get(URL, timeout=120)
    response.raise_for_status()
    result = await asyncio.to_thread(unpack, response.content)
    data.mkdir(parents=True, exist_ok=True)
    cache_file(data).write_text(json.dumps(result, ensure_ascii=False), "utf-8")
    return result


async def _prepare() -> None:
    async with httpx.AsyncClient(follow_redirects=True) as http:
        result = await download(http, Path(__file__).resolve().parent.parent / "data")
    print(f"Orar pregătit: {len(result['routes'])} linii, {len(result['stations'])} stații")


if __name__ == "__main__":  # python -m app.gtfs, rulat la instalarea pe server
    asyncio.run(_prepare())
