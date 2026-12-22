"""Pornește colectorii, ține ultima stare și anunță browserele conectate."""
from __future__ import annotations

import asyncio
import json
import logging
import os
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
from .sources.arrivals import Arrivals
from .sources.heating import Heating
from .sources.metro import Metro, departures
from .sources.news import News, build_gazetteer
from .sources.planes import Planes
from .sources.reports import Reports
from .sources.traffic import Traffic
from .sources.transport import Transport
from .sources.weather import Weather

log = logging.getLogger("uvicorn.error")
TRAIL = 15  # poziții păstrate per vehicul: circa 5 minute la o citire de 20 s
AGENT = "bucuresti-live/1.0 (+https://github.com/andreitudor23/bucuresti-live)"
KEEP_HISTORY = os.environ.get("HARTA_ISTORIC", "1") != "0"
WITHOUT = {n.strip() for n in os.environ.get("HARTA_FARA", "").split(",")}  # ex. HARTA_FARA=traffic,reports


class Hub:
    def __init__(self, data: Path):
        self.data = data
        self.sources = [s() for s in (
            Transport, Metro, Arrivals, Planes, Traffic, Reports, Heating, Air, News, Weather)
            if s.name not in WITHOUT]
        self.payloads: dict[str, str] = {}
        self.status = {s.name: {"label": s.label, "credit": s.credit, "every": s.interval,
                                "ok": None, "at": None, "error": None} for s in self.sources}
        self.latest: dict[str, dict] = {}
        self.routes: dict = {}
        self.stations: dict[str, list] = {}
        self.metro: dict = {}
        self.timetable_ready = asyncio.Event()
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

    def _use(self, timetable: dict) -> None:
        self.routes = timetable["routes"]
        self.stations = {i: [name, lon, lat, kind] for i, name, lon, lat, kind in timetable["stations"]}
        self.metro = timetable["metro"]
        for source in self.sources:
            if source.name == "news":
                source.context["gazetteer"] = build_gazetteer(timetable["stops"])
            elif source.name == "metro":
                source.context.update(
                    metro=self.metro, courses={}, where={i: (s[1], s[2]) for i, s in self.stations.items()})
        self.timetable_ready.set()
        self._announce("routes", {"count": len(self.routes)})

    async def _timetable(self) -> None:
        if saved := gtfs.cached(self.data):
            self._use(saved)
        while True:
            try:
                if gtfs.stale(self.data):
                    self._use(await gtfs.download(self.http, self.data))
                await asyncio.sleep(6 * 3600)
            except Exception as error:
                log.warning("orar GTFS: %s", error)
                if not self.timetable_ready.is_set() and "metro" in self.status:
                    self.status["metro"].update(ok=False, error="orarul nu s-a putut descărca")
                    self._announce("status", {"name": "metro", "state": self.status["metro"]})
                await asyncio.sleep(120)

    async def _collect(self, source) -> None:
        failures = 0
        if source.needs_timetable:
            await self.timetable_ready.wait()
        while True:
            state = self.status[source.name]
            try:
                payload = await source.read(self.http)
                failures = 0
                state.update(ok=True, at=int(time.time()), error=None)
                if source.name == "transport":
                    self._trace(payload["vehicles"])
                self.latest[source.name] = payload
                self.payloads[source.name] = json.dumps(source.public(payload), ensure_ascii=False)
                if KEEP_HISTORY:
                    self.history.add(source.name, payload, source.keep_history)
                self._announce("layer", {"name": source.name, "state": state})
            except Exception as error:
                failures += 1
                state.update(ok=False, error=f"{type(error).__name__}: {error}"[:200])
                log.warning("%s: %s", source.name, state["error"])
                self._announce("status", {"name": source.name, "state": state})
            self._report()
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

    def board(self, stop: str) -> list[dict]:
        """Tabela unei stații: estimări live pentru suprafață, orar pentru metrou."""
        if self.stations[stop][3] == "metrou":
            now, rows = time.time(), []
            for trip, midnight in departures(self.metro, now, after=3600):
                for station, _, leave in trip["calls"][:-1]:
                    if station == stop and now - 15 <= midnight + leave <= now + 3600:
                        rows.append({"route": trip["route"], "to": trip["to"], "ts": int(midnight + leave)})
            return sorted(rows, key=lambda r: r["ts"])[:12]
        calls = self.latest.get("arrivals", {}).get("stops", {}).get(stop, [])
        return [{"route": route, "to": self.stations.get(last, [""])[0], "ts": ts}
                for ts, route, last in calls if ts >= time.time() - 30]

    def _report(self) -> None:
        """data/stare.json: starea surselor, citibilă și fără browser, când ceva pare greșit."""
        arrivals = self.latest.get("arrivals", {})
        boards = arrivals.get("stops", {})
        report = {
            "la": int(time.time()), "surse": self.status,
            "numar": {name: payload.get("count") for name, payload in self.latest.items()},
            "sosiri": {"statii": len(boards), "recunoscute": sum(i in self.stations for i in boards),
                       "cu_ora": arrivals.get("timed"), "fara_ora": arrivals.get("untimed"),
                       "exemple": dict(list(boards.items())[:3])},
        }
        try:
            (self.data / "stare.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), "utf-8")
        except OSError as error:
            log.warning("stare.json: %s", error)

    def _announce(self, event: str, body: dict) -> None:
        message = f"event: {event}\ndata: {json.dumps(body, ensure_ascii=False)}\n\n"
        for queue in self.listeners:
            if queue.full():
                queue.get_nowait()
            queue.put_nowait(message)
