import React from 'react';
import { FiX, FiInfo, FiAward, FiTerminal, FiCheck, FiCpu } from 'react-icons/fi';
import { useI18n } from '../../hooks/useI18n.js';

export default function DeveloperInfoModal({
  isOpen,
  onClose,
  backendStatus = 'connected',
  activeModel = '',
  devModeEnabled = false,
  onToggleDevMode
}) {
  const { t } = useI18n();

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm select-none animate-in fade-in duration-200">
      <div 
        className="w-full max-w-md rounded-2xl win7-glass win7-window-active text-slate-100 relative overflow-hidden shadow-2xl"
      >
        
        {/* Aero Titlebar */}
        <div className="flex items-center justify-between px-5 py-3 win7-titlebar">
          <div className="flex items-center gap-2.5">
            <FiAward size={18} style={{ color: 'var(--color-brand-light)' }} />
            <div>
              <h2 className="text-sm font-bold text-white drop-shadow">TaliGent-NextGen</h2>
            </div>
          </div>
          <button 
            onClick={onClose}
            className="w-8 h-6 flex items-center justify-center win-btn-close text-white transition-all shadow-md cursor-pointer active:scale-95"
            title={t('close')}
          >
            <FiX size={15} />
          </button>
        </div>

        <div className="p-5 space-y-4 win7-body-container">
          
          {/* Credentials Card */}
          <div className="rounded-xl bg-black/40 border border-white/10 p-4 space-y-2.5 text-xs">
            <div className="flex items-center justify-between">
              <span className="text-slate-400">{t('devLeadTitle')}</span>
              <span className="font-bold text-amber-300">{t('devLeadName')}</span>
            </div>

            <div className="flex items-center justify-between">
              <span className="text-slate-400">{t('devCopyrightTitle')}</span>
              <span className="font-bold text-sky-300 font-mono text-[11px]">© 2026 TaliGent By : SAFI</span>
            </div>

            <div className="pt-2 border-t border-white/10 text-[11px] text-slate-300 leading-relaxed">
              {t('devCopyrightDesc')}
            </div>
          </div>

          {/* System Diagnostics */}
          <div className="rounded-xl bg-black/40 border border-white/10 p-3.5 space-y-2 text-xs">
            <div className="flex justify-between">
              <span className="text-slate-400">{t('backendStatus')}:</span>
              <span className={backendStatus === 'connected' ? 'text-emerald-400 font-bold' : 'text-rose-400 font-bold'}>
                {backendStatus === 'connected' ? t('connected') : t('disconnected')}
              </span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-400">{t('currentModel')}:</span>
              <span style={{ color: 'var(--color-brand-light)' }} className="font-mono text-[11px] truncate max-w-[200px]">{activeModel}</span>
            </div>
          </div>

          {/* Developer Settings Toggle Section */}
          <div className="rounded-xl bg-black/40 border border-white/10 p-3.5 flex items-center justify-between">
            <div className="flex items-center gap-2.5">
              <div 
                style={{ backgroundColor: 'var(--color-brand-bg-dark)', color: 'var(--color-brand-light)' }}
                className="p-2 rounded-xl"
              >
                <FiTerminal size={18} />
              </div>
              <div>
                <div className="text-xs font-bold text-white">{t('devSettingsSection')}</div>
                <div className="text-[10px] text-slate-400">{t('devSettingsDesc')}</div>
              </div>
            </div>
            
            <button
              type="button"
              onClick={onToggleDevMode}
              style={{ backgroundColor: devModeEnabled ? 'var(--color-brand)' : 'rgba(255,255,255,0.2)' }}
              className={`w-11 h-6 rounded-full transition-colors p-1 flex items-center cursor-pointer ${
                devModeEnabled ? 'justify-end shadow-sm' : 'justify-start'
              }`}
            >
              <div className="w-4 h-4 rounded-full bg-white shadow-md" />
            </button>
          </div>

          {/* Close Button */}
          <button
            onClick={onClose}
            style={{ 
              background: 'linear-gradient(135deg, var(--color-brand) 0%, var(--color-brand-dark) 100%)',
              boxShadow: '0 4px 15px var(--color-brand-glow)'
            }}
            className="w-full py-2.5 rounded-xl text-white font-bold text-xs transition-all shadow-lg hover:brightness-110 cursor-pointer"
          >
            {t('close')}
          </button>
        </div>

      </div>
    </div>
  );
}
