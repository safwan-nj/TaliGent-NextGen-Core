import { useState, useRef, useEffect } from 'react'

const Dropdown = ({ label, options = [], value, onChange, placeholder = 'Select...', error, variant = 'light', className = '' }) => {
  const [open, setOpen] = useState(false)
  const ref = useRef(null)

  useEffect(() => {
    const handleClick = (e) => { if (ref.current && !ref.current.contains(e.target)) setOpen(false) }
    document.addEventListener('mousedown', handleClick)
    return () => document.removeEventListener('mousedown', handleClick)
  }, [])

  const selected = options.find(o => o.value === value)
  const isLight = variant === 'light'

  return (
    <div className="relative" ref={ref}>
      {label && (
        <label className={`font-brand text-xs font-black uppercase tracking-wider mb-1.5 block ${isLight ? 'text-textSoft' : 'text-white/70 text-shadow-sm'}`}>
          {label}
        </label>
      )}
      <button type="button" onClick={() => setOpen(v => !v)}
        className={`w-full flex items-center justify-between rounded-xl px-4 py-3 text-sm font-brand transition-all duration-200 ${
          isLight
            ? 'bg-white/45 backdrop-blur-xl border border-white/85 text-textMain hover:border-brand focus:border-brand focus:ring-2 focus:ring-brand/20'
            : 'bg-white/25 border border-white/30 text-white text-shadow-sm hover:border-white/50 focus:border-white/70 focus:ring-2 focus:ring-white/20 backdrop-blur-md'
        } ${error ? (isLight ? 'border-red-400' : 'border-red-400/70') : ''} ${className}`}>
        <span className={value ? '' : (isLight ? 'text-textFaint' : 'text-white/50')}>
          {value ? selected?.label : placeholder}
        </span>
        <span className={`transition-transform duration-200 ${open ? 'rotate-180' : ''} ${isLight ? 'text-textFaint' : 'text-white/60'}`}>▼</span>
      </button>
      {open && (
        <div className={`absolute top-full left-0 right-0 z-[100] mt-1 animate-fade-in ${
          isLight ? 'dropdown-panel-light' : 'glass-menu'
        }`}>
          {options.length === 0 ? (
            <div className={`px-4 py-3 font-brand text-sm ${isLight ? 'text-textFaint' : 'text-white/50'}`}>No options</div>
          ) : (
            options.map(opt => {
              const active = opt.value === value
              return (
                <button key={opt.value} type="button" onClick={() => { onChange(opt.value); setOpen(false) }}
                  className={`w-full text-left px-4 py-3 font-brand text-sm transition-all duration-150 flex items-center justify-between ${
                    isLight
                      ? `dropdown-option-light${active ? ' dropdown-option-active' : ''}`
                      : `dropdown-option-dark${active ? ' dropdown-option-active' : ''}`
                  }`}>
                  {opt.label}
                  {active && <span className="text-brand">✓</span>}
                </button>
              )
            })
          )}
        </div>
      )}
      {error && <span className={`font-brand text-[11px] font-bold mt-1 ${isLight ? 'text-red-500' : 'text-red-300 text-shadow-sm'}`}>{error}</span>}
    </div>
  )
}

export default Dropdown
