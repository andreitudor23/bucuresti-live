"""Avioanele din jurul Bucureștiului, de la rețele de receptoare ale voluntarilor.

adsb.fi e prima, cu condiții publicate: uz necomercial, cel mult o cerere pe secundă,
sursa menționată. Dacă nu răspunde, întrebăm adsb.lol.
"""
from __future__ import annotations

import time
from dataclasses import dataclass

import httpx

from .base import Source

NETWORKS = (  # rază de 25 de mile marine
    "https://opendata.adsb.fi/api/v3/lat/44.5/lon/26.1/dist/25",
    "https://api.adsb.lol/v2/point/44.5/26.1/25",
)


@dataclass
class Planes(Source):
    name: str = "planes"
    label: str = "Avioane"
    credit: str = "adsb.fi, adsb.lol"
    interval: int = 60  # rețea de voluntari, cu limită de cereri: nu o grăbim

    async def fetch(self, http):
        refusals = []
        for url in NETWORKS:
            try:
                response = await http.get(url)
                response.raise_for_status()
                return response.json()
            except (httpx.HTTPError, ValueError) as error:
                code = getattr(getattr(error, "response", None), "status_code", None)
                refusals.append(f"{httpx.URL(url).host}: {code or type(error).__name__}")
        raise ConnectionError("; ".join(refusals))

    def parse(self, raw: dict, now: float | None = None) -> dict:
        now = now or time.time()
        items = []
        for a in raw.get("ac") or raw.get("aircraft") or []:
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
