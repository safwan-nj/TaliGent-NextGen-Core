import React from 'react';
import { FiCheck, FiInfo, FiEye, FiNavigation, FiShield, FiAlertTriangle } from 'react-icons/fi';

export default function ActionGlowToast({ toast }) {
  if (!toast || !toast.visible) return null;

  const isSuccess = toast.type === 'success';
  const isWarning = toast.type === 'warning';
  const isVision = toast.type === 'vision';
  const isMouse = toast.type === 'mouse';

  let borderColor = 'border-brand';
  let bgColor = 'bg-[#141022]/95';
  let glowColor = '0 0 20px var(--color-brand)';
  let textColor = 'text-white';
  let IconComponent = FiInfo;

  if (isVision) {
    borderColor = toast.enabled ? 'border-emerald-500/80' : 'border-slate-600/80';
    bgColor = toast.enabled ? 'bg-emerald-950/90' : 'bg-slate-900/90';
    glowColor = toast.enabled ? '0 0 20px rgba(16,185,129,0.5)' : 'none';
    textColor = toast.enabled ? 'text-emerald-300' : 'text-slate-400';
    IconComponent = FiEye;
  } else if (isMouse) {
    borderColor = toast.enabled ? 'border-cyan-500/80' : 'border-slate-600/80';
    bgColor = toast.enabled ? 'bg-cyan-950/90' : 'bg-slate-900/90';
    glowColor = toast.enabled ? '0 0 20px rgba(6,182,212,0.5)' : 'none';
    textColor = toast.enabled ? 'text-cyan-300' : 'text-slate-400';
    IconComponent = FiNavigation;
  } else if (isWarning) {
    borderColor = 'border-amber-500/80';
    bgColor = 'bg-amber-950/90';
    glowColor = '0 0 20px rgba(245,158,11,0.5)';
    textColor = 'text-amber-300';
    IconComponent = FiAlertTriangle;
  } else if (isSuccess) {
    borderColor = 'border-emerald-500/80';
    bgColor = 'bg-emerald-950/90';
    glowColor = '0 0 20px rgba(16,185,129,0.5)';
    textColor = 'text-emerald-300';
    IconComponent = FiCheck;
  }

  return (
    <div 
      style={{ boxShadow: glowColor }}
      className={`absolute top-14 left-1/2 -translate-x-1/2 z-50 flex items-center gap-2.5 px-4 py-2 rounded-2xl border ${borderColor} ${bgColor} ${textColor} text-xs font-semibold backdrop-blur-2xl animate-in fade-in slide-in-from-top-3 duration-200 pointer-events-none select-none shadow-2xl`}
    >
      <IconComponent size={14} className="shrink-0" />
      <span>{toast.message}</span>
    </div>
  );
}

