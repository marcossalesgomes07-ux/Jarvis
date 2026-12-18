// Jarvis para PC: janela própria + servidor do Jarvis embutido + bandeja + pílula de verdade.
const { app, BrowserWindow, Tray, Menu, globalShortcut, ipcMain, screen, nativeImage, shell } = require('electron');
const { spawn } = require('child_process');
const http = require('http');
const path = require('path');

const PORTA = 5000;
const URL = `http://localhost:${PORTA}`;
const ICONE = path.join(__dirname, 'icon.png');
const PILULA = { w: 210, h: 50 };

let win = null, tray = null, servidor = null, sair = false, pilula = false, antes = null;

if (!app.requestSingleInstanceLock()) { app.quit(); }
app.on('second-instance', () => { if (win) { win.show(); setPilula(false); } });

// ---------- servidor do Jarvis (Python) ----------
const noAr = () => new Promise(ok => {
  const r = http.get(URL, res => { res.resume(); ok(res.statusCode < 500); });
  r.on('error', () => ok(false));
  r.setTimeout(900, () => { r.destroy(); ok(false); });
});

function iniciarServidor() {
  const env = { ...process.env, JARVIS_EMBUTIDO: '1', JARVIS_DADOS: app.getPath('userData'), PYTHONIOENCODING: 'utf-8' };
  let cmd, args = [], cwd;
  if (app.isPackaged) {
    cwd = path.join(process.resourcesPath, 'jarvis-server');
    cmd = path.join(cwd, 'jarvis-server.exe');
    env.JARVIS_WEB = path.join(process.resourcesPath, 'web');
  } else {                                            // modo desenvolvimento: npm start
    cwd = path.join(__dirname, 'server');
    cmd = process.platform === 'win32' ? 'python' : 'python3';
    args = [path.join(cwd, 'jarvis.py')];
    env.JARVIS_WEB = path.join(__dirname, 'web');
  }
  servidor = spawn(cmd, args, { cwd, env, windowsHide: true, stdio: 'ignore' });
  servidor.on('error', e => mostrarErro(`Não consegui iniciar o servidor do Jarvis: ${e.message}`));
}

async function esperarServidor() {
  if (await noAr()) return true;                      // já há um Jarvis rodando (ex.: jarvis.py manual): só conecta
  iniciarServidor();
  for (let i = 0; i < 75; i++) {                      // até ~30 s
    if (await noAr()) return true;
    await new Promise(r => setTimeout(r, 400));
  }
  return false;
}

const pagina = corpo => 'data:text/html;charset=utf-8,' + encodeURIComponent(
  `<body style="background:#04070a;color:#d3ece6;font-family:Segoe UI,sans-serif;display:grid;place-items:center;height:100vh;margin:0;text-align:center">${corpo}</body>`);
const mostrarErro = msg => win && win.loadURL(pagina(`<div><h2 style="color:#3dffb0;letter-spacing:.3em">J.A.R.V.I.S.</h2><p>${msg}</p></div>`));

// ---------- janela ----------
function criarJanela() {
  win = new BrowserWindow({
    width: 1180, height: 760, minWidth: 420, minHeight: 520,
    frame: false, backgroundColor: '#04070a', show: false, icon: ICONE, title: 'Jarvis',
    webPreferences: { preload: path.join(__dirname, 'preload.js'), contextIsolation: true, nodeIntegration: false, autoplayPolicy: 'no-user-gesture-required', backgroundThrottling: false },
  });
  win.once('ready-to-show', () => win.show());
  win.loadURL(pagina('<div><h2 style="color:#3dffb0;letter-spacing:.3em">J.A.R.V.I.S.</h2><p style="color:#5e7c79">Iniciando…</p></div>'));
  win.on('close', e => { if (!sair) { e.preventDefault(); win.hide(); } });      // fechar = esconder na bandeja
  win.on('minimize', () => { win.restore(); setPilula(true); });                  // minimizar = virar pílula
  win.webContents.setWindowOpenHandler(({ url }) => { shell.openExternal(url); return { action: 'deny' }; });
  win.webContents.on('will-navigate', (e, url) => { if (!url.startsWith(URL) && !url.startsWith('data:')) { e.preventDefault(); shell.openExternal(url); } });
}

function setPilula(on) {
  if (!win || on === pilula) return;
  pilula = on;
  if (on) {
    antes = win.isMaximized() ? null : win.getBounds();
    if (win.isMaximized()) win.unmaximize();
    const wa = screen.getPrimaryDisplay().workArea;
    win.setMinimumSize(PILULA.w, PILULA.h);
    win.setBounds({ width: PILULA.w, height: PILULA.h, x: Math.round(wa.x + (wa.width - PILULA.w) / 2), y: wa.y + 8 });
    win.setAlwaysOnTop(true, 'screen-saver');
    win.setSkipTaskbar(true);
  } else {
    win.setAlwaysOnTop(false);
    win.setSkipTaskbar(false);
    win.setMinimumSize(420, 520);
    win.setBounds(antes || { width: 1180, height: 760 });
    win.center();
  }
  win.show();
  win.webContents.send('pill', on);
}

// ---------- bandeja, atalho e janela ----------
function criarBandeja() {
  tray = new Tray(nativeImage.createFromPath(ICONE).resize({ width: 16, height: 16 }));
  tray.setToolTip('Jarvis');
  const menu = () => Menu.buildFromTemplate([
    { label: 'Mostrar / expandir', click: () => { win.show(); setPilula(false); } },
    { label: 'Recolher (pílula)', click: () => setPilula(true) },
    { type: 'separator' },
    { label: 'Iniciar com o Windows', type: 'checkbox', checked: app.getLoginItemSettings().openAtLogin,
      click: i => app.setLoginItemSettings({ openAtLogin: i.checked }) },
    { type: 'separator' },
    { label: 'Sair do Jarvis', click: () => { sair = true; app.quit(); } },
  ]);
  tray.on('click', () => { if (!win.isVisible()) { win.show(); setPilula(false); } else setPilula(!pilula); });
  tray.on('right-click', () => tray.popUpContextMenu(menu()));
}

ipcMain.on('pill', (_e, on) => setPilula(!!on));
ipcMain.on('maximizar', () => { if (pilula) return; win.isMaximized() ? win.unmaximize() : win.maximize(); });
ipcMain.on('fechar', () => win.hide());
ipcMain.handle('autostart:get', () => app.getLoginItemSettings().openAtLogin);
ipcMain.handle('autostart:set', (_e, on) => { app.setLoginItemSettings({ openAtLogin: !!on }); return !!on; });

app.whenReady().then(async () => {
  criarJanela();
  criarBandeja();
  globalShortcut.register('Control+Alt+J', () => {
    if (!win.isVisible()) { win.show(); setPilula(false); } else setPilula(!pilula);
  });
  if (await esperarServidor()) win.loadURL(URL);
  else mostrarErro('O servidor do Jarvis não respondeu. Feche o app e abra de novo.');
});

app.on('before-quit', () => { sair = true; });
app.on('will-quit', () => { globalShortcut.unregisterAll(); if (servidor) servidor.kill(); });
app.on('window-all-closed', () => { /* continua na bandeja */ });
