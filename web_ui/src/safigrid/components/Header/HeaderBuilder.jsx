import { useState, useMemo } from 'react'
import { FiSettings, FiType, FiMenu, FiGrid, FiLayout } from 'react-icons/fi'
import { CodeBlock } from '../CodeBlock'
import Toggle from '../Form/Toggle'
import Input from '../Form/Input'
import Dropdown from '../Form/Dropdown'
import { useTheme } from '../../context/ThemeContext'

const ribbonTabs = [
  { key: 'layout', icon: FiSettings, label: 'Layout' },
  { key: 'brand', icon: FiType, label: 'Brand' },
  { key: 'nav', icon: FiMenu, label: 'Nav' },
  { key: 'actions', icon: FiGrid, label: 'Actions' },
  { key: 'jumbotron', icon: FiLayout, label: 'Jumbotron' },
]

function generateCode(config, navItems, jumbo) {
  let code = `import { useState } from 'react'\n`
  if (navItems.length > 0) code += `import { FiChevronDown } from 'react-icons/fi'\n`
  if (config.showSearch || config.showNotifications || config.showProfile) code += `import { FiSearch, FiBell, FiUser } from 'react-icons/fi'\n`
  code += `\nexport function CustomHeader() {\n  return (\n`

  const alignClass = config.align === 'center' ? 'flex-col items-center' : config.align === 'right' ? 'flex-row-reverse' : 'items-center justify-between'
  const spacing = config.spacious ? 'py-6 px-8' : 'py-4 px-6'
  const bgClass = config.glassBg
    ? 'rounded-glass border border-white/60 shadow-glassLg backdrop-blur-2xl mx-4 mt-4'
    : `bg-surface border-b border-borderLight shadow-sm`

  code += `    <header className="flex ${alignClass} ${spacing} ${bgClass}">\n`

  // Brand
  if (config.showBrand) {
    if (config.align === 'center') {
      code += `      <h1 className="font-brand text-xl font-black text-textMain">${config.brandText}</h1>\n`
    } else {
      code += `      <h1 className="font-brand text-xl font-black text-textMain">${config.brandText}</h1>\n`
    }
  }

  // Nav items
  if (navItems.length > 0 && config.align !== 'center') {
    code += `      <div className="flex items-center gap-1">\n`
    navItems.forEach((item, i) => {
      if (item.children && item.children.length > 0) {
        code += `        <DropdownMenu trigger={\n`
        code += `          <button className="flex items-center gap-1 rounded-xl px-3 py-2 text-xs font-black text-textFaint hover:bg-surfaceSoft transition-all">\n`
        code += `            ${item.label} <FiChevronDown size={12} />\n`
        code += `          </button>\n`
        code += `        } items={[\n`
        item.children.forEach(child => {
          code += `          { label: '${child}' },\n`
        })
        code += `        ]} />\n`
      } else {
        code += `        <button className="rounded-xl px-3 py-2 text-xs font-black text-textFaint hover:bg-surfaceSoft hover:text-textMain transition-all">${item.label}</button>\n`
      }
    })
    code += `      </div>\n`
  } else if (config.align === 'center' && navItems.length > 0) {
    code += `      <div className="flex items-center gap-1 mt-3">\n`
    navItems.forEach(item => {
      code += `        <button className="rounded-xl px-3 py-2 text-xs font-black text-textFaint hover:bg-surfaceSoft hover:text-textMain transition-all">${item.label}</button>\n`
    })
    code += `      </div>\n`
  }

  // Actions
  const hasActions = config.showSearch || config.showNotifications || config.showProfile
  if (hasActions) {
    const actionsDiv = config.align === 'center' ? 'mt-3' : ''
    code += `      <div className="flex items-center gap-2 ${actionsDiv}">\n`
    if (config.showSearch) code += `        <button className="flex h-9 w-9 items-center justify-center rounded-xl text-textFaint hover:bg-surfaceSoft hover:text-textMain transition-all"><FiSearch size={16} /></button>\n`
    if (config.showNotifications) code += `        <button className="flex h-9 w-9 items-center justify-center rounded-xl text-textFaint hover:bg-surfaceSoft hover:text-textMain transition-all"><FiBell size={16} /></button>\n`
    if (config.showProfile) code += `        <div className="ml-2 flex h-9 w-9 items-center justify-center rounded-xl bg-brand text-white text-sm font-black">U</div>\n`
    code += `      </div>\n`
  }

  code += `    </header>\n`

  // Jumbotron
  if (jumbo.enabled) {
    const jumboBg = jumbo.glassBg
      ? `rounded-glass border border-white/60 shadow-glassLg backdrop-blur-2xl mx-4 mt-4`
      : `bg-gradient-to-br from-brand/10 to-brand/5 rounded-glassSm border border-borderLight`
    code += `    <div className="${jumboBg} px-8 py-12 text-center mt-4">\n`
    code += `      <h2 className="font-brand text-3xl font-black text-textMain mb-3">${jumbo.title}</h2>\n`
    code += `      <p className="font-brand text-sm text-textSoft max-w-xl mx-auto mb-6">${jumbo.subtitle}</p>\n`
    if (jumbo.showCta) {
      code += `      <button className="rounded-xl bg-brand px-6 py-3 text-sm font-black text-white shadow-sm hover:bg-brandDark transition-all">${jumbo.ctaText}</button>\n`
    }
    code += `    </div>\n`
  }

  code += `  )\n}\n`
  return code
}

const HeaderBuilder = () => {
  const { brandColor, dark } = useTheme()
  const [activeTab, setActiveTab] = useState('preview')
  const [ribbonTab, setRibbonTab] = useState('layout')

  const [config, setConfig] = useState({
    align: 'left',
    spacious: false,
    glassBg: false,
    showBrand: true,
    brandText: 'Dashboard',
    showSearch: true,
    showNotifications: true,
    showProfile: true,
  })

  const [navItems, setNavItems] = useState([
    { label: 'Overview', children: [] },
    { label: 'Analytics', children: ['Reports', 'Metrics'] },
    { label: 'Settings', children: [] },
  ])

  const [jumbo, setJumbo] = useState({
    enabled: false,
    title: 'Welcome to Dashboard',
    subtitle: 'Monitor your key metrics and manage your projects in one place.',
    showCta: true,
    ctaText: 'Get Started',
    glassBg: true,
  })

  const update = (key, val) => setConfig(prev => ({ ...prev, [key]: val }))
  const updateJumbo = (key, val) => setJumbo(prev => ({ ...prev, [key]: val }))

  const addNavItem = () => setNavItems(prev => [...prev, { label: 'New Link', children: [] }])
  const updateNavItem = (idx, val) => setNavItems(prev => prev.map((item, i) => i === idx ? { ...item, label: val } : item))
  const removeNavItem = (idx) => setNavItems(prev => prev.filter((_, i) => i !== idx))

  const generatedCode = useMemo(() => generateCode(config, navItems, jumbo), [config, navItems, jumbo])

  const renderPreview = () => {
    const alignClass = config.align === 'center' ? 'flex-col items-center' : config.align === 'right' ? 'flex-row-reverse' : 'items-center justify-between'
    const spacing = config.spacious ? 'py-6 px-8' : 'py-4 px-6'
    const bgClass = config.glassBg
      ? `rounded-glass shadow-glassLg backdrop-blur-2xl mx-2 my-2 ${dark ? 'border-white/[0.08]' : 'border-white/60'}`
      : 'bg-surface border-b border-borderLight shadow-sm rounded-glassSm'

    const glassBgStyle = config.glassBg ? {
      background: dark
        ? 'linear-gradient(135deg, rgba(30,41,59,0.65), rgba(30,41,59,0.45))'
        : 'linear-gradient(135deg, rgba(255,255,255,0.55), rgba(255,255,255,0.35))'
    } : {}

    return (
      <div className="space-y-2">
        <header className={`flex ${alignClass} ${spacing} ${bgClass}`}
          style={glassBgStyle}>
          {config.showBrand && (
            <h1 className="font-brand text-xl font-black text-textMain">{config.brandText}</h1>
          )}

          {navItems.length > 0 && (
            <div className={`flex items-center gap-1 ${config.align === 'center' ? 'mt-3' : ''}`}>
              {navItems.map((item, i) => (
                <span key={i} className="rounded-xl px-3 py-2 text-xs font-black text-textFaint hover:bg-surfaceSoft hover:text-brand transition-all cursor-default">
                  {item.label}
                  {item.children.length > 0 && <span className="ml-1 opacity-50">▾</span>}
                </span>
              ))}
            </div>
          )}

          <div className={`flex items-center gap-2 ${config.align === 'center' ? 'mt-3' : ''}`}>
            {config.showSearch && (
              <span className="flex h-9 w-9 items-center justify-center rounded-xl text-textFaint transition-all cursor-default">
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><circle cx="11" cy="11" r="8"/><path d="m21 21-4.35-4.35"/></svg>
              </span>
            )}
            {config.showNotifications && (
              <span className="flex h-9 w-9 items-center justify-center rounded-xl text-textFaint transition-all cursor-default">
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.73 21a2 2 0 0 1-3.46 0"/></svg>
              </span>
            )}
            {config.showProfile && (
              <span className="ml-2 flex h-9 w-9 items-center justify-center rounded-xl bg-brand text-white text-sm font-black">U</span>
            )}
          </div>
        </header>

        {jumbo.enabled && (
          <div className={`px-8 py-12 text-center ${jumbo.glassBg
            ? `rounded-glass shadow-glassLg backdrop-blur-2xl mx-2 my-2 ${dark ? 'border-white/[0.08]' : 'border-white/60'}`
            : 'rounded-glassSm border border-borderLight bg-gradient-to-br from-brand/10 to-brand/5'
          }`}
            style={jumbo.glassBg ? {
              background: dark
                ? 'linear-gradient(135deg, rgba(30,41,59,0.65), rgba(30,41,59,0.45))'
                : 'linear-gradient(135deg, rgba(255,255,255,0.55), rgba(255,255,255,0.35))'
            } : {}}>
            <h2 className="font-brand text-3xl font-black text-textMain mb-3">{jumbo.title}</h2>
            <p className="font-brand text-sm text-textSoft max-w-xl mx-auto mb-6">{jumbo.subtitle}</p>
            {jumbo.showCta && (
              <button className="rounded-xl bg-brand px-6 py-3 text-sm font-black text-white shadow-sm hover:bg-brandDark transition-all">{jumbo.ctaText}</button>
            )}
          </div>
        )}
      </div>
    )
  }

  return (
    <div className="flex flex-col gap-5">
      {/* Preview / Code toggle */}
      <div className="flex gap-1 rounded-glassSm bg-slate-50/90 dark:bg-white/[0.03] border border-slate-200/80 dark:border-white/[0.08] p-1 w-fit">
        <button onClick={() => setActiveTab('preview')}
          className={`rounded-[14px] px-5 py-2.5 font-brand text-xs font-black uppercase tracking-wider transition-all duration-200 ${activeTab === 'preview' ? 'bg-white text-brand shadow-sm' : 'text-textSoft hover:text-textMain'}`}>
          Preview
        </button>
        <button onClick={() => setActiveTab('code')}
          className={`rounded-[14px] px-5 py-2.5 font-brand text-xs font-black uppercase tracking-wider transition-all duration-200 ${activeTab === 'code' ? 'bg-white text-brand shadow-sm' : 'text-textSoft hover:text-textMain'}`}>
          Code
        </button>
      </div>

      {activeTab === 'preview' ? (
        <>
          {/* Ribbon */}
          <div className="rounded-xl border border-borderLight bg-surface/40 dark:bg-white/[0.03]">
            <div className="flex border-b border-borderLight/50">
              {ribbonTabs.map(tab => (
                <button key={tab.key} onClick={() => setRibbonTab(tab.key)}
                  className={`flex items-center gap-1.5 px-4 py-2.5 text-[10px] font-black uppercase tracking-wider transition-all ${
                    ribbonTab === tab.key
                      ? 'bg-white dark:bg-white/[0.08] text-brand shadow-sm'
                      : 'text-textFaint hover:text-textSoft hover:bg-surfaceSoft/50'
                  }`}>
                  <tab.icon size={12} /> {tab.label}
                </button>
              ))}
            </div>
            <div className="p-3">
              {ribbonTab === 'layout' && (
                <div className="flex flex-wrap items-center gap-6">
                  <div className="flex items-center gap-1.5">
                    <span className="font-brand text-[10px] font-black uppercase tracking-wider text-textFaint">Align:</span>
                    {[{ k: 'left', l: 'Left' }, { k: 'center', l: 'Center' }, { k: 'right', l: 'Right' }].map(({ k, l }) => (
                      <button key={k} onClick={() => update('align', k)}
                        className={`rounded-md px-2.5 py-1.5 text-[10px] font-black uppercase tracking-wider transition-all ${
                          config.align === k ? 'bg-brand text-white shadow-sm' : 'bg-surfaceSoft dark:bg-white/[0.06] text-textFaint hover:text-textSoft'
                        }`}>{l}</button>
                    ))}
                  </div>
                  <Toggle label="Spacious" checked={config.spacious} onChange={v => update('spacious', v)} size="sm" variant="glass" />
                  <Toggle label="Glass Background" checked={config.glassBg} onChange={v => update('glassBg', v)} size="sm" variant="glass" />
                </div>
              )}
              {ribbonTab === 'brand' && (
                <div className="flex flex-wrap items-center gap-6">
                  <Toggle label="Show Brand" checked={config.showBrand} onChange={v => update('showBrand', v)} size="sm" variant="glass" />
                  {config.showBrand && (
                    <div className="min-w-[200px]">
                      <Input label="Brand Text" value={config.brandText} onChange={e => update('brandText', e.target.value)} />
                    </div>
                  )}
                </div>
              )}
              {ribbonTab === 'nav' && (
                <div className="flex flex-wrap items-start gap-4">
                  <div>
                    <div className="flex items-center justify-between mb-2">
                      <span className="font-brand text-[10px] font-black uppercase tracking-wider text-textFaint">Nav Links</span>
                      <button onClick={addNavItem}
                        className="rounded-md bg-brand px-2.5 py-1 text-[10px] font-black text-white transition-all hover:bg-brandDark">+ Add</button>
                    </div>
                    <div className="flex flex-col gap-2">
                      {navItems.map((item, i) => (
                        <div key={i} className="flex items-center gap-2">
                          <div className="w-32">
                            <Input value={item.label} onChange={e => updateNavItem(i, e.target.value)} />
                          </div>
                          <button onClick={() => removeNavItem(i)}
                            className="flex h-8 w-8 items-center justify-center rounded-lg text-textFaint hover:text-red-500 hover:bg-red-50 dark:hover:bg-red-900/20 transition-colors mt-5">✕</button>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              )}
              {ribbonTab === 'actions' && (
                <div className="flex flex-wrap items-center gap-6">
                  <Toggle label="Search" checked={config.showSearch} onChange={v => update('showSearch', v)} size="sm" variant="glass" />
                  <Toggle label="Notifications" checked={config.showNotifications} onChange={v => update('showNotifications', v)} size="sm" variant="glass" />
                  <Toggle label="Profile Avatar" checked={config.showProfile} onChange={v => update('showProfile', v)} size="sm" variant="glass" />
                </div>
              )}
              {ribbonTab === 'jumbotron' && (
                <div className="flex flex-wrap gap-8">
                  <div className="flex flex-col gap-3 min-w-[200px] flex-1">
                    <Input label="Title" value={jumbo.title} onChange={e => updateJumbo('title', e.target.value)} />
                    <Input label="Subtitle" value={jumbo.subtitle} onChange={e => updateJumbo('subtitle', e.target.value)} />
                    {jumbo.showCta && (
                      <Input label="CTA Text" value={jumbo.ctaText} onChange={e => updateJumbo('ctaText', e.target.value)} />
                    )}
                  </div>
                  <div className="flex flex-col gap-3 min-w-[140px]">
                    <span className="font-brand text-[10px] font-black uppercase tracking-wider text-textFaint block">Options</span>
                    <Toggle label="Enable Jumbotron" checked={jumbo.enabled} onChange={v => updateJumbo('enabled', v)} size="sm" variant="glass" />
                    <Toggle label="Show CTA" checked={jumbo.showCta} onChange={v => updateJumbo('showCta', v)} size="sm" variant="glass" />
                    <Toggle label="Glass" checked={jumbo.glassBg} onChange={v => updateJumbo('glassBg', v)} size="sm" variant="glass" />
                  </div>
                </div>
              )}
            </div>
          </div>

          {/* Live Preview */}
          <div className="rounded-glassSm bg-white/60 dark:bg-white/[0.06] backdrop-blur-xl border border-white/80 dark:border-white/[0.08] pt-5 px-5 pb-7">
            <h3 className="mb-4 font-brand text-xs font-black uppercase tracking-wider text-textSoft">Header Preview</h3>
            {renderPreview()}
          </div>
        </>
      ) : (
        <div className="animate-fade-in">
          <h3 className="mb-4 font-brand text-xs font-black uppercase tracking-wider text-textSoft">Generated Code</h3>
          <CodeBlock code={generatedCode} />
        </div>
      )}
    </div>
  )
}

export default HeaderBuilder
