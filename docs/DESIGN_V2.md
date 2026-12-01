# Visual redesign v2: "Survey drawing"

Goal: memorable and impressive, but looking like a tool made by engineers, not a generic AI/SaaS template.
Concept: **engineering drawing sheet + industrial signage**. Think of a site-survey blueprint, a datasheet and a power-plant control-room label.
Keep all screens, data, routing and JS behaviour. This is a restyle plus a few new visual elements.

## Kill list (do not use)
Inter, Roboto, Poppins, Space Grotesk, system-ui fonts; pill buttons; 6–12px rounded cards; soft drop shadows;
gradients; emoji; purple or blue accents; generic outline icons in every button; "badge" pills with pastel fills.

## Type (Google Fonts)
- Display and headings: **"Archivo"** with variable width `font-stretch: 62%–125%`. Load with `family=Archivo:wdth,wght@62..125,400..800`.
  - Page titles: Archivo, `font-stretch: 112%`, weight 800, 30px, uppercase, letter-spacing -0.01em.
  - KPI numbers: Archivo, `font-stretch: 75%` (condensed), weight 700, 44–56px, tabular-nums.
- Body: **"Public Sans"**, 14px, weight 400/600.
- Data, labels and IDs: **"IBM Plex Mono"**, 11–12px. Small labels uppercase, letter-spacing 0.08em.

## Colour tokens (:root)
- `--paper: #F3F0E8` (warm drafting paper, page background)
- `--sheet: #FBFAF6` (cards)
- `--ink: #121417`
- `--ink-2: #4A4F57`
- `--line: #121417` (1px structural lines are INK, not grey: this is the key look)
- `--hair: #D8D3C6` (inner hairlines, grid)
- `--sun: #E8590C` (signal orange: primary accent, used sparingly)
- `--sun-soft: #FCE3D3`
- `--ok: #2F6B3A`
- `--warn: #B7791F`
- `--bad: #B3261E`
- Sidebar: `--ink` background, `--paper` text, `--sun` for the active item marker.

## Shapes
- Border radius **0** everywhere (2px max on inputs).
- Cards: 1px solid `--line`. A header strip has the title in Plex Mono uppercase 11px, left, plus a small ref code on the right, e.g. "FIG. 03 / LAYOUT", separated by a 1px line.
- **Corner registration marks:** each main card gets small 8px "L" crop marks outside its 4 corners (CSS ::before/::after, or SVG). This is the signature element; keep it subtle (1px ink).
- Page background: faint 24px drafting grid (`--hair` lines at 40% opacity) via repeating-linear-gradient. This is the only allowed "gradient", because it draws lines, not a colour fade.

## Buttons
- Primary: solid `--ink` background, `--paper` text, Plex Mono 12px uppercase, letter-spacing .06em, padding 10px 16px, square.
  A 3px `--sun` bar on the left edge. Hover: background `--sun`, text ink. Active: translate 1px 1px.
- Secondary: transparent, 1px ink border, same type. Hover: ink background.
- No icons in buttons except an arrow "→" on the primary button.

## Status tags
Square, 1px border in the status colour, Plex Mono 10px uppercase, a 6px filled square before the text. No pastel fill.

## Tables
- Header row: Plex Mono 10px uppercase, `--ink-2`, bottom border 1px ink.
- Rows: hairline separators, numbers right-aligned in Plex Mono.
- Selected or recommended row: `--sun-soft` background plus a 3px `--sun` left bar, with "◆ SELECTED" / "◆ RECOMMENDED" in a mono tag.
- Row hover: `--paper`.

## Sidebar
- Ink background. The wordmark "AZIMUTH AI" is in Archivo 125% width, weight 800, with a small orange circle-with-rays mark drawn in SVG lines (not filled).
- Nav items are numbered like drawing sheets: "01 Projects", "02 Site" … "08 Proposal", with the number in Plex Mono and dimmed.
  Active item: orange square marker plus paper-coloured text.
- Bottom: a "title block" box, as on engineering drawings: a small bordered table with ORG Demo EPC Ltd. / DRAWN SA / REV A / DATE 01.12.2026, in Plex Mono 10px.

## Top bar
Breadcrumb in Plex Mono uppercase. The right side shows a live "sheet number" like "SHEET 03 / 08" matching the current screen.

## New visual elements (impressive, but meaningful)
1. **Projects screen:** above the table, a hero band (full-width card) with large condensed KPIs across the portfolio: "4 PROJECTS · 445.6 kWp · 3 SITES IN DHAKA DIVISION". Beside it, a small, abstract SVG outline of the Dhaka area with 4 orange dots (stylised; a rough polygon is fine).
2. **Site screen:** an SVG **sun-path diagram** (polar plot: rings for elevation 0/30/60/90°, N/E/S/W labels).
   Draw 3 arcs: 21 Jun, 21 Mar/Sep, 21 Dec, computed in JS from the solar declination for latitude 23.81 (simple formula OK).
   Hour ticks on the arcs, Dec arc in `--sun`.
3. **Layout screen:** the roof drawing becomes a real technical drawing:
   - Dimension lines with arrowheads and text "40.00 m" / "25.00 m".
   - A dashed setback line.
   - Panels as thin ink outlines with a light hatch on one row.
   - North arrow.
   - Callout leader line pointing to one row: "ROW PITCH 2.82 m".
4. **Energy screen:** monthly bars drawn as solid ink bars. The best month is highlighted in `--sun` with a value label. The y-axis is in Plex Mono.
   Add a thin line on top for the SAM comparison (same values ×1.0, dashed) with the legend "Azimuth engine ▬ / NREL SAM ┅".
5. **Inverter screen:** a small SVG "clipping curve" chart: x = inverter kW (80–136), y = 10-year cost. It's a line with square markers; the 100 kW point is ringed in orange and labelled.
6. **Proposal screen:** the A4 preview gets a proper title block at the bottom right, like a drawing sheet.

## Motion (minimal)
- On route change, content fades in with an 8px upward shift over 180ms.
- KPI numbers count up from 0 over 600ms on first view.
- Respect `prefers-reduced-motion`.

## Responsive
Same rules as before: off-canvas sidebar under 860px, and no page-level horizontal scroll.
