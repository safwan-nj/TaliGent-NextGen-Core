import { useEffect } from 'react'
import { useTheme } from '../../context/ThemeContext'

const Drawer = ({ open, onClose, title, children, side = 'right', width = 400, className = '' }) => {
  const { dark } = useTheme()

  useEffect(() => {
    if (open) document.body.style.overflow = 'hidden'
    else document.body.style.overflow = ''
    return () => { document.body.style.overflow = '' }
  }, [open])

  useEffect(() => {
    const handleEsc = (e) => { if (e.key === 'Escape') onClose() }
    if (open) window.addEventListener('keydown', handleEsc)
    return () => window.removeEventListener('keydown', handleEsc)
  }, [open, onClose])

  if (!open) return null

  const sideKey = side === 'left' ? 'left-0' : 'right-0'

  return (
    <div className="fixed inset-0 z-50">
      <div className="absolute inset-0 bg-black/50 backdrop-blur-lg" onClick={onClose} />
      <div
        className={`absolute top-0 ${sideKey} h-full ${className}`}
        style={{
          width: Math.min(width, typeof window !== 'undefined' ? window.innerWidth : 400),
          borderRadius: side === 'left' ? '0 32px 32px 0' : '32px 0 0 32px',
          background: dark
            ? 'linear-gradient(135deg, rgba(15,23,42,0.92), rgba(15,23,42,0.75))'
            : 'linear-gradient(135deg, rgba(255,255,255,0.85), rgba(255,255,255,0.7))',
          backdropFilter: 'blur(40px)',
        }}
      >
        <div className="flex h-full flex-col">
          <div className={`flex items-center justify-between px-6 py-5 ${dark ? 'border-b border-white/15' : 'border-b border-white/70'}`}>
            <h2 className={`font-brand text-lg font-black ${dark ? 'text-white' : 'text-textMain'}`}>{title}</h2>
            <button
              onClick={onClose}
              className={`flex h-9 w-9 items-center justify-center rounded-full transition-all duration-200 ${dark ? 'bg-white/20 text-white/80 hover:bg-white/30 hover:text-white' : 'bg-white/70 text-textFaint hover:bg-white/85 hover:text-textMain'} backdrop-blur-sm`}
            >
              ✕
            </button>
          </div>
          <div className={`flex-1 overflow-y-auto p-6 ${dark ? 'text-white/90' : 'text-textMain'}`}>
            {children}
          </div>
        </div>
      </div>
    </div>
  )
}

export default Drawer
