/**
 * TaliGent Voice Studio — Standalone Production Frontend Controller
 */

const PRESET_THEMES = [
  { id: 'safi_aero_blue', name: 'Safi Aero Blue', hex: '#0284c7', dark: '#0369a1', light: '#38bdf8' },
  { id: 'safi_cyber_purple', name: 'Safi Cyber Purple', hex: '#8b5cf6', dark: '#7c3aed', light: '#c4b5fd' },
  { id: 'safi_teal_aurora', name: 'Safi Teal Aurora', hex: '#0d9488', dark: '#0f766e', light: '#2dd4bf' },
  { id: 'safi_emerald', name: 'Safi Emerald', hex: '#059669', dark: '#047857', light: '#34d399' },
  { id: 'safi_ruby', name: 'Safi Ruby Glow', hex: '#e11d48', dark: '#be123c', light: '#fb7185' },
  { id: 'safi_golden_amber', name: 'Safi Golden Amber', hex: '#d97706', dark: '#b45309', light: '#fbbf24' },
  { id: 'safi_graphite', name: 'Safi Graphite', hex: '#64748b', dark: '#475569', light: '#cbd5e1' },
];

const I18N = {
  ar: {
    appTitle: 'TaliGent Voice Studio',
    appSubtitle: 'بيئة مستقلة لتوليد واستنساخ الصوت — Aero Glass Edition',
    edgeSub: 'أصوات عصبية سريعة ومجانية',
    elevenSub: 'جودة احترافية عالية الواقعية',
    cloneTitle: 'استنساخ الصوت (XTTS v2)',
    cloneSub: 'تقليد صوت محلي من عينة WAV',
    voiceSettings: 'اختيار الصوت وضبط المحرك',
    refreshVoices: 'تحديث القائمة',
    speedLabel: 'السرعة',
    pitchLabel: 'طبقة الصوت',
    edgeAutoMixedLabel: 'نطق تلقائي متعدد اللغات (تبديل ذكي بين العربية والإنكليزية والألمانية)',
    elevenKeyLabel: 'مفتاح ElevenLabs API',
    saveBtn: 'حفظ',
    savedKeyBadge: 'محفوظ:',
    noKeyBadge: 'غير مضبوط',
    modelLabel: 'النموذج',
    stabilityLabel: 'الثبات (Stability)',
    similarityLabel: 'التطابق (Similarity)',
    styleLabel: 'الأسلوب (Style)',
    cloneLangLabel: 'لغة النطق',
    cloneDeviceLabel: 'المعالج (GPU/CPU)',
    deviceAuto: 'تلقائي (كرت الشاشة ثم المعالج)',
    deviceCuda: 'كرت الشاشة (GPU / CUDA)',
    deviceCpu: 'المعالج (CPU)',
    tempLabel: 'الحرارة (Temperature)',
    uploadSampleBtn: 'رفع عينة صوتية (.wav)',
    previewSampleBtn: 'استماع للعينة المختارة',
    allLangs: 'كل اللغات',
    searchPlaceholder: 'ابحث عن صوت أو لهجة...',
    scriptTitle: 'النص المراد تحويله إلى صوت',
    scriptPlaceholder: 'اكتب النص هنا لتحويله إلى صوت احترافي...',
    presetEgy: 'مصري علمي',
    presetSyr: 'سوري علمي',
    presetMsa: 'فصحى وثائقية',
    presetEn: 'English Sample',
    presetDe: 'Deutsch Probe',
    generateBtn: 'توليد الصوت',
    generatingBtn: 'جاري التوليد...',
    downloadBtn: 'تحميل الملف',
    historyTitle: 'سجل المقاطع الصوتية',
    emptyHistory: 'لا توجد مقاطع مولدة بعد.',
    emptyVoices: 'لا توجد أصوات مطابقة للفلتر الحالي.',
    playBtn: 'تشغيل',
    reuseTextBtn: 'إعادة استخدام النص',
    deleteBtn: 'حذف',
    charsWords: (c, w) => `${c} حرف • ${w} كلمة`,
    readyTag: 'جاهز',
    missingKeyTag: 'بحاجة لمفتاح',
    unavailableTag: 'غير مثبت',
    proTag: 'PRO',
    proGateMsg: 'محرك ElevenLabs HD واستنساخ الصوت المحلي (XTTS v2) متاحان ضمن إضافات TaliGent Pro. يمكنك استخدام أصوات Edge TTS العصبية السريعة والمتعددة اللغات مجاناً بالكامل!',
  },
  en: {
    appTitle: 'TaliGent Voice Studio',
    appSubtitle: 'Standalone Text-to-Speech & Voice Cloning — Aero Glass Edition',
    edgeSub: 'Fast free neural voices',
    elevenSub: 'Studio-grade expressive speech',
    cloneTitle: 'Voice Cloning (XTTS v2)',
    cloneSub: 'Local voice cloning from WAV sample',
    voiceSettings: 'Voice Selection & Engine Controls',
    refreshVoices: 'Refresh Voices',
    speedLabel: 'Speed',
    pitchLabel: 'Pitch',
    edgeAutoMixedLabel: 'Auto multi-language voice switching (Arabic / English / German)',
    elevenKeyLabel: 'ElevenLabs API Key',
    saveBtn: 'Save',
    savedKeyBadge: 'Saved:',
    noKeyBadge: 'Not set',
    modelLabel: 'Model',
    stabilityLabel: 'Stability',
    similarityLabel: 'Similarity Boost',
    styleLabel: 'Style',
    cloneLangLabel: 'Speech Language',
    cloneDeviceLabel: 'Compute Device',
    deviceAuto: 'Auto (GPU then CPU)',
    deviceCuda: 'GPU (CUDA)',
    deviceCpu: 'CPU',
    tempLabel: 'Temperature',
    uploadSampleBtn: 'Upload Sample (.wav)',
    previewSampleBtn: 'Preview Sample',
    allLangs: 'All Languages',
    searchPlaceholder: 'Search voice or accent...',
    scriptTitle: 'Script to Synthesize',
    scriptPlaceholder: 'Enter your script here to synthesize audio...',
    presetEgy: 'Egyptian Sci',
    presetSyr: 'Syrian Sci',
    presetMsa: 'Arabic Doc',
    presetEn: 'English Sample',
    presetDe: 'Deutsch Probe',
    generateBtn: 'Generate Voice',
    generatingBtn: 'Synthesizing...',
    downloadBtn: 'Download',
    historyTitle: 'Generated Audio History',
    emptyHistory: 'No generated clips yet.',
    emptyVoices: 'No voices match the current filter.',
    playBtn: 'Play',
    reuseTextBtn: 'Load Text',
    deleteBtn: 'Delete',
    charsWords: (c, w) => `${c} chars • ${w} words`,
    readyTag: 'Ready',
    missingKeyTag: 'Key needed',
    unavailableTag: 'Unavailable',
    proTag: 'PRO',
    proGateMsg: 'ElevenLabs HD and Local XTTS v2 Voice Cloning are part of TaliGent Pro extensions. Fast multilingual Edge TTS neural voices are 100% free!',
  },
};

const PRESET_TEXTS = {
  ar_egy: 'تخيل لو قلت لك إن في كوكب كامل في الفضاء بيمطر أزاز حقيقي بسرعة أسرع من الصوت! تعال نفهم سوا سر الظاهرة الغريبة دي في دقيقة واحدة.',
  ar_syr: 'تخيل معي لو قلتلك إنو في كوكب بعيد بالفضاء عم يمطر قزاز حقيقي بسرعة أسرع من الصوت! تعال نفهم سوا شو قصة هالظاهرة العجيبة بدقيقة وحدة.',
  ar_msa: 'في أعماق المحيطات حيث ينعدم الضوء تماماً، تبتكر الكائنات البحرية لغتها الخاصة عبر التوهج الحيوي المذهل.',
  en: 'Welcome to TaliGent Voice Studio. Your standalone neural speech, ElevenLabs HD, and local voice cloning workstation is ready.',
  de: 'Willkommen im TaliGent Voice Studio. Ihre eigenständige Sprachsynthese-Umgebung ist jetzt einsatzbereit.',
};

const state = {
  lang: localStorage.getItem('vs_lang') || 'ar',
  themeId: localStorage.getItem('vs_theme') || 'safi_aero_blue',
  engine: 'edge',
  settings: {},
  voices: { edge: [], elevenlabs: [], clone: [] },
  selectedVoice: {
    edge: 'ar-JO-TaimNeural',
    elevenlabs: 'IES4nrmZdUBHByLBde0P',
    clone: 'default_arabic.wav',
  },
  history: [],
  health: {},
  timerHandle: null,
};

const $ = (id) => document.getElementById(id);

function hexToRgbTuple(hex) {
  const clean = hex.replace('#', '');
  const r = parseInt(clean.slice(0, 2), 16) || 2;
  const g = parseInt(clean.slice(2, 4), 16) || 132;
  const b = parseInt(clean.slice(4, 6), 16) || 199;
  return `${r} ${g} ${b}`;
}

function applyTheme(themeId) {
  const th = PRESET_THEMES.find((t) => t.id === themeId) || PRESET_THEMES[0];
  state.themeId = th.id;
  localStorage.setItem('vs_theme', th.id);
  const rgb = hexToRgbTuple(th.hex);
  const rgbSpaced = rgb.replace(/ /g, ', ');
  const root = document.documentElement;
  root.style.setProperty('--color-brand', th.hex);
  root.style.setProperty('--color-brand-rgb', rgb);
  root.style.setProperty('--color-brand-dark', th.dark);
  root.style.setProperty('--color-brand-light', th.light);
  root.style.setProperty('--color-brand-bg-dark', `rgba(${rgbSpaced}, 0.20)`);
  root.style.setProperty('--color-brand-border', `rgba(${rgbSpaced}, 0.42)`);
  root.style.setProperty('--color-brand-border-active', `rgba(${rgbSpaced}, 0.78)`);
  root.style.setProperty('--color-brand-glow', `rgba(${rgbSpaced}, 0.28)`);
  root.style.setProperty('--color-brand-glow-lg', `rgba(${rgbSpaced}, 0.50)`);
  renderThemeSwatches();
}

function renderThemeSwatches() {
  const box = $('themeSwatches');
  box.innerHTML = '';
  PRESET_THEMES.forEach((th) => {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = `swatch${th.id === state.themeId ? ' active' : ''}`;
    btn.style.backgroundColor = th.hex;
    btn.title = th.name;
    btn.addEventListener('click', () => applyTheme(th.id));
    box.appendChild(btn);
  });
}

function applyLanguage(lang) {
  state.lang = lang === 'en' ? 'en' : 'ar';
  localStorage.setItem('vs_lang', state.lang);
  document.documentElement.lang = state.lang;
  document.documentElement.dir = state.lang === 'ar' ? 'rtl' : 'ltr';
  $('langToggleBtn').textContent = state.lang === 'ar' ? 'EN' : 'AR';
  const dict = I18N[state.lang];
  document.querySelectorAll('[data-i18n]').forEach((el) => {
    const key = el.getAttribute('data-i18n');
    if (dict[key]) el.textContent = dict[key];
  });
  $('voiceSearchInput').placeholder = dict.searchPlaceholder;
  $('scriptInput').placeholder = dict.scriptPlaceholder;
  updateTextStats();
  renderStatusPills();
  renderElevenKeyStatus();
  renderVoiceList();
  renderHistory();
}

function showError(msg) {
  const box = $('errorBanner');
  if (!msg) {
    box.textContent = '';
    box.classList.remove('visible');
  } else {
    box.textContent = msg;
    box.classList.add('visible');
  }
}

async function apiJson(url, opts = {}) {
  const resp = await fetch(url, opts);
  const data = await resp.json().catch(() => ({ ok: false, error: `HTTP ${resp.status}` }));
  if (!resp.ok || data.ok === false) {
    throw new Error(data.error || `Request failed (${resp.status})`);
  }
  return data;
}

function updateTextStats() {
  const txt = $('scriptInput').value || '';
  const words = txt.trim() ? txt.trim().split(/\s+/).length : 0;
  $('textStats').textContent = I18N[state.lang].charsWords(txt.length, words);
}

function renderStatusPills() {
  const h = state.health || {};
  const feats = h.features || {};
  const hasElevenPro = feats.elevenlabs_tts !== false && h.is_pro !== false;
  const hasClonePro = feats.voice_cloning_xtts !== false && h.is_pro !== false;
  const dict = I18N[state.lang];
  const setPill = (id, label, ready, statusText) => {
    const el = $(id);
    el.className = `pill ${ready ? 'ready' : 'warn'}`;
    el.innerHTML = `<span class="pill-dot"></span><span>${label}: ${statusText}</span>`;
  };
  setPill('pillEdge', 'Edge TTS', Boolean(h.edge_available), h.edge_available ? dict.readyTag : dict.unavailableTag);
  setPill('pillEleven', 'ElevenLabs', Boolean(hasElevenPro && h.eleven_configured), !hasElevenPro ? dict.proTag : (h.eleven_configured ? dict.readyTag : dict.missingKeyTag));
  setPill('pillClone', 'XTTS Clone', Boolean(hasClonePro && h.clone_ready && h.clone_model_ready), !hasClonePro ? dict.proTag : ((h.clone_ready && h.clone_model_ready) ? dict.readyTag : dict.unavailableTag));
  const comp = h.compute || {};
  const gpuLabel = comp.cuda_available ? `GPU: ${comp.gpu_name || 'CUDA'}` : 'CPU';
  setPill('pillCompute', gpuLabel, Boolean(comp.cuda_available), comp.cuda_available ? 'CUDA' : 'Standard');

  const bEleven = $('proBadgeEleven');
  const bClone = $('proBadgeClone');
  if (bEleven) bEleven.classList.toggle('hidden', hasElevenPro);
  if (bClone) bClone.classList.toggle('hidden', hasClonePro);
  updateProGateBanner();
}

function updateProGateBanner() {
  const banner = $('proGateBanner');
  const txt = $('proGateText');
  const synthBtn = $('synthesizeBtn');
  if (!banner || !txt) return;
  const h = state.health || {};
  const feats = h.features || {};
  const locked =
    (state.engine === 'elevenlabs' && !(feats.elevenlabs_tts && h.is_pro)) ||
    (state.engine === 'clone' && !(feats.voice_cloning_xtts && h.is_pro));
  txt.textContent = I18N[state.lang].proGateMsg;
  banner.classList.toggle('hidden', !locked);
  if (synthBtn) synthBtn.disabled = locked;
}

function renderElevenKeyStatus() {
  const st = state.settings || {};
  const dict = I18N[state.lang];
  $('elevenKeyStatus').textContent = st.has_eleven_key
    ? `${dict.savedKeyBadge} ${st.eleven_api_key_masked}`
    : dict.noKeyBadge;
}

function switchEngine(engine) {
  state.engine = engine;
  document.querySelectorAll('.engine-tab').forEach((btn) => {
    btn.classList.toggle('active', btn.dataset.engine === engine);
  });
  $('controlsEdge').classList.toggle('hidden', engine !== 'edge');
  $('controlsEleven').classList.toggle('hidden', engine !== 'elevenlabs');
  $('controlsClone').classList.toggle('hidden', engine !== 'clone');
  $('refreshVoicesBtn').classList.toggle('hidden', false);
  $('voiceLangFilter').classList.toggle('hidden', engine === 'clone');
  updateProGateBanner();
  renderVoiceList();
}

function formatEdgeDisplayName(v) {
  const raw = String(v.name || v.id || '');
  let cleaned = raw
    .replace(/^Microsoft\s+/i, '')
    .replace(/\s+Online\s*\(Natural\)/i, '')
    .replace(/([a-z])Multilingual\b/g, '$1 Multilingual')
    .trim();
  if (!cleaned && v.id) {
    cleaned = String(v.id);
  }
  const dashIdx = cleaned.indexOf(' - ');
  if (dashIdx > 0) {
    const person = cleaned.slice(0, dashIdx).trim();
    const region = cleaned.slice(dashIdx + 3).trim();
    return region ? `${person} — ${region}` : person;
  }
  return cleaned;
}

function renderVoiceList() {
  const listEl = $('voiceList');
  const query = ($('voiceSearchInput').value || '').trim().toLowerCase();
  const langFilter = $('voiceLangFilter').value || 'all';
  const items = state.voices[state.engine] || [];
  const activeId = state.selectedVoice[state.engine];

  const filtered = items.filter((v) => {
    if (state.engine === 'edge' && langFilter !== 'all') {
      const loc = String(v.locale || '').toLowerCase();
      if (!loc.startsWith(langFilter)) return false;
    } else if (state.engine === 'elevenlabs' && langFilter !== 'all') {
      const hay = `${v.accent || ''} ${v.description || ''}`.toLowerCase();
      if (langFilter === 'ar' && !/(arab|egypt|saudi|syri|leban|moroc|gulf|jordan|modern standard)/.test(hay)) return false;
      if (langFilter === 'en' && !/(english|american|british|australian)/.test(hay)) return false;
      if (langFilter === 'de' && !/(german|deutsch)/.test(hay)) return false;
    }
    if (!query) return true;
    const blob = `${v.id || ''} ${v.name || ''} ${v.full_name || ''} ${v.locale || ''} ${v.accent || ''} ${v.gender || ''}`.toLowerCase();
    return blob.includes(query);
  });

  if (!filtered.length) {
    listEl.innerHTML = `<div style="grid-column:1/-1; text-align:center; padding:18px; color:var(--color-text-soft); font-size:0.8rem;">${I18N[state.lang].emptyVoices}</div>`;
    return;
  }

  listEl.innerHTML = '';
  filtered.forEach((v) => {
    const card = document.createElement('div');
    card.className = `voice-item${v.id === activeId ? ' selected' : ''}`;
    const mainName = state.engine === 'edge'
      ? formatEdgeDisplayName(v)
      : (v.full_name || v.name || v.id);

    const meta = document.createElement('div');
    meta.className = 'voice-meta';
    let subHtml = '';
    if (state.engine === 'edge') {
      const isMulti = /multilingual/i.test(`${v.id || ''} ${v.name || ''}`);
      subHtml = `<span class="voice-badge">${escapeHtml(v.locale || '')}</span>`;
      if (v.gender) subHtml += `<span>${escapeHtml(v.gender)}</span>`;
      if (isMulti) subHtml += `<span class="voice-badge multi">Multilingual</span>`;
    } else if (state.engine === 'elevenlabs') {
      subHtml = escapeHtml(`${v.accent || 'multilingual'} • ${v.gender || ''}`);
    } else {
      subHtml = escapeHtml(`${v.source || ''} • ${Math.max(1, Math.round((v.size_bytes || 0) / 1024))} KB`);
    }
    meta.innerHTML = `<span class="voice-name">${escapeHtml(mainName)}</span><span class="voice-sub">${subHtml}</span>`;
    card.appendChild(meta);

    const previewUrl = v.preview_url || v.url || (state.engine === 'edge' ? `/api/preview/edge?voice=${encodeURIComponent(v.id)}` : '');
    if (previewUrl) {
      const prevBtn = document.createElement('button');
      prevBtn.type = 'button';
      prevBtn.className = 'btn btn-icon';
      const isPlayingThis = activePreviewUrl === previewUrl && !$('samplePreviewAudio').paused;
      prevBtn.textContent = isPlayingThis ? '⏹' : '▶';
      if (isPlayingThis) activePreviewBtn = prevBtn;
      prevBtn.title = I18N[state.lang].playBtn;
      prevBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        playQuickPreview(previewUrl, prevBtn);
      });
      card.appendChild(prevBtn);
    }

    card.addEventListener('click', () => {
      state.selectedVoice[state.engine] = v.id;
      renderVoiceList();
      persistEngineSelection();
    });
    listEl.appendChild(card);
  });
}

let activePreviewBtn = null;
let activePreviewUrl = '';

function playQuickPreview(url, btn) {
  const audio = $('samplePreviewAudio');
  if (btn && activePreviewBtn === btn && !audio.paused) {
    audio.pause();
    audio.currentTime = 0;
    btn.textContent = '▶';
    activePreviewUrl = '';
    return;
  }
  if (activePreviewBtn && activePreviewBtn !== btn) {
    activePreviewBtn.textContent = '▶';
  }
  activePreviewBtn = btn || null;
  activePreviewUrl = url;
  if (btn) btn.textContent = '⏳';

  const resetBtn = () => {
    if (activePreviewBtn) activePreviewBtn.textContent = '▶';
  };

  audio.onplaying = () => {
    if (activePreviewBtn) activePreviewBtn.textContent = '⏹';
  };
  audio.onended = () => {
    resetBtn();
    activePreviewUrl = '';
  };
  audio.onpause = resetBtn;
  audio.onerror = () => {
    resetBtn();
    showError(state.lang === 'ar' ? 'تعذر تحميل معاينة الصوت.' : 'Failed to load voice preview.');
  };

  audio.src = url;
  audio.classList.remove('hidden');
  audio.play().catch((err) => {
    resetBtn();
    if (err && err.name !== 'AbortError') {
      showError(err.message || (state.lang === 'ar' ? 'تعذر تشغيل المعاينة.' : 'Failed to play preview.'));
    }
  });
}

function escapeHtml(s) {
  return String(s || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

async function persistEngineSelection() {
  try {
    const patch = {
      edge_voice_id: state.selectedVoice.edge,
      edge_rate: Number($('edgeRate').value),
      edge_pitch: Number($('edgePitch').value),
      edge_auto_mixed: $('edgeAutoMixed').checked,
      eleven_voice_id: state.selectedVoice.elevenlabs,
      eleven_model_id: $('elevenModel').value,
      eleven_stability: Number($('elevenStability').value),
      eleven_similarity_boost: Number($('elevenSimilarity').value),
      eleven_style: Number($('elevenStyle').value),
      eleven_speed: Number($('elevenSpeed').value),
      clone_sample: state.selectedVoice.clone,
      clone_lang: $('cloneLang').value,
      clone_device: $('cloneDevice').value,
      clone_temperature: Number($('cloneTemp').value),
      clone_speed: Number($('cloneSpeed').value),
    };
    const res = await apiJson('/api/settings', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(patch),
    });
    state.settings = res.settings;
  } catch {
    // non-fatal preference persist
  }
}

async function loadVoices(engine, refresh = false) {
  const data = await apiJson(`/api/voices?engine=${encodeURIComponent(engine)}${refresh ? '&refresh=1' : ''}`);
  state.voices[engine] = data.voices || [];
  if (state.voices[engine].length && !state.voices[engine].some((v) => v.id === state.selectedVoice[engine])) {
    state.selectedVoice[engine] = state.voices[engine][0].id;
  }
  if (engine === state.engine) renderVoiceList();
}

function showGeneratedClip(item) {
  $('playerCard').classList.remove('hidden');
  $('playerTitle').textContent = item.voice_label || item.voice_id;
  const kb = Math.max(1, Math.round((item.size_bytes || 0) / 1024));
  $('playerMeta').textContent = `${item.engine.toUpperCase()} • ${kb} KB • ${(item.duration_ms / 1000).toFixed(2)}s • ${item.created_at}`;
  $('mainAudio').src = item.audio_url;
  $('mainAudio').play().catch(() => {});
  $('downloadClipLink').href = `${item.audio_url}?download=1`;
  $('downloadClipLink').download = item.filename;
}

function renderHistory() {
  const listEl = $('historyList');
  const dict = I18N[state.lang];
  $('historyCount').textContent = String(state.history.length);

  if (!state.history.length) {
    listEl.innerHTML = `<div style="text-align:center; padding:26px 10px; color:var(--color-text-soft); font-size:0.8rem;">${dict.emptyHistory}</div>`;
    return;
  }

  listEl.innerHTML = '';
  state.history.forEach((item) => {
    const card = document.createElement('div');
    card.className = 'history-item';

    const kb = Math.max(1, Math.round((item.size_bytes || 0) / 1024));
    card.innerHTML = `
      <div class="history-top">
        <span class="eng-badge ${escapeHtml(item.engine)}">${escapeHtml(item.engine.toUpperCase())}</span>
        <span style="font-size:0.68rem; color:var(--color-text-soft);">${escapeHtml(item.created_at || '')}</span>
      </div>
      <p class="history-text">${escapeHtml(item.text_preview || item.text || '')}</p>
      <div class="history-meta">
        <span>${escapeHtml(item.voice_label || item.voice_id)}</span>
        <span>${kb} KB</span>
      </div>
    `;

    const actions = document.createElement('div');
    actions.className = 'history-actions';

    const playBtn = document.createElement('button');
    playBtn.type = 'button';
    playBtn.className = 'btn btn-icon';
    playBtn.textContent = `▶ ${dict.playBtn}`;
    playBtn.addEventListener('click', () => showGeneratedClip(item));

    const dlLink = document.createElement('a');
    dlLink.className = 'btn btn-icon';
    dlLink.href = `${item.audio_url}?download=1`;
    dlLink.download = item.filename;
    dlLink.textContent = dict.downloadBtn;

    const loadBtn = document.createElement('button');
    loadBtn.type = 'button';
    loadBtn.className = 'btn btn-icon';
    loadBtn.textContent = dict.reuseTextBtn;
    loadBtn.addEventListener('click', () => {
      $('scriptInput').value = item.text || '';
      updateTextStats();
    });

    const delBtn = document.createElement('button');
    delBtn.type = 'button';
    delBtn.className = 'btn btn-icon btn-danger';
    delBtn.textContent = dict.deleteBtn;
    delBtn.addEventListener('click', async () => {
      try {
        await apiJson(`/api/history/${encodeURIComponent(item.id)}`, { method: 'DELETE' });
        state.history = state.history.filter((x) => x.id !== item.id);
        renderHistory();
      } catch (err) {
        showError(err.message);
      }
    });

    actions.append(playBtn, dlLink, loadBtn, delBtn);
    card.appendChild(actions);
    listEl.appendChild(card);
  });
}

async function handleSynthesize() {
  const text = ($('scriptInput').value || '').trim();
  if (!text) {
    showError(state.lang === 'ar' ? 'يرجى كتابة النص أولاً قبل التوليد.' : 'Please enter text first.');
    return;
  }
  showError('');

  const btn = $('synthesizeBtn');
  const txtEl = $('synthBtnText');
  btn.disabled = true;
  const startedAt = performance.now();
  txtEl.textContent = `${I18N[state.lang].generatingBtn} 0.0s`;
  state.timerHandle = setInterval(() => {
    const sec = ((performance.now() - startedAt) / 1000).toFixed(1);
    txtEl.textContent = `${I18N[state.lang].generatingBtn} ${sec}s`;
  }, 150);

  const selectedObj = (state.voices[state.engine] || []).find((v) => v.id === state.selectedVoice[state.engine]);
  const payload = {
    text,
    engine: state.engine,
    voice: state.selectedVoice[state.engine],
    voice_label: selectedObj
      ? (state.engine === 'edge' ? formatEdgeDisplayName(selectedObj) : (selectedObj.full_name || selectedObj.name || selectedObj.id))
      : state.selectedVoice[state.engine],
  };

  if (state.engine === 'edge') {
    payload.rate = Number($('edgeRate').value);
    payload.pitch = Number($('edgePitch').value);
    payload.auto_mixed = $('edgeAutoMixed').checked;
  } else if (state.engine === 'elevenlabs') {
    const rawKey = ($('elevenKeyInput').value || '').trim();
    if (rawKey) payload.api_key = rawKey;
    payload.model_id = $('elevenModel').value;
    payload.stability = Number($('elevenStability').value);
    payload.similarity_boost = Number($('elevenSimilarity').value);
    payload.style = Number($('elevenStyle').value);
    payload.speed = Number($('elevenSpeed').value);
  } else if (state.engine === 'clone') {
    payload.lang = $('cloneLang').value;
    payload.device = $('cloneDevice').value;
    payload.temperature = Number($('cloneTemp').value);
    payload.speed = Number($('cloneSpeed').value);
  }

  try {
    await persistEngineSelection();
    const res = await apiJson('/api/synthesize', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    state.history.unshift(res.item);
    renderHistory();
    showGeneratedClip(res.item);
  } catch (err) {
    showError(err.message);
  } finally {
    if (state.timerHandle) {
      clearInterval(state.timerHandle);
      state.timerHandle = null;
    }
    btn.disabled = false;
    txtEl.textContent = I18N[state.lang].generateBtn;
  }
}

function wireEvents() {
  $('langToggleBtn').addEventListener('click', () => applyLanguage(state.lang === 'ar' ? 'en' : 'ar'));

  document.querySelectorAll('.engine-tab').forEach((tab) => {
    tab.addEventListener('click', () => switchEngine(tab.dataset.engine));
  });

  $('voiceSearchInput').addEventListener('input', renderVoiceList);
  $('voiceLangFilter').addEventListener('change', renderVoiceList);
  $('scriptInput').addEventListener('input', updateTextStats);

  document.querySelectorAll('.preset-chip').forEach((chip) => {
    chip.addEventListener('click', () => {
      $('scriptInput').value = PRESET_TEXTS[chip.dataset.preset] || '';
      updateTextStats();
    });
  });

  $('refreshVoicesBtn').addEventListener('click', async () => {
    showError('');
    try {
      await loadVoices(state.engine, true);
    } catch (err) {
      showError(err.message);
    }
  });

  const bindRange = (inputId, labelId, suffix = '', decimals = 0) => {
    $(inputId).addEventListener('input', () => {
      const v = Number($(inputId).value);
      $(labelId).textContent = `${decimals ? v.toFixed(decimals) : v}${suffix}`;
    });
    $(inputId).addEventListener('change', persistEngineSelection);
  };
  bindRange('edgeRate', 'edgeRateVal', '%');
  bindRange('edgePitch', 'edgePitchVal', 'Hz');
  bindRange('elevenStability', 'elevenStabVal', '', 2);
  bindRange('elevenSimilarity', 'elevenSimVal', '', 2);
  bindRange('elevenStyle', 'elevenStyleVal', '', 2);
  bindRange('elevenSpeed', 'elevenSpeedVal', '', 2);
  bindRange('cloneTemp', 'cloneTempVal', '', 2);
  bindRange('cloneSpeed', 'cloneSpeedVal', '', 2);
  $('elevenModel').addEventListener('change', persistEngineSelection);
  $('cloneLang').addEventListener('change', persistEngineSelection);
  $('cloneDevice').addEventListener('change', persistEngineSelection);
  $('edgeAutoMixed').addEventListener('change', persistEngineSelection);

  $('saveElevenKeyBtn').addEventListener('click', async () => {
    const keyVal = ($('elevenKeyInput').value || '').trim();
    if (!keyVal) return;
    showError('');
    try {
      const res = await apiJson('/api/settings', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ eleven_api_key: keyVal }),
      });
      state.settings = res.settings;
      $('elevenKeyInput').value = '';
      renderElevenKeyStatus();
      const healthRes = await apiJson('/api/health');
      state.health = healthRes;
      renderStatusPills();
    } catch (err) {
      showError(err.message);
    }
  });

  $('uploadSampleBtn').addEventListener('click', () => $('sampleFileInput').click());
  $('sampleFileInput').addEventListener('change', (ev) => {
    const file = ev.target.files?.[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = async () => {
      try {
        showError('');
        const res = await apiJson('/api/samples/upload', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ filename: file.name, content_base64: reader.result }),
        });
        await loadVoices('clone', false);
        state.selectedVoice.clone = res.sample.id;
        renderVoiceList();
        const healthRes = await apiJson('/api/health');
        state.health = healthRes;
        renderStatusPills();
      } catch (err) {
        showError(err.message);
      }
    };
    reader.readAsDataURL(file);
    ev.target.value = '';
  });

  $('previewSampleBtn').addEventListener('click', () => {
    const chosen = (state.voices.clone || []).find((v) => v.id === state.selectedVoice.clone);
    if (chosen?.url) playQuickPreview(chosen.url);
  });

  $('synthesizeBtn').addEventListener('click', handleSynthesize);
}

async function init() {
  applyTheme(state.themeId);
  wireEvents();
  try {
    const [healthRes, settingsRes, histRes] = await Promise.all([
      apiJson('/api/health'),
      apiJson('/api/settings'),
      apiJson('/api/history'),
    ]);
    state.health = healthRes;
    state.settings = settingsRes.settings || {};
    state.history = histRes.items || [];

    const st = state.settings;
    state.selectedVoice.edge = st.edge_voice_id || state.selectedVoice.edge;
    state.selectedVoice.elevenlabs = st.eleven_voice_id || state.selectedVoice.elevenlabs;
    state.selectedVoice.clone = st.clone_sample || state.selectedVoice.clone;

    $('edgeRate').value = st.edge_rate ?? 0;
    $('edgeRateVal').textContent = `${$('edgeRate').value}%`;
    $('edgePitch').value = st.edge_pitch ?? 0;
    $('edgePitchVal').textContent = `${$('edgePitch').value}Hz`;
    $('edgeAutoMixed').checked = st.edge_auto_mixed !== false;
    $('elevenModel').value = st.eleven_model_id || 'eleven_multilingual_v2';
    $('elevenStability').value = st.eleven_stability ?? 0.5;
    $('elevenStabVal').textContent = Number($('elevenStability').value).toFixed(2);
    $('elevenSimilarity').value = st.eleven_similarity_boost ?? 0.75;
    $('elevenSimVal').textContent = Number($('elevenSimilarity').value).toFixed(2);
    $('elevenStyle').value = st.eleven_style ?? 0.0;
    $('elevenStyleVal').textContent = Number($('elevenStyle').value).toFixed(2);
    $('elevenSpeed').value = st.eleven_speed ?? 1.0;
    $('elevenSpeedVal').textContent = Number($('elevenSpeed').value).toFixed(2);
    $('cloneLang').value = st.clone_lang || 'ar';
    $('cloneDevice').value = st.clone_device || 'auto';
    $('cloneTemp').value = st.clone_temperature ?? 0.3;
    $('cloneTempVal').textContent = Number($('cloneTemp').value).toFixed(2);
    $('cloneSpeed').value = st.clone_speed ?? 1.15;
    $('cloneSpeedVal').textContent = Number($('cloneSpeed').value).toFixed(2);

    await Promise.all([loadVoices('edge'), loadVoices('elevenlabs'), loadVoices('clone')]);
  } catch (err) {
    showError(err.message);
  }
  applyLanguage(state.lang);
}

init();
