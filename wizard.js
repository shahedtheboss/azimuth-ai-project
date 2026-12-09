/* Azimuth AI: New project wizard (DESIGN_V4 section 2).
   Front end only. Five steps, values kept in one JS state object, Leaflet maps for the site and the roof trace.
   There is no calculation here: the generate step only shows a staged progress list, then opens #layout. */
(function () {
  'use strict';

  var DEG = Math.PI / 180;
  var TILE_URL = 'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}';
  var DHAKA = [23.81, 90.41];
  var GAZIPUR = [23.99, 90.42];

  var STEPS = ['Site', 'Roof', 'Load', 'Goals', 'Review'];
  var STEP_TITLES = ['Project site', 'Roof geometry', 'Electrical load', 'Design goals', 'Review and generate'];
  var UTILITIES = ['DESCO', 'DPDC', 'BREB/PBS', 'NESCO', 'WZPDCL'];
  var DISTRICTS = ['Dhaka', 'Gazipur', 'Narayanganj', 'Narsingdi', 'Munshiganj', 'Tangail', 'Kishoreganj', 'Manikganj'];
  var ROOF_TYPES = ['Flat RCC', 'Metal shed', 'Other'];
  var OBSTACLES = ['Water tank', 'Vent or pipe', 'AC unit', 'Parapet', 'Other'];
  var TARIFFS = ['LT-A residential', 'LT-C commercial', 'MT industrial', 'HT industrial'];
  var GOALS = [
    { id: 'net', title: 'Net metering', desc: 'Export surplus power to the grid.' },
    { id: 'self', title: 'Self-consumption', desc: 'Use most of the power on site.' },
    { id: 'backup', title: 'Backup priority', desc: 'Keep key loads running in outages.' }
  ];
  var BATTERY = ['0', '2', '4', '8'];
  var PANELS = [['any', 'Any'], ['mono', 'Tier-1 mono PERC'], ['topcon', 'TOPCon']];
  var MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  // Sample monthly use so the bill step can be walked through quickly. Editable.
  var DEFAULT_KWH = ['9800', '9200', '10400', '10100', '9600', '8700', '8400', '8200', '8600', '9300', '9500', '9900'];
  var GEN_LINES = ['Fetching weather data…', 'Fitting panels…', 'Simulating 8,760 hours…', 'Sizing inverter…'];
  var GEN_STEP_MS = 600;   // each line ticks every 0.6 s
  var GEN_NAV_MS = 2500;   // then the page opens #layout

  var REG = '<i class="reg reg-tl" aria-hidden="true"></i><i class="reg reg-tr" aria-hidden="true"></i>' +
    '<i class="reg reg-bl" aria-hidden="true"></i><i class="reg reg-br" aria-hidden="true"></i>';

  // ---------- State ----------

  function blank12() { return ['', '', '', '', '', '', '', '', '', '', '', '']; }

  function freshState() {
    return {
      step: 0,
      done: [false, false, false, false, false],
      generating: false,
      site: { name: '', client: '', utility: '', district: '', lat: null, lon: null },
      roof: { mode: 'dims', length: '', width: '', type: 'Flat RCC', storeys: '', setback: '1.0', obstacles: [], trace: [] },
      load: { kw: '', tariff: 'LT-A residential', unit: 'kWh', kwh: DEFAULT_KWH.slice(), tk: blank12(), photo: null, daytime: 40, diesel: false },
      goals: { goal: 'net', budget: '', battery: '0', payback: 5, panel: 'mono' }
    };
  }

  var state = freshState();
  var root = null;
  var maps = [];
  var siteMap = null, traceMap = null, traceLayer = null;
  var timers = [];

  // ---------- Helpers ----------

  function esc(v) {
    return String(v).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function pad2(n) { return n < 10 ? '0' + n : String(n); }
  function toNum(v) { var n = parseFloat(String(v).replace(/,/g, '')); return isFinite(n) ? n : NaN; }
  function isPos(v) { var n = toNum(v); return !isNaN(n) && n > 0; }
  function isNonNeg(v) { var n = toNum(v); return !isNaN(n) && n >= 0; }
  function fmt(n, dec) {
    return Number(n).toLocaleString('en-US', { minimumFractionDigits: dec || 0, maximumFractionDigits: dec || 0 });
  }
  function keysOf(o) { return Object.keys(o); }
  function toast(msg) { if (window.Azimuth && window.Azimuth.toast) { window.Azimuth.toast(msg); } }

  function getPath(path) {
    var keys = path.split('.'), obj = state;
    for (var i = 0; i < keys.length; i++) { obj = obj[keys[i]]; }
    return obj;
  }
  function setPath(path, value) {
    var keys = path.split('.'), obj = state;
    for (var i = 0; i < keys.length - 1; i++) { obj = obj[keys[i]]; }
    obj[keys[keys.length - 1]] = value;
  }

  // Area of a lat/lon polygon in m^2: local flat projection around the first corner, then the shoelace formula.
  function polyAreaM2(pts) {
    if (pts.length < 3) { return 0; }
    var R = 6371000;
    var lat0 = pts[0][0] * DEG, lon0 = pts[0][1] * DEG, latRef = pts[0][0] * DEG;
    var xy = pts.map(function (p) {
      return [(p[1] * DEG - lon0) * R * Math.cos(lat0), (p[0] * DEG - latRef) * R];
    });
    var a = 0;
    for (var i = 0; i < xy.length; i++) {
      var j = (i + 1) % xy.length;
      a += xy[i][0] * xy[j][1] - xy[j][0] * xy[i][1];
    }
    return Math.abs(a) / 2;
  }

  function roundTo(v, d) { var k = Math.pow(10, d); return Math.round(v * k) / k; }

  function mapOffline() {
    return '<div class="map-offline" role="note">Map needs an internet connection (Leaflet and Esri imagery). The fields still work.</div>';
  }

  // ---------- Validation (front end only; no engineering rules) ----------

  function validateStep(i) {
    var e = {}, s = state;
    if (i === 0) {
      if (!s.site.name.trim()) { e.name = 'Enter a project name.'; }
      if (!s.site.client.trim()) { e.client = 'Enter the client company.'; }
      if (s.site.lat === null) { e.pin = 'Tap the map to drop the roof pin.'; }
      if (!s.site.utility) { e.utility = 'Choose a utility.'; }
      if (!s.site.district) { e.district = 'Choose a district.'; }
    } else if (i === 1) {
      if (s.roof.mode === 'dims') {
        if (!isPos(s.roof.length)) { e.length = 'Enter the N–S length in metres.'; }
        if (!isPos(s.roof.width)) { e.width = 'Enter the E–W width in metres.'; }
        if (!isPos(s.roof.storeys)) { e.storeys = 'Enter at least 1 storey.'; }
        if (!isNonNeg(s.roof.setback)) { e.setback = 'Setback must be 0 m or more.'; }
      } else if (s.roof.trace.length < 3) {
        e.trace = 'Trace at least 3 corners on the map.';
      }
    } else if (i === 2) {
      if (!isPos(s.load.kw)) { e.kw = 'Enter the sanctioned load in kW.'; }
      var arr = s.load.unit === 'kWh' ? s.load.kwh : s.load.tk;
      for (var m = 0; m < 12; m++) {
        if (!isNonNeg(arr[m])) {
          e.bills = (s.load.unit === 'kWh' ? 'Enter all 12 months in kWh. ' : 'Enter all 12 months in ৳. ') +
            'Missing: ' + MONTHS[m] + '.';
          break;
        }
      }
    } else if (i === 3) {
      if (!isPos(s.goals.budget)) { e.budget = 'Enter a budget in ৳ lakh.'; }
    }
    return e;
  }

  function clearErr(key) {
    if (!root) return;
    var err = root.querySelector('[data-err="' + key + '"]');
    if (err) { err.textContent = ''; }
    var inp = root.querySelector('[data-key="' + key + '"]');
    if (inp) { inp.removeAttribute('aria-invalid'); }
  }

  function showErrors(e) {
    keysOf(e).forEach(function (key) {
      var err = root.querySelector('[data-err="' + key + '"]');
      if (err) { err.textContent = e[key]; }
    });
    var first = keysOf(e)[0];
    var inp = root.querySelector('[data-key="' + first + '"]');
    keysOf(e).forEach(function (key) {
      var el = root.querySelector('[data-key="' + key + '"]');
      if (el) { el.setAttribute('aria-invalid', 'true'); }
    });
    if (inp) { inp.focus(); }
  }

  // ---------- Navigation between steps ----------

  function goNext() {
    if (state.generating) return;
    var e = validateStep(state.step);
    if (keysOf(e).length) { renderAll(); showErrors(e); return; }
    state.done[state.step] = true;
    if (state.step < 4) { state.step += 1; renderAll(); }
  }

  function goBack() {
    if (state.generating || state.step === 0) return;
    state.step -= 1;
    renderAll();
  }

  function goStep(i) {
    if (state.generating || i === state.step) return;
    var allBefore = state.done.slice(0, i).every(Boolean);
    if (i < state.step || allBefore) { state.step = i; renderAll(); }
  }

  function generate() {
    if (state.generating) return;
    for (var i = 0; i < 4; i++) {
      var e = validateStep(i);
      if (keysOf(e).length) {
        state.step = i;
        renderAll();
        showErrors(e);
        return;
      }
    }
    state.generating = true;
    state.done[4] = true;
    var btn = root.querySelector('[data-gen]');
    if (btn) { btn.disabled = true; btn.textContent = 'Generating…'; }
    var back = root.querySelector('[data-back]');
    if (back) { back.disabled = true; }
    var list = root.querySelector('#genList');
    if (!list) return;
    list.hidden = false;
    var items = list.querySelectorAll('li');
    items[0].classList.add('is-on');
    for (var k = 0; k < GEN_LINES.length; k++) {
      (function (idx) {
        timers.push(setTimeout(function () {
          items[idx].classList.remove('is-on');
          items[idx].classList.add('is-done');
          if (idx + 1 < items.length) { items[idx + 1].classList.add('is-on'); }
        }, (idx + 1) * GEN_STEP_MS));
      })(k);
    }
    var minWait = new Promise(function (resolve) { timers.push(setTimeout(resolve, GEN_NAV_MS)); });
    Promise.all([minWait, requestDesign(buildRequest())]).then(function (out) {
      var res = out[1];
      var A = window.Azimuth;
      if (res && res.error) {                 // the engine refused the inputs: stay here and say why
        state.generating = false;
        renderAll();
        if (A) { A.toast('Design failed: ' + res.error); }
        return;
      }
      if (res && A && A.setDesign) {
        A.setDesign(res, true);
      } else if (A) {
        A.toast('Design server not running, so the sample design is shown. Start it with: uvicorn api.main:app');
      }
      location.hash = '#layout';
    });
  }

  // ---------- Talking to the engine (api/main.py) ----------

  var TK_PER_KWH = 12;        // ⚠ placeholder: converts bills entered in taka to kWh

  // Roof size in metres. Traced roofs become a rectangle with the same area and the same N–S / E–W proportions.
  function roofDims() {
    var r = state.roof;
    if (r.mode !== 'trace') { return { ns: toNum(r.length), ew: toNum(r.width) }; }
    var pts = r.trace, R = 6371000, lat0 = pts[0][0] * DEG;
    var ys = pts.map(function (p) { return p[0] * DEG * R; });
    var xs = pts.map(function (p) { return p[1] * DEG * R * Math.cos(lat0); });
    var ns = Math.max.apply(null, ys) - Math.min.apply(null, ys);
    var ew = Math.max.apply(null, xs) - Math.min.apply(null, xs);
    var k = Math.sqrt(polyAreaM2(pts) / Math.max(ns * ew, 1));
    return { ns: Math.max(ns * k, 4), ew: Math.max(ew * k, 4) };
  }

  function buildRequest() {
    var s = state, kw = toNum(s.load.kw), hours = toNum(s.goals.battery) || 0;
    var critical = hours > 0 ? Math.max(1, Math.round(kw * 0.1)) : 0;      // ⚠ placeholder: 10 % of sanctioned load
    var batt = hours > 0 ? Math.ceil(critical * hours / (0.9 * 0.95) / 5) * 5 : 0;
    var bills = s.load.unit === 'kWh'
      ? s.load.kwh.map(toNum)
      : s.load.tk.map(function (t) { return toNum(t) / TK_PER_KWH; });
    var roof = roofDims();
    return {
      project_name: s.site.name || 'New project',
      client: s.site.client || '',
      lat: s.site.lat, lon: s.site.lon,
      roof: { length_ns_m: roof.ns, width_ew_m: roof.ew, setback_m: toNum(s.roof.setback) || 0 },
      monthly_kwh: bills,
      sanctioned_load_kw: kw,
      transformer_kva: Math.max(25, Math.round(kw * 1.25)),               // ⚠ placeholder
      critical_load_kw: critical,
      backup_hours: hours,
      genset_kw: s.load.diesel ? Math.round(kw * 0.5) : 0,                // ⚠ placeholder
      storeys: Math.max(1, Math.round(toNum(s.roof.storeys) || 2)),
      roof_polygon: s.roof.mode === 'trace' && s.roof.trace.length >= 3 ? s.roof.trace : null,
      context_buildings: s.roof.mode === 'trace' ? (s.site.context || []).slice(0, 100) : null,
      batteries_kwh: hours > 0 ? [0, batt, batt * 2] : [0]
    };
  }

  // Resolves to the design, to {error: text} if the engine refused, or to null if there is no server.
  function requestDesign(body) {
    if (!window.fetch || location.protocol === 'file:') { return Promise.resolve(null); }
    return fetch('api/design', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
      .then(function (r) {
        if (r.ok) { return r.json(); }
        if (r.status === 404 || r.status === 405) { return null; }       // static hosting: no API here
        return r.json().then(function (j) {
          var d = j && j.detail;
          return { error: typeof d === 'string' ? d : 'Please check the inputs (' + r.status + ').' };
        }, function () { return { error: 'Server error ' + r.status }; });
      })
      .catch(function () { return null; });
  }

  // ---------- Field builders ----------

  function textInput(path, key, label, extra) {
    return '<div class="wiz-field"><label class="wiz-label" for="f-' + key + '">' + label + '</label>' +
      '<input class="wiz-input" id="f-' + key + '" type="text" data-key="' + key + '" data-bind="' + path + '" ' +
      'value="' + esc(getPath(path)) + '" ' + (extra || '') + '>' +
      '<p class="wiz-err" data-err="' + key + '"></p></div>';
  }

  function selectInput(path, key, label, list, placeholder) {
    var current = String(getPath(path));
    var opts = (placeholder ? '<option value="">' + esc(placeholder) + '</option>' : '') + list.map(function (o) {
      var pair = Array.isArray(o) ? o : [o, o];
      return '<option value="' + esc(pair[0]) + '"' + (current === String(pair[0]) ? ' selected' : '') + '>' + esc(pair[1]) + '</option>';
    }).join('');
    return '<div class="wiz-field"><label class="wiz-label" for="f-' + key + '">' + label + '</label>' +
      '<select class="wiz-input" id="f-' + key + '" data-key="' + key + '" data-bind="' + path + '">' + opts + '</select>' +
      '<p class="wiz-err" data-err="' + key + '"></p></div>';
  }

  function readonlyField(id, label, value, placeholder) {
    return '<div class="wiz-field"><label class="wiz-label" for="' + id + '">' + label + '</label>' +
      '<input class="wiz-input" id="' + id + '" type="text" readonly value="' + esc(value) + '" placeholder="' + esc(placeholder) + '"></div>';
  }

  function segButtons(group, items, current, attr) {
    return items.map(function (it) {
      var v = Array.isArray(it) ? it[0] : it;
      var label = Array.isArray(it) ? it[1] : it;
      var on = String(current) === String(v);
      return '<button class="seg-btn" type="button" ' + attr + '="' + esc(v) + '" aria-pressed="' + (on ? 'true' : 'false') + '">' + esc(label) + '</button>';
    }).join('');
  }

  // ---------- Step bodies ----------

  function siteBody() {
    var s = state.site;
    return '' +
      '<div class="wiz-grid">' +
        textInput('site.name', 'name', 'Project name', 'placeholder="e.g. Rahman Textiles – Gazipur Roof A" autocomplete="off"') +
        textInput('site.client', 'client', 'Client company', 'placeholder="e.g. Rahman Textiles" autocomplete="off"') +
      '</div>' +
      '<div class="wiz-field"><label class="wiz-label" for="f-search">Address search</label>' +
        '<div class="wiz-row"><input class="wiz-input" id="f-search" type="search" autocomplete="off" ' +
        'placeholder="Type an address, then press Enter">' +
        '<button class="btn btn-secondary wiz-search-btn" type="button" data-search>Search</button></div></div>' +
      '<div class="wiz-field"><div class="wiz-map-wrap">' +
        '<div class="wiz-map" id="siteMap" role="region" aria-label="Site map. Tap to drop the roof pin."></div>' +
        mapOffline() +
      '</div>' +
      '<p class="wiz-map-note">Tap the map to drop the roof pin. Imagery: Esri World Imagery.</p>' +
      '<p class="wiz-err" data-err="pin"></p></div>' +
      '<div class="wiz-grid">' +
        readonlyField('f-lat', 'Latitude', s.lat === null ? '' : s.lat.toFixed(5), 'Tap the map') +
        readonlyField('f-lon', 'Longitude', s.lon === null ? '' : s.lon.toFixed(5), 'Tap the map') +
      '</div>' +
      '<div class="wiz-grid">' +
        selectInput('site.utility', 'utility', 'Utility', UTILITIES, 'Select utility') +
        selectInput('site.district', 'district', 'District', DISTRICTS, 'Select district') +
      '</div>';
  }

  function roofBody() {
    var r = state.roof;
    var seg = '<div class="seg seg-full" role="group" aria-label="Roof input method">' +
      segButtons('roof', [['dims', 'Enter dimensions'], ['trace', 'Trace on map']], r.mode, 'data-mode') + '</div>' +
      '<div class="wiz-detect">' +
        '<button class="btn btn-primary" type="button" data-detect' + (r.detecting ? ' disabled' : '') + '>' +
          (r.detecting ? 'Detecting building…' : 'Detect building from map <span class="arr" aria-hidden="true">→</span>') + '</button>' +
        '<p class="wiz-hint" id="detectMsg" aria-live="polite">' + esc(r.detectMsg ||
          'Finds the roof outline at your pin (OpenStreetMap, or Gemini reading the satellite image) and the buildings around it for the 3D model.') + '</p>' +
      '</div>';
    if (r.mode === 'trace') {
      return seg +
        '<div class="wiz-map-wrap">' +
          '<div class="wiz-map" id="traceMap" role="region" aria-label="Roof trace map. Tap the corners in order."></div>' +
          mapOffline() +
        '</div>' +
        '<div class="trace-tools">' +
          '<button class="btn btn-secondary" type="button" data-undo>Undo point</button>' +
          '<button class="btn btn-secondary" type="button" data-clear>Clear</button>' +
        '</div>' +
        '<p class="wiz-area">Traced area <strong id="traceArea">—</strong> · corners <span id="traceCount">0</span></p>' +
        '<p class="wiz-map-note">Tap each roof corner in order. The map is zoomed to the pin (zoom 19). At least 3 corners.</p>' +
        '<p class="wiz-err" data-err="trace"></p>';
    }
    return seg +
      '<div class="wiz-grid">' +
        textInput('roof.length', 'length', 'Length, N–S (m)', 'inputmode="decimal" placeholder="40"') +
        textInput('roof.width', 'width', 'Width, E–W (m)', 'inputmode="decimal" placeholder="25"') +
        selectInput('roof.type', 'type', 'Roof type', ROOF_TYPES) +
        textInput('roof.storeys', 'storeys', 'Height (storeys)', 'inputmode="numeric" placeholder="2"') +
        textInput('roof.setback', 'setback', 'Setback (m)', 'inputmode="decimal"') +
      '</div>' +
      '<div class="wiz-preview"><span class="wiz-label">Live preview</span>' +
        '<svg id="roofPreview" viewBox="0 0 360 220" role="img" aria-label="Roof outline preview"></svg>' +
        '<p class="wiz-area">Roof area <strong id="roofArea">—</strong></p>' +
      '</div>' +
      '<div class="wiz-field"><span class="wiz-label">Obstacles on the roof</span>' +
        '<div class="obst-list" id="obstList"></div>' +
        '<div><button class="btn btn-secondary" type="button" data-add-obst>+ Add obstacle</button></div>' +
      '</div>';
  }

  function loadBody() {
    var l = state.load;
    var arr = l.unit === 'kWh' ? l.kwh : l.tk;
    var cells = MONTHS.map(function (m, i) {
      return '<div class="bill-cell"><label class="wiz-label" for="b-' + i + '">' + m + '</label>' +
        '<input class="wiz-input" id="b-' + i + '" type="text" inputmode="decimal" data-bill="' + i + '" value="' + esc(arr[i]) + '" placeholder="0"></div>';
    }).join('');
    var photo = l.photo && l.photo.url ?
      '<img class="drop-thumb" src="' + esc(l.photo.url) + '" alt="Uploaded bill photo thumbnail">' : '';
    return '' +
      '<div class="wiz-grid">' +
        textInput('load.kw', 'kw', 'Sanctioned load (kW)', 'inputmode="decimal" placeholder="e.g. 150"') +
        selectInput('load.tariff', 'tariff', 'Tariff category', TARIFFS) +
      '</div>' +
      '<div class="wiz-section">12-month bills</div>' +
      '<div class="seg seg-full" role="group" aria-label="Bill unit">' +
        segButtons('load', [['kWh', 'kWh'], ['tk', '৳']], l.unit === 'kWh' ? 'kWh' : 'tk', 'data-unit') +
      '</div>' +
      '<div class="bill-grid">' + cells + '</div>' +
      '<p class="wiz-err" data-err="bills"></p>' +
      '<div class="bill-chart" id="billChart" aria-label="Live chart of the 12 entered months"></div>' +
      '<div class="wiz-field"><span class="wiz-label">Upload bill photo</span>' +
        '<label class="drop" id="dropZone" tabindex="0">' +
          '<input type="file" id="billFile" accept="image/*,application/pdf">' + photo +
          '<span class="drop-text"><strong>Upload bill photo</strong>' +
          (l.photo ? esc(l.photo.name) : 'Drop a bill image here, or tap to choose') + '</span>' +
        '</label>' +
        '<p class="wiz-hint" id="dropMsg" aria-live="polite">' + esc(l.photoMsg || '') + '</p>' +
      '</div>' +
      '<div class="wiz-grid">' +
        '<div class="wiz-field"><label class="wiz-label" for="f-daytime">Daytime usage (%)</label>' +
          '<div class="range-row"><input type="range" id="f-daytime" min="0" max="100" step="1" data-bind="load.daytime" value="' + l.daytime + '">' +
          '<span class="range-val" id="dayVal">' + l.daytime + '%</span></div></div>' +
        '<div class="wiz-field"><span class="wiz-label">Backup source</span>' +
          '<label class="check-row"><input type="checkbox" data-bind="load.diesel"' + (l.diesel ? ' checked' : '') + '>Has diesel generator</label></div>' +
      '</div>';
  }

  function goalsBody() {
    var g = state.goals;
    var choices = GOALS.map(function (c) {
      return '<label class="choice"><input type="radio" name="goal" value="' + c.id + '" data-bind="goals.goal"' +
        (g.goal === c.id ? ' checked' : '') + '>' +
        '<span class="choice-card"><span class="choice-title">' + esc(c.title) + '</span>' +
        '<span class="choice-desc">' + esc(c.desc) + '</span></span></label>';
    }).join('');
    return '' +
      '<div class="wiz-field"><span class="wiz-label">Goal</span><div class="choice-grid">' + choices + '</div></div>' +
      '<div class="wiz-grid">' +
        textInput('goals.budget', 'budget', 'Budget (৳ lakh)', 'inputmode="decimal" placeholder="e.g. 45"') +
        '<div class="wiz-field"><span class="wiz-label">Battery backup (hours)</span>' +
          '<div class="seg seg-full" role="group" aria-label="Battery backup hours">' +
          segButtons('goals', BATTERY.map(function (b) { return [b, b === '0' ? 'None' : b]; }), g.battery, 'data-battery') +
          '</div></div>' +
      '</div>' +
      '<div class="wiz-grid">' +
        '<div class="wiz-field"><label class="wiz-label" for="f-payback">Target payback (years)</label>' +
          '<div class="range-row"><input type="range" id="f-payback" min="3" max="10" step="1" data-bind="goals.payback" value="' + g.payback + '">' +
          '<span class="range-val" id="payVal">' + g.payback + ' years</span></div></div>' +
        selectInput('goals.panel', 'panel', 'Panel preference', PANELS) +
      '</div>';
  }

  function row(label, value) { return '<div><dt>' + label + '</dt><dd>' + value + '</dd></div>'; }

  function reviewBody() {
    var s = state.site, r = state.roof, l = state.load, g = state.goals;
    var isTrace = r.mode === 'trace';
    var area = isTrace ? polyAreaM2(r.trace) : toNum(r.length) * toNum(r.width);
    var arr = l.unit === 'kWh' ? l.kwh : l.tk;
    var sum = arr.reduce(function (a, v) { return a + (isNonNeg(v) ? toNum(v) : 0); }, 0);
    var goal = GOALS.filter(function (c) { return c.id === g.goal; })[0];
    var panel = PANELS.filter(function (p) { return p[0] === g.panel; })[0];
    var left = '' +
      row('Project', esc(s.name)) +
      row('Client', esc(s.client)) +
      row('Utility', esc(s.utility)) +
      row('District', esc(s.district)) +
      row('Roof pin', s.lat === null ? '—' : '<span class="mono">' + s.lat.toFixed(5) + ', ' + s.lon.toFixed(5) + '</span>') +
      row('Roof input', isTrace ? 'Traced on map, ' + r.trace.length + ' corners' : esc(r.length) + ' m N–S × ' + esc(r.width) + ' m E–W') +
      row('Roof area', isNaN(area) || area <= 0 ? '—' : fmt(area, 0) + ' m²') +
      row('Roof type', esc(r.type) + (isTrace ? '' : ', ' + esc(r.storeys) + ' storey(s)')) +
      row('Setback', esc(r.setback) + ' m, ' + r.obstacles.length + ' obstacle(s)');
    var right = '' +
      row('Sanctioned load', esc(l.kw) + ' kW') +
      row('Tariff', esc(l.tariff)) +
      row('Bills, 12 months', fmt(sum, 0) + ' ' + (l.unit === 'kWh' ? 'kWh' : '৳')) +
      row('Daytime usage', esc(l.daytime) + '%') +
      row('Diesel generator', l.diesel ? 'Yes' : 'No') +
      row('Goal', goal ? esc(goal.title) : '—') +
      row('Budget', '৳ ' + esc(g.budget) + ' lakh') +
      row('Battery backup', g.battery === '0' ? 'None' : esc(g.battery) + ' h') +
      row('Target payback', esc(g.payback) + ' years') +
      row('Panel preference', panel ? esc(panel[1]) : '—');
    return '' +
      '<div class="review-cols">' +
        '<div><div class="wiz-section">Site and roof</div><dl class="kv">' + left + '</dl></div>' +
        '<div><div class="wiz-section">Load and goals</div><dl class="kv">' + right + '</dl></div>' +
      '</div>' +
      '<p class="wiz-note-box">Runs the Azimuth engine on these inputs. Needs the local server (uvicorn api.main:app); without it the sample design is shown. Prices and tariffs are placeholders.</p>' +
      '<ol class="gen-list" id="genList" hidden>' +
        GEN_LINES.map(function (line) { return '<li><span class="tick" aria-hidden="true"></span>' + line + '</li>'; }).join('') +
      '</ol>';
  }

  var BODIES = [siteBody, roofBody, loadBody, goalsBody, reviewBody];

  // ---------- Page shell ----------

  function head() {
    return '<div class="page-head"><div>' +
      '<h1>New project</h1>' +
      '<p class="sub">Step ' + pad2(state.step + 1) + ' of 05 · ' + STEPS[state.step].toUpperCase() + '</p>' +
      '</div></div>';
  }

  function rail() {
    return '<ol class="wiz-rail" aria-label="Project steps">' + STEPS.map(function (name, i) {
      var cur = i === state.step ? ' aria-current="step"' : '';
      return '<li><button class="wiz-step' + (state.done[i] ? ' is-done' : '') + '" type="button" data-step="' + i + '"' + cur + '>' +
        '<span class="wiz-num">' + pad2(i + 1) + '</span><span class="wiz-name">' + name.toUpperCase() + '</span></button></li>';
    }).join('') + '</ol>';
  }

  function card(i) {
    return '<section class="card">' + REG +
      '<div class="card-head"><h2>' + STEP_TITLES[i] + '</h2><span class="ref">FORM W-' + pad2(i + 1) + '</span></div>' +
      '<div class="card-body wiz-card-body">' + BODIES[i]() + '</div></section>';
  }

  function foot() {
    var last = state.step === 4;
    return '<div class="wiz-foot">' +
      '<button class="btn btn-secondary" type="button" data-back' + (state.step === 0 ? ' disabled' : '') + '>← Back</button>' +
      '<span class="wiz-foot-spacer"></span>' +
      (last
        ? '<button class="btn btn-primary" type="button" data-gen>Generate design <span class="arr" aria-hidden="true">→</span></button>'
        : '<button class="btn btn-primary" type="button" data-next>Continue <span class="arr" aria-hidden="true">→</span></button>') +
      '</div>';
  }

  // ---------- Live parts (drawings, charts, obstacles) ----------

  function renderObst() {
    var list = root && root.querySelector('#obstList');
    if (!list) return;
    var rows = state.roof.obstacles;
    list.innerHTML = rows.length ? rows.map(function (o, i) {
      var opts = OBSTACLES.map(function (t) {
        return '<option value="' + esc(t) + '"' + (t === o.type ? ' selected' : '') + '>' + esc(t) + '</option>';
      }).join('');
      return '<div class="obst-row">' +
        '<select class="wiz-input" data-obst="' + i + '" data-field="type" aria-label="Obstacle ' + (i + 1) + ' type">' + opts + '</select>' +
        '<input class="wiz-input" type="text" data-obst="' + i + '" data-field="size" value="' + esc(o.size) +
          '" placeholder="W × D (m)" aria-label="Obstacle ' + (i + 1) + ' size">' +
        '<button class="obst-del" type="button" data-del="' + i + '" aria-label="Remove obstacle ' + (i + 1) + '">×</button>' +
      '</div>';
    }).join('') : '<p class="wiz-hint">No obstacles added.</p>';
  }

  // Live mini SVG of the rectangle: width = E-W across, length = N-S down. Scaled to fit.
  function updateRoofPreview() {
    var svg = root && root.querySelector('#roofPreview');
    if (!svg) return;
    var len = toNum(state.roof.length), wid = toNum(state.roof.width), sb = toNum(state.roof.setback);
    var ok = len > 0 && wid > 0;
    var area = root.querySelector('#roofArea');
    if (area) { area.textContent = ok ? fmt(len * wid, 0) + ' m²' : '—'; }
    if (!ok) {
      svg.innerHTML = '<rect class="roof-placeholder" x="100" y="60" width="160" height="100"></rect>' +
        '<text class="svg-label" x="180" y="114" text-anchor="middle">Enter length and width</text>';
      return;
    }
    var s = Math.min(280 / wid, 160 / len);
    var rw = wid * s, rh = len * s, x0 = 180 - rw / 2, y0 = 100 - rh / 2;
    var out = '<rect class="roof" x="' + x0.toFixed(2) + '" y="' + y0.toFixed(2) + '" width="' + rw.toFixed(2) + '" height="' + rh.toFixed(2) + '"></rect>';
    if (sb >= 0 && rw - 2 * sb * s > 0 && rh - 2 * sb * s > 0) {
      out += '<rect class="setback" x="' + (x0 + sb * s).toFixed(2) + '" y="' + (y0 + sb * s).toFixed(2) +
        '" width="' + (rw - 2 * sb * s).toFixed(2) + '" height="' + (rh - 2 * sb * s).toFixed(2) + '"></rect>';
    }
    out += '<text class="svg-label-strong" x="180" y="' + (y0 + rh + 16).toFixed(2) + '" text-anchor="middle">E–W ' + fmt(wid, 2) + ' m</text>';
    out += '<text class="svg-label-strong" x="' + (x0 + rw + 8).toFixed(2) + '" y="' + (y0 + rh / 2 + 4).toFixed(2) + '">N–S ' + fmt(len, 2) + ' m</text>';
    out += '<line class="north-line" x1="24" y1="70" x2="24" y2="34"></line>' +
      '<polygon class="north" points="24,22 19,34 29,34"></polygon>' +
      '<text class="svg-label-strong" x="24" y="16" text-anchor="middle">N</text>';
    svg.innerHTML = out;
  }

  function refreshBillChart() {
    var host = root && root.querySelector('#billChart');
    if (!host) return;
    var arr = state.load.unit === 'kWh' ? state.load.kwh : state.load.tk;
    var vals = arr.map(function (v) { return isNonNeg(v) ? toNum(v) : 0; });
    var W = Math.max(280, host.clientWidth || 560), H = 150;
    var max = Math.max(1, Math.max.apply(null, vals));
    var step = (W - 8) / 12, bw = step * 0.56;
    var labelsLong = W >= 560;
    var s = '<svg viewBox="0 0 ' + W + ' ' + H + '" width="' + W + '" height="' + H + '" role="img" aria-label="Entered monthly bills">';
    s += '<line class="chart-base" x1="0" x2="' + W + '" y1="' + (H - 22) + '" y2="' + (H - 22) + '"></line>';
    vals.forEach(function (v, i) {
      var h = (H - 40) * v / max;
      var x = 4 + i * step + (step - bw) / 2;
      s += '<rect class="bar" x="' + x.toFixed(2) + '" y="' + (H - 22 - h).toFixed(2) + '" width="' + bw.toFixed(2) + '" height="' + h.toFixed(2) + '"></rect>';
      s += '<text class="axis-x" x="' + (x + bw / 2).toFixed(2) + '" y="' + (H - 6) + '">' +
        (labelsLong ? MONTHS[i] : MONTHS[i].charAt(0)) + '</text>';
    });
    host.innerHTML = s + '</svg>';
  }

  // ---------- Leaflet maps ----------

  function destroyMaps() {
    maps.forEach(function (m) { try { m.remove(); } catch (e) { /* already gone */ } });
    maps = [];
    siteMap = null;
    traceMap = null;
    traceLayer = null;
  }

  function showOffline(el) {
    var wrap = el.parentNode;
    var note = wrap && wrap.querySelector('.map-offline');
    if (note) { note.classList.add('show'); }
  }

  function setPin(lat, lon) {
    state.site.lat = roundTo(lat, 5);
    state.site.lon = roundTo(lon, 5);
    var fLat = root.querySelector('#f-lat'), fLon = root.querySelector('#f-lon');
    if (fLat) { fLat.value = state.site.lat.toFixed(5); }
    if (fLon) { fLon.value = state.site.lon.toFixed(5); }
    clearErr('pin');
  }

  function initSiteMap() {
    var el = root.querySelector('#siteMap');
    if (!el) return;
    if (!window.L) { showOffline(el); return; }
    var s = state.site, hasPin = s.lat !== null;
    var m = L.map(el).setView(hasPin ? [s.lat, s.lon] : DHAKA, hasPin ? 16 : 12);
    L.tileLayer(TILE_URL, { maxZoom: 19, attribution: 'Imagery &copy; Esri and contributors' }).addTo(m);
    maps.push(m);
    siteMap = m;
    var pin = null;
    function drawPin(lat, lon) {
      if (!pin) { pin = L.circleMarker([lat, lon], { radius: 8, weight: 2, className: 'pin-marker' }).addTo(m); }
      else { pin.setLatLng([lat, lon]); }
    }
    if (hasPin) { drawPin(s.lat, s.lon); }
    m.on('click', function (ev) {
      setPin(ev.latlng.lat, ev.latlng.lng);
      drawPin(state.site.lat, state.site.lon);
    });
  }

  function redrawTrace() {
    if (!traceLayer || !window.L) return;
    traceLayer.clearLayers();
    var pts = state.roof.trace;
    (state.site.context || []).forEach(function (b) {          // neighbouring buildings (for context / shading)
      L.polygon(b.polygon, { color: '#9aa7b8', weight: 1, fillOpacity: 0.12, interactive: false }).addTo(traceLayer);
    });
    if (pts.length >= 3) { L.polygon(pts, { className: 'trace-poly' }).addTo(traceLayer); }
    else if (pts.length === 2) { L.polyline(pts, { className: 'trace-line' }).addTo(traceLayer); }
    pts.forEach(function (p) { L.circleMarker(p, { radius: 5, weight: 2, className: 'trace-pt' }).addTo(traceLayer); });
  }

  function updateTraceArea() {
    var area = root && root.querySelector('#traceArea');
    var count = root && root.querySelector('#traceCount');
    var n = state.roof.trace.length;
    if (count) { count.textContent = String(n); }
    if (area) { area.textContent = n >= 3 ? fmt(polyAreaM2(state.roof.trace), 0) + ' m²' : '—'; }
  }

  function initTraceMap() {
    var el = root.querySelector('#traceMap');
    if (!el) return;
    if (!window.L) { showOffline(el); updateTraceArea(); return; }
    var s = state.site, hasPin = s.lat !== null;
    var m = L.map(el).setView(hasPin ? [s.lat, s.lon] : DHAKA, hasPin ? 19 : 16);
    L.tileLayer(TILE_URL, { maxZoom: 19, attribution: 'Imagery &copy; Esri and contributors' }).addTo(m);
    maps.push(m);
    traceMap = m;
    traceLayer = L.layerGroup().addTo(m);
    m.on('click', function (ev) {
      state.roof.trace.push([roundTo(ev.latlng.lat, 7), roundTo(ev.latlng.lng, 7)]);
      clearErr('trace');
      redrawTrace();
      updateTraceArea();
    });
    redrawTrace();
    updateTraceArea();
  }

  // Ask the server to find the building at the pin (POST /api/site) and fill the roof outline from it.
  function detectBuilding() {
    var s = state.site, r = state.roof;
    if (s.lat === null) { r.detectMsg = 'Drop the roof pin on the map in step 1 first.'; renderAll(); return; }
    if (!window.fetch || location.protocol === 'file:') { r.detectMsg = 'Detection needs the local server.'; renderAll(); return; }
    r.detecting = true;
    r.detectMsg = 'Looking for the building at the pin… (OpenStreetMap can take up to a minute)';
    renderAll();
    fetch('api/site', { method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ lat: s.lat, lon: s.lon }) })
      .then(function (res) {
        return res.json().then(function (j) { return { ok: res.ok, status: res.status, j: j }; },
          function () { return { ok: false, status: res.status, j: {} }; });
      }, function () { return { ok: false, status: 0, j: {} }; })
      .then(function (res) {
        r.detecting = false;
        if (!res.ok) {
          r.detectMsg = res.status === 404 || res.status === 405 ? 'Detection needs the local server (not available on the static site).'
            : 'Detection failed' + (res.j && res.j.detail ? ': ' + res.j.detail : '') + '. You can trace the roof by hand.';
          renderAll();
          return;
        }
        var d = res.j;
        s.context = d.neighbors || [];
        if (d.polygon) {
          r.mode = 'trace';
          r.trace = d.polygon.map(function (p) { return [roundTo(p[0], 7), roundTo(p[1], 7)]; });
          if (d.storeys && !toNum(r.storeys)) { r.storeys = String(d.storeys); }
          clearErr('trace');
        }
        r.detectMsg = (d.polygon ? 'Found: ' + fmt(d.area_m2, 0) + ' m² roof' + (d.storeys ? ', about ' + d.storeys + ' floors' : '') +
          (s.context.length ? ', ' + s.context.length + ' buildings around it. ' : '. ') : '') + d.note;
        renderAll();
        if (d.polygon && traceMap && window.L) { traceMap.fitBounds(L.polygon(r.trace).getBounds(), { padding: [30, 30], maxZoom: 19 }); }
      });
  }

  function searchFake() {
    if (siteMap) { siteMap.setView(GAZIPUR, 12); }
    toast('Address search is coming soon. Tap the map to place the pin.');
  }

  // ---------- Rendering ----------

  function afterRender() {
    if (state.step === 0) { initSiteMap(); }
    if (state.step === 1) {
      renderObst();
      updateRoofPreview();
      if (state.roof.mode === 'trace') { initTraceMap(); }
    }
    if (state.step === 2) { refreshBillChart(); }
  }

  function renderAll() {
    if (!root) return;
    destroyMaps();
    root.innerHTML = head() + rail() + card(state.step) + foot();
    afterRender();
  }

  // ---------- Events (delegated on the page root) ----------

  function onClick(e) {
    var el = e.target.closest ? e.target.closest('button, [data-step]') : null;
    if (!el || !root.contains(el) || el.disabled) return;
    if (el.hasAttribute('data-step')) { goStep(parseInt(el.getAttribute('data-step'), 10)); return; }
    if (el.hasAttribute('data-next')) { goNext(); return; }
    if (el.hasAttribute('data-back')) { goBack(); return; }
    if (el.hasAttribute('data-gen')) { generate(); return; }
    if (el.hasAttribute('data-mode')) { state.roof.mode = el.getAttribute('data-mode'); renderAll(); return; }
    if (el.hasAttribute('data-unit')) { state.load.unit = el.getAttribute('data-unit'); renderAll(); return; }
    if (el.hasAttribute('data-battery')) {
      state.goals.battery = el.getAttribute('data-battery');
      Array.prototype.forEach.call(el.parentNode.querySelectorAll('[data-battery]'), function (b) {
        b.setAttribute('aria-pressed', b === el ? 'true' : 'false');
      });
      return;
    }
    if (el.hasAttribute('data-add-obst')) {
      state.roof.obstacles.push({ type: OBSTACLES[0], size: '' });
      renderObst();
      return;
    }
    if (el.hasAttribute('data-del')) {
      state.roof.obstacles.splice(parseInt(el.getAttribute('data-del'), 10), 1);
      renderObst();
      return;
    }
    if (el.hasAttribute('data-search')) { searchFake(); return; }
    if (el.hasAttribute('data-detect')) { detectBuilding(); return; }
    if (el.hasAttribute('data-undo')) {
      state.roof.trace.pop();
      clearErr('trace');
      redrawTrace();
      updateTraceArea();
      return;
    }
    if (el.hasAttribute('data-clear')) {
      state.roof.trace = [];
      redrawTrace();
      updateTraceArea();
    }
  }

  function onInput(e) {
    var el = e.target;
    if (!el || !el.getAttribute) return;
    if (el.hasAttribute('data-obst')) {
      var o = state.roof.obstacles[parseInt(el.getAttribute('data-obst'), 10)];
      if (o) { o[el.getAttribute('data-field')] = el.value; }
      return;
    }
    if (el.hasAttribute('data-bill')) {
      var idx = parseInt(el.getAttribute('data-bill'), 10);
      var arr = state.load.unit === 'kWh' ? state.load.kwh : state.load.tk;
      arr[idx] = el.value;
      clearErr('bills');
      refreshBillChart();
      return;
    }
    var path = el.getAttribute('data-bind');
    if (!path) return;
    var value = el.type === 'checkbox' ? el.checked : (el.type === 'range' ? parseFloat(el.value) : el.value);
    setPath(path, value);
    var key = el.getAttribute('data-key');
    if (key) { clearErr(key); }
    if (path === 'goals.payback') { root.querySelector('#payVal').textContent = value + ' years'; }
    if (path === 'load.daytime') { root.querySelector('#dayVal').textContent = value + '%'; }
    if (path.indexOf('roof.') === 0) { updateRoofPreview(); }
  }

  function onKey(e) {
    if (e.key === 'Enter' && e.target && e.target.id === 'f-search') {
      e.preventDefault();
      searchFake();
    }
  }

  function onDragOver(e) {
    var zone = e.target.closest ? e.target.closest('#dropZone') : null;
    if (!zone) return;
    e.preventDefault();
    zone.classList.add('is-over');
  }
  function onDragLeave(e) {
    var zone = e.target.closest ? e.target.closest('#dropZone') : null;
    if (zone) { zone.classList.remove('is-over'); }
  }
  function onDrop(e) {
    var zone = e.target.closest ? e.target.closest('#dropZone') : null;
    if (!zone) return;
    e.preventDefault();
    zone.classList.remove('is-over');
    handleFile(e.dataTransfer && e.dataTransfer.files ? e.dataTransfer.files[0] : null);
  }

  // Bill photo or PDF: sent to /api/read-bill, where Gemini reads the monthly kWh. The user checks the result.
  function setDropMsg(t) {
    state.load.photoMsg = t;
    var m = root && root.querySelector('#dropMsg');
    if (m) { m.textContent = t; }
  }

  function handleFile(file) {
    if (!file) return;
    var okType = /^image\/(jpeg|png|webp|gif)$/.test(file.type) || file.type === 'application/pdf';
    if (!okType) { setDropMsg('Choose a JPG, PNG or PDF of the bill.'); return; }
    if (file.size > 8e6) { setDropMsg('That file is larger than 8 MB. Use a smaller photo.'); return; }
    var url = '';
    try { if (file.type !== 'application/pdf') { url = URL.createObjectURL(file); } } catch (err) { url = ''; }
    state.load.photo = { name: file.name, url: url };
    state.load.photoMsg = 'Reading the bill…';
    renderAll();
    if (!window.fetch || location.protocol === 'file:') { setDropMsg('Bill reading needs the local server. Please type the 12 months.'); return; }
    var reader = new FileReader();
    reader.onload = function () {
      var b64 = String(reader.result).split(',')[1] || '';
      fetch('api/read-bill', { method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ data_base64: b64, media_type: file.type }) })
        .then(function (r) {
          return r.json().then(function (j) { return { ok: r.ok, status: r.status, j: j }; },
            function () { return { ok: false, status: r.status, j: {} }; });
        }, function () { return { ok: false, status: 0, j: {} }; })
        .then(function (res) {
          if (!res.ok) {
            setDropMsg(res.status === 503 ? 'Reading bills needs the AI key on the server (GEMINI_API_KEY). Please type the 12 months.'
              : 'Could not read the bill' + (res.j && res.j.detail ? ': ' + res.j.detail : '') + '. Please type the 12 months.');
            return;
          }
          var got = res.j.months_found || [];
          state.load.unit = 'kWh';
          got.forEach(function (m) { state.load.kwh[m.month - 1] = String(Math.round(m.kwh)); });
          if (res.j.sanctioned_load_kw > 0 && !toNum(state.load.kw)) { state.load.kw = String(res.j.sanctioned_load_kw); }
          state.load.photoMsg = got.length
            ? 'Read ' + got.length + ' month(s) from the bill.' + (got.length < 12 ? ' Check them and fill in the rest.' : ' Please check them.') +
              (res.j.notes ? ' ' + res.j.notes : '')
            : 'No monthly kWh values could be read. ' + (res.j.notes || '') + ' Please type the 12 months.';
          renderAll();
        });
    };
    reader.onerror = function () { setDropMsg('Could not open that file.'); };
    reader.readAsDataURL(file);
  }

  function onChangeFile(e) {
    if (e.target && e.target.id === 'billFile') { handleFile(e.target.files[0]); }
  }

  function onResize() {
    maps.forEach(function (m) { try { m.invalidateSize(); } catch (err) { /* ignore */ } });
  }

  // ---------- Mount and unmount ----------

  var handlers = null;

  function mount(el) {
    if (root) { unmount(); }
    root = el;
    root.classList.add('page-wiz');
    handlers = {
      click: onClick,
      input: onInput,
      change: function (e) { onInput(e); onChangeFile(e); },
      keydown: onKey,
      dragover: onDragOver,
      dragleave: onDragLeave,
      drop: onDrop
    };
    Object.keys(handlers).forEach(function (type) { root.addEventListener(type, handlers[type]); });
    window.addEventListener('resize', onResize);
    renderAll();
  }

  function unmount() {
    if (!root) return;
    Object.keys(handlers).forEach(function (type) { root.removeEventListener(type, handlers[type]); });
    window.removeEventListener('resize', onResize);
    timers.forEach(function (t) { clearTimeout(t); });
    timers = [];
    destroyMaps();
    state.generating = false;
    root.classList.remove('page-wiz');
    root = null;
  }

  window.AzimuthWizard = { mount: mount, unmount: unmount };
})();
