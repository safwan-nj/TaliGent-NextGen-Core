import { useState, useRef, useEffect } from 'react'
import { createPortal } from 'react-dom'
import {
  FiCode, FiPlus, FiTrash2, FiChevronRight, FiChevronDown, FiEdit2, FiCheck, FiX,
  FiFolder, FiFile, FiSave, FiDownload, FiShare2, FiSettings, FiUser, FiMail, FiStar,
  FiBell, FiSearch, FiHome, FiArchive, FiBook, FiCalendar, FiCamera, FiClock,
  FiCloud, FiCompass, FiCopy, FiCpu, FiDatabase, FiDelete, FiDisc, FiDroplet,
  FiEdit3, FiExternalLink, FiEye, FiFlag, FiGlobe, FiGrid, FiHeart, FiHelpCircle,
  FiImage, FiInbox, FiInfo, FiKey, FiLayers, FiLifeBuoy, FiLink, FiList, FiLock,
  FiLogOut, FiMap, FiMapPin, FiMaximize, FiMessageCircle, FiMinimize, FiMonitor,
  FiMoon, FiMove, FiMusic, FiPaperclip, FiPieChart, FiPrinter, FiRefreshCw,
  FiRotateCw, FiScissors, FiSend, FiServer, FiShield, FiShoppingCart, FiShuffle,
  FiSidebar, FiSliders, FiSmartphone, FiSpeaker, FiSun, FiTablet, FiTag, FiTarget,
  FiTerminal, FiThumbsDown, FiThumbsUp, FiToggleLeft, FiTrash, FiTrendingUp,
  FiTruck, FiTv, FiType, FiUmbrella, FiUnlock, FiUpload, FiVideo, FiVolume2,
  FiWatch, FiWifi, FiWind, FiZap, FiZoomIn, FiZoomOut,
} from 'react-icons/fi'
import DropdownMenu from './DropdownMenu'
import { CodeBlock } from '../CodeBlock'

const allIcons = {
  FiFolder, FiFile, FiSave, FiDownload, FiShare2, FiSettings, FiUser, FiMail,
  FiStar, FiBell, FiSearch, FiHome, FiArchive, FiBook, FiCalendar, FiCamera,
  FiClock, FiCloud, FiCompass, FiCopy, FiCpu, FiDatabase, FiDelete, FiDisc,
  FiDroplet, FiEdit3, FiExternalLink, FiEye, FiFlag, FiGlobe, FiGrid, FiHeart,
  FiHelpCircle, FiImage, FiInbox, FiInfo, FiKey, FiLayers, FiLifeBuoy, FiLink,
  FiList, FiLock, FiLogOut, FiMap, FiMapPin, FiMaximize, FiMessageCircle,
  FiMinimize, FiMonitor, FiMoon, FiMove, FiMusic, FiPaperclip, FiPieChart,
  FiPrinter, FiRefreshCw, FiRotateCw, FiScissors, FiSend, FiServer, FiShield,
  FiShoppingCart, FiShuffle, FiSidebar, FiSliders, FiSmartphone, FiSpeaker,
  FiSun, FiTablet, FiTag, FiTarget, FiTerminal, FiThumbsDown, FiThumbsUp,
  FiToggleLeft, FiTrash, FiTrendingUp, FiTruck, FiTv, FiType, FiUmbrella,
  FiUnlock, FiUpload, FiVideo, FiVolume2, FiWatch, FiWifi, FiWind, FiZap,
  FiZoomIn, FiZoomOut,
}

const iconMap = {}
Object.entries(allIcons).forEach(([name, Icon]) => { iconMap[name] = <Icon size={15} /> })

const iconNames = Object.keys(iconMap)

function IconPicker({ value, onChange, onClose, rect }) {
  const ref = useRef(null)
  useEffect(() => {
    const handleClick = (e) => { if (ref.current && !ref.current.contains(e.target)) onClose() }
    document.addEventListener('mousedown', handleClick)
    return () => document.removeEventListener('mousedown', handleClick)
  }, [onClose])
  return createPortal(
    <div ref={ref} className="fixed z-[99999] p-4 rounded-xl border border-borderLight bg-surface shadow-lg animate-fade-in"
      style={{ top: rect.bottom + 4, left: Math.max(8, rect.left - 160 + rect.width / 2), width: '20rem' }}>
      <div className="grid grid-cols-6 gap-2 p-1 max-h-64 overflow-y-auto">
        <button onClick={() => onChange('')}
          className={`flex items-center justify-center h-10 w-10 rounded-lg text-xs text-textFaint hover:bg-surfaceSoft ${value === '' ? 'ring-2 ring-brand' : ''}`}>
          <FiX size={14} />
        </button>
        {iconNames.map(name => (
          <button key={name} onClick={() => onChange(name)}
            className={`flex items-center justify-center h-10 w-10 rounded-lg transition-all hover:bg-surfaceSoft hover:text-brand ${value === name ? 'bg-brand/10 text-brand ring-2 ring-brand' : 'text-textFaint'}`}>
            {iconMap[name]}
          </button>
        ))}
      </div>
    </div>,
    document.body
  )
}

const defaultMenu = {
  label: 'File',
  items: [
    { label: 'New File', icon: 'FiFile', shortcut: 'Ctrl+N' },
    { label: 'Open...', icon: 'FiFolder', shortcut: 'Ctrl+O' },
    { separator: true },
    { label: 'Save', icon: 'FiSave', shortcut: 'Ctrl+S' },
    { label: 'Save As...', icon: 'FiSave' },
    { separator: true },
    {
      label: 'Export', icon: 'FiDownload',
      items: [
        { label: 'Export as PDF', shortcut: 'Ctrl+Shift+P' },
        { label: 'Export as Excel' },
        {
          label: 'Export as CSV',
          items: [
            { label: 'With Headers' },
            { label: 'Without Headers' },
          ],
        },
      ],
    },
    { separator: true },
    { label: 'Settings', icon: 'FiSettings', shortcut: 'Ctrl+,' },
  ],
}

function buildDropdownItems(items, onItemClick) {
  return items.map(item => {
    if (item.separator) return { separator: true }
    const result = {
      label: item.label,
      icon: item.icon ? iconMap[item.icon] : null,
      shortcut: item.shortcut,
      onClick: onItemClick,
    }
    if (item.items && item.items.length > 0) {
      result.children = buildDropdownItems(item.items, onItemClick)
    }
    return result
  })
}

function addIds(items) {
  return items.map((item, i) => ({
    ...item,
    _id: `${Date.now()}_${Math.random().toString(36).slice(2, 6)}`,
    items: item.items ? addIds(item.items) : undefined,
  }))
}

function stripIds(items) {
  return items.map(({ _id, items, ...rest }) => ({
    ...rest,
    ...(items ? { items: stripIds(items) } : {}),
  }))
}

const DropdownMenuBuilder = () => {
  const [menuItems, setMenuItems] = useState(() => addIds(defaultMenu.items))
  const [editingId, setEditingId] = useState(null)
  const [editForm, setEditForm] = useState({})
  const [activeTab, setActiveTab] = useState('preview')
  const [collapsed, setCollapsed] = useState(new Set())
  const [iconPickerState, setIconPickerState] = useState({ open: false, btnId: null, rect: null })
  const [fontSize, setFontSize] = useState('text-xs')
  const [bold, setBold] = useState(true)
  const [italic, setItalic] = useState(false)

  const addItem = (parentId) => {
    const newItem = { _id: `${Date.now()}_${Math.random().toString(36).slice(2, 6)}`, label: 'New Item', icon: '', shortcut: '' }
    if (!parentId) {
      setMenuItems(prev => [...prev, newItem])
    } else {
      const addRecursive = (items) => items.map(item => {
        if (item._id === parentId) return { ...item, items: [...(item.items || []), newItem] }
        if (item.items) return { ...item, items: addRecursive(item.items) }
        return item
      })
      setMenuItems(addRecursive)
    }
  }

  const deleteItem = (id) => {
    const removeRecursive = (items) => items.filter(item => {
      if (item._id === id) return false
      if (item.items) item.items = removeRecursive(item.items)
      return true
    })
    setMenuItems(removeRecursive)
  }

  const startEdit = (item) => {
    setEditingId(item._id)
    setEditForm({ label: item.label || '', icon: item.icon || '', shortcut: item.shortcut || '' })
  }

  const saveEdit = () => {
    const updateRecursive = (items) => items.map(item => {
      if (item._id === editingId) return { ...item, label: editForm.label, icon: editForm.icon, shortcut: editForm.shortcut }
      if (item.items) return { ...item, items: updateRecursive(item.items) }
      return item
    })
    setMenuItems(updateRecursive)
    setEditingId(null)
    setEditForm({})
  }

  const addSeparator = (parentId) => {
    const sep = { _id: `${Date.now()}_${Math.random().toString(36).slice(2, 6)}`, separator: true }
    if (!parentId) {
      setMenuItems(prev => [...prev, sep])
    } else {
      const addRecursive = (items) => items.map(item => {
        if (item._id === parentId) return { ...item, items: [...(item.items || []), sep] }
        if (item.items) return { ...item, items: addRecursive(item.items) }
        return item
      })
      setMenuItems(addRecursive)
    }
  }

  const toggleCollapse = (id) => {
    setCollapsed(prev => { const n = new Set(prev); n.has(id) ? n.delete(id) : n.add(id); return n })
  }

  const generateCode = () => {
    const renderItemCode = (items, depth) => {
      return items.map(item => {
        if (item.separator) return '    '.repeat(depth + 1) + '{ separator: true },'
        const parts = [`{ label: '${item.label.replace(/'/g, "\\'")}'`]
        if (item.icon) parts.push(` icon: <${item.icon} size={15} />`)
        if (item.shortcut) parts.push(` shortcut: '${item.shortcut}'`)
        if (item.items && item.items.length > 0) {
          parts.push('\n' + '    '.repeat(depth + 1) + 'children: [\n' + renderItemCode(item.items, depth + 1) + '\n' + '    '.repeat(depth + 1) + ']')
        }
        parts.push(' }')
        return '    '.repeat(depth + 1) + parts.join(',') + ','
      }).join('\n')
    }

    const imports = new Set()
    menuItems.forEach(item => collectIcons(item, imports))
    const importStr = imports.size > 0
      ? `import { ${Array.from(imports).join(', ')} } from 'react-icons/fi'\n`
      : ''

    return `${importStr}import { DropdownMenu } from './components/DropdownMenu'

const menuItems = [
${renderItemCode(stripIds(menuItems), 1)}
]

export default function MyMenu() {
  return (
    <DropdownMenu
      trigger={<button className="btn-primary">Open Menu</button>}
      items={menuItems}
      fontSize="${fontSize}"
      bold={${bold}}
      italic={${italic}}
    />
  )
}`
  }

  const collectIcons = (item, set) => {
    if (item.icon) set.add(item.icon)
    if (item.items) item.items.forEach(i => collectIcons(i, set))
  }

  const renderTree = (items, depth = 0) => {
    return items.map((item, idx) => {
      const isEditing = editingId === item._id
      const isCollapsed = collapsed.has(item._id)
      const hasChildren = item.items && item.items.length > 0

      return (
        <div key={item._id}>
          <div className={`flex items-center gap-1 py-1 px-1 rounded hover:bg-surfaceSoft/50 group ${item.separator ? 'opacity-50' : ''}`}
            style={{ paddingLeft: 8 + depth * 20 }}>
            {hasChildren ? (
              <button onClick={() => toggleCollapse(item._id)} className="p-0.5 text-textFaint hover:text-textSoft">
                {isCollapsed ? <FiChevronRight size={10} /> : <FiChevronDown size={10} />}
              </button>
            ) : <span className="w-4" />}

            {item.separator ? (
              <>
                <span className="flex-1 text-[10px] italic text-textFaint">────────── separator ──────────</span>
                <button onClick={() => deleteItem(item._id)} className="p-0.5 text-textFaint hover:text-red-500 opacity-0 group-hover:opacity-100 transition-opacity"><FiTrash2 size={10} /></button>
              </>
            ) : isEditing ? (
              <div className="flex-1 flex items-center gap-1 min-w-0">
                <div className="relative shrink-0">
                  <button data-icon-btn-id={item._id} onClick={(e) => {
                    const rect = e.currentTarget.getBoundingClientRect()
                    setIconPickerState({ open: true, btnId: item._id, rect })
                  }}
                    className="flex items-center justify-center h-7 w-7 rounded-lg border border-borderLight bg-surface text-textFaint hover:text-brand hover:border-brand transition-all">
                    {editForm.icon && iconMap[editForm.icon] ? iconMap[editForm.icon] : <FiEdit3 size={12} />}
                  </button>
                  {iconPickerState.open && iconPickerState.btnId === item._id && (
                    <IconPicker value={editForm.icon || ''} onChange={name => { setEditForm(p => ({ ...p, icon: name })); setIconPickerState({ open: false, btnId: null, rect: null }) }} onClose={() => setIconPickerState({ open: false, btnId: null, rect: null })} rect={iconPickerState.rect} />
                  )}
                </div>
                <input value={editForm.label} onChange={e => setEditForm(p => ({ ...p, label: e.target.value }))}
                  className="w-20 rounded border border-brand bg-surface px-1 py-0.5 text-[10px] outline-none" placeholder="Label" />
                <input value={editForm.shortcut} onChange={e => setEditForm(p => ({ ...p, shortcut: e.target.value }))}
                  className="w-12 rounded border border-borderLight bg-surface px-1 py-0.5 text-[10px] outline-none" placeholder="Key" />
                <button onClick={saveEdit} className="p-0.5 text-emerald-600 hover:text-emerald-700 shrink-0"><FiCheck size={11} /></button>
                <button onClick={() => setEditingId(null)} className="p-0.5 text-textFaint hover:text-red-500 shrink-0"><FiX size={11} /></button>
              </div>
            ) : (
              <div className="flex-1 flex items-center gap-1 min-w-0">
                {item.icon && iconMap[item.icon] ? (
                  <span className="text-textFaint shrink-0">{iconMap[item.icon]}</span>
                ) : null}
                <span className="text-[10px] font-bold text-textSoft truncate">{item.label}</span>
                {item.shortcut && <span className="text-[8px] text-textFaint ml-1 hidden sm:inline">{item.shortcut}</span>}
                <div className="hidden group-hover:flex items-center gap-0.5 ml-1">
                  <button onClick={() => startEdit(item)} className="p-0.5 text-textFaint hover:text-brand"><FiEdit2 size={10} /></button>
                  <button onClick={() => addItem(item._id)} className="p-0.5 text-textFaint hover:text-emerald-600"><FiPlus size={10} /></button>
                  <button onClick={() => addSeparator(item._id)} className="p-0.5 text-textFaint hover:text-amber-600 text-[8px] font-bold">—</button>
                  <button onClick={() => deleteItem(item._id)} className="p-0.5 text-textFaint hover:text-red-500"><FiTrash2 size={10} /></button>
                </div>
              </div>
            )}
          </div>
          {hasChildren && !isCollapsed && renderTree(item.items, depth + 1)}
        </div>
      )
    })
  }

  const dropdownItems = buildDropdownItems(stripIds(menuItems), () => {})

  return (
    <div className="space-y-3">
      {/* Preview / Code toggle (top) */}
      <div className="flex gap-1 mb-5 rounded-glassSm bg-slate-50/90 dark:bg-white/[0.03] border border-slate-200/80 dark:border-white/[0.08] p-1 w-fit">
        <button onClick={() => setActiveTab('preview')}
          className={`rounded-[14px] px-5 py-2.5 font-brand text-xs font-black uppercase tracking-wider transition-all duration-200 ${
            activeTab === 'preview' ? 'bg-white text-brand shadow-sm' : 'text-textSoft hover:text-textMain'
          }`}>Preview</button>
        <button onClick={() => setActiveTab('code')}
          className={`rounded-[14px] px-5 py-2.5 font-brand text-xs font-black uppercase tracking-wider transition-all duration-200 ${
            activeTab === 'code' ? 'bg-white text-brand shadow-sm' : 'text-textSoft hover:text-textMain'
          }`}>Code</button>
      </div>

      {/* Toolbar */}
      <div className="flex flex-wrap items-center gap-2">
        <button onClick={() => addItem(null)}
          className="inline-flex items-center gap-1 rounded-lg bg-brand px-3 py-1.5 text-[10px] font-black text-white uppercase tracking-wider hover:bg-brand/90 transition-all shadow-sm">
          <FiPlus size={12} /> Add Item
        </button>
        <button onClick={() => addSeparator(null)}
          className="inline-flex items-center gap-1 rounded-lg bg-surfaceSoft px-3 py-1.5 text-[10px] font-black text-textSoft uppercase tracking-wider hover:bg-surfaceSoft/80 transition-all">
          Add Separator
        </button>
        <span className="text-[10px] text-textFaint">{menuItems.length} root items</span>
        <div className="flex items-center gap-1.5 ml-auto">
          <span className="text-[10px] font-bold text-textFaint uppercase">Font:</span>
          {['text-xs', 'text-sm', 'text-base'].map(s => (
            <button key={s} onClick={() => setFontSize(s)}
              className={`rounded-md px-2 py-1 text-[10px] font-bold uppercase tracking-wider transition-all ${
                fontSize === s ? 'bg-brand text-white' : 'bg-surfaceSoft text-textFaint'
              }`}>{s === 'text-xs' ? 'XS' : s === 'text-sm' ? 'SM' : 'MD'}</button>
          ))}
          <div className="w-px h-4 bg-borderLight mx-1" />
          <button onClick={() => setBold(v => !v)}
            className={`rounded-md px-2 py-1 text-[10px] font-bold uppercase tracking-wider transition-all ${bold ? 'bg-brand text-white' : 'bg-surfaceSoft text-textFaint'}`}>B</button>
          <button onClick={() => setItalic(v => !v)}
            className={`rounded-md px-2 py-1 text-[10px] font-bold italic uppercase tracking-wider transition-all ${italic ? 'bg-brand text-white' : 'bg-surfaceSoft text-textFaint'}`}>I</button>
        </div>
      </div>

      <div className="flex flex-col lg:flex-row gap-4">
        {/* Tree editor */}
        <div className="lg:w-96 shrink-0 rounded-xl border border-borderLight bg-surface/40 dark:bg-white/[0.03] p-3 max-h-96 overflow-x-hidden overflow-y-auto">
          <h3 className="text-[10px] font-black text-textSoft uppercase tracking-wider mb-2">Menu Structure</h3>
          {renderTree(menuItems)}
          {menuItems.length === 0 && (
            <p className="text-[10px] text-textFaint italic">No items. Click "Add Item" to start.</p>
          )}
        </div>

        {/* Content */}
        <div className="flex-1 min-w-0">
          {activeTab === 'preview' ? (
            <div className="rounded-xl border border-borderLight p-6 min-h-[200px] flex items-start">
              <DropdownMenu
                trigger={<button className="btn-primary inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-brand text-white text-xs font-black uppercase tracking-wider shadow-sm hover:bg-brandDark transition-all">Open Menu ▾</button>}
                items={dropdownItems}
                fontSize={fontSize}
                bold={bold}
                italic={italic}
              />
            </div>
          ) : (
            <div className="rounded-xl border border-borderLight overflow-hidden">
              <CodeBlock code={generateCode()} language="jsx" />
            </div>
          )}
        </div>
      </div>
    </div>
  )
}

export default DropdownMenuBuilder
