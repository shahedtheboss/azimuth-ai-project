"""
LESSON 2 — Which tilt and direction make the most electricity in Dhaka?

Run it (with .venv activated, from the project folder):
    python lessons/02_best_tilt_and_direction.py

What's new compared to Lesson 1:
  * We reuse Lesson 1's calculation from solar_designer/energy.py (no copy-paste).
  * We try MANY designs automatically and compare them. This "try options, keep the best"
    idea is the heart of design optimization — the final product does the same thing
    for inverters, batteries and money.

Words to know:
  TILT     = angle of the panel from flat ground. 0° = lying flat, 90° = standing like a wall.
  AZIMUTH  = compass direction the panel faces. 90° = east, 180° = south, 270° = west.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # lets Python find solar_designer/

import matplotlib
matplotlib.use("Agg")  # save charts to files instead of opening windows
import matplotlib.pyplot as plt
import pandas as pd

from solar_designer.energy import annual_kwh, load_weather, simulate_ac_power

LAT, LON = 23.81, 90.41
SYSTEM_KWP = 5.0

weather = load_weather(LAT, LON)

# ---------------------------------------------------------------------------
# PART A — Try every tilt from 0° to 60°, facing south
# ---------------------------------------------------------------------------
print("\nPART A: facing SOUTH, changing tilt\n")
print(" tilt   kWh/year   vs best")
tilt_results = {}
for tilt in range(0, 61, 5):
    tilt_results[tilt] = annual_kwh(simulate_ac_power(weather, LAT, LON, SYSTEM_KWP, tilt, 180))

best_tilt = max(tilt_results, key=tilt_results.get)
for tilt, kwh in tilt_results.items():
    loss = (kwh / tilt_results[best_tilt] - 1) * 100
    marker = "  <-- BEST" if tilt == best_tilt else ""
    print(f"  {tilt:2d}°   {kwh:7,.0f}    {loss:+5.1f}%{marker}")

# ---------------------------------------------------------------------------
# PART B — Try every direction, at the best tilt
# ---------------------------------------------------------------------------
directions = {90: "East", 135: "South-East", 180: "South", 225: "South-West", 270: "West"}
print(f"\nPART B: tilt {best_tilt}°, changing direction\n")
for az, name in directions.items():
    kwh = annual_kwh(simulate_ac_power(weather, LAT, LON, SYSTEM_KWP, best_tilt, az))
    loss = (kwh / tilt_results[best_tilt] - 1) * 100
    print(f"  {name:11s} ({az:3d}°)  {kwh:7,.0f} kWh   {loss:+5.1f}%")

# ---------------------------------------------------------------------------
# PART C — Full map: every tilt × every direction -> heatmap picture
# ---------------------------------------------------------------------------
print("\nPART C: building the full tilt × direction map (takes a few seconds)...")
tilts = list(range(0, 61, 5))
azimuths = list(range(90, 271, 15))
grid = pd.DataFrame(index=tilts, columns=azimuths, dtype=float)
for tilt in tilts:
    for az in azimuths:
        grid.loc[tilt, az] = annual_kwh(simulate_ac_power(weather, LAT, LON, SYSTEM_KWP, tilt, az))
grid_pct = grid / grid.max().max() * 100  # 100% = best possible

fig, ax = plt.subplots(figsize=(9, 5))
im = ax.imshow(grid_pct.values, origin="lower", aspect="auto", cmap="viridis",
               extent=[azimuths[0], azimuths[-1], tilts[0], tilts[-1]])
contours = ax.contour(azimuths, tilts, grid_pct.values, levels=[80, 90, 95, 98], colors="white", linewidths=0.8)
ax.clabel(contours, fmt="%d%%", fontsize=8)
ax.set_xticks([90, 135, 180, 225, 270], ["East\n90°", "SE\n135°", "South\n180°", "SW\n225°", "West\n270°"])
ax.set_xlabel("Direction the panel faces")
ax.set_ylabel("Tilt (°)")
ax.set_title("Dhaka: yearly energy as % of the best possible design")
fig.colorbar(im, label="% of best")
out = Path(__file__).resolve().parent.parent / "outputs" / "lesson2_tilt_direction_map.png"
out.parent.mkdir(exist_ok=True)
fig.savefig(out, dpi=120, bbox_inches="tight")
print(f"Saved chart: {out}")

# ---------------------------------------------------------------------------
# PART D — WHY: compare monsoon vs winter for flat vs steep panels
# ---------------------------------------------------------------------------
print("\nPART D: why isn't steeper always better? Look at the seasons:\n")
print("            Dec-Jan (winter)   Jun-Jul (monsoon)")
for tilt in (0, best_tilt, 45):
    hourly = simulate_ac_power(weather, LAT, LON, SYSTEM_KWP, tilt, 180) / 1000
    by_month = hourly.groupby(hourly.index.month).sum()
    print(f"  tilt {tilt:2d}°     {by_month[[12, 1]].sum():6,.0f} kWh         {by_month[[6, 7]].sum():6,.0f} kWh")
