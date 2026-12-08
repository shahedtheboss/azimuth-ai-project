/* Azimuth AI: "Ask Azimuth" assistant (DESIGN_V4 section 3).
   Scripted only. There is no language model and no network call. Every answer is fixed text
   with numbers from the sample design. Free-typed questions get one fixed reply. */
(function () {
  'use strict';

  var QA = [
    {
      q: 'Why 10° tilt instead of 30°?',
      text: 'More panels fit at a low tilt. At 30° the rows must be spaced further apart so they do not shade each other, ' +
        'so only 190 panels fit on this roof. At 10° the 247 panels fill the usable area, and the annual energy is still higher.',
      card: {
        head: ['Tilt', 'Panels', 'kWh/yr'],
        rows: [
          { c: ['10°', '247', '181,442'], sel: true },
          { c: ['30°', '190', '147,570'] }
        ],
        foot: '+23% per year at 10°'
      },
      src: 'ENGINE · LAYOUT v1'
    },
    {
      q: 'Is a 100 kW inverter enough?',
      text: 'Yes. Peak DC power is 109.2 kW, which is 80% of the panel nameplate. A 100 kW unit clips only 0.01% of the energy ' +
        'over the year. Over 10 years it costs ৳802,445, against ৳1,088,000 for a 136 kW unit that never clips.',
      card: {
        head: ['Size', 'Clipped', '10-yr cost'],
        rows: [
          { c: ['100 kW', '0.01%', '৳802,445'], sel: true },
          { c: ['136 kW', '0.00%', '৳1,088,000'] }
        ]
      },
      src: 'ENGINE · INVERTER v1'
    },
    {
      q: 'Which month produces the least?',
      text: 'August produces the least, 12.0 MWh, because of monsoon cloud. March is the best month at 18.8 MWh.',
      card: {
        head: ['Month', 'MWh'],
        rows: [
          { c: ['August (lowest)', '12.0'] },
          { c: ['March (best)', '18.8'], sel: true }
        ]
      },
      src: 'ENGINE · ENERGY v1'
    },
    {
      q: 'How accurate is this?',
      text: 'The engine was checked against NREL SAM for the same site. The annual result differs by −0.0%, and no month is more ' +
        'than ±1.4% away. This is a check against a reference model, not against measured output from a real roof.',
      card: {
        head: ['Check', 'Result'],
        rows: [
          { c: ['Annual vs NREL SAM', '−0.0%'] },
          { c: ['Largest monthly gap', '±1.4%'] }
        ]
      },
      src: 'VALIDATION · NREL SAM'
    },
    {
      q: 'Write a proposal summary in Bangla',
      lang: 'bn',
      text: 'এই প্রস্তাবে রহমান টেক্সটাইলসের গাজীপুর ছাদে ১৩৫.৮ কিলোওয়াট পিক (kWp) ক্ষমতার সৌরবিদ্যুৎ ব্যবস্থার পরিকল্পনা করা হয়েছে। ' +
        'এতে ২৪৭টি ৫৫০ ওয়াটের মোনো PERC প্যানেল এবং একটি ১০০ কিলোওয়াট ইনভার্টার থাকবে। ' +
        '১০° কোণে স্থাপিত এই ব্যবস্থা বছরে আনুমানিক ১৮১,৪৪২ কিলোওয়াট-ঘণ্টা (kWh) বিদ্যুৎ উৎপাদন করবে।',
      card: {
        head: ['System', 'Value'],
        rows: [
          { c: ['Size', '135.8 kWp'] },
          { c: ['Modules', '247 × 550 W'] },
          { c: ['Annual yield', '181,442 kWh/yr'] },
          { c: ['Inverter', '100 kW'] }
        ]
      },
      src: 'ENGINE · PROPOSAL v1'
    }
  ];

  var FREE_REPLY = {
    text: 'In this prototype I can only answer the suggested questions. The live assistant is the next step.',
    src: null
  };

  // Suggested questions to show first, by route (DESIGN_V4: layout, inverter, energy, proposal)
  var PRIORITY = { layout: [0], inverter: [1], energy: [2, 3], proposal: [4] };

  var route = '';
  var busy = false;
  var timers = [];
  var log, chipsEl, form, input, sendBtn, panel;

  function $(id) { return document.getElementById(id); }

  function scrollLog() { if (log) { log.scrollTop = log.scrollHeight; } }

  function clearTimers() {
    timers.forEach(function (t) { clearTimeout(t); });
    timers = [];
  }

  function setBusy(b) {
    busy = b;
    input.disabled = b;
    sendBtn.disabled = b;
    Array.prototype.forEach.call(chipsEl.querySelectorAll('button'), function (btn) { btn.disabled = b; });
  }

  function addUser(text) {
    var div = document.createElement('div');
    div.className = 'ask-user';
    div.textContent = text;
    log.appendChild(div);
    scrollLog();
  }

  function addTyping() {
    var div = document.createElement('div');
    div.className = 'ask-typing';
    div.setAttribute('aria-label', 'Azimuth AI is typing');
    div.innerHTML = '<i></i><i></i><i></i>';
    log.appendChild(div);
    scrollLog();
    return div;
  }

  function cardHtml(card) {
    var head = '<thead><tr>' + card.head.map(function (h, i) {
      return '<th' + (i > 0 ? ' class="num"' : '') + '>' + esc(h) + '</th>';
    }).join('') + '</tr></thead>';
    var body = '<tbody>' + card.rows.map(function (r) {
      return '<tr' + (r.sel ? ' class="is-sel"' : '') + '>' + r.c.map(function (c, i) {
        return '<td' + (i > 0 ? ' class="num"' : '') + '>' + esc(c) + '</td>';
      }).join('') + '</tr>';
    }).join('') + '</tbody>';
    return '<div class="ask-card"><table>' + head + body + '</table>' +
      (card.foot ? '<div class="ask-foot">' + esc(card.foot) + '</div>' : '') + '</div>';
  }

  function esc(v) {
    return String(v).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }

  // Reveal the answer word by word over about one second, then add its data card and source chip.
  function revealBot(answer) {
    var wrap = document.createElement('div');
    wrap.className = 'ask-bot';
    if (answer.lang) { wrap.setAttribute('lang', answer.lang); }
    var p = document.createElement('p');
    wrap.appendChild(p);
    log.appendChild(wrap);

    if (answer.instant) {                 // live answers: show at once, keep line breaks
      p.style.whiteSpace = 'pre-wrap';
      p.textContent = answer.text;
    }
    var words = answer.instant ? [] : answer.text.split(/\s+/).filter(Boolean);
    var gap = Math.max(25, Math.round(1000 / Math.max(1, words.length)));
    var i = 0;

    function finish() {
      if (answer.card) {
        var holder = document.createElement('div');
        holder.innerHTML = cardHtml(answer.card);
        wrap.appendChild(holder.firstChild);
      }
      if (answer.src) {
        var chip = document.createElement('span');
        chip.className = 'ask-src';
        chip.textContent = answer.src;
        wrap.appendChild(chip);
      }
      setBusy(false);
      scrollLog();
    }

    function step() {
      i += 1;
      p.textContent = words.slice(0, i).join(' ');
      scrollLog();
      if (i < words.length) { timers.push(setTimeout(step, gap)); }
      else { finish(); }
    }
    if (answer.instant) { finish(); } else { step(); }
  }

  // One exchange: user bubble, typing indicator for 900 ms, then the scripted reply.
  function exchange(userText, answer) {
    if (busy) return;
    setBusy(true);
    addUser(userText);
    var typing = addTyping();
    timers.push(setTimeout(function () {
      if (typing.parentNode) { typing.parentNode.removeChild(typing); }
      revealBot(answer);
    }, 900));
  }

  function askQuestion(index) {
    var qa = QA[index];
    if (!qa) return;
    var d = window.Azimuth && window.Azimuth.getDesign ? window.Azimuth.getDesign() : null;
    // Scripted answers describe the sample design only; they are the fallback when the live assistant is unavailable.
    askLive(qa.q, d && d.sample ? qa : null);
  }

  // ---------- Live assistant (POST /api/assistant) ----------
  var history = [];

  function uniq(a) { return a.filter(function (v, i) { return a.indexOf(v) === i; }); }

  function money(v) { return '৳' + Math.round(v).toLocaleString('en-US'); }

  // When the AI is not available: a short answer built only from the design's own numbers.
  function offlineReply(d, status) {
    var why = status === 503 ? 'The live assistant needs an Anthropic API key on the server (ANTHROPIC_API_KEY).'
      : 'The live assistant is not reachable right now.';
    if (!d) { return { text: why, src: 'OFFLINE' }; }
    return {
      text: why + ' From the design engine: ' + d.layout.panels_used + ' panels (' + d.layout.kwp.toFixed(1) + ' kWp) at ' +
        d.layout.tilt + '°, ' + d.inverter.kw + ' kW inverter, ' + Math.round(d.energy.annual_kwh).toLocaleString('en-US') +
        ' kWh a year, saving ' + money(d.finance.saving) + ' a year with a payback of ' + d.finance.payback.toFixed(1) + ' years.',
      src: 'OFFLINE · ENGINE NUMBERS'
    };
  }

  function addWhatIf(design) {
    var A = window.Azimuth;
    var wrap = document.createElement('div');
    wrap.className = 'ask-bot';
    wrap.innerHTML = '<div class="ask-card"><table><thead><tr><th>What-if design</th><th></th></tr></thead><tbody>' +
      '<tr><td>System</td><td>' + design.layout.panels_used + ' panels · ' + design.layout.kwp.toFixed(1) + ' kWp · ' + design.layout.tilt + '°</td></tr>' +
      '<tr><td>Energy</td><td>' + Math.round(design.energy.annual_kwh).toLocaleString('en-US') + ' kWh/yr</td></tr>' +
      '<tr><td>Payback</td><td>' + design.finance.payback.toFixed(1) + ' years · NPV ' + money(design.finance.npv) + '</td></tr>' +
      '</tbody></table></div><button class="btn btn-secondary" type="button">Open this design</button>';
    wrap.querySelector('button').addEventListener('click', function () {
      if (A && A.setDesign) { A.setDesign(design); close(); }
    });
    log.appendChild(wrap);
    scrollLog();
  }

  function askLive(text, scripted) {
    if (busy) return;
    var A = window.Azimuth;
    var d = A && A.getDesign ? A.getDesign() : null;
    if (!window.fetch || !d || location.protocol === 'file:') { exchange(text, scripted || offlineReply(d, 0)); return; }
    setBusy(true);
    addUser(text);
    var typing = addTyping();
    fetch('api/assistant', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question: text, design: d, history: history.slice(-8) })
    })
      .then(function (r) {
        return r.json().then(function (j) { return { ok: r.ok, status: r.status, j: j }; },
          function () { return { ok: false, status: r.status, j: {} }; });
      }, function () { return { ok: false, status: 0, j: {} }; })
      .then(function (res) {
        if (typing.parentNode) { typing.parentNode.removeChild(typing); }
        if (res.ok) {
          history.push({ role: 'user', text: text }, { role: 'assistant', text: res.j.answer });
          var tools = uniq(res.j.tools || []);
          revealBot({ text: res.j.answer, instant: true,
            src: 'CLAUDE' + (tools.length ? ' · ENGINE: ' + tools.join(', ').replace(/_/g, ' ').toUpperCase() : '') });
          if (res.j.what_if) { addWhatIf(res.j.what_if); }
          return;
        }
        if (scripted) { revealBot(scripted); return; }
        var off = offlineReply(d, res.status);
        if (res.status && res.status !== 503 && res.status !== 404 && res.j && res.j.detail) { off.text = String(res.j.detail); }
        revealBot(off);
      });
  }

  function buildChips() {
    var pri = PRIORITY[route] || [];
    var order = pri.slice();
    QA.forEach(function (_, i) { if (order.indexOf(i) < 0) { order.push(i); } });
    chipsEl.innerHTML = '';
    order.forEach(function (idx, pos) {
      var btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'ask-chip' + (pos === 0 && pri.length ? ' is-first' : '');
      btn.setAttribute('data-qa', String(idx));
      btn.textContent = QA[idx].q;
      btn.disabled = busy;
      chipsEl.appendChild(btn);
    });
  }

  function isOpen() { return panel.classList.contains('open'); }

  function setToggles(open) {
    Array.prototype.forEach.call(document.querySelectorAll('[data-ask]'), function (el) {
      el.setAttribute('aria-expanded', open ? 'true' : 'false');
    });
  }

  function open() {
    panel.classList.add('open');
    setToggles(true);
    var scrim = $('scrim');
    if (scrim) { scrim.classList.add('show'); }
  }

  function close() {
    if (!isOpen()) return;
    panel.classList.remove('open');
    setToggles(false);
    var scrim = $('scrim');
    var more = $('moreSheet');
    if (scrim && !(more && more.classList.contains('open'))) { scrim.classList.remove('show'); }
  }

  function toggle() { if (isOpen()) { close(); } else { open(); } }

  function onDocClick(e) {
    var t = e.target;
    if (!t || !t.closest) return;
    if (t.closest('[data-ask-close]')) { close(); return; }
    var openBtn = t.closest('[data-ask]');
    if (openBtn) {
      // Opening from the More sheet closes that sheet first
      if (isOpen()) { close(); } else { if (window.Azimuth) { window.Azimuth.closeAll(); } open(); }
      return;
    }
    var chip = t.closest('[data-qa]');
    if (chip && panel.contains(chip)) { askQuestion(parseInt(chip.getAttribute('data-qa'), 10)); }
  }

  function onSubmit(e) {
    e.preventDefault();
    if (busy) return;
    var text = input.value.trim();
    if (!text) return;
    input.value = '';
    askLive(text, null);
  }

  function onKeyDown(e) {
    if (e.key === 'Escape' && isOpen()) { close(); }
  }

  function init() {
    panel = $('askPanel');
    log = $('askLog');
    chipsEl = $('askChips');
    form = $('askForm');
    input = $('askInput');
    sendBtn = form ? form.querySelector('button[type="submit"]') : null;
    if (!panel || !log || !chipsEl || !form || !input || !sendBtn) return;

    // Intro line from the assistant (no typing delay: it is already on screen when the panel opens)
    var intro = document.createElement('div');
    intro.className = 'ask-bot';
    var p = document.createElement('p');
    p.textContent = 'Pick a question below. Answers use the sample design for Rahman Textiles, Gazipur Roof A.';
    intro.appendChild(p);
    log.appendChild(intro);

    buildChips();
    form.addEventListener('submit', onSubmit);
    document.addEventListener('click', onDocClick);
    document.addEventListener('keydown', onKeyDown);
  }

  window.AzimuthAssistant = {
    setRoute: function (key) {
      route = key || '';
      if (chipsEl) { buildChips(); }
    },
    open: open,
    close: close,
    isOpen: isOpen,
    stop: clearTimers
  };

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
