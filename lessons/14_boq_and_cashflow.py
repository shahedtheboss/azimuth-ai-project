"""
LESSON 14 — Bill of quantities, project cost, and "is it worth it?" (payback, NPV, IRR, LCOE)

Run it:
    .venv/bin/python lessons/14_boq_and_cashflow.py

BoQ (bill of quantities): every item to buy, quantity × unit price. Quantities come from OUR design
(247 panels, 13 strings, cable lengths from Lesson 7), prices are ⚠ PLACEHOLDERS until real quotes arrive.

The investment numbers judges and customers ask for:
  SIMPLE PAYBACK   years until the savings have repaid the cost.
  NPV              all future savings converted to "today's money" minus the cost. > 0 means worth doing.
                   NPV = Σ cash_t / (1 + r)^t    (r = discount rate: what the money could earn elsewhere)
  IRR              the discount rate at which NPV = 0, i.e. the project's own "interest rate".
  LCOE             lifetime cost ÷ lifetime energy (both discounted) = what each solar kWh really costs.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from solar_designer import project as P
from solar_designer.electrical import AC_4CORE_CU_AMPACITY_A, PV_CABLE_AMPACITY_A, ac3_current, ac3_voltage_drop_pct, dc_voltage_drop_pct, pick_cable
from solar_designer.finance import (PRICES, TouTariff, annual_bill, build_boq, irr, lcoe, npv, payback_years,
                                    project_cashflows)
from solar_designer.load import energy_balance

lay = P.layout()
N_STR, STRINGS = 19, 13
runs = P.string_cable_runs(lay)
v_str, i_d = P.PANEL.vmp_v * N_STR, 1.25 * P.PANEL.isc_a
areas = [pick_cable(i_d, PV_CABLE_AMPACITY_A, lambda a, L=L: dc_voltage_drop_pct(P.PANEL.imp_a, L, a, v_str),
                    P.MAX_DC_DROP_PCT) for L in runs]
dc_area = max(areas)                      # buy one size for simplicity
i_ac = ac3_current(P.INVERTER_KW * 1000, 400, 0.99)
ac_area = pick_cable(1.25 * i_ac, AC_4CORE_CU_AMPACITY_A,
                     lambda a: ac3_voltage_drop_pct(i_ac, P.AC_RUN_M, a, 400, 0.99), P.MAX_AC_DROP_PCT)

boq = build_boq(lay.panel_count, P.PANEL.pmax_w, P.INVERTER_KW, STRINGS, sum(2 * L for L in runs), dc_area,
                3 * P.AC_RUN_M, ac_area)          # 3 × run: rough allowance incl. routing and spare
capex = boq.total.sum()
kwp = lay.panel_count * P.PANEL.pmax_w / 1000
print("\nBILL OF QUANTITIES (⚠ placeholder prices)")
for _, r in boq.iterrows():
    print(f"  {r['item']:44s} {r['qty']:>8,.1f} {r['unit']:7s} × ৳{r['unit_price']:>9,.0f} = ৳{r['total']:>11,.0f}")
print(f"  {'TOTAL CAPEX':44s} {'':>27s} ৳{capex:>11,.0f}   (৳{capex/kwp/1000:.1f} per Wp)")

solar, load = P.solar_ac_kw(), P.load_kw()
bal = energy_balance(solar, load)
before, _ = annual_bill(load, load * 0, TouTariff())
after, _ = annual_bill(bal["import"], bal["export"], TouTariff())
saving = before - after

cf = project_cashflows(capex, saving, solar.sum(), years=25,
                       replacements={12: P.INVERTER_KW * PRICES["inverter_per_kw"]})
flows = cf["net"].tolist()
print(f"\nCASH FLOW (25 years; ⚠ placeholders: 0.5 %/yr panel degradation, 3 %/yr tariff rise, O&M 1 % of CAPEX\n"
      f"rising 5 %/yr, inverter replaced in year 12, discount rate {P.DISCOUNT_RATE:.0%})")
print(f"  Year-1 saving ৳{saving:,.0f}")
print(f"  Simple payback      {payback_years(flows):5.1f} years")
print(f"  Discounted payback  {payback_years(flows, P.DISCOUNT_RATE):5.1f} years")
print(f"  NPV @ {P.DISCOUNT_RATE:.0%}          ৳{npv(P.DISCOUNT_RATE, flows):,.0f}")
print(f"  IRR                 {irr(flows):.1%}")
print(f"  LCOE                ৳{lcoe(capex, cf, P.DISCOUNT_RATE):.2f} per kWh "
      f"(vs grid off-peak ৳{TouTariff().offpeak_rate} -> solar is cheaper)")

fig, ax = plt.subplots(figsize=(9, 4))
ax.bar(cf.index, cf["net"] / 1e6, color=["crimson"] + ["#2f6fd6"] * 25, label="Cash flow that year")
ax.plot(cf.index, cf["cumulative"] / 1e6, "o-", color="#f5a524", label="Cumulative")
ax.axhline(0, color="black", lw=0.8)
ax.set_xlabel("Year"); ax.set_ylabel("Million ৳".replace("৳", "BDT"))
ax.set_title(f"Cash flow: pays back in {payback_years(flows):.1f} years (placeholder prices)")
ax.legend(loc="upper left", fontsize=8)
out = P.OUTPUTS / "lesson14_cashflow.png"
fig.tight_layout(); fig.savefig(out, dpi=110)
print(f"\nSaved chart: {out}")
