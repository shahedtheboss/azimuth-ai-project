# Azimuth AI: Architecture & Theory Guide

> **Update 9 Dec 2026:** the competition plan was dropped. The API and the website connection are now built and run locally (`.venv/bin/uvicorn api.main:app`, then http://localhost:8000). Sections below that say "planned" for the API/website wiring are superseded; the AI layer is still planned.
> **Update 9 Dec 2026 (AI provider):** the app's AI layer now uses the **Google Gemini API** (`api/ai.py`, `google-genai`, key in `GEMINI_API_KEY`). Wherever this guide says Claude API for the app's assistant or bill reader, read Gemini. The design is unchanged: tool calls into the engine, no invented numbers.

**Who this is for:** a team member with no solar background who must answer judges' questions about *any* part of the product.
**How to use it:** read Parts 1–3 first (15 minutes). Then read each concept in Parts 4–6 when you need it. Part 14 is a Q&A bank to rehearse.

**Status labels used everywhere**

| Label | Meaning |
|---|---|
| ✅ BUILT | Works and has been checked against a reference |
| 🟡 MOCK-UP | Exists on the website, but shows sample numbers or scripted answers |
| 🔜 PLANNED | Not written yet (starts in the 10-day build window, 11–20 Dec 2026) |

---

## Part 1. The 60-second explanation

**The problem.** Bangladesh wants a lot more rooftop solar on factories. The companies that install it (called **EPCs**: Engineering, Procurement, Construction) still design each system by hand in Excel. That is slow, and it often leads to over-sized equipment.

**Our product.** **Azimuth AI** is design software for those EPCs. You give it a roof (location and size), the factory's electricity use, and goals. It returns a buildable design: how many panels fit, at what tilt, how much energy they make hour by hour, and what inverter to buy. Later it adds strings, battery, a parts list, payback and a proposal.

**Why it is different.**
1. **Numbers come from physics, not guesses.** The engine simulates all 8,760 hours of a year and was checked against **NREL SAM**, the US government's reference tool. On a 5 kWp test system it matched within **0.0% for the year and ±1.4% in every month**.
2. **It designs the roof, not just one panel.** On our example 1,000 m² roof, a **10° tilt gives 23% more energy** than the textbook 30° tilt, because more panels fit.
3. **It sizes the inverter by money.** A 100 kW inverter loses almost nothing and costs **26% less** than a 136 kW one.
4. **AI helps with the messy inputs** (reading bills, finding roofs, explaining the design). The physics engine still produces every number, so the AI cannot invent figures.

**The three numbers to remember (example factory roof, 40 m × 25 m, Dhaka):**
**135.85 kWp** installed, **181,442 kWh/year** produced, **100 kW** inverter recommended.

**What is real and what is sample?** See Part 13. Short version: the engine and its numbers are real; the website shows those numbers but does not compute anything yet; the AI features are planned.

---

## Part 2. Architecture

### 2.1 The big picture

```
                    ┌──────────────────────────────────────────────┐
   USER (EPC        │  FRONTEND  (web app: HTML + CSS + JavaScript) │  🟡 MOCK-UP (live)
   engineer)  ───▶  │  New-project wizard · design screens ·        │
                    │  "Ask Azimuth" assistant · dark/light · mobile│
                    └───────────────────┬──────────────────────────┘
                                        │ HTTPS + JSON
                    ┌───────────────────▼──────────────────────────┐
                    │  API SERVER (Python FastAPI)                  │  🔜 PLANNED
                    │  /simulate · /layout · /inverter · /strings   │
                    │  /financials · /proposal · /assistant         │
                    └──────┬───────────────┬───────────────┬───────┘
                           │               │               │
              ┌────────────▼───┐  ┌────────▼───────┐  ┌────▼────────────────┐
              │ PHYSICS ENGINE │  │ DATABASE        │  │ AI LAYER            │
              │ Python + pvlib │  │ projects,       │  │ bill OCR, roof      │
              │ weather, sun,  │  │ designs, users  │  │ detection, LLM that │
              │ energy, layout,│  │ (PostgreSQL)    │  │ calls engine tools  │
              │ inverter       │  └─────────────────┘  └─────────────────────┘
              │ ✅ prototype   │
              └───────┬────────┘
                      │ downloads once, caches
              ┌───────▼────────┐
              │ PVGIS weather  │   (EU Joint Research Centre, free, hourly)
              └────────────────┘
```

### 2.2 What each box does

| Component | Job | Technology | Status |
|---|---|---|---|
| Frontend | Collect inputs, show designs, explain results | HTML, CSS, vanilla JavaScript, Leaflet map | ✅ wired to the API locally; GitHub Pages copy shows the sample |
| API server | Receive a request, call the engine, return JSON | Python, FastAPI (`api/main.py`) | ✅ built 9 Dec (`POST /api/design`) |
| Physics engine | All solar maths: sun, light, power, layout, inverter | Python, pvlib, pandas | ✅ prototype (Lessons 1–5), runs locally |
| Weather data | 8,760 hourly rows of sunlight, temperature, wind | PVGIS TMY (downloaded once per location, cached) | ✅ |
| Database | Save projects and designs | PostgreSQL | 🔜 |
| AI layer | Read bills, find roof outline, explain designs | OCR, segmentation model, LLM with tool calls | 🔜 |
| Validation | Prove the engine is right | PySAM (NREL SAM) comparison | ✅ for a 5 kWp test system |

### 2.3 What happens when a user asks for a design (the target flow)

1. The user pins the roof, enters size, bills and goals in the wizard.
2. The frontend sends one JSON request to `/design`.
3. The server loads the cached weather for that location (or downloads it once).
4. **Layout:** the engine computes how many panels fit at each tilt.
5. **Energy:** for each tilt it simulates 8,760 hours and totals the energy per roof.
6. **Inverter:** it tries inverter sizes and picks the cheapest total cost.
7. The server saves the design and returns the numbers.
8. The frontend draws the roof plan, energy chart and inverter table.
9. If the user asks "why 10°?", the assistant calls the engine for the figures and explains them in words.

---

## Part 3. Glossary (read this once)

| Term | Plain meaning |
|---|---|
| **PV** | Photovoltaic: panels that turn light into electricity |
| **EPC** | The solar installation company, our customer |
| **kW / kWp** | Power. **kWp** is the panel's label power under perfect lab conditions (1000 W/m² light, 25 °C cell) |
| **kWh** | Energy = power × time. What the electricity meter counts |
| **Specific yield** | kWh produced per year per kWp installed. Dhaka ≈ 1,300–1,400 |
| **GHI** | Global Horizontal Irradiance: all sunlight on flat ground (W/m²) |
| **DNI** | Direct Normal Irradiance: the sun's direct beam, measured facing the sun |
| **DHI** | Diffuse Horizontal Irradiance: sunlight scattered by sky and clouds |
| **POA** | Plane-of-Array irradiance: sunlight on the tilted panel surface |
| **TMY** | Typical Meteorological Year: 8,760 hourly rows built from the most typical months of many years |
| **Zenith / azimuth** | Zenith = angle of the sun from straight up. Azimuth = compass direction of the sun (180° = south) |
| **Tilt** | How steeply the panel leans from flat (0°) toward vertical (90°) |
| **Albedo** | How reflective the ground is (0.25 means 25% of light bounces back up) |
| **DC / AC** | Panels make DC (direct current). Buildings use AC. The inverter converts |
| **Inverter** | The box that converts DC to AC and tracks the panels' best operating point |
| **DC/AC ratio** | Panel size ÷ inverter size. 135.85 kWp / 100 kW = 1.36 |
| **Clipping** | When the panels make more than the inverter can output, the extra is lost |
| **Row pitch** | Distance from the front of one panel row to the front of the next |
| **GCR** | Ground Coverage Ratio: panel length ÷ row pitch. How packed the roof is |
| **IAM** | Incidence Angle Modifier: the share of light that gets into the glass (shallow light bounces off) |
| **Voc / Vmp / Isc / Imp** | Panel datasheet voltages and currents (open-circuit, max-power, short-circuit) |
| **MPPT** | Maximum Power Point Tracking: the inverter's search for the best voltage |
| **DoD** | Depth of Discharge: the share of a battery you are allowed to use |
| **Autonomy** | How many hours a battery can power the critical load alone |
| **BoQ** | Bill of Quantities: the full parts list with quantities and prices |
| **PR** | Performance Ratio: real energy ÷ ideal energy. A quality score for a system |
| **LCOE / NPV** | Cost per kWh over the life / value today of future savings minus cost |
| **Net metering** | A scheme where the building exports extra power to the grid and gets credit |

---

## Part 4. The physics engine, step by step ✅

The engine answers one question: **"for this panel setup at this place, how much AC electricity comes out every hour of a typical year?"** It does that in six physical steps, then adds up the hours.

```
weather (hourly) ─▶ sun position ─▶ light on tilted panel ─▶ glass reflection loss
      ─▶ panel temperature ─▶ DC power ─▶ system losses ─▶ inverter ─▶ AC power ─▶ sum = kWh/year
```

Code: [solar_designer/energy.py](../solar_designer/energy.py). Main functions: `load_weather()`, `simulate_dc_power()`, `inverter_ac()`, `simulate_ac_power()`, `annual_kwh()`.

### 4.1 Weather data (PVGIS TMY)

**Idea.** We need to know the sunlight, air temperature and wind at the site for every hour. Nobody can predict next year's weather, so we use a *typical* year.

**What a TMY is.** PVGIS looks at many years of data. For each calendar month it picks the year whose weather is most typical. For example, it may take January from 2011 and February from 2019. It then glues the 12 months together. PVGIS follows the ISO 15927-4 method, which ranks candidate months with a statistical distance (the Finkelstein–Schafer statistic) on temperature, sunlight and humidity.

**Our file.** PVGIS-ERA5, 8,760 hourly rows for Dhaka (23.81° N, 90.41° E). Its own metadata says the data period is 2005–2023. Yearly totals on our file:

| Quantity | Value |
|---|---|
| GHI (flat ground) | 1,651 kWh/m²/year |
| DNI (direct beam) | 1,751 kWh/m²/year |
| DHI (diffuse) | 579 kWh/m²/year (35% of GHI) |
| Air temperature | mean 25.3 °C, range 11.7 to 37.7 °C |

**Code.** `load_weather(lat, lon)` calls `pvlib.iotools.get_pvgis_tmy`, saves the result to `data/tmy_{lat}_{lon}.csv`, and reads the file next time. This avoids repeated downloads and means the engine works offline.

**Why PVGIS and not something else**

| Option | Why not (or why later) |
|---|---|
| NASA POWER (Roddur AI uses it) | Coarse grid (about 50 km) and mostly daily values. We need hourly values to model clipping and batteries |
| Meteonorm, Solcast | Good, but paid. A possible comparison later |
| Ground stations (BMD) | Few stations, gaps in the record, not free to access in bulk |
| **PVGIS** | Free, hourly, open API, solar-focused, built-in TMY, works worldwide, easy to call from Python |

**Limits.** A TMY is "typical", so it hides unusual years (a cloudy monsoon, a heat wave). It is good for planning, not for predicting next year's bill. The data is satellite-derived and has some uncertainty at a single site.

**Time-label trap (bug E-002).** Each row is an *average over an hour* but is labelled with the hour's start (07:00 means 07:00 to 08:00). PVGIS metadata says `irradiance_time_offset: 0.5`, meaning the true time is the middle of the hour. Our first version used the start of the hour, so morning sun looked too strong. Fix: calculate the sun position at +30 minutes.

### 4.2 Sun position

**Idea.** To know how much light hits a panel, we must know where the sun is every hour: how high (elevation or zenith) and in which compass direction (azimuth).

**Method.** `pvlib.solarposition.get_solarposition` uses the **NREL Solar Position Algorithm (SPA)**, a published astronomy algorithm accurate to a fraction of a degree. It takes the time, latitude and longitude, and returns zenith and azimuth. We use the *apparent* zenith, which includes the small bending of light by the atmosphere.

**Why not a simple formula.** Textbook formulas (declination plus hour angle) are fine for a diagram. For energy accuracy we use SPA, which costs nothing extra because pvlib includes it. (The website's sun-path picture does use the simple formula, which is fine for a drawing.)

### 4.3 Light on the tilted panel (transposition)

**Idea.** The weather file gives light on *flat ground*. A panel is tilted, so it catches a different amount. We convert flat-ground values into light on the panel, called **POA**.

**Three parts of POA**

```
POA = direct beam  +  sky diffuse  +  ground-reflected
```

1. **Direct beam:** `DNI × cos(AOI)`. AOI is the Angle Of Incidence between the sun's rays and the panel's normal (the line pointing straight out of the panel face).
   `cos(AOI) = cos(zenith)·cos(tilt) + sin(zenith)·sin(tilt)·cos(sun azimuth − panel azimuth)`
2. **Sky diffuse:** light from the sky dome. The tilted panel sees only part of the sky.
3. **Ground-reflected:** `GHI × albedo × (1 − cos(tilt)) / 2`. We use albedo 0.25.

**Two models for the sky diffuse**

| Model | Idea | Result |
|---|---|---|
| **Isotropic** (Liu–Jordan) | Sky equally bright everywhere: `DHI × (1 + cos(tilt)) / 2` | Simple, but gave about 3% too little light for us |
| **Perez** (what we use) | The sky is brighter near the sun (circumsolar) and near the horizon. The sky is split into three parts and weighted by how clear and how bright the sky is that hour | Matches SAM and PVsyst |

The Perez formula, simplified: `sky diffuse = DHI × [ (1 − F1)·(1 + cos tilt)/2 + F1·(a/b) + F2·sin tilt ]`. F1 (circumsolar) and F2 (horizon) come from a coefficient table indexed by sky clearness and brightness. `a` and `b` are geometry terms.

**Our check.** Yearly light on a 23° panel: isotropic 1,826, **Perez 1,886**, SAM 1,870 kWh/m². Perez is closer. (At 10° tilt on the factory roof, POA is 1,799 kWh/m² per year, before glass losses.)

**Code.** `pvlib.irradiance.get_total_irradiance(..., model="perez", dni_extra=..., airmass=...)`. This returns `poa_direct`, `poa_sky_diffuse` and `poa_ground_diffuse`.

**Bug E-003 in one line.** The isotropic model made us about 3% too low, and ignoring glass reflection made us about 3% too high. They cancelled in the yearly total, but months were off by up to 6%. We fixed both.

### 4.4 Glass reflection loss (IAM)

**Idea.** Light that hits glass at a shallow angle partly bounces off, like looking at a window from the side. At normal incidence about 96% passes. At 80° much less does.

**Method.** `pvlib.iam.physical` computes the fraction of light that enters, using Snell's law and Fresnel equations for glass with refractive index 1.526, absorption coefficient K = 4 per metre and thickness 2 mm (pvlib defaults), normalised to 1.0 at normal incidence. Diffuse light arrives from all angles, so `pvlib.iam.marion_diffuse` averages the effect over the sky and ground hemispheres.

**Effective irradiance** = `direct × IAM_direct + sky_diffuse × IAM_sky + ground × IAM_ground`.

**Why include it.** Without it we were about 3% too optimistic. It matters most for flat tilts and morning/evening light.

### 4.5 Cell temperature

**Idea.** Hot panels make less power. Cells run much hotter than the air: in sun they can be 30 °C above air temperature.

**Method (Faiman model).** `T_cell = T_air + POA / (u0 + u1 × wind_speed)`, with pvlib defaults u0 = 25 W/m²K and u1 = 6.84 W·s/m³K.

*Example:* POA 1000 W/m², air 35 °C, wind 1 m/s → `35 + 1000/31.84 = 66.4 °C`.

**Why Faiman.** Two parameters, includes wind cooling, and widely used. The alternative NOCT method ignores wind, and the Sandia (SAPM) model needs module-specific coefficients we do not have for a "typical" panel.

### 4.6 DC power (PVWatts model)

**Formula**

```
P_dc = P0 × (G_eff / 1000) × [1 + γ × (T_cell − 25)]
```

- `P0` = panel array label power (135,850 W for the roof)
- `G_eff` = effective irradiance from 4.4
- `γ` = power temperature coefficient (−0.0035 per °C for our panel, meaning −0.35% per °C)

*Example:* cell at 66.4 °C → factor `1 − 0.0035 × 41.4 = 0.855`. A 14.5% loss from heat alone.

**System losses.** Then we multiply by `(1 − 0.14)`. The 14% is the PVWatts default bundle of real-world losses: dust, shading, wiring, mismatch between panels, connections, initial light-induced degradation, nameplate tolerance, and downtime.

**Why PVWatts DC and not the single-diode model.** The single-diode model (CEC / De Soto) is more accurate at low light but needs about six parameters per module from lab data. PVWatts needs only the label power and γ, which every datasheet has. It also matches what SAM's PVWatts uses, which let us validate cleanly. A better module model is a later upgrade.

### 4.7 Inverter

**What it does.** Converts DC to AC. Its efficiency changes with load: poor at very low load, best at moderate load. It cannot output more than its rating.

**Formula (PVWatts inverter model).** Code: `inverter_ac()`.

```
pdc0 = rated AC power / nominal efficiency          (DC input at which the inverter reaches rating)
ζ    = P_dc / pdc0                                   (load fraction)
η    = (η_nom / 0.9637) × (−0.0162·ζ − 0.0059/ζ + 0.9858)
P_ac = min( η × P_dc , rated AC power )
```

η_nom = 0.96. The three constants are the published PVWatts fit to real inverter curves. The `−0.0059/ζ` term is why very light loads are inefficient.

**`limit=False` option.** It returns what the inverter *would* give without the cap. Clipped energy = (uncapped) − (capped) for the *same* inverter. We found out why this matters in bug E-005.

### 4.8 Add up the year

`annual_kwh = Σ P_ac over 8,760 hours × 1 hour`. Because each row is one hour, watts add up directly to watt-hours.

### 4.9 Putting it together: the 5 kWp test system

Dhaka, 5 kWp, 23° tilt, facing south: **6,978 kWh/year** (1,396 kWh/kWp). Lesson 1's teaching version, with simple models, gives 6,986.

### 4.10 Why an hourly simulation and not a shortcut

The shortcut is "kWp × sun-hours × efficiency". It is fine for a rough guess but cannot see:
- heat losses that depend on the hour,
- inverter clipping and part-load efficiency,
- batteries (which depend on *when* energy is made),
- the monsoon pattern month by month.

Hourly data costs a trivial amount of compute (8,760 rows) and enables all of that.

---

## Part 5. Design decisions: layout, tilt, inverter ✅

### 5.1 Roof layout (how many panels fit)

Code: [solar_designer/layout.py](../solar_designer/layout.py): `row_pitch()`, `fit_panels()`, `winter_sun_angles()`.

**Picture.** Panels sit in rows, tilted to the south. A tilted row casts a shadow to the north. If the next row is inside that shadow it loses power. The shadow is longest in winter, when the sun is lowest.

**Rule we chose.** Space the rows so no row shades the next one on **21 December, 9:00 to 15:00**.

**Math** (panel slope length L = 2.278 m, tilt β):

```
footprint = L · cos β            (floor covered by one row)
height    = L · sin β            (how high the back edge rises)
shadow_NS = height / tan(sun elevation) × |cos(sun azimuth − 180°)|     (worst value 9:00–15:00)
pitch     = footprint + max(shadow_NS, 0.5 m)                            (0.5 m walkway minimum)
rows      = floor((usable_NS − footprint) / pitch) + 1
per row   = floor(usable_EW / (panel width + 0.02 m))                    (2 cm clamp gap)
GCR       = L / pitch
```

Usable size is the roof minus a **1 m setback** on every edge (fire access, wind, edge shading).

*Check:* 10° tilt → footprint 2.243 m, pitch 2.82 m; usable 38 m × 23 m → `floor((38 − 2.243)/2.82) + 1 = 13` rows and `floor(23/1.154) = 19` panels per row → **247 panels** (135.85 kWp). ✔

**Why the winter solstice rule.** It is the standard conservative design rule: if it works on the worst day, it works all year. A full 3D shading simulation is more precise but needs far more inputs.

### 5.2 Best tilt: per panel is not the same as per roof

| Tilt | Panels that fit | kWh per kWp | Energy for the whole roof (kWh/yr) |
|---|---|---|---|
| 0° | 247 | 1,245 | 169,112 |
| 5° | 247 | 1,294 | 175,846 |
| **10°** | **247** | **1,336** | **181,442 (best)** |
| 15° | 228 | 1,368 | 171,561 |
| 20° | 209 | 1,392 | 159,981 |
| 25° | 209 | 1,406 | 161,669 |
| 30° | 190 | 1,412 (best per panel) | 147,570 |

**Reading it.** Steeper panels each make a bit more energy, but they need bigger gaps between rows, so fewer fit. On a limited roof, *more panels* wins. 10° gives 181,442 vs 147,570 kWh/yr, which is **+23%**.

**Honest caveats (judges may press these).**
1. The result depends on our "no shading 9:00–15:00 on 21 December" rule. If a designer accepts some winter shading, steeper tilts can pack more.
2. We model dust as a flat 14% total loss. Real very flat panels collect more dust and standing water, which is why installers often choose about 5–15°. We note this but have not modelled soiling by tilt.
3. Money matters. More panels cost more. The final decision should use payback (Part 6.4), not kWh alone.

### 5.3 Inverter sizing

**Why not match the inverter to the panels (ratio 1.0).** Panels almost never reach their label power. On our roof, peak DC is **109.2 kW**, only **80%** of 135.85 kWp, because of heat and losses. So a smaller inverter wastes little energy and costs less.

**Method.** Try sizes from 80 to 150 kW. For each, compute capped energy and clipped energy using `inverter_ac()`. Then price it:

```
10-year cost = inverter price (kW × ৳8,000) + clipped kWh per year × ৳12 × 10 years
```

(Prices are **placeholders** until real supplier quotes are in.)

| Inverter | DC/AC | kWh/yr | Clipped | 10-year cost |
|---|---|---|---|---|
| 80 kW | 1.70 | 178,589 | 1.83% | ৳1,040,355 |
| 90 kW | 1.51 | 181,321 | 0.33% | ৳792,594 (cheapest on paper) |
| **100 kW** | **1.36** | **181,854 (most energy)** | 0.01% | **৳802,445** |
| 110 kW | 1.23 | 181,785 | 0.00% | ৳880,000 |
| 125 kW | 1.09 | 181,602 | 0.00% | ৳1,000,000 |
| 136 kW | 1.00 | 181,439 | 0.00% | ৳1,088,000 |

**Why 100 kW and not 90 kW.** Hourly data averages out short sunny spikes between clouds, so real clipping is somewhat higher than shown. 100 kW gives safety margin at about ৳10,000 extra.

**Why a bigger inverter can make *less* energy.** A larger inverter spends more hours at a light load where its efficiency curve is poor (the `−0.0059/ζ` term). That is why 100 kW out-produces 136 kW.

**Limits.** The manufacturer's limits (maximum DC input, maximum DC/AC ratio) are not checked yet. That is part of string sizing (Part 6.1).

---

## Part 6. Engine modules added in Lessons 7–15 (prototype, local)

Update 9 Dec: Lessons 7–15 now implement these as local prototypes (`lessons/07…15`, modules `electrical.py`, `load.py`, `storage.py`, `finance.py`, `project.py`). Results: see ROADMAP.md. **All prices, tariffs, bills, outage patterns and datasheets are placeholders**, and per rule 5.3 none of this code goes into the repo before 11 Dec 12:00 PM. The text below is the theory.

### 6.1 String sizing (safety check)

Panels are wired in series in **strings**. Series voltages add up. Two limits:

- **Cold morning, maximum voltage.** Panel voltage rises when cold. `Voc_cold = Voc × (1 + β_voc × (T_min − 25))`. With Voc 49.9 V, β_voc = −0.0027 per °C and T_min = 5 °C → 52.6 V. If the inverter's maximum DC input is 1,100 V, the longest safe string is `floor(1100 / 52.6) = 20` panels.
- **Hot afternoon, minimum voltage.** Voltage falls when hot. The string must stay above the inverter's MPPT minimum voltage or the inverter stops tracking. Using Vmp 41.9 V and a 70 °C cell, `Vmp_hot ≈ 36.8 V` (the Voc coefficient is used as an approximation of the Vmp coefficient). If MPPT minimum is 200 V, you need at least `ceil(200 / 36.8) = 6` panels.

These example limits are **illustrative**. Real values come from the chosen inverter's datasheet. Exceeding the maximum can destroy the inverter, so this check is safety-critical.

### 6.2 Battery sizing (backup during load-shedding)

```
Battery kWh = critical load (kW) × autonomy (h) / (DoD × round-trip efficiency)
```

*Example:* 20 kW × 4 h / (0.9 × 0.95) ≈ 94 kWh. Beyond the formula, we plan an hourly simulation of charge and discharge over the year, to show how often the backup really lasts and how fast the battery wears (cycles × depth).

### 6.3 Cables, protection and the BoQ

- **Voltage drop:** `ΔV% = 2 · I · L · ρ / (A · V)` (cable length L, area A, copper resistivity ρ). Keep it under a target such as 1–2% on the DC side (to be confirmed).
- **Protection:** fuses, breakers, surge protection, earthing sized from Isc and Imp.
- **BoQ:** every part with quantity × unit price, quantities derived from the design (247 panels, row lengths, strings, cable runs). Prices come from real supplier quotes.

### 6.4 Financials

| Metric | Formula |
|---|---|
| Savings per year | energy used on site × tariff + exported energy × net-metering credit |
| Simple payback | CAPEX / yearly savings |
| NPV | `Σ cash_flow_t / (1 + r)^t − CAPEX` over the project life |
| LCOE | `(CAPEX + PV of O&M) / PV of lifetime energy` |

Needs BERC tariff categories, SREDA net-metering rules, panel degradation (assumed, to be confirmed) and discount rate. None of these numbers are in the engine yet.

---

## Part 7. Validation and quality ✅

### 7.1 How we proved the engine

We ran **NREL SAM** through its Python interface (**PySAM 7.1.1, `Pvwattsv8`**) with matching settings (fixed open-rack array, standard module, 14% losses, 96% inverter) and compared hour by hour.

| Month | Ours (kWh) | SAM (kWh) | Diff |
|---|---|---|---|
| Jan | 715 | 725 | −1.3% |
| Feb | 646 | 650 | −0.7% |
| Mar | 721 | 722 | −0.1% |
| Apr | 666 | 664 | +0.3% |
| May | 555 | 550 | +0.8% |
| Jun | 417 | 411 | +1.4% |
| Jul | 447 | 441 | +1.3% |
| Aug | 429 | 424 | +1.3% |
| Sep | 474 | 470 | +0.8% |
| Oct | 598 | 598 | 0.0% |
| Nov | 651 | 657 | −0.9% |
| Dec | 660 | 669 | −1.3% |
| **Year** | **6,978** | **6,981** | **−0.0%** |

Target was ±5%; we are within ±1.4% monthly.

**Important honesty point.** This validation is for the **5 kWp test system**, same weather file. The dashed "SAM" line on the website's factory-roof chart is the factory roof's monthly values scaled by these ratios. It is **not** a separate SAM run on the factory roof. Also, our engine and SAM's PVWatts use related models, so this proves we implemented the model correctly. It does not prove the model matches a real Bangladeshi plant. For that we need measured data from a real installation (a good ask for your senior or an EPC).

### 7.2 The error log

`ERRORS.md` lists every bug (E-001 to E-010) with symptom, cause, fix and lesson. Examples: sun position 30 min early (E-002), two errors that cancelled in the yearly total (E-003), a "no limit" inverter reference that gave negative clipping (E-005).

**Say to judges:** "We found and fixed these bugs, and wrote each one down. Here is how we know our numbers are right."

---

## Part 8. Frontend 🟡

Live: https://shahedtheboss.github.io/azimuth-ai-project/  ·  Code: `frontend/` (about 3,500 lines).

### 8.1 Files

| File | What it does |
|---|---|
| `index.html` | Page shell: sidebar, top bar, mobile tab bar, "More" sheet, Ask Azimuth panel, toast |
| `styles.css` | Colour tokens, dark/light themes, components, responsive rules, hover effects |
| `app.js` | Sample data, routing, the eight screens, all SVG drawings (roof plan, charts, sun path), theme, tooltips |
| `wizard.js` | The 5-step New Project wizard (Leaflet map, roof trace, bills, goals, review) |
| `assistant.js` | The scripted "Ask Azimuth" chat |

### 8.2 How it works

- **One page, many screens.** The part of the URL after `#` (for example `#energy`) selects the screen. `render()` in `app.js` calls the matching `viewEnergy()`, `viewLayout()`, and so on. This is **hash routing**. It works on GitHub Pages because the server never sees the part after `#`.
- **Drawings are SVG** generated by JavaScript (`layoutPlanSvg()`, `drawMonthlyChart()`, `drawClipChart()`, `sunPathSvg()`). SVG scales without blurring, takes its colours from CSS variables (so dark/light just works), and hover is easy.
- **Themes.** Every colour is a CSS variable such as `--sun` or `--ink`. `[data-theme="dark"]` and `[data-theme="light"]` set different values. Dark is the default. The choice is saved in `localStorage`.
- **Mobile.** Under 860 px wide the sidebar hides and a bottom tab bar appears. Under 600 px tables become stacked cards. Tap targets are at least 44 px.
- **Map.** Leaflet with Esri World Imagery satellite tiles. Tapping drops a pin and fills latitude/longitude. Roof tracing collects tapped corners and computes an approximate area.
- **Sun-path diagram.** Declination `δ = 23.44° · sin(360°/365 · (284 + n))`; elevation from `sin α = sin φ sin δ + cos φ cos δ cos H`, with hour angle H = 15° per hour from solar noon; day length `= (2/15) · arccos(−tan φ · tan δ)` hours.
- **Ask Azimuth.** Five scripted Q&As with typing animation. Free text returns a fixed "only suggested questions work in this prototype" reply. It is labelled as a prototype in the panel.

### 8.3 Why plain HTML/CSS/JavaScript

| Choice | Reason | Trade-off |
|---|---|---|
| No framework (React, Vue) | No build step, deploys to GitHub Pages instantly, tiny, fits the Round 1 "static mock-up" rule | Harder to scale. The real app can move to React once the API exists |
| Leaflet (not Google Maps / Mapbox) | Free, open source, small | Satellite tiles come from Esri. Check their terms before commercial use |
| SVG (not Chart.js / Canvas) | Crisp, themeable, no dependency | More code per chart |
| Hash routing | Works on static hosting | URLs look like `/#energy`. The real app can switch to normal paths |

---

## Part 9. Backend and AI plan 🔜 (starts 11 Dec 12:00 PM)

### 9.1 API (FastAPI)

**Why FastAPI.** It is Python (so the pvlib engine drops in directly), fast, validates inputs automatically from type hints, and generates interactive API docs for free. Flask has less built-in validation. Django is heavier than we need.

Planned endpoints (names provisional):

| Endpoint | Input | Output |
|---|---|---|
| `POST /design` | location, roof, load, goals | layout, energy, inverter choice |
| `POST /simulate` | system size, tilt, azimuth, inverter | hourly and monthly energy |
| `POST /strings` | panel, inverter, site min/max temperatures | string length limits |
| `POST /financials` | design, tariff, prices | CAPEX, payback, NPV, LCOE |
| `POST /assistant` | question, project id | explanation plus the data used |

Example request:

```json
{ "lat": 23.81, "lon": 90.41,
  "roof": { "length_ns_m": 40, "width_ew_m": 25, "setback_m": 1.0 },
  "panel": "typical_550w", "tilt_options": [0,5,10,15,20,25,30] }
```

### 9.2 Database

PostgreSQL (SQLite is a faster fallback for the first days). Tables: `users`, `organisations`, `projects` (name, client, location), `designs` (inputs, results as JSON, version), `uploads` (bill images). A relational database fits because projects and designs are linked records.

### 9.3 AI layer: what it does and why it is not "a wrapper"

The rulebook penalises products that only put a screen over an outside AI API. Our design has real logic of its own:

1. **Bill reading.** Photo → OCR (Bangla and English) → parse units and amounts → fill the 12-month load table. We write the parsing, validation and unit conversion.
2. **Roof detection.** A segmentation model finds the roof outline in a satellite image, and our code converts pixels to metres.
3. **Assistant with tool calling.** The language model does not know solar numbers. It is given *tools* (`get_layout`, `get_inverter_options`, `get_validation`) that call our engine. Its answer is built from the tool results. Rules: it may only quote numbers returned by a tool; if a tool fails it says so; every answer shows which tool produced the data.

**Why tool calling and not fine-tuning or a plain prompt.** A plain prompt invents numbers. Fine-tuning would need training data we do not have and would still not be exact. Tool calling keeps the **physics engine as the single source of truth**, which is the whole trust argument.

**Training an ML model?** Not required for the core product. The physics is deterministic. ML is useful only for roof detection, and a pre-trained segmentation model can be used.

---

## Part 10. Why this and not that (technology decisions)

| Decision | Chosen | Alternatives | Why chosen |
|---|---|---|---|
| Weather | PVGIS TMY | NASA POWER, Meteonorm, BMD | Free, hourly, solar-specific |
| Time resolution | Hourly, 8,760 h | Monthly averages | Needed for clipping, temperature, batteries |
| Sun position | NREL SPA (pvlib) | Textbook formulas | Accurate, free, standard |
| Sky model | Perez | Isotropic, Hay-Davies | Matches SAM and PVsyst; isotropic was about 3% low |
| Reflection loss | pvlib physical IAM + Marion | Ignore it | Ignoring it was about 3% too high |
| Temperature | Faiman | NOCT, SAPM | Includes wind, needs only 2 parameters |
| DC model | PVWatts | Single-diode (CEC) | Needs only datasheet Pmax and γ; matches SAM PVWatts |
| Inverter model | PVWatts curve | Constant efficiency | Captures part-load losses |
| Library | pvlib | Hand-written physics, PySAM only, PVsyst | Open source, peer-reviewed, Python. PySAM is used to validate |
| Layout rule | Winter-solstice, 9:00–15:00 | Fixed GCR, full 3D shading | Standard, conservative, simple |
| Backend | FastAPI | Flask, Django | Python plus automatic validation |
| AI | Tool-calling LLM plus OCR plus segmentation | Plain prompt, fine-tune | No invented numbers |
| Frontend | Vanilla JS | React, Vue | No build step, instant static hosting |

---

## Part 11. Business model, market and SDG

### 11.1 Business model (proposal to test, not facts)

| Plan | Price (proposed) | For |
|---|---|---|
| Per project | ৳1,500 | Small installers |
| Pro | ৳12,000 per month | Design teams |
| Enterprise | Custom | Large EPCs, banks, lenders |

Unit economics estimate: a design costs us under ৳150 in cloud and AI (to be measured). Path to scale: free pilots with 3 EPCs, reach more through SREDA's installer list and industry associations, then Chattogram EPZs, banks and lenders.

**Weak spots to prepare for:** prices are untested, and we have not yet interviewed EPCs. Say so, and say you plan 10 interviews.

### 11.2 Market facts used (secondary sources, check before quoting)

- Government rooftop target: 3,000 MW by Dec 2025. Installed rooftop capacity reported as about 418 MW by June 2026. Reports differ: about 213 to 418 MW depending on source and date.
- IEEFA reports that rising electricity tariffs are the main driver for industrial and commercial rooftop adoption.
- CPD reports 1,531 net-metered installations in 2025.

Sources: IEEFA "Rooftop Solar's Time to Shine in Bangladesh" (2025); CPD "Distributed Renewable Energy" (2026); Financial Express coverage of IEEFA.

### 11.3 SDG alignment

**SDG 7, Target 7.2:** "increase substantially the share of renewable energy in the global energy mix" by 2030. Our indicators: kWp of solar designed, MWh per year of clean energy, tonnes of CO₂ avoided. For CO₂ we need one published grid emission factor for Bangladesh (IEA or the national report to the UN climate convention). **We have not fixed a number. Look it up and cite it before quoting a CO₂ figure.**

---

## Part 12. Competition rules, compliance and the 10-day plan

### 12.1 Rules that matter (from the Aethermind 2026 rulebook)

| Rule | What it means for us |
|---|---|
| 5.3 and 3.2 | Before **11 Dec, 12:00 PM**, the public repo may hold only the static frontend mock-up and documentation. **No backend, database, API or AI code.** |
| 5.3 | Repo created on or after 25 Nov ✔ (ours: 27 Nov). Pre-written code uploaded during the build window = **disqualification** |
| 5.2 | Commits on **at least 8 of the 10 days**. Every member who writes code commits from **their own GitHub account** |
| 7.1 | Open-source licence (we added MIT) |
| 7.2 | List AI tools and outside services in the README (done). No basic AI wrappers |
| 1.3 | At least 2 members must attend Demo Day (21 Dec, BRAC University) in person |
| 4.1–4.3 | If in the Top 50: confirm and pay by **11 Dec 11:59 AM** (first 40 confirmed). Fees ৳1,500 (2 members), 2,000 (3), 2,500 (4), via bKash or bank, with the transaction ID in the Google Form |
| 6.3 | Demo Day scoring: **Working product 35%**, Business model 30%, AI integration 15%, SDG impact 10%, Presentation 10% |
| 6.1 | 20-minute slot: 8 min live demo, 5 min pitch, 5 min Q&A, 2 min transition |

### 12.2 The pre-built-code risk (read carefully)

The engine in `solar_designer/` and `lessons/` was written on 27 Nov – 1 Dec, outside the repo, as learning and validation work. Rule 5.3 bans uploading pre-written backend logic during the build window. **Do not copy those files into the repo.** Safe plan:
1. Ask the organisers (BUCC) in writing whether private research prototypes are allowed, and keep the reply.
2. Regardless of the answer, **re-write the engine inside the repo during 11–20 Dec**, using this document and the validation numbers as the specification. Commit small and often. The lessons become your reference, not your submission.
3. Mention honestly in the README that a research prototype existed.

### 12.3 10-day build plan (11 Dec 12:00 PM to 20 Dec 11:59 PM)

| Day | Goal | Done when |
|---|---|---|
| 1 | FastAPI skeleton, DB schema, project structure; each member pushes a first commit | `/health` works, commits from every account |
| 2 | Weather loader and energy engine, rewritten in the repo | Reproduces 6,978 kWh for the 5 kWp test (±1%) |
| 3 | Layout and tilt optimiser | 247 panels at 10°, 190 at 30° |
| 4 | Inverter sizing and the cost model | 100 kW chosen; table matches Part 5.3 |
| 5 | Connect the wizard to `/design`; show real results | Wizard → real roof plan |
| 6 | String check, financials (placeholder tariffs), proposal PDF | PDF downloads |
| 7 | AI: bill OCR and load parsing | Bill photo fills the 12 months |
| 8 | AI: assistant with tool calling and guardrails | No answer without a tool result |
| 9 | Stretch: roof detection or battery; deploy; load test | Public URL, no errors |
| 10 | Bug fixing, demo script, rehearsal | 8-minute demo runs end to end |
| 21 Dec | 10:00–12:30 polish only; **2:00 PM code freeze** | Final push before freeze |

---

## Part 13. Honest gaps (what is real and what is sample)

### 13.1 Real (computed by the engine)

Panel count (247), kWp (135.85), the tilt table, annual energy 181,442 kWh, monthly values, the inverter table for 80, 90, 100 and 136 kW, peak DC 109.2 kW, and the 5 kWp validation against SAM.

### 13.2 Sample or placeholder on the website

| Item | Status |
|---|---|
| Other projects in the list, dates, organisation, client names | Invented. Check that "Rahman Textiles" does not match a real company |
| **Performance ratio 79%** | **Wrong. The engine gives 74% (181,442 / (1,799 × 135.85)). Fix before judges rely on it** |
| 110 kW inverter row | Site shows 181,800 kWh. Engine gives 181,785 |
| SAM line on the factory chart | Scaled from the 5 kWp test, not a separate run |
| Strings and Financials screens | Placeholders |
| Wizard | Collects inputs but computes nothing |
| Ask Azimuth | Scripted |
| Prices (৳8,000/kW inverter, ৳12/kWh, 10 years) | Placeholders |
| Panel datasheet | "Typical 550 W", not a specific brand |

### 13.3 Model limits

Hourly data hides short clipping spikes; shading is only modelled between rows (no trees, buildings or roof clutter); soiling is a flat loss; no panel ageing; typical year only; SAM comparison checks the implementation, not a real plant; roof is rectangular; no real tariff yet.

---

## Part 14. Judge Q&A bank

**Problem and product**

1. **What does your product do, in one sentence?** It designs rooftop solar systems for factories (panels, tilt, inverter, energy) in minutes, using a validated physics engine, and it uses AI to read bills and explain results.
2. **Who is the customer?** Solar EPC companies. Their engineers use it daily. Factory owners benefit from a better design.
3. **Why is this a problem in Bangladesh?** The national rooftop target is large, installed capacity lags, and designs are still made by hand, which is slow and prone to oversizing.
4. **How is it different from Roddur AI?** Roddur AI estimates savings for property owners. We produce an engineering design (layout, inverter, soon strings and battery) and prove accuracy against NREL SAM.
5. **How is it different from Aurora Solar or PVsyst?** They are expensive and built for other markets. We target Bangladesh's tariffs, factory roofs, load-shedding backup, local prices and Bangla proposals.
6. **Is it just a calculator?** No. A calculator gives one number. We simulate every hour of a year, lay out the actual roof, and size equipment.

**Physics**

7. **What is kWp?** The panel's label power under lab conditions. kWh is the energy it makes over time.
8. **Where does your weather data come from?** PVGIS, the EU Joint Research Centre's free solar database. We use a Typical Meteorological Year of 8,760 hourly rows for the site.
9. **What is a TMY?** A year assembled from the most typical month of each calendar month across many years. PVGIS picks them with the ISO 15927-4 method.
10. **Why hourly and not monthly?** Heat, clipping, inverter efficiency and batteries all depend on the hour.
11. **How do you get light on a tilted panel?** Direct beam × cos(angle of incidence), plus sky diffuse from the Perez model, plus ground reflection with albedo 0.25.
12. **Why Perez?** Real skies are brighter near the sun and horizon. Perez models that. The simple model was about 3% low and Perez matches SAM.
13. **What is IAM?** Shallow-angle light bounces off the glass. Ignoring it made us about 3% too optimistic.
14. **How do you model temperature?** The Faiman model: cell temperature = air temperature + light ÷ (25 + 6.84 × wind). Power drops 0.35% per °C.
15. **What are system losses?** A bundle of about 14% for dust, wiring, mismatch, shading, ageing and downtime, taken from the PVWatts default.
16. **How does the inverter model work?** Efficiency depends on load. Output is capped at the rating, and the cap causes clipping.
17. **What is clipping and does it matter?** Lost energy when panels exceed the inverter. At 100 kW on our roof it is 0.01% per year.
18. **How do you know the sun position is right?** NREL's SPA algorithm, accurate to a fraction of a degree.

**Validation**

19. **How do you know your numbers are right?** We compared with NREL SAM through PySAM on a 5 kWp system: 0.0% yearly and within ±1.4% every month.
20. **Is that proof it matches a real plant?** No. It proves we implemented the model correctly. Real-plant data is the next validation.
21. **Did you find bugs?** Yes. Ten problems are logged in `ERRORS.md` (some bugs, some setup issues). For example, the sun position was 30 minutes off, and two errors cancelled in the yearly total.
22. **Is the SAM line on your factory chart a real SAM run?** It is the factory roof scaled by the ratios from the 5 kWp SAM run. We say so openly.

**Layout and design**

23. **How many panels fit on the roof?** The roof minus a 1 m setback, in rows spaced so no row shades the next on 21 Dec from 9:00 to 15:00. Our 40 × 25 m example fits 247 panels at 10°.
24. **Why 10° and not the "optimal" 30°?** 30° is best per panel, but it needs wider row gaps. On a limited roof, 10° fits 247 panels vs 190 and makes 23% more energy.
25. **Does that always hold?** It depends on the roof size and the shading rule. We compute it per roof.
26. **Why a 100 kW inverter for 136 kWp?** Panels peak at 109 kW (80% of label). 100 kW loses 0.01% to clipping and costs 26% less than 136 kW.
27. **Why might a bigger inverter make less energy?** At light loads it is less efficient.
28. **What do you not check yet?** String voltage limits, cables and protection, batteries and financials. These are planned.

**Technology**

29. **Why Python and pvlib?** pvlib is open source and peer-reviewed. Python also hosts the API and the AI tools.
30. **Why FastAPI?** Python, input validation, automatic API docs.
31. **Why is the website plain JavaScript?** No build step, instant static hosting for the Round 1 mock-up. The final app can move to a framework.
32. **Is the website calculating anything?** Not yet. It shows numbers produced by the engine. Live calculation comes with the API in the build window.

**AI**

33. **Where is the AI?** Bill reading (OCR), roof outline detection, and an assistant that explains designs by calling our engine.
34. **Is it just ChatGPT with a skin?** No. The model has no solar numbers of its own. It can only quote results returned by our engine's tools, and it shows which tool produced them.
35. **Do you train models?** Not for the core. The physics is deterministic. We use pre-trained models for OCR and roof segmentation.
36. **What if the AI is wrong?** Numbers never come from the AI. A wrong OCR value is shown to the user to confirm before it is used.

**Business and impact**

37. **How do you make money?** Software subscriptions and per-project fees from EPCs.
38. **What is the market size?** Government target of 3,000 MW rooftop. Installed capacity was about 418 MW by mid-2026 according to reports, so there is a large design gap. We plan EPC interviews to size willingness to pay.
39. **Why would an EPC pay?** It saves engineer hours per proposal and avoids oversized equipment.
40. **Which SDG?** SDG 7, Target 7.2: more renewable energy. We measure kWp designed, MWh per year, and CO₂ avoided.
41. **What is your biggest risk?** Getting real prices, tariffs and a real-plant validation. We plan to get them through EPC pilots.

**Rules and honesty**

42. **Is this an old project?** The website was built for Round 1. A research prototype of the physics existed, and the production code is being written in the build window. (Answer this honestly. Do not say "everything was built in 10 days" unless it is true.)
43. **Who wrote the code?** The team, with Claude Code as an AI assistant, listed in the README as the rules require.

---

## Appendix A. File map

```
solar-ai-project/
├── solar_designer/          the engine (local only, do not push before 11 Dec)
│   ├── energy.py            weather, sun, light, temperature, DC power, inverter
│   ├── layout.py            row pitch and panel fitting
│   └── components.py        panel datasheet
├── lessons/01..05_*.py      step-by-step scripts (Lessons 1-5), including SAM validation
├── data/                    cached PVGIS weather
├── outputs/                 charts
├── frontend/                the website (this is what is published)
├── pitch/                   pitch deck (.pptx and .pdf)
├── docs/ARCHITECTURE.md     this file
├── ROADMAP.md               lesson-by-lesson plan
└── ERRORS.md                bug log (E-001 to E-010)
```

## Appendix B. Commands

```bash
.venv/bin/python lessons/03_validate_against_sam.py     # SAM check
.venv/bin/python lessons/04_real_panels_and_roof.py     # layout and tilt table
.venv/bin/python lessons/05_inverter_sizing.py          # inverter table and chart
cd frontend && python3 -m http.server 8765              # run the website locally
```

## Appendix C. Cheat sheet of numbers

| Quantity | Value |
|---|---|
| Example roof | 40 m × 25 m, 1 m setback |
| Panel | typical 550 W, 2.278 × 1.134 m |
| Panels / size | 247 / 135.85 kWp at 10° |
| Annual energy | 181,442 kWh (1,336 kWh/kWp) |
| Performance ratio | 74% (the live site's "79%" is wrong) |
| Best tilt per roof / per panel | 10° / 30° |
| Gain of 10° over 30° | +23% (181,442 vs 147,570 kWh) |
| Peak DC power | 109.2 kW (80% of label) |
| Recommended inverter | 100 kW (DC/AC 1.36), 26% cheaper than 136 kW |
| SAM check (5 kWp) | −0.0% year, ±1.4% monthly |
| Dhaka weather (TMY) | GHI 1,651 / DNI 1,751 / DHI 579 kWh/m²/yr; mean 25.3 °C |
