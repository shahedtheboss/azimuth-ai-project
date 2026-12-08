"""
Electricity USE (the "load") and the hour-by-hour balance with solar. Lessons 9 and 10.

Until we get real meter data (DESCO smart-meter data from the senior), we build a SYNTHETIC factory profile:
a simple shape (shift hours, night base load, one weekly off-day, more cooling in summer) scaled to match
the customer's monthly bills. This is the standard approach when only bills are available.
"""

import numpy as np
import pandas as pd

LOCAL_TZ = "Etc/GMT-6"


def factory_load_kw(index_utc, annual_kwh, shift=(8, 20), base_fraction=0.25, ramp_fraction=0.6,
                    off_day=4, summer_factor=1.15):
    """
    Hourly load in kW for a one-shift-plus factory.
      shift          working hours (local), full load
      base_fraction  night/off-day load as a share of full load (lights, compressors, security, IT)
      ramp_fraction  the hour before the shift and the hour after it
      off_day        one day in every 7 is a holiday (weekly closure)
      summer_factor  April–September uses more (fans, cooling)
    """
    local = index_utc.tz_convert(LOCAL_TZ)
    hour, month = local.hour, local.month
    working = (local.dayofyear % 7) != off_day
    in_shift = (hour >= shift[0]) & (hour < shift[1])
    ramp = (hour == shift[0] - 1) | (hour == shift[1])
    shape = np.where(working & in_shift, 1.0, np.where(working & ramp, ramp_fraction, base_fraction))
    shape = shape * np.where((month >= 4) & (month <= 9), summer_factor, 1.0)
    return pd.Series(shape * annual_kwh / shape.sum(), index=index_utc, name="load_kw")


def scale_to_monthly_bills(load_kw, monthly_kwh):
    """Keep the hourly SHAPE, but make each month's total match the bill (12 numbers, Jan..Dec)."""
    month = load_kw.index.tz_convert(LOCAL_TZ).month
    out = load_kw.copy()
    for m in range(1, 13):
        mask = month == m
        out[mask] = load_kw[mask] * monthly_kwh[m - 1] / load_kw[mask].sum()
    return out


def energy_balance(solar_kw, load_kw):
    """Every hour: solar used on site, solar exported, electricity imported from the grid."""
    df = pd.DataFrame({"solar": solar_kw, "load": load_kw})
    df["self_use"] = np.minimum(df["solar"], df["load"])
    df["export"] = (df["solar"] - df["load"]).clip(lower=0)
    df["import"] = (df["load"] - df["solar"]).clip(lower=0)
    return df


def balance_summary(df):
    t = df[["solar", "load", "self_use", "export", "import"]].sum()
    return {
        **{k: float(v) for k, v in t.items()},
        "self_consumption": float(t["self_use"] / t["solar"]),   # share of solar used on site
        "self_sufficiency": float(t["self_use"] / t["load"]),    # share of the load covered by solar
    }
