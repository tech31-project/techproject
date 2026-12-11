// Teaching sections: the scale ruler, the base viewer, the workflow and the evidence illustration.
import { $, $$, api, el, HBB, letters, reducedMotion, SICKLE, svg } from './util.js';

const SCALE = [
  ['Base pair', 1, '1 pair', 'One letter and its partner. Each pair adds about a third of a nanometre to the helix.'],
  ['Codon', 3, '3 pairs', 'Three letters that specify one amino acid, or a stop signal, when a gene is translated.'],
  ['Helix turn', 10.5, 'about 10.5 pairs', 'One full twist of the double helix in its usual form.'],
  ['HBB gene', 1600, 'about 1,600 pairs', 'The gene this site uses as its example. It encodes one half of adult haemoglobin’s protein chains.'],
  ['Chromosome 11', 135e6, 'about 135 million', 'The chromosome that carries HBB. Human cells have 23 pairs of chromosomes.'],
  ['Haploid genome', 3.1e9, 'about 3 billion', 'One complete set of chromosomes, as found in an egg or sperm cell.'],
  ['Most body cells', 6.2e9, 'about 6 billion', 'Most cells with a nucleus carry two sets, one from each parent.'],
];

const BASES = {
  A: ['Adenine', 'A purine, with two rings', 'C₅H₅N₅', 'Thymine, through two hydrogen bonds', 'Beyond DNA, adenine is part of ATP, the molecule cells use to carry energy.'],
  T: ['Thymine', 'A pyrimidine, with one ring', 'C₅H₆N₂O₂', 'Adenine, through two hydrogen bonds', 'In RNA its place is taken by uracil, which is why RNA is written with U.'],
  G: ['Guanine', 'A purine, with two rings', 'C₅H₅N₅O', 'Cytosine, through three hydrogen bonds', 'The third bond is one reason GC-rich DNA is harder to pull apart.'],
  C: ['Cytosine', 'A pyrimidine, with one ring', 'C₄H₅N₃O', 'Guanine, through three hydrogen bonds', 'Cells attach small methyl groups to some cytosines, which can change how genes are used.'],
};

/** Build a 3D view when its host is about to scroll into sight. */
export function lazyView(host, build) {
  const seen = new IntersectionObserver(async ([e]) => {
    if (!e.isIntersecting) return;
    seen.disconnect();
    try {
      if (new URLSearchParams(location.search).has('nowebgl')) throw new Error('disabled by URL');
      const helix = await import('./helix.js');
      build(helix, helix.viewer(host));
    } catch (error) {
      console.info('3D view unavailable.', error.message);
      host.classList.add('off');
    }
  }, { rootMargin: '300px' });
  seen.observe(host);
}

function scaleRuler() {
  const top = Math.log10(6.2e9);
  const buttons = SCALE.map((row, i) => el('button', { type: 'button', onclick: () => pick(i) },
    el('span', {}, row[0]), el('i', { style: `--w:${Math.max(1, (Math.log10(row[1]) / top) * 100)}%` }), el('span', {}, row[2])));
  const pick = (i) => {
    buttons.forEach((b, k) => b.setAttribute('aria-pressed', k === i));
    $('#scale-detail').replaceChildren(el('b', {}, SCALE[i][0]), el('p', {}, SCALE[i][3]));
  };
  $('#scale-list').append(...buttons);
  pick(5);
}

function baseExplorer() {
  let show3d = null, current = 'A';
  const pick = (l) => {
    current = l;
    $$('#base-tabs button').forEach((b) => b.setAttribute('aria-pressed', b.textContent === l));
    const [name, kind, formula, pair, role] = BASES[l];
    $('#base-detail').replaceChildren(el('b', { class: `b-${l}` }, name),
      el('dl', {}, el('dt', {}, 'Type'), el('dd', {}, kind), el('dt', {}, 'Formula'), el('dd', {}, formula), el('dt', {}, 'Pairs with'), el('dd', {}, pair)),
      el('p', {}, role));
    show3d?.(l);
  };
  $('#base-tabs').append(...'ATGC'.split('').map((l) => el('button', { type: 'button', onclick: () => pick(l) }, l)));
  pick('A');
  lazyView($('#base-view'), (helix, stage) => {
    const drag = helix.dragRotate($('#base-view'));
    let mol, t = 0;
    stage.camera.position.z = 30;
    stage.scene.fog = null;
    show3d = (l) => {
      mol?.dispose();
      mol = stage.build(l, { hbonds: true, elements: true });
      mol.pose({ twist: 0 });
      // The chosen base keeps full colour; its partner is muted.
      mol.paint((item) => (item.strand === -1 ? 0.45 : 1));
    };
    show3d(current);
    stage.frame = (dt) => {
      if (!reducedMotion()) t += dt;
      drag.tick();
      stage.roll.rotation.set(1.15 + Math.sin(t * 0.5) * 0.2 + drag.pitch, Math.sin(t * 0.4) * 0.35 + drag.yaw, 0);
    };
    stage.wake();
  });
}

async function workflow() {
  const list = $('#flow-steps'), pane = $('#flow-pane'), play = $('#flow-play');
  const marked = (seq, marks) => letters(seq).map((b, i) => (marks.some(([a, z]) => i >= a && i < z) ? el('mark', {}, b.textContent) : b));
  let data;
  const load = () => (data ??= Promise.all([
    api('analyze', { sequence: HBB }), api('compare', { reference: HBB, sample: SICKLE }),
    api('model', { kind: 'dfa', sequence: HBB, pattern: 'CTG' }),
    api('report', { sequence: HBB, reference: HBB, sample: SICKLE }),
  ]).then(([analysis, comparison, model, report]) => ({ analysis, comparison, model, report })));
  const box = (...c) => el('div', { class: 'seqbox' }, ...c);
  const pairView = (d) => {
    const a = d.comparison.ref_aligned.slice(9, 30), b = d.comparison.sam_aligned.slice(9, 30);
    const row = (s, other, name) => el('div', { class: 'line' }, el('span', {}, name), el('div', { class: 'cells' },
      [...s].map((c, i) => el('b', { class: c !== other[i] ? 'diff Substitution' : '' }, c))));
    return el('div', { class: 'align' }, el('div', {}, row(a, b, 'Reference'), row(b, a, 'Sample')));
  };
  const STEPS = [
    ['Input', 'You paste a sequence or open a file.', 'Raw text.', 'Everything later depends on what was entered, so it is kept visible.', () => box(HBB)],
    ['Validation', 'Headers and spaces are removed. Any letter other than A, T, G or C stops the run.', 'A clean sequence, or a message naming the problem.', 'A silent typo would become a false difference later.', () => [box('ATGGT', el('mark', { style: 'color:var(--del);background:none' }, 'X'), 'CAT'), el('p', { class: 'error' }, "Invalid character(s) in the DNA sequence: 'X'. Only A, T, G and C are allowed.")]],
    ['Analysis', 'The bases are counted and the complement is worked out.', 'Length, composition and GC content.', 'Composition is a quick check that a sequence is what you think it is.', (d) => [composition(d.analysis), el('p', {}, `${d.analysis.length} bases, ${d.analysis.gc}% GC.`)]],
    ['Recognition', 'An automaton reads the sequence once, looking for a pattern.', 'The position of every match.', 'Patterns such as start codons mark places worth a closer look.', (d) => [box(...marked(HBB, d.model.marks)), el('p', {}, d.model.result)]],
    ['Comparison', 'Reference and sample are lined up at the lowest cost.', 'An alignment, with gaps where one sequence is longer.', 'Without alignment, one inserted letter would make everything after it look wrong.', pairView],
    ['Detection', 'Each column that disagrees is classified.', 'A list of substitutions, insertions and deletions.', 'This is where software stops being sure. A difference is a fact; its meaning is not.', (d) => el('p', { class: 'headline' }, el('b', { style: 'color:var(--sub)' }, d.comparison.edits[0].type), ` at position ${d.comparison.edits[0].ref_pos}: ${d.comparison.edits[0].reference} to ${d.comparison.edits[0].sample}`)],
    ['Visualisation', 'Results are drawn on the sequence, in charts and on the 3D molecule.', 'Something you can inspect letter by letter.', 'A position is easier to reason about when you can see its neighbours.', (d) => [pairView(d), el('p', {}, el('a', { href: '#explorer' }, 'Open the mutation explorer'))]],
    ['Explanation', 'Each result comes with a plain sentence, and the Copilot answers questions about it.', 'An explanation tied to the actual output.', 'Students can check their understanding. It explains computation and never diagnoses.', (d) => el('p', {}, d.comparison.edits[0].text)],
    ['Report', 'Everything is written to a document.', 'A Markdown file with method, results and limits.', 'Results can be checked, shared and repeated.', (d) => el('pre', { tabindex: 0 }, d.report.markdown)],
  ];
  let timer = null, at = 0;
  const stop = () => { clearInterval(timer); timer = null; play.textContent = 'Play'; };
  const show = async (i) => {
    at = i;
    $$('button', list).forEach((b, k) => {
      k === i ? b.setAttribute('aria-current', 'step') : b.removeAttribute('aria-current');
      b.classList.toggle('past', k < i);
    });
    const [name, what, out, why, demo] = STEPS[i];
    const words = el('div', { class: 'words' }, el('h3', {}, name), el('p', { class: 'lede' }, what),
      el('dl', {}, el('dt', {}, 'Produces'), el('dd', {}, out), el('dt', {}, 'Why it matters'), el('dd', {}, why)));
    let view;
    try { view = demo(await load()); } catch (error) { data = null; view = el('p', { class: 'error' }, error.message); }
    if (at === i) pane.replaceChildren(words, el('div', { class: 'demo' }, ...[view].flat()));
  };
  list.append(...STEPS.map(([name], i) => el('li', {}, el('button', { type: 'button', onclick: () => { stop(); show(i); } }, el('i', {}, String(i + 1)), name))));
  play.addEventListener('click', () => {
    if (timer) return stop();
    play.textContent = 'Pause';
    if (at === STEPS.length - 1) show(0);
    timer = setInterval(() => (at < STEPS.length - 1 ? show(at + 1) : stop()), 3200);
  });
  show(0);
}

export function composition(a) {
  const color = { A: 'base-a', T: 'base-t', G: 'base-g', C: 'base-c' };
  return el('div', { class: 'block' }, el('div', { class: 'compo', role: 'img', 'aria-label': Object.entries(a.counts).map(([b, n]) => `${b} ${n}`).join(', ') },
    Object.entries(a.counts).map(([b, n]) => el('span', { style: `--n:${n};--c:var(--${color[b]})` }, b))),
  el('div', { class: 'key' }, Object.entries(a.counts).map(([b, n]) => el('span', {}, el('b', { style: `--k:var(--${color[b]})` }, b), `${n} (${((100 * n) / a.length).toFixed(1)}%)`))));
}

// One HBB letter followed from sequence to patient; the line marks where this platform stops.
function evidence() {
  const art = svg('svg', { viewBox: '0 0 1200 260', role: 'img', 'aria-label': 'Five stages: a DNA strand, two aligned strands with one mismatch, a gene map, a balance of evidence, and a red blood cell beside a sickled one. A dashed line after the third stage marks where this platform stops.' });
  const add = (tag, a, ...c) => { const n = svg(tag, a, ...c); art.append(n); return n; };
  const hex = { A: '#f0936b', T: '#74b3ec', G: '#dcb765', C: '#45c79b' };
  const ladder = (x, y, seq, up, bad) => {
    add('path', { d: `M${x - 10} ${y}h${seq.length * 24 + 4}`, stroke: '#16866a', 'stroke-width': 9, 'stroke-linecap': 'round' });
    [...seq].forEach((b, i) => {
      add('rect', { x: x + i * 24 - 6, y: up ? y + 6 : y - 46, width: 14, height: 40, rx: 4, fill: i === bad ? '#9cc9f5' : hex[b] });
      add('text', { x: x + i * 24 + 1, y: up ? y + 31 : y - 21, fill: '#07110d', 'font-size': 13, 'font-weight': 600, 'text-anchor': 'middle' }, b);
    });
  };
  ladder(26, 106, 'CCTGAGG', true);
  ladder(26, 200, 'GGACTCC', false);
  ladder(266, 106, 'CCTGAGG', true, 4);
  ladder(266, 200, 'CCTGTGG', false, 4);
  const s = (d, o = {}) => add('path', { d, fill: 'none', stroke: 'var(--soft)', 'stroke-width': 2, 'stroke-linecap': 'round', 'stroke-linejoin': 'round', ...o });
  s('M505 150h185');
  [[518, 24], [572, 46], [648, 30]].forEach(([x, w]) => add('rect', { x, y: 134, width: w, height: 32, rx: 5, fill: 'var(--field)', stroke: 'var(--accent)', 'stroke-width': 2 }));
  s('M526 128V88', { stroke: 'var(--sub)' });
  add('circle', { cx: 526, cy: 80, r: 8, fill: 'var(--sub)' });
  s('M716 56v168', { stroke: 'var(--pick)', 'stroke-dasharray': '3 8' });
  s('M830 78v118M796 206h68M764 100l132-22M764 100l-24 58h48zM896 78l-24 58h48z');
  [[752, 150], [768, 150], [760, 137], [889, 128], [903, 128]].forEach(([x, y]) => add('circle', { cx: x, cy: y, r: 6, fill: '#55a7cc' }));
  add('circle', { cx: 1030, cy: 146, r: 46, fill: '#8d2f31' });
  add('circle', { cx: 1030, cy: 146, r: 21, fill: '#6d2326' });
  add('path', { d: 'M1112 92c62 18 70 92 14 118 26-42 24-82-14-118z', fill: '#8d2f31' });
  add('text', { x: 728, y: 250, fill: 'var(--pick)', 'font-size': 15 }, 'This platform stops here');
  $('#evidence-art').append(art);
}

export function startLearn() {
  scaleRuler();
  baseExplorer();
  workflow();
  evidence();
}
