"""Parserele, verificate pe răspunsuri reale salvate pe 22.12.2026."""
import json
from pathlib import Path

import pytest
from google.transit import gtfs_realtime_pb2

from app import gtfs
from app.sources.air import Air
from app.sources.heating import Heating
from app.sources.news import News, build_gazetteer
from app.sources.reports import Reports
from app.sources.traffic import Traffic
from app.sources.transport import MAX_AGE, Transport

HERE = Path(__file__).parent / "fixtures"


def text(name):
    return (HERE / name).read_text("utf-8")


@pytest.fixture
def feed():
    raw = (HERE / "vehicles.pb").read_bytes()
    message = gtfs_realtime_pb2.FeedMessage()
    message.ParseFromString(raw)
    return raw, max(e.vehicle.timestamp for e in message.entity)


def test_transport_keeps_fresh_and_counts_silent(feed):
    raw, now = feed
    out = Transport().parse(raw, now=now)
    assert out["count"] > 50 and out["silent"] > 0
    assert all(now - v[5] <= MAX_AGE for v in out["vehicles"])


def test_transport_never_leaks_plates(feed):
    raw, now = feed
    assert "XXX" not in json.dumps(Transport().parse(raw, now=now))


def test_transport_old_feed_is_not_shown_as_live(feed):
    raw, now = feed
    assert Transport().parse(raw, now=now + 3600)["count"] == 0


def test_traffic_separates_closed_from_slow():
    out = Traffic().parse(json.loads(text("traffic.json")))
    assert out["count"] and out["closed"]
    for f in out["features"]["features"]:
        assert (f["properties"]["kph"] is None) == f["properties"]["closed"]


def test_reports_drop_jams_and_translate():
    out = Reports().parse(json.loads(text("alerts.json")))
    assert set(out["by"]) == {"accident", "groapa", "lucrari", "pericol"}
    assert all("_" not in i["text"] for i in out["items"])


def test_heating_joins_map_and_table():
    out = Heating().parse((text("heat_map.html"), text("heat_table.html")))
    off = [i for i in out["items"] if i["state"] == "oprit"]
    assert out["off"] == len(off) > 20
    joined = sum(bool(i.get("streets")) for i in off)
    assert joined >= 0.8 * len(off), f"doar {joined} din {len(off)} au străzi"


def test_heating_layout_change_is_an_error_not_an_empty_city():
    with pytest.raises(ValueError):
        Heating().parse(("<html></html>", ""))


def test_air_ignores_indoor_and_broken_sensors():
    def reading(place, value, indoor=0):
        return {"location": {"id": place, "indoor": indoor, "longitude": "26.1", "latitude": "44.43"},
                "sensordatavalues": [{"value_type": "P2", "value": value}]}
    out = Air().parse([reading(1, "10"), reading(1, "20"), reading(2, "999.9"), reading(3, "8", indoor=1)])
    assert out["items"] == [{"id": "1", "pm25": 15.0, "lon": 26.1, "lat": 44.43}]


RSS = """<?xml version="1.0"?><rss><channel>
<item><title>Lucrări în Drumul Taberei</title><link>https://x.ro/1</link><pubDate>Tue, 22 Dec 2026 07:00:00 +0000</pubDate></item>
<item><title>Un proiect titanic</title><link>https://x.ro/2</link><pubDate>Tue, 22 Dec 2026 06:00:00 +0000</pubDate></item>
<item><title>Știre veche din Titan</title><link>https://x.ro/3</link><pubDate>Tue, 01 Dec 2026 06:00:00 +0000</pubDate></item>
<item><title>Link periculos</title><link>javascript:alert(1)</link><pubDate>Tue, 22 Dec 2026 06:00:00 +0000</pubDate></item>
</channel></rss>"""


def test_news_places_only_real_names():
    source = News(context={"gazetteer": build_gazetteer({"Piața Unirii": (26.10, 44.42)})})
    out = source.parse({"X": RSS}, now=1797930000)
    assert [(i["place"], i.get("number")) for i in out["items"]] == [("Drumul Taberei", 1), (None, None)]


def test_gtfs_route_id_is_not_the_line_number():
    out = gtfs.digest({
        "routes.txt": "route_id,agency_id,route_short_name,route_type,route_color,route_text_color,route_long_name\n"
                      "134,1,312,3,1D71B8,FFFFFF,Bd. Alexandru Obregia - Piata Unirii 1\n",
        "trips.txt": "route_id,trip_headsign,direction_id,shape_id\n134,Piata Unirii,0,9\n",
        "shapes.txt": "shape_id,shape_pt_lat,shape_pt_lon,shape_pt_sequence\n9,44.40,26.10,2\n9,44.39,26.09,1\n",
        "stops.txt": "stop_id,stop_name,stop_lat,stop_lon\n1,Piata Unirii,44.42,26.10\n",
    })
    assert out["routes"]["134"]["n"] == "312"
    assert out["routes"]["134"]["ways"]["0"]["path"][0] == [26.09, 44.39]
