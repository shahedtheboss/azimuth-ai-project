"""
Electrical design: strings (Lesson 6, generalised), cables (Lesson 7), grid connection (Lesson 8).
"""

import math
from dataclasses import dataclass, field

# --- Physics constants -------------------------------------------------------------------------------
COPPER_RESISTIVITY_20C = 0.0175   # Ω·mm²/m, annealed copper at 20 °C
COPPER_TEMP_COEFF = 0.00393       # resistance rises 0.393 % per °C

# ⚠ ILLUSTRATIVE current ratings in amps. Real ratings depend on cable type, installation method, grouping
# and ambient temperature. Use the cable maker's table / IEC 60364-5-52 / BNBC, with derating factors.
# 4 mm² is the usual smallest PV string cable (mechanical strength, standard connectors), so we start there.
PV_CABLE_AMPACITY_A = {4: 45, 6: 58, 10: 80, 16: 105}
AC_4CORE_CU_AMPACITY_A = {16: 80, 25: 105, 35: 130, 50: 155, 70: 195, 95: 235,
                          120: 270, 150: 310, 185: 355, 240: 415}


def resistivity(temp_c=70.0):
    """Copper gets more resistive when hot. Cables in Dhaka sun on a roof run warm, so we use 70 °C."""
    return COPPER_RESISTIVITY_20C * (1 + COPPER_TEMP_COEFF * (temp_c - 20))


def dc_loop_resistance(one_way_m, area_mm2, temp_c=70.0):
    """DC current goes out on + and back on -, so the wire length is 2 × one-way length."""
    return 2 * one_way_m * resistivity(temp_c) / area_mm2


def dc_voltage_drop_pct(current_a, one_way_m, area_mm2, voltage_v, temp_c=70.0):
    return 100 * current_a * dc_loop_resistance(one_way_m, area_mm2, temp_c) / voltage_v


def ac3_current(power_w, voltage_ll_v=400.0, power_factor=1.0):
    """Three-phase line current: I = P / (√3 × V_line × power factor)."""
    return power_w / (math.sqrt(3) * voltage_ll_v * power_factor)


def ac3_voltage_drop_pct(current_a, length_m, area_mm2, voltage_ll_v=400.0, power_factor=1.0, temp_c=70.0):
    """Three-phase drop ≈ √3 × I × L × ρ × cosφ / A (resistance only; reactance ignored for short runs)."""
    return 100 * math.sqrt(3) * current_a * length_m * resistivity(temp_c) * power_factor / area_mm2 / voltage_ll_v


def pick_cable(design_current_a, ampacity_table, drop_pct_for_area, max_drop_pct):
    """Smallest standard size that (1) carries the current without overheating and (2) keeps drop under target."""
    for area in sorted(ampacity_table):
        if ampacity_table[area] >= design_current_a and drop_pct_for_area(area) <= max_drop_pct:
            return area
    return None


# --- Strings (Lesson 6, generalised for any panel count) -------------------------------------------------
@dataclass
class StringDesign:
    panels_per_string: int
    strings: int
    panels_used: int
    voc_cold_v: float
    vmp_hot_v: float
    ok: bool
    notes: list = field(default_factory=list)


def string_limits(panel, inverter, t_min_c, t_hot_c):
    voc_cold = panel.voc_v * (1 + panel.beta_voc * (t_min_c - 25))
    vmp_hot = panel.vmp_v * (1 + panel.beta_voc * (t_hot_c - 25))   # Vmp coefficient ≈ Voc's (approximation)
    v_limit = min(inverter.max_dc_v, panel.max_system_v)
    return math.floor(v_limit / voc_cold), math.ceil(inverter.mppt_min_v / vmp_hot), voc_cold, vmp_hot


def design_strings(panel, inverter, n_panels, t_min_c=5.0, t_hot_c=70.0):
    """Choose panels-per-string that uses the most panels (ties: longer strings = fewer cables)."""
    n_max, n_min, voc_cold, vmp_hot = string_limits(panel, inverter, t_min_c, t_hot_c)
    vmp_cold = panel.vmp_v * (1 + panel.beta_voc * (t_min_c - 25))
    inputs = inverter.n_mppt * inverter.strings_per_mppt
    best = None
    for n in range(n_min, n_max + 1):
        if vmp_cold * n > inverter.mppt_max_v:
            continue
        strings = min(n_panels // n, inputs)
        if best is None or (strings * n, n) > (best[1] * best[0], best[0]):
            best = (n, strings)
    if best is None or best[1] == 0:
        return StringDesign(0, 0, 0, voc_cold, vmp_hot, False, ["no string length fits the voltage window"])
    n, strings = best
    busiest = math.ceil(strings / inverter.n_mppt)
    notes, ok = [], True
    if busiest * panel.imp_a > inverter.max_current_per_mppt_a:
        ok = False
        notes.append("tracker working current too high")
    if busiest * panel.isc_a * 1.25 > inverter.max_isc_per_mppt_a:
        ok = False
        notes.append("tracker short-circuit current too high")
    if strings * n < n_panels:
        notes.append(f"{n_panels - strings * n} panels cannot be connected")
    return StringDesign(n, strings, strings * n, voc_cold * n, vmp_hot * n, ok, notes)


# --- Grid connection (Lesson 8) --------------------------------------------------------------------------
# ⚠ Rules as REPORTED, not read from the official text — confirm with the current SREDA / Power Division
# net-metering guideline before relying on them:
#   * 2025 revision (reported by pv-magazine): net-metered capacity up to 100 % of sanctioned load (was 70 %).
#   * 2018 guideline (reported by an EU study): for medium-voltage consumers, up to 70 % of the
#     distribution transformer rating. Unclear whether the 2025 revision changed this.
NEM_CAP_FRACTION_OF_SANCTIONED_LOAD = 1.00
NEM_CAP_FRACTION_OF_TRANSFORMER = 0.70


def grid_checks(inverter_ac_kw, sanctioned_load_kw, transformer_kva, peak_export_kw, power_factor=1.0):
    transformer_kw = transformer_kva * power_factor
    return [
        (f"Inverter {inverter_ac_kw:.0f} kW <= {NEM_CAP_FRACTION_OF_SANCTIONED_LOAD:.0%} of sanctioned load "
         f"{sanctioned_load_kw:.0f} kW", inverter_ac_kw <= NEM_CAP_FRACTION_OF_SANCTIONED_LOAD * sanctioned_load_kw),
        (f"Inverter {inverter_ac_kw:.0f} kW <= {NEM_CAP_FRACTION_OF_TRANSFORMER:.0%} of transformer "
         f"{transformer_kva:.0f} kVA", inverter_ac_kw <= NEM_CAP_FRACTION_OF_TRANSFORMER * transformer_kw),
        (f"Worst-case export {peak_export_kw:.0f} kW <= transformer {transformer_kva:.0f} kVA (reverse flow)",
         peak_export_kw <= transformer_kw),
    ]
