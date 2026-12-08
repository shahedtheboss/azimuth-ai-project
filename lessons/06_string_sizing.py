"""
LESSON 6 — String sizing: how many panels in each chain, and how many chains?

Run it:
    .venv/bin/python lessons/06_string_sizing.py

Words to know:
  STRING         Panels wired in a chain, one after another ("in series"). Their VOLTAGES ADD UP.
  Voc            Open-circuit voltage: what a panel makes with nothing connected. Its HIGHEST voltage.
  Vmp            Voltage at maximum power: the normal working voltage.
  MPPT WINDOW    The voltage range in which the inverter can find the panels' best working point.
  MAX DC VOLTAGE The inverter's absolute limit. Go above it and the inverter can be destroyed.

The key physics: a panel's voltage CHANGES WITH TEMPERATURE.
  Cold panel -> voltage goes UP.     Hot panel -> voltage goes DOWN.
So a string must be:
  * short enough that on the COLDEST, CLEAREST morning its voltage stays under the inverter's limit (SAFETY), and
  * long enough that on the HOTTEST afternoon its voltage stays above the MPPT minimum (ENERGY).

The system: 247 panels (Lesson 4) and a ~100 kW inverter (Lesson 5).
⚠ Panel and inverter numbers are TYPICAL placeholders, not a specific product (see components.py).
"""

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from solar_designer.components import TYPICAL_100KW_STRING_INVERTER as INV
from solar_designer.components import TYPICAL_550W_MONO_PERC as PANEL
from solar_designer.energy import load_weather, simulate_cell_temperature

LAT, LON, TILT, AZIMUTH = 23.81, 90.41, 10, 180
N_PANELS = 247                 # from Lesson 4
ARRAY_KWP = N_PANELS * PANEL.pmax_w / 1000

# ⚠ ASSUMPTIONS to replace with real data
DESIGN_T_MIN_C = 5.0           # coldest air temperature we design for. The typical year's minimum is ~11.7 °C but a
                               # typical year hides extremes — replace with the local record low from the weather service.
HOT_CELL_RULE_C = 70.0         # common design rule-of-thumb for the hottest cell temperature
MAX_DC_AC = 1.5                # placeholder for the inverter's maximum allowed DC/AC ratio — check the datasheet
BETA_VMP = PANEL.beta_voc      # datasheets list Voc's temperature coefficient; Vmp's is similar, so we reuse it (approximation)

weather = load_weather(LAT, LON)
cell_temp = simulate_cell_temperature(weather, LAT, LON, TILT, AZIMUTH)
sunny = weather["ghi"] > 50                       # hours when the panels actually produce
hottest_sim = cell_temp[sunny].max()
T_HOT = max(math.ceil(hottest_sim), HOT_CELL_RULE_C)


def volts(v_at_25, temp_c, beta=BETA_VMP):
    """Panel voltage at another cell temperature: V = V25 × (1 + β × (T − 25))."""
    return v_at_25 * (1 + beta * (temp_c - 25))


# ---------------------------------------------------------------------------
# PART A — The panel's voltages at the temperature extremes
# ---------------------------------------------------------------------------
voc_cold = volts(PANEL.voc_v, DESIGN_T_MIN_C, PANEL.beta_voc)
vmp_hot = volts(PANEL.vmp_v, T_HOT)
vmp_stc = PANEL.vmp_v
vmp_cold = volts(PANEL.vmp_v, DESIGN_T_MIN_C)
v_limit = min(INV.max_dc_v, PANEL.max_system_v)

print(f"\nPANEL: {PANEL.name}   INVERTER: {INV.name}")
print(f"\nPART A — Voltage of ONE panel when the temperature changes (coefficient {PANEL.beta_voc*100:.2f} %/°C)")
print(f"  Coldest design morning ({DESIGN_T_MIN_C:.0f} °C): Voc = {voc_cold:5.1f} V   (label at 25 °C: {PANEL.voc_v} V)")
print(f"  Hottest cell in the typical year: {hottest_sim:.0f} °C; design rule {HOT_CELL_RULE_C:.0f} °C -> we use {T_HOT:.0f} °C")
print(f"  Hottest afternoon ({T_HOT:.0f} °C cell): Vmp = {vmp_hot:5.1f} V   (label at 25 °C: {PANEL.vmp_v} V)")

# ---------------------------------------------------------------------------
# PART B — The two limits on string length
# ---------------------------------------------------------------------------
n_max = math.floor(v_limit / voc_cold)
n_min = math.ceil(INV.mppt_min_v / vmp_hot)
print(f"\nPART B — Limits on panels per string")
print(f"  MAX (safety): lowest of inverter max {INV.max_dc_v:.0f} V and panel max system voltage {PANEL.max_system_v:.0f} V = {v_limit:.0f} V")
print(f"      {v_limit:.0f} / {voc_cold:.1f} = {v_limit/voc_cold:.2f}  -> at most {n_max} panels per string")
print(f"  MIN (energy): inverter MPPT minimum {INV.mppt_min_v:.0f} V")
print(f"      {INV.mppt_min_v:.0f} / {vmp_hot:.1f} = {INV.mppt_min_v/vmp_hot:.2f}  -> at least {n_min} panels per string")

# ---------------------------------------------------------------------------
# PART C — Try every string length: what happens?
# ---------------------------------------------------------------------------
vmp_hourly = volts(PANEL.vmp_v, cell_temp)         # string voltage per panel, every hour of the year
print(f"\nPART C — Every string length from 4 to 24 panels")
print("   N   cold Voc   hot Vmp   STC Vmp   sunny hours with V below MPPT min   verdict")
verdicts = {}
for n in range(4, 25):
    below = int(((vmp_hourly * n < INV.mppt_min_v) & sunny).sum())
    if voc_cold * n > v_limit:
        verdict = "DANGER: too high when cold"
    elif vmp_hot * n < INV.mppt_min_v:
        verdict = "too low when hot (energy lost)"
    elif vmp_cold * n > INV.mppt_max_v:
        verdict = "ok, but above tracking range on cold mornings"
    else:
        verdict = "OK"
    verdicts[n] = verdict
    print(f"  {n:2d}   {voc_cold*n:6.0f} V   {vmp_hot*n:5.0f} V   {vmp_stc*n:5.0f} V          {below:5d}                       {verdict}")

# ---------------------------------------------------------------------------
# PART D — Fit 247 panels: which string lengths use every panel exactly?
# ---------------------------------------------------------------------------
ok_lengths = [n for n in range(n_min, n_max + 1) if verdicts[n].startswith("OK")]
exact = [n for n in ok_lengths if N_PANELS % n == 0]
print(f"\nPART D — Using all {N_PANELS} panels")
print(f"  Safe lengths: {ok_lengths[0]}–{ok_lengths[-1]} panels. Lengths that divide {N_PANELS} exactly: {exact}")
n_str = max(exact)                       # longer strings -> fewer strings, less cable
n_strings = N_PANELS // n_str
print(f"  Choose {n_str} panels per string -> {n_strings} strings (longer strings = fewer cables, and all strings identical)")

# ---------------------------------------------------------------------------
# PART E — Check the current and the inverter inputs
# ---------------------------------------------------------------------------
inputs = INV.n_mppt * INV.strings_per_mppt
per_mppt = [n_strings // INV.n_mppt + (1 if i < n_strings % INV.n_mppt else 0) for i in range(INV.n_mppt)]
worst = max(per_mppt)
i_work = worst * PANEL.imp_a
i_short = worst * PANEL.isc_a * 1.25     # 1.25 = standard safety factor for short-circuit current
print(f"\nPART E — Checks")
checks = [
    (f"Cold Voc {voc_cold*n_str:.0f} V <= limit {v_limit:.0f} V", voc_cold * n_str <= v_limit),
    (f"Hot Vmp {vmp_hot*n_str:.0f} V >= MPPT min {INV.mppt_min_v:.0f} V", vmp_hot * n_str >= INV.mppt_min_v),
    (f"Cold Vmp {vmp_cold*n_str:.0f} V <= MPPT max {INV.mppt_max_v:.0f} V", vmp_cold * n_str <= INV.mppt_max_v),
    (f"{n_strings} strings fit the inverter's {inputs} string inputs", n_strings <= inputs),
    (f"Working current on busiest tracker {i_work:.1f} A <= {INV.max_current_per_mppt_a:.0f} A", i_work <= INV.max_current_per_mppt_a),
    (f"Short-circuit current x1.25 on busiest tracker {i_short:.1f} A <= {INV.max_isc_per_mppt_a:.0f} A", i_short <= INV.max_isc_per_mppt_a),
    (f"DC/AC ratio {ARRAY_KWP/INV.rated_ac_kw:.2f} <= {MAX_DC_AC} (placeholder limit)", ARRAY_KWP / INV.rated_ac_kw <= MAX_DC_AC),
]
for text, passed in checks:
    print(f"  {'PASS' if passed else 'FAIL'}  {text}")
print(f"  Strings per tracker: {per_mppt}  (total {sum(per_mppt)})")

print(f"""
RESULT: {n_strings} strings × {n_str} panels = {N_PANELS} panels ({ARRAY_KWP:.1f} kWp) on a {INV.rated_ac_kw:.0f} kW inverter.
  Lesson 4's layout at {TILT}° has 13 rows × 19 panels, so every physical row can be exactly one string.
  (That only works because 247 = 13 × 19. With other panel counts, strings are shorter or some panels are left over.)
""")

# ---------------------------------------------------------------------------
# Chart: string voltage vs string length, with the two limits
# ---------------------------------------------------------------------------
ns = list(range(4, 25))
fig, ax = plt.subplots(figsize=(8.5, 5))
ax.axvspan(n_min - 0.5, n_max + 0.5, color="green", alpha=0.08, label=f"Safe lengths ({n_min}–{n_max})")
ax.plot(ns, [voc_cold * n for n in ns], "o-", color="crimson", label=f"Coldest morning ({DESIGN_T_MIN_C:.0f} °C): Voc")
ax.plot(ns, [vmp_stc * n for n in ns], "s-", color="gray", label="Normal (25 °C): Vmp")
ax.plot(ns, [vmp_hot * n for n in ns], "^-", color="royalblue", label=f"Hottest afternoon ({T_HOT:.0f} °C cell): Vmp")
ax.axhline(v_limit, color="crimson", ls="--", lw=1)
ax.text(4.2, v_limit + 20, f"Max DC voltage {v_limit:.0f} V (never exceed)", color="crimson", fontsize=9)
ax.axhline(INV.mppt_min_v, color="royalblue", ls="--", lw=1)
ax.text(12.5, INV.mppt_min_v + 20, f"MPPT minimum {INV.mppt_min_v:.0f} V (below: no tracking)", color="royalblue", fontsize=9)
ax.axvline(n_str, color="black", lw=1.5)
ax.text(n_str + 0.15, 60, f"Chosen: {n_str}", fontsize=10, fontweight="bold")
ax.set_xlabel("Panels in one string")
ax.set_ylabel("String voltage (V)")
ax.set_title("String sizing: stay under the max when cold, above the MPPT minimum when hot")
ax.set_xlim(4, 24)
ax.set_ylim(0, 1400)
ax.set_xticks(range(4, 25, 2))
ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.13), ncol=2, fontsize=8, frameon=False)
out = Path(__file__).resolve().parent.parent / "outputs" / "lesson6_string_window.png"
fig.savefig(out, dpi=120, bbox_inches="tight")
print(f"Saved chart: {out}")
print("\n⚠ Inverter and panel numbers are typical placeholders. Replace with the real datasheets before any real project.")
