const Toggle = ({ label, checked, onChange, disabled, size = 'md', variant = 'default', description }) => {
  const sizeMap = {
    sm: { track: 'h-6 w-10', thumb: 'h-4 w-4', thumbCheckLeft: '21' },
    md: { track: 'h-8 w-14', thumb: 'h-6 w-6', thumbCheckLeft: '29' },
    lg: { track: 'h-10 w-[72px]', thumb: 'h-8 w-8', thumbCheckLeft: '37' },
  }
  const s = sizeMap[size] || sizeMap.md

  const trackClasses = variant === 'glass'
    ? `${checked ? 'bg-brand/20 border-brand/40' : 'bg-white/20 dark:bg-white/10 border-white/20 dark:border-white/10'} backdrop-blur-sm border`
    : `${checked ? 'bg-brand/20 border-brand/40' : 'bg-white/80 dark:bg-white/[0.06] border-slate-200 dark:border-white/10'} backdrop-blur-sm border`

  const thumbClasses = checked ? 'bg-brand' : 'bg-white'

  return (
    <label className={`flex items-center gap-3 ${disabled ? 'opacity-40' : 'cursor-pointer'} select-none`}>
      <button type="button" role="switch" aria-checked={checked} disabled={disabled}
        onClick={() => onChange(!checked)}
        className={`${s.track} rounded-full relative inline-flex items-center shrink-0 transition-colors duration-200 ${trackClasses} overflow-hidden`}>
        <span className={`${s.thumb} rounded-full shadow-md absolute transition-all duration-200 ${thumbClasses}`}
          style={{
            top: '50%',
            transform: 'translateY(-50%)',
            left: checked ? `${s.thumbCheckLeft}px` : '3px',
          }} />
      </button>
      <span className="flex flex-col">
        {label && <span className="font-brand text-sm font-bold text-textMain">{label}</span>}
        {description && <span className="font-brand text-[11px] text-textFaint">{description}</span>}
      </span>
    </label>
  )
}

export default Toggle
