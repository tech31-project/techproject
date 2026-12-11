// Analysis, comparison and the mutation explorer.
import { $, $$, api, download, el, HBB, letters, reducedMotion, sequenceProblem, SICKLE, state, svg, withStatus } from './util.js';
import { composition, lazyView } from './learn.js';

const SAMPLES = {
  hbb: HBB,
  gc: 'GGCGCGGCCGCAGGCGGCTGCGGGCCATGGCCGCGGGCTCCGGCGCACTGCGGCGC',
  at: 'ATTATAAATTGATTTAAATATGAATAATTTCTTAATAAAGTTATTTAACATTATAA',
};
const PAIRS = {
  sub: [HBB, SICKLE],
  ins: [HBB, HBB.slice(0, 21) + 'C' + HBB.slice(21)],
  del: [HBB, HBB.slice(0, 15) + HBB.slice(18)],
  mix: [HBB, HBB.slice(0, 8) + 'G' + HBB.slice(9, 24) + 'TA' + HBB.slice(24, 40) + HBB.slice(41)],
};

// ---- analysis
function gcChart(a) {
  const W = $('#analyze-out').clientWidth, H = 190, L = 40, B = 26, pts = a.gc_track, last = Math.max(1, a.length - a.gc_window + 1);
  const x = (p) => L + ((p - 1) / Math.max(1, last - 1)) * (W - L), y = (v) => (H - B) * (1 - v / 100);
  const s = svg('svg', { viewBox: `0 0 ${W} ${H}`, role: 'img', 'aria-label': `GC content along the sequence, between ${Math.min(...pts.map((p) => p[1]))} and ${Math.max(...pts.map((p) => p[1]))} percent` });
  for (const v of [0, 50, 100]) s.append(svg('path', { d: `M${L} ${y(v)}H${W}`, stroke: 'var(--line)' }), svg('text', { x: 0, y: y(v) + (v === 100 ? 12 : 4) }, `${v}%`));
  const line = pts.map(([p, v], i) => `${i ? 'L' : 'M'}${x(p).toFixed(1)} ${y(v).toFixed(1)}`).join('');
  s.append(svg('path', { d: `M${L} ${y(a.gc)}H${W}`, stroke: 'var(--pick)', 'stroke-dasharray': '2 6' }),
    svg('path', { d: line, fill: 'none', stroke: 'var(--accent)', 'stroke-width': 2.5, 'stroke-linejoin': 'round' }),
    svg('text', { x: L, y: H - 4 }, 'Window start 1'), svg('text', { x: W, y: H - 4, 'text-anchor': 'end' }, String(last)));
  return s;
}

function sequenceBlock(title, sequence) {
  const copy = el('button', { class: 'quiet small', type: 'button', onclick: async () => {
    try { await navigator.clipboard.writeText(sequence); copy.textContent = 'Copied'; } catch { copy.textContent = 'Copy failed'; }
    setTimeout(() => { copy.textContent = 'Copy'; }, 1500);
  } }, 'Copy');
  return el('div', { class: 'block' }, el('div', { class: 'head' }, el('h3', {}, title), copy),
    el('div', { class: 'seqbox', tabindex: 0, role: 'group', 'aria-label': title }, sequence.length > 3000 ? sequence : letters(sequence)));
}

function renderAnalysis(a) {
  const codons = Object.entries(a.codons).flatMap(([k, v]) => [el('dt', {}, k === 'ATG' ? 'ATG, start' : `${k}, stop`), el('dd', {}, v.length ? v.slice(0, 25).join(', ') + (v.length > 25 ? ` and ${v.length - 25} more` : '') : 'none')]);
  $('#analyze-out').replaceChildren(
    ...(a.notices.length ? [el('p', { class: 'hint' }, a.notices.join(' '))] : []),
    el('p', { class: 'headline' }, 'A sequence of ', el('b', {}, a.length.toLocaleString()), a.length === 1 ? ' base, ' : ' bases, ', el('b', {}, `${a.gc}%`), ' G or C and ', el('b', {}, `${a.at}%`), ' A or T.'),
    el('div', { class: 'block' }, el('h3', {}, 'Composition'), composition(a)),
    el('div', { class: 'block chart' }, el('h3', {}, 'GC content along the sequence'), gcChart(a), el('p', { class: 'hint' }, `Each point covers ${a.gc_window} bases. The gold line is the average.`)),
    el('div', { class: 'block' }, el('h3', {}, 'More statistics'), el('dl', { class: 'facts' },
      el('dt', {}, 'Purines (A, G)'), el('dd', {}, `${a.purines}`), el('dt', {}, 'Pyrimidines (T, C)'), el('dd', {}, `${a.length - a.purines}`), codons),
    el('p', { class: 'hint' }, 'Codon positions count every reading frame, so most are chance matches rather than real starts or stops.')),
    sequenceBlock('Your sequence', a.sequence), sequenceBlock('Complement', a.complement), sequenceBlock('Reverse complement', a.reverse_complement));
}

// ---- comparison
const columnType = (a, b) => (a === b ? '' : a === '-' ? 'Insertion' : b === '-' ? 'Deletion' : 'Substitution');

function renderComparison(c) {
  const A = c.ref_aligned, B = c.sam_aligned, rows = [];
  for (let i = 0; i < A.length; i += 48) {
    const cells = (pick) => el('div', { class: 'cells' }, [...A.slice(i, i + 48)].map((_, k) => {
      const type = columnType(A[i + k], B[i + k]);
      return el('b', { class: type ? `diff ${type}` : '' }, pick(A[i + k], B[i + k]));
    }));
    rows.push(el('div', {}, el('div', { class: 'line' }, el('span', {}, 'Reference'), cells((a) => a)),
      el('div', { class: 'line', 'aria-hidden': 'true' }, el('span'), cells((a, b) => ({ '': '|', Insertion: '+', Deletion: '−', Substitution: '×' }[columnType(a, b)]))),
      el('div', { class: 'line' }, el('span', {}, 'Sample'), cells((a, b) => b))));
  }
  const n = c.edits.length;
  $('#compare-out').replaceChildren(
    ...(c.notices.length ? [el('p', { class: 'hint' }, [...new Set(c.notices)].join(' '))] : []),
    el('p', { class: 'headline' }, n ? [el('b', {}, String(n)), n === 1 ? ' difference. ' : ' differences. '] : 'The sequences are identical. ', el('b', {}, `${c.identity}%`), ' of aligned positions agree.'),
    el('div', { class: 'key' }, el('span', { class: 'Substitution' }, el('b', {}, '×'), `Substituted bases ${c.counts.Substitution}`), el('span', { class: 'Insertion' }, el('b', {}, '+'), `Inserted bases ${c.counts.Insertion}`), el('span', { class: 'Deletion' }, el('b', {}, '−'), `Deleted bases ${c.counts.Deletion}`)),
    el('div', { class: 'align', tabindex: 0, role: 'group', 'aria-label': 'Alignment' }, rows),
    ...(n ? [el('div', { class: 'block' }, el('div', { class: 'head' }, el('h3', {}, 'Every difference'), el('button', { class: 'quiet small', type: 'button', onclick: () => download('differences.csv', csv(c), 'text/csv') }, 'Download CSV')),
      el('ol', { class: 'edits' }, c.edits.map((e) => el('li', { class: e.type }, el('button', { type: 'button', onclick: () => { select(e.column); $('#explorer').scrollIntoView(); } },
        el('b', {}, e.type), el('span', { class: 'mono' }, `${e.reference} → ${e.sample}`), el('span', {}, e.text))))))] : []),
    el('p', { class: 'hint' }, 'A difference between two sequences is not a diagnosis. ', c.coding ? 'Codon labels assume both start in frame at ATG.' : 'Codon effects are not labelled because both sequences do not start with ATG.'));
}

const csv = (c) => ['type,reference_position,sample_position,reference,sample,effect,codon', ...c.edits.map((e) => [e.type, e.ref_pos, e.sample_pos, e.reference, e.sample, e.effect, e.codon].join(','))].join('\n');

// ---- explorer
let chosen = 0, draw3d = null;

function openExplorer(c) {
  $('#explore-empty').hidden = true;
  $('#explore').hidden = false;
  $('#explore-strip').replaceChildren(...[...c.ref_aligned].map((a, i) => {
    const type = columnType(a, c.sam_aligned[i]);
    return el('button', { type: 'button', class: type ? `diff ${type}` : '', 'aria-label': `Column ${i + 1}, reference ${a}, sample ${c.sam_aligned[i]}${type ? ', ' + type : ''}`, onclick: () => select(i) }, el('span', {}, a), el('span', {}, c.sam_aligned[i]));
  }));
  for (const id of ['#prev-edit', '#next-edit']) $(id).disabled = !c.edits.length;
  select(c.edits[0]?.column ?? 0);
}

function select(i) {
  const c = state.comparison;
  chosen = i;
  const strip = $('#explore-strip');
  [...strip.children].forEach((b, k) => b.setAttribute('aria-pressed', k === i));
  const b = strip.children[i];
  strip.scrollLeft = b.offsetLeft - strip.offsetLeft - strip.clientWidth / 2;
  const edit = c.edits.find((e) => e.column === i), A = c.ref_aligned, B = c.sam_aligned;
  const from = Math.max(0, i - 6), to = i + 7;
  const line = (s, name) => el('div', { class: 'line' }, el('span', {}, name), el('div', { class: 'cells' }, [...s.slice(from, to)].map((x, k) => {
    const type = columnType(A[from + k], B[from + k]);
    return el('b', { class: type ? `diff ${type}` : '', style: from + k === i ? 'box-shadow:inset 0 0 0 2px var(--pick)' : '' }, x);
  })));
  const glyph = (x) => (x === '-' ? el('small', {}, 'absent') : el('span', { class: `b-${x}` }, x));
  const pos = A.slice(0, i + 1).replaceAll('-', '').length, spos = B.slice(0, i + 1).replaceAll('-', '').length;
  $('#explore-detail').replaceChildren(
    el('div', { class: 'swap' }, glyph(A[i]), ...(edit ? [el('small', {}, 'to'), glyph(B[i])] : [])),
    el('dl', { class: 'facts' }, el('dt', {}, 'Original'), el('dd', {}, A[i] === '-' ? 'none' : `${A[i]}, reference position ${pos}`),
      el('dt', {}, 'Sample'), el('dd', {}, B[i] === '-' ? 'none' : `${B[i]}, sample position ${spos}`),
      el('dt', {}, 'Category'), el('dd', { class: edit?.type ?? '', style: edit ? 'color:var(--k)' : '' }, edit ? edit.type : 'Match'),
      ...(edit && edit.codon !== '-' ? [el('dt', {}, 'Codon'), el('dd', {}, edit.codon)] : [])),
    el('div', { class: 'align' }, el('div', {}, line(A, 'Reference'), line(B, 'Sample'))),
    el('p', {}, edit ? edit.text : 'Both sequences agree here.'),
    el('p', { class: 'hint' }, 'The molecule shows the aligned columns around this position. Changed pairs are ringed in gold; a deleted pair is the one the sample has lost.'));
  draw3d?.();
}

function step(direction) {
  const cols = state.comparison.edits.map((e) => e.column);
  const next = direction > 0 ? cols.find((x) => x > chosen) ?? cols[0] : cols.findLast((x) => x < chosen) ?? cols.at(-1);
  select(next);
}

function explorer3d() {
  let zoom = 58;
  $('#zoom-in').addEventListener('click', () => { zoom = Math.max(34, zoom - 10); });
  $('#zoom-out').addEventListener('click', () => { zoom = Math.min(110, zoom + 10); });
  $('#prev-edit').addEventListener('click', () => step(-1));
  $('#next-edit').addEventListener('click', () => step(1));
  lazyView($('#explore-view'), (helix, stage) => {
    const drag = helix.dragRotate($('#explore-view'));
    let mol, marks, t = 0, z = zoom;
    stage.scene.fog.near = 60;
    stage.scene.fog.far = 130;
    draw3d = () => {
      const c = state.comparison;
      if (!c) return;
      const from = Math.max(0, chosen - 5), to = Math.min(c.ref_aligned.length, chosen + 6);
      let seq = '';
      marks = new Map();
      for (let i = from; i < to; i++) {
        const type = columnType(c.ref_aligned[i], c.sam_aligned[i]);
        seq += c.sam_aligned[i] === '-' ? c.ref_aligned[i] : c.sam_aligned[i];
        if (type) marks.set(i - from, 1);
      }
      mol?.dispose();
      mol = stage.build(seq, { backbone: true, letters: true });
      mol.pose({ twist: helix.TWIST * 0.3, letters: 1 });
      mol.paint((item) => (item.k === chosen - from || marks.has(item.k) ? 1 : item.letter === 'bb' ? 1 : 0.6));
      stage.spin.position.y = -mol.height(chosen - from);
      stage.home = Math.PI - (chosen - from) * helix.TWIST * 0.3;
    };
    draw3d();
    stage.frame = (dt) => {
      if (!reducedMotion()) t += dt;
      drag.tick();
      mol?.mark(marks, reducedMotion() ? null : t);
      z += (zoom - z) * Math.min(1, dt * 6);
      stage.camera.position.z = z;
      stage.roll.rotation.set(0.25 + drag.pitch, 0, -Math.PI / 2);
      stage.spin.rotation.y = (stage.home ?? 0) + Math.sin(t * 0.5) * 0.25 + drag.yaw;
    };
    stage.wake();
  });
}

// ---- wiring
export function startLab() {
  const seq = $('#seq'), check = $('#seq-check'), allowU = $('#allow-u');
  const validate = () => {
    const problem = seq.value.trim() ? sequenceProblem(seq.value, 20_000, allowU.checked) : '';
    check.className = `check ${problem ? 'bad' : 'good'}`;
    check.textContent = problem || (seq.value.trim() ? 'Valid sequence.' : '');
    seq.setAttribute('aria-invalid', Boolean(problem));
  };
  seq.addEventListener('input', validate);
  allowU.addEventListener('change', validate);
  $$('[data-fill]').forEach((b) => b.addEventListener('click', () => { $('#' + b.dataset.fill).value = SAMPLES[b.dataset.sample]; validate(); $('#analyze-form').requestSubmit(); }));
  $('#seq-file').addEventListener('change', async (e) => {
    const file = e.target.files[0];
    e.target.value = '';
    if (!file) return;
    if (file.size > 150_000) { check.className = 'check bad'; check.textContent = 'That file is too large. The limit is 20,000 bases.'; return; }
    seq.value = await file.text();
    validate();
  });
  $('#analyze-form').addEventListener('submit', (e) => {
    e.preventDefault();
    withStatus(e.submitter ?? $('#analyze-form .solid'), $('#analyze-out'), async () => {
      state.sequence = '';
      const problem = sequenceProblem(seq.value, 20_000, allowU.checked);
      if (problem) throw new Error(problem);
      const a = await api('analyze', { sequence: seq.value, allow_u: allowU.checked });
      state.sequence = a.sequence;
      renderAnalysis(a);
    });
  });

  const ref = $('#ref'), sam = $('#sam');
  $$('[data-pair]').forEach((b) => b.addEventListener('click', () => { [ref.value, sam.value] = PAIRS[b.dataset.pair]; $('#compare-form').requestSubmit(); }));
  $('#compare-form').addEventListener('submit', (e) => {
    e.preventDefault();
    withStatus(e.submitter ?? $('#compare-form .solid'), $('#compare-out'), async () => {
      // A failed run must not leave the previous pair in the explorer, the report or the Copilot.
      Object.assign(state, { reference: '', sample: '', comparison: null });
      $('#explore').hidden = true;
      $('#explore-empty').hidden = false;
      let first = '';
      for (const [box, name] of [[ref, 'Reference'], [sam, 'Sample']]) {
        const problem = sequenceProblem(box.value, 1_000);
        box.setAttribute('aria-invalid', Boolean(problem));
        if (problem) first ||= `${name}: ${problem}`;
      }
      if (first) throw new Error(first);
      const c = await api('compare', { reference: ref.value, sample: sam.value });
      Object.assign(state, { reference: c.reference, sample: c.sample, comparison: c });
      renderComparison(c);
      openExplorer(c);
    });
  });
  seq.value = HBB;
  [ref.value, sam.value] = PAIRS.sub;
  validate();
  explorer3d();
  // Start with real results on the page, so no instrument opens empty.
  $('#analyze-form').requestSubmit();
  $('#compare-form').requestSubmit();
}
