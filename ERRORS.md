# Error Log

Every bug, wrong result or setup problem we hit, and what it taught us.
Newest at the bottom. Add an entry **every time** something goes wrong — even small things.

**Why keep this?** Judges and companies will ask "how do you know your numbers are right?"
This log is your proof that you checked, found problems and fixed them.

| Type | Meaning |
|---|---|
| 🛠️ Setup | Environment, install or tooling problem |
| 🐛 Bug | Code ran but gave a wrong result |
| 💥 Crash | Code stopped with an error message |
| 📊 Data | Problem in the input data itself |

---

## E-001 · 🛠️ Setup · "pandas not found" when running Lesson 1
- **Date:** 2026-11-27
- **Where:** `lessons/01_dhaka_5kw_yield.py`
- **Symptom:** `ModuleNotFoundError: No module named 'pandas'`
- **Cause:** The script was run with `pytorch-env`, which only has torch and numpy — not pandas or pvlib.
  The project's packages are installed in its own environment, `.venv`.
- **Fix:** Activate the project environment before running:
  `source .venv/bin/activate` (prompt shows `(.venv)`), then `python lessons/...`
- **Impact on results:** None (the script never ran).
- **Lesson learned:** One environment per project. Check which one is active before running anything.

## E-002 · 🐛 Bug + 📊 Data · Sun position calculated 30 minutes too early
- **Date:** 2026-11-27
- **Where:** `solar_designer/energy.py`, `lessons/01_dhaka_5kw_yield.py`
- **Symptom:** Lesson 2 said South-East (135°) beats South (180°) by 1.3%. Physics says south should win
  in Bangladesh, so this was suspicious.
- **How we found it:** Looked at the raw weather file. At `01:00 UTC` (= 07:00 Dhaka time) on 1 January it
  showed 108 W/m² of sunlight — but the sun has barely risen at 07:00 in January.
- **Cause:** Each weather row is sunlight **averaged over a whole hour** (07:00–08:00) but labelled with the
  hour's **start**. We calculated the sun's position at 07:00 instead of the middle of the hour, 07:30.
  So morning sunlight was paired with a too-low sun → east-facing panels looked too good.
- **Fix:** Calculate the sun position at `timestamp + 30 minutes`.
- **Tested:** Compared shifts of −30, 0 and +30 minutes. Only +30 makes South the best direction.
- **Impact on results:**
  | Result | Before | After |
  |---|---|---|
  | Lesson 1 annual energy (5 kWp, 23°, south) | 6,868 kWh | 6,986 kWh (+1.7%) |
  | Specific yield | 1,374 kWh/kWp | 1,397 kWh/kWp |
  | Best direction (Lesson 2) | South-East | South ✔ |
- **Lesson learned:** When a result surprises you, check the raw data before believing it.
  Always know what a timestamp means: instant, start of period, or end of period?
- **Confirmed (2026-11-29):** PVGIS's own metadata for this file says `"irradiance_time_offset": 0.5`,
  i.e. the sunlight belongs to the middle of the hour — exactly our +30 min fix.
- **Still to verify:** Compare with NREL SAM in Lesson 3.

## E-003 · 🐛 Bug · Two simplifications hid each other — monthly results off by up to ±6%
- **Date:** 2026-11-30
- **Where:** `solar_designer/energy.py` (found by `lessons/03_validate_against_sam.py`)
- **Symptom:** Yearly total matched SAM within 0.1% — looked perfect. But month by month we were
  up to 5.7% too HIGH in the monsoon and up to 3.7% too LOW in winter.
- **Cause:** Two errors in opposite directions cancelled out over the year:
  1. **Isotropic sky model** assumes the whole sky is equally bright → ~3% too little sunlight on the
     panel (1,826 vs SAM's 1,870 kWh/m²/yr). Real skies are brighter near the sun and horizon.
  2. **No reflection loss (IAM):** light hitting the glass at a shallow angle partly bounces off.
     We ignored this → ~3% too much power.
- **Fix:** Use the **Perez** sky model (same as SAM/PVsyst) and add **reflection loss** (`pvlib.iam`).
- **Tested:** Every month now within ±1.4% of SAM; year −0.0%.
- **Impact on results:**
  | Result | Before | After |
  |---|---|---|
  | Worst month vs SAM | +5.7% (Jun) | +1.4% (Jun) |
  | Year vs SAM | +0.1% | −0.0% |
  | Lesson 2 best tilt | 25° | 30° (25–30° differ by under 0.1%) |
  | Lesson 2 west-facing loss | −15.7% | −20.4% |
- **Lesson learned:** A matching TOTAL can hide errors. Always compare month by month (or hour by hour).
  Note: `lessons/01_dhaka_5kw_yield.py` stays on the simple models on purpose, as a teaching version.

## E-004 · 🛠️ Setup · "Command 'python' not found"
- **Date:** 2026-11-30
- **Where:** running `python lessons/03_validate_against_sam.py` without the project environment active
- **Symptom:** `Command 'python' not found, did you mean: command 'python3'`
- **Cause:** Ubuntu only has `python3`. The plain `python` command exists only *inside* an activated
  `.venv`. Activation lasts for one terminal window only, and `!` commands in Claude run in a fresh shell.
- **Fix:** Either activate first (`source .venv/bin/activate`), or call the project's Python directly:
  `.venv/bin/python lessons/03_validate_against_sam.py` (works everywhere, no activation needed).
- **Impact on results:** None.
- **Lesson learned:** When in doubt, use `.venv/bin/python` — it always picks the right environment.

## E-005 · 🐛 Bug · "No-limit" inverter reference was wrong → negative clipping
- **Date:** 2026-12-01
- **Where:** first version of `lessons/05_inverter_sizing.py`
- **Symptom:** Clipped energy came out **negative** (−156,000 kWh, −696%), and the array's peak looked
  like only 34% of its rating. Impossible: you can't throw away negative energy.
- **Cause:** To get "energy without clipping" we simulated a giant 10,000 kW inverter. But an inverter's
  efficiency collapses when it runs at a tiny fraction of its size (here ~1%). So the "reference" lost
  most of the energy, instead of being the upper limit.
- **Fix:** Split the engine into `simulate_dc_power()` + `inverter_ac()`. Clipped energy is now the SAME
  inverter's output with vs without its cap (`limit=False`), so only the cap differs.
- **Tested:** New `inverter_ac()` matches `pvlib.inverter.pvwatts` exactly (0.0 W difference); Lesson 3
  still matches SAM (−0.0%).
- **Impact on results:** Lesson 5 only (not published before the fix). Peak DC is 80% of rating, not 34%.
- **Lesson learned:** A "reference" case must change only ONE thing. A sanity check (no negative
  energy, peak below rating) catches nonsense immediately.

## E-006 · 🐛 Bug · Chart line drawn back to the start (time-zone wrap)
- **Date:** 2026-12-01
- **Where:** clipping chart in `lessons/05_inverter_sizing.py`
- **Symptom:** A stray flat line along 0 kW across the whole day; title said "sunniest hour".
- **Cause:** A UTC calendar day becomes 06:00 → 05:59 the next morning in Dhaka time, so hours 0–5 came
  AFTER hour 23 and matplotlib joined the points in that order.
- **Fix:** Sort by local hour before plotting; corrected the title to "sunniest day".
- **Impact on results:** Chart only; no numbers changed.
- **Lesson learned:** After converting time zones, re-sort.

## E-007 · 🐛 Bug · Floating Ask button covered the wizard's Continue button (mobile)
- **Date:** 2026-12-01
- **Where:** `frontend/styles.css`, `frontend/app.js` (New project wizard at 375px)
- **Symptom:** On `#new`, the square Ask Suryo button sat on top of the sticky Continue button.
- **Cause:** Both are fixed to the bottom-right, above the tab bar.
- **Fix:** The floating button is hidden while the wizard is open (`html.is-wizard`). Ask Suryo is also an item in the More sheet.
- **Impact:** Prototype UI only. No numbers.
- **Lesson learned:** Check every fixed bottom element together on every route, not one at a time.

## E-008 · 🐛 Bug · Sheet counter read "/ 09" after adding the wizard route
- **Date:** 2026-12-01
- **Where:** `frontend/app.js`, `setSheetNo()`
- **Symptom:** Top bar showed "SHEET 01 / 09" instead of "/ 08".
- **Cause:** `#new` was added to `ROUTES`, and the total was taken from `ROUTES.length`.
- **Fix:** The total is `ROUTES.length - 1`, because the wizard is not one of the eight drawing sheets.
- **Impact:** Label only.
- **Lesson learned:** When a route is added that is not a sheet, keep the sheet count separate from the route list.

## E-009 · 🐛 Bug · Mobile top bar: "NEW PROJECT" label ran into the DRAFT tag
- **Date:** 2026-12-01
- **Where:** `frontend/styles.css`, mobile `.m-sheet`
- **Symptom:** The sheet label overlapped the Draft tag at 375px.
- **Cause:** The label had no `min-width: 0` or ellipsis, so it did not shrink.
- **Fix:** `min-width: 0; overflow: hidden; text-overflow: ellipsis` on the label; the tag is `flex: 0 0 auto`.
- **Impact:** Layout only.
- **Lesson learned:** Long labels in a flex row need `min-width: 0` and an ellipsis.

## E-010 · 💥 Crash · Rename broke JavaScript ("Suryo" -> "Azimuth AI")
- **Date:** 2026-12-01
- **Where:** `frontend/app.js`, `wizard.js`, `assistant.js`
- **Symptom:** `SyntaxError: Unexpected identifier 'AI'` from `node --check`.
- **Cause:** A blind find-and-replace also renamed code names (`window.Suryo`, `SuryoWizard`) to `window.Azimuth AI` — a space is not allowed in a JS name.
- **Fix:** Code names use `Azimuth` (no space); only visible text says "Azimuth AI". Re-checked all 3 files.
- **Impact on results:** None (caught before running in the browser).
- **Lesson learned:** Rename display text and code identifiers separately; syntax-check right after.

## E-011 · 📊 Data · Website shows numbers that did not come from the engine
- **Date:** 2026-12-09
- **Where:** `frontend/app.js` (Energy screen, Inverter table); found while writing `docs/ARCHITECTURE.md`
- **Symptom:** Energy screen says **Performance ratio 79%**. Recomputing from the engine:
  181,442 kWh / (1,799 kWh/m² POA × 135.85 kWp) = **74.3%**. Inverter table row 110 kW shows 181,800 kWh;
  the engine gives 181,785 kWh.
- **Cause:** Both values were typed into my design spec (DESIGN_SPEC.md) as plausible sample numbers instead of
  being computed, and the build copied them.
- **Fix:** Applied 2026-12-09 in `frontend/app.js` (79 -> 74 in two places; 110 kW row now 181,785 kWh, DC/AC 1.23).
  Pushed to main and gh-pages (commit ca1daff); live site checked.
- **Impact on results:** Website only. Engine numbers unchanged.
- **Lesson learned:** Every number on a screen must be computed by the engine or labelled as a sample. Add a check:
  recompute all displayed numbers from the engine before each release.

## E-012 · 💥 Crash · Cable picker chose a size with no price (2.5 mm²)
- **Date:** 2026-12-09
- **Where:** `lessons/07_cable_sizing.py`, `solar_designer/electrical.py`
- **Symptom:** `KeyError: 2.5` when pricing the DC cable.
- **Cause:** The current-rating table started at 2.5 mm², the shortest string met both rules with it, but the price list
  starts at 4 mm². In practice 4 mm² is the usual minimum for PV string cable anyway.
- **Fix:** Table now starts at 4 mm².
- **Impact on results:** None (crash before any result).
- **Lesson learned:** Every option a chooser can pick must exist in every table that uses it.

## E-013 · 🐛 Bug · NaN at sunrise hours broke the battery model (and slightly the bill)
- **Date:** 2026-12-09
- **Where:** `solar_designer/energy.py` (found by `lessons/11_battery_backup.py`)
- **Symptom:** A 50 kWh battery "recharged" **169,306 kWh/yr** from the grid — 25 times what it could ever discharge.
- **How we found it:** Sanity check: the battery delivers ~6,300 kWh/yr, so recharge must be ~6,600. Printed the hours around
  the first huge value: solar power was `NaN` (not a number) at 06:00 local.
- **Cause:** In 186 sunrise/sunset hours the sun is just below the horizon; the Perez sky model returns NaN. Yearly sums skip
  NaN (so Lessons 1–6 were unaffected), but in the battery loop NaN spread, and Python's `min(25, NaN)` returns 25.
  The energy balance also lost those hours from the import total.
- **Fix:** `irr.fillna(0)` in the engine (those 186 hours have zero sunlight in the data, so nothing is lost).
- **Tested:** Lesson 3 still −0.0 % vs SAM; Lessons 4–5 unchanged; no NaN left.
- **Impact on results:**
  | Result | Before | After |
  |---|---|---|
  | Battery grid recharge | 169,306 kWh/yr | 6,570 kWh/yr |
  | Grid import (Lesson 10) | 563,833 kWh | 570,626 kWh |
  | Year-1 bill saving (Lesson 13) | ৳2,169,624 | ৳2,091,715 |
  | NPV (Lesson 14) | ৳16.34M | ৳15.48M |
- **Lesson learned:** Check for NaN after every model step. A sum hides NaN; a loop multiplies it.

## E-014 · 💥 Crash · API could not send numpy values as JSON
- **Date:** 2026-12-09
- **Where:** `solar_designer/design.py` via `api/main.py` (found by `tests/test_design.py::test_api`)
- **Symptom:** `ValueError: [TypeError("'numpy.bool' object is not iterable") ...]` when FastAPI encoded the response.
- **Cause:** Some results were numpy types (`numpy.bool_` from comparisons, numpy floats). JSON only knows plain Python values.
- **Fix:** `_jsonable()` converts the whole result (numpy bool/int/float → Python; NaN → null) before returning.
- **Impact on results:** None (the engine tests already passed; only the web response failed).
- **Lesson learned:** At a boundary (API, file, browser), convert to plain types and test the boundary itself.

## E-015 · 🐛 Bug · Browser kept running old JavaScript after an update
- **Date:** 2026-12-09
- **Where:** `frontend/index.html` (found while testing the live assistant)
- **Symptom:** The chat still said "The live assistant arrives after Round 1" and never called `/api/assistant`, although
  the file on disk was new. (The API server also had to be restarted: it does not reload code by itself.)
- **Cause:** The browser cached `assistant.js`; the page URL changed but the script URL did not.
- **Fix:** Script and style links carry a version (`app.js?v=5`). Bump the number whenever a frontend file changes.
  Restart `uvicorn` after backend changes (or run it with `--reload` while developing).
- **Impact on results:** None (test only).
- **Lesson learned:** When a fix "does nothing", first check the running code is the new code.

## E-016 · 🐛 Bug · 3D view hijacked page scrolling
- **Date:** 2026-12-09
- **Where:** `frontend/client-3d.js`
- **Symptom:** Scrolling down the client page over the 3D model zoomed the model instead of moving the page.
- **Cause:** OrbitControls zooms on every mouse-wheel event over the canvas.
- **Fix:** Zoom is off until the user clicks/touches the model; it turns off again when the pointer leaves.
- **Impact on results:** None (usability).
- **Lesson learned:** Embedded 3D/maps on long pages must not capture the scroll wheel by default.

## E-017 · 🐛 Bug · Chatbot hung for over a minute (busy Gemini model)
- **Date:** 2026-12-09
- **Where:** `api/ai.py`
- **Symptom:** `/api/assistant` did not answer within 60 s.
- **How we found it:** A direct one-line Gemini call returned `503 UNAVAILABLE: This model is currently experiencing high
  demand`; the SDK's default retries kept waiting. `gemini-flash-latest` and `gemini-3.8-flash` timed out,
  `gemini-2.5-flash` was retired (404) for this key, `gemini-3.5-flash` answered in 1.5 s.
- **Fix:** 25 s time limit and one attempt per model; on 404/429/5xx/timeout, move to the next model
  (`gemini-3.5-flash` → `gemini-flash-latest` → `gemini-3.8-flash` → `gemini-3.5-flash-lite`). Default model `gemini-3.5-flash`.
- **Tested:** Two questions answered in ~5 s each with engine numbers (tools used: get_design_section, run_what_if).
- **Lesson learned:** Every call to an outside service needs a time limit and a plan B.

## E-018 · 📊 Data · OpenStreetMap servers slow or broken
- **Date:** 2026-12-09
- **Where:** `api/site.py`
- **Symptom:** The main Overpass server took 26–60 s or timed out; two mirrors answered with an HTML error page
  ("open64: No such file ... osm3s_osm_base") instead of data.
- **Fix:** Try the servers in turn, accept only JSON answers, 45 s limit each; if no building is found, fall back to
  Gemini tracing the roof on the satellite image. The wizard says detection can take up to a minute.
- **Impact on results:** None; slow detection only.
- **Lesson learned:** Free public APIs are best-effort. Validate the response type, not just the HTTP status.

---

## Template (copy for the next error)

```
## E-00X · TYPE · Short title
- **Date:**
- **Where:** file / lesson
- **Symptom:** what you saw (paste the error message)
- **Cause:**
- **Fix:**
- **Impact on results:** which numbers changed, before → after
- **Lesson learned:**
```
