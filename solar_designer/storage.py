"""
Battery backup for load-shedding (Lesson 11) and diesel generators (Lesson 12).
"""

import math
from dataclasses import dataclass

import numpy as np
import pandas as pd

LOCAL_TZ = "Etc/GMT-6"


@dataclass
class Battery:
    capacity_kwh: float
    dod: float = 0.90              # LiFePO4: use up to ~90 % (placeholder — check the datasheet)
    round_trip_eff: float = 0.95   # energy out ÷ energy in over a full cycle (placeholder)
    c_rate: float = 0.5            # max power = 0.5 × capacity (placeholder)

    @property
    def usable_kwh(self):
        return self.capacity_kwh * self.dod

    @property
    def power_kw(self):
        return self.capacity_kwh * self.c_rate

    @property
    def one_way_eff(self):
        return math.sqrt(self.round_trip_eff)


def autonomy_size_kwh(critical_kw, hours, dod=0.90, round_trip_eff=0.95):
    """Textbook sizing: capacity = critical load × hours ÷ (DoD × efficiency)."""
    return critical_kw * hours / (dod * round_trip_eff)


def outage_schedule(index_utc, months=range(4, 10), start_hour=17, hours=2):
    """⚠ PLACEHOLDER load-shedding pattern: every day in the given months, from start_hour, for `hours`.
    Replace with the utility's real outage log for the feeder (DESCO data, or the factory's genset log)."""
    local = index_utc.tz_convert(LOCAL_TZ)
    on = local.month.isin(list(months)) & (local.hour >= start_hour) & (local.hour < start_hour + hours)
    return pd.Series(on, index=index_utc, name="outage")


def simulate_backup(solar_kw, load_kw, critical_kw, outage, battery, charge_from_grid=True):
    """
    Hour-by-hour state of charge with a BACKUP-PRIORITY strategy (battery kept full, used only in outages).
    During an outage a hybrid inverter islands the critical circuit: solar feeds it first, the battery covers
    the rest, anything left is unserved (in Lesson 12 the diesel generator covers it).
    """
    s, ld, out = solar_kw.to_numpy(), load_kw.to_numpy(), outage.to_numpy()
    n = len(s)
    soc = np.zeros(n)
    delivered = np.zeros(n)
    unserved = np.zeros(n)
    grid_charge = np.zeros(n)
    level = battery.usable_kwh          # start full
    eff = battery.one_way_eff
    for t in range(n):
        if out[t]:
            need = critical_kw - s[t]
            if need > 0:
                d = min(need, battery.power_kw, level * eff)
                level -= d / eff
                delivered[t] = d
                unserved[t] = need - d
            else:
                c = min(-need, battery.power_kw, (battery.usable_kwh - level) / eff)
                level += c * eff
        else:
            room = (battery.usable_kwh - level) / eff
            c_solar = min(max(s[t] - ld[t], 0.0), battery.power_kw, room)
            c_grid = min(battery.power_kw - c_solar, room - c_solar) if charge_from_grid else 0.0
            level += (c_solar + max(c_grid, 0.0)) * eff
            grid_charge[t] = max(c_grid, 0.0)
        soc[t] = level / battery.usable_kwh if battery.usable_kwh else 0.0
    return pd.DataFrame({"soc": soc, "delivered": delivered, "unserved": unserved,
                         "grid_charge": grid_charge}, index=solar_kw.index)


def backup_summary(sim, outage, critical_kw, solar_kw, battery):
    need = (critical_kw - solar_kw[outage]).clip(lower=0).sum()
    days = sim.index.tz_convert(LOCAL_TZ).date
    out_days = pd.Series(outage.to_numpy(), index=days).groupby(level=0).any()
    bad_days = pd.Series(sim["unserved"].to_numpy() > 1e-6, index=days).groupby(level=0).any()
    covered = int((out_days & ~bad_days).sum())
    usable = battery.usable_kwh
    return {
        "outage_hours": int(outage.sum()),
        "outage_days": int(out_days.sum()),
        "critical_need_kwh": float(need),
        "unserved_kwh": float(sim["unserved"].sum()),
        "served_share": float(1 - sim["unserved"].sum() / need) if need else 1.0,
        "days_fully_covered": covered,
        "full_cycles": float(sim["delivered"].sum() / usable) if usable else 0.0,
        "grid_charge_kwh": float(sim["grid_charge"].sum()),
    }


# --- Diesel generator (Lesson 12) ------------------------------------------------------------------------
# Fuel use (litres/hour) = A × rated kW + B × output kW. A and B below are commonly quoted generic defaults
# (⚠ unverified — use the generator maker's fuel-consumption table for a real project).
FUEL_A_L_PER_KWH_RATED = 0.08145
FUEL_B_L_PER_KWH_OUT = 0.246


def genset_fuel_l(rated_kw, output_kw):
    output_kw = np.asarray(output_kw, dtype=float)
    return np.where(output_kw > 0, FUEL_A_L_PER_KWH_RATED * rated_kw + FUEL_B_L_PER_KWH_OUT * output_kw, 0.0)
