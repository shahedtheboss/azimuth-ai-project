"""
LESSON 12 — How much diesel do solar and a battery save during power cuts?

Run it:
    .venv/bin/python lessons/12_diesel_savings.py

Most factories run a diesel generator ("genset") during load-shedding. A genset burns fuel even at light load:
    fuel (litres/hour) = A × rated kW + B × output kW
The A-part is the "idling" cost of just running; the B-part grows with the power delivered.

Three cases during the outage hours:
  A. Genset alone (normal grid-tied solar switches off in a power cut).
  B. Solar keeps running WITH the genset via a fuel-saver controller. The genset must stay at least 30 % loaded
     (running gensets very lightly damages them), so solar can cover at most 70 % of the load.
  C. Case B + the 50 kWh battery from Lesson 11 carrying the critical load.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np

from solar_designer import project as P
from solar_designer.storage import Battery, genset_fuel_l, outage_schedule, simulate_backup

MIN_GENSET_LOADING = 0.30       # ⚠ placeholder — check the genset maker's minimum load
CO2_KG_PER_L = 2.68             # approx. CO₂ from burning one litre of diesel

solar, load = P.solar_ac_kw(), P.load_kw()
outage = outage_schedule(solar.index).to_numpy()
L, S = load.to_numpy()[outage], solar.to_numpy()[outage]
sim = simulate_backup(solar, load, P.CRITICAL_LOAD_KW, outage_schedule(solar.index), Battery(50))
B = sim["delivered"].to_numpy()[outage]

solar_used = np.minimum(S, (1 - MIN_GENSET_LOADING) * L)
cases = {
    "A. Genset only": L,
    "B. Genset + solar": L - solar_used,
    "C. Genset + solar + battery": np.clip(L - solar_used - B, 0, None),
}
print(f"\nOutage hours/year: {outage.sum()} · genset {P.GENSET_KW} kW · diesel ৳{P.DIESEL_BDT_PER_L}/L (placeholder)")
print(f"Factory load during outages: average {L.mean():.0f} kW\n")
base = None
for name, gen in cases.items():
    litres = genset_fuel_l(P.GENSET_KW, gen).sum()
    base = base if base is not None else litres
    print(f"  {name:28s}: {gen.sum():7,.0f} kWh from diesel, {litres:6,.0f} L, ৳{litres*P.DIESEL_BDT_PER_L:9,.0f}, "
          f"{litres*CO2_KG_PER_L/1000:4.1f} t CO₂   (saves {base-litres:5,.0f} L)")

print("\nWhy the saving is small: outages here are in the EVENING (17–19 h) when there is little sun, and the\n"
      "genset's idling fuel (the A-part) is burned as long as it runs. A battery big enough to keep the genset\n"
      "OFF for short outages saves far more — Lesson 15 weighs that against the battery's price.")
print("⚠ Fuel-curve coefficients, diesel price, minimum loading and outage pattern are placeholders.")
