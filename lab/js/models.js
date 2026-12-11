// The six machines: one shared stepper drawing whatever the server's execution trace contains.
import { $, $$, api, el, HBB, sequenceProblem, state, svg, withStatus } from './util.js';

const MODELS = {
  dfa: { tab: 'DFA', name: 'Deterministic finite automaton', label: 'Pattern', pattern: 'CTG', seq: HBB.slice(0, 24),
    what: 'A machine that is always in exactly one state. Each letter it reads moves it to exactly one next state.', why: 'Finding one exact pattern in a single pass, using no memory beyond its current state.', dna: 'Looking for a fixed motif, such as a start codon or the site a cutting enzyme recognises.' },
  nfa: { tab: 'NFA', name: 'Nondeterministic finite automaton', label: 'Patterns', pattern: 'ATG, CTG, TGA', seq: HBB.slice(0, 24),
    what: 'A machine that may be in several states at once, following every possibility together.', why: 'Searching for several patterns at the same time. It can recognise nothing a DFA cannot, but is often easier to design.', dna: 'Scanning for a start codon and all the stop codons in one read.' },
  regex: { tab: 'Regex', name: 'Regular expression', label: 'Expression', pattern: 'G[AT]G|CT+', seq: HBB.slice(0, 30),
    what: 'A short notation for a set of strings. A|T means either, A+ one or more, A* any number, A? optional, [AG] one of these, A{2,4} two to four.', why: 'Describing flexible patterns compactly. The expression is compiled into an NFA, and that machine runs the search.', dna: 'Motifs that tolerate variation, such as a position that may hold either of two bases.' },
  tm: { tab: 'Turing machine', name: 'Turing machine', label: 'Pattern', pattern: 'CTG', seq: HBB.slice(0, 16),
    what: 'A machine with a tape, a head that reads and writes one cell at a time, and a set of rules.', why: 'The general model of computation. This one solves the same search as the DFA so that you can compare them.', dna: 'Showing sequence processing as explicit read, write and move actions.' },
  cfg: { tab: 'CFG', name: 'Context-free grammar', seq: 'GAATTC',
    what: 'Rules that rewrite a symbol into other symbols. A string is accepted if the rules can produce all of it.', why: 'Describing nesting, where an opening must match a closing however far apart they are.', dna: 'Sequences whose second half is the reverse complement of the first, such as GAATTC. It illustrates nested pairing and does not predict RNA folding.' },
  pda: { tab: 'PDA', name: 'Pushdown automaton', seq: 'GAATTC',
    what: 'A finite automaton with a stack: it can push a symbol on top, or pop the top one off.', why: 'Recognising nested structure. Its power matches context-free grammars exactly.', dna: 'Pushing the first half of a sequence, then popping a complement for each base of the second half.' },
};

let timer = null, current = null;
const stop = () => { clearInterval(timer); timer = null; };

// ---- state diagrams
function graph(r) {
  const tree = r.tree, gx = tree ? 56 : r.kind === 'regex' ? 74 : r.kind === 'pda' ? 132 : 106, gy = tree ? 58 : r.kind === 'regex' ? 62 : 84, R = tree ? 15 : r.kind === 'regex' ? 16 : 25;
  const xs = r.nodes.map((n) => n.x), ys = r.nodes.map((n) => n.y), minX = Math.min(...xs), minY = Math.min(...ys);
  const span = Math.max(...xs) - minX;
  // Arcs over skipped columns rise with their length, so leave room for the tallest one.
  const at = Object.fromEntries(r.nodes.map((n) => [n.id, n]));
  const jumps = (a, b) => a.y === b.y && r.nodes.some((n) => n.y === a.y && n.x > a.x && n.x < b.x);
  let up = 20, down = 20;
  if (!tree) for (const e of r.edges) {
    const d = at[e.to].x - at[e.from].x;
    if (e.from === e.to) up = Math.max(up, R + 46);
    else if (d < 0 || (d === 0)) down = Math.max(down, 34 + Math.abs(d) * 15);
    else if (jumps(at[e.from], at[e.to])) up = Math.max(up, 34 + d * 15);
  }
  const px = (n) => (n.x - minX) * gx + R + 44, py = (n) => (n.y - minY) * gy + R + up;
  const W = span * gx + 2 * R + 90, H = (Math.max(...ys) - minY) * gy + 2 * R + up + down;
  const s = svg('svg', { width: W, height: H, viewBox: `0 0 ${W} ${H}`, role: 'img', 'aria-label': `State diagram with ${r.nodes.length} nodes` });
  s.append(svg('defs', {}, svg('marker', { id: 'tip', viewBox: '0 0 8 8', refX: 7, refY: 4, markerWidth: 7, markerHeight: 7, orient: 'auto-start-reverse', markerUnits: 'userSpaceOnUse' }, svg('path', { d: 'M0 0L8 4L0 8z', class: 'tip' }))));
  const paths = new Map(), groups = new Map(), labels = [];
  for (const e of r.edges) {
    const a = at[e.from], b = at[e.to], x1 = px(a), y1 = py(a), x2 = px(b), y2 = py(b);
    let d, lx, ly;
    if (a === b) {
      d = `M${x1 - 10} ${y1 - R + 2}C${x1 - 30} ${y1 - R - 38} ${x1 + 30} ${y1 - R - 38} ${x1 + 10} ${y1 - R + 2}`;
      [lx, ly] = [x1, y1 - R - 40];
    } else {
      const dx = b.x - a.x;
      let bend = 0;
      if (!tree && jumps(a, b)) bend = -(34 + dx * 15) * 2 + 30;
      if (!tree && dx <= 0) bend = (34 + Math.abs(dx) * 15) * 2 - 30;
      const mx = (x1 + x2) / 2, my = (y1 + y2) / 2 + bend;
      const cut = (x, y) => { const L = Math.hypot(mx - x, my - y) || 1; return [x + ((mx - x) / L) * R, y + ((my - y) / L) * R]; };
      const [sx, sy] = cut(x1, y1), [tx, ty] = cut(x2, y2);
      d = `M${sx} ${sy}Q${mx} ${my} ${tx} ${ty}`;
      [lx, ly] = [mx, (sy + ty) / 4 + my / 2 + (bend ? 0 : -9)];
    }
    const p = svg('path', { d, 'marker-end': tree ? null : 'url(#tip)' });
    paths.set(e.from + '>' + e.to, p);
    s.append(p);
    if (e.label) labels.push(svg('text', { x: lx, y: ly, class: 'elabel' }, e.label.replace('□', 'blank')));
  }
  for (const n of r.nodes) {
    const x = px(n), y = py(n), g = svg('g', { class: n.leaf ? `leaf b-${n.label}` : '' });
    if (n.start && !tree) s.append(svg('path', { d: `M${x - R - 34} ${y}H${x - R}`, 'marker-end': 'url(#tip)' }));
    g.append(svg('circle', { cx: x, cy: y, r: R }));
    if (n.accept) g.append(svg('circle', { cx: x, cy: y, r: R + 5, class: 'ring' }));
    g.append(svg('text', { x, y, style: n.label.length > 4 ? 'font-size:11px' : null }, n.label));
    groups.set(n.id, g);
    s.append(g);
  }
  s.append(...labels);
  return { node: s, groups, paths };
}

function player(r, kind) {
  const verdict = el('div', { class: `verdict ${r.accepted ? 'yes' : 'no'}` }, el('b', {}, r.result), el('p', {}, r.why));
  const rules = r.rules ? el('div', { class: 'block' }, el('h3', {}, 'Grammar rules'), el('pre', { class: 'rules' }, r.rules.replaceAll('eps', 'ε').replaceAll('->', '→'))) : null;
  if (!r.steps.length) return [verdict, rules].filter(Boolean);
  const g = graph(r);
  const holder = el('div', { class: 'graph', tabindex: 0, role: 'group', 'aria-label': 'State diagram' });
  holder.append(g.node);
  const tape = el('div', { class: 'tape', role: 'img', 'aria-label': 'Input' });
  const form = r.tree ? el('p', { class: 'rules' }) : null;
  const stack = kind === 'pda' ? el('div', { class: 'stack', 'aria-label': 'Stack, top first' }) : null;
  const say = el('p', { class: 'say', 'aria-live': 'polite' });
  const slider = el('input', { type: 'range', min: 0, max: r.steps.length - 1, value: 0, 'aria-label': 'Step', oninput: () => { stop(); play.textContent = 'Play'; show(+slider.value); } });
  const button = (text, fn) => el('button', { type: 'button', class: 'quiet', onclick: () => { stop(); play.textContent = 'Play'; fn(); } }, text);
  let at = 0;
  const born = new Map();
  if (r.tree) r.steps.forEach((s, i) => s.nodes.forEach((id) => born.has(id) || born.set(id, i)));

  function show(i) {
    at = Math.max(0, Math.min(r.steps.length - 1, i));
    slider.value = at;
    const s = r.steps[at];
    for (const [id, n] of g.groups) { n.classList.toggle('on', s.nodes.includes(id)); if (r.tree) n.classList.toggle('unborn', born.get(id) > at); }
    const used = new Set(s.edges.map((e) => e.join('>')));
    for (const [key, p] of g.paths) { p.classList.toggle('on', used.has(key)); if (r.tree) p.classList.toggle('unborn', born.get(key.split('>')[1]) > at); }
    if (!r.tree) {
      const text = s.tape ?? r.sequence, focus = s.head ?? s.pos;
      tape.replaceChildren(...[...text].map((c, k) => el('b', { class: [`b-${c}`, kind !== 'tm' && k <= focus ? 'read' : '', k === focus ? 'now' : '', kind !== 'tm' && r.marks.some(([a, z]) => k >= a && k < z && focus >= z - 1) ? 'hit' : ''].join(' ') }, c === '□' ? '' : c)));
      const cell = tape.children[Math.max(0, focus)];
      if (cell) tape.scrollLeft = cell.offsetLeft - tape.offsetLeft - tape.clientWidth / 2;
    }
    if (form) form.textContent = `S ⇒ ${s.form.replaceAll('eps', 'ε')}`;
    stack?.replaceChildren(...s.stack.map((c) => el('b', { class: `b-${c}` }, c)));
    say.textContent = `Step ${at} of ${r.steps.length - 1}. ${s.text}`;
    const on = g.groups.get(s.nodes.at(-1))?.querySelector('circle');
    if (on) { holder.scrollLeft = on.cx.baseVal.value - holder.clientWidth / 2; holder.scrollTop = on.cy.baseVal.value - holder.clientHeight / 2; }
  }
  const play = el('button', { type: 'button', class: 'solid', onclick: () => {
    if (timer) { stop(); play.textContent = 'Play'; return; }
    if (at === r.steps.length - 1) show(0);
    play.textContent = 'Pause';
    timer = setInterval(() => { if (at >= r.steps.length - 1) { stop(); play.textContent = 'Play'; } else show(at + 1); }, 700);
  } }, 'Play');
  const machine = el('div', { class: `machine ${kind}` },
    r.tree ? form : el('div', {}, el('h3', { style: 'margin:0 0 .5rem' }, kind === 'tm' ? 'Tape' : 'Input'), tape),
    stack ? el('div', { class: 'work' }, holder, el('div', {}, el('h3', { style: 'margin:0 0 .5rem' }, 'Stack'), stack)) : holder,
    el('div', { class: 'player' }, play, button('Back', () => show(at - 1)), button('Step', () => show(at + 1)), button('End', () => show(r.steps.length - 1)), slider), say);
  requestAnimationFrame(() => show(0));
  return [verdict, machine, rules].filter(Boolean);
}

/** Switch to a model tab. Returns false when `kind` is not one. */
export function openModel(kind) {
  if (!Object.hasOwn(MODELS, kind)) return false;
  if (kind === current) return true;
  current = kind;
  stop();
  $$('#model-tabs button').forEach((b) => { const on = b.id === `tab-${kind}`; b.setAttribute('aria-selected', on); b.tabIndex = on ? 0 : -1; });
  const m = MODELS[kind], pane = $('#model-pane');
  pane.setAttribute('aria-labelledby', `tab-${kind}`);
  const seq = el('input', { type: 'text', id: 'm-seq', value: m.seq, spellcheck: 'false', autocomplete: 'off' });
  let second = null;
  if (m.pattern) second = el('input', { type: 'text', id: 'm-pat', value: m.pattern, spellcheck: 'false', autocomplete: 'off' });
  else if (kind === 'cfg') second = el('select', { id: 'm-pat' }, el('option', { value: 'complementary' }, 'Complementary pairs'), el('option', { value: 'basic' }, 'Any DNA string'));
  const out = el('div', { class: 'out' });
  const run = el('button', { class: 'solid' }, 'Run');
  const form = el('form', { class: 'bench', onsubmit: (e) => {
    e.preventDefault();
    stop();
    withStatus(run, out, async () => {
      const problem = sequenceProblem(seq.value, kind === 'cfg' || kind === 'pda' ? 60 : 300);
      const wrongPattern = m.pattern && kind !== 'regex' ? sequenceProblem(second.value.replaceAll(',', ' '), 200) : '';
      seq.setAttribute('aria-invalid', Boolean(problem));
      second?.setAttribute('aria-invalid', Boolean(wrongPattern));
      if (problem || wrongPattern) throw new Error(problem || `${m.label}: ${wrongPattern.replace('a DNA sequence', 'a pattern')}`);
      const body = { kind, sequence: seq.value };
      if (kind === 'cfg') body.grammar = second.value;
      else if (second) body.pattern = second.value;
      const r = await api('model', body);
      if (current !== kind) return;
      state.model = body;
      out.replaceChildren(...player(r, kind));
    });
  } }, el('div', { class: 'fields' }, el('div', {}, el('label', { for: 'm-seq' }, 'Sequence'), seq),
    second ? el('div', {}, el('label', { for: 'm-pat' }, m.label ?? 'Grammar'), second) : el('span'), run));
  pane.replaceChildren(el('h3', { style: 'margin:1rem 0 0' }, m.name),
    el('div', { class: 'intro' }, ...[['What it is', m.what], ['What it is for', m.why], ['In DNA work', m.dna]].map(([h, p]) => el('div', {}, el('h3', {}, h), el('p', {}, p)))), form, out);
  form.requestSubmit();
  return true;
}

export function startModels() {
  const kinds = Object.keys(MODELS);
  $('#model-tabs').append(...kinds.map((k) => el('button', { type: 'button', role: 'tab', id: `tab-${k}`, 'aria-controls': 'model-pane', onclick: () => openModel(k) }, MODELS[k].tab)));
  $('#model-tabs').addEventListener('keydown', (e) => {
    const d = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
    if (!d) return;
    const next = kinds[(kinds.indexOf(current) + d + kinds.length) % kinds.length];
    openModel(next);
    $(`#tab-${next}`).focus();
  });
  const first = new IntersectionObserver(([e]) => { if (e.isIntersecting) { first.disconnect(); if (!current) openModel('dfa'); } }, { rootMargin: '400px' });
  first.observe($('#models'));
}
