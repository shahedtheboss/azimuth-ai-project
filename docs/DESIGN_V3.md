# v3 changes (on top of DESIGN_V2.md)

## 1. Background: remove the square drafting grid
Replace it with **topographic contour lines**, like a site-survey map. This fits the solar/site theme and is not a grid.
- Make one inline SVG (data URI in CSS, or a fixed `<svg>` behind `.main`) with about 8 smooth, wavy, closed contour paths.
  Draw them as concentric irregular loops offset from a point near the top-right.
  Stroke `--hair` (#D8D3C6), 1px, no fill, opacity .55.
- `position: fixed`, covers the viewport behind the content, `pointer-events: none`.
- Also add a very soft warm radial "sun" glow at the top-right: `radial-gradient(circle at 92% -10%, rgba(232,89,12,.10), transparent 45%)` on the paper colour.
- Cards stay solid `--sheet`, so the contours only show in the gutters.
- On mobile, the contours are scaled down and placed only at the top (height 320px) so they don't distract while scrolling.

## 2. Hover and interaction animations (all 150–220ms, cubic-bezier(.2,.7,.2,1); all disabled under prefers-reduced-motion)
- **Cards:** on hover, the corner registration marks slide outward 3px and turn `--sun`.
  Also an 'offset shadow': `box-shadow: 4px 4px 0 var(--ink)` and `translate(-2px,-2px)`. Applies only to clickable cards / KPI tiles.
- **Primary button:** the orange left bar grows to full width as a background fill (`::before` scaleX 0→1 from the left). The text turns ink, and the arrow → moves 4px right.
- **Secondary button:** an ink fill wipes in from the bottom.
- **Sidebar nav:** the number turns orange; a 2px orange underline grows under the label; the item shifts right 4px.
- **Table rows:** a 3px orange left bar grows in height (scaleY), the background turns `--paper`, and the first cell shifts right 4px.
- **Chart bars (Energy):** the hovered bar turns `--sun`, others fade to opacity .35. A small mono tooltip box (ink background, paper text) appears above the bar with "MAR · 18.8 MWh". Use mouseenter, and touch/tap on mobile.
- **Layout drawing:** hovering a panel row highlights that row (orange outline) and shows "ROW n · 19 MODULES · 10.45 kWp".
- **Inverter curve:** hovering a marker shows its kW and 10-yr cost in a tooltip.
- **Sun-path:** hovering an arc thickens it and shows its date label.
- **Status tags:** the small square pulses once on hover.

## 3. Mobile first (most important) — test at 375×812 and 390×844
- **Navigation:** on mobile (<860px), hide the sidebar completely. Use:
  (a) a compact sticky top bar, 52px high: the "AZIMUTH AI" wordmark plus the current sheet "04/08 ENERGY", and a menu button on the right;
  (b) a fixed **bottom tab bar**, 64px plus `env(safe-area-inset-bottom)`, with 5 items: Projects, Layout, Energy, Inverter, More.
      Each item is a small line icon drawn in SVG (simple geometric shapes, not generic icon fonts) plus a mono 9px label, with an orange top bar on the active item.
      "More" opens a **bottom sheet** (it slides up, has a drag-handle bar and an ink scrim) listing Site, Strings, Financials, Proposal and the title block.
  Remove the off-canvas left sidebar on mobile.
- Add `padding-bottom` to the content so the tab bar never covers it.
- Top-bar action buttons (Share/Export) move into the sheet on mobile; keep only the Draft tag visible.
- Page title 24px. KPI tiles in a 2-column grid; KPI number 32px.
- **Tables to cards:** on <600px, each table row becomes a stacked card: the first column is the bold title, and other columns are `label: value` pairs in a 2-col mini grid (use data-label attributes on td). The selected/recommended row keeps the orange left bar.
- Charts: SVGs use viewBox with width 100%. On mobile, the monthly chart uses single-letter month labels (J F M …), and value labels show only for the best month.
  The Layout drawing hides the side dimension text if it would be cramped; the drawing is still fully visible with no horizontal scroll.
- Tap targets are at least 44px. `-webkit-tap-highlight-color: transparent`; use `:active` states (scale .98) instead of hover on touch devices (`@media (hover: none)`).
- Momentum scrolling, no fixed-height containers, no page horizontal scroll (verify document.documentElement.scrollWidth == innerWidth on every screen).
- `<meta name="theme-color" content="#121417">`.

## 4. Data fix
The Energy chart's dashed "NREL SAM" line must use these values (MWh, Jan–Dec), not a copy of ours:
17.0, 16.0, 18.8, 18.3, 15.8, 11.9, 12.7, 11.8, 12.6, 15.2, 15.7, 15.5
Legend text: "NREL SAM (monthly ratios from validation run)".
