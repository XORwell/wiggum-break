/* Steps through the diagram "How the tools work together" in index.html.
   The steps are the list items of #flow-steps: their text is the caption,
   their data attributes say which marks are lit. Without this script the
   page shows the diagram unlit and the list of steps as text. No request,
   no storage. */
(function () {
  'use strict';
  var root = document.getElementById('flow');
  if (!root) { return; }

  function list(value) { return value ? value.split(' ') : []; }
  function all(selector) { return Array.prototype.slice.call(root.querySelectorAll(selector)); }

  var steps = all('#flow-steps li').map(function (li) {
    return {
      at: li.getAttribute('data-at'),
      on: list(li.getAttribute('data-on')),
      warn: list(li.getAttribute('data-warn')),
      good: list(li.getAttribute('data-good')),
      cells: Number(li.getAttribute('data-cells')),
      costs: Number(li.getAttribute('data-costs')),
      same: list(li.getAttribute('data-same')).map(Number),
      pass: Number(li.getAttribute('data-pass') || 0),
      text: li.textContent
    };
  });
  if (!steps.length) { return; }

  var marks = all('[data-m]');
  var svgs = all('svg');
  var cells = all('.f-cell');
  var cap = document.getElementById('flow-cap');
  var stepno = document.getElementById('flow-stepno');
  var total = document.getElementById('flow-total');
  var dots = document.getElementById('flow-dots');
  var playBtn = document.getElementById('flow-play');
  var caption = cap.parentNode;
  var still = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var i = 0, timer = null, started = false;

  steps.forEach(function () { dots.appendChild(document.createElement('span')); });

  function show(n) {
    i = Math.max(0, Math.min(steps.length - 1, n));
    var s = steps[i];
    var state = {};
    ['on', 'warn', 'good'].forEach(function (k) { s[k].forEach(function (m) { state[m] = k; }); });
    marks.forEach(function (el) {
      el.classList.remove('on', 'warn', 'good');
      var k = state[el.getAttribute('data-m')];
      if (k) { el.classList.add(k); }
    });
    // The token sits on the top left corner of the node that is acting.
    svgs.forEach(function (svg) {
      var rect = svg.querySelector('[data-m="' + s.at + '"] rect');
      var token = svg.querySelector('.f-token');
      token.style.transform = 'translate(' + rect.getAttribute('x') + 'px,' + rect.getAttribute('y') + 'px)';
      token.classList.remove('warn', 'good');
      if (state[s.at] && state[s.at] !== 'on') { token.classList.add(state[s.at]); }
    });
    var tokens = 0, cents = 0;
    cells.forEach(function (cell, k) {
      var n = k + 1;
      cell.classList.toggle('shown', n <= s.cells);
      cell.classList.toggle('booked', n <= s.costs);
      cell.classList.toggle('same', n <= s.cells && s.same.indexOf(n) !== -1);
      cell.classList.toggle('pass', n === s.pass);
      if (n <= s.costs) {
        tokens += Number(cell.getAttribute('data-tokens'));
        cents += Number(cell.getAttribute('data-cents'));
      }
    });
    total.textContent = s.costs === 0 ? 'nothing booked yet'
      : s.costs + (s.costs === 1 ? ' iteration, ' : ' iterations, ') +
        tokens.toLocaleString('en-US') + ' tokens, $' + (cents / 100).toFixed(2);
    cap.textContent = s.text;
    stepno.textContent = 'Step ' + (i + 1) + ' of ' + steps.length;
    Array.prototype.forEach.call(dots.children, function (d, k) { d.classList.toggle('on', k === i); });
    document.getElementById('flow-prev').setAttribute('aria-disabled', String(i === 0));
    document.getElementById('flow-next').setAttribute('aria-disabled', String(i === steps.length - 1));
  }

  // While it plays by itself the caption is not announced; a step taken by
  // hand is.
  function stop() {
    clearInterval(timer); timer = null;
    playBtn.textContent = i === steps.length - 1 ? 'Play again' : 'Play';
    caption.setAttribute('aria-live', 'polite');
  }
  function play() {
    if (timer) { stop(); return; }
    if (i === steps.length - 1) { show(0); }
    playBtn.textContent = 'Pause';
    caption.setAttribute('aria-live', 'off');
    timer = setInterval(function () {
      show(i + 1);
      if (i === steps.length - 1) { stop(); }
    }, 3200);
  }

  // A step taken by hand ends the playing.
  function go(n) { started = true; show(n); stop(); }

  playBtn.addEventListener('click', function () { started = true; play(); });
  document.getElementById('flow-next').addEventListener('click', function () { go(i + 1); });
  document.getElementById('flow-prev').addEventListener('click', function () { go(i - 1); });
  // Arrow keys step while the focus is on one of the three buttons.
  root.querySelector('.f-controls').addEventListener('keydown', function (e) {
    if (e.key === 'ArrowRight') { go(i + 1); e.preventDefault(); }
    if (e.key === 'ArrowLeft') { go(i - 1); e.preventDefault(); }
  });

  root.classList.add('live');
  document.getElementById('flow-text').removeAttribute('open');
  show(0);
  stop();

  // Plays once, by itself, when the diagram first scrolls into view; never
  // with reduced motion, and never after the reader has used a button.
  if (!still && 'IntersectionObserver' in window) {
    var seen = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (entry.isIntersecting && !started) { started = true; play(); }
        if (!entry.isIntersecting && timer) { stop(); }
      });
    }, { threshold: 0.9 });
    seen.observe(root.querySelector('.f-now'));
  }
})();
