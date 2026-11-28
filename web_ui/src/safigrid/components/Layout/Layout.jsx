import { useState, useEffect, useRef } from 'react'
import { useTheme } from '../../context/ThemeContext.jsx'
import DropdownMenu from '../Form/DropdownMenu.jsx'
import {
  FiGrid, FiType, FiSquare, FiBarChart2, FiNavigation, FiBell, FiSmartphone, FiLayout,
  FiSun, FiMoon, FiMenu, FiX, FiChevronDown, FiLayers, FiSliders, FiArrowUp
} from 'react-icons/fi'

const categories = [
  { id: 'datagrid', label: 'Data Grid', icon: <FiGrid />, desc: 'Sort, filter, resize, group, CRUD, export, select' },
  { id: 'forms', label: 'Forms & Inputs', icon: <FiType />, desc: 'Inputs, dropdowns, selects, checkboxes, radios, toggles, buttons' },
  { id: 'cards', label: 'Cards', icon: <FiLayout />, desc: '8 variants: default, glass, strong, dark, brand, gradient, interactive' },
  { id: 'modals', label: 'Modals & Dialogs', icon: <FiSquare />, desc: 'Modal, confirm dialog, drawer, glass container' },
  { id: 'charts', label: 'Charts & Graphs', icon: <FiBarChart2 />, desc: 'Bar, line, pie — pure SVG' },
  { id: 'headers', label: 'Headers', icon: <FiSliders />, desc: '7 presets: left, center, right, dropdowns, icons, minimal, glass' },
  { id: 'navigation', label: 'Navigation', icon: <FiNavigation />, desc: 'Tabs, vertical menu, breadcrumb' },
  { id: 'notifications', label: 'Notifications', icon: <FiBell />, desc: 'Toasts, alerts, badges' },
  { id: 'mobile', label: 'Mobile UI', icon: <FiSmartphone />, desc: 'Bottom nav, pull-to-refresh, cards' },
]

const Layout = ({ children, activeCategory, onCategoryChange }) => {
  const { dark, toggle, brandColor, setBrandColor, PRESET_COLORS } = useTheme()
  const [sidebarOpen, setSidebarOpen] = useState(true)
  const [atBuilder, setAtBuilder] = useState(false)
  const [colorOpen, setColorOpen] = useState(false)
  const colorRef = useRef(null)

  useEffect(() => {
    const el = document.getElementById('datagrid-builder')
    if (!el) return
    const observer = new IntersectionObserver(entries => {
      setAtBuilder(entries[0].isIntersecting)
    }, { threshold: 0.3 })
    observer.observe(el)
    return () => observer.disconnect()
  }, [])

  useEffect(() => {
    const handleClick = (e) => {
      if (colorRef.current && !colorRef.current.contains(e.target)) setColorOpen(false)
    }
    document.addEventListener('mousedown', handleClick)
    return () => document.removeEventListener('mousedown', handleClick)
  }, [])

  return (
    <div className="flex min-h-screen bg-shell">
      {/* Sidebar */}
      <aside className={`fixed left-0 top-0 z-40 h-full transition-all duration-300 ${sidebarOpen ? 'w-64 translate-x-0' : 'w-0 -translate-x-full'} lg:translate-x-0`}>
        <div className="flex h-full flex-col border-r border-borderLight bg-surface shadow-panel">
          {/* Sidebar Header */}
          <div className="flex items-center justify-between border-b border-borderLight px-5 py-4">
            <div className="flex items-center gap-3">
              <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-brand shadow-sm">
                <span className="text-sm font-black text-white">K</span>
              </div>
              <div>
                <p className="font-brand text-sm font-black text-textMain">Safi UI Kit</p>
                <p className="font-brand text-[9px] font-bold uppercase tracking-widest text-textFaint">v1.0</p>
              </div>
            </div>
            <button onClick={() => setSidebarOpen(false)} className="flex h-7 w-7 items-center justify-center rounded-lg text-textFaint transition-all hover:bg-surfaceSoft hover:text-textMain lg:hidden">
              <FiX size={16} />
            </button>
          </div>

          {/* Search */}
          <div className="px-3 pt-3 pb-2">
            <div className="flex items-center gap-2 rounded-xl border border-borderLight bg-shell px-3 py-2 text-textFaint">
              <FiSliders size={13} />
              <span className="font-brand text-xs font-bold">Components</span>
            </div>
          </div>

          {/* Category List */}
          <nav className="flex-1 overflow-y-auto px-3 py-2">
            {categories.map(cat => (
              <button key={cat.id}
                onClick={() => onCategoryChange(cat.id)}
                className={`flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-left transition-all mb-0.5 ${
                  activeCategory === cat.id
                    ? 'bg-brand/10 text-brand'
                    : 'text-textSoft hover:bg-surfaceSoft hover:text-textMain'
                }`}>
                <span className={`text-base ${activeCategory === cat.id ? 'text-brand' : 'text-textFaint'}`}>{cat.icon}</span>
                <div className="flex-1 min-w-0">
                  <p className={`font-brand text-sm font-black ${activeCategory === cat.id ? 'text-brand' : ''}`}>{cat.label}</p>
                  <p className="font-brand text-[9px] font-bold uppercase tracking-wider text-textFaint truncate">{cat.desc}</p>
                </div>
              </button>
            ))}
          </nav>

          {/* Footer */}
          <div className="border-t border-borderLight px-3 py-3">
            <button onClick={toggle}
              className="flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-textSoft transition-all hover:bg-surfaceSoft">
              {dark ? <FiSun size={16} /> : <FiMoon size={16} />}
              <span className="font-brand text-sm font-bold">{dark ? 'Light Mode' : 'Dark Mode'}</span>
            </button>
          </div>
        </div>
      </aside>

      {/* Overlay for mobile */}
      {sidebarOpen && (
        <div onClick={() => setSidebarOpen(false)} className="fixed inset-0 z-30 bg-black/30 backdrop-blur-sm lg:hidden" />
      )}

      {/* Main Area */}
      <main className={`flex-1 min-w-0 transition-all duration-300 ${sidebarOpen ? 'lg:ml-64' : 'lg:ml-0'}`}>
        {/* Top Bar */}
        <header className="sticky top-0 z-20 flex items-center justify-between border-b border-borderLight bg-surface/80 px-4 py-3 shadow-sm backdrop-blur-xl">
          <div className="flex items-center gap-3">
            <button onClick={() => setSidebarOpen(true)}
              className="flex h-8 w-8 items-center justify-center rounded-xl text-textFaint transition-all hover:bg-surfaceSoft hover:text-textMain lg:hidden">
              <FiMenu size={18} />
            </button>
            <h1 className="font-brand text-lg font-black text-textMain">
              {categories.find(c => c.id === activeCategory)?.label || 'Components'}
            </h1>
          </div>
          <div className="flex items-center gap-2">
            <button onClick={toggle}
              className="flex h-8 w-8 items-center justify-center rounded-xl text-textFaint transition-all hover:bg-surfaceSoft hover:text-textMain">
              {dark ? <FiSun size={16} /> : <FiMoon size={16} />}
            </button>
            <div className="relative" ref={colorRef}>
              <button onClick={() => setColorOpen(v => !v)}
                className="flex h-8 w-8 items-center justify-center rounded-xl transition-all hover:ring-2 hover:ring-brand/30"
                style={{ background: brandColor }}>
              </button>
              {colorOpen && (
                <div className="absolute right-0 top-full mt-2 z-50 rounded-glassSm border border-borderLight bg-surface p-3 shadow-lg w-fit">
                  <div className="flex gap-1.5 flex-wrap" style={{ maxWidth: 168 }}>
                    {PRESET_COLORS.map(c => (
                      <button key={c.hex} onClick={() => { setBrandColor(c.hex); setColorOpen(false) }}
                        className="h-7 w-7 rounded-lg transition-all hover:scale-110 hover:ring-2 hover:ring-white/50"
                        style={{ background: c.hex }}
                        title={c.name} />
                    ))}
                  </div>
                </div>
              )}
            </div>
            <DropdownMenu
              align="end"
              trigger={
                <div className="flex h-8 w-8 items-center justify-center rounded-xl text-textFaint transition-all hover:bg-surfaceSoft hover:text-textMain cursor-pointer">
                  <FiLayers size={16} />
                </div>
              }
              items={[
                { label: 'Quick Actions', icon: <FiSliders size={14} />, children: [
                  { label: 'Add Data Row', icon: <FiGrid size={14} />, onClick: () => {} },
                  { label: 'Toggle Theme', icon: <FiSun size={14} />, onClick: () => toggle() },
                ]},
                { separator: true },
                { label: 'Export CSV', icon: <FiBarChart2 size={14} />, onClick: () => {} },
                { label: 'Settings', icon: <FiSliders size={14} />, onClick: () => {} },
                { separator: true },
                { label: 'Keyboard Shortcuts', icon: <FiType size={14} />, shortcut: '⌘K' },
              ]}
            />
          </div>
        </header>

        {/* Content */}
        <div className="p-4 lg:p-6">
          <div className="mx-auto" style={{ maxWidth: 1200 }}>
            {children}
          </div>
        </div>
      </main>

      {/* Floating Build / Top Button — only in DataGrid section */}
      {activeCategory === 'datagrid' && (
      <button onClick={() => {
        if (atBuilder) {
          window.scrollTo({ top: 0, behavior: 'smooth' })
        } else {
          const target = document.getElementById('datagrid-builder')
          if (target) target.scrollIntoView({ behavior: 'smooth', block: 'start' })
        }
      }}
        className="fixed bottom-6 right-6 z-50 flex items-center gap-2 rounded-full bg-brand px-5 py-3 text-xs font-black text-white uppercase tracking-wider shadow-lg hover:bg-brandDark transition-all active:scale-95">
        {atBuilder ? <FiArrowUp size={14} /> : <FiSliders size={14} />} {atBuilder ? 'Go to Top' : 'Build Your Own'}
      </button>
      )}
    </div>
  )
}

export default Layout
