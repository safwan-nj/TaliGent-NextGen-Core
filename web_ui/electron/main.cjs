const { app, BrowserWindow, ipcMain, screen, dialog, desktopCapturer, Menu, shell } = require('electron');
const path = require('path');
const fs = require('fs');
const net = require('net');
const { spawn } = require('child_process');

const MENU_TRANSLATIONS_PATH = path.join(__dirname, 'menu_translations.json');
let currentLanguage = 'en';

function loadMenuTranslations() {
  try {
    const raw = fs.readFileSync(MENU_TRANSLATIONS_PATH, 'utf8');
    return JSON.parse(raw);
  } catch (err) {
    console.error('[Electron] Failed to load menu_translations.json:', err);
    return {};
  }
}

function getMenuText(key, fallback) {
  const dict = loadMenuTranslations();
  const langDict = dict[currentLanguage] || dict.en || {};
  return langDict[key] || (dict.en && dict.en[key]) || fallback || key;
}

let spotlightWindow = null;
let dropletWindow = null;
let spotlightAlwaysOnTop = true;
let dropletAlwaysOnTop = true;
let dropletTopWatchdog = null;

function enforceDropletOnTop() {
  if (!dropletWindow || dropletWindow.isDestroyed()) return;
  if (dropletAlwaysOnTop) {
    dropletWindow.setAlwaysOnTop(true, 'screen-saver', 1);
    try {
      dropletWindow.setVisibleOnAllWorkspaces(true, { visibleOnFullScreen: true });
    } catch {}
    if (dropletWindow.isVisible()) {
      dropletWindow.moveTop();
    }
  } else {
    dropletWindow.setAlwaysOnTop(false);
  }
}

function attachChatContextMenu(win) {
  if (!win || win.isDestroyed()) return;
  win.webContents.on('context-menu', (event, params) => {
    const template = [];
    if (params.isEditable) {
      template.push(
        { label: getMenuText('undo', 'Undo'), role: 'undo', enabled: params.editFlags.canUndo },
        { label: getMenuText('redo', 'Redo'), role: 'redo', enabled: params.editFlags.canRedo },
        { type: 'separator' },
        { label: getMenuText('cut', 'Cut'), role: 'cut', enabled: params.editFlags.canCut },
        { label: getMenuText('copy', 'Copy'), role: 'copy', enabled: params.editFlags.canCopy },
        { label: getMenuText('paste', 'Paste'), role: 'paste', enabled: params.editFlags.canPaste },
        { type: 'separator' },
        { label: getMenuText('selectAll', 'Select All'), role: 'selectAll', enabled: params.editFlags.canSelectAll }
      );
    } else {
      const hasSel = Boolean(params.selectionText && params.selectionText.trim());
      template.push(
        { label: getMenuText('copy', 'Copy'), role: 'copy', enabled: hasSel || params.editFlags.canCopy },
        { type: 'separator' },
        { label: getMenuText('selectAll', 'Select All'), role: 'selectAll' }
      );
    }
    try {
      const menu = Menu.buildFromTemplate(template);
      menu.popup({ window: win });
    } catch (err) {
      console.error('[Electron] Context menu error:', err);
    }
  });
}

// Prevent GPU cache conflict / Access Denied when multiple windows spawn
app.commandLine.appendSwitch('disable-gpu-shader-disk-cache');
// Allow autoplay of audio elements without requiring prior user gestures or media blocks
app.commandLine.appendSwitch('autoplay-policy', 'no-user-gesture-required');

// Determine portable vs development data directory
// If a local data directory exists in the app root (e.g. standalone distribution package),
// store user profile locally in <app_root>/data/user_profile so it never leaks host PC data across machines!
const localDataDir = path.resolve(__dirname, '..', '..', 'data');
if (require('fs').existsSync(localDataDir)) {
  app.setPath('userData', path.join(localDataDir, 'user_profile'));
} else {
  app.setPath('userData', path.join(app.getPath('appData'), 'TaliGent-User-Data'));
}

let spawnedBackendPid = null;
let spawnedFrontendPid = null;
let isSpawningBackend = false;
let isSpawningFrontend = false;

function killProcessTreeByPid(pid) {
  if (!pid) return;
  try {
    if (process.platform === 'win32') {
      const { execSync } = require('child_process');
      execSync(`taskkill /F /T /PID ${pid}`, { stdio: 'ignore' });
    } else {
      process.kill(-pid, 'SIGKILL');
    }
  } catch (err) {
    // Already terminated or ignored
  }
}

function terminateAllServices() {
  if (spawnedBackendPid) {
    killProcessTreeByPid(spawnedBackendPid);
    spawnedBackendPid = null;
  }
  if (spawnedFrontendPid) {
    killProcessTreeByPid(spawnedFrontendPid);
    spawnedFrontendPid = null;
  }

  // Also aggressively kill any lingering headless_server or node on ports 8765 / 3000
  if (process.platform === 'win32') {
    try {
      const { execSync } = require('child_process');
      // Kill listening ports 8765 and 3000
      const netstatOut = execSync('netstat -ano -p tcp', { encoding: 'utf-8', stdio: ['pipe', 'pipe', 'ignore'] });
      const pidsToKill = new Set();
      for (const line of netstatOut.split('\n')) {
        const parts = line.trim().split(/\s+/);
        if (parts.length >= 5 && parts[3] === 'LISTENING') {
          const addr = parts[1];
          const pid = parseInt(parts[4], 10);
          if ((addr.endsWith(':8765') || addr.endsWith(':3000')) && pid && pid !== process.pid) {
            pidsToKill.add(pid);
          }
        }
      }
      for (const pid of pidsToKill) {
        try {
          execSync(`taskkill /F /T /PID ${pid}`, { stdio: 'ignore' });
        } catch {}
      }
    } catch {}
  }
}

function checkPortListening(port, host = '127.0.0.1') {
  return new Promise((resolve) => {
    const socket = new net.Socket();
    socket.setTimeout(600);
    socket.once('connect', () => {
      socket.destroy();
      resolve(true);
    });
    socket.once('timeout', () => {
      socket.destroy();
      resolve(false);
    });
    socket.once('error', () => {
      socket.destroy();
      resolve(false);
    });
    socket.connect(port, host);
  });
}

async function ensureServicesRunning() {
  const projectRoot = path.resolve(__dirname, '..', '..');
  const webUiDir = path.resolve(__dirname, '..');
  const distDir = path.join(webUiDir, 'dist');

  // Detect portable Python if available
  const portablePy = path.join(projectRoot, 'runtime', 'python', 'python.exe');
  const pyCmd = require('fs').existsSync(portablePy) ? portablePy : (process.platform === 'win32' ? 'python' : 'python3');

  // 1. Ensure Headless Bus Server (port 8765)
  const backendUp = await checkPortListening(8765);
  if (!backendUp && !isSpawningBackend) {
    isSpawningBackend = true;
    try {
      const pyEnv = { ...process.env };
      if (require('fs').existsSync(portablePy)) {
        pyEnv.PYTHONNOUSERSITE = '1';
      }
      const child = spawn(pyCmd, [path.join(projectRoot, 'headless_server.py')], {
        cwd: projectRoot,
        env: pyEnv,
        detached: true,
        stdio: 'ignore',
        windowsHide: true,
      });
      spawnedBackendPid = child.pid;
      child.unref();
    } catch (e) {
      console.error('[Electron] Failed to spawn headless_server.py:', e);
    }
    setTimeout(() => { isSpawningBackend = false; }, 5000);
  }

  // 2. Ensure Frontend Server (port 3000)
  // In production distribution packages, use portable Python static server over built dist/
  const frontendUp = await checkPortListening(3000);
  if (!frontendUp && !isSpawningFrontend) {
    isSpawningFrontend = true;
    try {
      if (require('fs').existsSync(path.join(distDir, 'index.html'))) {
        // Built Production Dist: Serve using Python http.server
        const child = spawn(pyCmd, ['-m', 'http.server', '3000', '--directory', distDir], {
          cwd: distDir,
          detached: true,
          stdio: 'ignore',
          windowsHide: true,
        });
        spawnedFrontendPid = child.pid;
        child.unref();
      } else {
        // Development mode: npm run dev
        const npmCmd = process.platform === 'win32' ? 'npm.cmd' : 'npm';
        const child = spawn(npmCmd, ['run', 'dev'], {
          cwd: webUiDir,
          detached: true,
          stdio: 'ignore',
          shell: process.platform === 'win32',
          windowsHide: true,
        });
        spawnedFrontendPid = child.pid;
        child.unref();
      }
    } catch (e) {
      console.error('[Electron] Failed to spawn Frontend server:', e);
    }
    setTimeout(() => { isSpawningFrontend = false; }, 6000);
  }
}

// Retry logic for window load failures
function setupRetryLogic(window, url) {
  let retryTimeout = null;
  
  const onFailLoad = () => {
    if (retryTimeout) clearTimeout(retryTimeout);
    retryTimeout = setTimeout(() => {
      if (window && !window.isDestroyed()) {
        console.log(`[Electron] Retrying load for ${url}...`);
        window.loadURL(url);
      }
    }, 1000);
  };

  window.webContents.on('did-fail-load', onFailLoad);
  
  window.on('closed', () => {
    if (retryTimeout) clearTimeout(retryTimeout);
  });
}

function getAppIconPath() {
  const iconPath = path.resolve(__dirname, '..', '..', 'assets', 'logo.ico');
  if (require('fs').existsSync(iconPath)) {
    return iconPath;
  }
  return undefined;
}

let windowStateSaveTimer = null;

function getWindowStatePath() {
  return path.join(app.getPath('userData'), 'window_state.json');
}

function loadWindowState() {
  try {
    const p = getWindowStatePath();
    if (fs.existsSync(p)) {
      const parsed = JSON.parse(fs.readFileSync(p, 'utf8'));
      if (parsed && typeof parsed === 'object') return parsed;
    }
  } catch (err) {
    console.warn('[Electron] Could not load window_state.json:', err.message);
  }
  return {};
}

function clampBoundsToDisplay(saved, fallback, minW = 120, minH = 120) {
  if (!saved || typeof saved !== 'object') return fallback;
  const rawW = Number(saved.width);
  const rawH = Number(saved.height);
  const rawX = Number(saved.x);
  const rawY = Number(saved.y);
  if ([rawW, rawH, rawX, rawY].some((v) => !Number.isFinite(v))) return fallback;

  let targetDisplay = screen.getPrimaryDisplay();
  try {
    targetDisplay = screen.getDisplayMatching({
      x: Math.round(rawX),
      y: Math.round(rawY),
      width: Math.max(minW, Math.round(rawW)),
      height: Math.max(minH, Math.round(rawH)),
    });
  } catch {}
  const wa = targetDisplay?.workArea || screen.getPrimaryDisplay().workArea;
  const width = Math.max(minW, Math.min(wa.width, Math.round(rawW)));
  const height = Math.max(minH, Math.min(wa.height, Math.round(rawH)));
  const x = Math.max(wa.x, Math.min(wa.x + wa.width - Math.min(width, 120), Math.round(rawX)));
  const y = Math.max(wa.y, Math.min(wa.y + wa.height - Math.min(height, 120), Math.round(rawY)));
  return { x, y, width, height };
}

function saveWindowStateNow() {
  if (windowStateSaveTimer) {
    clearTimeout(windowStateSaveTimer);
    windowStateSaveTimer = null;
  }
  try {
    const state = loadWindowState();
    if (spotlightWindow && !spotlightWindow.isDestroyed()) {
      const spBounds = normalBounds || spotlightWindow.getBounds();
      state.spotlight = {
        x: spBounds.x,
        y: spBounds.y,
        width: spBounds.width,
        height: spBounds.height,
        maximized: Boolean(normalBounds),
      };
    }
    if (dropletWindow && !dropletWindow.isDestroyed()) {
      const drBounds = dropletWindow.getBounds();
      state.droplet = {
        x: drBounds.x,
        y: drBounds.y,
        width: drBounds.width,
        height: drBounds.height,
      };
    }
    const p = getWindowStatePath();
    fs.mkdirSync(path.dirname(p), { recursive: true });
    fs.writeFileSync(p, JSON.stringify(state, null, 2), 'utf8');
  } catch (err) {
    console.warn('[Electron] Could not save window_state.json:', err.message);
  }
}

function scheduleSaveWindowState() {
  if (windowStateSaveTimer) clearTimeout(windowStateSaveTimer);
  windowStateSaveTimer = setTimeout(saveWindowStateNow, 350);
}

function createSpotlightWindow() {
  const primaryDisplay = screen.getPrimaryDisplay();
  const workArea = primaryDisplay.workArea;
  const appIcon = getAppIconPath();

  // Transparent frameless resizable Electron windows can render completely invisible under
  // Windows RDP software compositing; fall back to an opaque Aero dark slate surface on RDP.
  const isWindowsRdp =
    process.platform === 'win32' &&
    (/^rdp-/i.test(process.env.SESSIONNAME || '') || process.env.TALIGENT_OPAQUE_SPOTLIGHT === '1');

  const defaultWidth = Math.min(740, Math.max(480, workArea.width - 40));
  const defaultHeight = Math.min(580, Math.max(400, workArea.height - 40));
  const defaultBounds = {
    width: defaultWidth,
    height: defaultHeight,
    x: Math.max(workArea.x, Math.round((workArea.width - defaultWidth) / 2 + workArea.x)),
    y: Math.max(workArea.y, Math.round((workArea.height - defaultHeight) / 2 + workArea.y)),
  };

  const savedAll = loadWindowState();
  const savedSpotlight = savedAll?.spotlight || null;
  const initialBounds = clampBoundsToDisplay(savedSpotlight, defaultBounds, 480, 400);
  const startMaximized = Boolean(savedSpotlight?.maximized);

  spotlightWindow = new BrowserWindow({
    width: initialBounds.width,
    height: initialBounds.height,
    minWidth: 480,
    minHeight: 400,
    resizable: true,
    frame: false,
    transparent: !isWindowsRdp,
    backgroundColor: isWindowsRdp ? '#0d1726' : '#00000000',
    hasShadow: false,
    alwaysOnTop: spotlightAlwaysOnTop,
    show: true,
    icon: appIcon,
    x: initialBounds.x,
    y: initialBounds.y,
    webPreferences: {
      preload: path.join(__dirname, 'preload.cjs'),
      nodeIntegration: false,
      contextIsolation: true,
    },
  });

  attachChatContextMenu(spotlightWindow);
  if (spotlightAlwaysOnTop) {
    spotlightWindow.setAlwaysOnTop(true, 'floating');
  }
  spotlightWindow.once('ready-to-show', () => {
    if (spotlightWindow && !spotlightWindow.isDestroyed()) {
      if (startMaximized && !normalBounds) {
        toggleSpotlightMaximize();
      }
      spotlightWindow.show();
      spotlightWindow.focus();
      enforceDropletOnTop();
    }
  });
  spotlightWindow.on('resize', () => {
    if (!normalBounds) scheduleSaveWindowState();
  });
  spotlightWindow.on('move', () => {
    if (!normalBounds) scheduleSaveWindowState();
  });
  spotlightWindow.on('close', () => {
    saveWindowStateNow();
  });
  spotlightWindow.webContents.on('did-finish-load', () => {
    if (spotlightWindow && !spotlightWindow.isDestroyed() && !spotlightWindow.isVisible()) {
      spotlightWindow.show();
      spotlightWindow.focus();
    }
  });
  spotlightWindow.webContents.on('render-process-gone', (_e, details) => {
    console.error('[Electron] Spotlight renderer gone:', details?.reason || details);
    if (spotlightWindow && !spotlightWindow.isDestroyed()) {
      spotlightWindow.loadURL('http://127.0.0.1:3000/#spotlight');
    }
  });
  spotlightWindow.webContents.on('did-fail-load', (_e, code, desc, validatedURL) => {
    console.error(`[Electron] Spotlight did-fail-load (${code}): ${desc} @ ${validatedURL}`);
  });
  spotlightWindow.on('show', () => {
    if (spotlightAlwaysOnTop && spotlightWindow && !spotlightWindow.isDestroyed()) {
      spotlightWindow.setAlwaysOnTop(true, 'floating');
    }
    enforceDropletOnTop();
  });

  spotlightWindow.on('maximize', () => {
    if (!spotlightWindow || spotlightWindow.isDestroyed()) return;
    spotlightWindow.unmaximize();
    toggleSpotlightMaximize();
  });

  if (process.platform === 'win32') {
    spotlightWindow.hookWindowMessage(0x00A3, () => {
      toggleSpotlightMaximize();
    });
  }

  const url = 'http://127.0.0.1:3000/#spotlight';
  spotlightWindow.loadURL(url);
  setupRetryLogic(spotlightWindow, url);
}

function createDropletWindow() {
  const primaryDisplay = screen.getPrimaryDisplay();
  const workArea = primaryDisplay.workArea;
  const appIcon = getAppIconPath();

  const defaultDroplet = {
    width: 380,
    height: 420,
    x: workArea.x + workArea.width - 320,
    y: workArea.y + workArea.height - 360,
  };
  const savedAll = loadWindowState();
  const initialDroplet = clampBoundsToDisplay(savedAll?.droplet, defaultDroplet, 120, 140);

  dropletWindow = new BrowserWindow({
    width: initialDroplet.width,
    height: initialDroplet.height,
    frame: false,
    transparent: true,
    backgroundColor: '#00000000',
    hasShadow: false,
    alwaysOnTop: dropletAlwaysOnTop,
    resizable: false,
    skipTaskbar: true,
    icon: appIcon,
    x: initialDroplet.x,
    y: initialDroplet.y,
    webPreferences: {
      preload: path.join(__dirname, 'preload.cjs'),
      nodeIntegration: false,
      contextIsolation: true,
    },
  });

  const url = 'http://127.0.0.1:3000/#droplet';
  dropletWindow.loadURL(url);
  enforceDropletOnTop();
  dropletWindow.once('ready-to-show', () => enforceDropletOnTop());
  dropletWindow.on('show', () => enforceDropletOnTop());
  dropletWindow.on('blur', () => {
    if (dropletAlwaysOnTop) {
      setTimeout(enforceDropletOnTop, 80);
    }
  });
  dropletWindow.on('closed', () => {
    if (dropletTopWatchdog) {
      clearInterval(dropletTopWatchdog);
      dropletTopWatchdog = null;
    }
  });
  if (!dropletTopWatchdog) {
    dropletTopWatchdog = setInterval(() => {
      if (dropletAlwaysOnTop && dropletWindow && !dropletWindow.isDestroyed() && dropletWindow.isVisible()) {
        dropletWindow.setAlwaysOnTop(true, 'screen-saver', 1);
      }
    }, 2000);
  }
  setupRetryLogic(dropletWindow, url);
}

// IPC Handlers
ipcMain.on('toggle-dev-tools', () => {
  if (spotlightWindow && !spotlightWindow.isDestroyed()) {
    if (spotlightWindow.webContents.isDevToolsOpened()) {
      spotlightWindow.webContents.closeDevTools();
    } else {
      // Open DevTools in a separate dedicated window (undocked) so it never compresses or eats chat space
      spotlightWindow.webContents.openDevTools({ mode: 'undocked' });
    }
  }
});

ipcMain.on('toggle-spotlight', () => {
  if (!spotlightWindow || spotlightWindow.isDestroyed()) return;
  if (spotlightWindow.isVisible()) {
    spotlightWindow.hide();
  } else {
    spotlightWindow.show();
    spotlightWindow.focus();
  }
});

ipcMain.on('show-spotlight', () => {
  if (spotlightWindow && !spotlightWindow.isDestroyed()) {
    spotlightWindow.show();
    spotlightWindow.focus();
  }
});

ipcMain.on('hide-spotlight', () => {
  if (spotlightWindow && !spotlightWindow.isDestroyed()) {
    spotlightWindow.hide();
  }
});

let normalBounds = null;
let lastMaxToggleTs = 0;

function toggleSpotlightMaximize() {
  if (!spotlightWindow || spotlightWindow.isDestroyed()) return;
  const now = Date.now();
  if (now - lastMaxToggleTs < 220) return;
  lastMaxToggleTs = now;

  const display = screen.getDisplayMatching(spotlightWindow.getBounds());
  const workArea = display.workArea;

  if (normalBounds) {
    spotlightWindow.setBounds(normalBounds);
    normalBounds = null;
    spotlightWindow.webContents.send('spotlight-maximized-state', false);
  } else {
    normalBounds = spotlightWindow.getBounds();
    spotlightWindow.setBounds({
      x: workArea.x,
      y: workArea.y,
      width: workArea.width,
      height: workArea.height
    });
    spotlightWindow.webContents.send('spotlight-maximized-state', true);
  }
  scheduleSaveWindowState();
}

ipcMain.on('maximize-spotlight', toggleSpotlightMaximize);

let spotlightDragState = null;
ipcMain.on('start-spotlight-drag', () => {
  if (!spotlightWindow || spotlightWindow.isDestroyed()) return;
  const cursor = screen.getCursorScreenPoint();
  const bounds = spotlightWindow.getBounds();
  spotlightDragState = {
    offsetX: cursor.x - bounds.x,
    offsetY: cursor.y - bounds.y,
    width: bounds.width,
    height: bounds.height,
    wasMaximized: Boolean(normalBounds),
  };
});

ipcMain.on('drag-spotlight', () => {
  if (!spotlightDragState || !spotlightWindow || spotlightWindow.isDestroyed()) return;
  const cursor = screen.getCursorScreenPoint();
  if (spotlightDragState.wasMaximized && normalBounds) {
    const w = normalBounds.width || 740;
    const h = normalBounds.height || 580;
    normalBounds = null;
    spotlightWindow.webContents.send('spotlight-maximized-state', false);
    spotlightDragState = {
      offsetX: Math.round(w / 2),
      offsetY: 20,
      width: w,
      height: h,
      wasMaximized: false,
    };
  }
  spotlightWindow.setBounds({
    x: Math.round(cursor.x - spotlightDragState.offsetX),
    y: Math.round(cursor.y - spotlightDragState.offsetY),
    width: spotlightDragState.width,
    height: spotlightDragState.height,
  });
});

ipcMain.on('end-spotlight-drag', () => {
  spotlightDragState = null;
  scheduleSaveWindowState();
});

ipcMain.on('show-droplet-context-menu', () => {
  if (!dropletWindow || dropletWindow.isDestroyed()) return;
  const showSpotlightAndFocus = () => {
    if (spotlightWindow && !spotlightWindow.isDestroyed()) {
      if (!spotlightWindow.isVisible()) spotlightWindow.show();
      spotlightWindow.focus();
    }
  };
  const template = [
    {
      label: (spotlightWindow && !spotlightWindow.isDestroyed() && spotlightWindow.isVisible())
        ? getMenuText('hideChatWindow', 'Hide Chat Window')
        : getMenuText('showChatWindow', 'Show Chat Window'),
      click: () => {
        if (!spotlightWindow || spotlightWindow.isDestroyed()) return;
        if (spotlightWindow.isVisible()) spotlightWindow.hide();
        else { spotlightWindow.show(); spotlightWindow.focus(); }
      }
    },
    {
      label: getMenuText('newChat', 'New Conversation'),
      click: () => {
        showSpotlightAndFocus();
        if (spotlightWindow && !spotlightWindow.isDestroyed()) {
          spotlightWindow.webContents.send('new-chat');
        }
      }
    },
    { type: 'separator' },
    {
      label: getMenuText('assistantStudio', 'Assistant & Theme Studio'),
      click: () => {
        showSpotlightAndFocus();
        if (spotlightWindow && !spotlightWindow.isDestroyed()) {
          spotlightWindow.webContents.send('open-assistant-studio');
        }
      }
    },
    {
      label: getMenuText('settingsAndProviders', 'Settings & AI Providers'),
      click: () => {
        showSpotlightAndFocus();
        if (spotlightWindow && !spotlightWindow.isDestroyed()) {
          spotlightWindow.webContents.send('open-settings');
        }
      }
    },
    {
      label: getMenuText('pinDropletOnTop', 'Keep Assistant Always on Top'),
      type: 'checkbox',
      checked: dropletAlwaysOnTop,
      click: () => {
        dropletAlwaysOnTop = !dropletAlwaysOnTop;
        enforceDropletOnTop();
      }
    },
    { type: 'separator' },
    {
      label: getMenuText('quitAll', 'Exit TaliGent Completely'),
      click: () => {
        terminateAllServices();
        app.quit();
      }
    }
  ];
  const menu = Menu.buildFromTemplate(template);
  menu.popup({ window: dropletWindow });
});

ipcMain.on('set-spotlight-opacity', (event, opacityVal) => {
  if (spotlightWindow && !spotlightWindow.isDestroyed()) {
    const numeric = Math.max(0.2, Math.min(1.0, Number(opacityVal)));
    spotlightWindow.setOpacity(numeric);
  }
});

ipcMain.on('set-always-on-top', (event, flag) => {
  spotlightAlwaysOnTop = Boolean(flag);
  if (spotlightWindow && !spotlightWindow.isDestroyed()) {
    spotlightWindow.setAlwaysOnTop(spotlightAlwaysOnTop, 'floating');
    if (spotlightAlwaysOnTop) {
      spotlightWindow.moveTop();
    }
  }
  enforceDropletOnTop();
});

ipcMain.on('set-droplet-always-on-top', (event, flag) => {
  dropletAlwaysOnTop = Boolean(flag);
  enforceDropletOnTop();
});

ipcMain.on('move-droplet', (event, { deltaX, deltaY }) => {
  if (!dropletWindow || dropletWindow.isDestroyed()) return;
  const [x, y] = dropletWindow.getPosition();
  dropletWindow.setPosition(Math.round(x + deltaX), Math.round(y + deltaY));
  scheduleSaveWindowState();
});

ipcMain.on('resize-droplet', (event, { width, height }) => {
  if (!dropletWindow || dropletWindow.isDestroyed()) return;
  const w = Math.max(120, Math.min(500, Math.round(width)));
  const h = Math.max(140, Math.min(500, Math.round(height)));
  dropletWindow.setResizable(true);
  dropletWindow.setSize(w, h);
  dropletWindow.setResizable(false);
  enforceDropletOnTop();
  scheduleSaveWindowState();
});

ipcMain.on('set-droplet-ignore-mouse-events', (event, { ignore, options }) => {
  if (!dropletWindow || dropletWindow.isDestroyed()) return;
  try {
    dropletWindow.setIgnoreMouseEvents(Boolean(ignore), options || { forward: true });
  } catch (err) {
    console.error('[Electron] Error in setIgnoreMouseEvents:', err);
  }
});

ipcMain.on('sync-language', (event, lang) => {
  if (typeof lang === 'string' && lang.trim()) {
    currentLanguage = lang.trim();
  }
  const senderId = event?.sender?.id;
  if (dropletWindow && !dropletWindow.isDestroyed() && dropletWindow.webContents.id !== senderId) {
    dropletWindow.webContents.send('language-sync', currentLanguage);
  }
  if (spotlightWindow && !spotlightWindow.isDestroyed() && spotlightWindow.webContents.id !== senderId) {
    spotlightWindow.webContents.send('language-sync', currentLanguage);
  }
});

ipcMain.on('sync-assistant-config', (event, config) => {
  if (dropletWindow && !dropletWindow.isDestroyed()) {
    dropletWindow.webContents.send('assistant-config-sync', config);
    const rawSize = config?.droplet_size || config?.scale_size;
    if (rawSize) {
      const s = Number(rawSize);
      if (!isNaN(s)) {
        dropletWindow.setSize(Math.max(120, s + 120), Math.max(140, s + 160));
        scheduleSaveWindowState();
      }
    }
  }
});

let glowWindow = null;

function createGlowWindow(initialBounds) {
  if (glowWindow && !glowWindow.isDestroyed()) return;
  const bounds = initialBounds || { x: 0, y: 0, width: 400, height: 300 };

  glowWindow = new BrowserWindow({
    x: bounds.x,
    y: bounds.y,
    width: bounds.width,
    height: bounds.height,
    frame: false,
    transparent: true,
    backgroundColor: '#00000000',
    alwaysOnTop: true,
    skipTaskbar: true,
    hasShadow: false,
    resizable: false,
    movable: false,
    focusable: false,
    show: false,
    webPreferences: {
      preload: path.join(__dirname, 'preload.cjs'),
      nodeIntegration: false,
      contextIsolation: true,
    }
  });

  glowWindow.setIgnoreMouseEvents(true);
  glowWindow.setAlwaysOnTop(true, 'screen-saver');
  const url = 'http://127.0.0.1:3000/#glow';
  glowWindow.loadURL(url);
  setupRetryLogic(glowWindow, url);
}

function resolveGlowDipBounds(rect) {
  if (!rect || typeof rect.width !== 'number' || typeof rect.height !== 'number') return null;
  if (rect.width < 50 || rect.height < 50) return null;
  const raw = {
    x: Math.round(rect.x || 0),
    y: Math.round(rect.y || 0),
    width: Math.round(rect.width),
    height: Math.round(rect.height),
  };
  try {
    if (typeof screen.screenToDipRect === 'function') {
      return screen.screenToDipRect(null, raw);
    }
  } catch {}
  return raw;
}

ipcMain.on('sync-agent-glow', (event, glowData) => {
  const dipBounds = glowData?.active ? resolveGlowDipBounds(glowData?.rect) : null;
  if (!dipBounds) {
    if (glowWindow && !glowWindow.isDestroyed()) {
      if (glowWindow.isVisible()) glowWindow.hide();
      glowWindow.webContents.send('agent-glow-sync', { active: false });
    }
    return;
  }

  if (!glowWindow || glowWindow.isDestroyed()) {
    createGlowWindow(dipBounds);
    glowWindow.once('ready-to-show', () => {
      if (!glowWindow || glowWindow.isDestroyed()) return;
      glowWindow.setBounds(dipBounds);
      glowWindow.showInactive();
      glowWindow.webContents.send('agent-glow-sync', { ...glowData, active: true });
    });
    return;
  }

  glowWindow.setBounds(dipBounds);
  if (!glowWindow.isVisible()) glowWindow.showInactive();
  glowWindow.webContents.send('agent-glow-sync', { ...glowData, active: true });
});

ipcMain.on('sync-agent-status', (event, statusData) => {
  if (dropletWindow && !dropletWindow.isDestroyed()) {
    dropletWindow.webContents.send('agent-status-sync', statusData);
  }
  const st = (statusData?.status || '').toLowerCase();
  if ((st === 'idle' || st === 'error' || statusData?.hideBubble) && glowWindow && !glowWindow.isDestroyed()) {
    if (glowWindow.isVisible()) glowWindow.hide();
    glowWindow.webContents.send('agent-glow-sync', { active: false });
  }
});

ipcMain.on('close-app', () => {
  if (spotlightWindow && !spotlightWindow.isDestroyed()) {
    spotlightWindow.hide();
  }
});

ipcMain.on('quit-app', () => {
  saveWindowStateNow();
  terminateAllServices();
  app.quit();
});

app.on('before-quit', () => {
  saveWindowStateNow();
  terminateAllServices();
});

// Async IPC Handlers
ipcMain.handle('select-directory', async () => {
  const res = await dialog.showOpenDialog(spotlightWindow, { properties: ['openDirectory'] });
  return (!res.canceled && res.filePaths.length > 0) ? res.filePaths[0] : null;
});

ipcMain.handle('select-file', async (event, filters) => {
  const res = await dialog.showOpenDialog(spotlightWindow, { properties: ['openFile'], filters: filters || [] });
  return (!res.canceled && res.filePaths.length > 0) ? res.filePaths[0] : null;
});

ipcMain.handle('capture-screen', async () => {
  const sources = await desktopCapturer.getSources({ types: ['screen'], thumbnailSize: { width: 1280, height: 720 } });
  if (!sources || sources.length === 0) return null;
  
  const primary = sources[0];
  return {
    dataUrl: primary.thumbnail.toDataURL(),
    sources: sources.map(s => ({ id: s.id, name: s.name }))
  };
});

ipcMain.on('open-path-in-explorer', (event, targetPath) => {
  if (!targetPath || typeof targetPath !== 'string') return;
  let clean = targetPath.trim();
  if (clean.startsWith('file:///')) {
    clean = decodeURIComponent(clean.replace(/^file:\/\/\//i, '')).replace(/\//g, path.sep);
  }
  const fs = require('fs');
  const resolved = path.resolve(clean);
  try {
    if (fs.existsSync(resolved) && fs.statSync(resolved).isFile()) {
      shell.showItemInFolder(resolved);
    } else {
      shell.openPath(resolved);
    }
  } catch (err) {
    console.error('[Electron] open-path-in-explorer error:', err);
  }
});

ipcMain.on('open-path-in-vscode', (event, targetPath) => {
  if (!targetPath || typeof targetPath !== 'string') return;
  try {
    spawn('code', [path.resolve(targetPath.trim())], { detached: true, stdio: 'ignore', shell: true }).unref();
  } catch (err) {
    console.error('[Electron] open-path-in-vscode error:', err);
  }
});

// App lifecycle
// Auto-grant microphone & media permissions in Electron
app.whenReady().then(() => {
  const { session } = require('electron');
  session.defaultSession.setPermissionRequestHandler((webContents, permission, callback) => {
    const allowedPermissions = ['media', 'audioCapture', 'mediaKeySystem', 'notifications'];
    if (allowedPermissions.includes(permission)) {
      callback(true);
    } else {
      callback(true); // Allow local desktop dev requests
    }
  });
});

app.whenReady().then(async () => {
  await ensureServicesRunning();
  setInterval(ensureServicesRunning, 5000);

  createSpotlightWindow();
  createDropletWindow();
  
  app.on('activate', () => {
    if (BrowserWindow.getAllWindows().length === 0) {
      createSpotlightWindow();
      createDropletWindow();
    }
  });
});

app.on('window-all-closed', () => {
  if (process.platform !== 'darwin') {
    app.quit();
  }
});
let calibrationWindow = null;

ipcMain.on('start-screen-calibration', () => {
  if (calibrationWindow && !calibrationWindow.isDestroyed()) {
    calibrationWindow.focus();
    return;
  }
  const primaryDisplay = screen.getPrimaryDisplay();
  const { width, height } = primaryDisplay.bounds;

  calibrationWindow = new BrowserWindow({
    x: 0,
    y: 0,
    width: width,
    height: height,
    frame: false,
    transparent: true,
    alwaysOnTop: true,
    skipTaskbar: true,
    hasShadow: false,
    resizable: false,
    webPreferences: {
      preload: path.join(__dirname, 'preload.cjs'),
      nodeIntegration: false,
      contextIsolation: true,
    }
  });

  calibrationWindow.loadURL('http://127.0.0.1:3000/#calibrate');
  calibrationWindow.setAlwaysOnTop(true, 'screen-saver');
});

let lastCalibrationTime = 0;
ipcMain.on('finish-screen-calibration', (event, result) => {
  const now = Date.now();
  if (now - lastCalibrationTime < 1500) {
    return;
  }
  lastCalibrationTime = now;

  if (calibrationWindow && !calibrationWindow.isDestroyed()) {
    calibrationWindow.close();
    calibrationWindow = null;
  }
  if (spotlightWindow && !spotlightWindow.isDestroyed()) {
    spotlightWindow.webContents.send('calibration-finished', result);
  }
  if (!dropletWindow || dropletWindow.isDestroyed()) {
    createDropletWindow();
  } else {
    dropletWindow.show();
  }
});
