"""Serverul: pagina, straturile curente și fluxul de actualizări (SSE)."""
from __future__ import annotations

import asyncio
import mimetypes
import os
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import Response, StreamingResponse
from fastapi.staticfiles import StaticFiles

from .hub import Hub

ROOT = Path(__file__).resolve().parent.parent
# Pe Windows, registrul poate servi .mjs ca text simplu, iar browserul refuză modulul.
mimetypes.add_type("text/javascript", ".mjs")
mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("font/woff2", ".woff2")

hub = Hub(Path(os.environ.get("HARTA_DATA", ROOT / "data")))


@asynccontextmanager
async def lifespan(_: FastAPI):
    await hub.start()
    yield
    await hub.stop()


app = FastAPI(title="București live", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
MAX_LISTENERS = 300  # peste atât, pagina citește datele la 30 s în loc să țină o legătură deschisă


@app.middleware("http")
async def headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    return response


app.add_middleware(GZipMiddleware, minimum_size=2000)


@app.get("/api/state")
def state():
    return {"now": int(time.time()), "sources": hub.status, "history": hub.history.summary()}


@app.get("/api/layer/{name}")
def layer(name: str):
    if name not in hub.status:
        raise HTTPException(404, "Strat necunoscut")
    if name not in hub.payloads:
        raise HTTPException(503, "Sursa nu a răspuns încă")
    return Response(hub.payloads[name], media_type="application/json", headers={"Cache-Control": "no-store"})


@app.get("/api/trails")
def trails():
    return {i: list(t) for i, t in hub.trails.items() if len(t) > 1}


@app.get("/api/routes")
def routes():
    """Numele liniilor; traseul complet doar pentru tramvaie, tipărite permanent pe hartă."""
    light = {i: {k: r[k] for k in ("n", "name", "mode")} for i, r in hub.routes.items()}
    rails = [w["path"] for r in hub.routes.values() if r["mode"] == "tramvai" for w in r.get("ways", {}).values()]
    tubes = [w["path"] for r in hub.routes.values() if r["mode"] == "metrou" for w in r.get("ways", {}).values()]
    return {"routes": light, "rails": rails, "tubes": tubes}


@app.get("/api/stops")
def stops():
    return [[i, *s] for i, s in hub.stations.items()]


@app.get("/api/stop/{stop_id}")
def stop(stop_id: str):
    if stop_id not in hub.stations:
        raise HTTPException(404, "Stație necunoscută")
    name, lon, lat, kind = hub.stations[stop_id]
    source = hub.status["metro" if kind == "metrou" else "arrivals"]
    return {"id": stop_id, "name": name, "lon": lon, "lat": lat, "kind": kind,
            "ok": source["ok"], "board": hub.board(stop_id)}


@app.get("/api/route/{route_id}")
def route(route_id: str):
    if route_id not in hub.routes:
        raise HTTPException(404, "Linie necunoscută")
    return hub.routes[route_id]


@app.get("/api/stream")
async def stream(request: Request):
    if len(hub.listeners) >= MAX_LISTENERS:
        raise HTTPException(503, "Prea mulți vizitatori deodată")
    queue: asyncio.Queue = asyncio.Queue(maxsize=50)
    hub.listeners.add(queue)

    async def events():
        try:
            yield "retry: 4000\n\n"
            while not await request.is_disconnected():
                try:
                    yield await asyncio.wait_for(queue.get(), 15)
                except asyncio.TimeoutError:
                    yield ": viu\n\n"
        finally:
            hub.listeners.discard(queue)

    return StreamingResponse(events(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


class Fresh(StaticFiles):
    """Browserul întreabă de fiecare dată dacă fișierul s-a schimbat: fără versiuni amestecate."""

    def file_response(self, *args, **kwargs):
        response = super().file_response(*args, **kwargs)
        response.headers["Cache-Control"] = "no-cache"
        return response


app.mount("/", Fresh(directory=ROOT / "web", html=True), name="web")
