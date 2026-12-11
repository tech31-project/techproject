// One way to reach the Python models: the web server's /api, or the Streamlit app that frames this page.
const framed = new URLSearchParams(location.search).has('streamlitUrl');
const waiting = new Map();
const tell = (type, data) => parent.postMessage({ isStreamlitMessage: true, type: `streamlit:${type}`, ...data }, '*');
// Streamlit keeps only the newest value, so every send lists all unanswered requests.
const send = () => tell('setComponentValue', { dataType: 'json', value: [...waiting].map(([id, r]) => ({ id, name: r.name, body: r.body })) });

if (framed) {
  addEventListener('message', (e) => {
    if (e.source !== parent || e.data?.type !== 'streamlit:render') return;
    for (const [id, a] of Object.entries(e.data.args.answers)) {
      waiting.get(id)?.resolve(new Response(a.body, { status: a.status, headers: { 'X-Copilot': a.source ?? '' } }));
      waiting.delete(id);
    }
  });
  tell('componentReady', { apiVersion: 1 });
}

/** POST to the models. Resolves to a Response, and rejects like fetch when the server cannot be reached. */
export function post(name, body) {
  if (!framed) return fetch(`/api/${name}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  return new Promise((resolve, reject) => {
    const id = crypto.randomUUID();
    waiting.set(id, { name, body, resolve });
    send();
    setTimeout(() => { if (waiting.delete(id)) reject(new TypeError('No answer from Streamlit')); }, 120_000);
  });
}
