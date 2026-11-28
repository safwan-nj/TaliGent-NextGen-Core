import { useEffect } from 'react'
import { useTheme } from '../../context/ThemeContext'

const typeStyles = {
  default: { icon: null, accent: 'border-white/20' },
  success: { icon: '✓', accent: 'border-emerald-400/40' },
  error: { icon: '✕', accent: 'border-red-400/40' },
  warning: { icon: '!', accent: 'border-amber-400/40' },
  info: { icon: 'i', accent: 'border-blue-400/40' },
}

const Modal = ({ open, onClose, title, description, children, size = 'md', type = 'default', variant: modalVariant, contained, titleBarIcon, glassTitle, showCloseButton = true }) => {
  const { dark } = useTheme()
  const isDark = modalVariant ? modalVariant === 'dark' : dark

  useEffect(() => {
    if (!contained && open) document.body.style.overflow = 'hidden'
    else document.body.style.overflow = ''
    return () => { document.body.style.overflow = '' }
  }, [open, contained])

  useEffect(() => {
    const handleEsc = (e) => { if (!contained && e.key === 'Escape') onClose() }
    if (open) window.addEventListener('keydown', handleEsc)
    return () => window.removeEventListener('keydown', handleEsc)
  }, [open, onClose, contained])

  if (!open) return null

  const sizes = {
    sm: 'max-w-sm', md: 'max-w-lg', lg: 'max-w-2xl', xl: 'max-w-4xl', full: 'max-w-[95vw]',
  }
  const t = typeStyles[type] || typeStyles.default

  const content = (
    <div className={`rounded-3xl border overflow-hidden backdrop-blur-3xl ${isDark ? 'border-white/20' : 'border-white/80'}`}
      style={{ background: isDark
        ? 'linear-gradient(135deg, rgba(15,23,42,0.92), rgba(15,23,42,0.75))'
        : 'linear-gradient(135deg, rgba(255,255,255,0.85), rgba(255,255,255,0.7))' }}>
      {title && (
        <div className={`flex items-center justify-between px-5 py-3${glassTitle ? (isDark ? ' bg-white/[0.06] border-b border-white/10 backdrop-blur-2xl shadow-glassLg' : ' bg-white/30 border-b border-white/90 backdrop-blur-2xl shadow-glassLg') : ''}`}>
          <div className="flex items-center gap-2.5 min-w-0">
            {titleBarIcon ? (
              <span className={`flex h-7 w-7 shrink-0 items-center justify-center rounded-full leading-none ${isDark ? 'bg-white/20' : 'bg-white/80'}`}>
                {titleBarIcon}
              </span>
            ) : t.icon ? (
              <span className={`flex h-7 w-7 shrink-0 items-center justify-center rounded-full leading-none ${glassTitle ? 'backdrop-blur-sm ' : ''}${isDark ? 'bg-white/20' : 'bg-white/70'}`}>
                <span className={`text-xs font-black leading-none ${isDark ? 'text-white' : 'text-brand'}`}>{t.icon}</span>
              </span>
            ) : null}
            <h2 className={`font-brand text-base font-black truncate ${isDark ? 'text-white' : 'text-brand'}`}>{title}</h2>
          </div>
          {showCloseButton && <button onClick={onClose}
            className={`ml-3 flex h-7 w-7 shrink-0 items-center justify-center rounded-full backdrop-blur-sm transition-all duration-200 text-xs ${
              isDark
                ? 'bg-white/20 text-white/80 hover:bg-white/30 hover:text-white'
                : 'bg-white/70 text-textFaint hover:bg-white/85 hover:text-textMain'
            }`}>
            ✕
          </button>}
        </div>
      )}
      <div className={`pt-4 px-3 pb-3${glassTitle ? (isDark ? ' bg-white/[0.03] rounded-b-2xl backdrop-blur-2xl shadow-glassLg border-t border-white/[0.06]' : ' bg-white/10 rounded-b-2xl backdrop-blur-2xl shadow-glassLg border-t border-white/90') : ''} ${isDark ? 'text-white/90' : 'text-textMain'}`}>
        {description && (
          <p className={`mb-4 font-brand text-sm leading-5 ${isDark ? 'text-white/80' : 'text-textSoft'}`}>{description}</p>
        )}
        {children}
      </div>
    </div>
  )

  if (contained) {
    return (
      <div className="absolute inset-0 z-10 flex items-center justify-center p-5 animate-fade-in bg-black/50 backdrop-blur-lg">
        <div className={`relative w-full ${sizes[size]} max-h-[85vh] overflow-y-auto`}>
          {content}
        </div>
      </div>
    )
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-5">
      <div className="absolute inset-0 bg-black/50 backdrop-blur-lg" onClick={onClose} />
      <div className={`relative w-full ${sizes[size]} max-h-[85vh] overflow-y-auto`}>
        {content}
      </div>
    </div>
  )
}

export default Modal
