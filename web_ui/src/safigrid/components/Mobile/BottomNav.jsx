const BottomNav = ({ items = [], activeIndex = 0, onChange, className = '' }) => {
  return (
    <nav className={`flex items-center justify-around rounded-[28px] bg-white/90 px-2 py-2 shadow-glassLg backdrop-blur-xl ${className}`}>
      {items.map((item, i) => {
        const isActive = i === activeIndex
        return (
          <button key={i} onClick={() => onChange?.(i)}
            className={`flex flex-col items-center gap-0.5 rounded-[18px] px-4 py-2 transition-all duration-200 ${
              isActive ? 'bg-brand/10 text-brand' : 'text-textFaint hover:text-textSoft'
            }`}>
            <span className={`text-lg ${isActive ? 'scale-110' : ''}`}>{item.icon}</span>
            <span className={`font-brand text-[9px] font-black uppercase tracking-wider ${
              isActive ? 'text-brand' : 'text-textFaint'
            }`}>{item.label}</span>
          </button>
        )
      })}
    </nav>
  )
}

export default BottomNav
