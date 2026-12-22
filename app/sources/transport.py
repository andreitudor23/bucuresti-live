"""Vehiculele STB, STV, STCM și Regio Serv, din feed-ul oficial GTFS Realtime al TPBI."""
from __future__ import annotations

import time
from dataclasses import dataclass

from google.transit import gtfs_realtime_pb2

from ..geo import inside
from .base import Source

MAX_AGE = 600  # o poziție mai veche de 10 minute nu mai spune unde e vehiculul


@dataclass
class Transport(Source):
    name: str = "transport"
    label: str = "Transport public"
    credit: str = "TPBI"
    url: str = "https://gtfs.tpbi.ro/api/gtfs-rt/vehiclePositions"
    interval: int = 20
    keep_history: int = 300

    async def fetch(self, http):
        response = await http.get(self.url)
        response.raise_for_status()
        return response.content

    def parse(self, raw: bytes, now: float | None = None) -> dict:
        now = now or time.time()
        feed = gtfs_realtime_pb2.FeedMessage()
        feed.ParseFromString(raw)
        vehicles, silent = [], 0
        for entity in feed.entity:
            if not entity.HasField("vehicle"):
                continue
            v = entity.vehicle
            lon, lat = v.position.longitude, v.position.latitude
            if not inside(lon, lat):
                continue
            if now - v.timestamp > MAX_AGE:
                silent += 1
                continue
            # Numărul de înmatriculare există în feed, dar nu trece mai departe.
            vehicles.append([
                entity.id, v.trip.route_id or None, v.trip.direction_id,
                round(lon, 5), round(lat, 5), v.timestamp,
            ])
        return {"count": len(vehicles), "silent": silent, "vehicles": vehicles}
