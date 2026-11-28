import { APP_CONFIG } from '../constants/config.js';
import { createContext, useContext, useState, useEffect } from 'react'

const ThemeContext = createContext()

function hexToRgb(hex) {
  const cleanHex = hex.replace('#', '')
  const r = parseInt(cleanHex.slice(0, 2), 16) || 0
  const g = parseInt(cleanHex.slice(2, 4), 16) || 0
  const b = parseInt(cleanHex.slice(4, 6), 16) || 0
  return { r, g, b }
}

function rgbToHex(r, g, b) {
  return '#' + [r, g, b].map(c => Math.max(0, Math.min(255, Math.round(c))).toString(16).padStart(2, '0')).join('')
}

function lighten(hex, pct) {
  const { r, g, b } = hexToRgb(hex)
  return rgbToHex(r + (255 - r) * pct, g + (255 - g) * pct, b + (255 - b) * pct)
}

function darken(hex, pct) {
  const { r, g, b } = hexToRgb(hex)
  return rgbToHex(r * (1 - pct), g * (1 - pct), b * (1 - pct))
}

export const PRESET_THEMES = [
  {
    id: 'safi_aero_blue',
    name: 'Safi Aero Blue',
    nameAr: 'Safi كلاسيك (أزرق)',
    hex: '#0284c7',
    accent: '#0369a1'
  },
  {
    id: 'safi_aero_blue_dark',
    name: 'Safi Aero Blue Dark ',
    nameAr: 'Safi كلاسيك (أزرق) داكن',
    hex: '#374894',
    accent: '#1d2d76'
  },
  {
    id: 'safi_teal_aurora',
    name: 'Safi Teal Aurora',
    nameAr: 'Safi الشفق القطبي (تيل)',
    hex: '#0d9488',
    accent: '#0f766e'
  },
  {
    id: 'safi_emerald',
    name: 'Safi Emerald Forest',
    nameAr: 'Safi الغابة الزمردية (أخضر)',
    hex: '#059669',
    accent: '#047857'
  },
  {
    id: 'safi_cyber_purple',
    name: 'Safi Cyber Purple',
    nameAr: 'Safi سايبر فايوليت (بنفسجي)',
    hex: '#8b5cf6',
    accent: '#7c3aed'
  },
  {
    id: 'safi_ruby',
    name: 'Safi Ruby Glow',
    nameAr: 'Safi وهج الياقوت (أحمر)',
    hex: '#e11d48',
    accent: '#be123c'
  },
  {
    id: 'safi_maroon',
    name: 'Safi Maroon',
    nameAr: 'Safi مارون (أحمر داكن)',
    hex: '#8c0a22',
    accent: '#381417'
  },
  {
    id: 'safi_golden_amber',
    name: 'Safi Golden Amber',
    nameAr: 'Safi العنبر الذهبي (برتقالي)',
    hex: '#d97706',
    accent: '#b45309'
  },
  {
    id: 'safi_cream_sandstone',
    name: 'Safi Cream Sandstone',
    nameAr: 'Safi الحصى الفاتح (أصفر)',
    hex: '#dec092',
    accent: '#fff9cf'
  },
  {
    id: 'safi_graphite',
    name: 'Safi Graphite Obsidian',
    nameAr: 'Safi جرافيت أوبسيديان (رمادي)',
    hex: '#808588',
    accent: '#363636'
  },
]

export const PRESET_COLORS = PRESET_THEMES.map(t => ({ name: t.name, hex: t.hex, id: t.id }))

function applyAeroGlassTheme(hex, opacity = 90) {
  const root = document.documentElement
  const { r, g, b } = hexToRgb(hex)

  // Direct opacity factor from slider (0.20 to 1.0)
  const opNormalized = Math.max(0.20, Math.min(1.0, opacity / 100))

  // 1. Core Color Variables
  root.style.setProperty('--color-brand', hex)
  root.style.setProperty('--color-brand-rgb', `${r} ${g} ${b}`)
  root.style.setProperty('--color-brand-dark', darken(hex, 0.2))
  root.style.setProperty('--color-brand-darker', darken(hex, 0.4))
  root.style.setProperty('--color-brand-light', lighten(hex, 0.25))
  root.style.setProperty('--color-brand-bg-dark', `rgba(${r}, ${g}, ${b}, 0.18)`)
  root.style.setProperty('--color-brand-border', `rgba(${r}, ${g}, ${b}, 0.38)`)
  root.style.setProperty('--color-brand-border-active', `rgba(${r}, ${g}, ${b}, 0.70)`)
  root.style.setProperty('--color-brand-glow', `rgba(${r}, ${g}, ${b}, 0.25)`)
  root.style.setProperty('--color-brand-glow-lg', `rgba(${r}, ${g}, ${b}, 0.48)`)

  // 2. Dynamic Opacity Spectrum:
  // Uniform RGB scaling so every theme (Purple, Graphite Gray, Emerald, Ruby, Amber, Blue)
  // renders its true authentic color without any artificial blue tint!
  const glassAlpha = (0.18 + opNormalized * 0.80).toFixed(2)
  const glassDarkAlpha = (0.28 + opNormalized * 0.70).toFixed(2)

  const glassTint = `rgba(${Math.round(r * 0.42)}, ${Math.round(g * 0.42)}, ${Math.round(b * 0.42)}, ${glassAlpha})`
  const glassTintDark = `rgba(${Math.round(r * 0.25)}, ${Math.round(g * 0.25)}, ${Math.round(b * 0.25)}, ${glassDarkAlpha})`

  const lr = Math.round(r + (255 - r) * 0.45)
  const lg = Math.round(g + (255 - g) * 0.45)
  const lb = Math.round(b + (255 - b) * 0.45)

  root.style.setProperty('--win-glass-bg', glassTint)
  root.style.setProperty('--win-glass-bg-dark', glassTintDark)
  root.style.setProperty('--win-body-bg', glassTint)
  root.style.setProperty('--win-subbar-bg', glassTintDark)
  root.style.setProperty('--win-glass-border', `rgba(${lr}, ${lg}, ${lb}, ${(0.20 + opNormalized * 0.35).toFixed(2)})`)
  root.style.setProperty('--win-glass-border-active', `rgba(${Math.min(255, lr + 35)}, ${Math.min(255, lg + 35)}, ${Math.min(255, lb + 35)}, ${(0.40 + opNormalized * 0.40).toFixed(2)})`)
  root.style.setProperty('--win-accent', hex)
  root.style.setProperty('--win-icon-color', lighten(hex, 0.2))
  root.style.setProperty('--win-glass-blur', '20px')
}

export function applyGlobalUiFontSize(pxVal) {
  const num = Number(pxVal);
  if (isNaN(num)) return;
  const clamped = Math.max(10, Math.min(22, num));
  const root = document.documentElement;
  root.style.setProperty('--chat-font-size', `${clamped}px`);
  // Scale root html font-size proportionally (14px -> 16px base rem) so ALL Tailwind rem typography scales across the entire UI
  const rootPx = Math.round((clamped / 14) * 16 * 10) / 10;
  root.style.fontSize = `${rootPx}px`;
}

export function ThemeProvider({ children }) {
  const [dark, setDark] = useState(() => {
    const saved = localStorage.getItem('safi-ui-theme')
    if (saved) return saved === 'dark'
    return window.matchMedia('(prefers-color-scheme: dark)').matches
  })

  const [uiFontSize, setUiFontSize] = useState(() => {
    try {
      const explicit = localStorage.getItem('taligent_ui_font_size');
      if (explicit) return Number(explicit);
      const savedAss = JSON.parse(localStorage.getItem('taligent_active_assistant') || '{}');
      if (savedAss?.chat_font_size) return Number(savedAss.chat_font_size);
    } catch {}
    return APP_CONFIG.DEFAULT_ASSISTANT.chat_font_size || 14;
  })

  const [brandColor, setBrandColor] = useState(() => {
    const saved = localStorage.getItem('safi-ui-brand')
    if (saved && saved.toLowerCase() === '#94a3b8') return '#737378'
    return saved || APP_CONFIG.THEME.DEFAULT_BRAND_COLOR
  })

  const [glassOpacity, setGlassOpacity] = useState(() => {
    const saved = localStorage.getItem('safi-ui-glass-opacity')
    return saved ? Number(saved) : APP_CONFIG.THEME.DEFAULT_GLASS_OPACITY // Default 90% opacity (solid, clean, gorgeous)
  })

  useEffect(() => {
    const root = document.documentElement
    if (dark) {
      root.classList.add('dark')
    } else {
      root.classList.remove('dark')
    }
    localStorage.setItem('safi-ui-theme', dark ? 'dark' : 'light')
  }, [dark])

  useEffect(() => {
    applyAeroGlassTheme(brandColor, glassOpacity)
    localStorage.setItem('safi-ui-brand', brandColor)
    localStorage.setItem('safi-ui-glass-opacity', String(glassOpacity))
    // Reset window opacity to 1.0 so OS window doesn't leak plain transparent ghosting
    if (window.electronAPI?.setSpotlightOpacity) {
      window.electronAPI.setSpotlightOpacity(1.0);
    }
  }, [brandColor, glassOpacity])

  useEffect(() => {
    applyGlobalUiFontSize(uiFontSize);
    try { localStorage.setItem('taligent_ui_font_size', String(uiFontSize)); } catch {}
  }, [uiFontSize])

  // Listen for live font size preview events from AssistantStudioModal
  useEffect(() => {
    const onPreview = (e) => {
      const val = Number(e?.detail);
      if (!isNaN(val)) setUiFontSize(val);
    };
    window.addEventListener('taligent:chat-font-size-preview', onPreview);
    return () => window.removeEventListener('taligent:chat-font-size-preview', onPreview);
  }, [])

  // Sync theme changes across Electron windows (#spotlight <-> #droplet) via storage events
  useEffect(() => {
    const handleStorage = (e) => {
      if (e.key === 'safi-ui-brand' && e.newValue) {
        setBrandColor(e.newValue);
      } else if (e.key === 'safi-ui-glass-opacity' && e.newValue) {
        const op = Number(e.newValue);
        if (!isNaN(op)) setGlassOpacity(op);
      } else if (e.key === 'safi-ui-theme' && e.newValue) {
        setDark(e.newValue === 'dark');
      } else if (e.key === 'taligent_ui_font_size' && e.newValue) {
        const fs = Number(e.newValue);
        if (!isNaN(fs)) setUiFontSize(fs);
      }
    };
    window.addEventListener('storage', handleStorage);
    return () => window.removeEventListener('storage', handleStorage);
  }, [])

  const toggle = () => setDark(v => !v)

  return (
    <ThemeContext.Provider value={{ 
      dark, 
      toggle, 
      brandColor, 
      setBrandColor, 
      glassOpacity, 
      setGlassOpacity,
      uiFontSize,
      setUiFontSize,
      PRESET_COLORS, 
      PRESET_THEMES 
    }}>
      {children}
    </ThemeContext.Provider>
  )
}

export function useTheme() {
  const ctx = useContext(ThemeContext)
  if (!ctx) throw new Error('useTheme must be used within ThemeProvider')
  return ctx
}
