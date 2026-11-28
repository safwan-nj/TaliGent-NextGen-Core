import { createContext, useContext, useState, useEffect, useCallback } from 'react'

const ThemeContext = createContext()

function hexToRgb(hex) {
  const r = parseInt(hex.slice(1, 3), 16)
  const g = parseInt(hex.slice(3, 5), 16)
  const b = parseInt(hex.slice(5, 7), 16)
  return { r, g, b }
}

function rgbToHex(r, g, b) {
  return '#' + [r, g, b].map(c => Math.round(c).toString(16).padStart(2, '0')).join('')
}

function lighten(hex, pct) {
  const { r, g, b } = hexToRgb(hex)
  return rgbToHex(r + (255 - r) * pct, g + (255 - g) * pct, b + (255 - b) * pct)
}

function darken(hex, pct) {
  const { r, g, b } = hexToRgb(hex)
  return rgbToHex(r * (1 - pct), g * (1 - pct), b * (1 - pct))
}

const PRESET_COLORS = [
  { name: 'Pink', hex: '#e50075' },
  { name: 'Red', hex: '#ef4444' },
  { name: 'Orange', hex: '#f97316' },
  { name: 'Amber', hex: '#f59e0b' },
  { name: 'Green', hex: '#22c55e' },
  { name: 'Teal', hex: '#14b8a6' },
  { name: 'Blue', hex: '#3b82f6' },
  { name: 'Indigo', hex: '#6366f1' },
  { name: 'Purple', hex: '#8b5cf6' },
]

function applyBrandColor(hex) {
  const root = document.documentElement
  const { r, g, b } = hexToRgb(hex)
  const bgHex = lighten(hex, 0.92)
  const bg = hexToRgb(bgHex)
  root.style.setProperty('--color-brand', hex)
  root.style.setProperty('--color-brand-rgb', `${r} ${g} ${b}`)
  root.style.setProperty('--color-brand-dark', darken(hex, 0.2))
  root.style.setProperty('--color-brand-darker', darken(hex, 0.4))
  root.style.setProperty('--color-brand-light', lighten(hex, 0.3))
  root.style.setProperty('--color-brand-bg', bgHex)
  root.style.setProperty('--color-brand-bg-rgb', `${bg.r} ${bg.g} ${bg.b}`)
  root.style.setProperty('--color-brand-bg-dark', `rgb(${r} ${g} ${b} / 0.12)`)
}

export function ThemeProvider({ children }) {
  const [dark, setDark] = useState(() => {
    const saved = localStorage.getItem('safi-ui-theme')
    if (saved) return saved === 'dark'
    return window.matchMedia('(prefers-color-scheme: dark)').matches
  })

  const [brandColor, setBrandColor] = useState(() => {
    return localStorage.getItem('safi-ui-brand') || '#e50075'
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
    applyBrandColor(brandColor)
    localStorage.setItem('safi-ui-brand', brandColor)
  }, [brandColor])

  const toggle = () => setDark(v => !v)

  return (
    <ThemeContext.Provider value={{ dark, toggle, brandColor, setBrandColor, PRESET_COLORS }}>
      {children}
    </ThemeContext.Provider>
  )
}

export function useTheme() {
  const ctx = useContext(ThemeContext)
  if (!ctx) throw new Error('useTheme must be used within ThemeProvider')
  return ctx
}
