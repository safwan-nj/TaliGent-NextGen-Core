import React from 'react';
import { FiAlertTriangle, FiCheck, FiX } from 'react-icons/fi';
import { useI18n } from '../../hooks/useI18n.js';

export default function ExitConfirmBanner({
  isOpen,
  onConfirmQuit,
  onCancel
}) {
  const { t } = useI18n();

  if (!isOpen) return null;

  return (
    <div 
      style={{
        backgroundColor: 'rgba(15, 23, 42, 0.94)',
        borderColor: 'rgba(239, 68, 68, 0.55)',
        boxShadow: '0 12px 32px rgba(0, 0, 0, 0.75), inset 0 1px 0 rgba(255, 255, 255, 0.12)'
      }}
      className="mx-3 mt-2 px-3.5 py-2.5 rounded-2xl border backdrop-blur-2xl flex items-center justify-between gap-3 text-xs select-none animate-in fade-in duration-150 z-20"
    >
      <div className="flex items-center gap-2.5 text-rose-100">
        <div className="p-1.5 rounded-lg bg-rose-500/20 border border-rose-500/40 text-rose-300 shrink-0">
          <FiAlertTriangle size={15} />
        </div>
        <span className="font-semibold text-slate-100">{t('exitConfirmTitle')}</span>
      </div>

      <div className="flex items-center gap-2 shrink-0">
        <button
          onClick={onConfirmQuit}
          className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-rose-600 hover:bg-rose-500 text-white font-bold transition-all cursor-pointer text-xs border border-rose-400/30 shadow-md active:scale-95"
        >
          <FiCheck size={12} />
          <span>{t('confirmQuit')}</span>
        </button>
        <button
          onClick={onCancel}
          className="px-3 py-1.5 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-200 font-medium border border-white/15 transition-all cursor-pointer text-xs active:scale-95"
        >
          <span>{t('cancelQuit')}</span>
        </button>
      </div>
    </div>
  );
}

