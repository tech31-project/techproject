import { post } from './bridge.js';

export const $ = (s, root = document) => root.querySelector(s);
export const $$ = (s, root = document) => [...root.querySelectorAll(s)];

// Start of the human HBB coding sequence (NCBI NM_000518.5) and the same stretch with c.20A>T.
export const HBB = 'ATGGTGCATCTGACTCCTGAGGAGAAGTCTGCCGTTACTGCCCTGTGGGGCAAGGTGAAC';
export const SICKLE = HBB.slice(0, 19) + 'T' + HBB.slice(20);

const motion = matchMedia('(prefers-reduced-motion: reduce)');
export const reducedMotion = () => motion.matches;

/** Create an element. Strings become text nodes, so user input is never parsed as HTML. */
export function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k.startsWith('on')) node.addEventListener(k.slice(2), v);
    else if (v !== false && v != null) node.setAttribute(k, v === true ? '' : v);
  }
  node.append(...children.flat().filter((c) => c != null && c !== false));
  return node;
}

const NS = 'http://www.w3.org/2000/svg';
export function svg(tag, attrs = {}, ...children) {
  const node = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) if (v != null) node.setAttribute(k, v);
  node.append(...children);
  return node;
}

export const letters = (sequence) => [...sequence].map((c) => el('b', { class: `b-${c}` }, c));

export async function api(name, body) {
  let response;
  try {
    response = await post(name, body);
  } catch {
    throw new Error('The analysis server is not responding. Reload the page and try again.');
  }
  const data = await response.json().catch(() => ({ error: 'The server sent an unreadable answer.' }));
  if (!response.ok) throw new Error(data.error);
  return data;
}

/** What is wrong with a typed sequence, or '' when it can be sent. The server checks again. */
export function sequenceProblem(text, max, allowU = false) {
  const clean = text.replace(/^\s*>.*$/gm, '').replace(/\s/g, '').toUpperCase();
  if (!clean) return 'Enter a DNA sequence first.';
  const bad = [...new Set(clean.replace(allowU ? /[ATGCU]/g : /[ATGC]/g, ''))];
  if (bad.length) return `Remove ${bad.slice(0, 6).join(', ')}. Only A, T, G and C are allowed.`;
  return clean.length > max ? `That is ${clean.length.toLocaleString()} bases. The limit here is ${max.toLocaleString()}.` : '';
}

/** Run an async action behind a button: busy state while it works, message in `out` if it fails. */
export async function withStatus(button, out, action) {
  button?.setAttribute('aria-busy', 'true');
  if (button) button.disabled = true;
  try {
    await action();
  } catch (error) {
    out.replaceChildren(el('p', { class: 'error', role: 'alert' }, error.message));
  } finally {
    button?.removeAttribute('aria-busy');
    if (button) button.disabled = false;
  }
}

export function download(name, text, type) {
  const url = URL.createObjectURL(new Blob([text], { type }));
  el('a', { href: url, download: name }).click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

// What the visitor has run so far. The copilot and the report read it.
export const state = { sequence: '', reference: '', sample: '', comparison: null, model: null };
