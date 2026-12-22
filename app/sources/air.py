"""Pulberi fine (PM2.5) de la senzorii cetățenești sensor.community."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from statistics import median

from ..geo import inside
from .base import Source


@dataclass
class Air(Source):
    name: str = "air"
    label: str = "Aer"
    credit: str = "sensor.community"
    url: str = "https://data.sensor.community/airrohr/v1/filter/area=44.43,26.10,20"
    interval: int = 300
    keep_history: int = 900

    def parse(self, raw: list) -> dict:
        readings, places = defaultdict(list), {}
        for r in raw:
            loc = r["location"]
            if loc.get("indoor"):
                continue  # aerul dintr-o casă nu e aerul orașului
            for v in r["sensordatavalues"]:
                if v["value_type"] == "P2":
                    value = float(v["value"])
                    if 0 < value < 900:  # peste atât, senzorul e defect
                        readings[loc["id"]].append(value)
                        places[loc["id"]] = (float(loc["longitude"]), float(loc["latitude"]))
        items = [
            {"id": str(i), "pm25": round(median(v), 1), "lon": places[i][0], "lat": places[i][1]}
            for i, v in readings.items() if inside(*places[i])
        ]
        typical = round(median(i["pm25"] for i in items), 1) if items else None
        return {"count": len(items), "median": typical, "items": items}
