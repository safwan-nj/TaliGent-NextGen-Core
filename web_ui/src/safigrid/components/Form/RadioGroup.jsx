const RadioGroup = ({ name, options = [], value, onChange, direction = 'vertical', variant = 'light' }) => {
  const isLight = variant === 'light'
  const vertical = direction === 'vertical'

  return (
    <div className={`flex ${vertical ? 'flex-col' : 'flex-row flex-wrap'} gap-3`}>
      {options.map(opt => {
        const active = opt.value === value
        return (
          <label key={opt.value}
            className={`flex items-center gap-3 cursor-pointer select-none group ${isLight ? '' : 'text-white text-shadow-sm'}`}
            onClick={() => onChange(opt.value)}>
            <span className="relative flex items-center justify-center">
              <span className={`w-5 h-5 rounded-full border-2 flex items-center justify-center transition-all duration-200 ${
                isLight
                  ? `${active ? 'border-brand' : 'border-slate-300 group-hover:border-slate-400'}`
                  : `${active ? 'border-white' : 'border-white/40 group-hover:border-white/60'}`
              }`}>
                {active && (
                  <span className={`w-2.5 h-2.5 rounded-full ${isLight ? 'bg-brand' : 'bg-white'}`} />
                )}
              </span>
            </span>
            <span className="font-brand text-sm font-bold">{opt.label}</span>
          </label>
        )
      })}
    </div>
  )
}

export default RadioGroup
