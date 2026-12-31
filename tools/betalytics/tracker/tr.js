/* TeamRankings lists (collection "trlists", doc "latest", built by tr_lists.py) and the record of every play
 * Claude put on a card (collection "cardsum", doc "latest", built by card_log.py). Shown in the Strategy lab. */
(function () {
  'use strict';
  var tr = null, card = null, watch = null, td = null, el = null;

  function h(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
  function ln(x) { return (x > 0 ? '+' : x < 0 ? '−' : '') + (x === 0 ? 'PK' : Math.abs(x)); }
  function units(u) { return (u > 0 ? '+' : u < 0 ? '−' : '') + Math.abs(u).toFixed(1) + 'u'; }
  function when(t) { return new Date(t).toLocaleString(undefined, { weekday: 'short', hour: 'numeric', minute: '2-digit' }); }

  function table(head, rows, signCol) {
    var wrap = h('div', 'scroll'), t = h('table'), tr = h('tr');
    head.forEach(function (c) { tr.appendChild(h('th', null, c)); });
    var th = h('thead'); th.appendChild(tr); t.appendChild(th);
    var tb = h('tbody');
    rows.forEach(function (r) {
      var row = h('tr');
      r.forEach(function (c, i) {
        var td = h('td', null, c && c.text != null ? c.text : c);
        if (c && c.cls) td.className = c.cls;
        row.appendChild(td);
      });
      tb.appendChild(row);
    });
    t.appendChild(tb); wrap.appendChild(t);
    return wrap;
  }

  function cardSection(sec) {
    sec.appendChild(h('h3', 'subh', 'Claude’s card record, by tag'));
    var tags = card && card.tags ? card.tags : null;
    if (!tags) { sec.appendChild(h('p', 'muted lede', 'No graded card plays yet. Every play on a card is logged and graded each morning.')); return; }
    function cell(r) {
      if (!r) return ['–', { text: '–' }];
      return [r.W + '–' + r.L + (r.P ? '–' + r.P : ''), { text: units(r.units), cls: r.units > 0 ? 'pos' : r.units < 0 ? 'neg' : '' }];
    }
    var names = Object.keys(tags).filter(function (t) { return t !== 'ALL'; }).sort();
    names.push('ALL');
    sec.appendChild(table(['Tag', 'Last 7 days', 'Units', 'Last 14 days', 'Units', 'All time', 'Units'],
      names.map(function (t) {
        var x = tags[t], a = cell(x['7d']), b = cell(x['14d']), c = cell(x.all);
        return [t === 'ALL' ? 'All card plays' : t].concat(a, b, c);
      })));
    sec.appendChild(h('p', 'muted lede', 'Graded at the line on the card, −110. A tag that is losing over its last 14 days comes off the card until it turns. Through ' +
      (card.through || '–') + '.'));
  }

  function listsSection(sec) {
    sec.appendChild(h('h3', 'subh', 'TeamRankings lists, tonight'));
    if (!tr) { sec.appendChild(h('p', 'muted lede', 'Not built yet. The 5:23 AM job pulls TeamRankings each morning and the closing-line job refreshes it with tonight’s lines.')); return; }
    sec.appendChild(h('p', 'muted lede', 'Rule: 3 or fewer misses and more hits than misses. ATS list → bet that team. Over list (3 or fewer unders) → over. ' +
      'Under list (3 or fewer overs) → under. Both teams on the ATS list, or one Over and one Under, is a pass. Teams drop off the day they stop qualifying. ' +
      'Pulled ' + when(tr.fetched_at) + ' for ' + tr.date + '.'));
    var plays = tr.plays || [];
    if (!plays.length) sec.appendChild(h('p', 'muted lede', 'No listed team has a game with a line yet.'));
    plays.forEach(function (p) {
      var s = h('div', 'slip');
      var chip = p.kind === 'pass' ? 'P' : p.kind === 'side' ? 'S' : p.pick === 'over' ? 'O' : 'U';
      s.appendChild(h('span', 'grade ' + (p.kind === 'pass' ? 'x' : p.both ? 'A' : 'B'), chip));
      var mid = h('div'); mid.style.minWidth = '0';
      var txt = p.kind === 'pass' ? 'Pass: ' + p.game
        : p.kind === 'side' ? p.label + ' ' + ln(p.line) + '  (lowest ' + ln(p.limit) + ')'
        : p.game + ' ' + (p.pick === 'over' ? 'o' : 'u') + p.line + '  (' + (p.pick === 'over' ? 'highest ' : 'lowest ') + p.limit + ')' + (p.both ? ' · both teams' : '');
      mid.appendChild(h('div', 'pick', txt));
      mid.appendChild(h('div', 'meta', when(p.t) + ' · why: ' + p.why));
      s.appendChild(mid);
      sec.appendChild(s);
    });
    [['ATS', 'ATS list (team’s ATS record)'], ['OVER', 'Over list (over–under record)'], ['UNDER', 'Under list (over–under record)']].forEach(function (k) {
      var rows = (tr.lists && tr.lists[k[0]]) || [];
      var d = h('details', 'fold'); d.appendChild(h('summary', null, k[1] + ' · ' + rows.length + ' teams'));
      d.appendChild(table(['Team', 'Record'], rows.map(function (r) { return [r[0], r[1] + '–' + r[2]]; })));
      sec.appendChild(d);
    });
  }

  function tdSection(sec) {
    sec.appendChild(h('h3', 'subh', 'TD card (Betalytics), NFL'));
    if (!td || !(td.w + td.l || (td.open || []).length)) {
      sec.appendChild(h('p', 'muted lede', 'Logged from the week’s props capture: Betalytics anytime-TD overs with a 5–10 pt edge, the 5 likeliest, half unit each.'));
      return;
    }
    sec.appendChild(table(['Week', 'Record', 'Units', 'Open'], (td.weeks || []).map(function (w) {
      return [w.week.replace('_', ' wk '), w.w + '–' + w.l, { text: units(w.units), cls: w.units > 0 ? 'pos' : w.units < 0 ? 'neg' : '' }, String(w.open)];
    }).concat([['All', td.w + '–' + td.l, { text: units(td.units), cls: td.units > 0 ? 'pos' : td.units < 0 ? 'neg' : '' },
                String((td.open || []).length)]])));
    sec.appendChild(h('p', 'muted lede', 'Rule: ' + td.rule + '. Graded at the captured price.'));
  }

  function watchSection(sec) {
    sec.appendChild(h('h3', 'subh', 'Watch trends (no money yet)'));
    if (!watch) { sec.appendChild(h('p', 'muted lede', 'Not started yet. The morning and closing-line jobs log every upcoming game that fits.')); return; }
    sec.appendChild(h('p', 'muted lede', 'Side angles that looked good in the back data but came from cutting it about 15 ways, so some are luck. ' +
      'Tracked forward from ' + watch.start + ' with no bets: only games logged before tip count. One earns a spot on the card only if it is still ' +
      'winning after about ' + watch.promote_at + ' tracked picks. Graded at the logged line, −110 unless the pick had its own price.'));
    sec.appendChild(table(['Trend', 'Back data', 'Since ' + watch.start, 'Units', 'Open'],
      (watch.trends || []).map(function (r) {
        var n = r.w + r.l;
        return [r.name, r.back, n ? r.w + '–' + r.l + (r.p ? '–' + r.p : '') : 'none yet',
                { text: n ? units(r.units) : '–', cls: r.units > 0 ? 'pos' : r.units < 0 ? 'neg' : '' }, String(r.open)];
      })));
    var names = {};
    (watch.trends || []).forEach(function (r) { names[r.key] = r.name; });
    var opn = watch.open || [];
    if (opn.length) {
      var d = h('details', 'fold'); d.appendChild(h('summary', null, 'Open watch picks · ' + opn.length));
      d.appendChild(table(['Tip', 'Game', 'Trend', 'Pick'], opn.map(function (o) {
        return [when(o.t), o.game, names[o.trend] || o.trend, o.team + ' ' + ln(o.line)];
      })));
      sec.appendChild(d);
    }
    var rec = watch.recent || [];
    if (rec.length) {
      var d2 = h('details', 'fold'); d2.appendChild(h('summary', null, 'Recently graded · ' + rec.length));
      d2.appendChild(table(['Tip', 'Game', 'Trend', 'Pick', 'Result'], rec.map(function (o) {
        return [when(o.t), o.game, names[o.trend] || o.trend, o.team + ' ' + ln(o.line), { text: o.res, cls: o.res === 'W' ? 'pos' : o.res === 'L' ? 'neg' : '' }];
      })));
      sec.appendChild(d2);
    }
  }

  function render() {
    if (!el) return;
    try {
      el.innerHTML = '';
      var sec = h('section');
      sec.appendChild(h('h2', null, 'Card and TeamRankings lists'));
      cardSection(sec);
      tdSection(sec);
      listsSection(sec);
      watchSection(sec);
      el.appendChild(sec);
    } catch (e) { el.innerHTML = ''; el.appendChild(h('p', 'note', 'This section hit an error: ' + e.message)); }
  }

  function start(db) {
    db.collection('trlists').onSnapshot(function (snap) {
      var d = snap.docs.filter(function (x) { return x.id === 'latest'; })[0];
      tr = d ? d.data() : null; render();
    }, function () { render(); });
    db.collection('cardsum').onSnapshot(function (snap) {
      var d = snap.docs.filter(function (x) { return x.id === 'latest'; })[0];
      card = d ? d.data() : null; render();
    }, function () { render(); });
    db.collection('tdsum').onSnapshot(function (snap) {
      var d = snap.docs.filter(function (x) { return x.id === 'latest'; })[0];
      td = d ? d.data() : null; render();
    }, function () { render(); });
    db.collection('watchsum').onSnapshot(function (snap) {
      var d = snap.docs.filter(function (x) { return x.id === 'latest'; })[0];
      watch = d ? d.data() : null; render();
    }, function () { render(); });
  }

  window.TrLists = { start: start, render: function (node) { el = node; render(); } };
})();
