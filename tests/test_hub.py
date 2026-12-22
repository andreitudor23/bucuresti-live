"""Dârele vehiculelor: scurte, fără duplicate și fără vehicule dispărute."""
from pathlib import Path

from app.hub import TRAIL, Hub


def test_trails_are_bounded_and_forget_missing_vehicles(tmp_path: Path):
    hub = Hub(tmp_path)
    for step in range(TRAIL + 5):
        hub._trace([["a", "1", 0, 26 + step / 1000, 44.4, 0], ["b", "1", 0, 26.1, 44.4, 0]])
    assert len(hub.trails["a"]) == TRAIL
    assert len(hub.trails["b"]) == 1
    hub._trace([["a", "1", 0, 26.5, 44.4, 0]])
    assert "b" not in hub.trails
