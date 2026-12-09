"""
Azimuth AI API server.

Run it (serves the website AND the API on one address):
    .venv/bin/uvicorn api.main:app --port 8000
Then open http://localhost:8000  ·  interactive API docs: http://localhost:8000/docs
"""

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from api import ai, site
from solar_designer.design import DEFAULTS, run_design

FRONTEND = Path(__file__).resolve().parent.parent / "frontend"


class Roof(BaseModel):
    length_ns_m: float = Field(40.0, gt=3, le=2000, description="Roof size north–south (m)")
    width_ew_m: float = Field(25.0, gt=3, le=2000, description="Roof size east–west (m)")
    setback_m: float = Field(1.0, ge=0, le=10, description="Free strip along every edge (m)")


class DesignRequest(BaseModel):
    project_name: str = "New project"
    client: str = ""
    lat: float = Field(23.81, ge=-60, le=70)
    lon: float = Field(90.41, ge=-180, le=180)
    roof: Roof = Roof()
    monthly_kwh: list[float] = Field(DEFAULTS["monthly_kwh"], min_length=12, max_length=12)
    sanctioned_load_kw: float = Field(400.0, gt=0)
    transformer_kva: float = Field(500.0, gt=0)
    critical_load_kw: float = Field(20.0, ge=0)
    backup_hours: int = Field(2, ge=0, le=12)
    genset_kw: float = Field(200.0, ge=0)
    storeys: int = Field(2, ge=1, le=60, description="Building height in storeys (used by the 3D view)")
    roof_polygon: list[list[float]] | None = Field(None, description="Roof outline [[lat, lon], ...] from the map")
    context_buildings: list[dict] | None = Field(None, max_length=120, description="Neighbouring buildings for 3D")
    tilts: list[int] = Field(DEFAULTS["tilts"], min_length=1, max_length=10)
    batteries_kwh: list[float] = Field(DEFAULTS["batteries_kwh"], min_length=1, max_length=5)


app = FastAPI(title="Azimuth AI", description="Rooftop solar design engine (prototype). Prices and tariffs are placeholders.")


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.post("/api/design")
def design(req: DesignRequest):
    """Full design: layout, energy, inverter, strings, cables, grid checks, battery, bill, BoQ, cash flow, options."""
    try:
        return run_design(req.model_dump())
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except OSError as e:          # weather download failed (no internet / PVGIS down)
        raise HTTPException(status_code=502, detail=f"Could not get weather data: {e}")


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    design: dict
    history: list[dict] = Field(default_factory=list, max_length=20)


class BillRequest(BaseModel):
    data_base64: str = Field(min_length=10, max_length=12_000_000)   # ~8 MB file
    media_type: str


def _ai_errors(fn):
    try:
        return fn()
    except ai.AINotConfigured as e:
        raise HTTPException(status_code=503, detail=f"AI not configured: {e}")
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except ai.AIRateLimited:
        raise HTTPException(status_code=429, detail="The AI service is busy. Try again in a minute.")
    except ai.AIServiceError as e:
        raise HTTPException(status_code=502, detail=str(e))
    except OSError:
        raise HTTPException(status_code=502, detail="Could not reach the AI service (network).")


@app.post("/api/assistant")
def assistant(req: AskRequest):
    """Ask Azimuth: Gemini answers about the given design, using engine tools for every number."""
    return _ai_errors(lambda: ai.ask(req.question, req.design, req.history))


class SiteRequest(BaseModel):
    lat: float = Field(ge=-60, le=70)
    lon: float = Field(ge=-180, le=180)


@app.post("/api/site")
def detect_site(req: SiteRequest):
    """Find the building at the pin (OpenStreetMap, else Gemini on satellite imagery) and its neighbours."""
    return _ai_errors(lambda: site.detect(req.lat, req.lon))


@app.post("/api/read-bill")
def read_bill(req: BillRequest):
    """Read monthly kWh from an electricity-bill image or PDF (base64)."""
    return _ai_errors(lambda: ai.read_bill(req.data_base64, req.media_type))


app.mount("/", StaticFiles(directory=FRONTEND, html=True), name="frontend")
