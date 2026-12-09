import { APP_CONFIG } from '../constants/config.js';
import React, { useState, useEffect, useRef, useMemo } from 'react';
import { 
  FiX, FiSave, FiUser, FiCpu, FiDroplet, FiSliders, 
  FiCheck, FiVolume2, FiUpload, FiDownload, FiPlus, 
  FiType, FiMaximize2, FiShield, FiPlay, FiRotateCcw, FiImage
} from 'react-icons/fi';
import { CHARACTERS, SOULS as BUILTIN_SOULS, resolveCharacterSrc } from '../constants/characters.js';
import { useTheme, applyGlobalUiFontSize } from '../context/ThemeContext';
import { useI18n } from '../hooks/useI18n.js';
import { ProBadge, ProFeatureBanner } from './ProBadge.jsx';

export default function AssistantStudioModal({ 
  isOpen, 
  onClose, 
  activeAssistant, 
  onSaveAssistant,
  proStatus = null,
  isBackendConnected = false,
  customCharacterResult = null,
  onImportCustomCharacter = null,
  onDeleteCustomCharacter = null
}) {
  const {
    brandColor,
    setBrandColor,
    themeId,
    selectTheme,
    proThemesUnlocked,
    CORE_PRESET_THEMES = [],
    PRO_GLASS_THEMES = [],
    PRESET_COLORS,
    glassOpacity,
    setGlassOpacity
  } = useTheme();
  const { t, lang } = useI18n();
  const hasProThemes = isBackendConnected
    ? Boolean(proStatus?.features?.pro_themes || proStatus?.is_pro)
    : Boolean(proStatus?.features?.pro_themes || proStatus?.is_pro || proThemesUnlocked);
  const hasProCustomChars = isBackendConnected
    ? Boolean(proStatus?.features?.pro_custom_characters || proStatus?.is_pro)
    : Boolean(proStatus?.features?.pro_custom_characters || proStatus?.is_pro || proThemesUnlocked);
  const [showProThemeLockNotice, setShowProThemeLockNotice] = useState(false);
  const [showProCharLockNotice, setShowProCharLockNotice] = useState(false);
  const [charImportError, setCharImportError] = useState('');
  const [customCharacters, setCustomCharacters] = useState(() => {
    try {
      const saved = JSON.parse(localStorage.getItem('taligent_custom_characters') || '[]');
      return Array.isArray(saved) ? saved : [];
    } catch {
      return [];
    }
  });

  useEffect(() => {
    if (hasProThemes) setShowProThemeLockNotice(false);
  }, [hasProThemes]);

  useEffect(() => {
    if (hasProCustomChars) setShowProCharLockNotice(false);
  }, [hasProCustomChars]);

  useEffect(() => {
    if (!isBackendConnected) return;
    if (!hasProCustomChars) {
      setCustomCharacters([]);
      try { localStorage.removeItem('taligent_custom_characters'); } catch {}
      return;
    }
    if (Array.isArray(proStatus?.custom_characters)) {
      setCustomCharacters(proStatus.custom_characters);
      try { localStorage.setItem('taligent_custom_characters', JSON.stringify(proStatus.custom_characters)); } catch {}
    }
  }, [isBackendConnected, hasProCustomChars, proStatus?.custom_characters]);

  const allCharacters = useMemo(() => {
    const base = [...CHARACTERS];
    if (!hasProCustomChars || !Array.isArray(customCharacters)) return base;
    const seen = new Set(base.map(c => c.id));
    for (const c of customCharacters) {
      if (c && c.id && !seen.has(c.id)) {
        base.push(c);
        seen.add(c.id);
      }
    }
    return base;
  }, [customCharacters, hasProCustomChars]);

  // Assistant & Character State
  const [assistantName, setAssistantName] = useState(APP_CONFIG.DEFAULT_ASSISTANT.name);
  const [selectedCharacter, setSelectedCharacter] = useState(() => CHARACTERS.find(c => c.id === APP_CONFIG.DEFAULT_ASSISTANT.id || c.file === APP_CONFIG.DEFAULT_ASSISTANT.avatar_file) || CHARACTERS[0]);
  const [selectedSoul, setSelectedSoul] = useState(() => BUILTIN_SOULS.find(s => s.id === APP_CONFIG.DEFAULT_ASSISTANT.soul_id) || BUILTIN_SOULS[0]);
  const [soulsList, setSoulsList] = useState(BUILTIN_SOULS);

  // Droplet Sizing & Layout Controls
  const [dropletSize, setDropletSize] = useState(APP_CONFIG.DEFAULT_ASSISTANT.droplet_size);
  const [chatFontSize, setChatFontSize] = useState(APP_CONFIG.DEFAULT_ASSISTANT.chat_font_size || 14);
  const [draftFontSize, setDraftFontSize] = useState(APP_CONFIG.DEFAULT_ASSISTANT.chat_font_size || 14);
  const [alwaysOnTop, setAlwaysOnTop] = useState(true);
  const [funEffects, setFunEffects] = useState(true);
  const [muteAllSounds, setMuteAllSounds] = useState(false);

  // Audio Configuration
  const [completionSound, setCompletionSound] = useState('chime');
  const [permissionSound, setPermissionSound] = useState('knock_ding');
  const [errorSound, setErrorSound] = useState('warning_chord');

  // Custom Soul Dialog State
  const [isCreatingSoul, setIsCreatingSoul] = useState(false);
  const [newSoulName, setNewSoulName] = useState('');
  const [newSoulIcon, setNewSoulIcon] = useState('✨');
  const [newSoulDesc, setNewSoulDesc] = useState('');
  const [newSoulPrompt, setNewSoulPrompt] = useState('');

  const fileInputRef = useRef(null);
  const charFileInputRef = useRef(null);

  useEffect(() => {
    if (!customCharacterResult) return;
    if (customCharacterResult.ok && customCharacterResult.action === 'import' && customCharacterResult.character) {
      setCharImportError('');
      setSelectedCharacter(customCharacterResult.character);
    } else if (!customCharacterResult.ok && customCharacterResult.error) {
      setCharImportError(customCharacterResult.error);
    }
  }, [customCharacterResult]);

  const handleImportCharacterFile = (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setCharImportError('');
    if (!hasProCustomChars) {
      setShowProCharLockNotice(true);
      e.target.value = '';
      return;
    }
    const reader = new FileReader();
    reader.onload = (evt) => {
      const dataUrl = String(evt.target?.result || '');
      const baseName = file.name.replace(/\.[^.]+$/, '').replace(/[_-]+/g, ' ').trim() || 'Custom Mascot';
      if (typeof onImportCustomCharacter === 'function') {
        onImportCustomCharacter({
          name: baseName,
          filename: file.name,
          dataBase64: dataUrl
        });
      }
    };
    reader.readAsDataURL(file);
    e.target.value = '';
  };

  // Load state when modal opens
  useEffect(() => {
    if (!isOpen) return;

    // Load any custom souls from localStorage
    try {
      const storedSouls = localStorage.getItem('taligent_custom_souls');
      if (storedSouls) {
        const parsed = JSON.parse(storedSouls);
        setSoulsList([...BUILTIN_SOULS, ...parsed]);
      }
    } catch {}

    if (activeAssistant) {
      setAssistantName(activeAssistant.name || 'TaliGent');
      const defaultChar = allCharacters.find(c => c.id === APP_CONFIG.DEFAULT_ASSISTANT.id || c.file === APP_CONFIG.DEFAULT_ASSISTANT.avatar_file) || allCharacters[0];
      const char = allCharacters.find(c =>
        c.id === activeAssistant.id ||
        c.file === activeAssistant.avatar_file ||
        (c.url && c.url === activeAssistant.avatar_file)
      ) || defaultChar;
      setSelectedCharacter(char);
      const soul = soulsList.find(s => s.id === (activeAssistant.soul_id || activeAssistant.soulId)) || soulsList[0];
      setSelectedSoul(soul);
      if (activeAssistant.droplet_size) setDropletSize(activeAssistant.droplet_size);
      if (activeAssistant.chat_font_size) {
        setChatFontSize(activeAssistant.chat_font_size);
        setDraftFontSize(activeAssistant.chat_font_size);
      }
      if (activeAssistant.always_on_top !== undefined) setAlwaysOnTop(Boolean(activeAssistant.always_on_top));
      if (activeAssistant.fun_effects !== undefined) setFunEffects(Boolean(activeAssistant.fun_effects));
      if (activeAssistant.mute_all_sounds !== undefined) setMuteAllSounds(Boolean(activeAssistant.mute_all_sounds));
      if (activeAssistant.completion_sound) setCompletionSound(activeAssistant.completion_sound);
      if (activeAssistant.permission_sound) setPermissionSound(activeAssistant.permission_sound);
      if (activeAssistant.error_sound) setErrorSound(activeAssistant.error_sound);
    }
  }, [isOpen, activeAssistant, allCharacters]);

  // Real WAV Audio Playback Preview
  const playSoundPreview = (type) => {
    if (muteAllSounds) return;
    try {
      let soundKey = '';
      if (type === 'completion') soundKey = completionSound;
      else if (type === 'permission') soundKey = permissionSound;
      else if (type === 'error') soundKey = errorSound;

      if (soundKey === 'mute') return;

      const audioMap = {
        chime: '/sounds/completion_chime.wav',
        gentle: '/sounds/completion_gentle.wav',
        fanfare: '/sounds/completion_knock_fanfare.wav',
        success_chord: '/sounds/completion_knock_fanfare.wav',
        knock_ding: '/sounds/permission_knock_ding.wav',
        dual_tone: '/sounds/permission_dual_tone.wav',
        soft: '/sounds/permission_soft.wav',
        warning_chord: '/sounds/error_warning_chord.wav',
        crisp_tap: '/sounds/error_crisp_tap.wav'
      };

      const file = audioMap[soundKey] || audioMap[type] || '/sounds/completion_chime.wav';
      const audio = new Audio(file);
      audio.volume = 0.6;
      audio.play().catch(err => console.warn('WAV playback failed:', err));
    } catch (e) {
      console.warn('Audio preview error:', e);
    }
  };

  // Export Custom Soul
  const handleExportSoul = () => {
    if (!selectedSoul) return;
    const blob = new Blob([JSON.stringify(selectedSoul, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `soul_${selectedSoul.id}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  // Import Soul
  const handleImportSoul = (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = (evt) => {
      try {
        const soul = JSON.parse(evt.target.result);
        if (soul && soul.id && soul.name) {
          const updated = [...soulsList.filter(s => s.id !== soul.id), soul];
          setSoulsList(updated);
          setSelectedSoul(soul);
          localStorage.setItem('taligent_custom_souls', JSON.stringify(updated.filter(s => !BUILTIN_SOULS.some(b => b.id === s.id))));
        }
      } catch (err) {
        alert(t('studioImportSoulError'));
      }
    };
    reader.readAsText(file);
    if (fileInputRef.current) fileInputRef.current.value = '';
  };

  // Create & Save New Custom Soul
  const handleCreateNewSoul = () => {
    if (!newSoulName.trim()) return;
    const soulId = `custom_${Date.now()}`;
    const descVal = newSoulDesc.trim() || newSoulName.trim();
    const soul = {
      id: soulId,
      name: newSoulName.trim(),
      icon: newSoulIcon || '✨',
      desc: descVal,
      description: descVal,
      tone_prompt: newSoulPrompt.trim()
    };
    const updated = [...soulsList, soul];
    setSoulsList(updated);
    setSelectedSoul(soul);
    localStorage.setItem('taligent_custom_souls', JSON.stringify(updated.filter(s => !BUILTIN_SOULS.some(b => b.id === s.id))));
    setIsCreatingSoul(false);
    setNewSoulName('');
    setNewSoulDesc('');
    setNewSoulPrompt('');
  };

  const commitUiFontSize = (rawVal) => {
    const clamped = Math.max(11, Math.min(18, Number(rawVal) || 14));
    setDraftFontSize(clamped);
    setChatFontSize(clamped);
    applyGlobalUiFontSize(clamped);
    try { localStorage.setItem('taligent_ui_font_size', String(clamped)); } catch {}
    window.dispatchEvent(new CustomEvent('taligent:chat-font-size-preview', { detail: clamped }));
  };

  // Reset all settings and themes back to factory defaults
  const handleResetDefaults = () => {
    const defChar = CHARACTERS.find(c => c.id === APP_CONFIG.DEFAULT_ASSISTANT.id || c.file === APP_CONFIG.DEFAULT_ASSISTANT.avatar_file) || CHARACTERS[0];
    const defSoul = BUILTIN_SOULS.find(s => s.id === APP_CONFIG.DEFAULT_ASSISTANT.soul_id) || BUILTIN_SOULS[0];

    // 1. Reset theme, brand color & glass opacity
    if (typeof selectTheme === 'function') {
      selectTheme(APP_CONFIG.THEME.DEFAULT_THEME_ID, true);
    }
    setBrandColor(APP_CONFIG.THEME.DEFAULT_BRAND_COLOR);
    setGlassOpacity(APP_CONFIG.THEME.DEFAULT_GLASS_OPACITY);
    setShowProThemeLockNotice(false);
    localStorage.removeItem('safi-ui-brand');
    localStorage.removeItem('safi-ui-theme-id');
    localStorage.removeItem('safi-ui-glass-opacity');

    // 2. Reset assistant identity & character to APP_CONFIG defaults
    setAssistantName(APP_CONFIG.DEFAULT_ASSISTANT.name);
    setSelectedCharacter(defChar);
    setSelectedSoul(defSoul);

    // 3. Reset physics & layout
    setDropletSize(APP_CONFIG.DEFAULT_ASSISTANT.droplet_size);
    const defaultFont = APP_CONFIG.DEFAULT_ASSISTANT.chat_font_size || 14;
    commitUiFontSize(defaultFont);
    setAlwaysOnTop(APP_CONFIG.DEFAULT_ASSISTANT.always_on_top);
    setFunEffects(APP_CONFIG.DEFAULT_ASSISTANT.fun_effects);
    setMuteAllSounds(APP_CONFIG.DEFAULT_ASSISTANT.mute_all_sounds);

    // 4. Reset sounds
    setCompletionSound(APP_CONFIG.DEFAULT_ASSISTANT.completion_sound);
    setPermissionSound(APP_CONFIG.DEFAULT_ASSISTANT.permission_sound);
    setErrorSound(APP_CONFIG.DEFAULT_ASSISTANT.error_sound);

    // Live preview event
    try {
      window.dispatchEvent(new CustomEvent('taligent:assistant-preview-size', { 
        detail: { size: APP_CONFIG.DEFAULT_ASSISTANT.droplet_size, file: defChar.file } 
      }));
    } catch {}

    // Sync with electron
    if (window.electronAPI?.syncAssistantConfig) {
      window.electronAPI.syncAssistantConfig({
        droplet_size: APP_CONFIG.DEFAULT_ASSISTANT.droplet_size,
        scale_size: APP_CONFIG.DEFAULT_ASSISTANT.droplet_size,
        always_on_top: APP_CONFIG.DEFAULT_ASSISTANT.always_on_top,
        fun_effects: APP_CONFIG.DEFAULT_ASSISTANT.fun_effects,
        avatar_file: defChar.file,
        name: APP_CONFIG.DEFAULT_ASSISTANT.name,
        tone: defSoul.id
      });
    }
    if (window.electronAPI?.resizeDroplet) {
      window.electronAPI.resizeDroplet({ 
        width: APP_CONFIG.DEFAULT_ASSISTANT.droplet_size + 140, 
        height: APP_CONFIG.DEFAULT_ASSISTANT.droplet_size + 180 
      });
    }
  };

  const handleSave = () => {
    const finalFont = draftFontSize || chatFontSize;
    if (finalFont !== chatFontSize) {
      commitUiFontSize(finalFont);
    }
    const assistantData = {
      id: selectedCharacter?.id || 'char_00_droplet',
      name: assistantName.trim() || 'TaliGent',
      title: selectedCharacter?.title || (lang === 'ar' ? (selectedCharacter?.nameAr || t('assistantFallbackName')) : (selectedCharacter?.nameEn || t('assistantFallbackName'))),
      avatar_file: selectedCharacter?.url || selectedCharacter?.file || 'char_00_droplet.png',
      soul_id: selectedSoul?.id || 'playful',
      soul_name: (lang === 'ar' ? (selectedSoul?.nameAr || selectedSoul?.name) : selectedSoul?.name) || t('studioDefaultSoulFallback'),
      theme_id: themeId,
      theme_color: brandColor,
      droplet_size: dropletSize,
      chat_font_size: finalFont,
      always_on_top: alwaysOnTop,
      fun_effects: funEffects,
      mute_all_sounds: muteAllSounds,
      completion_sound: completionSound,
      permission_sound: permissionSound,
      error_sound: errorSound
    };

    // If Electron is present, apply droplet always on top
    if (window.electronAPI?.setDropletAlwaysOnTop) {
      window.electronAPI.setDropletAlwaysOnTop(alwaysOnTop);
    }

    onSaveAssistant(assistantData);
    onClose();
  };

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 select-none">
      <div className="absolute inset-0 bg-black/60 backdrop-blur-sm" onClick={onClose} />
      
      {/* Hidden File Input for Soul Import */}
      <input 
        type="file" 
        accept=".json" 
        ref={fileInputRef} 
        onChange={handleImportSoul} 
        className="hidden" 
      />
      {/* Hidden File Input for Pro Custom Character Image Import */}
      <input
        type="file"
        accept="image/png,image/webp,image/gif,image/jpeg"
        ref={charFileInputRef}
        onChange={handleImportCharacterFile}
        className="hidden"
      />

      <div style={{ borderColor: "var(--color-brand-border)", boxShadow: "0 20px 60px rgba(0,0,0,0.9), 0 0 40px var(--color-brand-glow)" }} className="relative max-w-4xl w-full rounded-2xl win7-glass win7-window-active flex flex-col max-h-[92vh] text-slate-100 font-sans overflow-hidden">
        
        {/* Header */}
        <div className="flex items-center justify-between px-5 py-3 win7-titlebar shrink-0">
          <div className="flex items-center gap-2.5">
            <div style={{ backgroundColor: "var(--color-brand-bg-dark)", color: "var(--color-brand)", borderColor: "var(--color-brand-border)" }} className="p-2 rounded-xl border">
              <FiSliders className="w-5 h-5" />
            </div>
            <div>
              <h2 className="text-base font-bold text-white tracking-wide">
                {t('studioTitle')}
              </h2>
              <p className="text-[11px] text-slate-400">
                {t('studioSubtitle')}
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="w-8 h-6 flex items-center justify-center win-btn-close text-white transition-all shadow-md cursor-pointer active:scale-95"
            title={t('close')}
          >
            <FiX className="w-4 h-4" />
          </button>
        </div>

        {/* Scrollable Body */}
        <div className="flex-1 overflow-y-auto p-5 space-y-6 custom-scrollbar win7-body-container">
          
          {/* Identity & Character Grid */}
          <section className="bg-white/[0.02] border border-white/5 p-4 rounded-2xl">
            <div className="flex items-center justify-between mb-3 flex-wrap gap-2">
              <h3 style={{ color: "var(--color-brand-light)" }} className="text-xs font-bold uppercase tracking-wider flex items-center gap-2">
                <FiUser style={{ color: "var(--color-brand)" }} className="w-4 h-4" />
                {t('studioIdentitySection')}
              </h3>

              <button
                type="button"
                onClick={() => {
                  if (!hasProCustomChars) {
                    setShowProCharLockNotice(true);
                    return;
                  }
                  setShowProCharLockNotice(false);
                  charFileInputRef.current?.click();
                }}
                style={hasProCustomChars ? { backgroundColor: "var(--color-brand-bg-dark)", borderColor: "var(--color-brand-border)", color: "var(--color-brand-light)" } : undefined}
                className={`px-2.5 py-1 rounded-lg border text-xs font-medium flex items-center gap-1.5 cursor-pointer transition-colors hover:brightness-110 ${
                  hasProCustomChars ? '' : 'bg-white/5 border-amber-500/30 text-slate-300'
                }`}
                title={t('studioImportCharacterHint')}
              >
                <FiImage size={12} />
                <span>{t('studioImportCharacter')}</span>
                <ProBadge locked={!hasProCustomChars} />
              </button>
            </div>

            {showProCharLockNotice && !hasProCustomChars && (
              <div className="mb-3">
                <ProFeatureBanner
                  title={t('studioProCharLockedTitle')}
                  description={t('studioProCharLockedDesc')}
                />
              </div>
            )}

            {charImportError && (
              <div className="mb-3 px-3 py-2 rounded-xl bg-rose-500/15 border border-rose-500/35 text-xs text-rose-200">
                {charImportError}
              </div>
            )}
            
            <div className="flex flex-col sm:flex-row gap-3 items-center mb-4">
              <input
                type="text"
                value={assistantName}
                onChange={(e) => setAssistantName(e.target.value)}
                placeholder="TaliGent..."
                className="flex-1 w-full bg-white/5 border border-white/10 rounded-xl px-3.5 py-2 text-sm text-slate-100 placeholder-slate-500 focus:outline-none focus:ring-1 focus:ring-brand"
              />
              
              <div className="flex items-center gap-2 w-full sm:w-auto">
                <span className="text-xs text-slate-400 whitespace-nowrap">
                  {t('studioMascotSize')} {dropletSize}px
                </span>
                <input 
                  type="range" 
                  min="80" 
                  max="220" 
                  value={dropletSize} 
                  onChange={(e) => {
                    const val = Number(e.target.value);
                    setDropletSize(val);
                    localStorage.setItem('taligent_droplet_size', val.toString());
                    try {
                      window.dispatchEvent(new CustomEvent('taligent:assistant-preview-size', { detail: { size: val, file: selectedCharacter?.url || selectedCharacter?.file } }));
                    } catch {}
                    if (window.electronAPI?.syncAssistantConfig) {
                      window.electronAPI.syncAssistantConfig({ 
                        droplet_size: val,
                        scale_size: val,
                        avatar_file: selectedCharacter?.url || selectedCharacter?.file
                      });
                    }
                    if (window.electronAPI?.resizeDroplet) {
                      window.electronAPI.resizeDroplet({ width: Math.max(340, val + 200), height: Math.max(380, val + 240) });
                    }
                  }}
                  className="w-32 accent-brand cursor-pointer"
                />
              </div>
            </div>

            {/* Live Interactive Preview Box (Matching Python Assistant Studio preview) */}
            <div className="mb-4 p-4 rounded-xl bg-black/30 border border-white/10 flex flex-col sm:flex-row items-center justify-between gap-4">
              <div className="flex items-center gap-4">
                <div 
                  style={{ width: Math.min(130, Math.max(70, dropletSize * 0.7)) + 'px', height: Math.min(130, Math.max(70, dropletSize * 0.7)) + 'px' }}
                  className="relative flex items-center justify-center rounded-2xl bg-white/5 border border-white/10 shadow-inner overflow-hidden transition-all duration-150"
                >
                  <img 
                    src={resolveCharacterSrc(selectedCharacter?.url || selectedCharacter?.file, '/characters/char_11_droplet.png')}
                    alt={selectedCharacter?.nameEn || 'Assistant'}
                    style={{ width: Math.min(115, Math.max(60, dropletSize * 0.65)) + 'px', height: Math.min(115, Math.max(60, dropletSize * 0.65)) + 'px' }}
                    className="object-contain drop-shadow-[0_8px_16px_rgba(var(--color-brand-rgb),0.4)] transition-all duration-150"
                  />
                  <div className="absolute bottom-1 w-3/4 h-2 bg-brand/30 blur-sm rounded-full pointer-events-none" />
                </div>
                <div className="flex flex-col">
                  <span className="text-xs font-semibold text-slate-200">
                    {lang === 'ar' ? (selectedCharacter?.nameAr || selectedCharacter?.title) : (selectedCharacter?.nameEn || selectedCharacter?.id)}
                  </span>
                  <span className="text-[11px] text-cyan-400 font-mono">
                    {dropletSize}px • {t('studioLivePreviewBadge')}
                  </span>
                  <span className="text-[10px] text-slate-400 mt-1">
                    {t('studioMascotResizeHint')}
                  </span>
                </div>
              </div>
              <div className="text-[11px] text-slate-400 bg-white/5 px-3 py-1.5 rounded-lg border border-white/5 text-center">
                {t('studioActiveTheme')} <span className="font-bold text-white">{PRO_GLASS_THEMES.some(p => p.id === themeId) ? themeId : brandColor}</span>
              </div>
            </div>

            <div className="grid grid-cols-6 sm:grid-cols-9 gap-2">
              {allCharacters.map((char) => {
                const isSelected = selectedCharacter?.id === char.id;
                return (
                  <div key={char.id} className="relative group">
                    <button
                      type="button"
                      onClick={() => setSelectedCharacter(char)}
                      className={`w-full p-1.5 rounded-xl border transition-all flex flex-col items-center gap-1 cursor-pointer ${
                        isSelected 
                          ? 'card-brand-active border-brand scale-105' 
                          : 'bg-white/5 border-white/5 hover:border-brand hover:bg-white/10'
                      }`}
                      title={lang === "ar" ? (char.nameAr || char.title) : (char.nameEn || char.id)}
                    >
                      <img 
                        src={resolveCharacterSrc(char.url || char.file)} 
                        alt={char.title || char.nameEn || 'Mascot'} 
                        className="w-9 h-9 object-contain drop-shadow"
                      />
                      <span className="text-[9px] font-medium truncate w-full text-center text-slate-300">
                        {lang === 'ar' ? (char.nameAr || char.title) : (char.nameEn || char.id)}
                      </span>
                    </button>
                    {char.isCustom && typeof onDeleteCustomCharacter === 'function' && (
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          if (selectedCharacter?.id === char.id) {
                            setSelectedCharacter(CHARACTERS[0]);
                          }
                          onDeleteCustomCharacter(char.id);
                        }}
                        className="absolute -top-1.5 -right-1.5 w-4 h-4 rounded-full bg-rose-600 hover:bg-rose-500 text-white text-[10px] leading-none flex items-center justify-center opacity-0 group-hover:opacity-100 transition-opacity shadow cursor-pointer"
                        title={t('studioDeleteCharacterTitle')}
                      >
                        ×
                      </button>
                    )}
                  </div>
                );
              })}
            </div>
          </section>

          {/* Souls Selection, Create, Import & Export */}
          <section className="bg-white/[0.02] border border-white/5 p-4 rounded-2xl">
            <div className="flex items-center justify-between mb-3 flex-wrap gap-2">
              <h3 style={{ color: "var(--color-brand-light)" }} className="text-xs font-bold uppercase tracking-wider flex items-center gap-2">
                <FiCpu style={{ color: "var(--color-brand)" }} className="w-4 h-4" />
                {t('studioSoulSection')}
              </h3>
              
              <div className="flex items-center gap-1.5">
                <button
                  onClick={() => setIsCreatingSoul(true)}
                  style={{ backgroundColor: "var(--color-brand-bg-dark)", borderColor: "var(--color-brand-border)", color: "var(--color-brand-light)" }} className="px-2.5 py-1 rounded-lg border text-xs font-medium flex items-center gap-1 cursor-pointer transition-colors hover:brightness-110"
                >
                  <FiPlus size={12} />
                  <span>{t('studioNewSoul')}</span>
                </button>

                <button
                  onClick={() => fileInputRef.current?.click()}
                  className="px-2.5 py-1 rounded-lg bg-white/5 hover:bg-white/10 border border-white/10 text-slate-300 text-xs font-medium flex items-center gap-1 cursor-pointer transition-colors"
                  title={t('studioImportSoulTitle')}
                >
                  <FiUpload size={12} />
                  <span>{t('studioImport')}</span>
                </button>

                <button
                  onClick={handleExportSoul}
                  className="px-2.5 py-1 rounded-lg bg-white/5 hover:bg-white/10 border border-white/10 text-slate-300 text-xs font-medium flex items-center gap-1 cursor-pointer transition-colors"
                  title={t('studioExportSoulTitle')}
                >
                  <FiDownload size={12} />
                  <span>{t('studioExport')}</span>
                </button>
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
              {soulsList.map((soul) => {
                const isSelected = selectedSoul?.id === soul.id;
                const soulNameDisplay = lang === 'ar' ? (soul.nameAr || soul.name) : soul.name;
                const soulDescDisplay = lang === 'ar' ? (soul.descAr || soul.desc || soul.description) : (soul.desc || soul.description);
                return (
                  <button
                    key={soul.id}
                    onClick={() => setSelectedSoul(soul)}
                    className={`p-3 rounded-xl border text-right rtl:text-right ltr:text-left transition-all cursor-pointer ${
                      isSelected
                        ? 'card-brand-active text-white'
                        : 'bg-white/5 border-white/5 hover:border-brand text-slate-300'
                    }`}
                  >
                    <div className="flex items-center justify-between mb-1">
                      <span className="font-bold text-xs flex items-center gap-1.5">
                        <span>{soul.icon || '✨'}</span>
                        <span>{soulNameDisplay}</span>
                      </span>
                      {isSelected && <FiCheck size={14} style={{ color: "var(--color-brand)" }} />}
                    </div>
                    <p className="text-[11px] text-slate-400 leading-snug line-clamp-2">
                      {soulDescDisplay}
                    </p>
                  </button>
                );
              })}
            </div>
          </section>

          {/* Dedicated Audio Feedback Configuration */}
          <section className="bg-white/[0.02] border border-white/5 p-4 rounded-2xl">
            <h3 style={{ color: "var(--color-brand-light)" }} className="text-xs font-bold uppercase tracking-wider mb-3 flex items-center gap-2">
              <FiVolume2 style={{ color: "var(--color-brand)" }} className="w-4 h-4" />
              {t('studioAudioSection')}
            </h3>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              {/* Task Completion */}
              <div className="p-3 bg-white/5 rounded-xl border border-white/5 space-y-2">
                <div className="flex items-center justify-between text-xs font-semibold text-slate-200">
                  <span>{t('studioTaskComplete')}</span>
                  <button 
                    onClick={() => playSoundPreview('completion')}
                    className="p-1 hover:text-cyan-300 text-slate-400 cursor-pointer"
                    title={t('waPreviewVoiceTitle')}
                  >
                    <FiPlay size={13} />
                  </button>
                </div>
                <select
                  value={completionSound}
                  onChange={(e) => setCompletionSound(e.target.value)}
                  className="w-full bg-[#171326] border border-white/10 rounded-lg px-2.5 py-1.5 text-xs text-slate-200 outline-none"
                >
                  <option value="chime">{t('soundChime')}</option>
                  <option value="success_chord">{t('soundSuccessChord')}</option>
                  <option value="mute">{t('soundMute')}</option>
                </select>
              </div>

              {/* Permission Request */}
              <div className="p-3 bg-white/5 rounded-xl border border-white/5 space-y-2">
                <div className="flex items-center justify-between text-xs font-semibold text-slate-200">
                  <span>{t('studioPermRequest')}</span>
                  <button 
                    onClick={() => playSoundPreview('permission')}
                    className="p-1 hover:text-cyan-300 text-slate-400 cursor-pointer"
                    title={t('waPreviewVoiceTitle')}
                  >
                    <FiPlay size={13} />
                  </button>
                </div>
                <select
                  value={permissionSound}
                  onChange={(e) => setPermissionSound(e.target.value)}
                  className="w-full bg-[#171326] border border-white/10 rounded-lg px-2.5 py-1.5 text-xs text-slate-200 outline-none"
                >
                  <option value="knock_ding">{t('soundKnockDing')}</option>
                  <option value="dual_tone">{t('soundDualTone')}</option>
                  <option value="mute">{t('soundMute')}</option>
                </select>
              </div>

              {/* Error Notice */}
              <div className="p-3 bg-white/5 rounded-xl border border-white/5 space-y-2">
                <div className="flex items-center justify-between text-xs font-semibold text-slate-200">
                  <span>{t('studioErrorNotice')}</span>
                  <button 
                    onClick={() => playSoundPreview('error')}
                    className="p-1 hover:text-cyan-300 text-slate-400 cursor-pointer"
                    title={t('waPreviewVoiceTitle')}
                  >
                    <FiPlay size={13} />
                  </button>
                </div>
                <select
                  value={errorSound}
                  onChange={(e) => setErrorSound(e.target.value)}
                  className="w-full bg-[#171326] border border-white/10 rounded-lg px-2.5 py-1.5 text-xs text-slate-200 outline-none"
                >
                  <option value="warning_chord">{t('soundWarningChord')}</option>
                  <option value="crisp_tap">{t('soundCrispTap')}</option>
                  <option value="mute">{t('soundMute')}</option>
                </select>
              </div>
            </div>
          </section>

          {/* Window Behavior, Checkboxes & Font Size */}
          <section className="bg-white/[0.02] border border-white/5 p-4 rounded-2xl">
            <h3 style={{ color: "var(--color-brand-light)" }} className="text-xs font-bold uppercase tracking-wider mb-3 flex items-center gap-2">
              <FiShield style={{ color: "var(--color-brand)" }} className="w-4 h-4" />
              {t('studioWindowSection')}
            </h3>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 pt-1">
              {/* Real Checkbox: Always on Top */}
              <label className="flex items-center gap-2.5 p-3 rounded-xl bg-white/5 border border-white/5 cursor-pointer hover:bg-white/10 transition-colors">
                <input 
                  type="checkbox" 
                  checked={alwaysOnTop} 
                  onChange={(e) => setAlwaysOnTop(e.target.checked)}
                  className="w-4 h-4 rounded text-brand accent-brand cursor-pointer"
                />
                <span className="text-xs font-medium text-slate-200">
                  {t('studioAlwaysOnTop')}
                </span>
              </label>

              {/* Checkbox: Fun 3D Effects */}
              <label className="flex items-center gap-2.5 p-3 rounded-xl bg-white/5 border border-white/5 cursor-pointer hover:bg-white/10 transition-colors">
                <input 
                  type="checkbox" 
                  checked={funEffects} 
                  onChange={(e) => setFunEffects(e.target.checked)}
                  className="w-4 h-4 rounded text-brand accent-brand cursor-pointer"
                />
                <span className="text-xs font-medium text-slate-200">
                  {t('studioPhysicsEffects')}
                </span>
              </label>

              {/* Checkbox: Mute All Sounds */}
              <label className="flex items-center gap-2.5 p-3 rounded-xl bg-white/5 border border-white/5 cursor-pointer hover:bg-white/10 transition-colors">
                <input 
                  type="checkbox" 
                  checked={muteAllSounds} 
                  onChange={(e) => setMuteAllSounds(e.target.checked)}
                  className="w-4 h-4 rounded text-brand accent-brand cursor-pointer"
                />
                <span className="text-xs font-medium text-slate-200">
                  {t('studioMuteAllSounds')}
                </span>
              </label>
            </div>

            {/* Window Opacity & Font Size Controls & Palette */}
            <div className="flex flex-col sm:flex-row items-center justify-between gap-4 mt-4 pt-3 border-t border-white/5 flex-wrap">
              {/* Glass Opacity Slider */}
              <div className="flex items-center gap-3 w-full sm:w-auto">
                <FiDroplet style={{ color: "var(--color-brand)" }} />
                <span className="text-xs text-slate-300 whitespace-nowrap">
                  {t('studioGlassOpacity')} {glassOpacity || 85}%
                </span>
                <input 
                  type="range" 
                  min="40" 
                  max="100" 
                  value={glassOpacity !== undefined ? glassOpacity : 92} 
                  onChange={(e) => setGlassOpacity(Number(e.target.value))}
                  className="w-28 accent-brand cursor-pointer"
                  title={t('studioGlassOpacityTitle')}
                />
              </div>

              {/* Global UI & Chat Font Size Slider (applies cleanly on release / step button so dragging never jumps layout) */}
              <div className="flex items-center gap-2 w-full sm:w-auto flex-wrap">
                <FiType style={{ color: "var(--color-brand)" }} />
                <span className="text-xs text-slate-300 whitespace-nowrap">
                  {t('studioUiFontSize')} <span className="font-mono font-bold text-white">{draftFontSize}px</span>
                </span>
                <button
                  type="button"
                  onClick={() => commitUiFontSize(draftFontSize - 1)}
                  disabled={draftFontSize <= 11}
                  className="w-6 h-6 rounded-lg bg-white/10 hover:bg-white/20 disabled:opacity-40 text-white text-xs font-bold flex items-center justify-center cursor-pointer"
                >
                  -
                </button>
                <input
                  type="range"
                  min="11"
                  max="18"
                  step="1"
                  value={draftFontSize}
                  onChange={(e) => setDraftFontSize(Number(e.target.value))}
                  onPointerUp={(e) => commitUiFontSize(e.currentTarget.value)}
                  onMouseUp={(e) => commitUiFontSize(e.currentTarget.value)}
                  onTouchEnd={(e) => commitUiFontSize(e.currentTarget.value)}
                  onKeyUp={(e) => commitUiFontSize(e.currentTarget.value)}
                  onBlur={(e) => commitUiFontSize(e.currentTarget.value)}
                  className="w-24 accent-brand cursor-pointer"
                  title={t('studioFontApplyHint')}
                />
                <button
                  type="button"
                  onClick={() => commitUiFontSize(draftFontSize + 1)}
                  disabled={draftFontSize >= 18}
                  className="w-6 h-6 rounded-lg bg-white/10 hover:bg-white/20 disabled:opacity-40 text-white text-xs font-bold flex items-center justify-center cursor-pointer"
                >
                  +
                </button>
                <span
                  style={{ fontSize: `${draftFontSize}px`, height: '24px', lineHeight: '24px' }}
                  className="px-2 rounded-md bg-white/5 border border-white/10 text-slate-300 overflow-hidden whitespace-nowrap select-none"
                >
                  Aa {draftFontSize}px
                </span>
              </div>

              {/* Palette */}
              <div className="flex items-center gap-2 w-full sm:w-auto justify-end">
                <span className="text-xs text-slate-400">{t('studioThemeLabel')}</span>
                <div className="flex items-center gap-1.5">
                  {(CORE_PRESET_THEMES.length ? CORE_PRESET_THEMES : PRESET_COLORS).map((color) => {
                    const isProGlassActive = PRO_GLASS_THEMES.some(p => p.id === themeId);
                    const isColorActive = !isProGlassActive && brandColor?.toLowerCase() === color.hex.toLowerCase();
                    return (
                      <button
                        key={color.id || color.hex}
                        type="button"
                        onClick={() => {
                          setShowProThemeLockNotice(false);
                          setBrandColor(color.hex);
                        }}
                        className={`w-5 h-5 rounded-full transition-transform cursor-pointer ${
                          isColorActive ? 'scale-125 ring-2 ring-white' : 'opacity-70 hover:opacity-100'
                        }`}
                        style={{ backgroundColor: color.hex }}
                        title={lang === 'ar' ? (color.nameAr || color.name) : color.name}
                      />
                    );
                  })}
                </div>
              </div>
            </div>

            {/* Exclusive Pro Glassmorphism Themes (glass-morphism-light & glass-morphism-dark) */}
            <div className="mt-4 pt-3 border-t border-white/5 space-y-2.5">
              <div className="flex items-center justify-between flex-wrap gap-2">
                <div className="flex items-center gap-2">
                  <span className="text-xs font-semibold text-slate-300">
                    {t('studioProGlassThemesLabel')}
                  </span>
                  <ProBadge locked={!hasProThemes} />
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                {PRO_GLASS_THEMES.map((theme) => {
                  const isActive = hasProThemes && themeId === theme.id;
                  const isLightCard = Boolean(theme.isLight);
                  const variant = String(theme.variant || '');
                  const isGellyCard = variant.startsWith('gelly-') || variant.startsWith('jelly-');
                  const isMonoCard = variant.endsWith('-mono');
                  const displayName = lang === 'ar'
                    ? (theme.nameAr || theme.name)
                    : lang === 'de'
                      ? (theme.nameDe || theme.name)
                      : theme.name;
                  return (
                    <button
                      key={theme.id}
                      type="button"
                      onClick={() => {
                        if (!hasProThemes) {
                          setShowProThemeLockNotice(true);
                          return;
                        }
                        setShowProThemeLockNotice(false);
                        selectTheme(theme, true);
                      }}
                      className={`p-3 rounded-xl border transition-all flex items-center justify-between gap-3 cursor-pointer text-start ${
                        isActive
                          ? 'card-brand-active border-brand'
                          : hasProThemes
                            ? 'bg-white/5 border-white/10 hover:border-brand hover:bg-white/10'
                            : 'bg-white/[0.03] border-amber-500/25 hover:border-amber-400/50 opacity-85'
                      }`}
                    >
                      <div className="flex items-center gap-3 min-w-0">
                        <div
                          className={`relative w-9 h-9 shrink-0 border flex items-center justify-center ${
                            isGellyCard ? 'rounded-2xl' : 'rounded-xl shadow-inner'
                          }`}
                          style={
                            isGellyCard
                              ? (isLightCard
                                  ? {
                                      background: 'linear-gradient(135deg, rgba(255,255,255,0.96) 0%, rgba(165,243,252,0.88) 55%, rgba(244,114,182,0.45) 100%)',
                                      borderColor: 'rgba(255, 255, 255, 0.95)',
                                      boxShadow: 'inset 0 2px 3px #fff, inset 0 -2px 5px rgba(6,182,212,0.35), 0 4px 12px rgba(6,182,212,0.22)'
                                    }
                                  : isMonoCard
                                    ? {
                                        background: 'linear-gradient(145deg, rgba(63,63,70,0.92) 0%, rgba(24,24,27,0.96) 55%, rgba(9,9,11,0.99) 100%)',
                                        borderColor: 'rgba(255, 255, 255, 0.35)',
                                        boxShadow: 'inset 0 2px 3px rgba(255,255,255,0.45), inset 0 -2px 5px rgba(0,0,0,0.70), 0 4px 12px rgba(0,0,0,0.45)'
                                      }
                                    : {
                                        background: 'linear-gradient(135deg, rgba(34,211,238,0.45) 0%, rgba(168,85,247,0.65) 55%, rgba(236,72,153,0.55) 100%)',
                                        borderColor: 'rgba(232, 121, 249, 0.60)',
                                        boxShadow: 'inset 0 2px 3px rgba(255,255,255,0.55), inset 0 -2px 5px rgba(34,211,238,0.35), 0 4px 12px rgba(168,85,247,0.32)'
                                      })
                              : (isLightCard
                                  ? {
                                      background: 'linear-gradient(135deg, rgba(255,255,255,0.95) 0%, rgba(219,234,254,0.9) 100%)',
                                      borderColor: 'rgba(37, 99, 235, 0.35)'
                                    }
                                  : isMonoCard
                                    ? {
                                        background: 'linear-gradient(145deg, rgba(39,39,42,0.92) 0%, rgba(16,16,19,0.98) 100%)',
                                        borderColor: 'rgba(255, 255, 255, 0.24)'
                                      }
                                    : {
                                        background: 'linear-gradient(135deg, rgba(30,41,59,0.9) 0%, rgba(15,23,42,0.98) 100%)',
                                        borderColor: 'rgba(125, 211, 252, 0.45)'
                                      })
                          }
                        >
                          {isGellyCard && (
                            <span className="absolute top-1 left-1.5 w-2 h-1 rounded-full bg-white/85 pointer-events-none" />
                          )}
                          <span
                            className="w-3.5 h-3.5 rounded-full"
                            style={{
                              backgroundColor: isMonoCard ? (theme.accent || '#d4d4d8') : theme.hex,
                              boxShadow: isMonoCard ? '0 0 8px rgba(255,255,255,0.35)' : `0 0 8px ${theme.hex}`
                            }}
                          />
                        </div>
                        <div className="min-w-0">
                          <div className="text-xs font-bold text-slate-200 truncate">
                            {displayName}
                          </div>
                          <div className="text-[10px] font-mono text-slate-400 truncate">
                            {theme.id}
                          </div>
                        </div>
                      </div>
                      <div className="flex items-center gap-1.5 shrink-0">
                        <ProBadge locked={!hasProThemes} />
                        {isActive && <FiCheck size={14} style={{ color: 'var(--color-brand)' }} />}
                      </div>
                    </button>
                  );
                })}
              </div>

              {showProThemeLockNotice && !hasProThemes && (
                <ProFeatureBanner
                  title={t('studioProThemeLockedTitle')}
                  description={t('studioProThemeLockedDesc')}
                />
              )}
            </div>
          </section>

        </div>

        {/* Footer Actions */}
        <div className="px-5 py-3 border-t border-white/10 flex items-center justify-between gap-3 shrink-0 bg-black/40 backdrop-blur-md">
          {/* Reset Defaults Button */}
          <button
            type="button"
            onClick={handleResetDefaults}
            className="px-3.5 py-2 rounded-xl bg-rose-500/10 hover:bg-rose-500/20 text-rose-300 hover:text-rose-200 border border-rose-500/20 hover:border-rose-500/40 text-xs font-medium transition-all cursor-pointer flex items-center gap-1.5 active:scale-95"
            title={t('studioResetDefaultsTitle')}
          >
            <FiRotateCcw size={13} />
            <span>{t('studioResetDefaults')}</span>
          </button>

          <div className="flex items-center gap-3">
            <button
              onClick={onClose}
              className="px-4 py-2 rounded-xl bg-white/5 hover:bg-white/10 text-xs font-medium text-slate-300 transition-colors cursor-pointer"
            >
              {t('cancelQuit')}
            </button>
          
            <button
              onClick={handleSave}
              style={{ background: "linear-gradient(135deg, var(--color-brand) 0%, var(--color-brand-dark) 100%)", boxShadow: "0 4px 15px var(--color-brand-glow)" }} className="taligent-keep-light-text px-6 py-2 rounded-xl text-xs font-bold text-white transition-all cursor-pointer flex items-center gap-1.5 active:scale-95 hover:brightness-110"
            >
              <FiSave size={14} />
              <span>{t('studioSaveApply')}</span>
            </button>
          </div>
        </div>

      </div>

      {/* New Soul Modal Overlay */}
      {isCreatingSoul && (
        <div className="fixed inset-0 z-60 flex items-center justify-center p-4">
          <div className="absolute inset-0 bg-black/70 backdrop-blur-md" onClick={() => setIsCreatingSoul(false)} />
          <div style={{ borderColor: "var(--color-brand-border)", boxShadow: "0 20px 60px rgba(0,0,0,0.9), 0 0 35px var(--color-brand-glow)" }} className="relative w-full max-w-md rounded-3xl bg-[#141021] border p-5 shadow-2xl text-slate-100 space-y-4">
            <h4 className="text-sm font-bold text-white flex items-center gap-2">
              <FiPlus style={{ color: "var(--color-brand)" }} />
              {t('studioCreateSoulTitle')}
            </h4>

            <div>
              <label className="block text-[11px] text-slate-400 mb-1">{t('studioSoulNameLabel')}</label>
              <input 
                type="text" 
                value={newSoulName} 
                onChange={(e) => setNewSoulName(e.target.value)} 
                placeholder={t('studioSoulNamePlaceholder')} 
                className="w-full bg-white/5 border border-white/10 rounded-xl px-3 py-2 text-xs text-white outline-none focus:ring-1 focus:ring-brand"
              />
            </div>

            <div>
              <label className="block text-[11px] text-slate-400 mb-1">{t('studioSoulIconLabel')}</label>
              <input 
                type="text" 
                value={newSoulIcon} 
                onChange={(e) => setNewSoulIcon(e.target.value)} 
                placeholder="🛡️" 
                className="w-20 bg-white/5 border border-white/10 rounded-xl px-3 py-2 text-xs text-white text-center outline-none focus:ring-1 focus:ring-brand"
              />
            </div>

            <div>
              <label className="block text-[11px] text-slate-400 mb-1">{t('studioSoulDescLabel')}</label>
              <input 
                type="text" 
                value={newSoulDesc} 
                onChange={(e) => setNewSoulDesc(e.target.value)} 
                placeholder={t('studioSoulDescPlaceholder')} 
                className="w-full bg-white/5 border border-white/10 rounded-xl px-3 py-2 text-xs text-white outline-none focus:ring-1 focus:ring-brand"
              />
            </div>

            <div>
              <label className="block text-[11px] text-slate-400 mb-1">{t('studioSoulPromptLabel')}</label>
              <textarea 
                rows="3"
                value={newSoulPrompt} 
                onChange={(e) => setNewSoulPrompt(e.target.value)} 
                placeholder={t('studioSoulPromptPlaceholder')} 
                className="w-full bg-white/5 border border-white/10 rounded-xl px-3 py-2 text-xs text-white outline-none focus:ring-1 focus:ring-brand resize-none"
              />
            </div>

            <div className="flex items-center justify-end gap-2 pt-2">
              <button 
                onClick={() => setIsCreatingSoul(false)}
                className="px-3.5 py-1.5 rounded-lg bg-white/5 hover:bg-white/10 text-xs text-slate-400 cursor-pointer"
              >
                {t('cancelQuit')}
              </button>
              <button 
                onClick={handleCreateNewSoul}
                disabled={!newSoulName.trim()}
                style={{ background: "linear-gradient(135deg, var(--color-brand) 0%, var(--color-brand-dark) 100%)" }} className="taligent-keep-light-text px-4 py-1.5 rounded-lg disabled:opacity-50 text-xs font-semibold text-white cursor-pointer hover:brightness-110"
              >
                {t('studioAddSoul')}
              </button>
            </div>
          </div>
        </div>
      )}

    </div>
  );
}
