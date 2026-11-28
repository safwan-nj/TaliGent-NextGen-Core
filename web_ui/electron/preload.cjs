const { contextBridge, ipcRenderer } = require('electron');

contextBridge.exposeInMainWorld('electronAPI', {
  // Spotlight controls
  toggleDevTools: () => ipcRenderer.send('toggle-dev-tools'),
  toggleSpotlight: () => ipcRenderer.send('toggle-spotlight'),
  showSpotlight: () => ipcRenderer.send('show-spotlight'),
  hideSpotlight: () => ipcRenderer.send('hide-spotlight'),
  maximizeSpotlight: () => ipcRenderer.send('maximize-spotlight'),
  startSpotlightDrag: () => ipcRenderer.send('start-spotlight-drag'),
  dragSpotlight: () => ipcRenderer.send('drag-spotlight'),
  endSpotlightDrag: () => ipcRenderer.send('end-spotlight-drag'),

  // Window management
  setAlwaysOnTop: (isAlwaysOnTop) => ipcRenderer.send('set-always-on-top', isAlwaysOnTop),
  setSpotlightOpacity: (opacity) => ipcRenderer.send('set-spotlight-opacity', opacity),
  setDropletAlwaysOnTop: (isAlwaysOnTop) => ipcRenderer.send('set-droplet-always-on-top', isAlwaysOnTop),
  onSpotlightMaximizedState: (callback) => {
    const handler = (event, isMax) => callback(isMax);
    ipcRenderer.on('spotlight-maximized-state', handler);
    return () => ipcRenderer.removeListener('spotlight-maximized-state', handler);
  },
  resizeDroplet: (data) => ipcRenderer.send('resize-droplet', data),
  moveDroplet: (data) => ipcRenderer.send('move-droplet', data),
  setDropletIgnoreMouseEvents: (ignore, options) => ipcRenderer.send('set-droplet-ignore-mouse-events', { ignore, options }),

  // App lifecycle
  closeApp: () => ipcRenderer.send('close-app'),
  quitApp: () => ipcRenderer.send('quit-app'),
  showDropletContextMenu: () => ipcRenderer.send('show-droplet-context-menu'),
  onOpenAssistantStudio: (cb) => {
    const h = () => cb();
    ipcRenderer.on('open-assistant-studio', h);
    return () => ipcRenderer.removeListener('open-assistant-studio', h);
  },
  onOpenSettings: (cb) => {
    const h = () => cb();
    ipcRenderer.on('open-settings', h);
    return () => ipcRenderer.removeListener('open-settings', h);
  },
  onNewChat: (cb) => {
    const h = () => cb();
    ipcRenderer.on('new-chat', h);
    return () => ipcRenderer.removeListener('new-chat', h);
  },

    // Language sync
  syncLanguage: (lang) => ipcRenderer.send('sync-language', lang),
  onLanguageSync: (callback) => {
    const handler = (event, lang) => callback(lang);
    ipcRenderer.on('language-sync', handler);
    return () => ipcRenderer.removeListener('language-sync', handler);
  },

  // Calibration window
  startScreenCalibration: () => ipcRenderer.send('start-screen-calibration'),
  finishScreenCalibration: (result) => ipcRenderer.send('finish-screen-calibration', result),
  onCalibrationFinished: (callback) => {
    const handler = (event, res) => callback(res);
    ipcRenderer.on('calibration-finished', handler);
    return () => ipcRenderer.removeListener('calibration-finished', handler);
  },

  // Assistant config sync
  syncAssistantConfig: (config) => ipcRenderer.send('sync-assistant-config', config),
  onAssistantConfigSync: (callback) => {
    const handler = (event, config) => callback(config);
    ipcRenderer.on('assistant-config-sync', handler);
    return () => ipcRenderer.removeListener('assistant-config-sync', handler);
  },

  // Agent Status & Thought Sync
  syncAgentStatus: (statusData) => ipcRenderer.send('sync-agent-status', statusData),
  onAgentStatusSync: (callback) => {
    const handler = (event, statusData) => callback(statusData);
    ipcRenderer.on('agent-status-sync', handler);
    return () => ipcRenderer.removeListener('agent-status-sync', handler);
  },

  // Screen Glow Sync
  syncAgentGlow: (glowData) => ipcRenderer.send('sync-agent-glow', glowData),
  onAgentGlowSync: (callback) => {
    const handler = (event, glowData) => callback(glowData);
    ipcRenderer.on('agent-glow-sync', handler);
    return () => ipcRenderer.removeListener('agent-glow-sync', handler);
  },

  // Native File dialogs and screen capture
  selectDirectory: async () => await ipcRenderer.invoke('select-directory'),
  selectFile: async (filters) => await ipcRenderer.invoke('select-file', filters),
  captureScreen: async () => await ipcRenderer.invoke('capture-screen'),
  openPathInExplorer: (p) => ipcRenderer.send('open-path-in-explorer', p),
  openPathInVsCode: (p) => ipcRenderer.send('open-path-in-vscode', p)
});
