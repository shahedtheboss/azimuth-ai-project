"""
The example project used from Lesson 4 onwards: a 40 m × 25 m flat factory roof in Dhaka.

Every lesson imports its numbers from here, so the whole chain (layout -> energy -> inverter -> strings ->
cables -> load -> battery -> money) always describes the SAME system.
"""

from functools import lru_cache
from pathlib import Path

from .components import TYPICAL_100KW_STRING_INVERTER as INVERTER
from .components import TYPICAL_550W_MONO_PERC as PANEL
from .energy import inverter_ac, load_weather, simulate_dc_power
from .layout import fit_panels

LAT, LON = 23.81, 90.41
LOCAL_TZ = "Etc/GMT-6"            # Bangladesh time = UTC+6 (the "-" sign is a quirk of the Etc/ names)
ROOF_NS_M, ROOF_EW_M = 40.0, 25.0
TILT, AZIMUTH = 10, 180          # Lesson 4: 10° gives the most energy per roof
INVERTER_KW = 100                # Lesson 5
DESIGN_T_MIN_C = 5.0             # Lesson 6 assumption (replace with the local record low)
HOT_CELL_C = 70.0                # Lesson 6 design rule

OUTPUTS = Path(__file__).resolve().parent.parent / "outputs"


def layout(tilt=TILT):
    return fit_panels(ROOF_NS_M, ROOF_EW_M, PANEL, tilt, LAT, LON)


def weather():
    return load_weather(LAT, LON)


@lru_cache(maxsize=None)
def _dc_per_kwp(tilt):
    """Hourly DC watts for 1 kWp at this tilt (energy scales in proportion to size, so simulate once)."""
    return simulate_dc_power(weather(), LAT, LON, 1.0, tilt, AZIMUTH, temp_coeff=PANEL.gamma_pmax)


def dc_kw(n_panels, tilt=TILT):
    return _dc_per_kwp(tilt) * (n_panels * PANEL.pmax_w / 1000) / 1000


def solar_ac_kw(n_panels=None, tilt=TILT, inverter_kw=INVERTER_KW):
    """Hourly AC output (kW) of the array after the inverter."""
    if n_panels is None:
        n_panels = layout(tilt).panel_count
    return inverter_ac(dc_kw(n_panels, tilt) * 1000, inverter_kw) / 1000


# ---------------------------------------------------------------------------------------------------------
# Customer side (Lessons 8–15). ⚠ ALL PLACEHOLDERS for the example factory — replace with the real customer's
# 12 monthly bills, sanctioned load, transformer rating and critical-load list.
# ---------------------------------------------------------------------------------------------------------
MONTHLY_BILLS_KWH = [52_000, 50_000, 60_000, 66_000, 70_000, 70_000,
                     68_000, 68_000, 66_000, 62_000, 56_000, 54_000]
SANCTIONED_LOAD_KW = 400
TRANSFORMER_KVA = 500
CRITICAL_LOAD_KW = 20          # loads that must never stop (IT, emergency lights, key machines)
GENSET_KW = 200                # existing diesel generator
DIESEL_BDT_PER_L = 105.0       # ⚠ placeholder — check the current official diesel price
DISCOUNT_RATE = 0.10           # ⚠ placeholder cost of money for the customer


def load_kw():
    """Hourly factory load (kW): synthetic shape scaled to the 12 monthly bills (Lesson 9)."""
    from .load import factory_load_kw, scale_to_monthly_bills
    base = factory_load_kw(weather().index, sum(MONTHLY_BILLS_KWH))
    return scale_to_monthly_bills(base, MONTHLY_BILLS_KWH)


def string_cable_runs(lay, inverter_wall="north"):
    """One-way cable length (m) from each row/string to the inverter, placed mid-way along the north wall.
    Run = along the row (row length) + across the roof to the inverter (row index × pitch) + to the middle."""
    row_len = lay.panels_per_row * (PANEL.width_m + 0.02)
    return [row_len + i * lay.pitch_m + ROOF_EW_M / 2 for i in range(lay.rows)]


AC_RUN_M = 40.0                # ⚠ placeholder: inverter to the factory's main LT panel
MAX_DC_DROP_PCT = 1.0          # design targets (common practice: ~1 % DC, ~1–2 % AC)
MAX_AC_DROP_PCT = 1.5
