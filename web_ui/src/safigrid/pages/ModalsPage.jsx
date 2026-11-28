import { useState } from 'react'
import { Modal, ConfirmDialog, Drawer, GlassContainer, ModalBuilder, Button, Toggle, FormGroup, ComponentShowcase, toast } from '../components'
import { useTheme } from '../context/ThemeContext'

const codeModals = `import { Modal, ConfirmDialog, Drawer, GlassContainer } from './components/Modal'
import { Button } from './components/Form'

const ModalsShowcase = () => {
  const [modalOpen, setModalOpen] = useState(false)
  const [modalType, setModalType] = useState('default')
  const [confirmOpen, setConfirmOpen] = useState(false)
  const [drawerOpen, setDrawerOpen] = useState(false)

  const openTypedModal = (type) => { setModalType(type); setModalOpen(true) }

  return (
    <>
      <div className="flex flex-wrap gap-3">
        <Button onClick={() => openTypedModal('default')}>Default</Button>
        <Button variant="teal" onClick={() => openTypedModal('success')}>Success</Button>
        <Button variant="danger" onClick={() => openTypedModal('error')}>Error</Button>
        <Button variant="brand-light" onClick={() => openTypedModal('warning')}>Warning</Button>
        <Button onClick={() => openTypedModal('info')}>Info</Button>
      </div>
      <Modal open={modalOpen} onClose={() => setModalOpen(false)}
        title={modalType.charAt(0).toUpperCase() + modalType.slice(1)}
        type={modalType} size="md">
        <p>This is a {modalType} modal with milky frosted glass background.</p>
      </Modal>

      <div className="mt-4 flex flex-wrap gap-3">
        <Button variant="danger" onClick={() => setConfirmOpen(true)}>Confirm Dialog</Button>
        <Button variant="ghost-glass" onClick={() => setDrawerOpen(true)}>Open Drawer</Button>
      </div>
      <ConfirmDialog open={confirmOpen} onConfirm={() => { setConfirmOpen(false) }} onClose={() => setConfirmOpen(false)} />
      <Drawer open={drawerOpen} onClose={() => setDrawerOpen(false)} title="Settings Drawer">
        <p>Drawer content with milky frosted glass background in both light and dark modes.</p>
      </Drawer>

      <div className="mt-6">
        <p className="mb-3 font-brand text-xs font-black uppercase tracking-wider text-textSoft">Glass Container Variants</p>
        <div className="grid gap-4 md:grid-cols-4">
          <GlassContainer variant="light" className="p-5 text-center">
            <div className="mx-auto mb-3 flex h-14 w-14 items-center justify-center rounded-glassSm bg-white/20 backdrop-blur-sm">
              <span className="text-xl font-black text-brand">◆</span>
            </div>
            <span className="font-brand text-sm font-black text-textMain">Light</span>
            <p className="font-brand text-[10px] font-bold mt-1 text-textFaint">rounded-[32px]</p>
          </GlassContainer>
          <GlassContainer variant="strong" className="p-5 text-center">
            <div className="mx-auto mb-3 flex h-14 w-14 items-center justify-center rounded-glassSm bg-white/20 backdrop-blur-sm">
              <span className="text-xl font-black text-brand">◆</span>
            </div>
            <span className="font-brand text-sm font-black text-textMain">Strong</span>
            <p className="font-brand text-[10px] font-bold mt-1 text-textFaint">rounded-[32px]</p>
          </GlassContainer>
          {[{ v: 'dark', label: 'Dark' }, { v: 'darker', label: 'Darker' }].map(({ v, label }) => (
            <GlassContainer key={v} variant={v} className="p-5 text-center">
              <div className="mx-auto mb-3 flex h-14 w-14 items-center justify-center rounded-glassSm bg-white/20 backdrop-blur-sm">
                <span className="text-xl font-black text-white text-shadow">◆</span>
              </div>
              <span className="font-brand text-sm font-black text-white text-shadow-sm">{label}</span>
              <p className="font-brand text-[10px] font-bold mt-1 text-white/70 text-shadow-sm">rounded-[32px]</p>
            </GlassContainer>
          ))}
        </div>
      </div>
    </>
  )
}`

const codeGlass = `<GlassContainer variant="light">
  <p>Frosted glass content</p>
</GlassContainer>`

const ModalsPage = () => {
  const [modalOpen, setModalOpen] = useState(false)
  const [modalType, setModalType] = useState('default')
  const [confirmOpen, setConfirmOpen] = useState(false)
  const [drawerOpen, setDrawerOpen] = useState(false)
  const { dark, toggle } = useTheme()

  const openTypedModal = (type) => { setModalType(type); setModalOpen(true) }

  return (
    <>
      <ComponentShowcase title="Modals & Dialogs" description="Frosted glass modals with 5 type variants, confirm dialog, and slide-in drawer. All use milky glass backgrounds in light mode." code={codeModals}>
        <div className="relative" style={{ minHeight: 300 }}>
          <div className="flex flex-wrap gap-3">
            <Button onClick={() => openTypedModal('default')}>Default</Button>
            <Button variant="teal" onClick={() => openTypedModal('success')}>Success</Button>
            <Button variant="danger" onClick={() => openTypedModal('error')}>Error</Button>
            <Button variant="brand-light" onClick={() => openTypedModal('warning')}>Warning</Button>
            <Button onClick={() => openTypedModal('info')}>Info</Button>
          </div>
          <div className="mt-4 flex flex-wrap gap-3">
            <Button variant="danger" onClick={() => setConfirmOpen(true)}>Confirm Dialog</Button>
            <Button variant="ghost-glass" onClick={() => setDrawerOpen(true)}>Open Drawer</Button>
          </div>
          <Modal contained open={modalOpen} onClose={() => setModalOpen(false)}
            title={modalType.charAt(0).toUpperCase() + modalType.slice(1)}
            type={modalType} size="md">
            <p className="font-brand text-sm leading-6">This is a {modalType} modal with milky frosted glass background.</p>
          </Modal>
          <ConfirmDialog contained open={confirmOpen} onConfirm={() => setConfirmOpen(false)} onClose={() => setConfirmOpen(false)} />
          <div className="mt-6">
            <p className="mb-3 font-brand text-xs font-black uppercase tracking-wider text-textSoft">Glass Container Variants</p>
            <div className="grid gap-4 md:grid-cols-4">
              {[
                { v: 'light', label: 'Light', white: false },
                { v: 'strong', label: 'Strong', white: false },
                { v: 'dark', label: 'Dark', white: true },
                { v: 'darker', label: 'Darker', white: true },
              ].map(({ v, label, white }) => (
                <GlassContainer key={v} variant={v} className="p-5 text-center">
                  <div className="mx-auto mb-3 flex h-14 w-14 items-center justify-center rounded-glassSm bg-white/20 backdrop-blur-sm">
                    <span className={`text-xl font-black ${white ? 'text-white text-shadow' : 'text-brand'}`}>◆</span>
                  </div>
                  <span className={`font-brand text-sm font-black ${white ? 'text-white text-shadow-sm' : 'text-textMain'}`}>{label}</span>
                  <p className={`font-brand text-[10px] font-bold mt-1 ${white ? 'text-white/70 text-shadow-sm' : 'text-textFaint'}`}>rounded-[32px]</p>
                </GlassContainer>
              ))}
            </div>
          </div>
        </div>
      </ComponentShowcase>

      <ComponentShowcase title="Modal Builder" description="Build a custom modal interactively. Choose icon, title, alignment, symbol icon, and action buttons." code={null}>
        <ModalBuilder />
      </ComponentShowcase>

      {/* Settings Drawer */}
      <Drawer open={drawerOpen} onClose={() => setDrawerOpen(false)} title="Settings Drawer" width={400}>
        <div className="flex flex-col gap-5">
          <FormGroup label="Appearance" className="!bg-white/10">
            <Toggle label="Dark Mode" size="md" checked={dark} onChange={toggle} />
            <Toggle label="Compact View" size="md" checked={true} onChange={() => {}} />
          </FormGroup>
          <FormGroup label="Notifications" className="!bg-white/10">
            <Toggle label="Push Notifications" size="md" checked={true} onChange={() => {}} />
            <Toggle label="Email Digest" size="md" checked={false} onChange={() => {}} />
          </FormGroup>
          <div className="flex gap-3 pt-2">
            <Button variant="brand" className="flex-1" onClick={() => { toast.success('Saved!'); setDrawerOpen(false) }}>Save</Button>
            <Button variant="subtle" className="flex-1" onClick={() => setDrawerOpen(false)}>Cancel</Button>
          </div>
        </div>
      </Drawer>
    </>
  )
}

export default ModalsPage


