"""Segmentele lente și închise publicate de harta TPBI (maps.mo-bi.ro)."""
from __future__ import annotations

from dataclasses import dataclass

from ..geo import inside
from .base import Source


@dataclass
class Traffic(Source):
    name: str = "traffic"
    label: str = "Trafic"
    credit: str = "TPBI, maps.mo-bi.ro"
    url: str = "https://maps.mo-bi.ro/api/trafficdata"
    interval: int = 300
    keep_history: int = 900

    def parse(self, raw: dict) -> dict:
        slow, closed = [], []
        for f in raw["features"]:
            line = f["geometry"]["coordinates"]
            if len(line) < 2 or not inside(*line[len(line) // 2][:2]):
                continue
            p = f["properties"]
            # Sursa marchează drumurile închise cu întârziere negativă.
            is_closed = (p.get("delay_s") or 0) < 0
            item = {
                "type": "Feature",
                "geometry": {"type": "LineString", "coordinates": line},
                "properties": {
                    "id": str(f["id"]),
                    "closed": is_closed,
                    "kph": None if is_closed else round(p["speed_kph"]),
                    "delay": 0 if is_closed else round(p["delay_s"]),
                    "length": p.get("length") or 0,
                    "street": (p.get("street") or "").strip(),
                    "to": (p.get("end_node") or "").strip(),
                },
            }
            (closed if is_closed else slow).append(item)
        return {
            "count": len(slow),
            "closed": len(closed),
            "features": {"type": "FeatureCollection", "features": closed + slow},
        }
