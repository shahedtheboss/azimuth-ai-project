"""
Money: electricity bills with net metering (Lesson 13), bill of quantities and cash flows (Lesson 14).

⚠ EVERY price and tariff here is a PLACEHOLDER. Replace with the BERC tariff order for the customer's exact
category and real supplier quotes before showing results to a customer.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd

LOCAL_TZ = "Etc/GMT-6"


@dataclass
class TouTariff:
    """Time-of-use energy tariff (৳/kWh).
    ⚠ Defaults = HIGH-VOLTAGE industrial rates as REPORTED in the press for the June 2026 revision
    (peak 15.93, off-peak 11.47). Another outlet reported slightly different numbers, our example factory may be in
    a different category (e.g. medium voltage), and the 17:00–23:00 peak window is an assumption."""
    peak_rate: float = 15.93
    offpeak_rate: float = 11.47
    peak_start: int = 17
    peak_end: int = 23
    # Net metering: exported kWh offset imported kWh in the same month. Credit valued at the off-peak rate here
    # (conservative); leftover export is carried forward and any year-end surplus is paid at settle_rate.
    settle_rate: float = 0.0


def is_peak(index_utc, tariff):
    h = index_utc.tz_convert(LOCAL_TZ).hour
    return (h >= tariff.peak_start) & (h < tariff.peak_end)


def energy_cost(import_kw, tariff):
    peak = is_peak(import_kw.index, tariff)
    return float((import_kw[peak] * tariff.peak_rate).sum() + (import_kw[~peak] * tariff.offpeak_rate).sum())


def annual_bill(import_kw, export_kw, tariff):
    """Energy charges for a year with monthly net metering. Returns (total ৳, monthly DataFrame)."""
    month = import_kw.index.tz_convert(LOCAL_TZ).month
    rows, carry = [], 0.0
    for m in range(1, 13):
        imp, exp = import_kw[month == m], export_kw[month == m]
        cost = energy_cost(imp, tariff)
        available = exp.sum() + carry
        offset = min(available, imp.sum())
        carry = available - offset
        credit = offset * tariff.offpeak_rate
        rows.append({"month": m, "import_kwh": imp.sum(), "export_kwh": exp.sum(), "energy_cost": cost,
                     "nem_credit": credit, "bill": cost - credit})
    df = pd.DataFrame(rows).set_index("month")
    return float(df["bill"].sum() - carry * tariff.settle_rate), df


# --- Bill of quantities ----------------------------------------------------------------------------------
# ⚠ PLACEHOLDER unit prices in ৳ (taka). Get real quotes from suppliers / the EPC before using.
PRICES = {
    "panel_per_w": 25.0,             # ৳ per watt of panel
    "inverter_per_kw": 8_000.0,      # grid-tied string inverter (same as Lesson 5)
    "mounting_per_panel": 3_000.0,   # galvanised/aluminium structure + ballast/anchors
    "dc_cable_per_m": {4: 150.0, 6: 200.0, 10: 320.0},
    "ac_cable_per_m": {50: 1_100.0, 70: 1_500.0, 95: 2_000.0, 120: 2_500.0},
    "dc_protection_per_string": 6_000.0,   # fuses/isolator/SPD share per string
    "ac_protection": 120_000.0,            # ACDB, breaker, SPD, energy meter interface
    "earthing_lightning": 150_000.0,
    "monitoring": 40_000.0,
    "installation_per_kwp": 4_000.0,
    "design_permits_nem": 150_000.0,       # design, SREDA/utility net-metering paperwork
    "battery_per_kwh": 30_000.0,           # LiFePO4 pack
    "battery_inverter_per_kw": 12_000.0,   # hybrid / battery inverter for backup
}


def build_boq(n_panels, panel_w, inverter_kw, n_strings, dc_cable_m, dc_area, ac_cable_m, ac_area,
              battery_kwh=0.0, battery_kw=0.0, prices=PRICES):
    kwp = n_panels * panel_w / 1000
    rows = [
        ("Solar panels", n_panels, "pcs", panel_w * prices["panel_per_w"]),
        ("String inverter", inverter_kw, "kW", prices["inverter_per_kw"]),
        ("Mounting structure", n_panels, "pcs", prices["mounting_per_panel"]),
        (f"DC solar cable {dc_area} mm²", round(dc_cable_m), "m", prices["dc_cable_per_m"][dc_area]),
        (f"AC cable 4-core {ac_area} mm²", round(ac_cable_m), "m", prices["ac_cable_per_m"][ac_area]),
        ("DC protection (per string)", n_strings, "strings", prices["dc_protection_per_string"]),
        ("AC protection & metering", 1, "lot", prices["ac_protection"]),
        ("Earthing & lightning protection", 1, "lot", prices["earthing_lightning"]),
        ("Monitoring system", 1, "lot", prices["monitoring"]),
        ("Installation labour", round(kwp, 2), "kWp", prices["installation_per_kwp"]),
        ("Design, permits, net-metering application", 1, "lot", prices["design_permits_nem"]),
    ]
    if battery_kwh:
        rows += [("Battery (LiFePO4)", battery_kwh, "kWh", prices["battery_per_kwh"]),
                 ("Battery / hybrid inverter", battery_kw, "kW", prices["battery_inverter_per_kw"])]
    df = pd.DataFrame(rows, columns=["item", "qty", "unit", "unit_price"])
    df["total"] = df["qty"] * df["unit_price"]
    return df


# --- Cash flow and the standard investment numbers -------------------------------------------------------
def project_cashflows(capex, savings_y1, energy_y1_kwh, years=25, degradation=0.005, tariff_escalation=0.03,
                      opex_share=0.01, opex_escalation=0.05, replacements=None):
    """
    Year 0: -CAPEX. Years 1..N: savings shrink with panel degradation and grow with tariff rises;
    O&M (cleaning, inspection) costs opex_share × CAPEX in year 1 and rises each year.
    replacements: {year: cost}, e.g. {12: inverter price} — inverters usually last 10–15 years.
    ⚠ All rates are placeholders.
    """
    replacements = replacements or {}
    rows = [{"year": 0, "energy_kwh": 0.0, "savings": 0.0, "opex": 0.0, "replacement": 0.0, "net": -capex}]
    for y in range(1, years + 1):
        energy = energy_y1_kwh * (1 - degradation) ** (y - 1)
        savings = savings_y1 * (1 - degradation) ** (y - 1) * (1 + tariff_escalation) ** (y - 1)
        opex = capex * opex_share * (1 + opex_escalation) ** (y - 1)
        rep = replacements.get(y, 0.0)
        rows.append({"year": y, "energy_kwh": energy, "savings": savings, "opex": opex, "replacement": rep,
                     "net": savings - opex - rep})
    df = pd.DataFrame(rows).set_index("year")
    df["cumulative"] = df["net"].cumsum()
    return df


def npv(rate, flows):
    return float(sum(f / (1 + rate) ** t for t, f in enumerate(flows)))


def irr(flows, lo=-0.99, hi=1.0, tol=1e-7):
    """Discount rate at which NPV = 0, found by bisection (no extra library needed)."""
    f_lo, f_hi = npv(lo, flows), npv(hi, flows)
    if f_lo * f_hi > 0:
        return float("nan")
    for _ in range(200):
        mid = (lo + hi) / 2
        f_mid = npv(mid, flows)
        if abs(f_mid) < tol:
            break
        if f_lo * f_mid < 0:
            hi, f_hi = mid, f_mid
        else:
            lo, f_lo = mid, f_mid
    return mid


def payback_years(flows, rate=0.0):
    """Years until cumulative (optionally discounted) cash flow turns positive, with linear interpolation."""
    disc = [f / (1 + rate) ** t for t, f in enumerate(flows)]
    cum = np.cumsum(disc)
    for t in range(1, len(cum)):
        if cum[t] >= 0:
            return float(t - 1 + (-cum[t - 1]) / disc[t])
    return float("nan")


def lcoe(capex, cashflows, rate):
    """Levelised cost of energy (৳/kWh) = present value of all costs ÷ present value of all energy."""
    costs = capex + sum((r.opex + r.replacement) / (1 + rate) ** y for y, r in cashflows.iloc[1:].iterrows())
    energy = sum(r.energy_kwh / (1 + rate) ** y for y, r in cashflows.iloc[1:].iterrows())
    return float(costs / energy)
