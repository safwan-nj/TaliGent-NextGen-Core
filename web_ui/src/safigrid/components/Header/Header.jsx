import { useState } from 'react'
import { CodeBlock } from '../CodeBlock'
import DropdownMenu from '../Form/DropdownMenu'
import { useTheme } from '../../context/ThemeContext'
import {
  FiBell, FiSearch, FiUser, FiSettings, FiMenu, FiPlus,
  FiGrid, FiDownload, FiShare2, FiStar, FiSun, FiMoon,
  FiChevronDown, FiHome, FiMail, FiCalendar, FiBarChart2
} from 'react-icons/fi'

const presets = [
  { id: 'left', label: 'Left Aligned', icon: '⊞' },
  { id: 'center', label: 'Centered', icon: '⊟' },
  { id: 'right', label: 'Right Aligned', icon: '⊞' },
  { id: 'dropdowns', label: 'With Dropdowns', icon: '▤' },
  { id: 'icons', label: 'Icons Only', icon: '⊙' },
  { id: 'minimal', label: 'Minimal', icon: '—' },
  { id: 'glass', label: 'Glass Header', icon: '◇' },
]

const codeMap = {
  left: `<header className="flex items-center justify-between px-6 py-4 bg-surface border-b border-borderLight shadow-sm">
  <div>
    <h1 className="font-brand text-xl font-black text-textMain">Dashboard</h1>
    <p className="font-brand text-xs text-textSoft">Welcome back, User</p>
  </div>
  <div className="flex items-center gap-2">
    <button className="flex h-9 w-9 items-center justify-center rounded-xl text-textFaint hover:bg-surfaceSoft hover:text-textMain transition-all">
      <FiSearch size={16} />
    </button>
    <button className="flex h-9 w-9 items-center justify-center rounded-xl text-textFaint hover:bg-surfaceSoft hover:text-textMain transition-all">
      <FiBell size={16} />
    </button>
    <div className="ml-2 flex h-9 w-9 items-center justify-center rounded-xl bg-brand text-white text-sm font-black">U</div>
  </div>
</header>`,

  center: `<header className="flex flex-col items-center px-6 py-5 bg-surface border-b border-borderLight shadow-sm">
  <h1 className="font-brand text-2xl font-black text-textMain text-center">Dashboard</h1>
  <p className="font-brand text-sm text-textSoft text-center mt-1">Monitor your key metrics</p>
  <div className="flex items-center gap-2 mt-3">
    <span className="font-brand text-xs font-bold text-textFaint bg-surfaceSoft px-3 py-1.5 rounded-xl">Today</span>
    <span className="font-brand text-xs font-bold text-textFaint">|</span>
    <span className="font-brand text-xs font-bold text-brand bg-brand/10 px-3 py-1.5 rounded-xl">This Week</span>
  </div>
</header>`,

  right: `<header className="flex items-center justify-between px-6 py-4 bg-surface border-b border-borderLight shadow-sm">
  <div className="flex items-center gap-2">
    <button className="flex h-9 w-9 items-center justify-center rounded-xl text-textFaint hover:bg-surfaceSoft hover:text-textMain transition-all">
      <FiMenu size={16} />
    </button>
    <span className="font-brand text-xs font-bold text-textFaint bg-surfaceSoft px-3 py-1.5 rounded-xl hidden sm:inline-flex items-center gap-1">
      <FiHome size={12} /> Overview
    </span>
  </div>
  <h1 className="font-brand text-xl font-black text-textMain">Dashboard</h1>
</header>`,

  dropdowns: `<header className="flex items-center justify-between px-6 py-4 bg-surface border-b border-borderLight shadow-sm">
  <div className="flex items-center gap-3">
    <DropdownMenu trigger={
      <button className="inline-flex items-center gap-2 rounded-xl px-4 py-2 text-sm font-black text-textMain bg-surfaceSoft hover:bg-gray-200 transition-all">
        Project Alpha <FiChevronDown size={14} />
      </button>
    } items={[
      { label: 'Project Alpha' },
      { label: 'Project Beta' },
      { separator: true },
      { label: 'New Project', icon: <FiPlus size={14} /> },
    ]} />
    <DropdownMenu trigger={
      <button className="inline-flex items-center gap-2 rounded-xl px-4 py-2 text-xs font-black text-textFaint hover:bg-surfaceSoft transition-all">
        Last 30 Days <FiChevronDown size={12} />
      </button>
    } items={[
      { label: 'Today' },
      { label: 'Last 7 Days' },
      { label: 'Last 30 Days' },
      { label: 'Custom Range' },
    ]} />
  </div>
  <div className="flex items-center gap-2">
    <button className="flex h-9 w-9 items-center justify-center rounded-xl bg-brand text-white transition-all hover:bg-brandDark">
      <FiPlus size={16} />
    </button>
    <button className="flex h-9 w-9 items-center justify-center rounded-xl text-textFaint hover:bg-surfaceSoft hover:text-textMain transition-all">
      <FiDownload size={16} />
    </button>
  </div>
</header>`,

  icons: `<header className="flex items-center justify-between px-6 py-4 bg-surface border-b border-borderLight shadow-sm">
  <div className="flex items-center gap-1">
    <button className="flex h-10 w-10 items-center justify-center rounded-xl text-textFaint hover:bg-surfaceSoft hover:text-brand transition-all" title="Home">
      <FiHome size={18} />
    </button>
    <button className="flex h-10 w-10 items-center justify-center rounded-xl text-textFaint hover:bg-surfaceSoft hover:text-brand transition-all" title="Search">
      <FiSearch size={18} />
    </button>
    <button className="flex h-10 w-10 items-center justify-center rounded-xl text-textFaint hover:bg-surfaceSoft hover:text-brand transition-all" title="Calendar">
      <FiCalendar size={18} />
    </button>
    <button className="flex h-10 w-10 items-center justify-center rounded-xl text-textFaint hover:bg-surfaceSoft hover:text-brand transition-all" title="Analytics">
      <FiBarChart2 size={18} />
    </button>
  </div>
  <div className="flex items-center gap-1">
    <button className="flex h-10 w-10 items-center justify-center rounded-xl text-textFaint hover:bg-surfaceSoft hover:text-brand transition-all" title="Notifications">
      <FiBell size={18} />
    </button>
    <button className="flex h-10 w-10 items-center justify-center rounded-xl text-textFaint hover:bg-surfaceSoft hover:text-brand transition-all" title="Settings">
      <FiSettings size={18} />
    </button>
    <div className="ml-1 flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-brand to-brandDark text-white text-sm font-black cursor-pointer" title="Profile">U</div>
  </div>
</header>`,

  minimal: `<header className="flex items-center justify-between px-6 py-3 bg-transparent border-b border-borderLight/50">
  <h1 className="font-brand text-lg font-black text-textMain">Dashboard</h1>
  <span className="font-brand text-xs font-bold text-textFaint">Updated 2m ago</span>
</header>`,

  glass: `<header className="flex items-center justify-between px-6 py-5 mx-2 my-2 rounded-glass border border-white/60 shadow-glassLg backdrop-blur-2xl dark:border-white/[0.08]"
  style={{ background: 'linear-gradient(135deg, rgba(255,255,255,0.55), rgba(255,255,255,0.35))' }}>
  <div>
    <h1 className="font-brand text-xl font-black text-textMain">Dashboard</h1>
    <p className="font-brand text-xs text-textSoft">Welcome back, User</p>
  </div>
  <div className="flex items-center gap-2">
    <button className="flex h-9 w-9 items-center justify-center rounded-xl bg-white/50 text-textFaint hover:bg-white/80 hover:text-textMain backdrop-blur-sm transition-all">
      <FiBell size={16} />
    </button>
    <button className="flex h-9 w-9 items-center justify-center rounded-xl bg-brand text-white transition-all hover:bg-brandDark">
      <FiPlus size={16} />
    </button>
  </div>
</header>`,
}

function HeaderPreview({ presetId }) {
  const { dark } = useTheme()
  switch (presetId) {
    case 'left':
      return (
        <header className="flex items-center justify-between px-6 py-4 bg-surface border-b border-borderLight shadow-sm rounded-glassSm">
          <div>
            <h1 className="font-brand text-xl font-black text-textMain">Dashboard</h1>
            <p className="font-brand text-xs text-textSoft">Welcome back, User</p>
          </div>
          <div className="flex items-center gap-2">
            <button className="flex h-9 w-9 items-center justify-center rounded-xl text-textFaint hover:bg-surfaceSoft hover:text-textMain transition-all"><FiSearch size={16} /></button>
            <button className="flex h-9 w-9 items-center justify-center rounded-xl text-textFaint hover:bg-surfaceSoft hover:text-textMain transition-all"><FiBell size={16} /></button>
            <div className="ml-2 flex h-9 w-9 items-center justify-center rounded-xl bg-brand text-white text-sm font-black">U</div>
          </div>
        </header>
      )
    case 'center':
      return (
        <header className="flex flex-col items-center px-6 py-5 bg-surface border-b border-borderLight shadow-sm rounded-glassSm">
          <h1 className="font-brand text-2xl font-black text-textMain text-center">Dashboard</h1>
          <p className="font-brand text-sm text-textSoft text-center mt-1">Monitor your key metrics</p>
          <div className="flex items-center gap-2 mt-3">
            <span className="font-brand text-xs font-bold text-textFaint bg-surfaceSoft px-3 py-1.5 rounded-xl">Today</span>
            <span className="font-brand text-xs font-bold text-textFaint">|</span>
            <span className="font-brand text-xs font-bold text-brand bg-brand/10 px-3 py-1.5 rounded-xl">This Week</span>
          </div>
        </header>
      )
    case 'right':
      return (
        <header className="flex items-center justify-between px-6 py-4 bg-surface border-b border-borderLight shadow-sm rounded-glassSm">
          <div className="flex items-center gap-2">
            <button className="flex h-9 w-9 items-center justify-center rounded-xl text-textFaint hover:bg-surfaceSoft hover:text-textMain transition-all"><FiMenu size={16} /></button>
            <span className="font-brand text-xs font-bold text-textFaint bg-surfaceSoft px-3 py-1.5 rounded-xl hidden sm:inline-flex items-center gap-1"><FiHome size={12} /> Overview</span>
          </div>
          <h1 className="font-brand text-xl font-black text-textMain">Dashboard</h1>
        </header>
      )
    case 'dropdowns':
      return (
        <header className="flex items-center justify-between px-6 py-4 bg-surface border-b border-borderLight shadow-sm rounded-glassSm">
          <div className="flex items-center gap-3">
            <DropdownMenu trigger={
              <button className="inline-flex items-center gap-2 rounded-xl px-4 py-2 text-sm font-black text-textMain bg-surfaceSoft transition-all hover:bg-gray-200">
                Project Alpha <FiChevronDown size={14} />
              </button>
            } items={[
              { label: 'Project Alpha' }, { label: 'Project Beta' },
              { separator: true }, { label: 'New Project', icon: <FiPlus size={14} /> },
            ]} />
            <DropdownMenu trigger={
              <button className="inline-flex items-center gap-2 rounded-xl px-4 py-2 text-xs font-black text-textFaint transition-all hover:bg-surfaceSoft">
                Last 30 Days <FiChevronDown size={12} />
              </button>
            } items={[
              { label: 'Today' }, { label: 'Last 7 Days' },
              { label: 'Last 30 Days' }, { label: 'Custom Range' },
            ]} />
          </div>
          <div className="flex items-center gap-2">
            <button className="flex h-9 w-9 items-center justify-center rounded-xl bg-brand text-white transition-all hover:bg-brandDark"><FiPlus size={16} /></button>
            <button className="flex h-9 w-9 items-center justify-center rounded-xl text-textFaint hover:bg-surfaceSoft hover:text-textMain transition-all"><FiDownload size={16} /></button>
          </div>
        </header>
      )
    case 'icons':
      return (
        <header className="flex items-center justify-between px-6 py-4 bg-surface border-b border-borderLight shadow-sm rounded-glassSm">
          <div className="flex items-center gap-1">
            <button className="flex h-10 w-10 items-center justify-center rounded-xl text-textFaint hover:bg-surfaceSoft hover:text-brand transition-all" title="Home"><FiHome size={18} /></button>
            <button className="flex h-10 w-10 items-center justify-center rounded-xl text-textFaint hover:bg-surfaceSoft hover:text-brand transition-all" title="Search"><FiSearch size={18} /></button>
            <button className="flex h-10 w-10 items-center justify-center rounded-xl text-textFaint hover:bg-surfaceSoft hover:text-brand transition-all" title="Calendar"><FiCalendar size={18} /></button>
            <button className="flex h-10 w-10 items-center justify-center rounded-xl text-textFaint hover:bg-surfaceSoft hover:text-brand transition-all" title="Analytics"><FiBarChart2 size={18} /></button>
          </div>
          <div className="flex items-center gap-1">
            <button className="flex h-10 w-10 items-center justify-center rounded-xl text-textFaint hover:bg-surfaceSoft hover:text-brand transition-all" title="Notifications"><FiBell size={18} /></button>
            <button className="flex h-10 w-10 items-center justify-center rounded-xl text-textFaint hover:bg-surfaceSoft hover:text-brand transition-all" title="Settings"><FiSettings size={18} /></button>
            <div className="ml-1 flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-brand to-brandDark text-white text-sm font-black cursor-pointer" title="Profile">U</div>
          </div>
        </header>
      )
    case 'minimal':
      return (
        <header className="flex items-center justify-between px-6 py-3 bg-transparent border-b border-borderLight/50 rounded-glassSm">
          <h1 className="font-brand text-lg font-black text-textMain">Dashboard</h1>
          <span className="font-brand text-xs font-bold text-textFaint">Updated 2m ago</span>
        </header>
      )
    case 'glass':
      return (
        <header className={`flex items-center justify-between px-6 py-5 mx-2 my-2 rounded-glass border shadow-glassLg backdrop-blur-2xl ${dark ? 'border-white/[0.08]' : 'border-white/60'}`}
          style={{ background: dark
            ? 'linear-gradient(135deg, rgba(30,41,59,0.65), rgba(30,41,59,0.45))'
            : 'linear-gradient(135deg, rgba(255,255,255,0.55), rgba(255,255,255,0.35))' }}>
          <div>
            <h1 className="font-brand text-xl font-black text-textMain">Dashboard</h1>
            <p className="font-brand text-xs text-textSoft">Welcome back, User</p>
          </div>
          <div className="flex items-center gap-2">
            <button className="flex h-9 w-9 items-center justify-center rounded-xl bg-white/50 text-textFaint hover:bg-white/80 hover:text-textMain backdrop-blur-sm transition-all"><FiBell size={16} /></button>
            <button className="flex h-9 w-9 items-center justify-center rounded-xl bg-brand text-white transition-all hover:bg-brandDark"><FiPlus size={16} /></button>
          </div>
        </header>
      )
    default:
      return null
  }
}

const HeaderShowcase = () => {
  const [activePreset, setActivePreset] = useState('left')
  const [activeTab, setActiveTab] = useState('preview')

  return (
    <div className="space-y-5">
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
        <div className="space-y-5">
          <div className="flex flex-wrap gap-2">
            {presets.map(p => (
              <button key={p.id} onClick={() => setActivePreset(p.id)}
                className={`inline-flex items-center gap-2 rounded-xl px-4 py-2 text-xs font-black uppercase tracking-wider transition-all ${
                  activePreset === p.id
                    ? 'bg-brand text-white shadow-sm'
                    : 'bg-surfaceSoft text-textFaint hover:text-brand hover:bg-brand/10'
                }`}>
                <span>{p.icon}</span> {p.label}
              </button>
            ))}
          </div>

          <div className="rounded-glassSm border border-borderLight bg-surface shadow-panel">
            <HeaderPreview presetId={activePreset} />
          </div>
        </div>
      ) : (
        <div className="animate-fade-in">
          <h3 className="mb-3 font-brand text-xs font-black uppercase tracking-wider text-textSoft">Generated Code</h3>
          <CodeBlock code={codeMap[activePreset] || ''} />
        </div>
      )}
    </div>
  )
}

export default HeaderShowcase
