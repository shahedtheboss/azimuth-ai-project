"""
LESSON 4 — Real panels on a real roof: how many fit, and which tilt gives the MOST energy per roof?

Run it:
    .venv/bin/python lessons/04_real_panels_and_roof.py

What's new:
  * A real panel datasheet (solar_designer/components.py) instead of an abstract "5 kWp".
  * Roof geometry (solar_designer/layout.py): rows, spacing, shading in winter.
  * A surprise: Lesson 2's "best tilt" is best PER PANEL — but NOT best PER ROOF.

The example: a flat factory roof in Dhaka, 40 m (north–south) × 25 m (east–west) = 1,000 m².
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from solar_designer.components import TYPICAL_550W_MONO_PERC as PANEL
from solar_designer.energy import annual_kwh, load_weather, simulate_ac_power
from solar_designer.layout import fit_panels, winter_sun_angles

LAT, LON = 23.81, 90.41
ROOF_NS_M, ROOF_EW_M = 40.0, 25.0

# ---------------------------------------------------------------------------
# PART A — Read the datasheet
# ---------------------------------------------------------------------------
print(f"\nPART A — The panel: {PANEL.name}\n")
print(f"  Rated power (STC)  : {PANEL.pmax_w} W")
print(f"  Size               : {PANEL.length_m} m × {PANEL.width_m} m = {PANEL.area_m2:.2f} m²")
print(f"  Efficiency         : {PANEL.efficiency:.1%}  (of sunlight turned into electricity, in lab conditions)")
print(f"  Voc / Vmp          : {PANEL.voc_v} V / {PANEL.vmp_v} V   (used in Lesson 6: string sizing)")
print(f"  Isc / Imp          : {PANEL.isc_a} A / {PANEL.imp_a} A")
print(f"  Power temp. coeff. : {PANEL.gamma_pmax*100:.2f} %/°C")

# ---------------------------------------------------------------------------
# PART B — The winter sun decides the row spacing
# ---------------------------------------------------------------------------
elev, _ = winter_sun_angles(LAT, LON)
print(f"\nPART B — Sun on 21 December (shortest day) in Dhaka:")
print(f"  At 9:00 the sun is only {elev.iloc[0]:.0f}° above the horizon; at noon {elev.max():.0f}°.")
print("  Low sun = long shadows -> tilted rows must be spaced apart.\n")

# ---------------------------------------------------------------------------
# PART C — Try different tilts on the same roof
# ---------------------------------------------------------------------------
weather = load_weather(LAT, LON)
print(f"PART C — Fitting panels on a {ROOF_NS_M:.0f} m × {ROOF_EW_M:.0f} m roof "
      f"({ROOF_NS_M*ROOF_EW_M:,.0f} m²), 1 m edge setback\n")
print(" tilt  rows×per-row  panels   kWp    row pitch  kWh/kWp   kWh/year (whole roof)")
results = []
for tilt in (0, 5, 10, 15, 20, 25, 30):
    lay = fit_panels(ROOF_NS_M, ROOF_EW_M, PANEL, tilt, LAT, LON)
    kwp = lay.panel_count * PANEL.pmax_w / 1000
    # Simulate 1 kWp, then scale — energy grows in proportion to size
    per_kwp = annual_kwh(simulate_ac_power(weather, LAT, LON, 1.0, tilt, 180, temp_coeff=PANEL.gamma_pmax))
    total = per_kwp * kwp
    results.append((tilt, lay, kwp, per_kwp, total))
    print(f"  {tilt:2d}°   {lay.rows:3d} × {lay.panels_per_row:2d}     {lay.panel_count:4d}  {kwp:6.1f}    "
          f"{lay.pitch_m:5.2f} m    {per_kwp:6,.0f}    {total:9,.0f}")

best_panel = max(results, key=lambda r: r[3])
best_roof = max(results, key=lambda r: r[4])
print(f"\n  Best energy PER PANEL : {best_panel[0]}° tilt ({best_panel[3]:,.0f} kWh/kWp)")
print(f"  Best energy PER ROOF  : {best_roof[0]}° tilt ({best_roof[4]:,.0f} kWh/year from {best_roof[2]:.0f} kWp)")

# ---------------------------------------------------------------------------
# PART D — Why? And what a company would actually choose
# ---------------------------------------------------------------------------
print("""
PART D — What this means:
  * Steeper panels each make a bit MORE energy, but need BIG gaps between rows (winter shadows),
    so FEWER panels fit. On a limited roof, more panels usually wins.
  * Flat (0°) panels fit the most, but dust and rain-water sit on them -> dirt losses rise a lot.
    That is why real installers in Bangladesh usually choose ~5–15° on factory roofs.
  * The final choice also depends on MONEY (Lesson 14): more panels = more cost.
    Best for the customer = best profit, not just most kWh.
""")
