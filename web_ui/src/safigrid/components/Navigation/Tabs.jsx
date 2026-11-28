import { useState } from 'react'

const Tabs = ({ tabs = [], activeTab, onChange, variant = 'pill', className = '' }) => {
  const [internalActive, setInternalActive] = useState(0)
  const current = activeTab ?? internalActive
  const isRibbon = variant === 'ribbon'

  const handleChange = (index) => {
    setInternalActive(index)
    onChange?.(index)
  }

  return (
    <div className={className}>
      <div className={isRibbon
        ? 'rounded-xl border border-borderLight bg-surface/40 dark:bg-white/[0.03] overflow-hidden'
        : 'flex gap-1 rounded-glassSm bg-slate-50 p-1 dark:bg-white/[0.03]'}>
        {isRibbon ? (
          <div className="flex border-b border-borderLight/50">
            {tabs.map((tab, i) => (
              <button
                key={i}
                onClick={() => handleChange(i)}
                className={`flex items-center gap-1.5 px-4 py-2.5 text-[10px] font-black uppercase tracking-wider transition-all ${
                  current === i
                    ? 'bg-white dark:bg-white/[0.08] text-brand shadow-sm'
                    : 'text-textFaint hover:text-textSoft hover:bg-surfaceSoft/50'
                }`}
              >
                {tab.icon ? <span className="text-xs">{tab.icon}</span> : null}
                {tab.label}
              </button>
            ))}
          </div>
        ) : (
          tabs.map((tab, i) => (
            <button
              key={i}
              onClick={() => handleChange(i)}
              className={`flex-1 rounded-[14px] px-4 py-2.5 text-center font-brand text-xs font-black uppercase tracking-wider transition-all duration-200 ${
                current === i
                  ? 'bg-white text-brand shadow-sm'
                  : 'text-textSoft hover:text-textMain'
              }`}
            >
              {tab.label}
            </button>
          ))
        )}
      </div>
      <div className={isRibbon ? 'p-3' : 'mt-4'}>
        {tabs[current]?.content}
      </div>
    </div>
  )
}

export default Tabs
