import React, { useState, useRef, useEffect } from 'react';
import { 
  FiTerminal, FiMenu, FiPlusSquare, FiSettings, FiInfo, FiStar, FiBookmark, 
  FiMaximize2, FiX 
} from 'react-icons/fi';
import { useI18n } from '../../hooks/useI18n.js';
import NewChatMenu from './NewChatMenu.jsx';

export default function SpotlightHeader({
  sessionTitle = "",
  activeModel = 'Qwen 3.5 27B @ Localhost',
  devModeEnabled = false,
  onToggleDevTools,
  onToggleHistory,
  onToggleSettings,
  onOpenDeveloperInfo,
  isThinking,
  isExecuting,
  isPinned,
  onTogglePin,
  onMinimize,
  onMaximize,
  onRequestClose,
  onNewProjectWorkspace,
  onStartGeneralChat,
  onExportChat,
  onImportChat,
  onOpenAssistantStudio
}) {
  const { t, lang, setLanguage, supportedLanguages, dir, isRtl } = useI18n();
  const [isNewChatMenuOpen, setIsNewChatMenuOpen] = useState(false);
  const [isDevMenuOpen, setIsDevMenuOpen] = useState(false);
  const devMenuRef = useRef(null);
  const dragStateRef = useRef({ active: false, started: false, startX: 0, startY: 0 });

  useEffect(() => {
    const onMove = (e) => {
      const ds = dragStateRef.current;
      if (!ds.active) return;
      if (!ds.started) {
        const dist = Math.hypot(e.screenX - ds.startX, e.screenY - ds.startY);
        if (dist < 4) return;
        ds.started = true;
        window.electronAPI?.startSpotlightDrag?.();
      }
      window.electronAPI?.dragSpotlight?.();
    };
    const onUp = () => {
      const ds = dragStateRef.current;
      if (!ds.active) return;
      if (ds.started) {
        window.electronAPI?.endSpotlightDrag?.();
      }
      dragStateRef.current = { active: false, started: false, startX: 0, startY: 0 };
    };
    window.addEventListener('mousemove', onMove);
    window.addEventListener('mouseup', onUp);
    window.addEventListener('blur', onUp);
    return () => {
      window.removeEventListener('mousemove', onMove);
      window.removeEventListener('mouseup', onUp);
      window.removeEventListener('blur', onUp);
    };
  }, []);

  useEffect(() => {
    if (!isDevMenuOpen) return;
    const handleClickOutside = (event) => {
      if (devMenuRef.current && !devMenuRef.current.contains(event.target)) {
        setIsDevMenuOpen(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside, true);
    document.addEventListener('pointerdown', handleClickOutside, true);
    return () => {
      document.removeEventListener('mousedown', handleClickOutside, true);
      document.removeEventListener('pointerdown', handleClickOutside, true);
    };
  }, [isDevMenuOpen]);

  const handleNextLanguage = () => {
    const currentIndex = supportedLanguages.findIndex(l => l.code === lang);
    const nextIndex = (currentIndex + 1) % supportedLanguages.length;
    setLanguage(supportedLanguages[nextIndex].code);
  };

  // 4 States for the Glowing Mascot Orb: IDLE, THINKING, EXECUTING, ERROR
  let orbClass = 'shadow-[0_0_10px_var(--color-brand)]';
  let orbTooltip = t('statusReady');
  if (isThinking) {
    orbClass = 'bg-cyan-400 shadow-[0_0_14px_#22d3ee] animate-pulse';
    orbTooltip = t('statusThinking');
  } else if (isExecuting) {
    orbClass = 'bg-blue-500 shadow-[0_0_14px_#3b82f6] animate-spin';
    orbTooltip = t('statusExecuting');
  }

  return (
    <div 
      className="flex items-center justify-between px-4 py-2.5 win7-titlebar sticky top-0 z-30 select-none relative cursor-grab active:cursor-grabbing"
      onMouseDown={(e) => {
        if (e.button !== 0 || e.target.closest('button, input, a')) return;
        dragStateRef.current = { active: true, started: false, startX: e.screenX, startY: e.screenY };
      }}
      onDoubleClick={(e) => {
        if (!e.target.closest('button, input, a')) {
          onMaximize && onMaximize();
        }
      }}
    >
      {/* Left Action Buttons */}
      <div className="flex items-center gap-1.5">
        {/* 1. History Sidebar Toggle */}
        <button 
          type="button"
          onClick={onToggleHistory}
          className="p-1.5 hover:bg-white/10 rounded-lg text-slate-400 hover:text-white transition-colors cursor-pointer"
          title={t('history')}
        >
          <FiMenu size={18} />
        </button>

        {/* 2. New Chat & Project 5-Item Options Menu */}
        <div className="relative">
          <button 
            type="button"
            onClick={() => setIsNewChatMenuOpen(prev => !prev)}
            className="p-1.5 hover:bg-white/10 text-slate-400 hover:text-white rounded-lg transition-colors cursor-pointer"
            title={t('newChatOptions')}
          >
            <FiPlusSquare size={18} />
          </button>

          <NewChatMenu 
            isOpen={isNewChatMenuOpen}
            onClose={() => setIsNewChatMenuOpen(false)}
            onNewProjectWorkspace={onNewProjectWorkspace}
            onStartGeneralChat={onStartGeneralChat}
            onExportChat={onExportChat}
            onImportChat={onImportChat}
            onOpenAssistantStudio={onOpenAssistantStudio}
          />
        </div>

        {/* 3. Developer Info Trigger (Moved to Header) */}
        <button 
          type="button"
          onClick={onOpenDeveloperInfo}
          className="p-1.5 hover:bg-white/10 rounded-lg text-slate-400 hover:text-sky-400 transition-colors cursor-pointer"
          title={t('developerInfo')}
        >
          <FiInfo size={18} />
        </button>

        {/* 4. Unified Developer Menu Button (Hidden by default; shown when devModeEnabled is true) */}
        {devModeEnabled && (
          <div className="relative" ref={devMenuRef}>
            <button 
              type="button"
              onClick={() => setIsDevMenuOpen(prev => !prev)}
              style={{ color: "var(--color-brand-light)" }}
              className={`p-1.5 rounded-lg transition-colors cursor-pointer flex items-center gap-1 ${
                isDevMenuOpen ? 'bg-white/15 text-white' : 'hover:bg-white/10 text-slate-300 hover:text-white'
              }`}
              title={t('devToolsAndProviderSettings')}
            >
              <FiTerminal size={17} />
            </button>

            {isDevMenuOpen && (
              <>
                <div
                  className="fixed inset-0 z-40"
                  onClick={(e) => { e.stopPropagation(); setIsDevMenuOpen(false); }}
                  onPointerDown={(e) => { e.stopPropagation(); setIsDevMenuOpen(false); }}
                />
                <div
                  style={{
                    WebkitAppRegion: 'no-drag',
                    boxShadow: '0 20px 45px rgba(0,0,0,0.85), 0 0 25px var(--color-brand-glow)'
                  }}
                  className={`absolute top-10 ${dir === 'rtl' ? 'right-0' : 'left-0'} z-50 w-64 rounded-2xl win7-popover-glass p-2 text-slate-100 animate-in fade-in zoom-in-95 duration-150 select-none shadow-2xl space-y-1`}
                >
                  {/* Option 1: Provider & System Settings */}
                  <button
                    type="button"
                    onClick={() => {
                      setIsDevMenuOpen(false);
                      if (onToggleSettings) onToggleSettings();
                    }}
                    className="w-full flex items-center gap-3 px-3 py-2.5 rounded-xl hover:bg-white/10 text-xs font-medium transition-colors text-left rtl:text-right group cursor-pointer"
                  >
                    <div
                      style={{ backgroundColor: 'var(--color-brand-bg-dark)', color: 'var(--color-brand-light)' }}
                      className="p-2 rounded-lg shrink-0"
                    >
                      <FiSettings size={15} />
                    </div>
                    <div className="min-w-0">
                      <div className="text-white font-semibold truncate">
                        {t('providerSystemSettings')}
                      </div>
                      <div className="text-[10px] text-slate-400 truncate">
                        {t('providerSystemSettingsDesc')}
                      </div>
                    </div>
                  </button>

                  <div className="h-px bg-white/10 my-1" />

                  {/* Option 2: Developer Console / DevTools */}
                  <button
                    type="button"
                    onClick={() => {
                      setIsDevMenuOpen(false);
                      if (onToggleDevTools) onToggleDevTools();
                    }}
                    className="w-full flex items-center gap-3 px-3 py-2.5 rounded-xl hover:bg-sky-500/20 text-xs font-medium transition-colors text-left rtl:text-right group cursor-pointer"
                  >
                    <div className="p-2 rounded-lg bg-sky-500/15 text-sky-400 shrink-0">
                      <FiTerminal size={15} />
                    </div>
                    <div className="min-w-0">
                      <div className="text-white font-semibold truncate">
                        {t('devConsoleTitle')}
                      </div>
                      <div className="text-[10px] text-slate-400 truncate">
                        {t('devConsoleDesc')}
                      </div>
                    </div>
                  </button>
                </div>
              </>
            )}
          </div>
        )}
      </div>

      {/* Center Branding - Centered Star + TaliGent + Session Title Marquee */}
      <div className="absolute left-1/2 -translate-x-1/2 flex items-center gap-2.5 select-none pointer-events-none max-w-[340px] overflow-hidden">
        <span style={{ color: "var(--color-brand)", filter: "drop-shadow(0 0 8px var(--color-brand))" }} className="shrink-0">
          <FiStar size={16} />
        </span>
        <span className="text-[#E8EAED] font-bold tracking-wide text-sm shrink-0">
          {t('appName')}
        </span>
        {Boolean(sessionTitle) && (() => {
          const displayTitle = (sessionTitle === 'محادثة عامة' || sessionTitle === 'General Chat' || sessionTitle === 'Allgemeiner Chat')
            ? t('defaultSessionTitle')
            : sessionTitle;
          return (
          <div className="overflow-hidden whitespace-nowrap text-xs text-slate-400 border-l border-white/10 pl-2 rtl:border-l-0 rtl:border-r rtl:pl-0 rtl:pr-2 max-w-[210px] relative mask-fade-edges">
            <span className="animate-marquee-smooth font-medium text-slate-300">
              {displayTitle}&nbsp;&nbsp;•&nbsp;&nbsp;{displayTitle}&nbsp;&nbsp;•&nbsp;&nbsp;
            </span>
          </div>
          );
        })()}
      </div>

      {/* Right Controls */}
      <div className="flex items-center gap-1.5">
        {/* Pin on Top */}
        <button 
          type="button"
          onClick={onTogglePin}
          style={isPinned ? { color: "var(--color-brand-light)" } : {}} className={`p-1.5 rounded-lg transition-colors cursor-pointer ${isPinned ? "text-white bg-white/15" : "text-slate-400 hover:bg-white/10 hover:text-white"}`}
          title={isPinned ? t('unpin') : t('pinOnTop')}
        >
          <FiBookmark size={16} />
        </button>

        {/* Interactive Glowing Engine Orb -> Minimizes to droplet on click */}
        <button
          type="button"
          onClick={onMinimize}
          className="p-1 rounded-full hover:bg-white/10 transition-colors cursor-pointer mx-0.5"
          title={`${orbTooltip} - ${t('minimize')}`}
        >
          <div style={{ backgroundColor: isThinking ? undefined : isExecuting ? undefined : "var(--color-brand)" }} className={`w-3.5 h-3.5 rounded-full transition-all duration-300 ${orbClass}`} />
        </button>

        {/* Window Controls (Windows Aero style) */}
        <div className="flex items-center gap-1.5 ml-1">
          <button 
            type="button"
            onClick={onMaximize}
            className="w-8 h-6 flex items-center justify-center rounded-sm bg-white/15 hover:bg-white/30 text-white transition-colors cursor-pointer border border-white/20 active:scale-95"
            title={t('maximize')}
          >
            <FiMaximize2 size={13} />
          </button>

          <button 
            type="button"
            onClick={onRequestClose}
            className="w-9 h-6 flex items-center justify-center rounded-sm win-btn-close text-white transition-all shadow-md cursor-pointer active:scale-95 ml-0.5"
            title={t('close')}
          >
            <FiX size={15} />
          </button>
        </div>
      </div>
    </div>
  );
}
