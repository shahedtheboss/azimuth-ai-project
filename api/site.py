"""
Site detection: find the building under a map pin and its neighbours, for the 3D model and the panel layout.

1. OpenStreetMap (Overpass API): building outlines drawn by mappers, with floor counts when tagged. Free, exact
   where mapped. Data © OpenStreetMap contributors, ODbL.
2. If OpenStreetMap has no building at the pin: Gemini looks at the Esri satellite image around the pin and
   traces the roof outline (an AI estimate; the user can correct it by tracing on the map).
"""

import io
import json
import math

import requests

OVERPASS = ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter",
            "https://overpass.private.coffee/api/interpreter"]
UA = {"User-Agent": "AzimuthAI/0.1 (rooftop solar design prototype)"}
ESRI_TILE = "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"
STOREY_M = 3.2


# ---------- geometry helpers ----------
def _xy(lat, lon, lat0, lon0):
    return ((lon - lon0) * 111_320 * math.cos(math.radians(lat0)), (lat - lat0) * 110_540)


def _inside(px, py, poly):
    inside = False
    for i in range(len(poly)):
        (x1, y1), (x2, y2) = poly[i], poly[(i + 1) % len(poly)]
        if (y1 > py) != (y2 > py) and px < x1 + (py - y1) * (x2 - x1) / (y2 - y1):
            inside = not inside
    return inside


def _area(poly):
    return abs(sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1]
                   for i in range(len(poly)))) / 2


def _height(tags):
    try:
        if tags.get("height"):
            return float(str(tags["height"]).split()[0])
        if tags.get("building:levels"):
            return float(tags["building:levels"]) * STOREY_M
    except ValueError:
        pass
    return None


# ---------- 1. OpenStreetMap ----------
def from_osm(lat, lon, radius_m=150):
    q = f'[out:json][timeout:30];way["building"](around:{radius_m},{lat},{lon});out tags geom;'
    data = None
    for url in OVERPASS:
        try:
            r = requests.post(url, data={"data": q}, headers=UA, timeout=45)
            if r.ok and r.headers.get("content-type", "").startswith("application/json"):
                data = r.json()
                break
        except requests.RequestException:
            continue
    if data is None:
        return None
    buildings = []
    for el in data.get("elements", []):
        geom = el.get("geometry") or []
        if len(geom) < 4:
            continue
        poly = [[g["lat"], g["lon"]] for g in geom]
        if poly[0] == poly[-1]:
            poly = poly[:-1]
        xy = [_xy(a, b, lat, lon) for a, b in poly]
        cx, cy = sum(p[0] for p in xy) / len(xy), sum(p[1] for p in xy) / len(xy)
        buildings.append({"polygon": poly, "xy": xy, "tags": el.get("tags", {}),
                          "contains_pin": _inside(0, 0, xy), "dist": math.hypot(cx, cy), "area": _area(xy)})
    if not buildings:
        return {"target": None, "neighbors": []}
    hits = [b for b in buildings if b["contains_pin"]]
    near = sorted([b for b in buildings if b["dist"] < 35 and b["area"] > 30], key=lambda b: b["dist"])
    target = (hits or near or [None])[0]
    neighbors = [{"polygon": b["polygon"], "height_m": _height(b["tags"]) or 2 * STOREY_M}
                 for b in sorted(buildings, key=lambda b: b["dist"]) if b is not target][:80]
    if target is None:
        return {"target": None, "neighbors": neighbors}
    h = _height(target["tags"])
    return {"target": {"polygon": target["polygon"], "area_m2": round(target["area"], 1),
                       "storeys": max(1, round(h / STOREY_M)) if h else None,
                       "name": target["tags"].get("name"), "building": target["tags"].get("building")},
            "neighbors": neighbors}


# ---------- 2. Gemini on the satellite image ----------
def _tile_xy(lat, lon, z):
    n = 2 ** z
    x = (lon + 180) / 360 * n
    y = (1 - math.log(math.tan(math.radians(lat)) + 1 / math.cos(math.radians(lat))) / math.pi) / 2 * n
    return x, y


def _px_to_latlon(px, py, z):
    n = 256 * 2 ** z
    lon = px / n * 360 - 180
    lat = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * py / n))))
    return lat, lon


def satellite_image(lat, lon, z=19, grid=3):
    """Stitch grid × grid Esri tiles around the pin. Returns (PNG bytes, (global px of top-left), pin px in image)."""
    from PIL import Image, ImageDraw
    tx, ty = _tile_xy(lat, lon, z)
    x0, y0 = int(tx) - grid // 2, int(ty) - grid // 2
    img = Image.new("RGB", (256 * grid, 256 * grid))
    for i in range(grid):
        for j in range(grid):
            r = requests.get(ESRI_TILE.format(z=z, x=x0 + i, y=y0 + j), headers=UA, timeout=15)
            r.raise_for_status()
            img.paste(Image.open(io.BytesIO(r.content)).convert("RGB"), (256 * i, 256 * j))
    pin = (tx * 256 - x0 * 256, ty * 256 - y0 * 256)
    d = ImageDraw.Draw(img)
    d.ellipse([pin[0] - 6, pin[1] - 6, pin[0] + 6, pin[1] + 6], outline=(255, 0, 0), width=3)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue(), (x0 * 256, y0 * 256), pin


DETECT_SCHEMA = {
    "type": "object",
    "properties": {
        "found": {"type": "boolean"},
        "polygon": {"type": "array", "description": "Roof outline corners in image pixels, clockwise",
                    "items": {"type": "object", "properties": {"x": {"type": "number"}, "y": {"type": "number"}},
                              "required": ["x", "y"]}},
        "storeys_estimate": {"type": "integer", "description": "Estimated number of floors, 0 if unknown"},
        "notes": {"type": "string"},
    },
    "required": ["found", "polygon", "storeys_estimate", "notes"],
}


def from_satellite(lat, lon):
    from google.genai import types
    from api import ai
    z = 19
    png, origin_px, pin = satellite_image(lat, lon, z)
    prompt = (f"This is a top-down satellite image, 768 x 768 pixels, about 0.27 m per pixel. A red circle marks a point "
              f"at pixel ({pin[0]:.0f}, {pin[1]:.0f}). Trace the outline of the ROOF of the single building under or "
              "nearest to the red circle, as polygon corners in image pixel coordinates (x to the right, y down). "
              "Use 4 to 12 corners following the roof edges. If there is no building there, set found to false.")
    resp = ai._generate([types.Part.from_bytes(data=png, mime_type="image/png"), types.Part.from_text(text=prompt)],
                        types.GenerateContentConfig(response_mime_type="application/json",
                                                    response_json_schema=DETECT_SCHEMA))
    out = json.loads(resp.text or "{}")
    pts = out.get("polygon") or []
    if not out.get("found") or len(pts) < 3:
        return None
    poly = [list(_px_to_latlon(origin_px[0] + p["x"], origin_px[1] + p["y"], z)) for p in pts
            if 0 <= p["x"] <= 768 and 0 <= p["y"] <= 768]
    if len(poly) < 3:
        return None
    xy = [_xy(a, b, lat, lon) for a, b in poly]
    area = _area(xy)
    if not 20 <= area <= 200_000:
        return None
    return {"polygon": poly, "area_m2": round(area, 1),
            "storeys": out.get("storeys_estimate") or None, "notes": out.get("notes", "")}


def detect(lat, lon):
    osm = None
    try:
        osm = from_osm(lat, lon)
    except Exception:
        osm = None
    neighbors = (osm or {}).get("neighbors", [])
    if osm and osm.get("target"):
        t = osm["target"]
        return {"source": "openstreetmap", "polygon": t["polygon"], "area_m2": t["area_m2"], "storeys": t["storeys"],
                "neighbors": neighbors, "note": "Building outline from OpenStreetMap (© OpenStreetMap contributors)."}
    sat = from_satellite(lat, lon)          # may raise ai.AINotConfigured etc. -> handled by the API layer
    if sat:
        return {"source": "ai_satellite", "polygon": sat["polygon"], "area_m2": sat["area_m2"],
                "storeys": sat["storeys"], "neighbors": neighbors,
                "note": "Roof traced by Gemini from satellite imagery (Esri). Check it on the map and correct it if needed."}
    return {"source": "none", "polygon": None, "area_m2": None, "storeys": None, "neighbors": neighbors,
            "note": "No building found at the pin. Move the pin onto the roof, or trace the roof by hand."}
