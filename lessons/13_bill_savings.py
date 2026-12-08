"""
LESSON 13 — Electricity bill with and without solar (time-of-use tariff + net metering)

Run it:
    .venv/bin/python lessons/13_bill_savings.py

Industrial customers in Bangladesh pay a TIME-OF-USE tariff: electricity costs more in the evening PEAK.
Solar produces in the day (off-peak), so each solar kWh replaces an off-peak kWh.

Net metering: each month, exported kWh are subtracted from imported kWh. Extra export carries to next month.

⚠ Tariff numbers are HIGH-VOLTAGE industrial rates as reported in the press (June 2026 revision). Another
outlet reported slightly different figures, the peak window 17:00–23:00 is an assumption, and our example
factory may be in another category. Demand charges and VAT are not included (solar does not change the
sanctioned-load demand charge).
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from solar_designer import project as P
from solar_designer.finance import TouTariff, annual_bill, is_peak
from solar_designer.load import energy_balance

tariff = TouTariff()
solar, load = P.solar_ac_kw(), P.load_kw()
bal = energy_balance(solar, load)
zero = load * 0

before, _ = annual_bill(load, zero, tariff)
after, monthly = annual_bill(bal["import"], bal["export"], tariff)
saving = before - after
peak = is_peak(load.index, tariff)

print(f"\nTariff (⚠ reported, not official): peak ৳{tariff.peak_rate}/kWh ({tariff.peak_start}:00–{tariff.peak_end}:00), "
      f"off-peak ৳{tariff.offpeak_rate}/kWh")
print(f"Factory uses {load[peak].sum()/load.sum():.0%} of its electricity in the peak window; "
      f"solar makes {solar[peak].sum()/solar.sum():.1%} of its energy there.\n")
print(f"  Energy bill WITHOUT solar: ৳{before:12,.0f} per year")
print(f"  Energy bill WITH solar:    ৳{after:12,.0f} per year")
print(f"  SAVING:                    ৳{saving:12,.0f} per year ({saving/before:.1%})")
print(f"  = ৳{saving/solar.sum():.2f} per solar kWh (≈ the off-peak rate, because solar replaces off-peak energy)")
print(f"\n  Net metering: {monthly.export_kwh.sum():,.0f} kWh exported, all offset against imports "
      f"(credit ৳{monthly.nem_credit.sum():,.0f})")
