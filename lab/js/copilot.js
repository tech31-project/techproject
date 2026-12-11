import { post } from './bridge.js';
import { $, $$, el, state } from './util.js';

const history = [];
let busy = false;

function ideas() {
  const list = ['What is GC content?', 'How does a DFA find a pattern?'];
  if (state.model) list.unshift('Explain my last model run');
  if (state.sequence) list.unshift('Summarise my analysis');
  if (state.comparison) list.unshift('Explain the differences you found');
  else list.push('What can you do?');
  $('#copilot-ideas').replaceChildren(...list.slice(0, 4).map((q) => el('button', { type: 'button', onclick: () => ask(q) }, q)));
}

async function ask(question) {
  if (busy || !question.trim()) return;
  busy = true;
  const log = $('#copilot-log'), send = $('#copilot-form button');
  const answer = el('p', { class: 'wait' }, 'Thinking…');
  log.append(el('p', { class: 'me' }, question), answer);
  log.scrollTop = log.scrollHeight;
  send.disabled = true;
  $('#copilot-ideas').replaceChildren();
  history.push({ role: 'user', content: question });
  let text = '';
  try {
    const response = await post('copilot', { messages: history.slice(-20), context: { sequence: state.sequence, reference: state.reference, sample: state.sample, model: state.model } });
    if (!response.ok) throw new Error((await response.json().catch(() => ({}))).error ?? 'The Copilot could not answer. Try again.');
    $('#copilot-mode').textContent = response.headers.get('X-Copilot') === 'claude'
      ? 'Answered by Claude, using your lab results. It can be wrong, so check the references.'
      : 'Local mode: prepared explanations and your real results. No AI model is connected.';
    const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
    answer.className = '';
    for (let part; !(part = await reader.read()).done;) {
      text += part.value;
      answer.textContent = text;
      log.scrollTop = log.scrollHeight;
    }
    if (!text.trim()) throw new Error('The Copilot sent an empty answer. Try again.');
    history.push({ role: 'assistant', content: text });
  } catch (error) {
    history.pop();
    const reason = error instanceof TypeError ? 'The connection to the server was lost. Check that it is running and ask again.' : error.message;
    if (text.trim()) answer.after(el('p', { class: 'error' }, `This answer is incomplete. ${reason}`));
    else {
      answer.className = 'error';
      answer.textContent = reason;
    }
  } finally {
    busy = false;
    send.disabled = false;
    ideas();
  }
}

export function startCopilot() {
  const panel = $('#copilot'), q = $('#copilot-q');
  const open = () => { if ($('#index').matches(':popover-open')) $('#index').hidePopover(); ideas(); panel.show(); q.focus(); };
  $$('[data-copilot]').forEach((b) => b.addEventListener('click', open));
  $('#copilot-close').addEventListener('click', () => { panel.close(); $('#bar [data-copilot]').focus(); });
  panel.addEventListener('keydown', (e) => { if (e.key === 'Escape') { panel.close(); $('#bar [data-copilot]').focus(); } });
  const submit = () => { if (busy) return; const v = q.value; q.value = ''; ask(v); };
  $('#copilot-form').addEventListener('submit', (e) => { e.preventDefault(); submit(); });
  q.addEventListener('keydown', (e) => { if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); submit(); } });
}
