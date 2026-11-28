import React, { useState, useEffect } from 'react';
import { FiLock, FiCheck, FiCheckCircle, FiX, FiPhone } from 'react-icons/fi';
import { useI18n } from '../../hooks/useI18n.js';

export default function PermissionBanner({
  pendingPermission,
  onResolvePermission
}) {
  const { t } = useI18n();
  const [waPhone, setWaPhone] = useState('');
  const [waError, setWaError] = useState('');

  useEffect(() => {
    setWaPhone('');
    setWaError('');
  }, [pendingPermission?.capability, pendingPermission?.reason]);

  if (!pendingPermission) return null;

  if (pendingPermission.capability === 'whatsapp_phone') {
    const handleConfirmPhone = (e) => {
      e?.preventDefault();
      const norm = waPhone.replace(/[٠-٩]/g, d => String('٠١٢٣٤٥٦٧٨٩'.indexOf(d))).replace(/[^\d+]/g, '');
      const digits = norm.replace(/\D/g, '');
      if (digits.length < 8 || digits.length > 15) {
        setWaError(t('waPhoneError'));
        return;
      }
      onResolvePermission('whatsapp_phone', true, norm.startsWith('+') ? norm : `+${digits}`);
    };

    return (
      <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-md p-4 animate-in fade-in">
        <form
          onSubmit={handleConfirmPhone}
          style={{
            backgroundColor: 'rgba(15, 23, 42, 0.97)',
            borderColor: 'rgba(16, 185, 129, 0.55)',
            boxShadow: '0 20px 50px rgba(0, 0, 0, 0.85)'
          }}
          className="w-full max-w-md rounded-2xl border p-5 space-y-4 text-start"
        >
          <div className="flex items-center gap-3">
            <div className="p-2.5 rounded-xl bg-emerald-500/20 border border-emerald-500/40 text-emerald-300 shrink-0">
              <FiPhone size={18} />
            </div>
            <div>
              <h3 className="font-bold text-emerald-200 text-sm">{t('waPhoneTitle')}</h3>
              <p className="text-xs text-slate-300 mt-0.5 leading-relaxed">
                {pendingPermission.reason || t('waPhoneDefaultReason')}
              </p>
            </div>
          </div>

          <div className="space-y-1.5">
            <input
              type="tel"
              dir="ltr"
              autoFocus
              value={waPhone}
              onChange={(e) => { setWaPhone(e.target.value); setWaError(''); }}
              placeholder="+963 9XX XXX XXX"
              className="w-full px-3.5 py-2.5 rounded-xl bg-black/50 border border-white/20 focus:border-emerald-400 outline-none text-white text-sm font-mono tracking-wide"
            />
            {waError && <p className="text-[11px] text-rose-400 font-medium">{waError}</p>}
          </div>

          <div className="flex items-center justify-end gap-2 pt-1">
            <button
              type="button"
              onClick={() => onResolvePermission('whatsapp_phone', false, null)}
              className="px-3.5 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-semibold cursor-pointer border border-white/10"
            >
              {t('continueWithoutWa')}
            </button>
            <button
              type="submit"
              className="flex items-center gap-1.5 px-4 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-bold cursor-pointer shadow-lg border border-emerald-400/30"
            >
              <FiCheck size={14} />
              <span>{t('confirmAndStart')}</span>
            </button>
          </div>
        </form>
      </div>
    );
  }

  return (
    <div 
      style={{
        backgroundColor: 'rgba(15, 23, 42, 0.94)',
        borderColor: 'rgba(245, 158, 11, 0.55)',
        boxShadow: '0 12px 32px rgba(0, 0, 0, 0.75), inset 0 1px 0 rgba(255, 255, 255, 0.12)'
      }}
      className="mx-3 mt-2 p-3.5 rounded-2xl border backdrop-blur-2xl flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs select-none animate-in fade-in slide-in-from-top-2 z-20"
    >
      <div className="flex items-start sm:items-center gap-3 min-w-0 flex-1">
        <div className="p-2 rounded-xl bg-amber-500/20 border border-amber-500/40 text-amber-300 shrink-0 shadow-inner">
          <FiLock size={16} />
        </div>
        <div className="min-w-0 flex-1">
          <div className="font-bold text-amber-200 text-xs mb-0.5 tracking-wide">{t('permRequired')}</div>
          <div 
            style={{ overflowWrap: 'anywhere', wordBreak: 'break-word' }}
            className="text-[11.5px] text-slate-100 font-medium leading-relaxed break-words"
          >
            {pendingPermission.reason || pendingPermission.capability}
          </div>
        </div>
      </div>

      <div className="flex items-center gap-2 shrink-0 self-end sm:self-center">
        <button
          onClick={() => onResolvePermission(pendingPermission.capability, true)}
          className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white font-bold transition-all cursor-pointer text-xs shadow-lg border border-emerald-400/30 active:scale-95"
        >
          <FiCheck size={13} />
          <span>{t('allowOnce')}</span>
        </button>

        <button
          onClick={() => onResolvePermission(pendingPermission.capability, true)}
          className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-emerald-900/90 hover:bg-emerald-700 text-emerald-100 font-semibold transition-all cursor-pointer text-xs border border-emerald-500/40 shadow-md active:scale-95"
        >
          <FiCheckCircle size={13} />
          <span>{t('allowAlways')}</span>
        </button>

        <button
          onClick={() => onResolvePermission(pendingPermission.capability, false)}
          className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-rose-900/90 hover:bg-rose-700 text-rose-100 font-semibold transition-all cursor-pointer text-xs border border-rose-500/40 shadow-md active:scale-95"
        >
          <FiX size={13} />
          <span>{t('denyPerm')}</span>
        </button>
      </div>
    </div>
  );
}

