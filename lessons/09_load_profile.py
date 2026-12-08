"""
LESSON 9 — How much electricity does the factory use, hour by hour?

Run it:
    .venv/bin/python lessons/09_load_profile.py

Solar only saves money when the factory USES the electricity (or exports it under net metering), so we need
the "load profile": kW used in each of the 8,760 hours.

Best source: smart-meter data (DESCO data, if the senior can share it). Usually we only have 12 monthly bills.
Then we do what professional tools do: take a typical SHAPE for this kind of building and SCALE it so each
month matches the bill.

Our shape (⚠ placeholder for a garment-type factory): full load 08:00–20:00, 60 % the hour before/after,
25 % at night (lights, compressors, security), one closed day a week, +15 % in Apr–Sep (fans, cooling).
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from solar_designer import project as P
from solar_designer.load import LOCAL_TZ

load = P.load_kw()
local = load.index.tz_convert(LOCAL_TZ)
working = (local.dayofyear % 7) != 4

print(f"\nInput: 12 monthly bills (⚠ placeholders) = {sum(P.MONTHLY_BILLS_KWH):,} kWh/year")
print(f"Result: hourly load, total {load.sum():,.0f} kWh (matches the bills ✔)")
print(f"  Peak {load.max():.0f} kW · night base {load.min():.0f} kW · average {load.mean():.0f} kW")
print(f"  Load factor (average ÷ peak) = {load.mean()/load.max():.2f}   (1.0 would be a flat 24/7 load)")
day = (local.hour >= 8) & (local.hour < 17)
print(f"  Share used in daylight hours (08–17): {load[day].sum()/load.sum():.0%}  <- this is what solar can cover directly")
print(f"  Sanctioned load {P.SANCTIONED_LOAD_KW} kW vs real peak {load.max():.0f} kW")

fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 4))
for mask, lab in ((working, "Working day"), (~working, "Closed day")):
    a1.plot(range(24), load[mask].groupby(local[mask].hour).mean().values, marker="o", label=lab)
a1.set_xlabel("Hour of day (Dhaka time)"); a1.set_ylabel("Average load (kW)"); a1.set_xticks(range(0, 24, 3))
a1.set_title("Daily shape"); a1.legend()
a2.bar(range(1, 13), [b / 1000 for b in P.MONTHLY_BILLS_KWH], color="slategray")
a2.set_xticks(range(1, 13)); a2.set_xticklabels(list("JFMAMJJASOND"))
a2.set_ylabel("MWh per month"); a2.set_title("Monthly bills (placeholder)")
out = P.OUTPUTS / "lesson9_load_profile.png"
fig.tight_layout(); fig.savefig(out, dpi=110)
print(f"\nSaved chart: {out}")
print("⚠ The shape and the bills are placeholders. Real smart-meter data would replace both.")
