import React from 'react';
import { FiLock, FiStar } from 'react-icons/fi';

export function ProBadge({ locked = true, className = '' }) {
  return (
    <span
      className={`inline-flex items-center gap-1 px-1.5 py-0.5 rounded-full text-[9px] font-extrabold uppercase tracking-wider border select-none ${
        locked
          ? 'bg-amber-500/20 border-amber-400/50 text-amber-300 shadow-[0_0_10px_rgba(245,158,11,0.22)]'
          : 'bg-emerald-500/20 border-emerald-400/45 text-emerald-300'
      } ${className}`}
    >
      {locked ? <FiLock className="w-2.5 h-2.5" /> : <FiStar className="w-2.5 h-2.5" />}
      <span>PRO</span>
    </span>
  );
}

export function ProFeatureBanner({ title, description }) {
  return (
    <div className="p-3.5 rounded-xl bg-gradient-to-br from-amber-950/40 via-slate-900/75 to-slate-950/80 border border-amber-500/35 space-y-1.5 shadow-lg">
      <div className="flex items-center gap-2">
        <ProBadge locked />
        <span className="text-xs font-bold text-amber-200">{title}</span>
      </div>
      <p className="text-[11px] text-slate-300 leading-relaxed">{description}</p>
    </div>
  );
}

export default ProBadge;
