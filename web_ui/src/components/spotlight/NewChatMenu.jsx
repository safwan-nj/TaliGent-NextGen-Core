import React from 'react';
import { 
  FiFolderPlus, FiMonitor, FiDownload, FiUpload, FiSliders 
} from 'react-icons/fi';
import { useI18n } from '../../hooks/useI18n.js';

export default function NewChatMenu({
  isOpen,
  onClose,
  onNewProjectWorkspace,
  onStartGeneralChat,
  onExportChat,
  onImportChat,
  onOpenAssistantStudio
}) {
  const { t, dir } = useI18n();

  const menuContainerRef = React.useRef(null);

  // Global pointer/mouse listener to guarantee dismissal when clicking outside
  React.useEffect(() => {
    if (!isOpen) return;

    const handleGlobalClickOutside = (event) => {
      if (menuContainerRef.current && !menuContainerRef.current.contains(event.target)) {
        onClose();
      }
    };

    document.addEventListener('mousedown', handleGlobalClickOutside, true);
    document.addEventListener('pointerdown', handleGlobalClickOutside, true);
    return () => {
      document.removeEventListener('mousedown', handleGlobalClickOutside, true);
      document.removeEventListener('pointerdown', handleGlobalClickOutside, true);
    };
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  return (
    <>
      {/* Invisible backdrop to dismiss menu on outer click */}
      <div 
        className="fixed inset-0 z-40" 
        onClick={(e) => { e.stopPropagation(); onClose(); }}
        onPointerDown={(e) => { e.stopPropagation(); onClose(); }}
      />

      <div 
        ref={menuContainerRef}
        style={{ 
          WebkitAppRegion: 'no-drag', 
          boxShadow: '0 20px 45px rgba(0,0,0,0.85), 0 0 25px var(--color-brand-glow)' 
        }}
        className={`absolute top-12 ${dir === 'rtl' ? 'right-4' : 'left-4'} z-50 w-72 rounded-2xl win7-popover-glass p-2.5 text-slate-100 animate-in fade-in zoom-in-95 duration-150 select-none shadow-2xl`}
      >
        {/* Item 1: New Project Workspace */}
        <button
          onClick={() => { onClose(); onNewProjectWorkspace(); }}
          className="w-full flex items-center gap-3 px-3 py-2.5 rounded-xl hover:bg-white/10 text-sm font-medium transition-colors text-left rtl:text-right group cursor-pointer"
        >
          <div 
            style={{ backgroundColor: 'var(--color-brand-bg-dark)', color: 'var(--color-brand)' }}
            className="p-2 rounded-lg"
          >
            <FiFolderPlus size={16} />
          </div>
          <div>
            <div className="text-white text-xs font-semibold">{t('newProjectWorkspace')}</div>
            <div className="text-[10px] text-slate-400">{t('newProjectWorkspaceDesc')}</div>
          </div>
        </button>

        {/* Item 2: General Chat */}
        <button
          onClick={() => { onClose(); onStartGeneralChat(); }}
          className="w-full flex items-center gap-3 px-3 py-2.5 rounded-xl hover:bg-sky-600/20 hover:text-sky-200 text-sm font-medium transition-colors text-left rtl:text-right group cursor-pointer"
        >
          <div className="p-2 rounded-lg bg-sky-500/15 text-sky-400 group-hover:bg-sky-500/25">
            <FiMonitor size={16} />
          </div>
          <div>
            <div className="text-white text-xs font-semibold">{t('generalChat')}</div>
            <div className="text-[10px] text-slate-400">{t('generalChatDesc')}</div>
          </div>
        </button>

        <div className="my-1.5 h-px bg-white/10" />

        {/* Item 3: Export Full Chat */}
        <button
          onClick={() => { onClose(); onExportChat(); }}
          className="w-full flex items-center gap-3 px-3 py-2 rounded-xl hover:bg-emerald-600/20 hover:text-emerald-200 text-xs font-medium transition-colors text-left rtl:text-right group cursor-pointer"
        >
          <div className="p-1.5 rounded-lg bg-emerald-500/15 text-emerald-400">
            <FiDownload size={14} />
          </div>
          <span>{t('exportChat')}</span>
        </button>

        {/* Item 4: Import Saved Chat */}
        <button
          onClick={() => { onClose(); onImportChat(); }}
          className="w-full flex items-center gap-3 px-3 py-2 rounded-xl hover:bg-amber-600/20 hover:text-amber-200 text-xs font-medium transition-colors text-left rtl:text-right group cursor-pointer"
        >
          <div className="p-1.5 rounded-lg bg-amber-500/15 text-amber-400">
            <FiUpload size={14} />
          </div>
          <span>{t('importChat')}</span>
        </button>

        <div className="my-1.5 h-px bg-white/10" />

        {/* Item 5: Assistant Studio & Customization */}
        <button
          onClick={() => { onClose(); onOpenAssistantStudio(); }}
          className="w-full flex items-center gap-3 px-3 py-2.5 rounded-xl hover:bg-fuchsia-600/20 hover:text-fuchsia-200 text-sm font-medium transition-colors text-left rtl:text-right group cursor-pointer"
        >
          <div className="p-2 rounded-lg bg-fuchsia-500/15 text-fuchsia-400 group-hover:bg-fuchsia-500/25">
            <FiSliders size={16} />
          </div>
          <div>
            <div className="text-white text-xs font-semibold">{t('assistantStudio')}</div>
            <div className="text-[10px] text-slate-400">{t('assistantStudioDesc')}</div>
          </div>
        </button>
      </div>
    </>
  );
}
