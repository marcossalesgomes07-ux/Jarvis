// Esfera de partículas, leve e à prova de falhas.
// set('idle' | 'listen' | 'busy') muda cor, velocidade e agitação. Ajusta a qualidade sozinha se o PC estiver lento.
export function sphere(cv) {
  const x = cv.getContext('2d'), N = 1300, NB = 8;
  const PX = new Float32Array(N), PY = new Float32Array(N), PZ = new Float32Array(N), PR = new Float32Array(N);
  // pontos em ordem aleatória: ao reduzir a qualidade (pular partículas) a esfera continua uniforme
  const ord = Array.from({ length: N }, (_, i) => i).sort(() => Math.random() - .5);
  for (let k = 0; k < N; k++) { const i = ord[k], y = 1 - 2 * (i + .5) / N, r = Math.sqrt(1 - y * y), a = i * 2.39996; PX[k] = Math.cos(a) * r; PY[k] = y; PZ[k] = Math.sin(a) * r; PR[k] = Math.random(); }
  const T = { idle: [61, 255, 176], listen: [54, 214, 255], busy: [54, 214, 255] }, SP = { idle: .0035, listen: .011, busy: .022 };
  const col = [...T.idle], bk = Array.from({ length: NB }, () => []);
  let st = 'idle', a = 0, v = SP.idle, t = 0, w = 0, h = 0, step = 1, ema = 16, last = performance.now(), cool = 0, avisou = false;

  const fit = () => {
    const d = Math.min(devicePixelRatio || 1, 1.5);            // limita a resolução: menos carga na placa de vídeo
    w = cv.clientWidth; h = cv.clientHeight;
    cv.width = Math.max(1, (w * d) | 0); cv.height = Math.max(1, (h * d) | 0); x.setTransform(d, 0, 0, d, 0, 0);
  };
  const ring = (cx, cy, r, tilt, rot, al, c) => { x.strokeStyle = `rgba(${c},${al})`; x.setLineDash([2, 7]); x.beginPath(); x.ellipse(cx, cy, r, r * tilt, rot, 0, 6.283); x.stroke(); x.setLineDash([]); };

  function frame(now) {
    requestAnimationFrame(frame);
    if (!cv.isConnected || !cv.clientWidth || !cv.clientHeight) { w = 0; return; }   // fora da tela: não gasta nada
    if (cv.clientWidth !== w || cv.clientHeight !== h) fit();                         // redimensionou ou voltou à tela
    try {
      const dt = Math.min(64, now - last); last = now; ema += (dt - ema) * .1;
      if (--cool <= 0) { if (ema > 26 && step < 3) { step++; cool = 90; } else if (ema < 17 && step > 1) { step--; cool = 240; } }
      const k = dt / 16.7; t += k; v += (SP[st] - v) * .05 * k; a += v * k;
      for (let i = 0; i < 3; i++) col[i] += (T[st][i] - col[i]) * .06 * k;
      const c = col.map(n => n | 0).join(','), R = Math.min(w, h) * .28, cx = w / 2, cy = h * .46, idle = st === 'idle';
      x.clearRect(0, 0, w, h);
      const g = x.createRadialGradient(cx, cy, 0, cx, cy, Math.max(1, R * 1.4)); g.addColorStop(0, `rgba(${c},${idle ? .16 : .3})`); g.addColorStop(1, 'rgba(0,0,0,0)'); x.fillStyle = g; x.fillRect(0, 0, w, h);
      const ca = Math.cos(a), sa = Math.sin(a), ct = .9394, sn = .3429, amp = idle ? .02 : .07, big = step > 1 ? 1.3 : 1;
      for (let i = 0; i < N; i += step) {
        const j = 1 + amp * Math.sin(t * .04 + PR[i] * 40), X = PX[i] * ca + PZ[i] * sa, Z = -PX[i] * sa + PZ[i] * ca;
        const Y2 = PY[i] * ct - Z * sn, Z2 = PY[i] * sn + Z * ct, s = 1.9 / (1.9 - Z2 * .6) * R * j, d = (Z2 + 1) / 2;
        bk[Math.min(NB - 1, (d * NB) | 0)].push(cx + X * s, cy + Y2 * s, (.6 + d * 1.5 + (idle ? 0 : PR[i])) * big);
      }
      for (let b = 0; b < NB; b++) {                                                  // 8 cores por quadro em vez de 1300
        x.fillStyle = `rgba(${c},${(.12 + (b + .5) / NB * .8).toFixed(2)})`;
        const A = bk[b]; for (let i = 0; i < A.length; i += 3) x.fillRect(A[i], A[i + 1], A[i + 2], A[i + 2]);
        A.length = 0;
      }
      ring(cx, cy, R * 1.25, .3, a * .6, .5, c); ring(cx, cy, R * 1.45, .9, -a * .4, .28, c);
    } catch (e) { for (const A of bk) A.length = 0; if (!avisou) { avisou = true; console.error('esfera:', e); } }
  }
  addEventListener('resize', fit);
  requestAnimationFrame(frame);
  return { set: s => { if (T[s]) st = s; } };
}
