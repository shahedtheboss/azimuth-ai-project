"""
LESSON 10 — Hour by hour: how much solar is used, exported, and still bought from the grid?

Run it:
    .venv/bin/python lessons/10_energy_balance.py

Every hour has three possibilities:
  self-use = min(solar, load)          solar used directly in the factory (most valuable)
  export   = solar − load, if positive  extra solar pushed into the grid (net metering credit)
  import   = load − solar, if positive  still bought from the utility

Two scores:
  SELF-CONSUMPTION = self-use ÷ solar   "how much of my solar do I use myself?"
  SELF-SUFFICIENCY = self-use ÷ load    "how much of my electricity comes from my roof?"
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from solar_designer import project as P
from solar_designer.load import LOCAL_TZ, balance_summary, energy_balance

bal = energy_balance(P.solar_ac_kw(), P.load_kw())
s = balance_summary(bal)
print(f"\nYear totals (kWh):  solar {s['solar']:,.0f} · load {s['load']:,.0f}")
print(f"  used on site {s['self_use']:,.0f} · exported {s['export']:,.0f} · imported {s['import']:,.0f}")
print(f"  Self-consumption {s['self_consumption']:.1%}  (almost all solar is used inside the factory)")
print(f"  Self-sufficiency {s['self_sufficiency']:.1%}  (solar covers this share of the factory's electricity)")

monthly = bal.groupby(bal.index.tz_convert(LOCAL_TZ).month).sum() / 1000
print("\n Month   load   solar  self-use  export  import   (MWh)")
for m, r in monthly.iterrows():
    print(f"  {m:2d}    {r.load:5.1f}  {r.solar:5.1f}   {r.self_use:5.1f}    {r.export:4.1f}   {r['import']:5.1f}")

fig, ax = plt.subplots(figsize=(9, 4.2))
x = range(1, 13)
ax.bar(x, monthly["import"], label="Bought from grid", color="#9aa7b8")
ax.bar(x, monthly["self_use"], bottom=monthly["import"], label="Solar used on site", color="#f5a524")
ax.bar(x, monthly["export"], bottom=monthly["import"] + monthly["self_use"], label="Solar exported", color="#2f6fd6")
ax.set_xticks(list(x)); ax.set_xticklabels(list("JFMAMJJASOND"))
ax.set_ylabel("MWh"); ax.set_title(f"Where the factory's electricity comes from (solar covers {s['self_sufficiency']:.0%})")
ax.legend(loc="upper left", fontsize=8)
out = P.OUTPUTS / "lesson10_energy_balance.png"
fig.tight_layout(); fig.savefig(out, dpi=110)
print(f"\nSaved chart: {out}")
