"""Starea punctelor termice, din cele două pagini publice Termoenergetica.

Harta are coordonatele, tabelul are străzile și blocurile. Le unim după nume.
"""
from __future__ import annotations

import asyncio
import json
import re
import unicodedata
from dataclasses import dataclass

from bs4 import BeautifulSoup

from ..geo import inside
from .base import Source

TABLE_URL = "https://www.cmteb.ro/functionare_sistem_termoficare.php"
STATES = {"rosu": "oprit", "galben": "deficienta", "verde": "normal"}


def key(name: str) -> str:
    text = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", re.sub(r"-\s*partial.*$", "", text)).strip()


def agent(tip: str) -> str:
    acc, inc = "ACC" in tip.upper(), "INC" in tip.upper()
    if acc and inc:
        return "căldură și apă caldă"
    return "apă caldă" if acc else "căldură" if inc else ""


def tidy(text: str | None) -> str:
    return re.sub(r"\s+", " ", text or "").strip(" -")


@dataclass
class Heating(Source):
    name: str = "heating"
    label: str = "Căldură și apă caldă"
    credit: str = "Termoenergetica"
    url: str = "https://www.cmteb.ro/harta_stare_sistem_termoficare_bucuresti.php"
    interval: int = 600
    keep_history: int = 1800

    async def fetch(self, http):
        pages = await asyncio.gather(http.get(self.url), http.get(TABLE_URL))
        for page in pages:
            page.raise_for_status()
        return pages[0].text, pages[1].text

    def parse(self, raw: tuple[str, str]) -> dict:
        map_html, table_html = raw
        details = self._details(table_html)
        points, total = [], 0
        for colour, state in STATES.items():
            found = re.search(rf"var\s+passedFeatures_{colour}\s*=\s*", map_html)
            if not found:
                raise ValueError(f"Pagina Termoenergetica s-a schimbat: lipsește lista „{colour}”")
            rows, _ = json.JSONDecoder().raw_decode(map_html, found.end())
            total += len(rows)
            if state == "normal":
                continue
            for r in rows:
                lon, lat = float(r["longitudine"]), float(r["latitudine"])
                if not inside(lon, lat):
                    continue
                extra = details.get(key(r["denumire"]), {})
                points.append({
                    "id": f"{key(r['denumire'])}|{lon:.5f}", "name": tidy(r["denumire"]),
                    "state": state, "agent": agent(r.get("tip") or ""),
                    "cause": tidy(r.get("stare")), "until": tidy(r.get("remediere")),
                    "lon": lon, "lat": lat, **extra,
                })
        off = sum(p["state"] == "oprit" for p in points)
        return {"count": len(points), "off": off, "total": total, "items": points}

    @staticmethod
    def _details(html: str) -> dict[str, dict]:
        table = BeautifulSoup(html, "html.parser").find("table")
        if table is None:
            return {}
        out: dict[str, dict] = {}
        for row in table.find_all("tr")[1:]:
            cells = row.find_all("td")
            if len(cells) < 5:
                continue
            # O celulă poate descrie mai multe puncte termice, unul după altul.
            for part in cells[1].get_text("\n").split("Punct termic:")[1:]:
                name, _, rest = part.partition("--")
                blocks = re.search(r"(\d+)\s+blocuri", rest)
                streets = [tidy(s).rstrip(", ") for s in re.findall(r"•\s*([^\n]+)", rest)]
                out.setdefault(key(name), {
                    "blocks": int(blocks.group(1)) if blocks else 0, "streets": streets})
        return out
