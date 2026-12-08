"""
LESSON 1 — How much electricity does a 5 kW solar system in Dhaka make in a year?

Run it:
    .venv/bin/python lessons/01_dhaka_5kw_yield.py

The big idea (read this first):
    sunlight hitting the panel  ->  DC power from the panels  ->  AC power from the inverter
    (W per m²)                       (watts)                       (watts your building uses)

We do this calculation for EVERY HOUR of a typical year (8760 hours), then add it up.
Every serious solar tool (PVsyst, SAM, HOMER) works on this same basic idea.
"""

from pathlib import Path

import pandas as pd
import pvlib

# ---------------------------------------------------------------------------
# 1. THE SITE — where is the system?
# ---------------------------------------------------------------------------
LATITUDE = 23.81    # Dhaka
LONGITUDE = 90.41
SITE_NAME = "Dhaka"

# ---------------------------------------------------------------------------
# 2. THE SYSTEM — what are we installing?
# ---------------------------------------------------------------------------
SYSTEM_SIZE_KWP = 5.0   # kWp = "kilowatt peak" = total panel power in perfect lab conditions
                        # (1000 W/m² sunlight, 25 °C). Real output is almost always lower.

TILT_DEG = 23           # How steeply the panels are angled. Rule of thumb: tilt ≈ latitude.
AZIMUTH_DEG = 180       # Which direction they face. 180 = south (best in Bangladesh,
                        # because we are north of the equator, so the sun is in the south sky).

TEMP_COEFF = -0.0037    # Panels LOSE power when hot: about 0.37% per °C above 25 °C.
                        # (Read this number from any panel's datasheet: "γ Pmax".)

SYSTEM_LOSSES = 0.14    # 14% lost to dust, wires, mismatch, etc. (common default in PVWatts/SAM)

INVERTER_EFFICIENCY = 0.96   # Inverter turns DC into AC and loses ~4% doing it.
INVERTER_SIZE_KW = 5.0       # Inverter AC rating. DC/AC ratio = 5.0/5.0 = 1.0 here.

# ---------------------------------------------------------------------------
# 3. WEATHER — get a "typical year" of hourly sunlight + temperature
# ---------------------------------------------------------------------------
# PVGIS (from the EU's Joint Research Centre) gives a "TMY" = Typical Meteorological Year:
# 8760 hours stitched together from the most "normal" months of many real years.
# We save it to a file so we only download once.
DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DATA_DIR.mkdir(exist_ok=True)
cache_file = DATA_DIR / f"tmy_{LATITUDE}_{LONGITUDE}.csv"

if cache_file.exists():
    weather = pd.read_csv(cache_file, index_col=0, parse_dates=True)
else:
    print("Downloading typical-year weather from PVGIS (one time only)...")
    result = pvlib.iotools.get_pvgis_tmy(LATITUDE, LONGITUDE)
    weather = result[0]
    weather.to_csv(cache_file)

# The columns you care about:
#   ghi = Global Horizontal Irradiance  — all sunlight hitting flat ground (W/m²)
#   dni = Direct Normal Irradiance      — the direct "beam" from the sun disc (W/m²)
#   dhi = Diffuse Horizontal Irradiance — scattered light from the whole sky/clouds (W/m²)
#   temp_air   = air temperature (°C)
#   wind_speed = wind (m/s) — wind cools the panels a little

# ---------------------------------------------------------------------------
# 4. WHERE IS THE SUN each hour?
# ---------------------------------------------------------------------------
# Each weather row is sunlight averaged over an HOUR, labelled with the hour's START
# ("07:00" means 07:00–08:00). So we ask for the sun position at the MIDDLE of the hour (07:30).
solar_position = pvlib.solarposition.get_solarposition(
    weather.index + pd.Timedelta(minutes=30), LATITUDE, LONGITUDE
)
solar_position.index = weather.index

# ---------------------------------------------------------------------------
# 5. SUNLIGHT ON THE TILTED PANEL ("POA" = plane of array)
# ---------------------------------------------------------------------------
# Weather data measures sunlight on FLAT ground. Our panel is tilted towards the sun,
# so it catches a different amount. This step converts flat -> tilted.
poa = pvlib.irradiance.get_total_irradiance(
    surface_tilt=TILT_DEG,
    surface_azimuth=AZIMUTH_DEG,
    solar_zenith=solar_position["apparent_zenith"],
    solar_azimuth=solar_position["azimuth"],
    dni=weather["dni"],
    ghi=weather["ghi"],
    dhi=weather["dhi"],
)
poa_irradiance = poa["poa_global"]   # W/m² hitting the panel, each hour

# ---------------------------------------------------------------------------
# 6. HOW HOT ARE THE PANELS?
# ---------------------------------------------------------------------------
# Panels in the sun get much hotter than the air (often 20–30 °C hotter in Dhaka!).
cell_temp = pvlib.temperature.faiman(poa_irradiance, weather["temp_air"], weather["wind_speed"])

# ---------------------------------------------------------------------------
# 7. DC POWER FROM THE PANELS
# ---------------------------------------------------------------------------
# Formula (the same one in your proposal document):
#   P_dc = P_rated × (sunlight / 1000) × [1 + γ × (T_cell − 25)]
dc_power_w = pvlib.pvsystem.pvwatts_dc(
    effective_irradiance=poa_irradiance,
    temp_cell=cell_temp,
    pdc0=SYSTEM_SIZE_KWP * 1000,   # rated power in watts
    gamma_pdc=TEMP_COEFF,
)
dc_power_w = dc_power_w * (1 - SYSTEM_LOSSES)

# ---------------------------------------------------------------------------
# 8. AC POWER FROM THE INVERTER
# ---------------------------------------------------------------------------
# The inverter converts DC -> AC and can never output more than its rating ("clipping").
ac_power_w = pvlib.inverter.pvwatts(
    pdc=dc_power_w,
    pdc0=INVERTER_SIZE_KW * 1000 / INVERTER_EFFICIENCY,
    eta_inv_nom=INVERTER_EFFICIENCY,
).clip(lower=0)

# ---------------------------------------------------------------------------
# 9. ADD IT UP
# ---------------------------------------------------------------------------
# Each value is watts for one hour -> watt-hours. Divide by 1000 -> kWh.
annual_kwh = ac_power_w.sum() / 1000
specific_yield = annual_kwh / SYSTEM_SIZE_KWP          # kWh per kWp per year
capacity_factor = annual_kwh / (SYSTEM_SIZE_KWP * 8760) # fraction of "running at full power all year"
avg_daily_sun = weather["ghi"].sum() / 1000 / 365       # kWh/m²/day (Roddur's site shows 4.51)

monthly_kwh = (ac_power_w / 1000).groupby(ac_power_w.index.month).sum()
month_names = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

print(f"\n=== {SYSTEM_SIZE_KWP} kWp solar system in {SITE_NAME} ===\n")
print(f"Average sunlight on flat ground : {avg_daily_sun:.2f} kWh/m²/day")
print(f"Hottest panel temperature       : {cell_temp.max():.0f} °C (air max {weather['temp_air'].max():.0f} °C)")
print(f"Annual AC energy                : {annual_kwh:,.0f} kWh/year")
print(f"Specific yield                  : {specific_yield:,.0f} kWh/kWp/year")
print(f"Capacity factor                 : {capacity_factor:.1%}")
print(f"Average per month               : {annual_kwh / 12:,.0f} kWh")
print("\nMonth by month (kWh):")
for m, kwh in monthly_kwh.items():
    bar = "#" * int(kwh / 20)
    print(f"  {month_names[m - 1]}  {kwh:6.0f}  {bar}")
print("\nNotice: the monsoon months (Jun–Sep) are LOWER — clouds block the sun.")
