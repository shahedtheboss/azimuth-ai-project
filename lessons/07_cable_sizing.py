"""
LESSON 7 — Cable sizing: how thick must the wires be?

Run it:
    .venv/bin/python lessons/07_cable_sizing.py

Two rules for every cable:
  1. It must not OVERHEAT: its current rating ("ampacity") must exceed the design current.
     For solar DC we use 1.25 × the panel's short-circuit current (a standard safety margin).
  2. It must not WASTE too much energy: voltage drop (lost volts) under a target, here 1 % DC and 1.5 % AC.

Why wires lose energy: every wire has resistance R = ρ × length / area. Current through it turns into heat:
    loss = I² × R          voltage drop = I × R
Thicker wire (bigger area A) -> smaller R -> less loss, but costs more copper. Classic engineering trade-off.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from solar_designer import project as P
from solar_designer.electrical import (AC_4CORE_CU_AMPACITY_A, PV_CABLE_AMPACITY_A, ac3_current,
                                       ac3_voltage_drop_pct, dc_loop_resistance, dc_voltage_drop_pct, pick_cable,
                                       resistivity)
from solar_designer.finance import PRICES

PANEL, INV = P.PANEL, P.INVERTER
lay = P.layout()
N_STR = 19                                   # panels per string (Lesson 6)
V_STRING = PANEL.vmp_v * N_STR               # normal working voltage of one string
I_STRING = PANEL.imp_a                       # normal working current of one string
I_DESIGN = 1.25 * PANEL.isc_a                # safety design current
ENERGY_VALUE = 12                            # ৳/kWh, same placeholder as Lesson 5

print(f"\nCopper resistivity at 70 °C: {resistivity(70):.4f} Ω·mm²/m (at 20 °C: 0.0175)")
print(f"One string: {N_STR} panels, {V_STRING:.0f} V, {I_STRING:.2f} A working, design current {I_DESIGN:.1f} A")

# ---------------------------------------------------------------------------
# PART A — DC string cables (13 strings, different lengths)
# ---------------------------------------------------------------------------
runs = P.string_cable_runs(lay)
print(f"\nPART A — DC cable for each string (inverter mid-way along the north wall)")
print(" string  one-way m   drop @4mm²  drop @6mm²   chosen")
plan = []
for i, L in enumerate(runs, 1):
    area = pick_cable(I_DESIGN, PV_CABLE_AMPACITY_A,
                      lambda a: dc_voltage_drop_pct(I_STRING, L, a, V_STRING), P.MAX_DC_DROP_PCT)
    plan.append((L, area))
    print(f"   {i:2d}     {L:5.1f}       {dc_voltage_drop_pct(I_STRING, L, 4, V_STRING):4.2f} %     "
          f"{dc_voltage_drop_pct(I_STRING, L, 6, V_STRING):4.2f} %      {area} mm²")

# ---------------------------------------------------------------------------
# PART B — What does the cable cost vs what does it save? (hourly, over a whole year)
# ---------------------------------------------------------------------------
dc_kw = P.dc_kw(lay.panel_count)                     # array DC power every hour
i_hourly = dc_kw * 1000 / len(runs) / V_STRING       # current in each string every hour (approx.: fixed voltage)


def yearly_loss_kwh(areas):
    r_total = sum(dc_loop_resistance(L, a) for (L, _), a in zip(plan, areas))
    return float((i_hourly ** 2 * r_total).sum() / 1000)


all4 = [4] * len(plan)
all6 = [6] * len(plan)
chosen = [a for _, a in plan]
print("\nPART B — Energy lost in DC cables over a year")
for name, areas in (("all 4 mm²", all4), ("chosen mix", chosen), ("all 6 mm²", all6)):
    metres = sum(2 * L for L, _ in plan)
    cost = sum(2 * L * PRICES["dc_cable_per_m"][a] for (L, _), a in zip(plan, areas))
    loss = yearly_loss_kwh(areas)
    print(f"  {name:11s}: cable {metres:5.0f} m, cost ৳{cost:9,.0f}, loss {loss:6.0f} kWh/yr "
          f"({100*loss/dc_kw.sum():.2f} % of DC energy) = ৳{loss*ENERGY_VALUE:6,.0f}/yr")
extra = sum(2 * L * (PRICES["dc_cable_per_m"][6] - PRICES["dc_cable_per_m"][4]) for L, _ in plan)
saved = (yearly_loss_kwh(all4) - yearly_loss_kwh(all6)) * ENERGY_VALUE
print(f"  6 mm² everywhere costs ৳{extra:,.0f} more and saves ৳{saved:,.0f}/yr -> pays back in {extra/saved:.1f} years")

# ---------------------------------------------------------------------------
# PART C — AC cable: inverter -> main LT panel (three-phase 400 V)
# ---------------------------------------------------------------------------
i_ac = ac3_current(INV.rated_ac_kw * 1000, 400, 0.99)
i_ac_design = 1.25 * i_ac
ac_area = pick_cable(i_ac_design, AC_4CORE_CU_AMPACITY_A,
                     lambda a: ac3_voltage_drop_pct(i_ac, P.AC_RUN_M, a, 400, 0.99), P.MAX_AC_DROP_PCT)
print(f"\nPART C — AC cable, {P.AC_RUN_M:.0f} m, {INV.rated_ac_kw:.0f} kW at 400 V three-phase")
print(f"  Current I = P / (√3 × V × pf) = {i_ac:.0f} A; design current ×1.25 = {i_ac_design:.0f} A")
for a in (50, 70, 95):
    print(f"  {a:3d} mm²: rated {AC_4CORE_CU_AMPACITY_A[a]} A, drop {ac3_voltage_drop_pct(i_ac, P.AC_RUN_M, a, 400, 0.99):.2f} %")
print(f"  Chosen: {ac_area} mm² 4-core copper")

print("\n⚠ Current ratings are illustrative and prices are placeholders. Real designs use the cable maker's table\n"
      "  with derating for heat, grouping and installation method (IEC 60364-5-52 / BNBC).")
