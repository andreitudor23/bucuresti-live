"""Contractul comun al surselor.

`fetch` vorbește cu rețeaua, `parse` este pură: aceleași răspunsuri dau mereu
același rezultat. Testele rulează `parse` pe răspunsuri reale salvate.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import httpx


@dataclass
class Source:
    name: str = ""
    label: str = ""
    credit: str = ""
    url: str = ""
    interval: int = 60          # secunde între două citiri
    keep_history: int = 0       # secunde între două instantanee în istoric; 0 = fără
    context: dict[str, Any] = field(default_factory=dict)

    async def fetch(self, http: httpx.AsyncClient) -> Any:
        response = await http.get(self.url)
        response.raise_for_status()
        return response.json()

    def parse(self, raw: Any) -> dict:
        raise NotImplementedError

    async def read(self, http: httpx.AsyncClient) -> dict:
        return self.parse(await self.fetch(http))
