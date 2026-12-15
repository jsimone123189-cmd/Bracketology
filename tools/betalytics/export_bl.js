// Usage: node tools/betalytics/export_bl.js DB_DIR > bl.json
// Flattens every Betalytics spread/total pick (graded or not) with its closing-line move.
const fs = require('fs'), path = require('path');
const L = require(path.join(__dirname, 'tracker', 'ledger.js'));
const db = process.argv[2];
const load = c => { const o = {}; const d = path.join(db, c); if (!fs.existsSync(d)) return o;
  for (const f of fs.readdirSync(d)) { const x = JSON.parse(fs.readFileSync(path.join(d, f))); const b = x.data || x;
    if (b.games) o[f.replace('.json', '')] = b.games; } return o; };
const rows = L.rows(load('slates'), load('scores'), load('closing'))
  .filter(r => !r.void && (r.key === 'sp' || r.key === 'tot') && r.p && r.p.line != null);
const out = rows.map(r => ({
  t: r.g.t, id: r.id, key: r.key, side: r.p.side, line: r.p.line, grade: r.p.grade, edge: r.p.edge,
  hit: r.p.hit, h: r.g.h && r.g.h.s, a: r.g.a && r.g.a.s,
  mv: r.clv && r.clv.pts != null ? r.clv.pts : null, close: r.clv ? r.clv.close : null,
  res: r.res && r.res.r ? r.res.r : null,
}));
process.stdout.write(JSON.stringify(out));
