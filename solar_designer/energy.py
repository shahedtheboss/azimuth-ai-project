"""
Energy model — the reusable version of Lesson 1.

Lesson 1 did everything in one long script. Here the same steps live inside
functions, so any later lesson (and the final product) can call them:

    from solar_designer.energy import load_weather, simulate_ac_power

    weather = load_weather(23.81, 90.41)
    ac_watts = simulate_ac_power(weather, 23.81, 90.41, system_kwp=5, tilt=23, azimuth=180)
    print(ac_watts.sum() / 1000, "kWh per year")
"""

from pathlib import Path

import pandas as pd
import pvlib

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def load_weather(latitude, longitude):
    """Typical-year hourly weather (8760 rows). Downloads from PVGIS once, then reads the saved file."""
    DATA_DIR.mkdir(exist_ok=True)
    cache_file = DATA_DIR / f"tmy_{latitude}_{longitude}.csv"
    if cache_file.exists():
        return pd.read_csv(cache_file, index_col=0, parse_dates=True)
    print(f"Downloading typical-year weather for ({latitude}, {longitude}) from PVGIS...")
    weather = pvlib.iotools.get_pvgis_tmy(latitude, longitude)[0]
    weather.to_csv(cache_file)
    return weather


def simulate_ac_power(
    weather,
    latitude,
    longitude,
    system_kwp,
    tilt,
    azimuth,
    inverter_kw=None,
    temp_coeff=-0.0037,
    system_losses=0.14,
    inverter_efficiency=0.96,
    albedo=0.25,
):
    """
    Hour-by-hour AC power (watts) for one system. Same 6 steps as Lesson 1:
    sun position -> sunlight on tilted panel -> panel temperature -> DC power -> losses -> inverter.

    inverter_kw: inverter AC rating. If not given, assume it equals the panel size (DC/AC ratio 1.0).
    """
    if inverter_kw is None:
        inverter_kw = system_kwp
    dc = simulate_dc_power(weather, latitude, longitude, system_kwp, tilt, azimuth,
                           temp_coeff, system_losses, albedo)
    return inverter_ac(dc, inverter_kw, inverter_efficiency)


def inverter_ac(dc_watts, inverter_kw, inverter_efficiency=0.96, limit=True):
    """
    PVWatts inverter model (same formula as pvlib.inverter.pvwatts / SAM).

    Efficiency changes with load: poor at very low load, best around 20–100% of rating.
    limit=True : output is capped at the inverter rating (real inverter -> clipping happens).
    limit=False: same efficiency curve, but NO cap -> tells you what you WOULD get without
                 clipping. Clipped energy = (limit=False) − (limit=True). See ERRORS.md E-005.
    """
    pdc0 = inverter_kw * 1000 / inverter_efficiency      # DC input at which the inverter hits its rating
    zeta = (dc_watts / pdc0).clip(lower=1e-6)            # load fraction
    eta = inverter_efficiency / 0.9637 * (-0.0162 * zeta - 0.0059 / zeta + 0.9858)
    ac = (eta * dc_watts).clip(lower=0)
    if limit:
        ac = ac.clip(upper=inverter_kw * 1000)
    return ac


def _effective_irradiance_and_cell_temp(weather, latitude, longitude, tilt, azimuth, albedo):
    """Steps 1-4 of the model (sun -> light on panel -> glass loss -> cell temperature).
    Shared by simulate_dc_power() and simulate_cell_temperature() so both always agree."""
    # Each weather row is sunlight averaged over an HOUR, but labelled with the hour's START
    # (e.g. "07:00" = 07:00–08:00). So we find the sun's position at the MIDDLE of the hour
    # (07:30). Without this, morning sun looks too strong and east-facing panels look too good.
    sun = pvlib.solarposition.get_solarposition(
        weather.index + pd.Timedelta(minutes=30), latitude, longitude
    )
    sun.index = weather.index

    # Sunlight on the tilted panel. "Perez" sky model = the one SAM and PVsyst use: the sky is
    # brighter near the sun and near the horizon (the simpler "isotropic" model assumes the
    # whole sky is equally bright and underestimates by ~3% — see ERRORS.md E-003).
    irr = pvlib.irradiance.get_total_irradiance(
        surface_tilt=tilt,
        surface_azimuth=azimuth,
        solar_zenith=sun["apparent_zenith"],
        solar_azimuth=sun["azimuth"],
        dni=weather["dni"],
        ghi=weather["ghi"],
        dhi=weather["dhi"],
        albedo=albedo,
        model="perez",
        dni_extra=pvlib.irradiance.get_extra_radiation(weather.index),
        airmass=pvlib.atmosphere.get_relative_airmass(sun["apparent_zenith"]),
    )
    # At sunrise/sunset hours the sun can be just below the horizon while the hour still has some sky light;
    # the Perez model then returns NaN ("not a number"). Treat those hours as 0 (ERRORS.md E-013).
    irr = irr.fillna(0)
    poa = irr["poa_global"]

    # Reflection loss ("IAM" = incidence angle modifier): when sunlight hits the glass at a
    # shallow angle, part of it bounces off instead of entering the panel.
    aoi = pvlib.irradiance.aoi(tilt, azimuth, sun["apparent_zenith"], sun["azimuth"])
    iam_direct = pvlib.iam.physical(aoi).fillna(0)
    iam_diffuse = pvlib.iam.marion_diffuse("physical", tilt)
    effective = (
        irr["poa_direct"] * iam_direct
        + irr["poa_sky_diffuse"] * iam_diffuse["sky"]
        + irr["poa_ground_diffuse"] * iam_diffuse["ground"]
    )

    cell_temp = pvlib.temperature.faiman(poa, weather["temp_air"], weather["wind_speed"])
    return effective, cell_temp, poa


def simulate_dc_power(
    weather,
    latitude,
    longitude,
    system_kwp,
    tilt,
    azimuth,
    temp_coeff=-0.0037,
    system_losses=0.14,
    albedo=0.25,
):
    """Hour-by-hour DC power (watts) leaving the panels, after the flat system losses."""
    effective, cell_temp, _ = _effective_irradiance_and_cell_temp(
        weather, latitude, longitude, tilt, azimuth, albedo)
    return pvlib.pvsystem.pvwatts_dc(
        effective_irradiance=effective, temp_cell=cell_temp,
        pdc0=system_kwp * 1000, gamma_pdc=temp_coeff,
    ) * (1 - system_losses)


def simulate_cell_temperature(weather, latitude, longitude, tilt, azimuth, albedo=0.25):
    """Hour-by-hour solar-cell temperature (°C). Needed for string sizing (Lesson 6)."""
    return _effective_irradiance_and_cell_temp(weather, latitude, longitude, tilt, azimuth, albedo)[1]


def annual_kwh(ac_power_watts):
    """Add up hourly watts -> kWh for the year."""
    return ac_power_watts.sum() / 1000


def annual_poa_kwh_m2(weather, latitude, longitude, tilt, azimuth, albedo=0.25):
    """Sunlight reaching the tilted panel over the year (kWh/m²). Used for the performance ratio."""
    return float(_effective_irradiance_and_cell_temp(weather, latitude, longitude, tilt, azimuth, albedo)[2].sum() / 1000)
