import React, { useEffect, useState, useRef } from 'react';
import {
  FiMessageCircle, FiLink, FiPower, FiLogOut, FiRefreshCw, FiSave,
  FiAlertCircle, FiCheckCircle, FiSmartphone, FiPlus, FiTrash2, FiKey,
  FiMic, FiZap, FiUserCheck, FiPlay, FiSquare, FiEye, FiEyeOff, FiCheck, FiTag
} from 'react-icons/fi';
import DEFAULT_EDGE_VOICES from '../data/default_edge_voices.json';
import DEFAULT_ELEVEN_VOICES from '../data/default_eleven_voices.json';
import { useI18n } from '../hooks/useI18n.js';
import { ProBadge, ProFeatureBanner } from './ProBadge.jsx';

/**
 * WhatsApp connection panel (Settings).
 * All state comes from the backend (`whatsapp_status`); the UI never claims
 * "connected" before the server confirms it.
 */
const STATE_META = {
  connected:    { color: 'bg-emerald-400', key: 'waStateConnected' },
  connecting:   { color: 'bg-amber-400 animate-pulse', key: 'waStateConnecting' },
  qr:           { color: 'bg-sky-400 animate-pulse', key: 'waStateQr' },
  reconnecting: { color: 'bg-amber-400 animate-pulse', key: 'waStateReconnecting' },
  disconnected: { color: 'bg-slate-500', key: 'waStateDisconnected' },
  error:        { color: 'bg-red-500', key: 'waStateError' },
  unavailable:  { color: 'bg-red-500', key: 'waStateUnavailable' },
};

export default function WhatsAppSettingsSection({ isOpen, isRtl, status, proStatus, onCommand, backendConnected, onDirtyChange, saveTriggerRef }) {
  const { t } = useI18n();
  const proFeatures = proStatus?.features || status?.pro_features?.features || {};
  const hasElevenPro = Boolean(proFeatures.elevenlabs_tts);
  const hasClonePro = Boolean(proFeatures.voice_cloning_xtts);

  const [mode, setMode] = useState('self-chat');
  const [allowedUsers, setAllowedUsers] = useState([]);
  const [newPhoneInput, setNewPhoneInput] = useState('');
  const [keywords, setKeywords] = useState([]);
  const [newKeywordInput, setNewKeywordInput] = useState('');
  const [responseHeader, setResponseHeader] = useState('🤖 TaliGent');
  const [forward, setForward] = useState(false);
  const [allowPcControl, setAllowPcControl] = useState(true);
  const [autoConnect, setAutoConnect] = useState(true);
  const [voiceMode, setVoiceMode] = useState('fast');
  const [voiceSample, setVoiceSample] = useState('default_arabic.wav');
  const [voiceSpeed, setVoiceSpeed] = useState(1.15);
  const [voiceTemperature, setVoiceTemperature] = useState(0.3);
  const [voiceGender, setVoiceGender] = useState('male');
  const [edgeVoiceId, setEdgeVoiceId] = useState('ar-JO-TaimNeural');
  const [edgeVoiceIdEn, setEdgeVoiceIdEn] = useState('en-US-AndrewMultilingualNeural');
  const [edgeVoiceIdDe, setEdgeVoiceIdDe] = useState('de-DE-FlorianMultilingualNeural');
  const [elevenVoiceId, setElevenVoiceId] = useState('TX3LPaxmHKxFdv7VOQHJ');
  const [elevenApiKey, setElevenApiKey] = useState('');
  const [showElevenApiKey, setShowElevenApiKey] = useState(false);
  const [isVerifyingEleven, setIsVerifyingEleven] = useState(false);
  const [elevenVerifyResult, setElevenVerifyResult] = useState(null);
  const [edgeFilterLang, setEdgeFilterLang] = useState('ar');
  const [elevenFilterLang, setElevenFilterLang] = useState('all');
  const [dirty, setDirty] = useState(false);
  const [pending, setPending] = useState(null);
  const [playingVoiceId, setPlayingVoiceId] = useState(null);
  const [previewLoading, setPreviewLoading] = useState(false);
  const audioRef = useRef(null);
  const lastPlayedPreviewRef = useRef(null);
  const previewTypeRef = useRef('edge');

  // Update active HTML5 Audio playback speed live when dragging slider for sample-based previews
  useEffect(() => {
    if (audioRef.current && previewTypeRef.current !== 'edge') {
      const rate = Math.max(0.5, Math.min(2.0, Number(voiceSpeed) || 1.0));
      try {
        audioRef.current.playbackRate = rate;
        audioRef.current.preservesPitch = true;
      } catch {}
    }
  }, [voiceSpeed]);

  const send = (action, payload) => {
    if (typeof onCommand !== 'function') return;
    if (onCommand(action, payload)) {
      setPending(action);
      // Failsafe timeout: clear pending after 8 seconds if no response arrives
      setTimeout(() => setPending((curr) => (curr === action ? null : curr)), 8000);
    }
  };

  // Request fresh status whenever the modal opens / backend reconnects
  useEffect(() => {
    if (isOpen && backendConnected) send('get_status');
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isOpen, backendConnected]);

  // Sync form from backend config
  useEffect(() => {
    if (status) {
      setPending(null);
      if (status.request === 'whatsapp_verify_elevenlabs' || status.request === 'verify_elevenlabs') {
        setIsVerifyingEleven(false);
        if (status.requestOk || status.eleven_verified) {
          setElevenVerifyResult({
            ok: true,
            msg: t('waElevenVerifySuccess', { count: status.eleven_voices_count || (status.eleven_voices || []).length })
          });
          if (Array.isArray(status.eleven_voices) && status.eleven_voices.length > 0) {
            const exists = status.eleven_voices.some(v => v.id === elevenVoiceId);
            if (!exists) {
              setElevenVoiceId(status.eleven_voices[0].id);
              setDirty(true);
            }
          }
        } else {
          setElevenVerifyResult({
            ok: false,
            msg: status.requestError || t('waElevenVerifyFailed')
          });
        }
      }
    }
    // Play received preview audio once per request
    if (status?.preview_audio && status?.preview_voice_id) {
      const previewKey = `${status.preview_voice_id}-${status.receivedAt || Date.now()}`;
      if (lastPlayedPreviewRef.current !== previewKey) {
        lastPlayedPreviewRef.current = previewKey;
        setPreviewLoading(false);
        playAudioBlob(status.preview_audio, status.preview_voice_id);
      }
    } else if (status?.request === 'whatsapp_preview_voice' && status?.requestOk === false) {
      setPreviewLoading(false);
      setPlayingVoiceId(null);
    }
    const cfg = status?.config;
    if (cfg && !dirty) {
      setMode(cfg.mode || 'self-chat');
      setAllowedUsers(Array.isArray(cfg.allowed_users) ? cfg.allowed_users : []);
      setKeywords(Array.isArray(cfg.activation_keywords) ? cfg.activation_keywords : []);
      setResponseHeader(cfg.response_header !== undefined && cfg.response_header !== null ? cfg.response_header : '🤖 TaliGent');
      setForward(Boolean(cfg.forward_to_engine));
      setAllowPcControl(cfg.allow_pc_control !== false);
      setAutoConnect(cfg.auto_connect !== false);
      setVoiceMode(cfg.voice_mode || 'fast');
      setVoiceSample(cfg.voice_sample || 'default_arabic.wav');
      setVoiceSpeed(cfg.voice_speed !== undefined ? cfg.voice_speed : 1.15);
      setVoiceTemperature(cfg.voice_temperature !== undefined ? cfg.voice_temperature : 0.3);
      setVoiceGender(cfg.voice_gender || 'male');
      setEdgeVoiceId(cfg.edge_voice_id || 'ar-JO-TaimNeural');
      setEdgeVoiceIdEn(cfg.edge_voice_id_en || 'en-US-AndrewMultilingualNeural');
      setEdgeVoiceIdDe(cfg.edge_voice_id_de || 'de-DE-FlorianMultilingualNeural');
      setElevenVoiceId(cfg.eleven_voice_id || 'TX3LPaxmHKxFdv7VOQHJ');
      setElevenApiKey(cfg.eleven_api_key || '');
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [status?.receivedAt]);

  const handleVerifyElevenLabs = () => {
    const k = elevenApiKey.trim();
    if (!k) {
      setElevenVerifyResult({
        ok: false,
        msg: t('waEnterElevenKeyFirst')
      });
      return;
    }
    setIsVerifyingEleven(true);
    setElevenVerifyResult(null);
    send('verify_elevenlabs', { api_key: k });
    // Timeout safeguard
    setTimeout(() => {
      setIsVerifyingEleven((cur) => {
        if (cur) {
          setElevenVerifyResult({
            ok: false,
            msg: t('waElevenTimeout')
          });
          return false;
        }
        return false;
      });
    }, 12000);
  };

  const state = !backendConnected ? 'unavailable' : (status?.state || 'disconnected');
  const meta = STATE_META[state] || STATE_META.disconnected;
  const active = ['connected', 'connecting', 'qr', 'reconnecting'].includes(state);
  const busy = Boolean(pending);

  const saveConfig = () => {
    const safeVoiceMode =
      (voiceMode === 'elevenlabs' && !hasElevenPro) || (voiceMode === 'clone' && !hasClonePro)
        ? 'fast'
        : voiceMode;
    send('save_config', {
      config: {
        mode,
        allowed_users: allowedUsers,
        activation_keywords: keywords,
        response_header: responseHeader,
        forward_to_engine: forward,
        allow_pc_control: allowPcControl,
        auto_connect: autoConnect,
        voice_mode: safeVoiceMode,
        voice_sample: voiceSample,
        voice_speed: Number(voiceSpeed),
        voice_temperature: Number(voiceTemperature),
        voice_gender: voiceGender,
        edge_voice_id: edgeVoiceId,
        edge_voice_id_en: edgeVoiceIdEn,
        edge_voice_id_de: edgeVoiceIdDe,
        eleven_voice_id: elevenVoiceId,
        eleven_api_key: elevenApiKey,
      },
    });
    setDirty(false);
    if (typeof onDirtyChange === 'function') onDirtyChange(false);
  };

  // Expose saveConfig to parent SettingsModal via saveTriggerRef
  useEffect(() => {
    if (saveTriggerRef) {
      saveTriggerRef.current = saveConfig;
    }
  });

  const handleAddPhone = () => {
    const p = newPhoneInput.trim();
    if (!p) return;
    const formatted = p.startsWith('+') ? p : '+' + p;
    if (!allowedUsers.includes(formatted)) {
      setAllowedUsers([...allowedUsers, formatted]);
      setDirty(true);
    }
    setNewPhoneInput('');
  };

  const handleRemovePhone = (phoneToRemove) => {
    setAllowedUsers(allowedUsers.filter(u => u !== phoneToRemove));
    setDirty(true);
  };

  const handleAddKeyword = () => {
    const kw = newKeywordInput.trim();
    if (!kw) return;
    if (!keywords.includes(kw)) {
      setKeywords([...keywords, kw]);
      setDirty(true);
    }
    setNewKeywordInput('');
  };

  const handleRemoveKeyword = (kwToRemove) => {
    setKeywords(keywords.filter(k => k !== kwToRemove));
    setDirty(true);
  };

  const confirmLogout = () => {
    const msg = t('waConfirmUnlinkMsg');
    if (window.confirm(msg)) send('logout');
  };

  const stopAudio = () => {
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current.currentTime = 0;
      audioRef.current = null;
    }
    setPlayingVoiceId(null);
    setPreviewLoading(false);
  };

  const playAudioBlob = (urlOrData, voiceId) => {
    stopAudio();
    try {
      let playSource = urlOrData;
      // Convert base64 data URI to Blob URL to guarantee Electron and browser HTML5 Audio playback compatibility
      if (typeof urlOrData === 'string' && urlOrData.startsWith('data:audio/')) {
        try {
          const parts = urlOrData.split(',');
          const mime = parts[0].match(/:(.*?);/)[1];
          const bstr = atob(parts[1]);
          let n = bstr.length;
          const u8arr = new Uint8Array(n);
          while (n--) {
            u8arr[n] = bstr.charCodeAt(n);
          }
          const blob = new Blob([u8arr], { type: mime });
          playSource = URL.createObjectURL(blob);
        } catch {
          playSource = urlOrData;
        }
      }

      const a = new Audio(playSource);
      if (previewTypeRef.current !== 'edge') {
        const rate = Math.max(0.5, Math.min(2.0, Number(voiceSpeed) || 1.0));
        a.playbackRate = rate;
        a.preservesPitch = true;
      }
      audioRef.current = a;
      setPlayingVoiceId(voiceId);
      a.onended = () => {
        setPlayingVoiceId(null);
        audioRef.current = null;
      };
      a.onerror = (e) => {
        console.warn('Audio preview playback error:', e);
        setPlayingVoiceId(null);
        setPreviewLoading(false);
        audioRef.current = null;
      };
      const playPromise = a.play();
      if (playPromise !== undefined) {
        playPromise.catch((err) => {
          console.warn('Audio play() rejected:', err);
          setPlayingVoiceId(null);
          setPreviewLoading(false);
        });
      }
    } catch (err) {
      console.warn('playAudioBlob instantiation error:', err);
      setPlayingVoiceId(null);
      setPreviewLoading(false);
    }
  };

  const handlePreviewVoice = (type, id, previewUrl = null) => {
    if (playingVoiceId === id) {
      stopAudio();
      return;
    }
    stopAudio();
    previewTypeRef.current = type;
    if (previewUrl) {
      playAudioBlob(previewUrl, id);
      return;
    }
    setPreviewLoading(true);
    setPlayingVoiceId(id);
    send('preview_voice', {
      voice_type: type,
      voice_id: id,
      voice_speed: Number(voiceSpeed) || 1.0,
      voice_temperature: Number(voiceTemperature) || 0.3,
      ...(type === 'eleven' && elevenApiKey.trim() ? { api_key: elevenApiKey.trim() } : {}),
    });
  };

  const btn = 'flex items-center gap-1.5 px-3.5 py-2 rounded-xl border text-xs font-semibold transition-all cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed';
  const field = 'w-full bg-black/40 border border-white/10 rounded-xl px-4 py-2.5 text-sm text-slate-200 focus:outline-none placeholder:text-slate-600';
  const requestError = status?.requestError;

  return (
    <section>
      <h3 style={{ color: 'var(--color-brand)' }} className="text-xs font-bold uppercase tracking-wider mb-4 flex items-center gap-2">
        <FiMessageCircle className="w-4 h-4" /> WhatsApp
      </h3>

      <div style={{ borderColor: 'var(--color-brand-border)' }} className="bg-slate-900/60 rounded-2xl p-4 border space-y-4">
        {/* Status row */}
        <div className="flex items-center justify-between gap-3">
          <div className="flex items-center gap-2 text-sm text-slate-200">
            <span className={`w-2.5 h-2.5 rounded-full ${meta.color}`} />
            <span className="font-semibold">{t(meta.key)}</span>
            {state === 'reconnecting' && status?.attempt && (
              <span className="text-[11px] text-slate-400">({t('waAttemptCount')} {status.attempt})</span>
            )}
          </div>
          {status?.me?.phone && state === 'connected' && (
            <span className="flex items-center gap-1 text-[11px] font-mono text-emerald-300" dir="ltr">
              <FiSmartphone className="w-3.5 h-3.5" /> +{status.me.phone}{status.me.name ? ` · ${status.me.name}` : ''}
            </span>
          )}
        </div>

        {/* Environment problems */}
        {backendConnected && status && status.node_available === false && (
          <Notice error text={t('waNodeMissingError')} />
        )}
        {backendConnected && status && status.node_available !== false && status.bridge_ready === false && (
          <Notice error text={t('waBridgeMissingError')} />
        )}
        {(status?.error && state === 'error') && <Notice error text={status.error} />}
        {requestError && <Notice error text={requestError} />}

        {/* QR */}
        {state === 'qr' && status?.qr && (
          <div className="flex flex-col items-center gap-2 p-3 rounded-xl bg-white/5 border border-white/10">
            <img src={status.qr} alt="WhatsApp QR" className="w-56 h-56 rounded-lg bg-white p-2" />
            <p className="text-[11px] text-slate-300 text-center leading-relaxed">
              {t('waQrInstructions')}
            </p>
          </div>
        )}

        {/* Connection controls */}
        <div className="flex items-center gap-2 flex-wrap">
          {!active ? (
            <button type="button" disabled={!backendConnected || busy} onClick={() => send('connect')}
              className={`${btn} bg-emerald-500/20 hover:bg-emerald-500/30 border-emerald-500/40 text-emerald-300`}>
              <FiLink className="w-4 h-4" />
              {status?.has_session ? t('waConnectBtn') : t('waLinkQrBtn')}
            </button>
          ) : (
            <button type="button" disabled={busy} onClick={() => send('disconnect')}
              className={`${btn} bg-amber-500/15 hover:bg-amber-500/25 border-amber-500/40 text-amber-300`}>
              <FiPower className="w-4 h-4" /> {t('waDisconnectBtn')}
            </button>
          )}
          {state === 'error' && (
            <button type="button" disabled={busy} onClick={() => send('connect')}
              className={`${btn} bg-white/5 hover:bg-white/10 border-white/15 text-slate-200`}>
              <FiRefreshCw className="w-4 h-4" /> {t('waRetryBtn')}
            </button>
          )}
          {(status?.has_session || state === 'connected') && (
            <button type="button" disabled={busy || !backendConnected} onClick={confirmLogout}
              className={`${btn} bg-red-500/15 hover:bg-red-500/25 border-red-500/40 text-red-300`}>
              <FiLogOut className="w-4 h-4" /> {t('waUnlinkBtn')}
            </button>
          )}
          <button type="button" disabled={!backendConnected || busy} onClick={() => send('get_status')}
            title={t('waRefreshStatusTitle')}
            className={`${btn} bg-white/5 hover:bg-white/10 border-white/15 text-slate-300`}>
            <FiRefreshCw className={`w-4 h-4 ${busy ? 'animate-spin' : ''}`} />
          </button>
        </div>

        {/* Access policy */}
        <div className="pt-3 border-t border-slate-800 space-y-3">
          <label className="block text-xs font-medium text-slate-400 uppercase tracking-wider">
            {t('waAcceptedSourceLabel')}
          </label>
          <div className="grid grid-cols-2 gap-2">
            {[
              { v: 'self-chat', key: 'waSelfChat' },
              { v: 'bot', key: 'waCustomNumbers' },
            ].map(o => (
              <button key={o.v} type="button"
                onClick={() => { setMode(o.v); setDirty(true); }}
                style={mode === o.v ? { borderColor: 'var(--color-brand)', backgroundColor: 'var(--color-brand-bg-dark)' } : undefined}
                className={`px-3 py-2 rounded-xl border text-xs cursor-pointer transition-all ${mode === o.v ? 'text-white font-bold' : 'bg-black/30 border-white/10 text-slate-300 hover:bg-white/10'}`}>
                {t(o.key)}
              </button>
            ))}
          </div>

          {mode === 'bot' && (
            <div className="space-y-4 pt-1">
              {/* Allowed Phone Numbers Management */}
              <div>
                <label className="block text-xs text-slate-300 font-semibold mb-1.5 flex items-center gap-1.5">
                  <FiSmartphone className="w-3.5 h-3.5 text-emerald-400" />
                  {t('waAllowedNumbersTitle')}
                </label>
                
                {/* List of active allowed phones */}
                <div className="flex flex-wrap gap-1.5 mb-2">
                  {allowedUsers.length === 0 ? (
                    <span className="text-[11px] text-amber-400/80 italic">
                      {t('waNoNumbersNotice')}
                    </span>
                  ) : (
                    allowedUsers.map(num => (
                      <span key={num} className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-emerald-500/15 border border-emerald-500/30 text-emerald-300 font-mono text-xs">
                        {num}
                        <button
                          type="button"
                          onClick={() => handleRemovePhone(num)}
                          className="hover:text-red-400 p-0.5 rounded cursor-pointer transition-colors"
                          title={t('removeItem')}
                        >
                          <FiTrash2 size={11} />
                        </button>
                      </span>
                    ))
                  )}
                </div>

                {/* Input to add a new phone */}
                <div className="flex gap-2">
                  <input
                    dir="ltr"
                    type="tel"
                    value={newPhoneInput}
                    placeholder="+9665XXXXXXXX"
                    onChange={(e) => setNewPhoneInput(e.target.value)}
                    onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); handleAddPhone(); } }}
                    className={`${field} font-mono`}
                  />
                  <button
                    type="button"
                    onClick={handleAddPhone}
                    className="flex items-center gap-1 px-3 py-2 rounded-xl bg-emerald-500/20 hover:bg-emerald-500/30 border border-emerald-500/40 text-emerald-300 text-xs font-semibold cursor-pointer shrink-0"
                  >
                    <FiPlus className="w-3.5 h-3.5" />
                    <span>{t('waAddPhoneBtn')}</span>
                  </button>
                </div>
              </div>

              {/* Activation Keywords Management */}
              <div className="pt-2 border-t border-slate-800/80">
                <label className="block text-xs text-slate-300 font-semibold mb-1 flex items-center gap-1.5">
                  <FiKey className="w-3.5 h-3.5 text-amber-400" />
                  {t('waKeywordsTitle')}
                </label>
                <p className="text-[11px] text-slate-400 mb-2 leading-relaxed">
                  {t('waKeywordsDesc')}
                </p>

                {/* List of active keywords */}
                <div className="flex flex-wrap gap-1.5 mb-2">
                  {keywords.length === 0 ? (
                    <span className="text-[11px] text-slate-500 italic">
                      {t('waNoKeywordsNotice')}
                    </span>
                  ) : (
                    keywords.map(kw => (
                      <span key={kw} className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-amber-500/15 border border-amber-500/30 text-amber-300 font-medium text-xs">
                        {kw}
                        <button
                          type="button"
                          onClick={() => handleRemoveKeyword(kw)}
                          className="hover:text-red-400 p-0.5 rounded cursor-pointer transition-colors"
                          title={t('removeItem')}
                        >
                          <FiTrash2 size={11} />
                        </button>
                      </span>
                    ))
                  )}
                </div>

                {/* Input to add a new keyword */}
                <div className="flex gap-2">
                  <input
                    type="text"
                    value={newKeywordInput}
                    placeholder={t('waKeywordPlaceholder')}
                    onChange={(e) => setNewKeywordInput(e.target.value)}
                    onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); handleAddKeyword(); } }}
                    className={field}
                  />
                  <button
                    type="button"
                    onClick={handleAddKeyword}
                    className="flex items-center gap-1 px-3 py-2 rounded-xl bg-amber-500/20 hover:bg-amber-500/30 border border-amber-500/40 text-amber-300 text-xs font-semibold cursor-pointer shrink-0"
                  >
                    <FiPlus className="w-3.5 h-3.5" />
                    <span>{t('waAddKeywordBtn')}</span>
                  </button>
                </div>
              </div>
            </div>
          )}

          {/* Custom WhatsApp Reply Header */}
          <div className="pt-3 border-t border-slate-800 space-y-2">
            <label className="block text-xs font-semibold text-slate-300 flex items-center gap-1.5 uppercase tracking-wider">
              <FiTag className="w-3.5 h-3.5 text-emerald-400" />
              {t('waHeaderTitle')}
            </label>
            <p className="text-[11px] text-slate-400 leading-relaxed">
              {t('waHeaderDesc')}
            </p>
            <input
              type="text"
              value={responseHeader}
              placeholder={t('waHeaderPlaceholder')}
              onChange={(e) => {
                setResponseHeader(e.target.value);
                setDirty(true);
                if (typeof onDirtyChange === 'function') onDirtyChange(true);
              }}
              className={field}
            />
          </div>

          {/* Voice Engine & Personality Selection */}
          <div className="pt-3 border-t border-slate-800 space-y-3">
            <label className="block text-xs font-semibold text-slate-300 flex items-center gap-1.5 uppercase tracking-wider">
              <FiMic className="w-3.5 h-3.5 text-sky-400" />
              {t('waVoiceSectionTitle')}
            </label>
            <p className="text-[11px] text-slate-400 leading-relaxed">
              {t('waVoiceSectionDesc')}
            </p>

            <div className="grid grid-cols-3 gap-2">
              <button
                type="button"
                onClick={() => { setVoiceMode('fast'); setDirty(true); }}
                style={voiceMode === 'fast' ? { borderColor: 'var(--color-brand)', backgroundColor: 'var(--color-brand-bg-dark)' } : undefined}
                className={`p-2.5 rounded-xl border text-xs cursor-pointer flex flex-col items-start gap-1 transition-all ${voiceMode === 'fast' ? 'text-white font-bold' : 'bg-black/30 border-white/10 text-slate-300 hover:bg-white/10'}`}
              >
                <span className="flex items-center gap-1 text-sky-400 font-semibold">
                  <FiZap className="w-3.5 h-3.5" />
                  {t('waVoiceFastTitle')}
                </span>
                <span className="text-[10px] text-slate-400 font-normal">
                  {t('waVoiceFastDesc')}
                </span>
              </button>

              <button
                type="button"
                onClick={() => { setVoiceMode('elevenlabs'); if (hasElevenPro) setDirty(true); }}
                style={voiceMode === 'elevenlabs' ? { borderColor: hasElevenPro ? 'var(--color-brand)' : 'rgba(245, 158, 11, 0.55)', backgroundColor: hasElevenPro ? 'var(--color-brand-bg-dark)' : 'rgba(120, 53, 15, 0.25)' } : undefined}
                className={`p-2.5 rounded-xl border text-xs cursor-pointer flex flex-col items-start gap-1 transition-all ${voiceMode === 'elevenlabs' ? 'text-white font-bold' : 'bg-black/30 border-white/10 text-slate-300 hover:bg-white/10'}`}
              >
                <span className="w-full flex items-center justify-between gap-1 text-purple-400 font-semibold">
                  <span className="flex items-center gap-1 truncate">
                    <FiMic className="w-3.5 h-3.5 shrink-0" />
                    <span className="truncate">{t('waVoiceElevenTitle')}</span>
                  </span>
                  {!hasElevenPro && <ProBadge locked />}
                </span>
                <span className="text-[10px] text-slate-400 font-normal">
                  {t('waVoiceElevenDesc')}
                </span>
              </button>

              <button
                type="button"
                onClick={() => { setVoiceMode('clone'); if (hasClonePro) setDirty(true); }}
                style={voiceMode === 'clone' ? { borderColor: hasClonePro ? 'var(--color-brand)' : 'rgba(245, 158, 11, 0.55)', backgroundColor: hasClonePro ? 'var(--color-brand-bg-dark)' : 'rgba(120, 53, 15, 0.25)' } : undefined}
                className={`p-2.5 rounded-xl border text-xs cursor-pointer flex flex-col items-start gap-1 transition-all ${voiceMode === 'clone' ? 'text-white font-bold' : 'bg-black/30 border-white/10 text-slate-300 hover:bg-white/10'}`}
              >
                <span className="w-full flex items-center justify-between gap-1 text-emerald-400 font-semibold">
                  <span className="flex items-center gap-1 truncate">
                    <FiUserCheck className="w-3.5 h-3.5 shrink-0" />
                    <span className="truncate">{t('waVoiceCloneTitle')}</span>
                  </span>
                  {!hasClonePro && <ProBadge locked />}
                </span>
                <span className="text-[10px] text-slate-400 font-normal">
                  {t('waVoiceCloneDesc')}
                </span>
              </button>
            </div>

            {voiceMode === 'fast' && (() => {
              const allEdgeVoices = (status?.edge_voices && status.edge_voices.length > 0)
                ? status.edge_voices
                : DEFAULT_EDGE_VOICES;
              const filteredVoices = allEdgeVoices.filter(v =>
                edgeFilterLang === 'multi'
                  ? v.id.toLowerCase().includes('multilingual')
                  : v.locale.toLowerCase().startsWith(edgeFilterLang + '-')
              );
              const countAr = allEdgeVoices.filter(v => v.locale.toLowerCase().startsWith('ar-')).length;
              const countEn = allEdgeVoices.filter(v => v.locale.toLowerCase().startsWith('en-')).length;
              const countDe = allEdgeVoices.filter(v => v.locale.toLowerCase().startsWith('de-')).length;
              const countMulti = allEdgeVoices.filter(v => v.id.toLowerCase().includes('multilingual')).length;

              const activeEdgeVoiceId =
                edgeFilterLang === 'en'
                  ? edgeVoiceIdEn
                  : edgeFilterLang === 'de'
                    ? edgeVoiceIdDe
                    : edgeFilterLang === 'multi'
                      ? (filteredVoices.some(v => v.id === edgeVoiceId) ? edgeVoiceId : (filteredVoices[0]?.id || edgeVoiceId))
                      : edgeVoiceId;

              const handleSelectEdgeVoice = (nextId) => {
                if (edgeFilterLang === 'en') setEdgeVoiceIdEn(nextId);
                else if (edgeFilterLang === 'de') setEdgeVoiceIdDe(nextId);
                else setEdgeVoiceId(nextId);
                setDirty(true);
              };

              return (
                <div className="space-y-2.5 p-2.5 rounded-xl bg-black/20 border border-white/5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-xs text-slate-300">
                      {t('waFilterVoiceByLang')}
                    </span>
                    <div className="flex flex-wrap gap-1.5">
                      {[
                        { id: 'ar', label: `${t('waLangArabic')} (${countAr || 32})` },
                        { id: 'en', label: `English (${countEn || 47})` },
                        { id: 'de', label: `Deutsch (${countDe || 10})` },
                        { id: 'multi', label: `${t('waLangMultilingualStar')} (${countMulti || 7})` },
                      ].map(l => (
                        <button
                          key={l.id}
                          type="button"
                          onClick={() => setEdgeFilterLang(l.id)}
                          className={`px-2 py-0.5 rounded-lg text-[11px] font-medium cursor-pointer border transition-colors ${edgeFilterLang === l.id ? 'bg-sky-500/20 border-sky-400/40 text-sky-300' : 'bg-white/5 border-white/10 text-slate-400 hover:text-slate-200'}`}
                        >
                          {l.label}
                        </button>
                      ))}
                    </div>
                  </div>

                  <div className="space-y-1">
                    <label className="block text-xs text-slate-300">
                      {edgeFilterLang === 'en'
                        ? t('waEnglishNeuralVoice')
                        : edgeFilterLang === 'de'
                          ? t('waGermanNeuralVoice')
                          : edgeFilterLang === 'multi'
                            ? t('waMultiNeuralVoice')
                            : t('waArabicNeuralVoice')}
                    </label>
                    <div className="flex items-center gap-2">
                      <select
                        value={activeEdgeVoiceId}
                        onChange={(e) => handleSelectEdgeVoice(e.target.value)}
                        className={`${field} py-1.5 text-xs font-mono flex-1`}
                      >
                        {filteredVoices.map(v => (
                          <option key={v.id} value={v.id} className="bg-slate-900 text-slate-200">
                            {v.id} ({v.gender}) - {v.locale}
                          </option>
                        ))}
                      </select>
                      <button
                        type="button"
                        title={t('waPreviewVoiceTitle')}
                        onClick={() => handlePreviewVoice('edge', activeEdgeVoiceId)}
                        disabled={previewLoading && playingVoiceId === activeEdgeVoiceId}
                        className={`px-3 py-2 rounded-xl border flex items-center justify-center transition-all cursor-pointer ${playingVoiceId === activeEdgeVoiceId ? 'bg-sky-500 text-white border-sky-400' : 'bg-sky-500/10 border-sky-500/30 text-sky-300 hover:bg-sky-500/20'}`}
                      >
                        {playingVoiceId === activeEdgeVoiceId ? (
                          <FiSquare className="w-3.5 h-3.5 fill-current animate-pulse" />
                        ) : (
                          <FiPlay className="w-3.5 h-3.5 fill-current" />
                        )}
                      </button>
                    </div>
                  </div>

                  {/* Active Per-Language Edge Voice Summary */}
                  <div className="flex flex-wrap gap-1.5 pt-1 text-[10px]">
                    {[
                      { langKey: 'ar', tag: 'AR', val: edgeVoiceId },
                      { langKey: 'en', tag: 'EN', val: edgeVoiceIdEn },
                      { langKey: 'de', tag: 'DE', val: edgeVoiceIdDe },
                    ].map(chip => (
                      <button
                        key={chip.langKey}
                        type="button"
                        onClick={() => setEdgeFilterLang(chip.langKey)}
                        className={`px-2 py-0.5 rounded-md border font-mono cursor-pointer transition-colors ${edgeFilterLang === chip.langKey ? 'bg-sky-500/15 border-sky-400/40 text-sky-200' : 'bg-white/5 border-white/10 text-slate-400 hover:text-slate-200'}`}
                      >
                        <span className="font-bold text-sky-300">{chip.tag}:</span> {chip.val}
                      </button>
                    ))}
                  </div>
                  <p className="text-[10px] text-slate-400 leading-tight">
                    {t('waMultiLangAutoHint')}
                  </p>
                </div>
              );
            })()}

            {voiceMode === 'elevenlabs' && !hasElevenPro && (
              <ProFeatureBanner
                title={t('proLockedVoiceTitle')}
                description={t('proLockedVoiceDesc')}
              />
            )}

            {voiceMode === 'elevenlabs' && hasElevenPro && (() => {
              const currentElevenVoices = (status?.eleven_voices && status.eleven_voices.length > 0)
                ? status.eleven_voices
                : (elevenApiKey ? DEFAULT_ELEVEN_VOICES : []);
              const hasVoices = currentElevenVoices.length > 0;
              const isKeySaved = Boolean(status?.config?.eleven_api_key || elevenApiKey);

              const matchesLang = (ev, langCode) => {
                const cat = String(ev.category || '').toLowerCase();
                if (langCode === 'mine') {
                  return Boolean(ev.is_mine) || ['cloned', 'generated', 'professional'].includes(cat);
                }
                const langs = Array.isArray(ev.languages) ? ev.languages.map(l => String(l).toLowerCase()) : [];
                const primaryLang = String(ev.language || '').toLowerCase();
                const blob = `${ev.name || ''} ${ev.full_name || ''} ${ev.accent || ''} ${ev.description || ''} ${primaryLang}`.toLowerCase();
                if (langCode === 'ar') {
                  return primaryLang === 'ar' || langs.includes('ar') ||
                    /\b(ar|arabic|egyptian|levantine|gulf|saudi|syrian|jordanian|lebanese|moroccan|iraqi|khaleeji|middle eastern)\b/.test(blob) ||
                    /[\u0600-\u06FF]/.test(blob);
                }
                if (langCode === 'de') {
                  return primaryLang === 'de' || langs.includes('de') ||
                    /\b(de|german|deutsch|austrian|swiss|bavarian)\b/.test(blob);
                }
                if (langCode === 'en') {
                  return primaryLang === 'en' || langs.includes('en') ||
                    /\b(en|english|american|british|australian|irish|scottish|canadian|us|uk)\b/.test(blob);
                }
                return true;
              };

              const mineCount = currentElevenVoices.filter(ev => matchesLang(ev, 'mine')).length;
              const arCount = currentElevenVoices.filter(ev => matchesLang(ev, 'ar')).length;
              const deCount = currentElevenVoices.filter(ev => matchesLang(ev, 'de')).length;
              const enCount = currentElevenVoices.filter(ev => matchesLang(ev, 'en')).length;

              const filteredElevenVoices = elevenFilterLang === 'all'
                ? currentElevenVoices
                : currentElevenVoices.filter(ev => matchesLang(ev, elevenFilterLang));

              return (
                <div className="space-y-3 p-3 rounded-xl bg-black/20 border border-purple-500/25">
                  {/* ElevenLabs API Key Setup & Verification Section */}
                  <div className="space-y-2 pb-2.5 border-b border-purple-500/20">
                    <div className="flex items-center justify-between">
                      <label className="text-xs font-semibold text-purple-300 flex items-center gap-1.5">
                        <FiKey className="w-3.5 h-3.5 text-purple-400" />
                        {t('waElevenApiKeyLabel')}
                      </label>
                      {isKeySaved ? (
                        <span className="text-[10px] bg-emerald-500/20 text-emerald-300 px-2 py-0.5 rounded-full border border-emerald-500/30 flex items-center gap-1">
                          <FiCheck className="w-3 h-3" />
                          {t('waElevenKeySaved')}
                        </span>
                      ) : (
                        <span className="text-[10px] bg-amber-500/20 text-amber-300 px-2 py-0.5 rounded-full border border-amber-500/30">
                          {t('waElevenKeyRequired')}
                        </span>
                      )}
                    </div>

                    <div className="flex items-center gap-2">
                      <div className="relative flex-1">
                        <input
                          type={showElevenApiKey ? 'text' : 'password'}
                          value={elevenApiKey}
                          placeholder={t('waElevenKeyPlaceholder')}
                          onChange={(e) => {
                            setElevenApiKey(e.target.value);
                            setDirty(true);
                            setElevenVerifyResult(null);
                          }}
                          className={`${field} py-1.5 text-xs font-mono pr-9`}
                        />
                        <button
                          type="button"
                          onClick={() => setShowElevenApiKey(!showElevenApiKey)}
                          className="absolute right-2.5 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-200 p-1 cursor-pointer"
                          title={showElevenApiKey ? t('waHideKeyTitle') : t('waShowKeyTitle')}
                        >
                          {showElevenApiKey ? <FiEyeOff size={13} /> : <FiEye size={13} />}
                        </button>
                      </div>

                      <button
                        type="button"
                        onClick={handleVerifyElevenLabs}
                        disabled={isVerifyingEleven || !backendConnected}
                        className="flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-purple-600 hover:bg-purple-500 disabled:opacity-50 text-white text-xs font-semibold cursor-pointer shrink-0 transition-all shadow-md shadow-purple-950/40"
                      >
                        <FiRefreshCw className={`w-3.5 h-3.5 ${isVerifyingEleven ? 'animate-spin' : ''}`} />
                        <span>{isVerifyingEleven ? t('waVerifyingShort') : t('waVerifyFetchBtn')}</span>
                      </button>
                    </div>

                    {elevenVerifyResult && (
                      <div className={`p-2 rounded-lg text-[11px] flex items-center gap-1.5 ${elevenVerifyResult.ok ? 'bg-emerald-500/15 border border-emerald-500/30 text-emerald-300' : 'bg-red-500/15 border border-red-500/30 text-red-300'}`}>
                        {elevenVerifyResult.ok ? <FiCheckCircle className="w-3.5 h-3.5 shrink-0" /> : <FiAlertCircle className="w-3.5 h-3.5 shrink-0" />}
                        <span>{elevenVerifyResult.msg}</span>
                      </div>
                    )}
                  </div>

                  {/* Available Voices Dropdown (Shown when verified / voices available) */}
                  {hasVoices ? (
                    <div className="space-y-2">
                      <div className="flex items-center justify-between">
                        <span className="text-xs font-semibold text-purple-300 flex items-center gap-1.5">
                          <FiMic className="w-3.5 h-3.5" />
                          {t('waElevenLibraryLabel')}
                        </span>
                        <div className="flex items-center gap-2">
                          <div className="flex flex-wrap gap-1">
                            {[
                              { id: 'mine', label: `★ ${t('waElevenMineFilter') || 'أصواتي'} (${mineCount})` },
                              { id: 'ar', label: `${t('waElevenArabicFilter') || 'العربية'} (${arCount})` },
                              { id: 'de', label: `Deutsch (${deCount})` },
                              { id: 'en', label: `English (${enCount})` },
                              { id: 'all', label: `${t('waAllLabel')} (${currentElevenVoices.length})` },
                            ].map(tab => (
                              <button
                                key={tab.id}
                                type="button"
                                onClick={() => setElevenFilterLang(tab.id)}
                                className={`px-2 py-0.5 rounded-lg text-[10px] font-medium cursor-pointer border transition-colors ${elevenFilterLang === tab.id ? 'bg-purple-500/30 border-purple-400/50 text-purple-200' : 'bg-white/5 border-white/10 text-slate-400 hover:text-slate-200'}`}
                              >
                                {tab.label}
                              </button>
                            ))}
                          </div>
                        </div>
                      </div>

                      <div className="flex items-center gap-2">
                        <select
                          value={elevenVoiceId}
                          onChange={(e) => { setElevenVoiceId(e.target.value); setDirty(true); }}
                          className={`${field} py-1.5 text-xs font-mono flex-1`}
                        >
                          {filteredElevenVoices.length === 0 ? (
                            <option value="" disabled className="bg-slate-900 text-slate-400">
                              — لا توجد أصوات مطابقة لهذا الفلتر (اضغط التحقق وجلب الأصوات) —
                            </option>
                          ) : filteredElevenVoices.map(ev => (
                            <option key={ev.id} value={ev.id} className="bg-slate-900 text-slate-200">
                              {(ev.is_mine || ['cloned', 'generated', 'professional'].includes(String(ev.category || '').toLowerCase())) ? '★ ' : ''}
                              {ev.name} ({ev.gender}){ev.accent ? ` [${ev.accent}]` : ''}{ev.category && ev.category !== 'premade' ? ` (${ev.category})` : ''}
                            </option>
                          ))}
                        </select>
                        {(() => {
                          const currentEv = currentElevenVoices.find(v => v.id === elevenVoiceId);
                          return (
                            <button
                              type="button"
                              title={t('waPreviewVoiceTitle')}
                              onClick={() => handlePreviewVoice('eleven', elevenVoiceId, currentEv?.preview_url)}
                              className={`px-3 py-2 rounded-xl border flex items-center justify-center transition-all cursor-pointer ${playingVoiceId === elevenVoiceId ? 'bg-purple-500 text-white border-purple-400' : 'bg-purple-500/10 border-purple-500/30 text-purple-300 hover:bg-purple-500/20'}`}
                            >
                              {playingVoiceId === elevenVoiceId ? (
                                <FiSquare className="w-3.5 h-3.5 fill-current animate-pulse" />
                              ) : (
                                <FiPlay className="w-3.5 h-3.5 fill-current" />
                              )}
                            </button>
                          );
                        })()}
                      </div>
                    </div>
                  ) : (
                    <div className="p-2.5 rounded-lg bg-purple-950/30 border border-purple-500/20 text-center">
                      <p className="text-[11px] text-purple-200 leading-relaxed">
                        {t('waElevenEmptyNotice')}
                      </p>
                    </div>
                  )}

                  <p className="text-[10px] text-slate-400 leading-tight">
                    {t('waElevenHdDesc')}
                  </p>
                </div>
              );
            })()}

            {voiceMode === 'clone' && !hasClonePro && (
              <ProFeatureBanner
                title={t('proLockedVoiceTitle')}
                description={t('proLockedVoiceDesc')}
              />
            )}

            {voiceMode === 'clone' && hasClonePro && (
              <div className="space-y-1.5 p-2.5 rounded-xl bg-black/20 border border-white/5">
                <label className="block text-xs text-slate-300">
                  {t('waCloneSampleLabel')}
                </label>
                <div className="flex items-center gap-2">
                  <select
                    value={voiceSample}
                    onChange={(e) => { setVoiceSample(e.target.value); setDirty(true); }}
                    className={`${field} py-1.5 text-xs font-mono flex-1`}
                  >
                    {(status?.available_voice_samples && status.available_voice_samples.length > 0
                      ? status.available_voice_samples
                      : ['default_arabic.wav', 'arabic_narrator.wav']
                    ).map(samp => (
                      <option key={samp} value={samp} className="bg-slate-900 text-slate-200">
                        {samp}
                      </option>
                    ))}
                  </select>
                  <button
                    type="button"
                    title={t('waPreviewSampleTitle')}
                    onClick={() => handlePreviewVoice('clone', voiceSample)}
                    className={`px-3 py-2 rounded-xl border flex items-center justify-center transition-all cursor-pointer ${playingVoiceId === voiceSample ? 'bg-emerald-500 text-white border-emerald-400' : 'bg-emerald-500/10 border-emerald-500/30 text-emerald-300 hover:bg-emerald-500/20'}`}
                  >
                    {playingVoiceId === voiceSample ? (
                      <FiSquare className="w-3.5 h-3.5 fill-current animate-pulse" />
                    ) : (
                      <FiPlay className="w-3.5 h-3.5 fill-current" />
                    )}
                  </button>
                </div>

                {/* Speed & Temperature Controls */}
                <div className="grid grid-cols-2 gap-3 pt-2 border-t border-white/5">
                  <div className="space-y-1">
                    <div className="flex justify-between items-center text-[11px]">
                      <span className="text-slate-300 font-medium">{t('waSpeechSpeedLabel')}</span>
                      <span className="text-emerald-400 font-mono font-bold">{voiceSpeed}x</span>
                    </div>
                    <input
                      type="range"
                      min="0.8"
                      max="1.6"
                      step="0.05"
                      value={voiceSpeed}
                      onChange={(e) => { setVoiceSpeed(parseFloat(e.target.value)); setDirty(true); }}
                      className="w-full accent-emerald-500 cursor-pointer h-1.5 bg-slate-800 rounded-lg"
                    />
                    <div className="flex justify-between text-[9px] text-slate-500">
                      <span>0.8x</span>
                      <span>1.15x ({t('waRecommendedTag')})</span>
                      <span>1.6x</span>
                    </div>
                  </div>

                  <div className="space-y-1">
                    <div className="flex justify-between items-center text-[11px]">
                      <span className="text-slate-300 font-medium">{t('waTemperatureLabel')}</span>
                      <span className="text-emerald-400 font-mono font-bold">{voiceTemperature}</span>
                    </div>
                    <input
                      type="range"
                      min="0.1"
                      max="0.8"
                      step="0.05"
                      value={voiceTemperature}
                      onChange={(e) => { setVoiceTemperature(parseFloat(e.target.value)); setDirty(true); }}
                      className="w-full accent-emerald-500 cursor-pointer h-1.5 bg-slate-800 rounded-lg"
                    />
                    <div className="flex justify-between text-[9px] text-slate-500">
                      <span>0.1 ({t('waExactMatchTag')})</span>
                      <span>0.3 ({t('waRecommendedTag')})</span>
                      <span>0.8 ({t('waCreativeTag')})</span>
                    </div>
                  </div>
                </div>

                <p className="text-[10px] text-slate-400 leading-tight">
                  {t('waLocalCloneGpuNote')}
                </p>
              </div>
            )}
          </div>

          <Toggle label={t('waForwardToggle')}
            checked={forward} onChange={(v) => { setForward(v); setDirty(true); if (typeof onDirtyChange === 'function') onDirtyChange(true); }} />
          <Toggle label={t('waAllowPcToggle')}
            checked={allowPcControl} onChange={(v) => { setAllowPcControl(v); setDirty(true); if (typeof onDirtyChange === 'function') onDirtyChange(true); }} />
          <Toggle label={t('waAutoConnectToggle')}
            checked={autoConnect} onChange={(v) => { setAutoConnect(v); setDirty(true); if (typeof onDirtyChange === 'function') onDirtyChange(true); }} />

          <div className="flex items-center justify-between gap-2">
            <span className="text-[11px] text-slate-500">
              {status?.stats ? t('waStatsSummary', {
                received: status.stats.received,
                accepted: status.stats.accepted,
                rejected: status.stats.rejected
              }) : ''}
            </span>
            <button type="button" disabled={!dirty || !backendConnected || busy} onClick={saveConfig}
              style={{ borderColor: 'var(--color-brand)', backgroundColor: 'var(--color-brand-bg-dark)' }}
              className={`${btn} text-white`}>
              <FiSave className="w-4 h-4" /> {t('waSaveSettingsBtn')}
            </button>
          </div>
        </div>
      </div>
    </section>
  );
}

function Notice({ text, error }) {
  return (
    <div className={`px-3 py-2 rounded-xl border text-xs flex items-start gap-2 ${error ? 'bg-red-500/15 border-red-500/40 text-red-300' : 'bg-emerald-500/15 border-emerald-500/40 text-emerald-300'}`}>
      {error ? <FiAlertCircle className="w-4 h-4 flex-shrink-0 mt-0.5" /> : <FiCheckCircle className="w-4 h-4 flex-shrink-0 mt-0.5" />}
      <span className="break-words">{text}</span>
    </div>
  );
}

function Toggle({ label, checked, onChange }) {
  return (
    <div className="flex items-center justify-between py-1">
      <span className="text-sm text-slate-300">{label}</span>
      <button type="button" onClick={() => onChange(!checked)}
        style={{ backgroundColor: checked ? 'var(--color-brand)' : '#334155' }}
        className="relative inline-flex h-6 w-11 items-center rounded-full transition-colors duration-200 flex-shrink-0">
        <span className={`inline-block h-4 w-4 transform rounded-full bg-white transition-transform duration-200 ${checked ? 'translate-x-6' : 'translate-x-1'}`} />
      </button>
    </div>
  );
}

