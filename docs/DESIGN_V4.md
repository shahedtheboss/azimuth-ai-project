# v4: solar-panel theme (dark by default, with a light toggle), New Project wizard, scripted assistant

Builds on V2/V3: keep the fonts, square shapes, corner marks, hover animations, mobile tab bar, all screens and all data.

## 1. Colour theme: "PV module"
The idea: the dark mode looks like a monocrystalline panel (deep blue-black cells, thin silver busbars, aluminium frame), and amber is the sunlight.

Put the tokens on `:root[data-theme="dark"]` (the default) and `:root[data-theme="light"]`. Replace every hard-coded colour with a token.

| token | dark (default) | light |
|---|---|---|
| --bg | #070D18 | #EEF1F5 |
| --sheet (cards) | #0D1828 | #FFFFFF |
| --sheet-2 (inputs, hover) | #132238 | #F4F6F9 |
| --ink (text) | #E6ECF3 | #0B1626 |
| --ink-2 (muted) | #8A9BB2 | #4E5D72 |
| --line (structural 1px) | #2A3B55 | #0B1626 |
| --hair | #1A2A40 | #D5DCE5 |
| --frame (aluminium accents, the busbar lines) | #9AA7B8 | #8995A6 |
| --sun (primary accent) | #F5A524 | #D9820B |
| --sun-soft | rgba(245,165,36,.12) | #FDF0DA |
| --cell (secondary accent, silicon blue) | #2F6FD6 | #1F55B5 |
| --ok #3FB97A / #1F7A4D, --warn #E0A33A / #A15C00, --bad #F0625A / #B42318 |

- Sidebar: in dark mode it is darker than the background (#050A13). In light mode it is #0B1626 with light text, so it stays dark in both.
- Primary button: `--sun` background with #0B1626 text (in both themes). The hover sweep fills `--ink`, and the text turns the background colour.
- Charts: the bars are `--cell`, the best month is `--sun`, and the SAM line is `--frame` dashed.
- Layout drawing: the panels are filled `--cell` at 35% opacity, with a `--frame` outline and one thin busbar line across each panel. This looks like real modules.

**Background (replaces the contour lines):** a very faint **PV cell grid** in dark mode.
Make a repeating SVG pattern of a 6×10 cell module: small rounded-corner squares about 22px across, outlined in `--hair`, with a tiny diamond gap at the corners (as on mono PERC cells) and thin silver busbar lines at 6% opacity.
Fade it with a mask from the top-right (`mask-image: radial-gradient(circle at 85% 0%, black, transparent 60%)`), so it shows only in one corner and is subtle.
Keep the amber sun glow at the top right. In light mode, use the same pattern at lower opacity.

**Theme toggle:** a square icon button in the top bar (desktop and mobile), showing a sun icon in dark mode and a moon icon in light mode (simple SVG line drawings).
Clicking it sets `data-theme` on `<html>` and saves the choice in localStorage (wrap it in try/catch). The default is always dark, ignoring the OS setting.
Animate the change: colours transition over 250ms. Also put a theme switch row in the mobile "More" sheet, and update the `meta theme-color`.

## 2. New Project wizard (front end only, no calculation)
Entry points: a primary "+ New project" button on the Projects screen, plus a "New" item in the More sheet. Route: `#new`, with steps 1–5.
Layout: a step rail across the top (01 SITE · 02 ROOF · 03 LOAD · 04 GOALS · 05 REVIEW). Each step number is a square that fills `--sun` when done.
Back / Continue buttons sit at the bottom; on mobile they form a sticky footer above the tab bar. Validate required fields with inline mono error text. Keep the state in a JS object, so values persist between steps.

1. **SITE:** project name, client company, an address search input, and a Leaflet map (Leaflet 1.9.4 from cdnjs.cloudflare.com, with Esri World Imagery tiles:
   `https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}`) centred on Dhaka 23.81, 90.41, zoom 12.
   Tapping the map drops a pin and fills the read-only lat/lon fields. The search box itself is fake: pressing Enter just recentres to Gazipur 23.99, 90.42 and shows a toast "Geocoding available in Round 2".
   Then a utility select (DESCO, DPDC, BREB/PBS, NESCO, WZPDCL) and a district select.
2. **ROOF:** a segmented control with "Enter dimensions" | "Trace on map".
   - Dimensions: length N–S (m), width E–W (m), roof type (Flat RCC / Metal shed / Other), height (storeys), setback (m, default 1.0), and an obstacles list (add rows: type, size).
     Show a live mini SVG preview of the rectangle with dimensions as the user types.
   - Trace: the map zoomed to the pin (zoom 19). The user taps corners to make a polygon (Leaflet polyline/polygon) and gets an "Undo point" / "Clear" pair.
     Show the area in m², computed from the polygon with a simple spherical approximation (this is UI geometry, not an engine).
3. **LOAD:** sanctioned load (kW), tariff category select (LT-A residential, LT-C commercial, MT industrial, HT industrial), and a 12-month table of bill inputs, with a toggle between kWh and ৳.
   Add an "Upload bill photo" drop zone: it accepts an image, shows a thumbnail, and shows the toast "Bill reading by AI available after Round 1". Also a daytime usage % slider and a "Has diesel generator" checkbox.
   Show a small live bar chart of the 12 entered months.
4. **GOALS:** a choice card group with Net metering / Self-consumption / Backup priority. Then budget (৳ lakh), battery backup hours (0, 2, 4, 8 segmented), target payback (years) slider, and panel preference (Any / Tier-1 mono PERC / TOPCon).
5. **REVIEW:** a summary sheet in the title-block style with all the inputs, plus the "Generate design →" primary button.
   On click, show a 2.5s staged progress list (Fetching weather data… / Fitting panels… / Simulating 8,760 hours… / Sizing inverter…), each line ticking ✓ in turn, then navigate to `#layout`.
   Add a small note: "Prototype: shows sample design (Rahman Textiles)".

## 3. "Ask Azimuth" assistant panel (scripted, NO real AI)
- Desktop: a right-side drawer, 380px, toggled from a top-bar button labelled "Ask Azimuth" with a small sun-spark glyph. Mobile: a full-height bottom sheet opened from a floating square button above the tab bar.
- Its header reads "ASK AZIMUTH" plus a mono note "Prototype: answers are scripted. Numbers come from the design engine, not the language model." Make it honest.
- Messages: user bubbles are square with a `--sheet-2` background on the right. Assistant messages sit on the left with a 2px `--sun` left border and no bubble.
  Assistant answers can include a small inline "data card" (a mini table) and a "source" chip such as "ENGINE · LAYOUT v1".
- Suggested-question chips: tapping one sends it, shows a typing indicator (three square dots) for 900ms, then reveals the answer word by word over about 1s.
  1. "Why 10° tilt instead of 30°?" → explain that more panels fit at low tilt; data card: 10° 247 panels 181,442 kWh vs 30° 190 panels 147,570 kWh (+23%).
  2. "Is a 100 kW inverter enough?" → peak DC 109.2 kW, clipping 0.01%, 10-yr cost ৳802,445 vs ৳1,088,000 for 136 kW.
  3. "Which month produces the least?" → August 12.0 MWh, monsoon cloud; March best 18.8 MWh.
  4. "How accurate is this?" → validated against NREL SAM: −0.0% per year, within ±1.4% every month.
  5. "Write a proposal summary in Bangla" → a short Bangla paragraph summarising: 135.8 kWp, 247 panels, 181,442 kWh/yr, 100 kW inverter.
- Free-typed questions get: "In this prototype I can only answer the suggested questions. The live assistant arrives after Round 1."
- The panel is context-aware in a light way: the suggested chips shown first depend on the current route (layout → Q1, inverter → Q2, energy → Q3/Q4, proposal → Q5).

## 4. Mobile
All of the above must work at 375px: the wizard steps scroll, the map is 260px tall, inputs are 16px font (no iOS zoom), there is no horizontal page scroll, and the assistant sheet respects the safe area. The tab bar stays.
