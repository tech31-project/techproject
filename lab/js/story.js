// Scroll-linked opening: one molecule, one camera, posed by how far each section has scrolled.
import { api, HBB, SICKLE, reducedMotion, $, $$, el, letters } from './util.js';

const VARIANT = 19; // zero-based: coding position 20
const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
const mix = (a, b, t) => a + (b - a) * t;
const smooth = (t) => t * t * (3 - 2 * t);

// One pose per story section. x and y shift the molecule across the view; lock stops the idle spin.
const POSES = [
  { dist: 100, x: 25, y: 0, roll: -0.36, pitch: 0.05, twist: 1, split: 0, letters: 0, lock: 0, focus: 29.5, fade: 1 },
  { dist: 52, x: 12, y: 0, roll: -0.1, pitch: 0.22, twist: 1, split: 0, letters: 0, lock: 0, focus: 27, fade: 1 },
  { dist: 84, x: 20, y: 0, roll: 0, pitch: 0.05, twist: 0.72, split: 8, letters: 0, lock: 1, focus: 27, fade: 1 },
  { dist: 58, x: 13, y: 0, roll: 0.2, pitch: 0.35, twist: 0.8, split: 0, letters: 0, lock: 0.6, focus: 24, fade: 1 },
  { dist: 92, x: 0, y: -9, roll: -Math.PI / 2, pitch: 0, twist: 0, split: 0, letters: 1, lock: 1, focus: 14, fade: 1 },
  { dist: 130, x: 0, y: -44, roll: -Math.PI / 2, pitch: 0, twist: 0, split: 0, letters: 0.6, lock: 1, focus: 20, fade: 0.25 },
  { dist: 92, x: 0, y: -12.5, roll: -Math.PI / 2, pitch: 0.12, twist: 0, split: 0, letters: 1, lock: 1, focus: VARIANT, fade: 1 },
  { dist: 150, x: 26, y: 0, roll: -0.7, pitch: 0.1, twist: 1, split: 0, letters: 0, lock: 0, focus: 29.5, fade: 0.55 },
];

export async function startStory() {
  const sections = $$('#story > section');
  const host = $('#stage');

  // ---- HTML parts that also work without WebGL
  const tape = $('#story-tape');
  const chunk = HBB.slice(0, 24);
  tape.append(...letters(chunk));
  let run = null;
  api('model', { kind: 'dfa', sequence: chunk, pattern: 'CTG' }).then((r) => {
    run = r;
    $('#story-states').append(...r.nodes.map((n) => el('li', { class: n.accept ? 'accept' : '' }, n.label)));
  }).catch(() => { $('#story-read').textContent = 'The analysis server is not responding.'; });
  const legend = $$('#story-bases li');
  const codon = $('#story-codon');

  const position = () => {
    const mid = innerHeight / 2;
    let i = 0, local = 0;
    sections.forEach((s, k) => {
      const r = s.getBoundingClientRect();
      if (r.top <= mid) { i = k; local = clamp((mid - r.top) / r.height); }
    });
    return { i, local };
  };

  let lastStep = -2;
  function updateHtml({ i, local }) {
    const active = i === 3 ? Math.min(3, Math.floor(clamp((local - 0.12) / 0.72) * 4)) : -1;
    legend.forEach((li, k) => li.classList.toggle('on', k === active));
    if (run) {
      const step = i < 5 ? 0 : i > 5 ? run.steps.length - 1 : Math.round(clamp((local - 0.15) / 0.65) * (run.steps.length - 1));
      if (step !== lastStep) {
        lastStep = step;
        const s = run.steps[step];
        $$('#story-states li').forEach((li, k) => li.classList.toggle('on', s.nodes.includes(run.nodes[k].id)));
        [...tape.children].forEach((b, k) => {
          b.classList.toggle('read', k <= s.pos);
          b.classList.toggle('now', k === s.pos);
          b.classList.toggle('hit', run.marks.some(([a, z]) => k >= a && k < z && s.pos >= z - 1));
        });
        $('#story-read').textContent = s.text;
      }
    }
    codon.classList.toggle('changed', i > 6 || (i === 6 && local > 0.5));
    return active;
  }

  let helix;
  try {
    helix = await import('./helix.js');
    await document.fonts.load('600 96px "Atkinson Next"');
    if (new URLSearchParams(location.search).has('nowebgl')) throw new Error('WebGL disabled by URL');
    var stage = helix.createStage(host, { particles: true });
  } catch (error) {
    console.info('3D scene unavailable, using the drawn helix instead.', error.message);
    host.append(drawnHelix());
    host.classList.add('drawn');
    const tick = () => updateHtml(position());
    addEventListener('scroll', tick, { passive: true });
    tick();
    return;
  }

  const mol = stage.build(HBB, { detail: 10, backbone: true, letters: true, variant: { k: VARIANT, base: SICKLE[VARIANT] } });
  const drag = helix.dragRotate($('#story'), (e) => e.target.closest('a, button, h1, h2, p, li'));
  const cur = { ...POSES[0], swap: 0 };
  const weights = { A: 1, T: 1, G: 1, C: 1, bb: 1 };
  let spin = 0.6, posed = '', painted = '', pointer = 0;
  addEventListener('pointermove', (e) => { pointer = e.clientX / innerWidth - 0.5; }, { passive: true });

  stage.frame = (dt, time) => {
    const p = position();
    const active = updateHtml(p);
    const still = reducedMotion();
    // Hold each pose for the first half of its section, then travel to the next.
    const t = still ? 0 : smooth(clamp((p.local - 0.55) / 0.45));
    const a = POSES[p.i], b = POSES[Math.min(p.i + 1, POSES.length - 1)];
    const k = still ? 1 : 1 - Math.exp(-dt * 5);
    for (const key in a) cur[key] = mix(cur[key], mix(a[key], b[key], t), k);
    const swap = p.i > 6 || (p.i === 6 && p.local > 0.5) ? 1 : 0;
    cur.swap = mix(cur.swap, swap, k);

    drag.tick();
    if (!still) spin += dt * 0.22 * (1 - clamp(cur.lock));
    const home = Math.round((spin - Math.PI) / (2 * Math.PI)) * 2 * Math.PI + Math.PI;
    if (cur.lock > 0.98) { spin = home; drag.yaw = mix(drag.yaw, 0, drag.dragging ? 0 : k * 0.3); }
    stage.spin.rotation.y = mix(spin, home, clamp(cur.lock)) + drag.yaw + (still ? 0 : pointer * 0.12 * (1 - clamp(cur.lock)));

    const tall = innerWidth / innerHeight < 0.9;
    const fit = tall ? 1.35 : 1;
    const flat = Math.max(0, (-cur.roll - 0.7) / 0.87); // 1 when the molecule lies along the page
    stage.roll.rotation.set(cur.pitch + drag.pitch, 0, cur.roll);
    stage.spin.position.set(0, -mol.height(cur.focus), 0);
    stage.roll.position.set(tall ? cur.x * 0.12 : cur.x * Math.min(1, stage.camera.aspect / 1.6), cur.y + (tall ? 13 - 20 * flat : 0), 0);
    stage.camera.position.z = cur.dist * fit;
    stage.scene.fog.near = cur.dist * fit - 8;
    stage.scene.fog.far = cur.dist * fit + 85;
    if (stage.points && !still) { stage.points.rotation.y = time * 0.01; stage.points.position.y = Math.sin(time * 0.1) * 4; }

    const pose = { twist: cur.twist * helix.TWIST, split: cur.split, letters: cur.letters * clamp(cur.lock), swap: cur.swap };
    const poseKey = Object.values(pose).map((v) => v.toFixed(4)).join();
    if (poseKey !== posed) { posed = poseKey; mol.pose(pose); }

    'ATGC'.split('').forEach((l, j) => { weights[l] = mix(weights[l], active < 0 || active === j ? 1 : 0.08, k); });
    weights.bb = mix(weights.bb, active < 0 ? 1 : 0.25, k);
    const glow = p.i === 6 ? cur.swap : cur.swap * 0.6;
    const paintKey = Object.values(weights).map((v) => v.toFixed(2)).join();
    if (paintKey !== painted) { painted = paintKey; mol.paint(weights); }
    mol.mark(new Map([[VARIANT, glow]]), still ? null : time);

    const end = $('#story').getBoundingClientRect().bottom / innerHeight;
    host.style.opacity = (cur.fade * clamp((end - 0.15) / 0.6)).toFixed(3);
  };
  mol.pose({ twist: helix.TWIST });
  mol.paint(weights);
  new IntersectionObserver(([e]) => stage.setVisible(e.isIntersecting)).observe($('#story'));
  stage.wake();
  host.classList.add('ready');
}

/** Flat drawing for devices without WebGL. */
function drawnHelix() {
  let rungs = '', a = '', b = '';
  for (let i = 0; i <= 60; i++) {
    const y = 10 + i * 13, t = i * 0.3, x1 = 150 + 95 * Math.sin(t), x2 = 150 + 95 * Math.sin(t + 2.4);
    a += `${i ? 'L' : 'M'}${x1.toFixed(1)} ${y}`;
    b += `${i ? 'L' : 'M'}${x2.toFixed(1)} ${y}`;
    rungs += `<path d="M${x1.toFixed(1)} ${y}L${x2.toFixed(1)} ${y}" class="b-${HBB[i % HBB.length]}"/>`;
  }
  const t = document.createElement('template');
  t.innerHTML = `<svg viewBox="0 0 300 800" role="img" aria-label="Drawing of a DNA double helix"><g class="rungs">${rungs}</g><path d="${a}" class="s1"/><path d="${b}" class="s2"/></svg>`;
  return t.content;
}
