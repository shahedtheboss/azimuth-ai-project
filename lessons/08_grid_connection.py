"""
LESSON 8 — Can the factory's grid connection take the solar power?

Run it:
    .venv/bin/python lessons/08_grid_connection.py

A factory gets electricity through its own transformer (medium-voltage, e.g. 11 kV -> 400 V) and has a
"sanctioned load": the maximum power the utility agreed to supply. Net-metering rules limit how big a
solar system may be compared with these. And when the factory uses LESS than the panels make (lunch break,
holidays), power flows BACKWARDS through the transformer into the grid; the transformer must handle it.

⚠ The rule values (in solar_designer/electrical.py) are as REPORTED in the press and studies, not read from the
official guideline. Confirm with the current SREDA / Power Division net-metering guideline.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from solar_designer import project as P
from solar_designer.electrical import grid_checks
from solar_designer.load import LOCAL_TZ, energy_balance

solar = P.solar_ac_kw()
load = P.load_kw()                       # how this is built: Lesson 9
bal = energy_balance(solar, load)
worst = bal["export"].idxmax()
local = worst.tz_convert(LOCAL_TZ)

print(f"\nFactory (placeholders): sanctioned load {P.SANCTIONED_LOAD_KW} kW, transformer {P.TRANSFORMER_KVA} kVA")
print(f"Solar: {P.INVERTER.rated_ac_kw:.0f} kW inverter, peak AC output {solar.max():.0f} kW")
print(f"\nWorst moment for back-flow: {local:%d %b %H:%M} local — solar {bal.solar[worst]:.0f} kW, "
      f"factory uses {bal.load[worst]:.0f} kW -> {bal.export[worst]:.0f} kW goes into the grid")
print(f"Hours in the year with any export: {(bal.export > 0).sum()} of 8,760\n")

for text, ok in grid_checks(P.INVERTER.rated_ac_kw, P.SANCTIONED_LOAD_KW, P.TRANSFORMER_KVA, bal.export.max()):
    print(f"  {'PASS' if ok else 'FAIL'}  {text}")

biggest_by_load = P.SANCTIONED_LOAD_KW * 1.00
biggest_by_tx = P.TRANSFORMER_KVA * 0.70
print(f"\nLargest inverter these rules would allow: {min(biggest_by_load, biggest_by_tx):.0f} kW "
      f"(roof space, not the grid, is what limits this factory to ~100 kW)")
print("\n⚠ Rule values are as reported, not checked against the official guideline text.")
