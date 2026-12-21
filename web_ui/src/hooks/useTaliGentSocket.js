import { useState, useEffect, useCallback, useRef } from 'react';
import { APP_CONFIG } from '../constants/config.js';
import { getTranslation } from '../i18n/translations.js';

const getActiveSocketLang = () => {
  try {
    return localStorage.getItem('taligent_language') || APP_CONFIG.DEFAULT_LANGUAGE || 'en';
  } catch {
    return APP_CONFIG.DEFAULT_LANGUAGE || 'en';
  }
};

const trSocket = (key, vars = null) => getTranslation(getActiveSocketLang(), key, vars);

export function settleExecutingActions(list, finalStatus = 'Stopped') {
  if (!Array.isArray(list)) return list;
  let changed = false;
  const next = list.map(m => {
    if (!Array.isArray(m?.actions) || !m.actions.some(a => a?.status === 'Executing...')) {
      return m;
    }
    changed = true;
    return {
      ...m,
      actions: m.actions.map(a => (a?.status === 'Executing...' ? { ...a, status: finalStatus } : a))
    };
  });
  return changed ? next : list;
}

export function useTaliGentSocket(url = 'ws://127.0.0.1:8765') {
  // State management
  const [isConnected, setIsConnected] = useState(false);
  const [agentStatus, setAgentStatus] = useState('idle');
  const [thoughts, setThoughts] = useState([]);
  const [messages, setMessages] = useState([]);
  const [activeThought, setActiveThought] = useState('');
  const [error, setError] = useState(null);

  // Context tokens & stats
  const [contextStats, setContextStats] = useState(() => {
    let lim = 0;
    try { lim = Number(localStorage.getItem('taligent_context_window') || 0); } catch {}
    return { currentTokens: 0, limitTokens: lim || 128000 };
  });
  const contextLimitRef = useRef(0);
  const applyContextWindow = useCallback((cw) => {
    const n = Number(cw);
    if (!n || n < 512) return;
    contextLimitRef.current = n;
    try { localStorage.setItem('taligent_context_window', String(n)); } catch {}
    setContextStats(prev => ({ ...prev, limitTokens: n }));
  }, []);

  // Capabilities & Security Scopes (persisted in localStorage and synced on connect)
  const [capabilities, setCapabilities] = useState(() => {
    const defaults = { vision: false, mouse: false, reasoning: true };
    try {
      const saved = JSON.parse(localStorage.getItem('taligent_capabilities') || 'null');
      if (saved && typeof saved === 'object') return { ...defaults, ...saved };
    } catch {}
    return defaults;
  });
  const capabilitiesRef = useRef(capabilities);
  useEffect(() => {
    capabilitiesRef.current = capabilities;
    try { localStorage.setItem('taligent_capabilities', JSON.stringify(capabilities)); } catch {}
  }, [capabilities]);

  const messagesRef = useRef(messages);
  useEffect(() => {
    messagesRef.current = messages;
  }, [messages]);

  const [securityScopes, setSecurityScopes] = useState(() => {
    const defaults = {
      allow_read: true,
      allow_write: true,
      allow_edit: true,
      allow_delete: false,
      allow_system_read: false,
      visible_terminal: false,
      full_yolo: false
    };
    try {
      const saved = JSON.parse(localStorage.getItem('taligent_security_scopes') || 'null');
      if (saved && typeof saved === 'object') return { ...defaults, ...saved };
    } catch {}
    return defaults;
  });
  const securityScopesRef = useRef(securityScopes);
  useEffect(() => {
    securityScopesRef.current = securityScopes;
    try { localStorage.setItem('taligent_security_scopes', JSON.stringify(securityScopes)); } catch {}
  }, [securityScopes]);

  const [autoReviewerEnabled, setAutoReviewerEnabled] = useState(() => {
    try { return localStorage.getItem('taligent_auto_reviewer') === 'true'; } catch { return false; }
  });
  const autoReviewerRef = useRef(autoReviewerEnabled);
  useEffect(() => {
    autoReviewerRef.current = autoReviewerEnabled;
    try { localStorage.setItem('taligent_auto_reviewer', String(autoReviewerEnabled)); } catch {}
  }, [autoReviewerEnabled]);

  // Reasoning control: global on/off + per-model effort (low/medium/high)
  const [reasoningEnabled, setReasoningEnabledState] = useState(() => {
    try { return localStorage.getItem('taligent_reasoning_enabled') !== 'false'; } catch { return true; }
  });
  const [modelEfforts, setModelEfforts] = useState(() => {
    try {
      const v = JSON.parse(localStorage.getItem('taligent_model_efforts') || '{}');
      return v && typeof v === 'object' ? v : {};
    } catch { return {}; }
  });
  const extraRootsRef = useRef([]);
  const contextSettingsRef = useRef((() => {
    try {
      const saved = JSON.parse(localStorage.getItem('taligent_system_settings') || '{}');
      return {
        autoCompaction: saved.autoCompaction !== false,
        compactionThreshold: Number(saved.compactionThreshold || 75),
      };
    } catch {
      return { autoCompaction: true, compactionThreshold: 75 };
    }
  })());
  const [activeWorkspace, setActiveWorkspace] = useState(null);
  const activeWorkspaceRef = useRef(null);

  useEffect(() => {
    activeWorkspaceRef.current = activeWorkspace;
  }, [activeWorkspace]);

  // Pending Permission Request from Backend
  const [pendingPermission, setPendingPermission] = useState(null);

  // Auto-generated concise session title from Engine
  const [autoSessionTitle, setAutoSessionTitle] = useState('');
  const [uiCommand, setUiCommand] = useState(null);

  // Live Watcher Subagent Status for long-running background GPU/ComfyUI jobs
  const [watcherStatus, setWatcherStatus] = useState(null);

  // Dedicated Context Compaction Status (independent of chat execution turns)
  const [compactState, setCompactState] = useState({ active: false, message: '' });
  const compactTimerRef = useRef(null);
  const compactedAtMsgCountRef = useRef(0);

  // Queue tracking
  const [queuedGoals, setQueuedGoals] = useState([]);

  // Helper to sort sessions newest-first (by updatedAt/createdAt/numeric id)
  const sortSessionsDesc = useCallback((list) => {
    const score = (s) => {
      if (!s) return 0;
      const explicit = Number(s.updatedAt || s.updated_at || s.createdAt || s.created_at || 0);
      if (explicit > 0) return explicit;
      const m = String(s.id || '').match(/\d{10,}/);
      return m ? Number(m[0]) : 0;
    };
    return [...(Array.isArray(list) ? list : [])].sort((a, b) => score(b) - score(a));
  }, []);

  // Sessions list (initialized from localStorage cache for instant recall)
  const [savedSessions, setSavedSessions] = useState(() => {
    try {
      const cached = localStorage.getItem('taligent_saved_sessions');
      if (cached) {
        const parsed = JSON.parse(cached);
        if (Array.isArray(parsed)) {
          const score = (s) => {
            const ex = Number(s?.updatedAt || s?.updated_at || s?.createdAt || s?.created_at || 0);
            if (ex > 0) return ex;
            const m = String(s?.id || '').match(/\d{10,}/);
            return m ? Number(m[0]) : 0;
          };
          return [...parsed].sort((a, b) => score(b) - score(a));
        }
      }
    } catch {}
    return [];
  });

  // Helper to aggregate all configured providers' models into a unified list
  const buildAggregatedModels = useCallback(() => {
    try {
      const savedSettings = JSON.parse(localStorage.getItem('taligent_system_settings') || '{}');
      const profiles = JSON.parse(localStorage.getItem('taligent_provider_profiles') || '{}');
      const result = [];
      const seen = new Set();

      const addItem = (prov, modId) => {
        if (!modId) return;
        const pName = prov || 'LM Studio Local';
        const key = `${pName}::${modId}`;
        if (seen.has(key)) return;
        seen.add(key);
        const pProfile = profiles[pName] || {};
        result.push({
          id: modId,
          provider: pName,
          baseUrl: pProfile.baseUrl || (pName === savedSettings.provider ? savedSettings.baseUrl : '') || APP_CONFIG.PROVIDER_PRESETS?.[pName]?.baseUrl || 'http://127.0.0.1:1234/v1',
          apiKey: pProfile.apiKey ?? (pName === savedSettings.provider ? savedSettings.apiKey : '') ?? ''
        });
      };

      // 1. Ensure active provider's active model is included
      if (savedSettings.provider && savedSettings.modelName) {
        addItem(savedSettings.provider, savedSettings.modelName);
      }

      // 2. Gather models across all saved provider profiles
      for (const [provName, prof] of Object.entries(profiles)) {
        if (!prof || typeof prof !== 'object') continue;
        if (prof.modelName) {
          addItem(provName, prof.modelName);
        }
        if (Array.isArray(prof.fetchedModels)) {
          for (const m of prof.fetchedModels) {
            const mId = typeof m === 'object' ? m.id : m;
            addItem(provName, mId);
          }
        }
      }

      return result;
    } catch {
      return [];
    }
  }, []);

  // Active models, providers & favorites
  const [activeProvider, setActiveProvider] = useState(() => {
    try {
      const saved = JSON.parse(localStorage.getItem('taligent_system_settings') || '{}');
      if (saved.provider) return saved.provider;
    } catch {}
    return 'LM Studio Local';
  });
  const [modelsList, setModelsList] = useState(() => {
    try {
      const saved = JSON.parse(localStorage.getItem('taligent_system_settings') || '{}');
      const profiles = JSON.parse(localStorage.getItem('taligent_provider_profiles') || '{}');
      const result = [];
      const seen = new Set();
      const addItem = (prov, modId) => {
        if (!modId) return;
        const pName = prov || 'LM Studio Local';
        const key = `${pName}::${modId}`;
        if (seen.has(key)) return;
        seen.add(key);
        const pProfile = profiles[pName] || {};
        result.push({
          id: modId,
          provider: pName,
          baseUrl: pProfile.baseUrl || APP_CONFIG.PROVIDER_PRESETS?.[pName]?.baseUrl || 'http://127.0.0.1:1234/v1',
          apiKey: pProfile.apiKey ?? ''
        });
      };
      if (saved.provider && saved.modelName) addItem(saved.provider, saved.modelName);
      for (const [provName, prof] of Object.entries(profiles)) {
        if (!prof || typeof prof !== 'object') continue;
        if (prof.modelName) addItem(provName, prof.modelName);
        if (Array.isArray(prof.fetchedModels)) {
          prof.fetchedModels.forEach(m => addItem(provName, typeof m === 'object' ? m.id : m));
        }
      }
      return result;
    } catch {}
    return [];
  });
  const [favoriteModels, setFavoriteModels] = useState(() => {
    try {
      const saved = JSON.parse(localStorage.getItem('taligent_favorite_models') || '[]');
      if (Array.isArray(saved)) return saved;
    } catch {}
    return [];
  });
  const [activeModel, setActiveModel] = useState(() => {
    try {
      const saved = JSON.parse(localStorage.getItem('taligent_system_settings') || '{}');
      if (saved.modelName) return saved.modelName;
    } catch {}
    return 'qwen3.5-27b-claude-4.6-opus-reasoning-distilled';
  });

  // Tools configuration
  const [toolsConfig, setToolsConfig] = useState({});

  // Integrations configuration (ComfyUI & MCP)
  const [integrationsConfig, setIntegrationsConfig] = useState({
    comfyui: { enabled: true, base_url: 'http://127.0.0.1:8188', timeout_sec: 300, output_dir: 'data/comfyui_outputs' },
    mcp: { enabled: false, servers: [] }
  });
  const [comfyResolvedOutputDir, setComfyResolvedOutputDir] = useState('');
  const [comfyTestResult, setComfyTestResult] = useState(null);

  // Calibration, WhatsApp & Open-Core Pro feature status
  const [calibrationData, setCalibrationData] = useState(null);
  const [whatsappStatus, setWhatsappStatus] = useState(null);
  const [proStatus, setProStatus] = useState({
    loaded: false,
    edition: 'core',
    is_pro: false,
    extension_installed: false,
    features: {
      voice_cloning_xtts: false,
      elevenlabs_tts: false,
      pro_brain_packs: false,
      pro_themes: false,
      pro_custom_characters: false
    },
    available_brain_packs: [],
    custom_characters: [],
    brain_stats: null
  });
  const [brainPackResult, setBrainPackResult] = useState(null);
  const [customCharacterResult, setCustomCharacterResult] = useState(null);

  // Refs for WebSocket and reconnection timer
  const socketRef = useRef(null);
  const reconnectTimerRef = useRef(null);
  const lastCompletionSoundRef = useRef(0);
  const dirPickerResolveRef = useRef(null);
  const connTestResolveRef = useRef(null);
  const msgSeqRef = useRef(0);
  const isGoalInFlightRef = useRef(false);
  const cancelGuardUntilRef = useRef(0);
  const activeThoughtRef = useRef('');
  useEffect(() => {
    activeThoughtRef.current = typeof activeThought === 'string' ? activeThought : (activeThought?.content || '');
  }, [activeThought]);

  const makeMsgId = useCallback(() => {
    msgSeqRef.current += 1;
    return `msg-${Date.now()}-${msgSeqRef.current}`;
  }, []);

  // Unified Audio Feedback Player (WAV files + Web Audio API Fallback)
  const playUiSound = useCallback((kind = 'completion') => {
    try {
      const playSynthFallback = (soundKind) => {
        try {
          const AudioCtx = window.AudioContext || window.webkitAudioContext;
          if (!AudioCtx) return;
          const ctx = new AudioCtx();
          const osc = ctx.createOscillator();
          const gain = ctx.createGain();
          osc.type = soundKind === 'error' ? 'triangle' : 'sine';
          if (soundKind === 'error') {
            osc.frequency.setValueAtTime(320, ctx.currentTime);
            osc.frequency.setValueAtTime(220, ctx.currentTime + 0.12);
          } else if (soundKind === 'permission') {
            osc.frequency.setValueAtTime(523.25, ctx.currentTime);
            osc.frequency.setValueAtTime(659.25, ctx.currentTime + 0.09);
          } else {
            osc.frequency.setValueAtTime(587.33, ctx.currentTime);
            osc.frequency.setValueAtTime(880.00, ctx.currentTime + 0.09);
          }
          gain.gain.setValueAtTime(0.32, ctx.currentTime);
          gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.38);
          osc.connect(gain);
          gain.connect(ctx.destination);
          osc.start();
          osc.stop(ctx.currentTime + 0.38);
        } catch {}
      };

      const saved = localStorage.getItem('taligent_active_assistant');
      const cfg = saved ? JSON.parse(saved) : null;
      if (cfg?.mute_all_sounds) return;

      let soundKey = 'chime';
      if (kind === 'completion') soundKey = cfg?.completion_sound || 'chime';
      else if (kind === 'permission') soundKey = cfg?.permission_sound || 'knock_ding';
      else if (kind === 'error') soundKey = cfg?.error_sound || 'warning_chord';

      if (soundKey === 'mute') return;

      const soundMap = {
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

      const audioFile = soundMap[soundKey] || '/sounds/completion_chime.wav';
      const audio = new Audio(audioFile);
      audio.volume = 0.8;
      audio.play().catch(() => playSynthFallback(kind));
    } catch (e) {
      console.warn('UI sound playback warning:', e);
    }
  }, []);

  // testProviderConnection: query backend (or direct fetch fallback) to test connection & fetch models
  const testProviderConnection = useCallback(async ({ provider, baseUrl, apiKey }) => {
    const cleanUrl = (baseUrl || 'http://127.0.0.1:1234/v1').replace(/\/+$/, '');
    const isGemini = cleanUrl.toLowerCase().includes('generativelanguage.googleapis.com') || (provider || '').toLowerCase().includes('gemini');

    const tryDirectFetch = async () => {
      const candidateRequests = [];
      if (isGemini && apiKey) {
        // Native Gemini REST API supports ?key= without CORS preflight issues and filters chat models
        candidateRequests.push({
          url: `https://generativelanguage.googleapis.com/v1beta/models?key=${encodeURIComponent(apiKey)}`,
          headers: {}
        });
      }
      const headers = { 'Content-Type': 'application/json' };
      if (apiKey) headers['Authorization'] = `Bearer ${apiKey}`;
      candidateRequests.push({
        url: `${cleanUrl}/models`,
        headers
      });

      let lastErr = '';
      for (const reqCfg of candidateRequests) {
        try {
          const res = await fetch(reqCfg.url, { headers: reqCfg.headers });
          if (!res.ok) {
            let errText = '';
            try { errText = (await res.text()).slice(0, 160); } catch {}
            lastErr = `HTTP ${res.status} ${errText}`.trim();
            continue;
          }
          const data = await res.json();
          const raw = data.data || data.models || [];
          const names = raw
            .filter(m => {
              if (typeof m === 'object' && Array.isArray(m.supportedGenerationMethods)) {
                return m.supportedGenerationMethods.includes('generateContent');
              }
              return true;
            })
            .map(m => (typeof m === 'string' ? m : (m.id || m.name || '')).replace(/^models\//, ''))
            .filter(Boolean);
          return { ok: true, message: trSocket('connectionSuccessModels', { count: names.length }), models: names };
        } catch (err) {
          lastErr = err.message || 'Network error';
        }
      }
      return { ok: false, message: trSocket('connectionFailedReason', { error: lastErr }), models: [] };
    };

    if (socketRef.current && socketRef.current.readyState === WebSocket.OPEN) {
      const wsResult = await new Promise((resolve) => {
        connTestResolveRef.current = resolve;
        socketRef.current.send(JSON.stringify({
          type: 'test_provider_connection',
          provider: provider || 'LM Studio Local',
          base_url: cleanUrl,
          api_key: apiKey || ''
        }));
        setTimeout(() => {
          if (connTestResolveRef.current === resolve) {
            connTestResolveRef.current = null;
            resolve(null);
          }
        }, 4000);
      });
      if (wsResult) {
        return wsResult;
      }
    }

    // Fallback direct fetch if WebSocket did not reply within 4s
    return await tryDirectFetch();
  }, []);

  // Refresh models from the currently configured provider and merge into multi-provider catalog
  const refreshModels = useCallback(async () => {
    try {
      const saved = JSON.parse(localStorage.getItem('taligent_system_settings') || '{}');
      const provider = saved.provider || 'LM Studio Local';
      const baseUrl = saved.baseUrl || APP_CONFIG.PROVIDER_PRESETS?.[provider]?.baseUrl || 'http://127.0.0.1:1234/v1';
      const apiKey = saved.apiKey || '';
      const savedModel = saved.modelName || '';

      const res = await testProviderConnection({ provider, baseUrl, apiKey });
      if (res && res.ok && Array.isArray(res.models) && res.models.length > 0) {
        const chosenModel = (savedModel && res.models.includes(savedModel))
          ? savedModel
          : res.models[0];
        try {
          const profiles = JSON.parse(localStorage.getItem('taligent_provider_profiles') || '{}');
          profiles[provider] = {
            ...(profiles[provider] || {}),
            baseUrl,
            apiKey,
            modelName: chosenModel,
            fetchedModels: res.models
          };
          localStorage.setItem('taligent_provider_profiles', JSON.stringify(profiles));
        } catch {}

        setModelsList(buildAggregatedModels());
        setActiveModel(chosenModel);
        if (socketRef.current && socketRef.current.readyState === WebSocket.OPEN) {
          socketRef.current.send(JSON.stringify({
            type: 'set_provider_config',
            provider,
            base_url: baseUrl,
            api_key: apiKey,
            model: chosenModel
          }));
        }
      } else {
        setModelsList(buildAggregatedModels());
      }
    } catch {
      setModelsList(buildAggregatedModels());
    }
  }, [testProviderConnection, buildAggregatedModels]);

  // Connect function
  const connect = useCallback(() => {
    if (socketRef.current?.readyState === WebSocket.OPEN) {
      return;
    }

    try {
      socketRef.current = new WebSocket(url);
      
      socketRef.current.onopen = () => {
        setIsConnected(true);
        if (!isGoalInFlightRef.current) {
          setAgentStatus('idle');
        }
        setError(null);
        if (reconnectTimerRef.current) {
          clearTimeout(reconnectTimerRef.current);
          reconnectTimerRef.current = null;
        }
        // Sync active UI language immediately on WebSocket connect
        socketRef.current.send(JSON.stringify({ type: 'set_language', language: getActiveSocketLang() }));
        // Fetch sessions, tools, integrations, and Open-Core / Pro status on connect
        socketRef.current.send(JSON.stringify({ type: 'get_sessions' }));
        socketRef.current.send(JSON.stringify({ type: 'get_tools_config' }));
        socketRef.current.send(JSON.stringify({ type: 'get_integrations_config' }));
        socketRef.current.send(JSON.stringify({ type: 'get_pro_status' }));
        if (activeWorkspaceRef.current) {
          socketRef.current.send(JSON.stringify({ type: 'set_workspace', workspace: activeWorkspaceRef.current }));
        }
        socketRef.current.send(JSON.stringify({
          type: 'capabilities',
          capabilities: capabilitiesRef.current
        }));
        socketRef.current.send(JSON.stringify({
          type: 'security_scope',
          scopes: {
            ...securityScopesRef.current,
            extra_roots: extraRootsRef.current,
            auto_compact_context: Boolean(contextSettingsRef.current.autoCompaction),
            compaction_threshold: Number(contextSettingsRef.current.compactionThreshold || 75),
          }
        }));
        socketRef.current.send(JSON.stringify({
          type: 'set_context_settings',
          auto_compact_context: Boolean(contextSettingsRef.current.autoCompaction),
          compaction_threshold: Number(contextSettingsRef.current.compactionThreshold || 75),
        }));
        socketRef.current.send(JSON.stringify({ type: 'auto_reviewer', enabled: autoReviewerRef.current }));
        try {
          const savedSettings = JSON.parse(localStorage.getItem('taligent_system_settings') || '{}');
          if (savedSettings.provider || savedSettings.baseUrl || savedSettings.modelName) {
            socketRef.current.send(JSON.stringify({
              type: 'set_provider_config',
              provider: savedSettings.provider || 'LM Studio Local',
              base_url: savedSettings.baseUrl || 'http://127.0.0.1:1234/v1',
              api_key: savedSettings.apiKey || '',
              model: savedSettings.modelName || ''
            }));
          }
        } catch {}
      };

      socketRef.current.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data);
          const msgType = data.type;

          // Stream real-time backend agent events directly into DevTools console
          if (msgType === 'thought' || msgType === 'assistant_response' || msgType === 'response') {
            console.log(`[TaliGent LLM Stream] (${msgType}):`, data.text || data.content || data.delta || data);
          } else if (msgType === 'tool_call' || msgType === 'tool_result') {
            console.info(`[TaliGent Engine Action] (${msgType}):`, data);
          } else {
            console.debug(`[TaliGent Bus Event] (${msgType}):`, data);
          }
          
          switch (msgType) {
            case 'state_change':
            case 'state': {
              const nextSt = (data.state || data.status || 'idle').toLowerCase();
              if (Date.now() < cancelGuardUntilRef.current && (nextSt === 'thinking' || nextSt === 'executing')) {
                break;
              }
              if (nextSt === 'idle' && data.force) {
                isGoalInFlightRef.current = false;
                activeThoughtRef.current = '';
                setActiveThought('');
                setAgentStatus('idle');
                setMessages(prev => settleExecutingActions(prev, 'Stopped'));
              } else if (nextSt === 'idle' && isGoalInFlightRef.current) {
                // Keep mascot active (thinking) while a goal turn is still in flight between steps
                setAgentStatus('thinking');
              } else {
                if (nextSt === 'thinking' || nextSt === 'executing') {
                  isGoalInFlightRef.current = true;
                }
                setAgentStatus(nextSt);
              }
              break;
            }
            case 'thought_reset':
              setActiveThought('');
              break;
            case 'thought':
              if (Date.now() < cancelGuardUntilRef.current) break;
              isGoalInFlightRef.current = true;
              setAgentStatus(prev => (prev === 'idle' ? 'thinking' : prev));
              if (data.delta !== undefined) {
                setActiveThought(prev => (prev || '') + data.delta);
              } else if (data.live && (data.text || data.content)) {
                // Live in-progress streaming thought for the current step (do not duplicate into history)
                setActiveThought(data.text || data.content);
              } else if (data.text || data.content) {
                const thoughtText = data.text || data.content;
                const ts = new Date().toISOString();
                // Keep finalized step thought in msg.thoughts (collapsed in feed) and clear activeThought for next step
                setActiveThought('');
                setThoughts(prev => [...prev, {
                  content: thoughtText,
                  timestamp: ts
                }]);
                setMessages(prev => {
                  const activeMsgs = prev.filter(m => !m.scheduled);
                  const scheduledMsgs = prev.filter(m => m.scheduled);
                  const lastMsg = activeMsgs[activeMsgs.length - 1];
                  if (lastMsg && lastMsg.role === 'assistant') {
                    const prevThoughts = Array.isArray(lastMsg.thoughts) ? lastMsg.thoughts : [];
                    return [
                      ...activeMsgs.slice(0, -1),
                      { ...lastMsg, thoughts: [...prevThoughts, { text: thoughtText, timestamp: ts }] },
                      ...scheduledMsgs
                    ];
                  }
                  return [
                    ...activeMsgs,
                    {
                      id: makeMsgId(),
                      role: 'assistant',
                      content: '',
                      thoughts: [{ text: thoughtText, timestamp: ts }],
                      actions: [],
                      timestamp: ts
                    },
                    ...scheduledMsgs
                  ];
                });
              }
              break;
            case 'tool_call':
              if (Date.now() < cancelGuardUntilRef.current) break;
              isGoalInFlightRef.current = true;
              setAgentStatus('executing');
              setMessages(prev => {
                const activeMsgs = settleExecutingActions(prev.filter(m => !m.scheduled), 'Completed');
                const scheduledMsgs = prev.filter(m => m.scheduled);
                const lastMsg = activeMsgs[activeMsgs.length - 1];
                const action = {
                  callId: data.call_id || null,
                  name: data.name,
                  args: data.args,
                  status: 'Executing...'
                };
                if (lastMsg && lastMsg.role === 'assistant') {
                  const currentActions = lastMsg.actions || [];
                  return [
                    ...activeMsgs.slice(0, -1),
                    { ...lastMsg, actions: [...currentActions, action] },
                    ...scheduledMsgs
                  ];
                } else {
                  return [
                    ...activeMsgs,
                    {
                      id: makeMsgId(),
                      role: 'assistant',
                      content: '',
                      actions: [action],
                      timestamp: new Date().toISOString()
                    },
                    ...scheduledMsgs
                  ];
                }
              });
              break;
            case 'tool_result':
              if (Date.now() < cancelGuardUntilRef.current) break;
              isGoalInFlightRef.current = true;
              setAgentStatus('thinking');
              setWatcherStatus(null);
              // Clear previous step's thought immediately so UI never shows stale progress during next step
              activeThoughtRef.current = '';
              setActiveThought('');
              setMessages(prev => {
                const activeMsgs = prev.filter(m => !m.scheduled);
                const scheduledMsgs = prev.filter(m => m.scheduled);
                let matchMsgIdx = -1;
                let matchActIdx = -1;

                if (data.call_id) {
                  for (let i = activeMsgs.length - 1; i >= 0 && matchMsgIdx === -1; i--) {
                    const acts = activeMsgs[i]?.actions;
                    if (!Array.isArray(acts)) continue;
                    for (let j = acts.length - 1; j >= 0; j--) {
                      if (acts[j]?.callId === data.call_id) {
                        matchMsgIdx = i;
                        matchActIdx = j;
                        break;
                      }
                    }
                  }
                }

                if (matchMsgIdx === -1) {
                  for (let i = activeMsgs.length - 1; i >= 0 && matchMsgIdx === -1; i--) {
                    const acts = activeMsgs[i]?.actions;
                    if (!Array.isArray(acts)) continue;
                    for (let j = acts.length - 1; j >= 0; j--) {
                      if (acts[j]?.status === 'Executing...') {
                        matchMsgIdx = i;
                        matchActIdx = j;
                        break;
                      }
                    }
                  }
                }

                if (matchMsgIdx !== -1 && matchActIdx !== -1) {
                  const targetMsg = activeMsgs[matchMsgIdx];
                  const updatedActions = [...targetMsg.actions];
                  updatedActions[matchActIdx] = {
                    ...updatedActions[matchActIdx],
                    status: data.ok ? 'Completed' : 'Failed',
                    output: data.output || data.error || ''
                  };
                  return [
                    ...activeMsgs.slice(0, matchMsgIdx),
                    { ...targetMsg, actions: updatedActions },
                    ...activeMsgs.slice(matchMsgIdx + 1),
                    ...scheduledMsgs
                  ];
                }
                return prev;
              });
              break;
            case 'permission_request':
              setPendingPermission({
                capability: data.capability || data.cap || 'unknown',
                reason: data.reason || trSocket('securityPermissionDefaultReason')
              });
              playUiSound('permission');
              break;
            case 'calibration_result':
              setCalibrationData(data);
              break;
            case 'directory_selected':
              if (dirPickerResolveRef.current) {
                const resolve = dirPickerResolveRef.current;
                dirPickerResolveRef.current = null;
                resolve(data.path || null);
              }
              break;
            case 'sessions_list':
              if (Array.isArray(data.sessions)) {
                setSavedSessions(prev => {
                  // Merge local sessions that haven't been flushed yet with backend sessions
                  const backendIds = new Set(data.sessions.map(s => s.id));
                  const unsyncedLocal = prev.filter(s => s && s.id && !backendIds.has(s.id) && Array.isArray(s.messages) && s.messages.length > 0);
                  const merged = sortSessionsDesc([...unsyncedLocal, ...data.sessions]);
                  try {
                    localStorage.setItem('taligent_saved_sessions', JSON.stringify(merged));
                  } catch {}
                  return merged;
                });
              }
              break;
            case 'tools_config':
              if (data.config) {
                setToolsConfig(data.config);
              }
              break;
            case 'integrations_config':
            case 'integrations_config_saved':
              if (data.config) {
                setIntegrationsConfig(data.config);
              }
              if (data.comfyui_output_dir_resolved) {
                setComfyResolvedOutputDir(data.comfyui_output_dir_resolved);
              }
              break;
            case 'comfyui_connection_result':
              setComfyTestResult({
                ok: Boolean(data.ok),
                message: data.message || '',
                ts: Date.now()
              });
              break;
            case 'model_updated':
              if (data.model) {
                setActiveModel(data.model);
              }
              if (data.context_window) applyContextWindow(data.context_window);
              break;
            case 'provider_config_updated':
              if (data.provider) {
                setActiveProvider(data.provider);
              }
              if (data.model) {
                setActiveModel(data.model);
              }
              if (data.context_window) applyContextWindow(data.context_window);
              break;
            case 'pro_status':
              setProStatus(prev => ({
                ...prev,
                loaded: true,
                edition: data.edition || 'core',
                is_pro: Boolean(data.is_pro),
                extension_installed: Boolean(data.extension_installed),
                features: data.features || prev.features,
                available_brain_packs: Array.isArray(data.available_brain_packs) ? data.available_brain_packs : [],
                custom_characters: Array.isArray(data.custom_characters) ? data.custom_characters : prev.custom_characters,
                brain_stats: data.brain_stats || prev.brain_stats
              }));
              break;
            case 'custom_character_result':
              setCustomCharacterResult({
                ok: Boolean(data.ok),
                action: data.action || 'import',
                character: data.character || null,
                error: data.error || null,
                ts: Date.now()
              });
              if (Array.isArray(data.custom_characters)) {
                setProStatus(prev => ({ ...prev, custom_characters: data.custom_characters }));
              }
              break;
            case 'pro_brain_pack_result':
              setBrainPackResult({
                ok: Boolean(data.ok),
                packId: data.pack_id || null,
                error: data.error || null,
                imported: data.imported || null,
                ts: Date.now()
              });
              if (data.brain_stats) {
                setProStatus(prev => ({ ...prev, brain_stats: data.brain_stats }));
              }
              break;
            case 'whatsapp_status':
              if (data.pro_features) {
                setProStatus(prev => ({
                  ...prev,
                  loaded: true,
                  edition: data.pro_features.edition || prev.edition,
                  is_pro: Boolean(data.pro_features.is_pro),
                  extension_installed: Boolean(data.pro_features.extension_installed),
                  features: data.pro_features.features || prev.features,
                  available_brain_packs: data.pro_features.available_brain_packs || prev.available_brain_packs,
                  custom_characters: Array.isArray(data.pro_features.custom_characters)
                    ? data.pro_features.custom_characters
                    : prev.custom_characters
                }));
              }
              setWhatsappStatus({
                ...(data.status || {}),
                config: data.config || null,
                available_voice_samples: data.available_voice_samples || [],
                edge_voices: data.edge_voices || [],
                eleven_voices: data.eleven_voices || [],
                pro_features: data.pro_features || null,
                eleven_verified: data.eleven_verified,
                eleven_voices_count: data.eleven_voices_count,
                preview_audio: data.preview_audio || null,
                preview_voice_id: data.preview_voice_id || null,
                request: data.request || null,
                requestOk: data.ok !== false,
                requestError: data.request_error || (data.ok === false ? data.error : null),
                receivedAt: Date.now()
              });
              break;
            case 'provider_connection_result':
              if (Array.isArray(data.models) && data.models.length > 0) {
                try {
                  const prov = data.provider || 'LM Studio Local';
                  const profiles = JSON.parse(localStorage.getItem('taligent_provider_profiles') || '{}');
                  profiles[prov] = {
                    ...(profiles[prov] || {}),
                    baseUrl: data.base_url || profiles[prov]?.baseUrl || '',
                    fetchedModels: data.models
                  };
                  localStorage.setItem('taligent_provider_profiles', JSON.stringify(profiles));
                } catch {}
                setModelsList(buildAggregatedModels());
              }
              if (connTestResolveRef.current) {
                const resolve = connTestResolveRef.current;
                connTestResolveRef.current = null;
                resolve({
                  ok: Boolean(data.ok),
                  message: data.message || '',
                  models: Array.isArray(data.models) ? data.models : []
                });
              }
              break;
            case 'security_updated':
              if (data.scopes) {
                setSecurityScopes(prev => ({ ...prev, ...data.scopes }));
              }
              break;
            case 'auto_reviewer_updated':
              setAutoReviewerEnabled(Boolean(data.enabled));
              break;
            case 'workspace_updated':
              setActiveWorkspace(data.workspace);
              break;
            case 'session_title_updated':
              if (data.title) {
                setAutoSessionTitle(String(data.title).trim());
              }
              break;
            case 'ui_command':
              setUiCommand({ ...data, _ts: Date.now() });
              break;
            case 'watcher_status':
              if (data.active) {
                isGoalInFlightRef.current = true;
                setAgentStatus('executing');
                setWatcherStatus({
                  active: true,
                  mode: data.mode || 'comfyui',
                  statusText: data.status_text || '',
                  progressPct: data.progress_pct ?? null,
                  stepInfo: data.step_info || '',
                  elapsedSec: data.elapsed_sec || 0,
                });
                if (data.status_text) {
                  activeThoughtRef.current = data.status_text;
                  setActiveThought(data.status_text);
                  if (window.electronAPI?.syncAgentStatus) {
                    window.electronAPI.syncAgentStatus({ status: 'executing', thought: data.status_text });
                  }
                }
              } else {
                setWatcherStatus(null);
              }
              break;
            case 'comfy_progress':
              isGoalInFlightRef.current = true;
              setAgentStatus('executing');
              if (data.status_text) {
                activeThoughtRef.current = data.status_text;
                setActiveThought(data.status_text);
                if (window.electronAPI?.syncAgentStatus) {
                  window.electronAPI.syncAgentStatus({ status: 'executing', thought: data.status_text });
                }
              }
              break;
            case 'window_glow':
              if (window.electronAPI?.syncAgentGlow) {
                window.electronAPI.syncAgentGlow(data);
              }
              break;
            case 'assistant_response':
            case 'response': {
              const isTurnDone = Boolean(data.done || data.is_completion !== undefined || (msgType === 'assistant_response' && data.delta === undefined));
              const hasChunk = data.text !== undefined || data.content !== undefined;
              const chunk = hasChunk ? (data.text !== undefined ? data.text : data.content) : '';
              const pendingThought = (activeThoughtRef.current || '').trim();
              if (isTurnDone && pendingThought) {
                activeThoughtRef.current = '';
                setActiveThought('');
              }

              setMessages(prev => {
                const activeMsgs = prev.filter(m => !m.scheduled);
                const scheduledMsgs = prev.filter(m => m.scheduled);
                let nextActive = activeMsgs;

                if (hasChunk) {
                  const lastMessage = activeMsgs[activeMsgs.length - 1];
                  if (lastMessage && lastMessage.role === 'assistant') {
                    const prevThoughts = Array.isArray(lastMessage.thoughts) ? lastMessage.thoughts : [];
                    const mergedThoughts = pendingThought
                      ? [...prevThoughts, { text: pendingThought, timestamp: new Date().toISOString() }]
                      : prevThoughts;
                    const prevContent = lastMessage.content || '';
                    const chunkStr = String(chunk || '');
                    let nextContent = prevContent + chunkStr;
                    if (data.delta === undefined) {
                      const prevTrim = prevContent.trim();
                      const chunkTrim = chunkStr.trim();
                      if (prevTrim && prevTrim === chunkTrim) {
                        nextContent = prevContent;
                      } else if (
                        chunkTrim.startsWith('⚠️ **تم إيقاف التكرار') &&
                        prevTrim.startsWith('اكتملت الخطوات المطلوبة')
                      ) {
                        nextContent = chunkStr;
                      } else if (prevTrim && chunkTrim) {
                        nextContent = `${prevContent}\n\n${chunkStr}`;
                      }
                    }
                    nextActive = [
                      ...activeMsgs.slice(0, -1),
                      { ...lastMessage, thoughts: mergedThoughts, content: nextContent }
                    ];
                  } else {
                    nextActive = [
                      ...activeMsgs,
                      {
                        id: makeMsgId(),
                        role: 'assistant',
                        content: chunk,
                        thoughts: pendingThought ? [{ text: pendingThought, timestamp: new Date().toISOString() }] : [],
                        timestamp: new Date().toISOString()
                      }
                    ];
                  }
                }

                if (isTurnDone) {
                  nextActive = settleExecutingActions(nextActive, 'Completed');
                }

                // If turn finished and there are scheduled messages in the queue, promote the first scheduled message!
                if (isTurnDone && scheduledMsgs.length > 0) {
                  const [firstScheduled, ...restScheduled] = scheduledMsgs;
                  isGoalInFlightRef.current = true;
                  setAgentStatus('thinking');
                  return [
                    ...nextActive,
                    { ...firstScheduled, scheduled: false },
                    ...restScheduled
                  ];
                }

                if (isTurnDone) {
                  isGoalInFlightRef.current = false;
                  setAgentStatus('idle');
                }

                return [...nextActive, ...scheduledMsgs];
              });

              if (isTurnDone) {
                setWatcherStatus(null);
                if (window.electronAPI?.syncAgentGlow) {
                  window.electronAPI.syncAgentGlow({ active: false });
                }
                const now = Date.now();
                if (now - lastCompletionSoundRef.current > 2000) {
                  lastCompletionSoundRef.current = now;
                  playUiSound('completion');
                }
              }
              break;
            }
            case 'context_stats':
              setContextStats({
                currentTokens: data.current_tokens || 0,
                limitTokens: data.limit_tokens || data.window_limit || contextLimitRef.current || 128000
              });
              break;
            case 'compact_status': {
              if (compactTimerRef.current) {
                clearTimeout(compactTimerRef.current);
                compactTimerRef.current = null;
              }
              const isAct = Boolean(data.active);
              setCompactState({ active: isAct, message: data.message || '' });
              if (data.stats) {
                setContextStats({
                  currentTokens: data.stats.current_tokens || 0,
                  limitTokens: data.stats.limit_tokens || data.stats.window_limit || contextLimitRef.current || 128000
                });
              }
              if (!isAct) {
                if (data.compacted) {
                  const len = (messagesRef.current || []).length;
                  compactedAtMsgCountRef.current = Math.max(0, len - 2);
                }
                if (!data.engine_busy) {
                  isGoalInFlightRef.current = false;
                  activeThoughtRef.current = '';
                  setActiveThought('');
                  setAgentStatus('idle');
                  setMessages(prev => settleExecutingActions(prev, 'Stopped'));
                  if (window.electronAPI?.syncAgentGlow) {
                    window.electronAPI.syncAgentGlow({ active: false });
                  }
                }
                if (data.message) {
                  compactTimerRef.current = setTimeout(() => {
                    setCompactState(prev => (prev.active ? prev : { active: false, message: '' }));
                  }, 12000);
                }
              }
              break;
            }
            case 'goal_started': {
              isGoalInFlightRef.current = true;
              setAgentStatus(prev => (prev === 'executing' ? 'executing' : 'thinking'));
              const startedGoal = String(data.goal || '').trim();
              setMessages(prev => {
                const scheduledMsgs = prev.filter(m => m.scheduled);
                if (scheduledMsgs.length === 0) return prev;
                const activeMsgs = prev.filter(m => !m.scheduled);
                const lastActive = activeMsgs[activeMsgs.length - 1];
                if (lastActive && lastActive.role === 'user' && String(lastActive.content || '').trim() === startedGoal) {
                  return prev;
                }
                let pickIdx = scheduledMsgs.findIndex(
                  m => m.role === 'user' && startedGoal && String(m.content || '').trim() === startedGoal
                );
                if (pickIdx < 0) pickIdx = 0;
                const picked = { ...scheduledMsgs[pickIdx], scheduled: false };
                const remaining = scheduledMsgs.filter((_, idx) => idx !== pickIdx);
                return [...activeMsgs, picked, ...remaining];
              });
              break;
            }
            case 'calibration_result':
              if (window.electronAPI?.showSpotlight) {
                window.electronAPI.showSpotlight();
              }
              setCalibrationData(data);
              // Handled by onCalibrationFinished in App.jsx to avoid duplicates
              break;
            case 'error':
              isGoalInFlightRef.current = false;
              if (window.electronAPI?.syncAgentGlow) {
                window.electronAPI.syncAgentGlow({ active: false });
              }
              setMessages(prev => settleExecutingActions(prev, 'Failed'));
              setError(data.message || data.content || 'An error occurred');
              setAgentStatus('error');
              playUiSound('error');
              break;
            default:
              break;
          }
        } catch (e) {
          console.error('Failed to parse WebSocket message:', e);
        }
      };

      socketRef.current.onclose = () => {
        setIsConnected(false);
        if (!reconnectTimerRef.current) {
          reconnectTimerRef.current = setTimeout(() => {
            reconnectTimerRef.current = null;
            connect();
          }, 3000);
        }
      };

      socketRef.current.onerror = () => {
        setError('Connection error');
      };
    } catch {
      if (!reconnectTimerRef.current) {
        reconnectTimerRef.current = setTimeout(() => {
          reconnectTimerRef.current = null;
          connect();
        }, 3000);
      }
    }
  }, [url]);

  // Initial connection and cleanup
  useEffect(() => {
    connect();
    refreshModels();
    
    return () => {
      if (compactTimerRef.current) {
        clearTimeout(compactTimerRef.current);
      }
      if (reconnectTimerRef.current) {
        clearTimeout(reconnectTimerRef.current);
      }
      if (socketRef.current) {
        socketRef.current.close();
      }
    };
  }, [connect, refreshModels]);

  // sendPrompt handler (Automatically schedules if agent is currently thinking/executing)
  const sendPrompt = useCallback((text, sessionId = 'default', imagePayload = null) => {
    if (!text || !text.trim()) return;
    cancelGuardUntilRef.current = 0;
    const cleanText = text.trim();
    const isBusyNow = isGoalInFlightRef.current || agentStatus === 'thinking' || agentStatus === 'executing';

    // Send conversational context post-compaction so backend never overwrites compacted summary
    const recentContext = (messagesRef.current || [])
      .slice(compactedAtMsgCountRef.current || 0)
      .filter(m => !m.scheduled && typeof m.content === 'string' && m.content.trim())
      .slice(-80)
      .map(m => ({ role: m.role === 'user' ? 'user' : 'assistant', content: m.content.trim() }));

    if (socketRef.current && socketRef.current.readyState === WebSocket.OPEN) {
      let configuredMaxSteps = 20;
      try {
        const savedSys = JSON.parse(localStorage.getItem('taligent_system_settings') || '{}');
        if (savedSys && Number(savedSys.maxSteps) >= 5) {
          configuredMaxSteps = Number(savedSys.maxSteps);
        }
      } catch {
        // fallback default
      }
      socketRef.current.send(JSON.stringify({
        type: 'goal',
        content: cleanText,
        context: recentContext,
        session_id: sessionId,
        image: imagePayload || null,
        max_steps: configuredMaxSteps,
        extra_roots: extraRootsRef.current,
        auto_compact_context: Boolean(contextSettingsRef.current.autoCompaction),
        compaction_threshold: Number(contextSettingsRef.current.compactionThreshold || 75)
      }));
    }

    const msgId = makeMsgId();
    setMessages(prev => [...prev, {
      id: msgId,
      role: 'user',
      content: cleanText,
      scheduled: isBusyNow,
      timestamp: new Date().toISOString()
    }]);

    setContextStats(prev => ({
      ...prev,
      currentTokens: prev.currentTokens + Math.round(cleanText.length / 3) + 200
    }));

    if (!isBusyNow) {
      isGoalInFlightRef.current = true;
      setAgentStatus('thinking');
      setActiveThought('');
    }
  }, [makeMsgId, agentStatus]);

  // steerGoal
  const steerGoal = useCallback((directive) => {
    if (!directive || !directive.trim()) return;
    const cleanDirective = directive.trim();

    if (socketRef.current && socketRef.current.readyState === WebSocket.OPEN) {
      socketRef.current.send(JSON.stringify({
        type: 'steer',
        content: cleanDirective
      }));
    }

    setMessages(prev => {
      const activeMsgs = prev.filter(m => !m.scheduled);
      const scheduledMsgs = prev.filter(m => m.scheduled);
      return [
        ...activeMsgs,
        {
          id: makeMsgId(),
          role: 'user',
          content: cleanDirective,
          isSteer: true,
          timestamp: new Date().toISOString()
        },
        ...scheduledMsgs
      ];
    });
  }, [makeMsgId]);

  // 1. Send a scheduled message immediately as a real-time steering directive (إرسال فوري / توجيه)
  const sendScheduledImmediately = useCallback((targetMsg) => {
    if (!targetMsg) return;
    const rawText = (typeof targetMsg === 'string' ? targetMsg : (targetMsg.content || '')).trim();
    if (!rawText) return;

    if (socketRef.current && socketRef.current.readyState === WebSocket.OPEN) {
      socketRef.current.send(JSON.stringify({
        type: 'steer_queued_goal',
        content: rawText
      }));
    }

    setMessages(prev => {
      const targetId = typeof targetMsg === 'object' ? targetMsg.id : null;
      const filtered = prev.filter(m => (targetId ? m.id !== targetId : !(m.scheduled && m.content === rawText)));
      const activeMsgs = filtered.filter(m => !m.scheduled);
      const scheduledMsgs = filtered.filter(m => m.scheduled);
      return [
        ...activeMsgs,
        {
          id: targetId || makeMsgId(),
          role: 'user',
          content: rawText,
          scheduled: false,
          isSteer: true,
          timestamp: new Date().toISOString()
        },
        ...scheduledMsgs
      ];
    });
  }, [makeMsgId]);

  // 2. Edit a scheduled message (pull back to input bar & remove from queue) (تعديل)
  const editScheduledGoal = useCallback((targetMsg) => {
    if (!targetMsg) return;
    const rawText = (typeof targetMsg === 'string' ? targetMsg : (targetMsg.content || '')).trim();
    const targetId = typeof targetMsg === 'object' ? targetMsg.id : null;

    if (socketRef.current && socketRef.current.readyState === WebSocket.OPEN) {
      socketRef.current.send(JSON.stringify({
        type: 'remove_queued_goal',
        content: rawText
      }));
    }

    setMessages(prev => prev.filter(m => (targetId ? m.id !== targetId : !(m.scheduled && m.content === rawText))));

    try {
      window.dispatchEvent(new CustomEvent('taligent:populate-input', { detail: { text: rawText } }));
    } catch {}
  }, []);

  // 3. Cancel / Delete a scheduled message from the queue (إلغاء)
  const cancelScheduledGoal = useCallback((targetMsg) => {
    if (!targetMsg) return;
    const rawText = (typeof targetMsg === 'string' ? targetMsg : (targetMsg.content || '')).trim();
    const targetId = typeof targetMsg === 'object' ? targetMsg.id : null;

    if (socketRef.current && socketRef.current.readyState === WebSocket.OPEN) {
      socketRef.current.send(JSON.stringify({
        type: 'remove_queued_goal',
        content: rawText
      }));
    }

    setMessages(prev => prev.filter(m => (targetId ? m.id !== targetId : !(m.scheduled && m.content === rawText))));
  }, []);

  // toggleFavoriteModel: star/unstar a model (keyed by "provider::modelId" or "modelId")
  const toggleFavoriteModel = useCallback((modelKey) => {
    if (!modelKey) return;
    setFavoriteModels(prev => {
      const next = prev.includes(modelKey)
        ? prev.filter(k => k !== modelKey)
        : [modelKey, ...prev];
      try {
        localStorage.setItem('taligent_favorite_models', JSON.stringify(next));
      } catch {}
      return next;
    });
  }, []);

  // setModel: notify backend and update active model & provider (supports multi-provider switching!)
  const switchModel = useCallback((modelOrItem, explicitProvider = null) => {
    if (!modelOrItem) return;
    const isObj = typeof modelOrItem === 'object';
    const newModel = isObj ? modelOrItem.id : modelOrItem;
    const targetProvider = isObj ? (modelOrItem.provider || explicitProvider || activeProvider) : (explicitProvider || activeProvider);

    setActiveModel(newModel);
    if (targetProvider) {
      setActiveProvider(targetProvider);
    }

    let targetBaseUrl = isObj ? modelOrItem.baseUrl : '';
    let targetApiKey = isObj ? modelOrItem.apiKey : '';

    try {
      const profiles = JSON.parse(localStorage.getItem('taligent_provider_profiles') || '{}');
      const saved = JSON.parse(localStorage.getItem('taligent_system_settings') || '{}');
      const prof = profiles[targetProvider] || {};

      if (!targetBaseUrl) {
        targetBaseUrl = prof.baseUrl || (saved.provider === targetProvider ? saved.baseUrl : '') || APP_CONFIG.PROVIDER_PRESETS?.[targetProvider]?.baseUrl || 'http://127.0.0.1:1234/v1';
      }
      if (targetApiKey === undefined || targetApiKey === '') {
        targetApiKey = prof.apiKey ?? (saved.provider === targetProvider ? saved.apiKey : '') ?? '';
      }

      saved.provider = targetProvider;
      saved.baseUrl = targetBaseUrl;
      saved.apiKey = targetApiKey;
      saved.modelName = newModel;
      localStorage.setItem('taligent_system_settings', JSON.stringify(saved));

      profiles[targetProvider] = {
        ...prof,
        baseUrl: targetBaseUrl,
        apiKey: targetApiKey,
        modelName: newModel
      };
      localStorage.setItem('taligent_provider_profiles', JSON.stringify(profiles));
    } catch {}

    if (socketRef.current && socketRef.current.readyState === WebSocket.OPEN) {
      socketRef.current.send(JSON.stringify({
        type: 'set_provider_config',
        provider: targetProvider,
        base_url: targetBaseUrl || 'http://127.0.0.1:1234/v1',
        api_key: targetApiKey || '',
        model: newModel
      }));
    }
  }, [activeProvider]);

  // Keep backend ui_language synchronized immediately when user switches language
  useEffect(() => {
    const handleLangSync = (e) => {
      const nextLang = String(e?.detail || getActiveSocketLang() || 'en').trim().toLowerCase().slice(0, 2);
      if (socketRef.current && socketRef.current.readyState === WebSocket.OPEN) {
        socketRef.current.send(JSON.stringify({ type: 'set_language', language: nextLang }));
      }
    };
    window.addEventListener('taligent:language-changed', handleLangSync);
    return () => window.removeEventListener('taligent:language-changed', handleLangSync);
  }, []);

  // updateProviderConfig: sync provider, baseUrl, apiKey, and modelName with backend & multi-provider modelsList
  const updateProviderConfig = useCallback((cfg) => {
    if (!cfg) return;
    const providerName = cfg.provider || 'LM Studio Local';
    const baseUrl = cfg.baseUrl || APP_CONFIG.PROVIDER_PRESETS?.[providerName]?.baseUrl || 'http://127.0.0.1:1234/v1';
    const apiKey = cfg.apiKey || '';
    const modelName = cfg.modelName || activeModel;

    setActiveProvider(providerName);
    if (modelName) {
      setActiveModel(modelName);
    }

    try {
      const profiles = JSON.parse(localStorage.getItem('taligent_provider_profiles') || '{}');
      profiles[providerName] = {
        ...(profiles[providerName] || {}),
        baseUrl,
        apiKey,
        modelName,
        fetchedModels: Array.isArray(cfg.fetchedModels) && cfg.fetchedModels.length > 0
          ? cfg.fetchedModels
          : (profiles[providerName]?.fetchedModels || (modelName ? [modelName] : []))
      };
      localStorage.setItem('taligent_provider_profiles', JSON.stringify(profiles));
    } catch {}

    setModelsList(buildAggregatedModels());

    if (socketRef.current && socketRef.current.readyState === WebSocket.OPEN) {
      socketRef.current.send(JSON.stringify({
        type: 'set_provider_config',
        provider: providerName,
        base_url: baseUrl,
        api_key: apiKey,
        model: modelName
      }));
    }
  }, [activeModel, buildAggregatedModels]);

  // resolvePermission
  const resolvePermission = useCallback((capability, allowed, value = null) => {
    setPendingPermission(null);
    if (allowed) {
      if (capability === 'read') {
        setSecurityScopes(prev => ({ ...prev, allow_read: true, allow_system_read: true, project_only: false }));
      } else if (capability === 'write') {
        setSecurityScopes(prev => ({ ...prev, allow_write: true }));
      } else if (capability === 'edit') {
        setSecurityScopes(prev => ({ ...prev, allow_edit: true }));
      } else if (capability === 'delete') {
        setSecurityScopes(prev => ({ ...prev, allow_delete: true }));
      }
    }
    if (socketRef.current && socketRef.current.readyState === WebSocket.OPEN) {
      socketRef.current.send(JSON.stringify({
        type: 'permission_response',
        capability,
        allowed: Boolean(allowed),
        ...(value !== null && value !== undefined ? { value } : {})
      }));
    }
  }, []);

  // Reasoning: send current model's effort + global toggle to backend
  const effortKey = `${activeProvider}::${activeModel}`;
  const currentEffort = modelEfforts[effortKey] || '';
  useEffect(() => {
    try { localStorage.setItem('taligent_reasoning_enabled', String(reasoningEnabled)); } catch {}
    try { localStorage.setItem('taligent_model_efforts', JSON.stringify(modelEfforts)); } catch {}
    if (socketRef.current && socketRef.current.readyState === WebSocket.OPEN) {
      socketRef.current.send(JSON.stringify({
        type: 'set_reasoning',
        enabled: reasoningEnabled,
        effort: reasoningEnabled ? currentEffort : ''
      }));
    }
  }, [reasoningEnabled, currentEffort, isConnected]);

  const setReasoningEnabled = useCallback((val) => {
    setReasoningEnabledState(prev => (typeof val === 'boolean' ? val : !prev));
  }, []);

  const setModelEffort = useCallback((provider, modelId, effort) => {
    setModelEfforts(prev => {
      const next = { ...prev };
      const k = `${provider}::${modelId}`;
      if (!effort || next[k] === effort) delete next[k];
      else next[k] = effort;
      return next;
    });
  }, []);

  // Attached sub-folders become part of the trusted workspace on the backend
  const setExtraRoots = useCallback((roots) => {
    extraRootsRef.current = Array.isArray(roots) ? roots : [];
    if (socketRef.current && socketRef.current.readyState === WebSocket.OPEN) {
      socketRef.current.send(JSON.stringify({
        type: 'security_scope',
        scopes: {
          ...securityScopesRef.current,
          extra_roots: extraRootsRef.current,
          auto_compact_context: Boolean(contextSettingsRef.current.autoCompaction),
          compaction_threshold: Number(contextSettingsRef.current.compactionThreshold || 75),
        }
      }));
    }
  }, []);

  const updateContextSettings = useCallback((cfg = {}) => {
    const next = {
      autoCompaction: cfg.autoCompaction !== undefined ? Boolean(cfg.autoCompaction) : Boolean(contextSettingsRef.current.autoCompaction),
      compactionThreshold: Number(cfg.compactionThreshold || contextSettingsRef.current.compactionThreshold || 75),
    };
    contextSettingsRef.current = next;
    if (socketRef.current && socketRef.current.readyState === WebSocket.OPEN) {
      socketRef.current.send(JSON.stringify({
        type: 'set_context_settings',
        auto_compact_context: next.autoCompaction,
        compaction_threshold: next.compactionThreshold,
      }));
    }
  }, []);

  // updateSecurityScope
  const updateSecurityScope = useCallback((newScopes) => {
    setSecurityScopes(prev => {
      const merged = { ...prev, ...newScopes };
      if (newScopes.project_only === true) {
        merged.allow_system_read = false;
      } else if (newScopes.allow_system_read === true) {
        merged.project_only = false;
      }
      try {
        localStorage.setItem('taligent_security_scopes', JSON.stringify(merged));
      } catch {}
      if (socketRef.current && socketRef.current.readyState === WebSocket.OPEN) {
        socketRef.current.send(JSON.stringify({
          type: 'security_scope',
          scopes: {
            ...merged,
            extra_roots: extraRootsRef.current,
            auto_compact_context: Boolean(contextSettingsRef.current.autoCompaction),
            compaction_threshold: Number(contextSettingsRef.current.compactionThreshold || 75),
          }
        }));
      }
      return merged;
    });
  }, []);

  // toggleAutoReviewer
  const toggleAutoReviewer = useCallback(() => {
    setAutoReviewerEnabled(prev => {
      const next = !prev;
      if (socketRef.current && socketRef.current.readyState === WebSocket.OPEN) {
        socketRef.current.send(JSON.stringify({
          type: 'auto_reviewer',
          enabled: next
        }));
      }
      return next;
    });
  }, []);

  // setWorkspaceFolder
  const setWorkspaceFolder = useCallback((folderPath) => {
    setActiveWorkspace(folderPath);
    if (socketRef.current && socketRef.current.readyState === WebSocket.OPEN) {
      socketRef.current.send(JSON.stringify({
        type: 'set_workspace',
        workspace: folderPath
      }));
    }
  }, []);

  // saveToolsConfig
  const saveToolsConfig = useCallback((config) => {
    setToolsConfig(config);
    if (socketRef.current && socketRef.current.readyState === WebSocket.OPEN) {
      socketRef.current.send(JSON.stringify({
        type: 'save_tools_config',
        config
      }));
    }
  }, []);

  // saveSession: persist session to local state, localStorage, and backend data/sessions.json
  const saveSession = useCallback((sessionData) => {
    if (!sessionData || !sessionData.id) return;
    const stamped = { ...sessionData, updatedAt: sessionData.updatedAt || Date.now() };
    setSavedSessions(prev => {
      const idx = prev.findIndex(s => s.id === stamped.id);
      let next;
      if (idx !== -1) {
        next = [...prev];
        next[idx] = { ...next[idx], ...stamped };
      } else {
        next = [stamped, ...prev];
      }
      next = sortSessionsDesc(next);
      try {
        localStorage.setItem('taligent_saved_sessions', JSON.stringify(next));
      } catch {}
      return next;
    });

    if (socketRef.current && socketRef.current.readyState === WebSocket.OPEN) {
      socketRef.current.send(JSON.stringify({
        type: 'save_session',
        session: stamped
      }));
    }
  }, [sortSessionsDesc]);

  // selectNativeDirectory: uses Electron IPC if available, otherwise native backend dialog via WebSocket
  const selectNativeDirectory = useCallback(async (purpose = 'project') => {
    if (window.electronAPI?.selectDirectory) {
      return await window.electronAPI.selectDirectory();
    }
    if (socketRef.current && socketRef.current.readyState === WebSocket.OPEN) {
      return new Promise((resolve) => {
        dirPickerResolveRef.current = resolve;
        socketRef.current.send(JSON.stringify({
          type: 'select_directory',
          purpose
        }));
        setTimeout(() => {
          if (dirPickerResolveRef.current === resolve) {
            dirPickerResolveRef.current = null;
            resolve(null);
          }
        }, 60000);
      });
    }
    return null;
  }, []);

  // loadSession
  const loadSession = useCallback((session) => {
    if (!session) return;
    isGoalInFlightRef.current = false;
    compactedAtMsgCountRef.current = 0;
    if (compactTimerRef.current) {
      clearTimeout(compactTimerRef.current);
      compactTimerRef.current = null;
    }
    setCompactState({ active: false, message: '' });
    // Reset backend engine state so previous session context never bleeds into the newly selected session
    if (socketRef.current && socketRef.current.readyState === WebSocket.OPEN) {
      socketRef.current.send(JSON.stringify({ type: 'clear' }));
    }
    let loadedMsgs = [];
    if (Array.isArray(session.messages)) {
      loadedMsgs = session.messages.map((m, idx) => ({
        id: m.id || `${Date.now()}-${idx}`,
        role: m.role || 'user',
        content: m.text !== undefined ? m.text : (m.content || ''),
        thoughts: Array.isArray(m.thoughts) ? m.thoughts : [],
        actions: Array.isArray(m.actions)
          ? m.actions.map(a => (a?.status === 'Executing...' ? { ...a, status: 'Stopped' } : a))
          : [],
        timestamp: m.time || m.timestamp || new Date().toISOString()
      }));
      setMessages(loadedMsgs);
    } else {
      setMessages([]);
    }
    setThoughts([]);
    setActiveThought('');
    setWorkspaceFolder(session.workspace_root || null);

    // Accurately restore context tokens for loaded history turns
    if (loadedMsgs.length > 0) {
      const totalChars = loadedMsgs.reduce((acc, m) => acc + (m.content || '').length, 0);
      const estTokens = Math.max(120, Math.round(totalChars / 3.5));
      setContextStats(prev => ({
        ...prev,
        currentTokens: estTokens
      }));
    } else {
      setContextStats(prev => ({ ...prev, currentTokens: 0 }));
    }
  }, [setWorkspaceFolder]);

  // compactContext
  const compactContext = useCallback(() => {
    const recentContext = (messagesRef.current || [])
      .filter(m => !m.scheduled && typeof m.content === 'string' && m.content.trim())
      .slice(-20)
      .map(m => ({ role: m.role === 'user' ? 'user' : 'assistant', content: m.content.trim() }));
    if (compactTimerRef.current) {
      clearTimeout(compactTimerRef.current);
      compactTimerRef.current = null;
    }
    setCompactState({ active: true, message: trSocket('compactingProgressMsg') });
    if (socketRef.current && socketRef.current.readyState === WebSocket.OPEN) {
      socketRef.current.send(JSON.stringify({ type: 'compact', context: recentContext }));
    }
  }, []);

  // toggleCapability
  const toggleCapability = useCallback((capName) => {
    setCapabilities(prev => {
      const next = { ...prev, [capName]: !prev[capName] };
      if (socketRef.current && socketRef.current.readyState === WebSocket.OPEN) {
        socketRef.current.send(JSON.stringify({
          type: 'capabilities',
          capabilities: next
        }));
      }
      return next;
    });
  }, []);

  // cancelExecution handler (preserves interrupted live thought so user can inspect loops)
  const cancelExecution = useCallback(() => {
    cancelGuardUntilRef.current = Date.now() + 1500;
    isGoalInFlightRef.current = false;
    const interruptedThought = (activeThoughtRef.current || '').trim();
    if (interruptedThought) {
      activeThoughtRef.current = '';
      setActiveThought('');
      setMessages(prev => {
        const activeMsgs = prev.filter(m => !m.scheduled);
        const scheduledMsgs = prev.filter(m => m.scheduled);
        const lastMsg = activeMsgs[activeMsgs.length - 1];
        const ts = new Date().toISOString();
        const thEntry = { text: `[${trSocket('interruptedBeforeCompletion')}] ${interruptedThought}`, timestamp: ts };
        if (lastMsg && lastMsg.role === 'assistant') {
          const prevTh = Array.isArray(lastMsg.thoughts) ? lastMsg.thoughts : [];
          return [
            ...activeMsgs.slice(0, -1),
            { ...lastMsg, thoughts: [...prevTh, thEntry] },
            ...scheduledMsgs
          ];
        }
        return [
          ...activeMsgs,
          { id: makeMsgId(), role: 'assistant', content: '', thoughts: [thEntry], actions: [], timestamp: ts },
          ...scheduledMsgs
        ];
      });
    }
    if (socketRef.current && socketRef.current.readyState === WebSocket.OPEN) {
      socketRef.current.send(JSON.stringify({ type: 'stop' }));
    }
    setMessages(prev => settleExecutingActions(prev.filter(m => !m.scheduled), 'Stopped'));
    setWatcherStatus(null);
    setAgentStatus('idle');
  }, [makeMsgId]);

  // calibrateScreen: trigger display metrics calibration
  const calibrateScreen = useCallback(() => {
    if (socketRef.current && socketRef.current.readyState === WebSocket.OPEN) {
      socketRef.current.send(JSON.stringify({ type: 'calibrate_screen' }));
    }
  }, []);

  // deleteSession handler
  const deleteSession = useCallback((sessionId) => {
    if (!sessionId) return;
    if (socketRef.current && socketRef.current.readyState === WebSocket.OPEN) {
      socketRef.current.send(JSON.stringify({
        type: 'delete_session',
        id: sessionId
      }));
    }
    setSavedSessions(prev => {
      const updated = prev.filter(s => s.id !== sessionId);
      try {
        localStorage.setItem('taligent_saved_sessions', JSON.stringify(updated));
      } catch {}
      return updated;
    });
  }, []);

  // clearSession handler (Sends clear command to backend bus and wipes frontend states)
  // WhatsApp connector commands: get_status | connect | disconnect | logout | save_config
  const sendWhatsAppCommand = useCallback((action, payload = {}) => {
    if (socketRef.current && socketRef.current.readyState === WebSocket.OPEN) {
      socketRef.current.send(JSON.stringify({ type: `whatsapp_${action}`, ...payload }));
      return true;
    }
    return false;
  }, []);

  // clearSession handler (Sends clear command to backend bus and wipes frontend states)
  const clearSession = useCallback(() => {
    isGoalInFlightRef.current = false;
    compactedAtMsgCountRef.current = 0;
    if (compactTimerRef.current) {
      clearTimeout(compactTimerRef.current);
      compactTimerRef.current = null;
    }
    setCompactState({ active: false, message: '' });
    if (socketRef.current && socketRef.current.readyState === WebSocket.OPEN) {
      socketRef.current.send(JSON.stringify({ type: 'clear' }));
    }
    setAutoSessionTitle('');
    setMessages([]);
    setThoughts([]);
    setActiveThought('');
    setError(null);
    setWatcherStatus(null);
    setAgentStatus('idle');
    setContextStats(prev => ({ currentTokens: 0, limitTokens: contextLimitRef.current || prev.limitTokens || 128000 }));
  }, []);

  // shutdownSystem handler (cleanly shuts down backend services)
  const shutdownSystem = useCallback(() => {
    if (socketRef.current && socketRef.current.readyState === WebSocket.OPEN) {
      try {
        socketRef.current.send(JSON.stringify({ type: 'shutdown_system' }));
      } catch (err) {
        console.warn('Failed to send shutdown_system signal:', err);
      }
    }
  }, []);

  return {
    isConnected,
    uiCommand,
    agentStatus,
    thoughts,
    messages,
    setMessages,
    activeThought,
    error,
    contextStats,
    capabilities,
    toggleCapability,
    securityScopes,
    updateSecurityScope,
    reasoningEnabled,
    setReasoningEnabled,
    modelEfforts,
    setModelEffort,
    setExtraRoots,
    updateContextSettings,
    autoReviewerEnabled,
    toggleAutoReviewer,
    activeWorkspace,
    setWorkspaceFolder,
    pendingPermission,
    watcherStatus,
    compactState,
    resolvePermission,
    savedSessions,
    saveSession,
    loadSession,
    deleteSession,
    autoSessionTitle,
    setAutoSessionTitle,
    selectNativeDirectory,
    toolsConfig,
    saveToolsConfig,
    integrationsConfig,
    comfyResolvedOutputDir,
    comfyTestResult,
    saveIntegrationsConfig: (cfg) => {
      setIntegrationsConfig(cfg);
      if (socketRef.current && socketRef.current.readyState === WebSocket.OPEN) {
        socketRef.current.send(JSON.stringify({ type: 'save_integrations_config', config: cfg }));
      }
    },
    testComfyUIConnection: (baseUrl) => {
      setComfyTestResult(null);
      if (socketRef.current && socketRef.current.readyState === WebSocket.OPEN) {
        socketRef.current.send(JSON.stringify({ type: 'test_comfyui_connection', base_url: baseUrl }));
      }
    },
    queuedGoals,
    setQueuedGoals,
    modelsList,
    favoriteModels,
    toggleFavoriteModel,
    activeModel,
    activeProvider,
    switchModel,
    updateProviderConfig,
    testProviderConnection,
    refreshModels,
    sendPrompt,
    steerGoal,
    sendScheduledImmediately,
    editScheduledGoal,
    cancelScheduledGoal,
    compactContext,
    cancelExecution,
    clearSession,
    shutdownSystem,
    calibrateScreen,
    calibrationData,
    whatsappStatus,
    sendWhatsAppCommand,
    proStatus,
    brainPackResult,
    customCharacterResult,
    installProBrainPack: (packId = 'taligent_pro_full') => {
      setBrainPackResult(null);
      if (socketRef.current && socketRef.current.readyState === WebSocket.OPEN) {
        socketRef.current.send(JSON.stringify({ type: 'install_pro_brain_pack', pack_id: packId }));
      }
    },
    importCustomCharacter: ({ name, filename, dataBase64 }) => {
      setCustomCharacterResult(null);
      if (socketRef.current && socketRef.current.readyState === WebSocket.OPEN) {
        socketRef.current.send(JSON.stringify({
          type: 'import_custom_character',
          name: name || '',
          filename: filename || 'character.png',
          data_base64: dataBase64 || ''
        }));
      }
    },
    deleteCustomCharacter: (charId) => {
      setCustomCharacterResult(null);
      if (socketRef.current && socketRef.current.readyState === WebSocket.OPEN) {
        socketRef.current.send(JSON.stringify({
          type: 'delete_custom_character',
          char_id: charId
        }));
      }
    },
    openPathInExplorer: (p) => {
      if (window.electronAPI?.openPathInExplorer) {
        window.electronAPI.openPathInExplorer(p);
      } else if (socketRef.current && socketRef.current.readyState === WebSocket.OPEN) {
        socketRef.current.send(JSON.stringify({ type: 'open_explorer', path: p }));
      }
    },
    openPathInVsCode: (p) => {
      if (window.electronAPI?.openPathInVsCode) {
        window.electronAPI.openPathInVsCode(p);
      } else if (socketRef.current && socketRef.current.readyState === WebSocket.OPEN) {
        socketRef.current.send(JSON.stringify({ type: 'open_vscode', path: p }));
      }
    },
    playUiSound
  };
}

export default useTaliGentSocket;
