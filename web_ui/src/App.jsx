import { APP_CONFIG } from './constants/config.js';
import CalibrationOverlay from './components/CalibrationOverlay.jsx';
import React, { useState, useEffect, useRef } from 'react';
import { useTaliGentSocket } from './hooks/useTaliGentSocket.js';
import HistorySidebar from './components/HistorySidebar.jsx';
import SettingsModal from './components/SettingsModal.jsx';
import AssistantStudioModal from './components/AssistantStudioModal.jsx';
import FloatingDropletCompanion from './components/FloatingDropletCompanion.jsx';
import SpotlightChatWindow from './components/SpotlightChatWindow.jsx';
import DropletDesktopView from './components/DropletDesktopView.jsx';
import ScreenGlowOverlay from './components/ScreenGlowOverlay.jsx';
import { useI18n } from './hooks/useI18n.js';
import { getTranslation } from './i18n/translations.js';
import { useTheme } from './context/ThemeContext.jsx';

function SpotlightApp() {
  const { t, setLanguage } = useI18n();
  const { themeId, syncProThemeAccess } = useTheme();
  const {
    isConnected,
    uiCommand,
    agentStatus,
    thoughts,
    messages,
    setMessages,
    activeThought,
    contextStats,
    capabilities,
    toggleCapability,
    securityScopes,
    updateSecurityScope,
    reasoningEnabled,
    setReasoningEnabled,
    modelEfforts,
    setModelEffort,
    setExtraRoots,
    updateContextSettings,
    autoReviewerEnabled,
    toggleAutoReviewer,
    activeWorkspace,
    setWorkspaceFolder,
    pendingPermission,
    watcherStatus,
    compactState,
    resolvePermission,
    savedSessions,
    saveSession,
    loadSession,
    deleteSession,
    autoSessionTitle,
    setAutoSessionTitle,
    selectNativeDirectory,
    toolsConfig,
    saveToolsConfig,
    integrationsConfig,
    comfyResolvedOutputDir,
    comfyTestResult,
    saveIntegrationsConfig,
    testComfyUIConnection,
    queuedGoals,
    setQueuedGoals,
    modelsList,
    favoriteModels,
    toggleFavoriteModel,
    activeModel,
    activeProvider,
    switchModel,
    updateProviderConfig,
    testProviderConnection,
    refreshModels,
    sendPrompt,
    steerGoal,
    sendScheduledImmediately,
    editScheduledGoal,
    cancelScheduledGoal,
    compactContext,
    cancelExecution,
    clearSession,
    shutdownSystem,
    calibrateScreen,
    whatsappStatus,
    sendWhatsAppCommand,
    proStatus,
    brainPackResult,
    installProBrainPack,
    customCharacterResult,
    importCustomCharacter,
    deleteCustomCharacter,
    openPathInExplorer,
    openPathInVsCode
  } = useTaliGentSocket();

  // In-app screen calibration overlay state
  const [isCalibrating, setIsCalibrating] = useState(false);

  useEffect(() => {
    let cleanup = null;
    if (window.electronAPI?.onCalibrationFinished) {
      cleanup = window.electronAPI.onCalibrationFinished((res) => {
        setIsCalibrating(false);
        if (res && res.is_calibrated) {
          let activeLang = APP_CONFIG.DEFAULT_LANGUAGE || 'en';
          try { activeLang = localStorage.getItem('taligent_language') || activeLang; } catch {}
          const msgText = getTranslation(activeLang, 'calibrationDoneMsg', {
            width: res.width,
            height: res.height,
            scale: res.dpi_scale || 1.0
          });
          setMessages(prev => [...prev, {
            id: Date.now().toString(),
            role: 'assistant',
            content: msgText,
            timestamp: new Date().toISOString()
          }]);
        }
      });
    }
    return () => {
      if (cleanup) cleanup();
    };
  }, []);

  // Modals & Drawers state
  const [isHistoryOpen, setIsHistoryOpen] = useState(false);
  const [isSettingsOpen, setIsSettingsOpen] = useState(false);
  const [isStudioOpen, setIsStudioOpen] = useState(false);

  // Live UI self-configuration commands triggered by taligent_self_control tool
  const lastUiCommandTsRef = useRef(0);
  useEffect(() => {
    if (!isConnected || !proStatus?.loaded) return;
    syncProThemeAccess(Boolean(proStatus?.features?.pro_themes || proStatus?.is_pro));
  }, [isConnected, proStatus?.loaded, proStatus?.is_pro, proStatus?.features?.pro_themes, syncProThemeAccess]);
  useEffect(() => {
    if (!uiCommand || !uiCommand.command) return;
    const cmdTs = uiCommand._ts || 0;
    if (cmdTs && cmdTs === lastUiCommandTsRef.current) return;
    lastUiCommandTsRef.current = cmdTs;

    if (uiCommand.command === 'set_language' && uiCommand.language && typeof setLanguage === 'function') {
      setLanguage(uiCommand.language);
    } else if (uiCommand.command === 'open_panel') {
      if (uiCommand.panel === 'settings') setIsSettingsOpen(true);
      else if (uiCommand.panel === 'history') setIsHistoryOpen(true);
      else if (uiCommand.panel === 'studio') setIsStudioOpen(true);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [uiCommand]);
  const [isSpotlightVisible, setIsSpotlightVisible] = useState(true);
  const [subfolders, setSubfolders] = useState([]);

  const [systemSettings, setSystemSettings] = useState(() => {
    try {
      const saved = localStorage.getItem('taligent_system_settings');
      if (saved) return JSON.parse(saved);
    } catch {
      // fallback
    }
    return {
      autoCompaction: true,
      compactionThreshold: 75,
      useSelectedModelForSummary: false,
      yoloMode: false,
      autoApproveFileEdit: false,
      manualConfirmSensitive: true
    };
  });

  const [activeSessionId, setActiveSessionId] = useState(() => `thread-${Date.now().toString(16)}-${Math.random().toString(16).slice(2, 6)}`);

  // Active Assistant Character & Soul state (Persisted in localStorage)
  const [activeAssistant, setActiveAssistant] = useState(() => {
    try {
      const saved = localStorage.getItem('taligent_active_assistant');
      if (saved) return JSON.parse(saved);
    } catch {
      // fallback
    }
    return {
      id: APP_CONFIG.DEFAULT_ASSISTANT.id,
      name: APP_CONFIG.DEFAULT_ASSISTANT.name,
      title: APP_CONFIG.DEFAULT_ASSISTANT.title,
      avatar_file: APP_CONFIG.DEFAULT_ASSISTANT.avatar_file,
      soul_id: APP_CONFIG.DEFAULT_ASSISTANT.soul_id,
      theme_color: APP_CONFIG.DEFAULT_ASSISTANT.theme_color,
      droplet_size: APP_CONFIG.DEFAULT_ASSISTANT.droplet_size
    };
  });

  // Providers configuration state matching data/providers.json
  const [providersConfig, setProvidersConfig] = useState({
    active_provider_id: 'lm_studio',
    auto_compact_context: true,
    providers: [
      {
        id: 'lm_studio',
        name: 'LM Studio Local',
        type: 'lm_studio',
        base_url: 'http://localhost:1234/v1',
        api_key: '',
        default_model: 'qwen3.5-27b-claude-4.6-opus-reasoning-distilled',
        is_active: true
      }
    ]
  });

  // Automatically persist active conversation to History whenever messages or workspace change
  useEffect(() => {
    if (!activeSessionId || messages.length === 0) return;

    const existing = savedSessions.find(s => s.id === activeSessionId);
    const firstUserMsg = messages.find(m => m.role === 'user');
    const firstUserText = firstUserMsg ? (firstUserMsg.content || firstUserMsg.text || '').trim().split('\n')[0] : '';
    const projectName = activeWorkspace ? activeWorkspace.split(/[/\\]/).filter(Boolean).pop() : null;

    const finalAutoTitle = autoSessionTitle
      ? (projectName ? `[${projectName}] ${autoSessionTitle}` : autoSessionTitle)
      : '';

    let sessionTitle = existing?.title || '';
    let isAutoTitled = Boolean(existing?.isAutoTitled);
    const titleLocked = Boolean(existing?.titleLocked);
    const isPlaceholderTitle = (
      !sessionTitle ||
      sessionTitle === 'محادثة جديدة' ||
      sessionTitle === t('refreshChat') ||
      sessionTitle === t('defaultSessionTitle') ||
      sessionTitle.startsWith('مشروع:') ||
      sessionTitle.startsWith('Project:') ||
      sessionTitle.startsWith('Projekt:')
    );

    if (!titleLocked && isPlaceholderTitle) {
      if (finalAutoTitle) {
        sessionTitle = finalAutoTitle;
        isAutoTitled = true;
      } else if (firstUserText) {
        sessionTitle = projectName
          ? `[${projectName}] ${firstUserText.slice(0, 34)}`
          : firstUserText.slice(0, 42);
      } else if (projectName) {
        sessionTitle = t('projectTitlePrefix', { name: projectName });
      } else {
        sessionTitle = t('defaultSessionTitle');
      }
    }

    const now = new Date();
    const formattedTime = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')} ${String(now.getHours()).padStart(2, '0')}:${String(now.getMinutes()).padStart(2, '0')}`;

    const sessionPayload = {
      id: activeSessionId,
      title: sessionTitle,
      isAutoTitled,
      titleLocked,
      section: existing?.section || 'Today',
      timestamp: existing?.timestamp || formattedTime,
      icon: activeWorkspace ? '📁' : '💬',
      category: activeWorkspace ? 'project' : 'general',
      workspace_root: activeWorkspace || null,
      subfolders: subfolders || [],
      messages: messages.map(m => ({
        id: m.id,
        role: m.role,
        text: m.content || m.text || '',
        thoughts: Array.isArray(m.thoughts) ? m.thoughts : [],
        actions: m.actions || [],
        time: m.timestamp || m.time || new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
      }))
    };

    saveSession(sessionPayload);
  }, [messages, activeSessionId, activeWorkspace, subfolders, saveSession, autoSessionTitle]);

  // Attached sub-folders are trusted workspace roots on the backend (no permission prompts inside them)
  useEffect(() => {
    if (typeof setExtraRoots === 'function') setExtraRoots(subfolders || []);
  }, [subfolders, setExtraRoots]);

  // Keep backend auto-compaction & threshold strictly in sync with Settings UI toggle
  useEffect(() => {
    if (typeof updateContextSettings === 'function') {
      updateContextSettings({
        autoCompaction: systemSettings?.autoCompaction !== false,
        compactionThreshold: Number(systemSettings?.compactionThreshold || 75),
      });
    }
  }, [systemSettings?.autoCompaction, systemSettings?.compactionThreshold, updateContextSettings]);

  const handleNewSessionRef = useRef(null);
  useEffect(() => {
    handleNewSessionRef.current = handleNewSession;
  });

  // Listen to Electron native droplet context-menu actions
  useEffect(() => {
    const unsubs = [];
    if (window.electronAPI?.onOpenAssistantStudio) {
      unsubs.push(window.electronAPI.onOpenAssistantStudio(() => setIsStudioOpen(true)));
    }
    if (window.electronAPI?.onOpenSettings) {
      unsubs.push(window.electronAPI.onOpenSettings(() => setIsSettingsOpen(true)));
    }
    if (window.electronAPI?.onNewChat) {
      unsubs.push(window.electronAPI.onNewChat(() => handleNewSessionRef.current && handleNewSessionRef.current()));
    }
    return () => unsubs.forEach(fn => { try { fn(); } catch {} });
  }, []);

  // Session Handlers
  const handleNewSession = () => {
    const newId = `thread-${Date.now().toString(16)}`;
    setAutoSessionTitle('');
    setActiveSessionId(newId);
    clearSession();
    setWorkspaceFolder(null);
    setSubfolders([]);
  };

  const handleSelectSession = (sessionOrId) => {
    const sId = typeof sessionOrId === 'string' ? sessionOrId : sessionOrId?.id;
    if (!sId) return;
    setAutoSessionTitle('');
    setActiveSessionId(sId);
    const target = typeof sessionOrId === 'object' && Array.isArray(sessionOrId.messages)
      ? sessionOrId 
      : savedSessions.find(s => s.id === sId);
    if (target) {
      loadSession(target);
      setSubfolders(Array.isArray(target.subfolders) ? target.subfolders : []);
    }
    setIsHistoryOpen(false);
  };

  const handleRenameSession = (sessionId, newTitle) => {
    const trimmed = String(newTitle || '').trim();
    if (!trimmed || !sessionId) return;
    const target = savedSessions.find(s => s.id === sessionId);
    if (!target) return;
    saveSession({
      ...target,
      title: trimmed,
      titleLocked: true,
      isAutoTitled: false
    });
    if (sessionId === activeSessionId) {
      setAutoSessionTitle('');
    }
  };

  // Start a brand-new Project Workspace session (clears current chat and binds chosen project directory)
  const handleNewProjectWorkspace = async () => {
    const folder = await selectNativeDirectory('project');
    if (folder) {
      const newId = `thread-${Date.now().toString(16)}`;
      const projectName = folder.split(/[/\\]/).filter(Boolean).pop() || 'Project';
      const now = new Date();
      const formattedTime = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')} ${String(now.getHours()).padStart(2, '0')}:${String(now.getMinutes()).padStart(2, '0')}`;

      setAutoSessionTitle('');
      clearSession();
      setActiveSessionId(newId);
      setWorkspaceFolder(folder);
      setSubfolders([]);

      saveSession({
        id: newId,
        title: t('projectTitlePrefix', { name: projectName }),
        section: 'Today',
        timestamp: formattedTime,
        icon: '📁',
        category: 'project',
        workspace_root: folder,
        subfolders: [],
        messages: []
      });
    }
  };

  const handleSaveProviders = (formDataOrConfig) => {
    if (!formDataOrConfig) return;
    if (typeof updateProviderConfig === 'function') {
      updateProviderConfig(formDataOrConfig);
    } else if (formDataOrConfig.modelName) {
      switchModel(formDataOrConfig.modelName);
    }
    try {
      localStorage.setItem('taligent_providers_config', JSON.stringify(formDataOrConfig));
    } catch {
      // ignore
    }
  };

  const handleSaveAssistant = (assistantData) => {
    setActiveAssistant(assistantData);
    try {
      localStorage.setItem('taligent_active_assistant', JSON.stringify(assistantData));
      if (window.electronAPI?.syncAssistantConfig) {
        window.electronAPI.syncAssistantConfig(assistantData);
      }
    } catch {
      // fallback
    }
  };

  const prevAgentStatusRef = useRef('idle');

  // Sync Agent Status & Final Response with Floating Droplet Companion (only on status transitions, NEVER per streamed token)
  useEffect(() => {
    if (!window.electronAPI?.syncAgentStatus) return;

    if (agentStatus === 'thinking' || agentStatus === 'executing') {
      if (prevAgentStatusRef.current !== agentStatus) {
        prevAgentStatusRef.current = agentStatus;
        window.electronAPI.syncAgentStatus({
          status: agentStatus,
          thought: agentStatus === 'thinking' ? t('analyzingRequest') : t('executingStep')
        });
      }
    } else if (agentStatus === 'idle' || agentStatus === 'error') {
      const wasActive = prevAgentStatusRef.current === 'thinking' || prevAgentStatusRef.current === 'executing';
      prevAgentStatusRef.current = 'idle';

      if (wasActive && messages.length > 0) {
        // Only inspect assistant messages belonging to the LATEST user turn
        let lastUserIdx = -1;
        for (let i = messages.length - 1; i >= 0; i--) {
          if (messages[i]?.role === 'user') {
            lastUserIdx = i;
            break;
          }
        }
        const currentTurnAssistantMsgs = messages
          .slice(lastUserIdx + 1)
          .filter(m => m.role === 'assistant' && m.content?.trim());
        const lastMsg = currentTurnAssistantMsgs.length > 0
          ? currentTurnAssistantMsgs[currentTurnAssistantMsgs.length - 1]
          : null;
        const lastResponse = lastMsg ? lastMsg.content.trim() : '';

        // Never repeat cancellation notices ("🛑 تم إلغاء المهمة") in the mascot bubble
        if (lastResponse && !lastResponse.startsWith('🛑') && !lastResponse.includes('تم إلغاء المهمة')) {
          window.electronAPI.syncAgentStatus({
            status: 'idle',
            response: lastResponse.length > 200 ? lastResponse.slice(0, 197) + '...' : lastResponse
          });
        } else {
          window.electronAPI.syncAgentStatus({ status: 'idle', hideBubble: true });
        }
      } else {
        window.electronAPI.syncAgentStatus({ status: 'idle', hideBubble: true });
      }
    }
  }, [agentStatus, messages]);

  const handleSendMessage = async (text, files = [], imagePayload = null) => {
    let promptText = text ? text.trim() : '';
    if (files && files.length > 0) {
      const attachmentDescs = await Promise.all(files.map(async (f) => {
        const pathInfo = f.path ? ` | Path: ${f.path}` : '';
        let snippet = '';
        if (f.size <= 25 * 1024 && /\.(json|txt|md|py|js|jsx|csv)$/i.test(f.name || '')) {
          try {
            const raw = await f.text();
            snippet = `\n\`\`\`\n${raw.slice(0, 6000)}\n\`\`\``;
          } catch {}
        }
        return `- ${f.name} (${Math.round(f.size / 1024)} KB)${pathInfo}${snippet}`;
      }));
      const attachBlock = `[${t('attachmentsTag')}\n${attachmentDescs.join('\n')}]`;
      promptText = promptText ? `${promptText}\n\n${attachBlock}` : attachBlock;
    }
    if (!promptText && !imagePayload) return;
    if (promptText.startsWith('/calibrate')) {
      calibrateScreen();
      return;
    }
    sendPrompt(promptText, activeSessionId, imagePayload);
  };

  const handleEditMessage = (msg, newText, msgIndex) => {
    if (!newText || !newText.trim()) return;
    if (typeof msgIndex === 'number' && msgIndex >= 0) {
      setMessages(prev => prev.slice(0, msgIndex));
    }
    sendPrompt(newText.trim(), activeSessionId);
  };

  const handleRetryMessage = (msg) => {
    if (!msg) return;
    if (msg.role === 'user') {
      const txt = typeof msg.content === 'string' ? msg.content.trim() : '';
      if (txt) sendPrompt(txt, activeSessionId);
    } else {
      const lastUser = [...messages].reverse().find(m => m.role === 'user' && m.content?.trim());
      if (lastUser) {
        sendPrompt(lastUser.content.trim(), activeSessionId);
      }
    }
  };

  const handleReplyMessage = (msg) => {
    if (!msg) return;
    const raw = typeof msg.content === 'string' ? msg.content.trim() : '';
    const quote = raw.length > 120 ? raw.slice(0, 120) + '...' : raw;
    try {
      window.dispatchEvent(new CustomEvent('taligent:populate-input', { detail: { text: `> ${quote}\n\n` } }));
    } catch {}
  };

  // Workspace actions (bind/change folder on current session)
  const handleSelectProjectFolder = async () => {
    const folder = await selectNativeDirectory('bind');
    if (folder) {
      setWorkspaceFolder(folder);
      setSubfolders([]);
    }
  };

  const handleAddSubfolder = async () => {
    const sub = await selectNativeDirectory('subfolder');
    if (sub && !subfolders.includes(sub)) {
      setSubfolders(prev => [...prev, sub]);
    }
  };

  const handleRemoveSubfolder = (sub) => {
    setSubfolders(prev => prev.filter(s => s !== sub));
  };

  const handleExportChat = () => {
    const sessionObj = {
      id: activeSessionId,
      timestamp: new Date().toISOString(),
      workspace_root: activeWorkspace,
      active_provider: activeProvider,
      active_model: activeModel,
      messages: messages.map(m => ({
        id: m.id,
        role: m.role,
        text: m.content !== undefined ? m.content : (m.text || ''),
        thoughts: Array.isArray(m.thoughts) ? m.thoughts : [],
        actions: Array.isArray(m.actions) ? m.actions.map(a => ({
          name: a.name,
          args: a.args,
          status: a.status,
          output: a.output
        })) : [],
        isSteer: Boolean(m.isSteer),
        scheduled: Boolean(m.scheduled),
        time: m.timestamp || m.time || ''
      })),
      thoughts_log: Array.isArray(thoughts) ? thoughts : []
    };
    const blob = new Blob([JSON.stringify(sessionObj, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `chat_${activeSessionId}_${Date.now()}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleImportChat = async () => {
    if (window.electronAPI?.selectFile) {
      const filePath = await window.electronAPI.selectFile([
        { name: 'JSON Chat Files', extensions: ['json'] }
      ]);
      if (filePath) {
        // Read file if needed or trigger backend load
      }
    }
  };

  // Dedicated window view for the Desktop Droplet Mascot in Electron
  // Dedicated full-screen Calibration route
  if (window.location.hash === '#calibrate') {
    return (
      <CalibrationOverlay 
        onComplete={(res) => {
          if (window.electronAPI?.finishScreenCalibration) {
            window.electronAPI.finishScreenCalibration(res);
          }
        }}
        onCancel={() => {
          if (window.electronAPI?.finishScreenCalibration) {
            window.electronAPI.finishScreenCalibration({ is_calibrated: false });
          }
        }}
      />
    );
  }

  if (window.location.hash === '#droplet') {
    return <DropletDesktopView />;
  }

  const isElectron = typeof window !== 'undefined' && Boolean(window.electronAPI || (window.require && window.require('electron')));

  useEffect(() => {
    if (isElectron || window.location.hash === '#droplet' || window.location.hash === '#spotlight') {
      document.documentElement.classList.add('transparent-window');
      document.body.classList.add('transparent-window');
      const rootEl = document.getElementById('root');
      if (rootEl) rootEl.classList.add('transparent-window');
    }
  }, [isElectron]);

  return (
    <div className={`min-h-screen flex items-center justify-center p-2 text-textMain relative overflow-hidden ${
      isElectron ? 'bg-transparent !p-0 w-full h-screen' 
        : (themeId === 'gelly-glass-light'
            ? 'bg-gradient-to-br from-cyan-100 via-sky-100 to-fuchsia-100 p-4'
            : themeId === 'glass-morphism-light'
              ? 'bg-gradient-to-br from-slate-200 via-sky-100 to-indigo-100 p-4'
              : 'bg-[#08070d] p-4')
    }`}>
      
      {/* Background ambient neon glow (web browser only) */}
      {!isElectron && (
        <div style={{ backgroundColor: "var(--color-brand-glow)" }} className="absolute top-1/4 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[600px] h-[300px] blur-[140px] pointer-events-none rounded-full"></div>
      )}

      {/* Primary Spotlight Chat Window (Matches Python UI 1:1) */}
      {isSpotlightVisible && (
        <div className="w-full h-full flex items-center justify-center z-10 animate-in fade-in zoom-in-95 duration-200">
          <SpotlightChatWindow 
            sessionTitle={savedSessions.find(s => s.id === activeSessionId)?.title || autoSessionTitle || (messages.length > 0 ? ((messages[0].content || messages[0].text || '').slice(0, 45)) : '')}
            messages={messages}
            onSendMessage={handleSendMessage}
            onEditMessage={handleEditMessage}
            onRetryMessage={handleRetryMessage}
            onReplyMessage={handleReplyMessage}
            onSendScheduledImmediately={sendScheduledImmediately}
            onEditScheduledGoal={editScheduledGoal}
            onCancelScheduledGoal={cancelScheduledGoal}
            activeModel={activeModel}
            activeProvider={activeProvider}
            onSelectModel={switchModel}
            availableModels={modelsList}
            favoriteModels={favoriteModels}
            onToggleFavoriteModel={toggleFavoriteModel}
            onRefreshModels={refreshModels}
            reasoningEnabled={reasoningEnabled}
            onToggleReasoning={setReasoningEnabled}
            modelEfforts={modelEfforts}
            onSetModelEffort={setModelEffort}
            isThinking={agentStatus === 'thinking'}
            isExecuting={agentStatus === 'executing'}
            watcherStatus={watcherStatus}
            compactState={compactState}
            onStopExecution={cancelExecution}
            onSteer={steerGoal}
            thoughts={typeof activeThought === 'string' ? activeThought : (activeThought?.content || '')}
            contextUsage={{ 
              used: (messages && messages.length > 0) ? (contextStats.currentTokens || 0) : 0, 
              total: contextStats.limitTokens || 128000 
            }}
            capabilities={capabilities}
            onToggleCapability={toggleCapability}
            securityScopes={securityScopes}
            onToggleSecurityScope={(key) => updateSecurityScope({ [key]: !securityScopes[key] })}
            autoReviewerEnabled={autoReviewerEnabled}
            onToggleAutoReviewer={toggleAutoReviewer}
            toolsConfig={toolsConfig}
            onSaveToolsConfig={saveToolsConfig}
            pendingPermission={pendingPermission}
            onResolvePermission={resolvePermission}
            workspacePath={activeWorkspace}
            subfolders={subfolders}
            onSelectProjectFolder={handleSelectProjectFolder}
            onAddSubfolder={handleAddSubfolder}
            onRemoveSubfolder={handleRemoveSubfolder}
            onSwitchToGeneral={() => { setWorkspaceFolder(null); setSubfolders([]); }}
            onOpenExplorer={(p) => openPathInExplorer(p || activeWorkspace)}
            onOpenVsCode={(p) => openPathInVsCode(p || activeWorkspace)}
            onNewProjectWorkspace={handleNewProjectWorkspace}
            onStartGeneralChat={() => { 
              handleNewSession();
            }}
            onExportChat={handleExportChat}
            onImportChat={handleImportChat}
            onOpenAssistantStudio={() => setIsStudioOpen(true)}
            onMinimize={() => {
              if (window.electronAPI?.hideSpotlight) {
                window.electronAPI.hideSpotlight();
              } else {
                setIsSpotlightVisible(false);
              }
            }}
            onMaximize={() => {
              if (window.electronAPI?.maximizeSpotlight) {
                window.electronAPI.maximizeSpotlight();
              }
            }}
            onClose={() => {
              shutdownSystem();
              if (window.electronAPI?.quitApp) {
                window.electronAPI.quitApp();
              } else {
                setIsSpotlightVisible(false);
              }
            }}
            onToggleHistory={() => setIsHistoryOpen(prev => !prev)}
            onToggleSettings={() => setIsSettingsOpen(true)}
            onCompressContext={compactContext}
            onClearChat={clearSession}
            onCalibrateScreen={() => {
              if (window.electronAPI?.startScreenCalibration) {
                window.electronAPI.startScreenCalibration();
              } else {
                setIsCalibrating(true);
              }
            }}
            isConnected={isConnected}
            isHistoryOpen={isHistoryOpen}
            onCloseHistory={() => setIsHistoryOpen(false)}
            savedSessions={savedSessions}
            activeSessionId={activeSessionId}
            onSelectSession={handleSelectSession}
            onNewSession={() => {
              handleNewSession();
              setIsHistoryOpen(false);
            }}
            onDeleteSession={deleteSession}
            onRenameSession={handleRenameSession}
          />
        </div>
      )}



      {/* Settings Modal (Providers & Connections) */}
      <SettingsModal 
        isOpen={isSettingsOpen}
        onClose={() => setIsSettingsOpen(false)}
        providersConfig={providersConfig}
        settings={systemSettings}
        onTestConnection={testProviderConnection}
        whatsappStatus={whatsappStatus}
        onWhatsAppCommand={sendWhatsAppCommand}
        proStatus={proStatus}
        brainPackResult={brainPackResult}
        onInstallBrainPack={installProBrainPack}
        integrationsConfig={integrationsConfig}
        comfyResolvedOutputDir={comfyResolvedOutputDir}
        comfyTestResult={comfyTestResult}
        onSaveIntegrations={saveIntegrationsConfig}
        onTestComfyUI={testComfyUIConnection}
        onOpenExplorer={openPathInExplorer}
        isBackendConnected={isConnected}
        onSave={(newCfg) => {
          handleSaveProviders(newCfg);
          setSystemSettings(newCfg);
        }}
        onSaveSettings={(newCfg) => {
          handleSaveProviders(newCfg);
          setSystemSettings(newCfg);
        }}
      />

      {/* Assistant Studio & Theme Palette Modal */}
      <AssistantStudioModal 
        isOpen={isStudioOpen}
        onClose={() => setIsStudioOpen(false)}
        activeAssistant={activeAssistant}
        onSaveAssistant={handleSaveAssistant}
        proStatus={proStatus}
        isBackendConnected={isConnected}
        customCharacterResult={customCharacterResult}
        onImportCustomCharacter={importCustomCharacter}
        onDeleteCustomCharacter={deleteCustomCharacter}
      />

      {/* Floating Droplet Companion for Browser Mode */}
      {!isElectron && (
        <FloatingDropletCompanion 
          activeAssistant={activeAssistant}
          agentStatus={agentStatus}
          activeThought={isSpotlightVisible ? null : activeThought}
          onToggleSpotlight={() => setIsSpotlightVisible(prev => !prev)}
          onOpenStudio={() => setIsStudioOpen(true)}
        />
      )}

      {/* Developer Signature Footer (Browser only) */}
      {!isElectron && (
        <footer className="fixed bottom-2 left-1/2 -translate-x-1/2 text-[11px] text-slate-500/60 pointer-events-none select-none tracking-wider">
          © 2026 TaliGent By : <span className="font-semibold text-slate-400">SAFI</span> — Autonomous AI Agent System
        </footer>
      )}

    </div>
  );
}

function App() {
  if (typeof window !== 'undefined') {
    if (window.location.hash === '#calibrate') {
      return (
        <CalibrationOverlay 
          onComplete={(res) => {
            if (window.electronAPI?.finishScreenCalibration) {
              window.electronAPI.finishScreenCalibration(res);
            }
          }}
          onCancel={() => {
            if (window.electronAPI?.finishScreenCalibration) {
              window.electronAPI.finishScreenCalibration({ is_calibrated: false });
            }
          }}
        />
      );
    }

    if (window.location.hash === '#droplet') {
      return <DropletDesktopView />;
    }

    if (window.location.hash === '#glow') {
      return <ScreenGlowOverlay />;
    }
  }

  return <SpotlightApp />;
}

export default App;
