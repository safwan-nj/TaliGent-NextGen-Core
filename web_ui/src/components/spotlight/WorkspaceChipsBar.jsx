import React, { useState, useRef, useEffect } from 'react';
import { 
  FiFolder, FiPlus, FiX, FiExternalLink, FiFolderPlus, FiMonitor, FiChevronDown 
} from 'react-icons/fi';
import { useI18n } from '../../hooks/useI18n.js';

export default function WorkspaceChipsBar({
  workspacePath = null,
  subfolders = [],
  activeProvider = 'LM Studio Local',
  onSelectProjectFolder,
  onAddSubfolder,
  onRemoveSubfolder,
  onSwitchToGeneral,
  onOpenExplorer
}) {
  const { t, dir } = useI18n();
  const [isMenuOpen, setIsMenuOpen] = useState(false);
  const menuContainerRef = useRef(null);

  const isLocalProvider = !activeProvider || activeProvider.toLowerCase().includes('local') || activeProvider.toLowerCase().includes('lm studio') || activeProvider.toLowerCase().includes('ollama');
  const providerBadgeText = isLocalProvider ? t('localScope') : activeProvider;

  useEffect(() => {
    if (!isMenuOpen) return;
    const handleClickOutside = (e) => {
      if (menuContainerRef.current && !menuContainerRef.current.contains(e.target)) {
        setIsMenuOpen(false);
      }
    };
    const handleKeyDown = (e) => {
      if (e.key === 'Escape') setIsMenuOpen(false);
    };
    document.addEventListener('mousedown', handleClickOutside, true);
    document.addEventListener('pointerdown', handleClickOutside, true);
    document.addEventListener('keydown', handleKeyDown, true);
    return () => {
      document.removeEventListener('mousedown', handleClickOutside, true);
      document.removeEventListener('pointerdown', handleClickOutside, true);
      document.removeEventListener('keydown', handleKeyDown, true);
    };
  }, [isMenuOpen]);

  const projectName = workspacePath ? workspacePath.split(/[/\\]/).filter(Boolean).pop() : null;

  return (
    <div className="relative z-30 px-4 py-1.5 flex items-center justify-between text-xs win7-subbar select-none overflow-visible">
      <div className="flex items-center flex-wrap gap-2 flex-1 py-0.5 overflow-visible">
        
        {/* Active Provider / Environment Chip */}
        <div className="flex items-center gap-1 px-2 py-0.5 rounded-md bg-emerald-500/10 border border-emerald-500/25 text-emerald-300 font-mono text-[10px]">
          <span className="w-1.5 h-1.5 rounded-full bg-emerald-400"></span>
          <span>{providerBadgeText}</span>
        </div>

        {/* Workspace Scope Status */}
        {!workspacePath ? (
          <div className="flex items-center gap-1.5">
            <span className="text-slate-400 text-[11px]">{t('systemWideScope')}</span>
            <button
              onClick={onSelectProjectFolder}
              style={{
                backgroundColor: "var(--color-brand-bg-dark)",
                borderColor: "var(--color-brand)",
                color: "var(--color-brand)"
              }}
              className="flex items-center gap-1 px-2.5 py-0.5 rounded-md border text-[11px] font-semibold hover:opacity-90 transition-all cursor-pointer shadow-[0_0_8px_var(--color-brand-bg-dark)]"
            >
              <FiFolderPlus size={12} style={{ color: "var(--color-brand)" }} />
              <span className="text-white">{t('bindProjectFolder')}</span>
            </button>
          </div>
        ) : (
          <div className="flex items-center gap-1.5">
            {/* Primary Bound Project Chip */}
            <div 
              style={{
                backgroundColor: "var(--color-brand-bg-dark)",
                borderColor: "var(--color-brand)",
                color: "var(--color-brand)"
              }}
              className="flex items-center gap-1.5 px-2.5 py-0.5 rounded-md border font-semibold text-[11px]"
              title={workspacePath}
            >
              <FiFolder size={12} style={{ color: "var(--color-brand)" }} />
              <span className="max-w-[140px] truncate text-white">{projectName}</span>
            </div>

            {/* Subfolder Chips */}
            {subfolders.map((sub) => (
              <div 
                key={sub}
                className="flex items-center gap-1 px-2 py-0.5 rounded-md bg-white/5 border border-white/10 text-slate-300 text-[10px]"
                title={sub}
              >
                <span className="max-w-[100px] truncate">{sub.split(/[/\\]/).filter(Boolean).pop()}</span>
                <button
                  onClick={() => onRemoveSubfolder && onRemoveSubfolder(sub)}
                  className="hover:text-red-400 text-slate-500 transition-colors"
                >
                  <FiX size={10} />
                </button>
              </div>
            ))}

            {/* Workspace Options Popover Button */}
            <div className="relative" ref={menuContainerRef}>
              <button
                onClick={() => setIsMenuOpen(prev => !prev)}
                className="p-1 rounded-md bg-white/5 hover:bg-white/10 text-slate-400 hover:text-white transition-colors cursor-pointer"
                title={t('workspaceOptions')}
              >
                <FiChevronDown size={12} />
              </button>

              {isMenuOpen && (
                <>
                  <div className="fixed inset-0 z-40" onClick={() => setIsMenuOpen(false)} />
                  <div 
                    className={`absolute bottom-full mb-2.5 ${dir === 'rtl' ? 'right-0' : 'left-0'} z-50 w-64 rounded-2xl win7-popover-glass p-2.5 text-slate-100 animate-in fade-in slide-in-from-bottom-2 select-none overflow-hidden shadow-2xl`}
                  >
                    <div className="px-2 py-1 text-[10px] font-bold text-white uppercase tracking-wider border-b border-white/10 mb-1.5 flex items-center gap-1.5 drop-shadow">
                      <FiFolder style={{ color: "var(--color-brand-light)" }} />
                      <span>{t('workspaceOptions')}</span>
                    </div>

                    <button
                      onClick={() => { setIsMenuOpen(false); onAddSubfolder && onAddSubfolder(); }}
                      className="w-full flex items-center justify-between px-2.5 py-1.5 rounded-xl hover:bg-white/15 text-xs font-medium transition-colors cursor-pointer"
                    >
                      <div className="flex items-center gap-2">
                        <FiPlus size={14} className="text-emerald-300" />
                        <span className="text-slate-100 font-medium">{t('addSubfolder')}</span>
                      </div>
                    </button>

                    <button
                      onClick={() => { setIsMenuOpen(false); onSelectProjectFolder && onSelectProjectFolder(); }}
                      className="w-full flex items-center justify-between px-2.5 py-1.5 rounded-xl hover:bg-white/15 text-xs font-medium transition-colors cursor-pointer"
                    >
                      <div className="flex items-center gap-2">
                        <FiFolder size={14} className="text-amber-300" />
                        <span className="text-slate-100 font-medium">{t('changeProjectFolder')}</span>
                      </div>
                    </button>

                    {onOpenExplorer && (
                      <button
                        onClick={() => { setIsMenuOpen(false); onOpenExplorer(workspacePath); }}
                        className="w-full flex items-center justify-between px-2.5 py-1.5 rounded-xl hover:bg-white/15 text-xs font-medium transition-colors cursor-pointer"
                      >
                        <div className="flex items-center gap-2">
                          <FiExternalLink size={14} className="text-sky-300" />
                          <span className="text-slate-100 font-medium">{t('openInExplorer')}</span>
                        </div>
                      </button>
                    )}

                    <div className="my-1.5 h-px bg-white/10" />

                    <button
                      onClick={() => { setIsMenuOpen(false); onSwitchToGeneral && onSwitchToGeneral(); }}
                      className="w-full flex items-center justify-between px-2.5 py-1.5 rounded-xl hover:bg-red-500/20 text-xs font-medium transition-colors cursor-pointer"
                    >
                      <div className="flex items-center gap-2">
                        <FiMonitor size={14} className="text-red-300" />
                        <span className="text-red-200 font-medium">{t('switchToGeneral')}</span>
                      </div>
                    </button>
                  </div>
                </>
              )}
            </div>

          </div>
        )}

      </div>
    </div>
  );
}
