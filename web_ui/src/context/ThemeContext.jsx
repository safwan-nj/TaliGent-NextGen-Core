import { APP_CONFIG } from '../constants/config.js';
import { createContext, useContext, useState, useEffect, useCallback } from 'react'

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

export const CORE_PRESET_THEMES = [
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

export const PRO_GLASS_THEMES = [
  {
    id: 'glass-morphism-light',
    name: 'Glass-Morphism Light',
    nameAr: 'Glass-Morphism فاتح',
    nameDe: 'Glass-Morphism Hell',
    hex: '#2563eb',
    accent: '#0ea5e9',
    proOnly: true,
    isLight: true,
    variant: 'glass-light'
  },
  {
    id: 'glass-morphism-dark',
    name: 'Glass-Morphism Dark',
    nameAr: 'Glass-Morphism داكن نقي',
    nameDe: 'Glass-Morphism Dunkel (Neutral)',
    hex: '#52525b',
    accent: '#a1a1aa',
    proOnly: true,
    isLight: false,
    variant: 'glass-dark-mono'
  },
  {
    id: 'gelly-glass-light',
    name: 'Jelly-Glass Light',
    nameAr: 'Jelly-Glass فاتح',
    nameDe: 'Jelly-Glass Hell',
    hex: '#0891b2',
    accent: '#ec4899',
    proOnly: true,
    isLight: true,
    variant: 'gelly-light'
  },
  {
    id: 'jelly-glass-dark',
    name: 'Jelly-Glass Dark',
    nameAr: 'Jelly-Glass داكن نقي',
    nameDe: 'Jelly-Glass Dunkel (Neutral)',
    hex: '#52525b',
    accent: '#d4d4d8',
    proOnly: true,
    isLight: false,
    variant: 'jelly-dark-mono'
  },
  {
    id: 'taligent-glass-dark',
    name: 'TaliGent Glass-Dark',
    nameAr: 'TaliGent Glass-Dark (متدرج)',
    nameDe: 'TaliGent Glass-Dark (Farbverlauf)',
    hex: '#38bdf8',
    accent: '#6366f1',
    proOnly: true,
    isLight: false,
    variant: 'glass-dark-color'
  },
  {
    id: 'taligent-glossy-dark',
    name: 'TaliGent Glossy-Dark',
    nameAr: 'TaliGent Glossy-Dark (متدرج)',
    nameDe: 'TaliGent Glossy-Dark (Farbverlauf)',
    hex: '#c084fc',
    accent: '#22d3ee',
    proOnly: true,
    isLight: false,
    variant: 'gelly-dark-color'
  },
]

export const PRESET_THEMES = [...CORE_PRESET_THEMES, ...PRO_GLASS_THEMES]

export const PRESET_COLORS = CORE_PRESET_THEMES.map(t => ({ name: t.name, hex: t.hex, id: t.id }))

function applyAeroGlassTheme(hex, opacity = 90, activeThemeId = '') {
  const root = document.documentElement
  const opNormalized = Math.max(0.20, Math.min(1.0, opacity / 100))

  const isGlassLight = activeThemeId === 'glass-morphism-light'
  const isGlassDarkMono = activeThemeId === 'glass-morphism-dark'
  const isTaligentGlassDark = activeThemeId === 'taligent-glass-dark'
  const isGellyLight = activeThemeId === 'gelly-glass-light'
  const isJellyDarkMono = activeThemeId === 'jelly-glass-dark'
  const isTaligentGlossyDark = activeThemeId === 'taligent-glossy-dark'
  root.dataset.taligentTheme = activeThemeId || ''
  root.classList.toggle('theme-glass-morphism', isGlassLight || isGlassDarkMono || isTaligentGlassDark)
  root.classList.toggle('theme-glass-light', isGlassLight)
  root.classList.toggle('theme-glass-dark', isTaligentGlassDark)
  root.classList.toggle('theme-glass-dark-mono', isGlassDarkMono)
  root.classList.toggle('theme-gelly-glass', isGellyLight || isJellyDarkMono || isTaligentGlossyDark)
  root.classList.toggle('theme-gelly-light', isGellyLight)
  root.classList.toggle('theme-gelly-dark', isTaligentGlossyDark)
  root.classList.toggle('theme-jelly-dark-mono', isJellyDarkMono)
  root.classList.toggle('theme-light-surface', isGlassLight || isGellyLight)

  if (isGlassLight) {
    const lightHex = '#2563eb'
    const { r, g, b } = hexToRgb(lightHex)
    root.style.setProperty('--color-brand', lightHex)
    root.style.setProperty('--color-brand-rgb', `${r} ${g} ${b}`)
    root.style.setProperty('--color-brand-dark', '#1d4ed8')
    root.style.setProperty('--color-brand-darker', '#1e40af')
    root.style.setProperty('--color-brand-light', '#0369a1')
    root.style.setProperty('--color-brand-bg-dark', 'rgba(37, 99, 235, 0.11)')
    root.style.setProperty('--color-brand-border', 'rgba(37, 99, 235, 0.30)')
    root.style.setProperty('--color-brand-border-active', 'rgba(37, 99, 235, 0.62)')
    root.style.setProperty('--color-brand-glow', 'rgba(37, 99, 235, 0.18)')
    root.style.setProperty('--color-brand-glow-lg', 'rgba(14, 165, 233, 0.28)')

    const bgAlpha = (0.48 + opNormalized * 0.42).toFixed(2)
    const darkBgAlpha = (0.58 + opNormalized * 0.36).toFixed(2)
    root.style.setProperty('--win-glass-bg', `rgba(245, 249, 255, ${bgAlpha})`)
    root.style.setProperty('--win-glass-bg-dark', `rgba(230, 238, 250, ${darkBgAlpha})`)
    root.style.setProperty('--win-body-bg', 'rgba(255, 255, 255, 0.65)')
    root.style.setProperty('--win-subbar-bg', 'rgba(238, 244, 252, 0.78)')
    root.style.setProperty('--win-glass-border', 'rgba(15, 23, 42, 0.14)')
    root.style.setProperty('--win-glass-border-active', 'rgba(37, 99, 235, 0.35)')
    root.style.setProperty('--win-accent', lightHex)
    root.style.setProperty('--win-icon-color', '#0369a1')
    root.style.setProperty('--win-glass-blur', '36px')

    root.style.setProperty('--color-text-main', '#0f172a')
    root.style.setProperty('--color-text-soft', '#334155')
    root.style.setProperty('--color-text-faint', '#64748b')
    return
  }

  if (isTaligentGlassDark) {
    const darkHex = '#38bdf8'
    const { r, g, b } = hexToRgb(darkHex)
    root.style.setProperty('--color-brand', darkHex)
    root.style.setProperty('--color-brand-rgb', `${r} ${g} ${b}`)
    root.style.setProperty('--color-brand-dark', '#0284c7')
    root.style.setProperty('--color-brand-darker', '#0369a1')
    root.style.setProperty('--color-brand-light', '#7dd3fc')
    root.style.setProperty('--color-brand-bg-dark', 'rgba(56, 189, 248, 0.16)')
    root.style.setProperty('--color-brand-border', 'rgba(56, 189, 248, 0.34)')
    root.style.setProperty('--color-brand-border-active', 'rgba(125, 211, 252, 0.65)')
    root.style.setProperty('--color-brand-glow', 'rgba(56, 189, 248, 0.24)')
    root.style.setProperty('--color-brand-glow-lg', 'rgba(99, 102, 241, 0.36)')

    const bgAlpha = (0.22 + opNormalized * 0.56).toFixed(2)
    const darkBgAlpha = (0.32 + opNormalized * 0.56).toFixed(2)
    root.style.setProperty('--win-glass-bg', `rgba(15, 21, 36, ${bgAlpha})`)
    root.style.setProperty('--win-glass-bg-dark', `rgba(8, 12, 22, ${darkBgAlpha})`)
    root.style.setProperty('--win-body-bg', `rgba(12, 18, 32, ${bgAlpha})`)
    root.style.setProperty('--win-subbar-bg', `rgba(10, 15, 28, ${darkBgAlpha})`)
    root.style.setProperty('--win-glass-border', 'rgba(255, 255, 255, 0.24)')
    root.style.setProperty('--win-glass-border-active', 'rgba(255, 255, 255, 0.44)')
    root.style.setProperty('--win-accent', darkHex)
    root.style.setProperty('--win-icon-color', '#bae6fd')
    root.style.setProperty('--win-glass-blur', '36px')

    root.style.setProperty('--color-text-main', '#f8fafc')
    root.style.setProperty('--color-text-soft', '#cbd5e1')
    root.style.setProperty('--color-text-faint', '#94a3b8')
    return
  }

  if (isGellyLight) {
    const gellyLightHex = '#0891b2'
    const { r, g, b } = hexToRgb(gellyLightHex)
    root.style.setProperty('--color-brand', gellyLightHex)
    root.style.setProperty('--color-brand-rgb', `${r} ${g} ${b}`)
    root.style.setProperty('--color-brand-dark', '#0e7490')
    root.style.setProperty('--color-brand-darker', '#155e75')
    root.style.setProperty('--color-brand-light', '#0e7490')
    root.style.setProperty('--color-brand-bg-dark', 'rgba(6, 182, 212, 0.13)')
    root.style.setProperty('--color-brand-border', 'rgba(6, 182, 212, 0.36)')
    root.style.setProperty('--color-brand-border-active', 'rgba(14, 165, 233, 0.70)')
    root.style.setProperty('--color-brand-glow', 'rgba(6, 182, 212, 0.24)')
    root.style.setProperty('--color-brand-glow-lg', 'rgba(236, 72, 153, 0.28)')

    const bgAlpha = (0.44 + opNormalized * 0.42).toFixed(2)
    const darkBgAlpha = (0.54 + opNormalized * 0.36).toFixed(2)
    root.style.setProperty('--win-glass-bg', `rgba(240, 251, 255, ${bgAlpha})`)
    root.style.setProperty('--win-glass-bg-dark', `rgba(228, 242, 254, ${darkBgAlpha})`)
    root.style.setProperty('--win-body-bg', 'rgba(255, 255, 255, 0.58)')
    root.style.setProperty('--win-subbar-bg', 'rgba(232, 248, 255, 0.72)')
    root.style.setProperty('--win-glass-border', 'rgba(6, 182, 212, 0.24)')
    root.style.setProperty('--win-glass-border-active', 'rgba(14, 165, 233, 0.48)')
    root.style.setProperty('--win-accent', gellyLightHex)
    root.style.setProperty('--win-icon-color', '#0e7490')
    root.style.setProperty('--win-glass-blur', '38px')

    root.style.setProperty('--color-text-main', '#0f172a')
    root.style.setProperty('--color-text-soft', '#334155')
    root.style.setProperty('--color-text-faint', '#64748b')
    return
  }

  if (isTaligentGlossyDark) {
    const gellyDarkHex = '#a855f7'
    const { r, g, b } = hexToRgb(gellyDarkHex)
    root.style.setProperty('--color-brand', gellyDarkHex)
    root.style.setProperty('--color-brand-rgb', `${r} ${g} ${b}`)
    root.style.setProperty('--color-brand-dark', '#7e22ce')
    root.style.setProperty('--color-brand-darker', '#6b21a8')
    root.style.setProperty('--color-brand-light', '#e879f9')
    root.style.setProperty('--color-brand-bg-dark', 'rgba(168, 85, 247, 0.18)')
    root.style.setProperty('--color-brand-border', 'rgba(192, 132, 252, 0.38)')
    root.style.setProperty('--color-brand-border-active', 'rgba(34, 211, 238, 0.72)')
    root.style.setProperty('--color-brand-glow', 'rgba(168, 85, 247, 0.28)')
    root.style.setProperty('--color-brand-glow-lg', 'rgba(34, 211, 238, 0.36)')

    const bgAlpha = (0.20 + opNormalized * 0.54).toFixed(2)
    const darkBgAlpha = (0.30 + opNormalized * 0.54).toFixed(2)
    root.style.setProperty('--win-glass-bg', `rgba(20, 14, 42, ${bgAlpha})`)
    root.style.setProperty('--win-glass-bg-dark', `rgba(11, 9, 26, ${darkBgAlpha})`)
    root.style.setProperty('--win-body-bg', `rgba(16, 12, 36, ${bgAlpha})`)
    root.style.setProperty('--win-subbar-bg', `rgba(14, 10, 30, ${darkBgAlpha})`)
    root.style.setProperty('--win-glass-border', 'rgba(232, 121, 249, 0.28)')
    root.style.setProperty('--win-glass-border-active', 'rgba(103, 232, 249, 0.50)')
    root.style.setProperty('--win-accent', '#c084fc')
    root.style.setProperty('--win-icon-color', '#f0abfc')
    root.style.setProperty('--win-glass-blur', '38px')

    root.style.setProperty('--color-text-main', '#faf5ff')
    root.style.setProperty('--color-text-soft', '#e2e8f0')
    root.style.setProperty('--color-text-faint', '#a78bfa')
    return
  }

  if (isGlassDarkMono) {
    const monoHex = '#52525b'
    const { r, g, b } = hexToRgb(monoHex)
    root.style.setProperty('--color-brand', monoHex)
    root.style.setProperty('--color-brand-rgb', `${r} ${g} ${b}`)
    root.style.setProperty('--color-brand-dark', '#3f3f46')
    root.style.setProperty('--color-brand-darker', '#27272a')
    root.style.setProperty('--color-brand-light', '#e4e4e7')
    root.style.setProperty('--color-brand-bg-dark', 'rgba(255, 255, 255, 0.08)')
    root.style.setProperty('--color-brand-border', 'rgba(255, 255, 255, 0.20)')
    root.style.setProperty('--color-brand-border-active', 'rgba(255, 255, 255, 0.45)')
    root.style.setProperty('--color-brand-glow', 'rgba(255, 255, 255, 0.08)')
    root.style.setProperty('--color-brand-glow-lg', 'rgba(255, 255, 255, 0.16)')

    const bgAlpha = (0.26 + opNormalized * 0.56).toFixed(2)
    const darkBgAlpha = (0.36 + opNormalized * 0.56).toFixed(2)
    root.style.setProperty('--win-glass-bg', `rgba(18, 19, 22, ${bgAlpha})`)
    root.style.setProperty('--win-glass-bg-dark', `rgba(10, 10, 12, ${darkBgAlpha})`)
    root.style.setProperty('--win-body-bg', `rgba(15, 16, 19, ${bgAlpha})`)
    root.style.setProperty('--win-subbar-bg', `rgba(12, 12, 15, ${darkBgAlpha})`)
    root.style.setProperty('--win-glass-border', 'rgba(255, 255, 255, 0.18)')
    root.style.setProperty('--win-glass-border-active', 'rgba(255, 255, 255, 0.34)')
    root.style.setProperty('--win-accent', '#a1a1aa')
    root.style.setProperty('--win-icon-color', '#e4e4e7')
    root.style.setProperty('--win-glass-blur', '36px')

    root.style.setProperty('--color-text-main', '#f4f4f5')
    root.style.setProperty('--color-text-soft', '#d4d4d8')
    root.style.setProperty('--color-text-faint', '#a1a1aa')
    return
  }

  if (isJellyDarkMono) {
    const monoJellyHex = '#52525b'
    const { r, g, b } = hexToRgb(monoJellyHex)
    root.style.setProperty('--color-brand', monoJellyHex)
    root.style.setProperty('--color-brand-rgb', `${r} ${g} ${b}`)
    root.style.setProperty('--color-brand-dark', '#27272a')
    root.style.setProperty('--color-brand-darker', '#18181b')
    root.style.setProperty('--color-brand-light', '#f4f4f5')
    root.style.setProperty('--color-brand-bg-dark', 'rgba(255, 255, 255, 0.09)')
    root.style.setProperty('--color-brand-border', 'rgba(255, 255, 255, 0.24)')
    root.style.setProperty('--color-brand-border-active', 'rgba(255, 255, 255, 0.50)')
    root.style.setProperty('--color-brand-glow', 'rgba(255, 255, 255, 0.12)')
    root.style.setProperty('--color-brand-glow-lg', 'rgba(255, 255, 255, 0.22)')

    const bgAlpha = (0.24 + opNormalized * 0.56).toFixed(2)
    const darkBgAlpha = (0.34 + opNormalized * 0.56).toFixed(2)
    root.style.setProperty('--win-glass-bg', `rgba(16, 16, 19, ${bgAlpha})`)
    root.style.setProperty('--win-glass-bg-dark', `rgba(8, 8, 10, ${darkBgAlpha})`)
    root.style.setProperty('--win-body-bg', `rgba(14, 14, 17, ${bgAlpha})`)
    root.style.setProperty('--win-subbar-bg', `rgba(10, 10, 12, ${darkBgAlpha})`)
    root.style.setProperty('--win-glass-border', 'rgba(255, 255, 255, 0.24)')
    root.style.setProperty('--win-glass-border-active', 'rgba(255, 255, 255, 0.44)')
    root.style.setProperty('--win-accent', '#d4d4d8')
    root.style.setProperty('--win-icon-color', '#f4f4f5')
    root.style.setProperty('--win-glass-blur', '38px')

    root.style.setProperty('--color-text-main', '#fafafa')
    root.style.setProperty('--color-text-soft', '#d4d4d8')
    root.style.setProperty('--color-text-faint', '#a1a1aa')
    return
  }

  const { r, g, b } = hexToRgb(hex)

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

  root.style.setProperty('--color-text-main', '#f1f5f9')
  root.style.setProperty('--color-text-soft', '#94a3b8')
  root.style.setProperty('--color-text-faint', '#64748b')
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

  const [proThemesUnlocked, setProThemesUnlocked] = useState(() => {
    try { return localStorage.getItem('taligent_pro_themes_unlocked') === 'true'; } catch { return false; }
  })

  const [themeId, setThemeId] = useState(() => {
    try {
      const rawSavedId = localStorage.getItem('safi-ui-theme-id');
      const savedId = rawSavedId === 'gelly-glass-dark' ? 'taligent-glossy-dark' : rawSavedId;
      if (savedId) {
        const found = PRESET_THEMES.find(t => t.id === savedId);
        if (found) {
          if (found.proOnly && localStorage.getItem('taligent_pro_themes_unlocked') === 'false') {
            return APP_CONFIG.THEME.DEFAULT_THEME_ID;
          }
          return found.id;
        }
      }
      const savedBrand = localStorage.getItem('safi-ui-brand');
      if (savedBrand) {
        const matched = CORE_PRESET_THEMES.find(t => t.hex.toLowerCase() === savedBrand.toLowerCase());
        if (matched) return matched.id;
      }
    } catch {}
    return APP_CONFIG.THEME.DEFAULT_THEME_ID;
  })

  const [brandColor, setBrandColorState] = useState(() => {
    const saved = localStorage.getItem('safi-ui-brand')
    if (saved && saved.toLowerCase() === '#94a3b8') return '#737378'
    return saved || APP_CONFIG.THEME.DEFAULT_BRAND_COLOR
  })

  const [glassOpacity, setGlassOpacity] = useState(() => {
    const saved = localStorage.getItem('safi-ui-glass-opacity')
    return saved ? Number(saved) : APP_CONFIG.THEME.DEFAULT_GLASS_OPACITY // Default 90% opacity (solid, clean, gorgeous)
  })

  const setBrandColor = useCallback((hex) => {
    if (!hex) return;
    setBrandColorState(hex);
    const matched = CORE_PRESET_THEMES.find(t => t.hex.toLowerCase() === String(hex).toLowerCase());
    const nextId = matched ? matched.id : 'custom';
    setThemeId(nextId);
    setDark(true);
    try { localStorage.setItem('safi-ui-theme-id', nextId); } catch {}
  }, []);

  const selectTheme = useCallback((themeOrId, allowPro = proThemesUnlocked) => {
    const id = typeof themeOrId === 'string' ? themeOrId : themeOrId?.id;
    const theme = PRESET_THEMES.find(t => t.id === id);
    if (!theme) return false;
    if (theme.proOnly && !allowPro) return false;
    setThemeId(theme.id);
    setBrandColorState(theme.hex);
    setDark(!theme.isLight);
    try { localStorage.setItem('safi-ui-theme-id', theme.id); } catch {}
    return true;
  }, [proThemesUnlocked]);

  const syncProThemeAccess = useCallback((unlocked) => {
    const isUnlocked = Boolean(unlocked);
    setProThemesUnlocked(isUnlocked);
    try { localStorage.setItem('taligent_pro_themes_unlocked', isUnlocked ? 'true' : 'false'); } catch {}
    if (!isUnlocked) {
      setThemeId(prev => {
        if (PRO_GLASS_THEMES.some(t => t.id === prev)) {
          const fallbackId = APP_CONFIG.THEME.DEFAULT_THEME_ID;
          setBrandColorState(APP_CONFIG.THEME.DEFAULT_BRAND_COLOR);
          setDark(true);
          try { localStorage.setItem('safi-ui-theme-id', fallbackId); } catch {}
          return fallbackId;
        }
        return prev;
      });
    }
  }, []);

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
    applyAeroGlassTheme(brandColor, glassOpacity, themeId)
    localStorage.setItem('safi-ui-brand', brandColor)
    localStorage.setItem('safi-ui-glass-opacity', String(glassOpacity))
    try { localStorage.setItem('safi-ui-theme-id', themeId); } catch {}
    // Reset window opacity to 1.0 so OS window doesn't leak plain transparent ghosting
    if (window.electronAPI?.setSpotlightOpacity) {
      window.electronAPI.setSpotlightOpacity(1.0);
    }
  }, [brandColor, glassOpacity, themeId])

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
        setBrandColorState(e.newValue);
      } else if (e.key === 'safi-ui-theme-id' && e.newValue) {
        setThemeId(e.newValue);
      } else if (e.key === 'taligent_pro_themes_unlocked' && e.newValue !== null) {
        setProThemesUnlocked(e.newValue === 'true');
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
      themeId,
      selectTheme,
      proThemesUnlocked,
      syncProThemeAccess,
      brandColor, 
      setBrandColor, 
      glassOpacity, 
      setGlassOpacity,
      uiFontSize,
      setUiFontSize,
      PRESET_COLORS, 
      PRESET_THEMES,
      CORE_PRESET_THEMES,
      PRO_GLASS_THEMES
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
