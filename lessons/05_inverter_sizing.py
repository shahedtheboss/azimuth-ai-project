"""
LESSON 5 — How big should the inverter be?

Run it:
    .venv/bin/python lessons/05_inverter_sizing.py

The system from Lesson 4: 247 panels × 550 W = 135.85 kWp, 10° tilt, facing south, Dhaka factory roof.

Words to know:
  INVERTER       Turns the panels' DC electricity into AC for the building. It has a maximum AC output (kW).
  DC/AC RATIO    Panel size ÷ inverter size. 135.85 kWp panels on a 110 kW inverter -> 1.235.
  CLIPPING       When the panels make MORE power than the inverter can handle, the extra is thrown away.
                 On a chart, the power curve looks "clipped" flat at the top.

Why not just buy an inverter as big as the panels (ratio 1.0)?
  Panels almost NEVER reach their rated power in real life (heat, dust, sun not perfectly overhead).
  So a smaller inverter clips only a few hours a year — and costs less. The question is: how much smaller?
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from solar_designer.components import TYPICAL_550W_MONO_PERC as PANEL
from solar_designer.energy import inverter_ac, load_weather, simulate_dc_power

LAT, LON, TILT, AZIMUTH = 23.81, 90.41, 10, 180
ARRAY_KWP = 247 * PANEL.pmax_w / 1000   # 135.85 kWp from Lesson 4

# ⚠ ASSUMPTIONS — rough placeholders until Lesson 13–14 (real tariffs & real prices from companies)
INVERTER_COST_BDT_PER_KW = 8_000   # approximate on-grid string inverter price, ৳ per kW AC
ENERGY_VALUE_BDT_PER_KWH = 12      # approximate industrial electricity price, ৳ per kWh
INVERTER_LIFE_YEARS = 10           # inverters are usually replaced once during a 25-year project

weather = load_weather(LAT, LON)
# DC power from the panels, every hour (the inverter comes next)
dc = simulate_dc_power(weather, LAT, LON, ARRAY_KWP, TILT, AZIMUTH, temp_coeff=PANEL.gamma_pmax)
dc_kw = dc / 1000

print(f"\nArray: {ARRAY_KWP:.2f} kWp ({TILT}° tilt, south)")
print(f"Highest DC power the array ever delivers in the year: {dc_kw.max():.1f} kW "
      f"= {dc_kw.max()/ARRAY_KWP:.0%} of its {ARRAY_KWP:.0f} kWp rating")
print(f"Hours per year above 80% of rating: {(dc_kw > 0.8*ARRAY_KWP).sum()} of 8,760 "
      f"(the panels almost never reach their label!)\n")

# ---------------------------------------------------------------------------
# Try standard inverter sizes (what companies can actually buy / combine)
# ---------------------------------------------------------------------------
sizes_kw = [80, 90, 100, 110, 125, 136, 150]
print(" Inverter  DC/AC   kWh/year   clipped kWh  clipped %  hours clipping  "
      "money lost/yr   inverter cost")
rows = []
for kw in sizes_kw:
    ac = inverter_ac(dc, kw) / 1000                      # real inverter: capped at its rating
    no_cap = inverter_ac(dc, kw, limit=False) / 1000     # same inverter if it had no cap
    kwh = ac.sum()
    clipped = no_cap.sum() - kwh
    hours = (no_cap > kw).sum()
    lost_bdt = clipped * ENERGY_VALUE_BDT_PER_KWH
    cost_bdt = kw * INVERTER_COST_BDT_PER_KW
    rows.append((kw, kwh, clipped, lost_bdt, cost_bdt))
    print(f"  {kw:4d} kW   {ARRAY_KWP/kw:4.2f}   {kwh:8,.0f}    {clipped:8,.0f}     {clipped/no_cap.sum():5.2%}"
          f"      {hours:4d}         ৳{lost_bdt:9,.0f}     ৳{cost_bdt:10,.0f}")

# ---------------------------------------------------------------------------
# Which is best? Total cost over the inverter's life = price + value of clipped energy
# ---------------------------------------------------------------------------
print(f"\nTotal over {INVERTER_LIFE_YEARS} years = inverter price + value of energy thrown away:")
best = min(rows, key=lambda r: r[4] + r[3] * INVERTER_LIFE_YEARS)
for kw, kwh, clipped, lost, cost in rows:
    total = cost + lost * INVERTER_LIFE_YEARS
    mark = "  <-- BEST" if kw == best[0] else ""
    print(f"  {kw:4d} kW (DC/AC {ARRAY_KWP/kw:4.2f}) : ৳{total:11,.0f}{mark}")

# ---------------------------------------------------------------------------
# Chart: the sunniest day, with a 100 kW inverter -> see the clipping
# ---------------------------------------------------------------------------
clip_kw = 100
unlimited = inverter_ac(dc, clip_kw, limit=False) / 1000
sunniest = unlimited.idxmax().date()
day_local = unlimited[unlimited.index.date == sunniest]
day_local.index = day_local.index.tz_convert("Etc/GMT-6").hour + 0.5
day_local = day_local.sort_index()   # UTC day -> local hours wrap around midnight, so re-sort
fig, ax = plt.subplots(figsize=(8, 4.5))
ax.plot(day_local.index, day_local.values, "o-", label="What the panels could deliver (no limit)")
ax.plot(day_local.index, day_local.clip(upper=clip_kw).values, "s-", label=f"What a {clip_kw} kW inverter delivers")
ax.axhline(clip_kw, color="red", ls="--", lw=1)
ax.fill_between(day_local.index, day_local.clip(upper=clip_kw), day_local, where=day_local > clip_kw,
                color="red", alpha=0.3, label="Clipped (thrown away)")
ax.set_xlabel("Hour of day (Dhaka time)")
ax.set_ylabel("AC power (kW)")
ax.set_title(f"Sunniest day of the year ({sunniest:%d %b}): {ARRAY_KWP:.0f} kWp array, {clip_kw} kW inverter")
ax.legend(loc="upper left", fontsize=8)
ax.set_xlim(5, 19)
out = Path(__file__).resolve().parent.parent / "outputs" / "lesson5_clipping_day.png"
fig.savefig(out, dpi=120, bbox_inches="tight")
print(f"\nSaved chart: {out}")
print("\n⚠ Prices above are rough placeholders — real ones come from companies in Lesson 14.")
