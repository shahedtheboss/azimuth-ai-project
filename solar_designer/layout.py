"""
Roof layout: how many panels fit on a flat rectangular roof?

Picture a flat factory roof seen from the side. Panels sit in rows running east–west,
each row tilted up towards the south. A tilted row casts a shadow BEHIND it (to the north).
If the next row is too close, it sits in that shadow and loses power.

        sun (south, low in winter)
           \\
            \\       row 1          row 2
             \\       /|             /|
              \\     / |  height    / |
               \\   /  |           /  |
    ____________\\_/___|__shadow__/___|________
                 |<-- pitch (row-to-row distance) -->|

The worst shadows happen in WINTER (sun lowest), so we size the gap so that on
21 December, between 9:00 and 15:00, no row shades the next one.
"""

import math
from dataclasses import dataclass

import pandas as pd
import pvlib


@dataclass
class RoofLayout:
    tilt_deg: float
    rows: int
    panels_per_row: int
    pitch_m: float          # distance from the front of one row to the front of the next
    gcr: float              # ground coverage ratio = panel length / pitch (how "packed" the roof is)

    @property
    def panel_count(self):
        return self.rows * self.panels_per_row


def winter_sun_angles(latitude, longitude, utc_offset_hours=6, start_hour=9, end_hour=15):
    """Sun elevation & azimuth on 21 December between start_hour and end_hour local time (every 15 min)."""
    tz = f"Etc/GMT-{utc_offset_hours}"  # Etc/GMT-6 means UTC+6 (Bangladesh)
    times = pd.date_range(f"2025-12-21 {start_hour:02d}:00", f"2025-12-21 {end_hour:02d}:00", freq="15min", tz=tz)
    sp = pvlib.solarposition.get_solarposition(times, latitude, longitude)
    return sp["apparent_elevation"], sp["azimuth"]


def row_pitch(panel_slope_length_m, tilt_deg, latitude, longitude, min_gap_m=0.5):
    """
    Row-to-row distance so rows don't shade each other on 21 Dec, 9:00–15:00.

    panel_slope_length_m: the panel's length up the slope (portrait = long side).
    min_gap_m: walkway for cleaning/maintenance, even if there is no shadow (e.g. flat panels).
    """
    tilt = math.radians(tilt_deg)
    footprint = panel_slope_length_m * math.cos(tilt)   # how much floor the row covers
    height = panel_slope_length_m * math.sin(tilt)      # how high the back edge rises

    elevation, azimuth = winter_sun_angles(latitude, longitude)
    # Shadow length in the north–south direction = height / tan(elevation) × cos(sun's angle from south)
    shadow_ns = height / pd.Series(elevation).apply(lambda e: math.tan(math.radians(e)))
    shadow_ns = shadow_ns * pd.Series(azimuth).apply(lambda a: abs(math.cos(math.radians(a - 180))))
    gap = max(shadow_ns.max(), min_gap_m)
    return footprint + gap


def fit_panels(roof_length_ns_m, roof_width_ew_m, panel, tilt_deg, latitude, longitude,
               edge_setback_m=1.0, min_gap_m=0.5):
    """
    Fit panels in portrait (long side up the slope) on a rectangular flat roof.

    roof_length_ns_m: roof size in the north–south direction (rows stack this way)
    roof_width_ew_m:  roof size in the east–west direction (panels sit side by side this way)
    edge_setback_m:   free strip along every edge (fire access, wind, parapet shade)
    """
    usable_ns = roof_length_ns_m - 2 * edge_setback_m
    usable_ew = roof_width_ew_m - 2 * edge_setback_m

    pitch = row_pitch(panel.length_m, tilt_deg, latitude, longitude, min_gap_m)
    footprint = panel.length_m * math.cos(math.radians(tilt_deg))

    rows = 0 if usable_ns < footprint else int((usable_ns - footprint) // pitch) + 1
    per_row = int(usable_ew // (panel.width_m + 0.02))   # 2 cm clamp gap between panels
    return RoofLayout(tilt_deg, rows, per_row, pitch, panel.length_m / pitch)


# ---------------------------------------------------------------------------------------------------------
# Any roof shape (polygon), e.g. a building outline detected from OpenStreetMap or satellite imagery
# ---------------------------------------------------------------------------------------------------------
M_PER_DEG_LAT = 110_540.0
M_PER_DEG_LON_EQ = 111_320.0


def latlon_to_xy(points_latlon, lat0, lon0):
    """Local flat coordinates in metres around (lat0, lon0): x = east, y = north. Accurate to centimetres over a roof."""
    k = M_PER_DEG_LON_EQ * math.cos(math.radians(lat0))
    return [((lon - lon0) * k, (lat - lat0) * M_PER_DEG_LAT) for lat, lon in points_latlon]


def polygon_area(xy):
    """Shoelace formula (m²)."""
    a = 0.0
    for i in range(len(xy)):
        x1, y1 = xy[i]
        x2, y2 = xy[(i + 1) % len(xy)]
        a += x1 * y2 - x2 * y1
    return abs(a) / 2


def polygon_centroid(points_latlon):
    lats = [p[0] for p in points_latlon]
    lons = [p[1] for p in points_latlon]
    return sum(lats) / len(lats), sum(lons) / len(lons)


def _scanline(xy, y):
    """x-intervals where the horizontal line at height y is inside the polygon."""
    xs = []
    for i in range(len(xy)):
        (x1, y1), (x2, y2) = xy[i], xy[(i + 1) % len(xy)]
        if (y1 <= y < y2) or (y2 <= y < y1):
            xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
    xs.sort()
    return [(xs[i], xs[i + 1]) for i in range(0, len(xs) - 1, 2)]


def _intersect(a, b):
    out = []
    for a1, a2 in a:
        for b1, b2 in b:
            lo, hi = max(a1, b1), min(a2, b2)
            if hi > lo:
                out.append((lo, hi))
    return out


@dataclass
class PolygonLayout:
    tilt_deg: float
    rows: int
    panels_per_row: int          # longest row
    pitch_m: float
    gcr: float
    panels_xy: list              # centre of each panel's footprint (x east, y north), metres

    @property
    def panel_count(self):
        return len(self.panels_xy)


def fit_panels_polygon(xy, panel, tilt_deg, latitude, longitude, edge_setback_m=1.0, min_gap_m=0.5):
    """
    Rows run east–west (panels face south). Row pitch from the same winter-shadow rule as fit_panels().
    For each row, the usable width is where the whole row depth fits inside the roof outline, minus the setback
    on both ends. Setback from sloping edges is applied horizontally (a close approximation for most roofs).
    """
    pitch = row_pitch(panel.length_m, tilt_deg, latitude, longitude, min_gap_m)
    foot = panel.length_m * math.cos(math.radians(tilt_deg))
    step = panel.width_m + 0.02
    ys = [p[1] for p in xy]
    y_top, y_min = max(ys) - edge_setback_m, min(ys) + edge_setback_m
    panels, counts = [], []
    while y_top - foot >= y_min:
        bands = [_scanline(xy, y) for y in (y_top - 1e-6, y_top - foot / 2, y_top - foot + 1e-6)]
        spans = _intersect(_intersect(bands[0], bands[1]), bands[2])
        count = 0
        for lo, hi in spans:
            lo, hi = lo + edge_setback_m, hi - edge_setback_m
            n = int((hi - lo + 0.02) // step) if hi > lo else 0
            for i in range(n):
                panels.append((lo + i * step + panel.width_m / 2, y_top - foot / 2))
            count += n
        if count:
            counts.append(count)
        y_top -= pitch
    return PolygonLayout(tilt_deg, len(counts), max(counts, default=0), pitch, panel.length_m / pitch, panels)
