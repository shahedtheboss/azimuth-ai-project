"""Regression tests: the full design must reproduce the numbers validated in Lessons 3–15.
Run:  .venv/bin/pytest -q
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest
from fastapi.testclient import TestClient

from api.main import app
from solar_designer.design import run_design


@pytest.fixture(scope="module")
def example():
    return run_design({"lat": 23.81, "lon": 90.41})


def test_layout_and_strings(example):
    assert example["layout"]["tilt"] == 10
    assert example["layout"]["panels"] == 247
    assert example["strings"]["panels_per_string"] == 19 and example["strings"]["strings"] == 13
    assert example["strings"]["ok"]


def test_energy_matches_lessons(example):
    assert example["inverter"]["kw"] == 100
    assert abs(example["energy"]["annual_kwh"] - 181_854) <= 2          # Lesson 5, 100 kW
    assert abs(example["energy"]["performance_ratio"] - 0.743) <= 0.002
    tilt10 = next(r for r in example["tilt_table"] if r["tilt"] == 10)
    assert abs(tilt10["annual_kwh"] - 181_442) <= 2                     # Lesson 4, 1:1 inverter


def test_money_matches_lessons(example):
    assert abs(example["finance"]["saving"] - 2_091_715) <= 2           # Lesson 13
    assert abs(example["finance"]["npv"] - 15_479_042) <= 5_000         # Lesson 14
    assert all(c["ok"] for c in example["grid"])
    assert example["options"][0]["safe"]


def test_api():
    c = TestClient(app)
    assert c.get("/api/health").json() == {"status": "ok"}
    assert c.post("/api/design", json={"monthly_kwh": [1, 2, 3]}).status_code == 422      # needs 12 bills
    r = c.post("/api/design", json={"tilts": [10], "batteries_kwh": [0]})
    assert r.status_code == 200 and r.json()["layout"]["panels"] == 247
    small = c.post("/api/design", json={"roof": {"length_ns_m": 12, "width_ew_m": 8}, "tilts": [10],
                                        "batteries_kwh": [0], "critical_load_kw": 0,
                                        "monthly_kwh": [900] * 12, "sanctioned_load_kw": 10, "transformer_kva": 25})
    assert small.status_code == 200 and small.json()["layout"]["panels"] > 0


def test_ai_tools_offline(example):
    """The assistant's tools work without calling Claude (they only read the design / re-run the engine)."""
    from api import ai
    st = {"what_if": None}
    assert ai._run_tool("get_design_section", {"section": "summary"}, example, st)["panels"] == 247
    out = ai._run_tool("run_what_if", {"tilt": 30}, example, st)
    assert out["new"]["tilt_deg"] == 30 and out["new"]["panels"] == 190 and st["what_if"] is not None


def test_ai_not_configured_returns_503(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    from api import ai
    ai._client = None
    c = TestClient(app)
    r = c.post("/api/assistant", json={"question": "Why 10°?", "design": {}})
    assert r.status_code == 503


def test_polygon_roof_matches_rectangle():
    """A 40 m x 25 m roof given as a map outline must give the same design as the rectangle."""
    import math
    lat0, lon0 = 23.81, 90.41
    dlat, dlon = 20 / 110540, 12.5 / (111320 * math.cos(math.radians(lat0)))
    poly = [[lat0 - dlat, lon0 - dlon], [lat0 - dlat, lon0 + dlon], [lat0 + dlat, lon0 + dlon], [lat0 + dlat, lon0 - dlon]]
    r = run_design({"lat": lat0, "lon": lon0, "roof_polygon": poly, "tilts": [10], "batteries_kwh": [0]})
    assert r["layout"]["panels"] == 247 and len(r["layout"]["panels_xy"]) == 247
    assert abs(r["site"]["roof_area_m2"] - 1000) < 1
