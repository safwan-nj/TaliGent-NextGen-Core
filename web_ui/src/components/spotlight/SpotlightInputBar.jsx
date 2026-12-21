import VoiceInputModal from '../VoiceInputModal.jsx';
import React, { useState, useRef, useEffect, useMemo } from 'react';
import { 
  FiPlus, FiMonitor, FiChevronDown, FiRotateCw, FiEye, 
  FiNavigation, FiCpu, FiSliders, FiInfo, FiShield, 
  FiVolume2, FiVolumeX, FiSend, FiX, FiCheckCircle, FiSquare,
  FiStar, FiSearch, FiSettings, FiZap
} from 'react-icons/fi';
import { useI18n } from '../../hooks/useI18n.js';
import AddMenuPopup from './AddMenuPopup.jsx';
import SecurityScopePopup from './SecurityScopePopup.jsx';
import DeveloperInfoModal from './DeveloperInfoModal.jsx';
import ToolsDrawerModal from './ToolsDrawerModal.jsx';
import SkillCreatorModal from './SkillCreatorModal.jsx';

export default function SpotlightInputBar({
  onSendMessage,
  onSteer,
  activeModel,
  activeProvider = 'LM Studio Local',
  onSelectModel,
  availableModels = [],
  favoriteModels = [],
  onToggleFavoriteModel,
  onRefreshModels,
  reasoningEnabled = true,
  onToggleReasoning,
  modelEfforts = {},
  onSetModelEffort,
  capabilities,
  onToggleCapability,
  securityScopes = {},
  onToggleSecurityScope,
  autoReviewerEnabled = false,
  onToggleAutoReviewer,
  toolsConfig = {},
  onSaveToolsConfig,
  onSelectProjectFolder,
  onClearChat,
  onOpenSettings,
  onCalibrateScreen,
  isThinking = false,
  isExecuting = false,
  onStopExecution,
  isConnected
}) {
  const { t, dir, isRtl } = useI18n();
  const [inputText, setInputText] = useState('');
  const [attachedFiles, setAttachedFiles] = useState([]);
  const [attachedScreen, setAttachedScreen] = useState(null);
  
  // Popup and modal states
  const [isAddMenuOpen, setIsAddMenuOpen] = useState(false);
  const [isSecurityPopupOpen, setIsSecurityPopupOpen] = useState(false);
  const [isModelDropdownOpen, setIsModelDropdownOpen] = useState(false);
  const [modelSearchQuery, setModelSearchQuery] = useState('');
  const [collapsedProviders, setCollapsedProviders] = useState({});
  const [isDevInfoOpen, setIsDevInfoOpen] = useState(false);
  const [isToolsDrawerOpen, setIsToolsDrawerOpen] = useState(false);
  const [isSkillCreatorOpen, setIsSkillCreatorOpen] = useState(false);
  const [isVoiceModalOpen, setIsVoiceModalOpen] = useState(false);

  const fileInputRef = useRef(null);
  const modelDropdownRef = useRef(null);
  const textareaRef = useRef(null);
  const handleRefreshSingleProvider = (e, provName) => {
    e.stopPropagation();
    if (typeof onRefreshModels === 'function') {
      onRefreshModels(provName);
    }
  };

  const toggleProviderCollapse = (provName) => {
    setCollapsedProviders(prev => ({ ...prev, [provName]: !prev[provName] }));
  };


  // Normalize availableModels into { id, provider, key, isFav }
  const normalizedModels = useMemo(() => {
    const items = [];
    const seen = new Set();

    const pushItem = (raw) => {
      const id = typeof raw === 'object' ? raw.id : raw;
      if (!id) return;
      const provider = (typeof raw === 'object' && raw.provider) ? raw.provider : activeProvider;
      const key = `${provider}::${id}`;
      if (seen.has(key)) return;
      seen.add(key);
      const isFav = favoriteModels.includes(key) || favoriteModels.includes(id);
      items.push({
        id,
        provider,
        key,
        isFav,
        raw: typeof raw === 'object' ? raw : { id, provider }
      });
    };

    if (Array.isArray(availableModels)) {
      availableModels.forEach(pushItem);
    }
    if (activeModel) {
      pushItem({ id: activeModel, provider: activeProvider });
    }

    const q = modelSearchQuery.trim().toLowerCase();
    const filtered = q
      ? items.filter(m => m.id.toLowerCase().includes(q) || m.provider.toLowerCase().includes(q))
      : items;

    // Sort: Favorites first, then active provider, then provider name
    return [...filtered].sort((a, b) => {
      if (a.isFav && !b.isFav) return -1;
      if (!a.isFav && b.isFav) return 1;
      if (a.provider === activeProvider && b.provider !== activeProvider) return -1;
      if (a.provider !== activeProvider && b.provider === activeProvider) return 1;
      return a.provider.localeCompare(b.provider);
    });
  }, [availableModels, favoriteModels, activeModel, activeProvider, modelSearchQuery]);

  const favoriteItems = useMemo(() => normalizedModels.filter(m => m.isFav), [normalizedModels]);

  // Group non-favorite items by provider
  const groupedByProvider = useMemo(() => {
    const groups = {};
    normalizedModels.forEach(m => {
      if (!groups[m.provider]) groups[m.provider] = [];
      groups[m.provider].push(m);
    });
    return groups;
  }, [normalizedModels]);

  // Listen for edit/reply requests from MessageFeed
  useEffect(() => {
    const handlePopulate = (e) => {
      const text = e.detail?.text;
      if (typeof text === 'string') {
        setInputText(text);
        setTimeout(() => {
          if (textareaRef.current) {
            textareaRef.current.focus();
            textareaRef.current.setSelectionRange(text.length, text.length);
          }
        }, 20);
      }
    };
    window.addEventListener('taligent:populate-input', handlePopulate);
    return () => window.removeEventListener('taligent:populate-input', handlePopulate);
  }, []);

  // Close model dropdown when clicking outside
  useEffect(() => {
    if (!isModelDropdownOpen) return;
    const handleClickOutside = (e) => {
      if (modelDropdownRef.current && !modelDropdownRef.current.contains(e.target)) {
        setIsModelDropdownOpen(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside, true);
    document.addEventListener('pointerdown', handleClickOutside, true);
    return () => {
      document.removeEventListener('mousedown', handleClickOutside, true);
      document.removeEventListener('pointerdown', handleClickOutside, true);
    };
  }, [isModelDropdownOpen]);

  // Helper to convert attached File to base64 dataUrl
  const fileToDataUrl = (file) => {
    return new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result);
      reader.onerror = reject;
      reader.readAsDataURL(file);
    });
  };

  // Handle Ctrl+V image pasting directly from clipboard
  useEffect(() => {
    const handlePaste = (e) => {
      const items = e.clipboardData?.items;
      if (!items) return;
      for (let i = 0; i < items.length; i++) {
        if (items[i].type.indexOf('image') !== -1) {
          const file = items[i].getAsFile();
          if (file) {
            setAttachedFiles(prev => [...prev, file]);
          }
        }
      }
    };
    window.addEventListener('paste', handlePaste);
    return () => window.removeEventListener('paste', handlePaste);
  }, []);

  const handleCaptureScreen = async () => {
    if (window.electronAPI?.captureScreen) {
      try {
        const result = await window.electronAPI.captureScreen();
        if (result && result.dataUrl) {
          setAttachedScreen(result.dataUrl);
        }
      } catch (err) {
        console.error('Screen capture error:', err);
      }
    } else {
      setAttachedScreen('simulated_screenshot');
    }
  };

  const handleSend = () => {
    if (!inputText.trim() && attachedFiles.length === 0 && !attachedScreen) return;

    if (inputText.trim().toLowerCase() === '/calibrate') {
      if (onCalibrateScreen) onCalibrateScreen();
      setInputText('');
      return;
    }

    let finalPrompt = inputText.trim();
    if (attachedScreen) {
      finalPrompt = finalPrompt ? `${finalPrompt}\n\n${t('screenshotAttachedTag')}` : t('screenshotAttachedTag');
    }

    (async () => {
      let imagePayload = attachedScreen || null;
      if (!imagePayload && attachedFiles.length > 0) {
        const imgFile = attachedFiles.find(f => (f.type && f.type.startsWith('image/')) || /\.(png|jpe?g|webp|bmp|gif)$/i.test(f.name || ''));
        if (imgFile) {
          try {
            imagePayload = await fileToDataUrl(imgFile);
          } catch (e) {
            console.error('Failed to read image as base64:', e);
          }
        }
      }
      onSendMessage(finalPrompt, attachedFiles, imagePayload);
      setInputText('');
      setAttachedFiles([]);
      setAttachedScreen(null);
    })();
  };

  const handleSteerNow = () => {
    const clean = inputText.trim();
    if (!clean) return;
    if (typeof onSteer === 'function') {
      onSteer(clean);
      setInputText('');
      setAttachedFiles([]);
      setAttachedScreen(null);
    } else {
      handleSend();
    }
  };

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      if (isBusy && inputText.trim() && attachedFiles.length === 0 && !attachedScreen && typeof onSteer === 'function') {
        handleSteerNow();
        return;
      }
      handleSend();
    }
  };

  const handleFileChange = (e) => {
    const files = Array.from(e.target.files || []);
    if (files.length > 0) {
      setAttachedFiles(prev => [...prev, ...files]);
    }
    if (fileInputRef.current) fileInputRef.current.value = '';
  };

  const removeFile = (index) => {
    setAttachedFiles(prev => prev.filter((_, i) => i !== index));
  };

  const isBusy = isThinking || isExecuting;
  const currentEffort = modelEfforts[`${activeProvider}::${activeModel}`] || '';

  const renderModelRow = (item, showProviderBadge = false) => {
    const isSelected = item.id === activeModel && item.provider === activeProvider;
    return (
      <div
        key={`${showProviderBadge ? 'fav-' : 'grp-'}${item.key}`}
        className={`w-full px-2.5 py-2 rounded-xl flex items-center justify-between gap-2 transition-colors group ${
          isSelected ? 'card-brand-active text-white font-bold border' : 'text-slate-300 hover:bg-white/10'
        }`}
      >
        <button
          type="button"
          onClick={() => {
            onSelectModel && onSelectModel(item.raw, item.provider);
            setIsModelDropdownOpen(false);
          }}
          className="flex-1 min-w-0 text-left flex flex-col cursor-pointer"
        >
          <span className="truncate font-mono text-[11px]">{item.id}</span>
          {showProviderBadge && (
            <span className="text-[9px] text-slate-400 truncate">{item.provider}</span>
          )}
        </button>

        <div className="flex items-center gap-1.5 flex-shrink-0">
          {/* Reasoning effort selector (visible on hover, or always when set) */}
          {onSetModelEffort && (() => {
            const curEff = modelEfforts[`${item.provider}::${item.id}`] || '';
            return (
              <div className={`flex items-center gap-0.5 transition-opacity ${curEff ? 'opacity-100' : 'opacity-0 group-hover:opacity-100'}`}>
                {[['low', 'L'], ['medium', 'M'], ['high', 'H']].map(([eff, lbl]) => (
                  <button
                    key={eff}
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation();
                      onSetModelEffort(item.provider, item.id, eff);
                    }}
                    title={`${t('reasoningEffort')}: ${eff}`}
                    style={curEff === eff ? { backgroundColor: 'var(--color-brand)', color: '#fff' } : undefined}
                    className={`w-5 h-5 rounded-md text-[9px] font-bold flex items-center justify-center cursor-pointer transition-colors ${
                      curEff === eff ? '' : 'bg-white/5 text-slate-400 hover:bg-white/15 hover:text-white'
                    }`}
                  >
                    {lbl}
                  </button>
                ))}
              </div>
            );
          })()}
          {isSelected && (
            <FiCheckCircle style={{ color: "var(--color-brand)" }} size={13} />
          )}
          <button
            type="button"
            onClick={(e) => {
              e.stopPropagation();
              if (onToggleFavoriteModel) onToggleFavoriteModel(item.key);
            }}
            title={item.isFav ? t('removeFromFavorites') : t('addToFavorites')}
            className={`p-1 rounded-lg transition-colors cursor-pointer ${
              item.isFav
                ? 'text-amber-400 hover:text-amber-300'
                : 'text-slate-500 hover:text-amber-400 opacity-70 group-hover:opacity-100'
            }`}
          >
            <FiStar size={13} style={item.isFav ? { fill: '#fbbf24' } : undefined} />
          </button>
        </div>
      </div>
    );
  };

  return (
    <div className="relative m-3 mt-0 select-none">
      
      {/* Hidden File Input */}
      <input 
        type="file" 
        multiple 
        ref={fileInputRef} 
        onChange={handleFileChange} 
        className="hidden" 
      />

      {/* Popups & Modals */}
      <AddMenuPopup 
        isOpen={isAddMenuOpen}
        onClose={() => setIsAddMenuOpen(false)}
        onAttachImage={() => fileInputRef.current?.click()}
        onAttachCodeFile={() => fileInputRef.current?.click()}
        onSelectProjectFolder={onSelectProjectFolder}
        onCreateCustomSkill={() => setIsSkillCreatorOpen(true)}
      />

      <SecurityScopePopup 
        isOpen={isSecurityPopupOpen}
        onClose={() => setIsSecurityPopupOpen(false)}
        securityScopes={securityScopes}
        onToggleScope={onToggleSecurityScope}
        autoReviewerEnabled={autoReviewerEnabled}
        onToggleAutoReviewer={onToggleAutoReviewer}
      />

      <DeveloperInfoModal 
        isOpen={isDevInfoOpen}
        onClose={() => setIsDevInfoOpen(false)}
        backendStatus={isConnected ? 'connected' : 'disconnected'}
        activeModel={activeModel}
      />

      <VoiceInputModal 
        isOpen={isVoiceModalOpen}
        onClose={() => setIsVoiceModalOpen(false)}
        onTranscriptionComplete={(text) => {
          setInputText(prev => prev ? `${prev} ${text}` : text);
        }}
      />

      <ToolsDrawerModal 
        isOpen={isToolsDrawerOpen}
        onClose={() => setIsToolsDrawerOpen(false)}
        toolsConfig={toolsConfig}
        onSaveConfig={onSaveToolsConfig}
        onCalibrateScreen={onCalibrateScreen}
      />

      <SkillCreatorModal 
        isOpen={isSkillCreatorOpen}
        onClose={() => setIsSkillCreatorOpen(false)}
        onSaveSkill={(skill) => console.log('Skill saved:', skill)}
      />

      {/* Multi-Provider & Favorites Model Selection Dropdown Popup */}
      {isModelDropdownOpen && (
        <div 
          ref={modelDropdownRef}
          style={{ boxShadow: "0 15px 35px rgba(0,0,0,0.85), 0 0 20px var(--color-brand-glow)" }} 
          className="absolute bottom-14 left-16 w-80 win7-popover-glass p-2.5 rounded-2xl shadow-2xl z-50 text-xs animate-in fade-in slide-in-from-bottom-2 flex flex-col max-h-80"
        >
          {/* Header + Add Provider Shortcut */}
          <div className="px-1.5 pb-2 border-b border-white/10 mb-2 flex-shrink-0 flex items-center justify-between gap-2">
            <div className="flex items-center gap-1.5">
              <span className="text-[10px] font-bold text-slate-300 uppercase tracking-wider">{t('selectModel')}</span>
              <span className="text-[10px] font-mono text-slate-500">({normalizedModels.length})</span>
            </div>
            {onOpenSettings && (
              <button
                type="button"
                onClick={() => {
                  setIsModelDropdownOpen(false);
                  onOpenSettings();
                }}
                className="flex items-center gap-1 px-2 py-0.5 rounded-lg bg-white/5 hover:bg-white/15 text-[10px] text-slate-300 hover:text-white transition-colors cursor-pointer"
                title={t('addOrConfigProvider')}
              >
                <FiSettings size={11} />
                <span>{t('providerBtnShort')}</span>
              </button>
            )}
          </div>

          {/* Quick Search Filter & Global Refresh Button */}
          <div className="flex items-center gap-1.5 mb-2 flex-shrink-0">
            <div className="relative flex-1">
            <FiSearch className="absolute left-2.5 top-1/2 -translate-y-1/2 text-slate-500" size={12} />
            <input
              type="text"
              value={modelSearchQuery}
              onChange={(e) => setModelSearchQuery(e.target.value)}
              placeholder={t('searchModelsPlaceholder')}
              className="w-full bg-black/40 border border-white/10 focus:border-brand rounded-xl pl-7 pr-6 py-1.5 text-[11px] text-slate-200 placeholder-slate-500 focus:outline-none"
            />
            {modelSearchQuery && (
              <button
                type="button"
                onClick={() => setModelSearchQuery('')}
                className="absolute right-2 top-1/2 -translate-y-1/2 text-slate-500 hover:text-white cursor-pointer"
              >
                <FiX size={11} />
              </button>
            )}
                      </div>
            {onRefreshModels && (
              <button
                type="button"
                onClick={() => onRefreshModels()}
                className="p-1.5 rounded-xl bg-white/5 hover:bg-white/15 text-slate-300 hover:text-white transition-colors cursor-pointer border border-white/5 hover:border-brand shrink-0"
                title={t('refreshAllModels')}
              >
                <FiRotateCw size={12} />
              </button>
            )}
          </div>

          {/* Scrollable List: Favorites on Top + Provider Groups */}
          <div className="overflow-y-auto max-h-56 pr-1 space-y-2 custom-scrollbar">
            {normalizedModels.length === 0 ? (
              <div className="p-3 text-slate-400 text-center text-[11px]">
                {t('noMatchingModels')}
              </div>
            ) : (
              <>
                {/* 1. Pinned Favorites Section */}
                {favoriteItems.length > 0 && (
                  <div className="space-y-1 pb-1.5 border-b border-white/10">
                    <div className="px-2 py-0.5 text-[10px] font-bold text-amber-400 flex items-center gap-1">
                      <FiStar size={11} style={{ fill: '#fbbf24' }} />
                      <span>{t('favoritesSection')}</span>
                    </div>
                    {favoriteItems.map(item => renderModelRow(item, true))}
                  </div>
                )}

                {/* 2. Grouped by Provider with Accordion & Per-Provider Refresh */}
                {Object.entries(groupedByProvider).map(([provName, provModels]) => {
                  const isCollapsed = Boolean(collapsedProviders[provName]);
                  return (
                    <div key={provName} className="space-y-0.5">
                      <div 
                        onClick={() => toggleProviderCollapse(provName)}
                        className="px-2 py-1.5 text-[10px] font-bold text-sky-300/90 uppercase tracking-wider flex items-center justify-between bg-white/[0.04] hover:bg-white/[0.08] rounded-lg cursor-pointer transition-colors select-none"
                      >
                        <div className="flex items-center gap-1.5 truncate">
                          <FiChevronDown size={12} className={`text-slate-400 transition-transform duration-200 ${isCollapsed ? '-rotate-90' : ''}`} />
                          <span className="truncate">{provName}</span>
                          <span className="text-[9px] font-mono text-slate-500 font-normal">({provModels.length})</span>
                        </div>
                        <button
                          type="button"
                          onClick={(e) => handleRefreshSingleProvider(e, provName)}
                          className="p-1 text-slate-400 hover:text-white hover:bg-white/10 rounded transition-colors cursor-pointer shrink-0 ml-1"
                          title={t('refreshProviderModels', { provider: provName })}
                        >
                          <FiRotateCw size={10} />
                        </button>
                      </div>
                      {!isCollapsed && provModels.map(item => renderModelRow(item, false))}
                    </div>
                  );
                })}
              </>
            )}
          </div>
        </div>
      )}

      {/* Main Neutral Glass Input Container - clean, transparent, no colored border */}
      <div 
        style={{ boxShadow: '0 8px 32px rgba(0,0,0,0.45)' }}
        className="taligent-input-well rounded-3xl bg-black/40 hover:bg-black/50 border border-white/10 hover:border-white/20 backdrop-blur-2xl p-3.5 flex flex-col gap-2 transition-all duration-200"
      >
        
        {/* Attached Files & Real Screen Thumbnails */}
        {(attachedFiles.length > 0 || attachedScreen) && (
          <div className="flex flex-wrap items-center gap-2 pb-1 border-b border-white/5">
            {attachedScreen && (
              <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-xl bg-cyan-500/20 text-cyan-300 border border-cyan-500/30 text-xs">
                <FiMonitor size={13} />
                <span>{t('screenCaptured')}</span>
                <button onClick={() => setAttachedScreen(null)} className="hover:text-white cursor-pointer ml-1"><FiX size={12} /></button>
              </span>
            )}
            {attachedFiles.map((file, idx) => (
              <span key={idx} className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-xl badge-brand text-xs">
                <span className="max-w-[140px] truncate">{file.name}</span>
                <button onClick={() => removeFile(idx)} className="hover:text-red-400 cursor-pointer ml-1"><FiX size={12} /></button>
              </span>
            ))}
          </div>
        )}

        {/* Textarea */}
        <textarea
          ref={textareaRef}
          value={inputText}
          onChange={(e) => setInputText(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder={t('inputPlaceholder')}
          rows={2}
          className="w-full bg-transparent border-none outline-none text-sm text-slate-200 placeholder-slate-500 resize-none min-h-[44px] max-h-[140px] leading-relaxed custom-scrollbar"
        />

        {/* Bottom Attached Actions Row */}
        <div className="flex items-center justify-between pt-1 border-t border-white/5 flex-wrap gap-2">
          
          {/* Left Actions */}
          <div className="flex items-center gap-1.5">
            {/* 1. Add Button (+) -> 4-item Popup */}
            <button
              onClick={() => setIsAddMenuOpen(prev => !prev)}
              className="w-8 h-8 rounded-xl bg-white/5 hover:bg-white/10 text-slate-300 flex items-center justify-center cursor-pointer transition-colors border border-white/5 hover:border-brand"
              title={t('attachFile')}
            >
              <FiPlus size={16} />
            </button>

            {/* 2. Real Screen Share / Capture Button */}
            <button
              onClick={handleCaptureScreen}
              className={`px-3 py-1.5 rounded-xl text-xs flex items-center gap-1.5 border transition-all cursor-pointer ${
                attachedScreen 
                  ? 'bg-cyan-500/20 text-cyan-300 border-cyan-500/40 shadow-[0_0_12px_rgba(6,182,212,0.3)]' 
                  : 'bg-white/5 hover:bg-white/10 text-slate-300 border-white/5'
              }`}
              title={t('shareScreen')}
            >
              <FiMonitor size={14} />
            </button>

            {/* 3. Orchestrator On/Off Toggle */}
            {onToggleReasoning && (
              <button
                onClick={() => onToggleReasoning()}
                style={reasoningEnabled ? { color: 'var(--color-brand-light)', borderColor: 'var(--color-brand-border, rgba(56,189,248,0.4))' } : undefined}
                className={`p-1.5 rounded-full text-[11px] flex items-center border transition-colors cursor-pointer ${
                  reasoningEnabled ? 'bg-white/10' : 'bg-white/5 text-slate-500 border-white/5 line-through'
                }`}
                title={reasoningEnabled
                  ? 'Orchestrator: ON'
                  : 'Orchestrator: OFF'}
              >
                <FiCpu size={12} />
                <span>{/* {t('thinkShort')} */}</span>
                {reasoningEnabled && currentEffort && (
                  <span className="text-[9px] font-mono uppercase opacity-80">{currentEffort[0]}</span>
                )}
              </button>
            )}

            {/* 4. Model Selector Pill */}
            <button
              onClick={() => setIsModelDropdownOpen(prev => !prev)}
              className="px-2.5 py-1.5 rounded-xl bg-white/5 hover:bg-white/10 text-xs text-slate-300 flex items-center gap-1.5 border border-white/5 hover:border-brand transition-colors cursor-pointer max-w-[180px]"
              title={`${activeProvider} — ${activeModel || ''}`}
            >
              <span className="truncate">{activeModel || 'qwen3.5-27b-cli'}</span>
              <FiChevronDown size={13} className={`flex-shrink-0 transition-transform duration-200 ${isModelDropdownOpen ? 'rotate-180' : ''}`} />
            </button>



            
          </div>

          {/* Right Action Tools & Send/Stop Button */}
          <div className="flex items-center gap-1">
            {/* Vision Capability Toggle */}
            <button
              onClick={() => onToggleCapability && onToggleCapability('vision')}
              className={`p-2 rounded-xl transition-all cursor-pointer ${
                capabilities?.vision 
                  ? 'bg-emerald-500/20 text-emerald-400 shadow-[0_0_10px_rgba(16,185,129,0.3)]' 
                  : 'hover:bg-white/10 text-slate-500 hover:text-slate-300'
              }`}
              title={t('capVision')}
            >
              <FiEye size={15} />
            </button>

            {/* Mouse Control Toggle */}
            <button
              onClick={() => onToggleCapability && onToggleCapability('mouse')}
              className={`p-2 rounded-xl transition-all cursor-pointer ${
                capabilities?.mouse 
                  ? 'bg-cyan-500/20 text-cyan-400 shadow-[0_0_10px_rgba(6,182,212,0.3)]' 
                  : 'hover:bg-white/10 text-slate-500 hover:text-slate-300'
              }`}
              title={t('capMouse')}
            >
              <FiNavigation size={15} />
            </button>

            {/* Tools Drawer Button (Opens 18-tool management drawer) */}
            <button
              onClick={() => setIsToolsDrawerOpen(true)}
              className="p-2 hover:bg-white/10 text-slate-400 hover:text-amber-400 rounded-xl transition-colors cursor-pointer"
              title={t('toolsDrawer')}
            >
              <FiSliders size={15} />
            </button>

            

            {/* Security Scope Popup Button (7 scopes + Auto-Reviewer) */}
            <button
              onClick={() => setIsSecurityPopupOpen(prev => !prev)}
              className={`p-2 rounded-xl transition-all cursor-pointer ${
                securityScopes?.full_yolo 
                  ? 'bg-amber-500/20 text-amber-400' 
                  : 'hover:bg-white/10 text-slate-400 hover:text-emerald-400'
              }`}
              title={t('securityScope')}
            >
              <FiShield size={15} />
            </button>

            {/* Voice Input Modal Trigger */}
            <button
              type="button"
              onClick={() => setIsVoiceModalOpen(true)}
              className={`p-2 rounded-xl transition-all cursor-pointer ${
                capabilities?.voice 
                  ? 'bg-purple-500/20 text-purple-400' 
                  : 'hover:bg-white/10 text-slate-500 hover:text-slate-300'
              }`}
              title={t('capVoice')}
            >
              {capabilities?.voice ? (
                <span key="voice-on"><FiVolume2 size={15} /></span>
              ) : (
                <span key="voice-off"><FiVolumeX size={15} /></span>
              )}
            </button>

            {/* Dynamic Send / Steer Now / Schedule / Stop Buttons */}
            {isBusy && inputText.trim() && (
              <button
                key="steer-now-btn"
                type="button"
                onClick={handleSteerNow}
                className="taligent-keep-light-text ml-1 w-9 h-9 rounded-full bg-amber-500 hover:bg-amber-400 text-white flex items-center justify-center shadow-[0_0_15px_rgba(245,158,11,0.7)] hover:scale-105 active:scale-95 transition-all cursor-pointer"
                title={t('steerNowTooltip') || 'Interrupt & Steer Now (Ctrl+Enter)'}
              >
                <FiZap size={15} />
              </button>
            )}
            {isBusy && (inputText.trim() || attachedFiles.length > 0 || attachedScreen) && (
              <button
                key="schedule-send-btn"
                type="button"
                onClick={handleSend}
                style={{ backgroundColor: "var(--color-brand)", boxShadow: "0 0 15px var(--color-brand)" }}
                className="taligent-keep-light-text ml-1 w-9 h-9 rounded-full text-white flex items-center justify-center hover:opacity-90 hover:scale-105 active:scale-95 transition-all cursor-pointer"
                title={t('scheduleMessageTooltip')}
              >
                <FiSend size={15} className="-ml-0.5" />
              </button>
            )}
            {isBusy ? (
              <button
                key="stop-btn"
                type="button"
                onClick={onStopExecution}
                className="taligent-keep-light-text ml-1 w-9 h-9 rounded-full bg-red-600 hover:bg-red-500 text-white flex items-center justify-center shadow-[0_0_15px_rgba(239,68,68,0.7)] hover:scale-105 active:scale-95 transition-all cursor-pointer"
                title={t('stopExecution')}
              >
                <FiSquare size={13} />
              </button>
            ) : (
              <button
                key="send-btn"
                type="button"
                onClick={handleSend}
                style={{ backgroundColor: "var(--color-brand)", boxShadow: "0 0 15px var(--color-brand)" }} className="taligent-keep-light-text ml-1 w-9 h-9 rounded-full text-white flex items-center justify-center hover:opacity-90 hover:scale-105 active:scale-95 transition-all cursor-pointer"
                title={t('send')}
              >
                <FiSend size={15} className="-ml-0.5" />
              </button>
            )}
          </div>

        </div>

      </div>

    </div>
  );
}
