import React from 'react';
import { FiZap } from 'react-icons/fi';
import { useI18n } from '../../hooks/useI18n.js';

export default function ContextBar({ contextUsage, compactState = null, onCompressContext }) {
  const { t, isRtl } = useI18n();
  const used = contextUsage?.used || 0;
  const total = contextUsage?.total || 128000;
  const percent = Math.min(100, Math.round((used / total) * 100));
  const isCompacting = Boolean(compactState?.active);
  const compactMsg = String(compactState?.message || '').trim();

  return (
    <div className="px-4 py-2 flex flex-col gap-1.5 text-xs win7-subbar select-none">
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2.5 overflow-hidden">
          <span style={{ color: "var(--color-brand-light)" }}>
            <FiZap size={14} className={isCompacting ? 'animate-spin' : ''} />
          </span>
          <span className="text-slate-200 truncate font-medium">
            {t('contextTitle')}: <span className="text-white font-bold">{used.toLocaleString()}</span> / {total.toLocaleString()} ({percent}%)
          </span>
        </div>

        <div className="flex items-center gap-3 flex-shrink-0">
          {/* Progress Bar Track */}
          <div className="bg-white/10 h-1.5 w-24 sm:w-32 rounded-full overflow-hidden border border-white/10">
            <div 
              style={{ 
                background: "linear-gradient(90deg, var(--color-brand) 0%, var(--color-brand-light) 100%)",
                width: `${percent}%`
              }} 
              className="h-full rounded-full transition-all duration-300"
            />
          </div>

          {/* Compress Button */}
          <button 
            type="button"
            disabled={isCompacting}
            onClick={onCompressContext}
            style={{
              borderColor: "var(--win-glass-border, rgba(255, 255, 255, 0.25))",
              backgroundColor: "var(--color-brand-bg-dark)"
            }}
            className="hover:border-brand border text-xs px-3 py-1 rounded-full flex items-center gap-1.5 transition-all cursor-pointer whitespace-nowrap active:scale-95 shadow-sm text-slate-100 hover:text-white disabled:opacity-60 disabled:cursor-wait"
          >
            <FiZap size={12} style={{ color: "var(--color-brand-light)" }} className={isCompacting ? 'animate-spin' : ''} />
            <span className="font-medium">
              {isCompacting ? t('compactingStatus') : t('compressContext')}
            </span>
          </button>
        </div>
      </div>

      {compactMsg && (
        <div
          dir="auto"
          className={`px-2.5 py-1 rounded-lg border text-[11px] leading-snug truncate ${
            isCompacting
              ? 'bg-sky-500/10 border-sky-400/30 text-sky-200'
              : compactMsg.startsWith('⚠️')
                ? 'bg-rose-500/10 border-rose-400/30 text-rose-200'
                : 'bg-emerald-500/10 border-emerald-400/30 text-emerald-200'
          }`}
        >
          {compactMsg}
        </div>
      )}
    </div>
  );
}
