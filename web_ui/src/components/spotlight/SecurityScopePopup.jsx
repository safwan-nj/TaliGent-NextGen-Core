import React from 'react';
import { FiCheck, FiShield, FiFileText, FiPlus, FiEdit2, FiTrash2, FiFolder, FiMonitor, FiAlertTriangle } from 'react-icons/fi';
import { useI18n } from '../../hooks/useI18n.js';

export default function SecurityScopePopup({
  isOpen,
  onClose,
  securityScopes = {},
  onToggleScope,
  autoReviewerEnabled,
  onToggleAutoReviewer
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

  const items = [
    { key: 'allow_read', label: t('allowRead'), icon: FiFileText, color: 'text-sky-300' },
    { key: 'allow_write', label: t('allowWrite'), icon: FiPlus, color: 'text-emerald-300' },
    { key: 'allow_edit', label: t('allowEdit'), icon: FiEdit2, color: 'text-amber-300' },
    { key: 'allow_delete', label: t('allowDelete'), icon: FiTrash2, color: 'text-red-300' },
    { separator: true },
    { key: 'project_only', label: t('projectOnly'), icon: FiFolder, color: 'text-purple-300' },
    { key: 'allow_system_read', label: t('readSystem'), icon: FiMonitor, color: 'text-cyan-300' },
    { separator: true },
    { key: 'full_yolo', label: t('fullYolo'), icon: FiAlertTriangle, color: 'text-yellow-300' }
  ];

  return (
    <>
      <div className="fixed inset-0 z-40" onClick={onClose} />
      <div 
        ref={popupRef}
        className={`absolute bottom-12 ${dir === 'rtl' ? 'left-14' : 'right-14'} z-50 w-72 rounded-2xl win7-popover-glass p-2.5 text-slate-100 animate-in fade-in slide-in-from-bottom-2 select-none overflow-hidden shadow-2xl`}
      >
        <div className="px-2 py-1 text-[10px] font-bold text-white uppercase tracking-wider border-b border-white/10 mb-1.5 flex items-center gap-1.5 drop-shadow">
          <FiShield style={{ color: "var(--color-brand-light)" }} />
          <span>{t('securityScope')}</span>
        </div>

        {items.map((it, idx) => {
          if (it.separator) return <div key={idx} className="my-1 h-px bg-white/10" />;
          const Icon = it.icon;
          const isChecked = Boolean(securityScopes[it.key]);
          return (
            <button
              key={it.key}
              onClick={() => onToggleScope(it.key)}
              className="w-full flex items-center justify-between px-2.5 py-1.5 rounded-xl hover:bg-white/15 text-xs font-medium transition-colors cursor-pointer"
            >
              <div className="flex items-center gap-2">
                <Icon size={14} className={it.color} />
                <span className="text-slate-100 font-medium">{it.label}</span>
              </div>
              <div className={`w-4 h-4 rounded-md border flex items-center justify-center transition-colors ${
                isChecked ? 'btn-brand-primary border-brand text-white shadow-sm' : 'border-white/20 bg-black/20'
              }`}>
                {isChecked && <FiCheck size={11} />}
              </div>
            </button>
          );
        })}

        <div className="my-1.5 h-px bg-white/10" />

        {/* Auto-Reviewer toggle */}
        <button
          onClick={onToggleAutoReviewer}
          className="w-full flex items-center justify-between px-2.5 py-1.5 rounded-xl hover:bg-white/15 text-xs font-medium transition-colors cursor-pointer"
        >
          <div className="flex items-center gap-2">
            <FiShield size={14} className="text-indigo-300" />
            <span className="text-slate-100 font-medium">{t('autoReviewer')}</span>
          </div>
          <div className={`w-4 h-4 rounded-md border flex items-center justify-center transition-colors ${
            autoReviewerEnabled ? 'btn-brand-primary border-brand text-white shadow-sm' : 'border-white/20 bg-black/20'
          }`}>
            {autoReviewerEnabled && <FiCheck size={11} />}
          </div>
        </button>
      </div>
    </>
  );
}
