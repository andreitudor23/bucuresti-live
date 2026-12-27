"""Trenurile de metrou, calculate din orar. Metrorex nu publică poziții live."""
from __future__ import annotations

import math
import time
from bisect import bisect_left
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from .base import Source

CITY = ZoneInfo("Europe/Bucharest")
AHEAD = 1200   # cât din viitor primește pagina, ca trenurile să meargă lin între două citiri
NEAR = 300     # la cel mult atâția metri de traseu, o stație ține de el


def _flat(points):
    kx = 111320 * math.cos(math.radians(44.43))
    return [(lon * kx, lat * 110540) for lon, lat in points]


def along(shape: list, stops: list) -> list[float]:
    """Distanța pe traseu, în metri, la care se află fiecare stație, mereu crescătoare."""
    path, targets = _flat(shape), _flat(stops)
    lengths = [math.dist(a, b) for a, b in zip(path, path[1:])]
    starts = [0.0]
    for length in lengths:
        starts.append(starts[-1] + length)
    out, segment, floor = [], 0, 0.0
    for target in targets:
        best = None
        for i in range(segment, len(lengths)):
            if not lengths[i]:
                continue
            (ax, ay), (bx, by) = path[i], path[i + 1]
            t = ((target[0] - ax) * (bx - ax) + (target[1] - ay) * (by - ay)) / lengths[i] ** 2
            t = min(1.0, max(0.0, t))
            gap = math.dist(target, (ax + t * (bx - ax), ay + t * (by - ay)))
            where = starts[i] + t * lengths[i]
            if gap <= NEAR and where >= floor and (best is None or gap < best[0]):
                best = (gap, where, i)
            elif best and gap > NEAR:
                break  # am trecut de stație; o buclă ulterioară a traseului nu contează
        if best is None:
            raise ValueError("stație în afara traseului")
        _, floor, segment = best
        out.append(floor)
    return out


def fill_times(calls: list, marks: list[float] | None) -> list[list]:
    """Orele lipsă. GTFS cere ore doar la stațiile principale; restul se împart după distanță."""
    marks = marks or list(range(len(calls)))
    known = [i for i, c in enumerate(calls) if c[1] is not None]
    if len(known) < 2:
        return []
    out = [list(c) for c in calls[known[0]:known[-1] + 1]]
    for a, b in zip(known, known[1:]):
        leave, arrive, span = calls[a][2], calls[b][1], marks[b] - marks[a]
        for i in range(a + 1, b):
            share = (marks[i] - marks[a]) / span if span else (i - a) / (b - a)
            out[i - known[0]][1:] = [round(leave + share * (arrive - leave))] * 2
    return out


def mend(trips: list[list[list]]) -> int:
    """Plecările greșite din orar. În feed, multe curse M4 pleacă cu ore înainte de sosire,
    deși sosirile sunt regulate. Durata cea mai frecventă a aceluiași drum dă plecarea corectă."""
    groups = defaultdict(list)
    for calls in trips:
        if len(calls) > 1 and calls[0][2] is not None and calls[-1][1] is not None:
            groups[tuple(c[0] for c in calls)].append(calls)
    mended = 0
    for same in groups.values():
        usual, votes = Counter(c[-1][1] - c[0][2] for c in same).most_common(1)[0]
        if votes < 3 or usual <= 0:
            continue
        for calls in same:
            if not usual / 2 <= calls[-1][1] - calls[0][2] <= usual * 1.5:
                calls[0][1:] = [calls[-1][1] - usual] * 2
                for call in calls[1:-1]:
                    call[1:] = [None, None]  # se refac după distanță
                mended += 1
    return mended


def course(shape: list, stops: list, calls: list) -> list[list[float]]:
    """Mersul unui tren: [secunda, lon, lat], cu toate curbele tunelului dintre stații."""
    try:
        marks = along(shape, stops)
    except (ValueError, IndexError):
        return [[t, *stop] for stop, (_, arrive, leave) in zip(stops, calls) for t in {arrive, leave}]
    path = _flat(shape)
    starts = [0.0]
    for a, b in zip(path, path[1:]):
        starts.append(starts[-1] + math.dist(a, b))
    out = []
    for n, (stop, (_, arrive, leave)) in enumerate(zip(stops, calls)):
        out.append([arrive, *stop])
        if leave > arrive:
            out.append([leave, *stop])
        if n + 1 == len(calls):
            break
        here, there, until = marks[n], marks[n + 1], calls[n + 1][1]
        for i in range(bisect_left(starts, here + 1), bisect_left(starts, there - 1)):
            share = (starts[i] - here) / (there - here)
            out.append([round(leave + share * (until - leave), 1), *shape[i]])
    return out


def running(calendar: dict, day: datetime) -> set[str]:
    stamp = day.strftime("%Y%m%d")
    return {i for i, c in calendar.items() if c["days"][day.weekday()] and c["from"] <= stamp <= c["to"]}


def departures(timetable: dict, now: float, before: int = 0, after: int = AHEAD):
    """Cursele active în fereastra cerută, cu miezul nopții de la care li se numără orele."""
    today = datetime.fromtimestamp(now, CITY).replace(hour=0, minute=0, second=0, microsecond=0)
    for day in (today - timedelta(days=1), today):  # ultimele trenuri de ieri trec de miezul nopții
        services, midnight = running(timetable["calendar"], day), day.timestamp()
        for trip in timetable["trips"]:
            if trip["service"] in services:
                first, last = midnight + trip["calls"][0][1], midnight + trip["calls"][-1][2]
                if first <= now + after and last >= now - before:
                    yield trip, midnight


@dataclass
class Metro(Source):
    name: str = "metro"
    label: str = "Metrou, după orar"
    credit: str = "Metrorex, prin TPBI"
    interval: int = 600
    needs_timetable: bool = True

    async def fetch(self, http):
        return self.context["metro"]

    def parse(self, raw: dict, now: float | None = None) -> dict:
        now = now or time.time()
        where, courses, trains = self.context["where"], self.context.setdefault("courses", {}), []
        for trip, midnight in departures(raw, now):
            if trip["id"] not in courses:
                stops = [where[c[0]] for c in trip["calls"] if c[0] in where]
                calls = [c for c in trip["calls"] if c[0] in where]
                courses[trip["id"]] = course(raw["shapes"].get(trip["shape"], []), stops, calls)
            path = courses[trip["id"]]
            trains.append({"id": f"{trip['id']}@{int(midnight)}", "route": trip["route"], "to": trip["to"],
                           "path": [[int(midnight + t), round(x, 5), round(y, 5)] for t, x, y in path]})
        active = sum(t["path"][0][0] <= now <= t["path"][-1][0] for t in trains)
        return {"count": active, "trains": trains}
