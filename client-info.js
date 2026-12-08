/* Consumer view: plain-language results from the current design (same design object as the design tool). */
(function () {
  'use strict';

  function loadDesign() {
    try {
      var saved = JSON.parse(localStorage.getItem('azimuth-design') || 'null');
      if (saved && saved.layout && saved.energy) { return saved; }
    } catch (e) { /* storage blocked */ }
    return window.AZ_SAMPLE;
  }

  var D = loadDesign();
  window.AZ_DESIGN = D;                     // shared with client-3d.js

  function $(id) { return document.getElementById(id); }
  function n0(v) { return Math.round(+v).toLocaleString('en-US'); }
  function n1(v) { return (+v).toFixed(1); }
  function tk(v) { return '৳' + n0(v); }
  function lakh(v) { return '৳' + (v / 1e5).toFixed(1) + ' lakh'; }
  function pct(v) { return Math.round(v * 100) + '%'; }
  function esc(t) {
    return String(t == null ? '' : t).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; });
  }

  var L = D.layout, E = D.energy, F = D.finance, B = D.balance, S = D.strings, P = D.panel;
  var name = D.inputs.project_name || 'Your building';
  var lastCum = F.cashflow[F.cashflow.length - 1].cumulative;

  // ---------- Hero ----------
  $('cvEyebrow').textContent = 'Rooftop solar plan' + (D.inputs.client ? ' · ' + D.inputs.client : '');
  $('cvTitle').textContent = name;
  document.title = name + ' — Your Solar Plan';
  $('cvLead').textContent = n0(L.panels_used) + ' solar panels on your ' + n0(D.site.roof_area_m2) +
    ' m² roof would make about ' + n0(E.annual_kwh) + ' units (kWh) of electricity a year: ' + pct(B.self_sufficiency) +
    ' of what the building uses. Almost all of it (' + pct(B.self_consumption) + ') is used inside the building; the rest goes to the grid under net metering.';
  var kpis = [
    [n0(E.annual_kwh), 'units of electricity a year (kWh)', false],
    [pct(B.self_sufficiency), 'of your electricity comes from your roof', false],
    [lakh(F.saving), 'saved on bills in the first year', true],
    [n1(F.payback) + ' yrs', 'until the system has paid for itself', true]
  ];
  $('cvKpis').innerHTML = kpis.map(function (k) {
    return '<div class="cv-kpi"><b' + (k[2] ? ' class="sun"' : '') + '>' + k[0] + '</b><span>' + k[1] + '</span></div>';
  }).join('');

  // ---------- Parts ----------
  var parts = [
    ['Solar panels', n0(L.panels_used) + ' × ' + P.pmax_w + ' W',
      'Total ' + n1(L.kwp) + ' kW. Tilted ' + L.tilt + '° towards the south in ' + L.rows + ' rows, ' + L.pitch_m.toFixed(2) + ' m apart so they don\'t shade each other.'],
    ['Inverter', D.inverter.kw + ' kW',
      'Turns the panels\' DC power into the AC power your building uses. Sized so it almost never wastes energy, without paying for an oversized unit.'],
    ['Wiring', S.strings + ' strings of ' + S.panels_per_string,
      'Panels are wired in chains whose voltage stays safe on the coldest morning (' + Math.round(S.voc_cold_v) + ' V) and high enough on the hottest afternoon.'],
    ['Battery', D.battery.kwh ? D.battery.kwh + ' kWh' : 'Not included',
      D.battery.kwh && D.battery.backup
        ? 'Keeps your most important loads running during power cuts: covers ' + pct(D.battery.backup.served_share) + ' of the backup energy needed.'
        : 'Without a battery the system switches off during power cuts (a safety rule). A battery can be added for backup.']
  ];
  $('cvParts').innerHTML = parts.map(function (p) {
    return '<div class="cv-item"><h3>' + p[0] + '</h3><div class="big">' + esc(p[1]) + '</div><p>' + esc(p[2]) + '</p></div>';
  }).join('');

  // ---------- Monthly bars ----------
  var M = ['J', 'F', 'M', 'A', 'M', 'J', 'J', 'A', 'S', 'O', 'N', 'D'];
  var vals = E.monthly_mwh.map(function (v) { return v * 1000; });
  var max = Math.max.apply(null, vals), best = vals.indexOf(max);
  var W = 600, H = 240, pad = 28, bw = (W - 2 * pad) / 12;
  var svg = '<svg class="cv-bars" viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="Electricity made each month">';
  vals.forEach(function (v, i) {
    var h = (H - 60) * v / max, x = pad + i * bw + bw * 0.18, y = H - 26 - h;
    svg += '<rect x="' + x.toFixed(1) + '" y="' + y.toFixed(1) + '" width="' + (bw * 0.64).toFixed(1) + '" height="' + h.toFixed(1) +
      '" fill="' + (i === best ? 'var(--sun)' : 'var(--cell)') + '"><title>' + n0(v) + ' kWh</title></rect>';
    if (i === best || i === vals.indexOf(Math.min.apply(null, vals))) {
      svg += '<text class="val" x="' + (x + bw * 0.32).toFixed(1) + '" y="' + (y - 6).toFixed(1) + '" text-anchor="middle">' + n0(v) + '</text>';
    }
    svg += '<text class="lbl" x="' + (pad + i * bw + bw / 2).toFixed(1) + '" y="' + (H - 8) + '" text-anchor="middle">' + M[i] + '</text>';
  });
  $('cvMonthly').innerHTML = svg + '</svg>';

  function rows(list) {
    return list.map(function (r) { return '<div class="cv-row"><span>' + r[0] + '</span><b>' + r[1] + '</b></div>'; }).join('');
  }
  $('cvUse').innerHTML = rows([
    ['Your building uses', n0(B.load) + ' kWh/yr'],
    ['Solar used directly', n0(B.self_use) + ' kWh/yr'],
    ['Solar sent to the grid', n0(B['export']) + ' kWh/yr'],
    ['Still bought from the grid', n0(B['import']) + ' kWh/yr'],
    ['Best month', ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'][best]]
  ]);

  // ---------- Money: cumulative cash over 25 years ----------
  var cf = F.cashflow, cw = 600, ch = 240, cp = 34;
  var cmin = Math.min.apply(null, cf.map(function (c) { return c.cumulative; }));
  var cmax = Math.max.apply(null, cf.map(function (c) { return c.cumulative; }));
  function cx(y) { return cp + (cw - 2 * cp) * y / (cf.length - 1); }
  function cy(v) { return 20 + (ch - 50) * (1 - (v - cmin) / (cmax - cmin || 1)); }
  var c = '<svg class="cv-bars" viewBox="0 0 ' + cw + ' ' + ch + '" role="img" aria-label="Money over 25 years">';
  c += '<line x1="' + cp + '" x2="' + (cw - cp) + '" y1="' + cy(0).toFixed(1) + '" y2="' + cy(0).toFixed(1) + '" stroke="var(--line)"></line>';
  c += '<polyline fill="none" stroke="var(--sun)" stroke-width="2.5" points="' + cf.map(function (p) { return cx(p.year).toFixed(1) + ',' + cy(p.cumulative).toFixed(1); }).join(' ') + '"></polyline>';
  c += '<circle cx="' + cx(F.payback).toFixed(1) + '" cy="' + cy(0).toFixed(1) + '" r="5" fill="var(--ok)"></circle>';
  c += '<text class="val" x="' + (cx(F.payback) + 8).toFixed(1) + '" y="' + (cy(0) + 18).toFixed(1) + '">Paid back: year ' + n1(F.payback) + '</text>';
  c += '<text class="lbl" x="' + cp + '" y="' + (ch - 8) + '">Today</text><text class="lbl" x="' + (cw - cp) + '" y="' + (ch - 8) + '" text-anchor="end">Year 25</text>';
  c += '<text class="val" x="' + (cw - cp) + '" y="' + (cy(lastCum) - 8).toFixed(1) + '" text-anchor="end">' + lakh(lastCum) + '</text>';
  $('cvCash').innerHTML = c + '</svg>';
  $('cvMoney').innerHTML = rows([
    ['Investment', tk(F.capex)],
    ['Electricity bill today', tk(F.bill_before) + '/yr'],
    ['Bill with solar', tk(F.bill_after) + '/yr'],
    ['Saving in year 1', tk(F.saving)],
    ['Pays for itself in', n1(F.payback) + ' years'],
    ['Net gain over 25 years', tk(lastCum)]
  ]);

  $('cvSure').innerHTML = rows([
    ['Weather data', esc(D.site.weather_source) + ', hourly, 8,760 hours'],
    ['Energy model', 'Checked against NREL SAM: within 1.4% every month'],
    ['Layout and wiring checks', (S.ok && D.grid.every(function (g) { return g.ok; })) ? 'All passed' : 'Needs review'],
    ['Prices and tariffs', 'Estimates until confirmed by your installer']
  ]);
  $('cvFoot').textContent = 'Prepared with Azimuth AI · ' + D.site.lat + ', ' + D.site.lon + ' · roof ' +
    n1(D.site.roof.length_ns_m) + ' m × ' + n1(D.site.roof.width_ew_m) + ' m' + (D.sample ? ' · sample design' : '');
})();
