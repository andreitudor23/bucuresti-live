"""Raportările șoferilor republicate de harta TPBI."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone

from ..geo import inside
from .base import Source

# subtip din sursă -> (familie de semn pe hartă, text)
KINDS = {
    "HAZARD_ON_ROAD_POT_HOLE": ("groapa", "Groapă"),
    "HAZARD_ON_ROAD_CONSTRUCTION": ("lucrari", "Lucrări"),
    "HAZARD_ON_ROAD_LANE_CLOSED": ("lucrari", "Bandă închisă"),
    "HAZARD_ON_SHOULDER_CAR_STOPPED": ("pericol", "Mașină oprită"),
    "HAZARD_ON_ROAD_CAR_STOPPED": ("pericol", "Mașină oprită pe carosabil"),
    "HAZARD_ON_ROAD_TRAFFIC_LIGHT_FAULT": ("pericol", "Semafor defect"),
    "HAZARD_ON_ROAD_OBJECT": ("pericol", "Obiect pe carosabil"),
    "HAZARD_ON_ROAD_ICE": ("pericol", "Polei"),
    "HAZARD_ON_SHOULDER_ANIMALS": ("pericol", "Animale lângă drum"),
    "HAZARD_WEATHER_HEAVY_SNOW": ("pericol", "Ninsoare puternică"),
    "HAZARD_WEATHER_FOG": ("pericol", "Ceață"),
    "HAZARD_WEATHER_FLOOD": ("pericol", "Apă pe carosabil"),
}


@dataclass
class Reports(Source):
    name: str = "reports"
    label: str = "Raportări din trafic"
    credit: str = "TPBI, maps.mo-bi.ro"
    url: str = "https://maps.mo-bi.ro/api/alertdata"
    interval: int = 180
    keep_history: int = 900

    def parse(self, raw: dict) -> dict:
        items = []
        for f in raw["features"]:
            p = f["properties"]
            # Blocajele și străzile închise vin deja, ca linii, din stratul de trafic.
            if p["type"] in ("JAM", "ROAD_CLOSED") or not inside(p["lon"], p["lat"]):
                continue
            if p["type"] == "ACCIDENT":
                family, text = "accident", "Accident"
            else:
                family, text = KINDS.get(p.get("sub_type") or "", ("pericol", "Pericol pe drum"))
            when = datetime.strptime(p["time"], "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
            items.append({
                "id": p["uuid"], "family": family, "text": text,
                "street": p.get("street") or "", "note": p.get("description") or "",
                "lon": p["lon"], "lat": p["lat"], "ts": int(when.timestamp()),
            })
        items.sort(key=lambda i: -i["ts"])
        return {"count": len(items), "by": Counter(i["family"] for i in items), "items": items}
