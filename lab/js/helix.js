// A DNA double helix built from atomic base geometry. Units are ångströms.
import * as THREE from '../vendor/three.js';

export const COMPLEMENT = { A: 'T', T: 'A', G: 'C', C: 'G' };
export const BASE_HEX = { A: '#D9643A', T: '#3B82C4', G: '#C49A52', C: '#16866A' };
// Letters are text, so they use darker versions that stay readable on the light ground.
const LETTER_HEX = { A: '#a8431a', T: '#2465a3', G: '#7a5814', C: '#0f6b54' };
const STRAND_HEX = '#16866A', MARK_HEX = '#C49A52', GROUND = '#F8FAF9';
const RISE = 3.38;
export const TWIST = (2 * Math.PI) / 10.5;

// Planar atom coordinates (x, y) from the standard base reference frame, Olson et al. 2001.
const ATOMS = {
  A: { C1: [-2.479, 5.346], N9: [-1.291, 4.498], C8: [0.024, 4.897], N7: [0.877, 3.902], C5: [0.071, 2.771], C6: [0.369, 1.398], N6: [1.611, 0.909], N1: [-0.668, 0.532], C2: [-1.912, 1.023], N3: [-2.32, 2.29], C4: [-1.267, 3.124] },
  T: { C1: [-2.481, 5.354], N1: [-1.284, 4.5], C2: [-1.462, 3.135], O2: [-2.562, 2.608], N3: [-0.298, 2.407], C4: [0.994, 2.897], O4: [1.944, 2.119], C5: [1.106, 4.338], C7: [2.466, 4.961], C6: [-0.024, 5.057] },
  G: { C1: [-2.477, 5.399], N9: [-1.289, 4.551], C8: [0.023, 4.962], N7: [0.87, 3.969], C5: [0.071, 2.833], C6: [0.424, 1.46], O6: [1.554, 0.955], N1: [-0.7, 0.641], C2: [-1.999, 1.087], N2: [-2.949, 0.139], N3: [-2.342, 2.364], C4: [-1.265, 3.177] },
  C: { C1: [-2.477, 5.402], N1: [-1.285, 4.542], C2: [-1.472, 3.158], O2: [-2.628, 2.709], N3: [-0.391, 2.344], C4: [0.837, 2.868], N4: [1.875, 2.027], C5: [1.056, 4.275], C6: [-0.023, 5.068] },
};
const HBONDS = { A: [['N6', 'O4'], ['N1', 'N3']], G: [['O6', 'N4'], ['N1', 'N3'], ['N2', 'O2']] };
// Sugar–phosphate line: offset towards one side so the major and minor grooves differ, as in B-DNA.
const BACKBONE = { x: 8.83, z: -3.2 };

const UP = new THREE.Vector3(0, 1, 0);
const tmp = { m: new THREE.Matrix4(), q: new THREE.Quaternion(), v: new THREE.Vector3(), s: new THREE.Vector3() };

/** List every ball and stick of one base pair in its flat, untwisted position. */
function pairParts(k, base, strandHex, options) {
  const balls = [], sticks = [];
  for (const strand of [1, -1]) {
    const letter = strand === 1 ? base : COMPLEMENT[base];
    // The frame's y axis runs along the pair and its x axis points into the major groove.
    const at = ([x, y]) => [strand * y, x];
    const atoms = Object.entries(ATOMS[letter]).map(([name, p]) => ({ name, p: at(p) }));
    for (const a of atoms) balls.push({ k, strand, letter, p: a.p, r: 0.62, el: a.name[0] });
    atoms.forEach((a, i) => atoms.slice(i + 1).forEach((b) => {
      if (Math.hypot(a.p[0] - b.p[0], a.p[1] - b.p[1]) < 1.75) sticks.push({ k, strand, letter, a: a.p, b: b.p, r: 0.42 });
    }));
    if (options.backbone) {
      const outer = [strand * BACKBONE.x, BACKBONE.z];
      sticks.push({ k, strand, letter: 'bb', a: at(ATOMS[letter].C1), b: outer, r: 0.5 });
      balls.push({ k, strand, letter: 'bb', p: outer, r: 1.55 });
    }
  }
  if (options.hbonds) {
    const purine = base === 'A' || base === 'G' ? base : COMPLEMENT[base];
    const sign = base === purine ? 1 : -1;
    for (const [n1, n2] of HBONDS[purine]) {
      const p = ATOMS[purine][n1], q = ATOMS[COMPLEMENT[purine]][n2];
      for (let i = 1; i < 6; i++) {
        const t = i / 6;
        balls.push({ k, strand: 0, letter: 'hb', p: [sign * (p[1] * (1 - t) - q[1] * t), p[0] * (1 - t) + q[0] * t], r: 0.16 });
      }
    }
  }
  return { balls, sticks };
}

function letterTexture(letter) {
  const c = document.createElement('canvas');
  c.width = c.height = 128;
  const g = c.getContext('2d');
  g.font = '600 96px "Atkinson Next", sans-serif';
  g.textAlign = 'center';
  g.textBaseline = 'middle';
  g.fillStyle = LETTER_HEX[letter];
  g.fillText(letter, 64, 70);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

/** Adjust a material's lit colour just before it is written out. */
function finish(material, glsl) {
  material.onBeforeCompile = (shader) => { shader.fragmentShader = shader.fragmentShader.replace('#include <opaque_fragment>', glsl + '\n#include <opaque_fragment>'); };
  return material;
}

/** Champagne outline around one base pair: a fine line inside a soft, wider one. */
function buildRing() {
  const points = Array.from({ length: 48 }, (_, i) => {
    const a = (i / 48) * 2 * Math.PI, c = Math.cos(a), s = Math.sin(a);
    return new THREE.Vector3(11.4 * Math.sign(c) * Math.sqrt(Math.abs(c)), 2 * Math.sign(s) * Math.sqrt(Math.abs(s)), 0);
  });
  const curve = new THREE.CatmullRomCurve3(points, true), ring = new THREE.Group();
  for (const [radius, strength] of [[0.2, 1], [0.62, 0.22]]) {
    const line = new THREE.Mesh(new THREE.TubeGeometry(curve, 96, radius, 8, true), new THREE.MeshBasicMaterial({ color: MARK_HEX, transparent: true, depthWrite: false, toneMapped: false, fog: false }));
    line.userData.strength = strength;
    line.frustumCulled = false;
    ring.add(line);
  }
  return ring;
}

/** Molecule geometry. `variant` optionally holds a second base for one pair so it can be swapped smoothly. */
function buildMolecule(scene, sequence, options) {
  const n = sequence.length;
  const balls = [], sticks = [];
  const add = (k, base, alt) => {
    const part = pairParts(k, base, null, options);
    for (const list of [part.balls, part.sticks]) for (const o of list) o.alt = alt;
    balls.push(...part.balls);
    sticks.push(...part.sticks);
  };
  [...sequence].forEach((base, k) => add(k, base, options.variant?.k === k ? -1 : 0));
  if (options.variant) add(options.variant.k, options.variant.base, 1);

  // A faint white edge keeps the bases crisp on a light ground.
  const material = finish(new THREE.MeshStandardMaterial({ roughness: 0.38 }),
    'outgoingLight = mix(outgoingLight, vec3(1.0), 0.4 * pow(1.0 - saturate(dot(normalize(vViewPosition), normal)), 3.0));');
  // Satin strands, lighter and more see-through behind the helix axis, which sits at world z = 0.
  const strandMaterial = (color) => finish(new THREE.MeshStandardMaterial({ color, roughness: 0.3, transparent: true, side: THREE.DoubleSide, forceSinglePass: true }),
    'float rear = smoothstep(-2.0, 12.0, vViewPosition.z - cameraPosition.z); outgoingLight = mix(outgoingLight, vec3(1.0), 0.28 * rear); diffuseColor.a *= 1.0 - 0.35 * rear;');
  const knotMaterial = strandMaterial('#ffffff');
  const mesh = (geometry, items, material) => {
    const im = new THREE.InstancedMesh(geometry, material, items.length);
    im.frustumCulled = false;
    im.userData.items = items;
    im.setColorAt(0, new THREE.Color());
    scene.add(im);
    return im;
  };
  const detail = options.detail;
  const ball = new THREE.SphereGeometry(1, detail, Math.round(detail * 0.7)), stick = new THREE.CylinderGeometry(1, 1, 1, Math.max(6, detail - 6), 1, true);
  const knot = new THREE.SphereGeometry(1, 16, 11); // the big strand beads show their outline, so they stay round
  const strand = (item) => item.letter === 'bb', base = (item) => item.letter !== 'bb';
  const meshes = [[ball, balls, base, material], [stick, sticks, base, material], [knot, balls, strand, knotMaterial], [stick, sticks, strand, knotMaterial]]
    .filter(([, items, pick]) => items.some(pick)).map(([geometry, items, pick, look]) => mesh(geometry, items.filter(pick), look));

  const height = (k) => (k - (n - 1) / 2) * RISE;
  for (const b of balls) {
    b.base = new THREE.Matrix4().compose(tmp.v.set(b.p[0], height(b.k), b.p[1]), tmp.q.identity(), tmp.s.setScalar(b.r)).elements.slice();
  }
  for (const s of sticks) {
    const a = new THREE.Vector3(s.a[0], height(s.k), s.a[1]), d = new THREE.Vector3(s.b[0], height(s.k), s.b[1]);
    const length = a.distanceTo(d);
    tmp.q.setFromUnitVectors(UP, tmp.v.copy(d).sub(a).normalize());
    s.base = new THREE.Matrix4().compose(a.add(d).multiplyScalar(0.5), tmp.q, tmp.s.set(s.r, length, s.r)).elements.slice();
  }

  // Backbones are tubes whose vertices are recomputed as the helix winds and unwinds.
  const RING = 10, SEG = Math.max(8, (n - 1) * 7);
  const tubes = options.backbone && n > 1 ? [1, -1].map((strand) => {
    const count = (SEG + 1) * (RING + 1);
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(count * 3), 3));
    g.setAttribute('normal', new THREE.BufferAttribute(new Float32Array(count * 3), 3));
    const index = [];
    for (let i = 0; i < SEG; i++) for (let j = 0; j < RING; j++) {
      const a = i * (RING + 1) + j, b = a + RING + 1;
      index.push(a, a + 1, b, b, a + 1, b + 1);
    }
    g.setIndex(index);
    const m = new THREE.Mesh(g, strandMaterial(STRAND_HEX));
    m.frustumCulled = false;
    m.userData = { strand, color: new THREE.Color(STRAND_HEX) };
    scene.add(m);
    return m;
  }) : [];

  const letterMaterials = {}, letters = [];
  if (options.letters) {
    for (const l of 'ATGC') letterMaterials[l] = new THREE.SpriteMaterial({ map: letterTexture(l), transparent: true, opacity: 0, depthWrite: false, fog: false, toneMapped: false });
    const addLetter = (k, base, alt) => {
      for (const strand of [1, -1]) {
        const sprite = new THREE.Sprite(letterMaterials[strand === 1 ? base : COMPLEMENT[base]]);
        sprite.userData = { k, strand, alt };
        scene.add(sprite);
        letters.push(sprite);
      }
    };
    [...sequence].forEach((base, k) => addLetter(k, base, options.variant?.k === k ? -1 : 0));
    if (options.variant) addLetter(options.variant.k, options.variant.base, 1);
  }

  let turn = 0;
  const rings = new Map();
  const scaleFor = (alt, swap) => (alt === 0 ? 1 : alt === 1 ? swap : 1 - swap);

  function pose({ twist, split = 0, letters: opacity = 0, swap = 0 }) {
    turn = twist;
    const c = [], s = [];
    for (let k = 0; k < n; k++) { c.push(Math.cos(k * twist)); s.push(Math.sin(k * twist)); }
    for (const im of meshes) {
      const out = im.instanceMatrix.array;
      im.userData.items.forEach((item, i) => {
        const b = item.base, o = i * 16, ck = c[item.k], sk = s[item.k], z = scaleFor(item.alt, swap);
        for (let col = 0; col < 4; col++) {
          const f = col < 3 ? z : 1, x = b[col * 4] * f, w = b[col * 4 + 2] * f;
          out[o + col * 4] = x * ck + w * sk;
          out[o + col * 4 + 1] = b[col * 4 + 1] * f;
          out[o + col * 4 + 2] = -x * sk + w * ck;
          out[o + col * 4 + 3] = b[col * 4 + 3];
        }
        out[o + 12] += item.strand * split;
      });
      im.instanceMatrix.needsUpdate = true;
    }
    for (const tube of tubes) {
      const { strand } = tube.userData, p = tube.geometry.attributes.position.array, nn = tube.geometry.attributes.normal.array;
      let o = 0;
      for (let i = 0; i <= SEG; i++) {
        const k = (i / SEG) * (n - 1), ck = Math.cos(k * twist), sk = Math.sin(k * twist);
        const X = strand * BACKBONE.x * ck + BACKBONE.z * sk, Z = -strand * BACKBONE.x * sk + BACKBONE.z * ck;
        const R = Math.hypot(X, Z), nx = X / R, nz = Z / R;
        let tx = twist * Z, ty = RISE, tz = -twist * X;
        const L = Math.hypot(tx, ty, tz); tx /= L; ty /= L; tz /= L;
        const bx = ty * nz, by = tz * nx - tx * nz, bz = -ty * nx;
        for (let j = 0; j <= RING; j++, o += 3) {
          const a = (j / RING) * 2 * Math.PI, ca = Math.cos(a), sa = Math.sin(a);
          const ux = nx * ca + bx * sa, uy = by * sa, uz = nz * ca + bz * sa;
          p[o] = X + ux * 1.15 + strand * split; p[o + 1] = height(k) + uy * 1.15; p[o + 2] = Z + uz * 1.15;
          nn[o] = ux; nn[o + 1] = uy; nn[o + 2] = uz;
        }
      }
      tube.geometry.attributes.position.needsUpdate = tube.geometry.attributes.normal.needsUpdate = true;
    }
    for (const l in letterMaterials) letterMaterials[l].opacity = opacity;
    for (const sprite of letters) {
      const { k, strand, alt } = sprite.userData, reach = strand * 13.2;
      sprite.visible = opacity > 0.01;
      sprite.position.set(reach * c[k] + strand * split, height(k), -reach * s[k]);
      sprite.scale.setScalar(Math.max(0.001, 4.2 * scaleFor(alt, swap)));
    }
  }

  /** Ring the mutated pairs. amounts: Map of pair index to 0..1. Pass time to pulse. */
  function mark(amounts, time = null) {
    for (const k of amounts.keys()) if (!rings.has(k)) { rings.set(k, buildRing()); scene.add(rings.get(k)); }
    const pulse = time === null ? 1 : 0.78 + 0.22 * Math.sin(time * 2.4);
    for (const [k, ring] of rings) {
      const amount = amounts.get(k) ?? 0;
      ring.visible = amount > 0.01;
      ring.position.y = height(k);
      ring.rotation.y = k * turn;
      for (const line of ring.children) line.material.opacity = amount * pulse * line.userData.strength;
    }
  }

  /** weights: how strongly each base and the backbone ('bb') show. */
  const DIM = new THREE.Color('#dfe7e3'), col = new THREE.Color(), tint = new THREE.Color();
  const ELEMENT = { N: ['#ffffff', 0.2], O: ['#000000', 0.15] };
  function paint(weights) {
    for (const im of meshes) {
      im.userData.items.forEach((item, i) => {
        if (item.letter === 'hb') col.set('#5c6b66');
        else if (item.letter === 'bb') col.set(STRAND_HEX);
        else if (options.elements && item.el) col.set({ C: BASE_HEX[item.letter], N: '#6a4fc4', O: '#9c1f2a' }[item.el]);
        else {
          col.set(BASE_HEX[item.letter]);
          if (ELEMENT[item.el]) col.lerp(tint.set(ELEMENT[item.el][0]), ELEMENT[item.el][1]);
        }
        const w = typeof weights === 'function' ? weights(item) : weights[item.letter] ?? 1;
        if (w < 1) col.lerp(DIM, 1 - w);
        im.setColorAt(i, col);
      });
      im.instanceColor.needsUpdate = true;
    }
    const w = typeof weights === 'function' ? 1 : weights.bb ?? 1;
    for (const t of tubes) t.material.color.copy(DIM).lerp(t.userData.color, w);
  }

  function dispose() {
    for (const o of [...meshes, ...tubes, ...letters]) { scene.remove(o); o.geometry?.dispose(); }
    for (const t of tubes) t.material.dispose();
    knotMaterial.dispose();
    for (const ring of rings.values()) { scene.remove(ring); for (const line of ring.children) { line.geometry.dispose(); line.material.dispose(); } }
    for (const l in letterMaterials) { letterMaterials[l].map.dispose(); letterMaterials[l].dispose(); }
    material.dispose();
    meshes.forEach((m) => m.dispose());
  }
  return { pose, paint, mark, dispose, height };
}

function dust(scene) {
  const c = document.createElement('canvas');
  c.width = c.height = 64;
  const g = c.getContext('2d'), grad = g.createRadialGradient(32, 32, 0, 32, 32, 32);
  grad.addColorStop(0, 'rgba(255,255,255,1)');
  grad.addColorStop(0.35, 'rgba(255,255,255,.35)');
  grad.addColorStop(1, 'rgba(255,255,255,0)');
  g.fillStyle = grad;
  g.fillRect(0, 0, 64, 64);
  const count = 220, pos = new Float32Array(count * 3), col = new Float32Array(count * 3);
  const a = new THREE.Color('#16866A'), b = new THREE.Color('#9fb8ae');
  for (let i = 0; i < count; i++) {
    pos.set([(Math.random() - 0.5) * 220, (Math.random() - 0.5) * 130, -70 + Math.random() * 120], i * 3);
    (i % 4 ? a : b).toArray(col, i * 3);
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  geo.setAttribute('color', new THREE.BufferAttribute(col, 3));
  const points = new THREE.Points(geo, new THREE.PointsMaterial({ size: 1.5, map: new THREE.CanvasTexture(c), vertexColors: true, transparent: true, opacity: 0.22, depthWrite: false }));
  scene.add(points);
  return points;
}

/** Drag to rotate with inertia; arrow keys when focused. Vertical touch drags still scroll the page. */
export function dragRotate(el, skip = () => false) {
  const s = { yaw: 0, pitch: 0, vy: 0, vp: 0, dragging: false };
  el.style.touchAction = 'pan-y';
  el.addEventListener('pointerdown', (e) => {
    if (e.button || skip(e)) return;
    s.dragging = true;
    let x = e.clientX, y = e.clientY;
    const move = (ev) => {
      s.vy = (ev.clientX - x) * 0.006; s.vp = (ev.clientY - y) * 0.004;
      x = ev.clientX; y = ev.clientY;
      s.yaw += s.vy; s.pitch = THREE.MathUtils.clamp(s.pitch + s.vp, -0.9, 0.9);
    };
    const end = () => {
      s.dragging = false;
      removeEventListener('pointermove', move); removeEventListener('pointerup', end); removeEventListener('pointercancel', end);
    };
    addEventListener('pointermove', move); addEventListener('pointerup', end); addEventListener('pointercancel', end);
  });
  el.addEventListener('keydown', (e) => {
    const d = { ArrowLeft: [-0.2, 0], ArrowRight: [0.2, 0], ArrowUp: [0, -0.15], ArrowDown: [0, 0.15] }[e.key];
    if (!d || e.target !== el) return;
    e.preventDefault();
    s.yaw += d[0]; s.pitch = THREE.MathUtils.clamp(s.pitch + d[1], -0.9, 0.9);
  });
  s.tick = () => { if (!s.dragging) { s.yaw += s.vy; s.vy *= 0.94; s.vp = 0; } };
  return s;
}

/** Renderer, lights and loop for one host element. Throws when WebGL is unavailable. */
export function createStage(host, { fov = 35, particles = false } = {}) {
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: 'high-performance' });
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.05;
  host.append(renderer.domElement);
  renderer.domElement.setAttribute('aria-hidden', 'true');

  const scene = new THREE.Scene();
  scene.fog = new THREE.Fog(GROUND, 60, 170);
  scene.fog.color.multiplyScalar(4); // ACES compresses white to grey; overdriving brings it back to the page colour
  const pmrem = new THREE.PMREMGenerator(renderer);
  scene.environment = pmrem.fromScene(new THREE.RoomEnvironment(), 0.04).texture;
  scene.environmentIntensity = 0.5;
  const key = new THREE.DirectionalLight('#fff0dc', 2.2);
  key.position.set(40, 60, 60);
  const fill = new THREE.DirectionalLight('#dce9ff', 0.9);
  fill.position.set(-60, -10, 50);
  const rim = new THREE.DirectionalLight('#ffffff', 0.8);
  rim.position.set(-20, 40, -60);
  scene.add(key, fill, rim);

  const camera = new THREE.PerspectiveCamera(fov, 1, 1, 500);
  const roll = new THREE.Group(), spin = new THREE.Group();
  roll.add(spin);
  scene.add(roll);
  const points = particles ? dust(scene) : null;

  let ratio = Math.min(devicePixelRatio, 1.5), slow = 0;
  const size = () => {
    const w = host.clientWidth || 1, h = host.clientHeight || 1;
    renderer.setPixelRatio(ratio);
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
  };
  new ResizeObserver(size).observe(host);
  size();

  const stage = { scene, camera, roll, spin, points, visible: true, frame: null };
  let last = 0, running = false;
  const loop = (t) => {
    if (!stage.visible) { running = false; return; }
    requestAnimationFrame(loop);
    if (t - last < 8) return; // 60-120 frames a second is plenty, even on a 144 Hz screen
    const dt = Math.min(0.05, (t - last) / 1000);
    last = t;
    // Mostly slow frames for about a second: draw fewer pixels instead of stuttering.
    slow = Math.max(0, slow + (dt > 0.024 ? 1 : -1));
    if (slow > 40 && ratio > 0.75) { ratio = Math.max(0.75, ratio - 0.25); slow = 0; size(); }
    stage.frame?.(dt, t / 1000);
    renderer.render(scene, camera);
  };
  stage.wake = () => { if (!running && stage.visible) { running = true; last = performance.now(); requestAnimationFrame(loop); } };
  stage.setVisible = (v) => { stage.visible = v; stage.wake(); };
  stage.build = (sequence, options) => buildMolecule(spin, sequence, { detail: innerWidth < 700 ? 10 : 16, ...options });
  return stage;
}

/** Stage that only renders while its host is on screen. */
export function viewer(host, options) {
  const stage = createStage(host, options);
  new IntersectionObserver(([e]) => stage.setVisible(e.isIntersecting)).observe(host);
  return stage;
}
