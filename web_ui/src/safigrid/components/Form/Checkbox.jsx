const iconStyles = {
  default: 'h-5 w-5 rounded border-slate-300 accent-brand',
  rounded: 'h-5 w-5 rounded-full border-slate-300 accent-brand',
  brand: 'h-5 w-5 rounded border-brand/40 accent-brand checked:border-brand',
  'icon-check': 'h-5 w-5 rounded border-slate-300 accent-brand',
}

const Checkbox = ({ label, checked, onChange, disabled, variant = 'default', description }) => {
  const style = iconStyles[variant] || iconStyles.default

  return (
    <label className={`flex items-start gap-3 ${disabled ? 'opacity-40' : 'cursor-pointer'} select-none group`}>
      <span className="relative mt-0.5 shrink-0">
        <input type="checkbox" checked={checked} onChange={e => onChange(e.target.checked)} disabled={disabled}
          className={`${style} transition-all duration-200 focus:ring-2 focus:ring-brand/20 focus:ring-offset-1`} />
        {variant === 'icon-check' && checked && (
          <span className="absolute inset-0 flex items-center justify-center text-[11px] font-black text-white pointer-events-none">✓</span>
        )}
      </span>
      <span className="flex flex-col">
        {label && <span className="font-brand text-sm font-bold text-textMain">{label}</span>}
        {description && <span className="font-brand text-[11px] text-textFaint mt-0.5">{description}</span>}
      </span>
    </label>
  )
}

export default Checkbox
