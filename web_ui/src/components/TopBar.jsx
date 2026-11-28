import React, { useState } from 'react';
import { FiMessageSquare, FiFolder, FiRefreshCw, FiSun, FiMoon, FiDroplet, FiSettings, FiTrash2, FiChevronDown, FiX } from 'react-icons/fi';
import { Button, Dropdown, Badge } from '../safigrid/components';
import { useTheme } from '../context/ThemeContext';
import { useI18n } from '../hooks/useI18n.js';

const TopBar = ({
  isConnected,
  agentStatus,
  activeModel,
  modelsList,
  onSelectModel,
  onRefreshModels,
  onToggleSidebar,
  onOpenSettings,
  onOpenStudio,
  onClearChat,
  workspaceMode,
  onToggleWorkspaceMode,
  workspacePath,
  onChangeWorkspacePath
}) => {
  const { dark, toggle, brandColor } = useTheme();
  const { t } = useI18n();
  const [modelDropdownOpen, setModelDropdownOpen] = useState(false);

  // Workspace mode toggle handler
  const handleWorkspaceToggle = (mode) => {
    if (mode !== workspaceMode) {
      onToggleWorkspaceMode(mode);
    }
  };

  return (
    <header className="w-full h-14 bg-surface/85 dark:bg-slate-900/85 backdrop-blur-xl border-b border-borderLight dark:border-white/10 flex items-center justify-between px-4 sticky top-0 z-30 shadow-sm">
      {/* Left Side: History + Branding + Workspace Toggle */}
      <div className="flex items-center gap-3 min-w-0 flex-1">
        {/* History/Sidebar Toggle Button */}
        <Button
          variant="ghost"
          size="icon"
          onClick={onToggleSidebar}
          className="rounded-2xl hover:bg-surface/50 dark:hover:bg-white/5 transition-colors"
          aria-label="Toggle history sidebar"
        >
          <FiMessageSquare className="w-5 h-5 text-foreground/80 dark:text-white/80" />
        </Button>

        {/* Branding */}
        <div className="flex items-center gap-2 min-w-0">
          <span className="text-sm font-semibold text-foreground dark:text-white truncate">
            TaliGent NEXTGEN
          </span>
          <Badge variant="outline" size="sm" className="rounded-full px-1.5 py-0.5 text-[10px] uppercase tracking-wider">
            by SAFI
          </Badge>
        </div>

        {/* Workspace Scope Toggle Pill */}
        <div className="flex items-center gap-2 ml-2">
          <div className="inline-flex bg-surface/60 dark:bg-white/5 rounded-2xl p-0.5 border border-borderLight dark:border-white/10">
            {/* General Mode Button */}
            <button
              onClick={() => handleWorkspaceToggle('general')}
              className={`px-3 py-1.5 text-xs font-medium rounded-xl transition-all duration-200 ${
                workspaceMode === 'general'
                  ? 'bg-primary/10 dark:bg-primary/20 text-primary dark:text-primary-light font-semibold shadow-sm'
                  : 'text-foreground/60 dark:text-white/60 hover:text-foreground dark:hover:text-white'
              }`}
            >
              {t('generalChatShort')}
            </button>
            {/* Workspace Mode Button */}
            <button
              onClick={() => handleWorkspaceToggle('workspace')}
              className={`px-3 py-1.5 text-xs font-medium rounded-xl transition-all duration-200 ${
                workspaceMode === 'workspace'
                  ? 'bg-primary/10 dark:bg-primary/20 text-primary dark:text-primary-light font-semibold shadow-sm'
                  : 'text-foreground/60 dark:text-white/60 hover:text-foreground dark:hover:text-white'
              }`}
            >
              {t('workspaceFolderShort')}
            </button>
          </div>

          {/* Workspace Path Pill (shown when workspace mode is active) */}
          {workspaceMode === 'workspace' && (
            <div className="flex items-center gap-1.5 bg-surface/60 dark:bg-white/5 rounded-xl px-2.5 py-1.5 border border-borderLight dark:border-white/10 min-w-[180px] max-w-[300px]">
              <FiFolder className="w-4 h-4 text-primary dark:text-primary-light flex-shrink-0" />
              <span className="text-xs text-foreground/70 dark:text-white/70 truncate flex-1">
                {workspacePath || t('bindProjectFolder')}
              </span>
            </div>
          )}
        </div>
      </div>

      {/* Center: Model Dropdown + Refresh */}
      <div className="flex items-center gap-2">
        <Dropdown
          trigger={
            <Button
              variant="secondary"
              size="sm"
              className="rounded-2xl min-w-[160px] justify-between px-3 py-2 bg-surface/80 dark:bg-white/5 border border-borderLight dark:border-white/10 hover:bg-surface dark:hover:bg-white/10 transition-colors"
            >
              <span className="text-xs font-medium text-foreground dark:text-white truncate">
                {activeModel || 'Select Model'}
              </span>
              <FiChevronDown className="w-4 h-4 ml-2 flex-shrink-0 text-foreground/60 dark:text-white/60" />
            </Button>
          }
          panelClassName="bg-surface dark:bg-slate-800 border border-borderLight dark:border-white/10 rounded-2xl shadow-lg backdrop-blur-xl min-w-[200px] max-h-72 overflow-y-auto z-50"
          isOpen={modelDropdownOpen}
          onOpenChange={setModelDropdownOpen}
        >
          {modelsList && modelsList.length > 0 ? (
            modelsList.map((model, index) => (
              <button
                key={index}
                onClick={() => {
                  onSelectModel(model);
                  setModelDropdownOpen(false);
                }}
                className={`w-full text-left px-4 py-2.5 text-xs font-medium rounded-xl transition-colors ${
                  activeModel === model
                    ? 'bg-primary/10 dark:bg-primary/20 text-primary dark:text-primary-light'
                    : 'text-foreground/70 dark:text-white/70 hover:bg-surface/50 dark:hover:bg-white/5'
                }`}
              >
                {model}
              </button>
            ))
          ) : (
            <div className="px-4 py-3 text-xs text-center text-foreground/50 dark:text-white/50">
              {t('noModelsAvailable')}
            </div>
          )}
        </Dropdown>

        {/* Refresh Models Button */}
        <Button
          variant="ghost"
          size="icon"
          onClick={onRefreshModels}
          className="rounded-2xl hover:bg-surface/50 dark:hover:bg-white/5 transition-colors"
          aria-label={t('refreshModelsList')}
          title={t('refreshModelsList')}
        >
          <FiRefreshCw className="w-4 h-4 text-foreground/70 dark:text-white/70" />
        </Button>
      </div>

      {/* Right Side: Status + Actions */}
      <div className="flex items-center gap-1.5 min-w-0">
        {/* Connection Status Indicator */}
        <Badge
          variant={isConnected ? 'success' : 'error'}
          size="sm"
          className="rounded-full px-2 py-0.5 text-[10px] font-medium flex items-center gap-1"
        >
          <span className={`w-1.5 h-1.5 rounded-full ${isConnected ? 'bg-current' : 'bg-current animate-pulse'}`} />
          {isConnected ? t('connectedBadge') : t('disconnectedBadge')}
        </Badge>

        {/* Theme Toggle Button */}
        <Button
          variant="ghost"
          size="icon"
          onClick={toggle}
          className="rounded-2xl hover:bg-surface/50 dark:hover:bg-white/5 transition-colors"
          aria-label={t('toggleThemeLabel')}
          title={t('toggleThemeLabel')}
        >
          {dark ? (
            <FiSun className="w-4 h-4 text-amber-400" />
          ) : (
            <FiMoon className="w-4 h-4 text-blue-400" />
          )}
        </Button>

        {/* Brand Color Palette Button */}
        <Button
          variant="ghost"
          size="icon"
          onClick={onOpenStudio}
          className="rounded-2xl hover:bg-surface/50 dark:hover:bg-white/5 transition-colors"
          aria-label={t('brandPaletteLabel')}
          title={t('brandPaletteLabel')}
        >
          <FiDroplet className="w-4 h-4" style={{ color: brandColor }} />
        </Button>

        {/* Settings Button */}
        <Button
          variant="ghost"
          size="icon"
          onClick={onOpenSettings}
          className="rounded-2xl hover:bg-surface/50 dark:hover:bg-white/5 transition-colors"
          aria-label={t('openSettingsLabel')}
          title={t('openSettingsLabel')}
        >
          <FiSettings className="w-4 h-4 text-foreground/70 dark:text-white/70" />
        </Button>

        {/* Clear Chat Button */}
        <Button
          variant="ghost"
          size="icon"
          onClick={onClearChat}
          className="rounded-2xl hover:bg-red-50 dark:hover:bg-red-900/20 transition-colors group"
          aria-label={t('clearChatHistoryLabel')}
          title={t('clearChatHistoryLabel')}
        >
          <FiTrash2 className="w-4 h-4 text-foreground/70 dark:text-white/70 group-hover:text-red-600 dark:group-hover:text-red-400 transition-colors" />
        </Button>
      </div>
    </header>
  );
};

export default TopBar;