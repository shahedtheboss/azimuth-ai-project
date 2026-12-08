"""
LESSON 11 — Battery size for load-shedding backup

Run it:
    .venv/bin/python lessons/11_battery_backup.py

Normal grid-tied inverters switch OFF during a power cut (a safety rule called anti-islanding, so line workers
are not electrocuted). To keep critical loads running you need a battery and a hybrid/battery inverter that
disconnects the critical circuit from the grid and runs it as an "island".

Words:
  CRITICAL LOAD   what must keep running (IT, emergency lights, key machines). Here 20 kW (placeholder).
  AUTONOMY        hours the battery must carry the critical load. Here: 2-hour outages (placeholder).
  DoD             depth of discharge: share of the battery we allow ourselves to use (LiFePO4 ~90 %).
  ROUND-TRIP EFF. energy you get out ÷ energy you put in (~95 %).

Formula:  capacity = critical kW × hours ÷ (DoD × efficiency)
Then we CHECK it with an hour-by-hour simulation over the whole year.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from solar_designer import project as P
from solar_designer.load import LOCAL_TZ
from solar_designer.storage import Battery, autonomy_size_kwh, backup_summary, outage_schedule, simulate_backup

OUTAGE_HOURS = 2
solar, load = P.solar_ac_kw(), P.load_kw()
outage = outage_schedule(solar.index, months=range(4, 10), start_hour=17, hours=OUTAGE_HOURS)

need = autonomy_size_kwh(P.CRITICAL_LOAD_KW, OUTAGE_HOURS)
print(f"\nOutages (⚠ placeholder): {OUTAGE_HOURS} h every evening from 17:00, April–September "
      f"= {outage.sum()} hours/year")
print(f"Formula: {P.CRITICAL_LOAD_KW} kW × {OUTAGE_HOURS} h ÷ (0.90 × 0.95) = {need:.1f} kWh  -> next standard size 50 kWh")

print("\n Battery   usable   critical energy served   outage days fully covered   cycles/yr")
results = {}
for cap in (25, 40, 50, 75):
    b = Battery(cap)
    sim = simulate_backup(solar, load, P.CRITICAL_LOAD_KW, outage, b)
    r = backup_summary(sim, outage, P.CRITICAL_LOAD_KW, solar, b)
    results[cap] = (sim, r)
    print(f"  {cap:3d} kWh   {b.usable_kwh:5.1f}        {r['served_share']:6.1%}                  "
          f"{r['days_fully_covered']:3d} of {r['outage_days']}             {r['full_cycles']:5.0f}")

sim, r = results[50]
print(f"\nChosen: 50 kWh, {Battery(50).power_kw:.0f} kW. Solar during evening outages is small, "
      f"so the battery does almost all the work. Grid recharging: {r['grid_charge_kwh']:,.0f} kWh/yr.")

# Chart: one outage day
day_idx = sim.index[outage.to_numpy()][0]
d = day_idx.tz_convert(LOCAL_TZ).date()
mask = sim.index.tz_convert(LOCAL_TZ).date == d
hours = sim.index[mask].tz_convert(LOCAL_TZ).hour
fig, ax = plt.subplots(figsize=(8.5, 4))
ax.plot(hours, sim["soc"][mask] * 100, "o-", color="#2f6fd6", label="Battery charge (% of usable)")
ax.bar(hours, outage[mask].astype(int) * 100, color="crimson", alpha=0.15, width=1.0, label="Power cut")
ax.plot(hours, solar[mask] / solar.max() * 100, color="#f5a524", label="Solar (% of peak)")
ax.set_xlabel("Hour (Dhaka time)"); ax.set_ylabel("%"); ax.set_ylim(0, 110); ax.set_xticks(range(0, 24, 3))
ax.set_title(f"{d:%d %b}: 50 kWh battery carries {P.CRITICAL_LOAD_KW} kW through the evening power cut")
ax.legend(loc="lower left", fontsize=8)
out = P.OUTPUTS / "lesson11_battery_day.png"
fig.tight_layout(); fig.savefig(out, dpi=110)
print(f"Saved chart: {out}")
print("⚠ Outage pattern, critical load and battery specs are placeholders.")
