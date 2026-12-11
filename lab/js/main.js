import { $, $$, api, download, reducedMotion, state, withStatus } from './util.js';
import { startStory } from './story.js';
import { startLearn } from './learn.js';
import { startLab } from './lab.js';
import { startModels, openModel } from './models.js';
import { startCopilot } from './copilot.js';

// ---- navigation
const links = $$('#nav a, #index a');
const progress = $('#progress');
const sections = $$('main > section');
let shown = null;
const onScroll = (e) => {
  // Read everything before writing: a write between reads makes the browser lay the page out again.
  const p = scrollY / Math.max(1, document.documentElement.scrollHeight - innerHeight);
  const solid = $('#story').getBoundingClientRect().bottom < 60;
  let here = '';
  for (const s of sections) if (s.getBoundingClientRect().top < innerHeight * 0.4) here = s.id;
  progress.style.scale = `${p} 1`;
  $('#bar').classList.toggle('solidbar', solid);
  if (here === shown && e?.type !== 'resize') return;
  shown = here;
  for (const a of links) a.hash === '#' + here ? a.setAttribute('aria-current', 'true') : a.removeAttribute('aria-current');
  // Name the section on the button whenever the bar itself cannot show it.
  const inBar = $(`#nav a[href="#${here}"]`);
  $('#index-open').textContent = inBar?.offsetParent || !here ? 'Index' : inBar?.textContent ?? 'References';
};
addEventListener('scroll', onScroll, { passive: true });
addEventListener('resize', onScroll);
onScroll();

/** Far jumps cross-fade, so the page does not race through the whole 3D story. False when a plain scroll will do. */
function jump(target, hash) {
  if (!target || !document.startViewTransition || reducedMotion() || Math.abs(target.getBoundingClientRect().top) < innerHeight * 2) return false;
  const root = document.documentElement;
  // The browser may scroll to a new hash a frame late, so smooth scrolling stays off until the fade ends.
  root.style.scrollBehavior = 'auto';
  document.startViewTransition(() => {
    if (hash) location.hash = hash;
    target.scrollIntoView();
  }).finished.finally(() => { root.style.scrollBehavior = ''; });
  return true;
}

document.addEventListener('click', (e) => {
  const a = e.target.closest('a[href^="#"]');
  if (!a || e.ctrlKey || e.metaKey || e.shiftKey) return;
  if (a.closest('#index')) $('#index').hidePopover();
  const id = a.hash.slice(1);
  if (openModel(id)) {
    e.preventDefault();
    history.pushState(null, '', a.hash);
    const models = $('#models');
    if (!jump(models)) models.scrollIntoView({ behavior: reducedMotion() ? 'auto' : 'smooth' });
  } else if (jump(document.getElementById(id), a.hash)) {
    e.preventDefault();
  }
});

$('#report').addEventListener('click', (e) => {
  const note = document.createElement('div');
  e.target.parentElement.querySelector('div')?.remove();
  e.target.after(note);
  withStatus(e.target, note, async () => {
    const { markdown } = await api('report', { sequence: state.sequence, reference: state.reference, sample: state.sample });
    download('dna-intelligence-report.md', markdown, 'text/markdown');
  });
});

// Every drag has a button that does the same: the viewers already listen for arrow keys.
for (const b of $$('[data-turn]')) b.addEventListener('click', () => $('#' + b.dataset.turn).dispatchEvent(new KeyboardEvent('keydown', { key: b.dataset.key })));

startLab();
startModels();
startLearn();
startCopilot();
startStory();
if (openModel(location.hash.slice(1))) $('#models').scrollIntoView();
