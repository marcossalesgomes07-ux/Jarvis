import { sphere } from './sphere.js';
import { cmd, get, reset, tts, salvarChave } from './api.js';

const $ = s => document.querySelector(s);
const h = (t, c, x) => { const e = document.createElement(t); if (c) e.className = c; if (x != null) e.innerHTML = x; return e; };
const P = { inicio: 'M4 11l8-7 8 7v9h-5v-6H9v6H4z', conversa: 'M4 5h16v11H9l-5 4z', memoria: 'M12 10a2 2 0 1 0 0 4a2 2 0 1 0 0-4M5 5a1.5 1.5 0 1 0 0 3a1.5 1.5 0 1 0 0-3M19 7a1.5 1.5 0 1 0 0 3a1.5 1.5 0 1 0 0-3M16 17a1.5 1.5 0 1 0 0 3a1.5 1.5 0 1 0 0-3M6.3 7l4 3.7M13.8 11l4-2M12.7 13.8l2.4 4', tarefas: 'M5 12l4 4 10-10', rotinas: 'M20 11a8 8 0 0 0-14-4L4 9M4 4v5h5M4 13a8 8 0 0 0 14 4l2-2M20 20v-5h-5', pc: 'M3 5h18v11H3zM8 20h8M12 16v4', jarvis: 'M12 3a9 9 0 1 0 0 18a9 9 0 1 0 0-18M3 12h18M12 3c4 4 4 14 0 18M12 3c-4 4-4 14 0 18', config: 'M12 9a3 3 0 1 0 0 6a3 3 0 1 0 0-6M12 2v3M12 19v3M2 12h3M19 12h3M5 5l2 2M17 17l2 2M19 5l-2 2M7 17l-2 2', dia: 'M12 8a4 4 0 1 0 0 8a4 4 0 1 0 0-8M12 2v3M12 19v3M2 12h3M19 12h3M5 5l2 2M17 17l2 2M19 5l-2 2M7 17l-2 2', clima: 'M7 18a4 4 0 0 1-.5-8A5.5 5.5 0 0 1 17 8.5 3.8 3.8 0 0 1 17 18z', noticias: 'M5 4h11v16H5zM16 8h3v10a2 2 0 0 1-2 2M8 8h5M8 12h5M8 16h3', musica: 'M9 18V6l10-2v12M9 18a3 3 0 1 1-6 0a3 3 0 0 1 6 0M19 16a3 3 0 1 1-6 0a3 3 0 0 1 6 0', mic: 'M12 3a3 3 0 0 0-3 3v6a3 3 0 0 0 6 0V6a3 3 0 0 0-3-3zM5 11a7 7 0 0 0 14 0M12 18v3', prev: 'M6 5v14M20 5L9 12l11 7z', next: 'M18 5v14M4 5l11 7L4 19z', play: 'M7 4l13 8-13 8z' };
const ic = n => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="${P[n]}"/></svg>`;
const ls = (k, d) => { try { return JSON.parse(localStorage.getItem(k)) ?? d; } catch { return d; } };

// ---------- Estado global ----------
const L = {};
document.addEventListener('lat', e => { L[e.detail.k] = e.detail.s; $('#lat').textContent = Object.entries(L).map(([k, v]) => `${k} ${v}s`).join(' · '); });
const body = document.body, cv = h('canvas', 'sph'), S = sphere(cv);
let always = false, logs = [], timers = [], sy, disc = ls('jv_disc', false), pt;
let voz = ls('jv_voz', true), falando = false;
const rest = () => always ? 'listen' : 'idle';
let aud = null, semEleven = 0;
const iniciaFala = () => { falando = true; if (window.Android) Android.pausar(true); try { rec && always && rec.abort(); } catch { } };   // não ouve a própria voz
const fimFala = () => { falando = false; if (window.Android) Android.pausar(false); else if (always && SR) ouvir(); };
function pararFala() { if (aud) { aud.onended = aud.onerror = null; aud.pause(); aud = null; } if ('speechSynthesis' in window) speechSynthesis.cancel(); }
async function falar(t) {
  if (!voz) return;
  const txt = t.replace(/\n+/g, '. ').slice(0, 220);
  pararFala();
  if (Date.now() > semEleven) {                       // 1º tenta a voz da ElevenLabs (via backend)
    const b = await tts(txt);
    if (b) {
      aud = new Audio(URL.createObjectURL(b)); aud.onplay = iniciaFala; aud.onended = aud.onerror = fimFala;
      try { await aud.play(); return; } catch { fimFala(); }
    }
    semEleven = Date.now() + 20000;                    // sem chave/limite: usa o navegador por 20 s
  }
  if (window.Android) { Android.falar(txt); return; }
  if (!('speechSynthesis' in window)) return;
  const u = new SpeechSynthesisUtterance(txt); u.lang = 'pt-BR'; u.rate = 1.05;
  const v = speechSynthesis.getVoices().find(x => x.lang.startsWith('pt-BR')) || speechSynthesis.getVoices().find(x => x.lang.startsWith('pt'));
  if (v) u.voice = v;
  u.onstart = iniciaFala; u.onend = u.onerror = fimFala;
  speechSynthesis.speak(u);
}
const state = s => { body.classList.remove('idle', 'listen', 'busy'); body.classList.add(s); S.set(s); };
const tick = (f, ms) => timers.push(setInterval(f, ms));
const pill = (on, doMain) => { body.classList.toggle('pill', on); if (window.Desktop && !doMain) Desktop.pill(on); };   // no app do PC, a janela encolhe de verdade
if (window.Desktop) { body.classList.add('desk'); Desktop.onPill(on => pill(on, true)); }

function say(t, who) {
  logs.push([who || 'jarvis', t]);
  const e = $('#say'); e.textContent = t; e.classList.add('show');
  clearTimeout(sy); sy = setTimeout(() => e.classList.remove('show'), 7000);
  falar(t);
  if (body.dataset.v === 'conversa') go('conversa');
}
async function send(t) {
  t = t.trim(); if (!t) return;
  logs.push(['voce', t]); state('busy');
  try {
    let alvo = t, local = null;
    const pc = t.match(/^(?:no|do)\s+(?:pc|computador)[,:]?\s+(.+)$/i) || t.match(/^(.+?)\s+no\s+(?:pc|computador)$/i);
    if (pc) alvo = pc[1];                                          // "abrir chrome no pc" força o PC
    else if (window.Android) local = Android.executar(t) || null;  // no app: tenta o celular primeiro
    say(local || await cmd(alvo));
  } catch (e) { say(e.message); }
  state(rest());
}

// ---------- Cartões ----------
const climaCard = () => {
  const c = h('div', 'card', '<h3>Clima</h3><div class="big">--°</div><p>Carregando…</p><div class="hrs"></div>');
  get('clima').then(d => {
    c.querySelector('.big').textContent = d.temp + '°'; c.querySelector('p').textContent = d.desc;
    c.querySelector('.hrs').innerHTML = d.horas.map(x => `<span><em>${x.h}</em>${x.t}°</span>`).join('');
  }).catch(() => c.querySelector('p').textContent = 'Sem dados de clima agora.');
  return c;
};
const noticiasCard = () => {
  const c = h('div', 'card', '<h3>Notícias</h3><div class="nw">Carregando…</div><div class="row"><span class="fonte"></span><div class="cb"><button class="ib" aria-label="Anterior">‹</button><span class="pg2"></span><button class="ib" aria-label="Próxima">›</button></div></div>');
  let L = [], i = 0;
  const draw = () => {
    if (!L.length) { c.querySelector('.nw').textContent = 'Sem notícias agora.'; return; }
    c.querySelector('.nw').textContent = L[i].t; c.querySelector('.fonte').textContent = L[i].s;
    c.querySelector('.pg2').textContent = `${String(i + 1).padStart(2, '0')}/${String(L.length).padStart(2, '0')}`;
  };
  const [a, b] = c.querySelectorAll('.ib');
  a.onclick = () => { i = (i - 1 + L.length) % (L.length || 1); draw(); };
  b.onclick = () => { i = (i + 1) % (L.length || 1); draw(); };
  get('noticias').then(d => { L = d; draw(); }).catch(() => draw());
  return c;
};
const musicaCard = () => {
  const c = h('div', 'card', `<h3>Música</h3><div class="nw">Spotify<br><small style="color:var(--dm)">Controle pelas teclas de mídia do PC</small></div><div class="cb" style="justify-content:center">${[['prev', 'anterior'], ['play', 'play'], ['next', 'próxima']].map(([i, k]) => `<button class="ib" data-c="${k}" aria-label="${k}">${ic(i)}</button>`).join('')}</div>`);
  c.querySelectorAll('.ib').forEach(b => b.onclick = () => send(b.dataset.c));
  return c;
};
const pcCard = () => {
  const c = h('div', 'card', '<h3>Meu PC</h3><div class="sc"><svg viewBox="0 0 100 100"><circle cx="50" cy="50" r="44"/><circle class="arc" cx="50" cy="50" r="44"/></svg><b>--</b></div><div class="ms"></div><ul class="ps"></ul><button class="btn">Otimizar</button><div class="bar"><i></i></div>');
  const ld = () => get('status').then(d => {
    const s = Math.round(100 - (d.cpu * .4 + d.ram * .4 + d.disco * .2));
    c.querySelector('b').textContent = s; c.querySelector('.arc').style.strokeDashoffset = 276.46 * (1 - s / 100);
    c.querySelector('.ms').innerHTML = [['CPU', d.cpu], ['Memória', d.ram], ['Disco', d.disco]].map(([n, v]) => `<div><span>${n}</span><i><u style="width:${v}%"></u></i><em>${Math.round(v)}%</em></div>`).join('');
    c.querySelector('.ps').innerHTML = d.procs.map(p => `<li>${p.n}<em>${p.mb} MB</em></li>`).join('');
  }).catch(() => { });
  ld(); tick(ld, 4000);
  const bt = c.querySelector('.btn'), bar = c.querySelector('.bar i');
  bt.onclick = async () => {
    bt.disabled = true; let p = 0; const iv = setInterval(() => bar.style.width = (p = Math.min(90, p + 3)) + '%', 120);
    try { say(await cmd('limpar temporarios')); } catch (e) { say(e.message); }
    clearInterval(iv); bar.style.width = '100%'; await ld();
    setTimeout(() => { bar.style.width = 0; bt.disabled = false; }, 1200);
  };
  return c;
};

// ---------- Memória (nós interativos) ----------
function graph(c, nodes) {
  const x = c.getContext('2d'); let W, H, m = null;
  const fit = () => { const d = devicePixelRatio || 1; W = c.clientWidth; H = c.clientHeight; c.width = W * d; c.height = H * d; x.setTransform(d, 0, 0, d, 0, 0); };
  nodes.forEach((n, i) => { n.r = 60 + (i * 47) % 110; n.a = i * 2.4; n.v = .0015 + (i % 5) * .0004; });
  c.onmousemove = e => { const b = c.getBoundingClientRect(); m = [e.clientX - b.left, e.clientY - b.top]; };
  c.onmouseleave = () => m = null;
  (function f() {
    if (!c.isConnected) return; requestAnimationFrame(f); if (!W) fit();
    x.clearRect(0, 0, W, H); const cx = W / 2, cy = H / 2, k = Math.min(W, H) / 280; let hv = null;
    nodes.forEach(n => { n.a += n.v; n.x = cx + Math.cos(n.a) * n.r * k * 1.3; n.y = cy + Math.sin(n.a) * n.r * k * .85; if (m && Math.hypot(m[0] - n.x, m[1] - n.y) < 14) hv = n; });
    const col = getComputedStyle(body).getPropertyValue('--c').trim() || '#3dffb0';
    x.strokeStyle = col + '33'; nodes.forEach(n => { x.beginPath(); x.moveTo(cx, cy); x.lineTo(n.x, n.y); x.stroke(); });
    x.fillStyle = col; x.shadowColor = col; x.shadowBlur = 18; x.beginPath(); x.arc(cx, cy, 7, 0, 7); x.fill();
    nodes.forEach(n => { x.shadowBlur = n === hv ? 20 : 6; x.beginPath(); x.arc(n.x, n.y, n === hv ? 7 : 4, 0, 7); x.fill(); });
    x.shadowBlur = 0; x.fillStyle = '#d3ece6'; x.font = '13px Bahnschrift,Segoe UI,sans-serif'; x.textAlign = 'center'; x.fillText('Você', cx, cy + 24);
    if (hv) { x.fillText(hv.t.slice(0, 60), Math.min(Math.max(hv.x, 120), W - 120), hv.y - 14); }
  })();
}
const CX = [['WhatsApp', 'Responda e transcreva áudios pelo WhatsApp Web.'], ['E-mail', 'Resuma e-mails do Gmail ou Outlook.'], ['GitHub', 'Veja issues e pull requests dos seus repositórios.'], ['Notion', 'Anote ideias e consulte suas páginas.'], ['Pastas locais', 'Busque e abra arquivos deste PC.']];

// ---------- Telas ----------
const V = {
  jarvis: el => el.append(cv),
  inicio: el => { const p = h('div', 'pg'), g = h('div', 'grid'); g.append(climaCard(), noticiasCard(), musicaCard(), pcCard()); p.append(g); el.append(p); },
  pc: el => { const p = h('div', 'pg'), g = h('div', 'grid'); g.append(pcCard()); p.append(g); el.append(p); },
  conversa: el => { const l = h('div', 'lg'); if (!logs.length) l.append(h('div', 'jarvis', 'Nada por aqui ainda. Escreva um comando abaixo.')); logs.forEach(([w, t]) => { const d = h('div', w); d.textContent = t; l.append(d); }); const p = h('div', 'pg'); p.append(l); el.append(p); },
  memoria: el => {
    const p = h('div', 'pg'), w = h('div', 'mem'), c = h('canvas'); w.append(c); p.append(h('h2', '', 'Memória'), w, h('h2', '', 'Conexões'));
    const g = h('div', 'grid'), on = ls('jv_cx', { 'Pastas locais': 1 });
    CX.forEach(([n, d]) => {
      const k = h('div', 'card cx', `<h3>${n}</h3><p>${d}</p>`), b = h('button', 'btn');
      const sync = () => { b.textContent = on[n] ? 'Conectado' : 'Conectar'; b.classList.toggle('off', !on[n]); };
      b.onclick = () => { on[n] = on[n] ? 0 : 1; localStorage.setItem('jv_cx', JSON.stringify(on)); sync(); if (on[n] && n !== 'Pastas locais') say(`${n}: falta implementar essa integração no backend (ponto de ligação: api.js).`); };
      sync(); k.append(b); g.append(k);
    });
    p.append(g); el.append(p);
    get('notas').then(d => graph(c, d.length ? d : [{ t: 'Sem notas ainda' }])).catch(() => graph(c, [{ t: 'Sem conexão' }]));
  },
  tarefas: el => {
    const p = h('div', 'pg'), T = ls('jv_t', []), l = h('div'), f = h('form', 'add', '<input placeholder="Nova tarefa" aria-label="Nova tarefa"><button class="btn">Adicionar</button>');
    const save = () => { localStorage.setItem('jv_t', JSON.stringify(T)); draw(); };
    const draw = () => { l.innerHTML = ''; if (!T.length) l.append(h('p', '', 'Nenhuma tarefa. Adicione a primeira acima.')); T.forEach((t, i) => { const r = h('div', 'it' + (t.ok ? ' ok' : ''), `<span>${t.t}</span><div class="cb"><button class="ib">✓</button><button class="ib">✕</button></div>`); const [a, b] = r.querySelectorAll('button'); a.onclick = () => { t.ok = !t.ok; save(); }; b.onclick = () => { T.splice(i, 1); save(); }; l.append(r); }); };
    f.onsubmit = e => { e.preventDefault(); const i = f.querySelector('input'); if (i.value.trim()) { T.push({ t: i.value.trim() }); i.value = ''; save(); } };
    draw(); p.append(h('h2', '', 'Tarefas'), f, l); el.append(p);
  },
  rotinas: el => {
    const R = [['Bom dia', ['hora', 'clima', 'abrir gmail']], ['Focar', ['fechar discord', 'volume 20', 'abrir vscode']], ['Encerrar o dia', ['anotar fim do expediente', 'minimizar tudo', 'travar']]];
    const p = h('div', 'pg'), g = h('div', 'grid'); p.append(h('h2', '', 'Rotinas'), g);
    R.forEach(([n, cs]) => { const c = h('div', 'card', `<h3>${n}</h3><p style="color:var(--dm)">${cs.join(' → ')}</p>`), b = h('button', 'btn', 'Executar'); b.onclick = async () => { b.disabled = true; for (const x of cs) { await send(x); await new Promise(r => setTimeout(r, 700)); } b.disabled = false; }; c.append(b); g.append(c); });
    el.append(p);
  },
  config: el => {
    const p = h('div', 'pg'), g = h('div', 'grid'), resumo = h('p', 'sub', 'Carregando…'), cards = {};
    const SV = [
      ['groq', 'Groq · IA rápida e grátis', 'gsk_...', 'console.groq.com/keys'],
      ['gemini', 'Gemini · IA grátis (reserva)', 'AIza...', 'aistudio.google.com/apikey'],
      ['claude', 'Claude · IA paga (opcional)', 'sk-ant-...', 'console.anthropic.com'],
      ['eleven', 'ElevenLabs · voz', 'sk_...', 'elevenlabs.io (Developers › API Keys)'],
      ['voz_id', 'ID da voz · ElevenLabs', 'cole o ID da voz', 'elevenlabs.io/app/voice-library', 1]];
    const load = () => get('chaves').then(d => {
      resumo.textContent = d.ia_ativa ? `IA ativa: ${d.ia_ativa} (${d.modelo}). Ordem de uso: Groq, Gemini, Claude.` : 'Nenhuma IA ativa: só os comandos fixos funcionam.';
      SV.forEach(([k]) => { const s = cards[k], v = d[k]; s.textContent = k === 'voz_id' ? `Atual: ${v}` : v ? `● Ativa · ${v}` : '○ Não configurada'; s.classList.toggle('on', k === 'voz_id' || !!v); });
    }).catch(() => resumo.textContent = 'Não consegui ler as chaves (senha errada?).');
    SV.forEach(([k, n, ph, link, txt]) => {
      const c = h('form', 'card ky', `<h3>${n}</h3><span class="st"></span><input type="${txt ? 'text' : 'password'}" autocomplete="off" placeholder="${ph}" aria-label="${n}"><div class="cb"><button class="btn">Salvar e testar</button>${txt ? '' : '<button type="button" class="btn off">Remover</button>'}</div><p class="st msg"></p><p class="st">Criar em: ${link}</p>`);
      const inp = c.querySelector('input'), msg = c.querySelector('.msg'), bs = c.querySelectorAll('button'); cards[k] = c.querySelector('.st');
      const run = async v => { bs.forEach(b => b.disabled = true); msg.textContent = 'Testando…'; try { const r = await salvarChave(k, v); msg.textContent = r.msg; if (r.ok) { inp.value = ''; semEleven = 0; } await load(); } catch (e) { msg.textContent = e.message; } bs.forEach(b => b.disabled = false); };
      c.onsubmit = e => { e.preventDefault(); inp.value.trim() ? run(inp.value) : msg.textContent = 'Cole o valor primeiro.'; };
      if (bs[1]) bs[1].onclick = () => run('');
      g.append(c);
    });
    load();
    const a = h('div', 'card', '<h3>Modo discreto</h3><p style="color:var(--dm)">Recolhe a interface para a pílula quando o mouse sai da janela ou ela é minimizada. Clique na pílula ou diga "Ei Jarvis" para voltar.</p>'), b = h('button', 'btn'), d = h('div', 'card', '<h3>Senha da interface</h3><p style="color:var(--dm)">Apaga a senha guardada neste navegador.</p>'), r = h('button', 'btn', 'Trocar senha');
    const sync = () => b.textContent = disc ? 'Ativado' : 'Desativado'; sync();
    b.onclick = () => { disc = !disc; localStorage.setItem('jv_disc', JSON.stringify(disc)); sync(); };
    r.onclick = () => { reset(); say('Senha apagada. Será pedida no próximo comando.'); };
    a.append(b); d.append(r); const g2 = h('div', 'grid'); g2.append(a, d);
    if (window.Desktop) { const dc = h('div', 'card', '<h3>Iniciar com o Windows</h3><p style="color:var(--dm)">O Jarvis abre sozinho quando você liga o PC e fica na bandeja. Atalho para recolher/expandir: Ctrl+Alt+J.</p>'), db = h('button', 'btn'); const ds = on => db.textContent = on ? 'Ativado' : 'Desativado'; Desktop.autoStart().then(ds); db.onclick = () => Desktop.autoStart().then(a => Desktop.setAutoStart(!a)).then(ds); dc.append(db); g2.append(dc); }
    if (window.Android) { const ap = h('div', 'card', `<h3>Endereço do PC (app)</h3><p style="color:var(--dm)">${Android.endereco()}</p>`), ab = h('button', 'btn', 'Trocar endereço'); ab.onclick = () => Android.mudarEndereco(); ap.append(ab); g2.append(ap); }
    p.append(h('h2', '', 'Chaves de API'), resumo, g, h('h2', '', 'Geral'), g2); el.append(p);
  },
};
const NAV = [['inicio', 'Início'], ['conversa', 'Conversa'], ['memoria', 'Memória'], ['tarefas', 'Tarefas'], ['rotinas', 'Rotinas'], ['pc', 'Meu PC'], ['jarvis', 'Modo J.A.R.V.I.S.'], ['config', 'Configurações']];
function go(n) {
  timers.forEach(clearInterval); timers = [];
  const v = $('#view'); v.replaceChildren(); body.dataset.v = n; V[n](v);
  document.querySelectorAll('.nv').forEach(b => b.classList.toggle('on', b.dataset.v === n));
}
NAV.forEach(([k, n]) => { const b = h('button', 'nv', `${ic(k)}<span>${n}</span>`); b.dataset.v = k; b.onclick = () => go(k); $('#side').append(b); });
[['dia', 'Meu dia', () => go('inicio')], ['clima', 'Clima', () => send('clima')], ['noticias', 'Notícias', () => go('inicio')], ['musica', 'Música', () => send('play')], ['rotinas', 'Rotinas', () => go('rotinas')], ['pc', 'PC', () => go('pc')]]
  .forEach(([i, n, f]) => { const b = h('button', 'chip', `<span>${ic(i)}</span>${n}`); b.onclick = f; $('#chips').append(b); });

// ---------- Entrada, voz e modo discreto ----------
$('#f').onsubmit = e => { e.preventDefault(); const q = $('#q'); send(q.value); q.value = ''; };
const SR = window.SpeechRecognition || window.webkitSpeechRecognition; let rec;
const sync = () => { const m = $('#mic'); m.classList.toggle('on', always); m.setAttribute('aria-pressed', always); m.innerHTML = ic('mic') + '<span>Ouvir sempre</span>'; };
function onFala(t) {
  const m = t.match(/^(?:ei|hey|ó|oi)\s+jarvis[,.]?\s*(.*)/i);
  if (m) { pill(false); m[1] ? send(m[1]) : state('listen'); } else if (!body.classList.contains('pill')) send(t);
}
window.__voz = t => onFala(String(t).trim());              // chamado pelo app Android (microfone nativo)
window.__erroVoz = m => { always = false; sync(); state('idle'); say(m); };
function ouvir() {
  try { rec && rec.abort(); } catch { }
  rec = new SR(); rec.lang = 'pt-BR'; rec.continuous = true;
  rec.onresult = e => onFala(e.results[e.results.length - 1][0].transcript.trim());
  rec.onstart = () => state('listen');
  rec.onend = () => { if (always && !falando) try { rec.start(); } catch { } else if (!always) state('idle'); };
  rec.onerror = e => { if (e.error === 'not-allowed' || e.error === 'service-not-allowed') { always = false; sync(); say('O navegador bloqueou o microfone nesta conexão (http). Use localhost no PC ou o app nativo.'); } };
  rec.start();
}
$('#mic').onclick = () => { if (window.Desktop) return say('Neste app do PC não há reconhecimento de voz. Digite aqui ou fale pelo app do celular.'); if (window.Android) { always = !always; sync(); state(rest()); Android.ouvirSempre(always); return; } if (!SR) return say('Este navegador não tem reconhecimento de voz.'); always = !always; sync(); always ? ouvir() : rec && rec.stop(); };
sync();
const vzSync = () => $('#vz').textContent = voz ? 'Voz ligada' : 'Voz desligada';
$('#vz').onclick = () => { voz = !voz; localStorage.setItem('jv_voz', JSON.stringify(voz)); semEleven = 0; if (!voz) pararFala(); vzSync(); };
vzSync();
$('#hide').onclick = () => pill(true);
if (window.Desktop) { $('#wmax').onclick = () => Desktop.maximizar(); $('#wx').onclick = () => Desktop.fechar(); }
$('#pill').onclick = () => pill(false);
$('#pill').onkeydown = e => { if (e.key === 'Enter' || e.key === ' ') pill(false); };
document.documentElement.addEventListener('mouseleave', () => { if (disc) { clearTimeout(pt); pt = setTimeout(() => pill(true), 1200); } });
document.documentElement.addEventListener('mouseenter', () => clearTimeout(pt));
document.addEventListener('visibilitychange', () => { if (document.hidden && disc) pill(true); });
const clk = () => $('#clock').textContent = new Date().toLocaleString('pt-BR', { weekday: 'short', day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit' });
clk(); setInterval(clk, 30000);
go('jarvis');
