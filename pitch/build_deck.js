const pptxgen = require("pptxgenjs");
const pres = new pptxgen();
pres.layout = "LAYOUT_16x9"; // 10 x 5.625 in
pres.title = "Azimuth AI - Aethermind 2026 Round 1";
pres.theme = { headFontFace: "Arial", bodyFontFace: "Calibri" };

const BG="070D18", CARD="0D1828", CARD2="132238", INK="E6ECF3", MUTED="8A9BB2", SUN="F5A524", CELL="2F6FD6", LINE="2A3B55", OK="3FB97A";
const H="Arial", B="Calibri", M="Courier New";
const T = (s, text, o) => s.addText(text, Object.assign({ margin: 0, isTextBox: true, fontFace: B, color: INK }, o));

function base(label, n) {
  const s = pres.addSlide();
  s.background = { color: BG };
  for (let r = 0; r < 3; r++) for (let c = 0; c < 5; c++)
    s.addShape(pres.shapes.RECTANGLE, { x: 8.45 + c*0.28, y: 0.25 + r*0.28, w: 0.24, h: 0.24,
      fill: { color: CELL, transparency: 80 - (r+c)*6 }, line: { color: LINE, width: 0.5 } });
  if (label) T(s, label, { x: 0.5, y: 0.3, w: 7, h: 0.3, fontFace: M, fontSize: 10, color: SUN, charSpacing: 2 });
  if (n) T(s, `${n} / 7   AZIMUTH AI   ·   AETHERMIND 2026`, { x: 0.5, y: 5.22, w: 6, h: 0.25, fontFace: M, fontSize: 9, color: MUTED });
  return s;
}
const title = (s, t) => T(s, t, { x: 0.5, y: 0.62, w: 7.8, h: 0.7, fontFace: H, fontSize: 24, bold: true });
const card = (s, x, y, w, h, fill) => s.addShape(pres.shapes.RECTANGLE, { x, y, w, h, fill: { color: fill || CARD }, line: { color: LINE, width: 0.75 } });
const src = (s, t) => T(s, t, { x: 0.5, y: 4.95, w: 9, h: 0.25, fontSize: 9, color: MUTED, italic: true });

// 1 — Title (Introduction)
let s = base(null, 0);
T(s, "AETHERMIND 2026  ·  ROUND 1 SUBMISSION", { x: 0.6, y: 0.75, w: 6.5, h: 0.3, fontFace: M, fontSize: 11, color: SUN, charSpacing: 2 });
T(s, "Azimuth AI", { x: 0.6, y: 1.15, w: 6.5, h: 0.95, fontFace: H, fontSize: 52, bold: true });
T(s, "AI-assisted solar design for Bangladesh's factory rooftops", { x: 0.6, y: 2.1, w: 6.4, h: 0.75, fontSize: 20 });
const tags = [["CATEGORY","2.5 Industry & Enterprise Automation"],["UN SDG","Target 7.2: renewable energy share"],["TEAM","[Team name] · [Member names]"]];
tags.forEach((t, i) => { const y = 3.0 + i*0.45;
  T(s, t[0], { x: 0.6, y, w: 1.3, h: 0.35, fontFace: M, fontSize: 10, color: MUTED, valign: "middle" });
  T(s, t[1], { x: 1.9, y, w: 5.2, h: 0.35, fontSize: 14, valign: "middle", bold: i < 2 }); });
card(s, 0.6, 4.45, 6.2, 0.45, CARD2);
T(s, [{ text: "Prototype  ", options: { color: MUTED } }, { text: "shahedtheboss.github.io/azimuth-ai-project", options: { color: SUN } }],
  { x: 0.75, y: 4.45, w: 6.0, h: 0.45, fontFace: M, fontSize: 10, valign: "middle" });
s.addShape(pres.shapes.OVAL, { x: 7.9, y: 2.2, w: 1.1, h: 1.1, fill: { color: SUN } });
for (let i = 0; i < 12; i++) { const a = i*Math.PI/6, cx = 8.45, cy = 2.75;
  s.addShape(pres.shapes.LINE, { x: cx+Math.cos(a)*0.7, y: cy+Math.sin(a)*0.7, w: Math.abs(Math.cos(a)*0.25) || 0.001, h: Math.abs(Math.sin(a)*0.25) || 0.001,
    flipH: Math.cos(a) < -1e-9, flipV: Math.sin(a) < -1e-9, line: { color: SUN, width: 2 } }); }
s.addNotes("VIDEO 0:00-0:15 (Introduction). We are team [name], and this is Azimuth AI: AI-assisted solar design software for Bangladesh's factory rooftops. We compete in Industry and Enterprise Automation, and we target UN SDG 7.2, raising the share of renewable energy.");

// 2 — Problem (30%)
s = base("PROBLEM · WHY NOW, WHY BANGLADESH", 2); title(s, "Solar demand is here. Design is the bottleneck.");
const probs = [
  ["3,000 MW", "government rooftop solar target (Dec 2025)", "Official installed rooftop capacity was only about 418 MW by June 2026."],
  ["↑ tariffs", "now the main driver for factories", "Rising grid prices push garment and textile factories toward rooftop solar (IEEFA)."],
  ["Manual", "design at most EPCs", "Panels, inverters and cables are sized by hand. Proposals are slow and systems often oversized."],
];
probs.forEach((p, i) => { const x = 0.5 + i*3.05;
  card(s, x, 1.55, 2.85, 3.2);
  T(s, p[0], { x: x+0.2, y: 1.7, w: 2.5, h: 0.7, fontFace: H, fontSize: 30, bold: true, color: SUN });
  T(s, p[1], { x: x+0.2, y: 2.4, w: 2.5, h: 0.5, fontFace: M, fontSize: 10, color: MUTED, valign: "top" });
  T(s, p[2], { x: x+0.2, y: 2.95, w: 2.5, h: 1.7, fontSize: 14, valign: "top" }); });
src(s, "Sources: IEEFA, 'Rooftop Solar's Time to Shine in Bangladesh' (2025); govt figure via Financial Express / IEEFA (2026). Card 3 is our hypothesis, being validated with EPC interviews.");
s.addNotes("VIDEO 0:15-0:30 (Introduction, problem). Bangladesh set a 3,000 MW rooftop solar target, but only about 418 MW was installed by mid-2026. Factories want solar because grid tariffs keep rising. The bottleneck is the solar companies that design these systems: they still size panels, inverters and cables by hand, which makes proposals slow and systems oversized.");

// 3 — Market & target audience (25%)
s = base("MARKET & TARGET CUSTOMER", 3); title(s, "Who pays, who uses, who benefits");
const who = [["PAYS","Rooftop solar EPC companies","Installers serving garment, textile, cold-storage and commercial buildings"],
             ["USES","EPC engineers & sales staff","Need a fast, accurate design and proposal for each site visit"],
             ["BENEFITS","Factory owners","Right-sized system, lower bills, a bank-ready proposal"]];
who.forEach((w, i) => { const y = 1.5 + i*0.95;
  card(s, 0.5, y, 4.6, 0.82);
  T(s, w[0], { x: 0.65, y: y+0.1, w: 1.0, h: 0.3, fontFace: M, fontSize: 10, color: SUN });
  T(s, w[1], { x: 1.65, y: y+0.07, w: 3.35, h: 0.33, fontSize: 14, bold: true });
  T(s, w[2], { x: 1.65, y: y+0.4, w: 3.35, h: 0.38, fontSize: 11, color: MUTED }); });
const hdr = { fontFace: M, fontSize: 9, color: MUTED, fill: { color: CARD2 }, bold: true };
const cell = (t, c) => ({ text: t, options: { color: c || INK } });
s.addTable([
  [{ text: "ALTERNATIVE", options: hdr }, { text: "GAP", options: hdr }],
  [cell("Excel + experience"), cell("Slow, no validation", MUTED)],
  [cell("PVsyst / Aurora"), cell("Costly, built for US/EU", MUTED)],
  [cell("Roddur AI"), cell("Savings only, no design", MUTED)],
  [cell("Azimuth AI", SUN), cell("BD-specific full design", OK)],
], { x: 5.35, y: 1.5, w: 4.15, colW: [1.85, 2.3], fontFace: B, fontSize: 12, rowH: 0.4, fill: { color: CARD }, border: { type: "solid", color: LINE, pt: 0.5 }, valign: "middle" });
T(s, [{ text: "Market signal: ", options: { bold: true, color: SUN } }, { text: "1,531 net-metered rooftop systems were installed in 2025 alone (CPD/SREDA), and the 3,000 MW target leaves a gap of over 2,500 MW to design.", options: {} }],
  { x: 5.35, y: 3.65, w: 4.15, h: 1.1, fontSize: 12, valign: "top" });
src(s, "Sources: CPD, Distributed Renewable Energy (2026); SREDA net-metering data. Next step: structured interviews with 10 SREDA-listed EPCs to confirm pain points and willingness to pay.");
s.addNotes("Pitch-deck page (not in video time plan). Our paying customers are solar EPC companies; their engineers and sales staff are the daily users; factory owners benefit. Alternatives are Excel, expensive foreign tools like PVsyst and Aurora, or Roddur AI, which estimates savings but does not design a system. 1,531 net-metered systems were installed in 2025 and a 2,500 MW gap remains to the national target.");

// 4 — Product / user flow (Technical feasibility + mockup)
s = base("HOW IT WORKS · USER FLOW", 4); title(s, "Roof address to buildable design in minutes");
const steps = [["01","Site","Pin the roof on a satellite map"],["02","Roof","Trace outline or enter size"],["03","Load","Bills, tariff, backup hours"],["04","Design","Layout, energy, inverter, strings"],["05","Proposal","Costs, payback, Bangla/English PDF"]];
steps.forEach((st, i) => { const y = 1.45 + i*0.68;
  card(s, 0.5, y, 3.6, 0.58, i === 3 ? CARD2 : CARD);
  T(s, st[0], { x: 0.62, y, w: 0.45, h: 0.58, fontFace: M, fontSize: 12, color: SUN, valign: "middle" });
  T(s, st[1], { x: 1.07, y, w: 0.95, h: 0.58, fontFace: H, fontSize: 14, bold: true, valign: "middle" });
  T(s, st[2], { x: 2.0, y, w: 2.05, h: 0.58, fontSize: 11, color: MUTED, valign: "middle" }); });
s.addImage({ path: "img/wizard.jpg", x: 4.35, y: 1.45, w: 5.15, h: 3.06, altText: "Azimuth AI prototype: New Project wizard, site step with satellite map" });
T(s, "Live prototype: New Project wizard, step 1 (site)", { x: 4.35, y: 4.58, w: 5.15, h: 0.3, fontFace: M, fontSize: 9, color: MUTED });
s.addNotes("VIDEO 0:30-1:20 (How it works). Show the live prototype while speaking. An engineer pins the site on a satellite map, traces the roof or types its size, and enters monthly bills, tariff category and backup hours. Azimuth then designs the system: panel layout, hour-by-hour energy, inverter size and strings. Finally it produces costs, payback and a client proposal in English or Bangla.");

// 5 — Architecture, AI and proof
s = base("SYSTEM ARCHITECTURE & AI", 5); title(s, "Physics for the numbers, AI for the inputs");
const box = (x, y, w, h, head, body, hi) => { card(s, x, y, w, h, hi ? CARD2 : CARD);
  T(s, head, { x: x+0.12, y: y+0.08, w: w-0.24, h: 0.3, fontFace: M, fontSize: 10, color: hi ? SUN : MUTED });
  T(s, body, { x: x+0.12, y: y+0.38, w: w-0.24, h: h-0.45, fontSize: 11, valign: "top" }); };
box(0.5, 1.45, 2.3, 1.4, "FRONTEND", "Web app (HTML/JS), Leaflet satellite map, roof tracing");
box(3.0, 1.45, 2.3, 1.4, "API", "Python FastAPI, project database (PostgreSQL)");
box(0.5, 3.05, 2.3, 1.75, "PHYSICS ENGINE", "pvlib + PVGIS hourly weather, 8,760-hour simulation, layout, inverter sizing", false);
box(3.0, 3.05, 2.3, 1.75, "AI LAYER", "Bill photo → OCR → load data · LLM explains design via tool calls (no invented numbers) · roof outline from satellite", true);
T(s, "→", { x: 2.8, y: 1.9, w: 0.2, h: 0.4, fontSize: 16, color: SUN, align: "center" });
T(s, "↓", { x: 1.55, y: 2.83, w: 0.2, h: 0.24, fontSize: 14, color: SUN, align: "center" });
T(s, "↓", { x: 4.05, y: 2.83, w: 0.2, h: 0.24, fontSize: 14, color: SUN, align: "center" });
s.addImage({ path: "img/energy.jpg", x: 5.55, y: 1.45, w: 3.95, h: 2.35, altText: "Prototype energy screen: 181,442 kWh per year, monthly yield chart" });
const pr = [["−0.0%","yearly error vs NREL SAM (±1.4% monthly)"],["+23%","energy per roof: 10° vs 30° tilt"]];
pr.forEach((p, i) => { const x = 5.55 + i*2.0;
  card(s, x, 3.95, 1.95, 0.85);
  T(s, p[0], { x: x+0.1, y: 4.0, w: 1.75, h: 0.4, fontFace: H, fontSize: 18, bold: true, color: i ? SUN : OK });
  T(s, p[1], { x: x+0.1, y: 4.4, w: 1.8, h: 0.38, fontSize: 9, color: MUTED }); });
s.addNotes("VIDEO 1:20-2:25 (Tech). The frontend talks to a Python FastAPI backend. All numbers come from our physics engine: pvlib with PVGIS hourly satellite weather, simulating all 8,760 hours of the year. We validated it against NREL SAM, the US government's reference tool: zero percent difference over a year and within 1.4 percent every month. It already finds design wins, like 23 percent more energy per roof at a 10 degree tilt. AI handles the messy inputs and explanations: reading electricity bills from photos, detecting roof outlines from satellite images, and an assistant that explains the design using tool calls into the engine, so it never invents numbers. This is not a prompt wrapper. The engine is already prototyped, so the 10-day build is about integration.");

// 6 — Business model (20%)
s = base("BUSINESS MODEL & SCALE", 6); title(s, "SaaS for EPCs, priced for Bangladesh");
const tiers = [["PER PROJECT","৳1,500","Small installers, pay as you go"],["PRO","৳12,000/mo","Design teams, unlimited projects"],["ENTERPRISE","Custom","Large EPCs, banks, green-finance lenders"]];
tiers.forEach((t, i) => { const x = 0.5 + i*3.05;
  card(s, x, 1.45, 2.85, 1.55, i === 1 ? CARD2 : CARD);
  T(s, t[0], { x: x+0.2, y: 1.57, w: 2.5, h: 0.28, fontFace: M, fontSize: 10, color: MUTED });
  T(s, t[1], { x: x+0.2, y: 1.88, w: 2.5, h: 0.55, fontFace: H, fontSize: 24, bold: true, color: i === 1 ? SUN : INK });
  T(s, t[2], { x: x+0.2, y: 2.47, w: 2.5, h: 0.45, fontSize: 12, color: MUTED }); });
card(s, 0.5, 3.15, 4.4, 1.65);
T(s, "UNIT ECONOMICS (ESTIMATE)", { x: 0.65, y: 3.25, w: 4, h: 0.28, fontFace: M, fontSize: 10, color: SUN });
T(s, [{ text: "Cloud + AI cost per design: under ৳150", options: { bullet: true, breakLine: true } },
      { text: "Gross margin per project sale: about 90%", options: { bullet: true, breakLine: true } },
      { text: "Value to EPC: hours of engineer time saved per proposal", options: { bullet: true } }],
  { x: 0.65, y: 3.58, w: 4.15, h: 1.15, fontSize: 12, valign: "top", paraSpaceAfter: 3 });
card(s, 5.1, 3.15, 4.4, 1.65);
T(s, "PATH TO SCALE", { x: 5.25, y: 3.25, w: 4, h: 0.28, fontFace: M, fontSize: 10, color: SUN });
T(s, [{ text: "Pilot with 3 Dhaka/Gazipur EPCs (free)", options: { bullet: true, breakLine: true } },
      { text: "Reach EPCs via SREDA's installer list and industry associations", options: { bullet: true, breakLine: true } },
      { text: "Expand to Chattogram EPZs, banks and lenders", options: { bullet: true } }],
  { x: 5.25, y: 3.58, w: 4.15, h: 1.15, fontSize: 12, valign: "top", paraSpaceAfter: 3 });
src(s, "Prices and costs are proposals and estimates, to be tested in the EPC pilot.");
s.addNotes("Pitch-deck page. We sell software as a service: pay per project for small installers, a monthly Pro plan for design teams, and enterprise plans for large EPCs and green-finance lenders. A design costs us under 150 taka in cloud and AI, so margins are high. We start with free pilots at three EPCs, reach more through SREDA's installer list and industry associations, then expand to Chattogram EPZs and banks.");

// 7 — SDG + Future plan
s = base("UN SDG 7.2 IMPACT & FUTURE PLAN", 7); title(s, "Every design adds measurable clean energy");
card(s, 0.5, 1.45, 4.4, 3.35);
T(s, "SDG 7.2: increase the share of renewable energy", { x: 0.65, y: 1.55, w: 4.1, h: 0.55, fontSize: 14, bold: true, color: OK });
T(s, "MEASURED PER DESIGN AND IN TOTAL", { x: 0.65, y: 2.1, w: 4.1, h: 0.28, fontFace: M, fontSize: 9, color: MUTED });
const ind = [["kWp","solar capacity designed"],["MWh/yr","clean energy generated"],["t CO₂/yr","grid emissions avoided"]];
ind.forEach((d, i) => { const y = 2.45 + i*0.42;
  T(s, d[0], { x: 0.65, y, w: 1.2, h: 0.36, fontFace: H, fontSize: 15, bold: true, color: SUN, valign: "middle" });
  T(s, d[1], { x: 1.85, y, w: 2.9, h: 0.36, fontSize: 13, valign: "middle" }); });
T(s, "Example roof: 135.8 kWp → 181 MWh clean energy per year.", { x: 0.65, y: 3.8, w: 4.1, h: 0.85, fontSize: 12, color: MUTED, valign: "top" });
card(s, 5.1, 1.45, 4.4, 3.35, CARD2);
T(s, "FUTURE PLAN", { x: 5.25, y: 1.55, w: 4, h: 0.28, fontFace: M, fontSize: 10, color: SUN });
const plan = [["Dec 2026","Working product: engine API, bill OCR, AI assistant, proposal PDF"],["Q1 2027","Free pilots with 3 EPCs; strings, battery backup, ৳ BoQ"],["Q2 2027","Paid launch; Bangla proposals; bank partnerships"],["2028","Expand to C&I solar across Bangladesh, then South Asia"]];
plan.forEach((p, i) => { const y = 1.95 + i*0.7;
  T(s, p[0], { x: 5.25, y, w: 1.05, h: 0.6, fontFace: M, fontSize: 11, color: SUN, valign: "top", bold: true });
  T(s, p[1], { x: 6.3, y, w: 3.1, h: 0.6, fontSize: 12, valign: "top" }); });
s.addNotes("VIDEO 2:25-2:45 (SDG). Azimuth AI supports SDG target 7.2, increasing the share of renewable energy. We measure it directly: kilowatts of solar designed, megawatt-hours of clean energy per year, and tonnes of CO2 avoided. One example factory roof alone produces 181 megawatt-hours of clean energy a year. VIDEO 2:45-3:00 (Future plan). After building the working product in December, we run free pilots with three EPCs, launch paid plans in 2027 with Bangla proposals and bank partners, then scale across Bangladesh's commercial and industrial solar market. Thank you.");

pres.writeFile({ fileName: "Azimuth_AI_pitch.pptx" }).then(() => console.log("ok"));
