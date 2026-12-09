"""
One input -> one full design. This is Lessons 4–15 joined into a single function for any site.

    from solar_designer.design import run_design
    result = run_design({"lat": 23.81, "lon": 90.41,
                         "roof": {"length_ns_m": 40, "width_ew_m": 25},
                         "monthly_kwh": [52000, 50000, ...12 numbers...]})

The result is a plain dict (JSON-ready) that the API returns and the website draws.
⚠ Prices, tariffs, net-metering limits, outage pattern and datasheets are PLACEHOLDERS (see `assumptions` in the result).
"""

import math
from dataclasses import asdict, replace
from functools import lru_cache

import numpy as np

from .components import TYPICAL_100KW_STRING_INVERTER, TYPICAL_550W_MONO_PERC
from .electrical import (AC_4CORE_CU_AMPACITY_A, PV_CABLE_AMPACITY_A, ac3_current, ac3_voltage_drop_pct,
                         dc_loop_resistance, dc_voltage_drop_pct, design_strings, grid_checks, pick_cable)
from .energy import annual_poa_kwh_m2, inverter_ac, load_weather, simulate_dc_power
from .finance import (PRICES, TouTariff, annual_bill, build_boq, irr, lcoe, npv, payback_years,
                      project_cashflows)
from .layout import fit_panels, fit_panels_polygon, latlon_to_xy, polygon_area, polygon_centroid
from .load import LOCAL_TZ, balance_summary, energy_balance, factory_load_kw, scale_to_monthly_bills
from .storage import Battery, backup_summary, genset_fuel_l, outage_schedule, simulate_backup

PANEL = TYPICAL_550W_MONO_PERC
STANDARD_INVERTER_KW = [3, 5, 8, 10, 15, 20, 25, 30, 36, 40, 50, 60, 75, 80, 90, 100, 110, 125, 136, 150,
                        175, 200, 250]
MAX_CLIP_SHARE = 0.001
DEFAULTS = {
    "project_name": "New project", "client": "", "azimuth": 180,
    "roof": {"length_ns_m": 40.0, "width_ew_m": 25.0, "setback_m": 1.0},
    "monthly_kwh": [52000, 50000, 60000, 66000, 70000, 70000, 68000, 68000, 66000, 62000, 56000, 54000],
    "sanctioned_load_kw": 400.0, "transformer_kva": 500.0,
    "critical_load_kw": 20.0, "backup_hours": 2, "outage_start_hour": 17, "outage_months": [4, 5, 6, 7, 8, 9],
    "genset_kw": 200.0, "diesel_bdt_per_l": 105.0,
    "tilts": [0, 5, 10, 15, 20, 25, 30], "batteries_kwh": [0, 50, 100],
    "discount_rate": 0.10, "t_min_c": 5.0, "hot_cell_c": 70.0, "ac_run_m": 40.0,
    "max_dc_drop_pct": 1.0, "max_ac_drop_pct": 1.5,
}
ASSUMPTIONS = [
    "Panel and inverter: typical datasheets, not a specific product",
    "Tariff: reported high-voltage industrial time-of-use rates (June 2026); peak window 17:00–23:00 assumed",
    "Net metering: as reported (100% of sanctioned load; 70% of transformer for MV consumers)",
    "Load: synthetic factory shape scaled to the 12 monthly bills",
    "Outages, diesel price and generator fuel curve: placeholders",
    "Equipment prices, degradation 0.5%/yr, tariff rise 3%/yr, O&M 1% of CAPEX: placeholders",
]


def _jsonable(x):
    """Turn numpy numbers/bools (and NaN) into plain Python values so the result can be sent as JSON."""
    if isinstance(x, dict):
        return {k: _jsonable(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_jsonable(v) for v in x]
    if isinstance(x, np.bool_):
        return bool(x)
    if isinstance(x, np.integer):
        return int(x)
    if isinstance(x, (np.floating, float)):
        return None if math.isnan(x) else float(x)
    return x


def _f(x, n=2):
    return None if x is None or (isinstance(x, float) and math.isnan(x)) else round(float(x), n)


@lru_cache(maxsize=64)
def _weather(lat, lon):
    return load_weather(lat, lon)


@lru_cache(maxsize=256)
def _dc_per_kwp(lat, lon, tilt, azimuth):
    """Hourly DC kW for 1 kWp (energy scales with size, so simulate once per tilt)."""
    w = _weather(lat, lon)
    return simulate_dc_power(w, lat, lon, 1.0, tilt, azimuth, temp_coeff=PANEL.gamma_pmax) / 1000


def _inverter_for(kw):
    """Placeholder datasheet scaled to the size: about one tracker per 10 kW."""
    return replace(TYPICAL_100KW_STRING_INVERTER, name=f"Typical {kw} kW string inverter (placeholder)",
                   rated_ac_kw=kw, n_mppt=max(1, round(kw / 10)))


def _inverter_table(dc_kw, kwp):
    rows = []
    for kw in STANDARD_INVERTER_KW:
        if not (0.55 * kwp <= kw <= 1.15 * kwp):
            continue
        capped = inverter_ac(dc_kw * 1000, kw) / 1000
        free = inverter_ac(dc_kw * 1000, kw, limit=False) / 1000
        clipped = float(free.sum() - capped.sum())
        rows.append({"kw": kw, "dc_ac": kwp / kw, "annual_kwh": float(capped.sum()), "clip_kwh": clipped,
                     "clip_share": clipped / float(free.sum()),
                     "cost_10y": kw * PRICES["inverter_per_kw"] + clipped * 12 * 10})
    ok = [r for r in rows if r["clip_share"] <= MAX_CLIP_SHARE] or rows
    best = min(ok, key=lambda r: r["cost_10y"])
    for r in rows:
        r["recommended"] = r is best
    return best["kw"], rows


def run_design(user_input=None):
    inp = {**DEFAULTS, **(user_input or {})}
    inp["roof"] = {**DEFAULTS["roof"], **(inp.get("roof") or {})}
    lat, lon, az = round(float(inp["lat"]), 2), round(float(inp["lon"]), 2), float(inp["azimuth"])
    roof = inp["roof"]
    if len(inp["monthly_kwh"]) != 12:
        raise ValueError("monthly_kwh must have 12 numbers (January to December)")

    # Real roof outline (from the map / OpenStreetMap / AI detection) -> local metres around its centre.
    poly = inp.get("roof_polygon") or None
    origin, poly_xy, context_xy = None, None, []
    if poly:
        if len(poly) < 3:
            raise ValueError("roof_polygon needs at least 3 corners")
        origin = polygon_centroid(poly)
        poly_xy = latlon_to_xy(poly, *origin)
        xs, ys = [p[0] for p in poly_xy], [p[1] for p in poly_xy]
        roof["width_ew_m"], roof["length_ns_m"] = round(max(xs) - min(xs), 2), round(max(ys) - min(ys), 2)
        for b in inp.get("context_buildings") or []:
            if len(b.get("polygon") or []) >= 3:
                context_xy.append({"polygon_xy": [[round(x, 2), round(y, 2)] for x, y in latlon_to_xy(b["polygon"], *origin)],
                                   "height_m": float(b.get("height_m") or 6.0)})

    weather = _weather(lat, lon)
    index = weather.index
    load = scale_to_monthly_bills(factory_load_kw(index, sum(inp["monthly_kwh"])), inp["monthly_kwh"])
    tariff = TouTariff()
    bill_before, _ = annual_bill(load, load * 0, tariff)
    outage = outage_schedule(index, months=inp["outage_months"], start_hour=inp["outage_start_hour"],
                             hours=inp["backup_hours"])

    # ---- Tilt table (Lesson 4) ----
    tilt_rows, per_tilt = [], {}
    for tilt in inp["tilts"]:
        if poly_xy:
            lay = fit_panels_polygon(poly_xy, PANEL, tilt, lat, lon, edge_setback_m=roof["setback_m"])
        else:
            lay = fit_panels(roof["length_ns_m"], roof["width_ew_m"], PANEL, tilt, lat, lon,
                             edge_setback_m=roof["setback_m"])
        n = lay.panel_count
        kwp = n * PANEL.pmax_w / 1000
        if n == 0:
            continue
        dc = _dc_per_kwp(lat, lon, tilt, az) * kwp
        ac_1to1 = inverter_ac(dc * 1000, kwp) / 1000
        per_tilt[tilt] = (lay, dc)
        tilt_rows.append({"tilt": tilt, "panels": n, "kwp": kwp, "rows": lay.rows, "per_row": lay.panels_per_row,
                          "pitch_m": lay.pitch_m, "specific_kwh_kwp": float(ac_1to1.sum() / kwp),
                          "annual_kwh": float(ac_1to1.sum())})
    if not tilt_rows:
        raise ValueError("No panels fit on this roof (check the dimensions and setback).")

    # ---- Every option: tilt × battery (Lessons 5–15) ----
    options = []
    for tr in tilt_rows:
        tilt = tr["tilt"]
        lay, dc = per_tilt[tilt]
        kwp = tr["kwp"]
        inv_kw, inv_rows = _inverter_table(dc, kwp)
        inv = _inverter_for(inv_kw)
        sd = design_strings(PANEL, inv, lay.panel_count, inp["t_min_c"], inp["hot_cell_c"])
        if sd.panels_used == 0:
            continue
        used_kwp = sd.panels_used * PANEL.pmax_w / 1000
        dc_used = dc * sd.panels_used / lay.panel_count
        solar = inverter_ac(dc_used * 1000, inv_kw) / 1000
        bal = energy_balance(solar, load)
        checks = grid_checks(inv_kw, inp["sanctioned_load_kw"], inp["transformer_kva"], bal["export"].max())
        bill_after, monthly_bill = annual_bill(bal["import"], bal["export"], tariff)

        # cables (Lesson 7): one string per row-group, inverter mid-way along the north edge
        row_len = lay.panels_per_row * (PANEL.width_m + 0.02)
        runs = [row_len + (i % max(lay.rows, 1)) * lay.pitch_m + roof["width_ew_m"] / 2 for i in range(sd.strings)]
        v_str = PANEL.vmp_v * sd.panels_per_string
        dc_areas = [pick_cable(1.25 * PANEL.isc_a, PV_CABLE_AMPACITY_A,
                               lambda a, L=L: dc_voltage_drop_pct(PANEL.imp_a, L, a, v_str),
                               inp["max_dc_drop_pct"]) or max(PV_CABLE_AMPACITY_A) for L in runs]
        i_str = dc_used * 1000 / max(sd.strings, 1) / v_str
        dc_loss = float((i_str ** 2).sum() * sum(dc_loop_resistance(L, a) for L, a in zip(runs, dc_areas)) / 1000)
        i_ac = ac3_current(inv_kw * 1000, 400, 0.99)
        ac_area = pick_cable(1.25 * i_ac, AC_4CORE_CU_AMPACITY_A,
                             lambda a: ac3_voltage_drop_pct(i_ac, inp["ac_run_m"], a, 400, 0.99),
                             inp["max_ac_drop_pct"]) or max(AC_4CORE_CU_AMPACITY_A)
        ac_area = min((a for a in PRICES["ac_cable_per_m"] if a >= ac_area), default=max(PRICES["ac_cable_per_m"]))
        dc_buy = max(a for a in dc_areas)
        dc_buy = min((a for a in PRICES["dc_cable_per_m"] if a >= dc_buy), default=max(PRICES["dc_cable_per_m"]))

        o = outage.to_numpy()
        L_out, S_out = load.to_numpy()[o], solar.to_numpy()[o]
        solar_with_genset = np.minimum(S_out, 0.7 * L_out)

        def fuel(batt_delivered):
            gen = np.clip(L_out - solar_with_genset - batt_delivered, 0, None)
            return float(genset_fuel_l(inp["genset_kw"], gen).sum()) if inp["genset_kw"] else 0.0

        fuel_base = fuel(0)
        batteries = inp["batteries_kwh"] if inp["critical_load_kw"] > 0 else [0]
        for batt in batteries:
            backup, diesel_saving = None, 0.0
            if batt:
                b = Battery(batt)
                sim = simulate_backup(solar, load, inp["critical_load_kw"], outage, b)
                backup = backup_summary(sim, outage, inp["critical_load_kw"], solar, b)
                diesel_saving = (fuel_base - fuel(sim["delivered"].to_numpy()[o])) * inp["diesel_bdt_per_l"]
            boq = build_boq(sd.panels_used, PANEL.pmax_w, inv_kw, sd.strings, sum(2 * L for L in runs), dc_buy,
                            3 * inp["ac_run_m"], ac_area, battery_kwh=batt,
                            battery_kw=Battery(batt).power_kw if batt else 0)
            capex = float(boq.total.sum())
            repl = {12: inv_kw * PRICES["inverter_per_kw"]}
            if batt:
                repl[13] = 0.7 * batt * PRICES["battery_per_kwh"]
            saving = (bill_before - bill_after) + diesel_saving
            cf = project_cashflows(capex, saving, float(solar.sum()), replacements=repl)
            flows = cf["net"].tolist()
            options.append({
                "tilt": tilt, "panels": sd.panels_used, "kwp": used_kwp, "inverter_kw": inv_kw,
                "battery_kwh": batt, "safe": bool(sd.ok and all(ok for _, ok in checks)),
                "annual_kwh": float(solar.sum()), "capex": capex, "saving": saving, "diesel_saving": diesel_saving,
                "npv": npv(inp["discount_rate"], flows), "irr": irr(flows),
                "payback": payback_years(flows), "lcoe": lcoe(capex, cf, inp["discount_rate"]),
                "backup_share": backup["served_share"] if backup else 0.0,
                "_detail": dict(lay=lay, sd=sd, inv=inv, inv_rows=inv_rows, solar=solar, bal=bal, checks=checks,
                                monthly_bill=monthly_bill, bill_after=bill_after, runs=runs, dc_areas=dc_areas,
                                dc_loss=dc_loss, ac_area=ac_area, i_ac=i_ac, boq=boq, cf=cf, backup=backup,
                                fuel_base=fuel_base),
            })

    options.sort(key=lambda r: (not r["safe"], -r["npv"]))
    best = options[0]
    d = best["_detail"]
    solar, bal, sd = d["solar"], d["bal"], d["sd"]
    local_month = solar.index.tz_convert(LOCAL_TZ).month
    monthly_mwh = [float(solar[local_month == m].sum() / 1000) for m in range(1, 13)]
    poa = annual_poa_kwh_m2(weather, lat, lon, best["tilt"], az)
    summary = balance_summary(bal)

    def clean_option(o):
        return {k: (_f(v, 4) if isinstance(v, float) else v) for k, v in o.items() if not k.startswith("_")}

    return _jsonable({
        "inputs": {k: v for k, v in inp.items()},
        "site": {"lat": lat, "lon": lon, "weather_source": "PVGIS TMY (PVGIS-ERA5)",
                 "ghi_kwh_m2": _f(weather["ghi"].sum() / 1000, 0), "temp_mean_c": _f(weather["temp_air"].mean(), 1),
                 "roof": roof,
                 "roof_area_m2": _f(polygon_area(poly_xy) if poly_xy else roof["length_ns_m"] * roof["width_ew_m"], 1),
                 "origin": list(origin) if origin else None,
                 "roof_polygon_xy": [[round(x, 2), round(y, 2)] for x, y in poly_xy] if poly_xy else None,
                 "context_xy": context_xy},
        "panel": asdict(PANEL),
        "layout": {"tilt": best["tilt"], "rows": d["lay"].rows, "per_row": d["lay"].panels_per_row,
                   "panels": d["lay"].panel_count, "panels_used": sd.panels_used, "kwp": _f(best["kwp"], 2),
                   "pitch_m": _f(d["lay"].pitch_m, 2), "gcr": _f(d["lay"].gcr, 3),
                   "panels_xy": [[round(x, 2), round(y, 2)] for x, y in d["lay"].panels_xy[:sd.panels_used]]
                   if hasattr(d["lay"], "panels_xy") else None},
        "tilt_table": [{k: (_f(v, 2) if isinstance(v, float) else v) for k, v in r.items()} for r in tilt_rows],
        "energy": {"annual_kwh": _f(best["annual_kwh"], 0), "specific_kwh_kwp": _f(best["annual_kwh"] / best["kwp"], 0),
                   "poa_kwh_m2": _f(poa, 0), "performance_ratio": _f(best["annual_kwh"] / (poa * best["kwp"]), 3),
                   "peak_dc_kw": _f(_dc_per_kwp(lat, lon, best["tilt"], az).max() * best["kwp"], 1),
                   "monthly_mwh": [_f(x, 1) for x in monthly_mwh]},
        "inverter": {"kw": best["inverter_kw"], "dc_ac": _f(best["kwp"] / best["inverter_kw"], 2),
                     "table": [{k: (_f(v, 4) if isinstance(v, float) else v) for k, v in r.items()} for r in d["inv_rows"]]},
        "strings": {"panels_per_string": sd.panels_per_string, "strings": sd.strings, "panels_used": sd.panels_used,
                    "voc_cold_v": _f(sd.voc_cold_v, 0), "vmp_hot_v": _f(sd.vmp_hot_v, 0), "ok": sd.ok,
                    "notes": sd.notes, "inverter": asdict(d["inv"]), "t_min_c": inp["t_min_c"],
                    "hot_cell_c": inp["hot_cell_c"]},
        "cables": {"dc": [{"string": i + 1, "one_way_m": _f(L, 1), "area_mm2": a}
                          for i, (L, a) in enumerate(zip(d["runs"], d["dc_areas"]))],
                   "dc_loss_kwh": _f(d["dc_loss"], 0), "ac_area_mm2": d["ac_area"], "ac_current_a": _f(d["i_ac"], 0)},
        "grid": [{"text": t, "ok": ok} for t, ok in d["checks"]],
        "balance": {k: _f(v, 3) for k, v in summary.items()},
        "battery": {"kwh": best["battery_kwh"], "backup": d["backup"]},
        "finance": {"bill_before": _f(bill_before, 0), "bill_after": _f(d["bill_after"], 0),
                    "saving": _f(best["saving"], 0), "capex": _f(best["capex"], 0),
                    "capex_per_wp": _f(best["capex"] / (best["kwp"] * 1000), 1), "npv": _f(best["npv"], 0),
                    "irr": _f(best["irr"], 4), "payback": _f(best["payback"], 1), "lcoe": _f(best["lcoe"], 2),
                    "discount_rate": inp["discount_rate"], "tariff": asdict(tariff),
                    "cashflow": [{"year": int(y), "net": _f(r.net, 0), "cumulative": _f(r.cumulative, 0)}
                                 for y, r in d["cf"].iterrows()]},
        "boq": [{"item": r["item"], "qty": _f(r["qty"], 2), "unit": r["unit"], "unit_price": _f(r["unit_price"], 0),
                 "total": _f(r["total"], 0)} for _, r in d["boq"].iterrows()],
        "options": [clean_option(o) for o in options],
        "assumptions": ASSUMPTIONS,
    })
