// Camada de comunicação com o backend (jarvis.py). Para ligar a outro backend/Claude, mude só este arquivo.
let tk = localStorage.getItem('jv_tk') || '';
const pedirSenha = () => new Promise(ok => {
  const o = document.createElement('div');
  o.style.cssText = 'position:fixed;inset:0;background:#000c;display:grid;place-items:center;z-index:99';
  o.innerHTML = '<form style="background:#080d10;border:1px solid #16262a;border-radius:16px;padding:24px;display:flex;flex-direction:column;gap:12px;width:min(300px,86vw);font-family:inherit">'
    + '<b style="color:#3dffb0;letter-spacing:.25em;font-weight:600">J.A.R.V.I.S.</b><span style="color:#5e7c79">Senha da interface</span>'
    + '<input type="password" aria-label="Senha" style="background:#04070a;border:1px solid #16262a;border-radius:10px;padding:10px 14px;color:#d3ece6;font:inherit;outline:none">'
    + '<button style="border:1px solid #3dffb0;color:#3dffb0;background:none;border-radius:10px;padding:10px;font:inherit;cursor:pointer">Entrar</button></form>';
  document.body.append(o);
  const i = o.querySelector('input'); i.focus();
  o.querySelector('form').onsubmit = e => { e.preventDefault(); const v = i.value; o.remove(); ok(v); };
});
let pend = null;   // vários pedidos ao mesmo tempo compartilham UMA caixa de senha
async function tok() {
  if (tk) return tk;
  pend = pend || pedirSenha().then(v => { tk = v; localStorage.setItem('jv_tk', v); pend = null; return v; });
  return pend;
}
export const reset = () => { localStorage.removeItem('jv_tk'); tk = ''; };

const medir = (k, t0) => document.dispatchEvent(new CustomEvent('lat', { detail: { k, s: ((performance.now() - t0) / 1000).toFixed(1) } }));

export async function cmd(texto) {
  const t0 = performance.now();
  const r = await fetch('/comando', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ token: await tok(), texto }) });
  if (r.status === 401) { reset(); throw Error('Senha incorreta.'); }
  const d = await r.json(); medir('resposta', t0);
  return d.resposta;
}
// Áudio da fala (ElevenLabs via backend). Devolve null se não houver chave/limite: aí o app usa a voz do navegador.
export async function tts(texto) {
  if (!tk) return null;   // a fala nunca pede senha
  const t0 = performance.now();
  try {
    const r = await fetch('/voz', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ token: await tok(), texto }) });
    const b = r.ok ? await r.blob() : null; if (b) medir('voz', t0);
    return b;
  } catch { return null; }
}
export async function salvarChave(servico, valor) {
  const r = await fetch('/api/chave', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ token: await tok(), servico, valor }) });
  if (r.status === 401) { reset(); throw Error('Senha incorreta.'); }
  return r.json();
}
export async function get(rota) {
  const r = await fetch('/api/' + rota, { headers: { 'X-Token': await tok() } });
  if (r.status === 401) { reset(); throw Error('Senha incorreta.'); }
  if (!r.ok) throw Error('Erro ' + r.status);
  return r.json();
}
