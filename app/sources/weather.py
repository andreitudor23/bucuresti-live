"""Vremea de acum, un singur rând sub titlu."""
from __future__ import annotations

from dataclasses import dataclass

from .base import Source

SKY = {0: "senin", 1: "mai mult senin", 2: "parțial noros", 3: "înnorat", 45: "ceață", 48: "ceață cu chiciură",
       51: "burniță slabă", 53: "burniță", 55: "burniță deasă", 56: "burniță înghețată", 57: "burniță înghețată",
       61: "ploaie slabă", 63: "ploaie", 65: "ploaie puternică", 66: "ploaie înghețată", 67: "ploaie înghețată",
       71: "ninsoare slabă", 73: "ninsoare", 75: "ninsoare puternică", 77: "măzăriche", 80: "averse slabe",
       81: "averse", 82: "averse puternice", 85: "averse de ninsoare", 86: "averse de ninsoare",
       95: "furtună", 96: "furtună cu grindină", 99: "furtună cu grindină"}


@dataclass
class Weather(Source):
    name: str = "weather"
    label: str = "Vreme"
    credit: str = "Open-Meteo"
    url: str = ("https://api.open-meteo.com/v1/forecast?latitude=44.43&longitude=26.10"
                "&current=temperature_2m,weather_code,wind_speed_10m")
    interval: int = 900

    def parse(self, raw: dict) -> dict:
        now = raw["current"]
        return {"count": 1, "temperature": round(now["temperature_2m"]),
                "sky": SKY.get(now["weather_code"], ""), "wind": round(now["wind_speed_10m"])}
