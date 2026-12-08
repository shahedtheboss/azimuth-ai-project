"""
LESSON 3 — Do our numbers agree with NREL SAM?

Run it (with .venv activated, from the project folder):
    python lessons/03_validate_against_sam.py

Why this matters:
    Anyone can write a program that prints a number. Judges and companies only trust it
    if it AGREES with software they already trust. SAM (System Advisor Model) is free,
    made by NREL (the US national renewable energy lab), and used worldwide.

    PySAM = SAM's real calculation engine, callable from Python. Same engine as the SAM
    desktop app — so this is a genuine comparison, not a copy of our own code.

The rule of a fair test:
    SAME weather, SAME system, SAME assumptions -> only the MODELS differ.
    Then any difference tells us how good our model is.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd
import PySAM.Pvwattsv8 as pvwatts

from solar_designer.energy import annual_kwh, load_weather, simulate_ac_power

LAT, LON, ELEVATION = 23.81, 90.41, 18
SYSTEM_KWP, TILT, AZIMUTH = 5.0, 23, 180
LOSSES_PCT, INVERTER_EFF_PCT, ALBEDO = 14, 96, 0.25

weather = load_weather(LAT, LON)

# ---------------------------------------------------------------------------
# 1. OUR MODEL (from Lessons 1–2)
# ---------------------------------------------------------------------------
ours = simulate_ac_power(weather, LAT, LON, SYSTEM_KWP, TILT, AZIMUTH) / 1000  # kW each hour
ours_monthly = ours.groupby(ours.index.month).sum()

# ---------------------------------------------------------------------------
# 2. SAM — give it the SAME weather
# ---------------------------------------------------------------------------
# SAM wants time in LOCAL time (Bangladesh = UTC+6), sorted Jan 1 00:00 -> Dec 31 23:00.
local = weather.copy()
local.index = local.index.tz_convert("Etc/GMT-6")  # (yes, "GMT-6" means UTC+6 — a famous naming quirk)
local["month"], local["day"], local["hour"] = local.index.month, local.index.day, local.index.hour
local = local.sort_values(["month", "day", "hour"])  # typical year: months come from different years

sam_weather = {
    "lat": LAT, "lon": LON, "tz": 6, "elev": ELEVATION,
    "year": [2001] * len(local),           # any non-leap year; the label doesn't matter
    "month": local["month"].tolist(),
    "day": local["day"].tolist(),
    "hour": local["hour"].tolist(),
    "minute": [30] * len(local),           # middle of the hour — same idea as our E-002 fix
    "gh": local["ghi"].tolist(),           # SAM's short names for the same three sunlight columns
    "dn": local["dni"].tolist(),
    "df": local["dhi"].tolist(),
    "tdry": local["temp_air"].tolist(),
    "wspd": local["wind_speed"].tolist(),
    "albedo": [ALBEDO] * len(local),
}

# ---------------------------------------------------------------------------
# 3. SAM — give it the SAME system
# ---------------------------------------------------------------------------
sam = pvwatts.default("PVWattsNone")
sam.SolarResource.solar_resource_data = sam_weather
sam.SystemDesign.system_capacity = SYSTEM_KWP   # kWp
sam.SystemDesign.dc_ac_ratio = 1.0              # inverter = 5 kW, same as ours
sam.SystemDesign.tilt = TILT
sam.SystemDesign.azimuth = AZIMUTH
sam.SystemDesign.array_type = 0                 # 0 = fixed, open rack (air flows behind panels)
sam.SystemDesign.module_type = 0                # 0 = "standard" panel (temp. coefficient -0.37 %/°C, like ours)
sam.SystemDesign.losses = LOSSES_PCT
sam.SystemDesign.inv_eff = INVERTER_EFF_PCT
sam.execute()

sam_annual = sam.Outputs.ac_annual                 # kWh/year
sam_monthly = pd.Series(sam.Outputs.ac_monthly, index=range(1, 13))

# ---------------------------------------------------------------------------
# 4. COMPARE
# ---------------------------------------------------------------------------
ours_annual = annual_kwh(ours * 1000)
diff_pct = (ours_annual / sam_annual - 1) * 100

months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
print(f"\n=== {SYSTEM_KWP} kWp, {TILT}° tilt, facing south, Dhaka ===\n")
print("Month     Ours (kWh)   SAM (kWh)   Difference")
for m in range(1, 13):
    d = (ours_monthly[m] / sam_monthly[m] - 1) * 100
    print(f"  {months[m-1]}      {ours_monthly[m]:7.0f}     {sam_monthly[m]:7.0f}      {d:+5.1f}%")
print("-" * 46)
print(f"  YEAR    {ours_annual:7,.0f}     {sam_annual:7,.0f}      {diff_pct:+5.1f}%")

verdict = "PASS ✔" if abs(diff_pct) <= 5 else "FAIL ✘ — investigate!"
print(f"\nTarget: within ±5% of SAM  ->  {verdict}")

# ---------------------------------------------------------------------------
# 5. WHERE DOES THE DIFFERENCE COME FROM?
# ---------------------------------------------------------------------------
# SAM's PVWatts uses the "Perez" sky model for diffuse light (we used the simpler "isotropic").
# Let's switch ours to Perez and see if the gap shrinks.
import pvlib
sun = pvlib.solarposition.get_solarposition(weather.index + pd.Timedelta(minutes=30), LAT, LON)
sun.index = weather.index
common = dict(surface_tilt=TILT, surface_azimuth=AZIMUTH, solar_zenith=sun["apparent_zenith"],
              solar_azimuth=sun["azimuth"], dni=weather["dni"], ghi=weather["ghi"],
              dhi=weather["dhi"], albedo=ALBEDO)
iso = pvlib.irradiance.get_total_irradiance(**common, model="isotropic")["poa_global"].sum() / 1000
perez = pvlib.irradiance.get_total_irradiance(
    **common, model="perez",
    dni_extra=pvlib.irradiance.get_extra_radiation(weather.index),
    airmass=pvlib.atmosphere.get_relative_airmass(sun["apparent_zenith"]),
)["poa_global"].sum() / 1000
sam_poa = sum(sam.Outputs.poa) / 1000

print("\nSunlight reaching the tilted panel over a year (kWh/m²):")
print(f"  Ours, isotropic sky : {iso:6,.0f}")
print(f"  Ours, Perez sky     : {perez:6,.0f}")
print(f"  SAM                 : {sam_poa:6,.0f}")
