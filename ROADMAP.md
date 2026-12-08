# Solar Design Engine — Build Roadmap (learn while building)

**Goal:** a tool for solar **companies** (EPCs) that takes a site + customer load data and outputs a full
engineering design (panels, inverter, strings, battery, cables, transformer check) plus profitability —
validated against SAM / HOMER Pro / SREDA net-metering calculator.

**Pitch:** *Roddur AI tells you if solar is worth it. We tell a solar company exactly what to build —
electrically checked, and matching SAM within X%.*

**Rules**
- Build one small thing, run it, understand every number it prints.
- Tick a box only when you could explain the result to a judge without notes.
- Every error, bug or surprising result goes in [ERRORS.md](ERRORS.md).
- Run everything with the project's Python: `.venv/bin/python lessons/<file>.py` (see E-004).

**Project layout**
| Folder / file | What it is |
|---|---|
| `lessons/` | One teaching script per lesson — read these to learn |
| `solar_designer/` | The real engine (reusable code the final product will use) |
| `data/` | Downloaded weather files (cached so we download only once) |
| `outputs/` | Charts and results produced by lessons |
| `ERRORS.md` | Every bug found and fixed, with before → after numbers |
| `.venv/` | Python environment: pvlib, pandas, matplotlib, PySAM |

**Progress:** Stages 1–5 built ✔ — engine (Lessons 1–15) + one-call design + API + live website. Stage 6 AI layer built (assistant with engine tools, bill reading; needs an API key) + client 3D view. Next: real prices/tariffs, roof detection from satellite

---

## Stage 1 — Energy: "How much electricity will it make?"

### ✅ Lesson 1 — Yearly energy of a 5 kWp system in Dhaka
- [x] Done · File: `lessons/01_dhaka_5kw_yield.py`

**Objective:** Predict how much electricity one simple system makes in a year — the number every
other part of the project (battery, money, inverter) depends on.

**What we did:** Simulated a 5 kWp system (23° tilt, facing south) for every hour of a typical year
(8,760 hours) and added the hours up.

**Data:**
| Data | Source | Details |
|---|---|---|
| Hourly weather (sunlight, temperature, wind) | **PVGIS** (EU Joint Research Centre), downloaded with `pvlib.iotools.get_pvgis_tmy` | Database **PVGIS-ERA5** (ECMWF weather reanalysis, ~30 km grid), years **2005–2023**, as a **TMY** (typical year: each month picked from its most "normal" year). Saved as `data/tmy_23.81_90.41.csv` |
| Location | Dhaka, 23.81°N 90.41°E, 18 m elevation | |
| System assumptions | Our choice / industry defaults | 5 kWp, temp. coefficient −0.37 %/°C, 14% losses (PVWatts default), 96% inverter |

**Methods (pvlib):**
| Step | Function | Model |
|---|---|---|
| 1. Sun position | `pvlib.solarposition.get_solarposition` | NREL SPA, at the **middle of each hour** (E-002) |
| 2. Sunlight on tilted panel | `pvlib.irradiance.get_total_irradiance` | Isotropic sky (simple teaching version) |
| 3. Panel temperature | `pvlib.temperature.faiman` | Faiman (u0 = 25, u1 = 6.84) |
| 4. DC power | `pvlib.pvsystem.pvwatts_dc` | PVWatts: P = Prated × G/1000 × [1 + γ(Tcell − 25)] |
| 5. Losses | our code | flat 14% |
| 6. AC power | `pvlib.inverter.pvwatts` | PVWatts inverter efficiency curve, capped at rating |

**Output:**
| Result | Value |
|---|---|
| Sunlight on flat ground | 4.52 kWh/m²/day (Roddur shows 4.51 ✔) |
| Hottest panel | 68 °C (air 38 °C) |
| Yearly energy | **6,986 kWh** |
| Specific yield | 1,397 kWh/kWp/yr (normal Dhaka range ≈ 1,300–1,450) |
| Capacity factor | 16.0% |
| Seasons | Best ≈ March, worst Jun–Sep (monsoon, ~⅓ lower) |

**Concepts learned:** kW vs kWh · kWp · GHI / DNI / DHI · tilt & azimuth · heat loss · specific
yield · capacity factor · typical meteorological year.

**Errors:** E-001 (wrong Python environment), E-002 (sun position 30 min early).

---

### ✅ Lesson 2 — Best tilt and direction
- [ ] Built · tick after you understand it · File: `lessons/02_best_tilt_and_direction.py`

**Objective:** Find which panel angle and compass direction give the most energy — and learn
*optimization*: try many designs, keep the best. The final product does the same for inverters,
batteries and money.

**What we did:**
1. Moved Lesson 1's calculation into a reusable function: `solar_designer/energy.py → simulate_ac_power()`.
2. Part A: tried tilts 0–60° (facing south).
3. Part B: tried 5 directions at the best tilt.
4. Part C: tried all 169 tilt × direction combinations → heatmap.
5. Part D: compared winter vs monsoon output for flat, medium and steep panels.

**Data:** Same PVGIS-ERA5 typical year as Lesson 1.

**Methods:** Brute-force grid search (a loop over every option) + `simulate_ac_power()`.
After Lesson 3 the engine uses the upgraded models (Perez sky + reflection loss).
Chart made with **matplotlib** (`imshow` heatmap + contour lines).

**Output (current engine):**
| Finding | Value |
|---|---|
| Best design | **25–30° tilt, facing south** (they differ by < 0.1%) |
| Flat panels (0°) | ≈ −8% |
| Anywhere 15–35° between SE and S | loses < 2–3% → installers have freedom |
| East / West facing | −13% / −20% (Dhaka afternoons are cloudier & hotter) |
| Steep 45° vs flat 0° | +more in winter (low sun), −less in monsoon (high sun, cloudy) |
| Chart | `outputs/lesson2_tilt_direction_map.png` |

**Concepts learned:** optimization / grid search · seasonal trade-off · morning vs afternoon weather ·
"close enough" design tolerance · reusable code (functions & packages).

**Errors:** E-002 found here (South-East looked better than South → data timing bug).

---

### ✅ Lesson 3 — Validate against NREL SAM
- [ ] Built · tick after you understand it · File: `lessons/03_validate_against_sam.py`

**Objective:** Prove our numbers can be trusted by comparing them with professional software.
This is what judges and companies care about most.

**What we did:**
1. Installed **PySAM** — the real calculation engine of NREL's SAM, callable from Python.
2. Converted our weather file into SAM's format (local time UTC+6, sorted Jan → Dec, minute = 30).
3. Ran SAM's **PVWatts v8** with the *same* system and assumptions (fair-test rule).
4. Compared month by month and for the year (target: within ±5%).
5. Investigated the monthly differences and upgraded our engine.

**Data:** Same PVGIS-ERA5 typical year, fed to **both** models.

**Methods:**
| Tool | Used for |
|---|---|
| `PySAM.Pvwattsv8` | Reference simulation (SAM's engine) |
| `pvlib.irradiance.get_total_irradiance(model="perez")` | **Perez sky model** — same as SAM/PVsyst |
| `pvlib.iam.physical` + `pvlib.iam.marion_diffuse` | **Reflection loss** (light bouncing off the glass at shallow angles) |

**Output:**
| | Ours | SAM | Difference |
|---|---|---|---|
| **Year** | **6,978 kWh** | **6,981 kWh** | **−0.0%** ✔ |
| Worst month | 417 (Jun) | 411 | +1.4% |
| Every month | | | within ±1.4% ✔ |

**Concepts learned:** validation / fair test · Perez vs isotropic sky · reflection loss (IAM) ·
**a matching total can hide errors — always compare month by month.**

**Errors:** E-003 (two simplifications cancelling out), E-004 (`python` command not found).

**Optional:** install the SAM desktop app (free) and enter the same system by hand to see every input.

---

### ✅ Lesson 4 — Real panels on a real roof
- [ ] Built · tick after you understand it · File: `lessons/04_real_panels_and_roof.py`

**Objective:** Stop using an abstract "5 kWp". Use a **real panel datasheet**, work out how many panels
fit on a roof, and find which tilt gives the most energy **for the whole roof**.

**What we did:**
1. Stored the panel datasheet as a Python object: `solar_designer/components.py → PanelDatasheet`.
2. Calculated the sun's position on **21 December** (lowest sun → longest shadows), 9:00–15:00.
3. Calculated **row spacing (pitch)** so no row shades the next in that window, plus a 0.5 m walkway:
   `solar_designer/layout.py → row_pitch()`.
4. Fitted panels in portrait rows on a **40 m × 25 m (1,000 m²) flat factory roof**, 1 m edge setback:
   `fit_panels()`.
5. Repeated for tilts 0–30° and simulated yearly energy with the validated engine.

**Data:**
| Data | Source |
|---|---|
| Panel | **Typical 550 W mono-PERC datasheet values** (2.278 × 1.134 m, Voc 49.9 V, Vmp 41.9 V, Isc 14.0 A, Imp 13.13 A, −0.35 %/°C). Replace with the company's actual panel datasheet for real projects. |
| Weather | Same PVGIS-ERA5 typical year |
| Roof | Example input: 40 m N–S × 25 m E–W |

**Methods:**
| Step | How |
|---|---|
| Winter sun angles | `pvlib.solarposition.get_solarposition` on 21 Dec, every 15 min |
| Shadow length | height / tan(sun elevation) × cos(sun angle from south) |
| Row pitch | panel footprint (L·cos tilt) + max(shadow, 0.5 m walkway) |
| Panel count | rows (N–S) × panels per row (E–W, 2 cm clamp gap) |
| Energy | `simulate_ac_power()` for 1 kWp × total kWp, with the panel's own temp. coefficient |

**Output:**
| Tilt | Panels | kWp | kWh/kWp | kWh/year (roof) |
|---|---|---|---|---|
| 0° | 247 | 135.8 | 1,245 | 169,112 |
| **10°** | **247** | **135.8** | 1,336 | **181,442 ← best per roof** |
| 20° | 209 | 115.0 | 1,392 | 159,981 |
| 30° | 190 | 104.5 | **1,412 ← best per panel** | 147,570 |

Panel efficiency 21.3%. Winter sun at 9:00 is only 26° high (43° at noon).

🔴 **KEY INSIGHT — competitive advantage over Roddur AI** 🔴

<span style="color:red">
<b>Best per panel ≠ best per roof.</b> The best tilt <b>per panel</b> (≈ 30°, Lesson 2) is <b>not</b> the best
tilt <b>per roof</b> (≈ 10°). Steep rows need big gaps for winter shadows, so fewer panels fit. At 10°, the
rows are low enough to pack the same number as flat, but each panel still catches more sun than a flat one.
Flat panels also collect dust and rainwater, which is why installers in Bangladesh usually choose 5–15° on
factory roofs.
<br><br>
<b>This is exactly the kind of engineering judgement Roddur's "roof area → panels" approach doesn't show,
and it matters to companies.</b> Use this in the pitch: same 1,000 m² roof, 10° gives 181 MWh/yr vs 148 MWh/yr
at 30° (+23%).
</span>

🔴 —————————————————————————————— 🔴

**Concepts learned:** datasheet (STC, Pmax, Voc, Vmp, Isc, Imp, temp. coefficients) · panel efficiency ·
row shading · row pitch · ground coverage ratio (GCR) · per-panel vs per-roof optimization.

**Limitations (for later):** shading outside 9:00–15:00 and from parapets/water tanks is ignored;
dust (soiling) is inside the flat 14% loss; only rectangular flat roofs.

**Errors:** none.

---

## Stage 2 — Electrical design: "Will the parts work together safely?"

### ✅ Lesson 5 — Inverter sizing & DC/AC ratio
- [ ] Built · tick after you understand it · File: `lessons/05_inverter_sizing.py`

**Objective:** Choose the inverter size for Lesson 4's array (247 × 550 W = 135.85 kWp, 10° tilt).
Too small → energy is **clipped** (thrown away) at noon; too big → money wasted.

**What we did:**
1. Split the engine into `simulate_dc_power()` (panels) and `inverter_ac()` (inverter) in
   `solar_designer/energy.py`, so the inverter can be swapped without re-simulating the panels.
2. Measured how strong the array really gets (peak DC, hours near rating).
3. Tried 7 inverter sizes (80–150 kW = DC/AC 1.70–0.91): yearly energy, clipped energy, hours clipping.
4. Compared total cost over 10 years = inverter price + value of clipped energy.
5. Chart of the sunniest day with a 100 kW inverter: `outputs/lesson5_clipping_day.png`.

**Data:**
| Data | Source |
|---|---|
| Weather | PVGIS-ERA5 typical year |
| Array | Lesson 4 (typical 550 W panel, −0.35 %/°C) |
| ⚠ Inverter price ৳8,000/kW, energy value ৳12/kWh, 10-yr inverter life | **Rough placeholders** — replace with company quotes & BERC tariff (Lessons 13–14) |

**Methods:**
| Step | How |
|---|---|
| Inverter efficiency curve | PVWatts / SAM formula (`inverter_ac`), verified identical to `pvlib.inverter.pvwatts` |
| Clipping | same inverter with cap − without cap (`limit=False`) |
| Choice | minimum of (price + 10 × yearly clipped-energy value) |

**Output:**
| Inverter | DC/AC | kWh/year | Clipped | Hours clipping | 10-yr cost |
|---|---|---|---|---|---|
| 80 kW | 1.70 | 178,589 | 1.83% | 471 | ৳1,040,355 |
| **90 kW** | **1.51** | 181,321 | 0.33% | 125 | **৳792,594 ← cheapest** |
| **100 kW** | **1.36** | **181,854 ← most energy** | 0.01% | 10 | ৳802,445 |
| 136 kW | 1.00 | 181,439 | 0% | 0 | ৳1,088,000 |

- The array's **peak is only 80% of its label** (109 kW from 136 kWp) — heat, dust, wiring, sun angle.
- A 100 kW inverter makes **more** energy than a 136 kW one: big inverters run less efficiently at part load.
- **Recommended: ~100 kW (DC/AC ≈ 1.35)** — almost no clipping, 26% cheaper than a 1:1 inverter.
  90 kW is cheapest on paper, but see limitations.

**Concepts learned:** DC/AC ratio · clipping · part-load efficiency · "peak never reaches the label" ·
choosing by total cost, not by energy alone.

**Limitations (for later):** hourly averages hide short cloud-edge spikes → real clipping is a bit
higher than shown (so lean towards the larger option) · manufacturers limit max DC/AC (often 1.3–1.5)
and max DC input — checked in Lesson 6 · prices are placeholders.

**Errors:** E-005 (wrong no-clipping reference), E-006 (chart time-zone wrap).

### ✅ Lesson 6 — String sizing (voltage & current checks)
- [ ] Built · tick after you understand it · File: `lessons/06_string_sizing.py`

**Objective:** Decide how many panels to wire in each chain ("string") so voltage stays inside the
inverter's limits on the coldest morning (safety) and the hottest afternoon (energy).

**What we did:**
1. Added `InverterDatasheet` (+ a typical 100 kW placeholder) to `solar_designer/components.py`, and a panel
   `max_system_v`. Added `simulate_cell_temperature()` to `energy.py` (shares code with `simulate_dc_power`,
   so both always agree; Lesson 3 re-run: still −0.0% vs SAM).
2. Worked out one panel's voltage at the temperature extremes: V = V25 × (1 + β × (T − 25)).
3. Found the limits: MAX panels = floor(inverter max voltage ÷ cold Voc); MIN panels = ceil(MPPT minimum ÷ hot Vmp).
4. Tried every string length from 4 to 24: voltages, and how many sunny hours each would fall below the MPPT minimum.
5. Picked a length that uses all 247 panels exactly, then checked current, inputs and DC/AC.
6. Chart: `outputs/lesson6_string_window.png`.

**Data:** Panel datasheet (typical 550 W) · inverter limits (typical placeholder, NOT a product) ·
hourly cell temperature from our own simulation (PVGIS weather) · design cold temperature 5 °C (assumption).

**Methods:** Temperature-corrected voltage · min/max string length · exact division of the panel count ·
current check with the ×1.25 short-circuit safety factor · tracker (MPPT) allocation.

**Output (key numbers):**
- Cold Voc 52.6 V/panel (5 °C) → max **20** panels (1,052 V < 1,100 V). 21 panels = 1,104 V = DANGER.
- Hot Vmp 36.8 V/panel (70 °C cell) → min **6** panels. With 5 panels, **1,468 sunny hours/year** fall below
  the MPPT minimum (energy lost); with 4, 3,887 hours.
- 247 = 13 × 19 → **13 strings × 19 panels** (cold 999 V, hot 699 V): all checks PASS. 13 strings on
  10 trackers = [2,2,2,1,1,1,1,1,1,1]. Each physical row of Lesson 4's layout can be one string.

**Concepts learned:** series voltage adds up · voltage rises when cold and falls when hot · Voc (safety) vs
Vmp (energy) · MPPT window · short-circuit current safety factor.

**Limitations (for later):** panel and inverter numbers are typical placeholders · Vmp's temperature coefficient is
approximated by Voc's · Vmp also drops a little at low light (ignored) · inverter start-up voltage not checked ·
the 5 °C cold design value is an assumption (use the local record low) · DC/AC limit 1.5 is a placeholder ·
no panel-level max-current/fuse check yet · string-to-row wiring ignores cable length (Lesson 7).

**Errors:** none new (the refactor was checked with Lesson 3 before and after).

### ✅ Lesson 7 — Cable sizing & voltage drop · `lessons/07_cable_sizing.py`
**Objective:** Pick cable sizes that don't overheat (current rating ≥ 1.25 × Isc) and keep voltage drop ≤ 1 % DC / 1.5 % AC.
**Methods:** R = ρ·L/A with copper ρ corrected to 70 °C; DC drop = I·2L·ρ/A; 3-phase drop = √3·I·L·ρ·cosφ/A;
yearly cable loss = Σ I²R over 8,760 hours. **Module:** `solar_designer/electrical.py`.
**Output:** strings 1–9 → 4 mm², strings 10–13 (longer runs) → 6 mm²; DC loss 0.36 % of DC energy. Upgrading
everything to 6 mm² pays back only after 21 years. AC: 146 A → 70 mm² 4-core (0.75 % drop).
**Limits:** illustrative current ratings (use the maker's table + derating); assumed cable routes; placeholder prices.
**Errors:** E-012.

### ✅ Lesson 8 — Grid connection check · `lessons/08_grid_connection.py`
**Objective:** Check net-metering caps and reverse power through the factory transformer.
**Data:** placeholders: sanctioned load 400 kW, 500 kVA transformer. Rules as reported: 100 % of sanctioned load
(2025 revision), 70 % of transformer for MV consumers (2018) — **confirm with the guideline text**.
**Output:** all PASS. Worst export 66 kW (1 Mar, 11:00, closed day); export in 352 h/yr. Grid would allow ~350 kW; roof limits us to 100 kW.

---

## Stage 3 — Load & battery: "What does the customer use, and how much backup?"

### ✅ Lesson 9 — Hourly load profile · `lessons/09_load_profile.py`
**Method:** synthetic factory shape (08–20 full load, 25 % night base, 1 closed day/week, +15 % Apr–Sep) scaled to
12 monthly bills (`solar_designer/load.py`). **Output:** 742 MWh/yr, peak 162 kW, load factor 0.52, 56 % used 08–17 h.
**Limits:** shape and bills are placeholders until real meter data (DESCO) arrives.

### ✅ Lesson 10 — Hour-by-hour energy balance · `lessons/10_energy_balance.py`
**Method:** self-use = min(solar, load); export = surplus; import = shortfall. **Output:** 94.2 % of solar used on site,
solar covers 23.1 % of the factory's electricity; 10.5 MWh/yr exported, 570.6 MWh/yr still imported.

### ✅ Lesson 11 — Battery sizing for load-shedding · `lessons/11_battery_backup.py`
**Method:** capacity = critical kW × hours ÷ (DoD × efficiency), then an hourly state-of-charge simulation
(backup-priority: kept full, used only in outages) in `solar_designer/storage.py`.
**Output:** 20 kW × 2 h → 46.8 kWh → **50 kWh** covers 100 % of 183 outage days (40 kWh: 97.9 %, 25 kWh: 64 %).
**Limits:** placeholder outage pattern (2 h every evening Apr–Sep), critical load and battery specs; no battery ageing model.
**Errors:** E-013 (NaN at sunrise made the battery "charge" 169 MWh/yr from the grid; fixed → 6.6 MWh/yr).

### ✅ Lesson 12 — Diesel generator savings · `lessons/12_diesel_savings.py`
**Method:** fuel (L/h) = A × rated kW + B × output kW (generic coefficients, unverified); solar may run with the genset
if the genset stays ≥ 30 % loaded. **Output:** 366 outage hours: genset only 18,484 L; + solar 18,219 L; + 50 kWh
battery 16,684 L (−1,801 L/yr). Evening outages = little sun, so solar alone saves little.

---

## Stage 4 — Money: "Is it profitable?"

### ✅ Lesson 13 — Bill savings (time-of-use + net metering) · `lessons/13_bill_savings.py`
**Data:** HV-industrial TOU rates as reported for June 2026 (peak ৳15.93, off-peak ৳11.47) — **placeholder**, peak
window 17–23 h assumed, demand charge and VAT excluded. **Output:** bill ৳9.37M → ৳7.28M: **saves ৳2.09M/yr (22.3 %)**,
≈ ৳11.50 per solar kWh (solar replaces off-peak energy).

### ✅ Lesson 14 — BoQ, CAPEX, payback, NPV, IRR, LCOE · `lessons/14_boq_and_cashflow.py`
**Method:** BoQ quantities from the design × placeholder unit prices (`solar_designer/finance.py`); 25-year cash flow
(0.5 %/yr degradation, 3 %/yr tariff rise, O&M 1 % rising 5 %/yr, inverter replaced year 12, 10 % discount rate).
IRR by bisection (no extra library). **Output:** CAPEX ৳6.47M (৳47.6/Wp), payback 3.1 yr, NPV ৳15.5M, IRR 33.6 %,
LCOE ৳4.78/kWh. **Every price and rate is a placeholder.**

### ✅ Lesson 15 — Compare options and pick the best · `lessons/15_compare_options.py`
**Method:** 3 tilts × inverter (cheapest with ≤ 0.1 % clipping) × 3 battery sizes = 9 designs; hard safety rules
(strings, grid caps) reject unsafe ones; rank by NPV. Writes `outputs/design_report.md` (first proposal draft).
**Output:** best = 10°, 247 panels, 100 kW, 13 × 19 strings, no battery (NPV ৳15.48M). Adding 50 kWh backup costs
৳0.57M of NPV and keeps 100 % of the critical load running in outages: a business choice for the customer.

---

## Stage 5 — Turn lessons into a real engine ✅ (9 Dec 2026)
- [x] Clean package `solar_designer/` with automatic tests (`tests/test_design.py`, 4 tests reproduce Lessons 4–15)
- [x] One input (JSON) → one full design: `solar_designer/design.py::run_design()` (any site, roof, 12 bills; < 1 s)
- [x] API: `api/main.py` (FastAPI, `POST /api/design`), also serves the website
- [x] Website wired to the API: the New project wizard runs a real design; every screen draws the result
      (sample design built in for offline / GitHub Pages)
- [ ] Validation table: our results vs SAM / HOMER Pro / SREDA calculator on 10+ cases

## Stage 6 — The AI layer (9 Dec 2026)
- [x] LLM assistant (`api/ai.py`, Claude `claude-opus-5-5`): answers about the design and runs "what if" re-designs through
      engine tools; never invents numbers. Falls back to engine-number answers without an API key.
- [x] Bill reading: photo/PDF → monthly kWh (Claude vision + structured output), user confirms
- [x] Client-facing page with a 3D model of the roof and plain-language results (`frontend/client.html`)
- [ ] LLM agent: reads a messy project brief, asks for missing info, calls our calculators (never invents numbers)
- [ ] ML model: estimate hourly load from monthly bills (needs DESCO data)
- [ ] Auto-generated PDF report

## Stage 7 — Competition-ready
- [ ] Web dashboard + demo video
- [ ] Slide: us vs Roddur AI
- [ ] Validation slide + ERRORS.md story ("how we know our numbers are right")
- [ ] 2–3 real company case studies

---

## Learning log
Write 2–3 lines after each lesson in your own words: what you learned, what confused you.

- **Lesson 1:** Dhaka gets ~4.5 kWh/m²/day of sun → a 5 kWp system makes ~7,000 kWh/year (~1,400 kWh/kWp).
  Panels reach ~68 °C, which costs output. Monsoon months produce ~⅓ less than winter.
- **Lesson 2:** Best ≈ 25–30° tilt facing south (≈ latitude). Small deviations barely matter.
  West-facing loses ~20%: Dhaka afternoons are cloudier & hotter than mornings.
- **Lesson 3:** Our engine matches SAM within 0.0% (year) and ±1.4% (every month).
  A perfect yearly match was hiding two opposite errors — check month by month.
- **Lesson 4:** On a 1,000 m² roof, 10° tilt gives the most energy (247 panels, 136 kWp, ~181 MWh/yr).
  Best per panel ≠ best per roof: steeper rows need bigger winter-shadow gaps, so fewer panels fit.
- **Lesson 5:** 136 kWp of panels only ever reach ~109 kW. A ~100 kW inverter (DC/AC 1.35) loses almost
  nothing to clipping and costs ~26% less than a 1:1 inverter.
- **Lesson 6:** Panel voltage rises when cold (+5.4% at 5 °C) and falls when hot (−12% at 70 °C). Too long a string
  can destroy the inverter on a cold morning; too short and the inverter stops tracking on hot afternoons.
  247 panels = 13 strings × 19.
- **Lessons 7–15:** Thicker cable only pays when the run is long. The grid rarely limits a factory; the roof does.
  Solar replaces mostly off-peak energy, so each solar kWh is worth ~৳11.5. Evening load-shedding needs a battery,
  not more panels. With placeholder prices the system pays back in ~3 years. A NaN at sunrise silently broke the
  battery model: check outputs that look too big (E-013).
- *(your notes here)*
