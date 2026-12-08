"""
LESSON 15 — Try many designs, throw out the unsafe ones, rank the rest by money. Then write the report.

Run it:
    .venv/bin/python lessons/15_compare_options.py

This is what makes the tool a DESIGN ENGINE rather than a calculator: it searches.
  Options: tilt (5°, 10°, 15°) × inverter (80–125 kW: cheapest total cost with ≤ 0.1 % clipping, as in Lesson 5) × battery (0, 50, 100 kWh)
  HARD RULES (any fail = option rejected): string voltages/currents (Lesson 6), grid/net-metering caps (Lesson 8)
  RANKING: NPV over 25 years (Lesson 14), including diesel saved by the battery (Lesson 12)
Output: a ranked table and outputs/design_report.md (a first proposal draft).
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np

from solar_designer import project as P
from solar_designer.electrical import (AC_4CORE_CU_AMPACITY_A, PV_CABLE_AMPACITY_A, ac3_current, ac3_voltage_drop_pct,
                                       dc_voltage_drop_pct, design_strings, grid_checks, pick_cable)
from solar_designer.energy import inverter_ac
from solar_designer.finance import (PRICES, TouTariff, annual_bill, build_boq, irr, npv, payback_years,
                                    project_cashflows)
from solar_designer.load import balance_summary, energy_balance
from solar_designer.storage import Battery, backup_summary, genset_fuel_l, outage_schedule, simulate_backup

TARIFF = TouTariff()
load = P.load_kw()
outage = outage_schedule(load.index)
before, _ = annual_bill(load, load * 0, TARIFF)


MAX_CLIP_SHARE = 0.001   # Lesson 5: hourly data hides short spikes, so allow at most 0.1 % simulated clipping


def pick_inverter(dc_kw, sizes=(80, 90, 100, 110, 125)):
    """Cheapest 10-year cost (price + clipped energy) among sizes that clip at most 0.1 % (Lesson 5's margin)."""
    def clipped(kw):
        return (inverter_ac(dc_kw * 1000, kw, limit=False) - inverter_ac(dc_kw * 1000, kw)).sum() / 1000

    def ten_year_cost(kw):
        return kw * PRICES["inverter_per_kw"] + clipped(kw) * 12 * 10
    ok = [kw for kw in sizes if clipped(kw) <= MAX_CLIP_SHARE * inverter_ac(dc_kw * 1000, kw, limit=False).sum() / 1000]
    return min(ok or sizes, key=ten_year_cost)


def fuel_litres(solar, battery_kw_delivered):
    o = outage.to_numpy()
    L, S = load.to_numpy()[o], solar.to_numpy()[o]
    gen = np.clip(L - np.minimum(S, 0.7 * L) - battery_kw_delivered, 0, None)
    return genset_fuel_l(P.GENSET_KW, gen).sum()


rows = []
for tilt in (5, 10, 15):
    lay = P.layout(tilt)
    dc = P.dc_kw(lay.panel_count, tilt)
    inv_kw = pick_inverter(dc)
    inv = P.INVERTER.__class__(**{**P.INVERTER.__dict__, "rated_ac_kw": inv_kw})
    sd = design_strings(P.PANEL, inv, lay.panel_count, P.DESIGN_T_MIN_C, P.HOT_CELL_C)
    solar = inverter_ac(dc * 1000, inv_kw) / 1000
    bal = energy_balance(solar, load)
    checks = grid_checks(inv_kw, P.SANCTIONED_LOAD_KW, P.TRANSFORMER_KVA, bal["export"].max())
    after, _ = annual_bill(bal["import"], bal["export"], TARIFF)
    runs = P.string_cable_runs(lay)
    v_str = P.PANEL.vmp_v * max(sd.panels_per_string, 1)
    dc_area = max(pick_cable(1.25 * P.PANEL.isc_a, PV_CABLE_AMPACITY_A,
                             lambda a, L=L: dc_voltage_drop_pct(P.PANEL.imp_a, L, a, v_str), P.MAX_DC_DROP_PCT) or 10
                  for L in runs)
    i_ac = ac3_current(inv_kw * 1000, 400, 0.99)
    ac_area = pick_cable(1.25 * i_ac, AC_4CORE_CU_AMPACITY_A,
                         lambda a: ac3_voltage_drop_pct(i_ac, P.AC_RUN_M, a, 400, 0.99), P.MAX_AC_DROP_PCT)
    fuel_no_batt = fuel_litres(solar, 0)
    for batt in (0, 50, 100):
        b = Battery(batt) if batt else None
        if b:
            sim = simulate_backup(solar, load, P.CRITICAL_LOAD_KW, outage, b)
            served = backup_summary(sim, outage, P.CRITICAL_LOAD_KW, solar, b)["served_share"]
            diesel_saved = (fuel_no_batt - fuel_litres(solar, sim["delivered"].to_numpy()[outage.to_numpy()])) \
                * P.DIESEL_BDT_PER_L
        else:
            served, diesel_saved = 0.0, 0.0
        boq = build_boq(sd.panels_used, P.PANEL.pmax_w, inv_kw, sd.strings, sum(2 * L for L in runs), dc_area,
                        3 * P.AC_RUN_M, ac_area, battery_kwh=batt, battery_kw=b.power_kw if b else 0)
        capex = boq.total.sum()
        repl = {12: inv_kw * PRICES["inverter_per_kw"]}
        if batt:
            repl[13] = repl.get(13, 0) + 0.7 * batt * PRICES["battery_per_kwh"]   # ⚠ placeholder battery life
        cf = project_cashflows(capex, (before - after) + diesel_saved, solar.sum(), replacements=repl)
        flows = cf["net"].tolist()
        safe = sd.ok and all(ok for _, ok in checks)
        rows.append(dict(tilt=tilt, panels=sd.panels_used, kwp=sd.panels_used * P.PANEL.pmax_w / 1000, inverter=inv_kw,
                         strings=f"{sd.strings}x{sd.panels_per_string}", battery=batt, safe=safe,
                         energy=solar.sum(), capex=capex, saving=(before - after) + diesel_saved,
                         backup=served, npv=npv(P.DISCOUNT_RATE, flows), irr=irr(flows),
                         payback=payback_years(flows), boq=boq, checks=checks, sd=sd,
                         bal=balance_summary(bal)))

rows.sort(key=lambda r: (not r["safe"], -r["npv"]))
print("\n rank tilt panels  kWp   inverter strings  battery  safe   MWh/yr   CAPEX ৳M  saving ৳M/yr  NPV ৳M   IRR   payback  backup")
for i, r in enumerate(rows, 1):
    print(f"  {i:2d}  {r['tilt']:3d}°  {r['panels']:4d}  {r['kwp']:5.1f}  {r['inverter']:4d} kW  {r['strings']:7s} "
          f"{r['battery']:4d} kWh  {'yes' if r['safe'] else 'NO ':3s}  {r['energy']/1000:6.1f}    {r['capex']/1e6:5.2f}"
          f"      {r['saving']/1e6:5.2f}      {r['npv']/1e6:5.2f}  {r['irr']:5.1%}  {r['payback']:5.1f} y   {r['backup']:4.0%}")

best = rows[0]
best_batt = max((r for r in rows if r["battery"] and r["safe"]), key=lambda r: r["npv"])
print(f"\nBest by NPV: {best['tilt']}° tilt, {best['kwp']:.1f} kWp, {best['inverter']} kW inverter, "
      f"{best['strings']} strings, battery {best['battery']} kWh")
print(f"Best WITH backup: {best_batt['battery']} kWh battery costs ৳{(best['npv']-best_batt['npv'])/1e6:.2f}M of NPV "
      f"but keeps {best_batt['backup']:.0%} of critical load running in outages — a business decision, not a physics one.")

# ---------------------------------------------------------------------------
# Design report (first proposal draft)
# ---------------------------------------------------------------------------
b = best
lines = [
    "# Rooftop Solar Design Report — Example Factory, Dhaka",
    "",
    "> ⚠ Prototype output. Weather, physics and layout are computed; **prices, tariffs, bills, outage pattern and",
    "> equipment datasheets are placeholders**. Do not send to a customer until they are replaced.",
    "",
    "## 1. Recommended system",
    "",
    "| Item | Value |", "|---|---|",
    f"| Roof | {P.ROOF_NS_M:.0f} m × {P.ROOF_EW_M:.0f} m flat roof, 1 m setback |",
    f"| Panels | {b['panels']} × {P.PANEL.pmax_w:.0f} W = **{b['kwp']:.1f} kWp**, tilt {b['tilt']}°, facing south |",
    f"| Inverter | {b['inverter']} kW (DC/AC {b['kwp']/b['inverter']:.2f}) |",
    f"| Strings | {b['strings']} (cold Voc {b['sd'].voc_cold_v:.0f} V, hot Vmp {b['sd'].vmp_hot_v:.0f} V) |",
    f"| Battery | {b['battery']} kWh |",
    "",
    "## 2. Energy",
    "",
    f"- Solar production: **{b['energy']:,.0f} kWh/year**",
    f"- Used in the factory: {b['bal']['self_consumption']:.1%} of solar; solar covers **{b['bal']['self_sufficiency']:.1%}** of the factory's electricity",
    "- Engine validated against NREL SAM: −0.0 % yearly, ±1.4 % monthly (5 kWp test case)",
    "",
    "## 3. Safety checks",
    "",
] + [f"- {'✅' if ok else '❌'} {t}" for t, ok in b["checks"]] + [
    f"- {'✅' if b['sd'].ok else '❌'} String voltages and tracker currents within inverter limits",
    "",
    "## 4. Bill of quantities",
    "",
    "| Item | Qty | Unit | Unit price (৳) | Total (৳) |", "|---|---|---|---|---|",
] + [f"| {r['item']} | {r['qty']:,.1f} | {r['unit']} | {r['unit_price']:,.0f} | {r['total']:,.0f} |"
     for _, r in b["boq"].iterrows()] + [
    f"| **Total** | | | | **{b['capex']:,.0f}** |",
    "",
    "## 5. Financials (25 years)",
    "",
    f"- Year-1 saving: ৳{b['saving']:,.0f}",
    f"- Simple payback: **{b['payback']:.1f} years** · NPV @ {P.DISCOUNT_RATE:.0%}: ৳{b['npv']:,.0f} · IRR: {b['irr']:.1%}",
    "",
    "## 6. Options compared",
    "",
    "| Tilt | kWp | Inverter | Battery | NPV (৳M) | Payback (y) | Backup served |", "|---|---|---|---|---|---|---|",
] + [f"| {r['tilt']}° | {r['kwp']:.1f} | {r['inverter']} kW | {r['battery']} kWh | {r['npv']/1e6:.2f} | "
     f"{r['payback']:.1f} | {r['backup']:.0%} |" for r in rows] + [
    "",
    "## 7. Assumptions to replace",
    "",
    "- Panel and inverter: typical datasheets, not a chosen product",
    "- Tariff: reported HV-industrial time-of-use rates (June 2026); peak window 17:00–23:00 assumed",
    "- Net-metering limits: as reported (100 % of sanctioned load; 70 % of transformer for MV consumers)",
    "- Load: synthetic factory shape scaled to placeholder monthly bills",
    "- Outages: 2 h every evening, April–September; diesel price and genset fuel curve generic",
    "- Prices: placeholder unit prices; degradation 0.5 %/yr; tariff rise 3 %/yr; discount rate 10 %",
]
out = P.OUTPUTS / "design_report.md"
out.write_text("\n".join(lines), encoding="utf-8")
print(f"\nSaved report: {out}")
