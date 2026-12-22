"""Avioanele din jurul Bucureștiului, de la rețeaua de receptoare adsb.lol."""
from __future__ import annotations

import time
from dataclasses import dataclass

from .base import Source


@dataclass
class Planes(Source):
    name: str = "planes"
    label: str = "Avioane"
    credit: str = "adsb.lol"
    url: str = "https://api.adsb.lol/v2/point/44.5/26.1/25"  # rază de 25 de mile marine
    interval: int = 60  # rețea de voluntari, cu limită de cereri: nu o grăbim

    def parse(self, raw: dict, now: float | None = None) -> dict:
        now = now or time.time()
        items = []
        for a in raw.get("ac") or []:
            height = a.get("alt_baro")
            if a.get("lat") is None or a.get("lon") is None or not isinstance(height, (int, float)):
                continue  # fără poziție sau la sol („ground”)
            if a.get("seen_pos", 0) > 60:
                continue
            items.append({
                "id": a["hex"], "flight": (a.get("flight") or "").strip(), "type": a.get("t") or "",
                "lon": round(a["lon"], 5), "lat": round(a["lat"], 5),
                "metres": round(height * 0.3048 / 10) * 10, "kph": round((a.get("gs") or 0) * 1.852),
                "track": a.get("track"), "climb": a.get("baro_rate") or 0,
                "ts": round(now - a.get("seen_pos", 0)),
            })
        return {"count": len(items), "items": items}
