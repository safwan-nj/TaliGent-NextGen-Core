/**
 * TaliGent NextGen — Centralized Application Constants & Default Configuration
 * Single Source of Truth for system variables, defaults, assistant profiles, and bounds.
 * Modifying values here establishes global project defaults across the entire app.
 */

export const APP_CONFIG = {
  WS_URL: 'ws://127.0.0.1:8765',
  DEFAULT_LANGUAGE: 'en',
  SUPPORTED_LANGUAGES: [
    { code: 'ar', label: 'العربية (Arabic)', dir: 'rtl' },
    { code: 'en', label: 'English (US)', dir: 'ltr' },
    { code: 'de', label: 'Deutsch (German)', dir: 'ltr' }
  ],

  // Theme & Appearance Defaults
  THEME: {
    DEFAULT_BRAND_COLOR: '#0369a1', // Safwan Aero Blue
    DEFAULT_GLASS_OPACITY: 50,       // 90%
    DEFAULT_THEME_ID: 'safi_aero_blue_dark',
    DEFAULT_CHAT_FONT_FAMILY: 'Segoe UI',
    DEFAULT_CHAT_FONT_SIZE: 13,
  },
  
  // Default Active Assistant Identity & Character Profile
  DEFAULT_ASSISTANT: {
    id: 'char_11_droplet',
    name: 'TaliGent',
    title: 'Water Droplet',
    avatar_file: 'char_00_droplet.png',
    soul_id: 'software_engineer',
    soul_name: 'Senior Software Engineer',
    theme_color: '#0369a1',
    droplet_size: 128,
    chat_font_size: 14,
    always_on_top: true,
    fun_effects: true,
    mute_all_sounds: false,
    completion_sound: 'chime',
    permission_sound: 'knock_ding',
    error_sound: 'warning_chord',
  },

  // Droplet Window Configuration & Bounds
  DROPLET: {
    MIN_SIZE: 80,
    MAX_SIZE: 220,
    DEFAULT_SIZE: 128,
    STEP_SIZE: 5,
    DEFAULT_AVATAR: '/characters/char_00_droplet.png'
  },
  
  // Spotlight Window Configuration
  SPOTLIGHT: {
    WIDTH: 800,
    HEIGHT: 600,
    DEFAULT_TOKEN_LIMIT: 128000
  },
  
  // Default System Settings
  DEFAULT_SETTINGS: {
    autoCompaction: true,
    compactionThreshold: 75,
    useSelectedModelForSummary: false,
    yoloMode: false,
    autoApproveFileEdit: false,
    manualConfirmSensitive: true
  },
  
  // Preset AI Providers Catalog (Used in SettingsModal & Model Switcher)
  PROVIDER_PRESETS: {
    'LM Studio Local': {
      label: 'LM Studio (Local)',
      baseUrl: 'http://127.0.0.1:1234/v1',
      defaultModel: 'qwen3.5-27b-claude-4.6-opus-reasoning-distilled',
      models: [
        'qwen3.5-27b-claude-4.6-opus-reasoning-distilled',
        'qwen2.5-coder-32b-instruct',
        'deepseek-r1-distill-qwen-14b',
        'gemma-3-27b-it'
      ]
    },
    'Ollama Local': {
      label: 'Ollama (Local)',
      baseUrl: 'http://127.0.0.1:11434/v1',
      defaultModel: 'qwen2.5-coder:32b',
      models: [
        'qwen2.5-coder:32b',
        'deepseek-r1:14b',
        'llama3.3:70b',
        'gemma3:27b'
      ]
    },
    'Google Gemini': {
      label: 'Google Gemini',
      baseUrl: 'https://generativelanguage.googleapis.com/v1beta/openai',
      defaultModel: 'gemini-2.5-pro',
      models: [
        'gemini-2.5-pro',
        'gemini-2.5-flash',
        'gemini-2.0-flash',
        'gemini-2.0-flash-thinking-exp'
      ]
    },
    'OpenAI': {
      label: 'OpenAI (ChatGPT)',
      baseUrl: 'https://api.openai.com/v1',
      defaultModel: 'gpt-4o',
      models: [
        'gpt-4o',
        'gpt-4o-mini',
        'gpt-4.1',
        'gpt-4.1-mini',
        'o3-mini',
        'o1'
      ]
    },
    'Anthropic (Claude)': {
      label: 'Anthropic (Claude)',
      baseUrl: 'https://api.anthropic.com/v1',
      defaultModel: 'claude-sonnet-4-20250514',
      models: [
        'claude-sonnet-4-20250514',
        'claude-3-7-sonnet-latest',
        'claude-3-5-sonnet-latest',
        'claude-3-5-haiku-latest'
      ]
    },
    'DeepSeek': {
      label: 'DeepSeek',
      baseUrl: 'https://api.deepseek.com/v1',
      defaultModel: 'deepseek-chat',
      models: [
        'deepseek-chat',
        'deepseek-reasoner'
      ]
    },
    'Alibaba Qwen': {
      label: 'Alibaba Qwen (DashScope)',
      baseUrl: 'https://dashscope-intl.aliyuncs.com/compatible-mode/v1',
      defaultModel: 'qwen-max',
      models: [
        'qwen-max',
        'qwen-plus',
        'qwen-turbo',
        'qwen2.5-coder-32b-instruct',
        'qwq-32b'
      ]
    },
    'OpenRouter': {
      label: 'OpenRouter (All-in-One)',
      baseUrl: 'https://openrouter.ai/api/v1',
      defaultModel: 'anthropic/claude-3.7-sonnet',
      models: [
        'anthropic/claude-3.7-sonnet',
        'google/gemini-2.5-pro-preview',
        'deepseek/deepseek-chat-v3-0324',
        'deepseek/deepseek-r1',
        'openai/gpt-4o',
        'qwen/qwen-2.5-coder-32b-instruct',
        'moonshotai/kimi-k3.1-pro'
      ]
    },
    'Groq': {
      label: 'Groq (Fast Cloud)',
      baseUrl: 'https://api.groq.com/openai/v1',
      defaultModel: 'llama-3.3-70b-versatile',
      models: [
        'llama-3.3-70b-versatile',
        'deepseek-r1-distill-llama-70b',
        'qwen-qwq-32b',
        'gemma2-9b-it'
      ]
    },
    'Mistral AI': {
      label: 'Mistral AI',
      baseUrl: 'https://api.mistral.ai/v1',
      defaultModel: 'mistral-large-latest',
      models: [
        'mistral-large-latest',
        'codestral-latest',
        'ministral-8b-latest'
      ]
    },
    'xAI (Grok)': {
      label: 'xAI (Grok)',
      baseUrl: 'https://api.x.ai/v1',
      defaultModel: 'grok-3',
      models: [
        'grok-3',
        'grok-3-mini',
        'grok-2-vision-1212'
      ]
    },
    'OpenCode Zen': {
      label: 'OpenCode Zen (OPENCODEZEN)',
      baseUrl: 'https://opencode.ai/zen/v1',
      defaultModel: 'claude-sonnet-4',
      models: [
        'claude-sonnet-4',
        'gpt-4.1',
        'gemini-2.5-pro',
        'gemini-2.5-flash'
      ]
    },
    'OmniRoute': {
      label: 'OmniRoute (AI Gateway)',
      baseUrl: 'http://localhost:20128/v1',
      defaultModel: 'auto',
      models: [
        'auto'
      ]
    },
    'Z.ai (GLM)': {
      label: 'Z.ai (Zhipu GLM)',
      baseUrl: 'https://api.z.ai/api/paas/v4',
      defaultModel: 'glm-4.5',
      models: [
        'glm-4.5',
        'glm-4.5-air',
        'glm-4-plus',
        'glm-4-air',
        'glm-4-flash',
        'glm-zero-preview'
      ]
    },
    'Z.ai (Coding Plan)': {
      label: 'Z.ai (GLM Coding Plan)',
      baseUrl: 'https://api.z.ai/api/coding/paas/v4',
      defaultModel: 'glm-4.5',
      models: [
        'glm-4.5',
        'glm-4.5-air',
        'glm-4-plus'
      ]
    },
    'Custom Provider': {
      label: 'Custom Provider',
      baseUrl: 'http://localhost:8000/v1',
      defaultModel: 'custom-model',
      models: []
    }
  },

  // Default AI Providers Configuration
  DEFAULT_PROVIDERS: {
    active_provider_id: 'lm_studio',
    auto_compact_context: true,
    providers: [
      {
        id: 'lm_studio',
        name: 'LM Studio Local',
        type: 'lm_studio',
        base_url: 'http://localhost:1234/v1',
        api_key: '',
        default_model: 'qwen3.5-27b-claude-4.6-opus-reasoning-distilled',
        is_active: true
      },
      {
        id: 'openai',
        name: 'OpenAI Official',
        type: 'openai',
        base_url: 'https://api.openai.com/v1',
        api_key: '',
        default_model: 'gpt-4o',
        is_active: false
      },
      {
        id: 'custom',
        name: 'Custom Provider (OpenAI Compatible)',
        type: 'custom',
        base_url: 'http://localhost:8000/v1',
        api_key: '',
        default_model: 'custom-model',
        is_active: false
      }
    ]
  }
};
