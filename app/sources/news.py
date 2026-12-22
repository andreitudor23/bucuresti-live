"""Știri locale din RSS, așezate pe hartă după locurile pomenite în text."""
from __future__ import annotations

import asyncio
import html
import re
import time
import unicodedata
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from email.utils import parsedate_to_datetime

from .base import Source

FEEDS = {"B365": "https://b365.ro/feed/", "Buletin de București": "https://buletin.de/bucuresti/feed/"}
MAX_AGE = 3 * 86400

# Cartiere și zone mari; stațiile din GTFS completează lista cu locuri mai mici.
AREAS = {
    "Aviatiei": (26.101, 44.486), "Baneasa": (26.079, 44.494), "Berceni": (26.125, 44.386),
    "Colentina": (26.137, 44.463), "Cotroceni": (26.062, 44.433), "Crangasi": (26.047, 44.452),
    "Dristor": (26.140, 44.420), "Drumul Taberei": (26.030, 44.421), "Dudesti": (26.128, 44.421),
    "Ferentari": (26.075, 44.410), "Floreasca": (26.102, 44.465), "Fundeni": (26.165, 44.458),
    "Giulesti": (26.036, 44.462), "Grivita": (26.060, 44.462), "Herastrau": (26.082, 44.471),
    "Militari": (26.010, 44.435), "Pajura": (26.062, 44.483), "Pantelimon": (26.173, 44.443),
    "Pipera": (26.112, 44.480), "Rahova": (26.056, 44.410), "Tei": (26.115, 44.460),
    "Tineretului": (26.106, 44.411), "Titan": (26.162, 44.424), "Vacaresti": (26.130, 44.400),
    "Vitan": (26.130, 44.417), "Centrul Vechi": (26.100, 44.431), "Cismigiu": (26.091, 44.437),
    "Otopeni": (26.070, 44.550), "Voluntari": (26.183, 44.490), "Popesti-Leordeni": (26.167, 44.380),
    "Bragadiru": (25.977, 44.371), "Chiajna": (25.973, 44.460), "Magurele": (26.030, 44.348),
}
# Nume de stații care sunt și cuvinte obișnuite sau nume de persoane în știri.
AMBIGUOUS = {"scoala", "spital", "gradinita", "biserica", "piata", "primaria", "politia", "parc",
             "depou", "autogara", "cimitir", "teatru", "stadion", "universitate", "unirii", "victoria"}


def fold(text: str) -> str:
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()


def build_gazetteer(stops: dict[str, tuple[float, float]]) -> list[tuple[str, tuple[float, float]]]:
    places = {}
    for name, where in stops.items():
        clean = fold(name).strip()
        if len(clean) >= 6 and clean.lower() not in AMBIGUOUS and not clean.isdigit():
            places[clean] = where
    places.update(AREAS)
    # Numele lungi primele: „Piata Unirii” înaintea oricărui nume mai scurt.
    return sorted(places.items(), key=lambda p: -len(p[0]))


@dataclass
class News(Source):
    name: str = "news"
    label: str = "Știri"
    credit: str = "B365, Buletin de București"
    url: str = "https://b365.ro/feed/"
    interval: int = 600

    async def fetch(self, http):
        answers = await asyncio.gather(*(http.get(u) for u in FEEDS.values()), return_exceptions=True)
        texts = {n: a.text for n, a in zip(FEEDS, answers) if not isinstance(a, Exception) and a.is_success}
        if not texts:
            raise ConnectionError("Niciun flux de știri nu a răspuns")
        return texts

    def parse(self, raw: dict[str, str], now: float | None = None) -> dict:
        now = now or time.time()
        gazetteer = self.context.get("gazetteer") or build_gazetteer({})
        items = []
        for publisher, xml in raw.items():
            for node in ET.fromstring(xml.strip().encode()).iter("item"):
                title = html.unescape(node.findtext("title") or "").strip()
                link = (node.findtext("link") or "").strip()
                if not title or not link.startswith("http"):
                    continue
                ts = int(parsedate_to_datetime(node.findtext("pubDate")).timestamp())
                if now - ts > MAX_AGE:
                    continue
                tags = " ; ".join(c.text or "" for c in node.iter("category"))
                place = self._locate(f"{title} ; {tags}", gazetteer)
                items.append({
                    "id": link, "title": title, "link": link, "publisher": publisher, "ts": ts,
                    "place": place[0] if place else None,
                    "lon": place[1][0] if place else None, "lat": place[1][1] if place else None,
                })
        items.sort(key=lambda i: -i["ts"])
        for number, item in enumerate((i for i in items if i["place"]), 1):
            item["number"] = number
        return {"count": len(items), "placed": sum(bool(i["place"]) for i in items), "items": items}

    @staticmethod
    def _locate(text: str, gazetteer):
        # Majusculele se păstrează: „Titan” e cartier, „titan” nu.
        plain = fold(text)
        for name, where in gazetteer:
            if name in plain and re.search(rf"\b{re.escape(name)}\b", plain):
                return name, where
        return None
