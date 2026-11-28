import { useState } from 'react'
import { BottomNav, PullToRefresh, MobileCard, GlassContainer, Button, ComponentShowcase, toast } from '../components'
import { FiHome, FiSearch, FiBell, FiUser, FiFolder, FiShare2, FiDownload, FiCopy, FiFileText } from 'react-icons/fi'

function FiGridListIcon() {
  return <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><rect x="3" y="3" width="7" height="7"/><rect x="14" y="3" width="7" height="7"/><rect x="3" y="14" width="7" height="7"/><rect x="14" y="14" width="7" height="7"/></svg>
}
function FiBarChartAltIcon() {
  return <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><rect x="4" y="14" width="4" height="6"/><rect x="10" y="8" width="4" height="12"/><rect x="16" y="2" width="4" height="18"/></svg>
}

const navItems = [
  { icon: <FiHome size={18} />, label: 'Home' },
  { icon: <FiFileText size={18} />, label: 'Forms' },
  { icon: <FiGridListIcon />, label: 'Grid' },
  { icon: <FiBarChartAltIcon />, label: 'Charts' },
]

const codeBottomNav = `import { BottomNav } from './components/Mobile'

const AppBottomNav = () => {
  const [active, setActive] = useState(0)

  return (
    <BottomNav
      items={[
        { icon: <FiHome size={18} />, label: 'Home' },
        { icon: <FiSearch size={18} />, label: 'Search' },
        { icon: <FiBell size={18} />, label: 'Alerts' },
        { icon: <FiUser size={18} />, label: 'Profile' },
      ]}
      activeIndex={active}
      onChange={setActive}
    />
  )
}

// Props: items ({ icon, label }[]), activeIndex, onChange, className`

const codeMobileCard = `import { MobileCard } from './components/Mobile'

const AppCards = () => {
  return (
    <div className="flex flex-col gap-3">
      <MobileCard
        icon={<FiFolder size={20} />}
        title="Documents"
        subtitle="12 files, 45 MB"
        onClick={() => console.log('open')}
      />
      <MobileCard
        icon={<FiMail size={20} />}
        title="Messages"
        subtitle="3 unread"
        badge="3"
        onClick={() => console.log('open')}
      />
    </div>
  )
}

// Props: icon, title, subtitle, badge, children, onClick, className`

const codePullToRefresh = `import { PullToRefresh } from './components/Mobile'

const RefreshableList = () => {
  const [items, setItems] = useState([1, 2, 3])

  const handleRefresh = async () => {
    await new Promise(r => setTimeout(r, 1500))
    setItems(prev => [Math.random(), ...prev])
  }

  return (
    <div style={{ maxHeight: 300 }}>
      <PullToRefresh onRefresh={handleRefresh}>
        <div className="space-y-2 p-4">
          {items.map((item, i) => (
            <div key={i} className="p-3 rounded-xl bg-white/60">
              Item {i + 1}: {item}
            </div>
          ))}
        </div>
      </PullToRefresh>
    </div>
  )
}

// Props: onRefresh, children, className, pullThreshold (default: 80)`

const codeStatusBar = `function StatusBar({ variant = 'light', time = '9:41', battery = 85, signal = 4, className }) {
  const isDark = variant === 'dark'
  const textColor = isDark ? 'text-white' : 'text-textMain'
  const barColor = isDark ? 'bg-white' : 'bg-brand'
  const bgStyle = isDark
    ? { background: 'rgba(0,0,0,0.35)' }
    : { background: 'rgba(255,255,255,0.9)' }

  return (
    <div className={\`flex items-center justify-between px-4 py-2 rounded-xl \${className}\`}
      style={bgStyle}>
      <span className={\`font-brand text-xs font-black \${textColor}\`}>{time}</span>
      <div className="flex items-center gap-1.5">
        <div className="flex items-end gap-0.5">
          {[1,2,3,4].slice(0, signal).map(i => (
            <div key={i} className={\`w-1 rounded-sm \${barColor}\`}
              style={{ height: 4 + i * 2 }} />
          ))}
        </div>
        <div className={\`flex h-3 w-6 items-center rounded-sm border p-px \${isDark ? 'border-white/40' : 'border-textFaint/40'}\`}>
          <div className={\`h-full rounded-[1px] \${isDark ? 'bg-white' : 'bg-textMain'}\`}
            style={{ width: \`\${battery}%\` }} />
        </div>
      </div>
    </div>
  )
}

// Props: variant ('light' | 'dark'), time, battery (0-100), signal (0-4), className`

const codeEmptyState = `import { EmptyState } from './components/Mobile'

<EmptyState
  icon={<FiFolder size={48} />}
  title="No Files Yet"
  subtitle="Tap + to upload your first document"
  action={{ label: 'Upload', onClick: handleUpload }}
/>

// Props: icon, title, subtitle, action ({ label, onClick }), className`

const codeActionSheet = `import { ActionSheet } from './components/Mobile'

<ActionSheet
  open={open}
  onClose={() => setOpen(false)}
  title="Choose Action"
  actions={[
    { label: 'Share', icon: <FiShare2 />, onClick: handleShare },
    { label: 'Download', icon: <FiDownload />, onClick: handleDownload },
    { label: 'Delete', icon: <FiTrash2 />, variant: 'danger', onClick: handleDelete },
  ]}
/>

// Props: open, onClose, title, actions ({ label, icon, variant?, onClick }[]), className`

const codeHamburger = `// Animated hamburger that morphs to X
function HamburgerButton({ open, onToggle, size = 'md', variant = 'default' }) {
  const sizeMap = { sm: 'h-3 w-3', md: 'h-4 w-4', lg: 'h-6 w-6' }
  const barHeight = { sm: 'h-0.5', md: 'h-0.5', lg: 'h-1' }

  return (
    <button onClick={onToggle}>
      <div className={\`flex flex-col gap-1.5 \${sizeMap[size]}\`}>
        <span className={\`block rounded-full bg-textMain transition-all \${barHeight[size]}
          \${open ? 'rotate-45 translate-y-2' : ''}\`} />
        <span className={\`block rounded-full bg-textMain transition-all \${barHeight[size]}
          \${open ? 'opacity-0 scale-0' : ''}\`} />
        <span className={\`block rounded-full bg-textMain transition-all \${barHeight[size]}
          \${open ? '-rotate-45 -translate-y-2' : ''}\`} />
      </div>
    </button>
  )
}`

const MobilePage = () => {
  const [bottomNavIdx, setBottomNavIdx] = useState(0)
  const [actionSheetOpen, setActionSheetOpen] = useState(false)
  const [hamburgerOpen, setHamburgerOpen] = useState(false)
  const [hamburgerOpen2, setHamburgerOpen2] = useState(false)

  return (
    <>
      <ComponentShowcase title="Bottom Navigation" description="Glass-morphic bottom navigation bar with active pill indicator. Supports any number of items with icons and labels." code={codeBottomNav}>
        <div className="max-w-sm mx-auto">
          <BottomNav items={navItems} activeIndex={bottomNavIdx} onChange={setBottomNavIdx} />
        </div>
      </ComponentShowcase>

      <ComponentShowcase title="Mobile Cards" description="Tappable mobile cards with icon, title, subtitle, and chevron indicator. Support children for extended content." code={codeMobileCard}>
        <div className="max-w-sm mx-auto flex flex-col gap-3">
          <MobileCard icon={<span className="text-brand font-black text-lg">📁</span>} title="Documents" subtitle="12 files, 45 MB" onClick={() => toast.info('Opening Documents')} />
          <MobileCard icon={<span className="text-brandIndigo font-black text-lg">📊</span>} title="Reports" subtitle="Last updated 2h ago" onClick={() => toast.info('Opening Reports')} />
          <MobileCard icon={<span className="text-brandTeal font-black text-lg">⚙</span>} title="Settings" subtitle="Configure preferences" onClick={() => toast.info('Opening Settings')} />
        </div>
      </ComponentShowcase>

      <ComponentShowcase title="Pull to Refresh" description="Touch gesture handler for pull-to-refresh. Drag down within the container and release to trigger refresh with spinner feedback." code={codePullToRefresh}>
        <div className="max-w-sm mx-auto">
          <div className="rounded-glass border border-borderLight bg-surface overflow-hidden shadow-panel" style={{ height: 260 }}>
            <PullToRefresh onRefresh={() => new Promise(resolve => setTimeout(resolve, 1500))}>
              <div className="space-y-3 p-4 overflow-y-auto" style={{ height: 260 }}>
                {[1, 2, 3, 4].map(i => (
                  <div key={i} className="flex items-center gap-3 rounded-glassSm bg-surface/60 px-3 py-2.5 backdrop-blur-sm border border-borderLight/50">
                    <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-brand/15 font-black text-brand text-xs">{i}</div>
                    <span className="font-brand text-sm font-bold text-textMain">Item {i}</span>
                  </div>
                ))}
              </div>
            </PullToRefresh>
          </div>
        </div>
      </ComponentShowcase>

      <ComponentShowcase title="Status Bar" description="Mobile status bar showing time, signal strength, and battery level. Light and dark variants." code={codeStatusBar}>
        <div className="max-w-sm mx-auto flex flex-col gap-4">
          <GlassContainer variant="light" className="p-0 overflow-hidden rounded-glassSm">
            <div className="flex items-center justify-between px-4 py-2 bg-white/90 backdrop-blur-xl">
              <span className="font-brand text-xs font-black text-textMain">9:41</span>
              <div className="flex items-center gap-1.5">
                <div className="flex items-end gap-0.5">{[1,2,3,4].map(i => <div key={i} className="w-1 bg-brand rounded-sm" style={{ height: 4 + i * 2 }} />)}</div>
                <div className="flex h-3 w-6 items-center rounded-sm border border-textFaint/40 p-px">
                  <div className="h-full w-4/5 rounded-[1px] bg-textMain" />
                </div>
              </div>
            </div>
          </GlassContainer>
          <GlassContainer variant="dark" className="p-0 overflow-hidden rounded-glassSm">
            <div className="flex items-center justify-between px-4 py-2" style={{ background: 'rgba(0,0,0,0.35)' }}>
              <span className="font-brand text-xs font-black text-white text-shadow-sm">9:41</span>
              <div className="flex items-center gap-1.5">
                <div className="flex items-end gap-0.5">{[1,2,3,4].map(i => <div key={i} className="w-1 bg-white rounded-sm" style={{ height: 4 + i * 2 }} />)}</div>
                <div className="flex h-3 w-6 items-center rounded-sm border border-white/40 p-px">
                  <div className="h-full w-4/5 rounded-[1px] bg-white" />
                </div>
              </div>
            </div>
          </GlassContainer>
        </div>
      </ComponentShowcase>

      <ComponentShowcase title="Hamburger Button" description="Animated hamburger menu button that morphs into an X when toggled. Multiple size and style variants." code={codeHamburger}>
        <div className="max-w-sm mx-auto grid gap-4 md:grid-cols-2">
          <div className="rounded-glass border border-borderLight bg-surface p-6 shadow-panel flex flex-col items-center gap-4">
            <p className="font-brand text-[10px] font-black uppercase tracking-wider text-textFaint">Animated</p>
            <div className="flex gap-4">
              <button onClick={() => setHamburgerOpen(!hamburgerOpen)}
                className="flex h-12 w-12 items-center justify-center rounded-xl bg-surfaceSoft hover:bg-brand/10 transition-colors">
                <div className="flex flex-col gap-1.5 w-5">
                  <span className={`block h-0.5 rounded-full bg-textMain transition-all duration-300 ${hamburgerOpen ? 'rotate-45 translate-y-2' : ''}`} />
                  <span className={`block h-0.5 rounded-full bg-textMain transition-all duration-300 ${hamburgerOpen ? 'opacity-0 scale-0' : ''}`} />
                  <span className={`block h-0.5 rounded-full bg-textMain transition-all duration-300 ${hamburgerOpen ? '-rotate-45 -translate-y-2' : ''}`} />
                </div>
              </button>
              <button onClick={() => setHamburgerOpen2(!hamburgerOpen2)}
                className="flex h-12 w-12 items-center justify-center rounded-xl bg-brand/10 hover:bg-brand/20 transition-colors">
                <div className="flex flex-col gap-1.5 w-5">
                  <span className={`block h-0.5 rounded-full bg-brand transition-all duration-300 ${hamburgerOpen2 ? 'rotate-45 translate-y-2' : ''}`} />
                  <span className={`block h-0.5 rounded-full bg-brand transition-all duration-300 ${hamburgerOpen2 ? 'opacity-0 scale-0' : ''}`} />
                  <span className={`block h-0.5 rounded-full bg-brand transition-all duration-300 ${hamburgerOpen2 ? '-rotate-45 -translate-y-2' : ''}`} />
                </div>
              </button>
            </div>
          </div>
          <div className="rounded-glass border border-borderLight bg-surface p-6 shadow-panel flex flex-col items-center gap-4">
            <p className="font-brand text-[10px] font-black uppercase tracking-wider text-textFaint">Style Variants</p>
            <div className="flex gap-3">
              <button className="flex h-10 w-10 items-center justify-center rounded-lg bg-brand text-white">
                <div className="flex flex-col gap-1 w-4">
                  <span className="block h-0.5 rounded-full bg-white" />
                  <span className="block h-0.5 rounded-full bg-white" />
                  <span className="block h-0.5 rounded-full bg-white" />
                </div>
              </button>
              <button className="flex h-10 w-10 items-center justify-center rounded-lg border border-borderLight bg-surface">
                <div className="flex flex-col gap-1 w-4">
                  <span className="block h-0.5 rounded-full bg-textMain" />
                  <span className="block h-0.5 rounded-full bg-textMain w-2/3 ml-auto" />
                  <span className="block h-0.5 rounded-full bg-textMain" />
                </div>
              </button>
              <button className="flex h-10 w-10 items-center justify-center rounded-lg bg-surfaceSoft">
                <div className="flex flex-col gap-1.5 w-4">
                  <span className="block h-0.5 rounded-full bg-textFaint" />
                  <span className="block h-0.5 rounded-full bg-textFaint" />
                  <span className="block h-0.5 rounded-full bg-textFaint" />
                </div>
              </button>
            </div>
            <div className="flex gap-3">
              <button className="flex h-8 w-8 items-center justify-center rounded-md bg-surfaceSoft">
                <div className="flex flex-col gap-1 w-3">
                  <span className="block h-0.5 rounded-full bg-textMain" />
                  <span className="block h-0.5 rounded-full bg-textMain" />
                  <span className="block h-0.5 rounded-full bg-textMain" />
                </div>
              </button>
              <button className="flex h-14 w-14 items-center justify-center rounded-xl bg-brand/10">
                <div className="flex flex-col gap-2 w-6">
                  <span className="block h-0.5 rounded-full bg-brand" />
                  <span className="block h-0.5 rounded-full bg-brand" />
                  <span className="block h-0.5 rounded-full bg-brand" />
                </div>
              </button>
            </div>
          </div>
        </div>
      </ComponentShowcase>

      <ComponentShowcase title="Empty State" description="Empty state component with icon, title, subtitle, and optional CTA action button." code={codeEmptyState}>
        <div className="max-w-sm mx-auto grid gap-4 md:grid-cols-2">
          <div className="rounded-glass border border-borderLight bg-surface p-6 shadow-panel flex flex-col items-center text-center">
            <div className="mb-4 flex h-16 w-16 items-center justify-center rounded-full bg-brand/10">
              <FiFolder size={28} className="text-brand" />
            </div>
            <h3 className="font-brand text-sm font-black text-textMain">No Files Yet</h3>
            <p className="font-brand text-xs text-textSoft mt-1 mb-4">Tap + to upload your first document</p>
            <button className="btn-primary text-xs px-4 py-2">Upload File</button>
          </div>
          <div className="rounded-glass border border-borderLight bg-surface p-6 shadow-panel flex flex-col items-center text-center">
            <div className="mb-4 flex h-16 w-16 items-center justify-center rounded-full bg-surfaceSoft">
              <FiSearch size={28} className="text-textFaint" />
            </div>
            <h3 className="font-brand text-sm font-black text-textMain">No Results</h3>
            <p className="font-brand text-xs text-textSoft mt-1">Try adjusting your search terms</p>
          </div>
        </div>
      </ComponentShowcase>

      <ComponentShowcase title="Action Sheet" description="Bottom sheet with action buttons, title, and cancel. Slides up from the bottom with backdrop blur." code={codeActionSheet}>
        <div className="max-w-sm mx-auto">
          <Button onClick={() => setActionSheetOpen(true)}>Open Action Sheet</Button>
          {actionSheetOpen && (
            <div className="fixed inset-0 z-50 flex items-end">
              <div className="absolute inset-0 bg-black/40 backdrop-blur-sm" onClick={() => setActionSheetOpen(false)} />
              <div className="relative w-full rounded-t-[24px] bg-surface border-t border-borderLight shadow-2xl animate-slide-in-up">
                <div className="mx-auto my-3 h-1 w-10 rounded-full bg-textFaint/30" />
                <h3 className="px-5 pb-3 font-brand text-base font-black text-textMain text-center">Choose Action</h3>
                <div className="border-t border-borderLight/50">
                  {[
                    { icon: <FiShare2 size={18} />, label: 'Share', color: 'text-brand' },
                    { icon: <FiDownload size={18} />, label: 'Download', color: 'text-brand' },
                    { icon: <FiCopy size={18} />, label: 'Copy Link', color: 'text-brand' },
                  ].map((a, i) => (
                    <button key={i} onClick={() => { toast.info(a.label); setActionSheetOpen(false) }}
                      className="flex w-full items-center gap-3 px-5 py-3.5 text-left transition-colors hover:bg-surfaceSoft">
                      <span className={a.color}>{a.icon}</span>
                      <span className="font-brand text-sm font-bold text-textMain">{a.label}</span>
                    </button>
                  ))}
                </div>
                <div className="border-t border-borderLight p-2">
                  <button onClick={() => setActionSheetOpen(false)}
                    className="flex w-full items-center justify-center rounded-xl bg-surfaceSoft px-5 py-3 font-brand text-sm font-black text-textMain transition-colors hover:bg-surfaceSoft/80">
                    Cancel
                  </button>
                </div>
              </div>
            </div>
          )}
        </div>
      </ComponentShowcase>
    </>
  )
}

export default MobilePage


