"""Sosirile estimate în stații, din feed-ul oficial Trip Updates al TPBI."""
from __future__ import annotations

import time
from collections import defaultdict
from dataclasses import dataclass

from google.transit import gtfs_realtime_pb2

from .base import Source

HORIZON = 5400
SKIPPED = gtfs_realtime_pb2.TripUpdate.StopTimeUpdate.SKIPPED


@dataclass
class Arrivals(Source):
    name: str = "arrivals"
    label: str = "Sosiri în stații"
    credit: str = "TPBI"
    url: str = "https://gtfs.tpbi.ro/api/gtfs-rt/tripUpdates"
    interval: int = 30

    async def fetch(self, http):
        response = await http.get(self.url)
        response.raise_for_status()
        return response.content

    def parse(self, raw: bytes, now: float | None = None) -> dict:
        now = now or time.time()
        feed = gtfs_realtime_pb2.FeedMessage()
        feed.ParseFromString(raw)
        stops, timed, untimed = defaultdict(list), 0, 0
        for entity in feed.entity:
            updates = entity.trip_update.stop_time_update
            if not updates:
                continue
            route, last = entity.trip_update.trip.route_id, updates[-1].stop_id
            for u in updates:
                ts = u.arrival.time or u.departure.time
                if not ts:
                    untimed += 1
                    continue
                timed += 1
                if u.schedule_relationship != SKIPPED and u.stop_id != last and now - 30 <= ts <= now + HORIZON:
                    stops[u.stop_id].append((ts, route, last))
        if untimed and not timed:
            raise ValueError("feed-ul nu conține ore de sosire, doar întârzieri")
        return {"count": len(stops), "timed": timed, "untimed": untimed, "stops": {i: sorted(set(v))[:12] for i, v in stops.items()}}

    def public(self, payload: dict) -> dict:
        return {"count": payload["count"]}  # mii de stații; pagina cere doar stația aleasă
