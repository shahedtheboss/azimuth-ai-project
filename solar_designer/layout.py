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
