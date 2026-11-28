import { Tabs, Menu, Breadcrumb, ComponentShowcase, toast } from '../components'

const codeNavTabsPill = `import { Tabs } from './components/Navigation'

const TabsPillExample = () => {
  return (
    <Tabs tabs={[
      { label: 'Overview', content: <div className="p-4 font-brand text-sm text-textSoft">General info and key metrics.</div> },
      { label: 'Details', content: <div className="p-4 font-brand text-sm text-textSoft">Detailed breakdown of statistics.</div> },
      { label: 'Settings', content: <div className="p-4 font-brand text-sm text-textSoft">Configure your preferences.</div> },
    ]} />
  )
}`

const codeNavTabsRibbon = `import { Tabs } from './components/Navigation'

const TabsRibbonExample = () => {
  return (
    <Tabs
      variant="ribbon"
      tabs={[
        { label: 'General', icon: '⚙', content: <div className="p-1 font-brand text-sm text-textSoft">General behavior and defaults.</div> },
        { label: 'Layout', icon: '▦', content: <div className="p-1 font-brand text-sm text-textSoft">Spacing, structure, and layout rules.</div> },
        { label: 'Actions', icon: '➤', content: <div className="p-1 font-brand text-sm text-textSoft">Action controls and event hooks.</div> },
      ]}
    />
  )
}`

const codeNavMenu = `import { Menu } from './components/Navigation'

const NestedMenuExample = () => {
  return (
    <div className="rounded-glass border border-borderLight bg-surface p-2 shadow-panel">
      <Menu items={[
        { label: 'Dashboard', icon: '⌂' },
        { label: 'Components', icon: '◻', children: [
          { label: 'Data Grid', onClick: () => {} },
          { label: 'Charts', onClick: () => {} },
          { label: 'Forms', onClick: () => {} },
        ]},
        { label: 'Settings', icon: '⚙', onClick: () => {} },
      ]} />
    </div>
  )
}`

const codeNavBreadcrumb = `import { Breadcrumb } from './components/Navigation'

const BreadcrumbExample = () => {
  return (
    <div className="rounded-glass border border-borderLight bg-surface p-4 shadow-panel">
      <Breadcrumb items={[
        { label: 'Home', href: '#' },
        { label: 'Products', href: '#' },
        { label: 'Categories' },
        { label: 'Electronics' },
      ]} />
    </div>
  )
}`

const NavigationPage = () => {
  return (
    <>
      <ComponentShowcase
        title="Navigation - Tabs (Pill)"
        description="Classic pill-style tabs with separate content panels."
        code={codeNavTabsPill}>
        <div className="bg-white shadow-2xl rounded-2xl p-6 dark:bg-white/[0.04] dark:shadow-none">
          <Tabs tabs={[
            { label: 'Overview', content: <div className="p-4 font-brand text-sm text-textSoft">General info and key metrics.</div> },
            { label: 'Details', content: <div className="p-4 font-brand text-sm text-textSoft">Detailed breakdown of statistics.</div> },
            { label: 'Settings', content: <div className="p-4 font-brand text-sm text-textSoft">Configure your preferences.</div> },
          ]} />
        </div>
      </ComponentShowcase>

      <ComponentShowcase
        title="Navigation - Tabs (Ribbon)"
        description="Builder-style ribbon tabs with a compact control-bar look."
        code={codeNavTabsRibbon}>
        <Tabs
          variant="ribbon"
          tabs={[
            { label: 'General', icon: '⚙', content: <div className="p-1 font-brand text-sm text-textSoft">General behavior and defaults.</div> },
            { label: 'Layout', icon: '▦', content: <div className="p-1 font-brand text-sm text-textSoft">Spacing, structure, and layout rules.</div> },
            { label: 'Actions', icon: '➤', content: <div className="p-1 font-brand text-sm text-textSoft">Action controls and event hooks.</div> },
          ]}
        />
      </ComponentShowcase>

      <ComponentShowcase
        title="Navigation - Nested Menu"
        description="Vertical menu with expandable nested items and click handlers."
        code={codeNavMenu}>
        <div className="rounded-glass border border-borderLight bg-surface p-2 shadow-panel">
          <Menu items={[
            { label: 'Dashboard', icon: '⌂' },
            { label: 'Components', icon: '◻', children: [
              { label: 'Data Grid', onClick: () => toast.info('Navigating to Data Grid') },
              { label: 'Charts', onClick: () => toast.info('Navigating to Charts') },
              { label: 'Forms', onClick: () => toast.info('Navigating to Forms') },
            ]},
            { label: 'Settings', icon: '⚙', onClick: () => toast.info('Opening Settings') },
          ]} />
        </div>
      </ComponentShowcase>

      <ComponentShowcase
        title="Navigation - Breadcrumb"
        description="Hierarchical breadcrumb path for page and section context."
        code={codeNavBreadcrumb}>
        <div className="rounded-glass border border-borderLight bg-surface p-4 shadow-panel">
          <Breadcrumb items={[
            { label: 'Home', href: '#' },
            { label: 'Products', href: '#' },
            { label: 'Categories' },
            { label: 'Electronics' },
          ]} />
        </div>
      </ComponentShowcase>
    </>
  )
}

export default NavigationPage


