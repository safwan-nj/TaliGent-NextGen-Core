import { useState } from 'react'
import { Button, Input, Select, Dropdown, Toggle, Checkbox, RadioGroup, FormGroup, DropdownMenu, DropdownMenuBuilder, ComponentShowcase, toast } from '../components'
import {
  FiMenu, FiMoreHorizontal, FiStar,
  FiFileText, FiFolder, FiSave, FiShare2, FiMail, FiLink,
  FiTrash2, FiEdit2, FiCopy, FiDownload,
} from 'react-icons/fi'

const roleOptions = [
  { value: 'admin', label: 'Admin' },
  { value: 'editor', label: 'Editor' },
  { value: 'viewer', label: 'Viewer' },
]
const countryOptions = [
  { value: 'de', label: 'Germany' },
  { value: 'us', label: 'United States' },
  { value: 'uk', label: 'United Kingdom' },
  { value: 'fr', label: 'France' },
  { value: 'ae', label: 'UAE' },
]

const codeMenu = `<DropdownMenu
  trigger={<button>Menu</button>}
  items={[
    { label: 'Edit', icon: <FiEdit2 /> },
    { label: 'More', children: [{ label: 'Sub-item' }] },
  ]}
/>`

const codeInputs = `import { Input, Select, Dropdown, FormGroup } from './components/Form'

const InputFieldsExample = () => {
  return (
    <div className="grid gap-6 md:grid-cols-2">
      <FormGroup label="Input Fields">
        <Input label="Email" type="email" placeholder="you@example.com" />
        <Input label="Password" type="password" placeholder="••••••••" />
        <Input label="With Error" value="bad" error="This field is required" />
      </FormGroup>
      <FormGroup label="Dropdowns & Selects">
        <Dropdown label="Country (Light)" options={[...]} variant="light" />
        <Select label="Role (Native)" options={[...]} placeholder="Select role..." />
        <Dropdown label="Country (Dark)" options={[...]} variant="dark" />
      </FormGroup>
    </div>
  )
}`

const codeSelection = `import { Checkbox, RadioGroup, Toggle, FormGroup } from './components/Form'

const SelectionControlsExample = () => {
  return (
    <div className="grid gap-6 md:grid-cols-2">
      <FormGroup label="Checkbox Variants">
        <Checkbox label="Default (squared)" variant="default" />
        <Checkbox label="Rounded" variant="rounded" />
        <Checkbox label="Brand border" variant="brand" />
        <Checkbox label="Icon check" variant="icon-check" />
      </FormGroup>
      <FormGroup label="Radio Group + Toggle">
        <RadioGroup name="plan" options={[{value:'free',label:'Free Plan'},{value:'pro',label:'Pro Plan'}]} />
        <Toggle label="Small" size="sm" />
        <Toggle label="Medium" size="md" />
        <Toggle label="Large" size="lg" />
        <Toggle label="Glass variant" variant="glass" size="md" />
      </FormGroup>
    </div>
  )
}`

const codeButtons = `import { Button } from './components/Form'

const ButtonShowcase = () => {
  return (
    <>
      <div className="flex flex-wrap gap-3">
        <Button variant="primary">Primary</Button>
        <Button variant="brand">Brand</Button>
        <Button variant="brand-light">Brand Light</Button>
        <Button variant="outline">Outline</Button>
        <Button variant="ghost">Ghost</Button>
        <Button variant="ghost-glass">Ghost Glass</Button>
        <Button variant="subtle">Subtle</Button>
        <Button variant="teal">Teal</Button>
        <Button variant="danger">Danger</Button>
        <Button variant="primary" disabled>Disabled</Button>
      </div>
      <div className="flex flex-wrap gap-3 mt-4">
        <Button size="sm">Small</Button>
        <Button size="md">Medium</Button>
        <Button size="lg">Large</Button>
      </div>
    </>
  )
}`

const FormsPage = () => {
  const [toggleVal, setToggleVal] = useState(false)
  const [checkboxVal, setCheckboxVal] = useState(false)
  const [checkboxRounded, setCheckboxRounded] = useState(false)
  const [email, setEmail] = useState('')
  const [dropdownVal, setDropdownVal] = useState('')
  const [radioVal, setRadioVal] = useState('free')
  const [toggleGlass, setToggleGlass] = useState(false)

  return (
    <>
      <ComponentShowcase title="Dropdown Menu" description="Glassmorphism dropdown with nested sub-menus, icons, and keyboard shortcuts." code={codeMenu}>
        <div className="flex flex-wrap gap-4">
          <DropdownMenu
            trigger={
              <Button variant="primary" className="inline-flex items-center gap-2">
                <FiMenu /> File Menu
              </Button>
            }
            items={[
              { label: 'New Document', icon: <FiFileText size={14} />, shortcut: '⌘N', onClick: () => toast.success('New document created') },
              { label: 'Open...', icon: <FiFolder size={14} />, shortcut: '⌘O', onClick: () => toast.info('Opening file dialog') },
              { separator: true },
              { label: 'Save', icon: <FiSave size={14} />, shortcut: '⌘S', onClick: () => toast.success('Saved!') },
              { label: 'Save As...', icon: <FiSave size={14} />, children: [
                { label: 'PDF', onClick: () => toast.success('Exported as PDF') },
                { label: 'CSV', onClick: () => toast.success('Exported as CSV') },
                { label: 'JSON', onClick: () => toast.success('Exported as JSON') },
              ]},
              { separator: true },
              { label: 'Share', icon: <FiShare2 size={14} />, children: [
                { label: 'Email Link', icon: <FiMail size={14} />, onClick: () => toast.info('Email dialog opened') },
                { label: 'Copy Link', icon: <FiLink size={14} />, shortcut: '⌘C', onClick: () => toast.success('Link copied') },
              ]},
              { separator: true },
              { label: 'Delete', icon: <FiTrash2 size={14} />, onClick: () => toast.error('Delete triggered') },
            ]}
          />
          <DropdownMenu
            align="end"
            trigger={
              <Button variant="ghost" className="inline-flex items-center gap-2">
                <FiMoreHorizontal /> More Actions
              </Button>
            }
            items={[
              { label: 'Edit', icon: <FiEdit2 size={14} />, onClick: () => toast.info('Editing...') },
              { label: 'Duplicate', icon: <FiCopy size={14} />, onClick: () => toast.success('Duplicated') },
              { label: 'Export', icon: <FiDownload size={14} />, children: [
                { label: 'CSV', onClick: () => toast.success('CSV exported') },
                { label: 'PDF', onClick: () => toast.success('PDF exported') },
              ]},
              { separator: true },
              { label: 'Delete', icon: <FiTrash2 size={14} />, onClick: () => toast.error('Deleted') },
            ]}
          />
          <DropdownMenu
            trigger={
              <button className="flex h-10 w-10 items-center justify-center rounded-glassSm bg-surfaceSoft text-textFaint transition-all hover:bg-brandBg hover:text-brand">
                <FiStar size={16} />
              </button>
            }
            items={[
              { label: 'Add to Favorites', icon: <FiStar size={14} />, onClick: () => toast.success('Added!') },
              { label: 'Remove from Favorites', icon: <FiTrash2 size={14} />, onClick: () => toast.info('Removed') },
            ]}
          />
        </div>
      </ComponentShowcase>

      <ComponentShowcase id="dropdown-menu-builder" title="Dropdown Menu Builder"
        description="Build a nested dropdown menu interactively. Add items, separators, icons, keyboard shortcuts, and sub-menus (including sub-sub-menus). Preview live and generate React code."
        code={null}>
        <DropdownMenuBuilder />
      </ComponentShowcase>

      <ComponentShowcase title="Input Fields" description="Text inputs, dropdown menus, and native select inputs with error states." code={codeInputs}>
        <div className="grid gap-6 md:grid-cols-2">
          <FormGroup label="Input Fields">
            <Input label="Email" type="email" placeholder="you@example.com" value={email} onChange={e => setEmail(e.target.value)} />
            <Input label="Password" type="password" placeholder="••••••••" />
            <Input label="With Error" value="bad" error="This field is required" />
          </FormGroup>
          <FormGroup label="Dropdowns & Selects">
            <Dropdown label="Country (Light)" options={countryOptions} value={dropdownVal} onChange={setDropdownVal} placeholder="Choose country..." variant="light" />
            <Select label="Role (Native)" options={roleOptions} placeholder="Select role..." />
            <Dropdown label="Country (Dark)" options={countryOptions} value={dropdownVal} onChange={setDropdownVal} placeholder="Choose..." variant="dark" className="!bg-white/10 !border-white/30" />
          </FormGroup>
        </div>
      </ComponentShowcase>

      <ComponentShowcase title="Selection Controls" description="Checkboxes, radio groups, and toggle switches with multiple sizes and variants." code={codeSelection}>
        <div className="grid gap-6 md:grid-cols-2">
          <FormGroup label="Checkbox Variants">
            <Checkbox label="Default (squared)" variant="default" checked={checkboxVal} onChange={setCheckboxVal} />
            <Checkbox label="Rounded" variant="rounded" checked={checkboxRounded} onChange={setCheckboxRounded} />
            <Checkbox label="Brand border" variant="brand" checked={checkboxVal} onChange={setCheckboxVal} />
            <Checkbox label="Icon check" variant="icon-check" checked={checkboxVal} onChange={setCheckboxVal} />
          </FormGroup>
          <FormGroup label="Radio Group + Toggle">
            <RadioGroup name="plan" options={[
              { value: 'free', label: 'Free Plan' },
              { value: 'pro', label: 'Pro Plan' },
            ]} value={radioVal} onChange={setRadioVal} />
            <div className="mt-2">
              <p className="mb-2 font-brand text-[11px] font-black uppercase tracking-wider text-textFaint">Toggle Sizes</p>
              <Toggle label="Small" size="sm" checked={toggleVal} onChange={setToggleVal} />
              <Toggle label="Medium" size="md" checked={toggleVal} onChange={setToggleVal} />
              <Toggle label="Large" size="lg" checked={toggleVal} onChange={setToggleVal} />
            </div>
            <Toggle label="Glass variant" variant="glass" size="md" checked={toggleGlass} onChange={setToggleGlass} />
          </FormGroup>
        </div>
      </ComponentShowcase>

      <ComponentShowcase title="Buttons" description="10 button variants in 3 sizes, all powered by brand CSS variable colors." code={codeButtons}>
        <div className="mb-4">
          <p className="mb-3 font-brand text-xs font-black uppercase tracking-wider text-textSoft">Button Variants</p>
          <div className="flex flex-wrap gap-3">
            <Button variant="primary">Primary</Button>
            <Button variant="brand">Brand</Button>
            <Button variant="brand-light">Brand Light</Button>
            <Button variant="outline">Outline</Button>
            <Button variant="ghost">Ghost</Button>
            <Button variant="ghost-glass">Ghost Glass</Button>
            <Button variant="subtle">Subtle</Button>
            <Button variant="teal">Teal</Button>
            <Button variant="danger">Danger</Button>
            <Button variant="primary" disabled>Disabled</Button>
          </div>
        </div>
        <div>
          <p className="mb-3 font-brand text-xs font-black uppercase tracking-wider text-textSoft">Button Sizes</p>
          <div className="flex flex-wrap items-center gap-3">
            <Button size="sm">Small</Button>
            <Button size="md">Medium</Button>
            <Button size="lg">Large</Button>
          </div>
        </div>
      </ComponentShowcase>
    </>
  )
}

export default FormsPage


