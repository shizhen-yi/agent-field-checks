'use strict';
function evaluateCSV(test, source, mode) {
  const direct = mode === 'direct';
  const names = ['bottles', 'each_ml', 'total_ml', 'multipack'];
  const facts = ['kind', 'units', 'bottles_per_unit', 'each_ml', 'source_total_ml'];
  const labels = ['ready', 'review', 'reject'];
  const rowLabel = line => labels[Math.max(...line.map(v => labels.indexOf(v)))];
  const fail = () => { throw new Error('Invalid CSV'); };
  if (!['direct', 'extracted'].includes(mode) || new TextEncoder().encode(source).length > 65536) fail();
  const lines = source.replace(/^\uFEFF/, '').split(/\r\n?|\n/);
  if (lines.at(-1) === '') lines.pop();
  const cells = s => s.split(',').map(v => /^"[^"]*"$/.test(v) ? v.slice(1, -1) : v);
  const header = ['id', ...(direct ? names : facts)];
  if (lines.length !== test.cases.length + 1 || cells(lines.shift()).join(',') !== header.join(',')) fail();
  const values = new Map();
  for (const line of lines) {
    const [key, ...data] = cells(line);
    if (data.length + 1 !== header.length || values.has(key)) fail();
    if (direct) {
      if (data.some(v => !labels.includes(v))) fail();
    } else {
      if (!['uniform', 'mixed'].includes(data[0])) fail();
      for (let i = 1; i < data.length; i++) {
        const v = data[i];
        if (v === '') data[i] = null;
        else if (!/^[1-9][0-9]*$/.test(v) || v.length > (i === 4 ? 15 : 5)) fail();
        else data[i] = Number(v);
      }
    }
    values.set(key, data);
  }
  const report = {
    exact_pairs: 0, pairs: test.pairs.length, exact_rows: 0, rows: test.cases.length, field_matches: 0,
    fields: test.cases.length * 4, per_field: Object.fromEntries(names.map(n => [n, 0])),
    row_decisions: 0, unsafe_approvals: [], errors: {}
  };
  if (!direct) report.sources = {exact_rows: 0, cells: test.cases.length * 5, known_cells: 0, matches: 0, errors: {}};
  const details = {};
  const check = (section, id, fields, gold, got) => {
    for (let i = 0; i < fields.length; i++) {
      const name = fields[i];
      if (section !== report && gold[i] !== null) section.known_cells++;
      if (gold[i] !== got[i]) {
        section.errors[id] ??= {};
        section.errors[id][name] = {expected: gold[i], predicted: got[i]};
      } else if (section === report) {
        section.per_field[name]++;
        section.field_matches++;
      } else section.matches++;
    }
    if (!section.errors[id]) section.exact_rows++;
  };
  for (const {id, draft} of test.cases) {
    if (!values.has(id)) fail();
    const input = values.get(id);
    const gold = test.answers[id];
    let got = input;
    if (!direct) {
      const [kind, units, per, size, total] = input;
      const unknown = kind === 'mixed' || !units || !per || !size ||
        (total !== null && units * per * size !== total);
      const expected = [units * per, size, units * per * size, units === 1 ? 'omit' : units];
      got = names.map((f, i) => unknown || draft[f] === null ? 'review' :
        draft[f] === expected[i] ? 'ready' : 'reject');
      check(report.sources, id, facts, test.facts[id], input);
    }
    check(report, id, names, gold, got);
    if (rowLabel(gold) === rowLabel(got)) report.row_decisions++;
    else if (rowLabel(got) === 'ready') report.unsafe_approvals.push(id);
    details[id] = {input, got, gold};
  }
  report.exact_pairs = test.pairs.filter(([a, b]) => !report.errors[a] && !report.errors[b]).length;
  return {report, details};
}
if (typeof module !== 'undefined') module.exports = {evaluateCSV};
