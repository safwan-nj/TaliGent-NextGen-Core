import React, { useState, useEffect, useRef } from 'react';
import { 
  FiSettings, 
  FiCheckCircle, 
  FiEye, 
  FiEyeOff, 
  FiGlobe, 
  FiChevronDown, 
  FiX, 
  FiCpu, 
  FiSave,
  FiRefreshCw,
  FiAlertCircle,
  FiPlus,
  FiTrash2,
  FiCheck,
  FiShield,
  FiLayers
} from 'react-icons/fi';
import { FaWhatsapp } from 'react-icons/fa';
import useI18n from '../hooks/useI18n';
import { APP_CONFIG } from '../constants/config.js';
import WhatsAppSettingsSection from './WhatsAppSettingsSection.jsx';
import IntegrationsSettingsSection from './IntegrationsSettingsSection.jsx';

// --- Helper Component: Solid Dropdown (100% Opaque, Click-Outside-Safe) ---
const SolidDropdown = ({ options, value, onChange, label, placeholder }) => {
  const [isOpen, setIsOpen] = useState(false);
  const ref = useRef(null);

  useEffect(() => {
    const handleClick = (e) => {
      if (ref.current && !ref.current.contains(e.target)) {
        setIsOpen(false);
      }
    };
    document.addEventListener('mousedown', handleClick);
    return () => document.removeEventListener('mousedown', handleClick);
  }, []);

  const selectedOpt = options.find((opt) => opt.value === value);
  const displayLabel = selectedOpt ? selectedOpt.label : (value || placeholder || '');

  return (
    <div className="relative w-full mb-4" ref={ref}>
      {/* Label */}
      {label && (
        <label className="block text-xs font-medium text-slate-400 uppercase tracking-wider mb-2">
          {label}
        </label>
      )}

      {/* Trigger Button */}
      <button
        type="button"
        onClick={() => setIsOpen(!isOpen)}
        style={{
          borderColor: isOpen ? 'var(--color-brand)' : 'var(--color-brand-border)',
          boxShadow: isOpen ? '0 0 10px var(--color-brand-glow)' : undefined
        }}
        className="w-full flex items-center justify-between bg-black/40 hover:bg-black/50 border border-white/10 hover:border-white/20 rounded-xl px-4 py-3 text-sm font-medium transition-all duration-200 focus:outline-none cursor-pointer"
      >
        <span className="text-slate-200 truncate">{displayLabel}</span>
        <FiChevronDown className={`w-4 h-4 text-slate-400 flex-shrink-0 transition-transform duration-200 ${isOpen ? 'rotate-180' : ''}`} />
      </button>

      {/* Dropdown Menu - 100% Solid Opaque (No bleeding through) */}
      {isOpen && (
        <div className="absolute left-0 right-0 top-full mt-2 z-[999] animate-in fade-in zoom-in duration-200 shadow-2xl">
          <ul 
            style={{ borderColor: 'var(--color-brand-border)' }}
            className="bg-slate-900 border shadow-2xl rounded-xl overflow-hidden text-slate-100 max-h-60 overflow-y-auto divide-y divide-slate-800/60 custom-scrollbar"
          >
            {options.map((opt) => {
              const isSelected = value === opt.value;
              return (
                <li
                  key={opt.value}
                  onClick={() => {
                    onChange(opt.value);
                    setIsOpen(false);
                  }}
                  style={isSelected ? { backgroundColor: 'var(--color-brand-bg-dark)', color: 'var(--color-brand-light)' } : undefined}
                  className="px-4 py-3 text-sm cursor-pointer transition-colors hover:bg-white/10 flex items-center justify-between"
                >
                  <span className={`truncate ${isSelected ? 'font-semibold' : ''}`}>{opt.label}</span>
                  {isSelected && <FiCheckCircle className="w-4 h-4 flex-shrink-0" style={{ color: 'var(--color-brand)' }} />}
                </li>
              );
            })}
          </ul>
        </div>
      )}
    </div>
  );
};

// --- Helper Component: Toggle Switch ---
const ToggleSwitch = ({ checked, onChange, label }) => (
  <div className="flex items-center justify-between py-3 border-b border-slate-800/50 last:border-0">
    {label && <span className="text-sm text-slate-300 font-medium">{label}</span>}
    <button
      type="button"
      onClick={() => onChange(!checked)}
      style={{
        backgroundColor: checked ? 'var(--color-brand)' : '#334155',
        boxShadow: checked ? '0 0 12px var(--color-brand-glow)' : undefined
      }}
      className="relative inline-flex h-6 w-11 items-center rounded-full transition-colors duration-200 focus:outline-none"
    >
      <span
        className={`inline-block h-4 w-4 transform rounded-full bg-white transition-transform duration-200 shadow-sm ${checked ? 'translate-x-6' : 'translate-x-1'}`}
      />
    </button>
  </div>
);

// --- Main Component: SettingsModal ---
export default function SettingsModal({ 
  isOpen, 
  onClose, 
  providersConfig, 
  settings, 
  onSave, 
  onSaveSettings,
  onTestConnection,
  whatsappStatus,
  onWhatsAppCommand,
  proStatus,
  brainPackResult,
  onInstallBrainPack,
  integrationsConfig,
  comfyResolvedOutputDir,
  comfyTestResult,
  onSaveIntegrations,
  onTestComfyUI,
  onOpenExplorer,
  isBackendConnected
}) {
  const { t, language, changeLanguage, isRtl } = useI18n();

  // State for form data
  const [formData, setFormData] = useState({
    provider: 'LM Studio Local',
    baseUrl: 'http://127.0.0.1:1234/v1',
    apiKey: '',
    modelName: '',
    autoCompaction: true,
    compactionThreshold: 75,
    maxSteps: 20,
    yoloMode: false,
    autoApproveFileEdit: false,
    manualConfirmSensitive: true,
  });

  // Saved Multi-Provider Profiles Dictionary: { [providerName]: { baseUrl, apiKey, modelName, fetchedModels } }
  const [providerProfiles, setProviderProfiles] = useState({});
  const [addedFeedback, setAddedFeedback] = useState(false);

  // Named / Multiple Custom Provider State
  const [isCustomProvider, setIsCustomProvider] = useState(false);
  const [customProviderName, setCustomProviderName] = useState('');
  const [editingCustomKey, setEditingCustomKey] = useState('');
  const [customNameError, setCustomNameError] = useState('');

  const isPresetProvider = (name) => Boolean(name && name !== 'Custom Provider' && APP_CONFIG.PROVIDER_PRESETS?.[name]);

  // UI States
  const [activeTab, setActiveTab] = useState('providers'); // 'providers' | 'whatsapp' | 'system'
  const [isSaving, setIsSaving] = useState(false);
  const [showApiKey, setShowApiKey] = useState(false);
  const [saveSuccess, setSaveSuccess] = useState(false);

  // Live Connection Test & Fetched Models State
  const [isTestingConnection, setIsTestingConnection] = useState(false);
  const [connectionStatus, setConnectionStatus] = useState(null);
  const [fetchedModels, setFetchedModels] = useState([]);
  const whatsappSaveRef = useRef(null);

  // Load settings and all saved provider profiles when modal opens
  useEffect(() => {
    if (isOpen) {
      let parsed = {};
      try {
        const savedSettings = localStorage.getItem('taligent_system_settings');
        if (savedSettings) parsed = JSON.parse(savedSettings);
      } catch (e) {
        console.error("Failed to parse settings", e);
      }

      const initialProvider = parsed.provider || providersConfig?.currentProvider || 'LM Studio Local';
      let savedProfiles = {};
      try {
        savedProfiles = JSON.parse(localStorage.getItem('taligent_provider_profiles') || '{}');
      } catch {}

      const preset = APP_CONFIG.PROVIDER_PRESETS?.[initialProvider];
      const profile = savedProfiles[initialProvider] || {};

      // Ensure the initial active provider exists in savedProfiles
      if (!savedProfiles[initialProvider]) {
        savedProfiles[initialProvider] = {
          baseUrl: parsed.baseUrl || preset?.baseUrl || 'http://127.0.0.1:1234/v1',
          apiKey: parsed.apiKey || '',
          modelName: parsed.modelName || '',
          fetchedModels: Array.isArray(parsed.fetchedModels) ? parsed.fetchedModels : []
        };
      }

      setProviderProfiles(savedProfiles);

      const initialIsCustom = !isPresetProvider(initialProvider);
      setIsCustomProvider(initialIsCustom);
      setCustomProviderName(initialIsCustom && initialProvider !== 'Custom Provider' ? initialProvider : '');
      setEditingCustomKey(initialIsCustom && savedProfiles[initialProvider] ? initialProvider : '');
      setCustomNameError('');

      setFormData({
        provider: initialProvider,
        baseUrl: profile.baseUrl || parsed.baseUrl || preset?.baseUrl || 'http://127.0.0.1:1234/v1',
        apiKey: profile.apiKey ?? parsed.apiKey ?? '',
        modelName: profile.modelName || parsed.modelName || '',
        autoCompaction: parsed.autoCompaction ?? settings?.autoCompaction ?? true,
        compactionThreshold: parsed.compactionThreshold ?? settings?.compactionThreshold ?? 75,
        maxSteps: parsed.maxSteps ?? settings?.maxSteps ?? 20,
        yoloMode: parsed.yoloMode ?? settings?.yoloMode ?? false,
        autoApproveFileEdit: parsed.autoApproveFileEdit ?? settings?.autoApproveFileEdit ?? false,
        manualConfirmSensitive: parsed.manualConfirmSensitive ?? settings?.manualConfirmSensitive ?? true,
      });

      setFetchedModels(Array.isArray(profile.fetchedModels) ? profile.fetchedModels : []);
      setConnectionStatus(null);
    }
  }, [isOpen, providersConfig, settings]);

  // Start a brand-new named custom provider without touching any existing saved provider
  const startNewCustomProvider = () => {
    // Persist outgoing named provider edits safely first
    const outgoingKey = isCustomProvider
      ? (editingCustomKey || customProviderName.trim())
      : formData.provider;
    if (outgoingKey && outgoingKey !== 'Custom Provider') {
      setProviderProfiles(prev => {
        const updated = {
          ...prev,
          [outgoingKey]: {
            ...(prev[outgoingKey] || {}),
            baseUrl: formData.baseUrl,
            apiKey: formData.apiKey,
            modelName: formData.modelName,
            fetchedModels
          }
        };
        try { localStorage.setItem('taligent_provider_profiles', JSON.stringify(updated)); } catch {}
        return updated;
      });
    }
    setIsCustomProvider(true);
    setEditingCustomKey('');
    setCustomProviderName('');
    setCustomNameError('');
    setConnectionStatus(null);
    setFetchedModels([]);
    setFormData(prev => ({
      ...prev,
      provider: 'Custom Provider',
      baseUrl: 'http://localhost:8000/v1',
      apiKey: '',
      modelName: ''
    }));
  };

  // Switch between providers in the form (or click a saved provider card)
  const selectProviderInForm = (targetProvider, fromDropdown = false) => {
    if (fromDropdown && targetProvider === 'Custom Provider') {
      startNewCustomProvider();
      return;
    }

    const preset = APP_CONFIG.PROVIDER_PRESETS?.[targetProvider];
    const outgoingKey = isCustomProvider
      ? (editingCustomKey || customProviderName.trim())
      : formData.provider;

    setProviderProfiles(prevProfiles => {
      const updatedProfiles = { ...prevProfiles };
      // Save current edits of the outgoing provider only if it has a valid distinct key
      if (outgoingKey && outgoingKey !== 'Custom Provider') {
        updatedProfiles[outgoingKey] = {
          ...(prevProfiles[outgoingKey] || {}),
          baseUrl: formData.baseUrl,
          apiKey: formData.apiKey,
          modelName: formData.modelName,
          fetchedModels: fetchedModels
        };
        try {
          localStorage.setItem('taligent_provider_profiles', JSON.stringify(updatedProfiles));
        } catch {}
      }

      const incoming = updatedProfiles[targetProvider] || {};
      const nextModels = Array.isArray(incoming.fetchedModels) ? incoming.fetchedModels : [];
      const targetIsCustom = !isPresetProvider(targetProvider);

      setIsCustomProvider(targetIsCustom);
      setCustomProviderName(targetIsCustom && targetProvider !== 'Custom Provider' ? targetProvider : '');
      setEditingCustomKey(targetIsCustom && updatedProfiles[targetProvider] ? targetProvider : '');
      setCustomNameError('');
      setFetchedModels(nextModels);
      setConnectionStatus(null);

      setFormData(prev => ({
        ...prev,
        provider: targetProvider,
        baseUrl: incoming.baseUrl || preset?.baseUrl || 'http://127.0.0.1:1234/v1',
        apiKey: incoming.apiKey ?? '',
        modelName: incoming.modelName || (nextModels.length > 0 ? nextModels[0] : '')
      }));

      return updatedProfiles;
    });
  };

  const handleChange = (key, value) => {
    if (key === 'provider') {
      selectProviderInForm(value, true);
      return;
    }
    setFormData(prev => ({ ...prev, [key]: value }));
  };

  // Resolve active provider key cleanly (validates distinct name for custom providers)
  const resolveTargetProviderKey = (requireName = true) => {
    if (!isCustomProvider) return formData.provider;
    const trimmed = customProviderName.trim();
    if (!trimmed) {
      if (requireName) {
        setCustomNameError(t('customProviderNameRequired'));
        return null;
      }
      return editingCustomKey || 'Custom Provider';
    }
    if (requireName && isPresetProvider(trimmed)) {
      setCustomNameError(t('customProviderNameRequired'));
      return null;
    }
    setCustomNameError('');
    return trimmed;
  };

  // Add / Update current provider into the multi-provider list without closing the modal
  const handleAddOrUpdateProviderInList = () => {
    const targetKey = resolveTargetProviderKey(true);
    if (!targetKey) return;

    const updated = { ...providerProfiles };
    if (isCustomProvider && editingCustomKey && editingCustomKey !== targetKey) {
      delete updated[editingCustomKey];
    }
    updated[targetKey] = {
      isCustom: isCustomProvider || undefined,
      baseUrl: formData.baseUrl,
      apiKey: formData.apiKey,
      modelName: formData.modelName || (fetchedModels[0] || ''),
      fetchedModels: fetchedModels.length > 0 ? fetchedModels : (formData.modelName ? [formData.modelName] : [])
    };
    setProviderProfiles(updated);
    if (isCustomProvider) {
      setEditingCustomKey(targetKey);
      setFormData(prev => ({ ...prev, provider: targetKey }));
    }
    try {
      localStorage.setItem('taligent_provider_profiles', JSON.stringify(updated));
    } catch {}

    // Also notify parent so modelsList in chat input bar updates immediately
    const payload = {
      ...formData,
      provider: targetKey,
      fetchedModels: updated[targetKey].fetchedModels
    };
    try {
      localStorage.setItem('taligent_system_settings', JSON.stringify(payload));
    } catch {}
    if (typeof onSaveSettings === 'function') {
      onSaveSettings(payload);
    } else if (typeof onSave === 'function') {
      onSave(payload);
    }

    setAddedFeedback(true);
    setTimeout(() => setAddedFeedback(false), 1800);
  };

  // Remove a provider from the saved multi-provider list
  const handleRemoveProviderFromList = (provName, e) => {
    if (e) e.stopPropagation();
    setProviderProfiles(prev => {
      const next = { ...prev };
      delete next[provName];
      try {
        localStorage.setItem('taligent_provider_profiles', JSON.stringify(next));
      } catch {}
      const remainingKeys = Object.keys(next);
      const isActiveDeleted = (formData.provider === provName) || (isCustomProvider && editingCustomKey === provName);
      if (isActiveDeleted && remainingKeys.length > 0) {
        const nextKey = remainingKeys[0];
        const inc = next[nextKey] || {};
        const nextIsCustom = !isPresetProvider(nextKey);
        setIsCustomProvider(nextIsCustom);
        setCustomProviderName(nextIsCustom && nextKey !== 'Custom Provider' ? nextKey : '');
        setEditingCustomKey(nextIsCustom ? nextKey : '');
        setFetchedModels(Array.isArray(inc.fetchedModels) ? inc.fetchedModels : []);
        const nextPayload = {
          ...formData,
          provider: nextKey,
          baseUrl: inc.baseUrl || APP_CONFIG.PROVIDER_PRESETS?.[nextKey]?.baseUrl || 'http://127.0.0.1:1234/v1',
          apiKey: inc.apiKey ?? '',
          modelName: inc.modelName || '',
          fetchedModels: Array.isArray(inc.fetchedModels) ? inc.fetchedModels : []
        };
        setFormData(nextPayload);
        try { localStorage.setItem('taligent_system_settings', JSON.stringify(nextPayload)); } catch {}
        if (typeof onSaveSettings === 'function') onSaveSettings(nextPayload);
      } else if (typeof onSaveSettings === 'function') {
        const currentKey = resolveTargetProviderKey(false) || formData.provider;
        onSaveSettings({ ...formData, provider: currentKey, fetchedModels });
      }
      return next;
    });
  };

  // Trigger live connection test & fetch available models for the entered URL & API key
  const handleTestConnectionClick = async () => {
    setIsTestingConnection(true);
    setConnectionStatus(null);
    const testProviderKey = resolveTargetProviderKey(false) || formData.provider;
    try {
      let res = null;
      if (typeof onTestConnection === 'function') {
        res = await onTestConnection({
          provider: testProviderKey,
          baseUrl: formData.baseUrl,
          apiKey: formData.apiKey
        });
      } else {
        const cleanUrl = (formData.baseUrl || 'http://127.0.0.1:1234/v1').replace(/\/+$/, '');
        const headers = { 'Content-Type': 'application/json' };
        if (formData.apiKey) headers['Authorization'] = `Bearer ${formData.apiKey}`;
        const r = await fetch(`${cleanUrl}/models`, { headers });
        if (!r.ok) {
          res = { ok: false, message: `HTTP ${r.status}`, models: [] };
        } else {
          const data = await r.json();
          const raw = data.data || data.models || [];
          const names = raw
            .map(m => (typeof m === 'string' ? m : (m.id || m.name || '')).replace(/^models\//, ''))
            .filter(Boolean);
          res = { ok: true, message: t('connectionSuccessModels', { count: names.length }), models: names };
        }
      }

      if (res && res.ok) {
        const models = Array.isArray(res.models) ? res.models : [];
        setFetchedModels(models);
        const chosenModel = models.length > 0 && (!formData.modelName || !models.includes(formData.modelName))
          ? models[0]
          : formData.modelName;

        setConnectionStatus({
          ok: true,
          message: res.message || t('connectionSuccessAdded', { count: models.length })
        });

        if (chosenModel !== formData.modelName) {
          setFormData(prev => ({ ...prev, modelName: chosenModel }));
        }

        // Automatically add/update this provider only if it has a valid distinct key
        if (!isCustomProvider || customProviderName.trim()) {
          const saveKey = resolveTargetProviderKey(false);
          if (saveKey) {
            setProviderProfiles(prev => {
              const updated = { ...prev };
              if (isCustomProvider && editingCustomKey && editingCustomKey !== saveKey) {
                delete updated[editingCustomKey];
              }
              updated[saveKey] = {
                isCustom: isCustomProvider || undefined,
                baseUrl: formData.baseUrl,
                apiKey: formData.apiKey,
                modelName: chosenModel,
                fetchedModels: models
              };
              try {
                localStorage.setItem('taligent_provider_profiles', JSON.stringify(updated));
              } catch {}
              return updated;
            });
            if (isCustomProvider) {
              setEditingCustomKey(saveKey);
              setFormData(prev => ({ ...prev, provider: saveKey }));
            }
          }
        }
      } else {
        setConnectionStatus({
          ok: false,
          message: res?.message || t('connectionFailedCheck')
        });
      }
    } catch (err) {
      setConnectionStatus({
        ok: false,
        message: t('connectionFailedReason', { error: err.message })
      });
    } finally {
      setIsTestingConnection(false);
    }
  };

  const handleSave = () => {
    const targetKey = resolveTargetProviderKey(true);
    if (!targetKey) return;

    setIsSaving(true);
    
    const payloadToSave = {
      ...formData,
      provider: targetKey,
      fetchedModels
    };

    // 1. Save to LocalStorage (including per-provider profile)
    try {
      localStorage.setItem('taligent_system_settings', JSON.stringify(payloadToSave));
      const updatedProfiles = { ...providerProfiles };
      if (isCustomProvider && editingCustomKey && editingCustomKey !== targetKey) {
        delete updatedProfiles[editingCustomKey];
      }
      updatedProfiles[targetKey] = {
        isCustom: isCustomProvider || undefined,
        baseUrl: formData.baseUrl,
        apiKey: formData.apiKey,
        modelName: formData.modelName,
        fetchedModels: fetchedModels.length > 0 ? fetchedModels : (formData.modelName ? [formData.modelName] : [])
      };
      setProviderProfiles(updatedProfiles);
      if (isCustomProvider) {
        setEditingCustomKey(targetKey);
        setFormData(prev => ({ ...prev, provider: targetKey }));
      }
      localStorage.setItem('taligent_provider_profiles', JSON.stringify(updatedProfiles));
    } catch (e) {
      console.error(e);
    }

    // 2. Call parent callback
    if (typeof onSaveSettings === 'function') {
      onSaveSettings(payloadToSave);
    } else if (typeof onSave === 'function') {
      onSave(payloadToSave);
    }

    // 3. Automatically trigger WhatsApp settings save as well (unified save button)
    if (whatsappSaveRef.current && typeof whatsappSaveRef.current === 'function') {
      try {
        whatsappSaveRef.current();
      } catch (e) {
        console.warn('Unified WhatsApp save warning:', e);
      }
    }

    setSaveSuccess(true);
    setTimeout(() => {
      setIsSaving(false);
      setSaveSuccess(false);
      onClose();
    }, 600);
  };

  if (!isOpen) return null;

  // Options Data
  const languageOptions = [
    { value: 'ar', label: 'العربية (Arabic)' },
    { value: 'en', label: 'English (US)' },
    { value: 'de', label: 'Deutsch (German)' }
  ];

  const providerPresets = APP_CONFIG.PROVIDER_PRESETS || {};
  const providerOptions = Object.keys(providerPresets).map(key => ({
    value: key,
    label: key === 'Custom Provider' ? t('customProviderPresetOption') : (providerPresets[key].label || key)
  }));

  const fetchedModelOptions = fetchedModels.map(m => ({
    value: m,
    label: m
  }));

  const configuredProvidersList = Object.entries(providerProfiles).filter(
    ([, prof]) => prof && (prof.apiKey || (Array.isArray(prof.fetchedModels) && prof.fetchedModels.length > 0) || prof.modelName || prof.baseUrl)
  );

  const thresholdOptions = [
    { value: 75, label: '75%' },
    { value: 80, label: '80%' },
    { value: 85, label: '85%' },
    { value: 90, label: '90%' }
  ];

  return (
    <div className="fixed inset-0 z-[100] flex items-center justify-center p-[10px] bg-black/70 backdrop-blur-md transition-all duration-300">
      {/* Modal Container */}
      <div 
        dir={isRtl ? 'rtl' : 'ltr'}
        style={{ width: 'calc(100% - 20px)', maxWidth: '1000px', height: 'calc(100% - 20px)', maxHeight: '740px' }}
        className="relative win7-glass win7-window-active rounded-2xl overflow-hidden flex flex-col shadow-2xl"
      >
        
        {/* Header */}
        <div className="flex items-center justify-between px-5 py-3 win7-titlebar flex-shrink-0">
          <div className="flex items-center gap-2.5 text-white font-bold text-sm drop-shadow-md">
            <FiSettings className="w-5 h-5" style={{ color: 'var(--color-brand-light)' }} />
            <h2 className="tracking-wide">{t('settingsTitle')}</h2>
          </div>
          <button 
            type="button"
            onClick={onClose} 
            className="w-8 h-6 flex items-center justify-center win-btn-close text-white transition-all shadow-md cursor-pointer active:scale-95"
            title="Close"
          >
            <FiX className="w-4 h-4" />
          </button>
        </div>

        {/* Navigation Tabs Bar */}
        <div className="flex items-center gap-2 px-5 py-2.5 border-b border-white/10 bg-black/30 backdrop-blur-sm flex-shrink-0 overflow-x-auto custom-scrollbar">
          <button
            type="button"
            onClick={() => setActiveTab('providers')}
            style={activeTab === 'providers' ? {
              borderColor: 'var(--color-brand)',
              backgroundColor: 'var(--color-brand-bg-dark)',
              boxShadow: '0 0 10px var(--color-brand-glow)'
            } : undefined}
            className={`flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-semibold border transition-all cursor-pointer ${
              activeTab === 'providers'
                ? 'text-white border-brand'
                : 'bg-black/30 border-white/10 text-slate-300 hover:bg-white/10 hover:text-white'
            }`}
          >
            <FiCpu className="w-4 h-4" style={{ color: activeTab === 'providers' ? 'var(--color-brand-light)' : undefined }} />
            <span>{t('tabAiProviders')}</span>
            <span className="px-1.5 py-0.5 rounded-full bg-white/10 text-[10px]">
              {configuredProvidersList.length}
            </span>
          </button>

          <button
            type="button"
            onClick={() => setActiveTab('whatsapp')}
            style={activeTab === 'whatsapp' ? {
              borderColor: '#25D366',
              backgroundColor: 'rgba(37, 211, 102, 0.15)',
              boxShadow: '0 0 10px rgba(37, 211, 102, 0.3)'
            } : undefined}
            className={`flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-semibold border transition-all cursor-pointer ${
              activeTab === 'whatsapp'
                ? 'text-emerald-300 border-emerald-500/50'
                : 'bg-black/30 border-white/10 text-slate-300 hover:bg-white/10 hover:text-white'
            }`}
          >
            <FaWhatsapp className="w-4 h-4 text-emerald-400" />
            <span>{t('tabWhatsapp')}</span>
            {whatsappStatus?.state === 'connected' && (
              <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
            )}
          </button>

          <button
            type="button"
            onClick={() => setActiveTab('integrations')}
            style={activeTab === 'integrations' ? {
              borderColor: 'var(--color-brand)',
              backgroundColor: 'var(--color-brand-bg-dark)',
              boxShadow: '0 0 10px var(--color-brand-glow)'
            } : undefined}
            className={`flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-semibold border transition-all cursor-pointer ${
              activeTab === 'integrations'
                ? 'text-white border-brand'
                : 'bg-black/30 border-white/10 text-slate-300 hover:bg-white/10 hover:text-white'
            }`}
          >
            <FiLayers className="w-4 h-4" style={{ color: activeTab === 'integrations' ? 'var(--color-brand-light)' : undefined }} />
            <span>{t('tabIntegrations')}</span>
          </button>

          <button
            type="button"
            onClick={() => setActiveTab('system')}
            style={activeTab === 'system' ? {
              borderColor: 'var(--color-brand)',
              backgroundColor: 'var(--color-brand-bg-dark)',
              boxShadow: '0 0 10px var(--color-brand-glow)'
            } : undefined}
            className={`flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-semibold border transition-all cursor-pointer ${
              activeTab === 'system'
                ? 'text-white border-brand'
                : 'bg-black/30 border-white/10 text-slate-300 hover:bg-white/10 hover:text-white'
            }`}
          >
            <FiShield className="w-4 h-4" style={{ color: activeTab === 'system' ? 'var(--color-brand-light)' : undefined }} />
            <span>{t('tabLanguageSystem')}</span>
          </button>
        </div>

        {/* Scrollable Content */}
        <div className="flex-1 overflow-y-auto p-6 space-y-6 win7-body-container custom-scrollbar">
          
          {/* TAB 1: AI PROVIDERS */}
          {activeTab === 'providers' && (
            <div className="space-y-6 animate-in fade-in duration-200">
              {/* Section: Multi-Provider AI Management */}
              <section>
                <div className="flex items-center justify-between mb-3">
                  <h3 style={{ color: 'var(--color-brand)' }} className="text-xs font-bold uppercase tracking-wider flex items-center gap-2">
                    <FiCpu className="w-4 h-4" /> {t('aiProvider')}
                  </h3>
                  <span className="text-[11px] text-slate-400">
                    {t('addedProvidersCount', { count: configuredProvidersList.length })}
                  </span>
                </div>

            {/* Active / Configured Multi-Providers Cards Bar */}
            {configuredProvidersList.length > 0 && (
              <div className="mb-5 p-3 rounded-2xl bg-slate-900/70 border border-white/10 space-y-2">
                <div className="text-[11px] font-semibold text-slate-300 flex items-center justify-between gap-2 flex-wrap">
                  <span>
                    {t('configuredProvidersHint')}
                  </span>
                  <button
                    type="button"
                    onClick={startNewCustomProvider}
                    className="flex items-center gap-1 px-2.5 py-1 rounded-lg bg-cyan-500/15 hover:bg-cyan-500/25 border border-cyan-400/40 text-cyan-200 text-[11px] font-semibold transition-all cursor-pointer"
                  >
                    <FiPlus className="w-3.5 h-3.5" />
                    <span>{t('addNewCustomProvider')}</span>
                  </button>
                </div>
                <div className="flex flex-wrap gap-2">
                  {configuredProvidersList.map(([provName, prof]) => {
                    const isEditingThis = isCustomProvider
                      ? (editingCustomKey === provName)
                      : (formData.provider === provName);
                    const isCustomEntry = !isPresetProvider(provName) || Boolean(prof?.isCustom);
                    const modelsCount = Array.isArray(prof.fetchedModels) ? prof.fetchedModels.length : (prof.modelName ? 1 : 0);
                    return (
                      <div
                        key={provName}
                        onClick={() => selectProviderInForm(provName, false)}
                        style={isEditingThis ? {
                          borderColor: 'var(--color-brand)',
                          backgroundColor: 'var(--color-brand-bg-dark)',
                          boxShadow: '0 0 12px var(--color-brand-glow)'
                        } : undefined}
                        className={`flex items-center gap-2 px-3 py-1.5 rounded-xl border text-xs cursor-pointer transition-all ${
                          isEditingThis
                            ? 'text-white font-bold'
                            : 'bg-black/40 border-white/10 text-slate-300 hover:bg-white/10 hover:text-white'
                        }`}
                      >
                        <span className={`w-2 h-2 rounded-full ${modelsCount > 0 ? 'bg-emerald-400' : 'bg-amber-400'}`} />
                        <span>{provName}</span>
                        {isCustomEntry && (
                          <span className="px-1.5 py-0.5 rounded-md bg-cyan-500/20 border border-cyan-400/30 text-[10px] text-cyan-200">
                            {t('customProviderBadge')}
                          </span>
                        )}
                        <span className="px-1.5 py-0.5 rounded-md bg-black/40 text-[10px] font-mono text-slate-300">
                          {modelsCount} {t('modelsCountLabel')}
                        </span>
                        {configuredProvidersList.length > 1 && (
                          <button
                            type="button"
                            onClick={(e) => handleRemoveProviderFromList(provName, e)}
                            title={t('removeProvider')}
                            className="p-0.5 rounded hover:bg-red-500/20 text-slate-400 hover:text-red-400 transition-colors cursor-pointer"
                          >
                            <FiTrash2 size={12} />
                          </button>
                        )}
                      </div>
                    );
                  })}
                </div>
              </div>
            )}

            {/* Editor Box for Selected Provider */}
            <div className="p-4 rounded-2xl bg-slate-900/50 border border-white/10 space-y-4">
              <SolidDropdown 
                label={t('selectProviderLabel')} 
                value={isCustomProvider ? 'Custom Provider' : formData.provider}
                options={providerOptions}
                onChange={(val) => handleChange('provider', val)}
              />

              {isCustomProvider && (
                <div>
                  <label className="block text-xs font-medium text-cyan-300 uppercase tracking-wider mb-1.5">
                    {t('customProviderNameLabel')} *
                  </label>
                  <input
                    type="text"
                    value={customProviderName}
                    onChange={(e) => {
                      setCustomProviderName(e.target.value);
                      if (customNameError) setCustomNameError('');
                    }}
                    placeholder={t('customProviderNamePlaceholder')}
                    style={{ borderColor: customNameError ? '#f87171' : 'var(--color-brand-border)' }}
                    className="w-full bg-black/40 border rounded-xl px-4 py-3 text-sm text-slate-100 focus:outline-none focus:border-cyan-400 transition-colors placeholder:text-slate-500"
                  />
                  {customNameError && (
                    <p className="mt-1 text-xs text-red-400">{customNameError}</p>
                  )}
                </div>
              )}

              <div>
                <label className="block text-xs font-medium text-slate-400 uppercase tracking-wider mb-1.5">{t('baseUrl')}</label>
                <input 
                  type="text" 
                  value={formData.baseUrl}
                  onChange={(e) => handleChange('baseUrl', e.target.value)}
                  placeholder="http://127.0.0.1:1234/v1"
                  style={{ borderColor: 'var(--color-brand-border)' }}
                  className="w-full bg-black/40 border border-white/10 focus:border-brand rounded-xl px-4 py-3 text-sm text-slate-200 focus:outline-none transition-colors placeholder:text-slate-600"
                />
              </div>

              <div className="relative">
                <label className="block text-xs font-medium text-slate-400 uppercase tracking-wider mb-1.5">{t('apiKey')}</label>
                <div className="relative">
                  <input 
                    type={showApiKey ? 'text' : 'password'}
                    value={formData.apiKey}
                    onChange={(e) => handleChange('apiKey', e.target.value)}
                    placeholder={t('apiKeyOptionalLocal')}
                    style={{ borderColor: 'var(--color-brand-border)' }}
                    className="w-full bg-slate-900 border rounded-xl px-4 py-3 text-sm text-slate-200 focus:outline-none transition-colors pr-10 focus:ring-1 focus:ring-brand"
                  />
                  <button 
                    type="button"
                    onClick={() => setShowApiKey(!showApiKey)}
                    className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-500 hover:text-slate-300 transition-colors cursor-pointer"
                  >
                    {showApiKey ? (
                      <span key="eye-off"><FiEyeOff className="w-4 h-4"/></span>
                    ) : (
                      <span key="eye-on"><FiEye className="w-4 h-4"/></span>
                    )}
                  </button>
                </div>
              </div>

              {/* Test Connection & Add Provider Buttons */}
              <div className="pt-1">
                <div className="flex items-center gap-2.5 flex-wrap">
                  <button
                    type="button"
                    onClick={handleTestConnectionClick}
                    disabled={isTestingConnection}
                    style={{
                      borderColor: 'var(--color-brand)',
                      backgroundColor: 'var(--color-brand-bg-dark)'
                    }}
                    className="flex items-center gap-2 px-4 py-2.5 rounded-xl border text-xs font-semibold text-white hover:brightness-110 transition-all cursor-pointer disabled:opacity-50 shadow-sm"
                  >
                    <FiRefreshCw className={`w-4 h-4 ${isTestingConnection ? 'animate-spin' : ''}`} style={{ color: 'var(--color-brand-light)' }} />
                    <span>
                      {isTestingConnection
                        ? t('testingAndFetching')
                        : t('testAndFetchModels')}
                    </span>
                  </button>

                  <button
                    type="button"
                    onClick={handleAddOrUpdateProviderInList}
                    className="flex items-center gap-1.5 px-3.5 py-2.5 rounded-xl bg-emerald-500/20 hover:bg-emerald-500/30 border border-emerald-500/40 text-emerald-300 text-xs font-semibold transition-all cursor-pointer"
                  >
                    {addedFeedback ? (
                      <span key="added" className="flex items-center gap-1.5">
                        <FiCheck className="w-4 h-4 text-emerald-400" />
                        <span>{t('providerAdded')}</span>
                      </span>
                    ) : (
                      <span key="add-new" className="flex items-center gap-1.5">
                        <FiPlus className="w-4 h-4" />
                        <span>{t('saveAndAddProvider')}</span>
                      </span>
                    )}
                  </button>
                </div>

                {connectionStatus && (
                  <div
                    className={`mt-2.5 px-3.5 py-2.5 rounded-xl border text-xs flex items-center gap-2 ${
                      connectionStatus.ok
                        ? 'bg-emerald-500/15 border-emerald-500/40 text-emerald-300'
                        : 'bg-red-500/15 border-red-500/40 text-red-300'
                    }`}
                  >
                    {connectionStatus.ok ? (
                      <span key="conn-ok" className="flex-shrink-0"><FiCheckCircle className="w-4 h-4 text-emerald-400" /></span>
                    ) : (
                      <span key="conn-err" className="flex-shrink-0"><FiAlertCircle className="w-4 h-4 text-red-400" /></span>
                    )}
                    <span className="break-all">{connectionStatus.message}</span>
                  </div>
                )}
              </div>

              {/* Model Selection: Dropdown when fetchedModels exist, plus manual input */}
              <div>
                {fetchedModelOptions.length > 0 && (
                  <SolidDropdown
                    label={t('selectModelAvailable', { count: fetchedModelOptions.length })}
                    value={formData.modelName}
                    options={fetchedModelOptions}
                    onChange={(val) => handleChange('modelName', val)}
                    placeholder={t('selectModelPlaceholder')}
                  />
                )}

                <label className="block text-xs font-medium text-slate-400 uppercase tracking-wider mb-1.5">
                  {fetchedModelOptions.length > 0
                    ? t('activeModelCustomLabel')
                    : t('modelName')}
                </label>
                <input 
                  type="text" 
                  value={formData.modelName}
                  onChange={(e) => handleChange('modelName', e.target.value)}
                  placeholder={t('modelIdInputPlaceholder')}
                  style={{ borderColor: 'var(--color-brand-border)' }}
                  className="w-full bg-black/40 border border-white/10 focus:border-brand rounded-xl px-4 py-3 text-sm text-slate-200 focus:outline-none transition-colors placeholder:text-slate-600 font-mono"
                />
              </div>
            </div>
          </section>
        </div>
      )}

      {/* TAB 2: WHATSAPP INTEGRATION */}
      {activeTab === 'whatsapp' && (
        <div className="space-y-6 animate-in fade-in duration-200">
          <WhatsAppSettingsSection
            isOpen={isOpen}
            isRtl={isRtl}
            status={whatsappStatus}
            proStatus={proStatus}
            onCommand={onWhatsAppCommand}
            backendConnected={isBackendConnected !== false}
            saveTriggerRef={whatsappSaveRef}
          />
        </div>
      )}

      {/* TAB 3: INTEGRATIONS (MCP, ComfyUI & BrainDB) */}
      {activeTab === 'integrations' && (
        <IntegrationsSettingsSection
          isRtl={isRtl}
          integrationsConfig={integrationsConfig}
          comfyResolvedOutputDir={comfyResolvedOutputDir}
          comfyTestResult={comfyTestResult}
          proStatus={proStatus}
          brainPackResult={brainPackResult}
          onInstallBrainPack={onInstallBrainPack}
          onSaveIntegrations={onSaveIntegrations}
          onTestComfyUI={onTestComfyUI}
          onOpenExplorer={onOpenExplorer}
          backendConnected={isBackendConnected !== false}
        />
      )}

      {/* TAB 4: SYSTEM, LANGUAGE & SECURITY */}
      {activeTab === 'system' && (
        <div className="space-y-6 animate-in fade-in duration-200">
          {/* Section: Language Selection */}
          <section>
            <h3 style={{ color: 'var(--color-brand)' }} className="text-xs font-bold uppercase tracking-wider mb-4 flex items-center gap-2">
              <FiGlobe className="w-4 h-4" /> {t('language')}
            </h3>
            
            <SolidDropdown 
              value={language}
              options={languageOptions}
              onChange={(val) => changeLanguage(val)}
            />
          </section>

          {/* Section: Context Management */}
          <section>
            <h3 style={{ color: 'var(--color-brand)' }} className="text-xs font-bold uppercase tracking-wider mb-4 flex items-center gap-2">
              <span style={{ backgroundColor: 'var(--color-brand)' }} className="w-2 h-2 rounded-full inline-block"></span> {t('contextTitle') || 'Context Management'}
            </h3>

            <div style={{ borderColor: 'var(--color-brand-border)' }} className="bg-slate-900/60 rounded-2xl p-4 border">
              <ToggleSwitch 
                label={t('autoCompaction')} 
                checked={formData.autoCompaction} 
                onChange={(val) => handleChange('autoCompaction', val)} 
              />
              
              {formData.autoCompaction && (
                <div className="mt-4 pt-3 border-t border-slate-800">
                  <SolidDropdown 
                    label={t('compactionThreshold')}
                    value={formData.compactionThreshold}
                    options={thresholdOptions}
                    onChange={(val) => handleChange('compactionThreshold', val)}
                  />
                </div>
              )}

              <div className="mt-4 pt-3 border-t border-slate-800">
                <SolidDropdown
                  label={t('maxAllowedSteps') || 'الحد الأقصى للخطوات المسموحة (Max Steps)'}
                  value={Number(formData.maxSteps || 20)}
                  options={[
                    { value: 8, label: '8' },
                    { value: 12, label: '12' },
                    { value: 15, label: '15' },
                    { value: 20, label: '20 (Default)' },
                    { value: 28, label: '28' },
                    { value: 40, label: '40' },
                    { value: 60, label: '60' },
                  ]}
                  onChange={(val) => handleChange('maxSteps', Number(val))}
                />
              </div>
            </div>
          </section>

          {/* Section: Security & Approvals */}
          <section>
            <h3 style={{ color: 'var(--color-brand)' }} className="text-xs font-bold uppercase tracking-wider mb-4 flex items-center gap-2">
              <span className="w-2 h-2 rounded-full bg-emerald-400 inline-block"></span> {t('capSecurity') || 'Security & Approvals'}
            </h3>

            <div style={{ borderColor: 'var(--color-brand-border)' }} className="bg-slate-900/60 rounded-2xl p-4 border space-y-1">
              <ToggleSwitch 
                label={t('yoloMode')} 
                checked={formData.yoloMode} 
                onChange={(val) => handleChange('yoloMode', val)} 
              />
              
              <ToggleSwitch 
                label={t('autoApproveFiles')} 
                checked={formData.autoApproveFileEdit} 
                onChange={(val) => handleChange('autoApproveFileEdit', val)} 
              />

              <ToggleSwitch 
                label={t('manualConfirm')} 
                checked={formData.manualConfirmSensitive} 
                onChange={(val) => handleChange('manualConfirmSensitive', val)} 
              />
            </div>
          </section>
        </div>
      )}

        </div>

        {/* Footer Actions */}
        <div className="flex items-center justify-end gap-3 px-6 py-3 border-t border-white/10 bg-black/40 backdrop-blur-md">
          <button 
            type="button"
            onClick={onClose} 
            className="px-5 py-2.5 rounded-xl text-sm font-medium text-slate-400 hover:text-slate-200 hover:bg-slate-800 transition-colors cursor-pointer"
          >
            {t('cancel')}
          </button>
          
          <button 
            type="button"
            onClick={handleSave} 
            disabled={isSaving}
            style={{ 
              background: 'linear-gradient(135deg, var(--color-brand) 0%, var(--color-brand-dark) 100%)',
              boxShadow: '0 4px 15px var(--color-brand-glow)'
            }}
            className="flex items-center gap-2 px-6 py-2.5 rounded-xl text-sm font-medium text-white transition-all hover:brightness-110 disabled:opacity-50 cursor-pointer"
          >
            {saveSuccess ? (
              <span key="saved" className="flex items-center gap-2">
                <FiCheckCircle className="w-4 h-4 text-emerald-300" />
                <span>{t('savedSuccess')}</span>
              </span>
            ) : (
              <span key="save" className="flex items-center gap-2">
                <FiSave className="w-4 h-4" />
                <span>{t('saveSettings')}</span>
              </span>
            )}
          </button>
        </div>

      </div>
    </div>
  );
}
