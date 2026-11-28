import React, { useEffect, useState } from 'react';
import {
  FiCpu, FiFolder, FiCheckCircle, FiAlertCircle, FiRefreshCw, FiPlus, FiTrash2, FiSave, FiServer, FiDatabase, FiDownload
} from 'react-icons/fi';
import { useI18n } from '../hooks/useI18n.js';
import { ProBadge, ProFeatureBanner } from './ProBadge.jsx';

export default function IntegrationsSettingsSection({
  integrationsConfig,
  comfyResolvedOutputDir,
  comfyTestResult,
  proStatus,
  brainPackResult,
  onInstallBrainPack,
  onSaveIntegrations,
  onTestComfyUI,
  onOpenExplorer,
  backendConnected = true,
}) {
  const { t, lang } = useI18n();
  const [installingPackId, setInstallingPackId] = useState(null);
  const hasBrainPro = Boolean(proStatus?.features?.pro_brain_packs);
  const brainStats = proStatus?.brain_stats || null;
  const availablePacks = Array.isArray(proStatus?.available_brain_packs) ? proStatus.available_brain_packs : [];

  useEffect(() => {
    if (brainPackResult) {
      setInstallingPackId(null);
    }
  }, [brainPackResult]);

  const [comfyEnabled, setComfyEnabled] = useState(true);
  const [comfyUrl, setComfyUrl] = useState('http://127.0.0.1:8188');
  const [comfyOutputDir, setComfyOutputDir] = useState('data/comfyui_outputs');
  const [comfyTimeout, setComfyTimeout] = useState(300);

  const [mcpEnabled, setMcpEnabled] = useState(false);
  const [mcpServers, setMcpServers] = useState([]);
  const [newMcpName, setNewMcpName] = useState('');
  const [newMcpUrl, setNewMcpUrl] = useState('');
  const [testing, setTesting] = useState(false);
  const [savedNotice, setSavedNotice] = useState(false);

  useEffect(() => {
    if (!integrationsConfig) return;
    if (integrationsConfig.comfyui) {
      setComfyEnabled(integrationsConfig.comfyui.enabled !== false);
      setComfyUrl(integrationsConfig.comfyui.base_url || 'http://127.0.0.1:8188');
      setComfyOutputDir(integrationsConfig.comfyui.output_dir || 'data/comfyui_outputs');
      setComfyTimeout(Number(integrationsConfig.comfyui.timeout_sec) || 300);
    }
    if (integrationsConfig.mcp) {
      setMcpEnabled(Boolean(integrationsConfig.mcp.enabled));
      setMcpServers(Array.isArray(integrationsConfig.mcp.servers) ? integrationsConfig.mcp.servers : []);
    }
  }, [integrationsConfig]);

  useEffect(() => {
    if (comfyTestResult) {
      setTesting(false);
    }
  }, [comfyTestResult]);

  const handleSave = () => {
    if (typeof onSaveIntegrations === 'function') {
      onSaveIntegrations({
        comfyui: {
          enabled: comfyEnabled,
          base_url: comfyUrl.trim() || 'http://127.0.0.1:8188',
          output_dir: comfyOutputDir.trim() || 'data/comfyui_outputs',
          timeout_sec: Number(comfyTimeout) || 300,
        },
        mcp: {
          enabled: mcpEnabled,
          servers: mcpServers,
        },
      });
      setSavedNotice(true);
      setTimeout(() => setSavedNotice(false), 2000);
    }
  };

  const handleTestComfy = () => {
    setTesting(true);
    if (typeof onTestComfyUI === 'function') {
      onTestComfyUI(comfyUrl.trim() || 'http://127.0.0.1:8188');
    }
    setTimeout(() => setTesting(false), 6000);
  };

  const handleAddMcp = () => {
    const name = newMcpName.trim();
    const url = newMcpUrl.trim();
    if (!name || !url) return;
    setMcpServers(prev => [...prev, { id: `mcp-${Date.now()}`, name, url, enabled: true }]);
    setNewMcpName('');
    setNewMcpUrl('');
  };

  const fieldCls = 'w-full bg-black/40 border border-white/10 rounded-xl px-3.5 py-2 text-xs text-slate-200 focus:outline-none focus:border-sky-500/50 placeholder:text-slate-600 font-mono';

  return (
    <div className="space-y-6 animate-in fade-in duration-200">
      {/* ComfyUI Local Integration */}
      <section>
        <div className="flex items-center justify-between mb-3">
          <h3 style={{ color: 'var(--color-brand)' }} className="text-xs font-bold uppercase tracking-wider flex items-center gap-2">
            <FiCpu className="w-4 h-4" />
            {t('comfyUiSectionTitle')}
          </h3>
          <button
            type="button"
            onClick={() => setComfyEnabled(v => !v)}
            style={{ backgroundColor: comfyEnabled ? 'var(--color-brand)' : '#334155' }}
            className="relative inline-flex h-6 w-11 items-center rounded-full transition-colors cursor-pointer"
          >
            <span className={`inline-block h-4 w-4 transform rounded-full bg-white transition-transform ${comfyEnabled ? 'translate-x-6' : 'translate-x-1'}`} />
          </button>
        </div>

        <div style={{ borderColor: 'var(--color-brand-border)' }} className="bg-slate-900/60 rounded-2xl p-4 border space-y-3">
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <div className="sm:col-span-2">
              <label className="block text-[11px] text-slate-400 mb-1">
                {t('comfyUiServerUrlLabel')}
              </label>
              <input
                dir="ltr"
                type="text"
                value={comfyUrl}
                onChange={(e) => setComfyUrl(e.target.value)}
                placeholder="http://127.0.0.1:8188"
                className={fieldCls}
              />
            </div>
            <div>
              <label className="block text-[11px] text-slate-400 mb-1">
                {t('comfyUiTimeoutLabel')}
              </label>
              <input
                dir="ltr"
                type="number"
                min="30"
                max="3600"
                value={comfyTimeout}
                onChange={(e) => setComfyTimeout(e.target.value)}
                className={fieldCls}
              />
            </div>
          </div>

          <div>
            <label className="block text-[11px] text-slate-400 mb-1">
              {t('comfyUiOutputFolderLabel')}
            </label>
            <div className="flex items-center gap-2">
              <input
                dir="ltr"
                type="text"
                value={comfyOutputDir}
                onChange={(e) => setComfyOutputDir(e.target.value)}
                placeholder="data/comfyui_outputs"
                className={`${fieldCls} flex-1`}
              />
              <button
                type="button"
                onClick={() => onOpenExplorer && onOpenExplorer(comfyResolvedOutputDir || comfyOutputDir)}
                className="flex items-center gap-1.5 px-3 py-2 rounded-xl bg-white/5 hover:bg-white/10 border border-white/15 text-slate-200 text-xs font-medium cursor-pointer shrink-0"
                title={t('openOutputFolder')}
              >
                <FiFolder className="w-3.5 h-3.5 text-amber-400" />
                <span>{t('openFolderShort')}</span>
              </button>
            </div>
          </div>

          <div className="flex items-center justify-between gap-2 pt-1 flex-wrap">
            <button
              type="button"
              disabled={!backendConnected || testing}
              onClick={handleTestComfy}
              className="flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-sky-500/15 hover:bg-sky-500/25 border border-sky-500/35 text-sky-300 text-xs font-semibold cursor-pointer disabled:opacity-40"
            >
              <FiRefreshCw className={`w-3.5 h-3.5 ${testing ? 'animate-spin' : ''}`} />
              <span>{testing ? t('testingShort') : t('testComfyUiConn')}</span>
            </button>

            <button
              type="button"
              disabled={!backendConnected}
              onClick={handleSave}
              style={{ borderColor: 'var(--color-brand)', backgroundColor: 'var(--color-brand-bg-dark)' }}
              className="flex items-center gap-1.5 px-4 py-2 rounded-xl border text-xs font-semibold text-white cursor-pointer hover:brightness-110"
            >
              <FiSave className="w-3.5 h-3.5" />
              <span>{savedNotice ? t('savedNoticeShort') : t('saveIntegrations')}</span>
            </button>
          </div>

          {comfyTestResult && (
            <div className={`p-2.5 rounded-xl border text-xs flex items-center gap-2 ${
              comfyTestResult.ok
                ? 'bg-emerald-500/15 border-emerald-500/35 text-emerald-300'
                : 'bg-rose-500/15 border-rose-500/35 text-rose-300'
            }`}>
              {comfyTestResult.ok ? <FiCheckCircle className="w-4 h-4 shrink-0" /> : <FiAlertCircle className="w-4 h-4 shrink-0" />}
              <span className="break-words">{comfyTestResult.message}</span>
            </div>
          )}
        </div>
      </section>

      {/* MCP Servers Section */}
      <section>
        <div className="flex items-center justify-between mb-3">
          <h3 style={{ color: 'var(--color-brand)' }} className="text-xs font-bold uppercase tracking-wider flex items-center gap-2">
            <FiServer className="w-4 h-4" />
            {t('mcpSectionTitle')}
          </h3>
          <button
            type="button"
            onClick={() => setMcpEnabled(v => !v)}
            style={{ backgroundColor: mcpEnabled ? 'var(--color-brand)' : '#334155' }}
            className="relative inline-flex h-6 w-11 items-center rounded-full transition-colors cursor-pointer"
          >
            <span className={`inline-block h-4 w-4 transform rounded-full bg-white transition-transform ${mcpEnabled ? 'translate-x-6' : 'translate-x-1'}`} />
          </button>
        </div>

        <div style={{ borderColor: 'var(--color-brand-border)' }} className="bg-slate-900/60 rounded-2xl p-4 border space-y-3">
          <p className="text-[11px] text-slate-400 leading-relaxed">
            {t('mcpSectionDesc')}
          </p>

          {mcpServers.length > 0 && (
            <div className="space-y-1.5">
              {mcpServers.map((srv) => (
                <div key={srv.id} className="flex items-center justify-between gap-2 px-3 py-2 rounded-xl bg-black/35 border border-white/10 text-xs">
                  <div className="min-w-0 flex-1">
                    <div className="font-semibold text-white truncate">{srv.name}</div>
                    <div className="text-[10px] font-mono text-slate-400 truncate" dir="ltr">{srv.url}</div>
                  </div>
                  <button
                    type="button"
                    onClick={() => setMcpServers(prev => prev.filter(x => x.id !== srv.id))}
                    className="p-1.5 rounded-lg hover:bg-rose-500/20 text-slate-400 hover:text-rose-300 cursor-pointer"
                    title={t('removeItem')}
                  >
                    <FiTrash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              ))}
            </div>
          )}

          <div className="grid grid-cols-1 sm:grid-cols-5 gap-2">
            <input
              type="text"
              value={newMcpName}
              onChange={(e) => setNewMcpName(e.target.value)}
              placeholder={t('mcpServerNamePlaceholder')}
              className={`${fieldCls} sm:col-span-2`}
            />
            <input
              dir="ltr"
              type="text"
              value={newMcpUrl}
              onChange={(e) => setNewMcpUrl(e.target.value)}
              placeholder="http://127.0.0.1:8080/mcp"
              className={`${fieldCls} sm:col-span-2`}
            />
            <button
              type="button"
              onClick={handleAddMcp}
              className="flex items-center justify-center gap-1 px-3 py-2 rounded-xl bg-emerald-500/20 hover:bg-emerald-500/30 border border-emerald-500/40 text-emerald-300 text-xs font-semibold cursor-pointer"
            >
              <FiPlus className="w-3.5 h-3.5" />
              <span>{t('addShort')}</span>
            </button>
          </div>
        </div>
      </section>

      {/* BrainDB Knowledge Engine & Pro Packs Section */}
      <section>
        <div className="flex items-center justify-between mb-3">
          <h3 style={{ color: 'var(--color-brand)' }} className="text-xs font-bold uppercase tracking-wider flex items-center gap-2">
            <FiDatabase className="w-4 h-4" />
            <span>{t('brainDbSectionTitle')}</span>
          </h3>
          <ProBadge locked={!hasBrainPro} />
        </div>

        <div style={{ borderColor: 'var(--color-brand-border)' }} className="bg-slate-900/60 rounded-2xl p-4 border space-y-3.5">
          <p className="text-[11px] text-slate-300 leading-relaxed">
            {t('brainDbCoreActiveDesc')}
          </p>

          {brainStats && (
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
              {[
                { label: t('brainStatPlaybooks'), val: brainStats.playbooks ?? 0 },
                { label: t('brainStatRecipes'), val: brainStats.tool_recipes ?? 0 },
                { label: t('brainStatFixes'), val: brainStats.error_solutions ?? 0 },
                { label: t('brainStatSkills'), val: brainStats.skills_catalog ?? 0 },
              ].map((st) => (
                <div key={st.label} className="px-3 py-2 rounded-xl bg-black/35 border border-white/10 text-center">
                  <div className="text-sm font-bold text-sky-300 font-mono">{st.val}</div>
                  <div className="text-[10px] text-slate-400">{st.label}</div>
                </div>
              ))}
            </div>
          )}

          <div className="pt-2.5 border-t border-slate-800 space-y-2.5">
            <div className="flex items-center justify-between gap-2">
              <span className="text-xs font-semibold text-amber-200 flex items-center gap-1.5">
                <span>{t('brainProPacksTitle')}</span>
                <ProBadge locked={!hasBrainPro} />
              </span>
            </div>

            {!hasBrainPro ? (
              <ProFeatureBanner
                title={t('brainProPacksTitle')}
                description={t('brainProLockedDesc')}
              />
            ) : (
              <div className="space-y-2">
                {availablePacks.map((pack) => {
                  const packTitle = lang === 'ar' ? (pack.name_ar || pack.name) : lang === 'de' ? (pack.name_de || pack.name) : pack.name;
                  const packDesc = lang === 'ar' ? (pack.desc_ar || pack.desc) : lang === 'de' ? (pack.desc_de || pack.desc) : pack.desc;
                  const isBusy = installingPackId === pack.id;
                  return (
                    <div key={pack.id} className="flex items-center justify-between gap-3 p-3 rounded-xl bg-black/35 border border-emerald-500/25">
                      <div className="min-w-0 flex-1 space-y-0.5">
                        <div className="text-xs font-bold text-white flex items-center gap-2">
                          <span>{packTitle}</span>
                          <span className="text-[10px] font-mono text-slate-400">({pack.size_kb} KB)</span>
                        </div>
                        {packDesc && <p className="text-[11px] text-slate-400 leading-snug">{packDesc}</p>}
                      </div>
                      <button
                        type="button"
                        disabled={!backendConnected || isBusy}
                        onClick={() => {
                          setInstallingPackId(pack.id);
                          if (typeof onInstallBrainPack === 'function') onInstallBrainPack(pack.id);
                        }}
                        className="flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-emerald-500/20 hover:bg-emerald-500/30 border border-emerald-500/40 text-emerald-300 text-xs font-semibold cursor-pointer shrink-0 disabled:opacity-45"
                      >
                        <FiDownload className={`w-3.5 h-3.5 ${isBusy ? 'animate-bounce' : ''}`} />
                        <span>{isBusy ? t('brainInstallingPack') : t('brainInstallPackBtn')}</span>
                      </button>
                    </div>
                  );
                })}
              </div>
            )}

            {brainPackResult && (
              <div className={`p-2.5 rounded-xl border text-xs flex items-center gap-2 ${
                brainPackResult.ok
                  ? 'bg-emerald-500/15 border-emerald-500/35 text-emerald-300'
                  : 'bg-rose-500/15 border-rose-500/35 text-rose-300'
              }`}>
                {brainPackResult.ok ? <FiCheckCircle className="w-4 h-4 shrink-0" /> : <FiAlertCircle className="w-4 h-4 shrink-0" />}
                <span>{brainPackResult.ok ? t('brainPackInstalledMsg') : brainPackResult.error}</span>
              </div>
            )}
          </div>
        </div>
      </section>
    </div>
  );
}
