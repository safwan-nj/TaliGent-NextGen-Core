import React from 'react';
import { FiX, FiCheck, FiFolder, FiFileText, FiCode, FiPlus } from 'react-icons/fi';
import { useI18n } from '../../hooks/useI18n.js';

export default function AddMenuPopup({
  isOpen,
  onClose,
  onAttachImage,
  onAttachCodeFile,
  onSelectProjectFolder,
  onCreateCustomSkill
}) {
  const { t, dir } = useI18n();
  const popupRef = React.useRef(null);

  React.useEffect(() => {
    if (!isOpen) return;
    const handleOutside = (e) => {
      if (popupRef.current && !popupRef.current.contains(e.target)) {
        onClose();
      }
    };
    document.addEventListener('mousedown', handleOutside, true);
    document.addEventListener('pointerdown', handleOutside, true);
    return () => {
      document.removeEventListener('mousedown', handleOutside, true);
      document.removeEventListener('pointerdown', handleOutside, true);
    };
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  return (
    <>
      <div className="fixed inset-0 z-40" onClick={onClose} />
      <div 
        ref={popupRef}
        className={`absolute bottom-12 ${dir === 'rtl' ? 'right-2' : 'left-2'} z-50 w-64 rounded-2xl win7-popover-glass p-2.5 text-slate-100 animate-in fade-in slide-in-from-bottom-2 select-none overflow-hidden shadow-2xl`}
      >
        <div className="px-2 py-1 text-[10px] font-bold text-white uppercase tracking-wider border-b border-white/10 mb-1.5 flex items-center gap-1.5 drop-shadow">
          <FiPlus style={{ color: "var(--color-brand-light)" }} />
          <span>{t('insertAndAttach')}</span>
        </div>

        <button
          onClick={() => { onClose(); onAttachImage(); }}
          className="w-full flex items-center gap-2.5 px-3 py-2 rounded-xl hover:bg-white/15 text-xs font-medium transition-colors text-left rtl:text-right cursor-pointer"
        >
          <div 
            style={{ backgroundColor: 'var(--color-brand-bg-dark)', color: 'var(--color-brand-light)', borderColor: 'var(--color-brand-border)' }}
            className="p-1.5 rounded-lg border"
          >
            <FiFileText size={14} />
          </div>
          <span className="font-medium text-slate-100">{t('attachImageAction')}</span>
        </button>

        <button
          onClick={() => { onClose(); onAttachCodeFile(); }}
          className="w-full flex items-center gap-2.5 px-3 py-2 rounded-xl hover:bg-white/15 text-xs font-medium transition-colors text-left rtl:text-right cursor-pointer"
        >
          <div className="p-1.5 rounded-lg bg-sky-500/20 text-sky-300 border border-sky-500/30">
            <FiCode size={14} />
          </div>
          <span className="font-medium text-slate-100">{t('attachCodeAction')}</span>
        </button>

        <button
          onClick={() => { onClose(); onSelectProjectFolder(); }}
          className="w-full flex items-center gap-2.5 px-3 py-2 rounded-xl hover:bg-white/15 text-xs font-medium transition-colors text-left rtl:text-right cursor-pointer"
        >
          <div className="p-1.5 rounded-lg bg-emerald-500/20 text-emerald-300 border border-emerald-500/30">
            <FiFolder size={14} />
          </div>
          <span className="font-medium text-slate-100">{t('attachProjectAction')}</span>
        </button>

        <div className="my-1.5 h-px bg-white/10" />

        <button
          onClick={() => { onClose(); onCreateCustomSkill(); }}
          className="w-full flex items-center gap-2.5 px-3 py-2 rounded-xl hover:bg-white/15 text-xs font-medium transition-colors text-left rtl:text-right cursor-pointer"
        >
          <div className="p-1.5 rounded-lg bg-amber-500/20 text-amber-300 border border-amber-500/30">
            <FiPlus size={14} />
          </div>
          <span className="font-medium text-slate-100">{t('createOrWriteCustomSkill')}</span>
        </button>
      </div>
    </>
  );
}
