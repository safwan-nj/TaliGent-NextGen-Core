import { useState, useRef, forwardRef, useEffect } from 'react'
import { createPortal } from 'react-dom'
import * as Fi from 'react-icons/fi'
import Modal from './Modal'
import Button from '../Form/Button'
import Toggle from '../Form/Toggle'
import Dropdown from '../Form/Dropdown'
import { CodeBlock } from '../CodeBlock'

const iconMap = {
  info: Fi.FiInfo, check: Fi.FiCheckCircle, cross: Fi.FiXCircle,
  warn: Fi.FiAlertTriangle, alert: Fi.FiAlertCircle, help: Fi.FiMessageCircle,
  star: Fi.FiStar, heart: Fi.FiHeart, bell: Fi.FiBell, flag: Fi.FiFlag,
  zap: Fi.FiZap, shield: Fi.FiShield, lock: Fi.FiLock, globe: Fi.FiGlobe,
}

const iconKeys = Object.keys(iconMap)

const sizeOptions = [
  { key: 'sm', label: 'S', iconSize: 16, textClass: 'text-xs' },
  { key: 'md', label: 'M', iconSize: 20, textClass: 'text-sm' },
  { key: 'lg', label: 'L', iconSize: 24, textClass: 'text-base' },
  { key: 'xl', label: 'XL', iconSize: 28, textClass: 'text-lg' },
]

const buttonVariants = [
  'primary', 'brand', 'brand-light', 'outline', 'ghost', 'ghost-glass', 'subtle', 'teal', 'danger',
]

const ribbonTabs = [
  { key: 'general', icon: Fi.FiSettings, label: 'General' },
  { key: 'titlebar', icon: Fi.FiType, label: 'Title Bar' },
  { key: 'content', icon: Fi.FiLayout, label: 'Content' },
  { key: 'buttons', icon: Fi.FiGrid, label: 'Buttons' },
]

const ModalBuilder = () => {
  const [activeTab, setActiveTab] = useState('preview')
  const [title, setTitle] = useState('Custom Modal')
  const [titleBarIconKey, setTitleBarIconKey] = useState('info')
  const [symbolIconKey, setSymbolIconKey] = useState('star')
  const [showCloseButton, setShowCloseButton] = useState(true)
  const [innerTitle, setInnerTitle] = useState('Symbol Icon')
  const [innerTitleSize, setInnerTitleSize] = useState('md')
  const [symbolIconSize, setSymbolIconSize] = useState('md')
  const [showBorder, setShowBorder] = useState(true)
  const [ribbonTab, setRibbonTab] = useState('content')
  const [buttons, setButtons] = useState([
    { text: 'Confirm', variant: 'brand' },
    { text: 'Cancel', variant: 'ghost-glass' },
  ])
  const [iconPickerOpen, setIconPickerOpen] = useState(null)
  const iconBtnRefs = {
    titleBar: useRef(null),
    symbol: useRef(null),
  }
  const [pickerRect, setPickerRect] = useState(null)

  const TbIconComp = titleBarIconKey ? iconMap[titleBarIconKey] : null
  const SymIconComp = symbolIconKey ? iconMap[symbolIconKey] : null
  const activeSize = sizeOptions.find(s => s.key === symbolIconSize) || sizeOptions[1]
  const activeTitleSize = sizeOptions.find(s => s.key === innerTitleSize) || sizeOptions[1]

  const addButton = () => setButtons(prev => [...prev, { text: 'Button', variant: 'primary' }])
  const updateButton = (idx, field, value) =>
    setButtons(prev => prev.map((b, i) => i === idx ? { ...b, [field]: value } : b))
  const removeButton = (idx) => setButtons(prev => prev.filter((_, i) => i !== idx))

  const openIconPicker = (pickerFor) => {
    const ref = pickerFor === 'titleBar' ? iconBtnRefs.titleBar : iconBtnRefs.symbol
    if (ref.current) {
      const r = ref.current.getBoundingClientRect()
      setPickerRect({ top: r.bottom + 8, left: r.left, width: r.width })
    }
    setIconPickerOpen(pickerFor)
  }

  const closeIconPicker = () => {
    setIconPickerOpen(null)
    setPickerRect(null)
  }

  const pickerRef = useRef(null)

  useEffect(() => {
    if (!iconPickerOpen) return
    const handleClick = (e) => {
      if (pickerRef.current && !pickerRef.current.contains(e.target)) closeIconPicker()
    }
    const handleScroll = () => closeIconPicker()
    document.addEventListener('mousedown', handleClick)
    window.addEventListener('scroll', handleScroll, true)
    return () => {
      document.removeEventListener('mousedown', handleClick)
      window.removeEventListener('scroll', handleScroll, true)
    }
  }, [iconPickerOpen])

  const selectIcon = (key) => {
    const value = key === '__none__' ? null : key
    if (iconPickerOpen === 'titleBar') setTitleBarIconKey(value)
    else if (iconPickerOpen === 'symbol') setSymbolIconKey(value)
    closeIconPicker()
  }

  const borderClass = showBorder ? 'border border-white/80 dark:border-white/[0.08]' : ''
  const glassFrameClass = showBorder
    ? 'rounded-b-2xl bg-white/10 dark:bg-white/[0.03] backdrop-blur-2xl shadow-glassLg px-5 pt-2 pb-8'
    : 'px-5 pt-2 pb-8'
  const showGlassTitle = showBorder

  const generateCode = () => {
    const tbCompName = TbIconComp?.name || null
    const symCompName = SymIconComp?.name || null
    const titleBarIconImport = tbCompName ? `import { ${tbCompName} } from 'react-icons/fi'` : ''
    const symbolImport = symCompName ? `\nimport { ${symCompName} } from 'react-icons/fi'` : ''
    const titleBarProp = tbCompName ? ` titleBarIcon={<${tbCompName} size={16} />}` : ''
    const closeBtnProp = showCloseButton ? '' : ' showCloseButton={false}'
    return `${titleBarIconImport}${symbolImport}
import { Modal } from './components/Modal'
import { Button } from './components/Form'

export function CustomModal() {
  const [open, setOpen] = useState(false)

  return (
    <>
      <Button onClick={() => setOpen(true)}>Open Modal</Button>
      <Modal open={open} onClose={() => setOpen(false)} title="${title}" size="md"${showGlassTitle ? ' glassTitle' : ''}${titleBarProp}${closeBtnProp}>
        {/* Glass frame wrapping inner title + content */}
        <div className="${glassFrameClass} ${borderClass} mb-4">
          ${symCompName ? `<div className="flex items-center justify-center mb-4">
            <span className="flex h-10 w-10 items-center justify-center rounded-full bg-brand/10 text-brand shrink-0">
              <${symCompName} size={${activeSize.iconSize}} />
            </span>
            <span className="font-brand ${activeTitleSize.textClass} font-black text-center mx-3">${innerTitle}</span>
            <span className="shrink-0 w-10"></span>
          </div>` : ''}
          <div className="text-center">
            <p className="font-brand text-sm leading-6 text-textMain">
              This is a custom modal built with the Modal Builder.
            </p>
          </div>
        </div>

        {/* Buttons */}
        <div className="flex justify-center gap-5">
          ${buttons.map(b => `<Button variant="${b.variant}">${b.text}</Button>`).join('\n          ')}
        </div>
      </Modal>
    </>
  )
}`
  }

  const IconButton = forwardRef(({ icon, label, onClick }, ref) => (
    <button ref={ref} onClick={onClick}
      className="flex items-center gap-2 w-full rounded-xl border border-slate-200 dark:border-white/20 bg-white dark:bg-white/10 shadow-sm px-4 py-3 transition-all duration-200 hover:border-brand focus:border-brand">
      <span className="text-textMain text-lg">{icon}</span>
      <span className="font-brand text-sm text-textMain capitalize">{label}</span>
      <span className="ml-auto text-textFaint text-xs">▼</span>
    </button>
  ))

  return (
    <div className="flex flex-col gap-5">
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
              {ribbonTab === 'general' && (
                <div className="flex flex-wrap items-center gap-6">
                  <Toggle label="Background" checked={showBorder} onChange={setShowBorder} size="sm" variant="glass" />
                  <Toggle label="Close Button" checked={showCloseButton} onChange={setShowCloseButton} size="sm" variant="glass" />
                </div>
              )}
              {ribbonTab === 'titlebar' && (
                <div className="flex flex-wrap items-center gap-6">
                  <div className="min-w-[200px] flex-1">
                    <label className="mb-1 block font-brand text-[10px] font-black uppercase tracking-wider text-textSoft">Title</label>
                    <input type="text" value={title} onChange={e => setTitle(e.target.value)}
                      className="input-field font-brand text-sm w-full" />
                  </div>
                  <div className="min-w-[200px] flex-1">
                    <label className="mb-1 block font-brand text-[10px] font-black uppercase tracking-wider text-textSoft">Title Bar Icon</label>
                    <IconButton icon={TbIconComp ? <TbIconComp size={20} /> : null} label={titleBarIconKey || 'none'}
                      onClick={() => openIconPicker('titleBar')} ref={iconBtnRefs.titleBar} />
                  </div>
                </div>
              )}
              {ribbonTab === 'content' && (
                <div className="rounded-xl bg-slate-50/90 dark:bg-white/[0.03] border border-slate-200/80 dark:border-white/[0.08] p-3">
                  <div className="flex flex-wrap items-center gap-4">
                    <div className="min-w-[180px] flex-1">
                      <label className="mb-1 block font-brand text-[10px] font-black uppercase tracking-wider text-textSoft">Symbol Icon</label>
                      <IconButton icon={SymIconComp ? <SymIconComp size={20} /> : null} label={symbolIconKey || 'none'}
                        onClick={() => openIconPicker('symbol')} ref={iconBtnRefs.symbol} />
                    </div>
                    <div className="min-w-[160px] flex-1">
                      <label className="mb-1 block font-brand text-[10px] font-black uppercase tracking-wider text-textSoft">Inner Title</label>
                      <input type="text" value={innerTitle} onChange={e => setInnerTitle(e.target.value)}
                        className="input-field font-brand text-sm w-full" placeholder="Symbol Icon" />
                    </div>
                    <div className="min-w-[120px] flex-1">
                      <label className="mb-1 block font-brand text-[10px] font-black uppercase tracking-wider text-textSoft">Symbol Size</label>
                      <div className="flex gap-2">
                        {sizeOptions.map(s => (
                          <button key={s.key} onClick={() => setSymbolIconSize(s.key)}
                            className={`flex-1 rounded-lg py-2 text-xs font-black uppercase tracking-wider transition-all duration-200 shadow-sm ${
                              symbolIconSize === s.key
                                ? 'bg-brand text-white shadow-sm'
                                : 'bg-white dark:bg-white/15 text-textSoft hover:text-textMain border border-slate-200/50 dark:border-transparent'
                            }`}>
                            {s.label}
                          </button>
                        ))}
                      </div>
                    </div>
                    <div className="min-w-[120px] flex-1">
                      <label className="mb-1 block font-brand text-[10px] font-black uppercase tracking-wider text-textSoft">Title Size</label>
                      <div className="flex gap-2">
                        {sizeOptions.map(s => (
                          <button key={s.key} onClick={() => setInnerTitleSize(s.key)}
                            className={`flex-1 rounded-lg py-2 text-xs font-black uppercase tracking-wider transition-all duration-200 shadow-sm ${
                              innerTitleSize === s.key
                                ? 'bg-brand text-white shadow-sm'
                                : 'bg-white dark:bg-white/15 text-textSoft hover:text-textMain border border-slate-200/50 dark:border-transparent'
                            }`}>
                            {s.label}
                          </button>
                        ))}
                      </div>
                    </div>
                  </div>
                </div>
              )}
              {ribbonTab === 'buttons' && (
                <div className="rounded-xl bg-slate-50/90 dark:bg-white/[0.03] border border-slate-200/80 dark:border-white/[0.08] p-3">
                  <div className="flex items-center justify-between mb-2">
                    <label className="font-brand text-[11px] font-black uppercase tracking-wider text-textSoft">Buttons</label>
                    <Button variant="ghost" size="sm" onClick={addButton} className="text-xs">+ Add Button</Button>
                  </div>
                  <div className="flex flex-wrap gap-3">
                    {buttons.map((btn, idx) => (
                      <div key={idx} className="flex items-center gap-2 rounded-xl bg-white dark:bg-white/20 shadow-sm border border-slate-200 dark:border-white/30 px-3 py-2">
                        <input type="text" value={btn.text} onChange={e => updateButton(idx, 'text', e.target.value)}
                          className="w-20 bg-transparent font-brand text-sm text-textMain outline-none" />
                        <Dropdown value={btn.variant} onChange={v => updateButton(idx, 'variant', v)}
                          options={buttonVariants.map(v => ({ value: v, label: v }))}
                          className="min-w-[100px]" variant="light" />
                        <button onClick={() => removeButton(idx)}
                          className="flex h-7 w-7 items-center justify-center rounded-lg text-textFaint hover:text-red-500 transition-colors">
                          ✕
                        </button>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>

          {/* Live Preview */}
          <div className="rounded-glassSm bg-white/60 dark:bg-white/[0.06] backdrop-blur-xl border border-white/80 dark:border-white/[0.08] overflow-hidden" style={{ minHeight: 350 }}>
            <div className="relative" style={{ minHeight: 350 }}>
              <Modal contained open={true} onClose={() => {}} title={title} size="md" glassTitle={showGlassTitle} showCloseButton={showCloseButton} titleBarIcon={TbIconComp ? <TbIconComp size={16} /> : undefined}>
                {/* Glass frame wrapping inner title + content — top sharp, bottom rounded */}
                <div className={`${glassFrameClass} ${borderClass} mb-4`}>
                  {SymIconComp && (
                    <div className="flex items-center justify-center mb-4">
                      <span className={`flex items-center justify-center rounded-full bg-brand/10 text-brand shrink-0`}
                        style={{ width: activeSize.iconSize + 20, height: activeSize.iconSize + 20 }}>
                        <SymIconComp size={activeSize.iconSize} />
                      </span>
                      <span className={`font-brand ${activeTitleSize.textClass} font-black text-center mx-3`}>{innerTitle}</span>
                      <span className="shrink-0" style={{ width: activeSize.iconSize + 20 }}></span>
                    </div>
                  )}
                  <div className="text-center">
                    <p className="font-brand text-sm leading-6">
                      This is a custom modal built with the Modal Builder.
                    </p>
                  </div>
                </div>

                {/* Buttons */}
                <div className="flex justify-center gap-5">
                  {buttons.map((btn, idx) => (
                    <Button key={idx} variant={btn.variant} onClick={() => {}}>{btn.text}</Button>
                  ))}
                </div>
              </Modal>
            </div>
          </div>
        </>
      ) : (
        <div className="rounded-glassSm bg-white/60 dark:bg-white/[0.06] backdrop-blur-xl border border-white/80 dark:border-white/[0.08] p-5">
          <h3 className="mb-3 font-brand text-sm font-black text-textMain">Generated Code</h3>
          <CodeBlock code={generateCode()} />
        </div>
      )}

      {iconPickerOpen && pickerRect && createPortal(
        <div ref={pickerRef} className="fixed z-[99999] animate-fade-in"
          style={{ top: pickerRect.top, left: pickerRect.left, minWidth: Math.max(pickerRect.width, 260) }}>
          <div className="rounded-xl bg-white/95 dark:bg-slate-800/95 backdrop-blur-2xl border border-white/80 dark:border-white/20 shadow-glassLg p-3">
            <div className="flex items-center justify-between mb-2 px-1">
              <span className="font-brand text-xs font-black uppercase tracking-wider text-textSoft">Icons</span>
              <button onClick={closeIconPicker} className="text-textFaint hover:text-textMain text-sm">✕</button>
            </div>
            <div className="flex flex-wrap gap-2 max-h-52 overflow-y-auto">
              <button onClick={() => selectIcon('__none__')}
                className={`flex items-center justify-center h-10 w-10 rounded-lg border-2 border-dashed transition-all duration-200 ${
                  (iconPickerOpen === 'titleBar' ? titleBarIconKey : symbolIconKey) === null
                    ? 'bg-brand text-white border-brand shadow-sm'
                    : 'border-textFaint hover:bg-white/80 dark:hover:bg-white/20 text-textFaint'
                }`}>
                <Fi.FiMinus size={18} />
              </button>
              {iconKeys.map(key => {
                const Comp = iconMap[key]
                return (
                  <button key={key} onClick={() => selectIcon(key)}
                    className={`flex items-center justify-center h-10 w-10 rounded-lg transition-all duration-200 ${
                      (iconPickerOpen === 'titleBar' ? titleBarIconKey : symbolIconKey) === key
                        ? 'bg-brand text-white shadow-sm'
                        : 'hover:bg-white/80 dark:hover:bg-white/20 text-textMain'
                    }`}>
                    <Comp size={20} />
                  </button>
                )
              })}
            </div>
          </div>
        </div>,
        document.body
      )}
    </div>
  )
}

export default ModalBuilder
