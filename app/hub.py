"""Pornește colectorii, ține ultima stare și anunță browserele conectate."""
from __future__ import annotations

import asyncio
import json
import logging
import random
import ssl
import time
from collections import deque
from pathlib import Path

import httpx
import truststore

from . import gtfs
from .history import History
from .sources.air import Air
from .sources.heating import Heating
from .sources.news import News, build_gazetteer
from .sources.reports import Reports
from .sources.traffic import Traffic
from .sources.transport import Transport

log = logging.getLogger("uvicorn.error")
TRAIL = 15  # poziții păstrate per vehicul: circa 5 minute la o citire de 20 s
AGENT = "bucuresti-live/0.1 (proiect studentesc, rulat local)"


class Hub:
    def __init__(self, data: Path):
        self.data = data
        self.sources = [s() for s in (Transport, Traffic, Reports, Heating, Air, News)]
        self.payloads: dict[str, str] = {}
        self.status = {s.name: {"label": s.label, "credit": s.credit, "every": s.interval,
                                "ok": None, "at": None, "error": None} for s in self.sources}
        self.routes: dict = {}
        self.trails: dict[str, deque] = {}
        self.listeners: set[asyncio.Queue] = set()
        self.tasks: list[asyncio.Task] = []

    async def start(self) -> None:
        self.history = History(self.data / "istoric.db")
        # Certificatele sistemului de operare: unele site-uri publice trimit lanțuri incomplete.
        context = truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        self.http = httpx.AsyncClient(timeout=25, follow_redirects=True, verify=context,
                                      headers={"User-Agent": AGENT})
        self.tasks = [asyncio.create_task(self._timetable())]
        self.tasks += [asyncio.create_task(self._collect(s)) for s in self.sources]

    async def stop(self) -> None:
        for task in self.tasks:
            task.cancel()
        await asyncio.gather(*self.tasks, return_exceptions=True)
        await self.http.aclose()
        self.history.close()

    async def _timetable(self) -> None:
        while True:
            try:
                timetable = await gtfs.load(self.http, self.data / "gtfs.json")
                self.routes = timetable["routes"]
                next(s for s in self.sources if s.name == "news").context["gazetteer"] = \
                    build_gazetteer(timetable["stops"])
                self._announce("routes", {"count": len(self.routes)})
                await asyncio.sleep(6 * 3600)
            except Exception as error:
                log.warning("orar GTFS: %s", error)
                await asyncio.sleep(120)

    async def _collect(self, source) -> None:
        failures = 0
        while True:
            state = self.status[source.name]
            try:
                payload = await source.read(self.http)
                failures = 0
                state.update(ok=True, at=int(time.time()), error=None)
                if source.name == "transport":
                    self._trace(payload["vehicles"])
                self.payloads[source.name] = json.dumps(payload, ensure_ascii=False)
                self.history.add(source.name, payload, source.keep_history)
                self._announce("layer", {"name": source.name, "state": state})
            except Exception as error:
                failures += 1
                state.update(ok=False, error=f"{type(error).__name__}: {error}"[:200])
                log.warning("%s: %s", source.name, state["error"])
                self._announce("status", {"name": source.name, "state": state})
            # O sursă căzută e întrebată tot mai rar, cel mult o dată la 15 minute.
            pause = min(source.interval * 2 ** min(failures, 5), max(900, source.interval))
            await asyncio.sleep(pause + random.uniform(0, 2))

    def _trace(self, vehicles: list) -> None:
        """Drumul recent al fiecărui vehicul, ca o pagină abia deschisă să-l arate imediat."""
        trails = {}
        for id_, _, _, lon, lat, _ in vehicles:
            trail = self.trails.get(id_) or deque(maxlen=TRAIL)
            if not trail or trail[-1] != (lon, lat):
                trail.append((lon, lat))
            trails[id_] = trail
        self.trails = trails

    def _announce(self, event: str, body: dict) -> None:
        message = f"event: {event}\ndata: {json.dumps(body, ensure_ascii=False)}\n\n"
        for queue in self.listeners:
            if queue.full():
                queue.get_nowait()
            queue.put_nowait(message)
