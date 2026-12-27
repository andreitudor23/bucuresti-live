"""Metrou după orar, sosiri, avioane și vreme."""
import asyncio
import io
import time
import zipfile
from datetime import datetime

import pytest
from google.transit import gtfs_realtime_pb2

from app import gtfs
from app.hub import Hub
from app.sources.arrivals import Arrivals
from app.sources.metro import CITY, Metro, along, course, fill_times
from app.sources.planes import Planes
from app.sources.weather import Weather

FILES = {
    "routes.txt": "route_id,agency_id,route_short_name,route_type,route_long_name\n970,2,M3,1,Preciziei - Anghel Saligny\n84,1,61,11,x\n",
    "trips.txt": "route_id,service_id,trip_id,trip_headsign,direction_id,shape_id\n970,LV,T1,Anghel Saligny,1,141\n970,SD,T2,Anghel Saligny,1,141\n84,LV,B1,Rosetti,0,7\n",
    "shapes.txt": "shape_id,shape_pt_lat,shape_pt_lon,shape_pt_sequence\n141,44.43,26.00,0\n141,44.44,26.05,1\n141,44.43,26.10,2\n",
    "stops.txt": "stop_id,stop_name,stop_lat,stop_lon,location_type,parent_station\nA,Preciziei,44.43,26.00,1,\nA1,Preciziei,44.43,26.00,,A\nB,Anghel Saligny,44.43,26.10,1,\nB1,Anghel Saligny,44.43,26.10,,B\n4000,Romana,44.44,26.09,,\nIN,Intrare,44.44,26.09,2,A\n",
    "calendar.txt": "service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,start_date,end_date\nLV,1,1,1,1,1,0,0,20261201,20270105\nSD,0,0,0,0,0,1,1,20261201,20270105\n",
    "stop_times.txt": "trip_id,arrival_time,departure_time,stop_id,stop_sequence\nT1,23:50:00,23:51:00,A1,1\nT1,24:10:00,24:10:00,B1,2\nB1,10:00:00,10:00:00,4000,1\nT2,10:00:00,10:00:00,A1,1\nT2,10:20:00,10:20:00,B1,2\n",
}


@pytest.fixture
def timetable():
    memory = io.BytesIO()
    with zipfile.ZipFile(memory, "w") as z:
        for name, text in FILES.items():
            z.writestr(name, text)
    return gtfs.unpack(memory.getvalue())


def at(*when):
    return datetime(*when, tzinfo=CITY).timestamp()


def source(timetable):
    return Metro(context={"where": {s[0]: (s[2], s[3]) for s in timetable["stations"]}})


def test_unpack_keeps_only_metro_and_real_stops(timetable):
    assert [t["id"] for t in timetable["metro"]["trips"]] == ["T1", "T2"]
    assert [(s[0], s[4]) for s in timetable["stations"]] == [("A", "metrou"), ("B", "metrou"), ("4000", "statie")]


def test_train_crosses_midnight_and_follows_the_tunnel(timetable):
    # Marți 22.12 la 23:55 trenul e în mers; miercuri la 00:05 e tot el.
    for now in (at(2026, 12, 22, 23, 55), at(2026, 12, 23, 0, 5)):
        out = source(timetable).parse(timetable["metro"], now=now)
        assert out["count"] == 1
    path = next(t for t in out["trains"] if t["path"][0][0] <= now)["path"]
    assert [26.05, 44.44] in [p[1:] for p in path]
    assert [p[0] for p in path] == sorted(p[0] for p in path)


def test_weekend_service_stays_out_of_weekdays(timetable):
    assert source(timetable).parse(timetable["metro"], now=at(2026, 12, 22, 10, 5))["count"] == 0
    assert source(timetable).parse(timetable["metro"], now=at(2026, 12, 26, 10, 5))["count"] == 1


def test_loop_uses_the_first_pass():
    # Traseul trece de două ori prin același punct, ca M1 la Dristor.
    shape = [[26.0, 44.4], [26.02, 44.4], [26.02, 44.42], [26.0, 44.42], [26.0, 44.4], [25.98, 44.4]]
    marks = along(shape, [[26.0, 44.4], [26.02, 44.42], [26.0, 44.4], [25.98, 44.4]])
    assert marks == sorted(marks) and marks[0] == 0 and marks[2] > marks[1]


def test_stop_far_from_the_line_falls_back_to_straight_travel():
    assert len(course([[26, 44.4], [26.1, 44.4]], [[26, 44.4], [26, 44.6]], [["A", 0, 10], ["B", 60, 60]])) == 3


def test_minor_stations_get_times_by_distance():
    # Ca la Politehnica: orarul are ore doar la capete, iar stația din mijloc e la un sfert de drum.
    calls = [["A", 0, 60], ["B", None, None], ["C", 460, 460]]
    assert fill_times(calls, [0, 1000, 4000]) == [["A", 0, 60], ["B", 160, 160], ["C", 460, 460]]
    assert fill_times(calls, None)[1] == ["B", 260, 260]
    assert fill_times([["A", None, None], ["B", 5, 5]], None) == []


def test_unpack_fills_blank_times():
    files = dict(FILES)
    files["stops.txt"] += "M,Mijloc,44.44,26.05,1,\n"
    files["stop_times.txt"] = ("trip_id,arrival_time,departure_time,stop_id,stop_sequence\n"
                               "T1,10:00:00,10:00:00,A1,1\nT1,,,M,2\nT1,10:20:00,10:20:00,B1,3\n")
    memory = io.BytesIO()
    with zipfile.ZipFile(memory, "w") as z:
        for name, text in files.items():
            z.writestr(name, text)
    calls = gtfs.unpack(memory.getvalue())["metro"]["trips"][0]["calls"]
    assert [c[0] for c in calls] == ["A", "M", "B"] and abs(calls[1][1] - 36600) <= 1


def updates(*rows):
    m = gtfs_realtime_pb2.FeedMessage()
    m.header.gtfs_realtime_version = "2.0"
    e = m.entity.add(id="1")
    e.trip_update.trip.route_id = "84"
    for stop, ts in rows:
        u = e.trip_update.stop_time_update.add(stop_id=stop)
        if ts:
            u.arrival.time = ts
        else:
            u.arrival.delay = 60
    return m.SerializeToString()


def test_arrivals_drop_the_past_and_the_terminus():
    out = Arrivals().parse(updates(("1", 900), ("2", 1100), ("3", 1300)), now=1000)
    assert out["stops"] == {"2": [(1100, "84", "3")]}
    assert Arrivals().public(out) == {"count": 1}


def test_arrivals_without_times_are_an_error():
    with pytest.raises(ValueError):
        Arrivals().parse(updates(("1", 0), ("2", 0)), now=1000)


def test_planes_skip_ground_and_convert_units():
    base = {"hex": "a", "flight": "LOT3DL ", "t": "B38M", "lat": 44.5, "lon": 25.6, "gs": 413.6, "track": 90}
    out = Planes().parse({"ac": [{**base, "alt_baro": 37000}, {**base, "alt_baro": "ground"}, {"hex": "b"}]}, now=0)
    assert [(p["flight"], p["metres"], p["kph"]) for p in out["items"]] == [("LOT3DL", 11280, 766)]
    assert Planes().parse({"ac": None})["count"] == 0


def test_weather_in_words():
    out = Weather().parse({"current": {"temperature_2m": -1.6, "weather_code": 71, "wind_speed_10m": 11.7}})
    assert (out["temperature"], out["sky"], out["wind"]) == (-2, "ninsoare slabă", 12)


def test_station_board_uses_the_schedule_for_metro(timetable, tmp_path):
    async def build():
        return Hub(tmp_path)
    hub = asyncio.run(build())
    hub.stations = {s[0]: s[1:] for s in timetable["stations"]}
    now = time.time()
    midnight = datetime.fromtimestamp(now, CITY).replace(hour=0, minute=0, second=0, microsecond=0)
    soon = int(now - midnight.timestamp()) + 300
    hub.metro = {"calendar": {"Z": {"days": [True] * 7, "from": "20000101", "to": "20991231"}}, "shapes": {},
                 "trips": [{"id": "x", "route": "970", "service": "Z", "to": "B", "shape": "",
                            "calls": [["A", soon, soon], ["B", soon + 60, soon + 60]]}]}
    assert [r["route"] for r in hub.board("A")] == ["970"]
    assert hub.board("B") == []  # la capăt nu mai pleacă nimic
    assert hub.board("4000") == []


def test_saved_timetable_is_used_even_when_old(timetable, tmp_path):
    import json
    import os
    assert gtfs.cached(tmp_path) is None and gtfs.stale(tmp_path)
    file = gtfs.cache_file(tmp_path)
    file.write_text(json.dumps(timetable), "utf-8")
    assert not gtfs.stale(tmp_path)
    os.utime(file, (0, 0))
    assert gtfs.stale(tmp_path) and gtfs.cached(tmp_path)["routes"]["970"]["n"] == "M3"


def test_planes_try_the_second_network_when_the_first_refuses():
    import httpx

    def answer(request):
        if "adsb.fi" in request.url.host:
            return httpx.Response(429)
        return httpx.Response(200, json={"ac": []})

    async def read(handler):
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            return await Planes().read(http)

    assert asyncio.run(read(answer))["count"] == 0
    with pytest.raises(ConnectionError, match="adsb.fi: 429; api.adsb.lol: 429"):
        asyncio.run(read(lambda request: httpx.Response(429)))


def test_departures_hours_too_early_are_mended():
    from app.sources.metro import mend
    good = [[["A", t, t], ["B", None, None], ["C", t + 900, t + 900]] for t in (0, 540, 1080)]
    wrong = [["A", 0, 0], ["B", None, None], ["C", 36000, 36000]]
    assert mend([*good, wrong]) == 1
    assert wrong[0] == ["A", 35100, 35100]
    assert good[0][0] == ["A", 0, 0]
