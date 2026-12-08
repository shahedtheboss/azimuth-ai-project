# Frontend prototype — design spec (Round 1, AETHERMIND)

Rule from the competition: the repo before 11 Dec may hold ONLY a static frontend mockup + docs.
So: plain HTML/CSS/vanilla JS, hard-coded sample data, no backend, no AI code, no build step.
Deployable as-is to GitHub Pages / Netlify.

## Product
Working name **"Suryo"**, tagline "Rooftop solar design for EPC teams".
B2B design tool for solar installers (EPCs) in Bangladesh: site → layout → inverter → strings → financials → proposal.

## Look: "engineering software", NOT AI-startup
Reference feel: PVsyst / Aurora / Linear / Figma-era SaaS. Dense, calm, tabular.
- NO gradients, NO glow, NO glassmorphism, NO emoji, NO "✨ AI-powered" copy, NO hero with big blobs, NO purple.
- Light theme. Background #F6F7F9, surfaces #FFFFFF, borders #E3E6EA (1px), text #16191D, muted #5B6470.
- One accent: deep amber #C2620A (solar, but serious). Accent-soft #FBF1E6. Success #1F7A4D, warning #A15C00, danger #B42318.
- Font: "Inter" (Google Fonts) 14px base; numbers use `font-variant-numeric: tabular-nums`. Mono "JetBrains Mono" for IDs/values in tables.
- Radius 6px. Shadows: none, or 0 1px 2px rgba(0,0,0,.04). Spacing on 4px grid.
- Icons: inline simple SVG line icons (1.5px stroke), or none. Keep them minimal.
- Copy is plain and specific ("Inverter sizing", "DC/AC ratio 1.36"), units always shown, BDT as "৳".

## Layout (app shell)
- Left sidebar 232px: logo wordmark "Suryo" (text only + small square mark), project switcher, nav:
  Projects, Site, Layout, Energy, Inverter, Strings, Financials, Proposal. Bottom: "Docs", user initials avatar "SA", org "Demo EPC Ltd."
- Top bar: breadcrumb "Projects / Rahman Textiles – Gazipur Roof A", status pill "Draft", buttons "Share" (secondary) and "Export proposal" (primary).
- Single-page app: nav switches sections via hash (#site, #layout …). Mobile: sidebar collapses to top menu button.

## Screens (sample data — use exactly these numbers, they come from our validated engine)
1. **Projects** – table: name, client, location, size kWp, yield, status, updated.
   Rows: Rahman Textiles – Gazipur Roof A (135.9 kWp, Draft); Karim Garments – Ashulia (220.0 kWp, In review);
   Meghna Cold Storage – Narayanganj (84.7 kWp, Approved); Dhaka 5 kW Residential Demo (5.0 kWp, Approved).
2. **Site** – form-like summary: lat 23.81, lon 90.41, roof 40 m × 25 m = 1,000 m², setback 1.0 m,
   weather source "PVGIS-ERA5 TMY (2005–2023)", albedo 0.25. Right: a static SVG roof plan placeholder (grey rectangle, north arrow).
3. **Layout** – SVG top view of roof with panel rows drawn (13 rows × 19 panels = 247 panels, tilt 10°, row pitch shown).
   A tilt comparison table: tilt | panels | kWp | kWh/kWp | kWh/yr:
   0°: 285 | 156.8 | 1,232 | 193,100 ; 5°: 266 | 146.3 | 1,281 | 187,400 ; 10°: 247 | 135.9 | 1,336 | 181,442 (selected, highlighted row) ;
   15°: 209 | 115.0 | 1,373 | 157,900 ; 20°: 190 | 104.5 | 1,396 | 145,900 ; 30°: 171 | 94.1 | 1,412 | 132,800.
   Callout box (neutral, left amber border): "Best per panel is 30°, best per roof is 10°: +23% annual energy on this roof." Note under 0°: "Not recommended: soiling and water pooling."
4. **Energy** – KPI tiles: Annual yield 181,442 kWh; Specific yield 1,336 kWh/kWp; Performance ratio 79%; Validated vs NREL SAM: −0.0% (year), ±1.4% max monthly.
   Monthly bar chart (inline SVG, single amber color, gridlines, labels) — use: Jan 13.9, Feb 15.0, Mar 17.6, Apr 17.8, May 17.2, Jun 13.4, Jul 13.0, Aug 13.8, Sep 13.2, Oct 15.1, Nov 14.6, Dec 13.6 (MWh).
5. **Inverter** – table of options: size | DC/AC | kWh/yr | clipped % | 10-yr cost:
   80 kW 1.70 178,589 1.83% ৳1,040,355; 90 kW 1.51 181,321 0.33% ৳792,594; 100 kW 1.36 181,854 0.01% ৳802,445 (Recommended badge);
   110 kW 1.24 181,800 0.00% ৳880,000; 136 kW 1.00 181,439 0.00% ৳1,088,000.
   Note: "Peak DC is 109.2 kW (80% of nameplate). 90 kW is cheapest on paper; 100 kW chosen because hourly data under-reports short clipping."
6. **Strings** – mark as "In progress" state: show planned checks (Voc at coldest morning vs inverter max 1,100 V, Vmp at hottest vs MPPT window) with empty/greyed values and a small "Coming in next release" label. Panel datasheet card: 550 W mono PERC, Voc 49.9 V, Vmp 41.9 V, Isc 14.0 A, Imp 13.13 A, γ −0.35 %/°C.
7. **Financials** – placeholder-but-realistic: CAPEX, payback, NPV, LCOE tiles with values shown as "—" and a banner "Tariff and price data pending (BERC / supplier quotes)". Assumption table (editable-looking inputs, disabled).
8. **Proposal** – A4-like preview card: client, system summary, key numbers, signature lines. "Export PDF" button (does nothing / shows toast "Export available after Round 2").

## Behaviour
- Hash routing, active nav state, sidebar on mobile, tables scroll horizontally inside their card on narrow screens.
- Clicking a project row opens #site. Toast component for unimplemented actions.
- Footer-less. Page title "Suryo — Solar design for EPCs".
