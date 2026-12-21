import ActionGlowToast from './spotlight/ActionGlowToast.jsx';
import HistorySidebar from './HistorySidebar.jsx';
import DeveloperInfoModal from './spotlight/DeveloperInfoModal.jsx';
import React, { useState } from 'react';
import SpotlightHeader from './spotlight/SpotlightHeader.jsx';
import WorkspaceChipsBar from './spotlight/WorkspaceChipsBar.jsx';
import ContextBar from './spotlight/ContextBar.jsx';
import WelcomeState from './spotlight/WelcomeState.jsx';
import MessageFeed from './spotlight/MessageFeed.jsx';
import SpotlightInputBar from './spotlight/SpotlightInputBar.jsx';
import ExitConfirmBanner from './spotlight/ExitConfirmBanner.jsx';
import PermissionBanner from './spotlight/PermissionBanner.jsx';
import { useI18n } from '../hooks/useI18n.js';

export default function SpotlightChatWindow({
  sessionTitle = "",
  messages = [],
  onSendMessage,
  activeModel,
  activeProvider = 'LM Studio Local',
  onSelectModel,
  availableModels = [],
  favoriteModels = [],
  onToggleFavoriteModel,
  onRefreshModels,
  reasoningEnabled,
  onToggleReasoning,
  modelEfforts,
  onSetModelEffort,
  isThinking = false,
  isExecuting = false,
  watcherStatus = null,
  compactState = null,
  thoughts = '',
  contextUsage = { used: 0, total: 128000 },
  capabilities = {},
  onToggleCapability,
  securityScopes = {},
  onToggleSecurityScope,
  autoReviewerEnabled = false,
  onToggleAutoReviewer,
  toolsConfig = {},
  onSaveToolsConfig,
  pendingPermission = null,
  onResolvePermission,
  onMinimize,
  onMaximize,
  onClose,
  onStopExecution,
  onSteer,
  onToggleHistory,
  isHistoryOpen = false,
  onCloseHistory,
  savedSessions = [],
  activeSessionId,
  onSelectSession,
  onNewSession,
  onDeleteSession,
  onRenameSession,
  onToggleSettings,
  onCompressContext,
  onClearChat,
  onCalibrateScreen,
  onRetryMessage,
  onReplyMessage,
  onEditMessage,
  onSendScheduledImmediately,
  onEditScheduledGoal,
  onCancelScheduledGoal,
  workspacePath = null,
  subfolders = [],
  onSelectProjectFolder,
  onAddSubfolder,
  onRemoveSubfolder,
  onSwitchToGeneral,
  onOpenExplorer,
  onNewProjectWorkspace,
  onStartGeneralChat,
  onExportChat,
  onImportChat,
  onOpenAssistantStudio,
  isConnected = false
}) {
  const { t } = useI18n();
  const [isPinned, setIsPinned] = useState(() => {
    try {
      const saved = localStorage.getItem('taligent_spotlight_pinned');
      if (saved !== null) return saved === 'true';
    } catch {}
    return true;
  });
  const [isMaximized, setIsMaximized] = useState(false);

  // Sync initial always-on-top pin state with Electron immediately on mount
  React.useEffect(() => {
    if (window.electronAPI?.setAlwaysOnTop) {
      window.electronAPI.setAlwaysOnTop(isPinned);
    }
  }, [isPinned]);

  React.useEffect(() => {
    let cleanup = null;
    if (window.electronAPI?.onSpotlightMaximizedState) {
      cleanup = window.electronAPI.onSpotlightMaximizedState((maxState) => {
        setIsMaximized(maxState);
      });
    }
    return () => {
      if (cleanup) cleanup();
    };
  }, []);
  const [isExitBannerOpen, setIsExitBannerOpen] = useState(false);
  const [isDevInfoOpen, setIsDevInfoOpen] = useState(false);
  const [devModeEnabled, setDevModeEnabled] = useState(() => {
    try {
      return localStorage.getItem('taligent_dev_mode') === 'true';
    } catch {
      return false;
    }
  });

  const handleToggleDevMode = () => {
    setDevModeEnabled(prev => {
      const next = !prev;
      try {
        localStorage.setItem('taligent_dev_mode', next ? 'true' : 'false');
      } catch {}
      return next;
    });
  };

  const handleToggleDevTools = () => {
    if (window.electronAPI?.toggleDevTools) {
      window.electronAPI.toggleDevTools();
    } else {
      console.log('[DevMode] DevTools toggled in browser context');
    }
  };
  const [hudToast, setHudToast] = useState({ visible: false, message: '', type: 'info', enabled: false });
  const toastTimerRef = React.useRef(null);

  const showHudToast = React.useCallback((message, type = 'info', enabled = true) => {
    if (toastTimerRef.current) clearTimeout(toastTimerRef.current);
    setHudToast({ visible: true, message, type, enabled });
    toastTimerRef.current = setTimeout(() => {
      setHudToast(prev => ({ ...prev, visible: false }));
    }, 2400);
  }, []);

  const handleToggleCapabilityWithFeedback = React.useCallback((cap) => {
    if (onToggleCapability) onToggleCapability(cap);
    const nextState = !capabilities?.[cap];
    if (cap === 'vision') {
      showHudToast(t(nextState ? 'visionEnabledToast' : 'visionDisabledToast'), 'vision', nextState);
    } else if (cap === 'mouse') {
      showHudToast(t(nextState ? 'mouseEnabledToast' : 'mouseDisabledToast'), 'mouse', nextState);
    } else {
      showHudToast(`${cap}: ${t(nextState ? 'enabledWord' : 'disabledWord')}`, 'info', nextState);
    }
  }, [capabilities, onToggleCapability, showHudToast, t]);

  const handleTogglePin = () => {
    setIsPinned(prev => {
      const next = !prev;
      try { localStorage.setItem('taligent_spotlight_pinned', String(next)); } catch {}
      if (window.electronAPI?.setAlwaysOnTop) {
        window.electronAPI.setAlwaysOnTop(next);
      }
      return next;
    });
  };

  const handleCalibrateScreenWithFeedback = React.useCallback(() => {
    showHudToast(t('startingCalibrationToast'), 'info', true);
    if (onCalibrateScreen) {
      onCalibrateScreen();
    }
  }, [onCalibrateScreen, showHudToast, t]);
  const handleConfirmQuit = () => {
    if (window.electronAPI?.quitApp) {
      window.electronAPI.quitApp();
    } else if (onClose) {
      onClose();
    }
  };

  return (
    <div className={`relative win7-glass win7-window-active flex flex-col overflow-hidden text-slate-100 font-sans transition-all duration-150 w-full h-full ${isMaximized ? "rounded-none border-none shadow-none !clip-path-none" : "rounded-2xl"}`}>
      
      {/* 1. Window Header (Draggable, Pin, Controls, Language Switcher, 5-Item New Chat Menu) */}
      <SpotlightHeader 
        sessionTitle={sessionTitle}
        activeModel={activeModel}
        devModeEnabled={devModeEnabled}
        onToggleDevTools={handleToggleDevTools}
        onToggleHistory={onToggleHistory}
        onToggleSettings={onToggleSettings}
        onOpenDeveloperInfo={() => setIsDevInfoOpen(true)}
        isThinking={isThinking}
        isExecuting={isExecuting}
        isPinned={isPinned}
        onTogglePin={handleTogglePin}
        onMinimize={onMinimize}
        onMaximize={onMaximize}
        onRequestClose={() => setIsExitBannerOpen(true)}
        onNewProjectWorkspace={onNewProjectWorkspace}
        onStartGeneralChat={onStartGeneralChat}
        onExportChat={onExportChat}
        onImportChat={onImportChat}
        onOpenAssistantStudio={onOpenAssistantStudio}
      />
{/* 3. Exit Confirmation Banner (When clicking close) */}
      <ActionGlowToast toast={hudToast} />

      <ExitConfirmBanner 
        isOpen={isExitBannerOpen}
        onConfirmQuit={handleConfirmQuit}
        onCancel={() => setIsExitBannerOpen(false)}
      />

      {/* History Sidebar Drawer (Contained exactly within Spotlight Window) */}
      <HistorySidebar 
        isOpen={isHistoryOpen}
        onClose={onCloseHistory}
        sessions={savedSessions}
        activeSessionId={activeSessionId}
        onSelectSession={onSelectSession}
        onNewSession={onNewSession}
        onNewProjectWorkspace={() => {
          if (onCloseHistory) onCloseHistory();
          if (onNewProjectWorkspace) onNewProjectWorkspace();
        }}
        onDeleteSession={onDeleteSession}
        onRenameSession={onRenameSession}
      />

      {/* Developer Info Modal */}
      <DeveloperInfoModal 
        isOpen={isDevInfoOpen}
        onClose={() => setIsDevInfoOpen(false)}
        backendStatus={isConnected ? 'connected' : 'disconnected'}
        activeModel={activeModel}
        devModeEnabled={devModeEnabled}
        onToggleDevMode={handleToggleDevMode}
      />
      {/* 4. Smart Permission Request Banner */}
      <PermissionBanner 
        pendingPermission={pendingPermission}
        onResolvePermission={onResolvePermission}
      />

      {/* 5. Context Compaction Bar */}
      <ContextBar 
        contextUsage={contextUsage}
        compactState={compactState}
        onCompressContext={onCompressContext}
      />

      {/* 6. Center Body Area - Surrounded by an elegant frosted glass card container identical to the input box */}
      <div className="flex-1 p-3 overflow-hidden flex flex-col min-h-0">
        <div 
          style={{ boxShadow: '0 8px 32px rgba(0,0,0,0.45)' }}
          className="taligent-chat-well flex-1 w-full rounded-3xl bg-[#090d16]/90 border border-white/10 overflow-y-auto custom-scrollbar relative flex flex-col"
        >
          {messages.length === 0 ? (
            <WelcomeState key="welcome-state" onSelectSuggestion={(text) => onSendMessage && onSendMessage(text)} />
          ) : (
            <MessageFeed 
              key="chat-feed"
              messages={messages}
              isThinking={isThinking}
              isExecuting={isExecuting}
              watcherStatus={watcherStatus}
              onStopExecution={onStopExecution}
              thoughts={thoughts}
              onRetryMessage={onRetryMessage}
              onReplyMessage={onReplyMessage}
              onEditMessage={onEditMessage}
              onSendMessage={onSendMessage}
              onSendScheduledImmediately={onSendScheduledImmediately}
              onEditScheduledGoal={onEditScheduledGoal}
              onCancelScheduledGoal={onCancelScheduledGoal}
            />
          )}
        </div>
      </div>

      {/* 2. Workspace Chips & Folders Bar (Matches Python UI 1:1) */}
      <WorkspaceChipsBar 
        workspacePath={workspacePath}
        subfolders={subfolders}
        activeProvider={activeProvider}
        onSelectProjectFolder={onSelectProjectFolder}
        onAddSubfolder={onAddSubfolder}
        onRemoveSubfolder={onRemoveSubfolder}
        onSwitchToGeneral={onSwitchToGeneral}
        onOpenExplorer={onOpenExplorer}
      />

      

      {/* 7. Bottom Input Bar with Real Tool Functions */}
      <SpotlightInputBar 
        onSendMessage={onSendMessage}
        onSteer={onSteer}
        activeModel={activeModel}
        activeProvider={activeProvider}
        onSelectModel={onSelectModel}
        availableModels={availableModels}
        favoriteModels={favoriteModels}
        onToggleFavoriteModel={onToggleFavoriteModel}
        onRefreshModels={onRefreshModels}
        reasoningEnabled={reasoningEnabled}
        onToggleReasoning={onToggleReasoning}
        modelEfforts={modelEfforts}
        onSetModelEffort={onSetModelEffort}
        capabilities={capabilities}
        onToggleCapability={handleToggleCapabilityWithFeedback}
        securityScopes={securityScopes}
        onToggleSecurityScope={onToggleSecurityScope}
        autoReviewerEnabled={autoReviewerEnabled}
        onToggleAutoReviewer={onToggleAutoReviewer}
        toolsConfig={toolsConfig}
        onSaveToolsConfig={onSaveToolsConfig}
        onSelectProjectFolder={onSelectProjectFolder}
        onClearChat={onClearChat}
        onOpenSettings={devModeEnabled ? onToggleSettings : undefined}
        onCalibrateScreen={handleCalibrateScreenWithFeedback}
        isThinking={isThinking}
        isExecuting={isExecuting}
        onStopExecution={onStopExecution}
        isConnected={isConnected}
      />

    </div>
  );
}