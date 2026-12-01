/* Azimuth AI frontend prototype. Vanilla JS, hard-coded sample data, no backend. */
(function () {
  'use strict';

  // ---------- Sample data (from the validated engine, see DESIGN_SPEC.md) ----------

  var PROJECTS = [
    { name: 'Rahman Textiles – Gazipur Roof A', client: 'Rahman Textiles', location: 'Gazipur', size: '135.8', yieldTxt: '181,442', status: 'Draft', updated: '28 Nov 2026' },
    { name: 'Karim Garments – Ashulia', client: 'Karim Garments', location: 'Ashulia', size: '220.0', yieldTxt: '—', status: 'In review', updated: '25 Nov 2026' },
    { name: 'Meghna Cold Storage – Narayanganj', client: 'Meghna Cold Storage', location: 'Narayanganj', size: '84.7', yieldTxt: '—', status: 'Approved', updated: '10 Nov 2026' },
    { name: 'Dhaka 5 kW Residential Demo', client: 'Residential demo', location: 'Dhaka', size: '5.0', yieldTxt: '—', status: 'Approved', updated: '2 Oct 2026' }
  ];

  var TILTS = [
    { tilt: '0°', panels: '247', kwp: '135.8', specific: '1,245', annual: '169,112' },
    { tilt: '5°', panels: '247', kwp: '135.8', specific: '1,294', annual: '175,846' },
    { tilt: '10°', panels: '247', kwp: '135.8', specific: '1,336', annual: '181,442', selected: true },
    { tilt: '15°', panels: '228', kwp: '125.4', specific: '1,368', annual: '171,561' },
    { tilt: '20°', panels: '209', kwp: '115.0', specific: '1,392', annual: '159,981' },
    { tilt: '25°', panels: '209', kwp: '115.0', specific: '1,406', annual: '161,669' },
    { tilt: '30°', panels: '190', kwp: '104.5', specific: '1,412', annual: '147,570' }
  ];

  var MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  var MONTHLY_MWH = [16.8, 15.9, 18.8, 18.4, 15.9, 12.1, 12.9, 12.0, 12.7, 15.2, 15.6, 15.3];
  // NREL SAM monthly values from the validation run (MWh, Jan to Dec), drawn as the dashed line.
  var SAM_MWH = [17.0, 16.0, 18.8, 18.3, 15.8, 11.9, 12.7, 11.8, 12.6, 15.2, 15.7, 15.5];

  var INVERTERS = [
    { size: '80 kW', ratio: '1.70', annual: '178,589', clip: '1.83%', cost: '৳1,040,355' },
    { size: '90 kW', ratio: '1.51', annual: '181,321', clip: '0.33%', cost: '৳792,594' },
    { size: '100 kW', ratio: '1.36', annual: '181,854', clip: '0.01%', cost: '৳802,445', recommended: true },
    { size: '110 kW', ratio: '1.24', annual: '181,800', clip: '0.00%', cost: '৳880,000' },
    { size: '136 kW', ratio: '1.00', annual: '181,439', clip: '0.00%', cost: '৳1,088,000' }
  ];

  // Eight sheets, plus #new (the New project wizard, steps 1 to 5, in wizard.js)
  var ROUTES = ['projects', 'site', 'layout', 'energy', 'inverter', 'strings', 'financials', 'proposal', 'new'];
  // Routes that sit behind the mobile "More" tab (the other four have their own tab). New lives there too.
  var MORE_ROUTES = ['site', 'strings', 'financials', 'proposal', 'new'];
  var THEME_KEY = 'azimuth-theme';

  // ---------- Derived constants ----------

  var SITE_LAT = 23.81;
  var DEG = Math.PI / 180;

  // Sun-path dates. n = day of year (2026, not a leap year).
  var SUN_DATES = [
    { key: 'jun', label: '21 JUN', n: 172 },
    { key: 'eq', label: '21 MAR / 21 SEP', n: 80 },
    { key: 'dec', label: '21 DEC', n: 355 }
  ];

  // Abstract positions on the Dhaka outline, keyed by the location names above.
  var MAP_POINTS = {
    Gazipur: [128, 52],
    Ashulia: [82, 112],
    Dhaka: [150, 128],
    Narayanganj: [205, 172]
  };

  var TOTAL_KWP = PROJECTS.reduce(function (sum, p) { return sum + parseFloat(p.size); }, 0);
  var SITE_COUNT = PROJECTS.map(function (p) { return p.location; })
    .filter(function (v, i, arr) { return arr.indexOf(v) === i; }).length;

  var REG = '<i class="reg reg-tl" aria-hidden="true"></i>' +
    '<i class="reg reg-tr" aria-hidden="true"></i>' +
    '<i class="reg reg-bl" aria-hidden="true"></i>' +
    '<i class="reg reg-br" aria-hidden="true"></i>';

  var reduceMotion = !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);

  // ---------- Helpers ----------

  function $(sel, root) { return (root || document).querySelector(sel); }

  function statusTag(status) {
    var cls = status === 'Approved' ? 'tag-ok' : status === 'In review' ? 'tag-review' : 'tag-draft';
    return '<span class="tag ' + cls + '">' + status + '</span>';
  }

  function card(inner, extraClass) {
    return '<section class="card' + (extraClass ? ' ' + extraClass : '') + '">' + REG + inner + '</section>';
  }

  function cardHead(title, ref) {
    return '<div class="card-head"><h2>' + title + '</h2>' +
      (ref ? '<span class="ref">' + ref + '</span>' : '') + '</div>';
  }

  var uidCounter = 0;
  function uid(prefix) { uidCounter += 1; return prefix + '-' + uidCounter; }

  function pad2(n) { return n < 10 ? '0' + n : String(n); }

  function parseMoney(txt) { return parseInt(String(txt).replace(/[^0-9]/g, ''), 10); }

  var toastTimer = null;
  function toast(message) {
    var el = $('#toast');
    if (!el) return;
    el.textContent = message;
    el.classList.add('show');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { el.classList.remove('show'); }, 3000);
  }

  // ---------- SVG building blocks ----------

  // Arrowhead marker used by dimension lines. Defined once per drawing.
  function arrowMarker(id) {
    return '<marker id="' + id + '" viewBox="0 0 10 10" refX="10" refY="5" markerWidth="7" markerHeight="7" ' +
      'orient="auto-start-reverse" markerUnits="strokeWidth"><path class="arrow-head" d="M0 0L10 5L0 10z"></path></marker>';
  }

  // Horizontal dimension line with arrowheads at both ends and a label below.
  function hDim(x1, x2, y, label, markerId) {
    return '<line class="dim" x1="' + x1 + '" y1="' + y + '" x2="' + x2 + '" y2="' + y + '" ' +
      'marker-start="url(#' + markerId + ')" marker-end="url(#' + markerId + ')"></line>' +
      '<text class="svg-label-strong" x="' + ((x1 + x2) / 2) + '" y="' + (y + 14) + '" text-anchor="middle">' + label + '</text>';
  }

  // Vertical dimension line with arrowheads and a label to its right.
  function vDim(x, y1, y2, label, markerId) {
    return '<line class="dim" x1="' + x + '" y1="' + y1 + '" x2="' + x + '" y2="' + y2 + '" ' +
      'marker-start="url(#' + markerId + ')" marker-end="url(#' + markerId + ')"></line>' +
      '<text class="svg-label-strong dim-side" x="' + (x + 8) + '" y="' + ((y1 + y2) / 2 + 4) + '">' + label + '</text>';
  }

  function northArrow(x, yTip, yBase) {
    var half = 5;
    return '<line class="north-line" x1="' + x + '" y1="' + yBase + '" x2="' + x + '" y2="' + (yTip + 8) + '"></line>' +
      '<polygon class="north" points="' + x + ',' + yTip + ' ' + (x - half) + ',' + (yTip + 12) + ' ' + (x + half) + ',' + (yTip + 12) + '"></polygon>' +
      '<text class="svg-label-strong" x="' + x + '" y="' + (yTip - 6) + '" text-anchor="middle">N</text>';
  }

  // Site tab: roof placeholder, 40 m x 25 m drawn at 8 px per metre.
  function roofPlaceholderSvg() {
    var arr = uid('arr');
    return '' +
      '<svg class="svg-plan" viewBox="0 0 440 290" role="img" aria-label="Roof plan placeholder, 40 by 25 metres">' +
        '<defs>' + arrowMarker(arr) + '</defs>' +
        '<rect class="roof-placeholder" x="40" y="30" width="320" height="200"></rect>' +
        '<rect class="setback" x="52" y="42" width="296" height="176"></rect>' +
        '<line class="ext" x1="40" y1="236" x2="40" y2="258"></line>' +
        '<line class="ext" x1="360" y1="236" x2="360" y2="258"></line>' +
        hDim(40, 360, 250, '40.00 m', arr) +
        '<line class="ext" x1="360" y1="30" x2="390" y2="30"></line>' +
        '<line class="ext" x1="360" y1="230" x2="390" y2="230"></line>' +
        vDim(378, 30, 230, '25.00 m', arr) +
        northArrow(20, 52, 100) +
      '</svg>';
  }

  // Layout tab: 40 m x 25 m roof, 1 m setback, 13 rows x 19 panels = 247.
  function layoutPlanSvg() {
    var roofX = 40, roofY = 40, roofW = 480, roofH = 300;   // 12 px per metre
    var inX = 52, inY = 52, inW = 456, inH = 276;           // 1 m setback inside roof
    var rows = 13, cols = 19;
    var colPitch = inW / cols;                              // 24 px = 2.0 m
    var rowPitch = inH / rows;                              // drawn to fit; real pitch 2.82 m
    var panelW = colPitch - 3, panelH = rowPitch - 4;
    var arr = uid('arr');
    var hatch = uid('hatch');

    // Each row is a group: hovering or tapping it outlines the row and shows its size (v3).
    var panels = '';
    for (var r = 0; r < rows; r++) {
      var rowPanels = '';
      for (var c = 0; c < cols; c++) {
        var x = inX + c * colPitch + 1.5;
        var y = inY + r * rowPitch + 2;
        // First row is hatched (inline style, so it overrides the panel fill); every panel has one busbar across it
        var fill = r === 0 ? ' style="fill:url(#' + hatch + ')"' : '';
        rowPanels += '<rect class="panel"' + fill + ' x="' + x.toFixed(2) + '" y="' + y.toFixed(2) +
                  '" width="' + panelW.toFixed(2) + '" height="' + panelH.toFixed(2) + '"></rect>' +
                  '<line class="busbar" x1="' + x.toFixed(2) + '" y1="' + (y + panelH / 2).toFixed(2) +
                  '" x2="' + (x + panelW).toFixed(2) + '" y2="' + (y + panelH / 2).toFixed(2) + '"></line>';
      }
      var rowTip = 'ROW ' + (r + 1) + ' · ' + cols + ' MODULES · ' + (cols * 0.55).toFixed(2) + ' kWp';
      panels += '<g class="prow" data-tip="' + rowTip + '">' +
        '<rect class="row-hi" x="' + inX + '" y="' + (inY + r * rowPitch).toFixed(2) + '" width="' + inW +
        '" height="' + rowPitch.toFixed(2) + '"></rect>' + rowPanels + '</g>';
    }

    // Callout leader points at row 10 (index 10), its right edge.
    var leadY = (inY + 10 * rowPitch + rowPitch / 2).toFixed(2);
    var leadX1 = inX + inW;

    return '' +
      '<svg class="svg-plan" viewBox="0 0 680 400" role="img" aria-label="Roof top view with 13 rows of 19 panels, 247 panels in total">' +
        '<defs>' + arrowMarker(arr) +
          '<pattern id="' + hatch + '" width="4" height="4" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">' +
            '<line class="hatch-line" x1="0" y1="0" x2="0" y2="4"></line>' +
          '</pattern>' +
        '</defs>' +
        '<rect class="roof" x="' + roofX + '" y="' + roofY + '" width="' + roofW + '" height="' + roofH + '"></rect>' +
        '<rect class="setback" x="' + inX + '" y="' + inY + '" width="' + inW + '" height="' + inH + '"></rect>' +
        panels +
        // Bottom dimension: 40.00 m
        '<line class="ext" x1="40" y1="346" x2="40" y2="374"></line>' +
        '<line class="ext" x1="520" y1="346" x2="520" y2="374"></line>' +
        hDim(40, 520, 362, '40.00 m', arr) +
        // Right dimension: 25.00 m
        '<line class="ext" x1="520" y1="40" x2="566" y2="40"></line>' +
        '<line class="ext" x1="520" y1="340" x2="566" y2="340"></line>' +
        vDim(556, 40, 340, '25.00 m', arr) +
        // Row pitch callout with leader
        '<line class="leader" x1="' + leadX1 + '" y1="' + leadY + '" x2="592" y2="' + leadY + '"></line>' +
        '<circle class="leader-dot" cx="' + leadX1 + '" cy="' + leadY + '" r="2.2"></circle>' +
        '<text class="svg-label-strong" x="598" y="' + (leadY - 4).toFixed(2) + '">ROW PITCH</text>' +
        '<text class="svg-label-strong" x="598" y="' + (Number(leadY) + 12).toFixed(2) + '">2.82 m</text>' +
        northArrow(20, 58, 112) +
      '</svg>';
  }

  // ---------- Sun path (site tab) ----------

  // Declination, degrees. n = day of year.
  function solarDeclination(n) {
    return 23.44 * Math.sin(DEG * (360 / 365) * (284 + n));
  }

  // Elevation and azimuth (degrees, azimuth from north clockwise) for a declination and solar hour.
  function sunPosition(dec, solarHour) {
    var H = DEG * 15 * (solarHour - 12);
    var phi = DEG * SITE_LAT;
    var d = DEG * dec;
    var sinE = Math.sin(phi) * Math.sin(d) + Math.cos(phi) * Math.cos(d) * Math.cos(H);
    var elev = Math.asin(Math.max(-1, Math.min(1, sinE))) / DEG;
    var az = Math.atan2(Math.sin(H), Math.cos(H) * Math.sin(phi) - Math.tan(d) * Math.cos(phi)) / DEG;
    az = (az + 180 + 360) % 360;
    return { elev: elev, az: az };
  }

  function sunPathSvg() {
    var cx = 220, cy = 220, R = 170, K = R / 90;   // radius = (90 - elevation) * K
    var arcs = '', ticks = '', labels = '';

    function polar(elev, az) {
      var r = (90 - elev) * K;
      var a = az * DEG;
      return [cx + r * Math.sin(a), cy - r * Math.cos(a)];
    }

    SUN_DATES.forEach(function (d) {
      var dec = solarDeclination(d.n);
      var path = '', pen = false;
      for (var h = 0; h <= 24.0001; h += 0.05) {
        var p = sunPosition(dec, h);
        if (p.elev <= 0) { pen = false; continue; }
        var xy = polar(p.elev, p.az);
        path += (pen ? ' L ' : ' M ') + xy[0].toFixed(2) + ' ' + xy[1].toFixed(2);
        pen = true;
      }
      // Date label sits just outside the arc at 08:00 solar time (v3 hover label).
      var morning = sunPosition(dec, 8);
      var dateLabel = '';
      if (morning.elev > 0) {
        var mp = polar(morning.elev, morning.az);
        var ang = Math.atan2(mp[1] - cy, mp[0] - cx);
        var anchor = Math.cos(ang) > 0.3 ? 'start' : (Math.cos(ang) < -0.3 ? 'end' : 'middle');
        dateLabel = '<text class="arc-label lbl-' + d.key + '" x="' + (mp[0] + Math.cos(ang) * 12).toFixed(2) +
          '" y="' + (mp[1] + Math.sin(ang) * 12 + 4).toFixed(2) + '" text-anchor="' + anchor + '">' + d.label + '</text>';
      }
      arcs += '<g class="arc-g g-' + d.key + '"><path class="arc-hit" d="' + path + '"></path>' +
        '<path class="arc arc-' + d.key + '" d="' + path + '"></path>' + dateLabel + '</g>';

      for (var hh = 5; hh <= 19; hh++) {
        var q = sunPosition(dec, hh);
        if (q.elev <= 0) continue;
        var t = polar(q.elev, q.az);
        ticks += '<circle class="tick-' + d.key + '" cx="' + t[0].toFixed(2) + '" cy="' + t[1].toFixed(2) + '" r="2.6"></circle>';
        if (d.key === 'jun' && (hh === 6 || hh === 9 || hh === 15 || hh === 18)) {
          var a = q.az * DEG;
          var lx = t[0] + Math.sin(a) * 14, ly = t[1] - Math.cos(a) * 14 + 4;
          labels += '<text class="svg-label" x="' + lx.toFixed(2) + '" y="' + ly.toFixed(2) + '" text-anchor="middle">' + pad2(hh) + '</text>';
        }
      }
    });

    var rings = '';
    [0, 30, 60].forEach(function (e) {
      var rr = ((90 - e) * K).toFixed(2);
      rings += '<circle class="sun-ring' + (e === 0 ? ' sun-ring-horizon' : '') + '" cx="' + cx + '" cy="' + cy + '" r="' + rr + '"></circle>';
      labels += '<text class="svg-label" x="' + (cx + 6) + '" y="' + (cy - (90 - e) * K + 13).toFixed(2) + '">' + e + '°</text>';
    });

    return '' +
      '<svg class="sun-svg" viewBox="0 0 440 440" role="img" aria-label="Sun path at latitude 23.81 for 21 June, 21 March and September, 21 December">' +
        rings +
        '<line class="sun-axis" x1="' + cx + '" y1="' + (cy - R) + '" x2="' + cx + '" y2="' + (cy + R) + '"></line>' +
        '<line class="sun-axis" x1="' + (cx - R) + '" y1="' + cy + '" x2="' + (cx + R) + '" y2="' + cy + '"></line>' +
        arcs + ticks + labels +
        '<circle class="sun-center" cx="' + cx + '" cy="' + cy + '" r="1.8"></circle>' +
        '<text class="svg-label-strong" x="' + cx + '" y="' + (cy - R - 10) + '" text-anchor="middle">N</text>' +
        '<text class="svg-label-strong" x="' + (cx + R + 12) + '" y="' + (cy + 4) + '">E</text>' +
        '<text class="svg-label-strong" x="' + cx + '" y="' + (cy + R + 20) + '" text-anchor="middle">S</text>' +
        '<text class="svg-label-strong" x="' + (cx - R - 12) + '" y="' + (cy + 4) + '" text-anchor="end">W</text>' +
      '</svg>';
  }

  // Hours with the sun above the horizon for a declination (sampled every 0.05 h).
  function daylightHours(dec) {
    var hours = 0;
    for (var h = 0; h <= 24.0001; h += 0.05) {
      if (sunPosition(dec, h).elev > 0) { hours += 0.05; }
    }
    return hours;
  }

  function sunLegendHtml() {
    var swatch = { jun: 'sw', eq: 'sw sw-eq', dec: 'sw sw-dec' };
    return SUN_DATES.map(function (d) {
      var dec = solarDeclination(d.n);
      var noon = 90 - Math.abs(SITE_LAT - dec);   // exact solar noon elevation
      var sign = dec >= 0 ? '+' : '−';
      return '<div>' +
        '<dt><span class="' + swatch[d.key] + '"></span>' + d.label + '</dt>' +
        '<dd>δ ' + sign + Math.abs(dec).toFixed(2) + '° · noon ' + noon.toFixed(1) + '° · day ' + daylightHours(dec).toFixed(1) + ' h</dd>' +
      '</div>';
    }).join('');
  }

  // ---------- Projects map (hero band) ----------

  function dhakaMapSvg() {
    var land = 'M30 70 L70 20 L130 15 L175 35 L230 25 L270 70 L255 120 L280 170 L215 205 L150 215 L90 200 L40 160 L25 110 Z';
    var dots = PROJECTS.map(function (p, i) {
      var pt = MAP_POINTS[p.location];
      if (!pt) return '';
      return '<circle class="map-dot" cx="' + pt[0] + '" cy="' + pt[1] + '" r="5"></circle>' +
        '<text class="svg-label" x="' + (pt[0] + 9) + '" y="' + (pt[1] + 4) + '">' + pad2(i + 1) + '</text>';
    }).join('');
    return '' +
      '<svg class="hero-map-svg" viewBox="0 0 300 230" role="img" aria-label="Abstract outline of Dhaka division with four project sites">' +
        '<path class="map-grid" d="M0 57.5H300M0 115H300M0 172.5H300M75 0V230M150 0V230M225 0V230"></path>' +
        '<path class="map-land" d="' + land + '"></path>' +
        dots +
        '<text class="svg-label" x="6" y="224">ABSTRACT, NOT TO SCALE</text>' +
      '</svg>';
  }

  // ---------- Charts (drawn at container width) ----------

  // Energy tab: monthly bar chart. Best month in orange, dashed SAM line through the same values.
  function drawMonthlyChart() {
    var host = $('[data-chart="monthly"]');
    if (!host) return;

    var W = Math.max(240, host.clientWidth || 640);
    var narrow = W < 560;                       // phones: single-letter months, stacked legend
    var H = 280;
    var m = { l: 48, r: 12, t: narrow ? 58 : 40, b: 30 };
    var pw = W - m.l - m.r;
    var ph = H - m.t - m.b;
    var max = 20;
    var step = pw / 12;
    var bw = Math.min(44, step * 0.56);

    var best = 0;
    MONTHLY_MWH.forEach(function (v, i) { if (v > MONTHLY_MWH[best]) best = i; });

    function yOf(v) { return m.t + ph * (1 - v / max); }
    function cxOf(i) { return m.l + i * step + step / 2; }

    var s = '<svg viewBox="0 0 ' + W + ' ' + H + '" width="' + W + '" height="' + H + '" role="img" aria-label="Monthly yield in MWh, 10 degree tilt">';

    // Legend
    if (narrow) {
      s += '<rect class="legend-cell" x="8" y="8" width="10" height="10"></rect>';
      s += '<text class="legend-text" x="24" y="17">Azimuth engine</text>';
      s += '<line class="sam" x1="8" y1="29" x2="30" y2="29"></line>';
      s += '<text class="legend-text" x="36" y="33">NREL SAM</text>';
      s += '<text class="legend-text" x="8" y="48">(monthly ratios from validation run)</text>';
    } else {
      s += '<rect class="legend-cell" x="' + m.l + '" y="10" width="10" height="10"></rect>';
      s += '<text class="legend-text" x="' + (m.l + 16) + '" y="19">Azimuth engine</text>';
      s += '<line class="sam" x1="' + (m.l + 128) + '" y1="15" x2="' + (m.l + 150) + '" y2="15"></line>';
      s += '<text class="legend-text" x="' + (m.l + 156) + '" y="19">NREL SAM (monthly ratios from validation run)</text>';
    }

    [0, 5, 10, 15, 20].forEach(function (tick) {
      var y = yOf(tick).toFixed(2);
      s += '<line class="' + (tick === 0 ? 'chart-base' : 'chart-grid') + '" x1="' + m.l + '" x2="' + (W - m.r) + '" y1="' + y + '" y2="' + y + '"></line>';
      s += '<text class="axis-y" x="' + (m.l - 8) + '" y="' + (yOf(tick) + 4).toFixed(2) + '" text-anchor="end">' + tick + '</text>';
    });

    MONTHLY_MWH.forEach(function (v, i) {
      var x = m.l + i * step + (step - bw) / 2;
      var y = yOf(v);
      var h = ph * (v / max);
      var isBest = i === best;
      var tip = MONTHS[i].toUpperCase() + ' · ' + v.toFixed(1) + ' MWh';
      s += '<rect class="' + (isBest ? 'bar-best' : 'bar') + '" data-tip="' + tip + '" x="' + x.toFixed(2) + '" y="' + y.toFixed(2) +
           '" width="' + bw.toFixed(2) + '" height="' + h.toFixed(2) + '"></rect>';
      var cx = (x + bw / 2).toFixed(2);
      if (!narrow || isBest) {
        s += '<text class="value-label' + (isBest ? ' value-best' : '') + '" x="' + cx + '" y="' + (y - 7).toFixed(2) + '">' + v.toFixed(1) + '</text>';
      }
      s += '<text class="axis-x" x="' + cx + '" y="' + (H - 8) + '">' + (narrow ? MONTHS[i].charAt(0) : MONTHS[i]) + '</text>';
    });

    var samPts = SAM_MWH.map(function (v, i) { return cxOf(i).toFixed(2) + ',' + yOf(v).toFixed(2); }).join(' ');
    s += '<polyline class="sam" points="' + samPts + '"></polyline>';

    s += '</svg>';
    host.innerHTML = s;
  }

  // Inverter tab: clipping curve. x = inverter kW, y = 10-year cost (BDT).
  function drawClipChart() {
    var host = $('[data-chart="clip"]');
    if (!host) return;

    var W = Math.max(280, host.clientWidth || 640);
    var H = 290;
    var m = { l: 64, r: 28, t: 46, b: 44 };
    var pw = W - m.l - m.r;
    var ph = H - m.t - m.b;
    var xMin = 80, xMax = 136, yMin = 700000, yMax = 1100000;

    function xOf(kw) { return m.l + (kw - xMin) / (xMax - xMin) * pw; }
    function yOf(c) { return m.t + ph * (1 - (c - yMin) / (yMax - yMin)); }

    var pts = INVERTERS.map(function (inv) {
      var kw = parseFloat(inv.size);
      var cost = parseMoney(inv.cost);
      return { kw: kw, cost: cost, x: xOf(kw), y: yOf(cost), rec: !!inv.recommended, size: inv.size, costTxt: inv.cost };
    });

    var s = '<svg viewBox="0 0 ' + W + ' ' + H + '" width="' + W + '" height="' + H + '" role="img" aria-label="Inverter size against 10-year cost, 80 to 136 kW">';

    [700000, 800000, 900000, 1000000, 1100000].forEach(function (c) {
      var y = yOf(c).toFixed(2);
      s += '<line class="' + (c === yMin ? 'chart-base' : 'chart-grid') + '" x1="' + m.l + '" x2="' + (W - m.r) + '" y1="' + y + '" y2="' + y + '"></line>';
      s += '<text class="axis-y" x="' + (m.l - 8) + '" y="' + (yOf(c) + 4).toFixed(2) + '" text-anchor="end">' + (c / 1000) + 'k</text>';
    });

    pts.forEach(function (p) {
      s += '<text class="axis-x" x="' + p.x.toFixed(2) + '" y="' + (H - 14) + '">' + p.kw + '</text>';
    });

    s += '<polyline class="clip-line" points="' + pts.map(function (p) { return p.x.toFixed(2) + ',' + p.y.toFixed(2); }).join(' ') + '"></polyline>';

    pts.forEach(function (p) {
      var tip = p.size + ' · ' + p.costTxt;
      if (p.rec) {
        s += '<line class="leader" x1="' + p.x.toFixed(2) + '" y1="26" x2="' + p.x.toFixed(2) + '" y2="' + (p.y - 12).toFixed(2) + '"></line>';
        s += '<circle class="clip-ring" cx="' + p.x.toFixed(2) + '" cy="' + p.y.toFixed(2) + '" r="10"></circle>';
        s += '<rect class="clip-rec" x="' + (p.x - 4).toFixed(2) + '" y="' + (p.y - 4).toFixed(2) + '" width="8" height="8"></rect>';
        s += '<text class="svg-label-strong" x="' + p.x.toFixed(2) + '" y="18" text-anchor="middle">RECOMMENDED · ' + p.size + ' · ' + p.costTxt + '</text>';
      } else {
        s += '<rect class="clip-pt" x="' + (p.x - 3.5).toFixed(2) + '" y="' + (p.y - 3.5).toFixed(2) + '" width="7" height="7"></rect>';
        s += '<text class="value-label" x="' + p.x.toFixed(2) + '" y="' + (p.y - 12).toFixed(2) + '">' + (p.cost / 1e6).toFixed(2) + 'M</text>';
      }
      // Larger invisible target on top of the marker, so it is easy to hover or tap (v3)
      s += '<rect class="clip-hit" data-tip="' + tip + '" x="' + (p.x - 11).toFixed(2) + '" y="' + (p.y - 11).toFixed(2) + '" width="22" height="22"></rect>';
    });

    s += '</svg>';
    host.innerHTML = s;
  }

  // ---------- Count-up for numeric KPIs (first view only) ----------

  function countUp(root) {
    if (reduceMotion || !root) return;
    var els = root.querySelectorAll('[data-to]');
    for (var i = 0; i < els.length; i++) {
      (function (el) {
        var to = parseFloat(el.getAttribute('data-to'));
        var dec = parseInt(el.getAttribute('data-dec') || '0', 10);
        function fmt(v) { return dec ? v.toFixed(dec) : Math.round(v).toLocaleString('en-US'); }
        var t0 = null;
        el.textContent = fmt(0);
        function step(ts) {
          if (t0 === null) t0 = ts;
          var p = Math.min(1, (ts - t0) / 600);
          el.textContent = p < 1 ? fmt(to * p) : fmt(to);
          if (p < 1) window.requestAnimationFrame(step);
        }
        window.requestAnimationFrame(step);
        setTimeout(function () { el.textContent = fmt(to); }, 700); // final value even if rAF is throttled
      })(els[i]);
    }
  }

  // ---------- Views ----------

  function viewProjects() {
    var rows = PROJECTS.map(function (p) {
      return '<tr class="clickable" tabindex="0" data-go="site">' +
        '<td>' + p.name + '</td>' +
        '<td data-label="Client">' + p.client + '</td>' +
        '<td data-label="Location">' + p.location + '</td>' +
        '<td class="num" data-label="Size">' + p.size + ' kWp</td>' +
        '<td class="num" data-label="Yield">' + (p.yieldTxt === '—' ? '<span class="muted">—</span>' : p.yieldTxt + ' kWh/yr') + '</td>' +
        '<td data-label="Status">' + statusTag(p.status) + '</td>' +
        '<td data-label="Updated">' + p.updated + '</td>' +
      '</tr>';
    }).join('');

    var totalTxt = TOTAL_KWP.toFixed(1);
    var hero = '' +
      '<div class="hero">' +
        '<div class="hero-kpis">' +
          '<div class="hero-kpi"><div class="hero-num"><span data-to="' + PROJECTS.length + '">' + PROJECTS.length + '</span></div>' +
            '<div class="hero-label">Projects</div></div>' +
          '<div class="hero-kpi"><div class="hero-num"><span data-to="' + totalTxt + '" data-dec="1">' + totalTxt + '</span>' +
            '<span class="hero-unit">kWp</span></div><div class="hero-label">Portfolio size</div></div>' +
          '<div class="hero-kpi"><div class="hero-num"><span data-to="' + SITE_COUNT + '">' + SITE_COUNT + '</span></div>' +
            '<div class="hero-label">Sites in Dhaka division</div></div>' +
        '</div>' +
        '<div class="hero-map">' + dhakaMapSvg() + '</div>' +
      '</div>';

    return '' +
      '<div class="page-head"><div>' +
        '<h1>Projects</h1>' +
        '<p class="sub">' + PROJECTS.length + ' projects · Demo EPC Ltd.</p>' +
      '</div>' +
        '<a class="btn btn-primary" href="#new">+ New project <span class="arr" aria-hidden="true">→</span></a>' +
      '</div>' +
      '<div class="stack">' +
        card(cardHead('Portfolio', 'FIG. 00 / OVERVIEW') + hero) +
        card(cardHead('Project register', 'TBL. 01 / REGISTER') +
          '<div class="table-wrap">' +
          '<table class="table">' +
            '<thead><tr>' +
              '<th>Project</th><th>Client</th><th>Location</th>' +
              '<th class="num">Size</th><th class="num">Yield</th><th>Status</th><th>Updated</th>' +
            '</tr></thead>' +
            '<tbody>' + rows + '</tbody>' +
          '</table>' +
          '</div>') +
      '</div>';
  }

  function viewSite() {
    return '' +
      '<div class="page-head"><div>' +
        '<h1>Site</h1>' +
        '<p class="sub">Rahman Textiles – Gazipur Roof A</p>' +
      '</div></div>' +
      '<div class="grid-site">' +
        card(cardHead('Location and roof', 'FIG. 02A / DATA') +
          '<div class="card-body"><dl class="kv">' +
            '<div><dt>Latitude</dt><dd class="mono">23.81</dd></div>' +
            '<div><dt>Longitude</dt><dd class="mono">90.41</dd></div>' +
            '<div><dt>Roof size</dt><dd>40 m × 25 m</dd></div>' +
            '<div><dt>Roof area</dt><dd>1,000 m²</dd></div>' +
            '<div><dt>Setback</dt><dd>1.0 m</dd></div>' +
            '<div><dt>Weather source</dt><dd>PVGIS-ERA5 TMY (2005–2023)</dd></div>' +
            '<div><dt>Albedo</dt><dd>0.25</dd></div>' +
          '</dl></div>') +
        card(cardHead('Roof plan', 'FIG. 02B / PLAN') +
          '<div class="card-body">' + roofPlaceholderSvg() +
            '<p class="caption">Placeholder. Roof outline only. Panel layout is on the Layout tab.</p>' +
          '</div>') +
        card(cardHead('Sun path', 'FIG. 02C / SUN PATH') +
          '<div class="card-body sun-body">' +
            '<div>' + sunPathSvg() + '</div>' +
            '<div>' +
              '<dl class="sun-legend">' + sunLegendHtml() + '</dl>' +
              '<p class="caption">Latitude 23.81°. Radius = 90° − elevation, azimuth clockwise from north. Hour ticks every hour of solar time.</p>' +
            '</div>' +
          '</div>', 'card-wide') +
      '</div>';
  }

  function viewLayout() {
    var tiltRows = TILTS.map(function (t) {
      var cls = t.selected ? ' class="selected"' : '';
      var row = '<tr' + cls + '>' +
        '<td>' + t.tilt + (t.selected ? '<span class="tag tag-sun">◆ Selected</span>' : '') + '</td>' +
        '<td class="num" data-label="Panels">' + t.panels + '</td>' +
        '<td class="num" data-label="kWp">' + t.kwp + '</td>' +
        '<td class="num" data-label="kWh/kWp">' + t.specific + '</td>' +
        '<td class="num" data-label="kWh/yr">' + t.annual + '</td>' +
      '</tr>';
      if (t.tilt === '0°') {
        row += '<tr class="note-row"><td colspan="5">Not recommended: soiling and water pooling.</td></tr>';
      }
      return row;
    }).join('');

    return '' +
      '<div class="page-head"><div>' +
        '<h1>Layout</h1>' +
        '<p class="sub">Panel rows on the roof, 10° tilt</p>' +
      '</div></div>' +
      '<div class="stack">' +
        card(cardHead('Roof top view', 'FIG. 03 / LAYOUT') +
          '<div class="card-body">' +
            '<div class="stat-strip">' +
              '<span>Panels <strong>247</strong></span>' +
              '<span>Capacity <strong>135.8 kWp</strong></span>' +
              '<span>Rows <strong>13 × 19</strong></span>' +
              '<span>Tilt <strong>10°</strong></span>' +
            '</div>' +
            '<div class="tip-host">' + layoutPlanSvg() + '</div>' +
            '<p class="caption">Dashed line: 1.0 m setback. Hatched row: first row. Panel 550 W mono PERC. Row pitch shown in plan view only; shading-based pitch comes from the engine.</p>' +
          '</div>') +
        card(cardHead('Tilt comparison', 'TBL. 03A / TILT') +
          '<div class="table-wrap"><table class="table">' +
            '<thead><tr>' +
              '<th>Tilt</th><th class="num">Panels</th><th class="num">kWp</th>' +
              '<th class="num">kWh/kWp</th><th class="num">kWh/yr</th>' +
            '</tr></thead>' +
            '<tbody>' + tiltRows + '</tbody>' +
          '</table></div>') +
        '<div class="callout">Best per panel is 30°, best per roof is 10°: 181,442 kWh/yr vs 147,570 kWh/yr at 30° (+23%) — more panels beat steeper panels.</div>' +
      '</div>';
  }

  function viewEnergy() {
    return '' +
      '<div class="page-head"><div>' +
        '<h1>Energy</h1>' +
        '<p class="sub">Rahman Textiles – Gazipur Roof A · 10° tilt</p>' +
      '</div></div>' +
      '<div class="kpi-grid">' +
        '<div class="kpi"><div class="kpi-label">Annual yield</div>' +
          '<div class="kpi-value"><span data-to="181442">181,442</span><span class="unit">kWh/yr</span></div></div>' +
        '<div class="kpi"><div class="kpi-label">Specific yield</div>' +
          '<div class="kpi-value"><span data-to="1336">1,336</span><span class="unit">kWh/kWp</span></div></div>' +
        '<div class="kpi"><div class="kpi-label">Performance ratio</div>' +
          '<div class="kpi-value"><span data-to="79">79</span>%</div></div>' +
        '<div class="kpi"><div class="kpi-label">Validated vs NREL SAM</div>' +
          '<div class="kpi-value">−0.0%<span class="unit">year</span></div>' +
          '<div class="kpi-foot">±1.4% max monthly</div></div>' +
      '</div>' +
      card(cardHead('Monthly yield', 'FIG. 04 / MONTHLY · MWH') +
        '<div class="card-body"><div class="chart-host tip-host" data-chart="monthly"></div></div>');
  }

  function viewInverter() {
    var rows = INVERTERS.map(function (inv) {
      var cls = inv.recommended ? ' class="selected"' : '';
      return '<tr' + cls + '>' +
        '<td>' + inv.size + (inv.recommended ? '<span class="tag tag-sun">◆ Recommended</span>' : '') + '</td>' +
        '<td class="num" data-label="DC/AC">' + inv.ratio + '</td>' +
        '<td class="num" data-label="kWh/yr">' + inv.annual + '</td>' +
        '<td class="num" data-label="Clipped">' + inv.clip + '</td>' +
        '<td class="num" data-label="10-yr cost">' + inv.cost + '</td>' +
      '</tr>';
    }).join('');

    return '' +
      '<div class="page-head"><div>' +
        '<h1>Inverter</h1>' +
        '<p class="sub">Inverter sizing for 135.8 kWp, 10-year cost in BDT</p>' +
      '</div></div>' +
      '<div class="stack">' +
        card(cardHead('Inverter sizing', 'TBL. 05 / SIZING') +
          '<div class="table-wrap"><table class="table">' +
            '<thead><tr>' +
              '<th>Size</th><th class="num">DC/AC</th><th class="num">kWh/yr</th>' +
              '<th class="num">Clipped</th><th class="num">10-yr cost</th>' +
            '</tr></thead>' +
            '<tbody>' + rows + '</tbody>' +
          '</table></div>') +
        card(cardHead('Clipping curve', 'FIG. 05A / CLIP') +
          '<div class="card-body"><div class="chart-host tip-host" data-chart="clip"></div>' +
            '<p class="caption">x: inverter size (kW). y: 10-year cost (BDT, thousands). Recommended size ringed.</p>' +
          '</div>') +
        '<div class="callout">Peak DC is 109.2 kW (80% of nameplate). 90 kW is cheapest on paper; 100 kW chosen because hourly data under-reports short clipping.</div>' +
      '</div>';
  }

  function viewStrings() {
    return '' +
      '<div class="page-head"><div>' +
        '<h1>Strings <span class="tag tag-review tag-inline">In progress</span></h1>' +
        '<p class="sub">String voltage checks against the selected inverter</p>' +
      '</div></div>' +
      '<div class="stack">' +
        card(cardHead('Planned checks', 'TBL. 06A / CHECKS') +
          '<div class="table-wrap"><table class="table">' +
            '<thead><tr><th>Check</th><th>Criterion</th><th class="num">Value</th><th>Status</th></tr></thead>' +
            '<tbody>' +
              '<tr class="muted-row"><td>Voc at coldest morning</td><td data-label="Criterion">Below 1,100 V (inverter maximum)</td>' +
                '<td class="num placeholder" data-label="Value">—</td><td data-label="Status"><span class="label-soon">Coming in next release</span></td></tr>' +
              '<tr class="muted-row"><td>Vmp at hottest day</td><td data-label="Criterion">Inside inverter MPPT window</td>' +
                '<td class="num placeholder" data-label="Value">—</td><td data-label="Status"><span class="label-soon">Coming in next release</span></td></tr>' +
            '</tbody>' +
          '</table></div>') +
        card(cardHead('Panel datasheet', 'TBL. 06B / MODULE') +
          '<div class="card-body"><dl class="kv">' +
            '<div><dt>Module type</dt><dd>550 W mono PERC</dd></div>' +
            '<div><dt>Voc</dt><dd class="mono">49.9 V</dd></div>' +
            '<div><dt>Vmp</dt><dd class="mono">41.9 V</dd></div>' +
            '<div><dt>Isc</dt><dd class="mono">14.0 A</dd></div>' +
            '<div><dt>Imp</dt><dd class="mono">13.13 A</dd></div>' +
            '<div><dt>Temp. coefficient γ</dt><dd class="mono">−0.35 %/°C</dd></div>' +
          '</dl></div>') +
      '</div>';
  }

  function viewFinancials() {
    return '' +
      '<div class="page-head"><div>' +
        '<h1>Financials</h1>' +
        '<p class="sub">Rahman Textiles – Gazipur Roof A</p>' +
      '</div></div>' +
      '<div class="banner">Tariff and price data pending (BERC / supplier quotes).</div>' +
      '<div class="kpi-grid">' +
        '<div class="kpi kpi-pending"><div class="kpi-label">CAPEX</div><div class="kpi-value">—<span class="unit">৳</span></div><div class="kpi-foot">Pending supplier quotes</div></div>' +
        '<div class="kpi kpi-pending"><div class="kpi-label">Payback</div><div class="kpi-value">—<span class="unit">years</span></div><div class="kpi-foot">Pending tariff data</div></div>' +
        '<div class="kpi kpi-pending"><div class="kpi-label">NPV</div><div class="kpi-value">—<span class="unit">৳</span></div><div class="kpi-foot">Pending discount rate</div></div>' +
        '<div class="kpi kpi-pending"><div class="kpi-label">LCOE</div><div class="kpi-value">—<span class="unit">৳/kWh</span></div><div class="kpi-foot">Pending tariff data</div></div>' +
      '</div>' +
      card(cardHead('Assumptions', 'TBL. 07 / ASSUMPTIONS · READ-ONLY') +
        '<div class="table-wrap"><table class="table">' +
          '<thead><tr><th>Parameter</th><th class="num">Value</th><th>Unit</th></tr></thead>' +
          '<tbody>' +
            '<tr><td>System size</td><td class="num" data-label="Value"><input class="input" type="text" value="135.8" disabled aria-label="System size"></td><td data-label="Unit">kWp</td></tr>' +
            '<tr><td>Annual yield</td><td class="num" data-label="Value"><input class="input" type="text" value="181,442" disabled aria-label="Annual yield"></td><td data-label="Unit">kWh/yr</td></tr>' +
            '<tr><td>Tariff</td><td class="num" data-label="Value"><input class="input" type="text" placeholder="—" disabled aria-label="Tariff"></td><td data-label="Unit">৳/kWh</td></tr>' +
            '<tr><td>Module and inverter prices</td><td class="num" data-label="Value"><input class="input" type="text" placeholder="—" disabled aria-label="Module and inverter prices"></td><td data-label="Unit">৳</td></tr>' +
            '<tr><td>Discount rate</td><td class="num" data-label="Value"><input class="input" type="text" placeholder="—" disabled aria-label="Discount rate"></td><td data-label="Unit">%</td></tr>' +
            '<tr><td>Panel degradation</td><td class="num" data-label="Value"><input class="input" type="text" placeholder="—" disabled aria-label="Panel degradation"></td><td data-label="Unit">%/yr</td></tr>' +
          '</tbody>' +
        '</table></div>'
      );
  }

  function viewProposal() {
    return '' +
      '<div class="page-head"><div>' +
        '<h1>Proposal</h1>' +
        '<p class="sub">Preview, A4 layout</p>' +
      '</div>' +
        '<button class="btn btn-primary" type="button" data-toast="Export available after Round 2.">Export PDF <span class="arr" aria-hidden="true">→</span></button>' +
      '</div>' +
      '<article class="sheet" aria-label="Proposal preview">' + REG +
        '<div class="sheet-head">' +
          '<div><h2>Rooftop solar design proposal</h2><div class="sub">Prepared by Demo EPC Ltd. with Azimuth AI</div></div>' +
          '<span class="tag tag-draft">Draft</span>' +
        '</div>' +
        '<h3>Client and site</h3>' +
        '<dl class="kv">' +
          '<div><dt>Client</dt><dd>Rahman Textiles</dd></div>' +
          '<div><dt>Site</dt><dd>Gazipur Roof A, Gazipur (23.81, 90.41)</dd></div>' +
          '<div><dt>Roof</dt><dd>40 m × 25 m, 1,000 m², 1.0 m setback</dd></div>' +
        '</dl>' +
        '<h3>System summary</h3>' +
        '<dl class="kv">' +
          '<div><dt>System size</dt><dd>135.8 kWp</dd></div>' +
          '<div><dt>Modules</dt><dd>247 × 550 W mono PERC, 10° tilt</dd></div>' +
          '<div><dt>Inverter</dt><dd>100 kW, DC/AC 1.36</dd></div>' +
          '<div><dt>Annual yield</dt><dd>181,442 kWh/yr</dd></div>' +
          '<div><dt>Specific yield</dt><dd>1,336 kWh/kWp</dd></div>' +
          '<div><dt>Performance ratio</dt><dd>79%</dd></div>' +
        '</dl>' +
        '<h3>Financial summary</h3>' +
        '<p class="muted">Pending tariff and price data (BERC / supplier quotes).</p>' +
        '<div class="sign-row">' +
          '<div class="sign-line"><strong>Demo EPC Ltd.</strong>Authorised signature and date</div>' +
          '<div class="sign-line"><strong>Client acceptance</strong>Signature and date</div>' +
        '</div>' +
        '<div class="tblock">' +
          '<div><span>Project</span><b>Rahman Textiles – Gazipur Roof A</b></div>' +
          '<div><span>Org</span><b>Demo EPC Ltd.</b></div>' +
          '<div><span>Sheet</span><b>08 / 08</b></div>' +
          '<div><span>Rev</span><b>A</b></div>' +
          '<div><span>Drawn</span><b>SA</b></div>' +
          '<div><span>Date</span><b>01.12.2026</b></div>' +
        '</div>' +
      '</article>';
  }

  var VIEWS = {
    projects: viewProjects,
    site: viewSite,
    layout: viewLayout,
    energy: viewEnergy,
    inverter: viewInverter,
    strings: viewStrings,
    financials: viewFinancials,
    proposal: viewProposal
  };

  // ---------- Routing and shell ----------

  function currentRoute() {
    var key = (location.hash || '').replace(/^#/, '');
    return ROUTES.indexOf(key) >= 0 ? key : 'projects';
  }

  function setActiveNav(key) {
    var links = document.querySelectorAll('[data-route]');
    for (var i = 0; i < links.length; i++) {
      var on = links[i].getAttribute('data-route') === key;
      links[i].classList.toggle('active', on);
      if (on) { links[i].setAttribute('aria-current', 'page'); }
      else { links[i].removeAttribute('aria-current'); }
    }
    // The More tab is active while one of its routes is showing (mobile tab bar)
    var more = $('#tabMore');
    if (more) { more.classList.toggle('active', MORE_ROUTES.indexOf(key) >= 0); }
  }

  function setSheetNo(key) {
    var el = $('#sheetNo');
    var mobile = $('#mSheet');
    if (key === 'new') {
      if (el) { el.textContent = 'SHEET NEW · 01 / 05'; }
      if (mobile) { mobile.textContent = 'NEW PROJECT'; }
      return;
    }
    // Eight drawing sheets. The wizard (#new) is not one of them.
    var num = pad2(ROUTES.indexOf(key) + 1) + ' / ' + pad2(ROUTES.length - 1);
    if (el) { el.textContent = 'SHEET ' + num; }
    // Mobile top bar shows the same position as "04/08 ENERGY"
    if (mobile) { mobile.textContent = num.replace(' / ', '/') + ' ' + key.toUpperCase(); }
  }

  // Opens or closes the More sheet (mobile). The menu button and the More tab both use it.
  function setMenu(open) {
    var sheet = $('#moreSheet');
    var scrim = $('#scrim');
    var btn = $('#menuBtn');
    var tab = $('#tabMore');
    if (!sheet || !scrim) return;
    sheet.classList.toggle('open', open);
    if (open) {
      scrim.classList.add('show');
    } else if (!(window.AzimuthAssistant && window.AzimuthAssistant.isOpen())) {
      scrim.classList.remove('show');
    }
    [btn, tab].forEach(function (el) {
      if (el) { el.setAttribute('aria-expanded', open ? 'true' : 'false'); }
    });
    if (btn) { btn.setAttribute('aria-label', open ? 'Close menu' : 'Open menu'); }
  }

  // ---------- Theme (DESIGN_V4): dark by default, light on request, saved per browser ----------

  function getTheme() {
    try { return localStorage.getItem(THEME_KEY) === 'light' ? 'light' : 'dark'; }
    catch (e) { return 'dark'; }
  }

  function applyTheme(theme, save) {
    var root = document.documentElement;
    // Colours fade over 250 ms: the class is on while the attribute changes, then removed
    root.classList.add('is-theming');
    root.setAttribute('data-theme', theme);
    clearTimeout(applyTheme.timer);
    applyTheme.timer = setTimeout(function () { root.classList.remove('is-theming'); }, 300);
    if (save) {
      try { localStorage.setItem(THEME_KEY, theme); } catch (e) { /* storage blocked: keep it for this page only */ }
    }
    var meta = document.querySelector('meta[name="theme-color"]');
    if (meta) { meta.setAttribute('content', theme === 'light' ? '#EEF1F5' : '#070D18'); }
    var toggle = $('#themeBtn');
    if (toggle) {
      var next = theme === 'light' ? 'dark' : 'light';
      toggle.setAttribute('aria-label', 'Switch to ' + next + ' theme');
      toggle.setAttribute('title', 'Switch to ' + next + ' theme');
    }
    Array.prototype.forEach.call(document.querySelectorAll('[data-theme-set]'), function (b) {
      b.setAttribute('aria-pressed', b.getAttribute('data-theme-set') === theme ? 'true' : 'false');
    });
  }

  // PV module background: a 6 x 10 cell module tiled over the page, with busbars. Masked to the top-right corner.
  function buildPvBackground() {
    var host = $('#pvBg');
    if (!host) return;
    var cell = 22, cols = 6, rows = 10;
    var tileW = cols * cell, tileH = rows * cell;
    var cells = '', gaps = '', busbars = '';
    for (var r = 0; r < rows; r++) {
      for (var c = 0; c < cols; c++) {
        var x = c * cell + 1, y = r * cell + 1;
        cells += '<rect class="pv-cell" x="' + x + '" y="' + y + '" width="20" height="20" rx="2"></rect>';
        // three thin silver busbars per cell
        busbars += 'M' + (x + 5) + ' ' + (y + 1) + 'V' + (y + 21) + 'M' + (x + 10) + ' ' + (y + 1) + 'V' + (y + 21) +
          'M' + (x + 15) + ' ' + (y + 1) + 'V' + (y + 21);
        // tiny diamond gap where four cells meet (mono PERC corner)
        if (c < cols - 1 && r < rows - 1) {
          var gx = (c + 1) * cell, gy = (r + 1) * cell;
          gaps += 'M' + gx + ' ' + (gy - 2.5) + 'L' + (gx + 2.5) + ' ' + gy + 'L' + gx + ' ' + (gy + 2.5) + 'L' + (gx - 2.5) + ' ' + gy + 'Z';
        }
      }
    }
    host.innerHTML = '<svg xmlns="http://www.w3.org/2000/svg" width="100%" height="100%" aria-hidden="true" focusable="false">' +
      '<defs><pattern id="pvTile" width="' + tileW + '" height="' + tileH + '" patternUnits="userSpaceOnUse">' +
        cells +
        '<path class="pv-gap" d="' + gaps + '"></path>' +
        '<path class="pv-busbar" d="' + busbars + '"></path>' +
      '</pattern></defs>' +
      '<rect width="100%" height="100%" fill="url(#pvTile)"></rect>' +
    '</svg>';
  }

  // ---------- Tooltips and tap states (charts and drawings) ----------

  function forEachNode(list, fn) { Array.prototype.forEach.call(list, fn); }

  function ensureTip(host) {
    var tip = host.querySelector(':scope > .chart-tip');
    if (!tip) {
      tip = document.createElement('div');
      tip.className = 'chart-tip';
      tip.setAttribute('aria-hidden', 'true');
      host.appendChild(tip);
    }
    return tip;
  }

  function hideTips() {
    forEachNode(document.querySelectorAll('.tip-host > .chart-tip.show'), function (t) { t.classList.remove('show'); });
    forEachNode(document.querySelectorAll('.tip-host.is-dim'), function (h) { h.classList.remove('is-dim'); });
    forEachNode(document.querySelectorAll('.tip-host .bar.is-on, .tip-host .bar-best.is-on'), function (b) { b.classList.remove('is-on'); });
  }

  // Shows the tooltip above a [data-tip] element, or below it when there is no room above.
  function showTip(el) {
    var host = el.closest('.tip-host');
    if (!host) return;
    hideTips();
    var tip = ensureTip(host);
    tip.textContent = el.getAttribute('data-tip');
    tip.classList.add('show');
    if (el.classList.contains('bar') || el.classList.contains('bar-best')) {
      host.classList.add('is-dim');
      el.classList.add('is-on');
    }
    var hr = host.getBoundingClientRect();
    var er = el.getBoundingClientRect();
    var tw = tip.offsetWidth, th = tip.offsetHeight;
    var left = er.left + er.width / 2 - hr.left - tw / 2;
    left = Math.max(4, Math.min(left, host.clientWidth - tw - 4));
    var top = er.top - hr.top - th - 8;
    if (top < 0) { top = er.bottom - hr.top + 8; }
    tip.style.left = left + 'px';
    tip.style.top = top + 'px';
  }

  // Tap on a sun-path arc or a layout row keeps its highlight on; a second tap clears it.
  function toggleOn(el, selector) {
    var on = !el.classList.contains('is-on');
    var svg = el.closest('svg');
    if (svg) { forEachNode(svg.querySelectorAll(selector + '.is-on'), function (n) { n.classList.remove('is-on'); }); }
    el.classList.toggle('is-on', on);
  }

  var seenRoutes = {};

  function render() {
    var key = currentRoute();
    var view = $('#view');
    hideTips();
    // Leaving the wizard: remove its maps and timers before the page is replaced
    if (window.AzimuthWizard) { window.AzimuthWizard.unmount(); }
    if (key === 'new') {
      window.AzimuthWizard.mount(view);
    } else {
      view.innerHTML = VIEWS[key]();
    }
    setActiveNav(key);
    setSheetNo(key);
    setMenu(false);
    // On the wizard the sticky footer takes the bottom of the screen, so the floating assistant button steps aside
    document.documentElement.classList.toggle('is-wizard', key === 'new');
    if (window.AzimuthAssistant) { window.AzimuthAssistant.setRoute(key); }
    window.scrollTo(0, 0);
    view.focus({ preventScroll: true });
    if (key === 'energy') { drawMonthlyChart(); }
    if (key === 'inverter') { drawClipChart(); }
    if (key !== 'new' && !seenRoutes[key]) {
      seenRoutes[key] = true;
      countUp(view);
    }
  }

  // Scrim click and Escape close whatever is open: the More sheet and the assistant
  function closeAll() {
    setMenu(false);
    if (window.AzimuthAssistant) { window.AzimuthAssistant.close(); }
  }

  // Shared with wizard.js and assistant.js
  window.Azimuth = {
    toast: function (msg) { toast(msg); },
    closeAll: closeAll
  };

  var resizeTimer = null;
  function onResize() {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(function () {
      var key = currentRoute();
      if (key === 'energy') { drawMonthlyChart(); }
      if (key === 'inverter') { drawClipChart(); }
    }, 120);
  }

  // Clicks: toast for unbuilt actions, row navigation, menu and scrim, and tap states.
  document.addEventListener('click', function (e) {
    var themeBtn = e.target.closest ? e.target.closest('[data-theme-toggle]') : null;
    if (themeBtn) { applyTheme(document.documentElement.getAttribute('data-theme') === 'light' ? 'dark' : 'light', true); }
    var themeSet = e.target.closest ? e.target.closest('[data-theme-set]') : null;
    if (themeSet) { applyTheme(themeSet.getAttribute('data-theme-set'), true); }

    var el = e.target.closest('[data-toast],[data-go],[data-menu],[data-close]');
    if (el) {
      if (el.hasAttribute('data-toast')) { toast(el.getAttribute('data-toast')); }
      if (el.hasAttribute('data-go')) { location.hash = '#' + el.getAttribute('data-go'); }
      if (el.hasAttribute('data-menu')) {
        setMenu(!$('#moreSheet').classList.contains('open'));
      }
      if (el.hasAttribute('data-close')) { closeAll(); }
    }
    var arc = e.target.closest ? e.target.closest('.arc-g') : null;
    if (arc) { toggleOn(arc, '.arc-g'); }
    var row = e.target.closest ? e.target.closest('.prow') : null;
    if (row) { toggleOn(row, '.prow'); }
  });

  // Hover tooltips for bars, inverter markers and layout rows (mouse). Touch shows on tap.
  document.addEventListener('pointerover', function (e) {
    if (e.pointerType === 'touch') return;
    var el = e.target.closest ? e.target.closest('[data-tip]') : null;
    if (el) { showTip(el); } else { hideTips(); }
  });
  document.addEventListener('pointerout', function (e) {
    if (e.pointerType === 'touch') return;
    if (!e.relatedTarget) { hideTips(); }
  });
  document.addEventListener('pointerdown', function (e) {
    if (e.pointerType !== 'touch') return;
    var el = e.target.closest ? e.target.closest('[data-tip]') : null;
    if (el) { showTip(el); } else { hideTips(); }
  });

  // Keyboard: Enter on a clickable table row, Escape closes the More sheet and the assistant.
  document.addEventListener('keydown', function (e) {
    if (e.key === 'Enter' && e.target.hasAttribute && e.target.hasAttribute('data-go')) {
      location.hash = '#' + e.target.getAttribute('data-go');
    }
    if (e.key === 'Escape') { closeAll(); }
  });

  window.addEventListener('hashchange', render);
  window.addEventListener('resize', onResize);
  // The theme attribute is already set by the inline script in index.html; this keeps the controls in step
  applyTheme(getTheme(), false);
  buildPvBackground();
  document.addEventListener('DOMContentLoaded', render);
  if (document.readyState !== 'loading') { render(); }
})();
